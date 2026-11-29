# Độ bền dữ liệu, chính sách loại bỏ khóa và giới hạn bộ nhớ của Redis

Redis lưu dữ liệu chủ yếu trong RAM để phục vụ đọc và ghi có độ trễ thấp. Với ứng dụng RAG dùng Spring AI `RedisVectorStore`, Redis giữ nội dung document, metadata và embedding, đồng thời duy trì chỉ mục tìm kiếm vector bằng Redis Search. Vì vậy, cần thiết kế ba cơ chế vận hành cùng nhau: **persistence** để khôi phục dữ liệu sau sự cố, **eviction policy** để quyết định hành vi khi bộ nhớ đạt giới hạn và **memory sizing** để tránh mất dữ liệu hoặc làm ingestion thất bại khi Redis hết chỗ.

Một cấu hình Redis phù hợp cho cache có thể không phù hợp cho vector store. Cache thường có thể tái tạo từ nguồn khác nên việc loại bỏ khóa là chấp nhận được. Embedding và metadata trong vector store có thể là dữ liệu cần giữ lâu dài; nếu Redis tự loại bỏ các khóa chứa document, các tài liệu đó sẽ không còn xuất hiện trong kết quả tìm kiếm. Do đó, phải xác định rõ Redis đang giữ dữ liệu có thể tái tạo hay đang là kho dữ liệu mà ứng dụng cần bảo toàn.

## 1. RedisVectorStore lưu những gì trong Redis?

Spring AI `RedisVectorStore` sử dụng Redis Search để lưu và truy xuất embedding. Theo tài liệu Spring AI 2.1.0, dữ liệu document được lưu dưới dạng Redis JSON document theo key prefix và được lập chỉ mục bằng Redis Search. Chỉ mục hỗ trợ vector similarity search, range search và full-text search trên các trường được khai báo.

Các thành phần chính gồm:

- **Document content:** nội dung chunk được đưa vào context của RAG.
- **Metadata:** thuộc tính như `source_id`, `tenant_id`, `language`, `document_version` và các trường dùng cho filter.
- **Embedding vector:** mảng số được tạo bởi `EmbeddingModel`.
- **Search index:** cấu trúc chỉ mục vector và metadata để thực hiện KNN hoặc tìm kiếm văn bản.

Một cấu hình Spring AI 2.1.0 minh họa:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      username: default
      password: ${REDIS_PASSWORD}
  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: embedding:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
