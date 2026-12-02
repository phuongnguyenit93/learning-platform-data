# Refresh, flush và commit khác nhau như thế nào?

Elasticsearch lập chỉ mục và tìm kiếm document bằng các cấu trúc của **Apache Lucene**, nhưng đồng thời phải đáp ứng hai yêu cầu không hoàn toàn giống nhau: **document mới sớm xuất hiện trong kết quả tìm kiếm** và **dữ liệu được phục hồi an toàn khi node gặp sự cố**. Hai yêu cầu này dẫn đến ba khái niệm dễ nhầm: **refresh**, **flush** và **commit**.

Trong chương **Lucene và lưu trữ** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, việc hiểu ba cơ chế này giúp giải thích độ trễ *near real-time* của Query DSL, giới hạn của một yêu cầu ghi thành công, hiệu năng bulk indexing, quá trình phục hồi shard và cách chọn cấu hình phù hợp khi ứng dụng Java hoặc Spring Data Elasticsearch kết nối đến cluster. Kiến thức cũng hữu ích khi vận hành shard, làm việc với aggregation, vector search và xây dựng chính sách sao lưu.

## 1. Câu trả lời cốt lõi

- **Refresh:** đưa các thay đổi đã lập chỉ mục vào **searcher** mới để truy vấn tìm kiếm có thể thấy chúng. Refresh không yêu cầu một **Lucene commit** bền vững xuống đĩa.
- **Commit (Lucene commit):** tạo một **điểm cam kết nhất quán trên lưu trữ** của chỉ mục Lucene, gồm những segment có thể dùng để mở lại chỉ mục sau sự cố.
- **Flush (Elasticsearch flush):** yêu cầu Elasticsearch **thực hiện Lucene commit và bắt đầu một thế hệ translog mới**, qua đó giảm lượng thao tác phải phát lại từ transaction log trong quá trình phục hồi.

Như vậy, **refresh phục vụ khả năng nhìn thấy của search**, còn **flush/commit gắn với điểm lưu trữ bền vững và phục hồi**. Elasticsearch tự động thực hiện cả refresh lẫn flush theo cơ chế phù hợp; phần lớn ứng dụng không cần gọi thủ công sau mỗi lần ghi.

| Câu hỏi | Refresh | Lucene commit | Elasticsearch flush |
| --- | --- | --- | --- |
| Mục đích trực tiếp | Làm thay đổi mới có thể tìm qua search | Tạo điểm nhất quán, bền vững cho Lucene index | Lưu phần thay đổi chưa commit vào Lucene và tiến tới thế hệ translog mới |
| Công việc tiêu biểu | Ghi/mở segment mới cho searcher; làm mới view tìm kiếm | Đồng bộ dữ liệu Lucene cần thiết và ghi commit point | Thực hiện Lucene commit, chuyển translog generation |
| Bảo đảm `_search` thấy thay đổi mới? | Có, đối với các thay đổi được refresh hoàn tất | Không phải API/cơ chế dùng để hứa hẹn search visibility | Không nên dùng thay refresh để chờ search visibility |
| Có phải điều kiện để thao tác ghi được xác nhận? | Không | Không bắt buộc mỗi request có một Lucene commit | Không |
| Chi phí nếu gọi quá thường xuyên | Nhiều segment nhỏ, tăng chi phí mở searcher và tìm kiếm | I/O và đồng bộ dữ liệu xuống đĩa | I/O, commit, quản lý translog |
| Điều khiển thường gặp | `POST /index/_refresh`; `refresh` trên request ghi | Nội bộ Lucene; không có `POST /index/_commit` tương ứng | `POST /index/_flush` |

**Một từ “commit” có hai ngữ cảnh:** *Lucene commit* là điểm cam kết của dữ liệu chỉ mục; *translog commit* trong tài liệu về durability là việc `fsync` và xác nhận checkpoint của transaction log. Hai thao tác này **khác nhau** và cần được phân biệt khi phân tích rủi ro mất dữ liệu.

