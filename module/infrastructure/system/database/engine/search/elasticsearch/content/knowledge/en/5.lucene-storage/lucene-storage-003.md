# Indexing buffer, translog và cơ chế khôi phục dữ liệu ghi

## 1. Bài toán: ghi thành công, tìm kiếm được và sống sót sau sự cố có giống nhau?

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta dùng Elasticsearch để lập chỉ mục document, tìm kiếm toàn văn với analyzer và Query DSL, tính relevance score, chạy aggregation, vector search và kết nối từ Java hoặc Spring Data Elasticsearch. Mọi khả năng đó phụ thuộc vào cách Elasticsearch chuyển một yêu cầu ghi thành dữ liệu của Lucene và khôi phục các thao tác chưa kịp tạo **Lucene commit** khi có sự cố.

Giả sử ứng dụng gửi một document đơn hàng và nhận HTTP `201 Created`. Ngay lập tức, một truy vấn `_search` chưa thấy đơn hàng, trong khi `GET /index/_doc/id` đã thấy. Nếu node khởi động lại, dữ liệu vẫn còn. Ba quan sát này có thể cùng đúng vì Elasticsearch có các khái niệm tách biệt:

- **Write acknowledgment:** yêu cầu ghi đã được xử lý thành công theo cơ chế sao chép và cấu hình durability hiện tại.
- **Search visibility:** thay đổi đã được mở cho bộ tìm kiếm nhờ `refresh`.
- **Durability:** dữ liệu đủ bền vững để khôi phục sau loại sự cố nằm trong bảo đảm của hệ thống; mặc định liên quan tới `fsync` translog.

**Mục tiêu:** sau bài này, người học giải thích được vai trò của **indexing buffer**, **transaction log (translog)**, **refresh**, **flush/Lucene commit**, và đường khôi phục một shard; đọc các chỉ số liên quan; thực hành các API trong phạm vi một index lab mà không can thiệp trực tiếp vào file dữ liệu.

## 2. Từ REST API đến Lucene: một lần ghi đi qua đâu?

Một Elasticsearch index gồm các **primary shard** và, tùy cấu hình, các **replica shard**. Mỗi shard là một Lucene index độc lập. Khi nhận yêu cầu `index`, Elasticsearch định tuyến document tới primary shard phù hợp; primary xử lý thao tác, đồng thời điều phối việc sao chép tới các replica có liên quan.

Tại từng shard copy xử lý ghi, có hai phần quan trọng:

1. **Lucene indexing buffer:** giữ các cấu trúc lập chỉ mục mới được tạo trong bộ nhớ. Từ đây Elasticsearch/Lucene có thể ghi dữ liệu thành các **segment**.
2. **Translog:** ghi lịch sử thao tác cần cho việc phục hồi những thay đổi chưa được bảo vệ bởi Lucene commit gần nhất. Các thao tác `index`, `update` và `delete` đều ảnh hưởng tới tiến trình này.

```mermaid
flowchart TD
    A["Client: PUT /_doc/id"] --> B["Elasticsearch định tuyến tới primary shard"]
    B --> C["Xử lý thao tác trên Lucene"]
    C --> D["Indexing buffer<br/>(dữ liệu lập chỉ mục trong RAM)"]
    C --> E["Translog<br/>(các thao tác để khôi phục)"]
    B --> R["Chuyển thao tác tới replica shard<br/>(nếu có)"]
    E --> F["fsync/commit translog<br/>theo durability"]
    R --> RF["Replica xử lý và xác nhận<br/>theo cơ chế replication"]
    F --> G["Phản hồi thành công<br/>khi các điều kiện ghi thỏa mãn"]
    RF --> G
    D --> H["refresh: tạo/mở segment<br/>cho searcher"]
    H --> I["Tìm kiếm thấy thay đổi"]
    H --> J["flush: Lucene commit<br/>và thế hệ translog mới"]
    E -. "Replay nếu chưa vào commit" .-> K["Khôi phục shard khi restart"]
    J --> K
```

Sơ đồ nhấn mạnh mối quan hệ logic, **không biểu diễn trình tự tuần tự tuyệt đối**: việc ghi vào translog, xử lý Lucene và replication diễn ra trong pipeline nội bộ. `refresh` và `flush` là những cơ chế khác với việc hoàn tất một request ghi.

