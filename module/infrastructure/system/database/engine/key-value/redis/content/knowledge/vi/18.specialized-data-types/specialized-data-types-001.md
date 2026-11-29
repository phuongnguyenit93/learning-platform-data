# Xác định khả năng tích hợp và phần mở rộng theo môi trường Redis

Không phải mọi Redis server đều hỗ trợ cùng một tập lệnh hoặc cùng một loại dữ liệu. Một ứng dụng Java có thể chạy tốt với `GET`, `HSET` và `XADD` ở môi trường phát triển, nhưng khi triển khai lên Redis managed service lại không gọi được `JSON.SET`, `FT.SEARCH`, `BF.ADD` hay `TS.ADD`. Ngược lại, một hệ thống có Search hoặc vector index ở production có thể cần thêm bộ nhớ, quyền truy cập và quy trình sao lưu mà môi trường test chưa hề kiểm chứng.

Trong chương **Dữ liệu chuyên biệt** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài này tập trung vào **xác định khả năng tích hợp và phần mở rộng theo môi trường**: điều tra năng lực thực tế của Redis đang kết nối, đánh giá sự phù hợp của từng cấu trúc dữ liệu, kiểm tra phụ thuộc phiên bản và quyền, rồi đưa ra quyết định dùng tính năng chuyên biệt hoặc phương án thay thế. Mục tiêu không phải học thuộc danh sách module mà là xây được **quy trình đánh giá có bằng chứng** trước khi phụ thuộc vào chúng trong một dịch vụ Java.

Các ví dụ dùng lệnh Redis core, Redis Search/Query Engine, JSON, Bloom Filter và Time Series. **Những tính năng mở rộng có thể không được cài trong môi trường của bạn.** Không chạy thử lệnh ghi trên Redis production; chỉ thực hiện smoke test trong namespace thử nghiệm đã được cấp quyền.

**Kết quả học tập:**

1. Phân biệt tính năng Redis core với các khả năng bổ sung phụ thuộc bản phân phối, module, phiên bản, license hoặc nhà cung cấp.
2. Thu thập bằng chứng từ `INFO`, `COMMAND INFO`, `MODULE LIST`, `ACL WHOAMI` và các lệnh kiểm tra phạm vi phù hợp.
3. Lập ma trận `environment × capability` cho development, staging, production và các vùng/cluster khác nhau.
4. Xác minh khả năng **đọc/ghi thực tế** của JSON, Search, Bloom, Time Series và vector thay vì chỉ dựa vào tên phiên bản.
5. Đánh giá Redis Cluster, replication, AOF/RDB, backup/restore, Java client, bảo mật và độ trễ.
6. Thiết kế feature detection, fallback, migration, rollback và kiểm thử tương thích trước khi triển khai.

## 1. Vì sao “dùng Redis” chưa đủ để suy ra khả năng?

Cùng được gọi là Redis nhưng hai endpoint có thể khác biệt lớn:

- **Redis tự quản lý**: nhóm vận hành quyết định bản Redis, cấu hình, module bổ sung, quyền chạy lệnh và chu kỳ nâng cấp.
- **Bản phân phối có chức năng tích hợp**: một số phiên bản/bản đóng gói cung cấp JSON, Search hoặc các cấu trúc chuyên biệt mà không cần tải module riêng theo cách cũ.
- **Managed Redis**: nhà cung cấp quyết định tính năng, gói dịch vụ, vùng triển khai, command restrictions, phiên bản và khả năng nạp module.
- **Redis Cluster/replica**: cùng một ứng dụng có thể kết nối primary, replica hoặc proxy, dẫn tới khác nhau về quyền ghi, định tuyến và hỗ trợ lệnh đa-key.
- **Môi trường CI hoặc test container**: thường chỉ có Redis core tối thiểu, không giống production.

Vì vậy, một phát biểu như “Redis hỗ trợ vector search” chỉ có ý nghĩa khi chỉ rõ **endpoint nào, phiên bản và bản phân phối nào, chức năng nào đang bật, tài khoản nào có quyền và client nào có thể sử dụng**.

### 1.1. Bốn câu hỏi kiểm tra tính năng

Với mỗi capability, cần trả lời:

1. **Có mặt không?** Lệnh và engine cần dùng có được server đăng ký/hỗ trợ?
2. **Được phép không?** Tài khoản dịch vụ có quyền chạy lệnh và truy cập các key/index liên quan?
3. **Dùng được không?** Lệnh hoạt động đúng với kiểu dữ liệu, schema, Redis Cluster, dữ liệu thử và Java client thật?
4. **Vận hành được không?** Có đáp ứng latency, bộ nhớ, độ bền, backup/restore, failover và giới hạn kinh phí?

Chỉ khi cả bốn lớp đạt yêu cầu mới nên xem capability là **sẵn sàng dùng trong production**.

## 2. Phân loại các cấu trúc chuyên biệt

Trước khi cài thêm thành phần, cần biết những gì đã có trong Redis core và những gì thường phụ thuộc khả năng mở rộng.

| Nhu cầu dữ liệu | Cấu trúc hoặc chức năng | Lệnh ví dụ | Điều kiện cần kiểm tra |
| --- | --- | --- | --- |
| Khóa–giá trị/cache | String, Hash | `SET`, `GET`, `HSET` | Redis core, version, ACL |
| Tập hợp/định danh | Set, Sorted Set, List | `SADD`, `ZADD`, `LPUSH` | Redis core |
| Luồng sự kiện và consumer group | Streams | `XADD`, `XREADGROUP` | Phiên bản core hỗ trợ và quyền |
| Bit cờ và bộ đếm đóng gói | Bitmap, Bitfield | `SETBIT`, `BITFIELD` | Redis core và giới hạn offset |
| Đếm phân biệt **ước lượng** | HyperLogLog | `PFADD`, `PFCOUNT` | Redis core |
| Điểm địa lý trên Sorted Set | Geospatial | `GEOADD`, `GEOSEARCH` | Redis core, phiên bản lệnh |
| Tài liệu JSON có đường dẫn | JSON | `JSON.SET`, `JSON.GET` | JSON capability theo bản triển khai |
| Full-text/field search | Search / Query Engine | `FT.CREATE`, `FT.SEARCH` | Search capability, schema, index |
| Vector similarity search | Vector index trong Search | `FT.CREATE ... VECTOR`, `FT.SEARCH ... KNN` | Search hỗ trợ vector, dữ liệu embedding, index |
| Bloom/Cuckoo filter | Probabilistic filter | `BF.ADD`, `BF.EXISTS`, `CF.ADD` | Bloom capability phù hợp |
| Count-Min Sketch/TopK/T-Digest | Approximate analytics | `CMS.INCRBY`, `TOPK.ADD`, `TDIGEST.ADD` | Chức năng thống kê được cung cấp |
| Chuỗi số liệu thời gian | Time Series | `TS.CREATE`, `TS.ADD`, `TS.RANGE` | Time Series capability, retention/downsampling |
| Logic trên server | Lua, Redis Functions | `EVAL`, `FUNCTION` | Redis core theo version, ACL, chính sách vận hành |

