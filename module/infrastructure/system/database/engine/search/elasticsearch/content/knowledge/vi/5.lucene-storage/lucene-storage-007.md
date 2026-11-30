# BKD tree trong trường số và dữ liệu không gian của Elasticsearch

Khi tìm những sản phẩm có giá trong khoảng 10–20 triệu đồng hoặc những điểm giao hàng nằm trong bán kính 3 km, Elasticsearch cần nhanh chóng loại bỏ phần lớn document không phù hợp. Tìm trên mọi document rồi so sánh từng giá trị sẽ tốn thời gian. Ở tầng lưu trữ bên dưới Elasticsearch, **Apache Lucene** dùng cấu trúc **BKD tree (Block K-D Tree)** để lập chỉ mục nhiều loại dữ liệu số và không gian, hỗ trợ truy vấn theo khoảng và vùng hiệu quả.

Bài học thuộc chương **Lucene và lưu trữ** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module bao quát lập chỉ mục, full-text search, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, vận hành shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch. Trọng tâm bài này là **BKD tree cho trường số và dữ liệu không gian**: nó chứa gì, truy vấn đi qua nó ra sao, và khác gì so với inverted index, `doc_values` hay shard trong cluster.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý tưởng phân chia không gian của k-d tree và cách Lucene dùng **các khối lá** trong BKD tree.
2. Mô tả cách trường số, ngày, `geo_point` và `geo_shape` có thể được lập chỉ mục để lọc khoảng/vùng.
3. Diễn giải cách truy vấn dùng **giới hạn min/max của ô** để loại trừ hoặc chấp nhận nhánh trước khi kiểm tra từng giá trị.
4. Phân biệt **point index/BKD**, **inverted index**, **doc values** và **_source**.
5. Thực hiện `range`, `geo_bounding_box`, `geo_distance` và `geo_shape` bằng Query DSL.
6. Nhận biết các giới hạn về độ chọn lọc, nhiều chiều, trường đa giá trị, độ chính xác tọa độ và tác động của việc merge segment.

## 2. BKD tree giải quyết vấn đề gì?

Giả sử có hàng triệu document sản phẩm với trường `price_vnd`:

```json
{
  "name": "Máy ảnh du lịch",
  "price_vnd": 12500000,
  "created_at": "2026-11-29T08:00:00Z",
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

Ứng dụng cần trả lời hai câu hỏi:

- **Truy vấn một chiều:** `10000000 <= price_vnd < 15000000`.
- **Truy vấn không gian:** điểm `location` có nằm trong hộp tọa độ hoặc một vùng bán kính quanh vị trí tìm kiếm hay không?

Một **B-tree** trong cơ sở dữ liệu quan hệ thường được liên tưởng đến truy vấn khoảng trên khóa có thứ tự. Lucene dùng một cấu trúc khác cho các *indexed points*: **BKD tree**, thích hợp với điểm có một hay nhiều chiều; ví dụ một số nguyên là điểm một chiều, cặp vĩ độ/kinh độ là điểm hai chiều. Cây phân chia miền giá trị để truy vấn có thể bỏ qua nhiều vùng không giao với điều kiện.

BKD là cách tổ chức **giá trị được lập chỉ mục**, không phải một loại Elasticsearch index độc lập mà người dùng cần tự tạo bằng lệnh. Khi mapping một số kiểu trường phù hợp, Lucene xây dựng cấu trúc này bên dưới.

## 3. Từ k-d tree tới Block K-D Tree

### 3.1. Ý tưởng của k-d tree

**k-d tree** (*k-dimensional tree*) là cấu trúc phân chia không gian theo nhiều chiều. Mỗi cấp chọn một chiều và ranh giới để tách các điểm sang những vùng nhỏ hơn. Với điểm hai chiều, ta có thể chia theo kinh độ ở một cấp, theo vĩ độ ở cấp kế tiếp; những cấp tiếp theo tiếp tục phân chia không gian.

Ví dụ giả lập tập điểm địa lý theo hai trục:

```text
                 Vĩ độ (lat)
                      ^
         10.90        |       Vùng B
                      |  •       •
         10.82  ------+--------------  đường chia theo lat
                      |  •       |
         10.75        |  •       |   •
                      +----------+------------> Kinh độ (lon)
                         106.70  106.80
                            đường chia theo lon
