# Dọn khóa không còn được tham chiếu sau đổi phiên bản

> **Chương:** Vô hiệu hóa  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thu hồi dung lượng do các phiên bản cache key cũ để lại mà không xóa nhầm dữ liệu còn được ứng dụng sử dụng, đồng thời bảo vệ tính đúng đắn và hiệu năng khi triển khai nhiều phiên bản dịch vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **khóa cache mồ côi** (*orphaned key*) sau khi đổi schema, thuật toán, projection hoặc phiên bản namespace.
2. Phân biệt **không còn được tham chiếu** với **ít được truy cập**, **đã hết hạn TTL** và **dữ liệu không còn hợp lệ**.
3. Thiết kế vòng đời phiên bản cache có trạng thái chuyển tiếp rõ ràng: tạo khóa mới, cùng tồn tại, ngừng ghi, ngừng đọc và dọn khóa cũ.
4. So sánh các cách dọn: TTL tự nhiên, thay generation/namespace, bảng kê tham chiếu, xóa có điều kiện và quét Redis bằng `SCAN` kết hợp `UNLINK`.
5. Tránh xóa nhầm khi có rolling deployment, rollback, consumer chậm, job cũ, cache nhiều tầng và thao tác đồng thời.
6. Đo số byte đã thu hồi, tốc độ xóa, chi phí tải Redis/DB, tỷ lệ cache miss và độ an toàn sau dọn dẹp.

Cache giúp giảm độ trễ truy xuất nguồn, nhưng mỗi lần đổi biểu diễn key có thể để lại hàng nghìn đến hàng triệu entry mà ứng dụng mới không còn đọc. Nếu các key đó có TTL dài hoặc không có TTL, chúng tiếp tục chiếm dung lượng và có thể gây eviction các key nóng. **Dọn khóa cũ là một hoạt động quản lý vòng đời và tính đúng đắn**, không đơn thuần là tìm chuỗi có hậu tố phiên bản cũ rồi xóa.

## 1. Vì sao đổi phiên bản tạo ra khóa mồ côi?

Giả sử API sản phẩm ban đầu dùng:

```text
product:v2:{tenantId}:{productId}
```

Sau khi hỗ trợ nhiều ngôn ngữ, key mới phải bao gồm `locale`:

```text
product:v3:{tenantId}:{productId}:{locale}
```

Khi ứng dụng mới chỉ đọc/ghi key `v3`, các key `v2` có thể không còn ai dùng. Tuy nhiên chúng vẫn tồn tại trong Redis hoặc Caffeine cho đến khi hết hạn, bị eviction hay được xóa.

Với 500.000 key v2, mỗi entry trung bình 1,5 KiB phần key/value và metadata theo cách đo của Redis:

\[
500.000 \times 1,5\ \text{KiB} \approx 732,4\ \text{MiB}
\]

Đó là lượng dữ liệu đáng kể, **trước khi** tính các chi phí runtime, phân mảnh và replica. Một cụm Redis có dung lượng giới hạn có thể bắt đầu loại bỏ key v3 cần thiết dù dữ liệu v2 không còn mang lợi ích.

Tuy nhiên, nếu một replica ứng dụng cũ vẫn chạy và tiếp tục đọc `v2`, các key đó **chưa thật sự mồ côi** trong phạm vi hệ thống đang hoạt động. Xóa sớm có thể gây miss hàng loạt, tải lại từ DB, hoặc khiến phiên bản cũ lỗi nếu nó không còn tương thích dữ liệu nguồn.

### Ba câu hỏi đầu tiên

- **Ai còn có thể đọc key cũ?** Các phiên bản ứng dụng đang chạy, batch job, worker, consumer, công cụ quản trị hoặc bản rollback.
- **Ai còn có thể ghi key cũ?** Một service chưa nâng cấp, hàng đợi xử lý muộn, job chạy lại hoặc request chưa hoàn tất.
- **Khi nào có bằng chứng họ đã dừng?** Không chỉ dựa vào thời điểm deploy bắt đầu hoặc số lần GET gần đây.

## 2. Khóa mồ côi không đồng nghĩa với khóa đã hết hạn

| Trạng thái | Ý nghĩa | Có thể xóa ngay? |
| --- | --- | --- |
| **Không còn được tham chiếu** | Không có đường đọc/ghi hợp lệ nào sẽ sử dụng key theo kế hoạch đã được xác minh | Có thể lên lịch dọn khi hết cửa sổ rollback và in-flight |
| **Ít được truy cập** | Trong khoảng quan sát gần đây có ít lượt hit | Chưa chắc; có thể cần cho quy trình hiếm nhưng quan trọng |
| **Đã hết TTL** | Entry không còn hợp lệ về mặt thời gian theo provider | Provider có thể tự loại; việc xóa vật lý có thể không tức thời |
| **Dữ liệu lỗi thời** | Nguồn đã đổi nhưng cache còn bản cũ | Cần invalidate/refresh theo hợp đồng độ mới, kể cả key thuộc phiên bản mới |
| **Đã đổi namespace** | Ứng dụng mới không tìm key cũ khi dùng tiền tố mới | Không chứng minh không còn client cũ |
| **Đã bị eviction** | Entry bị loại vì chính sách dung lượng | Là cache miss bình thường; không chứng minh thiết kế đã cleanup đủ |

Một entry có TTL 30 ngày có thể không còn được tham chiếu từ ngày thứ hai. Ngược lại, một key v2 có thể vẫn được client cũ đọc sau 30 ngày nếu hệ thống hỗ trợ phiên bản API cũ.

**Định nghĩa vận hành:** chỉ gắn nhãn *đủ điều kiện dọn* khi đã xác định phạm vi, chính sách retention, tất cả reader/writer liên quan và điều kiện rollback.

## 3. Phân biệt các loại phiên bản trong key

Một prefix như `v3` thường quá mơ hồ. Nó có thể mang các ý nghĩa khác nhau:

