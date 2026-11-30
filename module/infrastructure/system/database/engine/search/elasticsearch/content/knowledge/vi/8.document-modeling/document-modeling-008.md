# Thiết kế mô hình nhiều khách hàng với index chung hoặc tách riêng

## 1. Bài toán multi-tenancy trong Elasticsearch

Một nền tảng SaaS có thể phục vụ hàng trăm hoặc hàng nghìn doanh nghiệp. Mỗi doanh nghiệp (tenant, hay khách hàng tổ chức) có sản phẩm, đơn hàng và người dùng riêng. Tất cả đều cần tìm kiếm toàn văn, lọc dữ liệu bằng Query DSL, thống kê aggregation và đôi khi tìm kiếm vector. Hệ thống phải bảo đảm:

- Tenant A chỉ được xem và thay đổi dữ liệu của A.
- Truy vấn của tenant nhỏ vẫn nhanh khi tenant lớn đang nhập dữ liệu hoặc chạy báo cáo.
- Số tenant tăng không khiến cluster tạo quá nhiều shard nhỏ và cạn tài nguyên.
- Có thể đổi mapping, nâng cấp analyzer hoặc chuyển tenant lớn sang hạ tầng khác mà ít ảnh hưởng ứng dụng.
- Chi phí lưu trữ, CPU và quản trị phù hợp với quy mô của từng tenant.

Elasticsearch lưu document vào **index**, mỗi index gồm một số **primary shard** và có thể có các **replica shard**. Vì vậy, quyết định quan trọng nhất ở bước mô hình hóa là: **mọi tenant cùng chia sẻ index**, **mỗi tenant có index riêng**, hay **kết hợp hai cách**.

Bài thuộc chương **Mô hình tài liệu** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`. Nội dung kết nối việc chọn index với mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, bảo mật và tích hợp Java/Spring Data Elasticsearch. Trọng tâm là thiết kế dữ liệu và ranh giới tenant, không chỉ là cách đặt tên index.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. So sánh index dùng chung, index tách riêng và mô hình kết hợp theo chi phí, tính linh hoạt, khả năng mở rộng và cô lập.
2. Thiết kế khóa tenant, `_id`, mapping và custom routing để tránh va chạm document hoặc truy vấn sai phạm vi.
3. Hiểu vì sao `tenant_id` filter, routing và filtered alias **không tự tạo cơ chế phân quyền an toàn**.
4. Thực hành tạo index, index document, search và aggregation có phạm vi tenant.
5. Nhận ra tác động của số shard, tenant lớn, số lượng field và các workload khác nhau.
6. Lập kế hoạch tách tenant lớn, reindex, chuyển alias và tích hợp trong ứng dụng Java/Spring Boot.

## 2. Hiểu đúng các lớp cô lập dữ liệu

Một ứng dụng multi-tenant có nhiều mức cô lập, không nên đánh đồng:

| Mức | Ví dụ | Mức độ cô lập |
|---|---|---|
| Document | `tenant_id` là trường `keyword` trên mọi document | Chung index và shard; ứng dụng phải giới hạn truy vấn, cập nhật, xóa. |
| Shard | Dùng custom routing theo tenant trong index chung | Có thể gom dữ liệu tenant vào shard nhất định; **không phải** ranh giới phân quyền hay phân bổ tài nguyên độc lập. |
| Index | `tenant-a-products-v1`, `tenant-b-products-v1` | Cấu hình mapping, settings, lifecycle và một phần quyền có thể quản lý theo index. |
| Cluster | Tenant lớn có cluster riêng | Cô lập mạnh hơn về tài nguyên, sự cố và vận hành, đổi lại chi phí cao. |
| Ứng dụng | Identity, authorization, audit, rate limit, quota | Quyết định ai được phép truy cập tenant nào; áp dụng trước khi gửi request xuống Elasticsearch. |

Chỉ thêm `tenant_id` không khiến Elasticsearch tự động từ chối một truy vấn không có filter. Chỉ đưa tenant vào `routing` cũng không bảo mật dữ liệu: routing là cách chọn shard, không phải một chính sách cho phép hay từ chối truy cập.

Một hệ thống an toàn phải xác định tenant được ủy quyền từ **identity/session/token đã được xác thực**, áp dụng quyền trên mọi API, và kiểm soát thông tin tài khoản dùng để truy cập Elasticsearch. Các tính năng bảo mật ở mức Elasticsearch như index privileges, document-level security (DLS) hoặc field-level security (FLS) có thể bổ sung lớp bảo vệ tùy phiên bản, license và môi trường triển khai.

## 3. Phương án A: một index chung cho nhiều tenant

### 3.1. Cấu trúc dữ liệu

Mỗi loại tài nguyên có một hoặc một nhóm index chung. Ví dụ `saas-products-v1` chứa sản phẩm của mọi doanh nghiệp:

```json
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Bàn phím cơ không dây",
  "category": "keyboard",
  "price_vnd": 1290000,
  "active": true
}
```

Document khác có `tenant_id: "tenant-b"` nhưng nằm trong cùng index. Cần đặt `tenant_id` là `keyword` để filter và aggregation theo giá trị chính xác.

```text
                SaaS search service
                         |
                         v
              index: saas-products-v1
             +------------------------+
             | shard 0       shard 1  |
             | Tenant A      Tenant B |
             | Tenant C      Tenant D |
             | ...          ...       |
             +------------------------+
                cùng mapping / settings
