# Completion suggester và cấu trúc dữ liệu phục vụ gợi ý

## Mục tiêu bài học

Trong chương **Gợi ý tìm kiếm** của module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, giao diện tìm kiếm thường cần hiển thị các lựa chọn ngay khi người dùng mới nhập một phần từ khóa. Ví dụ, khi người dùng gõ `elas`, ứng dụng có thể gợi ý “Elasticsearch”, “Elasticsearch Guide” hoặc “Elastic Stack” trước khi họ gửi truy vấn đầy đủ.

Elasticsearch cung cấp **Completion Suggester** cho bài toán autocomplete dựa trên tiền tố. Nó sử dụng cấu trúc dữ liệu chuyên biệt được xây dựng khi index suggestion để trả về các completion phù hợp nhanh chóng.

Sau bài học, bạn có thể:

1. Giải thích Completion Suggester và trường hợp nên dùng autocomplete theo prefix.
2. Khai báo field kiểu `completion` trong mapping.
3. Thiết kế input, weight và metadata cho mỗi suggestion.
4. Hiểu vai trò của Finite State Transducer (FST) trong cấu trúc dữ liệu completion.
5. Gửi suggest request bằng `prefix` và đọc options trong response.
6. Sắp xếp gợi ý bằng weight, giới hạn số kết quả và xử lý suggestion trùng lặp.
7. Dùng category context và geo context để lọc gợi ý theo ngữ cảnh.
8. Cấu hình analyzer, fuzzy completion và các giới hạn đầu vào.
9. Phân biệt Completion Suggester với edge n-gram, search_as_you_type và phrase/term suggester.
10. Thiết kế index, cập nhật dữ liệu và tích hợp gợi ý trong Java/Spring Data Elasticsearch.

Các ví dụ dùng Elasticsearch REST API trong Kibana Dev Tools. Completion Suggester là một cơ chế autocomplete chuyên biệt; cú pháp và một số tùy chọn có thể thay đổi theo phiên bản Elasticsearch. Hãy xác minh trên cluster mục tiêu trước khi triển khai.

## 1. Autocomplete và Completion Suggester

### 1.1. Trải nghiệm tìm kiếm khi người dùng đang nhập

Một ô tìm kiếm có thể hoạt động theo hai bước:

1. Khi người dùng nhập từng ký tự, giao diện gửi prefix tới API gợi ý.
2. Khi người dùng chọn một gợi ý hoặc nhấn Enter, ứng dụng chạy truy vấn tìm kiếm đầy đủ.

Ví dụ luồng:

```text
Người dùng nhập: "elas"

Gợi ý:
1. Elasticsearch
2. Elasticsearch Guide
3. Elastic Stack
4. Elastic Cloud
5. Elasticsearch in Action
```

Gợi ý giúp người dùng khám phá các lựa chọn có sẵn và giảm công sức nhập. Nó có thể dựa trên danh mục sản phẩm, tên người, địa điểm, tiêu đề bài viết, lệnh hoặc thuật ngữ kỹ thuật.

### 1.2. Prefix completion là gì?

Prefix là phần đầu của một chuỗi đã được phân tích. Nếu input là `elasticsearch guide`, các prefix có thể bắt đầu bằng:

- `e`
- `el`
- `ela`
- `elas`
- `elastic`
- `elasticsearch`

Người dùng nhập `elas` thì input bắt đầu bằng tiền tố này có thể được gợi ý. Completion Suggester tối ưu cho việc tìm các input có prefix phù hợp.

Nó không được thiết kế để tìm chuỗi con nằm giữa từ. Nếu người dùng gõ `search` và muốn tìm input `elasticsearch` chỉ vì chứa chuỗi đó ở giữa, prefix completion thông thường không đáp ứng yêu cầu này. Cần cân nhắc edge n-gram, search_as_you_type hoặc truy vấn full-text tùy UX.

### 1.3. Completion Suggester không phải Search Query thông thường

Search Query như `match` tìm document dựa trên nội dung được index và relevance scoring. Completion Suggester truy vấn một field completion được thiết kế riêng và trả về các lựa chọn hoàn chỉnh.

| Tiêu chí | Completion Suggester | Full-text Search |
|---|---|---|
| Mục tiêu | Gợi ý trong lúc nhập | Tìm document phù hợp truy vấn |
| Kiểu khớp chính | Prefix trên input đã phân tích | Token/query semantics |
| Dữ liệu | Field kiểu `completion` | Text/keyword và các field khác |
| Xếp hạng | Weight và cơ chế completion | Similarity, query score, boosts |
| Response | Suggestion options | Search hits |
| Use case | Autocomplete nhanh | Trang kết quả tìm kiếm |

Một sản phẩm thực tế thường dùng cả hai: Completion Suggester cho dropdown autocomplete, Search API cho trang kết quả sau khi người dùng chọn hoặc gửi truy vấn.

## 2. Cấu trúc dữ liệu: FST và field completion

### 2.1. Vì sao completion cần cấu trúc riêng?

Autocomplete thường được gọi liên tục khi người dùng nhập. Nếu mỗi ký tự đều phải quét nhiều document và so khớp chuỗi theo cách thông thường, độ trễ có thể tăng khi danh mục lớn.

Completion Suggester dùng cấu trúc dữ liệu chuyên biệt dựa trên **Finite State Transducer (FST)**. FST biểu diễn các chuỗi input và thông tin đầu ra theo cấu trúc có thể chia sẻ phần tiền tố chung, giúp tìm kiếm prefix hiệu quả.

Ví dụ các input:

```text
elasticsearch
elastic stack
elastic cloud
elastic apm
```

Chúng có chung đoạn đầu `elastic`. Cấu trúc FST có thể chia sẻ các trạng thái/đường đi tương ứng thay vì lưu mọi tiền tố như một danh sách chuỗi độc lập.

### 2.2. FST không phải một field JSON mà ứng dụng tự ghi

Ứng dụng chỉ gửi mapping và dữ liệu input. Elasticsearch xây dựng cấu trúc completion trong quá trình indexing/refresh và quản lý nó cùng dữ liệu index.

Không gửi một object FST từ client. Không truy vấn FST như một field thông thường. FST là cấu trúc nội bộ phục vụ completion.

### 2.3. Tổ chức input và output suggestion

Một document có thể cung cấp nhiều input tương đương cho cùng một gợi ý:

```json
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search"
    ],
    "weight": 100
  }
}
```

Các input có thể là tên chính, bí danh, cách viết thay thế hoặc cụm từ người dùng thường nhập. Chúng cùng trỏ tới document gợi ý đó.

