# Tiêu chí chuyển sang kho lưu trữ chuyên dụng khi vượt giới hạn

Trong module **SPRING_DATA_KEY_VALUE**, `KeyValueTemplate`, repository và Map adapter giúp thực hành mô hình entity, keyspace và ID với cấu hình đơn giản. Map adapter giữ dữ liệu trong bộ nhớ của tiến trình Java, phù hợp với demo, kiểm thử và trạng thái tạm có thể tạo lại. Khi ứng dụng bắt đầu cần dữ liệu bền vững, chia sẻ giữa nhiều instance, truy vấn có chỉ mục hoặc dung lượng vượt khả năng heap, cần đánh giá việc chuyển sang một kho lưu trữ chuyên dụng.

Không có một con số bản ghi cố định mà tại đó mọi ứng dụng phải rời Map. Quyết định nên dựa trên yêu cầu nghiệp vụ, số liệu đo trong workload thực tế và giới hạn vận hành. Một keyspace vài nghìn entity lớn có thể gây áp lực bộ nhớ hơn một keyspace hàng triệu giá trị nhỏ; một ứng dụng ít truy vấn có thể chấp nhận quét Map lâu hơn một API có SLA độ trễ nghiêm ngặt.

## 1. Hiểu giới hạn của Map adapter

Map adapter lưu các entry trong heap của JVM. Mỗi entry được tổ chức theo keyspace và ID, nhưng dữ liệu không tự được chia sẻ giữa các tiến trình và không tự tồn tại sau khi tiến trình kết thúc.

```text
Application instance A                  Application instance B
┌──────────────────────────┐             ┌──────────────────────────┐
│ JVM heap                 │             │ JVM heap                 │
│ MapKeyValueAdapter       │             │ MapKeyValueAdapter       │
│ customers: c-001 -> ...  │             │ customers: c-001 -> ...  │
└──────────────────────────┘             └──────────────────────────┘
        dữ liệu riêng                            dữ liệu riêng
```

Hai instance có thể cùng dùng tên keyspace `customers` nhưng mỗi instance giữ một Map riêng. Ghi vào instance A không làm instance B nhìn thấy thay đổi. Khi instance A dừng, các entry chỉ nằm trong heap của A sẽ mất nếu ứng dụng không có cơ chế xuất hoặc lưu dữ liệu riêng.

Những giới hạn chính cần đánh giá:

- **Dung lượng:** dữ liệu và object phụ trợ chiếm heap; không có giới hạn dung lượng nghiệp vụ hoặc eviction policy tự động theo yêu cầu.
- **Độ bền:** Map trong heap không tự cung cấp persistence, backup và restore.
- **Chia sẻ:** nhiều JVM không dùng chung một Map.
- **Truy vấn:** lọc theo thuộc tính có thể phải duyệt keyspace; sort và pagination có thể tạo collection tạm.
- **Đồng thời:** cấu trúc Map có thể hỗ trợ thao tác thread-safe, nhưng không tự cung cấp transaction nhiều bản ghi hoặc phối hợp writer giữa nhiều instance.
- **Vận hành:** dữ liệu, giám sát, backup, phục hồi và nâng cấp gắn chặt với vòng đời ứng dụng.

Map adapter vẫn là lựa chọn hợp lý nếu các giới hạn trên phù hợp với mục đích sử dụng. Chuyển kho chỉ có ý nghĩa khi backend mới giải quyết được một yêu cầu cụ thể mà ứng dụng đang gặp.

## 2. Dấu hiệu cho thấy ứng dụng đang vượt giới hạn

Hãy xem xét chuyển kho khi một hoặc nhiều dấu hiệu xuất hiện thường xuyên và có ảnh hưởng thực tế:

| Dấu hiệu | Điều đang xảy ra | Rủi ro nếu tiếp tục dùng Map |
|---|---|---|
| Heap tăng liên tục theo dữ liệu | Entity và object con tích lũy trong JVM | GC kéo dài hoặc `OutOfMemoryError` |
| P95/P99 truy vấn vượt SLO | Quét, lọc hoặc sort tốn thời gian | Request chậm, timeout và giảm throughput |
| Nhiều request tạo collection lớn | Query đồng thời tạo allocation tạm | Áp lực GC và độ trễ tăng đột biến |
| Cần nhiều instance cùng đọc/ghi | Mỗi JVM có Map riêng | Dữ liệu lệch nhau giữa replica |
| Cần giữ dữ liệu qua restart | Trạng thái chỉ nằm trong heap | Mất dữ liệu khi tiến trình dừng |
| Cần backup/restore hoặc audit | Không có kho độc lập để vận hành dữ liệu | Khó phục hồi và khó đáp ứng yêu cầu quản trị |
| Truy vấn cần index hoặc filter phức tạp | Map adapter phải kiểm tra nhiều entry | CPU tăng theo kích thước keyspace |
| Cần atomic update hoặc transaction | Read-check-write gồm nhiều thao tác | Lost update hoặc trạng thái không nhất quán |
| Dữ liệu có TTL/retention nghiêm ngặt | Cần hết hạn, lưu trữ lạnh hoặc xóa theo chính sách | Dữ liệu chiếm bộ nhớ hoặc tồn tại lâu hơn yêu cầu |

Một dấu hiệu đơn lẻ chưa nhất thiết buộc phải chuyển kho. Ví dụ, một đợt heap tăng có thể do memory leak ở nơi khác; truy vấn chậm có thể do comparator hoặc code gọi lặp lại. Trước khi thay backend, xác định nguyên nhân bằng số liệu và profiling.

## 3. Tiêu chí về dung lượng và bộ nhớ

Không đánh giá dung lượng chỉ bằng số lượng entity. Cần tính đến kích thước object, object con, key, cấu trúc Map, collection tạm và số request chạy đồng thời.

Một mô hình lập ngân sách heap đơn giản:

```text
Heap cần thiết
  = baseline của ứng dụng
  + dữ liệu Map đang lưu
  + allocation tạm ở mức tải đỉnh
  + headroom cho GC, burst và tăng trưởng
```

Đây là mô hình lập kế hoạch, không phải công thức đo chính xác. Dữ liệu Map có thể giữ tham chiếu đến graph object lớn; một entity có collection lồng nhau hoặc payload chuỗi dài sẽ tiêu thụ nhiều bộ nhớ hơn một record nhỏ.

Hãy thu thập:

- Heap used/committed tại trạng thái ổn định và tải đỉnh.
- Kích thước gần đúng của từng loại entity và số lượng object con.
- Số entry theo keyspace và tốc độ tăng trưởng theo ngày/tuần.
- Allocation rate khi chạy `findAll`, filter, count, sort và pagination.
- Tần suất và thời gian GC pause.
- Tỷ lệ heap còn trống khi đạt tải đỉnh và trong quá trình deploy/rolling restart.

Nếu dữ liệu chiếm phần lớn heap và không có giới hạn tăng trưởng, tăng `-Xmx` chỉ trì hoãn vấn đề. Khi heap cần thiết tiến gần giới hạn an toàn của container hoặc máy, backend lưu trữ ngoài heap có thể phù hợp hơn.

## 4. Tiêu chí về hiệu năng truy vấn

Map phù hợp với tra cứu theo ID khi adapter sử dụng cấu trúc hash phù hợp. Nhưng các query theo thuộc tính có thể phải quét keyspace nếu không có secondary index. Sắp xếp và phân trang có thể yêu cầu materialize kết quả trong bộ nhớ.

Hãy đo riêng các workload thay vì dùng một benchmark tổng hợp:

| Workload | Chỉ số nên theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| `findById` / `existsById` | p50/p95/p99, throughput | Tra cứu theo ID có đáp ứng SLA không? |
| Lọc một thuộc tính | Latency, CPU, số entity được kiểm tra | Query có phải quét toàn keyspace không? |
| Lọc nhiều điều kiện | CPU và latency theo số điều kiện | Có thể giảm dữ liệu đầu vào hoặc cần index? |
| `count()` | Latency và tần suất gọi | Adapter lấy kích thước Map hay phải duyệt? |
| Count có điều kiện | Latency và allocation | Có tạo thêm một lượt scan không? |
| Sort toàn bộ | CPU, heap tạm và GC | Số phần tử sort có còn trong ngân sách? |
| Trang đầu/trang sâu | p95/p99 theo offset | Chi phí có tăng mạnh ở trang sâu? |
| Nhiều truy vấn đồng thời | Throughput, queueing và GC | Tải đồng thời có làm suy giảm toàn hệ thống? |

