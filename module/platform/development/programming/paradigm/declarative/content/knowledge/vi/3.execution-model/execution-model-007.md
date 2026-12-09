# Phụ thuộc dữ liệu và đồ thị công việc thay cho thứ tự câu lệnh tường minh

Trong chương trình mệnh lệnh, người viết thường thể hiện cách xử lý bằng một chuỗi câu lệnh: làm việc A, sau đó B, rồi C. Thứ tự này dễ hiểu khi các bước thật sự phụ thuộc nhau. Nhưng trong nhiều bài toán, một số công việc độc lập và có thể thực hiện theo bất kỳ thứ tự nào, miễn là dữ liệu hoặc điều kiện cần thiết đã sẵn sàng. Nếu ta chỉ rõ **công việc nào cần kết quả của công việc nào**, engine có thể xây dựng đồ thị phụ thuộc, chọn thứ tự hợp lệ và tận dụng khả năng chạy đồng thời.

Đây là một cách nhìn quan trọng của mô hình thực thi trong lập trình khai báo. Người viết tập trung mô tả quan hệ giữa dữ liệu, điều kiện và công việc. Engine phân tích các quan hệ đó để lập lịch. Nhờ vậy, thứ tự thực thi có thể linh hoạt theo dữ liệu đầu vào, tài nguyên và trạng thái hiện tại, trong khi kết quả vẫn phải tuân thủ ngữ nghĩa đã khai báo.

## 1. Từ chuỗi câu lệnh sang quan hệ phụ thuộc

### Thứ tự câu lệnh nói gì?

Xét một quy trình tạo báo giá:

```java
Customer customer = loadCustomer(customerId);
Inventory inventory = loadInventory(productId);
Price price = calculatePrice(customer, productId);
Quote quote = createQuote(customer, inventory, price);
```

Nhìn vào mã, ta thấy `loadCustomer` xuất hiện trước `loadInventory`. Nhưng nếu hai thao tác tải dữ liệu độc lập, thứ tự xuất hiện trong mã không nhất thiết là yêu cầu nghiệp vụ. Công việc tính giá cần thông tin khách hàng; việc tạo báo giá cần khách hàng, tồn kho và giá. Quan hệ thực sự có thể mô tả như sau:

```text
loadCustomer ───────> calculatePrice ──────┐
      |                                    |
      └────────────────────────────────────┤
                                           v
loadInventory ────────────────────────> createQuote
```

Trong đồ thị trên, `calculatePrice` phụ thuộc vào `loadCustomer`; `createQuote` chỉ được bắt đầu khi có đủ ba đầu vào. `loadCustomer` và `loadInventory` không phụ thuộc lẫn nhau nên có thể chạy đồng thời. Nếu viết một chuỗi tuần tự cứng, ta có thể vô tình bắt engine chờ một thao tác không liên quan hoàn tất trước khi bắt đầu thao tác khác.

### Đồ thị công việc là gì?

Đồ thị công việc (task graph hoặc dependency graph) biểu diễn các đơn vị xử lý và quan hệ cần có giữa chúng. Một đồ thị thường gồm:

- **Nút (node/vertex):** một tác vụ, phép biến đổi, bước tính toán, tài nguyên hoặc trạng thái cần quan sát.
- **Cạnh (edge):** quan hệ phụ thuộc giữa hai nút. Cạnh `A → B` thường có nghĩa là B cần dữ liệu, kết quả hoặc điều kiện do A cung cấp.
- **Nút nguồn:** công việc không cần kết quả từ công việc nào khác trong đồ thị.
- **Nút đích:** công việc tạo ra kết quả cuối hoặc trạng thái mà bên gọi quan tâm.

Với đồ thị phụ thuộc công việc không có chu trình, ta có đồ thị có hướng không chu trình (DAG — Directed Acyclic Graph). DAG mô tả được một tập quan hệ thứ tự từng phần: một số công việc bắt buộc phải trước công việc khác, còn các công việc không có đường phụ thuộc giữa chúng có thể được sắp xếp linh hoạt.

