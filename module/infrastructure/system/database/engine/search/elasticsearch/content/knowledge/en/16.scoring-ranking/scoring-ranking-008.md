# Ảnh hưởng của thống kê theo shard và dfs_query_then_fetch

## 1. Vì sao cùng một truy vấn có thể xếp hạng khác nhau giữa các shard?

Trong chương **Điểm và xếp hạng** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta đã tìm hiểu `_score`, BM25, boost theo field và tín hiệu nghiệp vụ. Khi index có nhiều primary shard, Elasticsearch phân phối document lên nhiều shard để mở rộng dung lượng và khả năng xử lý. Điều đó tạo ra một vấn đề quan trọng: **mỗi shard có thể nhìn thấy một phân bố term khác nhau**.

Ví dụ, index sản phẩm có hai shard:

- Shard 0 chứa phần lớn sản phẩm tai nghe Bluetooth.
- Shard 1 chỉ chứa một số ít sản phẩm Bluetooth nhưng có nhiều sản phẩm chống ồn.
- Người dùng tìm `"tai nghe bluetooth chống ồn"`.
- Một document rất phù hợp nằm ở shard 1, còn nhiều document chỉ khớp một phần nằm ở shard 0.

Mặc định, khi thực hiện distributed search, mỗi shard có thể tính relevance score dựa trên thống kê cục bộ của shard đó. Coordinator sau đó so sánh và hợp nhất các hit từ nhiều shard. Nếu phân bố term giữa các shard lệch nhau, các score được tính trên những nền thống kê khác nhau và thứ tự toàn cục có thể chưa phản ánh đúng mức liên quan như mong muốn.

Elasticsearch cung cấp search type `dfs_query_then_fetch` (Distributed Frequency Search) để thu thập thống kê term trên các shard tham gia trước khi tính score. Cách này giúp query scoring sử dụng thống kê chung của tập shard trong request.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao shard-local term statistics có thể ảnh hưởng tới BM25 và ranking.
2. Mô tả các giai đoạn của `query_then_fetch` mặc định.
3. Mô tả thêm giai đoạn thu thập thống kê của `dfs_query_then_fetch`.
4. Phân biệt thống kê cục bộ theo shard với thống kê chung trên các shard tham gia tìm kiếm.
5. Nhận biết workload nào có thể hưởng lợi từ DFS và workload nào hầu như không.
6. Thiết kế lab có phân bố term lệch giữa hai shard để so sánh kết quả.
7. Đo độ trễ, score và chất lượng top-k trước khi chọn search type.
8. Tránh dùng DFS như giải pháp thay thế cho mapping, analyzer, routing hoặc thiết kế shard hợp lý.

## 2. Shard trong distributed search

Một index Elasticsearch được chia thành các primary shard. Mỗi primary shard là một Lucene index độc lập, có thể có nhiều segment. Replica shard là bản sao của primary shard để tăng khả năng phục vụ đọc và dự phòng.

Khi tìm kiếm trên index có nhiều shard:

1. Client gửi request đến một node trong cluster.
2. Node nhận request trở thành coordinating node cho request đó.
3. Coordinator xác định các shard cần tham gia và gửi request đến một shard copy phù hợp của từng shard.
4. Các shard thực hiện query trên dữ liệu cục bộ.
5. Coordinator nhận top hits từ các shard và hợp nhất chúng.
6. Giai đoạn fetch lấy nội dung document cần trả về.
7. Coordinator gửi response cuối cùng về client.

```mermaid
flowchart TB
    C["Client"] --> N["Coordinating node"]
    N --> S0["Shard 0 copy"]
    N --> S1["Shard 1 copy"]
    N --> S2["Shard 2 copy"]
    S0 --> R["Merge shard results"]
    S1 --> R
    S2 --> R
    R --> F["Fetch selected documents"]
    F --> C
```

Mỗi shard chỉ có dữ liệu mà nó sở hữu. Nếu shard 0 có 1 triệu document và shard 1 có 10 nghìn document, thống kê term cục bộ của hai shard có thể khác đáng kể.

### 2.1. Shard không phải một phân vùng thống kê đồng nhất

Elasticsearch không tự bảo đảm mọi term xuất hiện với tỷ lệ giống nhau ở mọi shard. Phân bố phụ thuộc:

- Cách document được phân phối.
- Hash của document ID hoặc routing key.
- Custom routing theo tenant, khách hàng hay nhóm dữ liệu.
- Lịch sử ingest và xóa document.
- Số lượng document và đặc điểm nội dung từng shard.
- Các index khác nhau nếu request tìm qua alias hoặc nhiều index.

Một hệ thống dùng routing theo tenant có thể khiến tenant lớn tập trung nhiều dữ liệu vào một shard, trong khi tenant nhỏ nằm ở shard khác. Đây là lựa chọn có thể hợp lý cho locality, nhưng làm thống kê theo shard lệch nhau.

### 2.2. Coordinator không tự tính lại BM25 từ toàn bộ _source

Coordinator nhận các kết quả và score do shard tạo ra rồi hợp nhất. Trong chế độ mặc định, nó không đọc toàn bộ document trên mọi shard để tự tính lại BM25 toàn cục.