**Lưu ý:** `GEOADD` và kiểu trường `GEO` của Redis Search là **hai cơ chế khác nhau**. Tương tự, `PFADD` của HyperLogLog là chức năng core và không phải `BF.ADD` của Bloom Filter. Không gộp tất cả vào một nhóm “module” chỉ vì tên gọi giống cấu trúc chuyên biệt.

### 2.1. Tính năng phụ thuộc bản phân phối và phiên bản

Lịch sử Redis có các module như RedisJSON, RediSearch, RedisBloom và RedisTimeSeries, thường được đóng gói cùng Redis Stack. Những bản Redis mới hơn có thể tích hợp một số chức năng này khác với trước. Tên sản phẩm, cách đóng gói và hỗ trợ có thể thay đổi.

Do đó:

- Không lấy **tên phiên bản Redis core** làm bằng chứng đủ rằng `FT.SEARCH` hoặc `TS.CREATE` sẵn sàng.
- Không lấy kết quả `MODULE LIST` rỗng làm bằng chứng chắc chắn rằng server **không có** chức năng đã được tích hợp trực tiếp.
- Không lấy tên “Redis Stack” hoặc “Redis compatible” trong tài liệu marketing làm bảo đảm mọi subcommand, dialect và index type được hỗ trợ.
- Không giả định module có thể được nạp thủ công trong managed service; nhiều nhà cung cấp hạn chế thao tác này.

**Nguồn sự thật cuối cùng** là endpoint thật cùng kết quả kiểm tra command, quyền, một smoke test tương ứng và tài liệu hỗ trợ của bản phân phối/nhà cung cấp.

## 3. Định nghĩa “capability” rõ hơn một giá trị true/false

Chỉ lưu `hasSearch=true` dễ dẫn tới quyết định sai: server có lệnh `FT.SEARCH` nhưng tài khoản ứng dụng không có quyền tạo index; Search chạy được trên Hash nhưng không hỗ trợ JSONPath hay vector HNSW; hoặc command xuất hiện trên primary mà proxy client đang dùng không định tuyến được.

Một bản ghi đánh giá nên có các chiều:

| Thuộc tính | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| `environment` | `dev`, `staging`, `prod` | Không suy kết quả của dev cho prod |
| `endpoint/role` | Primary qua cluster-aware client | Replica có thể không cho ghi |
| `redisVersion` | Lấy từ `INFO server` | Một số cú pháp chỉ xuất hiện từ phiên bản nhất định |
| `distribution/provider` | Self-host, managed, bản có Query Engine | Ảnh hưởng tính năng và hợp đồng hỗ trợ |
| `capability` | `search.text`, `search.vector.hnsw` | Tránh gộp nhiều cấp tính năng vào một tên |
| `commandRegistered` | Có/không/chưa rõ | Lệnh hiện hữu ở server |
| `commandAuthorized` | Có/không/chưa rõ | Lệnh có thể bị ACL chặn |
| `smokeResult` | PASS/FAIL/SKIPPED | Đã kiểm tra hành vi thật hay chưa |
| `clientCompatibility` | Lettuce + module adapter được xác minh | Server có lệnh chưa đủ |
| `operationalApproval` | Memory/backup/failover đã kiểm chứng | Tránh go-live khi chưa có phương án vận hành |
| `checkedAt` | Thời điểm đánh giá | Nâng cấp/failover có thể làm kết quả cũ |

### 3.1. Không dùng một cờ boolean cho mọi trạng thái

Nên phân biệt tối thiểu:

- **`SUPPORTED`:** command và hành vi cần dùng đã được kiểm chứng với tài khoản ứng dụng.
- **`UNAVAILABLE`:** chức năng thật sự không tồn tại hoặc không được cung cấp.
- **`FORBIDDEN`:** chức năng có thể có, nhưng tài khoản hoặc chính sách endpoint từ chối sử dụng.
- **`INCOMPATIBLE`:** command có nhưng phiên bản, dialect, kiểu index, cluster hoặc client không đáp ứng yêu cầu.
- **`UNKNOWN`:** chưa đủ bằng chứng (ví dụ managed service khóa quyền `COMMAND` và không cho smoke test).

Một kiểm tra lỗi mạng hoặc timeout **không được tự động đổi thành `UNAVAILABLE`**. Đó có thể là vấn đề kết nối/tài nguyên và cần điều tra riêng.

## 4. Quy trình kiểm kê ban đầu bằng redis-cli

Đầu tiên, kết nối đúng **endpoint và danh tính** mà ứng dụng thực sự sử dụng. Các ví dụ dưới đây giả định `redis-cli` đã được cấu hình URI/TLS/credential an toàn từ môi trường; không đặt mật khẩu vào lịch sử shell hoặc tài liệu.

```bash
redis-cli PING
redis-cli INFO server
redis-cli INFO replication
redis-cli INFO persistence
redis-cli ACL WHOAMI
```

Những kết quả nên ghi lại:

- `redis_version` và thông tin build từ `INFO server`.
- Role hiện tại là primary/replica và cấu hình replication liên quan.
- Có đang dùng AOF/RDB theo cấu hình và tình trạng persistence hay không.
- Username ACL thực tế (nếu server cho phép xem).
- Redis endpoint có thông qua proxy hoặc load balancer, và kết nối Java có đi cùng tuyến đó hay không.

**Có thể gặp hạn chế:** managed service/ACL có thể chặn `INFO`, `ACL WHOAMI` hoặc những phần thông tin nhạy cảm. Lỗi `NOPERM` không tự chứng minh Redis không hỗ trợ tính năng; chỉ cho biết phiên thăm dò hiện tại thiếu quyền.

### 4.1. Kiểm tra lệnh đã được đăng ký

```bash
redis-cli COMMAND INFO GET
redis-cli COMMAND INFO XADD
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO BF.ADD
redis-cli COMMAND INFO TS.CREATE
redis-cli COMMAND INFO TS.ADD
```

Trong những phiên bản thông dụng, `COMMAND INFO` trả mô tả lệnh đã đăng ký; với lệnh không có, phần tương ứng có thể là **nil/null/empty**. Kiểu hiển thị thay đổi theo RESP và phiên bản client.

**Đừng nhầm ba kết quả:**

1. **Lệnh không tồn tại:** server không đăng ký tên lệnh đang hỏi.
2. **`NOPERM` hoặc lỗi truy vấn metadata:** không đủ quyền kiểm tra; chưa thể kết luận về khả năng.
3. **Lệnh tồn tại:** chỉ chứng tỏ metadata có lệnh; cần xác minh ACL, cú pháp phiên bản, kiểu dữ liệu và hành vi thật.

Nếu nhà cung cấp đổi tên/ẩn một lệnh hoặc proxy không công bố đầy đủ metadata, `COMMAND INFO` có thể không là kiểm chứng cuối cùng.

### 4.2. Xem module khi môi trường cho phép

```bash
redis-cli MODULE LIST
```

Khi hỗ trợ, phản hồi có thể cho biết các module được nạp cùng thông tin tên và phiên bản. Tuy nhiên:

- Không phải tất cả tính năng hiện đại đều bắt buộc xuất hiện như **module loadable**.
- Managed Redis có thể chặn `MODULE LIST`.
- Một module có mặt chưa chắc đã có **subcommand hoặc index schema** mà ứng dụng yêu cầu.
- Không chạy `MODULE LOAD`/`UNLOAD` để “thử nhanh” trên production; đây là thao tác có rủi ro vận hành và thường cần đặc quyền.

### 4.3. Kiểm tra Redis Cluster theo đúng kiểu triển khai

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER SLOTS
```

Trên standalone, `CLUSTER INFO` có thể trả lỗi vì cluster mode không bật. Đây không phải lỗi nếu ứng dụng **không dùng Cluster**. Với Redis Cluster, phải xác nhận client Java xử lý slot routing và failover; đừng suy từ một lệnh `PING` thành công rằng mọi command đa-key đều chạy được.

## 5. Kiểm tra an toàn theo ba tầng

Để tránh chẩn đoán sai, hãy thực hiện theo thứ tự tăng dần về khả năng gây thay đổi:

**Tầng 1 — Không thay đổi dữ liệu:** `INFO`, `COMMAND INFO`, `MODULE LIST`, thông tin phiên bản và cấu hình, tài liệu nhà cung cấp.

**Tầng 2 — Thực hiện đọc có giới hạn:** kiểm tra schema/index thử nghiệm đã có, quyền đọc và parser query; tránh gửi `FT.SEARCH *` không giới hạn trên index production lớn.

**Tầng 3 — Smoke test ghi trong namespace lab:** tạo một JSON nhỏ, một Search index lab, một Bloom filter hoặc Time Series nhỏ rồi đọc lại. Chỉ làm khi đã được phép và có quy trình dọn đúng **key/index lab**, không dùng `FLUSHDB` hay xóa theo tiền tố rộng.

Quy trình:

```mermaid
flowchart TD
    A["Xác định endpoint, role và account"] --> B["Đọc version, distribution, topology"]
    B --> C["COMMAND INFO: lệnh và metadata"]
    C --> D{"Kết quả rõ ràng?"}
    D -->|Không| E["UNKNOWN: kiểm tra ACL/provider"]
    D -->|Có| F["Xác minh quyền và syntax cần dùng"]
    F --> G["Smoke test nhỏ trong namespace lab"]
    G --> H{"Hành vi và kết quả đúng?"}
    H -->|Không| I["FORBIDDEN/INCOMPATIBLE/FAIL"]
    H -->|Có| J["Benchmark + backup/failover + Java integration"]
    J --> K["APPROVED cho environment cụ thể"]
```

Không bỏ qua bước xử lý `UNKNOWN` bằng việc **mặc định tính năng có hoặc không**. Có thể chọn phương án an toàn hoặc trì hoãn phụ thuộc tính năng cho tới khi có bằng chứng.

## 6. Tình huống JSON: Hash có đủ hay cần JSON?

Redis Hash phù hợp với các field phẳng. Khi dữ liệu có mảng, object lồng nhau hoặc cần thao tác theo JSONPath, JSON capability có thể phù hợp:

```json
{
  "id": 42,
  "profile": {
    "name": "Lan",
    "language": "vi"
  },
  "tags": ["java", "redis"]
}
```

### 6.1. Kiểm tra capability JSON trong lab

**Chỉ chạy nếu `COMMAND INFO JSON.SET` cho thấy command hiện hữu và tài khoản được phép ghi key lab:**

```bash
redis-cli JSON.SET lab:cap:json '$' '{"id":42,"profile":{"name":"Lan"},"tags":["java","redis"]}'
redis-cli JSON.GET lab:cap:json '$.profile.name'
redis-cli JSON.GET lab:cap:json '$'
```

Kết quả mong đợi: dữ liệu được lưu dưới dạng JSON và `JSON.GET` có thể đọc đúng đường dẫn. Hãy kiểm tra cấu trúc phản hồi theo **JSONPath và phiên bản**; truy vấn `$.profile.name` có thể trả một mảng giá trị phù hợp, không giống `HGET` trả chuỗi đơn.

Đừng dùng `TYPE key` rồi mong được chữ “json” ở tất cả bản Redis có chức năng tích hợp; cách biểu diễn kiểu dữ liệu nội bộ hoặc cách báo cáo có thể khác theo bản triển khai.

### 6.2. Khi nào nên giữ Hash?

- Dữ liệu nhỏ và **phẳng**: Hash dễ đọc/ghi bằng `HGET`/`HSET`.
- Cần cập nhật độc lập một số field mà không thực sự cần mảng/object.
- Client Java, migration và công cụ vận hành hiện tại đã hỗ trợ Hash tốt.

Chọn JSON khi lợi ích cấu trúc và đường dẫn vượt chi phí memory, serialization và vận hành. Không nên chuyển tất cả Hash sang JSON chỉ vì môi trường mới cho phép `JSON.SET`.

## 7. Tình huống Search và Vector: kiểm tra nhiều cấp khả năng

Search cho phép index tài liệu từ HASH/JSON và lọc theo các trường `TEXT`, `TAG`, `NUMERIC`, `GEO`; vector index cho phép truy vấn similarity với embedding khi chức năng tương ứng được hỗ trợ.

**Không đánh đồng các cấp:**

1. `FT.SEARCH` có mặt.
2. `FT.CREATE` được phép tạo index.
3. Index `ON HASH` hoặc `ON JSON` hoạt động đúng.
4. Các field/filter mà ứng dụng dùng được hỗ trợ.
5. `VECTOR` với thuật toán (`FLAT`, `HNSW` hoặc loại được hỗ trợ) và kiểu embedding được hỗ trợ.
6. `KNN`, dialect, parameter binding, vector metric hoạt động với client và topology của bạn.

Một endpoint có `FT.SEARCH` **không tự bảo đảm** tất cả sáu mức đều đạt.

### 7.1. Search smoke test trên Hash

Trong **lab riêng** có Search và quyền tạo index:

```redis
FT.CREATE idx:lab:cap ON HASH PREFIX 1 "lab:cap:search:" SCHEMA title TEXT category TAG price NUMERIC SORTABLE
HSET lab:cap:search:1 title "Redis basics" category "database" price 120
HSET lab:cap:search:2 title "Java Redis client" category "java" price 180
FT.SEARCH idx:lab:cap "@category:{java}" RETURN 2 title price LIMIT 0 10
FT.INFO idx:lab:cap
```

Kỳ vọng tìm thấy tài liệu `lab:cap:search:2`. Nếu `FT.CREATE` thành công nhưng `FT.SEARCH` không trả kết quả:

- Kiểm tra tiền tố `PREFIX` có khớp tên key không.
- Kiểm tra schema `category TAG` và dữ liệu nguồn.
- Kiểm tra index build/backfill, quyền và Search dialect.
- Tránh giả định index tức thời ở mọi kiến trúc mà chưa kiểm chứng.

### 7.2. Vector index cần kiểm tra gì?

Ví dụ **minh họa cú pháp**, chỉ chạy khi engine hỗ trợ vector index tương ứng:

```redis
FT.CREATE idx:lab:vector ON HASH PREFIX 1 "lab:cap:vector:" SCHEMA embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

