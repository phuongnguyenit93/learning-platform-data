# Sắp xếp theo khoảng cách địa lý

**Chương:** Dữ liệu địa lý  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Lưu tọa độ bằng geo_point và sắp xếp search hits theo khoảng cách từ một điểm gốc; kết hợp geo_distance query để giới hạn bán kính; hiểu distance_type, unit, mode, dữ liệu nhiều tọa độ và nested locations; xử lý tie-break, pagination và chi phí; thực hành REST API cùng Java/Spring Data Elasticsearch.

## 1. Bài toán: tìm địa điểm gần nhất

Một ứng dụng bản đồ hoặc giao hàng có thể cần trả lời:

- Quán cà phê nào gần vị trí khách hàng nhất?
- Cửa hàng nào nằm trong bán kính 5 km?
- Chi nhánh gần nhất của mỗi thương hiệu là chi nhánh nào?
- Trạm sạc nào gần xe nhất và còn hoạt động?
- Cơ sở y tế nào gần nhất nhưng vẫn đáp ứng loại dịch vụ cần tìm?

Elasticsearch có thể lưu tọa độ địa lý trong field kiểu geo_point và sắp xếp search hits theo khoảng cách tới một điểm gốc. Sort này thường được gọi là geo distance sort.

Cần phân biệt hai thao tác:

- **Geo distance query:** xác định document có nằm trong một khoảng cách cho phép hay không.
- **Geo distance sort:** sắp xếp những document đã được query chọn theo khoảng cách gần/xa.

Sort theo khoảng cách không tự giới hạn kết quả trong bán kính. Nếu chỉ dùng sort, document ở rất xa vẫn có thể xuất hiện ở cuối danh sách. Với chức năng "địa điểm gần tôi trong 5 km", thường cần cả query filter và sort.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Khai báo mapping geo_point và chuẩn hóa tọa độ đầu vào.
- Hiểu thứ tự latitude/longitude trong các định dạng phổ biến.
- Dùng _geo_distance sort để sắp xếp gần nhất hoặc xa nhất.
- Kết hợp geo_distance filter với các điều kiện nghiệp vụ.
- Chọn arc hoặc plane, đơn vị khoảng cách và mode cho field nhiều tọa độ.
- Sắp xếp theo tọa độ trong nested objects.
- Thêm tie-break ổn định và phân trang bằng search_after.
- Phân biệt sort theo khoảng cách với relevance score và distance_feature.
- Tối ưu payload, số hit và chi phí xử lý.
- Tích hợp geo_point và geo distance sort trong Java/Spring Data Elasticsearch.

## 2. Lưu tọa độ bằng geo_point

Geo distance sort hoạt động trên field được mapping kiểu geo_point. Elasticsearch hỗ trợ nhiều cách biểu diễn một điểm.

### 2.1. Mapping cơ bản

