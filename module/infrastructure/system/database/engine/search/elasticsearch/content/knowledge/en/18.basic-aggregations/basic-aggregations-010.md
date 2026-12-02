# Post Filter và phân biệt bộ lọc kết quả với bộ lọc aggregation

## 1. Bài toán: danh sách sản phẩm và bộ lọc dạng facet

Một trang tìm kiếm thương mại điện tử thường hiển thị danh sách sản phẩm cùng các bộ lọc ở cạnh bên:

- Danh mục: Điện thoại, Máy tính bảng, Tai nghe.
- Thương hiệu: Samsung, Apple, Xiaomi.
- Màu sắc: Đen, Trắng, Xanh.
- Khoảng giá: Dưới 1 triệu, 1–5 triệu, Trên 5 triệu.

Khi người dùng chọn **Danh mục = Điện thoại** và **Màu = Đen**, danh sách sản phẩm phải chỉ còn những document thỏa cả hai điều kiện. Nhưng các facet có thể cần hiển thị số lượng theo cách khác nhau: danh sách thương hiệu vẫn nên cho biết có bao nhiêu sản phẩm Apple, Samsung hoặc Xiaomi trong nhóm Điện thoại màu Đen; danh sách màu vẫn nên cho biết còn bao nhiêu sản phẩm Điện thoại Samsung màu Trắng nếu người dùng đang chọn Samsung.

Nếu đưa tất cả điều kiện vào cùng một bộ lọc ở top-level query, các aggregation cũng chỉ nhìn thấy tập document đã bị lọc bởi tất cả điều kiện. Khi đó các lựa chọn facet khác có thể biến mất hoặc chỉ còn một giá trị, khiến người dùng khó thay đổi bộ lọc.

Elasticsearch cung cấp **post_filter** để giải quyết trường hợp này: query và aggregation xử lý một tập document nền, còn post_filter chỉ lọc các search hits sau khi aggregation đã được tính. Khi cần từng facet bỏ qua lựa chọn hiện tại của chính facet đó nhưng vẫn tôn trọng các facet khác, có thể kết hợp post_filter với **filter aggregation** riêng cho từng facet.

Bài thuộc chương **Aggregation cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối Query DSL, filter context, terms/filter aggregations, nested documents, response semantics, shard và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt query.bool.filter, post_filter và aggregation filter.
2. Giải thích vì sao post_filter lọc hits nhưng không lọc top-level aggregations.
3. Thiết kế faceted navigation để mỗi facet bỏ qua lựa chọn của chính nó.
4. Dùng filter aggregation và filters aggregation để tính bucket theo điều kiện.
5. Nhận biết khi nào cần global aggregation và vì sao phải áp dụng lại các điều kiện nền.
6. Đọc hits.total, doc_count, sum_other_doc_count và sai số của terms aggregation.
7. Xử lý facet trên nested fields đúng nested scope.
8. Kiểm thử hit IDs và bucket counts bằng REST API.
9. Trả response facets và kết quả tìm kiếm với semantics rõ ràng trong Java/Spring Data.

**Nguyên tắc chính:** đặt các điều kiện luôn phải áp dụng cho cả hits và facets trong top-level query; đặt lựa chọn facet cần chỉ ảnh hưởng danh sách hits vào post_filter; rồi dùng filter aggregation riêng để mỗi facet tính bucket với các lựa chọn của những facet còn lại.

## 2. Ba lớp lọc có phạm vi khác nhau

### 2.1. Top-level query

Top-level query xác định tập document nền cho search request. Nó ảnh hưởng đến:

- Search hits.
- hits.total.
- Top-level aggregations.
- Score của document nếu query có phần scoring.

Ví dụ:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        { "term": { "status": "published" } },
        { "term": { "tenant_id": "tenant-a" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    }
  }
}
~~~

Aggregation by_category chỉ đếm document đã qua query: nội dung khớp từ khóa, đang published và thuộc tenant-a.

Các điều kiện bảo mật hoặc phạm vi dữ liệu như tenant, quyền truy cập, trạng thái được phép thường phải được áp dụng ở backend trong query nền. Không được chuyển điều kiện phân quyền thành post_filter nếu điều đó khiến aggregation có thể nhìn thấy dữ liệu mà user không được phép truy cập.

### 2.2. post_filter

post_filter được áp dụng cho **search hits sau khi aggregations đã được tính**. Nó không thu hẹp tập document mà top-level aggregations nhìn thấy.

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
~~~

Ý nghĩa:

- Query tìm document liên quan đến “tai nghe bluetooth”.
- Aggregation đếm brand trên toàn bộ document khớp query.
- Hits chỉ trả những document có brand = Samsung.
- hits.total phản ánh số hits sau post_filter khi request hoàn tất và total-hit tracking được bật đủ mức.

Đây là điểm khác biệt cốt lõi: **post_filter không thay đổi aggregation buckets**.

post_filter là bộ lọc ở cấp search request, không phải một aggregation và không tạo bucket riêng. Nó không làm query scoring của document thay đổi; nó chỉ loại document khỏi tập hits được trả.

### 2.3. Filter aggregation

