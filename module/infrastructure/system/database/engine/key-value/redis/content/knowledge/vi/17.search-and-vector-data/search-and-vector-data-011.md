# Truy vấn lân cận gần nhất và kết hợp bộ lọc thuộc tính trong Redis

## 1. Bài toán và mục tiêu

Một nền tảng học về Java, Redis và hệ thống muốn gợi ý bài học theo **ngữ nghĩa**, thay vì chỉ tìm từ khóa. Khi người học nhập “làm sao giảm tải database bằng bộ nhớ đệm”, bài **“Chiến lược cache với Redis”** vẫn có thể liên quan dù không trùng nguyên văn câu truy vấn.

Tuy nhiên, ứng dụng còn cần tuân thủ những điều kiện rõ ràng: chỉ hiện bài đã **xuất bản**, đúng **ngôn ngữ tiếng Việt**, thuộc **chủ đề Redis**, trong **mức giá cho phép**, và người xem phải có **quyền truy cập**.

Đó là bài toán kết hợp hai loại tìm kiếm:

- **K-nearest neighbors (KNN):** tìm K tài liệu có embedding gần query nhất theo một độ đo.
- **Bộ lọc thuộc tính (metadata filter):** chọn tài liệu thỏa điều kiện chính xác như `language=vi`, `status=published` hoặc `priceVnd≤500000`.

Trong Redis, khi bản phân phối có **Search/Query Engine hỗ trợ vector** cùng nguồn dữ liệu JSON/Hash tương thích, hai phần có thể được kết hợp trong một truy vấn **hybrid vector search**.

