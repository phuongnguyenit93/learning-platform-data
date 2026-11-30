# Refresh interval, replica và đánh đổi khi nạp dữ liệu ban đầu

Bài học thuộc chương **Tối ưu ghi và dung lượng** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Khi nạp một lượng lớn document lần đầu, Elasticsearch phải xử lý đồng thời thao tác ghi, tạo segment, làm mới khả năng tìm kiếm và đồng bộ các bản sao shard. Hai thiết lập thường được cân nhắc để tăng tốc giai đoạn này là `index.refresh_interval` và `index.number_of_replicas`. Cả hai đều có thể thay đổi động, nhưng tác động của chúng khác nhau: refresh interval điều khiển độ trễ xuất hiện trên kết quả tìm kiếm; replica điều khiển số bản sao dữ liệu và mức tài nguyên dành cho khả năng chịu lỗi, phục vụ truy vấn.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao document đã được ghi thành công nhưng chưa xuất hiện ngay trong kết quả tìm kiếm.
- Chọn refresh interval phù hợp giữa tốc độ indexing và độ mới của dữ liệu.
- Đánh giá lợi ích và rủi ro khi tạm giảm số replica trong đợt bulk load.
- Thiết kế quy trình thay đổi setting trước, trong và sau lần nạp dữ liệu lớn.
- Kiểm tra trạng thái shard và xác nhận dữ liệu có thể tìm kiếm sau khi khôi phục setting.

## 1. Điều gì xảy ra khi Elasticsearch ghi document?

Elasticsearch là hệ thống tìm kiếm gần thời gian thực (*near real-time*). Một thao tác ghi thành công không có nghĩa document lập tức xuất hiện trong kết quả search. Để hiểu vì sao, cần phân biệt ba hoạt động:

- **Indexing:** Elasticsearch xử lý document trên primary shard và các replica shard đang hoạt động. Dữ liệu được đưa vào cấu trúc indexing của Lucene; thao tác cũng được ghi vào transaction log (translog) để hỗ trợ khôi phục.
- **Refresh:** Elasticsearch tạo và mở các Lucene segment/searcher mới để những thay đổi vừa ghi có thể được truy vấn. Đây là bước làm document trở nên nhìn thấy được qua search.
- **Flush:** Elasticsearch tạo Lucene commit và xoay vòng translog. Flush liên quan đến quản lý commit và translog; nó không phải thao tác cần gọi sau mỗi document để làm dữ liệu xuất hiện trong search.

Luồng khái quát:

```mermaid
flowchart TD
    A[Bulk hoặc Index request] --> B[Primary shard xử lý]
    B --> C[Translog và cấu trúc indexing]
    B --> D[Replica shard xử lý bản sao]
    C --> E[Refresh mở segment và searcher mới]
    D --> E
    E --> F[Document có thể xuất hiện trong search]
    C --> G[Flush tạo Lucene commit và xoay translog]
```

Refresh và flush phục vụ hai mục đích khác nhau. Tăng refresh interval không đồng nghĩa tắt ghi translog hay tắt cơ chế bảo đảm độ bền của write request. Tương tự, gọi refresh không thay thế flush.

Trong điều kiện bình thường, Elasticsearch tự refresh định kỳ. Giá trị cấu hình thường gặp của `index.refresh_interval` là `1s`; hành vi refresh tự động có thể được tối ưu theo hoạt động tìm kiếm và thay đổi giữa các phiên bản. Hãy kiểm tra setting thực tế của index thay vì dựa hoàn toàn vào một giá trị mặc định.

## 2. Điều chỉnh refresh interval

`index.refresh_interval` xác định khoảng thời gian giữa các lần refresh tự động của một index.

| Cấu hình | Hành vi | Khi phù hợp |
|---|---|---|
| `1s` | Dữ liệu thường sớm xuất hiện trong search | Index có yêu cầu độ mới cao |
| `30s` | Gom nhiều thao tác ghi hơn giữa các lần refresh | Bulk load vẫn cần khả năng tìm kiếm định kỳ |
| `-1` | Tắt refresh tự động | Nạp dữ liệu ngoại tuyến, có thể chờ đến cuối đợt mới search |

