# Khi nào cần triển khai KeyValueAdapter riêng

Trong module **SPRING_DATA_KEY_VALUE**, ứng dụng thao tác với dữ liệu dạng khóa–giá trị thông qua entity, keyspace, `KeyValueTemplate` và repository. `KeyValueAdapter` là điểm nối ở tầng lưu trữ: nó chuyển các thao tác mà Spring Data yêu cầu thành thao tác trên backend thực tế. Spring Data Map đã cung cấp `MapKeyValueAdapter` cho dữ liệu lưu trong bộ nhớ. Vì vậy, chỉ nên triển khai adapter riêng khi backend hoặc yêu cầu lưu trữ của ứng dụng có đặc điểm mà adapter hiện có không đáp ứng.

Một adapter riêng phù hợp khi cần kết nối một kho key-value nội bộ, dịch vụ lưu trữ từ xa, hệ thống legacy hoặc một backend có giao thức đặc thù. Adapter phải thực hiện đúng hợp đồng đọc/ghi của Spring Data KeyValue, đồng thời xác định rõ cách xử lý keyspace, ID, chuyển đổi dữ liệu, lỗi, đồng thời và vòng đời. Việc triển khai adapter không tự tạo ra transaction, độ bền, chỉ mục hay khả năng truy vấn mà backend không cung cấp.

## 1. KeyValueAdapter nằm ở đâu trong kiến trúc?

Luồng truy cập dữ liệu thường đi qua các lớp sau:

```mermaid
flowchart TD
    A[Service] --> B[Repository hoặc KeyValueTemplate]
    B --> C[KeyValueOperations]
    C --> D[KeyValueAdapter]
    D --> E[Backend cụ thể]
    E --> F[(Map / dịch vụ key-value / kho legacy)]
```

- **Repository** cung cấp API theo entity và ID, ví dụ `CustomerRepository`.
- **KeyValueTemplate** cung cấp API thao tác trực tiếp với kho key-value.
- **KeyValueOperations** là abstraction mà template và các thành phần Spring Data sử dụng.
- **KeyValueAdapter** là SPI ở ranh giới backend, nhận các thao tác keyspace/ID và chuyển chúng thành thao tác lưu trữ.
- **Backend** là nơi thực sự giữ dữ liệu, chẳng hạn Map trong heap, một dịch vụ từ xa hoặc hệ thống lưu trữ nội bộ.

Nhờ ranh giới này, service và repository không cần gọi trực tiếp SDK của backend. Nếu thay adapter nhưng giữ nguyên mapping và hợp đồng dữ liệu, phần lớn mã nghiệp vụ có thể tiếp tục sử dụng repository như trước.

## 2. Khi nào nên triển khai adapter riêng?

Adapter riêng đáng cân nhắc khi có một yêu cầu lưu trữ cụ thể và không thể đáp ứng hợp lý bằng adapter có sẵn:

| Tình huống | Vì sao cần adapter riêng? | Điều cần xác minh |
|---|---|---|
| Tổ chức có key-value service nội bộ | Backend chỉ cung cấp SDK hoặc giao thức riêng | Khả năng đọc/ghi theo keyspace và ID, timeout, xác thực |
| Phải tích hợp hệ thống legacy | Dữ liệu đã nằm trong kho cũ và không thể thay ngay | Quy tắc khóa, định dạng dữ liệu, lỗi và giới hạn API cũ |
| Dùng một remote key-value store chưa có adapter tương thích | Cần chuyển SPI của Spring Data thành lệnh của backend | Serialization, connection management, consistency và retry |
| Có quy tắc namespace hoặc mã hóa khóa đặc thù | Cách tạo khóa vật lý phải tuân theo quy ước hệ thống | Không để hai keyspace hoặc ID khác nhau ánh xạ trùng khóa |
| Cần tích hợp một thiết bị hoặc dịch vụ chuyên dụng | API lưu trữ không phải Map thông thường | Độ trễ, giới hạn kích thước, tính sẵn sàng và lỗi phần cứng |
| Muốn chuẩn hóa truy cập nhiều môi trường | Cùng hợp đồng ứng dụng nhưng backend dev/test/prod khác nhau | Hành vi giữa các adapter phải tương thích với kỳ vọng của ứng dụng |

