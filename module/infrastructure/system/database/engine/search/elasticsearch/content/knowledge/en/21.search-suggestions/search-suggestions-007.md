# Kết hợp trọng số, bộ lọc nghiệp vụ và loại bỏ gợi ý trùng

Một hệ thống gợi ý tìm kiếm tốt cần làm được ba việc cùng lúc: đưa gợi ý phù hợp lên đầu, chỉ hiển thị những gợi ý được phép theo nghiệp vụ và tránh lặp lại cùng một lựa chọn. Elasticsearch cung cấp nhiều cơ chế để thực hiện việc này, nhưng mỗi cơ chế giải quyết một phần khác nhau.

**Completion suggester** phù hợp với gợi ý điều hướng theo tiền tố và có thể xếp hạng bằng `weight`, lọc/boost bằng context và loại gợi ý trùng bằng `skip_duplicates`. **Search-as-you-type** phù hợp khi cần truy vấn văn bản nhiều từ, lọc bằng các điều kiện `bool.filter` và xếp hạng bằng relevance score. Khi cần loại nhiều document đại diện cho cùng một lựa chọn, có thể dùng `collapse` trên một khóa chuẩn hóa hoặc gộp ở tầng ứng dụng.

Bài học thuộc chương **Gợi ý tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt completion suggester, search-as-you-type và suggester sửa lỗi chính tả.
2. Thiết kế mapping và dữ liệu gợi ý có trọng số.
3. Kết hợp popularity/priority với category hoặc business context.
4. Áp dụng điều kiện tenant, trạng thái hiển thị, tồn kho và locale.
5. Hiểu giới hạn của context filtering và tránh coi context là một bộ lọc bool tùy ý.
6. Loại gợi ý trùng bằng `skip_duplicates`, `collapse` và canonical key.
7. Kết hợp completion với truy vấn full-text trong một API.
8. Tích hợp, đo lường và kiểm thử chất lượng gợi ý trong Java/Spring.

> Ví dụ REST API dùng cú pháp Elasticsearch 8.19/9.x. Các tham số có thể thay đổi theo phiên bản; đối chiếu tài liệu của cluster đang chạy.

## 1. Xác định loại gợi ý cần xây dựng

Elasticsearch có nhiều cách hỗ trợ trải nghiệm nhập đến đâu gợi ý đến đó. Chọn đúng loại ngay từ đầu giúp mapping, ranking và filtering đơn giản hơn.

| Cơ chế | Mục đích | Điểm mạnh | Giới hạn cần nhớ |
|---|---|---|---|
| `completion` suggester | Gợi ý tiền tố nhanh, ví dụ nhập “tai nghe” | Tốc độ lookup cao, hỗ trợ weight, context và skip duplicates | Completion index nằm trong memory; filter nghiệp vụ chủ yếu qua contexts |
| `search_as_you_type` | Tìm document theo cụm từ đang nhập | Prefix/infix, Query DSL đầy đủ, kết hợp bool filter và scoring | Cần query phù hợp và index thêm các subfields |
| `term` suggester | Gợi ý từ thay thế khi người dùng gõ sai | Tìm candidate theo edit distance | Gợi ý theo token, không phải danh sách sản phẩm hoàn chỉnh |
| `phrase` suggester | Đề xuất cách sửa cả cụm từ | Xem xét thống kê đồng xuất hiện của các từ | Cần mapping n-gram/shingle và tốn công cấu hình hơn |

Ví dụ:

- Người dùng nhập `"tai nghe son"` và muốn thấy “Tai nghe Sony WH-1000XM5” ngay lập tức → completion hoặc search-as-you-type.
- Người dùng nhập `"samsng"` và muốn sửa thành “samsung” → term/phrase suggester hoặc fuzzy search.
- Người dùng nhập `"tai nghe"` nhưng chỉ được xem sản phẩm đang bán, còn hàng, thuộc tenant của mình → search-as-you-type với bool filter, hoặc completion có business context được backend kiểm soát.

**Không dùng term/phrase suggester để thay thế completion.** Term và phrase suggester tập trung sửa lỗi chính tả; completion tập trung điều hướng đến lựa chọn đã được lập chỉ mục.

## 2. Mô hình trọng số và bộ lọc nghiệp vụ

Một gợi ý có thể mang nhiều thuộc tính:

| Thuộc tính | Vai trò | Ví dụ |
|---|---|---|
| Text hiển thị | Nội dung trả về cho người dùng | `Tai nghe Sony WH-1000XM5` |
| Popularity | Mức độ được tìm/chọn gần đây | 920 lượt chọn |
| Priority | Ưu tiên do merchandising hoặc nghiệp vụ | Sản phẩm chiến dịch |
| Tenant | Phạm vi dữ liệu của cửa hàng/khách hàng | `shop-42` |
| Locale | Ngôn ngữ hoặc thị trường | `vi` |
| Visibility/status | Có được phép gợi ý không | `active`, `visible` |
| Availability | Có còn hàng hoặc còn hiệu lực không | `in_stock` |
| Canonical key | Định danh nội dung để loại trùng | `product:sku-1001` |

Nên tách hai nhóm quyết định:

- **Điều kiện bắt buộc:** tenant, quyền xem, trạng thái active, visibility, tồn kho nếu nghiệp vụ yêu cầu. Document không thỏa điều kiện phải bị loại.
- **Tín hiệu xếp hạng:** popularity, featured, ưu tiên chiến dịch, độ khớp văn bản. Các tín hiệu này chỉ thay đổi thứ tự của document đã hợp lệ.

