# Tác động của số shard, số replica và phân bố dữ liệu đến hệ thống Elasticsearch

## Mục tiêu bài học

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch được dùng để lập chỉ mục, tìm kiếm toàn văn và phân tích document, đồng thời hỗ trợ Query DSL, relevance scoring, aggregation, vector search và tích hợp Java/Spring Data Elasticsearch. Các tính năng này không hoạt động trên một khối dữ liệu đơn lẻ: Elasticsearch phân tán dữ liệu thành các **shard** và bố trí những bản sao trên các **node** của cluster.

Bài thuộc chương **Kiến trúc phân tán** và trả lời câu hỏi: **số primary shard, số replica và cách phân bố dữ liệu ảnh hưởng thế nào đến hiệu năng, tính sẵn sàng, dung lượng và chi phí vận hành?**

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa index, primary shard, replica shard, node và vùng lỗi (*failure domain*).
- Tính số shard copy và ước lượng dung lượng khi tăng replica.
- Phân tích vì sao **quá ít shard, quá nhiều shard hoặc shard lệch tải** đều có thể làm hệ thống chậm.
- Phân biệt tác dụng của replica đối với **tính sẵn sàng** và **năng lực phục vụ truy vấn**; hiểu vì sao replica không thay thế snapshot.
- Đọc thông tin phân bố shard, nhận biết cluster *green/yellow/red*, phân tích shard chưa được gán.
- Lập kế hoạch kiểm thử, điều chỉnh và thay đổi thiết kế index mà không đưa ra một “con số shard tối ưu” áp dụng cho mọi hệ thống.

> **Ý chính:** Số primary shard quyết định cách dữ liệu được chia thành các đơn vị xử lý; replica tạo thêm bản sao của mỗi primary shard; cách Elasticsearch bố trí những bản sao quyết định khả năng chịu lỗi, sử dụng tài nguyên và mức độ cân bằng tải.

## 1. Các thành phần trong một cluster

Một **cluster** Elasticsearch gồm nhiều **node**. Node có thể đảm nhiệm vai trò lưu trữ và xử lý dữ liệu (*data node*), điều phối cluster (*master-eligible node*), xử lý ingest hoặc phối hợp nhiều vai trò, tùy cấu hình.

Một **index** là tập document cùng mapping và settings. Index được chia thành **primary shard**. Mỗi primary shard là một chỉ mục Lucene độc lập chứa một phần document. Với mỗi primary shard, Elasticsearch có thể duy trì **0, 1 hoặc nhiều replica shard**; replica giữ bản sao dữ liệu của primary tương ứng.

Các khái niệm phải tách rõ:

| Thuật ngữ | Ý nghĩa | Điều dễ nhầm |
|---|---|---|
| Index | Không gian logic chứa document, mapping, settings | Một index không nhất thiết nằm trong một node |
| Primary shard | Phân vùng dữ liệu gốc của index tại cấp Elasticsearch | “Primary” không có nghĩa một node duy nhất chứa tất cả dữ liệu |
| Replica shard | Bản sao của **một** primary shard | Replica không phải bản sao mới chứa **tất cả** document của toàn index, trừ trường hợp index chỉ có một primary |
| Shard copy | Một primary hoặc một replica của cùng shard ID | Nhiều copy tăng lưu trữ, không tăng số document logic |
| Data node | Node có vai trò lưu trữ shard | Một node thường chứa nhiều shard của nhiều index |
| Coordinating node | Node nhận request và điều phối truy vấn, tổng hợp kết quả | Mọi node có thể phối hợp request; không đồng nghĩa luôn lưu shard |
| Allocation / relocation | Gán hoặc di chuyển shard copy giữa node | Việc chuyển shard dùng mạng, I/O và có thể ảnh hưởng hiệu năng |
| Recovery | Khôi phục hoặc sao chép dữ liệu shard về trạng thái sẵn sàng | Thời gian recovery phụ thuộc lượng dữ liệu, mạng, đĩa và tải cụm |

Ví dụ: một index có **3 primary shard** và **1 replica cho mỗi primary**, cluster sẽ phải bố trí tổng cộng **6 shard copy**. Mỗi document thuộc đúng một primary shard; bản sao của document tồn tại trong các replica tương ứng.

### 1.1. Primary, replica và vai trò khi lỗi node

Document được gán đến một primary shard bằng cơ chế **routing**. Khi ghi, primary xử lý thao tác và phối hợp sao chép sang những replica đang tham gia, theo cơ chế replication và kiểm soát trạng thái của Elasticsearch. Khi node giữ primary không khả dụng, hệ thống có thể **promote** một replica đủ điều kiện thành primary mới.

Elasticsearch không được hiểu là thực hiện một transaction ACID duy nhất trải qua tất cả shard của một index. Việc một thao tác ghi được chấp nhận, việc document xuất hiện trong `_search` sau refresh và việc mọi bản sao đang phục vụ được cập nhật là những khái niệm cần phân biệt.

Một replica thường **không được đặt trên cùng node với primary của nó**. Do đó, muốn tất cả replica của index được gán, thông thường cần ít nhất:

```text
số data node khả dụng >= number_of_replicas + 1
```

Điều kiện số node **chỉ là cần, chưa đủ**: việc gán shard còn phụ thuộc dung lượng đĩa, vai trò node, tier, luật allocation, awareness và tình trạng tài nguyên.

## 2. Mô hình định lượng: shard copy, dung lượng và phân bố

Đặt:

- `P`: số **primary shard** của một index.
- `R`: số **replica trên mỗi primary** (`number_of_replicas`).
- `N`: số data node có thể nhận các shard của index.
- `D`: tổng dung lượng dữ liệu đã lập chỉ mục trên các **primary shard** (số đo trên đĩa; khác kích thước JSON gốc).

Khi đó:

```text
Số primary shard      = P
Số replica shard      = P × R
Tổng shard copy       = P × (R + 1)
Dung lượng shard copy ≈ D × (R + 1)
Số shard copy/node TB ≈ P × (R + 1) / N
```

Đây là ước lượng phục vụ thiết kế, **không phải công thức tính chính xác dung lượng vận hành**. Tổng dung lượng thực còn chịu ảnh hưởng của translog, segment merge, metadata, cấu trúc chỉ mục, những document bị đánh dấu xóa, snapshot cache (nếu có) và lượng đĩa dự phòng cho quá trình phục hồi.

### 2.1. Ví dụ dung lượng

Giả sử tổng dữ liệu primary của index là **180 GiB**, được phân chia tương đối đều trên 6 primary shard.

