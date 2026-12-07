# Đồ thị logic và đồ thị thực thi vật lý

Trong lập trình **dataflow**, ta mô tả một quá trình xử lý bằng đồ thị: **nút** biểu diễn nguồn dữ liệu, phép biến đổi, phép ghép hoặc đích nhận kết quả; **cạnh** biểu diễn cách dữ liệu hoặc phụ thuộc đi từ nút này sang nút khác. Tuy nhiên, đồ thị dùng để **diễn đạt bài toán** không nhất thiết giống đồ thị mà hệ thống **thực sự chạy** trên CPU, luồng, tiến trình hay máy chủ.

Hai mức biểu diễn cần phân biệt là:

- **Đồ thị logic (logical dataflow graph):** thể hiện dữ liệu phải được xử lý *như thế nào về mặt ý nghĩa* và kết quả phụ thuộc vào những bước nào.
- **Đồ thị thực thi vật lý (physical execution graph):** thể hiện các toán tử được triển khai thành những tác vụ cụ thể *ra sao*: bao nhiêu bản sao, dùng thuật toán gì, ghép/tách bước nào, phân vùng và truyền dữ liệu thế nào, chạy trên executor hoặc worker nào.

Đây là nền tảng để hiểu thiết kế pipeline, lập lịch theo phụ thuộc, tối ưu thông lượng, backpressure và xử lý phân tán. Các thư viện như Java `CompletableFuture` và các hệ thống Reactive Streams thể hiện một phần mối quan hệ giữa định nghĩa phụ thuộc với cách thực thi; mức tối ưu đồ thị cụ thể phụ thuộc framework.

## 1. Vì sao cần hai mức đồ thị?

Hãy xét tác vụ tính hóa đơn cho các đơn hàng. Dữ liệu đầu vào gồm **orders** (đơn hàng) và **customers** (thông tin khách hàng). Quy trình cần:

1. Đọc và chuẩn hóa bản ghi đơn hàng.
2. Loại các đơn không hợp lệ.
3. Ghép mỗi đơn với thông tin khách hàng theo `customerId`.
4. Tính số tiền sau chiết khấu.
5. Ghi hóa đơn.

Đây là mô tả nghiệp vụ đủ để xác định đầu vào, đầu ra và phụ thuộc. Nó **chưa trả lời** việc đọc bằng bao nhiêu worker, join bằng hash hay sort-merge, dữ liệu được truyền qua mạng bao lần, hoặc mỗi nút có một luồng riêng hay không.

```mermaid
flowchart LR
    O["Orders"] --> P["Parse / Normalize"]
    P --> V["Validate / Filter"]
    V --> J["Join theo customerId"]
    C["Customers"] --> J
    J --> A["Tính hóa đơn"]
    A --> S["Ghi kết quả"]
```

Đó là **đồ thị logic**. Chỉ cần kết quả của phép join, phép lọc và cách tính tiền giữ nguyên, hệ thống có thể tổ chức thực thi khác nhau để phù hợp dữ liệu và tài nguyên.

> **Điểm mấu chốt:** Đồ thị logic trả lời *phải tính điều gì và phụ thuộc ra sao*; đồ thị vật lý trả lời *phép tính ấy được chạy bằng những tác vụ, tài nguyên và đường vận chuyển dữ liệu nào*.

## 2. Thành phần và đặc điểm của đồ thị logic

Một đồ thị logic có thể được biểu diễn là \(G_L = (V_L, E_L)\):

- \(V_L\): tập các toán tử hoặc tác vụ có ý nghĩa, ví dụ `filter`, `map`, `join`, `aggregate`, `sink`.
- \(E_L\): tập các quan hệ phụ thuộc hoặc luồng dữ liệu giữa các toán tử.
- Mỗi nút có thể mang **hợp đồng dữ liệu**: kiểu/schema, điều kiện đầu vào, phép biến đổi, điều kiện phát kết quả và trạng thái cần giữ.

Với pipeline hóa đơn:

| Nút logic | Mục tiêu | Phụ thuộc bắt buộc |
| --- | --- | --- |
| `ReadOrders` | Cung cấp đơn hàng | Nguồn orders |
| `Normalize` | Chuẩn hóa dữ liệu đơn | `ReadOrders` |
| `ValidOrders` | Giữ đơn hợp lệ | `Normalize` |
| `ReadCustomers` | Cung cấp thông tin khách hàng | Nguồn customers |
| `JoinByCustomerId` | Ghép đơn với khách hàng tương ứng | `ValidOrders` và `ReadCustomers` |
| `ComputeInvoice` | Tính hóa đơn theo quy tắc chiết khấu | `JoinByCustomerId` |
| `WriteInvoices` | Ghi kết quả | `ComputeInvoice` |