Trong response, suggestion text thường là input được match; ứng dụng có thể dùng `_source.title` để hiển thị nhãn chuẩn. Điều này giúp phân biệt:
- Chuỗi người dùng nhập.
- Input alias dùng để match.
- Tiêu đề chuẩn được hiển thị.
- Document đích được mở khi người dùng chọn.

Không nhồi mọi nội dung document vào completion input. Chỉ đưa các cụm mà người dùng thực sự cần được gợi ý.

### 2.4. Weight là gì?

`weight` là giá trị số dùng để ưu tiên suggestion. Weight cao hơn làm suggestion được xếp hạng cao hơn trong các gợi ý phù hợp.

Ví dụ:

```json
{
  "suggest": {
    "input": ["elasticsearch"],
    "weight": 100
  }
}
```

Một input khác có weight 50 có thể đứng dưới input weight 100 khi cả hai cùng khớp prefix. Weight nên phản ánh tín hiệu sản phẩm như mức phổ biến, ưu tiên biên tập hoặc mức độ quan trọng.

Weight không phải xác suất click và không tự động học từ hành vi người dùng. Nếu muốn cập nhật độ phổ biến, ứng dụng cần tính lại weight theo chính sách rồi cập nhật suggestion document.

### 2.5. Thiết kế document cho autocomplete

Một document gợi ý nên giữ cả:
- ID ổn định để cập nhật hoặc xóa.
- Nhãn hiển thị.
- Input và alias.
- Weight.
- Context nếu cần lọc theo danh mục/địa điểm.
- Các field nghiệp vụ khác dùng để mở kết quả hoặc hiển thị metadata.

Ví dụ:

```json
{
  "title": "Spring Data Elasticsearch",
  "category": "java",
  "url_key": "spring-data-elasticsearch",
  "suggest": {
    "input": [
      "spring data elasticsearch",
      "spring elasticsearch"
    ],
    "weight": 95,
    "contexts": {
      "category": ["java", "database"]
    }
  }
}
```

Completion field hỗ trợ các input của suggestion. Các field còn lại phục vụ UI và nghiệp vụ sau khi người dùng chọn kết quả. Phần `contexts` trong ví dụ chỉ hợp lệ khi mapping của completion field đã khai báo context tương ứng.

## 3. Khai báo Completion Field trong Mapping

### 3.1. Mapping tối thiểu

Để dùng Completion Suggester, khai báo field kiểu `completion`:

```http
PUT /search-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
        "type": "completion"
      }
    }
  }
}
```

`title` là field text để tìm kiếm thông thường hoặc hiển thị. `suggest` là field chuyên biệt cho autocomplete.

### 3.2. Các tùy chọn mapping quan trọng

| Tùy chọn | Ý nghĩa |
|---|---|
| `type: completion` | Khai báo field completion |
| `analyzer` | Analyzer áp dụng khi index input |
| `search_analyzer` | Analyzer áp dụng cho prefix/query |
| `preserve_separators` | Giữ dấu phân cách giữa các token |
| `preserve_position_increments` | Giữ khoảng cách vị trí token khi phân tích |
| `max_input_length` | Giới hạn độ dài input được index |
| `contexts` | Khai báo category/geo context để lọc hoặc phân loại |

Ví dụ mapping có cấu hình rõ:

```http
PUT /search-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "preserve_position_increments": true,
        "max_input_length": 50
      }
    }
  }
}
```

`simple` chuyển chữ thành chữ thường và tách token theo ký tự không phải chữ. Analyzer cần phù hợp với cách người dùng nhập và dữ liệu gợi ý. Đừng chọn analyzer chỉ dựa trên ví dụ tiếng Anh; cần kiểm tra tiếng Việt, dấu, ký tự Unicode, mã sản phẩm và từ ghép của hệ thống.

### 3.3. max_input_length

`max_input_length` giới hạn số ký tự đầu vào được lập chỉ mục cho completion. Giới hạn này giúp kiểm soát bộ nhớ và dữ liệu không cần thiết.

Nếu input rất dài nhưng người dùng chỉ autocomplete phần đầu, hãy cân nhắc cắt/chuẩn hóa dữ liệu trước khi index. Đừng nâng giới hạn tùy tiện mà không đo tác động lên cấu trúc completion.

### 3.4. Preserve separators và vị trí token

Với `preserve_separators: true`, dấu phân cách giữa các token được giữ trong biểu diễn completion. Với `false`, cách khớp các input nhiều từ có thể thay đổi; prefix query có thể khớp qua các ranh giới token khác đi.

`preserve_position_increments` điều khiển việc giữ khoảng cách vị trí token trong quá trình phân tích. Tùy chọn này có thể ảnh hưởng input chứa stop word hoặc token bị loại bỏ.

Hãy thử các cụm có dấu cách, dấu gạch nối, dấu chấm và stop word bằng chính analyzer của index trước khi đổi các tùy chọn này.

### 3.5. Kiểm tra analyzer

Dùng Analyze API để xem token thực tế:

```http
POST /_analyze
{
  "analyzer": "simple",
  "text": [
    "Elasticsearch Guide",
    "Spring Data Elasticsearch",
    "Cơ sở dữ liệu tìm kiếm"
  ]
}
```

Quan sát token, thứ tự và cách xử lý chữ hoa/chữ thường. Nếu analyzer tạo token khác với cách người dùng dự định nhập, completion có thể trả kết quả bất ngờ.

## 4. Index suggestion

### 4.1. Ghi một document

```http
POST /search-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search"
    ],
    "weight": 100
  }
}
```

Dữ liệu input được index vào field completion. Weight được lưu như tín hiệu xếp hạng cho suggestion.

### 4.2. Một input hoặc nhiều input

Một input:

```json
{
  "suggest": {
    "input": "kibana",
    "weight": 70
  }
}
```

Nhiều input:

```json
{
  "suggest": {
    "input": [
      "kibana",
      "elastic kibana",
      "kibana dashboard"
    ],
    "weight": 70
  }
}
```

Nhiều input phù hợp khi các cách gọi khác nhau nên dẫn tới cùng một kết quả. Không nên thêm alias quá rộng hoặc không liên quan vì nó làm người dùng nhận được gợi ý ngoài ý muốn.

### 4.3. Weight riêng cho từng document suggestion

Weight thuộc về suggestion object của document. Nếu nhiều input nằm trong cùng object, chúng chia sẻ weight đó.

Nếu cần mỗi alias có weight khác nhau, có thể mô hình hóa thành các suggestion document riêng hoặc thiết kế index gợi ý riêng theo nhu cầu. Không giả định mỗi phần tử trong mảng `input` có thể mang một weight độc lập trong cùng object.

### 4.4. Cập nhật suggestion

Khi tên, alias, weight hoặc context thay đổi, cần cập nhật document để completion structure được xây dựng lại theo dữ liệu mới.