| Loại phiên bản | Khi thay đổi | Ví dụ |
| --- | --- | --- |
| **Key format/schema version** | Thay trường trong key, cách escape, canonicalization | `keyfmt-v3` |
| **Value schema/projection version** | Thay cách serialize hoặc nội dung DTO | `projection-v5` |
| **Algorithm/rules version** | Kết quả tính toán thay đổi theo công thức/quy tắc | `rules-v17` |
| **Dataset snapshot/version** | Dữ liệu nguồn được phát hành theo một snapshot mới | `catalog-snapshot-2026-12` |
| **Deployment/build version** | Mã ứng dụng thay đổi | `release-2026.12.05` |
| **Generation/epoch** | Chủ động cô lập tập key và chuyển reader sang tập mới | `generation-42` |

Không phải mọi deploy đều cần đổi cache namespace. Đổi version mỗi lần build nếu dữ liệu và cách tính không thay đổi sẽ tạo key mồ côi không cần thiết, làm giảm hit rate và tăng tải warm-up.

Ngược lại, khi **ý nghĩa giá trị thay đổi** hoặc cấu trúc key cũ có thể tạo trùng tenant, việc đổi namespace/key format là biện pháp cách ly quan trọng để tránh trả sai dữ liệu. Việc dọn key cũ phải đi sau xác minh chuyển đổi, không làm thay việc sửa logic key.

### Ví dụ quy ước version rõ ràng

```text
cache:product:keyfmt-v3:projection-v2:t42:p17:vi-VN
cache:shipping:keyfmt-v4:rules-v17:t42:zone3:12packages
```

Quy ước này giúp người vận hành phân biệt phiên bản nào cần dọn. Tuy nhiên key dài hơn cũng chiếm bộ nhớ; dùng prefix đủ rõ và đo thực tế, không lạm dụng mọi loại version khi chúng không ảnh hưởng giá trị.

## 4. Vòng đời một namespace cache

Một namespace nên có trạng thái quản lý riêng thay vì chỉ “cũ” và “mới”:

1. **PLANNED:** định nghĩa key/value format mới, TTL, migration và cách rollback.
2. **ACTIVE_WRITE:** phiên bản mới có writer và reader, có thể song song với phiên bản cũ.
3. **READ_ONLY_LEGACY:** khóa cũ còn phục vụ reader, nhưng đường ghi cũ đang được dừng hoặc thu hẹp.
4. **DRAINING:** ngừng phát request mới tới reader cũ, chờ request/job còn chạy và thời hạn rollback.
5. **RETIRED:** đã xác minh không còn consumer hợp lệ cho namespace cũ.
6. **CLEANUP_PENDING:** đủ điều kiện dọn nhưng chưa chạy xóa.
7. **CLEANED:** đã thu hồi theo mục tiêu và có bằng chứng/metric, không mặc định xóa sạch từng key nếu còn TTL hoặc đối tượng nằm ngoài phạm vi.

```mermaid
flowchart LR
    A["PLANNED"] --> B["ACTIVE_WRITE"]
    B --> C["READ_ONLY_LEGACY"]
    C --> D["DRAINING"]
    D --> E{"Hết reader / writer / rollback window?"}
    E -- "Chưa" --> D
    E -- "Có" --> F["RETIRED"]
    F --> G["CLEANUP_PENDING"]
    G --> H["CLEANED / VERIFIED"]
```

Không có công cụ cache nào tự hiểu hết các trạng thái này. Chúng thuộc về quá trình triển khai và vận hành ứng dụng.

### Invariant quan trọng

> Một phiên bản chỉ được chuyển sang trạng thái *RETIRED* khi mọi đường tạo và sử dụng key thuộc phiên bản đó đã dừng hoặc được kiểm soát an toàn.

Đặc biệt, nếu người dùng vẫn có thể rollback từ release mới sang release cũ, xóa toàn bộ key cũ có thể không làm sai dữ liệu nhưng có thể khiến rollback tạo bão cache miss. Một số hệ thống phải giữ key cũ thêm một khoảng thời gian hợp lý hoặc chấp nhận rollback với warm-up có kiểm soát.

## 5. Thời gian an toàn để bắt đầu dọn

Không thể quyết định chỉ bằng công thức “deploy xong + 1 giờ”. Cần xem xét các yếu tố:

- Rolling deployment: thời gian còn pod/instance cũ.
- Thời lượng request có thể chạy và giữ tham chiếu key cũ.
- Batch job, consumer hoặc hàng đợi có độ trễ lớn.
- Retry và dead-letter replay có thể tái chạy code/logic cũ.
- Chính sách rollback và yêu cầu làm nóng cache khi quay về bản trước.
- Client khác nhau trực tiếp truy cập cache (nếu được phép trong kiến trúc).
- Quy trình failover, restore từ snapshot hoặc backup có thể tái xuất entry cũ.

Nếu mọi thời lượng đều **có giới hạn biết trước**, một ngân sách chờ tối thiểu có thể biểu diễn:

\[
T_{\text{wait}} \ge
\max(T_{\text{rollout}},T_{\text{inflight}},T_{\text{consumer-lag}},T_{\text{rollback}})
+ T_{\text{safety}}
\]

Đây chỉ là công thức lập kế hoạch. Nếu một worker có thể bị treo không giới hạn, một queue có thể replay sau hàng tháng, hoặc rollback không bị giới hạn, **không thể suy ra thời điểm dọn an toàn bằng phép cộng thời gian**. Phải đổi cơ chế: đặt version-aware consumer, chặn writer cũ, áp deadline, hoặc xây dựng chiến lược rollback đọc từ nguồn.

### Ví dụ thời gian

Một hệ thống thay key `product:keyfmt-v2:*` bằng `product:keyfmt-v3:*`:

- Rollout hoàn tất trong tối đa 30 phút.
- Request cũ tối đa 5 phút.
- Consumer backlog được giám sát, giới hạn xử lý 45 phút.
- Chính sách cho phép rollback trong 2 giờ.

Ngay cả khi release mới đã chạy đủ 100% replica, **retention ít nhất phải tính theo cửa sổ 2 giờ** cộng biên an toàn thích hợp, và chỉ khi các điều kiện về worker/consumer thật sự được bảo đảm. Không nên quảng bá con số cố định là quy tắc chung cho mọi hệ thống.

## 6. Phân loại chiến lược cleanup

