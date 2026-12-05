# So sánh cache trong tiến trình với cache từ xa dùng chung

Khi xây dựng một dịch vụ có nhiều instance, câu hỏi “nên dùng Caffeine hay Redis?” thường xuất hiện rất sớm. **Caffeine** thường đặt dữ liệu cache **ngay trong tiến trình JVM** đang xử lý request. **Redis** là một dịch vụ cache **nằm ngoài tiến trình**, nhiều instance có thể truy cập qua mạng. Cả hai có thể làm giảm số truy vấn tới cơ sở dữ liệu, nhưng chúng có chi phí, hành vi khi scale, cách hết hạn và rủi ro nhất quán rất khác nhau.

Ví dụ, một API catalog chạy trên 12 instance. Nếu mỗi instance dùng Caffeine, cùng một sản phẩm có thể tồn tại **12 bản riêng**. Nếu dùng Redis, các instance có thể truy cập **một bản logic dùng chung** tại Redis. Điều này không có nghĩa Redis luôn tốt hơn: một lượt đọc từ bộ nhớ cục bộ có thể rẻ hơn một round-trip Redis, trong khi Redis giúp chia sẻ dữ liệu giữa các instance và quản lý dung lượng ngoài JVM. Kết hợp **L1 Caffeine + L2 Redis** đôi khi mang lại hiệu quả tốt nhất, nhưng cũng làm bài toán invalidation và độ mới phức tạp hơn.

Bài thuộc chương **Cache phân tán** của module **DATA_CACHING**. Mục tiêu là hiểu cơ sở quyết định giữa **cache trong tiến trình**, **cache từ xa dùng chung** và **nhiều tầng**, từ đó giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Chúng ta sẽ liên hệ cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis, Spring Cache và cách đo hiệu quả vận hành.

## 1. “Trong tiến trình” và “từ xa dùng chung” nghĩa là gì?

**Cache trong tiến trình (in-process/local cache)** là vùng dữ liệu được tiến trình ứng dụng giữ và truy cập trực tiếp, thường trong heap JVM đối với Caffeine. Mỗi instance có vùng cache riêng và tự quản lý TTL, eviction, thống kê và lifecycle.

**Cache từ xa dùng chung (remote/shared cache)** là dịch vụ riêng với API truy cập qua mạng. Nhiều instance gọi cùng một namespace/key và có thể dùng chung giá trị. Redis là ví dụ phổ biến; một triển khai có thể là **một node**, replication hoặc cluster.

```mermaid
flowchart TD
    subgraph APP[Ba instance API]
        A[API A + Caffeine A]
        B[API B + Caffeine B]
        C[API C + Caffeine C]
    end
    A -->|Redis GET/SET| R[(Redis dùng chung)]
    B -->|Redis GET/SET| R
    C -->|Redis GET/SET| R
    R -->|Cache miss do ứng dụng xử lý| DB[(Nguồn dữ liệu có thẩm quyền)]
    A -.->|Có thể đọc nguồn khi cả hai tầng miss| DB
    B -.-> DB
    C -.-> DB
```

Trong thực tế, **Redis không tự truy vấn PostgreSQL khi một key miss**: ứng dụng thực hiện cache-aside hoặc một loader riêng quyết định đọc nguồn và ghi lại cache. Sơ đồ thể hiện ý tưởng kiến trúc, không phải Redis có khả năng hiểu truy vấn DB.

### Không nhầm ba thuật ngữ

| Thuật ngữ | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Local/in-process cache** | Mỗi tiến trình tự giữ bản sao | Caffeine trong JVM A |
| **Shared remote cache** | Nhiều tiến trình truy cập cùng một hệ thống cache | Một Redis service |
| **Distributed cache** | Hệ thống cache có thể có nhiều node, phân vùng hoặc replication để phục vụ quy mô/khả dụng | Redis Cluster, tùy cấu hình |

Một Redis **đơn node** vẫn là **remote shared cache**, nhưng chưa phải kiến trúc có dữ liệu được phân vùng trên nhiều node. Ngược lại, 20 JVM mỗi JVM có Caffeine **không tự hợp thành một cache phân tán nhất quán** chỉ vì các JVM chạy trên nhiều máy.

## 2. So sánh nhanh theo đặc tính vận hành

| Tiêu chí | Cache trong tiến trình — Caffeine | Cache từ xa dùng chung — Redis |
| --- | --- | --- |
| **Đường truy cập** | Thao tác trên object trong cùng JVM | Network round-trip, Redis protocol, client pool |
| **Latency mỗi hit** | Thường rất thấp; không có network hop | Có thêm mạng, serialize/deserialize và chi phí server |
| **Phạm vi chia sẻ** | Một instance | Nhiều instance cùng namespace |
| **Bộ nhớ** | Heap/off-heap tùy thư viện/thiết kế; Caffeine thông thường là heap | Bộ nhớ của Redis, tách khỏi heap API |
| **Khi tăng số instance** | Nhiều cache bản sao, nhiều cold cache | Nhiều client dùng chung; Redis cần đủ CPU/network |
| **Giới hạn dung lượng** | `maximumSize`/`maximumWeight`, TTL và JVM heap | `maxmemory`, eviction policy, TTL, key cardinality |
| **Invalidation** | Phải xử lý trên từng instance nếu cùng giữ dữ liệu | Có thể xóa một key logic dùng chung tại Redis |
| **Tính nhất quán với DB** | Không tự được bảo đảm | Cũng không tự được bảo đảm |
| **Lỗi hạ tầng** | Mất cache khi instance restart; có thể ảnh hưởng heap/GC | Mạng, server, failover, timeout, replica lag |
| **Cold start** | Mỗi instance khởi động lại đều lạnh | Cache có thể còn khi API restart |
| **Hot key** | Trải tải đọc giữa các instance | Một key có thể làm nóng một Redis shard |
| **Quan sát** | Theo từng instance | Theo Redis node và client/app |
| **Ứng dụng phù hợp** | Value nhỏ, rất nóng, đọc lặp trên cùng JVM | Value có cơ hội tái sử dụng trên nhiều instance |

Đây là **xu hướng kiến trúc**, không phải tuyên bố hiệu năng tuyệt đối. Một giá trị Caffeine khổng lồ gây GC vẫn có thể chậm; Redis cùng availability zone với payload nhỏ có thể rất nhanh. Quyết định phải dựa trên **benchmark đại diện**, không lấy một con số latency từ môi trường khác làm SLO của mình.

## 3. Đường đọc: tại sao local hit thường rẻ hơn?

Một cache hit Caffeine điển hình:

```text
HTTP request
  -> Spring Service
  -> Caffeine.get(key)
  -> object đã có trong JVM
  -> trả response
```

Một cache hit Redis điển hình:

```text
HTTP request
  -> Spring Service
  -> Redis client serialize key
  -> socket/network -> Redis server
  -> GET -> network response
  -> deserialize payload thành object
  -> trả response
```

Redis có lợi thế **chia sẻ** nhưng chi phí cố hữu gồm ít nhất một lần trao đổi với cache server. Caffeine không cần network cho hit và có thể giữ trực tiếp object Java, nên thường tiết kiệm CPU serialization và network cho đường đọc nóng.

### Minh họa bằng latency giả định

Cho một loại request:

- Hit Caffeine L1: **0,2 ms**.
- L1 miss, hit Redis L2: **2 ms** tính cả các chặng liên quan.
- Miss cả hai tầng, đọc DB: **50 ms** tính cả cache lookup và truy vấn nguồn.

Giả sử trong 10.000 request có:

- 90% hit L1.
- Trong 10% miss L1, 90% hit L2.
- 10% của miss L1 còn lại đọc DB.

Tỷ lệ theo toàn bộ request là **90% L1**, **9% L2**, **1% DB**:

\[
E[L]\approx0{,}90\times0{,}2
+0{,}09\times2
+0{,}01\times50
=0{,}86\text{ ms}
\]

Đây là **latency trung bình lý tưởng theo giả định**, không phải kết quả benchmark hoặc p99. Khi nguồn bị quá tải, độ trễ miss có thể tăng mạnh; khi có lock, refresh hay retry, phân phối thực tế khác mô hình.

### So với chỉ dùng Redis

Nếu bỏ L1 nhưng duy trì giả định tỷ lệ truy vấn tới DB vẫn là 1% và Redis giải quyết 99% request:

\[
E[L]\approx0{,}99\times2+0{,}01\times50
=2{,}48\text{ ms}
\]

Trong ví dụ này, L1 có thể giảm **latency trung bình** và **số lần GET Redis**. Nhưng giả định “DB miss rate vẫn 1%” cần được kiểm chứng: thêm L1 có thể thay đổi pattern nạp dữ liệu, invalidation và hit rate của L2. Không được coi hai con số là dự báo thực tế nếu chưa đo.

## 4. Đường ghi và invalidation: khác biệt lớn nhất là phạm vi

Giả sử sản phẩm `p-42` có mặt trong Redis và trong Caffeine của 12 API instance.

Một writer thay đổi giá và commit ở PostgreSQL. Lệnh:

```redis
DEL catalog:product:v3:t:A:id:p-42
```

xóa **entry tương ứng tại Redis**, nhưng **không tự xóa 12 entry ở Caffeine**. Những request hit local cache có thể tiếp tục trả giá cũ tới khi TTL hoặc một cơ chế invalidation L1 hoạt động.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant R as Redis
    participant A as API A / Caffeine A
    participant B as API B / Caffeine B
    W->>DB: UPDATE product + COMMIT revision=18
    W->>R: DEL product key
    Note over A,B: L1 vẫn có thể chứa revision=17
    A->>A: Cache hit rev=17
    B->>B: Cache hit rev=17
```

**Một remote shared cache đơn tầng thường đơn giản hóa invalidation:** bạn xóa một key ở Redis, các client đọc Redis tiếp theo sẽ gặp miss. Nhưng ngay cả khi chỉ có Redis, bạn vẫn phải xử lý thời điểm xóa, replica lag, sự kiện thất lạc và stale fill. Redis dùng chung **không tự bảo đảm nhất quán mạnh với PostgreSQL**.

### Khi phối hợp hai tầng

Có thể cân nhắc:

1. **L1 TTL ngắn và L2 invalidation:** đơn giản, nhưng chấp nhận một khoảng stale tại L1.
2. **Fan-out sự kiện invalidation tới mọi instance:** giảm stale nếu thông điệp đến đủ node, nhưng phải xử lý disconnect/reconnect và event mất.
3. **Generation/version check:** entry L1 chỉ được dùng khi còn khớp generation hiện hành; có thêm chi phí đọc metadata/phối hợp.
4. **Bỏ L1 cho dữ liệu nhạy cảm:** chấp nhận một network hop để đơn giản hóa ranh giới nhất quán.
5. **Đọc nguồn có thẩm quyền** cho quyết định cuối cùng: chốt giá, giữ hàng hoặc thu hồi quyền cần cơ chế đúng hơn một cache hit.

Nếu dùng Kafka và mọi instance cùng là consumer trong **một consumer group**, một record thông thường chỉ đến **một member** được gán partition, **không tự broadcast tới mọi instance**. Redis Pub/Sub có thể phát tín hiệu realtime nhưng **không phải hàng đợi bền vững**; node offline có thể bỏ lỡ thông báo. TTL, version hoặc reconciliation vẫn cần theo yêu cầu nghiệp vụ.

## 5. Tính đúng đắn không phụ thuộc cache đặt ở đâu

Một hiểu lầm phổ biến là “Redis có dữ liệu chung nên nhất quán hơn Caffeine”. Redis giúp nhiều instance dùng cùng bản logic, nhưng **giá trị Redis vẫn có thể cũ so với DB**.

Xét:

```text
T0  DB product rev=17; Redis rev=17
T1  Writer commit DB rev=18
T2  Consumer invalidation chưa xử lý kịp
T3  Request GET Redis -> rev=17 (cache hit)
T4  Consumer DEL Redis key
```

Đây là cửa sổ **commit → invalidation**, tồn tại dù không có L1. Thêm Caffeine có thể làm cửa sổ phức tạp hơn vì mỗi node giữ một bản độc lập.

### Race khi xóa cache không đủ

```text
Reader A: đọc DB rev=17, xử lý chậm
Writer:   commit DB rev=18
Consumer: DEL Redis key
Reader A: SET Redis rev=17 sau khi key bị xóa
```

Dữ liệu cũ đã được **nạp lại sau invalidation** (*stale fill*). TTL có thể giới hạn hậu quả nhưng không chặn triệt để race này.

Nếu yêu cầu không ghi lùi:

- Gắn **sourceRevision** với payload.
- Dùng **put-if-newer/CAS nguyên tử** khi ghi Redis.
- Khi key bị xóa mà vẫn cần nhớ phiên bản đã commit, giữ **version floor/tombstone/generation** để từ chối reader cũ.
- Không dùng hai round-trip `GET revision` rồi `SET` như thể đó là CAS; trạng thái có thể đổi giữa hai bước.
- Với Caffeine, có thể dùng thao tác nguyên tử theo key trong một JVM, nhưng không bảo vệ tất cả JVM khác.
- Khi nguồn đọc là read replica, cần kiểm tra revision/replication lag trước khi nạp nếu hợp đồng độ mới đòi hỏi.

**CAS chỉ bảo vệ phiên bản đã biết**, không làm consumer biết ngay mọi commit chưa đến. Với read-after-write nghiêm ngặt, request có thể cần `minRevision` hoặc đọc nguồn thích hợp.

## 6. Quản lý bộ nhớ: phân tán bản sao hay tập trung dung lượng?

### Caffeine nhân bản dữ liệu theo số instance

Giả sử 20 JVM có cùng 5.000 key nóng, mỗi payload trung bình **8 KiB**:

\[
M_{\text{payload,1 JVM}}
=5.000\times8\text{ KiB}
\approx39{,}1\text{ MiB}
\]

\[
M_{\text{payload,20 JVM}}
\approx781{,}3\text{ MiB}
\]

Đây chỉ là **payload danh nghĩa**. Khi giữ object Java, tổng heap thực có thể lớn hơn do references, headers, strings, collections, metadata cache và bản sao tạm. Tăng số instance có thể tăng tổng số bản sao **ngay cả khi tổng traffic không tăng**.

Caffeine vì vậy cần:

- Giới hạn `maximumSize` hoặc `maximumWeight`.
- Đo **heap footprint**, GC pause và số entry.
- Ngưỡng kích thước từng entry; `maximumSize` không đủ nếu size mỗi value khác nhau nhiều.
- Admission control cho key được đọc lại trong cùng JVM.
- TTL/eviction cho dữ liệu lạnh.
- Dự toán khi autoscale/rolling deployment.

### Redis dùng ngân sách riêng, nhưng không miễn phí

Một entry Redis được dùng chung thay vì nhân 20 bản tại mỗi API có thể giảm tổng số bản sao **ở tầng ứng dụng**. Tuy nhiên Redis vẫn tốn:

- Bộ nhớ cho key/value, metadata, allocator và fragmentation.
- CPU xử lý request.
- Băng thông mạng cho GET/SET.
- Bộ nhớ và băng thông replication nếu cấu hình replica.
- Bộ nhớ client cho payload, buffering và deserialize.
- Chi phí node/shard hoặc managed service.

Một Redis Cluster có replication có thể lưu **nhiều bản vật lý** của cùng dữ liệu. Vì vậy, nói “Redis chỉ lưu một bản” chỉ đúng theo nghĩa **một key logic tại primary/namespace**, không phải cam kết cả hạ tầng chỉ có một bản trong RAM.

### So sánh bằng số đo thật

| Số đo | Local Caffeine | Remote Redis |
| --- | --- | --- |
| Chiếm bộ nhớ | Heap/GC ở từng JVM | Redis used memory/fragmentation và replication |
| Vượt ngân sách | Eviction, GC pressure hoặc OOM nếu cấu hình không đúng | Eviction hoặc từ chối một số lệnh ghi theo policy |
| Value lớn | Nhân bản trên mọi instance có thể rất tốn | Network/serialize/Redis memory lớn |
| Key lạnh | Cache pollution ở nhiều JVM | Cache pollution ở vùng chung |
| Autoscale | Có thêm cold cache và bản sao | Có thêm client/QPS, Redis capacity không tự tăng |

## 7. Cache key: một namespace dùng chung có nhiều rủi ro hơn

Với Caffeine chỉ chạy trong một tiến trình, một key sai vẫn có thể trả nhầm dữ liệu. Với Redis dùng chung giữa nhiều service/instance, **phạm vi sai càng dễ lan rộng**.

Ví dụ **không nên dùng**:

```text
product:42
profile:7
search:shoes
```

Vì chưa xác định tenant, version/schema, locale, filter hoặc những chiều ảnh hưởng kết quả. Một cách có cấu trúc:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42:lang:vi
catalog:prod:productView:v3:t:tenant-B:id:p-42:lang:vi
```

