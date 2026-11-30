# Điều khiển phản hồi bằng `pretty`, `human` và `filter_path`

## 1. Bối cảnh và mục tiêu bài học

Khi làm việc với Elasticsearch qua REST API, một request thường trả về JSON khá dài: metadata của cluster, thông tin shard, tổng số kết quả, điểm relevance, danh sách document hoặc nhiều mức thống kê. Ba query parameter phổ biến giúp **điều khiển cách biểu diễn và phạm vi dữ liệu trong phản hồi** là:

- `pretty`: trình bày JSON dễ đọc bằng thụt dòng và xuống dòng.
- `human`: bổ sung các giá trị thống kê đã được định dạng theo cách dễ hiểu cho con người.
- `filter_path`: chỉ lấy hoặc loại bỏ các nhánh mong muốn trong cấu trúc phản hồi.

Đây là nội dung thuộc chương **REST API** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Trong hành trình học Elasticsearch từ mapping, analyzer, Query DSL, relevance scoring, aggregation và vector search cho đến quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch, khả năng đọc phản hồi một cách chính xác là kỹ năng nền tảng. Một phản hồi gọn giúp debug và giám sát thuận tiện; tuy nhiên **lọc phản hồi không thay thế lọc dữ liệu, kiểm soát truy cập hay tối ưu việc thực thi truy vấn**.

Sau bài học, bạn có thể:

1. Sử dụng và phân biệt `pretty=true`, `human=true`, `filter_path=...` trên REST API.
2. Viết đường dẫn lọc theo dot notation, kết hợp nhiều trường, wildcard `*` và `**`, bộ lọc loại trừ có tiền tố `-`.
3. Phân biệt response filtering với `_source` filtering, điều kiện truy vấn và các lựa chọn rút gọn response khác.
4. Dùng cả ba tham số trong lệnh thực hành, kiểm tra kết quả và xử lý lỗi khi trường cần thiết bị ẩn.
5. Áp dụng chúng một cách phù hợp cho phát triển, giám sát và tích hợp ứng dụng.

> **Phạm vi:** Các ví dụ dựa trên REST API JSON của Elasticsearch. Giá trị `took`, `_score`, thời gian hoạt động và thống kê node trong phản hồi minh họa thay đổi theo dữ liệu, cluster và thời điểm chạy.

## 2. Ba tham số tác động ở đâu?

Một yêu cầu tìm kiếm đi qua các bước khái quát:

~~~mermaid
flowchart LR
    A["HTTP request<br/>endpoint + query + body"] --> B["Elasticsearch<br/>thực thi tìm kiếm / thống kê"]
    B --> C["Xây dựng nội dung phản hồi"]
    C --> D["human: giá trị<br/>dễ đọc khi có hỗ trợ"]
    D --> E["filter_path: chọn<br/>nhánh JSON trả về"]
    E --> F["pretty: định dạng<br/>JSON để hiển thị"]
    F --> G["HTTP response<br/>status + body"]
~~~

Sơ đồ minh họa **vai trò logic**, không cam kết thứ tự các bước cài đặt bên trong Elasticsearch. Ba tham số đều được truyền qua **query string của URL**, không đặt vào Query DSL trong JSON body.

| Tham số | Giá trị thường dùng | Tác dụng | Không làm thay đổi |
|---|---|---|---|
| `pretty` | `true`, `false` | Cách xuống dòng/thụt lề JSON | Document nào khớp và điểm relevance |
| `human` | `true`, `false` | Thêm/cấu hình cách hiển thị một số số liệu thống kê bằng đơn vị dễ đọc | Giá trị gốc của thống kê |
| `filter_path` | Các đường dẫn phân tách bằng dấu phẩy | Chọn/loại nhánh trong JSON response | Query, tập document khớp, quyền truy cập |

Cú pháp request tổng quát:

~~~http
GET /_cluster/health?pretty=true&human=true&filter_path=cluster_name,status,number_of_nodes
~~~

Ở URL này, `&` nối các query parameter; `filter_path` nhận **một chuỗi** chứa nhiều biểu thức cách nhau bằng dấu phẩy. Trường hợp trên, `human=true` có thể không tạo khác biệt dễ thấy vì những trường được chọn không có biểu diễn bằng đơn vị thời gian/dung lượng. Để quan sát tác dụng của `human`, hãy dùng các API trả thống kê thích hợp.

### Dùng Elasticsearch REST API qua đâu?