| Số primary `P` | Replica `R` | Tổng copy | Dung lượng shard ước tính | Tổng dữ liệu copy (xấp xỉ) |
|---:|---:|---:|---:|---:|
| 6 | 0 | 6 | 30 GiB | 180 GiB |
| 6 | 1 | 12 | 30 GiB | 360 GiB |
| 6 | 2 | 18 | 30 GiB | 540 GiB |
| 3 | 1 | 6 | 60 GiB | 360 GiB |
| 12 | 1 | 24 | 15 GiB | 360 GiB |

Bảng cho thấy:

1. **Tăng replica** làm tăng số shard copy và dung lượng gần theo hệ số `R + 1`.
2. **Thay số primary** (giả định cùng dữ liệu) thay đổi *kích thước mỗi shard và số đơn vị xử lý*, nhưng không tự nhân đôi dữ liệu logic.
3. Cụm có 360 GiB dữ liệu copy **không thể** được coi là đủ an toàn nếu tổng ổ đĩa cũng đúng 360 GiB: còn chi phí vận hành, disk watermark, merge, rebalancing và phục hồi khi một node lỗi.
4. Mức trung bình 30 GiB/shard không bảo đảm mỗi shard thật đều 30 GiB; khi phân bố lệch, một shard có thể lớn hơn nhiều.

**Không dùng một kích thước shard “chuẩn tuyệt đối”.** Các hướng dẫn vận hành thường lấy *vài chục GiB* làm điểm xuất phát để kiểm thử cho nhiều workload thông thường, nhưng giá trị phù hợp phụ thuộc loại dữ liệu, phần cứng, truy vấn, tốc độ tăng trưởng, khối lượng cập nhật, giới hạn độ trễ và khả năng phục hồi.

### 2.2. Minh họa bố trí 3 primary, 1 replica lên 3 node

Ký hiệu `P0`, `P1`, `P2` là primary shard; `R0`, `R1`, `R2` là replica của từng shard ID.

| Data node | Shard copy được đặt |
|---|---|
| Node A | P0, R2 |
| Node B | P1, R0 |
| Node C | P2, R1 |

```mermaid
flowchart TB
    IDX["Index products: P=3, R=1"] --> S0["Shard ID 0"]
    IDX --> S1["Shard ID 1"]
    IDX --> S2["Shard ID 2"]

    S0 --> P0["Primary P0 - Node A"]
    S0 --> R0["Replica R0 - Node B"]
    S1 --> P1["Primary P1 - Node B"]
    S1 --> R1["Replica R1 - Node C"]
    S2 --> P2["Primary P2 - Node C"]
    S2 --> R2["Replica R2 - Node A"]
```

Đây là một **bố trí hợp lệ mang tính minh họa**, không phải cam kết Elasticsearch sẽ tạo đúng sơ đồ đó. Cluster tự quyết định allocation dựa trên cân bằng tải, dung lượng, chính sách tier/awareness và điều kiện vận hành.

## 3. Tác động của **số primary shard** đến hệ thống

### 3.1. Nếu có quá ít primary shard

Giả sử index chứa dữ liệu lớn nhưng chỉ có **1 primary shard**:

- Toàn bộ document của index được gắn với một shard ID; khó tận dụng **song song giữa các primary shard** để tăng tốc độ indexing trên nhiều data node.
- Một truy vấn vào index chỉ cần làm việc với **một shard group** (chọn primary hoặc replica phù hợp). Thêm data node không tự chia nhỏ tác vụ tìm kiếm trong shard đó.
- Shard ngày càng lớn có thể làm các thao tác **recovery, relocation, snapshot restore hoặc mở rộng index** tốn thời gian và tài nguyên hơn.
- Một shard nóng có thể tập trung quá nhiều I/O, CPU hoặc truy cập cache vào nhóm node chứa primary/replica của shard.

Tuy nhiên, **một primary shard vẫn thường là lựa chọn hợp lý** khi dữ liệu nhỏ, tải không cao và độ phức tạp vận hành cần giữ thấp. Elasticsearch không bắt buộc mọi index phải chia nhiều shard để chạy tốt.

### 3.2. Nếu có quá nhiều primary shard

Giả sử cùng một index nhỏ được chia thành hàng trăm primary shard. Hệ quả có thể là:

- Mỗi shard là một Lucene index riêng, đòi hỏi **metadata, segment structures, cache, file handles và chi phí quản lý**.
- Search phải gửi/điều phối nhiều shard request, gom các kết quả top-k và có thể thực hiện aggregation trên nhiều shard hơn.
- Cụm phải theo dõi thêm shard copy, khiến cluster state, allocation, relocation và recovery phức tạp.
- Shard quá nhỏ có thể kém hiệu quả về mức sử dụng bộ nhớ/đĩa, đặc biệt khi có nhiều index và replica.
- Số task và mức fan-out có thể làm tăng **tail latency (P95/P99)** ngay cả khi thời gian xử lý của từng shard ngắn.

Việc tăng số shard có thể cải thiện indexing hoặc search khi workload trước đó bị giới hạn bởi một số shard quá ít, **nhưng không tạo ra hiệu năng tăng tuyến tính**. Đến một ngưỡng, số shard tăng chủ yếu làm tăng overhead và tranh chấp tài nguyên.

### 3.3. Tác động đến độ trễ search và aggregation

Một truy vấn thông thường tới index cần nhận kết quả từ **một shard copy cho mỗi primary shard group liên quan**. Có thể có nhiều replica để tăng lượng request đồng thời được phân phối, nhưng không có nghĩa một truy vấn luôn được nhân lên cho mọi bản sao.

Với Query DSL tìm kiếm toàn văn:

1. Coordinating node định tuyến request đến các shard copy tham gia.
2. Từng shard thực hiện truy vấn và tạo tập kết quả cục bộ.
3. Coordinating node hợp nhất thứ tự kết quả, sau đó lấy `_source` hoặc field cần thiết.
4. Nếu có aggregation, các kết quả từng shard được hợp nhất theo ngữ nghĩa của aggregation.

Khi có nhiều shard:

- Tăng cơ hội song song nếu **đủ CPU và tài nguyên**, nhưng cũng tăng số request và chi phí gom kết quả.
- Một shard xử lý rất chậm có thể kéo dài thời gian hoàn thành toàn bộ request; đây là nguyên nhân phổ biến của độ trễ đuôi.
- Một số phép aggregation như `terms` có bước tổng hợp từng shard và có thể cần chú ý **độ chính xác**, `shard_size`, số bucket và mức sử dụng bộ nhớ.
- Với BM25, thống kê term thường tính trong từng shard; trên các shard nhỏ hoặc phân bố term rất khác nhau, điểm liên quan có thể biến thiên. Chế độ `dfs_query_then_fetch` có thể gom thống kê toàn cục hơn trong một số trường hợp, nhưng phải đánh đổi thêm round-trip và độ trễ.

