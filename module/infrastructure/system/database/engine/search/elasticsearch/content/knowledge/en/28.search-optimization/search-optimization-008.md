# Ảnh hưởng của shard fan-out, segment và dữ liệu phân bố lệch

Một truy vấn Elasticsearch có thể rất đơn giản ở mức Query DSL nhưng vẫn chạy chậm khi index được chia thành nhiều shard, mỗi shard chứa quá nhiều segment hoặc dữ liệu và lưu lượng tập trung vào một vài shard. Ba yếu tố này tác động lên các giai đoạn khác nhau của cùng một lần tìm kiếm: shard fan-out quyết định truy vấn phải đi tới bao nhiêu shard, segment ảnh hưởng đến công việc Lucene thực hiện bên trong từng shard, còn phân bố lệch quyết định shard nào trở thành nút thắt.

Muốn tối ưu đúng, cần nhìn toàn bộ đường đi của request từ coordinating node, qua các shard được chọn, đến Lucene và quay lại bước reduce. Chỉ tăng số shard hoặc chỉ tăng replica thường không giải quyết được nguyên nhân gốc.

## 1. Một truy vấn tìm kiếm đi qua những đâu?

Một index được chia thành các primary shard. Mỗi primary shard có thể có một hoặc nhiều replica shard. Primary và replica là các bản sao của cùng một shard logic; Elasticsearch chọn một bản sao phù hợp để thực thi mỗi shard-level request.

Khi nhận request tìm kiếm, coordinating node xác định các index hoặc alias đích, xác định những shard group cần truy vấn, chọn một bản sao trong mỗi group rồi gửi request đến các node chứa shard đó. Mỗi shard thực thi truy vấn trên dữ liệu Lucene cục bộ và trả về các kết quả trung gian. Coordinating node nhận các kết quả, gộp thứ hạng, chọn các hit cuối cùng và thực hiện những bước reduce cần thiết cho aggregation.

```mermaid
flowchart LR
    C[Client] --> N[Coordinating node]
    N --> S1[Shard group 1]
    N --> S2[Shard group 2]
    N --> S3[Shard group 3]
    S1 --> L1[Lucene segments]
    S2 --> L2[Lucene segments]
    S3 --> L3[Lucene segments]
    L1 --> R[Shard results]
    L2 --> R
    L3 --> R
    R --> N
    N --> F[Reduce và trả kết quả]
    F --> C
```

Các shard thường xử lý song song, vì vậy thời gian truy vấn không đơn giản bằng tổng thời gian của tất cả shard. Có thể hình dung gần đúng:

\[
T_{request} \approx T_{dispatch} + \max(T_{shard_1}, \ldots, T_{shard_n}) + T_{reduce}
\]

Đây chỉ là mô hình tư duy. Thời gian thực tế còn phụ thuộc vào hàng đợi thread pool, số đợt dispatch, mạng, fetch phase, aggregation, tải CPU và I/O. Do đó, một shard chậm có thể kéo dài toàn bộ request dù các shard còn lại đã hoàn tất.

## 2. Shard fan-out và chi phí truy vấn phân tán

**Shard fan-out** là số shard group mà một request tìm kiếm phải truy vấn. Một request chỉ nhắm đến một index vẫn có thể fan-out tới tất cả primary shard của index đó. Nếu request nhắm đến nhiều index, alias bao phủ nhiều index hoặc wildcard mở rộng ra nhiều backing index, số shard được gọi có thể tăng nhanh.

Ví dụ, một index có 12 primary shard và request không giới hạn routing thường cần truy vấn 12 shard group. Nếu request tìm trên 8 index có cùng cấu hình, tổng số shard group có thể lên tới 96. Mỗi shard xử lý một phần công việc, nhưng coordinating node phải dispatch và thu thập nhiều kết quả hơn.

### 2.1. Fan-out làm tăng những chi phí nào?