## 2. Các thành phần lưu trữ liên quan

Trước khi tìm hiểu từng thao tác, cần nắm cấu trúc cơ bản:

| Thành phần | Nhiệm vụ | Liên hệ với refresh/flush |
| --- | --- | --- |
| **Indexing buffer** | Chứa những thay đổi đang được Lucene xử lý trong bộ nhớ | Refresh có thể đưa nội dung buffer thành segment cho search |
| **Lucene segment** | Cấu trúc chỉ mục với postings, stored fields, doc values và các dữ liệu phục vụ tìm kiếm | Segment mới có thể được mở cho search trước khi có commit |
| **Filesystem cache** | Bộ nhớ đệm của hệ điều hành cho file được ghi/đọc | Segment có thể được searcher mở từ cache trước khi được đồng bộ bền vững |
| **Lucene commit point** | Danh sách tập file/segment tạo thành trạng thái Lucene nhất quán | Do quá trình commit tạo ra, giúp mở lại index |
| **Translog (transaction log)** | Ghi lại các thao tác chưa được bảo đảm trong Lucene commit | Có thể được replay để khôi phục sau crash; flush tạo generation mới |
| **Searcher / reader** | Phiên bản nhìn thấy của dữ liệu phục vụ truy vấn | Refresh mở reader/searcher với các thay đổi mới |

Một shard Elasticsearch dùng một Lucene index ở bên dưới và có translog tương ứng. Các **primary shard** và **replica shard** là các bản sao shard phân tán trên data node, mỗi bản sao có cơ chế ghi và khôi phục riêng. Chi tiết có thể thay đổi theo phiên bản và công nghệ lưu trữ, nhưng ranh giới giữa **search visibility**, **durability** và **recovery** vẫn là mô hình đúng để suy luận.

### 2.1. Vì sao cần translog?

Lucene commit tương đối tốn chi phí. Nếu Elasticsearch phải thực hiện một Lucene commit bền vững cho từng document, tốc độ ghi sẽ bị ảnh hưởng nặng. Thay vào đó, Elasticsearch dùng **translog** để ghi nhận những thao tác chưa được đưa vào một Lucene commit an toàn.

Khi node phải khôi phục một shard, nó có thể nạp trạng thái Lucene từ **commit point gần nhất** và **phát lại các thao tác hợp lệ còn cần thiết trong translog**. Translog giúp giảm sự phụ thuộc vào việc commit Lucene liên tục.

Không vì thế mà có thể coi translog là một cơ chế backup. Translog chủ yếu phục vụ tính bền vững và khôi phục hoạt động của shard; để phục hồi trước xóa nhầm, lỗi logic hoặc sự cố diện rộng vẫn cần **snapshot** và quy trình khôi phục được kiểm thử.

## 3. Refresh: từ document đã ghi sang document có thể tìm kiếm

**Refresh** làm các thay đổi mới của một hoặc nhiều shard trở nên nhìn thấy được qua **search**. Ở tầng Lucene, dữ liệu có thể được ghi thành segment và mở bởi searcher mới **mà chưa cần full commit xuống đĩa**. Đây là cơ sở của tìm kiếm **near real-time (NRT)**.

Hình dung một document sản phẩm vừa được ghi:

~~~text
PUT /products/_doc/p-42
       |
       v
Primary shard: cập nhật Lucene + ghi translog
       |
       +--> HTTP ghi thành công (theo điều kiện durability/replication)
       |
       +--> Chưa chắc thấy qua _search
                         |
                    [REFRESH]
                         |
                         v
                Searcher nhìn thấy document
~~~

**Request index thành công không đồng nghĩa với việc `_search` đã thấy document ngay trong khoảnh khắc nhận phản hồi.** Điều này cũng đúng với `update` và `delete`: truy vấn tìm kiếm có thể còn nhìn thấy trạng thái cũ cho đến khi một refresh phù hợp hoàn tất.

### 3.1. Cấu hình refresh interval

