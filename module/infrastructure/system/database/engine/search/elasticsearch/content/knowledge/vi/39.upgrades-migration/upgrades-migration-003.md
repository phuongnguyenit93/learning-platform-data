# Sao lưu và diễn tập nâng cấp trên dữ liệu đại diện

Nâng cấp Elasticsearch tác động đến dữ liệu, mapping, plugin, cấu hình node và cách ứng dụng kết nối. Một bản sao lưu chỉ có giá trị khi có thể khôi phục được; một kế hoạch nâng cấp chỉ đáng tin cậy khi đã được chạy thử trên môi trường và dữ liệu đủ giống hệ thống thật.

Bài học này thuộc chương **Nâng cấp và di chuyển** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Ta sẽ chuẩn bị snapshot, kiểm tra khả năng restore, dựng môi trường diễn tập từ dữ liệu đại diện, chạy thử quy trình nâng cấp và xác định cách quay lui khi kết quả không đạt yêu cầu.

## 1. Mục tiêu của một lần diễn tập

Một buổi diễn tập cần trả lời được bốn câu hỏi:

1. Có thể tạo snapshot đầy đủ và xác nhận snapshot không lỗi không?
2. Có thể khôi phục dữ liệu cùng metadata cần thiết vào một môi trường độc lập không?
3. Phiên bản đích có đọc được dữ liệu, mapping, data stream và cấu hình ứng dụng đang sử dụng không?
4. Quy trình nâng cấp, kiểm tra sau nâng cấp và quay lui có thể hoàn thành trong thời gian cho phép không?

Không nên chỉ kiểm tra rằng API snapshot trả về trạng thái thành công. Bài diễn tập phải đi tiếp đến restore, truy vấn dữ liệu, kiểm tra ingest, kiểm tra ứng dụng và đo thời gian phục hồi.

Cần phân biệt hai mục tiêu:

- **Diễn tập restore:** lấy snapshot từ hệ thống nguồn và khôi phục vào một cluster thử nghiệm. Mục tiêu là xác minh repository, snapshot, khả năng tương thích và tính đầy đủ của dữ liệu.
- **Diễn tập nâng cấp tại chỗ:** dựng một cluster thử nghiệm ở phiên bản nguồn từ snapshot, sau đó nâng cấp cluster đó theo đúng lộ trình dự kiến. Mục tiêu là kiểm tra từng bước nâng cấp, plugin, cấu hình node và hành vi của cluster sau nâng cấp.

Khôi phục snapshot trực tiếp vào cluster phiên bản mới hữu ích để kiểm tra khả năng tương thích của snapshot và dữ liệu. Tuy nhiên, thao tác này không thay thế việc diễn tập quy trình rolling upgrade hoặc full-cluster restart nếu hệ thống production sẽ dùng một trong các chiến lược đó.

## 2. Chọn dữ liệu đại diện

Dữ liệu diễn tập phải đại diện cho cấu trúc và tải thực tế. Chỉ lấy vài document đơn giản thường không đủ để phát hiện vấn đề khi nâng cấp.

Một bộ dữ liệu đại diện nên có:

| Thành phần | Những gì cần giữ trong môi trường diễn tập |
|---|---|
| Quy mô | Số document, tổng dung lượng index, kích thước shard và tốc độ tăng dữ liệu gần với production |
| Mapping | Field text, keyword, numeric, date, nested, object, multi-field và dynamic mapping |
| Analyzer | Standard, custom analyzer, tokenizer, char filter, synonym và stop words đang sử dụng |
| Truy vấn | Query DSL, aggregation, sorting, pagination, script và runtime field thực tế |
| Vector | Mapping vector, dimension, similarity và truy vấn vector nếu ứng dụng có dùng |
| Vòng đời dữ liệu | Index template, component template, alias, data stream, ILM policy và rollover |
| Pipeline | Ingest pipeline, processor, enrich policy và dữ liệu phụ thuộc |
| Tích hợp | Phiên bản client, Spring Data Elasticsearch, connector, Logstash, Beats hoặc ứng dụng ghi/đọc |
| Vận hành | Số node, node role, số replica, shard allocation, security và plugin |