Ví dụ cập nhật toàn bộ document:

```http
PUT /search-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": [
      "elasticsearch",
      "elastic search",
      "es search",
      "elastic database search"
    ],
    "weight": 120
  }
}
```

`PUT` thay thế document tại ID đó. Nếu cần thay đổi một phần field, có thể dùng Update API nhưng cần bảo đảm object completion sau cập nhật có đủ input/context cần thiết. Kiểm tra dữ liệu cuối cùng bằng GET và thử suggest sau refresh.

### 4.5. Refresh và tính sẵn sàng của suggestion

Dữ liệu vừa index có thể chưa xuất hiện ngay trong Search/Suggest cho tới khi refresh. Trong lab có thể gọi:

```http
POST /search-catalog/_refresh
```

Production nên dựa trên refresh policy phù hợp với workload. Refresh quá thường xuyên làm tăng chi phí indexing và segment; không gọi refresh thủ công sau mỗi document trong luồng ghi có tải lớn.

## 5. Truy vấn Completion Suggester

### 5.1. Prefix request cơ bản

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

- `catalog-suggest` là tên suggest entry trong response.
- `prefix` là chuỗi người dùng đang nhập.
- `field` trỏ tới completion field.
- `size` là số suggestion options tối đa muốn nhận.

`size: 0` ở top-level ẩn search hits; nó không làm mất suggest options. `size` bên trong completion mới điều khiển số suggestion được yêu cầu.

### 5.2. Đọc response

Response có cấu trúc minh họa:

```json
{
  "suggest": {
    "catalog-suggest": [
      {
        "text": "elas",
        "offset": 0,
        "length": 4,
        "options": [
          {
            "text": "elasticsearch security",
            "_index": "search-catalog",
            "_id": "9",
            "_score": 110,
            "_source": {
              "title": "Elasticsearch Security"
            }
          },
          {
            "text": "elasticsearch",
            "_index": "search-catalog",
            "_id": "1",
            "_score": 100,
            "_source": {
              "title": "Elasticsearch"
            }
          }
        ]
      }
    ]
  }
}
```

Các phần quan trọng:

- `text` ở cấp entry là prefix đã được xử lý.
- `options` là danh sách gợi ý.
- `options[].text` là input được gợi ý.
- `_id` xác định document nguồn.
- `_score` phản ánh score của suggestion, trong đó weight là tín hiệu quan trọng.
- `_source` chứa field nghiệp vụ nếu source được bật và được trả về.

Một document có nhiều input có thể xuất hiện với các text alias khác nhau. Nếu giao diện chỉ muốn hiển thị một lần mỗi nhãn, xem `skip_duplicates`.

### 5.3. Giới hạn số suggestion

`size` nên phù hợp với dropdown. Thường chỉ cần vài lựa chọn đầu tiên; trả quá nhiều gợi ý làm UI rối và tăng response không cần thiết.

Ví dụ:

```json
{
  "completion": {
    "field": "suggest",
    "size": 8
  }
}
```

Không nhầm `size` trong completion với top-level search size. Chúng điều khiển hai phần response khác nhau.

### 5.4. Suggest request và query cùng tồn tại

Search API có thể chứa cả query và suggest. Query có thể trả hits; suggest trả autocomplete options.

```http
POST /search-catalog/_search
{
  "size": 5,
  "query": {
    "term": {
      "status": "published"
    }
  },
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

Query và suggest có phạm vi xử lý riêng. Đừng mặc định filter trong `query` tự động áp dụng cho suggest. Nếu cần giới hạn suggestion theo trạng thái, tenant hoặc danh mục, hãy dùng context hoặc cơ chế lọc phù hợp của completion field.

### 5.5. Prefix theo nhiều từ

Completion có thể gợi ý từ input nhiều token. Ví dụ input `spring data elasticsearch` có thể được gợi ý khi người dùng nhập các prefix ở đầu chuỗi như `spring` hoặc `spring data`.

Muốn gợi ý từ một từ bất kỳ nằm giữa input, cần xem lại cấu hình analyzer và loại autocomplete. Completion Suggester được tối ưu cho prefix; không nên dùng nó như một công cụ substring search.

## 6. Xếp hạng, trùng lặp và kiểm soát kết quả

### 6.1. Weight và thứ tự options

Completion Suggester sử dụng weight để ưu tiên suggestion. Với cùng prefix:

| Suggestion | Weight |
|---|---:|
| Elasticsearch Security | 110 |
| Elasticsearch | 100 |
| Elastic Stack | 90 |
| Elasticsearch Guide | 80 |
| Elastic Cloud | 65 |

Các gợi ý có weight cao hơn thường được xếp trước trong cùng tập gợi ý phù hợp. Khi weight bằng nhau, không nên dựa vào thứ tự ngẫu nhiên hoặc thứ tự index như một quy tắc nghiệp vụ ổn định.

Nếu cần một thứ tự có chủ đích, thiết kế weight và dữ liệu input rõ ràng. Không dùng weight để mã hóa quá nhiều tiêu chí mà không có quy tắc cập nhật nhất quán.

### 6.2. skip_duplicates

Một document có thể có nhiều input hoặc nhiều document có cùng text suggestion. Để tránh lặp text trong response:

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "catalog-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true
      }
    }
  }
}
```

`skip_duplicates: true` yêu cầu loại bỏ suggestion trùng lặp theo text trong kết quả. Nó hữu ích khi nhiều document/alias cùng tạo ra một nhãn.

Tùy chọn này có thể làm Elasticsearch cần xem xét thêm candidate để tìm đủ số kết quả duy nhất. Vì vậy, không bật mặc định cho mọi request nếu dữ liệu không có vấn đề trùng lặp.

### 6.3. Duplicate text và duplicate document khác nhau

Có hai loại trùng lặp:

- Cùng một document có nhiều input gần giống nhau.
- Nhiều document khác nhau cùng có một input.

`skip_duplicates` tập trung vào text của suggestion trong kết quả. Nó không hợp nhất hai document nghiệp vụ thành một record chuẩn và cũng không sửa dữ liệu nguồn.

Nếu hai document cùng tên nhưng khác ID, hãy quyết định document chuẩn ở tầng dữ liệu hoặc ứng dụng.

### 6.4. Chọn nguồn dữ liệu cho UI

Gợi ý có thể cần hiển thị:
- Nhãn chuẩn từ `_source.title`.
- Loại kết quả hoặc category.
- Ảnh/thumbnail hoặc URL key.
- Alias match để giải thích cách người dùng tìm thấy gợi ý.

Dùng source filtering nếu không cần toàn bộ _source, hoặc lưu field đủ cho UI. Không trả dữ liệu nhạy cảm trong suggestion response.

