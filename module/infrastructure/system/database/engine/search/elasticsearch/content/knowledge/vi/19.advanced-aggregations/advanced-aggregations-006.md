# Significant Terms và phát hiện giá trị nổi bật trong Elasticsearch

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Aggregation nâng cao** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Elasticsearch lập chỉ mục document để tìm kiếm toàn văn, phân tích dữ liệu và hỗ trợ các ứng dụng Java/Spring. Khi làm báo cáo, một câu hỏi thường gặp là: *những giá trị nào xuất hiện nổi bật trong một nhóm document so với toàn bộ tập dữ liệu?*

Ví dụ:

- Trong nhóm sản phẩm audio, những tag nào đặc trưng hơn so với toàn bộ catalog?
- Trong phản hồi của khách hàng vừa đánh giá thấp, chủ đề nào xuất hiện nhiều bất thường so với tất cả phản hồi?
- Trong đơn hàng của một chiến dịch, nhãn sản phẩm nào nổi bật hơn nền dữ liệu thông thường?
- Trong một nhóm sự kiện lỗi, những mã hoặc loại lỗi nào tập trung nhiều hơn so với traffic bình thường?

**Terms aggregation** trả về các term có số document cao. **Significant Terms** đi xa hơn: nó so sánh tần suất term trong **foreground set** (tập document đang quan tâm) với tần suất trong **background set** (tập tham chiếu), rồi xếp hạng các term có mức độ nổi bật thống kê cao.

Sau bài học, bạn có thể:

1. Giải thích foreground set, background set và ý nghĩa của significance.
2. Phân biệt significant_terms với terms aggregation.
3. Chọn field có mapping phù hợp và thiết kế query xác định foreground.
4. Dùng background_filter để chọn tập tham chiếu đúng ngữ cảnh.
5. Hiểu vai trò của heuristic như JLH, chi-square và mutual information.
6. Điều chỉnh size, shard_size, min_doc_count và shard_min_doc_count.
7. Đọc doc_count, bg_count, score và diễn giải kết quả có trách nhiệm.
8. Dùng sub-aggregation để phân tích thêm các term nổi bật.
9. Phân biệt significant_terms với significant_text.
10. Tích hợp aggregation vào Java/Spring, tối ưu hiệu năng và bảo vệ dữ liệu.

> **Nguyên tắc:** Significant Terms tìm những term có mức độ đại diện khác thường cho tập foreground so với background. Một term xuất hiện nhiều chưa chắc nổi bật; một term nổi bật cũng không chứng minh quan hệ nhân quả hay ý nghĩa thống kê theo nghĩa p-value.

## 2. Từ tần suất đến mức độ nổi bật

Giả sử catalog có 100.000 sản phẩm, trong đó 8.000 sản phẩm thuộc danh mục audio. Tag **bluetooth** xuất hiện ở 5.000 sản phẩm audio, nhưng cũng xuất hiện ở 40.000 sản phẩm trong toàn catalog. Tag **noise_cancelling** xuất hiện ở 2.500 sản phẩm audio và chỉ 3.000 sản phẩm trong toàn catalog.

Nếu chỉ nhìn số lượng trong nhóm audio, bluetooth có nhiều document hơn. Nhưng noise_cancelling có tính đặc trưng cho nhóm audio cao hơn vì nó tập trung mạnh trong foreground so với background.

### 2.1. Foreground set

Foreground set là tập document đang được phân tích. Với aggregation trên Search API, nó thường được xác định bởi query ở cấp cao nhất.

Ví dụ:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

Trong ví dụ, foreground là các document thỏa category=audio và status=active. Aggregation tìm tag nổi bật trong nhóm đó.

### 2.2. Background set

Background set là tập tham chiếu để so sánh. Mặc định, nó là toàn bộ document trong index được aggregation xét. Có thể giới hạn tập này bằng background_filter.

Background cần đại diện cho bối cảnh mà ta muốn so sánh. Ví dụ:

- So sánh sản phẩm audio với toàn catalog: background là toàn catalog.
- So sánh sản phẩm audio đang hoạt động với mọi sản phẩm đang hoạt động: background nên lọc status=active.
- So sánh phản hồi thấp điểm trong một tenant với mọi phản hồi của tenant đó: background nên giới hạn cùng tenant.
- So sánh lỗi của một phiên bản ứng dụng với traffic của cùng môi trường: background nên giới hạn cùng môi trường.

Foreground và background nên có quan hệ hợp lý. Thông thường foreground là một tập con của background. Nếu foreground có document không nằm trong background, tỷ lệ so sánh có thể khó diễn giải.

### 2.3. Hình dung hai tập

~~~mermaid
flowchart TD
    ALL["Background set: toàn bộ sản phẩm đang hoạt động"] --> SUB["Foreground set: sản phẩm audio đang hoạt động"]
    SUB --> TERMS["Đếm tag trong foreground"]
    ALL --> BASE["Đếm tag trong background"]
    TERMS --> COMPARE["So sánh tỷ lệ và heuristic"]
    BASE --> COMPARE
    COMPARE --> RESULT["Các tag nổi bật"]
~~~

Background không phải lúc nào cũng là “mọi document trong cluster”. Nó là corpus tham chiếu của phép phân tích, và cần được chọn theo câu hỏi nghiệp vụ.

## 3. Significant Terms khác Terms như thế nào?

Hai aggregation đều tạo bucket theo term nhưng trả lời hai câu hỏi khác nhau.

