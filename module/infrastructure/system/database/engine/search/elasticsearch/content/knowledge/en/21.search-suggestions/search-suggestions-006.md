# So sánh completion, edge n-gram và search_as_you_type trong Elasticsearch

Khi người dùng gõ một truy vấn vào ô tìm kiếm, ứng dụng thường muốn hiển thị gợi ý ngay khi họ chưa nhập xong. Có ba cách phổ biến để xây dựng trải nghiệm này trong Elasticsearch: **Completion Suggester**, **edge n-gram** và **search_as_you_type**. Cả ba đều hỗ trợ tìm kiếm khi đang nhập, nhưng khác nhau về cách lập chỉ mục, kiểu truy vấn, thứ tự từ, xếp hạng, khả năng mở rộng và chi phí lưu trữ.

- **Completion Suggester** dùng cấu trúc completion chuyên biệt, tối ưu cho việc lấy danh sách gợi ý bắt đầu bằng prefix.
- **Edge n-gram** tạo các prefix token ngay lúc index, sau đó tìm bằng truy vấn text thông thường.
- **search_as_you_type** là field type được thiết kế riêng cho tìm kiếm khi nhập, tạo các subfield shingle và prefix để kết hợp với multi_match kiểu bool_prefix.

Bài học thuộc chương **Gợi ý tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào việc chọn đúng chiến lược autocomplete cho danh mục sản phẩm và các ô tìm kiếm trong ứng dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Completion Suggester, edge n-gram và search_as_you_type.
2. Giải thích mỗi chiến lược xử lý prefix ở thời điểm index hay query.
3. Tạo mapping và analyzer cho edge n-gram.
4. Dùng Completion Suggester để trả về các lựa chọn gợi ý có trọng số.
5. Dùng multi_match với bool_prefix trên các subfield search_as_you_type.
6. Hiểu ảnh hưởng của thứ tự từ, prefix ở đầu chuỗi và prefix của token cuối.
7. Nhận biết giới hạn max_gram, chi phí index và chi phí bộ nhớ.
8. Chọn chiến lược theo yêu cầu về độ trễ, relevance, typo tolerance và lọc theo ngữ cảnh.
9. Kết hợp autocomplete với query/filter để giới hạn tenant, trạng thái và danh mục.
10. Thiết kế benchmark và kiểm thử chất lượng gợi ý bằng dữ liệu đại diện.

## 2. Autocomplete cần giải quyết điều gì?

Giả sử danh mục có các sản phẩm:

| Sản phẩm | Từ khóa gợi ý |
|---|---|
| Wireless Noise Cancelling Headphones | wireless, noise, cancelling, headphones |
| Wireless Earbuds | wireless, earbuds |
| Noise Cancelling Earbuds | noise, cancelling, earbuds |
| Bluetooth Portable Speaker | bluetooth, portable, speaker |
| Studio Monitor Headphones | studio, monitor, headphones |

Người dùng có thể nhập:

- wire: muốn thấy gợi ý bắt đầu bằng Wireless.
- wireless noi: muốn tìm sản phẩm có các từ Wireless và Noise.
- head: muốn tìm các tiêu đề có token bắt đầu bằng Head.
- bluetooth spe: muốn tìm Bluetooth Speaker.

Một autocomplete tốt cần xác định:

- Gợi ý phải bắt đầu bằng prefix của toàn cụm hay có thể khớp prefix ở bất kỳ token nào?
- Thứ tự từ có quan trọng không?
- Có cần ưu tiên sản phẩm phổ biến hoặc được biên tập không?
- Có cần hỗ trợ typo như wirless?
- Có cần lọc theo category, trạng thái, ngôn ngữ hoặc quyền truy cập?
- Có cần trả danh sách suggestion riêng hay trả search hits đầy đủ?

Các câu trả lời này quyết định cách chọn cơ chế.

## 3. So sánh nhanh ba chiến lược

| Tiêu chí | Completion Suggester | Edge n-gram | search_as_you_type |
|---|---|---|---|
| Mục tiêu chính | Danh sách gợi ý prefix | Match prefix của token bằng inverted index | Tìm kiếm khi nhập trên nhiều token |
| Cách chuẩn bị | Field completion và completion inputs | Analyzer tạo prefix token lúc index | Field type chuyên biệt tạo subfield shingle/prefix |
| Truy vấn | completion suggester trong suggest | match hoặc query text trên field edge | multi_match với bool_prefix |
| Prefix ở đầu toàn input | Rất phù hợp | Có thể match prefix ở các token khác | Hỗ trợ prefix token cuối cùng trong truy vấn |
| Tìm token ở giữa tiêu đề | Không tự nhiên; cần thêm input thay thế | Có thể match prefix ở bất kỳ token nào được index | Có thể match nhiều token theo thứ tự linh hoạt |
| Xếp hạng | Completion weight và scoring của suggester | Relevance scoring của query text | Relevance scoring kết hợp field/shingle |
| Typo tolerance | Có tùy chọn fuzzy của completion | Có thể phối hợp fuzzy query nhưng cần cân nhắc chi phí | bool_prefix không hỗ trợ fuzziness trực tiếp; cần chiến lược bổ sung |
| Lọc ngữ cảnh | Có category/geo contexts | Dùng query/filter thông thường | Dùng query/filter thông thường |
| Chi phí chính | Cấu trúc completion chuyên biệt trong bộ nhớ | Tăng số term trong inverted index | Tăng subfield và dữ liệu index |
| Phù hợp | Search box gợi ý cụm từ/sản phẩm phổ biến | Autocomplete token linh hoạt, cần query DSL | Search-as-you-type nhiều từ với relevance tốt |