Không nên dùng một trọng số lớn để bù cho điều kiện bắt buộc. Một sản phẩm hết hàng hoặc không thuộc tenant vẫn phải bị loại, dù popularity rất cao.

### 2.1. Hai kiểu ranking thường gặp

Với completion suggester, trọng số được gắn ngay khi index suggestion:

```text
suggestion score
    = indexed weight
      × matching context boost
```

Với truy vấn full-text, relevance score xuất phát từ query và có thể được điều chỉnh bởi field boost, bool should hoặc function_score:

```text
final score
    = text relevance
      + optional business boosts
```

Đây là cách mô tả khái niệm, không phải công thức chung cho mọi loại query. Cách kết hợp score thực tế phụ thuộc query type, boost, score_mode và boost_mode.

### 2.2. Chuẩn hóa thang trọng số

Không nên lấy số lượt tìm kiếm thô làm weight không giới hạn. Một sản phẩm nổi tiếng có thể áp đảo mọi kết quả còn lại.

Một cách xây dựng weight đơn giản:

```text
weight = clamp(
    base_priority
    + log1p(recent_selection_count) * popularity_factor
    + campaign_bonus,
    minimum = 1,
    maximum = 1000
)
```

- `base_priority`: điểm nền để không làm mất các gợi ý mới.
- `recent_selection_count`: số lượt chọn trong một cửa sổ thời gian.
- `log1p`: giảm tác động của chênh lệch popularity rất lớn.
- `campaign_bonus`: ưu tiên có thời hạn do nghiệp vụ quyết định.
- `clamp`: giới hạn trọng số trong một khoảng dễ kiểm soát.

Đây là công thức ở tầng ứng dụng để sinh số nguyên dương; không phải hàm scoring tích hợp của Elasticsearch. Cần thử nghiệm với dữ liệu thật và kiểm tra xem popularity có lấn át mức độ phù hợp của tiền tố hay không.

## 3. Tạo index lab cho gợi ý sản phẩm

Lab dùng một index chứa:

- `title` kiểu `search_as_you_type` cho tìm kiếm văn bản nhiều từ.
- `suggest` kiểu `completion` cho prefix suggestion.
- `suggest_scope` chứa business scope đã chuẩn hóa.
- `canonical_key` để nhận diện các document cùng một lựa chọn.
- Các field nghiệp vụ như tenant, active, visibility, stock và popularity.

Tạo index:

```http
PUT /catalog_suggest_lab
{
  "mappings": {
    "properties": {
      "product_id": {"type": "keyword"},
      "canonical_key": {"type": "keyword"},
      "tenant_id": {"type": "keyword"},
      "locale": {"type": "keyword"},
      "title": {"type": "search_as_you_type"},
      "category": {"type": "keyword"},
      "active": {"type": "boolean"},
      "visible": {"type": "boolean"},
      "in_stock": {"type": "boolean"},
      "is_featured": {"type": "boolean"},
      "popularity": {"type": "long"},
      "suggest_scope": {"type": "keyword"},
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "scope",
            "type": "category",
            "path": "suggest_scope"
          }
        ]
      }
    }
  }
}
```

Giải thích:

- `title` tự tạo các subfields `title._2gram`, `title._3gram` và `title._index_prefix` để phục vụ search-as-you-type.
- `suggest` lưu các input được tối ưu cho completion.
- `suggest_scope` là category context lấy từ field trong document nhờ `path`.
- `canonical_key` là khóa ổn định để gộp các bản ghi cùng một lựa chọn.
- `popularity` là số liệu đầu vào để tính weight hoặc điều chỉnh full-text score.

Completion context chỉ hỗ trợ loại `category` và `geo`; không thể khai báo trực tiếp một context kiểu boolean, date hay numeric. Ta sẽ mã hóa các điều kiện nghiệp vụ cần thiết thành một category context có giá trị chuẩn hóa.

## 4. Index dữ liệu với weight và business scope

Ví dụ một scope đại diện cho lựa chọn được phép hiển thị:

```text
tenant:shop-42|locale:vi|active:1|visible:1|available:1
```

Một scope có thể mã hóa nhiều chiều điều kiện. Chỉ document có đúng scope mà backend yêu cầu mới được completion suggester trả về.

Index dữ liệu mẫu:

```http
POST /catalog_suggest_lab/_bulk?refresh=true
{"index":{"_id":"p1"}}
{"product_id":"sku-1001","canonical_key":"product:sku-1001","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":true,"popularity":920,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1","tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1"],"suggest":{"input":["Tai nghe Sony WH-1000XM5","Sony WH-1000XM5"],"weight":92}}
{"index":{"_id":"p2"}}
{"product_id":"sku-1002","canonical_key":"product:sku-1002","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Bluetooth JBL","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":false,"popularity":510,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1"],"suggest":{"input":"Tai nghe Bluetooth JBL","weight":64}}
{"index":{"_id":"p3"}}
{"product_id":"listing-1003","canonical_key":"product:sku-1001","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":false,"popularity":210,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM5","weight":38}}
{"index":{"_id":"p4"}}
{"product_id":"sku-1004","canonical_key":"product:sku-1004","tenant_id":"shop-42","locale":"vi","title":"Tai nghe Sony WH-1000XM4","category":"headphones","active":false,"visible":false,"in_stock":true,"is_featured":false,"popularity":1200,"suggest_scope":["tenant:shop-42|locale:vi|active:0|visible:0|available:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM4","weight":100}}
{"index":{"_id":"p5"}}
{"product_id":"sku-1005","canonical_key":"product:sku-1005","tenant_id":"shop-42","locale":"vi","title":"Tai nghe gaming HyperX","category":"headphones","active":true,"visible":true,"in_stock":false,"is_featured":false,"popularity":800,"suggest_scope":["tenant:shop-42|locale:vi|active:1|visible:1|available:0"],"suggest":{"input":"Tai nghe gaming HyperX","weight":80}}
{"index":{"_id":"p6"}}
{"product_id":"sku-2001","canonical_key":"product:sku-2001","tenant_id":"shop-99","locale":"vi","title":"Tai nghe Sony WH-1000XM5","category":"headphones","active":true,"visible":true,"in_stock":true,"is_featured":true,"popularity":1800,"suggest_scope":["tenant:shop-99|locale:vi|active:1|visible:1|available:1","tenant:shop-99|locale:vi|active:1|visible:1|available:1|featured:1"],"suggest":{"input":"Tai nghe Sony WH-1000XM5","weight":100}}
```

Dữ liệu mẫu cố ý có các trường hợp:

- `p1` và `p3` có cùng text gợi ý, cùng canonical key nhưng là hai document đại diện cho hai listing.
- `p4` có popularity cao nhưng inactive/hidden.
- `p5` đang hết hàng.
- `p6` thuộc tenant khác.

Với scope của `shop-42`, `p4`, `p5` và `p6` không được gợi ý. Việc loại chúng phải xảy ra trước khi hiển thị cho người dùng.

## 5. Dùng weight để xếp hạng completion suggestions

Completion suggestion cho phép mỗi input có một weight riêng. Weight là số nguyên dương (hoặc chuỗi chứa số nguyên dương) và được dùng để xếp hạng suggestion.

Một document có thể khai báo nhiều input với các weight khác nhau:

```json
{
  "suggest": [
    {
      "input": "Tai nghe Sony WH-1000XM5",
      "weight": 92
    },
    {
      "input": "Sony WH-1000XM5",
      "weight": 70
    }
  ]
}
```

Dạng object cho phép gắn weight riêng cho từng input. Dạng rút gọn chỉ chứa danh sách string không cho phép chỉ định weight riêng.

### 5.1. Truy vấn completion cơ bản

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

Mỗi option trả về có `text`, `_index`, `_id`, `_score` và mặc định có thể kèm `_source`. Với completion suggester, `_score` phản ánh weight đã index (cùng các context boost nếu query có contexts).

Không nhầm weight với popularity tự động. Elasticsearch không tự đọc `popularity` rồi chuyển nó thành completion weight. Ứng dụng hoặc pipeline ingest phải tính weight và ghi vào field completion.

### 5.2. Trả source tối thiểu

Completion suggestion mặc định có thể trả toàn bộ `_source` của document. Với document lớn, điều này làm tăng disk fetch và network payload.

Dùng source filtering ở Search API:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 8
      }
    }
  }
}
```

Chỉ trả các field frontend cần hiển thị hoặc điều hướng. Không đưa các field nội bộ như giá vốn, ghi chú moderation hoặc thông tin tenant không cần thiết vào response.

## 6. Lọc theo business context

Completion suggester mặc định xem xét mọi document trong index. Nếu chỉ muốn gợi ý một tập con hoặc boost theo tiêu chí nghiệp vụ, khai báo context mapping cho completion field.

Khi một completion field đã khai báo contexts, cần index context cho mỗi suggestion và gửi context tương ứng trong query.

Trong lab, mapping `scope` đã được khai báo dưới dạng category context. Vì mapping có `path: suggest_scope`, Elasticsearch đọc context từ field `suggest_scope` khi index document.

Truy vấn chỉ cho phép scope của `shop-42`:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
```

Kết quả chỉ xét các suggestion đã được index với context tương ứng. `p4` inactive, `p5` hết hàng và `p6` thuộc tenant khác không có scope này nên bị loại.


### 6.1. Vì sao dùng composite scope?

Category context nhận một hoặc nhiều giá trị. Khi query nhiều category values trong cùng context, các giá trị được hợp nhất theo phép **OR**: suggestion khớp nếu có ít nhất một context value được yêu cầu.

Nếu gửi riêng các giá trị:

```json
{
  "scope": [
    "tenant:shop-42",
    "locale:vi",
    "active:1",
    "available:1"
  ]
}
```

thì không thể diễn đạt ý nghĩa AND theo cách một bool filter thông thường. Các giá trị context được xem như lựa chọn thay thế.

Vì vậy, với các điều kiện bắt buộc phải đồng thời đúng, có thể tạo một composite context value:

```text
tenant:shop-42|locale:vi|active:1|visible:1|available:1
```

Backend tạo giá trị này từ thông tin xác thực và điều kiện nghiệp vụ. Chỉ document đáp ứng toàn bộ điều kiện mới được index với composite value đó.

Chuẩn hóa cách mã hóa scope ở tầng ứng dụng: dùng thứ tự field cố định, escape delimiter hoặc tạo token từ một serialization ổn định. Không nối chuỗi tùy tiện nếu giá trị tenant/locale có thể chứa ký tự phân cách.

