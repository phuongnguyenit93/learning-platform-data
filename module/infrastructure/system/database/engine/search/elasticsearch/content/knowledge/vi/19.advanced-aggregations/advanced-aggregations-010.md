# Kiểm chứng số liệu aggregation trước dữ liệu thiếu hoặc lệch

## 1. Vì sao phải kiểm chứng aggregation?

Một dashboard có thể hiển thị tổng số sản phẩm, số sản phẩm theo danh mục, giá trung bình, số thương hiệu hoặc số khách hàng duy nhất. Query chạy thành công và response có đủ trường không có nghĩa các con số đã phản ánh đúng dữ liệu nghiệp vụ.

Số liệu aggregation có thể sai lệch hoặc bị hiểu nhầm vì nhiều nguyên nhân:

- **Sai phạm vi:** top-level query đã lọc một phần document; người đọc lại diễn giải kết quả như thống kê toàn index.
- **Thiếu giá trị:** document tồn tại nhưng field không có indexed value do thiếu thuộc tính, `null`, empty array, `null_value`, `ignore_above` hoặc `ignore_malformed`.
- **Khác đơn vị đếm:** `doc_count` đếm document, còn `value_count` đếm số giá trị được index; field nhiều giá trị làm hai số khác nhau.
- **Phân phối lệch:** một số giá trị rất lớn hoặc rất phổ biến có thể làm average, top buckets và các chỉ số tổng hợp dễ gây hiểu lầm.
- **Kết quả phân tán:** `terms` aggregation phân phối công việc qua nhiều shard; top buckets và document count có thể chịu sai số do mỗi shard chỉ gửi một số candidate.
- **Ước lượng gần đúng:** `cardinality` dùng thuật toán ước lượng để đếm giá trị duy nhất, không phải phép đếm exact trong mọi trường hợp.
- **Mô hình document:** nested document, duplicate record hoặc dữ liệu được ingest nhiều lần có thể khiến số đếm khác với số thực thể mà nghiệp vụ muốn đo.

Bài học này xây dựng quy trình kiểm chứng số liệu trước khi đưa aggregation vào dashboard, báo cáo hoặc quyết định nghiệp vụ. Trọng tâm là xác định đúng denominator, nhận diện dữ liệu thiếu, đo ảnh hưởng của outlier, hiểu giới hạn của aggregation phân tán và đối chiếu kết quả bằng REST API.

Bài thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Xác định đúng query scope và mẫu số của mỗi aggregation.
2. Phân biệt `doc_count`, `value_count`, metric `count` và số thực thể duy nhất.
3. Kiểm tra field missing, explicit null, empty string, empty array và giá trị bị loại khỏi index.
4. Phát hiện outlier và phân phối lệch bằng `stats`, `extended_stats` và `percentiles`.
5. Đọc `doc_count_error_upper_bound`, `sum_other_doc_count`, `size` và `shard_size` của `terms`.
6. Dùng `composite` để duyệt tuần tự các bucket theo key.
7. Hiểu sai số của `cardinality` và chọn `precision_threshold` phù hợp.
8. Lập bộ kiểm tra, đối chiếu số liệu và ghi nhận giới hạn trước khi phát hành dashboard.

> **Phạm vi:** Ví dụ sử dụng Elasticsearch REST API qua Kibana Dev Tools Console. Các số liệu response là minh họa hoặc được suy ra từ dữ liệu lab; kết quả thực tế phụ thuộc mapping, shard, query và dữ liệu đã index.

## 2. Xác định query scope và denominator

### 2.1. Aggregation đếm trong tập document nào?

Với aggregation thông thường, top-level query quyết định tập document đầu vào. Bucket aggregation tiếp tục thu hẹp tập đó bằng điều kiện riêng; metric aggregation tính trên document hoặc giá trị thuộc bucket tương ứng.

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category"
      }
    },
    "missing_price": {
      "missing": {
        "field": "price_vnd"
      }
    }
  }
}
~~~

Cả `by_category` và `missing_price` chỉ xét sản phẩm đang hoạt động. Nếu dashboard ghi “số sản phẩm trong toàn catalog” nhưng request có filter `is_active=true`, con số đó thực chất là số sản phẩm đang hoạt động.

Trước khi đọc một số liệu, hãy ghi rõ:

- Index hoặc alias nào được truy vấn?
- Top-level query và filter nào đang áp dụng?
- Aggregation con có thêm điều kiện nào?
- Đơn vị đếm là document, giá trị field, bucket hay thực thể nghiệp vụ?
- Có document bị loại bởi tenant, trạng thái, thời gian hoặc ACL không?

### 2.2. hits.total, doc_count và size không cùng ý nghĩa

| Trường | Ý nghĩa |
|---|---|
| `hits.total` | Số hit khớp query, có thể là exact hoặc lower bound tùy `track_total_hits` |
| `hits.hits` | Các document thực sự được trả về; số lượng bị giới hạn bởi `size` |
| `bucket.doc_count` | Số document thuộc bucket |
| `value_count.value` | Tổng số giá trị được index cho field trong tập document |
| `avg.count` hoặc `stats.count` | Số giá trị hợp lệ mà metric đã dùng để tính |

`size: 0` chỉ yêu cầu không trả danh sách hits. Nó không khiến aggregation xét 0 document. Ngược lại, `size: 10` không giới hạn aggregation ở 10 document đầu.

### 2.3. Đặt tên và lưu denominator ngay trong báo cáo

Khi công bố chỉ số, đừng chỉ ghi “Missing price = 2”. Hãy ghi rõ “2/11 sản phẩm đang hoạt động trong query scope thiếu indexed value ở `price_vnd`”. Mẫu số giúp người đọc phân biệt tỷ lệ thiếu dữ liệu trong kết quả tìm kiếm với tỷ lệ thiếu trên toàn catalog.

Nếu cần tỷ lệ, có thể dùng pipeline aggregation như `bucket_script`, nhưng trước tiên phải xác nhận numerator và denominator cùng query scope và cùng đơn vị đếm. Một phép chia đúng cú pháp vẫn có thể tạo tỷ lệ sai nếu tử số đếm document còn mẫu số đếm giá trị.

### 2.4. Query scope và global scope

