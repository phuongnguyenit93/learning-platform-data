# Bảo trì kết quả tổng hợp và kết quả nối theo thay đổi

## Mục tiêu bài học

Trong **Dataflow Programming**, một node có thể tạo ra kết quả tổng hợp hoặc kết quả join từ dữ liệu của nhiều node upstream. Khi dữ liệu nguồn thay đổi, hệ thống cần cập nhật kết quả downstream. Cách đơn giản là chạy lại toàn bộ phép tính; cách hiệu quả hơn là chỉ tính phần kết quả bị ảnh hưởng bởi thay đổi.

Đó là **incremental view maintenance (bảo trì khung nhìn gia tăng)**. Thay vì tính lại toàn bộ view sau mỗi lần dữ liệu thay đổi, hệ thống nhận biết phần dữ liệu thêm, xóa hoặc cập nhật, sau đó truyền các delta qua đồ thị để cập nhật state và kết quả.

Sau bài học, người học có thể:

- Phân biệt full recomputation và incremental maintenance.
- Mô hình hóa insert, delete và update bằng signed deltas.
- Cập nhật count, sum, avg và group-by mà không quét lại toàn bộ dữ liệu.
- Hiểu vì sao distinct, min và max cần state bổ sung khi có xóa.
- Tính delta của phép join khi một hoặc cả hai quan hệ thay đổi.
- Dùng index để tìm đúng các bản ghi join bị ảnh hưởng.
- Xử lý group key change, outer join, duplicate và retraction.
- Bảo đảm checkpoint, replay và kết quả gia tăng tương đương với tính lại toàn bộ.

## 1. Full recomputation và incremental maintenance

Giả sử một bảng đơn hàng có hàng triệu record và một view tính tổng doanh thu theo khách hàng:

~~~sql
SELECT customer_id, SUM(amount)
FROM orders
GROUP BY customer_id;
~~~

Nếu chỉ một đơn hàng mới được thêm, full recomputation sẽ đọc lại toàn bộ bảng để tính lại mọi nhóm. Incremental maintenance chỉ cần tìm nhóm của đơn hàng mới và cộng số tiền của nó vào state nhóm đó.

~~~mermaid
flowchart LR
    S["Orders source"] --> D["Change / delta"]
    D --> A["Incremental aggregate"]
    A --> V["Revenue by customer"]
~~~

Ví dụ:

| Thời điểm | Thay đổi nguồn | Tổng của customer-A |
|---|---|---:|
| Ban đầu | Hai đơn 100 và 150 | 250 |
| t1 | Thêm đơn 50 | 300 |
| t2 | Xóa đơn 100 | 200 |
| t3 | Cập nhật đơn 150 thành 170 | 220 |

Mỗi bước chỉ cần áp dụng phần thay đổi tương ứng vào state hiện tại.

### So sánh hai cách

| Tiêu chí | Full recomputation | Incremental maintenance |
|---|---|---|
| Công việc | Tính lại toàn bộ view | Tính phần thay đổi |
| Độ trễ cập nhật | Có thể cao với dữ liệu lớn | Thường thấp hơn nếu delta nhỏ |
| State | Có thể chỉ cần nguồn và kết quả | Cần state/index để áp dụng delta |
| Xóa dữ liệu | Tự nhiên khi quét lại | Cần biết phần đóng góp cũ |
| Độ phức tạp triển khai | Thường đơn giản hơn | Phức tạp hơn, nhất là với distinct/join |
| Phù hợp | Batch định kỳ, dữ liệu nhỏ | Stream/change feed, view cập nhật thường xuyên |

Incremental không phải lúc nào cũng nhanh hơn. Nếu một thay đổi ảnh hưởng gần như toàn bộ view, chi phí tính delta và duy trì index có thể gần bằng hoặc cao hơn full recomputation. Hệ thống thực tế thường kết hợp hai cách: cập nhật gia tăng liên tục và định kỳ đối chiếu hoặc rebuild.

## 2. Delta và signed changes

Một delta mô tả phần thay đổi của quan hệ hoặc view. Có thể biểu diễn một thay đổi bằng record cùng trọng số:

- Trọng số dương: thêm một bản ghi.
- Trọng số âm: rút lại/xóa một bản ghi.
- Update: rút bản ghi cũ rồi thêm bản ghi mới.

~~~text
Insert:  +1 × (order-7, customer-A, 50)
Delete:  -1 × (order-7, customer-A, 50)
Update:  -1 × (order-7, customer-A, 50)
         +1 × (order-7, customer-B, 60)
~~~