Các thành phần:

- **Service/domain:** giảm đụng key giữa ứng dụng.
- **Environment/namespace:** tránh dev/staging/prod vô tình chia dữ liệu.
- **Loại view/schema version:** hỗ trợ rolling deployment và đổi serializer.
- **Tenant hoặc phạm vi chia sẻ dữ liệu:** tránh lẫn dữ liệu giữa khách hàng.
- **ID, locale, filter, pagination:** chỉ đưa các chiều **thực sự ảnh hưởng giá trị**.

Không đưa **token bí mật, email/PII thô** vào key/metric nếu có thể dùng ID nội bộ đã chuẩn hóa. Một key đúng tenant không thay thế authorization: phải kiểm tra quyền ở ranh giới chạy cho mọi request, vì cache hit có thể bỏ qua thân phương thức được `@Cacheable` đánh dấu.

### Local cache có thể dùng cùng kiểu key

Dù một JVM xử lý nhiều tenant, key Caffeine vẫn phải chứa tenant nếu giá trị phụ thuộc tenant. **“Local” không có nghĩa “mỗi user một JVM”**. Các nguyên tắc key đúng giống nhau ở L1 và L2.

## 8. TTL: vì sao hạn tại L1 và L2 không cộng hoặc lấy min đơn giản?

Giả sử:

```text
Redis L2 nhận product rev=17 tại T=0s, TTL=60s
Caffeine L1 có expireAfterWrite=20s
```

Nếu tại T=55s L1 miss và **copy lại rev=17 từ Redis**, Caffeine có thể đặt TTL mới 20 giây. Tại T=70s, **L1 vẫn hit** dù Redis đã hết hạn từ T=60s.

```mermaid
sequenceDiagram
    participant U as Client
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as DB
    Note over L2: T=0: nạp rev17, hết hạn T=60
    U->>L1: T=55: GET
    L1->>L2: L1 miss; GET
    L2-->>L1: rev17
    Note over L1: TTL L1 đặt lại đến T=75
    U->>L1: T=70: GET
    L1-->>U: rev17 nếu không kiểm hard deadline nguồn
```

**Không thể khẳng định độ cũ tối đa bằng `min(TTL_L1, TTL_L2)`**. TTL vật lý tính từ thời điểm ghi ở mỗi tầng, không mặc nhiên tính từ thời điểm nguồn được xác nhận.

### Truyền deadline từ nguồn

Một envelope có thể mang:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "tenantId": "tenant-A",
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

Khi chuyển L2 → L1, giữ nguyên `hardExpiresAt`. L1 chỉ được phục vụ entry **trước deadline** theo policy, có thể đặt TTL vật lý còn lại nhỏ hơn hạn đó để tiết kiệm memory. Chỉ đặt lại `validatedAt` khi có **lần xác minh đủ tin cậy tại nguồn**, không phải khi copy từ Redis.

**Lưu ý:** tuổi từ lần xác minh nguồn khác với sự thật “DB chưa đổi”. Nếu writer commit một phút sau lần xác minh, entry có thể stale ngay lúc đó. Invalidation hoặc revision check vẫn cần nếu nghiệp vụ yêu cầu phản ánh thay đổi nhanh.

## 9. Availability: lỗi của từng kiểu cache dẫn tới điều gì?

### Caffeine local gặp lỗi

Các tình huống:

- Instance restart/deploy: cache mất, instance khởi động với **cold cache**.
- Heap quá đầy: GC tăng, latency p99 cao hoặc out-of-memory.
- Loader/serialization lỗi: request miss, có thể retry và dồn về nguồn.
- Instance bị xóa khi autoscale: bản cache của nó biến mất, nhưng các instance còn lại vẫn có bản riêng.

Ưu điểm là một lỗi cache local thường **gắn với vòng đời instance**. Nhưng nếu code chung hoặc cấu hình mới lỗi, tất cả instance có thể cùng chịu heap/GC pressure.

### Redis remote gặp lỗi

Các tình huống:

- Redis service không phản hồi, kết nối/timeout hoặc DNS/network chập chờn.
- Một node/shard có hot key, dù các node khác còn rảnh.
- Failover có thể thay đổi đường đọc, gây kết nối gián đoạn và tùy cấu hình có khả năng mất write chưa được replication/durable.
- Memory pressure/eviction làm tăng miss.
- Redis replica có độ trễ, một số đường đọc có thể nhận bản chưa bắt kịp primary nếu được cấu hình đọc replica.

**Remote shared cache tạo một phụ thuộc hạ tầng dùng chung.** Khi lỗi, nhiều instance có thể cùng fallback xuống DB, tạo tải đột biến. Không coi Redis là nguồn dữ liệu chính chỉ vì nhiều API dùng nó.

### Chính sách khi cache lỗi