Đoạn này khai báo vector ba chiều dùng `FLOAT32` và khoảng cách cosine. Để thật sự thêm tài liệu, field `embedding` phải chứa **dãy byte nhị phân theo đúng kiểu, số chiều và byte order của client/engine**. **Không thể dùng chuỗi CSV `"0.1,0.2,0.3"` rồi cho rằng Search sẽ tự giải mã thành FLOAT32 vector.**

Những điểm cần nghiệm thu:

- **Dimensions:** model embedding trả đúng số chiều `DIM`.
- **Element type:** FLOAT32/FLOAT64 hoặc loại được engine hỗ trợ; không trộn tùy tiện.
- **Metric:** COSINE/L2/IP theo index; kết quả score/score direction phải được hiểu đúng.
- **Index algorithm:** FLAT hay HNSW, tham số xây index và đánh đổi RAM–latency–recall.
- **Query syntax/dialect:** `KNN` và tham số vector nhị phân qua client có hoạt động không?
- **Update/delete:** khi tài liệu bị xóa hoặc thay embedding, index được cập nhật như kỳ vọng?
- **Recovery:** restart, snapshot/restore, reshard/failover có giữ index và dữ liệu một cách đáng tin cậy?

Nếu hệ thống chỉ cần lọc TAG/NUMERIC, **đừng bật vector index** vì nghĩ nó giúp mọi truy vấn Search nhanh hơn. Vector index phục vụ bài toán khác và thường có chi phí RAM/CPU đáng kể.

## 8. Tình huống Bloom Filter và các cấu trúc xác suất

**Bloom Filter** kiểm tra một giá trị *có thể đã có* hay *chắc chắn chưa có* trong tập đã thêm, với đặc tính **có thể false positive**. Nó phù hợp khi cần giảm truy vấn không cần thiết đến cơ sở dữ liệu lớn và chấp nhận xác minh lại các kết quả “có thể tồn tại”.

### 8.1. Smoke test Bloom trong lab

Nếu `BF.RESERVE`, `BF.ADD`, `BF.EXISTS` được hỗ trợ:

```bash
redis-cli BF.RESERVE lab:cap:bloom 0.01 1000
redis-cli BF.ADD lab:cap:bloom user:42
redis-cli BF.EXISTS lab:cap:bloom user:42
redis-cli BF.EXISTS lab:cap:bloom user:missing
```

`BF.RESERVE ... 0.01 1000` yêu cầu thiết kế ban đầu với tỷ lệ false positive mục tiêu khoảng **1%** và capacity 1.000 phần tử. Đây là tham số của filter, **không phải cam kết đầu ra sẽ chính xác tuyệt đối**.

Diễn giải:

- `BF.EXISTS ... user:42` trả có thể tồn tại; với dữ liệu vừa thêm, thông thường kết quả là `1`.
- `BF.EXISTS ... user:missing` thường trả `0`, nhưng vẫn **có thể trả `1` vì false positive** khi filter tích lũy dữ liệu.
- **Không dùng Bloom Filter một mình để từ chối hoặc cấp quyền bảo mật**, và không coi nó là sổ dữ liệu gốc.

Bloom Filter thông thường không hỗ trợ xóa member tùy ý theo cách Redis Set hỗ trợ `SREM`. Nếu cần xóa, phải đánh giá Cuckoo Filter hoặc kiến trúc khác và các đánh đổi false positive/false negative trong thao tác xóa.

### 8.2. HyperLogLog là chức năng khác

Redis core có `PFADD` và `PFCOUNT` để **ước lượng số lượng phần tử phân biệt**, không phải kiểm tra membership từng ID như Bloom:

```bash
redis-cli PFADD lab:cap:hll user:1 user:2 user:2 user:3
redis-cli PFCOUNT lab:cap:hll
```

Trên tập nhỏ, kết quả thường gần 3, nhưng HyperLogLog vẫn là cấu trúc **ước lượng thống kê**. Không dùng `PFCOUNT` làm nguồn sự thật chính xác cho số người dùng hoặc doanh thu cần đối soát. Nó khác `SCARD` của một Set thật vì Set có thể lưu đầy đủ các member.

### 8.3. Không nhầm các phép ước lượng

| Nhu cầu | Cấu trúc phù hợp để xem xét |
| --- | --- |
| Kiểm tra ID chắc chắn chưa có, chấp nhận false positive cho “có thể có” | Bloom Filter |
| Ước lượng số user phân biệt, không cần biết từng user | HyperLogLog |
| Đếm tần suất phần tử gần đúng | Count-Min Sketch |
| Tìm nhóm item xuất hiện nhiều | TopK |
| Ước lượng percentile/phân vị của phân phối | T-Digest |
| Membership chính xác và cần liệt kê phần tử | Redis Set |

Các lựa chọn CMS/TopK/T-Digest phụ thuộc chức năng chuyên biệt thực sự có trên endpoint. Không dùng một chỉ số `MODULE LIST` duy nhất để suy toàn bộ các lệnh `CMS.*`, `TOPK.*`, `TDIGEST.*` được phép chạy.

## 9. Tình huống Time Series: dữ liệu đo theo thời điểm

Nếu cần ghi nhiệt độ, CPU, độ trễ hay metric thiết bị theo timestamp, Redis Time Series (khi môi trường hỗ trợ) cung cấp các lệnh riêng cho điểm đo, nhãn và một số chính sách tổng hợp/retention.

### 9.1. Smoke test trong namespace riêng

Sau khi xác nhận `TS.CREATE` và `TS.ADD` có mặt/được phép:

```bash
redis-cli TS.CREATE lab:cap:latency LABELS app demo metric p95
redis-cli TS.ADD lab:cap:latency 1700000000000 12.5
redis-cli TS.ADD lab:cap:latency 1700000001000 13.7
redis-cli TS.RANGE lab:cap:latency - +
```

Hai sample có timestamp mili giây và giá trị số. Phản hồi `TS.RANGE` nên có hai điểm đã ghi theo thứ tự thời gian.

**Khác biệt quan trọng:**

- `TS.ADD` thao tác trên một time-series key chuyên biệt, không phải thêm entry vào Redis Stream bằng `XADD`.
- Redis Streams lưu nhiều field–value theo entry ID, phù hợp event log và consumer groups.
- Redis Time Series hướng tới sample số theo timestamp, truy vấn chuỗi điểm và thao tác aggregation/retention phù hợp.
- Nếu chỉ cần một bộ đếm cập nhật hoặc vài sample, Redis String/Hash/Sorted Set có thể đủ; không nên thêm capability phức tạp khi chưa có yêu cầu cụ thể.

### 9.2. Những yêu cầu cần xác minh

1. **Timestamp policy:** producer dùng mili giây hay giây, clock của thiết bị có đáng tin không?
2. **Duplicate timestamp:** khi hai sample cùng timestamp, chính sách giữ, cập nhật hoặc báo lỗi là gì?
3. **Retention:** xóa sample cũ theo thời hạn dữ liệu, không nhầm với TTL của key.
4. **Aggregation/downsampling:** trung bình, min/max hoặc quy tắc tổng hợp nào thực sự có trên phiên bản triển khai?
5. **Labels/cardinality:** hàng triệu series khác nhau có thể làm tốn metadata dù mỗi series ít sample.
6. **Java client:** giá trị đọc về là các cặp timestamp/value, không mặc định cùng API của `XREADGROUP`.