Mô hình signed delta hữu ích cho **bag/multiset semantics**, nơi một quan hệ có thể chứa nhiều bản sao của cùng một tuple. Nếu hệ thống dùng set semantics, cần bảo đảm duplicate đã được loại bỏ hoặc được xử lý theo identity trước khi áp dụng delta.

### Quan hệ sau thay đổi

Ký hiệu:

- R: quan hệ trước thay đổi.
- ΔR: delta có dấu.
- R': quan hệ sau thay đổi.

Ta có:

\[
R' = R + \Delta R
\]

Dấu cộng ở đây là phép cộng đa tập: trọng số của tuple được cộng lại. Tuple có trọng số bằng 0 không còn xuất hiện trong quan hệ kết quả.

### Update phải có old value

Nếu amount của một order đổi từ 100 thành 130, delta là:

~~~text
-1 × (order-1, customer-A, 100)
+1 × (order-1, customer-A, 130)
~~~

Chỉ phát +1 cho giá trị mới sẽ làm tổng bị tăng thêm 130 mà không rút phần đóng góp 100 cũ. Vì vậy, change feed cần cung cấp old value, before image, khóa để tra cứu bản cũ hoặc một cơ chế tương đương.

### Delta có thứ tự và transaction boundary

Nếu một transaction đổi nhiều record có quan hệ với nhau, runtime cần xác định chúng được áp dụng như một nhóm nguyên tử hay theo thứ tự riêng. Với batch delta, view nên chuyển từ trạng thái nhất quán cũ sang trạng thái nhất quán mới theo transaction boundary đã chọn.

Nếu downstream quan sát kết quả giữa chừng, nó có thể thấy trạng thái tạm thời không tương ứng với một snapshot nghiệp vụ hoàn chỉnh.

## 3. Bảo trì aggregate theo delta

Nhiều phép tổng hợp có thể được cập nhật từ một state nhỏ. Với group key k, lưu các giá trị tổng hợp của nhóm:

~~~text
state[k] = {count, sum}
~~~

Khi nhận tuple có giá trị x và trọng số w:

\[
count' = count + w
\]

\[
sum' = sum + w \times x
\]

Trong đó w=+1 cho insert và w=-1 cho delete. Với một delta có nhiều tuple, cộng tất cả đóng góp của chúng.

### Count

~~~text
count = số record trong nhóm

Insert một record: count += 1
Delete một record: count -= 1
~~~

Nếu count về 0, nhóm có thể bị xóa khỏi view tùy semantics. Không được để count âm; điều đó thường cho thấy delete không khớp với dữ liệu đã được thêm hoặc delta bị áp dụng lặp.

### Sum

~~~text
sum = tổng amount trong nhóm

Insert amount=50: sum += 50
Delete amount=20: sum -= 20
Update 100 -> 130: sum += -100 + 130
~~~

Sum hỗ trợ insert, delete và update hiệu quả vì mỗi record đóng góp một lượng có thể cộng/trừ.

### Average

Không nên chỉ lưu average nếu cần xử lý delete. Hãy lưu sum và count:

\[
avg = \frac{sum}{count}, \qquad count > 0
\]

Khi insert/delete, cập nhật sum và count rồi tính lại average. Ví dụ nhóm có [10, 20, 30]:

~~~text
sum = 60
count = 3
avg = 20

Delete 10:
sum = 50
count = 2
avg = 25
~~~

Nếu chỉ giữ average=20, không thể suy ra average mới sau khi xóa 10 mà không biết thêm thông tin về các giá trị còn lại.

### Ví dụ group-by

| customer | amount | Delta | Thay đổi count | Thay đổi sum |
|---|---:|---:|---:|---:|
| A | 100 | +1 | +1 | +100 |
| A | 50 | +1 | +1 | +50 |
| B | 70 | +1 | +1 | +70 |
| A | 100 | -1 | -1 | -100 |

Sau bốn delta:

| customer | count | sum | average |
|---|---:|---:|---:|
| A | 1 | 50 | 50 |
| B | 1 | 70 | 70 |

Mỗi nhóm được cập nhật độc lập theo key.

## 4. Aggregate khó hơn: distinct, min và max

Không phải aggregate nào cũng có thể duy trì chỉ bằng một số tổng hợp đơn giản.

### Distinct count

Giả sử cần đếm số sản phẩm khác nhau đã được mua trong nhóm. Nếu sản phẩm P1 xuất hiện trong ba order và một order bị xóa, distinct count vẫn phải giữ P1 vì hai order còn lại vẫn tham chiếu nó.