```

Các giá trị mặc định quan trọng của `RedisVectorStore` trong Spring AI 2.1.0:

| Thuộc tính | Mặc định | Ý nghĩa |
|---|---|---|
| `initialize-schema` | `false` | Có tạo schema/index cần thiết khi khởi động hay không |
| `index-name` | `spring-ai-index` | Tên Redis Search index |
| `prefix` | `embedding:` | Prefix của key chứa document |
| `dimensions` | Lấy từ index hoặc `EmbeddingModel` nếu không cấu hình | Số chiều vector |
| `distance-metric` | `COSINE` | Metric tìm kiếm vector |
| `vector-algorithm` | `HNSW` | Thuật toán index vector |

Spring AI yêu cầu Redis Stack hoặc một triển khai Redis tương thích có Redis Search/Query và Redis JSON. `initialize-schema` mặc định là `false`; nếu bật `true`, adapter có thể tạo index schema. Trong production, cần quyết định rõ schema được quản lý bởi ứng dụng hay migration/hạ tầng, tránh để nhiều instance khởi động đồng thời tự tạo hoặc thay đổi index ngoài kế hoạch.

Điểm quan trọng: `initialize-schema` chỉ liên quan đến schema/index của `RedisVectorStore`. Nó không bật RDB, AOF, backup, giới hạn bộ nhớ hoặc chính sách eviction của Redis server. Các cơ chế đó được cấu hình ở tầng Redis hoặc dịch vụ Redis được quản lý.

## 2. Persistence: khôi phục dữ liệu sau khi Redis khởi động lại

Redis có thể giữ dữ liệu trong RAM mà không ghi xuống đĩa. Nếu server khởi động lại và không có persistence, dữ liệu trong bộ nhớ sẽ mất. Redis Open Source cung cấp hai cơ chế persistence chính là RDB và AOF; có thể dùng riêng từng cơ chế, kết hợp cả hai hoặc tắt persistence.

### 2.1. RDB snapshot

RDB tạo bản snapshot tại một thời điểm. Redis ghi trạng thái dataset vào file `.rdb`, thường bằng tiến trình con được tạo qua `fork()` để giảm công việc I/O ở tiến trình phục vụ request.

Ví dụ cấu hình snapshot trong `redis.conf`:

```conf
# Tạo snapshot nếu có ít nhất 1 thay đổi trong 3600 giây
# hoặc 100 thay đổi trong 300 giây
# hoặc 10000 thay đổi trong 60 giây.
save 3600 1 300 100 60 10000
```

Ưu điểm:

- File snapshot gọn, thuận tiện sao lưu và chuyển sang môi trường khác.
- Phù hợp tạo backup theo mốc thời gian.
- Thường khởi động lại nhanh hơn AOF với dataset lớn.
- Có thể phục hồi về một mốc snapshot đã biết.

Hạn chế:

- Các thay đổi sau snapshot gần nhất có thể mất khi Redis gặp sự cố nghiêm trọng.
- Tạo snapshot cần `fork()`; với dataset lớn, thời gian fork và copy-on-write có thể gây áp lực RAM hoặc độ trễ.
- Chu kỳ snapshot càng thưa thì cửa sổ dữ liệu có thể mất càng dài.

Với vector store, RDB phù hợp khi dữ liệu nguồn có thể ingestion lại và tổ chức chấp nhận khôi phục về snapshot gần nhất. Nếu không thể tái tạo nhanh hàng triệu embedding, cần chọn mức bảo vệ cao hơn và kiểm thử quy trình restore.

### 2.2. AOF (Append Only File)

AOF ghi lại các lệnh làm thay đổi dataset. Khi Redis khởi động, server phát lại các lệnh trong AOF để tái tạo trạng thái dữ liệu.

Bật AOF:

```conf
appendonly yes
appendfsync everysec
```

`appendfsync` quyết định mức độ đồng bộ dữ liệu xuống đĩa:

| Chính sách | Hành vi | Đánh đổi |
|---|---|---|
| `always` | Fsync sau mỗi batch lệnh ghi | Độ bền cao nhất, độ trễ ghi tăng đáng kể |
| `everysec` | Fsync khoảng mỗi giây | Cân bằng độ bền và hiệu năng; có thể mất khoảng một giây ghi gần nhất khi sự cố |
| `no` | Để hệ điều hành quyết định thời điểm flush | Ít overhead đồng bộ hơn nhưng cửa sổ mất dữ liệu có thể dài và phụ thuộc OS |

Ưu điểm:

- Thường có độ bền tốt hơn snapshot định kỳ vì ghi nhận các thay đổi thường xuyên.
- Có thể chọn tần suất fsync theo mức độ chấp nhận mất dữ liệu.
- Redis có thể rewrite AOF trong nền để rút gọn lịch sử lệnh thành tập lệnh cần thiết để dựng trạng thái hiện tại.

Hạn chế:

- File AOF thường lớn hơn file RDB tương ứng.
- Khôi phục có thể chậm hơn do phải phát lại dữ liệu.
- `appendfsync always` có thể làm tăng latency ghi; `everysec` và `no` có cửa sổ mất dữ liệu riêng.

Từ Redis 7, AOF sử dụng cơ chế multi-part gồm base file, các incremental file và manifest. Khi sao lưu AOF, phải bảo toàn toàn bộ tập file và manifest trong thư mục AOF theo quy trình nhất quán; không chỉ sao chép một file ngẫu nhiên trong lúc rewrite.

### 2.3. Kết hợp RDB và AOF

Redis có thể bật cả hai cơ chế:

```conf
save 3600 1 300 100 60 10000
appendonly yes
appendfsync everysec
```

Khi cả RDB và AOF được bật, AOF thường là nguồn được sử dụng để khôi phục vì phản ánh các thay đổi gần thời điểm sự cố đầy đủ hơn. RDB vẫn hữu ích cho backup định kỳ, chuyển dữ liệu và khôi phục về một mốc snapshot.

Đây là lựa chọn đáng cân nhắc khi Redis đang giữ vector store có chi phí tạo lại cao. Tuy nhiên, bật cả hai không loại bỏ nhu cầu sao lưu ra ngoài máy chủ và thử phục hồi. Persistence bảo vệ quá trình restart/failure theo cấu hình; backup giúp phục hồi khi file bị hỏng, thao tác xóa nhầm hoặc sự cố ở toàn bộ máy chủ.

### 2.4. Khi nào có thể tắt persistence?

Có thể tắt RDB và AOF nếu Redis chỉ chứa cache có thể tái tạo, thời gian warm-up được chấp nhận và dữ liệu gốc nằm ở hệ thống khác. Với Redis làm vector store chính, tắt persistence đồng nghĩa phải chuẩn bị nguồn và pipeline để nạp lại toàn bộ document/embedding sau khi mất dữ liệu.

Không nên chọn `no persistence` chỉ vì Redis được gọi là in-memory database. Cần quyết định theo chi phí tái tạo dữ liệu, RTO (thời gian khôi phục) và RPO (mức dữ liệu có thể mất).

## 3. Eviction và expiration là hai cơ chế khác nhau

Redis có thể làm một key biến mất theo hai cách phổ biến:

- **Expiration (TTL):** key hết hạn theo thời gian đã đặt bằng `EXPIRE`, `PEXPIRE`, `SET EX` hoặc API tương đương.
- **Eviction:** Redis chủ động loại bỏ key khi bộ nhớ vượt `maxmemory`, theo `maxmemory-policy`.

RDB/AOF quyết định dữ liệu được ghi xuống đĩa để khôi phục; TTL quyết định key có hết hạn theo thời gian hay không; eviction quyết định key nào bị loại khi áp lực bộ nhớ xuất hiện. Ba cơ chế này độc lập.

Ví dụ, một vector document có TTL 7 ngày vẫn có thể được ghi vào AOF, nhưng sau khi hết hạn Redis sẽ xóa key theo TTL. Khi khôi phục từ persistence, Redis cũng khôi phục thông tin expiration và key đã quá hạn sẽ không trở thành dữ liệu vĩnh viễn. Ngược lại, một key không có TTL vẫn có thể bị eviction nếu chính sách `allkeys-*` cho phép và `maxmemory` bị chạm.

Với Redis Search, index tìm kiếm gắn với các key document. Khi key chứa document bị xóa hoặc hết hạn, document đó không còn là dữ liệu có thể truy xuất. Vì vậy, không nên gắn TTL chung cho prefix `embedding:` nếu yêu cầu nghiệp vụ là giữ vector cho đến khi có quy trình xóa phiên bản/tài liệu rõ ràng.

## 4. maxmemory: giới hạn bộ nhớ cho dataset

`maxmemory` đặt ngưỡng bộ nhớ mà Redis dùng để kích hoạt chính sách eviction hoặc từ chối ghi. Có thể cấu hình trong `redis.conf`:

```conf
maxmemory 8gb
```

Hoặc trong một môi trường cho phép thay đổi runtime:

```bash
redis-cli CONFIG SET maxmemory 8gb
```

Đặt `maxmemory 0` có nghĩa là không giới hạn dataset bằng directive này. Trên hệ thống 64-bit, đây là mặc định thường gặp của Redis OSS. Điều đó không có nghĩa máy chủ có RAM vô hạn; Redis có thể tiếp tục cấp phát cho đến khi hệ điều hành thiếu bộ nhớ.

Trong production, cần đặt giới hạn dựa trên RAM thực tế, không lấy toàn bộ RAM máy chủ làm `maxmemory`. Redis còn cần bộ nhớ cho:

- Metadata và cấu trúc dữ liệu nội bộ.
- Redis Search index, HNSW graph và cấu trúc metadata index.
- Client buffers, replication backlog và AOF buffers.
- Allocator fragmentation, copy-on-write khi tạo RDB/AOF rewrite.
- Hệ điều hành, agent giám sát và các tiến trình chạy cùng máy.

Redis báo `mem_not_counted_for_evict` trong `INFO memory` cho phần bộ nhớ tạm như replication/AOF buffers không được tính vào ngưỡng eviction. Vì vậy, cần theo dõi cả `used_memory` và `used_memory_rss`, không chỉ nhìn một con số `maxmemory`.

## 5. Ước lượng bộ nhớ cho embedding vector

Với vector float32 có `D` chiều, riêng payload vector cần khoảng:

\[
Memory_{vector}=D\times4\ bytes
\]

Với `N` document:

\[
Memory_{raw}=N\times D\times4\ bytes
\]

Ví dụ, 1.000.000 vector, mỗi vector 1.536 chiều:

\[
1.000.000\times1.536\times4
=6.144.000.000\ bytes\approx5,72\ GiB
\]

Đây chỉ là kích thước số học thô của vector float32. Nó chưa bao gồm content, metadata, key, JSON representation, Redis Search index, HNSW graph, cấu trúc hash table, allocator overhead và replication/persistence buffers. Bộ nhớ thực tế có thể lớn hơn đáng kể.

Các yếu tố làm thay đổi dung lượng:

- Số chiều embedding (`dimensions`).
- Số chunk sau khi chia tài liệu và overlap giữa các chunk.
- Độ dài text và số lượng metadata field.
- Thuật toán vector index: HNSW thường tốn bộ nhớ cho graph và connections hơn FLAT.
- Số lượng index và các field được lập chỉ mục.
- Số replica, client buffers và hoạt động persistence.

Đừng chỉ tính dung lượng dựa trên số file nguồn. Một file dài có thể tạo hàng trăm chunk, mỗi chunk là một document và một vector riêng. Hãy đo bộ nhớ bằng dataset đại diện sau khi index hoàn tất.

## 6. maxmemory-policy: Redis xử lý khi chạm giới hạn như thế nào?

`maxmemory-policy` chọn cách Redis phản ứng khi dataset vượt ngưỡng `maxmemory`.

### 6.1. noeviction

```conf
maxmemory-policy noeviction
```

Redis không tự xóa key để tạo chỗ trống. Khi một lệnh ghi làm tăng dữ liệu vượt giới hạn, Redis trả lỗi OOM cho lệnh đó. Các lệnh đọc dữ liệu đang có vẫn hoạt động.

Với vector store cần giữ dữ liệu, `noeviction` thường là lựa chọn an toàn hơn các policy tự loại bỏ key. Khi hết bộ nhớ, ingestion thất bại rõ ràng thay vì âm thầm mất một số document đã lập chỉ mục. Ứng dụng phải bắt lỗi ghi, phát cảnh báo và mở rộng dung lượng hoặc dọn dữ liệu theo lifecycle có kiểm soát.

`noeviction` không làm Redis tự tăng RAM và cũng không bảo đảm lệnh ghi thành công mãi mãi. Đây là cơ chế fail-fast khi đạt giới hạn; cần capacity planning và alert trước khi chạm ngưỡng.

### 6.2. allkeys policies

Các policy `allkeys-*` cho phép Redis chọn bất kỳ key nào làm ứng viên loại bỏ, dù key có TTL hay không:

| Policy | Cách chọn key | Phù hợp với |
|---|---|---|
| `allkeys-lru` | Key ít được truy cập gần đây | Cache có tập dữ liệu nóng/lạnh rõ rệt |
| `allkeys-lfu` | Key có tần suất truy cập thấp | Cache mà tần suất truy cập dự báo giá trị tái sử dụng |
| `allkeys-random` | Chọn ngẫu nhiên | Workload mà mọi key có xác suất truy cập gần tương đương |
| `allkeys-lrm` | Key ít được sửa đổi gần đây | Redis 8.6+; workload muốn giữ key thường xuyên được cập nhật |

LRU và LFU trong Redis là thuật toán xấp xỉ, không phải theo dõi chính xác mọi key với chi phí lớn. `allkeys-lru` là lựa chọn phổ biến cho cache, nhưng không phù hợp nếu mọi embedding document đều phải được giữ lại. Nếu Redis tự loại một key `embedding:*`, dữ liệu document tương ứng sẽ mất khỏi tập kết quả vector search cho đến khi được ingestion lại.

### 6.3. volatile policies

Các policy `volatile-*` chỉ chọn key có expiration/TTL:

| Policy | Cách chọn key |
|---|---|
| `volatile-lru` | Key có TTL ít được truy cập gần đây |
| `volatile-lfu` | Key có TTL ít được truy cập thường xuyên |
| `volatile-random` | Chọn ngẫu nhiên trong nhóm key có TTL |
| `volatile-ttl` | Ưu tiên key có TTL còn lại ngắn nhất |
| `volatile-lrm` | Key có TTL ít được sửa đổi gần đây; Redis 8.6+ |

Nếu không có key nào mang TTL, `volatile-*` hoạt động như `noeviction`. Đây có thể là cách tách cache có TTL khỏi vector document không có TTL trong cùng instance, nhưng cần kiểm soát rất chặt quy ước TTL. Redis khuyến nghị cân nhắc tách instance nếu có thể, vì cache và vector store thường có mục tiêu vận hành khác nhau.

### 6.4. Chọn policy cho RedisVectorStore

| Vai trò của Redis | Policy nên cân nhắc | Lý do |
|---|---|---|
| Redis là vector store chính, dữ liệu cần giữ | `noeviction` | Tránh tự động loại bỏ document; ghi mới thất bại rõ khi hết chỗ |
| Redis chỉ là cache embedding có thể tái tạo | `allkeys-lru` hoặc `allkeys-lfu` | Có thể loại dữ liệu ít dùng và nạp lại từ nguồn chuẩn |
| Cùng instance có cache TTL và vector keys không TTL | Có thể cân nhắc `volatile-*` | Chỉ cache có TTL đủ điều kiện eviction; phải xác nhận mọi cache key có TTL |
| Chưa rõ key nào được phép mất | `noeviction` và tách capacity | Tránh hành vi xóa dữ liệu ngoài dự kiến |

Không dùng `allkeys-lru` chỉ vì đó là policy phổ biến cho cache. Vector store thường cần độ bền và khả năng truy xuất ổn định hơn cache thông thường.

## 7. Cấu hình tham khảo cho RedisVectorStore cần giữ dữ liệu

Ví dụ cấu hình Redis OSS tự quản lý. Giá trị `8gb` chỉ minh họa; cần tính theo RAM thực tế, dataset, HNSW index, replica và persistence:

```conf
# Redis server memory policy
maxmemory 8gb
maxmemory-policy noeviction

