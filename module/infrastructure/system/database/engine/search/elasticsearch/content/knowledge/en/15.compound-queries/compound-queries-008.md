# Named queries và xác định điều kiện đã khớp

**Chương:** Truy vấn kết hợp  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Đặt tên cho các clause trong Query DSL bằng `_name`, đọc `matched_queries` trong từng search hit, phân biệt điều kiện đã khớp với điểm relevance, và dùng kết quả đó để giải thích vì sao document xuất hiện. Bài học tập trung vào bool query, filter, should, named query score, quy tắc đặt tên, REST API và tích hợp Java/Spring Data Elasticsearch.

## 1. Bài toán: tìm thấy document rồi, nhưng vì sao nó được trả về?

Một cổng kiến thức có thể tìm tài liệu theo nhiều điều kiện:

- Tiêu đề phải chứa `elasticsearch`.
- Trạng thái phải là `published`.
- Nội dung có thể nhắc đến `distributed search`.
- Danh mục có thể là `database` hoặc `search`.
- Tài liệu nội bộ phải bị loại khỏi kết quả.

Một bool query có thể kết hợp các điều kiện này. Nhưng khi ứng dụng nhận một hit, chỉ nhìn `_source` và `_score` chưa chắc biết được **clause nào trong query đã khớp**. Điều này quan trọng khi:

- Hiển thị lý do tài liệu xuất hiện, ví dụ “khớp tiêu đề” hoặc “có nhãn Search”.
- Điều tra vì sao một tài liệu không xuất hiện hoặc xếp hạng thấp.
- Đánh giá các nhánh `should` có đóng góp vào kết quả hay không.
- Ghi nhận tín hiệu phù hợp để tinh chỉnh ranking.
- Debug một query được tạo động từ nhiều rule nghiệp vụ.

Elasticsearch hỗ trợ **named query**: đặt tên cho một query clause bằng thuộc tính `_name`. Với mỗi hit, response có thể chứa `matched_queries` để liệt kê những query có tên đã khớp document đó.

Named query là cơ chế **nhận diện clause đã khớp**, không phải một kiểu query mới, không tự tạo filter, không thay thế bool logic và không tự giải thích đầy đủ cách BM25 tính điểm.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Gắn `_name` vào query clause trong Query DSL.
- Đọc `matched_queries` trên từng hit và ánh xạ tên sang lý do hiển thị.
- Phân biệt điều kiện bắt buộc `must`, điều kiện lọc `filter`, nhánh tùy chọn `should` và điều kiện loại trừ `must_not`.
- Hiểu tại sao một named query có thể khớp nhưng không đóng góp điểm vào `_score`.
- Dùng `include_named_queries_score` khi thực sự cần xem điểm từng named query.
- Tránh trùng tên, tên không ổn định và việc dùng kết quả matched query làm cơ chế phân quyền.
- Kết hợp named query với `_explain`, `profile`, analyzer và các query lồng nhau.
- Thiết kế advanced search trong REST API và Java/Spring Data Elasticsearch.

## 2. Named query là gì?

Một query clause có thể được đặt tên bằng `_name`:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "elasticsearch",
        "_name": "title_contains_elasticsearch"
      }
    }
  }
}
~~~

Nếu document khớp clause trên, search hit có thể chứa:

~~~json
{
  "_id": "article-1",
  "_source": {
    "title": "Elasticsearch for Java"
  },
  "matched_queries": [
    "title_contains_elasticsearch"
  ]
}
~~~

Response được rút gọn để minh họa. Elasticsearch chỉ trả `matched_queries` khi hit khớp một hoặc nhiều named query. Nếu không có named query nào khớp, trường này có thể vắng mặt hoặc là danh sách rỗng tùy response/version/context.

### 2.1. Tên query không thay đổi điều kiện truy vấn

Hai query dưới đây có cùng điều kiện match:

~~~json
{
  "match": {
    "title": {
      "query": "elasticsearch"
    }
  }
}
~~~

~~~json
{
  "match": {
    "title": {
      "query": "elasticsearch",
      "_name": "title_match"
    }
  }
}
~~~

Thêm `_name` không tự:

- Biến một query thành `must`, `filter` hay `should`.
- Làm query trở nên bắt buộc hoặc tùy chọn.
- Thay đổi analyzer hoặc mapping.
- Tăng/giảm boost của clause.
- Tạo quyền truy cập hoặc loại document.

Nó gắn một nhãn vào query để có thể nhận diện clause trong kết quả. Điều kiện match và điểm số vẫn phụ thuộc loại query, vị trí trong bool tree, mapping và dữ liệu.

### 2.2. Có thể đặt tên ở nhiều cấp

Có thể đặt `_name` cho một query con và cho cả query kết hợp:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "_name": "article_search_rule",
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_filter"
            }
          }
        }
      ]
    }
  }
}
~~~

