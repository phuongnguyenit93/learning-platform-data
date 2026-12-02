# Thiết kế chỉ mục trên Hash hoặc JSON trong Redis

Redis có thể làm nhiều hơn việc đọc và ghi dữ liệu theo key. Khi môi trường cung cấp **Redis Search / Redis Query Engine** và **RedisJSON** tương ứng, ứng dụng có thể tạo **chỉ mục thứ cấp** trên các field của Hash hoặc JSON, sau đó tìm kiếm văn bản, lọc nhãn, khoảng số, vị trí địa lý và embedding vector thông qua các lệnh **FT.CREATE**, **FT.SEARCH** và những lệnh liên quan.

Tuy nhiên, **FT.CREATE không thay thế việc thiết kế dữ liệu**. Chỉ mục không đúng prefix, sai kiểu field hoặc thiếu chiến lược cập nhật có thể khiến document đọc được bằng HGETALL/JSON.GET nhưng không xuất hiện trong tìm kiếm. Ngược lại, index quá nhiều field, đặc biệt là TEXT, SORTABLE hay VECTOR, có thể tiêu tốn RAM và làm tăng chi phí ghi dữ liệu.

Bài thuộc chương **Tìm kiếm và vector** của module Redis. Nội dung đi từ việc lựa chọn Hash hoặc JSON, thiết kế tên key và schema đến truy vấn, vector, đồng bộ dữ liệu, Redis Cluster, Java client, bảo mật và vận hành production.

## 1. Tư duy về chỉ mục Search

Redis Hash và RedisJSON là nơi lưu **document nguồn**. Redis Search duy trì cấu trúc phụ để truy vấn theo field.

~~~mermaid
flowchart LR
    A["Java service"] -->|"HSET hoặc JSON.SET"| B["Redis Hash / JSON"]
    B --> C["Search index: PREFIX + SCHEMA"]
    D["FT.SEARCH"] --> C
    C --> E["Document ID và field kết quả"]
    E --> A
~~~

Ví dụ khi tìm kiếm sản phẩm, API có thể nhận các điều kiện:

- Tên có cụm từ **tai nghe**.
- **category** là **audio**.
- **price** từ 500.000 đến 2.000.000.
- Chỉ lấy 10 sản phẩm đầu theo giá tăng dần.
- Nếu có embedding, tìm những sản phẩm gần ngữ nghĩa câu hỏi.

Không nên triển khai bằng **KEYS catalog:*** rồi đọc tất cả Hash và lọc trong Java ở mỗi request: việc này có thể gây độ trễ lớn và ảnh hưởng Redis đang phục vụ workload khác.

**Khái niệm cần nhớ:** document vẫn tồn tại tại key nguồn, còn index là cấu trúc phục vụ truy vấn. Một index có thể chọn nhiều document dựa trên **kiểu nguồn, prefix và schema**; nó không nhất thiết là nguồn sự thật duy nhất của nghiệp vụ.

### 1.1. Kiểm tra tính năng trên môi trường thực tế

Redis Search trước đây thường được triển khai bằng RediSearch; JSON qua RedisJSON. Các phiên bản/phân phối Redis mới hơn có thể tích hợp các tính năng này theo cách khác nhau.

Trên Redis local hoặc staging:

~~~bash
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO JSON.SET
redis-cli MODULE LIST
~~~

Một lệnh **unknown command** có thể do thiếu khả năng Search/JSON, bản phân phối không phù hợp hoặc cấu hình môi trường. Ngoài ra, Redis ACL có thể chặn lệnh ngay cả khi server có hỗ trợ.

**MODULE LIST không phải bằng chứng duy nhất** ở những bản Redis tích hợp chức năng trực tiếp. Cần đối chiếu **phiên bản, danh sách command, ACL và khả năng Cluster** trước khi chạy ví dụ.

## 2. Chọn Hash hay JSON

| Tiêu chí | **Hash** | **RedisJSON** |
| --- | --- | --- |
| Mô hình | Field–value tương đối phẳng | Object, array và dữ liệu lồng nhau |
| Lệnh ghi | HSET/HDEL | JSON.SET và các lệnh JSON liên quan |
| Lệnh đọc | HGET, HMGET, HGETALL | JSON.GET với JSONPath |
| NUMERIC ở nguồn | Thường là chuỗi số cần parse | JSON number có kiểu rõ ràng |
| Mảng giá trị | Tự mã hóa thành chuỗi hoặc tách dữ liệu | Array JSON và JSONPath |
| Schema Search | Tên field Hash | JSONPath và alias |
| Vector field | Thường là blob nhị phân FLOAT32/FLOAT64 | Có thể là mảng số tương thích JSON |
| Cập nhật | Tiện cho field độc lập | Tiện cho subpath và cấu trúc lồng nhau |
| Chi phí | Gọn cho entity phẳng | Linh hoạt nhưng có overhead cấu trúc |

**Hash** phù hợp với Product chỉ có id, name, category, price, stock và brand. **JSON** phù hợp khi Product còn có nhiều thuộc tính theo nhóm, mảng tags, thông tin nhà sản xuất hoặc cấu trúc khó flatten.

Không nhất thiết chọn JSON vì HTTP API trả JSON: đây là hai quyết định độc lập. Nếu giá trị Hash chỉ chứa một String JSON dài, Redis Search **không tự hiểu các thuộc tính lồng bên trong** như khi khai báo ON JSON với JSONPath.

## 3. Thiết kế namespace và document ID

Ví dụ dùng hai nhóm key độc lập:

~~~text
catalog:hash:1001
catalog:hash:1002

