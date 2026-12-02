# Ước lượng dung lượng index, replica, snapshot và tăng trưởng

Bài học thuộc chương **Tối ưu ghi và dung lượng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi thiết kế một cluster Elasticsearch, dung lượng ổ đĩa cần thiết không bằng tổng kích thước JSON đầu vào. Lucene tạo inverted index, doc values, stored fields và các cấu trúc phụ trợ; replica lưu thêm bản sao shard; segment merge và recovery cần dung lượng trống tạm thời; snapshot lại có cách lưu trữ riêng trong repository. Nếu chỉ nhân kích thước dữ liệu gốc với số replica, kế hoạch rất dễ thiếu dung lượng hoặc dự phòng sai chỗ.

Bài học này xây dựng cách đo dung lượng thực tế, dự báo tăng trưởng theo retention, tính phần lưu trữ của replica, lập kế hoạch snapshot và kiểm tra khả năng phân bổ trên từng node.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt kích thước dữ liệu nguồn, primary index, toàn bộ shard copy và snapshot repository.
- Đo hệ số tăng dung lượng của index bằng dữ liệu mẫu đại diện.
- Ước lượng dung lượng primary, replica và tổng dung lượng cluster theo thời gian lưu giữ.
- Tính số shard và dung lượng trung bình mỗi shard để lập kế hoạch phân bổ.
- Dự báo dung lượng snapshot theo cơ chế incremental và retention.
- Theo dõi tốc độ tăng trưởng, nhận biết áp lực đĩa và điều chỉnh retention hoặc capacity.

## 1. Phân biệt các loại dung lượng

Trước khi tính toán, cần xác định con số đang đo đại diện cho phần nào.

| Thành phần | Ý nghĩa | Dùng để lập kế hoạch |
|---|---|---|
| Dữ liệu nguồn | Kích thước JSON hoặc payload trước khi Elasticsearch lập chỉ mục | Ước lượng lượng dữ liệu đầu vào |
| Primary store | Dung lượng các primary shard sau khi Lucene lưu dữ liệu | Ước lượng footprint logic của index |
| Replica store | Dung lượng các replica shard | Tính phần dung lượng bổ sung cho tính sẵn sàng |
| Live index store | Tổng dung lượng primary và replica đã được phân bổ | Tính nhu cầu đĩa cho dữ liệu đang phục vụ |
| Snapshot repository | Segment và metadata được snapshot tham chiếu trong kho backup | Tính dung lượng backup và retention |
| Disk sử dụng trên node | Index, translog, metadata, log, file tạm và dữ liệu khác trên filesystem | Kiểm tra khả năng vận hành thực tế |

### 1.1. Vì sao index thường lớn hơn hoặc nhỏ hơn JSON đầu vào?

Kích thước primary index phụ thuộc vào mapping và cách truy vấn:

- **Inverted index:** lưu cấu trúc term-to-document để tìm kiếm văn bản. Analyzer, số token, độ dài token và mức lặp lại của từ ảnh hưởng đến dung lượng.
- **Doc values:** cấu trúc dạng cột phục vụ sort, aggregation và truy cập field hiệu quả. Số field có doc values và cardinality ảnh hưởng đến kích thước.
- **Stored fields và `_source`:** giữ nội dung cần trả về hoặc tái dựng document. `_source` thường được lưu theo cơ chế nén; kích thước sau nén không bằng kích thước JSON ban đầu.
- **Norms, term vectors và cấu trúc phụ trợ:** có thể tăng dung lượng nếu mapping bật các tính năng này.
- **Vector fields:** vector embedding có thể chiếm dung lượng đáng kể; số chiều, kiểu dữ liệu và cấu trúc tìm kiếm vector ảnh hưởng mạnh đến footprint.
- **Nested documents:** một document nguồn có thể tạo nhiều Lucene document nội bộ, làm số document được lập chỉ mục tăng lên.

