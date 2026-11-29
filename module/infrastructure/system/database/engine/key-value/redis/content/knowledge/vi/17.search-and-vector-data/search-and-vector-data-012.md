# Vòng đời chỉ mục, chất lượng kết quả và chi phí bộ nhớ trong Redis Search và Vector

Khi sử dụng Redis để tìm kiếm văn bản, lọc thuộc tính hoặc truy vấn vector embedding, một lệnh tìm kiếm nhanh không tự bảo đảm hệ thống **đúng kết quả, ổn định khi dữ liệu thay đổi hoặc tiết kiệm bộ nhớ**. Index có vòng đời riêng: tạo schema, nạp dữ liệu đã có, duy trì khi key thay đổi, kiểm tra độ bao phủ, nâng cấp embedding/model, chuyển phiên bản index, giám sát hiệu năng và cuối cùng là gỡ bỏ an toàn.

Ở tầng chất lượng, tìm kiếm từ khóa và tìm kiếm vector giải quyết những vấn đề khác nhau: một phép lọc theo `TAG` có thể chính xác về cú pháp nhưng bỏ sót sản phẩm do dữ liệu thiếu field; một truy vấn approximate nearest neighbor (**ANN**) có thể trả kết quả rất gần nhưng không phải đúng top-k toàn cục. Ở tầng tài nguyên, **giá trị gốc trong Redis** và **cấu trúc index bổ sung** đều tiêu thụ bộ nhớ, đặc biệt khi vector có nhiều chiều hoặc dùng HNSW.

Bài thuộc chương **Tìm kiếm và vector** của mô-đun Redis, kết nối các kiến thức về String, Hash, JSON, Set, Sorted Set, Streams, cache, TTL, lưu bền, Redis Cluster, Java client và chẩn đoán hiệu năng. Ba câu hỏi xuyên suốt là:

1. **Index có đủ và đúng dữ liệu đang cần tìm không?**
2. **Kết quả có thực sự phù hợp với nhu cầu nghiệp vụ không?**
3. **Chi phí RAM, CPU, network và vận hành của index có nằm trong ngân sách không?**

> **Điều kiện triển khai:** Các lệnh `FT.CREATE`, `FT.SEARCH`, `FT.INFO` và tính năng vector cần Redis có **Search capability** hỗ trợ, chẳng hạn triển khai Redis Stack hoặc bản Redis tương ứng. Một Redis server không có chức năng Search sẽ không hiểu các lệnh `FT.`. Tên option, thuật toán vector và các trường thống kê có thể khác theo phiên bản; ví dụ bên dưới tập trung vào ngữ nghĩa nền tảng, không xem mọi tính năng đều có trên mọi bản Redis.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **document gốc**, **index**, **schema index**, **alias** và **embedding model**.
2. Mô tả đầy đủ vòng đời: thiết kế → tạo index → index dữ liệu hiện có → cập nhật → giám sát → thay phiên bản → rollback → gỡ.
3. Sử dụng các lệnh `FT.CREATE`, `FT.INFO`, `FT.SEARCH`, `FT.ALIASADD`, `FT.ALIASUPDATE` và `FT.DROPINDEX` trong phạm vi phù hợp.
4. Biết vì sao thay schema hoặc đổi mô hình embedding thường cần **index mới** thay vì sửa trực tiếp toàn bộ index cũ.
5. Đánh giá chất lượng bằng tập truy vấn và nhãn chuẩn, phân biệt **precision**, **recall**, **Recall@k**, **MRR**, **nDCG@k** và chỉ số kinh doanh.
6. Giải thích đánh đổi giữa **FLAT** và **HNSW**, cách `DIM`, `TYPE` và tham số đồ thị ảnh hưởng RAM/latency/recall.
7. Ước lượng bộ nhớ thô của vector và hiểu vì sao **dữ liệu gốc + chỉ mục + overhead + bộ đệm** lớn hơn phép tính thô.
8. Thiết kế giới hạn document, index, hot query, TTL và tài nguyên để cập nhật hoặc rebuild không gây sự cố.
9. Xác định những vấn đề riêng của Redis Cluster, Java binary vectors, xử lý độ mới dữ liệu và phân quyền tìm kiếm.

## 2. Kiến trúc: dữ liệu gốc khác với chỉ mục tìm kiếm

Ví dụ ứng dụng lưu sản phẩm:

```text
Redis Hash / JSON documents
  demo:search:product:1001
    title     = "Tai nghe không dây"
    category  = "audio"
    price     = 590000
    embedding = <binary vector>

  demo:search:product:1002
    title     = "Bàn phím cơ"
    category  = "keyboard"
    price     = 990000
    embedding = <binary vector>

Redis Search index: idx:product:v1
  TEXT field: title
  TAG field:  category
  NUMERIC:    price
  VECTOR:     embedding
```

**Các key Hash/JSON là nơi chứa document được ứng dụng quản lý; index là cấu trúc tìm kiếm được xây từ các field đã khai báo.** Đối với mô hình dữ liệu này:

- `HGETALL` hoặc `JSON.GET` đọc dữ liệu **theo một key đã biết**.
- `FT.SEARCH` tìm những document phù hợp điều kiện từ **index**, có thể trả ID và field được yêu cầu.
- Index chứa cấu trúc bổ sung: ánh xạ từ token/tag/giá trị số đến document, và cấu trúc vector khi cấu hình.
- Không phải mọi field nằm trong Hash/JSON đều tự được đưa vào index; phải khai báo schema tương ứng.
- Update/delete key được index theo cơ chế của Redis Search đang dùng, nhưng độ bao phủ và độ mới phải được **kiểm tra trong từng giai đoạn build/migration**, đặc biệt khi vừa tạo index trên dữ liệu cũ hoặc đang thay đổi schema.

```mermaid
flowchart LR
    Write["Ứng dụng ghi HSET / JSON.SET"] --> Data["Document nguồn<br/>Hash / JSON"]
    Data --> Indexer["Cơ chế Search indexing"]
    Indexer --> Text["Inverted index<br/>TEXT / TAG / NUMERIC"]
    Indexer --> Vector["Vector index<br/>FLAT / HNSW"]
    Query["FT.SEARCH"] --> Text
    Query --> Vector
    Text --> Result["Danh sách document phù hợp"]
    Vector --> Result
    Result --> API["Ứng dụng kiểm tra quyền / nghiệp vụ"]
```

### 2.1. Index không phải nguồn dữ liệu nghiệp vụ duy nhất

Nếu cần tái tạo index sau lỗi hoặc thay model embedding, ứng dụng phải biết **document gốc** và **phiên bản model** nào đã tạo vector. Tốt nhất có một nguồn đáng tin cậy cho title, category, quyền hiển thị và trạng thái sản phẩm; Redis có thể là nơi lưu document vận hành hoặc lớp cache/serving tùy kiến trúc.

Index kết quả có thể sai dù document nguồn đúng nếu có lỗi schema, field sai kiểu, vector sai chiều hoặc quá trình rebuild chưa hoàn tất. Do đó cần đo **tính đầy đủ của index** thay vì chỉ nhìn tốc độ tìm kiếm.

## 3. Các loại field và hệ quả với chi phí index

| Loại field | Mục tiêu truy vấn | Chi phí/đặc điểm cần cân nhắc |
| --- | --- | --- |
| `TEXT` | Tìm từ khóa, thuật ngữ, so khớp văn bản | Token hóa, postings, vị trí token và khả năng scoring tùy cấu hình |
| `TAG` | Lọc category, trạng thái, tenant, nhãn rời rạc | Cấu trúc danh sách member/doc theo tag, thường phù hợp lọc chính xác |
| `NUMERIC` | Lọc khoảng giá, thời gian, điểm | Index giá trị để truy vấn phạm vi; có thể thêm chi phí khi sortable |
| `GEO` | Lọc vị trí/khu vực theo tính năng Search | Index không gian và quy tắc tọa độ; khác việc dùng trực tiếp `GEOADD` |
| `VECTOR` | Tìm lân cận gần nhất trong không gian embedding | Mỗi vector có nhiều phần tử số, có thể cần cấu trúc ANN lớn |
| `SORTABLE` | Sắp kết quả theo một field | Thường phải duy trì dữ liệu phụ để sort, tiêu tốn thêm RAM |

**Chỉ index những field có nhu cầu tìm kiếm, lọc hoặc sắp xếp thật sự.** Một Hash có 40 field không nhất thiết cần khai báo cả 40 field trong schema Search. Trường chỉ hiển thị sau khi đã biết key có thể được đọc ở tầng ứng dụng.

### 3.1. Redis Hash hay Redis JSON làm nguồn?

- **Hash:** tiện cho field phẳng, số thuộc tính vừa phải, cập nhật qua `HSET`; vector thường lưu dạng blob nhị phân phù hợp với client.
- **Redis JSON:** phù hợp document lồng nhau và JSONPath, nhưng cần JSON capability cùng Search; schema phải khai báo path/alias đúng.
- **String chứa văn bản JSON:** không tự trở thành JSON document có thể index theo JSONPath chỉ vì nội dung là JSON.
- **Các cấu trúc Set/ZSET/Streams:** có thể là dữ liệu nghiệp vụ bổ trợ, nhưng không tự thay schema Search trên Hash/JSON.