Điểm quan trọng là cạnh biểu diễn **điều kiện cần để thực hiện đúng**, không phải chỉ là vị trí xuất hiện trong một đoạn mã. Engine có thể chọn một thứ tự cụ thể trong số nhiều thứ tự hợp lệ.

### Thứ tự toàn phần và thứ tự từng phần

Một chuỗi câu lệnh thường tạo ra thứ tự toàn phần: A trước B, B trước C, C trước D. Đồ thị phụ thuộc chỉ yêu cầu thứ tự giữa những cặp công việc có quan hệ.

Ví dụ, nếu A và B độc lập, còn C cần cả hai, các thứ tự sau đều hợp lệ:

```text
Lịch 1: A → B → C
Lịch 2: B → A → C
Lịch 3: A và B chạy đồng thời; khi cả hai xong thì C chạy
```

Các lịch này là những cách tuyến tính hóa khác nhau của cùng một thứ tự từng phần. Chúng có thể khác thời gian hoàn thành nhưng phải giữ nguyên các quan hệ phụ thuộc và kết quả có ý nghĩa.

## 2. Các loại phụ thuộc cần nhận diện

Không phải mọi cạnh trong một đồ thị đều có cùng ý nghĩa. Khi thiết kế mô hình, hãy phân biệt các loại phụ thuộc để engine có đủ thông tin lập lịch.

### Phụ thuộc dữ liệu

Đây là loại thường gặp nhất: công việc B cần giá trị do A tạo ra.

```text
đọc tệp → phân tích dữ liệu → chuẩn hóa → ghi kết quả
```

Nếu chưa có dữ liệu đầu vào, bước phân tích không thể chạy đúng. Cạnh phụ thuộc dữ liệu thường xác định rõ ai tạo dữ liệu và ai tiêu thụ dữ liệu.

### Phụ thuộc điều khiển

Một công việc chỉ được thực hiện khi một điều kiện hoặc kết quả kiểm tra cho phép.

```text
kiểm tra đơn hàng
       |
       v
   đơn hợp lệ?
    /     \
  Có       Không
  |          |
trừ tiền   từ chối
```

Hai nhánh không nhất thiết cùng được thực hiện. Engine cần biết nhánh nào được kích hoạt dựa trên kết quả điều kiện. Phụ thuộc điều khiển thường xuất hiện trong workflow, rule engine và pipeline có nhánh.

### Phụ thuộc tài nguyên và xung đột đọc/ghi

Hai công việc có thể không truyền dữ liệu trực tiếp cho nhau nhưng vẫn không được chạy đồng thời vì cùng sửa một tài nguyên. Ví dụ, hai tác vụ cập nhật cùng một tệp, cùng một bản ghi hoặc cùng một thiết bị độc quyền.

Trong phân tích đọc/ghi, có thể gặp ba kiểu xung đột:

- **Read after write (RAW):** B cần đọc giá trị mới do A ghi. A phải hoàn thành phần ghi trước khi B đọc.
- **Write after read (WAR):** A cần đọc giá trị cũ trước khi B ghi đè lên nó.
- **Write after write (WAW):** hai lần ghi cùng một vị trí cần có thứ tự hoặc cơ chế hợp nhất rõ ràng.

Các quan hệ này rất quan trọng khi engine lập lịch song song. Nếu không khai báo hoặc không phát hiện được xung đột, lịch thực thi có thể gây race condition, mất cập nhật hoặc kết quả phụ thuộc vào thứ tự chạy.

### Phụ thuộc thứ tự và thời gian

Một số quy trình có yêu cầu về thời điểm: công việc B chỉ được bắt đầu sau một mốc thời gian, sau khi thời gian chờ kết thúc hoặc sau khi một sự kiện xảy ra. Đây là quan hệ thời gian, không đơn thuần là dữ liệu đầu ra.

Ví dụ, gửi thông báo nhắc thanh toán phải diễn ra sau khi hóa đơn được phát hành và sau thời hạn chờ. Đặc tả cần nêu rõ mốc thời gian, múi giờ, điều kiện hủy và cách xử lý khi sự kiện đến muộn.

## 3. Engine thực thi DAG như thế nào?