~~~http
PUT /places-geo-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "place_id": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "raw": {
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
      "location": {
        "type": "geo_point"
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
~~~

Field location là một geo_point. Các field place_id, category và status dùng keyword để lọc hoặc tie-break; name có text để tìm kiếm và keyword subfield nếu cần sort theo tên.

### 2.2. Những định dạng tọa độ thường gặp

Geo point có thể được gửi dưới dạng object:

~~~json
{
  "location": {
    "lat": 10.7769,
    "lon": 106.7009
  }
}
~~~

Hoặc mảng tọa độ:

~~~json
{
  "location": [106.7009, 10.7769]
}
~~~

Hoặc chuỗi:

~~~json
{
  "location": "10.7769,106.7009"
}
~~~

Hoặc WKT:

~~~text
POINT (106.7009 10.7769)
~~~

**Lưu ý quan trọng về thứ tự:**

| Định dạng | Thứ tự |
|---|---|
| Object | lat rồi lon theo tên thuộc tính |
| Array | longitude rồi latitude: [lon, lat] |
| Chuỗi lat/lon | latitude, longitude |
| WKT POINT | longitude latitude |

Sai thứ tự có thể đặt địa điểm sang một vùng địa lý hoàn toàn khác. Khi tích hợp với GeoJSON, thứ tự tọa độ cũng là longitude trước latitude. Nên dùng object có tên lat/lon ở API nội bộ để giảm nhầm lẫn.

### 2.3. Phạm vi tọa độ hợp lệ

- Latitude nằm trong khoảng -90 đến 90 độ.
- Longitude nằm trong khoảng -180 đến 180 độ.
- Latitude dương là phía bắc, âm là phía nam.
- Longitude dương là phía đông, âm là phía tây.

Elasticsearch có thể kiểm tra hoặc chuẩn hóa dữ liệu tùy validation method và cách ingest. Ứng dụng nên xác thực tọa độ tại biên API thay vì phụ thuộc vào việc tự sửa giá trị không hợp lệ.

### 2.4. Dữ liệu mẫu

Nạp các địa điểm quanh trung tâm TP. Hồ Chí Minh:

~~~http
POST /places-geo-lab/_bulk
{"index":{"_id":"place-101"}}
{"place_id":"place-101","name":"Cafe Riverside","category":"cafe","status":"open","location":{"lat":10.7769,"lon":106.7009},"updated_at":"2026-11-20T08:00:00Z"}
{"index":{"_id":"place-102"}}
{"place_id":"place-102","name":"Cafe Central","category":"cafe","status":"open","location":{"lat":10.7812,"lon":106.6956},"updated_at":"2026-11-21T08:00:00Z"}
{"index":{"_id":"place-103"}}
{"place_id":"place-103","name":"Cafe Garden","category":"cafe","status":"closed","location":{"lat":10.7736,"lon":106.7030},"updated_at":"2026-11-22T08:00:00Z"}
{"index":{"_id":"place-104"}}
{"place_id":"place-104","name":"Charging Point A","category":"charger","status":"open","location":{"lat":10.7698,"lon":106.6980},"updated_at":"2026-11-23T08:00:00Z"}
{"index":{"_id":"place-105"}}
{"place_id":"place-105","name":"Clinic North","category":"clinic","status":"open","location":{"lat":10.7900,"lon":106.6900},"updated_at":"2026-11-24T08:00:00Z"}
{"index":{"_id":"place-106"}}
{"place_id":"place-106","name":"Cafe Far","category":"cafe","status":"open","location":{"lat":10.8500,"lon":106.7500},"updated_at":"2026-11-25T08:00:00Z"}
~~~

Kiểm tra Bulk response rồi refresh:

~~~http
POST /places-geo-lab/_refresh
GET /places-geo-lab/_count
~~~

Kỳ vọng sáu document nếu mọi item Bulk thành công.

## 3. Geo distance sort: sắp xếp theo khoảng cách

Tham số sort đặc biệt là _geo_distance. Nó nhận field geo_point, điểm gốc và các tùy chọn sắp xếp.

### 3.1. Tìm địa điểm gần nhất

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "exists": {
      "field": "location"
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ],
  "_source": [
    "place_id",
    "name",
    "category",
    "status",
    "location"
  ]
}
~~~

Giải thích:

- location là field geo_point được dùng để tính khoảng cách.
- lat/lon là điểm gốc để đo.
- order asc đưa địa điểm gần nhất lên đầu.
- unit km yêu cầu khoảng cách trong sort value được biểu diễn theo kilomet.
- distance_type arc sử dụng khoảng cách cung trên bề mặt Trái Đất.
- exists loại document thiếu tọa độ khỏi kết quả.

Nếu muốn địa điểm xa nhất trước, đổi order thành desc. Thường chức năng tìm địa điểm gần nhất dùng asc.

### 3.2. Giá trị sort trong hit

Một hit có thể có cấu trúc rút gọn như sau:

~~~json
{
  "_id": "place-102",
  "_source": {
    "place_id": "place-102",
    "name": "Cafe Central",
    "category": "cafe",
    "location": {
      "lat": 10.7812,
      "lon": 106.6956
    }
  },
  "sort": [
    0.72
  ]
}
~~~

Số 0.72 chỉ là ví dụ minh họa khoảng cách theo km. Giá trị thực tế phụ thuộc tọa độ, thuật toán, đơn vị và dữ liệu. Khi cần hiển thị khoảng cách, có thể đọc sort value thay vì tự tính lại ở ứng dụng, miễn là ứng dụng biết chính xác cấu hình sort và đơn vị đã dùng.

### 3.3. Sort không giới hạn bán kính

Request chỉ có _geo_distance sort sẽ sắp xếp tất cả document phù hợp query theo khoảng cách. Để tìm địa điểm trong 5 km, kết hợp geo_distance query:

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "geo_distance": {
      "distance": "5km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    }
  ]
}
~~~

Geo distance query lọc document có ít nhất một giá trị location nằm trong bán kính. Geo distance sort sau đó sắp xếp tập document đã lọc. Hai phần có cùng origin để đảm bảo khoảng cách được xét nhất quán.

### 3.4. Kết hợp điều kiện nghiệp vụ

Ví dụ chỉ tìm quán cà phê đang mở trong bán kính 5 km:

~~~http
POST /places-geo-lab/_search
{
  "size": 10,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "cafe"
          }
        },
        {
          "term": {
            "status": "open"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    },
    {
      "place_id": {
        "order": "asc"
      }
    }
  ],
  "_source": {
    "includes": [
      "place_id",
      "name",
      "category",
      "location"
    ]
  }
}
~~~

Các filter không tính relevance score. Chúng giới hạn tập document theo category, status và khoảng cách. Sort địa lý quyết định thứ tự gần nhất; place_id là tie-break ổn định khi khoảng cách bằng nhau.

Nếu nghiệp vụ yêu cầu một loại dịch vụ khác, chỉ thay category filter; không cần thay cách tính khoảng cách.

## 4. Cách tính khoảng cách: arc và plane

Geo distance sort hỗ trợ các cách tính khoảng cách khác nhau. Hai lựa chọn thường gặp là arc và plane.

### 4.1. Arc

Arc tính khoảng cách cung trên mô hình hình cầu của Trái Đất. Đây là lựa chọn mặc định và phù hợp cho phần lớn truy vấn địa lý, đặc biệt khi khoảng cách lớn hoặc tọa độ ở nhiều vĩ độ.

Ưu điểm:

- Phù hợp với khoảng cách địa lý trên bề mặt Trái Đất.
- Sai số nhỏ hơn so với phép xấp xỉ phẳng trong các tình huống khoảng cách lớn.
- Là lựa chọn an toàn cho tìm kiếm địa điểm thông thường.

### 4.2. Plane

Plane dùng phép xấp xỉ trên mặt phẳng. Nó có thể nhanh hơn nhưng độ chính xác giảm khi khoảng cách lớn hoặc vùng địa lý có đặc điểm khiến xấp xỉ phẳng không còn phù hợp.

Có thể cấu hình:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "km",
    "distance_type": "plane"
  }
}
~~~