**Ví dụ:** tìm kiếm “laptop học lập trình” trên 8 primary shard có thể chạy song song tại nhiều node. Nhưng nếu shard 7 phải duyệt một lượng document hoặc xử lý aggregation nặng hơn các shard còn lại, toàn bộ request có thể phải chờ shard 7.

### 3.4. Tác động đến indexing

Mỗi thao tác ghi phải được định tuyến đến primary shard chịu trách nhiệm rồi sao chép theo chính sách replica. Với nhiều primary shard phân bố tốt, các thao tác ghi độc lập có thể trải qua nhiều node hơn và tận dụng thêm tài nguyên.

Tuy nhiên, throughput còn phụ thuộc:

- Analyzer và độ phức tạp mapping, ví dụ nhiều trường `text`, `keyword`, vector và nested document.
- Kích thước mỗi document, tốc độ refresh, merge, translog và tốc độ đĩa.
- Số replica cần duy trì, thông số Bulk, số request đồng thời.
- Hạn chế CPU, bộ nhớ, hàng đợi và mạng.
- **Phân bố key/routing**: shard nóng có thể khiến hệ thống nghẽn dù số primary shard lớn.

Đối với vector search, mỗi shard/segment còn có cấu trúc vector index; số shard và cách chia dữ liệu có thể ảnh hưởng đến độ trễ, bộ nhớ, fan-out và chất lượng truy hồi gần đúng. Không suy ra “càng nhiều shard càng tăng recall” hoặc “càng nhiều shard càng nhanh”.

## 4. Tác động của **số replica shard**

Số replica là **số bản sao của mỗi primary shard**, được cấu hình bằng `index.number_of_replicas`. Giá trị phổ biến trong ví dụ là 0, 1 hoặc 2; lựa chọn thực tế phải đáp ứng yêu cầu chịu lỗi và tải đọc.

### 4.1. Replica giúp hệ thống chống lỗi node như thế nào?

Với 3 primary và 1 replica trong sơ đồ mục 2:

- Nếu Node A không khả dụng, `P0` và `R2` trên node A bị mất kết nối tạm thời.
- `R0` trên Node B có thể trở thành primary cho shard ID 0 sau khi cluster nhận diện lỗi và điều phối promotion.
- `P2` trên Node C vẫn tồn tại; cluster có thể bố trí lại replica ID 2 khi có tài nguyên và điều kiện allocation phù hợp.
- Trong thời gian xử lý, cluster có thể có trạng thái `yellow` (thiếu replica) hoặc gặp lỗi truy vấn tạm thời; còn khả năng hoạt động của toàn cluster cũng phụ thuộc **quorum master-eligible node**, shard availability và tải hạ tầng.

Đây là **khả năng phục hồi khi mất node**, không phải bảo đảm mọi request luôn không bị gián đoạn và không mất dữ liệu trong mọi kịch bản. Hệ thống thực cần có giám sát, cấu hình khả dụng và thử nghiệm lỗi định kỳ.

| Replica `R` | Số bản copy của mỗi shard | Tác động chính |
|---:|---:|---|
| 0 | 1 | Ít tài nguyên nhất; nếu mất bản primary có thể mất khả năng phục vụ dữ liệu của shard đó đến khi khôi phục |
| 1 | 2 | Có một bản sao để có thể tiếp quản nếu primary gặp sự cố; cần nơi bố trí replica độc lập |
| 2 | 3 | Có thêm dư địa chịu lỗi và phục vụ đọc, với chi phí đĩa/ghi/recovery cao hơn |

**Cảnh báo về vùng lỗi:** Hai bản sao trên hai node đặt trong **cùng một máy vật lý, rack, vùng availability zone hoặc điểm cấp nguồn** có thể cùng bị ảnh hưởng bởi một sự cố. Điều kiện “replica đặt khác node” chưa đủ nếu bài toán yêu cầu chịu lỗi cả rack hoặc zone.

### 4.2. Replica có tăng tốc độ đọc không?

**Có thể tăng thông lượng truy vấn đồng thời**, vì các request search có thể được phục vụ từ primary hoặc replica khác nhau. Elasticsearch có các cơ chế lựa chọn bản copy dựa trên tình trạng node, độ trễ và thông tin liên quan.

Nhưng cần phân biệt:

- **Throughput:** tổng số truy vấn/giây cluster chịu được có thể cải thiện nếu có CPU, I/O và cache đủ trên những node phục vụ các bản copy.
- **Latency của một truy vấn:** không nhất thiết giảm khi tăng replica, vì truy vấn thường chỉ dùng một copy của mỗi shard group; thêm bản copy không tự chia nhỏ phần việc trong một shard.
- **Tải ghi:** thêm replica làm tăng công việc sao chép, lập chỉ mục, dung lượng và lưu lượng mạng.
- **Hiệu năng tổng thể:** nếu mọi replica chạy trên cùng nhóm node đã quá tải thì replica mới có thể làm tình hình xấu đi.

Ví dụ một website có đợt cao điểm đọc sản phẩm, trong khi tần suất cập nhật thấp: thêm replica và node phù hợp có thể giúp chia tải search. Ngược lại, hệ thống ingest log liên tục với tốc độ cao phải đo chi phí ghi trước khi tăng replica.

### 4.3. Replica không phải backup

Replica đồng bộ trạng thái index để phục vụ khả dụng. Khi ứng dụng **xóa document**, **ghi nhầm dữ liệu** hoặc lỗi logic cập nhật hàng loạt, sự thay đổi đó có thể được phản ánh sang replica. Do vậy replica **không thể thay thế snapshot**.

Để bảo vệ dữ liệu:

1. Lưu snapshot vào repository bền vững, được quản lý quyền và vị trí lưu trữ thích hợp.
2. Có retention, kiểm tra khả năng phục hồi và thử restore theo lịch.
3. Gắn yêu cầu RPO/RTO với quy trình snapshot, nguồn dữ liệu gốc, tốc độ reindex và kế hoạch ứng cứu.
4. Nếu Elasticsearch chỉ là read model, xác định quy trình tái lập index từ RDBMS hoặc nguồn sự kiện; vẫn cần backup cho dữ liệu gốc và các cấu hình quan trọng.

Tăng replica giúp giảm một số tình huống mất tính sẵn sàng, nhưng không tự giải quyết phục hồi sau thao tác sai hoặc thảm họa ảnh hưởng toàn cụm.

## 5. Phân bố dữ liệu: cân bằng số shard chưa chắc cân bằng tải

