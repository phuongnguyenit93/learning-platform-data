# Kiểm tra khả năng tìm kiếm, vector và điều kiện triển khai trong Redis

> **Chương:** Tìm kiếm và vector  
> **Phạm vi:** Redis Open Source, Redis Search và Redis Vector Sets; kiểm tra capability, chỉ mục Hash/JSON, truy vấn full-text và vector, yêu cầu phiên bản, triển khai, bảo mật, Java Jedis, hiệu năng và bài thực hành.  
> **Mục tiêu:** Đưa ra quyết định có chứng cứ rằng **Redis instance đang sử dụng** hỗ trợ đúng tính năng cần thiết, thay vì suy ra từ tên sản phẩm hoặc ví dụ trên Internet.

Redis truyền thống được biết đến như một kho dữ liệu khóa–giá trị cho cache, counter, session, List, Hash, Set, Sorted Set và Streams. Nhưng một ứng dụng tìm kiếm sản phẩm, hỏi đáp trên tài liệu hoặc gợi ý nội dung thường cần nhiều hơn `GET key`: tìm từ khóa, lọc theo danh mục, sắp xếp, chọn các vector embedding tương tự, và kết hợp những điều kiện đó trong một truy vấn.

Các khả năng này **phụ thuộc bản Redis, gói phân phối, các thành phần được bật, cách vận hành và phiên bản client**. Redis Open Source 8 tích hợp các thành phần Search/JSON từng thường được cài riêng ở các bản cũ; Redis 8 còn có kiểu dữ liệu **Vector Set** và các lệnh `VADD`/`VSIM`. Một server Redis cũ chỉ có những lệnh dữ liệu cơ bản không tự hỗ trợ `FT.CREATE` hay chỉ mục vector, dù nó vẫn lưu được một chuỗi byte embedding trong String/Hash.

Bài này giúp người học trả lời bốn câu hỏi trước khi thiết kế sản phẩm:

1. **Có tính năng không?** Server thực tế có thực thi các lệnh và schema cần thiết không?
2. **Dữ liệu lưu thế nào?** Cần chỉ mục Search trên Hash/JSON hay một Vector Set?
3. **Chất lượng và chi phí ra sao?** Đúng kết quả, recall, độ trễ, bộ nhớ, index freshness và độ bền?
4. **Đủ an toàn để triển khai chưa?** Có giới hạn tenant, ACL, dữ liệu nhạy cảm, versioning, backup, rollout và rollback?

Sau bài học, bạn có thể thực hiện một checklist capability, tạo chỉ mục text/filter thử nghiệm, hiểu cách định nghĩa trường `VECTOR`, dùng `VADD`/`VSIM` ở phiên bản tương thích, tổ chức tích hợp Java và xác định lúc cần công cụ tìm kiếm chuyên dụng.

## 1. Phân biệt tìm theo key, tìm kiếm theo chỉ mục và tìm vector

Ba nhu cầu trông giống nhau ở giao diện người dùng nhưng có bản chất rất khác:

| Nhu cầu | Ví dụ | Cơ chế phù hợp |
| --- | --- | --- |
| Biết chính xác key | Lấy cache của `product:101` | `GET`, `HGET`, `JSON.GET` theo key |
| Tìm tài liệu theo thuộc tính | “Sản phẩm danh mục book, giá dưới 200” | Redis Search: `FT.CREATE`, `FT.SEARCH` và schema `TAG`/`NUMERIC` |
| Tìm theo từ khóa | “Tài liệu nói về Redis caching” | Search index `TEXT`, query parser, analyzer phù hợp |
| Tìm theo ý nghĩa | “Cách giảm thời gian phản hồi” gần với đoạn văn “tối ưu latency” | Embedding + vector similarity search |
| Tìm vector kèm lọc metadata | “Top 5 đoạn tương tự, chỉ tenant 42, bản public” | Search `VECTOR` kết hợp `TAG`/`NUMERIC`; hoặc Vector Set filter phù hợp |
| Gợi ý bằng vector đơn giản | “Vector nào giống vector truy vấn này nhất?” | Vector Set `VADD`/`VSIM` trên bản hỗ trợ |

**Redis không tự biến nội dung text thành embedding.** Thông thường một embedding model bên ngoài (local hoặc service) tạo ra mảng số thực cho tài liệu và câu hỏi; Redis lưu/index và tìm những vector gần nhau.

### 1.1. Không dùng KEYS, SCAN hoặc HGETALL thay Search index

`KEYS pattern` và `SCAN MATCH pattern` tìm theo **tên key**, không phải phép full-text search có ranking trên giá trị. `HGETALL` đọc field của một Hash đã biết, không quét và lập chỉ mục hàng triệu Hash theo một predicate.

Ví dụ:

```redis
HSET product:101 title "Redis guide" category book price 100
HGET product:101 title
```

`HGET` lấy `title` khi đã biết `product:101`. Nhưng câu hỏi “Những key `product:*` có `category=book`?” không được giải bằng cách liên tục `SCAN` rồi `HGETALL` trong mỗi HTTP request ở quy mô lớn. Cần thiết kế index/filter phù hợp.

Một Redis instance có thể dùng làm cache mà **không cần** Redis Search. Không nên bật index và đưa embedding vào RAM chỉ vì công nghệ hỗ trợ.

## 2. Ba lớp khả năng dễ bị gọi nhầm cùng là “vector Redis”

| Lớp | Dữ liệu và thao tác | Điều kiện chính | Dùng khi |
| --- | --- | --- | --- |
| Redis key–value lõi | String/Hash/JSON tùy bản; `GET`, `HGET`, `SET` | Có key và command tương ứng | Truy cập trực tiếp theo ID, cache |
| Redis Search / Query Engine | `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE`; index text, tag, numeric, geo, vector trên Hash/JSON | Server có Search, quyền lệnh và index schema | Search nhiều điều kiện, KNN + filter, hybrid |
| Redis Vector Sets | Kiểu `vectorset`, lệnh `VADD`, `VSIM`, `VDIM`, `VINFO` | Redis phiên bản hỗ trợ Vector Sets (từ 8.0) và quyền lệnh | Tìm vector tương tự bằng cấu trúc riêng, dùng thuộc tính/filter được hỗ trợ |

Các lớp này **không thay thế nhau hoàn toàn**. Một Vector Set không tự có query language full-text giống `FT.SEARCH`; một Hash chứa chuỗi byte embedding cũng chưa tự được index; và một Redis Search index có thể phục vụ các filter/ranking phong phú hơn một phép tìm vector đơn lẻ.

### 2.1. Phiên bản và lịch sử đóng gói

- Ở các triển khai Redis trước 8, Search/JSON thường được cung cấp qua **Redis Stack, Redis Cloud/Software hoặc các module tương ứng**, không phải mọi binary `redis-server` cổ điển đều có sẵn.
- Từ **Redis Open Source 8**, các thành phần Redis Search, RedisJSON và một số thành phần khác được tích hợp vào bản phân phối. Đây là thay đổi quan trọng của sản phẩm; vẫn phải kiểm chứng image/binary thực tế và chính sách của nhà cung cấp.
- **Vector Sets** với `VADD` và `VSIM` có từ Redis 8.0. Những lệnh/option bổ sung có thể có version tối thiểu cao hơn.
- Một tài liệu nói tới “RediSearch v2.x” có thể mô tả hệ module trước khi tích hợp. Đừng áp version của **module** như thể luôn bằng version của **Redis server** ở mọi hệ thống.
- Redis Cloud, Redis Software, managed Redis tương thích giao thức, hoặc dịch vụ cache của nhà cung cấp có thể khác nhau về edition, lệnh, quyền admin và phạm vi tính năng.

**Không đủ bằng chứng:** `PING` trả `PONG`, dashboard ghi “Redis”, hoặc ứng dụng Jedis kết nối thành công. Cần kiểm thử các lệnh thực sự dùng trong môi trường mục tiêu.

## 3. Quy trình kiểm tra capability trước khi triển khai

Hãy lập bảng kiểm theo từng môi trường: local, CI, staging và production. Mục tiêu là có kết quả **command-level**, không phỏng đoán từ version đơn lẻ.

### 3.1. Thu thập thông tin server

Chỉ trên môi trường và với quyền được phép:

```redis
PING
INFO server
INFO modules
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO JSON.SET VADD VSIM
```

Cách đọc:

- `INFO server` giúp xác minh version/build/role, nhưng **không tự chứng minh** mọi lệnh Search đều khả dụng.
- `COMMAND INFO` có thể cho biết command có được nhận diện trên endpoint đó hay không; kết quả còn phụ thuộc quyền và cách managed service triển khai.
- `INFO modules` và `MODULE LIST` hữu ích ở một số bản/module cũ, nhưng **không nên dùng `MODULE LIST` là bài kiểm duy nhất** để kết luận các tính năng tích hợp trong Redis 8 có/không có.
- Quyền ACL có thể làm một lệnh tồn tại nhưng user ứng dụng không được thực thi. Ngược lại, thông báo không được phép không đồng nghĩa binary thiếu lệnh.

**Không chạy các lệnh admin nguy hiểm** hoặc thay ACL chỉ để tự kiểm tra tính năng. Nếu user ứng dụng không có quyền `COMMAND`/`INFO`, để DBA thực hiện probe read-only hoặc kiểm thử bằng đúng lệnh chức năng trong vùng dữ liệu được phép.

### 3.2. Kiểm tra bằng phép thử chức năng cô lập

Trên Redis test có quyền:

```redis
FT.CREATE lab:search:001:smoke ON HASH PREFIX 1 lab:search:001:smoke-doc: SCHEMA title TEXT
HSET lab:search:001:smoke-doc:1 title "redis search test"
FT.SEARCH lab:search:001:smoke "@title:redis"
FT.INFO lab:search:001:smoke
```

Nếu lệnh `FT.CREATE` không được nhận diện, hoặc user bị chặn quyền `FT.*`, Search chưa sẵn sàng cho ứng dụng **với kết nối đang dùng**. Nếu index tạo được nhưng `FT.SEARCH` không thấy tài liệu, cần xem index status, prefix, schema và lỗi index trước khi kết luận Search không hoạt động.

Các lệnh trên **tạo dữ liệu/index**: chỉ chạy ở database thử nghiệm. Không tạo index prefix rộng trên production; tạo index mới có thể làm Redis index các Hash/JSON đã tồn tại và dùng thêm CPU/RAM.

### 3.3. Kiểm tra Vector Set riêng (Redis 8+)

```redis
VADD lab:search:001:smoke-vs VALUES 2 1 0 item:a
VADD lab:search:001:smoke-vs VALUES 2 0 1 item:b
TYPE lab:search:001:smoke-vs
VDIM lab:search:001:smoke-vs
VCARD lab:search:001:smoke-vs
VSIM lab:search:001:smoke-vs VALUES 2 1 0
```

Nếu hỗ trợ đầy đủ, `TYPE` trả `vectorset`, `VDIM` trả `2` và `VCARD` trả `2`. `VSIM` có thể trả các member tương tự theo điểm số similarity. Đây là probe **khác** với kiểm tra `FT.SEARCH`.

**Không coi:** “`VSIM` chạy được ⇒ mọi tính năng `FT.CREATE ON JSON VECTOR HNSW` đều được hỗ trợ” hoặc ngược lại.

### 3.4. Ma trận cần ghi nhận

| Hạng mục | Lệnh/kiểm tra | Cần ghi |
| --- | --- | --- |
| Server build | `INFO server` | Version, build, edition/endpoint |
| Search command | `FT.CREATE`, `FT.SEARCH` | Được hỗ trợ, có ACL, kết quả probe |
| Index JSON | `JSON.SET`, `FT.CREATE ON JSON` | Hỗ trợ JSONPath/schema |
| Vector index | `FT.CREATE ... VECTOR FLAT/HNSW` | Thuật toán, kiểu số, DIM, metric, lỗi schema |
| Vector Sets | `VADD`, `VSIM`, `VINFO` | Lệnh, option, version |
| Java client | API Jedis tương ứng | Version dependency, RESP, TLS, cluster mode |
| Bộ nhớ | `INFO memory`, `FT.INFO index` | Headroom và index size |
| Vận hành | ACL, persistence, backup | Cách rollout, phục hồi, giám sát |

## 4. Redis Search index: dữ liệu, schema và phạm vi prefix

Redis Search tạo **secondary index** trên dữ liệu Hash/JSON theo một schema. Điều đó khác với `HGET`/`JSON.GET` đọc theo key đã biết.

Ví dụ catalog nhỏ dùng Hash:

```redis
FT.CREATE lab:search:001:catalog-idx
  ON HASH PREFIX 1 lab:search:001:product:
  SCHEMA title TEXT category TAG price NUMERIC SORTABLE
```

**Trong Redis CLI, phải nhập lệnh trên một dòng:**

```redis
FT.CREATE lab:search:001:catalog-idx ON HASH PREFIX 1 lab:search:001:product: SCHEMA title TEXT category TAG price NUMERIC SORTABLE
```

Các thành phần:

- `ON HASH`: tài liệu nguồn là Hash.
- `PREFIX 1 lab:search:001:product:`: chỉ index key có prefix này.
- `title TEXT`: phân tích văn bản để tìm từ khóa; không đồng nghĩa so sánh bằng tuyệt đối.
- `category TAG`: phù hợp điều kiện thuộc một nhãn/danh mục.
- `price NUMERIC SORTABLE`: hỗ trợ lọc số và sắp xếp theo giá; `SORTABLE` có overhead bộ nhớ.
- Tên index là đối tượng quản trị riêng; không phải key Hash chứa sản phẩm.

Thêm dữ liệu demo:

```redis
HSET lab:search:001:product:101 title "Redis caching handbook" category book price 120
HSET lab:search:001:product:102 title "Java performance notes" category book price 180
HSET lab:search:001:product:103 title "Wireless keyboard" category hardware price 90
```

Truy vấn:

```redis
FT.SEARCH lab:search:001:catalog-idx "redis"
FT.SEARCH lab:search:001:catalog-idx "@category:{book} @price:[0 150]"
FT.SEARCH lab:search:001:catalog-idx "@category:{book}" SORTBY price ASC LIMIT 0 10
```

Kết quả về ý nghĩa:

- Câu `redis` tìm văn bản liên quan từ khóa trong trường `TEXT` được index.
- `@category:{book} @price:[0 150]` tìm tài liệu thuộc tag book, giá nằm trong khoảng yêu cầu.
- `SORTBY price ASC` sắp xếp theo trường giá đã được index cho việc sort.

**Không mặc định truy vấn search là transaction đọc nhất quán với nhiều thao tác nghiệp vụ khác.** Khi cần xác nhận tồn kho/giá/tenant hiện tại, phải kiểm tra dữ liệu có thẩm quyền hoặc chọn chính sách nhất quán phù hợp.

### 4.1. TEXT khác TAG, NUMERIC, GEO và VECTOR

| Field type | Trường hợp | Lưu ý |
| --- | --- | --- |
| `TEXT` | Tên/mô tả | Phân tích từ, stemming/stopwords tùy ngôn ngữ và cấu hình |
| `TAG` | Danh mục, trạng thái, tenant scope | Tra cứu chính xác theo nhãn, escape ký tự đặc biệt |
| `NUMERIC` | Giá, tuổi, điểm | Khoảng số, sort; định nghĩa đơn vị |
| `GEO` | Tọa độ point | Cú pháp và phạm vi địa lý, không thay mọi GIS |
| `VECTOR` | Embedding | Cần thuật toán, DIM, TYPE, DISTANCE_METRIC |
| `GEOSHAPE` | Hình học được hỗ trợ theo phiên bản | Không giả định mọi bản Search có đủ polygon predicate |

Một số query parser có ký tự dành riêng như `{ } [ ] @ : - ( )`. Không nối input người dùng chưa xử lý trực tiếp vào biểu thức query — cần escape, validate, whitelist field và param hóa phần hỗ trợ.

### 4.2. Search trên JSON

Khi có RedisJSON, có thể index JSON bằng JSONPath:

```redis
FT.CREATE lab:search:001:json-idx ON JSON PREFIX 1 lab:search:001:jdoc: SCHEMA $.title AS title TEXT $.category AS category TAG $.price AS price NUMERIC
JSON.SET lab:search:001:jdoc:1 $ '{"title":"Redis in practice","category":"book","price":75}'
FT.SEARCH lab:search:001:json-idx "@category:{book}"
```

`ON JSON` và `$.title AS title` không phải cú pháp thay thế cho một Hash nếu dữ liệu thực tế không phải JSON. Khi có JSON nested/array, phải chọn JSONPath phù hợp, vì chỉ các field được định nghĩa trong schema mới được index như mong đợi.

Với tiếng Việt, kiểm tra cụ thể tokenizer/analyzer, dấu, từ ghép, stemming và chất lượng query theo dữ liệu thực. **Không suy ra** Redis Search tự giải quyết mọi yêu cầu tìm kiếm tiếng Việt chính xác như một hệ thống ngôn ngữ học chuyên biệt.