# Persistence: RDB snapshot + AOF every second
save 3600 1 300 100 60 10000
appendonly yes
appendfsync everysec
```

Spring AI cấu hình index riêng:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
  ai:
    vectorstore:
      redis:
        initialize-schema: false
        index-name: spring-ai-index
        prefix: embedding:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
```

Ở ví dụ này, schema/index được quản lý riêng nên `initialize-schema` đặt `false`. Nếu môi trường mới cần Spring AI tạo index, có thể bật `true` theo quy trình triển khai và quyền database phù hợp. Không đặt `maxmemory` hay `maxmemory-policy` trong nhóm property `spring.ai.vectorstore.redis`; đó là cấu hình Redis server, không phải property của `RedisVectorStore`.

Nếu dùng Redis Cloud hoặc Redis Software, persistence và eviction có thể được cấu hình qua console/API quản trị thay vì `redis.conf`. Tên policy và giới hạn khả dụng phụ thuộc dịch vụ/plan; cần đối chiếu tài liệu của nền tảng đang chạy.

## 8. Không dùng TTL tùy tiện cho vector document

Redis hỗ trợ TTL để tự động xóa key sau một khoảng thời gian. TTL phù hợp với session, cache tạm hoặc dữ liệu có thời hạn nghiệp vụ. Với vector store, TTL có thể khiến một chunk biến mất dù tài liệu nguồn vẫn còn hiệu lực.