Khi query bool và các clause con đều khớp, hit có thể có tên của query cha và query con trong `matched_queries`. Đây là cách đặt nhãn cho cả một rule tổng hợp lẫn từng tín hiệu thành phần. Nên thử trực tiếp trên phiên bản Elasticsearch đang sử dụng và đặt tên duy nhất cho từng query.

## 3. Named queries trong bool query

Bool query có bốn nhóm clause:

| Clause | Ngữ nghĩa | Đóng góp vào `_score`? |
|---|---|---|
| `must` | Phải khớp | Có, theo scoring của query con |
| `filter` | Phải khớp | Không; filter context không tính điểm |
| `should` | Nhánh tùy chọn hoặc điều kiện cần thêm tùy `minimum_should_match` | Có, nếu query con thuộc scoring context |
| `must_not` | Không được khớp | Không; dùng để loại document |

Có thể đặt `_name` ở bất kỳ query clause nào trong cây Query DSL phù hợp. Tên xuất hiện trong `matched_queries` cho biết query có tên đã match document trong quá trình đánh giá.

### 3.1. Named query trong `must`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "required_title_match"
            }
          }
        }
      ]
    }
  }
}
~~~

Document chỉ được trả về nếu query title khớp. Vì clause nằm trong scoring context `must`, điểm của query con có thể góp vào `_score`.

### 3.2. Named query trong `filter`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ]
    }
  }
}
~~~

Hit phải thỏa `status=published`. Nếu named filter khớp, `published_only` có thể xuất hiện trong `matched_queries`, nhưng filter **không cộng điểm relevance** vào `_score`.

Đây là một use case hữu ích: ứng dụng có thể biết document thỏa rule `published_only` mà không làm trạng thái xuất bản ảnh hưởng ranking.

### 3.3. Named query trong `should`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_distributed_search",
              "boost": 2
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "database",
              "_name": "category_database",
              "boost": 1.5
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Vì query bool có `must`, `should` mặc định không bắt buộc phải khớp. Ta ghi rõ `minimum_should_match: 0` để thể hiện chủ ý: title là điều kiện bắt buộc; body/category là tín hiệu bổ sung.

Nếu document khớp body hoặc category, tên tương ứng xuất hiện trong `matched_queries`. Các nhánh `should` trong scoring context có thể đóng góp vào `_score`.

### 3.4. Named query trong `must_not`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "elasticsearch"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "visibility": {
              "value": "internal",
              "_name": "exclude_internal"
            }
          }
        }
      ]
    }
  }
}
~~~

Clause `must_not` loại document có `visibility=internal`. Đây là điều kiện phủ định, không phải tín hiệu tích cực để giải thích vì sao một hit được trả về. Document đã khớp điều kiện loại trừ sẽ không xuất hiện trong kết quả bình thường; do đó không thể dựa vào `matched_queries` của các hit còn lại để biết mọi document đã bị loại bởi rule nào.

Nếu cần thống kê số document bị loại bởi một rule, hãy xây một truy vấn kiểm tra riêng hoặc một quy trình đánh giá/aggregation phù hợp; không cố suy ra từ danh sách hit sau khi đã loại.

## 4. Default `minimum_should_match` và ý nghĩa của tên query

Một điểm dễ gây nhầm lẫn là `should` có thể là điều kiện bắt buộc hoặc chỉ là tín hiệu tăng điểm tùy cấu trúc bool:

| Cấu trúc bool | Giá trị mặc định của `minimum_should_match` |
|---|---:|
| Chỉ có `should`, không có `must` hoặc `filter` | 1 |
| Có `must` hoặc `filter` cùng `should` | 0 |

Ví dụ chỉ có `should`:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_signal"
            }
          }
        },
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        }
      ]
    }
  }
}
~~~

Ở đây tối thiểu một nhánh `should` phải khớp theo mặc định. Nếu thêm `filter` hoặc `must`, mặc định thay đổi thành 0. Vì vậy khi viết query production, nên khai báo `minimum_should_match` rõ ràng nếu ý định nghiệp vụ phụ thuộc nó.

**Named query không thay đổi quy tắc này.** Đặt tên cho một `should` không làm nó trở thành bắt buộc; đặt tên cho một `filter` không làm filter đóng góp score.

## 5. Đọc `matched_queries` trong search response

### 5.1. Mặc định: danh sách tên query khớp

Với một truy vấn có nhiều named clause:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "search",
              "_name": "search_category"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Một hit có thể chứa:

~~~json
{
  "_id": "article-1",
  "_source": {
    "title": "Elasticsearch for Java",
    "status": "published",
    "category": "search"
  },
  "matched_queries": [
    "title_required",
    "published_only",
    "body_signal",
    "search_category"
  ]
}
~~~

