# Phân biệt settings tĩnh và settings có thể cập nhật của Elasticsearch index

Mỗi **index** trong Elasticsearch có tập **settings** quyết định cách chia primary shard, số replica, chu kỳ refresh, cách phân bổ shard, giới hạn truy vấn và một số hành vi lập chỉ mục. Một số settings chỉ được xác định khi index ra đời; một số khác thay đổi được ngay khi index đang phục vụ request. Nhầm lẫn giữa hai nhóm thường dẫn đến lỗi API, ngừng dịch vụ không cần thiết hoặc lựa chọn giải pháp tối ưu sai.

Bài học thuộc chương **Index và alias**, trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục document, tìm kiếm toàn văn bằng mapping/analyzer và Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Ở bài này, trọng tâm là cách **phân loại, đọc, thay đổi và kiểm chứng index settings**, đồng thời sử dụng **alias** khi cần thay index để đổi cấu trúc không chỉnh trực tiếp được.

Sau khi học, bạn có thể:

1. Phân biệt **static** và **dynamic index settings**; biết vì sao “static” không phải lúc nào cũng đồng nghĩa “vĩnh viễn không đổi”.
2. Giải thích các ví dụ `index.number_of_shards`, `index.number_of_replicas`, `index.refresh_interval`, `index.max_result_window` và `index.analysis.*`.
3. Sử dụng `GET /{index}/_settings` và `PUT /{index}/_settings`, đọc phản hồi và đưa một setting về giá trị mặc định.
4. Xác định khi nào phải **close/open** index, khi nào phải **tạo index mới + reindex + chuyển alias**.
5. Dự đoán ảnh hưởng của thay đổi cấu hình lên availability, shard allocation, độ mới dữ liệu, hiệu năng tìm kiếm và ứng dụng Java/Spring Data.

> **Phạm vi:** Ví dụ sử dụng Elasticsearch 8.19/9.x với Kibana Dev Tools Console trên **self-managed** hoặc môi trường có API tương ứng. Một số khả năng và giá trị mặc định khác ở **Elastic Cloud Serverless**. Luôn đối chiếu phân loại setting trong tài liệu **đúng phiên bản**, vì các cài đặt có thể được bổ sung, ngừng hỗ trợ hoặc thay đổi giới hạn qua các phiên bản.

## 1. Index settings là gì, và không phải là gì?

Một index là tập tài liệu logic, được chia thành các primary shards. Index settings kiểm soát cách các shard được hình thành và hoạt động. Chúng nằm trong cấu hình index, khác với nội dung document hay truy vấn.

| Khái niệm | Chức năng | API thường dùng | Ví dụ |
|---|---|---|---|
| **Index settings** | Cấu hình vận hành/cấu trúc của index | `PUT /articles/_settings`, `GET /articles/_settings` | Số primary/replica, refresh interval, index sorting |
| **Mappings** | Định nghĩa trường và cách Elasticsearch lập chỉ mục giá trị | `PUT /articles/_mapping`, `GET /articles/_mapping` | `title: text`, `category: keyword`, `embedding: dense_vector` |
| **Analysis settings** | Định nghĩa analyzer, tokenizer và token filter ở cấp index | `settings.analysis` | Analyzer do người dùng tạo |
| **Index templates** | Cung cấp mặc định settings/mappings/aliases khi **tạo index mới** | `PUT /_index_template/{name}` | Pattern `articles-*` |
| **Index aliases** | Tên truy cập logic trỏ đến một hoặc nhiều index | `POST /_aliases`, `GET /_alias/{name}` | Alias `articles` trỏ tới `articles-v2` |
| **Cluster settings** | Cấu hình áp dụng ở phạm vi cluster thay vì một index | `PUT /_cluster/settings` | Shard allocation, các giới hạn/vận hành toàn cluster |

Ví dụ muốn tìm kiếm chính xác theo `category`: lựa chọn kiểu `keyword` là vấn đề **mapping**, không phải thay đổi `index.refresh_interval`. Muốn làm kết quả vừa index có thể xuất hiện sớm hơn là vấn đề **refresh**, không phải đổi analyzer. Muốn đổi từ 1 sang 3 primary shards là thay đổi **cấu trúc index**, cần thiết kế dữ liệu mới hoặc API chuyên biệt.

Đừng nhầm **dynamic mapping** (tự suy đoán kiểu trường khi nhận document) với **dynamic index setting** (cho phép thay đổi giá trị cấu hình khi index đang mở). Chúng dùng chung từ “dynamic” nhưng giải quyết hai vấn đề khác nhau.

## 2. Static và dynamic: phân biệt bằng trạng thái của index

Elasticsearch chia index settings thành hai nhóm chính:

- **Dynamic setting:** có thể thay đổi qua **Update Index Settings API** khi index đang **open**, không cần dừng hoạt động của toàn index. Thay đổi có thể kéo theo hoạt động nền như phân bổ replica hoặc refresh; API nhận cấu hình **không đồng nghĩa** hiệu quả vận hành xảy ra ngay tức khắc.
- **Static setting:** không sửa trực tiếp trên index đang open. **Một số** static settings có thể cập nhật khi index **closed**, sau đó mở lại; các bản API mới còn hỗ trợ tham số `reopen=true` để tự đóng/mở trong phạm vi được phép. **Một số static settings khác chỉ được xác định lúc tạo index**, không thể sửa dù đã close.

Sơ đồ quyết định:

```text
                 Muốn đổi một index setting
                              |
                              v
           Kiểm tra tài liệu đúng version/deployment
                              |
             +----------------+----------------+
             |                                 |
          DYNAMIC                           STATIC
             |                                 |
             v                                 v
    PUT /{index}/_settings         Có hỗ trợ đổi khi closed?
    khi index đang open                    |
             |                  +----------+---------+
             v                  |                    |
    GET để xác nhận             Có                  Không
    + kiểm tra tác động          |                    |
                                v                    v
                       Cân nhắc downtime       Tạo index mới
                       close → update → open   với cấu hình đúng
                                                 |
                                                 v
                                          reindex/di chuyển
                                          dữ liệu + chuyển alias
```

**Định nghĩa quan trọng:** “không cần restart node” không tự động có nghĩa “dynamic”. Khi close/open một index, node Elasticsearch không nhất thiết bị khởi động lại nhưng index tạm ngừng đọc/ghi. Tương tự, thay đổi một dynamic setting thường không cần downtime nhưng vẫn cần quan sát tác động đến khả năng tìm kiếm và tải.

### 2.1. Ma trận ví dụ

| Setting | Nhóm/khả năng cập nhật | Ý nghĩa | Lưu ý |
|---|---|---|---|
| `index.number_of_shards` | **Static: chỉ lúc tạo index** | Số primary shards ban đầu | **Không đổi được kể cả khi index đã closed**; cần split/shrink hoặc tạo index mới và reindex |
| `index.sort.field`, `index.sort.order` | **Static: chỉ định index sorting lúc tạo** | Cách sắp xếp vật lý các Lucene segments | Không thêm/đổi index sorting trên index đã tồn tại |
| `index.analysis.analyzer.*` | **Static: có thể thêm analyzer vào index closed** theo API hỗ trợ | Khai báo custom analyzer/tokenizer/filter | Không tự phân tích lại document đã index; đổi analyzer của field cũ thường cần index mới + reindex |
| `index.number_of_replicas` | **Dynamic** | Số bản sao replica cho mỗi primary | Tăng replica cần node đủ điều kiện, disk và thời gian recovery; đặt 0 làm giảm chịu lỗi |
| `index.refresh_interval` | **Dynamic** | Chu kỳ refresh nền khiến document mới có thể được search | Tăng interval có thể giúp ingest; đánh đổi độ mới dữ liệu |
| `index.max_result_window` | **Dynamic** | Giới hạn `from + size` của `_search` | Tăng giới hạn không giải quyết gốc rễ deep pagination, có thể tốn heap |
| `index.routing.allocation.require.*` | **Dynamic** | Điều kiện placement shard theo thuộc tính node | Đổi có thể làm shard relocate hoặc unassigned nếu thiếu node hợp lệ |
| `index.blocks.write` | **Dynamic** | Chặn thao tác ghi index | Dùng để bảo vệ/chuyển dữ liệu có kiểm soát; không đồng nghĩa khóa mọi thao tác đọc |

Bảng này nêu **ví dụ chọn lọc**, không phải danh sách đầy đủ. Các settings khác liên quan merge, translog, slowlog, index lifecycle hoặc vector search có quy tắc riêng. Không nên tự suy luận một setting dynamic từ việc tên nó bắt đầu bằng `index.`.

## 3. Thực hành 1 — Tạo index và đọc settings

Chạy các lệnh trong **Kibana Dev Tools → Console** của cluster thử nghiệm. Chỉ sử dụng tên index dưới đây, tránh tác động dữ liệu có sẵn. Cần tài khoản có quyền `create_index` và `manage` phù hợp để tạo/cập nhật index, cùng quyền xem metadata. Nếu trên Elastic Cloud Serverless, kiểm tra tập settings được hỗ trợ trước khi chạy.

### 3.1. Tạo index có static và dynamic settings

```http
PUT /settings_lesson_000001
{
  "settings": {
    "index": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "1s",
      "max_result_window": 10000
    }
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Tại thời điểm tạo, cả **static lẫn dynamic** đều có thể nằm trong phần `settings`. API tạo index chấp nhận chúng **không chứng minh** chúng đều có thể thay đổi về sau.

- `number_of_shards: 1` phù hợp cho lab nhỏ. Đây là số primary, **không phải** tổng số shard copies.
- `number_of_replicas: 0` giúp lab một data node không có replica unassigned; **không phải** cấu hình khuyến nghị cho cluster production cần chịu lỗi node.
- `refresh_interval: "1s"` minh họa khoảng cách refresh chủ động, phù hợp cho lab nhỏ. Trong Elastic Stack, mặc định thường là `1s` kèm cơ chế tối ưu khi shard không có traffic tìm kiếm; trong Serverless mặc định và mức tối thiểu được tài liệu ghi là `5s`. Việc ghi **tường minh** `1s` có thể làm hành vi khác so với **không đặt** giá trị.
- `max_result_window: 10000` giới hạn số hit khi dùng `from + size`; không biểu thị “index chỉ lưu được 10.000 document”.

### 3.2. Đọc cấu hình thực tế

```http
GET /settings_lesson_000001/_settings