Chỉ lưu số distinct hiện tại là chưa đủ để biết khi nào một giá trị không còn xuất hiện. Có thể duy trì reference count theo từng giá trị:

~~~text
refCount[k, value] = số lần value xuất hiện trong group k

Insert value:
  nếu refCount từ 0 -> 1: distinctCount += 1
  refCount += 1

Delete value:
  nếu refCount bằng 0 hoặc không tồn tại: báo delta không hợp lệ
  refCount -= 1
  nếu refCount từ 1 -> 0: distinctCount -= 1
~~~

Ví dụ:

| Delta | refCount(P1) | distinctCount |
|---|---:|---:|
| Insert P1 | 1 | 1 |
| Insert P1 | 2 | 1 |
| Insert P2 | 1 | 2 |
| Delete một P1 | 1 | 2 |
| Delete P1 cuối cùng | 0 | 1 |

Reference count phải được lưu theo đúng group key và value identity.

### Min và max

Nếu chỉ lưu min=10, khi xóa record có giá trị 10, hệ thống không biết giá trị nhỏ tiếp theo là bao nhiêu.

Các lựa chọn:

- Duy trì multiset hoặc ordered index chứa các giá trị và số lần xuất hiện.
- Dùng heap có lazy deletion, kèm version/identity để bỏ phần tử đã bị xóa.
- Khi giá trị cực trị bị xóa, quét lại nhóm nếu nhóm nhỏ và chi phí chấp nhận được.
- Kết hợp incremental update với rebuild định kỳ cho nhóm lớn hoặc cấu trúc state khó duy trì.

Với duplicate, multiset cần giữ số lần xuất hiện. Nếu có ba record cùng giá trị 10, xóa một record không được xóa toàn bộ giá trị 10 khỏi cấu trúc.

### Variance và các thống kê khác

Variance có thể được duy trì bằng count, sum và sum of squares:

\[
variance = \frac{\sum x^2}{n} - \left(\frac{\sum x}{n}\right)^2
\]

Tuy nhiên công thức này có thể mất độ chính xác số học khi hai số gần nhau nhưng lớn. Với dữ liệu nhạy về độ chính xác, nên dùng thuật toán ổn định số như Welford hoặc cấu trúc mergeable statistics phù hợp.

### Chọn state theo phép tính

| Aggregate | State gia tăng | Khó khăn khi delete |
|---|---|---|
| Count | Counter | Kiểm tra không âm |
| Sum | Tổng có dấu | Cần old value chính xác |
| Average | Sum + count | Cần rút cả tổng và số lượng |
| Distinct count | Reference count theo value | Chỉ giảm distinct khi refcount về 0 |
| Min/Max | Ordered multiset/index | Tìm cực trị mới khi xóa cực trị cũ |
| Variance | Count, sum, sum of squares hoặc state ổn định | Sai số số học và old value |

## 5. Bảo trì kết quả join

Xét hai quan hệ:

- Orders(orderId, customerId, amount)
- Customers(customerId, name)

View join:

~~~sql
SELECT o.order_id, c.name, o.amount
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;
~~~

Khi một order mới được thêm, không cần join lại toàn bộ Orders với Customers. Chỉ cần tìm customer tương ứng và tạo joined row cho order đó.

~~~mermaid
flowchart LR
    O["Orders + delta Orders"] --> J["Incremental join"]
    C["Customers + delta Customers"] --> J
    J --> V["Joined view"]
~~~

### Chỉ một phía thay đổi

Nếu chỉ Orders thay đổi:

\[
\Delta V = \Delta Orders \bowtie Customers
\]

Nếu chỉ Customers thay đổi:

\[
\Delta V = Orders \bowtie \Delta Customers
\]

Ví dụ customer-A đổi tên, mọi order của customer-A sẽ có joined result mới với tên mới. Hệ thống cần retract kết quả cũ và insert kết quả mới cho những order liên quan.

### Hai phía cùng thay đổi

Nếu cả hai quan hệ thay đổi trong cùng một transaction/batch, đặt:

\[
Orders' = Orders + \Delta Orders
\]

\[
Customers' = Customers + \Delta Customers
\]

Khi đó delta join chính xác là:

\[
\Delta V =
(\Delta Orders \bowtie Customers)
+ (Orders \bowtie \Delta Customers)
+ (\Delta Orders \bowtie \Delta Customers)
\]

Thành phần thứ ba xử lý trường hợp một order mới khớp với một customer cũng mới trong cùng batch. Nếu bỏ thành phần này, kết quả join sẽ thiếu cặp chỉ xuất hiện khi cả hai phía thay đổi đồng thời.