Top-level query là một phần của định nghĩa metric. Nếu cố ý dùng `global` để tính baseline trên toàn bộ index, hãy ghi rõ phạm vi rộng hơn này và áp dụng lại tenant/ACL filter bên trong global bucket khi cần.

Trong hệ thống nhiều tenant, tuyệt đối không coi filter tenant ở top-level query là hàng rào bảo mật cho `global`: global bỏ qua query đó. Chỉ trả số liệu sau khi đã xác định lại quyền và phạm vi dữ liệu hợp lệ trong aggregation con.

## 3. Kiểm tra dữ liệu thiếu và đơn vị đếm

### 3.1. doc_count khác value_count

Một document có thể có nhiều giá trị trong cùng field. Ví dụ một sản phẩm có hai tag `coffee` và `grinder`:

- Document đó đóng góp 1 vào `doc_count`.
- Document đó đóng góp 2 vào `value_count` của field `tags`.

Vì vậy `value_count` không phải số document có field, nếu field có thể chứa nhiều giá trị. Khi cần số document có ít nhất một indexed value, có thể dùng `exists` query hoặc lấy tổng document trừ missing bucket trong cùng một query scope.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "tag_values": {
      "value_count": {
        "field": "tags"
      }
    },
    "missing_tags": {
      "missing": {
        "field": "tags"
      }
    }
  }
}
~~~

Đối chiếu `tag_values.value` với số document có tag để nhận ra field nhiều giá trị. Nếu cần biết số lượng document có ít nhất một tag, hãy dùng `exists` trong query hoặc tạo filter aggregation tương ứng; không lấy `value_count` làm mẫu số document.

### 3.2. Metric count và bucket doc_count

Giả sử bucket có 100 document, nhưng `stats.count` của `price_vnd` chỉ bằng 92. Điều đó có nghĩa 8 document thuộc bucket không đóng góp giá trị số cho metric. Có thể chúng thiếu field, explicit null, empty array hoặc giá trị không được index theo mapping.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "active": {
      "filter": {
        "term": {
          "is_active": true
        }
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price_vnd"
          }
        },
        "missing_price": {
          "missing": {
            "field": "price_vnd"
          }
        }
      }
    }
  }
}
~~~

Trong cùng một bucket, `active.doc_count` là số document; `price_stats.count` là số giá trị số đã được metric sử dụng; `missing_price.doc_count` đếm document không có indexed value. Nếu field là single-valued, mapping và dữ liệu sạch, tổng `price_stats.count + missing_price.doc_count` thường phải bằng `active.doc_count`. Với field multi-valued, `value_count` và `stats.count` có thể lớn hơn số document có field.

### 3.3. Missing, null, empty array và empty string

Elasticsearch aggregation dựa trên giá trị được index, không đơn thuần kiểm tra `_source` có chứa key hay không. Với field `keyword`, các trường hợp phổ biến:

| Dữ liệu nguồn | Indexed value điển hình | Có vào missing bucket? |
|---|---|---|
| Không có thuộc tính | Không có | Có |
| `"brand": null` | Không có, trừ khi có `null_value` | Có nếu không có `null_value` |
| `"brand": []` | Không có phần tử | Có |
| `"brand": ""` | Empty keyword term | Không |
| `"brand": ["A", "B"]` | Hai keyword values | Không |

Với `text`, analyzer có thể loại bỏ chuỗi rỗng hoặc chuỗi chỉ có khoảng trắng; cần xem analyzer cụ thể. Không áp dụng kết luận của `keyword` cho mọi kiểu field.

### 3.4. null_value chỉ thay explicit null

Mapping có `null_value` thay explicit null bằng một giá trị thay thế được index. Document không có thuộc tính vẫn missing:

~~~http
PUT /products_null_check
{
  "mappings": {
    "properties": {
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      }
    }
  }
}
~~~

Nếu document gửi `brand: null`, term `UNKNOWN` được index. Nếu document không có `brand`, không có term nào được tạo. Khi kiểm chứng, hãy tách bucket missing khỏi filter tìm giá trị sentinel như `UNKNOWN`.

### 3.5. Mapping có thể làm giá trị trong _source không xuất hiện trong aggregation

Không phải mọi giá trị nhìn thấy trong `_source` đều có thể được tìm hoặc tổng hợp:

- `ignore_above` trên keyword có thể bỏ qua chuỗi vượt ngưỡng; document vẫn tồn tại nhưng field không có indexed value cho chuỗi đó.
- `ignore_malformed` có thể bỏ qua giá trị không đúng kiểu của field thay vì từ chối document; metric không nhìn thấy giá trị bị bỏ qua.
- `null_value` thay explicit null bằng sentinel, do đó thay đổi kết quả missing.
- Analyzer/normalizer có thể biến đổi hoặc loại token; semantics của field cần dựa trên mapping thực tế.

Khi `missing` có số lớn bất thường, kiểm tra cả mapping lẫn `_source`. Chỉ nhìn JSON nguồn sẽ bỏ sót lý do field không có indexed value.

### 3.6. Kiểm tra missing bằng exists

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "must_not": [
        {
          "exists": {
            "field": "price_vnd"
          }
        }
      ]
    }
  }
}
~~~

`must_not exists` chọn document không có indexed value trong hits. `missing` aggregation đếm các document như vậy trong phạm vi aggregation hiện tại. Hai cách nên cho cùng kết quả khi query scope tương đương; nếu khác, kiểm tra lại top-level query, bucket cha và mapping.


## 4. Kiểm chứng phân phối lệch và outlier

### 4.1. Average có thể che khuất phần lớn dữ liệu

Giả sử giá của 9 sản phẩm là:

`180.000, 190.000, 200.000, 210.000, 250.000, 720.000, 950.000, 1.750.000, 8.500.000`

Giá trị 8.500.000 cao hơn hẳn phần còn lại. Average bị kéo lên khoảng 1.438.889, trong khi median (giá trị ở percentile 50) là 250.000. Nếu dashboard chỉ hiển thị average, người đọc có thể nghĩ phần lớn sản phẩm có giá quanh 1,44 triệu, dù một nửa sản phẩm có giá không vượt 250.000.

Average không sai về phép tính; nó chỉ nhạy với outlier. Vì vậy hãy xem phân phối, không chỉ một con số.

### 4.2. Dùng stats và extended_stats

`stats` trả `count`, `min`, `max`, `avg` và `sum`. `extended_stats` bổ sung độ lệch chuẩn, phương sai và các biên mở rộng:

~~~http
GET /products/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "price_stats": {
      "stats": {
        "field": "price_vnd"
      }
    },
    "price_extended": {
      "extended_stats": {
        "field": "price_vnd",
        "sigma": 2
      }
    }
  }
}
~~~

Đọc các trường theo thứ tự:

- `count`: số giá trị field được metric dùng, không mặc định là số document.
- `min` và `max`: kiểm tra miền giá trị và phát hiện outlier rõ rệt.
- `avg`: trung bình số học, nhạy với giá trị cực lớn/cực nhỏ.
- `sum`: hữu ích cho tổng nhưng cần kiểm tra đơn vị và giá trị bất thường.
- `std_deviation` và `variance`: mô tả độ phân tán; độ lệch chuẩn lớn có thể gợi ý phân phối rộng hoặc outlier.

Độ lệch chuẩn không tự chứng minh một giá trị là lỗi. Hãy đối chiếu với quy tắc nghiệp vụ, nguồn dữ liệu và phân vị.

### 4.3. Dùng percentiles để nhìn phân phối

`percentiles` trả về các mốc phân vị. Percentile 50 tương ứng median; percentile 95 cho biết ngưỡng mà khoảng 95% giá trị quan sát không vượt quá:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_percentiles": {
      "percentiles": {
        "field": "price_vnd",
        "percents": [50, 75, 90, 95, 99]
      }
    }
  }
}
~~~

Percentile aggregation mặc định dùng thuật toán ước lượng t-digest trong Elasticsearch. Kết quả là ước lượng gần đúng; sai số có thể phụ thuộc phân phối và cấu hình compression. Không coi mọi percentile là exact chỉ vì response hiển thị số thập phân.

Khi kiểm tra dữ liệu lệch, so sánh median với average, P90/P95/P99 với max và theo dõi thay đổi theo thời gian. Nếu P99 tăng đột biến trong khi median ổn định, có thể có một nhóm nhỏ giá trị cực lớn.

### 4.4. Percentile ranks trả lời câu hỏi ngược

Nếu cần biết một giá trị cụ thể nằm ở đâu trong phân phối, dùng `percentile_ranks`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "price_ranks": {
      "percentile_ranks": {
        "field": "price_vnd",
        "values": [500000, 1000000, 2000000]
      }
    }
  }
}
~~~

Ví dụ câu hỏi nghiệp vụ: “Giá 1.000.000 VND cao hơn bao nhiêu phần trăm sản phẩm?” Percentile rank ước lượng tỷ lệ giá trị nhỏ hơn hoặc bằng mốc đã hỏi. Đây vẫn là phép ước lượng, không phải phân loại sản phẩm đúng/sai.

### 4.5. Không xóa outlier chỉ để average trông đẹp

Khi phát hiện giá trị bất thường, trước tiên hãy xác minh:

1. Đơn vị có thống nhất không (VND hay nghìn VND)?
2. Có nhầm kiểu dữ liệu hoặc parse dấu thập phân không?
3. Có bản ghi duplicate hoặc event bị ingest nhiều lần không?
4. Giá trị có hợp lệ theo nghiệp vụ (hàng công nghiệp, gói số lượng lớn, hàng sưu tầm)?
5. Outlier xuất hiện ở một nguồn, tenant, danh mục hay khoảng thời gian cụ thể nào?

Chỉ loại giá trị khi có quy tắc nghiệp vụ được xác nhận. Nếu cần báo cáo cả tổng thể và tập đã loại trừ theo quy tắc, hãy đặt hai filter bucket có tên rõ ràng và công bố tiêu chí loại trừ.

### 4.6. Cân nhắc metric phù hợp với câu hỏi

| Câu hỏi | Metric nên xem | Giới hạn cần ghi |
|---|---|---|
| Giá trung bình | `avg` | Nhạy với outlier |
| Giá điển hình | `percentiles` ở 50 | Median vẫn có thể không đại diện cho mọi nhóm |
| Ngưỡng cao của phân phối | P90/P95/P99 | Ước lượng, có thể dao động |
| Biên dữ liệu | `min`, `max` | Nhạy với một giá trị lỗi |
| Độ phân tán | `extended_stats` | Độ lệch chuẩn không xác định nguyên nhân |
| Tổng giá trị | `sum` | Phải xác nhận đơn vị và loại trừ duplicate |

## 5. Kiểm chứng terms aggregation trên nhiều shard

### 5.1. Vì sao top buckets có thể có sai số?

`terms` aggregation thường chạy phân tán. Mỗi shard gửi các bucket candidate của shard đó về coordinating node; node điều phối gộp các candidate để tạo top buckets toàn cục.

Với thứ tự mặc định theo document count giảm dần, shard có thể không gửi một term có số lượng vừa phải ở shard đó, dù khi cộng trên mọi shard term ấy có thể thuộc top toàn cục. Điều này khiến một bucket được trả về có thể thiếu một phần document count.

Sai số không phải do dữ liệu mất trong index. Nó đến từ chiến lược chọn candidate trên mỗi shard để giảm lượng dữ liệu trao đổi.

### 5.2. Đọc doc_count_error_upper_bound

Có thể yêu cầu Elasticsearch trả sai số tối đa ước lượng cho từng bucket:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 5,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Response có thể chứa dạng:

~~~json
{
  "aggregations": {
    "top_categories": {
      "doc_count_error_upper_bound": 12,
      "sum_other_doc_count": 430,
      "buckets": [
        {
          "key": "coffee-grinder",
          "doc_count": 120,
          "doc_count_error_upper_bound": 3
        }
      ]
    }
  }
}
~~~

Các con số trên chỉ minh họa cấu trúc:

- `doc_count_error_upper_bound` ở cấp aggregation là upper bound cho sai số document count của bucket theo cấu hình/order được hỗ trợ.
- `doc_count_error_upper_bound` ở từng bucket giúp hiểu riêng sai số của bucket đó.
- `sum_other_doc_count` là tổng document count nằm trong các bucket không được trả về do giới hạn số bucket; nó không phải số document missing.
- `doc_count` là count được gộp cho bucket, có thể là lower count khi upper bound lớn hơn 0.

Với field nhiều giá trị, một document có thể xuất hiện trong nhiều bucket; vì vậy tổng count của các bucket trả về và `sum_other_doc_count` có thể lớn hơn số document unique trong query scope.