Aggregation filter tạo một phạm vi hẹp hơn bên trong aggregation tree. Nó chỉ ảnh hưởng aggregation con của nó, không thay đổi search hits hoặc các aggregation ngang hàng.

~~~json
{
  "query": {
    "term": {
      "status": "published"
    }
  },
  "aggs": {
    "published_audio": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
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
~~~

published_audio đếm document thuộc query nền và category audio. by_brand chỉ đếm trong phạm vi filter đó.

Filter aggregation hữu ích khi cần nhiều thống kê có điều kiện khác nhau trên cùng một tập query nền.

### 2.4. Bảng so sánh

| Cơ chế | Áp dụng ở đâu? | Ảnh hưởng hits? | Ảnh hưởng aggregation? |
|---|---|---:|---:|
| query.bool.filter | Trước hits và aggregation | Có | Có |
| post_filter | Sau khi aggregation được tính | Có | Không |
| aggs.<name>.filter | Bên trong một aggregation branch | Không | Chỉ aggregation con |
| global aggregation | Mở rộng khỏi top-level query | Không | Có, bắt đầu từ toàn bộ document trong index scope |

Không dùng post_filter để thay mọi bool.filter. Nếu điều kiện phải giới hạn cả hits lẫn facets, nó thuộc query nền. Nếu điều kiện chỉ giới hạn hits, post_filter phù hợp. Nếu điều kiện chỉ giới hạn một thống kê, dùng filter aggregation.

## 3. Trình tự xử lý ở mức khái niệm

Một search request có query, aggregation và post_filter có thể hiểu theo luồng:

~~~mermaid
flowchart TD
    A["Search request"] --> B["Top-level query"]
    B --> C["Tập document nền"]
    C --> D["Tính top-level aggregations"]
    C --> E["Áp dụng post_filter"]
    E --> F["Chọn và trả search hits"]
    D --> G["Trả aggregation buckets"]
    F --> H["Search response"]
    G --> H
~~~

Aggregation và hits cùng bắt đầu từ tập document nền sau query. Aggregation được tính mà không bị post_filter thu hẹp; hits mới bị post_filter áp dụng.

Trong thực tế, Elasticsearch có các query/aggregation phases và shard-level execution chi tiết hơn sơ đồ khái niệm này. Sơ đồ chỉ mô tả semantics cần hiểu khi thiết kế request.

## 4. Ví dụ đơn giản: hits lọc theo brand, facet vẫn thấy mọi brand

Giả sử có bốn sản phẩm khớp query:

| ID | title | category | brand |
|---|---|---|---|
| p-01 | Tai nghe Bluetooth | audio | Samsung |
| p-02 | Tai nghe không dây | audio | Apple |
| p-03 | Tai nghe chống ồn | audio | Samsung |
| p-04 | Tai nghe gaming | audio | Xiaomi |

Request:

~~~json
{
  "size": 10,
  "query": {
    "match": {
      "title": "tai nghe"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 10
      }
    }
  }
}
~~~

Hits kỳ vọng:

- p-01
- p-03

Aggregation brands vẫn có:

| Brand | doc_count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

Nếu thay post_filter bằng query.bool.filter trên brand Samsung, hits vẫn là p-01 và p-03, nhưng aggregation cũng chỉ thấy Samsung. Hai request trả hits giống nhau nhưng facet khác nhau.

Đây là lý do post_filter hữu ích cho giao diện faceted search.

## 5. Faceted navigation: mỗi facet bỏ qua lựa chọn của chính nó

### 5.1. Vấn đề khi có nhiều facet đã chọn

Giả sử người dùng chọn:

- category = phones
- brand = Samsung
- color = black

Danh sách hits phải thỏa cả ba lựa chọn.

Nhưng mỗi facet cần một phạm vi riêng:

- **Category facet:** tôn trọng brand=Samsung và color=black, nhưng bỏ qua category=phones để hiển thị các category thay thế.
- **Brand facet:** tôn trọng category=phones và color=black, nhưng bỏ qua brand=Samsung để hiển thị thương hiệu khác.
- **Color facet:** tôn trọng category=phones và brand=Samsung, nhưng bỏ qua color=black để hiển thị màu khác.

Đây là mẫu **self-excluding facet**. Không thể chỉ dùng một aggregation chung mà áp dụng mọi lựa chọn facet, vì mỗi facet cần bỏ qua một điều kiện khác nhau.

### 5.2. Tập dữ liệu minh họa

| ID | category | brand | color |
|---|---|---|---|
| p-01 | phones | Samsung | black |
| p-02 | phones | Samsung | white |
| p-03 | phones | Apple | black |
| p-04 | tablets | Samsung | black |
| p-05 | tablets | Apple | white |
| p-06 | phones | Xiaomi | black |
| p-07 | phones | Samsung | black |
| p-08 | headphones | Samsung | black |

Các lựa chọn hiện tại: phones + Samsung + black.

Hits chỉ còn:

- p-01
- p-07

Nhưng các facet nên tính:

**Category facet** áp dụng brand Samsung + color black:

| Category | Count |
|---|---:|
| phones | 2 |
| tablets | 1 |
| headphones | 1 |

**Brand facet** áp dụng category phones + color black:

| Brand | Count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

**Color facet** áp dụng category phones + brand Samsung:

| Color | Count |
|---|---:|
| black | 2 |
| white | 1 |

Nhờ vậy người dùng có thể nhìn thấy lựa chọn thay thế cùng số lượng tương ứng.

### 5.3. Query DSL cho self-excluding facets

Đưa điều kiện nền vào query; đưa tất cả lựa chọn facet vào post_filter; mỗi aggregation branch áp dụng các lựa chọn còn lại.

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "phones" } },
        { "term": { "brand": "Samsung" } },
        { "term": { "color": "black" } }
      ]
    }
  },
  "aggs": {
    "categories": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "brand": "Samsung" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "category",
            "size": 20
          }
        }
      }
    },
    "brands": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "brand",
            "size": 20
          }
        }
      }
    },
    "colors": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "brand": "Samsung" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "color",
            "size": 20
          }
        }
      }
    }
  }
}
~~~

