# Quy ước tên index theo miền dữ liệu, môi trường và phiên bản trong Elasticsearch

## 1. Vì sao quy ước đặt tên index là một quyết định kiến trúc?

Trong chương **Index và alias** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta thiết kế tên index sao cho người phát triển và vận hành nhìn vào tên có thể hiểu **dữ liệu thuộc miền nào, chạy ở môi trường nào, đang dùng phiên bản schema nào**. Đây là nền tảng cho cách tổ chức mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối từ Java hoặc Spring Data Elasticsearch.

Ví dụ một sàn thương mại điện tử cần lưu sản phẩm, đơn hàng, bài đánh giá và log truy cập. Nếu đặt tên chung chung như `products`, `index1`, `new-products` hay `products-final-v2-new`, người dùng khó biết index nào thuộc production, index nào chỉ thử nghiệm và index nào đang được ứng dụng đọc hoặc ghi. Sai lầm khi tạo template, chạy `_reindex` hay xóa index có thể ảnh hưởng nhầm dữ liệu.

Ngược lại, tên có quy ước nhất quán giúp:

- Xác định **ngữ cảnh** của index nhanh trong CAT API, log và dashboard.
- Hạn chế tạo nhầm index giữa `dev`, `stg` và `prod`.
- Gắn template, quyền và chính sách vòng đời bằng pattern dễ kiểm soát.
- Giữ tên **alias** ổn định cho ứng dụng khi thay đổi physical index hoặc mapping.
- Theo dõi thế hệ dữ liệu khi dùng rollover hoặc reindex, tránh lẫn **schema version** với **generation**.

Điểm cần nắm: Elasticsearch có các **ràng buộc cú pháp tên** do hệ thống áp dụng, nhưng **không áp đặt một thứ tự bắt buộc của domain, environment và version** cho index nghiệp vụ. Quy ước ở bài này là **đề xuất thiết kế nội bộ**, có thể điều chỉnh theo nhu cầu tổ chức.

## 2. Ba tầng tên: index vật lý, alias logic và tên dữ liệu thời gian

Một ứng dụng có thể tương tác với index thông qua tên index thật hoặc alias. Trong hệ thống lớn, nên tách **tên vật lý** khỏi **tên ổn định mà ứng dụng sử dụng**.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Physical index** | Nơi dữ liệu và shard được lưu thực tế; có mapping và settings cụ thể. | `catalog-products-prod-v001-000001` |
| **Read alias** | Tên truy vấn ổn định, có thể chuyển đến index mới. | `catalog-products-prod-read` |
| **Write alias** | Tên ghi ổn định, chỉ rõ đích ghi hợp lệ. | `catalog-products-prod-write` |
| **Index template** | Áp dụng mapping/settings theo `index_patterns` khi tạo index. | `catalog-products-prod-v001-template` |
| **Data stream** | Tên logic cho tập dữ liệu theo thời gian có backing indices được quản lý. | `logs-nginx.access-prod` |

Ví dụ luồng ứng dụng:

```mermaid
flowchart TD
    A["Ứng dụng Java / Spring Data"] --> R["Alias: catalog-products-prod-read"]
    A --> W["Alias: catalog-products-prod-write"]
    R --> P["Physical index: catalog-products-prod-v001-000001"]
    W --> P
    P --> S["Primary / replica shards"]
```

Khi cần chuyển mapping sang phiên bản mới, có thể tạo `catalog-products-prod-v002-000001`, reindex dữ liệu rồi chuyển alias. Ứng dụng vẫn gọi các tên `-read` và `-write`.

**Alias không nhân bản document, không tự thay đổi mapping và không cấp quyền truy cập.** Nó chỉ là tên logic trỏ tới index hoặc data stream theo quy tắc của Elasticsearch.

## 3. Ràng buộc tên index của Elasticsearch

Trước khi đặt quy ước, cần phân biệt **quy định kỹ thuật bắt buộc** với **khuyến nghị nội bộ**.

Theo Create Index API của Elasticsearch:

| Quy tắc kỹ thuật | Ví dụ và hệ quả |
|---|---|
| Tên index phải là **chữ thường**. | `Catalog-Products` không hợp lệ; dùng `catalog-products`. |
| Không chứa dấu gạch chéo ngược (backslash), `/`, `*`, `?`, `"`, `<`, `>`, dấu gạch đứng (vertical bar), dấu cách, `,`, `#` hoặc `:`. | Không dùng `products/prod`, `products prod`, `products:prod`. |
| Không bắt đầu bằng `-`, `_` hoặc `+`. | `_catalog-products` không hợp lệ. |
| Không được là `.` hoặc `..`. | Không dùng tên là dấu chấm đơn/đôi. |
| Tối đa **255 byte** theo UTF-8. | Ký tự nhiều byte làm giới hạn thực tế ngắn hơn 255 ký tự. |
| Tên bắt đầu bằng dấu `.` dành cho mục đích đặc biệt/hidden/system, không nên sử dụng cho index nghiệp vụ thông thường. | Tránh đặt `.catalog-products-prod`. |

