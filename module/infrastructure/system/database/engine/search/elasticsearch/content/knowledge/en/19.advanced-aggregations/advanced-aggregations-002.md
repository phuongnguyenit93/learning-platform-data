# Nested và Reverse Nested aggregation

Khi document chứa một mảng object có quan hệ giữa các thuộc tính trong cùng phần tử, aggregation thông thường có thể đếm sai vì Elasticsearch mặc định flatten object array. Mapping `nested` giữ từng phần tử như một nested document riêng, giúp query và aggregation bảo toàn quan hệ đó. **Nested aggregation** đi từ document cha vào phạm vi nested document; **reverse_nested aggregation** đi ngược từ nested document về document cha hoặc một nested ancestor để đếm và phân tích dữ liệu ở cấp cha.

Bài học thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung sử dụng ví dụ sản phẩm có nhiều biến thể (màu, kích thước, giá, tình trạng hàng) để giải thích nested mapping, phạm vi dữ liệu của aggregation, cách kết hợp `nested`, `filter`, `terms`, metric aggregation và `reverse_nested`. Bài cũng chỉ ra lỗi đếm nhầm nested document thành sản phẩm, cách lọc lại nested children trong aggregation, giới hạn hiệu năng và cách tích hợp với Java API Client/Spring Data Elasticsearch.

## 1. Vì sao cần nested?

Giả sử một sản phẩm có hai biến thể:

~~~json
{
  "product_id": "p-1001",
  "name": "Áo khoác",
  "variants": [
    { "color": "black", "size": "S", "price": 500000 },
    { "color": "red", "size": "L", "price": 650000 }
  ]
}
~~~

Nghiệp vụ có thể hỏi: **có sản phẩm nào vừa có biến thể màu đen, vừa có size L không?** Với một mảng object được mapping kiểu `object` thông thường, Elasticsearch flatten các giá trị của từng field. Điều kiện màu đen có thể khớp phần tử thứ nhất, còn size L khớp phần tử thứ hai; query có thể trả sản phẩm dù không có biến thể nào đồng thời thỏa cả hai điều kiện.

Đây là vấn đề mất quan hệ giữa các thuộc tính thuộc cùng một object array.

### 1.1. Object array thông thường bị flatten

Với mapping mặc định:

~~~json
{
  "properties": {
    "variants": {
      "properties": {
        "color": { "type": "keyword" },
        "size": { "type": "keyword" }
      }
    }
  }
}
~~~

Elasticsearch có thể lập chỉ mục các giá trị như các tập độc lập:

~~~text
variants.color = [black, red]
variants.size  = [S, L]
~~~

Quan hệ “black thuộc size S” và “red thuộc size L” không còn được bảo toàn trong cách query object thông thường. Một bool query kết hợp `color=black` và `size=L` có thể khớp parent document vì hai giá trị đều tồn tại, dù chúng đến từ hai object khác nhau.

### 1.2. Nested giữ quan hệ giữa các phần tử

Khi khai báo `variants` là kiểu `nested`:

~~~json
{
  "properties": {
    "variants": {
      "type": "nested",
      "properties": {
        "color": { "type": "keyword" },
        "size": { "type": "keyword" },
        "price": { "type": "long" }
      }
    }
  }
}
~~~

Mỗi phần tử trong mảng được lập chỉ mục như một nested document riêng, có liên kết nội bộ với document cha. Lúc này, điều kiện màu và size được đánh giá trên cùng một nested document nếu đặt trong cùng một `nested` query.

~~~mermaid
flowchart TB
    P["Parent product p-1001"]
    P --> V1["Nested variant 1"]
    P --> V2["Nested variant 2"]
    V1 --> A["color=black, size=S"]
    V2 --> B["color=red, size=L"]
~~~

Nested document là document nội bộ trong Lucene, không phải một Elasticsearch document độc lập có thể tìm trực tiếp bằng ID riêng. Search result thông thường vẫn trả parent document; nested query/aggregation làm việc với các nested document liên quan.

## 2. Nested query và nested aggregation giải quyết hai việc khác nhau

`nested` query chọn **parent document** dựa trên điều kiện trong nested object. `nested` aggregation chuyển phạm vi aggregation từ parent document sang các nested document thuộc những parent đã được chọn.

Ví dụ query tìm sản phẩm có ít nhất một variant màu đỏ:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  }
}
~~~

Request trả về parent product nếu có ít nhất một nested variant thỏa `color=red`.