Ví dụ, tăng chu kỳ refresh của index `catalog` lên 30 giây:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "30s"
  }
}
```

Trong một lần nạp dữ liệu có thể chờ đến khi hoàn tất mới tìm kiếm, có thể tắt refresh tự động:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "-1"
  }
}
```

Sau khi nạp xong, gọi refresh một lần để công bố các document đã ghi cho search:

```http
POST /catalog/_refresh
```

Sau đó khôi phục chu kỳ phù hợp với yêu cầu vận hành:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "1s"
  }
}
```

Các setting trên có thể cập nhật động. Khi thay đổi trên một index đang nhận traffic, hãy tính đến việc người dùng có thể thấy dữ liệu mới chậm hơn trong thời gian refresh interval được kéo dài.

### Refresh theo từng request

API ghi hỗ trợ tham số `refresh` với các lựa chọn thường dùng:

- `refresh=false`: không yêu cầu refresh ngay; đây là lựa chọn mặc định cho phần lớn thao tác ghi.
- `refresh=true`: yêu cầu refresh các shard liên quan trước khi request hoàn tất. Dùng thường xuyên có thể tạo nhiều segment nhỏ và làm giảm throughput.
- `refresh=wait_for`: chờ lần refresh kế tiếp làm dữ liệu của request có thể tìm kiếm, thay vì chủ động ép một lần refresh ngay lập tức.

Ví dụ:

```http
POST /catalog/_bulk?refresh=wait_for
{ "index": { "_id": "p-100" } }
{ "name": "Keyboard", "category": "accessories" }
```

`wait_for` hữu ích khi ứng dụng cần xác nhận dữ liệu có thể tìm kiếm trước khi tiếp tục một bước nghiệp vụ. Tuy nhiên, nó làm tăng thời gian chờ của request. Nếu đã đặt `refresh_interval: -1`, request chờ refresh có thể tiếp tục chờ cho đến khi có thao tác refresh phù hợp. Không nên thêm `refresh=true` vào mọi request chỉ để tránh độ trễ nhìn thấy dữ liệu.

### Đánh đổi của refresh interval

Refresh thường xuyên giúp dữ liệu mới nhanh xuất hiện trong search, nhưng cũng làm Elasticsearch phải tạo và mở segment thường xuyên hơn. Khi có nhiều segment nhỏ, hệ thống phải tốn thêm công việc quản lý và merge segment. Trong một đợt ghi lớn, chi phí này cạnh tranh CPU, I/O và tài nguyên với chính hoạt động indexing.

Kéo dài interval hoặc tắt refresh tự động có thể cải thiện tốc độ bulk load vì giảm số lần refresh trong thời gian nạp. Đổi lại, dữ liệu mới sẽ chưa thể tìm kiếm cho đến lần refresh tiếp theo. Đây là lựa chọn về độ trễ hiển thị, không phải lựa chọn để giảm độ bền của dữ liệu đã ghi.

## 3. Điều chỉnh số replica

Mỗi index có primary shard và có thể có một hoặc nhiều replica shard cho mỗi primary. Replica giữ bản sao dữ liệu trên node khác theo quy tắc phân bổ shard, giúp hệ thống tiếp tục phục vụ khi một node gặp sự cố và tăng khả năng phục vụ truy vấn đọc.

Thiết lập `index.number_of_replicas` quy định số replica cho mỗi primary shard. Ví dụ, đặt một replica:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Trong lúc bulk load, mỗi bản sao shard cũng cần xử lý thao tác ghi và sử dụng tài nguyên CPU, bộ nhớ, đĩa và mạng. Tạm đặt số replica về 0 có thể giảm công việc sao chép đồng thời với indexing:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 0
  }
}
```