Elasticsearch có thể bổ sung quy tắc hoặc giới hạn theo phiên bản/loại tài nguyên; khi triển khai phải kiểm tra Create Index API phù hợp với cluster thực tế. **Chữ thường và độ dài hợp lệ chưa đủ để bảo đảm quy ước dễ vận hành.**

Đề xuất tập ký tự nội bộ nghiêm ngặt hơn:

```text
Cho tên index nghiệp vụ:
  - chỉ dùng a-z, 0-9 và dấu gạch ngang "-"
  - token không rỗng, không chứa dấu cách hoặc dấu tiếng Việt
  - không để liên tiếp "--"; không bắt đầu/kết thúc bằng "-"
  - dùng tên ngắn có nghĩa, không dùng "new", "final", "tmp2" trong production
```

Đây là **quy tắc tổ chức tự chọn**, không phải regex bắt buộc của Elasticsearch. Chẳng hạn Elasticsearch có thể cho phép một số dấu câu hợp lệ khác, nhưng hạn chế bảng chữ cái giúp tên dễ đọc trong API, file cấu hình và script.

## 4. Quy ước vật lý đề xuất: domain, dataset, environment, schema version, generation

Đối với **regular index** chứa dữ liệu nghiệp vụ, bài học chọn quy ước:

```text
<domain>-<dataset>-<env>-v<schema_version>-<generation>
```

Ví dụ:

```text
catalog-products-dev-v001-000001
catalog-products-stg-v001-000001
catalog-products-prod-v001-000001
catalog-products-prod-v002-000001
orders-events-prod-v001-000001
billing-invoices-prod-v003-000001
```

Giải thích từng phần:

| Phần | Ý nghĩa | Giá trị minh họa | Quy ước nhóm đề xuất |
|---|---|---|---|
| `domain` | Miền nghiệp vụ sở hữu dữ liệu. | `catalog`, `orders`, `billing` | Một tên nhất quán theo bounded context; tránh đồng nghĩa như `sale`/`sales`. |
| `dataset` | Loại document hoặc tập dữ liệu có chung mục đích. | `products`, `events`, `invoices` | Không lấy tên class Java hay tên API làm nguồn chân lý. |
| `env` | Môi trường vận hành. | `dev`, `stg`, `prod` | Dùng bộ mã cố định; không trộn `production`/`prd`/`prod`. |
| `v<schema_version>` | Phiên bản **hợp đồng dữ liệu/mapping** được quản lý. | `v001`, `v002` | Tăng có chủ đích khi cần thay đổi hoặc triển khai schema song song. |
| `generation` | Số thứ tự **physical index** trong cùng họ tên; hữu ích cho rollover. | `000001`, `000002` | Sử dụng chữ số, có zero-padding để dễ đọc và tương thích rollover. |

Những token trên nên có một **bảng từ vựng chung** được đội ngũ sở hữu: không để hai nhóm cùng tạo `catalog-products-prod` với ngữ nghĩa khác nhau.

Trong quy ước cố định năm thành phần, nên dùng token `domain` và `dataset` không chứa dấu `-` để hệ thống đọc tên không bị mơ hồ. Nếu cần miền hoặc dataset đa từ, định nghĩa bảng ánh xạ một token đã thống nhất (ví dụ `payment`, `orderitems`) **hoặc** thiết kế dấu phân tách/cấu trúc tên khác có tài liệu rõ ràng. Không dùng một regex tự phát đoán vị trí trường trong chuỗi có nhiều dấu gạch ngang.

### 4.1. Vì sao domain đứng trước dataset?

Domain thể hiện người sở hữu và ranh giới nghiệp vụ: `catalog-products` và `billing-invoices` thuộc những nhóm có dữ liệu, mapping và quyền khác nhau. Prefix theo domain giúp tìm index bằng pattern rõ ràng và giao trách nhiệm.

Ví dụ:

```http
GET /_cat/indices/catalog-*-prod-*?v
GET /_cat/indices/billing-*-prod-*?v
```

Đây là **truy vấn quan sát**, không nên dùng wildcard rộng trong các yêu cầu xóa/cập nhật settings. Pattern tìm kiếm theo tên không tự tạo ra cơ chế bảo mật giữa các domain.

### 4.2. Vì sao environment phải xuất hiện rõ?

Cùng một tập sản phẩm nhưng môi trường dev có thể chứa dữ liệu giả lập, trong khi prod chứa dữ liệu thật. Nếu cluster dùng chung, suffix/prefix môi trường giúp giảm rủi ro ghi nhầm, giúp template và dashboard chọn đúng index.

```text
catalog-products-dev-v001-000001
catalog-products-stg-v001-000001
catalog-products-prod-v001-000001
```

