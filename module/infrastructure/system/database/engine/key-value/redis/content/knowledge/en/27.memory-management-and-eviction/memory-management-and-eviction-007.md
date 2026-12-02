# Mã hóa nội bộ và các ngưỡng chuyển đổi cấu trúc

## 1. Bài toán: cùng kiểu dữ liệu Redis nhưng dùng lượng RAM rất khác nhau

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, List, Stream cùng nhiều kiểu dữ liệu chuyên biệt. Với cùng một API như **HSET**, **SADD** hoặc **ZADD**, Redis có thể chọn **cấu trúc biểu diễn nội bộ (internal encoding)** khác nhau tùy số phần tử, kích thước phần tử và phiên bản Redis.

Ví dụ hai Hash đều được đọc bằng HGET và ghi bằng HSET:

~~~text
profile:42
  name = "An"
  city = "Hue"

profile:43
  field-1 ... field-2000
~~~

Hash thứ nhất rất nhỏ, có thể được giữ dưới dạng **listpack** tiết kiệm RAM. Hash thứ hai thường dùng **hashtable** để thao tác với nhiều field hiệu quả hơn. **TYPE của cả hai vẫn là hash**; chỉ có **OBJECT ENCODING** và footprint bộ nhớ có thể khác.

~~~mermaid
flowchart TD
    A["Lệnh HSET / SADD / ZADD"] --> B["Kiểu logic Redis"]
    B --> C{"Số phần tử / kích thước / đặc điểm có phù hợp encoding gọn?"}
    C -- "Có" --> D["Listpack, intset, embstr ..."]
    C -- "Không" --> E["Hashtable, skiplist, raw ..."]
    D --> F["Đọc/ghi tiếp hoặc vượt ngưỡng"]
    F --> G["Redis có thể chuyển encoding"]
    G --> E
    E --> H["MEMORY USAGE và latency có thể thay đổi"]
~~~

Khả năng chọn encoding nhỏ giúp tiết kiệm đáng kể RAM khi có hàng triệu đối tượng nhỏ. Nhưng cấu trúc nén gọn không phải lúc nào cũng tốt: quét/tìm phần tử trong một cấu trúc tuần tự có thể tốn CPU; khi vượt ngưỡng, Redis phải **chuyển cấu trúc**, đôi khi gây một bước tăng RAM hoặc độ trễ.

**Điều cần nhớ:** ngưỡng encoding là điều kiện tối ưu cấu trúc nội bộ, **không phải** ngưỡng eviction, TTL, giới hạn kích thước key hay SLA hiệu năng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **TYPE**, **OBJECT ENCODING**, **MEMORY USAGE**, **INFO memory** và **maxmemory-policy**.
2. Giải thích các encoding thường gặp: **int**, **embstr**, **raw**, **listpack**, **intset**, **hashtable**, **quicklist**, **skiplist** và **stream**.
3. Xác định các ngưỡng **hash-max-listpack-entries/value**, **zset-max-listpack-entries/value**, **set-max-intset-entries**, **set-max-listpack-entries/value**, **list-max-listpack-size**, **list-compress-depth** và **stream-node-max-bytes/entries**.
4. Thiết kế một bài thử quan sát chuyển đổi encoding mà không tác động production.
5. Hiểu đánh đổi giữa tiết kiệm RAM, chi phí CPU, độ trễ tại ranh giới chuyển đổi, fragmentation và eviction.
6. Vận dụng kết quả trong thiết kế key, Java Lettuce, cache/replication/Cluster và giám sát Redis.

## 2. Phân biệt logical type, internal encoding và bộ cấp phát RAM

### 2.1. Logical type là hợp đồng API

~~~text
TYPE user:42              -> hash
HGET user:42 name         -> giá trị field name
HSET user:42 city Hue     -> ghi field
~~~

**TYPE** mô tả kiểu dữ liệu logic đang dùng. Nó quyết định bộ lệnh hợp lệ: HSET chỉ áp dụng cho Hash, ZADD áp dụng cho Sorted Set, v.v.

### 2.2. Internal encoding là cách Redis tổ chức dữ liệu

~~~text
OBJECT ENCODING user:42 -> listpack
OBJECT ENCODING user:99 -> hashtable
~~~

Cả hai key có thể đều trả TYPE=hash. Redis tự lựa chọn representation để cân bằng chi phí.

Các cấu trúc nền thường gặp:

| Thuật ngữ | Vai trò |
| --- | --- |
| **Redis object** | Lớp metadata ghi nhận kiểu và encoding của value |
| **SDS** | Dynamic string nội bộ, dùng cho chuỗi trong nhiều cấu trúc |
| **int** | Lưu một số nguyên trong representation gọn |
| **embstr** | String ngắn, object và dữ liệu string trong vùng cấp phát gọn |
| **raw** | String thông thường với biểu diễn động |
| **listpack** | Dãy phần tử được mã hóa liên tiếp, tiết kiệm pointer và metadata |
| **intset** | Tập số nguyên nhỏ lưu trong representation gọn |
| **hashtable** | Bảng băm cho Hash hoặc Set quy mô/đặc điểm khác |
| **quicklist** | Cấu trúc List chứa các node listpack, hỗ trợ thao tác hai đầu |
| **skiplist** | Cấu trúc thứ tự dùng cùng index từ điển cho Sorted Set lớn |
| **radix tree / listpack** | Biểu diễn nhiều entry của Stream theo node |

Đây là những tên encoding/khái niệm implementation, **không phải kiểu dữ liệu mới mà Java phải chọn trước khi SET/HSET**.

### 2.3. Mã hóa gọn khác nén dữ liệu ứng dụng

Một listpack có thể tiết kiệm overhead vì đặt nhiều field/value trong bộ nhớ liên tiếp, không cấp phát riêng từng node/field. Điều đó **khác** nén gzip toàn bộ JSON của ứng dụng.

Ví dụ nén application-level một JSON để SET:

~~~text
SET profile:42 <gzip bytes>
~~~

vẫn là **String** ở Redis, có thể mang encoding raw; còn HSET nhiều field nhỏ có thể dùng Hash listpack. Hai cách có tính năng đọc/sửa field, chi phí CPU/network, TTL và debug khác nhau. Không dựa vào việc “listpack” để suy dữ liệu Redis đã được gzip.

### 2.4. RAM tổng không chỉ bằng tổng value

Một key tiêu thụ thêm:

- Tên key và entry trong dictionary của database.
- Metadata object, TTL, allocator overhead.
- Cấu trúc node, con trỏ, hash buckets hoặc index.
- Client buffers, replication buffers, scripts, module metadata và những bộ nhớ không thuộc key đơn lẻ.
- Fragmentation và vùng nhớ allocator chưa trả về hệ điều hành.

Vì vậy, 1 triệu String mỗi cái chứa 1 byte **không** chỉ cần 1 MB RAM. Dùng **MEMORY USAGE** để ước lượng mỗi key, và **INFO memory/MEMORY STATS** để hiểu toàn tiến trình; các số có thể thay đổi theo Redis version, allocator, kiến trúc 32/64 bit và môi trường.

### 2.5. Encoding là chi tiết implementation có phiên bản

**OBJECT ENCODING** là công cụ quan sát rất hữu ích, nhưng tên encoding và cách Redis chọn chúng có thể thay đổi khi nâng cấp version. Không viết application business logic có điều kiện dựa vào chuỗi “listpack” hay “hashtable”; chỉ dùng để profiling, benchmark, vận hành và kiểm thử performance của môi trường xác định.

## 3. Bản đồ encoding theo kiểu dữ liệu và phiên bản

### 3.1. Bảng tổng quan

| Kiểu logic | Encoding thường gặp | Nguyên nhân chuyển/đặc điểm |
| --- | --- | --- |
| **String** | **int**, **embstr**, **raw** | Giá trị có dạng số nguyên, chuỗi ngắn hoặc chuỗi dài/được sửa |
| **Hash** | **listpack**, **hashtable** | Số field hoặc byte của field/value vượt ngưỡng; Redis 8.10 có thêm compact hash tùy chọn |
| **Set** | **intset**, **listpack** (7.2+), **hashtable** | Tính nguyên vẹn số nguyên, số member, kích thước member |
| **Sorted Set** | **listpack**, **skiplist** | Số member hoặc độ dài member vượt ngưỡng |
| **List** | **quicklist** | Node listpack, số byte/phần tử mỗi node và optional compression |
| **Stream** | **stream** | Radix tree chứa những node listpack; ngưỡng ảnh hưởng chia node |
| **HyperLogLog** | Sparse/dense representation nội bộ | Độ dài/độ phức tạp của dữ liệu HLL, có ngưỡng riêng |
| **Bitmap/Bitfield** | Về bản chất là String | Byte-level operations, không phải một Redis TYPE bitmap riêng |
| **Geospatial** | Dựa trên Sorted Set | Có thể quan sát encoding tương ứng với ZSet |

Không phải mọi phiên bản Redis hay Redis-compatible service đều dùng đúng cùng encoding. Đặc biệt với modules (JSON, Search, Vector, TimeSeries) và phiên bản Redis Open Source mới, có thể có biểu diễn chuyên biệt khác ngoài bảng cơ bản.

### 3.2. Chuyển tiếp ziplist → listpack và mốc 7.2

| Phiên bản | Hash nhỏ | Sorted Set nhỏ | Set nhỏ không chỉ gồm số nguyên | List |
| --- | --- | --- | --- | --- |
| **Redis ≤ 6.2** | Thường **ziplist** | Thường **ziplist** | Thường **hashtable** | **quicklist** với node ziplist |
| **Redis 7.0–7.1** | **listpack** | **listpack** | Thường **hashtable** | **quicklist** với node listpack |
| **Redis ≥ 7.2** | **listpack** | **listpack** | Có thể **listpack** khi đủ nhỏ | **quicklist** với node listpack |
| **Redis ≥ 8.10** | Có thêm **compact hash/template** cho schema field chia sẻ khi được bật/phù hợp | Các representation cơ bản vẫn có, tối ưu nội bộ tiếp tục thay đổi | Phụ thuộc version/config | Tùy version và cấu hình |

Không bê một ví dụ từ Redis 5 dùng **hash-max-ziplist-entries** sang Redis 7/8 mà coi đó là tham số chính của listpack. Tham số cũ có thể còn xuất hiện trong cấu hình tương thích/đầu ra nhưng **tên cấu hình cần xác nhận theo phiên bản**.

### 3.3. Các giá trị tham chiếu phổ biến cho Redis 7.2/7.4

| Cấu hình | Giá trị tham chiếu | Ý nghĩa |
| --- | ---: | --- |
| **hash-max-listpack-entries** | 512 | Số field tối đa trong Hash listpack |
| **hash-max-listpack-value** | 64 | Số byte tối đa cho mỗi field name/value trong Hash listpack |
| **zset-max-listpack-entries** | 128 | Số member tối đa trong ZSet listpack |
| **zset-max-listpack-value** | 64 | Độ dài member tối đa (byte) cho ZSet listpack |
| **set-max-intset-entries** | 512 | Số member tối đa cho Set chỉ gồm số nguyên ở intset |
| **set-max-listpack-entries** (≥7.2) | 128 | Số member tối đa trong Set listpack |
| **set-max-listpack-value** (≥7.2) | 64 | Độ dài member tối đa (byte) trong Set listpack |
| **list-max-listpack-size** | -2 | Giới hạn size node listpack trong quicklist; -2 thường là khoảng 8 KiB |
| **list-compress-depth** | 0 | Không nén node quicklist theo depth |

**Đây là giá trị tham chiếu phổ biến trong tài liệu Redis 7.x, không phải hợp đồng bất biến cho Redis 8.x/managed Redis.** Dùng CONFIG GET trên server đang xét, và chỉ thử thay đổi ở lab. Dấu **≤** trong bảng là điều kiện để encoding gọn còn thích hợp theo ngưỡng, không nói các value dài hơn sẽ bị Redis từ chối; chúng thường được chuyển sang cấu trúc tổng quát.

~~~bash
redis-cli -p 6379 INFO server
redis-cli -p 6379 CONFIG GET 'hash-max-listpack-*'
redis-cli -p 6379 CONFIG GET 'zset-max-listpack-*'
redis-cli -p 6379 CONFIG GET 'set-max-*'
redis-cli -p 6379 CONFIG GET 'list-*'
~~~

Một số môi trường managed/ACL không cho CONFIG GET; khi đó đối chiếu version và dashboard/config được phép. Không tự nâng quyền trên production chỉ để xem nội bộ.

## 4. String: int, embstr và raw

### 4.1. String là dãy byte, không nhất thiết là chuỗi Unicode