catalog:json:1001
catalog:json:1002
~~~

Mỗi key chứa một document. Các quyết định cần được ghi rõ:

1. Prefix phải ổn định để index đúng tập document.
2. ID không nên phụ thuộc tên hiển thị dễ đổi.
3. Không trộn các key Hash với JSON trên cùng prefix rồi kỳ vọng index ON HASH tự hiểu JSON.
4. Các key cache tạm hoặc bản nháp nên có namespace riêng nếu không muốn bị index.
5. Tenant ID phải được kiểm soát theo quyền truy cập, không chỉ ghép vào key.
6. Nếu đổi schema lớn, nên chuẩn bị tên index có version hoặc alias chuyển đổi.

**PREFIX chỉ chọn document**, không tự đảm bảo security boundary hay cùng Redis Cluster hash slot. Hash tag trong tên key có mục đích định tuyến khác với prefix của Search.

## 4. FT.CREATE ON HASH: chỉ mục cho dữ liệu phẳng

### 4.1. Ghi document nguồn

~~~bash
redis-cli HSET catalog:hash:1001 \
  name "Tai nghe Bluetooth" \
  category audio \
  brand ExampleCo \
  price 1299000 \
  stock 20

redis-cli HSET catalog:hash:1002 \
  name "Ban phim co" \
  category computer \
  brand ExampleCo \
  price 1899000 \
  stock 12

redis-cli HGETALL catalog:hash:1001
~~~

Một Hash field như **price** được lưu dưới dạng giá trị bytes/String; Search index có thể diễn giải là **NUMERIC** nếu schema và giá trị phù hợp.

### 4.2. Khai báo SCHEMA

~~~bash
redis-cli FT.CREATE idx:catalog:hash \
  ON HASH PREFIX 1 catalog:hash: \
  SCHEMA \
    name TEXT WEIGHT 2.0 \
    category TAG \
    brand TAG \
    price NUMERIC SORTABLE \
    stock NUMERIC SORTABLE
~~~

| Thành phần | Ý nghĩa |
| --- | --- |
| **FT.CREATE idx:catalog:hash** | Tên chỉ mục mới |
| **ON HASH** | Chọn document nguồn là Hash |
| **PREFIX 1 catalog:hash:** | Chọn key bắt đầu với prefix |
| **name TEXT** | Tìm kiếm nội dung tên |
| **WEIGHT 2.0** | Trọng số tương đối của field khi chấm điểm văn bản |
| **category TAG** | Lọc bằng giá trị nhãn |
| **price NUMERIC** | Lọc khoảng số |
| **SORTABLE** | Cho phép sắp xếp theo field và phát sinh overhead |

Index được xây cho các key Hash phù hợp prefix và field schema. Từ đó, nếu ứng dụng cập nhật dữ liệu bằng HSET, Search có thể cập nhật chỉ mục theo cơ chế của engine.

### 4.3. Vì sao không index toàn bộ field?

Giả sử Product có 40 field nhưng API chỉ lọc theo name, category và price. Index những field liên quan là hợp lý; thêm mọi field vào schema làm tăng RAM, write amplification và công việc migration.

Trường chỉ dùng hiển thị như **descriptionRaw** hoặc **internalNote** có thể giữ trong nguồn mà không tạo index. Đừng index dữ liệu nhạy cảm chỉ vì field đã được lưu trong Redis.

## 5. FT.CREATE ON JSON và JSONPath

### 5.1. Lưu JSON document

~~~bash
redis-cli JSON.SET catalog:json:1001 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","price":1299000,"stock":20,"tags":["wireless","portable"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli JSON.SET catalog:json:1002 '$' \
  '{"name":"Ban phim co","category":"computer","price":1899000,"stock":12,"tags":["mechanical","office"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli JSON.GET catalog:json:1001 '$'
~~~

Đường dẫn **$** biểu thị root JSON. Để đọc trường lồng nhau, dùng cú pháp phù hợp như **$.manufacturer.name**.

### 5.2. Index với alias

~~~bash
redis-cli FT.CREATE idx:catalog:json \
  ON JSON PREFIX 1 catalog:json: \
  SCHEMA \
    '$.name' AS name TEXT WEIGHT 2.0 \
    '$.category' AS category TAG \
    '$.price' AS price NUMERIC SORTABLE \
    '$.stock' AS stock NUMERIC SORTABLE \
    '$.tags[*]' AS tags TAG \
    '$.manufacturer.name' AS manufacturer TEXT
~~~

Trong schema:

- **$.name**: JSONPath chọn tên từ document.
- **AS name**: tạo alias field để query.
- **$.tags[*]**: chọn từng phần tử của mảng tags làm ứng viên index TAG nhiều giá trị khi phiên bản hỗ trợ.
- **$.manufacturer.name**: chọn giá trị ở object lồng nhau.
- **NUMERIC** và **SORTABLE** giữ ý nghĩa giống như trường Hash.

Khi truy vấn, dùng các alias như **@name**, **@category**, **@price** thay vì gõ nguyên đường dẫn JSONPath trong DSL của Search.

### 5.3. Index đúng kiểu dữ liệu

Một document:

~~~json
{"name":"Tai nghe","price":"unknown","category":"audio"}
~~~

có field price là chuỗi **unknown** trong khi schema yêu cầu NUMERIC. HGET/JSON.GET vẫn có thể đọc được tài liệu, nhưng Search không thể diễn giải unknown như số hợp lệ để index.