Hai index dùng cùng bộ key Hash/JSON có thể cùng tồn tại để kiểm thử/di chuyển, nhưng **đều tiêu tốn bộ nhớ** và có thể tăng chi phí cập nhật khi document thay đổi.

## 4. Vòng đời index: từ xây dựng tới gỡ bỏ

Một quy trình có kiểm soát gồm:

```mermaid
flowchart TD
    Design["Thiết kế schema và ngân sách tài nguyên"] --> Build["FT.CREATE idx:v1"]
    Build --> Backfill["Index hóa dữ liệu có sẵn<br/>và nhận cập nhật"]
    Backfill --> Check["FT.INFO + truy vấn mẫu<br/>kiểm tra coverage/relevance"]
    Check --> Go{"Đạt tiêu chí?"}
    Go -->|"Chưa"| Fix["Sửa dữ liệu/schema,<br/>rebuild hoặc điều chỉnh"]
    Fix --> Check
    Go -->|"Đạt"| Serve["Alias phục vụ API"]
    Serve --> Monitor["Quan sát latency, recall,<br/>RAM, indexing failures"]
    Monitor --> Upgrade{"Cần thay schema/model?"}
    Upgrade -->|"Có"| New["Tạo idx:v2, backfill,<br/>kiểm tra trước khi switch"]
    New --> Switch["FT.ALIASUPDATE -> v2"]
    Switch --> Monitor
    Upgrade -->|"Không"| Monitor
    Switch --> Retire["Giữ v1 để rollback,<br/>gỡ khi an toàn"]
```

Các bước này không có một lệnh duy nhất thực hiện tất cả. Đặc biệt, **thời điểm `FT.CREATE` thành công không tự chứng minh đã index đủ mọi document cũ**.

### 4.1. Bốn nhóm kiểm soát quan trọng

1. **Correctness:** schema đúng, số lượng document và field hợp lệ, vector đúng model.
2. **Relevance:** truy vấn đại diện trả các document đúng và đủ theo chuẩn nghiệp vụ.
3. **Performance/capacity:** RAM còn dự trữ, CPU/latency nằm trong SLA khi query và khi cập nhật.
4. **Operational safety:** có kế hoạch alias cutover, rollback, xóa index cũ và theo dõi lỗi.

## 5. Tạo một index Search và Vector mẫu

Ví dụ sử dụng index trên **Redis Hash**, một field vector thử nghiệm **4 chiều FLOAT32** để dễ nhìn cú pháp. Trong tìm kiếm ngữ nghĩa thực tế, model embedding thường có số chiều cao hơn; **vector 4 chiều trong lab không tạo ra chất lượng semantic search có ý nghĩa**.

Yêu cầu: Redis có Search hỗ trợ VECTOR HNSW.

```bash
redis-cli FT.CREATE idx:product:v1 \
  ON HASH \
  PREFIX 1 'demo:search:product:' \
  SCHEMA \
    title TEXT WEIGHT 2.0 \
    category TAG \
    price NUMERIC SORTABLE \
    embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

Ý nghĩa:

- `idx:product:v1` là **tên index**, khác với tên key chứa document.
- `ON HASH` cho biết loại nguồn; `PREFIX 1 ...` giới hạn các key thuộc phạm vi index.
- `title TEXT` hỗ trợ tìm từ khóa; `WEIGHT 2.0` góp vào cấu hình đánh trọng số khi xếp hạng văn bản.
- `category TAG` hỗ trợ lọc theo nhãn, chẳng hạn `@category:{audio}`.
- `price NUMERIC SORTABLE` phục vụ lọc giá và sắp theo giá, với overhead nhất định.
- `embedding VECTOR HNSW 6 ...` khai báo vector 4 chiều, kiểu `FLOAT32`, độ đo `COSINE`.
- Số `6` sau `HNSW` là **số argument của phần định nghĩa vector** trong ví dụ: ba cặp `TYPE/FLOAT32`, `DIM/4`, `DISTANCE_METRIC/COSINE`; **không phải số chiều hoặc tham số M**.

Một cấu hình production cần lựa chọn `DIM` theo **model embedding chính xác**, không được đổi tùy tiện để khớp một input lỗi. Vector chứa 768 giá trị không thể gửi vào field được khai báo `DIM 4` và mong index hiểu đủ 768 chiều.

### 5.1. Tạo một vài document có field văn bản

Để thực hành phần TEXT/TAG/NUMERIC trước:

```bash
redis-cli HSET demo:search:product:1001 \
  title 'Tai nghe khong day' category audio price 590000

redis-cli HSET demo:search:product:1002 \
  title 'Ban phim co' category keyboard price 990000

redis-cli HSET demo:search:product:1003 \
  title 'Loa Bluetooth' category audio price 790000
```

Các Hash này chưa có `embedding`; vì vậy có thể thử **tìm kiếm văn bản/thuộc tính**, nhưng chưa thể coi chúng là dữ liệu đầy đủ để chạy vector KNN. Khi đưa vector vào, ứng dụng phải mã hóa embedding đúng kiểu và độ dài byte.

### 5.2. Tìm kiếm và lọc có giới hạn kết quả

```bash
redis-cli FT.SEARCH idx:product:v1 '@category:{audio}' LIMIT 0 10
redis-cli FT.SEARCH idx:product:v1 '@price:[0 800000]' LIMIT 0 10
redis-cli FT.SEARCH idx:product:v1 '@category:{audio}' RETURN 2 title price LIMIT 0 10
```

`FT.SEARCH` trả kết quả index, không cần đọc toàn bộ keyspace bằng `KEYS`. `LIMIT` chỉ giới hạn số **document trả về**, không tự đảm bảo server chỉ xét đúng từng ấy ứng viên khi tìm kiếm hoặc sắp xếp.

**Lưu ý tiếng Việt:** dữ liệu ví dụ dùng chuỗi không dấu để tránh phụ thuộc cách phân tích văn bản của từng bản Search. Trong sản phẩm thật, phải đánh giá phân tách từ, Unicode, dấu tiếng Việt và cách người dùng gõ truy vấn; không mặc định một analyzer sẽ giải quyết mọi kiểu ngôn ngữ.

## 6. Giai đoạn build/backfill và tính đầy đủ của index

Khi `FT.CREATE` được gọi **sau khi các key dữ liệu đã tồn tại**, hệ thống Search phải xử lý dữ liệu ban đầu để tạo index. Tùy phiên bản và chế độ triển khai, index có thể còn đang quét/xây dựng dữ liệu khi lệnh tạo đã hoàn thành.

Hãy kiểm tra:

```bash
redis-cli FT.INFO idx:product:v1
redis-cli FT.SEARCH idx:product:v1 '*' LIMIT 0 10
```

Trong `FT.INFO`, hãy tìm các trường như:

- Số document đã được index, thường được thể hiện qua `num_docs` hoặc trường tương ứng.
- Trạng thái index đang xây dựng và tiến độ index hóa, **nếu phiên bản cung cấp**.
- Các số liệu lỗi index hóa, số bản ghi hoặc thống kê index.
- Số liệu bộ nhớ cho inverted index, vector index và các cấu trúc khác khi được báo cáo.

**Không hard-code parser dựa trên mọi trường `FT.INFO` kể trên đều tồn tại.** Tên và phạm vi số liệu khác nhau theo phiên bản/engine; cần đọc schema output thực tế của môi trường trước khi kết luận.

### 6.1. Kiểm tra coverage bằng dữ liệu nguồn

Giả sử có 1 triệu key sản phẩm, nhưng `FT.INFO` chỉ ghi nhận 930.000 document. Chênh lệch có thể đến từ:

- Quá trình index ban đầu chưa hoàn thành.
- Key không khớp `PREFIX` hoặc không đúng loại `ON HASH`/`ON JSON`.
- Field thiếu, sai kiểu hoặc không phù hợp schema.
- Document bị xóa/hết TTL trong lúc build.
- Lỗi ghi/index do dữ liệu, năng lực tài nguyên hoặc phiên bản triển khai.
- Cách đếm dữ liệu nguồn khác phạm vi mà index được thiết kế bao phủ.

Không mặc định mọi chênh lệch là lỗi. Nếu nghiệp vụ chỉ index sản phẩm `status=active` nhưng nguồn đếm cả sản phẩm đã ẩn, số lượng hợp lệ sẽ khác. Tiêu chí coverage phải dùng **cùng phạm vi và cùng quy tắc lọc**.

### 6.2. Tránh quét keyspace bằng `KEYS *` trong production

Để kiểm kê, nên dùng cơ chế kiểm tra theo batch, nguồn dữ liệu gốc có thống kê riêng hoặc `SCAN` đúng cách nếu thực sự cần kiểm tra key Redis. `KEYS *` có thể chặn hoặc làm tăng độ trễ trên keyspace lớn; việc nó liệt kê key **không kiểm tra trực tiếp được tất cả lỗi index**.

### 6.3. Khi dữ liệu thay đổi trong lúc build

Một hệ thống ghi sản phẩm liên tục có thể thay title/category/embedding trong khi index mới đang được xây:

1. Đảm bảo source document có bản ghi/version nhất quán.
2. Quan sát tiến độ index và số lỗi index hóa.
3. Dùng tập truy vấn cố định để kiểm tra những bản ghi vừa thêm/cập nhật/xóa.
4. Nếu có job sinh embedding bất đồng bộ, theo dõi độ trễ từ bản ghi mới tới lúc embedding được index.
5. Chỉ cutover khi mức thiếu và độ trễ nằm trong chính sách nghiệp vụ.

Index có thể trả kết quả **đúng về mặt cú pháp nhưng cũ về mặt nghiệp vụ** nếu pipeline embedding chưa xử lý xong hoặc document nguồn không được cập nhật kịp.

## 7. Giữ index đồng bộ khi document thay đổi

Khi ứng dụng gọi `HSET` hoặc `JSON.SET` để thay field đang được index, Search sẽ cập nhật cấu trúc index tương ứng theo cơ chế của bản triển khai. Điều này không miễn phí: update nhiều field hoặc thay embedding có thể làm phát sinh **index maintenance**.

| Thay đổi dữ liệu | Cấu trúc thường chịu tác động | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Sửa `title` | Token và postings TEXT | Term cũ có hết match? Term mới có xuất hiện? |
| Sửa `category` | TAG index | Truy vấn tag cũ có còn trả ID? |
| Sửa `price` | NUMERIC và thông tin SORTABLE | Filter/sort có cập nhật đúng không? |
| Thay `embedding` | Vector index | Vector cũ có được thay bằng vector mới và retrievable không? |
| Xóa/hết hạn key | Index document ID và các postings liên quan | Document có biến mất khỏi kết quả Search không? |
| Thay field không được index | Document nguồn thay nhưng index query không cần field mới | Có cần index field mới hay chỉ hiển thị qua lookup? |

**Hot update** có thể tốn chi phí hơn dự kiến: nếu một document vector được cập nhật rất thường xuyên, công việc duy trì cấu trúc ANN có thể cạnh tranh CPU với truy vấn tìm kiếm. Nên hạn chế cập nhật embedding khi **nội dung thực sự thay đổi**, hoặc tách các field trạng thái biến động nhanh khỏi document vector nếu quy tắc đồng bộ cho phép.

### 7.1. Idempotency và thứ tự sự kiện cập nhật

Một job tạo embedding có thể hoàn thành không theo thứ tự:

```text
Version 10: mô tả sản phẩm cũ -> embedding A
Version 11: mô tả sản phẩm mới -> embedding B