Cách này có trade-off: nếu có quá nhiều chiều điều kiện thay đổi độc lập, số tổ hợp scope có thể tăng nhanh. Khi điều kiện động hoặc phức tạp, dùng truy vấn Search API có `bool.filter` sẽ dễ kiểm soát hơn.

### 6.2. Context không thay thế kiểm soát quyền truy cập

- Không nhận tenant ID, scope hoặc quyền xem trực tiếp từ input không đáng tin cậy của browser.
- Backend phải lấy tenant/role từ danh tính đã xác thực và tự tạo context query.
- Không cấp quyền truy cập Elasticsearch trực tiếp cho client nếu client có thể tự chọn context tùy ý.
- Với yêu cầu cô lập dữ liệu mạnh, cân nhắc index/alias hoặc credential riêng theo tenant.
- Khi trạng thái active/stock thay đổi, phải cập nhật document và context tương ứng; context cũ có thể tiếp tục gợi ý cho đến khi dữ liệu được cập nhật và refresh.

Completion context là cơ chế lọc/boost candidate cho suggester, không phải ranh giới bảo mật thay cho authorization ở tầng ứng dụng.

## 7. Boost theo context và kết hợp với weight

Context category có thể vừa lọc vừa boost. Ví dụ, mọi suggestion hợp lệ có scope cơ bản; suggestion featured có thêm một scope value khác:

```json
{
  "suggest_scope": [
    "tenant:shop-42|locale:vi|active:1|visible:1|available:1",
    "tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1"
  ]
}
```

Query có thể yêu cầu scope cơ bản và boost scope featured:

```http
POST /catalog_suggest_lab/_search
{
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "scope": [
            {
              "context": "tenant:shop-42|locale:vi|active:1|visible:1|available:1",
              "boost": 1
            },
            {
              "context": "tenant:shop-42|locale:vi|active:1|visible:1|available:1|featured:1",
              "boost": 2
            }
          ]
        }
      }
    }
  }
}
```

Hai giá trị trong query vẫn là disjunction. Mọi suggestion có scope cơ bản đều đủ điều kiện; suggestion featured còn match scope thứ hai nên được boost thêm.

Nếu một suggestion entry khớp nhiều contexts, Elasticsearch dùng **điểm cao nhất** trong các context match, không cộng dồn tất cả boost. Context boost được nhân với suggestion weight. Ví dụ weight 90 và boost 2 tạo điểm theo context đó là 180.

Không nên thêm một context boost lớn chỉ để bù cho dữ liệu popularity sai. Hãy kiểm soát cả weight và boost trong cùng một thang điểm, rồi đánh giá thứ tự thực tế.

### 7.1. Category context cho loại nội dung

Một use case khác là gợi ý nhiều loại nội dung như sản phẩm, danh mục và thương hiệu. Có thể dùng category context `kind` để filter/boost loại:

Đây là context thứ hai trong một mapping khác; cần khai báo `kind` dưới `suggest.contexts` và index các giá trị tương ứng trước khi dùng query minh họa.

```json
{
  "contexts": {
    "kind": [
      {"context": "product"},
      {"context": "brand", "boost": 1.5}
    ]
  }
}
```

Nếu cùng một context có nhiều giá trị, chúng được hợp nhất theo OR. Nếu cần điều kiện “tenant A AND active AND brand”, không gửi ba context value rời; dùng composite scope cho điều kiện bắt buộc và dành context boost riêng cho tín hiệu xếp hạng đã được thiết kế rõ.

## 8. Khi cần bool filter thực sự: search_as_you_type

Completion context chỉ hỗ trợ category và geo context. Nó không phải một bộ lọc tùy ý có thể áp dụng trực tiếp mọi điều kiện `term`, `range`, `exists`, nested hoặc permission query.

Nếu cần lọc nhiều điều kiện nghiệp vụ thay đổi theo request, dùng `search_as_you_type` và Query DSL.

Trong một request `_search` có cả `query` và `suggest`, bool query quyết định các document trong `hits`; completion options được tính theo prefix và contexts của suggester. Không giả định `bool.filter` sẽ tự lọc các completion options.

Field `title` trong mapping lab đã tự tạo các subfields:

- `title`
- `title._2gram`
- `title._3gram`
- `title._index_prefix`

Query thường dùng là `multi_match` với `type: bool_prefix`:

```http
GET /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe son",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"locale": "vi"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ],
      "should": [
        {
          "term": {
            "is_featured": {
              "value": true,
              "boost": 2
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "headphones",
              "boost": 1.3
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  },
  "size": 10
}
```

Ý nghĩa:

- `must` yêu cầu text match và đóng góp relevance score.
- `filter` áp dụng điều kiện bắt buộc nhưng không cộng score.
- `should` boost featured/category nếu document thỏa.
- `minimum_should_match: 0` giữ các `should` là tín hiệu tăng điểm tùy chọn.

Khi bool query đã có `must` hoặc `filter`, `should` mặc định là optional nếu không đặt `minimum_should_match`. Ghi rõ `0` giúp người đọc hiểu đây là boost chứ không phải điều kiện bắt buộc.

`bool_prefix` có thể match các query terms theo thứ tự khác nhau, nhưng các shingle subfields làm document chứa terms theo đúng thứ tự được xếp cao hơn. Nếu cần phrase prefix nghiêm ngặt, cân nhắc `match_phrase_prefix`, nhưng phrase query có thể tốn kém hơn.

### 8.1. Kết hợp popularity bằng function_score