Trong dữ liệu **hữu hạn** (batch), `join` có thể là phép ghép hai bảng. Trong **streaming**, cùng ký hiệu `join` chưa đủ: cần định nghĩa phép ghép theo khóa, phiên bản dữ liệu, khoảng thời gian, cửa sổ, trạng thái và cách xử lý sự kiện đến muộn. Những yếu tố này thuộc **ngữ nghĩa logic** vì có thể thay đổi kết quả.

Đồ thị logic thường tách biệt với:

- Số luồng hoặc số máy đang có.
- Kích thước hàng đợi trung gian.
- Số lượng bản sao của toán tử.
- Phương thức trao đổi dữ liệu qua mạng.
- Lựa chọn thuật toán triển khai và vị trí đặt tác vụ.

Tách biệt như vậy giúp cùng một quy trình nghiệp vụ có thể chạy trên máy cá nhân hoặc một cụm phân tán mà không phải định nghĩa lại toàn bộ phép xử lý.

## 3. Đồ thị thực thi vật lý biểu diễn điều gì?

Một **physical execution graph** cụ thể hóa đồ thị logic thành những phần việc có thể lập lịch và vận hành. Các nút vật lý có thể là **operator instance**, **task**, **stage**, **process** hoặc nhóm toán tử được chạy chung; tên gọi và cấp độ chi tiết tùy hệ thống.

Ví dụ, runtime quyết định:

- Đọc orders bằng **4 tác vụ** để xử lý bốn phân vùng dữ liệu.
- Gộp `Normalize` với `ValidOrders` trong cùng chuỗi xử lý ở từng tác vụ.
- Đọc customers bằng **2 tác vụ**.
- **Phân phối lại (shuffle/exchange)** cả hai nguồn theo `customerId` để các bản ghi cùng khóa đến cùng một nhóm join.
- Chạy **4 tác vụ join**, mỗi tác vụ có thể thực hiện thêm phép tính hóa đơn.
- Dùng **4 tác vụ ghi**; số lượng này có thể khác trong một triển khai thực tế.

```mermaid
flowchart TD
    O["Scan orders<br/>(4 task)"] --> F["Normalize + Filter<br/>(4 task, có thể chain)"]
    F --> XO["Hash partition / Exchange<br/>(4 partition)"]
    C["Scan customers<br/>(2 task)"] --> XC["Hash partition / Exchange<br/>(4 partition)"]
    XO --> J["Join + ComputeInvoice<br/>(4 task)"]
    XC --> J
    J --> S["WriteInvoices<br/>(4 writer)"]
```

Sơ đồ này **gom nhiều task vào một khối cho dễ đọc**; tại thời điểm chạy sẽ có các task instance và các kênh trao đổi dữ liệu riêng. Những cạnh đi qua `Exchange` có thể yêu cầu truyền mạng, ghi bộ đệm hoặc cơ chế tạm lưu; các cạnh giữa những toán tử được chain trên một worker có thể chỉ là lời gọi hoặc chuyển dữ liệu trong bộ nhớ.

Đồ thị vật lý trả lời được các câu hỏi mà đồ thị logic không thể: task nào chờ dữ liệu, đâu là ranh giới mạng, có bao nhiêu bản sao song song, memory buffer nằm ở đâu và các worker nào đang chịu tải.

## 4. Ánh xạ từ logic sang vật lý không nhất thiết một-một

| Tình huống | Trên đồ thị logic | Trên đồ thị vật lý |
| --- | --- | --- |
| Chạy song song | Một nút `Filter` | Nhiều task `Filter` cho các partition |
| Gộp toán tử (fusion/chaining) | `Parse → Filter → Map` là ba nút | Một chuỗi xử lý trong cùng task |
| Chèn bước vận chuyển | `Orders → Join` là một cạnh | `Orders → Exchange → Join` |
| Chọn thuật toán | Một nút `Join` | Hash join, sort-merge join hoặc phương án khác |
| Dùng bản sao dữ liệu | Một luồng customers đi vào `Join` | Broadcast một bảng nhỏ đến nhiều task join |
| Lập lịch theo giai đoạn | Chuỗi các phép biến đổi | Nhiều stage ngăn bởi shuffle hoặc materialization |

Vì vậy:

- **Một nút logic → nhiều nút vật lý:** cùng một toán tử được nhân bản để khai thác song song dữ liệu.
- **Nhiều nút logic → một tác vụ vật lý:** các toán tử được chain/fuse để giảm chi phí chuyển dữ liệu, tạo task và lập lịch.
- **Một cạnh logic → nhiều thành phần vật lý:** kết nối có thể cần serialize, partition, network exchange và buffer.
- **Một nút logic → nhiều cách triển khai:** lựa chọn thuật toán, chiến lược lưu trạng thái hoặc hình thức đọc dữ liệu có thể thay đổi theo cấu hình và thống kê.

Không phải mọi runtime đều tự động thực hiện tất cả phép biến đổi trên. Với `CompletableFuture`, người lập trình thường tự chỉ định các quan hệ phụ thuộc và executor; những phép như broadcast join hoặc optimizer chọn hash join là tính năng của các hệ xử lý dữ liệu chuyên dụng, **không phải tính năng tự động của Java futures**.

## 5. Từ đồ thị logic đến kế hoạch thực thi

Trong hệ thống có bộ lập kế hoạch (planner/optimizer), việc chuẩn bị chạy thường có các bước:

```mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ / pipeline"] --> B["Đồ thị logic"]
    B --> C["Phân tích phụ thuộc và schema"]
    C --> D["Biến đổi / tối ưu hợp lệ"]
    D --> E["Chọn chiến lược thực thi"]
    E --> F["Đồ thị vật lý: task, stage, exchange"]
    F --> G["Scheduler cấp tài nguyên và khởi chạy"]
    G --> H["Thu thập metrics / điều chỉnh nếu được hỗ trợ"]
```

**Bước 1 – Xác định ngữ nghĩa.** Mỗi toán tử nhận và xuất dữ liệu gì? Phép tính có trạng thái hay tác dụng phụ không? Join thuộc loại nào? Đối với streaming, độ trễ và thứ tự sự kiện được quy định ra sao?

**Bước 2 – Phân tích phụ thuộc.** Tìm các nhánh có thể xử lý đồng thời, các điểm hợp lưu cần đủ dữ liệu và các đường phụ thuộc dài nhất. Các ràng buộc trên dữ liệu quyết định thứ tự hợp lệ.

**Bước 3 – Tối ưu khi an toàn.** Có thể gộp các phép biến đổi liên tiếp, đẩy bộ lọc lên sớm hơn, đọc ít cột hơn hoặc chọn thuật toán join phù hợp. Nhưng mỗi phép viết lại phải **bảo toàn ngữ nghĩa** trong hợp đồng xử lý đã định nghĩa.

**Bước 4 – Chọn kế hoạch vật lý.** Xác định số partition, độ song song, phương án hash/broadcast/shuffle, vị trí lưu trạng thái và ranh giới stage.

**Bước 5 – Đưa vào chạy.** Scheduler đưa task đủ điều kiện vào hàng đợi; executor/worker thực sự thực thi, phát dữ liệu và cập nhật trạng thái các task phụ thuộc.

**Bước 6 – Quan sát và điều chỉnh.** Runtime có khả năng adaptive execution có thể thay đổi phân vùng hoặc phương án thực thi trong một số giai đoạn; các hệ khác yêu cầu cấu hình trước khi chạy. Không mặc định mọi framework hỗ trợ tối ưu thích nghi.

Khi hệ thống không có optimizer tổng quát, người lập trình vẫn có thể tự thực hiện những quyết định tương ứng bằng cách thiết kế pipeline, chọn executor, phân vùng dữ liệu và giới hạn số task.

## 6. Partition, shuffle và broadcast: ba quyết định vật lý quan trọng

### 6.1 Partition: chia việc theo dữ liệu

Một phép xử lý 1 triệu bản ghi có thể được chia thành 4 partition; mỗi task xử lý một phần. Độ song song thực tế còn bị giới hạn bởi CPU, I/O, số partition và tài nguyên.

Nếu cần nhóm theo `customerId`, thường phải bảo đảm các bản ghi cùng khóa được đưa đến vị trí xử lý có thể truy cập cùng trạng thái. Một cách phổ biến là:

```text
partition(customerId) = hash(customerId) mod số_partition
```

Đây là ví dụ minh họa; hash function, cách gán partition và xử lý khóa rỗng là quyết định của hệ thống. Khi thay đổi số partition, nhiều khóa có thể chuyển sang partition khác, kéo theo chi phí tái phân phối dữ liệu và trạng thái.

### 6.2 Shuffle/exchange: chi phí trao đổi