Bài thuộc chương **Tìm kiếm và vector** của dịch vụ `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nó liên hệ RedisJSON, Redis Search, key design, Java client, quản lý TTL, clustering, latency và quan sát hiệu năng.

Kết thúc bài, bạn có thể:

1. Hiểu embedding, dimension, distance metric, KNN và sự khác biệt giữa exact/approximate KNN.
2. Phân biệt `FLAT` và `HNSW` cùng đánh đổi recall, RAM, thời gian truy vấn.
3. Tạo index vector RedisJSON qua `FT.CREATE ... ON JSON ... VECTOR` ở môi trường phù hợp.
4. Viết `FT.SEARCH` kết hợp KNN, TAG, NUMERIC, TEXT; hiểu `PARAMS`, `DIALECT`, `SORTBY`.
5. Mã hóa query vector `FLOAT32` đúng chiều và byte order từ Java.
6. Giải thích vì sao lọc sau TopK ở ứng dụng không tương đương KNN trên tập được lọc.
7. Đánh giá tính chính xác nghiệp vụ, tenant/ACL, TTL, version model, latency và recall.

## 2. Xác minh khả năng vector trên Redis thực tế

**Không phải mọi Redis server đều hỗ trợ vector search.** Redis core có `GET`/`SET` không đồng nghĩa có `FT.CREATE` hoặc `FT.SEARCH`. Một Redis hỗ trợ `JSON.GET` cũng chưa chắc hỗ trợ Search/Query Engine và loại index `VECTOR`.

Trước khi dùng ví dụ lab, xác minh **đúng endpoint, quyền và bản phân phối** mà ứng dụng sẽ sử dụng:

~~~redis
PING
INFO server
COMMAND INFO JSON.SET
COMMAND INFO JSON.GET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.INFO
~~~

Nếu có quyền, `MODULE LIST` có thể giúp quan sát cách triển khai cũ theo module. Nhưng trong các bản phân phối mới, tính năng tích hợp có thể không được biểu diễn theo cùng cách, nên **không dựa riêng vào MODULE LIST hoặc số Redis version**.

| Kết quả quan sát | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| `unknown command FT.CREATE` | Endpoint không có Search hoặc proxy chặn | Xác minh gói, port, provider, dịch vụ đích |
| `NOPERM` khi dùng Search | ACL không cho phép lệnh hoặc key/index | Rà soát least privilege; không tự nâng admin |
| `JSON.GET` chạy nhưng `FT.SEARCH` không có | Có JSON, thiếu Search | Không giả định JSON tự có vector index |
| `FT.SEARCH` chạy nhưng `ON JSON` không dùng được | Version/engine chỉ hỗ trợ một số nguồn | Kiểm tra khả năng index JSON hoặc chọn Hash |
| `FT.CREATE` không nhận `VECTOR` | Chức năng vector chưa được hỗ trợ hoặc cú pháp không khớp version | Đối chiếu engine/version và dialect |
| `Unknown Index name` | Index chưa tồn tại, sai tên hoặc sai endpoint | Kiểm tra `FT.INFO`, schema và rollout |

Các lệnh ghi, tạo index hoặc dọn dẹp chỉ dùng trong **Redis lab/namespace được cho phép**. Không chạy `FLUSHDB` hay `FLUSHALL` trên môi trường chung để thử vector.

## 3. Vector embedding và hợp đồng dữ liệu

**Embedding** là dãy số thực mô tả nội dung trong một không gian vector do mô hình sinh ra. Câu hỏi và tài liệu có ý nghĩa gần nhau *có thể* nằm gần nhau trong không gian này.

Ví dụ vector **4 chiều nhân tạo**, chỉ để minh họa số học:

~~~text
Bài A: "Thiết kế cache Redis"    -> [1.00, 0.00, 0.00, 0.00]
Bài B: "Redis Cluster"           -> [0.90, 0.10, 0.00, 0.00]
Bài C: "Java Stream"             -> [0.00, 1.00, 0.00, 0.00]
Query: "Học Redis"               -> [0.95, 0.05, 0.00, 0.00]
~~~

Đây **không phải** kết quả của mô hình embedding thật. Trong production, embedding thường có hàng trăm hoặc hàng nghìn chiều và được sinh bởi một mô hình đã được chọn, kiểm thử chất lượng ngữ nghĩa.

Ba hợp đồng bắt buộc:

- **Cùng không gian model/version:** query và tài liệu phải được embedding bằng cùng hệ quy chiếu. Hai model có cùng số chiều chưa chắc tương thích.
- **Cùng dimension:** index khai báo `DIM 384` thì vector tài liệu và query phải đúng 384 thành phần.
- **Cùng kiểu dữ liệu/metric:** `FLOAT32` khác `FLOAT64`; `COSINE` khác `L2` và `IP`. Thay một yếu tố cần được quản lý như thay đổi schema.

Ngoài ra cần validate các thành phần hữu hạn, không chứa `NaN` hay ±Infinity; với cosine nên loại vector không có độ dài (zero vector). Thống nhất cách làm sạch input, normalize, chunking tài liệu và cơ chế tái tạo embedding.

### 3.1. Mô hình tài liệu

Một document RedisJSON có thể như sau:

~~~json
{
  "id": "lesson-101",
  "title": "Thiết kế cache Redis",
  "category": "redis",
  "language": "vi",
  "status": "published",
  "priceVnd": 150000,
  "embedding": [1.0, 0.0, 0.0, 0.0]
}
~~~

| Field | Ý nghĩa | Kiểu index gợi ý |
|---|---|---|
| `title` | Tìm theo từ trong tiêu đề | `TEXT` |
| `category` | Phân loại tài liệu | `TAG` |
| `language` | Ngôn ngữ | `TAG` |
| `status` | Published / draft | `TAG` |
| `priceVnd` | Giá theo VND nguyên | `NUMERIC` |
| `embedding` | Ngữ nghĩa tài liệu | `VECTOR` |
| `id` | Định danh ổn định | Lookup theo key; không bắt buộc index |

Việc `JSON.SET` lưu được mảng số không tự tạo index vector. Search/Query Engine phải được cấu hình theo `SCHEMA` và đường dẫn JSONPath.

## 4. Khoảng cách và ý nghĩa của kết quả

KNN tìm K vector gần query nhất theo metric đã chọn. Khi dùng một trường trả về tên `distance`, **giá trị nhỏ hơn thường tương ứng gần hơn**, không phải “điểm thưởng càng lớn càng tốt”.

### 4.1. L2 (khoảng cách Euclid)

\[
d_{\mathrm{L2}}(x,q)=\sqrt{\sum_{i=1}^{D}(x_i-q_i)^2}.
\]

L2 phản ánh cả độ lớn và hướng của vector. Chọn metric phải dựa vào cách embedding model được huấn luyện và kỳ vọng truy hồi, không tự mặc định L2 cho mọi mô hình.

### 4.2. Cosine

Với hai vector khác 0:

\[
\cos(x,q)=\frac{x\cdot q}{\|x\|_2\|q\|_2},\qquad
d_{\cos}(x,q)=1-\cos(x,q).
\]

Cosine similarity càng **lớn** thường nghĩa là hướng càng gần, trong khi cosine distance càng **nhỏ** thường nghĩa là gần. Vì vậy, nếu kết quả từ Redis được đặt alias `distance` thì sắp xếp `ASC` theo cách diễn giải metric tương ứng.

### 4.3. Inner product (IP)

\[
s_{\mathrm{IP}}(x,q)=x\cdot q.
\]

IP có thể phụ thuộc độ lớn vector. Redis có thể biểu diễn giá trị trả về dưới dạng khoảng cách phục vụ xếp hạng, không đồng nhất với tích vô hướng toán học thô. Đọc tài liệu metric của engine để diễn giải đúng.

| Metric | Trường hợp cân nhắc | Cẩn trọng |
|---|---|---|
| `COSINE` | Gần nghĩa theo hướng của embedding | Zero vector, model version, chuẩn hóa |
| `L2` | Khoảng cách hình học | Phụ thuộc độ lớn vector |
| `IP` | Tích vô hướng theo mô hình được huấn luyện | Quy ước score/distance và độ lớn |
| `TEXT` relevance | Tìm theo token/ngôn ngữ | Không cùng thang đo với vector distance |

Không cộng trực tiếp text score và vector distance hoặc áp một ngưỡng cosine cho hai model khác nhau nếu chưa chuẩn hóa và benchmark.

## 5. FLAT và HNSW: exact KNN so với ANN

| Thuộc tính | `FLAT` | `HNSW` |
|---|---|---|
| Cách làm | So sánh với vector trong tập được xét | Đồ thị láng giềng phân cấp |
| Mục tiêu | **Exact** nearest neighbors theo vector/metric | **Approximate** nearest neighbors (ANN) |
| Tập lớn | Chi phí tính có thể tăng theo số vector | Có thể giảm latency đáng kể |
| RAM | Thường ít overhead đồ thị hơn | Thêm RAM cho graph/metadata |
| Xây dựng index | Thường đơn giản hơn | Phải xây graph, tốn tài nguyên |
| Độ chính xác thuật toán | Baseline để đo TopK exact | Có thể bỏ sót TopK exact |
| Tham số | Ít ANN tuning hơn | `M`, `EF_CONSTRUCTION`, `EF_RUNTIME` khi được hỗ trợ |

**Một query HNSW trả đủ K kết quả không chứng minh chúng là K láng giềng gần nhất theo phép tìm exact.** Nó có thể trả một tập ứng viên rất tốt nhưng bỏ sót tài liệu thực sự gần hơn.

Các tham số HNSW:

- `M` liên quan số cạnh/kết nối đồ thị, ảnh hưởng RAM và chất lượng.
- `EF_CONSTRUCTION` ảnh hưởng công xây index và chất lượng graph.
- `EF_RUNTIME` ảnh hưởng mức tìm kiếm khi query: tăng có thể cải thiện recall nhưng làm latency/CPU tăng.

Cú pháp và giới hạn của từng tham số phụ thuộc bản phân phối, engine, version. Cần đo thay vì sao chép một cấu hình benchmark cố định.

### 5.1. Recall@K

Dùng FLAT/exact như một baseline trên **cùng dữ liệu, filter và snapshot**:

\[
\mathrm{Recall@K}
=\frac{|\,\mathrm{TopK}_{ANN}\cap\mathrm{TopK}_{exact}\,|}{K}.
\]

Nếu tập hợp sau lọc chỉ có dưới K tài liệu, cần điều chỉnh mẫu số theo số kết quả exact có thể trả. Recall@K đo khả năng ANN tìm TopK **theo embedding**, không phải chất lượng ngữ nghĩa cuối cùng đối với người học.

## 6. Dữ liệu lab: năm bài học với điều kiện lọc

Tất cả embedding ở đây là vector 4 chiều **nhân tạo**:

| ID | Category | Language | Status | Giá VND | Embedding |
|---|---|---|---|---:|---|
| `lesson-101` | redis | vi | published | 150.000 | [1,0,0,0] |
| `lesson-102` | redis | vi | published | 320.000 | [0.9,0.1,0,0] |
| `lesson-103` | java | vi | published | 200.000 | [0,1,0,0] |
| `lesson-104` | redis | en | published | 180.000 | [0.95,0.05,0,0] |
| `lesson-105` | redis | vi | draft | 0 | [0.98,0.02,0,0] |

Chỉ thực hiện các lệnh sau trên Redis lab có RedisJSON và quyền ghi:

~~~redis
JSON.SET app:lab:lessons:vec:101 $ '{"id":"lesson-101","title":"Thiết kế cache Redis","category":"redis","language":"vi","status":"published","priceVnd":150000,"embedding":[1,0,0,0]}'
JSON.SET app:lab:lessons:vec:102 $ '{"id":"lesson-102","title":"Redis Cluster","category":"redis","language":"vi","status":"published","priceVnd":320000,"embedding":[0.9,0.1,0,0]}'
JSON.SET app:lab:lessons:vec:103 $ '{"id":"lesson-103","title":"Java Streams","category":"java","language":"vi","status":"published","priceVnd":200000,"embedding":[0,1,0,0]}'
JSON.SET app:lab:lessons:vec:104 $ '{"id":"lesson-104","title":"Redis Guide","category":"redis","language":"en","status":"published","priceVnd":180000,"embedding":[0.95,0.05,0,0]}'
JSON.SET app:lab:lessons:vec:105 $ '{"id":"lesson-105","title":"Redis draft","category":"redis","language":"vi","status":"draft","priceVnd":0,"embedding":[0.98,0.02,0,0]}'
~~~

Đọc dữ liệu gốc:

~~~redis
JSON.GET app:lab:lessons:vec:101 $
JSON.GET app:lab:lessons:vec:102 $.embedding
TYPE app:lab:lessons:vec:101
~~~

Bài `lesson-104` và `lesson-105` rất gần vector truy vấn nhưng **không được trả** nếu người dùng yêu cầu bài tiếng Việt đã xuất bản. Đó là lý do bộ lọc thuộc tính là một phần của correctness, không chỉ công cụ tối ưu tốc độ.

## 7. Tạo index vector trên RedisJSON

### 7.1. Index HNSW và metadata

Cú pháp minh họa khi Redis Search/Query Engine hỗ trợ vector trên JSON:

~~~redis
FT.CREATE idx:lab:lessons:vec:v1 ON JSON PREFIX 1 app:lab:lessons:vec: SCHEMA $.title AS title TEXT $.category AS category TAG $.language AS language TAG $.status AS status TAG $.priceVnd AS priceVnd NUMERIC $.embedding AS embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
~~~

Trong phần `VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE`:

- `HNSW` là loại index vector.
- **Số 6** là số token cấu hình sau đó (ba cặp tên/giá trị); **không** phải số chiều.
- `TYPE FLOAT32` là định dạng mỗi thành phần vector.
- `DIM 4` là số chiều của vector mẫu.
- `DISTANCE_METRIC COSINE` xác định thước đo.

Các alias `category`, `language`, `status`, `priceVnd` sẽ được dùng trong filter. Một index đã được tạo với `DIM 4` không thể nhận query vector 768 chiều mà không thay đổi schema.

### 7.2. Index FLAT để đối chiếu

~~~redis
FT.CREATE idx:lab:lessons:vec:flat ON JSON PREFIX 1 app:lab:lessons:vec: SCHEMA $.category AS category TAG $.language AS language TAG $.status AS status TAG $.priceVnd AS priceVnd NUMERIC $.embedding AS embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
~~~

Hai index trên cùng dữ liệu dùng để **so sánh exact vs ANN**. Không giữ cả hai trên production nếu không có mục đích: chúng tiêu tốn thêm RAM và công cập nhật.

### 7.3. Kiểm tra index sẵn sàng

~~~redis
FT.INFO idx:lab:lessons:vec:v1
FT.INFO idx:lab:lessons:vec:flat
FT.SEARCH idx:lab:lessons:vec:v1 "*" LIMIT 0 0 DIALECT 2
~~~

`FT.INFO` cung cấp metadata/metric, có thể gồm tiến độ quét và thống kê index (tùy engine). Tạo index sau khi tài liệu đã có có thể cần công việc backfill. `FT.CREATE` trả thành công chưa đảm bảo mọi document đều đã có trong index. Bộ dữ liệu mẫu có năm JSON document phù hợp prefix.

**Lưu ý:** đường dẫn `$.embedding` làm nguồn vector JSON là tính năng phụ thuộc khả năng engine/version. Nếu môi trường chỉ hỗ trợ vector trên Hash, không cố gọi `ON JSON` bằng cú pháp không tương thích; kiểm tra khả năng thực tế rồi chọn schema khác.


## 8. KNN query với FT.SEARCH, PARAMS và DIALECT

### 8.1. Dạng cú pháp tổng quát

Mẫu tìm K láng giềng gần nhất trên index vector:

~~~text
FT.SEARCH index
  "*=>[KNN K @embedding $q AS distance]"
  RETURN ...
  SORTBY distance ASC
  LIMIT 0 K
  PARAMS 2 q <binary-vector>
  DIALECT 2
~~~

Giải nghĩa từng phần:

- `*` chỉ tập dữ liệu đủ điều kiện trên toàn index khi chưa lọc.
- `KNN K` chọn tối đa K láng giềng gần query theo distance metric của field.
- `@embedding` là alias của trường vector.
- `$q` là tham số chứa **blob vector nhị phân**.
- `AS distance` đặt tên field khoảng cách để trả về và sort.
- `SORTBY distance ASC` xếp các kết quả từ gần tới xa theo distance.
- `LIMIT 0 K` giới hạn số hit ở trang đầu; không tự tăng KNN.
- `PARAMS 2 q blob` cung cấp một cặp tên/giá trị: chữ số 2 là số **đối số tham số**, không phải dimension.
- `DIALECT 2` chọn cú pháp truy vấn có hỗ trợ các construct vector trên các phiên bản Search tương ứng.

**Đây là mẫu cú pháp, chưa phải lệnh redis-cli chạy trực tiếp**: phần `<binary-vector>` phải được client thay bằng dữ liệu nhị phân thực. Đặt văn bản `[0.95,0.05,0,0]` vào chỗ blob không tương đương bốn số FLOAT32.

### 8.2. Vì sao query vector là binary payload?

Index `TYPE FLOAT32 DIM 4` yêu cầu:

~~~text
4 thành phần × 4 byte = 16 byte
~~~

Các số float thường được mã hóa dưới dạng IEEE 754 single-precision little-endian trong client tương thích với Redis vector engine. 16 byte có thể chứa byte `0x00`, do đó **không thể an toàn biểu diễn bằng một chuỗi text trong shell** hay ghép từ `Float.toString()`.

Phải kiểm tra:

1. Số chiều query bằng `DIM` của index.
2. Byte length bằng `DIM × bytesPerElement`.
3. Byte order phù hợp với server/client.
4. Không có NaN/Infinity, và metric COSINE không nhận zero vector theo hợp đồng ứng dụng.
5. Query embedding cùng model/version với document embeddings.

Ví dụ vector query bốn chiều:

~~~text
q = [0.95, 0.05, 0.0, 0.0]
payload FLOAT32 = 16 byte
~~~

Nếu mô hình Java trả `double[]` nhưng index khai báo `FLOAT32`, phải chuyển đổi có kiểm tra, không gửi 32 byte của bốn số FLOAT64 và mong Redis tự nhận.

## 9. Kết hợp KNN và bộ lọc thuộc tính ngay trong query

### 9.1. Query chỉ tài liệu được phép

Bộ lọc:

- `category = redis`.
- `language = vi`.
- `status = published`.
- `0 ≤ priceVnd ≤ 500000`.

Một truy vấn hybrid minh họa:

~~~text
FT.SEARCH idx:lab:lessons:vec:v1
  "(@category:{redis} @language:{vi} @status:{published} @priceVnd:[0 500000])=>[KNN 3 @embedding $q AS distance]"
  RETURN 4 title category priceVnd distance
  SORTBY distance ASC
  LIMIT 0 3
  PARAMS 2 q <16-byte-float32-blob>
  DIALECT 2
~~~

Giá trị `q` cần được gửi bằng client binary, không chạy trực tiếp khối text này. Với bộ dữ liệu phần 6, **chỉ lesson-101 và lesson-102 đủ điều kiện**. KNN yêu cầu K=3 nhưng có tối đa **2 kết quả hợp lệ**.

- `lesson-103` không thuộc category Redis.
- `lesson-104` là tiếng Anh.
- `lesson-105` là bản nháp.
- `lesson-101` và `lesson-102` là tiếng Việt, published, thuộc Redis và có giá không quá 500.000 VND.

Một vector rất gần query **không cho phép vượt qua bộ lọc bắt buộc**.

### 9.2. TAG khác TEXT và NUMERIC

| Kiểu filter | Field ví dụ | Cú pháp minh họa | Semantics |
|---|---|---|---|
| TAG | `category` | `@category:{redis}` | Lọc giá trị phân loại theo quy tắc tag |
| TAG | `language` | `@language:{vi}` | Chỉ định ngôn ngữ |
| TAG | `status` | `@status:{published}` | Lọc trạng thái |
| NUMERIC | `priceVnd` | `@priceVnd:[0 500000]` | Khoảng số, có biên |
| TEXT | `title` | `@title:cache` | Truy vấn từ khóa theo analyzer/tokenizer |
| VECTOR | `embedding` | `[KNN 3 @embedding $q]` | Khoảng cách theo embedding |

Có thể lọc NUMERIC với biên mở theo cú pháp Search:

~~~text
@priceVnd:[(150000 +inf]    -- giá > 150000
@priceVnd:[-inf (320000]    -- giá < 320000
~~~

Đừng nhầm cú pháp khoảng NUMERIC của Search với khoảng score trong Redis Sorted Set. Dù trông gần giống, chúng thao tác trên dữ liệu/index khác nhau.

Với TEXT tiếng Việt, tokenization, Unicode, stemming và dấu có thể cần cấu hình/kiểm thử riêng. Query từ khóa không thay cho semantic similarity và cũng không bảo đảm cùng một thang điểm với vector distance.

### 9.3. Filter ở server không thay thế authorization

Một filter kiểu `@tenant:{t42}` có thể được đặt trong Search query, nhưng một bug khiến lập trình viên bỏ filter vẫn có thể gây lộ tài liệu tenant khác.

Phải xác thực và phân quyền ở lớp ứng dụng; cân nhắc index, prefix, ACL và quyền truy cập theo tenant. Cấm người dùng gửi query Search tùy ý nếu họ chỉ được phép dùng một API có các filter đã kiểm soát. Với tài liệu draft/bảo mật, không gửi nội dung không được phép sang một model reranking bên ngoài.

## 10. Lọc trước KNN khác lọc sau TopK

Giả sử năm tài liệu xếp gần query theo khoảng cách:

~~~text
TopK toàn cục (theo embedding):
1. lesson-105 (draft, vi, redis)
2. lesson-104 (published, en, redis)
3. lesson-101 (published, vi, redis)
4. lesson-102 (published, vi, redis)
5. lesson-103 (published, vi, java)
~~~

Nếu chạy **KNN 3 trên toàn index**, rồi tự lọc kết quả ở Java, chỉ còn `lesson-101`. Nhưng nếu **KNN trên tập đã lọc** (`published, vi, redis`), cả `lesson-101` và `lesson-102` đều là ứng viên hợp lệ.

~~~mermaid
flowchart TD
    A["Toàn bộ vector"] --> B["KNN Top3 toàn cục"]
    B --> C["Lọc metadata ở Java"]
    C --> D["Có thể bỏ sót ứng viên hợp lệ"]
    A --> E["Filter metadata trong Redis query"]
    E --> F["KNN trên tập hợp lệ"]
    F --> G["TopK hợp lệ theo metric"]
~~~

Vì vậy, **post-filter TopK toàn cục không tương đương một truy vấn hybrid KNN có bộ lọc**.

### 10.1. Engine có thể chọn chiến lược hybrid khác nhau

Một số phiên bản Redis Search có các chiến lược như `ADHOC_BF` và `BATCHES`:

- Với filter rất hẹp, tính distance trực tiếp trên ít document đủ điều kiện có thể hiệu quả.
- Với filter rộng, ANN qua HNSW có thể giúp tránh quét nhiều vector.
- Bộ lập kế hoạch có thể chuyển chiến lược tùy selectivity, index, K và tải.

Định nghĩa độ chọn lọc:

\[
s=\frac{\text{số document khớp filter}}{\text{tổng document đã index}}.
\]

Nếu một triệu document nhưng chỉ 50 khớp filter, cách xét trực tiếp 50 vector có thể rẻ hơn duyệt đồ thị rất lớn. Nếu 900.000 document đủ điều kiện, lợi thế của ANN có thể rõ ràng hơn.

Không chỉ nhìn số lượng vector tổng để chọn chiến lược. Cần benchmark **số ứng viên sau filter**, K, dimension, RAM, QPS và p95/p99 latency.

### 10.2. ANN vẫn là truy hồi gần đúng

Ngay cả khi bộ lọc được áp dụng đúng, HNSW vẫn có thể bỏ sót láng giềng exact. `FLAT` là baseline để kiểm chứng nếu nghiệp vụ cần TopK chính xác theo embedding.

Nếu tài liệu phải vượt điều kiện luật định hoặc chính sách, **filter và quyền là kiểm tra chính xác**; ANN chỉ tham gia xếp hạng các tài liệu đã được phép.

## 11. K, LIMIT, SORTBY và ý nghĩa khoảng cách

### 11.1. K khác giới hạn trang

`KNN 10` nhằm truy hồi tối đa 10 láng giềng. `LIMIT 0 5` trả tối đa 5 hit ở trang đầu của tập kết quả đó. Nếu tăng LIMIT lên 20, nó không làm `KNN 10` biến thành 20 láng giềng.

Nếu chỉ có 2 tài liệu sau filter, `KNN 10` không thể trả 10 kết quả hợp lệ. API nên kiểm soát K và page size để tránh công việc lớn từ đầu vào không đáng tin cậy.

### 11.2. Sắp xếp theo distance tăng dần

Đặt alias:

~~~text
AS distance
SORTBY distance ASC
~~~

COSINE distance nhỏ hơn thường chỉ vector gần hơn theo hướng. Đừng tự gọi nó là “phần trăm câu trả lời đúng”. Nếu đổi metric hoặc normalize, độ lớn của distance có thể đổi; phải đánh giá lại mọi ngưỡng.

### 11.3. Kết quả bằng nhau và phân trang

Hai tài liệu có thể có khoảng cách bằng nhau hoặc rất gần nhau. Thứ tự của chúng không nhất thiết ổn định qua các lần cập nhật index. Đối với API có phân trang, cần một quy tắc tie-break/snapshot/định danh phù hợp với khả năng engine; không dựa vào mặc định để khẳng định thứ tự ổn định tuyệt đối.

Nếu cần ngưỡng chất lượng, xác định theo tập dữ liệu gán nhãn và đánh giá precision/recall, không áp một khoảng cách cosine cố định cho mọi mô hình và ngôn ngữ.

## 12. Java: mã hóa FLOAT32 đúng chiều và byte order

### 12.1. Bộ mã hóa query embedding

Ví dụ Java sau tạo mảng byte `FLOAT32` little-endian, đồng thời từ chối số không hữu hạn và zero vector cho metric cosine:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorCodec {
    private VectorCodec() {}

    public static byte[] toFloat32LE(float[] values, int expectedDim) {
        if (values == null || values.length != expectedDim) {
            throw new IllegalArgumentException("Invalid vector dimension");
        }

        ByteBuffer buffer = ByteBuffer
            .allocate(expectedDim * Float.BYTES)
            .order(ByteOrder.LITTLE_ENDIAN);

        double normSquared = 0.0;
        for (float v : values) {
            if (!Float.isFinite(v)) {
                throw new IllegalArgumentException("Non-finite vector value");
            }
            normSquared += (double) v * v;
            buffer.putFloat(v);
        }

        if (normSquared == 0.0) {
            throw new IllegalArgumentException("Zero vector for cosine");
        }
        return buffer.array();
    }
}
~~~

Thử:

~~~java
float[] query = {0.95f, 0.05f, 0.0f, 0.0f};
byte[] blob = VectorCodec.toFloat32LE(query, 4);
System.out.println(blob.length);  // 16
~~~

Khi đổi từ index FLOAT32 sang FLOAT64, cần đồng bộ kiểu lưu và cách encode. Không dùng `Float.toString()` rồi ghép CSV, hoặc gửi một JSON string vào `PARAMS` thay cho binary vector.

### 12.2. Spring Data Redis: gửi binary parameter nguyên vẹn

Nếu dự án dùng Spring Data Redis, có thể gửi trực tiếp `FT.SEARCH` qua connection với argument `byte[]`. Ví dụ dùng query cố định từ lab:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public class HybridLessonSearch {
    private final StringRedisTemplate redis;

    public HybridLessonSearch(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object search(float[] embedding) {
        byte[] vectorBlob = VectorCodec.toFloat32LE(embedding, 4);

        String query =
            "(@category:{redis} @language:{vi} @status:{published} "
            + "@priceVnd:[0 500000])"
            + "=>[KNN 3 @embedding $q AS distance]";

        byte[][] arguments = {
            utf8("idx:lab:lessons:vec:v1"),
            utf8(query),
            utf8("RETURN"), utf8("4"),
            utf8("title"), utf8("category"),
            utf8("priceVnd"), utf8("distance"),
            utf8("SORTBY"), utf8("distance"), utf8("ASC"),
            utf8("LIMIT"), utf8("0"), utf8("3"),
            utf8("PARAMS"), utf8("2"), utf8("q"), vectorBlob,
            utf8("DIALECT"), utf8("2")
        };

        return redis.execute(
            (RedisCallback<Object>) connection ->
                connection.execute("FT.SEARCH", arguments)
        );
    }
}
~~~

Đây là ví dụ cấu trúc của API `RedisConnection.execute` trong Spring Data Redis; phải kiểm tra phiên bản Spring Data Redis, Redis client, server và RESP protocol được dùng. Phản hồi trả về có thể là cấu trúc RESP2/RESP3 cần parse theo kiểu thực tế, không dựa vào `Object.toString()`.

**Quan trọng:** ví dụ không tự tạo embedding thật từ câu hỏi; cần gọi cùng embedding model/version đã dùng khi xây index. Nên đo thời gian sinh embedding **tách** thời gian truy vấn Redis.

### 12.3. Jedis/Lettuce và API mức cao

Jedis/Lettuce cũng có phiên bản hỗ trợ Search với tham số query binary. Tên method, lớp query và kiểu tham số thay đổi theo dependency. Luồng khái niệm:

~~~text
rawText = request.query
vector = embeddingModel.embed(rawText)
validate(vector.length == indexDim, finite numbers)
blob = FLOAT32 little-endian encode
FT.SEARCH index hybridQuery PARAMS {"q": blob} SORTBY distance DIALECT 2
parse hits → kiểm tra quyền → map DTO → trả response
~~~

Đây là **giả mã**, không phải Java biên dịch được. Dùng API đã được thư viện hỗ trợ thay vì tự nối RESP hay chuyển blob thành chuỗi.


## 13. Thiết kế API truy vấn hybrid an toàn

Một ví dụ HTTP payload:

~~~json
{
  "query": "cách giảm tải database với Redis cache",
  "category": "redis",
  "language": "vi",
  "maxPriceVnd": 500000,
  "limit": 10
}
~~~

Luồng xử lý nên được tách rõ:

~~~mermaid
flowchart TD
    A["Request HTTP"] --> B["Xác thực và xác định tenant"]
    B --> C["Validate category, language, price, limit"]
    C --> D["Sinh query embedding bằng model đúng version"]
    D --> E["Kiểm tra dimension, finite, normalization"]
    E --> F["FT.SEARCH: filter metadata + KNN"]
    F --> G["Parse key, distance, field dữ liệu"]
    G --> H["Kiểm quyền và trạng thái trước khi trả"]
    H --> I["DTO đã giới hạn + metric latency"]
~~~

Nguyên tắc:

- **Không** để client tự chọn một index hoặc Search expression tùy ý nếu API chỉ cần một tập bộ lọc được kiểm soát.
- Whitelist các category, language, status mà người dùng có quyền yêu cầu.
- Kiểm tra `maxPriceVnd` là số hợp lệ và không vượt khoảng nghiệp vụ, không nhận chuỗi phân cách theo locale.
- Giới hạn `K`, `LIMIT`, độ dài câu hỏi, số filter và timeout; có rate limit.
- Escape hoặc tham số hóa giá trị TAG/TEXT theo query dialect/API; không ghép input raw thành ngôn ngữ query.
- Không trả dữ liệu draft, dữ liệu tenant khác hoặc nội dung chỉ dành cho người mua nếu chưa kiểm tra quyền.
- Nếu dùng model rerank bên ngoài, chỉ gửi nội dung đã được phép chia sẻ theo chính sách dữ liệu.

Ví dụ DTO kết quả:

~~~json
{
  "id": "lesson-101",
  "title": "Thiết kế cache Redis",
  "distance": 0.0014,
  "metric": "COSINE",
  "embeddingModelVersion": "example-v1"
}
~~~

Giá trị `0.0014` ở đây **chỉ là ví dụ minh họa**, không phải kết quả đã chạy. Distance **không phải xác suất bài học hữu ích**, càng không phải một bảo đảm an toàn.

### 13.1. Không có kết quả cũng là kết quả hợp lệ

Nếu không có document nào thỏa `language=vi` và `status=published`, API nên trả danh sách rỗng thay vì nới điều kiện tới tài liệu tiếng Anh/bản nháp ngoài ý muốn.

Có thể gợi ý người dùng điều chỉnh filter nếu điều đó được sản phẩm cho phép. Việc tự động bỏ các filter về quyền và tenant là **không được phép**.

### 13.2. Race giữa search và đọc document

Một truy vấn `FT.SEARCH` có thể trả key `lesson-101`, sau đó tài liệu bị cập nhật/xóa/hết TTL trước khi ứng dụng gọi `JSON.GET` chi tiết. Đây là tình huống có thể xảy ra trong hệ thống có nhiều writer.

Client nên xử lý `nil` hoặc revision thay đổi như một kết quả stale và áp dụng retry/reload theo hợp đồng API; không tự coi Search là transaction trên toàn bộ nguồn Redis/database.

## 14. Tăng chất lượng kết quả: rerank và ngưỡng

### 14.1. Reranking ứng viên

Một pipeline phổ biến:

~~~text
Query text
    → embed
    → Redis hybrid KNN lấy 50 ứng viên hợp lệ
    → kiểm tra quyền/đọc thông tin cần thiết
    → rerank (mô hình khác hoặc quy tắc nghiệp vụ)
    → trả Top 10
~~~

Reranking có thể cải thiện độ liên quan, nhưng làm tăng chi phí và độ trễ. Không gửi tài liệu nhạy cảm tới model không đủ quyền xử lý. Nếu một tài liệu bị ANN bỏ sót ngay từ bước candidate generation, reranking chỉ trên danh sách ứng viên đó **không tự khôi phục** được tài liệu bị bỏ qua.

### 14.2. Ngưỡng chấp nhận distance

Một số hệ thống đặt ngưỡng distance để loại kết quả quá xa. Không có một ngưỡng phổ quát cho mọi model, language, metric và dataset. Phải hiệu chỉnh bằng tập câu hỏi có nhãn và đo precision/recall.

Ví dụ, hai mô hình embedding dù cùng `COSINE` có thể sinh phân bố distance khác nhau. Thay model phải xem xét lại ngưỡng và logic từ chối.

### 14.3. Kết hợp TEXT score và vector distance

Một ứng dụng có thể kết hợp keyword retrieval với semantic retrieval, nhưng các giá trị `BM25/text score` và cosine distance **khác thang đo**. Không cộng chúng tùy tiện như hai số cùng ý nghĩa.

Cần chuẩn hóa/điều chỉnh tín hiệu, thiết kế reranking, đánh giá offline và A/B test. Nếu truy vấn người dùng chứa mã sản phẩm chính xác, kết quả từ TAG hoặc lookup theo ID có thể đáng tin hơn vector KNN.

## 15. Hiệu năng và đánh giá kết quả

### 15.1. Yếu tố tác động chính

| Yếu tố | Ảnh hưởng |
|---|---|
| Số document trong index | RAM và lượng dữ liệu tìm kiếm |
| Dimension và dtype | Byte/vector, phép tính distance |
| `FLAT` / `HNSW` | Latency, RAM, recall, chi phí index |
| `K` và `EF_RUNTIME` | Khối lượng công việc và chất lượng ANN |
| Filter selectivity | Số ứng viên và chiến lược hybrid |
| Tỷ lệ thêm/sửa/xóa vector | Chi phí cập nhật graph/index |
| Số field TAG/TEXT/NUMERIC | Bộ nhớ index và chi phí ghi |
| Payload trả về | Network và client RAM |
| Concurrency, topology Redis | QPS, contention, hotspot |
| Thời gian sinh embedding | Tổng latency ngoài Redis |

Không thể đánh giá chỉ bằng thời gian một câu lệnh `FT.SEARCH` trên năm document. Với dữ liệu thực, cần tách thời gian **embed**, **Redis search**, **rerank**, **hydrate** và **serialize response**.

### 15.2. Quan sát bằng Redis và ứng dụng

~~~redis
FT.INFO idx:lab:lessons:vec:v1
INFO memory
INFO commandstats
INFO clients
SLOWLOG GET 10
~~~

Nếu được cấp quyền, `FT.INFO` hỗ trợ quan sát schema, index/document count và bộ nhớ; các trường cụ thể thay đổi theo engine/version. `SLOWLOG` đo thời gian thực thi lệnh Redis vượt ngưỡng, **không gồm** thời gian chờ pool, mạng hay gọi model embedding.

Bên ứng dụng, nên thu:

- p50, p95, p99 **riêng** cho sinh embedding và `FT.SEARCH`.
- Tổng latency HTTP request.
- `Recall@K` của HNSW so với FLAT/exact trên cùng filter.
- Độ liên quan thực tế qua tập gán nhãn (ví dụ precision@K hoặc NDCG).
- QPS, tỷ lệ timeout, tỷ lệ kết quả rỗng, số document đủ filter.
- Bộ nhớ index, số vector/dimension, cập nhật/backfill, reindex/rebuild.
- Lỗi `invalid vector size`, `NOPERM`, sai schema, lỗi thiếu key và stale index.

### 15.3. Kế hoạch benchmark

| Trục thử nghiệm | Giá trị cần thử |
|---|---|
| Số document | 1.000, 100.000, 1.000.000 |
| Dimension | Theo model thật, ví dụ 384 và 768 |
| Filter selectivity | 0,01%, 1%, 10%, 90% |
| K | 5, 10, 50, 100 |
| Loại index | FLAT và HNSW |
| EF_RUNTIME | Thử vài giá trị tăng dần trong phạm vi được hỗ trợ |
| Mức đồng thời | Số request/s và tỷ lệ ghi/đọc tăng dần |
| Kích thước response | ID+distance vs nhiều field JSON |
| Lifecycle | Build index mới, backfill, update, TTL, failover |
| Độ chính xác | HNSW so với exact TopK, relevance trên mẫu có nhãn |

Kết quả `Recall@10` chỉ có ý nghĩa nếu baseline FLAT và HNSW dùng **cùng tập tài liệu và cùng metadata filter**. Nếu đang có writer, cần ảnh chụp dữ liệu hoặc giới hạn thay đổi trong phép đo.

## 16. Schema version, cập nhật embedding và TTL

### 16.1. Khi thay embedding model

Giả sử model v1 dùng vector 384 chiều, model v2 dùng 768 chiều. Không thể gửi query 768 chiều tới index `DIM 384`. Ngay cả khi hai model đều 384 chiều, chúng **không tự có cùng không gian embedding**.

Kế hoạch an toàn:

1. Định nghĩa model ID/version, preprocessing, dimension, dtype và metric v2.
2. Tạo field, prefix hoặc index v2 rõ ràng thay vì ghi đè dữ liệu v1 đang phục vụ.
3. Sinh lại embedding tài liệu từ nguồn nội dung đã kiểm chứng.
4. Backfill, validate mọi vector đúng chiều, hữu hạn và theo đúng model.
5. Đối chiếu số document, recall, relevance, latency, RAM và khả năng phân quyền.
6. Chạy canary qua feature flag; giám sát lỗi/độ trễ.
7. Chỉ chuyển traffic khi v2 sẵn sàng, giữ đường rollback.
8. Xóa index v1 sau khi hết thời hạn rollback, không làm mất source documents.

Không triển khai query model mới trước khi index document tương ứng đã có.

### 16.2. Khi tài liệu thay đổi

Nếu tiêu đề/nội dung đổi nhưng embedding chưa tính lại, vector index có thể chứa ý nghĩa **cũ**. Ứng dụng cần quản lý revision hoặc trường `embeddingModelVersion`, `contentVersion` và trạng thái indexing.

- Đồng bộ embedding trong request cho tài liệu nhỏ có thể đơn giản nhưng tăng latency.
- Xử lý async qua queue cần cơ chế retry, idempotency và quan sát độ trễ index.
- Cần chiến lược fallback nếu model embedding tạm thời không sẵn sàng.
- Khi tài liệu bị gỡ công bố, trạng thái/ACL phải được áp dụng ngay ở nguồn được tin cậy, không chờ mô hình vector tái tính.

### 16.3. TTL là cấp key

RedisJSON document có thể có TTL ở **cấp key**, không phải mỗi chiều embedding. Khi tài liệu hết hạn/xóa, Search index phải được duy trì theo engine; nhưng kết quả vừa Search có thể trở nên stale trước bước đọc chi tiết.

Nếu key được tạo lại sau TTL, cần đặt expiration và metadata đúng chính sách. Lệnh `JSON.SET` tạo tài liệu mới và `EXPIRE` gọi riêng có khoảng lỗi nếu client bị ngắt giữa hai bước. Pipeline không đồng nghĩa transaction.

### 16.4. Redis Cluster và Search phân tán

`JSON.GET` trên một key và `FT.SEARCH` trên toàn index có yêu cầu topology khác nhau. Không tự suy rằng Redis Cluster có khả năng lưu JSON thì cũng chạy vector index **phân tán** giống nhau trên mọi bản phân phối.

Cần xác nhận Search/Query Engine tương thích với cluster/shard, cách các index được quản lý, latency khi fan-out, resharding, failover và tính đầy đủ của kết quả. Với một tenant quá lớn, prefix/index có thể tạo hotspot; với nhiều tenant, cân bằng giữa phân tán và cô lập dữ liệu.

## 17. Bảo mật và quản trị vector data

Embedding không phải mật khẩu, nhưng có thể tiết lộ thông tin hoặc tạo rủi ro suy luận nếu nội dung nguồn nhạy cảm. Cần quản lý:

- Ai được tạo embedding từ tài liệu và câu hỏi?
- Có gửi văn bản/embedding tới bên cung cấp model không, có được phép không?
- TTL và retention của vector, bản sao, log, index và snapshot.
- Quyền truy cập của từng tenant và tài liệu `draft`/`private`.
- Xóa dữ liệu: xóa key nguồn, cập nhật/xóa khỏi index, xử lý backup và pipeline.
- Query injection, model prompt injection từ tài liệu không tin cậy, giới hạn đầu vào.
- Truy vấn lớn gây tốn CPU/RAM: giới hạn K, lọc và rate limit.

**Khoảng cách gần không phải bằng chứng tài liệu đáng tin.** Nếu dùng vector search cho hệ thống retrieval-augmented generation (RAG), tài liệu lấy về vẫn là dữ liệu không tin cậy và cần được kiểm tra quyền, nguồn gốc, freshness trước khi dùng làm ngữ cảnh.

Không tự biến `@tenant:{t42}` thành biện pháp bảo mật duy nhất. Một lỗi quên filter có thể rò rỉ dữ liệu; phân vùng index, ACL, authorization và kiểm tra sau truy vấn đều có vai trò.

## 18. Những lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `unknown command FT.SEARCH` | Server thiếu Search/proxy hoặc nối sai endpoint | Kiểm tra `COMMAND INFO`, môi trường, provider |
| `FT.CREATE` không nhận `VECTOR` | Engine/version/cú pháp không tương thích | Xác minh khả năng vector theo phiên bản |
| `NOPERM` | Quyền lệnh/key/index bị hạn chế | Sửa ACL đúng phạm vi, không dùng admin mặc định |
| `Unknown Index name` | Index chưa tạo, sai tên hoặc sai endpoint | `FT.INFO`, config và rollout |
| `invalid vector blob size` | Payload không khớp `DIM×bytesPerElement` | Đếm byte, kiểm tra dtype, endian |
| `NaN`, Infinity hoặc zero vector | Input embedding lỗi | Validate trước ghi/truy vấn |
| Distance lớn/nhỏ bất ngờ | Sai metric, version model, normalize hoặc nhầm sort | Kiểm tra schema, data pipeline |
| Trả bài tiếng Anh/draft | Filter thiếu/sai hoặc status chưa cập nhật | Kiểm tra TAG schema và authorization |
| Kết quả dưới K | Filter chỉ có ít tài liệu, index chưa đủ, lỗi dữ liệu | Đếm tài liệu hợp lệ, xem `FT.INFO` |
| HNSW thiếu láng giềng gần nhất | Bản chất ANN, tham số chưa tối ưu | So với FLAT, đo recall@K |
| JSON.GET thấy key nhưng Search không thấy | Sai prefix/path, chưa index xong hoặc vector lỗi | `FT.INFO`, kiểm schema/JSON |
| Java báo timeout nhưng Redis không chậm | Model embedding, pool, mạng hoặc reranker | Đo latency theo từng giai đoạn |
| Kết quả đổi sau deploy | Thay model, dimension hoặc analyzer | Version index, test fixtures và rollback |
| RAM tăng mạnh | Nhiều index, dimension lớn, graph overhead | `FT.INFO`, `INFO memory`, giảm field không cần |
| Kết quả tenant khác xuất hiện | Thiếu authorization hoặc index quá rộng | Phân tách dữ liệu, ACL, code review |
| `FT.DROPINDEX ... DD` làm mất tài liệu | Dùng tùy chọn xóa cả documents | Không dùng DD khi chỉ bỏ index |

## 19. Bài thực hành

Chỉ làm trên Redis lab có đầy đủ tính năng JSON/Search vector.

### Bài 1 — Kiểm tra môi trường

~~~redis
PING
COMMAND INFO JSON.GET
COMMAND INFO FT.CREATE
COMMAND INFO FT.SEARCH
COMMAND INFO FT.INFO
~~~

**Yêu cầu:** phân biệt server thiếu tính năng với `NOPERM` do ACL. Tại sao cài Jedis có Search API không khiến Redis server tự hỗ trợ HNSW?

### Bài 2 — Tạo dữ liệu và hai index

Nạp năm tài liệu phần 6, tạo index `HNSW` và `FLAT` theo phần 7. Đọc `FT.INFO` và kiểm tra các tài liệu đã index đủ sau khi build.

**Yêu cầu:** giải thích vai trò của `TYPE FLOAT32`, `DIM 4`, `DISTANCE_METRIC COSINE` và số `6` trong khai báo vector.

### Bài 3 — Query hybrid KNN

Tạo query `[0.95,0.05,0,0]`, dùng `VectorCodec` tạo blob 16 byte. Gửi truy vấn `FT.SEARCH` theo phần 9 cho bài Redis, tiếng Việt, published, giá không vượt 500.000 VND.

**Yêu cầu:** xác định các ID đủ filter và giải thích vì sao `KNN 3` chỉ có thể trả tối đa 2 document.

### Bài 4 — TopK global và TopK có filter

Xếp các tài liệu như ví dụ phần 10. Lấy Top3 toàn cục rồi lọc tại Java; so sánh với KNN trực tiếp trong tập filtered documents. Giải thích tài liệu nào có thể bị bỏ sót khi chỉ post-filter.

### Bài 5 — Truy vấn với filter selectivity khác nhau

Thử query không filter, filter category Redis, filter category+language+status. Đo số ứng viên, latency và kết quả. Tăng K từ 3 lên 10, giải thích vì sao kết quả không vượt số document phù hợp.

### Bài 6 — Điều chỉnh HNSW

Trên tập đủ lớn, đánh giá recall@10 và p95/p99 khi tăng `EF_RUNTIME`. So với FLAT làm ground truth trên cùng filter, model và snapshot. Đừng kết luận từ chỉ năm tài liệu.

### Bài 7 — Kiểm tra lỗi vector

Thử tạo query `float[3]` gửi vào index `DIM 4`, thử payload CSV thay blob, thử NaN trong Java. Kiểm chứng validator phát hiện lỗi trước khi gọi Redis.

### Bài 8 — Migration model

Model v1 có 384 chiều, v2 có 768 chiều. Lập kế hoạch index v2, backfill, canary, đo chất lượng, rollback và bảo vệ query v2 không dùng nhầm index v1.

### Bài 9 — Security và tenant

Hai tenant cùng dùng Search. Hãy thiết kế index/prefix/ACL và authorization để tenant A không truy cập bài tenant B, không thấy draft, kể cả khi embedding rất gần query.

### Bài 10 — Dọn index lab an toàn

~~~redis
FT.DROPINDEX idx:lab:lessons:vec:flat
FT.DROPINDEX idx:lab:lessons:vec:v1
~~~

Với môi trường được phép và khi chắc chắn không còn client dùng index lab, lệnh không kèm `DD` nhằm bỏ index mà không chủ ý xóa document nguồn. Không dùng `FT.DROPINDEX ... DD` nếu muốn giữ JSON tài liệu.

## 20. Câu hỏi tự kiểm tra

1. KNN tìm gì, vì sao khác một phép lọc TAG?
2. Khi nào cần RedisJSON, khi nào cần Search/Query Engine, và tại sao có JSON không đồng nghĩa có vector index?
3. FLAT và HNSW khác nhau thế nào về tính chính xác và latency?
4. Vì sao HNSW trả đủ K không đảm bảo TopK exact?
5. `VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE`: số 6 có nghĩa gì?
6. Với `FLOAT32 DIM 384`, query blob cần bao nhiêu byte?
7. Vì sao văn bản `[0.95,0.05,0,0]` không phải blob FLOAT32 đúng?
8. Distance COSINE nhỏ hơn mang ý nghĩa gì? Có phải xác suất kết quả đúng?
9. Vì sao không được tìm model v2 trên embedding của model v1?
10. `KNN 10` và `LIMIT 0 5` khác nhau ở đâu?
11. Vì sao lọc sau TopK toàn cục có thể bỏ sót láng giềng hợp lệ?
12. Filter selectivity ảnh hưởng lựa chọn chiến lược hybrid như thế nào?
13. Khi nào TAG, NUMERIC, TEXT được dùng cùng vector search?
14. Vì sao điều kiện `status=published` vẫn phải gắn với authorization?
15. Muốn đo Recall@K, baseline nào và tập dữ liệu nào phải dùng?
16. Vì sao phải đo riêng latency embedding và latency Redis?
17. TTL, cập nhật document và việc xây index lại có thể gây stale result ra sao?
18. Khi đổi DIM, metric hoặc model, tại sao cần index version/rollback?
19. Lý do nào khiến Redis Cluster có JSON không mặc định hỗ trợ Search phân tán?
20. Vì sao `FT.DROPINDEX ... DD` cần được rà soát kỹ trước khi dùng?

**Ghi nhớ:** truy vấn **lân cận gần nhất** xếp hạng tài liệu theo khoảng cách embedding; **lọc thuộc tính** xác định tập tài liệu thỏa điều kiện nghiệp vụ. Khi Redis có Search vector phù hợp, hãy đặt filter **ngay trong hybrid KNN query**, không chỉ lấy TopK toàn cục rồi tự lọc. Chọn FLAT cho baseline exact, HNSW cho ANN khi cần tối ưu latency, và đo recall@K cùng p95/p99 bằng dữ liệu thật. Luôn kiểm tra model/dimension/byte encoding, phân quyền, TTL, tính nhất quán, khả năng cluster và kế hoạch migration trước khi triển khai.