Trước khi đặt TTL cho key prefix `embedding:`, cần trả lời:

- Dữ liệu có thực sự chỉ cần tồn tại trong một khoảng thời gian cố định không?
- Khi key hết hạn, nguồn chuẩn có thể tạo lại document và embedding không?
- Có thể chấp nhận thời gian index thiếu dữ liệu trong lúc ingestion lại không?
- TTL được áp dụng nhất quán cho mọi chunk của một document/version không?
- Có quy trình theo dõi `expired_keys` và phát hiện tài liệu bị mất ngoài dự kiến không?

Kiểm tra TTL của một key:

```bash
redis-cli TTL embedding:document-123
```

Kết quả `-1` nghĩa là key tồn tại nhưng không có expiration; `-2` nghĩa là key không tồn tại. Không gắn TTL mặc định cho vector key chỉ để “giải phóng RAM”; hãy quản lý dung lượng bằng capacity planning hoặc lifecycle xóa phiên bản rõ ràng.

## 9. Đo bộ nhớ thực tế và dung lượng vector index

Không nên ước lượng dung lượng chỉ bằng `dimensions * 4`. Hãy đo trên dữ liệu đại diện sau khi index được tạo.

### 9.1. INFO memory và INFO stats

```bash
redis-cli INFO memory
redis-cli INFO stats
```

