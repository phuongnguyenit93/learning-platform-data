# Quan hệ hình học intersects, within, contains và disjoint trong Elasticsearch

## 1. Bài toán: tìm document theo quan hệ giữa hai vùng địa lý

Một ứng dụng bản đồ thường lưu các vùng địa lý như ranh giới quận, khu giao hàng, vùng cấm, khu vực phục vụ hoặc tuyến đường. Khi người dùng chọn một khu vực trên bản đồ, hệ thống cần trả lời những câu hỏi như:

- Những quận nào giao với vùng đang chọn?
- Khu vực giao hàng nào nằm hoàn toàn bên trong vùng phục vụ?
- Vùng nào bao trọn một điểm giao nhận hoặc một khu vực nhỏ?
- Những vùng nào không chạm vào vùng quy hoạch?

Đây là các câu hỏi về **quan hệ hình học** giữa hai hình. Elasticsearch cung cấp truy vấn `geo_shape` với bốn quan hệ phổ biến:

- `intersects`: hai hình có ít nhất một điểm chung.
- `within`: hình được lưu trong document nằm hoàn toàn bên trong hình truy vấn.
- `contains`: hình được lưu trong document bao chứa toàn bộ hình truy vấn.
- `disjoint`: hai hình không có điểm chung.

Bài học thuộc chương **Dữ liệu địa lý** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Ở bài này, trọng tâm là dùng dữ liệu không gian để lọc document theo quan hệ hình học, đồng thời hiểu đúng chiều so sánh giữa hình đã lập chỉ mục và hình trong truy vấn.

Sau bài học, bạn có thể chọn đúng relation, viết truy vấn Query DSL, tạo dữ liệu GeoJSON để thử nghiệm và nhận diện các giới hạn quan trọng về tọa độ, đường biên, loại hình học và hiệu năng.

## 2. Hai hình tham gia phép so sánh

Mỗi truy vấn quan hệ không gian so sánh hai đối tượng:

- **D — document geometry**: hình học đã được lập chỉ mục trong field `geo_shape` của document.
- **Q — query geometry**: hình học được gửi trong request tìm kiếm.

Cần giữ cố định cách gọi này khi đọc tên relation. Elasticsearch so sánh hình trong document với hình truy vấn; vì vậy `within` và `contains` có chiều ngược nhau.

| Relation | Điều kiện | Cách đọc từ document |
|---|---|---|
| `intersects` | D ∩ Q ≠ ∅ | Hình trong document chạm hoặc giao với hình truy vấn. |
| `disjoint` | D ∩ Q = ∅ | Hình trong document không có điểm chung với hình truy vấn. |
| `within` | D ⊆ Q | Toàn bộ hình trong document nằm trong hình truy vấn. |
| `contains` | D ⊇ Q | Hình trong document bao trọn hình truy vấn. |

Ví dụ, document lưu ranh giới một quận và query gửi lên một vùng hình chữ nhật nhỏ:

- Nếu hình chữ nhật cắt qua ranh giới quận, `intersects` có thể trả về quận đó.
- Nếu toàn bộ quận nằm trong hình chữ nhật lớn, `within` trả về quận đó.
- Nếu quận bao trọn hình chữ nhật nhỏ, `contains` trả về quận đó.
- Nếu quận không có điểm chung với hình chữ nhật, `disjoint` trả về quận đó.

Có thể ghi nhớ hai quan hệ bao hàm như sau:

```text
WITHIN:    document geometry D nằm trong query geometry Q
           Q bao quanh D

CONTAINS:  document geometry D bao quanh query geometry Q
           Q nằm trong D
```

Đừng suy luận chiều quan hệ chỉ từ tên tiếng Anh. Hãy luôn hỏi: “Hình nào đang được lưu trong document, hình nào được gửi trong query?”

## 3. Chọn kiểu dữ liệu địa lý phù hợp

Elasticsearch có hai kiểu field địa lý thường gặp:

| Kiểu field | Dữ liệu | Trường hợp sử dụng |
|---|---|---|
| `geo_point` | Một điểm kinh độ/vĩ độ hoặc danh sách điểm | Vị trí cửa hàng, thiết bị, người dùng, trạm giao nhận. |
| `geo_shape` | Điểm, đường, polygon và các hình phức hợp | Ranh giới hành chính, vùng phục vụ, khu vực cấm, tuyến hoặc vùng địa lý. |

Nếu chỉ cần tìm cửa hàng trong bán kính một điểm trung tâm, `geo_point` kết hợp `geo_distance` thường là lựa chọn phù hợp. Nếu cần kiểm tra hai vùng có giao nhau, vùng này có nằm trong vùng kia hay không, hãy dùng `geo_shape`.