```

Cách minh họa trên chỉ biểu đạt **phân vùng không gian**, không phải hình dáng nội bộ chính xác của một file Lucene. Tại mỗi vùng, có thể theo dõi khoảng min/max của các chiều; chính những giới hạn này giúp cắt bỏ nhánh không liên quan.

### 3.2. Chữ “Block” trong BKD

BKD (*Block K-D Tree*) tổ chức dữ liệu thành một cây phân chia và các **khối lá** (*leaf blocks*) chứa nhiều giá trị điểm cùng ID của document tương ứng, thay vì đặt một điểm riêng lẻ vào mỗi node. Các khối lá được tổ chức để đọc và nén hiệu quả trên đĩa; Lucene có thể dùng các kỹ thuật như chia sẻ tiền tố byte cho giá trị được mã hóa.

Ở mức khái niệm:

```text
                     Root: miền toàn bộ giá trị
                              |
                    chia theo một chiều
                         /        \
                  Ô trái            Ô phải
                   / \                / \
                ...   ...          ...   ...
                 |      |            |     |
                [leaf] [leaf]       [leaf][leaf]
                 |      |            |     |
              point   point        point  point
              values  values       values values
              + docIDs
```

Điểm cần nhớ:

- **Cấu trúc dữ liệu có thể nhiều chiều**, nhưng không có nghĩa Lucene lưu một cây địa lý duy nhất cho toàn cluster.
- **Giá trị trong lá được mã hóa** thành chuỗi byte phù hợp với so sánh và thứ tự trên từng chiều.
- **BKD được xây dựng trong Lucene segment**. Mỗi shard copy chứa các segment của chính nó, nên không có một BKD tree toàn cục kéo qua tất cả primary/replica.
- Cách chia node, kích thước block, nén, ghi file là chi tiết triển khai của phiên bản Lucene và có thể thay đổi; không nên dựa vào giả định “mỗi node chứa đúng một điểm”.

### 3.3. Một chiều, hai chiều và nhiều chiều

| Trường | Điểm được lập chỉ mục (mô hình khái niệm) | Mục đích |
|---|---|---|
| `price_vnd: long` | `[12500000]` — một chiều | So sánh bằng, lớn hơn/nhỏ hơn, range |
| `created_at: date` | Giá trị thời gian số — một chiều | Lọc theo khoảng thời gian |
| `location: geo_point` | `[latitude, longitude]` — hai chiều | Hộp tọa độ, khoảng cách, lọc vị trí |
| `service_area: geo_shape` | Biểu diễn hình học thành các thành phần không gian để lập chỉ mục | Quan hệ không gian với điểm, đường, đa giác |

Với `geo_shape` trong Elasticsearch hiện đại, hình học có thể được chia thành lưới tam giác (*tessellation*) và mã hóa cho lập chỉ mục không gian dựa trên BKD. Chi tiết số chiều và cách mã hóa nội bộ thuộc triển khai Lucene/Elasticsearch từng phiên bản; ứng dụng làm việc ở tầng `geo_shape` và quan hệ hình học, không cần tự cung cấp các tam giác.

## 4. Cơ chế tìm kiếm: loại bỏ vùng trước khi kiểm tra điểm

Giả sử trường `price_vnd` được lập chỉ mục như một tập giá trị từ 100.000 đến 50.000.000. Query chỉ cần khoảng `[10.000.000, 15.000.000)`. Mỗi ô trong cây có miền min/max. Trình duyệt cây (*visitor*) có thể so sánh miền ô với miền query:

| Tình huống | Ví dụ miền giá trị của ô | Hành vi về mặt logic |
|---|---|---|
| **Nằm ngoài** query | `[100000, 9000000]` | Bỏ qua cả nhánh, không đọc từng điểm |
| **Nằm hoàn toàn trong** query | `[11000000, 13000000]` | Có thể chấp nhận các doc ID thuộc ô theo cơ chế truy vấn |
| **Giao một phần** query | `[13000000, 17000000]` | Duyệt tiếp; ở khối lá kiểm tra giá trị cụ thể |

Pseudocode **minh họa tư duy**, không phải API nội bộ cố định:

```text
visit(cell, query):
    if cell không giao với query:
        return                  # loại trừ cả nhánh

    if cell nằm trọn trong query:
        collectMatchingDocIds(cell)
        return

    if cell là leaf:
        for each (packedPoint, docId) in cell:
            if pointWithinQuery(packedPoint, query):
                collect(docId)
        return

    visit(cell.left, query)
    visit(cell.right, query)
