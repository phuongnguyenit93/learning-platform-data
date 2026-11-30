# Join field, quan hệ cha-con và chi phí truy vấn

## 1. Bài toán: khi nào một document cần liên hệ với document khác?

Trong chương **Mô hình tài liệu** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, chúng ta tìm hiểu cách mô hình hóa dữ liệu liên quan trong một hệ thống tìm kiếm document. Elasticsearch được tối ưu cho việc **lập chỉ mục và truy vấn các document**, từ tìm kiếm toàn văn qua analyzer và Query DSL, xếp hạng relevance scoring đến aggregation, vector search và vận hành shard phân tán. Cơ chế **`join` field** là một ngoại lệ có chủ đích: nó cho phép biểu diễn **quan hệ cha-con (parent-child)** giữa các document nằm trong **cùng một index**.

Giả sử hệ thống thương mại điện tử có:

- Một **sản phẩm** với `title`, `category`, `brand`, `price`.
- Hàng nghìn **đánh giá** cho sản phẩm đó, mỗi đánh giá có `review_text`, `rating` và `created_at`.
- Sản phẩm ít thay đổi, nhưng đánh giá được bổ sung, sửa hoặc xóa thường xuyên.

Nhu cầu nghiệp vụ là: “Tìm sản phẩm có đánh giá nhắc đến *chống ồn*” hoặc “Tìm tất cả đánh giá của sản phẩm thuộc danh mục `audio`”. Nếu nhúng toàn bộ đánh giá vào một JSON sản phẩm, mỗi lần sửa một đánh giá có thể khiến phải lập chỉ mục lại document gốc cùng danh sách đánh giá. Tách đánh giá thành document độc lập giúp cập nhật từng đánh giá, nhưng khi tìm xuyên qua quan hệ sẽ phát sinh chi phí join.

Elasticsearch hỗ trợ phương án này qua trường mapping loại `join`. Tuy nhiên, **join không tương đương SQL JOIN**: nó bị giới hạn bởi index, shard, routing và có chi phí bộ nhớ/CPU cao. Với nhiều hệ thống, **denormalization** hoặc `nested` hiệu quả hơn.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **object**, **nested**, **join field** và **document tách riêng nhưng denormalized**.
2. Tạo mapping `join` và index document cha-con với `routing` đúng.
3. Dùng `has_child`, `has_parent` và `parent_id` để thực hiện các truy vấn cơ bản.
4. Phân tích cách **global ordinals**, số lượng con, shard và refresh ảnh hưởng tới hiệu năng.
5. Nhận diện giới hạn về cập nhật, xóa, nhất quán, tính điểm relevance và aggregation.
6. Chọn mô hình dữ liệu dựa trên tỷ lệ đọc/ghi, số lượng con, tần suất cập nhật và SLA.

> **Phạm vi:** bài dùng ví dụ quan hệ một cấp `product → review` trên một Elasticsearch index. Các cú pháp REST minh họa cho những phiên bản Elasticsearch hỗ trợ `join` field. Trước khi đưa vào production, cần xác minh mapping và client thực tế.

## 2. Elasticsearch không vận hành như cơ sở dữ liệu quan hệ

Trong cơ sở dữ liệu quan hệ, có thể dùng các bảng riêng và một khóa ngoại:

```sql
SELECT DISTINCT p.id, p.name
FROM products p
JOIN reviews r ON r.product_id = p.id
WHERE r.review_text LIKE '%chống ồn%';
```

Đoạn SQL trên chỉ nhằm minh họa phép kết hợp giữa các bảng; trong ứng dụng thật có thể dùng full-text search hoặc điều kiện truy vấn khác. Elasticsearch không có cùng cơ chế khóa ngoại, transaction nhiều hàng và SQL JOIN tổng quát để nối tùy ý những tập dữ liệu ở các index.

Một quan hệ trong Elasticsearch có thể được biểu diễn theo nhiều cách:

| Mô hình | Cách lưu | Khi nào đáng cân nhắc |
| --- | --- | --- |
| **Denormalized document** | Sao chép một số dữ liệu liên quan vào document cần tìm kiếm | Đọc nhiều, dữ liệu nhân bản ít thay đổi |
| **Object** | Thuộc tính JSON lồng nhau trong document gốc | Trường hợp một object hoặc không cần bảo toàn quan hệ từng phần tử mảng |
| **Nested** | Danh sách object được lưu bằng các Lucene document ẩn cùng block với document gốc | Cần truy vấn đúng từng phần tử mảng; nhóm con cập nhật tương đối ít |
| **Parent-child qua join field** | Cha và con là **các Elasticsearch document riêng** trong **cùng index và shard** | Số con lớn, con thay đổi thường xuyên, cần truy vấn qua quan hệ |
| **Index riêng + ghép ở ứng dụng** | Cha và con ở index khác nhau; ứng dụng truy vấn rồi ghép theo ID | Có ranh giới hệ thống rõ và số lượng kết quả ghép được kiểm soát |

Điểm quan trọng: cơ chế `join` là **một chiến lược mô hình hóa phục vụ tìm kiếm**, không biến Elasticsearch thành hệ quản trị quan hệ. Nên bắt đầu từ kiểu truy vấn thực tế rồi mới quyết định schema.

## 3. Join field là gì?

`join` là một **kiểu field trong Elasticsearch mapping** cho phép khai báo một hoặc nhiều quan hệ cha-con giữa các **loại document logic** trong một index.

Ví dụ quan hệ:

```text
product (cha)
  ├── review r-201 (con)
  ├── review r-202 (con)
  └── review r-203 (con)
```

Một document `product` và các document `review` được lưu bằng `_id` riêng. Trường `relation` chứa tên vai trò của document:

- Document cha: `"relation": "product"`.
- Document con: `"relation": {"name": "review", "parent": "p-101"}`.

Quan hệ được định nghĩa trong mapping:

```json
{
  "relation": {
    "type": "join",
    "relations": {
      "product": "review"
    }
  }
}
```

Bên trong index, Elasticsearch sử dụng những cấu trúc bổ sung để truy vấn theo ID cha. Một số trường nội bộ có dạng `relation#product` được dùng để lưu thông tin định danh cha trong quan hệ. Người dùng chủ yếu tương tác qua `relation` và Query DSL liên quan.

### 3.1. Các ràng buộc thiết kế quan trọng

1. **Cha và con phải nằm trong cùng index.** Không dùng `join` field để nối trực tiếp index A với index B, càng không nối tùy ý qua nhiều cluster.
2. **Cha và con phải được định tuyến về cùng shard.** Mọi thao tác ghi con cần `routing` thích hợp, thường là `_id` của cha cấp gốc.
3. **Một index chỉ có một join field** trong mapping, dù field ấy có thể mô tả nhiều quan hệ.
4. **Một document chỉ có một parent trong một quan hệ join**; một parent có thể có nhiều child.
5. **Không có khóa ngoại và cascade delete tự động** như RDBMS. Ứng dụng chịu trách nhiệm toàn vẹn quan hệ và quy trình xóa/cập nhật.
6. Elasticsearch hỗ trợ mở rộng cấu trúc quan hệ ở mức hạn chế, nhưng việc thêm nhiều cấp cha-con thường gây chi phí lớn và không phải lựa chọn mặc định.