Một phép join hoặc `groupBy` có thể đòi hỏi dữ liệu từ các worker nguồn đi đến worker đích theo khóa. **Shuffle** có thể thêm:

- Chi phí serialize/deserialize.
- Lưu vào buffer hoặc đĩa trung gian.
- Truyền qua mạng.
- Đồng bộ giữa các task hoặc stage.

Shuffle hữu ích khi cần đưa dữ liệu đến đúng chỗ để join/aggregate; nhưng nếu hai nguồn đã được **co-partitioned** đúng khóa và tương thích cách phân vùng, có thể tránh một phần chi phí phân phối lại.

### 6.3 Broadcast: đổi chi phí mạng lấy khả năng join cục bộ

Nếu bảng customers rất nhỏ so với orders, một kế hoạch vật lý khác có thể **broadcast** bảng customers đến mọi task xử lý orders. Mỗi task giữ bản sao bảng nhỏ và join cục bộ:

```mermaid
flowchart LR
    C["Customers nhỏ"] --> B["Broadcast đến các worker"]
    O["Orders chia partition"] --> J["Local join ở mỗi partition"]
    B --> J
    J --> R["Hóa đơn"]
```

Đây chỉ là lựa chọn tốt khi bảng được phát đủ nhỏ, bộ nhớ cho phép, cập nhật được quản lý đúng và ngữ nghĩa join tương thích. Nếu customers lớn, phát nhiều bản sao có thể gây áp lực mạng/bộ nhớ. Logic join **không đổi**, nhưng topology vật lý và chi phí thay đổi rõ rệt.

## 7. Operator fusion/chaining và ranh giới stage

Nếu `Normalize → Filter → ComputeSimpleField` đều là phép biến đổi không cần trao đổi dữ liệu giữa worker, runtime có thể chạy các phép này liên tục trên cùng task:

```text
Logical:   [Normalize] --> [Filter] --> [ComputeField]

Physical:  [Task 0: Normalize -> Filter -> ComputeField]
           [Task 1: Normalize -> Filter -> ComputeField]
           [Task 2: Normalize -> Filter -> ComputeField]
           [Task 3: Normalize -> Filter -> ComputeField]
```

Fusion/chaining thường giảm overhead lập lịch, tạo đối tượng trung gian và chuyển dữ liệu. Đổi lại, nó có thể làm giảm khả năng scale độc lập từng toán tử, khó cô lập một bước gây chậm và khiến một tác vụ chiếm tài nguyên lâu hơn. Ngoài ra, việc gộp không được làm sai ranh giới thứ tự, điểm đồng bộ hoặc ngữ nghĩa lỗi.

Ngược lại, một **ranh giới exchange/shuffle** có thể tách pipeline thành các giai đoạn. Stage trước phải cung cấp đủ phần dữ liệu theo cơ chế của framework để stage sau xử lý; không phải hệ thống nào cũng bắt buộc chờ *toàn bộ* stage trước xong mới khởi chạy stage sau. Với streaming, các stage có thể vận hành đồng thời và liên tục trao đổi phần tử qua các kênh có điều tiết.

## 8. Lập lịch nhìn từ hai loại đồ thị

Trên đồ thị logic, hai nhánh nguồn orders và customers là độc lập; join phụ thuộc dữ liệu từ cả hai. Nhưng trên đồ thị vật lý, một task join có thể chỉ cần phần dữ liệu **thuộc partition của chính nó** thay vì đợi mọi task khác trong hệ thống.

Ví dụ với 4 partition:

```text
Orders p0 --\         /--> Join p0
Customers p0 --[exchange]
Orders p1 --\         /--> Join p1
Customers p1 --[exchange]
...                   ...
Orders p3 --\         /--> Join p3
Customers p3 --[exchange]
```

Các mũi tên trong ví dụ trên minh họa việc cùng khóa được định tuyến đến cùng partition sau exchange; một source partition có thể gửi dữ liệu đến **nhiều** join partition, nên không nên hiểu mỗi cặp `p0` là kết nối một-một.

Scheduler của đồ thị vật lý thường phải theo dõi:

1. **Data readiness:** dữ liệu hoặc tín hiệu cần thiết cho task đã đủ chưa?
2. **Resource readiness:** có worker, slot, CPU, bộ nhớ, kết nối hay quota cần thiết không?
3. **Dependency and placement:** task có cần vị trí dữ liệu, trạng thái hoặc phiên bản checkpoint nhất định không?
4. **Fairness/priority:** có nhiều pipeline cạnh tranh tài nguyên không?
5. **Failure:** nếu task thất bại thì chạy lại phần việc nào, trên worker nào và với trạng thái nào?