Đặt SLO cho từng luồng quan trọng, ví dụ độ trễ p95/p99 và throughput tối thiểu. Khi Map liên tục vi phạm SLO ở tải dự kiến và việc tối ưu ứng dụng không đủ, đó là bằng chứng để đánh giá backend có query engine và index phù hợp.

Không sử dụng một ngưỡng millisecond hoặc số entity chung cho mọi dự án. SLA, phần cứng, kích thước object, tỷ lệ đọc/ghi và kiểu truy vấn khác nhau sẽ tạo ra điểm giới hạn khác nhau.

## 5. Tiêu chí về độ bền và phục hồi dữ liệu

Nếu dữ liệu có giá trị sau khi tiến trình dừng, Map adapter trong heap không đáp ứng yêu cầu đó nếu không có cơ chế persistence bên ngoài.

Hãy hỏi:

1. Có chấp nhận mất toàn bộ dữ liệu khi restart hoặc crash không?
2. Có cần backup theo lịch và kiểm tra khả năng restore không?
3. Có cần replication hoặc failover khi một node hỏng không?
4. Mất dữ liệu tối đa bao lâu là chấp nhận được (RPO)?
5. Hệ thống cần khôi phục trong bao lâu (RTO)?
6. Có yêu cầu retention, audit, legal hold hoặc xóa dữ liệu theo chính sách không?

Nếu câu trả lời đòi hỏi khả năng phục hồi có thể kiểm chứng, hãy chọn backend có persistence, backup/restore và quy trình vận hành đáp ứng các mục tiêu đó. Một dịch vụ được gọi là in-memory vẫn có thể hỗ trợ persistence, nhưng mức độ bền phụ thuộc cấu hình, replication và cách vận hành cụ thể; không suy ra durability chỉ từ tên sản phẩm.

## 6. Tiêu chí về chia sẻ dữ liệu và mở rộng nhiều instance

Khi triển khai nhiều replica để tăng throughput hoặc tính sẵn sàng, dữ liệu Map cục bộ trở thành một vấn đề kiến trúc. Mỗi replica có trạng thái riêng, nên load balancer có thể gửi hai request liên tiếp đến hai instance và nhận hai kết quả khác nhau.

Nếu cần nhiều instance cùng làm việc trên một tập dữ liệu, hãy dùng backend dùng chung hoặc một kiến trúc có cơ chế đồng bộ rõ ràng. Backend cần được đánh giá về:

- Read-after-write consistency.
- Hành vi khi đọc từ replica hoặc cache có độ trễ.
- Atomic update/conditional write.
- Transaction và isolation nếu nghiệp vụ cần nhiều thao tác nguyên tử.
- Khả năng chịu lỗi và phục hồi khi backend mất kết nối.
- Connection pool, giới hạn client và khả năng mở rộng theo tải.

Một distributed lock có thể điều phối một số thao tác, nhưng không thay thế persistence hoặc transaction. Khóa `synchronized` và `ReentrantLock` trong JVM không phối hợp các instance khác nhau.

## 7. Tiêu chí về truy vấn và cấu trúc dữ liệu

Chọn backend dựa trên kiểu truy cập chính, không chỉ dựa trên tên gọi “key-value”.

| Nhu cầu dữ liệu | Loại kho nên đánh giá | Vì sao |
|---|---|---|
| Tra cứu chính xác theo key, cập nhật trạng thái nhỏ, độ trễ thấp | Key-value store chuyên dụng | Tối ưu truy cập theo key, có thể cung cấp TTL/atomic command tùy sản phẩm |
| Quan hệ giữa nhiều entity, join và ràng buộc dữ liệu | Relational database | Hỗ trợ mô hình quan hệ, constraint và transaction |
| Entity dạng document, cấu trúc thay đổi linh hoạt | Document database | Truy vấn theo field và index trên document |
| Tìm kiếm văn bản, relevance và faceting | Search engine | Cung cấp inverted index và khả năng tìm kiếm chuyên biệt |
| Chuỗi thời gian và tổng hợp theo cửa sổ | Time-series database | Tối ưu ingest và truy vấn theo thời gian |
| File, ảnh hoặc payload lớn | Object storage kết hợp metadata store | Tránh giữ blob lớn trong Map hoặc record nghiệp vụ |

