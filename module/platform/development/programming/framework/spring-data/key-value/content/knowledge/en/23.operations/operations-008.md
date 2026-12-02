# Đánh giá yêu cầu bền vững, chia sẻ dữ liệu và mở rộng nhiều tiến trình

Trước khi chọn `KeyValueAdapter` cho một ứng dụng, cần trả lời ba câu hỏi vận hành độc lập: dữ liệu có phải tồn tại sau khi tiến trình dừng hay không, nhiều instance có cần nhìn thấy cùng một trạng thái hay không, và tải có cần được phân phối qua nhiều tiến trình hay không. Một kho lưu trong bộ nhớ có thể rất nhanh và phù hợp cho dữ liệu tạm thời, nhưng không tự cung cấp độ bền hoặc chia sẻ trạng thái giữa các instance.

Trong `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate`, `KeyValueOperations` và Repository tạo abstraction thống nhất cho thao tác keyspace/key/value. Abstraction này giúp ứng dụng thay đổi backend ở tầng lưu trữ, nhưng không tự biến một adapter trong bộ nhớ thành kho bền vững, không đồng bộ Map giữa các JVM và không bảo đảm khả năng scale-out. Các bảo đảm đó đến từ adapter, backend và cách triển khai vận hành.

## 1. Tách ba yêu cầu: durability, shared state và scale-out

Ba yêu cầu thường xuất hiện cùng nhau nhưng không đồng nghĩa:

| Yêu cầu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Durability (độ bền) | Dữ liệu còn sau khi process, máy hoặc backend khởi động lại không? | Hồ sơ khách hàng phải còn sau khi deploy phiên bản mới |
| Shared state (trạng thái dùng chung) | Nhiều instance có đọc và cập nhật cùng một bộ dữ liệu không? | Hai node sau load balancer cùng xử lý một session |
| Scale-out (mở rộng ngang) | Có thể thêm tiến trình để tăng năng lực xử lý mà vẫn giữ đúng hành vi dữ liệu không? | Tăng số application instance từ 2 lên 8 |

Một ứng dụng có thể có dữ liệu tạm thời, chỉ dùng trong một tiến trình và không cần phục hồi; khi đó Map adapter là lựa chọn hợp lý. Một ứng dụng khác cần dữ liệu bền vững nhưng chỉ chạy một instance; khi đó cần backend lưu trữ bền vững nhưng chưa chắc cần chia sẻ đa instance. Nếu cần cả durability và scale-out, backend phải được nhiều tiến trình truy cập và có chính sách phục hồi phù hợp.

## 2. Giới hạn vận hành của `MapKeyValueAdapter`

`MapKeyValueAdapter` lưu dữ liệu trong cấu trúc Map thuộc bộ nhớ của tiến trình. Nó hữu ích cho học tập, thử nghiệm, dữ liệu tạm thời hoặc một số tác vụ nội bộ có thể tái tạo. Những đặc điểm cần tính đến:

- Dữ liệu mất khi tiến trình kết thúc nếu ứng dụng không có cơ chế lưu bền riêng.
- Mỗi JVM có bộ nhớ và Map riêng; hai instance không tự nhìn thấy dữ liệu của nhau.
- Restart hoặc redeploy có thể tạo trạng thái rỗng.
- Scale-out bằng cách thêm instance có thể khiến cùng một key tồn tại với value khác nhau ở từng node.
- Cơ chế đồng thời chỉ nằm trong phạm vi implementation và JVM đó; nó không phải distributed coordination.
- Dung lượng bị giới hạn bởi heap và tài nguyên của máy chạy ứng dụng.

Ví dụ cấu hình Map adapter cho môi trường local:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
@Profile("local")
public class LocalKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Profile `local` giới hạn cấu hình này vào môi trường phát triển. Việc thêm `@Profile` không tự tạo backend bền vững cho môi trường khác; production cần một cấu hình adapter/backend riêng và phải kiểm thử chính cấu hình đó.

## 3. Những câu hỏi cần chốt trước khi chọn backend

Không nên chọn backend chỉ dựa trên benchmark tốc độ ghi đơn lẻ. Hãy thu thập yêu cầu theo các nhóm sau:

| Nhóm | Câu hỏi cần trả lời | Chỉ số hoặc quyết định liên quan |
|---|---|---|
| Giá trị dữ liệu | Mất dữ liệu có gây mất tiền, mất trạng thái nghiệp vụ hay chỉ cần tạo lại? | Mức quan trọng, thời hạn lưu, dữ liệu có thể tái tạo |
| RPO | Có thể chấp nhận mất dữ liệu của bao lâu trước sự cố? | Recovery Point Objective |
| RTO | Ứng dụng cần hoạt động trở lại trong bao lâu? | Recovery Time Objective |
| Phạm vi chia sẻ | Một process, nhiều process trên một máy hay nhiều máy? | Số instance, vùng mạng, multi-region |
| Nhất quán | Đọc ngay sau ghi phải thấy giá trị mới không? | Read-after-write, eventual consistency, versioning |
| Tải | Bao nhiêu read/write mỗi giây, kích thước value và peak traffic? | Throughput, p95/p99 latency, memory/storage growth |
| Truy vấn | Chỉ đọc theo ID hay lọc/sort theo thuộc tính? | Index, query support, chi phí scan |
| Phục hồi | Có backup, restore và diễn tập khôi phục không? | Backup frequency, restore time, data validation |
| Vận hành | Ai theo dõi backend, dung lượng, lỗi và nâng cấp? | Monitoring, alerting, ownership, runbook |

RPO bằng 0 là yêu cầu rất cao và cần được chứng minh bằng semantics ghi/commit, replication và failure test. Không nên tuyên bố một hệ thống “không mất dữ liệu” chỉ vì backend có replication hoặc bật persistence.

## 4. Các kiểu triển khai thường gặp

```mermaid
flowchart TD
    subgraph A[Single process - ephemeral]
        A1[Application] --> A2[MapKeyValueAdapter]
        A2 --> A3[(Heap của JVM)]
    end
    subgraph B[Multiple processes - local state]
        B1[Load balancer] --> B2[Instance 1]
        B1 --> B3[Instance 2]
        B2 --> B4[(Map 1)]
        B3 --> B5[(Map 2)]
    end
    subgraph C[Multiple processes - shared backend]
        C1[Load balancer] --> C2[Instance 1]
        C1 --> C3[Instance 2]
        C2 --> C4[KeyValue adapter]
        C3 --> C5[KeyValue adapter]
        C4 --> C6[(Shared backend)]
        C5 --> C6
    end
```

| Mô hình | Dữ liệu giữa instance | Sau restart | Khi phù hợp |
|---|---|---|---|
| Một JVM + Map | Một instance truy cập | Mất nếu không có lưu bền riêng | Demo, test, cache tạm, dữ liệu có thể tạo lại |
| Nhiều JVM + mỗi JVM một Map | Không chia sẻ; mỗi node có trạng thái riêng | Mỗi Map được tạo lại riêng | Chỉ khi dữ liệu thực sự local và không cần đồng nhất |
| Nhiều JVM + shared backend | Các instance truy cập cùng kho dữ liệu | Phụ thuộc persistence và HA của backend | Ứng dụng nhiều instance cần trạng thái chung |
| Cache local + nguồn dữ liệu bền vững | Cache riêng từng node; nguồn chính dùng chung | Cache có thể mất và được nạp lại | Đọc nhiều, chấp nhận chiến lược invalidation/TTL rõ ràng |

Mô hình C chỉ chia sẻ dữ liệu nếu các instance thực sự kết nối tới cùng backend/namespace và dùng cùng quy tắc key, serializer, schema. Cùng dùng tên Repository hoặc cùng dùng Spring Data abstraction không đủ để tạo shared state.

## 5. Sticky session không biến Map thành kho dùng chung

Sticky session có thể giữ một client trên cùng instance trong một khoảng thời gian, nhưng không giải quyết được các vấn đề nền tảng:

- Instance có thể bị restart, thay thế hoặc mất kết nối.
- Request nền, scheduler hoặc message consumer có thể chạy ở node khác.
- Client có thể chuyển node sau deploy hoặc failover.
- Hai node vẫn không có cùng Map.
- Không có cơ chế backup/restore chỉ nhờ sticky routing.

Sticky session là chính sách định tuyến request. Nó không phải cơ chế sao chép dữ liệu, transaction hay durability. Nếu trạng thái cần tồn tại xuyên qua lần chuyển node, hãy lưu ở backend dùng chung hoặc thiết kế lại dữ liệu để mỗi instance có thể tái tạo an toàn.

## 6. Chọn mức độ bền vững theo RPO/RTO

Durability có nhiều mức, từ dữ liệu tạm thời trong heap đến backend có log, snapshot và replication. Các cơ chế cụ thể khác nhau giữa công nghệ, nhưng câu hỏi vận hành tương tự:

| Mức | Cơ chế khái quát | Rủi ro còn lại |
|---|---|---|
| Volatile memory | Chỉ giữ trong RAM của process | Mất khi process/máy dừng |
| Periodic snapshot | Chụp trạng thái theo chu kỳ | Có thể mất các thay đổi sau snapshot gần nhất |
| Append-only log / write-ahead log | Ghi log thay đổi để phục hồi | Phụ thuộc thời điểm flush, fsync và chính sách replay |
| Replicated storage | Sao chép dữ liệu sang node khác | Replication không luôn đồng nghĩa bản ghi đã bền trên mọi replica |
| Backup + tested restore | Lưu bản sao có thể phục hồi | Backup có thể cũ, hỏng hoặc không khôi phục kịp RTO |

Một backend có thể kết hợp snapshot, log và replication. Cần đọc đúng cam kết của backend về thời điểm xác nhận write, điều kiện failover và khả năng phục hồi sau mất điện hoặc lỗi vùng. Nếu ứng dụng dùng Redis, chẳng hạn, phải đánh giá cấu hình RDB/AOF, fsync policy, replication và backup theo phiên bản Redis đang triển khai; việc dùng Spring Data Redis Repository tự nó không thiết lập các chính sách này.

## 7. Chia sẻ backend không tự bảo đảm nhất quán nghiệp vụ

Khi nhiều instance cùng truy cập backend, chúng có thể cùng đọc và ghi một key. Điều này giải quyết việc chia sẻ trạng thái vật lý, nhưng vẫn cần quyết định cách xử lý cập nhật đồng thời.

Ví dụ hai request cùng đọc số dư 100, mỗi request trừ 10 rồi ghi 90. Kết quả cuối có thể là 90 thay vì 80 nếu cả hai thao tác là read-modify-write không được bảo vệ. Backend dùng chung không tự ngăn lost update.

Các cơ chế cần cân nhắc:

- Atomic increment/decrement hoặc lệnh cập nhật đơn lẻ do backend cung cấp.
- Compare-and-set hoặc optimistic locking bằng version.
- Transaction nếu backend và adapter thực sự tham gia cùng transaction.
- Distributed lock khi có lý do rõ ràng và có lease/fencing phù hợp.
- Idempotency key để xử lý retry sau timeout hoặc message redelivery.
- Thiết kế dữ liệu tránh read-modify-write khi có thể.

Không nên giả định `@Transactional` tự cung cấp isolation cho mọi `KeyValueAdapter`. Phải xác minh transaction manager, adapter và backend hỗ trợ semantics cần thiết.

## 8. Quy hoạch keyspace khi nhiều ứng dụng và tenant dùng chung

Khi nhiều service, môi trường hoặc tenant dùng chung backend, keyspace cần tránh xung đột và hỗ trợ vận hành. Một quy ước key có thể bao gồm:

```text
<environment>:<application>:<tenant>:<keyspace>:<id>
prod:customer-api:tenant-42:customers:C-100
```

Đây là ví dụ quy ước key vật lý; cách biểu diễn cụ thể phụ thuộc adapter. Các nguyên tắc:

- Tách môi trường `dev`, `staging`, `prod` để tránh ghi nhầm dữ liệu.
- Đưa tenant vào namespace nếu backend được chia sẻ giữa nhiều tenant.
- Đặt tên keyspace ổn định và có tài liệu.
- Quy định encoding ID, ký tự phân cách và giới hạn độ dài key.
- Có version hoặc migration plan khi đổi key format.
- Không đưa thông tin nhạy cảm trực tiếp vào key nếu key có thể xuất hiện trong log/monitoring.
- Xác thực tenant context ở service; namespace không thay thế authorization.

Nếu adapter đã tự thêm prefix hoặc keyspace, không nối prefix lần nữa ở tầng service. Quy tắc ghép key nên nằm tại một nơi để read/write/delete luôn dùng cùng địa chỉ.

## 9. Serializer và schema phải giống nhau giữa các instance

Shared backend chỉ hoạt động đúng nếu các instance diễn giải value theo cùng hợp đồng. Nếu một node ghi JSON theo schema mới trong khi node khác chỉ hiểu schema cũ, rollout có thể gây lỗi đọc hoặc ghi đè dữ liệu.

Trước khi scale nhiều phiên bản song song, hãy thống nhất:

- Serializer, encoding và kiểu dữ liệu cho key/value.
- Schema version và cách đọc dữ liệu của phiên bản cũ/mới.
- Enum code, format thời gian, decimal precision và null/missing semantics.
- Keyspace naming và ID generation.
- Cách xử lý field mới, field bị xóa và unknown field.
- Trình tự deploy khi hai phiên bản cùng hoạt động trong thời gian rolling update.

Một chiến lược an toàn thường là mở rộng schema theo hướng backward-compatible trước, triển khai reader tương thích, ghi format mới sau đó mới loại bỏ field cũ. Migration lớn nên có checkpoint, khả năng chạy lại và đối soát.

## 10. Cache local kết hợp nguồn dữ liệu bền vững

Cache trong mỗi instance có thể giảm latency và tải backend, nhưng cache local là bản sao có thể cũ. Cần xác định nguồn dữ liệu chính (source of truth) và quy tắc invalidation.

```mermaid
flowchart LR
    A[Request] --> B[Application instance]
    B --> C{Local cache hit?}
    C -->|Có| D[Trả cache value]
    C -->|Không| E[Shared durable store]
    E --> F[Đọc entity]
    F --> G[Cập nhật cache local]
    G --> D
    H[Write request] --> E
    E --> I[Invalidate/update cache theo chính sách]
```

Các lựa chọn phổ biến:

- **Cache-aside:** đọc cache trước; miss thì đọc backend và nạp cache. Ghi backend thành công rồi invalidate/update cache.
- **TTL:** giới hạn thời gian một bản cache có thể cũ, nhưng không bảo đảm mọi node thấy write ngay lập tức.
- **Event invalidation:** phát sự kiện để các node xóa cache; cần cơ chế giao nhận và xử lý lặp phù hợp.
- **Versioned cache key:** gắn version vào cache key để tránh dùng dữ liệu cũ sau khi version thay đổi.

Nếu dữ liệu cần read-after-write nhất quán, phải xác định cách node ghi làm cho cache ở các node khác được cập nhật hoặc bỏ qua. Không nên dùng Map adapter làm source of truth cho dữ liệu cần chia sẻ và phục hồi.

## 11. Mở rộng ngang và giới hạn backend

Thêm application instance chỉ tăng năng lực nếu backend cũng chịu được tải tăng thêm. Khi scale-out, các điểm nghẽn có thể chuyển sang:

- Số connection và connection pool tới backend.
- Throughput đọc/ghi và giới hạn command của backend.
- Hot key hoặc keyspace có phân bố không đều.
- Query cần scan nhiều value hoặc sort trong bộ nhớ.
- Secondary index làm tăng chi phí ghi và dung lượng.
- Payload lớn gây tăng network, serialization và GC.
- Replication lag hoặc failover làm thay đổi latency/consistency.

Đo tải end-to-end, không chỉ số request mà một instance xử lý được. Cần benchmark với số instance dự kiến, dữ liệu gần kích thước thật và pattern truy vấn thật. Nếu backend không scale cùng ứng dụng, thêm node có thể chỉ làm tăng contention và lỗi timeout.

## 12. Phân vùng dữ liệu và giới hạn cross-key operation

Khi một backend không thể đáp ứng dung lượng hoặc throughput, có thể cần partition/shard dữ liệu. Một chiến lược partition có thể dựa trên tenant, customer ID hoặc hash của key.

Trước khi partition, cần xác định:

1. Key nào quyết định partition và quy tắc đó có ổn định không?
2. Query có luôn biết partition key hay phải tìm trên nhiều partition?
3. Một nghiệp vụ có cập nhật nhiều partition không?
4. Làm sao migrate key khi số partition thay đổi?
5. Backup/restore và disaster recovery được thực hiện theo partition hay toàn bộ dataset?

Partition có thể cải thiện scale nhưng làm phức tạp truy vấn toàn cục, transaction nhiều key và vận hành. `KeyValueOperations` không tự cung cấp distributed query hoặc transaction xuyên shard. Những khả năng đó phải do backend, adapter hoặc application orchestration triển khai.

## 13. Xử lý sự cố và phục hồi

Một thiết kế vận hành cần dự liệu các tình huống thường gặp:

| Sự cố | Hệ quả với Map local | Hệ quả với shared backend | Việc cần chuẩn bị |
|---|---|---|---|
| Application process restart | Map mất dữ liệu | Dữ liệu còn tùy backend durability | Readiness check, reconnect, recovery test |
| Một application instance bị mất | Trạng thái local trên node mất | Instance khác có thể tiếp tục dùng backend | Health check, load balancer, graceful shutdown |
| Backend unavailable | Mọi thao tác tới adapter có thể thất bại | Nhiều instance cùng bị ảnh hưởng | Timeout, circuit breaker, retry có giới hạn, degraded mode |
| Backend failover | Không áp dụng cho Map đơn tiến trình | Có thể có gián đoạn hoặc replication lag | Kiểm tra failover semantics và consistency |
| Dữ liệu bị xóa nhầm | Không có bản sao nếu không lưu riêng | Cần backup/restore hoặc replica phù hợp | Backup, retention, access control, restore runbook |
| Schema mismatch | Object trong heap thường cùng phiên bản process | Các instance khác phiên bản có thể đọc/ghi khác format | Backward compatibility và rollout plan |
| Dung lượng đầy | Heap/GC pressure hoặc OOM | Backend từ chối ghi hoặc tăng latency | Capacity alert, quota, retention và load shedding |

Retry cần có giới hạn và chỉ áp dụng khi thao tác an toàn để chạy lại. Timeout không chứng minh backend chưa thực hiện write. Với thao tác không idempotent, cần idempotency token hoặc bước đối soát.

## 14. Backup, restore và kiểm chứng durability

Backup chỉ có giá trị khi có thể phục hồi. Một quy trình có thể gồm:

1. Xác định dữ liệu và keyspace nằm trong phạm vi backup.
2. Chọn snapshot/log/backup theo khả năng backend và RPO.
3. Bảo vệ bản backup, quyền truy cập và encryption key.
4. Kiểm tra tính toàn vẹn và retention.
5. Restore vào môi trường cô lập để tránh ghi đè dữ liệu đang chạy.
6. Đối soát số lượng, keyspace, schema version và các invariant nghiệp vụ.
7. Đo thời gian restore so với RTO.
8. Ghi runbook và diễn tập định kỳ.

Replication không thay thế backup: thao tác xóa hoặc ghi sai có thể được replicate sang replica. Snapshot cũng không tự bảo đảm dữ liệu mới nhất nếu chu kỳ chụp dài hoặc log chưa được flush theo chính sách yêu cầu.

Với `MapKeyValueAdapter`, không có backup/restore bền vững mặc định của Map. Nếu ứng dụng cần lưu trạng thái Map ra file, đó là một cơ chế bổ sung do ứng dụng triển khai và cần xử lý atomic write, format version, corruption, locking và recovery. Khi yêu cầu đã bao gồm nhiều tiến trình hoặc độ bền quan trọng, thường nên chọn backend được thiết kế cho các bảo đảm đó.

## 15. Quan sát vận hành

Theo dõi cả ứng dụng và backend để phát hiện vấn đề trước khi ảnh hưởng người dùng:

- Số lượng key/value theo keyspace và tốc độ tăng trưởng.
- Tỷ lệ read hit/miss, write/delete và lỗi theo operation.
- p50/p95/p99 latency của adapter và backend.
- Timeout, reconnect, connection pool saturation và retry count.
- Memory/heap, GC pause, OOM risk đối với Map local.
- Backend memory/disk, replication lag, persistence/backup status.
- Index size và chi phí query nếu backend hỗ trợ index.
- Cache hit ratio và stale-read indicators nếu có cache local.
- Số lần failover, restore drill và thời gian phục hồi thực tế.

Log nên có operation, keyspace, correlation ID và loại lỗi. Tránh log toàn bộ value hoặc secret. Các metric cần phân biệt lỗi của service, adapter và backend để việc điều tra không dừng ở một thông báo `DataAccessException` chung.

## 16. Lộ trình chuyển từ Map sang backend dùng chung

Nếu ứng dụng bắt đầu bằng Map adapter rồi cần bền vững hoặc nhiều instance, nên thực hiện theo từng bước:

1. **Xác định hợp đồng dữ liệu:** keyspace, ID, schema, converter, serializer và hành vi null.
2. **Kiểm tra API đang dùng:** tìm nơi phụ thuộc vào Map-specific behavior, object reference hoặc iteration order.
3. **Chọn backend:** đánh giá durability, shared access, query/index, transaction, TTL, capacity và vận hành.
4. **Tạo adapter/configuration riêng:** bảo đảm mọi instance dùng cùng key format, serializer và schema.
5. **Chạy contract test:** thực hiện cùng bộ kiểm thử CRUD, query, error, concurrency và mapping trên adapter mới.
6. **Chuẩn bị migration:** chuyển dữ liệu có checkpoint nếu cần giữ dữ liệu cũ; xác định nguồn dữ liệu chính trong giai đoạn chuyển đổi.
7. **Triển khai nhiều instance có kiểm soát:** kiểm tra read-after-write, duplicate request, failover và schema compatibility.
8. **Theo dõi và đối soát:** so sánh số lượng key, lỗi, latency và invariant nghiệp vụ trước khi kết thúc chuyển đổi.

