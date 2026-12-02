# Segment merge, tài liệu đánh dấu xóa và dung lượng đĩa trong Elasticsearch

## 1. Tại sao đã xóa document nhưng ổ đĩa chưa trống?

Trong chương **Lucene và lưu trữ** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta tìm hiểu cơ chế bên dưới việc lập chỉ mục, tìm kiếm toàn văn và quản lý dữ liệu document. Elasticsearch dùng **Apache Lucene** làm công cụ lập chỉ mục và tìm kiếm. Mỗi shard của Elasticsearch tương ứng với một Lucene index; bên trong shard, dữ liệu được tổ chức thành nhiều **segment**.

Hãy hình dung một hệ thống tìm kiếm sản phẩm có một triệu document. Người dùng sửa mô tả hàng nghìn sản phẩm, xóa những sản phẩm hết kinh doanh và thêm sản phẩm mới mỗi ngày. Ứng dụng có thể không còn tìm thấy document đã xóa, nhưng số byte mà Elasticsearch chiếm trên đĩa có thể vẫn không giảm. Một lúc sau, ổ đĩa còn có thể tăng mức sử dụng trong khi công việc nền đang diễn ra.

Đó là hệ quả của ba đặc điểm:

1. **Lucene segment bất biến (immutable)** sau khi được ghi. Cập nhật hoặc xóa document không sửa trực tiếp dữ liệu đã ghi trong segment cũ.
2. Một document có thể bị **đánh dấu không còn hiệu lực** và bị loại khỏi kết quả tìm kiếm trước khi những byte cũ của nó được dọn.
3. **Segment merge** tạo segment mới từ dữ liệu còn hợp lệ rồi mới loại bỏ segment cũ khi an toàn; trong quá trình đó các file cũ và mới có thể đồng thời chiếm dung lượng.

Bài học này cung cấp nền tảng để hiểu dung lượng lưu trữ, tốc độ ghi, độ trễ tìm kiếm, quản trị shard và tối ưu Elasticsearch. Các khái niệm này cũng liên quan tới mapping, analyzer, relevance scoring, aggregation, vector search và truy vấn từ Java hoặc Spring Data Elasticsearch.

Sau bài học, bạn có thể giải thích vòng đời segment, phân biệt refresh/flush/merge, đọc chỉ số `docs.deleted`, đánh giá chi phí merge, sử dụng API quan sát và quyết định khi nào cần can thiệp vào quá trình thu hồi dung lượng.

## 2. Từ Elasticsearch index đến Lucene segment

Một **Elasticsearch index** là tập dữ liệu logic được chia thành các primary shard, có thể có replica shard. **Mỗi bản shard** thực chất có dữ liệu và cấu trúc Lucene riêng. Lucene index bên trong shard bao gồm các segment; từng segment lưu các cấu trúc cần thiết để tìm kiếm như inverted index, stored fields, doc values, point structures và tùy mapping có thể có dữ liệu vector.

```mermaid
flowchart TD
    I["Elasticsearch index: products"] --> P0["Primary shard 0"]
    I --> P1["Primary shard 1"]
    P0 --> S00["Segment _a"]
    P0 --> S01["Segment _b"]
    P0 --> S02["Segment _c"]
    P1 --> S10["Segment _d"]
    P1 --> S11["Segment _e"]
    P0 -. "Có thể có" .-> R0["Replica của shard 0"]
    R0 --> RS0["Các segment riêng trên replica"]
```

Điểm cần phân biệt:

| Đối tượng | Quy mô và ý nghĩa |
|---|---|
| Document | Đơn vị dữ liệu logic được ghi, sửa, xóa và tìm kiếm qua Elasticsearch API. |
| Segment | Tập file Lucene đã ghi, cung cấp dữ liệu có thể đọc và cấu trúc lập chỉ mục; **không tương đương** một document. |
| Shard | Lucene index chứa nhiều segment; là đơn vị Elasticsearch phân bổ giữa các node. |
| Replica shard | Bản sao logic của cùng phần dữ liệu với primary, tiêu tốn dung lượng trên node khác; cấu trúc segment vật lý không nhất thiết giống primary tại mọi thời điểm. |
| Node/cluster | Nơi đặt các bản shard và điều phối truy vấn; việc quản lý đĩa diễn ra trên node chứa shard. |

Một segment là đơn vị lưu trữ nội bộ, **không phải đối tượng nghiệp vụ** để ứng dụng tự chọn khi tìm kiếm. Ứng dụng gửi Query DSL tới index/shard và Lucene truy vấn những segment liên quan. Người dùng không cần chỉ định tên segment.

### 2.1. Vì sao Lucene không sửa nội dung segment đã ghi?

Thiết kế bất biến giúp Lucene tạo các cấu trúc lập chỉ mục nén và tối ưu cho tìm kiếm. Khi document thay đổi, hệ thống có thể bổ sung biểu diễn mới thay vì sửa nhiều vị trí của file inverted index hoặc doc values cũ. Cách tiếp cận này thuận lợi cho đọc đồng thời và cơ chế snapshot của bộ đọc Lucene, nhưng cần một quy trình **merge** để giới hạn số segment và thu hồi dữ liệu lỗi thời.