```

Sơ đồ chỉ minh họa khả năng phân bố. Nếu không có custom routing, document của một tenant có thể nằm trên nhiều shard. Nếu routing theo tenant, nhiều tenant nhỏ có thể vẫn cùng chia sẻ một shard.

### 3.2. Ưu điểm

- **Ít index và ít shard hơn** so với tạo index riêng cho mỗi tenant nhỏ.
- Dễ dùng chung mapping, analyzer, index template và cơ chế vận hành.
- Có thể xử lý tập tenant rất lớn với số lượng document nhỏ mỗi tenant mà không tăng tuyến tính số index.
- Những thay đổi schema thống nhất được triển khai một lần cho nhóm dữ liệu dùng chung.
- Dễ phân tích xu hướng toàn hệ thống khi quyền truy cập cho phép, vì dữ liệu nằm trong cùng cấu trúc.

### 3.3. Nhược điểm và rủi ro

- **Lỗi thiếu tenant filter** có thể làm lộ dữ liệu khách hàng khác nếu chỉ dựa vào ứng dụng kiểm soát.
- Các tenant chung shard, CPU, heap, I/O, refresh/merge và tài nguyên truy vấn; tenant nhiều dữ liệu hoặc query nặng có thể gây hiệu ứng *noisy neighbor*.
- Mapping và analyzer thường phải thống nhất. Một tenant muốn kiểu field khác dễ dẫn tới xung đột schema hoặc quá nhiều field.
- Snapshot/restore, thời hạn lưu trữ, xóa theo tenant và quản trị dữ liệu riêng khó hơn tách index.
- Nếu routing theo đúng tenant ID, một tenant cực lớn có nguy cơ tạo **hot shard**, vì phần lớn dữ liệu và truy vấn của tenant ấy dồn vào một shard.

Phương án này thường phù hợp với **rất nhiều tenant nhỏ và trung bình**, có schema tương đồng, yêu cầu cô lập tài nguyên vừa phải và một nền tảng authorization được xây dựng cẩn thận.

## 4. Phương án B: mỗi tenant có index riêng

Mỗi tenant có index vật lý và có thể có alias riêng:

```text
                 SaaS search service
                          |
               tenant-aware resolver
                 /        |         \
                v         v          v
       tenant-a-products  tenant-b-products  tenant-c-products
              |                 |                 |
        index v1            index v1           index v1
         shard(s)            shard(s)           shard(s)
```

Ví dụ:

- `tenant-a-products-v1` chứa sản phẩm của tenant A.
- `tenant-b-products-v1` chứa sản phẩm của tenant B.
- `tenant-a-products-read` và `tenant-a-products-write` là alias của A.

### Ưu điểm

1. **Ranh giới index rõ ràng:** index privileges, alias và cấu hình lifecycle có thể quản lý theo tenant.
2. **Linh hoạt mapping/settings:** tenant đặc thù có thể cần analyzer, số shard, retention hoặc cấu hình vector khác.
3. **Dễ quản trị vòng đời:** có thể snapshot, restore, reindex hoặc xóa index của một tenant theo quy trình được ủy quyền.
4. **Dễ theo dõi quy mô riêng:** thống kê kích thước index và tài nguyên liên quan tường minh hơn.
5. **Thuận tiện chuyển tenant lớn:** có thể chuyển index/alias hoặc thậm chí tách cluster theo kế hoạch.

### Nhược điểm

1. Mỗi index thường có ít nhất một primary shard; số tenant lớn dễ tạo nhiều **small shards** và metadata cluster lớn.
2. Mỗi replica tăng thêm số shard copy. Ví dụ 2.000 tenant × (1 primary + 1 replica) đã tạo **4.000 shard copies**, chưa tính các loại dữ liệu khác.
3. Nhiều index/template/alias/role làm provisioning, nâng cấp schema và theo dõi vận hành phức tạp.
4. Dù tách index, nếu tất cả cùng cluster và node, CPU/I/O/heap vẫn có thể bị chia sẻ. **Index riêng không đồng nghĩa tài nguyên phần cứng riêng.**
5. Truy vấn chung nhiều tenant có thể phải fan-out qua rất nhiều index/shard.

Phương án này hợp lý khi **ít tenant nhưng mỗi tenant có dữ liệu lớn**, cần vòng đời riêng, schema khác biệt hoặc quyền quản lý ở cấp index. Không nên tự động tạo index mới cho từng tenant nhỏ chỉ vì có thể làm vậy.

## 5. Phương án C: kết hợp index chung và index riêng

Trong thực tế, một mô hình **hybrid** thường hiệu quả:

- Các tenant nhỏ dùng `saas-products-shared-v1`.
- Những tenant lớn hoặc có yêu cầu riêng dùng `tenant-enterprise-x-products-v1`.
- Ứng dụng có một **tenant catalog** lưu tenant thuộc placement nào: shared hay dedicated, tên read/write alias, routing policy và schema version.

```text
          Tenant đã được xác thực
                    |
                    v
           Tenant placement catalog
            /                    \
       small tenants          large tenants
            |                    |
            v                    v
      shared index        dedicated index/cluster
      + tenant filter        + tenant authorization
      + custom routing       + policy riêng
            \                    /
             \                  /
              v                v
               Search service API