Hành vi index khi field sai kiểu hoặc không tồn tại phụ thuộc version và ngữ nghĩa index; có thể có field/document không được index như kỳ vọng hoặc lỗi indexing được ghi nhận. **Đọc nguồn thành công chưa chứng minh search index đã hoàn chỉnh.**

## 6. Chọn kiểu field: TEXT, TAG, NUMERIC, GEO, VECTOR

| Kiểu Search field | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **TEXT** | Full-text search theo token | Tên sản phẩm, tiêu đề, mô tả |
| **TAG** | Lọc nhãn hoặc danh mục | Category, status, tenantId |
| **NUMERIC** | Điều kiện khoảng số | Price, stock, rating |
| **GEO** | Điều kiện địa lý trên field vị trí | Cửa hàng trong vùng tìm kiếm |
| **VECTOR** | Tìm embedding gần truy vấn | Semantic search, RAG retrieval |

### 6.1. TEXT khác TAG

**TEXT** được xử lý qua tokenizer và các tính năng tìm kiếm văn bản tùy cấu hình. **TAG** thích hợp với giá trị danh mục mà ứng dụng cần match.

- **name = Tai nghe Bluetooth** → TEXT phù hợp với tìm kiếm bằng cụm từ.
- **category = audio** → TAG phù hợp với lọc đúng danh mục.
- **tenantId = tenant42** → TAG nếu có shared-index multi-tenancy.
- **price = 1299000** → NUMERIC, không phải TEXT.

Với tiếng Việt, không mặc định tokenizer/stemmer của Redis Search hiểu mọi quy tắc phân tách từ và dấu thanh. Cần thử bằng dữ liệu có dấu, không dấu, từ ghép và chính sách chuẩn hóa Unicode.

### 6.2. NUMERIC khác SORTABLE

~~~redis
price NUMERIC SORTABLE
~~~

NUMERIC giúp lọc theo range. SORTABLE giúp sắp xếp theo field. Một field chỉ lọc mà không sort có thể không cần SORTABLE.

### 6.3. GEO khác Geo key

**FT.CREATE ... location GEO** index dữ liệu vị trí trên document. Trong khi đó **GEOADD/GEOSEARCH** thao tác với một Geo key được Redis hiện thực bằng Sorted Set. Chúng không tự dùng chung cấu trúc dữ liệu.

Với Hash, giá trị location dành cho Search GEO thường có định dạng tương thích như **"longitude,latitude"**. Với JSON, cần tuân thủ kiểu dữ liệu mà phiên bản Search hỗ trợ. Không đưa tọa độ lat/lon đảo thứ tự.

## 7. TAG query, TEXT query và escape đầu vào

### 7.1. Lọc TAG

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio}' \
  DIALECT 2
~~~

Dấu **{ }** là cú pháp TAG filter của Redis Search. Tên field trong query là alias/field được định nghĩa trong SCHEMA.

Với JSON array tags:

~~~bash
redis-cli FT.SEARCH idx:catalog:json \
  '@tags:{wireless}' \
  DIALECT 2
~~~

### 7.2. Tìm TEXT theo field

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@name:"Tai nghe"' \
  DIALECT 2
~~~

Đây là truy vấn cụm từ trong trường name, không phải tra cứu bằng chính xác toàn chuỗi String ở Redis key.

### 7.3. Những lỗi escape và injection DSL

Một category có dấu cách, dấu ngoặc, dấu gạch hoặc ký tự điều khiển cần xử lý đúng cú pháp. Không nối nguyên chuỗi nhập của người dùng vào query:

~~~text
"@name:(" + userInput + ") @category:{" + category + "}"
~~~

Cách viết này dễ gây lỗi DSL hoặc làm thay đổi phạm vi lọc. Cần dùng query builder và escaping đúng phiên bản, giới hạn độ dài/cấu trúc input, allowlist field và dùng **PARAMS** ở những chỗ Search cho phép binding. PARAMS không thay thế mọi bước escape của mọi cú pháp TAG/TEXT.

## 8. FT.SEARCH với filter, SORTBY, LIMIT và RETURN

### 8.1. Filter theo category và price

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 2000000]' \
  DIALECT 2
~~~

- **@category:{audio}**: lọc TAG.
- **@price:[0 2000000]**: lọc NUMERIC trong đoạn bao gồm hai biên.
- Hai điều kiện trong ngữ cảnh này phối hợp như **AND**.
- **DIALECT 2** dùng thế hệ cú pháp phù hợp cho nhiều ví dụ JSON/vector.

### 8.2. Sắp xếp và lấy trang

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 2000000]' \
  SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

**LIMIT 0 10** là trang đầu tối đa 10 document. Nếu dữ liệu thay đổi đồng thời, phân trang bằng offset không phải snapshot ổn định: có thể lặp hoặc bỏ sót document giữa các trang.

### 8.3. Lấy một số field của JSON

~~~bash
redis-cli FT.SEARCH idx:catalog:json \
  '@tags:{wireless} @price:[0 2000000]' \
  RETURN 3 '$.name' '$.price' '$.tags' \
  DIALECT 2
~~~

RETURN kiểm soát dữ liệu trả về. Các phiên bản Redis Search/RESP có thể khác nhau về cách trả JSONPath, alias hoặc field nhiều giá trị; phải kiểm tra định dạng thực tế trước khi parse thành DTO.

### 8.4. Lấy ID mà không cần payload

~~~bash
redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 10 DIALECT 2
~~~

**\*** là match-all trong phạm vi index, không phải mọi key Redis. **NOCONTENT** giảm dữ liệu mạng nếu ứng dụng chỉ cần document ID.