Setting `index.refresh_interval` điều khiển chu kỳ refresh nền của index. Trên Elastic Stack truyền thống, giá trị mặc định thường là **1 giây** đối với shard đang có hoạt động tìm kiếm; Elastic Cloud Serverless có mặc định khác, thường là **5 giây**. Khi không đặt setting một cách tường minh, các shard không nhận search/get trong một khoảng thời gian có thể được xem là **search idle** và được tối ưu bằng cách không refresh nền cho đến khi có search mới.

Ví dụ thay chu kỳ thành 30 giây:

~~~http
PUT /products/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "30s"
  }
}
~~~

Tăng interval có thể cải thiện thông lượng ghi vì giảm số lần refresh, nhưng đổi lại là **độ trễ nhìn thấy qua search** có thể cao hơn. Đặt `index.refresh_interval: -1` tắt refresh **định kỳ**, không phải mọi cơ chế refresh: một số thao tác nội bộ hoặc lệnh thủ công vẫn có thể tạo refresh.

### 3.2. Ba cách kiểm soát refresh khi ghi

Các API Index, Update, Delete và Bulk hỗ trợ tham số `refresh`:

| Tham số | Ý nghĩa | Tình huống |
| --- | --- | --- |
| Mặc định / `refresh=false` | Không yêu cầu hành động refresh đặc biệt cho request này | Ghi thông thường, bulk indexing |
| `refresh=wait_for` | Chờ đến khi một refresh làm thay đổi của request có thể tìm kiếm được, rồi trả phản hồi | Workflow cần “ghi rồi tìm” |
| `refresh=true` | Yêu cầu refresh các shard liên quan ngay sau thao tác | Kiểm thử hoặc trường hợp thật sự cần nhìn thấy ngay |

~~~http
# Ghi bình thường
PUT /products/_doc/p-42?refresh=false
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth",
  "category": "audio"
}

# Ghi rồi đợi dữ liệu trở nên tìm kiếm được
PUT /products/_doc/p-43?refresh=wait_for
Content-Type: application/json

{
  "name": "Loa di động",
  "category": "audio"
}
~~~

`refresh=wait_for` thông thường **đợi một refresh xảy ra**, không chủ động ép một refresh ngay như `refresh=true`. Khi thiếu refresh định kỳ hoặc gặp giới hạn listener, hành vi thực tế có thể khác; cần đọc tài liệu phiên bản tương ứng và tránh để request treo chờ vô hạn trong ứng dụng.

Đừng gắn `refresh=true` vào mọi request chỉ vì muốn giao diện cập nhật nhanh: refresh quá thường xuyên dễ tạo segment nhỏ và làm giảm hiệu năng index/search/merge. Với workflow thông thường, nên dùng mặc định; chỉ chọn `wait_for` khi nghiệp vụ yêu cầu.

### 3.3. Realtime GET không giống search

Elasticsearch **GET theo document ID** có cơ chế đọc thời gian thực theo mặc định và có thể lấy phiên bản mới trực tiếp từ dữ liệu đang ghi/translog **ngay cả trước refresh**. Ngược lại, `_search` dựa trên searcher/segment đã được refresh.

Do đó, hai quan sát sau **có thể cùng đúng**:

~~~http
GET /products/_doc/p-42
# Có thể thấy document mới, dù chưa refresh

GET /products/_search
# Có thể chưa thấy document vừa ghi nếu chưa refresh
~~~

Đây không phải bằng chứng ghi dữ liệu bị mất. Cần kiểm tra độ trễ refresh và loại API đọc, thay vì lập tức gọi `_flush` hoặc reindex.

## 4. Lucene commit: điểm lưu trữ nhất quán để phục hồi

**Lucene commit** tạo một trạng thái bền vững của Lucene index với danh sách file/segment nhất quán. Việc commit liên quan đến đồng bộ các file cần thiết và ghi commit point, thường được biểu diễn bằng metadata như file `segments_N`.