```

Với dữ liệu hai chiều, giao nhau được xét trên **tất cả các chiều**. Ví dụ query bounding box yêu cầu vừa đúng khoảng kinh độ vừa đúng khoảng vĩ độ. Nếu miền của ô đã nằm hoàn toàn ngoài box theo **một chiều**, toàn bộ ô có thể được bỏ qua.

**Vì sao nhanh?** Khi query chọn một vùng nhỏ và dữ liệu phân bố thuận lợi, nhiều nhánh bị cắt bỏ mà không cần giải mã từng giá trị. Tuy nhiên, không có cam kết rằng mọi range/geo query đều chạy trong `O(log N)`. Truy vấn bao phủ phần lớn dữ liệu, phân bố xấu, nhiều giá trị trùng nhau, hoặc quá nhiều kết quả cần thu thập vẫn có thể tốn tài nguyên.

### 4.1. Một document có nhiều point value thì sao?

Một trường số có thể nhận mảng, chẳng hạn:

```json
{
  "discount_prices": [9900000, 11500000, 17000000]
}
```

Các giá trị có thể được lập chỉ mục như nhiều point gắn với **cùng một document ID**. Range query cần khớp ít nhất **một giá trị** tương thích; kết quả hiển thị là document chứ không phải một dòng cho mỗi point. Điều này quan trọng khi diễn giải filter trên mảng số hoặc danh sách tọa độ. Với các thuộc tính thuộc nhiều object khác nhau và cần giữ quan hệ theo từng object, nên tìm hiểu kiểu `nested` thay vì tin rằng các filter trên các mảng song song luôn ghép đúng phần tử.

## 5. BKD nằm ở đâu trong hệ thống lưu trữ Lucene?

Elasticsearch có các tầng phân phối và lưu trữ khác nhau:

```text
Elasticsearch index
     |
     +-- Primary shard 0 ----- Lucene index (nhiều segment)
     |                            |
     |                            +-- Segment A
     |                            |    +-- BKD point index: price_vnd, location...
     |                            |    +-- Inverted index: name, description...
     |                            |    +-- Doc values: price_vnd, category...
     |                            |    +-- Stored fields / _source
     |                            |
     |                            +-- Segment B (các cấu trúc tương ứng)
     |
     +-- Primary shard 1 ----- Lucene index (các segment riêng)
     |
     +-- Replica copies ----- Lưu trữ và cấu trúc chỉ mục tương ứng
```

**Shard routing** quyết định document được đưa vào shard group nào. **BKD tree** tổ chức giá trị *bên trong Lucene segment* nhằm tăng hiệu quả truy vấn. Chúng giải quyết hai vấn đề khác nhau; BKD không thay thế cơ chế shard routing hay replication.

### 5.1. So sánh các cấu trúc

| Cấu trúc | Tối ưu cho việc gì? | Ví dụ |
|---|---|---|
| **BKD / indexed points** | Lọc theo khoảng số, miền tọa độ, quan hệ hình học được hỗ trợ | `price_vnd >= 10000000`, `geo_bounding_box` |
| **Inverted index** | Tra từ/term đến tập document chứa nó | `match` trên `description`, `term` trên `category` |
| **Doc values** | Đọc giá trị theo document theo hướng cột; sort, aggregation, script ở các kiểu trường hỗ trợ | Sort `price_vnd`, `avg`, `terms` aggregation |
| **Stored fields / `_source`** | Trả về nội dung document hoặc trường lưu trữ | Hiển thị tên, giá, vị trí cho ứng dụng |
| **Translog** | Ghi lại thao tác phục vụ khôi phục sau sự cố | Phục hồi thay đổi gần đây trước khi commit |

Cùng một trường số có thể có **BKD để tìm**, **doc values để sort/aggregate** và giá trị trong **_source để trả về**. Điều này không phải ba bản Elasticsearch document riêng biệt, mà là nhiều cách biểu diễn phục vụ các thao tác khác nhau.

### 5.2. Segment, refresh và merge

Lucene segment phần lớn là cấu trúc **bất biến** sau khi được ghi. Document mới và thay đổi được đưa vào những segment mới theo vòng đời indexing/refresh; những lần update có thể đánh dấu document cũ đã bị xóa theo cơ chế Lucene và đưa phiên bản mới vào phần dữ liệu mới. Sau đó **segment merge** có thể hợp nhất các segment và xây dựng lại cấu trúc point index tương ứng cho segment mới.

Hệ quả:

- BKD không phải một cây toàn cục được sửa từng node trực tiếp cho mọi write.
- Một lần search trên shard có thể cần xét point index từ **nhiều segment**, sau đó kết hợp các document phù hợp.
- Tốc độ lập chỉ mục, tần suất refresh và merge ảnh hưởng đến CPU, I/O, dung lượng và latency, nhưng chúng không làm thay đổi ngữ nghĩa cơ bản của range query.
- Replica lưu các cấu trúc Lucene của mình để phục vụ tìm kiếm; bố cục segment ở các shard copy không cần giống byte-for-byte mọi lúc để kết quả logic tương thích.

## 6. Dữ liệu số: range query và indexed points

Khi mapping một trường như `integer`, `long`, `float` hoặc `double` với khả năng index được bật, Elasticsearch có thể dùng point index của Lucene cho truy vấn theo giá trị/khoảng. Các dạng ngày như `date` cũng có thể được chuẩn hóa thành giá trị thời gian để so sánh phạm vi.

Truy vấn cơ bản:

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lt": 15000000
      }
    }
  }
}
```

Trong đó `gte` là lớn hơn hoặc bằng, `lt` là nhỏ hơn nghiêm ngặt. Điều kiện được hiểu theo **giá trị đã được parse theo mapping**, không phải so sánh chuỗi ký tự như `"100" < "20"`.

### 6.1. Kiểu dữ liệu và độ chính xác