Job B hoàn thành trước, đã ghi vector B.
Job A hoàn thành sau và ghi đè vector A.
Kết quả: title mới nhưng embedding cũ.
```

Không nên chỉ dùng `HSET embedding ...` từ worker bất đồng bộ mà không có version. Cần quy ước **embedding_version**, **source_content_hash** hoặc **document_version**, và một bước ghi có điều kiện nếu phải bảo đảm vector khớp nội dung mới nhất.

Vì một pipeline thường trải qua nguồn ngoài Redis, tạo embedding, rồi cập nhật index, **transaction Redis đơn thuần không bao phủ toàn bộ các giai đoạn bên ngoài**.

## 8. Thay schema hoặc đổi model: tạo index mới và chuyển alias

Đổi `DIM`, `TYPE`, `DISTANCE_METRIC`, thuật toán FLAT/HNSW hoặc cách tokenize có thể làm thay đổi ý nghĩa của cả index. Thay model embedding thường còn đòi hỏi **sinh lại toàn bộ vector**; chỉ đổi schema mà tái sử dụng vector cũ không tạo ra không gian ngữ nghĩa mới.

Một cách triển khai ít rủi ro hơn là **version hóa index**:

```text
idx:product:v1   -> đang phục vụ
idx:product:v2   -> đang xây/kiểm thử

Alias ổn định:
product:search:active -> idx:product:v1
                       -> idx:product:v2 khi được nghiệm thu
```

### 8.1. Tạo alias phục vụ truy vấn

```bash
redis-cli FT.ALIASADD product:search:active idx:product:v1
redis-cli FT.SEARCH product:search:active '@category:{audio}' LIMIT 0 10
```

Alias là tên logic được ứng dụng dùng để tìm kiếm. Nếu alias đã tồn tại, `FT.ALIASADD` không phải cách tự ghi đè; cần quản lý vòng đời alias theo quy tắc của bản Redis đang dùng.

### 8.2. Xây `v2` song song

Trong lab, để minh họa thay trọng số của title mà **chưa đổi embedding DIM/model**, có thể tạo index mới đọc **cùng tập key nguồn**:

```bash
redis-cli FT.CREATE idx:product:v2 \
  ON HASH \
  PREFIX 1 'demo:search:product:' \
  SCHEMA \
    title TEXT WEIGHT 1.0 \
    category TAG \
    price NUMERIC SORTABLE \
    embedding VECTOR HNSW 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
```

Trong thời gian hai index tồn tại, Redis có thể phải duy trì **hai bộ cấu trúc index** trên cùng document. Bộ nhớ Search và chi phí update có thể tăng; đừng dựng index thứ hai trên môi trường gần hết RAM mà chưa tính toán headroom.

Nếu đổi **model embedding hoặc số chiều**, một chiến lược an toàn hơn có thể là thêm field vector version mới (`embedding_v2`), hoặc tạo một tập key/namespace mới, xây lại v2 đầy đủ rồi mới chuyển alias. **Không thể suy ra phép reindex tự tạo embedding mới** từ văn bản; công việc đó thuộc embedding pipeline.

### 8.3. Kiểm thử trước cutover

Chỉ chuyển khi đáp ứng những điều kiện đã định nghĩa:

- Coverage/indexing hoàn tất theo phiên bản và phạm vi dữ liệu.
- Số lỗi index hóa hoặc document thiếu nằm trong ngưỡng.
- Chất lượng text/vector/hybrid của v2 đạt mức so với baseline v1.
- p95/p99 query latency và thời gian index update đạt SLA.
- Memory/CPU/replica lag nằm trong ngân sách, kể cả khi v1 và v2 cùng tồn tại.
- Có thao tác rollback rõ ràng và giới hạn thời gian giữ v1.

### 8.4. Chuyển alias và rollback

```bash
redis-cli FT.ALIASUPDATE product:search:active idx:product:v2
redis-cli FT.SEARCH product:search:active '@category:{audio}' LIMIT 0 10
```

`FT.ALIASUPDATE` thay đích alias bằng một lệnh quản trị. Đây là cách giảm thay đổi phía API (chỉ truy vấn alias), nhưng không tự là một giao dịch phát hành ứng dụng xuyên hệ thống; các request đã bắt đầu trước thời điểm chuyển có thể có hành vi theo index cũ/tùy cơ chế thực thi.

Nếu phát hiện vấn đề:

```bash
redis-cli FT.ALIASUPDATE product:search:active idx:product:v1
```

Rollback alias chỉ an toàn nếu **v1 vẫn còn khả dụng** và dữ liệu/embedding tương thích với v1. Khi đã xóa index v1 hoặc bỏ field vector cũ, thao tác alias không thể tự khôi phục tính đúng đắn.

### 8.5. Gỡ index cũ, tránh xóa document nguồn

Sau thời gian quan sát và khi không còn cần rollback:

```bash
redis-cli FT.DROPINDEX idx:product:v1
```

**Không thêm `DD` vào lệnh trên nếu muốn giữ các Hash/JSON nguồn.** Trên các phiên bản Search hỗ trợ, `FT.DROPINDEX index DD` là thao tác **xóa cả document được index**, có thể phá dữ liệu đang được index khác dùng chung hoặc làm mất nguồn phục vụ ứng dụng. Đây là thao tác phá hủy dữ liệu, cần kiểm soát độc lập.

Không dọn index cũ cho đến khi xác định:

1. Alias đã trỏ tới index mới và không còn client dùng tên index cũ.
2. Khả năng rollback đã được thay bằng kế hoạch phục hồi khác hoặc hết thời gian giữ.
3. Không có workload đang cần document/index cũ.
4. Bộ nhớ thực tế sẽ được giải phóng theo kỳ vọng sau khi drop và quá trình allocator xử lý.

## 9. Chất lượng kết quả văn bản: đúng từ chưa chắc đúng ý

Search văn bản có thể dùng tokenization, stemming, stopwords, field weight và các quy tắc scoring khác nhau theo phiên bản/cấu hình. Ví dụ cùng truy vấn **“tai nghe chống ồn”** nhưng nội dung sản phẩm có thể viết:

- “Tai nghe khử tiếng ồn”
- “Headphone ANC”
- “Tai nghe không dây”
- “Ốp tai chống ồn cho công trường”

Không thể đánh giá chất lượng chỉ bằng “lệnh có trả kết quả hay không”. Cần định nghĩa thế nào là **phù hợp** với ý định người dùng.

### 9.1. Các nguồn lỗi relevance phổ biến

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm được tên sản phẩm có dấu | Analyzer/tokenization hoặc quy tắc chuẩn hóa khác mong đợi | Kiểm thử có dấu/không dấu, Unicode NFC |
| Tìm tên hãng trả kết quả không liên quan | Trọng số field và ranking không phù hợp | So sánh query theo title/brand/tag |
| Từ đồng nghĩa không match | Không có synonyms hoặc pipeline tiền xử lý | Thiết kế mở rộng truy vấn có kiểm soát |
| Kết quả sai tenant | Thiếu filter hoặc field tenant chưa được index đúng | Bảo đảm kiểm tra quyền ở backend, không chỉ Search filter |
| Document mới không xuất hiện | Index chưa xong, field thiếu hoặc nguồn chưa cập nhật | FT.INFO, key lookup, indexing errors |
| Bản ghi cũ vẫn xuất hiện | TTL/delete/update chưa được phản ánh hoặc cache API còn cũ | Kiểm tra nguồn, index và cache |
| Có keyword nhưng kết quả không hữu ích | Lexical match không hiểu ngữ nghĩa | Cân nhắc semantic search/hybrid hoặc reranking |

Với tiếng Việt, nên có **bộ truy vấn đại diện** gồm từ ghép, tên riêng, lỗi chính tả, từ vay mượn, không dấu/có dấu và biến thể miền nghiệp vụ. Không giả định mọi khả năng tách từ hoặc normalize đều được Redis Search hỗ trợ như nhau qua các bản phát hành.

### 9.2. Tìm kiếm đúng không đồng nghĩa đủ điều kiện nghiệp vụ

Một sản phẩm có thể hợp ngữ nghĩa nhưng hết hàng, bị ẩn hoặc không được phép hiển thị cho người dùng. Xếp hạng relevance và **lọc quyền/trạng thái** là hai lớp riêng:

```text
Tìm ứng viên (keyword/vector/hybrid)
      -> lọc điều kiện nghiệp vụ và phân quyền
      -> sắp xếp/rerank theo mục tiêu
      -> trả danh sách phù hợp