| Tiêu chí | terms | significant_terms |
|---|---|---|
| Câu hỏi | Term nào xuất hiện nhiều nhất? | Term nào nổi bật hơn trong foreground so với background? |
| Căn cứ xếp hạng | Count hoặc metric được chỉ định | Significance heuristic |
| Tập tham chiếu | Không cần background corpus riêng | So sánh foreground với background |
| Kết quả | Bucket và doc_count | Bucket, doc_count, bg_count, score |
| Trường hợp dùng | Top category, top brand, top tag | Đặc trưng của nhóm, chủ đề khác thường |
| Diễn giải | Độ phổ biến | Mức độ nổi bật tương đối |

Ví dụ terms aggregation:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "top_tags": {
      "terms": {
        "field": "tags",
        "size": 10,
        "order": {
          "_count": "desc"
        }
      }
    }
  }
}
~~~

Query này tìm 10 tag có nhiều document nhất trong nhóm audio. Một tag phổ biến trên toàn catalog vẫn có thể đứng đầu.

Đổi sang significant_terms:

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  }
}
~~~

Aggregation sẽ cân nhắc mức phổ biến trong foreground so với background. Một tag ít hơn về số lượng tuyệt đối vẫn có thể đứng cao nếu nó tập trung đặc biệt trong nhóm audio.

### 3.1. Không thay thế nhau

Dùng terms khi cần top value phổ biến. Dùng significant_terms khi câu hỏi có dạng “điều gì đặc trưng cho nhóm này so với nền chung?”. Trong dashboard thực tế, có thể hiển thị cả hai: top tags để biết độ phổ biến và significant tags để biết đặc trưng.

## 4. Field mapping và dữ liệu đầu vào

significant_terms cần field có các giá trị term mà Elasticsearch có thể phân nhóm. Với tag, category, brand hoặc mã phân loại, keyword thường là lựa chọn phù hợp.

Ví dụ mapping:

~~~http
PUT /catalog-significance-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "rating": { "type": "half_float" },
      "price_minor": { "type": "long" },
      "tenant_id": { "type": "keyword" }
    }
  }
}
~~~

### 4.1. Vì sao tags dùng keyword?

Một sản phẩm có thể có nhiều tag:

~~~json
{
  "product_id": "A001",
  "category": "audio",
  "tags": ["bluetooth", "noise_cancelling", "wireless"]
}
~~~

Field keyword giữ mỗi giá trị như một term chính xác. Điều này phù hợp với phân nhóm tag, category và mã.

Nếu field là text, analyzer sẽ tách nội dung thành token. Khi muốn phân tích các token từ mô tả tự nhiên, hãy cân nhắc significant_text (phần 12) thay vì coi nguyên câu mô tả là một giá trị keyword.

### 4.2. Multi-valued field

Một document có thể chứa nhiều giá trị trong cùng field tags. Bucket doc_count biểu thị số document có chứa term đó, không phải tổng số lần chuỗi được lặp trong _source.

Nếu một document chứa cùng tag lặp nhiều lần trong mảng, hãy chuẩn hóa dữ liệu ở tầng ingest để tránh cách hiểu sai về số lượng và giảm dữ liệu dư thừa.

### 4.3. Field không phù hợp

Không dùng text field có fielddata bị bật một cách tùy tiện chỉ để aggregation chạy. Fielddata có thể tiêu tốn heap lớn. Với tag, hãy tạo multi-field keyword khi cần cả full-text search lẫn phân nhóm chính xác:

~~~json
{
  "name": {
    "type": "text",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
~~~

Sau đó dùng name.keyword nếu mục tiêu là phân tích giá trị tên chính xác. Đối với từ trong nội dung mô tả, significant_text là aggregation chuyên dụng.

## 5. Lab: catalog và tag nổi bật

Ta tạo một tập dữ liệu nhỏ để hiểu cách xây dựng query. Dataset lab chỉ minh họa cấu trúc; số lượng nhỏ không đủ để đánh giá chất lượng heuristic như trên dữ liệu production.

### 5.1. Tạo index

~~~http
PUT /catalog-significance-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "rating": { "type": "half_float" },
      "price_minor": { "type": "long" }
    }
  }
}
~~~

### 5.2. Nạp sản phẩm mẫu

~~~http
POST /catalog-significance-lab/_bulk?refresh=wait_for
{"index":{"_id":"A001"}}
{"product_id":"A001","name":"Tai nghe chống ồn không dây","category":"audio","status":"active","brand":"Acme","tags":["bluetooth","noise_cancelling","wireless"],"rating":4.8,"price_minor":1590000}
{"index":{"_id":"A002"}}
{"product_id":"A002","name":"Tai nghe Bluetooth thể thao","category":"audio","status":"active","brand":"RunSound","tags":["bluetooth","waterproof","wireless","sport"],"rating":4.4,"price_minor":1190000}
{"index":{"_id":"A003"}}
{"product_id":"A003","name":"Tai nghe chụp tai studio","category":"audio","status":"active","brand":"StudioX","tags":["wired","studio","noise_cancelling"],"rating":4.6,"price_minor":2490000}
{"index":{"_id":"A004"}}
{"product_id":"A004","name":"Loa Bluetooth mini","category":"audio","status":"active","brand":"Acme","tags":["bluetooth","portable","wireless"],"rating":4.3,"price_minor":790000}
{"index":{"_id":"A005"}}
{"product_id":"A005","name":"Micro USB thu âm","category":"audio","status":"active","brand":"StudioX","tags":["usb","studio","recording"],"rating":4.5,"price_minor":990000}
{"index":{"_id":"C001"}}
{"product_id":"C001","name":"Bàn phím cơ","category":"computer","status":"active","brand":"KeyPro","tags":["mechanical","gaming","usb"],"rating":4.7,"price_minor":1290000}
{"index":{"_id":"C002"}}
{"product_id":"C002","name":"Chuột không dây Bluetooth","category":"computer","status":"active","brand":"Acme","tags":["bluetooth","wireless","office"],"rating":4.2,"price_minor":590000}
{"index":{"_id":"C003"}}
{"product_id":"C003","name":"Màn hình gaming","category":"computer","status":"active","brand":"ViewMax","tags":["gaming","display","high_refresh"],"rating":4.6,"price_minor":4290000}
{"index":{"_id":"H001"}}
{"product_id":"H001","name":"Camera an ninh Wi-Fi","category":"home","status":"active","brand":"SafeHome","tags":["wifi","security","wireless"],"rating":4.1,"price_minor":1890000}
{"index":{"_id":"H002"}}
{"product_id":"H002","name":"Ổ cắm thông minh","category":"home","status":"active","brand":"SafeHome","tags":["wifi","smart_home","energy"],"rating":4.0,"price_minor":390000}
{"index":{"_id":"X001"}}
{"product_id":"X001","name":"Tai nghe cũ","category":"audio","status":"inactive","brand":"OldBrand","tags":["bluetooth","noise_cancelling"],"rating":3.2,"price_minor":490000}
~~~