Vì vậy, cần hiểu rõ cách search type ảnh hưởng đến thống kê được dùng trước khi query chạy.

## 3. BM25 sử dụng những thống kê nào?

BM25 là similarity mặc định phổ biến cho text field trong Elasticsearch. Điểm của một document đối với term truy vấn phụ thuộc vào nhiều yếu tố:

- **Term frequency (TF):** term xuất hiện bao nhiêu lần trong field của document.
- **Inverse document frequency (IDF):** term hiếm hay phổ biến trong tập document thống kê.
- **Field length normalization:** độ dài field so với độ dài trung bình của field trong tập thống kê.
- **Tham số similarity:** ví dụ `k1` và `b` trong BM25.
- **Boost:** trọng số query hoặc field nếu được khai báo.

Có thể hình dung công thức BM25 cho một term như sau:

\[
score(q,d) \propto IDF(q) \times
\frac{tf(q,d)(k_1+1)}
{tf(q,d)+k_1(1-b+b\frac{|d|}{avgdl})}
\]

Trong đó:

- `tf(q,d)` là tần suất term trong document.
- `|d|` là độ dài field của document.
- `avgdl` là độ dài field trung bình theo thống kê collection.
- `k1` điều chỉnh mức bão hòa của term frequency.
- `b` điều chỉnh ảnh hưởng của độ dài field.
- `IDF(q)` phản ánh độ hiếm của term.

Đây là công thức giải thích trực giác; cách Elasticsearch/Lucene tính điểm cụ thể còn phụ thuộc similarity và các thống kê được cung cấp.

### 3.1. Document frequency và inverse document frequency

Giả sử term `bluetooth` xuất hiện trong:

- 800.000 document của toàn index.
- 700.000 document trên shard 0.
- 100.000 document trên shard 1.

Trên shard 0, term này có thể được xem là rất phổ biến. Trên shard 1, tỷ lệ xuất hiện có thể khác vì shard 1 có ít document hơn hoặc phân bố nội dung khác.

IDF thường giảm khi term xuất hiện trong nhiều document. Vì vậy, cùng một term có thể nhận giá trị IDF khác nhau khi tính từ các tập thống kê khác nhau.

### 3.2. Độ dài field trung bình cũng quan trọng

Nếu document trên shard 0 có mô tả dài hơn nhiều so với shard 1, `avgdl` giữa hai shard có thể khác. BM25 dùng thông tin độ dài field để điều chỉnh score; do đó khác biệt không chỉ nằm ở việc term phổ biến hay hiếm.

Khi shard có dữ liệu không đại diện cho nhau, cả document frequency và thống kê field có thể khiến score cục bộ khác nhau.

### 3.3. Không phải mọi query đều dùng BM25

- `match`, `multi_match` và các full-text query thường sử dụng similarity của text field.
- `term` trên keyword có thể tính score trong query context, nhưng nếu đặt trong filter context thì không dùng score để xếp hạng.
- `bool.filter`, `must_not` và các điều kiện lọc không đóng góp relevance score.
- `constant_score` gán điểm cố định theo cấu hình.
- Vector search và các cơ chế ranking khác có semantics riêng.

DFS hữu ích nhất khi ranking phụ thuộc vào thống kê term của các field được scoring. Nó không đem lại lợi ích đáng kể cho một truy vấn chỉ lọc exact trong filter context.

## 4. query_then_fetch: cách tìm kiếm mặc định

`query_then_fetch` là search type mặc định thường dùng. Có thể gọi rõ:

```http
POST /products/_search?search_type=query_then_fetch
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Nếu không chỉ định `search_type`, Elasticsearch sử dụng chế độ mặc định tương ứng.

### 4.1. Luồng xử lý

```mermaid
sequenceDiagram
    participant Client
    participant Coordinator
    participant Shard0
    participant Shard1
    Client->>Coordinator: Search request
    Coordinator->>Shard0: Query phase
    Coordinator->>Shard1: Query phase
    Shard0-->>Coordinator: Local top hits and scores
    Shard1-->>Coordinator: Local top hits and scores
    Coordinator->>Coordinator: Merge top hits
    Coordinator->>Shard0: Fetch selected documents
    Coordinator->>Shard1: Fetch selected documents
    Shard0-->>Coordinator: Source fields
    Shard1-->>Coordinator: Source fields
    Coordinator-->>Client: Search response
```

Ở query phase, mỗi shard tìm kiếm trong dữ liệu cục bộ và tính score theo thống kê mà shard đó có. Coordinator hợp nhất kết quả dựa trên các score đã nhận.

### 4.2. Ưu điểm

- Ít giai đoạn điều phối hơn DFS.
- Thường có latency thấp hơn.
- Phù hợp với phần lớn workload tìm kiếm thông thường.
- Không cần thu thập thống kê term toàn cục cho mỗi request.
- Là lựa chọn mặc định nên thường có chi phí vận hành dễ dự đoán hơn.

### 4.3. Hạn chế khi thống kê shard lệch nhau

Giả sử shard 0 có nhiều document chứa `bluetooth`, còn shard 1 có rất ít. Score được tính từ thống kê cục bộ có thể khiến hai nhóm document không được so sánh trên cùng một nền thống kê.

Điều đó có thể ảnh hưởng thứ tự hit sau khi coordinator hợp nhất kết quả. Đây không có nghĩa mọi index nhiều shard đều gặp vấn đề; mức ảnh hưởng phụ thuộc dữ liệu, query, mapping và similarity.

## 5. dfs_query_then_fetch: thu thập thống kê chung trước khi tính score

`dfs_query_then_fetch` bổ sung một giai đoạn trước query phase để thu thập thống kê term từ các shard tham gia tìm kiếm.

Ví dụ:

```http
POST /products/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

