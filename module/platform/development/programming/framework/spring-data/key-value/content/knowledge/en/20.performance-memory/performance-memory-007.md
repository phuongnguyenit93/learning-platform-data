# Thiết kế chỉ mục bổ sung khi adapter có nhu cầu truy vấn lớn

Khi dữ liệu còn ít, quét toàn bộ entity trong một keyspace có thể đủ nhanh. Khi số lượng bản ghi tăng, truy vấn theo email, trạng thái hoặc tenant có thể trở thành điểm nghẽn. Secondary index ánh xạ giá trị thuộc tính sang ID của entity để giảm số bản ghi cần đọc.

Trong Spring Data KeyValue, @Id xác định khóa chính trong keyspace. Các thuộc tính khác không tự động trở thành index chỉ vì repository có method findByEmail. Với Map adapter, truy vấn theo thuộc tính thường cần duyệt các giá trị nếu không có index riêng. KeyValueAdapter cũng không cung cấp mô hình secondary index thống nhất cho mọi backend.

## 1. Primary key và secondary index

Entity Customer có thể được ánh xạ vào keyspace customers. Primary key là ID; secondary index ánh xạ thuộc tính khác tới một hoặc nhiều ID.

```text
Primary store:
customers
  cus-001 -> Customer(...)
  cus-002 -> Customer(...)

Secondary index:
email:
  an@example.com   -> cus-001
  binh@example.com -> cus-002

status:
  ACTIVE -> {cus-001}
  PENDING -> {cus-002}
```

Primary store giữ entity đầy đủ. Secondary index giữ thông tin tối thiểu để tìm candidate ID. Sau khi có ID, query component đọc entity từ primary store và kiểm tra lại điều kiện.

Không nên nhầm secondary index với keyspace. Keyspace chia entity theo nhóm logic; ID định danh bản ghi; secondary index cung cấp đường tìm kiếm bổ sung theo thuộc tính.

## 2. Xác định workload trước khi tạo index

Không nên tạo index cho mọi property. Mỗi index tiêu tốn bộ nhớ và làm tăng công việc khi ghi. Trước khi thiết kế, hãy thu thập access pattern:

- Thuộc tính nào được dùng thường xuyên trong điều kiện lọc?
- Truy vấn cần equality, range, prefix hay nhiều điều kiện?
- Một giá trị thường khớp với bao nhiêu entity?
- Tỷ lệ đọc so với ghi là bao nhiêu?
- Dữ liệu có thường xuyên đổi thuộc tính được index không?
- Truy vấn cần sort hoặc pagination không?
- Có yêu cầu duy nhất cho thuộc tính không?
- Có phân vùng theo tenant không?

Một index thường đáng cân nhắc khi truy vấn theo thuộc tính chạy thường xuyên, keyspace lớn, scan gây latency/CPU đáng kể và chi phí duy trì index thấp hơn lợi ích đọc.

| Truy vấn | Tần suất | Số bản ghi khớp | Hướng thiết kế |
|---|---:|---:|---|
| Tìm Customer theo ID | Rất cao | 1 | Dùng primary key |
| Tìm theo email duy nhất | Cao | 1 | Unique index |
| Tìm theo status | Cao | Nhiều | Non-unique index |
| Tìm theo khoảng age | Trung bình | Nhiều | Range index |
| Tìm theo tenant và status | Cao | Một phần | Composite index |
| Tìm theo tên tùy ý, ít dùng | Thấp | Không xác định | Scan có thể đủ |

Độ chọn lọc (selectivity) quan trọng. Index theo status chỉ có hai giá trị ACTIVE và INACTIVE có thể trả về phần lớn dữ liệu; nó vẫn có ích nếu kết hợp với tenant hoặc điều kiện chọn lọc khác.

## 3. Các loại secondary index

### 3.1. Equality index

Equality index hỗ trợ điều kiện bằng như email = giá trị hoặc status = giá trị.

Với thuộc tính không duy nhất, cấu trúc thường là:

```text
Map<NormalizedValue, Set<EntityId>>
```

Một giá trị có thể ánh xạ tới nhiều ID. Tra cứu lấy tập ID tương ứng rồi đọc entity trong primary store.

### 3.2. Unique index

Unique index ánh xạ một giá trị sang một ID duy nhất:

```text
Map<NormalizedEmail, EntityId>
```

Ví dụ email cần duy nhất trong một tenant. Khi thêm entity mới, thao tác chiếm giá trị phải có tính nguyên tử. Nếu chỉ kiểm tra giá trị đã tồn tại rồi mới ghi, hai request đồng thời có thể cùng vượt qua bước kiểm tra.

Unique index cần xác định phạm vi duy nhất: toàn hệ thống, trong một tenant, hay trong một keyspace. Phạm vi đó phải được phản ánh trong index key.

### 3.3. Range index

Range index hỗ trợ điều kiện lớn hơn, nhỏ hơn hoặc khoảng thời gian:

- age >= 18
- createdAt từ ngày A đến ngày B
- score trong một khoảng

Cấu trúc có thứ tự như TreeMap hoặc NavigableMap có thể hỗ trợ lấy một dải giá trị. Độ phức tạp thường gần O(log n + k) cho thao tác tìm range và duyệt k kết quả, tùy cấu trúc và cách xử lý duplicate value.

Một hash map không giữ thứ tự, nên không thể tự đáp ứng range query hiệu quả.

### 3.4. Composite index

Composite index kết hợp nhiều thuộc tính, ví dụ tenantId và status:

```text
(tenant-01, ACTIVE)  -> {cus-001, cus-008}
(tenant-01, PENDING) -> {cus-004}
(tenant-02, ACTIVE)  -> {cus-021, cus-022}
```

Composite index hữu ích khi truy vấn thường xuyên dùng cùng một nhóm điều kiện. Với cấu trúc hash map theo tuple, truy vấn thường cần giá trị của toàn bộ tuple. Nếu cần prefix hoặc range trên thành phần đầu, phải chọn cấu trúc có thứ tự và thiết kế comparator phù hợp.

Không nên tạo mọi hoán vị của các thuộc tính. Mỗi index mới tăng chi phí ghi, bộ nhớ và độ phức tạp đồng bộ.

## 4. Chọn cấu trúc dữ liệu cho index

| Cấu trúc | Truy vấn phù hợp | Đặc điểm |
|---|---|---|
| HashMap<K, ID> | Equality, giá trị duy nhất | Tra cứu trung bình gần O(1), không giữ thứ tự |
| HashMap<K, Set<ID>> | Equality, giá trị trùng | Một giá trị ánh xạ nhiều entity |
| TreeMap / NavigableMap | Range và thứ tự | Duy trì thứ tự, thường O(log n) cho cập nhật/tìm kiếm |
| Composite key map | Equality nhiều điều kiện | Tra cứu tuple chính xác |
| Inverted index | Token, tag hoặc từ khóa | Một token ánh xạ tới tập ID |
| Native index của backend | Truy vấn theo khả năng database | Backend quản lý index và query plan |

Với index nhiều giá trị, không dùng Map<String, String> nếu một giá trị có thể thuộc nhiều entity. Dùng tập ID hoặc cấu trúc tương đương.

## 5. Chuẩn hóa giá trị trước khi lập index

Giá trị dùng để index phải được chuẩn hóa giống nhau ở cả lúc ghi và lúc truy vấn. Với email, ví dụ có thể trim khoảng trắng và chuyển về chữ thường:

```java
import java.util.Locale;

public final class IndexKeys {

    private IndexKeys() {
    }

    public static String normalizeEmail(String email) {
        if (email == null) {
            throw new IllegalArgumentException("email must not be null");
        }

        return email.trim().toLowerCase(Locale.ROOT);
    }
}
```

Chuẩn hóa cần phản ánh semantics nghiệp vụ. Không phải mọi chuỗi đều có thể lowercase an toàn; với tên riêng hoặc dữ liệu ngôn ngữ, quy tắc so sánh có thể phụ thuộc locale và collation. Không tự ý chuẩn hóa dữ liệu theo cách làm hai giá trị nghiệp vụ khác nhau trở thành một.

Nếu index theo ngày hoặc số, hãy giữ kiểu dữ liệu có thứ tự thay vì chuyển tùy tiện sang chuỗi. Nếu index theo tenant, phải đưa tenant vào khóa index để tránh trộn dữ liệu giữa các phạm vi.

## 6. Ví dụ non-unique index bằng ConcurrentHashMap