Có thể thử các lệnh dạng `GET /_cluster/health?...` trong **Kibana Dev Tools Console**. Khi gọi trực tiếp từ ứng dụng, terminal hoặc client Java, URL cần có scheme/host, thông tin xác thực và quyền tương ứng. Một số endpoint giám sát đòi quyền đọc thông tin cluster; có quyền gọi `_search` không có nghĩa là tự động có quyền đọc `_nodes/stats`.

Console có thể tự hiển thị JSON có thụt lề, nên sự khác biệt của `pretty` rõ hơn nếu xem HTTP response thô bằng một HTTP client hoặc `curl`.

## 3. `pretty`: đọc JSON dễ hơn khi debug

### 3.1. Mặc định và cách bật

Một request thông thường:

~~~http
GET /_cluster/health
~~~

Cùng request với trình bày đẹp:

~~~http
GET /_cluster/health?pretty=true
~~~

Hai cách trên hỏi **cùng thông tin health**. Với `pretty=true`, các object và array JSON có thụt dòng, xuống dòng thuận tiện khi xem log hoặc so sánh trực quan. `pretty=false` dùng phản hồi JSON gọn hơn. Tài liệu chính thức khuyến nghị `pretty=true` **cho mục đích debug**.

Giả sử cluster trả những trường dưới đây, có thể hình dung sự khác biệt:

**Phản hồi minh họa khi không bật `pretty`:**

~~~json
{"cluster_name":"demo-cluster","status":"green","number_of_nodes":3}
~~~

**Phản hồi minh họa khi bật `pretty=true`:**

~~~json
{
  "cluster_name": "demo-cluster",
  "status": "green",
  "number_of_nodes": 3
}
~~~

Ở đây chỉ trích ba trường cho dễ so sánh; endpoint `_cluster/health` thực tế còn trả nhiều trường khác nếu không dùng `filter_path`.

### 3.2. Khi nào nên bật?

- Khi học API hoặc debug bằng tay: dễ đọc cấu trúc nhiều tầng.
- Khi phân tích một lỗi đơn lẻ: dễ nhận biết nhánh `error`, `root_cause`, `_shards` hoặc `hits`.
- Khi ghi tài liệu kỹ thuật: output có định dạng giúp người đọc theo dõi.

Trong ứng dụng gọi API số lượng lớn, không nên bật `pretty` chỉ để dữ liệu dễ xem bằng mắt: thụt lề và ký tự xuống dòng có thể tăng dung lượng response, chi phí truyền và xử lý serialization. Nếu cần đọc JSON đẹp trong máy phát triển, có thể định dạng ở phía client mà không yêu cầu server luôn xuất bản đẹp.

**`pretty` không có nghĩa là "làm đẹp kết quả tìm kiếm"**. Nó không sắp xếp lại document, không thay đổi `_score`, không ẩn metadata và không tự động làm truy vấn nhanh hơn.

### 3.3. `pretty` khác `format=yaml`

Elasticsearch còn hỗ trợ `format=yaml` trên các REST API phù hợp để nhận kết quả ở dạng YAML. Đây là thay đổi **định dạng đầu ra**, còn `pretty` chỉ làm JSON dễ đọc. Hãy kiểm tra định dạng mà chương trình của bạn thực sự mong đợi; một parser JSON không nên nhận YAML chỉ vì người đọc thấy YAML thuận tiện hơn.

## 4. `human`: biểu diễn thống kê dễ đọc

### 4.1. Vì sao cần `human`?

Elasticsearch thường biểu diễn kích thước và thời gian bằng số thô để ứng dụng xử lý nhất quán:

- `heap_used_in_bytes: 1048576`
- `uptime_in_millis: 3600000`

Với `human=true`, các API thống kê có hỗ trợ còn có thể trả thêm trường dạng dễ đọc như:

- `heap_used: "1mb"` (giá trị chỉ để minh họa; cách làm tròn/đơn vị tùy trường và phiên bản).
- `uptime: "1h"`.

**Mặc định `human=false`.** Với `human=false`, dữ liệu số thô vẫn thích hợp cho giám sát tự động, tính ngưỡng và lưu chuỗi thời gian. Không phải mọi endpoint hay mọi trường đều có bản biểu diễn dễ đọc.

### 4.2. Ví dụ với thống kê JVM

Gọi API thống kê JVM:

~~~http
GET /_nodes/stats/jvm?human=true&pretty=true&filter_path=nodes.*.name,nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

Ví dụ phản hồi rút gọn:

~~~json
{
  "nodes": {
    "node-a1": {
      "name": "es-data-01",
      "jvm": {
        "uptime": "1h",
        "uptime_in_millis": 3600000
      }
    }
  }
}
~~~

`node-a1` là ID giả định. Tên, số lượng node và uptime thực tế sẽ khác. Endpoint `_nodes/stats/jvm` yêu cầu quyền giám sát cluster phù hợp.

Thử tắt `human`:

~~~http
GET /_nodes/stats/jvm?human=false&filter_path=nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

Phản hồi tiêu biểu chỉ còn dạng số:

~~~json
{
  "nodes": {
    "node-a1": {
      "jvm": {
        "uptime_in_millis": 3600000
      }
    }
  }
}
~~~

**Đọc đúng nghĩa:** giá trị đã được định dạng bằng chữ không làm thay đổi số mili giây gốc. Không nên viết hệ thống cảnh báo kiểu so sánh chuỗi `"10h" > "9h"` hay `"2gb" > "900mb"`; hãy dùng trường số như `*_in_millis`, `*_in_bytes` rồi tự hiển thị tại UI.

### 4.3. Vận dụng phù hợp

| Ngữ cảnh | Gợi ý |
|---|---|
| Xem thống kê bằng tay | `human=true&pretty=true` nếu endpoint có trường phù hợp |
| Collector đo tài nguyên, pipeline giám sát | `human=false`, giữ dạng số thô |
| Dashboard cần cả giá trị và nhãn | Lưu dạng số; tự định dạng ở tầng hiển thị |
| Khác biệt giữa nhiều phiên bản Elasticsearch | Xác minh tên trường và đơn vị theo API/version thực tế |

Đừng hiểu `human=true` là một phép đổi đơn vị trong bộ dữ liệu lưu trữ: đây là lựa chọn hiển thị **phản hồi thống kê**.

## 5. `filter_path`: giảm phần JSON trả về

### 5.1. Chỉ lấy các trường cần thiết (include)

Khi gọi `/_search`, một phản hồi thường có nhiều nhóm metadata:

~~~json
{
  "took": 4,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 1.2,
    "hits": [
      {
        "_index": "lesson_response_demo",
        "_id": "p-001",
        "_score": 1.2,
        "_source": {
          "name": "Học Elasticsearch",
          "category": "book",
          "price": 250000
        }
      }
    ]
  }
}
~~~

Đây là ví dụ rút gọn để nhận biết cấu trúc. Nếu ứng dụng chỉ cần thời gian thực thi, tổng số hit, ID và điểm relevance:

~~~http
GET /lesson_response_demo/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._score
~~~

Phản hồi minh họa:

~~~json
{
  "took": 4,
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-001",
        "_score": 1.2
      }
    ]
  }
}
~~~

Lưu ý: mẫu phản hồi trên chỉ minh họa **một hit** trong số các hit khả dụng; số lượng hit thực tế tùy `size` và dữ liệu. Trong yêu cầu thực, Elasticsearch không tự giới hạn hit vì `filter_path` chỉ giữ hai trường của hit.

Cú pháp:

~~~text
filter_path=duong.dan.truong1,duong.dan.truong2,...
~~~

Các phần đường dẫn được nối bằng **dấu chấm**. Với array như `hits.hits`, đường dẫn tiếp tục đi vào từng phần tử object; bạn không cần thêm chỉ số mảng.

### 5.2. Chỉ giữ các trường trong `_source`

Một nhầm lẫn phổ biến là cho rằng `filter_path=hits.hits._source` sẽ giới hạn chính các field bên trong `_source`. Cách đó chỉ giữ nguyên nhánh `_source`, có thể bao gồm toàn bộ field của document.

Khi mục tiêu là chỉ trả vài trường của document, kết hợp `_source` filtering với `filter_path`:

~~~http
GET /lesson_response_demo/_search?filter_path=hits.hits._source&_source=name,price
~~~

Phản hồi minh họa:

~~~json
{
  "hits": {
    "hits": [
      {
        "_source": {
          "name": "Học Elasticsearch",
          "price": 250000
        }
      }
    ]
  }
}
~~~

Trong request trên:

- `_source=name,price` chỉ định những field của document được trả trong `_source`.
- `filter_path=hits.hits._source` giữ lại đúng nhánh `_source` trong **vỏ phản hồi**.

Với Query DSL trong body, có thể dùng cú pháp tương đương để giới hạn `_source`:

~~~http
POST /lesson_response_demo/_search?filter_path=hits.hits._source
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "match_all": {}
  },
  "size": 2
}
~~~

Hai loại filter có trách nhiệm khác nhau:

| Cơ chế | Chọn cái gì? | Ví dụ |
|---|---|---|
| `filter_path` | Nhánh thuộc cấu trúc **HTTP response** | `hits.total,hits.hits._id` |
| `_source` includes/excludes | Field nội dung document trong `_source` | `_source=name,price` |
| `query.bool.filter` | Document nào **đủ điều kiện khớp** | `term: {category: "book"}` |
| `size` | Số hit tối đa đưa vào trang kết quả | `size=2` |
| `sort` | Thứ tự các hit | `sort=price:asc` |

`filter_path` không thay `size`, `sort`, `query`, `post_filter`, `_source` hoặc phân trang bằng `search_after`. Nó chỉ thay đổi **phần JSON hiển thị cho client**.

### 5.3. Wildcard `*`: khớp tên trường

Ký tự `*` đại diện cho phần tên field khớp với mẫu ở vị trí đó. Ví dụ từ API cluster state:

~~~http
GET /_cluster/state?filter_path=metadata.indices.*.stat*
~~~

Ý nghĩa:

- `metadata.indices`: đi vào nhóm metadata chỉ mục.
- `*`: khớp mỗi tên index dưới `indices`.
- `stat*`: khớp tên field bắt đầu bằng `stat`, ví dụ `state`.

Phản hồi minh họa:

~~~json
{
  "metadata": {
    "indices": {
      "products_v1": { "state": "open" },
      "orders_v1": { "state": "open" }
    }
  }
}
~~~

Vì index name có thể thay đổi, `*` giúp không phải viết từng đường dẫn cụ thể.

### 5.4. Wildcard `**`: đi qua các mức lồng nhau

`**` dùng khi cấu trúc nhiều tầng, không tiện biết trước chính xác số mức:

~~~http
GET /_cluster/state?filter_path=routing_table.indices.**.state
~~~

Phản hồi minh họa:

~~~json
{
  "routing_table": {
    "indices": {
      "products_v1": {
        "shards": {
          "0": [
            { "state": "STARTED" },
            { "state": "STARTED" }
          ]
        }
      }
    }
  }
}
~~~

`**` hữu ích trong cấu trúc lồng nhau sâu, nhưng có thể lấy nhiều trường ngoài dự tính khi schema thay đổi. Dùng càng cụ thể càng dễ kiểm soát response, nhất là trên endpoint metadata lớn.

### 5.5. Bộ lọc loại trừ `-` (exclude)

Nếu muốn giữ gần như toàn bộ response, chỉ loại một phần, thêm dấu `-` trước biểu thức:

~~~http
GET /lesson_response_demo/_count?filter_path=-_shards
~~~

Phản hồi khi có hai document:

~~~json
{
  "count": 2
}
~~~

`_shards` không còn trong body phản hồi. Điều này **không có nghĩa là Elasticsearch bỏ qua các shard khi thực hiện phép đếm**.

Nhiều loại trừ cũng có thể kết hợp:

~~~http
GET /_cluster/state?filter_path=-routing_table,-nodes,-blocks
~~~

Chỉ làm khi đã biết rõ thông tin nào có thể bỏ qua. Một bộ lọc loại trừ quá rộng có thể giấu thông tin cần thiết để phân tích trạng thái cluster.

### 5.6. Trộn include và exclude

Elasticsearch hỗ trợ cả điều kiện bao gồm và loại trừ trong một chuỗi:

~~~http
GET /_cluster/state?filter_path=metadata.indices.*.state,-metadata.indices.tmp-*
~~~

Ví dụ giả định có các index `products_v1`, `orders_v1` và `tmp-import-01`, response sau lọc chỉ còn:

~~~json
{
  "metadata": {
    "indices": {
      "products_v1": { "state": "open" },
      "orders_v1": { "state": "open" }
    }
  }
}
~~~

**Quy tắc:** Elasticsearch áp dụng biểu thức **exclude trước**, rồi tiếp tục áp dụng **include** trên kết quả. Vì thế, thêm một nhánh vào include không thể lấy lại nhánh đã bị exclude trước đó.

### 5.7. Kết quả rỗng hoặc thiếu trường: nên hiểu thế nào?

Ví dụ:

~~~http
GET /_cluster/health?filter_path=does_not_exist
~~~