## 7. Context Suggester: gợi ý theo ngữ cảnh

### 7.1. Vì sao cần context?

Cùng prefix có thể có ý nghĩa khác nhau theo ngữ cảnh:
- Trong trang tài liệu, ưu tiên tài liệu kỹ thuật.
- Trong trang sản phẩm, ưu tiên danh mục hàng hóa.
- Trong ứng dụng đa tenant, chỉ gợi ý dữ liệu tenant được phép.
- Trong ứng dụng bản đồ, ưu tiên địa điểm gần người dùng.

Completion Context cho phép gắn metadata vào suggestion và gửi context filter khi truy vấn.

Context không thay thế authorization. Nếu dữ liệu được phân quyền theo tenant hoặc người dùng, cần bảo đảm filter/context được tạo từ thông tin tin cậy phía server và áp dụng đúng chính sách truy cập.

### 7.2. Category Context trong mapping

Khai báo context tên `category`:

```http
PUT /context-catalog
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "category",
            "type": "category"
          }
        ]
      }
    }
  }
}
```

Context name là một phần của mapping. Sau khi mapping được tạo, ứng dụng phải index context tương ứng cùng suggestion.

### 7.3. Index category context

```http
POST /context-catalog/_doc/1
{
  "title": "Elasticsearch",
  "suggest": {
    "input": ["elasticsearch", "elastic search"],
    "weight": 100,
    "contexts": {
      "category": ["database", "search"]
    }
  }
}
```

Một suggestion có thể thuộc nhiều category. Context category là chuỗi do ứng dụng xác định; nên thống nhất cách viết, casing và taxonomy.

### 7.4. Query theo category context

```http
POST /context-catalog/_search
{
  "size": 0,
  "suggest": {
    "search-category": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 5,
        "contexts": {
          "category": ["search"]
        }
      }
    }
  }
}
```

Chỉ các suggestion có category context phù hợp được đưa vào kết quả. Có thể gửi nhiều category nếu giao diện cần kết hợp một số nhóm.

### 7.5. Boost context thay vì chỉ filter

Context category có thể được dùng theo cách lọc hoặc boost. Khi cần kết hợp nhiều nhóm, query có thể biểu diễn context với các giá trị và boost tương ứng theo cú pháp được phiên bản hỗ trợ.

Ví dụ minh họa:

```json
{
  "contexts": {
    "category": [
      {
        "context": "search",
        "boost": 3
      },
      {
        "context": "database",
        "boost": 1
      }
    ]
  }
}
```

Boost ưu tiên một context cao hơn trong ranking. Kiểm tra cú pháp context boost và cách kết hợp nhiều context trên phiên bản cluster đang chạy; đừng coi boost là một ràng buộc quyền truy cập.

### 7.6. Geo Context

Completion cũng hỗ trợ geo context để ưu tiên gợi ý gần vị trí. Mapping có thể khai báo:

```json
{
  "suggest": {
    "type": "completion",
    "contexts": [
      {
        "name": "location",
        "type": "geo",
        "precision": 5
      }
    ]
  }
}
```

Khi index, gắn tọa độ địa điểm vào context. Khi query, truyền tọa độ người dùng và precision/phạm vi phù hợp:

```json
{
  "contexts": {
    "location": [
      {
        "lat": 10.7769,
        "lon": 106.7009,
        "precision": 5
      }
    ]
  }
}
```

Geo context giúp phân loại/ưu tiên theo vùng địa lý. Nó không tự tính route distance chính xác như một hệ thống bản đồ và không thay thế geo query cho các truy vấn không gian tổng quát. Cần chọn precision theo độ phủ và quy mô địa lý của ứng dụng.

## 8. Fuzzy Completion

### 8.1. Khi người dùng gõ sai chính tả

Người dùng có thể nhập thiếu hoặc nhầm ký tự. Ví dụ `elastc` thay vì `elastic`. Fuzzy completion cho phép tìm các prefix gần đúng theo edit distance.

Ví dụ:

```http
POST /search-catalog/_search
{
  "size": 0,
  "suggest": {
    "fuzzy-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "transpositions": true
        }
      }
    }
  }
}
```

Các tùy chọn:
- `fuzziness`: số chỉnh sửa cho phép hoặc mức tự động nếu phiên bản hỗ trợ.
- `min_length`: độ dài tối thiểu trước khi áp dụng fuzzy.
- `prefix_length`: số ký tự đầu phải khớp chính xác.
- `transpositions`: có tính hoán đổi hai ký tự liền kề như một phép chỉnh sửa hay không.

Fuzzy có thể làm tăng số candidate và chi phí xử lý. Dùng ngưỡng phù hợp; không bật fuzzy cho prefix rất ngắn vì có thể tạo nhiều gợi ý không liên quan.

### 8.2. Fuzzy không thay thế synonym/alias

Fuzzy xử lý lỗi gõ gần giống. Alias là cách gọi khác có chủ đích. Ví dụ `es` là alias của Elasticsearch, không phải lỗi chính tả; nên index alias tường minh thay vì trông chờ fuzzy.

### 8.3. Fuzzy và ngôn ngữ

Với tiếng Việt có dấu, người dùng có thể gõ có dấu hoặc không dấu. Fuzzy không tự động thay thế một chính sách chuẩn hóa ngôn ngữ tốt. Nếu sản phẩm cần hỗ trợ cả hai, hãy thiết kế analyzer/alias phù hợp và kiểm tra Unicode, dấu thanh, ký tự kết hợp.

## 9. Analyzer, input và chất lượng gợi ý

### 9.1. Chuẩn hóa dữ liệu trước khi index

Dữ liệu gợi ý có thể đến từ:
- Danh mục quản trị.
- Tiêu đề nội dung.
- Tên sản phẩm.
- Lịch sử tìm kiếm đã được tổng hợp.
- Alias được biên tập.

Trước khi index, cần:
- Chuẩn hóa khoảng trắng.
- Loại bỏ input rỗng.
- Chuẩn hóa casing theo chính sách.
- Loại alias không liên quan.
- Giới hạn độ dài.
- Dedupe input trong cùng document nếu phù hợp.
- Tính weight từ nguồn tín hiệu rõ ràng.

Không index toàn bộ lịch sử truy vấn thô mà chưa lọc spam, thông tin cá nhân hoặc truy vấn nhạy cảm.

### 9.2. Unicode và tiếng Việt

Tiếng Việt có chữ có dấu và không dấu. Cần xác định UX muốn:
- Chỉ khớp có dấu.
- Chỉ khớp không dấu.
- Hỗ trợ cả hai dạng.

Có thể index hai alias, ví dụ `cơ sở dữ liệu` và `co so du lieu`, hoặc dùng analyzer/normalizer thích hợp. Completion analyzer cần được thử trên input và prefix thực tế. Không giả định fuzzy sẽ tự xử lý toàn bộ khác biệt dấu.