### Xây dựng đồ thị

Engine trước hết xác định các nút và cạnh từ truy vấn, pipeline, cấu hình hoặc workflow. Một cạnh chỉ nên được thêm khi có quan hệ cần thiết: dữ liệu đầu vào, điều kiện điều khiển hoặc ràng buộc tài nguyên. Nếu thêm cạnh không cần thiết, ta hạn chế khả năng chạy đồng thời; nếu bỏ sót cạnh bắt buộc, ta có nguy cơ chạy sai.

### Tìm các nút đã sẵn sàng

Với DAG, một nút có thể bắt đầu khi mọi phụ thuộc bắt buộc của nó đã hoàn thành hoặc đã cung cấp đủ dữ liệu theo ngữ nghĩa của engine. Một thuật toán phổ biến là theo dõi số phụ thuộc chưa hoàn tất (in-degree còn lại):

1. Đưa các nút không có phụ thuộc chưa hoàn tất vào hàng đợi sẵn sàng.
2. Chọn một nút theo chính sách lập lịch và thực thi nó.
3. Khi nút hoàn thành, cập nhật trạng thái các nút tiêu thụ kết quả của nó.
4. Nút nào đã đủ điều kiện được đưa vào hàng đợi.
5. Tiếp tục đến khi hoàn tất các nút cần thiết hoặc phát hiện lỗi.

Đây là ý tưởng nền của sắp xếp topo (topological sort) và nhiều bộ lập lịch tác vụ. Thứ tự topo hợp lệ bảo đảm mọi nút đều xuất hiện sau các phụ thuộc của nó. Một DAG có thể có nhiều thứ tự topo khác nhau.

### Lập lịch trên tài nguyên thực tế

Khi có nhiều nút sẵn sàng, engine cần quyết định nút nào chạy trước và chạy ở đâu. Nó có thể xét:

- Số lõi CPU, bộ nhớ, thiết bị hoặc giới hạn số tác vụ đồng thời.
- Chi phí ước lượng và thời gian chạy dự kiến.
- Đường găng (critical path): chuỗi phụ thuộc dài nhất quyết định thời gian hoàn thành tối thiểu trong một số mô hình.
- Mức ưu tiên, thời hạn, tính công bằng và khả năng truy cập dữ liệu.
- Chi phí truyền dữ liệu giữa máy, tiến trình hoặc vùng lưu trữ.

Số lượng công việc sẵn sàng cho biết mức song song tiềm năng. Nhưng nhiều nút độc lập không có nghĩa hệ thống luôn nên chạy tất cả cùng lúc: tài nguyên có hạn, tạo quá nhiều tác vụ có thể làm tăng tranh chấp và chi phí điều phối.

### Sơ đồ lịch thực thi minh họa

```mermaid
flowchart TD
    A[Đọc hồ sơ khách hàng] --> C[Tính giá]
    B[Đọc tồn kho] --> D[Tạo báo giá]
    C --> D
    A --> D
```

`A` và `B` có thể bắt đầu độc lập. `C` đợi `A`; `D` đợi `A`, `B` và `C`. Nếu `A` mất nhiều thời gian, `B` vẫn có thể hoàn thành trong lúc đó. Engine không cần giữ một luồng thực thi đứng yên chỉ vì một bước trước đó trong văn bản chưa kết thúc.

### Đồ thị không đồng nghĩa với chạy song song

Đồ thị biểu diễn khả năng và ràng buộc. Việc có thực thi song song hay không còn phụ thuộc engine, cấu hình, kích thước dữ liệu, tài nguyên và chính sách. Engine có thể chạy một lịch tuần tự hợp lệ trên một máy nhỏ; hoặc chạy nhiều nút trên nhiều worker khi có tài nguyên.

Ngoài ra, một số engine xử lý theo kiểu streaming: nút tiêu thụ có thể bắt đầu nhận dữ liệu ngay khi nút sản xuất phát ra phần đầu tiên, không nhất thiết chờ toàn bộ công việc trước hoàn tất. Khi đó cạnh biểu diễn luồng dữ liệu và quy tắc backpressure, buffer, thứ tự phần tử cũng trở nên quan trọng.