Elasticsearch chọn shard cho document bằng một cơ chế routing xác định. Mặc định hệ thống dựa vào `_id`, còn ứng dụng có thể cung cấp giá trị `routing` để nhóm những document liên quan. Cách tính nội bộ còn phụ thuộc cấu hình routing shard và phiên bản; chỉ nên hiểu đơn giản rằng **cùng một giá trị routing sẽ ánh xạ nhất quán đến một shard logic phù hợp**.

### 5.1. Phân bố không đều về dung lượng

Giả sử có 4 primary shard:

| Primary shard | Kích thước dữ liệu | Tỷ lệ request search/ghi tương đối |
|---|---:|---:|
| P0 | 18 GiB | 10% |
| P1 | 20 GiB | 10% |
| P2 | 23 GiB | 15% |
| P3 | 59 GiB | 65% |
| **Tổng** | **120 GiB** | **100%** |

Số shard của từng node có thể bằng nhau nhưng P3 vẫn là **hot shard**:

- Khi thực hiện indexing, primary P3 nhận nhiều yêu cầu hơn nên có thể nghẽn CPU, merge hoặc đĩa.
- Khi search, P3 hoặc replica của nó phải gánh tỷ lệ lớn các request/tác vụ.
- Khi khôi phục hoặc relocation, shard 59 GiB có thể mất nhiều thời gian hơn các shard ~20 GiB.
- Disk watermark trên node chứa P3 có thể đến trước node khác, dù mỗi node giữ số shard như nhau.

Bởi vậy **tổng số shard không phải chỉ số cân bằng đủ**. Phải quan sát **bytes/shard, docs/shard, write/search rate, CPU, I/O, queue và độ trễ trên từng node/shard**.

### 5.2. Phân bố không đều do custom routing

Ví dụ ứng dụng multi-tenant đặt routing theo ID doanh nghiệp:

```http
PUT /tenant-events/_doc/event-001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "event_type": "page_view",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Nếu tất cả event của `tenant-a` dùng cùng routing, chúng có thể được gom vào một primary shard. Điều này cho phép giới hạn fan-out khi tìm kiếm với cùng routing:

```http
GET /tenant-events/_search?routing=tenant-a
{
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
```

**Lợi ích:** truy vấn có routing phù hợp có thể chỉ phải tới tập shard nhỏ hơn.

**Rủi ro:** một tenant quá lớn có thể làm nóng một shard; tăng số shard của toàn index không nhất thiết tách dữ liệu **đã gắn cùng routing key**. Ngoài ra:

- Khi `GET`, `UPDATE` hoặc `DELETE` document đã index bằng custom routing, cần gửi đúng routing tương ứng, nếu không có thể không tìm đúng document hoặc tạo hành vi khó kiểm soát.
- Routing **không phải ranh giới bảo mật dữ liệu**: vẫn phải triển khai kiểm soát truy cập và lọc tenant đúng cách.
- Muốn đổi quy tắc routing, cần tính đến **reindex** và chuyển đổi id/routing an toàn.
- Với tenant cực lớn, có thể cân nhắc thiết kế index riêng, partitioned routing hoặc phân vùng ở tầng ứng dụng, sau khi đánh giá nhược điểm về shard count và quản trị.

### 5.3. Dữ liệu theo thời gian và data tier

Với log, metric hoặc sự kiện liên tục, phân bố theo **data stream, backing index, rollover và lifecycle** giúp kiểm soát quy mô index. Những phần dữ liệu mới thường có lượng ghi và truy vấn cao, còn dữ liệu cũ ít truy vấn hơn.

Các cơ chế thông dụng:

- **Rollover** backing index khi đạt ngưỡng dữ liệu, tuổi hoặc lượng document đã chọn.
- **Index Lifecycle Management (ILM)** để điều chỉnh vòng đời lưu trữ và phân bố trên data tier thích hợp, ví dụ hot, warm, cold hoặc frozen khi có hỗ trợ và phù hợp.
- **Retention** phù hợp yêu cầu nghiệp vụ để tránh lưu dữ liệu và shard quá lâu.
- **Reindex** khi cần đổi cấu trúc mapping, cách chia shard hoặc quy tắc routing.

Không nên tạo một index rất nhỏ cho **mỗi phút/giờ** chỉ vì dữ liệu là time-series: chiến lược đó có thể tạo số lượng index/shard quá lớn. Cũng không nên để một index ghi mãi mà không có giới hạn tăng trưởng.

## 6. Phân bố replica theo node, rack và availability zone

### 6.1. Cluster cân bằng cần xét cả failure domain

Cluster thường cố cân bằng shard giữa các node và tránh đặt primary cùng replica của nó trên một node. Nhưng nếu doanh nghiệp cần chịu lỗi một **availability zone**, phải tính cả **nhãn zone** của node và áp dụng chính sách *allocation awareness* phù hợp.

Ví dụ hạ tầng có hai zone `zone-a` và `zone-b`. Trên từng data node, khai báo thuộc tính zone (đây là ví dụ trong file cấu hình node, không phải REST API):

```yaml
node.attr.zone: zone-a
```

Các node thuộc zone còn lại có giá trị `zone-b`. Sau đó, cluster có thể được cấu hình để nhận biết zone:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

Khi awareness có hiệu lực và các điều kiện khác cho phép, Elasticsearch cố phân bố shard copy theo các zone. Với yêu cầu không tái bố trí tất cả replica vào zone còn lại khi một zone mất kết nối, có thể cân nhắc **forced awareness** sau khi hiểu rõ tác động đến khả dụng:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

**Điều kiện triển khai:** cần thiết lập đúng `node.attr.zone` trên các data node, số zone, node, capacity, replica và vai trò cluster. Các request trên là cấu hình quản trị, chỉ dùng khi được phép và đã kiểm tra môi trường. Khi một zone mất kết nối, **forced awareness có thể để một số replica unassigned** nhằm tránh nhân bản toàn bộ shard copy lên zone còn lại.

Nếu đặt `R=1` mà chỉ có một data node hoặc tất cả node hợp lệ đều nằm trong một vùng bị ràng buộc allocation, replica có thể không được gán và index hiện `yellow`. Điều này thường là biểu hiện của **ràng buộc tài nguyên/placement**, không phải Elasticsearch “quên tạo replica”.

### 6.2. Node mất kết nối: chuyện gì xảy ra?

Một chuỗi sự kiện điển hình:

1. Cluster phát hiện một data node không còn khả dụng.
2. Cluster xác định shard copy bị ảnh hưởng; replica hợp lệ có thể được promote thành primary nếu primary cũ mất.
3. Search và indexing tiếp tục trên những shard còn có primary khả dụng, sau giai đoạn điều phối; một số request có thể lỗi hoặc chậm.
4. Khi có node đủ điều kiện, cluster có thể tạo replica mới và tái cân bằng vị trí shard.
5. Recovery/relocation dùng mạng, đĩa và CPU, vì vậy throughput hoặc P95 search có thể giảm trong giai đoạn phục hồi.

**Điều kiện nền:** cluster cần duy trì cơ chế điều phối master hợp lệ và có tài nguyên. Số replica của dữ liệu và số **master-eligible node** phục vụ quorum là **hai vấn đề khác nhau**. Một cluster nhiều replica vẫn có thể gặp vấn đề điều phối nếu mất quorum master. Trong production cần thiết kế vùng lỗi và quorum độc lập với việc đặt replica.

### 6.3. Khi nào cần ưu tiên zone awareness?

Đặc biệt đáng cân nhắc nếu:

- SLA yêu cầu chịu lỗi toàn bộ node hoặc một availability zone.
- Node chia thành nhiều rack, nguồn điện hoặc cụm máy vật lý khác nhau.
- Cluster có đủ capacity dự phòng và muốn hạn chế sự cố đồng thời của các shard copy.
- Có quy trình diễn tập phục hồi, đánh giá `yellow` và theo dõi unassigned shard.

Một sơ đồ “mỗi zone một replica” chỉ đạt kỳ vọng nếu **data nodes và control plane** đều được bố trí để tránh cùng một điểm lỗi. Cần kiểm chứng bằng bài tập giả lập mất node/zone trong môi trường không ảnh hưởng production.

## 7. Đọc sức khỏe cluster: green, yellow, red

Một cluster có thể trả HTTP `200` từ `/_cluster/health` nhưng body chứa trạng thái khác nhau:

| Cluster health | Diễn giải ở mức shard allocation | Hành động |
|---|---|---|
| `green` | Toàn bộ primary và replica shard cần thiết đang được gán | Tiếp tục giám sát độ trễ, đĩa và độ cân bằng; green không bảo đảm hiệu năng tốt |
| `yellow` | Primary shards đã được gán, nhưng có replica shard chưa được gán | Kiểm tra số node, allocation rules, tier, zone, disk watermark, recovery |
| `red` | Có ít nhất một primary shard chưa được gán | Điều tra ngay khả năng truy cập dữ liệu, recovery và nguyên nhân mất shard |

**Lưu ý quan trọng:**

- `green` không có nghĩa workload không nghẽn: vẫn có thể có shard lệch tải, heap cao, search chậm hoặc replica đặt không hợp lý theo failure domain.
- `yellow` không mặc nhiên là mất dữ liệu: ví dụ chạy một data node với `number_of_replicas=1` sẽ thiếu nơi đặt replica.
- `red` là tín hiệu nguy hiểm về shard availability; ảnh hưởng đến từng index có thể khác nhau.
- HTTP status và field `status` trong response health **không phải một giá trị**.

Một query hữu ích:

```http
GET /_cluster/health?level=indices
```

Tập trung đọc các trường như `status`, `number_of_nodes`, `number_of_data_nodes`, `active_primary_shards`, `active_shards`, `unassigned_shards`, `relocating_shards` và `initializing_shards`. Những giá trị này có thể thay đổi giữa hai lần gọi do recovery và allocation vẫn đang diễn ra.

## 8. Thực hành với Elasticsearch REST API

Phần này dùng một index mô phỏng tìm kiếm sản phẩm có tên `catalog-distributed-v1`. Có thể nhập các request trong **Kibana Dev Tools** hoặc chuyển đổi thành HTTP request bằng client tương thích.

> Các lệnh tạo index/đổi settings là thao tác ghi vào cluster. Hãy thực hiện trong môi trường học tập độc lập, dùng index dành riêng cho bài thực hành và bảo đảm được cấp quyền phù hợp.

### 8.1. Tạo index có 3 primary và 1 replica

```http
PUT /catalog-distributed-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Những kết luận dự kiến:

- `number_of_shards=3` tạo **3 primary shard**.
- `number_of_replicas=1` yêu cầu **3 replica shard**, tổng cộng **6 shard copy**.
- Nếu môi trường học tập chỉ có **1 data node**, index có thể được tạo thành công nhưng trạng thái **yellow**, vì replica không được đặt cùng node chứa primary tương ứng.
- Nếu có ít nhất 2 data node, index **có thể** đạt green; điều này còn phụ thuộc placement và tài nguyên.

Kiểm tra cấu hình index:

```http
GET /catalog-distributed-v1/_settings
```

Kiểm tra trạng thái riêng của index:

```http
GET /_cluster/health/catalog-distributed-v1?level=shards
```

### 8.2. Nạp một số document để khảo sát

```http
PUT /catalog-distributed-v1/_doc/P001?refresh=wait_for
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth",
  "category": "audio",
  "price": 1590000,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

```http
PUT /catalog-distributed-v1/_doc/P002?refresh=wait_for
{
  "product_id": "P002",
  "name": "Bàn phím cơ",
  "category": "keyboard",
  "price": 1190000,
  "updated_at": "2026-11-29T09:05:00Z"
}
```

```http
PUT /catalog-distributed-v1/_doc/P003?refresh=wait_for
{
  "product_id": "P003",
  "name": "Chuột không dây",
  "category": "mouse",
  "price": 490000,
  "updated_at": "2026-11-29T09:10:00Z"
}
```

Do chỉ có ba document, bài thực hành **không đủ dữ liệu để benchmark**. Phần này giúp quan sát trực tiếp tính độc lập của các shard, chứ chưa giúp tìm số primary shard tối ưu.

### 8.3. Quan sát shard placement

```http
GET /_cat/shards/catalog-distributed-v1?v&h=index,shard,prirep,state,docs,store,node
```

Những cột đáng chú ý:

| Cột | Ý nghĩa |
|---|---|
| `index` | Index sở hữu shard |
| `shard` | Số ID shard, ví dụ 0, 1, 2 |
| `prirep` | `p` = primary, `r` = replica |
| `state` | `STARTED`, `UNASSIGNED`, `INITIALIZING`, `RELOCATING` tùy thời điểm |
| `docs` | Số document trong shard copy theo thống kê index; có thể bao gồm khác biệt ở Lucene tùy loại dữ liệu |
| `store` | Dung lượng dữ liệu lưu trữ shard copy |
| `node` | Node hiện chứa shard copy |

Kết quả sẽ phụ thuộc cluster bạn dùng. Hãy kiểm tra cùng `shard ID` có primary và replica trên những node khác nhau hay chưa.

Quan sát dung lượng và phân bố node:

```http
GET /_cat/allocation?v&h=node,shards,disk.indices,disk.used,disk.avail,disk.percent
```

Nếu một node chứa nhiều dữ liệu hơn node khác, đừng vội kết luận allocator có lỗi: cần xem kích thước shard, data tiers, zone rules, disk thresholds và hoạt động relocation.

**Gợi ý cho xử lý bằng chương trình:** `_cat` tối ưu cho con người đọc và có thể thay đổi định dạng hiển thị. Với giám sát tự động, ưu tiên API JSON có schema rõ ràng hoặc các cơ chế monitoring được hỗ trợ, thay vì parse bảng văn bản `_cat` bằng tách cột cố định.

### 8.4. Kiểm tra lý do shard không được gán

Khi có shard **UNASSIGNED**, có thể yêu cầu cluster giải thích:

```http
POST /_cluster/allocation/explain
{}
```

Trong tình huống cần chỉ rõ shard, ví dụ replica shard ID 0:

```http
POST /_cluster/allocation/explain
{
  "index": "catalog-distributed-v1",
  "shard": 0,
  "primary": false
}
```

Response có thể chứa các trường như `can_allocate`, `allocate_explanation`, `node_allocation_decisions[]`, `deciders[]` và `explanation`. Các nguyên nhân thường gặp:

- Không có data node thứ hai đủ điều kiện để đặt replica.
- Dung lượng đĩa vượt ngưỡng allocation.
- Luật tier, filter hoặc zone awareness không cho phép đặt shard.
- Node chưa phục hồi xong hoặc shard đang được khởi tạo.
- Giới hạn allocation/recovery hiện tại làm tiến trình di chuyển chưa bắt đầu.

Đừng tự động đổi `number_of_replicas` từ 1 xuống 0 chỉ để chuyển `yellow` sang `green` trên production; làm thế đánh đổi **khả năng chịu lỗi** của index.

### 8.5. Điều chỉnh replica động

Giả sử cluster có **ít nhất 3 data node đủ điều kiện** và bạn muốn tăng mức bảo vệ đọc/khả dụng bằng 2 replica:

```http
PUT /catalog-distributed-v1/_settings
{
  "index": {
    "number_of_replicas": 2
  }
}
```

Kỳ vọng:

- Số primary giữ nguyên: **3**.
- Số replica yêu cầu mới: **3 × 2 = 6**.
- Tổng số shard copy yêu cầu: **3 × (2 + 1) = 9**.
- Dung lượng dữ liệu shard copy về lâu dài tăng xấp xỉ từ **2 × D** lên **3 × D**.
- Có thể cần thời gian recovery để replica mới được tạo; trạng thái tạm thời có thể `yellow`.
- Nếu thiếu node/capacity, replica mới vẫn có thể `UNASSIGNED`.

Kiểm tra bằng:

```http
GET /_cluster/health/catalog-distributed-v1?level=shards
GET /_cat/shards/catalog-distributed-v1?v&h=index,shard,prirep,state,store,node
```

**Replica count có thể điều chỉnh bằng settings**, nhưng điều chỉnh tăng/giảm phải đi kèm kế hoạch capacity, khả năng chịu lỗi và chi phí.

### 8.6. Thay số primary shard cần kế hoạch khác

Không thể đổi trực tiếp số primary bằng request dạng:

```http
PUT /catalog-distributed-v1/_settings
{
  "index": {
    "number_of_shards": 6
  }
}
```

Đây là **ví dụ thao tác không hợp lệ** để ghi nhớ: `index.number_of_shards` được xác định khi tạo index và không phải dynamic setting có thể sửa tùy ý trên một index đang tồn tại.

Những hướng xử lý thông thường:

1. **Tạo index mới** với số primary và mapping phù hợp, rồi `_reindex` dữ liệu và chuyển **alias** ứng dụng theo quy trình có kiểm soát.
2. Dùng **split** hoặc **shrink** khi thỏa các điều kiện kỹ thuật của Elasticsearch về phân chia/rút gọn shard; phải xét yêu cầu read-only, vị trí shard, số lượng mục tiêu và bước chuyển index. Không phải tỷ lệ chia nào cũng hợp lệ.
3. Với **data stream**, điều chỉnh cấu hình index template/rollover cho các backing index được tạo sau này; thay template không tự đổi số shard đã hình thành.

**Ví dụ khái niệm về alias migration:**

```mermaid
flowchart LR
    APP["Spring Boot search API"] --> ALIAS["Alias catalog-search"]
    ALIAS --> OLD["catalog-distributed-v1: 3 primary"]
    OLD --> REIDX["Reindex / catch-up dữ liệu"]
    REIDX --> NEW["catalog-distributed-v2: 6 primary"]
    ALIAS -. "Chuyển alias có kiểm soát" .-> NEW
```

Trong triển khai thực, cần giải quyết thay đổi phát sinh trong lúc reindex bằng CDC/outbox, dual-write có kiểm soát hoặc chiến lược đồng bộ thích hợp; kiểm tra số document, chất lượng Query DSL/aggregation và tính đầy đủ trước khi chuyển alias. Sau chuyển đổi nên có phương án rollback và cách xử lý request ghi vào alias theo hợp đồng ứng dụng.

## 9. Chọn số shard và replica theo workload

Không có một bảng “P bao nhiêu, R bao nhiêu” đúng với mọi cluster. Hãy xét ít nhất năm biến:

1. **Dung lượng hiện tại và dự báo tăng trưởng:** số primary và kích thước shard sau 6–12 tháng sẽ ra sao?
2. **Tải đọc/ghi:** QPS, độ phức tạp Query DSL, tỉ lệ filter, aggregation, kNN và tần suất Bulk.
3. **Phần cứng:** CPU, RAM/JVM heap, tốc độ SSD, băng thông và tổng dung lượng đĩa.
4. **SLA/SLO:** P95/P99, RTO/RPO, cho phép kết quả tìm kiếm chậm/thiếu đến mức nào, yêu cầu chịu lỗi node/zone.
5. **Vận hành:** số index, rollover, ILM, snapshot, tiến độ reindex, quyền điều chỉnh cluster.

Một cách suy nghĩ thực tế:

| Tình huống | Hướng thử nghiệm ban đầu | Điều cần đo |
|---|---|---|
| Index nhỏ, lượng ghi/đọc thấp | Bắt đầu ít primary shard; replica theo yêu cầu chịu lỗi | Overhead/shard, P95, dung lượng và tính đơn giản |
| Index lớn, dữ liệu tăng nhanh | Phân chia thành nhiều primary phù hợp kích thước shard và tốc độ tăng | Indexing throughput, merge, recovery, skew |
| Hệ thống rất nhiều truy vấn đọc | Đánh giá tăng replica **và** node/capacity tương ứng | QPS, P95/P99, CPU, cache, chi phí sao chép |
| Ingest liên tục, update cao | Đo chi phí indexing + replication trước khi tăng replica | Bulk rejection, indexing latency, network, disk |
| Search multi-tenant có hot tenant | Kiểm tra routing, kích thước tenant, tỉ lệ query theo tenant | Shard hotness, định tuyến, cách ly bảo mật |
| Log/metric theo thời gian | Dùng data stream, rollover và lifecycle nếu phù hợp | Số shard theo ngày, dung lượng từng backing index, retention |
| Cluster nhiều zone cần khả dụng | Phân tích replica và allocation awareness theo zone | Chịu lỗi zone, unassigned shards, thời gian recovery |

### 9.1. Ví dụ bài toán sizing minh họa

Một dịch vụ cần lập chỉ mục khoảng **240 GiB** dữ liệu đã nén trên primary, có **4 data node** và muốn duy trì **1 replica**.

Giả sử thử `P = 8`:

- Kích thước primary shard trung bình: `240 / 8 = 30 GiB`.
- Số shard copy: `8 × (1 + 1) = 16`.
- Dung lượng copy xấp xỉ: `240 × 2 = 480 GiB`.
- Nếu bố trí đều tuyệt đối, mỗi data node nhận trung bình `16 / 4 = 4` shard copy và khoảng `480 / 4 = 120 GiB` dữ liệu shard.

Nhưng không thể kết luận **mỗi node chỉ cần 120 GiB đĩa**: phải có headroom cho hệ điều hành, Elasticsearch, segment merge, translog, disk watermarks và recovery khi node lỗi. Khi một data node mất, các node còn lại phải có đủ năng lực xử lý và chỗ trống để tiếp quản hoặc tái tạo shard copy theo chính sách allocation.

Nếu đổi `P=4` thì shard trung bình thành 60 GiB, tổng dữ liệu copy xấp xỉ không đổi với `R=1` nhưng mỗi shard lớn hơn; nếu đổi `P=16` thì shard trung bình 15 GiB và overhead tăng. Chọn phương án qua benchmark thay vì kết luận chỉ dựa vào phép chia.

### 9.2. Bộ đo benchmark tối thiểu

Chuẩn bị tập document gần workload thực tế, ví dụ gồm trường `text` với analyzer tiếng Việt đã kiểm tra, `keyword` để lọc, `date`, số và vector nếu có ứng dụng semantic search.

Đo ít nhất:

- **Indexing:** documents/s, MB/s, Bulk latency, rejected operations, CPU, I/O, refresh/merge activity.
- **Search:** throughput, P50/P95/P99, độ lệch kết quả khi shard count thay đổi, aggregation memory và độ chính xác.
- **Phân bố:** kích thước từng shard, disk/node, shard/node, số shard unassigned, số shard di chuyển.
- **Recovery:** thời gian mất một node đến lúc các primary khả dụng, thời gian phục hồi replica và độ trễ trong khi recovery.
- **Cost:** tổng storage, RAM/JVM heap, CPU, mạng, thời gian vận hành và chi phí snapshot.

Chạy cùng tập dữ liệu, mapping, truy vấn, phần cứng và mức tải tương đương; chỉ thay từng biến `P` hoặc `R` theo một kế hoạch kiểm thử. Bảo đảm các phép đo có giai đoạn warm-up, dữ liệu đủ lớn và thời gian quan sát đủ dài để thấy merge, refresh, cache và tác động đuôi.

## 10. Liên hệ với Java và Spring Data Elasticsearch

Trong một ứng dụng Java/Spring Boot, có thể dùng **Spring Data Elasticsearch** hoặc **Elasticsearch Java API Client** để tìm kiếm và lập chỉ mục. Cấu hình shard/replica nằm trong index/cluster và ảnh hưởng trực tiếp đến hành vi của ứng dụng:

- **Search API:** số primary ảnh hưởng fan-out và phép hợp nhất kết quả; replica và node ảnh hưởng khả năng phục vụ request đồng thời.
- **Bulk ingestion:** số primary, phân bố routing và replica quyết định mức độ song song, chi phí replication và nguy cơ shard nóng.
- **Near real-time:** ghi thành công không đồng nghĩa document ngay lập tức hiển thị trong tìm kiếm cho đến khi refresh thích hợp; số replica không làm mất đi ngữ nghĩa này.
- **Resilience:** khi node mất hoặc cluster đang hồi phục, client cần timeout, retry có giới hạn, circuit breaker theo ngữ cảnh, và tránh giả định mọi lỗi search/ghi đều có thể lặp lại an toàn.
- **Model dữ liệu:** nếu Elasticsearch là read model lấy từ PostgreSQL, phải xử lý cập nhật và xóa document bằng CDC/outbox hoặc cơ chế đồng bộ thích hợp; shard/replica không sửa được dữ liệu bị lệch giữa hai hệ.

Ví dụ kiến trúc:

```mermaid
flowchart LR
    APP["Java / Spring Boot API"] -->|Transaction| RDBMS[("PostgreSQL")]
    RDBMS -->|Outbox / CDC| EVT["Indexer worker"]
    EVT -->|Bulk index| ES["Elasticsearch cluster"]
    APP -->|Search / Query DSL| ES
    ES --> A["Data node A: P0, R2"]
    ES --> B["Data node B: P1, R0"]
    ES --> C["Data node C: P2, R1"]
```

Một ứng dụng tốt có thể **ẩn chi tiết shard placement** khỏi tầng nghiệp vụ, nhưng các tín hiệu như search P95, Bulk rejection, indexing lag và trạng thái unassigned shard phải được đưa vào hệ thống giám sát vận hành.

Với thao tác thay đổi giá hoặc tồn kho, dữ liệu nghiệp vụ cần đúng tại thời điểm xác nhận nên dựa vào nguồn giao dịch phù hợp; tăng replica chỉ có thể nâng khả dụng/khả năng đọc của chỉ mục, không khiến dữ liệu tìm kiếm trở thành nguồn giao dịch nhất quán tức thời.

## 11. Các sai lầm thường gặp

| Sai lầm | Tác động | Cách tránh |
|---|---|---|
| “Cứ tăng shard sẽ nhanh hơn” | Nhiều request fan-out, metadata, cache và merge overhead | Benchmark theo P95/P99, indexing throughput và cost |
| “Tăng replica sẽ làm một truy vấn đơn nhanh gấp đôi” | Một query thường chỉ chọn một copy cho mỗi shard group | Đánh giá **throughput đồng thời**, CPU và giới hạn node |
| “Index có replica thì không cần backup” | Xóa nhầm, ghi nhầm và sự cố toàn cụm có thể ảnh hưởng mọi copy | Có snapshot, restore drill và backup nguồn dữ liệu gốc |
| “Mỗi node có số shard bằng nhau nghĩa là cân bằng” | Shard có thể lệch bytes, lưu lượng và CPU | Đo kích thước/tải từng shard cùng disk/node |
| “Yellow nghĩa là mất toàn bộ dữ liệu” | Kết luận sai mức độ ảnh hưởng | Phân biệt thiếu replica với primary unassigned |
| “Green nghĩa là mọi thứ ổn” | Bỏ sót hot shard, full disk hoặc độ trễ cao | Kết hợp health, resource metrics và SLO |
| “Một replica ở node khác luôn chịu được mất zone” | Hai node có thể cùng nằm trong một zone | Xác định failure domain và allocation awareness |
| “Đổi `number_of_shards` trực tiếp là xong” | Dynamic settings không cho phép sửa tùy ý số primary | Chuẩn bị index mới, reindex, split/shrink nếu phù hợp |
| “Custom routing chỉ có lợi, không có rủi ro” | Hot tenant, sai routing khi GET/DELETE, tăng rủi ro vận hành | Đánh giá skew và duy trì routing thống nhất |
| “Giảm replica về 0 để hết yellow” | Mất khả năng chịu lỗi khi node chứa primary gặp sự cố | Sửa điều kiện allocation/capacity theo mục tiêu SLA |
| “Số node nhiều thì chắc chắn nhanh” | Node có thể thiếu shard phù hợp, bị áp lực mạng/disk hoặc làm tăng overhead | Đo phân bố thực tế, compute, I/O và cơ chế routing |
| “Thêm replica tạo thêm document logic” | Hiển thị sai số lượng document/chi phí | Phân biệt document logic trong primary và shard copy vật lý |

## 12. Bài tập thực hành

### Bài 1 — Tính capacity

Index có 5 primary shard, 2 replica và tổng dữ liệu primary khoảng 150 GiB.

1. Tính số primary, replica và tổng shard copy.
2. Ước lượng dung lượng shard copy.
3. Cần ít nhất bao nhiêu data node đủ điều kiện để một primary và các replica của nó nằm trên các node khác nhau?
4. Giải thích vì sao kết quả phép chia dung lượng không đủ để chọn dung lượng ổ đĩa thực tế.

**Gợi ý tự kiểm tra:** Có 5 primary, 10 replica, 15 shard copy; dung lượng copy xấp xỉ 450 GiB; số node tối thiểu là 3 nếu không có ràng buộc allocation khác.

### Bài 2 — Chẩn đoán yellow

Một cluster học tập có 1 data node. Bạn tạo index với `number_of_shards=3`, `number_of_replicas=1` và nhận `yellow`.

1. Dự kiến có bao nhiêu primary và replica được gán?
2. Vì sao các replica chưa thể được đặt?
3. Nếu bài toán production yêu cầu chịu lỗi node, bạn nên thay đổi hạ tầng và chính sách placement thế nào?
4. Có nên giảm replica về 0 chỉ vì muốn thấy `green` không?

### Bài 3 — Phân tích shard nóng

Có 4 primary shard nhưng một shard chiếm 50% dung lượng và 70% lượng request ghi.

1. Vì sao tăng replica không nhất thiết giải quyết nghẽn ghi tại primary của shard đó?
2. Các metrics nào giúp chứng minh nguyên nhân?
3. Custom routing có thể gây ra hiện tượng này theo cách nào?
4. Nêu một chiến lược phân vùng hoặc chuyển index và những rủi ro cần xem xét.

### Bài 4 — Đọc response vận hành

Sử dụng `/_cat/shards`, `/_cat/allocation`, `/_cluster/health` và `/_cluster/allocation/explain` trong cluster thử nghiệm.

1. Ghi số shard theo trạng thái và số shard copy trên từng node.
2. Xác định có shard nào `UNASSIGNED` hoặc quá lớn so với các shard cùng index.
3. Nếu có shard không được gán, trích dẫn một `decider` hoặc `allocate_explanation` đã quan sát.
4. Phân biệt liệu nguyên nhân liên quan số node, disk threshold, tier hay awareness.

### Bài 5 — Lựa chọn `P` và `R`

Một hệ thống tìm kiếm sản phẩm dự kiến tăng từ 80 GiB lên 400 GiB trong một năm, ưu tiên độ trễ tìm kiếm P95, có các đợt ingest theo batch và phải chịu lỗi một node.

Thiết kế **ít nhất hai phương án** cấu hình primary/replica và node placement. Với từng phương án, ước lượng số shard copy và kích thước shard sau một năm, nêu chi phí, rủi ro oversharding/undersharding và phép benchmark cần chạy. Trình bày điều kiện nào khiến bạn chọn phương án A thay vì B.

### Bài 6 — Câu hỏi phân tích

Giải thích đúng/sai và nêu lý do:

- “Có 4 primary shard và 2 replica nghĩa là cluster có 8 shard copy.”
- “Nếu một primary mất, Elasticsearch luôn có thể phục hồi ngay dù không còn replica hợp lệ và không có snapshot.”
- “Hai node ở hai availability zone có thể hữu ích hơn hai node trong cùng zone khi mục tiêu là chịu lỗi zone.”
- “Một truy vấn search luôn được chạy trên toàn bộ primary **và** replica của cùng shard ID.”
- “Mọi index nên tạo tối thiểu 10 primary shard để sẵn sàng mở rộng.”
- “Một index đang yellow có thể vẫn đọc và ghi dữ liệu nếu các primary cần thiết đều sẵn sàng.”

**Gợi ý:** Đáp án lần lượt là sai (`4 × (2 + 1) = 12`), sai, đúng về mặt chống lỗi vùng nhưng còn phụ thuộc kiến trúc quorum/capacity, sai, sai, và đúng có điều kiện theo trạng thái primary và request.

## 13. Tổng kết kiến thức cần nhớ

Khi thiết kế Elasticsearch, luôn suy luận đồng thời trên **ba chiều**:

1. **Primary shard count** quyết định mức độ phân chia dữ liệu, song song xử lý, fan-out truy vấn và overhead mỗi shard.
2. **Replica count** quyết định số bản copy, khả năng tiếp quản khi lỗi, khả năng phục vụ truy vấn đồng thời và chi phí lưu/ghi bổ sung.
3. **Data placement và routing** quyết định độ cân bằng tài nguyên, mức độ cô lập vùng lỗi, nguy cơ hot shard và thời gian recovery.

Một cluster có thể có số shard và replica “đúng công thức” nhưng vẫn chậm hoặc khó phục hồi nếu dữ liệu phân bố lệch, tài nguyên không đủ hoặc bản sao cùng chịu một điểm lỗi. Bởi vậy, hãy dùng REST API để **quan sát cluster thực tế**, đo workload và kiểm tra tình huống lỗi trước khi quyết định cấu hình production.