Ví dụ, doanh nghiệp có dịch vụ lưu trạng thái tác vụ qua HTTP với API `read(namespace, key)` và `write(namespace, key, payload)`. Nếu muốn các repository Spring Data KeyValue sử dụng dịch vụ đó, một adapter có thể chuyển lời gọi `KeyValueAdapter` thành request đến dịch vụ nội bộ.

Adapter cũng có thể hữu ích khi cần đóng gói một backend cũ để dần chuyển ứng dụng sang repository abstraction. Tuy nhiên, adapter không làm backend cũ tự có transaction, query engine hay khả năng mở rộng mới.

## 3. Khi nào không cần adapter riêng?

Không phải mọi tùy biến đều thuộc tầng adapter. Hãy chọn extension point hẹp nhất đáp ứng yêu cầu:

| Nhu cầu thực tế | Hướng phù hợp hơn |
|---|---|
| Đổi tên thuộc tính hoặc keyspace của entity | Mapping metadata và `@KeySpace` |
| Chuyển đổi enum, UUID hoặc kiểu miền nghiệp vụ | Spring Data converters / conversion service |
| Thêm một thao tác nghiệp vụ cho repository | Repository fragment hoặc custom repository implementation |
| Tạo truy vấn theo thuộc tính | Derived query, `KeyValueQuery` hoặc query extension phù hợp |
| Kiểm tra dữ liệu trước khi lưu | Bean Validation, domain logic hoặc entity callback phù hợp |
| Ghi log/metric quanh thao tác | Decorator, instrumentation hoặc event phù hợp |
| Chỉ cần lưu dữ liệu tạm trong một tiến trình | `MapKeyValueAdapter` có sẵn |

Nếu chỉ cần thêm một method `findActiveCustomers`, không cần viết adapter mới. Repository method hoặc query phù hợp sẽ giữ phần truy vấn ở đúng tầng. Nếu chỉ muốn đổi cách biểu diễn một field, converter thường ít xâm lấn hơn việc tự xây lại toàn bộ lưu trữ.

## 4. Hiểu hợp đồng của KeyValueAdapter

`KeyValueAdapter` là SPI để thao tác dữ liệu theo ba khái niệm chính: **keyspace**, **ID** và **item**. Trong các phiên bản Spring Data KeyValue thông dụng, hợp đồng gồm các thao tác tương tự sau:

| Thao tác | Tham số/phạm vi | Kết quả mong đợi |
|---|---|---|
| `put(id, item, keyspace)` | Lưu item tại ID trong keyspace | Giá trị trước đó nếu hợp đồng phiên bản trả về giá trị cũ |
| `get(id, keyspace)` | Đọc item theo ID trong keyspace | Item tương ứng hoặc kết quả không tồn tại theo hợp đồng |
| `delete(id, keyspace)` | Xóa item theo ID trong keyspace | Item bị xóa nếu API trả về giá trị đó |
| `contains(id, keyspace)` | Kiểm tra ID có tồn tại | `boolean` |
| `getAllOf(keyspace)` | Đọc các item trong một keyspace | `Iterable` các item |
| `getAllOf(keyspace, sort)` | Đọc item trong keyspace với thứ tự yêu cầu | `Iterable` đã được sắp xếp nếu adapter hỗ trợ |
| `count(keyspace)` | Đếm item trong keyspace | Số lượng item |
| `clear()` | Xóa dữ liệu theo phạm vi mà hợp đồng adapter quy định | Không còn dữ liệu trong phạm vi clear |

Đây là bản tóm tắt vai trò của SPI; chữ ký và chi tiết null/return contract cần được đối chiếu với interface của đúng phiên bản Spring Data KeyValue trong dự án trước khi triển khai. Không suy ra rằng adapter có thêm API native như TTL, transaction hoặc atomic update nếu các khả năng đó không xuất hiện trong hợp đồng hoặc extension riêng.