Tuy nhiên, **tên có `prod` không bảo đảm dữ liệu được cô lập**. Với yêu cầu an toàn nghiêm ngặt, tách cluster/project phù hợp và áp dụng Elasticsearch security roles, index privileges, API key, network policy. Không xem tên index là hàng rào chống truy cập.

Nếu mỗi môi trường dùng **cluster vật lý hoàn toàn riêng**, có thể cân nhắc lược bỏ `env` trong physical name. Phải quyết định nhất quán cho toàn tổ chức; không dùng nửa số index có env và nửa số index không có env trong cùng một chuẩn mà thiếu lý do.

### 4.3. Schema version khác Elasticsearch version

`v001` là **phiên bản logic của mapping/hợp đồng dữ liệu**, không phải Elasticsearch 8.x/9.x, phiên bản Maven, phiên bản ứng dụng hoặc số lần deploy.

Ví dụ:

- `v001`: document có `name` kiểu `text`, `price_vnd` kiểu `long`.
- `v002`: chuyển mô hình index cho tên đa ngôn ngữ hoặc thay analyzer/multi-fields theo yêu cầu tìm kiếm mới.
- Cả `v001` và `v002` có thể đồng thời tồn tại trên **cùng cluster Elasticsearch**, để kiểm thử và chuyển đổi có kiểm soát.

Không cần tăng schema version mỗi khi thêm một document hoặc triển khai lại ứng dụng. Cần đánh giá tăng khi có **thay đổi không tương thích hoặc bắt buộc reindex**, chẳng hạn thay kiểu field đã tồn tại hay đổi cách phân tích dữ liệu cần xây lại inverted index. Một số cập nhật mapping/settings có thể thực hiện tại chỗ và không nhất thiết phải tăng tên phiên bản; quyết định dựa trên hợp đồng dữ liệu, khả năng tương thích và chiến lược triển khai.

### 4.4. Generation khác schema version

`000001` là số thứ tự index trong một họ tên. Khi dùng **alias-based rollover**, Elasticsearch có thể tạo `...-000002`, `...-000003` bằng cách tăng suffix số. Generation tăng do cần index mới theo kích thước/thời gian/điều kiện rollover; **không mặc nhiên có mapping mới**.

Ví dụ:

```text
catalog-products-prod-v001-000001   <- schema v001, generation 1
catalog-products-prod-v001-000002   <- schema v001, generation 2
catalog-products-prod-v002-000001   <- schema v002, generation 1
```

Ba tên này không biểu thị cùng một chuyển đổi:

- `v001-000001 → v001-000002` thường là **rollover hoặc thay index vật lý trong cùng schema**.
- `v001-000001 → v002-000001` là **thay phiên bản schema**, thường cần tạo mapping đích và chuyển dữ liệu.
- `v002-000001 → v002-000002` là rollover ở **schema v002**, không phải `v003`.

## 5. Tên alias: ổn định, trung lập với phiên bản

Nếu ứng dụng luôn gọi tên physical index, mỗi lần thay schema hoặc rollover phải sửa cấu hình và đồng bộ deployment. Alias giúp giữ hợp đồng truy cập ổn định:

```text
Physical index: catalog-products-prod-v001-000001
Read alias:     catalog-products-prod-read
Write alias:    catalog-products-prod-write
```

**Không đặt schema version trong alias ổn định** nếu mục tiêu là chuyển sang mapping mới mà ứng dụng không cần đổi tên API. Ví dụ `catalog-products-prod-read-v001` buộc client đổi theo schema; đó có thể là alias tương thích tạm thời nhưng không nên là điểm truy cập mặc định lâu dài.

Alias có thể trỏ đến **một hoặc nhiều index**. Với alias trỏ đến nhiều index, ghi cần một `is_write_index: true` hợp lệ; nếu không xác định write index, Elasticsearch từ chối request ghi. Nếu index alias chỉ trỏ một index, nó có thể là write index ngầm định, nhưng nên đặt tường minh trong hệ thống vận hành.

| Tình huống | Read alias | Write alias |
|---|---|---|
| Một index hiện hành | Trỏ một index. | Trỏ một index có `is_write_index: true`. |
| Đang migration schema | Có thể giữ trên index cũ khi đối chiếu index mới. | Chỉ sang index cũ cho đến điểm cutover đã kiểm soát. |
| Alias-based rollover | Có thể trỏ nhiều generation nếu muốn tìm toàn bộ dữ liệu lịch sử. | Trỏ generation mới nhất; phải chọn write index. |
| Đã hoàn tất cutover | Trỏ index mới; kiểm tra kết quả và quyền. | Trỏ index mới; ghi tiếp từ đây. |

**Lưu ý:** alias không phải lớp cô lập bảo mật. Filter trên alias có thể hạn chế kết quả khi dùng Query DSL nhưng **không áp dụng khi lấy document trực tiếp bằng ID**, và không thay thế security roles/document-level security.

## 6. Thực hành tạo index có tên chuẩn và gắn alias