Nếu popularity là tín hiệu số liên tục, có thể dùng `function_score` với `field_value_factor`. Ví dụ chỉ tính trên tập document đã lọc:

```http
GET /catalog_suggest_lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "tai nghe son",
                "type": "bool_prefix",
                "fields": [
                  "title^3",
                  "title._2gram^2",
                  "title._3gram"
                ]
              }
            }
          ],
          "filter": [
            {"term": {"tenant_id": "shop-42"}},
            {"term": {"locale": "vi"}},
            {"term": {"active": true}},
            {"term": {"visible": true}},
            {"term": {"in_stock": true}}
          ]
        }
      },
      "functions": [
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.2,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "filter": {
            "term": {
              "is_featured": true
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 8
    }
  },
  "size": 10
}
```

- `field_value_factor` đọc popularity, nhân factor và áp dụng `log1p`.
- Function `weight` chỉ áp dụng cho document khớp filter featured.
- `score_mode: sum` kết hợp điểm của các functions.
- `boost_mode: sum` cộng function score vào query score.
- `max_boost` giới hạn điểm tối đa từ các functions.

`popularity` phải là số không âm phù hợp với phép `log1p`. Điều chỉnh factor, weight và max_boost trên tập dữ liệu thực; đừng mặc định popularity có cùng thang điểm với BM25.

## 9. Loại gợi ý trùng bằng skip_duplicates

Completion suggester có tham số `skip_duplicates`. Mặc định là `false`. Khi bật `true`, Elasticsearch lọc những suggestion trùng nhau xuất phát từ các document khác nhau:

```http
POST /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title"
  ],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe sony",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
```

Trong dữ liệu lab, `p1` và `p3` cùng có input “Tai nghe Sony WH-1000XM5”. `skip_duplicates: true` giúp không trả nhiều option cùng text từ các document đó.

### 9.1. Chi phí của skip_duplicates

Để tìm đủ top N suggestion không trùng, Elasticsearch có thể phải duyệt nhiều candidate hơn. Tài liệu Elastic cảnh báo `skip_duplicates: true` có thể làm truy vấn chậm hơn.

Vì vậy:

- Dùng khi UI thực sự cần danh sách text duy nhất.
- Không bật mặc định cho mọi truy vấn nếu dữ liệu ít trùng.
- Đo latency khi tăng size và số lượng document có cùng input.
- Chủ động chuẩn hóa và hợp nhất dữ liệu ở tầng ingest để giảm trùng từ gốc.

`skip_duplicates` xử lý trùng text suggestion trong completion result. Nó không biết hai tên khác nhau có cùng đại diện cho một sản phẩm hay không. Ví dụ “Sony WH-1000XM5” và “Tai nghe Sony WH-1000XM5” có thể cùng một `canonical_key` nhưng vẫn là hai text khác nhau.

## 10. Dùng canonical key và collapse cho kết quả query

Với search-as-you-type, mỗi document là một hit bình thường. Nếu nhiều document đại diện cùng một gợi ý, có thể dùng `collapse` trên field keyword một giá trị.

Mapping đã có `canonical_key` kiểu keyword. Query:

```http
GET /catalog_suggest_lab/_search
{
  "_source": [
    "product_id",
    "canonical_key",
    "title",
    "category",
    "popularity"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe sony",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ]
    }
  },
  "collapse": {
    "field": "canonical_key"
  },
  "sort": [
    {"_score": "desc"},
    {"popularity": "desc"}
  ],
  "size": 10
}
```

Elasticsearch chọn document được xếp hạng cao nhất cho mỗi `canonical_key`. Nhờ đó hai bản ghi có cùng key chỉ còn một đại diện trong top hits.

Điều kiện của collapse:

- Field phải là `keyword` hoặc numeric.
- Field phải có `doc_values`.
- Field dùng để collapse phải là một giá trị đơn trên mỗi document.
- Collapse chỉ tác động lên top hits; aggregation và total hit count không trở thành số nhóm duy nhất.

Khi sort theo `_score` rồi popularity, document đại diện của mỗi nhóm được chọn theo thứ tự sort đó. Nếu muốn giữ đại diện mới nhất, có thể sort theo timestamp trước, nhưng phải xác định rõ mục tiêu ranking.

### 10.1. Canonical key khác display text

| Display text | Canonical key |
|---|---|
| Tai nghe Sony WH-1000XM5 | `product:sku-1001` |
| Sony WH-1000XM5 | `product:sku-1001` |
| WH1000XM5 | `product:sku-1001` |
| Tai nghe Sony WH-1000XM4 | `product:sku-1004` |

Nếu mục tiêu là loại nhiều cách viết của cùng một sản phẩm, gộp theo canonical key. Nếu mục tiêu là loại hai suggestion có cùng text, dùng `skip_duplicates` hoặc canonical text key.

Không xóa dấu tiếng Việt một cách mù quáng để tạo canonical key. “ma” và “má” có thể là hai từ khác nhau. Nên dùng Unicode normalization, chuẩn hóa khoảng trắng/case theo locale và alias được xác nhận từ nghiệp vụ. Canonical ID của entity thường đáng tin cậy hơn việc suy ra cùng thực thể chỉ từ chuỗi.

## 11. Gộp completion và full-text suggestions

Một API có thể dùng hai nguồn:

1. Completion suggester trả các gợi ý điều hướng phổ biến, đã có weight/context.
2. Search-as-you-type trả kết quả văn bản động với bool filters đầy đủ.