- Với **số tiền VND nguyên**, `long` là lựa chọn dễ hiểu khi không cần phần thập phân. Nếu cần số thập phân cố định, cân nhắc `scaled_float` và xác định hệ số scale, hoặc lưu đơn vị nhỏ nhất dưới dạng số nguyên.
- Với **float/double**, lưu ý biểu diễn dấu phẩy động; điều kiện bằng tuyệt đối và ranh giới range cần phản ánh cách dữ liệu được đo và làm tròn.
- Với **date**, kiểm tra cách parse timezone và định dạng. Ví dụ `2026-11-29T08:00:00Z` có hậu tố `Z` thể hiện UTC; truy vấn theo “ngày địa phương” phải xác định ranh giới theo múi giờ mong muốn.
- Với các trường nhiều giá trị, query range khớp khi **ít nhất một** giá trị thỏa điều kiện. Hai điều kiện range tách rời có thể được thỏa bởi hai phần tử khác nhau nếu mô hình dữ liệu không được thiết kế cẩn thận.

### 6.2. Điều gì xảy ra khi `index: false`?

Nếu tắt `index`, trường không có point index như thông thường. Một số kiểu trường số/ngày vẫn có thể hỗ trợ truy vấn thông qua **doc values** khi bật `doc_values`, nhưng truy vấn này có thể chậm hơn đáng kể so với dùng cấu trúc BKD. Điều này tùy kiểu mapping và phiên bản; không nên mặc nhiên cho rằng mọi trường `index: false` đều truy vấn nhanh như khi có BKD.

Ngược lại, `doc_values: false` có thể làm mất khả năng sort/aggregation thông thường nhưng không nhất thiết làm mất khả năng lọc range khi `index: true`. Đây là lý do phải thiết kế mapping dựa trên **cách trường sẽ được sử dụng**.

## 7. Dữ liệu không gian: `geo_point` và `geo_shape`

Một tọa độ có nhiều chiều hơn giá tiền. Elasticsearch cung cấp kiểu trường không gian để ứng dụng làm việc với các phép quan hệ địa lý ở mức Query DSL mà không phải quản lý cấu trúc BKD trực tiếp.

### 7.1. `geo_point`: một hoặc nhiều vị trí

`geo_point` biểu diễn vị trí địa lý bằng **latitude** (vĩ độ) và **longitude** (kinh độ). Có nhiều định dạng đầu vào:

```json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
```

hoặc dạng mảng GeoJSON-like:

```json
{
  "location": [106.7009, 10.7769]
}
```

**Chú ý thứ tự:** object dùng tên khóa `lat`/`lon` nên rõ nghĩa, còn mảng vị trí Elasticsearch chấp nhận **[lon, lat]**. Nhầm hai thứ tự có thể dẫn tới vị trí sai hoặc giá trị ngoài miền hợp lệ.

Trong phép lọc không gian, Lucene có thể dùng dữ liệu hai chiều được mã hóa và lưu trong cấu trúc point/BKD để loại những vùng không liên quan. Nhưng **khoảng cách trên Trái Đất không đơn giản bằng khoảng cách Euclid giữa hai số kinh/vĩ độ**. Elasticsearch cần xử lý phép đo địa lý và các trường hợp đặc biệt như kinh tuyến 180°, vĩ độ cao, ranh giới vùng.

### 7.2. `geo_shape`: đường, vùng và đa giác

`geo_shape` biểu diễn nhiều dạng hình học như `point`, `linestring`, `polygon`, `multipolygon`. Đối với hình phức tạp, Elasticsearch hiện đại có thể phân rã hình thành tam giác để lập chỉ mục bằng cơ chế BKD; lúc query, nó kiểm tra **quan hệ hình học** giữa dữ liệu đã lập chỉ mục và hình query.

Những quan hệ thường gặp:

| Quan hệ | Câu hỏi |
|---|---|
| `intersects` | Hình được lập chỉ mục có giao hình truy vấn không? |
| `within` | Hình được lập chỉ mục có nằm trong hình truy vấn không? |
| `contains` | Hình được lập chỉ mục có bao chứa hình truy vấn không? |
| `disjoint` | Hai hình có không giao nhau không? |

Nhiều người nhầm rằng `geo_shape` chỉ được xử lý bằng một bounding box. **Bounding box là mô hình hữu ích để hiểu bước loại trừ nhanh**, nhưng truy vấn hình học còn cần áp dụng các quy tắc chính xác cho đường biên, điểm nằm trong đa giác, giao cắt và quan hệ yêu cầu. Tùy query/implementation, quá trình có thể tốn hơn lọc một khoảng số.

## 8. Tạo bộ dữ liệu thực hành