```

Nếu lọc sau khi chỉ lấy một top-k rất nhỏ, danh sách cuối có thể thiếu kết quả dù index còn nhiều document hợp lệ. Nên đẩy filter an toàn vào truy vấn khi có thể và đo chất lượng **sau toàn bộ pipeline**, không chỉ đầu ra ANN.

## 10. Chất lượng vector: embedding, khoảng cách và ANN

Một embedding là dãy số được model tạo từ văn bản, hình ảnh hoặc dữ liệu khác. Ví dụ:

```text
Sản phẩm A -> [ 0.12, -0.25, 0.31, ... ]
Sản phẩm B -> [ 0.14, -0.21, 0.34, ... ]
Query      -> [ 0.13, -0.20, 0.33, ... ]
```

Để tìm kết quả đúng ý nghĩa, cần **cùng không gian embedding** và cùng quy trình xử lý:

- Cùng model hoặc các model đã được thiết kế tương thích.
- Cùng số chiều `DIM`.
- Cùng thứ tự phần tử và định dạng số nhị phân.
- Quy tắc chuẩn hóa/phép đo tương thích với model.
- Version embedding rõ ràng khi thay model.
- Phân biệt văn bản mà model được huấn luyện để biểu diễn với metadata có ý nghĩa nghiệp vụ.

**Hai vector cùng chiều không có nghĩa có thể so sánh ngữ nghĩa khi đến từ hai model khác nhau.**

### 10.1. Ba độ đo phổ biến

| Metric | Diễn giải khái quát | Lưu ý |
| --- | --- | --- |
| `L2` | Khoảng cách Euclid trong không gian vector | Bị ảnh hưởng bởi độ lớn vector |
| `COSINE` | Dựa trên góc/tương đồng hướng vector | Quy tắc normalize nên phù hợp model; tránh vector 0 không hợp lệ |
| `IP` | Tích vô hướng (inner product) | Có thể nhạy với chuẩn độ lớn của vector |

**Distance nhỏ hơn** thường được ưu tiên khi Redis trả một field khoảng cách trong truy vấn KNN, nhưng cách tính và chiều diễn giải phụ thuộc metric. Đừng trộn trực tiếp **score text**, **cosine distance**, **L2 distance** và **business score** như thể chúng cùng đơn vị.

### 10.2. FLAT và HNSW: đúng top-k và gần đúng top-k

- **FLAT**: thường quét/so sánh vector trong tập ứng viên tương ứng để trả những lân cận gần nhất theo metric; ít phức tạp index hơn nhưng truy vấn có thể tốn CPU khi số vector lớn.
- **HNSW**: xây đồ thị lân cận đa tầng để tìm **approximate nearest neighbors**, đánh đổi thêm bộ nhớ/thời gian xây index lấy truy vấn nhanh hơn trên tập lớn.
- Với cùng query, HNSW có thể **không tìm đủ những láng giềng chính xác nhất**. Truy vấn có vẻ nhanh không đồng nghĩa Recall@k đạt yêu cầu.

Khi đọc tài liệu bản Redis đang triển khai, hãy kiểm tra các tham số HNSW như **`M`**, **`EF_CONSTRUCTION`**, **`EF_RUNTIME`** và cách chúng ảnh hưởng graph, thời gian build, RAM, recall và latency. Không sao chép một bộ tham số “tối ưu” cho mọi dữ liệu.

### 10.3. Các đánh đổi quan trọng của HNSW

| Thay đổi | Tác động có thể xảy ra | Cần đo |
| --- | --- | --- |
| Tăng `M` | Nhiều kết nối đồ thị hơn, thường tăng RAM và khả năng tìm lân cận | Memory/vector, build time, recall |
| Tăng `EF_CONSTRUCTION` | Tăng công việc khi xây đồ thị, có thể cải thiện chất lượng cấu trúc | Thời gian/CPU build và recall |
| Tăng `EF_RUNTIME` | Quét nhiều ứng viên hơn khi query, thường tăng recall và latency | Recall@k vs p95/p99 |
| Tăng `K` | Trả nhiều láng giềng hơn | Response, CPU, rerank cost |
| Tăng `DIM` | Mỗi vector có nhiều giá trị số hơn | RAM, network, CPU và chất lượng thật |
| Chuyển FLAT → HNSW | Có thể giảm latency query lớn nhưng thêm graph overhead | TCO và chất lượng sau filter |

Độ lớn của mỗi tác động phụ thuộc dữ liệu. Dataset 10.000 vector và dataset 20 triệu vector có quyết định kiến trúc khác nhau.

## 11. Truy vấn hybrid: lọc thuộc tính và tìm vector gần nhất

Một hệ thống thương mại thường cần truy vấn:

> Tìm ba sản phẩm gần nhất về ý nghĩa so với câu hỏi, **nhưng chỉ trong category=audio và còn khả dụng**.

Đây là **hybrid retrieval**: kết hợp điều kiện structured/lexical với KNN. Redis Search hỗ trợ dạng truy vấn vector KNN theo dialect thích hợp của phiên bản.

Mẫu khái niệm:

```text
FT.SEARCH idx:product:v1
  '(@category:{audio})=>[KNN 3 @embedding $q AS vector_distance]'
  PARAMS 2 q <raw-FLOAT32-vector-bytes>
  SORTBY vector_distance ASC
  DIALECT 2