Hai nguồn có cấu trúc response khác nhau. Backend cần chuẩn hóa thành DTO chung trước khi trả frontend:

```json
{
  "items": [
    {
      "id": "product:sku-1001",
      "text": "Tai nghe Sony WH-1000XM5",
      "kind": "product",
      "source": "completion",
      "score": 184
    },
    {
      "id": "category:headphones",
      "text": "Tai nghe",
      "kind": "category",
      "source": "query",
      "score": 12.4
    }
  ]
}
```

Quy trình gộp:

1. Chạy completion với prefix, business scope và giới hạn size nhỏ.
2. Chạy search-as-you-type nếu cần match giữa chuỗi hoặc filter phức tạp.
3. Chuyển mỗi kết quả về cùng DTO, mang theo `canonical_key`.
4. Gộp theo canonical key hoặc entity ID.
5. Nếu cùng một key xuất hiện ở nhiều nguồn, chọn đại diện theo quy tắc ưu tiên rõ ràng.
6. Nếu hai nguồn có score khác thang đo, không so sánh raw score một cách máy móc.
7. Áp dụng một business ranking cuối cùng đã chuẩn hóa, rồi cắt top N.

Ví dụ có thể ưu tiên completion exact-prefix cho vài vị trí đầu, sau đó bổ sung kết quả full-text. Nếu cần trộn ranking chính xác giữa nhiều retrievers, hãy dùng phương pháp ranking/normalization phù hợp thay vì cộng trực tiếp completion weight với BM25 score.

## 12. Analyzer và ngôn ngữ tiếng Việt

Gợi ý tiếng Việt cần kiểm tra kỹ cách analyzer xử lý dấu, chữ hoa/thường, dấu câu và khoảng trắng.

Completion field mặc định dùng analyzer `simple`. Analyzer này có hành vi chuẩn hóa cơ bản, nhưng không tự hiểu toàn bộ đặc điểm ngôn ngữ tiếng Việt hoặc alias nghiệp vụ. Search-as-you-type mặc định dùng analyzer của index, thường là standard nếu không cấu hình khác.

Khuyến nghị:

- Giữ text hiển thị có dấu chính xác.
- Xác định rõ có chấp nhận query không dấu hay không.
- Nếu hỗ trợ alias không dấu, index thêm input/field alias đã chuẩn hóa thay vì sửa text hiển thị.
- Kiểm tra token bằng `_analyze` với cả từ có dấu và không dấu.
- Kiểm tra các trường hợp viết hoa, dấu gạch nối, model code và ký tự đặc biệt.
- Dùng cùng logic chuẩn hóa khi index và query để tránh mismatch.
- Không loại dấu làm canonical key nếu việc đó gộp nhầm các từ khác nghĩa.

Ví dụ kiểm tra analyzer:

```http
POST /catalog_suggest_lab/_analyze
{
  "field": "title",
  "text": "Tai nghe Sony WH-1000XM5"
}
```

Kết quả phụ thuộc analyzer thực tế của mapping. Không suy luận token chỉ từ cách hiển thị chuỗi.

## 13. Hiệu năng và vận hành

### 13.1. Completion index nằm trong memory

Completion suggester dùng cấu trúc dữ liệu tối ưu lookup và lưu trong memory. Điều này đem lại tốc độ tốt nhưng làm tăng yêu cầu heap khi số lượng input/context lớn.

- Chỉ index những input thực sự hữu ích cho autocomplete.
- Giới hạn số alias/input trên mỗi document.
- Giới hạn `max_input_length` theo nội dung nghiệp vụ.
- Theo dõi completion field size qua index statistics.
- Context mapping làm tăng index size; một completion field hỗ trợ tối đa 10 context mappings, vì vậy không tạo quá nhiều context dimensions nếu không cần.
- Completion query trên nhiều shard cần giai đoạn fetch kết quả từ shard; một index một shard có thể nhanh hơn trong một số trường hợp, nhưng không nên ép mọi dữ liệu vào một shard nếu shard đó gây áp lực heap.

### 13.2. Search-as-you-type cũng có chi phí index

`search_as_you_type` tạo các subfields shingle và prefix. Tăng `max_shingle_size` có thể cải thiện match với nhiều từ liên tiếp nhưng cũng làm index lớn hơn. Mặc định thường đủ cho phần lớn use case.

### 13.3. Debounce và giới hạn truy vấn từ client

Không gửi request cho mọi phím bấm nếu người dùng nhập rất nhanh. Ở frontend/backend:

- Debounce input trong một khoảng ngắn phù hợp UX.
- Không truy vấn khi input quá ngắn, trừ khi nghiệp vụ cần.
- Giới hạn số suggestion trả về.
- Hủy request cũ khi có input mới.
- Chỉ render response thuộc request mới nhất.
- Cache các prefix phổ biến trong thời gian ngắn nếu dữ liệu cho phép.
- Theo dõi latency p50/p95/p99, request rate, heap, query rejection và response size.

### 13.4. Refresh và cập nhật gợi ý

Completion suggestions là near-real-time. Sau khi index/update document, gợi ý mới chỉ xuất hiện sau refresh. Không dùng `refresh=true` cho từng document production nếu không có yêu cầu tức thời; cân nhắc refresh interval và batch indexing.

Khi trạng thái active, visibility hoặc stock thay đổi, cập nhật cả document và context field tương ứng. Nếu context còn giá trị cũ, suggestion có thể tiếp tục xuất hiện cho đến khi update được refresh.