## 10. Ma trận tương thích giữa các môi trường

Đừng dùng một ma trận chưa kiểm chứng như “Redis 8 là có hết”. Dưới đây là **mẫu minh họa**, các ô phải được điền lại bằng kết quả của **chính hệ thống**:

| Capability | Local Redis core | Staging (bản có Search) | Prod managed |
| --- | --- | --- | --- |
| String/Hash/Set/Streams | Cần xác minh version/ACL | Cần smoke test | Cần kiểm tra endpoint và quyền |
| HyperLogLog/Bitfield/GEO core | Kiểm tra các command cụ thể | Kiểm tra | Kiểm tra |
| JSON path | Có thể thiếu | Có thể có | **UNKNOWN** đến khi xác minh |
| Search TEXT/TAG/NUMERIC/GEO | Có thể thiếu | Có thể có | **UNKNOWN** |
| Vector HNSW/KNN | Có thể thiếu | Cần kiểm tra cụ thể | **UNKNOWN** |
| Bloom/Count-Min/TopK | Có thể thiếu | Phụ thuộc packaging | **UNKNOWN** |
| Time Series | Có thể thiếu | Phụ thuộc packaging | **UNKNOWN** |
| Module load hoặc config quyền cao | Phụ thuộc quyền host | Phụ thuộc chính sách | Thường bị quản lý/hạn chế |

Một ma trận **đã nghiệm thu** nên ghi trạng thái cụ thể cùng bằng chứng:

```yaml
# Ví dụ minh họa một bản ghi kiểm kê; không phải kết quả máy thật.
environment: staging
endpointRole: primary
capabilities:
  redis.streams:
    status: SUPPORTED
    evidence: "COMMAND INFO XADD + smoke XADD/XLEN"
  search.text:
    status: SUPPORTED
    evidence: "FT.CREATE/FT.SEARCH trên index lab"
  search.vector.hnsw:
    status: UNKNOWN
    evidence: "Chưa chạy thử index vector bằng client Java"
  timeseries:
    status: FORBIDDEN
    evidence: "Tài khoản test bị ACL chặn TS.CREATE"
```

Thông tin trên chỉ là **mẫu cấu trúc**, không được copy các trạng thái giả định vào báo cáo production. Với mỗi môi trường thật, lưu ngày kiểm tra, phiên bản server, client, principal ACL và ID của lần test để có thể đối chiếu sau nâng cấp.

## 11. Redis Cluster và dịch vụ managed: những ràng buộc cần kiểm tra

Một tính năng có thể chạy trên Redis standalone nhưng gặp lỗi khi triển khai phân tán:

- **Một key thuộc một hash slot** trong Redis Cluster; các lệnh core đa-key thường có yêu cầu cùng slot.
- Search/Query Engine có cơ chế truy vấn phân tán riêng tùy bản phân phối; không suy lệnh `FT.SEARCH` luôn có cùng giới hạn như `MGET` hoặc ngược lại.
- JSON hay Bloom/TimeSeries dùng những command chuyên biệt; client phải định tuyến tới node phù hợp và thực hiện transaction đa-key đúng quy tắc.
- Không phải replica hoặc endpoint đọc nào cũng nhận lệnh ghi; proxy của nhà cung cấp có thể thay đổi thông báo lỗi.
- Một số managed service giới hạn `MODULE LOAD`, `CONFIG`, `ACL`, `SCRIPT` hoặc lệnh quản trị khác, dù capability có thể được cung cấp sẵn.

### 11.1. Key naming và hash tag

Ví dụ:

```text
profile:{tenant42}:user:1
profile:{tenant42}:user:2
events:{tenant42}:audit
index:tenant42:products
```

Hai key có cùng hash tag `{tenant42}` thường được gán cùng slot. Điều đó hữu ích nếu một transaction/script **thực sự cần** thao tác đa-key trên cùng slot, nhưng dồn toàn bộ dữ liệu tenant vào một slot có thể tạo **hot slot**.

Index Search không tự “đi theo” quy tắc đặt hash tag của mọi key core trong mọi bản phân phối. Cần thử đúng lệnh Search với topology managed/cluster thực tế.

### 11.2. Không suy từ quyền quản trị sang quyền ứng dụng

Một kết quả `FT.CREATE` thành công bằng tài khoản admin không có nghĩa service account với ACL tối thiểu có thể:

- Gọi `FT.SEARCH` hoặc `JSON.GET`.
- Tạo index hoặc thay schema.
- Đọc tất cả key dưới namespace.
- Truy cập data của tenant khác.

Hãy dùng **chính service identity** cho các probe đọc/ghi cần thiết, và tách quyền bootstrap/migration với quyền runtime.

## 12. Persistence, replication và khôi phục phần mở rộng

Đây là điều kiện để capability được coi là sẵn sàng phục vụ nghiệp vụ lâu dài. Redis có RDB/AOF và cơ chế replication, nhưng mỗi chức năng chuyên biệt có cách lưu dữ liệu/index và yêu cầu tương thích khi khôi phục riêng.

### 12.1. Cần kiểm chứng những gì?

1. **Persistence:** RDB/AOF có chứa đầy đủ dữ liệu của cấu trúc chuyên biệt trong bản phân phối đang dùng không?
2. **Restore:** bản Redis đích có khả năng/phiên bản phù hợp để đọc dữ liệu snapshot/AOF và nạp lại dữ liệu module không?
3. **Index rebuild:** index Search hoặc vector có phải xây lại sau restore/nâng cấp không, mất bao lâu?
4. **Replication/failover:** tính năng được hỗ trợ trên các node có thể trở thành primary không? Sau failover, command và schema còn hoạt động?
5. **Backup portability:** backup có dùng được khi chuyển từ self-host sang managed hay từ bản có module sang bản chỉ có core không?
6. **Data loss window:** cấu hình fsync và replication có đáp ứng RPO/RTO mà nghiệp vụ yêu cầu không?
7. **Rollback:** nếu nâng cấp bản có capability mới rồi ghi dữ liệu định dạng mới, bản cũ có đọc lại được không?

**Không suy:** vì `SAVE` hoặc `BGSAVE` chạy thành công nên toàn bộ dữ liệu JSON/vector/TimeSeries chắc chắn có thể restore trên một endpoint khác không có capability tương ứng. Bài kiểm tra **backup → restore → read/query → failover** là bắt buộc khi dữ liệu đó quan trọng.

### 12.2. Đối với dữ liệu xác suất

Bloom Filter/Count-Min/HyperLogLog là trạng thái **tổng hợp**. Nếu mất hoặc không khôi phục được cấu trúc, ứng dụng có thể phải **rebuild từ nguồn sự thật**. Hãy trả lời trước:

- Có nguồn sự kiện hoặc database để rebuild không?
- Trong lúc rebuild, ứng dụng có thể dùng fallback nào?
- Rebuild mất bao lâu và có tác động thế nào tới tỷ lệ false positive hoặc kết quả ước lượng?
- Có cần lưu/khôi phục tham số capacity, error rate và version của thuật toán không?