Ví dụ dưới đây dùng **Kibana Dev Tools Console**, chỉ thực hành trên một cluster có quyền tạo index và quản lý alias. Tên `catalog-products-dev-v001-000001` dành cho lab, không đụng tới dữ liệu production. Nếu tên đã tồn tại, kiểm tra tài nguyên hiện có hoặc chọn một tên lab chưa sử dụng; không tự ý ghi đè/xóa.

### Bước 1: Tạo physical index

```http
PUT /catalog-products-dev-v001-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" }
    }
  },
  "aliases": {
    "catalog-products-dev-read": {},
    "catalog-products-dev-write": {
      "is_write_index": true
    }
  }
}
```

Một primary và không replica phù hợp **chỉ để đơn giản hóa lab một data node**. Trong hệ thống production, số shard/replica phải theo tải và yêu cầu chịu lỗi. Kiểu `name` là `text` để tìm toàn văn; `name.raw`, `sku`, `category` là `keyword` cho lọc/aggregation chính xác.

### Bước 2: Ghi qua write alias, đọc qua read alias

```http
PUT /catalog-products-dev-write/_doc/p001?refresh=wait_for
{
  "name": "Tai nghe Bluetooth không dây",
  "sku": "AUDIO-001",
  "category": "audio",
  "price_vnd": 1299000,
  "active": true
}

GET /catalog-products-dev-read/_search
{
  "query": {
    "match": {
      "name": "Bluetooth"
    }
  }
}
```

Yêu cầu ghi gửi tới `catalog-products-dev-write`; phản hồi có `_index` là tên **index vật lý** `catalog-products-dev-v001-000001`. Yêu cầu tìm kiếm qua read alias trả về các hit từ index mà alias đang trỏ.

### Bước 3: Kiểm tra alias và tên đích

```http
GET /_alias/catalog-products-dev-read
GET /_alias/catalog-products-dev-write
GET /_cat/aliases/catalog-products-dev-*?v
GET /_cat/indices/catalog-products-dev-*?v
```

Nếu lệnh `GET /_alias/...` trả `404`, alias chưa tồn tại hoặc tên sai. Nếu write alias trỏ nhiều index mà không có một write index rõ ràng, thao tác ghi sẽ không được định tuyến như mong muốn.

## 7. Reindex và chuyển alias khi schema thay đổi

Giả sử schema `v002` thêm `tags` và thay đổi cách tổ chức các field. Đây là ví dụ quy trình **tạo index mới, reindex và đổi alias** để giữ nguyên tên ứng dụng. Các lệnh dùng ở **môi trường dev của bài lab**, và giả định physical index cũ có tên `catalog-products-dev-v001-000001`.

### Bước 1: Tạo physical index v002 với mapping mới

```http
PUT /catalog-products-dev-v002-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "tags": { "type": "keyword" }
    }
  }
}
```

Trong ví dụ này, chỉ thêm `tags` thường **không bắt buộc** phải reindex hoặc tăng phiên bản. Ta chủ động tạo `v002` để minh họa cutover. Trong thực tế, nên gắn phiên bản mới với thay đổi schema/analyzer thực sự cần migration, tránh tạo index mới không cần thiết.

### Bước 2: Copy dữ liệu qua Reindex API

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "catalog-products-dev-v001-000001"
  },
  "dest": {
    "index": "catalog-products-dev-v002-000001"
  }
}
```

**Reindex không tự sao chép mapping/settings của index nguồn**, vì vậy index đích phải được tạo với mapping và settings dự định trước. Reindex đọc document từ nguồn và ghi vào đích theo cấu hình; với nhiều dữ liệu có thể chạy bất đồng bộ bằng `wait_for_completion=false` và theo dõi task.

```http
GET /catalog-products-dev-v001-000001/_count
GET /catalog-products-dev-v002-000001/_count
GET /catalog-products-dev-v002-000001/_search
{
  "query": { "term": { "sku": "AUDIO-001" } }
}
```

Số lượng document bằng nhau là điều kiện kiểm tra **cần thiết nhưng chưa đủ**. Cần kiểm tra document mẫu, mapping, kết quả search/aggregation, tính nhất quán ID và các trường nghiệp vụ trước cutover.

**Cảnh báo đồng bộ ghi:** nếu ứng dụng vẫn ghi/update/delete vào v001 khi quá trình reindex chạy, v002 có thể thiếu thay đổi đến sau thời điểm reindex đọc dữ liệu. Reindex **không tự đồng bộ liên tục** hai index. Trong production, cần một kế hoạch kiểm soát ghi: tạm dừng ghi trong cửa sổ chuyển đổi, hoặc dual-write/catch-up có kiểm chứng, rồi chốt đồng bộ trước khi đổi alias. Cũng cần chú ý các request ghi đang chạy dở vào index cũ.

### Bước 3: Chuyển read/write alias trong một yêu cầu

**Chỉ thực hiện sau khi** dữ liệu mới đã được đối chiếu và các ghi tới index cũ được xử lý theo kế hoạch. Để chuyển cả hai alias sang v002:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-dev-v001-000001",
        "alias": "catalog-products-dev-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-dev-v001-000001",
        "alias": "catalog-products-dev-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-dev-v002-000001",
        "alias": "catalog-products-dev-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-dev-v002-000001",
        "alias": "catalog-products-dev-write",
        "is_write_index": true
      }
    }
  ]
}
```