Do đó, không có một hệ số cố định áp dụng cho mọi index. Index chứa văn bản dài, nhiều field có doc values, nested object hoặc vector sẽ có tỷ lệ khác với index chỉ lưu một số thuộc tính đơn giản.

Ngoài ra, update và delete tạo document mới hoặc đánh dấu document cũ đã xóa trong segment. Dung lượng không nhất thiết giảm ngay khi xóa; phần dữ liệu cũ được thu hồi trong các lần merge phù hợp.

### 1.2. Primary store và tổng store

Với index có replica đã được phân bổ đầy đủ:

- `pri.store.size` biểu thị dung lượng của các primary shard.
- `store.size` biểu thị tổng dung lượng shard copy, bao gồm primary và replica.

Ví dụ, một index có primary store 100 GB và một replica cho mỗi primary có tổng store xấp xỉ 200 GB khi các replica đã được phân bổ. Nếu replica chưa được phân bổ, tổng store thực tế có thể thấp hơn mức dự kiến.

Không cộng replica thêm lần nữa nếu con số đang dùng đã là `store.size`. Hãy xác định rõ đang dùng primary store hay tổng store trước khi áp dụng hệ số replica.

## 2. Đo hệ số tăng dung lượng bằng dữ liệu mẫu

Cách đáng tin cậy nhất là tạo một index thử nghiệm bằng mapping, analyzer, pipeline và cấu hình tương tự môi trường thật, sau đó nạp một tập dữ liệu đại diện.

Đo kích thước payload nguồn trước khi gửi và primary store sau khi index đã ổn định. Có thể định nghĩa hệ số tăng dung lượng:

```text
index_amplification =
    primary_store_bytes / source_payload_bytes
```

Ví dụ, nếu 10 GB JSON nguồn tạo ra 14 GB primary store thì hệ số đo được là 1,4. Với dữ liệu cùng phân bố, có thể dùng hệ số này để dự báo sơ bộ.

Để phép đo có ý nghĩa:

1. Chọn mẫu có tỷ lệ field, độ dài văn bản, cardinality, nested object và vector gần với dữ liệu production.
2. Dùng đúng mapping, analyzer, ingest pipeline, codec và tùy chọn lưu trữ dự kiến.
3. Nạp đủ dữ liệu để các loại document và shard có phân bố đại diện.
4. Đo primary store sau khi indexing và merge đã ổn định tương đối.
5. Lặp lại phép đo khi schema, pipeline, model embedding hoặc cách phân tích văn bản thay đổi.

Không nên lấy một vài document ngắn rồi ngoại suy cho toàn bộ tập dữ liệu lớn. Mẫu thiếu vector hoặc thiếu những field cardinality cao có thể làm dự báo thấp hơn nhiều so với thực tế.

### API đo kích thước index

Xem dung lượng primary và tổng shard copy:

```http
GET /_cat/indices/catalog?v&h=index,docs.count,pri.store.size,store.size
```

Xem thống kê store chi tiết:

```http
GET /catalog/_stats/store,docs
```

Trong response của Index Stats API, chú ý:

- `primaries.store.size_in_bytes`: dung lượng primary shard.
- `total.store.size_in_bytes`: dung lượng primary và replica shard.
- `primaries.docs.count`: số document trên primary shard.
- `primaries.docs.deleted`: số document đã đánh dấu xóa nhưng có thể chưa được thu hồi qua merge.

Khi tính hệ số tăng dung lượng, sử dụng primary store để tránh nhân replica hai lần.

## 3. Công thức ước lượng dung lượng live index

Đặt các biến:

- `N_d`: số document mới mỗi ngày.
- `B_s`: kích thước payload trung bình của một document nguồn.
- `A`: hệ số tăng dung lượng đo được từ primary store.
- `T`: số ngày retention.
- `R`: số replica cho mỗi primary.

Dung lượng payload nguồn mỗi ngày:

```text
D_source/day = N_d * B_s
```

