# Chi phí tra cứu theo ID so với quét dữ liệu theo thuộc tính

Khi dùng Spring Data KeyValue, cách truy vấn ảnh hưởng trực tiếp đến thời gian xử lý và lượng bộ nhớ cần dùng. Tra cứu theo ID thường có thể đi thẳng tới khóa trong keyspace. Truy vấn theo một thuộc tính như email hoặc trạng thái thường cần kiểm tra nhiều entity nếu adapter không có secondary index tương ứng.

Sự khác biệt này đặc biệt rõ với `MapKeyValueAdapter`: mỗi keyspace được tổ chức bằng cấu trúc Map trong bộ nhớ. Tra cứu theo ID có thể tận dụng khả năng tìm khóa của Map; truy vấn theo thuộc tính thường phải duyệt các giá trị và đánh giá điều kiện. Tuy nhiên, độ phức tạp chính xác phụ thuộc cấu trúc dữ liệu, adapter và query engine. Hợp đồng KeyValueAdapter không bảo đảm mọi backend đều có cùng hiệu năng.

Bài viết tập trung vào cách chọn truy vấn, ước lượng chi phí, nhận biết áp lực bộ nhớ và đo hiệu năng trong workload thực tế.

## 1. Hai cách tìm entity

Giả sử ứng dụng lưu Customer vào keyspace customers:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String status;
    private String name;

    protected Customer() {
    }

    public Customer(String id, String email, String status, String name) {
        this.id = id;
        this.email = email;
        this.status = status;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getStatus() {
        return status;
    }

    public String getName() {
        return name;
    }
}
```

Repository khai báo truy vấn theo thuộc tính:

```java
import java.util.List;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByStatus(String status);
}
```

Entity có keyspace customers, ID id và các thuộc tính có thể dùng làm điều kiện tìm kiếm.

**Tra cứu theo ID** sử dụng định danh đã biết:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);
```

Hoặc dùng repository:

```java
Optional<Customer> customer =
        customerRepository.findById("cus-001");
```

**Tra cứu theo thuộc tính** sử dụng một giá trị không phải ID, ví dụ email:

```java
List<Customer> customers =
        customerRepository.findByEmail("an@example.com");
```

Hai cách này có ý nghĩa khác nhau. ID xác định trực tiếp một entity trong keyspace; email là thuộc tính dữ liệu và có thể xuất hiện ở nhiều entity nếu mô hình không đặt ràng buộc duy nhất.

## 2. Chi phí tra cứu theo ID

Với adapter dựa trên hash map, tra cứu theo khóa thường có độ phức tạp trung bình gần O(1). Adapter dùng cấu trúc khác có thể có độ phức tạp khác, chẳng hạn O(log n) với cấu trúc cây. Vì vậy, đây là đặc tính của cấu trúc lưu trữ cụ thể, không phải cam kết chung của mọi KeyValueAdapter.

Nếu Map adapter dùng Map phù hợp để ánh xạ ID sang entity, luồng tra cứu khái quát là:

1. Xác định keyspace từ metadata của Customer.
2. Lấy Map tương ứng với keyspace.
3. Tìm entry bằng ID.
4. Trả về entity nếu có.

Độ phức tạp kỳ vọng:

\[
T_{\text{ID}}(n) \approx O(1)
\]

với cấu trúc hash map và điều kiện hash phân bố hợp lý. Ký hiệu n là số entity trong keyspace. Trong thực tế, thời gian vẫn chịu ảnh hưởng của việc tính hash, so sánh key, cache CPU, kích thước object và tải đồng thời.

Tra cứu theo ID phù hợp khi:

- Client đã có ID từ URL hoặc kết quả của thao tác trước.
- Một entity khác lưu tham chiếu tới ID.
- Cần kiểm tra sự tồn tại của một bản ghi cụ thể.
- Xử lý command nhắm đến một entity xác định.
- Cần cập nhật hoặc xóa một entity đã biết ID.

Ví dụ service:

```java
public Customer getRequiredCustomer(String id) {
    return customerRepository.findById(id)
            .orElseThrow(() ->
                    new CustomerNotFoundException(id)
            );
}
```

Đường đi theo ID thường tránh phải kiểm tra toàn bộ entity trong keyspace.

## 3. Chi phí quét theo thuộc tính

Khi tìm theo email, status hoặc name, query engine cần xác định entity nào thỏa điều kiện. Nếu adapter không cung cấp index cho thuộc tính đó, cách thực hiện phổ biến là duyệt các entity trong keyspace và đánh giá predicate.

Ví dụ:

```java
List<Customer> findByEmail(String email);
List<Customer> findByStatus(String status);
```

Hoặc dùng KeyValueTemplate với SpEL query:

```java
KeyValueQuery<String> query =
        new KeyValueQuery<>("status == 'ACTIVE'");

Iterable<Customer> activeCustomers =
        operations.find(query, Customer.class);
```

Với một lần quét tuần tự, nếu có n entity, query engine có thể cần kiểm tra tối đa n entity:

\[
T_{\text{scan}}(n) \approx O(n)
\]

Nếu mỗi lần đánh giá predicate có chi phí C, tổng chi phí có thể mô tả là O(n × C). Predicate càng phức tạp, truy cập property càng tốn kém thì thời gian càng tăng.

Khi kết quả có m entity, chi phí còn phụ thuộc việc tạo collection kết quả, chuyển đổi dữ liệu và xử lý tiếp theo. Nếu cần sắp xếp kết quả, có thể phát sinh thêm chi phí khoảng O(m log m) hoặc cao hơn tùy cách query engine thực hiện và tập dữ liệu được sắp xếp.

Điều quan trọng là giới hạn số kết quả trả về không nhất thiết làm giảm số entity phải kiểm tra. Một truy vấn lấy 10 kết quả đầu tiên vẫn có thể phải duyệt phần lớn hoặc toàn bộ keyspace nếu không có index và không thể dừng sớm một cách an toàn.

## 4. So sánh độ phức tạp

Giả sử keyspace có n entity và truy vấn theo thuộc tính trả về m entity:

| Tiêu chí | Tra cứu theo ID | Quét theo thuộc tính |
|---|---|---|
| Điều kiện | Đã biết ID | Biết giá trị property |
| Cấu trúc hỗ trợ điển hình | Map từ ID đến entity | Duyệt tập entity và đánh giá predicate |
| Độ phức tạp thường gặp | O(1) trung bình với hash map | O(n) nếu không có index |
| Phụ thuộc số entity n | Thấp hơn với hash lookup | Tăng tuyến tính theo n |
| Kết quả | Tối đa một entity | Có thể có 0 đến n entity |
| Bộ nhớ tạm | Thường nhỏ | Có thể tăng theo số kết quả và cách query engine xử lý |
| Phù hợp | Đọc một bản ghi đã biết khóa | Tìm theo thuộc tính, lọc tập dữ liệu |

Các độ phức tạp trên là mô hình phân tích cho cấu trúc lưu trữ phổ biến. KeyValueAdapter là abstraction, không quy định tất cả implementation phải dùng hash map hay phải quét theo cùng một thuật toán. Hãy đo adapter thực tế trước khi đưa ra cam kết latency.

## 5. Vì sao thuộc tính không tự động có index?

Annotation @Id xác định thuộc tính định danh mà adapter dùng để truy cập bản ghi. Các thuộc tính khác như email, status và name không tự động trở thành index chỉ vì repository có method findByEmail().

Query derivation giúp Spring Data tạo điều kiện truy vấn từ tên method. Nó không đồng nghĩa module tự xây dựng một cấu trúc index vật lý cho mỗi property.

Với Map adapter, truy vấn theo property thường cần query engine đánh giá điều kiện trên dữ liệu trong keyspace. Nếu workload yêu cầu tra cứu theo email ở quy mô lớn, cần cân nhắc:

- Dùng backend có secondary index phù hợp.
- Xây dựng index phụ trong ứng dụng hoặc adapter tùy chỉnh.
- Thay đổi mô hình để dùng ID trực tiếp khi phù hợp với nghiệp vụ.
- Dùng một kho dữ liệu được thiết kế cho các điều kiện truy vấn đó.

Không nên giả định rằng thêm method findByEmail() sẽ làm truy vấn trở thành O(1).

## 6. Tạo secondary index khi thật sự cần

Một secondary index ánh xạ giá trị thuộc tính sang tập ID. Ví dụ:

```text
email -> {cus-001, cus-014, cus-027}
status -> {cus-001, cus-003, cus-014, ...}
```

Khi tìm theo email, hệ thống tra index để lấy các ID phù hợp, sau đó đọc entity theo từng ID.

Một cấu trúc minh họa:

```java
Map<String, Set<String>> customerIdsByEmail =
        new HashMap<>();
```

Khi ghi Customer, ứng dụng cần cập nhật cả kho entity và index:

```java
void addToEmailIndex(Customer customer) {
    customerIdsByEmail
            .computeIfAbsent(
                    customer.getEmail(),
                    ignored -> new HashSet<>()
            )
            .add(customer.getId());
}
```

Khi email thay đổi, phải gỡ ID khỏi nhóm email cũ rồi thêm vào nhóm email mới. Khi xóa Customer, phải loại ID khỏi mọi index liên quan. Nếu bỏ qua một trong các bước này, index sẽ trỏ tới entity không còn tồn tại hoặc không tìm thấy entity hợp lệ.

Với index có nhiều giá trị trùng nhau, một property có thể ánh xạ tới nhiều ID. Không nên dùng Map<String, String> nếu email không được bảo đảm duy nhất.

Secondary index giúp giảm chi phí đọc khi tra cứu thường xuyên theo thuộc tính, nhưng làm tăng:

- Bộ nhớ dùng để lưu index và tập ID.
- Chi phí ghi và cập nhật.
- Độ phức tạp khi xóa hoặc thay đổi property.
- Rủi ro index và entity không đồng bộ.
- Công việc phục hồi index sau restart nếu dữ liệu có độ bền.

Index phụ chỉ hữu ích nếu workload đọc tiết kiệm được nhiều hơn chi phí cập nhật và duy trì nó.

## 7. Giữ index nhất quán với dữ liệu

Nếu entity và index được cập nhật bằng hai thao tác độc lập, có thể xảy ra trạng thái dở dang:

1. Entity được ghi thành công.
2. Cập nhật index thất bại.
3. Tra cứu theo property không tìm thấy entity vừa ghi.

Hoặc chiều ngược lại:

1. Index được cập nhật.
2. Ghi entity thất bại.
3. Index chứa ID không có bản ghi tương ứng.

Một số cách xử lý:

- Dùng transaction nếu backend hỗ trợ transaction bao trùm cả hai cập nhật.
- Dùng một thao tác nguyên tử nếu backend cung cấp primitive phù hợp.
- Thiết kế index có thể tái tạo từ entity.
- Dùng background reconciliation để phát hiện và sửa lệch.
- Đóng gói cập nhật entity và index trong cùng một component để giảm khả năng quên cập nhật.

Map adapter không tự cung cấp transaction bền vững hoặc bảo đảm nguyên tử xuyên nhiều Map chỉ vì các Map cùng nằm trong một JVM. Nếu xây dựng index phụ trên Map, cần xác định hành vi khi nhiều luồng ghi đồng thời và khi tiến trình dừng giữa hai thao tác.

## 8. Ảnh hưởng của số lượng kết quả tới bộ nhớ

Tra cứu theo ID thường chỉ trả về một entity. Truy vấn theo property có thể trả về hàng nghìn hoặc hàng triệu entity nếu điều kiện rộng.

Nếu query engine tạo collection kết quả, bộ nhớ tạm có thể tăng theo m, tức số entity phù hợp. Bản thân entity đã nằm trong Map; collection kết quả có thể giữ thêm tham chiếu tới chúng. Một số đường xử lý còn tạo object tạm khi đánh giá expression, chuyển đổi hoặc sắp xếp.