```

**Tenant placement phải là dữ liệu cấu hình có kiểm soát**, không xây bằng cách nối trực tiếp chuỗi tenant do client cung cấp vào tên index. Có thể chuyển một tenant khi khối lượng dữ liệu hoặc yêu cầu SLA thay đổi, nhưng phải quản lý trạng thái migration và tính nhất quán.

### Bảng lựa chọn nhanh

| Tiêu chí | Index chung | Index riêng | Hybrid |
|---|---|---|---|
| Hàng nghìn tenant nhỏ | Thường hiệu quả về shard overhead | Dễ tốn metadata và shard | Tenant nhỏ chia sẻ, lớn tách riêng |
| Schema giống nhau | Thuận lợi | Lặp cấu hình nếu không có template | Thuận lợi nếu có schema chuẩn |
| Schema khác nhau đáng kể | Dễ xung đột | Dễ tùy chỉnh | Tùy chỉnh cho nhóm đặc biệt |
| Isolation về thao tác quản trị | Khó hơn | Tốt hơn ở mức index | Linh hoạt |
| Isolation tuyệt đối về tài nguyên | Không | Không nếu vẫn chung cluster | Có thể tách cluster cho tenant đặc biệt |
| Tăng trưởng không đồng đều | Có nguy cơ hot shard | Dễ tăng quy mô một tenant | Dễ chuyển tenant vượt ngưỡng |
| Chi phí vận hành | Ít index nhưng cần kỷ luật filter/security | Nhiều index, template, shard/role | Cần thêm tenant placement và migration |

**Không có ngưỡng cố định** kiểu “100 tenant thì index chung, 101 tenant thì index riêng”. Quyết định phải dựa vào số document, dung lượng segment, query throughput, p95/p99 latency, tốc độ ghi, giới hạn heap, chi phí recovery và yêu cầu cô lập thực tế.

## 6. Thiết kế khóa tenant, document ID và routing

### 6.1. Field `tenant_id` là bắt buộc trong mô hình index chung

Index chung nên có field dạng `keyword`:

```json
{
  "mappings": {
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": { "type": "text" }
    }
  }
}
```

Các request tìm kiếm, aggregation, update-by-query hoặc delete-by-query phải có ranh giới tenant đúng với người gọi. Chỉ validate field khi index document là chưa đủ: nếu một consumer làm rơi `tenant_id` hoặc ghi nhầm giá trị, ứng dụng có thể truy vấn sai dữ liệu về sau.

### 6.2. `_id` trong index chung phải tránh va chạm

Tenant A và B đều có thể có sản phẩm nghiệp vụ `p-1001`. Nếu dùng một index chung và cùng `_id=p-1001`, hai document có nguy cơ ghi đè nhau khi vào cùng shard. Với custom routing khác nhau, cùng `_id` còn có thể nằm trên **hai shard khác nhau**, làm các thao tác GET/UPDATE/DELETE khó dự đoán khi thiếu routing.

Nên sinh một `_id` ổn định, duy nhất theo tenant và thực thể, ví dụ:

```text
tenant-a--p-1001
tenant-b--p-1001
```

Nếu tenant ID hoặc khóa nghiệp vụ có thể chứa dấu phân tách, hãy dùng cơ chế ghép có cấu trúc, escape rõ ràng hoặc một ID toàn cục ổn định từ nguồn dữ liệu; đừng dựa vào phép nối dễ va chạm. Không nhúng token, mật khẩu hoặc PII vào `_id`. ID ổn định hỗ trợ retry idempotent ở mức định danh, nhưng không tự loại bỏ tình trạng event cũ ghi đè phiên bản mới.

Với index riêng cho từng tenant, có thể dùng `_id=p-1001` vì mỗi index đã tạo một namespace ID độc lập. Tuy nhiên, nếu hệ thống chuyển dữ liệu giữa các kiểu lưu trữ, cần chiến lược chuyển đổi ID được thiết kế sẵn.

### 6.3. Custom routing có tác dụng gì?

Mặc định, Elasticsearch phân phối document trên shard dựa trên metadata định tuyến. Có thể đặt `routing=tenant-a` khi index:

```http
PUT /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Bàn phím cơ"
}
```

Trong index không dùng cơ chế phân vùng routing đặc biệt, các document có cùng routing thường được đưa đến **cùng một primary shard**. Khi search với `routing=tenant-a`, coordinator có thể giới hạn shard cần truy vấn, giảm fan-out.

Nhưng cần nhớ:

- **Routing không phải filter bảo mật.** Trên cùng shard có thể có nhiều tenant khác nhau, nên query vẫn phải filter `tenant_id`.
- **Routing phải nhất quán.** GET/UPDATE/DELETE document đã được ghi với custom routing phải truyền đúng routing để tìm đúng shard.
- **Routing không bảo đảm cô lập hiệu năng.** Nhiều tenant có thể cùng shard, và tenant cực lớn có thể làm shard ấy quá tải.
- **Routing không xác thực tenant.** Elasticsearch không tự kiểm tra giá trị `routing` có trùng `_source.tenant_id` hay không. Ứng dụng/pipeline phải bảo đảm sự nhất quán này.
- **Không đổi tùy tiện thuật toán tạo routing key.** Thay đổi routing khi dữ liệu cũ còn tồn tại có thể làm GET trả not found, tạo bản sao document hoặc làm dữ liệu bị phân tán sai.

Một lựa chọn nâng cao cho tenant rất lớn là partitioned routing; cấu hình này có ràng buộc riêng và phải được thiết kế từ lúc tạo index. Thường giải pháp dễ quản trị hơn là chuyển tenant quá lớn ra index riêng.

## 7. REST lab: tạo index chung và giữ phạm vi tenant

Ví dụ chạy trong Kibana Dev Tools trên cluster thử nghiệm. Các tên index được chọn riêng để tránh chạm dữ liệu production. Cấu hình một replica bằng 0 chỉ nhằm phù hợp với máy lab một node; cần thiết kế lại khi triển khai có yêu cầu chịu lỗi.

### Bước 1 — Tạo index với routing bắt buộc

```http
PUT /saas-products-shared-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

Ý nghĩa:

1. `tenant_id` và `category` là `keyword` cho filter/aggregation.
2. `name` cho full-text, `name.raw` cho exact/sort/aggregation.
3. `price_vnd` dùng `long` vì lưu đơn vị VND nguyên.
4. `dynamic: strict` chặn field lạ trong document nguồn, nhưng **không kiểm tra một tenant có quyền gửi document hay không**.
5. `_routing.required: true` buộc request ghi document sử dụng routing. Nó không bắt buộc routing phải bằng `tenant_id`; ứng dụng phải đảm bảo ràng buộc đó.