### 3.2. Tại sao cùng shard là bắt buộc?

Elasticsearch phân phối mỗi index thành nhiều primary shard. Nếu cha nằm ở shard 0 còn con ở shard 2, một phép truy vấn quan hệ có thể phải nối dữ liệu phân tán giữa các shard, trái với cơ chế join mà Elasticsearch hỗ trợ.

```mermaid
flowchart TB
    R["routing = p-101"] --> H["Tính shard đích"]
    H --> S0["Shard A"]
    P["Product p-101"] --> S0
    C1["Review r-201"] --> S0
    C2["Review r-202"] --> S0
    S0 --> J["Join có thể xử lý trong phạm vi shard"]
    S1["Shard B: sản phẩm khác"] -. "Không tự join xuyên shard" .-> J
```

Sơ đồ chỉ mô tả quan hệ logic. Vị trí shard cụ thể phụ thuộc cấu hình routing và số primary shard. Dấu hiệu quan trọng là **cùng routing key phải đưa cha và con về cùng shard group**. Replica shard được sao chép theo shard group; điều này không làm thay đổi yêu cầu routing.

## 4. Tạo index có join mapping

Ví dụ sau dành cho một index thử nghiệm tên `catalog-join-lab`. Ta khai báo `2` primary shard để thấy rõ tác dụng của routing; cấu hình replica có thể thay đổi theo số data node đang chạy.

```http
PUT /catalog-join-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": "review"
        }
      },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "review_text": { "type": "text" },
      "rating": { "type": "byte" },
      "created_at": { "type": "date" }
    }
  }
}
```

Đây là mapping **tường minh**, tránh việc kiểu field thay đổi do payload đầu tiên:

- `title` và `review_text` là `text` để dùng analyzer và tìm kiếm toàn văn.
- `category` là `keyword` để filter/aggregation chính xác.
- `price` là `long` (đơn vị tiền nguyên), `rating` là số nguyên nhỏ, `created_at` là ngày.
- `relation` xác định vai trò `product` hoặc `review`; nó không phải kiểu `nested`.
- `dynamic: "strict"` từ chối field ngoài mapping, giúp nhận diện lỗi ingest của lab.

**Lưu ý:** `number_of_replicas: 0` chỉ đơn giản hóa môi trường một node. Nếu thực nghiệm failover hoặc production, phải thiết kế replica và cơ chế sao lưu phù hợp. Replica **không phải snapshot**.

### 4.1. Đọc lại mapping

```http
GET /catalog-join-lab/_mapping
```

Kỳ vọng có `relation.type = "join"` và `relation.relations.product = "review"`. Nếu index đã tồn tại với mapping khác, lệnh `PUT /catalog-join-lab` sẽ thất bại; không ghi đè index có dữ liệu để tiếp tục bài lab.

## 5. Ghi document cha

Document cha sử dụng tên quan hệ dưới dạng chuỗi:

```http
PUT /catalog-join-lab/_doc/p-101?routing=p-101&refresh=wait_for
{
  "relation": "product",
  "title": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

Tạo sản phẩm thứ hai:

```http
PUT /catalog-join-lab/_doc/p-102?routing=p-102&refresh=wait_for
{
  "relation": "product",
  "title": "Bàn phím cơ không dây",
  "category": "accessories",
  "price": 890000,
  "created_at": "2026-11-02"
}
```

Ta truyền `routing` tường minh cho cả cha để làm rõ sự nhất quán. Với quan hệ đơn cấp này, `routing` của con sẽ là `_id` của cha.

Nếu không có routing tường minh trên cha, Elasticsearch thông thường sử dụng `_id` để chọn shard. Tuy vậy, trong ứng dụng thực, cấu hình routing nhất quán sẽ dễ kiểm tra hơn, nhất là khi cơ chế ghi phức tạp hoặc có nhiều cấp quan hệ.

### 5.1. Kiểm tra document cha

```http
GET /catalog-join-lab/_doc/p-101?routing=p-101
GET /catalog-join-lab/_doc/p-102?routing=p-102
```

Đáp ứng của Index/Get API có `_id`, `_index`, `_source`, và có thể có `_routing` trong metadata. Nếu cần tìm hiểu shard thực sự chứa document, có thể kết hợp routing và truy vấn shard, nhưng không nên phụ thuộc mã shard cố định giữa các cluster có cấu hình khác nhau.

## 6. Ghi document con và quy tắc routing

Document con khai báo cả **tên loại con** và **ID cha** trong field `relation`:

```http
PUT /catalog-join-lab/_doc/r-201?routing=p-101&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Khử tiếng ồn tốt khi đi tàu điện",
  "rating": 5,
  "created_at": "2026-11-10"
}
```

Thêm hai đánh giá khác:

```http
PUT /catalog-join-lab/_doc/r-202?routing=p-101&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Âm thanh rõ, pin tốt, đeo hơi nóng",
  "rating": 4,
  "created_at": "2026-11-12"
}