GET /settings_lesson_000001/_settings/index.number_of_shards,index.number_of_replicas,index.refresh_interval,index.max_result_window?flat_settings=true

GET /settings_lesson_000001/_settings?include_defaults=true&flat_settings=true
```

**Cách đọc phản hồi** (ví dụ rút gọn):

```json
{
  "settings_lesson_000001": {
    "settings": {
      "index": {
        "number_of_shards": "1",
        "number_of_replicas": "0",
        "refresh_interval": "1s",
        "max_result_window": "10000"
      }
    }
  }
}
```

Elasticsearch có thể bổ sung `index.creation_date`, `index.uuid`, `index.version.created` hoặc thuộc tính khác; phản hồi trên đã lược đi để tập trung vào bốn settings.

| Tùy chọn đọc | Tác dụng |
|---|---|
| `GET /{index}/_settings` | Xem các settings index đã lưu |
| `GET /{index}/_settings/{name}` | Chỉ chọn setting hoặc nhóm setting theo tên |
| `flat_settings=true` | Trả key phẳng dạng `index.refresh_interval`, tiện đối chiếu cấu hình |
| `include_defaults=true` | Bao gồm phần giá trị mặc định bên cạnh settings đã cấu hình; hữu ích khi không thấy một giá trị xuất hiện trong `settings` |

Không nên dùng riêng giá trị `_settings` để kết luận cluster có đủ replica: cấu hình `number_of_replicas: 1` chỉ cho biết **mục tiêu**, còn trạng thái cấp phát phải xem `/_cluster/health/{index}` hoặc `/_cat/shards/{index}`.

### 3.3. Index và document mẫu

```http
PUT /settings_lesson_000001/_doc/1?refresh=wait_for
{
  "title": "Tìm kiếm toàn văn với Elasticsearch",
  "category": "search",
  "created_at": "2026-11-29"
}

GET /settings_lesson_000001/_search
{
  "query": {
    "match": { "title": "tìm kiếm" }
  }
}
```

`refresh=wait_for` đợi một lần refresh phù hợp để document có thể được tìm thấy sau khi ghi. Nó hữu ích để kiểm tra lab nhưng cần cân nhắc thông lượng khi ứng dụng ghi rất nhiều document.

## 4. Thực hành 2 — Thay đổi dynamic settings trên index đang open

### 4.1. Cập nhật refresh interval

Ví dụ muốn giảm số lần refresh nền trong một đợt nạp dữ liệu lớn:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": "10s"
  }
}

GET /settings_lesson_000001/_settings/index.refresh_interval
```

Index vẫn **open**, không phải close/open để cập nhật. Tuy nhiên việc tài liệu mới xuất hiện trong search có thể chậm hơn; ứng dụng có yêu cầu near-real-time phải đo lại **freshness SLO**.

Để tạm ngừng **periodic refresh** khi nạp dữ liệu:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Giá trị `-1` tắt **refresh định kỳ**, **không** có nghĩa Elasticsearch sẽ không bao giờ refresh bằng bất kỳ cơ chế nào; nó cũng **không** tắt cơ chế ghi/translog hay biến index thành read-only. Nếu cần tìm kiếm thấy dữ liệu mới trong lab, có thể gọi `POST /settings_lesson_000001/_refresh` hoặc sử dụng cơ chế chờ refresh phù hợp. Không nên gọi refresh thủ công trên từng document trong hệ thống ghi nhiều vì tốn tài nguyên.

Khôi phục chế độ tự quyết định theo mặc định (xóa giá trị cấu hình tường minh):

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "refresh_interval": null
  }
}

GET /settings_lesson_000001/_settings?include_defaults=true&flat_settings=true
```

**Đặc điểm của `null`:** Update Index Settings API dùng `null` để **reset một setting về default**, không phải đặt chuỗi văn bản `"null"`. Cần phân biệt reset default với “quay về giá trị đã dùng trước lần chỉnh gần nhất”. Default còn tùy phiên bản/triển khai và cách shard ở trạng thái search-idle.

### 4.2. Cập nhật số replicas

Trên cluster có ít nhất hai data nodes và đủ không gian phân bổ, thử tăng số replica:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}

GET /settings_lesson_000001/_settings/index.number_of_replicas
GET /_cluster/health/settings_lesson_000001
GET /_cat/shards/settings_lesson_000001?v=true
```