Chỉ cân nhắc plane khi phạm vi tìm kiếm nhỏ, yêu cầu sai số cho phép đã rõ và benchmark chứng minh lợi ích. Không mặc định plane luôn tốt hơn arc chỉ vì nhanh hơn trong một phép thử nhỏ.

### 4.3. Chọn distance type

| Trường hợp | Gợi ý |
|---|---|
| Tìm địa điểm trên phạm vi thành phố/quốc gia | arc |
| Tìm kiếm khoảng cách lớn hoặc nhiều vùng địa lý | arc |
| Phạm vi nhỏ và chấp nhận xấp xỉ | Có thể benchmark plane |
| Kết quả liên quan điều hướng, giao nhận hoặc an toàn | Dùng arc và kiểm tra lại bằng hệ thống bản đồ/chỉ đường chuyên dụng nếu cần |

Khoảng cách đường chim bay không phải khoảng cách di chuyển theo đường bộ. Elasticsearch không tính tuyến đường, thời gian lái xe, tắc đường hoặc rào cản địa hình. Nếu sản phẩm cần thời gian di chuyển, cần dịch vụ routing chuyên dụng.

## 5. Đơn vị khoảng cách

Tham số unit quyết định đơn vị của giá trị distance sort.

Một số đơn vị thường dùng:

| Unit | Ý nghĩa |
|---|---|
| m | Mét |
| km | Kilomet |
| mi | Dặm |
| yd | Yard |
| ft | Feet |
| in | Inch |
| nmi | Hải lý |

Nếu không chỉ định unit, khoảng cách mặc định được biểu diễn bằng mét. Nên chỉ định rõ unit để tránh nhầm khi UI đọc sort value.

Ví dụ sort theo mét:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "m"
  }
}
~~~

Ví dụ sort theo dặm:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "mi"
  }
}
~~~

Không chuyển đổi sort value sang đơn vị khác mà quên ghi nhận unit gốc. Nếu API response có field distance riêng, nên đặt tên kèm đơn vị hoặc trả thêm metadata unit.

## 6. Một document có nhiều geo_point

Một document có thể chứa nhiều điểm, ví dụ chuỗi cửa hàng có nhiều chi nhánh hoặc một tài sản có nhiều vị trí khả dụng.

Ví dụ mapping vẫn dùng geo_point:

~~~json
{
  "properties": {
    "branch_locations": {
      "type": "geo_point"
    }
  }
}
~~~

Document có thể chứa mảng điểm:

~~~json
{
  "brand": "North",
  "branch_locations": [
    {
      "lat": 10.7769,
      "lon": 106.7009
    },
    {
      "lat": 10.7812,
      "lon": 106.6956
    }
  ]
}
~~~

Khi sort theo field nhiều điểm, Elasticsearch cần xác định khoảng cách nào đại diện cho document. Tham số mode kiểm soát cách chọn khoảng cách từ nhiều giá trị.

### 6.1. Các mode

| Mode | Ý nghĩa |
|---|---|
| min | Khoảng cách nhỏ nhất |
| max | Khoảng cách lớn nhất |
| avg | Trung bình khoảng cách |
| median | Trung vị khoảng cách |

Với tìm kiếm chi nhánh gần nhất của một thương hiệu, mode min thường là lựa chọn hợp lý: document được xếp theo chi nhánh gần nhất.

~~~http
POST /brands/_search
{
  "sort": [
    {
      "_geo_distance": {
        "branch_locations": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "mode": "min"
      }
    }
  ]
}
~~~

Với order asc, mode mặc định thường là min; với order desc, mặc định thường là max. Dù vậy, nên khai báo mode tường minh khi nghiệp vụ phụ thuộc vào cách chọn khoảng cách.

### 6.2. Chọn mode theo ý nghĩa nghiệp vụ

- min: thương hiệu có ít nhất một chi nhánh gần khách hàng.
- max: xét khoảng cách xa nhất trong tập điểm của document.
- avg: xét khoảng cách trung bình của các điểm.
- median: giảm ảnh hưởng của một điểm cực xa/cực gần so với trung tâm phân bố.

Không dùng avg hoặc median chỉ vì muốn số liệu "mượt". Hãy xác định document đang đại diện cho một địa điểm, nhiều chi nhánh hay một vùng phân bố.

### 6.3. Một điểm gần nhất không đồng nghĩa đã biết chi nhánh nào

Top hit của một brand có thể được xếp theo khoảng cách nhỏ nhất trong mảng branch_locations. Nhưng sort value chỉ cho biết khoảng cách được chọn; nó không tự trả về object chi nhánh cụ thể tương ứng trong mảng.

Nếu UI cần tên/ID chi nhánh gần nhất, nên mô hình hóa chi nhánh thành nested objects hoặc index riêng theo từng chi nhánh, rồi query/sort theo cấu trúc phù hợp.

## 7. Nested geo points: tìm chi nhánh gần nhất

Một thương hiệu có nhiều chi nhánh, mỗi chi nhánh có ID, tên, trạng thái và location. Nếu cần giữ các thuộc tính của từng chi nhánh liên kết với nhau, dùng nested mapping.

### 7.1. Mapping nested

~~~http
PUT /brands-nested-geo-lab
{
  "mappings": {
    "properties": {
      "brand_id": {
        "type": "keyword"
      },
      "brand_name": {
        "type": "keyword"
      },
      "branches": {
        "type": "nested",
        "properties": {
          "branch_id": {
            "type": "keyword"
          },
          "branch_name": {
            "type": "keyword"
          },
          "status": {
            "type": "keyword"
          },
          "location": {
            "type": "geo_point"
          }
        }
      }
    }
  }
}
~~~

