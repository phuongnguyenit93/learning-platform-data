# Reindex dữ liệu không tương thích với phiên bản đích

Khi nâng cấp Elasticsearch hoặc di chuyển dữ liệu sang một cluster mới, index cũ có thể không còn phù hợp với phiên bản đích. Nguyên nhân thường gặp là index được tạo bởi một major version quá cũ, mapping có kiểu field không còn phù hợp, analyzer hoặc plugin đã thay đổi, hay ứng dụng cần chuyển đổi cấu trúc document. Trong những trường hợp đó, cách an toàn thường là tạo index mới với mapping và settings của phiên bản đích, sau đó đọc document từ nguồn và lập chỉ mục lại bằng Reindex API.

Reindex tạo lại inverted index và các cấu trúc tìm kiếm từ nội dung `_source` trong index nguồn. Quá trình này giúp dữ liệu được lập chỉ mục theo mapping, analyzer và cấu hình mới. Reindex không phải thao tác đổi phiên bản tại chỗ và cũng không tự sao chép toàn bộ cấu hình index. Cần thiết kế rõ nguồn, đích, chuyển đổi dữ liệu, thời điểm bắt kịp ghi mới, kiểm chứng và cutover.

## 1. Khi nào cần reindex?

Hãy cân nhắc reindex khi cần thay đổi cấu trúc hoặc cách Elasticsearch lập chỉ mục dữ liệu mà không thể thực hiện an toàn trên index hiện tại.

| Nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Index được tạo bởi phiên bản cũ | Index từ một major version không còn được phiên bản đích hỗ trợ mở trực tiếp | Đi theo đường nâng cấp được hỗ trợ hoặc reindex từ cluster nguồn tương thích |
| Thay đổi mapping | `text` cần chuyển thành `keyword`, đổi kiểu số, thêm `nested` hoặc điều chỉnh `date` format | Tạo index mới với mapping đúng rồi reindex |
| Thay đổi analyzer | Cần tokenizer, filter, synonym hoặc normalizer mới | Tạo index mới với analysis settings mới và lập chỉ mục lại |
| Thay đổi mô hình document | Tách field, đổi tên field, chuẩn hóa dữ liệu hoặc gom nhiều field | Dùng script hoặc ingest pipeline trong lúc reindex |
| Thay đổi plugin hoặc tính năng | Plugin cũ không tương thích với phiên bản đích hoặc cần thay cách lưu vector | Chuẩn bị plugin/tính năng tương thích và chuyển đổi sang index mới |
| Chuyển cluster hoặc phần cứng | Di chuyển sang cluster mới, region khác hoặc topology mới | Remote reindex hoặc pipeline ETL có kiểm soát |

Không phải mọi lần nâng cấp Elasticsearch đều bắt buộc reindex. Nếu phiên bản đích hỗ trợ đọc index hiện tại theo đường nâng cấp đã công bố, có thể nâng cấp cluster theo quy trình chuẩn và giữ nguyên index. Reindex thường cần thiết khi định dạng index không tương thích, khi thay đổi mapping/analyzer không thể áp dụng tại chỗ hoặc khi muốn chủ động dựng lại dữ liệu.

Phân biệt hai vấn đề:

- **Cluster upgrade:** nâng cấp binary, node, cluster metadata và các thành phần vận hành theo đường nâng cấp được hỗ trợ.
- **Data reindex:** tạo index mới và lập chỉ mục lại document theo mapping/settings của phiên bản đích.

Reindex không thay thế quy trình nâng cấp cluster. Một index quá cũ có thể không mở được trên cluster đích, khiến local `_reindex` không thể đọc nguồn. Khi đó cần nâng cấp cluster nguồn qua các phiên bản trung gian được hỗ trợ hoặc dùng remote reindex từ cluster nguồn tương thích theo ma trận phiên bản của Elasticsearch.

## 2. Xác định chính xác điểm không tương thích

Trước khi tạo index mới, hãy xác định incompatibility nằm ở định dạng index, mapping, analyzer, plugin, document hay API của ứng dụng. Đọc thông tin cluster và index nguồn:

```http
GET /
GET /_cat/nodes?v
GET /_cat/indices?v
GET /products-v1/_settings?include_defaults=true
GET /products-v1/_mapping
GET /products-v1/_alias
GET /_cluster/health?pretty
```

Ghi lại ít nhất:

- Phiên bản Elasticsearch của source và target, phiên bản tạo index nguồn nếu có thể xác định.
- Số lượng primary shard, replica, trạng thái shard và dung lượng dữ liệu.
- Mapping, dynamic templates, analyzer, normalizer, synonym và custom plugin có liên quan.
- Alias, write index, routing, ingest pipeline, index template và lifecycle policy.
- Các field có dữ liệu không đồng nhất hoặc không tương thích với mapping đích.
- Tốc độ ghi mới, retention của event log/CDC và khoảng thời gian có thể duy trì migration.

API Field Capabilities giúp xem một field có kiểu khác nhau giữa nhiều index hay không:

```http
GET /products-v1/_field_caps?fields=product_id,price,created_at,status
```

Nếu nhiều index nguồn có cùng tên field nhưng kiểu khác nhau, cần chuẩn hóa trước khi hợp nhất chúng vào một index đích. Ví dụ `price` có nơi là `long`, nơi là `keyword`; reindex trực tiếp có thể thất bại hoặc tạo dữ liệu sai nếu không chuyển đổi rõ ràng.

### Kiểm tra `_source`

Reindex đọc nội dung document từ `_source`. Nếu index nguồn tắt `_source`, hoặc `_source` không còn chứa field cần thiết do source filtering hoặc quá trình ingest trước đó, không thể tái tạo đầy đủ document chỉ từ inverted index. Cần tìm bản sao chuẩn ở database, data lake, snapshot phù hợp hoặc nguồn event để dựng lại.

Không nên giả định snapshot sẽ chuyển đổi định dạng index cũ sang định dạng mới. Snapshot là cơ chế backup/restore theo các quy tắc tương thích phiên bản; nó không tự biến một mapping sai hoặc một index không được phiên bản đích hỗ trợ thành cấu trúc mới. Hãy kiểm tra ma trận snapshot compatibility và có bài restore thử nghiệm trước khi dựa vào snapshot trong kế hoạch migration.

## 3. Lập kế hoạch nguồn, đích và thời gian chuyển đổi

Một migration cần có điểm bắt đầu, checkpoint và điều kiện kết thúc. Hãy xác định rõ index nguồn, index đích, dữ liệu được chọn, cách xử lý document thay đổi trong lúc reindex và cách đưa luồng ghi mới sang đích.

Ví dụ kế hoạch:

| Thành phần | Giá trị minh họa |
|---|---|
| Source index | `products-v1` |
| Target index | `products-v2` |
| Read alias | `products-read` |
| Write alias | `products-write` |
| Migration start | Checkpoint `T0` hoặc CDC offset `L0` |
| Reindex strategy | Reindex nền, sau đó phát lại thay đổi từ `L0` |
| Cutover | Tạm dừng writer ngắn, bắt kịp CDC, xác minh rồi chuyển alias |
| Rollback window | Giữ index cũ và ghi nhận thay đổi sau cutover |

Hãy dự trù dung lượng cho index đích, segment merge, translog, replica, snapshot và khoảng trống vận hành. Trong thời gian reindex, source và target có thể cùng tồn tại; dung lượng đĩa và I/O thường tăng đáng kể. Đặt số shard đích theo kích thước dữ liệu và tải dự kiến, không sao chép máy móc số shard cũ.

Trước migration, tạo snapshot thành công của nguồn và kiểm tra repository. Snapshot bảo vệ khả năng quay lại dữ liệu gốc; reindex target nên có thể xóa và tạo lại trong môi trường thử nghiệm mà không ảnh hưởng nguồn.

## 4. Tạo index đích với mapping và settings mới

Reindex không tự sao chép mapping, analysis settings, số shard, replica, index template, alias hay lifecycle policy từ nguồn. Hãy tạo index đích trước với đầy đủ cấu hình cần thiết.