Danh sách trên là response minh họa. Document phải thực sự khớp từng clause mới có tên tương ứng; kết quả cụ thể phụ thuộc dữ liệu lab.

Ứng dụng có thể ánh xạ các tên sang nội dung hiển thị:

| Tên kỹ thuật | Lý do thân thiện với người dùng |
|---|---|
| `title_required` | Khớp tiêu đề |
| `published_only` | Đang được xuất bản |
| `body_signal` | Nội dung có nhắc đến chủ đề |
| `search_category` | Thuộc danh mục tìm kiếm |

Tên kỹ thuật nên ổn định, dễ đọc trong log và có thể được ứng dụng ánh xạ sang thông điệp đa ngôn ngữ.

### 5.2. Lấy score của từng named query

Có thể yêu cầu Elasticsearch trả score của từng named query bằng tham số search:

~~~http
GET /articles-named-lab/_search?include_named_queries_score=true
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_filter"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Khi bật `include_named_queries_score=true`, `matched_queries` được trả dưới dạng object ánh xạ tên query sang score, thay vì chỉ là danh sách tên:

~~~json
{
  "matched_queries": {
    "title_match": 1.23,
    "published_filter": 0.0,
    "body_match": 0.74
  }
}
~~~

Các con số chỉ minh họa cấu trúc; score thực tế phụ thuộc corpus, shard, similarity, analyzer, query và dữ liệu. Named query trong filter context có thể có score bằng 0 vì filter không tính điểm.

### 5.3. Score của named query không nhất thiết là phần đóng góp vào `_score`

Đây là một điểm quan trọng khi xây giao diện giải thích:

- `_score` là điểm của toàn bộ query theo ngữ cảnh thực thi.
- Score gắn với từng named query là điểm khi đánh giá query con trên document.
- Query nằm trong `filter` không đóng góp vào `_score`, dù tên của nó có thể xuất hiện như một điều kiện đã khớp.
- Query con có thể được đánh giá lại để tạo named-query score; score trả về không nhất thiết là phần cộng trực tiếp vào tổng score cuối cùng.
- Các query nằm trong context phủ định không nên được diễn giải như tín hiệu relevance tích cực.

Do đó không cộng thủ công các giá trị `matched_queries` để tái tạo `_score`, và không dùng chúng như bằng chứng duy nhất giải thích thứ hạng.

### 5.4. Chi phí của `include_named_queries_score`

Để tính score từng named query, Elasticsearch có thể phải thực thi lại các query có tên trên từng hit. Điều này có thể tốn chi phí đáng kể nếu:

- Có nhiều named query.
- Query con chứa wildcard, fuzzy, regex hoặc nested logic đắt.
- Search trả nhiều hit.
- Nhiều request đồng thời đều bật tham số này.

Chỉ bật khi thực sự cần điểm của từng clause. Nếu UI chỉ cần lý do khớp, danh sách tên mặc định thường đủ nhẹ và đơn giản hơn.

## 6. Quy tắc đặt tên query

Tên query trở thành một phần hợp đồng giữa query builder, search response, log và UI. Hãy xem chúng như ID của rule.

### 6.1. Tên duy nhất trong một query tree

Mỗi named query trong một request nên có tên duy nhất. Dùng tên trùng lặp có thể dẫn đến kết quả `matched_queries` không rõ ràng hoặc ghi đè/khó phân biệt khi tổng hợp. Không đặt hai clause độc lập cùng tên chỉ vì chúng có cùng thông điệp hiển thị.

Không nên:

~~~json
{
  "bool": {
    "should": [
      {
        "match": {
          "title": {
            "query": "java",
            "_name": "matched"
          }
        }
      },
      {
        "match": {
          "body": {
            "query": "java",
            "_name": "matched"
          }
        }
      }
    ]
  }
}
~~~

Nên:

~~~json
{
  "bool": {
    "should": [
      {
        "match": {
          "title": {
            "query": "java",
            "_name": "title_java_match"
          }
        }
      },
      {
        "match": {
          "body": {
            "query": "java",
            "_name": "body_java_match"
          }
        }
      }
    ]
  }
}
~~~

### 6.2. Dùng tên ổn định, không gắn dữ liệu người dùng

Gợi ý:

- `title_contains_query`
- `body_contains_query`
- `category_is_database`
- `published_status_filter`
- `boost_recent_document`
- `tag_match_java`

Tránh đưa email, tên người dùng, token, tenant secret hoặc nội dung tìm kiếm thô vào `_name`. Tên có thể xuất hiện trong response, log hoặc trace; dùng ID rule không nhạy cảm.

### 6.3. Đặt tên theo ý nghĩa hay theo vị trí?

Tên theo ý nghĩa thường hữu ích hơn:

| Tên kém | Tên rõ nghĩa |
|---|---|
| `q1` | `title_match` |
| `filter2` | `published_only` |
| `rule_a` | `category_database` |
| `should_3` | `body_topic_signal` |