## 5. Điều gì xảy ra khi tạo Search index?

Tạo index mới có thể kích hoạt việc index những document **đã tồn tại** trong phạm vi prefix. Khi các key sau đó thay đổi, Search index được duy trì theo cơ chế của engine.

Điểm cần kiểm tra:

1. **Prefix có đủ hẹp?** `PREFIX` rộng như mọi key của ứng dụng có thể index nhầm hoặc tăng chi phí.
2. **Kiểu dữ liệu đúng?** `ON HASH` không index các key chỉ chứa JSON.
3. **Field type đúng?** Nếu `price` lưu `"unknown"` thay vì số, có thể xảy ra lỗi index hoặc kết quả lọc thiếu.
4. **Index build đã xong?** Trong giai đoạn tạo index lớn, query có thể chưa phản ánh đầy đủ dữ liệu ban đầu.
5. **Có index lỗi không?** Dùng `FT.INFO` để xem số document, tiến độ, bộ nhớ và indexing errors theo version.
6. **Index không thay source of truth.** Dữ liệu gốc trong Hash/JSON vẫn cần được quản trị riêng.

```redis
FT.INFO lab:search:001:catalog-idx
FT.SEARCH lab:search:001:catalog-idx "*" LIMIT 0 0
```

`FT.SEARCH ... LIMIT 0 0` có thể dùng để lấy tổng số hit mà không trả toàn bộ document trong response. Tổng hit **không** tự chứng minh hoàn toàn không có lỗi index; kiểm tra thêm `FT.INFO`, độ trễ cập nhật và đối soát mẫu ID.

### 5.1. Đừng đổi schema trực tiếp bằng niềm tin “mỗi field tự cập nhật”

Index có schema và cấu hình thuật toán. Khi đổi định nghĩa `VECTOR DIM 384` thành `DIM 768` hoặc thay tokenizer, những document cũ/embedding cũ **không tự tương thích**. Cần kế hoạch build index v2, tái tạo embedding, backfill, kiểm thử shadow, switch alias và rollback.

Lệnh `FT.DROPINDEX` xóa index. Nếu dùng tùy chọn **`DD`**, hành vi còn có thể liên quan xóa document nguồn; vì vậy không chạy `FT.DROPINDEX ... DD` trên dữ liệu thật nếu chưa hiểu và được phép. Bài thực hành chỉ xóa **index test không dùng DD**.

## 6. Embedding: vector mang ý nghĩa gì?

Một embedding là mảng số thực do model tạo:

```text
Đoạn A: "Tối ưu latency Redis"
embedding A = [0.12, -0.31, 0.80, ...]

Đoạn B: "Reduce cache response time"
embedding B = [0.09, -0.27, 0.78, ...]
```

Số cụ thể chỉ minh họa, **không phải embedding thực được tính bởi model**. Ý tưởng là các đoạn cùng nội dung/ngữ nghĩa có thể có vị trí gần nhau theo metric đã chọn.

### 6.1. Dimension, kiểu dữ liệu, metric là hợp đồng

Khi index vector cần chốt ít nhất:

| Thuộc tính | Ý nghĩa | Lỗi phổ biến |
| --- | --- | --- |
| `DIM` | Số phần tử mỗi vector | Query 768D vào index 384D |
| `TYPE` | Kiểu số như `FLOAT32`, `FLOAT64` hoặc loại hỗ trợ theo bản | Blob encode sai kiểu/byte length |
| `DISTANCE_METRIC` | `L2`, `COSINE`, `IP` theo hỗ trợ | So score từ hai metric khác nhau như cùng thang |
| Embedding model ID/version | Model và tokenizer đã sinh vector | Dùng model mới query trên vector model cũ |
| Chuẩn hóa | L2 normalization hoặc cách model định nghĩa | Metric/threshold sai khi thay preprocessing |
| Ngôn ngữ và miền dữ liệu | Text tiếng Việt, code, hình ảnh, sản phẩm | Model không phù hợp khiến recall thấp |
| Quyền dữ liệu | Tenant, classification, nhãn bảo mật | Truy hồi nhầm tài liệu người dùng không được đọc |

**Không gộp vector từ hai model khác nhau vào cùng index với kỳ vọng một khoảng cách cosine có ý nghĩa.** Ngay cả khi hai model đều sinh 768 chiều, tọa độ của chúng không có lý do tương thích.

### 6.2. Khoảng cách và độ tương đồng không cùng hướng

Ở query `FT.SEARCH` sử dụng `AS distance`, kết quả thường là **khoảng cách**: càng nhỏ càng gần theo metric đã cấu hình. `VSIM` của Vector Sets thường trả điểm **similarity**: càng cao càng tương tự theo cách đo của Vector Set.

Không dùng một cutoff duy nhất cho cả hai API. Không kết luận “0.85 là tốt” nếu chưa xác nhận ý nghĩa score, preprocessing, model và bộ dữ liệu đánh giá.

### 6.3. Tại sao embedding cần được bảo vệ?

Vector có thể tiết lộ quan hệ ngữ nghĩa với nội dung gốc; metadata đi kèm có thể chứa dữ liệu người dùng, danh tính, tài liệu bí mật hoặc thông tin nội bộ. Không mặc định embedding là dữ liệu đã ẩn danh an toàn để gửi đến mọi dịch vụ bên ngoài.

Phải xem mô hình lưu trữ, thời gian giữ, quyền truy cập, vị trí xử lý dữ liệu, chính sách nhà cung cấp model và cơ chế xóa khi người dùng yêu cầu.

## 7. Tạo vector index với Redis Search

Trường `VECTOR` được khai báo trong `FT.CREATE` với thuật toán index và các cặp attribute:

```text
... embedding VECTOR FLAT 6
    TYPE FLOAT32
    DIM 3
    DISTANCE_METRIC COSINE
```

Trong đó số `6` là **số token của ba cặp tên–giá trị**, không phải dimension. Với dữ liệu ví dụ ba chiều:

```redis
FT.CREATE lab:search:001:vec-idx ON JSON PREFIX 1 lab:search:001:vecdoc: SCHEMA $.title AS title TEXT $.category AS category TAG $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
```

Thêm JSON có embedding là mảng số:

```redis
JSON.SET lab:search:001:vecdoc:1 $ '{"title":"Redis caching","category":"infra","embedding":[1,0,0]}'
JSON.SET lab:search:001:vecdoc:2 $ '{"title":"Redis streams","category":"infra","embedding":[0.9,0.1,0]}'
JSON.SET lab:search:001:vecdoc:3 $ '{"title":"Cooking recipes","category":"food","embedding":[0,1,0]}'
FT.INFO lab:search:001:vec-idx
```

**Đây là vector số tự đặt để minh họa kỹ thuật, không phải embedding ngữ nghĩa thật.** Redis Search index JSON array số theo `$.embedding`; query vector vẫn được truyền thành **binary blob** theo kiểu `TYPE` yêu cầu.

### 7.1. HASH và JSON khác nhau trong biểu diễn vector

| Dữ liệu nguồn | Lưu embedding | Truy vấn vector |
| --- | --- | --- |
| `ON HASH` | Giá trị field vector là binary blob (`FLOAT32` little-endian theo cách mã hóa client) | Truyền binary blob làm query parameter |
| `ON JSON` | JSON array số thực tại JSONPath | Query vector vẫn dùng binary blob làm parameter |
| Vector Set | `VADD ... VALUES N ...` hoặc blob `FP32` | `VSIM ... VALUES N ...` hoặc dạng vector tương ứng |

**Không** ghi chuỗi ASCII `"0.1,0.2,0.3"` vào Hash field `VECTOR FLOAT32` rồi mong engine hiểu như ba số float. Cần mã hóa đúng bytes; cũng không gửi biểu diễn JSON string của query vector cho tham số binary KNN.

### 7.2. FT.SEARCH KNN với tham số blob

Cấu trúc câu truy vấn vector:

```redis
FT.SEARCH lab:search:001:vec-idx "*=>[KNN 2 @embedding $query_vec AS distance]" PARAMS 2 query_vec <FLOAT32_BINARY_BLOB> SORTBY distance ASC DIALECT 2
```

Đây là **mẫu cú pháp**; `<FLOAT32_BINARY_BLOB>` phải được ứng dụng thay bằng **dữ liệu byte nhị phân thật**, không phải chuỗi literal copy vào terminal. `DIALECT 2` cần cho cú pháp truy vấn vector tương ứng.

Có thể lọc metadata trước hoặc kết hợp với KNN theo cú pháp query phù hợp:

```redis
FT.SEARCH lab:search:001:vec-idx "(@category:{infra})=>[KNN 2 @embedding $query_vec AS distance]" PARAMS 2 query_vec <FLOAT32_BINARY_BLOB> SORTBY distance ASC DIALECT 2
```

Đừng gửi tham số vector bằng cách nối chuỗi text của người dùng vào biểu thức search. Dùng API param của client, validate K/DIM và whitelist những field được phép truy vấn.

## 8. FLAT, HNSW và các lựa chọn index vector

Redis Search hỗ trợ những thuật toán tùy version/edition, thông dụng là **FLAT** và **HNSW**. Một số môi trường hiện đại còn hỗ trợ **SVS-VAMANA** và các tùy chọn nén; hãy kiểm tra feature matrix và tài liệu đúng phiên bản thay vì coi mọi thuật toán có mặt ở mọi server.

### 8.1. FLAT: baseline chính xác

FLAT phù hợp:

- Bộ dữ liệu nhỏ hoặc vừa theo cấu hình tài nguyên.
- Cần kết quả nearest-neighbor đầy đủ cho benchmark recall.
- Dữ liệu thay đổi thường xuyên và muốn index đơn giản để kiểm tra tính đúng.
- Chưa có bằng chứng HNSW đem lại cải thiện đủ lớn.

Đổi lại, truy vấn top-K có thể phải so sánh nhiều vector, chi phí phụ thuộc kích thước tập hợp. Không đồng nhất “FLAT chính xác” với “không tốn RAM/CPU”.

### 8.2. HNSW: tìm gần đúng ANN

HNSW xây dựng một đồ thị lân cận nhiều tầng để tìm ứng viên nhanh hơn trên tập lớn, đánh đổi:

- Kết quả **approximate nearest neighbor (ANN)** có thể không luôn trùng kết quả exact.
- Bộ nhớ không chỉ có embedding thô mà còn cấu trúc đồ thị/index.
- Tham số build/query như `M`, `EF_CONSTRUCTION`, `EF_RUNTIME` có thể ảnh hưởng build time, latency, recall và RAM.
- Dữ liệu bị update/delete nhiều cần đánh giá index maintenance, chứ không chỉ đo query trên bộ dữ liệu tĩnh.

**Không có ngưỡng tuyệt đối** “trên N document bắt buộc dùng HNSW”. Quyết định dựa trên recall@K, p95/p99, lượng ghi và ngân sách bộ nhớ ở workload thực.

### 8.3. Hybrid search và filter

Hybrid có thể có nghĩa:

1. **Vector + metadata filter:** chọn ứng viên theo tenant/category/status, rồi tìm vector gần nhất.
2. **Keyword/full-text + semantic:** kết hợp BM25 hoặc điểm text với điểm vector bằng công thức rank fusion/rerank.
3. **Vector retrieval + LLM (RAG):** lấy đoạn phù hợp rồi đưa vào prompt, vẫn phải kiểm soát nguồn, quyền và chất lượng câu trả lời.

Các lệnh/tính năng hybrid chuyên biệt có thể có version tối thiểu riêng. Nếu muốn dùng `FT.HYBRID` hoặc một query dialect nâng cao, kiểm tra nó thực sự tồn tại trên endpoint mục tiêu trước khi xây API phụ thuộc lệnh đó.

**Không** so sánh trực tiếp BM25 score và cosine distance rồi cộng hai số nếu không hiệu chỉnh/chuẩn hóa ranking phù hợp.

## 9. Redis Vector Sets: một lựa chọn khác với FT.SEARCH VECTOR

Redis 8.0 giới thiệu **Vector Sets**, một kiểu dữ liệu chuyên lưu member kèm vector và tìm tương tự. Nó có các lệnh:

```text
VADD, VSIM, VCARD, VDIM, VEMB, VINFO, VREM,
VSETATTR, VGETATTR, ...
```

Các lệnh được thêm ở những phiên bản mới có thể chưa tồn tại ở 8.0; không giả định một lệnh bất kỳ bắt đầu bằng `V` luôn có trên mọi bản 8.x.

### 9.1. Ví dụ hoàn chỉnh chỉ dùng redis-cli (Redis 8+)

```redis
VADD lab:search:001:points VALUES 2 1 0 pt:A
VADD lab:search:001:points VALUES 2 0.9 0.1 pt:B
VADD lab:search:001:points VALUES 2 -1 0 pt:C

TYPE lab:search:001:points
VCARD lab:search:001:points
VDIM lab:search:001:points
VSIM lab:search:001:points VALUES 2 1 0
VSIM lab:search:001:points ELE pt:A WITHSCORES COUNT 3
```

Kỳ vọng:

- `TYPE` là `vectorset`.
- `VCARD` bằng `3`.
- `VDIM` bằng `2`.
- Các truy vấn similarity ưu tiên những vector gần vector được yêu cầu; thứ tự/điểm chi tiết phụ thuộc biểu diễn và lựa chọn thuật toán.

Có thể gắn thuộc tính JSON cho member:

```redis
VSETATTR lab:search:001:points pt:A '{"category":"guide","public":true}'
VGETATTR lab:search:001:points pt:A
```

`VSIM` có hỗ trợ một số dạng lọc thuộc tính với `FILTER` theo biểu thức riêng của Vector Sets. Đừng nhầm nó với cú pháp `FT.SEARCH @category:{guide}`; hai hệ query/filter có ngữ nghĩa và giới hạn khác nhau.

### 9.2. VECTOR Set với Query Engine không phải một index dùng chung

Một `vectorset` là **một key kiểu dữ liệu riêng**. Lệnh `VADD` không tạo Hash/JSON document để tự xuất hiện trong `FT.SEARCH` của một index tài liệu khác. Nếu dùng cả hai cơ chế, bạn phải thiết kế đồng bộ member ID, vòng đời, quyền và tính nhất quán rõ ràng.

| Tiêu chí | Search index `VECTOR` | Vector Set |
| --- | --- | --- |
| Đối tượng index | Trường vector trong Hash/JSON document | Member trong một key `vectorset` |
| Tạo | `FT.CREATE ... VECTOR ...` | `VADD` có thể tạo key |
| Query | `FT.SEARCH`/query dialect phù hợp | `VSIM` |
| Kết hợp TEXT/TAG/NUMERIC | Query Engine phong phú | Thuộc tính/filter của Vector Sets có phạm vi riêng |
| Vận hành | Index schema, `FT.INFO`, rebuild/backfill | `VINFO`, `VDIM`, `VCARD`, metadata member |
| Khi cần | Document search, semantic + nhiều filter | Similarity set gọn, use case phù hợp filter đơn giản |

Không nên xây cả hai bản sao dữ liệu ngay từ đầu nếu không có yêu cầu cụ thể. Mỗi bản sao có thể tiêu tốn memory và tạo vấn đề đồng bộ khi tài liệu bị sửa/xóa.

## 10. Điều kiện triển khai số 1: đúng model, dimension và format

Một lỗi chỉ số thường gặp: model cũ sinh 384D, model mới sinh 768D, nhưng Search index vẫn khai báo `DIM 384`. Redis có thể trả lỗi khi ghi/query hoặc không index dữ liệu đúng như mong đợi.

**Hợp đồng vector** nên được lưu bằng cấu hình có version:

```yaml
embeddingModel: example-model-v2
dimension: 384
dtype: FLOAT32
metric: COSINE
normalization: model-defined
chunkPolicy: paragraph-v3
indexSchemaVersion: search-v2
```

Đây là **mẫu mô tả khái niệm**, không phải file cấu hình được tạo trong module. Giá trị ví dụ không phải tên một embedding model bắt buộc.

### 10.1. Số byte trên mỗi vector

Với `FLOAT32`, mỗi thành phần chiếm **4 byte** dữ liệu thô. Ví dụ:

| DIM | Bytes thô mỗi vector | 100.000 vector (chưa overhead) |
| ---: | ---: | ---: |
| 384 | 1.536 B | Khoảng 153,6 MB |
| 768 | 3.072 B | Khoảng 307,2 MB |
| 1.536 | 6.144 B | Khoảng 614,4 MB |

Con số chỉ tính mảng float32 thô, **không tính** key, field, document, index FLAT/HNSW, quantization, allocator, snapshot fork và replication. Với HNSW, đồ thị có thể bổ sung lượng RAM đáng kể. Khi dữ liệu lớn, cần đo `INFO memory`, `FT.INFO`/`VINFO`, RSS, COW lúc persistence và peak memory khi build index.

### 10.2. Little-endian cho vector nhị phân