Có thể hình dung tổng bộ nhớ:

\[
M_{\text{total}} =
M_{\text{entities}} +
M_{\text{keys/maps}} +
M_{\text{indexes}} +
M_{\text{query-temp}} +
M_{\text{application}}
\]

Trong đó:

- M_entities: object graph của entity và dữ liệu mà chúng tham chiếu.
- M_keys/maps: cấu trúc Map, entry, key và reference.
- M_indexes: secondary index nếu ứng dụng xây dựng.
- M_query-temp: collection kết quả, sort buffer và object tạm.
- M_application: các thành phần khác trong heap.

Đây là mô hình khái niệm; không phải công thức đo chính xác. Kích thước thực tế phụ thuộc JVM, object layout, cấu trúc adapter, số lượng field, chuỗi, collection lồng nhau và cách query engine materialize kết quả.

## 9. Quét dữ liệu rộng có thể làm tăng áp lực GC

Khi một truy vấn duyệt nhiều entity, nó có thể tạo nhiều object tạm hoặc collection kết quả. Các object ngắn hạn làm tăng allocation rate và có thể khiến garbage collector hoạt động thường xuyên hơn.

Một số dấu hiệu:

- Heap tăng trong lúc truy vấn lớn rồi giảm sau GC.
- Tần suất young GC tăng.
- Pause time tăng khi heap chịu áp lực.
- Latency của request dao động mạnh theo kích thước keyspace.
- Nhiều collection lớn được giữ tham chiếu lâu hơn dự kiến.

Không phải mọi lần quét đều tạo một bản sao đầy đủ của dữ liệu. Hành vi allocation phụ thuộc query engine và adapter. Hãy dùng profiler hoặc Java Flight Recorder để xác định object nào thực sự được tạo và giữ lại.

Nếu query kết quả lớn, có thể xử lý theo lô ở tầng ứng dụng khi API/adapter cho phép. Tuy nhiên, chia kết quả thành từng batch không tự làm giảm chi phí quét tổng thể nếu mỗi batch đều phải quét lại toàn bộ keyspace.

## 10. Pagination không đồng nghĩa với index

Pagination giới hạn số kết quả gửi tới client, nhưng không nhất thiết giới hạn số entity phải kiểm tra.

Ví dụ yêu cầu page size 20:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Page<Customer> findByStatus(String status, Pageable pageable);
}

// Tại nơi gọi:
Pageable pageable = PageRequest.of(0, 20);

Page<Customer> page =
        customerRepository.findByStatus("ACTIVE", pageable);