Ví dụ dưới đây minh họa index status ánh xạ tới nhiều Customer ID. Đây là cấu trúc index do ứng dụng quản lý, không phải tính năng tự động được bật trong MapKeyValueAdapter.

```java
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class CustomerStatusIndex {

    private final ConcurrentMap<String, Set<String>> idsByStatus =
            new ConcurrentHashMap<>();

    public void add(String status, String customerId) {
        idsByStatus.compute(status, (key, current) -> {
            Set<String> updated =
                    current == null ? new HashSet<>() : new HashSet<>(current);

            updated.add(customerId);
            return Set.copyOf(updated);
        });
    }

    public void remove(String status, String customerId) {
        idsByStatus.computeIfPresent(status, (key, current) -> {
            Set<String> updated = new HashSet<>(current);
            updated.remove(customerId);

            return updated.isEmpty() ? null : Set.copyOf(updated);
        });
    }

    public Set<String> findIds(String status) {
        return idsByStatus.getOrDefault(status, Set.of());
    }
}
```

Các thao tác cập nhật dùng compute để thay thế snapshot của tập ID theo từng status. Set được lưu là immutable snapshot, nên caller không thể sửa trực tiếp index thông qua tập kết quả.

Đây là ví dụ đơn giản cho index trong một JVM. Nó chưa giải quyết tính nguyên tử giữa index và primary store, phục hồi sau lỗi hoặc chia sẻ index giữa nhiều instance. Những vấn đề đó cần được xử lý ở tầng lưu trữ và quy trình cập nhật.

Nếu giá trị status có thể null, cần định nghĩa một bucket riêng hoặc bỏ qua index cho giá trị null. ConcurrentHashMap không chấp nhận null key.

## 7. Unique index và thao tác chiếm khóa

Unique index cho email có thể được biểu diễn bằng ConcurrentMap<String, String>:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class CustomerEmailUniqueIndex {

    private final ConcurrentMap<String, String> customerIdByEmail =
            new ConcurrentHashMap<>();

    public boolean claim(String normalizedEmail, String customerId) {
        String existing =
                customerIdByEmail.putIfAbsent(normalizedEmail, customerId);

        return existing == null || existing.equals(customerId);
    }

    public void release(String normalizedEmail, String customerId) {
        customerIdByEmail.remove(normalizedEmail, customerId);
    }

    public String findCustomerId(String normalizedEmail) {
        return customerIdByEmail.get(normalizedEmail);
    }
}
```

putIfAbsent là thao tác nguyên tử trên một key trong ConcurrentMap. Nó giúp hai thread trong cùng JVM không cùng chiếm một email cho hai ID khác nhau thông qua cùng instance index.

Tuy nhiên, điều này không tạo unique constraint bền vững trên nhiều instance. Mỗi instance có thể có một map riêng. Nếu backend hỗ trợ unique constraint hoặc conditional write, hãy ưu tiên primitive của backend và để backend làm nguồn quyết định cuối cùng.

Khi đổi email, cần chiếm email mới trước khi giải phóng email cũ, sau đó phối hợp với cập nhật primary record. Nếu ghi entity thất bại, phải giải phóng reservation mới. Đây vẫn là chuỗi nhiều bước; muốn bảo đảm mạnh hơn cần transaction hoặc primitive atomic phù hợp.

## 8. Tích hợp index vào repository fragment

Một index chỉ có tác dụng nếu query path thực sự sử dụng nó. Có thể tạo repository fragment cho các truy vấn theo status:

```java
import java.util.List;

public interface CustomerIndexedSearch {
    List<Customer> findByStatusUsingIndex(String status);
}
```

Repository cụ thể kết hợp fragment:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String>,
                CustomerIndexedSearch {
}
```