Nếu chỉ có **một data node**, primary và replica của cùng shard không thể cùng tồn tại trên node đó; index thường trở thành **yellow** với replica `UNASSIGNED`. Đây là ví dụ rõ nhất cho thấy **cập nhật setting thành công** không đồng nghĩa **trạng thái vận hành đạt mong muốn**.

Tăng replica có thể tăng độ dự phòng và năng lực xử lý nhiều truy vấn đọc đồng thời khi có thêm node phù hợp; nó cũng tốn disk, network, I/O và tài nguyên refresh/indexing. Giảm về 0 trong lab:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Chỉ dùng kết quả của lab để quan sát. Trên production, việc loại bỏ replica có thể khiến index mất khả năng chịu lỗi node và tăng nguy cơ mất dữ liệu khi hỏng ổ đĩa/dữ liệu.

### 4.3. Cập nhật giới hạn phân trang

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "max_result_window": 20000
  }
}

GET /settings_lesson_000001/_settings/index.max_result_window
```

`index.max_result_window` là dynamic. Nhưng **cập nhật được** không có nghĩa **nên tăng vô hạn**: query dùng `from + size` lớn yêu cầu tài nguyên để giữ và sắp xếp nhiều kết quả trung gian. Với phân trang sâu ở Java/Spring Boot, ưu tiên tìm hiểu `search_after` kết hợp point-in-time (PIT) khi có nhu cầu giữ ảnh chụp kết quả nhất quán; dashboard báo cáo lớn có thể cần chiến lược khác tùy nghiệp vụ.

Khôi phục default:

```http
PUT /settings_lesson_000001/_settings
{
  "index": {
    "max_result_window": null
  }
}
```

### 4.4. Vì sao thay đổi dynamic vẫn cần kế hoạch?

Thao tác đổi settings có thể trả:

```json
{
  "acknowledged": true
}
```

Điều này chỉ xác nhận cập nhật được chấp nhận theo hợp đồng API. Với `number_of_replicas`, phải đợi cấp phát shard; với `refresh_interval`, phải quan sát độ mới dữ liệu và ingest throughput; với `max_result_window`, phải đo heap/latency dưới tải. Đừng kết luận cấu hình an toàn chỉ vì HTTP 200 và `acknowledged: true`.

## 5. Thực hành 3 — Static setting không chỉnh được: primary shard count

Giả sử muốn tăng `index.number_of_shards` của index đang dùng từ 1 lên 2 để phân bổ dữ liệu. Nếu gọi:

```http
# Ví dụ minh họa thao tác SẼ BỊ TỪ CHỐI; không áp dụng để thay đổi index.
PUT /settings_lesson_000001/_settings
{
  "index": {
    "number_of_shards": 2
  }
}
```

Kết quả sẽ là lỗi cho biết không thể cập nhật setting tĩnh theo cách đó. **Đóng index rồi gọi lại vẫn không cho phép đổi `index.number_of_shards`**: đây là ngoại lệ **chỉ thiết lập lúc tạo**.

Các hướng giải quyết thường gặp:

| Hướng | Khi cân nhắc | Điều kiện và giới hạn |
|---|---|---|
| **Tạo index mới + `_reindex`** | Muốn thay primary count, mapping, analyzer hoặc cấu trúc dữ liệu đồng thời | Tạo mapping/settings trước; lập kế hoạch chuyển các ghi đang phát sinh và swap alias |
| **Split index** | Muốn tăng số primary theo hệ số hợp lệ | Có giới hạn về routing/shard count, yêu cầu source index phù hợp và chuẩn bị không gian lưu trữ; xem phiên bản đang dùng |
| **Shrink index** | Muốn giảm số primary theo hệ số hợp lệ | Cần thoả điều kiện placement/read-only/size; thường dùng cho index cũ trong lifecycle |
| **Rollover sang index mới** | Dữ liệu tăng liên tục, cần thay cấu hình index cho những lần ghi mới | Áp settings/template mới cho index mới; backing indices/index cũ không tự thay đổi |

Đặc biệt, `index.number_of_routing_shards` có các điều kiện theo **phiên bản tạo index**; tài liệu 9.x mới ghi nhận thay đổi hành vi định tuyến từ Elasticsearch 9.4. Không lấy một công thức split của index 8.x rồi coi luôn đúng cho mọi index 9.x. Đọc hướng dẫn chính thức của **Split Index API** và thử trên staging trước khi vận hành.

## 6. Static setting có thể thêm/sửa khi index closed: analysis

Không phải mọi static setting đều “chỉ lúc tạo”. Ví dụ tài liệu Update Index Settings cho phép **định nghĩa thêm analyzer mới** sau khi **đóng index**, thay đổi analysis settings, rồi **mở lại**. Lưu ý đây là thao tác **làm index tạm thời không đọc/ghi được**.

### 6.1. Thực hành tùy chọn: thêm một analyzer mới

Chỉ thực hiện trên `settings_lesson_000001` của **lab** nếu bạn đã sẵn sàng tạm ngừng index. Khi close, Elasticsearch chặn các thao tác search/index trên index đó.

```http
POST /settings_lesson_000001/_close