Không có chiến lược tốt nhất cho mọi ứng dụng. Completion phù hợp khi UI cần một danh sách suggestion riêng. Edge n-gram phù hợp khi muốn kiểm soát analyzer và query như full-text search. search_as_you_type là lựa chọn tiện lợi khi cần match nhiều từ trong tiêu đề mà không tự thiết kế nhiều analyzer/subfield.

## 4. Chuẩn bị index thực hành

Ta tạo index catalog_suggest_demo với ba cách lập chỉ mục trên cùng tên sản phẩm để so sánh trực tiếp.

### 4.1. Mapping và analyzer

```http
PUT /catalog_suggest_demo
{
  "settings": {
    "index": {
      "max_ngram_diff": 18
    },
    "analysis": {
      "filter": {
        "title_edge_ngram": {
          "type": "edge_ngram",
          "min_gram": 2,
          "max_gram": 20
        }
      },
      "analyzer": {
        "title_autocomplete_index": {
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "title_edge_ngram"
          ]
        },
        "title_autocomplete_search": {
          "tokenizer": "standard",
          "filter": [
            "lowercase"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "fields": {
          "edge": {
            "type": "text",
            "analyzer": "title_autocomplete_index",
            "search_analyzer": "title_autocomplete_search"
          },
          "sayt": {
            "type": "search_as_you_type",
            "max_shingle_size": 3
          }
        }
      },
      "title_suggest": {
        "type": "completion"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "popularity": {
        "type": "integer"
      }
    }
  }
}
```

Mapping có ba field phục vụ ba chiến lược:

- title_suggest: completion field dành cho Completion Suggester.
- title.edge: text multi-field được index bằng analyzer edge n-gram.
- title.sayt: search_as_you_type field với các subfield do Elasticsearch tạo.

max_ngram_diff được đặt bằng 18 vì max_gram - min_gram = 20 - 2. Cluster/index có giới hạn chênh lệch n-gram; nếu chọn khoảng khác, điều chỉnh setting tương ứng theo phiên bản Elasticsearch đang dùng.

### 4.2. Index dữ liệu mẫu

```http
PUT /catalog_suggest_demo/_doc/p-001
{
  "product_id": "p-001",
  "title": "Wireless Noise Cancelling Headphones",
  "title_suggest": {
    "input": [
      "Wireless Noise Cancelling Headphones",
      "Wireless Headphones"
    ],
    "weight": 100
  },
  "category": "headphones",
  "status": "active",
  "popularity": 950
}

PUT /catalog_suggest_demo/_doc/p-002
{
  "product_id": "p-002",
  "title": "Wireless Earbuds",
  "title_suggest": {
    "input": [
      "Wireless Earbuds"
    ],
    "weight": 90
  },
  "category": "earbuds",
  "status": "active",
  "popularity": 880
}

PUT /catalog_suggest_demo/_doc/p-003
{
  "product_id": "p-003",
  "title": "Noise Cancelling Earbuds",
  "title_suggest": {
    "input": [
      "Noise Cancelling Earbuds"
    ],
    "weight": 80
  },
  "category": "earbuds",
  "status": "active",
  "popularity": 760
}

PUT /catalog_suggest_demo/_doc/p-004
{
  "product_id": "p-004",
  "title": "Bluetooth Portable Speaker",
  "title_suggest": {
    "input": [
      "Bluetooth Portable Speaker"
    ],
    "weight": 70
  },
  "category": "speakers",
  "status": "active",
  "popularity": 690
}

PUT /catalog_suggest_demo/_doc/p-005
{
  "product_id": "p-005",
  "title": "Studio Monitor Headphones",
  "title_suggest": {
    "input": [
      "Studio Monitor Headphones",
      "Monitor Headphones"
    ],
    "weight": 60
  },
  "category": "headphones",
  "status": "active",
  "popularity": 520
}

PUT /catalog_suggest_demo/_doc/p-006
{
  "product_id": "p-006",
  "title": "Wireless Gaming Mouse",
  "title_suggest": {
    "input": [
      "Wireless Gaming Mouse"
    ],
    "weight": 50
  },
  "category": "accessories",
  "status": "inactive",
  "popularity": 430
}

POST /catalog_suggest_demo/_refresh
```