Truy vấn `geo_shape` cũng có thể tìm trên field `geo_point` trong một số quan hệ phù hợp với dữ liệu điểm. Tuy nhiên, các ví dụ chính trong bài dùng field `geo_shape` để làm rõ cả bốn quan hệ giữa hai hình.

## 4. GeoJSON và thứ tự tọa độ

Elasticsearch nhận hình địa lý theo GeoJSON hoặc Well-Known Text (WKT). Với GeoJSON, tọa độ trong mảng được viết theo thứ tự:

```text
[longitude, latitude]
[kinh độ, vĩ độ]
```

Ví dụ một điểm gần Thành phố Hồ Chí Minh:

```json
{
  "type": "point",
  "coordinates": [106.7009, 10.7769]
}
```

Không đảo thành `[10.7769, 106.7009]`. Thứ tự sai có thể làm tọa độ vượt phạm vi hợp lệ hoặc đưa hình đến vị trí hoàn toàn khác.

### 4.1. Polygon phải khép kín

Một polygon GeoJSON có mảng tọa độ gồm các vòng. Vòng ngoài phải khép kín: tọa độ đầu và cuối giống nhau. Một polygon có ít nhất ba đỉnh khác nhau, do đó vòng ngoài thường có tối thiểu bốn cặp tọa độ khi tính cả điểm đóng vòng.

Ví dụ hình chữ nhật:

```json
{
  "type": "polygon",
  "coordinates": [
    [
      [106.60, 10.70],
      [106.80, 10.70],
      [106.80, 10.90],
      [106.60, 10.90],
      [106.60, 10.70]
    ]
  ]
}
```

Vòng trên được viết theo thứ tự ngược chiều kim đồng hồ trong mặt phẳng kinh độ/vĩ độ. Với dữ liệu thực tế có polygon phức tạp, lỗ bên trong hoặc đi qua đường đổi ngày quốc tế, cần tuân theo quy tắc orientation và kiểm tra hình học trước khi lập chỉ mục.

### 4.2. Các dạng hình thường gặp

| GeoJSON type | Ý nghĩa | Ví dụ ứng dụng |
|---|---|---|
| `Point` | Một điểm | Vị trí một kho hàng. |
| `MultiPoint` | Nhiều điểm | Các cổng ra vào của một khu vực. |
| `LineString` | Một đường gồm nhiều đỉnh | Tuyến đường hoặc đường biên dạng tuyến. |
| `MultiLineString` | Nhiều đường | Mạng lưới tuyến. |
| `Polygon` | Một vùng kín | Ranh giới một quận. |
| `MultiPolygon` | Nhiều vùng kín | Một khu vực gồm nhiều phần tách rời. |
| `GeometryCollection` | Tập hình có thể khác loại | Bộ hình tổng hợp. |
| `Envelope` | Hình chữ nhật bao | Hình chữ nhật theo góc trên trái và dưới phải. |

Không phải mọi relation đều hỗ trợ mọi kiểu hình. Riêng relation `within` không hỗ trợ hình học dạng đường (`LineString` và các hình đường tương ứng) trong truy vấn `geo_shape`. Hãy kiểm tra loại hình ở cả dữ liệu được index và query geometry trước khi áp dụng relation này.

## 5. Mapping field geo_shape

Muốn lưu hình địa lý, khai báo field là `geo_shape` trong mapping:

```http
PUT /service-areas
{
  "mappings": {
    "properties": {
      "area_id": {
        "type": "keyword"
      },
      "area_name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "status": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

Field `boundary` lưu hình học. Các field `area_id`, `area_name` và `status` phục vụ nhận diện, hiển thị và lọc nghiệp vụ.

Mapping nên được thiết kế trước khi index dữ liệu. Không nên để cùng một field lúc chứa chuỗi địa chỉ, lúc chứa GeoJSON, lúc lại chứa một đối tượng không gian khác. Khi cần tìm theo vị trí điểm và theo ranh giới vùng, có thể lưu hai field riêng với kiểu dữ liệu phù hợp.

Kiểm tra mapping sau khi tạo:

```http
GET /service-areas/_mapping
```

## 6. Cấu trúc truy vấn geo_shape

Một truy vấn cơ bản có dạng:

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Các thành phần:

- `geo_shape`: query dùng để so sánh quan hệ không gian.
- `boundary`: field được lập chỉ mục trong mapping.
- `shape`: hình học gửi trực tiếp trong request.
- `relation`: phép quan hệ cần áp dụng.

Nếu không chỉ định `relation`, Elasticsearch dùng `intersects` làm mặc định. Dù vậy, nên ghi rõ relation trong truy vấn nghiệp vụ để người đọc hiểu ý định và tránh phụ thuộc vào mặc định.

Có thể đặt truy vấn trong `bool.filter` khi quan hệ địa lý là điều kiện lọc:

```http
GET /service-areas/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_shape": {
            "boundary": {
              "shape": {
                "type": "polygon",
                "coordinates": [
                  [
                    [106.65, 10.75],
                    [106.75, 10.75],
                    [106.75, 10.85],
                    [106.65, 10.85],
                    [106.65, 10.75]
                  ]
                ]
              },
              "relation": "intersects"
            }
          }
        }
      ]
    }
  }
}
```

Cách viết này chỉ trả các vùng đang hoạt động và thỏa quan hệ không gian. Điều kiện trong filter dùng để giới hạn kết quả, không nhằm xếp hạng document theo độ liên quan văn bản.

## 7. Quan hệ intersects

`intersects` khớp khi hình trong document và hình truy vấn có ít nhất một điểm chung:

[
D \cap Q \ne \varnothing
]

Điểm chung có thể nằm trong phần bên trong hoặc trên đường biên của hình. Vì vậy hai polygon chỉ tiếp xúc ở một cạnh hoặc một điểm vẫn có thể được xem là giao nhau.

### 7.1. Trường hợp sử dụng

- Tìm các quận giao với vùng ngập dự báo.
- Tìm khu vực phục vụ có chạm vào vùng giao hàng được chọn.
- Tìm thửa đất giao với hành lang quy hoạch.
- Tìm tuyến hoặc vùng có liên quan đến một khu vực bản đồ.

### 7.2. Ví dụ Query DSL

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Đọc truy vấn: trả về document có `boundary` chạm hoặc giao với polygon nhỏ trong request. Document có thể nằm một phần trong polygon, bao trọn polygon, hoặc chỉ tiếp xúc với đường biên của polygon.

`intersects` là relation mặc định và thường là lựa chọn phù hợp khi câu hỏi nghiệp vụ là “những vùng nào có liên quan về mặt không gian đến khu vực này?”.

## 8. Quan hệ within

`within` khớp khi toàn bộ hình được lưu trong document nằm trong hình truy vấn:

[
D \subseteq Q
]

Hình truy vấn đóng vai trò vùng bao. Elasticsearch trả về những document có hình không vượt ra ngoài vùng đó. Theo cách triển khai của Elasticsearch, hình nằm trên đường biên cũng được tính trong quan hệ bao hàm này.

### 8.1. Trường hợp sử dụng

- Tìm các quận nằm hoàn toàn trong vùng quy hoạch.
- Tìm khu giao hàng nằm hoàn toàn trong vùng phục vụ.
- Tìm các khu vực nằm trọn trong một vùng quản lý.
- Tìm polygon đã lập chỉ mục nằm bên trong một polygon truy vấn lớn hơn.

### 8.2. Ví dụ Query DSL

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.55, 10.55],
              [106.85, 10.55],
              [106.85, 11.05],
              [106.55, 11.05],
              [106.55, 10.55]
            ]
          ]
        },
        "relation": "within"
      }
    }
  }
}
```

Đọc truy vấn: chỉ trả về các document có `boundary` nằm hoàn toàn trong hình chữ nhật lớn. Một vùng chỉ giao một phần hoặc vượt ra ngoài hình chữ nhật sẽ không thỏa `within`.

### 8.3. Lỗi thường gặp khi dùng within

Người mới thường gửi polygon nhỏ trong query rồi đặt `within`, sau đó thắc mắc vì sao vùng lớn chứa polygon nhỏ không xuất hiện. Đó là do chiều quan hệ:

- Polygon nhỏ nằm trong vùng lớn: document nhỏ, query lớn → `within`.
- Document là vùng lớn bao polygon nhỏ: document lớn, query nhỏ → `contains`.

Ngoài ra, relation `within` không hỗ trợ hình học dạng đường. Nếu dữ liệu là đường tuyến, hãy chọn relation phù hợp như `intersects` hoặc chuyển bài toán sang phép kiểm tra khác được hỗ trợ.

## 9. Quan hệ contains

`contains` khớp khi hình được lưu trong document bao trọn hình truy vấn:

[
D \supseteq Q
]

Document geometry là hình bao ngoài; query geometry là hình cần được chứa hoàn toàn.

### 9.1. Trường hợp sử dụng

- Tìm quận chứa một vùng giao nhận nhỏ.
- Tìm polygon khuôn viên bao trọn một điểm hoặc một vùng được chọn.
- Tìm khu vực quản lý bao trọn một polygon con.
- Tìm vùng dịch vụ có thể chứa toàn bộ vùng giao hàng yêu cầu.