Có thể phối hợp nhiều cơ chế:

| Chiến lược | Cách hoạt động | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **TTL tự nhiên** | Key cũ hết hạn theo TTL đã đặt | Entry có TTL hữu hạn, số lượng không gây áp lực memory tức thời | Có thể chiếm bộ nhớ lâu sau khi không dùng; không đủ nếu TTL không có |
| **Namespace/version change** | Reader mới dùng prefix/generation mới | Thay đổi ý nghĩa key hoặc value | Chỉ cô lập key cũ, **không tự xóa** |
| **Deferred cleanup job** | Job dọn prefix sau khi xác nhận hết reader cũ | Nhiều key cũ, cần giải phóng memory có kiểm soát | Cần giới hạn tải và điều kiện an toàn |
| **Manifest/index** | Ghi danh sách key thuộc generation và tham chiếu | Cần xóa chính xác nhóm, số key lớn | Bản chỉ mục có thể stale, tăng write/memory overhead |
| **Versioned pointer** | Có con trỏ current generation; key thuộc generation khác trở thành ứng viên cleanup | Dataset snapshot có version rõ | Con trỏ phải đáng tin, rollback và reader cũ cần được xét |
| **Eviction theo capacity** | Provider loại entry khi thiếu memory | Lớp bảo vệ khỏi đầy cache | Không phân biệt key mồ côi với key nóng; không phải kế hoạch dọn |

**Nguyên tắc:** chọn TTL mặc định cho key có thể tái tạo và thêm cleanup chủ động khi lượng dữ liệu cũ vượt ngân sách, nhưng không chạy xóa ồ ạt chỉ vì thấy prefix không thuộc release mới.

## 7. TTL là tuyến phòng thủ đầu tiên

Ví dụ key v2 luôn có TTL 10 phút tính từ lần ghi. Sau khi mọi writer v2 đã dừng, về nguyên tắc những entry có TTL hữu hạn sẽ không tiếp tục được phục vụ dưới tư cách entry còn hợp lệ sau khoảng TTL thích hợp.

Tuy nhiên:

1. Nếu một writer v2 còn chạy, nó có thể **tạo hoặc gia hạn** key mới, làm mốc hết hạn tiếp tục trượt.
2. Nếu dùng expire-after-access trong cache cục bộ, key được đọc nhiều có thể sống lâu hơn dự kiến.
3. Nếu Redis key không có expiry (`PTTL = -1`), TTL không tự thu dọn.
4. Entry hết hạn có thể còn chiếm bộ nhớ tạm thời trước khi backend dọn vật lý.
5. Key version cũ nhưng TTL dài có thể bị giữ quá ngân sách memory hoặc qua nhiều đợt deploy.

Khi tạo key mới, nên ghi **TTL theo nhóm dữ liệu** và cân nhắc giới hạn TTL tối đa. Dữ liệu cache bất biến theo version có thể giữ lâu nếu có giá trị đọc lại, nhưng cũng cần eviction để kiểm soát dung lượng.

### Kiểm tra TTL trước cleanup

```redis
PTTL cache:product:keyfmt-v2:t42:p17
TTL cache:product:keyfmt-v2:t42:p17
```

Redis trả `-1` khi key tồn tại nhưng **không có expiry**, và `-2` khi không còn key. Đừng coi `-1` là “còn một giây”. Đo tỷ lệ key version cũ không TTL giúp phát hiện nguyên nhân chiếm bộ nhớ kéo dài.

**Cảnh báo:** đặt TTL ngắn đồng loạt cho một nhóm key cũ ngay khi rollout chưa kết thúc có thể làm các replica cũ miss, nạp lại nhiều và kéo tải DB tăng. Chỉ dùng TTL như một phần của kế hoạch chuyển đổi an toàn.

## 8. Thiết kế namespace để có thể dọn chính xác

Một cấu trúc key dễ dọn:

```text
cache:product:keyfmt-v3:{tenantId}:{productId}:{locale}
```

Cho phép xác định rõ một namespace:

```text
cache:product:keyfmt-v2:*
```

Nhưng chỉ có tiền tố không đủ nếu logic key không được quản lý:

- Một service khác có thể vô tình dùng cùng prefix.
- Một key v2 có thể thuộc loại dữ liệu cần giữ lâu do nghiệp vụ.
- Ký tự đặc biệt trong tenant/ID nếu không escape đúng có thể khiến pattern rộng hơn dự kiến.
- Một key có `v2` ở giữa tên có thể là **version của dữ liệu**, không phải version của cache format.
- Với Redis Cluster, key phân bố trên nhiều hash slot/nút; một server đơn không đại diện toàn cluster.

**Nên quy định:** cache name, key format version, môi trường, tenant scope, dữ liệu nhạy cảm không lộ trong tên key, kiểu value và TTL policy. Tài liệu cần ghi rõ **mẫu pattern được phép cleanup** cũng như người/phần mềm chịu trách nhiệm phê duyệt đổi trạng thái.

### Tránh xung đột do tái sử dụng prefix

Không tái dùng namespace `keyfmt-v2` cho một format mới chỉ vì bộ đếm version quay vòng hoặc rollback. Nếu các key cũ còn tồn tại, hai định dạng khác nhau có thể trùng tên và sinh lỗi deserialize/hiển thị. Dùng version có ý nghĩa hoặc generation không tái sử dụng trong phạm vi tồn tại của cache.

## 9. Kiến trúc chuyển phiên bản an toàn

Một mẫu triển khai không cần đọc key cũ sau khi kết thúc:

```mermaid
sequenceDiagram
    participant Deploy as Release coordinator
    participant Old as Ứng dụng v2
    participant New as Ứng dụng v3
    participant Redis as Redis
    participant DB as Nguồn
    Deploy->>New: Triển khai v3 với namespace mới
    New->>Redis: GET keyfmt-v3
    Redis-->>New: Miss
    New->>DB: Load và kiểm tra revision
    DB-->>New: Bản hợp lệ
    New->>Redis: SET keyfmt-v3 TTL
    Deploy->>Old: Drain request/worker v2
    Old-->>Deploy: Đã dừng reader/writer v2
    Deploy->>Deploy: Hết cửa sổ rollback và xác minh
    Deploy->>Redis: Cleanup keyfmt-v2 có giới hạn
    Redis-->>Deploy: Counters/ack
```