Quy trình điển hình:

1. Client gửi request ghi, ví dụ `PUT /orders/_doc/42`.
2. Elasticsearch xác định primary shard của document. Primary xử lý thao tác với Lucene, gán thông tin thứ tự cần thiết và ghi translog.
3. Replica được phân bổ tham gia xử lý thao tác. Với cấu hình mặc định `index.translog.durability=request`, Elasticsearch chỉ báo thành công sau khi translog đã được `fsync` và commit cần thiết trên primary cùng các replica được phân bổ theo yêu cầu của cơ chế ghi.
4. Một lần `refresh` mở các thay đổi gần đây cho `_search` bằng cách tạo/mở các segment có thể tìm kiếm.
5. Một lần `flush` thực hiện Lucene commit và chuyển sang thế hệ translog mới. Sau sự cố, các thao tác hợp lệ chưa nằm trong Lucene commit sẽ được khôi phục bằng translog nếu bản ghi còn nguyên vẹn.

**Cần nhớ:** replica phục vụ tăng khả năng sẵn sàng và chịu lỗi của shard; translog phục vụ khôi phục những thao tác chưa được Lucene commit. Chúng bổ trợ nhau nhưng không thay thế backup.

## 3. Indexing buffer: vùng nhớ dành cho lập chỉ mục

Elasticsearch dùng **indexing buffer** để lưu tạm tài liệu đang được lập chỉ mục trước khi ghi thành segment. Khi buffer đầy hoặc có tác nhân như `refresh`, Lucene có thể ghi các cấu trúc chỉ mục xuống file segment. Segment thường được Lucene xem như bất biến sau khi được tạo; việc thay đổi hoặc xóa document về sau sẽ được biểu diễn qua những cấu trúc và segment liên quan, không phải sửa trực tiếp từng byte của document trong segment cũ.

### 3.1. Buffer thuộc node, được chia giữa các shard

Cấu hình tiêu biểu:

| Setting | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `indices.memory.index_buffer_size` | Node, static | Phần heap dùng cho indexing buffer của node, chia sẻ giữa các shard; giá trị mặc định thường là **10% JVM heap**. |
| `indices.memory.min_index_buffer_size` | Node, static | Ngưỡng tối thiểu nếu buffer được khai báo theo tỷ lệ; mặc định được Elastic mô tả là **48 MB**. |
| `indices.memory.max_index_buffer_size` | Node, static | Có thể giới hạn mức tối đa khi dùng tỷ lệ; mặc định không giới hạn cứng theo setting này. |

Các setting này thuộc cấu hình của **data node** và thường cần khởi động lại node khi thay đổi; chúng **không** phải setting tùy chỉnh riêng cho mỗi index qua `PUT /{index}/_settings`.

Ví dụ minh họa: node có JVM heap 4 GiB với tỷ lệ buffer 10% thì tổng ngân sách dành cho indexing buffer vào khoảng 410 MiB, chia cho các shard đang lập chỉ mục. Đây là **ngân sách toàn node**, không có nghĩa mỗi shard nhận 410 MiB. Con số thực tế còn phụ thuộc hoạt động của shard và cách Elasticsearch quản lý tài nguyên.

### 3.2. Buffer đầy thì điều gì xảy ra?

- Lucene phải giải phóng phần buffer bằng cách ghi các cấu trúc lập chỉ mục thành segment.
- Việc ghi segment có chi phí CPU/I/O. Một khối lượng ghi quá lớn có thể bị giới hạn bởi CPU, tốc độ ổ đĩa, heap, số shard hoạt động hoặc bộ nhớ dành cho các tác vụ khác.
- Segment mới **không đồng nghĩa** đã có Lucene commit bền vững hoặc được mọi searcher nhìn thấy.
- Tăng buffer quá lớn không bảo đảm tăng throughput: nhiều shard, tần suất refresh và áp lực merge có thể trở thành nút thắt thực sự.

Đừng nhầm **indexing buffer** với **filesystem page cache** của hệ điều hành: buffer là vùng bộ nhớ lập chỉ mục do Elasticsearch/Lucene sử dụng, còn page cache chứa dữ liệu file hệ điều hành đang cache. Cũng đừng nhầm nó với **request buffer**, **network buffer** hoặc hàng đợi thread pool ghi.