Document p-006 có status inactive để minh họa lọc kết quả. Trường popularity chỉ là số giả lập cho bài học; completion weight được đặt trong completion input và không tự động lấy từ field popularity.

## 5. Completion Suggester

Completion Suggester là cơ chế chuyên biệt để trả về danh sách gợi ý khi người dùng nhập prefix. Elasticsearch xây dựng cấu trúc completion dựa trên các input đã index, dùng cấu trúc FST được giữ trong bộ nhớ để tối ưu việc tìm kiếm prefix với độ trễ thấp.

### 5.1. Mapping completion

Một field completion cơ bản:

```json
"title_suggest": {
  "type": "completion"
}
```

Document có thể cung cấp một chuỗi, một mảng chuỗi hoặc object chứa input, weight và các thông tin liên quan:

```json
"title_suggest": {
  "input": [
    "Wireless Noise Cancelling Headphones",
    "Wireless Headphones"
  ],
  "weight": 100
}
```

- input: các cụm từ có thể được gợi ý.
- weight: trọng số dùng để ưu tiên suggestion.
- Có thể thêm nhiều input đồng nghĩa hoặc cách diễn đạt khác cho cùng một document.

### 5.2. Query prefix

```http
POST /catalog_suggest_demo/_search
{
  "size": 0,
  "suggest": {
    "product-title": {
      "prefix": "wire",
      "completion": {
        "field": "title_suggest",
        "size": 5,
        "skip_duplicates": true
      }
    }
  }
}
```

Completion suggester trả về suggest.product-title với danh sách options. Mỗi option có thể chứa:

- text: nội dung suggestion.
- _id, _index và _source nếu response được cấu hình trả các metadata tương ứng.
- _score: điểm của suggestion, chịu ảnh hưởng bởi weight và scoring của completion.

Kết quả là danh sách suggestion, không phải danh sách search hits thông thường. Vì vậy client đọc mảng trong suggest, không đọc hits.hits.

### 5.3. Prefix được so khớp ở đâu?

Completion Suggester tìm prefix ở đầu input suggestion. Với input Wireless Noise Cancelling Headphones:

- wire có thể khớp.
- wireless noi có thể khớp khi prefix tiếp tục theo chuỗi input.
- head không tự khớp input đó vì head nằm ở token cuối, không phải đầu input.

Nếu muốn hỗ trợ head cho cùng sản phẩm, thêm input thay thế như Headphones Wireless Noise Cancelling hoặc một completion input riêng phù hợp với cách người dùng tìm. Cần cân nhắc số lượng input vì chúng làm tăng dữ liệu completion.

### 5.4. Trọng số và thứ tự gợi ý

Completion input có thể mang weight để ưu tiên cụm từ. Dùng weight cho các tín hiệu biên tập hoặc phổ biến đã được tính ở ứng dụng, chẳng hạn:

- Sản phẩm bán chạy.
- Truy vấn tìm kiếm phổ biến.
- Thương hiệu được ưu tiên.
- Gợi ý do biên tập viên quản lý.

Không nên coi weight là một công thức relevance tổng quát. Nếu thứ hạng cần kết hợp nhiều tín hiệu động như tồn kho, giá, quyền truy cập hoặc doanh thu theo thời gian, có thể cần truy vấn search thông thường hoặc xử lý ranking ở tầng ứng dụng.

### 5.5. Fuzzy completion

Completion Suggester hỗ trợ fuzzy option để xử lý một số lỗi gõ:

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "product-title": {
      "prefix": "wirless",
      "completion": {
        "field": "title_suggest",
        "size": 5,
        "fuzzy": {
          "fuzziness": "AUTO"
        }
      }
    }
  }
}
```

Fuzzy matching có thêm chi phí và có thể tạo suggestion không mong muốn nếu cấu hình quá rộng. Hãy kiểm thử với lỗi gõ thường gặp, giới hạn số option và không bật fuzzy mặc định nếu nhu cầu chỉ là prefix chính xác.

### 5.6. Context suggester

Completion field có thể được cấu hình category hoặc geo context để lọc suggestion theo ngữ cảnh. Ví dụ ứng dụng chỉ gợi ý sản phẩm thuộc category hiện tại. Context phải được khai báo trong mapping và được gửi cùng completion input; đây là khả năng riêng của Completion Suggester.

Ví dụ mapping category context:

```json
"title_suggest": {
  "type": "completion",
  "contexts": [
    {
      "name": "product_category",
      "type": "category"
    }
  ]
}
```

Khi index input, có thể gắn context:

```json
"title_suggest": {
  "input": ["Wireless Earbuds"],
  "weight": 90,
  "contexts": {
    "product_category": ["earbuds"]
  }
}
```

Và query:

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "product-title": {
      "prefix": "wire",
      "completion": {
        "field": "title_suggest",
        "contexts": {
          "product_category": ["earbuds"]
        },
        "size": 5
      }
    }
  }
}
```