PUT /catalog-join-lab/_doc/r-203?routing=p-102&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-102"
  },
  "review_text": "Bàn phím gõ êm và kết nối ổn định",
  "rating": 5,
  "created_at": "2026-11-15"
}
```

Điều cần nhớ:

- Với `r-201` và `r-202`, `routing=p-101` để cả hai nằm cùng shard với `p-101`.
- Với `r-203`, `routing=p-102` để cùng shard với `p-102`.
- `relation.parent` xác định **ID cha logic**; `routing` xác định **shard vật lý**.
- Cả hai cần thống nhất. Elasticsearch không bảo đảm mọi sai sót về ID cha/routing sẽ được phát hiện như một ràng buộc khóa ngoại của RDBMS.

### 6.1. Đọc, cập nhật, xóa con cần routing

Lấy document con:

```http
GET /catalog-join-lab/_doc/r-201?routing=p-101
```

Cập nhật phần nội dung đánh giá:

```http
POST /catalog-join-lab/_update/r-201?routing=p-101&refresh=wait_for
{
  "doc": {
    "rating": 4,
    "review_text": "Chống ồn tốt nhưng hơi nóng khi đeo lâu"
  }
}
```

Không có request nào ở trên phải gửi lại toàn bộ danh sách đánh giá của sản phẩm. Đây là ưu điểm của document con độc lập. Dù vậy, **cập nhật document Lucene vẫn là một quá trình tạo phiên bản/ghi lại dữ liệu nội bộ**, không có nghĩa Elasticsearch sửa vài byte tại chỗ.

Xóa một đánh giá:

```http
DELETE /catalog-join-lab/_doc/r-203?routing=p-102&refresh=wait_for
```

Nếu bạn muốn làm tiếp các bài tập cần `r-203`, hãy tạo lại document bằng request ở trên. Với lab truy vấn dưới đây, ta chỉ cần `r-201` và `r-202` để minh họa quan hệ `product → review`.

**Không xóa cha trước khi xử lý con** nếu hệ thống cần toàn vẹn quan hệ. Elasticsearch không tự cascade delete toàn bộ document con khi một parent bị xóa. Quy trình xóa cần thực hiện theo thiết kế nghiệp vụ và có kiểm tra lỗi.

### 6.2. Lỗi routing là lỗi có ảnh hưởng trực tiếp tới kết quả

Giả sử request tạo `r-204` thiếu `routing`:

```http
PUT /catalog-join-lab/_doc/r-204
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Đánh giá mới",
  "rating": 4
}
```

Request dành cho child như trên sẽ bị từ chối vì yêu cầu giá trị routing. Tình huống nguy hiểm hơn là truyền **routing khác với routing của cha**:

```http
PUT /catalog-join-lab/_doc/r-205?routing=p-102
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Dữ liệu bị gắn routing sai",
  "rating": 4
}
```

Vì `routing=p-102` không đại diện cho `p-101`, child có thể nằm trên shard không chứa parent của nó; hành vi join sẽ sai hoặc không thấy quan hệ cần tìm. Với một số phép băm, hai khóa routing khác nhau vẫn có thể tình cờ trỏ cùng shard, nên **không dựa vào việc thử một request và thấy nó có vẻ chạy để kết luận routing đúng**. Ứng dụng phải dùng routing key được quy ước từ đầu.

Khi phát hiện document đã ghi sai routing, cần xử lý qua thao tác đọc/xóa/ghi lại có kiểm soát hoặc quy trình tái lập chỉ mục đúng; `_routing` không phải thuộc tính có thể tùy ý chỉnh “tại chỗ”.

## 7. Truy vấn `has_child`: tìm cha theo dữ liệu con

Câu hỏi nghiệp vụ: “Những sản phẩm nào có **ít nhất một đánh giá** chứa cụm ‘chống ồn’?”

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "chống ồn"
        }
      },
      "score_mode": "none"
    }
  }
}
```

Ý nghĩa:

- `type: "review"` chỉ rõ **loại child**.
- `query` được chạy đối với **document con**.
- `has_child` chuyển kết quả khớp sang **document cha** tương ứng để trả về.
- `score_mode: "none"` bỏ qua điểm relevance của child khi tính điểm parent từ nhánh join; phù hợp nếu chỉ quan tâm điều kiện có/không.

Với dữ liệu mẫu còn tồn tại sau mục 6, sản phẩm `p-101` sẽ phù hợp nếu analyzer nhận diện các từ trong câu đánh giá và query như mong đợi.

### 7.1. Kết hợp điều kiện trên parent và child

Một cửa hàng chỉ muốn sản phẩm thuộc danh mục `audio` và có review chứa “chống ồn”:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        {
          "has_child": {
            "type": "review",
            "query": {
              "match": {
                "review_text": "chống ồn"
              }
            },
            "score_mode": "none"
          }
        }
      ]
    }
  }
}
```

`bool.filter` có thể phù hợp khi điều kiện là tiêu chí cứng không cần ảnh hưởng tới `_score`. Dùng `filter` **không làm chi phí join biến mất**; nó chỉ thay đổi cách điều kiện đóng góp vào điểm relevance và có thể cho phép một số tối ưu phù hợp.

### 7.2. Ngưỡng số lượng child khớp

`has_child` hỗ trợ các giới hạn như `min_children` và `max_children` để yêu cầu số document con khớp nằm trong một phạm vi:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "range": {
          "rating": {
            "gte": 4
          }
        }
      },
      "min_children": 2,
      "score_mode": "none"
    }
  }
}
```

Ví dụ này tìm parent có ít nhất hai review `rating >= 4`, **không phải** tổng số review của sản phẩm bất kể điều kiện truy vấn. Các ngưỡng có thể tăng công việc phải đếm/đối chiếu child; cần đo trên dữ liệu thực.

### 7.3. Lấy một số child khớp bằng `inner_hits`

Nếu muốn giao diện hiển thị “vì sao sản phẩm này được chọn”, có thể lấy một số review khớp:

```http
GET /catalog-join-lab/_search
{
  "size": 10,
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "chống ồn"
        }
      },
      "score_mode": "none",
      "inner_hits": {
        "name": "matching_reviews",
        "size": 2
      }
    }
  }
}
```

`inner_hits` giúp truy vết child phù hợp nhưng gây thêm chi phí lấy dữ liệu, phân trang và serialization. Nên giới hạn `size` và các trường `_source` cần trả về. Không đưa toàn bộ hàng nghìn child của một parent vào mỗi hit của trang kết quả.

## 8. Điểm relevance khi tìm cha từ con

Với `has_child`, score của document cha phụ thuộc `score_mode`:

| `score_mode` | Ý nghĩa khái quát |
| --- | --- |
| `none` | Không dùng điểm child làm điểm parent từ nhánh join |
| `avg` | Tính trung bình điểm các child khớp |
| `max` | Dùng điểm child cao nhất |
| `min` | Dùng điểm child thấp nhất |
| `sum` | Cộng điểm các child khớp |

Ví dụ chọn điểm review cao nhất:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "chống ồn"
        }
      },
      "score_mode": "max"
    }
  }
}
```

Khi đó parent có thể nhận tín hiệu relevance từ child. Tuy nhiên, điểm BM25 của từng review còn phụ thuộc analyzer, độ dài trường, thống kê thuật ngữ và shard. Không thể kết luận review điểm cao hơn đồng nghĩa đánh giá tốt hơn về mặt nghiệp vụ; `_score` phản ánh **độ khớp truy vấn**, không phải chất lượng sao.

Nếu muốn xếp sản phẩm theo điểm tìm kiếm của `title` kết hợp một số tín hiệu review, cần thiết kế chiến lược Query DSL/boost/reranking rõ ràng và kiểm tra bằng bộ dữ liệu đánh giá. Chọn `sum` có thể làm sản phẩm có rất nhiều review được lợi thế hơn sản phẩm ít review ngay cả khi độ phù hợp trung bình không tốt.

## 9. Truy vấn `has_parent`: tìm con theo dữ liệu cha

Chiều ngược lại: “Lấy các đánh giá thuộc những sản phẩm có `category = audio`”.

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "category": "audio"
        }
      },
      "score": false
    }
  }
}
```

Giải thích:

- `parent_type` nêu tên loại parent trong join relation.
- `query` áp dụng lên document cha.
- Kết quả trả về là **document con** có cha khớp điều kiện.
- `score: false` không truyền điểm relevance của parent vào score của child. Nếu thật sự cần điểm của parent tham gia scoring, có thể cân nhắc `score: true` và đo chi phí.