Đọc request theo ba phần:

1. query.bool.filter luôn áp dụng: tenant-a và published. Cả hits lẫn facets đều phải tuân thủ.
2. post_filter áp dụng mọi lựa chọn hiện tại để thu hẹp hits: phones + Samsung + black.
3. Mỗi aggs.<facet>.filter áp dụng mọi lựa chọn facet ngoại trừ lựa chọn của chính facet đang tính.

Với dữ liệu minh họa, hits là p-01 và p-07; các bucket có count như bảng phía trên.

Trong ứng dụng thật, cần xây các filter này từ state đã xác thực ở backend. Không cho client bỏ tenant, authorization, soft-delete hoặc các điều kiện bảo mật bằng cách sửa payload aggregation.

### 5.4. Lựa chọn facet dạng nhiều giá trị

Nếu người dùng có thể chọn nhiều brand, dùng terms query:

~~~json
{
  "terms": {
    "brand": ["Samsung", "Apple"]
  }
}
~~~

Trong mỗi facet aggregation, phải bỏ qua toàn bộ lựa chọn hiện tại của facet đó, không chỉ một giá trị. Ví dụ category facet vẫn áp dụng tất cả brand đã chọn và các facet khác; brand facet bỏ toàn bộ danh sách brand hiện tại.

Cần xác định semantics multi-select:

- **OR trong cùng facet:** brand Samsung hoặc Apple.
- **AND giữa các facet:** category phones và color black.
- **AND giữa các giá trị cùng facet:** chỉ phù hợp khi dữ liệu và UI có semantics giao nhau rõ ràng; thường không phải hành vi của terms query.

Nếu người dùng chọn nhiều giá trị trong cùng facet và backend dùng terms, document chỉ cần khớp một trong các giá trị (OR). Hãy làm rõ điều này trong API contract.

## 6. Filter aggregation và filters aggregation

### 6.1. Filter aggregation cho một phạm vi

filter aggregation nhận một query và tính aggregation con trên document thỏa điều kiện đó:

~~~json
{
  "aggs": {
    "published_products": {
      "filter": {
        "term": {
          "status": "published"
        }
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_minor"
          }
        }
      }
    }
  }
}
~~~

Response có thể chứa:

~~~json
{
  "aggregations": {
    "published_products": {
      "doc_count": 120,
      "average_price": {
        "value": 1250000.0
      }
    }
  }
}
~~~

doc_count là số document trong phạm vi filter aggregation; average_price.value tính trên các giá trị phù hợp trong phạm vi đó.

### 6.2. Filters aggregation cho nhiều phạm vi có tên

Nếu cần nhiều bucket điều kiện cố định, dùng filters aggregation:

~~~json
{
  "aggs": {
    "price_segments": {
      "filters": {
        "filters": {
          "under_1m": {
            "range": {
              "price_minor": {
                "lt": 1000000
              }
            }
          },
          "1m_to_5m": {
            "range": {
              "price_minor": {
                "gte": 1000000,
                "lt": 5000000
              }
            }
          },
          "5m_plus": {
            "range": {
              "price_minor": {
                "gte": 5000000
              }
            }
          }
        }
      }
    }
  }
}
~~~

Mỗi bucket đếm document thỏa query của bucket. Các khoảng giá được thiết kế nửa mở để không chồng lấn tại ranh giới.

filters aggregation phù hợp cho các nhóm nghiệp vụ đã biết trước như trạng thái đơn hàng, nhóm giá hoặc phân loại thời gian.

### 6.3. Khi nào dùng terms và khi nào dùng filters?

| Aggregation | Dùng khi | Ví dụ |
|---|---|---|
| terms | Muốn lấy các giá trị field phổ biến | Brand, category, tag |
| filter | Một phạm vi điều kiện và aggregation con | Average price cho published |
| filters | Nhiều bucket với query định nghĩa riêng | Nhóm giá, trạng thái |
| global | Cần bỏ qua top-level query rồi tự dựng lại scope | Một thống kê toàn index hoặc so sánh phạm vi nền |

Không dùng filters chỉ để thay terms nếu danh sách giá trị động và số lượng lớn; terms aggregation phù hợp hơn cho facet lấy top values.

## 7. global aggregation: mở rộng khỏi top-level query