Context filtering hữu ích cho phân loại hoặc vị trí, nhưng cần bảo đảm context được index đúng và không dùng context do client tự gửi như một ranh giới phân quyền. Điều kiện bảo mật vẫn phải được kiểm soát ở tầng ứng dụng/Elasticsearch security.

Contexts phải được khai báo trong mapping của completion field trước khi index dữ liệu. Ví dụ mapping ở phần này là cấu hình thay thế cho field title_suggest trong index mới; không thể chỉ thêm đoạn JSON context vào một field completion đã tồn tại rồi mong dữ liệu cũ tự có context. Khi thay đổi thiết kế context, cần tạo mapping phù hợp và reindex dữ liệu.

## 6. Edge n-gram

Edge n-gram là cách tạo các prefix token từ mỗi token trong văn bản khi index. Với token wireless, cấu hình min_gram 2 và max_gram 6 có thể tạo:

wi, wir, wire, wirel, wirele.

Khi người dùng gõ wire, search analyzer giữ nguyên token wire; truy vấn match trên field edge tìm được term đã được index.

Có thể xem token thực tế bằng Analyze API:

```http
POST /catalog_suggest_demo/_analyze
{
  "analyzer": "title_autocomplete_index",
  "text": "Wireless Noise"
}
```

Response sẽ thể hiện các prefix token đã tạo cho từng từ. Đây là cách kiểm tra nhanh min_gram, max_gram và lowercase trước khi debug search query.

### 6.1. Vì sao dùng hai analyzer?

Thông thường cần hai analyzer:

- **Index analyzer:** lowercase và tạo edge n-gram.
- **Search analyzer:** lowercase nhưng không tạo n-gram.

Nếu cũng tạo n-gram ở search time, truy vấn có thể bị mở rộng thành nhiều token không cần thiết và làm thay đổi semantics match.

Trong mapping thực hành, hai analyzer đã được khai báo:

```json
"analyzer": {
  "title_autocomplete_index": {
    "tokenizer": "standard",
    "filter": ["lowercase", "title_edge_ngram"]
  },
  "title_autocomplete_search": {
    "tokenizer": "standard",
    "filter": ["lowercase"]
  }
}
```

### 6.2. Truy vấn edge n-gram

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "match": {
            "title.edge": {
              "query": "wireless noi",
              "operator": "and"
            }
          }
        }
      ]
    }
  }
}
```

Với operator and, cả hai token query phải khớp. Vì edge n-gram được tạo cho từng token, prefix noi có thể khớp token Noise dù nó không nằm ở đầu toàn tiêu đề.

### 6.3. Edge n-gram có thể match token ở giữa

Đây là khác biệt quan trọng với Completion Suggester. Nếu tiêu đề là Studio Monitor Headphones, truy vấn head có thể khớp title.edge vì analyzer tạo prefix cho token Headphones.

Điều này làm edge n-gram phù hợp với autocomplete mà người dùng có thể bắt đầu từ một từ bất kỳ trong tiêu đề. Đổi lại, index lưu nhiều term hơn.

### 6.4. max_gram và truy vấn dài

Edge n-gram chỉ tạo prefix tới max_gram. Nếu max_gram là 20 nhưng người dùng nhập một token dài hơn 20 ký tự, search analyzer tạo token đầy đủ dài hơn; term đó có thể không tồn tại trong field edge.

Các cách xử lý:

- Chọn max_gram phù hợp với độ dài token thực tế và giới hạn index.
- Dùng match_bool_prefix trên search_as_you_type field hoặc prefix query trên một keyword subfield được thiết kế phù hợp nếu cần fallback cho token dài. Field title chuẩn với analyzer thông thường chỉ khớp token đầy đủ, không tự khớp prefix của token.
- Có thể thiết kế UI chuyển từ autocomplete sang full-text search khi người dùng nhập đủ dài.

Không tăng max_gram tùy tiện: mỗi prefix bổ sung có thể làm tăng số term và dung lượng inverted index.

### 6.5. token filter và tokenizer

Ví dụ trong bài dùng edge_ngram token filter sau standard tokenizer. Có thể dùng edge_ngram tokenizer thay thế; tokenizer có thêm cấu hình token_chars để xác định nhóm ký tự được giữ trong token. Hãy chọn một cách theo yêu cầu phân tách từ và kiểm thử với dấu câu, số, mã sản phẩm và ngôn ngữ thực tế.

Với tiếng Việt, analyzer mặc định không tự giải quyết mọi vấn đề tách từ tiếng Việt. Cần thử các cụm có dấu, không dấu, dấu gạch nối, mã SKU và cách người dùng nhập thực tế; nếu cần phân đoạn từ tiếng Việt chuyên sâu, cân nhắc analyzer/plugin phù hợp và đánh giá tương thích cluster.

## 7. search_as_you_type

search_as_you_type là field type được Elasticsearch thiết kế cho tìm kiếm khi người dùng đang nhập. Khi mapping field này, Elasticsearch tự tạo các subfield để hỗ trợ shingle và prefix.

Với field title.sayt và max_shingle_size: 3, các subfield quan trọng gồm:

- title.sayt: field gốc.
- title.sayt._2gram: shingle hai token.
- title.sayt._3gram: shingle ba token.
- title.sayt._index_prefix: subfield prefix được tạo để tối ưu prefix query trên token cuối.

Không cần tự định nghĩa edge n-gram analyzer cho field này.

### 7.1. Query bằng multi_match bool_prefix

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "wireless noi",
            "type": "bool_prefix",
            "operator": "and",
            "fields": [
              "title.sayt",
              "title.sayt._2gram",
              "title.sayt._3gram"
            ]
          }
        }
      ]
    }
  }
}
```