Phải tách ba hoạt động:

1. **Chuyển reader** sang key mới.
2. **Ngừng writer** tạo key cũ.
3. **Dọn lưu trữ** cũ sau khi xác minh an toàn.

Không nhập cả ba vào cùng một thao tác deploy mà không có rollback và quan sát. Cách tách bước giúp dễ dừng cleanup nếu xuất hiện request phiên bản cũ bất ngờ.

## 10. Redis: vì sao không dùng KEYS để xóa hàng loạt?

Cách nguy hiểm:

```redis
KEYS cache:product:keyfmt-v2:*
```

`KEYS` duyệt toàn bộ keyspace theo cách có thể gây chặn đáng kể trên Redis nhiều key. Không nên dùng nó làm bước cleanup production, kể cả khi pattern trông rất cụ thể.

Một cách phù hợp hơn khi không có manifest là **quét tăng dần bằng `SCAN`**, xử lý từng batch nhỏ và xóa bất đồng bộ khỏi cơ chế giải phóng bộ nhớ bằng `UNLINK`:

```text
SCAN cursor MATCH cache:product:keyfmt-v2:* COUNT 200
  -> nhận cursor mới + một nhóm key
  -> xác minh nhóm có còn đủ điều kiện dọn không
  -> UNLINK các key được chọn (theo batch nhỏ)
  -> điều tiết tốc độ theo CPU, latency và memory
  -> lặp tới cursor = 0
```

**Hiểu đúng semantics:**

- `COUNT 200` là **gợi ý lượng công việc quét**, không phải cam kết trả chính xác 200 key.
- Một batch có thể trả 0 key dù cursor chưa về 0.
- Key có thể xuất hiện lặp trong cả quá trình; thao tác dọn phải idempotent.
- Thay đổi tập key đồng thời khiến `SCAN` không phải snapshot bất biến.
- Một lần scan chỉ có bảo đảm nhất định cho các phần tử tồn tại ổn định trong suốt vòng; **không được suy ra mọi key mới được tạo/biến mất trong lúc quét đều được xử lý chính xác**.
- Trong Redis Cluster, cần quét trên các primary/partition liên quan theo công cụ/driver cluster-aware; quét một node không đếm đủ toàn hệ thống.

`UNLINK` gỡ tên key ra khỏi keyspace và giải phóng phần bộ nhớ liên quan theo cơ chế bất đồng bộ khi phù hợp, giúp giảm thời gian chặn cho việc thu hồi giá trị lớn so với xóa đồng bộ ở những trường hợp nhất định. Nó không có nghĩa RAM giảm ngay đúng bằng tổng `MEMORY USAGE` vì allocator/RSS có thể giữ vùng nhớ.

**Không gọi một lệnh xóa vô hạn key**: chia batch và theo dõi response time, queue pending free, memory, CPU và replication/persistence lag.

## 11. Redis: quy trình dry-run trước khi xóa

Một cleanup job nên có **chế độ chỉ quan sát (dry-run)** trước khi bật xóa thật:

1. Khẳng định namespace `keyfmt-v2` đã ở trạng thái `RETIRED` theo quyết định triển khai.
2. Ghi các dấu mốc: release hiện hành, số replica cũ, consumer lag, ngày hết rollback window.
3. Dùng `SCAN` giới hạn để lấy mẫu key phù hợp pattern.
4. Kiểm tra metadata: prefix, tenant scope, TTL, kiểu value, version nếu lưu trong envelope.
5. Đo số lượng và ước lượng byte cần thu hồi từ `MEMORY USAGE` theo một mẫu có kiểm soát.
6. So với danh sách key **vẫn cần giữ** (allowlist/exceptions) nếu có.
7. Xác nhận budget QPS, latency Redis và dung lượng nguồn để chịu cache miss nếu xảy ra.
8. Chỉ chuyển sang execute khi kiểm tra và điều kiện dọn đã pass.

Ví dụ log vận hành an toàn:

```text
job=cleanup-v2
mode=dry-run
namespace=cache:product:keyfmt-v2
redis_cluster=cache-prod-eu
retired_state=verified
sampled_keys=10000
estimated_total_keys=480000
estimated_reclaimable_mib=720
legacy_reader_count=0
legacy_writer_count=0
cleanup_permitted=false
reason=rollback_window_not_finished
```

Tất cả là dữ liệu ví dụ. Không in raw key có chứa định danh người dùng hoặc token vào log. Nếu cần điều tra một key, sử dụng hash/trace ID có phân quyền thay vì đẩy dữ liệu nhạy cảm vào metric label.

## 12. Xóa phải dựa trên điều kiện còn hợp lệ tại thời điểm thực hiện

Một race phổ biến:

1. Job `SCAN` thấy key thuộc prefix v2.
2. Một tiến trình rollback v2 bắt đầu dùng lại namespace đó.
3. Job thực thi `UNLINK` dựa trên kết quả quét cũ.
4. Cache v2 bị xóa trong lúc đang phục vụ request, gây miss và tăng tải nguồn.

Mạnh hơn nữa, chỉ kiểm tra phiên bản trước khi quét không loại được thay đổi **giữa lúc kiểm tra và lúc xóa**. Cần cơ chế quản trị thế hệ/lease/đóng băng writer hoặc cách kiểm tra trạng thái đủ mạnh ngay khi thực hiện deletion.

Có thể áp dụng:

- **Bất biến triển khai:** không cho phép khởi chạy phiên bản cũ khi namespace đã ở trạng thái cleanup. Nếu rollback, dùng một generation mới hoặc dừng cleanup theo cơ chế điều phối.
- **Generation token:** job và deployment coordinator cùng dùng một phiên bản trạng thái; job dừng khi phát hiện token thay đổi.
- **Fence quyền ghi:** writer cũ bị chặn ở đường ghi/đường cấu hình trước khi namespace được xóa.
- **Canary:** dọn một phạm vi nhỏ, xác minh không có đọc/ghi legacy trước khi mở rộng.
- **Chỉ xóa key do namespace cũ quản lý:** không dùng pattern lỏng kiểu `product:*:v2:*` khi có nhóm khác trùng.