## 4. Đồ thị phụ thuộc trong các mô hình khai báo

### SQL: kế hoạch truy vấn là một đồ thị phép toán

Người viết SQL mô tả dữ liệu cần lấy, điều kiện lọc, phép kết hợp và phép tổng hợp. Cơ sở dữ liệu phân tích truy vấn thành biểu diễn logic, rồi chọn kế hoạch vật lý. Kế hoạch thường gồm các toán tử như scan, filter, join, aggregate và sort được kết nối theo luồng dữ liệu.

Ví dụ:

```sql
SELECT c.region, SUM(o.total_amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
GROUP BY c.region;
```

Một kế hoạch có thể đọc `orders`, lọc đơn đã thanh toán, kết hợp với `customers`, rồi nhóm theo vùng. Bộ tối ưu hóa có thể thay đổi thứ tự join hoặc đẩy phép lọc xuống gần nguồn dữ liệu nếu phép biến đổi bảo toàn kết quả. Người viết không quy định chính xác thứ tự các toán tử vật lý; engine chọn dựa trên ngữ nghĩa và ước lượng chi phí.

Điều đó không có nghĩa engine được tự do đổi mọi thứ. Một phép biến đổi chỉ hợp lệ nếu giữ nguyên ngữ nghĩa SQL, bao gồm quy tắc `NULL`, phép nối, bản ghi trùng, thứ tự được yêu cầu và ranh giới transaction. Nếu truy vấn yêu cầu thứ tự bằng `ORDER BY`, engine phải bảo đảm thứ tự đó dù có thể chọn thuật toán sắp xếp khác.

### Java Stream: pipeline thể hiện phụ thuộc giữa các phép biến đổi

Pipeline Stream mô tả các bước biến đổi dữ liệu:

```java
List<String> result = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
```

Các thao tác có quan hệ dữ liệu: `map` nhận phần tử đã qua `filter`; `distinct` nhận giá trị tên; `sorted` sắp xếp các tên đã lọc trùng. Các thao tác trung gian thường được thực thi lười khi có terminal operation như `toList()`.

Tuy nhiên, pipeline không phải lúc nào cũng được chuyển thành một DAG có thể chạy mọi phép toán độc lập. Nhiều thao tác xử lý theo luồng phần tử, còn `sorted` và `distinct` có thể cần trạng thái hoặc phải quan sát nhiều phần tử. `parallelStream()` cho phép xử lý song song khi phù hợp, nhưng kết quả và hiệu năng còn phụ thuộc encounter order, đặc tính của collector, tác dụng phụ và chi phí chia/gộp dữ liệu.

Nếu nghiệp vụ yêu cầu thứ tự gặp ban đầu, cần chọn thao tác giữ thứ tự. Nếu kết quả không cần thứ tự, có thể cân nhắc bỏ ràng buộc thứ tự để tăng linh hoạt. Không nên dùng tác dụng phụ trong `map` hoặc `filter` để ngầm điều khiển thứ tự, vì điều đó làm quan hệ phụ thuộc khó nhận diện và có thể sai khi chạy song song.

### Logic và constraint: phụ thuộc trong suy luận và tìm kiếm

Trong lập trình logic, ta khai báo các sự kiện và quy tắc. Một quy tắc có thể cần kết quả do quy tắc khác suy ra. Engine xây dựng quan hệ phụ thuộc giữa các mệnh đề, áp dụng phép hợp nhất, lan truyền ràng buộc hoặc chiến lược tìm kiếm để suy ra kết quả.

Ví dụ:

```text
eligible(X) :- member(X), active(X), not suspended(X).
priority(X) :- eligible(X), high_value(X).
```

Quy tắc `priority(X)` phụ thuộc vào `eligible(X)` và `high_value(X)`; `eligible(X)` lại phụ thuộc vào các điều kiện thành viên, trạng thái hoạt động và trạng thái tạm khóa. Engine suy luận dựa trên quan hệ này, không phải vì các quy tắc xuất hiện theo thứ tự trong tệp.