Aliases API xử lý các thay đổi alias như một **cập nhật metadata nguyên tử**, giúp tránh trạng thái chuyển dở nếu hành động hợp lệ. Nhưng một yêu cầu nhiều action **có thể có lỗi ở một action và thành công ở action khác** trong một số tình huống; phải kiểm tra `acknowledged`, `errors`, `action_results` của phản hồi và đọc lại mapping alias, không chỉ dựa vào status HTTP.

```http
GET /_alias/catalog-products-dev-read
GET /_alias/catalog-products-dev-write
GET /catalog-products-dev-read/_search
{
  "query": { "term": { "sku": "AUDIO-001" } }
}
```

Sau cutover, `_index` của kết quả search là `catalog-products-dev-v002-000001`. Các tên alias do ứng dụng gọi giữ nguyên. Tạm giữ index v001 đủ lâu cho việc quan sát và phương án khôi phục đã được phê duyệt; không xóa index cũ ngay khi vừa chuyển.

### 7.1. Nếu cần rollback thì sao?

Chuyển alias **ngược** có thể được thực hiện bằng `POST /_aliases`, nhưng **dữ liệu ghi vào v002 sau cutover không tự quay về v001**. Rollback phải xử lý dữ liệu mới, thứ tự ghi, khả năng tương thích schema và việc đồng bộ ID. Nếu chỉ chuyển alias ngược mà không tính những thay đổi đó, ứng dụng có thể đọc/ghi vào dữ liệu đã cũ.

Vì thế alias mang lại khả năng đổi đích truy cập linh hoạt, **không phải cơ chế sao lưu hoặc đồng bộ dữ liệu hai chiều**.

## 8. Rollover: dùng generation `000001`, `000002`

Với một index đang lớn dần, nhiều hệ thống sử dụng **rollover** để chuyển ghi sang generation mới khi đáp ứng điều kiện kích thước, số document hoặc thời gian. Elasticsearch hỗ trợ rollover target là **alias** hoặc **data stream**.

Trong mô hình alias-based rollover, điều kiện phổ biến gồm:

1. Physical index ban đầu có hậu tố số, chẳng hạn `orders-events-prod-v001-000001`.
2. Alias dùng cho rollover trỏ tới index hiện tại với `is_write_index: true`.
3. Nếu tích hợp **ILM rollover action**, phải cấu hình `index.lifecycle.name` và `index.lifecycle.rollover_alias` phù hợp với policy; lệnh rollover thủ công không nhất thiết cần policy.

Ví dụ thực hành riêng cho **dev**, để tránh lẫn index products với index sự kiện:

```http
PUT /orders-events-dev-v001-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "order_id": { "type": "keyword" },
      "event_type": { "type": "keyword" }
    }
  },
  "aliases": {
    "orders-events-dev-write": {
      "is_write_index": true
    }
  }
}

POST /orders-events-dev-write/_rollover?dry_run=true
{
  "conditions": {
    "max_docs": 10000
  }
}
```

`dry_run=true` cho phép quan sát tên index dự kiến và điều kiện mà không thực hiện rollover. Khi chủ động rollover thật bằng `POST /orders-events-dev-write/_rollover` cùng conditions, Elasticsearch sẽ tạo index `orders-events-dev-v001-000002` khi điều kiện thỏa; index mới trở thành write index. Không suy ra rằng lệnh dry-run làm thay đổi dữ liệu hoặc tạo index.

Nếu read alias cần truy vấn **nhiều generation** thì cấu hình read alias phù hợp hoặc sử dụng mô hình data stream. Trong ví dụ này chưa tạo `orders-events-dev-read`; không mặc định rằng write alias luôn bao phủ mọi generation phục vụ truy vấn lịch sử.

**Rollover không phải migration schema.** Generation tăng không có nghĩa analyzer hoặc mapping đã đổi. Nếu chuyển `v001` sang `v002`, cần thiết kế mapping mới và cách di chuyển dữ liệu phù hợp.

## 9. Khi nào dùng data stream thay cho index và alias?

Dữ liệu **append-only theo thời gian** như log, metrics, trace hoặc sự kiện thường hợp với **data stream**. Elasticsearch tự quản lý các backing index và rollover. Với loại dữ liệu này, ứng dụng nên nhắm tới tên data stream, không tự đặt tên backing index hoặc suy ra cấu trúc backing index từ tên.

Elastic Agent có quy ước thường dùng:

```text
<type>-<dataset>-<namespace>

logs-nginx.access-prod
metrics-system.cpu-prod
```