## 4. Translog: nhật ký thao tác bảo đảm phục hồi giữa hai Lucene commit

Lucene commit là một điểm nhất quán bền vững của Lucene index. Gọi commit sau **mỗi** thao tác ghi sẽ tốn tài nguyên đáng kể. Vì vậy, Elasticsearch ghi thao tác vào translog để có thể phục hồi những thay đổi đã được xác nhận nhưng chưa kịp xuất hiện trong Lucene commit gần nhất.

Translog được tổ chức theo các **generation** (thế hệ file log). Khi một shard phục hồi từ commit hợp lệ gần nhất, Elasticsearch dùng lịch sử thao tác còn cần thiết trong translog để đưa trạng thái shard tiến tới trạng thái đã được ghi nhận. Việc duy trì hoặc xóa thế hệ cũ còn phụ thuộc yêu cầu khôi phục và lịch sử thao tác, không đơn giản là "mỗi refresh sẽ xóa translog".

### 4.1. Cấu hình durability

| `index.translog.durability` | Khi nào đồng bộ translog xuống bộ nhớ bền vững? | Hệ quả |
| --- | --- | --- |
| `request` — **mặc định** | `fsync` và commit translog khi hoàn tất request ghi theo cơ chế replication | Hạn chế mất các ghi đã được xác nhận khi shard gặp sự cố, miễn là dữ liệu đã đồng bộ vẫn còn và hệ thống lưu trữ hoạt động đúng. |
| `async` | Đồng bộ theo `index.translog.sync_interval`, không chờ từng request | Có thể mất **các ghi đã được xác nhận** kể từ lần đồng bộ gần nhất nếu xảy ra sự cố. |

`index.translog.sync_interval` thường mặc định **5 giây** và không chấp nhận giá trị dưới **100 ms**. Đây là tần suất đồng bộ translog, **không phải** khoảng thời gian Elasticsearch thực hiện `refresh` và cũng **không phải** lịch `flush` Lucene.

**Ví dụ tình huống:** ứng dụng ghi một giao dịch tại thời điểm T rồi nhận `201`. Nếu durability là `request`, Elasticsearch đã thực hiện đồng bộ translog cần thiết trước khi xác nhận. Nếu chuyển sang `async` và nguồn điện mất trước lần đồng bộ kế tiếp, giao dịch được xác nhận vẫn có thể không còn sau khi phục hồi. Không lựa chọn `async` cho dữ liệu quan trọng chỉ để cải thiện benchmark mà chưa đánh giá rủi ro mất dữ liệu.

### 4.2. `fsync` khác `flush` như thế nào?

Hai thuật ngữ dễ nhầm:

- **`fsync` translog:** yêu cầu hệ điều hành/lớp lưu trữ đồng bộ dữ liệu nhật ký đã ghi để nó có thể dùng cho phục hồi, theo hợp đồng của hệ thống file và thiết bị. Thực hiện theo `request` hoặc chu kỳ `async`.
- **Elasticsearch `flush`:** thực hiện **Lucene commit**, lưu một điểm nhất quán của Lucene index và bắt đầu thế hệ translog mới. Việc flush tự động diễn ra khi cần, chẳng hạn để hạn chế lượng log phải replay; thao tác thủ công qua `POST /{index}/_flush` thường không cần trong vận hành bình thường.

Một request đã được `fsync` vào translog vẫn có thể **chưa** nằm trong Lucene commit. Đó chính là lý do Elasticsearch cần replay translog khi phục hồi.

### 4.3. Những gì translog không bảo đảm

Translog **không phải**:

- Bản snapshot để phục hồi sau khi xóa index hoặc mất toàn bộ các bản sao shard.
- Nhật ký nghiệp vụ để giữ mọi phiên bản document vĩnh viễn.
- Cơ chế giúp `_search` đọc ngay document mới mà không cần refresh.
- Thứ có thể sao chép hoặc chỉnh sửa thủ công để tái tạo index trên máy khác.

Translog nằm trong hệ thống dữ liệu của shard, nên hỏng hoặc mất các file shard/translog trên tất cả bản sao vẫn có thể gây mất dữ liệu. Khi cần backup nhất quán, dùng **Elasticsearch snapshot/restore**, không sao chép trực tiếp data directory trong lúc node hoạt động.

## 5. Refresh, flush, commit và merge: bốn thao tác cần tách bạch