Ví dụ sử dụng cửa hàng giả lập với giá hàng hóa, vị trí cửa hàng và vùng giao hàng. Các tọa độ chỉ phục vụ minh họa kỹ thuật, không đại diện cho cửa hàng thật. Có thể chạy trong **Kibana Dev Tools** của một cluster Elasticsearch thử nghiệm. Để làm lại từ đầu, dùng index riêng `bkd_demo`; nếu index đã tồn tại, hãy kiểm tra trước thay vì ghi đè dữ liệu không mong muốn.

### 8.1. Tạo index và mapping

```http
PUT /bkd_demo
{
  "mappings": {
    "properties": {
      "shop_name": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "rating": { "type": "double" },
      "created_at": { "type": "date" },
      "location": { "type": "geo_point" },
      "delivery_area": { "type": "geo_shape" }
    }
  }
}
```

**Giải thích:** `price_vnd` dùng truy vấn khoảng giá, `created_at` dùng khoảng thời gian, `location` dùng tìm điểm gần hoặc trong hộp tọa độ, `delivery_area` dùng quan hệ giữa vùng giao hàng và hình được hỏi. `shop_name` là `keyword` phục vụ định danh/hiển thị mà không cần tìm kiếm toàn văn trong bài này.

### 8.2. Thêm document mẫu

```http
PUT /bkd_demo/_doc/shop-1
{
  "shop_name": "Cua-hang-A",
  "price_vnd": 12500000,
  "rating": 4.6,
  "created_at": "2026-11-20T08:00:00Z",
  "location": { "lat": 10.7769, "lon": 106.7009 },
  "delivery_area": {
    "type": "polygon",
    "coordinates": [[
      [106.65, 10.73],
      [106.75, 10.73],
      [106.75, 10.83],
      [106.65, 10.83],
      [106.65, 10.73]
    ]]
  }
}

PUT /bkd_demo/_doc/shop-2
{
  "shop_name": "Cua-hang-B",
  "price_vnd": 19500000,
  "rating": 4.8,
  "created_at": "2026-11-25T08:00:00Z",
  "location": { "lat": 10.7840, "lon": 106.7130 }
}

POST /bkd_demo/_refresh
```

Gọi `_refresh` giúp ví dụ ngay lập tức tìm thấy document mới; ứng dụng sản xuất cần cân nhắc tác động của refresh tới throughput. Giả sử cả hai lệnh PUT hoàn tất thành công và refresh đã chạy, ta có hai document để quan sát truy vấn.

## 9. Thực hành truy vấn trên dữ liệu số

### 9.1. Lọc theo khoảng giá

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lt": 15000000
      }
    }
  }
}
```

Kết quả dự kiến từ dữ liệu mẫu: chỉ `shop-1` có giá 12.500.000 VND thỏa khoảng [10.000.000, 15.000.000). `shop-2` ở giá 19.500.000 không thỏa. Về mặt nội bộ, range query có thể dùng point/BKD để loại những ô ngoài khoảng, sau đó trả các document khớp.

### 9.2. Lọc theo ngày

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-11-24T00:00:00Z",
        "lt": "2026-12-01T00:00:00Z"
      }
    }
  }
}
```

Kết quả dự kiến: `shop-2` với ngày 25/11/2026. Khoảng kết thúc dùng `lt` ở đầu ngày 01/12 để tránh phải tự tính “giây cuối của tháng”; khi chuyển sang ngày địa phương, cần điều chỉnh múi giờ/range cho đúng.

### 9.3. Vừa lọc giá vừa lọc ngày

```http
GET /bkd_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "range": { "price_vnd": { "lte": 20000000 } } },
        { "range": { "created_at": { "gte": "2026-11-21T00:00:00Z" } } }
      ]
    }
  }
}
```

`bool.filter` thích hợp với điều kiện đúng/sai không cần tính độ liên quan. Engine có thể sử dụng các cấu trúc point phù hợp cho từng điều kiện rồi giao tập document theo chiến lược thực thi query. Không nên khẳng định Elasticsearch luôn duyệt BKD của field nào trước, vì optimizer có thể thay đổi cách xử lý theo số lượng dữ liệu và phiên bản.

## 10. Thực hành truy vấn không gian

### 10.1. `geo_bounding_box`: tìm điểm trong hình chữ nhật tọa độ

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_bounding_box": {
      "location": {
        "top_left": {
          "lat": 10.81,
          "lon": 106.68
        },
        "bottom_right": {
          "lat": 10.75,
          "lon": 106.72
        }
      }
    }
  }
}
```

Với hai điểm mẫu, cả `shop-1` và `shop-2` nằm trong hộp tọa độ. BKD có thể loại ngay những ô có khoảng lat/lon không giao với hộp, rồi kiểm tra ở các ô giao một phần.

Hộp tọa độ hữu ích cho viewport bản đồ, nhưng không tự đồng nghĩa tìm theo bán kính vật lý hoặc bao chính xác một đa giác bất kỳ.

### 10.2. `geo_distance`: tìm vị trí trong bán kính

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_distance": {
      "distance": "3km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  }
}
```