### 7.2. Dữ liệu mẫu

~~~http
POST /brands-nested-geo-lab/_bulk
{"index":{"_id":"brand-1"}}
{"brand_id":"brand-1","brand_name":"North Coffee","branches":[{"branch_id":"north-1","branch_name":"District One","status":"open","location":{"lat":10.7769,"lon":106.7009}},{"branch_id":"north-2","branch_name":"District Three","status":"open","location":{"lat":10.7900,"lon":106.6900}}]}
{"index":{"_id":"brand-2"}}
{"brand_id":"brand-2","brand_name":"Central Cafe","branches":[{"branch_id":"central-1","branch_name":"Ben Thanh","status":"open","location":{"lat":10.7720,"lon":106.6980}},{"branch_id":"central-2","branch_name":"Closed Branch","status":"closed","location":{"lat":10.7812,"lon":106.6956}}]}
~~~

### 7.3. Lọc brand có chi nhánh mở trong bán kính

~~~http
POST /brands-nested-geo-lab/_search
{
  "query": {
    "nested": {
      "path": "branches",
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "branches.status": "open"
              }
            },
            {
              "geo_distance": {
                "distance": "5km",
                "branches.location": {
                  "lat": 10.7769,
                  "lon": 106.7009
                }
              }
            }
          ]
        }
      },
      "inner_hits": {
        "name": "matching_branches",
        "size": 5
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "branches.location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "nested": {
          "path": "branches",
          "filter": {
            "bool": {
              "filter": [
                {
                  "term": {
                    "branches.status": "open"
                  }
                },
                {
                  "geo_distance": {
                    "distance": "5km",
                    "branches.location": {
                      "lat": 10.7769,
                      "lon": 106.7009
                    }
                  }
                }
              ]
            }
          }
        }
      }
    }
  ]
}
~~~

Có hai phần quan trọng:

- Nested query bảo đảm brand chỉ match khi có một nested branch thỏa cả trạng thái open và khoảng cách.
- Nested sort filter dùng cùng điều kiện để tính khoảng cách trên các nested branch phù hợp.

Nếu bỏ nested sort filter, một brand có thể được match bởi chi nhánh mở trong bán kính nhưng khoảng cách sort lại được lấy từ một chi nhánh khác, ví dụ chi nhánh đóng ở gần hơn. Điều đó khiến thứ tự không phản ánh đúng điều kiện nghiệp vụ.

Inner hits trả các nested branch khớp để ứng dụng biết chi nhánh nào thỏa điều kiện. Cấu trúc response nested hit khác với root source; cần map đúng trong ứng dụng.

## 8. Sort theo khoảng cách kết hợp với các kiểu sort khác

Geo distance sort có thể kết hợp với sort field khác. Thứ tự khai báo sort rất quan trọng: sort đầu tiên là ưu tiên cao nhất; sort tiếp theo chỉ dùng khi giá trị trước đó bằng nhau.

### 8.1. Gần nhất trước, sau đó theo ID

~~~http
POST /places-geo-lab/_search
{
  "query": {
    "geo_distance": {
      "distance": "5km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    },
    {
      "place_id": {
        "order": "asc"
      }
    }
  ]
}
~~~

Place ID tạo thứ tự phụ ổn định khi hai document có cùng khoảng cách. Field tie-break nên là keyword hoặc numeric có doc values và có giá trị duy nhất trong tập kết quả.

Không dựa vào _id làm sort field thông thường. Nếu cần tie-break theo document ID, hãy copy ID nghiệp vụ vào một field keyword riêng có doc values.

### 8.2. Distance trước hay relevance trước?

Có hai mục tiêu khác nhau:

**Khoảng cách là ưu tiên chính:**

~~~json
{
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

**Relevance là ưu tiên chính, khoảng cách là tie-break:**

~~~json
{
  "sort": [
    {
      "_score": "desc"
    },
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    }
  ]
}
~~~

Trong trường hợp thứ hai, document liên quan hơn có thể đứng trước dù xa hơn. Khoảng cách chỉ phân định khi score bằng nhau.

Khi sort theo field thay vì score, Elasticsearch có thể không tính score cho từng hit. Nếu cần cả khoảng cách sort và _score để hiển thị/điều tra, có thể bật track_scores; hãy đo thêm chi phí.

### 8.3. Kết hợp relevance và khoảng cách bằng scoring

Nếu muốn khoảng cách ảnh hưởng mức độ ưu tiên nhưng không phải tiêu chí sort tuyệt đối, hãy cân nhắc distance_feature query hoặc function_score thay vì sắp xếp distance trước _score.

Distance feature tạo tín hiệu score suy giảm theo khoảng cách với một pivot. Nó phù hợp khi kết quả gần hơn được ưu tiên nhưng relevance văn bản vẫn quan trọng.

~~~http
POST /places-geo-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "coffee"
          }
        }
      ],
      "should": [
        {
          "distance_feature": {
            "field": "location",
            "origin": "10.7769,106.7009",
            "pivot": "2km",
            "boost": 1
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "open"
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_score": "desc"
    }
  ]
}
~~~

Distance feature làm tăng điểm cho document gần origin theo cách suy giảm theo pivot. Đây là scoring, không phải geo distance sort và cũng không tự giới hạn bán kính. Nếu có giới hạn khoảng cách bắt buộc, vẫn cần geo_distance filter.