Một task đã đủ dữ liệu nhưng còn đợi slot có trạng thái **ready nhưng chưa running**. Thêm dữ liệu đầu vào không giúp task chạy nhanh hơn nếu executor đã bão hòa.

### Đường găng, thông lượng và độ trễ

Trong một DAG hữu hạn, **critical path (đường găng)** là chuỗi phụ thuộc có thời lượng tích lũy dài nhất theo kế hoạch đang xét. Đây là giới hạn dưới cho thời gian hoàn thành lý tưởng, ngay cả khi có đủ worker. Trên đồ thị vật lý, độ trễ thực tế còn có hàng đợi, network exchange, serialization và retry.

Với pipeline streaming, chỉ nhìn thời gian hoàn tất một DAG là chưa đủ. Cần quan tâm **throughput**, độ trễ từng sự kiện, kích thước hàng đợi, mức sử dụng worker, số partition bị dồn tải và sự cân bằng giữa tốc độ nguồn với tốc độ đích.

## 9. Backpressure và vùng đệm nằm ở đồ thị vật lý

Đồ thị logic mô tả `Source → Transform → Sink`. Nhưng nếu nguồn phát **1.200 phần tử/giây** và sink chỉ xử lý **900 phần tử/giây**, hệ thống có thể tích lũy trung bình **300 phần tử/giây** trong khi tốc độ không đổi. Sau 60 giây, backlog sẽ tăng khoảng **18.000 phần tử**, nếu chưa có giới hạn hoặc cơ chế điều tiết.

Vấn đề xuất hiện ở các **kênh vật lý**: hàng đợi giữa task, buffer mạng, bộ nhớ giữ kết quả chưa tiêu thụ, số yêu cầu I/O còn mở. Vì vậy cần xác định mỗi cạnh truyền dữ liệu theo mô hình **push**, **pull** hay **demand-driven**, và khi downstream quá chậm thì upstream xử lý thế nào.

Các lựa chọn thực tế gồm:

| Cơ chế | Ứng dụng | Hạn chế cần tính |
| --- | --- | --- |
| Hàng đợi có giới hạn | Chặn việc giữ vô hạn phần tử chờ | Cần quy định khi đầy thì chờ, từ chối hay lưu ngoài |
| Backpressure theo demand | Hạ tốc độ upstream khi downstream chưa sẵn sàng | Nguồn ngoài có thể không hỗ trợ giảm tốc |
| Giới hạn in-flight tasks | Ngăn mở quá nhiều yêu cầu đồng thời | Có thể giảm thông lượng nếu đặt quá thấp |
| Tăng partition/worker | Nâng công suất của bước xử lý song song | Có giới hạn bởi key skew, I/O và tài nguyên |
| Batch/buffering có kiểm soát | Giảm chi phí xử lý mỗi phần tử | Tăng độ trễ và nhu cầu bộ nhớ |

Trong **Reactive Streams**, `Subscriber` dùng `Subscription.request(n)` để công bố lượng cầu, còn `Publisher` tuân thủ giao thức phải giới hạn số phần tử `onNext` được phát theo demand chưa tiêu thụ. Đây là một cách điều phối luồng ở cấp thực thi; **Reactive Streams tự nó không quyết định số worker hoặc tự động chia partition**.

Trong Java, `CompletableFuture` có thể mô tả một mạng phụ thuộc bất đồng bộ, nhưng **không cung cấp backpressure cho nguồn dữ liệu liên tục theo giao thức Reactive Streams**. Nếu tạo futures không giới hạn, scheduler vẫn có thể bị ngập việc và bộ nhớ tăng cao.

## 10. Java `CompletableFuture`: một đồ thị logic, nhiều cách chạy

Ví dụ sau dùng Java 17+. Ta cần lấy đơn hàng và thông tin khách hàng độc lập, sau đó tính hóa đơn và xuất kết quả.

**Quan hệ logic:**

```mermaid
flowchart LR
    A["Lấy đơn hàng"] --> J["Ghép và tính tiền"]
    B["Lấy khách hàng"] --> J
    J --> W["Xuất hóa đơn"]
```