| Loại dữ liệu | Khi cache lỗi | Điều kiện quan trọng |
| --- | --- | --- |
| Product summary hiển thị | Có thể đọc nguồn có giới hạn | Bảo vệ DB bằng timeout, bulkhead, rate limit |
| Báo cáo tham khảo | Có thể phục vụ stale **trong hạn được phép** hoặc trả degraded response | Không gia hạn hạn cứng vô điều kiện |
| Tồn kho tham khảo | Có thể hiện trạng thái “đang cập nhật” | Không dùng cache cũ để quyết định giữ hàng |
| Giá chốt đơn/thanh toán | Phải xác minh bằng nguồn/quote có thẩm quyền | Fail-closed nếu không xác minh được |
| Quyền bị thu hồi ngay | Không dựa vào một local cache cũ vô hạn | Cần đường kiểm tra quyền phù hợp |

**Đừng bật retry vô hạn** khi Redis timeout: với 10.000 request/s, mỗi request retry 3 lần có thể làm bùng nổ kết nối Redis hoặc dồn tiếp xuống DB. Cần timeout tổng, exponential backoff với jitter và chỉ một số tầng chịu trách nhiệm retry.

## 10. Redis replication và Cluster không đồng nghĩa nhất quán mạnh

Một hệ thống Redis có thể dùng:

- **Primary + replica**: phục vụ nhu cầu availability/đọc theo cấu hình. Replication thường là **bất đồng bộ**, nên replica có thể trễ so với primary.
- **Redis Cluster**: phân bố key trên các hash slot/nodes và có cơ chế cluster/failover theo cấu hình.
- **Một Redis node độc lập**: không phân mảnh, vẫn là remote shared cache cho nhiều client.

Những cơ chế này cần cho quy mô và khả dụng, nhưng không tự giải quyết:

- Transaction nguyên tử giữa PostgreSQL và Redis.
- Event invalidation đến chậm hoặc bị mất.
- Reader từ DB replica ghi giá trị cũ sau invalidation.
- Fan-out đến mọi Caffeine instance.
- CAS với sourceRevision khi nhiều writer hoàn tất sai thứ tự.
- Bảo đảm bản cache mới nhất tại mọi node trong mọi thời điểm.

### Hot key trong Redis Cluster

Một hot key thuộc **một hash slot**; thêm shard có thể giảm tải **các key khác**, nhưng không tự trải GET của **chính hot key** ra nhiều primary.

```text
hot:product:p-42 -> slot S -> Redis primary A (12.000 GET/s)
những key khác ---------> Redis primary B, C, D
```

Giải pháp có thể là **Caffeine L1** để giảm request tới Redis, read replica khi consistency cho phép, giảm kích thước payload, CDN cho nội dung công khai hoặc thiết kế các bản copy được quản lý có version/invalidation đúng. Chỉ nhân bản key một cách ngẫu nhiên có thể làm dữ liệu giữa các copy không thống nhất.

## 11. Hot key: local cache thường giúp điều gì?

Với một key được đọc **8.000 lần/giây** trên 20 instance:

```text
Không Caffeine L1:
  Redis xử lý ~8.000 GET/s

Có Caffeine L1, tổng L1 hit=99% trên nhóm request này:
  Redis nhận ~8.000 × (1 - 0,99) = 80 GET/s
```

Đây là phép tính minh họa bỏ qua refresh, invalidation và các đường đọc khác. Nó cho thấy **L1 là công cụ giảm tải Redis hit**.

Nhưng một số chi phí mới xuất hiện:

- 20 bản cache có thể không cùng revision.
- Mỗi instance phải nạp lại sau restart hoặc TTL.
- 20 instance có thể đồng thời chạy refresh nếu không phối hợp.
- Với value lớn, nhân bản lên heap có thể gây GC.
- Nếu cache hit local liên tục và dùng `expireAfterAccess`, value có thể sống rất lâu mà không được xác minh lại nguồn.

**Một hot key nhỏ, ít đổi và cho phép stale có giới hạn** là ứng viên tốt cho L1. **Một hot key chứa trạng thái bắt buộc cập nhật tức thời** cần chính sách consistency mạnh hơn hoặc không nên để ở L1.

## 12. Stampede: local và remote cache bảo vệ được đến đâu?

**Cache stampede** xảy ra khi nhiều request đồng thời cần nạp lại cùng dữ liệu sau miss, expire hoặc invalidation.

### Chỉ dùng local cache

Mỗi instance có thể có single-flight của riêng nó. Với 20 instance, nếu cùng key miss, vẫn có thể có **20 lần tải nguồn**, dù mỗi JVM gộp được hàng trăm request nội bộ.

### Chỉ dùng Redis

Mọi instance cùng thấy một key miss có thể **đồng thời truy vấn DB**, nếu không có phối hợp. Việc Redis được chia sẻ **không tự tạo single-flight** cho cache-aside.

### Nhiều tầng

L1 giảm số request phải tới L2. L2 giúp chia sẻ value sau khi nạp. Nhưng khi cả hai tầng miss, nhiều loader vẫn có thể cạnh tranh.

```mermaid
flowchart TD
    A[Request tới API] --> B{Caffeine L1 hit?}
    B -->|Có| R[Trả kết quả]
    B -->|Không| C{Redis L2 hit?}
    C -->|Có| D[Cân nhắc nạp L1]
    D --> R
    C -->|Không| E[Single-flight / giới hạn nạp]
    E --> F[Đọc nguồn có thẩm quyền]
    F --> G[Version-aware cache put]
    G --> R
```

Biện pháp có thể phối hợp:

1. **Caffeine `cache.get(key, loader)`** gộp tải cùng key trong một instance.
2. **Spring `@Cacheable(sync=true)`** khi provider hỗ trợ, nhưng phạm vi đồng bộ **không mặc nhiên toàn cụm**.
3. **Distributed lock/coordinator** nếu lượt tải cùng key thực sự đắt và cần giảm giữa instance.
4. **Refresh-ahead/soft TTL** cho key nóng; có hard expiration và source revision.
5. **TTL jitter** để nhiều key không hết hạn cùng thời điểm.
6. **Bulkhead/rate limit** bảo vệ nguồn khi Redis không hoạt động hoặc lượng miss tăng bất thường.

Một lock phân tán có thể **hết hạn trước khi loader hoàn tất**. Worker cũ vẫn có thể ghi dữ liệu cũ sau worker mới. Nếu phải bảo đảm thứ tự, cần **fencing hoặc CAS với revision nguồn**, không dựa duy nhất vào việc từng giữ lock.

## 13. Ví dụ Caffeine cache trong Spring Boot