Trong constraint programming, các biến liên kết qua các ràng buộc. Khi miền giá trị của một biến bị thu hẹp, engine có thể truyền hệ quả sang biến khác. Một ràng buộc có thể ảnh hưởng ngược lại nhiều biến; vì vậy đồ thị ràng buộc thường biểu diễn quan hệ hai chiều và không nhất thiết là DAG. Engine có thể dùng lan truyền, phân nhánh và quay lui để tìm nghiệm.

Nếu quy tắc đệ quy hoặc đồ thị phụ thuộc có chu trình, engine cần ngữ nghĩa thích hợp như tính điểm bất động (fixed point), lặp đến khi không còn thông tin mới hoặc chiến lược tìm kiếm. Không thể áp dụng sắp xếp topo đơn giản cho một đồ thị có chu trình rồi giả định mọi nút sẽ chạy đúng một lần.

### DSL và workflow: khai báo điều kiện chạy

Một DSL cho workflow có thể mô tả tác vụ và điều kiện phụ thuộc:

```yaml
tasks:
  fetch_customer:
    action: load_customer
  fetch_inventory:
    action: load_inventory
  calculate_price:
    action: calculate_price
    needs: [fetch_customer]
  create_quote:
    action: create_quote
    needs: [fetch_customer, fetch_inventory, calculate_price]
```

Đây là ví dụ minh họa cấu trúc, không phải cú pháp bắt buộc của một engine cụ thể. Trường `needs` thể hiện phụ thuộc; engine workflow có thể chạy hai tác vụ tải dữ liệu độc lập và chờ đủ đầu vào trước khi tạo báo giá.

Một DSL tốt cần xác định rõ ý nghĩa của cạnh: phụ thuộc vào việc tác vụ trước bắt đầu, hoàn tất, thành công hay chỉ cần phát ra một sự kiện? Cũng cần quy định cách xử lý khi một tác vụ thất bại, được thử lại, bị hủy hoặc bị bỏ qua.

### Desired state: quan hệ giữa tài nguyên và trạng thái

Trong mô hình desired state, người dùng khai báo trạng thái cuối cần đạt, chẳng hạn một dịch vụ cần ba bản sao và phụ thuộc vào một cấu hình mạng. Controller quan sát trạng thái thực tế, xác định tài nguyên nào chưa sẵn sàng và điều chỉnh theo các quan hệ phụ thuộc.

Ví dụ, một ứng dụng chỉ có thể sẵn sàng khi cấu hình đã được tạo, thông tin bí mật đã sẵn sàng và dịch vụ lưu trữ có thể truy cập. Những quan hệ này giúp controller biết thứ tự điều chỉnh hợp lý. Tuy nhiên, trạng thái mong muốn thường được duy trì liên tục qua vòng reconcile, không phải một DAG chỉ chạy một lần. Khi một tài nguyên thay đổi hoặc bị xóa, controller có thể phải tính lại các phụ thuộc.

## 5. Khi nào có thể thay đổi thứ tự thực thi?

Engine chỉ được đổi thứ tự nếu kết quả quan sát được vẫn phù hợp với ngữ nghĩa. Hai công việc có thể hoán đổi khi không có quan hệ phụ thuộc dữ liệu, điều khiển, tài nguyên hoặc tác dụng phụ buộc một thứ tự cụ thể.

### Những trường hợp thường có thể sắp xếp linh hoạt

- Hai truy vấn đọc độc lập từ các nguồn dữ liệu riêng.
- Hai phép tính thuần (pure computation) chỉ đọc đầu vào bất biến và tạo đầu ra riêng.
- Hai nhánh pipeline không chia sẻ trạng thái có thể thay đổi.
- Các phép join có thể đổi thứ tự khi phép biến đổi tương đương và điều kiện SQL cho phép.
- Các công việc build độc lập có thể chạy đồng thời sau khi đầu vào của chúng sẵn sàng.

### Những trường hợp cần giữ thứ tự