### 9.2. Ví dụ Query DSL

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.85],
              [106.75, 10.85],
              [106.75, 10.95],
              [106.65, 10.95],
              [106.65, 10.85]
            ]
          ]
        },
        "relation": "contains"
      }
    }
  }
}
```

Đọc truy vấn: tìm document có hình `boundary` bao trọn polygon nhỏ trong request. Một document chỉ giao một phần với polygon nhỏ không thỏa điều kiện.

### 9.3. Phân biệt contains và within

Hai truy vấn có thể dùng cùng một cặp hình nhưng trả về những document khác nhau:

| Hình trong document | Hình truy vấn | Relation đúng |
|---|---|---|
| Khu vực nhỏ | Vùng bao lớn | `within` |
| Khu vực lớn | Vùng cần kiểm tra nhỏ | `contains` |

Nếu kết quả trống, trước khi tăng độ phức tạp truy vấn hãy kiểm tra xem bạn có đang đảo chiều hai hình hay không.

## 10. Quan hệ disjoint

`disjoint` khớp khi hai hình không có điểm chung:

[
D \cap Q = \varnothing
]

Đây là quan hệ đối lập với `intersects` trong mô hình hình học: nếu hai hình có điểm chung thì không disjoint, và nếu không có điểm chung thì disjoint.

### 10.1. Trường hợp sử dụng

- Tìm vùng không chạm vào khu vực hạn chế.
- Tìm các vùng địa lý nằm tách biệt khỏi vùng sự cố.
- Loại các khu vực có giao cắt với vùng quy hoạch.
- Phát hiện những vùng không có liên hệ không gian với một polygon đã chọn.

### 10.2. Ví dụ Query DSL

```http
GET /service-areas/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [107.10, 10.55],
              [107.20, 10.55],
              [107.20, 10.65],
              [107.10, 10.65],
              [107.10, 10.55]
            ]
          ]
        },
        "relation": "disjoint"
      }
    }
  }
}
```

Đọc truy vấn: trả về các document có hình `boundary` hoàn toàn không có điểm chung với polygon ở phía đông. Nếu vùng của document chạm vào query polygon, kể cả chỉ tại một điểm trên biên, document không thỏa `disjoint`.

### 10.3. Cẩn trọng với tập kết quả lớn

Một query geometry nhỏ có thể không giao với phần lớn document trong index. Khi đó `disjoint` có thể trả về rất nhiều kết quả. Hãy kết hợp thêm filter theo tenant, trạng thái, loại khu vực hoặc phạm vi nghiệp vụ để giới hạn dữ liệu cần xét.

Nếu mục tiêu là “các vùng không giao với vùng A nhưng vẫn thuộc thành phố B và đang hoạt động”, hãy thể hiện cả ba điều kiện trong `bool.filter`. Đừng kỳ vọng relation địa lý tự áp dụng các quy tắc nghiệp vụ khác.

## 11. Thực hành: tạo index và dữ liệu mẫu

Các ví dụ thực hiện trong Kibana Dev Tools Console hoặc bằng Elasticsearch REST API. Dùng index riêng `lab-geo-relations-004` để tránh tác động đến dữ liệu ứng dụng.

### 11.1. Tạo index

```http
PUT /lab-geo-relations-004
{
  "mappings": {
    "properties": {
      "area_id": {
        "type": "keyword"
      },
      "area_name": {
        "type": "keyword"
      },
      "boundary": {
        "type": "geo_shape"
      }
    }
  }
}
```

Nếu index đã tồn tại, kiểm tra mapping và dữ liệu trước khi tiếp tục. Không xóa index có dữ liệu cần giữ.

### 11.2. Index hai polygon liền kề

Document `north` là polygon phía bắc. Document `south` là polygon phía nam. Hai polygon có chung cạnh tại vĩ độ 10.80.

```http
PUT /lab-geo-relations-004/_doc/north?refresh=wait_for
{
  "area_id": "north",
  "area_name": "Northern zone",
  "boundary": {
    "type": "polygon",
    "coordinates": [
      [
        [106.60, 10.80],
        [106.80, 10.80],
        [106.80, 11.00],
        [106.60, 11.00],
        [106.60, 10.80]
      ]
    ]
  }
}

PUT /lab-geo-relations-004/_doc/south?refresh=wait_for
{
  "area_id": "south",
  "area_name": "Southern zone",
  "boundary": {
    "type": "polygon",
    "coordinates": [
      [
        [106.60, 10.60],
        [106.80, 10.60],
        [106.80, 10.80],
        [106.60, 10.80],
        [106.60, 10.60]
      ]
    ]
  }
}
```

Trong lab, tọa độ chỉ nhằm minh họa phép toán không gian. Đây không phải ranh giới hành chính chính thức và không nên dùng làm dữ liệu bản đồ thực tế.

### 11.3. Kiểm tra document đã được index

```http
GET /lab-geo-relations-004/_search
{
  "query": {
    "match_all": {}
  }
}
```

Xác nhận có hai document và field `boundary` xuất hiện trong `_source`. Nếu search chưa nhìn thấy document mới, kiểm tra trạng thái refresh và phản hồi của lệnh index.

## 12. Chạy bốn quan hệ trên cùng dữ liệu

### 12.1. Intersects: query cắt qua đường ranh chung

Polygon truy vấn kéo dài từ vĩ độ 10.75 đến 10.85, do đó cắt qua cả vùng phía nam lẫn phía bắc:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.75],
              [106.75, 10.75],
              [106.75, 10.85],
              [106.65, 10.85],
              [106.65, 10.75]
            ]
          ]
        },
        "relation": "intersects"
      }
    }
  }
}
```