Nếu đường dẫn không khớp trường trả về, response có thể rỗng hoặc không chứa trường được hỏi. Trước khi kết luận cluster không có dữ liệu, hãy chạy lại request **không dùng `filter_path`** để quan sát cấu trúc nguyên gốc.

Với API có dạng kết quả khác nhau khi thành công, thất bại hoặc bị hạn chế quyền, không nên dùng đường dẫn cố định quá hẹp rồi suy luận "trường không xuất hiện" tức là nghiệp vụ không xảy ra.

## 6. Lab thực hành: từ response đầy đủ đến response tối giản

Các lệnh sau dùng cú pháp **Kibana Dev Tools Console**. Ví dụ giả định Elasticsearch đã hoạt động và tài khoản có quyền tạo index, ghi document, search và đọc cluster health trong môi trường học tập.

### Bước 1 — Tạo index thử nghiệm

~~~http
PUT /lesson_response_demo
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
~~~

Lưu ý: tạo index với tên đã có sẽ lỗi, vì vậy bài lab phù hợp với môi trường mới. Không sử dụng các thao tác ghi này trên index production.

### Bước 2 — Thêm dữ liệu mẫu

~~~http
PUT /lesson_response_demo/_doc/p-001?refresh=true
Content-Type: application/json

{
  "name": "Học Elasticsearch từ cơ bản",
  "category": "book",
  "price": 250000,
  "in_stock": true
}
~~~

~~~http
PUT /lesson_response_demo/_doc/p-002?refresh=true
Content-Type: application/json

{
  "name": "Thực hành Elasticsearch REST API",
  "category": "book",
  "price": 320000,
  "in_stock": true
}
~~~

~~~http
PUT /lesson_response_demo/_doc/p-003?refresh=true
Content-Type: application/json

{
  "name": "Sổ tay kiến trúc cơ sở dữ liệu",
  "category": "book",
  "price": 180000,
  "in_stock": false
}
~~~

`refresh=true` được dùng để phục vụ demo: sau khi ghi, document có thể được tìm thấy ngay bằng search. Trong luồng ghi sản lượng cao, cần cân nhắc refresh interval, bulk indexing và yêu cầu near real-time; không nên tự động thêm `refresh=true` vào mọi request production.

### Bước 3 — Quan sát phản hồi truy vấn nguyên gốc

~~~http
POST /lesson_response_demo/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "size": 2
}
~~~

Hãy tìm các nhóm:

- `took`, `timed_out`: thời gian xử lý và tình trạng timeout.
- `_shards`: tổng quan số shard tham gia.
- `hits.total`: tổng số kết quả và `relation`.
- `hits.hits`: danh sách kết quả; mỗi hit có thể có `_id`, `_score` và `_source`.

Thông thường hai document `p-001` và `p-002` khớp. `_score` và thứ tự có thể khác theo analyzer, phiên bản, số lượng dữ liệu và các yếu tố relevance.

### Bước 4 — Chỉ nhận thông tin phục vụ danh sách tìm kiếm

~~~http
POST /lesson_response_demo/_search?pretty=true&filter_path=took,hits.total,hits.hits._id,hits.hits._score,hits.hits._source
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "_source": ["name", "price"],
  "size": 2
}
~~~

Phản hồi minh họa:

~~~json
{
  "took": 3,
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-002",
        "_score": 0.65,
        "_source": {
          "name": "Thực hành Elasticsearch REST API",
          "price": 320000
        }
      },
      {
        "_id": "p-001",
        "_score": 0.62,
        "_source": {
          "name": "Học Elasticsearch từ cơ bản",
          "price": 250000
        }
      }
    ]
  }
}
~~~

Đây là ví dụ minh họa hình dạng response; không cố định `took`, điểm số hoặc thứ tự khi chạy thực tế.

Trong request này:

1. `query.match` xác định **document khớp**.
2. `size=2` giới hạn **số hit trong trang**.
3. `_source` giữ **hai field** trong nội dung document.
4. `filter_path` giữ **metadata cần thiết** và nhánh `hits.hits._source`.
5. `pretty=true` giúp **đọc JSON dễ hơn**.

Mỗi thành phần có nhiệm vụ khác nhau và có thể dùng độc lập.

### Bước 5 — Thử `human` với API thống kê

~~~http
GET /_nodes/stats/jvm?human=true&filter_path=nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