**Không dùng LIMIT rất sâu** theo mặc định: offset pagination có thể tốn tài nguyên. Khi cần batch đọc lớn hoặc phân trang ổn định, hãy xác định một chiến lược riêng.

## 9. JSON nested fields, arrays và missing fields

Một tài liệu có cấu trúc:

~~~json
{
  "name": "Loa di dong",
  "category": "audio",
  "price": 890000,
  "attributes": {
    "color": "black",
    "batteryHours": 12
  },
  "tags": ["portable", "wireless"]
}
~~~

Schema gợi ý:

~~~redis
FT.CREATE idx:catalog:details ON JSON
  PREFIX 1 catalog:details:
  SCHEMA
    $.name AS name TEXT
    $.category AS category TAG
    $.price AS price NUMERIC SORTABLE
    $.attributes.color AS color TAG
    $.attributes.batteryHours AS batteryHours NUMERIC
    $.tags[*] AS tags TAG
~~~

### 9.1. JSONPath lấy nhiều giá trị

JSONPath **$.tags[*]** chọn nhiều phần tử từ array. Khi dùng như TAG field, engine có thể index từng tag theo khả năng phiên bản. Không giả định mọi JSONPath phức tạp hoặc kiểu dữ liệu lồng nhau đều hỗ trợ giống nhau trên mọi Redis version.

### 9.2. Document không có trường

Một JSON document không có stock vẫn có thể được tìm bằng các field khác phù hợp, nhưng nó không có giá trị stock để đáp ứng filter tương ứng. Khi field sai kiểu hoặc JSONPath không match, kết quả có thể khác kỳ vọng.

Nên định nghĩa schema ở tầng API hoặc producer và validate trước **JSON.SET**, không đẩy mọi dữ liệu bẩn vào Redis rồi dựa vào FT.SEARCH để tự sửa.

### 9.3. Không biến RedisJSON thành kho lưu mọi secrets

Index tạo thêm cách truy vấn dữ liệu. Nếu document chứa access token, địa chỉ cá nhân, thông tin thanh toán hoặc payload nhạy cảm, không đưa các field đó vào schema nếu không thực sự cần; kiểm tra quyền ACL/API và vòng đời retention.

## 10. Vector index: FLAT và HNSW

Redis Search có thể index **embedding vector** trong field VECTOR. Vector là mảng giá trị số mà mô hình ML dùng để biểu diễn nội dung, ảnh hoặc thực thể.

| Thuật toán | Mục tiêu | Đánh đổi |
| --- | --- | --- |
| **FLAT** | Tìm gần theo brute-force/exact trên tập vector được xét | Đơn giản, recall tốt, có thể chậm khi dữ liệu lớn |
| **HNSW** | Approximate nearest neighbors bằng cấu trúc đồ thị | Latency/scale tốt hơn ở nhiều workload, đổi lại RAM và recall có thể không tuyệt đối |

Các distance metric thường gặp:

- **L2**: khoảng cách Euclidean.
- **COSINE**: khoảng cách cosine.
- **IP**: phép đo dựa trên inner product.

Đừng tự coi một field **vector_distance** là cosine similarity phải **sắp giảm dần**. Với nhiều truy vấn KNN, **distance nhỏ hơn** nghĩa là gần hơn; phải kiểm tra metric/semantics thực tế.

### 10.1. Ví dụ vector trên RedisJSON

Index 3 chiều chỉ dành cho học tập:

~~~redis
FT.CREATE idx:catalog:vector ON JSON
  PREFIX 1 catalog:vector:
  SCHEMA
    $.name AS name TEXT
    $.category AS category TAG
    $.embedding AS embedding VECTOR HNSW 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
~~~

**6** là số đối số name–value của phần khai báo VECTOR: TYPE FLOAT32, DIM 3, DISTANCE_METRIC COSINE.

~~~bash
redis-cli JSON.SET catalog:vector:1001 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","embedding":[0.1,0.2,0.3]}'

redis-cli JSON.SET catalog:vector:1002 '$' \
  '{"name":"Ban phim co","category":"computer","embedding":[0.4,0.2,0.1]}'
~~~

Ví dụ giả định Redis Search/JSON hỗ trợ index embedding từ JSON array số theo schema. Trong production, DIM thường là hàng trăm hoặc hàng nghìn; **DIM phải khớp tuyệt đối với vector lưu và truy vấn**.

### 10.2. VECTOR trên Hash lưu blob nhị phân

~~~redis
FT.CREATE idx:catalog:vector-hash ON HASH
  PREFIX 1 catalog:vector-hash:
  SCHEMA
    name TEXT
    embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
~~~

Với Hash, embedding thường là **blob nhị phân đúng kiểu FLOAT32**. Vector 3 chiều dài **3 × 4 = 12 byte** payload số thực, chưa gồm overhead. Một String chứa ký tự **[0.1,0.2,0.3]** không phải 12 bytes FLOAT32 hợp lệ.

## 11. KNN và hybrid query

Ví dụ truy vấn vector gần nhất:

~~~text
FT.SEARCH idx:catalog:vector
  '*=>[KNN 3 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <FLOAT32_BINARY_BLOB>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

Đây là **mẫu cú pháp**, không phải command có thể gõ trực tiếp như nguyên văn: phần **<FLOAT32_BINARY_BLOB>** phải được thay bằng **binary data** đúng định dạng của vector, không phải placeholder dạng String.

Các thành phần:

1. **KNN 3**: tìm ba ứng viên theo vector query.
2. **@embedding**: field VECTOR trong schema.
3. **$query_vec**: tên tham số chứa binary vector.
4. **AS vector_distance**: đặt alias cho khoảng cách.
5. **SORTBY vector_distance ASC**: ưu tiên distance nhỏ.