Đây là truy vấn hữu ích khi giao diện làm việc với **review** nhưng cần lọc theo thuộc tính của **product**.

### 9.1. Kết hợp điều kiện trên con và cha

Ví dụ lấy review đánh giá ít nhất 4 sao nhưng chỉ của sản phẩm danh mục audio:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "rating": {
              "gte": 4
            }
          }
        },
        {
          "has_parent": {
            "parent_type": "product",
            "query": {
              "term": {
                "category": "audio"
              }
            },
            "score": false
          }
        }
      ]
    }
  }
}
```

Khi kết quả nhiều, cần phân trang, sort ổn định và cân nhắc điều kiện lọc theo child như `created_at` để hạn chế dữ liệu đọc.

### 9.2. Giới hạn của `has_parent`

Nếu có rất nhiều parent phù hợp với điều kiện, việc liên hệ đến các child có thể tốn tài nguyên. Vì thế, một ứng dụng thường xuyên lọc review theo `category` nên cân nhắc **lưu thêm category vào review** (denormalization) thay cho `has_parent` ở mọi truy vấn. Khi thay đổi category của sản phẩm, ứng dụng cần đồng bộ lại các review tương ứng — đây là đánh đổi giữa **chi phí đọc** và **chi phí cập nhật dữ liệu nhân bản**.

## 10. Truy vấn `parent_id`: tìm con của một cha cụ thể

Nếu đã biết `_id` của sản phẩm, không cần full-text join để tìm review:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

`parent_id` là kiểu truy vấn chuyên dụng để tìm các child thuộc một parent ID cụ thể, với `type` là **tên loại child**.

Có thể giới hạn một shard theo routing khi truy vấn:

```http
GET /catalog-join-lab/_search?routing=p-101
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

Vì các child của `p-101` được ghi với `routing=p-101`, việc truyền cùng routing lúc search có thể tránh fan-out tới shard không liên quan. Đây là tối ưu hữu ích khi ứng dụng đã biết ID cha, nhưng routing **không phải cơ chế phân quyền** và không thay thế kiểm tra quyền truy cập document.

### 10.1. Có thể dùng một trường `parent_id` thông thường thay vì join?

Có. Một thiết kế không dùng join có thể lưu review như:

```json
{
  "product_id": "p-101",
  "review_text": "Chống ồn tốt",
  "rating": 4
}
```

Với `product_id` mapping `keyword`, ứng dụng truy vấn trực tiếp:

```http
GET /reviews-denorm/_search
{
  "query": {
    "term": {
      "product_id": "p-101"
    }
  }
}
```

Ví dụ này giả định index `reviews-denorm` đã được tạo và nạp dữ liệu. Đây **không phải** truy vấn join và thường đơn giản hơn khi chỉ cần “lấy review theo ID sản phẩm”; nếu còn cần lọc theo thuộc tính parent, ứng dụng có thể sao chép các thuộc tính đó vào child hoặc thực hiện hai bước lấy dữ liệu.

## 11. Join và global ordinals: cơ chế tạo chi phí

Một phần chi phí đặc trưng của parent-child đến từ **global ordinals**. Lucene tổ chức thuật ngữ theo từng segment; để xử lý join hiệu quả, Elasticsearch cần ánh xạ định danh cha qua các segment của shard.

Có thể hình dung:

```text
Lucene segment A: parent IDs → ordinal cục bộ
Lucene segment B: parent IDs → ordinal cục bộ
                    |
                    v
      Global ordinal mapping theo shard
                    |
                    v
        has_child / has_parent join
```

**Global ordinals sử dụng bộ nhớ và CPU** để xây dựng/duy trì cấu trúc tra cứu. Join field thường xây dựng chúng theo cách **eager** (chủ động) sau refresh để giảm việc trả giá ở truy vấn đầu tiên; cấu hình `eager_global_ordinals` ảnh hưởng thời điểm thanh toán chi phí này.

### 11.1. Vì sao refresh có thể trở nên đắt?

Sau một đợt indexing hoặc cập nhật child, một lần refresh có thể khiến các cấu trúc cần thiết được xây lại để phản ánh các segment mới. Nếu có nhiều parent ID khác nhau, số segment và lượng thay đổi lớn, quá trình này có thể tiêu tốn bộ nhớ/CPU, làm tăng thời gian refresh và ảnh hưởng độ trễ các request cạnh tranh tài nguyên.

Không nên nghĩ mỗi document mới tự động tạo một global ordinal duy nhất theo quy trình đơn giản; implementation phụ thuộc segment, cache và phiên bản. Điều cần quan sát là **mối liên hệ giữa tốc độ cập nhật, refresh, fielddata/global ordinals và latency**.

### 11.2. Eager và lazy global ordinals

Có thể khai báo rõ cấu hình trên join field khi tạo index:

```http
PUT /catalog-join-ordinals-lab
{
  "mappings": {
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": "review"
        },
        "eager_global_ordinals": true
      }
    }
  }
}
```

Với eager, hệ thống thường trả chi phí xây dựng tại thời điểm refresh, giúp tránh dồn toàn bộ chi phí đó vào truy vấn join đầu tiên sau thay đổi. Nếu tắt eager ở cấu hình phù hợp, truy vấn đầu tiên cần join có thể phải xây ordinals và gặp độ trễ đột biến.

| Chọn cách xây ordinals | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Eager** | Giảm khả năng truy vấn join đầu tiên phải tự xây ordinals | Tăng công việc refresh và bộ nhớ/cpu khi index thay đổi |
| **Lazy** | Giảm phần việc eager tại refresh | Query đầu sau thay đổi có thể chậm, độ trễ khó ổn định |

Không có một thiết lập tốt nhất cho mọi workload. Nếu số parent lớn, tỷ lệ cập nhật cao và truy vấn join thường xuyên, hãy thử cả hai trên bản Elasticsearch thực tế và đo **refresh time, p95/p99 latency, heap, fielddata và throughput**.

### 11.3. Quan sát chi phí trên cluster

Các API có thể dùng trong lab:

```http
GET /_nodes/stats/indices/fielddata,segments,search,refresh?pretty
GET /catalog-join-lab/_stats/search,refresh,segments,fielddata?pretty
GET /_cat/shards/catalog-join-lab?v
```

Một số thống kê là bộ đếm tích lũy từ khi node khởi động. Cần lấy **chênh lệch giữa hai mốc đo** để đánh giá tác động hiện tại. Cũng cần theo dõi heap sau GC, disk I/O và số lượng shard/segment, không chỉ fielddata memory.

### 11.4. Global ordinals không biến join thành phép toán rẻ

Đã xây ordinals không có nghĩa phép join tương đương lọc `term` đơn giản. Elasticsearch vẫn phải tìm child/parent phù hợp, chuyển từ kết quả tập con sang tập cha/con, kết hợp score và có thể fetch `inner_hits`. Số lượng child khớp càng lớn, công việc liên quan càng có thể tốn kém.