### Bước 2 — Ghi hai tenant, ID duy nhất toàn index

```http
PUT /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a&refresh=wait_for
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Bàn phím cơ không dây",
  "category": "keyboard",
  "price_vnd": 1290000,
  "active": true,
  "created_at": "2026-11-29T03:00:00Z"
}

PUT /saas-products-shared-v1/_doc/tenant-b--p-1001?routing=tenant-b&refresh=wait_for
{
  "tenant_id": "tenant-b",
  "product_id": "p-1001",
  "name": "Bàn phím văn phòng",
  "category": "keyboard",
  "price_vnd": 550000,
  "active": true,
  "created_at": "2026-11-29T03:10:00Z"
}

PUT /saas-products-shared-v1/_doc/tenant-a--p-1002?routing=tenant-a&refresh=wait_for
{
  "tenant_id": "tenant-a",
  "product_id": "p-1002",
  "name": "Chuột không dây",
  "category": "mouse",
  "price_vnd": 490000,
  "active": true,
  "created_at": "2026-11-29T03:20:00Z"
}
```

Các lệnh dùng `refresh=wait_for` để phục vụ bài lab: sau khi request trả thành công, thay đổi được chờ cho đến khi tìm kiếm có thể thấy. Production thường để refresh theo chu kỳ cho luồng ghi lớn để tiết kiệm tài nguyên.

### Bước 3 — Search phải có cả routing và tenant filter

```http
GET /saas-products-shared-v1/_search?routing=tenant-a
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "không dây" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "active": true } }
      ]
    }
  }
}
```

Lệnh có hai vai trò tách biệt:

- `routing=tenant-a` **thu hẹp shard** cần truy vấn theo cách dữ liệu đã được ghi.
- `term tenant_id=tenant-a` **thu hẹp document** được xét trong truy vấn.

Trong ứng dụng SaaS, server phải **ràng buộc tenant từ identity đã xác thực**, không cho client tự chọn tùy ý một `tenant_id` khác. Ngay cả khi truy vấn này đúng về mặt logic, chỉ riêng filter vẫn chưa phải một ranh giới bảo mật đủ mạnh nếu tài khoản Elasticsearch có quyền truy cập trực tiếp toàn bộ index.

### Bước 4 — GET/UPDATE/DELETE phải dùng đúng routing

```http
GET /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a

POST /saas-products-shared-v1/_update/tenant-a--p-1001?routing=tenant-a&refresh=wait_for
{
  "doc": {
    "price_vnd": 1190000
  }
}

GET /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a
```

Với thao tác update theo `_id`, API không tự filter dữ liệu theo `tenant_id` như Query DSL. Authorization phải được thực hiện trước khi gọi thao tác theo ID. Nếu dùng routing sai hoặc bỏ routing (trong index yêu cầu routing), thao tác sẽ lỗi hoặc không tìm thấy document tùy trường hợp và API.

### Bước 5 — Aggregation không được trộn dữ liệu tenant khác

```http
GET /saas-products-shared-v1/_search?routing=tenant-a
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Không được chỉ lọc `hits.hits` ở Java sau khi nhận response rồi vẫn dùng aggregation từ một query toàn index. Aggregation đã được tính ở server; nếu request thiếu tenant filter, nó có thể **trộn số liệu của nhiều tenant** dù ứng dụng cố giấu hit không thuộc quyền.

### Bước 6 — Quan sát shard

```http
GET /_cat/shards/saas-products-shared-v1?v

GET /saas-products-shared-v1/_search_shards?routing=tenant-a

GET /saas-products-shared-v1/_search_shards?routing=tenant-b
```

`_search_shards` cho thấy shard mục tiêu theo routing. Hai tenant có thể tình cờ cùng shard vì hash/routing và số shard hữu hạn; đừng suy từ routing rằng mỗi tenant luôn có shard riêng.

## 8. Bảo mật: đừng dùng filtered alias làm hàng rào phân quyền

Elasticsearch hỗ trợ alias có filter:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "saas-products-shared-v1",
        "alias": "tenant-a-products-search",
        "filter": {
          "term": { "tenant_id": "tenant-a" }
        },
        "search_routing": "tenant-a"
      }
    }
  ]
}
```

Alias này có thể giúp chuẩn hóa các **truy vấn tìm kiếm** của tenant A và giới hạn shard phù hợp. Nhưng **filtered alias không phải biện pháp bảo mật**, vì:

1. Filter của alias được áp dụng cho các truy vấn tìm kiếm, **không được áp dụng như một bộ lọc quyền cho Get Document API theo `_id`**.
2. Nếu tài khoản client còn quyền trên concrete index hoặc alias khác, client có thể đi đường khác mà không qua filter dự kiến.
3. Chỉ dựa vào tên alias không ngăn được request cố ý gửi một đường dẫn khác trong hệ thống có quyền quá rộng.
4. Sự phân tách tenant còn phải áp dụng cho update, delete, Bulk, multi-get, update-by-query, delete-by-query, PIT, aggregation và các công cụ quản trị.

### Các lớp bảo vệ nên kết hợp

| Lớp | Việc cần làm |
|---|---|
| Identity & authorization | Xác thực người gọi, xác định tenant được phép truy cập, kiểm tra quyền ở từng API nghiệp vụ. |
| Tenant-aware data access | Tạo request ở server từ tenant context; tránh xây query từ tenant ID tùy ý do client gửi. |
| Elasticsearch credentials | Dùng role tối thiểu cần thiết, tách quyền provisioning/migration với quyền đọc/ghi runtime. |
| Document-level security | Khi gói tính năng và triển khai hỗ trợ, cấu hình DLS để bảo vệ document ở tầng Elasticsearch, không chỉ tầng ứng dụng. |
| Network & secrets | Không để người dùng cuối truy cập trực tiếp Elasticsearch bằng credential có quyền xuyên tenant; bảo vệ connection và API key. |
| Audit & testing | Ghi dấu truy cập, thử truy vấn/GET/aggregation/CRUD chéo tenant và kiểm tra phản hồi bị từ chối. |