### 9.3. Stop words và token position

Nếu analyzer loại stop words, `preserve_position_increments` có thể ảnh hưởng cách completion xử lý khoảng cách giữa token. Ví dụ cụm có từ phổ biến bị bỏ đi có thể tạo prefix behavior khác kỳ vọng.

Dùng Analyze API với analyzer thật và thử các input có stop words. Nếu completion quan trọng với tiêu đề nhiều từ, đừng loại token quan trọng của tên riêng hoặc thuật ngữ.

### 9.4. Input alias cần có quy tắc

Ví dụ cùng một gợi ý có thể có:
- Tên chính: `Spring Data Elasticsearch`.
- Alias: `Spring Elasticsearch`.
- Alias viết tắt: `SDE`.

Alias viết tắt nên được index khi người dùng thực sự sử dụng nó. Không tạo alias tự động từ mọi chữ cái đầu nếu điều đó gây va chạm hoặc gợi ý không đúng.

## 10. Completion Suggester và các lựa chọn autocomplete khác

| Cơ chế | Kiểu khớp | Điểm mạnh | Khi nên cân nhắc |
|---|---|---|---|
| Completion Suggester | Prefix completion trên field chuyên biệt | Tối ưu cho dropdown gợi ý, weight và context | Danh mục gợi ý rõ ràng, cần phản hồi nhanh |
| Edge n-gram | Prefix token thông qua token n-gram | Tích hợp vào full-text query, tùy biến analyzer | Muốn query search thông thường hỗ trợ prefix |
| `search_as_you_type` | Search-as-you-type với các subfield được tạo tự động | Hỗ trợ match nhiều token và thứ tự gần đúng | Cần tìm kiếm khi nhập trên nội dung văn bản |
| Phrase Suggester | Đề xuất cụm từ thay thế dựa trên phrase model | Hữu ích cho sửa cụm từ | Muốn gợi ý cách viết/cụm từ khác |
| Term Suggester | Đề xuất term thay thế | Hữu ích cho spelling correction | Muốn sửa từ sai trong truy vấn |

### 10.1. Completion và edge n-gram

Edge n-gram tạo các token từ đầu từ, ví dụ `elastic` có thể sinh `e`, `el`, `ela`, `elas`... Query full-text sau đó tìm các token này.

Completion Suggester sử dụng cấu trúc riêng cho autocomplete. Edge n-gram linh hoạt hơn khi muốn tận dụng Query DSL, nhưng có thể làm index lớn do tạo nhiều token.

### 10.2. Completion và search_as_you_type

`search_as_you_type` là field type dành cho tìm kiếm khi người dùng đang nhập. Nó tạo các subfield phục vụ match theo token và thứ tự. Nó phù hợp khi người dùng cần tìm nội dung tổng quát, không chỉ chọn từ danh sách gợi ý được biên tập.

Completion phù hợp hơn khi ứng dụng có một tập suggestion rõ ràng, cần alias/weight/context và prefix response nhanh.

### 10.3. Completion và phrase/term suggester

Phrase/term suggester hướng tới sửa hoặc đề xuất từ/cụm từ dựa trên từ điển và thống kê. Completion hướng tới trả về các input đã được index theo prefix.

Nếu người dùng gõ sai một tên sản phẩm, có thể dùng fuzzy completion để chịu lỗi nhỏ; nếu muốn đề xuất cách viết đúng cho một truy vấn dài, phrase suggester có thể phù hợp hơn.

## 11. Hiệu năng, bộ nhớ và vận hành

### 11.1. FST và bộ nhớ

Completion structure được giữ trong bộ nhớ để phục vụ truy vấn nhanh. Vì vậy, số lượng input, độ dài input, số context và số shard đều ảnh hưởng tài nguyên.

Các biện pháp kiểm soát:
- Chỉ index suggestion có giá trị.
- Giới hạn `max_input_length`.
- Tránh alias trùng lặp hoặc vô ích.
- Dùng một completion field cho use case rõ ràng.
- Đo heap và thời gian warm-up/recovery trên dữ liệu đại diện.
- Không thêm toàn bộ nội dung document vào completion input.

### 11.2. Shard và replica

Suggestion được xử lý trên các shard của index và kết quả được phối hợp để trả response. Nhiều shard làm tăng fan-out của request và cấu trúc completion cần được quản lý trên nhiều shard.

Không tạo quá nhiều shard nhỏ chỉ để tăng throughput autocomplete. Chọn số primary shard theo dung lượng và khả năng mở rộng; replica có thể tăng khả năng phục vụ đọc nhưng cũng cần tài nguyên cho shard copy.

### 11.3. Refresh, merge và recovery

Sau index/update, completion data cần được cập nhật để truy vấn thấy input mới. Refresh và segment lifecycle có ảnh hưởng tới khả năng sẵn sàng cũng như chi phí bộ nhớ.

Khi restart node hoặc recover shard, cấu trúc completion cần được nạp lại từ dữ liệu index. Hãy benchmark thời gian phục hồi và thời gian suggestion đạt latency mục tiêu sau restart/relocation.

### 11.4. Caching ở ứng dụng

Prefix autocomplete có nhiều truy vấn lặp lại. Ứng dụng có thể cache kết quả phổ biến trong thời gian ngắn, nhưng cần:
- Bao gồm tenant/context/language trong cache key.
- Invalidate khi suggestion/weight/context thay đổi.
- Không chia sẻ cache giữa các phạm vi quyền khác nhau.
- Giới hạn TTL và kích thước cache.

### 11.5. Rate limit và debounce

Frontend không cần gửi request cho mọi phím ngay lập tức. Có thể debounce một khoảng ngắn, chỉ gọi khi prefix đạt độ dài tối thiểu, hủy request cũ khi người dùng tiếp tục gõ và giới hạn số kết quả.

Đây là tối ưu ở tầng ứng dụng; nó bổ sung cho hiệu năng FST chứ không thay thế cấu hình index tốt.

### 11.6. Quan sát chất lượng gợi ý

Theo dõi:
- Suggest latency p50/p95/p99.
- Tỷ lệ request không có options.
- Tỷ lệ người dùng chọn suggestion.
- Tỷ lệ chọn suggestion đầu tiên.
- Tỷ lệ bỏ gợi ý và tiếp tục gõ.
- Số lượng input/context và kích thước index.
- Heap, GC, refresh, merge và recovery.

Weight có thể được điều chỉnh từ tín hiệu sử dụng đã tổng hợp, nhưng cần chống feedback loop: suggestion được xếp đầu thường có nhiều click hơn chỉ vì vị trí của nó.