Ví dụ tạo index mới cho catalog sản phẩm:

```http
PUT /products-v2
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword", "normalizer": "folded_keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "status": { "type": "keyword" },
      "created_at": { "type": "date", "format": "strict_date_optional_time||epoch_millis" },
      "source_version": { "type": "long" }
    }
  }
}
```

Ví dụ này minh họa việc chuẩn hóa `name` cho truy vấn chính xác không phân biệt dấu và chữ hoa/thường, đồng thời dùng `scaled_float` cho giá. Cần xác định chính xác đơn vị tiền, độ chính xác và quy tắc làm tròn trước khi chuyển đổi. Nếu nguồn lưu giá bằng đơn vị nhỏ nhất như đồng hoặc cent, có thể giữ `long` để tránh sai số số thực.

Kiểm tra index đích trước khi reindex:

```http
GET /products-v2/_settings
GET /products-v2/_mapping
GET /_cat/shards/products-v2?v
```

Nếu dùng custom analyzer, synonym file, plugin hoặc ingest pipeline, xác minh tất cả node đích đều có cấu hình và plugin tương thích. Không để một số node có analyzer/plugin khác phiên bản vì việc phân bổ shard hoặc reindex có thể thất bại khi shard chuyển node.

## 5. Chọn local reindex hay remote reindex

Elasticsearch có hai cách thường dùng để đọc dữ liệu nguồn:

| Cách | Mô tả | Phù hợp khi |
|---|---|---|
| Local reindex | Source và destination nằm trong cùng cluster | Index nguồn mở được trên cluster và chỉ cần chuyển đổi cấu trúc |
| Remote reindex | Cluster đích đọc dữ liệu từ một cluster nguồn khác | Di chuyển giữa cluster, source version và target version có đường tương thích được hỗ trợ |

### Local reindex

Local reindex phù hợp khi index nguồn đã mở được trên cluster. Target index phải tồn tại trước khi gọi API. Ví dụ:

```http
POST /_reindex?wait_for_completion=true
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create",
    "routing": "keep"
  }
}
```

`_id` của document nguồn được giữ lại. `routing: keep` giữ routing nguồn; nếu hệ thống không dùng custom routing, có thể bỏ field này. Giữ routing chỉ đúng khi routing cũ vẫn phù hợp với cách truy vấn và phân bố shard của index đích. Nếu thay đổi routing strategy, cần chọn và kiểm thử cách gán routing mới thay vì giữ nguyên một cách máy móc.

`op_type: create` khiến thao tác chỉ tạo document chưa tồn tại. Nó hữu ích khi muốn tránh ghi đè document đã có ở đích, nhưng các xung đột cần được xử lý rõ ràng. Nếu migration được chạy lại, hãy xác định cách phân biệt document đã được sao chép từ lần trước với document có dữ liệu khác.

### Remote reindex

Remote reindex cho phép cluster đích đọc document từ cluster nguồn qua HTTP. Ví dụ minh họa:

```http
POST /_reindex?wait_for_completion=false
Content-Type: application/json

{
  "source": {
    "remote": {
      "host": "https://legacy-es.example:9200",
      "username": "reindex_reader",
      "password": "REPLACE_WITH_SECRET"
    },
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

Thông tin xác thực trong ví dụ chỉ để minh họa cấu trúc request. Không lưu mật khẩu thật trong source code, shell history hoặc tài liệu; dùng secret manager hoặc cơ chế bảo mật được tổ chức phê duyệt. Cluster đích phải được cấu hình cho phép kết nối đến host nguồn theo cơ chế allowlist của phiên bản đang chạy. Tên setting và giới hạn remote reindex có thể khác giữa các phiên bản, vì vậy hãy đối chiếu tài liệu đúng phiên bản đích.

Remote reindex yêu cầu source cluster có thể truy cập qua mạng, người dùng đọc có quyền phù hợp và source document có `_source`. Hãy kiểm tra TLS, chứng chỉ, DNS, firewall, timeout, giới hạn response và khả năng tải của source cluster. Remote reindex không phải cách vượt qua mọi rào cản tương thích; cần xác nhận source version nằm trong phạm vi mà target hỗ trợ đọc.

Nếu index cũ không thể mở trên bất kỳ cluster tương thích nào, có thể phải nâng cấp cluster nguồn qua một hoặc nhiều phiên bản trung gian theo đường được hỗ trợ trước khi remote reindex. Một lựa chọn khác là trích xuất từ nguồn dữ liệu chuẩn rồi ingest vào index đích bằng Bulk API.

## 6. Chuyển đổi document trong lúc reindex

Reindex có thể lọc document bằng query, đổi tên hoặc tạo field bằng script, và áp dụng ingest pipeline ở đích. Chuyển đổi nên có quy tắc xác định, có thể chạy lại và được kiểm tra trên mẫu dữ liệu đại diện.

### Lọc dữ liệu bằng query

Ví dụ chỉ chuyển các sản phẩm đang hoạt động:

```http
POST /_reindex
Content-Type: application/json