Trong môi trường index riêng, role có thể giới hạn index tenant cụ thể. Nhưng ngay cả khi đó, ứng dụng vẫn cần xác thực tenant và đảm bảo **đường dẫn được chọn** khớp identity đã được ủy quyền. Index khác nhau trên cùng cluster vẫn chia sẻ một số tài nguyên hệ thống.

## 9. Thiết kế mapping cho nhiều tenant: schema chung hay tùy biến?

### 9.1. Schema chung cần một hợp đồng dữ liệu

Nếu index chung, cùng tên field nên có cùng ngữ nghĩa trên mọi tenant. Không nên để tenant A gửi `price` là số còn tenant B gửi `price` là text, vì một field trong mapping không thể tùy biến kiểu theo từng document.

Một mô hình schema thường gồm:

- Các trường bắt buộc: `tenant_id`, entity ID, timestamp, status.
- Các trường nghiệp vụ dùng chung: `name: text`, `category: keyword`, `price_vnd: long`.
- Một số trường mở rộng đã được thiết kế: `attributes` dạng `nested` hoặc `flattened` tùy truy vấn.
- Vector embedding có model, chiều vector và similarity rõ ràng nếu dùng semantic search.

`dynamic: strict` giúp phát hiện field lạ; `dynamic: false` có thể giữ field trong `_source` nhưng không index. Với các thuộc tính tùy biến của hàng nghìn tenant, mở dynamic mapping cho mọi khóa dễ gây **mapping explosion** và tăng cluster state.

### 9.2. Tùy biến schema theo từng tenant

Nếu tenant enterprise yêu cầu analyzer ngôn ngữ, vector model hoặc cấu trúc nested rất khác biệt, thường nên cân nhắc index riêng. Tạo hàng trăm field kiểu `tenant_a_custom_field_1` trong index chung khiến mapping khó kiểm soát.

Khi dùng `flattened` cho object thuộc tính động, cần nhớ loại này không có cùng hành vi numeric/range và quan hệ object như các field tường minh. Khi cần truy vấn điều kiện thuộc **cùng một phần tử** trong mảng object, `nested` mới là lựa chọn phù hợp; nó có chi phí lưu trữ và truy vấn riêng.

### 9.3. Analyzer, relevance scoring và vector search giữa tenant

Với full-text search kiểu BM25, các thống kê từ trong shard có thể chịu ảnh hưởng phân bố nội dung giữa các tenant khi chúng cùng shard. Thứ hạng của tenant nhỏ có thể bị tác động gián tiếp bởi dữ liệu của tenant khác; tenant filter không nhất thiết tạo một corpus thống kê độc lập.

Nếu từng tenant yêu cầu tuning relevance rất khác nhau, index riêng tạo điều kiện cấu hình, đánh giá và quản lý mapping riêng. Đây không phải bảo đảm mọi score sẽ giống một chỉ mục đơn nhất toàn tenant: index riêng vẫn có thể có nhiều shard và chịu các quy tắc scoring phân tán.

Với vector search, có thêm vấn đề chiều embedding, loại model và cấu hình approximate nearest neighbors. Hai tenant có embedding khác số chiều hoặc cách huấn luyện không tương thích khó dùng chung một field vector. Có thể tách theo nhóm model hoặc index riêng, thay vì ép mọi tenant chung một mapping `dense_vector`.

## 10. Quản trị shard và nguy cơ tenant lớn

### 10.1. Vì sao index-per-tenant có chi phí nền?

Một shard là Lucene index có segment, metadata, cache và chi phí quản lý; ngay cả shard rất nhỏ vẫn tiêu thụ tài nguyên. Nhiều index nhỏ kéo theo chi phí cluster state, shard allocation, recovery, file handle, heap và hoạt động điều phối.

Ví dụ 3.000 tenant, mỗi tenant 1 index có 1 primary + 1 replica tạo ra 6.000 shard copies cho **chỉ một loại document**. Nếu còn orders, tickets, logs và vectors với chiến lược tương tự, số shard tăng nhanh. Đây chỉ là phép minh họa về quy mô, không phải một ngưỡng giới hạn kỹ thuật cố định.

### 10.2. Vì sao routing theo tenant có thể tạo hot shard?

Nếu tenant A có 200 triệu document và routing cố định `tenant-a`, phần lớn dữ liệu thuộc một shard đích. Shard đó có thể nặng hơn nhiều so với shard còn lại, khiến ghi, merge, query và recovery mất cân đối.

Các hướng giải quyết cần đánh giá:

- Di chuyển tenant lớn sang index riêng với nhiều primary shard phù hợp.
- Cân nhắc partitioned routing nếu yêu cầu thiết kế và phiên bản hỗ trợ; không thay đổi tùy tiện trên index đang chứa dữ liệu.
- Tách các nhóm dữ liệu có workload rất khác nhau (search sản phẩm so với logs) bằng index thích hợp.
- Giảm query quá đắt, giới hạn kích thước response, dùng PIT/`search_after` cho phân trang lớn.
- Theo dõi riêng mức tiêu thụ của tenant và đặt rate limit/quota ở tầng ứng dụng.

Không nên thiết lập số shard chỉ dựa trên số tenant. Khi sizing, cần đo: dung lượng shard, shard count trên node, tốc độ ingest/refresh, p95/p99 search latency, QPS theo tenant, mức độ lệch tenant và thời gian phục hồi một shard sau lỗi node.

### 10.3. Aliases và lifecycle