Không nhúng số thứ tự sinh động vào tên nếu nó khiến UI không thể ánh xạ ổn định. Nếu query builder tạo nhiều rule cùng loại, có thể dùng ID rule đã được quản lý ở cấu hình ứng dụng.

## 7. Named queries trong các cấu trúc query khác

### 7.1. Named query với `constant_score`

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": {
            "value": "database",
            "_name": "database_category"
          }
        }
      },
      "boost": 1.0,
      "_name": "database_constant_rule"
    }
  }
}
~~~

`constant_score` cho các document khớp cùng một điểm cố định. Named query ở filter con nhận diện điều kiện category; tên ở query cha nhận diện toàn bộ rule constant-score. Không nhầm điểm cố định của query cha với score của filter con.

### 7.2. Named query trong `function_score`

Có thể đặt tên cho query con của `function_score` để nhận diện tập document thỏa query nền. Các function scoring có cấu hình riêng và không phải mọi function đều là một query clause có thể đặt tên theo cách giống `match`.

Ví dụ:

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": {
            "query": "elasticsearch",
            "_name": "title_match"
          }
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "database"
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "multiply"
    }
  }
}
~~~

Trong ví dụ này `title_match` nhận diện query nền. Function filter có thể ảnh hưởng score thông qua weight nhưng không tự động trở thành named query; nếu cần giải thích riêng rule scoring, hãy đặt tên cho query clause tương ứng khi cấu trúc hỗ trợ và kiểm tra response thực tế. `_explain` vẫn là công cụ phù hợp hơn để hiểu chi tiết cách function score kết hợp.

### 7.3. Nested query

Với field mapping `nested`, query cần đặt trong `nested` query:

~~~http
GET /orders-named-lab/_search
{
  "query": {
    "nested": {
      "path": "items",
      "_name": "order_has_matching_item",
      "query": {
        "bool": {
          "must": [
            {
              "term": {
                "items.sku": {
                  "value": "SKU-001",
                  "_name": "item_sku_001"
                }
              }
            },
            {
              "range": {
                "items.quantity": {
                  "gte": 2,
                  "_name": "item_quantity_at_least_two"
                }
              }
            }
          ]
        }
      },
      "inner_hits": {}
    }
  }
}
~~~

Query trên yêu cầu một nested item vừa có SKU phù hợp vừa có quantity từ 2 trở lên, vì hai điều kiện nằm trong cùng nested context. `_name` ở nested query và query con giúp nhận diện rule và điều kiện. `inner_hits` là cơ chế trả các nested object khớp; nó khác với `matched_queries`.

Chỉ dùng ví dụ khi index có mapping `items` kiểu `nested`. Nếu `items` chỉ là object thông thường, semantics có thể khác và query cần được thiết kế theo mapping thực tế.

### 7.4. Named query không thay thế `inner_hits`

Hai tính năng trả lời hai câu hỏi khác nhau:

| Tính năng | Câu hỏi |
|---|---|
| `matched_queries` | Những query clause có tên nào đã khớp document? |
| `inner_hits` | Những nested/child document cụ thể nào khớp query? |

Nếu UI cần hiển thị sản phẩm con, dòng đơn hàng hoặc comment cụ thể khớp, `matched_queries` không đủ; cần `inner_hits` hoặc một truy vấn phù hợp khác.

## 8. Named query để giải thích kết quả tìm kiếm

Một mô hình ứng dụng thường dùng:

~~~mermaid
flowchart LR
    A["Query builder"] --> B["Bool Query + named clauses"]
    B --> C["Elasticsearch"]
    C --> D["Search hits"]
    D --> E["matched_queries"]
    E --> F["Rule ID mapping"]
    F --> G["Lý do hiển thị trong UI"]
    D --> H["_score"]
    H --> I["Thứ tự relevance"]
~~~

Ví dụ ánh xạ:

~~~json
{
  "title_match": "Khớp tiêu đề",
  "body_match": "Khớp nội dung",
  "published_only": "Đang xuất bản",
  "category_database": "Thuộc chủ đề cơ sở dữ liệu"
}
~~~

Object trên là cấu hình ứng dụng minh họa. Elasticsearch chỉ trả tên kỹ thuật; ứng dụng chịu trách nhiệm chuyển tên sang nội dung, ngôn ngữ và biểu tượng phù hợp.

### 8.1. Không hiển thị mọi matched query như nhau

Một hit có thể khớp nhiều clause:

- Điều kiện bắt buộc: document được phép xuất hiện trong tập kết quả.
- Filter: document đáp ứng điều kiện nghiệp vụ.
- Should: document có thêm tín hiệu phù hợp.
- Query cha: một nhóm điều kiện tổng hợp đã khớp.

UI có thể chia lý do thành:

1. **Điều kiện lọc:** trạng thái, danh mục, thời gian.
2. **Tín hiệu relevance:** tiêu đề, nội dung, tag.
3. **Rule tổng hợp:** ví dụ khớp nhóm chủ đề.

Không nên hiển thị `published_only` như một lý do document "liên quan hơn" nếu đó chỉ là filter.

### 8.2. Named query không phải lời giải thích tự nhiên

`matched_queries` không tự tạo câu văn kiểu “Tài liệu này phù hợp vì ...”. Nó chỉ trả tên query. Nếu muốn giải thích:

- Định nghĩa metadata cho từng rule trong ứng dụng.
- Ánh xạ tên sang thông điệp có thể dịch.
- Chỉ hiển thị lý do phù hợp với loại clause.
- Không suy diễn nội dung không được query chứng minh.
- Khi cần giải thích score chi tiết, dùng `_explain` trên một document cụ thể.

### 8.3. Không dùng named query làm cơ chế authorization

Tên query xuất hiện trong `matched_queries` không phải chứng nhận quyền. Một filter ACL có thể được gắn tên để debug, nhưng quyền truy cập phải được áp dụng từ server dựa trên danh tính đã xác thực và chính sách. Không để client tự gửi hoặc loại bỏ clause phân quyền.

## 9. Named query và các công cụ chẩn đoán relevance

### 9.1. Named query trả lời “clause nào khớp?”

Đây là cách nhanh để quan sát tín hiệu nào trong một query tree đã khớp từng hit. Nó phù hợp với:

- Rule-based explanation.
- Kiểm tra nhánh `should`.
- Kiểm thử query builder.
- Phân tích dữ liệu search response ở tầng ứng dụng.

### 9.2. `_explain` trả lời “vì sao document có score này?”

~~~http
GET /articles-named-lab/_explain/article-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ]
    }
  }
}
~~~

`_explain` trả cấu trúc giải thích việc document match và cách tính score theo query. Nó có chi phí cao hơn một search thông thường và thường dùng để điều tra một vài document cụ thể.

### 9.3. `profile` trả thông tin thực thi query

~~~http
GET /articles-named-lab/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match"
            }
          }
        }
      ],
      "should": [
        {
          "wildcard": {
            "title.raw": {
              "value": "elastic*",
              "_name": "title_prefix_signal"
            }
          }
        }
      ]
    }
  }
}
~~~

Profile giúp điều tra chi phí các phần query trên shard; nó không phải công cụ giải thích nghiệp vụ thân thiện với người dùng. Bật profile có overhead, nên không dùng cho mọi request production.

### 9.4. So sánh nhanh

| Công cụ | Kết quả chính | Mục tiêu |
|---|---|---|
| `matched_queries` | Tên các query đã khớp | Giải thích rule/clause |
| `include_named_queries_score` | Tên và score từng named query | So sánh tín hiệu query con |
| `_explain` | Cây tính score cho một document | Điều tra relevance của hit cụ thể |
| `profile: true` | Thời gian thực thi từng phần query trên shard | Tối ưu hiệu năng |
| `_analyze` | Token stream của analyzer | Điều tra tokenization |

Không dùng một công cụ thay cho tất cả. Chọn theo câu hỏi cần trả lời.

## 10. Tác động hiệu năng và các lưu ý vận hành

### 10.1. Chỉ đặt tên không đồng nghĩa query đắt hơn đáng kể

Thuộc tính `_name` là nhãn metadata trên query clause; bản thân việc đặt tên không thay thế cấu trúc query hoặc thêm một phép tìm kiếm nghiệp vụ độc lập. Tuy nhiên, nếu có quá nhiều named clause, response `matched_queries` lớn hơn và query tree phức tạp hơn.

Chi phí đáng chú ý nhất là khi bật `include_named_queries_score=true`: Elasticsearch có thể đánh giá lại các named query cho từng hit để thu thập score riêng. Với nhiều query đắt và nhiều hit, chi phí có thể tăng đáng kể.

### 10.2. Giới hạn số named query

Không có một con số tối ưu chung cho mọi ứng dụng. Hãy:

- Chỉ đặt tên cho các clause cần quan sát hoặc giải thích.
- Tránh gắn tên cho hàng trăm clause sinh tự động nếu UI không sử dụng.
- Giới hạn `size` của search response khi cần matched query details.
- Chỉ bật named-query score trên endpoint/debug session cần thiết.
- Đo latency và payload trước/sau khi bật.

### 10.3. Không dùng tên query động chứa input

Tránh:

~~~text
{
  "_name": "search_" + "raw_user_input"
}
~~~

Đây là pseudo-code không hợp lệ trong JSON. Tên query nên là ID rule do server định nghĩa, không nối chuỗi input tùy ý. Điều này giúp tránh lộ dữ liệu cá nhân trong response/log và tránh tên không ổn định.