Bật `pretty=true` nếu cần đọc thuận tiện hơn. Sau đó thay `human=true` thành `human=false` để so sánh các trường thuộc thống kê JVM. Nếu gặp lỗi 403, kiểm tra quyền giám sát của tài khoản thay vì thay đổi Query DSL.

### Bước 6 — Tạo bảng đếm gọn

~~~http
GET /lesson_response_demo/_count?filter_path=count
~~~

Phản hồi dự kiến sau ba lần ghi thành công:

~~~json
{
  "count": 3
}
~~~

Với thống kê vận hành, có thể rút gọn `_cluster/health`:

~~~http
GET /_cluster/health?pretty=true&filter_path=cluster_name,status,number_of_nodes,active_shards,unassigned_shards
~~~

Các trường `status`, `active_shards` và `unassigned_shards` có thể hữu ích khi xem nhanh cluster. Tuy nhiên, một tập trường health rút gọn không thay thế phân tích nguyên nhân khi cluster có sự cố.

### Bước 7 — Giữ đúng thông tin lỗi khi kiểm thử

Đầu tiên, chạy một request có tham số truy vấn sai để quan sát response lỗi:

~~~http
GET /lesson_response_demo/_search?size=not_a_number
~~~

Khi debug lỗi, hãy ưu tiên **không truyền `filter_path`**, hoặc đảm bảo vẫn nhìn được các nhánh `error` và `status`. Nếu chỉ chọn `hits.hits._id`, bạn có thể tự che nội dung giải thích lỗi từ server.

Đối với HTTP client, luôn đọc **HTTP status code** từ response, kể cả khi body đã bị rút gọn. Giá trị 4xx hoặc 5xx không trở thành thành công chỉ vì JSON bị lọc.

## 7. Dùng `curl` và mã hóa URL đúng cách

Với terminal, query string có thể chứa ký tự `&`, `*`, dấu phẩy hoặc dấu `-`. Hãy trích dẫn URL đúng theo shell và mã hóa tham số khi cần. Cách dùng `curl -G --data-urlencode` tránh việc phải tự xây chuỗi URL phức tạp.

Ví dụ minh họa qua HTTPS:

~~~bash
curl -sS -G 'https://es.example.invalid:9200/_cluster/health' \
  -H 'Authorization: ApiKey YOUR_API_KEY' \
  --data-urlencode 'pretty=true' \
  --data-urlencode 'filter_path=cluster_name,status,number_of_nodes'
~~~

`es.example.invalid` và `YOUR_API_KEY` là giá trị giả; thay bằng endpoint và thông tin xác thực của môi trường được cấp quyền. Không ghi API key thật vào repository hoặc log. Đối với Windows PowerShell, có thể gọi `curl.exe` và viết tham số trên một dòng hoặc theo cú pháp xuống dòng của PowerShell; dấu gạch chéo ngược nối dòng ở ví dụ trên là cú pháp shell kiểu Unix.

Ví dụ có wildcard:

~~~bash
curl -sS -G 'https://es.example.invalid:9200/_cluster/state' \
  -H 'Authorization: ApiKey YOUR_API_KEY' \
  --data-urlencode 'filter_path=metadata.indices.*.state,-metadata.indices.tmp-*'
~~~

Với request sử dụng body JSON, tiếp tục dùng `-H 'Content-Type: application/json'` và `--data-binary @request.json` khi đọc body từ file thích hợp. `pretty`, `human` và `filter_path` vẫn là query parameter của URL.

## 8. Các lỗi thường gặp và cách sửa

### 8.1. Tưởng `filter_path` giúp giảm số document được truy vấn

Sai:

~~~http
GET /lesson_response_demo/_search?filter_path=hits.hits._id
~~~

Request trên vẫn thực hiện logic tìm kiếm mặc định, chỉ đưa về nhánh ID của mỗi hit. Nếu cần lọc theo danh mục và giảm số lượng hit, phải viết query và `size` tương ứng:

~~~http
POST /lesson_response_demo/_search?filter_path=hits.hits._id
Content-Type: application/json

{
  "query": {
    "term": {
      "category": "book"
    }
  },
  "size": 5
}
~~~

Không nhầm giữa **response filtering** và **document filtering**.

### 8.2. Xóa mất số liệu cần cho ứng dụng

Ví dụ UI tính tổng số kết quả từ `hits.total.value`. Nếu client chỉ xin `hits.hits._source`, JSON không còn nhánh `hits.total`. Phép tìm kiếm vẫn chạy nhưng đoạn code tính tổng trang có thể lỗi hoặc hiển thị sai.