Bulk request dùng NDJSON: mỗi action line theo sau bởi một source line. Trong production, không ghép JSON nhiều dòng thành một object duy nhất; giữ đúng định dạng newline-delimited và kiểm tra errors cùng từng item trong response.

### 5.3. Foreground audio đang hoạt động

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2
      }
    }
  }
}
~~~

Foreground là các sản phẩm audio active. Background mặc định là corpus của index. Trong dataset nhỏ, các tag như noise_cancelling, studio, sport có thể được nhận diện là đặc trưng hơn so với tag rất phổ biến trên toàn catalog. Kết quả cụ thể phụ thuộc số liệu, heuristic và shard; không nên ghi cứng thứ hạng giả định.

### 5.4. Giới hạn background bằng background_filter

Giả sử ta chỉ muốn so sánh các sản phẩm active. Query foreground vẫn là audio active, còn background filter loại sản phẩm inactive khỏi tập tham chiếu:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2,
        "background_filter": {
          "term": {
            "status": "active"
          }
        }
      }
    }
  }
}
~~~

background_filter thay đổi corpus tham chiếu cho phép so sánh. Nó không phải filter bổ sung cho hits và không thay thế query foreground. Nếu foreground bao gồm document không thỏa background filter, kết quả có thể khó diễn giải; hãy đồng bộ điều kiện chung trong query và background.

### 5.5. So sánh hai corpus

Chạy cùng query hai lần:

1. Không có background_filter: foreground audio active so với toàn bộ index.
2. Có background_filter status=active: foreground audio active so với toàn bộ sản phẩm active.

Một term có thể thay đổi score vì tỷ lệ nền đã thay đổi. Điều này không có nghĩa dữ liệu term trong foreground đổi; chỉ có corpus tham chiếu khác.

## 6. Đọc response của Significant Terms

Response bucket thường có các trường:

- key: term được phân tích.
- doc_count: số document foreground chứa term.
- bg_count: số document background chứa term.
- score: điểm significance theo heuristic đã chọn.

Ví dụ response rút gọn minh họa:

~~~json
{
  "aggregations": {
    "notable_tags": {
      "doc_count": 5,
      "buckets": [
        {
          "key": "noise_cancelling",
          "doc_count": 2,
          "bg_count": 3,
          "score": 0.42
        },
        {
          "key": "studio",
          "doc_count": 2,
          "bg_count": 2,
          "score": 0.31
        }
      ]
    }
  }
}
~~~

Các con số score trong ví dụ chỉ là dữ liệu minh họa để giải thích hình dạng response, không phải kết quả được tính từ lab hay cam kết về thứ hạng. Hãy gọi API trên cluster để lấy số liệu thực.

### 6.1. doc_count và bg_count

doc_count là số document trong foreground có term. bg_count là số document trong background có term. Cần đọc hai giá trị cùng kích thước foreground/background để hiểu mức độ tập trung.

Ví dụ giả sử foreground có 1.000 document và background có 10.000 document:

- Term A có 500 document foreground và 5.000 document background: tỷ lệ lần lượt là 50% và 50%.
- Term B có 200 document foreground và 250 document background: tỷ lệ lần lượt là 20% và 2,5%.

A phổ biến hơn về count tuyệt đối trong foreground, nhưng B tập trung trong foreground mạnh hơn so với nền. Đây là lý do cần xét tỷ lệ trên cả hai corpus thay vì chỉ so sánh doc_count và bg_count riêng lẻ.

### 6.2. score không phải xác suất

Significance score:

- Không phải xác suất một term “thuộc về” nhóm.
- Không phải p-value mặc định.
- Không phải confidence interval.
- Không phải xác suất một sự kiện gây ra sự kiện khác.
- Không thể so sánh tùy tiện giữa các heuristic hoặc giữa các corpus có quy mô khác nhau.

Dùng score để xếp hạng candidate term trong cùng ngữ cảnh và heuristic. Nếu cần kiểm định thống kê nghiêm ngặt, thiết kế quy trình thống kê chuyên biệt ngoài aggregation và hiệu chỉnh multiple testing phù hợp.

## 7. Heuristic: Elasticsearch đánh giá mức độ nổi bật như thế nào?

significant_terms dùng một significance heuristic để so sánh tần suất foreground với background. Heuristic khác nhau có thể tạo thứ hạng khác nhau vì chúng nhấn mạnh những đặc tính thống kê khác nhau.

### 7.1. JLH heuristic

JLH là heuristic mặc định phổ biến của significant_terms. Nó ưu tiên các term có tỷ lệ xuất hiện trong foreground tăng rõ so với background, đồng thời xét mức độ phổ biến của term trong foreground.

Dễ hiểu theo trực giác:

- Term xuất hiện nhiều ở foreground nhưng cũng rất phổ biến ở background có thể không nổi bật.
- Term hiếm ở cả hai corpus nhưng chỉ có một hit foreground thường không đủ bằng chứng thực tế.
- Term có mức tập trung tăng rõ trong foreground và đủ số document hỗ trợ có thể được xếp cao.

Không diễn giải score JLH như phần trăm tăng trưởng hay xác suất. Nó là điểm của heuristic để xếp hạng term.

### 7.2. Chi-square

Chi-square đánh giá mức độ khác biệt giữa phân bố quan sát được và phân bố kỳ vọng dưới giả định độc lập. Nó có thể hữu ích khi muốn đo mức liên hệ giữa việc xuất hiện term và membership của foreground/background.

Cấu hình minh họa:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "heuristic": {
          "chi_square": {
            "include_negatives": false
          }
        }
      }
    }
  }
}
~~~

include_negatives kiểm soát việc có xét các liên hệ âm theo heuristic được hỗ trợ hay không. Với mục tiêu tìm term đặc trưng xuất hiện nhiều hơn trong foreground, thường chỉ quan tâm positive association. Hãy kiểm tra phiên bản và schema heuristic trước khi dùng tham số cụ thể.

Chi-square nhạy với kích thước mẫu. Một chênh lệch nhỏ có thể có ý nghĩa thống kê ở tập rất lớn nhưng không nhất thiết có giá trị nghiệp vụ.

### 7.3. Mutual information

Mutual information đo mức độ thông tin mà sự xuất hiện của term cung cấp về việc document thuộc foreground hay background. Nó hữu ích khi muốn xem term nào gắn với membership của nhóm.

Ví dụ:

~~~json
{
  "heuristic": {
    "mutual_information": {
      "include_negatives": false
    }
  }
}
~~~

Không nhầm mutual information với “term quan trọng nhất” theo mọi mục tiêu. Kết quả vẫn phụ thuộc corpus, sample size, cách lọc và lựa chọn positive/negative association.

### 7.4. Các heuristic khác

Elasticsearch có thể cung cấp thêm heuristic như gnd, percentage và script_heuristic tùy phiên bản. Chúng dựa trên cách tính và giả định khác nhau. Nếu sử dụng heuristic khác JLH:

1. Đọc tài liệu đúng phiên bản Elasticsearch.
2. Chạy cùng foreground/background và cùng min_doc_count.
3. So sánh top terms và độ ổn định qua các sample.
4. Đánh giá bằng người hiểu nghiệp vụ hoặc nhãn kiểm chứng.
5. Không chuyển ngưỡng score từ heuristic này sang heuristic khác.

### 7.5. Chọn heuristic theo câu hỏi

| Mục tiêu | Cách tiếp cận |
|---|---|
| Tìm term nổi bật theo hành vi mặc định | Bắt đầu với JLH |
| Phân tích liên hệ theo bảng tần suất | Thử chi-square |
| Đo thông tin về membership của nhóm | Thử mutual information |
| Muốn công thức chuyên biệt | Chỉ dùng script heuristic khi có lý do và kiểm soát hiệu năng |

Không có heuristic tốt nhất cho mọi dữ liệu. Hãy coi heuristic là một lựa chọn mô hình thống kê cần được đánh giá, không phải một tham số trang trí.

## 8. Điều chỉnh size, shard_size và ngưỡng đếm

significant_terms là distributed aggregation. Mỗi shard tìm các term candidate cục bộ, gửi candidate lên coordinator, sau đó coordinator tổng hợp và chọn bucket cuối.

### 8.1. size

size là số bucket tối đa trả về cuối cùng. Ví dụ size: 10 yêu cầu 10 term nổi bật nhất theo heuristic.

Không đặt size quá lớn nếu dashboard chỉ hiển thị top 10 hoặc top 20. Nhiều bucket làm tăng response, memory và công việc tổng hợp.

### 8.2. shard_size

shard_size điều khiển số candidate term mỗi shard gửi lên coordinator. Nó thường được đặt lớn hơn size để giảm nguy cơ term quan trọng bị loại ở giai đoạn shard-local.

~~~http
GET /catalog-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "shard_size": 100
      }
    }
  }
}
~~~

Tăng shard_size có thể cải thiện khả năng thu thập candidate nhưng tăng dữ liệu trung gian và memory ở coordinator. Không có giá trị tối ưu chung; đo theo số shard, cardinality và phân bố term.

### 8.3. min_doc_count

min_doc_count là số document tối thiểu trong foreground để bucket được xem xét/trả về. Nó giúp loại term quá hiếm hoặc nhiễu.

Ví dụ:

~~~json
{
  "significant_terms": {
    "field": "tags",
    "min_doc_count": 5,
    "size": 20
  }
}
~~~

Đặt ngưỡng quá cao có thể bỏ lỡ term đặc trưng trong nhóm nhỏ. Đặt quá thấp có thể làm kết quả bị chi phối bởi term chỉ xuất hiện một vài lần.

### 8.4. shard_min_doc_count

shard_min_doc_count đặt ngưỡng candidate ở cấp shard. Nếu quá cao, một term hiếm trong từng shard có thể bị loại trước khi coordinator cộng gộp số liệu, dù tổng count trên toàn cluster đáng kể.

Với dữ liệu phân bố không đều, hãy bắt đầu thận trọng và chỉ tăng sau khi quan sát cardinality, shard distribution và chất lượng kết quả. Đừng nhầm tham số này với min_doc_count áp dụng trên kết quả đã tổng hợp.

### 8.5. Quy trình tuning

1. Chọn foreground/background có ý nghĩa.
2. Bắt đầu với size nhỏ theo nhu cầu giao diện.
3. Đặt min_doc_count đủ loại nhiễu nhưng không loại term hiếm quan trọng.
4. Benchmark với shard_size tăng dần.
5. Kiểm tra term có bị mất do shard-local pruning không.
6. Đo latency, heap, response size và độ ổn định top terms.
7. Lưu cấu hình cùng phiên bản Elasticsearch và corpus dùng để đánh giá.