```

Dòng trên là **mẫu giải thích giao thức, không thể copy thẳng vào shell**: `<raw-FLOAT32-vector-bytes>` phải được client truyền thành **blob nhị phân** có đúng số chiều, đúng kiểu và đúng byte order. Việc truyền chuỗi `"[0.1,0.2,...]"` vào field được khai báo binary FLOAT32 không tự trở thành vector hợp lệ.

Ví dụ lab ở mục 5 chỉ ghi field văn bản, **chưa nạp blob embedding**; phải nạp vector tương thích trước khi mong KNN trả kết quả.

### 11.1. Filter trước hay sau khi tìm KNN?

Có hai ý tưởng thiết kế:

1. **Lọc trong truy vấn Search** theo category/tenant/status có thể giúp engine giới hạn tập ứng viên tùy cách tối ưu hóa.
2. **Lấy KNN toàn bộ rồi lọc ở Java** đơn giản về ý tưởng, nhưng có thể thiếu kết quả hợp lệ: nếu top-3 toàn bộ đều thuộc category khác, Java trả rỗng dù có rất nhiều sản phẩm audio ở rank kế tiếp.

Hiệu quả thực tế của query hybrid còn phụ thuộc engine, độ chọn lọc của filter, kiểu vector index và chiến lược truy vấn. Khi filter rất chọn lọc hoặc chỉ có rất ít document hợp lệ, đừng mặc định HNSW luôn nhanh/đủ recall như trên tập đầy đủ.

### 11.2. Kết hợp điểm text và vector phải có quy tắc

Một kết quả có thể có:

```text
textScore = 7.3
vectorDistance = 0.18
businessBoost = 1.2
```

Không nên cộng trực tiếp ba số nếu không định nghĩa chúng cùng ý nghĩa và thang đo. Những cách kết hợp phổ biến:

- Dùng **hard filter** cho quyền/trạng thái, rồi vector KNN trong tập hợp lệ.
- Truy vấn lexical và vector riêng, rồi kết hợp thứ tự bằng **rank fusion** (ví dụ Reciprocal Rank Fusion).
- Chuẩn hóa score khi có cơ sở thống kê và dùng weighted combination.
- Dùng reranker chuyên biệt cho top ứng viên, có giới hạn latency/chi phí.

Phải đo chất lượng trên bộ truy vấn thật; một công thức nhìn hợp lý trên một câu hỏi có thể giảm chất lượng cho những câu hỏi khác.

## 12. Chất lượng kết quả được đo bằng gì?

### 12.1. Tạo tập đánh giá có nhãn

Một bộ evaluation nên gồm:

- Câu hỏi/ngữ cảnh thật, có độ dài, ngôn ngữ và ý định đa dạng.
- ID document được xem là đúng hoặc mức độ phù hợp theo thang điểm.
- Trường hợp **không có đáp án hợp lệ**, dữ liệu cũ, từ đồng nghĩa, lỗi chính tả.
- Trường hợp có filter, tenant, tình trạng hết hàng hoặc quyền truy cập.
- Truy vấn khó: long-tail, hai sản phẩm gần nghĩa nhưng khác mục đích.
- Version của corpus và embedding model để đo có thể tái lập.

Không chỉ chọn vài ví dụ mà index mới vốn làm tốt. Cần tách tập phát triển/thử nghiệm khỏi tập nghiệm thu để tránh tối ưu quá mức theo một bộ câu hỏi.

### 12.2. Các metric chính

| Metric | Câu hỏi trả lời | Giới hạn |
| --- | --- | --- |
| **Precision@k** | Trong k kết quả đầu, bao nhiêu là đúng? | Không cho biết còn bao nhiêu kết quả đúng bị bỏ sót |
| **Recall@k** | Trong các đáp án đúng, top-k tìm được bao nhiêu? | Cần có nhãn đúng tương đối đầy đủ |
| **MRR** | Đáp án đúng đầu tiên xuất hiện sớm đến đâu? | Hợp với bài toán một câu trả lời chính |
| **nDCG@k** | Các kết quả có mức độ phù hợp khác nhau được xếp thứ tự tốt không? | Cần nhãn relevance có cấp độ |
| **ANN Recall@k** | Top-k gần nhất ANN tìm được bao nhiêu so với exact KNN? | Đo chất lượng thuật toán ANN, không phải chất lượng ngữ nghĩa |
| **p50/p95/p99 latency** | Query mất bao lâu trong thực tế? | Không đánh giá độ phù hợp |
| **Coverage / freshness** | Bao nhiêu document hợp lệ đã được index và còn mới? | Không thay thế đánh giá ranking |
| **CTR/conversion/deflection** | Người dùng có đạt mục tiêu sản phẩm không? | Bị ảnh hưởng bởi UI, giá, nguồn traffic và nhiều yếu tố khác |

### 12.3. Phân biệt ANN recall với business recall

Có hai câu hỏi khác nhau:

- **ANN Recall@10**: HNSW có tìm đúng 10 vector gần nhất so với FLAT/exact KNN trên **cùng embedding, corpus và metric** hay không?
- **Business Recall@10**: 10 kết quả có chứa tài liệu người dùng thực sự cần hay không?

Nếu embedding model kém, HNSW có thể có **ANN recall gần 100%** nhưng business relevance vẫn thấp. Tăng `EF_RUNTIME` không sửa được mô hình embedding sai mục tiêu.

### 12.4. Một ví dụ tính Precision và Recall

Giả sử truy vấn có **5 document được gán nhãn phù hợp**, top-3 trả về:

```text
Top-3: [A, B, C]
Relevant: {A, C, D, E, F}
```

Trong top-3 có 2 document đúng:

\[
\mathrm{Precision@3} = \frac{2}{3} \approx 0.667
\]

\[
\mathrm{Recall@3} = \frac{2}{5} = 0.4
\]

Một truy vấn đạt 0.667 precision không có nghĩa tìm đủ đáp án. Khi thay index, nên xét cả chất lượng, độ trễ, bộ nhớ và điều kiện nghiệp vụ.

## 13. Ước lượng bộ nhớ vector trước khi chọn index

Giả sử mỗi vector có:

- `N`: số document chứa vector.
- `D`: số chiều embedding.
- `B`: số byte trên một chiều theo `TYPE`; ví dụ `FLOAT32` có 4 byte.
- `O`: overhead cấu trúc index, allocator và metadata.
- `S`: bộ nhớ lưu document nguồn, gồm vector blob/JSON và các field khác.

Một ước lượng **tối thiểu cho phần payload vector thô**:

\[
\mathrm{VectorRawBytes} = N \times D \times B
\]

Đây **không phải** công thức tính tổng RAM Redis, bởi HNSW có graph và metadata, document nguồn cũng chiếm RAM, và một số cấu trúc/buffer khác có thể hiện diện.

### 13.1. Ví dụ: 1 triệu vector, 1.536 chiều, FLOAT32

\[
1{,}000{,}000 \times 1{,}536 \times 4
= 6{,}144{,}000{,}000\ \text{byte}
\]

Tương đương khoảng **6,144 GB** (hệ thập phân), hay **5,72 GiB** (hệ nhị phân) **chỉ riêng payload vector**.

Tổng chi phí có thể bao gồm:

- Vector lưu ở **document nguồn**.
- Vector/index data mà Search cần duy trì, tùy engine và kiểu index.
- Graph HNSW, danh sách neighbor, doc-ID mapping, allocator overhead.
- Index `TEXT`/`TAG`/`NUMERIC` và `SORTABLE`.
- Key metadata, các field khác của Hash/JSON.
- Bộ nhớ dùng cho truy vấn đồng thời, buffers, client output.
- RDB/AOF, replica và bộ nhớ dự trữ để rebuild.

Vì vậy không thể kết luận “6,144 GB là đủ RAM cho 1 triệu vector” hay đơn giản nhân đôi mọi thành phần mà không đo bản triển khai.

### 13.2. So sánh số chiều và kiểu dữ liệu

| Cấu hình payload giả định | Byte/vector | Payload cho 1 triệu vector |
| --- | ---: | ---: |
| 384 chiều, FLOAT32 | 1.536 | ~1,536 GB |
| 768 chiều, FLOAT32 | 3.072 | ~3,072 GB |
| 1.536 chiều, FLOAT32 | 6.144 | ~6,144 GB |
| 1.536 chiều, FLOAT64 | 12.288 | ~12,288 GB |

Bảng trên chỉ nói về **biểu diễn số học**, chưa tính Search index, nguồn document và overhead. Những kiểu lượng tử hóa nhỏ hơn có thể giảm kích thước nếu phiên bản/engine hỗ trợ, nhưng có thể thay đổi độ chính xác, hiệu năng hoặc yêu cầu model; không tự thay `TYPE` sang dạng nhỏ hơn rồi giả định chất lượng tương đương.

### 13.3. Vì sao vector trong JSON có thể khác Hash blob?

- Hash lưu vector dưới dạng **binary blob** có chiều/kiểu mà schema index diễn giải.
- Redis JSON có thể biểu diễn vector bằng cấu trúc JSON phù hợp với tính năng/version được triển khai.
- Nếu vector lưu trong một **array các số JSON**, chi phí biểu diễn nguồn có thể khác rất nhiều so với raw FLOAT32 bytes.
- Search index có thể duy trì representation riêng để truy vấn, bên cạnh document nguồn.

Do đó hãy đo cùng lúc **`MEMORY USAGE key`** của document và **số liệu RAM của index**, không chỉ nhìn độ dài file embedding lúc sinh ra.

## 14. FLAT, HNSW và phân phối ngân sách tài nguyên

### 14.1. Khi nào cân nhắc FLAT?

FLAT có thể hợp lý khi:

- Tập vector không lớn.
- Yêu cầu kết quả **exact KNN** quan trọng.
- Có filter rất chọn lọc làm số vector cần so sánh nhỏ.
- Muốn baseline chính xác để đo ANN Recall@k của HNSW.
- Không muốn chi phí xây/duy trì đồ thị HNSW.

Tuy vậy, “FLAT ít overhead hơn HNSW” **không** có nghĩa FLAT luôn dùng ít CPU. Với nhiều vector và lưu lượng query cao, phép so sánh toàn bộ có thể gây độ trễ lớn.

### 14.2. Khi nào cân nhắc HNSW?

HNSW đáng cân nhắc khi:

- Corpus có số vector lớn và truy vấn KNN diễn ra thường xuyên.
- SLA latency thấp, trong khi approximate retrieval được cho phép.
- Có đủ RAM cho đồ thị và vùng dự trữ.
- Có quy trình tune/đo Recall@k thay vì chỉ tối ưu tốc độ.
- Chi phí build và các lần cập nhật vector phù hợp với workload.

Một bộ tham số chỉ có nghĩa sau khi được đo trên đúng phân phối vector. Dữ liệu tập trung theo nhiều cụm, nhiều duplicate gần nhau hoặc filter chọn lọc mạnh có thể làm hiệu quả ANN khác benchmark tổng quát.

### 14.3. Benchmark phải cân đối chất lượng với tài nguyên

Có thể lập bảng so sánh:

| Phương án | Recall@10 so với exact | p95 query | Memory/index | Build time |
| --- | --- | --- | --- | --- |
| FLAT baseline | Theo định nghĩa ~100% trên cùng tập/metric | Đo thật | Đo thật | Đo thật |
| HNSW cấu hình A | Đo thật | Đo thật | Đo thật | Đo thật |
| HNSW cấu hình B | Đo thật | Đo thật | Đo thật | Đo thật |

Không tự điền con số latency/recall không có dữ liệu. Mục tiêu không phải chọn HNSW nhanh nhất tuyệt đối, mà chọn **điểm đánh đổi đáp ứng SLA, chất lượng và ngân sách RAM**.

## 15. Index memory, Redis memory và chi phí rebuild

### 15.1. Quan sát chỉ số index và document

Lệnh gợi ý:

```bash
redis-cli FT.INFO idx:product:v1
redis-cli MEMORY USAGE demo:search:product:1001
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