- **Dispatch và điều phối:** coordinating node tạo và quản lý nhiều shard-level request, theo dõi kết quả và xử lý lỗi từng shard.
- **CPU và bộ nhớ:** mỗi shard thực thi query, tạo scorer, đọc cấu trúc dữ liệu và giữ các cấu trúc tạm phục vụ tìm kiếm. Tổng công việc có thể tăng dù số hit cuối cùng không đổi.
- **Mạng:** nhiều shard gửi kết quả trung gian về coordinating node. Với `from` lớn hoặc `size` lớn, mỗi shard có thể phải giữ và gửi nhiều ứng viên hơn để coordinator chọn đúng trang kết quả.
- **Reduce:** coordinator phải hợp nhất kết quả từ nhiều shard. Aggregation phân tán còn cần hợp nhất bucket và các giá trị thống kê trung gian.
- **Tail latency:** xác suất có ít nhất một shard chậm tăng khi số shard được gọi tăng. Request thường phải chờ shard chậm nhất hoàn thành hoặc xử lý chính sách timeout phù hợp.
- **Cạnh tranh tài nguyên:** nhiều request fan-out lớn chạy đồng thời có thể làm search thread pool, CPU, heap, disk I/O và mạng chịu tải cao hơn.

Fan-out không phải lúc nào cũng xấu. Chia dữ liệu thành nhiều shard có thể tăng khả năng xử lý song song và cho phép phân bố dữ liệu trên nhiều node. Vấn đề xuất hiện khi số shard được gọi vượt quá mức tài nguyên có thể phục vụ hiệu quả, hoặc khi mỗi shard quá nhỏ khiến chi phí điều phối chiếm tỷ trọng lớn.

### 2.2. Replica không nhân số shard fan-out của một request

Giả sử một index có 12 primary shard và mỗi primary có 2 replica. Một request tìm kiếm toàn index thường cần một shard copy cho mỗi shard group, tức khoảng 12 shard-level execution, chứ không gọi đồng thời cả 36 bản sao. Replica cung cấp thêm lựa chọn shard copy để phân phối request đọc và tăng khả năng phục vụ, nhưng không làm giảm số shard logic mà truy vấn cần chạm tới.

Nếu một truy vấn fan-out tới 12 shard group, tăng replica có thể giúp nhiều request đồng thời được phân phối trên các node khác nhau khi cluster còn tài nguyên. Tuy nhiên, một request riêng lẻ vẫn phải nhận kết quả từ các shard group cần thiết và vẫn chịu ảnh hưởng của shard chậm nhất.

### 2.3. Giảm fan-out bằng cách thu hẹp phạm vi tìm kiếm

Biện pháp hiệu quả nhất là để request chỉ truy vấn những shard có khả năng chứa dữ liệu cần tìm:

1. **Chọn đúng index hoặc data stream.** Với dữ liệu theo thời gian, xác định tập index hoặc backing index thực sự chứa khoảng dữ liệu cần tìm và nhắm request vào tập đó khi có thể. Range filter trên timestamp vẫn cần để lọc document chính xác, nhưng không nên mặc định rằng nó luôn loại toàn bộ index cũ khỏi fan-out. Hạn chế wildcard quá rộng nếu ứng dụng đã biết phạm vi index cần truy vấn.
2. **Dùng routing khi có khóa truy vấn ổn định.** Nếu document được index bằng custom routing, request có thể truyền cùng routing key để Elasticsearch chỉ chọn shard group tương ứng hoặc tập shard thuộc routing partition.
3. **Dùng alias có filter hoặc search routing khi phù hợp.** Alias filter giới hạn document phù hợp; cấu hình search routing trên alias có thể giới hạn shard group được truy vấn. Filter đơn thuần không đồng nghĩa với giảm shard fan-out.
4. **Tránh truy vấn sâu bằng `from` và `size`.** Mỗi shard cần chuẩn bị đủ ứng viên cho trang kết quả trước khi coordinator reduce. Với phân trang sâu, ưu tiên `search_after` kết hợp point in time (PIT) khi yêu cầu nhất quán của ứng dụng phù hợp.
5. **Đánh giá aggregation và tổng số hit.** Aggregation có nhiều bucket hoặc yêu cầu đếm chính xác toàn bộ hit có thể làm phần việc trên shard và bước reduce tốn kém hơn.

Ví dụ, nếu ứng dụng luôn tìm đơn hàng của một tenant và document được ghi với routing key là mã tenant, request có thể giới hạn shard bằng tham số `routing`:

```http
GET orders-2026.11/_search?routing=tenant-42
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-42" } },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01",
              "lt": "2026-12-01"
            }
          }
        }
      ]
    }
  }
}
```

Điều kiện quan trọng là document phải được index với cùng routing key. Tham số `routing` ở bước tìm kiếm chỉ giới hạn nơi Elasticsearch tìm; nó không tự thêm điều kiện lọc `tenant_id`. Vì vậy, query vẫn nên có filter theo tenant để đảm bảo điều kiện nghiệp vụ. Nếu bỏ routing key hoặc truyền sai key, request có thể quay lại fan-out rộng hoặc bỏ sót dữ liệu.

## 3. Segment ảnh hưởng đến tìm kiếm bên trong shard

Mỗi shard là một Lucene index độc lập. Lucene lưu dữ liệu thành các **segment**. Segment gần như bất biến sau khi được tạo: khi có dữ liệu mới, Lucene tạo segment mới thay vì sửa trực tiếp segment cũ. Elasticsearch dùng refresh để làm các thay đổi đã được index trở nên có thể tìm kiếm; một lần refresh có thể tạo thêm segment nếu có dữ liệu mới.

Theo thời gian, một shard có thể chứa nhiều segment với kích thước khác nhau. Lucene chạy tìm kiếm trên các segment hiện có rồi hợp nhất kết quả ở cấp shard. Các segment nhỏ thường xuất hiện trong workload ghi liên tục với refresh thường xuyên.

### 3.1. Vì sao quá nhiều segment làm truy vấn nặng hơn?

Khi số segment tăng, một số chi phí cũng tăng theo:

- Query cần được chuẩn bị và thực thi trên nhiều segment. Các cấu trúc như scorer, iterator và bộ lọc có thể phải được thiết lập hoặc xử lý ở nhiều segment.
- Shard phải quản lý nhiều reader và metadata segment hơn; việc mở, giữ và đóng tài nguyên đọc có thêm chi phí.
- Kết quả trung gian từ các segment cần được kết hợp trước khi shard trả kết quả cho coordinator.
- Nhiều segment nhỏ làm tăng áp lực merge ở nền. Merge tiêu thụ CPU, disk I/O và dung lượng đĩa tạm thời; nếu merge không theo kịp tốc độ ghi, nó có thể cạnh tranh tài nguyên với search.
- Segment có document đã bị xóa vẫn có thể chiếm dung lượng cho đến khi merge loại bỏ các document đó khỏi segment mới.

Không nên kết luận rằng càng ít segment thì luôn càng tốt. Refresh quá thưa làm dữ liệu mới chậm xuất hiện trong kết quả tìm kiếm. Merge quá mạnh có thể làm tăng I/O và ảnh hưởng đến indexing. Mục tiêu là cân bằng độ mới dữ liệu, tốc độ ghi và chi phí đọc.

### 3.2. Refresh và merge có vai trò khác nhau

**Refresh** làm dữ liệu mới trở nên searchable bằng cách mở một searcher nhìn thấy segment mới. `refresh_interval` ảnh hưởng đến tần suất refresh tự động. Khoảng refresh ngắn phù hợp khi ứng dụng cần dữ liệu mới xuất hiện nhanh, nhưng có thể tạo nhiều segment nhỏ hơn trong workload ghi liên tục.

**Merge** gộp nhiều segment thành segment lớn hơn ở nền, đồng thời loại bỏ những document đã bị đánh dấu xóa. Merge giúp kiểm soát số segment và giảm phần dữ liệu không còn cần thiết, nhưng tiêu thụ tài nguyên. Elasticsearch tự quản lý merge trong hoạt động thông thường; chỉ nên thay đổi các tham số merge sau khi đã đo được vấn đề cụ thể.

Một số lựa chọn vận hành thường dùng:

- Với bulk indexing hoặc nhập dữ liệu theo đợt, có thể tăng `refresh_interval` hoặc tạm tắt refresh nếu yêu cầu độ mới cho phép, sau đó khôi phục cấu hình phù hợp.
- Với index phục vụ truy vấn gần thời gian thực, chọn `refresh_interval` dựa trên SLA về độ trễ xuất hiện dữ liệu và tải ghi thực tế.
- Với index đã hoàn tất ghi và gần như chỉ đọc, có thể cân nhắc force merge sau khi rollover. Thao tác này tốn I/O và dung lượng đĩa tạm thời; không nên chạy định kỳ trên index đang tiếp tục nhận ghi.
- Không tùy tiện ép mọi shard về một segment. Một segment quá lớn có thể làm mất tính linh hoạt của merge và tạo ra chi phí vận hành đáng kể.