### 10.4. Tránh dùng matched queries để suy ra query không khớp

Nếu một document không xuất hiện trong hits, không có `matched_queries` để giải thích các điều kiện đã khớp. Search response chỉ chứa những hit được trả về. Muốn phân tích document không được trả:

- Dùng `_explain` trên ID document nếu biết ID.
- Chạy truy vấn riêng cho điều kiện đang điều tra.
- Kiểm tra filter, mapping, analyzer và quyền.
- Xem query có loại document ở `must_not` hay không.

## 11. Lab thực hành: giải thích kết quả bằng named queries

**Môi trường:** Elasticsearch development/staging có quyền tạo index và search. Dùng Kibana Dev Tools hoặc REST client. Không sử dụng tên index lab này cho dữ liệu production.

### Bước 1 — Tạo index

~~~http
PUT /articles-named-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "analyzer": {
        "article_text": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": { "type": "text", "analyzer": "article_text" },
      "body": { "type": "text", "analyzer": "article_text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "visibility": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Bước 2 — Nạp document

~~~http
POST /articles-named-lab/_bulk
{"index":{"_id":"article-1"}}
{"title":"Elasticsearch for Java","body":"Build distributed search systems with Lucene and Java.","category":"search","status":"published","visibility":"public","tags":["java","elasticsearch"],"published_at":"2026-11-10T10:00:00Z"}
{"index":{"_id":"article-2"}}
{"title":"Spring Data Elasticsearch","body":"Integrate Spring Boot applications with search repositories.","category":"java","status":"published","visibility":"public","tags":["spring","java","elasticsearch"],"published_at":"2026-11-11T10:00:00Z"}
{"index":{"_id":"article-3"}}
{"title":"Elasticsearch Security","body":"Secure internal clusters and restrict access to sensitive data.","category":"security","status":"published","visibility":"internal","tags":["elasticsearch","security"],"published_at":"2026-11-12T10:00:00Z"}
{"index":{"_id":"article-4"}}
{"title":"Lucene Fundamentals","body":"Understand indexing, distributed search and scoring.","category":"search","status":"published","visibility":"public","tags":["lucene","search"],"published_at":"2026-11-13T10:00:00Z"}
~~~

Kiểm tra Bulk response, `errors` và từng item. Sau đó:

~~~http
POST /articles-named-lab/_refresh
GET /articles-named-lab/_count
~~~

Kỳ vọng bốn document nếu tất cả item thành công.

### Bước 3 — Tìm title bắt buộc, filter published và hai tín hiệu bổ sung

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "visibility": {
              "value": "internal",
              "_name": "exclude_internal"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "operator": "and",
              "_name": "body_distributed_search"
            }
          }
        },
        {
          "term": {
            "category": {
              "value": "search",
              "_name": "category_search"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

Kỳ vọng document article-1 và article-2 được trả về vì title chứa Elasticsearch, trạng thái published và visibility không phải internal. Article-1 khớp thêm body (cả hai term distributed và search) cùng category; article-2 chỉ khớp điều kiện title và published.

Article-3 có title match và status published nhưng bị loại bởi visibility internal. Article-4 không khớp điều kiện title bắt buộc.

Quan sát `matched_queries` của từng hit:

- `title_required`: phải xuất hiện ở hit thỏa điều kiện title.
- `published_only`: xuất hiện nếu filter status khớp.
- `body_distributed_search`: chỉ xuất hiện nếu body match.
- `category_search`: chỉ xuất hiện nếu category là search.
- `exclude_internal`: document có visibility internal bị loại, nên tên này không xuất hiện trên các hit được trả về.

Không mong đợi tên của clause must_not xuất hiện như lý do tích cực của hit. Điều kiện đó được dùng để loại document.

### Bước 4 — Yêu cầu score của từng named query

~~~http
GET /articles-named-lab/_search?include_named_queries_score=true
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_required"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "published_only"
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_signal"
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

So sánh `matched_queries` khi bật/tắt tham số. Kiểm tra filter score bằng 0 và giải thích vì sao nó không làm tăng `_score`.

### Bước 5 — Thử thay đổi `minimum_should_match`

Chạy lại query ở bước 3 nhưng đặt:

~~~json
"minimum_should_match": 1
~~~

Khi đó ngoài title và published, document phải khớp ít nhất một trong hai nhánh body/category. So sánh số hit và `matched_queries`. Đây là minh họa rằng named query chỉ cho biết clause nào khớp; `minimum_should_match` mới quyết định bao nhiêu nhánh should là bắt buộc.

### Bước 6 — Thử đặt tên query cha và query con

~~~http
GET /articles-named-lab/_search
{
  "query": {
    "bool": {
      "_name": "published_elasticsearch_rule",
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_elasticsearch"
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": {
              "value": "published",
              "_name": "status_published"
            }
          }
        }
      ]
    }
  }
}
~~~