Với thứ tự mặc định `_count: desc`, Elasticsearch có thể tính upper bound. Khi sort bucket theo tiêu chí khác, chẳng hạn `_key` hoặc sub-aggregation, sai số có thể không được xác định theo cùng cách; response có thể báo `-1`. Đừng diễn giải `-1` thành zero error.

### 5.3. size và shard_size giải quyết hai việc khác nhau

- `size`: số bucket cuối cùng trả về cho client.
- `shard_size`: số candidate bucket mỗi shard gửi về coordinating node trước khi merge.

Tăng `size` giúp client nhận nhiều bucket hơn, nhưng không nhất thiết làm count của các bucket top chính xác hơn. Tăng `shard_size` thường giúp tăng cơ hội mỗi shard gửi đủ candidate để coordinator tính count chính xác hơn, đổi lại tốn thêm CPU, heap và network.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 10,
        "shard_size": 100,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Hãy tăng `shard_size` có kiểm soát, quan sát error bound, latency, heap và số shard. Không đặt một giá trị lớn tùy tiện cho mọi dashboard.

### 5.4. min_doc_count và shard_min_doc_count

`min_doc_count` áp dụng sau khi các shard đã gộp bucket, nên nó diễn đạt ngưỡng document count toàn cục. `shard_min_doc_count` loại bucket ở từng shard trước khi gửi candidate; nếu đặt quá cao, một term phân tán qua nhiều shard có thể bị loại khỏi mọi candidate dù tổng toàn cục đáng kể.

Khi cần tránh mất term do dữ liệu phân tán, hãy thận trọng với `shard_min_doc_count`. Với yêu cầu kiểm chứng số liệu, bắt đầu từ mặc định và đo sai số trước khi tối ưu.

### 5.5. Không phải mọi kiểu sort terms đều có error bound hữu ích

Mặc định `terms` sắp theo `_count desc`, là trường hợp phổ biến để tìm top term. Nếu sắp theo `_key`, Elasticsearch có thể đảm bảo bucket key theo thứ tự và sai số count có thể bằng zero trong trường hợp được hỗ trợ. Nếu sắp theo metric sub-aggregation hoặc `_count asc`, top bucket toàn cục có thể khó xác định; error bound có thể không khả dụng hoặc kết quả top không có bảo đảm tương tự.

Nếu yêu cầu là “tìm tất cả nhóm và count của từng nhóm”, đừng dùng top-N terms rồi giả định đã có toàn bộ dữ liệu. Hãy cân nhắc `composite` để duyệt bucket theo key.


## 6. Duyệt toàn bộ bucket bằng composite aggregation

### 6.1. Vì sao terms không phải danh sách đầy đủ?

`terms` thường trả top-N bucket theo `size`. Nếu có 50.000 category hoặc customer ID, response mặc định không chứa tất cả. `sum_other_doc_count` cho biết có document nằm trong các bucket bị bỏ lại, nhưng không cung cấp danh sách đầy đủ các key đó.

Khi cần kiểm tra mọi nhóm, dùng `composite` aggregation. Composite tạo các bucket theo một hoặc nhiều nguồn key và cho phép phân trang bằng `after`.

### 6.2. Request đầu tiên

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Response rút gọn có thể chứa:

~~~json
{
  "aggregations": {
    "all_categories": {
      "after_key": {
      "category": "coffee-beans"
      },
      "buckets": [
        {
          "key": {
            "category": "accessory"
          },
          "doc_count": 3
        },
        {
          "key": {
            "category": "coffee-beans"
          },
          "doc_count": 4
        }
      ]
    }
  }
}
~~~

Ví dụ chỉ minh họa cấu trúc; thứ tự key phụ thuộc kiểu sort và source definition. Hãy lưu nguyên `after_key` response trả về.

### 6.3. Request tiếp theo

Gửi giá trị `after` bằng `after_key` của response trước:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "after": {
          "category": "coffee-beans"
        },
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Lặp lại đến khi không còn bucket hoặc response không có `after_key`. Không tự tạo `after` từ bucket cuối nếu response đã cung cấp `after_key`; dùng đúng token server trả về.

### 6.4. Composite nhiều key

Có thể nhóm theo nhiều nguồn key, ví dụ category và brand:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "category_brand": {
      "composite": {
        "size": 100,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          },
          {
            "brand": {
              "terms": {
                "field": "brand",
                "missing_bucket": true
              }
            }
          }
        ]
      }
    }
  }
}
~~~

`missing_bucket: true` yêu cầu composite tạo bucket cho document thiếu giá trị được index ở source đó. Nếu bỏ tùy chọn này, document thiếu source value có thể không xuất hiện trong composite buckets. Đây là một khác biệt cần ghi nhận khi kiểm tra tổng.

Composite hữu ích cho export, reconciliation và duyệt toàn bộ key. Nó không phải thay thế trực tiếp cho top-N theo metric: composite sắp xếp theo key sources, không cho bạn yêu cầu “top 10 category theo doanh thu” như một terms order. Với mục tiêu top-N theo metric, dùng aggregation phù hợp và hiểu sai số; với mục tiêu liệt kê toàn bộ key, composite là lựa chọn phù hợp hơn.

### 6.5. Composite không miễn phí

Duyệt hết bucket vẫn có chi phí tỷ lệ với số lượng key và số trang. Hãy:

- Chọn page size phù hợp để cân bằng số request và payload.
- Giữ nguyên query, source definition và sort giữa các trang.
- Lưu `after_key` từ response, không suy diễn token.
- Đặt timeout và giới hạn concurrency.
- Dùng PIT nếu cần snapshot ổn định khi index thay đổi trong quá trình duyệt.
- Xử lý missing bucket rõ ràng cho từng source.


## 7. Kiểm chứng cardinality và số thực thể duy nhất

### 7.1. Cardinality là ước lượng

`cardinality` aggregation dùng HyperLogLog++ để ước lượng số giá trị duy nhất. Thuật toán này giảm bộ nhớ so với việc lưu toàn bộ tập key, nhưng kết quả là ước lượng và có thể sai lệch một lượng nhỏ.

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id"
      }
    }
  }
}
~~~