Ví dụ cấu hình refresh cho một index mới:

```http
PUT events-v2
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1,
    "refresh_interval": "10s"
  }
}
```

Giá trị `10s` chỉ là ví dụ. Cần chọn theo yêu cầu độ mới dữ liệu, tốc độ ghi, số segment hình thành và kết quả benchmark của workload thực tế.

## 4. Dữ liệu phân bố lệch và hot shard

Elasticsearch phân phối document vào shard theo routing. Mặc định, `_id` được dùng để tính shard đích. Khi ứng dụng dùng custom routing, giá trị routing quyết định shard hoặc tập shard chứa document. Cách phân phối này có thể rất hiệu quả cho truy vấn theo khóa, nhưng cũng có thể tạo ra **data skew** nếu một số routing key có lượng dữ liệu hoặc lưu lượng lớn hơn hẳn phần còn lại.

Phân bố lệch có thể xuất hiện ở nhiều cấp:

- **Lệch số document hoặc dung lượng:** một shard chứa nhiều document hoặc dữ liệu lớn hơn đáng kể các shard khác.
- **Lệch lưu lượng đọc:** một tenant, sản phẩm hoặc khóa được truy vấn thường xuyên, khiến shard chứa dữ liệu đó trở thành hot shard.
- **Lệch lưu lượng ghi:** một routing key nhận phần lớn event mới, làm một shard chịu indexing và merge nhiều hơn.
- **Lệch theo thời gian:** index hoặc backing index mới nhất nhận phần lớn ghi và truy vấn gần thời gian thực, trong khi index cũ gần như chỉ đọc.
- **Lệch ở cấp node:** nhiều shard nóng hoặc shard lớn vô tình nằm trên cùng node, khiến node đó chịu CPU, heap hoặc I/O cao hơn các node khác.

### 4.1. Tại sao một shard nóng làm chậm cả request?

Một truy vấn fan-out tới nhiều shard thường cần chờ các shard được gọi hoàn tất. Nếu một shard có nhiều dữ liệu, nhiều segment, cache kém hiệu quả hoặc đang chịu tải ghi và merge, shard đó có thể phản hồi chậm hơn phần còn lại. Coordinating node phải chờ kết quả cần thiết từ shard chậm, vì vậy độ trễ p95 hoặc p99 của toàn request tăng lên.

Tình huống này có thể xảy ra ngay cả khi trung bình CPU toàn cluster trông bình thường. Một node hoặc shard riêng lẻ có thể bão hòa trong khi các node khác còn nhàn. Vì thế, chỉ nhìn số liệu tổng hợp ở cấp cluster dễ che khuất hot shard.

### 4.2. Custom routing có lợi và có rủi ro

Giả sử hệ thống lưu đơn hàng của nhiều tenant. Dùng `tenant_id` làm routing key giúp truy vấn một tenant chỉ đi đến shard chứa dữ liệu của tenant đó. Fan-out giảm rõ rệt.

Tuy nhiên, nếu một tenant lớn hơn nhiều tenant còn lại hoặc nhận phần lớn lưu lượng, mọi document của tenant đó có thể tập trung vào một shard. Shard này trở thành hot shard. Tăng số replica có thể giúp phân phối các request đọc đồng thời đến nhiều bản sao, nhưng không chia nhỏ dữ liệu và chi phí của một routing key đang tập trung vào một shard.

Các hướng xử lý gồm:

1. Dùng routing mặc định theo `_id` nếu truy vấn chọn lọc theo tenant không phải yêu cầu chính. Cách này thường phân phối document đều hơn nhưng truy vấn theo tenant có thể phải fan-out rộng.
2. Chọn routing key có độ phân tán tốt hơn, chẳng hạn kết hợp tenant với một thành phần phân vùng ổn định, nếu mô hình truy vấn cho phép.
3. Với một routing key rất lớn, cân nhắc `index.routing_partition_size` để một routing key ánh xạ đến một tập shard thay vì một shard duy nhất. Cách này tăng fan-out trong phạm vi partition nhưng có thể giảm tải tập trung.
4. Nếu dữ liệu đã bị lệch nghiêm trọng, thiết kế index mới với chiến lược routing phù hợp rồi reindex dữ liệu. Đổi cấu hình routing cho index hiện có không tự phân phối lại các document đã được ghi.