Với index riêng, dùng `tenant-a-products-read` và `tenant-a-products-write` làm tên logic, trỏ đến index vật lý `tenant-a-products-v1`. Điều này hỗ trợ reindex/migration theo version mà code runtime không đổi tên index.

Với index chung, alias cũng có ích cho schema version, nhưng cần nhớ **một index chứa nhiều tenant**: việc chuyển alias của toàn index chung có thể ảnh hưởng tất cả tenant cùng dùng nó. Một tenant có yêu cầu retention đặc biệt không nên được giả định là có thể xóa các shard riêng chỉ từ trường `tenant_id`.

Snapshot/restore theo index phù hợp với tài nguyên index vật lý; muốn khôi phục **một tenant** bên trong shared index thường cần xử lý trích xuất/lọc document và kiểm tra tính nhất quán. Snapshot là cơ chế backup/phục hồi dữ liệu, không thay thế tenant authorization.

## 11. Thực hành với index riêng và alias tenant

Giả sử tenant B cần index riêng để áp dụng mapping hoặc SLO khác. Tạo index:

```http
PUT /tenant-b-products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  },
  "aliases": {
    "tenant-b-products-read": {},
    "tenant-b-products-write": {
      "is_write_index": true
    }
  }
}
```

Vẫn giữ `tenant_id` trong dữ liệu của dedicated index nếu cần audit, đối soát và khả năng chuyển đổi ngược. Có thể ghi document bằng ID nghiệp vụ, vì chỉ chứa một tenant:

```http
PUT /tenant-b-products-write/_doc/p-1002?refresh=wait_for
{
  "tenant_id": "tenant-b",
  "product_id": "p-1002",
  "name": "Màn hình 27 inch",
  "category": "monitor",
  "price_vnd": 3690000,
  "active": true,
  "created_at": "2026-11-29T04:00:00Z"
}

GET /tenant-b-products-read/_search
{
  "query": {
    "match": {
      "name": "màn hình"
    }
  }
}
```

Trong thực tế, tenant-aware resolver chỉ chọn alias này nếu identity đã được ủy quyền cho tenant B. Ở dedicated index, không cần custom routing theo tenant nếu không có lý do hiệu năng cụ thể; thêm routing tùy tiện sẽ gây phức tạp khi GET/update/delete.

## 12. Chuyển một tenant từ shared index sang dedicated index

Đây là hoạt động phải được thiết kế cẩn thận vì dữ liệu có thể tiếp tục thay đổi trong khi reindex. Giả sử A tăng quy mô và cần rời `saas-products-shared-v1` để chuyển sang `tenant-a-products-v1`.

### Quy trình logic

1. **Xác định tenant và phạm vi:** chỉ tenant A, các entity liên quan, yêu cầu quyền và kế hoạch đổi routing/ID.
2. **Tạo index đích** với mappings, analyzer, shard count, replica và aliases theo hợp đồng mới.
3. **Nạp bản chụp dữ liệu ban đầu:** reindex document của A từ index chung hoặc lấy trực tiếp từ cơ sở dữ liệu nguồn.
4. **Thu các thay đổi phát sinh:** dùng event log/outbox, sequence/version hoặc cơ chế catch-up; tránh bỏ lỡ ghi/xóa xảy ra trong khi copy.
5. **Đối soát:** số document, ID, field, dữ liệu tìm kiếm và aggregation theo tenant; xác minh từ các luồng ứng dụng thật.
6. **Chuyển tenant placement:** cập nhật resolver/alias theo một quy trình có trạng thái, kèm khả năng rollback và kiểm soát concurrent writes.
7. **Dọn dữ liệu shared sau khi kiểm tra:** thực hiện có kiểm soát, vì xóa sớm có thể gây mất dữ liệu hoặc lỗi search. Giữ thông tin audit theo chính sách.

### Ví dụ reindex chỉ document của A

Sau khi tạo `tenant-a-products-v1` có mapping phù hợp:

```http
POST /_reindex
{
  "source": {
    "index": "saas-products-shared-v1",
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    }
  },
  "dest": {
    "index": "tenant-a-products-v1",
    "routing": "discard"
  }
}
```

`dest.routing: "discard"` bỏ routing tùy chỉnh từ nguồn để index riêng có thể dùng đường GET/UPDATE thông thường theo `_id` mà không cần routing tenant, nếu schema đích không yêu cầu routing. Nếu muốn đổi `_id` từ `tenant-a--p-1001` thành `p-1001`, cần thêm bước chuyển ID được thiết kế và kiểm tra va chạm; câu lệnh mẫu giữ nguyên ID của document.

**Reindex không tự chuyển mapping/settings và cũng không tự giải quyết ghi/xóa đồng thời.** Kết quả có thể chứa version conflict, lỗi từng document và task kéo dài; phải xem phản hồi, đối soát dữ liệu và thực hiện catch-up. Dữ liệu đã xóa ở nguồn trong lúc copy cần xử lý riêng, tránh resurrect document.

### Chuyển alias hoặc tenant placement

Nếu ứng dụng dùng index/alias riêng theo tenant, có thể chuẩn bị alias ở đích và cập nhật catalog điều phối. Nếu trước đó ứng dụng dùng trực tiếp một alias chung cho toàn bộ tenant, **không thể chỉ chuyển alias chung sang index của A** vì như vậy sẽ làm các tenant còn lại bị ảnh hưởng.

Trong mô hình hybrid, chuyển bản ghi cấu hình placement của A theo phiên bản và có kiểm soát là hướng tự nhiên. Khi cutover, phải giải quyết các request đang bay, worker ingest cũ, consumer retry và cách xử lý delete event. Có thể tạm đóng băng ghi trong thời gian ngắn, dùng dual-write có kiểm chứng, hoặc catch-up theo log đến một checkpoint trước khi chuyển — lựa chọn phụ thuộc yêu cầu nghiệp vụ.

