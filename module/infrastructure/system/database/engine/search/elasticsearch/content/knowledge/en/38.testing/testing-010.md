# Đặt tiêu chí chấp nhận cho tính đúng đắn, chất lượng và hiệu năng

Một truy vấn Elasticsearch trả về HTTP 200 chưa đủ để kết luận tính năng tìm kiếm đã hoạt động đúng. Kết quả có thể thiếu document, xếp hạng không phù hợp, aggregation đếm sai phạm vi, dữ liệu cập nhật chưa hiển thị hoặc độ trễ tăng mạnh khi nhiều người dùng truy cập đồng thời. Một đợt kiểm thử chỉ ghi nhận request thành công sẽ bỏ sót phần lớn những vấn đề này.

Tiêu chí chấp nhận (acceptance criteria) mô tả bằng điều kiện có thể quan sát và đo lường để quyết định một tính năng Elasticsearch đã đạt yêu cầu hay chưa. Tiêu chí cần bao phủ ba mặt:

- **Tính đúng đắn:** hệ thống trả về đúng tập dữ liệu, trường, thứ tự, số liệu tổng hợp và trạng thái nhất quán theo hợp đồng đã xác định.
- **Chất lượng tìm kiếm:** kết quả phù hợp với ý định truy vấn, tài liệu hữu ích xuất hiện đủ sớm trong danh sách và hành vi tìm kiếm ổn định trên bộ truy vấn đại diện.
- **Hiệu năng:** hệ thống đáp ứng độ trễ, thông lượng và mức sử dụng tài nguyên đã cam kết trong một tải được mô tả rõ.

Các tiêu chí phải gắn với trường hợp sử dụng, dữ liệu kiểm thử, cấu hình cluster và cách đo. Một con số như “search phải nhanh” hoặc “kết quả phải chính xác” không thể làm điều kiện nghiệm thu vì không xác định được cách chứng minh.

## 1. Viết tiêu chí chấp nhận có thể kiểm chứng

Một tiêu chí tốt trả lời được: kiểm thử tính năng nào, trên dữ liệu nào, trong điều kiện nào, đo bằng chỉ số gì và ngưỡng đạt là bao nhiêu.

### 1.1. Cấu trúc của một tiêu chí

Có thể dùng cấu trúc sau:

| Thành phần | Nội dung cần mô tả |
|---|---|
| Đối tượng | API, index, alias, truy vấn hoặc luồng ingest được kiểm thử |
| Điều kiện đầu vào | Mapping, analyzer, dữ liệu, quyền và trạng thái cluster |
| Hành động | Request hoặc chuỗi thao tác cụ thể |
| Kết quả mong đợi | ID, field, thứ tự, aggregation hoặc trạng thái phải quan sát được |
| Phép đo | Assertion, metric, log hoặc báo cáo đánh giá |
| Ngưỡng | Giá trị tối thiểu/tối đa hoặc điều kiện chính xác |
| Môi trường | Phiên bản Elasticsearch, số node, shard, replica và tài nguyên |
| Phạm vi | Bộ dữ liệu, truy vấn, tải và thời gian chạy |
| Bằng chứng | Request, response, kết quả đo, phiên bản cấu hình và log liên quan |

Ví dụ, tiêu chí “tìm kiếm sản phẩm nhanh” chưa đủ rõ. Có thể viết thành:

> Với bộ dữ liệu kiểm thử gồm 2 triệu sản phẩm, index đã hoàn tất ingest và refresh, cụm có 3 data node theo cấu hình chuẩn của môi trường staging, khi chạy workload tìm kiếm hỗn hợp ở mức 100 request/giây trong 20 phút ổn định, p95 latency phải không vượt quá 250 ms, p99 không vượt quá 500 ms và tỷ lệ lỗi request dưới 0,1%.

Các con số trong ví dụ chỉ là ngưỡng minh họa. Khi đưa vào dự án, cần lấy yêu cầu sản phẩm, SLO hiện hành và baseline của hạ tầng làm căn cứ. Nếu không ghi rõ dataset, workload và cấu hình cluster, kết quả đo không thể so sánh đáng tin cậy.

### 1.2. Phân biệt yêu cầu, tiêu chí chấp nhận và bước kiểm thử

- **Yêu cầu:** người dùng có thể tìm sản phẩm theo tên và mã sản phẩm.
- **Tiêu chí chấp nhận:** tìm theo mã chính xác phải trả về đúng một sản phẩm; tìm theo tên phải trả về các sản phẩm liên quan theo bộ đánh giá relevance đã thống nhất.
- **Bước kiểm thử:** gửi truy vấn mã chính xác, kiểm tra ID và số hit; sau đó chạy bộ truy vấn tên và tính nDCG@10.

Yêu cầu diễn đạt mục tiêu. Tiêu chí chấp nhận xác định trạng thái đạt. Bước kiểm thử mô tả thao tác tạo bằng chứng cho trạng thái đó.

### 1.3. Đặt ngưỡng theo mức độ quan trọng

Không phải mọi API đều cần cùng ngưỡng. Truy vấn tra cứu mã đơn hàng có thể yêu cầu kết quả chính xác tuyệt đối; tìm kiếm toàn văn có thể chấp nhận thứ tự tương đối nếu các tài liệu phù hợp vẫn nằm trong top K; dashboard phân tích có thể chấp nhận số liệu gần đúng ở aggregation cardinality nếu yêu cầu nghiệp vụ cho phép.

Hãy phân loại:

- **Bắt buộc chính xác:** quyền truy cập, tenant isolation, định danh, trạng thái thanh toán, số lượng nghiệp vụ cần đối soát chính xác.
- **Được phép xấp xỉ:** xếp hạng tìm kiếm, vector ANN, cardinality aggregation hoặc thống kê ước lượng khi sản phẩm đã chấp thuận sai số.
- **Có giới hạn thời gian:** thời gian dữ liệu mới xuất hiện sau ingest, thời gian hoàn tất reindex, thời gian phục hồi sau node failure.
- **Có giới hạn tải:** latency, throughput, error rate và mức sử dụng tài nguyên trong workload đã mô tả.