bool_prefix tạo truy vấn dạng match bool prefix: các term trước term cuối được tìm như term thông thường, còn term cuối được tìm theo prefix. Các shingle subfield giúp tăng điểm cho chuỗi từ xuất hiện gần nhau/theo đúng thứ tự.

### 7.2. Thứ tự từ và relevance

search_as_you_type có thể tìm các từ trong truy vấn ở thứ tự linh hoạt theo semantics của bool query. Các subfield shingle giúp kết quả có cụm từ khớp liền nhau và đúng thứ tự được xếp hạng cao hơn.

Ví dụ:

- wireless noi có thể tìm Wireless Noise Cancelling Headphones.
- noise wireless vẫn có thể tìm document chứa cả hai từ nếu query operator cho phép.
- Cụm từ có thứ tự liên tiếp có thể nhận điểm tốt hơn qua shingle subfield.

Nếu muốn tất cả token phải có mặt, dùng operator and. Nếu chấp nhận chỉ một phần token khớp, có thể chọn operator khác nhưng phải đánh giá chất lượng kết quả.

### 7.3. Prefix của token cuối

search_as_you_type được thiết kế cho trải nghiệm nhập dần: các từ đã hoàn chỉnh được match như term, còn token cuối có thể là prefix. Subfield _index_prefix giúp xử lý prefix đó hiệu quả.

Không nhầm cơ chế này với phrase suggester. Nó không tự sửa chính tả hoặc hiểu ý nghĩa truy vấn; nó thực hiện matching và scoring trên các term đã index.

### 7.4. Tùy chỉnh max_shingle_size

max_shingle_size xác định kích thước shingle lớn nhất được tạo. Giá trị mặc định là 3; có thể chọn 2, 3 hoặc 4 theo cấu hình field và phiên bản hỗ trợ. Shingle lớn hơn có thể giúp ưu tiên cụm từ dài hơn, nhưng tăng dữ liệu index. Chỉ thay đổi khi có truy vấn thực tế và benchmark chứng minh lợi ích.

## 8. Cùng một prefix, ba kiểu truy vấn

### 8.1. Completion Suggester

```http
POST /catalog_suggest_demo/_search
{
  "suggest": {
    "title-suggest": {
      "prefix": "wireless",
      "completion": {
        "field": "title_suggest",
        "size": 5
      }
    }
  }
}
```

Kết quả là danh sách suggestion bắt đầu bằng wireless, được xếp theo completion scoring/weight.

### 8.2. Edge n-gram

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "match": {
      "title.edge": {
        "query": "wireless",
        "operator": "and"
      }
    }
  }
}
```

Kết quả là search hits thông thường, được xếp theo relevance scoring của query.

### 8.3. search_as_you_type

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "multi_match": {
      "query": "wireless",
      "type": "bool_prefix",
      "fields": [
        "title.sayt",
        "title.sayt._2gram",
        "title.sayt._3gram"
      ]
    }
  }
}
```

Kết quả là search hits thông thường, kết hợp match prefix và tín hiệu shingle để xếp hạng.

Ba request có thể trả những tập kết quả khác nhau vì chúng có semantics khác nhau. Đừng so sánh số hit/suggestion mà không thống nhất mục tiêu tìm kiếm và query context.

## 9. Lọc kết quả theo trạng thái, category và quyền truy cập

Completion Suggester có thể dùng contexts nếu mapping được khai báo. Edge n-gram và search_as_you_type dùng query/filter thông thường.

Với hai chiến lược full-text:

```http
GET /catalog_suggest_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "headphones" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "head",
            "type": "bool_prefix",
            "fields": [
              "title.sayt",
              "title.sayt._2gram",
              "title.sayt._3gram"
            ]
          }
        }
      ]
    }
  }
}
```

Filter giúp giới hạn tập document và không đóng góp vào relevance score. Với Completion Suggester, contexts có thể phân loại suggestion theo category/geo, nhưng không thay thế authorization. Luôn kiểm tra tenant và quyền ở server-side; không tin context do client gửi như một ranh giới bảo mật.