Các phép cộng/trừ ở đây dùng signed multiset semantics. Nếu runtime áp dụng delta theo từng transaction tuần tự, có thể tính từng bước trên state hiện hành; điều quan trọng là không bỏ sót hoặc đếm hai lần phần giao giữa hai delta.

### Ví dụ hai phía thay đổi cùng lúc

Ban đầu:

~~~text
Orders = {}
Customers = {}
~~~

Một batch chứa:

~~~text
ΔOrders = +1 × (O1, C1, 100)
ΔCustomers = +1 × (C1, "Lan")
~~~

Hai quan hệ sau batch đều có một record. Joined view phải chứa:

~~~text
(O1, "Lan", 100)
~~~

Thành phần ΔOrders ⋈ ΔCustomers tạo ra cặp này. Nếu chỉ join delta Orders với Customers cũ và Orders cũ với delta Customers, cả hai đều rỗng và kết quả bị bỏ sót.

## 6. Index và phạm vi cập nhật join

Incremental join hiệu quả khi hệ thống có thể tìm nhanh các tuple khớp khóa join.

Với join theo customerId, có thể duy trì:

~~~text
ordersByCustomer[customerId] -> orders
customersById[customerId]    -> customer
~~~

Khi order thay đổi:

1. Tìm customer bằng customerId.
2. Nếu customer tồn tại, tạo joined row.
3. Nếu order cũ đã có trong view, retract joined row cũ.
4. Cập nhật index và view.

Khi customer thay đổi:

1. Tìm tất cả order có customerId tương ứng.
2. Retract joined row với customer cũ.
3. Cập nhật customer index.
4. Insert joined row với customer mới cho từng order liên quan.

### Chi phí cập nhật phụ thuộc fan-out

Nếu customer có 2 order, đổi tên customer chỉ ảnh hưởng 2 joined rows. Nếu customer có 10 triệu order, cùng một thay đổi có thể ảnh hưởng 10 triệu kết quả.

Incremental maintenance không loại bỏ chi phí của một thay đổi có phạm vi ảnh hưởng rất lớn. Nó chỉ tránh tính lại phần không liên quan.

### Java 17: duy trì join theo khóa

Ví dụ dưới đây giữ index hai phía và phát retraction/insertion khi order hoặc customer thay đổi. Đây là mô hình minh họa trong bộ nhớ; production cần transaction, persistence và xử lý đồng thời.

~~~java
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

record Customer(String id, String name) {}
record Order(String id, String customerId, long amount) {}
record JoinedOrder(String orderId, String customerName, long amount) {}

public class IncrementalJoin {
    private final Map<String, Customer> customers = new HashMap<>();
    private final Map<String, Order> orders = new HashMap<>();
    private final Map<String, Map<String, Order>> ordersByCustomer =
        new HashMap<>();
    private final Map<String, JoinedOrder> view = new HashMap<>();

    public void upsertCustomer(Customer next) {
        Customer previous = customers.get(next.id());
        if (previous != null) {
            for (Order order : ordersByCustomer
                    .getOrDefault(next.id(), Map.of()).values()) {
                retract(order);
            }
        }

        customers.put(next.id(), next);

        for (Order order : ordersByCustomer
                .getOrDefault(next.id(), Map.of()).values()) {
            insert(order, next);
        }
    }

    public void upsertOrder(Order next) {
        Order previous = orders.get(next.id());
        if (previous != null) {
            retract(previous);
            removeFromIndex(previous);
        }

        orders.put(next.id(), next);
        ordersByCustomer
            .computeIfAbsent(next.customerId(), ignored -> new LinkedHashMap<>())
            .put(next.id(), next);

        Customer customer = customers.get(next.customerId());
        if (customer != null) {
            insert(next, customer);
        }
    }

    public void deleteOrder(String orderId) {
        Order previous = orders.remove(orderId);
        if (previous == null) {
            return;
        }
        retract(previous);
        removeFromIndex(previous);
    }

    public void deleteCustomer(String customerId) {
        Customer previous = customers.remove(customerId);
        if (previous == null) {
            return;
        }
        for (Order order : ordersByCustomer
                .getOrDefault(customerId, Map.of()).values()) {
            retract(order);
        }
        // Orders vẫn được giữ trong index; nếu customer được thêm lại,
        // upsertCustomer sẽ tạo lại các joined rows tương ứng.
    }

    private void removeFromIndex(Order order) {
        Map<String, Order> byCustomer =
            ordersByCustomer.get(order.customerId());
        if (byCustomer != null) {
            byCustomer.remove(order.id());
            if (byCustomer.isEmpty()) {
                ordersByCustomer.remove(order.customerId());
            }
        }
    }