Không áp dụng một ngưỡng chung cho các loại dữ liệu có hậu quả sai khác nhau. Một kết quả tìm kiếm gợi ý chưa tối ưu có mức ảnh hưởng khác với việc trả nhầm đơn hàng của tenant khác.

## 2. Chuẩn bị môi trường và dữ liệu kiểm thử

Một kết quả kiểm thử chỉ có ý nghĩa khi môi trường và dữ liệu đủ đại diện, có thể tái tạo.

### 2.1. Ghi lại cấu hình môi trường

Mỗi báo cáo kiểm thử nên ghi ít nhất:

- Phiên bản Elasticsearch và phiên bản client.
- Số node, vai trò node và cấu hình CPU, RAM, heap.
- Số primary shard, replica và cách phân bổ shard.
- Mapping, analyzer, normalizer, ingest pipeline và template.
- Alias hoặc data stream được truy vấn.
- Các setting ảnh hưởng đến search/indexing như refresh interval, query cache, thread pool và giới hạn truy vấn.
- Snapshot hoặc mã phiên bản bộ dữ liệu.
- Trạng thái cluster, shard allocation và tình trạng tải nền.

Không so sánh hai lần benchmark nếu một lần chạy trên cluster ba node, một lần trên một node; hoặc nếu số shard, replica, heap và dataset khác nhau mà không ghi nhận. Những khác biệt này có thể lớn hơn ảnh hưởng của thay đổi code đang được đánh giá.

### 2.2. Xây dựng bộ dữ liệu đại diện

Bộ dữ liệu cần có cả bản ghi phổ biến và các trường hợp biên. Với một hệ thống tìm kiếm sản phẩm, có thể gồm:

| Nhóm dữ liệu | Ví dụ cần có | Mục đích |
|---|---|---|
| Văn bản phổ biến | Tên sản phẩm thông dụng | Đánh giá truy vấn thường gặp |
| Văn bản hiếm | Tên ít xuất hiện, thuật ngữ chuyên ngành | Kiểm tra khả năng tìm đúng tài liệu |
| Dấu và Unicode | Tiếng Việt có dấu, không dấu, ký tự đặc biệt | Kiểm tra analyzer và chuẩn hóa |
| Định danh | SKU, mã đơn hàng, ID | Kiểm tra exact match |
| Trường thiếu | Không có mô tả, ảnh hoặc thuộc tính tùy chọn | Kiểm tra missing/null |
| Giá trị biên | Giá 0, số lớn, ngày sát ranh giới | Kiểm tra kiểu dữ liệu và range |
| Quan hệ lồng nhau | Danh sách biến thể hoặc thuộc tính | Kiểm tra nested query/aggregation |
| Nhiều tenant | Cùng tên hoặc mã ở tenant khác nhau | Kiểm tra lọc và cách ly dữ liệu |
| Dữ liệu trùng | Nhiều tài liệu có nội dung gần giống | Kiểm tra duplicate và ranking |
| Dữ liệu cập nhật | Một document thay đổi nhiều lần | Kiểm tra version và độ trễ hiển thị |

Không chỉ tạo dữ liệu ngẫu nhiên. Dataset phải phản ánh phân bố thực tế: độ dài văn bản, số lượng field, tỷ lệ giá trị thiếu, cardinality, độ lệch giữa các tenant và tần suất cập nhật. Dữ liệu sản xuất chỉ nên được dùng sau khi đã xử lý thông tin nhạy cảm và được phép theo chính sách của tổ chức.

### 2.3. Tạo bộ truy vấn chuẩn và nhãn liên quan

Để đánh giá chất lượng tìm kiếm, cần một tập truy vấn đại diện và một tập nhãn cho biết document nào phù hợp với từng truy vấn. Tập này thường được gọi là relevance judgments hoặc qrels.

Ví dụ:

| Query ID | Truy vấn | Document phù hợp | Mức liên quan |
|---|---|---|---:|
| Q01 | tai nghe bluetooth | P100, P105, P108 | 3, 2, 1 |
| Q02 | SKU-A100 | P100 | 3 |
| Q03 | điện thoại pin lâu | P210, P215 | 3, 2 |
| Q04 | áo khoác chống nước | P330, P331 | 3, 2 |
| Q05 | sản phẩm không tồn tại | Không có | 0 |

Có thể dùng thang điểm 0-3: 0 là không liên quan, 1 là liên quan yếu, 2 là phù hợp và 3 là rất phù hợp. Người gán nhãn cần có hướng dẫn thống nhất. Nếu nhiều người đánh giá, nên kiểm tra mức độ đồng thuận và xử lý các trường hợp bất đồng trước khi dùng qrels làm chuẩn nghiệm thu.

Không dùng chính thứ tự kết quả hiện tại của Elasticsearch để tự tạo nhãn chuẩn. Làm như vậy sẽ biến kết quả đang được kiểm thử thành đáp án của chính nó.

### 2.4. Quản lý fixture và khả năng tái tạo

Bộ dữ liệu, qrels, truy vấn, mapping và ngưỡng phải được quản lý phiên bản. Một báo cáo cần chỉ ra đúng phiên bản của từng thành phần. Khi dữ liệu chuẩn thay đổi, cần ghi lý do và đánh giá lại baseline; không âm thầm thay qrels để làm cho một lần chạy đạt.

Với kiểm thử tích hợp, tạo index riêng cho mỗi test run hoặc dùng tên index có mã run. Sau kiểm thử, xóa fixture theo vòng đời đã định. Tránh để test chạy trên index dùng chung với người dùng hoặc job khác.

## 3. Tiêu chí cho tính đúng đắn của dữ liệu và truy vấn

Tính đúng đắn phải được kiểm tra từ lúc dữ liệu được ghi vào index cho đến khi API trả kết quả.

### 3.1. Mapping và kiểu dữ liệu

Các tiêu chí nên bao gồm:

- Trường định danh được ánh xạ đúng kiểu, thường là **keyword** khi cần so khớp chính xác.
- Trường văn bản được ánh xạ **text** với analyzer đúng mục đích; multi-field được tạo khi cần cả full-text và exact filter/sort.
- Số tiền, số lượng và điểm số dùng kiểu số phù hợp; không để số thập phân nghiệp vụ bị chuyển thành kiểu không phù hợp.
- Ngày giờ có format rõ ràng và timezone được thống nhất.
- Trường nested được truy vấn bằng nested query khi cần giữ quan hệ giữa các thuộc tính trong cùng phần tử.
- Dynamic mapping không tự tạo kiểu sai khi dữ liệu đầu vào không đồng nhất.
- Trường bắt buộc và quy tắc reject/quarantine dữ liệu lỗi được xác định.

Có thể kiểm tra mapping:

~~~http
GET /products-v1/_mapping
~~~

Và kiểm tra khả năng tương thích kiểu trường trên nhiều index:

~~~http
POST /products-*/_field_caps?fields=product_id,name,name.keyword,price,created_at
~~~

Tiêu chí có thể là: mọi backing index mà alias đọc tới phải có kiểu tương thích cho các trường được sort, filter và aggregate. Nếu một index ánh xạ **price** thành keyword còn index khác ánh xạ thành double, truy vấn range hoặc aggregation có thể lỗi hoặc cho kết quả không đồng nhất.

### 3.2. Analyzer và chuẩn hóa văn bản

Analyzer quyết định văn bản được tách token và chuẩn hóa ra sao. Vì vậy, cần kiểm thử cả cấu hình analyzer lẫn kết quả truy vấn thực tế.

Ví dụ kiểm tra analyzer:

~~~http
POST /products-v1/_analyze
Content-Type: application/json

{
  "analyzer": "standard",
  "text": "Tai nghe Bluetooth chống ồn"
}
~~~

Tiêu chí có thể kiểm tra:

- Chuỗi đầu vào được tách thành token theo quy tắc đã chọn.
- Quy tắc lowercase, stemming, synonym hoặc stop words cho kết quả dự kiến.
- Chuỗi tiếng Việt có dấu và không dấu được xử lý theo yêu cầu sản phẩm.
- Tokenizer không làm mất mã định danh hoặc ký tự có ý nghĩa.
- Thay đổi analyzer không làm hỏng truy vấn đang được hỗ trợ.

Không mặc định rằng bỏ dấu tiếng Việt luôn đúng. Tìm kiếm không dấu có thể hữu ích nhưng cần thiết kế analyzer hoặc trường chuẩn hóa riêng, sau đó kiểm thử va chạm từ và mức độ phù hợp. Ví dụ, hai tên khác nhau có thể trở nên giống nhau sau khi bỏ dấu; tiêu chí phải xác định cách xếp hạng hoặc hiển thị trong trường hợp đó.

### 3.3. Kết quả truy vấn và điều kiện lọc

Với truy vấn có đáp án xác định, kiểm tra tập ID trả về, không chỉ kiểm tra số hit. Ví dụ:

~~~http
POST /products-v1/_search
Content-Type: application/json

{
  "track_total_hits": true,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "active": true } }
      ],
      "must": [
        { "term": { "sku": "SKU-A100" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Các assertion nên xác nhận:

1. Chỉ ID mong đợi xuất hiện.
2. Không có document thuộc tenant khác.
3. Các filter về trạng thái, thời gian và phân quyền được áp dụng.
4. Trường bắt buộc có mặt và có kiểu/giá trị đúng.
5. Tổng số hit đúng nếu yêu cầu đếm chính xác.
6. Thứ tự ổn định khi sort theo khóa đã xác định.

Nếu dùng **track_total_hits** với giới hạn mặc định hoặc một ngưỡng số lượng, response có thể chỉ cho biết tổng hit là ít nhất một giá trị. Khi cần so sánh chính xác tổng số, bật đếm chính xác trong test hoặc kiểm tra quan hệ của total hits; không diễn giải giá trị lower bound thành tổng tuyệt đối.

### 3.4. Pagination và tính ổn định của kết quả

Kiểm thử pagination cần đảm bảo không bỏ sót hoặc lặp document giữa các trang. Với offset pagination, kiểm tra các trang trong phạm vi hỗ trợ và giới hạn **index.max_result_window**. Với tập dữ liệu lớn, ưu tiên PIT kết hợp **search_after**.

Tiêu chí ví dụ:

- Hợp của ID ở mọi trang bằng đúng tập ID kỳ vọng.
- Không có ID xuất hiện lặp giữa các trang.
- Sort có tie-breaker ổn định khi nhiều document có cùng giá trị sort.
- PIT được đóng khi hoàn tất và không bị giữ lâu hơn thời hạn cần thiết.
- Nếu PIT hết hạn, ứng dụng trả lỗi có thể xử lý và khởi tạo lại phiên phân trang theo hợp đồng API.

Không kiểm thử phân trang chỉ bằng cách kiểm tra trang đầu. Lỗi sort hoặc tie-breaker thường chỉ xuất hiện khi nhiều document có cùng giá trị hoặc khi dữ liệu thay đổi trong lúc client đang lật trang.

### 3.5. Aggregation và thống kê

Aggregation cần được kiểm tra bằng tập dữ liệu nhỏ có thể tính đáp án độc lập. Ví dụ, tổng số sản phẩm theo trạng thái, tổng doanh thu theo ngày hoặc số sản phẩm theo danh mục.

~~~http
POST /products-v1/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": { "tenant_id": "tenant-a" }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category.keyword",
        "size": 20
      }
    },
    "average_price": {
      "avg": {
        "field": "price"
      }
    }
  }
}
~~~

Kiểm tra:

- Bucket có đúng key và document count không.
- Tổng hoặc trung bình có đúng với cách tính độc lập không.
- Filter của aggregation có cùng phạm vi với nghiệp vụ không.
- Pipeline aggregation có xử lý đúng bucket thiếu và giá trị null không.
- Kết quả có bị giới hạn bởi size hoặc số bucket không.