Implementation fragment lấy candidate ID từ index rồi đọc entity theo ID:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerIndexedSearchImpl
        implements CustomerIndexedSearch {

    private final KeyValueOperations operations;
    private final CustomerStatusIndex statusIndex;

    public CustomerIndexedSearchImpl(
            KeyValueOperations operations,
            CustomerStatusIndex statusIndex) {
        this.operations = operations;
        this.statusIndex = statusIndex;
    }

    @Override
    public List<Customer> findByStatusUsingIndex(String status) {
        return statusIndex.findIds(status).stream()
                .map(id -> operations.findById(id, Customer.class))
                .filter(Objects::nonNull)
                .filter(customer -> Objects.equals(status, customer.getStatus()))
                .collect(Collectors.toList());
    }
}
```

Việc kiểm tra lại status sau khi hydrate giúp tránh trả về entity không còn phù hợp nếu index bị stale trong lúc cập nhật. Tùy yêu cầu, có thể loại ID không còn tồn tại khỏi index như một bước self-healing.

Tên implementation fragment cần tuân theo quy tắc discovery và cấu hình postfix của Spring Data trong dự án. Ví dụ dùng hậu tố Impl phổ biến. Cần xác minh repository infrastructure thực tế đã composition fragment này vào proxy.

## 9. Cập nhật index khi tạo, sửa và xóa entity

Index phải được duy trì trong toàn bộ vòng đời entity. Với status index, quy tắc là:

- Create: thêm ID vào bucket của status mới.
- Update status: xóa ID khỏi bucket cũ, thêm vào bucket mới.
- Delete: xóa ID khỏi bucket tương ứng.
- Rebuild: quét primary store và dựng lại index khi cần.

Ví dụ logic cập nhật:

```java
public Customer updateStatus(Customer oldCustomer, Customer updatedCustomer) {

    Customer saved = customerRepository.save(updatedCustomer);

    if (!Objects.equals(oldCustomer.getStatus(), saved.getStatus())) {
        statusIndex.remove(oldCustomer.getStatus(), saved.getId());
        statusIndex.add(saved.getStatus(), saved.getId());
    }

    return saved;
}
```

Đoạn code minh họa thứ tự thao tác, nhưng chưa cung cấp tính nguyên tử. Nếu save thành công rồi index update thất bại, index có thể thiếu ID. Nếu index update trước rồi save thất bại, index có thể chứa dữ liệu chưa tồn tại. Hãy chọn chiến lược consistency phù hợp thay vì coi đoạn code này là transaction.

Nếu update thay đổi nhiều thuộc tính được index, cần cập nhật tất cả index bị ảnh hưởng. Nên gom logic này trong một service hoặc component ghi duy nhất để các đường ghi khác không quên duy trì index.

## 10. Giữ primary store và index nhất quán

Có ba chiến lược phổ biến:

### Đồng bộ trong cùng transaction

Nếu backend hỗ trợ transaction bao trùm primary record và index, hãy ghi cả hai trong cùng transaction. Khi một phần thất bại, transaction rollback toàn bộ.

Không phải mọi KeyValueAdapter đều hỗ trợ transaction. Map adapter không tự cung cấp transaction bền vững chỉ vì nhiều Map nằm trong cùng JVM.

### Ghi primary store rồi phát change event

Có thể ghi entity trước, sau đó phát event để worker cập nhật index. Cách này tạo độ trễ nhất quán. Trong khoảng thời gian đó, query theo index có thể thiếu hoặc thừa candidate.

Nếu không được phép mất event, cần cơ chế bền vững như transactional outbox hoặc change log. ApplicationEvent trong bộ nhớ không bảo đảm event còn tồn tại sau khi tiến trình dừng.

### Rebuild hoặc reconciliation định kỳ

Nếu index có thể tái tạo từ primary store, chạy tác vụ kiểm tra và sửa sai lệch. Đây là cách hữu ích cho index phụ có thể phục hồi, nhưng không thay thế transaction nếu ứng dụng yêu cầu consistency tức thời.

| Chiến lược | Consistency | Độ phức tạp | Phù hợp |
|---|---|---|---|
| Transaction chung | Mạnh nếu backend hỗ trợ | Phụ thuộc transaction manager/store | Dữ liệu cần cập nhật đồng bộ |
| Event/outbox | Thường eventual consistency | Cần consumer, retry, deduplication | Workload ghi lớn, chấp nhận độ trễ |
| Rebuild/reconcile | Có khoảng thời gian lệch | Cần job và quy trình phục hồi | Index có thể tái tạo |

## 11. Rebuild index và xử lý dữ liệu cũ

Khi ứng dụng thêm index mới hoặc thay đổi cách chuẩn hóa key, index hiện có có thể thiếu hoặc sai dữ liệu. Cần có quy trình rebuild:

1. Chọn phiên bản schema/index mới.
2. Tạo cấu trúc index mới ở vùng riêng.
3. Quét primary store theo từng batch nếu API hỗ trợ.
4. Tính lại index key từ entity hiện tại.
5. Ghi candidate ID vào index mới.
6. Đối chiếu số lượng và mẫu dữ liệu.
7. Chuyển query path sang index mới.
8. Theo dõi lỗi và giữ khả năng quay lại index cũ trong giai đoạn chuyển đổi.

Nếu ghi vẫn diễn ra trong lúc rebuild, cần đảm bảo các thay đổi mới không bị bỏ sót. Có thể dùng change log/watermark, tạm dừng ghi trong cửa sổ ngắn hoặc chạy dual-write có kiểm soát rồi đối soát trước khi chuyển index.

Không nên xóa index cũ ngay khi index mới vừa được dựng xong nếu chưa xác minh độ đầy đủ và tính nhất quán.

## 12. Chọn index cho nhiều điều kiện

Giả sử truy vấn cần tìm Customer theo tenantId và status. Có hai cách:

- Dùng hai index riêng, lấy hai tập ID rồi giao nhau.
- Dùng composite index ánh xạ tuple tenantId và status tới tập ID.

Với hai index riêng:

```text
tenantIndex[tenant-01] = {cus-001, cus-002, cus-004}
statusIndex[ACTIVE]   = {cus-001, cus-003, cus-004}