Với Hash vector field `TYPE FLOAT32` và blob `FP32` của Vector Set, các ví dụ client chính thức mã hóa float 32-bit theo **little-endian**. Nếu Java gửi `ByteBuffer` big-endian mặc định, byte length có thể vẫn đúng nhưng các giá trị giải mã bị sai; lỗi đôi khi chỉ biểu hiện bằng ranking vô nghĩa.

JSON embedding là array số, nhưng **query param KNN vẫn là blob**. Chuẩn hóa helper mã hóa một lần, có unit test với một vector nhỏ xác định.

### 10.3. NaN, Infinity và vector không hợp lệ

Từ chối các giá trị NaN/Infinity; kiểm tra dimension, số byte, magnitude/range hợp lý và model version trước khi ghi. Với cosine, các vector gần như toàn số 0 hoặc không có norm phù hợp có thể gây lỗi/điểm không có ý nghĩa tùy engine. Thiết kế validation theo metric và model thực, không dùng vector zero fallback khi embedding service lỗi rồi index vào production.

## 11. Điều kiện triển khai số 2: latency và chất lượng truy vấn

Một vector index nhanh nhưng trả sai đoạn tài liệu vẫn không đáp ứng sản phẩm. Ngược lại, exact search chuẩn nhưng p99 vượt SLO cũng chưa đạt.

| Nhóm metric | Đo cái gì | Vì sao |
| --- | --- | --- |
| Recall@K | Bao nhiêu true neighbors có mặt trong top K | Đánh giá ANN so với ground truth FLAT |
| Precision@K, NDCG | Mức liên quan của kết quả với truy vấn | Đánh giá semantic/product quality |
| p50/p95/p99 | Độ trễ index query và API | Kiểm tra SLO, tail latency |
| Index build/rebuild time | Tạo index với dữ liệu hiện hữu | Tính downtime, rollout |
| Ingest/update latency | Từ ghi document tới thấy trong search | Độ tươi dữ liệu |
| Memory per vector | RAM gồm data+index+overhead | Capacity planning |
| Throughput và concurrency | QPS, số kết nối, throughput ghi | Tránh saturate một shard |
| Filter selectivity | Bao nhiêu tài liệu qua filter tenant/tag | Ảnh hưởng plan query |
| Failure rate | Index errors, timeout, OOM, OOM kill | Reliability |
| Cost | RAM, CPU, replica, snapshot và vận hành | Hiệu quả kiến trúc |

### 11.1. Bộ dữ liệu benchmark phải đại diện thực tế

Benchmark ít nhất:

1. Corpus 10k, 100k, 1M tài liệu có phân bố độ dài/tenant thật.
2. Query phổ biến, query hiếm, tiếng Việt có dấu/không dấu và query đa nghĩa.
3. Bộ lọc rất chọn lọc và bộ lọc rất rộng.
4. Truy vấn đồng thời trong lúc cập nhật/expire document.
5. Query với top-K=5/10/50 và điều kiện không có kết quả.
6. Memory pressure, snapshot/AOF rewrite, failover và khởi động lại.
7. Hệ số overlap giữa các chunk văn bản và số chunk trên mỗi document.

Không nên so FLAT và HNSW chỉ bằng latency trung bình khi bộ dữ liệu 100 vector. Đo **chất lượng** và **tài nguyên** đồng thời; cần giữ cùng model, metric, corpus và bộ query.

## 12. Điều kiện triển khai số 3: index freshness, TTL và lifecycle

Search index là cấu trúc phục vụ truy vấn, không thay thế dữ liệu nguồn. Trong một số thời điểm, tài liệu đã được ghi nhưng index chưa xây xong hoặc quá trình cập nhật chưa ổn định; query có thể thiếu kết quả.

### 12.1. Khi index đang build

```redis
FT.INFO lab:search:001:catalog-idx
```

Xem những thông tin được phiên bản thực tế trả về như `indexing`, `percent_indexed`, `num_docs`, `indexing failures`, field errors và memory statistics. Không tuyên bố data đầy đủ chỉ vì `FT.CREATE` trả `OK`. Với index lớn tạo trên dữ liệu đã có, cần đợi build/backfill hoàn tất theo metric rồi mới chuyển traffic.

### 12.2. Expiration và deletion

- Hash/JSON document có TTL ở cấp Redis key theo `EXPIRE`; khi key bị xóa/hết hạn, index cần phản ánh biến động tương ứng theo engine.
- Nếu một product bị xóa vì yêu cầu dữ liệu cá nhân, phải xóa khỏi **nguồn chính thức**, cache/index liên quan và các bản snapshot/backup theo chính sách.
- Vector Set TTL áp trên **toàn key vectorset** (trong mô hình TTL Redis thông thường); đừng coi mỗi member có TTL riêng mặc định.
- `FT.DROPINDEX` không phải cơ chế kiểm soát retention cho mọi key gốc; phải phân biệt việc xóa index, xóa document, backup và dữ liệu nguồn.

### 12.3. Versioned index và zero-downtime rollout

Một quy trình an toàn:

```text
index v1 đang phục vụ
  ↓
tạo index v2 với PREFIX riêng hoặc schema/model mới
  ↓
backfill data/embedding v2
  ↓
kiểm tra FT.INFO, sampling và đối chiếu chất lượng
  ↓
shadow query / canary / kiểm thử tenant isolation
  ↓
đổi alias hoặc cấu hình routing sang v2
  ↓
duy trì rollback window có giới hạn
  ↓
dọn index v1 đúng phạm vi
```

Đừng xóa `v1` trước khi `v2` có đủ dữ liệu. Nếu index thay đổi `DIM` hoặc model, cả writer và reader phải được chuyển version một cách đồng bộ.

## 13. Điều kiện triển khai số 4: Redis Cluster và phân tán truy vấn

Redis Cluster phân Redis key theo hash slot. Với Hash/JSON document, mỗi document key thuộc một slot; Search/Query Engine có cơ chế truy vấn phân tán tùy edition/topology và cấu hình, cần kiểm tra tài liệu vận hành và thực tế server.

Một số hệ quả quan trọng:

- Không coi mọi `FT.SEARCH` trên cluster bất kỳ đều có cùng capability/performance với Redis Cloud/Software hoặc standalone.
- Khi query có `LIMIT`, `SORTBY`, vector top-K và filter phân tán, việc gom kết quả giữa shard, cấu hình fan-out và partial failure có thể ảnh hưởng p99/chất lượng. Đo recall/end-to-end thay vì chỉ trên một shard.
- Một **Vector Set là một Redis key**; không tự chia vector member của một key đó ra hàng chục node chỉ vì cluster tăng node. Cần partition thành nhiều key khi thật sự có nhu cầu, sau đó merge/rerank tại ứng dụng nếu muốn top-K toàn cục.
- Hash tag quá rộng có thể dồn nhiều key vào một slot; không đưa mọi vector tenant vào `{all}` chỉ để tránh CROSSSLOT.
- Khi index/search engine quản lý nhiều shard, phải kiểm tra quyền và route client theo mô hình hỗ trợ, không tự giả định `MOVED`/`ASK` sẽ được xử lý giống lệnh một key.

Ví dụ partition Vector Sets:

```text
vectors:{tenant42:part0}
vectors:{tenant42:part1}
vectors:{tenant42:part2}
```

Nếu tìm top 10 trên cả tenant, phải query **đủ partition liên quan**, lấy ứng viên và merge theo một thước đo nhất quán. Lấy top 10 từ mỗi partition rồi merge có thể là chiến lược gần đúng phù hợp, nhưng cần tính giới hạn fan-out, metric và failure mode. Không có một lệnh `VSIM` native trên nhiều key khác slot mà tự bảo đảm snapshot toàn cluster.

## 14. Điều kiện triển khai số 5: ACL, tenant isolation và dữ liệu nhạy cảm

Search index có thể đọc nhiều document theo predicate, khác với API chỉ biết một key. Vì vậy, lỗi ACL/tenant filter có thể gây rò rỉ diện rộng.

### 14.1. Kiểm tra quyền từ đầu tới cuối

- Xác thực người gọi ở tầng ứng dụng.
- Xác định tenant và role **từ session/token đã được xác thực**, không tin hoàn toàn query param.
- Trong Search index có field/namespace tenant bắt buộc; áp filter ở nơi có thể giới hạn retrieval trước khi kết quả được trả.
- Sau retrieval, kiểm tra quyền và tình trạng xóa/thu hồi tại nguồn thẩm quyền nếu nghiệp vụ nhạy cảm.
- Redis ACL giới hạn command/key pattern của **Redis client**, không thay thế authorization của từng người dùng cuối.
- Không cho client tự viết query DSL tự do trên index dữ liệu đa tenant nếu chưa có query builder/allowlist bảo vệ.
- Không ghi raw PII/secrets vào embedding hoặc log kết quả search không cần thiết.