Không nên ép mọi dữ liệu vào một key-value store nếu nghiệp vụ cần join, constraint hoặc truy vấn đa chiều. Ngược lại, không nhất thiết dùng relational database cho một trạng thái nhỏ chỉ cần đọc/ghi theo key. Chọn kho phù hợp với access pattern và bảo đảm dữ liệu cần thiết.

## 8. Ma trận quyết định: tiếp tục Map hay chuyển kho?

Ma trận dưới đây giúp tổ chức cuộc đánh giá:

| Tiêu chí | Tiếp tục Map khi | Chuyển kho khi |
|---|---|---|
| Mục đích | Demo, test, cache tạm, dữ liệu tái tạo được | Dữ liệu nghiệp vụ có giá trị lâu dài |
| Dung lượng | Có giới hạn rõ và nằm trong heap budget | Tăng không kiểm soát hoặc gây áp lực heap/GC |
| Truy vấn | Chủ yếu theo ID, ít dữ liệu, filter đơn giản | Query theo thuộc tính lớn, cần index/sort/page native |
| Độ trễ | Đáp ứng SLO ở tải dự kiến | P95/P99 vượt SLO sau khi tối ưu hợp lý |
| Chia sẻ | Một JVM là đủ | Nhiều instance cần cùng trạng thái |
| Đồng thời | Thao tác đơn giản, phạm vi một tiến trình | Cần atomic update/transaction giữa nhiều writer |
| Phục hồi | Có thể tạo lại dữ liệu | Cần backup, restore, replication và RPO/RTO |
| Vận hành | Không cần quản trị kho riêng | Cần giám sát, retention, audit và quy trình vận hành dữ liệu |

Không cần chuyển toàn bộ ứng dụng cùng lúc. Có thể giữ Map cho cache hoặc dữ liệu tạm và chuyển riêng các entity có yêu cầu bền vững sang backend chuyên dụng.

## 9. Đánh giá định lượng trước khi quyết định

Một quyết định tốt nên dựa trên số liệu đo được và ngưỡng do hệ thống đặt ra. Có thể lập bảng đánh giá như sau:

| Nhóm | Baseline cần đo | Ngưỡng hành động |
|---|---|---|
| Heap | Heap ổn định, peak, headroom | Chạm ngân sách an toàn hoặc tăng liên tục không kiểm soát |
| GC | Pause p95/p99, tần suất GC | Ảnh hưởng SLO hoặc throughput |
| Latency | p50/p95/p99 theo query | Vượt SLO tại tải dự kiến |
| Throughput | Request/second, concurrency | Không đáp ứng tải tăng trưởng |
| Query | Tỷ lệ scan, sort, count, page sâu | Cần index/cursor mà Map không đáp ứng |
| Durability | RPO/RTO, backup/restore test | Yêu cầu vượt quá khả năng của Map |
| Availability | Số instance, failover | Cần trạng thái dùng chung và phục hồi node |
| Chi phí | Hạ tầng, vận hành, phát triển | Chi phí tối ưu Map lớn hơn chi phí backend phù hợp |

Ví dụ một ứng dụng có thể đặt mục tiêu p95 dưới 100 ms cho truy vấn danh sách, giữ heap dưới 70% mức cấp phát trong giờ cao điểm và không chấp nhận mất dữ liệu đã xác nhận. Đây chỉ là ví dụ minh họa cách định nghĩa ngưỡng; giá trị thực tế phải do SLO và yêu cầu nghiệp vụ của hệ thống quyết định.

## 10. Tối ưu Map trước khi chuyển kho

Trước khi thay backend, hãy xác định xem vấn đề có thể được giải quyết bằng cách thay đổi workload hay không:

- Tra cứu theo ID nếu use case đã có ID thay vì gọi `findAll` rồi lọc.
- Giới hạn kích thước trang và không tạo danh sách toàn bộ khi không cần.
- Tránh sort nếu giao diện không cần thứ tự đó; thêm tie-breaker khi phân trang.
- Giảm kích thước entity, tránh giữ object graph hoặc payload lớn không cần thiết.
- Xóa dữ liệu tạm theo vòng đời nghiệp vụ và đặt giới hạn dung lượng.
- Cache kết quả tổng hợp nếu chấp nhận chính sách invalidation và độ trễ cập nhật.
- Tránh lặp lại cùng query trong một request hoặc nhiều tầng service.
- Đo lại sau mỗi thay đổi để xác nhận hiệu quả.

Nếu đã tối ưu nhưng vẫn không đạt yêu cầu, việc chuyển kho có cơ sở rõ hơn. Không nên tối ưu quá mức một Map adapter cho workload mà backend có index hoặc transaction xử lý tự nhiên hơn.

## 11. Chọn loại kho đích theo access pattern

Hãy mô tả các thao tác chính trước khi chọn công nghệ:

| Access pattern | Câu hỏi thiết kế |
|---|---|
| Get/put theo ID | Có cần latency thấp, TTL hoặc atomic increment không? |
| Lọc theo nhiều field | Có cần index, compound index hoặc query expression không? |
| Đọc theo quan hệ | Có cần join, foreign key hoặc transaction nhiều entity không? |
| Đọc danh sách lớn | Có cần cursor, streaming hoặc keyset pagination không? |
| Cập nhật đồng thời | Có cần CAS, version, conditional update hoặc transaction không? |
| Lịch sử thay đổi | Có cần audit log, event history hoặc temporal data không? |
| Payload lớn | Có nên tách object storage khỏi metadata không? |

Ví dụ:

- Trạng thái phiên hoặc cache phân tán có thể phù hợp với key-value store có TTL và replication.
- Hồ sơ khách hàng với nhiều quan hệ và ràng buộc có thể phù hợp với relational database.
- Catalog sản phẩm có thuộc tính linh hoạt và truy vấn theo nhiều field có thể phù hợp với document database.
- Tìm kiếm tên/mô tả có relevance có thể cần search engine riêng.

Các ví dụ này chỉ là định hướng. Cần xem xét tính nhất quán, tải, kỹ năng vận hành, chi phí và hệ sinh thái của từng backend trước khi chọn.

## 12. Giữ abstraction của ứng dụng khi chuyển backend

Nếu service phụ thuộc trực tiếp vào `KeyValueTemplate` hoặc interface repository đặc thù của một module, việc thay store có thể lan ra nhiều lớp. Có thể giảm phụ thuộc bằng một application port do ứng dụng định nghĩa:

```java
public interface CustomerStore {

    Optional<Customer> findById(String id);

    Customer save(Customer customer);

    void deleteById(String id);
}
```

Service chỉ phụ thuộc port:

```java
@Service
public class CustomerService {

    private final CustomerStore customerStore;

    public CustomerService(CustomerStore customerStore) {
        this.customerStore = customerStore;
    }

    public Customer getRequired(String id) {
        return customerStore.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }
}
```

Adapter Map có thể triển khai `CustomerStore` trong test hoặc môi trường demo; adapter mới triển khai cùng port bằng repository/API của backend đích. Nếu access pattern thay đổi, port cũng cần thay đổi có chủ đích thay vì cố mô phỏng mọi tính năng của backend cũ.

Không nên tạo abstraction quá tổng quát chỉ để che mọi khác biệt giữa các store. Một abstraction tốt thể hiện đúng use case của ứng dụng và cho phép backend thực hiện nó một cách tự nhiên.

## 13. Chuẩn bị dữ liệu và mapping cho kho đích

Trước khi chuyển đổi, lập inventory cho từng entity:

| Hạng mục | Nội dung cần ghi nhận |
|---|---|
| Entity type | Tên kiểu và keyspace hiện tại |
| ID | Kiểu ID, cách sinh và quy tắc duy nhất |
| Schema | Field, nested object, enum, date/time và version |
| Volume | Số entry, kích thước trung bình và tối đa |
| Access pattern | Get, put, delete, query, sort, count, pagination |
| Consistency | Read-after-write, atomic update và transaction |
| Lifecycle | TTL, retention, xóa và archive |
| Ownership | Hệ thống nào là source of truth |