| Thao tác | Mục tiêu | Liên quan tới search visibility? | Liên quan tới độ bền vững? |
| --- | --- | --- | --- |
| **Refresh** | Mở các thay đổi gần đây cho searcher qua segment | **Có**: thay đổi trở nên tìm kiếm được | **Không** phải Lucene commit bảo đảm tính bền vững. |
| **Translog `fsync`** | Đồng bộ nhật ký thao tác | Không trực tiếp mở segment cho searcher | **Có**: cơ chế durability của thao tác chưa commit. |
| **Flush** | Tạo Lucene commit và bắt đầu thế hệ translog mới | Không nên dùng làm API chủ động điều khiển visibility | **Có**: tạo điểm bền vững của Lucene index. |
| **Merge** | Gộp nhiều segment, giảm số segment và dọn cấu trúc đã xóa khi thích hợp | Không phải tín hiệu cho một request mới được tìm thấy | Là công việc tổ chức/làm sạch segment; không thay thế translog/commit/snapshot. |

### 5.1. Vì sao `GET /_doc/id` thấy trước `_search`?

API lấy document theo ID được Elasticsearch thiết kế là **real-time GET** theo mặc định. Nó có thể trả tài liệu mới ghi dựa vào trạng thái ghi hiện tại và translog ngay khi chưa có refresh. Trong khi đó, `_search` dùng các segment đã được searcher nhìn thấy; thay đổi mới thường cần refresh để xuất hiện trong kết quả.

Các tùy chọn `refresh` trên API ghi:

- `refresh=false` — mặc định: không yêu cầu refresh ngay trong request; search có thể nhìn thấy muộn hơn.
- `refresh=true` — chủ động refresh các shard liên quan sau thao tác; làm tăng công việc mở segment, không nên lạm dụng cho từng document.
- `refresh=wait_for` — chờ tới khi một refresh khiến thao tác trở nên tìm kiếm được; bình thường không chủ động ép refresh, nên có thể chờ lâu nếu đã tắt refresh định kỳ.

Trong môi trường Elastic Stack, refresh định kỳ thường khoảng **1 giây** theo hành vi mặc định, có tối ưu liên quan tới shard nhàn rỗi. Mức mặc định/giới hạn có thể khác trong Elastic Serverless và theo phiên bản; kiểm tra cài đặt thực tế thay vì giả định một thời gian cố định.

### 5.2. Vì sao `refresh` không thay thế `flush`?

Sau refresh, segment có thể đã được ghi ra file và mở cho tìm kiếm nhưng chưa phải điểm **Lucene commit** mà Elasticsearch dùng để khởi động shard khi có sự cố. Nếu tiến trình dừng đột ngột, các thao tác chưa vào commit có thể cần replay từ translog, kể cả những document trước đó đã tìm kiếm được.

Sau flush, Lucene có một điểm commit mới hơn; lượng thao tác phải replay thường giảm. Tuy nhiên, Elasticsearch có thể giữ một số lịch sử thao tác để phục vụ yêu cầu recovery/replication khác, và chỉ dọn file translog khi không còn cần thiết.

### 5.3. Vì sao `force merge` không phải cách chữa mọi vấn đề?

Lucene tạo nhiều segment trong quá trình ghi và có cơ chế merge nền. Cố tình force merge khi index vẫn ghi nhiều có thể tăng I/O, CPU và không thay thế việc xử lý lỗi translog, shard allocation hoặc backup. Thao tác này cần xem xét theo vòng đời dữ liệu, thường phù hợp hơn với index ít hoặc không còn ghi.

## 6. Elasticsearch khôi phục thao tác ghi sau sự cố như thế nào?

Xét **local shard recovery** khi dữ liệu shard trên đĩa vẫn còn:

```mermaid
flowchart TD
    A["Shard bắt đầu phục hồi"] --> B["Đọc Lucene commit hợp lệ gần nhất"]
    B --> C["Mở các segment thuộc commit"]
    C --> D["Xác định lịch sử thao tác còn cần áp dụng"]
    D --> E["Replay thao tác hợp lệ từ translog"]
    E --> F["Phục hồi trạng thái shard/index"]
    F --> G["Shard sẵn sàng theo các bước lifecycle"]
```