Cách làm này chỉ phù hợp khi hệ thống chấp nhận khoảng thời gian index không có bản sao dự phòng. Nếu node đang giữ primary shard gặp sự cố trong giai đoạn đó, shard có thể mất khả năng phục vụ và dữ liệu có nguy cơ mất nếu bản dữ liệu trên node cũng không thể khôi phục. Cần cân nhắc snapshot, nguồn dữ liệu gốc và khả năng nạp lại trước khi chọn phương án này.

Sau khi nạp xong, đặt lại số replica mong muốn:

```http
PUT /catalog/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
```

Elasticsearch sẽ phân bổ và phục hồi replica từ primary shard. Quá trình này cần thời gian, băng thông mạng và I/O đĩa; nó không hoàn tất tức thì. Vì vậy, giảm replica trong lúc nạp có tác dụng **dời phần lớn công việc tạo bản sao sang giai đoạn sau**, chứ không loại bỏ nhu cầu lưu trữ và đồng bộ các bản sao đó.

### Đánh đổi của replica

| Số replica | Chi phí ghi | Khả năng chịu lỗi | Khả năng phục vụ đọc |
|---|---|---|---|
| `0` | Ít công việc sao chép đồng thời hơn | Không có replica dự phòng | Không có bản sao để chia tải đọc |
| `1` | Primary và một replica cùng xử lý ghi | Có một bản sao dự phòng nếu được phân bổ đúng | Có thể phục vụ search từ primary hoặc replica |
| `2+` | Nhiều công việc sao chép và dung lượng hơn | Có thêm bản sao | Có thêm shard copy có thể tham gia phục vụ search |

Số replica phù hợp phụ thuộc vào số node, yêu cầu sẵn sàng, lưu lượng đọc và dung lượng lưu trữ. Đặt replica lớn hơn 0 trong cluster chỉ có một node thường khiến replica không thể được phân bổ; index có thể ở trạng thái `yellow` dù primary đã hoạt động. Trạng thái sức khỏe cần được đọc cùng topology thực tế của cluster.

## 4. Quy trình tối ưu cho lần nạp dữ liệu ban đầu

Giả sử cần tạo index `catalog` từ một nguồn dữ liệu lớn. Ứng dụng có thể chấp nhận việc dữ liệu chỉ xuất hiện trong search sau khi bulk load hoàn tất. Một quy trình thực tế gồm các bước sau.

### Bước 1: Xác nhận điều kiện trước khi nạp

Kiểm tra cluster đang ổn định, dung lượng đĩa còn đủ, mapping và số primary shard đã được xác định. Xác định thời gian hệ thống có thể chấp nhận việc index không có replica. Nếu dữ liệu quan trọng hoặc khó tái tạo, chuẩn bị snapshot hay xác nhận nguồn dữ liệu có thể nạp lại.

Không nên giảm replica khi cluster vốn đang thiếu node, có shard lỗi hoặc đang phục hồi dữ liệu. Khi đó, thay đổi sẽ làm giảm thêm khả năng chịu lỗi.

### Bước 2: Áp dụng setting tạm thời