## 13. Tích hợp Java/Spring Boot: tenant-aware access

Tầng ứng dụng phải tách việc **xác định tenant được phép** khỏi việc **xây dựng request Elasticsearch**. Ví dụ Java API Client ở dưới minh họa luồng shared index với tenant context đã qua authorization:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.Map;

public class TenantProductSearch {
    private final ElasticsearchClient client;
    private final String sharedIndex = "saas-products-shared-v1";

    public TenantProductSearch(ElasticsearchClient client) {
        this.client = client;
    }

    // authorizedTenantId phải lấy từ identity đã được xác thực,
    // không lấy nguyên từ query parameter tự do của client.
    public void save(String authorizedTenantId, String productId,
                     Map<String, Object> source) throws IOException {
        // validate source.tenant_id == authorizedTenantId
        // trước khi index; không tin giá trị tenant_id do caller tự gửi.
        String id = authorizedTenantId + "--" + productId;
        client.index(i -> i
            .index(sharedIndex)
            .id(id)
            .routing(authorizedTenantId)
            .document(source)
            .refresh(Refresh.WaitFor));
    }

    public SearchResponse<Map> search(String authorizedTenantId)
            throws IOException {
        return client.search(s -> s
            .index(sharedIndex)
            .routing(authorizedTenantId)
            .size(10)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(authorizedTenantId))))),
            Map.class);
    }
}
```

Đây là đoạn minh họa thiết kế API; phần comment `validate source.tenant_id` phải được **triển khai thật** trước khi dùng production. Cách ghép ID trong ví dụ chỉ an toàn khi thành phần tenant/product được chuẩn hóa và không thể tạo ra chuỗi nhập nhằng; sử dụng một bộ mã hóa khóa ổn định cho hệ thống thật.

Một service production còn cần:

- Authorization theo user/tenant/role trước khi truy cập Elasticsearch.
- Resolver dùng placement catalog để chọn shared hoặc dedicated index; không nối thẳng input tenant vào URL tùy ý.
- Tenant filter mặc định trong mọi search/count/aggregation; routing phải khớp chính sách ghi.
- Kiểm tra quyền của thao tác theo ID, Bulk, reindex hoặc delete-by-query, không chỉ search.
- Kiểm soát version, retry, timeout, circuit breaker và rate limiting theo tenant.
- Logging/audit tenant ID đã chuẩn hóa, không ghi credential hoặc payload nhạy cảm.

Trong Spring Data Elasticsearch, repository hoặc `ElasticsearchOperations` cũng phải được bọc qua service có tenant context. Tránh một repository dùng tên index chung mà các controller được phép gọi tùy ý `findAll()` hoặc query không tenant filter. Với index name động theo placement, cần xem cách phiên bản Spring Data đang dùng hỗ trợ index coordinates, routing và custom queries.

### Kiến trúc service đề xuất

```text
HTTP request
  |
  v
Authentication / Authorization
  | -> authorized tenant_id
  v
Tenant-aware SearchService
  | -> chọn index placement
  | -> gắn tenant filter nếu shared
  | -> gắn routing nếu shared policy yêu cầu
  | -> kiểm tra CRUD / aggregation / export
  v
Elasticsearch Java Client / Spring Data Operations
  |
  v
Shared index hoặc dedicated index
```

Nếu service sử dụng một API key có quyền toàn cluster, chỉ cần một nhánh code bỏ lọt filter đã có thể gây rủi ro. Nên thu hẹp quyền ở tầng Elasticsearch khi khả thi, và thêm các kiểm thử negative cases chuyên biệt cho cross-tenant access.

## 14. Giám sát và các chỉ số cần đo

Chiến lược multi-tenancy nên được đánh giá bằng dữ liệu tải thực, không chỉ bằng số lượng tenant.

| Chỉ số | Ý nghĩa đối với thiết kế |
|---|---|
| Số tenant theo nhóm kích thước | Cho thấy tenant nhỏ chiếm đa số hay có vài tenant vượt trội. |
| Document count/bytes per tenant | Ước lượng nhu cầu chuyển tenant lớn sang index riêng. |
| Số shard trên node, shard size | Nhận diện small-shard overhead hoặc shard quá lớn. |
| Indexing throughput và refresh/merge time | Xác định tenant ghi lớn ảnh hưởng tenant khác hay không. |
| Search QPS, p95/p99 latency theo tenant | Quan sát noisy neighbor và SLA từng nhóm. |
| Tỷ lệ query có tenant context đúng | Phát hiện đường truy vấn thiếu filter/routing từ log hoặc instrumentation. |
| Bulk item failures, rejected requests, circuit breaker | Nhận diện cluster quá tải hoặc sai mapping/pipeline. |
| Thời gian reindex/catch-up và sai lệch đối soát | Xác minh khả năng thực hiện migration khi tenant lớn lên. |

Một số REST API quan sát kỹ thuật:

```http
GET /_cat/indices/saas-products-shared-v1?v

GET /_cat/shards/saas-products-shared-v1?v

GET /saas-products-shared-v1/_stats/indexing,search,refresh,merge,store