## 12. Thực hành: xây autocomplete catalog

Bài lab dùng Kibana Dev Tools Console. Index riêng là `es-lab-completion-002`. Kiểm tra trước khi tạo:

```http
HEAD /es-lab-completion-002
```

Nếu index đã tồn tại, chọn tên mới và thay nhất quán trong mọi request. Không xóa hoặc ghi đè index chứa dữ liệu khác.

### 12.1. Tạo mapping có category context

```http
PUT /es-lab-completion-002
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "analyzer": "simple",
        "search_analyzer": "simple",
        "preserve_separators": true,
        "preserve_position_increments": true,
        "max_input_length": 50,
        "contexts": [
          {
            "name": "category",
            "type": "category"
          }
        ]
      }
    }
  }
}
```

Field `category` dùng để lọc/hiển thị nghiệp vụ. Context `category` trong completion field là metadata dành riêng cho Completion Suggester; hai khái niệm có thể cùng giá trị nhưng mapping và mục đích khác nhau.

### 12.2. Index 12 suggestion documents

```http
POST /es-lab-completion-002/_bulk
{"index":{"_id":"p01"}}
{"title":"Elasticsearch","category":"database","status":"published","suggest":{"input":["elasticsearch","es search"],"weight":100,"contexts":{"category":["database","search"]}}}
{"index":{"_id":"p02"}}
{"title":"Elasticsearch Guide","category":"database","status":"published","suggest":{"input":["elasticsearch guide","guide elasticsearch"],"weight":80,"contexts":{"category":["database","search"]}}}
{"index":{"_id":"p03"}}
{"title":"Elasticsearch in Action","category":"book","status":"published","suggest":{"input":["elasticsearch in action"],"weight":60,"contexts":{"category":["book"]}}}
{"index":{"_id":"p04"}}
{"title":"Elastic Stack","category":"platform","status":"published","suggest":{"input":["elastic stack"],"weight":90,"contexts":{"category":["search","platform"]}}}
{"index":{"_id":"p05"}}
{"title":"Kibana","category":"observability","status":"published","suggest":{"input":["kibana"],"weight":70,"contexts":{"category":["observability"]}}}
{"index":{"_id":"p06"}}
{"title":"Kubernetes","category":"platform","status":"published","suggest":{"input":["kubernetes"],"weight":75,"contexts":{"category":["platform"]}}}
{"index":{"_id":"p07"}}
{"title":"Spring Data Elasticsearch","category":"java","status":"published","suggest":{"input":["spring data elasticsearch","sde"],"weight":95,"contexts":{"category":["java","database"]}}}
{"index":{"_id":"p08"}}
{"title":"OpenSearch","category":"search","status":"published","suggest":{"input":["opensearch"],"weight":85,"contexts":{"category":["search"]}}}
{"index":{"_id":"p09"}}
{"title":"Elasticsearch Security","category":"security","status":"published","suggest":{"input":["elasticsearch security"],"weight":110,"contexts":{"category":["security"]}}}
{"index":{"_id":"p10"}}
{"title":"Elastic APM","category":"observability","status":"published","suggest":{"input":["elastic apm"],"weight":55,"contexts":{"category":["observability"]}}}
{"index":{"_id":"p11"}}
{"title":"Search Relevance","category":"search","status":"published","suggest":{"input":["search relevance"],"weight":50,"contexts":{"category":["search"]}}}
{"index":{"_id":"p12"}}
{"title":"Elastic Cloud","category":"cloud","status":"published","suggest":{"input":["elastic cloud"],"weight":65,"contexts":{"category":["cloud"]}}}
```

Bulk API nhận NDJSON: mỗi dòng action đi kèm một dòng document và payload kết thúc bằng newline. Kiểm tra `errors: false` và từng `items[].index`; HTTP 200 không bảo đảm mọi item thành công.

Refresh và đếm:

```http
POST /es-lab-completion-002/_refresh
GET /es-lab-completion-002/_count
```

Kỳ vọng `count: 12`. Nếu count khác 12 hoặc có item bulk lỗi, xử lý ingest trước khi chạy suggest.

### 12.3. T01 — Prefix completion cơ bản

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "product-suggest": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

Expected document IDs theo weight giảm dần:
Fixture dùng một input khớp prefix `elas` cho mỗi document để expected IDs không bị lặp do một document có nhiều alias cùng khớp.

```text
p09 (110)
p01 (100)
p04 (90)
p02 (80)
p12 (65)
p03 (60)
p10 (55)
```

Cả bảy input đều bắt đầu bằng prefix `elas` sau analyzer. `p07` không xuất hiện vì input của nó bắt đầu bằng `spring`; việc title chứa Elasticsearch ở cuối không làm input trở thành prefix match.

### 12.4. T02 — Category context filter

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "search-only": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category": ["search"]
        }
      }
    }
  }
}
```

Expected IDs theo weight giảm dần: **`p01`, `p04`, `p02`**. Các suggestion khác có prefix đúng nhưng không mang context search nên bị loại.

### 12.5. T03 — Category context security

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "security-only": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category": ["security"]
        }
      }
    }
  }
}
```

Expected ID: **`p09`**. Test này xác nhận context lọc kết quả theo metadata đã index.

### 12.6. T04 — Prefix theo alias

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "alias-suggest": {
      "prefix": "es",
      "completion": {
        "field": "suggest",
        "size": 10
      }
    }
  }
}
```

Expected suggestion có input text `es search` trỏ tới document `p01`. Nó chứng minh alias có thể được gợi ý dù tên hiển thị chuẩn không bắt đầu bằng `es`.

### 12.7. T05 — Fuzzy completion cho lỗi gõ

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "fuzzy-suggest": {
      "prefix": "elastc",
      "completion": {
        "field": "suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "transpositions": true
        }
      }
    }
  }
}
```

Quan sát các input gần `elastic`/`elasticsearch` được trả về. Candidate cụ thể có thể phụ thuộc analyzer, phiên bản và fuzzy options; không dùng một thứ tự cố định làm assertion cho bài lab này.

### 12.8. T06 — Skip duplicate suggestion text

Để minh họa trùng text, index thêm một document có input `elasticsearch`:

```http
POST /es-lab-completion-002/_doc/p13
{
  "title": "Elasticsearch Handbook",
  "category": "book",
  "status": "published",
  "suggest": {
    "input": ["elasticsearch", "elasticsearch handbook"],
    "weight": 120,
    "contexts": {
      "category": ["book", "database"]
    }
  }
}
POST /es-lab-completion-002/_refresh
```