**Lựa chọn thực thi vật lý:** đưa hai phép lấy dữ liệu vào `ioPool` và phép tính vào `cpuPool`. Ví dụ này chỉ cho thấy việc **gán loại công việc vào executor**, chưa bao gồm optimizer, shuffle hoặc triển khai phân tán.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class LogicalPhysicalGraphDemo {
    record Order(String id, String customerId, long subtotal) {}
    record Customer(String id, int discountPercent) {}
    record Invoice(String orderId, long total) {}

    static Order loadOrder() {
        return new Order("ORD-001", "CUS-42", 100_000);
    }

    static Customer loadCustomer() {
        return new Customer("CUS-42", 10);
    }

    static Invoice calculate(Order order, Customer customer) {
        if (!order.customerId().equals(customer.id())) {
            throw new IllegalArgumentException("Sai customerId");
        }
        long total = order.subtotal() * (100 - customer.discountPercent()) / 100;
        return new Invoice(order.id(), total);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Order> orders =
                    CompletableFuture.supplyAsync(
                            LogicalPhysicalGraphDemo::loadOrder, ioPool);

            CompletableFuture<Customer> customers =
                    CompletableFuture.supplyAsync(
                            LogicalPhysicalGraphDemo::loadCustomer, ioPool);

            CompletableFuture<Invoice> invoice =
                    orders.thenCombineAsync(customers,
                            LogicalPhysicalGraphDemo::calculate, cpuPool);

            CompletableFuture<Void> output = invoice.thenAcceptAsync(
                    System.out::println, ioPool);

            output.join();
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Kết quả khi chạy:

```text
Invoice[orderId=ORD-001, total=90000]
```

Lưu thành `LogicalPhysicalGraphDemo.java`, biên dịch và chạy bằng `javac LogicalPhysicalGraphDemo.java` rồi `java LogicalPhysicalGraphDemo` trên JDK 17 trở lên.

Hãy phân biệt:

- **Logical dependency:** `calculate` cần cả `orders` và `customers` hoàn tất thành công trước khi chạy.
- **Physical assignment:** `supplyAsync(..., ioPool)` chọn pool cho tác vụ lấy dữ liệu; `thenCombineAsync(..., cpuPool)` chọn pool cho phép tính; `thenAcceptAsync(..., ioPool)` chọn pool cho tác vụ xuất kết quả.
- **Khả năng chạy song song:** hai future nguồn có thể chạy đồng thời vì không có quan hệ phụ thuộc; thực tế phụ thuộc số worker và tải.
- **Đảm bảo thứ tự:** `thenCombineAsync` chỉ chạy hàm ghép khi hai future thành công; thời điểm hoàn tất của từng nhánh có thể khác nhau qua mỗi lần chạy.
- **Giới hạn ví dụ:** `loadOrder` và `loadCustomer` hiện là hàm mô phỏng. Trong ứng dụng thật, blocking I/O phải được quản lý theo giới hạn kết nối/luồng, timeout và hủy phù hợp.

Nếu chuyển `calculate` sang `ioPool`, hoặc dùng executor chung, **đồ thị phụ thuộc logic vẫn như cũ** nhưng đường chạy vật lý đổi. Ngược lại, nếu customer chỉ có thể được tìm ra từ `customerId` trả về sau khi đọc đơn hàng, quan hệ logic phải đổi thành **`LoadOrder → LoadCustomer → Calculate`**; đó không chỉ là thay đổi pool.

## 11. Giữ nguyên ngữ nghĩa khi tối ưu vật lý

Hai kế hoạch vật lý chỉ có thể coi là tương đương khi chúng đáp ứng **hợp đồng logic** đã quy định. Tối ưu sai có thể tạo kết quả sai dù hệ thống chạy nhanh hơn.

### Những chỗ dễ thay đổi kết quả

**Thứ tự toán tử:** đẩy `Filter` lên trước `Join` thường là tối ưu đáng cân nhắc, nhưng phải xét điều kiện filter, loại join (inner/outer), dữ liệu null và phụ thuộc vào các cột phía bên kia. Không được tự động chuyển mọi filter qua mọi join.

**Tính trạng thái:** ví dụ `runningTotal` phải cập nhật đúng thứ tự yêu cầu. Chia một chuỗi thành nhiều partition mà không có cơ chế tổng hợp trạng thái phù hợp có thể làm sai kết quả.

**Tính không giao hoán:** `A - B` không tương đương `B - A`. Tương tự, thứ tự ghép hoặc chọn phần tử đầu tiên có thể thay đổi kết quả khi xử lý song song.

**Tác dụng phụ:** một tác vụ gửi email, thanh toán hoặc ghi file có thể chạy lại khi worker thất bại. Retry không tự bảo đảm thao tác chỉ xảy ra một lần; cần idempotency key, transaction hoặc cơ chế chống trùng nếu nghiệp vụ yêu cầu.

**Thời gian trong streaming:** window, watermark, xử lý sự kiện đến muộn và thứ tự theo khóa thường là một phần ngữ nghĩa. Thay partition hoặc thực thi ngoài thứ tự có thể ảnh hưởng thời điểm/giá trị kết quả nếu không có cơ chế bù.

**Số học:** tính tổng số thực trên nhiều partition có thể làm thay đổi thứ tự cộng và tạo sai khác làm tròn. Với ứng dụng tài chính, cần quy định chính xác kiểu số và chuẩn đối chiếu kết quả.

Như vậy, khả năng tối ưu không chỉ phụ thuộc vào topology: **schema, side effect, state, ordering và failure semantics** cũng quyết định phép biến đổi nào hợp lệ.

## 12. Chi phí vật lý: chọn kế hoạch bằng dữ liệu, không chỉ nhìn số nút

Giả sử có **10 triệu orders** và **10.000 customers**. Ta có ít nhất hai lựa chọn:

| Kế hoạch | Cách chạy | Khi nào đáng cân nhắc |
| --- | --- | --- |
| Hash shuffle join | Hai phía được partition theo `customerId`, join ở các worker tương ứng | Hai tập lớn hoặc cần phân phối hai phía |
| Broadcast hash join | Gửi bảng customers nhỏ đến mỗi worker xử lý orders | Bảng customers đủ nhỏ, phù hợp bộ nhớ và broadcast |

Số nút trong đồ thị logic vẫn bằng nhau, nhưng kế hoạch broadcast có thể giảm lượng dữ liệu orders phải shuffle; đổi lại cần sao chép customers cho nhiều worker. Chọn kế hoạch cần xét **kích thước thực sau filter**, số worker, phân bố khóa và bộ nhớ, chứ không chỉ số dòng.

Một số **chi phí vật lý** cần ước lượng hoặc đo:

- **CPU:** thời gian parse, tính toán, hash, so sánh, serialize.
- **Memory:** số bản ghi đệm, bảng hash, dữ liệu state, số task đồng thời.
- **Network:** số byte shuffle, broadcast, latency và số kết nối.
- **Disk/storage:** đọc/ghi nguồn, spill khi thiếu RAM, checkpoint.
- **Scheduling overhead:** thời gian tạo task, chờ queue, chuyển context.
- **Skew:** một số khóa quá nhiều bản ghi khiến một partition chậm hơn phần còn lại.

Ví dụ, tăng parallelism từ 4 lên 16 có thể cải thiện phần xử lý CPU độc lập, nhưng cũng có thể tăng dữ liệu broadcast, chi phí điều phối và áp lực bộ nhớ. Nếu **90% orders thuộc cùng một customerId**, hash partition theo `customerId` sẽ dồn phần lớn đơn vào một partition, khiến nhiều worker rảnh. Đây là **data skew**: một hạn chế của kế hoạch vật lý, dù đồ thị logic đúng.

## 13. Quan sát và gỡ lỗi: lỗi nằm ở logic hay vật lý?

Khi pipeline cho **kết quả sai**, hãy kiểm tra quan hệ phụ thuộc, điều kiện filter/join, khóa ghép, schema, state và thứ tự. Khi pipeline cho **kết quả đúng nhưng chậm**, hãy xem kế hoạch vật lý, hàng đợi, shuffle, độ song song, placement và giới hạn tài nguyên.

| Triệu chứng | Nghi vấn ở mức nào? | Cách xác minh |
| --- | --- | --- |
| Hóa đơn có sai số tiền | Logic hoặc phép tối ưu làm đổi ngữ nghĩa | So sánh dữ liệu vào, kết quả từng toán tử, điều kiện join |
| Join thiếu bản ghi | Logic join, data quality hoặc partition/state | Kiểm tra loại join, khóa, partition và bản ghi mất |
| Một task chạy chậm vượt trội | Vật lý: skew, I/O, placement | Quan sát số bản ghi và thời gian từng partition |
| Đợi lâu ở ranh giới shuffle | Vật lý: network, spill, worker | Đo byte shuffle, thời gian chờ, disk spill |
| Hàng đợi tăng liên tục | Vật lý: mất cân bằng tốc độ | Đo input/output rate, queue depth, backpressure |
| CPU thấp nhưng pipeline chậm | Vật lý hoặc phụ thuộc đầu vào | Tìm wait time, network latency, block I/O |
| Sau retry xuất hiện hóa đơn trùng | Failure semantics và side effect | Kiểm tra idempotency, checkpoint và ghi dữ liệu |

Một hệ thống quan sát tốt nên liên kết **ID của toán tử logic** với **ID của task vật lý, partition, attempt, worker và thời gian chạy**. Nếu không có ánh xạ này, rất khó trả lời câu hỏi: “Phép join nghiệp vụ này chậm vì thuật toán, vì dữ liệu lệch partition hay vì mạng?”.

Ví dụ metrics có ích: `records_in`, `records_out`, `task_queue_wait_ms`, `task_run_ms`, `shuffle_bytes`, `spill_bytes`, `buffer_occupancy`, `retry_count` và `backpressure_time_ms`. Tên metric cụ thể tùy framework.

## 14. Checklist thiết kế và bài tập áp dụng

Khi đọc hoặc thiết kế một pipeline dataflow, hãy lần lượt hỏi:

1. **Logic:** đầu vào, đầu ra, loại toán tử và phụ thuộc chính xác là gì?
2. **Ngữ nghĩa:** xử lý batch hay stream? Có thứ tự, trạng thái, join theo thời gian, side effect hoặc yêu cầu chống trùng không?
3. **Mức song song:** thao tác nào có thể chia partition mà không làm thay đổi kết quả?
4. **Trao đổi dữ liệu:** cần shuffle, broadcast hay có thể tận dụng co-partitioning?
5. **Chi phí:** đâu là đường găng hoặc nút cổ chai? Dữ liệu có skew không?
6. **Tài nguyên:** mỗi task cần CPU, memory, I/O và số kết nối thế nào?
7. **Luồng dữ liệu:** khi downstream chậm, hàng đợi có giới hạn và backpressure ra sao?
8. **Vận hành:** map từ toán tử logic sang task vật lý để theo dõi, retry, scale và khôi phục như thế nào?

### Bài tập tình huống

**Bối cảnh:** pipeline `Events → Parse → Filter → GroupBy(userId) → Count → Dashboard` nhận 100.000 sự kiện/phút, có 8 worker. Trong thực tế, một người dùng tạo đến 40% tổng số sự kiện.

**Câu hỏi 1.** Thành phần nào thuộc logic và thành phần nào thuộc vật lý?

*Gợi ý:* `GroupBy(userId)` cùng định nghĩa cách đếm là logic; chọn hash partition, số task và worker chứa trạng thái là vật lý.

**Câu hỏi 2.** Vì sao thêm worker có thể không giải quyết được độ trễ?

*Gợi ý:* Nếu dùng hash partition theo `userId`, mọi sự kiện của cùng user thường dồn vào một partition. Worker giữ khóa nóng trở thành nút thắt; cần đánh giá lại kế hoạch vật lý và điều kiện ngữ nghĩa của phép đếm.

**Câu hỏi 3.** Có thể chia khóa nóng thành nhiều phần và cộng kết quả lại không?

*Gợi ý:* Với phép **count theo khoảng thời gian xác định**, ta có thể đếm cục bộ rồi hợp nhất bằng tổng nếu đồng nhất cửa sổ, bảo đảm xử lý trùng/lỗi và điều kiện phát kết quả. Với phép cập nhật có thứ tự hoặc hiệu ứng phụ, không thể tùy tiện áp dụng cách tương tự.

**Câu hỏi 4.** Nếu Dashboard chỉ tiêu thụ 1.000 bản ghi/giây nhưng Count có thể phát nhiều hơn, cần kiểm tra gì?

*Gợi ý:* Tốc độ phát và tiêu thụ, kênh vật lý, buffer và backpressure; không chỉ quan hệ phụ thuộc logic.

## 15. Tổng kết kiến thức

Đồ thị logic và đồ thị thực thi vật lý là **hai góc nhìn lên cùng một hệ xử lý dataflow**. Đồ thị logic xác định phép biến đổi, kết quả và quan hệ phụ thuộc; đồ thị vật lý phân rã phép biến đổi thành task, phân vùng dữ liệu, ghép hoặc tách toán tử, xác định đường trao đổi dữ liệu và gán tài nguyên thực thi.

Tư duy quan trọng nhất là **thiết kế logic cho đúng trước, rồi chọn kế hoạch vật lý phù hợp với dữ liệu và tài nguyên**. Đánh giá một hệ thống cần xem đồng thời hai mặt: kiểm chứng tính đúng đắn theo hợp đồng logic và đo đạc độ trễ, throughput, tải, chi phí giao tiếp, backpressure và khả năng phục hồi ở cấp vật lý.