GET /_cluster/health
```

Chúng cho biết thống kê ở mức index/shard hoặc cluster; không mặc nhiên cung cấp đầy đủ metrics **theo tenant** trong shared index. Muốn đo mức tải từng tenant, ứng dụng cần gắn metric label tenant có kiểm soát cardinality, phân loại request, log hoặc tracing hợp lý. Tránh tạo metric label với số tenant vô hạn gây nổ cardinality monitoring.

## 15. Lỗi thường gặp và hướng khắc phục

| Lỗi/triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Search trả sản phẩm của tenant khác | Query thiếu/misconfigured `tenant_id` filter hoặc index resolver sai | Xác thực tenant context, bắt buộc filter, thêm kiểm thử cross-tenant, cân nhắc DLS. |
| GET theo `_id` trả dữ liệu không đúng tenant | Kiểm soát authorization theo ID thiếu; filtered alias không bảo vệ GET | Kiểm tra quyền trước GET, dùng ID có namespace và chính sách bảo vệ ở tầng Elasticsearch. |
| GET trả not found dù search thấy | Document ghi bằng custom routing nhưng GET dùng routing khác | Lưu và truyền lại routing nhất quán trong GET/UPDATE/DELETE. |
| Cùng `_id` có hai bản ghi khác shard | Ghi cùng ID với routing khác nhau | Dùng ID toàn cục ổn định, kiểm tra routing và tránh thay đổi chính sách định tuyến. |
| Tenant nhỏ có search chậm khi tenant lớn nhập hàng | Noisy neighbor, shared shard I/O/CPU/merge | Đo theo tenant, rate limit, tối ưu query, tách tenant lớn. |
| Cluster state/heap tăng khi thêm tenant | Quá nhiều index/shard riêng lẻ | Nhóm tenant nhỏ vào index chung, giảm small shards, xem lại replica và template. |
| Có dữ liệu lạ trong mapping | Dynamic fields từ tenant không thống nhất | Schema contract, `dynamic: strict/false` phù hợp, `flattened`/index riêng cho custom schema. |
| Migration thiếu document cập nhật gần đây | Reindex không theo kịp ghi/xóa đồng thời | Outbox/event log, catch-up, checkpoint, đối soát và cutover có kiểm soát. |
| Aggregation hiển thị doanh số tất cả khách hàng | Aggregation được tính trước khi filter kết quả ở client | Đặt tenant filter **trong Elasticsearch query** trước khi aggregation. |
| Filter alias có vẻ đúng nhưng API khác vẫn đọc chéo | Alias không là security boundary; privilege quá rộng | Áp dụng authorization toàn diện và privilege theo tài nguyên/DLS khi phù hợp. |

## 16. Bài tập tình huống và câu hỏi tự kiểm tra

### Tình huống A: 5.000 tenant nhỏ

Một SaaS có 5.000 tenant, mỗi tenant trung bình vài nghìn sản phẩm, schema giống nhau và một số tenant hiếm khi có lượt tìm kiếm. Hãy phân tích:

1. Vì sao tạo 5.000 index × 2 shard copies có thể gây chi phí vận hành lớn?
2. Nếu dùng shared index, cần tạo field nào và áp dụng filter/authorization ở đâu?
3. Custom routing giúp giảm fan-out như thế nào và khi nào có thể gây hot shard?
4. Có nên dùng filtered alias như hàng rào bảo mật? Vì sao?

### Tình huống B: một enterprise tenant tăng trưởng đột biến

Tenant X chiếm 70% dữ liệu và phần lớn request tìm kiếm trong shared index. Họ còn muốn analyzer riêng, chỉ mục vector dùng model khác và lịch snapshot/restore riêng. Hãy đề xuất:

1. Khi nào nên chuyển X sang dedicated index hoặc cluster?
2. Tạo mapping/settings đích và kiểm soát shard count thế nào?
3. Quy trình copy dữ liệu, bắt kịp thay đổi, chuyển placement và đối soát ra sao?
4. Vì sao chỉ chạy `_reindex` rồi đổi alias ngay có nguy cơ mất cập nhật?

### Câu hỏi kiểm tra

1. Trong shared index, `_id` có nhất thiết duy nhất toàn cluster không? Vì sao cần namespace theo tenant?
2. Routing theo tenant có tự ngăn người dùng truy vấn dữ liệu tenant khác không?
3. Sự khác nhau giữa index isolation và cluster isolation về CPU/heap/I/O?
4. Vì sao một tenant cực lớn với `routing=tenant-id` có thể làm lệch tải?
5. Chỉ filter `hits.hits` ở Java có đủ để aggregation không lộ số liệu tenant khác không?
6. Vì sao nhiều tenant nhỏ cần tránh số lượng shard tuyến tính theo tenant?
7. Khi nào per-tenant mapping đáng giá hơn chi phí duy trì nhiều index?
8. Việc thêm field `tenant_id` vào `_source` có thay thế được authorization và DLS không?
9. Sau khi chuyển tenant từ shared sang dedicated, vì sao phải chú ý ID, routing và event trễ?
10. Những chỉ số nào cần quan sát để quyết định chuyển tenant trước khi SLA bị ảnh hưởng?

## 17. Tài liệu tham khảo

- [Index routing](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field) — metadata `_routing` và custom routing.
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) — truy vấn trên index, alias, routing và kết quả search.
- [Document-level and field-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level) — giới hạn quyền truy cập tài liệu/trường theo tính năng triển khai.
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — alias filter, search routing và write index.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — thiết kế schema cho document.
- [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) — tái lập chỉ mục và đổi routing ở đích.
- [Index modules](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — settings và cấu hình index.

**Ghi nhớ:** multi-tenancy trong Elasticsearch là quyết định về **cách phân bố document, shard, mapping, quyền truy cập và vận hành**. Shared index giảm chi phí nền cho nhiều tenant nhỏ nhưng đòi hỏi filter, authorization và quản lý noisy neighbor chặt chẽ. Dedicated index giúp quản lý riêng từng tenant nhưng tăng shard và chi phí quản trị. Hybrid cho phép chọn chiến lược theo thực tế và chuyển tenant khi cần. Dù chọn cách nào, **routing, alias và trường `tenant_id` không thay thế chính sách bảo mật**; dữ liệu phải được truy cập theo tenant đã xác thực, ghi/đọc nhất quán và có quy trình migration kiểm chứng đầy đủ.