Không nên suy luận rằng segment bất biến có nghĩa là index không thể nhận ghi mới: nhiều segment mới liên tục được tạo, còn các segment cũ có thể được thay thế bằng segment hợp nhất.

## 3. Vòng đời ghi: indexing buffer, refresh, flush và merge

Khi ứng dụng gọi Index API hoặc Bulk API:

1. Elasticsearch tiếp nhận thao tác và áp dụng các bước phân tích/lập chỉ mục tương ứng ở shard.
2. Dữ liệu mới được đệm trong bộ nhớ và các thao tác được ghi vào **transaction log (translog)** theo cơ chế bảo đảm tính bền vững đã cấu hình.
3. **Refresh** mở khả năng tìm kiếm những thay đổi vừa được lập chỉ mục, thường thông qua segment mới và searcher mới.
4. **Flush** thực hiện Lucene commit và xoay/dọn translog phù hợp, giảm lượng thao tác phải replay khi khôi phục; flush khác refresh.
5. **Merge** diễn ra tự động trong nền, kết hợp một số segment và thu hồi các document bị xóa khi điều kiện cho phép.

```mermaid
flowchart LR
    A["Index / Update / Delete API"] --> B["Indexing buffer + translog"]
    B --> C["Refresh"]
    C --> D["Segment mới có thể search"]
    D --> E["Nhiều segment trong shard"]
    E --> F["Background segment merge"]
    F --> G["Ít segment hơn; có thể thu hồi deletes"]
    B -. "Flush / commit" .-> H["Lucene commit + quản lý translog"]
```

Ba thao tác rất dễ bị nhầm:

| Hoạt động | Mục tiêu chính | Có tự bảo đảm giảm dung lượng document bị xóa không? |
|---|---|---|
| **Refresh** | Đưa thay đổi mới vào tầm nhìn của search. | **Không.** Có thể tạo segment mới; không đồng nghĩa dọn dữ liệu cũ. |
| **Flush** | Tạo điểm commit bền vững của Lucene và quản lý vòng đời translog. | **Không.** Chủ yếu phục vụ tính bền vững/khôi phục, không phải gộp segment. |
| **Merge** | Gộp/rewrite segment, tối ưu số segment và loại bỏ document không còn hợp lệ khi có thể. | **Có thể.** Nhưng thu hồi diễn ra sau khi merge thành công và file cũ không còn được tham chiếu. |

**Near real-time search:** document vừa được index có thể đọc trực tiếp bằng ID trước khi xuất hiện trong kết quả search. Nếu cần chờ kết quả có thể tìm kiếm, có thể dùng `refresh=wait_for` với request ghi hoặc refresh chủ động trong môi trường lab. Không nên gọi `_refresh` sau mỗi document trong ứng dụng có tải cao vì làm phát sinh nhiều segment nhỏ và tăng công việc merge.

**Translog không phải segment:** translog hỗ trợ phục hồi những thao tác chưa được bao phủ bởi Lucene commit gần nhất. Việc nhìn thấy document qua search, việc thao tác ghi có tính bền vững và việc đã thu hồi dung lượng là ba mốc khác nhau.

## 4. Tài liệu bị đánh dấu xóa: logic và vật lý khác nhau

Giả sử `p001` nằm trong segment `S1` và đang xuất hiện trong kết quả tìm kiếm. Ứng dụng gọi:

```http
DELETE /products/_doc/p001
```

Sau khi thao tác xóa được xử lý và thay đổi đã được refresh, document không còn xuất hiện trong kết quả tìm kiếm. Tuy nhiên, các file bất biến của segment `S1` vẫn có thể chứa dữ liệu của document cũ. Lucene theo dõi document không còn hợp lệ và bộ đọc không xem nó là một hit còn sống.

Trong mô hình gần đúng:

```text
Trước khi xóa:
Segment S1: [p001 live] [p002 live] [p003 live]

Sau khi xóa p002 (và refresh để search phản ánh thay đổi):
Segment S1: [p001 live] [p002 deleted] [p003 live]
                                  ^
                     không trả về trong kết quả search

Sau một merge phù hợp:
Segment S2: [p001 live] [p003 live]
            (S1 cũ chỉ được gỡ khi an toàn)
```

Đây là sơ đồ khái niệm; Lucene không lưu mọi segment dưới dạng danh sách tên document như ví dụ.

### 4.1. Update cũng có thể để lại document cũ

Với một document được lập chỉ mục lại theo cùng ID:

```http
PUT /products/_doc/p001
{
  "title": "Tai nghe Bluetooth phiên bản mới",
  "price_vnd": 1399000
}
```

Lucene nhìn chung không cập nhật toàn bộ inverted index của document cũ tại chỗ. Elasticsearch/Lucene ghi biểu diễn mới và đánh dấu biểu diễn cũ không còn hiệu lực. Vì vậy **không cần thao tác DELETE API**, chỉ một loạt update cũng có thể làm `docs.deleted` tăng và làm dung lượng tạm thời cao hơn kích thước dữ liệu còn sống.