### 7.1. global làm gì?

global aggregation bỏ qua top-level query và bắt đầu từ tất cả document trong index scope của search request. Nó chỉ dùng ở top-level aggregation.

~~~json
{
  "query": {
    "term": {
      "category": "phones"
    }
  },
  "aggs": {
    "all_documents": {
      "global": {},
      "aggs": {
        "all_brands": {
          "terms": {
            "field": "brand"
          }
        }
      }
    }
  }
}
~~~

Hits chỉ thuộc category phones. Aggregation all_brands tính brand trên tất cả document trong index scope, kể cả category khác.

### 7.2. global không phải cách tự động giữ filter nền

Vì global bỏ qua query, nó cũng bỏ qua các điều kiện query nền như:

- tenant_id.
- status.
- quyền truy cập.
- language.
- soft-delete.
- điều kiện ngày/giá chung.

Nếu dùng global để tính facet, phải áp dụng lại tất cả điều kiện bắt buộc bên trong một filter aggregation con:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "aggs": {
    "all_tenant_facets": {
      "global": {},
      "aggs": {
        "authorized_scope": {
          "filter": {
            "bool": {
              "filter": [
                { "term": { "tenant_id": "tenant-a" } },
                { "term": { "status": "published" } }
              ]
            }
          },
          "aggs": {
            "brands": {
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
~~~

Ví dụ này lặp lại filter nền để minh họa semantics; trong ứng dụng đa tenant, phải xây lại các điều kiện authorization từ server-side context, không tin vào client. Nếu quên reapply tenant/security filters, aggregation có thể tiết lộ số lượng hoặc metadata của document không được phép truy cập.

### 7.3. So sánh global và post_filter

| Nhu cầu | Cơ chế |
|---|---|
| Hits bị lọc, aggregation vẫn theo query nền | post_filter |
| Một aggregation branch cần thêm điều kiện | filter aggregation |
| Aggregation cần bỏ qua toàn bộ top-level query | global aggregation, sau đó tự áp lại scope cần thiết |
| Mọi hits và aggregations đều phải cùng phạm vi | Top-level query/filter |

Thông thường, faceted navigation chỉ cần post_filter + filter aggregations; không cần global nếu query nền đã chứa điều kiện chung đúng.

## 8. Post Filter và relevance score

post_filter chỉ lọc tập hits sau khi query đã xác định document và score. Nó không cộng điểm, trừ điểm hoặc thay đổi BM25.

Ví dụ:

~~~json
{
  "query": {
    "match": {
      "title": "tai nghe bluetooth"
    }
  },
  "post_filter": {
    "term": {
      "brand": "Samsung"
    }
  },
  "sort": [
    { "_score": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Document phải khớp match query và brand filter mới được trả. Score vẫn đến từ match query. Nếu điều kiện brand cần tham gia ranking hoặc phải lọc cả aggregation, hãy đặt điều kiện đó trong query.bool.filter hoặc dùng scoring/query structure phù hợp.

Điều kiện trong post_filter không phải scoring clause. Không đưa một query match vào post_filter với kỳ vọng nó làm relevance score tăng.

## 9. Post Filter với nested documents

Nếu facet nằm trong nested field, cần phân biệt:

- Nested query dùng để xác định parent document có nested child phù hợp.
- Nested aggregation đi vào tập nested child documents.
- post_filter có thể lọc parent hits sau query.
- Nested filter aggregation có thể giới hạn child documents cho facet.

Ví dụ mapping:

~~~json
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "region": { "type": "keyword" },
          "active": { "type": "boolean" }
        }
      }
    }
  }
}
~~~

Query parent products có offer active:

~~~json
{
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.active": true
        }
      }
    }
  },
  "aggs": {
    "offers_scope": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "active_offers": {
          "filter": {
            "term": {
              "offers.active": true
            }
          },
          "aggs": {
            "regions": {
              "terms": {
                "field": "offers.region"
              }
            }
          }
        }
      }
    }
  }
}
~~~

Nested aggregation đếm nested child documents, không phải parent products. Nếu cần đếm parent product duy nhất theo bucket nested, có thể cần reverse_nested để quay lại parent scope. Kiểm tra kỹ doc_count đang đếm loại document nào.

Với facet self-excluding trên nested data, cần xây nested filter branch cho từng facet và bảo đảm nested path, filter và reverse_nested được đặt đúng cấp. Không áp dụng nguyên xi ví dụ flat fields cho nested arrays.

## 10. Terms aggregation và độ chính xác của bucket count

### 10.1. Terms aggregation phân tán

terms aggregation thường lấy các bucket ứng viên từ từng shard rồi reduce tại coordinating node. Với nhiều shard, top buckets được chọn cục bộ có thể khiến count toàn cục của một bucket không hoàn toàn chính xác nếu shard không gửi đủ ứng viên.

Các trường thường gặp:

- doc_count: số document được báo cho bucket.
- sum_other_doc_count: số document thuộc các bucket không được trả về trong danh sách top buckets.
- doc_count_error_upper_bound: cận trên ước lượng sai số đếm của các bucket khi Elasticsearch có thể tính được.
- show_term_doc_count_error: yêu cầu thêm thông tin sai số theo bucket trong các trường hợp hỗ trợ.