Trước commit, searcher có thể nhìn thấy segment qua filesystem cache, nhưng segment đó chưa chắc thuộc một điểm commit bền vững để dùng khi mở lại index sau crash. Sau commit, trạng thái Lucene được mô tả bởi commit point có thể được dùng làm mốc khôi phục.

~~~text
Segment A (đã có trong commit cũ)
Segment B (mới, có thể đã được refresh cho search)
                  |
          [LUCENE COMMIT]
                  |
                  v
Commit point mới: A + B và metadata nhất quán
~~~

Điểm cần tránh:

- **Commit không đồng nghĩa “mỗi API ghi HTTP thành công”.** Elasticsearch không phải lúc nào cũng Lucene-commit sau từng request.
- **Commit không đồng nghĩa “refresh”.** Refresh phục vụ phiên bản searcher; commit phục vụ điểm dữ liệu bền vững.
- **Commit không đồng nghĩa “backup”.** Một commit vẫn nằm trong cùng phạm vi lưu trữ và rủi ro với shard; snapshot mới là cơ chế sao lưu để phục hồi.
- **Commit không đồng nghĩa segment merge.** Merge gộp những segment để tối ưu cấu trúc; nó có cơ chế và mục tiêu khác với commit.

### 4.1. Hai nghĩa của “commit” trong tài liệu Elasticsearch

Tài liệu về `index.translog.durability` dùng cụm **fsync and commit the translog**. Đây là việc đồng bộ/xác nhận các thao tác trong **translog**, khác với việc tạo **Lucene commit point** cho dữ liệu chỉ mục.

Vì vậy:

| Cụm từ | Đối tượng | Tác dụng |
| --- | --- | --- |
| **Translog fsync/commit** | Transaction log và checkpoint liên quan | Giúp những thao tác đã ghi vào translog bền vững theo cấu hình durability |
| **Lucene commit** | Các segment/file của Lucene index | Tạo điểm nhất quán bền vững của dữ liệu chỉ mục |
| **Elasticsearch flush** | Tập hợp thao tác trên Lucene index và translog | Tiến hành Lucene commit và bắt đầu translog generation mới |

Không có REST endpoint chung **`POST /products/_commit`** để ứng dụng trực tiếp tạo Lucene commit sau từng document. Elasticsearch quản lý điểm commit thông qua cơ chế flush nội bộ và API flush.

## 5. Flush: Lucene commit cộng với vòng đời translog

Trong Elasticsearch, **flush** là quá trình đưa những thay đổi chưa được commit an toàn vào một **Lucene commit** và bắt đầu một **thế hệ translog mới**. Khi các thế hệ translog cũ không còn cần thiết cho phục hồi/đồng bộ, Elasticsearch có thể xóa chúng.

~~~mermaid
flowchart TD
    A["Write: Lucene indexing + translog"] --> B["Translog có những thao tác chưa thuộc Lucene commit"]
    B --> C["Elasticsearch FLUSH"]
    C --> D["Lucene commit point mới"]
    C --> E["Translog generation mới"]
    D --> F["Phục hồi có thể bắt đầu từ commit mới"]
    E --> G["Các generation cũ được dọn khi không còn cần"]
~~~

Nếu không bao giờ flush, translog có thể tích lũy rất nhiều thao tác; khi cần khôi phục shard, Elasticsearch phải replay một lịch sử lớn hơn. Vì vậy flush được **thực hiện tự động trong nền** dựa trên điều kiện và giới hạn về translog, cân bằng giữa chi phí commit và thời gian phục hồi.

### 5.1. API flush

~~~http
# Yêu cầu flush một index
POST /products/_flush

# Yêu cầu flush tất cả index được phép truy cập
POST /_flush
~~~

Flush thủ công hiếm khi cần trong ứng dụng bình thường. Nó có thể phù hợp trong một số quy trình bảo trì/đo đạc có kiểm soát, nhưng **không nên gọi sau mỗi lần index, bulk hay update**: chi phí I/O không cần thiết có thể làm giảm thông lượng.