Kết quả mong đợi: `north` và `south`. Polygon query giao với phần bên trong của cả hai document.

### 12.2. Within: query lớn bao trọn các document

Polygon truy vấn bao quanh cả hai vùng:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.55, 10.55],
              [106.85, 10.55],
              [106.85, 11.05],
              [106.55, 11.05],
              [106.55, 10.55]
            ]
          ]
        },
        "relation": "within"
      }
    }
  }
}
```

Kết quả mong đợi: `north` và `south`, vì toàn bộ hình của mỗi document nằm trong hình truy vấn.

### 12.3. Contains: document phía bắc bao query nhỏ

Polygon query nằm hoàn toàn trong document `north`:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [106.65, 10.85],
              [106.75, 10.85],
              [106.75, 10.95],
              [106.65, 10.95],
              [106.65, 10.85]
            ]
          ]
        },
        "relation": "contains"
      }
    }
  }
}
```

Kết quả mong đợi: `north`. Document `south` không bao trọn polygon query.

### 12.4. Disjoint: query nằm ngoài cả hai document

Polygon truy vấn được đặt ở phía đông, tách khỏi hai vùng mẫu:

```http
GET /lab-geo-relations-004/_search
{
  "_source": ["area_id", "area_name"],
  "query": {
    "geo_shape": {
      "boundary": {
        "shape": {
          "type": "polygon",
          "coordinates": [
            [
              [107.10, 10.55],
              [107.20, 10.55],
              [107.20, 10.65],
              [107.10, 10.65],
              [107.10, 10.55]
            ]
          ]
        },
        "relation": "disjoint"
      }
    }
  }
}
```

Kết quả mong đợi: `north` và `south`, vì cả hai polygon đều không có điểm chung với query polygon.

### 12.5. Tổng hợp kết quả lab

| Query geometry | Relation | Document dự kiến |
|---|---|---|
| Polygon cắt qua ranh chung | `intersects` | north, south |
| Polygon lớn bao quanh cả hai | `within` | north, south |
| Polygon nhỏ nằm trong north | `contains` | north |
| Polygon tách biệt phía đông | `disjoint` | north, south |

Kết quả trên dựa trên chính hai polygon mẫu đã index. Nếu tự thay tọa độ, hãy vẽ hoặc kiểm tra hình học trước rồi mới kết luận danh sách hit.

## 13. Dùng hình đã index trong một index khác

Khi một query shape được tái sử dụng nhiều lần, có thể lưu hình trong một index riêng và tham chiếu bằng `indexed_shape`. Cách này tránh gửi lại một GeoJSON lớn trong mỗi request.

Ví dụ index chứa hình truy vấn:

```http
PUT /saved-geometries
{
  "mappings": {
    "properties": {
      "geometry": {
        "type": "geo_shape"
      }
    }
  }
}

PUT /saved-geometries/_doc/target-zone?refresh=wait_for
{
  "geometry": {
    "type": "polygon",
    "coordinates": [
      [
        [106.65, 10.75],
        [106.75, 10.75],
        [106.75, 10.85],
        [106.65, 10.85],
        [106.65, 10.75]
      ]
    ]
  }
}
```

Truy vấn tham chiếu hình đã lưu:

```http
GET /lab-geo-relations-004/_search
{
  "query": {
    "geo_shape": {
      "boundary": {
        "indexed_shape": {
          "index": "saved-geometries",
          "id": "target-zone",
          "path": "geometry"
        },
        "relation": "intersects"
      }
    }
  }
}
```

Trong ví dụ này, field `boundary` của document đích được so sánh với hình ở `saved-geometries/target-zone`, đọc từ path `geometry`. Tài khoản thực thi cần có quyền đọc index chứa hình được tham chiếu.

Dùng inline `shape` khi hình nhỏ và chỉ dùng một vài lần. Dùng `indexed_shape` khi hình lớn hoặc được tái sử dụng, đồng thời quản lý vòng đời và quyền truy cập của index chứa hình.

## 14. Kết hợp quan hệ địa lý với điều kiện nghiệp vụ