Dùng các số liệu theo đúng phạm vi:

- `MEMORY USAGE key` ước lượng RAM cho **key nguồn** được hỏi.
- `FT.INFO` cung cấp thông tin **index**, gồm các trường memory/statistics tùy phiên bản, ví dụ vector index size và các loại overhead nếu engine xuất.
- `INFO memory` mô tả **instance Redis**, bao gồm nhiều loại dữ liệu/index và overhead khác.
- `SLOWLOG` phản ánh thời gian thực thi lệnh ở server, **không bao gồm toàn bộ RTT mạng và embedding generation ở ứng dụng**.
- `INFO commandstats` cho phép quan sát số lần gọi và thời gian tích lũy theo loại lệnh, không trực tiếp chứng minh chất lượng kết quả.

**Tránh cộng máy móc** mọi trường memory từ `FT.INFO` với `INFO memory` rồi kết luận tổng RAM; một số số liệu có thể là phần con/tập hợp khác nhau. Chỉ cộng khi nắm rõ ranh giới đo lường và định nghĩa từng field.

### 15.2. Build index mới cần headroom lớn hơn steady state

Trong giai đoạn migration, có thể cùng lúc có:

```text
Nguồn document Hash/JSON
 + idx:product:v1
 + idx:product:v2 đang xây
 + CPU/buffer cho backfill
 + ghi cập nhật đồng thời
 + RDB/AOF/replication overhead
 + query traffic thông thường
```

Tài nguyên **cao điểm lúc rebuild** có thể vượt xa nhu cầu của một index sau khi triển khai ổn định. Nếu RAM gần `maxmemory`, index mới dễ gặp memory pressure, eviction hoặc OOM tùy cấu hình.

Quy trình chuẩn bị:

1. Đo memory baseline khi v1 đang phục vụ.
2. Ước lượng index v2 từ thử nghiệm nhỏ đại diện và hệ số tăng trưởng.
3. Dành headroom cho v1+v2, replication, snapshot và query buffers.
4. Giới hạn tốc độ nạp/cập nhật khi cần.
5. Theo dõi CPU, RAM, p99 và lỗi indexing trong lúc build.
6. Có tiêu chí dừng/rollback nếu vượt ngưỡng.

### 15.3. `maxmemory` và eviction không phải “giải pháp cấp RAM” cho index

Redis có thể cấu hình eviction cho key khi thiếu RAM, nhưng việc key bị loại **không phải hành vi mong muốn của mọi ứng dụng Search**. Nếu một document nguồn bị evict, các kết quả tìm kiếm và coverage có thể thay đổi; nhiều engine Search còn có yêu cầu/chính sách riêng về index memory.

Không thiết kế một hệ thống cần trả kết quả đầy đủ dựa trên giả định “đầy RAM Redis sẽ tự dọn index an toàn và không ảnh hưởng kết quả”. Cần một chính sách tài nguyên, retention và rebuild có thể kiểm chứng.

## 16. Redis Cluster, hot index và khả năng phân chia tải

Trong Redis Cluster, các key document được phân phối theo hash slot. Nhưng Search query có thể cần xem nhiều shard/partition rồi tổng hợp kết quả, tùy khả năng **distributed Search** của phiên bản và cách triển khai.

Không thể chỉ suy luận:

> “Cluster có mười primary nên một HNSW index tự dùng một phần mười RAM và một phần mười thời gian.”

Thực tế cần xem:

- Index là global logical view hay index cục bộ theo node/partition.
- Cách engine định tuyến query và **merge top-k** giữa shard.
- Nhu cầu truyền ứng viên và field về coordinator.
- Số document/vector trên mỗi shard và mức độ lệch tải.
- Cost của resharding, failover, rebuild và đồng bộ alias/schema.
- Giới hạn chức năng của Search/Vector trên cấu hình Cluster đang dùng.

### 16.1. Một document lớn vẫn nằm trong một Redis key

Một product document rất lớn hoặc một hot key có hàng nghìn lần update/giây vẫn có thể tạo nghẽn ở node sở hữu key đó. Thêm primary không tự chia nhỏ **một key**.

Nếu corpus lớn, nên cân nhắc phân phối theo tenant/nhóm đối tượng, điều kiện truy vấn xuyên partition và tài nguyên index trên từng node; không gom mọi tenant vào hash tag `{global}` khi không có lý do nghiệp vụ.

### 16.2. Alias/schema phải nhất quán trên toàn topology

Với hệ thống Search được phân phối, thao tác alias và index management cần theo quy trình của **đúng nền tảng/phiên bản**. Trước cutover, phải xác minh index có sẵn và dữ liệu đủ trên các shard liên quan, không chỉ kiểm tra `FT.INFO` trên một địa chỉ rồi giả định toàn bộ Cluster đồng bộ.

### 16.3. Replication và tính mới của kết quả

Replication Redis thường là bất đồng bộ; đọc trên replica có thể trễ so với primary. Nếu ứng dụng ghi document/vector rồi lập tức truy vấn, cần xác định path đọc và yêu cầu read-after-write.

Nếu pipeline embedding chạy chậm, kết quả vector có thể stale **ngay cả khi Redis replica hoàn toàn kịp cập nhật**: đó là độ trễ của **embedding/indexing pipeline**, không phải replica lag. Hai nguyên nhân cần metric tách biệt.

## 17. Java: biểu diễn vector FLOAT32 đúng kiểu

Một trong những lỗi khó phát hiện là truyền vector dưới dạng **chuỗi văn bản** trong khi schema đòi một blob `FLOAT32`. Với `DIM = 4`, cần đúng **4 số 32-bit**, tức **16 byte** nếu không có header khác.

Java có thể chuẩn bị byte array:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorCodec {
    private VectorCodec() {}

    public static byte[] toFloat32LittleEndian(float[] vector,
                                               int expectedDim) {
        if (vector == null || vector.length != expectedDim) {
            throw new IllegalArgumentException("Wrong vector dimension");
        }

        ByteBuffer buffer = ByteBuffer
                .allocate(expectedDim * Float.BYTES)
                .order(ByteOrder.LITTLE_ENDIAN);

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite embedding");
            }
            buffer.putFloat(value);
        }

        return buffer.array();
    }

    public static void main(String[] args) {
        float[] example = {0.5f, -0.25f, 0.1f, 0.75f};
        byte[] blob = toFloat32LittleEndian(example, 4);

        System.out.println("Embedding bytes: " + blob.length); // 16
    }
}
```

Với Redis Search vector `FLOAT32`, cách đóng gói little-endian là một lựa chọn phổ biến theo tài liệu của Search; vẫn cần **đối chiếu yêu cầu byte order thực tế của bản client/engine** trước khi đưa vào production.

### 17.1. Khi ghi blob vào Hash

Một Redis Java client phải dùng API/codec hỗ trợ **binary-safe values**. Nếu sử dụng codec String rồi chuyển byte tùy ý thành Unicode text, dữ liệu có thể bị hỏng.

Quy trình logic:

```text
embedding = model.embed(productText)
validate vector length == DIM
validate every float finite
blob = encode as FLOAT32 bytes