## 12. Số lượng parent, child và shard ảnh hưởng ra sao?

Một chỉ số quan trọng là **tỷ lệ child trên parent** và mức phân bố không đều giữa các parent.

| Đặc điểm dữ liệu | Tác động có thể có |
| --- | --- |
| Rất nhiều child dưới một parent | Nhiều lần ghi/tìm tập child của cùng routing key có thể tập trung vào một shard |
| Nhiều parent IDs | Cấu trúc định danh cha và global ordinals có thể lớn hơn |
| Child thay đổi thường xuyên | Refresh, segment lifecycle và xây ordinals tốn thêm tài nguyên |
| Truy vấn `has_child` trên tập child lớn | Nhiều document cần xét và ánh xạ sang parent |
| Truy vấn `has_parent` với nhiều parent khớp | Nhiều document con tiềm năng được chọn |
| `inner_hits` lấy nhiều child cho mỗi parent | Tăng fetch, memory và kích thước response |
| Quá nhiều shard nhỏ | Tăng metadata/coordination/heap overhead |
| Routing key quá tập trung | Shard nóng, độ lệch tải giữa data node |

### 12.1. Routing hotspot

Nếu một sản phẩm nổi tiếng có hàng triệu review và tất cả phải cùng shard với parent, **không thể tùy ý rải child của parent đó qua nhiều shard** mà vẫn dùng join field đúng cách.

Đây là đánh đổi căn bản của parent-child trong Elasticsearch. Khi một quan hệ cực lớn và nóng, cần cân nhắc mô hình khác, ví dụ một index review độc lập partition theo nhu cầu hoặc pipeline tổng hợp dữ liệu phục vụ search mà không cần join trực tiếp.

Không nên tăng số primary shard vô hạn với kỳ vọng giải quyết hotspot của một parent; một routing key cụ thể vẫn chỉ hướng đến một shard tại một thời điểm trong mô hình này.

### 12.2. Replica giúp gì?

Replica cho phép các bản sao shard phục vụ đọc và hỗ trợ sẵn sàng khi node lỗi. Tuy nhiên, **tất cả document liên quan của một shard group được sao chép cùng nhau**; replica không thay đổi ranh giới join theo shard.

Khi lượng query cao, replica có thể giúp phân tải đọc nếu coordinator chọn được bản sao tương ứng. Tác dụng thực tế phụ thuộc tài nguyên node, routing truy vấn, cache, shard placement và loại tải.

## 13. Khi nào `has_child`/`has_parent` đặc biệt đắt?

Các trường hợp cần thận trọng:

1. **Nhiều child phù hợp:** một từ khóa phổ biến trong `review_text` tạo lượng match lớn.
2. **Nhiều parent được xét:** điều kiện parent quá rộng, sau đó phải tìm các child liên quan.
3. **Nhiều tầng join:** ví dụ `product → review → comment` tăng số tầng chuyển đổi và chi phí.
4. **Truy vấn lồng với scoring/inner_hits:** vừa lọc vừa tính điểm và fetch nhiều document.
5. **Refresh thường xuyên:** có nhiều segment mới và global ordinals cần cập nhật.
6. **Nguồn lực heap thấp:** fielddata/ordinals, cache và collector cạnh tranh bộ nhớ.
7. **Quét nhiều index/shard:** phạm vi search rộng làm coordinator thực thi nhiều shard work.

Elasticsearch có thiết lập `search.allow_expensive_queries` để kiểm soát một số loại truy vấn đắt tiền. Khi thiết lập không cho phép expensive queries, các truy vấn join như `has_child` hoặc `has_parent` có thể bị từ chối. Không nên tắt cơ chế bảo vệ trên production chỉ để làm truy vấn vốn quá đắt chạy được; cần xem lại dữ liệu, API và yêu cầu nghiệp vụ.

### 13.1. Lấy dữ liệu trước hay sau khi join?

Nếu UI chỉ cần biết “sản phẩm nào có review thỏa điều kiện”, `has_child` có thể hữu ích. Nhưng nếu UI lại cần tất cả child, thông tin parent phong phú và nhiều phép tổng hợp, tổ hợp nhiều join và inner hits có thể tăng đáng kể công việc.

Một phương án thường rẻ hơn là **lưu các tín hiệu tổng hợp** lên parent:

```json
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth chống ồn",
  "review_count": 1200,
  "average_rating": 4.4,
  "has_noise_cancelling_reviews": true
}
```

Nếu chỉ cần filter `review_count` và `average_rating`, việc cập nhật các trường tổng hợp theo pipeline có thể giúp tránh join lúc đọc. Phải xây cơ chế đồng bộ, xử lý kết quả cuối cùng có thể trễ và đảm bảo tiêu chí tính toán rõ ràng.

## 14. So sánh `nested` với `join` và denormalization

Cả `nested` và `join` đều có thể giữ mối quan hệ giữa phần dữ liệu gốc và các phần liên quan, nhưng **mô hình cập nhật và chi phí truy vấn rất khác**.

### 14.1. Document `nested`

Một sản phẩm có vài biến thể:

```json
{
  "title": "Áo khoác thể thao",
  "variants": [
    {"color": "red", "size": "L"},
    {"color": "blue", "size": "S"}
  ]
}
```

Nếu cần bảo toàn quan hệ cặp `color + size` của từng biến thể, mapping `nested` giúp tìm trên từng phần tử mà không ghép chéo thuộc tính. Nhưng các nested object gắn chặt với root document; cập nhật một phần tử có thể dẫn đến việc lập chỉ mục lại toàn bộ document gốc và các nested document.

### 14.2. Document cha-con

Với `join`, sản phẩm và mỗi review là một document riêng. Cập nhật review `r-201` không yêu cầu gửi lại toàn bộ nội dung của sản phẩm `p-101` hay các review khác.

Đổi lại, truy vấn từ review đến sản phẩm cần `has_child` hoặc `has_parent`, chịu các giới hạn routing và global ordinals.

### 14.3. Document denormalized

Một index chỉ chứa review có thể sao chép thông tin sản phẩm:

```json
{
  "review_id": "r-201",
  "product_id": "p-101",
  "product_category": "audio",
  "product_title": "Tai nghe Bluetooth chống ồn",
  "review_text": "Chống ồn tốt",
  "rating": 4
}
```

Khi tìm review theo `product_category`, ứng dụng chỉ cần một `term` filter, không phải `has_parent`. Nếu sản phẩm đổi danh mục, cần cập nhật các review mang thông tin nhân bản, hoặc chấp nhận nhất quán cuối cùng theo quy tắc nghiệp vụ.

### 14.4. Bảng quyết định