Ví dụ:

~~~json
{
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

shard_size lớn hơn có thể cải thiện độ chính xác của top buckets bằng cách yêu cầu mỗi shard gửi nhiều bucket ứng viên hơn, nhưng tăng memory/network/reduce cost. Nó không phải đảm bảo exact count trong mọi cấu hình.

Nếu nghiệp vụ cần đếm chính xác một tập giá trị đã biết, có thể dùng filters aggregation với từng term cụ thể hoặc thiết kế truy vấn/count phù hợp. Đối với số lượng giá trị duy nhất lớn cần duyệt, cân nhắc composite aggregation thay vì tăng terms size vô hạn.

### 10.2. doc_count của terms trên multi-valued field

Nếu document có nhiều giá trị trong field, document có thể thuộc nhiều bucket khác nhau. Ví dụ một sản phẩm có tags audio và sale, nó có thể được đếm một lần trong bucket audio và một lần trong bucket sale.

Vì vậy, tổng doc_count của tất cả bucket có thể lớn hơn tổng document trong query nền. Đừng cộng bucket counts rồi coi đó là số document duy nhất nếu field multi-valued.

### 10.3. Facet count và hit count có phạm vi khác nhau

Trong post_filter pattern:

- hits.total đếm hits sau post_filter theo total-hit tracking.
- Top-level aggregation đếm document theo query nền.
- Filter aggregation đếm document theo query nền cộng điều kiện filter của branch.
- Nested aggregation đếm nested child documents ở scope nested.

Một API có thể trả hits.total = 2 nhưng category facet có bucket count tổng cộng lớn hơn 2. Điều đó không phải lỗi nếu facet cố ý bỏ qua lựa chọn hiện tại.

## 11. REST lab: Post Filter và self-excluding facets

Lab dùng index riêng và dữ liệu giả. Cần Elasticsearch endpoint HTTPS, API key có quyền tạo index, ghi document và search.

### 11.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_post_filter_facets_010"
~~~

Các giá trị là placeholder. Không commit API key hoặc đưa secret vào URL/log. Nếu index trùng tên đã tồn tại, chọn tên lab khác; không xóa dữ liệu không rõ quyền sở hữu.

### 11.2. Tạo mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "brand": { "type": "keyword" },
        "color": { "type": "keyword" },
        "status": { "type": "keyword" },
        "tenant_id": { "type": "keyword" }
      }
    }
  }'
~~~

### 11.3. Index tám document

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-01"}}
{"product_id":"p-01","title":"Samsung phone black","category":"phones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-02"}}
{"product_id":"p-02","title":"Samsung phone white","category":"phones","brand":"Samsung","color":"white","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-03"}}
{"product_id":"p-03","title":"Apple phone black","category":"phones","brand":"Apple","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-04"}}
{"product_id":"p-04","title":"Samsung tablet black","category":"tablets","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-05"}}
{"product_id":"p-05","title":"Apple tablet white","category":"tablets","brand":"Apple","color":"white","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-06"}}
{"product_id":"p-06","title":"Xiaomi phone black","category":"phones","brand":"Xiaomi","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-07"}}
{"product_id":"p-07","title":"Samsung phone black pro","category":"phones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
{"index":{"_id":"p-08"}}
{"product_id":"p-08","title":"Samsung headphones black","category":"headphones","brand":"Samsung","color":"black","status":"published","tenant_id":"tenant-a"}
NDJSON
~~~

Nếu bulk response báo không có lỗi và cả tám thao tác thành công, _count dự kiến là 8. Tất cả document trong corpus đều thuộc tenant-a và published để tập trung vào semantics facet.

### 11.4. Chạy request có post_filter và self-excluding facets

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 20,
    "track_total_hits": true,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } }
        ]
      }
    },
    "post_filter": {
      "bool": {
        "filter": [
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    },
    "aggs": {
      "categories": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "brand": "Samsung" } },
              { "term": { "color": "black" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "category",
              "size": 20
            }
          }
        }
      },
      "brands": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "category": "phones" } },
              { "term": { "color": "black" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "brand",
              "size": 20
            }
          }
        }
      },
      "colors": {
        "filter": {
          "bool": {
            "filter": [
              { "term": { "category": "phones" } },
              { "term": { "brand": "Samsung" } }
            ]
          }
        },
        "aggs": {
          "values": {
            "terms": {
              "field": "color",
              "size": 20
            }
          }
        }
      }
    }
  }'
~~~

Kết quả kỳ vọng:

**Hits và total:**

- p-01
- p-07
- hits.total.value = 2, relation = eq nếu request hoàn tất bình thường.

**Category facet:**

| Bucket | doc_count |
|---|---:|
| phones | 2 |
| tablets | 1 |
| headphones | 1 |

**Brand facet:**

| Bucket | doc_count |
|---|---:|
| Samsung | 2 |
| Apple | 1 |
| Xiaomi | 1 |

**Color facet:**

| Bucket | doc_count |
|---|---:|
| black | 2 |
| white | 1 |