HSET demo:search:product:1001 embedding <binary_blob>

FT.SEARCH idx:product:v1
  '(@category:{audio})=>[KNN 3 @embedding $q AS vector_distance]'
  PARAMS 2 q <binary_query_blob>
  SORTBY vector_distance ASC
  DIALECT 2
```

`<binary_blob>` ở đây là **placeholder mô tả bytes**, không phải chuỗi sẽ gửi nguyên văn qua redis-cli. Với Lettuce hoặc Jedis, chọn API hỗ trợ byte array hoặc codec nhị phân và kiểm tra signature của phiên bản được dùng. Trong một số ứng dụng, service tách pipeline sinh embedding khỏi API tìm kiếm để kiểm soát tải CPU/GPU và độ mới dữ liệu.

### 17.2. Kiểm thử vector contract

Trước khi ghi:

1. Đúng `DIM`, kể cả khi model được thay phiên bản.
2. Đúng `TYPE`: FLOAT32 không phải String biểu diễn số thập phân.
3. Đúng byte order và độ dài blob.
4. Không chứa NaN, infinity; kiểm tra zero-vector khi dùng cosine.
5. Cùng model/preprocessing cho document và query.
6. Có `modelVersion` hoặc metadata liên hệ vector với nội dung nguồn.
7. Không ghi log toàn bộ embedding nếu có rủi ro dữ liệu nhạy cảm.

Một vector không tương thích có thể bị Redis từ chối hoặc làm chất lượng giảm nghiêm trọng; **kết quả query không báo lỗi** không đồng nghĩa embedding có ý nghĩa.

## 18. Lab: kiểm tra index lifecycle và chất lượng có thể quan sát

Lab này chỉ dùng **Search trên Hash + trường văn bản/thuộc tính**, nên không cần sinh vector nhị phân để chạy các lệnh kiểm tra index. Trường VECTOR trong schema được khai báo để minh họa, nhưng những document lab chỉ có TEXT/TAG/NUMERIC.

### Bước 1. Tạo index v1

```bash
redis-cli FT.CREATE idx:product:lab:v1 \
  ON HASH PREFIX 1 'demo:search:lab:' \
  SCHEMA title TEXT category TAG price NUMERIC
```

Nếu index đã tồn tại, dùng namespace lab mới thay vì drop tùy tiện trong môi trường dùng chung.

### Bước 2. Nạp document

```bash
redis-cli HSET demo:search:lab:1 title 'Tai nghe Bluetooth' category audio price 600000
redis-cli HSET demo:search:lab:2 title 'Loa mini' category audio price 400000
redis-cli HSET demo:search:lab:3 title 'Ban phim co' category keyboard price 900000
```

### Bước 3. Kiểm tra metadata và coverage

```bash
redis-cli FT.INFO idx:product:lab:v1
redis-cli FT.SEARCH idx:product:lab:v1 '*' LIMIT 0 10
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{audio}' LIMIT 0 10
```

Kỳ vọng khi index đã xử lý đủ ba document: `num_docs` hoặc chỉ số tương ứng là 3; truy vấn category audio trả **hai document**. Kết quả và format RESP có thể khác theo phiên bản.

### Bước 4. Cập nhật field được index

```bash
redis-cli HSET demo:search:lab:2 category speaker
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{audio}' LIMIT 0 10
redis-cli FT.SEARCH idx:product:lab:v1 '@category:{speaker}' LIMIT 0 10
```

Sau update, document lab 2 phải ra khỏi nhóm audio và xuất hiện ở nhóm speaker theo cơ chế index tương ứng; cần kiểm tra trạng thái nếu môi trường đang có indexing delay.

### Bước 5. Tạo v2 và chuyển alias

```bash
redis-cli FT.CREATE idx:product:lab:v2 \
  ON HASH PREFIX 1 'demo:search:lab:' \
  SCHEMA title TEXT WEIGHT 2.0 category TAG price NUMERIC