## 14. Tích hợp Java và Spring Boot

Có thể gọi Search API qua Elasticsearch Java API Client hoặc HTTP client hiện có. Ví dụ dưới đây dùng Spring WebClient và Jackson để gửi request completion; cách này giữ nguyên cấu trúc JSON của Search API.

Ví dụ dùng Java text blocks (Java 15 trở lên); dự án Spring Boot hiện đại thường dùng Java 17 trở lên.

### 14.1. Gửi completion suggestion

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

ObjectMapper objectMapper = new ObjectMapper();

JsonNode requestBody = objectMapper.readTree("""
{
  "_source": ["product_id", "canonical_key", "title", "category"],
  "suggest": {
    "product_suggest": {
      "prefix": "tai nghe",
      "completion": {
        "field": "suggest",
        "size": 8,
        "skip_duplicates": true,
        "contexts": {
          "scope": [
            "tenant:shop-42|locale:vi|active:1|visible:1|available:1"
          ]
        }
      }
    }
  }
}
""");

WebClient elasticsearch = WebClient.builder()
    .baseUrl("http://localhost:9200")
    .build();

Mono<JsonNode> response = elasticsearch.post()
    .uri("/catalog_suggest_lab/_search")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(requestBody)
    .retrieve()
    .bodyToMono(JsonNode.class);
```

Trong ứng dụng thật, `shop-42` phải được backend lấy từ principal/session đã xác thực, không lấy tùy ý từ request body của browser. Đồng thời cấu hình TLS, credentials và timeout phù hợp với môi trường triển khai.

### 14.2. Đọc options và gộp theo canonical key

Response completion nằm dưới `suggest.product_suggest[0].options`. Có thể chuẩn hóa và gộp theo canonical key:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashMap;
import java.util.Map;

response.subscribe(responseNode -> {
    Map<String, JsonNode> unique = new LinkedHashMap<>();

    JsonNode options = responseNode
        .path("suggest")
        .path("product_suggest")
        .path(0)
        .path("options");

    for (JsonNode option : options) {
        JsonNode source = option.path("_source");
        String canonicalKey = source.path("canonical_key").asText();

        if (!canonicalKey.isBlank()) {
            unique.putIfAbsent(canonicalKey, option);
        }
    }
    // Chuyển unique.values() thành DTO để trả về tầng gọi.
});
```

`LinkedHashMap` giữ thứ tự option đầu tiên từ Elasticsearch. Nếu cùng key xuất hiện từ nhiều nguồn hoặc nhiều bản ghi có điểm khác nhau, hãy chọn đại diện bằng một comparator nghiệp vụ thay vì luôn giữ phần tử đầu tiên.

### 14.3. Dùng Search-as-you-type với bool filters

Khi điều kiện nghiệp vụ cần bool semantics đầy đủ, backend có thể gửi Query DSL:

```java
JsonNode filteredQuery = objectMapper.readTree("""
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe son",
            "type": "bool_prefix",
            "fields": [
              "title^3",
              "title._2gram^2",
              "title._3gram"
            ]
          }
        }
      ],
      "filter": [
        {"term": {"tenant_id": "shop-42"}},
        {"term": {"active": true}},
        {"term": {"visible": true}},
        {"term": {"in_stock": true}}
      ]
    }
  },
  "collapse": {
    "field": "canonical_key"
  },
  "size": 10
}
""");
```

Có thể gửi `filteredQuery` bằng cùng WebClient. DTO response của query hits khác với completion options; nên map cả hai về một DTO nghiệp vụ chung ở service layer.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Gợi ý popularity cao luôn đứng đầu dù không phù hợp | Weight quá lớn hoặc input không được chuẩn hóa | Giới hạn weight, kiểm tra prefix và đo ranking |
| Completion trả sản phẩm inactive | Không index/update business scope đúng | Tạo scope từ trạng thái hợp lệ và cập nhật khi trạng thái đổi |
| Tenant khác xuất hiện trong gợi ý | Backend dùng context do client tự gửi hoặc scope index sai | Lấy tenant từ principal, kiểm tra scope và quyền index |
| `bool.filter` không lọc completion options | Completion suggester có candidate/context flow riêng | Dùng context hoặc search-as-you-type query |
| Gửi nhiều context values nhưng kết quả quá rộng | Các giá trị trong một category context được kết hợp OR | Dùng composite context cho điều kiện AND |
| Featured boost không có tác dụng như mong đợi | Context không được index hoặc query context sai tên/giá trị | Kiểm tra mapping, document context và query |
| Gợi ý bị lặp cùng text | `skip_duplicates` mặc định false | Bật `skip_duplicates` hoặc chuẩn hóa dữ liệu đầu vào |
| Vẫn thấy cùng sản phẩm với hai tên khác nhau | Text khác nhau nhưng cùng entity | Gộp bằng canonical key/entity ID ở ingest hoặc application |
| `skip_duplicates` làm latency tăng | Elasticsearch phải duyệt thêm candidate | Giảm size, giảm dữ liệu trùng và benchmark |
| Collapse báo lỗi mapping | Field không phải keyword/numeric, multi-valued hoặc không có doc values | Dùng single-valued keyword/numeric field có doc values |
| Collapse trả total hits lớn hơn số item | Total hits không tính số group duy nhất | Không dùng total hits làm số canonical suggestions |
| Search-as-you-type không match giữa cụm từ | Query sai type hoặc thiếu subfields | Dùng `multi_match` type `bool_prefix` trên root và shingle fields |
| Alias không dấu không match | Analyzer/index alias không nhất quán | Chuẩn hóa cả lúc index và query; kiểm tra `_analyze` |
| Gợi ý mới chưa xuất hiện | Chưa refresh index | Kiểm tra refresh interval và ingestion policy |
| Completion heap tăng | Quá nhiều input, context hoặc dữ liệu | Theo dõi completion size, giảm alias/context và phân vùng dữ liệu |