Dung lượng primary index tăng mỗi ngày:

```text
D_primary/day = N_d * B_s * A
```

Nếu dữ liệu được giữ trong `T` ngày và tốc độ ingest tương đối ổn định:

```text
D_primary ~= D_primary/day * T
```

Tổng dung lượng shard copy cần cho live index:

```text
D_live ~= D_primary * (1 + R)
```

Hệ số `(1+R)` chỉ áp dụng cho dữ liệu live index khi các shard copy đã được phân bổ. Nó không đại diện cho dung lượng snapshot repository.

Nếu tốc độ ingest thay đổi theo ngày, nên cộng dung lượng từng ngày thay vì dùng một giá trị trung bình duy nhất:

```text
D_primary ~= sum(D_primary/day[d]) for d = 1..T
```

Đối với index đã tồn tại, cộng footprint hiện tại với phần tăng trưởng dự báo trong khoảng thời gian lập kế hoạch. Khi retention xóa dữ liệu cũ, mô hình cần tính phần dữ liệu được giữ lại và phần được loại bỏ theo lifecycle.

### 3.1. Từ live index đến dung lượng ổ đĩa cần cấp phát

Không nên cấp phát ổ đĩa đúng bằng `D_live`. Node còn cần không gian cho:

- Translog và các file metadata.
- Segment merge, trong đó dữ liệu segment mới có thể được ghi trước khi segment cũ được thu hồi.
- Shard recovery và relocation khi node khởi động lại hoặc cluster cân bằng lại.
- Log, file hệ thống và các workload khác dùng chung filesystem.
- Tăng trưởng đột biến và sai số của phép đo mẫu.

Có thể dùng mục tiêu mức sử dụng đĩa `U` để lập kế hoạch sơ bộ:

```text
D_provisioned >= D_live / U
```

`U` là tỷ lệ sử dụng đĩa mục tiêu do đội vận hành lựa chọn, thấp hơn ngưỡng gây áp lực phân bổ shard và còn đủ headroom cho merge, recovery. Đây là giả định quy hoạch, không phải một giá trị mặc định của Elasticsearch.

Disk watermark được đánh giá trên từng node. Một cluster còn nhiều dung lượng trống cộng dồn vẫn có thể gặp sự cố nếu một node hoặc một data tier bị đầy. Vì vậy, sau phép tính tổng cluster phải kiểm tra cả phân bố shard và dung lượng khả dụng trên từng node.

## 4. Ví dụ tính toán

Giả sử một hệ thống catalog có các số liệu sau:

| Thông số | Giá trị giả định |
|---|---:|
| Document mới mỗi ngày | 2.000.000 |
| Payload trung bình | 1,5 KB |
| Primary store đo được mỗi ngày | 4,2 GB |
| Hệ số tăng dung lượng (A) | 1,4 |
| Retention | 30 ngày |
| Replica (R) | 1 |
| Mục tiêu sử dụng đĩa (U) | 70% |

Payload nguồn mỗi ngày xấp xỉ:

```text
2,000,000 * 1.5 KB ~= 3 GB
```

Primary store tăng 4,2 GB/ngày theo phép đo mẫu. Trong 30 ngày:

```text
D_primary = 4.2 * 30 = 126 GB
```

Với một replica:

```text
D_live = 126 * (1 + 1) = 252 GB
```

Theo giả định mục tiêu sử dụng đĩa 70%:

```text
D_provisioned >= 252 / 0.70 = 360 GB
```

Con số 360 GB là tổng dung lượng data-node minh họa theo giả định phân bố đều. Khi triển khai thật, cần cộng hoặc tách riêng hệ điều hành, log và workload khác; đồng thời kiểm tra mỗi node có đủ dung lượng cho các shard được phân bổ và quá trình recovery.

Nếu tăng replica lên 2, live index store dự kiến thành:

```text
126 * (1 + 2) = 378 GB
```