`_flush` **không phải API chờ dữ liệu xuất hiện trong kết quả tìm kiếm**. Nếu mục tiêu của ứng dụng là “vừa ghi xong thì truy vấn phải thấy”, hãy tìm hiểu `refresh=wait_for` hoặc `_refresh`.

### 5.2. Flush không thay thế snapshot

Ví dụ một ứng dụng xóa nhầm hàng nghìn document rồi flush. Lucene commit mới có thể ghi nhận việc xóa; không có gì bảo đảm tài liệu xóa nhầm sẽ quay trở lại chỉ nhờ một commit. **Snapshot** là cơ chế backup/recovery độc lập, cần được thiết kế và kiểm thử theo yêu cầu lưu giữ dữ liệu.

Replica cũng không thay backup: lỗi thao tác logic được nhân bản có thể xuất hiện trên cả primary và replica.

## 6. Trình tự thời gian khi ghi một document

Giả sử một index tồn tại và ứng dụng ghi document `p-7`. Sơ đồ minh họa tiến trình logic, không phải lịch trình hệ thống cố định:

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant ES as Elasticsearch shard
    participant TL as Translog
    participant L as Lucene
    participant S as Searcher
    App->>ES: PUT /products/_doc/p-7
    ES->>L: Cập nhật index buffer
    ES->>TL: Ghi operation
    TL-->>ES: Durable theo chế độ translog
    ES-->>App: Ack khi đủ điều kiện
    Note over S: _search có thể chưa thấy p-7
    ES->>L: Refresh: mở segment/searcher mới
    L-->>S: View mới có p-7
    Note over S: _search nhìn thấy p-7
    ES->>L: Flush: tạo Lucene commit
    ES->>TL: Bắt đầu thế hệ translog mới
    Note over ES,TL: Giảm thao tác phải replay khi phục hồi
~~~

Nhìn theo **thời điểm**:

| Mốc | Những gì có thể đúng | Những gì chưa thể kết luận |
| --- | --- | --- |
| T0: ghi chưa được ack | Operation đang xử lý, có thể chưa được lưu đủ | Chưa có cam kết thành công của API |
| T1: API index trả thành công | Operation đã đáp ứng điều kiện ghi/durability/replication của request | `_search` đã thấy ngay hoặc đã có Lucene commit |
| T2: refresh hoàn tất | Searcher mới nhìn thấy các thay đổi được refresh | Dữ liệu đã có Lucene commit hoặc có thể bỏ translog |
| T3: flush hoàn tất | Đã tạo điểm Lucene commit mới và tiến tới generation translog mới | Cluster có snapshot hoặc an toàn trước xóa nhầm |

Các bước trong thực tế **có thể xen kẽ** do Elasticsearch chạy refresh, flush, merge, replication và các tác vụ nền độc lập. Refresh nhiều lần trước một flush là bình thường; flush tự động có thể xảy ra mà ứng dụng không gọi API.

## 7. Durability: vì sao ghi thành công chưa cần Lucene commit?

Elasticsearch có cơ chế **translog durability** riêng. Setting quan trọng:

~~~yaml
index.translog.durability: request
~~~

Theo hành vi mặc định của chế độ **`request`**, Elasticsearch chỉ xác nhận yêu cầu ghi sau khi translog đã được **fsync/commit** theo điều kiện áp dụng cho primary và replica được phân bổ. Đây là lý do Elasticsearch có thể xác nhận request mà **chưa cần Lucene commit cho từng request**.

Chế độ khác là **`async`**:

~~~yaml
# Ví dụ để giải thích, không phải cấu hình khuyến nghị mặc định
index.translog.durability: async
~~~

Với `async`, Elasticsearch thực hiện đồng bộ translog theo khoảng thời gian `index.translog.sync_interval`. Nếu shard/node hoặc hệ thống gặp sự cố trước lần đồng bộ tiếp theo, một số thao tác **đã được ack vẫn có thể mất**. Bởi vậy, chỉ cân nhắc chế độ này khi nghiệp vụ hiểu và chấp nhận đánh đổi về rủi ro mất dữ liệu.