{
  "source": {
    "index": "products-v1",
    "query": {
      "term": {
        "status": "ACTIVE"
      }
    }
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Trước khi dùng bộ lọc, hãy xác định các document bị loại có cần lưu trữ, chuyển sang index khác hay được xóa theo chính sách nghiệp vụ. Đếm số document khớp query ở nguồn và so sánh với kết quả đích.

### Đổi tên và chuẩn hóa field bằng script

Ví dụ chuyển field `product_name` cũ thành `name` mới và chuẩn hóa giá:

```http
POST /_reindex
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.name = ctx._source.remove('product_name'); if (ctx._source.price_cents != null) { ctx._source.price = ctx._source.remove('price_cents') / 100.0; }"
  }
}
```

Đây là ví dụ đơn giản. Với dữ liệu tiền tệ hoặc phép chuyển đổi yêu cầu độ chính xác cao, hãy dùng quy tắc số nguyên/decimal phù hợp và kiểm tra sai số làm tròn. Script phải xử lý field thiếu, null, kiểu dữ liệu không đồng nhất và dữ liệu ngoại lệ. Nên thử với một tập document nhỏ trước khi chạy toàn bộ.

### Dùng ingest pipeline

Nếu logic chuẩn hóa được dùng chung cho cả dữ liệu mới và reindex, có thể đặt logic trong ingest pipeline:

```http
PUT /_ingest/pipeline/products-v2-normalize
Content-Type: application/json

{
  "processors": [
    {
      "rename": {
        "field": "product_name",
        "target_field": "name",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "field": "schema_version",
        "value": 2
      }
    }
  ]
}
```

Gắn pipeline vào destination của reindex:

```json
{
  "dest": {
    "index": "products-v2",
    "pipeline": "products-v2-normalize"
  }
}
```

Pipeline cần có tính xác định và tương thích với mọi node có thể xử lý ingest. Khi thay đổi pipeline giữa chừng, ghi nhận phiên bản chuyển đổi để biết document nào được xử lý bằng logic nào. Nếu phải chạy lại, hãy xác định có thể áp dụng pipeline nhiều lần mà không tạo field sai hoặc nhân đôi dữ liệu hay không.

## 7. Bảo toàn document ID, routing và version

Định danh ổn định giúp giữ một document đại diện cho cùng thực thể sau migration. Tuy nhiên, cần kiểm tra cả `_id`, routing và version vì chúng ảnh hưởng đến việc ghi đè, truy vấn và đồng bộ tiếp theo.

### Document ID

Mặc định Reindex API giữ `_id` của document nguồn. Nếu script thay `_id`, hãy bảo đảm khóa mới là duy nhất và được áp dụng nhất quán cho cả luồng ghi mới. Không tạo UUID ngẫu nhiên khi chạy migration vì cùng một thực thể có thể trở thành document khác sau mỗi lần chạy.

### Routing

Nếu source dùng custom routing, hãy kiểm tra target có tiếp tục dùng cùng routing strategy không. Cùng `_id` nhưng routing khác nhau có thể định tuyến thao tác đến shard khác nhau. Khi đổi routing, cần cập nhật mọi writer, reader, get, update và delete cùng thời điểm cutover.

### Version

Reindex có tùy chọn `version_type` ở destination. Mặc định là `internal`, nghĩa là Elasticsearch quản lý version ở index đích. Nếu cần sao chép `_version` của document nguồn, có thể cân nhắc `external`; cần hiểu version conflict và kiểm thử trước khi chạy. `_seq_no` và `_primary_term` là metadata concurrency của shard, không được bảo toàn như một lịch sử giao dịch có thể chuyển nguyên trạng sang index mới.

Nếu nguồn có field `source_version` do hệ thống nghiệp vụ cấp, hãy giữ field này trong `_source` và dùng nó cho quá trình CDC hoặc replay sau migration. Không nhầm `_version` nội bộ của Elasticsearch với revision nghiệp vụ. Chúng có phạm vi và mục đích khác nhau.

## 8. Điều khiển tốc độ và theo dõi reindex task

Reindex tiêu thụ CPU, heap, I/O, mạng và tài nguyên merge. Chạy quá nhanh có thể làm ảnh hưởng truy vấn và luồng ghi đang hoạt động. Hãy bắt đầu với batch nhỏ, theo dõi tải và tăng dần.

Có thể điều khiển kích thước batch bằng `source.size`, số slice bằng `slices`, và tốc độ bằng `requests_per_second`:

```http
POST /_reindex?wait_for_completion=false&slices=auto&requests_per_second=500
Content-Type: application/json

{
  "source": {
    "index": "products-v1",
    "size": 500
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

Khi `wait_for_completion=false`, API trả về task ID. Theo dõi tiến trình:

```http
GET /_tasks/<task_id>
```

Kết quả task có thể cung cấp số document đã xử lý, số lỗi, thời gian chạy, trạng thái throttling và lỗi theo từng batch. Nếu cần dừng:

```http
POST /_tasks/<task_id>/_cancel
```

Sau khi thay đổi tải, có thể điều chỉnh tốc độ task bằng API rethrottle phù hợp với phiên bản Elasticsearch đang dùng. Không giả định task đã hoàn tất chỉ vì client không còn chờ response; hãy kiểm tra task state và kết quả cuối cùng.

Các chỉ số nên theo dõi trong lúc chạy:

- CPU, heap pressure, garbage collection và thread pool rejection.
- Disk I/O, dung lượng trống, translog và segment merge.
- Network throughput giữa source và target.
- Search latency và write latency của luồng production.
- Bulk/reindex failures, version conflicts, số document đã xử lý và task duration.
- Cluster health, unassigned shard và recovery đang chạy.

Nếu target bị write rejection hoặc search latency vượt ngưỡng, giảm `requests_per_second`, giảm concurrency hoặc tạm dừng task. Đừng tăng số slice chỉ để hoàn tất nhanh hơn; quá nhiều slice có thể làm tăng overhead và cạnh tranh tài nguyên.

## 9. Xử lý lỗi, conflict và chạy lại migration

Reindex có thể hoàn tất một phần rồi gặp lỗi. Response thường chứa các bộ đếm như `total`, `created`, `updated`, `deleted`, `batches`, `version_conflicts`, `noops` và `failures`. Hãy lưu response và task result để có thể xác định phạm vi cần chạy lại.

### Mapping hoặc parsing error

Nếu document không phù hợp mapping đích, xác định field và payload gây lỗi. Có thể sửa mapping bằng cách tạo lại index đích nếu kiểu field không thể đổi tại chỗ, hoặc sửa script/pipeline để chuẩn hóa dữ liệu. Không bỏ qua hàng loạt lỗi mapping chỉ để task trả trạng thái hoàn tất.

### Version conflict

Khi dùng `op_type: create`, document đã tồn tại ở đích có thể tạo conflict. Điều này có thể xảy ra khi chạy lại một migration đã thực hiện một phần. `conflicts: proceed` cho phép tiếp tục qua version conflict, nhưng chỉ nên dùng khi đã xác minh các document hiện hữu là bản sao đúng hoặc có quy tắc cập nhật riêng. Nó không sửa dữ liệu khác nhau và không giải quyết lỗi mapping hay lỗi script.

Ví dụ cho một lượt chạy lại có chủ đích:

```http
POST /_reindex?wait_for_completion=true
Content-Type: application/json

{
  "conflicts": "proceed",
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2",
    "op_type": "create"
  }
}
```

Trước khi chạy, hãy xác nhận target chỉ chứa document của migration này và những conflict là expected. Nếu document đích có thể được writer mới cập nhật, `create` giúp tránh ghi đè nó; nhưng source document mới hoặc đã thay đổi trong thời gian migration cần được đưa sang bằng CDC hoặc một lượt catch-up có version.

### Lỗi tạm thời và task bị dừng

Nếu task bị hủy hoặc node gặp sự cố, kiểm tra task status và target index. Reindex không phải một transaction nguyên tử cho toàn bộ index; một phần document có thể đã được ghi. Có thể chạy lại bằng ID ổn định, `op_type: create` và conflict policy phù hợp, hoặc xóa target lab rồi chạy lại từ đầu nếu chưa có dữ liệu cần giữ.

Không xóa target production khi chưa xác định dữ liệu đã được ghi bởi writer nào. Trong migration có ghi song song, cần lưu checkpoint và dùng source version để quyết định bản nào mới hơn.

## 10. Đồng bộ thay đổi phát sinh trong lúc reindex

Reindex đọc dữ liệu nguồn theo một tiến trình kéo dài. Nếu ứng dụng tiếp tục cập nhật source index, document thay đổi sau khi scroll đã đi qua có thể không được đưa sang target ở trạng thái mới nhất. Document bị xóa trong lúc reindex cũng cần được phản ánh ở đích. Vì vậy, một lần reindex đơn lẻ không đủ để bảo đảm target bắt kịp nguồn đang ghi liên tục.

Có ba chiến lược thường dùng.

### Tạm dừng ghi trong thời gian migration

Phù hợp khi dữ liệu nhỏ hoặc có maintenance window. Tạm dừng writer, đợi các request đang chạy hoàn tất, reindex toàn bộ, đối soát rồi chuyển alias. Cách này đơn giản nhưng gây downtime ghi trong suốt thời gian migration.

### Dual-write có kiểm soát

Ứng dụng ghi vào source và target trong cùng luồng. Cách này giảm khoảng catch-up sau backfill nhưng tạo ra bài toán partial failure: một lần ghi có thể thành công ở source nhưng thất bại ở target hoặc ngược lại. Cần outbox, retry, event ID, source version và đối soát để phát hiện ghi lệch. Không coi hai lần ghi độc lập là một transaction nguyên tử.

### Backfill kết hợp CDC hoặc outbox

Đây thường là lựa chọn phù hợp cho migration ít downtime:

1. Xác định checkpoint nguồn `L0` và bắt đầu lưu mọi thay đổi sau checkpoint đó bằng CDC hoặc transactional outbox.
2. Reindex snapshot dữ liệu hiện có vào target.
3. Phát lại các thay đổi sau `L0` theo thứ tự nguồn, giữ nguyên event ID và source version.
4. Tiếp tục tiêu thụ CDC cho đến khi target bắt kịp luồng live.
5. Tạm dừng writer trong một khoảng ngắn, chờ xử lý hết phần còn lại và ghi lại checkpoint cuối.
6. Đối soát dữ liệu và chuyển alias.
7. Mở writer trên target và theo dõi trong thời gian ổn định.

Ranh giới snapshot/CDC phải nhất quán. Nếu không có checkpoint chung, có thể bỏ sót event giữa lúc chụp dữ liệu và bắt đầu capture. Với event dạng delta, phải bảo toàn thứ tự; với event chứa trạng thái đầy đủ, source version có thể giúp bỏ qua event cũ hơn.

## 11. Kiểm chứng kết quả sau reindex

Một task báo thành công chỉ cho biết các thao tác reindex đã hoàn tất theo điều kiện API. Cần kiểm tra dữ liệu và hành vi tìm kiếm trước cutover.

### So sánh số lượng và tập khóa

Đếm document ở hai index:

```http
GET /products-v1/_count
GET /products-v2/_count
```

Nếu có filter, routing hoặc query giới hạn dữ liệu, hãy dùng cùng phạm vi logic ở cả hai bên. Count bằng nhau không chứng minh document giống nhau; một document thiếu và một document thừa vẫn có thể cho cùng số lượng.

Đối chiếu tập business key theo từng tenant hoặc hash bucket. Với index lớn, chia thành các phân vùng nhỏ để tìm chênh lệch và chạy lại riêng phần lỗi. Không dùng `_id` làm khóa so sánh duy nhất nếu quy tắc ID đã thay đổi trong migration.

### So sánh version và checksum

Nếu nguồn có `source_version`, so sánh version theo từng entity. Với các field quan trọng, tạo checksum từ biểu diễn chuẩn hóa của dữ liệu nghiệp vụ, chẳng hạn tenant, product ID, name, price và trạng thái. Cùng một quy tắc canonicalization phải được dùng ở cả source và target.

Không băm JSON serialize tùy tiện vì thứ tự field, định dạng ngày giờ, số thập phân và Unicode có thể khác nhau. Hãy chuẩn hóa null, timezone, số và thứ tự field trước khi tính checksum.

### So sánh mapping và hành vi truy vấn

Kiểm tra mapping đích và `_field_caps`. Chạy một tập query đại diện gồm exact match, full-text, sort, range, aggregation, nested query và filter theo tenant. Nếu analyzer thay đổi, so sánh token hoặc kết quả truy vấn trên bộ dữ liệu chuẩn để xác nhận thay đổi relevance là chủ đích.

Reindex tạo lại inverted index theo analyzer đích, nhưng không tự bảo đảm kết quả tìm kiếm giống nguồn. Thay đổi tokenizer, synonym, normalizer, similarity, field type hoặc default settings có thể làm thay đổi số hit và thứ tự relevance. Hãy ghi nhận những thay đổi được mong đợi và đặt ngưỡng chấp nhận.

### Refresh và search visibility

Document được ghi thành công có thể chưa xuất hiện ngay trong search do refresh interval. Trước khi so sánh search result, hãy đợi refresh hoặc dùng `refresh=wait_for` trong môi trường kiểm thử. Không dùng refresh cưỡng bức liên tục trong migration lớn vì có thể làm giảm hiệu năng indexing.

## 12. Cutover bằng alias và kế hoạch rollback

Ứng dụng nên truy cập index qua alias để migration có thể chuyển đích mà không cần đổi tên index trong mọi service. Ví dụ alias đọc và ghi:

```http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

Alias actions trong cùng request được áp dụng như một thay đổi cluster state. Ví dụ giả định alias cũ đang trỏ đến `products-v1` và không có writer nào ghi trực tiếp vào index vật lý. Trước cutover, xác minh mọi ứng dụng, job, ingest pipeline và connector đều dùng alias phù hợp.

Một trình tự cutover an toàn:

1. Hoàn tất backfill và CDC catch-up.
2. Tạm dừng writer hoặc chuyển sang chế độ bảo trì ngắn.
3. Đợi các request đang xử lý hoàn tất và ghi lại checkpoint cuối.
4. Đối soát count, business key, source version, checksum và truy vấn đại diện.
5. Chuyển alias đọc/ghi sang target.
6. Gửi canary request, xác minh đọc và ghi qua alias.
7. Mở lại writer và theo dõi lỗi, latency, indexing rate và query behavior.
8. Giữ source index trong rollback window theo chính sách.

Rollback không chỉ là đổi alias về source. Nếu target đã nhận các cập nhật mới sau cutover, source có thể đã lỗi thời. Cần xác định cách đồng bộ ngược các thay đổi, giữ dual-write trong thời gian ngắn hoặc chấp nhận một khoảng dừng ghi để đối soát và backfill. Không xóa source cho đến khi rollback window kết thúc và dữ liệu target đã được xác nhận.

## 13. Reindex vào data stream

Nếu đích là data stream, hãy tạo data stream và index template trước. Reindex vào data stream yêu cầu thao tác tạo document (`create`) vì data stream được thiết kế cho dữ liệu append-only. Không dùng quy trình reindex vào data stream như cách cập nhật document hiện có.

Với dữ liệu lịch sử, kiểm tra timestamp và data stream backing index lifecycle để bảo đảm document được lưu ở backing index phù hợp. Nếu cần cập nhật hoặc xóa dữ liệu cũ, hãy xác định chính sách hỗ trợ và thao tác với backing index theo tài liệu phiên bản đang chạy. Không giả định alias thông thường và data stream có cùng semantics ghi.

## 14. Checklist trước khi chạy migration

1. Đã xác định incompatibility là định dạng index, mapping, analyzer, plugin hay document schema chưa?
2. Source và target version có nằm trong đường tương thích được hỗ trợ cho local/remote reindex không?
3. `_source` có bật và chứa đủ dữ liệu để dựng document mới không?
4. Đã snapshot nguồn và kiểm tra khả năng restore chưa?
5. Target index có mapping, analysis settings, template, pipeline, alias và replica phù hợp chưa?
6. Quy tắc chuyển đổi có xử lý null, field thiếu, kiểu dữ liệu sai và độ chính xác số chưa?
7. `_id`, routing, source version và event ID có được bảo toàn hoặc chuyển đổi có chủ đích không?
8. Đã thử reindex trên một tập dữ liệu nhỏ và kiểm tra task failures chưa?
9. Có giới hạn tốc độ, theo dõi task, cluster load và cơ chế dừng không?
10. Có checkpoint/CDC hoặc maintenance window để không bỏ sót ghi mới và delete không?
11. Đã đối soát count, key, version, checksum, mapping và query behavior chưa?
12. Cutover/rollback có owner, thời gian và quy trình xử lý writer đang chạy không?

## 15. Những sai lầm thường gặp

- **Coi reindex là cluster upgrade:** reindex chỉ chuyển document; nó không nâng cấp node, plugin hoặc cluster metadata.
- **Giả định target tự nhận mapping nguồn:** target index cần được tạo trước với mapping và settings đúng.
- **Không kiểm tra `_source`:** nếu thiếu `_source`, reindex không thể dựng lại đầy đủ document.
- **Chạy reindex từ index không mở được:** local reindex không thể đọc source index bị phiên bản đích từ chối; cần đường nâng cấp trung gian hoặc remote reindex tương thích.
- **Bỏ qua lỗi task:** task có thể hoàn tất một phần. Hãy đọc `failures`, conflict và task status.
- **Chạy quá tải:** reindex có thể làm tăng latency và write rejection. Hãy throttle và theo dõi.
- **Bỏ qua thay đổi trong lúc reindex:** update/delete mới có thể không được phản ánh ở target. Hãy dùng maintenance window hoặc CDC/outbox.
- **Chỉ so sánh count:** count bằng nhau không chứng minh tập document giống nhau. Hãy đối chiếu key, version và checksum.
- **Chuyển alias quá sớm:** target có thể chưa bắt kịp nguồn hoặc còn lỗi mapping. Hãy hoàn tất kiểm chứng trước cutover.
- **Rollback mà không đồng bộ ngược:** source có thể thiếu dữ liệu được ghi sau cutover. Hãy xác định rollback data path trước khi mở traffic.

Reindex dữ liệu không tương thích là một quy trình migration có kiểm soát: hiểu rõ giới hạn phiên bản, dựng index đích, chuyển đổi document xác định, theo dõi task, bắt kịp thay đổi nguồn và kiểm chứng trước khi chuyển alias. Khi giữ được ID, routing và source version cùng một checkpoint đáng tin cậy, hệ thống có thể thay đổi cấu trúc lưu trữ và cách lập chỉ mục mà vẫn duy trì tính nhất quán của dữ liệu nghiệp vụ.