intersection = {cus-001, cus-004}
```

Khi giao nhiều tập, bắt đầu với tập nhỏ nhất thường giảm số phép kiểm tra. Sau khi có candidate IDs, đọc entity và xác minh toàn bộ predicate.

Composite index giảm bước giao tập khi truy vấn thường dùng cùng tổ hợp thuộc tính. Nhưng nó tốn thêm bộ nhớ và không nhất thiết hỗ trợ truy vấn chỉ theo một thành phần. Chọn dựa trên access pattern thực tế.

## 13. Index cho range và sort

Nếu truy vấn thường xuyên theo khoảng ngày hoặc điểm số, cấu trúc có thứ tự có thể phù hợp:

```java
import java.time.Instant;
import java.util.NavigableMap;
import java.util.Set;
import java.util.concurrent.ConcurrentSkipListMap;

public final class CustomerCreatedAtIndex {

    private final NavigableMap<Instant, Set<String>> idsByCreatedAt =
            new ConcurrentSkipListMap<>();

    // Pseudocode: cập nhật bucket phải dùng cơ chế đồng bộ phù hợp
    // để tránh ghi đè tập ID khi nhiều thread cùng thay đổi một timestamp.
}
```

Ví dụ trên chỉ minh họa cấu trúc có thứ tự. Với timestamp trùng nhau, mỗi timestamp cần một tập ID. Cập nhật bucket phải được đồng bộ đúng cách; không nên dùng một mutable HashSet chia sẻ mà không có khóa.

Range query có thể lấy subMap, headMap hoặc tailMap theo khoảng. Tuy nhiên, sort theo nhiều thuộc tính, null ordering và tie-breaker cần được định nghĩa rõ. Nếu cần pagination ổn định, nên có thứ tự phụ theo ID để hai entity cùng timestamp không đổi vị trí bất định giữa các trang.

## 14. Chọn candidate và kiểm tra lại dữ liệu

Một query path dùng index thường gồm:

1. Chọn index tương ứng với predicate.
2. Lấy tập candidate ID.
3. Kết hợp các tập ID nếu có nhiều điều kiện.
4. Đọc entity theo ID từ primary store.
5. Bỏ qua ID đã stale hoặc entity đã bị xóa.
6. Kiểm tra lại predicate trên entity hiện tại.
7. Sort, paginate và trả kết quả.

Bước kiểm tra lại predicate là lớp bảo vệ trước index stale hoặc điều kiện chuẩn hóa không khớp. Nó cũng giúp query component giữ đúng semantics nếu index chỉ dùng để thu hẹp candidate.

Nếu index trả về candidate set lớn gần bằng toàn bộ keyspace, chi phí hydrate và kiểm tra lại có thể không tốt hơn scan. Hãy đo selectivity và tổng chi phí, không chỉ đo thời gian tra cứu index.

## 15. Chi phí bộ nhớ và ghi

Mỗi index lưu thêm key và reference tới ID. Với index nhiều giá trị, cùng một entity có thể xuất hiện trong nhiều bucket. Composite index có thể nhân đôi hoặc nhân nhiều lần thông tin định danh.

Một mô hình khái niệm:

```text
M_total =
    M_primary_entities
  + M_index_keys
  + M_index_buckets
  + M_id_references
  + M_query_candidates