Redis String chứa byte. Nó có thể là tên người dùng, JSON, token, counter, bitmap hoặc dữ liệu binary. Tại Redis TYPE, tất cả đều là **string**.

Tùy nội dung và cách thao tác, OBJECT ENCODING của một String có thể là:

~~~text
int     -> biểu diễn giá trị dạng số nguyên phù hợp
embstr  -> chuỗi ngắn, object và SDS nằm trong allocation gọn
raw     -> chuỗi thông thường, có thể lớn hoặc cần thao tác sửa
~~~

### 4.2. Giới hạn embstr 44 byte

Trong nhiều Redis Open Source hiện đại, String được tạo từ giá trị ngắn **tối đa 44 byte** thường có thể dùng **embstr**; khi dài hơn sẽ thường dùng **raw**. Giá trị **44 là số byte**, không phải 44 ký tự Unicode, và là chi tiết implementation, không phải cấu hình tương tự hash-max-listpack-value.

Ví dụ với ASCII:

~~~text
SET lab:enc:s:short abc
OBJECT ENCODING lab:enc:s:short
-> thường embstr

SET lab:enc:s:long "một nội dung dài quá ngưỡng"
OBJECT ENCODING lab:enc:s:long
-> phụ thuộc độ dài bytes thực và phiên bản
~~~

Trong lab nên dùng chuỗi ASCII được kiểm soát đúng 44/45 byte để minh họa ranh giới, thay vì đoán số byte của tiếng Việt có dấu.

### 4.3. String số nguyên và int encoding

~~~text
SET lab:enc:s:counter 123
OBJECT ENCODING lab:enc:s:counter
-> thường int
~~~

Redis có thể tối ưu String đại diện **số nguyên signed 64-bit** thành **int**. Nhưng chuỗi trông giống số không luôn có cùng encoding; ví dụ có leading zero, dấu cách, dấu cộng hoặc vượt phạm vi số nguyên có thể khiến Redis giữ dạng String thông thường.

Không dựa vào encoding int để xác định business type: Redis vẫn là **String**, và **INCR** chỉ hợp lệ khi nội dung có thể diễn giải như số nguyên trong phạm vi hợp lệ.

### 4.4. Thao tác ghi có thể đổi encoding

~~~text
SET lab:enc:s:mutate abc
OBJECT ENCODING lab:enc:s:mutate
-> thường embstr

APPEND lab:enc:s:mutate def
OBJECT ENCODING lab:enc:s:mutate
-> có thể raw
~~~

Lý do: **embstr** tối ưu cho chuỗi ngắn, nhưng thao tác cập nhật có thể cần SDS linh hoạt hơn và chuyển sang raw. **Không phải cứ sau khi APPEND chuỗi vẫn ngắn thì tự quay lại embstr.**

Nếu dùng SET để thay thế toàn bộ value, Redis có thể tạo object mới và tự chọn encoding lần nữa; đó khác với việc đang sửa object cũ tại chỗ.

### 4.5. Bẫy khi tối ưu String

- Đừng ép mọi giá trị thành “số” chỉ để có int encoding; cần hợp đồng kiểu dữ liệu phù hợp.
- Không tối ưu bằng cách chia một String JSON thành nhiều String nhỏ nếu key metadata/TTL overhead lớn hơn lợi ích.
- Một String hàng MB không được Redis Cluster tự chia qua nhiều node; một key thuộc một slot.
- Nếu dùng **Bitfield/Bitmap**, việc SETBIT tại offset rất cao có thể làm String dài ra đáng kể.
- Nếu cần cập nhật vài trường độc lập và profile nhỏ, Hash listpack có thể tiết kiệm bộ nhớ, nhưng phải đánh đổi TTL từng trường và ngữ nghĩa API.

## 5. Hash: listpack → hashtable và ngưỡng số field/byte

### 5.1. Vì sao Hash nhỏ có thể rẻ hơn nhiều String key?

Giả sử một tài khoản có năm thuộc tính:

~~~text
user:42:name   = "An"
user:42:city   = "Hue"
user:42:tier   = "gold"
user:42:visits = "18"
user:42:lang   = "vi"
~~~

Lưu thành năm Redis key có overhead của năm entry trong keyspace, TTL/metadata riêng và cấp phát riêng. Nếu mô hình cho phép, có thể dùng **một Hash**:

~~~bash
redis-cli -p 6379 HSET lab:enc:user:42 \
  name An city Hue tier gold visits 18 lang vi
~~~

Với field và value nhỏ, Hash có thể nằm trong **listpack**, hạn chế nhiều pointer và overhead.

**Đánh đổi:** một Hash dùng một TTL cho toàn key trong các version cũ; từ Redis 7.4 có khả năng hash field expiration với những lệnh/chính sách liên quan. Không suy rằng nhóm các field lại luôn giữ nguyên ngữ nghĩa TTL, field-level ACL hoặc migration. Phải xét phiên bản và hợp đồng dữ liệu trước khi đổi schema.

### 5.2. Điều kiện listpack trên Redis 7.x

Hai ngưỡng quan trọng:

~~~conf
hash-max-listpack-entries 512
hash-max-listpack-value 64
~~~

Một Hash mới thường có thể dùng listpack khi:

1. **Số cặp field-value không vượt ngưỡng entries**.
2. **Độ dài byte của mỗi field hoặc value không vượt ngưỡng value**.

Chỉ cần **một field name hoặc một field value vượt giới hạn byte**, Redis có thể chuyển toàn Hash sang hashtable, dù tổng số field rất ít.

~~~mermaid
flowchart TD
    A["HSET trên Hash mới/đang listpack"] --> B{"Số field có vượt giới hạn?"}
    B -- "Có" --> H["Chuyển sang hashtable"]
    B -- "Không" --> C{"Bất kỳ field/value vượt ngưỡng byte?"}
    C -- "Có" --> H
    C -- "Không" --> L["Giữ listpack"]
    H --> D["Các HSET/HGET tiếp theo dùng Hash API như cũ"]
    L --> D
~~~

Không có command **HSET ... ENCODING listpack** để bắt buộc Redis giữ listpack khi dữ liệu không hợp lệ. Đừng sửa nội bộ file RDB/AOF hay dựa vào implementation detail như một định dạng public API.

### 5.3. Vượt ngưỡng entries

Ví dụ Redis lab cấu hình **hash-max-listpack-entries=4**:

~~~text
HSET lab:enc:h:count f1 v1 f2 v2 f3 v3 f4 v4
OBJECT ENCODING lab:enc:h:count
-> listpack (khi các field/value ngắn)

HSET lab:enc:h:count f5 v5
OBJECT ENCODING lab:enc:h:count
-> hashtable
~~~

**Năm** là số field phân biệt, không phải số lần HSET. Gọi lại HSET cùng field f1 không tạo field thứ sáu.

### 5.4. Vượt ngưỡng độ dài value hoặc field

Với cấu hình lab **hash-max-listpack-value=8**:

~~~text
HSET lab:enc:h:bytes id abc
OBJECT ENCODING lab:enc:h:bytes
-> listpack

HSET lab:enc:h:bytes description abcdefghi
OBJECT ENCODING lab:enc:h:bytes
-> hashtable (giá trị dài 9 byte ASCII)
~~~

Tên field **description** cũng dài hơn 8 byte, nên ví dụ trên có **hai lý do** làm chuyển đổi. Muốn kiểm chứng nguyên nhân chỉ do **value**, dùng field ngắn như **note**:

~~~text
HSET lab:enc:h:only-value id abc
HSET lab:enc:h:only-value note abcdefghi
-> hashtable do value 9 byte > 8
~~~

Để kiểm chứng **field name**:

~~~text
HSET lab:enc:h:only-field verylongf v
-> hashtable do tên field dài > 8 byte
~~~

Việc tách từng thử nghiệm giúp không quy kết sai nguyên nhân conversion.

### 5.5. Sau khi giảm số field, có quay về listpack không?

Ở mô hình Hash listpack/hashtable thông thường trên Redis 7.x:

~~~text
HSET ... f1..f5   -> đã chuyển hashtable
HDEL ... f5       -> còn 4 field
OBJECT ENCODING ... -> thường vẫn hashtable
~~~

**Không nên kỳ vọng Redis tự chuyển ngược hashtable về listpack ngay khi số field lại thấp hơn ngưỡng**. Redis thường thực hiện conversion theo chiều mở rộng khi thao tác làm representation gọn không còn phù hợp; giảm kích thước không tự hứa một lần tái cấu trúc về dạng gọn.

Đổi tham số CONFIG SET cũng không làm tất cả các Hash đã tồn tại được lập tức chuyển sang encoding mới. Nếu muốn đo lại trên cùng server, tạo **key lab mới** sau khi đổi config và so sánh.

### 5.6. Đánh đổi memory/CPU

**Listpack** tiết kiệm bộ nhớ với dữ liệu nhỏ và có locality tốt; tuy nhiên tìm field có thể cần duyệt dãy entry. Khi Hash rất lớn hoặc field/value dài, **hashtable** phù hợp hơn cho tra cứu theo field quy mô lớn dù overhead pointer/bucket cao hơn.

Không tăng **hash-max-listpack-entries** từ 512 lên hàng trăm nghìn chỉ để tất cả Hash của hệ thống không chuyển encoding. Conversion một cấu trúc quá lớn và tìm kiếm tuyến tính có thể làm latency p99 tăng mạnh. Benchmark theo số field, độ dài field, HGET/HSET/HDEL/HGETALL và concurrency thực tế.

### 5.7. Redis 8.10: compact hash/template là một lựa chọn mới

Từ **Redis Open Source 8.10**, một cơ chế **compact hashes** giúp nhiều Hash có **cùng tập tên field** chia sẻ template của field names, giảm overhead lặp lại ở những tập hàng nghìn hoặc hàng triệu Hash cùng schema.

Ví dụ:

~~~text
user:100  fields: name, country, tier, last_login
user:101  fields: name, country, tier, last_login
user:102  fields: name, country, tier, last_login
~~~

Nhiều field names lặp lại là cơ hội tối ưu; Hash với field names hoàn toàn ngẫu nhiên/khác nhau có thể **không hưởng lợi**, thậm chí tốn overhead template.

Tính năng có thể được kích hoạt qua **HIMPORT** hoặc chính sách tự chuyển (opt-in):

~~~conf
# Redis 8.10+; các tham số tự chuyển mặc định 0 (tắt).
hash-min-template-entries 3
hash-max-template-entries 20
~~~

Các tham số trên **chỉ minh họa khi có nhiều Hash cùng schema và triển khai Redis 8.10+**. Không chạy trên Redis 7.x hoặc mặc định áp dụng lên production. Trong cơ chế này:

- **hash-min-template-entries** đặt số field tối thiểu để xem xét auto-convert trên đường ghi.
- **hash-max-template-entries** giới hạn số field tối đa được xét; 0 có nghĩa không áp upper bound theo tài liệu.
- **hash-rdb-load-min-template-entries**, **hash-rdb-load-max-template-entries** và **hash-rdb-load-template-disassembly-threshold** liên quan chuyển đổi khi nạp RDB cũ, không đồng nhất với thao tác HSET.
- Hash có hash field expiration có thể **không đủ điều kiện auto-convert** theo giới hạn đã công bố.
- Một Hash đã chuyển thành compact hash có vòng đời/điều kiện chuyển đổi **khác** Hash listpack thông thường; không suy luận cơ chế tự quay lại plain Hash khi field thay đổi.

Theo dõi **INFO STATS hash_templates/hash_template_keys**, **INFO MEMORY used_memory_hash_templates** và MEMORY USAGE tùy version. Đây là **tính năng nâng cao**, không làm các ngưỡng listpack cổ điển vô nghĩa và không biến Hash thành giao dịch nhiều key.

## 6. Set: intset, listpack và hashtable

### 6.1. Set toàn số nguyên thường bắt đầu bằng intset

~~~text
SADD lab:enc:set:nums 1 2 3 4
OBJECT ENCODING lab:enc:set:nums
-> thường intset
~~~

**intset** lưu một tập số nguyên signed trong representation gọn; không cần một entry dict cho mỗi member khi Set nhỏ. Redis có thể dùng các độ rộng số nguyên khác nhau trong nội bộ intset và phải thay đổi representation khi thêm số nguyên cần miền giá trị rộng hơn.

Không phải mọi chuỗi ký tự giống số đều được nhận làm member integer: ví dụ **"001"** không nhất thiết tương đương biểu diễn chuẩn **"1"**. Redis Set là tập những giá trị phân biệt theo ngữ nghĩa bytes/serialization; không tự chuẩn hóa ID nghiệp vụ vì muốn intset.

### 6.2. Ngưỡng intset