### 14.2. Vector không thay thế quyền truy cập

Một vector query của user A có thể gần về mặt ngữ nghĩa với tài liệu bí mật user B. Similarity cao chỉ nói đến điểm số trong không gian embedding, **không cho phép bypass permission**. Hệ thống RAG còn có thêm nguy cơ nội dung tài liệu truy hồi chứa chỉ dẫn không đáng tin cậy; phải phân biệt data retrieved với instruction của hệ thống.

### 14.3. Phân tách index theo tenant hay filter chung?

| Thiết kế | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Một index/namespace riêng mỗi tenant | Giảm nguy cơ lẫn dữ liệu và dễ lifecycle | Rất nhiều tenant tạo overhead index/ops |
| Index chung có field tenant | Dễ vận hành tập trung, dùng chung tài nguyên | Filter/authorization bắt buộc, nguy cơ lộ khi query sai |
| Phân vùng theo nhóm tenant | Cân bằng quy mô và isolation | Quản lý route/partition phức tạp |

Không có lựa chọn duy nhất; quyết định theo yêu cầu compliance, quy mô tenant, isolation và chi phí memory/index.

## 15. Java Jedis: ghi embedding và truy vấn KNN có tham số

Các phiên bản Jedis hiện đại có hỗ trợ Redis Search API và Vector Sets theo mức độ khác nhau. Vì tên class và overload có thể thay đổi theo phiên bản, ví dụ dưới đây sử dụng **Jedis kiểu client có API `ftSearch`** theo tài liệu Redis Jedis hiện đại, còn cấu hình kết nối/TLS/ACL được đưa từ ngoài vào.

### 15.1. Biến float[] thành binary FLOAT32 little-endian

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class Float32Vectors {
    private Float32Vectors() {}

    public static byte[] encode(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim || expectedDim <= 0) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }

        ByteBuffer buffer = ByteBuffer
                .allocate(Math.multiplyExact(expectedDim, Float.BYTES))
                .order(ByteOrder.LITTLE_ENDIAN);

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("NaN/Infinity not permitted");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }
}
```

Đoạn mã Java chuẩn, không phụ thuộc Redis client. Kiểm tra thêm model version và metric bên ngoài helper này.

### 15.2. Ghi Hash vector với Jedis

```java
import java.nio.charset.StandardCharsets;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class EmbeddingWriter {
    private final JedisPool pool;

    public EmbeddingWriter(JedisPool pool) {
        this.pool = pool;
    }

    public void putDocument(String id, String content, float[] embedding) {
        if (id == null || !id.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid ID");
        }
        byte[] blob = Float32Vectors.encode(embedding, 384);
        String key = "lab:search:001:embed-doc:" + id;

        try (Jedis jedis = pool.getResource()) {
            jedis.hset(key, "content", content);
            jedis.hset(
                key.getBytes(StandardCharsets.UTF_8),
                "embedding".getBytes(StandardCharsets.UTF_8),
                blob
            );
        }
    }
}
```

Ví dụ giả định index đã được tạo trước trên prefix `lab:search:001:embed-doc:` với `VECTOR TYPE FLOAT32 DIM 384`. Không có nghĩa ghi Hash sẽ tự tạo index. Hai lần `HSET` riêng có thể được quan sát trong trạng thái document tạm thời thiếu vector; nếu yêu cầu atomicity toàn record, cần thiết kế transaction/pipeline/ghi đồng bộ phù hợp và kiểm chứng trên hệ thống đang chạy.

### 15.3. Gọi FT.SEARCH KNN với binary parameter

Mẫu theo API Jedis Search phổ biến hiện đại:

```java
import java.util.List;
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.search.Document;
import redis.clients.jedis.search.Query;

public final class EmbeddingSearch {
    private final RedisClient client;

    public EmbeddingSearch(RedisClient client) {
        this.client = client;
    }

    public List<Document> search(float[] queryEmbedding, int k) {
        if (k < 1 || k > 50) {
            throw new IllegalArgumentException("Invalid top K");
        }

        byte[] blob = Float32Vectors.encode(queryEmbedding, 384);

        Query query = new Query("*=>[KNN $K @embedding $BLOB AS distance]")
                .returnFields("content", "distance")
                .addParam("K", k)
                .addParam("BLOB", blob)
                .setSortBy("distance", true)
                .dialect(2);

        return client.ftSearch("lab:search:001:embed-idx", query).getDocuments();
    }
}
```

Đây là ví dụ hướng dẫn cho Jedis API có `RedisClient`, `Query`, `Document`, `ftSearch`; kiểm tra dependency thực tế và khả năng cluster của client trước khi sử dụng. `content` trả về phải được kiểm tra quyền/tenant tại service; không expose document chưa được phân quyền.

**Không tạo embedding ngay trong Redis:** Java cần gọi model/service tương ứng để sinh mảng float trước khi gọi helper. Phải có timeout và fallback khi embedding service không hoạt động, không thay bằng mảng toàn 0 rồi cho rằng kết quả còn ý nghĩa.

## 16. Kiến trúc ứng dụng: nguồn dữ liệu, embedding và Search

Một luồng triển khai phổ biến:

```mermaid
flowchart TD
    A[Source of truth: DB / tài liệu] --> B[Event / outbox / CDC]
    B --> C[Chunking + metadata + embedding model]
    C --> D[Redis Hash/JSON document + Search index]
    E[Query từ người dùng] --> F[Xác thực tenant/quyền]
    F --> G[Generate query embedding]
    G --> H[FT.SEARCH KNN + filter]
    D --> H
    H --> I[Đối chiếu quyền, freshness và nguồn]
    I --> J[Top-K / rerank / trả về]