Xác định cách chuyển đổi:

- Keyspace cũ ánh xạ thành table, collection, namespace hoặc key prefix nào.
- ID có giữ nguyên hay cần chuyển đổi.
- Field nào cần index hoặc constraint.
- Dữ liệu cũ có cần schema migration không.
- Cách xử lý ID trùng, field thiếu, payload hỏng và dữ liệu không hợp lệ.
- Cách bảo toàn timestamp, timezone, enum và kiểu số.

Đừng giả định tên keyspace tự động trở thành tên table/collection tương đương. Mô hình lưu trữ của backend đích có thể khác và cần mapping rõ ràng.

## 14. Quy trình chuyển đổi có kiểm soát

Một quy trình chuyển đổi thường gồm các bước:

```mermaid
flowchart TD
    A[Đo workload và xác nhận nhu cầu] --> B[Chọn backend và thiết kế mapping]
    B --> C[Chuẩn bị schema/index/backup]
    C --> D[Viết adapter hoặc repository đích]
    D --> E[Contract + integration tests]
    E --> F[Export/backfill dữ liệu hiện tại]
    F --> G[Đối chiếu số lượng và nội dung]
    G --> H[Chạy thử hoặc shadow read]
    H --> I[Cutover có giám sát]
    I --> J[Theo dõi và xác nhận ổn định]
    J --> K[Ngừng đường ghi/đọc cũ khi an toàn]
```

### Bước 1: Xác nhận nguồn dữ liệu

Nếu Map chỉ chứa cache hoặc dữ liệu có thể tái tạo, không cần migration như một nguồn dữ liệu chuẩn. Hãy xây dựng lại cache từ source of truth sau khi backend mới sẵn sàng.

Nếu Map đang giữ dữ liệu có giá trị trong một tiến trình đang chạy, phải xác định cách export và thời điểm chụp dữ liệu. Vì Map không bền qua restart, không được coi nó là nguồn lưu trữ an toàn duy nhất cho dữ liệu quan trọng.

### Bước 2: Chuẩn bị backend đích

Tạo namespace/schema, index, quyền truy cập, connection pool, timeout, backup và monitoring. Kiểm thử khả năng restore trước khi đưa dữ liệu quan trọng vào.

### Bước 3: Chuyển dữ liệu và đối chiếu

Export từng keyspace, chuyển đổi payload, ghi vào backend đích và đối chiếu số lượng, ID, checksum hoặc các thuộc tính nghiệp vụ quan trọng. Xử lý bản ghi lỗi vào một danh sách riêng để có thể sửa và chạy lại.

### Bước 4: Shadow read hoặc chạy thử

Có thể đọc từ backend mới song song để so sánh kết quả với nguồn hiện tại. Chỉ làm điều này khi chi phí và tính nhất quán cho phép; không để shadow read làm ảnh hưởng SLA của luồng chính.

### Bước 5: Cutover

Chuyển đọc/ghi sang backend mới theo một thời điểm được kiểm soát. Theo dõi lỗi, latency, throughput, dữ liệu sai lệch và connection pool. Có kế hoạch quay lại nguồn cũ nếu cutover thất bại.

### Bước 6: Kết thúc migration

Chỉ ngừng adapter cũ sau khi xác nhận dữ liệu đã đầy đủ, luồng mới ổn định và có thể phục hồi. Dọn dữ liệu cũ theo chính sách lưu giữ và bảo mật.

## 15. Cẩn trọng với dual-write

Ghi đồng thời vào Map và backend mới có thể giúp chuyển đổi dần, nhưng hai lần ghi không tự nguyên tử. Một lần ghi có thể thành công trong backend A nhưng thất bại trong backend B, tạo trạng thái lệch.

Nếu cần dual-write, hãy xác định:

1. Hệ thống nào là source of truth trong giai đoạn chuyển tiếp.
2. Thứ tự ghi và hành vi khi một phía lỗi.
3. Cách retry mà không tạo bản ghi trùng hoặc ghi đè dữ liệu mới hơn.
4. Cách ghi nhận các bản ghi chưa đồng bộ và reconcile.
5. Thời điểm dừng ghi vào nguồn cũ.