Một số tính năng hoặc kiểu trường có cách cập nhật nội bộ riêng; mô hình trên là cách giải thích hành vi **document-level reindex/update thông thường**. Cần phân biệt ID Elasticsearch với các ID document nội bộ trong từng Lucene segment: ID nội bộ có thể thay đổi sau merge.

### 4.2. Soft deletes và lịch sử thao tác

Elasticsearch còn dùng **soft deletes** để lưu giữ lịch sử thao tác trên shard phục vụ các cơ chế đồng bộ, khôi phục và replication. Khi cần giữ lịch sử theo **retention lease** hoặc những ràng buộc tương tự, một số dấu vết thao tác có thể được giữ lại trong quá trình merge thay vì bị loại ngay.

Không nên đồng nhất mọi thứ dưới nhãn “xóa mềm”:

- **Document đã xóa ở mức nghiệp vụ:** không còn được trả về như document hợp lệ khi search đã thấy thao tác xóa.
- **Document/phiên bản cũ đã bị đánh dấu deleted trong Lucene:** có thể vẫn tồn tại trên đĩa cho tới khi được dọn trong merge.
- **Soft-delete history phục vụ đồng bộ:** có thể cần được giữ theo chính sách và điều kiện khôi phục/replication trước khi merge có thể loại bỏ.
- **Xóa index:** loại bỏ cả index và dữ liệu của nó theo API riêng; đây là thao tác khác hẳn xóa từng document.

### 4.3. Vì sao `docs.deleted` không phải số lệnh DELETE?

Chỉ số `docs.deleted` do Lucene báo cáo có thể cao **hoặc thấp hơn** số thao tác DELETE bạn đã gửi. Nguyên nhân gồm update làm cũ một document, document nội bộ phục vụ Elasticsearch, thao tác chưa thành segment, các quá trình merge đang diễn ra và một số cách biểu diễn dữ liệu như nested document.

Do đó:

```text
docs.deleted ≠ số lệnh DELETE API
docs.deleted ≠ số document người dùng vừa xóa
docs.deleted / docs.count ≠ tỷ lệ dung lượng có thể thu hồi chính xác
```

Mức tăng `docs.deleted` là **tín hiệu để quan sát**, không phải bằng chứng trực tiếp có lỗi hoặc phép đo chính xác lượng byte có thể lấy lại.

## 5. Segment merge diễn ra như thế nào?

Trong quá trình index liên tục, refresh và flush tạo thêm segment mới. Nếu cứ để số segment tăng không giới hạn, tìm kiếm phải mở và phối hợp nhiều cấu trúc nội bộ, có thể tăng chi phí quản lý metadata, file handles, bộ nhớ và các bước đọc.

**Merge policy** của Lucene quyết định những segment nào nên hợp nhất và lúc nào, dựa trên nhiều yếu tố như kích thước và tỷ lệ document đã xóa. Elasticsearch sử dụng **merge scheduler** để thực thi công việc được chọn, tự điều tiết tài nguyên và có thể giới hạn tốc độ ghi khi merge bị tụt quá xa so với hoạt động indexing.

Quy trình đơn giản hóa:

1. Merge policy chọn một tập segment phù hợp, ví dụ `S1`, `S2`, `S3`.
2. Hệ thống tạo **segment đích mới**, chép/xây dựng lại những dữ liệu còn cần lưu và có thể loại bỏ các document đã bị xóa không phải giữ lại.
3. Trong lúc đó, các segment nguồn vẫn còn trên đĩa; reader hiện có có thể tiếp tục sử dụng chúng.
4. Khi merge hoàn tất, các reader mới sử dụng tập segment mới theo cơ chế commit/refresh thích hợp.
5. Những file segment cũ được dọn khi không còn được tham chiếu, từ đó giải phóng dung lượng.

```text
Trước merge
  S1: 100 MB (gồm 20 MB dữ liệu đã xóa)
  S2:  80 MB (gồm 10 MB dữ liệu đã xóa)
  S3:  20 MB (không có dữ liệu đã xóa)
  Tổng file nguồn: khoảng 200 MB

Trong merge
  S1 + S2 + S3 vẫn có thể chiếm khoảng 200 MB
  S4 mới được ghi thêm (ví dụ khoảng 160 MB)
  Đỉnh sử dụng tạm thời có thể khoảng 360 MB

Sau merge, khi đã bỏ tham chiếu file nguồn
  S4 là bản segment mới, khoảng 160 MB
```

Các số liệu trên **chỉ minh họa**, không phải công thức dự đoán thật. Kích thước sau merge phụ thuộc codec/nén, cấu trúc dữ liệu, retained history, doc values, stored fields, vector, tỷ lệ deleted và nhiều yếu tố khác. Dung lượng đỉnh còn phụ thuộc các merge khác đang chạy, bản replica, translog và file do node/OS quản lý.

### 5.1. Merge thường tự diễn ra ở nền