Một số aggregation có tính xấp xỉ hoặc phân phối tính toán giữa shard. Ví dụ, **cardinality** ước lượng số giá trị duy nhất; **terms** trên nhiều shard có thể có sai số bucket. Nếu tiêu chí yêu cầu số chính xác, phải chọn phương pháp phù hợp hoặc đặt giới hạn sai số được chấp thuận. Với composite aggregation, kiểm tra pagination qua toàn bộ bucket bằng **after_key**, tránh chỉ xác minh trang đầu.

### 3.6. Ingest, cập nhật và xóa

Kiểm thử luồng ghi cần xác nhận:

- Document hợp lệ được index vào đúng index hoặc alias.
- Document không hợp lệ bị từ chối hoặc chuyển sang luồng xử lý lỗi theo hợp đồng.
- Retry cùng sự kiện không tạo bản ghi trùng.
- Sự kiện cũ không ghi đè phiên bản mới nếu hệ thống dùng external versioning.
- Bulk response được kiểm tra từng item; HTTP 200 không đồng nghĩa mọi item thành công.
- Cập nhật và xóa có thể quan sát được trong khoảng thời gian nhất quán đã cam kết.
- Tombstone hoặc chính sách xóa không làm dữ liệu cũ sống lại khi sự kiện được replay.

Elasticsearch là near-real-time. Nếu kiểm thử cần chờ document xuất hiện trong search ngay sau khi index, có thể dùng **refresh=wait_for** trong test hoặc chờ theo điều kiện có timeout. Tránh ép refresh sau từng document trong benchmark vì sẽ làm sai lệch hiệu năng so với vận hành bình thường.

## 4. Tiêu chí chất lượng và độ phù hợp của kết quả tìm kiếm

Một kết quả đúng về mặt cú pháp vẫn có thể không hữu ích với người dùng. Đánh giá relevance cần dùng truy vấn đại diện, nhãn liên quan và chỉ số xếp hạng.

### 4.1. Chọn chỉ số phù hợp

| Chỉ số | Ý nghĩa | Phù hợp khi |
|---|---|---|
| Precision@K | Tỷ lệ kết quả trong top K được gán là liên quan | Muốn hạn chế kết quả không phù hợp |
| Recall@K | Tỷ lệ tài liệu liên quan được tìm thấy trong top K | Muốn tránh bỏ sót tài liệu |
| MRR | Nghịch đảo thứ hạng của kết quả liên quan đầu tiên, lấy trung bình | Người dùng thường chọn kết quả đầu tiên phù hợp |
| nDCG@K | Đánh giá thứ hạng có xét mức độ liên quan theo thang điểm | Có nhiều mức relevance và thứ tự quan trọng |
| Zero-result rate | Tỷ lệ truy vấn không trả kết quả | Theo dõi truy vấn không có hit |
| Query success rate | Tỷ lệ truy vấn có ít nhất một kết quả đáp ứng tiêu chí | Theo dõi khả năng đáp ứng nhu cầu cơ bản |

Precision@K:

\[
Precision@K = \frac{\text{số kết quả liên quan trong top K}}{K}
\]

Recall@K:

\[
Recall@K = \frac{\text{số tài liệu liên quan trong top K}}{\text{tổng tài liệu liên quan}}
\]

MRR:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

Trong đó, \(rank_q\) là vị trí của kết quả liên quan đầu tiên cho truy vấn \(q\). Nếu không có kết quả phù hợp, đóng góp của truy vấn đó bằng 0.

nDCG@K hữu ích khi nhãn relevance có nhiều cấp. Nó so sánh discounted cumulative gain của thứ tự thực tế với thứ tự lý tưởng; tài liệu rất phù hợp xuất hiện sớm sẽ đóng góp nhiều điểm hơn tài liệu chỉ liên quan yếu.

Không chọn một chỉ số duy nhất cho mọi sản phẩm. Một trang tìm kiếm thương mại có thể quan tâm cả Precision@10 và Recall@50; hệ thống tra cứu hỗ trợ nhân viên có thể ưu tiên Recall@20; tính năng gợi ý nhanh có thể ưu tiên MRR.

### 4.2. Đặt ngưỡng relevance

Ví dụ tiêu chí cho một sản phẩm tìm kiếm:

- nDCG@10 trên bộ truy vấn chuẩn không thấp hơn 0,82.
- Recall@50 không thấp hơn 0,93.
- MRR không giảm quá 2% so với baseline đã duyệt.
- Zero-result rate trên truy vấn có đáp án không vượt quá 1%.
- Các truy vấn mã định danh chính xác luôn trả đúng document trong top 1.

Các ngưỡng trên chỉ là ví dụ. Cần phân nhóm truy vấn theo intent và đặt ngưỡng theo nhóm. Không nên để một nhóm truy vấn phổ biến che khuất nhóm truy vấn hiếm nhưng có ý nghĩa nghiệp vụ lớn.

### 4.3. Kiểm tra thay đổi ranking

Khi thay đổi analyzer, synonym, boost, function score hoặc script score, cần chạy cùng bộ truy vấn và qrels trước/sau thay đổi. Báo cáo nên thể hiện:

- Chỉ số tổng thể và theo từng nhóm intent.
- Những query có cải thiện lớn.
- Những query bị giảm điểm.
- Những document liên quan bị tụt khỏi top K.
- Tác động đến latency và CPU của truy vấn.

Không chấp nhận một thay đổi chỉ vì một vài truy vấn mẫu trông có vẻ tốt hơn. Cần đánh giá toàn bộ tập truy vấn chuẩn và kiểm tra các trường hợp hồi quy.

### 4.4. Kiểm thử vector và hybrid search

Với vector search, kết quả ANN có thể khác kết quả tìm kiếm exact vì thuật toán tìm kiếm láng giềng gần đúng tối ưu hiệu năng. Có thể tạo một tập truy vấn nhỏ, tính kết quả exact làm baseline rồi so sánh tập ANN bằng Recall@K.

Với hybrid search, đánh giá riêng:

1. Kết quả lexical.
2. Kết quả vector.
3. Kết quả kết hợp sau fusion hoặc reranking.

Tiêu chí phải đo chất lượng cuối cùng người dùng nhận được. Không kết luận hybrid tốt hơn chỉ vì số lượng hit tăng; kết quả mới có thể làm giảm precision hoặc đẩy tài liệu rất phù hợp xuống thấp.

## 5. Tiêu chí hiệu năng và khả năng mở rộng

Hiệu năng cần được đánh giá trong workload gần với cách hệ thống được sử dụng. Một truy vấn chạy đơn lẻ trên index nhỏ không đại diện cho hệ thống có nhiều shard, nhiều tenant và cập nhật liên tục.

### 5.1. Chỉ số cần đo

| Chỉ số | Cách hiểu | Vai trò trong nghiệm thu |
|---|---|---|
| Throughput | Số request hoàn thành mỗi giây | Xác nhận năng lực xử lý |
| p50 latency | Một nửa request nhanh hơn giá trị này | Thể hiện trải nghiệm điển hình |
| p95 latency | 95% request có latency thấp hơn hoặc bằng | Phát hiện đuôi độ trễ |
| p99 latency | 99% request có latency thấp hơn hoặc bằng | Theo dõi request rất chậm |
| Error rate | Tỷ lệ request lỗi hoặc timeout | Đo độ ổn định |
| Rejection rate | Tỷ lệ request bị từ chối do giới hạn hoặc quá tải | Phát hiện saturation |
| CPU và heap | Tài nguyên xử lý và bộ nhớ JVM | Xác định áp lực trên node |
| Disk I/O và merge | Tải đọc/ghi và công việc hợp nhất segment | Phát hiện nghẽn storage/indexing |
| Indexing lag | Độ trễ từ nguồn đến khi dữ liệu có thể tìm kiếm | Đánh giá freshness |
| Queue/rejected tasks | Hàng đợi và tác vụ bị từ chối | Phát hiện backpressure |

Không dùng trung bình latency làm chỉ số duy nhất. Một số request cực chậm có thể bị che khuất khi phần lớn request nhanh. p95 và p99 giúp thể hiện tail latency.

### 5.2. Mô tả workload

Một workload cần mô tả:

- Tỷ lệ truy vấn full-text, exact match, filter, aggregation, vector/hybrid search.
- Kích thước page và số hit trả về.
- Tỷ lệ đọc/ghi và kích thước Bulk batch.
- Số tenant và phân bố request giữa các tenant.
- Cardinality của field được aggregate.
- Mức concurrency hoặc request rate mục tiêu.
- Thời lượng warm-up, steady state và soak.
- Mô hình cache: cold cache hay warm cache.
- Tần suất refresh, rollover và các tác vụ nền.

Nếu workload thực tế có 70% full-text, 20% filter và 10% aggregation, một benchmark chỉ chạy exact match sẽ không thể đại diện cho tải sản phẩm.

### 5.3. Quy trình benchmark có thể tái tạo

Một lượt benchmark nên theo trình tự:

1. Tạo cluster với cấu hình đã ghi nhận.
2. Nạp đúng snapshot dataset và chờ indexing hoàn tất.
3. Chờ refresh, kiểm tra số lượng document và trạng thái shard.
4. Chạy warm-up để ổn định cache và JVM.
5. Chạy workload trong thời gian steady state đã định.
6. Thu latency percentile, throughput, error, CPU, heap, disk và rejection.
7. Chạy lặp lại đủ số lần để đánh giá độ biến động.
8. So sánh với baseline trên cùng điều kiện.
9. Lưu workload, cấu hình, kết quả và mã phiên bản.

Không trộn thời gian nạp dữ liệu với thời gian đo search nếu mục tiêu là đo latency truy vấn. Nếu cần đánh giá tải hỗn hợp, hãy định nghĩa riêng workload đọc/ghi đồng thời và báo cáo cả indexing throughput lẫn search latency.

### 5.4. Ngưỡng hiệu năng ví dụ

| Tiêu chí | Ngưỡng minh họa |
|---|---:|
| Search p95 | ≤ 250 ms |
| Search p99 | ≤ 500 ms |
| Throughput ổn định | ≥ 100 request/giây |
| Request error rate | < 0,1% |
| Rejection | 0 trong giai đoạn steady state |
| Heap sau warm-up | Không tăng liên tục qua các chu kỳ GC |
| Freshness | 99% cập nhật xuất hiện trong search trong 5 giây |
| Soak test | Không có xu hướng tăng latency hoặc heap không giới hạn |

Đây là ví dụ cho một hệ thống cụ thể, không phải chuẩn chung của Elasticsearch. Ngưỡng cần được xác định từ SLO, phần cứng, kích thước dữ liệu và mức độ quan trọng của tính năng.

### 5.5. Kiểm thử tải, stress và soak

- **Load test:** chạy tải dự kiến để xác nhận hệ thống đáp ứng SLO.
- **Stress test:** tăng tải vượt dự kiến để xác định điểm bão hòa và cách hệ thống suy giảm.
- **Spike test:** tăng tải đột ngột để kiểm tra khả năng hấp thụ burst.
- **Soak test:** duy trì tải lâu để phát hiện heap tăng dần, cache churn, merge backlog hoặc tài nguyên bị rò rỉ.

Khi stress test, cần xác định hành vi chấp nhận được: request có thể bị từ chối có kiểm soát, timeout trong giới hạn, client retry có backoff và cluster phục hồi sau khi tải giảm. Một cluster không bao giờ trả lỗi trong thử nghiệm ngắn nhưng mất khả năng phục hồi sau tải cao vẫn chưa đạt yêu cầu vận hành.

## 6. Tiêu chí độ bền, freshness và phục hồi

Tìm kiếm thường là bản chiếu của dữ liệu ở hệ thống nguồn. Vì vậy, tiêu chí chấp nhận cần xác định thời gian dữ liệu được cập nhật và cách xử lý lỗi.