Nếu hits có 2 document nhưng facet có nhiều bucket với tổng count lớn hơn 2, đó là kết quả đúng theo thiết kế: mỗi facet đang bỏ qua lựa chọn hiện tại của chính nó.

### 11.5. So sánh: đưa tất cả điều kiện vào query

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 20,
    "track_total_hits": true,
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } },
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    },
    "aggs": {
      "brands": {
        "terms": {
          "field": "brand",
          "size": 20
        }
      }
    }
  }'
~~~

Hits vẫn là p-01 và p-07. Nhưng brand aggregation chỉ còn Samsung với doc_count = 2, vì tất cả điều kiện đã giới hạn tập document nền.

Đây là minh chứng trực tiếp vì sao query filter và post_filter không thể thay thế nhau khi thiết kế facet.

### 11.6. So sánh: filter aggregation cho một thống kê

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 0,
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    },
    "aggs": {
      "published_only": {
        "filter": {
          "term": {
            "status": "published"
          }
        },
        "aggs": {
          "by_category": {
            "terms": {
              "field": "category",
              "size": 20
            }
          }
        }
      }
    }
  }'
~~~

Hits không được trả vì size=0. Aggregation published_only chỉ tính document published thuộc tenant-a. Đây là ví dụ filter aggregation giới hạn một nhánh thống kê, không phải post_filter.

### 11.7. Kiểm tra count riêng

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_count" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "filter": [
          { "term": { "tenant_id": "tenant-a" } },
          { "term": { "status": "published" } },
          { "term": { "category": "phones" } },
          { "term": { "brand": "Samsung" } },
          { "term": { "color": "black" } }
        ]
      }
    }
  }'
~~~

Count API trong ví dụ tương đương số hits sau khi áp dụng toàn bộ điều kiện, dự kiến là 2. Count API không có post_filter như một thành phần Search API; khi dùng Count API, đưa mọi điều kiện cần đếm vào query của chính request.

### 11.8. Dọn index lab

Chỉ xóa khi xác nhận index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh này xóa toàn bộ index. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 12. Tích hợp Java và Spring Data Elasticsearch

### 12.1. Tách query nền, selected facets và facet definitions

Ở tầng ứng dụng, nên biểu diễn ba nhóm độc lập:

- **Base constraints:** tenant, quyền truy cập, trạng thái, thời gian chung.
- **Selected facets:** category, brand, color do người dùng chọn.
- **Facet definitions:** mỗi facet có tập selected filters cần bỏ qua chính nó.

Ví dụ model:

~~~java
public record SelectedFacets(
    List<String> categories,
    List<String> brands,
    List<String> colors
) {}

public record FacetCount(
    String value,
    long count
) {}
~~~

Đây là DTO minh họa. Query builder cần dựng:

- Query nền từ base constraints.
- post_filter từ toàn bộ SelectedFacets.
- Category aggregation từ base constraints + brands + colors.
- Brand aggregation từ base constraints + categories + colors.
- Color aggregation từ base constraints + categories + brands.

Không nhận base constraints từ client như dữ liệu có thẩm quyền; tenant và authorization phải lấy từ security context phía server.

### 12.2. Query JSON mà Java client cần tạo

Request tương đương ví dụ lab:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "status": "published" } }
      ]
    }
  },
  "post_filter": {
    "bool": {
      "filter": [
        { "term": { "category": "phones" } },
        { "term": { "brand": "Samsung" } },
        { "term": { "color": "black" } }
      ]
    }
  },
  "aggs": {
    "brands": {
      "filter": {
        "bool": {
          "filter": [
            { "term": { "category": "phones" } },
            { "term": { "color": "black" } }
          ]
        }
      },
      "aggs": {
        "values": {
          "terms": {
            "field": "brand",
            "size": 20
          }
        }
      }
    }
  }
}
~~~

Đoạn JSON rút gọn chỉ minh họa brand facet. Production cần thêm các facet khác và bảo đảm chúng dùng cùng base constraints.

### 12.3. Spring Data Elasticsearch

Spring Data Elasticsearch có abstraction cho query và aggregation, nhưng API builder thay đổi theo phiên bản. Nếu abstraction hiện tại không biểu diễn đầy đủ post_filter hoặc aggregation tree cần thiết, dùng native query/API tương thích hoặc Elasticsearch Java API Client trong repository adapter.

Cần kiểm tra request JSON thực tế được gửi tới cluster:

- query có chỉ chứa base constraints không?
- post_filter có chứa tất cả selected facets không?
- Mỗi facet aggregation có bỏ qua đúng lựa chọn của chính nó không?
- Filter tenant/authorization có được áp dụng trong mọi scope không?
- doc_count đang đếm parent hay nested child documents?
- Bucket ordering/size và sai số terms aggregation có phù hợp không?

Không giả định Pageable hoặc CriteriaQuery tự động tạo semantics self-excluding facets.

### 12.4. API response cho facets

Backend có thể chuẩn hóa response:

~~~json
{
  "items": [
    { "productId": "p-01" },
    { "productId": "p-07" }
  ],
  "total": {
    "value": 2,
    "relation": "eq"
  },
  "facets": {
    "categories": [
      { "value": "phones", "count": 2 },
      { "value": "tablets", "count": 1 },
      { "value": "headphones", "count": 1 }
    ],
    "brands": [
      { "value": "Samsung", "count": 2 },
      { "value": "Apple", "count": 1 },
      { "value": "Xiaomi", "count": 1 }
    ],
    "colors": [
      { "value": "black", "count": 2 },
      { "value": "white", "count": 1 }
    ]
  }
}
~~~

Đây là API contract ứng dụng minh họa, không phải response JSON nguyên bản của Elasticsearch. Backend chịu trách nhiệm chuyển bucket aggregations thành cấu trúc ổn định cho frontend.

## 13. Hiệu năng và vận hành

### 13.1. Post_filter không miễn phí

post_filter làm thay đổi tập hits được trả nhưng Elasticsearch vẫn cần tính aggregation trên tập document nền. Nếu query nền quá rộng, aggregation có thể phải xử lý nhiều document hơn so với trường hợp đưa mọi filter vào query.

Đây là trade-off có chủ đích: facet cần thấy lựa chọn thay thế nên aggregation phải tính trên phạm vi rộng hơn hits.

### 13.2. Đặt điều kiện nền càng sớm càng tốt

Các điều kiện áp dụng cho mọi facet nên ở top-level query:

- Tenant và authorization.
- Trạng thái được phép.
- Loại document.
- Phạm vi dữ liệu chung.
- Query full-text hoặc vector retrieval phù hợp.

Điều này giúp giới hạn tập nền cho cả hits và aggregations. Không đặt điều kiện bảo mật trong một nhánh aggregation riêng hoặc chỉ trong post_filter.

### 13.3. Giữ facet aggregation vừa đủ

- Chỉ tạo các facet thực sự hiển thị.
- Đặt terms.size phù hợp với số lựa chọn UI cần.
- Cân nhắc shard_size khi cần cải thiện độ chính xác top buckets.
- Không tạo hàng trăm aggregation branches giống nhau nếu UI không sử dụng.
- Dùng filters aggregation cho các nhóm cố định.
- Dùng composite aggregation khi cần duyệt nhiều bucket thay vì yêu cầu terms size rất lớn.
- Theo dõi bucket count, memory, reduce time và response bytes.

### 13.4. Query filter và request cache

Filter context có thể tận dụng query cache trong điều kiện phù hợp, nhưng không phải mọi filter đều luôn được cache. Request cache có semantics khác và thường hữu ích cho aggregation-only request lặp lại, chẳng hạn size: 0.

Post_filter không tự biến aggregation thành cache hit. Nếu selected filters thay đổi liên tục, request có thể ít được tái sử dụng. Benchmark bằng query pattern thực tế.

### 13.5. Shard và distributed aggregation

Terms aggregation được phân phối qua các shard. Khi cardinality lớn hoặc shard phân bố dữ liệu lệch, top buckets và doc_count có thể có sai số. Kiểm tra:

- doc_count_error_upper_bound.
- sum_other_doc_count.
- shard_size.
- Số shard tham gia.
- Shard skew.
- Latency của reduce phase.

Đừng coi mỗi bucket count là exact chỉ vì response không có lỗi HTTP.

### 13.6. Tránh lặp lại cùng một filter quá nhiều

Trong self-excluding facets, mỗi facet có filter riêng. Với nhiều facet, request có thể lặp các điều kiện. Điều này là cần thiết cho semantics, nhưng số nhánh aggregation tăng theo số facet.

Thiết kế query builder để tái sử dụng định nghĩa filter ở code ứng dụng, giữ JSON rõ ràng và test từng nhánh. Đừng tạo script scoring để thay một filter aggregation đơn giản.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chọn brand Samsung khiến facet brand chỉ còn Samsung | Brand filter đặt trong top-level query | Đưa selected brand vào post_filter và loại khỏi brand facet filter |
| Facet vẫn bị thu hẹp bởi tất cả lựa chọn | Filter aggregation branch áp dụng nhầm chính facet đó | Kiểm tra danh sách self-excluded filters |
| Hits không bị lọc theo selected facets | Chỉ khai báo filter aggregations, thiếu post_filter | Thêm post_filter chứa toàn bộ lựa chọn |
| Aggregation thấy dữ liệu tenant khác | Dùng global rồi quên reapply tenant filter | Reapply authorization scope trong global branch |
| Hits total khác bucket count | Hai phạm vi có chủ đích khác nhau | Giải thích semantics trong API/UI |
| Filter aggregation làm thay đổi hits | Hiểu nhầm aggregation filter là query filter | Nhớ aggregation branch chỉ ảnh hưởng bucket con |
| doc_count lớn hơn số parent product | Nested aggregation đếm child documents | Dùng reverse_nested nếu cần parent count |
| Bucket top bị thiếu hoặc count lệch | Terms aggregation phân tán, shard_size thấp | Kiểm tra error bound, tăng shard_size hoặc dùng cách exact phù hợp |
| Tổng bucket count lớn hơn total hits | Field multi-valued hoặc facet scopes khác nhau | Không cộng bucket như document duy nhất |
| Post_filter làm query chậm | Aggregation phải xử lý tập nền rộng | Giới hạn base query, tối ưu aggregation và shard |
| Global aggregation lộ số liệu | Không áp lại filter bảo mật | Tạo authorized scope từ server-side context |
| Facet multi-select trả count sai | Nhầm OR trong facet với AND giữa facets | Chốt semantics và dùng terms/bool đúng |
| Count API không phản ánh post_filter | Count API không có post_filter | Đưa mọi điều kiện cần đếm vào query |