## 10. Typo tolerance và synonym

Autocomplete prefix và sửa lỗi chính tả là hai yêu cầu khác nhau:

- Completion Suggester có fuzzy option chuyên dụng.
- Edge n-gram có thể phối hợp với fuzzy query trên field phù hợp, nhưng fuzzy expansion có thể tốn tài nguyên.
- bool_prefix của search_as_you_type không hỗ trợ fuzziness trực tiếp; có thể chạy thêm một nhánh fuzzy trên field text thông thường nếu sản phẩm cần.

Synonym cũng cần thiết kế riêng. Với edge n-gram, synonym filter ở index time có thể nhân số token và làm tăng index; synonym search-time thường dễ điều chỉnh hơn nếu analyzer và loại filter hỗ trợ đúng semantics. Với completion, có thể index nhiều input thay thế. Với search_as_you_type, có thể dùng analyzer phù hợp hoặc query bổ sung tùy phiên bản và yêu cầu.

Đừng thêm fuzzy và synonym cùng lúc mà không đo chất lượng. Hai cơ chế có thể mở rộng tập kết quả mạnh, làm suggestion kém chính xác và tăng độ trễ.

## 11. Relevance và trọng số

Ba chiến lược xếp hạng khác nhau:

| Chiến lược | Tín hiệu xếp hạng chính |
|---|---|
| Completion | Completion weight và scoring của suggester |
| Edge n-gram | BM25/relevance của query text, field boost và các clause |
| search_as_you_type | Relevance trên field gốc và shingle subfield; match theo cụm có thể được boost |

Với edge n-gram và search_as_you_type, có thể kết hợp function_score, rank_feature hoặc các field boost phù hợp để đưa popularity vào ranking. Với completion, weight là tín hiệu ưu tiên được gắn vào input; nếu cần tính toán ranking phức tạp theo từng request, cân nhắc search hits hoặc hậu xử lý ở ứng dụng.

Không nên chỉ tăng weight/popularity mà bỏ qua tính phù hợp của prefix. Một sản phẩm rất phổ biến nhưng không khớp truy vấn không nên đứng đầu suggestion.

## 12. Hiệu năng và dung lượng index

### 12.1. Completion Suggester

- Tối ưu cho truy vấn prefix và trả suggestion nhanh.
- Cấu trúc completion được giữ trong bộ nhớ để phục vụ truy vấn.
- Số lượng input, độ dài input và số shard ảnh hưởng footprint.
- Thêm nhiều input thay thế làm tăng kích thước completion structure.
- Context filtering có thêm dữ liệu và chi phí tương ứng.

### 12.2. Edge n-gram

- Mỗi token tạo nhiều prefix term.
- max_gram càng lớn, số term có thể càng nhiều.
- Index size, indexing throughput và merge cost có thể tăng.
- Query dùng inverted index và scoring text thông thường.
- Phù hợp khi cần kiểm soát analyzer và match prefix ở nhiều token.

### 12.3. search_as_you_type

- Elasticsearch tạo nhiều subfield/shingle và prefix support.
- Index size lớn hơn một field text đơn giản.
- Query thường kết hợp nhiều field nên cần giới hạn số field và boost hợp lý.
- Tiện dụng cho nhiều token mà không cần tự xây analyzer edge n-gram.

### 12.4. Cách benchmark

Chạy cùng tập dữ liệu, cùng prefix và cùng filter; đo:

- P50, P95 và P99 latency.
- Số suggestion/hits hữu ích trong top 5 hoặc top 10.
- Tỷ lệ gợi ý đúng trong top K.
- Index size và số term.
- Indexing throughput và merge time.
- Heap, CPU và số request đồng thời.

Benchmark cả prefix ngắn (wi), prefix trung bình (wireless no) và truy vấn dài nhiều token. Một chiến lược nhanh với prefix một token có thể không tốt nhất với truy vấn nhiều token.

## 13. Chọn chiến lược theo use case

| Nhu cầu sản phẩm | Lựa chọn khởi điểm | Lý do |
|---|---|---|
| Dropdown gợi ý cụm từ phổ biến khi gõ từ đầu | Completion Suggester | Có input và weight riêng, trả suggestion trực tiếp |
| Gõ từ bất kỳ trong tiêu đề và match prefix token đó | Edge n-gram | Prefix được index cho từng token |
| Search box nhập nhiều từ, ưu tiên cụm từ đúng thứ tự | search_as_you_type | Có shingle subfield và bool_prefix |
| Gợi ý theo category/geo context | Completion Suggester | Context suggester được hỗ trợ trực tiếp |
| Cần query DSL, filter, function_score và full-text ranking | Edge n-gram hoặc search_as_you_type | Trả search hits và kết hợp query linh hoạt |
| Cần typo tolerance prefix chuyên dụng | Completion fuzzy | Có fuzzy option riêng |
| Cần analyzer tùy chỉnh sâu | Edge n-gram | Kiểm soát tokenizer/filter |