~~~conf
set-max-intset-entries 512
~~~

Với Set gồm số nguyên biểu diễn phù hợp, khi số member vượt ngưỡng, Redis phải chuyển sang representation phù hợp cho Set lớn, thường là **hashtable**.

Lab đặt ngưỡng 4:

~~~text
SADD lab:enc:set:many-nums 1 2 3 4
-> intset

SADD lab:enc:set:many-nums 5
-> hashtable (vượt giới hạn intset lab)
~~~

Không nhầm giới hạn 512 **member** với số byte tối đa cho một số nguyên. Một member numeric có thể cần 64 bit, nhưng vẫn có thể được lưu trong intset nếu nằm trong phạm vi hỗ trợ và số member đủ nhỏ.

### 6.3. Set có chuỗi không phải số nguyên: listpack ở Redis 7.2+

Từ **Redis 7.2**, Set nhỏ chứa member chuỗi có thể được lưu bằng **listpack** nếu thỏa:

~~~conf
set-max-listpack-entries 128
set-max-listpack-value 64
~~~

Ví dụ:

~~~text
SADD lab:enc:set:tags red green blue
OBJECT ENCODING lab:enc:set:tags
-> listpack trên Redis 7.2+ với ngưỡng phù hợp
~~~

Trong Redis ≤7.1, Set không hoàn toàn là số nguyên thường chuyển sang **hashtable**; **không** dùng kết quả trên Redis 7.4 để kết luận Redis 6.2 có Set listpack.

### 6.4. Từ intset khi thêm phần tử không phải số nguyên

~~~text
SADD lab:enc:set:mixed 1 2
-> intset

SADD lab:enc:set:mixed admin
-> listpack hoặc hashtable tùy Redis version/ngưỡng/độ dài member
~~~

Trên Redis 7.2+, nếu Set nhỏ và member nằm trong giới hạn listpack, có thể chuyển sang **listpack**. Nếu vượt giới hạn tương ứng hoặc không có Set listpack trong version, **hashtable** là lựa chọn phổ biến.

Trong ứng dụng Java, một lần SADD thêm một role/code chuỗi có thể khiến một Set trước đó intset chuyển encoding. Đây là lý do cần quan sát **phân phối giá trị thực** thay vì chỉ ước lượng số member.

### 6.5. Ngưỡng cho Set listpack

Lab đặt:

~~~conf
set-max-listpack-entries 4
set-max-listpack-value 8
~~~

Khi Set có năm chuỗi ngắn khác nhau hoặc một member vượt 8 byte, Redis có thể chuyển sang hashtable:

~~~text
SADD lab:enc:set:tags a b c d
-> listpack

SADD lab:enc:set:tags e
-> hashtable
~~~

Với Set, **member trùng không làm tăng cardinality**, do đó việc SADD lại **a** không tạo thành phần tử thứ năm.

### 6.6. Không tin vào ngưỡng như một ràng buộc nghiệp vụ

**set-max-intset-entries** và **set-max-listpack-entries/value** không cấm thêm member mới. Redis chuyển encoding để hỗ trợ tập lớn. Khi tiến tới **maxmemory** hoặc memory allocation thất bại, lệnh có thể bị từ chối/evict theo chính sách, nhưng đó là vấn đề khác.

Một Set hàng triệu member có thể tiêu thụ nhiều RAM và tạo lệnh **SMEMBERS** trả dữ liệu rất lớn dù đã được chuyển sang hashtable. Dùng **SSCAN** cho duyệt có kiểm soát và theo dõi cardinality/thời gian xử lý.

### 6.7. Đừng lấy encoding làm bằng chứng thứ tự phần tử

Set **không bảo đảm thứ tự duyệt** trong hợp đồng API. Listpack có biểu diễn tuần tự nhưng sau conversion sang hashtable, thứ tự quan sát có thể đổi; ngay từ đầu ứng dụng không được dựa vào thứ tự SMEMBERS để làm logic ranking hoặc pagination.

## 7. Sorted Set: listpack → skiplist và index băm

### 7.1. Vì sao Sorted Set cần biểu diễn khác?

Sorted Set lưu mỗi **member duy nhất** cùng **score**; các lệnh ZRANGE, ZRANK, ZADD, ZREM, ZSCORE và ZRANGEBYSCORE dựa vào việc giữ thứ tự.

Với tập nhỏ, Redis có thể dùng **listpack** vì chi phí metadata thấp; với tập lớn, Redis dùng representation thường được báo bởi OBJECT ENCODING là **skiplist**. Bên trong đó có tổ chức phục vụ tìm member theo hash/index và duy trì thứ tự theo score/member, không phải chỉ một danh sách nối đơn giản.

### 7.2. Ngưỡng listpack của Sorted Set

~~~conf
zset-max-listpack-entries 128
zset-max-listpack-value 64
~~~

Điều kiện là số member và độ dài byte member phù hợp. **Không nhầm tham số value với độ dài chuỗi biểu diễn score**; score là giá trị số phù hợp với API Sorted Set.

Ví dụ lab đặt ngưỡng entries=4:

~~~text
ZADD lab:enc:zset:rank 10 alice 20 bob 30 carol 40 dave
OBJECT ENCODING lab:enc:zset:rank
-> listpack

ZADD lab:enc:zset:rank 50 erin
OBJECT ENCODING lab:enc:zset:rank
-> skiplist
~~~

### 7.3. Vượt giới hạn byte của member

Với **zset-max-listpack-value=8**:

~~~text
ZADD lab:enc:zset:bigmember 1 alice
-> listpack

ZADD lab:enc:zset:bigmember 2 longusername
-> skiplist
~~~

Chỉ cần **một member đủ dài** để loại khả năng dùng listpack. Cẩn thận member có emoji, dấu tiếng Việt hoặc UUID: kích thước tính theo **bytes**, không phải số ký tự hiển thị.

### 7.4. ZADD cập nhật score không tăng cardinality

~~~text
ZADD rank 10 alice
ZADD rank 99 alice
ZCARD rank -> 1
~~~

Hai lần ZADD cùng member chỉ sửa score, không tạo member mới. Conversion theo ngưỡng entries cần xét **ZCARD thực**, không phải tổng số sự kiện ZADD từ ứng dụng.

### 7.5. Conversion không phải thay đổi contract sắp xếp

Sau khi chuyển listpack → skiplist, Redis vẫn giữ ngữ nghĩa score/member ordering của Sorted Set. Tuy nhiên:

- Độ trễ **tại lệnh khiến conversion** có thể cao hơn những ZADD bình thường.
- Dung lượng RAM có thể tăng do index/metadata.
- Đọc nhiều phần tử lớn vẫn có chi phí scan/response/network.
- Không dựa vào việc ZREM làm số phần tử giảm rồi Redis tự quay về listpack.

Khi một leaderboard nhanh chóng vượt ngưỡng và luôn có hàng chục nghìn member, việc cố giữ listpack quá lớn thường là tối ưu sai hướng. Cần benchmark **ZADD, ZRANK, ZRANGE, ZREM**, memory và latency với workload thật.

## 8. List: quicklist gồm các node listpack, không phải một listpack khổng lồ

### 8.1. Quicklist giải quyết vấn đề gì?

Redis List hỗ trợ LPUSH, RPUSH, LPOP, RPOP, LRANGE, LTRIM và các thao tác hàng đợi. Nếu lưu toàn bộ List dài hàng triệu phần tử trong **một dãy liên tiếp**, các thao tác chèn/xóa giữa dãy hoặc realloc có thể trở nên tốn kém.

Redis hiện đại tổ chức List bằng **quicklist**: một chuỗi node, mỗi node chứa **một listpack** (Redis 7+; phiên bản cũ có thể là ziplist). Nhờ vậy, Redis có thể giữ nhiều phần tử gần nhau để tiết kiệm overhead mà vẫn hỗ trợ thao tác hai đầu hiệu quả.

~~~mermaid
flowchart LR
    H["Quicklist head"] --> N1["Node 1: listpack"]
    N1 --> N2["Node 2: listpack"]
    N2 --> N3["Node 3: listpack"]
    N3 --> T["Quicklist tail"]
    N1 -.-> V1["a, b, c"]
    N2 -.-> V2["d, e, f, g"]
    N3 -.-> V3["h, i"]
~~~

**OBJECT ENCODING list-key** thường trả **quicklist**, không phải “listpack”, ngay cả khi List chỉ có một vài phần tử. Không dùng danh sách nhỏ để kỳ vọng Redis 7.4 trả listpack ở cấp top-level List.

### 8.2. list-max-listpack-size điều khiển kích thước mỗi node

~~~conf
list-max-listpack-size -2
~~~

Giá trị của tham số có hai nhóm:

| Giá trị | Ý nghĩa thường gặp trong Redis 7.x |
| --- | --- |
| **-1** | Node listpack tối đa khoảng **4 KiB** |
| **-2** | Node listpack tối đa khoảng **8 KiB** |
| **-3** | Node listpack tối đa khoảng **16 KiB** |
| **-4** | Node listpack tối đa khoảng **32 KiB** |
| **-5** | Node listpack tối đa khoảng **64 KiB** |
| **Giá trị dương** | Giới hạn **số phần tử trên mỗi node**, không phải số byte |

Các byte size là quy ước cấu hình thực tế cho node, không phải hứa mỗi node sẽ có đúng từng ấy byte bất kể phần tử dài thế nào. **-2 thường là lựa chọn tham chiếu**, nhưng phải đo theo workload.

Một List chứa 1.000 phần tử không “chuyển sang hashtable” khi vượt 512 như Hash. Thay vào đó, Redis có thể sử dụng **nhiều node quicklist**.

### 8.3. list-compress-depth: nén các node ở giữa

~~~conf
list-compress-depth 0
~~~

Giá trị **0** thường nghĩa là **không nén node quicklist**. Với depth dương, Redis có thể **giữ số node tương ứng ở mỗi đầu không nén**, còn những node ở giữa được phép nén theo cơ chế nội bộ.

Ví dụ ý tưởng với depth=1:

~~~text
[head node: không nén]
[middle node: có thể nén]
[middle node: có thể nén]
[tail node: không nén]
~~~

Điều này có thể giúp tiết kiệm RAM cho List dài nhưng tăng CPU giải nén/nén khi truy cập những phần tử ở giữa. Đừng đặt list-compress-depth cao rồi cho rằng sẽ nén tất cả node; tăng depth thường **giữ nhiều node ở đầu/cuối không nén hơn**.

### 8.4. Đánh đổi theo kiểu truy cập List

| Workload | Cấu hình/hướng cân nhắc |
| --- | --- |
| Queue chủ yếu LPUSH/RPOP hoặc RPUSH/LPOP | Quicklist giữ đầu/cuối thuận tiện |
| LRANGE lấy toàn bộ List dài | Trả nhiều dữ liệu, có thể CPU/network cao |
| LINDEX truy cập giữa List rất thường xuyên | Độ sâu List và nén node ảnh hưởng latency |
| List có phần tử rất lớn | Một số node không thể chứa nhiều phần tử; đo RAM/fragmentation |
| List lưu job có TTL riêng từng job | TTL ở key cấp List không tự là TTL cho từng element |
| Queue đáng tin cậy cần ACK/reclaim | Cân nhắc Stream consumer group hoặc thiết kế queue có trạng thái |

Đừng tối ưu **list-max-listpack-size** mà bỏ qua **độ dài List, payload trung bình, cách trim, tần suất pop và độ trễ p99**.

## 9. Streams: radix tree và những listpack node bên trong

### 9.1. Stream không phải một List thông thường

Redis Streams lưu các entry theo ID có thứ tự, hỗ trợ XADD, XRANGE, XREAD, XREADGROUP, XACK, XTRIM và consumer groups. Redis dùng cấu trúc **radix tree** với những node chứa **listpack** để tổ chức nhiều entry theo ID và hỗ trợ quản lý dữ liệu.

~~~text
Stream key: events:payments
  radix tree / index
     |- node listpack A: nhiều entry ID liên tiếp
     |- node listpack B: nhiều entry ID liên tiếp
     |- node listpack C: nhiều entry ID liên tiếp
  consumer groups / PEL / metadata liên quan
~~~

OBJECT ENCODING của Stream thường trả **stream**. Việc dữ liệu node được lưu bằng listpack **không có nghĩa** OBJECT ENCODING trả listpack hay dùng cấu hình hash-max-listpack-entries.

### 9.2. Các ngưỡng Stream

~~~conf
stream-node-max-bytes 4096
stream-node-max-entries 100
~~~

Đây là các giá trị tham chiếu thường gặp trong Redis config; cần kiểm tra phiên bản/cấu hình thực. Chúng điều khiển khi nào Redis cần tạo node mới thay vì nhét thêm nhiều entry vào cùng node:

- **stream-node-max-bytes**: kích thước mục tiêu/giới hạn node theo byte.
- **stream-node-max-entries**: số entry tối đa mục tiêu trong một node.

**Không phải giới hạn tổng số entry của Stream.** Một Stream có thể có hàng triệu entry, được chia thành nhiều node; không có “Redis chỉ lưu tối đa 100 message trong Stream”.

Một entry rất lớn vẫn có thể làm node có kích thước khác thông thường; không nên suy đơn giản rằng 4096 bytes chắc chắn là kích thước thực của mọi node.

### 9.3. XTRIM và XADD MAXLEN ảnh hưởng memory lifecycle

~~~text
XADD lab:enc:stream MAXLEN ~ 1000 * type click user u42
~~~

**MAXLEN ~** cho phép cắt xấp xỉ, có thể giữ nhiều hơn số đích tại một thời điểm để tối ưu việc bỏ các node hoàn chỉnh; các thao tác trim cũng có thể bị giới hạn bởi chính sách lệnh/phiên bản.

Đừng suy rằng sau lệnh trên **XLEN luôn đúng 1000**. Nếu cần giới hạn chính xác, phải xem semantics của trimming chính xác và đánh đổi chi phí CPU. Một Stream tăng mãi sẽ dùng thêm RAM dù các entry bên trong được nén gọn.

### 9.4. Consumer group có overhead riêng

Khi XREADGROUP nhận entry, Redis có thể tạo metadata trong **Pending Entries List (PEL)** cho đến khi ACK. Do đó:

~~~text
XLEN stream = 1000
XPENDING stream group = 200
~~~

Hai con số diễn tả **số entry đang lưu** và **số entry pending**, không thể cộng/trừ đơn giản để biết RAM thực của Stream. PEL và group/consumer metadata cần bộ nhớ riêng, thường không thể suy từ kích thước payload message.

Nếu ứng dụng trim/xóa entry trong khi vẫn còn pending, điều đó có thể ảnh hưởng khả năng xử lý lại dữ liệu. Cần thiết kế retention và recovery phù hợp, không trim chỉ vì muốn ép MEMORY USAGE thấp.

### 9.5. Khi nào điều chỉnh stream-node-max-*?

Chỉ cân nhắc khi:

- Đã đo số entry/node, payload size, tốc độ XADD, XREADGROUP và trimming.
- Có dữ liệu cho thấy overhead node/CPU đang là nút thắt.
- Có benchmark trước/sau trên dataset gần production.
- Có rollback và chính sách quan sát load/replication/latency.

Không đặt node thành vài MB để “tiết kiệm overhead” mà bỏ qua việc thao tác trim, replication, fork/CoW và latency có thể trở nên khó dự đoán.

## 10. Các kiểu dữ liệu đặc biệt và biểu diễn không thuộc bảng ngưỡng Hash/ZSet

### 10.1. HyperLogLog: sparse và dense

HyperLogLog dùng để ước lượng cardinality với sai số thống kê. Redis có representation sparse tiết kiệm RAM khi còn phù hợp và dense representation khi độ phức tạp tăng. Tham số **hll-sparse-max-bytes** có thể liên quan ngưỡng sparse theo version.

~~~bash
redis-cli -p 6379 PFADD lab:enc:hll user42 user43 user44
redis-cli -p 6379 PFCOUNT lab:enc:hll
redis-cli -p 6379 MEMORY USAGE lab:enc:hll
~~~

Đừng dùng HLL thay Set nếu nghiệp vụ cần truy xuất từng member chính xác: PFCOUNT trả ước lượng và HLL không phải bộ sưu tập có thể liệt kê chính xác tất cả member.

### 10.2. Bitmap/Bitfield và String

~~~bash
redis-cli -p 6379 SETBIT lab:enc:bitmap 1024 1
redis-cli -p 6379 BITCOUNT lab:enc:bitmap
redis-cli -p 6379 TYPE lab:enc:bitmap
~~~

TYPE vẫn là **string**. Giá trị String có thể được kéo dài để lưu bit ở offset được chỉ định; đặt một bit ở offset cực cao trên production có thể gây cấp phát bộ nhớ lớn.

### 10.3. Geospatial và Sorted Set

Redis GEO commands thường sử dụng representation **Sorted Set** để mã hóa vị trí. Khi quan sát OBJECT ENCODING, có thể thấy các tên encoding tương ứng với ZSet, không phải một lớp encoding “geo” độc lập trên mọi phiên bản.

### 10.4. Modules/Redis 8.x và data types mới

Redis JSON, Search, Vector Sets, TimeSeries hoặc modules chuyên biệt có thể dùng representation khác và chỉ số MEMORY USAGE khác. Không dùng bảng ngưỡng Hash/Set/ZSet để suy memory của một JSON index hoặc vector index. Với Redis 8.10+, compact hashes còn tạo thêm metadata chia sẻ theo template; **MEMORY USAGE một key có thể bao gồm phần phân bổ chi phí template theo thuật toán version đó**.

**Kết luận phần này:** cấu trúc con dùng listpack **không đồng nghĩa Redis TYPE là List**; mỗi kiểu logic có encoding, ngưỡng và overhead riêng.

## 11. Ngưỡng chuyển đổi: vì sao thường “mở rộng một chiều”?

### 11.1. Một thao tác có thể gây chuyển đổi toàn object

Xét Hash với ngưỡng entries=4:

~~~text
HSET key f1 v1 f2 v2 f3 v3 f4 v4
OBJECT ENCODING key -> listpack

HSET key f5 v5
OBJECT ENCODING key -> hashtable
~~~

Redis cần xây representation mới, chuyển các phần tử có sẵn và cập nhật object. Lệnh HSET thứ năm có thể tốn thêm CPU/memory **ngay lúc vượt ngưỡng**. Đây là một **latency cliff** có thể thấy khi ứng dụng liên tục tạo object gần ranh giới.

### 11.2. Conversion không tự rollback khi xóa phần tử

~~~text
HDEL key f5
HLEN key -> 4
OBJECT ENCODING key -> thường vẫn hashtable
~~~

Redis không nhất thiết chuyển ngược sang listpack khi kích thước xuống dưới ngưỡng. Điều này tránh nhiều lần xây lại cấu trúc khi object dao động quanh ranh giới, nhưng nghĩa là **vì sao cùng HLEN mà hai key tiêu thụ RAM khác nhau** còn phụ thuộc lịch sử thao tác.

Không dựa vào một rule “HLEN ≤ 512 thì encoding chắc chắn listpack” cho **mọi Hash đang tồn tại**; chỉ nên đọc như điều kiện áp dụng khi Redis lựa chọn/duy trì encoding gọn.

### 11.3. Thay CONFIG SET không lập tức tái mã hóa toàn database

Ví dụ:

~~~text
CONFIG SET hash-max-listpack-entries 1000
~~~

Trên server hỗ trợ runtime config, thay đổi có thể ảnh hưởng quyết định của Redis đối với **những thao tác sau**, nhưng không có nghĩa mọi Hash lớn đang hashtable đều lập tức được thu nhỏ về listpack. Tránh chạy CONFIG SET trực tiếp trên production để “ép tiết kiệm RAM” khi chưa đo.

Nếu muốn so sánh encoding ở hai cấu hình, dùng **instance test độc lập** hoặc tạo key mới sau khi đổi, cùng lượng dữ liệu và cùng trình tự ghi.

### 11.4. Không phải mọi encoding có một cặp ngưỡng

| Kiểu | Điều kiện/chính sách điển hình | Chú ý |
| --- | --- | --- |
| String | int/embstr/raw, ranh giới embstr theo bytes | Không có “string-max-listpack-entries” |
| Hash | entries và độ dài field/value | Một field/value lớn có thể ép chuyển |
| Set | số integer members; chuỗi theo entries/value ở 7.2+ | Cardinality khác số lần SADD |
| ZSet | số member và byte member | Score update không tăng cardinality |
| List | kích thước **mỗi quicklist node** và compression depth | Không chuyển toàn List thành hashtable vì dài |
| Stream | ngưỡng chia **node radix/listpack** | Không giới hạn tổng XLEN |
| Compact Hash 8.10 | template field-set và các tham số opt-in | Có điều kiện chuyển và memory accounting riêng |

### 11.5. Lưu ý về binary, Unicode và phiên bản

Ngưỡng “64” trong **hash-max-listpack-value** hoặc **zset-max-listpack-value** nghĩa là **64 byte** của member/field/value, không phải 64 ký tự Unicode. Nếu Java dùng UTF-8, một ký tự tiếng Việt có dấu có thể dài hơn một byte; emoji còn nhiều byte hơn.

Serializer khác nhau có thể tạo dữ liệu binary dài hơn payload logic, khiến object vượt ngưỡng sớm. Để giải thích một conversion bất ngờ, kiểm tra **byte thực do client gửi**, không chỉ chuỗi Java được log.

## 12. Quan sát thực tế: TYPE, OBJECT ENCODING và MEMORY USAGE

### 12.1. Ba câu hỏi cần ba nhóm lệnh khác nhau

| Câu hỏi | Lệnh | Ví dụ kết quả |
| --- | --- | --- |
| Key có kiểu logic nào? | **TYPE key** | hash, list, string |
| Redis đang mã hóa value ra sao? | **OBJECT ENCODING key** | listpack, hashtable, quicklist |
| Key và value chiếm bao nhiêu byte theo ước lượng Redis? | **MEMORY USAGE key** | một số nguyên byte |
| Có bao nhiêu member/field? | **HLEN, SCARD, ZCARD, LLEN, XLEN** | số phần tử |
| TTL còn bao nhiêu? | **TTL/PTTL key** | thời gian hoặc sentinel |
| Toàn Redis tiêu thụ bộ nhớ thế nào? | **INFO memory**, **MEMORY STATS** | allocator/RSS/overhead |

Ví dụ:

~~~bash
redis-cli -p 6379 TYPE lab:enc:user:42
redis-cli -p 6379 OBJECT ENCODING lab:enc:user:42
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42
redis-cli -p 6379 HLEN lab:enc:user:42
redis-cli -p 6379 TTL lab:enc:user:42
~~~

**OBJECT ENCODING** trả null/nil nếu key không tồn tại. Không coi null là encoding đặc biệt hoặc kết luận Redis đã chuyển từ hashtable sang null vì tự tối ưu; có thể key đã hết TTL, bị DEL hoặc bị evict.

### 12.2. MEMORY USAGE có cả overhead, không chỉ payload

MEMORY USAGE tính lượng bộ nhớ cho key/value cùng chi phí dữ liệu quản trị liên quan theo cách Redis version hiện hành đo được. Hai String có payload cùng độ dài nhưng encoding/allocator khác nhau có thể có MEMORY USAGE khác.

Không nhân máy móc kết quả của một key lab với một triệu rồi cho rằng đó chính xác là RAM production:

- Chi phí hashtable khi tăng kích thước có thể không tuyến tính ở mọi thời điểm.
- Allocator phân lớp kích thước và fragmentation.
- TTL, Redis key name, encoding, module, tracking, replica buffers làm thay đổi tổng.
- Redis version/kiến trúc và cách cấp phát khác nhau.

Nên lấy **phân phối MEMORY USAGE từ mẫu đại diện**, đo toàn node và dự phòng headroom.

### 12.3. MEMORY USAGE SAMPLES cho container type

~~~bash
# Mẫu 5 nested elements (mặc định).
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42

# Với loại dữ liệu hỗ trợ sampling, SAMPLES 0 duyệt toàn bộ nested values.
redis-cli -p 6379 MEMORY USAGE lab:enc:user:42 SAMPLES 0
~~~

Với aggregate type, Redis có thể lấy mẫu một số phần tử bên trong rồi ước lượng tổng. **SAMPLES 0** yêu cầu lấy toàn bộ nested values để có kết quả chính xác hơn theo cơ chế đo của Redis, nhưng có thể tốn CPU trên key rất lớn. **Không quét hàng loạt tất cả key với SAMPLES 0 trên production giờ cao điểm**.

### 12.4. INFO memory và sự khác biệt giữa used_memory, RSS

~~~bash
redis-cli -p 6379 INFO memory
redis-cli -p 6379 MEMORY STATS
redis-cli -p 6379 MEMORY DOCTOR
~~~

Những chỉ số thường gặp:

| Tên chỉ số | Ý nghĩa |
| --- | --- |
| **used_memory** | Bộ nhớ Redis đã cấp phát qua allocator |
| **used_memory_rss** | Resident memory được OS ghi nhận cho process |
| **used_memory_peak** | Mốc cấp phát cao nhất từng ghi nhận |
| **used_memory_overhead** | Chi phí metadata/overhead theo Redis |
| **used_memory_dataset** | Phần dữ liệu dataset theo cách Redis phân loại |
| **mem_fragmentation_ratio** | Tỷ lệ phản ánh chênh lệch giữa RSS và memory; cần diễn giải thận trọng |
| **allocator_frag_ratio/bytes** | Tín hiệu fragmentation bên allocator |
| **allocator_rss_ratio/bytes** | Chênh lệch liên quan allocator active/resident |

Ví dụ một server từng có 8 GiB dữ liệu rồi DEL bớt còn 3 GiB, **used_memory** có thể giảm nhưng **used_memory_rss** vẫn cao do allocator giữ pages để tái sử dụng. Vì vậy:

~~~text
RSS cao sau DEL
    != chắc chắn Redis còn 8 GiB key sống
    != chắc chắn memory leak
    != chứng minh encoding đang hashtable
~~~

Cần xem peak memory, allocator stats, memory churn, fork child, page cache và cách OS cấp phát. Không restart Redis chỉ để “lấy lại RAM” khi chưa cân nhắc persistence, failover, cache warm-up và availability.

### 12.5. Dùng redis-cli --bigkeys và --memkeys đúng cách

Một số phiên bản redis-cli hỗ trợ các chế độ:

~~~bash
redis-cli -p 6379 --bigkeys
redis-cli -p 6379 --memkeys
~~~

Chúng có thể dùng **SCAN** để tìm những key lớn/theo bộ nhớ, nhưng vẫn tạo **nhiều request** và tốn tài nguyên trên dataset lớn. Cú pháp/khả năng hỗ trợ tùy phiên bản CLI. Không dùng **KEYS \*** trên production chỉ để lấy mẫu encoding vì có thể gây tải trên main thread.

Phương án quan sát an toàn hơn:

1. Lấy mẫu một số key theo schema đã biết, tránh lộ dữ liệu nhạy cảm.
2. Ghi nhận **TYPE, HLEN/SCARD/ZCARD/LLEN/XLEN, MEMORY USAGE, OBJECT ENCODING**.
3. Phân nhóm theo version/TTL/bytes, so sánh p50/p95/p99 kích thước.
4. Chỉ mở rộng sampling khi đã đánh giá ảnh hưởng CPU và network.
5. Không chạy CONFIG SET/FLUSHALL/DEBUG OBJECT trên production để debug encoding.

### 12.6. Các chỉ số cần theo thời gian, không phải một lần đo

Giá trị OBJECT ENCODING của một key có thể khác giữa hai lần quan sát nếu:

- Một writer thêm field/member làm vượt ngưỡng.
- Key cũ đã expire/evict rồi được tạo lại từ đầu.
- RESTORE/RDB import tạo object phù hợp với version/setting đang chạy.
- Application thay đổi serialization hoặc lưu dữ liệu dài hơn.

Một snapshot MEMORY USAGE duy nhất không chứng minh memory ổn định. Kết hợp số key tạo/xóa theo thời gian, dung lượng trung bình, DB keyspace, cache hit ratio, eviction, fragmentation và latency.

## 13. Encoding khác maxmemory, eviction và expiration

### 13.1. Ba câu hỏi khác nhau

**Encoding:** Redis biểu diễn **một value đang tồn tại** như thế nào?

**Eviction:** Redis được phép **loại bỏ những key nào** khi chịu áp lực maxmemory?

**Expiration:** Key có **TTL** thì Redis xử lý khi hết thời hạn ra sao?

~~~mermaid
flowchart TD
    A["Redis có key/value trong RAM"] --> B["Encoding: listpack, hashtable, raw ..."]
    A --> C["TTL: key hết hạn hay còn hiệu lực?"]
    A --> D["maxmemory-policy: có evict key khi thiếu memory không?"]
    B --> E["Thay đổi footprint và CPU"]
    C --> F["Key có thể biến mất do expiration"]
    D --> G["Key có thể bị eviction hoặc lệnh ghi bị từ chối"]
~~~

Việc Hash chuyển listpack → hashtable **không phải một sự kiện eviction**; nó vẫn là cùng key nếu thao tác thành công. Việc key bị evict/expire **không phải chuyển encoding** — key có thể không còn nữa.

### 13.2. maxmemory là giới hạn ở cấp Redis instance/node

~~~conf
maxmemory 512mb
maxmemory-policy allkeys-lru
~~~

Đây chỉ là **cấu hình minh họa cho cache lab**, không phải khuyến nghị mặc định. Khi vượt ngân sách theo cơ chế maxmemory, Redis có thể evict hoặc từ chối các lệnh tăng bộ nhớ tùy policy.

**maxmemory không phải giới hạn tuyệt đối cho toàn RSS của máy**. Còn client/replication buffers, allocator fragmentation, fork/CoW, modules và overhead hệ điều hành. Một node maxmemory=512 MB trong container RAM limit 512 MB vẫn có thể gặp OOM nếu không có headroom.

### 13.3. Một số maxmemory-policy thường dùng

| Policy | Hành vi khái quát | Điểm cần nhớ |
| --- | --- | --- |
| **noeviction** | Không evict key để giải phóng memory; ghi có thể bị từ chối khi hết ngân sách | Phù hợp khi tự quản trị capacity, nhưng có thể gây lỗi ghi |
| **allkeys-lru** | Chọn key ít được dùng gần đây (ước lượng LRU) từ toàn keyspace | Thường phù hợp cache |
| **allkeys-lfu** | Chọn theo tần suất truy cập (ước lượng LFU) | Cần xét workload và tham số LFU |
| **allkeys-random** | Chọn ngẫu nhiên trong toàn keyspace | Không tối ưu locality |
| **volatile-lru** | Chỉ xét key có expiration | Có thể không có ứng viên nếu không đặt TTL |
| **volatile-ttl** | Ưu tiên theo TTL gần hết trong nhóm có TTL | Không thay thế chiến lược TTL nghiệp vụ |

Redis cũng có các biến thể khác, và các version mới có thể bổ sung eviction policies. Hãy kiểm tra **CONFIG GET maxmemory-policy** trên Redis version/managed provider; không coi bảng này là danh sách đầy đủ bất biến.

### 13.4. Encoding gọn giúp trì hoãn áp lực memory, không làm mất nhu cầu eviction

Nếu một triệu Hash nhỏ chuyển sang listpack tiết kiệm RAM đáng kể, tỷ lệ **used_memory/maxmemory** giảm, Redis có thể cần evict ít key hơn. Tuy nhiên:

- Khi Hash lớn dần và chuyển hashtable, footprint có thể tăng nhanh.
- Cache hit ratio, TTL và loại key được evict mới quyết định hiệu quả cache.
- Nếu một key hot rất lớn, encoding tối ưu không làm Redis tách nó giữa nhiều Cluster primary.
- Giảm RAM có thể đổi lấy CPU cao, làm latency xấu dù eviction giảm.

Đánh giá cả **mem_saved, throughput, p95/p99, CPU, eviction rate, cache hit ratio và thời gian phục hồi** thay vì chỉ nhìn used_memory.

### 13.5. Khi Redis trả OOM, không nên “cứ tăng ngưỡng listpack”

Lỗi kiểu:

~~~text
OOM command not allowed when used memory > 'maxmemory'
~~~

có thể do node hết ngân sách hoặc không có key đủ điều kiện eviction, không nhất thiết do Hash dùng hashtable. Các bước phân tích:

1. Xác nhận maxmemory/policy, memory metrics, evicted_keys.
2. Xác định loại key lớn, tốc độ tạo key và TTL.
3. Kiểm tra workload tăng kích thước cấu trúc vô hạn (SMEMBERS/Stream/XADD/Hash nhiều field).
4. Đánh giá memory fragmentation, buffers, Redis version.
5. Chỉ sau đó cân nhắc schema/encoding tuning hoặc tăng capacity.

Không đổi **noeviction** sang allkeys-lru cho Redis giữ dữ liệu nghiệp vụ quan trọng chỉ để tạm hết lỗi; chính sách đó có thể xóa những key mà ứng dụng coi là cần tồn tại.

### 13.6. Replication/persistence cũng tiêu thụ RAM

RDB BGSAVE và AOF rewrite có thể fork child, tạo **copy-on-write** khi Redis đang ghi mạnh. Replica lag có thể làm replication buffers tăng. Việc tăng ngưỡng giữ listpack rất lớn có thể thay đổi CPU/CoW trong quá trình snapshot/replication.

Mỗi primary Redis Cluster có maxmemory, key distribution và workload của riêng nó. Không lấy tổng RAM Cluster chia đều cho số node rồi cho rằng các key cùng hash tag sẽ tự cân bằng.

### 13.7. TTL không tính theo Hash field trừ khi có tính năng hỗ trợ riêng

Ở mô hình Hash truyền thống, **EXPIRE key** đặt TTL cho toàn Redis key, không cho từng field; Redis từ 7.4 có các lệnh hash-field expiration trong những trường hợp được hỗ trợ. Nếu tận dụng Hash listpack để gom nhiều session/cache object độc lập vào một key, cần thiết kế lại chính sách expiration/eviction:

- Một key bị evict có thể làm mất **toàn bộ field** gom bên trong.
- TTL ở key ngoài có thể không phản ánh thời hạn từng đối tượng.
- Field expiration hỗ trợ ở phiên bản mới có điều kiện riêng, không được suy là API giống key TTL trên mọi Redis service.

Không giảm overhead bằng cách gom quá nhiều đối tượng không liên quan vào một Hash rồi làm mất khả năng evict/expire từng đối tượng phù hợp.

## 14. Thực hành: tái hiện chuyển encoding trên Redis lab

### 14.1. Chuẩn bị môi trường độc lập và phiên bản đúng

Lab dùng **Redis Open Source 7.4** trong Docker để có listpack cho Hash/ZSet/Set và các tham số ngưỡng ổn định cho ví dụ. Một Redis khác phiên bản có thể thay đổi tên encoding/default. Các lệnh chạy trong **Bash, WSL hoặc shell tương thích**; nếu dùng PowerShell, cách quote/escape hoặc xuống dòng có thể khác.

Chỉ dùng các key **lab:enc:** và một container mới, không chạy **CONFIG SET**, **FLUSHALL**, **KEYS \*** hoặc script bulk write trên production.

Mục tiêu:

1. Giảm ngưỡng chỉ trong container lab để dễ vượt qua bằng 5 field/member.
2. Đọc TYPE, OBJECT ENCODING, MEMORY USAGE **trước và sau** thao tác.
3. Kiểm tra rằng Redis vẫn giữ API/giá trị sau chuyển đổi.
4. Phân biệt conversion theo entries, byte length và tính nguyên vẹn numeric.
5. Không suy kết quả một thí nghiệm nhỏ thành SLA production.

### 14.2. Khởi động một Redis riêng tại localhost:6386

~~~bash
# Chỉ thực hiện nếu tên container và cổng 6386 chưa được dùng.
docker run -d --name lab-redis-enc \
  -p 127.0.0.1:6386:6379 \
  redis:7.4 redis-server \
  --save "" --appendonly no \
  --hash-max-listpack-entries 4 \
  --hash-max-listpack-value 8 \
  --zset-max-listpack-entries 4 \
  --zset-max-listpack-value 8 \
  --set-max-intset-entries 4 \
  --set-max-listpack-entries 4 \
  --set-max-listpack-value 8 \
  --list-max-listpack-size -2 \
  --list-compress-depth 0 \
  --stream-node-max-bytes 4096 \
  --stream-node-max-entries 100
~~~

Container không mount volume bền; đây là một instance test có thể xóa sau bài học. **Không đặt container trên máy dùng chung rồi vô tình ghi đè Redis thật**. Các port 6386/6379 là ví dụ, không phải yêu cầu cố định của Redis.

Kiểm tra version/config:

~~~bash
docker exec lab-redis-enc redis-cli PING
docker exec lab-redis-enc redis-cli INFO server
docker exec lab-redis-enc redis-cli CONFIG GET hash-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET hash-max-listpack-value
docker exec lab-redis-enc redis-cli CONFIG GET zset-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET set-max-listpack-entries
docker exec lab-redis-enc redis-cli CONFIG GET set-max-intset-entries
~~~

Kỳ vọng PING trả PONG, version thuộc Redis 7.4 và ngưỡng lab đúng 4/8. Nếu không, kiểm tra log container và image thật, không tiếp tục dựa trên output từ endpoint khác.

### 14.3. String: int, embstr, raw

~~~bash
docker exec lab-redis-enc redis-cli SET lab:enc:string:int 123
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:int