### 11.1. Kết hợp TAG filter và vector

~~~text
FT.SEARCH idx:catalog:vector
  '(@category:{audio})=>[KNN 3 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <FLOAT32_BINARY_BLOB>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

Đây là **hybrid search**. Chọn candidate theo category rồi tìm vector gần trong phạm vi phù hợp khác với lấy ba vector gần toàn index và lọc category **sau**, vì cách lọc sau có thể không còn đủ ba sản phẩm audio.

### 11.2. Version embedding model

Hai embedding model cùng số chiều cũng không nhất thiết có cùng không gian ngữ nghĩa. Đừng trộn embedding từ nhiều model vào cùng một field/index rồi giả định distance còn có nghĩa.

Nên version field/index như **embedding_v1**, **embedding_v2**, lập kế hoạch re-embed toàn bộ tài liệu và chuyển dần query path sau khi so sánh chất lượng.

### 11.3. HNSW là approximate search

Không tuyên bố mọi kết quả HNSW luôn là **top-k chính xác tuyệt đối**. Cần đo recall@k so với baseline FLAT, latency, memory và thời gian cập nhật index, chọn cấu hình phù hợp workload.

## 12. Mã hóa FLOAT32 trong Java

Một ví dụ Java tạo blob nhị phân FLOAT32 little-endian:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorCodec {
    private VectorCodec() {}

    public static byte[] encodeFloat32(float[] values) {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("Empty vector");
        }

        ByteBuffer buf = ByteBuffer
            .allocate(values.length * Float.BYTES)
            .order(ByteOrder.LITTLE_ENDIAN);

        for (float v : values) {
            if (!Float.isFinite(v)) {
                throw new IllegalArgumentException("Non-finite vector value");
            }
            buf.putFloat(v);
        }

        return buf.array();
    }
}
~~~

Cần kiểm tra:

- Số phần tử bằng **DIM**.
- Kiểu số bằng **TYPE** index; FLOAT32 và FLOAT64 khác nhau.
- Byte order tương thích với engine/client.
- Các số hữu hạn, không có NaN/Infinity nếu ứng dụng không hỗ trợ.
- Cùng embedding model và preprocessing ở cả lúc index và lúc query.

Ví dụ này là **hàm encode**, chưa thực hiện Redis command. Tách codec ra để kiểm thử byte length, round-trip và endianness.

## 13. Cập nhật document và indexing lifecycle

Khi Search index đã tồn tại, cập nhật nguồn như **HSET**, **HDEL**, **JSON.SET** và xóa key có thể làm thay đổi kết quả tìm kiếm theo cơ chế index.

Ví dụ:

~~~bash
redis-cli HSET catalog:hash:1001 price 999000

redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 1000000]' \
  DIALECT 2
~~~

Tài liệu được kỳ vọng xuất hiện theo giá mới sau khi thay đổi đã được index. Nhưng không nên khẳng định có **read-after-write visibility tuyệt đối** trên mọi triển khai/backfill/topology. Trạng thái đồng bộ phụ thuộc phiên bản và cấu hình.

### 13.1. Backfill dữ liệu đã có

Khi FT.CREATE được thực hiện sau khi đã lưu hàng triệu document, engine cần quét và lập chỉ mục từ dữ liệu nguồn. Công việc initial indexing có thể chưa hoàn thành ngay khi FT.CREATE trả thành công.

Nên:

1. Kiểm tra số lượng key/source mong đợi.
2. Gọi **FT.INFO** để theo dõi trạng thái và chỉ số tùy phiên bản.
3. Dùng FT.SEARCH trên bộ test documents đã biết.
4. So sánh số lượng indexed docs với dữ liệu nguồn hợp lệ.
5. Chỉ chuyển traffic khi đạt tiêu chí sẵn sàng.

### 13.2. Indexing failure

Nếu field price NUMERIC chứa chuỗi **free**, Search không thể diễn giải như số. Nếu JSONPath không chọn được giá trị, field tương ứng không thể đóng góp đúng vào index.

~~~bash
redis-cli FT.INFO idx:catalog:hash
redis-cli HGETALL catalog:hash:1001
redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 10 DIALECT 2
~~~

Một số bản FT.INFO có metric indexing errors, document counts và tiến độ scan; tên field không bảo đảm giống nhau trên mọi bản. Không dựa vào việc HSET trả OK để tuyên bố document đã được index đủ field.

### 13.3. TTL và eviction

TTL áp dụng cho **document key nguồn**, không phải từng field index. Khi key mất vì hết TTL, DEL hoặc eviction, document không còn là dữ liệu sống phục vụ Search.

Nếu dùng Search làm cache có thể tái tạo, cần kế hoạch rebuild. Nếu Redis chứa dữ liệu quan trọng, chọn maxmemory-policy và persistence phù hợp; **noeviction** tránh eviction có chủ đích nhưng có thể khiến lệnh ghi trả lỗi OOM khi đầy RAM.

## 14. Tối ưu bộ nhớ và độ trễ

Các yếu tố ảnh hưởng chi phí:

- Số lượng document và số field được index.
- Số token trong TEXT, tần suất từ vựng, tính năng stemming/positions.
- TAG cardinality và phân bố nhãn.
- NUMERIC/GEO structures.
- SORTABLE thêm overhead.
- VECTOR dimensions, số vector, FLAT/HNSW và tham số đồ thị.
- Tần suất HSET/JSON.SET và chi phí reindex.
- Số document match và lượng payload RETURN.