- Bước B cần giá trị mới do A tạo ra.
- Hai tác vụ ghi cùng tài nguyên và kết quả phụ thuộc vào thứ tự ghi.
- Một tác vụ phát thông báo chỉ được chạy sau khi giao dịch đã commit.
- Một phép tính phụ thuộc vào thứ tự encounter hoặc yêu cầu thứ tự đầu ra.
- Có tác dụng phụ bên ngoài như gửi email, trừ tiền hoặc gọi API không idempotent.

Ví dụ, `validateOrder` và `calculateTax` có thể chạy đồng thời nếu cả hai chỉ đọc dữ liệu đơn hàng bất biến. `chargePayment` phải đợi đơn hàng được xác thực và số tiền cuối cùng được tính. `sendConfirmation` phải đợi giao dịch thanh toán được xác nhận thành công. Nếu chỉ nhìn tên các bước mà không mô tả các điều kiện này, engine có thể lập lịch sai.

### Tác dụng phụ làm tăng phụ thuộc

Một hàm thuần cho cùng đầu vào luôn tạo cùng đầu ra và không sửa trạng thái bên ngoài. Các hàm như vậy dễ sắp xếp lại, song song và kiểm thử. Ngược lại, hàm đọc/ghi trạng thái toàn cục, cập nhật tệp, ghi cơ sở dữ liệu hoặc gọi dịch vụ bên ngoài có thể tạo ra phụ thuộc ẩn.

Nếu một workflow có hai bước cùng cập nhật số dư tài khoản, ta phải quy định cơ chế tuần tự hóa, transaction, khóa hoặc phép cập nhật nguyên tử. Chỉ khai báo rằng hai bước độc lập không làm cho chúng an toàn khi chạy đồng thời.

## 6. Chu trình, lặp và điểm bất động

DAG phù hợp với công việc có quan hệ phụ thuộc không chu trình. Nhưng không phải mọi mô hình khai báo đều chỉ có DAG.

Một chu trình trong đồ thị có thể có hai ý nghĩa:

1. **Lỗi mô hình:** A đợi B, B đợi C và C lại đợi A; không có bước nào có thể bắt đầu. Với workflow tác vụ thông thường, đây thường là lỗi cần phát hiện trước khi chạy.
2. **Vòng lặp có chủ đích:** kết quả của vòng hiện tại trở thành đầu vào vòng kế tiếp, cho đến khi đạt điều kiện dừng hoặc điểm bất động.

Ví dụ, một hệ thống tính toán phụ thuộc giữa các trang có thể lặp để cập nhật điểm cho đến khi các giá trị ổn định. Engine cần định nghĩa điểm bắt đầu, cách cập nhật, điều kiện hội tụ và giới hạn số vòng lặp.

Trong controller desired state, vòng reconcile lặp lại là cơ chế bình thường: quan sát trạng thái thực tế, tính sai lệch, áp dụng thay đổi, rồi quan sát lại. Mục tiêu là hội tụ về trạng thái mong muốn. Nếu các controller liên tục ghi đè lẫn nhau hoặc mục tiêu thay đổi liên tục, hệ thống có thể dao động thay vì hội tụ.

Vì vậy, không nên kết luận mọi chu trình đều sai. Cần xác định mô hình có hỗ trợ đệ quy hoặc lặp hay không, và ngữ nghĩa dừng được quy định thế nào. Một DAG scheduler đơn giản không tự động hiểu được ý nghĩa của vòng lặp.

## 7. Lỗi, thử lại và tính xác định của lịch

Khi một nút thất bại, các nút phụ thuộc vào nó thường phải chờ, bị bỏ qua hoặc chuyển sang nhánh xử lý lỗi. Cách xử lý là một phần của đặc tả thực thi.

### Lan truyền lỗi và chính sách thử lại

Một engine có thể hỗ trợ:

- Dừng các công việc phụ thuộc vào nút thất bại.
- Chạy nhánh xử lý lỗi hoặc tác vụ bù trừ (compensation).
- Thử lại sau khoảng thời gian chờ với số lần giới hạn.
- Tiếp tục các nhánh độc lập không bị ảnh hưởng.
- Hủy các công việc không còn cần thiết khi kết quả đích đã đủ.