Thông thường **không cần lập lịch chạy merge thủ công**. Elasticsearch ưu tiên merge hợp lý, điều tiết disk I/O và sử dụng thread pool phục vụ merge. Việc thay đổi bừa bãi các giới hạn merge có thể làm giảm thông lượng ghi hoặc gây cạnh tranh tài nguyên với truy vấn.

Một shard có nhiều merge chờ có thể bắt đầu hạn chế tốc độ indexing để merge bắt kịp. Vì thế đôi khi **throughput giảm do merge backlog**, không phải do JVM heap hoặc Query DSL; cần theo dõi `merges` và tình trạng disk I/O trước khi kết luận.

### 5.2. Merge có thể ảnh hưởng tìm kiếm và vector search

Một số phần dữ liệu cần được xây dựng lại khi merge, bao gồm cấu trúc full-text index, doc values và tùy phiên bản/kiểu dữ liệu là cấu trúc truy vấn vector như HNSW. Merge nhiều dữ liệu vector có thể tốn CPU, I/O, bộ nhớ và không gian tạm cao hơn dự đoán từ số document đơn thuần.

Điều này không có nghĩa càng ít segment thì mọi truy vấn luôn nhanh hơn. Cần đo độ trễ, throughput, footprint và chi phí merge trên workload thực tế, đặc biệt với index vừa ghi thường xuyên vừa phục vụ tìm kiếm.

## 6. Dung lượng đĩa: nhìn đủ các thành phần

Disk usage của Elasticsearch lớn hơn kích thước JSON nguồn vì việc lưu trữ phục vụ tìm kiếm cần nhiều cấu trúc:

| Thành phần | Tại sao chiếm dung lượng? |
|---|---|
| Inverted index | Lưu term/posting phục vụ truy vấn `text`, `keyword`, relevance scoring. |
| Stored fields và `_source` | Lưu dữ liệu cần đọc lại document; thường được nén. |
| Doc values | Dạng lưu trữ theo cột, thường dùng cho sorting, aggregation, scripting. |
| BKD/point hoặc vector index | Phục vụ numeric/date/geo và tìm kiếm vector tùy mapping. |
| Document cũ bị đánh dấu deleted | Byte có thể còn trong segment trước khi merge thích hợp. |
| Segment mới đang merge | Cần chỗ ghi đầu ra trong khi file nguồn còn tồn tại. |
| Translog và metadata khác | Phục vụ tính bền vững, recovery và vận hành shard. |
| Replica shard | Bản dữ liệu logic tương ứng trên node khác, làm tăng tổng dung lượng toàn cluster. |
| Snapshot, cache và file ngoài segment | Tùy môi trường, có thể nằm ở kho/ổ riêng hoặc đóng góp vào tổng disk usage quan sát. |

Do vậy không có công thức phổ quát `1 GB JSON = 1 GB trên disk`. Ví dụ một primary shard khoảng 100 GB có một replica thường đòi hỏi **xấp xỉ hai bản dữ liệu shard** trên các node, cộng chi phí phụ trợ và không gian cho merge/recovery. Kích thước trên primary và replica có thể lệch tạm thời do tiến độ merge và hoạt động nền.

**Lưu ý về các API đo dung lượng:**

- `store.size` và `pri.store.size` của CAT indices phản ánh tổng dung lượng lưu trữ shard và phần primary; cần hiểu cách replica được tính trước khi cộng.
- `_stats/store` và `_stats/segments` cung cấp số liệu theo index/shard nhưng không thay thế đo dung lượng **filesystem** thực tế.
- Tổng disk của node còn liên quan translog, các file tạm, hệ điều hành và các service chung máy. Tránh dùng duy nhất `docs.count` để suy ra dung lượng còn trống.

### 6.1. Tại sao xóa nhiều document vẫn chưa thấy đĩa giảm?

Các nguyên nhân phổ biến:

1. Document vừa bị đánh dấu deleted; merge phù hợp chưa chạy.
2. Merge đang viết segment mới, làm dung lượng tạm **tăng trước khi giảm**.
3. Một số dữ liệu lịch sử còn cần giữ, hoặc file cũ chưa thể giải phóng do reader/snapshot đang tham chiếu.
4. Dữ liệu mới được index đồng thời, hoặc replica/recovery đang dùng thêm dung lượng.
5. Chỉ số được xem đang tính một phạm vi khác: một primary, cả replica, một index hay toàn node.
6. Disk thấp khiến hệ thống trì hoãn việc bắt đầu merge mới, làm deleted documents tồn tại lâu hơn.

Điều quan trọng là theo dõi **xu hướng** sau một khoảng hoạt động đủ dài, không rút kết luận từ hai ảnh chụp disk usage cách nhau vài giây.

## 7. Disk watermark và rủi ro khi thiếu chỗ cho merge

Elasticsearch sử dụng **disk-based shard allocation watermarks** để tránh cho các data node bị đầy đĩa. Theo các giá trị mặc định thường thấy trong bản self-managed hiện hành:

| Ngưỡng | Mức sử dụng đĩa ví dụ | Hệ quả thường gặp |
|---|---:|---|
| `low` | 85% | Hạn chế phân bổ thêm shard lên node vượt ngưỡng, có ngoại lệ cho primary của index mới. |
| `high` | 90% | Elasticsearch cố gắng di chuyển shard ra khỏi node vượt ngưỡng nếu có nơi thích hợp. |
| `flood_stage` | 95% | Chặn ghi vào những index có shard trên node ảnh hưởng bằng block `read_only_allow_delete`. |

Các ngưỡng trên **không phải hằng số áp dụng cho mọi deployment**: chúng có thể được cấu hình khác; với ngưỡng theo phần trăm còn có cơ chế **max headroom** để giới hạn số byte trống phải dành ra trên ổ lớn. Kiểm tra cluster settings thực tế trước khi chẩn đoán.

**Merge cần không gian tạm**, nên disk gần đầy gây nghịch lý: xóa document để giải phóng đĩa có thể chưa giải phóng ngay, trong khi merge cần chỗ mới để hoàn thành. Elasticsearch còn có các ngưỡng tài nguyên dành cho merge, chẳng hạn `indices.merge.disk.watermark.high`, nhằm tránh bắt đầu merge khi không đủ disk; điều kiện này tách biệt về mục đích với các ngưỡng phân bổ shard dù mặc định có liên hệ với flood stage.

Khi index bị block do flood stage, **xóa từng document bằng Delete API không phải cách giải phóng dung lượng đáng tin cậy**; thao tác còn có thể bị chặn và ngay cả khi được xử lý cũng chưa thu hồi file segment ngay. Cần xử lý nguyên nhân thiếu dung lượng: tăng capacity, giảm số bản sao nếu thiết kế cho phép, chuyển shard sang node phù hợp, áp dụng retention/index lifecycle, hoặc xóa **toàn bộ index không còn cần thiết** sau khi đã kiểm tra phạm vi và backup.

Đừng giải quyết sự cố disk bằng cách liên tục nâng watermark hoặc vô hiệu hóa kiểm tra allocation. Việc đó có thể đẩy node tới 100% disk, khiến merge và các thao tác khác thất bại.

## 8. Thực hành quan sát segment và document bị xóa

Ví dụ dưới đây chạy trong **Kibana Dev Tools Console**, chỉ dùng index riêng `lab-lucene-merge-005`. Cần cluster đang chạy và quyền tạo index, ghi/xóa document và đọc các API thống kê. Dùng **một primary, không replica** để dễ quan sát trong lab một data node; cấu hình này không phải khuyến nghị cho production.

### Bước 1: Tạo index riêng cho bài lab

```http
PUT /lab-lucene-merge-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" }
    }
  }
}
```

Chỉ thực hiện khi chưa có index trùng tên. Nếu tên đã tồn tại, chọn tên lab khác thay vì xóa dữ liệu ngoài ý muốn.

### Bước 2: Index dữ liệu và tạo điểm quan sát

```http
PUT /lab-lucene-merge-005/_doc/p001
{
  "title": "Tai nghe Bluetooth không dây",
  "category": "audio",
  "price_vnd": 1200000
}

PUT /lab-lucene-merge-005/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "category": "audio",
  "price_vnd": 750000
}

PUT /lab-lucene-merge-005/_doc/p003
{
  "title": "Bàn làm việc",
  "category": "furniture",
  "price_vnd": 2500000
}

POST /lab-lucene-merge-005/_refresh
```

Xem nội dung và segment:

```http
GET /lab-lucene-merge-005/_count
GET /_cat/segments/lab-lucene-merge-005?v&h=index,shard,prirep,segment,docs.count,docs.deleted,size,committed,searchable
GET /lab-lucene-merge-005/_stats/docs,store,segments,merges?human=true
```

Tại thời điểm này có **3 document nghiệp vụ đang sống** nếu chỉ vừa tạo ba document trên. Số segment cụ thể không được bảo đảm: auto-refresh và merge có thể chạy trước hoặc trong lúc bạn quan sát.

### Bước 3: Update một document, xóa một document

```http
PUT /lab-lucene-merge-005/_doc/p001
{
  "title": "Tai nghe Bluetooth chống ồn bản mới",
  "category": "audio",
  "price_vnd": 1350000
}

DELETE /lab-lucene-merge-005/_doc/p002

POST /lab-lucene-merge-005/_refresh
```

Đối chiếu:

```http
GET /lab-lucene-merge-005/_doc/p001
GET /lab-lucene-merge-005/_doc/p002
GET /lab-lucene-merge-005/_count
GET /_cat/segments/lab-lucene-merge-005?v&h=index,shard,prirep,segment,docs.count,docs.deleted,size
GET /lab-lucene-merge-005/_stats/docs,store,segments,merges?human=true
```