Nếu yêu cầu đồng thời rất chặt, kiểm tra trạng thái và xóa key nên nằm trong một cơ chế có tính nguyên tử/đồng bộ **phù hợp với cả hệ thống tạo key**, chứ không phải một lần đọc flag Redis rồi `UNLINK` riêng. Redis Lua chỉ nguyên tử cho các thao tác nó chạy trong phạm vi Redis; nó không tự chặn tiến trình ứng dụng bên ngoài khởi động phiên bản cũ.

## 13. Ví dụ pseudocode cho một cleanup worker có giới hạn

Pseudocode sau cố ý độc lập provider để làm rõ trình tự. Hàm `scanBatch`, `unlinkBatch` và `generationStillRetired` phải do ứng dụng hiện thực an toàn.

```java
public CleanupReport cleanup(CleanupPlan plan) {
    plan.requireApprovalAndVerifiedRetirement();

    String cursor = "0";
    long examined = 0;
    long removed = 0;

    do {
        // Kiểm tra trạng thái chuyển phiên bản và khả năng tiếp tục.
        if (!registry.generationStillRetired(
                plan.namespace(), plan.retirementToken())) {
            throw new CleanupPausedException("Generation reactivated");
        }

        ScanBatch batch = redis.scanBatch(
            cursor, plan.exactOldPrefix() + "*", 200);
        cursor = batch.nextCursor();

        for (String key : batch.keys()) {
            if (!plan.matchesExactNamespace(key)) {
                continue;
            }

            examined++;

            if (plan.dryRun()) {
                reportSampleWithoutRawKey(key);
                continue;
            }

            // Chỉ xóa khi không có ngoại lệ/reader đang được phép.
            if (plan.isAllowedToDelete(key)) {
                removed += redis.unlink(key); // 0 hoặc 1 theo kết quả
                rateLimiter.acquire();
            }
        }

        metrics.recordProgress(examined, removed);
    } while (!"0".equals(cursor));

    return new CleanupReport(examined, removed);
}
```

**Giới hạn quan trọng của pseudocode:**

- Nó minh họa trình tự, **không bảo đảm atomic retirement-to-delete**. Check trạng thái trước một batch vẫn có khoảng đua với rollback hoặc writer cũ. Hệ thống thực phải có invariant ngăn namespace được kích hoạt lại trong suốt cleanup hoặc một cơ chế fencing phù hợp.
- `rateLimiter.acquire()` trong ví dụ nằm sau lệnh xóa; triển khai thực tế nên giới hạn **trước khi gửi lệnh** và thêm budget cho `SCAN`.
- `UNLINK` có thể trả số key đã gỡ; không đồng nghĩa đã giải phóng đúng lượng RAM đo được ngay tức thì.
- Với Cluster, `scanBatch` phải quản lý cursor theo từng node/partition, không dùng một cursor toàn cụm một cách ngây thơ.
- `COUNT` không phải số lượng key đảm bảo trả ra; không dùng kết thúc batch rỗng làm kết thúc vòng quét.
- Cần checkpoint, retry với backoff, giới hạn thời gian, token hủy, telemetry và xử lý một số key tiếp tục được tạo lại bất thường.

Ở production, nên dùng scheduler/CLI đã được kiểm chứng, dry-run và giới hạn tốc độ từ ngoài ứng dụng; không khởi động job quét toàn Redis trong HTTP request.

## 14. Dọn bằng manifest hoặc chỉ mục theo version

Khi số lượng key rất lớn hoặc cần xóa chính xác, có thể ghi thêm một cấu trúc quản lý:

```text
cache:gen:42:keys  -> tập key thuộc generation 42
cache:gen:43:keys  -> tập key thuộc generation 43
cache:gen:current  -> 43
```

Ý tưởng: mỗi lần tạo cache entry trong generation 42, ghi danh tính key vào tập manifest. Khi generation 42 đã retired, job duyệt manifest để dọn đúng tập.

**Ưu điểm:**

- Không cần quét mọi key trên Redis chỉ để tìm namespace cũ.
- Dễ tính quy mô entry theo generation nếu manifest được duy trì đúng.
- Dễ lên lịch và checkpoint cleanup.

**Nhược điểm và rủi ro:**

- Mỗi lần ghi entry cần cập nhật cả cache và manifest, tạo write amplification và dùng thêm bộ nhớ.
- Ghi key thành công nhưng ghi manifest thất bại có thể bỏ sót key.
- Key đã bị eviction hoặc hết TTL có thể còn trong manifest, tạo mục không còn tồn tại.
- Manifest có thể bị quá lớn, trở thành hot key và gây chi phí duyệt/sửa.
- Nếu manifest mất hoặc không nhất quán, cần fallback bằng prefix scan hoặc đối soát lại.

Nếu cần độ chính xác, phải thiết kế atomicity/repair cho việc cập nhật manifest và cache trong phạm vi Redis, hoặc chấp nhận manifest best-effort với audit định kỳ. Đừng mặc định một tập Redis lớn tự có thể bảo đảm “chỉ chứa các key đang tồn tại”.

## 15. Redis Cluster: dọn không phải quét một node

Trong Redis Cluster, key được phân phối qua hash slot và các primary node. Một lần gọi `SCAN` trên một kết nối tới một node chỉ duyệt phần keyspace của node đó theo ngữ nghĩa của lệnh.

Thiết kế cleanup cluster-aware cần:

1. Liệt kê phạm vi primary node/partition tại thời điểm bắt đầu, dựa trên công cụ quản trị/driver hợp lệ.
2. Quản lý cursor và tiến độ **riêng từng node**, không dùng một cursor chung.
3. Xử lý topology thay đổi trong lúc quét: slot migrate, failover, node restart.
4. Giới hạn QPS/CPU cho từng node và cả cluster.
5. Dừng hoặc quét lại các phần cần thiết nếu không thể chứng minh vòng quét bao phủ namespace.
6. Theo dõi memory từng node; trung bình toàn cụm có thể che giấu một shard gần đầy.