Nói chính xác hơn, shard có thể trải qua các bước kiểm tra checkpoint, thứ tự thao tác và xử lý trạng thái replica. Sơ đồ tập trung vào **nhánh khôi phục từ local data path** để giải thích vai trò của translog.

### 6.1. Khi process hoặc node gặp sự cố

1. Elasticsearch xác định Lucene commit hợp lệ gần nhất và đọc cấu trúc segment đi kèm.
2. Nó xác định các thao tác còn cần thiết sau commit, dựa vào translog và metadata lịch sử.
3. Các thao tác đã được ghi nhận an toàn sẽ được phát lại để tái lập trạng thái Lucene index. Những thao tác không được bảo đảm đồng bộ với cấu hình `async` có thể mất sau sự cố.
4. Shard hoàn thành những bước phục hồi cần thiết trước khi phục vụ đầy đủ theo trạng thái cluster.

Một lần dừng dịch vụ **bình thường** có thể cho Elasticsearch cơ hội hoàn tất công việc và đóng shard có kiểm soát; điều này không phải bằng chứng rằng hệ thống an toàn trước **mất điện đột ngột**. Không nên kiểm thử bằng cách cố ý phá hỏng file trong data directory.

### 6.2. Nếu primary shard bị mất nhưng còn replica?

Elasticsearch có thể chọn một replica hợp lệ để tiếp tục phục vụ và đồng bộ các bản sao khác. Việc phối hợp thao tác dựa trên các cơ chế như **sequence number**, **primary term**, **local/global checkpoint** và thông tin tập hợp các bản sao đang đồng bộ. Với replica recovery, Elasticsearch có thể đồng bộ bằng lịch sử thao tác hoặc truyền file segment, tùy lịch sử còn sẵn và trạng thái shard.

Không kết luận rằng "chỉ cần có translog là phục hồi mọi replica": cấu trúc replication của Elasticsearch phức tạp hơn. Nếu cả primary và replica hợp lệ cùng mất dữ liệu hoặc lỗi hệ thống lưu trữ phá hỏng mọi bản sao, cần nguồn khôi phục ngoài cluster.

### 6.3. Các trường hợp cần phân biệt

| Tình huống | Kỳ vọng và giới hạn |
| --- | --- |
| Ghi thành công với `request`, process crash, local data path còn nguyên | Những thao tác chưa có Lucene commit có thể được phục hồi từ translog đã đồng bộ. |
| Ghi thành công với `async`, node đột ngột mất điện trước chu kỳ sync | Có nguy cơ mất những thao tác đã được xác nhận nhưng chưa đồng bộ. |
| Document đã thấy trên `_search`, chưa đến Lucene commit | **Searchable** không tự động đồng nghĩa đã được Lucene commit; translog vẫn có thể cần để recovery. |
| Đã có flush, local shard hợp lệ | Lucene commit mới giúp giảm lượng thao tác phải replay; không bảo vệ trước xóa index hoặc mất ổ đĩa. |
| Một shard copy hỏng, còn bản sao hợp lệ | Cluster có thể dùng replica/recovery protocol để khôi phục, tùy trạng thái và cơ chế đồng bộ. |
| Tất cả shard copy mất hoặc toàn index bị xóa | Cần snapshot/restore hoặc nguồn dữ liệu gốc; không trông chờ translog còn nguyên. |

## 7. Thực hành qua REST API trong index riêng

Ta quan sát sự khác nhau giữa **ghi thành công**, **GET thời gian thực**, **search visibility**, **flush** và **thống kê translog**. Bài thực hành dùng index `lab_lucene_translog_003`; không gọi API xóa trên index đang phục vụ ứng dụng.

### 7.1. Chuẩn bị và lưu ý công cụ

Các khối lệnh bên dưới là cú pháp **Kibana Dev Tools Console** (method, path, body JSON), đồng thời mô tả các request HTTP tiêu chuẩn có thể gửi bằng một REST client. Khi dùng REST client trực tiếp, cấu hình base URL, thông tin xác thực và HTTP body phù hợp với node của bạn.

Ví dụ:

```bash
# Chỉ kiểm tra kết nối; curl hỏi mật khẩu tài khoản elastic.
# Dùng curl.exe thay curl nếu PowerShell có alias curl.
curl -u elastic http://127.0.0.1:9200
```