### 15.1. Checklist kiểm tra ranking

1. Kiểm tra input gợi ý và weight thực tế đã index.
2. Kiểm tra business scope được tạo từ đúng tenant/locale/status.
3. Xác nhận query gửi đúng context name và context value.
4. Kiểm tra context boost có match hay không.
5. So sánh completion `_score` với weight đã index.
6. Với query-based suggestions, kiểm tra `must`, `filter`, `should`, `minimum_should_match`.
7. Dùng `_explain` cho một document cụ thể nếu cần hiểu scoring full-text.
8. Kiểm tra canonical key và duplicate policy.
9. Đo latency khi bật `skip_duplicates` hoặc collapse.
10. Kiểm thử với nhiều trạng thái: active, inactive, in-stock, out-of-stock và nhiều tenant.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Completion suggester phù hợp với trường hợp nào?  
*Đáp án:* Gợi ý tiền tố nhanh để điều hướng đến những lựa chọn đã được index.

**Câu 2.** Weight của completion suggestion có ý nghĩa gì?  
*Đáp án:* Số nguyên dương được index cùng input và dùng để xếp hạng suggestion.

**Câu 3.** Context suggester hỗ trợ những loại context nào?  
*Đáp án:* `category` và `geo`.

**Câu 4.** Category context có thể vừa lọc vừa boost không?  
*Đáp án:* Có. Query context có thể dùng giá trị context và boost tương ứng.

**Câu 5.** Nhiều category values trong cùng context được kết hợp thế nào?  
*Đáp án:* Theo OR/disjunction; suggestion khớp nếu có ít nhất một giá trị context phù hợp.

**Câu 6.** Nếu cần tenant AND active AND in-stock trong completion context thì làm thế nào?  
*Đáp án:* Có thể mã hóa tổ hợp thành một composite category context value và backend tự tạo giá trị query; nếu điều kiện phức tạp/động, dùng bool filter trong Search API.

**Câu 7.** Context boost được kết hợp với weight ra sao?  
*Đáp án:* Boost nhân với suggestion weight. Nếu một entry match nhiều contexts, điểm cuối lấy mức cao nhất trong các context match.

**Câu 8.** `skip_duplicates` mặc định bật hay tắt?  
*Đáp án:* Tắt (`false`).

**Câu 9.** Bật `skip_duplicates` có thể ảnh hưởng gì đến hiệu năng?  
*Đáp án:* Có thể làm chậm search vì Elasticsearch phải duyệt thêm candidates để tìm đủ top N không trùng.

**Câu 10.** `skip_duplicates` có gộp hai alias khác text nhưng cùng một sản phẩm không?  
*Đáp án:* Không bảo đảm. Dùng canonical key/entity ID để gộp cùng thực thể.

**Câu 11.** `collapse` cần field có kiểu gì?  
*Đáp án:* Một field đơn kiểu keyword hoặc numeric, có doc values.

**Câu 12.** Collapse có làm total hits trở thành số nhóm duy nhất không?  
*Đáp án:* Không. Total hits vẫn phản ánh số document khớp trước khi collapse.

**Câu 13.** `search_as_you_type` thường được query bằng kiểu nào?  
*Đáp án:* `multi_match` với `type: bool_prefix` trên root field và shingle subfields.

**Câu 14.** Tại sao `bool.filter` không ảnh hưởng relevance score?  
*Đáp án:* Filter context chỉ quyết định document có được giữ hay không; score được tính từ các scoring clauses.

**Câu 15.** Vì sao không nên lấy tenant ID trực tiếp từ client để tạo scope?  
*Đáp án:* Người dùng có thể thay đổi giá trị gửi lên; backend phải lấy tenant từ danh tính đã xác thực để tránh lộ dữ liệu tenant khác.

## 17. Tài liệu tham khảo chính thức

1. [Suggester examples — completion, contexts và skip duplicates](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters).
2. [Search-as-you-type field type — subfields và bool_prefix](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type).
3. [Boolean query — must, should và filter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).
4. [Function score query — field_value_factor, score_mode và boost_mode](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query).
5. [Collapse search results — nhóm kết quả theo field](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results).
6. [Multi-match query — field boosting và bool_prefix](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query).
7. [Troubleshoot search relevance — kiểm tra boosting và explain](https://www.elastic.co/docs/troubleshoot/elasticsearch/troubleshooting-search-relevance).
8. [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).

Đối chiếu tài liệu theo đúng phiên bản Elasticsearch và Spring Data Elasticsearch đang sử dụng, đặc biệt là completion contexts, analyzer và Java API Client builders.

## 18. Dọn dữ liệu lab

Chỉ chạy lệnh xóa sau khi hoàn thành thực hành trên index lab riêng và không còn cần dữ liệu:

```http
DELETE /catalog_suggest_lab
```

Lệnh này xóa index và toàn bộ document bên trong. Không chạy trên production hoặc index dùng chung.