```

### 16.1. Dữ liệu nguồn và index có thể lệch

Nếu database đã cập nhật tài liệu nhưng event index update bị chậm, Redis Search có thể trả snippet cũ. Nếu xóa ở nguồn mà chưa xóa index, user có thể vẫn tìm thấy dữ liệu cần được thu hồi.

Giải pháp:

- Dùng outbox/CDC có event ID và retry.
- Updater idempotent, tránh event đến trễ ghi đè model/version mới.
- Theo dõi `index_update_lag`, index failures và reconciliation.
- Có khả năng rebuild/index v2 từ nguồn chính thức.
- Áp quy trình xóa đồng bộ theo chính sách dữ liệu.
- Với dữ liệu nhạy cảm, kiểm tra quyền/freshness ở tầng sau retrieval.

### 16.2. Redis Search trong RAG

Redis Search có thể làm **retrieval layer**: tìm những đoạn liên quan, kèm ID/tài liệu nguồn. RAG đúng đắn cần thêm:

1. Chunk boundary có ngữ cảnh, không cắt bỏ thông tin quan trọng.
2. Embedding model tương thích ngôn ngữ và kiểu tài liệu.
3. Metadata nguồn, thời điểm cập nhật, tenant, ACL và version.
4. Ranking/reranking và threshold đã hiệu chỉnh bằng tập test.
5. Giới hạn số chunk, token budget, xử lý kết quả rỗng.
6. Trích dẫn nguồn tới document gốc, không giả định đoạn truy hồi luôn đúng.
7. Bảo vệ prompt injection từ nội dung truy hồi không đáng tin cậy.

Redis không tự đảm bảo câu trả lời LLM chính xác chỉ vì KNN trả được top-K.

## 17. Checklist production readiness

| Nhóm | Câu hỏi bắt buộc | Bằng chứng cần lưu |
| --- | --- | --- |
| Phiên bản/edition | Endpoint chạy bản nào, Search/Vector Sets có không? | `INFO server`, `COMMAND INFO`, kết quả smoke |
| Quyền | User ứng dụng được gọi lệnh cần thiết không? | ACL review, kết quả thử dưới identity thật |
| Schema | Hash hay JSON? Model DIM/TYPE/metric là gì? | `FT.INFO`, schema version, embedding contract |
| Model | Model version, tokenizer, normalization? | Artifact/model ID và pipeline config |
| Index build | Backfill xong, có lỗi indexing không? | `FT.INFO`, index failure metrics, record sampling |
| Correctness | Recall@K, tiếng Việt, filter/tenant, query rỗng? | Test fixtures và golden dataset |
| Performance | p95/p99, QPS, write load, index memory? | Load test, `INFO memory`, GC/snapshot metrics |
| Lifecycle | TTL, delete, GDPR/privacy, rebuild/rollback? | Runbook, backup và test phục hồi |
| Cluster | Query phân tán, hot key, partial failures? | Topology test/metrics và shard budget |
| Security | TLS, ACL, tenant isolation, query injection? | Threat model, audit log, policy tests |
| Resilience | Model API/Redis unavailable thì sao? | Circuit breaker, fallback, timeout policy |
| Cost | RAM/document/vector, replication, COW, cloud fee? | Capacity estimate + benchmark thực |
| Observability | Query latency, lỗi parser, KNN miss, index lag? | Dashboard, tracing, alerts |

### 17.1. Gate tối thiểu trước khi bật traffic

Chỉ cân nhắc chuyển traffic thực nếu:

- Smoke test theo đúng service identity **PASS**.
- Schema và model contract tương thích trên dữ liệu thực.
- Index build đã hoàn thành, không có lỗi nghiêm trọng chưa xử lý.
- Mẫu truy vấn tenant isolation và authorization **PASS**.
- Recall/precision/latency/memory dưới giới hạn đã thống nhất.
- Có backfill, rollback và kế hoạch xóa index v1 đúng phạm vi.
- Đã thử failover/restart/timeout và biết tình huống giữ/mất kết quả.

Không nên dựa duy nhất vào chứng cứ local Docker pass để suy ra Redis managed production cùng phiên bản lệnh/ACL/topology.

## 18. Bài thực hành: kiểm tra đủ tính năng trước khi thiết kế

**Điều kiện:** Redis test riêng được phép tạo/xóa index. Các bài `FT.*` yêu cầu Redis Search; các bài `VADD`/`VSIM` yêu cầu Redis có Vector Sets từ 8.0. Nếu thiếu capability, **dừng bài tương ứng và ghi BLOCKED_BY_CAPABILITY**, không tự ý tải module hoặc nâng cấp production.

### 18.1. Ghi thông tin phiên bản và lệnh

```redis
PING
INFO server
COMMAND INFO FT.CREATE FT.SEARCH FT.INFO JSON.SET VADD VSIM
```

Ghi lại server version, Search/JSON/Vector Set support, identity/ACL và lỗi nếu có. Nếu lệnh command-info bị chặn do policy, hỏi DBA hoặc dùng test chức năng trong môi trường hợp lệ.

### 18.2. Thử full-text + TAG + NUMERIC

```redis
FT.CREATE lab:search:001:lab-text-idx ON HASH PREFIX 1 lab:search:001:labdoc: SCHEMA title TEXT category TAG price NUMERIC SORTABLE
HSET lab:search:001:labdoc:1 title "Redis caching tips" category book price 100
HSET lab:search:001:labdoc:2 title "Java backend guide" category book price 150
HSET lab:search:001:labdoc:3 title "Noise cancelling headset" category gadget price 200
FT.SEARCH lab:search:001:lab-text-idx "redis"
FT.SEARCH lab:search:001:lab-text-idx "@category:{book} @price:[0 120]"
FT.SEARCH lab:search:001:lab-text-idx "*" LIMIT 0 0
FT.INFO lab:search:001:lab-text-idx
```

Trả lời:
- Tài liệu nào có từ `redis`?
- Kết quả của filter `book` và giá ≤120 gồm document nào?
- `FT.INFO` cho biết có đang indexing, có indexing errors không?
- Vì sao `LIMIT 0 0` không được dùng để kết luận index hoàn toàn chính xác?

### 18.3. Thử JSON và vector schema

```redis
FT.CREATE lab:search:001:lab-vector-idx ON JSON PREFIX 1 lab:search:001:labvec: SCHEMA $.title AS title TEXT $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE
JSON.SET lab:search:001:labvec:1 $ '{"title":"Redis topic","embedding":[1,0,0]}'
JSON.SET lab:search:001:labvec:2 $ '{"title":"Java topic","embedding":[0,1,0]}'
FT.INFO lab:search:001:lab-vector-idx
```

Đây là bài kiểm tra **tạo schema và index tài liệu**, không phải một KNN query hoàn chỉnh vì `FT.SEARCH KNN` cần query parameter binary. Nếu muốn tìm KNN, dùng helper `Float32Vectors.encode` ở mục 15 để gửi blob 3 chiều bằng client hỗ trợ Search; đừng copy ký hiệu placeholder như literal.

Truy vấn mẫu (**không chạy nguyên văn phần placeholder**):

```text
FT.SEARCH lab:search:001:lab-vector-idx
  "*=>[KNN 2 @embedding $q AS distance]"
  PARAMS 2 q <binary-FLOAT32-little-endian-of-[1,0,0]>
  SORTBY distance ASC DIALECT 2