```

Khả năng hỗ trợ kiểu trả về Page và Pageable phụ thuộc repository query implementation của module và phiên bản đang dùng. Hãy xác minh method signature được hỗ trợ trước khi dùng ví dụ này trong dự án.

Ngay cả khi backend trả page, một query theo property không có index vẫn có thể phải duyệt nhiều dữ liệu để xác định phần tử phù hợp. Offset pagination lớn còn có thể phải bỏ qua nhiều kết quả trước khi lấy trang yêu cầu.

Nếu cần pagination ổn định ở quy mô lớn, hãy xem xét:

- Index phù hợp với filter và sort.
- Cursor/keyset pagination nếu backend hỗ trợ.
- Giới hạn page size.
- Tránh offset rất lớn.
- Sử dụng backend có query planner và index phù hợp.

Với Map adapter, không nên mặc định có pagination hiệu quả tương đương database có index.

## 11. Lựa chọn truy vấn theo tình huống

| Tình huống | Cách tiếp cận |
|---|---|
| Đọc chi tiết một Customer từ ID trên URL | findById(id) |
| Một entity tham chiếu tới Customer khác qua ID | Tra cứu theo ID |
| Tìm tất cả Customer theo status | Query theo property; đánh giá chi phí quét |
| Tìm email thường xuyên trên tập lớn | Secondary index hoặc backend có index |
| Tìm theo nhiều điều kiện hiếm khi dùng | Query scan có thể chấp nhận được nếu dữ liệu nhỏ |
| Tìm theo thuộc tính có nhiều giá trị trùng | Index ánh xạ property sang tập ID |
| Xóa theo ID đã biết | Delete theo ID |
| Báo cáo cần tổng hợp toàn bộ keyspace | Batch/streaming hoặc hệ thống phân tích phù hợp |

Không phải lúc nào cũng cần index. Nếu keyspace nhỏ, dữ liệu ít thay đổi và truy vấn theo property hiếm khi chạy, quét tuyến tính có thể đơn giản và đủ nhanh. Index chỉ nên thêm khi có số liệu cho thấy chi phí scan ảnh hưởng tới mục tiêu latency hoặc CPU.

## 12. Tối ưu query theo thuộc tính

Trước khi thay đổi backend, có thể giảm công việc của truy vấn:

1. Chỉ truy vấn keyspace cần thiết bằng đúng entity type.
2. Tránh gọi cùng một query nhiều lần trong một request.
3. Tránh predicate có nhiều method call hoặc chuyển đổi không cần thiết.
4. Thu hẹp điều kiện để giảm số kết quả phải xử lý tiếp.
5. Giới hạn số entity đưa vào tầng API.
6. Dùng ID đã có khi nghiệp vụ cho phép.
7. Cache kết quả chỉ khi dữ liệu và invalidation policy phù hợp.
8. Đo riêng chi phí query và chi phí serialize response.

Lọc thêm điều kiện có thể giảm số kết quả, nhưng nếu query engine vẫn phải duyệt toàn bộ keyspace thì số entity được kiểm tra vẫn là O(n). Đừng nhầm kết quả ít với công việc tìm kiếm ít.

## 13. Đo hiệu năng một cách có ý nghĩa

Không nên kết luận từ một lần gọi hoặc dùng System.nanoTime() quanh một thao tác đơn lẻ trong unit test rồi coi đó là benchmark đáng tin cậy. JVM cần warm-up; JIT compilation, GC, cache CPU và tải nền có thể làm số đo dao động.

Khi so sánh findById và findByEmail, hãy giữ điều kiện thử nghiệm nhất quán:

- Dùng cùng dataset và số entity.
- Tách thời gian setup khỏi thời gian đo.
- Warm-up trước khi ghi kết quả.
- Chạy nhiều iteration và nhiều fork nếu dùng JMH.
- Thử cả hit, miss và tỷ lệ kết quả khác nhau.
- Dùng ID/email phân bố thực tế.
- Đo throughput, p50, p95 và allocation rate.
- Ghi rõ phiên bản JDK, Spring Data, adapter và cấu hình heap.

JMH là lựa chọn phù hợp để benchmark code JVM. Java Flight Recorder hoặc profiler có thể giúp xác định allocation, GC và hotspot.

Ví dụ thiết kế benchmark (mã rút gọn):

```java
import java.util.List;
import java.util.Optional;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class CustomerLookupBenchmark {

    @Param({"1000", "10000", "100000"})
    int size;

    private CustomerRepository repository;
    private String existingId;
    private String existingEmail;

    @Setup(Level.Trial)
    public void setup() {
        // Tạo repository và nạp dataset một lần trước khi đo.
        // Chọn ID/email tồn tại trong dataset.
    }

    @Benchmark
    public Optional<Customer> lookupById() {
        return repository.findById(existingId);
    }

    @Benchmark
    public List<Customer> scanByEmail() {
        return repository.findByEmail(existingEmail);
    }
}
```

Đây là khung benchmark cần bổ sung fixture, import JMH và cấu hình build. Đảm bảo setup không nằm trong phần đo. Nếu email duy nhất, scan có thể phải kiểm tra toàn bộ tập dữ liệu mới tìm thấy một kết quả; nếu email xuất hiện nhiều lần, cần đo cả chi phí tạo danh sách kết quả.

## 14. Khi nào Map adapter không còn phù hợp?

Map adapter hữu ích cho học tập, prototype, test và dữ liệu nhỏ có thể tái tạo. Khi workload tăng, cần xem xét:

- Tổng heap cần cho toàn bộ entity và index.
- Thời gian scan khi số entity tăng.
- Allocation và GC pause.
- Nhu cầu chia sẻ dữ liệu giữa nhiều instance.
- Nhu cầu persistence, backup và recovery.
- Nhu cầu secondary index và query planner.
- Yêu cầu transaction hoặc cập nhật nguyên tử.

Map adapter giữ dữ liệu trong bộ nhớ của tiến trình JVM. Dữ liệu mất khi tiến trình kết thúc; nhiều instance không tự chia sẻ cùng Map. Việc dùng KeyValueRepository hoặc KeyValueTemplate không biến Map thành database bền vững.

Nếu ứng dụng cần truy vấn theo nhiều thuộc tính, dữ liệu lớn hoặc index bền vững, hãy cân nhắc backend chuyên dụng và module Spring Data tương ứng. Chọn backend theo workload và yêu cầu vận hành thay vì chỉ dựa trên API repository giống nhau.

## 15. Những lỗi tối ưu thường gặp

| Cách làm | Vấn đề | Hướng xử lý |
|---|---|---|
| Dùng findByEmail rồi giả định có index | Query derivation không tự tạo secondary index | Đo query và xác minh adapter/backend |
| Quét keyspace nhiều lần trong cùng request | Lặp lại O(n) work | Tái sử dụng kết quả hoặc gom truy vấn |
| Tăng page size để giảm số request | Có thể làm collection kết quả và heap tăng mạnh | Chọn page size theo latency và bộ nhớ |
| Thêm index cho mọi property | Tăng bộ nhớ và chi phí ghi không cần thiết | Chỉ index thuộc tính có workload phù hợp |
| Dùng index phụ nhưng không cập nhật khi đổi property | Index stale hoặc mất bản ghi | Cập nhật đồng bộ, atomic hoặc có reconciliation |
| Dùng Map adapter cho dataset vượt heap | GC pressure hoặc OutOfMemoryError | Giới hạn dữ liệu hoặc chuyển backend |
| Đo benchmark ngay sau startup | JIT và warm-up làm số đo sai lệch | Dùng JMH với warm-up và nhiều iteration |
| Chỉ đo thời gian trung bình | Che giấu tail latency | Theo dõi p50/p95/p99 và allocation |
| Nghĩ pagination luôn giảm chi phí scan | Có thể vẫn phải duyệt toàn bộ tập | Dùng index hoặc cursor/keyset nếu hỗ trợ |

## 16. Checklist lựa chọn giữa ID lookup và property scan

1. Đã biết ID của entity chưa? Nếu có, ưu tiên tra cứu theo ID.
2. Property có thể trùng giá trị hay không?
3. Adapter có secondary index thực sự cho property đó không?
4. Nếu không có index, keyspace có bao nhiêu entity?
5. Mỗi lần query trả về bao nhiêu kết quả?
6. Query engine có phải materialize collection hoặc sort không?
7. Có truy vấn lặp lại cùng điều kiện trong một request không?
8. Index phụ có đáng với chi phí ghi và bộ nhớ không?
9. Có cần pagination, cursor hoặc batch processing không?
10. Heap, allocation rate và GC có nằm trong ngân sách không?
11. Đã benchmark đúng adapter, JDK và workload chưa?
12. Map adapter còn phù hợp với yêu cầu dữ liệu và độ bền không?

Tra cứu theo ID thường có chi phí thấp vì có thể truy cập trực tiếp entry trong keyspace. Truy vấn theo thuộc tính thường cần quét O(n) entity nếu không có index, đồng thời có thể tạo thêm collection và object tạm. Spring Data KeyValue cung cấp API thống nhất để thực hiện các thao tác này, nhưng độ phức tạp và giới hạn bộ nhớ do adapter, query engine, cấu trúc dữ liệu và workload quyết định. Hãy chọn cách truy vấn theo định danh sẵn có, xác minh index thực tế và đo trên dữ liệu đại diện trước khi tối ưu.