## 9. background_filter: chọn đúng corpus tham chiếu

Một trong các lỗi phân tích thường gặp là dùng background không phù hợp.

Ví dụ ta phân tích phản hồi tiêu cực trong tenant tenant-a. Nếu foreground chỉ gồm phản hồi của tenant A nhưng background là mọi tenant, kết quả có thể phản ánh khác biệt giữa tenant hơn là chủ đề của phản hồi tiêu cực.

Thiết kế:

~~~http
GET /customer-feedback/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "range": { "rating": { "lte": 2 } } }
      ]
    }
  },
  "aggs": {
    "notable_topics": {
      "significant_terms": {
        "field": "topics",
        "size": 15,
        "background_filter": {
          "term": {
            "tenant_id": "tenant-a"
          }
        }
      }
    }
  }
}
~~~

Foreground là phản hồi điểm thấp của tenant A. Background là mọi document tenant A. Như vậy ta hỏi “chủ đề nào nổi bật trong phản hồi điểm thấp so với toàn bộ phản hồi của tenant A?”.

### 9.1. Background filter không thay thế query filter

- Query filter xác định foreground và cũng giới hạn hits.
- background_filter xác định corpus tham chiếu cho significance calculation.
- post_filter chỉ lọc hits sau khi aggregation đã chạy.

Ba cơ chế có mục tiêu khác nhau. Không dùng background filter để giới hạn dữ liệu được trả trong hits hoặc để thực hiện authorization.

### 9.2. Chọn corpus có thể làm thay đổi kết luận

Một tag nổi bật khi so với toàn catalog có thể không còn nổi bật khi so với riêng nhóm active products. Cả hai kết quả đều có thể đúng, vì chúng trả lời hai câu hỏi khác nhau.

Trong dashboard, hãy ghi rõ nhãn corpus: “nổi bật so với toàn catalog”, “nổi bật so với sản phẩm active” hoặc “nổi bật so với phản hồi cùng tenant”. Đừng hiển thị score mà không giải thích tập tham chiếu.

## 10. Nested aggregation: phân tích sâu các term nổi bật

Có thể đặt sub-aggregation dưới bucket significant term để phân tích thêm document chứa từng term.

Ví dụ, tìm tag nổi bật trong audio rồi tính giá trung bình và phân bố category:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10,
        "min_doc_count": 2
      },
      "aggs": {
        "average_price": {
          "avg": {
            "field": "price_minor"
          }
        },
        "average_rating": {
          "avg": {
            "field": "rating"
          }
        },
        "brands": {
          "terms": {
            "field": "brand",
            "size": 5
          }
        }
      }
    }
  }
}
~~~

Mỗi significant term tạo một bucket chứa document có term đó. Sub-aggregation tính metric và top brand trên tập document tương ứng.

Lưu ý: các sub-aggregation này mô tả document trong bucket; chúng không tự động tính significance lần thứ hai. average_price cũng không có nghĩa term gây ra mức giá đó. Đây là mô tả tương quan của tập document.

### 10.1. Nested document và nested field

Không giả định significant_terms có thể chạy trực tiếp trên mọi field bên trong nested document. Khả năng hỗ trợ phụ thuộc loại aggregation và phiên bản Elasticsearch; hãy kiểm tra compatibility trước khi thiết kế query. Nếu cần phân tích chủ đề của từng review, một lựa chọn dễ kiểm soát là lập chỉ mục mỗi review thành document độc lập với product_id/tenant_id làm field liên kết. Khi đó foreground/background được xác định rõ ở cấp review và significant_terms có thể phân tích field keyword của review.

Object array thông thường cũng không tự động có semantics nested. Chỉ khai báo mapping type nested khi cần bảo toàn quan hệ giữa các field trong từng phần tử. Nếu mô hình hiện tại dùng nested, cân nhắc transform/denormalize dữ liệu phân tích sang index riêng thay vì mặc định lồng significant_terms vào nested aggregation.

## 11. Include, exclude và kiểm soát candidate terms

Có thể giới hạn các term được xem xét bằng include hoặc exclude theo khả năng hỗ trợ của phiên bản và kiểu field.

Ví dụ chỉ xét một nhóm tag đã được định nghĩa:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "include": [
          "noise_cancelling",
          "wireless",
          "studio",
          "sport",
          "bluetooth"
        ],
        "size": 10
      }
    }
  }
}
~~~

include/exclude giới hạn candidate term của aggregation. Chúng không phải authorization và không thay thế filter trên document. Nếu cần cách ly tenant, phải lọc document ở query/backend và xác định background corpus an toàn.

Có thể dùng regex include/exclude trong những trường hợp phù hợp, nhưng regex rộng trên field cardinality cao có thể làm tăng chi phí. Chỉ thêm sau khi benchmark.

## 12. significant_terms và significant_text

Hai aggregation liên quan nhưng dành cho dạng dữ liệu khác nhau.

| Tiêu chí | significant_terms | significant_text |
|---|---|---|
| Field | Field chứa term/value có thể phân nhóm, thường là keyword | Field text đã được phân tích token |
| Mục tiêu | Tag, category, mã, nhãn | Từ/chủ đề nổi bật trong nội dung tự nhiên |
| Tokenization | Dùng term đã được index | Phân tích text thành token |
| Duplicate text | Không tự giải quyết vấn đề nội dung lặp theo cùng cách significant_text | Có filter_duplicate_text trong các phiên bản hỗ trợ |
| Chi phí | Thường phù hợp field có cardinality kiểm soát | Có thể tốn CPU/memory hơn do xử lý text |