Aggregation đi vào nested path:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "colors": {
          "terms": {
            "field": "variants.color"
          }
        }
      }
    }
  }
}
~~~

Trong ví dụ này:

1. Query cấp root chọn các sản phẩm thuộc category `audio`.
2. Nested aggregation đi vào `variants`.
3. `terms` nhóm các nested document theo `variants.color`.

Điểm quan trọng: **nested aggregation nhìn thấy tất cả nested variant thuộc các parent đã qua query cấp root**. Nếu root query có nested query lọc variant màu đỏ, điều đó chỉ chọn parent product có ít nhất một variant màu đỏ; khi aggregation đi vào `variants`, nó vẫn có thể thấy cả các sibling variant màu đen, xanh hoặc màu khác của những parent đó.

Nếu chỉ muốn aggregate các nested child đã thỏa điều kiện cụ thể, phải thêm một `filter` sub-aggregation bên trong nested aggregation. Phần 6 sẽ thực hành lỗi thường gặp này.

## 3. Reverse nested aggregation: quay lại document cha

Sau khi nhóm nested document, nhiều báo cáo cần biết số **sản phẩm cha duy nhất** có biến thể thuộc mỗi bucket. `reverse_nested` chuyển aggregation từ nested scope về parent scope.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

~~~mermaid
flowchart TD
    A["Root scope: products"] -->|nested path=variants| B["Nested scope: variants"]
    B --> C["terms: by_color"]
    C -->|reverse_nested| D["Quay lại parent product"]
    D --> E["Đếm sản phẩm duy nhất theo màu"]
~~~

Ở mỗi bucket màu:

- `by_color.doc_count` đếm số nested variant có màu đó.
- `products.doc_count` đếm số parent product duy nhất có ít nhất một variant trong bucket đó.

Hai con số có thể khác nhau. Một sản phẩm có ba biến thể màu đen đóng góp ba nested document vào bucket `black`, nhưng chỉ đóng góp một parent product vào `products.doc_count`.

### 3.1. Reverse nested mặc định về root

Khi khai báo:

~~~json
{
  "reverse_nested": {}
}
~~~

Elasticsearch quay về root document scope (document cha gốc của nested path hiện tại). Đây là trường hợp phổ biến khi nested object nằm trực tiếp dưới root, ví dụ `variants`.

### 3.2. Reverse nested về một nested ancestor

Với nested mapping nhiều tầng, `reverse_nested` có thể chỉ định `path` để quay về một nested ancestor hợp lệ. Path phải là nested object cha của nested scope hiện tại; không thể nhảy sang nested sibling hoặc một nhánh không phải ancestor.

Ví dụ mapping:

~~~json
{
  "properties": {
    "reviews": {
      "type": "nested",
      "properties": {
        "reviewer": { "type": "keyword" },
        "rating": { "type": "integer" },
        "comments": {
          "type": "nested",
          "properties": {
            "sentiment": { "type": "keyword" },
            "text": { "type": "text" }
          }
        }
      }
    }
  }
}
~~~

Nếu aggregation đang ở path `reviews.comments`, có thể dùng:

~~~json
{
  "reverse_nested": {
    "path": "reviews"
  }
}
~~~

để quay về nested review tương ứng. Nếu bỏ `path`, aggregation quay về root document. Không thể chỉ định một path nested bất kỳ; nó phải nằm trên đường ancestor của nested scope hiện tại.

## 4. Hiểu đúng doc_count trong nested aggregation

`doc_count` luôn phải được đọc theo **scope của aggregation chứa bucket**.

Giả sử dữ liệu:

| Product | Variants |
| --- | --- |
| P1 | black/S, black/M, red/L |
| P2 | black/S, blue/M |
| P3 | red/S |

Nested aggregation theo màu có thể trả:

| Bucket | `doc_count` ở nested scope | `reverse_nested.doc_count` |
| --- | ---: | ---: |
| black | 3 variants | 2 products |
| red | 2 variants | 2 products |
| blue | 1 variant | 1 product |

Không thể gọi `by_color.doc_count` là “số sản phẩm màu đen” vì nó đếm nested variant. Muốn đếm parent product, đọc `products.doc_count` sau `reverse_nested`.

### 4.1. Reverse nested loại trùng parent trong bucket

Một parent có thể có nhiều nested child cùng thỏa điều kiện. Khi reverse về parent scope, Elasticsearch chỉ tính parent document một lần trong scope đó. Vì vậy:

- Một sản phẩm có 5 variant màu đen: nested count tăng 5.
- Parent product count trong bucket black tăng 1.
- Nếu sản phẩm có cả variant black và red, nó có thể được tính một lần trong bucket black và một lần trong bucket red.

Đây là số lượng parent duy nhất **trong từng bucket**, không phải số sản phẩm duy nhất trên toàn bộ mọi bucket cộng lại. Tổng `reverse_nested.doc_count` qua các bucket có thể lớn hơn số root product vì một product có thể xuất hiện ở nhiều bucket.

### 4.2. Count theo nested và metric ở root scope

Sau `reverse_nested`, các aggregation con hoạt động trên parent document. Ví dụ:

~~~json
{
  "products": {
    "reverse_nested": {},
    "aggs": {
      "by_brand": {
        "terms": {
          "field": "brand"
        }
      },
      "avg_product_rating": {
        "avg": {
          "field": "rating"
        }
      }
    }
  }
}
~~~

Ở đây `brand` và `rating` là field của root product. Chúng có thể được aggregate vì scope đã quay về root.

Ngược lại, nếu muốn tính trung bình giá variant, hãy đặt `avg` trước `reverse_nested`, khi aggregation vẫn ở nested scope:

~~~json
{
  "avg_variant_price": {
    "avg": {
      "field": "variants.price"
    }
  }
}
~~~

Field phải thuộc đúng scope và có mapping numeric phù hợp.

## 5. Nested aggregation với nhiều tầng sub-aggregation

Một báo cáo thực tế có thể cần:

- Số variant theo màu.
- Giá trung bình của variant trong từng màu.
- Số sản phẩm cha duy nhất có variant của màu đó.
- Phân bố thương hiệu của các sản phẩm cha này.

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color",
            "size": 20
          },
          "aggs": {
            "avg_variant_price": {
              "avg": {
                "field": "variants.price"
              }
            },
            "products": {
              "reverse_nested": {},
              "aggs": {
                "by_brand": {
                  "terms": {
                    "field": "brand",
                    "size": 10
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Cách đọc:

1. `variants.doc_count`: tổng nested variant thuộc các parent đã được query chọn.
2. `by_color.buckets[*].doc_count`: số variant trong từng màu.
3. `avg_variant_price.value`: giá trung bình của variant trong bucket màu.
4. `products.doc_count`: số parent product duy nhất có variant trong bucket màu.
5. `products.by_brand.buckets`: phân bố thương hiệu trên các parent product đó.

Đây là ví dụ về **chuyển scope qua lại**: root → nested → bucket nested → root → bucket root.

## 6. Lọc nested child trong aggregation

Đây là điểm dễ gây sai số nhất khi kết hợp nested query và nested aggregation.

Giả sử top-level query tìm sản phẩm có ít nhất một variant màu đỏ:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  }
}
~~~

Query này chọn parent product có ít nhất một nested child màu đỏ. Nhưng khi aggregation đi vào `variants`, nó có thể nhìn thấy **tất cả variant của parent đã chọn**, không chỉ variant màu đỏ.

Nếu aggregation chỉ cần đếm variant màu đỏ, phải lọc trong nested scope:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "term": {
          "variants.color": "red"
        }
      }
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "red_variants": {
          "filter": {
            "term": {
              "variants.color": "red"
            }
          },
          "aggs": {
            "by_size": {
              "terms": {
                "field": "variants.size"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {}
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Hai bộ lọc có vai trò riêng:

- Nested query ở top level chọn parent product cần xuất hiện trong kết quả.
- Filter aggregation bên trong `variants` chọn đúng nested child dùng cho thống kê.

Nếu chỉ cần aggregation mà không cần hits, đôi khi có thể bỏ nested query ở top level và lọc toàn bộ điều kiện trong nested aggregation. Lựa chọn phụ thuộc API cần trả hits, total và aggregation trên cùng tập dữ liệu hay không.

### 6.1. Lỗi lọc parent nhưng thống kê toàn bộ child

Ví dụ product P1 có:

~~~json
{
  "variants": [
    { "color": "red", "size": "M" },
    { "color": "black", "size": "S" }
  ]
}
~~~

Top-level nested query `color=red` chọn P1. Nếu nested aggregation sau đó nhóm màu mà không có filter sub-aggregation, cả `red` và `black` đều có thể xuất hiện vì aggregation thu thập tất cả nested variant của P1. Điều này đúng theo scope semantics, nhưng thường khác điều người viết query mong muốn.

### 6.2. Lọc parent và lọc child là hai điều kiện khác nhau

| Mục tiêu | Vị trí điều kiện |
| --- | --- |
| Chỉ trả parent product có ít nhất một variant màu đỏ | Top-level `nested` query |
| Chỉ đếm variant màu đỏ | `filter` sub-aggregation bên trong nested aggregation |
| Vừa chỉ trả parent phù hợp, vừa chỉ thống kê child phù hợp | Dùng cả hai |
| Chỉ thống kê variant đỏ trên toàn bộ index, không cần hits | Có thể chỉ dùng nested aggregation + filter |

Không đưa filter nested lên top-level `bool.filter` dưới dạng field path trực tiếp. Điều kiện trên nested object cần dùng `nested` query ở root scope hoặc filter aggregation sau khi đã vào nested scope.

## 7. Ví dụ hoàn chỉnh: sản phẩm và biến thể

Ta xây một index catalog có các trường root và nested:

~~~http
PUT /catalog-nested-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "rating": { "type": "float" },
      "variants": {
        "type": "nested",
        "properties": {
          "sku": { "type": "keyword" },
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "price": { "type": "long" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

Lập chỉ mục ba sản phẩm:

~~~http
POST /catalog-nested-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Áo khoác Urban","brand":"acme","category":"fashion","rating":4.6,"variants":[{"sku":"U-BLK-S","color":"black","size":"S","price":500000,"available":true},{"sku":"U-BLK-M","color":"black","size":"M","price":520000,"available":true},{"sku":"U-RED-L","color":"red","size":"L","price":650000,"available":false}]}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Áo khoác Trail","brand":"nova","category":"fashion","rating":4.4,"variants":[{"sku":"T-RED-M","color":"red","size":"M","price":590000,"available":true},{"sku":"T-BLK-S","color":"black","size":"S","price":570000,"available":true}]}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Balo City","brand":"acme","category":"accessory","rating":4.8,"variants":[{"sku":"C-BLK-20","color":"black","size":"20L","price":450000,"available":true},{"sku":"C-GRN-20","color":"green","size":"20L","price":470000,"available":true}]}
~~~

### 7.1. Đếm variant theo màu và số product duy nhất

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color",
            "size": 10
          },
          "aggs": {
            "products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

Kết quả mong đợi theo dữ liệu lab:

| Màu | Nested variant (`by_color.doc_count`) | Product duy nhất (`products.doc_count`) |
| --- | ---: | ---: |
| black | 4 | 3 |
| red | 2 | 2 |
| green | 1 | 1 |

P1 có hai variant black nhưng chỉ là một product trong bucket black. P2 có một variant black; P3 có một variant black. Vì vậy bucket black đếm 4 nested document nhưng 3 parent product.

### 7.2. Chỉ thống kê variant còn hàng

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "available_only": {
          "filter": {
            "term": {
              "variants.available": true
            }
          },
          "aggs": {
            "by_color": {
              "terms": {
                "field": "variants.color"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {}
                },
                "avg_price": {
                  "avg": {
                    "field": "variants.price"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Kết quả:

- Black còn hàng: 4 nested variant, 3 product cha.
- Red còn hàng: 1 nested variant, 1 product cha.
- Green còn hàng: 1 nested variant, 1 product cha.

Variant red của P1 không được tính vì `available=false`.

### 7.3. Chọn sản phẩm có variant đỏ còn hàng và chỉ thống kê variant phù hợp

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "fashion"
          }
        },
        {
          "nested": {
            "path": "variants",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "variants.color": "red" } },
                  { "term": { "variants.available": true } }
                ]
              }
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "red_available": {
          "filter": {
            "bool": {
              "filter": [
                { "term": { "variants.color": "red" } },
                { "term": { "variants.available": true } }
              ]
            }
          },
          "aggs": {
            "by_size": {
              "terms": {
                "field": "variants.size"
              },
              "aggs": {
                "products": {
                  "reverse_nested": {},
                  "aggs": {
                    "by_brand": {
                      "terms": {
                        "field": "brand"
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Chỉ P2 được trả về vì P1 có variant red nhưng không còn hàng. Aggregation cũng lọc lại nested children để chỉ đếm variant red còn hàng. Bucket size `M` có một nested variant; reverse nested quay về P2; brand tương ứng là `nova`.

## 8. Nested aggregation nhiều tầng

Một số mô hình có nested object nằm bên trong nested object, ví dụ review có nhiều comment:

~~~json
{
  "properties": {
    "product_id": { "type": "keyword" },
    "reviews": {
      "type": "nested",
      "properties": {
        "reviewer": { "type": "keyword" },
        "rating": { "type": "integer" },
        "comments": {
          "type": "nested",
          "properties": {
            "author": { "type": "keyword" },
            "sentiment": { "type": "keyword" }
          }
        }
      }
    }
  }
}
~~~

Đường đi của scope:

~~~mermaid
flowchart TD
    P["Root product"] --> R["Nested reviews"]
    R --> C["Nested reviews.comments"]
    C -->|reverse_nested path=reviews| R
    C -->|reverse_nested không path| P
~~~

Ví dụ aggregation:

~~~json
{
  "aggs": {
    "reviews": {
      "nested": {
        "path": "reviews"
      },
      "aggs": {
        "comments": {
          "nested": {
            "path": "reviews.comments"
          },
          "aggs": {
            "by_sentiment": {
              "terms": {
                "field": "reviews.comments.sentiment"
              },
              "aggs": {
                "review_level": {
                  "reverse_nested": {
                    "path": "reviews"
                  },
                  "aggs": {
                    "ratings": {
                      "avg": {
                        "field": "reviews.rating"
                      }
                    }
                  }
                },
                "product_level": {
                  "reverse_nested": {}
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

Trong ví dụ:

- `comments` đi từ nested review vào nested comment.
- `review_level` quay về nested `reviews` ancestor để aggregate `reviews.rating`.
- `product_level` quay về root product.

Để dùng `reverse_nested.path`, path phải là nested ancestor của scope hiện tại. Không thể dùng `path: "reviews"` nếu aggregation hiện tại không nằm bên trong `reviews.comments`.

Nested nhiều tầng làm tăng độ phức tạp mapping, query và aggregation. Chỉ sử dụng khi dữ liệu thực sự cần giữ quan hệ lồng nhau; nếu báo cáo thường xuyên phải đi qua nhiều tầng, cân nhắc thiết kế document phẳng hoặc materialized view phù hợp.

## 9. Nested aggregation với metric aggregation

Các metric aggregation có thể được đặt ở scope phù hợp:

| Nhu cầu | Scope | Aggregation |
| --- | --- | --- |
| Giá trung bình của từng variant | Nested | `avg` trên `variants.price` |
| Giá thấp nhất trong các variant | Nested | `min` trên `variants.price` |
| Tổng tồn kho theo variant | Nested | `sum` trên `variants.stock` |
| Điểm rating trung bình của product | Root | `avg` trên `rating` sau reverse_nested |
| Số product duy nhất theo màu | Root sau reverse_nested | `reverse_nested.doc_count` |
| Phân bố brand trong nhóm product | Root sau reverse_nested | `terms` trên `brand` |

Ví dụ kết hợp min/max/avg giá variant và rating của product:

~~~json
{
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      },
      "aggs": {
        "by_color": {
          "terms": {
            "field": "variants.color"
          },
          "aggs": {
            "price_stats": {
              "stats": {
                "field": "variants.price"
              }
            },
            "products": {
              "reverse_nested": {},
              "aggs": {
                "avg_product_rating": {
                  "avg": {
                    "field": "rating"
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
~~~

`price_stats` tính trên nested variant trong bucket màu; `avg_product_rating` tính trên parent product duy nhất sau reverse nested. Không đặt metric ở sai scope nếu muốn kết quả có ý nghĩa nghiệp vụ.

## 10. Nested terms aggregation và độ chính xác bucket

`terms` aggregation trên nested field có cùng những vấn đề phân phối bucket như `terms` aggregation thông thường:

- `size` quyết định số bucket tối đa được trả về.
- `shard_size` ảnh hưởng số candidate bucket mỗi shard gửi về coordinating node.
- `sum_other_doc_count` cho biết số document thuộc các bucket không được trả trong top buckets.
- `doc_count_error_upper_bound` có thể giúp đánh giá sai số đếm trong một số cấu hình terms aggregation.

Khi dữ liệu phân bố trên nhiều shard và cardinality cao, bucket top ở từng shard có thể không trùng với bucket top toàn cluster. Nếu số đếm cần độ chính xác cao, hãy xem xét tăng `shard_size` có kiểm soát, chọn chiến lược aggregation phù hợp hoặc dùng composite aggregation để duyệt tất cả bucket theo trang.

`reverse_nested.doc_count` cũng nằm trong cây aggregation của bucket; hãy đọc đúng node và scope. Không cộng các parent count từ nhiều bucket rồi coi đó là số root document duy nhất toàn cục vì một parent có thể xuất hiện ở nhiều bucket.

## 11. Nested query kết hợp với aggregation và post_filter

Một trang catalog có thể cần:

- Hits chỉ gồm sản phẩm có variant còn hàng.
- Facet màu đếm các variant còn hàng của các sản phẩm đó.
- Facet brand đếm product cha.

Có thể đặt điều kiện root-level trong `query`, nested condition để chọn parent, và filter aggregation để giới hạn child. `post_filter` chỉ nên dùng khi muốn lọc hits sau khi aggregation đã được tính, ví dụ facet cần hiển thị lựa chọn màu độc lập với màu đang chọn.

Hãy phân biệt ba phạm vi:

1. `query`: chọn tập document đầu vào cho hits và aggregations.
2. `nested` + `filter` aggregation: chuyển scope và giới hạn nested child được thống kê.
3. `post_filter`: lọc hits sau aggregation, không thay đổi aggregation buckets.

Nếu đưa một filter vào sai tầng, hits có thể đúng nhưng facet sai; hoặc facet đúng nhưng hits bị lọc ngoài ý muốn. Hãy viết rõ mỗi điều kiện áp dụng cho parent hay child.

## 12. Hiệu năng và giới hạn của nested

Nested bảo toàn quan hệ nhưng có chi phí:

- Mỗi nested object được lập chỉ mục như một Lucene document bổ sung gắn với parent.
- Một parent chứa nhiều nested object có thể làm số Lucene document tăng mạnh.
- Nested query/aggregation cần chuyển đổi giữa parent và child scope.
- Aggregation lồng nhiều tầng có thể tạo nhiều bucket và tăng heap.
- Cập nhật một parent có thể phải tái lập chỉ mục các nested document thuộc parent đó.

### 12.1. Kiểm soát số nested field và nested object

Elasticsearch có các index setting liên quan đến nested mapping, ví dụ:

- `index.mapping.nested_fields.limit`: giới hạn số nested field mapping riêng biệt.
- `index.mapping.nested_objects.limit`: giới hạn số nested object trong một document.

Giá trị mặc định và khả năng điều chỉnh phụ thuộc phiên bản. Kiểm tra settings của cluster/index trước khi thay đổi; không tăng limit để che giấu một mô hình dữ liệu có quá nhiều nested object.

### 12.2. Khi nào nên dùng nested?

Nên cân nhắc nested khi:

- Các thuộc tính trong mỗi object array phải được query cùng nhau.
- Cần aggregate trên từng phần tử object mà vẫn giữ liên kết với parent.
- Mảng có kích thước có kiểm soát và cập nhật không quá thường xuyên.

Không nhất thiết dùng nested khi:

- Mỗi field chỉ cần tìm độc lập và không cần quan hệ giữa các phần tử.
- Object array rất lớn hoặc thay đổi liên tục.
- Có thể mô hình hóa mỗi phần tử thành document độc lập trong index riêng.
- Một bảng/collection đã denormalize đáp ứng tốt query pattern.

### 12.3. Tối ưu aggregation

- Đặt top-level query để giới hạn root documents trước khi aggregation.
- Dùng filter aggregation để giới hạn nested children trong đúng scope.
- Chỉ lấy số bucket cần cho giao diện; không đặt `size` quá lớn.
- Dùng `size: 0` khi chỉ cần aggregation, không cần hits.
- Tránh nested → terms → nested → terms nhiều tầng nếu có thể tổng hợp trước.
- Kiểm tra `search.max_buckets` và cardinality của field.
- Dùng Profile API có chọn lọc để đo; profile có overhead.
- Benchmark với số nested object trên mỗi parent gần production.

## 13. Lỗi thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `object` thay cho `nested` khi cần quan hệ trong array | Điều kiện có thể khớp chéo hai object khác nhau | Mapping `nested` và dùng nested query |
| Dùng nested query nhưng aggregation không lọc lại child | Parent đúng nhưng sibling child không liên quan vẫn được thống kê | Thêm filter sub-aggregation trong nested scope |
| Đọc `terms.doc_count` như số parent product | Đếm nested document, làm số sản phẩm bị phóng đại | Dùng `reverse_nested.doc_count` |
| Dùng `reverse_nested` ngoài nested scope | Query không hợp lệ | Đặt reverse nested bên trong nested aggregation |
| Dùng sai `path` | Không quay về nested ancestor hợp lệ | Chỉ định root mặc định hoặc nested ancestor đúng |
| Aggregate field root khi vẫn ở nested scope | Không có giá trị đúng hoặc aggregation rỗng | Reverse về root trước |
| Aggregate field nested sau khi đã reverse về root | Sai scope | Đặt metric trước reverse nested |
| Cộng parent count giữa các bucket | Đếm trùng product xuất hiện ở nhiều bucket | Hiểu count là unique trong từng bucket |
| Tăng `terms.size` vô hạn | Tăng bucket/heap và response size | Giới hạn size, shard_size hoặc composite |
| Nested quá sâu/quá nhiều object | Tăng số Lucene document và chi phí query | Xem lại mô hình, giới hạn mapping |
| Dùng nested cho mọi object array | Tăng chi phí không cần thiết | Chỉ dùng khi cần bảo toàn quan hệ |

## 14. Lab: thực hành Nested và Reverse Nested aggregation

Thực hiện trên cluster lab có quyền tạo index. Lab dùng mapping và dữ liệu ở phần 7.

### Bước 1. Xác minh mapping

~~~http
GET /catalog-nested-lab/_mapping
~~~

Kiểm tra `variants.type` phải là `nested`. Nếu field đã được tạo là `object`, không thể đổi trực tiếp type của field hiện hữu sang `nested`; hãy tạo index mới với mapping đúng rồi reindex dữ liệu.

### Bước 2. Xem số nested variant

~~~http
GET /catalog-nested-lab/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "variants": {
      "nested": {
        "path": "variants"
      }
    }
  }
}
~~~

Với dữ liệu lab, `variants.doc_count` là 7 vì ba product có tổng cộng bảy variant. Đây là số nested document, không phải số sản phẩm.

### Bước 3. Nhóm theo màu và đếm product cha

Dùng query ở phần 7.1. Xác nhận bucket black có 4 variant nhưng 3 product; red có 2 variant và 2 product; green có 1 variant và 1 product.

### Bước 4. Lọc variant còn hàng

Dùng query ở phần 7.2. Xác nhận variant red không còn hàng của P1 bị loại khỏi thống kê, dù parent P1 vẫn tồn tại trong index.

### Bước 5. Lọc parent và child đồng thời

Dùng query ở phần 7.3. Xác nhận chỉ P2 được trả về và aggregation `by_size` chỉ đếm nested variant red còn hàng.

### Bước 6. Thử bỏ filter sub-aggregation

Tạo một bản query lab bỏ `red_available` filter nhưng giữ top-level nested query. Quan sát các bucket có thể bao gồm sibling variants của parent được chọn. Giải thích vì sao query parent-level không tự giới hạn nested aggregation.

### Bước 7. Thử reverse_nested về root và đọc field root

Thêm `by_brand` dưới `reverse_nested`. Xác nhận bucket brand lấy từ root product, không phải từ nested variant.

### Bước 8. Tự thay đổi dữ liệu

Thêm một product có ba variant cùng màu black. So sánh:

- Nested bucket black tăng ba.
- Reverse nested parent count chỉ tăng một.

Sau đó thêm một variant red cho cùng product và quan sát parent đó xuất hiện trong cả bucket black lẫn red.

## 15. Tích hợp Java API Client và Spring Data Elasticsearch

Khi dùng Java API Client, hãy tạo aggregation tree theo cùng cấu trúc REST:

1. Tạo `nested` aggregation với path `variants`.
2. Thêm `filter` aggregation nếu cần giới hạn child.
3. Thêm `terms` trên `variants.color`.
4. Thêm `reverse_nested` bên trong bucket.
5. Thêm aggregation trên field root như `brand` sau khi quay về root.

Ví dụ khung builder với Elasticsearch Java API Client:

~~~java
Aggregation productsByColor = Aggregation.of(a -> a
    .nested(n -> n.path("variants"))
    .aggregations("available_only", Aggregation.of(available -> available
        .filter(f -> f.term(t -> t
            .field("variants.available")
            .value(FieldValue.of(true))
        ))
        .aggregations("by_color", Aggregation.of(colors -> colors
            .terms(t -> t
                .field("variants.color")
                .size(20)
            )
            .aggregations("products", Aggregation.of(parents -> parents
                .reverseNested(r -> r)
                .aggregations("by_brand", Aggregation.of(brands -> brands
                    .terms(t -> t
                        .field("brand")
                        .size(10)
                    )
                ))
            ))
        ))
    ))
);

SearchRequest request = new SearchRequest.Builder()
    .index("catalog-nested-lab")
    .size(0)
    .aggregations("variants", productsByColor)
    .build();

SearchResponse<Void> response = client.search(request, Void.class);
~~~

Đây là ví dụ builder minh họa cho các bản Java API Client hiện đại; import và chi tiết overload có thể thay đổi theo phiên bản. Cần kiểm tra compiler với dependency đang dùng. Cấu trúc aggregation tree phải giữ đúng scope như JSON REST; việc đổi thứ tự builder không thay đổi ngữ nghĩa scope.

### 15.1. Đọc kết quả

Response aggregation trong Java API Client được biểu diễn dưới dạng tagged union. Cần lấy đúng biến thể result theo loại aggregation đã khai báo:

- `nested()` để đọc nested aggregation.
- `filter()` để đọc filter aggregation.
- `sterms()` để đọc terms aggregation trên keyword.
- `reverseNested()` để đọc reverse nested result.
- `avg()`/`stats()` để đọc metric result.

Tên accessor và kiểu kết quả cụ thể phụ thuộc version. Hãy kiểm tra generated client API và xử lý null/aggregation missing nếu query thay đổi theo nhánh.

### 15.2. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ native Elasticsearch query/aggregation thông qua `NativeQuery` và `ElasticsearchOperations`. Với nested/reverse nested phức tạp, cách rõ ràng nhất là biểu diễn aggregation tree theo DSL của Elasticsearch rồi ánh xạ response tương ứng phiên bản Spring Data.

Không nên giả định `CriteriaQuery` có thể biểu đạt mọi cấu trúc nested aggregation. Nếu abstraction không hỗ trợ đầy đủ reverse nested hoặc cần đọc metadata chuyên biệt, dùng `NativeQuery` hoặc Java API Client trực tiếp ở repository adapter.

## 16. Bài tập tự kiểm tra

1. Vì sao object array thông thường có thể khớp `color=black` và `size=L` dù hai giá trị nằm ở hai phần tử khác nhau?
2. `nested` mapping khác `object` mapping ở cách lưu và query như thế nào?
3. `nested` query chọn parent document hay trả từng nested child như hit độc lập?
4. Nested aggregation hoạt động trên những nested child nào nếu top-level query có nested condition?
5. Vì sao cần thêm filter sub-aggregation để chỉ đếm child phù hợp?
6. Trong nested terms bucket, `doc_count` và `reverse_nested.doc_count` khác nhau thế nào?
7. Một product có ba variant black. Nó đóng góp bao nhiêu vào nested count và parent count?
8. `reverse_nested: {}` quay về scope nào? Khi nào dùng `reverse_nested.path`?
9. Vì sao `reverse_nested.path` chỉ được trỏ tới nested ancestor?
10. Muốn tính giá trung bình variant và rating trung bình product, metric nào nằm trước và metric nào nằm sau reverse nested?
11. Vì sao không thể cộng parent count của tất cả bucket màu để suy ra số product duy nhất?
12. Khi nào nên cân nhắc bỏ nested và dùng document riêng hoặc denormalize?

## 17. Tổng kết

**Nested mapping** bảo toàn quan hệ giữa các object trong một mảng bằng cách lập chỉ mục từng phần tử như nested document. **Nested aggregation** chuyển từ root scope vào nested scope để thống kê các phần tử đó. **Reverse nested aggregation** quay về parent hoặc nested ancestor, cho phép đếm parent document duy nhất và aggregate các field thuộc scope cha.

Khi đọc kết quả, luôn xác định scope của từng `doc_count`: terms bucket trong nested scope đếm nested document; `reverse_nested.doc_count` đếm parent document duy nhất trong bucket. Nếu top-level nested query chọn parent, nested aggregation vẫn có thể nhìn thấy sibling child; hãy dùng filter sub-aggregation để giới hạn đúng nested document cần thống kê.

Nested/reverse nested rất hữu ích cho catalog, đơn hàng, review và các mô hình có object array cần giữ quan hệ. Đổi lại, chúng tăng số Lucene document và độ phức tạp truy vấn. Thiết kế mapping đúng từ đầu, giới hạn nested object, lọc sớm và benchmark aggregation với dữ liệu thực tế sẽ giúp báo cáo chính xác và vận hành ổn định.

### Tài liệu tham khảo

- [Elasticsearch – Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elasticsearch – Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query)
- [Elasticsearch – Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation)
- [Elasticsearch – Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation)
- [Elasticsearch – Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation)
- [Elasticsearch – Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch Java API Client – Aggregations](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/aggregations)
- [Spring Data Elasticsearch – Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