Không bật skip_duplicates, cùng text `elasticsearch` có thể xuất hiện từ nhiều document. Chạy:

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "with-duplicates": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": false
      }
    },
    "without-duplicates": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 10,
        "skip_duplicates": true
      }
    }
  }
}
```

So sánh options của hai suggest entry. Với `skip_duplicates: true`, text trùng được loại khỏi danh sách. Vì p13 có weight 120, nó có thể được chọn thay cho p01 ở text `elasticsearch`; mục tiêu của test là quan sát text duy nhất, không phải bảo đảm ID cụ thể khi có duplicate.

### 12.9. T07 — Giới hạn số gợi ý

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "top-three": {
      "prefix": "elas",
      "completion": {
        "field": "suggest",
        "size": 3
      }
    }
  }
}
```

Trước khi index p13, expected top 3 là `p09`, `p01` và `p04`. Sau khi index p13, p13 có weight 120 và có thể đứng đầu; hãy chạy test trên trạng thái dữ liệu hiện tại và ghi rõ thời điểm fixture được nạp.

### 12.10. T08 — Kiểm tra nhiều từ

```http
POST /es-lab-completion-002/_search
{
  "size": 0,
  "suggest": {
    "multiword-suggest": {
      "prefix": "spring",
      "completion": {
        "field": "suggest",
        "size": 5
      }
    }
  }
}
```

Expected ID: **`p07`** với input `spring data elasticsearch` hoặc `spring elasticsearch`. Quan sát `options[].text` để thấy input alias nào đã match.

## 13. Các lưu ý về lab và expected behavior

| Test | Mục tiêu | Expected behavior |
|---|---|---|
| T01 | Prefix `elas` | 7 document ban đầu, xếp theo weight |
| T02 | Context search | p01, p04, p02 |
| T03 | Context security | p09 |
| T04 | Alias prefix `es` | p01 qua input `es search` |
| T05 | Fuzzy prefix sai chính tả | Có candidate gần prefix; kiểm tra response thực tế |
| T06 | Duplicate text | skip_duplicates loại text trùng |
| T07 | Giới hạn size | Tối đa 3 options; top thay đổi nếu đã thêm p13 |
| T08 | Multi-word prefix | p07 |

T01–T05 và T07–T08 dùng fixture 12 document ban đầu; T06 bổ sung p13. Nếu chạy lại T01 sau T06, kết quả top và số options sẽ thay đổi vì p13 có weight cao. Để lặp lại từ đầu, dùng index mới theo hướng dẫn preflight thay vì xóa index tùy tiện.

## 14. Bảo mật và chất lượng dữ liệu gợi ý

### 14.1. Không đưa dữ liệu nhạy cảm vào suggestion

Suggestion thường hiển thị ngay trong giao diện trước khi người dùng mở document. Nếu index email, số điện thoại, tên cá nhân, mã bí mật hoặc nội dung nội bộ vào completion input, dữ liệu có thể bị lộ qua dropdown.

Chỉ index dữ liệu được phép hiển thị trong ngữ cảnh người dùng hiện tại. Áp dụng phân quyền ở API layer và dùng context filter từ nguồn đáng tin cậy.

### 14.2. Context không phải access control

Category/geo context giúp lọc và boost suggestion. Nó không phải cơ chế authorization đầy đủ. Người dùng không được tự chọn một context để vượt quyền. Server phải kiểm tra tenant, role và phạm vi truy cập trước khi xây request.

### 14.3. Chống dữ liệu gợi ý rác

Lịch sử tìm kiếm có thể chứa:
- Spam và bot traffic.
- Thông tin cá nhân do người dùng nhập.
- Chuỗi lỗi hoặc ký tự bất thường.
- Truy vấn chỉ có một lần và không có giá trị.
- Từ khóa độc hại hoặc nội dung không phù hợp.

Cần có quy trình tổng hợp, lọc spam, ngưỡng tần suất, kiểm duyệt và TTL trước khi đưa lịch sử tìm kiếm thành suggestion.

### 14.4. Kiểm soát weight

Không để client tự gửi weight có thể làm thay đổi thứ tự gợi ý. Weight nên được tính ở backend hoặc từ nguồn quản trị có quyền. Giới hạn miền weight để tránh một record bất thường chiếm toàn bộ top suggestions.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Suggest không trả kết quả | Field không phải completion hoặc prefix không match input | Kiểm tra mapping, input, analyzer và prefix |
| Vừa index xong chưa thấy suggestion | Chưa refresh | Kiểm tra refresh policy hoặc refresh trong lab |
| Prefix có dấu không khớp | Analyzer/index input khác analyzer/query | Dùng Analyze API và thống nhất chuẩn hóa |
| Gợi ý bắt đầu giữa chuỗi không xuất hiện | Completion là prefix-oriented | Dùng alias, edge n-gram hoặc search_as_you_type |
| Alias không xuất hiện | Chưa index alias vào input | Thêm input alias hợp lệ |
| Thứ tự không đúng mong muốn | Weight chưa phù hợp hoặc bằng nhau | Thiết kế weight có quy tắc |
| Nhiều suggestion cùng text | Nhiều input/document trùng | Dedupe dữ liệu hoặc bật skip_duplicates |
| Context filter trả rỗng | Context mapping/index value/query context không trùng | Kiểm tra tên context và giá trị đã index |
| Context không lọc như mong đợi | Dữ liệu thiếu context hoặc context query được xây sai | Kiểm tra mapping và document source |
| Fuzzy trả quá nhiều kết quả | Fuzziness cao hoặc prefix ngắn | Tăng min_length/prefix_length hoặc giảm fuzziness |
| Heap tăng sau khi thêm alias | FST và dữ liệu completion lớn hơn | Giảm input, alias và max_input_length |
| Suggest chậm khi restart | Completion structure cần được nạp lại | Benchmark recovery/warm-up và bố trí heap |
| Gợi ý lộ dữ liệu không phù hợp | Index dữ liệu nhạy cảm hoặc thiếu authorization | Lọc dữ liệu và kiểm tra quyền ở backend |
| Context geo quá rộng/hẹp | Precision chưa phù hợp | Điều chỉnh precision và kiểm thử vùng địa lý |

### Checklist trước khi bật autocomplete production

```text
[ ] Field completion có mapping đúng?
[ ] Input chỉ chứa tên/alias người dùng thực sự cần gợi ý?
[ ] Analyzer và search_analyzer đã được kiểm tra?
[ ] Tiếng Việt, Unicode, dấu và alias đã có test?
[ ] Weight có nguồn và quy tắc cập nhật rõ?
[ ] Context mapping và context values khớp nhau?
[ ] Context được tạo từ server và không dùng thay authorization?
[ ] Prefix tối thiểu và số options phù hợp UX?
[ ] skip_duplicates có cần thiết không?
[ ] Fuzzy chỉ bật khi có nhu cầu và đã đo chi phí?
[ ] max_input_length phù hợp?
[ ] Heap, refresh, merge và recovery đã được benchmark?
[ ] Cache key có chứa tenant/context/language?
[ ] Suggestion không chứa dữ liệu nhạy cảm?
[ ] Có metric về latency, zero-result và selection rate?
```