### Keyspace và ID phải tạo thành địa chỉ ổn định

Adapter phải phân biệt dữ liệu theo cặp keyspace và ID. Ví dụ:

```text
keyspace = "customers", id = "1001" -> Customer
keyspace = "products",  id = "1001" -> Product
```

Hai bản ghi trên không được va chạm chỉ vì ID giống nhau. Nếu backend chỉ có một không gian khóa phẳng, adapter cần mã hóa cả keyspace và ID thành khóa vật lý, ví dụ `customers:1001` và `products:1001`. Quy tắc ghép phải tránh va chạm khi thành phần chứa ký tự phân cách; có thể dùng encoding có thể đảo ngược hoặc cấu trúc khóa riêng của backend.

### Phải giữ đúng ngữ nghĩa của từng thao tác

`put` cần có ngữ nghĩa ghi/ghi đè rõ ràng; `get` phải đọc đúng entry; `delete` phải xóa đúng phạm vi; `contains` phải phân biệt entry tồn tại với entry không tồn tại; `count` và `getAllOf` phải áp dụng đúng keyspace. Nếu backend có ngữ nghĩa khác, adapter phải chuyển đổi minh bạch hoặc tài liệu hóa giới hạn.

Không nên trả về dữ liệu của keyspace khác, đếm toàn bộ backend thay vì keyspace được yêu cầu, hoặc coi lỗi kết nối như trường hợp “không tìm thấy”. Những hành vi này khiến repository trả kết quả sai nhưng khó chẩn đoán.

## 5. Adapter phải xử lý chuyển đổi dữ liệu như thế nào?

Map adapter có thể giữ object trực tiếp trong bộ nhớ. Backend từ xa thường cần chuyển object thành byte, JSON, binary hoặc một định dạng khác. Adapter phải đảm bảo dữ liệu được đọc lại thành dạng mà Spring Data mapping layer có thể xử lý.

Một luồng ghi/đọc thường có dạng:

```mermaid
flowchart LR
    A[Entity từ Template] --> B[Adapter]
    B --> C[Codec / Serializer]
    C --> D[Payload của backend]
    D --> E[Backend]
    E --> F[Payload đọc lại]
    F --> G[Codec / Deserializer]
    G --> H[Object trả về cho Template]
```

Khi thiết kế serialization, cần quyết định:

1. Định dạng payload là gì: JSON, binary hay định dạng riêng.
2. Type information được lưu như thế nào để đọc lại đúng entity.
3. Field mới hoặc bị đổi tên được xử lý ra sao khi dữ liệu cũ còn tồn tại.
4. Enum, ngày giờ, UUID, số thập phân và kiểu lồng nhau được biểu diễn thế nào.
5. Dữ liệu không hợp lệ hoặc phiên bản schema không tương thích sẽ phát sinh lỗi gì.

Không nên đưa Java native serialization vào hệ thống phân tán một cách mặc định. Nó ràng buộc dữ liệu với class/version Java và có thể tạo rủi ro tương thích hoặc an toàn khi deserialize dữ liệu không tin cậy. Chọn codec có schema/version rõ ràng và kiểm soát type được phép deserialize.

## 6. Thiết kế adapter cho backend từ xa

Một adapter cho remote store thường cần quản lý client hoặc connection pool, codec và chính sách timeout. Cấu hình có thể được inject qua constructor:

```java
public final class RemoteKeyValueAdapter implements KeyValueAdapter {

    private final RemoteKeyValueClient client;
    private final KeyValueCodec codec;

    public RemoteKeyValueAdapter(
            RemoteKeyValueClient client,
            KeyValueCodec codec) {
        this.client = client;
        this.codec = codec;
    }

    // Implement các thao tác KeyValueAdapter theo hợp đồng
    // của phiên bản Spring Data KeyValue đang sử dụng.
}
```