**Khắc phục:** xác định schema response mà client thực sự dùng trước khi cố rút ngắn. Chẳng hạn giữ:

~~~text
filter_path=took,hits.total,hits.hits._id,hits.hits._source
~~~

Nếu cần tổng số hit chính xác trong tập lớn, còn phải xét thiết lập `track_total_hits` của search API; chỉ giữ `hits.total` không tự làm phép đếm chính xác hơn.

### 8.3. `human=true` rồi xử lý string như số

Không nên tính ngưỡng RAM từ giá trị string `"1gb"`, hoặc so sánh thời gian từ `"2h"` dưới dạng chữ. Dùng `*_in_bytes`, `*_in_millis` và các trường số định lượng tương ứng.

### 8.4. Quá tin vào wildcard rộng

`filter_path=**.name` có thể khớp nhiều field `name` ở các mức khác nhau. Khi response schema thay đổi, tập trường trả về có thể rộng hơn chủ ý ban đầu.

**Khắc phục:** ưu tiên đường dẫn cụ thể khi định nghĩa hợp đồng API lâu dài, ví dụ `hits.hits._source.name` nếu cấu trúc API phù hợp, hoặc dùng `_source=name` kết hợp `filter_path=hits.hits._source`.

### 8.5. Dùng `filter_path` làm cơ chế bảo mật

`filter_path` **không phải cơ chế phân quyền hoặc bảo vệ dữ liệu**. Client có thể thay đổi query string nếu được quyền gọi endpoint. API ứng dụng và quyền truy cập Elasticsearch phải được thiết kế riêng: chỉ index dữ liệu cần thiết, phân quyền theo vai trò/tenant, lọc ở tầng tin cậy và hạn chế truy cập trực tiếp vào cluster.

`_source` filtering cũng là lựa chọn trả trường theo request; không thay thế kiểm soát quyền đối với dữ liệu nhạy cảm.

### 8.6. Ẩn các dấu hiệu lỗi trong Bulk API

Một response Bulk API có thể chứa `errors`, `items` và lỗi từng thao tác, ngay cả khi HTTP request được xử lý ở cấp giao thức. Nếu chọn `filter_path` quá hẹp để "cho output gọn", người vận hành có thể bỏ sót document thất bại.

Một biểu thức hữu ích khi kiểm tra kết quả bulk:

~~~text
filter_path=errors,items.*.status,items.*.error
~~~

Cần vẫn kiểm tra trạng thái từng item phù hợp với nghiệp vụ. Trường `errors` là chỉ báo tổng quát, còn lỗi của từng item cung cấp ngữ cảnh để xử lý retry. Đừng rút gọn cấu trúc lỗi trước khi hệ thống đã trích xuất và ghi nhận thông tin cần thiết.

### 8.7. Nhầm API thống kê JSON với CAT API

Nhóm CAT API được thiết kế trước hết để **con người đọc bảng văn bản**; một số endpoint có `format=json` và các tham số chọn cột riêng. Không nên suy luận rằng mọi hành vi trình bày bảng CAT tương đương lựa chọn `pretty/human/filter_path` của API JSON.

Với ứng dụng và collector tự động, thường nên chọn REST API trả JSON có schema phù hợp, rồi lọc response theo hợp đồng dữ liệu rõ ràng.

### 8.8. Chỉ nhìn `took` mà bỏ qua độ trễ mạng

`took` là số liệu thời gian xử lý tìm kiếm do Elasticsearch báo cáo. Nó không phải phép đo đầy đủ mọi thành phần từ trình duyệt tới server rồi quay về. Giảm response bằng `filter_path` có thể giảm byte truyền và chi phí client parse, nhưng không tự chứng minh giảm chi phí thực thi Query DSL, shard fan-out hay relevance scoring.

Khi tối ưu hiệu năng, đo riêng latency đầu cuối, `took`, kích thước payload, lượng hit và tải của cluster trên workload đại diện.

## 9. Chọn tham số theo từng tình huống thực tế