Nếu tạm thời đặt replica bằng 0, primary store vẫn khoảng 126 GB, nhưng index không có bản sao dự phòng trong thời gian đó. Giảm replica không làm giảm dung lượng primary và không loại bỏ nhu cầu dung lượng để tạo replica trở lại.

Các số liệu trên là ví dụ minh họa. Hệ số 1,4 và mục tiêu 70% phải được thay bằng kết quả đo và chính sách capacity thực tế.

## 5. Ước lượng số shard và dung lượng mỗi shard

Sau khi có dự báo primary store, chia cho số primary shard để ước lượng kích thước trung bình:

```text
D_primary_shard ~= D_primary / P
```

Trong đó `P` là số primary shard.

Ví dụ, primary store 126 GB với 6 primary shard tạo ra kích thước trung bình khoảng 21 GB mỗi shard. Đây chỉ là trung bình; routing skew hoặc document có kích thước không đồng đều có thể khiến một shard lớn hơn đáng kể.

Khi chọn số primary shard, cân nhắc:

- Dung lượng mỗi shard và thời gian recovery sau sự cố.
- Số node có thể phân bổ primary và replica.
- Mức độ song song của indexing và search.
- Số shard tổng cộng mà cluster phải quản lý.
- Khả năng tăng trưởng và thay đổi topology trong tương lai.

Quá nhiều shard nhỏ làm tăng chi phí metadata, heap và quản lý cluster. Quá ít shard lớn có thể hạn chế mức song song hoặc kéo dài recovery. Không có một kích thước shard tối ưu cho mọi workload; hãy benchmark với phần cứng, truy vấn và yêu cầu recovery thực tế.

Số primary shard thường được xác định khi tạo index. Với index tăng liên tục, có thể thiết kế rollover để tạo backing index mới khi đạt ngưỡng tuổi hoặc kích thước primary shard. Với data stream, rollover và ILM giúp giới hạn kích thước backing index và quản lý vòng đời dữ liệu.

Ví dụ tạo index với sáu primary shard và một replica:

```http
PUT /catalog-000001
{
  "settings": {
    "number_of_shards": 6,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "price": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

Đối với index hiện có, có thể thay đổi số replica động:

```http
PUT /catalog-000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Việc thay đổi replica có thể kích hoạt shard allocation và recovery, nên cần tính cả thời gian và I/O phát sinh khi thay đổi.

## 6. Ước lượng dung lượng snapshot

Snapshot là bản sao lưu ở cấp Elasticsearch, được lưu trong snapshot repository đã đăng ký. Snapshot không phải bản copy trực tiếp của thư mục data trên node.

Elasticsearch dùng cơ chế incremental ở cấp segment:

- Snapshot đầu tiên ghi các segment cần thiết cho trạng thái index được chụp.
- Snapshot tiếp theo có thể tham chiếu lại segment đã tồn tại trong repository.
- Chỉ những segment mới hoặc chưa có trong repository mới cần được tải lên.
- Segment cũ chỉ được giải phóng khỏi repository khi không còn snapshot nào tham chiếu đến chúng và quá trình xóa metadata hoàn tất.

Vì vậy, tổng dung lượng repository phụ thuộc vào số segment được tạo mới, merge, thay đổi dữ liệu, số snapshot còn giữ và thời gian retention. Không nên lấy dung lượng live index nhân với số snapshot để dự báo. Cũng không nên giả định mỗi snapshot chỉ lưu phần document mới trong ngày: merge có thể tạo segment mới chứa nhiều dữ liệu đã tồn tại.

Snapshot lưu dữ liệu index cần thiết để khôi phục, không tạo thêm replica shard trong cluster đang chạy. Khi restore, Elasticsearch phân bổ primary và replica theo setting được áp dụng cho index được khôi phục và topology hiện tại.

### 6.1. Mô hình dự báo repository

Một mô hình gần đúng để lập kế hoạch:

```text
D_repo ~= D_initial_snapshot
       + sum(D_new_segments_retained)
       + D_metadata
```

Trong đó:

- `D_initial_snapshot` là dung lượng thực tế của snapshot đầu tiên.
- `D_new_segments_retained` là dung lượng segment mới được các snapshot còn retention tham chiếu.
- `D_metadata` là metadata và phần overhead của repository.

Đây là mô hình dự báo, không phải công thức đảm bảo chính xác. Dung lượng thực tế cần được đo trên repository sau các chu kỳ snapshot và merge đại diện.

Ví dụ, repository dùng 90 GB sau snapshot đầu tiên. Trong giai đoạn quan sát, các snapshot kế tiếp làm repository tăng trung bình 1,8 GB mỗi ngày. Nếu giữ khoảng 30 snapshot ngày, một dự báo thô là:

```text
90 + 1.8 * 29 = 142.2 GB
```

Con số này chỉ dùng để minh họa cách ngoại suy từ mức tăng repository đã đo. Khi segment merge tạo nhiều dữ liệu mới hoặc retention thay đổi, mức tăng mỗi ngày có thể khác. Cần thêm headroom và kiểm tra dung lượng thực tế của kho lưu trữ.

### 6.2. Tạo và kiểm tra snapshot

Giả sử repository `production_repo` đã được đăng ký và kiểm tra hợp lệ. Tạo snapshot cho các index catalog:

```http
PUT /_snapshot/production_repo/catalog-20261129?wait_for_completion=true
{
  "indices": "catalog-*",
  "include_global_state": false
}
```

Kiểm tra danh sách snapshot:

```http
GET /_snapshot/production_repo/_all
```

Xem chi tiết một snapshot:

```http
GET /_snapshot/production_repo/catalog-20261129
```

Snapshot API trả về trạng thái, thời điểm, index được chụp và thông tin shard. Để lấy số byte thực tế, theo dõi dung lượng bucket hoặc filesystem repository bằng metrics của hệ thống lưu trữ; so sánh mức tăng giữa các chu kỳ snapshot.

Có thể thử restore sang tên index mới để xác minh snapshot mà vẫn giữ index đang chạy:

```http
POST /_snapshot/production_repo/catalog-20261129/_restore
{
  "indices": "catalog-*",
  "include_global_state": false,
  "rename_pattern": "catalog-(.+)",
  "rename_replacement": "restore-catalog-$1"
}
```

Sau restore, kiểm tra số document, mapping, alias và truy vấn đại diện. Restore cần dung lượng trống cho các shard mới, đồng thời có thể kích hoạt replica recovery; đưa cả hai yếu tố vào bài kiểm tra RTO.

### 6.3. Lập lịch và retention bằng SLM

Snapshot Lifecycle Management (SLM) cho phép lập lịch snapshot và xóa snapshot hết hạn theo chính sách.

Ví dụ chính sách snapshot hằng ngày lúc 01:30, giữ tối đa 45 snapshot và ít nhất 7 snapshot:

```http
PUT /_slm/policy/catalog-daily
{
  "schedule": "0 30 1 * * ?",
  "name": "<catalog-daily-{now/d}>",
  "repository": "production_repo",
  "config": {
    "indices": ["catalog-*"],
    "include_global_state": false
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Chính sách retention cần khớp với yêu cầu khôi phục, thời hạn lưu trữ và dung lượng repository. Số snapshot còn giữ không chỉ là số ngày retention; `min_count` và `max_count` cũng ảnh hưởng kết quả.

Snapshot repository cần nằm trong failure domain phù hợp. Với filesystem repository, filesystem phải được chia sẻ và mount đúng cách cho các node đủ điều kiện truy cập, đồng thời cấu hình `path.repo`. Trong production, có thể dùng repository plugin cho object storage phù hợp với hạ tầng. Không thao tác trực tiếp, đổi tên hoặc xóa file bên trong repository bằng công cụ filesystem thông thường.

### 6.4. Replica và snapshot bảo vệ những rủi ro khác nhau

| Cơ chế | Mục đích | Giới hạn |
|---|---|---|
| Replica shard | Duy trì shard copy để phục vụ khi node chứa một shard copy gặp sự cố; hỗ trợ tải đọc | Không bảo vệ tốt trước thao tác xóa nhầm hoặc dữ liệu sai đã được đồng bộ |
| Snapshot | Khôi phục dữ liệu về một thời điểm đã chụp, hỗ trợ phục hồi sau xóa nhầm hoặc sự cố lớn | Có độ trễ so với dữ liệu hiện tại; cần repository độc lập và quy trình restore |
| Nguồn dữ liệu gốc | Có thể tái tạo index hoặc đối soát nghiệp vụ | Có thể không chứa đầy đủ trạng thái đã xử lý trong Elasticsearch |

Replica không phải backup. Snapshot không thay thế replica để phục vụ truy vấn liên tục. Một thiết kế tin cậy thường cần cả bản sao shard, snapshot có retention phù hợp và quy trình kiểm tra restore.

## 7. Quản lý tăng trưởng theo thời gian

Dung lượng tăng trưởng cần được theo dõi theo xu hướng, không chỉ theo một lần đo.

### 7.1. Tính tốc độ tăng trưởng thực tế

Có thể đo primary store tại hai thời điểm sau khi cùng index đã ổn định:

```text
G_primary/day = (D_primary(t2) - D_primary(t1)) / (t2 - t1)
```

Với `t2 - t1` tính theo ngày. Nếu có biến động theo ngày trong tuần, chiến dịch kinh doanh hoặc mùa vụ, dùng trung bình trượt và kịch bản tăng trưởng cao để lập capacity.

Khi đo, giữ nguyên phạm vi index và loại trừ các thay đổi lớn như reindex, thay mapping, thêm vector field hoặc thay analyzer nếu mục tiêu là đo tăng trưởng ingest thông thường. Nếu có những thay đổi này, ghi lại như một kịch bản tăng dung lượng riêng.

### 7.2. Retention và ILM

Nếu dữ liệu chỉ cần lưu trong một khoảng thời gian, retention là cách trực tiếp để kiểm soát dung lượng live index. Index Lifecycle Management (ILM) có thể rollover index theo kích thước, tuổi hoặc số document, rồi chuyển index qua các phase phù hợp và xóa khi hết thời hạn.

Ví dụ một policy có thể:

1. Rollover backing index khi đạt ngưỡng kích thước primary shard hoặc tuổi tối đa.
2. Giữ dữ liệu mới trên hot tier để tối ưu indexing và truy vấn thường xuyên.
3. Chuyển dữ liệu ít truy cập sang warm hoặc cold tier nếu kiến trúc cho phép.
4. Xóa index sau thời gian retention đã thống nhất.

Ví dụ policy dưới đây minh họa cách đặt ngưỡng rollover và retention; các phase và ngưỡng cần được điều chỉnh theo data tier, phiên bản và workload:

```http
PUT /_ilm/policy/catalog-retention
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "40gb",
            "max_age": "1d"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Policy cần được gắn vào index template hoặc cấu hình phù hợp của data stream để index mới kế thừa. Không áp dụng máy móc ngưỡng 40 GB cho mọi hệ thống; đây chỉ là giá trị minh họa để thể hiện cách rollover theo primary shard size.

### 7.3. Update, delete và merge

Xóa document không đồng nghĩa giải phóng ngay dung lượng tương ứng. Lucene đánh dấu document đã xóa; segment merge sẽ loại bỏ dữ liệu đó khi tạo segment mới. Vì vậy:

- Dung lượng có thể tiếp tục tăng trong một thời gian dù số document hiện tại không tăng nhiều.
- Update liên tục có thể làm phát sinh nhiều document cũ đã xóa và tăng công việc merge.
- Merge cần I/O và có thể cần thêm dung lượng tạm trong quá trình tạo segment mới.
- Không nên cưỡng ép force merge thường xuyên trên index đang tiếp tục nhận ghi.

Nếu workload có churn cao, đưa số document deleted, segment count, merge time và disk usage vào dashboard. Khi so sánh tốc độ tăng trưởng, nên quan sát cả giai đoạn trước và sau merge để tránh kết luận sai.

## 8. Theo dõi dung lượng cluster và repository

Các API sau giúp thu thập số liệu để đối chiếu mô hình dự báo.

Xem shard allocation và dung lượng từng node:

```http
GET /_cat/allocation?v
```

Xem shard và kích thước shard:

```http
GET /_cat/shards/catalog?v
```

Xem thống kê filesystem và index trên node:

```http
GET /_nodes/stats/fs,indices
```

Xem thống kê cluster:

```http
GET /_cluster/stats
```

Một dashboard capacity nên theo dõi ít nhất:

| Nhóm | Chỉ số |
|---|---|
| Index | Primary store, total store, document count, deleted docs |
| Shard | Kích thước từng shard, shard unassigned, recovery và relocation |
| Node | Disk total, used, available, tỷ lệ sử dụng theo từng data node |
| Ingest | Document/ngày, byte/ngày, bulk rejection, update/delete rate |
| Merge | Segment count, merge time, merge throttling và I/O |
| Snapshot | Snapshot success/failure, thời gian chạy, repository bytes, mức tăng mỗi ngày |
| Lifecycle | Số index theo phase, tuổi index, retention và rollover |

Theo dõi xu hướng theo từng data tier. Một cluster có hot node đầy trong khi cold node còn nhiều chỗ trống vẫn có thể bị gián đoạn ingest. Tổng dung lượng còn trống không thể thay thế cho kiểm tra khả năng phân bổ shard ở từng node.

## 9. Quy trình lập kế hoạch capacity

Một quy trình có thể áp dụng cho index mới hoặc đợt tăng trưởng lớn:

1. **Thu thập đầu vào:** số document/ngày, payload trung bình, retention, replica, data tier, yêu cầu restore và mức tăng trưởng dự kiến.
2. **Tạo mẫu đại diện:** dùng mapping và pipeline gần production; đo primary store và tổng store sau khi dữ liệu ổn định.
3. **Tính hệ số index:** lấy primary store chia payload nguồn, lưu lại giả định và phạm vi dữ liệu mẫu.
4. **Dự báo primary:** nhân primary store/ngày với retention hoặc cộng từng khoảng tăng trưởng.
5. **Tính replica:** nhân primary footprint với `(1+R)`, xác nhận số replica có thể được phân bổ theo topology.
6. **Tính headroom:** chọn mức sử dụng đĩa mục tiêu thấp hơn các ngưỡng vận hành; dành chỗ cho merge, recovery, relocation và tăng trưởng đột biến.
7. **Dự báo snapshot riêng:** đo repository sau snapshot đầu tiên và các chu kỳ kế tiếp; tính retention cùng segment được giữ tham chiếu.
8. **Phân bố theo node:** kiểm tra dung lượng từng node, shard size, awareness, tier và khả năng chịu lỗi khi mất một node.
9. **Thiết lập cảnh báo:** cảnh báo theo tốc độ tăng trưởng và thời gian còn lại trước khi chạm ngưỡng capacity.
10. **Kiểm tra restore:** phục hồi snapshot vào index thử nghiệm, đo thời gian và xác minh dữ liệu trước khi xem kế hoạch backup là đạt.

Đối với capacity alert, có thể ước lượng thời gian còn lại:

```text
T_remaining = (D_available - D_reserved) / G_disk/day
```