Ví dụ truy vấn tìm các vị trí trong phạm vi 3 km quanh điểm tham chiếu. BKD giúp cắt bớt vùng không cần xét; **điều kiện khoảng cách địa lý** vẫn phải được đánh giá theo ngữ nghĩa của `geo_distance`. Không nên tự lấy hiệu lat/lon rồi so sánh với 3 vì hai trục là độ góc, không phải km.

Đừng nhầm **lọc theo bán kính** với **sắp xếp gần nhất**. Query `geo_distance` chọn tập phù hợp; nếu cần hiển thị gần trước, có thể thêm `_geo_distance` sort. Việc tính sort theo khoảng cách thường liên quan đến giá trị lưu cho từng document, không có nghĩa “BKD tự sinh sẵn danh sách kết quả theo thứ tự gần nhất”.

### 10.3. `geo_shape`: kiểm tra vùng giao hàng có chứa điểm không?

```http
GET /bkd_demo/_search
{
  "query": {
    "geo_shape": {
      "delivery_area": {
        "shape": {
          "type": "point",
          "coordinates": [106.7009, 10.7769]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Ý nghĩa: tìm document có `delivery_area` **giao với điểm được hỏi**. Với vùng polygon của `shop-1`, điểm tham chiếu nằm trong đa giác nên `shop-1` thỏa query. `shop-2` không có trường `delivery_area` nên không phù hợp.

Trong GeoJSON, tọa độ là **[longitude, latitude]**; polygon có vòng tọa độ **khép kín** (điểm đầu bằng điểm cuối). Đường biên đa giác, lỗ (*holes*) và các quan hệ hình học phức tạp cần được kiểm tra theo quy tắc của `geo_shape`. Với polygon lớn hoặc nhiều đỉnh, chi phí lập chỉ mục và truy vấn có thể cao hơn so với `geo_point`.

## 11. BKD và sắp xếp/aggregation khác nhau như thế nào?

Một pipeline tìm kiếm sản phẩm có thể gồm:

```http
GET /bkd_demo/_search
{
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 20000000
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ],
  "aggs": {
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Ở mức khái niệm:

1. **Filter range:** có thể dùng BKD/point index để xác định document thỏa khoảng giá.
2. **Sort theo giá:** thường sử dụng doc values và cấu trúc/chiến lược tối ưu khác để lấy giá trị theo document và sắp thứ tự.
3. **Aggregation trung bình:** đọc giá trị các document được chọn bằng cơ chế phù hợp (thường doc values) và tính toán.
4. **Trả `_source`:** đọc nội dung JSON hoặc trường lưu trữ để hiển thị kết quả.

Các bước bên trong được Elasticsearch tối ưu và thực thi theo collector/query plan, vì vậy đây là mô hình giải thích vai trò các cấu trúc, **không phải cam kết thứ tự lời gọi nội bộ**.

Điểm quan trọng: **BKD không phải một cấu trúc vạn năng** dùng để thay thế inverted index, doc values hoặc vector index. Ví dụ, tìm kiếm toàn văn dựa nhiều vào inverted index và BM25; tìm kiếm vector gần nhất có thể dùng cấu trúc chuyên biệt như HNSW. Những loại truy vấn có thể phối hợp nhau ở cùng một request mà vẫn dùng cơ chế nội bộ khác nhau.

## 12. Hiệu năng, giới hạn và tình huống cần chú ý

| Tình huống | Tác động hoặc hiểu lầm thường gặp | Gợi ý xử lý |
|---|---|---|
| Range trả gần như mọi document | BKD khó loại nhiều nhánh; chi phí thu thập hits vẫn lớn | Đo selectivity, kết hợp filter có ích, xem nhu cầu thật của query |
| Quá nhiều giá trị gần giống nhau | Cây vẫn hoạt động nhưng hiệu quả cắt nhánh thay đổi theo phân bố | Benchmark trên dữ liệu thực, tránh hứa độ phức tạp cố định |
| Một trường mảng có nhiều điểm | Một document có thể xuất hiện nhiều lần ở mức point nhưng chỉ được thu thập như một hit | Hiểu ngữ nghĩa **any matching value**; cân nhắc `nested` nếu cần ghép object |
| `geo_point` và `geo_shape` bị dùng lẫn | Điểm và hình học có cách query khác nhau; shape phức tạp tốn chi phí | Chọn đúng mapping theo bài toán |
| Truy vấn `geo_distance` trong vùng rất lớn | Bán kính lớn làm tăng số ứng viên và phép kiểm tra | Thu hẹp điều kiện, giới hạn kết quả, xem sort và cache |
| Nhiều segment nhỏ | Search có thể phải kiểm tra nhiều point index riêng | Điều chỉnh chiến lược indexing/refresh hợp lý; quan sát merge |
| `index: false` trên trường số | Một số truy vấn vẫn có thể chạy qua doc values nhưng chậm | Giữ index khi cần lọc thường xuyên |
| Sort theo giá hoặc khoảng cách rất nhiều hits | Chi phí sort khác với chỉ xác định tập khớp | Giới hạn page size, tránh phân trang quá sâu; kiểm tra profiler |
| Polygon phức tạp, nhiều đỉnh | Chi phí tessellation, lưu trữ và truy vấn lớn | Đơn giản hóa hình hợp lệ khi nghiệp vụ cho phép và đo thực tế |
| Tọa độ đảo `lat/lon` hoặc vượt miền | Kết quả sai hoặc lỗi mapping/query | Kiểm tra thứ tự, định dạng và miền giá trị từ đầu vào |
| Nâng cấp Lucene/Elasticsearch | Chi tiết BKD và optimizer có thể đổi | Đánh giá mapping và truy vấn theo phiên bản đang chạy |

### 12.1. Dùng `profile` để quan sát truy vấn

Elasticsearch có API profiling để thấy query được thực thi và thời gian theo thành phần, hữu ích khi tìm hiểu chiến lược lọc:

```http
GET /bkd_demo/_search
{
  "profile": true,
  "query": {
    "range": {
      "price_vnd": {
        "gte": 10000000,
        "lte": 15000000
      }
    }
  }
}
```

Trong profile có thể thấy các lớp query/wrapper như point range hoặc index-or-doc-values theo phiên bản và kế hoạch thực thi. Tên lớp hiển thị **không phải giao diện API ổn định** cần mã hóa vào ứng dụng. Profile sinh thêm overhead, vì vậy số đo không tương đương hoàn toàn latency production. Để phân tích chính xác, cần benchmark trên dữ liệu đại diện, xem shard/segment count, filter selectivity, kích thước kết quả và tài nguyên máy.

### 12.2. Xem mapping trước khi tối ưu

```http
GET /bkd_demo/_mapping

GET /bkd_demo/_field_caps?fields=price_vnd,created_at,location,delivery_area
```

`_mapping` cho biết loại field và tham số index/doc_values. `_field_caps` cho biết khả năng tìm kiếm/aggregation ở mức được API hỗ trợ; nó không có nghĩa sẽ trả về trực tiếp sơ đồ node của BKD. Với mapping và dữ liệu khác nhau, kế hoạch query có thể rất khác nhau.

## 13. Các nhầm lẫn thường gặp

**Nhầm 1 — “BKD tree là cây lưu trữ tất cả document của cluster.”** BKD là cấu trúc point index ở tầng Lucene segment, còn shard và replica thuộc kiến trúc phân tán Elasticsearch.

**Nhầm 2 — “BKD chứa nguyên bản JSON document.”** BKD giữ các giá trị point được mã hóa và thông tin document ID cần thiết để tìm; nội dung phục vụ trả về đến từ các cấu trúc lưu trữ tương ứng, trong đó có `_source`.

**Nhầm 3 — “BKD có thể thay mọi inverted index.”** BKD hỗ trợ dữ liệu điểm theo chiều; tìm từ/cụm trong `text` vẫn dựa chủ yếu vào analyzer và inverted index.

**Nhầm 4 — “Chỉ cần BKD là sort/aggregation nhanh.”** Sort và aggregation thường dựa nhiều vào doc values. Mức độ nhanh còn phụ thuộc số document phù hợp và cách collector thực thi.

**Nhầm 5 — “Mọi truy vấn địa lý chỉ là so sánh hai khoảng số.”** Bounding box gần với mô hình range hai chiều; bán kính và quan hệ đa giác đòi hỏi thêm ngữ nghĩa địa lý/hình học.

**Nhầm 6 — “Càng nhiều chiều càng nhanh.”** Khi số chiều tăng, hiệu quả loại bỏ vùng có thể giảm; nhiều giá trị khớp và hình phức tạp vẫn đòi hỏi nhiều công việc. Nên chọn đúng kiểu dữ liệu và query thay vì tối đa hóa số chiều.

**Nhầm 7 — “Một mảng số phải có tất cả giá trị nằm trong khoảng mới khớp.”** Với cách lập chỉ mục đa giá trị, thường chỉ cần một giá trị thỏa range. Muốn biểu đạt “tất cả giá trị đều thỏa” cần logic/mô hình dữ liệu khác.

**Nhầm 8 — “Refresh làm sửa một cây BKD lớn ngay tại chỗ.”** Lucene chủ yếu ghi segment mới và merge segment; BKD được tổ chức theo từng segment, tránh suy luận cập nhật từng node trên toàn shard.

## 14. Bài tập thực hành

### Bài 1 — Vẽ quá trình cắt nhánh

Giả sử có ba ô leaf với khoảng giá `[1, 8]`, `[9, 15]` và `[16, 25]` (đơn vị triệu). Query yêu cầu `[10, 20]`. Hãy xác định ô nào bị loại hoàn toàn, ô nào giao một phần và cần kiểm tra giá trị thực tế.

**Kết quả mong đợi:** ô đầu bị loại; ô thứ hai và thứ ba giao một phần. Giải thích việc “lọc ở cấp ô” khác “kiểm tra từng document” thế nào.

### Bài 2 — So sánh trường số và trường keyword

Tạo index mẫu và chạy `range` trên `price_vnd` kiểu `long`. Hãy thử mô hình tương đương với trường mới là `keyword` (trong một index test khác do bạn chủ động tạo) và giải thích vì sao không nên dùng so sánh chuỗi cho giá trị tiền. Tập trung vào ngữ nghĩa kiểu trường và cấu trúc index phù hợp.

**Kết quả mong đợi:** nhận biết `long` giải quyết so sánh số học; `keyword` được thiết kế cho term/giá trị chuỗi, có thể có thứ tự từ điển khác thứ tự số.

### Bài 3 — Lọc khoảng và phân tích số liệu

Chạy `range` trên `price_vnd` rồi bổ sung `sort`, `avg` aggregation. Nêu cấu trúc dữ liệu nào hỗ trợ mục đích tìm, mục đích sắp xếp và mục đích tổng hợp.

**Kết quả mong đợi:** phân biệt BKD với doc values và `_source`.

### Bài 4 — So sánh bounding box và distance

Với `shop-1`, `shop-2`, chạy `geo_bounding_box` và `geo_distance`. Thay đổi kích thước hộp và bán kính; quan sát số hits. Giải thích tại sao một hộp tọa độ không phải hình tròn bán kính chính xác.

**Kết quả mong đợi:** hiểu lọc nhiều chiều, sự khác nhau giữa quan hệ hình học và khoảng cách địa lý.

### Bài 5 — Kiểm tra vùng giao hàng

Sử dụng `geo_shape` với một điểm nằm trong `delivery_area` của `shop-1`, sau đó chọn điểm nằm ngoài polygon. Dùng `relation: intersects` để so sánh. Giải thích tại sao polygon cần được lập chỉ mục khác một điểm đơn.

**Kết quả mong đợi:** nắm khái niệm quan hệ hình học và tác động của hình phức tạp.

### Bài 6 — Đọc profile

Chạy cùng range query với `profile: true` trên tập nhỏ, sau đó trên tập thử nghiệm lớn hơn nếu có sẵn. Quan sát cấu trúc query, shard execution và thời gian; tránh suy luận hiệu năng chỉ từ hai document mẫu.

**Kết quả mong đợi:** biết cách thu thập bằng chứng cho tối ưu, phân biệt mô hình BKD với thời gian chạy thực tế.

## 15. Câu hỏi tự kiểm tra

1. BKD tree có quan hệ thế nào với k-d tree và vì sao dùng leaf block?
2. Một point một chiều trong trường `long` khác point hai chiều trong `geo_point` ở đâu?
3. Khi nào một nhánh của BKD có thể bị bỏ qua hoàn toàn?
4. BKD được tổ chức trong toàn cluster, trong shard, hay trong Lucene segment?
5. Vì sao một trường số có thể cần cả point index và doc values?
6. Chỉ dùng `geo_bounding_box` có thay thế chính xác `geo_distance` không?
7. `geo_shape` xử lý bài toán khác `geo_point` ở điểm nào?
8. Vì sao mảng giá trị số có thể làm một document khớp range dù các phần tử còn lại nằm ngoài?
9. Khi trường số tắt `index` nhưng vẫn có `doc_values`, điều gì có thể xảy ra với truy vấn?
10. Tại sao search trên một shard có nhiều segment có thể phải đi qua nhiều BKD index?
11. Vì sao range query bao phủ gần hết index vẫn có thể tốn thời gian?
12. Khi tối ưu, bạn sẽ kiểm tra mapping, profile và phân bố dữ liệu theo thứ tự nào?

## 16. Liên hệ với các chủ đề tiếp theo

BKD là một thành phần quan trọng của **Lucene storage** cho điểm số và hình học. Từ đây có thể học tiếp cấu trúc **inverted index** cho full-text search, **doc values** cho sort/aggregations, **segment merge** và **refresh** cho vòng đời dữ liệu, **shard/replica** cho phân tán, và **vector search** cho tìm kiếm tương đồng. Mỗi cấu trúc có nhiệm vụ riêng trong quá trình thực thi một Query DSL phức hợp.

Khi phát triển Java hoặc Spring Data Elasticsearch, ứng dụng thường chỉ gửi các điều kiện `range`, `geo_distance` hoặc `geo_shape`. Hiểu BKD giúp chọn mapping phù hợp, đánh giá vì sao một filter chọn lọc hoạt động hiệu quả, và biết khi nào cần kiểm tra thêm doc values, độ phức tạp hình học, số lượng segment hay thiết kế truy vấn thay vì mặc định “Elasticsearch đã có index thì mọi query đều nhanh”.
