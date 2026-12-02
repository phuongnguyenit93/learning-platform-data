# Search After kết hợp Point In Time để phân trang nhất quán

## 1. Vì sao phân trang tìm kiếm cần một góc nhìn nhất quán?

Trong chương **Kết quả và phân trang** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta cần lấy kết quả theo từng trang để hiển thị trên giao diện, xuất dữ liệu hoặc xử lý theo lô. Elasticsearch hỗ trợ nhiều cách phân trang, nhưng dữ liệu có thể thay đổi trong lúc người dùng đi từ trang đầu đến trang sau.

Hãy hình dung một trang danh sách sản phẩm được sắp xếp theo ngày cập nhật:

1. Người dùng mở trang đầu và nhận 20 sản phẩm.
2. Một sản phẩm mới được index, hoặc một sản phẩm hiện có được cập nhật ngày.
3. Người dùng bấm sang trang tiếp theo.
4. Nếu mỗi request nhìn vào trạng thái index mới nhất, vị trí các document có thể dịch chuyển.

Kết quả có thể xuất hiện trùng ở hai trang hoặc bị bỏ qua. Vấn đề này đặc biệt rõ khi phân trang sâu, sắp xếp theo field thường xuyên thay đổi hoặc dữ liệu được ingest liên tục.

Hai tính năng phối hợp để giải quyết vấn đề:

- **Search After:** dùng các giá trị sort của hit cuối trang trước làm con trỏ để lấy trang tiếp theo.
- **Point In Time (PIT):** giữ một góc nhìn ổn định của index tại thời điểm mở PIT trong suốt quá trình phân trang.

Kết hợp **PIT + Search After** cho phép đi qua một tập kết quả lớn theo thứ tự ổn định, ngay cả khi index tiếp tục nhận cập nhật trong lúc người dùng đang xem các trang.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích hạn chế của phân trang sâu bằng `from/size`.
2. Phân biệt vai trò của Search After và Point In Time.
3. Mở PIT, gửi search request đầu tiên và lấy sort values.
4. Dùng `search_after` để tiếp tục từ hit cuối trang trước.
5. Dùng PIT ID mới nhất và quản lý `keep_alive` đúng cách.
6. Hiểu tie-breaker `_shard_doc` và thứ tự sort ổn định.
7. Xử lý refresh, cập nhật dữ liệu, timeout, shard failure và PIT hết hạn.
8. Đóng PIT để giải phóng tài nguyên.
9. Thiết kế cursor token an toàn cho API phân trang.
10. Tích hợp luồng PIT/Search After trong Java hoặc Spring Data Elasticsearch.

## 2. Ba cách phân trang thường gặp

Elasticsearch có ba cơ chế thường được nhắc tới:

| Cơ chế | Cách hoạt động | Trường hợp phù hợp |
| --- | --- | --- |
| `from/size` | Bỏ qua `from` hit đầu và trả `size` hit tiếp theo | Trang đầu và phân trang nông |
| `search_after` | Tiếp tục sau giá trị sort của hit cuối trang trước | Phân trang sâu theo cursor |
| `scroll` | Giữ scroll context và trả từng batch theo scroll ID | Quét/xuất dữ liệu khối lượng lớn theo luồng |

Search After có thể dùng độc lập, nhưng nếu index thay đổi giữa các request thì kết quả có thể dịch chuyển. PIT bổ sung snapshot view để giữ dữ liệu ổn định.

### 2.1. from/size: đơn giản nhưng không phù hợp cho trang rất sâu

Ví dụ lấy trang thứ 101, mỗi trang 20 document:

```http
POST /products/_search
{
  "from": 2000,
  "size": 20,
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "created_at": "desc"
    }
  ]
}
```

Để trả 20 hit bắt đầu từ vị trí 2000, các shard và coordinator phải xử lý nhiều hit trước vị trí đó. Chi phí tăng theo độ sâu trang.

Elasticsearch thường giới hạn tổng `from + size` bằng `index.max_result_window` (mặc định phổ biến là 10.000). Không nên tăng giới hạn vô hạn chỉ để cho phép người dùng nhảy tới trang rất sâu.

### 2.2. Search After: đi tiếp từ một vị trí sort

Search After không yêu cầu bỏ qua hàng nghìn hit. Client gửi các giá trị sort của hit cuối trang trước:

```json
{
  "size": 20,
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ],
  "search_after": [
    "2026-11-20T10:00:00.000Z",
    "P-1020"
  ],
  "query": {
    "match_all": {}
  }
}
```

Giá trị `search_after` phải lấy từ mảng `sort` của hit cuối trang trước, theo đúng thứ tự sort. Không tự dựng lại từ `_source` vì định dạng, độ chính xác hoặc kiểu dữ liệu có thể khác.

### 2.3. PIT: giữ góc nhìn index ổn định

PIT giữ một view của các shard tại thời điểm mở PIT. Các request tiếp theo dùng PIT ID để tiếp tục tìm trên view đó.

PIT không sao chép toàn bộ dữ liệu thành một bản index mới. Nó giữ các segment cần thiết để view cũ còn đọc được trong thời gian PIT tồn tại.

### 2.4. Kết hợp hai cơ chế

`search_after` lưu vị trí tiếp tục; PIT giữ tập dữ liệu mà vị trí đó đang tham chiếu.

```mermaid
flowchart TD
    A["Mở PIT trên index/alias"] --> B["Search trang đầu"]
    B --> C["Nhận hits và sort values"]
    C --> D{"Còn hit tiếp theo?"}
    D -- "Có" --> E["Gửi search_after của hit cuối"]
    E --> F["Dùng PIT ID mới nhất"]
    F --> G["Nhận trang tiếp theo"]
    G --> C
    D -- "Không" --> H["Đóng PIT"]
```