## 9. Pagination với geo distance sort

Khi có nhiều kết quả, ứng dụng có thể phân trang. Offset pagination với from/size phù hợp cho trang đầu và các trang nông; deep pagination nên cân nhắc search_after.

### 9.1. Dùng tie-breaker duy nhất

Một sort phù hợp cho search_after:

~~~http
POST /places-geo-lab/_search
{
  "size": 20,
  "query": {
    "geo_distance": {
      "distance": "20km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

Mỗi hit có mảng sort values. Ví dụ rút gọn:

~~~json
{
  "_id": "place-102",
  "sort": [
    0.72,
    "place-102"
  ]
}
~~~

Để lấy trang tiếp theo, gửi chính xác các sort values của hit cuối trang trước vào search_after:

~~~http
POST /places-geo-lab/_search
{
  "size": 20,
  "query": {
    "geo_distance": {
      "distance": "20km",
      "location": {
        "lat": 10.7769,
        "lon": 106.7009
      }
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km"
      }
    },
    {
      "place_id": "asc"
    }
  ],
  "search_after": [
    0.72,
    "place-102"
  ]
}
~~~

Giá trị trên chỉ minh họa. Ứng dụng phải dùng sort array thực tế từ hit cuối trang, không tự tính lại hoặc làm tròn khoảng cách trước khi gửi search_after.

### 9.2. Dùng Point in Time cho pagination ổn định

Nếu index thay đổi giữa các trang, document mới được thêm hoặc tọa độ được cập nhật có thể làm thứ tự thay đổi. Với pagination cần một snapshot nhất quán, cân nhắc Point in Time (PIT) kết hợp search_after.

Luồng tổng quát:

1. Mở PIT cho index cần tìm.
2. Gửi search request có PIT, cùng query và sort.
3. Lấy sort array của hit cuối.
4. Gửi trang tiếp theo bằng search_after và PIT mới nhất được trả về nếu response cập nhật PIT ID.
5. Đóng PIT khi hoàn tất.

PIT không làm sort địa lý rẻ hơn; nó giúp các trang đọc cùng một trạng thái dữ liệu trong thời gian giữ PIT. Cần giới hạn keep_alive và số phiên pagination đang mở.

## 10. Field không có tọa độ và index không đồng nhất

### 10.1. Document thiếu location

Document không có giá trị geo_point không thể tạo khoảng cách địa lý có ý nghĩa. Nếu chức năng chỉ hiển thị địa điểm có tọa độ, thêm exists filter:

~~~json
{
  "exists": {
    "field": "location"
  }
}
~~~

Đừng phụ thuộc vào thứ tự ngầm định của document thiếu tọa độ. Hãy quyết định rõ chúng có được phép xuất hiện hay không.

### 10.2. Alias chứa index không có field geo_point

Một alias có thể trỏ tới nhiều index khác mapping. Nếu một index không có field location, geo distance sort có thể báo lỗi khi field không được mapping ở index đó.

Có thể dùng ignore_unmapped trong geo sort khi muốn bỏ qua index không có field tương ứng:

~~~json
{
  "_geo_distance": {
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    },
    "order": "asc",
    "unit": "km",
    "ignore_unmapped": true
  }
}
~~~

Đây không phải cách thay thế việc chuẩn hóa mapping. Với hệ thống dài hạn, nên thống nhất mapping geo_point cho mọi index được truy vấn qua alias. Kiểm tra document thiếu giá trị và index thiếu mapping là hai trường hợp khác nhau.

## 11. Các lựa chọn liên quan: geo_distance query và geo_bounding_box

### 11.1. Geo distance query

Geo distance query chọn document có điểm nằm trong một bán kính:

~~~json
{
  "geo_distance": {
    "distance": "3km",
    "location": {
      "lat": 10.7769,
      "lon": 106.7009
    }
  }
}
~~~

Nó trả lời "document có nằm đủ gần không?". Nó không tự xếp document gần hơn lên trước.

### 11.2. Geo bounding box query

Geo bounding box chọn document nằm trong một hình chữ nhật địa lý xác định bởi hai góc:

~~~json
{
  "geo_bounding_box": {
    "location": {
      "top_left": {
        "lat": 10.80,
        "lon": 106.68
      },
      "bottom_right": {
        "lat": 10.75,
        "lon": 106.73
      }
    }
  }
}
~~~

Bounding box phù hợp khi UI có viewport bản đồ và muốn lấy các điểm trong vùng nhìn thấy. Nó không tương đương với bán kính quanh một tâm; bốn góc của hình chữ nhật có thể xa tâm hơn cạnh.

### 11.3. Chọn query theo nhu cầu

| Nhu cầu | Công cụ |
|---|---|
| Trong bán kính 5 km | geo_distance query |
| Sắp xếp gần nhất trước | _geo_distance sort |
| Cả giới hạn 5 km và gần nhất trước | geo_distance query + _geo_distance sort |
| Trong vùng bản đồ đang nhìn | geo_bounding_box query |
| Tăng score cho document gần hơn | distance_feature hoặc function_score |
| Tìm đường đi/thời gian di chuyển | Dịch vụ routing chuyên dụng |

## 12. Tối ưu hiệu năng và chất lượng dữ liệu

### 12.1. Lọc tập document trước khi sort

Dùng filter cho category, status, tenant và bán kính nếu nghiệp vụ cho phép. Điều này giảm số document cần xếp hạng/thu thập và bảo đảm kết quả tuân thủ điều kiện nghiệp vụ.

### 12.2. Giới hạn size

Không trả hàng nghìn địa điểm nếu giao diện chỉ hiển thị 20. Sử dụng size hợp lý và search_after khi cần duyệt sâu.

### 12.3. Trả đúng các field cần thiết

Dùng _source filtering:

~~~json
{
  "_source": {
    "includes": [
      "place_id",
      "name",
      "category",
      "location"
    ]
  }
}
~~~

Nếu UI cần khoảng cách, đọc geo distance sort value và gắn metadata unit vào response DTO. Tránh trả toàn bộ document nếu không cần.

### 12.4. Chuẩn hóa dữ liệu tại ingest

- Kiểm tra latitude/longitude trong miền hợp lệ.
- Chuyển tọa độ từ nguồn ngoài về một định dạng thống nhất.
- Không đảo thứ tự lon/lat.
- Kiểm tra giá trị null, 0,0 hoặc tọa độ mặc định không có ý nghĩa.
- Lưu nguồn và thời điểm cập nhật tọa độ nếu nghiệp vụ cần audit.
- Xác định rõ một document đại diện cho một điểm hay nhiều điểm.

### 12.5. Không tính khoảng cách trong ứng dụng nếu Elasticsearch đã trả sort value

Nếu chỉ cần khoảng cách từ origin đến geo_point được dùng để sort, dùng sort value do Elasticsearch trả về để tránh tính hai lần và khác biệt đơn vị/thuật toán. Nếu cần chỉ đường hoặc khoảng cách theo mạng lưới giao thông, đây là bài toán khác và cần dịch vụ routing.

### 12.6. Đo hiệu năng với dữ liệu gần thực tế

Đánh giá:
- Số document match filter.
- Số shard và phân bố địa lý của dữ liệu.
- Số lượng geo_point trên mỗi document.
- Kích thước page.
- Latency p50/p95/p99.
- Payload response.
- Chi phí của nested query/sort và inner hits nếu có.

Không kết luận distance sort nhanh/chậm chỉ từ index lab vài document.

## 13. Tích hợp Java và Spring Data Elasticsearch

### 13.1. Entity với GeoPoint

Spring Data Elasticsearch có thể ánh xạ geo_point bằng GeoPoint và annotation GeoPointField.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.GeoPointField;
import org.springframework.data.elasticsearch.core.geo.GeoPoint;

@Document(indexName = "places")
public class PlaceDocument {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String placeId;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @GeoPointField
    private GeoPoint location;

    // constructors/getters/setters omitted
}
~~~

Tên package và khả năng ánh xạ có thể thay đổi theo phiên bản Spring Data Elasticsearch. Kiểm tra dependency dự án và mapping thực tế trên index bằng Get Mapping API.

### 13.2. DTO cho điểm gốc

Không nên truyền hai số double rời rạc qua nhiều tầng mà không đặt tên:

~~~java
public record GeoOrigin(double latitude, double longitude) {
    public GeoOrigin {
        if (latitude < -90 || latitude > 90) {
            throw new IllegalArgumentException("latitude out of range");
        }
        if (longitude < -180 || longitude > 180) {
            throw new IllegalArgumentException("longitude out of range");
        }
    }
}
~~~

DTO giúp tránh nhầm thứ tự tọa độ và kiểm tra miền giá trị ngay tại biên ứng dụng.

### 13.3. REST DSL là hợp đồng rõ ràng

Request cần được tạo tương đương:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "open"
          }
        },
        {
          "geo_distance": {
            "distance": "5km",
            "location": {
              "lat": 10.7769,
              "lon": 106.7009
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {
          "lat": 10.7769,
          "lon": 106.7009
        },
        "order": "asc",
        "unit": "km",
        "distance_type": "arc"
      }
    },
    {
      "place_id": "asc"
    }
  ]
}
~~~