Một truy vấn thực tế thường có nhiều điều kiện: trạng thái vùng, tenant, loại dịch vụ, thời gian hiệu lực và quan hệ địa lý. Dùng `bool.filter` để biểu diễn các điều kiện bắt buộc:

```http
GET /service-areas/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-42"
          }
        },
        {
          "term": {
            "status": "active"
          }
        },
        {
          "geo_shape": {
            "boundary": {
              "shape": {
                "type": "polygon",
                "coordinates": [
                  [
                    [106.65, 10.75],
                    [106.75, 10.75],
                    [106.75, 10.85],
                    [106.65, 10.85],
                    [106.65, 10.75]
                  ]
                ]
              },
              "relation": "intersects"
            }
          }
        }
      ]
    }
  }
}
```

Các điều kiện trong filter đều phải thỏa mãn. Query này chỉ xét vùng đang hoạt động của tenant `tenant-42` và có quan hệ giao với polygon đã gửi.

Nếu cần tìm kiếm văn bản rồi ưu tiên kết quả theo độ liên quan, có thể kết hợp `must` hoặc `should` cho truy vấn văn bản và `filter` cho điều kiện địa lý. Quan hệ không gian thường là điều kiện đủ/không đủ để nhận document; không nên kỳ vọng nó tự sắp xếp kết quả theo khoảng cách hoặc mức độ gần tâm vùng.

## 15. Khác biệt với các truy vấn địa lý khác

Bốn relation trong bài không thay thế mọi truy vấn địa lý:

| Nhu cầu | Query thường phù hợp |
|---|---|
| Hình có giao với một hình khác không? | `geo_shape` với `intersects`. |
| Hình document nằm trọn trong hình query? | `geo_shape` với `within`. |
| Hình document bao trọn hình query? | `geo_shape` với `contains`. |
| Hình document không giao với hình query? | `geo_shape` với `disjoint`. |
| Điểm cách một tọa độ bao nhiêu mét? | `geo_distance`. |
| Điểm hoặc hình có giao với hình chữ nhật? | `geo_bounding_box` hoặc `geo_shape`, tùy kiểu dữ liệu và mục tiêu. |
| Tổng hợp document theo ô bản đồ | Geo-grid aggregation phù hợp như geotile hoặc geohash. |

Ví dụ, “tìm cửa hàng trong bán kính 5 km quanh người dùng” là câu hỏi khoảng cách trên bề mặt Trái Đất. Không nên thay nó bằng `intersects` trên một hình chữ nhật xấp xỉ nếu nghiệp vụ yêu cầu bán kính chính xác.

## 16. Giới hạn hình học và độ chính xác

Quan hệ không gian cần được hiểu cùng cách Elasticsearch lưu và xử lý hình.

### 16.1. Mô hình tọa độ hai chiều

Dữ liệu `geo_shape` dùng tọa độ WGS-84 theo thứ tự kinh độ/vĩ độ. Tuy nhiên, các predicate quan hệ của `geo_shape` được thực hiện bằng mô hình hình học 2D của Lucene trên các tọa độ đó; đây không phải phép đo đường trắc địa trên ellipsoid Trái Đất.

Với vùng rất rộng hoặc ở vĩ độ cao, kết quả hình học 2D có thể khác trực giác dựa trên cung tròn lớn hoặc khoảng cách địa cầu. Nếu nghiệp vụ cần tính khoảng cách trên bề mặt Trái Đất, hãy dùng truy vấn khoảng cách phù hợp và xác minh bằng dữ liệu địa lý chuyên dụng.

### 16.2. Đường biên và phép so sánh

`intersects` đúng khi hai hình có ít nhất một điểm chung, kể cả điểm nằm trên đường biên. Do đó hai polygon chỉ tiếp xúc cạnh vẫn có thể trả về kết quả giao nhau.

Đối với `within`, Elasticsearch tính cả trường hợp hình document nằm trên đường biên của query geometry theo cách triển khai hiện tại. Nếu ứng dụng yêu cầu quy tắc pháp lý hoặc GIS nghiêm ngặt về nội/ngoại biên, cần kiểm thử với các trường hợp biên cụ thể thay vì giả định mọi thư viện GIS có cùng định nghĩa.

### 16.3. Độ phân giải và biểu diễn đã index

Elasticsearch chia hình thành các phần tam giác và lập chỉ mục biểu diễn đó trong cấu trúc BKD. Hình truy vấn cũng được lượng tử hóa để phù hợp độ chính xác của dữ liệu index. Vì vậy, query GeoJSON trông giống hệt giá trị `_source` không đồng nghĩa với một phép so sánh chuỗi hoặc equality giữa hai đối tượng JSON.