## 16. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, Completion Suggester là một phần của Search request. Có thể sử dụng Elasticsearch Java API Client trực tiếp hoặc abstraction của Spring Data Elasticsearch, tùy phiên bản thư viện.

Một luồng triển khai thường gồm:

1. Tạo mapping có field kiểu completion và context nếu cần.
2. Xây DTO suggestion gồm ID, title, inputs, weight và contexts.
3. Chuẩn hóa alias ở backend trước khi index.
4. Index hoặc update suggestion document bằng repository/operations hoặc Java API Client.
5. Tạo suggest request từ prefix đã được validate.
6. Giới hạn size, fuzzy và context theo UX.
7. Đọc options và map về DTO nhẹ cho frontend.
8. Khi người dùng chọn, dùng ID hoặc key ổn định để mở kết quả chuẩn.
9. Kiểm tra quyền truy cập của document ở bước lấy nội dung thực tế.

Response DTO có thể chứa:
- `text`: input được gợi ý.
- `documentId`: ID document nguồn.
- `displayText`: nhãn chuẩn.
- `category`: loại gợi ý nếu được phép hiển thị.
- `score`: điểm/weight để debug hoặc phân tích.
- `urlKey`: khóa điều hướng đã được backend kiểm tra.

Không nên trả nguyên `_source` nếu chỉ cần vài field hiển thị. Dùng source filtering hoặc map response thành DTO có allowlist.

### 16.1. Tách suggestion index và content index

Với hệ thống lớn, có thể tách:
- Content index: chứa document đầy đủ phục vụ full-text search.
- Suggestion index: chứa nhãn, alias, weight, context và ID tham chiếu.

Lợi ích là có thể cập nhật suggestion độc lập, giữ mapping gọn và tối ưu dữ liệu autocomplete. Đổi lại, ứng dụng phải đồng bộ ID, xóa/update và xử lý document đã bị gỡ quyền.

Nếu dùng chung index, schema đơn giản hơn nhưng completion field nằm cùng lifecycle với content document. Chọn theo khối lượng dữ liệu và cách quản trị.

### 16.2. Kiểm thử tích hợp

Integration test nên bao gồm:
- Prefix chính xác và prefix nhiều từ.
- Alias.
- Weight ordering.
- Category/geo context.
- Duplicate và skip_duplicates.
- Fuzzy với lỗi gõ.
- Analyzer Unicode/tiếng Việt.
- Refresh visibility.
- Document bị xóa hoặc thay đổi quyền.
- Response khi không có suggestion.

Không chỉ test một query prefix tiếng Anh; autocomplete thường bộc lộ lỗi ở alias, dấu tiếng Việt và context.

## 17. Câu hỏi tự kiểm tra

1. Completion Suggester giải quyết bài toán UX nào?
2. Prefix completion khác substring search thế nào?
3. Vì sao Elasticsearch dùng FST cho completion?
4. FST có phải một field mà ứng dụng tự gửi không?
5. Mapping cần khai báo kiểu gì cho completion field?
6. Input có thể chứa nhiều alias không?
7. Weight ảnh hưởng ranking thế nào?
8. Vì sao không nên index toàn bộ nội dung document làm input?
9. Prefix và size nằm ở đâu trong suggest request?
10. Top-level search size có giống completion size không?
11. Skip duplicates xử lý dạng trùng lặp nào?
12. Category context cần khai báo ở mapping và document ra sao?
13. Geo context dùng cho tình huống nào?
14. Context có thay thế authorization không?
15. Fuzzy completion hữu ích khi nào và có chi phí gì?
16. Vì sao fuzzy không thay thế alias?
17. Completion Suggester khác edge n-gram/search_as_you_type thế nào?
18. Max input length giúp kiểm soát điều gì?
19. Vì sao FST và alias có ảnh hưởng tới heap?
20. Khi tích hợp Java/Spring Data Elasticsearch, cần kiểm thử trường hợp nào?

**Đáp án định hướng:**

1. Hiển thị gợi ý khi người dùng đang nhập.
2. Prefix khớp từ đầu input; substring có thể khớp ở giữa chuỗi.
3. FST biểu diễn input/prefix hiệu quả và hỗ trợ truy vấn completion nhanh.
4. Không; Elasticsearch xây dựng và quản lý cấu trúc nội bộ.
5. Completion.
6. Có; nhiều input có thể trỏ tới cùng một suggestion document.
7. Weight cao hơn thường được ưu tiên trước.
8. Vì làm tăng kích thước cấu trúc và tạo gợi ý không có giá trị.
9. Prefix ở suggest entry; size trong completion options.
10. Không; top-level size điều khiển hits, completion size điều khiển suggestion options.
11. Text suggestion trùng trong danh sách kết quả.
12. Khai báo contexts trong mapping, index context values cùng suggestion và gửi context khi query.
13. Gợi ý địa điểm gần một tọa độ.
14. Không; quyền truy cập phải được kiểm tra ở backend.
15. Khi cần chịu lỗi gõ gần đúng; fuzzy có thể tăng candidate và chi phí.
16. Alias là cách gọi khác có chủ đích, không phải lỗi chỉnh sửa ký tự.
17. Completion dùng FST và input chuyên biệt; edge n-gram/search_as_you_type phục vụ full-text prefix/multi-token theo cách khác.
18. Độ dài input được lập chỉ mục.
19. Vì mỗi input/context góp phần vào dữ liệu completion được giữ để phục vụ truy vấn.
20. Prefix, alias, weight, context, duplicate, fuzzy, Unicode, refresh và authorization.

## 18. Ghi nhớ

**Completion Suggester dành cho autocomplete theo prefix trên một tập input được thiết kế riêng.** Ứng dụng khai báo field `completion`, index input/alias cùng weight và context, sau đó gửi suggest request bằng prefix. Elasticsearch dùng FST để phục vụ gợi ý nhanh; weight ưu tiên kết quả, còn category/geo context giúp thu hẹp hoặc boost theo ngữ cảnh.

Chất lượng autocomplete phụ thuộc chủ yếu vào dữ liệu input, analyzer, alias, weight và context. Hãy giới hạn input, đo heap/recovery, dùng fuzzy có kiểm soát và không xem context là cơ chế phân quyền. Trong Java/Spring Data Elasticsearch, trả DTO gọn với ID và nhãn chuẩn, kiểm tra quyền khi người dùng chọn kết quả, và đo cả latency lẫn tỷ lệ suggestion được sử dụng.