Không gọi kết quả này là exact count nếu nghiệp vụ yêu cầu đối soát chính xác. Với dashboard xu hướng hoặc số liệu quy mô lớn, cardinality thường hữu ích; với thanh toán, kiểm toán hoặc đối soát cần số exact, phải chọn phương pháp xác nhận khác.

### 7.2. Điều chỉnh precision_threshold

`precision_threshold` điều chỉnh độ chính xác kỳ vọng và chi phí bộ nhớ của cardinality:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    }
  }
}
~~~

Trong Elasticsearch, giá trị mặc định thường là 3.000 và mức tối đa được hỗ trợ là 40.000. Ngưỡng cao hơn thường cải thiện độ chính xác, đặc biệt ở cardinality thấp/trung bình, nhưng tăng tài nguyên. Đây không phải cam kết rằng mọi kết quả nhỏ hơn ngưỡng đều exact.

Chọn ngưỡng bằng cách so sánh với một tập dữ liệu có thể kiểm đếm exact, đo sai số thực tế trên nhiều phân phối và cân nhắc số shard/concurrent aggregation. Không tăng lên 40.000 cho mọi request theo thói quen.

### 7.3. Field cardinality phải có semantics đúng

Đếm distinct customer_id chỉ có ý nghĩa nếu:

- Field có mapping hỗ trợ aggregation, thường là keyword hoặc numeric có doc values.
- Giá trị customer ID được chuẩn hóa nhất quán (ví dụ không có cả C-001 và c-001 nếu chúng là cùng một khách hàng).
- Missing customer ID được xử lý theo yêu cầu: bỏ khỏi distinct count hay gom vào nhóm chưa định danh.
- ID không bị tái sử dụng giữa tenant nếu chỉ muốn đếm khách hàng toàn hệ thống.

Nếu ID chỉ duy nhất trong tenant, distinct customer toàn hệ thống có thể cần key kết hợp tenant và customer ID. Đừng đếm một field không đủ định danh rồi diễn giải thành số người dùng duy nhất.

### 7.4. Đối chiếu cardinality bằng composite