Quan sát xem hit có cả tên rule cha và tên clause con. Đây là cách tạo mức giải thích tổng hợp và chi tiết.

### Bước 7 — Dùng Explain cho một document

~~~http
GET /articles-named-lab/_explain/article-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "elasticsearch",
              "_name": "title_match",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "match": {
            "body": {
              "query": "distributed search",
              "_name": "body_match"
            }
          }
        }
      ]
    }
  }
}
~~~

So sánh thông tin Explain với `matched_queries`: một bên cho biết clause có tên nào khớp, một bên giải thích quá trình tính score của document.

### Bước 8 — Dọn index lab

~~~http
DELETE /articles-named-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển sau khi xác nhận không có dữ liệu cần giữ.

## 12. Tích hợp Java và Spring Data Elasticsearch

### 12.1. Tạo query có tên bằng Java API Client

Với Elasticsearch Java API Client, các query builder thường có thuộc tính `queryName` tương ứng với `_name` trong JSON DSL. Ví dụ cấu trúc:

~~~java
// PSEUDOCODE: minh họa cấu trúc, kiểm tra generated API theo version đang dùng.
Query titleQuery = MatchQuery.of(m -> m
    .field("title")
    .query("elasticsearch")
    .queryName("title_required")
)._toQuery();

Query statusQuery = TermQuery.of(t -> t
    .field("status")
    .value("published")
    .queryName("published_only")
)._toQuery();

SearchRequest request = SearchRequest.of(s -> s
    .index("articles-named-lab")
    .query(q -> q
        .bool(b -> b
            .must(titleQuery)
            .filter(statusQuery)
        )
    )
);
~~~

Đoạn code là pseudocode minh họa. Tên builder, cách gọi `_toQuery()`, generic type và overload có thể thay đổi theo phiên bản Java API Client. Cần đối chiếu dependency đang dùng và xác nhận JSON được serialize có trường `_name`.

### 12.2. Đọc `matched_queries` từ search hit

Trong response REST, mỗi hit chứa `matched_queries`. Ứng dụng có thể chuyển nó thành tập ID rule:

~~~java
// PSEUDOCODE: kiểu response tùy phiên bản Java API Client.
for (SearchHit<ArticleDocument> hit : response.hits().hits()) {
    Set<String> matchedRuleIds = extractMatchedQueryNames(hit);
    List<String> explanations = matchedRuleIds.stream()
        .map(ruleCatalog::getDisplayText)
        .filter(Objects::nonNull)
        .toList();

    renderArticle(hit.source(), hit.score(), explanations);
}
~~~

`extractMatchedQueryNames` và `ruleCatalog` là logic ứng dụng, không phải API có sẵn. Với client/version cụ thể, kiểm tra cách thư viện expose `matched_queries`; nếu abstraction không cung cấp field này, có thể dùng response JSON/raw transport phù hợp.

### 12.3. Spring Data Elasticsearch

Spring Data cung cấp repository, `ElasticsearchOperations` và `NativeQuery` để xây Query DSL. Với named query, có thể tạo query bằng builder của Elasticsearch Java API Client hoặc dùng JSON query template nếu phiên bản Spring Data hỗ trợ cấu trúc đó.

Ví dụ JSON DSL trong một query template:

~~~json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": {
            "query": "elasticsearch",
            "_name": "title_required"
          }
        }
      }
    ],
    "filter": [
      {
        "term": {
          "status": {
            "value": "published",
            "_name": "published_only"
          }
        }
      }
    ]
  }
}
~~~

Đây là phần query object để truyền vào cơ chế query tương ứng; nó không phải file cấu hình độc lập. Cần kiểm tra phiên bản Spring Data Elasticsearch/Java API Client và cách response hit expose `matched_queries`. Repository abstraction không tự tạo nội dung giải thích cho UI.

### 12.4. Thiết kế rule catalog

Ứng dụng có thể quản lý:

~~~json
{
  "title_required": {
    "labelKey": "search.reason.title",
    "kind": "RELEVANCE"
  },
  "published_only": {
    "labelKey": "search.reason.published",
    "kind": "FILTER"
  },
  "category_search": {
    "labelKey": "search.reason.category",
    "kind": "FILTER"
  },
  "body_signal": {
    "labelKey": "search.reason.body",
    "kind": "RELEVANCE"
  }
}
~~~