| Tình huống | `durability=request` (mặc định) | `durability=async` |
| --- | --- | --- |
| Ghi được ack, chưa refresh | Translog đã được đồng bộ theo điều kiện của request; có thể replay khi recovery | Vẫn có khả năng mất thao tác nếu translog chưa được đồng bộ |
| Đã refresh, chưa flush | Search đã thấy, còn dựa vào translog/điểm commit để phục hồi | Nhìn thấy qua search không xóa được rủi ro mất dữ liệu chưa fsync |
| Đã flush thành công | Lucene có commit point mới, giảm lịch sử translog cần replay | Commit Lucene tạo mốc lưu trữ nhưng không biến setting async thành an toàn cho mọi request kế tiếp |

**Lưu ý về phạm vi bảo đảm:** tính bền vững vẫn phụ thuộc vào hệ điều hành, phần cứng, filesystem, phân bố replica, quy trình khôi phục và loại sự cố. Không diễn giải `durability=request` thành bảo đảm tuyệt đối trước mọi mất mát dữ liệu vật lý hoặc lỗi ứng dụng.

## 8. Thực hành bằng REST API

Bài lab dưới đây giúp quan sát khác biệt giữa thao tác ghi, search visibility và flush. Thực hiện trên **cluster thử nghiệm**, không chỉnh settings của index đang phục vụ người dùng.

### Bước 1. Tạo index với refresh nền bị tắt để quan sát

~~~http
PUT /lab-refresh-flush
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "-1"
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}
~~~

`number_of_replicas: 0` chỉ để thực hành trên một node. Một bản sao shard không có replica **không có khả năng chịu lỗi node**. `refresh_interval: -1` tắt chu kỳ refresh nền; nó **không bảo đảm tuyệt đối** rằng sẽ không có refresh nào khác xảy ra.

### Bước 2. Ghi một document và đọc bằng hai API

~~~http
PUT /lab-refresh-flush/_doc/doc-1?refresh=false
Content-Type: application/json

{
  "title": "Lucene và Elasticsearch",
  "category": "search"
}

GET /lab-refresh-flush/_doc/doc-1

GET /lab-refresh-flush/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Sau khi ghi thành công, **GET theo ID có thể thấy ngay** document. `_search` **có thể chưa thấy** khi chưa có refresh; kết quả của lab còn phụ thuộc những refresh khác do hệ thống thực hiện. Đây là thí nghiệm về tính gần thời gian thực, không phải test luôn trả cùng số hit trong mọi môi trường.

### Bước 3. Chủ động refresh và kiểm tra search

~~~http
POST /lab-refresh-flush/_refresh

GET /lab-refresh-flush/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": "Lucene"
    }
  }
}
~~~

Sau refresh hoàn tất, truy vấn `match` sẽ có thể trả document vừa ghi, giả sử không có thao tác xóa hay cập nhật xung đột. Từ đó kết luận **refresh quyết định search visibility**, không suy ra rằng đã có Lucene commit.

### Bước 4. Flush và quan sát các thống kê

~~~http
POST /lab-refresh-flush/_flush

GET /lab-refresh-flush/_stats/refresh,flush,translog

GET /_cat/segments/lab-refresh-flush?v
~~~

`_stats` hỗ trợ quan sát thống kê refresh/flush/translog của index; CAT segments cho biết các segment đang được quản lý. Số đếm và dung lượng có thể khác nhau theo trạng thái nền của cluster. **Không suy ra sự tồn tại hay kích thước một commit point chỉ bằng số segment hiển thị**.

### Bước 5. Khôi phục refresh thông thường

~~~http
PUT /lab-refresh-flush/_settings
Content-Type: application/json

{
  "index": {
    "refresh_interval": "1s"
  }
}
~~~