Với tập dữ liệu nhỏ hoặc tác vụ kiểm toán offline, có thể dùng composite để duyệt toàn bộ key duy nhất rồi đếm số bucket. Ví dụ:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "customer_keys": {
      "composite": {
        "size": 500,
        "sources": [
          {
            "customer": {
              "terms": {
                "field": "customer_id"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Duyệt hết trang bằng `after_key` và đếm số bucket trả về. Cách này tốn nhiều request và cần xử lý snapshot nếu dữ liệu thay đổi; nó phù hợp làm phép đối chiếu offline hơn là chạy đồng bộ trên mọi request dashboard.

Không cộng `doc_count` của các bucket để ra số khách hàng unique: một khách hàng có thể có nhiều document. Đếm số key duy nhất, hoặc dùng cardinality và ghi rõ đây là ước lượng.


## 8. Kiểm tra mô hình document và duplicate

### 8.1. Một document không luôn tương đương một thực thể nghiệp vụ

Elasticsearch đếm document. Nếu mỗi đơn hàng có nhiều dòng hàng được index thành document riêng, `doc_count` có thể là số dòng chứ không phải số đơn hàng. Nếu event được ingest lặp với ID khác nhau, aggregation sẽ đếm cả bản sao.

Trước khi đặt tên metric, hãy xác định entity được lưu là product, order, order line, event hay nested child. Nếu cần số đơn hàng duy nhất nhưng index lưu nhiều document cho mỗi đơn, hãy dùng một field định danh đơn hàng và đếm distinct (cardinality ước lượng hoặc quy trình exact phù hợp).

### 8.2. Nested document có đơn vị đếm riêng

Chỉ dùng ví dụ này khi field `offers` được khai báo mapping type `nested`. Nested aggregation chạy trên nested documents, nên `doc_count` ở trong nested scope đếm nested child chứ không phải parent documents. Nếu cần quay lại đếm parent, dùng `reverse_nested`:

~~~http
GET /products/_search
{
  "size": 0,
  "aggs": {
    "offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller_id"
          },
          "aggs": {
            "parent_products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
~~~

`offers.by_seller.buckets[*].doc_count` đếm nested offer documents theo seller. `parent_products.doc_count` trong mỗi bucket đếm số parent product có ít nhất một offer thuộc seller đó. Hai con số trả lời hai câu hỏi khác nhau.

### 8.3. Kiểm tra duplicate trước khi dùng count

Các cách kiểm tra thường gặp:

- Đối chiếu số document với số business ID distinct.
- Tìm cùng event ID hoặc external ID xuất hiện nhiều lần.
- Kiểm tra idempotency key và quy tắc `_id` khi ingest.
- So sánh tổng theo nguồn, tenant và time window.
- Dùng `terms` hoặc composite trên ID để phát hiện key có `doc_count > 1` trong tập kiểm toán có thể xử lý.

Không tự động xóa duplicate chỉ vì hai document có cùng nội dung. Hãy xác nhận khóa định danh và quy tắc nghiệp vụ trước khi sửa dữ liệu.

## 9. Quy trình kiểm chứng số liệu trước khi phát hành

Một quy trình thực tế nên thực hiện theo thứ tự sau:

1. **Chốt câu hỏi nghiệp vụ:** đang đếm document, giá trị, nhóm hay entity duy nhất?
2. **Chốt phạm vi:** index/alias, tenant, thời gian, trạng thái và query filter.
3. **Kiểm tra mapping:** field type, doc values, analyzer/normalizer, `null_value`, `ignore_above`, `ignore_malformed`.
4. **Kiểm tra missing:** so sánh `doc_count`, metric `count`, `value_count`, `missing` và `exists`.
5. **Kiểm tra phân phối:** xem `min`, `max`, `avg`, median và các percentile.
6. **Kiểm tra bucket:** đọc error bound, `sum_other_doc_count`, `size`, `shard_size`; dùng composite nếu phải duyệt hết key.
7. **Kiểm tra unique:** ghi rõ cardinality là estimate; đối chiếu exact trên mẫu hoặc batch audit khi cần.
8. **Kiểm tra entity model:** xác nhận duplicate, nested child và parent count.
9. **Đối chiếu độc lập:** chọn một mẫu có thể tính tay hoặc so với nguồn chuẩn/SQL warehouse có cùng snapshot và cùng filter.
10. **Ghi lại giới hạn:** thời điểm dữ liệu, query scope, mapping version, thuật toán approximate và sai số đã chấp nhận.


## 10. Lab REST API: kiểm chứng missing, skew, terms và cardinality

Lab tạo index `aggregation_validation_demo` với ba primary shards và 12 sản phẩm giả lập. Dữ liệu có explicit null, field absent, empty string, empty array, multi-value tags, customer ID lặp và một giá trị giá rất lớn. Thực hiện trên cluster thực hành; nếu index đã tồn tại, hãy chọn tên mới và thay nhất quán trong mọi request, không xóa index có dữ liệu thật.

### 10.1. Bước 1 — Tạo mapping và shard

~~~http
PUT /aggregation_validation_demo
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": {
        "type": "keyword",
        "null_value": "UNKNOWN"
      },
      "is_active": { "type": "boolean" },
      "in_stock": { "type": "boolean" },
      "price_vnd": { "type": "long" },
      "customer_id": { "type": "keyword" },
      "tags": { "type": "keyword" }
    }
  }
}
~~~

Ba primary shards giúp minh họa aggregation phân tán. `number_of_replicas: 0` chỉ để lab cục bộ gọn hơn; môi trường production cần replica phù hợp yêu cầu availability.

### 10.2. Bước 2 — Index dữ liệu có chủ đích

~~~http
POST /aggregation_validation_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 950000, "customer_id": "C-1", "tags": ["coffee", "grinder"] }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "grinder", "brand": null, "is_active": true, "in_stock": false, "price_vnd": 1750000, "customer_id": "C-1", "tags": ["coffee", "premium"] }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee grinder compact", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 720000, "customer_id": "C-2", "tags": ["coffee", "compact"] }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee beans roasted", "category": "beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 180000, "customer_id": "C-3", "tags": ["coffee", "beans"] }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee beans daily", "category": "beans", "is_active": true, "in_stock": true, "price_vnd": 190000, "customer_id": "C-3", "tags": ["coffee", "beans"] }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee beans organic", "category": "beans", "brand": "", "is_active": true, "in_stock": true, "price_vnd": 210000, "customer_id": "C-4", "tags": ["beans", "organic"] }
{ "index": { "_id": "P-107" } }
{ "product_id": "P-107", "title": "Coffee grinder industrial", "category": "grinder", "brand": "Acme", "is_active": true, "in_stock": true, "price_vnd": 8500000, "customer_id": "C-5", "tags": ["industrial", "grinder"] }
{ "index": { "_id": "P-108" } }
{ "product_id": "P-108", "title": "Coffee accessory filter", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "price_vnd": 250000, "customer_id": "C-6", "tags": ["accessory"] }
{ "index": { "_id": "P-109" } }
{ "product_id": "P-109", "title": "Coffee accessory brush", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "price_vnd": null, "customer_id": "C-6", "tags": ["accessory", "coffee"] }
{ "index": { "_id": "P-110" } }
{ "product_id": "P-110", "title": "Coffee accessory scoop", "category": "accessory", "brand": "Other", "is_active": true, "in_stock": true, "tags": [] }
{ "index": { "_id": "P-111" } }
{ "product_id": "P-111", "title": "Coffee grinder archived", "category": "grinder", "brand": "Acme", "is_active": false, "in_stock": false, "price_vnd": 1100000, "customer_id": "C-7", "tags": ["coffee", "grinder"] }
{ "index": { "_id": "P-112" } }
{ "product_id": "P-112", "title": "Coffee beans espresso", "category": "beans", "brand": "RoastCo", "is_active": true, "in_stock": true, "price_vnd": 200000, "customer_id": "C-8", "tags": ["coffee", "beans"] }
~~~

Dữ liệu có chủ đích:

- P-102 gửi `brand: null`; mapping thay explicit null bằng term `UNKNOWN`.
- P-105 không có thuộc tính brand; đây là missing thật.
- P-106 có brand là empty string; với keyword, đây là một term đã index.
- P-109 có `price_vnd: null`; P-110 không có price; cả hai không có indexed value cho giá.
- P-110 có `tags: []`; không có tag nào được index và customer ID cũng bị thiếu.
- P-101 và P-102 cùng customer C-1; P-104 và P-105 cùng customer C-3; P-108 và P-109 cùng customer C-6.
- P-107 có giá 8.500.000 VND để tạo outlier; P-111 inactive để kiểm tra query scope.

### 10.3. Bước 3 — Đếm denominator và missing trong cùng scope

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "active_products": {
      "filter": {
        "match_all": {}
      },
      "aggs": {
        "price_stats": {
          "stats": {
            "field": "price_vnd"
          }
        },
        "missing_price": {
          "missing": {
            "field": "price_vnd"
          }
        },
        "missing_brand": {
          "missing": {
            "field": "brand"
          }
        },
        "missing_tags": {
          "missing": {
            "field": "tags"
          }
        },
        "tag_value_count": {
          "value_count": {
            "field": "tags"
          }
        }
      }
    }
  }
}
~~~

Với dữ liệu mẫu, bucket active có 11 document. Giá có 9 indexed values, nên `price_stats.count` bằng 9 và `missing_price.doc_count` bằng 2 (P-109, P-110). `missing_brand.doc_count` bằng 1 (P-105); P-102 không missing vì explicit null đã được thay bằng UNKNOWN. `missing_tags.doc_count` bằng 1 (P-110). `tag_value_count.value` bằng 19 vì field tags nhiều giá trị và một document có thể đóng góp hai term.

Đây là đối chiếu quan trọng: 11 document không đồng nghĩa 11 giá trị price hoặc 11 tag values.

### 10.4. Bước 4 — So sánh average với median và outlier

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "price_stats": {
      "extended_stats": {
        "field": "price_vnd",
        "sigma": 2
      }
    },
    "price_percentiles": {
      "percentiles": {
        "field": "price_vnd",
        "percents": [50, 75, 90, 95, 99]
      }
    }
  }
}
~~~

Giá active có 9 giá trị với tổng 12.950.000 VND; average xấp xỉ 1.438.889 VND, trong khi median là 250.000 VND. Chênh lệch lớn do P-107 có giá 8.500.000 VND. Hãy quan sát P90/P95/P99 và max để hiểu đuôi phân phối; không loại P-107 nếu chưa xác minh giá trị đó là lỗi nghiệp vụ.