Kỳ vọng nghiệp vụ: `p001` chứa nội dung mới, `p002` không tìm thấy và index còn **2 document đang sống** (`p001`, `p003`). Tùy thời điểm, bạn **có thể** thấy `docs.deleted > 0`; nếu merge nền chạy rất nhanh, dữ liệu bị đánh dấu xóa có thể đã được dọn và chỉ số lại về 0. Đây là điều bình thường, không phải lỗi bài lab.

### Bước 4: Đọc các cột trong CAT segments

| Cột | Cách hiểu |
|---|---|
| `index`, `shard`, `prirep` | Segment thuộc index, số shard và bản primary (`p`) hay replica (`r`). |
| `segment`, `generation` | Tên và thế hệ segment theo cách Lucene quản lý. |
| `docs.count` | Số document không bị đánh dấu deleted trong segment theo cách Lucene báo cáo; có thể gồm document nội bộ, vì thế không luôn bằng số entity nghiệp vụ. |
| `docs.deleted` | Số document đã bị đánh dấu deleted mà Lucene báo cáo trong segment tại thời điểm đo. |
| `size` | Dung lượng file của segment. |
| `committed` | Segment đã được bao phủ bởi commit bền vững hay chưa. |
| `searchable` | Segment đã có thể được searcher sử dụng hay chưa. |

`docs.deleted` **không trực tiếp quy đổi thành byte** vì các document có kích thước khác nhau, dùng kiểu field khác nhau và chia sẻ cấu trúc lập chỉ mục. Không suy ra segment “lỗi” chỉ vì nó đang có deleted docs.

### Bước 5: Quan sát thông lượng merge và disk của node

```http
GET /_nodes/stats/indices/merges?filter_path=nodes.*.name,nodes.*.indices.merges
GET /_cat/allocation?v&h=node,disk.total,disk.used,disk.avail,disk.percent
GET /_cluster/health?pretty
```

Các trường trong `indices.merges` cho biết hoạt động merge hiện tại, tổng số merge, thời gian, lượng document và byte đã xử lý (tùy phiên bản API). CAT allocation cho biết dung lượng đĩa theo **node**, phù hợp để phát hiện một node gần đầy. Cluster health giúp phát hiện ảnh hưởng của allocation, nhưng **màu green/yellow/red không đo trực tiếp tình trạng merge**.

Khi cần điều tra một index lớn, có thể xem phân bố dung lượng theo field:

```http
# Có chi phí cao: chỉ sử dụng có chủ đích và khi có quyền phù hợp.
POST /lab-lucene-merge-005/_disk_usage?run_expensive_tasks=true
```

API `_disk_usage` có thể tốn tài nguyên, đặc biệt với index lớn; không nên gọi liên tục trong monitoring.

## 9. Force merge: khi nào nên dùng và tại sao phải thận trọng?

**Force merge** là yêu cầu Elasticsearch thực hiện merge theo mục tiêu chỉ định thay vì hoàn toàn để quá trình tự động quyết định. Ví dụ:

```http
POST /lab-lucene-merge-005/_forcemerge?max_num_segments=1
```

Tuy nhiên, **không chạy ngay request này trên index đang nhận ghi hoặc index production**. Lệnh trên được đưa ra để giải thích API. Elastic khuyến nghị chỉ force merge index **đã ngừng nhận ghi**, chẳng hạn backing index cũ sau rollover hoặc index lưu trữ lịch sử. Trước khi force merge cần kiểm tra dung lượng trống, độ lớn shard, công việc nền và chính sách snapshot.

### 9.1. Tại sao force merge index đang ghi có thể phản tác dụng?

Force merge xuống `max_num_segments=1` có thể tạo segment rất lớn. Các segment lớn hơn khoảng **5 GB** có thể không còn được xem là đối tượng phù hợp với merge tự động thông thường. Nếu sau đó index tiếp tục nhận update/delete, deleted documents có thể tích lũy trong segment lớn, gây tăng dung lượng và giảm hiệu quả tìm kiếm; chạy force merge lặp lại còn gây chi phí ghi I/O cao.

Ngoài ra, merge lớn có thể cần **dung lượng tạm tới khoảng ba lần kích thước shard** trong trường hợp `max_num_segments=1`, tùy điều kiện. Snapshot có tính gia tăng theo file segment; một force merge tạo file segment lớn mới có thể khiến snapshot tiếp theo cần tải lên nhiều dữ liệu hơn.

### 9.2. Một quy trình chỉ dành cho index đã đóng ghi

Sau khi chắc chắn index sẽ không nhận ghi nữa, quản trị viên có thể đặt block ghi theo quy trình của hệ thống:

```http
# Ví dụ minh họa: ngăn ghi vào index lab đã ngừng cập nhật.
PUT /lab-lucene-merge-005/_block/write
```

Chỉ khi đã có dung lượng dự phòng và chấp nhận thời gian chạy, mới cân nhắc:

```http
# Chạy có chủ đích trên index read-only, không chạy như tác vụ định kỳ mặc định.
POST /lab-lucene-merge-005/_forcemerge?max_num_segments=1
```

Một lựa chọn khác để nhắm vào document đã bị xóa là:

```http
POST /lab-lucene-merge-005/_forcemerge?only_expunge_deletes=true
```