| Tiêu chí | `nested` | `join` parent-child | Denormalized |
| --- | --- | --- | --- |
| Đơn vị cập nhật | Thường phải reindex root document khi thay đổi nested | Cha và con là document độc lập | Mỗi document độc lập; cập nhật thông tin nhân bản có thể fan-out |
| Quan hệ | Trong một root document | Trong một index và một shard | Quan hệ logic qua ID/field được sao chép |
| Truy vấn liên quan | `nested query` | `has_child`, `has_parent`, `parent_id` | Query/filter trực tiếp |
| Chi phí query | Có thêm xử lý nested nhưng thường thuận hơn join giữa document độc lập | Tốn join/global ordinals, có thể đắt | Thường nhanh và đơn giản cho mẫu đọc đã định |
| Khối lượng con lớn | Root document có thể quá lớn/đắt khi cập nhật | Đáng cân nhắc nếu child đông và cập nhật riêng | Tùy thiết kế phân tách và đồng bộ |
| Dữ liệu cha thường thay đổi | Root reindex khi thay đổi | Parent update độc lập | Có thể phải cập nhật nhiều document đã sao chép |
| Hạn chế về routing | Không cần routing riêng cho từng nested object | Bắt buộc cha-con cùng shard bằng routing | Tùy mô hình index và routing lựa chọn |
| Toàn vẹn tham chiếu | Nested nằm trong root | Ứng dụng tự quản lý parent/child | Ứng dụng tự quản lý dữ liệu nhân bản |

**Lựa chọn thường được ưu tiên:** nếu có thể biểu diễn truy vấn hiệu quả bằng denormalization hoặc nested mà chi phí cập nhật chấp nhận được, hãy chọn cách đơn giản đó. Parent-child nên là **lựa chọn có lý do cụ thể**, không phải mặc định vì dữ liệu có quan hệ.

## 15. Quan hệ nhiều loại con và nhiều cấp: được hỗ trợ nhưng cần hạn chế

Một join field có thể chứa nhiều loại con cùng chung một parent:

```http
PUT /catalog-multi-child-lab
{
  "mappings": {
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": ["review", "question"]
        }
      }
    }
  }
}
```

Cấu hình trên mô tả:

```text
product
  ├── review
  └── question
```

Mỗi child vẫn phải có tên loại tương ứng và routing tới shard của product.

Elasticsearch còn có thể biểu diễn chuỗi quan hệ nhiều tầng trong cùng một join field. Tuy nhiên, **khuyến nghị thực tế là tránh nhiều cấp join**: mỗi tầng thêm công việc tra cứu, quản lý routing phức tạp và tăng áp lực tài nguyên. Với nhiều tầng, routing của con phải bảo đảm cùng shard với **tổ tiên gốc**, không chỉ nhìn ID của cha trực tiếp.

Nếu nghiệp vụ bắt đầu có mô hình `product → review → reply → reaction` nhiều tầng, hãy cân nhắc cách thiết kế lại: lưu reply trong index độc lập, denormalize một phần, chỉ số tổng hợp hoặc chuyển phần dữ liệu giao dịch sang cơ sở dữ liệu phù hợp.

## 16. Cập nhật, xóa, toàn vẹn dữ liệu và vòng đời index

### 16.1. Elasticsearch không có cascade delete theo quan hệ join

Xóa document cha không tự động xóa mọi document con. Nếu con vẫn còn, ứng dụng có thể có **orphan documents**: review tham chiếu parent ID không còn tồn tại.

Quy trình ứng dụng có thể gồm:

1. Đánh dấu parent không còn hiển thị hoặc chuyển trạng thái nghiệp vụ.
2. Tìm các child bằng `parent_id` và routing theo parent ID.
3. Xóa/ẩn/cập nhật child theo batch có kiểm tra item errors.
4. Xóa parent sau khi các bước cần thiết đã hoàn thành.
5. Chạy kiểm tra đối soát để phát hiện child không còn parent khi pipeline bị lỗi giữa chừng.

Không có transaction ACID toàn bộ các thao tác này; cần thiết kế idempotency, retry và xử lý lỗi từng batch. Nếu dữ liệu phải có ràng buộc giao dịch mạnh, nguồn sự thật nên nằm ở CSDL nghiệp vụ thích hợp.

### 16.2. Cập nhật parent không tự cập nhật child

Nếu `p-101.category` đổi từ `audio` sang `office`, các truy vấn `has_parent` có thể nhìn thấy giá trị mới sau refresh. Nhưng nếu ứng dụng đã **sao chép** category vào child để tăng tốc query, những giá trị sao chép **không tự thay đổi**; pipeline ứng dụng phải cập nhật.

Đây là sự đánh đổi giữa join và denormalization. Đừng trộn hai mô hình mà không xác định rõ trường nào là source-of-truth và quy trình đồng bộ của chúng.

### 16.3. Thay đổi quan hệ có thể đòi hỏi di chuyển document

Muốn chuyển một child từ parent `p-101` sang `p-102`, không thể chỉ đổi chuỗi `relation.parent` mà bỏ qua routing. Vì shard của hai parent có thể khác nhau, cần xử lý việc di chuyển document bằng các thao tác kiểm soát, ví dụ đọc dữ liệu cũ, xóa với routing cũ rồi index document mới với routing mới và quan hệ đúng.

Nếu quy trình bị lỗi giữa chừng, có thể xuất hiện mất hoặc trùng dữ liệu tạm thời. Cần cơ chế bù trừ/đối soát tùy nghiệp vụ. Không xem thay đổi parent là một thao tác cập nhật trường đơn giản.

### 16.4. Nâng cấp mapping và reindex

Một số thay đổi schema join có thể được hỗ trợ trong giới hạn nhất định, nhưng thay đổi cấu trúc dữ liệu cha-con lớn, đổi tên loại quan hệ hoặc đổi quy tắc routing thường nên được xem là **migration** có kế hoạch.

Phương án an toàn về vận hành:

- Tạo index phiên bản mới với mapping và số shard được thiết kế lại.
- Chuyển dữ liệu cha, con và routing đúng; cần xác minh ID/quan hệ sau chuyển.
- Kiểm tra số lượng, phân phối shard, tìm kiếm có `has_child`/`has_parent` và p95 latency.
- Đồng bộ các thay đổi phát sinh khi reindex; không mặc định quá trình reindex một lần sẽ bắt kịp tất cả lượt ghi mới.
- Chuyển alias khi dữ liệu và truy vấn đã được xác minh.

**Rủi ro quan trọng:** khi reindex document join, phải đặc biệt chú ý bảo toàn **`_routing`** và field quan hệ. Một tập document trông đầy đủ trong `_source` vẫn có thể tìm kiếm sai nếu con được phân phối không cùng shard với cha.

## 17. Chi phí truy vấn: phương pháp đo thay vì phỏng đoán

Có thể mô hình hóa thô thời gian của một query parent-child:

```text
Độ trễ phía client
 ≈ network + queue + query trên shard
   + xử lý join / ordinals + fetch + merge + serialization
```

Đây chỉ là mô hình quan sát; nhiều phần có thể chạy song song. Điều cần làm là đo trên workload có **số parent, số child và cách phân bố giống thực tế**.