```

Chi phí ghi cũng tăng. Một lần update Customer có thể phải:

- Ghi primary entity.
- Gỡ ID khỏi index cũ.
- Thêm ID vào index mới.
- Cập nhật unique index.
- Cập nhật composite index.
- Phát change event hoặc ghi outbox.

Nếu có q index bị ảnh hưởng, một thao tác ghi có thể cần cập nhật O(q) cấu trúc ngoài primary store. Index không miễn phí; nó chuyển một phần chi phí từ đọc sang ghi và bộ nhớ.

## 16. Khi nào index không đáng dùng?

Không nên tạo index nếu:

- Keyspace còn nhỏ và scan đủ nhanh.
- Truy vấn hiếm khi chạy.
- Thuộc tính thay đổi liên tục.
- Index có cardinality thấp và không giúp giảm candidate đáng kể.
- Bộ nhớ đang là tài nguyên giới hạn.
- Backend đã có index phù hợp.
- Chi phí consistency và rebuild lớn hơn lợi ích đọc.

Với workload đọc ít, ghi nhiều, scan có thể đơn giản hơn. Với workload đọc nhiều và filter chọn lọc, index có thể đem lại lợi ích rõ rệt. Cần benchmark trên dữ liệu đại diện để xác định điểm cân bằng.

## 17. Giới hạn tích hợp với Spring Data KeyValue

Spring Data KeyValue cung cấp repository, KeyValueTemplate, mapping metadata, query engine và KeyValueAdapter. Tuy nhiên, một cấu trúc Map do ứng dụng tự tạo không tự được query engine sử dụng.

Có ba cách tích hợp phổ biến:

1. **Repository fragment:** triển khai method truy vấn riêng, dùng index để lấy candidate ID rồi hydrate entity.
2. **Custom query component/query engine:** tích hợp index vào bước lập kế hoạch và thực thi query nếu extension point của phiên bản hỗ trợ.
3. **Adapter/backend có native index:** dùng khả năng index của backend thông qua module hoặc adapter tương ứng.

KeyValueAdapter là SPI lưu trữ, không nên giả định rằng nó có API chung để khai báo index cho mọi property. Nếu triển khai adapter tùy chỉnh, cần xác định rõ cách adapter duy trì index, xử lý atomic update, query range và phục hồi dữ liệu.

Với MapKeyValueAdapter, index phụ thường do ứng dụng quản lý hoặc do một adapter tùy chỉnh quản lý. Đừng tạo một Map index riêng rồi vẫn gọi query path mặc định mà không có thành phần nào đọc Map đó.

## 18. Kiểm thử index

Index cần test correctness và consistency, không chỉ test lookup nhanh.

Các trường hợp cơ bản:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Tạo entity | ID xuất hiện trong bucket đúng |
| Hai entity cùng status | Cả hai ID cùng được tìm thấy |
| Đổi status | ID rời bucket cũ và vào bucket mới |
| Xóa entity | ID được gỡ khỏi các index |
| Unique email trùng | Chỉ một ID chiếm được giá trị |
| Cùng ID nhưng tenant khác | Không rò kết quả giữa tenant |
| Entity bị xóa nhưng index còn ID | Query bỏ qua stale ID và có thể sửa index |
| Rebuild index | Kết quả trước/sau rebuild tương đương |
| Ghi đồng thời | Không mất ID hoặc tạo duplicate sai |
| Lỗi giữa primary write và index update | Reconciliation khôi phục được trạng thái |

Ví dụ unit test cho status index:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class CustomerStatusIndexTest {

    @Test
    void supportsMultipleIdsAndRemoval() {
        CustomerStatusIndex index = new CustomerStatusIndex();

        index.add("ACTIVE", "cus-001");
        index.add("ACTIVE", "cus-002");

        assertEquals(
                Set.of("cus-001", "cus-002"),
                index.findIds("ACTIVE")
        );

        index.remove("ACTIVE", "cus-001");

        assertEquals(
                Set.of("cus-002"),
                index.findIds("ACTIVE")
        );
    }
}
```

