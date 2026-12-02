# Context suggester theo danh mục và vị trí trong Elasticsearch

## 1. Bài toán gợi ý tìm kiếm có ngữ cảnh

Một ô tìm kiếm địa điểm thường phải phản hồi ngay khi người dùng mới nhập vài ký tự. Nếu người dùng gõ `ca`, ứng dụng có thể gợi ý quán cà phê, cửa hàng tiện lợi, cây ATM hoặc địa điểm du lịch. Danh sách phù hợp còn phụ thuộc vào vị trí hiện tại: người ở Quận 1 cần thấy những địa điểm gần đó trước, trong khi người ở Thủ Đức cần một danh sách khác.

Autocomplete thông thường chỉ xét tiền tố văn bản. Nó không tự hiểu danh mục nghiệp vụ hoặc vị trí của người dùng. Elasticsearch cung cấp **Context Suggester**, một khả năng mở rộng của `completion` suggester, để gắn ngữ cảnh vào từng gợi ý rồi lọc hoặc tăng điểm gợi ý dựa trên ngữ cảnh được gửi khi truy vấn.

Bài học này tập trung vào hai loại context:

- **Category context**: gắn gợi ý với danh mục như `cafe`, `restaurant`, `hospital`, `atm`.
- **Geo context**: gắn gợi ý với một hoặc nhiều vị trí địa lý, sau đó truy vấn theo vùng geohash quanh một điểm.

Nội dung thuộc chương **Gợi ý tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Context Suggester là một kỹ thuật phục vụ autocomplete theo ngữ cảnh trong luồng tìm kiếm đó.

Sau bài học, bạn có thể khai báo context mapping, index dữ liệu gợi ý, truy vấn theo category và location, điều chỉnh boost, đọc kết quả và xác định khi nào cần dùng truy vấn tìm kiếm thông thường thay cho completion suggester.

## 2. Completion suggester và Context Suggester

`completion` suggester được thiết kế cho chức năng autocomplete và search-as-you-type. Nó tối ưu tra cứu tiền tố bằng cấu trúc dữ liệu chuyên biệt được lưu trong bộ nhớ. Cấu trúc này giúp tra cứu nhanh nhưng cần tài nguyên để xây dựng và lưu giữ.

Ví dụ một document có thể cung cấp các input:

```json
{
  "suggest": {
    "input": [
      "Coffee House",
      "Coffee House Nguyen Hue",
      "Cafe Nguyen Hue"
    ],
    "weight": 12
  }
}
```

Khi người dùng nhập `cof`, completion suggester có thể trả về các input bắt đầu bằng tiền tố tương ứng. `weight` giúp ưu tiên gợi ý có giá trị cao hơn trong thứ tự kết quả.

Context Suggester bổ sung điều kiện ngữ cảnh cho completion field:

| Khả năng | Completion suggester | Context Suggester |
|---|---|---|
| Gợi ý theo tiền tố | Có | Có |
| Điểm trọng số của input | Có | Có |
| Lọc theo danh mục | Không có context | Có, qua `category` |
| Lọc/tăng điểm theo vị trí | Không có context | Có, qua `geo` |
| Cấu trúc dữ liệu | Completion | Completion kèm context mapping |

Context Suggester không phải một loại field độc lập. Bạn vẫn khai báo field kiểu `completion`, sau đó cấu hình các context mapping dưới thuộc tính `contexts`.

Không nên nhầm completion suggester với term hoặc phrase suggester. Completion phục vụ điều hướng và autocomplete theo tiền tố. Term và phrase suggester phù hợp hơn cho đề xuất sửa lỗi chính tả hoặc cụm từ gần giống.

## 3. Mô hình hoạt động

Một luồng gợi ý theo danh mục và vị trí gồm bốn bước:

1. Ứng dụng lưu input gợi ý cùng category và location của document.
2. Elasticsearch xây dựng completion index và gắn các context đã khai báo với từng input.
3. Khi người dùng nhập tiền tố, ứng dụng gửi prefix cùng các context muốn áp dụng.
4. Elasticsearch trả về các option phù hợp với prefix và context, kèm điểm gợi ý.