Ví dụ significant text:

~~~http
GET /customer-feedback/_search
{
  "size": 0,
  "query": {
    "range": {
      "rating": {
        "lte": 2
      }
    }
  },
  "aggs": {
    "notable_words": {
      "significant_text": {
        "field": "comment",
        "size": 20,
        "filter_duplicate_text": true
      }
    }
  }
}
~~~

significant_text có thể hữu ích khi muốn tìm từ xuất hiện nổi bật trong phản hồi điểm thấp so với các phản hồi khác. Vì nó phải xử lý nội dung text, chi phí có thể cao. Cần giới hạn foreground, chọn field hợp lý và đánh giá memory/latency.

### 12.1. Duplicate text và nội dung template

Nếu hàng nghìn document có cùng một đoạn template như “Cảm ơn bạn đã mua hàng”, từ trong template có thể chi phối thống kê. filter_duplicate_text giúp giảm ảnh hưởng của nội dung trùng lặp trong significant_text theo semantics của phiên bản.

Nó không thay thế chuẩn hóa dữ liệu. Nếu nội dung template có thể tách khỏi nội dung người dùng, tốt hơn nên lưu field riêng và chỉ phân tích phần văn bản có giá trị.

## 13. post_filter, query scope và aggregation scope

Aggregation xử lý document phù hợp với query cấp cao nhất. post_filter chỉ lọc hits sau khi aggregation được tính.

Ví dụ muốn hiển thị tag nổi bật của tất cả sản phẩm active, nhưng hits chỉ hiện category audio:

~~~http
GET /catalog-significance-lab/_search
{
  "size": 10,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "notable_tags": {
      "significant_terms": {
        "field": "tags",
        "size": 10
      }
    }
  },
  "post_filter": {
    "term": {
      "category": "audio"
    }
  }
}
~~~

Ở đây significant terms được tính trên sản phẩm active thuộc mọi category. Hits mới bị lọc thành audio.

Nếu mục tiêu là tìm tag nổi bật trong audio, phải đưa category vào query. Nếu muốn aggregation so sánh audio với toàn active catalog, query foreground là audio active và background set có thể là toàn active catalog qua background_filter hoặc default phù hợp.

Không dùng post_filter hay background_filter như ranh giới bảo mật. Authorization phải được áp dụng server-side cho cả document foreground, corpus background và dữ liệu aggregation có thể tiết lộ.

## 14. Diễn giải kết quả: significance không phải causal inference

Significant terms có thể phát hiện mối liên hệ giữa term và một tập document. Nó không chứng minh term gây ra đặc tính của tập.

Ví dụ:

- Tag noise_cancelling nổi bật trong nhóm audio không chứng minh tag đó làm sản phẩm bán chạy.
- Từ “lỗi thanh toán” nổi bật trong ticket chưa chứng minh một release cụ thể gây lỗi.
- Chủ đề “giao hàng chậm” nổi bật trong review điểm thấp chưa chứng minh toàn bộ đơn hàng giao chậm.

Cần xem xét:

1. **Sample size:** foreground có đủ document không?
2. **Base rate:** term có phổ biến trong background không?
3. **Selection bias:** query foreground có vô tình chọn nhóm đặc biệt?
4. **Confounders:** category, tenant, region, thời gian hoặc campaign có ảnh hưởng?
5. **Duplicate data:** nội dung lặp có làm term nổi bật giả tạo?
6. **Multiple comparisons:** thử quá nhiều term/segment có thể tạo kết quả nổi bật tình cờ.
7. **Stability:** term có còn nổi bật khi thay đổi thời gian hoặc sample không?

Dùng significant terms để tạo giả thuyết và khám phá dữ liệu. Xác nhận bằng phân tích bổ sung, dashboard, cohort hoặc thí nghiệm khi cần kết luận nhân quả.

## 15. Hiệu năng và vận hành

### 15.1. Giới hạn foreground

Foreground quá rộng làm phép so sánh ít ý nghĩa và có thể tốn tài nguyên. Hãy lọc theo category, status, tenant, thời gian hoặc loại sự kiện sao cho phù hợp câu hỏi.

Không lọc quá chặt đến mức sample còn vài document. Một nhóm rất nhỏ có thể tạo term nổi bật không ổn định.

### 15.2. Chọn field và cardinality

- Dùng keyword cho tag/category/brand đã chuẩn hóa.
- Tránh field có cardinality quá cao nếu không có mục tiêu rõ.
- Dùng significant_text khi thực sự cần phân tích text đã token hóa.
- Dùng include/exclude để giới hạn miền term khi có danh sách nghiệp vụ.
- Tránh bật fielddata cho text chỉ để chạy aggregation.

### 15.3. Distributed execution và shard size

Mỗi shard tạo candidate cục bộ. Nếu term phân bố rải rác và không đứng đầu ở shard nào, shard_size quá nhỏ có thể khiến nó không được gửi lên coordinator.

Điều chỉnh shard_size cần cân bằng recall của candidate term với dữ liệu trung gian. shard_min_doc_count cao có thể loại term hiếm ở từng shard. Hãy benchmark trên dữ liệu phân bố giống production.

### 15.4. Cache và request

Không giả định significant terms luôn được cache. Cache phụ thuộc query, segment, request và cơ chế cache của Elasticsearch. Query có corpus background khác nhau, thời gian thay đổi hoặc filter khác nhau có thể có hành vi cache khác.

Theo dõi:

- Search latency P50/P95/P99.
- CPU, heap, GC và search thread pool.
- Số shard tham gia.
- Cardinality của field và số candidate term.
- size, shard_size, min_doc_count.
- Foreground/background document count.
- Timeout, shard failures và kích thước response.

Dùng Profile API có kiểm soát để điều tra query; profiling có overhead và không thay thế benchmark end-to-end.