Một service dùng Caffeine làm cache local có thể cấu hình:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
class LocalCacheConfig {
    @Bean
    CacheManager localCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager("productSummaryL1");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats());
        return manager;
    }
}
```

Và một method:

```java
@Service
class ProductSummaryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "localCacheManager",
        cacheNames = "productSummaryL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductSummary read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductSummary::from)
            .orElse(null);
    }
}
```

**Đây là khung minh họa**: cần import, constructor/repository và security của dự án. Method được cache có thể **bỏ qua thân method khi hit**; quyền của người gọi phải được kiểm tra ở **lớp luôn chạy trước cache access**. Key gồm tenant để tránh lẫn dữ liệu, nhưng có thể cần thêm locale/role/version nếu kết quả phụ thuộc chúng.

Một hạn chế kiến trúc: mỗi JVM có `productSummaryL1` riêng. Lệnh `cacheManager.getCache(...).evict(key)` ở **instance A** không tự xóa ở B, C.

### `maximumSize` và `maximumWeight`

`maximumSize(10_000)` giới hạn **số mục** chứ không giới hạn bytes. Nếu mỗi mục từ 2 KiB đến 4 MiB, cần cân nhắc `maximumWeight` với hàm `weigher` ước lượng heap và một kiểm tra **trần từng entry** trước khi nạp.

Không giả định byte JSON chính xác là heap Java. Đo memory/GC và admission rejection thực tế.

## 14. Ví dụ cấu hình Redis với Spring Cache

Spring Data Redis thường cấu hình TTL qua `RedisCacheConfiguration` và `RedisCacheManager`:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class SharedCacheConfig {
    @Bean
    CacheManager redisCacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration productConfig =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .withInitialCacheConfigurations(
                Map.of("productSummaryL2", productConfig))
            .build();
    }
}
```

Đường đọc tương ứng:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productSummaryL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    unless = "#result == null"
)
public ProductSummary readShared(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndId(tenantId, productId)
        .map(ProductSummary::from)
        .orElse(null);
}
```

Các ví dụ thể hiện hai lựa chọn **riêng biệt**: method Caffeine cache và method Redis cache. Chúng **chưa phải** một cache hai tầng thực sự. Cần chú ý:

- TTL áp dụng theo cache region/provider; `@Cacheable` không tự có thuộc tính TTL tiêu chuẩn cho từng call.
- Serialization ở Redis phải được thiết kế và tương thích qua rolling deployment. Không coi mặc định serializer phù hợp cho mọi dữ liệu.
- Redis `SET` không kèm tùy chọn TTL có thể làm mất hạn cũ; mọi đường ghi cache phải đặt deadline thống nhất.
- Cần phân biệt lỗi Redis với kết quả nguồn `NOT_FOUND`; timeout không được biến thành “không tồn tại”.
- Nếu giá trị có thể bị tải đồng thời, `@Cacheable` không tự áp CAS với sourceRevision.

### `CompositeCacheManager` có tự tạo L1 → L2 không?

**Không.** Một `CompositeCacheManager` có thể tìm một cache theo thứ tự manager và trả về cache thích hợp, nhưng **không tự định nghĩa** luồng “miss Caffeine → thử Redis → nếu hit thì promote lên Caffeine → cuối cùng đọc DB” kèm TTL, admission, invalidation và version guard.

Để có behavior hai tầng đúng, dùng **adapter điều phối rõ ràng** hoặc một cache provider đã hỗ trợ tiering với semantics mà hệ thống kiểm tra được. Đừng chỉ cấu hình hai manager rồi cho rằng chúng tự ghép tầng.

## 15. Thiết kế adapter L1 + L2 có kiểm soát

Một hợp đồng có thể định nghĩa:

```java
public record ProductKey(UUID tenantId, UUID productId) {}

public record Versioned<T>(
    long sourceRevision,
    java.time.Instant hardExpiresAt,
    T value
) {}

public interface TieredProductCache {
    Optional<Versioned<ProductSummary>> readL1(ProductKey key);
    Optional<Versioned<ProductSummary>> readL2(ProductKey key);

    void putL1IfFresh(ProductKey key, Versioned<ProductSummary> candidate);
    void putL2IfFresh(ProductKey key, Versioned<ProductSummary> candidate);

    void invalidateAfterCommit(ProductKey key, long committedRevision);
}
```

Đường đọc logic:

```text
readProduct(actor, tenant, productId):
    authorize(actor, tenant, productId)
    key = ProductKey(tenant, productId)

    local = cache.readL1(key)
    if local != null and freshnessPolicy.usable(local):
        return local.value

    shared = cache.readL2(key)
    if shared != null and freshnessPolicy.usable(shared):
        if admissionPolicy.allowL1(shared):
            cache.putL1IfFresh(key, shared)
        return shared.value

    # Có single-flight/giới hạn nguồn tại nhánh này nếu cần
    loaded = authoritativeSource.loadVersioned(key)

    if admissionPolicy.allowL2(loaded):
        cache.putL2IfFresh(key, loaded)
    if admissionPolicy.allowL1(loaded):
        cache.putL1IfFresh(key, loaded)

    return loaded.value