docker exec lab-redis-enc redis-cli SET lab:enc:string:small abc
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:small

docker exec lab-redis-enc redis-cli SET lab:enc:string:large abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:large
~~~

Kỳ vọng trên Redis 7.4 lab thông thường:

| Key | Encoding thường thấy | Nguyên nhân |
| --- | --- | --- |
| **lab:enc:string:int** | int | Giá trị 123 có thể dùng biểu diễn số nguyên |
| **lab:enc:string:small** | embstr | Chuỗi ngắn ASCII |
| **lab:enc:string:large** | raw | Chuỗi ASCII dài hơn ngưỡng embstr |

Quan sát thay đổi khi APPEND:

~~~bash
docker exec lab-redis-enc redis-cli APPEND lab:enc:string:small def
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:string:small
docker exec lab-redis-enc redis-cli GET lab:enc:string:small
~~~

Encoding có thể chuyển sang **raw**, còn value phải giữ đúng **abcdef**. Không tự kết luận data type đã đổi chỉ vì encoding đổi.

### 14.4. Hash vượt ngưỡng entries

~~~bash
docker exec lab-redis-enc redis-cli HSET lab:enc:hash:count f1 v1 f2 v2 f3 v3 f4 v4
docker exec lab-redis-enc redis-cli TYPE lab:enc:hash:count
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count

docker exec lab-redis-enc redis-cli HSET lab:enc:hash:count f5 v5
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count
docker exec lab-redis-enc redis-cli HLEN lab:enc:hash:count
docker exec lab-redis-enc redis-cli HGET lab:enc:hash:count f1
~~~

Kỳ vọng:

~~~text
Trước f5: TYPE hash, encoding listpack, HLEN 4.
Sau f5:   TYPE hash, encoding hashtable, HLEN 5.
HGET f1:  v1, nội dung được giữ đúng.
~~~

**MEMORY USAGE** có thể tăng sau conversion, nhưng không công bố con số byte cố định vì allocator, version và key length ảnh hưởng kết quả.

Thử xóa field thứ năm:

~~~bash
docker exec lab-redis-enc redis-cli HDEL lab:enc:hash:count f5
docker exec lab-redis-enc redis-cli HLEN lab:enc:hash:count
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:count
~~~

Quan sát Redis thường **không tự chuyển ngược** sang listpack sau HDEL. Đây là cách trực tiếp chứng minh cùng HLEN có thể không kéo theo cùng encoding.

### 14.5. Hash vượt ngưỡng độ dài byte của value

~~~bash
docker exec lab-redis-enc redis-cli HSET lab:enc:hash:bytes id abc
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:bytes

docker exec lab-redis-enc redis-cli HSET lab:enc:hash:bytes note abcdefghi
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:hash:bytes
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:bytes
~~~

Ở đây **note** ngắn hơn 8 byte, **abcdefghi** dài 9 byte ASCII, nên nguyên nhân chuyển đổi cần quan sát là **value > hash-max-listpack-value=8**.

### 14.6. Set chỉ chứa số nguyên: intset → hashtable

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:int 1 2 3 4
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:int
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:int

docker exec lab-redis-enc redis-cli SADD lab:enc:set:int 5
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:int
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:int
~~~

Vì **set-max-intset-entries=4**, Set sau member số nguyên thứ năm thường chuyển từ intset sang hashtable.

### 14.7. Set chuỗi: listpack → hashtable

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:strings red blue green gold
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:strings
docker exec lab-redis-enc redis-cli SCARD lab:enc:set:strings

docker exec lab-redis-enc redis-cli SADD lab:enc:set:strings black
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:strings
~~~

Các member ban đầu dưới 8 byte, số lượng bằng 4 nên trên Redis 7.4 lab thường dùng listpack; member thứ năm vượt số lượng listpack cho phép nên chuyển hashtable.

Thử một Set pha trộn:

~~~bash
docker exec lab-redis-enc redis-cli SADD lab:enc:set:mixed 1 2
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:mixed
docker exec lab-redis-enc redis-cli SADD lab:enc:set:mixed admin
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:set:mixed
~~~

Kỳ vọng quan sát khả năng **intset → listpack** vì Set trở thành mixed nhưng vẫn đủ nhỏ trên Redis 7.4.

### 14.8. Sorted Set: listpack → skiplist

~~~bash
docker exec lab-redis-enc redis-cli ZADD lab:enc:zset 10 alice 20 bob 30 carol 40 dave
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:zset
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset

docker exec lab-redis-enc redis-cli ZADD lab:enc:zset 50 erin
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:zset
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset
docker exec lab-redis-enc redis-cli ZRANGE lab:enc:zset 0 -1 WITHSCORES
~~~

Kỳ vọng **listpack → skiplist** với ZCARD=5. Thứ tự ZRANGE phải vẫn phù hợp score, không bị đảo bởi chuyển encoding.

### 14.9. List và Stream giữ encoding top-level đặc thù

~~~bash
docker exec lab-redis-enc redis-cli RPUSH lab:enc:list a b c d e f g h
docker exec lab-redis-enc redis-cli TYPE lab:enc:list
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:list
docker exec lab-redis-enc redis-cli LLEN lab:enc:list

docker exec lab-redis-enc redis-cli XADD lab:enc:stream '*' eventId e1 type created
docker exec lab-redis-enc redis-cli XADD lab:enc:stream '*' eventId e2 type updated
docker exec lab-redis-enc redis-cli TYPE lab:enc:stream
docker exec lab-redis-enc redis-cli OBJECT ENCODING lab:enc:stream
docker exec lab-redis-enc redis-cli XLEN lab:enc:stream
~~~

Kỳ vọng **List → quicklist**, **Stream → stream**, dù các node bên trong có thể sử dụng listpack. Lệnh không minh họa một sự chuyển đổi List từ listpack top-level thành quicklist; quicklist đã là representation top-level bình thường.

### 14.10. Đo các metric bộ nhớ của lab

~~~bash
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:hash:count
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:set:strings
docker exec lab-redis-enc redis-cli MEMORY USAGE lab:enc:zset SAMPLES 0
docker exec lab-redis-enc redis-cli INFO memory
docker exec lab-redis-enc redis-cli MEMORY STATS
~~~

Ghi kết quả theo bảng:

| Key | TYPE | ENCODING trước | ENCODING sau | Cardinality | MEMORY trước/sau |
| --- | --- | --- | --- | ---: | --- |
| lab:enc:hash:count | hash | listpack | hashtable | 4 → 5 → 4 | Đo thực tế |
| lab:enc:set:int | set | intset | hashtable | 4 → 5 | Đo thực tế |
| lab:enc:set:strings | set | listpack | hashtable | 4 → 5 | Đo thực tế |
| lab:enc:zset | zset | listpack | skiplist | 4 → 5 | Đo thực tế |
| lab:enc:list | list | quicklist | quicklist | 8 | Đo thực tế |
| lab:enc:stream | stream | stream | stream | 2 | Đo thực tế |

Không so sánh **chỉ một lần đo có vài key** rồi kết luận listpack luôn rẻ hơn 10 lần; chi phí key name, allocator size class và overhead per instance có thể lấn át dataset quá nhỏ.

### 14.11. Dọn đúng container lab

~~~bash
# Chỉ xóa container do bài học này tạo, sau khi không còn dữ liệu cần giữ.
docker rm -f lab-redis-enc
~~~

Không chạy lệnh này nếu tên **lab-redis-enc** đang do người khác sở hữu. Không dùng **FLUSHALL** trên Redis dùng chung và không xóa bất kỳ volume production nào.

### 14.12. Kết quả lab chứng minh điều gì?

| Quan sát | Kết luận hợp lệ | Không thể suy ra |
| --- | --- | --- |
| HSET thứ năm làm hashtable | Ngưỡng entries có tác động với config lab | Production cũng có ngưỡng 4 |
| Một value dài ép chuyển Hash | Kích thước byte matter | Mọi value tiếng Việt có cùng số byte/ký tự |
| Set pha trộn thành listpack | Redis 7.2+ có encoding này | Redis 6.2 hỗ trợ Set listpack |
| HDEL không tự chuyển về listpack | Không thể suy encoding từ HLEN duy nhất | Redis không bao giờ tái mã hóa trong mọi bối cảnh |
| MEMORY USAGE tăng | Footprint key trong điều kiện đo tăng | RAM RSS toàn process tăng đúng cùng lượng |
| List vẫn quicklist | Node listpack nằm trong quicklist | List chỉ có một node hoặc memory nhỏ mãi |
| Stream vẫn stream | Encoding top-level không đổi | Stream không có node overhead/PEL |

## 15. Java Lettuce: kiểm tra encoding mà không can thiệp implementation

### 15.1. Ứng dụng Java dùng Redis API, không chọn encoding thủ công

Trong Java với Lettuce, các API đồng bộ và bất đồng bộ gửi lệnh Hash/Set/ZSet như bình thường. Redis tự chọn encoding khi tạo hoặc cập nhật object. Ví dụ:

~~~text
Java RedisCommands.hset("profile:42", field, value)
    -> Redis HSET xử lý dữ liệu
    -> Redis chọn listpack/hashtable theo state và config
~~~

**Không có thuộc tính RedisObjectEncoding trong entity Java** buộc Redis dùng listpack trong mọi tình huống. Nếu code nghiệp vụ phải hành xử khác khi Hash trở thành hashtable, thiết kế đó đang dựa vào detail implementation không ổn định.

### 15.2. Ví dụ Java Lettuce đo chuyển đổi Hash

Đoạn mã chạy với container Redis lab ở **127.0.0.1:6386** đã tạo tại mục 14, sử dụng Lettuce hỗ trợ Redis key/server commands. Nó chỉ thao tác một key lab:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisEncodingObservation {
    private static final String KEY = "lab:enc:java:hash";

    private RedisEncodingObservation() {}

    private static void report(RedisCommands<String, String> redis,
                               String phase) {
        String encoding = redis.objectEncoding(KEY);
        Long memoryBytes = redis.memoryUsage(KEY);
        Long fields = redis.hlen(KEY);

        System.out.printf(
                "%s: fields=%s encoding=%s memory=%s bytes%n",
                phase, fields, encoding, memoryBytes);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create(
                "redis://127.0.0.1:6386");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            redis.del(KEY); // Xóa đúng key riêng của demo.
            redis.hset(KEY, "f1", "v1");
            redis.hset(KEY, "f2", "v2");
            redis.hset(KEY, "f3", "v3");
            redis.hset(KEY, "f4", "v4");
            report(redis, "before");

            // redis.conf lab: hash-max-listpack-entries = 4
            redis.hset(KEY, "f5", "v5");
            report(redis, "after adding f5");

            redis.hdel(KEY, "f5");
            report(redis, "after removing f5");

            System.out.println("f1=" + redis.hget(KEY, "f1"));
            redis.del(KEY);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong lab được cấu hình đúng, các giai đoạn thường thấy:

~~~text
before:            4 fields, listpack
after adding f5:   5 fields, hashtable
after removing f5: 4 fields, hashtable (thường không tự chuyển ngược)
~~~

Số **memory bytes** phải lấy từ Redis thực tế, không hardcode. Code mẫu dùng API **objectEncoding** và **memoryUsage** có trên các dòng Lettuce hiện đại; trước khi đưa vào một phiên bản cũ/driver khác, cần đối chiếu API version tương ứng. **Không chạy Gradle hay thay dependency của dự án chỉ để sử dụng ví dụ kiến thức**.

### 15.3. Serialization có thể thay đổi kết quả

Trong code:

~~~java
redis.hset("lab:enc:java:hash", "f1", "v1");
~~~

khi connection dùng String codec, Redis nhận bytes của tên field/value tương ứng. Nhưng nếu một framework bọc serializer cho JSON, JDK serialization hoặc binary custom:

~~~text
Giá trị logic: "An"
Bytes thực: có thể dài hơn "An" trong UTF-8 đơn thuần
~~~

Kết quả có thể vượt **hash-max-listpack-value** sớm hơn dự đoán. Khi tối ưu memory, cần xem format wire thực tế và kích thước serialized bytes.

Đừng kiểm tra encoding để giải quyết lỗi **ClassCastException** ở Java: Redis encoding là nội bộ server, còn lỗi deserialize thuộc codec và schema ứng dụng.

### 15.4. Sampling trong ứng dụng quan sát

Một công cụ instrumentation dành cho staging có thể ghi lại:

~~~text
sampledKeySchema = "profile:*"
logicalType      = hash
fields           = HLEN(key)
encoding         = OBJECT ENCODING(key)
memoryBytes      = MEMORY USAGE(key)
redisVersion     = INFO server
node             = cluster primary/shard
~~~

Lưu ý:

- Không quét KEY toàn database trong request người dùng.
- Không gọi MEMORY USAGE SAMPLES 0 cho hàng triệu key ở p99 path.
- Không đưa tên key chứa email/token hoặc value nhạy cảm vào metrics label.
- Trong Redis Cluster, truy vấn phải route tới node **thực sự sở hữu key**.
- Thu thập percentiles/phân phối theo schema, không chỉ một key ví dụ.

### 15.5. Không tối ưu bằng việc đổi data type vô điều kiện

Một entity Java có ba field có thể được lưu:

~~~text
1) String JSON:
   SET profile:42 '{"name":"An","city":"Hue","visits":18}'

2) Hash:
   HSET profile:42 name An city Hue visits 18