### 10.5. Bước 5 — Kiểm tra top categories và error metadata

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category",
        "size": 2,
        "show_term_doc_count_error": true
      }
    }
  }
}
~~~

Theo dữ liệu mẫu, count toàn cục là grinder = 4, beans = 4, accessory = 3. Với `size: 2`, response trả hai bucket có count 4 và `sum_other_doc_count` là 3 cho bucket accessory bị bỏ khỏi response. Vì sample nhỏ, error bound có thể bằng 0; điều đó không chứng minh terms luôn exact ở dữ liệu lớn. Hãy kiểm tra metadata và thử dataset phân tán lớn hơn nếu cần đánh giá sai số shard candidate.

### 10.6. Bước 6 — Duyệt tất cả category bằng composite

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "all_categories": {
      "composite": {
        "size": 2,
        "sources": [
          {
            "category": {
              "terms": {
                "field": "category"
              }
            }
          }
        ]
      }
    }
  }
}
~~~

Dữ liệu có ba key: accessory (3), beans (4), grinder (4). Lấy `after_key` từ response rồi gửi request tiếp theo với thuộc tính `after` bên trong composite. Tiếp tục đến hết bucket; không giả định một trang đã chứa toàn bộ category.

### 10.7. Bước 7 — So sánh cardinality với distinct keys

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 0,
  "query": {
    "term": {
      "is_active": true
    }
  },
  "aggs": {
    "estimated_unique_customers": {
      "cardinality": {
        "field": "customer_id",
        "precision_threshold": 10000
      }
    },
    "missing_customer": {
      "missing": {
        "field": "customer_id"
      }
    },
    "customer_document_counts": {
      "terms": {
        "field": "customer_id",
        "size": 20
      }
    }
  }
}
~~~

Với dữ liệu mẫu, các customer ID có indexed value là C-1, C-2, C-3, C-4, C-5, C-6 và C-8; cardinality kỳ vọng xấp xỉ 7, missing customer là 1 (P-110). `customer_document_counts` cho thấy C-1, C-3 và C-6 có hai document mỗi ID. Số document có customer ID là 10 nhưng số customer duy nhất là 7.

Cardinality là estimate; sample nhỏ giúp quan sát semantics chứ không chứng minh sai số bằng 0 ở quy mô lớn.

### 10.8. Bước 8 — Tách query scope khỏi global scope

~~~http
GET /aggregation_validation_demo/_search
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "coffee grinder"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  },
  "aggs": {
    "all_products": {
      "global": {},
      "aggs": {
        "active_products": {
          "filter": {
            "term": {
              "is_active": true
            }
          }
        }
      }
    }
  }
}
~~~

Hits chỉ gồm bốn grinder đang active (P-101, P-102, P-103, P-107). Global bucket bắt đầu từ cả 12 document; bucket con active_products đếm 11. Điều này minh họa hai denominator khác nhau trong cùng response.

Đừng thay đổi nhiều yếu tố cùng lúc. Nếu kết quả lệch, cô lập nguyên nhân theo query scope, mapping, phân phối, shard hoặc entity model rồi chạy lại cùng một bộ kiểm chứng.


## 11. Lỗi thường gặp và cách chẩn đoán

### 11.1. Metric count nhỏ hơn bucket doc_count

**Nguyên nhân:** document thuộc bucket nhưng field metric thiếu indexed value; có thể do missing, explicit null, empty array, ignore_above hoặc ignore_malformed.

**Cách xử lý:** chạy missing aggregation và exists query trong cùng query scope; kiểm tra mapping và _source; xác nhận field là single-valued hay multi-valued trước khi đối chiếu count.

### 11.2. Value_count lớn hơn số document

**Nguyên nhân:** field chứa nhiều giá trị trên một document.

**Cách xử lý:** dùng doc_count nếu câu hỏi là số document; dùng value_count nếu câu hỏi là số indexed values. Không dùng value_count làm denominator document.

### 11.3. Average cao bất thường

**Nguyên nhân:** outlier, sai đơn vị, duplicate hoặc phân phối lệch.

**Cách xử lý:** so sánh median/P50, P90/P95/P99, min/max và extended_stats; chia theo nguồn hoặc danh mục để tìm nhóm gây lệch. Chỉ loại giá trị theo quy tắc đã xác nhận.

### 11.4. Terms bucket count lệch so với nguồn đối chiếu

**Nguyên nhân:** shard candidate bị giới hạn, order không hỗ trợ error bound hữu ích, shard_min_doc_count quá cao hoặc hai nguồn đối chiếu không cùng snapshot/query scope.

**Cách xử lý:** đọc doc_count_error_upper_bound và sum_other_doc_count; giữ order mặc định count giảm dần nếu cần error bound; thử tăng shard_size có kiểm soát; dùng composite để duyệt toàn bộ key và đối chiếu.

### 11.5. Tổng terms bucket không bằng tổng document

**Nguyên nhân:** response chỉ trả top-N, một document có thể có nhiều giá trị field, field missing hoặc filter/query scope khác nhau.

**Cách xử lý:** kiểm tra size, sum_other_doc_count, missing bucket và multi-valued field. Không cộng doc_count các bucket nếu document có thể thuộc nhiều key.

### 11.6. Cardinality khác số đếm tay

**Nguyên nhân:** cardinality là ước lượng; key có thể chưa chuẩn hóa hoặc mẫu đối chiếu không cùng scope.

**Cách xử lý:** xác nhận field ID, tenant, missing policy và query scope; điều chỉnh precision_threshold dựa trên benchmark; dùng composite scan hoặc nguồn đối chiếu exact cho batch kiểm toán.

### 11.7. Global aggregation trả số lớn hơn dự kiến

**Nguyên nhân:** global bỏ qua toàn bộ top-level query, bao gồm tenant, trạng thái và ACL filter trong query.

**Cách xử lý:** áp dụng lại các điều kiện được phép trong aggregation con hoặc không dùng global. Kiểm tra bảo mật trước khi trả số liệu.

### 11.8. Nested count bị hiểu thành parent count

**Nguyên nhân:** nested aggregation đếm nested documents.

**Cách xử lý:** dùng reverse_nested để quay lại parent scope nếu câu hỏi nghiệp vụ là số parent document; đặt tên metric để phân biệt child count và parent count.