Đây là mô hình cursor pagination. Client không yêu cầu trang số 50 trực tiếp; nó đi tuần tự từ cursor của trang trước.

## 3. Point In Time giữ dữ liệu như thế nào?

Khi mở PIT, Elasticsearch tạo một góc nhìn nhất quán trên các shard thuộc index, alias hoặc target được chỉ định. Các thao tác ghi sau đó vẫn có thể diễn ra bình thường, nhưng search request dùng PIT tiếp tục nhìn vào trạng thái dữ liệu tại thời điểm PIT được mở.

Ví dụ:

- 10:00:00 mở PIT.
- 10:00:05 thêm sản phẩm mới.
- 10:00:10 cập nhật giá một sản phẩm.
- 10:00:15 người dùng tải trang tiếp theo bằng PIT đã mở lúc 10:00:00.

Các request dùng PIT vẫn nhìn vào view lúc 10:00:00. Sản phẩm thêm sau thời điểm đó không xuất hiện trong phiên phân trang; giá mới cũng chưa thay thế giá nhìn thấy qua PIT cũ.

### 3.1. PIT không khóa index

PIT không chặn ingest, update hay delete. Nó cho phép các thao tác đó tiếp tục trong khi giữ các segment cũ cần thiết cho view đã mở.

Điều này có nghĩa:

- Ứng dụng khác vẫn có thể ghi document.
- Các request search không dùng PIT vẫn nhìn theo trạng thái refresh hiện tại.
- Request dùng PIT tiếp tục nhìn theo view đã mở.
- Khi PIT được đóng hoặc hết hạn, Elasticsearch có thể giải phóng các tài nguyên liên quan khi không còn tham chiếu khác.

### 3.2. PIT không phải snapshot backup

PIT phục vụ search consistency trong thời gian ngắn. Nó không phải snapshot lưu trữ, không thay thế snapshot repository, backup hoặc quy trình disaster recovery.

PIT có vòng đời giới hạn và phụ thuộc trạng thái cluster, shard và segment. Không dùng PIT để giữ dữ liệu qua nhiều giờ/ngày như một bản sao lưu.

### 3.3. PIT chỉ ổn định dữ liệu Elasticsearch trong view đó

Nếu ứng dụng kết hợp kết quả Elasticsearch với dữ liệu từ database hoặc service khác, PIT không tạo transaction nhất quán xuyên các hệ thống. Muốn dữ liệu kết hợp đồng bộ, cần cơ chế versioning hoặc snapshot ở tầng ứng dụng.

## 4. Mở PIT

Mở PIT trên một index:

```http
POST /products/_pit?keep_alive=2m
```

Hoặc mở trên alias tìm kiếm:

```http
POST /products-read/_pit?keep_alive=2m
```

Response có dạng:

```json
{
  "id": "46ToAwMD..."
}
```

Trường `id` là PIT ID. Client cần lưu nó để đưa vào các search request tiếp theo.

### 4.1. keep_alive có nghĩa gì?

`keep_alive` là khoảng thời gian PIT được giữ sống kể từ khi tạo hoặc gia hạn. Mỗi search request có thể gửi một `keep_alive` mới để gia hạn PIT.

Ví dụ:

- Mở PIT với `keep_alive=2m`.
- Người dùng tải trang đầu.
- Trong vòng hai phút, request trang tiếp theo gửi `keep_alive=2m`.
- PIT được gia hạn cho khoảng chờ tiếp theo.

Không cần đặt keep_alive bằng tổng thời gian dự kiến của toàn bộ phiên phân trang. Hãy đặt đủ dài để người dùng xử lý trang hiện tại và gửi request kế tiếp.

### 4.2. Chọn thời gian hợp lý

- Quá ngắn: PIT có thể hết hạn khi người dùng đọc trang hoặc ứng dụng xử lý kết quả.
- Quá dài: segment cũ và tài nguyên liên quan bị giữ lâu hơn cần thiết.
- Có nhiều người dùng mở PIT cùng lúc: tổng tài nguyên bị giữ có thể tăng đáng kể.

Cluster có giới hạn keep-alive tối đa qua setting `search.max_keep_alive`. Nếu giá trị yêu cầu vượt giới hạn, request có thể bị từ chối.

### 4.3. Mở PIT trên nhiều index

Có thể mở PIT trên alias hoặc nhiều index tương thích. Ví dụ:

```http
POST /products-2025,products-2026/_pit?keep_alive=2m
```

Các index được chọn tại thời điểm mở PIT. Nếu tìm qua nhiều index, hãy bảo đảm field sort có mapping tương thích giữa chúng; ví dụ `created_at` đều là date và `product_id` đều là keyword.

PIT không tự giải quyết khác biệt mapping hoặc analyzer giữa các index.

## 5. Search request đầu tiên với PIT

Sau khi mở PIT, gửi Search API request tới `/_search`. Không đặt index trong path của request này vì phạm vi index đã được xác định khi mở PIT.