### 5.1. Luồng xử lý

```mermaid
sequenceDiagram
    participant Client
    participant Coordinator
    participant Shard0
    participant Shard1
    Client->>Coordinator: Search request
    Coordinator->>Shard0: DFS statistics phase
    Coordinator->>Shard1: DFS statistics phase
    Shard0-->>Coordinator: Local term and field statistics
    Shard1-->>Coordinator: Local term and field statistics
    Coordinator->>Coordinator: Combine global statistics
    Coordinator->>Shard0: Query phase with shared statistics
    Coordinator->>Shard1: Query phase with shared statistics
    Shard0-->>Coordinator: Top hits and scores
    Shard1-->>Coordinator: Top hits and scores
    Coordinator->>Coordinator: Merge top hits
    Coordinator->>Shard0: Fetch selected documents
    Coordinator->>Shard1: Fetch selected documents
    Shard0-->>Coordinator: Source fields
    Shard1-->>Coordinator: Source fields
    Coordinator-->>Client: Search response
```

Khác biệt chính là DFS phase trước khi query phase. Các shard cung cấp thống kê liên quan; coordinator kết hợp chúng thành thống kê chung cho request. Query phase sau đó tính score dựa trên thống kê chung này.

### 5.2. Thống kê nào được dùng chung?

DFS thu thập các thông tin thống kê liên quan tới term và field từ các shard tham gia, chẳng hạn document frequency và các thống kê collection mà similarity cần.

Mục tiêu là để các shard tính score trên một nền thống kê thống nhất hơn thay vì mỗi shard chỉ dùng thống kê riêng của mình.

DFS không gom toàn bộ `_source` về coordinator và không chạy lại mọi query trên một bản index duy nhất. Nó thu thập **thống kê phục vụ scoring**, sau đó các shard vẫn thực thi query trên dữ liệu cục bộ.

### 5.3. DFS không đồng nghĩa với một chỉ mục toàn cục duy nhất

Mỗi shard vẫn giữ segment và postings riêng. DFS chỉ cung cấp thống kê chung cho quá trình scoring của search request.

Nó không:

- Di chuyển document giữa shard.
- Cân bằng dung lượng shard.
- Sửa dữ liệu bị ingest sai.
- Đồng nhất analyzer hoặc mapping không tương thích.
- Tạo unique constraint.
- Thay thế routing hoặc shard allocation.
- Bảo đảm ranking phù hợp nghiệp vụ nếu query/boost được thiết kế sai.

## 6. So sánh query_then_fetch và dfs_query_then_fetch

| Tiêu chí | `query_then_fetch` | `dfs_query_then_fetch` |
| --- | --- | --- |
| Search phases | Query, sau đó fetch | DFS statistics, query, sau đó fetch |
| Thống kê dùng để scoring | Chủ yếu thống kê cục bộ của shard | Thống kê chung từ các shard tham gia |
| Khả năng so sánh score giữa shard | Có thể bị ảnh hưởng khi phân bố term lệch | Thường nhất quán hơn về nền thống kê |
| Network/coordination | Ít round trip hơn | Thêm một giai đoạn trao đổi thống kê |
| Latency | Thường thấp hơn | Thường cao hơn |
| CPU/điều phối | Thường thấp hơn | Tốn thêm công việc thu thập/kết hợp thống kê |
| Trường hợp dùng | Phần lớn truy vấn thông thường | Khi shard statistics lệch và ranking cần cải thiện |
| Thay đổi dữ liệu index | Không | Không |

### 6.1. DFS có luôn cho kết quả tốt hơn không?

Không. DFS làm cho thống kê scoring có tính toàn cục hơn trong phạm vi shard tham gia, nhưng điều đó không đồng nghĩa thứ hạng luôn phù hợp hơn với người dùng.

Ví dụ, một term xuất hiện nhiều trên toàn index nhưng rất hiếm trong một nhóm dữ liệu cụ thể. Nếu người dùng chỉ tìm trong nhóm đó, thống kê toàn cục có thể không phản ánh đúng ý định ranking theo nhóm. Khi đó cần cân nhắc thiết kế index, routing, filter, analyzer hoặc ranking theo use case.

### 6.2. DFS có luôn chậm hơn không?

DFS có thêm giai đoạn thu thập thống kê và điều phối. Vì vậy, nó thường có overhead và có thể tăng latency. Mức tăng phụ thuộc số shard, số term, tải cluster, network và kích thước query.

Không nên đưa ra một tỷ lệ chậm cố định. Hãy benchmark trên cluster và dữ liệu thực tế.

## 7. Khi nào shard-local statistics có thể gây lệch ranking?

Một số tình huống dễ tạo ra thống kê cục bộ không đại diện:

### 7.1. Dữ liệu được phân phối lệch

Một shard chứa phần lớn document của một category hoặc một tenant. Các term của category đó phổ biến trên shard này nhưng hiếm trên shard khác.

### 7.2. Custom routing theo tenant

Nếu document của tenant lớn luôn được ghi vào cùng một shard, shard đó có thể chứa từ vựng và phân bố nội dung khác các shard còn lại.

### 7.3. Index có nhiều nhóm dữ liệu khác nhau

Một index chứa cả sản phẩm, tài liệu, ticket hoặc log có thể có thống kê term khác nhau theo shard, nhất là khi ingest được phân phối theo thời gian hoặc nguồn.

Thiết kế index nên cân nhắc việc tách loại document nếu chúng có schema, lifecycle và workload rất khác nhau.

### 7.4. Term hiếm hoặc query dài

Với term hiếm, thay đổi nhỏ trong document frequency có thể ảnh hưởng IDF đáng kể. Query dài chứa nhiều term có thể chịu ảnh hưởng tổng hợp từ nhiều khác biệt thống kê.

### 7.5. Shard nhỏ hoặc tập dữ liệu không đồng đều

Một shard chỉ chứa ít document có thể có thống kê rất khác toàn index. Khi một vài document được thêm/xóa, thống kê cục bộ thay đổi tương đối mạnh.

## 8. Khi nào DFS thường hữu ích?

Có thể cân nhắc `dfs_query_then_fetch` khi:

- Index có nhiều shard với phân bố term khác biệt rõ.
- Custom routing tạo ra nhóm dữ liệu lệch.
- Search cần xếp hạng document từ nhiều shard trên cùng một index.
- Relevance của các kết quả đầu quan trọng và đã quan sát ranking bất thường do local statistics.
- Benchmark cho thấy DFS cải thiện metric ranking đủ để bù latency tăng thêm.

DFS thường không cần thiết khi:

- Index chỉ có một primary shard.
- Các shard có phân bố document và term tương đối đồng đều.
- Truy vấn chủ yếu dùng filter context hoặc constant score.
- Ứng dụng cần latency thấp và không quan sát được vấn đề ranking do shard stats.
- Query được routing chỉ tới một shard.
- Ranking đã được chi phối bởi sort theo field, không phải BM25 score.

Đây là tiêu chí định hướng; quyết định cuối cùng cần đo trên workload thực tế.

## 9. Thiết kế lab hai shard với phân bố dữ liệu lệch

Ta tạo index lab có hai primary shard. Mục tiêu là đặt hai nhóm document vào hai shard khác nhau bằng custom routing, sau đó so sánh hai search type.

Tạo index:

```http
PUT /products-shard-stats-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "group": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      }
    }
  }
}
```

### 9.1. Tìm routing key ánh xạ tới hai shard khác nhau

Routing key được hash để xác định shard. Không nên đoán rằng `route-a` và `route-b` chắc chắn nằm ở hai shard khác nhau.

Kiểm tra:

```http
GET /products-shard-stats-lab/_search_shards?routing=route-a
GET /products-shard-stats-lab/_search_shards?routing=route-b
```

Trong response, tìm trường `shard` của primary shard. Nếu hai routing key cùng ánh xạ một shard, thử các giá trị khác, ví dụ `tenant-red`, `tenant-blue`, `group-01` hoặc `group-02`, cho đến khi tìm được hai key nằm ở hai shard khác nhau.

Ghi lại cặp routing key và shard ID tương ứng. Dùng đúng routing key khi ghi document ở các bước tiếp theo.

### 9.2. Ghi nhóm document thứ nhất

Giả sử `route-a` đã được xác nhận ánh xạ tới shard 0. Ghi các document vào shard đó:

```http
PUT /products-shard-stats-lab/_doc/a-1?routing=route-a
{
  "name": "Tai nghe Bluetooth phổ thông",
  "category": "audio",
  "group": "A",
  "price": 990000
}

PUT /products-shard-stats-lab/_doc/a-2?routing=route-a
{
  "name": "Tai nghe Bluetooth không dây",
  "category": "audio",
  "group": "A",
  "price": 1090000
}

PUT /products-shard-stats-lab/_doc/a-3?routing=route-a
{
  "name": "Tai nghe Bluetooth thể thao",
  "category": "audio",
  "group": "A",
  "price": 1290000
}

PUT /products-shard-stats-lab/_doc/a-4?routing=route-a
{
  "name": "Tai nghe Bluetooth mini",
  "category": "audio",
  "group": "A",
  "price": 890000
}

PUT /products-shard-stats-lab/_doc/a-5?routing=route-a
{
  "name": "Tai nghe Bluetooth chống ồn cơ bản",
  "category": "audio",
  "group": "A",
  "price": 1490000
}
```

Nhóm A có nhiều document chứa term `bluetooth`.

### 9.3. Ghi nhóm document thứ hai

Giả sử `route-b` đã được xác nhận ánh xạ tới shard 1:

```http
PUT /products-shard-stats-lab/_doc/b-1?routing=route-b
{
  "name": "Tai nghe Bluetooth chống ồn chủ động",
  "category": "audio",
  "group": "B",
  "price": 2490000
}

PUT /products-shard-stats-lab/_doc/b-2?routing=route-b
{
  "name": "Tai nghe chống ồn bluetooth cao cấp",
  "category": "audio",
  "group": "B",
  "price": 2190000
}

PUT /products-shard-stats-lab/_doc/b-3?routing=route-b
{
  "name": "Tai nghe chống ồn chuyên nghiệp",
  "category": "audio",
  "group": "B",
  "price": 1990000
}
```

Nhóm B có ít document hơn và phân bố term khác nhóm A.

**Lưu ý:** các document này là dữ liệu lab. Mục đích là tạo phân bố khác nhau để quan sát cơ chế, không phải mô hình dữ liệu sản phẩm chuẩn cho production.

### 9.4. Refresh và kiểm tra shard distribution

Sau khi ghi xong:

```http
POST /products-shard-stats-lab/_refresh
GET /products-shard-stats-lab/_count
GET /_cat/shards/products-shard-stats-lab?v
```

Nếu mọi thao tác thành công, count dự kiến là 8. Dùng routing key đã ghi để xác nhận các document thuộc đúng shard. Không bỏ qua bước kiểm tra này: nếu hai nhóm vô tình cùng nằm một shard thì lab không tạo được tình huống so sánh mong muốn.

## 10. So sánh query_then_fetch và dfs_query_then_fetch

Dùng cùng một query trên toàn index, không thêm routing parameter để cả hai shard đều tham gia.

### 10.1. Query mặc định

```http
POST /products-shard-stats-lab/_search?search_type=query_then_fetch
{
  "size": 10,
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Ghi lại:

- Thứ tự document.
- `_score` của từng hit.
- `_shards.total`, `_shards.successful` và `_shards.failed`.
- `took`.
- Các document từ nhóm A và B xuất hiện trong top hits.

### 10.2. DFS query

```http
POST /products-shard-stats-lab/_search?search_type=dfs_query_then_fetch
{
  "size": 10,
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Ghi lại các trường tương tự. So sánh thứ hạng và score với request trước.

### 10.3. Vì sao không nên khẳng định trước document nào phải đứng đầu?

Score phụ thuộc BM25, analyzer, độ dài field, tần suất term, thống kê collection, phiên bản Lucene và dữ liệu cụ thể. Lab chỉ tạo phân bố lệch để bạn quan sát; không nên gán một thứ tự cố định nếu chưa chạy cluster.

Điều cần xác minh là:

- Query type nào đang dùng local statistics?
- Query type nào thu thập thống kê chung?
- Score và thứ hạng có thay đổi không?
- Thay đổi đó có cải thiện kết quả theo relevance judgment không?
- Latency tăng bao nhiêu?

Nếu hai lần chạy cho thứ hạng giống nhau, điều đó không chứng minh DFS không hoạt động. Dữ liệu nhỏ hoặc các score có khoảng cách lớn có thể khiến thứ tự không đổi dù score đã khác.

## 11. Quan sát Explain API và score

Có thể yêu cầu giải thích score trong Search API:

```http
POST /products-shard-stats-lab/_search?search_type=query_then_fetch
{
  "explain": true,
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Sau đó thử với DFS:

```http
POST /products-shard-stats-lab/_search?search_type=dfs_query_then_fetch
{
  "explain": true,
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Explain response chứa cây giải thích score. Tập trung vào:

- Query con và term được phân tích.
- Term frequency trong document.
- Thống kê term/collection được dùng.
- Thành phần IDF và field length normalization.
- Điểm tổng hợp cuối cùng.

Explain có thể dài và tạo overhead. Chỉ dùng trên tập nhỏ trong lab hoặc khi chẩn đoán document cụ thể.

### 11.1. Explain một document với routing

Nếu cần giải thích một document đã ghi bằng custom routing, truyền đúng routing key:

```http
GET /products-shard-stats-lab/_explain/b-1?routing=route-b
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Nếu routing không đúng, document có thể không được tìm thấy qua thao tác Get/Explain vì request được gửi đến shard khác. Đây là lỗi routing, không phải bằng chứng document đã bị xóa.

### 11.2. Score không phải thước đo tuyệt đối giữa hai search type

DFS có thể thay đổi nền thống kê và do đó thay đổi score. Không nên so sánh một ngưỡng score cố định giữa query_then_fetch và dfs_query_then_fetch như thể chúng cùng một thang đo bất biến.

Hãy so sánh thứ hạng, relevance judgment và metric top-k. Score hữu ích để chẩn đoán nhưng không phải xác suất.

## 12. Tại sao routing có thể làm thay đổi phạm vi thống kê?

Search request có thể truyền routing để chỉ truy vấn shard tương ứng:

```http
POST /products-shard-stats-lab/_search?routing=route-a
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Khi request chỉ tới một routing key, Elasticsearch có thể chỉ truy vấn shard tương ứng. Lúc đó:

- Query_then_fetch dùng thống kê cục bộ của shard đó.
- DFS thu thập thống kê từ các shard tham gia request; nếu chỉ một shard tham gia thì không có thống kê từ shard còn lại để hợp nhất.

Đây là điểm quan trọng: DFS không thể lấy thống kê của toàn bộ index nếu request đã chủ động giới hạn phạm vi shard.

### 12.1. Routing và tenant isolation

Routing có thể giúp truy vấn dữ liệu tenant hiệu quả hơn, nhưng không phải cơ chế authorization. Người dùng không được tự do chọn routing key để truy cập dữ liệu tenant khác.

Backend phải xác định tenant từ identity đã xác thực, xây query/routing tương ứng và áp dụng quyền index phù hợp. Không tin routing parameter do client gửi nếu nó có thể mở rộng phạm vi truy cập.

### 12.2. Có nên bỏ custom routing để DFS hoạt động?

Không. Routing thường được dùng để cải thiện locality, giảm fan-out hoặc bảo đảm quan hệ parent-child. Không thay đổi routing chỉ để dùng DFS.

Hãy cân nhắc mục tiêu của request: nếu tìm kiếm trong một tenant, thống kê của tenant đó có thể là điều mong muốn. Nếu tìm toàn catalog và xếp hạng giữa nhiều nhóm, thống kê chung có thể phù hợp hơn.

## 13. DFS và các index/alias khác nhau

Một Search API request có thể tìm qua alias hoặc nhiều index:

```http
POST /products-2025,products-2026/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

DFS thu thập thống kê từ các shard tham gia request trên các index được chọn. Tuy nhiên, tìm nhiều index có thể tạo ra vấn đề khác:

- Field cùng tên nhưng mapping khác nhau.
- Analyzer khác nhau.
- Similarity khác nhau.
- Dữ liệu có schema hoặc ngữ nghĩa khác nhau.
- Một index chứa loại document không liên quan.

DFS không sửa những khác biệt schema này. Trước khi tìm xuyên nhiều index, cần chuẩn hóa mapping/analyzer hoặc dùng alias chỉ gồm các index tương thích.

## 14. DFS và filter context

Nếu query chỉ gồm filter, score không phải yếu tố xếp hạng chính.

Ví dụ:

```http
POST /products/_search?search_type=query_then_fetch
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2000000
            }
          }
        }
      ]
    }
  }
}
```

Trong filter context, Elasticsearch kiểm tra document có thỏa điều kiện hay không mà không cần BM25 score cho các filter. Chuyển request này sang DFS thường không đem lại lợi ích relevance đáng kể.

Nếu query có cả full-text và filter:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        }
      ]
    }
  }
}
```