Đây là metadata do ứng dụng quản lý. Có thể dịch `labelKey` theo locale và phân biệt loại filter/relevance để không trình bày sai ý nghĩa. Không gửi toàn bộ rule catalog cho client nếu có thông tin nội bộ.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy `matched_queries` | Document không khớp named clause hoặc query chưa có `_name` | Kiểm tra query JSON và dữ liệu |
| Chỉ thấy tên query cha | Clause con không khớp hoặc tên chưa được đặt ở con | Kiểm tra từng nhánh và analyzer |
| Filter xuất hiện nhưng score bằng 0 | Filter context không tính điểm | Đây là hành vi đúng; không xem là lỗi |
| `should` có tên nhưng document vẫn không bắt buộc khớp các nhánh khác | `minimum_should_match` mặc định là 0 khi có must/filter | Khai báo ngưỡng rõ ràng |
| Hai clause cùng tên khó phân biệt | Named query name bị trùng | Dùng tên duy nhất |
| `include_named_queries_score` làm query chậm | Elasticsearch phải tính score của named clause trên hit | Chỉ bật khi cần, giảm số named clause/hit |
| UI nói “relevance cao” vì filter khớp | Nhầm filter match với score contribution | Phân loại tên rule theo FILTER/RELEVANCE |
| Không giải thích được document bị loại | `matched_queries` chỉ có trong hits được trả về | Dùng query riêng hoặc `_explain` theo ID |
| Dùng named query làm authorization | Tên query không phải cơ chế quyền | Áp dụng ACL/tenant filter ở server và kiểm thử quyền |
| Mong thấy nested object từ `matched_queries` | Named query chỉ nêu clause; không trả nested hit | Dùng `inner_hits` |
| Không đọc được tên query trong Java hit | Abstraction/client version không expose field | Kiểm tra raw response và API đúng version |

## 14. Câu hỏi tự kiểm tra

1. Named query được khai báo bằng thuộc tính nào trong Query DSL?
2. `matched_queries` nằm ở cấp nào của search response?
3. Thêm `_name` có làm thay đổi điều kiện match hoặc điểm relevance không?
4. Phân biệt named query trong `must`, `filter` và `should`.
5. Khi bool có `must` và `should`, `minimum_should_match` mặc định là bao nhiêu?
6. Tại sao filter có thể xuất hiện trong `matched_queries` nhưng score là 0?
7. `include_named_queries_score=true` thay đổi cấu trúc `matched_queries` như thế nào?
8. Vì sao score của named query không nhất thiết bằng phần đóng góp vào tổng `_score`?
9. Tại sao tên query nên duy nhất và ổn định?
10. Nếu một document bị loại bởi `must_not`, vì sao danh sách hit còn lại không giải thích đầy đủ điều kiện loại?
11. Named query khác `inner_hits` như thế nào?
12. Khi nào cần dùng `_explain` thay vì chỉ đọc `matched_queries`?
13. Vì sao không được dùng matched query name làm cơ chế phân quyền?
14. Ứng dụng nên ánh xạ tên rule sang thông điệp UI ở tầng nào?

### Bài tập tình huống

Một cổng tìm kiếm tài liệu có ba nhóm rule: điều kiện truy cập (tenant, ACL, trạng thái xuất bản), tín hiệu relevance (title, body, tags) và tín hiệu bổ sung (độ mới, danh mục ưu tiên). Người dùng muốn thấy tối đa ba lý do ngắn gọn bên dưới mỗi kết quả.

Hãy thiết kế:

1. Một bool query có named clauses duy nhất cho từng rule.
2. Cách tách filter bảo mật khỏi scoring query.
3. Cấu hình `minimum_should_match` rõ ràng cho các nhánh relevance.
4. Quy tắc ánh xạ `matched_queries` sang nhãn UI và cách ưu tiên tối đa ba lý do.
5. Cách xử lý khi hit không có tên query hoặc chỉ khớp filter.
6. Thử nghiệm `include_named_queries_score` để đánh giá chi phí.
7. Quy trình điều tra khi document không xuất hiện bằng `_explain`, query riêng và kiểm tra ACL.

Giải thích vì sao `matched_queries` chỉ là dấu hiệu clause đã khớp, không phải lời giải thích đầy đủ về relevance hoặc bằng chứng quyền truy cập.

## 15. Tài liệu tham khảo

- [Named queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-named-queries) — thuộc tính `_name`, `matched_queries` và `include_named_queries_score`.
- [Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — must/filter/should/must_not và `minimum_should_match`.
- [Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query) — full-text query và analyzer.
- [Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query) — đối chiếu term chính xác.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain) — giải thích điểm của một document.
- [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — phân tích chi phí thực thi query.
- [Inner hits](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/inner-hits) — lấy các nested/child hit cụ thể.

**Tiêu chí hoàn thành:** Người học tự gắn tên cho query clause, đọc `matched_queries`, phân biệt named query match với scoring và filter semantics, thiết kế tên duy nhất, xây được REST lab và tích hợp response vào Java/Spring Data Elasticsearch. Hệ thống chỉ nên hiển thị lý do tìm thấy khi ứng dụng ánh xạ đúng rule và không nhầm thông tin match với quyền truy cập hoặc giải thích đầy đủ của BM25.