redis-cli FT.INFO idx:product:lab:v2
redis-cli FT.ALIASADD demo:product:lab:active idx:product:lab:v1
redis-cli FT.SEARCH demo:product:lab:active '@category:{speaker}' LIMIT 0 10
redis-cli FT.ALIASUPDATE demo:product:lab:active idx:product:lab:v2
redis-cli FT.SEARCH demo:product:lab:active '@category:{speaker}' LIMIT 0 10
```

Trước khi cutover thực tế, chờ index v2 đủ coverage và đạt đánh giá. Trong lab nhỏ, việc chuyển alias minh họa cơ chế. Nếu chạy lại bài nhiều lần, alias/index có thể đã tồn tại; cần dùng namespace lab khác thay vì coi lỗi `Index already exists` là lỗi Redis.

### Bước 6. Gỡ index v1 nhưng giữ document

```bash
redis-cli FT.DROPINDEX idx:product:lab:v1
redis-cli HGETALL demo:search:lab:1
redis-cli FT.SEARCH demo:product:lab:active '*' LIMIT 0 10
```

Kỳ vọng các Hash nguồn vẫn tồn tại, alias trỏ v2 còn query được. **Không thêm `DD`** vào lệnh drop index trong lab nếu muốn giữ nguồn dữ liệu.

### Bước 7. Dọn lab có chủ đích

Chỉ xóa đúng các key và index lab sau khi không còn cần kiểm thử:

```bash
redis-cli FT.ALIASDEL demo:product:lab:active
redis-cli FT.DROPINDEX idx:product:lab:v2
redis-cli UNLINK demo:search:lab:1 demo:search:lab:2 demo:search:lab:3
```

Không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung. Không dọn index khác hoặc sử dụng `FT.DROPINDEX ... DD` khi chưa có quyền phê duyệt xóa dữ liệu.

## 19. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `ERR unknown command 'FT.CREATE'` | Redis thiếu Search capability | Kiểm tra bản triển khai/module và ACL |
| `FT.SEARCH` báo index không tồn tại | Sai tên, alias hoặc index chưa được tạo | Kiểm tra tên index/alias và kế hoạch triển khai |
| Document có key nhưng không tìm thấy | Sai `PREFIX`, `ON HASH/JSON`, field/schema hoặc indexing chưa xong | FT.INFO, đọc nguồn và kiểm tra lỗi index |
| KNN không trả kết quả | Chưa có vector, blob sai chiều/kiểu hoặc filter quá hẹp | Kiểm tra DIM/TYPE, số vector hợp lệ và query |
| Truy vấn tiếng Việt không phù hợp | Analyzer/chuẩn hóa, dữ liệu hoặc embedding chưa đạt | Bộ query có nhãn, thử không dấu/có dấu và rerank |
| HNSW nhanh nhưng top-k sai | ANN approximation hoặc tham số runtime thấp | Đo ANN Recall@k so với FLAT, tune theo SLA |
| Chỉ lọc Java sau top-5 KNN nên trả rỗng | Top-5 bị loại hết, còn kết quả hợp lệ phía sau | Đẩy filter vào query hoặc mở ứng viên có kiểm soát |
| Redis RAM tăng khi tạo v2 | Hai index cùng tồn tại, backfill/buffers | Headroom, theo dõi FT.INFO/memory, rollback đúng cách |
| Memory của key nhỏ nhưng instance lớn | Index/graph, allocator và buffer không nằm trong phép đo một key | Đo cả nguồn lẫn index và instance |
| Một index vector chiếm quá nhiều RAM | DIM cao, N lớn, TYPE rộng, HNSW overhead | Chọn DIM/model, FLAT/HNSW, phân vùng và ngân sách |
| v2 đổi model nhưng dùng lại vector cũ | Embedding không cùng không gian | Sinh vector đúng model và version hóa field |
| `FT.ALIASUPDATE` chạy nhưng chất lượng giảm | Cutover chưa qua evaluation/backfill | Rollback alias khi v1 còn nguyên, kiểm tra gốc lỗi |
| `FT.DROPINDEX ... DD` xóa cả document | Hiểu nhầm `DD` chỉ dọn metadata | Tách quy trình xóa index và dữ liệu, sao lưu và kiểm soát |
| Query p99 tăng khi cập nhật liên tục | Hot key, reindex vector, GC/buffers hoặc node quá tải | Giảm update không cần thiết và đo CPU/memory/query |
| Query trả document không được phép xem | Thiếu filter hoặc kiểm tra quyền | Bảo đảm authorization ở API, index không thay ACL nghiệp vụ |
| Một shard chậm khiến query toàn Cluster chậm | Skew dữ liệu, hot shard, coordinator overhead | Đo theo node/shard và phân phối corpus |
| Dữ liệu embedding cũ sau update văn bản | Pipeline sinh embedding async trễ hoặc ghi ngược version | Theo dõi modelVersion/sourceHash, cập nhật có điều kiện |
| Dùng score vector như score relevance text | Hai đại lượng khác thang đo/ngữ nghĩa | Ranking fusion có quy tắc và đánh giá offline/online |

## 20. Bài tập vận dụng có đáp án

**Câu 1.** Một document Hash có field `title` và `embedding`. Index khai báo chỉ `title TEXT`. Lệnh `FT.SEARCH` vector KNN trên `embedding` có hoạt động không?

**Đáp án:** Không theo schema đó. Muốn KNN, cần index field vector với đúng `VECTOR`, kiểu, chiều và metric, đồng thời dữ liệu nguồn phải có blob hợp lệ.

**Câu 2.** `FT.CREATE` trả thành công trên 1 triệu key đã có. Có thể ngay lập tức coi `num_docs = 1.000.000` không?

**Đáp án:** Không. Cần quan sát trạng thái build/backfill theo phiên bản, nguồn dữ liệu, field hợp lệ và lỗi index hóa; thành công khi tạo index không tự chứng minh đủ coverage.

**Câu 3.** Một query trả kết quả HNSW giống FLAT trên 20 query thử nhưng chất lượng người dùng vẫn thấp. Kết luận gì?

**Đáp án:** HNSW có thể đạt ANN recall tốt cho bộ thử nhỏ, nhưng embedding model, dữ liệu, filter hoặc ranking có thể chưa đáp ứng nhu cầu. Cần bộ relevance có nhãn đa dạng, không chỉ so HNSW với FLAT.

**Câu 4.** 500.000 vector, mỗi vector 768 chiều FLOAT32 cần tối thiểu bao nhiêu byte payload thô?

**Đáp án:**

\[
500{,}000 \times 768 \times 4 = 1{,}536{,}000{,}000\ \text{byte}
\]

Khoảng **1,536 GB** hệ thập phân, chưa tính document nguồn, graph, metadata và các cấu trúc index khác.

**Câu 5.** Tăng `M` của HNSW luôn giúp giảm RAM và latency đúng không?

**Đáp án:** Không. `M` lớn thường tăng graph overhead, có thể cải thiện chất lượng tìm kiếm nhưng làm tăng bộ nhớ và chi phí xây/duy trì. Phải đo recall–latency–RAM trên corpus thật.

**Câu 6.** Service đổi model embedding từ 768 sang 1.536 chiều. Có thể chỉ đổi `DIM` của index rồi dùng lại vector cũ không?

**Đáp án:** Không. Vector có chiều/không gian ngữ nghĩa khác; phải sinh lại embedding đúng model, chuẩn bị schema/index mới và chuyển alias sau khi nghiệm thu.

**Câu 7.** Vì sao không nên dùng `FT.DROPINDEX idx DD` để gỡ index v1 khi v2 cùng index bộ Hash nguồn?

**Đáp án:** `DD` có thể xóa **document nguồn**, ảnh hưởng cả index v2 và ứng dụng. Gỡ index cũ bằng `FT.DROPINDEX idx` không kèm `DD` khi muốn giữ document.

**Câu 8.** Hệ thống dùng `JSON.GET '$'` để đọc toàn bộ tài liệu lớn, dù Search đã tìm đúng ID. Điều gì có thể vẫn tốn kém?

**Đáp án:** Network, JSON serialize/parse, Java heap và GC. Nên trả field projection nhỏ hoặc chỉ đọc các phần thực sự cần hiển thị.

**Câu 9.** Một API chỉ lấy 10 KNN toàn bộ rồi lọc `tenantId` ở Java. Nó có thể bỏ sót document hợp lệ không?

**Đáp án:** Có. Cả 10 kết quả đầu có thể thuộc tenant khác, trong khi các document hợp lệ nằm sau. Cần hard filter theo tenant và kiểm tra quyền, cùng chiến lược truy vấn phù hợp.

**Câu 10.** Redis Cluster có 8 primary thì một key JSON 10 MB có tự chia thành 8 phần không?

**Đáp án:** Không. Một key thuộc một hash slot. Search/index phân tán có những cơ chế riêng tùy triển khai, nhưng không làm một document đơn lẻ tự tách qua nhiều primary.

**Câu 11.** `MEMORY USAGE product:1` trả 2 KB, có thể kết luận Search index của toàn corpus dùng ít RAM không?

**Đáp án:** Không. Đó là phép đo một **key nguồn**, không phải toàn bộ inverted index, vector graph, memory overhead và tập dữ liệu. Cần đối chiếu `FT.INFO`, `INFO memory` và dữ liệu đại diện.

**Câu 12.** Có nên xóa index v1 ngay sau khi chuyển alias sang v2 không?

**Đáp án:** Không mặc định. Nên có khoảng quan sát, kiểm tra request còn dùng tên cũ, chất lượng v2, fallback/rollback và ngân sách RAM. Chỉ drop sau khi đã đạt tiêu chí vận hành.

## 21. Checklist triển khai production

Trước khi đưa Search/Vector vào ứng dụng Java:

1. **Phiên bản và khả năng:** Redis Search và Vector có được hỗ trợ, các lệnh `FT.`/Vector query có đúng dialect và API client không?
2. **Document nguồn:** Hash hay JSON? Có một source of truth và quy trình rebuild hay không?
3. **Schema:** field cần search/filter/sort đã được khai báo; field dư có bị index không cần thiết không?
4. **Embedding contract:** model version, số chiều, loại dữ liệu, byte order, metric và preprocessing thống nhất chưa?
5. **Lifecycle:** có chỉ mục v1/v2, backfill, coverage check, alias cutover, rollback và drop đúng cách không?
6. **Relevance:** có tập truy vấn có nhãn, trường hợp không đáp án, tiếng Việt, multi-tenant và các tiêu chí chất lượng không?
7. **ANN:** đã so HNSW với FLAT/exact trên cùng corpus, query và metric; đạt Recall@k/p95 theo SLA chưa?
8. **Hybrid:** filter quyền/trạng thái chạy đúng và không làm mất kết quả hợp lệ do hậu lọc top-k quá nhỏ?
9. **RAM:** đã tính vector payload, document, inverted index, HNSW graph, allocator, buffers, rebuild headroom?
10. **Durability:** AOF/RDB, replica, backup và khả năng tái dựng index/vector khi có sự cố đã được kiểm chứng?
11. **Cluster:** đã kiểm tra Search phân tán, cách tổng hợp top-k, skew theo shard và alias rollout?
12. **Cập nhật:** job embedding async có chống version cũ ghi đè; document bị xóa/TTL có phản ánh ở index?
13. **Security:** truy vấn có authorization theo tenant/user, metadata nhạy cảm và embedding có được bảo vệ?
14. **Monitoring:** theo dõi `FT.INFO`, `INFO memory`, commandstats, p95/p99, model freshness, indexing failures và chất lượng online?
15. **Quy tắc dừng:** có ngưỡng memory/latency/coverage khiến quá trình build hoặc cutover phải dừng/rollback?

## 22. Ghi nhớ

- **Index là cấu trúc tìm kiếm bổ sung trên document Hash/JSON**, không đồng nghĩa dữ liệu nguồn và không tự miễn phí về RAM.
- **Vòng đời cần quản lý chủ động:** `FT.CREATE` → backfill/kiểm tra → query qua alias → giám sát → dựng phiên bản mới → `FT.ALIASUPDATE` → rollback/retire.
- **`FT.DROPINDEX` không kèm `DD`** khi muốn giữ document; thêm `DD` có thể xóa dữ liệu nguồn và ảnh hưởng index khác.
- **Text relevance, semantic relevance, ANN recall và chất lượng nghiệp vụ là các đại lượng khác nhau.** Đo bằng bộ truy vấn có nhãn và theo dõi kết quả người dùng, không chỉ đo latency.
- **FLAT** hữu ích cho exact baseline hoặc tập nhỏ; **HNSW** đánh đổi graph memory và build/update cost lấy khả năng ANN truy vấn nhanh trên tập lớn.
- **Payload vector thô = số vector × số chiều × số byte mỗi chiều** chỉ là một phần của tổng RAM; còn document, index text/tag/numeric, HNSW, buffers, persistence và replica.
- **Index v1 và v2 tồn tại song song trong migration làm tăng memory và chi phí update**, cần headroom và kiểm soát build.
- **Một document vẫn là một Redis key**; Redis Cluster không tự chia nhỏ một key, còn Search phân tán phải được kiểm tra đúng phiên bản.
- **Embeddings phải cùng model/chiều/kiểu và có version.** Đổi model cần chiến lược sinh lại vector, kiểm tra relevance và cutover an toàn.
- **Bảo mật không kết thúc ở Search filter.** Backend phải áp dụng phân quyền nghiệp vụ, kiểm tra trạng thái và bảo vệ dữ liệu nhạy cảm.

Một hệ thống Redis Search/Vector đáng tin cậy không chỉ trả kết quả nhanh. Nó phải **index đủ và đúng dữ liệu, đưa ra kết quả thực sự hữu ích, chịu được quá trình cập nhật và thay phiên bản**, đồng thời giữ chi phí RAM, CPU và vận hành trong ngân sách đã đo lường.