    private void retract(Order order) {
        JoinedOrder old = view.remove(order.id());
        if (old != null) {
            System.out.println("- " + old);
        }
    }

    private void insert(Order order, Customer customer) {
        JoinedOrder joined = new JoinedOrder(
            order.id(), customer.name(), order.amount()
        );
        view.put(order.id(), joined);
        System.out.println("+ " + joined);
    }

    public static void main(String[] args) {
        IncrementalJoin join = new IncrementalJoin();
        join.upsertCustomer(new Customer("C1", "Lan"));
        join.upsertOrder(new Order("O1", "C1", 100));
        join.upsertCustomer(new Customer("C1", "Linh"));
        join.deleteOrder("O1");
    }
}
~~~

Trình tự output chính:

~~~text
+ JoinedOrder[orderId=O1, customerName=Lan, amount=100]
- JoinedOrder[orderId=O1, customerName=Lan, amount=100]
+ JoinedOrder[orderId=O1, customerName=Linh, amount=100]
- JoinedOrder[orderId=O1, customerName=Linh, amount=100]
~~~

Khi customer đổi tên, code tìm các order theo index, retract joined row cũ rồi insert row mới. Khi order bị xóa, joined row cũng được retract và index được cập nhật.

Ví dụ này giả định orderId là khóa duy nhất và inner join. Nếu customer chưa tồn tại, order được lưu trong index nhưng chưa có joined row; khi customer được thêm, upsertCustomer sẽ tạo joined row cho các order đang chờ.

## 7. Delete, update và outer join

### Delete trong inner join

Một joined row tồn tại khi cả hai phía có tuple khớp. Nếu xóa một order, chỉ những joined rows chứa order đó bị retract. Nếu xóa customer, tất cả joined rows phụ thuộc customer đó bị retract.

Với bag semantics, nếu có nhiều tuple cùng khóa ở hai phía, số joined tuple là tích số lần xuất hiện:

\[
count(R \bowtie S)_{k} = count(R)_{k} \times count(S)_{k}
\]

Xóa một tuple phía R phải retract đúng số tuple đang khớp ở S; không thể giả định mỗi key chỉ có một row nếu schema không bảo đảm uniqueness.

### Outer join có null-extended row

Left outer join giữ row bên trái ngay cả khi không có row bên phải:

~~~sql
SELECT o.order_id, c.name
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id;
~~~

Nếu order O1 chưa có customer tương ứng, view chứa (O1, NULL). Khi customer xuất hiện, phải:

1. Retract (O1, NULL).
2. Insert (O1, customerName).

Nếu customer bị xóa và không còn match nào, phải:

1. Retract các joined rows có customer.
2. Insert lại (O1, NULL) cho từng order bên trái còn tồn tại.

### Vì sao cần match count?

Với một key, hệ thống có thể duy trì số tuple bên phải đang khớp với mỗi tuple bên trái. Chuyển trạng thái:

- Match count 0 → positive: retract null-extended row và phát các joined rows.
- Match count positive → 0: retract joined rows và phát null-extended row.
- Match count vẫn dương: cập nhật các joined rows bị ảnh hưởng theo delta.

Outer join vì vậy cần state bổ sung để biết khi nào phải tạo hoặc loại bỏ hàng có NULL. Không thể áp dụng nguyên xi logic inner join.

### Semi join và anti join

- **Semi join:** phát tuple bên trái nếu có ít nhất một match bên phải.
- **Anti join:** phát tuple bên trái nếu không có match bên phải.

Khi match count đổi từ 0 sang 1 hoặc từ 1 sang 0, kết quả semi/anti join thay đổi. Nếu chỉ đếm tuple match mà không theo dõi chuyển trạng thái 0/non-zero, có thể phát kết quả lặp hoặc bỏ sót retraction.

## 8. Group key thay đổi và nhiều view phụ thuộc

Update có thể đổi cả giá trị lẫn group key:

~~~text
Old: (order-9, customer-A, amount=100)
New: (order-9, customer-B, amount=120)
~~~

Đối với aggregate theo customer:

~~~text
customer-A: count -= 1, sum -= 100
customer-B: count += 1, sum += 120
~~~

Đối với join view, cần retract kết quả cũ theo customer-A rồi insert kết quả mới theo customer-B. Chỉ cập nhật amount mà bỏ qua key change sẽ để lại kết quả sai ở cả hai nhóm.

### Delta lan truyền qua đồ thị