Integration test cần khởi tạo repository fragment, primary store và index cùng cấu hình với ứng dụng. Kiểm tra rằng truy vấn thực sự đi qua index; nếu chỉ test class index riêng, chưa chứng minh repository đã dùng index.

## 19. Đo lợi ích của index

So sánh ít nhất hai đường truy vấn trên cùng một dataset:

- Scan toàn bộ keyspace.
- Lookup candidate qua index rồi hydrate entity.

Đo:

- Latency p50/p95/p99.
- Throughput.
- Số entity được kiểm tra.
- Kích thước candidate set.
- Allocation rate và GC.
- Thời gian ghi khi index được cập nhật.
- Bộ nhớ index sau khi nạp dataset.
- Chi phí rebuild và thời gian phục hồi.

JMH phù hợp để benchmark JVM code với warm-up và nhiều iteration. Với ứng dụng chạy thật, dùng profiler/JFR và metrics để quan sát latency, heap, GC và tỷ lệ truy vấn theo từng access pattern.

Không chỉ đo lookup Map index. Đường truy vấn hoàn chỉnh còn phải đọc entity theo ID, xác minh predicate, sort và paginate. Một index có lookup rất nhanh nhưng trả về quá nhiều candidate vẫn có thể không cải thiện đáng kể.

## 20. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tạo index cho mọi field | Tăng heap và write amplification | Chọn theo access pattern |
| Dùng một ID cho giá trị không unique | Ghi đè hoặc mất kết quả | Ánh xạ tới Set<ID> |
| Chuẩn hóa lúc ghi khác lúc đọc | Không tìm thấy dữ liệu | Dùng cùng một hàm canonicalization |
| Cập nhật primary store nhưng quên index | Index stale | Gom logic ghi và có reconciliation |
| Cho rằng ConcurrentHashMap bảo đảm transaction | Primary và nhiều index vẫn có thể lệch | Dùng transaction/atomic backend hoặc repair |
| Không đưa tenant vào index key | Rò dữ liệu giữa tenant hoặc trả candidate sai | Dùng composite key có tenant |
| Không xóa ID khỏi index | Bucket chứa stale ID | Cập nhật delete và dọn stale entry |
| Dùng hash index cho range query | Không có thứ tự để lấy range hiệu quả | Dùng ordered index hoặc backend native |
| Chỉ test index độc lập | Repository có thể không dùng index | Integration test query path |
| Thêm index mà không benchmark | Tăng độ phức tạp nhưng không cải thiện workload | Đo trước/sau với dữ liệu đại diện |

## 21. Quy trình thiết kế secondary index

1. Thu thập query pattern và đo chi phí scan hiện tại.
2. Xác định equality, unique, range hay composite query.
3. Ước lượng selectivity và số candidate dự kiến.
4. Chọn cấu trúc dữ liệu phù hợp.
5. Xác định quy tắc chuẩn hóa, null và tenant scope.
6. Thiết kế cập nhật index cho create, update và delete.
7. Chọn consistency strategy: transaction, outbox/event hoặc rebuild.
8. Tích hợp index vào repository fragment, query engine hoặc backend native.
9. Hydrate entity theo ID và xác minh lại predicate.
10. Viết test correctness, concurrency, stale entry và rebuild.
11. Benchmark cả đường đọc hoàn chỉnh lẫn write amplification.
12. Theo dõi heap, GC, latency và độ lệch index trong vận hành.

Secondary index giúp truy vấn theo thuộc tính không phải quét toàn bộ keyspace, nhưng đổi lại ứng dụng phải quản lý thêm bộ nhớ, chi phí ghi và tính nhất quán. Trong Spring Data KeyValue, cần nối index vào đúng query path thông qua fragment, query engine hoặc backend hỗ trợ; chỉ tạo thêm một Map không khiến repository tự động sử dụng index. Hãy bắt đầu từ workload thực tế, chọn cấu trúc phù hợp và thiết kế quy trình cập nhật cùng phục hồi trước khi đưa index vào production.