Nếu không cần search trong lúc nạp, có thể kết hợp tắt refresh tự động và tạm giảm replica:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "-1",
    "number_of_replicas": 0
  }
}
```

Nếu vẫn cần theo dõi kết quả search trong khi ingest, dùng một interval dài hơn, chẳng hạn `30s`, và cân nhắc giữ replica theo yêu cầu sẵn sàng của hệ thống.

### Bước 3: Nạp bằng Bulk API

Gửi document theo từng batch bằng Bulk API. Chọn kích thước batch dựa trên thông lượng thực tế, kích thước document, heap, CPU và I/O. Theo dõi lỗi từng item trong response bulk; HTTP request thành công không có nghĩa mọi item trong batch đều được ghi thành công.

Trong giai đoạn này, tránh ép refresh sau từng batch nếu không có yêu cầu nghiệp vụ rõ ràng. Theo dõi indexing throughput, write rejection, heap, disk usage và hoạt động merge để nhận biết khi nào hệ thống bắt đầu quá tải.

### Bước 4: Khôi phục setting và làm dữ liệu có thể tìm kiếm

Sau khi xử lý xong các batch và xác nhận không còn item lỗi cần nạp lại, khôi phục refresh interval và số replica:

```http
PUT /catalog/_settings
{
  "index": {
    "refresh_interval": "1s",
    "number_of_replicas": 1
  }
}
```

Nếu cần xác nhận dữ liệu đã có thể tìm kiếm ngay, gọi refresh:

```http
POST /catalog/_refresh
```

Việc đặt lại replica sẽ kích hoạt phân bổ và recovery. Theo dõi cho đến khi các shard copy đạt trạng thái mong muốn. Trong cluster nhiều node đủ điều kiện phân bổ, có thể chờ trạng thái green:

```http
GET /_cluster/health/catalog?wait_for_status=green&timeout=10m
```

Với cluster một node hoặc topology không thể phân bổ replica, chờ green sẽ không thành công khi số replica lớn hơn 0. Khi đó, kiểm tra lý do shard chưa được phân bổ và đánh giá trạng thái theo cấu hình cluster; không coi việc timeout đơn thuần là bằng chứng dữ liệu bulk load bị lỗi.

### Bước 5: Xác minh sau nạp

Dùng các API kiểm tra để xác nhận số shard, trạng thái bản sao và khả năng tìm kiếm:

```http
GET /_cat/indices/catalog?v
GET /_cat/shards/catalog?v
GET /_cluster/health/catalog
GET /catalog/_count
GET /catalog/_search
```

So sánh số document với nguồn dữ liệu hoặc số item bulk thành công, đồng thời chạy một vài truy vấn đại diện cho ứng dụng. Nếu số lượng không khớp, kiểm tra lỗi từng item, document bị từ chối, ID trùng và logic ghi đè trước khi kết luận rằng refresh hoặc replica là nguyên nhân.

## 5. Chọn cấu hình theo loại workload

| Workload | Refresh interval | Replica | Lý do |
|---|---|---|---|
| Index phục vụ tìm kiếm tương tác cần dữ liệu mới nhanh | Ngắn, thường khoảng `1s` | Theo yêu cầu HA và tải đọc | Giảm độ trễ nhìn thấy dữ liệu |
| Import định kỳ, vẫn cần search trong lúc chạy | Dài hơn, ví dụ `30s` | Thường giữ theo chính sách sẵn sàng | Giảm refresh nhưng vẫn duy trì bản sao |
| Tạo index mới từ dữ liệu có thể tái tạo, search chỉ bắt đầu sau import | Có thể `-1` trong lúc nạp | Có thể tạm `0` nếu chấp nhận rủi ro | Dồn refresh và replica recovery về sau |
| Hệ thống production cần tính sẵn sàng liên tục | Điều chỉnh thận trọng theo SLA | Giữ số replica đáp ứng yêu cầu | Tránh khoảng thời gian mất dự phòng |

Không có một cấu hình tối ưu cho mọi cluster. Nếu thời gian bulk load giảm nhưng replica recovery sau đó kéo dài, tổng thời gian đến khi index sẵn sàng vẫn có thể không cải thiện nhiều. Cần đo cả thời gian nạp, thời gian phục hồi replica và thời điểm hệ thống đáp ứng lại SLA tìm kiếm.

Với hệ thống production, một lựa chọn ít rủi ro hơn có thể là tăng refresh interval trong một khoảng có kiểm soát nhưng giữ replica. Nếu có thể tạo index mới song song, một quy trình triển khai thường an toàn hơn là nạp vào index mới, xác minh dữ liệu và shard, rồi chuyển alias sang index mới. Việc chuyển alias cần được thiết kế theo luồng ghi của ứng dụng để tránh bỏ sót dữ liệu phát sinh trong lúc chuyển đổi.

## 6. Những lỗi vận hành thường gặp

- **Nhầm refresh với flush:** refresh làm thay đổi mới có thể được search; flush quản lý Lucene commit và translog. Gọi flush liên tục không phải cách thay thế cho cấu hình refresh hợp lý.
- **Giữ `refresh_interval: -1` sau khi import:** dữ liệu mới có thể tiếp tục chưa xuất hiện trong search. Đưa interval về giá trị vận hành và refresh khi cần.
- **Quên khôi phục replica:** index có thể vẫn hoạt động nhưng không có bản sao dự phòng. Đưa setting về chính sách replica và theo dõi recovery.
- **Giảm replica mà không đánh giá rủi ro:** node chứa primary gặp sự cố trong giai đoạn không có replica có thể làm shard ngừng phục vụ và gây mất dữ liệu nếu không thể khôi phục bản lưu.
- **Ép refresh quá thường xuyên:** nhiều lần refresh nhỏ làm tăng số segment và chi phí merge, có thể triệt tiêu lợi ích từ bulk indexing.
- **Chờ trạng thái green trong cluster không đủ node:** replica không thể nằm cùng node với primary của nó. Cần kiểm tra topology và lý do unassigned shard trước khi đánh giá kết quả.
- **Chỉ kiểm tra HTTP status của Bulk API:** response bulk có thể chứa item lỗi. Phải kiểm tra trường `errors` và kết quả từng item.

## 7. Bài thực hành

Tạo một index thử nghiệm và nạp một tập document đủ lớn để quan sát khác biệt. Thực hiện hai lượt với cùng mapping, cùng dữ liệu và điều kiện cluster tương đương:

1. Lượt A dùng refresh interval ngắn và một replica.
2. Lượt B dùng refresh interval dài hoặc `-1`; chỉ tạm đặt replica bằng 0 nếu môi trường thử nghiệm cho phép.
3. Ghi lại thời gian bulk load, số item lỗi, indexing throughput và tài nguyên cluster.
4. Khôi phục setting sau lượt B, đo thời gian replica recovery và thời điểm search trả về đầy đủ dữ liệu.
5. So sánh tổng thời gian từ lúc bắt đầu import đến lúc index sẵn sàng phục vụ ứng dụng.

Trả lời các câu hỏi:

- Document đã được ghi thành công nhưng chưa xuất hiện trong search thì bước nào còn chưa xảy ra?
- Khi chuyển refresh interval từ `1s` sang `30s`, độ trễ hiển thị và chi phí indexing thay đổi theo hướng nào?
- Đặt replica bằng 0 giúp giảm loại chi phí nào trong lúc bulk load? Công việc nào sẽ phát sinh khi đặt replica trở lại?
- Vì sao không thể dùng trạng thái green làm điều kiện duy nhất cho mọi cluster?
- Với dữ liệu quan trọng trong production, bạn cần chuẩn bị những gì trước khi tạm giảm replica?

## 8. Checklist trước khi kết thúc bulk load

- [ ] Đã xác nhận mapping, primary shard và dung lượng đĩa.
- [ ] Đã đánh giá thời gian có thể chấp nhận việc giảm hoặc tắt replica.
- [ ] Đã chọn refresh interval theo yêu cầu search trong thời gian nạp.
- [ ] Đã kiểm tra lỗi ở từng item của Bulk API.
- [ ] Đã khôi phục refresh interval và số replica theo chính sách vận hành.
- [ ] Đã refresh index nếu cần xác nhận dữ liệu xuất hiện ngay trong search.
- [ ] Đã theo dõi shard allocation và replica recovery.
- [ ] Đã đối chiếu số document và chạy truy vấn kiểm tra đại diện.

Refresh interval và replica là hai nút điều chỉnh hữu ích cho indexing ban đầu. Quyết định đúng cần cân bằng throughput, thời điểm dữ liệu có thể tìm kiếm, khả năng chịu lỗi và thời gian phục hồi sau khi nạp. Hãy đo toàn bộ quy trình trước khi áp dụng setting tạm thời cho workload production.