Không dùng `geo_shape` để kiểm tra hai JSON có giống nhau từng byte. Nếu cần định danh một ranh giới hoặc phiên bản hình học, hãy lưu thêm mã định danh, version hoặc hash ở field keyword.

### 16.4. Polygon phức tạp và đường đổi ngày quốc tế

Số lượng đỉnh ảnh hưởng đến công việc tessellation và kích thước dữ liệu không gian. Polygon có nhiều đỉnh, nhiều lỗ hoặc nhiều phần tách rời cần được kiểm tra và đơn giản hóa phù hợp trước khi index.

Với polygon đi qua đường đổi ngày quốc tế, orientation có thể ảnh hưởng cách Elasticsearch diễn giải và chia polygon. Hãy đọc tài liệu mapping `geo_shape`, dùng orientation nhất quán và thử các mẫu vượt kinh tuyến 180 độ trong môi trường kiểm thử.

### 16.5. Mảng hình học trong một field

Khi một field `geo_shape` trong document chứa một mảng các hình, Elasticsearch xem các hình đó như một hình tổng hợp cho mục đích truy vấn. Nếu cần quản lý từng vùng độc lập, truy vấn, cập nhật hoặc phân quyền riêng, cân nhắc lưu mỗi vùng thành một document riêng hoặc dùng `MultiPolygon` khi chúng thực sự tạo thành một đối tượng logic.

## 17. Hiệu năng và cách thiết kế dữ liệu

Truy vấn hình học có chi phí phụ thuộc vào dữ liệu và hình query. Một số nguyên tắc thực tế:

- **Giảm số đỉnh không cần thiết**: polygon càng phức tạp, công việc tessellation khi index càng lớn.
- **Chọn đúng kiểu field**: chỉ lưu `geo_shape` khi cần hình học; vị trí điểm đơn thuần có thể dùng `geo_point`.
- **Lọc nghiệp vụ trước trong cùng bool query**: giới hạn tenant, trạng thái, loại đối tượng hoặc khoảng thời gian để giảm tập document cần xét.
- **Giữ query geometry hợp lý**: tránh gửi polygon quá chi tiết hoặc bao phủ phạm vi không cần thiết.
- **Đo bằng dữ liệu đại diện**: benchmark cả query phổ biến, query rộng và query có nhiều đỉnh.
- **Chú ý disjoint**: điều kiện “không giao” thường có thể trả về phần lớn index; hãy thêm các điều kiện giới hạn phạm vi phù hợp.
- **Quản lý hình dùng chung**: nếu nhiều truy vấn tham chiếu cùng hình, cân nhắc `indexed_shape` và theo dõi quyền truy cập, phiên bản của hình.

Không có một con số cố định cho số đỉnh hoặc thời gian truy vấn phù hợp với mọi cluster. Hãy đo latency, CPU, kích thước index và độ chính xác trên dữ liệu thật.

## 18. Xử lý lỗi và kiểm tra kết quả

Khi truy vấn không trả kết quả như dự kiến, kiểm tra theo thứ tự:

1. Field truy vấn có được mapping là `geo_shape` không?
2. Tên field trong Query DSL có đúng với mapping không?
3. Tọa độ có theo thứ tự longitude, latitude không?
4. Polygon đã khép kín và có cấu trúc vòng hợp lệ chưa?
5. Query shape có nằm đúng khu vực mà bạn định chọn không?
6. Relation có đúng chiều so sánh D với Q không?
7. Có đang dùng `within` cho hình học dạng đường không?
8. Document đã được refresh và có dữ liệu trong field chưa?
9. Có filter nghiệp vụ nào loại document trước khi xét địa lý không?
10. Có khác biệt về precision, orientation hoặc đường đổi ngày quốc tế không?

Các lỗi thường gặp:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có hit dù hai vùng có vẻ giao nhau | Đảo kinh độ/vĩ độ, hình không khép kín hoặc query đặt sai tọa độ. | Kiểm tra GeoJSON và vẽ lại hai hình. |
| `within` không trả vùng lớn chứa polygon query | Đảo chiều relation. | Nếu document là hình lớn bao query, thử `contains`. |
| `contains` không trả vùng nhỏ nằm trong query lớn | Đảo chiều relation. | Nếu document nhỏ nằm trong query lớn, dùng `within`. |
| `intersects` trả cả vùng chỉ chạm biên | Tiếp xúc biên vẫn là giao nhau. | Xác định quy tắc nghiệp vụ có tính tiếp xúc là giao hay không. |
| `within` báo lỗi với đường tuyến | Relation không hỗ trợ geometry dạng đường. | Chọn relation được hỗ trợ hoặc đổi cách biểu diễn bài toán. |
| Truy vấn `disjoint` trả quá nhiều document | Phần lớn hình không giao với query. | Thêm filter theo tenant, trạng thái hoặc phạm vi. |
| Query tham chiếu hình đã index không chạy | Sai index/id/path hoặc thiếu quyền đọc index nguồn. | Kiểm tra document hình và quyền truy cập. |
| Kết quả gần đúng khác hệ GIS khác | Mô hình 2D, precision hoặc semantics khác nhau. | Xây dựng bộ kiểm thử đối chiếu theo quy tắc nghiệp vụ. |