`1s` là ví dụ cho một môi trường Elastic Stack thông thường; môi trường Serverless hoặc phiên bản khác có thể có mặc định và giới hạn riêng. Nếu không cần giữ dữ liệu lab, có thể xóa index thử nghiệm sau khi xác nhận đúng tên index và hoàn tất bài tập.

## 9. Khi nào nên điều chỉnh refresh và flush?

| Nhu cầu | Quyết định thường phù hợp | Lý do |
| --- | --- | --- |
| Ghi nhiều, không cần tìm ngay | Giữ `refresh=false`, dùng Bulk API và cơ chế refresh nền | Giảm thao tác refresh không cần thiết |
| Ghi rồi phải tìm ngay trong cùng luồng nghiệp vụ | Cân nhắc `refresh=wait_for` tại điểm cần thiết | Chờ search visibility thay vì ép refresh thường xuyên |
| Import dữ liệu rất lớn, ít search | Cân nhắc tăng refresh interval có kiểm soát | Cải thiện thông lượng lập chỉ mục |
| Dữ liệu phải thấy ngay trong một test cụ thể | Gọi `_refresh` hoặc `refresh=true` khi thực sự cần | Làm điều kiện kiểm thử rõ ràng |
| Translog tăng, cần hiểu thời gian recovery | Quan sát thống kê và cơ chế flush tự động | Flush quản lý commit/translog, không phải độ trễ search |
| Muốn bảo vệ dữ liệu trước sự cố | Giữ durability phù hợp, thiết kế replica và snapshot | Refresh/flush đơn lẻ không thay thế kế hoạch an toàn dữ liệu |

**Không tối ưu bằng cách flush thủ công liên tục.** Elasticsearch vốn đã tự flush. Nếu recovery chậm, cần xem kích thước translog, số shard, I/O, tài nguyên node, replica và nguyên nhân restart; gọi flush bừa bãi có thể làm tăng chi phí mà không giải quyết gốc rễ.

**Không giảm refresh interval tới mức quá nhỏ chỉ để giao diện trông nhanh hơn.** Độ trễ người dùng cảm nhận còn chịu ảnh hưởng từ đồng bộ dữ liệu ứng dụng, ingest pipeline, thread pool, queue, query latency và caching. Cần đo cả p95/p99, thông lượng indexing và mức tiêu thụ tài nguyên.

## 10. Các hiểu lầm thường gặp

**Hiểu lầm 1: “Index API trả HTTP 200/201 thì `_search` bắt buộc thấy document”.** Phản hồi ghi và khả năng nhìn thấy qua search là hai mốc khác nhau. Hãy kiểm tra refresh.

**Hiểu lầm 2: “Gọi `_flush` để ép document xuất hiện trong search”.** Flush dùng cho Lucene commit và translog. Nếu ứng dụng cần search visibility, dùng cơ chế refresh phù hợp.

**Hiểu lầm 3: “Refresh ghi dữ liệu bền vững xuống đĩa”.** Refresh có thể mở segment từ filesystem cache khi chưa full commit. Tính bền vững của thao tác chưa commit ở Lucene dựa vào translog và cấu hình durability.

**Hiểu lầm 4: “Commit là một yêu cầu ứng dụng cần gọi sau mỗi `PUT`”.** Lucene commit được Elasticsearch quản lý; không có API commit của ứng dụng tương đương transaction commit trong RDBMS.

**Hiểu lầm 5: “`durability=async` an toàn vì document đã được refresh”.** Search visibility không bảo đảm translog đã được fsync; một số thao tác đã ack có thể mất khi gặp crash.

**Hiểu lầm 6: “Có Lucene commit/replica thì không cần snapshot”.** Commit chỉ là điểm lưu trữ cục bộ của Lucene; replica sao chép thay đổi. Xóa nhầm, sai logic, sự cố diện rộng hoặc hỏng môi trường vẫn cần kế hoạch backup/restore.