```

Đây là **pseudocode**, không phải một triển khai đầy đủ của Spring. Trong code thực tế, cần xử lý rõ:

- L1 và L2 có **TTL, giới hạn bytes và chính sách admission khác nhau**.
- Từ L2 lên L1 **không reset `hardExpiresAt` nguồn**.
- `putIfFresh` so revision/generation atomically phù hợp, không ghi lùi.
- Nếu cache hit nhưng **không đáp ứng `minRevision`** do client cần read-after-write, không trả như giá trị hợp lệ.
- Khi một load cũ bị từ chối ghi cache, response cũng cần kiểm tra freshness nếu yêu cầu.
- Negative result có sentinel và TTL riêng, không trộn với timeout/lỗi.
- Khi Redis lỗi, phải có timeout và fallback giới hạn tải DB.
- Khi nhiều instance cùng miss, có single-flight hoặc coordination nếu nguồn đắt.
- Xử lý **invalidation sau commit cho mọi tầng và các key dẫn xuất**.

**Không cần nạp mọi value L2 lên L1.** L1 nên ưu tiên value nhỏ và được truy cập lặp ở **cùng instance**; L2 có thể phục vụ nhiều value lớn hơn hoặc ít nóng tại từng instance.

## 16. Chọn kiến trúc theo tải và kích thước

Để quyết định, hãy dùng **độ nóng cục bộ**, **độ nóng toàn cụm**, **size** và **miss cost**.

| Dữ liệu | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| Thông tin cấu hình nhỏ, cực nóng, không đổi thường xuyên | Caffeine L1; thêm L2 nếu chia sẻ/cold start có ích | Tránh network GET lặp |
| Catalog summary nhỏ, 20 instance đọc nhiều | L1 + L2 | L1 giảm Redis QPS, L2 giảm DB load giữa instance |
| Chi tiết sản phẩm 100 KiB, đọc vừa | Redis L2; L1 chọn lọc | Không nhân nhiều bản lớn lên heap |
| Báo cáo 20 MiB hiếm đọc | Object storage/snapshot, cache metadata | Tránh Redis/network/GC cho blob |
| Dữ liệu cá nhân hóa theo user, quyền đổi nhanh | Cẩn trọng hoặc không cache; key/version/authorization chặt | Tránh lộ dữ liệu và stale quyền |
| Giá/tồn kho khi chốt giao dịch | Nguồn có thẩm quyền cho quyết định cuối | Cache chỉ là hint nếu cho phép |
| Một key công khai 20.000 GET/s | L1 hoặc CDN/edge phù hợp | Tránh hot Redis shard |
| Đọc rất ít, DB query rẻ | Không cache | Giảm vận hành và cache pollution |

**Không có ngưỡng cố định kiểu “mọi value dưới 64 KiB phải dùng Caffeine”.** Một instance ít RAM có thể không thích hợp; một hệ thống dùng Redis trong cùng data center với budget lớn có thể chọn phương án khác.

### Tổng QPS không nói hết

Giả sử endpoint 5.000 req/s nhưng mỗi lần đọc một key mới: local cache có thể có hit rate rất thấp. Ngược lại, 500 req/s tập trung vào một key có thể được L1 phục vụ gần như toàn bộ. **Đo phân phối theo key và từng instance** trước khi bổ sung tầng.

## 17. Tính ngân sách tải và bộ nhớ trước khi chọn

Một mô hình đơn giản:

\[
Q_{\text{Redis}} = Q_{\text{request}}\times(1-H_{L1})
\]

\[
Q_{\text{source}} \approx Q_{\text{Redis}}\times(1-H_{L2\mid L1miss})
\]

Ở đây, \(H_{L2\mid L1miss}\) là tỷ lệ hit L2 **trong những request miss L1**, không phải tỷ lệ hit toàn bộ request. Công thức nguồn giả định mỗi miss L2 dẫn đến một load và bỏ qua refresh/background/batch/retry.

Ví dụ \(Q_{\text{request}}=10.000\) req/s, \(H_{L1}=90\%\), \(H_{L2\mid L1miss}=90\%\):

```text
Redis request ≈ 10.000 × 10% = 1.000/s
DB source load ≈ 1.000 × 10% = 100/s
Tổng hit trước nguồn ≈ 99%
```

**Bộ nhớ**:

\[
M_{\text{L1 cluster}}
\approx N_{\text{instances}}\times
N_{\text{entries/instance}}\times
\overline{S_{\text{heap}}}
\]

Đây là xấp xỉ nếu mỗi instance giữ số mục và kích thước trung bình tương tự; nó không tính GC, metadata hoặc peak memory. Redis cần tính riêng **value serialized + key + overhead + replication**.

### Bài toán ngân sách khi autoscale

Nếu Caffeine L1 dùng 50 MiB/instance:

| Số instance | Ngân sách L1 payload giả định |
| ---: | ---: |
| 4 | 200 MiB |
| 12 | 600 MiB |
| 24 | 1.200 MiB |
| 48 | 2.400 MiB |

Nhưng nếu traffic cố định, khi tăng instance **lượt đọc/key trên mỗi instance có thể giảm**, khiến L1 có ít cơ hội tái sử dụng hơn. Autoscale không chỉ nhân memory; nó còn thay đổi hit rate và số lần cold load/refresh. Chỉ số cần so là **tổng chi phí và latency sau scale**, không chỉ dung lượng từng node.

## 18. Dữ liệu âm, dữ liệu lớn và rủi ro cache pollution

### Negative caching

Cache `NOT_FOUND` có thể giảm truy vấn DB cho ID sai được hỏi nhiều lần. Nhưng:

- Phân biệt `NOT_FOUND` thật với `FORBIDDEN`, timeout, lỗi backend.
- TTL ngắn/hợp đồng rõ; sau `CREATE` phải invalidation nếu dấu âm có thể còn sống.
- Không nhân hàng triệu negative entries cho các ID random vào mọi JVM.
- Tách key theo tenant và quyền nếu kết quả phụ thuộc phạm vi.
- Một request cũ có thể fill dấu âm sau khi bản ghi mới đã được commit; cần chấp nhận stale ngắn hoặc version/generation khi yêu cầu.

### Oversized values

Với value 2 MiB:

- Đưa vào Caffeine của 30 JVM có thể tốn trên 60 MiB payload cho **một key**, chưa tính heap.
- Đọc Redis trả 2 MiB mỗi lần có thể tốn network/CPU dù hit rate 100%.
- Việc nén giúp giảm byte lưu/truyền nhưng cần tính CPU giải nén và trần kích thước sau giải nén.

Nên xét **projection, pagination, snapshot/object storage, cache metadata**, thay vì cố buộc blob vào mọi tầng.

### Admission khác eviction

- **Admission:** có nên đưa value vào cache?
- **Eviction:** khi gần hết ngân sách, mục nào bị loại?
- **Expiration:** sau thời hạn nào entry không còn được dùng?
- **Invalidation:** khi nguồn đổi, giá trị nào phải mất hiệu lực?

Không dùng **TTL ngắn** làm giải pháp duy nhất cho một key quá lớn: value 20 MiB vẫn có thể gây áp lực heap/network **trong vài giây còn hạn**.

## 19. Bảo mật và phân quyền trên đường cache hit

Với Spring `@Cacheable`, method body có thể **không chạy khi cache hit**. Nếu authorization chỉ nằm bên trong method được cache, một lần hit có thể bỏ qua kiểm tra quyền.

Bảo vệ bằng cách:

1. Xác thực và kiểm tra quyền tại ranh giới chạy **trước lời gọi cache**.
2. Đưa tenant và các chiều thật sự ảnh hưởng kết quả vào cache key.
3. Đừng dùng một key global để lưu dữ liệu cá nhân hóa.
4. Khi quyền thay đổi, xử lý invalidation/version theo yêu cầu an toàn.
5. Với Redis, cấu hình ACL, TLS/kênh mạng, namespace và quyền truy cập theo môi trường phù hợp.
6. Không log token, payload nhạy cảm hoặc key chứa PII trong telemetry thường trực.
7. Không cho rằng Caffeine trong JVM “an toàn vì cục bộ”: nhiều request/người dùng vẫn chia sẻ cùng tiến trình.

Khi quyền cần bị thu hồi ngay, **không dựa riêng vào một bản cache có TTL chưa hết**. Tầng thực thi chính sách phải có mức nhất quán tương ứng với rủi ro.

## 20. Quan sát hiệu quả thực tế

Một bài benchmark đáng tin cần đo **toàn hệ thống**, không chỉ latency của lệnh `GET` riêng lẻ.

| Chỉ số | Cache local Caffeine | Cache remote Redis | Vì sao cần |
| --- | --- | --- | --- |
| **Hit/miss** | Theo instance/cache region | Theo application region và Redis | Thấy reuse thực tế |
| **Latency GET** | Cache lookup và loader | Client GET, server latency, deserialize | Tách network và CPU |
| **p95/p99 API latency** | Có | Có | Người dùng chịu phân phối cuối |
| **DB QPS và p99 query** | Có | Có | Cache thực sự giảm tải nguồn? |
| **Memory/GC** | Heap, GC pause, entry weight | Used memory, fragmentation, eviction | So chi phí dung lượng |
| **Network bytes** | Đường nội bộ không có Redis GET khi hit | Redis GET/SET bandwidth | Phát hiện payload/hot key |
| **CPU** | CPU API / serialization | CPU Redis và API | Cache hit không miễn phí |
| **Cold cache/hit after deploy** | Từng JVM restart | L2 vẫn có thể tồn tại qua API deploy | Biết ảnh hưởng rolling deploy |
| **Invalidation lag** | Thời điểm từng L1 được xóa | Commit → L2 invalidation | Đo phạm vi và độ trễ |
| **Stale-read/version gap** | Revision L1 vs nguồn | Revision L2 vs nguồn | Chứng minh độ mới |
| **Source loads after miss** | Theo instance | Tổng toàn cụm | Phát hiện stampede |
| **Timeout/degrade rate** | Lỗi loader/heap | Lỗi network/cache/failover | Thiết kế fallback |

**Không tạo metric label theo mọi `tenantId`, `productId` hoặc raw key** vì cardinality có thể tăng không kiểm soát. Dùng cache region, instance/shard, top-K sampling theo cửa sổ ngắn và tracing có kiểm soát.

### Đừng suy luận sai từ một chỉ số

- **Caffeine hit rate 99%** không bảo đảm dữ liệu đúng phiên bản.
- **Redis hit rate cao** không bảo đảm network/CPU còn dư.
- **DB QPS giảm** không bảo đảm p99 API giảm nếu heap GC tăng.
- **Redis memory thấp** không chứng minh cache thành công: có thể mọi value bị bypass rồi DB quá tải.
- **Thêm node Redis** không tự giải quyết một hot key thuộc cùng slot.
- **TTL nhỏ** không bảo đảm không có stale fill hoặc replica lag.

## 21. Quy trình lựa chọn và triển khai

### Bước 1 — hiểu dữ liệu

Với từng cache region:

- Kích thước serialized và ước lượng heap p50/p95/p99/max.
- Tần suất đọc/key tại từng instance và toàn cụm.
- Chi phí nạp lại từ nguồn, mức burst và refresh.
- Tần suất thay đổi, invalidation fan-out và freshness SLO.
- Tenant/actor scope và điều kiện authorization.
- Nguồn có thẩm quyền và tình huống failover.

### Bước 2 — chọn thiết kế khởi đầu đơn giản nhất đáp ứng yêu cầu

1. **Caffeine local** khi dữ liệu nhỏ, rất nóng tại mỗi JVM, không cần chia sẻ xuyên instance và invalidation chấp nhận được.
2. **Redis shared** khi reuse xuyên nhiều instance quan trọng, cần một namespace chung hoặc không muốn nhân toàn bộ hot set lên heap.
3. **L1 + L2** khi cần vừa giảm Redis QPS vừa giảm DB QPS, có nguồn lực triển khai/kiểm thử coherence.
4. **Không cache/đọc nguồn** khi tính đúng đắn hoặc mức tái sử dụng không biện minh cho cache.
5. **Object storage/CDN** với nội dung lớn/tĩnh/công khai hoặc đã thiết kế quyền và invalidation phù hợp.

### Bước 3 — thiết lập ranh giới an toàn

- Cache key đúng tenant, view và schema.
- TTL cùng hard deadline khi nhiều tầng.
- Budget bộ nhớ và admission theo kích thước.
- Invalidation sau commit, TTL fallback và cơ chế xử lý event mất.
- Single-flight/giới hạn nguồn khi miss nhiều instance.
- Timeout, rate limit và rollback.
- Version/CAS khi yêu cầu không ghi lùi hoặc read-after-write.

### Bước 4 — canary và đo

So sánh trong traffic đại diện:

```text
A. Không cache
B. Chỉ Caffeine
C. Chỉ Redis
D. Caffeine L1 + Redis L2
```

**Giữ nhất quán** workload, key schema, nguồn, freshness contract và thời gian quan sát. Cần tính thời gian **warm-up**, thời gian sau deploy, giờ cao điểm và tỷ lệ key lạnh. Nếu hai nhóm canary ghi cùng namespace Redis nhưng khác TTL/serializer, kết quả có thể **nhiễu hoặc lỗi giải mã**; tách namespace hoặc phối hợp version khi thử nghiệm.

### Bước 5 — chọn theo SLO chứ không chọn theo thói quen

Một phương án chỉ đạt p50 tốt hơn nhưng tăng p99, memory hoặc stale-read có thể **kém hơn**. Chọn thiết kế đạt **tính đúng đắn/freshness và giới hạn tài nguyên** trước; trong các thiết kế đạt điều kiện, tối ưu latency và chi phí.

## 22. Các lỗi thường gặp khi chuyển từ local sang shared cache

1. **Tin rằng Redis tự đảm bảo dữ liệu mới nhất.** Redis dùng chung không tự đồng bộ với transaction DB.
2. **Bỏ qua network trong thiết kế.** Một giá trị vài KiB rất nóng có thể tạo tải GET Redis lớn.
3. **Giữ nguyên serializer không phù hợp.** DTO mới có thể không tương thích payload Redis còn sót từ phiên bản cũ.
4. **Dùng key thiếu tenant/locale/role.** Cache dùng chung có thể trả sai dữ liệu và gây rò rỉ.
5. **Gọi `SET` không TTL ở một nhánh ghi.** Redis key có thể mất hạn và sống lâu ngoài dự kiến.
6. **Cho rằng Redis remote luôn làm giảm tổng RAM.** Replication, key overhead và các bản sao client vẫn tốn memory.
7. **Dùng một `CompositeCacheManager` rồi tin là có multi-level cache.** Chưa có fallback/promote/invalidation đúng.
8. **Xóa Redis rồi quên L1.** Những instance có Caffeine vẫn giữ bản cũ.
9. **Dùng `@Cacheable(sync=true)` như distributed lock.** Phạm vi đồng bộ phải xác minh với provider.
10. **Dùng cache làm nơi lưu dữ liệu nghiệp vụ duy nhất.** Eviction, TTL, restart hoặc failover có thể làm mất dữ liệu cache.
11. **Không hạn chế fallback xuống DB khi Redis hỏng.** Cache outage dễ thành DB outage.
12. **Không đo dữ liệu cũ.** Hit rate cao không nói về revision hoặc commit-to-visible lag.

## 23. Ma trận kiểm thử local, remote và nhiều tầng

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai instance đọc cùng key lần đầu | Caffeine có thể miss riêng; Redis có thể giúp reuse qua instance |
| L1 hit 99% với hot key nhỏ | Redis GET giảm rõ; latency API được đo |
| L1 giữ value lớn trên 30 instance | Heap/GC vẫn trong budget hoặc admission từ chối |
| API instance restart | Caffeine cold; Redis vẫn có thể phục vụ nếu còn dữ liệu hợp lệ |
| Redis restart/outage | Có timeout, rate limit/bulkhead và fallback phù hợp |
| Redis failover/replica lag | Không mặc định mọi write đã được giữ hoặc mọi replica đã có bản mới |
| Writer commit rồi xóa L2 | L1 không phục vụ vượt freshness SLO |
| Request cũ ghi cache sau invalidation | Version floor/CAS chặn khi policy yêu cầu |
| L1 nạp giá trị L2 gần hết hạn | Không reset hard deadline nguồn |
| Redis key bị eviction trước TTL | Miss được xử lý đúng, không coi là `NOT_FOUND` |
| 20 instance cùng miss hot key | Đo số lần load nguồn; có single-flight/backpressure |
| Một key nóng trên Redis Cluster | Không giả định thêm shard tự chia tải key |
| Negative cache sau `CREATE` | Dấu `NOT_FOUND` hết hiệu lực theo policy |
| User/tenant đổi quyền khi cache còn hạn | Authorization vẫn chạy trước cache hit |
| Thay serializer qua rolling deploy | Key version/schema tránh giải mã sai |
| Spring chỉ cấu hình hai CacheManager | Không mặc định tự tạo L1→L2 |
| Cache hit nhưng DB revision mới hơn | Phát hiện stale-read qua đối chiếu/version sample |
| Workload toàn key lạnh | Local cache không gây cache pollution vượt lợi ích |
| Redis nhận value quá lớn | Admission theo serialized bytes bảo vệ memory/network |
| Autoscale từ 12 lên 24 JVM | Tính lại memory L1, cold loads, refresh và Redis QPS |

Các race nên được **ép bằng latch/barrier**: tạm dừng reader cũ trước khi ghi cache, commit bản mới và invalidate, sau đó cho reader cũ chạy tiếp. Đừng chỉ test một chuỗi GET/SET tuần tự và suy ra hệ thống an toàn khi nhiều instance.

## 24. Bài tập thực hành: chọn Caffeine, Redis hay cả hai

Một dịch vụ có **16 API instance**, PostgreSQL là nguồn có thẩm quyền. Traffic 12.000 request/giây, chia thành:

```text
Nhóm A — ProductCard
  8.000 req/s, tập trung vào 500 sản phẩm
  4 KiB/value
  DB miss cost = 40 ms
  Có thay đổi vài lần/giờ