Ở đây `type` phân loại như logs/metrics, `dataset` mô tả nguồn dữ liệu, `namespace` có thể mã hóa `dev`, `stg`, `prod` hoặc nhóm nghiệp vụ. Với quy ước Elastic Agent, `dataset` và `namespace` có những hạn chế riêng (chẳng hạn không chứa dấu `-`); phải kiểm tra tài liệu tương ứng trước khi chuẩn hóa.

Một data stream cần index template phù hợp và mỗi document phải có `@timestamp` kiểu ngày; backing indices có tên nội bộ thường giống `.ds-<data-stream>-<yyyy.MM.dd>-<generation>`. **Mẫu tên backing index là chi tiết triển khai; không được tự tạo, đổi tên hoặc suy luận nghiệp vụ từ nó.**

| Loại dữ liệu | Lựa chọn thường phù hợp | Cách đặt tên cần ưu tiên |
|---|---|---|
| Danh mục sản phẩm, khách hàng, tồn kho thường xuyên update/delete | Regular index + read/write aliases. | Physical name chứa domain/env/schema/generation; alias ổn định. |
| Log sự kiện, metrics append-only | Data stream và lifecycle. | Tên stream theo `type-dataset-namespace` khi dùng ecosystem Elastic Agent. |
| Dữ liệu chu kỳ cần rollover nhưng có nhiều update theo ID | Có thể cân nhắc index alias và write index thay vì data stream. | Numeric suffix cho index nếu muốn rollover tự động. |
| Kết quả reindex mapping mới | Index vật lý phiên bản mới, cùng alias sau migration. | `v002` thể hiện schema version, không đổi alias ứng dụng. |

Không áp đặt `v001-000001` vào **tên data stream** chỉ vì dùng quy ước regular index. Một tổ chức có thể lưu metadata schema version ngoài tên stream, trong template hoặc hệ thống quản lý schema, để stream name ổn định.

## 10. Index template, pattern và chính sách vòng đời

Tên index không chỉ để đọc. Các hệ thống thường dùng **index template** nhằm áp dụng mapping, settings và alias theo pattern. Ví dụ một template cho schema v001 của dataset products ở môi trường dev:

```http
PUT /_index_template/catalog-products-dev-v001-template
{
  "index_patterns": [
    "catalog-products-dev-v001-*"
  ],
  "priority": 250,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0
    },
    "mappings": {
      "properties": {
        "name": { "type": "text" },
        "sku": { "type": "keyword" },
        "category": { "type": "keyword" },
        "price_vnd": { "type": "long" }
      }
    }
  }
}
```

Đây là **minh họa template riêng biệt**: nếu thực hành ở cluster đã chạy ví dụ mục 6, template này không làm thay đổi index đã tạo trước đó. Template thường được áp dụng **khi tạo index mới** và chỉ khớp pattern cấu hình. Cần kiểm tra thứ tự/priority khi có nhiều template và tránh xung đột với built-in templates.

Nếu `v002` thay mapping, tạo template phù hợp với `catalog-products-dev-v002-*` hoặc chỉ định mapping rõ ràng khi tạo index mới. Không dùng pattern quá rộng như `catalog-*` để gắn một mapping không phù hợp cho tất cả dataset trong domain.

Một số lệnh kiểm tra:

```http
GET /_index_template/catalog-products-dev-v001-template
POST /_index_template/_simulate_index/catalog-products-dev-v001-000002
GET /catalog-products-dev-v001-000001/_mapping
```

Sau khi quy ước tên ổn định, có thể gắn **ILM**, retention hoặc chiến lược snapshot dựa trên pattern. Tuy nhiên lifecycle policy, repository snapshot và quyền truy cập cần được cấu hình riêng; **tên index tự nó không thực thi retention, mã hóa hay sao lưu**.

## 11. Thiết kế tên trong môi trường nhiều nhóm, khu vực hoặc tenant

Không có một hệ thứ tự token áp dụng cho mọi tổ chức. Quy ước năm phần là điểm khởi đầu; bổ sung token chỉ khi nó thay đổi cách quản trị dữ liệu thực sự.

| Nhu cầu | Ví dụ biến thể | Cân nhắc |
|---|---|---|
| Một domain có nhiều dataset | `catalog-products-prod-v001-000001`, `catalog-reviews-prod-v001-000001` | Giữ cùng quy tắc dataset/domain. |
| Khu vực pháp lý hoặc data residency | `catalog-products-eu-prod-v001-000001` | Chỉ thêm region nếu kiến trúc thực sự tách dữ liệu; tên không tự bảo đảm residency. |
| Tenant độc lập và số tenant nhỏ | `catalog-products-tenant42-prod-v001-000001` | Cần đánh giá index-per-tenant, shard overhead và giới hạn quyền trước khi triển khai. |
| Quá nhiều tenant nhỏ | Một index chia sẻ, tenant ID là field và routing phù hợp. | Tên index không nhất thiết chứa tenant; quyền truy cập phải bảo vệ dữ liệu độc lập. |
| Dữ liệu theo kỳ ngày/tháng | `orders-audit-prod-2026.11.29-000001` | Chỉ thêm ngày khi có nhu cầu quản trị theo thời gian; không nhầm ngày với schema version. |