```mermaid
flowchart TD
    A["Document địa điểm"] --> B["Completion input"]
    A --> C["Category context"]
    A --> D["Geo context"]
    B --> E["Completion index"]
    C --> E
    D --> E
    F["Prefix từ người dùng"] --> H["Context suggester"]
    G["Danh mục và vị trí hiện tại"] --> H
    E --> H
    H --> I["Danh sách gợi ý"]
```

Ví dụ document một quán cà phê có input `Coffee House`, category `cafe` và tọa độ của quán. Khi người dùng gõ `cof`, ứng dụng có thể yêu cầu các gợi ý thuộc danh mục quán cà phê và gần vị trí người dùng.

Context được gắn với completion input tại thời điểm lập chỉ mục. Nếu category hoặc vị trí của địa điểm thay đổi, cần cập nhật document để completion index phản ánh context mới.

## 4. Hai loại context được hỗ trợ

Mỗi context mapping có một tên duy nhất và một kiểu:

| Type | Giá trị context | Mục đích |
|---|---|---|
| `category` | Chuỗi hoặc danh sách chuỗi | Phân loại gợi ý theo loại địa điểm, nhãn, thương hiệu hoặc nhóm nghiệp vụ. |
| `geo` | Geo point hoặc geohash | Gắn gợi ý với vị trí và truy vấn theo vùng geohash quanh một tọa độ. |

Một completion field có thể khai báo nhiều context mapping. Elasticsearch giới hạn tối đa 10 context mapping cho một completion field. Mỗi mapping cần có tên riêng để có thể gửi giá trị tương ứng khi index và query.

Với context-enabled completion field, context là thành phần bắt buộc trong thao tác index và query. Hãy thiết kế schema và payload ngay từ đầu để tránh trường hợp document không có đủ dữ liệu ngữ cảnh.

## 5. Khai báo mapping cho category và geo context

Ví dụ dưới đây tạo index `places-suggest-003`. Mỗi địa điểm có tên, danh mục, vị trí và completion field `suggest`.

```http
PUT /places-suggest-003
{
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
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
      "location": {
        "type": "geo_point"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "place_type",
            "type": "category",
            "path": "category"
          },
          {
            "name": "location",
            "type": "geo",
            "path": "location",
            "precision": "5km"
          }
        ]
      }
    }
  }
}
```

Giải thích:

- `suggest` là field completion dùng để tạo các input autocomplete.
- Context `place_type` đọc giá trị từ field `category`.
- Context `location` đọc tọa độ từ field `location`.
- `location` có kiểu `geo_point`, phù hợp với context địa lý.
- `precision` cấu hình độ phân giải geohash ở thời điểm index.

Khi khai báo `path`, Elasticsearch lấy context từ field tương ứng trong document. Cách này giúp ứng dụng tránh lặp lại category và tọa độ bên trong mỗi đối tượng suggest.

Kiểm tra mapping sau khi tạo:

```http
GET /places-suggest-003/_mapping
```

Lưu ý: mapping của field đã tồn tại không thể tùy ý đổi từ kiểu dữ liệu cũ sang một cấu trúc context khác. Nếu cần thay đổi cách khai báo context, hãy tạo index mới, index lại dữ liệu và chuyển alias theo quy trình triển khai của ứng dụng.

## 6. Index document có category và location

Với mapping dùng `path`, document có thể được index như sau:

```http
PUT /places-suggest-003/_doc/cafe-001?refresh=wait_for
{
  "place_id": "cafe-001",
  "name": "Coffee House Nguyen Hue",
  "category": ["cafe", "food"],
  "location": {
    "lat": 10.7732,
    "lon": 106.7031
  },
  "suggest": {
    "input": [
      "Coffee House Nguyen Hue",
      "Coffee House",
      "Cafe Nguyen Hue"
    ],
    "weight": 15
  }
}
```

Một document nhà hàng:

```http
PUT /places-suggest-003/_doc/restaurant-001?refresh=wait_for
{
  "place_id": "restaurant-001",
  "name": "Saigon Kitchen",
  "category": ["restaurant", "food"],
  "location": {
    "lat": 10.7750,
    "lon": 106.7018
  },
  "suggest": {
    "input": [
      "Saigon Kitchen",
      "Kitchen Saigon"
    ],
    "weight": 10
  }
}
```

Một document bệnh viện:

```http
PUT /places-suggest-003/_doc/hospital-001?refresh=wait_for
{
  "place_id": "hospital-001",
  "name": "City Medical Center",
  "category": ["hospital", "health"],
  "location": {
    "lat": 10.7800,
    "lon": 106.6950
  },
  "suggest": {
    "input": [
      "City Medical Center",
      "Medical Center"
    ],
    "weight": 20
  }
}
```

Các tọa độ chỉ dùng làm dữ liệu minh họa cho lab, không đại diện ranh giới hoặc địa chỉ chính thức.

Do mapping đã khai báo `path`, Elasticsearch lấy `category` và `location` để gắn context cho suggest input. Khi document có nhiều category, các giá trị đó đều được liên kết với gợi ý.

Kiểm tra document đã index:

```http
GET /places-suggest-003/_search
{
  "query": {
    "match_all": {}
  }
}
```

## 7. Category context: lọc theo danh mục

Category context gắn một hoặc nhiều chuỗi danh mục với suggestion. Khi truy vấn, bạn có thể yêu cầu gợi ý thuộc một hoặc nhiều category.

Ví dụ tìm địa điểm có tiền tố `cof` thuộc nhóm `cafe`:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": ["cafe"]
        }
      }
    }
  }
}
```

Trong truy vấn:

- `prefix` là phần văn bản người dùng đã nhập.
- `field` chỉ completion field.
- `size` là số gợi ý tối đa.
- `contexts.place_type` cung cấp danh mục dùng để lọc hoặc tăng điểm.

Có thể truyền nhiều category:

```json
{
  "place_type": ["cafe", "restaurant"]
}
```

Các category được truyền trong cùng một category context được gộp theo phép OR (disjunction). Nghĩa là suggestion có ít nhất một giá trị category phù hợp có thể được xét. Nếu muốn tìm suggestion thuộc một trong các nhóm `cafe` hoặc `restaurant`, cách khai báo này phù hợp.

### 7.1. Category prefix

Category context hỗ trợ tùy chọn `prefix` trong một context clause. Khi bật, giá trị category được xem như tiền tố. Ví dụ:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": [
            {
              "context": "rest",
              "prefix": true
            }
          ]
        }
      }
    }
  }
}
```

Tùy chọn này hữu ích khi taxonomy có các nhãn cùng tiền tố. Không nên dùng category prefix như một giải pháp thay thế cho việc chuẩn hóa danh mục; giá trị context vẫn cần được quản lý nhất quán.

## 8. Geo context: lọc theo vị trí

Geo context liên kết suggestion với một hoặc nhiều vị trí. Elasticsearch mã hóa tọa độ thành geohash ở độ phân giải đã cấu hình. Khi query, tọa độ người dùng được mã hóa tương tự để tìm các suggestion nằm trong vùng geohash tương ứng.

Ví dụ tìm địa điểm có tiền tố `cof` quanh vị trí người dùng:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "nearby-place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "location": {
            "lat": 10.7769,
            "lon": 106.7009
          }
        }
      }
    }
  }
}
```

Context `location` lấy vị trí hiện tại của người dùng. Elasticsearch dùng geohash để xác định vùng cần xét, thay vì tính khoảng cách chính xác từ từng địa điểm đến người dùng.

Geo context có thể nhận một geo point hoặc geohash string. Với geo point, cấu trúc thường dùng là `lat` và `lon`. Thứ tự này khác mảng GeoJSON vốn dùng `[longitude, latitude]`; hãy chú ý định dạng ở từng API.

### 8.1. Index nhiều vị trí cho một suggestion

Một suggestion có thể được gắn với nhiều vị trí. Ví dụ một dịch vụ có nhiều chi nhánh hoặc một thương hiệu có nhiều điểm bán:

```json
{
  "suggest": {
    "input": "Coffee House",
    "contexts": {
      "location": [
        {
          "lat": 10.7732,
          "lon": 106.7031
        },
        {
          "lat": 10.7800,
          "lon": 106.6950
        }
      ]
    }
  }
}
```

Khi dùng cách index context tường minh như trên, mapping không khai báo `path` cho context `location`. Nếu đã cấu hình `path`, Elasticsearch có thể lấy context từ field nguồn; không nên vô tình gửi thêm context trùng lặp mà không hiểu cách chúng được hợp nhất.

## 9. Kết hợp category và geo context

Một completion field có thể có cả context danh mục và context địa lý. Truy vấn minh họa:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "nearby-cafe-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": ["cafe"],
          "location": {
            "lat": 10.7769,
            "lon": 106.7009,
            "precision": "10km"
          }
        }
      }
    }
  }
}
```