`RemoteKeyValueClient` và `KeyValueCodec` trong ví dụ là abstraction do ứng dụng định nghĩa, không phải class có sẵn của Spring Data. Tách client khỏi adapter giúp test adapter bằng fake client và thay SDK backend mà không đổi logic chuyển đổi keyspace/ID.

Đăng ký adapter và template trong Spring:

```java
@Configuration
public class RemoteKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter(
            RemoteKeyValueClient client,
            KeyValueCodec codec) {
        return new RemoteKeyValueAdapter(client, codec);
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
```

Sau đó, cấu hình repository scanning bằng registrar tương ứng với store extension đang sử dụng. `@EnableMapRepositories` dành cho Spring Data Map; không nên mặc định annotation đó là registrar phù hợp cho mọi adapter tùy chỉnh. Nếu dự án dùng hạ tầng KeyValue tổng quát, hãy kiểm tra cơ chế repository configuration mà phiên bản/module đang cung cấp.

## 7. Lỗi và exception translation

Adapter là ranh giới giữa Spring Data và backend, vì vậy cần phân biệt rõ:

- Không tìm thấy key: một kết quả bình thường theo hợp đồng đọc.
- Dữ liệu không thể deserialize: lỗi dữ liệu hoặc schema.
- Timeout/mất kết nối: lỗi hạ tầng, không phải key không tồn tại.
- Bị từ chối quyền truy cập: lỗi xác thực/phân quyền.
- Backend quá tải hoặc giới hạn tốc độ: lỗi tài nguyên/tạm thời.

Không chuyển mọi lỗi thành `null` hoặc `false`. Ví dụ, nếu backend timeout khi `get`, trả `null` sẽ khiến service hiểu nhầm rằng entity không tồn tại và có thể tạo mới hoặc xóa nhầm dữ liệu.

Adapter nên giữ nguyên cause khi chuyển exception sang loại phù hợp với hệ sinh thái Spring Data, ví dụ hệ exception truy cập dữ liệu khi extension và hợp đồng của backend hỗ trợ. Chỉ retry các lỗi tạm thời đã xác định; tránh retry vô hạn hoặc retry thao tác ghi không idempotent mà không có request ID/idempotency strategy.

## 8. Đồng thời và tính nguyên tử

SPI cơ bản của `KeyValueAdapter` mô tả các thao tác lưu, đọc, xóa, đếm và liệt kê. Không nên suy ra rằng một chuỗi `get` rồi `put` được thực hiện nguyên tử. Nếu nghiệp vụ cần conditional update, compare-and-set hoặc transaction, hãy kiểm tra backend có cung cấp primitive đó hay không.

Ví dụ, quy trình “đọc số lượng → kiểm tra đủ → trừ số lượng → ghi lại” có thể mất cập nhật khi hai request chạy đồng thời. Việc backend có thread-safe không tự bảo vệ toàn bộ chuỗi thao tác.

Nếu cần atomic update:

1. Ưu tiên primitive nguyên tử của backend như CAS, conditional write hoặc script.
2. Nếu mọi writer nằm trong một JVM và dữ liệu chỉ dùng trong tiến trình, có thể dùng khóa đồng bộ ở service.
3. Nếu nhiều instance cùng ghi, khóa JVM không đủ; cần cơ chế phối hợp ở backend hoặc dịch vụ phân tán.
4. Nếu cần cập nhật nhiều key trong một đơn vị rollback, cần backend và transaction manager hỗ trợ transaction phù hợp.

Nếu `KeyValueAdapter` SPI không thể biểu diễn một tính năng native, đừng nhồi tính năng đó vào `put` hoặc `get` bằng side effect khó hiểu. Hãy cung cấp extension riêng, repository fragment hoặc API store-specific cho nghiệp vụ cần primitive đó.

## 9. Durability, backup và vòng đời

Triển khai adapter không tự làm dữ liệu bền vững. Độ bền phụ thuộc backend và cấu hình thực tế:

| Backend | Điều cần đánh giá |
|---|---|
| Map trong heap | Mất dữ liệu khi tiến trình kết thúc; giới hạn bởi heap |
| Remote in-memory store | Persistence, replication, snapshot và chính sách failover của sản phẩm |
| Database hoặc durable key-value engine | Commit, journal/log, backup, restore và consistency |
| Legacy service | SLA, backup, khả năng phục hồi và giới hạn API của hệ thống nguồn |

Adapter cần quản lý vòng đời client đúng cách: connection pool được tạo và đóng theo lifecycle bean, timeout có giới hạn, tài nguyên không bị rò rỉ. Nếu backend có TTL, adapter chỉ nên áp dụng TTL khi hợp đồng và yêu cầu ứng dụng xác định rõ; không tự xóa dữ liệu chỉ vì một request đọc thất bại.

## 10. Sort, query và khả năng của backend

`KeyValueAdapter` có các thao tác cơ bản để đọc một keyspace và có thể nhận yêu cầu sort. Tuy nhiên, điều đó không đảm bảo backend có secondary index hoặc query engine đầy đủ. Việc tìm theo thuộc tính, kết hợp nhiều điều kiện, sắp xếp và phân trang có thể cần duyệt toàn bộ keyspace nếu backend không hỗ trợ truy vấn tương ứng.

Trước khi triển khai adapter, hãy xác định:

- `getAllOf(keyspace)` có thể trả toàn bộ dữ liệu hay phải giới hạn batch.
- `getAllOf(keyspace, sort)` được backend thực hiện hay phải sort trong ứng dụng.
- `count(keyspace)` có chi phí thấp hay phải đếm toàn bộ entry.
- Query theo field được thực thi ở backend, qua query engine hay bằng cách lọc trong bộ nhớ.
- Có cần pagination, cursor hoặc streaming không; nếu cần, SPI cơ bản có đủ biểu diễn không.

Nếu backend có API native cho query, adapter cơ bản có thể chưa đủ để khai thác hết khả năng đó. Hãy cân nhắc query engine hoặc repository extension chuyên biệt thay vì làm adapter trở nên khó hiểu và mang quá nhiều trách nhiệm.

## 11. Những yêu cầu phi chức năng cần thiết kế

Một adapter dùng trong production cần đánh giá nhiều yếu tố ngoài việc đọc/ghi thành công:

| Chủ đề | Câu hỏi thiết kế |
|---|---|
| Connection | Client có thread-safe không? Pool có giới hạn không? |
| Timeout | Connect/read/write timeout được cấu hình ở đâu? |
| Retry | Lỗi nào retry được? Ghi có idempotent không? |
| Consistency | Read-after-write có được bảo đảm không? Có replica lag không? |
| Security | Credential, TLS, tenant và quyền truy cập được quản lý thế nào? |
| Observability | Có metric latency, error rate, timeout và pool usage không? |
| Serialization | Schema version, dữ liệu cũ và lỗi deserialize được xử lý ra sao? |
| Capacity | Có giới hạn kích thước value, số keyspace và dung lượng không? |
| Shutdown | Client/pool được đóng đúng lifecycle của Spring bean không? |

Đừng log payload đầy đủ nếu có dữ liệu nhạy cảm. Log nên chứa operation, keyspace đã được phép ghi log, mã lỗi và correlation ID; cần tránh ghi credential hoặc dữ liệu cá nhân không cần thiết.

## 12. Kiểm thử adapter theo hợp đồng

Adapter nên có bộ test kiểm tra hành vi hợp đồng độc lập với service. Có thể dùng fake client hoặc backend test để xác minh:

1. `put` rồi `get` trả lại đúng object sau round-trip serialization.
2. Cùng ID ở hai keyspace không va chạm.
3. `contains` phản ánh đúng trạng thái tồn tại.
4. `delete` chỉ xóa entry trong keyspace được yêu cầu.
5. `count` và `getAllOf` không trộn dữ liệu giữa keyspace.
6. Sort có thứ tự đúng theo hợp đồng; nếu backend không hỗ trợ thì hành vi phải rõ ràng.
7. Timeout, connection failure và deserialize failure không bị hiểu nhầm là key không tồn tại.
8. Client được đóng đúng khi Spring context dừng.
9. Các thao tác đồng thời không vi phạm bảo đảm mà adapter tuyên bố hỗ trợ.