~~~

Hash listpack có thể dùng RAM hiệu quả hơn và HSET sửa một field thuận tiện hơn. Nhưng String JSON có thể dễ cache-aside/serialization, truy cập nguyên object và migration schema. Chọn theo workload:

- Đọc toàn object nhiều hay sửa từng field thường xuyên?
- Có yêu cầu TTL/ACL mỗi field hoặc một số field cần expire riêng không?
- Dữ liệu trung bình/độ lệch p95 của field/value là bao nhiêu?
- Network/serializer CPU/latency khác nhau ra sao?
- Tính nhất quán với database, transaction và cluster hash slot có phù hợp không?

**Encoding là một yếu tố trong thiết kế dữ liệu, không phải yếu tố duy nhất.**

### 15.6. Chú ý khi dùng Redis Cluster cùng hash tags

Redis Cluster ánh xạ **mỗi key** tới một hash slot theo tên key. Một Hash lớn chứa hàng nghìn field vẫn là **một Redis key** trong **một slot/một primary**, cho dù field có được mã hóa listpack hay hashtable.

Nếu một tenant quá nóng được gom toàn bộ vào một Hash:

~~~text
tenant:{huge}:users  -> hàng triệu fields và hàng trăm nghìn HGET/s
~~~

thì thay đổi hash-max-listpack-entries **không** làm key tự chia ra nhiều primary. Cần thiết kế key partitioning, hot key handling hoặc data store khác nếu muốn scale-out.

## 16. Chiến lược tuning: đo trước khi thay ngưỡng

### 16.1. Mục tiêu tuning phải được định nghĩa

Ví dụ doanh nghiệp muốn:

~~~text
Giảm used_memory_dataset 20%
Không để p99 HGET/HSET vượt SLO
Không tăng tỷ lệ timeout
Không làm Redis primary/replica bị OOM lúc BGSAVE
Giữ được RPO/RTO và backup thành công
~~~

Đây là **mục tiêu giả định**, không phải kết quả có thể hứa từ việc tăng ngưỡng listpack. Một thay đổi tốt phải vượt qua các tiêu chí này khi chạy workload thực tế.

### 16.2. Phân tích dữ liệu trước

Thu thập một mẫu đại diện:

| Đặc điểm | Cách đo | Tại sao cần |
| --- | --- | --- |
| HLEN/SCARD/ZCARD p50/p95/p99 | Cardinality theo key schema | Biết bao nhiêu key gần ngưỡng |
| Max byte length field/value/member | Instrument producer hoặc mẫu dữ liệu | Phát hiện một trường dài ép conversion |
| MEMORY USAGE/key | Lấy mẫu đúng workload | Ước lượng khả năng tiết kiệm |
| OBJECT ENCODING distribution | Lấy mẫu theo schema | Biết bao nhiêu key đang listpack/hashtable |
| HGET/HSET/ZADD latency p95/p99 | App metrics và benchmark | Tìm latency cliff |
| CPU server và eviction rate | INFO/metrics | Đo tác động gián tiếp |
| used_memory_rss, allocator_frag_bytes | INFO memory/MEMORY STATS | Phân biệt dataset với fragmentation |
| Fork/CoW và AOF rewrite | INFO persistence / hệ điều hành | Kiểm tra headroom khi ghi bền |

Nếu 95% Hash chỉ có 10 field nhỏ, tăng hash-max-listpack-entries từ 512 lên 1024 **có thể gần như không thay đổi gì**. Nếu 60% Hash nằm ở 600 field, tăng ngưỡng có thể giảm RAM nhưng tăng CPU khi HGET/HSET.

### 16.3. Thử nghiệm A/B có ý nghĩa

Một quy trình:

1. Cố định **Redis version/allocator/CPU/RAM/OS** cho A và B.
2. Nạp cùng dữ liệu và thực hiện **cùng thứ tự ghi**.
3. A dùng ngưỡng hiện hành; B dùng một mức ngưỡng mới.
4. Đo used_memory/RSS, encoding distribution, throughput, CPU và latency p50/p95/p99.
5. Thử cả **write path ở ranh giới chuyển đổi** và read path ở kích thước ổn định.
6. Chạy đủ lâu để gặp TTL expiration, eviction, AOF/RDB persistence và peak traffic theo yêu cầu.
7. Xác nhận tính đúng đắn của giá trị sau conversion, không chỉ mức dùng RAM.
8. Triển khai canary có rollback được phê duyệt; monitor những key được tạo mới sau khi áp dụng.

Đừng so sánh một instance Redis 6.2 dùng ziplist với một instance Redis 8.10 dùng compact hash rồi gán toàn bộ khác biệt cho một tham số.

### 16.4. Mô hình tradeoff cơ bản

Đặt:

- \(M_c\): bộ nhớ trung bình một key khi dùng encoding gọn.
- \(M_g\): bộ nhớ trung bình khi dùng encoding tổng quát.
- \(K\): số key tương tự được giữ.
- \(C\): chi phí CPU/latency tăng thêm khi chọn encoding gọn.

Lợi ích bộ nhớ được **ước lượng**:

\[
\Delta M \approx K(M_g-M_c).
\]

Ví dụ giả định:

~~~text
K = 2.000.000 Hash
M_g = 400 byte/key
M_c = 240 byte/key
=> tiết kiệm xấp xỉ 320.000.000 byte (~305 MiB)
~~~

**Đây là phép minh họa**, không phải kết quả benchmark trên Redis của bạn. Nếu \(C\) làm p99 tăng gấp đôi hoặc Redis CPU bão hòa, giảm 305 MiB chưa chắc có lợi hơn việc mở rộng RAM.

### 16.5. Một số tuning dễ gây phản tác dụng

| Ý định | Rủi ro |
| --- | --- |
| Tăng hash-max-listpack-entries lên rất cao | HGET/HSET trên cấu trúc tuyến tính tốn CPU, conversion spike |
| Tăng zset-max-listpack-entries lên rất cao | ZADD/ZRANGE trên ZSet lớn có thể chậm trước conversion |
| Tăng set-max-listpack-entries/value không kiểm soát | SADD/SISMEMBER trên listpack lớn có chi phí tìm kiếm |
| Cho list node tới 64 KiB | Thao tác giữa List, reallocation/nén và latency có thể tăng |
| Nén quá nhiều quicklist node | Tăng CPU giải nén trên read path |
| Tăng stream-node-max-bytes quá lớn | Trimming và xử lý node lớn có thể kém ổn định |
| Gộp hàng triệu entity độc lập thành một Hash | Mất eviction/TTL theo từng entity, tạo hot key |
| Tắt maxmemory eviction chỉ vì muốn giữ cache | Ứng dụng có thể nhận OOM khi dùng hết ngân sách |
| Bật compact Hash 8.10 cho schema động | Template overhead, churn, không đạt kỳ vọng RAM |

### 16.6. Tuning trên một Redis node không tự áp dụng toàn Cluster

Trong Cluster, mỗi primary (và replica tương ứng) có cấu hình/phiên bản riêng theo cách triển khai. Cần:

- Kiểm tra **đúng node**, đúng role và đúng config.
- Lập kế hoạch rolling changes/upgrades, kiểm tra compatibility replication/persistence.
- Theo dõi memory/CPU trên từng shard, tránh node nóng.
- Tránh auto-resize/reshard đúng thời gian benchmark nếu cần kết quả đối chứng.
- Giữ phương án rollback và backup/restore.

Không dùng một kết quả MEMORY USAGE trên primary A để kết luận hiệu quả trên primary B nếu version, data distribution hoặc hot-key profile khác nhau.

## 17. Chẩn đoán lỗi, checklist và bài tập tự đánh giá

### 17.1. Bảng tình huống vận hành thường gặp

| Triệu chứng | Giả thuyết | Kiểm tra trước khi xử lý |
| --- | --- | --- |
| Một Hash nhỏ nhưng OBJECT ENCODING=hashtable | Từng vượt ngưỡng, có field dài hoặc được tạo từ phiên bản/config khác | HLEN, độ dài field/value, lịch sử thao tác và Redis version |
| Hash 500 field vẫn dùng listpack | Ngưỡng entries có thể ≥500; các field/value đều ngắn | CONFIG GET hash-max-listpack-*, đo p99 HGET |
| Hash có 2 field nhưng dùng hashtable | Một field name/value vượt giới hạn bytes | Kiểm tra serialized bytes thực |
| Hash sau HDEL vẫn hashtable | Không tự downconvert khi nhỏ lại | Đừng coi đó là memory leak |
| Set chuỗi không phải int mà encoding=listpack | Redis ≥7.2 có Set listpack | INFO server và CONFIG GET set-max-listpack-* |
| Set toàn số nhưng encoding=hashtable | Đã vượt set-max-intset-entries hoặc từng thay representation | SCARD, lịch sử SADD, config |
| ZSet chuyển sang skiplist sau ZADD | Vượt số member hoặc byte length member | ZCARD, member max bytes, config |
| List ngắn báo quicklist thay vì listpack | Quicklist là container top-level | Kiểm tra TYPE, LLEN; không phải lỗi |
| Stream báo stream thay vì listpack | Node listpack nằm bên trong radix tree | Kiểm tra XLEN, INFO memory, retention |
| used_memory giảm sau DEL nhưng RSS vẫn cao | Allocator giữ page, fragmentation/peak footprint | INFO memory, allocator stats, used_memory_peak |
| p99 HSET tăng khi field thứ 513 xuất hiện | Hash vượt ngưỡng conversion tại write path | Benchmark tại 512→513 trong lab đúng version |
| p99 HGET tăng sau tăng ngưỡng | Giữ listpack quá lớn, tìm kiếm tuần tự | Đo HGET theo HLEN p95/p99, so với hashtable |
| Một primary OOM dù toàn Cluster còn RAM | Hot key/slot hoặc phân bố key lệch | Memory/QPS per-node, hash slot, maxmemory |
| Nhiều key mất khi Redis gần maxmemory | Eviction/expiration, không phải encoding tự xóa | INFO stats evicted_keys, TTL, policy |
| MEMORY USAGE trên Redis 8.10 khác dự đoán | Compact hash chia sẻ field-name template hoặc allocator khác | INFO STATS/MEMORY, version, template metrics |
| HGET trả WRONGTYPE | Key bị ghi thành kiểu khác | TYPE, ứng dụng ghi, race/overwrite |
| OBJECT ENCODING trả null | Key không tồn tại ở thời điểm đọc | EXISTS/TTL, key migration, eviction, đúng endpoint |
| Cluster client đọc encoding không được | Route sai node, MOVED/ASK/ACL | Cluster-aware client, slot map, permission |
| Lệnh CONFIG GET bị từ chối | ACL/managed restrictions | Quan sát bằng quyền/config đã cho phép |

### 17.2. Phân biệt “giảm RAM” và “tăng năng lực chịu tải”

Một tối ưu encoding đạt mục tiêu khi:

- Có **số liệu RAM thực giảm** với cùng lượng dữ liệu hữu ích.
- **CPU và p95/p99** không tăng vượt giới hạn dịch vụ.
- Không tăng số lỗi timeout hoặc tần suất Redis OOM/eviction không mong muốn.
- Cấu hình tồn tại đúng qua restart/deployment.
- Replication/persistence/backup vẫn hoạt động trong mức resource headroom.
- Hành vi theo TTL, idempotency, quyền tenant và hot-slot vẫn đúng.

Tránh báo “tối ưu thành công” chỉ vì OBJECT ENCODING của một Hash chuyển từ hashtable sang listpack trong lab. Có thể bạn đã vô tình giảm số field, thay payload hoặc bỏ những key có TTL mà workload thực cần.