Với Elasticsearch Java API Client, builder cho GeoDistanceSort và GeoDistanceQuery có thể biểu diễn cùng DSL. Tên generated type/overload phụ thuộc phiên bản client; hãy xác nhận JSON serialize đúng trước khi triển khai.

### 13.4. Pseudocode Java API Client

~~~java
// PSEUDOCODE: tên builder và overload phụ thuộc Elasticsearch Java API Client version.
GeoLocation origin = GeoLocation.of(g -> g.latlon(p -> p
    .lat(10.7769)
    .lon(106.7009)
));

Query radiusFilter = Query.of(q -> q.geoDistance(g -> g
    .field("location")
    .distance("5km")
    .location(origin)
));

SortOptions distanceSort = SortOptions.of(s -> s.geoDistance(g -> g
    .field("location")
    .location(origin)
    .order(SortOrder.Asc)
    .unit(DistanceUnit.Kilometers)
    .distanceType(GeoDistanceType.Arc)
));

SearchRequest request = SearchRequest.of(s -> s
    .index("places")
    .size(20)
    .query(radiusFilter)
    .sort(distanceSort)
);
~~~

Đây là pseudocode mô tả cấu trúc, không cam kết biên dịch nguyên trạng trên mọi phiên bản. Tên GeoLocation, GeoDistanceSort, DistanceUnit, GeoDistanceType và cách tạo query có thể khác theo generated client. Hãy dùng IDE/compiler theo dependency dự án và kiểm tra request JSON cuối cùng.