Truy vấn cung cấp hai context theo hai tên mapping đã khai báo. Đây là cách tích hợp category và geo context trong cùng completion request.

**Điểm cần thiết kế cẩn thận:** Context Suggester không phải một biểu thức `bool.filter` tổng quát. Nhiều category trong cùng một context được gộp theo OR; các context được thêm vào completion index cũng mang tính cộng dồn. Không nên giả định rằng việc gửi hai context mapping khác tên luôn biểu diễn điều kiện AND nghiêm ngặt như “phải vừa thuộc category cafe vừa nằm trong vùng địa lý”. Hãy xác minh hành vi với bộ dữ liệu nhỏ trên đúng phiên bản Elasticsearch đang chạy.

Nếu nghiệp vụ yêu cầu tất cả điều kiện phải đúng, có thể chọn một trong các cách sau:

- Tạo một context category tổng hợp tại thời điểm index, chẳng hạn `cafe|district-1`, rồi query theo khóa tổng hợp. Cách này phù hợp khi các tổ hợp danh mục và vùng được xác định trước.
- Dùng completion suggester để lấy candidate pool, sau đó áp dụng kiểm tra nghiệp vụ ở tầng ứng dụng. Cần lấy đủ candidate và chấp nhận rằng lọc sau có thể khiến danh sách cuối ít hơn `size`.
- Dùng truy vấn `_search` thông thường với `bool.filter` kết hợp prefix search và `geo_distance` khi cần điều kiện AND chính xác hoặc bán kính thật.

Với bài toán “quán cà phê gần người dùng”, nếu chỉ cần ưu tiên autocomplete theo vùng geohash thì Context Suggester phù hợp. Nếu yêu cầu “category phải là cafe AND cách người dùng không quá 2 km AND tenant phải khớp”, hãy mô hình hóa điều kiện chặt chẽ bằng truy vấn/filter thích hợp.

## 10. Boost gợi ý theo category và geo context

Context query có thể dùng `boost` để tăng điểm suggestion phù hợp. Điểm cuối được tính dựa trên weight của suggestion và boost của context khớp. Mặc định boost bằng `1`.