Một ứng dụng có thể dùng kết hợp: Completion Suggester cho dropdown gợi ý nhanh, search_as_you_type cho trang kết quả khi người dùng nhấn Enter. Chỉ duy trì hai đường index nếu lợi ích UX đủ lớn so với chi phí lưu trữ và vận hành.

## 14. Các lỗi thường gặp

**Lỗi 1 — Dùng Completion Suggester nhưng mong prefix khớp token ở giữa.** Completion tìm từ đầu input; thêm input thay thế nếu cần hỗ trợ từ khác.

**Lỗi 2 — Dùng edge n-gram cả ở index và search analyzer.** Thường nên tạo n-gram lúc index và dùng analyzer bình thường khi search.

**Lỗi 3 — Đặt max_gram quá nhỏ.** Token truy vấn dài hơn max_gram có thể không khớp term đã index.

**Lỗi 4 — Tăng max_gram không kiểm soát.** Nhiều prefix term làm index lớn và tăng chi phí ingest/merge.

**Lỗi 5 — Quên max_ngram_diff.** Khoảng max_gram - min_gram có thể vượt setting cho phép của index/cluster.

**Lỗi 6 — Dùng text field thường để query prefix mà không phân tích analyzer.** Cần chọn field/subfield có semantics autocomplete.

**Lỗi 7 — Dùng search_as_you_type nhưng query sai subfield.** Query bool_prefix thường nên gồm field gốc cùng các shingle subfield được tạo.

**Lỗi 8 — Nghĩ bool_prefix tự sửa lỗi chính tả.** Fuzziness không được hỗ trợ trực tiếp bởi bool_prefix; cần chiến lược bổ sung.

**Lỗi 9 — Không lọc status/category.** Suggestion có thể trả sản phẩm inactive hoặc không thuộc ngữ cảnh.

**Lỗi 10 — Coi context suggester là cơ chế phân quyền.** Context lọc suggestion theo metadata, không thay thế security.

**Lỗi 11 — Chỉ xếp hạng theo popularity.** Gợi ý phổ biến nhưng không khớp prefix làm trải nghiệm kém.

**Lỗi 12 — Benchmark chỉ một prefix.** Cần đo nhiều độ dài, số token, tải đồng thời và chất lượng top K.

## 15. Tích hợp Java API Client và Spring Data Elasticsearch

Elasticsearch Java API Client có API riêng cho suggest request và query DSL. Completion Suggester được khai báo trong phần suggest của Search request; edge n-gram và search_as_you_type được truy vấn qua Query DSL.

Ví dụ cấu trúc truy vấn search_as_you_type bằng Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.List;

public class ProductAutocompleteService {
    private final ElasticsearchClient client;