~~~mermaid
flowchart TD
    O["Orders changes"] --> J["Join Orders-Customers"]
    C["Customers changes"] --> J
    J --> A["Aggregate by customer"]
    J --> D["Dashboard detail view"]
    A --> R["Revenue summary"]
~~~

Khi join phát delta có dấu, aggregate downstream có thể tiêu thụ delta đó bằng cùng quy tắc count/sum. Đây là lợi ích của dataflow: delta được truyền qua các node thay vì yêu cầu từng view tự quét lại nguồn.

Nếu một node downstream có nhiều input, phải xác định transaction boundary và thứ tự áp dụng delta để tránh trạng thái tạm thời bị quan sát như kết quả cuối.

### Fan-out và nhiều subscriber của một delta

Một delta có thể cập nhật nhiều view độc lập. Mỗi nhánh cần checkpoint/offset riêng hoặc một cơ chế commit chung để bảo đảm không có nhánh bị bỏ sót khi process crash.

Nếu một nhánh chậm, backpressure có thể làm chậm upstream hoặc runtime phải lưu delta bền vững cho nhánh đó. Không được xóa delta chỉ vì một nhánh đã xử lý xong nếu nhánh khác vẫn cần nó.

## 9. Tính đúng đắn: incremental result phải bằng recomputation

Tính đúng đắn cốt lõi:

\[
IncrementalView(R, \Delta R) = FullView(R + \Delta R)
\]

Với join hoặc graph nhiều quan hệ, so sánh kết quả incremental sau transaction với kết quả full query trên snapshot mới.

### Differential validation

Một quy trình kiểm tra:

1. Tạo snapshot nguồn ban đầu R.
2. Tính full view từ R làm baseline.
3. Sinh một chuỗi delta insert/delete/update.
4. Áp dụng từng delta vào incremental state.
5. Đồng thời áp dụng delta vào bản sao nguồn.
6. Tính full view từ nguồn mới.
7. So sánh nội dung và multiplicity của hai kết quả.

Không chỉ so sánh tổng số row. Hai kết quả có thể cùng cardinality nhưng khác giá trị hoặc khác số lần xuất hiện của tuple.

### Invariant cho aggregate

- Count không âm.
- Sum bằng tổng đóng góp của các record đang tồn tại.
- Average bằng sum/count khi count > 0.
- Distinct count bằng số value có reference count dương.
- Min/max bằng cực trị của multiset hiện hành.
- Nhóm có count bằng 0 được xử lý theo semantics đã định.

### Invariant cho join

- Mỗi joined tuple có đủ tuple đầu vào khớp join predicate.
- Delete một tuple retract đúng số kết quả phụ thuộc.
- Update retract kết quả cũ trước khi insert kết quả mới theo transaction semantics.
- Join nhiều bản ghi cùng key giữ đúng multiplicity.
- Outer join tạo NULL row đúng khi match count bằng 0.
- Delta hai phía cùng transaction không bỏ sót thành phần giao.

## 10. Transaction, ordering và idempotency

Incremental maintenance cập nhật nhiều cấu trúc state cùng lúc:

- Source relation hoặc changelog offset.
- Aggregate state.
- Join index.
- Materialized view.
- Checkpoint hoặc commit marker.

Nếu process crash giữa các bước, các cấu trúc có thể không nhất quán. Ví dụ aggregate đã cộng 100 nhưng offset chưa commit; sau restart cùng delta được replay và tổng tăng thêm 100 lần nữa.

### Các cách bảo vệ

- Áp dụng delta và cập nhật offset trong cùng transaction nếu backend hỗ trợ.
- Dùng transaction ID hoặc change sequence để nhận diện delta đã áp dụng.
- Lưu changelog của state để phục hồi.
- Dùng idempotent upsert theo khóa và version.
- Đặt checkpoint barrier nhất quán qua các node liên quan.
- Rebuild view từ snapshot/changelog khi state không thể phục hồi an toàn.

### Thứ tự delta

Hai delta cùng một key có thể không giao hoán nếu operator có state phụ thuộc thứ tự, ví dụ cập nhật last-seen hoặc session boundary. Với sum/count thuần túy, phép cộng delta có thể giao hoán về mặt số học, nhưng việc commit và duplicate vẫn cần quản lý.

Nếu nguồn có sequence number, cần xác định:

- Có chấp nhận gap không?
- Có buffer để chờ sequence còn thiếu không?
- Delta cũ tới muộn có bị bỏ qua hay phải replay?
- Một transaction gồm nhiều sequence được áp dụng nguyên tử hay không?

## 11. Chi phí, tối ưu và khi nào nên rebuild