### 6.1. Độ trễ hiển thị dữ liệu mới

Định nghĩa rõ các mốc:

- Thời điểm transaction nguồn commit.
- Thời điểm event được phát ra.
- Thời điểm consumer xử lý.
- Thời điểm Bulk item thành công.
- Thời điểm document xuất hiện trong search sau refresh.

Freshness có thể đo bằng:

\[
Freshness\ lag = t_{searchable} - t_{source\ commit}
\]

Ví dụ tiêu chí: 99% sự kiện tạo/cập nhật hợp lệ xuất hiện trong kết quả search trong vòng 5 giây ở tải bình thường; p99 freshness lag không vượt quá 15 giây trong workload cao đã định nghĩa.

Đo từ thời điểm nguồn commit giúp bao gồm toàn bộ pipeline. Nếu chỉ đo thời gian Bulk request, ta bỏ qua độ trễ queue, consumer và refresh.

### 6.2. Retry và xử lý lỗi từng phần

Kiểm thử các trường hợp:

- Bulk request timeout sau khi một phần item đã được xử lý.
- Một item lỗi mapping trong batch có nhiều item hợp lệ.
- Consumer xử lý lại cùng event sau restart.
- Event cũ đến sau event mới.
- Elasticsearch trả 429 do quá tải.
- Mất kết nối trong lúc client gửi request.

Tiêu chí cần xác nhận item lỗi được phân loại, retry có backoff, DLQ lưu được nguyên nhân, event lặp không tạo dữ liệu sai và event cũ không ghi đè phiên bản mới. Đừng chỉ kiểm tra HTTP status của Bulk request; phải kiểm tra kết quả từng item.

### 6.3. Partial results và timeout

Nếu search chạy trên nhiều shard, response có thể có shard lỗi hoặc timeout. Tiêu chí phải xác định endpoint nào được phép trả kết quả một phần và endpoint nào cần báo lỗi khi không đủ dữ liệu.

Ví dụ:

- Search gợi ý có thể trả kết quả một phần nếu response thể hiện rõ trạng thái partial.
- Báo cáo tài chính hoặc tra cứu cần tính đầy đủ có thể yêu cầu tất cả shard thành công.
- Khi timeout, ứng dụng phải trả trạng thái và thông báo phù hợp, không giả định một response thiếu shard là kết quả đầy đủ.

Kiểm thử bằng cách tạo điều kiện shard không khả dụng trong môi trường thử nghiệm hoặc mô phỏng lỗi ở tầng client. Xác minh cả response Elasticsearch và cách ứng dụng chuyển đổi trạng thái đó thành hợp đồng API.

### 6.4. Reindex và chuyển alias

Một thay đổi mapping hoặc analyzer có thể yêu cầu tạo index mới và reindex. Tiêu chí chấp nhận nên gồm:

- Số lượng document sau reindex phù hợp với nguồn và phạm vi.
- ID không bị mất hoặc nhân đôi trong alias đọc.
- Các truy vấn chuẩn vẫn đạt tiêu chí correctness và relevance.
- Freshness được duy trì trong giai đoạn đồng bộ delta.
- Chuyển alias có thể hoàn tất theo kế hoạch và có đường rollback.
- Index cũ chỉ được xóa sau khi xác minh trạng thái và chính sách lưu giữ.

Đừng chỉ nghiệm thu việc alias đã trỏ sang index mới. Cần kiểm tra dữ liệu, truy vấn và latency sau chuyển đổi.

## 7. Kiểm thử bảo vệ dữ liệu và phân quyền

Một kết quả search có thể đúng về nội dung nhưng sai về phạm vi truy cập. Đối với hệ thống nhiều tenant, kiểm thử cách ly dữ liệu là tiêu chí correctness bắt buộc.

Các trường hợp cần có:

- User của tenant A không thấy document của tenant B.
- Filter tenant được áp dụng trên search, aggregation, suggest và endpoint phụ.
- Alias hoặc index pattern không mở rộng quyền ngoài phạm vi được cấp.
- Truy vấn do người dùng cung cấp không thể bỏ qua điều kiện tenant.
- API key hoặc role chỉ có quyền đọc/ghi cần thiết.
- Trường nhạy cảm bị loại khỏi response theo hợp đồng field-level access.

Tiêu chí cách ly thường là tuyệt đối: số document trái quyền trong response phải bằng 0. Không được áp dụng tỷ lệ lỗi cho điều kiện này. Nên kiểm thử cả query trực tiếp và đường đi qua ứng dụng, vì ứng dụng có thể là nơi bổ sung tenant filter.

## 8. Xây dựng bộ test theo tầng

Không phải mọi tiêu chí đều cần chạy trên cluster đầy đủ. Chia test theo tầng giúp phản hồi nhanh và kiểm soát chi phí.

| Tầng kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Unit | Kiểm tra logic tạo query, mapping contract và chuẩn hóa đầu vào | DTO, query builder, tenant filter |
| Component | Kiểm tra serializer, ingest pipeline hoặc adapter | Document được chuyển thành JSON đúng |
| Integration | Kiểm tra hành vi thực tế với Elasticsearch | Mapping, analyzer, query, aggregation, pagination |
| System/E2E | Kiểm tra toàn luồng từ API hoặc nguồn dữ liệu đến kết quả | Ingest → refresh → search |
| Relevance evaluation | Đánh giá chất lượng ranking trên qrels | nDCG@10, Recall@50, MRR |
| Performance | Kiểm tra tải và tài nguyên | Load, stress, spike, soak |
| Resilience | Kiểm tra timeout, retry, shard failure và phục hồi | Bulk partial failure, node restart |

Unit test có thể mock client để kiểm tra query builder, nhưng không chứng minh analyzer hoặc scoring hoạt động như mong muốn. Những hành vi phụ thuộc Elasticsearch cần có integration test với phiên bản gần môi trường triển khai.

### 8.1. Tách test dữ liệu chính xác khỏi test relevance