Đây là **hai mục tiêu khác nhau**, không gộp `only_expunge_deletes` và `max_num_segments` vào cùng request. Việc chỉ định `only_expunge_deletes` cũng không bảo đảm thu hồi tất cả lịch sử cần lưu, không thay thế đánh giá dung lượng, và vẫn tạo công việc merge có chi phí.

Thông thường request force merge **chờ tới khi hoàn tất**. Với `wait_for_completion=false`, Elasticsearch trả về task có thể theo dõi, nhưng force merge task **không thể hủy bằng Task Cancel API**. Không thử force merge chỉ để làm cho con số `docs.deleted` bằng 0. Nếu index vẫn hoạt động ghi, hãy để merge tự động xử lý và điều tra nguyên nhân trước.

### 9.3. So sánh các quyết định quản trị

| Nhu cầu | Hướng xử lý thường hợp lý | Vì sao |
|---|---|---|
| Index vẫn nhận update/delete liên tục | Để background merge tự động; theo dõi merge và disk. | Tránh tạo segment cực lớn và đẩy I/O tăng không cần thiết. |
| Index lịch sử đã ngừng ghi | Cân nhắc force merge trong giai đoạn bảo trì phù hợp. | Có thể giảm số segment lâu dài khi không có cập nhật tiếp. |
| Muốn giảm disk tức thì trong lúc gần đầy | Tăng dung lượng, di chuyển shard hoặc xóa index hết hạn sau kiểm tra. | Delete document và force merge cần thêm tài nguyên, không bảo đảm giảm disk tức thời. |
| `docs.deleted` cao nhưng hệ thống khỏe | Quan sát xu hướng và merge stats, chưa cần thay đổi. | Deleted docs là hiện tượng bình thường của mô hình segment. |
| Merge backlog và indexing bị chậm | Kiểm tra I/O, shard sizing, index/update rate, chính sách merge. | Chỉnh scheduler mù quáng có thể tăng cạnh tranh tài nguyên. |

## 10. Thiết kế hệ thống để hạn chế chi phí lưu trữ và merge

### 10.1. Tránh tạo quá nhiều segment nhỏ

Index từng document rồi ép refresh sau mỗi request có thể làm tăng số segment nhỏ và gây merge nhiều lần. Với hệ thống ingest lớn, nên dùng **Bulk API** và chiến lược refresh phù hợp nhu cầu đọc gần thời gian thực. Tăng refresh interval trong giai đoạn ingest chuyên biệt có thể giảm áp lực, nhưng phải đánh đổi độ trễ hiển thị dữ liệu cho search.

### 10.2. Giảm kích thước dữ liệu và số lần reindex

Kiểm soát mapping và field cần lập chỉ mục: `text`, `keyword`, doc values, stored fields, vector và multi-fields đều có chi phí tương ứng. Tránh ghi đè toàn document chỉ để đổi một thuộc tính rất thường xuyên nếu mô hình dữ liệu có thể thiết kế hợp lý hơn. Dù Update API giúp ứng dụng sửa dễ hơn, nó vẫn có thể dẫn tới thao tác reindex của document ở mức Lucene.

Không nên tắt `_source` hoặc doc values hàng loạt chỉ vì tiết kiệm disk: thay đổi có thể làm mất các khả năng cần cho truy xuất, reindex, update, aggregation hoặc sorting. Kiểm tra workload và định dạng dữ liệu trước khi quyết định.

### 10.3. Quản lý dữ liệu theo thời gian

Với log, sự kiện và chỉ mục phát triển theo thời gian, nên cân nhắc **data streams**, rollover và chính sách lifecycle. Khi dữ liệu cũ hết hạn, xóa **nguyên index/backing index theo chính sách hợp lệ** thường dễ kiểm soát hơn xóa từng document trên index rất lớn rồi chờ merge thu hồi dung lượng.

Force merge có thể hữu ích cho phần dữ liệu đã bất biến sau rollover, nhưng chỉ khi chi phí I/O, dung lượng tạm và snapshot được tính trong kế hoạch.

### 10.4. Dự trù dung lượng cho shard, replica và recovery

Capacity planning phải tính cả:

- Dung lượng primary shard dựa trên mapping và dữ liệu thực.
- Replica factor và các bản shard đặt trên node khác nhau.
- Lượng dữ liệu cần giữ cho update/delete và lịch sử replication.
- Không gian tạm cho merge, translog, shard relocation và recovery.
- Disk watermark cùng giới hạn headroom thực tế trên từng data tier.