Một embedding **1536 chiều FLOAT32** có **1536 × 4 = 6144 byte** chỉ cho dữ liệu vector trước overhead. HNSW còn sử dụng RAM cho graph/index metadata. Không chọn kích thước instance bằng cách cộng mỗi document JSON thô rồi bỏ qua index.

### 14.1. Thiết kế benchmark

| Metric | Cần kiểm tra |
| --- | --- |
| RAM trước/sau FT.CREATE | Chi phí index |
| Thời gian backfill | Cửa sổ index chưa sẵn sàng |
| Query latency p50/p95/p99 | SLA tìm kiếm |
| Throughput ghi | Write amplification |
| Search payload bytes | Chi phí network/client |
| Indexing errors | Dữ liệu không đúng schema |
| Recall@k | Chất lượng ANN so với baseline |
| Document count | Coverage của index |
| Redis CPU/SLOWLOG | Điểm nghẽn server |

Đừng đo chỉ một query nhỏ trên 100 document rồi suy ra hiệu năng với vài triệu document và nhiều request đồng thời.

## 15. Thay đổi schema và quản lý index

### 15.1. Bổ sung field bằng FT.ALTER

Redis Search có thể hỗ trợ:

~~~redis
FT.ALTER idx:catalog:hash SCHEMA ADD rating NUMERIC SORTABLE
~~~

Điều này phù hợp với một số kiểu bổ sung field; **không mặc định FT.ALTER đổi được mọi field type hiện có** hoặc thực hiện mọi migration phức tạp mà không gián đoạn. Cần kiểm tra hỗ trợ và cách xử lý dữ liệu đã có.

### 15.2. Versioned index và alias

Quy ước:

~~~text
idx:catalog:v1
idx:catalog:v2
alias:catalog:active
~~~

Quy trình:

1. Tạo index v2 với schema mới.
2. Backfill/reindex và đo FT.INFO, query sample, RAM, latency.
3. So sánh kết quả v1/v2.
4. Chuyển alias hoặc cấu hình ứng dụng sang v2.
5. Giữ v1 để rollback nếu cần.
6. Sau khi an toàn mới xóa index cũ.

Lệnh alias thường gồm **FT.ALIASADD**, **FT.ALIASUPDATE** và **FT.ALIASDEL** khi môi trường hỗ trợ.

### 15.3. Cẩn trọng với FT.DROPINDEX DD

~~~redis
FT.DROPINDEX idx:catalog:hash
~~~

có ý nghĩa xóa index theo cú pháp server. Nhưng:

~~~redis
FT.DROPINDEX idx:catalog:hash DD
~~~

có thể **xóa cả document nguồn được index**. Không dùng **DD** khi mục đích chỉ là rebuild Search schema mà chưa có xác nhận xóa key, backup và quy trình restore.

## 16. Redis Cluster và multi-tenancy

**PREFIX không phải hash slot**. Hai key cùng tiền tố:

~~~text
catalog:hash:1001
catalog:hash:1002
~~~

không chắc thuộc cùng slot Redis Cluster.

Hash tag:

~~~text
catalog:{tenant42}:1001
catalog:{tenant42}:1002
~~~

được thiết kế để định tuyến cùng slot dựa trên phần trong ngoặc nhọn, nhưng có thể tạo hot shard nếu tenant quá lớn.

Khả năng Redis Search tìm kiếm phân tán trên nhiều shard **phụ thuộc bản phân phối, phiên bản và topology**. Không mặc định mọi Redis Cluster đều hỗ trợ một FT.SEARCH global scatter/gather nếu chưa kiểm chứng triển khai cụ thể.

### 16.1. Index riêng hay shared index?

| Mô hình | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| Một index mỗi tenant | Dễ phân cách query và vòng đời | Nhiều index gây overhead quản trị |
| Shared index, tenantId TAG | Tận dụng cùng schema | Mọi query phải ép tenant filter và kiểm soát quyền |
| Phân vùng theo domain/shard | Hỗ trợ scale dữ liệu lớn | Cần tổng hợp nhiều kết quả và xử lý consistency |

Với shared index, query có thể chứa:

~~~text
@tenantId:{tenant42} @category:{audio}
~~~

**tenant42 phải lấy từ danh tính đã xác thực**, không được chấp nhận tùy ý từ input của người dùng. TAG filter và PREFIX không thay thế ACL/API authorization; luôn kiểm tra rò dữ liệu xuyên tenant.

## 17. Java với StringRedisTemplate: ghi Hash và gọi Search

### 17.1. Ghi source document

~~~java
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductWriter {
    private final StringRedisTemplate redis;

    public ProductWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void save(String id, String name, String category,
                     long price, int stock) {
        if (price < 0 || stock < 0) {
            throw new IllegalArgumentException("Invalid product values");
        }
        String key = "catalog:hash:" + id;
        redis.opsForHash().putAll(key, Map.of(
            "name", name,
            "category", category,
            "price", Long.toString(price),
            "stock", Integer.toString(stock)
        ));
    }
}
~~~

Index có PREFIX/SCHEMA đúng sẽ dùng các field nguồn đó. Không cần viết một document duplicate riêng cho index mỗi lần HSET.

### 17.2. FT.SEARCH bằng RedisConnection.execute

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductSearch {
    private final StringRedisTemplate redis;

    public ProductSearch(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object findAudioProducts() {
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                b("idx:catalog:hash"),
                b("@category:{audio} @price:[0 2000000]"),
                b("SORTBY"), b("price"), b("ASC"),
                b("LIMIT"), b("0"), b("10"),
                b("DIALECT"), b("2")
            )
        );
    }
}
~~~