| Tình huống | Cấu hình gợi ý | Lý do |
|---|---|---|
| Đọc response khi học API | `pretty=true` | Dễ thấy nhánh JSON |
| Xem thời gian hoạt động và bộ nhớ node | `human=true&pretty=true` | Có biểu diễn thống kê dễ đọc |
| Collector lấy thống kê định lượng | `human=false` | Giữ trường số và đơn vị chuẩn |
| Giao diện tìm kiếm chỉ cần ID, tên, giá | `filter_path=hits.hits._id,hits.hits._source` + `_source=name,price` | Giảm phần metadata và field document |
| Phân trang dựa vào tổng hit | Thêm `hits.total` vào `filter_path` | Không mất thông tin phân trang |
| Đọc nhanh health cluster | `filter_path=cluster_name,status,number_of_nodes` | Rút gọn metadata hiển thị |
| Điều tra 4xx/5xx | Bỏ `filter_path` hoặc giữ `error,status` | Tránh che nguyên nhân lỗi |
| Kiểm tra kết quả bulk | Giữ `errors`, status/error của items | Nhận diện thất bại từng thao tác |
| Tối ưu truy vấn chậm | Dùng Query DSL, mapping, profile và benchmark | Ba tham số này không sửa logic tìm kiếm |

Với ứng dụng Java hoặc Spring Data Elasticsearch, các nguyên tắc vẫn giống REST API: request được gửi qua HTTP/client phù hợp, còn kiểu response mà chương trình ánh xạ phải tương thích với các trường thực sự trả về. Nếu client Java đang deserialize thành response object có các thành phần bắt buộc, đừng tự ý lọc mất trường cần thiết bằng `filter_path`. Tên option và khả năng truyền query parameter cụ thể phụ thuộc API/version của Java client hoặc Spring Data Elasticsearch đang dùng.

## 10. Bài tập tự thực hành

**Bài tập 1 — So sánh định dạng:** Gọi `GET /_cluster/health` trước và sau khi thêm `pretty=true`. Dùng một HTTP client hiển thị body thô và so sánh số byte/thụt lề. Giải thích vì sao trạng thái cluster không đổi.

**Bài tập 2 — Khảo sát `human`:** Dùng `GET /_nodes/stats/jvm?human=true` rồi `human=false`. Tìm một cặp field `uptime` và `uptime_in_millis`. Nếu không có quyền, ghi nhận lỗi và xác định quyền cần yêu cầu trong môi trường lab.

**Bài tập 3 — Trả đúng dữ liệu UI:** Trên index `lesson_response_demo`, tìm `"Elasticsearch"`. Thiết kế request chỉ trả `_id`, `name`, `price`, tổng hit và `took`; không trả `_shards`, `max_score` hoặc `_index`. Sử dụng đồng thời Query DSL `_source` và `filter_path`.

**Bài tập 4 — Include/exclude:** Dùng `_cluster/state` với `metadata.indices.*.state`; sau đó loại trừ các index bắt đầu bằng `tmp-`. Quan sát kết quả và giải thích thứ tự áp dụng exclude/include. Chỉ chạy trong cluster lab nếu tài khoản có quyền xem state.

**Bài tập 5 — Phản hồi khi lỗi:** Cố ý gửi `size=not_a_number` tới search API. So sánh HTTP status và JSON lỗi khi có/không có `filter_path=hits.hits._id`. Giải thích tại sao log HTTP status quan trọng cho giám sát tự động.

### Gợi ý đáp án bài tập 3

~~~http
POST /lesson_response_demo/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "size": 10
}
~~~

Sau khi chạy, hãy xem `hits.total.value` và `hits.total.relation` để hiểu tổng hit, thay vì mặc định mọi giá trị tổng đều là số đếm chính xác trong mọi tình huống.

## 11. Tổng kết và tài liệu tham khảo

Nhớ ba câu hỏi trước khi thêm query parameter:

1. **Muốn JSON dễ đọc hơn?** Bật `pretty=true`.
2. **Muốn thống kê có đơn vị dễ hiểu?** Bật `human=true` trên API có hỗ trợ; máy móc vẫn nên dùng số thô.
3. **Muốn phản hồi chỉ gồm các trường cần thiết?** Dùng `filter_path`; nếu muốn giảm field nội dung document, phối hợp với `_source`.

Khi tích hợp production, đặt yêu cầu về schema và khả năng quan sát lỗi lên trước việc rút gọn response. `filter_path` hỗ trợ giảm payload và làm cho output tập trung hơn, nhưng không quyết định quyền truy cập, không thay Query DSL và không thay cơ chế xử lý lỗi của ứng dụng.

Nguồn tham khảo chính thức:

- [Elasticsearch API common options — pretty, human readable output, response filtering](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options)
- [Elasticsearch REST APIs — nhóm API và lưu ý CAT API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis)
- [Elasticsearch Get node statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats)