Nếu namespace chứa Redis hash tag như `{tenant-42}` để ép một nhóm key vào cùng slot, cần hiểu hash tag tác động đến **vị trí key**, không làm key tự hết hạn hoặc được xóa khi đổi generation. Không gom toàn bộ dữ liệu của một module vào một hash slot chỉ để cleanup dễ hơn, vì sẽ tạo hot shard.

## 16. Caffeine và nhiều instance JVM

Caffeine là cache cục bộ trong JVM. Khi đổi key format:

```text
Instance A: Caffeine v2 còn trong heap
Instance B: Caffeine v3 mới
Instance C: Caffeine v2 đang được drain
Redis L2:    Cả keyfmt-v2 và keyfmt-v3
```

Dọn Redis không tự xóa Caffeine L1. Mỗi instance có vòng đời và TTL riêng.

Cách xử lý:

- Khi instance cũ hoàn toàn bị dừng, bộ nhớ Caffeine của nó được thu hồi theo vòng đời process.
- Instance mới có thể không nạp lại namespace cũ nếu key format mới đã được phân vùng rõ.
- Nếu một JVM giữ **cả hai** cache name/namespace, có thể invalidate cache cũ sau khi reader cũ đã dừng. `invalidateAll()` trong Caffeine hoặc `Cache.clear()` trong adapter tương ứng chỉ tác động phạm vi cache đó.
- Nếu có event cập nhật, phải tránh nhầm giữa invalidation vì dữ liệu nguồn thay đổi và cleanup của generation cũ.
- Đừng dùng xóa Redis như bằng chứng các L1 đã sạch; theo dõi memory/entry và đường đọc trên từng instance.

### Lưu ý Spring Cache

Spring Cache thường dùng tên cache và key do `@Cacheable`, `@CachePut` hoặc `@CacheEvict`/`CacheManager` quyết định. Một ví dụ cách ly cache name theo schema:

```java
@Cacheable(cacheNames = "product-details-v3",
           key = "#tenantId + ':' + #productId + ':' + #locale")
public ProductDto readProduct(
    String tenantId, String productId, String locale) {
    return repository.load(tenantId, productId, locale);
}
```

Chuyển từ cache name `product-details-v2` sang `product-details-v3` giúp tránh trộn value schema khác nhau. Nhưng nếu Redis CacheManager đặt prefix theo cache name, cần kiểm tra **prefix thực tế được serializer/manager tạo ra** trước khi lên kế hoạch dọn. Key dạng `product-details-v2::*` chỉ là ví dụ, không được giả định đúng trong mọi cấu hình.

Một lệnh `cacheManager.getCache("product-details-v2").clear()` có semantics và chi phí tùy provider, có thể tác động rộng hoặc dùng cơ chế scan theo cấu hình. Không chạy lên production mà không kiểm chứng phạm vi, khả năng ảnh hưởng Redis và sự còn tồn tại của reader cũ.

## 17. Những khóa “không còn tham chiếu” nhưng vẫn phải giữ

Một số trường hợp cần **retention có chủ đích**:

- **Rollback:** nhóm vận hành phải quay lại release cũ trong một khoảng đã định.
- **Phục vụ API phiên bản cũ:** client chưa chuyển hết, nếu cache nằm trên đường phục vụ cũ.
- **Replay job:** một job dùng logic cũ được phép chạy lại phục vụ kiểm toán.
- **Snapshot bất biến:** kết quả tính toán theo `rulesVersion` hoặc `datasetVersion` cũ vẫn được người dùng yêu cầu để tái hiện lịch sử.
- **Debug có kiểm soát:** bản dữ liệu đã được xác định cần giữ cho một sự cố đang điều tra, nếu chính sách bảo mật và retention cho phép.

Trong trường hợp này không thể kết luận “khác current version là mồ côi”. Cần có **reference registry/manifest hoặc policy** xác định version còn được dùng bởi luồng nào, trong bao lâu.

Đặc biệt, dữ liệu cần giữ lâu phục vụ nghiệp vụ không nên chỉ dựa vào cache: cache có eviction và không phải kho lưu trữ bền vững. Nếu cần tái dựng lịch sử, phải có nguồn có thẩm quyền lưu các snapshot/version tương ứng.

## 18. Dữ liệu mồ côi còn gây rủi ro ngoài bộ nhớ

Mục tiêu cleanup không chỉ là thu hồi RAM:

1. **Sai quyền/riêng tư:** key cũ có thể chứa định danh nhạy cảm hoặc payload theo schema trước đây, cần tuân thủ chính sách xóa dữ liệu.
2. **Không tương thích serializer:** một ứng dụng cũ đọc nhầm key mới hoặc ngược lại có thể gây lỗi giải mã.
3. **Cache pollution:** key mồ côi chiếm capacity làm key nóng mới bị eviction, tăng tải DB.
4. **Tăng chi phí backup/replication:** tập key lớn làm persistence và đồng bộ replica tốn tài nguyên.
5. **Vận hành khó điều tra:** namespace cũ trộn với namespace mới, khiến metric và công cụ quản trị khó xác định trạng thái thật.
6. **Đường rollback không được kiểm thử:** dọn key mà không đánh giá fallback/warm-up có thể khiến rollback tăng latency bất thường.

**Quy tắc bảo mật:** nếu yêu cầu xóa dữ liệu theo chính sách pháp lý hoặc bảo mật, không được lấy TTL của cache làm biện pháp xóa duy nhất khi dữ liệu còn xuất hiện trong replica, backup, log hoặc L1. Cần quy trình xóa được phê duyệt và xác minh theo phạm vi lưu trữ liên quan.

## 19. Đo dung lượng thu hồi một cách chính xác

Sau khi xóa 100.000 key, bộ nhớ Redis không nhất thiết giảm ngay đúng tổng `MEMORY USAGE` của chúng. Các đại lượng có ý nghĩa khác nhau:

| Chỉ số | Cần hiểu |
| --- | --- |
| Số key khớp prefix cũ | Quy mô đối tượng cần xem xét; `SCAN` không là snapshot bất biến |
| Số key đã `UNLINK` thành công | Key được gỡ khỏi keyspace; có thể có key đã biến mất trước đó |
| `MEMORY USAGE` mẫu | Ước lượng memory key/value theo cách Redis đo |
| `used_memory` | Bộ nhớ Redis đang theo dõi, còn có overhead ngoài dataset |
| `used_memory_rss` | Bộ nhớ resident; allocator/fragmentation có thể làm nó giảm chậm |
| Eviction count | Có giảm áp lực eviction cho key đang dùng hay không |
| Cache miss/hit sau cleanup | Dọn có gây miss bất ngờ cho reader cũ không |
| DB/API source QPS | Có tạo tải nguồn do key bị xóa không |
| Redis latency và CPU | Job có làm chậm lookup của request không |
| Replication/persistence lag | Có phát sinh áp lực sao chép/ghi log không |

**Ước lượng byte giải phóng trước khi xóa**:

\[
M_{\text{eligible}} \approx K_{\text{eligible}}
\times E[B_{\text{per-entry}}]
\]

Trong đó kỳ vọng kích thước mỗi entry phải được lấy từ mẫu **đại diện cho key version cũ**, không dùng trung bình chung của cả Redis nếu các namespace có kiểu dữ liệu rất khác nhau.

**Đo sau khi dọn:** so sánh memory theo thời gian và ở trạng thái tải tương đương, tính đến bộ nhớ chưa trả OS. Không khẳng định “thu hồi x MiB” chỉ vì số key × kích thước lý thuyết; nên nói rõ ước lượng hay đo thực tế.

## 20. Cleanup có thể gây cache stampede như thế nào?

Giả sử còn 40 replica v2 và job xóa 200.000 key v2 trong vòng 10 giây. Mỗi replica tiếp tục nhận request v2, dẫn đến hàng nghìn miss đồng thời và nạp DB. Hệ quả có thể nghiêm trọng hơn chi phí RAM từ các key mồ côi.

**Các biện pháp:**

- Xác minh **không còn reader v2** trước khi xóa.
- Nếu phải xóa sớm do khẩn cấp, giới hạn batch/QPS và chuẩn bị bảo vệ nguồn.
- Dùng single-flight/request coalescing cho hot key ở từng instance; nếu cần, phối hợp giữa instance.
- Giới hạn số load đồng thời và áp timeout DB/API.
- Không xóa toàn bộ namespace trong một mốc nếu còn client cũ; chia theo tenant hoặc phạm vi đã xác minh.
- Đo DB QPS, p95/p99 latency và tỷ lệ lỗi; tự động tạm dừng job nếu vượt ngưỡng.

Với các key mà ứng dụng mới đã ngừng truy cập, xóa có thể không gây miss trực tiếp. Nhưng rollout/rollback và những đường đọc hiếm là lý do phải chứng minh điều đó thay vì suy đoán.

## 21. Kế hoạch dọn khóa sau đổi phiên bản theo giai đoạn

Một workflow triển khai đáng tin cậy:

### Giai đoạn A — Thiết kế trước release

1. Định nghĩa version namespace và tiêu chí khởi tạo key mới.
2. Đảm bảo key mới có TTL/eviction phù hợp, không mặc định giữ mãi.
3. Liệt kê reader/writer của namespace cũ, bao gồm worker và job.
4. Lập kế hoạch rollback, ngân sách bộ nhớ tạm khi cả hai version cùng tồn tại.
5. Định nghĩa metric cleanup và ngưỡng tạm dừng.

### Giai đoạn B — Chuyển đổi

1. Rollout application đọc/ghi theo namespace mới.
2. Theo dõi còn instance đọc/ghi key cũ hay không.
3. Drain worker/job và backlog cũ có deadline.
4. Quan sát hit/miss của v3 và memory tăng do hai tập key.
5. Không chạy cleanup khi trạng thái chuyển đổi chưa được chứng minh.

### Giai đoạn C — Kiểm tra đủ điều kiện

1. Xác nhận không còn reader/writer hợp lệ của v2.
2. Đóng cửa sổ rollback, hoặc bảo đảm rollback dùng namespace mới/đọc lại nguồn.
3. Chạy dry-run `SCAN` hoặc đối chiếu manifest.
4. Xem lại estimated bytes, tốc độ dọn và rủi ro từng tenant.
5. Phê duyệt một cleanup plan có version và phạm vi cụ thể.

### Giai đoạn D — Dọn có điều tiết

1. Cleanup canary một nhóm key đủ điều kiện.
2. Theo dõi QPS, latency, error, memory và các request bị miss bất ngờ.
3. Tăng batch có kiểm soát, không vượt ngưỡng đã định.
4. Checkpoint tiến độ theo shard/node, retry idempotent.
5. Tạm dừng khi xuất hiện reader/writer cũ hoặc thay đổi trạng thái generation.

### Giai đoạn E — Xác minh và đóng

1. Chạy vòng scan/audit bổ sung sau khi hệ thống ổn định nếu cần.
2. Xác nhận không còn đường tạo lại key cũ.
3. Đo key count và memory, ghi nhận kết quả thực/ước lượng riêng.
4. Kiểm tra hit rate và nguồn DB sau cleanup.
5. Đánh dấu namespace CLEANED với bằng chứng và lịch sử quyết định.

Không thể thay toàn bộ quy trình bằng một lệnh xóa rộng mà vẫn mong có khả năng điều tra khi mất dữ liệu hoặc quá tải nguồn.

## 22. Bài thực hành: đổi version của cache kết quả tìm kiếm

Một hệ thống Spring Boot có:

- Redis L2 dùng chung giữa 12 instance, mỗi instance có Caffeine L1.
- Key v4: `search:keyfmt-v4:{tenant}:{filterDigest}`.
- Key v5: `search:keyfmt-v5:{tenant}:{locale}:{filterDigest}:{indexVersion}`.
- 800.000 key v4, `MEMORY USAGE` trung bình mẫu 1,2 KiB/entry.
- TTL v4 là 30 ngày, một số key cũ không có TTL do lỗi cấu hình trước đó.
- Đợt rollout v5 mất 40 phút; rollback cho phép trong 3 giờ.
- Một queue consumer có thể xử lý event trễ đến 90 phút.
- Redis Cluster gồm nhiều primary.
- Hệ thống cần duy trì p95 API trong giới hạn, đồng thời tránh đột biến đọc DB.