### 15.5. Giới hạn số bucket

Giữ size vừa đủ với giao diện. Sub-aggregation nhiều tầng có thể nhân số bucket và tăng memory. Nếu cần duyệt một số lượng lớn term theo trang, đánh giá composite aggregation hoặc một pipeline phân tích offline thay vì trả hàng chục nghìn significant buckets trong một request.

## 16. Bảo mật và đa tenant

Significant terms có thể tiết lộ nội dung hoặc xu hướng của nhóm document, ngay cả khi không trả _source. Ví dụ một term rất hiếm trong foreground có thể làm lộ một chiến dịch, sản phẩm hoặc sự kiện nội bộ.

Với multi-tenant:

- Backend lấy tenant từ security context đã xác thực.
- Foreground query luôn giới hạn đúng tenant.
- Background corpus cũng phải được giới hạn theo cùng tenant nếu mục tiêu là so sánh trong tenant.
- Không cho client tự truyền background_filter tùy ý để mở rộng corpus.
- Kiểm tra quyền trên endpoint aggregation giống endpoint search.
- Cân nhắc ngưỡng sample tối thiểu trước khi hiển thị term hiếm.
- Không log nội dung nhạy cảm hoặc query có dữ liệu cá nhân.

Một aggregation không trả document cụ thể vẫn có thể tiết lộ thông tin qua số lượng hoặc term hiếm. Cần đánh giá rủi ro suy luận theo ngữ cảnh dữ liệu và quyền truy cập.

## 17. Java và Spring Boot

### 17.1. Gửi aggregation bằng Java HttpClient và Jackson

Ví dụ dùng Jackson để serialize Query DSL, tránh nối chuỗi JSON thủ công:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

public class SignificantTermsClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();
    private final String baseUrl;
    private final String apiKey;

    public SignificantTermsClient(String baseUrl, String apiKey) {
        this.baseUrl = baseUrl;
        this.apiKey = apiKey;
    }

    public String findNotableAudioTags() throws Exception {
        Map<String, Object> body = Map.of(
            "size", 0,
            "query", Map.of(
                "bool", Map.of(
                    "filter", List.of(
                        Map.of("term", Map.of("category", "audio")),
                        Map.of("term", Map.of("status", "active"))
                    )
                )
            ),
            "aggs", Map.of(
                "notable_tags", Map.of(
                    "significant_terms", Map.of(
                        "field", "tags",
                        "size", 10,
                        "min_doc_count", 2,
                        "background_filter",
                            Map.of("term", Map.of("status", "active"))
                    )
                )
            )
        );

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                baseUrl + "/catalog-significance-lab/_search"
            ))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Significant terms request failed: HTTP "
                    + response.statusCode()
            );
        }

        return response.body();
    }
}
~~~

Trong production, thêm TLS, timeout, credential từ secret manager, giới hạn query, xử lý timeout/shard failures và metrics. Tenant filter phải được tạo từ security context phía server, không lấy trực tiếp từ body của người dùng.

### 17.2. Đọc bucket bằng Jackson

~~~java
JsonNode root = mapper.readTree(responseBody);
JsonNode buckets = root
    .path("aggregations")
    .path("notable_tags")
    .path("buckets");

for (JsonNode bucket : buckets) {
    String term = bucket.path("key").asText();
    long foregroundCount = bucket.path("doc_count").asLong();
    long backgroundCount = bucket.path("bg_count").asLong();
    double significance = bucket.path("score").asDouble();

    // Map vào DTO phục vụ dashboard hoặc bước phân tích tiếp theo.
}
~~~

Không đặt tên trường DTO là probability cho score. Dùng tên như significanceScore để tránh người đọc hiểu nhầm đây là xác suất.

### 17.3. Spring Data Elasticsearch

Spring Data Elasticsearch hỗ trợ native aggregation thông qua NativeQuery và ElasticsearchOperations. Ví dụ cấu trúc builder minh họa:

~~~java
NativeQuery query = NativeQuery.builder()
    .withMaxResults(0)
    .withQuery(q -> q
        .bool(b -> b
            .filter(f -> f
                .term(t -> t
                    .field("category")
                    .value(co.elastic.clients.elasticsearch._types.FieldValue.of("audio"))
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("status")
                    .value(co.elastic.clients.elasticsearch._types.FieldValue.of("active"))
                )
            )
        )
    )
    .withAggregation(
        "notable_tags",
        Aggregation.of(a -> a
            .significantTerms(st -> st
                .field("tags")
                .size(10)
                .minDocCount(2)
            )
        )
    )
    .build();

SearchHits<ProductDocument> result =
    operations.search(query, ProductDocument.class);
~~~

Tên builder và cách truy xuất aggregation response phụ thuộc phiên bản Spring Data Elasticsearch và Elasticsearch Java API Client. Kiểm tra dependency thực tế; nếu DSL cần background_filter hoặc heuristic nâng cao mà builder chưa thuận tiện, có thể dùng raw JSON/Java API Client tương ứng với phiên bản.