Một index còn 100 GB dữ liệu sống không có nghĩa node với 101 GB trống luôn merge/recover được index đó. Dự phòng phải được đánh giá theo mức đỉnh, kích thước shard, thao tác đang chạy và môi trường cụ thể.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Hiểu đúng |
|---|---|
| “Xóa document thành công thì ổ đĩa trống ngay.” | Search có thể không còn thấy document trước khi merge thực sự thu hồi file cũ. |
| “Refresh sẽ xóa những byte bị đánh dấu deleted.” | Refresh làm thay đổi khả năng nhìn thấy dữ liệu trong search; merge mới là bước thường thu hồi không gian của document cũ. |
| “Flush, refresh và merge là một thao tác.” | Chúng phục vụ commit/translog, hiển thị search và tối ưu/thu hồi segment khác nhau. |
| “`docs.deleted = 1000` nghĩa là đã gửi đúng 1000 lệnh DELETE.” | Update, document nội bộ và thời điểm merge làm con số khác số lệnh API. |
| “Merge giảm dung lượng ngay từ lúc bắt đầu.” | Merge ghi segment mới khi file nguồn còn tồn tại; peak disk có thể tăng. |
| “Có nhiều deleted docs thì luôn phải force merge.” | Merge tự động xử lý phần lớn trường hợp; can thiệp sai có thể làm tốn disk và I/O. |
| “Force merge index đang ghi luôn tăng tốc search.” | Segment cực lớn có thể khó được merge tự động sau này, khiến deleted docs tiếp tục tích lũy. |
| “Một replica không ảnh hưởng tới tổng disk.” | Replica lưu thêm bản dữ liệu tương ứng, làm tăng dung lượng cần thiết của cluster. |
| “Watermark chỉ ảnh hưởng việc thêm shard.” | Ở flood stage, một số index còn bị chặn ghi để bảo vệ đĩa. |

## 12. Câu hỏi và bài tập củng cố

1. **Vì sao document vừa xóa không còn xuất hiện trong search nhưng disk usage gần như không đổi?** Vì Lucene đánh dấu document cũ không hợp lệ trong segment bất biến; segment merge và dọn file cũ mới có thể trả lại dung lượng.
2. **Điểm khác nhau giữa refresh và flush là gì?** Refresh giúp search thấy thay đổi, flush tạo Lucene commit và quản lý translog; cả hai không đồng nghĩa merge.
3. **Update cùng một `_id` nhiều lần có thể làm `docs.deleted` tăng dù không gọi DELETE không?** Có; biểu diễn document cũ bị đánh dấu không còn hiệu lực khi bản mới được ghi.
4. **Một node đang ở 94% dung lượng, đã có nhiều deleted docs. Nên force merge để cứu disk ngay không?** Không mặc định; merge cần chỗ mới trước khi thu hồi file cũ. Trước tiên xác định watermarks, disk availability, shard layout và phương án cấp thêm dung lượng hoặc dọn index hết hạn.
5. **Có thể lấy `docs.deleted / docs.count` để dự báo chính xác GB sẽ thu hồi sau force merge không?** Không; số document khác kích thước, có metadata/history và cấu trúc nén, nên cần đo thực nghiệm.
6. **Khi nào force merge hợp lý hơn?** Index đã ngừng nhận ghi, có đủ headroom và kế hoạch vận hành rõ ràng, thường sau rollover hoặc trong lifecycle.
7. **Vì sao thêm replica có thể nhân gần đôi disk footprint?** Replica lưu bản shard logic tương ứng và các segment riêng; chi phí có thể khác tạm thời do merge/recovery nhưng nhìn chung cần thêm storage.

**Bài thực hành mở rộng:** chạy các lệnh ở mục 8, ghi lại `_count`, `docs.deleted`, số segment và `store.size` ở ba thời điểm: sau index ban đầu, sau update/delete và sau khi hệ thống tự merge trong một khoảng hoạt động. Giải thích vì sao hai lần chạy có thể cho số segment hoặc deleted docs khác nhau dù document nghiệp vụ cuối cùng giống nhau.

## 13. Tài liệu tham khảo

- [Elastic — Merge settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/merge): segment bất biến, tự động merge, scheduling, I/O throttling.
- [Elastic — Merge resource limits settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/merge-settings): hạn chế tài nguyên merge, điều kiện bắt đầu merge khi disk thấp.
- [Elastic API — Get segment information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-segments): ý nghĩa `docs.count`, `docs.deleted`, `committed`, `searchable`.
- [Elastic API — Force a merge](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-forcemerge): các tham số, rủi ro segment lớn, chi phí disk và task.
- [Elastic — Watermark errors](https://www.elastic.co/docs/troubleshoot/elasticsearch/fix-watermark-errors): ngưỡng low/high/flood-stage và cách quan sát.
- [Elastic — Analyze index disk usage](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/index-disk-usage): xem nhóm cấu trúc/field sử dụng dung lượng.
- [Elastic — General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules): refresh interval, retention lease của soft deletes và các index settings.

Ghi nhớ chuỗi quan hệ khi vận hành: **Index/Update/Delete → thay đổi document logic → refresh giúp search thấy thay đổi → segment cũ có thể còn dữ liệu bị đánh dấu xóa → merge tạo segment mới → file cũ được giải phóng khi an toàn**. Vì merge cần thêm dung lượng tạm và sử dụng I/O, việc tối ưu lưu trữ phải cân bằng giữa dung lượng còn trống, throughput ghi, độ trễ tìm kiếm và tính sẵn sàng của shard.