Các trường đáng theo dõi:

| Trường | Ý nghĩa |
|---|---|
| `used_memory` | Bộ nhớ Redis allocator đang cấp phát |
| `used_memory_rss` | RAM resident mà hệ điều hành thấy Redis process đang dùng |
| `used_memory_peak` | Mức sử dụng bộ nhớ cao nhất kể từ khi khởi động |
| `used_memory_dataset` | Bộ nhớ dùng cho dataset |
| `mem_not_counted_for_evict` | Buffer tạm không tính vào ngưỡng eviction, như AOF/replication buffers |
| `mem_fragmentation_ratio` | Tỷ lệ RSS so với bộ nhớ Redis allocator; cần xem cùng fragmentation bytes |
| `evicted_keys` | Tổng số key bị loại do `maxmemory` |
| `expired_keys` | Tổng số key đã hết TTL |

`used_memory_rss` cao hơn `used_memory` có thể do fragmentation, allocator giữ lại vùng nhớ hoặc overhead của process. Nếu `used_memory` cao hơn RSS đáng kể, một phần memory có thể đã bị swap; điều này thường làm latency tăng mạnh. Không kết luận chỉ từ `mem_fragmentation_ratio`; hãy xem thêm `allocator_frag_ratio`, `allocator_frag_bytes` và `used_memory_peak`.