## 12. Bài tập tự kiểm tra

### Bài 1 — Denominator của missing

Top-level query chọn 500 sản phẩm đang hoạt động. Missing aggregation cho field brand trả doc_count bằng 25.

**Đáp án:** Tỷ lệ thiếu brand là 25/500 = 5% trong tập sản phẩm đang hoạt động. Không diễn giải thành 5% toàn index nếu query không bao gồm mọi sản phẩm.

### Bài 2 — Doc count và value count

Có 10 document. Sáu document có một tag, hai document có ba tag, hai document không có tag.

**Đáp án:** doc_count của tập là 10; value_count của tags là 6 + 2×3 = 12; missing tags là 2. Không dùng 12 làm số document có tag.

### Bài 3 — Explicit null với null_value

Mapping keyword có null_value = UNKNOWN. Document A gửi brand null; document B không gửi field brand.

**Đáp án:** A được index với UNKNOWN và không thuộc missing; B không có indexed value và thuộc missing. Muốn thống kê explicit null đã thay thế, lọc term UNKNOWN.

### Bài 4 — Outlier ảnh hưởng average

Chín giá trị là 180.000, 190.000, 200.000, 210.000, 250.000, 720.000, 950.000, 1.750.000 và 8.500.000.

**Đáp án:** Average xấp xỉ 1.438.889; median là 250.000. Giá trị lớn nhất kéo average lên; xem percentile và xác minh nghiệp vụ trước khi loại.

### Bài 5 — Terms và shard_size

Terms trả top 5 bucket. sum_other_doc_count lớn và doc_count_error_upper_bound khác 0.

**Đáp án:** Có document thuộc bucket không được trả về và count của bucket top có upper bound sai số. Kiểm tra size, shard_size và query scope; không coi top 5 là danh sách đầy đủ.

### Bài 6 — Composite hay terms?

Báo cáo cần duyệt tất cả 80.000 customer ID và đếm document của từng ID.

**Đáp án:** Dùng composite pagination theo customer ID, lặp theo after_key đến hết. Terms top-N không bảo đảm trả đủ tất cả key. Composite không trực tiếp sắp theo metric count.

### Bài 7 — Cardinality

Cardinality customer_id trả 9.980. Nghiệp vụ cần exact count cho đối soát hóa đơn.

**Đáp án:** Không coi 9.980 là exact vì cardinality là estimate. Dùng quy trình exact/batch audit phù hợp, chẳng hạn composite scan trên snapshot và đối chiếu nguồn chuẩn.

### Bài 8 — Nested count

Một sản phẩm có bốn offers. Nested aggregation đếm 4; reverse_nested đếm 1.

**Đáp án:** Có bốn nested offer documents thuộc một parent product. Nếu dashboard cần số sản phẩm, dùng reverse_nested count.

## 13. Checklist trước khi công bố số liệu

- [ ] Metric có mô tả rõ entity và đơn vị đếm.
- [ ] Index/alias, query scope, tenant, trạng thái và time window đã được ghi nhận.
- [ ] Denominator và numerator dùng cùng query scope.
- [ ] Đã phân biệt hits.total, doc_count, value_count và metric count.
- [ ] Đã kiểm tra missing, explicit null, empty array và empty string.
- [ ] Đã kiểm tra null_value, ignore_above, ignore_malformed và analyzer/normalizer.
- [ ] Đã xác nhận field single-valued hay multi-valued.
- [ ] Đã xem min, max, average, median và các percentile khi phân phối lệch.
- [ ] Outlier được xác minh theo nghiệp vụ trước khi loại.
- [ ] Terms aggregation có kiểm tra doc_count_error_upper_bound và sum_other_doc_count.
- [ ] size, shard_size, min_doc_count và shard_min_doc_count có chủ đích.
- [ ] Composite được dùng khi cần duyệt toàn bộ key.
- [ ] Cardinality được ghi rõ là estimate; precision_threshold đã benchmark.
- [ ] Duplicate, nested child và parent count được phân biệt.
- [ ] Số liệu được đối chiếu trên cùng snapshot với nguồn độc lập khi cần.
- [ ] Đã ghi lại sai số, thời điểm dữ liệu, mapping và giới hạn của metric.

## 14. Ghi nhớ trọng tâm

Một aggregation trả response hợp lệ chưa đảm bảo số liệu đúng với câu hỏi nghiệp vụ. Hãy xác định query scope và denominator trước; phân biệt document count với value count; kiểm tra missing theo indexed value và mapping; xem median/percentile khi dữ liệu lệch.

Terms aggregation có thể có sai số count trong môi trường nhiều shard và chỉ trả top-N bucket. Hãy đọc error bound, sum_other_doc_count, size và shard_size; dùng composite khi cần duyệt tất cả key. Cardinality là ước lượng, cần chọn precision_threshold và đối chiếu khi yêu cầu exact. Với nested data hoặc duplicate, xác định rõ document nào đại diện cho thực thể nghiệp vụ.

Chỉ công bố số liệu sau khi đã kiểm tra query scope, dữ liệu thiếu, phân phối, shard behavior và đơn vị đếm; ghi rõ giới hạn để người dùng hiểu con số đang đo điều gì.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Terms aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-terms-aggregation): size, shard_size, min_doc_count, error bounds và sum_other_doc_count.
- [Elasticsearch — Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation): phân trang bucket bằng after key và missing_bucket.
- [Elasticsearch — Cardinality aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-cardinality-aggregation): HyperLogLog++, precision_threshold và sai số ước lượng.
- [Elasticsearch — Percentiles aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-percentile-aggregation): phân vị và t-digest.
- [Elasticsearch — Extended stats aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-extendedstats-aggregation): variance, standard deviation và sigma bounds.
- [Elasticsearch — Value count aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-metrics-valuecount-aggregation): đếm số indexed values.
- [Elasticsearch — Missing aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-missing-aggregation): bucket document không có indexed value.
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query): kiểm tra field có indexed value.
- [Elasticsearch — Nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-nested-aggregation): aggregation trên nested documents.
- [Elasticsearch — Reverse nested aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-reverse-nested-aggregation): quay từ nested scope về parent documents.
- [Elasticsearch — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword): null_value, ignore_above và keyword indexing.
- [Elasticsearch — Mapping numeric fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): numeric mapping và ignore_malformed.