Phần `match` có scoring và có thể chịu ảnh hưởng của shard statistics; filter category không đóng góp score.

## 15. Những yếu tố khác có thể gây khác biệt ranking

Không phải mọi thay đổi score giữa shard đều chỉ do search type.

### 15.1. Mapping và analyzer

Nếu field cùng tên có analyzer khác nhau giữa index, term được tạo ra có thể khác. DFS không biến các token khác nhau thành cùng một token.

Kiểm tra:

```http
GET /products/_mapping
POST /products/_analyze
{
  "field": "name",
  "text": "tai nghe bluetooth chống ồn"
}
```

### 15.2. Similarity khác nhau

Một field có thể được cấu hình similarity khác mặc định. Nếu các index hoặc field dùng cấu hình khác nhau, không nên giả định điểm có thể so sánh đơn giản chỉ vì dùng DFS.

### 15.3. Boost và function_score

Boost, `function_score`, decay, rank_feature và các tín hiệu nghiệp vụ có thể ảnh hưởng score mạnh hơn khác biệt thống kê shard.

Khi ranking sai, kiểm tra query và Explain trước khi kết luận cần DFS.

### 15.4. Sort theo field

Nếu request sort theo `price` hoặc `created_at` trước `_score`, score không còn là tiêu chí ưu tiên chính. DFS có thể không làm thứ tự kết quả thay đổi.

### 15.5. Shard allocation và dữ liệu chưa đồng bộ

Replica shard là bản sao dữ liệu của primary. Trong điều kiện cluster bình thường, các shard copy hội tụ về cùng dữ liệu sau replication/refresh. Nếu có sự cố, relocation hoặc trạng thái chưa ổn định, cần kiểm tra shard health và tính đầy đủ của kết quả trước khi phân tích scoring.

## 16. Benchmark hai search type

Không nên chọn DFS chỉ bằng một request. Hãy đo cả relevance lẫn chi phí.

### 16.1. Giữ điều kiện so sánh giống nhau

Khi so sánh, giữ nguyên:

- Cùng index/alias.
- Cùng dữ liệu và trạng thái refresh.
- Cùng query body.
- Cùng routing (hoặc không routing ở cả hai).
- Cùng size, sort và source filtering.
- Cùng số shard tham gia.
- Cùng điều kiện tải và môi trường.

Chỉ thay `search_type` giữa `query_then_fetch` và `dfs_query_then_fetch`.

### 16.2. Thu thập latency và throughput

Ghi lại:

- Client latency p50, p95, p99.
- Elasticsearch `took`.
- Request throughput.
- CPU và heap.
- Search thread pool queue/rejections.
- Số shard thành công/thất bại.
- Kích thước response và thời gian fetch.

`took` không bao gồm toàn bộ network/client overhead. Cần đo ở phía ứng dụng để biết trải nghiệm thực.

### 16.3. Đánh giá ranking

Tạo tập truy vấn với document relevance judgment. So sánh:

- Precision@k.
- Recall@k.
- MRR.
- nDCG@k.
- Tỷ lệ kết quả mong muốn xuất hiện trong top 5 hoặc top 10.

Nếu DFS thay đổi score nhưng không cải thiện metric relevance, overhead có thể không đáng.

### 16.4. Dùng Profile API có mục tiêu

Có thể bật profile cho từng search type để xem query execution:

```http
POST /products-shard-stats-lab/_search?search_type=dfs_query_then_fetch
{
  "profile": true,
  "query": {
    "match": {
      "name": "tai nghe bluetooth chống ồn"
    }
  }
}
```

Profile hữu ích khi chẩn đoán query phase nhưng có overhead. Không dùng profile time như phép đo latency end-to-end và không bật liên tục trên production.

## 17. Cải thiện shard statistics bằng thiết kế dữ liệu

DFS là một lựa chọn ở query time. Một số hệ thống có thể giảm vấn đề ngay từ thiết kế index.

### 17.1. Phân phối dữ liệu cân bằng hơn

Nếu không có yêu cầu locality đặc biệt, dùng phân phối document hợp lý để các shard có số lượng và đặc điểm dữ liệu tương đối đại diện.

### 17.2. Rà soát custom routing

Routing theo tenant giúp truy vấn một tenant chỉ đến một shard, nhưng tenant lớn có thể tạo hot shard và thống kê lệch. Cần cân nhắc:

- Kích thước tenant.
- Số lượng tenant.
- Mức độ truy vấn theo tenant hay toàn hệ thống.
- Tốc độ ingest từng tenant.
- Khả năng chia tenant lớn thành nhiều routing key.
- Chi phí fan-out khi tìm toàn cục.

### 17.3. Tách index theo loại dữ liệu hoặc lifecycle

Nếu index chứa các loại document có vocabulary, retention và workload rất khác nhau, tách index có thể giúp mapping, analyzer, shard size và lifecycle rõ ràng hơn.

Tuy nhiên, nhiều index nhỏ cũng làm tăng overhead cluster. Cần cân nhắc tổng số shard và quy mô dữ liệu.

### 17.4. Không tăng số shard chỉ để sửa score

Thêm shard không tự động làm thống kê chính xác hơn. Nhiều shard nhỏ có thể làm local statistics nhiễu hơn và tăng chi phí điều phối.

Chọn số shard theo dung lượng, throughput, khả năng phục hồi và giới hạn vận hành. DFS chỉ là một công cụ bổ sung khi đã hiểu tác động của phân phối dữ liệu.

## 18. Các API hỗ trợ quan sát

### 18.1. Kiểm tra shard

```http
GET /_cat/shards/products-shard-stats-lab?v
GET /_cluster/health/products-shard-stats-lab?pretty
GET /products-shard-stats-lab/_search_shards
```

Các API giúp xác nhận số shard, trạng thái và shard tham gia search.

### 18.2. Kiểm tra index statistics

```http
GET /products-shard-stats-lab/_stats/docs,search,indexing?level=shards
```

Dùng thống kê theo shard để quan sát document count và các metric có sẵn. Cấu trúc response phụ thuộc phiên bản; hãy kiểm tra tên field cụ thể trước khi viết công cụ phân tích tự động.

### 18.3. Node stats và search thread pool

```http
GET /_nodes/stats/indices/search,thread_pool,jvm?pretty
GET /_cat/thread_pool/search?v
GET /_cat/nodes?v&h=name,cpu,heap.percent,ram.percent
```

Theo dõi queue, rejection, CPU, heap và GC trong thời gian benchmark. DFS có thêm công việc điều phối thống kê, vì vậy cần quan sát cả coordinator lẫn data node.

## 19. Tích hợp search type trong Java và Spring Data Elasticsearch

Search type được truyền như một tùy chọn của Search API. Trong REST, nó xuất hiện trên URL:

```http
POST /products/_search?search_type=dfs_query_then_fetch
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
```

Trong Java, cách cấu hình phụ thuộc phiên bản Elasticsearch Java API Client hoặc Spring Data Elasticsearch. Mã giả:

```java
// Pseudocode: builder/API cụ thể phụ thuộc phiên bản client.
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .searchType(SearchType.DfsQueryThenFetch)
    .query(q -> q
        .match(m -> m
            .field("name")
            .query("tai nghe bluetooth")
        )
    )
);

// Gửi request qua Elasticsearch Java API Client.
```

Đây là mã định hướng, không đảm bảo tên enum hoặc builder giống nhau ở mọi phiên bản. Cần kiểm tra API thực tế trong dependency đang dùng.

### 19.1. Không bật DFS mặc định cho mọi repository

Nên để search type theo use case hoặc cấu hình backend có kiểm soát:

- Search catalog toàn cục có shard statistics lệch và ranking nhạy cảm: có thể thử DFS.
- Lookup theo tenant chỉ routing đến một shard: thường không cần DFS.
- Filter-only query: không có lợi ích relevance rõ ràng.
- Search latency rất thấp: chỉ dùng DFS khi chất lượng ranking tăng đủ bù overhead.

Không cho client tùy ý chuyển search type nếu điều đó có thể tạo thêm tải không kiểm soát.