```

Nếu query trả lỗi dimension/type, đối chiếu định dạng blob `3 × 4 = 12 byte` và schema. Nếu index báo lỗi, xem `FT.INFO`/field errors.

### 18.4. Thử Vector Sets

```redis
VADD lab:search:001:lab-vectors VALUES 2 1 0 doc:1
VADD lab:search:001:lab-vectors VALUES 2 0.8 0.2 doc:2
VADD lab:search:001:lab-vectors VALUES 2 -1 0 doc:3
TYPE lab:search:001:lab-vectors
VCARD lab:search:001:lab-vectors
VDIM lab:search:001:lab-vectors
VSIM lab:search:001:lab-vectors VALUES 2 1 0
VSIM lab:search:001:lab-vectors ELE doc:1 WITHSCORES COUNT 3
VINFO lab:search:001:lab-vectors
```

Ghi thứ tự member, số chiều, cardinality và giá trị similarity. So sánh với tài liệu chính thức về `VSIM` — **không** so điểm similarity này với khoảng cách `FT.SEARCH` như cùng một thang.

### 18.5. Dọn đúng dữ liệu thử nghiệm

Chỉ khi **index thuộc bài học này** đã được xác nhận không có người khác sử dụng:

```redis
FT.DROPINDEX lab:search:001:smoke
FT.DROPINDEX lab:search:001:catalog-idx
FT.DROPINDEX lab:search:001:json-idx
FT.DROPINDEX lab:search:001:vec-idx
FT.DROPINDEX lab:search:001:lab-text-idx
FT.DROPINDEX lab:search:001:lab-vector-idx
```

Lệnh `FT.DROPINDEX` có thể trả “unknown index” nếu index chưa từng được tạo; bỏ qua lỗi đó trên môi trường test sau khi xác nhận phạm vi. **Không thêm `DD`** vào những lệnh trên.

Xóa riêng các key do bài học tạo ra:

```redis
UNLINK lab:search:001:smoke-doc:1 lab:search:001:smoke-vs
UNLINK lab:search:001:product:101 lab:search:001:product:102 lab:search:001:product:103
UNLINK lab:search:001:jdoc:1
UNLINK lab:search:001:vecdoc:1 lab:search:001:vecdoc:2 lab:search:001:vecdoc:3
UNLINK lab:search:001:points
UNLINK lab:search:001:labdoc:1 lab:search:001:labdoc:2 lab:search:001:labdoc:3
UNLINK lab:search:001:labvec:1 lab:search:001:labvec:2 lab:search:001:lab-vectors
```

Không dùng `FLUSHDB`, `FLUSHALL`, xóa wildcard theo prefix rộng, hoặc `FT.DROPINDEX ... DD` trên môi trường dùng chung.

## 19. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| `ERR unknown command 'FT.CREATE'` | Binary/edition không có Search hoặc endpoint không hỗ trợ | Version, distribution, `COMMAND INFO`, nhà cung cấp |
| `NOPERM` | User kết nối thiếu quyền Search/index | Redis ACL và service identity |
| `FT.INFO` báo index không tồn tại | Chưa tạo, sai tên index, nhầm database/endpoint | Tên index, deployment và smoke |
| `FT.SEARCH` không thấy document vừa ghi | Prefix/type/schema sai, lỗi indexing hoặc chưa index xong | `FT.INFO`, key `TYPE`, field errors |
| `@category:{book}` không đúng kết quả | Dữ liệu không canonical, TAG escape/delimiter sai | Schema TAG, dữ liệu, query parser |
| KNN báo blob sai kích thước | `DIM` không khớp hoặc encode sai `TYPE` | DIM × bytes per element, little-endian |
| KNN kết quả kém dù không báo lỗi | Model/query encoder khác model corpus, metric sai | Model version, normalization, recall test |
| ANN nhanh nhưng miss true neighbors | HNSW/ANN tuning chưa phù hợp | Recall@K so FLAT, EF và filter selectivity |
| `VSIM` unknown command | Version chưa có Vector Sets hoặc lệnh bị giới hạn | Redis 8+ capability, ACL và endpoint |
| `TYPE key` không phải `vectorset` | Đang dùng Hash/ZSET/String key khác | Key namespace, thao tác tạo |
| Memory tăng mạnh sau `FT.CREATE` | Index build và graph overhead | `INFO memory`, `FT.INFO`, benchmark |
| Kết quả chứa tài liệu tenant khác | Filter/ACL sai hoặc index dùng chung thiếu isolation | Threat model, integration tests, audit |
| RAG trả kết quả cũ sau xóa | Index/CDC lag, cache stale | Outbox/reconcile, source of truth, delete pipeline |
| Local chạy, production báo lỗi | Redis version, edition, ACL hoặc client lệch | Matrix môi trường, smoke bằng identity production |

**Ưu tiên chẩn đoán theo thứ tự:** xác định endpoint → xác định capability → xác định index/schema → xác định dữ liệu → xác định query format → xác định permission/consistency → cuối cùng mới tối ưu hiệu năng.

## 20. Lựa chọn công nghệ: khi nào Redis đủ, khi nào cần hệ thống khác?

| Tình huống | Redis Search/Vector Sets | Khi nên cân nhắc giải pháp khác/kết hợp |
| --- | --- | --- |
| Cache theo ID, tra cứu key | Redis lõi là đủ | Không cần Search index |
| Full-text vừa phải và filter trên Hash/JSON | Redis Search phù hợp nếu capability/QA pass | Phân tích tiếng Việt chuyên sâu, ranking phức tạp |
| Semantic retrieval với vector và metadata đơn giản | Vector Sets hoặc Search vector | Cần phép lọc rất phức tạp hoặc chức năng vector chuyên sâu |
| Semantic + full-text + filter/ranking phong phú | Search `VECTOR` + query engine | Có thể bổ sung reranker/search engine nếu quality chưa đạt |
| RAG nội bộ có bảo mật theo tài liệu | Redis có thể làm retrieval index | Cần ACL document, source truth, audit, chống injection |
| Hàng tỷ vector, multiregion, capacity cực lớn | Có thể dùng giải pháp Redis phù hợp edition | Cần so với vector DB/search chuyên dụng và chi phí thực |
| Nghiệp vụ giao dịch/đúng một lần | Redis index chỉ là read path | DB transaction/outbox/idempotency |
| Truy vấn GIS polygon/spatial join/route | Search hỗ trợ geo nhất định | PostGIS/routing engine cho yêu cầu không gian chuyên sâu |

Không chọn theo khẩu hiệu “Redis là vector database” hay “vector database chuyên dụng luôn tốt hơn”. Phải dựa trên **capability thực tế, chất lượng truy hồi, latency, tổng chi phí và độ an toàn dữ liệu**.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Một Redis server trả `PONG` và `HSET` chạy được. Có thể kết luận `FT.CREATE` và `VSIM` cũng chạy được không? Nêu các bước kiểm tra.

**Câu 2.** Vì sao `SCAN MATCH product:*` không thay thế được `FT.SEARCH` tìm theo `category` và `price`?

**Câu 3.** Redis 8 tích hợp Search/JSON và có Vector Sets; điều gì vẫn phải kiểm tra trước khi triển khai trên Redis Cloud hoặc managed Redis cụ thể?

**Câu 4.** Một Hash `embedding` chứa chuỗi `"0.1,0.2,0.3"`. Vì sao chưa đủ để chạy KNN trên field `VECTOR FLOAT32 DIM 3`?

**Câu 5.** `FT.CREATE ... VECTOR FLAT 6 TYPE FLOAT32 DIM 3 DISTANCE_METRIC COSINE`: con số `6` là dimension hay số token thuộc các cặp thuộc tính?

**Câu 6.** Trong Redis Search, dữ liệu vector của Hash và JSON khác nhau thế nào? Query KNN cần truyền dữ liệu theo định dạng nào?

**Câu 7.** Model A và model B đều sinh 768D. Có thể dùng vector của model B để tìm trong index model A mà không đánh giá lại không?

**Câu 8.** HNSW có ưu điểm gì so với FLAT? Để biết ANN có đủ tốt cần đo metric nào?

**Câu 9.** `VSIM` và `FT.SEARCH ... AS distance` có cùng hướng score không? Vì sao không nên dùng một threshold chung?

**Câu 10.** Một kết quả vector rất giống tài liệu thuộc tenant khác. Hệ thống có được trả nội dung đó cho người dùng hiện tại không?

**Câu 11.** Sau `FT.CREATE` index với một triệu document cũ, ứng dụng có thể chuyển 100% traffic ngay vì nhận `OK` không?

**Câu 12.** Vì sao một Vector Set rất lớn không tự chia member qua các Redis Cluster node?

**Câu 13.** 100.000 vector FLOAT32, DIM 768 cần tối thiểu bao nhiêu RAM cho các float thô, chưa tính HNSW/data overhead?

**Câu 14.** Khi thay embedding model từ DIM 384 sang DIM 768, kế hoạch migration an toàn cần có những bước nào?

**Câu 15.** Redis Search phù hợp làm retrieval trong RAG, nhưng hệ thống cần thêm những thành phần nào để tránh trả tài liệu cũ, lộ bí mật hoặc tạo câu trả lời thiếu căn cứ?

**Gợi ý đáp án:** (1) Không; kiểm tra version, `COMMAND INFO`, ACL và smoke thực. (2) `SCAN` tìm tên key, không lập chỉ mục nội dung/ranking. (3) Edition/endpoint/ACL/index type/version/client và resource. (4) Cần blob binary FLOAT32, dimension/endianness đúng. (5) Sáu token của ba cặp. (6) Hash dùng blob, JSON dùng numeric array, query param dùng blob. (7) Không; không gian model khác. (8) ANN nhanh hơn trên dữ liệu phù hợp nhưng approximate; đo recall@K và latency/memory. (9) Không; distance nhỏ tốt, similarity lớn tốt. (10) Không; authorization bắt buộc. (11) Không; phải kiểm tra indexing complete/errors và quality. (12) Một key thuộc một slot/node tại một thời điểm. (13) Khoảng 307,2 MB cho mảng float thô. (14) Model/index v2, backfill, shadow, switch, rollback. (15) Source truth, ACL, outbox, idempotency/update, citation, rerank và chống prompt injection.

## Tài liệu tham khảo

- [Redis Search — tổng quan full-text, metadata, vector và geospatial](https://redis.io/docs/latest/develop/interact/search-and-query/)
- [Redis FT.CREATE — tạo index và định nghĩa field](https://redis.io/docs/latest/commands/ft.create/)
- [Redis FT.SEARCH — query, dialect và KNN](https://redis.io/docs/latest/commands/ft.search/)
- [Redis FT.INFO — trạng thái, kích thước và lỗi indexing](https://redis.io/docs/latest/commands/ft.info/)
- [Redis Search indexing — Hash/JSON schema và vector arrays](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/)
- [Redis vector search concepts — FLAT, HNSW, KNN, metric](https://redis.io/docs/latest/develop/ai/search-and-query/vectors/)
- [Redis vector fields — TYPE, DIM, DISTANCE_METRIC](https://redis.io/docs/latest/develop/ai/search-and-query/indexing/field-and-type-options/)
- [Redis vector sets — VADD, VSIM và metadata](https://redis.io/docs/latest/develop/data-types/vector-sets/)
- [Redis VADD — điều kiện và cú pháp VALUES/FP32](https://redis.io/docs/latest/commands/vadd/)
- [Redis Jedis vector search — Java client, encoding binary, query param](https://redis.io/docs/latest/develop/clients/jedis/vecsearch/)
- [Redis Open Source installation — phân phối và môi trường](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/)
- [Redis licensing — thành phần Redis 8 và điều kiện license](https://redis.io/legal/licenses/)
- [Redis COMMAND INFO — kiểm tra định nghĩa command](https://redis.io/docs/latest/commands/command-info/)
- [Redis MODULE LIST — thông tin module được nạp](https://redis.io/docs/latest/commands/module-list/)
- [Redis persistence — RDB/AOF và giới hạn durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Cluster specification — key/slot và các giới hạn phân tán](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

**Ghi nhớ:** “Redis có tìm kiếm/vector” phải được xác nhận bằng **phiên bản + distribution + quyền + smoke test** trên chính môi trường triển khai. `FT.SEARCH` trên chỉ mục Hash/JSON, vector field `VECTOR`, và `VADD`/`VSIM` của Vector Sets là những cơ chế liên quan nhưng khác nhau. Chỉ đưa vào production sau khi kiểm chứng **schema/model, quality/recall, RAM, latency, index freshness, tenant isolation, khả năng rollback và nguồn dữ liệu có thẩm quyền** — không lấy thành công của một demo làm cam kết vận hành.