Chi phí incremental maintenance phụ thuộc số tuple bị ảnh hưởng, index và cấu trúc state.

| Thay đổi | Công việc gia tăng điển hình |
|---|---|
| Insert một order | Tra customer theo key, thêm một joined row, cập nhật một aggregate group |
| Delete một order | Tra joined row cũ, retract, trừ đóng góp khỏi group |
| Update tên customer | Tìm mọi order của customer, retract và insert joined rows tương ứng |
| Delete giá trị min | Tìm cực trị tiếp theo từ multiset/index hoặc quét lại nhóm |
| Thay đổi key của nhiều tuple | Rút đóng góp ở group cũ và thêm vào group mới |

### Chọn index

- Hash index phù hợp equality join và lookup theo key.
- Ordered index hỗ trợ range query, min/max và truy vấn theo thứ tự.
- Inverted index ánh xạ value tới tập tuple chứa value.
- Reference count hỗ trợ distinct và outer/semi/anti join state.

Index làm tăng write amplification, bộ nhớ và công việc duy trì. Chỉ tạo index cho đường truy vấn/cập nhật cần thiết.

### Khi nào full recomputation hợp lý?

- Delta quá lớn so với toàn bộ relation.
- Một thay đổi ảnh hưởng gần như mọi nhóm hoặc joined row.
- Aggregate state bị hỏng hoặc thiếu old value.
- Logic view thay đổi, cần rebuild theo định nghĩa mới.
- Đối chiếu định kỳ để phát hiện drift hoặc bug.

Một chiến lược thường dùng là incremental update cho độ trễ thấp, sau đó chạy reconciliation/rebuild định kỳ hoặc khi phát hiện sai lệch.

## 12. Java 17: incremental aggregate với signed delta

Ví dụ sau duy trì count và sum theo customer. Trọng số dương thêm đóng góp; trọng số âm rút đóng góp. Average được suy ra từ sum/count.

~~~java
import java.util.HashMap;
import java.util.Map;

record Sale(String orderId, String customerId, long amount) {}

class AggregateState {
    long count;
    long sum;

    void apply(Sale sale, long weight) {
        long nextCount = Math.addExact(count, weight);
        long nextSum = Math.addExact(
            sum, Math.multiplyExact(sale.amount(), weight)
        );

        if (nextCount < 0) {
            throw new IllegalStateException("Negative count");
        }
        if (nextCount == 0 && nextSum != 0) {
            throw new IllegalStateException("Empty group has non-zero sum");
        }
        count = nextCount;
        sum = nextSum;
    }

    double average() {
        if (count == 0) {
            throw new IllegalStateException("Average of empty group");
        }
        return (double) sum / count;
    }
}

public class IncrementalAggregate {
    private final Map<String, AggregateState> groups = new HashMap<>();

    public void apply(Sale sale, long weight) {
        AggregateState state = groups.get(sale.customerId());
        if (state == null) {
            if (weight < 0) {
                throw new IllegalStateException("Delete for unknown group");
            }
            state = new AggregateState();
        }
        state.apply(sale, weight);

        if (state.count == 0) {
            groups.remove(sale.customerId());
            System.out.println("Remove empty group " + sale.customerId());
        } else {
            groups.put(sale.customerId(), state);
            System.out.printf(
                "%s count=%d sum=%d avg=%.2f%n",
                sale.customerId(), state.count, state.sum, state.average()
            );
        }
    }

    public static void main(String[] args) {
        IncrementalAggregate aggregate = new IncrementalAggregate();
        Sale first = new Sale("O1", "A", 100);
        Sale second = new Sale("O2", "A", 50);

        aggregate.apply(first, +1);
        aggregate.apply(second, +1);
        aggregate.apply(first, -1); // Delete/retract O1.
        Sale updatedSecond = new Sale("O2", "A", 70);
        aggregate.apply(second, -1); // Retract old amount 50.
        aggregate.apply(updatedSecond, +1); // Insert new amount 70.
    }
}
~~~

Đối với update O2 từ 50 thành 70, code rút tuple cũ rồi thêm tuple mới. Trong ứng dụng thực tế nên cung cấp một phương thức update nhận old/new và áp dụng hai delta trong cùng transaction để không để downstream quan sát trạng thái giữa chừng.