### 9.2. Đo bộ nhớ một key

```bash
redis-cli MEMORY USAGE embedding:document-123
```

`MEMORY USAGE` trả về ước lượng số byte cần để lưu key và value, bao gồm một phần overhead quản lý. Với Redis JSON hoặc cấu trúc lồng nhau, có thể dùng tùy chọn `SAMPLES` để thay đổi số phần tử được lấy mẫu.

### 9.3. Đo Redis Search index

```bash
redis-cli FT.INFO spring-ai-index
```

`FT.INFO` cung cấp thống kê index như:

- `num_docs`: số document trong index.
- `vector_index_sz_mb`: bộ nhớ của vector index.
- `total_index_memory_sz_mb`: tổng bộ nhớ các index trong database.
- `inverted_sz_mb`: bộ nhớ inverted index dùng cho full-text search.
- `hash_indexing_failures`: số lỗi lập chỉ mục hash/document.
- `indexing` và `percent_indexed`: trạng thái lập chỉ mục.

Nếu `num_docs` thấp hơn số document đã ghi, hoặc `hash_indexing_failures` tăng, hãy kiểm tra mapping, dimensions và field khai báo. Redis có thể giữ row nhưng vector không được lập chỉ mục nếu kích thước vector không khớp schema; chỉ nhìn số key không đủ để xác nhận vector search hoạt động.

## 10. Theo dõi và cảnh báo trước khi hết bộ nhớ

Nên theo dõi theo thời gian, không chỉ kiểm tra một lần:

| Nhóm | Chỉ số hoặc lệnh | Tín hiệu cần điều tra |
|---|---|---|
| Giới hạn | `CONFIG GET maxmemory`, `CONFIG GET maxmemory-policy` | `maxmemory` quá thấp hoặc policy không phù hợp với dữ liệu cần giữ |
| Bộ nhớ | `used_memory`, `used_memory_rss`, `used_memory_peak` | Tăng nhanh, RSS tiến sát RAM máy chủ hoặc xuất hiện swap |
| Buffer | `mem_not_counted_for_evict` | AOF/replication buffers tăng mạnh |
| Eviction | `evicted_keys` | Tăng trên Redis vector store cần giữ dữ liệu |
| Expiration | `expired_keys`, `TTL key` | Vector document hết hạn ngoài dự kiến |
| Vector index | `FT.INFO spring-ai-index` | `num_docs` không khớp, `hash_indexing_failures` tăng, index chưa hoàn tất |
| Ứng dụng | Lỗi ghi từ `RedisVectorStore.add/upsert` | OOM, timeout hoặc ingestion bị dừng |