Nhóm B — ProductDetails
  3.000 req/s, phân tán trên 30.000 sản phẩm
  100 KiB/value
  DB miss cost = 120 ms
  Cập nhật theo sự kiện

Nhóm C — ExportReport
  1.000 req/s, yêu cầu phân tán trên nhiều report
  8 MiB/value
  Tạo từ nguồn mất 2 giây/report
  Một report ít được xem lại trên cùng instance

Giới hạn:
  Heap budget dành cho Caffeine L1: 128 MiB/instance
  Redis L2 budget: 4 GiB cho cache ứng dụng
  Freshness SLO: hiển thị thay đổi trong 10 giây với nhóm A/B
  Chốt giá phải xác minh tại nguồn
```

### Câu hỏi

1. **Nhóm A:** có phù hợp L1 + L2 không? Vì sao?
2. Nếu 500 key nhóm A đều được giữ trên mỗi JVM, payload **mỗi instance** và **toàn cụm** khoảng bao nhiêu, chưa tính heap overhead?
3. Nếu đạt 98% L1 hit trên nhóm A, Redis sẽ nhận khoảng bao nhiêu GET/s từ nhóm đó?
4. **Nhóm B:** nếu mỗi JVM cố giữ toàn bộ 30.000 value × 100 KiB, payload mỗi JVM vượt 128 MiB bao nhiêu lần? Vì sao L2/admission chọn lọc phù hợp hơn?
5. **Nhóm C:** vì sao chỉ bỏ cache mà không có snapshot/object storage hoặc coalescing cũng có thể gây DB quá tải?
6. Chọn cách phối hợp invalidation cho L1/L2 để A/B thấy thay đổi trong 10 giây. Chỉ xóa Redis có đủ không?
7. Nếu một reader rev 17 ghi lại sau khi writer commit rev 18 và consumer đã xóa key, xử lý bằng gì?
8. Khi Redis outage, tính cách bảo vệ DB không để 12.000 request/s đều tràn xuống nguồn.
9. Khi autoscale từ 16 lên 32 instance, các yếu tố memory L1, local hit rate và distributed refresh có thể đổi thế nào?
10. Những chỉ số nào phải so ở canary “chỉ Redis” và “L1 + L2” để chứng minh hiệu quả mà không đánh đổi tính đúng đắn?

### Gợi ý tính toán

**Nhóm A:**

\[
500\times4\text{ KiB}=2.000\text{ KiB}
\approx1{,}95\text{ MiB/JVM}
\]

Trên 16 JVM: khoảng **31,25 MiB payload** chưa gồm object/key/metadata. Nếu L1 hit 98% trên 8.000 req/s:

\[
Q_{\text{Redis,A}}\approx8.000\times0{,}02=160\text{ GET/s}
\]

Con số này giả định các request đi qua L1, không tính refresh và những đường khác.

**Nhóm B:**

\[
30.000\times100\text{ KiB}
=3.000.000\text{ KiB}
\approx2.929{,}7\text{ MiB/JVM}
\]

So với 128 MiB, payload danh nghĩa đã hơn **22 lần** budget, chưa tính heap overhead. Không nên nạp toàn bộ nhóm B vào mỗi Caffeine. Cần admission theo độ nóng hoặc dùng Redis với TTL/dung lượng phù hợp.

**Nhóm C:** với 1.000 req/s và mỗi lần tạo report 2 giây, nếu mọi yêu cầu đều tự tính, số công việc song song có thể rất lớn. Một giải pháp là tạo **snapshot có revision**, lưu object storage, chỉ cache metadata và quyền truy cập phù hợp; đồng thời dùng single-flight/idempotency cho quá trình tạo.

**Độ mới:** invalidate Redis sau commit, nhưng L1 cần TTL/epoch/event fan-out hoặc version check. Để đạt 10 giây commit-to-visible cần đo lag end-to-end, không chỉ cấu hình TTL 10 giây. Với giao dịch cuối cùng, luôn kiểm tra giá ở nguồn hoặc quote có thẩm quyền.

### Checklist kiến trúc

- [ ] Xác định mục tiêu: giảm DB QPS, giảm Redis QPS hay giảm latency API.
- [ ] Đo kích thước value, độ nóng trên từng JVM và toàn cụm, chi phí miss.
- [ ] Phân biệt Caffeine local, Redis shared và Redis Cluster thật sự.
- [ ] Chọn L1/L2 dựa trên reuse, memory budget và freshness, không chỉ theo thói quen.
- [ ] Có TTL, eviction/admission và giới hạn kích thước riêng theo tầng.
- [ ] Cache key đúng tenant, schema, environment và các chiều ảnh hưởng kết quả.
- [ ] Không nhầm network/shared cache với bảo đảm nhất quán DB.
- [ ] Invalidation sau commit bao phủ mọi bản sao L1/L2 hoặc có freshness policy bù.
- [ ] Không reset hard deadline khi copy L2 lên L1.
- [ ] Có cơ chế xử lý stale fill, source revision và read replica lag khi cần.
- [ ] Có single-flight/backpressure khi nhiều instance đồng thời miss.
- [ ] Có degrade mode khi Redis lỗi để bảo vệ nguồn dữ liệu.
- [ ] Đã kiểm thử multi-instance, autoscale, restart, failover và rolling deploy.
- [ ] Đo hit/miss từng tầng, DB/Redis QPS, p95/p99, heap/GC và stale-read lag.

## Kết luận

**Cache trong tiến trình và cache từ xa dùng chung giải quyết hai mặt khác nhau của bài toán tối ưu đọc.** Caffeine thường phù hợp với **giá trị nhỏ, nóng, được dùng lặp lại trong cùng JVM**, giúp tránh round-trip Redis và giảm latency. Redis phù hợp khi **nhiều instance cần chia sẻ dữ liệu đã được cache**, giảm số lần đọc nguồn và chuyển ngân sách memory ra khỏi heap ứng dụng. Đổi lại, Redis có chi phí network, serialization và hạ tầng; Caffeine có chi phí bản sao, GC và invalidation giữa node.

Khi kết hợp **Caffeine L1 + Redis L2**, phải thiết kế rõ đường lookup, admission, TTL, hard deadline, invalidation, version guard và bảo vệ nguồn lúc cả hai tầng miss. Không xem một hệ thống Redis dùng chung là đồng nghĩa với dữ liệu đúng nhất, hoặc hai CacheManager của Spring là tự động tạo cache nhiều tầng. Chọn phương án đạt **SLO về độ mới, tính đúng đắn và dung lượng**, rồi đo **latency p95/p99, Redis GET, DB QPS, bộ nhớ/GC và commit-to-visible** để chứng minh hiệu quả.