### 13.5. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp ElasticsearchOperations và NativeQuery để xây dựng query native. Với geo distance sort, cách tạo sort phụ thuộc phiên bản Spring Data và Elasticsearch Java API Client.

Một kiến trúc service phù hợp:

1. API nhận origin, bán kính, category và page size.
2. Validator kiểm tra latitude/longitude, bán kính tối đa và allowlist category.
3. Service tạo geo_distance filter.
4. Query builder tạo _geo_distance sort và tie-break field.
5. Response mapper đọc hit source và sort values.
6. DTO trả distance cùng unit rõ ràng.

Không nhận index name, field sort hoặc bán kính tùy ý từ client nếu chưa allowlist/giới hạn.

## 14. Lab thực hành: tìm địa điểm gần nhất

**Môi trường:** Elasticsearch development/staging có quyền tạo index và search. Dùng Kibana Dev Tools hoặc REST client. Chỉ sử dụng index lab.

### Bước 1 — Tạo mapping và nạp dữ liệu

Chạy mapping và bulk data ở mục 2. Kiểm tra _count trả sáu document.

### Bước 2 — Sắp xếp tất cả địa điểm theo khoảng cách

Chạy request ở mục 3.1 với origin 10.7769, 106.7009. Quan sát các hit và sort value. Địa điểm gần origin có distance nhỏ hơn và đứng trước.

### Bước 3 — Giới hạn trong 5 km

Chạy request ở mục 3.3. So sánh số hit với bước 2. Document ở xa có thể còn trong kết quả bước 2 nhưng bị loại ở bước 3.

### Bước 4 — Chỉ lấy quán cà phê đang mở

Chạy request ở mục 3.4. Kiểm tra:
- Category phải là cafe.
- Status phải là open.
- Có location trong bán kính.
- Sort value tăng dần theo khoảng cách.

### Bước 5 — Đổi đơn vị

Chạy lại sort với unit m và so với km. Giá trị khoảng cách đổi đơn vị nhưng thứ tự gần/xa không đổi.

### Bước 6 — Thử multi-valued geo_point

Tạo index brands có branch_locations là geo_point nhiều giá trị. Nạp một số brand có nhiều chi nhánh và thử mode min, max, avg. Quan sát một document có thể có nhiều khoảng cách nhưng chỉ một giá trị đại diện được dùng để sort.

### Bước 7 — Thử nested branches

Chạy mapping, bulk data và nested query/sort ở mục 7. Quan sát inner_hits trả chi nhánh khớp. Thử bỏ nested sort filter trong môi trường lab để thấy tại sao sort có thể dùng nhầm nested branch.

### Bước 8 — Thử search_after

Chạy request ở mục 9.1 với size nhỏ. Sao chép sort array của hit cuối trang vào search_after. Giữ nguyên origin, unit, distance_type và các sort field giữa hai request.

### Bước 9 — Dọn index lab

~~~http
DELETE /places-geo-lab
DELETE /brands-nested-geo-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển sau khi xác nhận không còn dữ liệu cần giữ.

## 15. Bảo mật và quyền riêng tư vị trí

Tọa độ người dùng có thể là dữ liệu nhạy cảm. Hệ thống cần:

- Chỉ thu thập vị trí khi có mục đích và quyền phù hợp.
- Không ghi tọa độ chính xác vào log ứng dụng nếu không cần.
- Giới hạn quyền truy cập index có vị trí.
- Không đưa origin hoặc vị trí cá nhân vào URL/log nếu body request phù hợp hơn.
- Xác định thời gian lưu và quy trình xóa dữ liệu vị trí.
- Giới hạn bán kính và số kết quả để tránh truy vấn quá rộng.
- Không cho client tự bỏ qua tenant/status/ACL filter.
- Cân nhắc làm tròn hoặc giảm độ chính xác khi chức năng không cần vị trí chính xác.

Nếu người dùng chỉ cần tìm theo khu vực, có thể dùng tọa độ tâm khu vực hoặc bounding box thay vì lưu vị trí GPS chính xác của họ.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Địa điểm xuất hiện ở quốc gia khác | Đảo latitude và longitude | Dùng object lat/lon hoặc kiểm tra thứ tự [lon, lat] |
| Có kết quả cách rất xa | Chỉ dùng geo sort, không có radius filter | Thêm geo_distance query |
| Địa điểm gần nhất không đứng đầu | order desc hoặc sort khác được đặt ưu tiên trước | Kiểm tra sort order và thứ tự sort clauses |
| Không sort được field location | Mapping chưa phải geo_point | Kiểm tra mapping và reindex nếu cần |
| Document thiếu location gây kết quả khó hiểu | Chưa xác định chính sách dữ liệu thiếu tọa độ | Dùng exists filter hoặc xử lý ingest |
| Alias báo field geo không được mapping | Các index trong alias không đồng nhất | Chuẩn hóa mapping hoặc ignore_unmapped có chủ đích |
| Sort theo brand branch trả khoảng cách sai nghiệp vụ | Multi-valued field dùng mode không phù hợp | Chọn min/max/avg/median rõ ràng |
| Không biết branch nào được chọn | Dùng mảng geo_point thường thay vì nested | Dùng nested objects và inner_hits |
| Brand match branch mở nhưng sort theo branch đóng | Nested sort thiếu filter tương ứng | Dùng nested sort filter giống nested query |
| Kết quả gần như nhau đổi thứ tự | Khoảng cách bằng nhau và không có tie-break | Thêm keyword/numeric field duy nhất |
| search_after bỏ sót/trùng hit | Sort config thay đổi hoặc không dùng sort array thực tế | Giữ nguyên sort và copy giá trị hit cuối |
| Khoảng cách hiển thị sai đơn vị | Không chỉ định unit hoặc UI hiểu sai sort value | Khai báo unit và metadata response |
| Kết quả gần nhưng đường đi xa | Khoảng cách đường chim bay khác routing distance | Dùng dịch vụ chỉ đường |
| Search score không có dù query có match | Sort theo field và không yêu cầu track_scores | Bật track_scores nếu thực sự cần và đo chi phí |