Nếu thêm `region` hoặc `tenant`, hãy công bố **schema tên phiên bản mới cho quy ước**, cập nhật template/role/dashboard và migration script. Tránh bỏ tùy ý token ở giữa khiến hệ thống tự động phân tích tên không thể xác định đâu là `env`.

### 11.1. Vì sao không nên dùng index riêng cho mỗi tenant theo mặc định?

Mỗi index có metadata, mapping, shard và chi phí quản lý cluster state. Hàng nghìn tenant nhỏ tạo hàng nghìn index có thể lãng phí tài nguyên và ảnh hưởng độ ổn định cluster. Chọn giữa index riêng và index chia sẻ phải dựa trên quy mô, tenancy, khả năng phân quyền, truy vấn, tải và chính sách dữ liệu.

**Tên index chỉ là một nhãn quản trị.** Nếu cần bảo mật tenant trong index chia sẻ, phải dùng security thích hợp và quy tắc truy cập ở ứng dụng; không coi `tenant42` trong tên là biện pháp kiểm soát truy cập.

## 12. Quy trình phê duyệt tên mới và kiểm tra tự động

Một dự án có thể duy trì **naming contract** tối thiểu:

```yaml
# Ví dụ tài liệu quy ước trong đội ngũ, không phải elasticsearch.yml.
index_name_pattern: "<domain>-<dataset>-<env>-v<version>-<generation>"
domains: [catalog, orders, billing]
environments: [dev, stg, prod]
version_format: "v + 3 chữ số"
generation_format: "6 chữ số"
read_alias_pattern: "<domain>-<dataset>-<env>-read"
write_alias_pattern: "<domain>-<dataset>-<env>-write"
```

Ví dụ một biểu thức kiểm tra **quy ước nội bộ cố định** (không phải toàn bộ grammar mà Elasticsearch chấp nhận):

```regex
^(catalog|orders|billing)-[a-z][a-z0-9]*-(dev|stg|prod)-v[0-9]{3}-[0-9]{6}$
```

Regex này chỉ chấp nhận ba domain đã đăng ký và một token dataset. Nếu thêm domain/dataset mới phải cập nhật danh sách đã phê duyệt. Một ứng dụng cũng cần kiểm tra **độ dài UTF-8 theo byte**, tên có bị trùng với index/alias/data stream đang tồn tại, và pattern template có va chạm hay không.

Checklist khi tạo tên:

1. **Domain:** ai là đội sở hữu và dữ liệu thuộc bounded context nào?
2. **Dataset:** có phản ánh tập document cùng mapping/mục đích không?
3. **Environment:** có đúng cluster/project và `dev/stg/prod` không?
4. **Schema version:** thay đổi nào cần phiên bản mới? Có kế hoạch migration/reindex không?
5. **Generation:** dùng rollover hay chỉ giữ `000001` làm phiên bản vật lý đầu tiên?
6. **Alias:** application đang dùng read/write alias ổn định hay physical index hard-coded?
7. **Template và quyền:** index_patterns, ILM, mapping và role có áp dụng đúng phạm vi không?
8. **Tính quan sát:** dashboard, logs, alert, snapshot và lệnh quản trị có tìm được theo domain/env không?

Ở CI hoặc script triển khai, có thể dùng một validator để chặn tên không đúng contract **trước khi gửi PUT index**. Validator nên kiểm tra token, cú pháp, UTF-8 byte limit, tình trạng tài nguyên và version schema được phép; không chỉ chạy regex rồi coi tài nguyên đã an toàn.

## 13. Các lỗi thường gặp khi đặt tên index

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| `products` | Không biết domain, env, version hay vòng đời. | `catalog-products-prod-v001-000001` và alias `catalog-products-prod-read`. |
| `Products-PROD-V1` | Chữ hoa không hợp lệ cho index name. | Dùng chữ thường và token được chuẩn hóa. |
| `prod-products-v2-new-final` | Không rõ domain; hậu tố cảm tính, không tự động quản lý được. | Đặt schema version và generation theo quy tắc. |
| `catalog-products-prod-v001-000002` chỉ vì deploy lại ứng dụng | Generation trở thành số deploy giả, sai ý nghĩa rollover. | Chỉ tăng generation khi tạo index vật lý mới có chủ đích. |
| `catalog-products-prod-read-v001` làm alias duy nhất | Buộc app thay tên khi migration. | Dùng alias ổn định `catalog-products-prod-read`. |
| Dùng `catalog-*` cho xóa index | Có thể khớp nhiều env/dataset ngoài dự định. | Xác nhận danh sách index cụ thể; thao tác phá hủy cần đích rõ. |
| Dùng `v009` để biểu diễn Elasticsearch 9 | Lẫn engine version với schema version. | Lưu version engine ở inventory/deployment, index name chỉ phản ánh schema. |
| Giữ mapping v001 trong template khớp cả v002 | Tạo index mới nhận nhầm mapping. | Template theo version/dataset, kiểm tra simulate_index. |
| Dùng `logs-nginx.access-prod` như physical index tự đặt tên và quản lý `.ds-*` bằng tay | Nhầm data stream với backing index được Elasticsearch quản lý. | Truy cập data stream qua tên stream, dùng template/lifecycle phù hợp. |
| Dùng alias filter như giải pháp phân quyền | Một số API, đặc biệt truy xuất document theo ID, không áp dụng alias filter. | Dùng quyền Elasticsearch và bảo vệ dữ liệu ở tầng phù hợp. |