Routing partition là một quyết định thiết kế cần kiểm thử. Ứng dụng phải dùng routing nhất quán khi index và search, đồng thời kiểm tra cách partition ảnh hưởng đến số shard được truy vấn, tính đúng đắn và tải trên từng shard.

### 4.3. Phân biệt hot shard với hot node

Hot shard là shard chịu tải cao hơn các shard khác. Hot node là node nhận tổng tải cao hơn các node còn lại. Một node có thể nóng vì chứa một hot shard, hoặc vì nó chứa nhiều shard có tải vừa phải nhưng cộng lại quá lớn.

Nếu nguyên nhân là phân bổ shard giữa các node, cần xem xét trạng thái allocation và khả năng rebalance. Nếu nguyên nhân nằm trong chính một shard do routing key hoặc dữ liệu lệch, di chuyển shard sang node khác chỉ chuyển điểm nóng sang node mới; muốn chia tải cần thay đổi cách phân vùng dữ liệu hoặc routing.

## 5. Ba yếu tố khuếch đại lẫn nhau

Shard fan-out, segment và data skew không độc lập:

- Nhiều shard nhỏ có thể khiến một request phát sinh nhiều shard-level request, trong khi mỗi shard vẫn phải xử lý chi phí quản lý segment riêng.
- Refresh thường xuyên trong workload ghi có thể tạo nhiều segment trên nhiều shard. Khi request fan-out rộng, tổng chi phí xử lý segment trên tất cả shard được cộng dồn.
- Routing tập trung có thể tạo một shard vừa lớn vừa có nhiều segment do nhận nhiều ghi. Nếu mọi truy vấn vẫn fan-out toàn index, shard nóng đó có thể quyết định tail latency.
- Một shard có dung lượng lớn hoặc nhiều segment có thể mất nhiều thời gian hơn để phục vụ query, kể cả khi query chỉ chạm đúng shard đó bằng routing.
- Tăng số shard để xử lý song song có thể làm giảm dung lượng trung bình mỗi shard, nhưng cũng tăng chi phí quản lý, dispatch và reduce. Nếu dữ liệu vẫn phân bố lệch, tăng shard không đảm bảo shard nóng được chia tải.

Ví dụ, một hệ thống ghi event liên tục vào 48 primary shard, refresh mỗi giây và dùng một routing key duy nhất cho tenant lớn nhất. Hệ thống có thể đồng thời gặp nhiều segment nhỏ trên shard nóng, merge cạnh tranh với search và request tìm toàn index phải chờ shard đó. Chỉ tăng replica hoặc chỉ tăng số primary shard có thể không giải quyết được cả ba nguyên nhân.

## 6. Cách đo và tìm đúng nút thắt

Trước khi thay đổi cấu hình, hãy xác định request nào chậm, thời điểm nào xảy ra và độ trễ nằm ở shard, node hay coordinating node. Nên đo p50, p95, p99 cùng throughput, thay vì chỉ so sánh một lần chạy đơn lẻ.

### 6.1. Kiểm tra số shard và độ cân bằng

Liệt kê shard theo index và dung lượng:

```http
GET _cat/shards/orders-*?v&h=index,shard,prirep,state,docs,store,node&s=store:desc
```

So sánh `docs` và `store` giữa các primary shard trong cùng index. Chênh lệch lớn là dấu hiệu cần kiểm tra routing, kích thước document hoặc đặc điểm tăng trưởng dữ liệu. Cũng cần xem node nào đang giữ shard lớn hoặc shard có tải cao.

### 6.2. Kiểm tra segment

Liệt kê segment của index:

```http
GET _cat/segments/orders-2026.11?v
```