Đây là ví dụ low-level để thấy rõ command. **Object** có thể chứa cấu trúc RESP lồng nhau hoặc dữ liệu bytes phụ thuộc client/protocol; trong production cần parse response và trả DTO ổn định, thay vì trả Object trực tiếp qua HTTP.

Cũng cần kiểm soát ACL, timeout, key/index name, escaped query và limit. Nếu thư viện Java đang dùng có API Search typed, có thể ưu tiên dùng API đó.

### 17.3. Gửi KNN query với blob FLOAT32

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class VectorSearch {
    private final StringRedisTemplate redis;

    public VectorSearch(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object findNearest(float[] embedding) {
        if (embedding == null || embedding.length != 3) {
            throw new IllegalArgumentException("Expected DIM 3");
        }
        byte[] blob = VectorCodec.encodeFloat32(embedding);

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                b("idx:catalog:vector"),
                b("*=>[KNN 3 @embedding $vec AS distance]"),
                b("PARAMS"), b("2"), b("vec"), blob,
                b("SORTBY"), b("distance"), b("ASC"),
                b("DIALECT"), b("2")
            )
        );
    }
}
~~~

Ví dụ khớp index DIM 3 ở phần 10; hệ thống thực phải thay DIM theo embedding model, xử lý response và kiểm tra quyền. **Không convert blob thành UTF-8 String**, vì dữ liệu nhị phân phải đi nguyên vẹn tới Redis.

## 18. Runbook chẩn đoán

~~~bash
redis-cli TYPE catalog:hash:1001
redis-cli HGETALL catalog:hash:1001
redis-cli JSON.GET catalog:json:1001 '$'

redis-cli FT.INFO idx:catalog:hash
redis-cli FT.INFO idx:catalog:json

redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 20 DIALECT 2

redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio}' DIALECT 2

redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Unknown command FT.CREATE | Search chưa có hoặc ACL | Kiểm tra command và deployment |
| Unknown command JSON.SET | RedisJSON chưa hỗ trợ | Kiểm tra Redis distribution/version |
| HGETALL có dữ liệu nhưng search không thấy | Prefix, kiểu source, indexing lag | FT.INFO, kiểm tra schema và key |
| JSON nested field không match | JSONPath/AS sai | JSON.GET và FT.CREATE schema |
| Query TAG có dấu cách không match | Escape/separator | Query builder và test DSL |
| TEXT tiếng Việt match kém | Analyzer/normalization | Chuẩn hóa và kiểm thử tokenizer |
| SORTBY báo lỗi | Field alias/SORTABLE | Kiểm tra schema |
| Vector query báo invalid blob | DIM, TYPE, byte order | Test codec, 4 bytes mỗi FLOAT32 |
| KNN chất lượng kém | Model mismatch, metric, ANN recall | Benchmark FLAT vs HNSW |
| RAM tăng quá nhanh | Index quá nhiều field/vectors | Cắt schema, capacity planning |
| Document cũ chưa có trong index | Backfill chưa xong | Theo dõi index progress |
| Kết quả lẫn tenant | Không ép tenant filter | Kiểm tra authorization |
| Cập nhật mới bị mất sau failover | Replication/persistence lag | Đối soát nguồn sự thật |

SLOWLOG không phản ánh toàn bộ network/client queueing. Cần đo latency end-to-end ở Java kết hợp Redis CPU, RAM, index size và query throughput.

## 19. Case study: tìm sản phẩm trên Redis Search

Một ứng dụng thương mại điện tử có:

- 2 triệu sản phẩm.
- Mỗi sản phẩm khoảng 20 thuộc tính.
- 80% query lọc theo category, price, stock và tên.
- 20% query gợi ý tương tự bằng embedding.
- Database sản phẩm làm **source of truth**, Redis là search-serving layer.

Kiến trúc:

~~~mermaid
flowchart TD
    A["Database sản phẩm"] --> B["Outbox / đồng bộ thay đổi"]
    B --> C["Redis Hash hoặc JSON"]
    C --> D["Search index TEXT/TAG/NUMERIC"]
    C --> E["Vector index"]
    F["API Search"] --> G{"Loại truy vấn?"}
    G -->|Metadata và text| D
    G -->|Semantic/hybrid| E
    D --> H["DTO kết quả"]
    E --> H
~~~

Phương án triển khai:

1. Category/tenantId TAG; price/stock NUMERIC; name TEXT.
2. Chỉ đánh dấu SORTABLE cho field cần sort.
3. Embedding là field riêng có version model và vector index riêng khi cần.
4. Benchmark index size và query latency trên dữ liệu gần production.
5. Dùng alias/version index khi thay schema.
6. Đồng bộ Redis qua outbox/event và có quy trình rebuild.
7. Không cho người dùng tùy ý truy cập document của tenant khác.
8. Khi checkout, kiểm tra giá/tồn kho từ **database nguồn**, không coi kết quả Search có độ mới giao dịch tuyệt đối.

## 20. Bài thực hành trên Redis local hoặc staging

Các bước chỉ dành cho instance có Search/RedisJSON tương ứng và prefix **lab:**. Không thử DROPINDEX DD trên dữ liệu production.

### Bài 1 — Hash index và query theo khoảng giá

~~~bash
redis-cli HSET lab:hash:product:1 \
  name "Tai nghe khong day" category audio price 1500000 stock 7
redis-cli HSET lab:hash:product:2 \
  name "Loa Bluetooth" category audio price 990000 stock 3