Nếu dữ liệu production chứa thông tin cá nhân hoặc bí mật, hãy ẩn danh hoặc tạo dữ liệu tổng hợp. Việc ẩn danh cần giữ những đặc điểm quan trọng cho kiểm thử, chẳng hạn phân bố độ dài văn bản, tỉ lệ field thiếu, cardinality, tần suất giá trị, kích thước document và tỉ lệ document theo thời gian. Thay toàn bộ dữ liệu bằng một bộ dữ liệu quá đơn giản có thể khiến bài diễn tập cho kết quả tốt giả tạo.

Nên ghi lại nguồn gốc và thời điểm chụp dữ liệu, phiên bản Elasticsearch nguồn, số index, số document, dung lượng, số shard và những thành phần đặc biệt được đưa vào fixture. Các thông tin này giúp so sánh giữa những lần diễn tập.

## 3. Kiểm tra điều kiện trước khi sao lưu

Trước khi tạo snapshot, thu thập trạng thái cluster và xác nhận các shard primary cần sao lưu đang hoạt động.

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v&expand_wildcards=all
GET /_cat/shards?v
GET /_nodes/plugins
GET /_migration/deprecations
```

Các API trên giúp kiểm tra sức khỏe cluster, node, index, shard, plugin và những tính năng đã bị deprecated. Endpoint deprecation có thể không có hoặc khác hành vi tùy phiên bản; hãy dùng API tương ứng với phiên bản Elasticsearch nguồn.

Trước khi tạo snapshot, hãy xác nhận:

- Cluster ở trạng thái green hoặc có trạng thái yellow đã được giải thích rõ, không có primary shard bị mất.
- Không có shard đang phục hồi hoặc di chuyển bất thường làm ảnh hưởng đáng kể đến thời gian sao lưu.
- Dung lượng repository đủ cho snapshot mới và các bản giữ lại.
- Repository có thể được tất cả node cần thiết truy cập.
- Tên index, data stream và feature state cần sao lưu đã được xác định.
- Plugin đang cài có phiên bản tương thích với phiên bản Elasticsearch đích.
- Các cảnh báo deprecated, API cũ, setting cũ và client cũ đã được ghi nhận.
- Có bản sao cấu hình node, certificate, secure settings và thông tin triển khai ở nơi an toàn.

Snapshot có thể chạy trong khi cluster tiếp tục nhận ghi. Tuy vậy, dữ liệu mới phát sinh sau thời điểm snapshot bắt đầu không nên được giả định là đã nằm trong bản snapshot. Khi cần đồng bộ dữ liệu cuối cùng cho cutover, hãy lập kế hoạch dừng ghi, khóa luồng ingest hoặc dùng cơ chế đồng bộ phù hợp.

## 4. Cấu hình snapshot repository

Elasticsearch không lưu snapshot vào một thư mục tùy ý trên máy chạy lệnh. Trước tiên phải đăng ký một snapshot repository được hỗ trợ.

Ví dụ dưới đây dùng repository kiểu filesystem trong môi trường lab:

```json
PUT /_snapshot/upgrade-lab
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/upgrade-lab",
    "compress": true
  }
}
```

Với repository kiểu `fs`, đường dẫn phải nằm trong `path.repo` đã cấu hình trên các node Elasticsearch có liên quan. Thư mục phải được mount hoặc chia sẻ để các node truy cập cùng một repository. Thay đổi `path.repo` thường cần cập nhật cấu hình node và khởi động lại node theo quy trình của phiên bản đang chạy.

Trong production, có thể dùng repository trên object storage hoặc nền tảng lưu trữ được Elasticsearch hỗ trợ, chẳng hạn S3, Azure hoặc Google Cloud Storage. Các repository này có thể cần plugin tương ứng và cấu hình thông tin xác thực qua secure settings hoặc cơ chế quản lý bí mật của nền tảng. Không ghi access key, password hay token vào file Markdown, script test hoặc repository mã nguồn.

Sau khi đăng ký repository, yêu cầu Elasticsearch xác minh khả năng truy cập:

```http
POST /_snapshot/upgrade-lab/_verify
```

API verify kiểm tra các node có thể truy cập repository. Nếu lỗi, kiểm tra quyền đọc/ghi, mount, `path.repo`, plugin và cấu hình xác thực. Không tiếp tục diễn tập khi repository chưa được xác minh.

Không chỉnh sửa trực tiếp các file bên trong thư mục snapshot. Elasticsearch quản lý metadata và các blob nội bộ của repository; thao tác sao chép, đổi tên hoặc xóa file bằng tay có thể làm hỏng repository. Hãy quản lý snapshot qua Snapshot API hoặc Snapshot Lifecycle Management (SLM).

## 5. Tạo snapshot trước nâng cấp

Chọn rõ index và data stream cần sao lưu. Với một bản backup đầy đủ, cần quyết định có đưa global state và feature state vào snapshot hay không.

Ví dụ tạo snapshot đồng bộ để tiện kiểm tra trong lab:

```json
PUT /_snapshot/upgrade-lab/pre-upgrade-2026-11-29?wait_for_completion=true
{
  "indices": "products-*,orders-*,logs-*",
  "ignore_unavailable": false,
  "include_global_state": true
}
```

Các tham số đáng chú ý:

- `indices`: danh sách index hoặc data stream cần đưa vào snapshot. Không nên dùng wildcard rộng nếu chưa kiểm tra chính xác những gì sẽ được chọn.
- `ignore_unavailable: false`: khiến thao tác báo lỗi nếu có index được yêu cầu nhưng không tồn tại hoặc không khả dụng, giúp tránh snapshot thiếu dữ liệu do sai tên.
- `include_global_state: true`: đưa global cluster state vào snapshot. Global state có thể chứa cluster settings, templates, ingest pipelines và metadata liên quan.
- `wait_for_completion=true`: chờ API hoàn tất rồi trả kết quả. Với snapshot lớn, nên chạy bất đồng bộ và theo dõi trạng thái thay vì giữ một request mở quá lâu.

Nếu hệ thống dùng data stream, hãy xác nhận các data stream cần bảo vệ đã được đưa vào snapshot. Với security, transform, machine learning hoặc feature state khác, hãy xác định rõ feature state cần sao lưu theo tài liệu của phiên bản đang dùng. Không nên giả định mọi dữ liệu đặc thù đều được bao phủ chỉ vì đã đặt `include_global_state`.

Sau khi tạo, kiểm tra metadata snapshot:

```http
GET /_snapshot/upgrade-lab/pre-upgrade-2026-11-29
GET /_snapshot/upgrade-lab/pre-upgrade-2026-11-29/_status
```

Chỉ coi snapshot đạt yêu cầu khi trạng thái là `SUCCESS`, số shard failed bằng 0 và danh sách index/data stream khớp với kế hoạch. Nếu snapshot có trạng thái `PARTIAL` hoặc shard thất bại, cần tìm nguyên nhân và tạo bản snapshot đạt yêu cầu trước khi tiếp tục.

Snapshot là bản sao lưu theo cơ chế incremental: các snapshot sau có thể dùng lại segment đã tồn tại trong repository. Vì vậy, không thể ước lượng dung lượng chỉ bằng cách cộng dung lượng index của từng snapshot. Cần quản lý retention bằng SLM hoặc xóa snapshot qua API, đồng thời giữ đủ các bản cần cho chính sách phục hồi.

Một snapshot thành công cũng chưa chứng minh có thể phục hồi. Bước restore ở môi trường độc lập là phép kiểm tra bắt buộc.

## 6. Khôi phục snapshot vào môi trường diễn tập

Môi trường lab cần được cô lập khỏi production. Không để ứng dụng thật ghi vào index thử nghiệm, không dùng chung endpoint production và không cho hai cluster cùng ghi vào một repository.

Khi cluster lab cần đọc repository đã được cluster nguồn tạo, hãy đăng ký repository ở chế độ chỉ đọc nếu phù hợp với cách triển khai:

```json
PUT /_snapshot/upgrade-lab
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/upgrade-lab",
    "readonly": true
  }
}
```

Đường dẫn ví dụ phải được thay bằng vị trí repository thực tế mà cluster lab truy cập được. Với repository object storage, dùng đúng loại repository và thông tin xác thực của lab. Nếu nhiều cluster cùng truy cập một repository, chỉ một cluster được phép ghi; các cluster còn lại nên truy cập ở chế độ read-only theo hướng dẫn của Elasticsearch.

Khôi phục dữ liệu index vào cluster lab:

```json
POST /_snapshot/upgrade-lab/pre-upgrade-2026-11-29/_restore
{
  "indices": "products-*,orders-*,logs-*",
  "ignore_unavailable": false,
  "include_global_state": false
}
```

Ở ví dụ này, ta chỉ khôi phục index và không áp dụng global state lên cluster lab. Đây là lựa chọn an toàn khi lab đã có cấu hình node riêng. Nếu cần diễn tập cả cluster metadata, hãy dùng một cluster dùng một lần và kiểm thử restore global state ở đó; thao tác này có thể thay đổi settings, templates và metadata hiện có.

Nếu khôi phục vào cluster có index trùng tên, cần xử lý xung đột theo đúng Restore API. Có thể đóng hoặc xóa index đích khi phù hợp, hoặc đổi tên index trong request bằng `rename_pattern` và `rename_replacement`. Không xóa index chỉ để làm cho restore chạy được khi chưa xác định index đó thuộc môi trường nào.

Sau restore, theo dõi cluster health và trạng thái shard:

```http
GET /_cluster/health
GET /_cat/indices?v&expand_wildcards=all
GET /_cat/shards?v
```

Chờ các primary shard hoạt động và kiểm tra replica đã được phân bổ theo cấu hình lab. Một cluster lab nhỏ hơn production có thể giữ replica ở trạng thái unassigned; hãy ghi rõ khác biệt đó để không nhầm với lỗi dữ liệu.

## 7. Xác minh dữ liệu sau restore

Đừng dừng ở việc index xuất hiện trong `_cat/indices`. Cần xác minh cả số lượng, cấu trúc và hành vi truy vấn.

Bắt đầu bằng số document:

```http
GET /products-*/_count
GET /orders-*/_count
GET /logs-*/_count
```

So sánh kết quả với số liệu ghi nhận trước snapshot. Nếu có index đang thay đổi trong lúc snapshot, phải tính đến thời điểm chụp và các ghi phát sinh sau đó.

Tiếp theo, kiểm tra mapping và settings của những index quan trọng:

```http
GET /products-*/_mapping
GET /products-*/_settings
GET /_alias
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
```

Một số metadata phụ thuộc vào global state hoặc feature state. Nếu chúng không được khôi phục trong lần restore dữ liệu index, hãy kiểm tra và phục hồi theo quy trình riêng của lab.

Tạo bộ truy vấn smoke test cho những luồng ứng dụng quan trọng:

- `match` và `match_phrase` trên field văn bản.
- `term` và filter trên field `keyword`.
- `range` trên ngày tháng và số.
- Aggregation dùng cho báo cáo.
- Sorting và pagination.
- Nested query, script hoặc runtime field nếu hệ thống có dùng.
- Vector search nếu index có vector field.
- Alias và data stream được ứng dụng tham chiếu.
- Pipeline ingest khi gửi một document thử nghiệm.

Ví dụ truy vấn xác minh một index sản phẩm:

```json
POST /products-*/_search
{
  "size": 5,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        {
          "range": {
            "updated_at": {
              "gte": "2025-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
```

Các field trong ví dụ phải được thay bằng mapping và điều kiện thực tế của ứng dụng; `product_id` cần là field có doc values, thường được mapping kiểu `keyword`. Mục tiêu là chạy lại những truy vấn quan trọng đã ghi nhận ở môi trường nguồn và so sánh tập ID, tổng số kết quả, thứ tự hoặc cấu trúc aggregation theo đúng yêu cầu nghiệp vụ.

Không so sánh `_score` tuyệt đối giữa hai phiên bản như một tiêu chí duy nhất. Thay đổi Lucene, analyzer, thống kê shard hoặc thuật toán scoring có thể làm điểm số thay đổi. Hãy so sánh relevance theo bộ truy vấn đánh giá đã xác định, các tài liệu quan trọng phải xuất hiện và thứ tự kết quả nếu đó là cam kết của sản phẩm.

## 8. Dựng môi trường để diễn tập nâng cấp

Để diễn tập nâng cấp tại chỗ, cần dựng cluster lab ở phiên bản nguồn. Khôi phục snapshot vào cluster này, áp dụng cấu hình và plugin gần giống production, rồi thực hiện đúng lộ trình nâng cấp dự kiến.

Các thành phần cần khớp hoặc được ghi rõ khác biệt:

- Phiên bản Elasticsearch nguồn và phiên bản đích.
- Số node, node role và cấu hình discovery.
- Plugin và phiên bản plugin.
- JVM, hệ điều hành, container image và tham số heap.
- TLS, xác thực, authorization và secure settings.
- Index template, component template, ingest pipeline, ILM và alias.
- Phiên bản ứng dụng, Java client và Spring Data Elasticsearch.
- Tải tìm kiếm và ingest trong thời gian diễn tập.

Không nhất thiết phải có cùng số node hoặc tài nguyên với production nếu chi phí lab quá lớn. Tuy nhiên, khi giảm quy mô, cần ghi nhận tác động đến thời gian shard recovery, phân bổ shard, heap, disk và throughput. Kết quả về khả năng tương thích vẫn hữu ích, nhưng thời gian nâng cấp của lab nhỏ không thể dùng trực tiếp làm cam kết downtime production.

Trước khi bắt đầu, xác nhận đường nâng cấp từ phiên bản hiện tại đến phiên bản đích. Một số bước chuyển major version yêu cầu đi qua phiên bản trung gian. Quy tắc rolling upgrade, giới hạn tương thích node và yêu cầu về index creation version thay đổi theo từng bản phát hành. Hãy theo đúng ma trận nâng cấp chính thức của cả phiên bản nguồn và đích; không tự suy luận rằng có thể nhảy thẳng đến bất kỳ phiên bản nào.

Kiểm tra deprecation trước nâng cấp, cập nhật plugin tương thích và nâng cấp client theo kế hoạch. Những index được tạo từ phiên bản rất cũ có thể cần reindex sang index mới trước khi nâng cấp. Hãy xác định các index đó sớm thay vì chờ đến lúc cluster đích không thể mở chúng.

## 9. Chạy thử quy trình nâng cấp

Một kịch bản diễn tập cần có thời gian bắt đầu, người phụ trách từng bước, điều kiện tiếp tục và tiêu chí dừng. Ví dụ:

| Giai đoạn | Thao tác | Điều kiện đạt |
|---|---|---|
| Chuẩn bị | Kiểm tra health, snapshot, plugin, deprecation và client | Có snapshot restore được, không còn blocker chưa xử lý |
| Dựng lab | Khởi tạo cluster phiên bản nguồn và restore dữ liệu | Index, shard và dữ liệu kiểm tra được |
| Nâng cấp | Thực hiện rolling upgrade hoặc full restart theo kế hoạch | Node lên phiên bản đích, cluster hội tụ |
| Kiểm tra dữ liệu | So sánh count, mapping, settings, alias và data stream | Không mất index hoặc cấu trúc quan trọng |
| Kiểm tra ứng dụng | Chạy truy vấn, ingest và luồng nghiệp vụ | Không có lỗi tương thích nghiêm trọng |
| Đo hiệu năng | Chạy lại workload đại diện | Độ trễ và throughput nằm trong ngưỡng |
| Quay lui thử | Diễn tập quy trình phục hồi đã định | Khôi phục được dịch vụ trong RTO đã đặt |

Nếu dùng rolling upgrade, chỉ nâng cấp node theo trình tự và giới hạn tương thích được tài liệu phiên bản hỗ trợ. Trước mỗi node, kiểm tra shard allocation và trạng thái cluster. Sau mỗi nhóm node, xác nhận node đã gia nhập cluster, shard đã phục hồi và không có lỗi mới trong log. Không tiếp tục nâng cấp node tiếp theo khi cluster đang ở trạng thái không an toàn.

Nếu dùng full-cluster restart, ghi rõ thứ tự dừng và khởi động node, cách bảo đảm cluster có quorum và cách xử lý khi một node không trở lại. Không áp dụng hướng dẫn rolling upgrade cho một đường nâng cấp mà tài liệu yêu cầu full restart hoặc có bước trung gian.

Trong quá trình diễn tập, lưu lại:

- Thời điểm bắt đầu và kết thúc từng giai đoạn.
- Thời gian dừng ingest và thời gian ứng dụng không truy cập được.
- Thời gian node khởi động, shard recovery và cluster trở lại green.
- CPU, heap, garbage collection, disk và network.
- Search latency, indexing throughput, rejected request và lỗi client.
- Log deprecation, lỗi plugin, mapping và truy vấn.
- Các bước thủ công phát sinh ngoài runbook.

## 10. Kiểm thử ứng dụng và client

Elasticsearch server không phải thành phần duy nhất cần nâng cấp. Java client, Spring Data Elasticsearch, Spring Boot, connector và thư viện tích hợp có thể có yêu cầu tương thích riêng.

Trong lab, chạy ứng dụng với phiên bản client dự kiến dùng sau nâng cấp. Kiểm tra các luồng:

1. Kết nối, xác thực và kiểm tra quyền truy cập.
2. Đọc index, alias và data stream.
3. Tạo document và cập nhật document.
4. Chạy repository query, custom query và aggregation.
5. Gửi bulk request và xử lý lỗi từng item.
6. Gửi document qua ingest pipeline.
7. Xử lý timeout, retry, circuit breaker và lỗi server.
8. Đóng client và tái tạo connection pool khi endpoint thay đổi.

Nếu ứng dụng dùng Spring Data Elasticsearch, hãy xác nhận phiên bản Spring Boot và Spring Data quản lý phiên bản Java client phù hợp với Elasticsearch đích. Không nâng cấp riêng một thư viện mà bỏ qua BOM hoặc dependency management của Spring Boot. Dùng integration test với container ở phiên bản đích để kiểm tra mapping và repository trên server thực.

Đặc biệt kiểm tra những tính năng ít được gọi nhưng quan trọng: bulk indexing, scroll hoặc search after, PIT, vector query, security role, alias rollover và các query được tạo từ script. Smoke test chỉ có một truy vấn đơn giản sẽ không đủ bao phủ các đường đi này.

## 11. Kế hoạch quay lui

Nâng cấp Elasticsearch không có thao tác downgrade node đơn giản. Không được giả định rằng có thể cài lại binary phiên bản cũ lên cluster đã được nâng cấp và tiếp tục sử dụng data path mới.

Kế hoạch quay lui thường dựa trên snapshot trước nâng cấp và dựng lại cluster ở phiên bản cũ tương thích với snapshot. Các bước cơ bản:

1. Giữ nguyên snapshot trước nâng cấp và xác nhận repository vẫn truy cập được.
2. Giữ lại cấu hình, certificate, secure settings, plugin và thông tin triển khai của phiên bản nguồn.
3. Nếu nâng cấp thất bại, cô lập cluster đích để tránh tiếp tục ghi dữ liệu ngoài kiểm soát.
4. Dựng cluster mới ở phiên bản nguồn trong môi trường phục hồi.
5. Khôi phục snapshot trước nâng cấp và xác minh dữ liệu.
6. Chuyển ứng dụng về cluster phục hồi sau khi kiểm tra kết nối và quyền.
7. Xác nhận dữ liệu phát sinh sau thời điểm snapshot được xử lý theo phương án đã thống nhất.

Có một điểm quan trọng về dữ liệu ghi sau cutover: snapshot trước nâng cấp không chứa những thay đổi phát sinh sau thời điểm chụp. Nếu ứng dụng đã ghi vào cluster đích, quay về cluster nguồn có thể làm mất các ghi mới. Kế hoạch cần quy định rõ việc dừng ghi, dual-write, replay từ nguồn sự kiện hoặc cơ chế đồng bộ khác. Nếu không có cơ chế đồng bộ, phải nêu rõ khoảng dữ liệu có thể mất và được chủ sở hữu nghiệp vụ chấp nhận trước khi cutover.

Không dùng snapshot được tạo từ phiên bản Elasticsearch mới hơn để khôi phục vào phiên bản cũ hơn. Khả năng restore phụ thuộc vào phiên bản tạo snapshot và phiên bản đích; snapshot thường chỉ được khôi phục vào cùng phiên bản hoặc phiên bản mới hơn theo giới hạn tương thích được hỗ trợ. Vì vậy, snapshot trước nâng cấp là điểm phục hồi quan trọng cho cluster nguồn.

Đừng xóa cluster cũ hoặc snapshot nguồn ngay sau khi cutover. Giữ chúng trong khoảng thời gian quan sát đã xác định, cho đến khi các chỉ số ổn định và chủ sở hữu dịch vụ chấp nhận kết quả.

## 12. Những gì snapshot không thay thế

Snapshot bảo vệ dữ liệu Elasticsearch và một phần metadata theo tùy chọn. Nó không phải bản sao toàn bộ môi trường triển khai.

Cần sao lưu hoặc quản lý riêng:

- File cấu hình node như `elasticsearch.yml`, cấu hình JVM và service/container definition.
- Elasticsearch keystore và secure settings.
- TLS certificate, private key, CA và cấu hình xác thực bên ngoài.
- Plugin binary và phiên bản plugin.
- Script triển khai, IaC, orchestration, firewall và network policy.
- Repository credentials và quyền truy cập object storage.
- Cấu hình ứng dụng, secrets, client certificate và endpoint.
- Dashboard, saved objects hoặc tài nguyên Kibana theo quy trình backup riêng phù hợp với phiên bản.
- Dữ liệu nguồn bên ngoài Elasticsearch và hệ thống phát lại sự kiện.

Không lưu secret trực tiếp trong snapshot runbook hoặc tài liệu đào tạo. Hãy lưu chúng trong secret manager và xác minh quyền truy cập trong buổi diễn tập.

## 13. Đo kết quả và đặt tiêu chí chấp nhận

Trước khi diễn tập, chủ sở hữu dịch vụ cần xác định các ngưỡng chấp nhận. Không nên chỉ ghi “cluster chạy được” làm tiêu chí thành công.

Một bảng kết quả có thể gồm:

| Chỉ số | Giá trị nguồn | Kết quả lab | Tiêu chí |
|---|---|---|---|
| Tổng số document theo index | Ghi nhận trước snapshot | Đo sau restore | Chênh lệch được giải thích |
| Mapping và settings quan trọng | Baseline đã lưu | So sánh sau nâng cấp | Không mất cấu hình bắt buộc |
| Thời gian restore | Chưa có | Đo trong lab | Đạt RTO mục tiêu |
| Thời gian nâng cấp | Chưa có | Đo trong lab | Nằm trong cửa sổ bảo trì |
| Thời gian cluster hội tụ | Chưa có | Đo trong lab | Nằm trong ngưỡng vận hành |
| Search latency | Baseline workload | Đo sau nâng cấp | Không vượt ngưỡng đã thống nhất |
| Indexing throughput | Baseline workload | Đo sau nâng cấp | Đáp ứng tải dự kiến |
| Lỗi ứng dụng | Baseline | Đo sau nâng cấp | Không có lỗi nghiêm trọng |
| Kết quả quay lui | Quy trình đã định | Thời gian thực tế | Phục hồi trong RTO |

RPO là lượng dữ liệu tối đa có thể mất tính theo thời gian; RTO là thời gian tối đa để khôi phục dịch vụ. Snapshot định kỳ có thể tạo ra khoảng mất dữ liệu bằng khoảng thời gian giữa snapshot và sự cố, cộng thêm các ghi phát sinh chưa được đồng bộ. Cần chọn tần suất snapshot và quy trình replay phù hợp với RPO.

Nếu lab nhỏ hơn production, ghi rõ phép đo nào có thể ngoại suy và phép đo nào cần kiểm thử lại với tài nguyên gần production. Thời gian shard recovery phụ thuộc mạnh vào kích thước shard, băng thông, số node và tốc độ lưu trữ.

## 14. Checklist cho một buổi diễn tập

Có thể dùng checklist sau để xác nhận các bước quan trọng:

- [ ] Đã xác định phiên bản nguồn, phiên bản đích và lộ trình nâng cấp được hỗ trợ.
- [ ] Đã kiểm tra deprecation, plugin và tương thích client.
- [ ] Đã ghi nhận index, data stream, mapping, template, pipeline và ILM.
- [ ] Snapshot repository đã đăng ký và verify thành công.
- [ ] Snapshot có trạng thái `SUCCESS` và không có shard failed.
- [ ] Global state và feature state cần thiết đã được xác định.
- [ ] Snapshot đã được restore vào cluster lab độc lập.
- [ ] Count, mapping, settings, alias và truy vấn smoke test đã được xác minh.
- [ ] Cluster lab có topology và cấu hình đủ đại diện.
- [ ] Quy trình rolling upgrade hoặc full restart đã được chạy thử.
- [ ] Ứng dụng và client đã chạy integration test với phiên bản đích.
- [ ] Search latency, indexing throughput và thời gian phục hồi đã được đo.
- [ ] Kế hoạch rollback và dữ liệu phát sinh sau cutover đã được diễn tập.
- [ ] Cấu hình node, keystore, certificate và plugin đã có bản sao riêng.
- [ ] Chủ sở hữu dịch vụ đã xem kết quả và xác nhận tiêu chí chấp nhận.

## 15. Quy trình thực hành đề xuất

Một quy trình có thể lặp lại cho mỗi lần nâng cấp:

1. Thu thập baseline của cluster nguồn và xác định dữ liệu đại diện.
2. Kiểm tra repository, quyền truy cập và cấu hình snapshot.
3. Tạo snapshot có tên và thời điểm rõ ràng.
4. Xác nhận trạng thái snapshot, shard và metadata.
5. Khôi phục snapshot vào môi trường lab độc lập.
6. Chạy truy vấn, aggregation, ingest và kiểm tra cấu trúc dữ liệu.
7. Dựng cluster lab ở phiên bản nguồn và diễn tập đúng lộ trình nâng cấp.
8. Chạy integration test với client dự kiến sử dụng ở phiên bản đích.
9. Đo thời gian, hiệu năng, lỗi và mức độ đáp ứng RPO/RTO.
10. Diễn tập quay lui từ snapshot nguồn và xử lý các ghi phát sinh sau cutover.
11. Cập nhật runbook dựa trên vấn đề thực tế đã gặp và lưu kết quả làm baseline cho lần sau.

Một lần nâng cấp chỉ sẵn sàng khi dữ liệu có thể khôi phục, ứng dụng hoạt động trên phiên bản đích, hiệu năng nằm trong ngưỡng chấp nhận và nhóm vận hành đã thực hành được phương án phục hồi. Snapshot thành công là điểm bắt đầu của quy trình; restore và diễn tập mới chứng minh khả năng bảo vệ dịch vụ.