    public ProductAutocompleteService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> suggest(String prefix)
            throws IOException {
        return client.search(s -> s
                .index("catalog_suggest_demo")
                .size(10)
                .query(q -> q.bool(b -> b
                        .filter(f -> f.term(t -> t
                                .field("status")
                                .value(FieldValue.of("active"))))
                        .must(m -> m.multiMatch(mm -> mm
                                .query(prefix)
                                .type(TextQueryType.BoolPrefix)
                                .operator(Operator.And)
                                .fields(List.of(
                                        "title.sayt",
                                        "title.sayt._2gram",
                                        "title.sayt._3gram"
                                )))))),
                ProductDocument.class);
    }
}
```

Đoạn code minh họa query full-text trả search hits. Completion Suggester dùng builder suggest riêng và kết quả cần đọc từ phần suggestions trong response. Tên builder có thể khác theo phiên bản Java API Client; hãy kiểm tra compile và response JSON trong đúng phiên bản dependency của dự án.

Với Spring Data Elasticsearch, có thể dùng NativeQuery hoặc ElasticsearchOperations để tạo query. Nên tách service autocomplete khỏi repository CRUD thông thường vì response suggestion và search hits có cấu trúc khác nhau.

### 15.1. DTO và API response

Một API dropdown có thể trả:

- text: nội dung gợi ý.
- productId: ID để mở trang sản phẩm.
- score hoặc weight: tín hiệu xếp hạng nếu cần hiển thị/debug.
- category: ngữ cảnh phân loại.

Không nên trả toàn bộ _source của sản phẩm nếu UI chỉ cần tiêu đề và ID. Hãy giới hạn dữ liệu response và kiểm tra quyền truy cập trước khi trả suggestion.

## 16. Quy trình kiểm thử autocomplete

Kiểm thử theo các nhóm:

1. Prefix ở đầu input: wire, wireless.
2. Prefix nhiều token: wireless noi.
3. Prefix token giữa/cuối: head, speaker.
4. Thứ tự từ thay đổi: noise wireless.
5. Prefix ngắn: wi, để đánh giá số lượng kết quả và nhiễu.
6. Token dài hơn max_gram.
7. Chữ hoa/chữ thường, dấu câu và ký tự đặc biệt.
8. Lỗi gõ: wirless.
9. Filter status/category/tenant.
10. Dữ liệu nhiều input synonym hoặc nhiều completion weight.

Đánh giá bằng bộ truy vấn thực tế đã ẩn danh. Ghi nhận top K có đúng ý định người dùng không, thay vì chỉ kiểm tra query có trả ít nhất một kết quả.

## 17. Bài tập thực hành

### Bài 1 — Completion prefix

Chạy Completion Suggester với wire, wireless và head. Quan sát khác biệt giữa input gốc và input thay thế.

**Kết quả mong đợi:** hiểu prefix được so khớp từ đầu completion input.

### Bài 2 — Completion weight

Thay đổi weight của p-001 và p-002, chạy lại cùng prefix.

**Kết quả mong đợi:** quan sát tác động của weight tới thứ tự suggestion.

### Bài 3 — Fuzzy completion

Chạy prefix wirless với và không có fuzzy. So sánh kết quả và latency.

**Kết quả mong đợi:** hiểu lợi ích và chi phí của typo tolerance.

### Bài 4 — Edge n-gram

Chạy match trên title.edge với wire, noi và head. So sánh token đầu và token ở giữa tiêu đề.

**Kết quả mong đợi:** thấy edge n-gram tạo prefix cho từng token.

### Bài 5 — max_gram

Thay đổi max_gram, index lại dữ liệu và thử token truy vấn dài hơn giới hạn.

**Kết quả mong đợi:** hiểu giới hạn prefix đã index và cách fallback.

### Bài 6 — search_as_you_type

Chạy multi_match bool_prefix với wireless noi, sau đó thử noise wireless. Thử operator and và or.

**Kết quả mong đợi:** hiểu match token, prefix cuối và tác động của operator.

### Bài 7 — So sánh relevance

Dùng cùng bộ query trên cả ba chiến lược. Ghi lại top 5 và đánh giá kết quả có đúng ý định hay không.

**Kết quả mong đợi:** chọn cơ chế theo chất lượng top K, không chỉ theo số kết quả.

### Bài 8 — Lọc theo category và trạng thái

Chỉ gợi ý sản phẩm active thuộc category được chọn. Thử query filter với full-text và context với completion.

**Kết quả mong đợi:** hiểu hai cách giới hạn ngữ cảnh và vai trò của authorization.

### Bài 9 — Tích hợp Java

Viết service autocomplete bằng Java API Client cho search_as_you_type; tạo endpoint riêng cho Completion Suggester.

**Kết quả mong đợi:** phân biệt response suggestions và hits, ánh xạ sang DTO phù hợp.

## 18. Câu hỏi tự kiểm tra

1. Completion Suggester phù hợp với kiểu trải nghiệm nào?
2. Edge n-gram tạo prefix ở thời điểm nào?
3. search_as_you_type tự tạo những subfield nào?
4. Vì sao Completion Suggester thường tìm từ đầu input?
5. Làm sao hỗ trợ prefix ở token giữa với Completion Suggester?
6. Vì sao edge n-gram cần index analyzer và search analyzer khác nhau?
7. min_gram và max_gram điều khiển điều gì?
8. max_ngram_diff có vai trò gì?
9. Điều gì xảy ra khi token truy vấn dài hơn max_gram?
10. Vì sao edge n-gram có thể tăng dung lượng index?
11. multi_match bool_prefix xử lý term cuối như thế nào?
12. Shingle subfield giúp relevance ra sao?
13. Vì sao bool_prefix không tự hỗ trợ fuzziness?
14. Completion weight khác popularity field thông thường thế nào?
15. Context suggester có thay thế authorization không?
16. Khi nào nên dùng Completion thay cho search_as_you_type?
17. Khi nào edge n-gram phù hợp hơn?
18. Nên đo những chỉ số nào khi benchmark autocomplete?
19. Vì sao cần kiểm thử prefix ngắn và token dài?
20. Vì sao API suggestion nên có DTO riêng?

## 19. Ghi nhớ

**Completion Suggester** tối ưu cho danh sách gợi ý bắt đầu bằng prefix, có input thay thế, weight, fuzzy và context. **Edge n-gram** tạo nhiều prefix term cho từng token lúc index, linh hoạt với token ở giữa nhưng làm tăng dung lượng và chi phí indexing. **search_as_you_type** tạo field gốc cùng shingle/prefix subfield và thường được truy vấn bằng multi_match kiểu bool_prefix, phù hợp tìm kiếm nhiều từ khi người dùng đang nhập.

Hãy chọn dựa trên hành vi gõ thực tế, yêu cầu thứ tự từ, typo tolerance, lọc ngữ cảnh, relevance và chi phí vận hành. Kiểm thử cùng một bộ prefix trên dữ liệu đại diện, đo top-K quality và latency, rồi mới quyết định có nên duy trì nhiều chiến lược autocomplete song song hay không.