Quan sát số segment trên từng shard, kích thước segment, số document đã xóa và mức chênh lệch giữa các shard. Không chỉ nhìn tổng số segment toàn index; hãy so sánh theo shard và đặt cạnh tốc độ ghi, refresh, merge.

Có thể lấy thống kê chi tiết hơn:

```http
GET orders-2026.11/_stats?level=shards&filter_path=indices.*.shards.*.docs,indices.*.shards.*.store,indices.*.shards.*.segments
```

Theo dõi thêm thống kê node về search, refresh và merge để biết liệu merge có đang cạnh tranh tài nguyên với search hay không:

```http
GET _nodes/stats/indices/search,refresh,merge,segments
```

### 6.3. Xác định shard hoặc query tốn thời gian

Có thể bật Profile API cho một request đại diện:

```http
GET orders-2026.11/_search?profile=true
{
  "size": 20,
  "query": {
    "match": {
      "description": "wireless keyboard"
    }
  }
}
```

Profile API cho biết chi tiết thời gian của các thành phần query trên shard, hữu ích để tìm query clause tốn kém. Tuy nhiên, profiling tạo thêm overhead và không đo đầy đủ thời gian mạng, hàng đợi, dispatch hay reduce ở coordinating node. Không dùng kết quả profile làm benchmark latency cuối cùng.

Kết hợp các nguồn sau để có bức tranh đầy đủ:

- Search slow log để tìm shard-level query chậm trong điều kiện tải thực.
- Node stats và hot threads để nhận diện CPU, search thread pool, merge hoặc I/O đang bị nghẽn.
- Thống kê request ở phía ứng dụng để đo latency đầu cuối và phân vị p95/p99.
- `_cluster/allocation/explain` khi nghi ngờ shard allocation hoặc rebalance làm phân bố node mất cân bằng.
- So sánh cùng một query khi giới hạn index, thêm routing hoặc thay đổi khoảng thời gian để xác định phần fan-out có đóng góp lớn hay không.

`took` trong response là thời gian Elasticsearch ghi nhận cho quá trình xử lý search ở phía server; nó không thay thế phép đo đầu cuối từ client. Nếu latency phía client cao hơn nhiều so với `took`, cần kiểm tra mạng, hàng đợi ở ứng dụng, kết nối và xử lý response.

### 6.4. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách xác minh | Hướng xử lý |
|---|---|---|---|
| Query trên nhiều index chậm hơn rõ rệt | Fan-out tới nhiều shard group | Kiểm tra index đích, số shard và thời gian reduce | Thu hẹp index, time range hoặc dùng routing phù hợp |
| p99 cao dù p50 ổn định | Một vài shard hoặc node phản hồi chậm | So sánh slow log, shard stats, hot threads và node stats | Xử lý hot shard/node, giảm cạnh tranh CPU và I/O |
| Search chậm sau giai đoạn ghi lớn | Nhiều segment hoặc merge backlog | Kiểm tra `_cat/segments`, refresh và merge stats | Điều chỉnh refresh theo SLA, tối ưu bulk và để merge bắt kịp |
| Một shard có dung lượng hoặc số document vượt trội | Routing hoặc kích thước document phân bố lệch | So sánh shard stats và kiểm tra routing key | Thiết kế lại routing hoặc reindex sang index mới |
| CPU coordinator cao khi truy vấn rộng hoặc aggregation lớn | Nhiều kết quả trung gian phải reduce | Đo số shard, bucket và kích thước trang kết quả | Giảm fan-out, giới hạn bucket, tối ưu phân trang và aggregation |
| Tăng replica nhưng request đơn lẻ vẫn chậm | Fan-out và shard chậm nhất không đổi | So sánh latency từng shard và tải đọc đồng thời | Xử lý nguyên nhân shard-level; dùng replica để tăng năng lực đọc tổng thể khi phù hợp |

## 7. Quy trình tối ưu theo thứ tự

Một quy trình thực tế nên đi từ phạm vi request đến phân bố dữ liệu rồi mới điều chỉnh cấu hình Lucene:

1. **Chọn workload đại diện.** Ghi lại query, index đích, khoảng thời gian, kích thước trang, aggregation, throughput và latency p50/p95/p99.
2. **Giảm phạm vi shard cần truy vấn.** Dùng index cụ thể, time range, alias hoặc routing để tránh gọi shard không thể chứa kết quả. Xác nhận điều kiện lọc vẫn bảo đảm tính đúng đắn.
3. **Tìm shard và node nóng.** So sánh số document, dung lượng, segment, search load và indexing load theo shard. Phân biệt mất cân bằng do allocation với mất cân bằng do routing.
4. **Điều chỉnh chiến lược routing nếu cần.** Chỉ dùng custom routing khi workload truy vấn hưởng lợi rõ ràng. Kiểm tra hot key và cân nhắc routing partition cho key có quy mô quá lớn.
5. **Điều chỉnh refresh và merge theo SLA.** Đảm bảo độ mới dữ liệu đáp ứng yêu cầu; giảm refresh quá thường xuyên nếu ứng dụng cho phép. Chỉ force merge khi index đã ngừng ghi hoặc gần như bất biến.
6. **Đánh giá lại số primary shard.** Chọn số shard dựa trên dung lượng dữ liệu, khả năng song song, tốc độ phục hồi, tài nguyên node và kết quả benchmark. Không tăng shard chỉ vì một query đang chậm.
7. **Kiểm soát phần việc coordinator.** Giới hạn `from`/`size`, dùng `search_after` với PIT cho phân trang sâu, và kiểm soát số bucket cùng độ chính xác của aggregation theo yêu cầu nghiệp vụ.
8. **Benchmark lại dưới tải tương đương.** So sánh cùng dữ liệu, query mix và concurrency. Theo dõi cả latency, throughput, CPU, heap, disk I/O, số segment và merge để tránh chuyển nút thắt sang thành phần khác.

### 7.1. Chọn số shard có cân nhắc

Số primary shard ảnh hưởng đến kích thước mỗi shard, mức song song và chi phí quản lý. Quá ít shard có thể khiến shard quá lớn, hạn chế khả năng phân phối công việc và kéo dài recovery. Quá nhiều shard làm tăng metadata, tài nguyên nền, số shard được gọi trong query fan-out và chi phí reduce.

Không có một con số shard tối ưu cho mọi index. Cần ước lượng dung lượng sau khi index, tốc độ tăng trưởng, tỷ lệ ghi/đọc, yêu cầu phục hồi và số node có thể nhận shard. Sau đó kiểm chứng bằng workload thực. Replica nên được chọn theo yêu cầu sẵn sàng và tải đọc; chúng không thay thế việc thiết kế primary shard và routing hợp lý.

## 8. Checklist trước và sau khi thay đổi

Trước khi thay đổi:

- Xác định index và shard group mà request thực sự truy vấn.
- Kiểm tra chênh lệch `docs`, `store` và số segment theo shard.
- Xác định query chậm do query execution, merge, queue, mạng hay reduce.
- Kiểm tra routing key có phân bố đều về dữ liệu và lưu lượng không.
- Ghi lại latency p50/p95/p99, throughput và tài nguyên node làm mốc.

Sau khi thay đổi:

- Xác nhận request vẫn trả đủ dữ liệu và filter đúng theo nghiệp vụ.
- Đo lại số shard được gọi và thời gian phản hồi của shard chậm nhất.
- Theo dõi segment count, merge activity và dung lượng đĩa.
- Kiểm tra tải có được phân bố đều hơn giữa shard và node không.
- Chạy lại benchmark với concurrency tương đương và theo dõi đủ lâu để thấy tác động của merge nền.

## 9. Kết luận

Shard fan-out quyết định phạm vi công việc phân tán, segment quyết định một phần chi phí Lucene bên trong từng shard, còn dữ liệu phân bố lệch tạo ra shard hoặc node nóng. Một truy vấn nhanh cần cả ba yếu tố được kiểm soát: chỉ gọi những shard cần thiết, duy trì vòng đời segment phù hợp với nhịp ghi và phân phối dữ liệu cùng lưu lượng hợp lý.

Khi điều tra search latency, hãy bắt đầu từ request thực tế và số shard nó chạm tới, tiếp tục so sánh thời gian cùng trạng thái của từng shard, rồi mới quyết định thay đổi routing, refresh, merge hay số shard. Cách làm này giúp xác định đúng nút thắt và tránh tăng tài nguyên mà không cải thiện độ trễ.