PUT /settings_lesson_000001/_settings
{
  "analysis": {
    "analyzer": {
      "lowercase_whitespace_lab": {
        "type": "custom",
        "tokenizer": "whitespace",
        "filter": ["lowercase"]
      }
    }
  }
}

POST /settings_lesson_000001/_open
```

Khi đã mở lại, có thể dùng analyzer mới cho **field mới**, ví dụ:

```http
PUT /settings_lesson_000001/_mapping
{
  "properties": {
    "title_lab_analyzed": {
      "type": "text",
      "analyzer": "lowercase_whitespace_lab"
    }
  }
}

POST /settings_lesson_000001/_analyze
{
  "analyzer": "lowercase_whitespace_lab",
  "text": "Elastic SEARCH"
}
```

Kết quả `_analyze` thể hiện token `elastic` và `search` theo analyzer đã tạo. **Không** mặc định các document đã index sẽ có giá trị `title_lab_analyzed` hoặc field `title` cũ được phân tích lại. Muốn đổi analyzer cho **field đã tồn tại cùng dữ liệu đã lập chỉ mục**, cách phổ biến là tạo **index mới với mapping đúng** rồi reindex, sau đó chuyển alias.

Một số phiên bản API hỗ trợ `PUT /{index}/_settings?reopen=true` để tự đóng/mở index khi áp thay đổi không dynamic. Cơ chế đó **không biến** `number_of_shards` hay index sorting thành settings có thể chỉnh trên index cũ. Đóng/mở tự động vẫn có khoảng gián đoạn; không dùng thay cho kế hoạch nâng cấp trên production.

### 6.2. Cần biết khi nào **không thể** close index

- **Write index của data stream** không thể close. Muốn thay analyzer cho dữ liệu ghi mới, điều chỉnh **index template** rồi **rollover** data stream để nhận backing index mới.
- Thay index template không cập nhật các backing indices đã tồn tại. Muốn reanalyze dữ liệu cũ, phải tính phương án **data stream/index mới + reindex** tương ứng.
- Close/open có thể cần thời gian shard recovery; với index lớn và lưu lượng cao, tạo index mới và alias cutover thường ít gián đoạn hơn nếu được chuẩn bị đúng.

## 7. Alias hỗ trợ thay static settings bằng cách chuyển index

**Alias** là tên logic mà ứng dụng có thể dùng thay cho tên index vật lý. Alias không thay settings của index; nó giúp backend Java/Spring Data luôn truy vấn một tên ổn định khi thay index phía sau.

```text
Trước:
Ứng dụng → alias learning_articles → learning_articles_v1 (1 primary)

Tạo index mới và chuyển dữ liệu:
                         learning_articles_v1 (1 primary)
                                        |
                                    _reindex
                                        v
                         learning_articles_v2 (2 primaries)

Sau khi xác minh và chuyển alias:
Ứng dụng → alias learning_articles → learning_articles_v2 (2 primaries)
```

### 7.1. Tạo index đích với static settings mới

Giả định một hệ thống đã có `learning_articles_v1` với mapping phù hợp và alias `learning_articles`. Trước khi chuyển, cần kiểm tra tình trạng index, mapping, số lượng document và hoạt động ghi thực tế.

Ví dụ lab độc lập dưới đây tạo đầy đủ cả hai thế hệ:

```http
PUT /learning_articles_v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}

POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "learning_articles_v1",
        "alias": "learning_articles",
        "is_write_index": true
      }
    }
  ]
}

PUT /learning_articles/_doc/1?refresh=wait_for
{
  "title": "Giới thiệu index settings",
  "category": "elasticsearch"
}

PUT /learning_articles_v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" }
    }
  }
}
```

`is_write_index: true` chỉ định index nhận các thao tác ghi khi alias được dùng cho ghi. Alias có thể trỏ đến nhiều index, nên cần quản lý write target tường minh để tránh lỗi ghi hoặc ghi sai nơi.

### 7.2. Reindex không tự mang mọi cấu hình sang index mới

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "learning_articles_v1"
  },
  "dest": {
    "index": "learning_articles_v2"
  }
}

GET /learning_articles_v1/_count
GET /learning_articles_v2/_count
GET /learning_articles_v2/_settings/index.number_of_shards
```

`_reindex` sao chép document từ source sang destination; bạn phải **tạo trước** destination với settings, mappings và thiết kế phù hợp. Reindex không tự sao chép đầy đủ mapping/settings/alias từ source sang dest. Số lượng document bằng nhau chỉ là kiểm tra ban đầu; trong chuyển đổi thực tế còn cần kiểm tra nội dung, truy vấn, aggregation, analyzer, mapping, ID, routing, versioning và tiến trình ghi đồng thời.