Thử lại có thể khiến tác dụng phụ xảy ra nhiều lần. Ví dụ, nếu yêu cầu thanh toán đã được gửi tới cổng thanh toán nhưng phản hồi bị mất, chạy lại cùng thao tác có thể trừ tiền hai lần. Những tác vụ như vậy cần idempotency key, kiểm tra trạng thái giao dịch hoặc cơ chế khử trùng lặp.

### Kết quả xác định và thứ tự hoàn tất

Khi nhiều nút chạy song song, thứ tự hoàn tất có thể thay đổi giữa các lần chạy. Nếu mỗi nút tạo một kết quả độc lập và phép tổng hợp có tính kết hợp, engine có thể gộp kết quả theo nhiều thứ tự. Nhưng nếu thao tác phụ thuộc thứ tự hoặc có làm tròn số, kết quả có thể khác.

Ví dụ, phép cộng số nguyên trong phạm vi không tràn thường có tính kết hợp. Phép cộng số thực dấu phẩy động có thể cho sai khác nhỏ do thứ tự cộng. Nếu kết quả phải tái lập chính xác, đặc tả cần quy định chiến lược tổng hợp hoặc mức sai số chấp nhận.

Tương tự, nếu kết quả đầu ra là danh sách, thứ tự phần tử phải được quy định riêng. Chạy song song không tự bảo đảm thứ tự hoàn tất là thứ tự đầu vào. Có thể cần gắn chỉ số, sắp xếp cuối cùng hoặc dùng API bảo toàn encounter order.

### Quan sát đồ thị khi vận hành

Để hiểu tại sao một workflow chậm hoặc bị treo, cần quan sát:

- Nút nào đang chờ và những phụ thuộc nào chưa hoàn tất.
- Nút nào đang chạy, chạy ở worker nào và dùng tài nguyên gì.
- Thời gian chờ, thời gian chạy, số lần thử lại và nguyên nhân lỗi.
- Đường găng và các nút tạo nút thắt cổ chai.
- Nút nào không thể được kích hoạt vì nhánh điều kiện không được chọn.

Với SQL, có thể xem execution plan; với workflow, xem DAG run và log từng task; với controller, xem sự kiện reconcile và trạng thái tài nguyên. Quan sát được quan hệ phụ thuộc giúp chẩn đoán tốt hơn việc chỉ nhìn một dòng lỗi cuối cùng.

## 8. Cách thiết kế đồ thị công việc đáng tin cậy

### Bước 1: Xác định đơn vị công việc

Chia quy trình thành các nút có đầu vào, đầu ra và trách nhiệm rõ ràng. Tránh tạo nút quá lớn khiến không quan sát được tiến độ, nhưng cũng tránh chia quá nhỏ đến mức chi phí điều phối lớn hơn công việc thực tế.

### Bước 2: Khai báo mọi phụ thuộc thật sự

Với mỗi nút, xác định dữ liệu nào cần có, điều kiện nào phải đúng, tài nguyên nào được sử dụng và tác dụng phụ nào có thể xảy ra. Ghi nhận cả phụ thuộc ẩn do chia sẻ trạng thái. Không dựa vào thứ tự dòng trong cấu hình để ngầm biểu đạt điều kiện bắt buộc.

### Bước 3: Phân biệt phụ thuộc hoàn tất và phụ thuộc dữ liệu sẵn sàng

Trong xử lý theo lô, B có thể phải đợi A hoàn tất toàn bộ. Trong xử lý streaming, B có thể tiêu thụ dữ liệu ngay khi A phát ra từng phần. Đặc tả phải nói rõ điểm đồng bộ, kích thước buffer, chính sách backpressure và cách xử lý dữ liệu đến muộn nếu các yếu tố đó ảnh hưởng đến kết quả.

### Bước 4: Kiểm tra chu trình và đường đi

Với workflow yêu cầu DAG, kiểm tra chu trình trước khi thực thi. Xác định các nút không thể tiếp cận, nút không có đường tới kết quả đích và các phụ thuộc không cần thiết. Với mô hình có lặp, xác định điều kiện hội tụ, giới hạn và cách xử lý khi không hội tụ.

### Bước 5: Xác định chính sách lập lịch