## 20. Các lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách xử lý |
| --- | --- | --- |
| DFS gom toàn bộ document về coordinator | DFS thu thập thống kê phục vụ scoring | Phân biệt statistics phase với fetch |
| DFS luôn làm kết quả liên quan hơn | Chỉ tạo nền thống kê chung hơn; ranking vẫn phụ thuộc query/dữ liệu | Đánh giá bằng relevance judgment |
| DFS không có chi phí | Có thêm giai đoạn trao đổi thống kê | Benchmark latency và CPU |
| Một index nhiều shard chắc chắn cần DFS | Nếu phân bố tương đối đồng đều, lợi ích có thể nhỏ | Đo trước khi bật |
| Query filter sẽ được cải thiện nhờ DFS | Filter không dùng BM25 score | Dùng query type mặc định cho filter-only |
| Routing không ảnh hưởng DFS | Routing giới hạn shard tham gia và tập thống kê | Dùng đúng routing trong benchmark |
| DFS sửa analyzer khác nhau | DFS không chuẩn hóa token hoặc mapping | Chuẩn hóa mapping/analyzer |
| Tăng shard làm score chính xác hơn | Có thể tăng overhead và làm shard nhỏ hơn | Chọn shard theo workload |
| Score giữa hai search type so sánh tuyệt đối được | Nền thống kê thay đổi nên score scale có thể đổi | So sánh thứ hạng và metric |
| Replica tạo ra thống kê toàn cục | Replica là bản sao của shard, không phải thống kê toàn index | Hiểu rõ primary/replica và shard copy |

## 21. Bài lab và câu hỏi tự kiểm tra

### Bài A — Kiểm tra số shard

Tạo index hai primary shard và xác nhận bằng `_cat/shards`. Dùng `_search_shards?routing=...` để tìm hai routing key nằm ở hai shard khác nhau.

Ghi lại routing key, shard ID và document count của mỗi shard.

### Bài B — Tạo phân bố term lệch

Ghi nhiều document chứa `bluetooth` vào shard thứ nhất và ít document chứa term này vào shard thứ hai. Dùng cùng mapping/analyzer cho cả hai nhóm.

Kiểm tra số document trên từng shard và xác nhận custom routing hoạt động.

### Bài C — So sánh query_then_fetch và DFS

Chạy cùng một full-text query trên toàn index với hai search type. Ghi lại score, thứ tự hit, latency và shard status.

### Bài D — Giải thích một document

Dùng Explain API với một document ở mỗi shard. Xác định các thống kê scoring có thể khác nhau giữa hai chế độ.

### Bài E — Kiểm tra filter-only

Chạy query chỉ gồm term/range trong filter context với hai search type. Quan sát liệu ranking có thay đổi có ý nghĩa không và giải thích vì sao.

### Bài F — Kiểm tra routing

Chạy request với routing giới hạn một shard, sau đó bỏ routing để tìm trên cả hai shard. Giải thích phạm vi thống kê DFS trong từng trường hợp.

### Bài G — Benchmark

| Search type | p50 | p95 | p99 | took trung vị | nDCG@10 | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| query_then_fetch | … | … | … | … | … | … |
| dfs_query_then_fetch | … | … | … | … | … | … |

Điền kết quả thực nghiệm, không dùng số dự đoán. Ghi rõ số document, số shard, routing, phiên bản, query và trạng thái tải cluster.

### Câu hỏi ghi nhớ

1. Vì sao mỗi shard có thể có document frequency khác nhau?
2. BM25 sử dụng IDF và độ dài field như thế nào?
3. query_then_fetch là search type mặc định hay cần cấu hình?
4. Coordinator nhận những gì từ shard trong query phase?
5. DFS phase thu thập thông tin gì?
6. Vì sao DFS có thể làm score nhất quán hơn giữa shard?
7. Vì sao DFS thường có latency cao hơn?
8. Khi index chỉ có một shard, DFS có lợi ích gì?
9. Routing giới hạn shard tham gia ảnh hưởng thống kê DFS ra sao?
10. DFS có giúp filter-only query không?
11. DFS có sửa được mapping/analyzer không tương thích không?
12. Vì sao không nên tăng số shard chỉ để cải thiện BM25 score?
13. Nên so sánh hai search type bằng score hay relevance metric?
14. Explain API và Profile API hỗ trợ chẩn đoán những gì?
15. Khi nào nên chọn query_then_fetch dù shard statistics có khác biệt?
16. Khi nào DFS đáng để benchmark trong production?

**Ghi nhớ:** `query_then_fetch` tính score chủ yếu từ thống kê cục bộ của từng shard rồi coordinator hợp nhất kết quả. `dfs_query_then_fetch` thêm giai đoạn thu thập thống kê term và field từ các shard tham gia, giúp các shard tính score trên nền thống kê chung hơn. DFS có thể cải thiện ranking khi dữ liệu phân bố lệch, nhưng phải trả thêm chi phí điều phối và latency. Hãy dùng nó khi benchmark chứng minh chất lượng top-k tăng đủ để bù chi phí; đồng thời kiểm tra routing, mapping, analyzer và thiết kế shard trước khi quy mọi vấn đề relevance cho local statistics.