Có thể đặt cảnh báo khi memory đạt các ngưỡng vận hành như 70%, 80% hoặc 90% capacity, nhưng ngưỡng cụ thể phải dựa trên tốc độ tăng dữ liệu và thời gian cần để mở rộng. Với vector store, `evicted_keys > 0` thường cần được điều tra ngay vì có thể cho thấy document đã bị loại tự động.

## 11. Backup và kiểm thử khôi phục

Persistence không thay thế backup độc lập. Cần lưu bản backup ở nơi khác với máy Redis và định kỳ thử restore vào môi trường staging.

### Với RDB

1. Xác định đường dẫn file bằng `CONFIG GET dir` và `CONFIG GET dbfilename` nếu quyền quản trị cho phép.
2. Tạo snapshot theo lịch hoặc dùng `BGSAVE` khi phù hợp.
3. Theo dõi `INFO persistence` và chờ trạng thái snapshot hoàn tất.
4. Sao chép file RDB đã hoàn tất sang nơi lưu backup riêng.
5. Thử khởi động Redis staging từ bản backup và kiểm tra key count, Redis Search index và vector search.

### Với AOF

1. Theo dõi `INFO persistence`, gồm `aof_rewrite_in_progress`, `aof_rewrite_scheduled` và `aof_last_bgrewrite_status`.
2. Với Redis 7+, bảo toàn thư mục AOF multi-part, manifest, base file và incremental files theo quy trình backup nhất quán.
3. Không sao chép một tập AOF tùy tiện trong lúc rewrite đang diễn ra.
4. Thử restore bản backup trong môi trường riêng và xác nhận dữ liệu được phát lại thành công.

### Kiểm tra sau restore

- Số key và số document trong `FT.INFO` gần với baseline mong đợi.
- Metadata quan trọng như `source_id`, `tenant_id`, `document_version` vẫn có thể truy xuất.
- Vector index ở trạng thái hoàn tất và không có indexing failure mới.
- Chạy một tập query mẫu qua `RedisVectorStore.similaritySearch(...)` và xác nhận kết quả hợp lý.
- Xác minh TTL và trạng thái expiration đúng với chính sách dữ liệu.
- Ghi nhận RTO thực tế và mốc dữ liệu mới nhất có thể phục hồi để so sánh với RPO.

Replication giúp tăng khả năng sẵn sàng và đồng bộ dữ liệu giữa primary/replica, nhưng không thay thế backup. Lệnh xóa nhầm hoặc eviction trên primary có thể được phản ánh sang replica. Cần có backup độc lập và quy trình phục hồi đã thử nghiệm.

## 12. Dùng chung Redis cho cache và vector store: cần thận trọng

Cache và vector store thường có yêu cầu khác nhau:

| Tiêu chí | Cache | Vector store |
|---|---|---|
| Khả năng tái tạo | Thường có thể nạp lại từ database/service gốc | Có thể tốn chi phí lớn để đọc tài liệu, chunk và embedding lại |
| TTL | Thường dùng TTL | Thường cần giữ đến khi tài liệu/phiên bản bị xóa có chủ đích |
| Eviction | `allkeys-lru` hoặc `allkeys-lfu` có thể phù hợp | `noeviction` thường an toàn hơn nếu dữ liệu phải được giữ |
| Hành vi khi hết RAM | Có thể loại cache và chấp nhận cache miss | Cần báo lỗi ingestion và mở rộng dung lượng, không tự xóa vector |