### 17.3. Các ngộ nhận cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “TYPE hash nghĩa là Redis luôn dùng hashtable.” | Hash nhỏ có thể dùng listpack/encoding khác tùy version. |
| “OBJECT ENCODING là data type public ổn định mãi.” | Đây là chi tiết implementation, có thể thay đổi theo release. |
| “listpack luôn là nén gzip.” | Listpack tiết kiệm overhead nhờ encoding liên tiếp, khác nén payload ứng dụng. |
| “44 ký tự Unicode luôn là embstr.” | Ngưỡng chuỗi dựa trên **byte** và implementation. |
| “Hash dưới 512 field chắc chắn là listpack.” | Một field/value dài hoặc lịch sử conversion vẫn có thể khiến nó hashtable. |
| “HDEL xuống dưới ngưỡng sẽ tự làm Hash nhỏ lại thành listpack.” | Không có bảo đảm downconversion tự động như vậy. |
| “Set có chữ không thể dùng encoding gọn.” | Redis 7.2+ có Set listpack phù hợp. |
| “SADD cùng member nhiều lần đều tăng SCARD.” | Set chỉ chứa member phân biệt. |
| “ZADD cập nhật score khiến ZCARD tăng.” | Chỉ thêm member mới làm cardinality tăng. |
| “List nhỏ sẽ có OBJECT ENCODING listpack.” | Quicklist là representation top-level thường gặp ở Redis mới. |
| “Stream tối đa 100 entry vì stream-node-max-entries=100.” | Đây là giới hạn node, không phải tổng XLEN. |
| “Tăng ngưỡng listpack luôn giảm p99.” | Cấu trúc gọn lớn có thể làm tra cứu/chuyển đổi chậm. |
| “Tăng maxmemory sẽ thay encoding của Hash.” | maxmemory quyết định ngân sách keyspace, không phải encoding ngưỡng. |
| “Conversion sang hashtable là eviction.” | Key vẫn tồn tại; eviction là loại bỏ key khi memory pressure. |
| “SAMPLES 0 là miễn phí.” | Có thể tốn thời gian nếu duyệt aggregate lớn. |
| “used_memory_rss phải lập tức giảm sau DEL.” | Allocator có thể giữ pages để tái sử dụng. |
| “Một Hash lớn trong Redis Cluster tự chia field trên nhiều shard.” | Một key thuộc một slot/một owner primary. |
| “String Java và byte Redis luôn cùng độ dài.” | Codec/Unicode có thể làm nhiều byte hơn số ký tự. |
| “Compact Hash 8.10 tự bật và phù hợp mọi schema.” | Cần điều kiện phù hợp, phần auto-convert mặc định tắt và có overhead template. |
| “Ngưỡng chỉnh được tức khắc sẽ tái mã hóa mọi key cũ.” | Hiệu lực lựa chọn theo thao tác/phiên bản, không phải rewrite tức thời tất cả object. |

### 17.4. Checklist trước khi tối ưu encoding

| Câu hỏi | Cần xác minh |
| --- | --- |
| Redis phiên bản nào? | INFO server, đặc biệt mốc 7.0, 7.2, 8.10 |
| Logical type khác encoding chưa? | TYPE và OBJECT ENCODING |
| Config thực của node là gì? | CONFIG GET các ngưỡng tương ứng |
| Số field/member thực là bao nhiêu? | HLEN, SCARD, ZCARD, LLEN, XLEN |
| Có field/value/member dài bất thường? | Phân phối độ dài byte, serialized payload |
| Bao nhiêu key đã dùng hashtable/skiplist? | Sample encoding theo schema |
| Một key có lịch sử vượt ngưỡng không? | Event logs hoặc lab tái hiện |
| Dữ liệu có thể nhóm thành Hash an toàn không? | TTL, field expiry, ACL, transaction, key schema |
| Đổi schema có tạo hot key/hot slot không? | QPS, used_memory/slot, Cluster routing |
| MEMORY USAGE được lấy mẫu thế nào? | SAMPLES và số key thực đo |
| RSS có đúng là memory dữ liệu không? | used_memory, RSS, peak, allocator fragmentation |
| Có đang bị eviction không? | maxmemory, policy, evicted_keys |
| Có memory pressure do fork/replication không? | Persistence, CoW, buffers và headroom |
| Workload có cần p99 thấp? | Benchmark sát ranh giới chuyển đổi |
| Có cần scan dữ liệu production không? | Lấy mẫu, rate limit, ACL, bảo vệ tên key |
| Redis phiên bản mới có template/encoding khác không? | Tài liệu version, tính năng opt-in |
| Thay đổi có rollback không? | Staging/canary, backup, deployment config |
| Ứng dụng Java có codec ổn định không? | Serializer, bytes, field names, version |

### 17.5. Câu hỏi tự kiểm tra

1. Khác nhau giữa **TYPE** và **OBJECT ENCODING** là gì?
2. Vì sao một Hash 10 field có thể dùng nhiều RAM hơn một Hash 100 field?
3. Redis String có những encoding thường gặp nào?
4. **embstr** thường áp dụng đến bao nhiêu byte ở nhiều Redis hiện đại? Vì sao 44 ký tự tiếng Việt không tương đương 44 byte?
5. Vì sao String ban đầu embstr có thể trở thành raw sau APPEND?
6. Hai điều kiện chính để Hash dùng listpack trong Redis 7.x là gì?
7. Vì sao chỉ một Hash value dài có thể làm toàn Hash chuyển encoding?
8. Redis có bảo đảm HDEL khiến hashtable chuyển ngược listpack không?
9. **set-max-intset-entries** áp dụng cho Set như thế nào?
10. Redis 7.2 bổ sung điều gì đáng chú ý cho Set chứa String member?
11. Tại sao SADD lại một member trùng không vượt ngưỡng entries?
12. **zset-max-listpack-value** đo byte member hay byte của score?
13. Vì sao một ZSet vượt ngưỡng thường chuyển sang skiplist?
14. **list-max-listpack-size=-2** thường mang ý nghĩa gì?
15. **list-compress-depth=1** giữ những node nào không nén?
16. Vì sao OBJECT ENCODING của List thường là quicklist dù bên trong dùng listpack?
17. **stream-node-max-entries=100** có nghĩa Stream chỉ chứa tối đa 100 entry không?
18. **MEMORY USAGE key SAMPLES 0** có lợi/hại gì?
19. **used_memory** và **used_memory_rss** khác nhau thế nào?
20. maxmemory-policy và internal encoding có phải cùng một cơ chế không?
21. Vì sao tăng ngưỡng Hash listpack quá cao có thể làm p99 tệ?
22. Redis Cluster có chia field của một Hash cực lớn qua nhiều primary không?
23. Những điều kiện nào khiến compact hashes Redis 8.10 phù hợp?
24. Khi một Redis node báo OOM, nên điều tra những gì trước khi tăng ngưỡng listpack?
25. Nếu Redis 7.4 lab HSET f5 làm Hash chuyển hashtable, bạn cần đọc những lệnh nào để xác minh dữ liệu vẫn đúng?

### 17.6. Gợi ý trả lời

1. TYPE là kiểu logic/API; OBJECT ENCODING là representation Redis dùng để lưu value.
2. Độ dài value/field, encoding, metadata, lịch sử conversion và allocator đều ảnh hưởng memory.
3. **int, embstr, raw**.
4. Thường tối đa **44 byte**; UTF-8 có thể dùng nhiều byte mỗi ký tự.
5. APPEND cần biểu diễn SDS có khả năng cập nhật, Redis có thể chuyển sang raw.
6. Số field và kích thước byte mỗi field/value không vượt ngưỡng.
7. Listpack có điều kiện giới hạn độ dài; một phần tử không phù hợp ép representation tổng quát.
8. Không, thường vẫn hashtable sau khi giảm field count.
9. Giới hạn cardinality của intset chứa các member integer hợp lệ.
10. **Set listpack** cho Set nhỏ có member chuỗi.
11. Cardinality không đổi khi member đã tồn tại.
12. Độ dài byte của **member**.
13. Skiplist/index phù hợp tập lớn và thao tác có thứ tự.
14. Node listpack của quicklist thường giới hạn khoảng **8 KiB**.
15. Node đầu và node cuối không nén, node giữa có thể nén theo cấu hình.
16. Quicklist là cấu trúc List cấp top-level, listpack nằm bên trong node.
17. Không, đó là ngưỡng phân chia node, không giới hạn tổng XLEN.
18. Đo nhiều nested values hơn nhưng có thể tốn CPU trên aggregate lớn.
19. used_memory là allocator allocation; RSS là resident size OS ghi nhận.
20. Không; maxmemory-policy chọn evict/error khi chịu memory pressure.
21. Tìm kiếm trên cấu trúc compact lớn và conversion ở ranh giới có thể tốn CPU.
22. Không, một Redis key vẫn thuộc một slot/primary.
23. Nhiều Hash chung field-name schema ổn định, dùng Redis 8.10+ và tính năng phù hợp.
24. maxmemory/policy, key count/size, TTL, eviction, fragmentation, buffers và capacity.
25. TYPE, OBJECT ENCODING, MEMORY USAGE, HLEN, HGET hoặc HGETALL trong môi trường lab.

### 17.7. Bài tập tình huống

Một nền tảng Java có:

~~~text
2.000.000 user profiles lưu trong Redis Hash
60% profile chứa 8 field ngắn
30% profile chứa 300 field ngắn
10% profile chứa 600 field, một số value là JSON dài
Redis 7.4 với hash-max-listpack-entries=512, value=64
Yêu cầu p99 HGET < 5 ms, không OOM lúc BGSAVE
Mỗi user có TTL độc lập, profile đọc nhiều hơn ghi
~~~

Hãy đề xuất kế hoạch tối ưu:

1. Phân loại profile có thể listpack và profile sẽ thành hashtable do **entries** hoặc **byte length**.
2. Giải thích vì sao **không thể cam kết** tất cả profile 8 field đang listpack nếu chưa đọc OBJECT ENCODING.
3. Xác định những metric Redis/Java sẽ lấy trước khi đổi config.
4. So sánh config entries=512 với entries=1024 trên staging, cùng dữ liệu và thứ tự thao tác.
5. Đo ranh giới conversion, RAM/RSS, memory của key mẫu, HGET/HSET p99.
6. Đề xuất cách xử lý profile JSON dài mà không ép tất cả profile vào hashtable.
7. Đánh giá **Redis 8.10 compact hash** nếu nhiều profile có chung field-name schema; giải thích điều kiện opt-in và rủi ro không phù hợp khi field names rất động.
8. Thiết kế rollout/canary/rollback và backup/restore phù hợp.
9. Nếu profile được đưa vào Cluster, giải thích việc chọn tag theo user và tránh hot tenant.

**Tiêu chí hoàn thành:** chứng minh bằng dữ liệu rằng mức RAM tiết kiệm vượt chi phí CPU/latency và không phá TTL, idempotency, tính đúng đắn hoặc khả năng khôi phục của hệ thống. Không chấp nhận câu trả lời “tăng listpack entries là chắc chắn nhanh hơn” nếu không có benchmark.

### 17.8. Tài liệu tham khảo kỹ thuật

Các tài liệu chính thức nên tra theo **Redis version đang triển khai**:

- [Redis OBJECT ENCODING — các loại encoding nội bộ](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis Memory optimization — ngưỡng Hash/Set/ZSet](https://redis.io/docs/latest/management/optimization/memory-optimization/)
- [Redis MEMORY USAGE — key memory và SAMPLES](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis INFO — các chỉ số bộ nhớ/allocator](https://redis.io/docs/latest/commands/info/)
- [Redis CONFIG GET — cách đọc cấu hình hiện hành](https://redis.io/docs/latest/commands/config-get/)
- [Redis hashes — compact hash/template từ Redis 8.10](https://redis.io/docs/latest/develop/data-types/hashes/)
- [Redis 8.10 — những thay đổi encoding và tính năng mới](https://redis.io/docs/latest/develop/whats-new/8-10/)
- [Lettuce JavaDoc — Redis key/server commands](https://javadoc.io/doc/io.lettuce/lettuce-core)

**Kết luận:** Redis chọn **internal encoding** để cân bằng RAM với chi phí CPU cho từng kiểu dữ liệu. String có int/embstr/raw; Hash, Set và Sorted Set có những ngưỡng cho encoding gọn như listpack/intset trước khi chuyển sang hashtable/skiplist; List dùng quicklist với các node listpack; Streams dùng radix tree và các node listpack. **Conversion và ngưỡng encoding khác eviction và TTL**, không tự tạo rollback hay giới hạn số phần tử nghiệp vụ. Với hệ thống Java/Redis production, hãy quan sát TYPE, OBJECT ENCODING, MEMORY USAGE, INFO memory, kiểm tra byte serialization và Redis version, đo p99 tại ranh giới chuyển đổi rồi mới điều chỉnh config; bảo đảm không đánh đổi tính đúng đắn và khả năng khôi phục chỉ để giảm một chỉ số RAM.