Trong đó `D_available` là dung lượng khả dụng, `D_reserved` là phần cần giữ làm headroom, còn `G_disk/day` là tốc độ tăng disk usage đã quan sát. Đây là phép ước lượng tuyến tính; cần điều chỉnh khi ingest có tính mùa vụ, rollover, retention hoặc merge lớn.

## 10. Bài thực hành

Giả sử nhóm vận hành nhận yêu cầu lưu 45 ngày dữ liệu sự kiện. Mỗi ngày có 5 triệu document, payload trung bình 900 byte. Một lần nạp thử với mapping và pipeline production cho thấy primary store lớn gấp 1,6 lần payload nguồn. Index cần một replica.

Thực hiện các bước:

1. Tính payload nguồn mỗi ngày và primary store tăng mỗi ngày.
2. Ước lượng primary store cho 45 ngày.
3. Tính tổng live index store khi có một replica.
4. Chọn một mục tiêu sử dụng đĩa giả định, ví dụ 70%, rồi tính dung lượng data node cần cấp phát ở mức cluster-wide.
5. Chọn số primary shard ban đầu và tính kích thước shard trung bình. Giải thích vì sao cần kiểm tra phân bố thực tế.
6. Tạo snapshot đầu tiên, ghi lại repository usage; tiếp tục quan sát mức tăng sau các snapshot tiếp theo.
7. Thiết lập retention cho snapshot và index; xác minh rằng thời gian lưu backup đáp ứng yêu cầu khôi phục.
8. Thử restore vào tên index khác, xác nhận số document và truy vấn mẫu.
9. Ghi lại thời gian restore, replica recovery và dung lượng tạm cần thiết trong quá trình khôi phục.

Câu hỏi thảo luận:

- Vì sao không thể lấy kích thước JSON nguồn làm dung lượng primary index?
- Khi nào nên dùng `pri.store.size`, khi nào dùng `store.size`?
- Replica và snapshot khác nhau như thế nào về mục tiêu bảo vệ dữ liệu?
- Vì sao repository có thể tăng dung lượng sau một lần merge dù lượng document mới không lớn?
- Nếu cluster-wide còn trống nhiều dung lượng nhưng một hot node đã gần watermark, điều gì có thể xảy ra?
- Vì sao cần thử restore thay vì chỉ kiểm tra snapshot có trạng thái thành công?

## 11. Checklist trước khi đưa capacity plan vào production

- [ ] Đã đo primary store trên dữ liệu mẫu đại diện.
- [ ] Đã ghi rõ hệ số tăng dung lượng và giả định về mapping, analyzer, pipeline, vector.
- [ ] Đã phân biệt primary store với tổng store có replica.
- [ ] Đã tính retention và tốc độ tăng trưởng theo ngày.
- [ ] Đã tính dung lượng replica và khả năng phân bổ shard theo topology.
- [ ] Đã dành headroom cho merge, translog, recovery và relocation.
- [ ] Đã kiểm tra disk usage trên từng node và từng data tier.
- [ ] Đã đo mức tăng thực tế của snapshot repository qua nhiều chu kỳ.
- [ ] Đã cấu hình retention cho index và snapshot theo yêu cầu nghiệp vụ.
- [ ] Đã thử restore và đo thời gian khôi phục.
- [ ] Đã thiết lập dashboard, cảnh báo tăng trưởng và ngưỡng capacity.
- [ ] Đã xác định người chịu trách nhiệm xử lý khi dự báo thời gian còn lại xuống thấp.

Ước lượng dung lượng Elasticsearch cần kết hợp dữ liệu đo được, retention, replica, snapshot và khả năng phân bổ trên từng node. Hãy dùng mẫu đại diện để đo hệ số index, theo dõi tốc độ tăng trưởng sau khi vận hành và kiểm tra restore định kỳ. Một capacity plan tốt phải đảm bảo index tiếp tục ghi, shard có thể phục hồi và snapshot có thể khôi phục trong giới hạn thời gian mà hệ thống yêu cầu.