Quy định giới hạn đồng thời, mức ưu tiên, timeout, retry, cancellation, xử lý lỗi và tính công bằng. Nếu tác vụ cần tài nguyên độc quyền, khai báo giới hạn để tránh tranh chấp. Không tối đa hóa song song bằng mọi giá; hãy cân bằng thông lượng, độ trễ và chi phí.

### Bước 6: Kiểm thử cả kết quả và lịch

Kiểm tra kết quả cuối, bất biến dữ liệu, thứ tự bắt buộc và hành vi khi lỗi. Cố tình làm chậm một nhánh để xác nhận nhánh độc lập vẫn chạy được; làm lỗi một nút để kiểm tra lan truyền lỗi; chạy nhiều lần để phát hiện phụ thuộc thứ tự không được khai báo. Đo thời gian thực tế và so sánh với đường găng dự kiến.

## 9. Những hiểu lầm thường gặp

**“Đồ thị phụ thuộc luôn quyết định một thứ tự duy nhất.”** Không đúng. DAG thường có nhiều thứ tự topo. Engine chọn một lịch phù hợp trong số đó.

**“Hai nút không có cạnh nối trực tiếp thì luôn chạy đồng thời được.”** Chưa chắc. Chúng có thể cùng tranh chấp một tài nguyên hoặc có tác dụng phụ chung chưa được biểu diễn thành cạnh.

**“Khai báo đồ thị nghĩa là engine sẽ tự động chạy song song.”** Không đúng. Đồ thị cho biết công việc nào có thể sẵn sàng; tài nguyên và chính sách lập lịch quyết định mức song song thực tế.

**“Mọi đồ thị phụ thuộc đều phải là DAG.”** Không đúng. Workflow tác vụ một lần thường yêu cầu DAG, nhưng suy luận đệ quy, constraint và reconcile có thể chứa chu trình với ngữ nghĩa lặp hoặc điểm bất động.

**“Chỉ cần thứ tự câu lệnh là đủ để mô tả phụ thuộc.”** Không phải lúc nào cũng vậy. Thứ tự văn bản có thể tạo ràng buộc thừa và che khuất công việc độc lập; ngược lại, tác dụng phụ ẩn có thể tạo phụ thuộc mà thứ tự hiện tại chưa mô tả an toàn.

**“Thứ tự hoàn tất cũng là thứ tự kết quả.”** Không đúng. Khi chạy đồng thời, các nút có thể hoàn tất theo thứ tự khác nhau. Nếu thứ tự đầu ra quan trọng, cần khai báo và bảo đảm riêng.

## 10. Tự kiểm tra mức độ hiểu

1. Trong quy trình tạo báo giá, vì sao tải hồ sơ khách hàng và tải tồn kho có thể chạy đồng thời, còn bước tạo báo giá phải đợi các kết quả cần thiết?
2. Phân biệt phụ thuộc dữ liệu, phụ thuộc điều khiển và phụ thuộc tài nguyên bằng một ví dụ cho mỗi loại.
3. Vì sao một DAG có thể có nhiều thứ tự topo hợp lệ? Các lịch đó cần bảo toàn điều gì?
4. Một workflow có chu trình. Làm thế nào phân biệt lỗi phụ thuộc với một phép tính lặp có chủ đích?
5. Vì sao hai tác vụ cùng ghi một tài nguyên có thể không an toàn khi chạy song song dù không truyền dữ liệu trực tiếp cho nhau?
6. Nếu một workflow gửi thanh toán bị timeout và được thử lại, cần cơ chế nào để tránh thực hiện tác dụng phụ hai lần?
7. Trong Java Stream hoặc SQL, những yêu cầu nào về thứ tự đầu ra cần được biểu đạt tường minh?

Hãy nhìn một chương trình khai báo như một tập quan hệ phụ thuộc có ngữ nghĩa. Khi các quan hệ đó được mô tả đầy đủ, engine có thể chọn lịch thực thi linh hoạt, chạy các công việc độc lập và xử lý lỗi có kiểm soát mà vẫn giữ đúng kết quả mà đặc tả yêu cầu.