## 18. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng terms nhưng mong tìm term nổi bật tương đối | Chỉ thấy term có count lớn | Dùng significant_terms |
| Không hiểu foreground/background | Diễn giải score sai corpus | Ghi rõ hai tập document |
| Background không cùng ngữ cảnh | Kết quả phản ánh khác biệt tenant/status thay vì nhóm cần phân tích | Dùng background_filter hợp lý |
| Foreground không nằm trong background | So sánh khó diễn giải | Đồng bộ điều kiện chung |
| Dùng doc_count như số lần xuất hiện chuỗi | Đếm sai multi-valued documents | Hiểu count theo document |
| Coi score là xác suất hoặc p-value | Kết luận thống kê sai | Gọi đúng là significance score |
| Chỉ nhìn score mà bỏ qua sample size | Term hiếm có thể bị thổi phồng | Dùng min_doc_count và đánh giá ổn định |
| Đặt min_doc_count quá cao | Mất term đặc trưng ít gặp | Tuning theo kích thước foreground |
| Đặt shard_min_doc_count quá cao | Candidate bị loại tại shard | Đặt thận trọng, kiểm tra shard distribution |
| shard_size quá nhỏ | Bỏ lỡ candidate quan trọng | Tăng có kiểm soát và benchmark |
| Dùng field text trực tiếp cho tag aggregation | Tokenization/fielddata không phù hợp | Dùng keyword hoặc significant_text |
| Bật fielddata tùy tiện | Tăng heap | Dùng multi-field keyword |
| Dùng significant_text trên corpus quá lớn | CPU/memory tăng mạnh | Giới hạn foreground và kiểm soát duplicate |
| Không hiểu background_filter | Thay corpus tham chiếu ngoài ý muốn | Ghi rõ phạm vi so sánh |
| Dùng post_filter để lọc aggregation | Aggregation vẫn tính trên tập rộng | Đặt điều kiện vào query |
| Dùng aggregation thay authorization | Có thể lộ term/số liệu tenant khác | Backend áp dụng quyền cho cả foreground/background |
| Suy ra quan hệ nhân quả từ significant term | Quyết định nghiệp vụ thiếu căn cứ | Kiểm chứng bằng phân tích/thí nghiệm khác |

## 19. Bài tập thực hành

### Bài 1 — terms và significant_terms

Trên catalog có ít nhất 10.000 sản phẩm, chạy hai aggregation với foreground category audio. So sánh top 10 tag theo count và top 10 tag theo significance. Giải thích tại sao hai danh sách khác nhau.

### Bài 2 — Thay đổi background

Chạy foreground audio active với ba corpus:
- Toàn bộ index.
- Chỉ sản phẩm active.
- Chỉ sản phẩm thuộc cùng tenant.

Ghi lại term, doc_count, bg_count, score và giải thích thay đổi.

### Bài 3 — Heuristic

So sánh JLH mặc định, chi-square và mutual information trên cùng dataset. Quan sát term nào ổn định, term nào thay đổi thứ hạng. Không diễn giải score của heuristic khác nhau trên cùng một thang đo.

### Bài 4 — Sample size và ngưỡng

Chạy foreground có 20, 100, 1.000 và 10.000 document. Thử min_doc_count 1, 2, 5 và 10. Xác định lúc nào kết quả trở nên ổn định hơn và term hiếm nào bị loại.

### Bài 5 — Shard candidate

Tạo index 1, 3 và 5 primary shard với dữ liệu phân bố đều và lệch. Thử shard_size khác nhau. Đo latency, memory và mức ổn định của top terms.

### Bài 6 — Sub-aggregation

Tìm tag nổi bật trong audio, sau đó tính giá trung bình, rating trung bình và top brand của từng tag. Giải thích vì sao metric trong bucket không chứng minh tag gây ra giá/rating.

### Bài 7 — Significant text

Tạo tập feedback có comment text, rating và tenant. Dùng significant_text trên comment để tìm từ nổi bật trong phản hồi rating thấp. So sánh filter_duplicate_text bật/tắt và đo chi phí.

### Bài 8 — Multi-tenant

Thiết kế endpoint significant terms cho tenant hiện tại. Đảm bảo backend tạo foreground query và background filter từ security context; thử sửa tenant ID ở request client và xác nhận không thể đọc dữ liệu tenant khác.

### Bài 9 — Dashboard và diễn giải

Xây dựng dashboard hiển thị:
- Foreground document count.
- Background document count.
- Term, doc_count, bg_count, score.
- Corpus tham chiếu và heuristic.
- Ngưỡng min_doc_count.

Viết ghi chú cho người dùng rằng significance score không phải xác suất hay bằng chứng nhân quả.

## 20. Kiến thức cần ghi nhớ

- significant_terms tìm term nổi bật trong foreground so với background; nó không đơn thuần chọn term có count cao.
- Foreground thường do query cấp cao nhất xác định; background mặc định là corpus của index và có thể giới hạn bằng background_filter.
- Foreground nên là tập con hợp lý của background để phép so sánh dễ diễn giải.
- terms trả top value phổ biến; significant_terms trả term có mức độ nổi bật tương đối.
- Bucket thường có key, doc_count, bg_count và score.
- score phụ thuộc heuristic, không phải xác suất, p-value hay bằng chứng nhân quả.
- JLH là heuristic mặc định phổ biến; chi-square và mutual information là các lựa chọn khác cần đánh giá theo câu hỏi và dữ liệu.
- size giới hạn bucket cuối; shard_size điều khiển candidate từ shard; min_doc_count và shard_min_doc_count có vai trò ở các giai đoạn khác nhau.
- Dùng keyword cho tag/category/mã; cân nhắc significant_text cho nội dung text đã token hóa.
- Sub-aggregation mô tả document trong từng bucket, không tự chứng minh quan hệ nhân quả.
- post_filter chỉ lọc hits sau aggregation; không dùng thay query filter hay authorization.
- Chọn background cùng tenant/status/thời gian khi câu hỏi yêu cầu so sánh trong cùng ngữ cảnh.
- Benchmark theo shard count, cardinality, sample size và workload; bảo vệ cả dữ liệu foreground lẫn background trong hệ thống multi-tenant.

Trong Elasticsearch, Significant Terms là công cụ khám phá những giá trị đặc trưng của một nhóm document. Muốn kết quả hữu ích, hãy đặt đúng câu hỏi, chọn đúng corpus tham chiếu, kiểm soát sample size và diễn giải significance như một tín hiệu khám phá cần được kiểm chứng.