Ví dụ kiểm thử khái niệm:

```java
@Test
void keepsSameIdSeparateAcrossKeyspaces() {
    adapter.put("1001", customerPayload, "customers");
    adapter.put("1001", productPayload, "products");

    assertEquals(customerPayload, adapter.get("1001", "customers"));
    assertEquals(productPayload, adapter.get("1001", "products"));
}
```

Ví dụ này minh họa invariant quan trọng của keyspace. Tên biến và cách tạo payload cần điều chỉnh theo adapter, codec và chữ ký thật của interface trong phiên bản dự án.

Ngoài unit test, nên có integration test với backend thật hoặc container tương ứng để kiểm tra serialization, consistency, timeout, retry và semantics mà fake client không thể tái hiện đầy đủ.

## 13. Quy trình quyết định triển khai adapter riêng

Trước khi bắt đầu viết adapter, hãy đi qua các bước sau:

1. Xác định backend và yêu cầu cụ thể mà adapter có sẵn chưa đáp ứng.
2. Kiểm tra có extension point hẹp hơn như converter, repository fragment, query extension hoặc wrapper hay không.
3. Đối chiếu `KeyValueAdapter` của đúng phiên bản để biết đầy đủ method và return contract.
4. Thiết kế ánh xạ keyspace + ID sang khóa vật lý, bảo đảm không va chạm.
5. Chọn codec và quy tắc schema/version cho payload.
6. Xác định semantics cho missing key, overwrite, delete, count, enumeration và sort.
7. Xác định exception translation, timeout, retry và idempotency.
8. Làm rõ concurrency, atomicity, transaction và durability backend thực sự hỗ trợ.
9. Đăng ký adapter và `KeyValueTemplate` trong Spring, sau đó bật repository scanning bằng cơ chế đúng với store extension.
10. Chạy contract test và integration test trên backend mục tiêu.

## 14. Checklist trước khi đưa adapter vào sử dụng

| Câu hỏi | Kết quả cần có |
|---|---|
| Có lý do rõ ràng để tự triển khai không? | Backend hoặc yêu cầu cụ thể chưa được adapter hiện có đáp ứng |
| Đã chọn đúng extension point chưa? | Không dùng adapter để giải quyết riêng vấn đề mapping/query/business |
| Keyspace và ID có được tách biệt? | Khóa vật lý không va chạm giữa namespace |
| Round-trip dữ liệu có chính xác? | Codec đọc lại đúng entity và schema được quản lý |
| Missing key khác lỗi backend? | Không chuyển timeout thành kết quả rỗng |
| Concurrency được mô tả rõ? | Biết thao tác nào atomic và phạm vi nào được bảo vệ |
| Durability có đúng yêu cầu? | Backup, restore và restart được đánh giá theo backend |
| Query/sort có giới hạn gì? | Đã biết chi phí và khả năng thực tế |
| Resource lifecycle có an toàn? | Client/pool được tạo, quản lý và đóng đúng cách |
| Đã có contract/integration test? | Kiểm tra keyspace, ID, CRUD, lỗi, sort và concurrency |

Chỉ nên triển khai `KeyValueAdapter` riêng khi thực sự cần nối Spring Data KeyValue với một backend hoặc chính sách lưu trữ đặc thù. Adapter phải giữ đúng hợp đồng keyspace–ID, chuyển đổi dữ liệu an toàn, phân biệt lỗi backend với dữ liệu không tồn tại và công bố rõ giới hạn về truy vấn, đồng thời cùng độ bền. Nếu yêu cầu chỉ nằm ở mapping, validation, query nghiệp vụ hoặc một vài method repository, hãy dùng extension point tương ứng để giữ adapter nhỏ và dễ bảo trì.