**Hiểu lầm 7: “Refresh, flush và merge là một”.** Refresh cập nhật searcher; flush tạo Lucene commit và thế hệ translog; merge kết hợp các segment để tối ưu cấu trúc. Chúng có thể ảnh hưởng lẫn nhau về I/O nhưng không cùng chức năng.

## 11. Bài tập và tình huống kiểm tra

1. **Document `p-100` đã được Index API xác nhận thành công, nhưng `_search` chưa trả về.** Nêu ít nhất hai nguyên nhân hợp lý và giải thích vì sao gọi `_flush` không phải cách xử lý trực tiếp nhất.
2. **Ứng dụng ghi hàng triệu log, không cần tìm trong 20 giây đầu.** Bạn sẽ đánh đổi refresh interval như thế nào? Vì sao vẫn phải quan sát độ trễ search và CPU/heap?
3. **Một node crash sau khi API ghi đã ack, trước refresh, trước flush.** Với `index.translog.durability=request`, hệ thống dựa vào thành phần nào để phục hồi các thao tác chưa thuộc Lucene commit?
4. **Node dùng `durability=async` rồi crash sau khi ghi được ack.** Vì sao khả năng mất thao tác không phụ thuộc hoàn toàn vào việc đã refresh hay chưa?
5. **Một kỹ sư gọi `POST /products/_flush` sau từng request ghi.** Nêu tác hại về hiệu năng và trình bày cơ chế mà Elasticsearch vốn sử dụng để quản lý translog.
6. **Một index vừa được flush thành công nhưng bị xóa nhầm.** Vì sao cần snapshot thay vì trông chờ “rollback commit” như cách hiểu về giao dịch cơ sở dữ liệu?

## 12. Bảng ghi nhớ cho ứng dụng Java/Spring

Khi lập trình bằng **Elasticsearch Java API Client** hoặc **Spring Data Elasticsearch**, hãy gắn mỗi nhu cầu với thao tác phù hợp:

| Mong muốn của ứng dụng | Cơ chế nên tìm hiểu |
| --- | --- |
| Ghi document, cho phép search nhìn thấy theo chu kỳ bình thường | Index/Update/Delete/Bulk mặc định |
| Ghi xong rồi search trong một luồng kiểm thử/UX | `refresh=wait_for`, hoặc refresh thủ công khi có lý do |
| Đọc ngay một document theo ID | Realtime GET và ngữ nghĩa đọc của API |
| Tăng thông lượng nạp dữ liệu | Bulk, refresh interval, shard/indexing settings và đo hiệu năng |
| Hạn chế replay khi phục hồi shard | Flush tự động, trạng thái translog, Lucene commit |
| Giảm mất dữ liệu do crash | Translog durability, replica và hạ tầng lưu trữ |
| Phục hồi sau xóa nhầm/hỏng dữ liệu | Snapshot/restore được kiểm tra định kỳ |

**Công thức nhớ:**

> **Refresh = thấy khi tìm kiếm. Lucene commit = mốc chỉ mục bền vững. Elasticsearch flush = Lucene commit + thế hệ translog mới.**

Khi các lớp này được hiểu đúng, việc điều chỉnh refresh interval, phân tích recovery và lựa chọn cách ghi trong Java/Spring Data Elasticsearch trở nên có cơ sở. Điều đó giúp tối ưu chi phí lập chỉ mục và truy vấn mà vẫn giữ yêu cầu an toàn dữ liệu của hệ thống.

### Tài liệu tham khảo

- [Elastic Docs – Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search): cơ chế segment và refresh.
- [Elastic Docs – Refresh an index](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh): API refresh và tác động đến search visibility.
- [Elastic Docs – The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): phân biệt `false`, `true` và `wait_for`.
- [Elastic Docs – Flush data streams or indices](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush): flush và dọn translog.
- [Elastic Docs – Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog): `request`/`async`, fsync và recovery.
- [Elastic Docs – General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): `index.refresh_interval` và search-idle behavior.