**Điểm quan trọng khi có ghi liên tục:** Nếu v1 vẫn nhận ghi trong lúc reindex, dữ liệu mới/đã sửa có thể không xuất hiện đầy đủ trong v2. Muốn chuyển an toàn, cần chiến lược được kiểm thử như tạm dừng ghi trong cửa sổ ngắn + đồng bộ thay đổi cuối, dual-write/CDC có kiểm soát, hoặc snapshot/reconciliation tùy hệ thống. Một lần `_reindex` rồi swap alias ngay **không đảm bảo** không mất cập nhật.

### 7.3. Chuyển alias trong một request

Sau khi xác minh v2 và đồng bộ các ghi phát sinh:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "learning_articles_v1",
        "alias": "learning_articles"
      }
    },
    {
      "add": {
        "index": "learning_articles_v2",
        "alias": "learning_articles",
        "is_write_index": true
      }
    }
  ]
}

GET /_alias/learning_articles
GET /learning_articles/_search
{
  "query": {
    "match": {
      "title": "index settings"
    }
  }
}
```

Các thao tác `remove` và `add` được gửi cùng **Aliases API** để chuyển đích trong một cập nhật cluster state, tránh giai đoạn alias bị xóa rồi mới được tạo bằng hai request độc lập. Dù alias chuyển nguyên tử, **đồng bộ ghi và tính nhất quán dữ liệu** giữa v1/v2 vẫn cần kế hoạch riêng. Cũng cần giữ v1 cho đến khi kiểm chứng và xác lập phương án quay lui/khôi phục; không vội xóa index cũ.

Trong ứng dụng, URL search/ghi hoặc cấu hình repository nên trỏ tới alias `learning_articles`, tránh hard-code `learning_articles_v1`. Cách này hữu ích khi đổi number of primary shards, thay analyzer/mapping hoặc triển khai phiên bản chỉ mục mới.

## 8. Index templates, data streams và quyền ưu tiên cấu hình

### 8.1. Template chỉ áp cho index tạo trong tương lai

`PUT /_index_template/{name}` định nghĩa cấu hình được áp khi tạo index/data stream backing index mới. Các thay đổi trong template **không làm index đang tồn tại tự đổi**. Điều này đặc biệt quan trọng với static settings.

Ví dụ:

```http
PUT /_index_template/learning_articles_template
{
  "index_patterns": ["learning-articles-*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 2,
      "number_of_replicas": 1,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "title": { "type": "text" },
        "category": { "type": "keyword" }
      }
    }
  }
}
```

Các index mới khớp pattern và được template đó áp dụng sẽ nhận cấu hình tương ứng, trừ khi có cấu hình ưu tiên cao hơn. Khi **Create Index API** truyền settings/mappings trực tiếp, chúng có thể ghi đè phần trùng với template. Nếu nhiều template khớp tên, Elasticsearch chọn template theo **priority**; component templates được hợp nhất theo quy tắc ưu tiên riêng.

**Ví dụ không nên nhầm:** cập nhật template từ `number_of_shards:1` sang `2` sẽ không “nâng” một index cũ từ 1 primary thành 2 primary. Bạn cần tạo thế hệ index mới rồi chuyển dữ liệu/alias hoặc rollover đúng ngữ cảnh.

### 8.2. Data stream có những khác biệt gì?

Data stream gồm các **backing indices** và một **write index** tại mỗi thời điểm. Khi gọi Update Index Settings API lên tên data stream, thay đổi setting thường được áp dụng đến các backing indices được target theo hợp đồng API; muốn chỉ thay một backing index cụ thể cần gọi chính xác tên/đối tượng hỗ trợ. Riêng việc đổi analysis cho write index không thể thực hiện bằng cách đóng nó; hãy cập nhật template rồi rollover. Các backing indices cũ không tự reanalyze.

Với Elastic Cloud **Serverless**, chỉ một tập con index settings được hỗ trợ; mặc định refresh và khả năng thao tác shard khác self-managed. Không đem tất cả lệnh quản trị node/index lifecycle của self-managed sang Serverless mà chưa đọc danh mục supported settings.

### 8.3. Đừng nhầm với cluster settings

`index.refresh_interval` là per-index. Trong khi đó, chẳng hạn `cluster.routing.allocation.*` là settings ở cấp cluster, được cập nhật qua `PUT /_cluster/settings` và có ảnh hưởng rộng hơn. Việc một cluster setting được ghi là **dynamic** trong tài liệu không có nghĩa nó có thể gửi qua `PUT /{index}/_settings`.

## 9. Tác động lên tìm kiếm, dữ liệu và Java/Spring Data Elasticsearch

| Thay đổi | Tác động tích cực có thể có | Rủi ro hoặc điểm cần đo |
|---|---|---|
| Tăng `number_of_replicas` | Dự phòng và throughput đọc khi đủ node | Disk/CPU/network, recovery, replica unassigned nếu thiếu node |
| Tăng `refresh_interval` | Giảm tần suất refresh, có thể cải thiện bulk ingest | Kết quả search nhìn thấy ghi mới muộn hơn |
| Đặt `refresh_interval: -1` | Tránh refresh định kỳ trong giai đoạn bulk | Cần cơ chế phục hồi refresh và đo tính hiển thị dữ liệu |
| Tăng `max_result_window` | Cho phép dùng `from + size` lớn hơn trong ngắn hạn | Tăng bộ nhớ và thời gian xử lý; dễ đẩy p95/p99 lên |
| Đổi index sorting ở index mới | Có thể tối ưu truy vấn/sắp xếp phù hợp | Chi phí ghi/merge cao hơn, cần benchmark trước khi quyết định |
| Đổi analyzer bằng index mới | Sửa hành vi full-text search/relevance, xử lý ngôn ngữ phù hợp | Kết quả search thay đổi; cần reindex và so sánh chất lượng |
| Thay primary shard count bằng index mới | Phân bố dữ liệu/tài nguyên phù hợp hơn | Reindex, routing, latency, dung lượng và cutover phức tạp |

Trong Java API Client, các thao tác tương ứng được nhóm theo **Indices API** (ví dụ `indices.getSettings`, `indices.putSettings`, `indices.create`); còn truy vấn qua **Search API**. Với Spring Data Elasticsearch, API thao tác index thường đi qua `IndexOperations` hoặc layer quản trị riêng tùy phiên bản Spring Data. Chỉ tài khoản quản trị/pipeline nên có quyền sửa index settings; service tìm kiếm của người dùng cuối nên giữ quyền **read** trên index/alias cần thiết.

Gợi ý thiết kế cho ứng dụng Spring Boot:

1. Dùng tên alias cố định như `learning_articles` trong repository hoặc nơi phát sinh search request.
2. Giữ **settings/mappings/template** dưới sự kiểm soát phiên bản của dự án, có review tương tự thay đổi schema database.
3. Dùng migration/admin job chuyên trách để tạo index mới, reindex và swap alias; không tự thay đổi settings nhạy cảm trong từng request người dùng.
4. Đo p50/p95/p99 search latency, search freshness, indexing throughput, số replica unassigned và disk sau mỗi lần đổi cấu hình.
5. Nếu đổi analyzer, so sánh **relevance scoring**, kết quả tìm kiếm tiếng Việt và aggregation trên tập truy vấn chuẩn, không chỉ so số document.

## 10. Kiểm tra trước và sau khi cập nhật

Một quy trình thực hành an toàn có thể gồm các bước:

1. **Xác nhận đối tượng:** index nào, alias nào, có thuộc data stream không, self-managed hay Serverless, version nào?
2. **Phân loại:** kiểm tra setting trên tài liệu chính thức đúng phiên bản; nó dynamic, static-closed hay static-create-only?
3. **Ghi nhận trạng thái ban đầu:** `GET /{index}/_settings`, mapping, health, shard placement, traffic và metrics liên quan.
4. **Ước lượng tác động:** có đổi độ mới dữ liệu, tạo replica, tăng dung lượng, ngừng index khi close, hoặc yêu cầu reindex không?
5. **Áp trên staging/lab:** thay đúng setting cần thiết; tránh `PUT /_settings` toàn cluster khi chỉ muốn target một index.
6. **Readback:** đọc lại giá trị setting, kiểm tra `acknowledged` và tình trạng shard/cluster.
7. **Đo chất lượng vận hành:** trước/sau ở cùng workload, theo dõi error/timeout, p95/p99, throughput, refresh, recovery và query correctness.
8. **Khôi phục hoặc chuyển tiếp:** reset dynamic setting bằng `null` nếu cần; với static settings, dùng kế hoạch index versioning và alias cutover/khôi phục đã thử nghiệm.

### Phân biệt ba kiểu "khôi phục"

- **Reset dynamic về default:** `PUT /{index}/_settings` với giá trị `null` để bỏ override tường minh.
- **Quay lại cấu hình cũ:** đặt lại **giá trị cụ thể đã ghi nhận**, vì default không nhất thiết giống giá trị cũ.
- **Rollback sau reindex/alias cutover:** muốn đưa alias về v1 thì phải xét các ghi đã phát sinh trên v2, mapping tương thích và đồng bộ hai chiều; đổi alias ngược một mình không giúp dữ liệu mới quay lại v1.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `illegal_argument_exception` khi cập nhật `number_of_shards` | Setting chỉ cho phép lúc tạo index | Tạo index mới/reindex hoặc xem Split/Shrink API theo điều kiện |
| API báo setting không dynamic trên open index | Setting thuộc loại static | Xem tài liệu: có cho phép cập nhật khi closed không; cân nhắc downtime |
| Close index rồi vẫn không cập nhật index sorting | `index.sort.*` chỉ thiết lập lúc tạo | Tạo index mới với index sorting, reindex |
| PUT settings thành công nhưng index yellow | Replica không thể được cấp phát đủ | `GET /_cluster/health/{index}`, `GET /_cat/shards/{index}`, allocation explain |
| Document mới chưa có trong search | Chưa refresh theo chu kỳ/điều kiện | Xem `refresh_interval`, cơ chế `refresh=wait_for` và freshness SLO |
| Deep pagination chậm sau khi tăng `max_result_window` | Heap và fan-out tăng theo `from + size` | Sử dụng `search_after`/PIT hoặc đổi chiến lược phân trang |
| Template đã sửa nhưng index cũ không đổi | Template chỉ áp khi index/backing index được tạo | Rollover hoặc migration index mới |
| `_reindex` hoàn tất nhưng thiếu cập nhật mới | Vẫn có luồng ghi vào source trong lúc reindex | Reconciliation/catch-up, tạm dừng ghi hoặc dual-write có kiểm soát |
| `403 security_exception` | Tài khoản thiếu `manage` hoặc quyền phù hợp | Dùng tài khoản quản trị có quyền tối thiểu cần thiết |
| Một setting hợp lệ trên self-managed bị từ chối ở Serverless | Không thuộc tập settings được hỗ trợ ở Serverless | Tra danh mục supported settings và mô hình quản lý của Serverless |

Đừng bỏ qua nội dung `error.type`, `error.reason` và tên index/setting trong phản hồi HTTP lỗi. Một lỗi cấu hình của **index cụ thể** cũng không nên được xử lý bằng cách thay các cài đặt **toàn cluster** khi không cần.

## 12. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Tạo index `books` với `number_of_shards: 1`. Sau khi lưu 10 triệu document, dùng `PUT /books/_settings` đổi lên 4 primary shards được không?  
*Gợi ý:* Không. Đây là static setting **chỉ lúc tạo**; cân nhắc split/shrink theo điều kiện hoặc index mới + reindex.

**Câu 2.** Có hai data nodes, index đang `number_of_replicas: 0`. Tăng lên 1 có cần close index không, và phải kiểm tra thêm gì?  
*Gợi ý:* Đây là **dynamic**; không cần close. Kiểm tra shard allocation, disk, recovery và cluster health.

**Câu 3.** `index.refresh_interval: "10s"` và `index.refresh_interval: -1` khác gì nhau?  
*Gợi ý:* 10 giây là chu kỳ refresh định kỳ; `-1` tắt periodic refresh. Không đồng nghĩa dữ liệu sẽ không bao giờ được refresh bằng cơ chế khác.

**Câu 4.** `index.max_result_window` thay được khi index đang mở. Có nên đặt từ 10.000 lên một triệu để pagination thuận tiện?  
*Gợi ý:* Không nên chỉ vì API chấp nhận; cần đo memory/latency và xem `search_after`/PIT.

**Câu 5.** Vì sao thêm custom analyzer trong một index đã đóng **không** tự thay đổi cách phân tích các document cũ?  
*Gợi ý:* Các token đã được lập chỉ mục theo analyzer cũ; cần index lại dữ liệu với mapping phù hợp.

**Câu 6.** Cập nhật index template từ 1 primary sang 3 primary có làm tăng shard của các index đã tồn tại không?  
*Gợi ý:* Không. Template áp lên index/backing index được tạo sau đó.

**Câu 7.** Reindex xong và đổi alias nguyên tử thì đã chắc chắn không mất bản cập nhật mới nhất chưa?  
*Gợi ý:* Chưa; cần thiết kế đồng bộ thay đổi đã ghi trong lúc reindex và xác minh trước cutover.

**Câu 8.** Tại sao `number_of_replicas: 1` có thể hiển thị trong settings nhưng index vẫn yellow?  
*Gợi ý:* Giá trị cấu hình là mục tiêu, replica còn phải được **cấp phát** thành công trên node hợp lệ.

## 13. Tài liệu tham khảo chính thức

1. [Index settings — static vs dynamic, mô-đun cài đặt](https://www.elastic.co/docs/reference/elasticsearch/index-settings).
2. [General index settings — number_of_shards, replicas, refresh_interval, max_result_window](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
3. [Get index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-get-settings).
4. [Update index settings API — update, reset mặc định, reopen và analyzer](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings).
5. [Create index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-create).
6. [Close index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-close) và [Open index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-open).
7. [Index sorting settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/sorting).
8. [Index templates](https://www.elastic.co/docs/manage-data/data-store/templates) và [Create/update index template API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-index-template).
9. [Index aliases — điều phối việc chuyển index](https://www.elastic.co/docs/manage-data/data-store/aliases).
10. [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
11. [Split index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-split) và [Shrink index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-shrink).
12. [Search after / pagination](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results).
13. [Serverless index settings được hỗ trợ](https://www.elastic.co/docs/reference/elasticsearch/index-settings/serverless-index-settings).

Tính **static/dynamic**, khả năng close/open và giới hạn của từng setting được định nghĩa theo **từng phiên bản Elasticsearch và cách triển khai**. Khi quyết định thay đổi production, hãy dựa trên tài liệu API hiện hành, số liệu của cluster và kế hoạch phục hồi đã kiểm thử.