Ví dụ chỉ minh họa count/sum. Distinct/min/max cần state bổ sung như reference count hoặc ordered multiset đã mô tả ở phần 4.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ phát insert delta | Delete/update làm aggregate tăng sai | Dùng signed delta và old value |
| Chỉ lưu average | Không thể cập nhật chính xác khi xóa | Lưu sum và count |
| Đếm distinct bằng counter đơn | Xóa một duplicate làm mất value vẫn còn tồn tại | Reference count theo value |
| Chỉ lưu min/max hiện tại | Xóa cực trị không tìm được giá trị tiếp theo | Ordered multiset/index hoặc recompute nhóm |
| Bỏ thành phần giao của hai delta join | Thiếu tuple mới khi cả hai phía cùng thay đổi | Dùng công thức delta đầy đủ |
| Coi join key luôn unique | Sai multiplicity khi có duplicate | Xác định set/bag semantics và constraint |
| Không xử lý group key change | Giá trị còn nằm ở group cũ | Retract old key, insert new key |
| Cập nhật outer join như inner join | Thiếu hoặc thừa NULL-extended row | Theo dõi match count |
| Commit offset trước state | Crash có thể làm mất dữ liệu | Commit state/offset nhất quán |
| Replay delta không idempotent | Aggregate bị cộng trùng | Sequence/transaction ID/version |
| Không có index | Mỗi delta phải quét relation lớn | Duy trì index theo join/filter key |
| Không đối chiếu với full result | Drift có thể tồn tại lâu | Differential validation và rebuild định kỳ |

## 14. Bài tập vận dụng

### Bài 1 — Signed delta cho average

Một nhóm ban đầu có các giá trị [10, 20, 30]. Sau đó thêm 40, xóa 10 và cập nhật 20 thành 25. Hãy tính count, sum và average sau mỗi bước.

**Gợi ý:** lưu sum/count; update 20 thành 25 tương đương -20 + 25.

### Bài 2 — Distinct reference count

Nhóm có các giá trị [A, A, B, C, C]. Tính reference count và distinct count. Nếu xóa một A và cả hai C, distinct count còn bao nhiêu? Vì sao xóa một C chưa làm distinct count giảm?

### Bài 3 — Delta join hai phía

Ban đầu Orders và Customers đều rỗng. Một transaction thêm order (O1,C1,100) và customer (C1,Lan). Hãy tính ba thành phần của công thức delta join và xác định thành phần nào tạo joined row.

### Bài 4 — Update customer

Customer C1 đổi tên từ Lan thành Linh và có 3 order. Cần phát những retraction/insertion nào cho inner join view? Index nào giúp tránh quét toàn bộ Orders?

### Bài 5 — Outer join

Một order chưa có customer match nên view chứa (O1,NULL). Sau đó customer được thêm, rồi bị xóa. Hãy mô tả các thay đổi view ở từng bước và vai trò của match count.

### Bài 6 — Group key change

Order O9 đổi customer từ A sang B và amount từ 100 sang 120. Hãy viết signed deltas cho aggregate theo customer và joined view. Nêu cách áp dụng nguyên tử để không lộ trạng thái trung gian.

### Bài 7 — Incremental hay rebuild?

Một thay đổi tên customer ảnh hưởng 5 triệu order. So sánh chi phí incremental update bằng index với rebuild toàn bộ joined view. Những metric nào cần đo để quyết định?

### Checklist trước khi triển khai incremental view

- Change feed có insert, delete và old/new value cho update không?
- View dùng set hay bag semantics; duplicate được xử lý thế nào?
- Aggregate state có đủ thông tin để xử lý delete không?
- Distinct có reference count; min/max có cấu trúc tìm cực trị kế tiếp không?
- Join delta có xử lý trường hợp cả hai phía cùng thay đổi không?
- Join index có phù hợp key và phạm vi fan-out không?
- Update đổi group key có retract group cũ và insert group mới không?
- Outer/semi/anti join có theo dõi match count và NULL row không?
- State, view và source offset có commit nhất quán không?
- Replay có idempotent và có thể nhận diện duplicate delta không?
- Có differential test so sánh incremental result với full recomputation không?
- Có ngưỡng rebuild/reconciliation khi delta quá lớn hoặc state drift không?

Bảo trì aggregate và join theo thay đổi dựa trên việc biểu diễn mỗi insert, delete và update thành delta có dấu, rồi truyền delta qua các node để cập nhật đúng phần state bị ảnh hưởng. Count/sum/average cần state gọn; distinct/min/max cần thêm cấu trúc để xử lý xóa; join cần index và công thức delta đầy đủ, đặc biệt khi hai phía thay đổi đồng thời. Khi transaction, checkpoint và replay được thiết kế nhất quán, incremental result có thể giữ đúng semantics của full recomputation với chi phí thấp hơn nhiều trong các workload có delta nhỏ.