Test correctness thường có đáp án xác định: ID A phải có, ID B phải vắng mặt, aggregation phải bằng 7. Test relevance có thể cho phép nhiều thứ tự hợp lý và dùng metric trên cả tập qrels. Trộn hai loại test sẽ khiến assertion quá cứng hoặc quá lỏng.

### 8.2. Tránh test không ổn định

Các nguyên nhân phổ biến:

- Test chạy song song trên cùng index.
- Không chờ refresh nhưng đã kiểm tra search.
- Sort không có tie-breaker.
- Dataset được tạo ngẫu nhiên nhưng không cố định seed.
- Dùng timestamp hiện tại khiến ranh giới thời gian thay đổi.
- Phụ thuộc vào scoring float chính xác tuyệt đối.
- Không dọn dữ liệu sau test.
- Cluster dùng chung bị job khác tạo tải.

Hãy cô lập index, dùng fixture có seed cố định, kiểm tra điều kiện refresh có timeout và so sánh score bằng tolerance hợp lý nếu điểm số là số thực. Với kết quả có thứ tự, ưu tiên kiểm tra thứ tự theo tiêu chí nghiệp vụ hoặc metric relevance thay vì so sánh điểm số float tuyệt đối.

## 9. Ví dụ bộ tiêu chí chấp nhận cho tìm kiếm sản phẩm

Giả sử ứng dụng có API tìm kiếm sản phẩm, dữ liệu được đồng bộ từ cơ sở dữ liệu sang Elasticsearch. Có thể xây một bộ tiêu chí như sau:

| ID | Nhóm | Tiêu chí | Cách xác minh |
|---|---|---|---|
| AC-01 | Correctness | SKU chính xác trả đúng một sản phẩm | So sánh ID và total hits |
| AC-02 | Correctness | Chỉ trả sản phẩm active thuộc tenant hiện tại | Assertion trên mọi hit |
| AC-03 | Correctness | Filter khoảng giá và thời gian đúng biên | Bộ fixture có giá trị sát ranh giới |
| AC-04 | Correctness | Aggregation theo category khớp kết quả tính độc lập | So sánh bucket và doc_count |
| AC-05 | Pagination | Không trùng hoặc thiếu ID qua các trang | Hợp ID trang so với tập chuẩn |
| AC-06 | Freshness | 99% cập nhật searchable trong 5 giây | Đo từ source commit đến search |
| AC-07 | Relevance | nDCG@10 đạt ngưỡng đã duyệt | Chạy qrels phiên bản cố định |
| AC-08 | Relevance | Recall@50 đạt ngưỡng đã duyệt | Chạy tập truy vấn chuẩn |
| AC-09 | Performance | p95/p99 đạt SLO ở tải mục tiêu | Load test workload chuẩn |
| AC-10 | Performance | Error rate và rejection dưới ngưỡng | Client metrics và node stats |
| AC-11 | Reliability | Bulk partial failure được phân loại và retry đúng | Fault injection |
| AC-12 | Isolation | Không có document trái tenant | Kiểm tra cả search và aggregation |

### 9.1. Ví dụ test case cụ thể

**AC-01 — SKU chính xác**

Given:

- Index có sản phẩm P100 với SKU-A100.
- Index có sản phẩm P200 với SKU-A200.
- Cả hai document đều thuộc tenant A và đang active.

When:

- Gửi truy vấn exact match cho SKU-A100.

Then:

- Chỉ P100 xuất hiện.
- Total hits bằng 1.
- Document có đúng tenant và trạng thái.
- Request không trả lỗi shard hoặc timeout.

**AC-05 — Pagination**

Given:

- Có 2.500 document trong phạm vi tenant A.
- Mỗi document có entity_id duy nhất.
- Sort theo entity_id và sử dụng PIT.

When:

- Đọc lần lượt các trang 500 document.

Then:

- Có đúng 2.500 ID duy nhất.
- Không có ID trùng giữa các trang.
- Tập ID bằng tập dữ liệu chuẩn.
- PIT được đóng sau khi đọc xong.

**AC-07 — Relevance**

Given:

- Bộ qrels có 100 truy vấn, mỗi truy vấn được gán nhãn relevance.
- Dataset, analyzer và cấu hình ranking đã được version hóa.

When:

- Chạy toàn bộ query set qua search API.

Then:

- Tính nDCG@10 cho từng truy vấn và trung bình theo tập.
- Kết quả trung bình đạt ngưỡng nghiệm thu.
- Không nhóm intent quan trọng nào giảm dưới ngưỡng riêng.
- Báo cáo liệt kê query có mức giảm lớn để review.

**AC-09 — Performance**

Given:

- Cluster và dataset đúng cấu hình benchmark.
- Workload gồm full-text, filter, exact match và aggregation theo tỷ lệ đã mô tả.
- Hệ thống đã warm-up.

When:

- Chạy tải mục tiêu trong thời gian steady state.

Then:

- p95 và p99 nằm trong SLO.
- Throughput đạt mục tiêu.
- Error/rejection nằm dưới ngưỡng.
- Heap, CPU, disk và queue không cho thấy xu hướng bão hòa kéo dài.

## 10. Đo lường và lưu bằng chứng

Một tiêu chí chỉ có thể nghiệm thu khi bằng chứng đủ để người khác lặp lại phép đo.

### 10.1. Bằng chứng cho correctness

Lưu:

- Request và response đã loại bỏ thông tin nhạy cảm.
- Tập ID mong đợi và ID thực tế.
- Mapping, analyzer và pipeline version.
- Số lượng nguồn, số lượng đích và checkpoint.
- Kết quả từng item trong Bulk khi kiểm thử ingest.
- Assertion thất bại, query ID và dữ liệu fixture liên quan.

### 10.2. Bằng chứng cho relevance

Lưu:

- Phiên bản query set và qrels.
- Phiên bản analyzer, synonym và ranking configuration.
- Metric tổng thể và metric theo nhóm intent.
- Bảng query có cải thiện hoặc suy giảm.
- Quy tắc xử lý query không có tài liệu liên quan.

### 10.3. Bằng chứng cho performance

Lưu:

- Workload script và seed.
- Cấu hình cluster và dataset.
- Warm-up, steady-state duration, concurrency và request rate.
- p50, p95, p99, throughput và error rate.
- CPU, heap, GC, disk I/O, indexing pressure, thread pool queue/rejections và shard distribution.
- Baseline, kết quả hiện tại và độ chênh lệch.

Nếu benchmark dùng Elasticsearch Rally, cần lưu track, challenge, pipeline, tham số và kết quả summary để lần chạy sau dùng cùng workload. Rally giúp chuẩn hóa benchmark, nhưng không tự quyết định SLO sản phẩm; nhóm dự án vẫn phải xác định ngưỡng chấp nhận.

### 10.4. Báo cáo kết quả

Có thể lưu báo cáo theo cấu trúc:

~~~json
{
  "run_id": "search-acceptance-2026-11-29-01",
  "environment": {
    "elasticsearch_version": "8.x",
    "cluster_nodes": 3,
    "dataset_version": "products-v4",
    "query_set_version": "product-search-qrels-v2"
  },
  "correctness": {
    "cases": 120,
    "passed": 120,
    "failed": 0
  },
  "relevance": {
    "ndcg_at_10": 0.86,
    "recall_at_50": 0.95,
    "mrr": 0.91
  },
  "performance": {
    "throughput_rps": 105,
    "p95_ms": 218,
    "p99_ms": 442,
    "error_rate": 0.0004
  },
  "decision": "PASS"
}
~~~

Các giá trị chỉ minh họa. Báo cáo thật phải kèm ngưỡng kỳ vọng, workload, thời gian đo và bằng chứng tương ứng. Không ghi PASS chỉ vì các chỉ số nhìn có vẻ tốt; quyết định phải được tính từ tiêu chí đã duyệt.

## 11. Quy trình nghiệm thu và xử lý khi không đạt

Một quy trình ngắn, có thể lặp lại:

~~~mermaid
flowchart TD
    A["Chốt yêu cầu và SLO"] --> B["Viết acceptance criteria"]
    B --> C["Version hóa dataset, qrels và workload"]
    C --> D["Chuẩn bị cluster và cấu hình"]
    D --> E["Chạy correctness và integration tests"]
    E --> F{"Correctness đạt?"}
    F -->|Không| G["Phân tích lỗi dữ liệu hoặc truy vấn"]
    G --> E
    F -->|Có| H["Chạy relevance evaluation"]
    H --> I{"Relevance đạt?"}
    I -->|Không| J["Review analyzer và ranking"]
    J --> H
    I -->|Có| K["Chạy load, stress và soak"]
    K --> L{"Performance đạt?"}
    L -->|Không| M["Phân tích query, shard và tài nguyên"]
    M --> K
    L -->|Có| N["Lưu bằng chứng và quyết định nghiệm thu"]
~~~

Khi một tiêu chí không đạt:

1. Ghi lại query, dataset, cấu hình và thời điểm tái hiện.
2. Phân loại lỗi: mapping, analyzer, query logic, relevance, freshness, cluster hoặc client.
3. Tái hiện trên môi trường cô lập.
4. Thay đổi một yếu tố mỗi lần khi phân tích nguyên nhân.
5. Chạy lại test bị ảnh hưởng và bộ regression liên quan.
6. Cập nhật baseline hoặc ngưỡng chỉ khi có quyết định được duyệt và có lý do rõ ràng.

Không hạ ngưỡng chỉ để làm cho build xanh. Nếu yêu cầu hoặc hạ tầng thay đổi, hãy cập nhật tiêu chí trước khi chạy nghiệm thu và lưu lịch sử thay đổi.

## 12. Checklist trước khi ký nghiệm thu

**Yêu cầu và dữ liệu**

- [ ] Mỗi yêu cầu quan trọng có tiêu chí đo lường được.
- [ ] Dataset, query set và qrels được version hóa.
- [ ] Có dữ liệu biên, dữ liệu trùng, missing/null và nhiều tenant.
- [ ] Mapping, analyzer, pipeline và alias được ghi nhận.

**Tính đúng đắn**

- [ ] ID, field, filter và sort đúng theo hợp đồng.
- [ ] Pagination không thiếu hoặc trùng document.
- [ ] Aggregation được đối chiếu với kết quả độc lập.
- [ ] Bulk item failure, retry, update và delete được kiểm tra.
- [ ] Freshness và partial-result behavior đạt yêu cầu.
- [ ] Tenant isolation không có sai lệch.

**Chất lượng tìm kiếm**

- [ ] Có qrels do người có thẩm quyền nghiệp vụ đánh giá.
- [ ] Chỉ số relevance phù hợp với intent.
- [ ] Có đánh giá hồi quy trước/sau thay đổi analyzer hoặc ranking.
- [ ] Vector/hybrid search có baseline và tiêu chí riêng.

**Hiệu năng và vận hành**

- [ ] Workload đại diện cho traffic thực tế.
- [ ] Cluster và dataset benchmark được cố định.
- [ ] Có warm-up, steady state và đủ lần chạy lặp.
- [ ] p95/p99, throughput, error và rejection đạt SLO.
- [ ] CPU, heap, GC, disk, queue và shard được ghi nhận.
- [ ] Stress/soak test có kết quả và giới hạn chấp nhận.

**Bằng chứng**

- [ ] Báo cáo lưu request, response và assertion.
- [ ] Có cấu hình, phiên bản dữ liệu và workload.
- [ ] Mọi tiêu chí thất bại có owner và hướng xử lý.
- [ ] Quyết định PASS/FAIL dựa trên ngưỡng đã duyệt.

Một tính năng Elasticsearch chỉ nên được nghiệm thu khi các điều kiện đúng dữ liệu, phù hợp kết quả và hiệu năng cùng đạt trên bộ kiểm thử đại diện. Tiêu chí rõ ràng giúp nhóm phát hiện hồi quy sớm, so sánh các lần triển khai công bằng và giải thích quyết định nghiệm thu bằng bằng chứng có thể tái tạo.