## 13. Tích hợp Java: kiểm tra capability trước khi chọn code path

Trong Java, `StringRedisTemplate`/`RedisTemplate`/Lettuce/Jedis hỗ trợ tốt các lệnh Redis core theo phiên bản client. Khả năng xử lý JSON/Search/Bloom/TimeSeries có thể yêu cầu client API chuyên biệt, gửi lệnh thô, hoặc adapter phù hợp.

**Một phiên bản Java client mới không “cài thêm” command lên Redis server.** Ngược lại, command có trên server chưa đủ nếu client không biết mã hóa payload, giải mã kết quả hoặc định tuyến Cluster.

### 13.1. Ví dụ đọc metadata lệnh bằng Spring Data Redis

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCapabilityProbe {
    private final StringRedisTemplate redis;

    public RedisCapabilityProbe(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    // Trả raw reply để lớp adapter giải mã theo RESP/client version.
    // Đây là probe metadata, chưa chứng minh service được phép
    // thực thi command thực tế trên đúng key/index.
    public Object inspectCommand(String commandName) {
        if (!commandName.matches("[A-Z][A-Z0-9.]*")) {
            throw new IllegalArgumentException("Invalid command name");
        }
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "COMMAND",
                utf8("INFO"),
                utf8(commandName)
            )
        );
    }
}
```

Giải thích:

- `COMMAND INFO` thường trả một cấu trúc lồng nhau; phần lệnh **không tồn tại** có thể được biểu diễn bằng null/nil trong array.
- `Object` ở đây không phải mô hình dữ liệu cuối. Adapter cần decode theo Lettuce/Jedis/Spring Data và RESP version đang dùng.
- Exception `NOPERM`, Redis unavailable, connection reset hoặc timeout phải được phân biệt; không trả `false` chung cho mọi lỗi.
- Không nên chạy probe này **trên mỗi request HTTP**. Nên thực hiện tại bootstrap/health kiểm soát, cache kết quả cùng endpoint/version và làm mới khi failover/nâng cấp.
- Với command có dữ liệu nhị phân như `JSON.SET` hoặc truy vấn vector, dùng serializer/codec phù hợp, không gửi embedding FLOAT32 bằng chuỗi CSV.

### 13.2. Interface phân tách capability khỏi nghiệp vụ

```java
public interface UniqueVisitorCounter {
    void record(String visitorId);
    long approximateUniqueCount();
}

// Khi cần cardinality gần đúng có thể dùng PFADD/PFCOUNT (core).
// Khi cần exact membership/list user phải chọn thiết kế Set/DB.

public interface SearchGateway {
    java.util.List<String> findProducts(String text, long minPrice,
                                        long maxPrice, int limit);
}

// Factory chọn implementation đã được xác minh:
// - Redis Search implementation nếu được hỗ trợ và cho phép
// - Database search implementation nếu đáp ứng yêu cầu tương đương
// - Fail fast nếu không có backend nào thỏa chức năng bắt buộc
```

Điểm mạnh của cách thiết kế này là controller và business service **không biết** cụ thể một environment có `FT.SEARCH` hay phải dùng database search.

**Nhưng không được tạo fallback giả:** `KEYS product:*` rồi tải hàng triệu Hash về JVM không phải bản thay thế an toàn cho một query full-text có index. Fallback phải có cùng ý nghĩa nghiệp vụ, ngân sách tài nguyên và tính nhất quán được chấp nhận; nếu không, hãy từ chối tính năng hoặc giảm chức năng có chủ đích.

### 13.3. Tương thích phiên bản khi ứng dụng khởi động

Ứng dụng nên có hai lớp kiểm tra:

1. **Required capabilities:** nếu thiếu thì **không đánh dấu readiness PASS** cho service phụ thuộc (ví dụ Search là chức năng bắt buộc).
2. **Optional capabilities:** có thể disable chức năng phụ, dùng fallback đã kiểm thử hoặc đưa tính năng vào trạng thái “chưa khả dụng”.

Tránh fail-open ở security/authorization. Một cache Bloom hoặc Search không sẵn sàng không được làm hệ thống **bỏ qua kiểm tra quyền**.

## 14. Lộ trình đưa phần mở rộng từ dev lên production

### Giai đoạn A — Chốt yêu cầu

Xác định bài toán thực tế, độ chính xác, độ bền dữ liệu, quy mô và tần suất truy vấn:

```text
Requirement: tìm sản phẩm theo từ khóa + category + price
Core Redis commands đủ?    Không phù hợp để scan toàn bộ
Option 1: Redis Search      Cần FT.CREATE, FT.SEARCH, index
Option 2: Database search   Nếu đã có index và SLA đáp ứng
Required:                  TEXT/TAG/NUMERIC, limit, tenant isolation
Optional:                  vector KNN, GEO
```

### Giai đoạn B — Kiểm tra môi trường

Thu thập command metadata, ACL, topology, version, provider support rồi chạy smoke test nhỏ. Ghi lại **actual**, không điền theo giả định.

### Giai đoạn C — Kiểm thử và benchmark

Thử:

- Dữ liệu thực tế có schema/serializer tương tự production.
- Khoảng giá trị biên, ký tự Unicode, JSON nested/missing field và lỗi nhập.
- Nhiều producer cập nhật đồng thời, delete/expire, sửa index.
- p50/p95/p99 latency, memory index, tốc độ ghi và tác động trên CPU.
- Read replica/Cluster routing, restart, failover, backup/restore.
- Trường hợp giới hạn tài khoản không được phép tạo index/module.

### Giai đoạn D — Triển khai có kiểm soát

1. Dựng hoặc cập nhật index/module bằng quyền quản trị phù hợp.
2. Đảm bảo **index ready** và dữ liệu đã được backfill nếu cần.
3. Dùng feature flag/traffic ramp để đưa từng phần lưu lượng sang đường xử lý mới.
4. Giám sát query errors, memory, latency, failover và kết quả đúng nghiệp vụ.
5. Có kế hoạch rollback **cả code và dữ liệu/index format**, không chỉ đổi nhị phân Java.

### Giai đoạn E — Vận hành lâu dài

Đặt lịch kiểm tra lại capability khi nâng cấp Redis, đổi nhà cung cấp, thay tier, resize cluster, đổi ACL hoặc thay Java client. Có thể đặt alarm khi command bắt đầu trả `unknown command`, `NOPERM`, `CROSSSLOT` hoặc lỗi index không tồn tại.

## 15. Fallback và quyết định không sử dụng phần mở rộng

| Tính năng mong muốn | Nếu có và đạt yêu cầu | Nếu chưa có/không được phép |
| --- | --- | --- |
| JSON path | `JSON.SET`/`JSON.GET` với serializer tương thích | Hash cho field phẳng hoặc DB JSON nếu yêu cầu |
| Full-text & filters | Redis Search index | Database search có index; không scan Redis toàn bộ |
| Vector nearest neighbor | Vector index Search có metric/phạm vi phù hợp | Vector store khác hoặc tắt semantic search |
| Bloom membership | Bloom Filter làm cache hỗ trợ kiểm tra | Tra nguồn thật/Redis Set khi yêu cầu chính xác |
| Ước lượng unique | HyperLogLog của Redis core | Batch/DB aggregation khi cần kết quả khác |
| Time Series metric | `TS.*` với retention/aggregation | Monitoring TSDB, Streams/DB theo yêu cầu |
| GEO radius | Redis GEO core hoặc Search GEO | Database spatial index nếu cần |
| Lua/Functions | Logic nguyên tử đã đánh giá runtime | Transaction core hoặc thiết kế DB có consistency phù hợp |

**Giá trị của fallback** không nằm ở việc “lệnh vẫn chạy”. Nó nằm ở chỗ hệ thống **vẫn giữ đúng cam kết nghiệp vụ**. Ví dụ, trả toàn bộ sản phẩm thay vì lọc khi Redis Search lỗi là **fail-open** về điều kiện tìm kiếm; nếu filter liên quan tenant/quyền, hành vi đó có thể tạo rò rỉ dữ liệu.

## 16. Kiểm kê tính năng như một hợp đồng triển khai

Một **capability contract** cho service có thể thể hiện:

```yaml
# Mẫu yêu cầu của dịch vụ, không phải kết quả kiểm kê.
service: DATABASE_ENGINE_KEY_VALUE_REDIS
capabilityRequirements:
  redis.core.hash:
    required: true
  redis.core.streams:
    required: true
  redis.search.text:
    required: false
  redis.json:
    required: false
  redis.search.vector.hnsw:
    required: false
  redis.bloom:
    required: false
  redis.timeseries:
    required: false