Trong Redis OSS, `maxmemory` và `maxmemory-policy` áp dụng ở cấp instance, không phải một policy độc lập cho từng key prefix. Nếu cache cần `allkeys-lru` nhưng vector store cần `noeviction`, cách rõ ràng nhất thường là tách thành hai Redis instance hoặc dịch vụ database có chính sách riêng. Dùng `volatile-*` chung chỉ phù hợp khi quy ước TTL được kiểm soát và mọi key có thể bị loại đều được đánh dấu expiration đúng cách.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Sau restart, vector store trống | Tắt persistence hoặc snapshot/AOF không được lưu đúng | Kiểm tra `INFO persistence`, cấu hình RDB/AOF và backup |
| Một số document biến mất sau thời gian hoạt động | TTL hoặc eviction đã xóa key | Kiểm tra `TTL`, `expired_keys`, `evicted_keys` và `maxmemory-policy` |
| `RedisVectorStore.add(...)` trả lỗi OOM | `maxmemory` đã chạm và policy `noeviction` từ chối ghi | Mở rộng memory, giảm batch/ingestion rate tạm thời hoặc xử lý lifecycle có kiểm soát |
| Memory tăng nhanh hơn số key | HNSW/index metadata, content, buffers hoặc fragmentation tăng | Dùng `FT.INFO`, `INFO memory`, `MEMORY USAGE` để phân rã nguyên nhân |
| Có key nhưng vector search không trả kết quả | Vector width không khớp index hoặc indexing failure | Kiểm tra dimensions, `FT.INFO` và `hash_indexing_failures` |
| Replica hết RAM trước primary | Replica mặc định có thể bỏ qua `maxmemory` và có buffer/overhead riêng | Theo dõi memory từng replica và cấp đủ headroom |
| Backup có file nhưng restore không đủ dữ liệu | Sao chép RDB/AOF không nhất quán hoặc thiếu file multi-part | Thực hiện backup theo quy trình, kiểm thử restore định kỳ |
| Cache eviction làm mất embedding | Dùng chung instance với `allkeys-*` | Tách instance hoặc dùng policy và TTL có kiểm soát |

## 14. Checklist triển khai RedisVectorStore ổn định

- [ ] Đã xác định Redis là cache có thể tái tạo hay vector store cần giữ dữ liệu.
- [ ] Đã bật RDB, AOF hoặc cả hai theo RPO/RTO yêu cầu.
- [ ] Đã chọn `appendfsync` phù hợp với mức mất dữ liệu có thể chấp nhận.
- [ ] Có backup ngoài máy Redis và đã thử restore.
- [ ] Đã đặt `maxmemory` dựa trên peak dataset, HNSW index, buffers và headroom.
- [ ] Đã chọn `noeviction` nếu vector document không được phép tự loại bỏ.
- [ ] Không đặt TTL cho prefix embedding nếu chưa có lifecycle và ingestion lại rõ ràng.
- [ ] Cache và vector store được tách instance nếu có policy trái ngược.
- [ ] Đã đo `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict` và `evicted_keys`.
- [ ] Đã theo dõi `FT.INFO`, `num_docs`, `vector_index_sz_mb` và `hash_indexing_failures`.
- [ ] Đã kiểm tra dimensions khớp `EmbeddingModel` và Redis Search index.
- [ ] Có cảnh báo sớm trước khi đạt `maxmemory`.
- [ ] Đã thử quy trình khôi phục và xác minh similarity search sau restore.

Redis có thể vận hành như cache hoặc như nền tảng lưu trữ vector, nhưng hai vai trò cần chính sách độ bền và bộ nhớ khác nhau. Với `RedisVectorStore`, hãy xem nội dung document, metadata và embedding là một tập dữ liệu có lifecycle rõ ràng; bật persistence theo yêu cầu, tránh eviction không chủ đích, dành đủ RAM cho vector index và buffers, rồi xác minh khả năng khôi phục bằng một bài kiểm thử thực tế.

## 15. Tài liệu tham khảo

- [Spring AI 2.1.0 — Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html): Redis Stack, cách lưu JSON document, Redis Search index, cấu hình `RedisVectorStore` và metadata fields.
- [Redis Open Source — Persistence](https://redis.io/docs/latest/management/persistence/): RDB, AOF, fsync policy, rewrite và khôi phục dữ liệu.
- [Redis Open Source — Key Eviction](https://redis.io/docs/latest/develop/reference/eviction/): `maxmemory`, `maxmemory-policy`, LRU/LFU, volatile/allkeys và memory buffer.
- [Redis Open Source — Memory Optimization](https://redis.io/docs/latest/management/optimization/memory-optimization/): ước lượng bộ nhớ, fragmentation và giới hạn RAM.
- [Redis — INFO command](https://redis.io/docs/latest/commands/info/): các trường memory, persistence và eviction metrics.
- [Redis — MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/): đo bộ nhớ của một key.
- [Redis Search — FT.INFO](https://redis.io/docs/latest/commands/ft.info/): thống kê document, vector index memory và indexing failures.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): hành vi maxmemory trên replica và các lưu ý về bộ nhớ.