Trong môi trường thực tế dùng HTTPS, hãy dùng đúng URL và CA tin cậy. Không tắt kiểm tra TLS để lệnh chạy nhanh hơn, và không ghi mật khẩu thật vào ví dụ code hoặc repository.

### 7.2. Tạo index và cố ý tắt refresh định kỳ trong lab

```http
PUT /lab_lucene_translog_003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1",
    "index.translog.durability": "request"
  },
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "customer": { "type": "text" },
      "amount": { "type": "double" },
      "status": { "type": "keyword" }
    }
  }
}
```

Index có một shard và không có replica để dễ quan sát. `refresh_interval=-1` tắt **refresh định kỳ**; chỉ sử dụng trong bài lab ngắn. Thiết lập này không cấm tuyệt đối mọi refresh từ các nguồn khác trong Elasticsearch. `index.translog.durability=request` là cài đặt mặc định và được khai báo rõ để người học quan sát ý nghĩa của nó.

### 7.3. Ghi một document, so sánh GET và search

```http
PUT /lab_lucene_translog_003/_doc/order-1001?refresh=false
{
  "order_id": "order-1001",
  "customer": "Nguyen An",
  "amount": 125000,
  "status": "new"
}

GET /lab_lucene_translog_003/_doc/order-1001

GET /lab_lucene_translog_003/_search
{
  "query": {
    "term": {
      "order_id": "order-1001"
    }
  }
}
```

Quan sát:

- Request ghi trả `result: "created"` nếu index chưa có ID này.
- Real-time GET thường trả `found: true` ngay.
- `_search` **có thể chưa** trả document vì chưa có refresh. Đây là điểm cần hiểu, không phải một assertion cứng: Elasticsearch vẫn có những tác nhân khác tạo refresh ngay cả khi tắt refresh định kỳ.

### 7.4. Chủ động refresh, sau đó tìm kiếm lại

```http
POST /lab_lucene_translog_003/_refresh

GET /lab_lucene_translog_003/_search
{
  "query": {
    "term": {
      "order_id": "order-1001"
    }
  }
}
```

Sau khi `_refresh` thành công và shard sẵn sàng, kết quả tìm kiếm phải có document vừa ghi. Dùng `refresh=true` trên từng request cũng có thể đạt tính nhìn thấy nhanh nhưng tăng công việc refresh, nhất là khi ghi nhiều document.

### 7.5. Đọc thống kê trước/sau flush

```http
GET /lab_lucene_translog_003/_stats/translog,refresh,flush,segments?human=true

POST /lab_lucene_translog_003/_flush

GET /lab_lucene_translog_003/_stats/translog,refresh,flush,segments?human=true
```

Trong `indices.lab_lucene_translog_003.primaries` hoặc `total`, chú ý các nhóm:

| Nhóm chỉ số | Quan sát |
| --- | --- |
| `translog.operations`, `translog.size_in_bytes` | Số thao tác và dung lượng translog còn được thống kê. |
| `translog.uncommitted_operations`, `translog.uncommitted_size_in_bytes` nếu có | Thao tác/dung lượng chưa thuộc commit hiện tại. |
| `refresh.total`, `refresh.total_time_in_millis` | Số lần và tổng thời gian refresh đã ghi nhận. |
| `flush.total`, `flush.total_time_in_millis` | Số lần và tổng thời gian flush. |
| `segments.count` | Số segment còn được thống kê trong shard. |

Các con số thay đổi theo lúc quan sát, phiên bản và tác vụ nền. **Không** kỳ vọng sau `_flush` số lượng toàn bộ translog phải bằng 0: Elasticsearch có thể giữ generation cho các yêu cầu khác. Không suy ra tính bền vững từ một số đo đơn lẻ của `segments.count`.

Có thể xem cấu hình hiệu lực:

```http
GET /lab_lucene_translog_003/_settings?include_defaults=true
```

Phản hồi có thể khá dài; tìm `refresh_interval` và `translog.durability` trong các setting của index.

### 7.6. Khôi phục refresh tự động và dọn dữ liệu lab