policies:
  redisAclLeastPrivilege: true
  productionSmokeWrites: false
  backupRestoreVerifiedBeforeLaunch: true
  optionalFeatureMissingBehavior: "disable-or-tested-fallback"
```

Mẫu này là **nội dung học tập**, không phải cấu hình thư viện hay file mà bài học đã tạo. Dịch vụ cụ thể có thể thay đổi các thuộc tính required/optional theo mục tiêu của nó.

### 16.1. Checklist nghiệm thu

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã biết bản Redis thực chạy chưa? | `INFO server` và thông tin nhà cung cấp |
| Đã kiểm tra lệnh cụ thể? | `COMMAND INFO` hoặc test tương đương |
| Account runtime có quyền? | Smoke test bằng service identity, ACL phù hợp |
| Schema và kiểu dữ liệu chính xác? | Kết quả đọc/ghi lab, query biên |
| Client Java tương thích? | Test integration với thư viện/serializer đang dùng |
| Cluster/replica hoạt động? | Test routing/failover/slot |
| RAM/latency đủ? | Benchmark + capacity model |
| Backup/restore thành công? | Restore thử và đọc/query dữ liệu |
| Có fallback/fail-fast? | Test khi command missing/NOPERM/unavailable |
| Có quy trình nâng cấp/rollback? | Runbook và môi trường thử tái lập |

Khi bất kỳ ô nào chưa có bằng chứng, ghi `UNKNOWN` thay vì tự đánh dấu `PASS`.

## 17. Bài thực hành trên Redis lab

Các bài dưới đây **không yêu cầu** máy của bạn có mọi phần mở rộng. Trước mỗi bài, chỉ chạy lệnh ghi khi command đã được kiểm tra, tài khoản được cấp quyền, và key/index thuộc namespace thử nghiệm. Nếu capability không tồn tại, đó là kết quả khảo sát hợp lệ, **không phải lý do sửa server production**.

### Bài A — Kiểm kê lệnh core và phần mở rộng

```bash
redis-cli PING
redis-cli INFO server
redis-cli COMMAND INFO SETBIT
redis-cli COMMAND INFO PFADD
redis-cli COMMAND INFO XADD
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO BF.ADD
redis-cli COMMAND INFO TS.ADD
```

Lập bảng `Command / Registered? / Authorized? / Smoke tested? / Notes`. Phân biệt rõ **không có lệnh**, **không có quyền**, **chưa kiểm thử**.

### Bài B — Kiểm tra JSON có khả dụng không

Nếu đã có `JSON.SET`/`JSON.GET`:

```bash
redis-cli JSON.SET lab:cap:json '$' '{"topic":"redis","difficulty":2}'
redis-cli JSON.GET lab:cap:json '$.topic'
```

So sánh với cách lưu dữ liệu tương tự bằng Redis Hash:

```bash
redis-cli HSET lab:cap:hash topic redis difficulty 2
redis-cli HGET lab:cap:hash topic
```

Trả lời: khi dữ liệu trở thành một mảng object lồng nhau, lợi ích và chi phí đổi sang JSON là gì?

### Bài C — Tạo chỉ mục Search nếu được phép

Trong một Redis lab hỗ trợ Search, thực hiện `FT.CREATE`, `HSET`, `FT.SEARCH` theo mục 7.1. Sau đó đổi `price` và kiểm tra kết quả index:

```redis
HSET lab:cap:search:2 price 250
FT.SEARCH idx:lab:cap "@price:[200 300]" RETURN 2 title price LIMIT 0 10
```

Nếu không có Search, ghi nhận `UNAVAILABLE` hoặc `UNKNOWN` theo bằng chứng đã thu, **không** thay bài tập bằng `KEYS lab:cap:search:*` trên Redis production.

### Bài D — So sánh Bloom và HyperLogLog

Nếu có chức năng Bloom, thực hiện các lệnh `BF.*` ở mục 8.1. Bất kể Bloom có được bật hay không, trong môi trường Redis core hỗ trợ HLL có thể thử:

```bash
redis-cli PFADD lab:cap:hll a b c a b
redis-cli PFCOUNT lab:cap:hll
```

Giải thích vì sao HLL không thể trả lời “`a` có tồn tại không?”, còn Bloom không thể được coi là danh sách member đầy đủ.

### Bài E — Time Series và cách khôi phục

Nếu `TS.CREATE`/`TS.ADD` có mặt, tạo một series thử theo mục 9.1 và đọc lại `TS.RANGE`. Từ kết quả đó đề xuất:

- Chính sách giữ sample 7 ngày và cách đo retention thật.
- Cách lưu nhãn `tenant`/`metric` để tránh cardinality quá cao.
- Bài test backup/restore trên bản có cùng Time Series capability.

### Bài F — Java readiness và thiếu quyền

Đặt câu hỏi với hệ thống Java:

1. Nếu `COMMAND INFO FT.SEARCH` bị ACL chặn thì trạng thái là `FORBIDDEN` hay `UNKNOWN`?
2. Nếu Search bắt buộc nhưng smoke query thất bại, service có nên báo readiness thành công?
3. Nếu Search tùy chọn, fallback nào **thật sự đáp ứng cùng điều kiện tenant và filter**?
4. Khi Redis failover sang node mới, capability cache có cần kiểm tra lại không?

### Bài G — Dọn đúng tài nguyên lab

Chỉ xóa **chính xác** những key mà bài lab đã tạo và bạn đang sở hữu. Ví dụ:

```bash
redis-cli DEL lab:cap:json lab:cap:hash lab:cap:bloom lab:cap:hll lab:cap:latency lab:cap:search:1 lab:cap:search:2
```

Nếu đã tạo index `idx:lab:cap` trong lab có Search, xóa **chỉ index lab** bằng `FT.DROPINDEX idx:lab:cap` và **không thêm tùy chọn `DD`**, trừ khi có chủ đích xóa tài liệu nguồn. Với vector lab index riêng, dọn đúng tên index đã được cấp quyền. Không sử dụng `FLUSHDB`, `FLUSHALL` hoặc quy tắc xóa rộng để dọn lab khi dùng chung Redis.

## 18. Các sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Có Redis 8 là có mọi cấu trúc chuyên biệt.” | Khả năng phụ thuộc bản phân phối, phiên bản, dịch vụ và cấu hình thực tế |
| “`MODULE LIST` rỗng nghĩa là JSON/Search không tồn tại.” | Chức năng có thể tích hợp trực tiếp, hoặc quyền xem module bị hạn chế |
| “Có `COMMAND INFO` nghĩa là ứng dụng chắc chắn sử dụng được.” | Còn ACL, syntax, kiểu dữ liệu, topology và Java client |
| “`NOPERM` là command không được hỗ trợ.” | Có thể là thiếu quyền, không phải thiếu command |
| “Redis Cluster hỗ trợ mọi lệnh đa-key không cần xét slot.” | Nhiều lệnh có điều kiện same-slot; Search có cơ chế riêng theo bản phân phối |
| “JSON và Hash có tác dụng/chi phí như nhau.” | JSON có cấu trúc lồng nhau, đường dẫn và overhead riêng |
| “`FT.SEARCH` có mặt thì vector HNSW chắc chắn hoạt động.” | Phải thử index VECTOR, KNN, binary embedding và dialect riêng |
| “`GEOADD` và Search field GEO chia sẻ cùng chỉ mục.” | Hai cơ chế khác nhau |
| “Bloom trả có thì ID chắc chắn tồn tại.” | Bloom có thể false positive |
| “HyperLogLog đếm exact và liệt kê ID.” | HLL ước lượng cardinality, không lưu danh sách truy xuất trực tiếp |
| “Time Series giống Redis Streams, thay lệnh được.” | Khác ngữ nghĩa sample/entry, retention, group/ACK |
| “Client Java mới tự thêm tính năng server.” | Client chỉ biết giao tiếp với khả năng server đã có |
| “Một benchmark dev chứng minh production đủ RAM.” | Cần thử topology, payload, tải và cấu hình production tương ứng |
| “Backup thành công nên restore sang Redis core chắc chắn được.” | Dữ liệu module/index có yêu cầu tương thích và restore riêng |
| “Khi Search lỗi có thể trả dữ liệu không lọc.” | Có thể rò rỉ tenant/điều kiện quyền; phải fail-safe hoặc fallback có kiểm thử |
| “Index không cần làm mới khi dữ liệu nguồn thay đổi.” | Cơ chế cập nhật/indexing và cache phải được xác minh |

## 19. Câu hỏi ôn tập và bài tập tình huống

1. Kể tên ba tính năng thường có trong Redis core và ba tính năng phụ thuộc khả năng bổ sung. Vì sao tên phiên bản chưa đủ để khẳng định?
2. `COMMAND INFO FT.SEARCH` thành công nhưng `FT.SEARCH` thực tế trả `NOPERM`. Capability là `SUPPORTED`, `FORBIDDEN` hay `UNKNOWN` đối với service account?
3. `MODULE LIST` không hiển thị RedisJSON trên một bản Redis mới. Những kiểm tra tiếp theo nào cần làm trước khi kết luận không có JSON?
4. So sánh `JSON.SET` và `HSET` khi lưu hồ sơ có mảng địa chỉ và metadata lồng nhau.
5. Một engine hỗ trợ `FT.SEARCH` nhưng lỗi khi tạo `VECTOR HNSW`. Bạn sẽ ghi nhận khả năng Search TEXT và vector ra sao?
6. Một embedding có 768 chiều FLOAT32 nhưng schema khai báo DIM 384. Những bước xác minh nào cần làm?
7. Vì sao Bloom Filter không được thay thế unique constraint của database?
8. Khi nào dùng HyperLogLog thay Set? Bạn phải giải thích sai số và giới hạn tính năng nào cho nhóm sản phẩm?
9. Time Series và Streams khác nhau thế nào khi theo dõi CPU và khi xử lý các event cần consumer group?
10. Tại sao một lệnh `TS.ADD` có trên staging chưa chứng minh backup production sẽ restore được dữ liệu tương ứng?
11. Redis managed không cho `MODULE LOAD`, nhưng tài liệu nhà cung cấp nói đã có Query Engine. Bạn xác minh thế nào?
12. Redis Cluster có nhiều node nhưng một Search/vector index rất lớn gây áp lực RAM và latency. Bạn cần đo và xem lại những quyết định nào?
13. Thế nào là “khả năng có mặt”, “được phép” và “được nghiệm thu vận hành”? Nêu minh họa cụ thể.
14. Một microservice bắt buộc Search để lọc theo tenant và giá. Nếu Search thiếu ở production, service nên tiếp tục phục vụ trả toàn bộ sản phẩm hay fail readiness? Vì sao?
15. Chỉ ra sự khác biệt giữa `GEOSEARCH` của Redis core và điều kiện `@location:[lon lat r km]` trong Search.
16. Xây ma trận kiểm kê cho ba môi trường dev/staging/prod với các trường version, endpoint, ACL, JSON, Search, Bloom, TimeSeries, Java client và kết quả backup test.
17. Mô tả một smoke test có kiểm soát, tạo chính xác một index thử và xóa đúng tài nguyên sau khi hoàn tất.
18. Nếu Redis có chức năng nhưng tài khoản chạy `COMMAND INFO` bị chặn, vì sao không được kết luận tính năng `UNAVAILABLE`?
19. Khi chuyển từ Redis tự quản lý sang managed service, những yếu tố nào phải được kiểm tra lại trước khi migrate dữ liệu module?
20. Thiết kế Java capability registry cho một Search tùy chọn: thời điểm probe, phân loại lỗi, fallback, readiness, cảnh báo và refresh sau failover.

**Ghi nhớ:** Đánh giá dữ liệu chuyên biệt trong Redis không dừng ở câu hỏi **“có lệnh này không?”**. Hãy xác minh **bản phân phối/phiên bản → command registration → ACL → hành vi trên dữ liệu thử → Java client → Cluster/replication → persistence/backup → hiệu năng và vận hành**. JSON, Search/vector, Bloom/Count-Min, Time Series và các cấu trúc core có năng lực và rủi ro khác nhau. Ghi nhận trạng thái `SUPPORTED`, `UNAVAILABLE`, `FORBIDDEN`, `INCOMPATIBLE` hoặc `UNKNOWN` cho **từng environment**, chỉ kích hoạt chức năng khi có bằng chứng, và chuẩn bị fallback **không làm sai yêu cầu nghiệp vụ hoặc bỏ qua bảo mật**.