Ví dụ:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "_source": [
    "product_id",
    "name",
    "category",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Giải thích:

- `size: 2` yêu cầu tối đa hai hit.
- `pit.id` là ID nhận từ Open PIT API.
- `pit.keep_alive` gia hạn PIT trong thời gian chờ trang tiếp theo.
- `query` là điều kiện tìm kiếm.
- `sort` xác định thứ tự kết quả.
- `_source` giới hạn field cần trả về.
- `track_total_hits: false` tránh yêu cầu đếm chính xác toàn bộ hit khi giao diện không cần tổng số.

### 5.1. Không gửi index, routing hoặc preference trong search request dùng PIT

Khi PIT đã được mở, Search API request sử dụng PIT không được chỉ định lại index trong path. Các tùy chọn như routing và preference cần được quyết định khi mở PIT nếu use case cần chúng.

Ví dụ đúng:

```http
POST /_search
{
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  }
}
```

Tránh gửi `POST /products/_search` kèm PIT hoặc thay routing tùy ý giữa các trang. Phạm vi search phải giữ nhất quán với PIT đã mở.

### 5.2. Giữ query và sort giống nhau giữa các trang

Mỗi request tiếp theo phải dùng cùng query, filter, sort và các tùy chọn ảnh hưởng tập kết quả. Chỉ thay:

- PIT ID bằng ID mới nhất nếu response trả về ID mới.
- `search_after` bằng sort values của hit cuối trang hiện tại.
- `keep_alive` nếu muốn gia hạn.

Nếu thay query hoặc sort giữa chừng, cursor cũ không còn đại diện cho cùng một thứ tự kết quả.

## 6. Đọc sort values từ response

Một response search có thể có dạng rút gọn:

```json
{
  "pit_id": "46ToAwMD...new-id...",
  "timed_out": false,
  "_shards": {
    "total": 2,
    "successful": 2,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "hits": [
      {
        "_index": "products",
        "_id": "p-101",
        "_source": {
          "product_id": "P-101",
          "name": "Tai nghe Bluetooth",
          "category": "audio",
          "price": 1490000,
          "created_at": "2026-11-01T08:00:00Z"
        },
        "sort": [
          "2026-11-01T08:00:00.000Z",
          "P-101",
          4294967298
        ]
      },
      {
        "_index": "products",
        "_id": "p-102",
        "_source": {
          "product_id": "P-102",
          "name": "Tai nghe chống ồn",
          "category": "audio",
          "price": 1890000,
          "created_at": "2026-11-02T08:00:00Z"
        },
        "sort": [
          "2026-11-02T08:00:00.000Z",
          "P-102",
          8589934595
        ]
      }
    ]
  }
}
```

Các giá trị ngày, mã và số trong ví dụ chỉ minh họa cấu trúc response. Khi triển khai, hãy dùng giá trị thực do cluster trả về.

Có hai phần quan trọng:

- `pit_id`: PIT ID mới nhất được trả về trong response.
- `hits.hits[last].sort`: mảng sort values của hit cuối trang, dùng làm cursor cho trang tiếp theo.

Không lấy `_id` hoặc field trong `_source` rồi tự thay cho mảng `sort`. Mảng sort có thể chứa giá trị tie-breaker nội bộ mà source không có.

## 7. _shard_doc và tie-breaker ổn định

Nếu nhiều document có cùng `created_at` và `product_id`, chỉ sort theo hai field đó có thể chưa xác định được thứ tự duy nhất. Một thứ tự không duy nhất có thể khiến cursor khó tiếp tục chính xác.

Khi dùng PIT, Elasticsearch tự thêm `_shard_doc` làm tie-breaker cho sort. Giá trị này kết hợp thông tin shard trong PIT với Lucene document ID để tạo thứ tự duy nhất trong phạm vi PIT.

Trong response, sort array có thể chứa thêm giá trị `_shard_doc` ở cuối:

```json
"sort": [
  "2026-11-02T08:00:00.000Z",
  "P-102",
  8589934595
]
```

Vì vậy, khi xây `search_after`, hãy sao chép **toàn bộ mảng sort** từ hit cuối trang trước, kể cả giá trị cuối cùng.

### 7.1. Có cần tự thêm _shard_doc vào sort không?

Với PIT, Elasticsearch tự thêm tie-breaker `_shard_doc`. Bạn không cần tự thêm nó chỉ để tạo thứ tự duy nhất.

Nếu muốn quét toàn bộ document mà không quan tâm thứ tự nghiệp vụ, có thể sort trực tiếp theo `_shard_doc`. Đây là cách phù hợp cho một số tác vụ scan vì nó tránh phải tính relevance score và có thể tối ưu việc đi qua document.

### 7.2. Search After không có PIT cần tie-breaker riêng

Nếu dùng `search_after` mà không có PIT, hãy khai báo sort có một field cuối cùng duy nhất và ổn định trên toàn bộ tập index được tìm kiếm, ví dụ `product_uid` kiểu keyword.

Không nên mặc định sort trực tiếp theo `_id`; field này không được thiết kế như một field doc values thông thường để sort. Nếu cần dùng ID nghiệp vụ làm tie-breaker, hãy index nó vào một field keyword có doc values.

PIT giải quyết tie-breaker bằng `_shard_doc` nội bộ trong view của nó.

## 8. Gửi trang tiếp theo bằng search_after

Giả sử hit cuối trang đầu có sort array:

```json
[
  "2026-11-02T08:00:00.000Z",
  "P-102",
  8589934595
]
```

Request trang tiếp theo:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<LATEST_PIT_ID_FROM_PAGE_1>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "2026-11-02T08:00:00.000Z",
    "P-102",
    8589934595
  ],
  "_source": [
    "product_id",
    "name",
    "category",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Điểm cần giữ nguyên:

1. Dùng PIT ID mới nhất từ response trước.
2. Giữ nguyên query.
3. Giữ nguyên sort.
4. Đặt `search_after` bằng toàn bộ sort array của hit cuối trang trước.
5. Giữ nguyên các tùy chọn cần thiết như source filtering và page size.

### 8.1. Không tự sửa kiểu dữ liệu sort value

Nếu sort value là số nguyên, giữ nguyên kiểu number. Nếu là chuỗi ngày, giữ nguyên đúng chuỗi response. Không đổi số lớn thành floating-point có thể mất độ chính xác, không format lại ngày theo timezone khác và không bỏ giá trị cuối của `_shard_doc`.

### 8.2. Không dùng from cùng search_after

`search_after` là vị trí tiếp tục theo sort. Không kết hợp nó với `from` để cố nhảy tới trang sâu. Với cursor pagination, bỏ `from` và gửi cursor đúng từ trang trước.

### 8.3. Dừng khi không còn hit

Nếu response trả `hits.hits` là mảng rỗng, không còn trang tiếp theo. Ứng dụng nên đóng PIT và kết thúc phiên phân trang.

## 9. Chu trình hoàn chỉnh từ mở PIT đến đóng PIT

Luồng REST đầy đủ:

```mermaid
sequenceDiagram
    participant App as Application
    participant ES as Elasticsearch
    App->>ES: POST /products/_pit?keep_alive=2m
    ES-->>App: PIT ID
    App->>ES: POST /_search (PIT, query, sort)
    ES-->>App: Page 1, sort values, latest PIT ID
    App->>ES: POST /_search (latest PIT ID, search_after)
    ES-->>App: Page 2, sort values, latest PIT ID
    App->>ES: POST /_search (latest PIT ID, search_after)
    ES-->>App: Page N or empty hits
    App->>ES: DELETE /_pit (latest PIT ID)
    ES-->>App: PIT closed
```

Pseudocode phía ứng dụng:

```text
1. pit = openPointInTime(index, keepAlive)
2. cursor = null

3. repeat:
     response = search(
       pitId = latestPitId,
       query = fixedQuery,
       sort = fixedSort,
       searchAfter = cursor,
       keepAlive = keepAlive
     )

     latestPitId = response.pit_id if present
     if response is timed out or has shard failures:
         do not advance cursor
         handle the incomplete request

     hits = response.hits.hits
     if hits is empty:
         stop

     return/process hits
     cursor = hits[last].sort

4. closePointInTime(latestPitId)
```

Đây là pseudocode, không phải cú pháp của một ngôn ngữ cụ thể. Điểm quan trọng là cập nhật PIT ID và cursor sau mỗi trang thành công.

## 10. Quản lý PIT ID qua nhiều request

PIT ID có thể thay đổi giữa các search request. Elasticsearch có thể trả PIT ID mới trong response; ứng dụng phải lưu và dùng **ID mới nhất đã nhận** cho request tiếp theo.

### 10.1. Không tiếp tục dùng PIT ID cũ mãi mãi

Một lỗi thường gặp là mở PIT một lần rồi dùng ID đó cho mọi trang. Điều này không đúng với hợp đồng API: hãy lấy PIT ID mới nhất từ mỗi response khi có.

### 10.2. Lưu cursor cùng PIT ID

Một cursor ứng dụng có thể chứa:

- PIT ID mới nhất.
- Mảng sort values của hit cuối trang.
- Dấu vân tay query/filter.
- Phiên bản sort schema.
- Thời điểm hết hạn.
- Thông tin ràng buộc user/tenant ở phía server.

Không nhất thiết gửi từng trường này dưới dạng JSON rõ cho browser. Có thể mã hóa hoặc ký cursor token để client chỉ giữ một chuỗi opaque.

### 10.3. Cursor không phải page number

Search After không cho phép nhảy ngẫu nhiên tới trang 30 nếu chưa có sort values của trang 29. Client cần đi theo chuỗi cursor hoặc lưu bookmark cursor do server quản lý.

Đây là trade-off tự nhiên của phân trang sâu ổn định.

## 11. Refresh và dữ liệu mới trong lúc phân trang

PIT nhìn vào dữ liệu đã được refresh và khả dụng khi PIT được mở. Document được index nhưng chưa refresh trước thời điểm mở PIT có thể chưa xuất hiện trong view đó.

Quy trình nếu cần bao gồm các ghi vừa hoàn tất:

1. Hoàn thành các thao tác ghi.
2. Chờ refresh theo chính sách ứng dụng, ví dụ dùng refresh policy phù hợp hoặc chờ refresh định kỳ.
3. Mở PIT sau khi dữ liệu cần thiết đã searchable.
4. Dùng cùng PIT cho các trang tiếp theo.

### 11.1. PIT không tự nhận document mới

Sau khi PIT được mở, document mới được index/refresh sẽ không xuất hiện trong PIT cũ. Muốn người dùng thấy dữ liệu mới, hãy bắt đầu một phiên phân trang mới bằng PIT mới.

### 11.2. Update và delete sau khi mở PIT

Nếu một document được cập nhật hoặc xóa sau khi PIT được mở, view PIT cũ vẫn có thể nhìn thấy phiên bản tại thời điểm mở. Đây là hành vi cần thiết để kết quả các trang không bị dịch chuyển theo trạng thái mới.

PIT không ngăn các thay đổi đó; nó chỉ giữ view cũ trong thời gian tồn tại.

## 12. Gia hạn và đóng PIT

### 12.1. Gia hạn khi tải trang tiếp theo

Mỗi search request có thể gửi:

```json
{
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  }
}
```

Giá trị keep_alive mới tính khoảng thời gian PIT được giữ sau request hiện tại. Hãy chọn khoảng đủ cho thao tác của người dùng tiếp theo.

### 12.2. Đóng PIT khi hoàn tất

Khi đã đọc hết dữ liệu hoặc người dùng rời trang, đóng PIT:

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Response minh họa:

```json
{
  "succeeded": true,
  "num_freed": 1
}
```

Dùng PIT ID mới nhất mà ứng dụng đang lưu. Đóng PIT giúp Elasticsearch giải phóng tài nguyên không cần giữ thêm.

### 12.3. Luôn đóng trong finally

Trong backend, nên đặt thao tác đóng PIT trong nhánh cleanup/finally nếu luồng xử lý kết thúc. Nếu người dùng bỏ phiên giữa chừng, PIT vẫn có thể tự hết hạn theo keep_alive, nhưng cleanup chủ động giúp giảm thời gian giữ tài nguyên.

Không đóng PIT sau từng trang; phải giữ PIT cho đến khi phiên phân trang hoàn tất.

## 13. PIT hết hạn và lỗi trong quá trình phân trang

PIT có thể hết hạn nếu không được gia hạn trước thời gian keep_alive hoặc cluster không còn giữ được view cần thiết.

### 13.1. PIT hết hạn

Nếu PIT hết hạn, request tiếp theo có thể nhận lỗi không tìm thấy PIT hoặc search context.

Cách xử lý:

1. Thông báo phiên phân trang cũ đã hết hạn.
2. Mở PIT mới.
3. Khởi động lại từ trang đầu nếu yêu cầu consistency phải giữ nguyên.
4. Không dùng cursor cũ với PIT mới rồi tuyên bố kết quả vẫn thuộc cùng snapshot.

PIT mới đại diện cho trạng thái dữ liệu mới hơn; nó là một phiên phân trang khác.

### 13.2. Timeout

Nếu response có `timed_out: true`, không nên xem trang đó là đầy đủ. Giữ cursor trước đó và xử lý timeout/retry theo chính sách ứng dụng.

Không cập nhật cursor bằng hit cuối của response chưa đầy đủ, vì một phần kết quả có thể chưa được thu thập.

### 13.3. Shard failure và partial results

Với pagination cần tính đầy đủ, có thể gửi `allow_partial_search_results=false`:

```http
POST /_search?allow_partial_search_results=false
{
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "match_all": {}
  }
}
```

Nếu shard không thể phục vụ request, Elasticsearch có thể trả lỗi thay vì một trang thiếu kết quả. Ứng dụng không advance cursor khi request thất bại.

Ngay cả khi cho phép partial results, vẫn phải kiểm tra `_shards.failed` và `timed_out` trước khi coi trang là hoàn chỉnh.

### 13.4. Client timeout sau khi server đã xử lý

Nếu client timeout và không biết server đã trả response hay chưa, không có cursor mới đáng tin cậy để tiến tiếp. Hãy giữ cursor cuối cùng đã xác nhận ở phía client/server.

Có thể thử lại request bằng PIT ID và search_after cuối cùng đã lưu. Nếu PIT ID đã thay đổi nhưng response chứa ID mới bị thất lạc và ID cũ không còn dùng được, khởi động lại phiên phân trang là cách an toàn để bảo đảm snapshot consistency.

### 13.5. Không advance cursor khi lỗi

Quy tắc thực hành:

| Trạng thái response | Cập nhật cursor? | Hành động |
| --- | --- | --- |
| Thành công, có hits và không timeout/shard failure | Có | Lấy sort values hit cuối |
| Thành công, hits rỗng | Không cần | Đóng PIT, kết thúc |
| Timeout | Không | Retry hoặc báo lỗi |
| Shard failure/partial result | Không | Khôi phục shard hoặc retry |
| PIT expired | Không thể tiếp tục snapshot cũ | Mở PIT mới và bắt đầu lại |
| Lỗi query/mapping | Không | Sửa request hoặc dữ liệu |

## 14. Chọn sort phù hợp cho Search After

Sort quyết định thứ tự kết quả và cấu trúc cursor.

### 14.1. Ưu tiên field có giá trị ổn định

Ví dụ:

```json
"sort": [
  {
    "created_at": {
      "order": "desc"
    }
  },
  {
    "product_id": {
      "order": "asc"
    }
  }
]
```

`created_at` là ngày tạo, `product_id` là mã ổn định. PIT thêm `_shard_doc` để phân biệt các hit còn trùng cả hai giá trị.

### 14.2. Field sort phải có mapping phù hợp

- Keyword: phù hợp sort theo chuỗi nguyên giá trị.
- Number: phù hợp sort theo số.
- Date: phù hợp sort theo thời gian.
- Text: thường không sort trực tiếp; dùng keyword subfield nếu cần.
- Field có thể thiếu: xác định semantics của `missing`.
- Nhiều index: kiểm tra mapping cùng kiểu hoặc dùng `unmapped_type` khi phù hợp.

Không sort theo chuỗi giá hiển thị như `"1.200.000đ"` rồi kỳ vọng thứ tự số học. Hãy lưu giá ở field number riêng.

### 14.3. Sort theo _score

Có thể sort theo relevance score:

```json
"sort": [
  {
    "_score": "desc"
  }
]
```

Khi dùng PIT, `_shard_doc` vẫn được thêm làm tie-breaker. Tuy nhiên, nếu query hoặc scoring thay đổi giữa các request, cursor không còn tương ứng với cùng một thứ tự. Hãy giữ nguyên query và sort trong toàn bộ phiên.

### 14.4. Sort theo _shard_doc để scan

Nếu mục tiêu là duyệt mọi document, không cần thứ tự nghiệp vụ và muốn giảm chi phí scoring:

```http
POST /_search
{
  "size": 1000,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "sort": [
    "_shard_doc"
  ],
  "query": {
    "match_all": {}
  },
  "track_total_hits": false
}
```

`_shard_doc` là lựa chọn hiệu quả cho một số tác vụ scan kết hợp PIT. Thứ tự này không mang ý nghĩa ngày, giá hay relevance; chỉ dùng khi thứ tự nghiệp vụ không quan trọng.

## 15. Tối ưu hiệu năng và tài nguyên

PIT + Search After giúp phân trang sâu hiệu quả hơn from/size, nhưng vẫn cần kiểm soát page size và tài nguyên.

### 15.1. Chọn page size

Page size quá nhỏ tạo nhiều round trip; quá lớn làm response nặng, tăng heap, network và thời gian xử lý ở client.

Chọn page size dựa trên:

- Kích thước trung bình của document/source.
- Số field cần trả.
- Latency mục tiêu.
- Khả năng xử lý của client.
- Số người dùng phân trang đồng thời.
- Tần suất request tiếp theo.

Không có một page size tối ưu cho mọi workload. Hãy benchmark.

### 15.2. Dùng _source filtering

Chỉ trả field cần thiết:

```json
"_source": [
  "product_id",
  "name",
  "price",
  "created_at"
]
```

Điều này giảm payload và công việc serialize. Nếu chỉ cần ID hoặc sort values, cân nhắc giảm source hơn nữa theo API và nhu cầu ứng dụng.

### 15.3. Không đếm total hits nếu không cần

Với cursor pagination, giao diện có thể chỉ cần nút “Tiếp theo”. Khi đó:

```json
"track_total_hits": false
```

giúp tránh công việc đếm chính xác toàn bộ kết quả. Nếu cần tổng số chính xác, hãy yêu cầu có chủ đích và đánh giá chi phí.

### 15.4. Giữ keep_alive ngắn nhưng đủ dùng

PIT giữ các segment cũ còn cần thiết. Nhiều PIT sống lâu có thể làm tăng disk usage, file handles và áp lực merge. Chọn keep_alive phù hợp với thời gian giữa hai trang và đóng PIT ngay khi hoàn tất.

### 15.5. Giới hạn phiên đồng thời

Một API công khai có thể bị lạm dụng bằng cách mở nhiều PIT và không đóng. Backend nên giới hạn số phiên trên user/tenant, thời gian tồn tại, page size và tốc độ request.

### 15.6. Backpressure và timeout

Đặt timeout phù hợp, giới hạn số request đồng thời và không để client tạo hàng loạt cursor vô hạn. Nếu Elasticsearch quá tải, trả lỗi có thể retry thay vì giữ nhiều PIT và request đang chờ.

## 16. PIT + Search After so với Scroll

| Tiêu chí | PIT + Search After | Scroll |
| --- | --- | --- |
| Mục đích | Phân trang sâu, cursor pagination trên view ổn định | Đọc/duyệt tập dữ liệu theo batch |
| Vị trí tiếp tục | Sort values của hit cuối | Scroll ID/context |
| Snapshot view | PIT giữ view nhất quán | Scroll giữ search context |
| Điều khiển thứ tự | Query sort và search_after | Thứ tự kết quả theo scroll request |
| Dùng cho giao diện | Phù hợp khi cần next/previous theo cursor | Thường không phải lựa chọn ưu tiên cho UI phân trang |
| Dùng cho export lớn | Có thể dùng | Vẫn có thể phù hợp cho luồng batch tùy phiên bản/workload |
| Kết thúc | Đóng PIT | Clear scroll context |

PIT + Search After thường là lựa chọn phù hợp cho phân trang sâu trên Search API hiện đại. Scroll vẫn có use case cho batch extraction, nhưng cần quản lý scroll context và clear khi hoàn tất.

Không chọn chỉ theo thói quen; hãy dựa trên yêu cầu cursor, consistency, khả năng retry và workload.

## 17. Thiết kế cursor token ở tầng ứng dụng

Trong API web, không nên yêu cầu frontend tự giữ nhiều tham số tùy ý. Backend có thể đóng gói trạng thái phân trang thành một cursor token.

Ví dụ cấu trúc nội bộ:

```json
{
  "pit_id": "<LATEST_PIT_ID>",
  "search_after": [
    "2026-11-02T08:00:00.000Z",
    "P-102",
    8589934595
  ],
  "query_version": "product-search-v3",
  "sort_version": "created-at-product-id-v1",
  "expires_at": "2026-11-29T13:00:00Z"
}
```

Backend có thể serialize rồi ký HMAC hoặc mã hóa token trước khi gửi client. Khi nhận cursor:

1. Xác minh chữ ký và thời hạn.
2. Xác minh cursor thuộc user/tenant hiện tại.
3. Kiểm tra query/sort version còn được hỗ trợ.
4. Lấy PIT ID và sort values từ token.
5. Xây query bằng cấu hình server-side.
6. Gửi request và cập nhật token bằng PIT ID/sort values mới nhất.

### 17.1. Không tin query trong cursor do client sửa

Nếu client có thể thay query, index, routing hoặc tenant filter trong cursor, họ có thể mở rộng phạm vi dữ liệu. Cursor cần được ký và gắn với ngữ cảnh authorization.

Không xem PIT ID là cơ chế phân quyền. Mỗi request vẫn phải được xác thực và authorization theo user/tenant.

### 17.2. Không ghi PIT ID vào log công khai

PIT ID là handle tạm thời của search context. Tránh ghi nguyên token vào log có quyền truy cập rộng. Nếu cần debug, ghi correlation ID và metadata không nhạy cảm.

### 17.3. Hỗ trợ Previous page

Search After tự nhiên hỗ trợ đi tới trang kế tiếp. Muốn quay lại trang trước, ứng dụng có thể lưu cursor của các trang đã đi qua ở session/history phía server hoặc client đã ký.

Không thể tính cursor trang trước chỉ bằng cách trừ page size khỏi sort value. Cursor là vị trí theo thứ tự sort, không phải số thứ tự trang.

## 18. Lab thực hành hoàn chỉnh

Lab tạo index sản phẩm, mở PIT, lấy trang đầu, tiếp tục bằng Search After và đóng PIT. Các lệnh chạy trong Elasticsearch Dev Tools hoặc HTTP client.

### Bước 1 — Tạo index

```http
PUT /products-pagination-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

### Bước 2 — Nạp dữ liệu

```http
POST /products-pagination-lab/_bulk?refresh=wait_for
{"index":{"_id":"p-101"}}
{"product_id":"P-101","name":"Tai nghe Bluetooth","category":"audio","price":1490000,"created_at":"2026-11-01T08:00:00Z"}
{"index":{"_id":"p-102"}}
{"product_id":"P-102","name":"Tai nghe chống ồn","category":"audio","price":1890000,"created_at":"2026-11-02T08:00:00Z"}
{"index":{"_id":"p-103"}}
{"product_id":"P-103","name":"Tai nghe thể thao","category":"audio","price":990000,"created_at":"2026-11-03T08:00:00Z"}
{"index":{"_id":"p-104"}}
{"product_id":"P-104","name":"Bàn phím cơ","category":"accessories","price":890000,"created_at":"2026-11-04T08:00:00Z"}
{"index":{"_id":"p-105"}}
{"product_id":"P-105","name":"Tai nghe gaming","category":"audio","price":2190000,"created_at":"2026-11-05T08:00:00Z"}
```

Bulk request dùng NDJSON, mỗi action/source là một dòng. Xác minh response không có item lỗi trước khi tiếp tục.

### Bước 3 — Mở PIT

```http
POST /products-pagination-lab/_pit?keep_alive=2m
```

Lưu trường `id` từ response.

### Bước 4 — Lấy trang đầu

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Kỳ vọng trang đầu có `P-101` và `P-102` nếu dữ liệu lab đúng như đã nạp. Lưu `pit_id` mới nhất và toàn bộ `sort` array của hit cuối.

### Bước 5 — Thử ghi document mới sau khi PIT đã mở

```http
PUT /products-pagination-lab/_doc/p-106?refresh=wait_for
{
  "product_id": "P-106",
  "name": "Tai nghe mới",
  "category": "audio",
  "price": 1290000,
  "created_at": "2026-11-02T12:00:00Z"
}
```

Document mới không thuộc view PIT đã mở. Khi tiếp tục dùng PIT cũ, document `P-106` không xuất hiện trong phiên phân trang đó.

### Bước 6 — Lấy trang tiếp theo

Dùng PIT ID mới nhất từ response trang đầu và mảng sort của hit cuối:

```http
POST /_search
{
  "size": 2,
  "pit": {
    "id": "<LATEST_PIT_ID>",
    "keep_alive": "2m"
  },
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "sort": [
    {
      "created_at": {
        "order": "asc",
        "format": "strict_date_optional_time_nanos"
      }
    },
    {
      "product_id": {
        "order": "asc"
      }
    }
  ],
  "search_after": [
    "<LAST_CREATED_AT_SORT_VALUE>",
    "<LAST_PRODUCT_ID_SORT_VALUE>",
    8589934595
  ],
  "_source": [
    "product_id",
    "name",
    "price",
    "created_at"
  ],
  "track_total_hits": false
}
```

Các chuỗi placeholder phải được thay bằng giá trị thực trong mảng `sort` của hit cuối trang trước; số `_shard_doc` cũng phải lấy từ response, không dùng số minh họa nếu khác.

Kỳ vọng trang tiếp theo tiếp tục theo thứ tự dữ liệu thuộc PIT cũ. Document mới `P-106` không xuất hiện.

### Bước 7 — Đi tiếp đến khi hết kết quả

Lặp lại quy trình:

1. Dùng PIT ID mới nhất.
2. Dùng cùng query và sort.
3. Dùng sort array của hit cuối trang vừa nhận.
4. Dừng khi `hits.hits` rỗng.

### Bước 8 — Đóng PIT

```http
DELETE /_pit
{
  "id": "<LATEST_PIT_ID>"
}
```

Kiểm tra response xác nhận PIT đã được đóng.

### Bước 9 — Mở PIT mới để thấy document mới

Mở PIT mới và chạy lại truy vấn. Nếu `P-106` đã searchable trước thời điểm mở PIT mới, nó sẽ thuộc view mới và có thể xuất hiện theo thứ tự sort.

### Bước 10 — Ghi nhận kết quả

| Nội dung | Kết quả thực nghiệm |
| --- | --- |
| PIT ID ban đầu | … |
| Sort values hit cuối trang 1 | … |
| PIT ID sau trang 1 | … |
| Document thêm sau khi mở PIT | … |
| Document có xuất hiện trong PIT cũ? | … |
| Document có xuất hiện trong PIT mới? | … |
| PIT đã đóng thành công? | … |

Ghi đúng response thực tế từ cluster, không điền dữ liệu giả định.

## 19. Tích hợp Java và Spring Data Elasticsearch

Trong Java, có thể dùng Elasticsearch Java API Client để gọi Open PIT, Search và Close PIT. Spring Data Elasticsearch có thể cung cấp abstraction cho query/entity, nhưng khả năng cấu hình PIT và Search After phụ thuộc phiên bản.

Luồng tổng quát:

```java
// Pseudocode: tên builder và kiểu response phụ thuộc phiên bản client.
String pitId = openPointInTime(
    "products-pagination-lab",
    "2m"
);

List<FieldValue> searchAfter = null;

try {
    while (true) {
        SearchResponse<ProductDocument> response =
            searchWithPit(
                pitId,
                "2m",
                fixedQuery,
                fixedSort,
                searchAfter,
                100
            );

        if (response.timedOut() || hasShardFailures(response)) {
            throw new IncompleteSearchPageException();
        }

        if (response.pitId() != null) {
            pitId = response.pitId();
        }

        List<Hit<ProductDocument>> hits = response.hits().hits();

        if (hits.isEmpty()) {
            break;
        }

        process(hits);

        searchAfter = hits.get(hits.size() - 1).sort();
    }
} finally {
    closePointInTime(pitId);
}
```

Đây là pseudocode để thể hiện vòng đời, không phải mã đảm bảo biên dịch nguyên trạng. API builder, kiểu sort value và tên getter có thể khác theo phiên bản client.

### 19.1. Những điều cần giữ ở tầng service

- Lưu PIT ID mới nhất sau mỗi response.
- Lưu toàn bộ sort values của hit cuối trang.
- Không thay query hoặc sort trong cùng phiên.
- Không advance cursor nếu response timeout hoặc shard failure.
- Đóng PIT khi hoàn tất hoặc hủy.
- Đặt giới hạn page size và keep_alive.
- Xác minh user/tenant cho từng request.
- Không log source hoặc cursor chứa dữ liệu nhạy cảm.

### 19.2. Spring Data Elasticsearch

Nếu dùng Spring Data Elasticsearch, có thể xây query bằng NativeQuery hoặc abstraction phù hợp và gửi qua operations/client tương ứng. Không phải mọi phiên bản Spring Data đều có cùng API tiện ích cho PIT.

Nếu abstraction hiện tại không phơi bày PIT ID, Search After hoặc sort values đầy đủ, có thể dùng Elasticsearch Java API Client trực tiếp cho phần pagination chuyên biệt, đồng thời giữ mapping/entity ở Spring Data.

Trước khi triển khai, đối chiếu phiên bản Spring Data, Elasticsearch server và Java API Client để tránh dùng API của phiên bản khác.

## 20. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Hit bị trùng hoặc bỏ qua giữa các trang | Sort không duy nhất hoặc không dùng cùng PIT | Dùng PIT và giữ toàn bộ sort values |
| Trang tiếp theo trả lỗi PIT | PIT ID hết hạn hoặc dùng ID cũ | Dùng ID mới nhất; nếu hết hạn, mở phiên mới |
| Search After không tiếp tục đúng | Tự dựng sort values từ source | Sao chép chính xác mảng `sort` |
| Mất kết quả khi nhiều hit có cùng timestamp | Thiếu tie-breaker | PIT tự thêm `_shard_doc`; không PIT thì dùng khóa duy nhất |
| Query thay đổi giữa các trang | Cursor không còn tương ứng cùng tập kết quả | Giữ query/filter/sort cố định |
| Document mới không xuất hiện | PIT giữ view tại thời điểm mở | Mở PIT mới sau khi dữ liệu searchable |
| PIT tiêu thụ tài nguyên lâu | Keep_alive quá dài hoặc không đóng | Gia hạn vừa đủ, đóng chủ động |
| Deep pagination bị giới hạn | Dùng from/size vượt result window | Dùng Search After |
| Sort theo text không hoạt động như mong muốn | Field không có doc values phù hợp | Dùng keyword subfield |
| Trang thiếu dữ liệu nhưng client vẫn advance | Không kiểm tra timeout/shard failure | Chỉ advance sau trang hoàn chỉnh |
| Cursor bị sửa để đổi tenant/filter | Tin dữ liệu client gửi | Ký cursor, xác thực user và xây filter server-side |
| Đóng PIT bằng ID cũ | Không cập nhật ID mới nhất | Lưu và đóng ID mới nhất |

## 21. Checklist triển khai production

Trước khi đưa PIT + Search After vào API:

- [ ] Xác định target index/alias tại lúc mở PIT.
- [ ] Chọn sort field có mapping và doc values phù hợp.
- [ ] Dùng PIT để giữ view ổn định.
- [ ] Sao chép đầy đủ sort values từ hit cuối.
- [ ] Cập nhật PIT ID mới nhất sau mỗi response.
- [ ] Giữ query, sort và filter cố định trong phiên.
- [ ] Không advance cursor khi timeout hoặc shard failure.
- [ ] Chọn keep_alive đủ dùng và giới hạn phiên đồng thời.
- [ ] Đóng PIT khi kết thúc hoặc hủy.
- [ ] Ký/kiểm tra cursor token và ràng buộc user/tenant.
- [ ] Giới hạn page size và tổng thời gian phiên.
- [ ] Theo dõi PIT count, search latency, heap, disk và segment merge.
- [ ] Kiểm thử khi có ingest/update/delete đồng thời.
- [ ] Kiểm thử PIT hết hạn và retry.
- [ ] Đảm bảo dữ liệu cần thiết đã refresh trước khi mở PIT.

## 22. Câu hỏi tự kiểm tra

1. Vì sao from/size trở nên tốn kém ở trang sâu?
2. Search After sử dụng dữ liệu nào để tiếp tục trang?
3. PIT giữ lại điều gì trong quá trình phân trang?
4. PIT có chặn thao tác ghi hay không?
5. Vì sao Search API request dùng PIT được gửi tới `/_search` thay vì index path?
6. Vì sao cần dùng PIT ID mới nhất từ response?
7. `keep_alive` được gia hạn ở request nào?
8. Vì sao phải sao chép toàn bộ mảng sort của hit cuối?
9. `_shard_doc` có vai trò gì khi dùng PIT?
10. Khi không dùng PIT, vì sao cần unique tie-breaker?
11. Vì sao không nên tự sort trực tiếp theo `_id`?
12. Document được index sau khi mở PIT có xuất hiện trong PIT cũ không?
13. Điều gì xảy ra nếu PIT hết hạn?
14. Khi timeout hoặc shard failure, có nên advance cursor không?
15. Vì sao nên đặt `track_total_hits: false` khi không cần tổng chính xác?
16. Khi nào dùng `_shard_doc` làm sort?
17. PIT + Search After khác Scroll ở mục tiêu và cách tiếp tục thế nào?
18. Vì sao cursor token cần được ký và gắn với user/tenant?
19. Tại sao phải đóng PIT sau khi hoàn tất?
20. Cần benchmark những yếu tố nào trước khi chọn page size?

**Ghi nhớ:** Search After dùng sort values của hit cuối trang trước để tiếp tục; PIT giữ một view ổn định của dữ liệu trong suốt phiên phân trang. Mỗi request cần giữ nguyên query và sort, dùng PIT ID mới nhất và sao chép toàn bộ sort array, gồm cả tie-breaker `_shard_doc`. Chỉ advance cursor sau response đầy đủ, gia hạn PIT vừa đủ và đóng PIT khi hoàn tất. Thiết kế cursor token ở backend phải gắn với quyền user/tenant để phân trang sâu vừa nhất quán vừa an toàn.