### 14.1. Trình tự chẩn đoán

1. Xác định tập document nền của top-level query.
2. Xác định tập hits sau post_filter.
3. Với từng facet, liệt kê filter branch cần áp dụng và điều kiện cần bỏ qua.
4. Kiểm tra bucket doc_count ở đúng aggregation scope.
5. Kiểm tra tenant/authorization filters trong query và mọi global branch.
6. Xác minh nested path nếu facet nằm trong nested fields.
7. Đọc terms error bound và sum_other_doc_count.
8. So sánh hit IDs và bucket counts với dữ liệu fixture nhỏ.
9. Profile/benchmark khi query nền hoặc aggregation branch quá rộng.

## 15. Bài tập tự kiểm tra

1. query.bool.filter khác post_filter ở điểm nào?
2. Vì sao post_filter không làm thay đổi top-level aggregation?
3. Nếu brand=Samsung nằm trong top-level query, facet brand còn hiển thị Apple không?
4. Thiết kế self-excluding facets cho category, brand, color khi cả ba đều được chọn.
5. Trong ví dụ p-01 đến p-08, vì sao hits chỉ có hai document nhưng category facet có ba bucket?
6. Filter aggregation khác filters aggregation thế nào?
7. Khi nào cần global aggregation?
8. Vì sao global aggregation có thể làm lộ dữ liệu tenant nếu quên reapply filter?
9. hits.total và aggregation doc_count có nhất thiết bằng nhau không?
10. terms aggregation có thể có sai số distributed count như thế nào?
11. shard_size tác động tới độ chính xác và chi phí ra sao?
12. Vì sao tổng doc_count trên multi-valued field có thể lớn hơn tổng document?
13. Nested aggregation đang đếm nested child hay parent document?
14. Khi nào cần reverse_nested?
15. Vì sao Count API không thể nhận semantics post_filter?
16. Thiết kế query có query nền tenant/status, post_filter ba facet và ba filter aggregations tự loại trừ.
17. Viết test kiểm tra hits p-01/p-07 và bucket counts category/brand/color.
18. Đề xuất cách đo latency và memory khi số facet tăng từ 3 lên 12.

## 16. Checklist trước khi phát hành faceted search

- [ ] Đã phân biệt base query, post_filter và aggregation filters.
- [ ] Tenant, authorization, status và soft-delete nằm trong query nền tin cậy.
- [ ] Selected facets ảnh hưởng hits qua post_filter.
- [ ] Mỗi facet aggregation loại bỏ lựa chọn hiện tại của chính facet đó.
- [ ] Các facet khác vẫn được áp dụng trong branch aggregation tương ứng.
- [ ] Multi-select trong một facet có semantics OR/AND rõ ràng.
- [ ] Không dùng post_filter với kỳ vọng thay đổi aggregation buckets.
- [ ] Không dùng filter aggregation với kỳ vọng lọc search hits.
- [ ] Global aggregation chỉ dùng khi thật sự cần và có reapply authorized scope.
- [ ] Nested facets dùng đúng nested path và hiểu doc_count scope.
- [ ] Terms aggregation có size/shard_size phù hợp.
- [ ] Đọc doc_count_error_upper_bound và sum_other_doc_count khi cần.
- [ ] Không coi mọi terms bucket count là exact mặc định.
- [ ] API response phân biệt hits total với facet counts.
- [ ] Có fixture test với hit IDs và bucket counts kỳ vọng.
- [ ] Đã benchmark query nền, từng aggregation branch và số shard.
- [ ] Response chỉ trả facets và buckets UI sử dụng.
- [ ] Có kiểm thử tenant isolation cho mọi facet, kể cả global aggregation.

## 17. Tài liệu tham khảo chính thức

- [Elasticsearch — Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results): lọc search hits sau khi aggregations được tính.
- [Elasticsearch — Filter aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filter-aggregation): giới hạn phạm vi một aggregation branch.
- [Elasticsearch — Filters aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-filters-aggregation): nhiều bucket với filter định nghĩa riêng.
- [Elasticsearch — Global aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-global-aggregation): bỏ qua top-level query.
- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): top buckets, shard_size và doc_count error.
- [Elasticsearch — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregation trên nested documents.
- [Elasticsearch — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): quay từ nested scope về parent scope.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): query, post_filter, aggregations và response.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): duyệt bucket theo trang.

**Ghi nhớ:** query nền giới hạn cả hits và aggregations; post_filter chỉ thu hẹp hits sau khi aggregation được tính; filter aggregation chỉ giới hạn nhánh thống kê của nó. Với faceted navigation, hãy đặt lựa chọn hiện tại vào post_filter và xây mỗi facet aggregation với các lựa chọn còn lại, đồng thời luôn giữ tenant và authorization trong phạm vi query tin cậy.