Transactional outbox chỉ có thể cung cấp bảo đảm phù hợp khi nguồn dữ liệu và outbox cùng nằm trong transaction được backend hỗ trợ. Map adapter trong heap không tự cung cấp transactional outbox bền vững. Với hệ thống quan trọng, có thể dùng migration theo cửa sổ dừng ghi, log thay đổi bền vững hoặc cơ chế đồng bộ do backend hỗ trợ.

## 16. Kế hoạch rollback và tính toàn vẹn dữ liệu

Rollback cần được thiết kế trước cutover. Hãy xác định:

- Có thể chuyển lại đọc sang backend cũ không?
- Trong thời gian chạy backend mới, dữ liệu có tiếp tục thay đổi không?
- Nếu quay lại, làm thế nào đưa các thay đổi mới về nguồn cũ?
- Có snapshot/backup tại thời điểm cutover không?
- Ai xác nhận dữ liệu và thời điểm cho phép rollback?

Nếu Map cũ không còn được cập nhật sau cutover, nó nhanh chóng trở thành bản sao lỗi thời. Không thể chỉ đổi cấu hình để quay lại và kỳ vọng dữ liệu mới vẫn còn. Có thể cần reverse migration hoặc khôi phục từ log thay đổi.

Định nghĩa tiêu chí xác nhận migration:

- Số lượng bản ghi theo keyspace khớp.
- ID và quan hệ quan trọng được bảo toàn.
- Checksum hoặc kiểm tra field quan trọng không có sai lệch.
- Các query nghiệp vụ trả cùng kết quả trong tập dữ liệu đối chiếu.
- Không còn lỗi serialization hoặc bản ghi bị bỏ qua.
- Backup và restore của backend mới đã được thử nghiệm.

## 17. Kiểm thử backend mới

Không chỉ kiểm thử rằng ứng dụng khởi động và repository có thể `save`. Cần kiểm thử hợp đồng nghiệp vụ mà service dựa vào:

| Nhóm test | Nội dung |
|---|---|
| CRUD | Save, find, exists, delete và hành vi ID trùng |
| Mapping | Keyspace, ID, nested field, enum, date/time và converter |
| Query | Equality, range, AND/OR, null semantics và index |
| Sorting/pagination | Thứ tự ổn định, trang đầu/trang sâu, cursor nếu có |
| Concurrency | Conditional update, lost update và transaction |
| Failure | Timeout, mất kết nối, retry, partial failure |
| Durability | Restart, backup, restore và failover |
| Security | Authentication, authorization, tenant isolation và TLS |
| Capacity | Tải tăng, dữ liệu lớn và nhiều client đồng thời |

Giữ một bộ contract test để so sánh hành vi giữa adapter cũ và backend mới ở những phần mà ứng dụng yêu cầu tương đương. Không bắt backend mới giả lập các giới hạn của Map nếu điều đó làm mất khả năng của store đích.

## 18. Chi phí và năng lực vận hành

Kho chuyên dụng thường giải quyết được giới hạn của Map, nhưng đưa thêm thành phần cần vận hành. Hãy tính tổng chi phí:

- Hạ tầng và dung lượng lưu trữ.
- Backup, replication, network và egress.
- Connection pool, monitoring và alerting.
- Bảo mật, credential rotation và quản lý quyền.
- Nâng cấp phiên bản, migration schema và xử lý sự cố.
- Năng lực đội ngũ và mức độ quen thuộc với backend.
- Chi phí phát triển adapter, test và vận hành migration.

Nếu dữ liệu nhỏ, có thể tạo lại và không cần chia sẻ, chi phí vận hành một backend chuyên dụng có thể lớn hơn lợi ích. Nếu dữ liệu là nguồn sự thật của nghiệp vụ, chi phí backup, phục hồi và consistency thường là yêu cầu nền tảng chứ không chỉ là tối ưu hiệu năng.

## 19. Ví dụ quyết định cho một ứng dụng quản lý khách hàng

Giả sử một ứng dụng bắt đầu với `CustomerRepository` dùng Map adapter:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