Không nên chạy song song hai nguồn ghi độc lập mà không có quy tắc phân xử. Nếu cần dual-write trong giai đoạn migration, phải có idempotency, retry/repair và đối soát để xử lý trường hợp chỉ một backend ghi thành công.

## 17. Ma trận lựa chọn theo tình huống

| Tình huống | Lựa chọn ban đầu | Điều kiện để chấp nhận |
|---|---|---|
| Demo, bài học, dữ liệu có thể tạo lại | `MapKeyValueAdapter` | Chấp nhận mất dữ liệu khi restart và chỉ dùng trong phạm vi process |
| Cache local cho mỗi instance | Map hoặc cache local | Có source of truth khác, TTL/invalidation và chấp nhận cache miss/stale theo chính sách |
| Một instance cần dữ liệu bền vững | Adapter kết nối backend có persistence | Backup/restore và RPO/RTO được xác minh |
| Nhiều instance cần cùng dữ liệu | Adapter kết nối shared backend | Key/schema thống nhất, connection/HA và concurrency được kiểm thử |
| Nhiều instance, yêu cầu không mất write quan trọng | Backend có durability/replication phù hợp | Xác minh acknowledgement, commit, failover và restore bằng test sự cố |
| Dữ liệu lớn, query nhiều thuộc tính | Backend có index/query phù hợp | Query plan, index maintenance và chi phí được đo |
| Cross-key invariant hoặc update nguyên tử | Backend/API có transaction hoặc atomic primitive | Phạm vi atomicity đúng với nghiệp vụ; có test cạnh tranh |

## 18. Checklist trước khi đưa vào production

- [ ] Đã xác định dữ liệu nào được phép mất và dữ liệu nào phải phục hồi.
- [ ] Đã chốt RPO, RTO và thời gian lưu dữ liệu.
- [ ] Đã xác định số instance và phạm vi chia sẻ dữ liệu.
- [ ] Không dùng Map local làm nguồn dữ liệu chính cho nhiều instance cần trạng thái chung.
- [ ] Đã chọn backend và adapter có durability/availability phù hợp.
- [ ] Đã kiểm thử read-after-write, concurrent update và idempotent retry.
- [ ] Đã thống nhất keyspace, ID, serializer và schema giữa các instance.
- [ ] Đã đánh giá index, query, sort và phân trang theo tải thực tế.
- [ ] Đã cấu hình timeout, connection pool, retry và degraded behavior.
- [ ] Đã có backup, restore runbook và diễn tập phục hồi.
- [ ] Đã có metrics, alerting, log và ownership vận hành.
- [ ] Đã kiểm tra rollout nhiều phiên bản và migration dữ liệu.

## 19. Ghi nhớ

- Durability, shared state và scale-out là ba yêu cầu riêng; một abstraction Repository không tự cung cấp cả ba.
- `MapKeyValueAdapter` giữ dữ liệu trong bộ nhớ của tiến trình; restart có thể làm mất dữ liệu và nhiều JVM không tự chia sẻ cùng Map.
- Sticky session chỉ định tuyến request, không đồng bộ state, không tạo backup và không cung cấp durability.
- Nhiều instance dùng chung backend vẫn cần quy tắc xử lý concurrent update, transaction, idempotency và consistency.
- Keyspace, key encoding, serializer và schema phải thống nhất giữa các node trong thời gian rolling deployment.
- Cache local là bản sao có thể cũ; cần source of truth, TTL và invalidation rõ ràng.
- Scale-out ứng dụng không bảo đảm backend scale tương ứng; đo connection, hot key, query, index và throughput end-to-end.
- Replication không thay thế backup; backup phải được restore và đối soát để chứng minh khả năng phục hồi.
- Khi chuyển từ Map sang backend bền vững, cần contract test, migration có checkpoint và kế hoạch xử lý dual-write/partial failure.
- Chọn adapter/backend dựa trên RPO, RTO, consistency, tải, query pattern và khả năng vận hành thực tế.