Ví dụ ưu tiên quán cà phê hơn nhà hàng:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "sa",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "place_type": [
            {
              "context": "cafe",
              "boost": 2
            },
            {
              "context": "restaurant",
              "boost": 1
            }
          ]
        }
      }
    }
  }
}
```

Một ví dụ geo context dùng boost:

```http
POST /places-suggest-003/_search
{
  "suggest": {
    "nearby-place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "location": [
            {
              "context": {
                "lat": 10.7769,
                "lon": 106.7009
              },
              "boost": 2
            }
          ]
        }
      }
    }
  }
}
```

Boost là hệ số nhân điểm, không phải khoảng cách. Nếu một suggestion khớp nhiều context, điểm cuối được tính theo điểm lớn nhất được tạo ra bởi các context khớp; không nên mặc định các boost sẽ cộng dồn.

Có thể dùng `weight` khi index để biểu diễn mức ưu tiên nền, sau đó dùng `boost` khi query để thay đổi ưu tiên theo người dùng hoặc ngữ cảnh phiên tìm kiếm.

## 11. Category context tổng hợp khi cần điều kiện AND

Nếu yêu cầu nghiệp vụ cần một tổ hợp cụ thể, có thể tạo category context tổng hợp. Ví dụ thay vì lưu category riêng là `cafe` và khu vực riêng là `district-1`, ứng dụng tạo một khóa như `cafe|district-1`.

Mapping:

```http
PUT /places-composite-suggest
{
  "mappings": {
    "properties": {
      "category_area": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "category_area",
            "type": "category",
            "path": "category_area"
          }
        ]
      }
    }
  }
}
```

Document:

```http
PUT /places-composite-suggest/_doc/1?refresh=wait_for
{
  "category_area": [
    "cafe|district-1",
    "food|district-1"
  ],
  "suggest": {
    "input": ["Coffee House Nguyen Hue"],
    "weight": 10
  }
}
```

Query:

```http
POST /places-composite-suggest/_search
{
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 10,
        "contexts": {
          "category_area": ["cafe|district-1"]
        }
      }
    }
  }
}
```

Cách này biến nhiều điều kiện đã biết thành một khóa category duy nhất. Tuy nhiên, nếu vị trí thay đổi liên tục và vùng được tính động theo geohash, số lượng tổ hợp có thể tăng nhanh. Hãy cân nhắc cardinality, chi phí index và tần suất cập nhật trước khi chọn mô hình tổng hợp.

## 12. Geo precision và giới hạn của geohash

Tham số `precision` xác định độ phân giải geohash. Có thể cấu hình bằng:

- Một số nguyên từ `1` đến `12` biểu diễn độ dài geohash.
- Một khoảng cách như `5m`, `1km`, `10km`, được quy đổi thành mức precision tương ứng.

Precision càng cao thì ô geohash càng nhỏ. Precision thấp tạo ô lớn hơn và có thể bao phủ khu vực rộng hơn.

Có hai nơi cấu hình precision:

- **Index-time precision** trong context mapping: giới hạn mức precision tối đa mà query có thể sử dụng.
- **Query-time precision** trong geo context clause: chọn mức precision để mã hóa điểm truy vấn.

Precision ở query không thể vượt quá mức tối đa được khai báo lúc index. Nếu không chỉ định precision khi query, Elasticsearch dùng mức precision của index-time mapping.

Điều rất quan trọng: `precision: "10km"` không có nghĩa là “lọc chính xác các địa điểm cách điểm truy vấn tối đa 10 km”. Nó chọn độ phân giải ô geohash đại diện cho kích thước gần mức đó. Một địa điểm ở ngoài ô nhưng rất gần điểm truy vấn vẫn có thể không được khớp; một địa điểm ở trong ô có thể cách điểm truy vấn xa hơn bán kính mà người dùng nghĩ tới.

Do đó:

- Dùng geo context để lọc/boost gợi ý theo vùng địa lý xấp xỉ.
- Dùng `geo_distance` khi cần kiểm tra bán kính thực.
- Điều chỉnh precision và kiểm thử ở ranh giới giữa các ô.
- Không trình bày precision như một cam kết khoảng cách chính xác cho người dùng.

### 12.1. Neighbour geohashes

Geo context hỗ trợ `neighbours` để xét các geohash lân cận ở những precision được chỉ định. Cơ chế này giúp giảm trường hợp điểm gần nhau nhưng nằm hai phía của ranh giới ô geohash.

Ví dụ:

```json
{
  "location": [
    {
      "context": {
        "lat": 10.7769,
        "lon": 106.7009
      },
      "precision": "5km",
      "neighbours": ["5km", "10km"]
    }
  ]
}
```

Neighbour có thể làm phạm vi match rộng hơn và tăng số candidate. Hãy cân bằng giữa khả năng bao phủ, độ chính xác cảm nhận và số lượng kết quả. Không nên thêm mọi neighbour ở mọi precision nếu chưa đo hiệu quả.

## 13. Lấy context từ field hay gửi context tường minh?

Có hai cách gắn context cho suggestion.

| Cách | Mapping | Index document | Phù hợp khi |
|---|---|---|---|
| Dùng `path` | Context khai báo `path` trỏ tới field nguồn | Chỉ gửi input/weight; context đọc từ document | Category và location đã có sẵn trong document. |
| Gửi tường minh | Context không khai báo `path` | Gửi thêm `contexts` bên trong suggest object | Context là metadata riêng của từng suggestion input. |

Ví dụ mapping tường minh:

```json
{
  "suggest": {
    "type": "completion",
    "contexts": [
      {
        "name": "place_type",
        "type": "category"
      },
      {
        "name": "location",
        "type": "geo",
        "precision": "5km"
      }
    ]
  }
}
```

Ví dụ index tường minh:

```json
{
  "suggest": {
    "input": "Coffee House",
    "weight": 15,
    "contexts": {
      "place_type": ["cafe", "food"],
      "location": [
        {
          "lat": 10.7732,
          "lon": 106.7031
        }
      ]
    }
  }
}
```

Nếu context mapping tham chiếu một field bằng `path` mà request index cũng truyền context tường minh, Elasticsearch có thể index suggestion với cả hai tập giá trị. Chỉ sử dụng cách kết hợp này khi chủ động muốn hành vi đó.

## 14. Đọc response và tối ưu payload

Response completion suggester có cấu trúc trong khóa `suggest`. Mỗi suggestion entry chứa văn bản prefix, offset, length và danh sách `options`.

Ví dụ response rút gọn:

```json
{
  "suggest": {
    "nearby-cafe-suggestion": [
      {
        "text": "cof",
        "offset": 0,
        "length": 3,
        "options": [
          {
            "text": "Coffee House Nguyen Hue",
            "_index": "places-suggest-003",
            "_id": "cafe-001",
            "_score": 30.0
          }
        ]
      }
    ]
  }
}
```

Các trường đáng chú ý:

- `text`: input gợi ý đã khớp.
- `_index`, `_id`: index và document tạo ra option.
- `_score`: điểm gợi ý sau khi áp dụng weight và context boost.
- `_source`: dữ liệu document có thể được trả về mặc định.

Khi dùng `_search`, có thể lọc source để giảm dữ liệu trả về:

```http
POST /places-suggest-003/_search
{
  "_source": ["place_id", "name", "category", "location"],
  "suggest": {
    "place-suggestion": {
      "prefix": "cof",
      "completion": {
        "field": "suggest",
        "size": 5,
        "skip_duplicates": true,
        "contexts": {
          "place_type": ["cafe"]
        }
      }
    }
  }
}
```

`skip_duplicates` loại các suggestion trùng văn bản trong kết quả. Tùy chọn này hữu ích khi nhiều document cùng cung cấp một input. Nếu dùng endpoint `_suggest`, source filtering không được hỗ trợ theo cách như `_search`; dùng suggest trong search API khi cần kiểm soát source payload.

## 15. Phân biệt gợi ý địa lý với truy vấn khoảng cách

Geo context hoạt động trên geohash và vùng được mã hóa. Nó không phải phép tính khoảng cách chính xác theo mét. Khi yêu cầu nghiệp vụ cần giới hạn bán kính, hãy dùng truy vấn địa lý thông thường.

Ví dụ tìm địa điểm trong bán kính 2 km và thuộc danh mục cafe:

```http
POST /places-suggest-003/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "cafe"
          }
        },
        {
          "geo_distance": {
            "distance": "2km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  }
}
```

Truy vấn này có semantics rõ ràng hơn cho yêu cầu category AND bán kính. Để tạo autocomplete bằng truy vấn thông thường, có thể kết hợp prefix query trên field phù hợp, `search_as_you_type` hoặc `match_phrase_prefix` tùy cấu trúc dữ liệu và chất lượng cần đạt.

| Nhu cầu | Hướng triển khai |
|---|---|
| Autocomplete rất nhanh theo tiền tố | Completion suggester |
| Autocomplete theo category hoặc vùng geohash | Context Suggester |
| Khoảng cách chính xác theo bán kính | `geo_distance` |
| Nhiều điều kiện AND/OR phức tạp | `bool.filter` và truy vấn search thông thường |
| Sửa lỗi chính tả | Term hoặc phrase suggester |
| Tìm kiếm toàn văn có relevance | Query DSL trên field text |

## 16. Hiệu năng và thiết kế dữ liệu

Completion index được lưu trong bộ nhớ để tra cứu nhanh. Vì vậy, số lượng input, số context mapping, cardinality của context và số shard đều ảnh hưởng đến chi phí tài nguyên.

Một số nguyên tắc:

- **Chỉ index input có giá trị**: không đưa mô tả dài, nội dung SEO hoặc toàn bộ địa chỉ nhiều biến thể vào completion field nếu không cần.
- **Giới hạn số input**: mỗi input bổ sung làm tăng kích thước cấu trúc completion.
- **Chuẩn hóa category**: dùng mã category ổn định như `cafe`, `restaurant`, tránh nhiều biến thể chữ hoa/thường hoặc cách viết.
- **Kiểm soát cardinality**: context có quá nhiều giá trị duy nhất làm tăng kích thước index.
- **Chọn precision có chủ đích**: geohash quá chi tiết có thể tạo nhiều context; geohash quá thô trả về vùng quá rộng.
- **Đo heap và index stats**: theo dõi tài nguyên completion index sau khi nạp dữ liệu thật.
- **Tối ưu số shard dựa trên tải**: completion query qua nhiều shard có thêm giai đoạn tổng hợp và fetch. Một shard có thể nhanh hơn cho completion, nhưng nếu heap trên shard quá cao thì vẫn cần chia shard theo quy mô index.
- **Đặt size vừa đủ**: trả hàng trăm suggestion cho một lần gõ thường làm tăng chi phí xử lý phía server và client.

Có thể xem thống kê index:

```http
GET /places-suggest-003/_stats/completion
```

Hãy đo latency ở các prefix ngắn và phổ biến, vì những prefix như `a`, `ca` thường có nhiều candidate hơn các prefix dài. Benchmark cả trường hợp có category context, geo context và nhiều context cùng lúc.

## 17. Bảo mật và phân vùng dữ liệu

Context Suggester giúp lọc hoặc boost suggestion theo metadata, nhưng không thay thế cơ chế phân quyền và kiểm soát truy cập của ứng dụng.

Với hệ thống nhiều tenant:

- Xác thực người dùng trước khi tạo suggest request.
- Xác định tenant từ session hoặc token phía server, không tin tenant do client tự gửi.
- Nếu dùng tenant làm context, hãy thiết kế context mapping và query bắt buộc phù hợp.
- Không trả source chứa dữ liệu nhạy cảm nếu UI chỉ cần tên và mã địa điểm.
- Kiểm thử trường hợp thiếu context, sai context và truy cập chéo tenant.
- Giới hạn quyền đọc index theo vai trò ứng dụng.

Không coi context là ranh giới bảo mật duy nhất. Nếu dữ liệu phải được cô lập nghiêm ngặt, hãy cân nhắc index/alias theo tenant hoặc truy vấn thông thường có filter và quyền truy cập được kiểm soát ở server.

## 18. Cập nhật và xóa suggestion

Completion suggestions được cập nhật gần thời gian thực. Document mới hoặc document đã sửa cần được refresh trước khi gợi ý mới xuất hiện trong search.

Cập nhật category hoặc vị trí:

```http
POST /places-suggest-003/_update/cafe-001?refresh=wait_for
{
  "doc": {
    "category": ["cafe", "food", "bakery"],
    "location": {
      "lat": 10.7740,
      "lon": 106.7040
    }
  }
}
```

Nếu field context lấy từ `path`, cập nhật field nguồn sẽ làm context của document được tái tạo khi document được index lại qua update.

Xóa địa điểm:

```http
DELETE /places-suggest-003/_doc/cafe-001?refresh=wait_for
```

Sau khi xóa, suggestion của document không còn xuất hiện khi completion index được refresh. Nếu một input giống nhau vẫn được index trong document khác, nó có thể tiếp tục xuất hiện.

## 19. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Suggest query báo thiếu context | Completion field có context mapping nhưng index/query không cung cấp context cần thiết. | Kiểm tra mọi context name trong mapping và payload. |
| Không có gợi ý dù prefix đúng | Context query không khớp, sai tên mapping hoặc document chưa refresh. | Kiểm tra mapping, context đã index và trạng thái refresh. |
| Gợi ý không lọc theo danh mục mong đợi | Dùng sai category value hoặc hiểu nhầm OR thành AND. | Chuẩn hóa taxonomy; dùng composite context hoặc bool filter khi cần AND. |
| Gợi ý địa lý bỏ sót điểm rất gần | Hai điểm nằm ở hai geohash cell khác nhau. | Điều chỉnh precision hoặc neighbours và kiểm thử ranh giới ô. |
| Gợi ý địa lý có điểm xa hơn bán kính mong muốn | Precision đại diện ô geohash, không phải khoảng cách chính xác. | Dùng geo_distance cho yêu cầu bán kính. |
| Heap tăng sau khi thêm context | Context mapping làm completion index lớn hơn. | Giảm input, cardinality, context mapping và đo lại. |
| Kết quả trùng tên | Nhiều document có cùng input. | Bật `skip_duplicates` hoặc xử lý hợp nhất ở ứng dụng. |
| Source response quá lớn | Suggestion trả full `_source` mặc định. | Dùng `_search` và source filtering. |
| Địa điểm cũ vẫn xuất hiện | Document chưa refresh hoặc cùng input tồn tại ở document khác. | Refresh, kiểm tra document và xóa/cập nhật dữ liệu liên quan. |

## 20. Bài tập thực hành

Dùng index `places-suggest-003` trong lab.

**Bài 1 — Mapping.** Vì sao field `suggest` phải dùng kiểu `completion`?

*Đáp án:* Context Suggester mở rộng completion suggester. Field completion tạo cấu trúc dữ liệu phục vụ tra cứu tiền tố nhanh.

**Bài 2 — Category context.** Một document có `category: ["cafe", "food"]`. Query chỉ truyền `place_type: ["cafe"]`. Document có thể được gợi ý không?

*Đáp án:* Có, nếu prefix khớp và các điều kiện khác phù hợp, vì document đã gắn category `cafe`.

**Bài 3 — Geo context.** Context mapping dùng `path: "location"`. Field `location` nên có kiểu gì?

*Đáp án:* `geo_point`.

**Bài 4 — Precision.** `precision: "10km"` có bảo đảm kết quả cách người dùng không quá 10 km không?

*Đáp án:* Không. Đây là mức phân giải geohash tương ứng với ô có kích thước gần mức đó, không phải phép đo bán kính chính xác.

**Bài 5 — Boost.** Một context query có `boost: 3`. Điều này có nghĩa gì?

*Đáp án:* Điểm của suggestion khớp context được nhân với hệ số boost theo cơ chế chấm điểm của suggester; đây không phải khoảng cách hoặc số lượng kết quả.

**Bài 6 — AND.** Nghiệp vụ yêu cầu document phải vừa thuộc category cafe vừa nằm trong bán kính 2 km. Có nên coi hai context mapping là một biểu thức AND tùy ý không?

*Đáp án:* Không. Context Suggester không phải bool query tổng quát. Dùng composite context nếu tổ hợp được xác định trước hoặc dùng `bool.filter` với `geo_distance` khi cần điều kiện AND chính xác.

**Bài 7 — Nhiều chi nhánh.** Một thương hiệu có ba chi nhánh và muốn gợi ý gần bất kỳ chi nhánh nào. Cần làm gì?

*Đáp án:* Gắn nhiều geo context location với suggestion hoặc mô hình hóa mỗi chi nhánh thành document riêng tùy cách quản lý và hiển thị kết quả.

**Bài 8 — Trùng gợi ý.** Nhiều document có input `Coffee House`. Tùy chọn nào có thể loại các suggestion trùng văn bản trong response?

*Đáp án:* `skip_duplicates: true`.

**Bài 9 — Tài nguyên.** Vì sao thêm nhiều context có thể làm tăng heap?

*Đáp án:* Completion index và các biến thể context được lưu trong cấu trúc phục vụ tra cứu trong bộ nhớ; nhiều input và context làm cấu trúc lớn hơn.

**Bài 10 — Chọn kỹ thuật.** Khi cần autocomplete gần vị trí người dùng nhưng bắt buộc bán kính 500 m chính xác, nên dùng gì?

*Đáp án:* Truy vấn thông thường kết hợp prefix search và `geo_distance`; không dùng geo context như một cam kết bán kính chính xác.

## 21. Tài liệu tham khảo

- [Elastic — Suggester examples, Context suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): mapping context, category context, geo context, query, boost, precision và neighbours.
- [Elastic — Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#completion-suggester): completion field, input, weight, querying, response và skip duplicates.
- [Elastic — Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point): mapping và định dạng tọa độ `geo_point`.
- [Elastic — Geo-distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query): truy vấn khoảng cách địa lý chính xác theo đơn vị khoảng cách được khai báo.

**Ghi nhớ:** Context Suggester là completion suggester có thêm context mapping. Dùng `category` để lọc hoặc boost theo danh mục và `geo` để lọc hoặc boost theo vùng geohash. Context giúp autocomplete thích nghi với người dùng, nhưng geo precision không phải bán kính chính xác và context không thay thế biểu thức `bool.filter` khi nghiệp vụ yêu cầu nhiều điều kiện AND chặt chẽ.