## 17. Checklist trước khi đưa vào production

- [ ] Field location được mapping geo_point.
- [ ] Tọa độ đã xác thực và thống nhất thứ tự.
- [ ] API dùng object lat/lon hoặc DTO có tên rõ ràng.
- [ ] Đã xác định sort chỉ sắp xếp hay cần giới hạn bán kính.
- [ ] Nếu cần radius, đã thêm geo_distance filter.
- [ ] Đã chọn distance_type phù hợp.
- [ ] Đã khai báo unit và mode rõ ràng.
- [ ] Với multi-valued field, mode phản ánh đúng nghiệp vụ.
- [ ] Với nested objects, query và nested sort filter khớp nhau.
- [ ] Có tie-break field duy nhất cho pagination.
- [ ] search_after dùng đúng sort array của hit cuối.
- [ ] Đã đánh giá PIT nếu cần pagination nhất quán.
- [ ] Đã lọc status, tenant và quyền truy cập ở server.
- [ ] Payload chỉ chứa các field cần thiết.
- [ ] Đã đo latency và response size trên dữ liệu gần production.
- [ ] Chính sách quyền riêng tư vị trí được xác định.

## 18. Câu hỏi tự kiểm tra

1. geo_point khác geo_shape như thế nào?
2. Trong object geo_point, latitude và longitude được ghi bằng thuộc tính nào?
3. Trong mảng geo_point, thứ tự là [lat, lon] hay [lon, lat]?
4. _geo_distance sort có tự giới hạn bán kính không?
5. Geo distance query và geo distance sort khác nhau thế nào?
6. Khi nào chọn arc thay vì plane?
7. Unit ảnh hưởng giá trị sort trả về ra sao?
8. Mode min và max có ý nghĩa gì với document nhiều geo_point?
9. Vì sao mảng geo_point thường không đủ nếu UI cần ID của chi nhánh gần nhất?
10. Nested sort filter có vai trò gì khi nested query đã lọc branch?
11. Vì sao nên thêm tie-break field?
12. search_after phải dùng giá trị nào từ hit trước?
13. PIT giúp gì khi index thay đổi trong lúc pagination?
14. Khi nào cần ignore_unmapped?
15. Khi nào nên dùng distance_feature thay vì sort theo khoảng cách?
16. Vì sao khoảng cách đường chim bay không thể thay thế thời gian lái xe?
17. Tại sao cần hạn chế ghi tọa độ chính xác vào log?

### Bài tập tình huống

Một nền tảng giao hàng có 50.000 cửa hàng và mỗi thương hiệu có nhiều chi nhánh. Người dùng muốn tìm cửa hàng đang mở trong bán kính 8 km, ưu tiên cửa hàng gần nhất; nếu khoảng cách bằng nhau thì sắp xếp theo mã cửa hàng. Màn hình chi tiết thương hiệu cần hiển thị chi nhánh gần nhất. Ứng dụng có pagination và lưu log tìm kiếm.

Hãy thiết kế:

1. Mapping geo_point cho cửa hàng độc lập và nested branch cho thương hiệu.
2. Query filter status/tenant và geo_distance radius.
3. _geo_distance sort với arc, km và tie-break field.
4. Nested query/sort filter để chỉ xét branch đang mở.
5. inner_hits để trả thông tin branch cụ thể.
6. search_after và PIT cho pagination.
7. DTO Java giữ latitude/longitude đúng thứ tự và distance unit.
8. Giới hạn bán kính, page size và log để bảo vệ quyền riêng tư.
9. Test coordinate order, dữ liệu thiếu location, tie distance và nested branch.

Giải thích vì sao chỉ sort theo khoảng cách không đáp ứng yêu cầu "trong bán kính 8 km" và vì sao khoảng cách đường chim bay không phải ETA giao hàng.

## 19. Tài liệu tham khảo

- [Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point) — mapping và các định dạng tọa độ geo_point.
- [Sort search results — Geo distance sorting](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results#geo-sorting) — _geo_distance sort, unit, mode, distance type và nested sort.
- [Geo distance query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-distance-query) — lọc document trong bán kính.
- [Geo bounding box query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-geo-bounding-box-query) — lọc theo vùng bản đồ.
- [Distance feature query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-distance-feature-query) — dùng khoảng cách làm tín hiệu relevance.
- [Collapse search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/collapse-search-results) — tham khảo mô hình khử trùng kết quả theo field.

**Tiêu chí hoàn thành:** Người học lưu và xác thực geo_point; tạo được geo distance sort gần nhất/xa nhất; kết hợp radius filter với filter nghiệp vụ; chọn đúng arc/plane, unit và mode; xử lý multi-valued và nested locations; phân trang ổn định bằng tie-break/search_after; phân biệt khoảng cách với relevance score và routing distance; đồng thời tích hợp được request/response vào Java/Spring Data Elasticsearch có kiểm soát quyền riêng tư vị trí.