## 14. Bài tập thực hành

**Bài 1: Thiết kế tên theo domain và môi trường.** Chọn ba dataset `products`, `invoices`, `events`, thuộc các domain `catalog`, `billing`, `orders`. Tạo tên cho `dev`, `stg`, `prod` theo schema `v001`, generation `000001`.

*Đáp án mẫu:* `catalog-products-prod-v001-000001`, `billing-invoices-stg-v001-000001`, `orders-events-dev-v001-000001`. Những tổ hợp còn lại áp dụng đúng quy tắc tương tự.

**Bài 2: Chẩn đoán tên không hợp lệ.** Giải thích điều gì sai ở `Catalog-Products`, `/catalog-products`, `catalog products`, `_catalog-products` và `products:prod`.

*Đáp án:* lần lượt là chữ hoa; chứa hoặc bắt đầu bằng `/`; có dấu cách; bắt đầu bằng `_`; chứa dấu `:`. Tất cả vi phạm quy tắc Create Index API.

**Bài 3: Phân biệt schema version và generation.** Tại sao `catalog-products-prod-v001-000010` chưa chắc dùng mapping mới hơn `catalog-products-prod-v001-000002`?

*Đáp án:* cả hai thuộc **v001**; `000010` chỉ là generation vật lý cao hơn, ví dụ do rollover.

**Bài 4: Viết alias cho migration.** Ứng dụng đang dùng `catalog-products-dev-read` và `catalog-products-dev-write` trên `v001-000001`. Hãy nêu cách tạo v002, reindex, kiểm tra kết quả rồi chuyển alias mà không đổi tên ứng dụng.

*Đáp án:* tạo đích `catalog-products-dev-v002-000001` với mapping phù hợp; reindex; xử lý những thay đổi phát sinh trong lúc reindex; dùng một `POST /_aliases` remove/add hai alias; kiểm tra phản hồi và đọc lại đích alias.

**Bài 5: Chọn index hay data stream.** Một dataset chứa log không sửa lại theo ID, có `@timestamp` và cần retention; dataset khác chứa sản phẩm cập nhật tồn kho hằng phút. Hãy chọn mô hình và cách đặt tên.

*Đáp án:* log thích hợp với **data stream** (ví dụ `logs-shop.access-prod`); sản phẩm phù hợp **regular index và alias** (ví dụ `catalog-products-prod-v001-000001` cùng alias `-read`/`-write`).

**Bài 6: Giải thích giới hạn bảo mật.** Nếu `orders-events-prod-v001-000001` có chữ `prod`, liệu tài khoản dev sẽ tự động bị chặn không?

*Đáp án:* không. Cần phân quyền, cơ chế cô lập cluster/project và kiểm soát credential phù hợp.

## 15. Tài liệu tham khảo

- [Elastic — Create an index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-create): các ràng buộc hợp lệ của tên index.
- [Elastic — Index fundamentals](https://www.elastic.co/docs/manage-data/data-store/index-basics): thiết kế tên, alias, template, lifecycle và shard.
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases): alias, `is_write_index`, chuyển alias và giới hạn filter.
- [Elastic — Update aliases API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-update-aliases): cập nhật các alias trong một request.
- [Elastic — Reindex API examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices): sao chép dữ liệu vào physical index mới.
- [Elastic — Index rollover](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover): cách tạo generation mới và điều kiện alias rollover.
- [Elastic — Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams): tên logic data stream và backing indices.
- [Elastic — Elastic Agent data stream naming](https://www.elastic.co/docs/reference/fleet/data-streams): `type-dataset-namespace`.
- [Elastic — Index templates](https://www.elastic.co/docs/manage-data/data-store/templates): template matching, priority và triển khai mapping nhất quán.

Quy ước cần đạt được hai mục tiêu song song: **tên index vật lý giải thích rõ dữ liệu thuộc miền, môi trường và phiên bản nào**, còn **alias cung cấp địa chỉ ổn định cho ứng dụng**. Khi kết hợp với template, lifecycle và quyền phù hợp, nhóm phát triển có thể mở rộng index, thay mapping và chuyển đổi dữ liệu có kiểm soát mà vẫn giữ hệ thống dễ quan sát, dễ vận hành.