redis-cli FT.CREATE idx:lab:hash \
  ON HASH PREFIX 1 lab:hash:product: \
  SCHEMA name TEXT category TAG price NUMERIC SORTABLE stock NUMERIC

redis-cli FT.SEARCH idx:lab:hash \
  '@category:{audio} @price:[0 1200000]' \
  SORTBY price ASC DIALECT 2
~~~

Dự đoán sản phẩm nào được trả về, rồi giải thích vì sao server không phải HGETALL toàn bộ key để lọc trên Java.

### Bài 2 — JSONPath và array TAG

~~~bash
redis-cli JSON.SET lab:json:product:1 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","price":1200000,"tags":["wireless","portable"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli FT.CREATE idx:lab:json \
  ON JSON PREFIX 1 lab:json:product: \
  SCHEMA \
    '$.name' AS name TEXT \
    '$.category' AS category TAG \
    '$.price' AS price NUMERIC SORTABLE \
    '$.tags[*]' AS tags TAG

redis-cli FT.SEARCH idx:lab:json \
  '@tags:{portable}' DIALECT 2
~~~

So sánh **$.tags[*]** là JSONPath trong schema và **@tags:{portable}** là cú pháp tìm TAG.

### Bài 3 — TEXT khác TAG

Thử một query tên có cụm từ **Tai nghe**, và một query category đúng **audio**. Giải thích vì sao tên nên là TEXT còn category nên là TAG. Test thêm tên tiếng Việt có dấu và không dấu để kiểm tra hành vi analyzer thực tế.

### Bài 4 — SORTABLE và pagination

Lấy 10 sản phẩm theo price ASC. Thử thay đổi giá một sản phẩm giữa hai lần lấy trang. Vì sao offset pagination không đảm bảo snapshot nhất quán?

### Bài 5 — Backfill

Trên một namespace mới, ghi hàng trăm Hash trước khi tạo index. Theo dõi FT.INFO và so sánh kết quả FT.SEARCH. Thiết kế tiêu chí xác nhận index sẵn sàng trước khi mở traffic.

### Bài 6 — Vector DIM 3

Tạo index Vector HNSW DIM 3, ghi hai document JSON có mảng embedding 3 số, dùng VectorCodec gửi blob FLOAT32 12 bytes. Thử blob 8 bytes rồi giải thích lỗi mismatch DIM.

### Bài 7 — Thay schema an toàn

Giả sử cần thay category TEXT thành TAG. Nêu quy trình tạo idx:v2, kiểm tra kết quả, chuyển alias và rollback. Giải thích tại sao **FT.DROPINDEX ... DD** có rủi ro xóa dữ liệu nguồn.

### Bài 8 — Search nhiều tenant

Thiết kế Search cho 300 tenant, mỗi tenant 10.000 sản phẩm. So sánh index riêng/tenant với shared index có tenantId TAG, cách ép bộ lọc quyền, capacity và yêu cầu không rò dữ liệu.

### Câu hỏi tự đánh giá

1. FT.CREATE ON HASH khác ON JSON ở cách khai báo field như thế nào?
2. PREFIX có buộc mọi key vào cùng Redis Cluster slot không?
3. Khi nào nên chọn Hash thay vì RedisJSON?
4. Vì sao category nên là TAG còn name thường là TEXT?
5. NUMERIC và SORTABLE phục vụ hai nhu cầu khác nhau gì?
6. JSONPath $.tags[*] giúp index dữ liệu nào?
7. Vì sao HGETALL/JSON.GET thành công chưa bảo đảm document có trong index?
8. Một price NUMERIC chứa chuỗi unknown có thể gây vấn đề gì?
9. FT.SEARCH @category:{audio} khác truy vấn TEXT thế nào?
10. FT.CREATE trên dữ liệu cũ cần quan tâm initial indexing ra sao?
11. Có nên index mọi field vì “sau này có thể cần” không?
12. Khi đổi schema lớn, versioned index và alias đem lại lợi ích gì?
13. FT.DROPINDEX với DD nguy hiểm thế nào?
14. FLAT và HNSW khác nhau ở bài toán recall/latency/RAM ra sao?
15. DIM và TYPE ảnh hưởng gì tới vector query?
16. FLOAT32 embedding 3 chiều cần bao nhiêu byte?
17. Hybrid TAG + KNN khác lọc sau top-k vector thế nào?
18. Tại sao hai embedding model cùng DIM vẫn có thể không tương thích?
19. Java raw FT.SEARCH cần lưu ý gì khi parse RESP?
20. PREFIX/TAG có thể thay thế kiểm tra quyền tenant không?
21. Document hết TTL hoặc bị eviction ảnh hưởng Search ra sao?
22. Khi có sai lệch giá giữa Redis Search và database, checkout nên dùng dữ liệu nào?

**Điểm cần nhớ:** chỉ mục trên **Hash** chọn field phẳng, chỉ mục trên **JSON** chọn JSONPath và alias; cả hai phục vụ truy vấn theo **TEXT/TAG/NUMERIC/GEO/VECTOR** trong phạm vi PREFIX. Để thiết kế hiệu quả, hãy chọn đúng field cần index, hiểu chi phí SORTABLE và vector, kiểm chứng quá trình backfill, đặt chính sách TTL/eviction và version schema, đồng thời bảo vệ tenant và nguồn dữ liệu nghiệp vụ. Chỉ khi có các quy tắc đó, FT.SEARCH mới trở thành một thành phần tìm kiếm ổn định, giải thích được và có thể vận hành lâu dài.