Ban đầu, ứng dụng chỉ có một instance, vài nghìn khách hàng, dữ liệu được tạo lại khi khởi động và truy vấn chủ yếu theo ID. Map adapter có thể đáp ứng tốt mục đích demo hoặc môi trường phát triển.

Sau đó, yêu cầu thay đổi:

- Khách hàng là dữ liệu nghiệp vụ cần tồn tại qua restart.
- Nhiều replica cần cùng đọc/ghi.
- Màn hình quản trị lọc theo status, region và thời gian tạo.
- Báo cáo cần sort và phân trang ổn định.
- Hệ thống có SLA latency và yêu cầu backup/restore.

Những yêu cầu mới làm Map không còn phù hợp làm nguồn dữ liệu chính. Đội ngũ cần chọn backend dựa trên query và consistency: nếu cần quan hệ và constraint có thể chọn relational store; nếu mô hình document và filter theo field phù hợp hơn có thể chọn document store; nếu chủ yếu truy cập theo key và cần trạng thái phân tán có thể đánh giá key-value service chuyên dụng.

Service có thể tiếp tục phụ thuộc `CustomerStore` do ứng dụng định nghĩa, còn adapter mới chịu trách nhiệm dùng repository hoặc API của backend đích. Điều này giảm thay đổi ở tầng nghiệp vụ nhưng không loại bỏ công việc mapping, migration, test và vận hành.

## 20. Checklist quyết định chuyển kho

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Map còn đáp ứng mục đích không? | Dữ liệu có tái tạo được và phạm vi một JVM có chấp nhận được không? |
| Heap có đủ headroom? | Heap peak, allocation rate, GC pause và tăng trưởng dữ liệu |
| Query có đáp ứng SLO? | p95/p99 theo từng loại query và concurrency |
| Có cần index hoặc pagination native? | Workload truy vấn và chi phí scan/sort thực tế |
| Có cần persistence? | RPO/RTO, backup/restore và retention |
| Có cần nhiều instance? | Yêu cầu shared state và consistency |
| Cần atomicity ở phạm vi nào? | Một key, một entity, nhiều entity hay nhiều service |
| Loại store nào khớp access pattern? | Key-value, relational, document, search, time-series hoặc object storage |
| Migration có thể kiểm soát? | Inventory, backfill, reconciliation, cutover và rollback |
| Đội ngũ vận hành được backend? | Monitoring, backup, security, upgrade và incident runbook |
| Tổng chi phí có hợp lý? | Chi phí hạ tầng và vận hành so với lợi ích đạt được |

## 21. Quy trình ra quyết định ngắn gọn

1. Xác định Map đang giữ dữ liệu tạm hay dữ liệu nghiệp vụ có giá trị lâu dài.
2. Đo heap, GC, latency, throughput và chi phí query theo workload thật.
3. So sánh kết quả với SLO, RPO/RTO và kế hoạch tăng trưởng.
4. Tối ưu access pattern nếu có thể: lookup theo ID, giới hạn page size, giảm materialization và dọn dữ liệu tạm.
5. Nếu vẫn vượt giới hạn, chọn loại store theo mô hình dữ liệu và truy vấn chính.
6. Tách application port nếu cần giữ service độc lập với Spring Data module.
7. Thiết kế mapping, index, consistency, backup và migration trước khi cutover.
8. Chạy contract/integration test, đối chiếu dữ liệu và theo dõi backend mới.
9. Chỉ ngừng Map khi đã xác nhận nguồn dữ liệu mới đầy đủ và có phương án rollback.

Chuyển khỏi Map adapter khi yêu cầu về dung lượng, hiệu năng truy vấn, độ bền, chia sẻ nhiều instance hoặc tính nguyên tử vượt quá những gì một Map trong JVM có thể đáp ứng. Quyết định nên dựa trên SLO và số liệu đo thay vì một ngưỡng số bản ghi chung. Chọn kho đích theo access pattern, chuẩn bị migration và rollback, rồi xác minh dữ liệu cùng hành vi trước khi cutover. Map vẫn hữu ích cho dữ liệu tạm, test và cache có thể tái tạo; kho chuyên dụng phù hợp khi ứng dụng cần một nền tảng dữ liệu có khả năng vận hành lâu dài.