```http
PUT /lab_lucene_translog_003/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Giá trị `1s` ở đây phục vụ lab theo Elasticsearch tự quản lý; nếu dùng môi trường Serverless hoặc các phiên bản/cấu hình khác, nên khôi phục giá trị mặc định/phù hợp của nền tảng thay vì áp dụng máy móc.

Khi **đã chắc chắn** index `lab_lucene_translog_003` chỉ chứa dữ liệu thực hành của mình:

```http
DELETE /lab_lucene_translog_003
```

`DELETE /{index}` xóa **toàn bộ index**, gồm document và mapping. Không sử dụng wildcard như `DELETE /*`; không xóa data directory hoặc Docker volume của Elasticsearch để dọn một bài thử nghiệm. Nếu bài được chạy lại, tạo lại index bằng bước 7.2.

> Việc chạy lại node bằng cách dừng container bình thường sau khi ghi có thể chứng minh dữ liệu vẫn tồn tại trên lưu trữ, nhưng **không phải phép thử mô phỏng mất điện đột ngột** và không chứng minh một cấu hình durability cụ thể sẽ bảo vệ mọi loại sự cố. Bài này tập trung quan sát API, không chủ động gây crash hoặc phá hỏng file.

## 8. Theo dõi hiệu năng và cảnh báo khi ghi dữ liệu

Khi một ứng dụng ghi hàng triệu document, độ trễ có thể tới từ phân tích văn bản, giới hạn indexing buffer, hoạt động refresh/merge, I/O translog hoặc việc replica theo kịp primary. Nên xem nhiều chỉ số cùng nhau:

| Dấu hiệu | Hướng phân tích hợp lý |
| --- | --- |
| `indexing_pressure` cao hoặc request bị từ chối | Kiểm tra mức ghi, batching, số shard, heap, tài nguyên node và write thread pool. |
| Thời gian `refresh` tăng, nhiều segment nhỏ | Xem `refresh_interval`, tần suất ghi và chi phí searcher; hạn chế ép `refresh=true` liên tục. |
| `flush` lâu hoặc translog tăng kéo dài | Xem áp lực I/O, tình trạng ổ đĩa, tốc độ ghi/commit và các vấn đề shard recovery. |
| Thời gian replay/recovery kéo dài | Xem lượng thao tác chưa commit, kích thước translog, tài nguyên ổ đĩa và trạng thái shard allocation. |
| Search chưa thấy document vừa ghi nhưng GET thấy | Kiểm tra `refresh_interval` và lựa chọn `refresh` trên request, không vội kết luận mất dữ liệu. |
| Ghi trả lỗi `429` hoặc timeout | Xem backpressure/rejections, dùng batching và retry có kiểm soát; retry với ID cố định khi có thể. |

Các API hữu ích để điều tra (đều chỉ đọc):

```http
GET /_nodes/stats/indices,fs,jvm,indexing_pressure?human=true

GET /lab_lucene_translog_003/_stats/indexing,translog,refresh,flush,merge,segments?human=true

GET /_cat/shards/lab_lucene_translog_003?v

GET /_cluster/health/lab_lucene_translog_003?pretty
```

Thực hiện những request này **trước khi dọn index** ở bước 7.6. Tên metric và cấu trúc JSON có thể khác theo phiên bản; kiểm tra response thực tế và tài liệu API của phiên bản đang dùng.

## 9. Những lựa chọn cấu hình và đánh đổi

| Lựa chọn | Lợi ích có thể có | Đánh đổi/cảnh báo |
| --- | --- | --- |
| Giữ `index.translog.durability=request` | An toàn hơn cho ghi đã được xác nhận | Cần đồng bộ translog theo yêu cầu; phụ thuộc đặc tính I/O và replication. |
| Chọn `async` | Có thể giảm chi phí đồng bộ cho workload chấp nhận mất dữ liệu | Có thể mất cả ghi đã trả thành công khi gặp sự cố. |
| Tăng `refresh_interval` trong giai đoạn bulk ingest | Có thể giảm overhead tạo searcher và segment nhỏ | Dữ liệu tìm kiếm được muộn hơn; không phù hợp yêu cầu đọc tức thì. |
| Dùng `refresh=wait_for` ở thao tác cần read-after-write qua search | Chỉ trả về sau khi refresh nhìn thấy ghi | Có thể tăng độ trễ; đặc biệt cần cẩn thận nếu đã tắt refresh định kỳ. |
| Tăng indexing buffer cấp node | Có thể giúp workload ghi cường độ cao nếu buffer đang là nút thắt | Dùng thêm heap, tác động tới GC/tài nguyên khác, phải đo đạc; không bảo đảm tăng throughput. |
| Gọi `_flush` thủ công liên tục | Có thể làm giảm lượng translog cần replay ở một thời điểm | Tốn I/O/CPU, thường không cần vì Elasticsearch tự flush; không làm index tự an toàn hơn snapshot. |

Không đưa một công thức cấu hình chung cho mọi hệ thống. Batch size, tốc độ ingest, dữ liệu text hay vector, số shard, replica, heap và loại ổ đĩa làm thay đổi điểm tối ưu. Trong Java hoặc Spring Data Elasticsearch, client nên gửi request có ID ổn định và chỉ dùng `refresh=wait_for` nơi nghiệp vụ thật sự cần query thấy dữ liệu ngay; không mặc định ép refresh sau mỗi thao tác.

## 10. Các hiểu lầm thường gặp

**“HTTP 201 nghĩa là _search phải thấy ngay.”** Không đúng. HTTP báo kết quả ghi; `refresh` quyết định search visibility. Real-time GET theo ID thường nhìn thấy ghi trước.

**“Refresh là ghi toàn bộ dữ liệu bền vững xuống ổ đĩa.”** Không đúng. Refresh mở segment cho tìm kiếm; tính bền vững của ghi chưa được Lucene commit phụ thuộc translog và cơ chế durability.

**“Flush đồng nghĩa với fsync translog.”** Không đúng. `fsync` translog và `flush` Elasticsearch là hai thao tác ở các cấp khác nhau; flush gồm Lucene commit và vòng đời translog.

**“Đã có replica thì có thể bật async mà không lo mất dữ liệu.”** Không có bảo đảm chung như vậy. Các replica cũng phải tuân theo cơ chế ghi và độ bền vững tương ứng; nhiều bản sao không thay thế chính sách snapshot/restore.

**“Số translog operations sau flush bắt buộc là 0.”** Không có quy tắc đó. Các generation có thể được giữ lại phục vụ khôi phục và lịch sử thao tác; thống kê thay đổi trong lúc node hoạt động.

**“Có thể copy file translog rồi chép sang index khác.”** Không đúng và không được hỗ trợ làm phương án backup/migration. Dùng snapshot/restore, reindex hoặc API phù hợp.

## 11. Bài tập tự kiểm tra

1. **Giải thích đường ghi:** vẽ mối liên hệ giữa primary shard, indexing buffer, translog, refresh và flush; xác định thao tác nào giúp `_search` thấy document và thao tác nào là ranh giới Lucene commit.
2. **Phân biệt hai kiểu đọc:** sau khi index với `refresh=false`, giải thích vì sao `GET /_doc/id` có thể trả document trong khi `_search` chưa thấy.
3. **Dự đoán sau sự cố:** giả sử có ba thao tác đã được xác nhận từ Lucene commit trước đó. Mô tả khác biệt rủi ro giữa `durability=request` và `durability=async` khi node mất điện trước lần sync nền.
4. **Quan sát số liệu:** ghi thêm ba document có ID cố định vào index lab, đọc `_stats/translog,refresh,flush` trước và sau `_refresh`, `_flush`. Giải thích vì sao không thể xác định chính xác số operation phải replay chỉ từ một lần xem `segments.count`.
5. **Thiết kế ứng dụng:** với API tạo giao dịch phải chắc chắn và dashboard phân tích chấp nhận trễ vài giây, chọn chính sách durability, refresh và số replica phù hợp; nêu rủi ro và đề xuất cách kiểm thử.

**Tiêu chí hoàn thành:** người học không đánh đồng acknowledgment với search visibility, mô tả được lý do tồn tại của translog, giải thích được replay từ Lucene commit gần nhất, biết đọc các API quan sát và không sử dụng flush hay copy data directory làm phương án thay thế snapshot.

## 12. Tài liệu chính thức để đối chiếu

- [Elastic — Indexing buffer settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-buffer-settings)
- [Elastic — Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Elastic — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)
- [Elastic — Get index statistics API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-stats)
- [Elastic — Get document API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-get)

Các chi tiết về giá trị mặc định, tên setting và cấu trúc thống kê cần được kiểm tra với **phiên bản Elasticsearch đang chạy**, đặc biệt khi chuyển giữa Elastic Stack tự quản lý và Elastic Cloud Serverless.