### 17.1. Bộ câu hỏi benchmark có ý nghĩa

Hãy chuẩn bị các loại truy vấn tương đương về nghiệp vụ:

1. `has_child` tìm product từ review.
2. `has_parent` tìm review theo category của product.
3. `parent_id` tìm review theo product ID.
4. `term` trên field `product_category` ở index review denormalized.
5. `nested query` trên document giả lập nếu tỷ lệ child đủ nhỏ cho nested.

Khi đo, phải ghi lại cả **chi phí cập nhật** dữ liệu, vì nếu chỉ đo latency đọc, denormalization thường có lợi thế rõ nhưng không phản ánh fan-out khi parent thay đổi.

### 17.2. Các chỉ số phải thu thập

| Chỉ số | Giải thích |
| --- | --- |
| p50, p95, p99 latency phía client | Trải nghiệm truy vấn thường lệ và đuôi trễ |
| `took` của Elasticsearch | Thời gian xử lý theo phản hồi server; khác latency end-to-end |
| Heap used / GC pause | Join/global ordinals và collector có gây memory pressure không? |
| Fielddata/global ordinal memory | Cấu trúc liên quan tới join có lớn không? |
| Refresh time/count | Khi child cập nhật liên tục, refresh có trở nên tốn kém không? |
| Search thread pool / rejected requests | Có hiện tượng hàng đợi hoặc từ chối vì quá tải không? |
| Shard count và routing skew | Có shard nóng do một parent có quá nhiều child không? |
| Disk I/O, CPU và segment count | Indexing/merge hay query đang chiếm tài nguyên? |
| Lỗi item khi ghi và độ trễ đồng bộ | Phương án denormalized có tạo chi phí cập nhật hoặc không nhất quán? |

Ví dụ API quan sát:

```http
GET /_cat/nodes?v&h=name,heap.percent,ram.percent,cpu
GET /_cat/shards/catalog-join-lab?v
GET /_nodes/stats/indices/search,fielddata,refresh,segments?pretty
GET /catalog-join-lab/_stats/search,refresh,segments,fielddata?pretty
```

Với các truy vấn chậm, có thể sử dụng Search Profile trong lab:

```http
GET /catalog-join-lab/_search
{
  "profile": true,
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "chống ồn"
        }
      },
      "score_mode": "none"
    }
  }
}
```

`profile` có overhead và phản ánh chủ yếu phần thực thi query trên shard, không đo trọn mọi chi phí end-to-end như network, queue hoặc fetch. Vì vậy phải kết hợp với latency client, node stats và tải I/O.

### 17.3. Không tối ưu dựa trên ba document lab

Ba document có thể cho kết quả rất nhanh với cả join và nested vì mọi thứ đều vừa bộ nhớ và dữ liệu quá nhỏ. Khi muốn đưa ra quyết định thiết kế, hãy tạo dữ liệu với:

- Nhiều mức `child / parent` khác nhau (ví dụ hàng chục, hàng trăm, hàng nghìn).
- Một vài parent cực lớn bên cạnh nhiều parent nhỏ (skew thực tế).
- Tỷ lệ ghi/đọc đúng workload; đo ngay sau refresh và sau giai đoạn ổn định.
- Số primary shard, data node và replica tương tự môi trường dự kiến.
- Cùng analyzer, kích thước document, body query và kích thước trả về.
- Tải đồng thời từ client, không chỉ request tuần tự một luồng.

Giữ cấu hình nhất quán rồi so sánh phương án theo nhiều lần đo, tránh lấy một lần nhanh nhất làm chuẩn.

## 18. Bài lab: kiểm chứng ba hướng truy vấn

Để bài thực hành có kết quả nhất quán, hãy dùng dữ liệu đã tạo ở mục 5 và 6, gồm `p-101`, `p-102`, `r-201` và `r-202`; `r-203` có thể đã bị xóa ở ví dụ trước.

### Bài tập A — Tìm sản phẩm theo đánh giá

Chạy:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "chống ồn"
        }
      },
      "score_mode": "none"
    }
  }
}
```

**Quan sát:** danh sách `hits.hits` trả về **product**, kiểm tra `_id`, `_source.relation` và các field parent. Thử thêm `inner_hits` để xem review nào đã khớp.

### Bài tập B — Tìm đánh giá theo danh mục sản phẩm

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "category": "audio"
        }
      },
      "score": false
    }
  }
}
```

**Quan sát:** danh sách trả về là **review** của các product thuộc `audio`. Khi lọc category là `accessories`, nếu `r-203` đã bị xóa thì không còn review ở tập mẫu tương ứng.

### Bài tập C — Tìm child theo ID cha

```http
GET /catalog-join-lab/_search?routing=p-101
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

**Quan sát:** `r-201`, `r-202` thuộc parent `p-101`; ghi lại `_routing` và kết quả khi bỏ tham số `routing` ở URL. Cả hai cách vẫn có thể tìm được document, nhưng cách có routing giúp giới hạn shard đích trong tình huống thích hợp.

### Bài tập D — Đếm số review theo product

Tìm hiểu cách dùng **`children aggregation`** (khi được phiên bản hỗ trợ phù hợp) để đi từ bucket parent sang dữ liệu child, hoặc cân nhắc duy trì `review_count` trên document product ở bước ingest. Đo cả chi phí tính toán lúc query và chi phí cập nhật số đếm.

Lưu ý: aggregation liên quan parent-child không phải join tùy ý giữa hai index. Một số query/aggregation có thể dùng field nội bộ `relation#product` hoặc các cơ chế chuyên dụng; phải đọc mapping và kiểm chứng bằng ví dụ thực tế.

### Bài tập E — Điều tra routing

Giả sử một child có `relation.parent = "p-101"` nhưng được gửi với `routing=p-102`. Hãy giải thích vì sao:

- Không thể tin kết quả `has_child` sẽ đúng.
- Query giới hạn `routing=p-101` có thể bỏ sót child.
- Chỉ nhìn `_source` chưa đủ xác minh nơi document được phân bố.
- Sửa lỗi cần kiểm soát cả ID cha, routing và thao tác di chuyển dữ liệu.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho rằng Elasticsearch có SQL JOIN tổng quát | Thiết kế tìm kiếm xuyên index không chạy được như kỳ vọng | Dùng mô hình document/denormalization hoặc join field đúng giới hạn |
| Đặt cha và con ở hai index khác nhau | Không thể dùng cùng join field để liên hệ | Chuyển vào một index hoặc ghép ở ứng dụng |
| Ghi child không có routing | Request có thể bị từ chối; child không được định tuyến đúng | Luôn gắn routing theo quy tắc parent/root ancestor |
| Ghi child với routing của parent khác | Quan hệ không được truy vấn chính xác | Validate parent ID và routing, sửa dữ liệu sai |
| Quên refresh trước khi search trong lab | Vừa ghi xong chưa thấy document | Dùng `refresh=wait_for` có kiểm soát |
| Tìm cha bằng `has_parent` | Nhận sai loại document đầu ra | `has_child` trả parent; `has_parent` trả child |
| Nhầm `parent_id` với field keyword tùy ý | Query không hiểu quan hệ như dự kiến | Chọn đúng `type` child và ID parent theo mapping |
| Dùng `inner_hits` không giới hạn | Response lớn, fetch/heap/latency tăng | Giới hạn `size` và `_source` |
| Tăng shard để rải child của cùng parent | Routing key vẫn tập trung một shard | Cân nhắc tách mô hình hoặc làm việc với hot parent |
| Xóa parent rồi cho rằng child tự xóa | Dữ liệu mồ côi | Thiết kế cleanup/cascade ở ứng dụng |
| Chỉ nhìn `took` của request nhỏ | Bỏ qua skew, GC, ordinals và tải concurrent | Benchmark với dữ liệu đủ lớn và metrics đầy đủ |
| Dùng join cho mọi quan hệ | Tăng chi phí khi denormalization/nested đủ dùng | Thiết kế từ query patterns, đo chi phí đọc và ghi |
| Reindex mà không bảo toàn routing | Parent/child ở shard khác nhau | Tái lập chỉ mục có kiểm soát và kiểm tra routing |

## 20. Tích hợp Java và Spring Data Elasticsearch

Trong Java/Spring Boot, nên đặt yêu cầu routing thành **hợp đồng bắt buộc** của tầng ghi dữ liệu. Dù dùng Elasticsearch Java API Client, Spring Data Elasticsearch hay gọi HTTP trực tiếp, logic ứng dụng cần bảo đảm:

1. **Mapping join được tạo trước khi ingest** và cùng tên quan hệ với dữ liệu gửi đi.
2. Parent và child có ID ổn định, không lẫn `productId` và `reviewId`.
3. Tất cả thao tác với child đều truyền routing key đúng, kể cả Get/Update/Delete/Bulk.
4. Với Bulk API, kiểm tra `errors` và từng item; HTTP 200 không chứng minh mọi child đã được ghi.
5. Kiểm tra search response, lỗi shard, timeout và áp lực tài nguyên khi gọi `has_child`/`has_parent`.
6. Duy trì cơ chế xóa con, sửa quan hệ và đối soát orphan ở tầng nghiệp vụ.

Mã giả ở tầng service:

```java
void indexReview(Review review) {
    String productId = review.productId();
    String reviewId = review.id();

    // Builder/API cụ thể phụ thuộc Elasticsearch Java Client version.
    index(
        "catalog-join-lab",
        reviewId,
        productId, // _routing: bắt buộc để child cùng shard với parent
        Map.of(
            "relation", Map.of(
                "name", "review",
                "parent", productId
            ),
            "review_text", review.text(),
            "rating", review.rating()
        )
    );
}
```

Đây là **mã giả minh họa hợp đồng routing**, không phải một hàm từ SDK có sẵn. Khi viết code thực, dùng builder tương ứng với phiên bản client, cấu hình TLS/credential phù hợp, kiểm tra response và áp dụng timeout/retry. Nếu dùng annotation hoặc kiểu `JoinField` trong Spring Data Elasticsearch, cần xác minh cách cấu hình routing của entity theo phiên bản thư viện đang cài.

Trong các bài học tiếp theo, việc tối ưu Query DSL, relevance scoring và aggregation sẽ hiệu quả hơn khi đã chọn đúng cấu trúc document. Vector search cũng cần thiết kế riêng: không giả định một truy vấn kNN qua nhiều child sẽ có semantics hoặc chi phí giống tìm kiếm từ khóa trên parent-child.

## 21. Câu hỏi tự kiểm tra và quyết định thiết kế

### Câu hỏi 1 — Tại sao phải cùng shard?

Một product có `_id = p-101` trên shard A. Vì sao con cần dùng `routing=p-101`? Nếu con bị định tuyến sang shard B, Elasticsearch có thể join chéo shard tự động như SQL không?

### Câu hỏi 2 — Chọn nested hay parent-child?

Một sản phẩm có 5 biến thể màu/kích thước được cập nhật vài lần mỗi tháng. Một sản phẩm khác có 200.000 review được thêm liên tục. Trong mỗi trường hợp, mô hình nào đáng thử trước và vì sao?

### Câu hỏi 3 — Chuyển câu hỏi nghiệp vụ thành Query DSL

Viết truy vấn cho ba nhu cầu:

1. Tìm **product** có review nhắc đến “bluetooth”.
2. Tìm **review** của product thuộc `category = audio`.
3. Tìm các review có parent `p-101`.

Giải thích loại document được trả về bởi `has_child`, `has_parent` và `parent_id`.

### Câu hỏi 4 — Đọc hiểu chi phí

Một cluster có tốc độ ingest review cao và nhiều truy vấn `has_child`. Sau mỗi refresh, p95 tăng rõ. Global ordinals có thể liên quan như thế nào? Cần đo những chỉ số gì trước khi điều chỉnh `eager_global_ordinals`?

### Câu hỏi 5 — Dữ liệu mồ côi

Một product đã bị xóa nhưng review của nó vẫn còn. Elasticsearch có tự xóa review không? Ứng dụng nên thiết kế quy trình xóa và đối soát như thế nào khi một Bulk request bị lỗi một phần?

### Bài tập quyết định

Một đội phát triển cần cả hai tính năng:

- **Trang tìm sản phẩm:** ưu tiên tốc độ tìm kiếm, lọc theo danh mục và độ nổi bật; có thể sử dụng số review/trung bình rating được cập nhật định kỳ.
- **Trang quản trị review:** liên tục sửa/xóa từng review, tìm review theo ID sản phẩm, một số báo cáo cần lọc theo danh mục sản phẩm.

Hãy so sánh ba phương án: (A) nhúng review như nested vào product, (B) dùng join field, (C) tách review thành index riêng và sao chép các thuộc tính parent cần lọc. Lập bảng đánh giá các yếu tố: chi phí ghi, độ trễ query, số lượng con, consistency, routing, khả năng mở rộng và vận hành. Sau đó chọn phương án dựa trên **mức tải và SLA dự kiến**, không chọn chỉ vì cú pháp query ngắn.

**Ghi nhớ:** `join` field cho phép document cha và con tồn tại độc lập trong **cùng index, cùng shard**, giúp cập nhật child riêng mà không phải lập chỉ mục lại toàn bộ document cha. Đổi lại, `has_child`, `has_parent` và các cấu trúc global ordinals tạo thêm chi phí truy vấn, bộ nhớ và vận hành. Hãy ưu tiên mô hình dữ liệu đáp ứng query pattern với chi phí tổng thể thấp nhất; chỉ dùng parent-child khi lợi ích cập nhật độc lập thực sự lớn hơn chi phí join và routing.