### Câu hỏi

1. Tại sao không nên xóa toàn bộ `search:keyfmt-v4:*` ngay khi instance v5 đầu tiên lên?
2. Những điều kiện nào phải kiểm tra trước khi đánh dấu namespace v4 là RETIRED?
3. Ước lượng phần dung lượng dữ liệu key v4 bằng MiB từ số đo trung bình; vì sao đây chưa phải số byte RSS sẽ giảm sau xóa?
4. Nên ưu tiên TTL tự nhiên, cleanup chủ động hay kết hợp cả hai?
5. Thiết kế kế hoạch quét và xóa an toàn trên Redis Cluster.
6. Nếu một instance Caffeine L1 vẫn giữ dữ liệu v4 thì cleanup Redis có giải phóng phần heap đó không?
7. Khi một worker cũ bất ngờ tiếp tục ghi v4, job nên làm gì?
8. Hãy liệt kê metric và điều kiện tự động tạm dừng cleanup.

### Gợi ý đối chiếu

**Câu 1:** còn nhiều instance cũ trong rolling deployment, rollback window và queue consumer trễ. Việc xóa sớm có thể tạo cache miss hoặc tương tác sai với worker v4 còn hoạt động.

**Câu 2:** cần xác nhận mọi reader/writer cũ đã drain, cửa sổ rollback đã đóng hoặc đã có phương án rollback an toàn, backlog cũ xử lý xong và không có đường phát sinh key v4 không được kiểm soát. Không dựa duy nhất vào “không có GET trong 5 phút”.

**Câu 3:** dữ liệu ước lượng:

\[
800.000\times 1,2\ \text{KiB}
=960.000\ \text{KiB}\approx937,5\ \text{MiB}
\]

Đây là ước lượng dựa trên `MEMORY USAGE` mẫu; RSS, allocator, replication buffer và các chi phí toàn cục không giảm tỷ lệ 1:1.

**Câu 4:** TTL tự nhiên thu hồi dần key còn hạn; cleanup chủ động giúp xử lý key 30 ngày và key thiếu expiry khi đã đủ điều kiện. Cần điều tiết tải và không tự xóa trước khi kết thúc chuyển đổi.

**Câu 5:** dry-run và lấy mẫu theo namespace; quản lý cursor từng primary, batch nhỏ, `SCAN MATCH` kết hợp `UNLINK` và rate limit; lưu checkpoint, xử lý topology change, chạy xác minh cuối. Pattern phải chính xác, không có key thế hệ mới dùng lại prefix đó.

**Câu 6:** không. Redis và Caffeine lưu riêng; Caffeine của instance đang chạy phải theo TTL/invalidate hoặc dừng instance. Nếu instance v4 đã dừng, bộ nhớ của cache cùng process được thu hồi theo vòng đời process.

**Câu 7:** tạm dừng cleanup ngay, cảnh báo và điều tra đường writer cũ; không chỉ tiếp tục quét theo giả định ban đầu. Cơ chế deployment/fencing phải ngăn namespace retired bị tái kích hoạt không kiểm soát.

**Câu 8:** Redis p95/p99 latency, CPU, used memory/RSS, replication lag, unlink/scan QPS, DB QPS, tỷ lệ cache hit/miss, legacy reader/writer count, memory reclaimed, key count v4 và lỗi job. Tạm dừng khi xuất hiện hoạt động v4 mới, nguồn quá tải, latency vượt ngân sách hoặc trạng thái retirement thay đổi.

## 23. Checklist nghiệm thu cleanup version cũ

- [ ] Đã định nghĩa chính xác key format/schema/rules/dataset/generation version.
- [ ] Mọi reader và writer key cũ, kể cả job/consumer/replay, đã được kiểm kê.
- [ ] Có quyết định retention và cửa sổ rollback được ghi rõ.
- [ ] Đã xác minh không còn consumer hợp lệ trước khi đánh dấu RETIRED.
- [ ] Cleanup plan sử dụng prefix/manifest đủ hẹp và không chứa dữ liệu nhạy cảm.
- [ ] Có dry-run, mẫu key, kích thước, TTL và estimated reclaimable bytes.
- [ ] Quét Redis bằng phương pháp có giới hạn, không dùng `KEYS` cho toàn production.
- [ ] Nếu dùng Redis Cluster, xử lý đầy đủ node, cursor và thay đổi topology.
- [ ] Có batch limit, rate limit, checkpoint, retry và điều kiện tạm dừng.
- [ ] Có cơ chế ngăn writer cũ hoặc rollback làm mất invariant của cleanup.
- [ ] Đã cân nhắc Caffeine L1, Redis L2 và các tầng cache/replica khác.
- [ ] Đã thử canary, cache miss storm và khả năng phục hồi nguồn dữ liệu.
- [ ] Đã đo lượng memory thu hồi thực tế và sự thay đổi hit rate, source QPS, latency.
- [ ] Đã xác minh không còn tái tạo key cũ sau khi kết thúc.
- [ ] Có log/audit về phạm vi cleanup, kết quả và quyết định vận hành.

## Kết luận

Đổi cache key version là cách cần thiết để cách ly các định dạng, quy tắc và giá trị không còn tương thích, nhưng nó cũng để lại **các key không còn được ứng dụng mới tham chiếu**. Chúng có thể làm tăng dung lượng, gây eviction, tăng chi phí vận hành và khiến việc quan sát hệ thống khó khăn hơn.

Một quy trình cleanup đúng phải xác minh **không còn reader/writer hợp lệ**, tôn trọng thời gian rollout và rollback, dùng TTL/manifest hoặc `SCAN`–`UNLINK` có giới hạn, bảo vệ trước race và kiểm tra lại lượng bộ nhớ cùng tác động tới nguồn dữ liệu. Nhờ quản lý vòng đời phiên bản như một phần của invalidation, hệ thống DATA_CACHING mới có thể giảm độ trễ và tải nguồn mà vẫn giữ được tính đúng đắn, độ mới và ngân sách dung lượng.