Nếu query chạy trên nhiều index có mapping khác nhau, có thể cân nhắc `ignore_unmapped: true` trong truy vấn `geo_shape`. Khi đó field không được mapping sẽ bị bỏ qua và không tạo hit cho query này; mặc định `false` sẽ phát sinh lỗi nếu field không được mapping. Chỉ bật tùy chọn này khi việc bỏ qua index thiếu field là hành vi mong muốn.

## 19. Bài tập thực hành

Dùng index `lab-geo-relations-004` với hai document `north` và `south` đã tạo ở phần trước.

**Bài 1 — Chọn relation.** Document lưu polygon một quận. Query gửi polygon lớn bao quanh hoàn toàn quận. Chọn relation nào để tìm quận đó?

*Đáp án:* `within`, vì hình document nằm trong query geometry.

**Bài 2 — Đảo chiều.** Document lưu polygon một quận lớn, query gửi polygon nhỏ nằm hoàn toàn bên trong quận. Chọn relation nào?

*Đáp án:* `contains`, vì hình document bao trọn query geometry.

**Bài 3 — Tiếp xúc biên.** Hai polygon chỉ có chung một cạnh, không chồng phần bên trong. Chúng có thể thỏa `intersects` không?

*Đáp án:* Có. Hai hình có các điểm trên cạnh chung, do đó giao của chúng không rỗng.

**Bài 4 — Disjoint.** Query polygon đặt cách xa cả hai vùng mẫu. Relation nào trả về cả hai document?

*Đáp án:* `disjoint`.

**Bài 5 — Tọa độ.** GeoJSON point của một vị trí tại kinh độ 106.7 và vĩ độ 10.8 phải viết theo thứ tự nào?

*Đáp án:* `[106.7, 10.8]`, tức longitude trước latitude.

**Bài 6 — Đường tuyến.** Field lưu LineString và query dùng relation `within`. Vấn đề cần kiểm tra là gì?

*Đáp án:* Relation `within` không hỗ trợ hình học dạng đường trong geo_shape query. Cần chọn phép quan hệ phù hợp hoặc thay đổi cách mô hình hóa.

**Bài 7 — Filter nghiệp vụ.** Viết truy vấn chỉ tìm vùng có `status=active`, thuộc `tenant_id=tenant-42` và giao với một polygon cho trước.

*Đáp án:* Đặt hai term query và geo_shape query trong cùng mảng `bool.filter`.

**Bài 8 — Đánh giá hiệu năng.** Vì sao polygon có hàng chục nghìn đỉnh có thể làm quá trình index và truy vấn tốn kém?

*Đáp án:* Elasticsearch cần phân rã hình thành biểu diễn tam giác để lập chỉ mục không gian; số đỉnh lớn làm tăng công việc tessellation, dữ liệu index và chi phí xử lý.

**Bài 9 — Đối chiếu GIS.** Một hệ GIS bên ngoài cho kết quả khác Elasticsearch tại vùng gần cực hoặc polygon rất lớn. Cần kiểm tra điều gì?

*Đáp án:* Cách diễn giải tọa độ, mô hình 2D so với geodesic, orientation, precision và semantics của predicate trong từng hệ thống.

## 20. Tài liệu tham khảo

- [Elastic — Geoshape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-shape-query): cấu trúc `geo_shape` query, inline shape, indexed shape, bốn relation và `ignore_unmapped`.
- [Elastic — Geoshape field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-shape): mapping `geo_shape`, GeoJSON, WKT, thứ tự tọa độ, các loại geometry và cách lập chỉ mục hình.
- [Elastic — Geo queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/geo-queries): tổng quan truy vấn địa lý và phân biệt các query theo nhu cầu.
- [Elastic — Shape query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-shape-query): tham khảo quan hệ hình học cho hệ tọa độ Cartesian, phân biệt với dữ liệu địa lý.

**Ghi nhớ:** `intersects` kiểm tra có điểm chung; `disjoint` kiểm tra không có điểm chung; `within` yêu cầu hình trong document nằm trong hình truy vấn; `contains` yêu cầu hình trong document bao trọn hình truy vấn. Hãy xác định rõ D và Q trước khi chọn relation, dùng đúng thứ tự longitude/latitude, kiểm tra cấu trúc GeoJSON và đánh giá giới hạn 2D của phép tính không gian trong Elasticsearch.

