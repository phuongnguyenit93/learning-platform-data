# Phân biệt autocomplete, sửa lỗi chính tả và gợi ý truy vấn

## 1. Ba nhu cầu thường bị gọi chung là “search suggestions”

Trong một ô tìm kiếm, người dùng có thể mong đợi ba kiểu trợ giúp khác nhau:

1. **Autocomplete (hoàn thành khi nhập):** người dùng mới gõ một phần từ khóa, hệ thống đề xuất tên sản phẩm, tiêu đề hoặc cụm từ có thể chọn ngay. Ví dụ gõ “tai nghe blu”, giao diện đề xuất “Tai nghe Bluetooth chống ồn”.
2. **Sửa lỗi chính tả (spell correction):** người dùng đã nhập một từ hoặc cụm từ sai, hệ thống đưa ra cách viết có khả năng đúng. Ví dụ “tai nge bluetooth” có thể được gợi ý thành “tai nghe bluetooth”.
3. **Gợi ý truy vấn (query suggestions):** hệ thống đề xuất các câu truy vấn hoàn chỉnh, thường dựa trên truy vấn phổ biến, xu hướng, danh mục hoặc danh sách biên tập. Ví dụ gõ “tai nghe”, giao diện gợi ý “tai nghe bluetooth chống ồn”, “tai nghe gaming không dây” và “tai nghe cho học online”.

Ba tính năng có thể xuất hiện cùng lúc trong một search box, nhưng mục tiêu và dữ liệu đầu vào khác nhau. Nếu dùng một cơ chế duy nhất cho cả ba, kết quả thường không đúng kỳ vọng: autocomplete không tự sửa lỗi; spell suggester không biết câu truy vấn nào đang phổ biến; query suggestion không nhất thiết trả về document phù hợp.

Elasticsearch cung cấp nhiều cách triển khai:

- Completion suggester cho autocomplete dạng prefix, tối ưu độ trễ thấp.
- search_as_you_type field kết hợp multi_match bool_prefix cho tìm kiếm khi đang gõ, bao gồm prefix và infix.
- Term suggester để đề xuất từ thay thế theo edit distance.
- Phrase suggester để xếp hạng cách sửa cho toàn cụm từ dựa trên thống kê n-gram.
- Một index truy vấn phổ biến hoặc được biên tập, dùng completion field hoặc search_as_you_type để gợi ý câu truy vấn.
- Fuzzy query để tìm document có term gần giống, nhưng đây là truy vấn tìm document chứ không phải API tạo câu sửa lỗi.

Bài thuộc chương **Gợi ý tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối mapping, analyzer, suggest API, Query DSL, relevance, dữ liệu truy vấn, bảo mật và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt autocomplete, spell correction và query suggestions.
2. Chọn completion suggester hay search_as_you_type cho từng UX.
3. Thiết kế completion field với input, weight và contexts.
4. Dùng term suggester và phrase suggester đúng phạm vi.
5. Phân biệt suggest API với fuzzy query và full-text search.
6. Xây dựng index gợi ý truy vấn từ dữ liệu đã tổng hợp.
7. Kiểm soát ranking, duplicate, stale suggestions và query quality.
8. Thiết kế gợi ý cho tiếng Việt và dữ liệu đa ngôn ngữ bằng analyzer phù hợp.
9. Tránh rò rỉ dữ liệu tenant hoặc truy vấn nhạy cảm.
10. Tích hợp, kiểm thử và đo latency của search suggestion endpoint.

**Nguyên tắc thiết kế:** autocomplete hoàn thành phần người dùng đang gõ; spell correction đề xuất cách viết có khả năng đúng; query suggestions đưa ra truy vấn hoàn chỉnh đáng chọn. Hãy chọn index, analyzer và ranking signals theo mục tiêu đó.

## 2. Mô hình tổng thể của một search box

Một search box có thể triển khai nhiều nhánh suggestion:

~~~mermaid
flowchart TD
    A["Người dùng nhập text"] --> B["Chuẩn hóa input"]
    B --> C["Autocomplete"]
    B --> D["Spell correction"]
    B --> E["Query suggestions"]
    C --> F["Completion / search_as_you_type"]
    D --> G["Term / phrase suggester"]
    E --> H["Query catalog + popularity"]
    F --> I["Hợp nhất, xếp hạng và giới hạn"]
    G --> I
    H --> I
    I --> J["Hiển thị suggestions"]
    J --> K["Người dùng chọn hoặc tiếp tục nhập"]
    K --> L["Chạy search query chính"]
~~~

Các nhánh có thể chạy đồng thời hoặc theo điều kiện:

- Khi input còn quá ngắn, chỉ chạy autocomplete prefix nhẹ hoặc chưa gợi ý.
- Khi input có đủ ký tự, truy vấn completion/query catalog.
- Khi không có kết quả hoặc có dấu hiệu gõ sai, chạy spell suggestion.
- Khi người dùng chọn một query suggestion, chạy search query chính với câu truy vấn hoàn chỉnh.
- Khi người dùng tiếp tục gõ, debounce request và hủy request cũ nếu có thể.

Không cần chạy mọi suggester trên mọi phím bấm. Search suggestion là endpoint có tần suất gọi cao; ngân sách latency và số shard phải được thiết kế riêng.

## 3. Phân biệt ba loại tính năng

### 3.1. Autocomplete

Autocomplete trả về nội dung có thể hoàn thành từ prefix người dùng đã nhập.

Ví dụ:

| Input | Gợi ý |
|---|---|
| tai nghe blu | Tai nghe Bluetooth chống ồn |
| sam | Samsung Galaxy |
| lap top | Laptop văn phòng |
| spring da | Spring Data Elasticsearch |

Autocomplete thường lấy dữ liệu từ:

- Tên sản phẩm.
- Tiêu đề bài viết.
- Tên thương hiệu.
- Tên địa điểm.
- Tên API hoặc class.
- Cụm từ đã được chuẩn hóa để người dùng chọn.

Kết quả có thể là document cụ thể hoặc cụm text. Nếu gợi ý tên sản phẩm, UI thường cần ID và metadata để mở trang sản phẩm. Nếu gợi ý câu truy vấn, UI cần chuỗi query có thể đưa vào search box.

### 3.2. Spell correction

Spell correction nhận input có khả năng sai chính tả và đề xuất một hoặc nhiều cách sửa.

Ví dụ:

| Input sai | Candidate sửa |
|---|---|
| tai nge bluetooth | tai nghe bluetooth |
| elsticsearch | elasticsearch |
| wireles headphons | wireless headphones |
| spring data elstic | spring data elastic |

Spell correction không nên tự động thay mọi từ lạ. Tên thương hiệu, model, SKU, tên người và thuật ngữ kỹ thuật có thể không có trong từ điển phổ thông nhưng vẫn đúng.

Hệ thống nên đưa candidate dưới dạng “Có phải bạn muốn tìm …?” hoặc dùng như tín hiệu hỗ trợ, tùy mức tin cậy. Không tự sửa âm thầm các truy vấn có thể là mã định danh.

### 3.3. Query suggestions

Query suggestion đề xuất truy vấn hoàn chỉnh mà người dùng có thể chưa nghĩ tới.

Ví dụ khi nhập “tai nghe”:

- tai nghe bluetooth chống ồn
- tai nghe gaming không dây
- tai nghe cho học online
- tai nghe dưới 1 triệu

Nguồn dữ liệu có thể gồm:

- Truy vấn phổ biến đã được tổng hợp từ search logs.
- Truy vấn tăng trưởng theo thời gian.
- Cụm từ được biên tập hoặc do merchandising quản lý.
- Truy vấn theo danh mục hoặc ngữ cảnh trang.
- Truy vấn được liên kết với campaign hoặc bộ lọc có sẵn.

Query suggestions nên tối ưu theo chất lượng và tính hữu ích, không chỉ theo tần suất. Một query rất phổ biến nhưng lỗi thời, không có kết quả hoặc vi phạm chính sách không nên được đề xuất.

### 3.4. Bảng so sánh

| Tiêu chí | Autocomplete | Spell correction | Query suggestions |
|---|---|---|---|
| Input | Prefix chưa hoàn chỉnh | Từ/cụm từ có thể sai | Prefix của một query hoàn chỉnh |
| Output | Tên document hoặc phần còn lại của cụm | Candidate viết đúng hơn | Câu truy vấn hoàn chỉnh |
| Mục tiêu | Giảm thao tác gõ | Khôi phục ý định | Khám phá truy vấn hữu ích |
| Dữ liệu | Document/title catalog | Terms và thống kê ngôn ngữ | Query catalog, popularity, editorial |
| Elasticsearch | completion hoặc search_as_you_type | term/phrase suggester | completion/search_as_you_type trên query index |
| Ranking | Prefix match, weight, context | Edit distance, frequency, n-gram | Popularity, recency, conversion, quality |
| Rủi ro | Suggest quá rộng hoặc trùng | Sửa nhầm tên riêng | Đề xuất query nhạy cảm hoặc lỗi thời |

## 4. Autocomplete với completion suggester

### 4.1. Khi nào dùng completion?

Completion suggester được thiết kế cho autocomplete có độ trễ thấp. Field kiểu completion tạo cấu trúc tìm kiếm riêng cho các input được index. Cấu trúc này hỗ trợ prefix lookup nhanh nhưng có chi phí xây dựng và lưu trong memory.

Phù hợp khi:

- Cần gợi ý ngay trong lúc người dùng gõ.
- Candidate list tương đối được kiểm soát.
- Muốn gán weight cho từng input.
- Muốn lọc hoặc boost theo category/geo context.
- Không cần tìm chuỗi ở giữa bất kỳ token nào.

Completion suggester thiên về prefix của input. Nếu cần tìm phần bắt đầu ở giữa tiêu đề hoặc hỗ trợ nhiều token linh hoạt, cân nhắc search_as_you_type.

### 4.2. Mapping completion field

Ví dụ index sản phẩm:

~~~http
PUT products-suggest
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "product_suggest": {
        "type": "completion"
      }
    }
  }
}
~~~

Field product_suggest có kiểu completion. Nó có thể lưu một input hoặc nhiều input cho cùng document.

### 4.3. Index một candidate có nhiều input

~~~http
PUT products-suggest/_doc/p-101?refresh=true
Content-Type: application/json

{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "product_suggest": {
    "input": [
      "Tai nghe Bluetooth chống ồn",
      "Tai nghe chống ồn",
      "Bluetooth noise cancelling headphones"
    ],
    "weight": 120
  }
}
~~~

Ý nghĩa:

- input: các chuỗi có thể được hoàn thành.
- weight: tín hiệu trọng số để xếp hạng candidate.
- Nhiều input cho phép gợi ý từ các cách gọi phổ biến, tên ngắn hoặc tên đa ngôn ngữ.

Không index mọi biến thể tùy tiện. Input nên được chuẩn hóa, có ý nghĩa và tránh làm completion structure phình to.

### 4.4. Query completion

~~~http
POST products-suggest/_search
Content-Type: application/json

{
  "suggest": {
    "product-autocomplete": {
      "prefix": "tai nghe blu",
      "completion": {
        "field": "product_suggest",
        "size": 5,
        "skip_duplicates": true
      }
    }
  }
}
~~~

Response nằm trong suggest.product-autocomplete. Mỗi option có thể chứa text được gợi ý, score, và _source hoặc metadata tùy cấu hình.

skip_duplicates giúp tránh trả nhiều option trùng text trong cùng kết quả. Nếu nhiều document dùng chung một input, hãy xác định document nào cần đại diện và liệu UI có cần nhiều sản phẩm khác nhau hay chỉ một cụm gợi ý.

### 4.5. Completion với category contexts

Nếu muốn gợi ý theo danh mục, có thể cấu hình context:

~~~http
PUT products-context-suggest
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_suggest": {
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
~~~

Index candidate với context:

~~~http
PUT products-context-suggest/_doc/p-201?refresh=true
Content-Type: application/json

{
  "product_suggest": {
    "input": [
      "Tai nghe Bluetooth chống ồn"
    ],
    "weight": 100,
    "contexts": {
      "category": [
        "audio"
      ]
    }
  }
}
~~~

Query theo context:

~~~http
POST products-context-suggest/_search
Content-Type: application/json

{
  "suggest": {
    "audio-products": {
      "prefix": "tai nghe blu",
      "completion": {
        "field": "product_suggest",
        "size": 5,
        "contexts": {
          "category": [
            "audio"
          ]
        }
      }
    }
  }
}
~~~

Contexts có thể lọc hoặc boost candidate. Khi một completion field được cấu hình contexts, context tương ứng phải được cung cấp khi index và query. Elasticsearch hỗ trợ category và geo contexts; mỗi completion field có giới hạn số context mappings.

**Context không tự thay thế authorization.** Với dữ liệu đa tenant, backend phải kiểm soát context và phạm vi index từ server-side identity. Không tin category/tenant do client tùy ý gửi để quyết định quyền xem dữ liệu.

### 4.6. Weight và ranking

Weight giúp ưu tiên candidate, ví dụ:

| Candidate | Weight minh họa | Lý do |
|---|---:|---|
| Tai nghe Bluetooth chống ồn | 120 | Truy vấn phổ biến, sản phẩm quan trọng |
| Tai nghe gaming không dây | 90 | Có nhu cầu ổn định |
| Tai nghe adapter hiếm | 10 | Ít được chọn |

Weight không phải xác suất click hoặc relevance score chuẩn hóa. Hãy coi nó là tín hiệu ranking. Nếu weight quá lớn, candidate có thể xuất hiện trước dù prefix match hoặc ngữ cảnh không phù hợp.

Có thể tính weight từ tín hiệu đã tổng hợp như click count, conversion hoặc editorial priority, sau đó giới hạn miền giá trị và cập nhật theo batch.

### 4.7. Chi phí và giới hạn completion

Completion suggester dùng cấu trúc được giữ trong memory để lookup nhanh. Điều đó tạo các trade-off:

- Nhiều input và biến thể làm tăng index/memory footprint.
- Update thường xuyên có thể tăng chi phí indexing và refresh.
- Candidate list quá lớn làm response và UI khó sử dụng.
- Completion không phải công cụ lý tưởng để tìm substring ở mọi vị trí.
- Duplicate input trên nhiều document cần được xử lý.

Nên giới hạn số candidate, số input mỗi document, độ dài input và số trường completion. Theo dõi heap, refresh latency và search latency sau khi thêm completion fields.

## 5. Autocomplete với search_as_you_type

### 5.1. Khi nào search_as_you_type phù hợp?

search_as_you_type là field kiểu text được tối ưu cho truy vấn khi người dùng đang nhập. Elasticsearch tự tạo các subfields với shingle và prefix indexing để hỗ trợ:

- Prefix completion.
- Infix completion, tức match bắt đầu ở vị trí khác trong tiêu đề.
- Nhiều token được gõ theo thứ tự hoặc thứ tự linh hoạt.
- Relevance tốt hơn khi các token xuất hiện gần nhau theo thứ tự.

Khác completion suggester, search_as_you_type chạy như query trả về document hits. Nó phù hợp khi UI muốn hiển thị kết quả document kèm title, ảnh, giá hoặc snippet.

### 5.2. Mapping

~~~http
PUT products-as-you-type
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "title_suggest": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

max_shingle_size có thể từ 2 đến 4; mặc định là 3. Giá trị lớn hơn tạo thêm subfields và có thể tăng index size. Mặc định thường đủ cho use case autocomplete.

Nếu dùng cùng title để hiển thị và tìm kiếm, có thể index giá trị vào cả title và title_suggest; ứng dụng cần bảo đảm hai field được cập nhật đồng bộ.

### 5.3. Query multi_match bool_prefix

~~~http
POST products-as-you-type/_search
Content-Type: application/json

{
  "size": 5,
  "_source": [
    "product_id",
    "title",
    "category"
  ],
  "query": {
    "multi_match": {
      "query": "tai nghe blu",
      "type": "bool_prefix",
      "fields": [
        "title_suggest",
        "title_suggest._2gram",
        "title_suggest._3gram"
      ]
    }
  }
}
~~~

bool_prefix tạo match_bool_prefix query trên từng field và kết hợp score. Query có thể match các term theo thứ tự linh hoạt; document có các term xuất hiện liền nhau/đúng thứ tự trong shingle subfield thường được ưu tiên hơn.

Nếu cần strict phrase prefix theo đúng thứ tự, có thể dùng match_phrase_prefix trên root field, nhưng phrase-style query có thể tốn kém hơn bool_prefix.

### 5.4. Completion hay search_as_you_type?

| Yêu cầu | Completion suggester | search_as_you_type |
|---|---|---|
| Prefix autocomplete nhanh | Rất phù hợp | Phù hợp |
| Infix/match token ở giữa | Không phải mục tiêu chính | Hỗ trợ |
| Trả document hits | Suggest options | Search hits |
| Weight theo input | Có | Dùng query boost/field signals |
| Context filtering | Category/geo contexts | Query filters thông thường |
| Cấu trúc index | Completion structure trong memory | Text/shingle/prefix subfields |
| Tìm kiếm phrase linh hoạt | Không phải mục tiêu | bool_prefix/phrase queries |
| Phù hợp | Candidate phrase nhỏ, autocomplete tức thì | Search-as-you-type trên catalog |

Có thể dùng cả hai: completion suggester để gợi ý phrase nhanh và search_as_you_type để hiển thị sản phẩm khớp nội dung đang nhập.

## 6. Sửa lỗi chính tả với term suggester

### 6.1. Term suggester hoạt động thế nào?

Term suggester đề xuất các term thay thế dựa trên edit distance. Input được analyzer tách thành token; suggester tạo candidate cho từng token riêng.

Ví dụ input:

~~~text
tai nge bluetooh
~~~

Term suggester có thể đề xuất:

- nge → nghe
- bluetooh → bluetooth

Điểm quan trọng: term suggester xử lý từng token, không chọn một câu sửa hoàn chỉnh dựa trên ngữ cảnh toàn câu. Nó cũng không dùng phần query chính của cùng search request để quyết định candidate.

Vì vậy, term suggester hữu ích để tìm các từ gần giống, nhưng ứng dụng phải tự quyết định có ghép candidate thành câu hoàn chỉnh hay không.

### 6.2. Query term suggester

Giả sử field title là text đã được phân tích:

~~~http
POST products/_search
Content-Type: application/json

{
  "suggest": {
    "text": "tai nge bluetooth",
    "title-spelling": {
      "term": {
        "field": "title",
        "suggest_mode": "missing",
        "size": 3,
        "sort": "score"
      }
    }
  }
}
~~~

Các tùy chọn quan trọng:

- field: field chứa terms để tìm candidate.
- analyzer: analyzer áp dụng cho suggest text; mặc định lấy search analyzer của field.
- size: số candidate tối đa cho mỗi token.
- suggest_mode: missing chỉ gợi ý cho token không có trong index; popular ưu tiên term phổ biến hơn term gốc; always luôn tìm candidate phù hợp.
- sort: score ưu tiên similarity score trước; frequency ưu tiên document frequency trước.

Term suggester không phải một query thay thế hits. Response correction nằm trong suggest, còn hits vẫn phụ thuộc query nếu request có query.

### 6.3. Edit distance và giới hạn

Edit distance đo số thao tác ký tự cần để biến một chuỗi thành chuỗi khác, thường gồm chèn, xóa hoặc thay ký tự. Candidate có edit distance nhỏ thường gần với input hơn.

Nhưng khoảng cách ký tự không đồng nghĩa ý định người dùng:

- “iphone” và “ipone” có thể gần nhau.
- SKU hoặc mã model bị sai một ký tự có thể trở thành một mã hoàn toàn khác.
- Tên riêng có thể giống một từ phổ biến nhưng không phải lỗi.
- Từ ngắn thường có nhiều candidate nhiễu.

Cần giới hạn độ dài tối thiểu, số candidate và ngưỡng tin cậy. Với mã định danh, nên dùng exact/prefix matching riêng và không áp spell correction phổ thông.

### 6.4. Khi nào dùng suggest_mode?

| Mode | Hành vi | Trường hợp phù hợp |
|---|---|---|
| missing | Chỉ gợi ý nếu token gốc không có trong index | Phát hiện lỗi chính tả rõ ràng |
| popular | Candidate cần phổ biến hơn token gốc | Ưu tiên cách viết thông dụng |
| always | Luôn tìm candidate theo edit distance | Công cụ kiểm tra chính tả hoặc UX muốn hiện lựa chọn dù token tồn tại |

Một token có thể tồn tại trong index nhưng người dùng vẫn gõ nhầm thành một từ hợp lệ khác. missing sẽ không đề xuất thay thế cho token đó. Nếu muốn xử lý trường hợp này, cân nhắc phrase suggester, always mode hoặc logic ứng dụng có kiểm soát.

## 7. Sửa cả cụm từ với phrase suggester

### 7.1. Vì sao phrase suggester khác term suggester?

Term suggester tạo candidate riêng cho từng token. Phrase suggester sử dụng candidate generator cùng mô hình ngôn ngữ n-gram để xếp hạng cả cụm từ. Nó có thể chọn tổ hợp candidate hợp lý dựa trên tần suất đồng xuất hiện.

Ví dụ:

~~~text
noble prize
~~~

Candidate term-level có thể chứa “nobel” cho “noble”. Phrase suggester đánh giá cả cụm và có thể xếp “nobel prize” cao hơn các tổ hợp khác.

Phrase suggester cần mapping/index field phù hợp, thường dùng shingle (bigram/trigram) để cung cấp thống kê n-gram.

### 7.2. Tạo trigram analyzer

~~~http
PUT spelling-products
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "filter": {
        "suggest_shingle": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3
        }
      },
      "analyzer": {
        "trigram": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "suggest_shingle"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "trigram"
          }
        }
      }
    }
  }
}
~~~

Field title.trigram được phân tích thành shingles để phrase suggester sử dụng. Với dữ liệu đa ngôn ngữ hoặc tiếng Việt, analyzer cần được kiểm tra kỹ; standard tokenizer không tự động thực hiện mọi quy tắc phân đoạn từ của tiếng Việt.

### 7.3. Phrase suggester request

~~~http
POST spelling-products/_search
Content-Type: application/json

{
  "suggest": {
    "text": "tai nge bluetooth",
    "phrase-correction": {
      "phrase": {
        "field": "title.trigram",
        "size": 3,
        "gram_size": 3,
        "direct_generator": [
          {
            "field": "title.trigram",
            "suggest_mode": "always"
          }
        ],
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
~~~

Phrase suggester trả candidate cho toàn phrase, có score riêng theo mô hình. highlight giúp đánh dấu phần đã thay đổi.

### 7.4. Các tham số quan trọng

| Tham số | Ý nghĩa |
|---|---|
| field | Field chứa n-gram statistics |
| gram_size | Kích thước n-gram lớn nhất; Elasticsearch có thể suy ra từ shingle analyzer |
| size | Số candidate phrase trả về |
| direct_generator | Nguồn candidate cho từng token |
| confidence | Ngưỡng so với score của input phrase |
| max_errors | Số/tỷ lệ token được phép xem là lỗi trong candidate |
| real_word_error_likelihood | Khả năng một từ có thật vẫn là lỗi chính tả |
| smoothing | Mô hình làm trơn xác suất n-gram |
| highlight | Đánh dấu phần candidate khác input |

Đừng tăng max_errors hoặc size quá cao chỉ để lấy nhiều candidate. Nhiều candidate có thể làm suggest phase chậm và tạo nhiều lựa chọn kém liên quan. Bắt đầu với size nhỏ và đo trên truy vấn thực tế.

### 7.5. Smoothing models

Phrase suggester hỗ trợ các mô hình smoothing để kết hợp thống kê n-gram:

- **stupid_backoff:** khi n-gram bậc cao không có thống kê, lùi về bậc thấp hơn với hệ số discount.
- **laplace:** cộng một hằng số vào counts để tránh xác suất bằng 0.
- **linear_interpolation:** kết hợp unigram, bigram và trigram theo trọng số do người dùng cung cấp.

Không có một smoothing model tốt nhất cho mọi corpus. Đánh giá bằng bộ truy vấn có ground truth, đặc biệt với tên sản phẩm, thuật ngữ chuyên ngành và ngôn ngữ có phân đoạn từ phức tạp.

## 8. Fuzzy query không phải spell suggestion

Fuzzy query dùng edit distance để mở rộng term và tìm document có term gần giống. Nó có thể giúp truy vấn chịu lỗi gõ, nhưng không nhất thiết trả một candidate phrase để hiển thị “Có phải bạn muốn tìm…?”.

Ví dụ:

~~~http
POST products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "title": {
        "query": "tai nge bluetooth",
        "fuzziness": "AUTO",
        "prefix_length": 1,
        "max_expansions": 25
      }
    }
  }
}
~~~

Khác biệt:

- Fuzzy query trả document hits.
- Term/phrase suggester trả candidate corrections trong suggest response.
- Autocomplete trả candidate bắt đầu bằng prefix.
- Query suggestions trả câu truy vấn được chọn từ query catalog.

Fuzzy matching có thể là fallback khi search không có kết quả, nhưng không nên bật rộng trên mọi field mà không đo số term expansion, latency và chất lượng. Với bool_prefix search-as-you-type, fuzziness không tác động lên prefix query tạo từ token cuối; chỉ các term query trước đó mới có thể nhận fuzziness.

## 9. Query suggestions từ truy vấn phổ biến

### 9.1. Vì sao nên có query catalog riêng?

Một query suggestion index lưu các câu truy vấn đã được chuẩn hóa và đánh giá. Ví dụ document:

~~~json
{
  "query_id": "q-001",
  "query_text": "tai nghe bluetooth chống ồn",
  "normalized_query": "tai nghe bluetooth chống ồn",
  "popularity": 1200,
  "last_seen_at": "2026-11-28T10:00:00Z",
  "category": "audio",
  "active": true
}
~~~

Từ nguồn search logs, pipeline có thể:

1. Loại query rỗng, quá ngắn hoặc không có ý nghĩa.
2. Chuẩn hóa chữ hoa/thường, khoảng trắng và Unicode.
3. Gom các biến thể tương đương theo quy tắc phù hợp.
4. Tổng hợp tần suất theo cửa sổ thời gian.
5. Tính tín hiệu click, conversion hoặc success rate.
6. Loại query lỗi thời, spam, dữ liệu nhạy cảm hoặc vi phạm chính sách.
7. Đưa candidate đủ điều kiện vào index suggestions.

Không index raw search logs nguyên trạng vào completion field. Search logs có thể chứa email, số điện thoại, thông tin cá nhân, câu hỏi nhạy cảm hoặc dữ liệu tenant. Chỉ dùng dữ liệu đã được lọc/aggregate theo chính sách quyền riêng tư và retention của hệ thống.

### 9.2. Mapping query catalog

~~~http
PUT query-suggestions
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "query_id": {
        "type": "keyword"
      },
      "query_text": {
        "type": "text"
      },
      "normalized_query": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "popularity": {
        "type": "long"
      },
      "last_seen_at": {
        "type": "date"
      },
      "query_suggest": {
        "type": "completion"
      },
      "active": {
        "type": "boolean"
      }
    }
  }
}
~~~

### 9.3. Index query suggestion với weight

~~~http
PUT query-suggestions/_doc/q-001?refresh=true
Content-Type: application/json

{
  "query_id": "q-001",
  "query_text": "tai nghe bluetooth chống ồn",
  "normalized_query": "tai nghe bluetooth chống ồn",
  "category": "audio",
  "popularity": 1200,
  "last_seen_at": "2026-11-28T10:00:00Z",
  "active": true,
  "query_suggest": {
    "input": [
      "tai nghe bluetooth chống ồn"
    ],
    "weight": 120
  }
}
~~~

Weight có thể được tính từ popularity, recency và business quality. Ví dụ log-transform click count để giảm tác động của truy vấn quá phổ biến, sau đó clamp về miền integer phù hợp với completion weight.

Không nên chỉ xếp theo raw frequency: query có tần suất lớn nhưng không có click hoặc conversion có thể là query kém chất lượng.

### 9.4. Query phrase suggestions

~~~http
POST query-suggestions/_search
Content-Type: application/json

{
  "suggest": {
    "popular-queries": {
      "prefix": "tai nghe",
      "completion": {
        "field": "query_suggest",
        "size": 6,
        "skip_duplicates": true
      }
    }
  }
}
~~~

Response là các câu query hoàn chỉnh. Khi người dùng chọn một option, frontend gửi normalized query về endpoint search chính. Backend vẫn áp dụng tenant, authorization, filters và query policy; không dùng suggestion option như một quyền truy cập.

### 9.5. Gợi ý theo danh mục

Nếu query catalog có category context, có thể lọc/boost theo trang hiện tại. Ví dụ người dùng đang ở trang audio thì ưu tiên query audio.

Tuy nhiên:

- Category context là tín hiệu gợi ý, không phải kiểm soát quyền.
- Tenant scope phải do backend xác định.
- Candidate không còn sản phẩm/kết quả phù hợp nên được giảm weight hoặc loại khỏi index.
- Query suggestion cần có thời hạn hoặc freshness policy để tránh hiển thị cụm từ lỗi thời.

## 10. Kết hợp autocomplete, spell correction và query suggestions

### 10.1. Gọi theo giai đoạn

Một chiến lược hợp lý:

| Trạng thái input | Hành động |
|---|---|
| 0–1 ký tự | Không gọi hoặc chỉ hiển thị lịch sử cá nhân đã được phép |
| Prefix đủ dài | Completion hoặc search_as_you_type |
| Có candidate phổ biến | Thêm query suggestions |
| Không có kết quả | Chạy term/phrase suggestion |
| Candidate sửa có confidence cao | Hiển thị “Có phải bạn muốn tìm…” |
| Người dùng chọn suggestion | Chạy search chính |

Ngưỡng ký tự cần phù hợp với ngôn ngữ. Với tiếng Việt, người dùng có thể gõ từng âm tiết có dấu hoặc không dấu; không nên áp một ngưỡng cứng mà chưa kiểm thử UX.

### 10.2. Kết hợp trong một Search API request

Search API có thể chứa query và suggest cùng lúc:

~~~http
POST products/_search
Content-Type: application/json

{
  "size": 5,
  "query": {
    "match": {
      "title": "tai nge bluetooth"
    }
  },
  "suggest": {
    "spelling": {
      "text": "tai nge bluetooth",
      "phrase": {
        "field": "title.trigram",
        "size": 2,
        "direct_generator": [
          {
            "field": "title.trigram",
            "suggest_mode": "always"
          }
        ]
      }
    }
  }
}
~~~

Response có hai vùng độc lập:

- hits: document khớp query.
- suggest.spelling: candidate phrase correction.

Có thể chạy autocomplete trên một index và spelling trên index khác nếu kiến trúc yêu cầu; khi đó cân nhắc fan-out, latency và consistency. Nếu suggest nhiều index trong cùng request, các field được dùng cho suggester cần có analysis chain tương thích.

### 10.3. Không tự động hợp nhất mọi candidate

Một candidate có thể xuất hiện từ nhiều nhánh:

- Product autocomplete trả tên sản phẩm.
- Query catalog trả câu truy vấn phổ biến.
- Phrase suggester trả câu sửa chính tả.

Nếu text giống nhau, có thể gộp hiển thị nhưng phải giữ loại suggestion và metadata nguồn. Nếu không, UI có thể hiển thị một query như thể đó là tên sản phẩm.

Một response ứng dụng có thể chuẩn hóa:

~~~json
{
  "suggestions": [
    {
      "text": "Tai nghe Bluetooth chống ồn",
      "type": "product",
      "target_id": "p-101",
      "source": "completion"
    },
    {
      "text": "tai nghe bluetooth chống ồn",
      "type": "query",
      "target_id": "q-001",
      "source": "query_catalog"
    },
    {
      "text": "tai nghe bluetooth",
      "type": "correction",
      "target_id": null,
      "source": "phrase_suggester"
    }
  ]
}
~~~

Đây là response contract của ứng dụng, không phải response mặc định Elasticsearch.

## 11. Analyzer và tiếng Việt

### 11.1. Cùng input nhưng analyzer khác có thể cho kết quả khác

Autocomplete, term suggester và phrase suggester phụ thuộc cách text được token hóa. Với tiếng Việt:

- Nhiều từ ghép được viết thành nhiều âm tiết cách nhau bằng dấu cách.
- Tên thương hiệu, model và thuật ngữ kỹ thuật có thể trộn chữ/số.
- Người dùng có thể gõ có dấu hoặc không dấu.
- Viết hoa/thường và Unicode normalization có thể tạo biến thể.
- Analyzer standard không tự động thực hiện phân đoạn từ tiếng Việt đầy đủ.

Cần kiểm tra analyzer bằng Analyze API trước khi index corpus lớn:

~~~http
POST products/_analyze
Content-Type: application/json

{
  "field": "title",
  "text": "Tai nghe Bluetooth chống ồn"
}
~~~

Đọc tokens, offsets và positions để biết term suggester sẽ làm việc trên đơn vị nào. Nếu dùng plugin phân tích tiếng Việt hoặc analyzer tùy chỉnh, hãy kiểm thử cả index-time và search-time, bao gồm query không dấu và có dấu.

### 11.2. Chuẩn hóa không dấu

Nếu sản phẩm cần hỗ trợ người dùng gõ không dấu, có thể cân nhắc thêm field normalized/folded riêng dùng asciifolding hoặc một bước transliteration phù hợp. Không nên giả định mọi dấu tiếng Việt có thể được xử lý hoàn hảo bằng một filter đơn giản; test các ký tự ă, â, đ, ê, ô, ơ, ư và dấu thanh.

Giữ field gốc để hiển thị. Field normalized chỉ phục vụ matching; không trả chuỗi đã bỏ dấu thay cho title thật.

### 11.3. Không làm mất ý nghĩa token trong phrase suggester

Phrase suggester dựa trên thống kê n-gram. Nếu analyzer tạo shingles trên các token không phù hợp, candidate phrase có thể sai dù edit distance thấp.

Đặc biệt với tên sản phẩm và thuật ngữ:

- Giữ nguyên model code khi cần.
- Không xóa stopwords nếu chúng quan trọng trong tên.
- Không ghép token vượt ranh giới field.
- Đánh giá candidate bằng truy vấn thật và bộ nhãn đúng/sai.
- Có danh sách từ không được tự sửa như SKU, model, thương hiệu.

## 12. Ranking và chất lượng suggestions

### 12.1. Tín hiệu ranking cho autocomplete

Có thể kết hợp:

- Prefix match quality.
- Completion weight.
- Category context.
- Popularity.
- Product availability.
- Editorial priority.
- Freshness.

Không để popularity lấn át prefix. Một candidate phổ biến nhưng không khớp phần người dùng đã nhập sẽ gây UX kém.

### 12.2. Tín hiệu ranking cho query suggestions

Một công thức ứng dụng minh họa:

~~~text
query_quality =
    log(1 + qualified_search_count)
    × click_through_factor
    × conversion_factor
    × freshness_factor
~~~

Đây là công thức business scoring minh họa, không phải thuật toán Elasticsearch mặc định. Cần chuẩn hóa từng tín hiệu và clamp để tránh query hiếm nhưng có conversion ngẫu nhiên chiếm top.

Nên theo dõi:

- Suggest impression.
- Suggest selection/click-through.
- Search success rate.
- Conversion hoặc downstream task completion.
- No-result rate.
- Query reformulation rate.
- Latency p50/p95/p99.

### 12.3. Confidence cho spell correction

Không phải candidate đầu tiên luôn đúng. Có thể dùng:

- Phrase suggester confidence.
- Chênh lệch score giữa candidate đầu và các candidate tiếp theo.
- Term frequency.
- Có kết quả cho query gốc hay không.
- Có kết quả tốt cho query đã sửa hay không.
- Danh sách từ riêng/stop-correction.

Nếu confidence thấp, hiển thị candidate dưới dạng lựa chọn. Nếu confidence cao và query gốc không có kết quả, có thể gợi ý mạnh hơn. Không âm thầm thay query nếu hành động có thể gây hiểu sai.

## 13. Bảo mật và quản trị dữ liệu suggestion

### 13.1. Query logs có thể chứa dữ liệu nhạy cảm

Không đưa raw search logs vào suggestion catalog mà không kiểm soát. Pipeline cần:

- Loại hoặc che PII như email, số điện thoại, địa chỉ và mã định danh.
- Loại truy vấn chứa thông tin bí mật hoặc dữ liệu tenant.
- Áp dụng retention và deletion policy.
- Tổng hợp tần suất trước khi index.
- Ngưỡng tối thiểu số người dùng/phiên trước khi một query được công khai.
- Duyệt hoặc blacklist candidate theo policy.
- Xóa candidate hết hạn hoặc không còn phù hợp.

### 13.2. Tenant isolation

Completion contexts có thể hỗ trợ lọc/boost theo category hoặc geo, nhưng không phải ranh giới bảo mật. Với dữ liệu suggestion riêng theo tenant:

- Dùng index/alias theo tenant hoặc filter server-side phù hợp.
- Không để client tự chọn tenant context.
- Xác thực quyền trước khi truy vấn suggestion.
- Không đưa query cá nhân vào global catalog.
- Kiểm thử chéo tenant bằng dữ liệu fixture.

### 13.3. Abuse và spam

Kẻ xấu có thể cố tình tạo nhiều query lặp để tăng popularity hoặc làm nhiễu suggestion. Cần:

- Rate limit nguồn logs.
- Loại bot traffic.
- Deduplicate theo normalized query.
- Giới hạn contribution từ một user/session.
- Kiểm duyệt query có nội dung không phù hợp.
- Có cơ chế disable candidate nhanh.
- Theo dõi đột biến weight và số lượng candidate.

## 14. REST lab: autocomplete, spell correction và query suggestions

Lab sử dụng index riêng với dữ liệu giả. Cần endpoint Elasticsearch HTTPS và API key có quyền tạo index, ghi document và search.

### 14.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_search_suggestions_001"
~~~

Không commit API key hoặc đưa secret vào URL/log. Nếu index cùng tên đã tồn tại, chọn tên lab khác; không xóa dữ liệu không rõ quyền sở hữu.

### 14.2. Tạo mapping và analyzers

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "analysis": {
        "filter": {
          "suggest_shingle": {
            "type": "shingle",
            "min_shingle_size": 2,
            "max_shingle_size": 3
          }
        },
        "analyzer": {
          "trigram": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase", "suggest_shingle"]
          }
        }
      }
    },
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": {
          "type": "text",
          "fields": {
            "trigram": {
              "type": "text",
              "analyzer": "trigram"
            }
          }
        },
        "title_suggest": {
          "type": "search_as_you_type"
        },
        "category": { "type": "keyword" },
        "product_suggest": {
          "type": "completion",
          "contexts": [
            {
              "name": "category",
              "type": "category"
            }
          ]
        },
        "query_text": { "type": "text" },
        "query_suggest": { "type": "completion" },
        "query_weight": { "type": "integer" }
      }
    }
  }'
~~~

### 14.3. Index product candidates

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe Bluetooth chống ồn","title_suggest":"Tai nghe Bluetooth chống ồn","category":"audio","product_suggest":{"input":["Tai nghe Bluetooth chống ồn","Tai nghe chống ồn"],"weight":120,"contexts":{"category":["audio"]}}}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","title_suggest":"Tai nghe Bluetooth thể thao","category":"audio","product_suggest":{"input":["Tai nghe Bluetooth thể thao"],"weight":90,"contexts":{"category":["audio"]}}}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe gaming không dây","title_suggest":"Tai nghe gaming không dây","category":"gaming","product_suggest":{"input":["Tai nghe gaming không dây"],"weight":100,"contexts":{"category":["gaming"]}}}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","title_suggest":"Loa Bluetooth mini","category":"audio","product_suggest":{"input":["Loa Bluetooth mini"],"weight":80,"contexts":{"category":["audio"]}}}
{"index":{"_id":"q-001"}}
{"query_text":"tai nghe bluetooth chống ồn","query_suggest":{"input":["tai nghe bluetooth chống ồn"],"weight":120},"query_weight":120}
{"index":{"_id":"q-002"}}
{"query_text":"tai nghe gaming không dây","query_suggest":{"input":["tai nghe gaming không dây"],"weight":100},"query_weight":100}
{"index":{"_id":"q-003"}}
{"query_text":"tai nghe bluetooth thể thao","query_suggest":{"input":["tai nghe bluetooth thể thao"],"weight":90},"query_weight":90}
NDJSON
~~~

Bulk response phải báo không có lỗi. Bốn document đầu là product candidates; ba document sau là query suggestions. Dữ liệu lab trộn chung index để minh họa field độc lập; production thường nên tách catalog sản phẩm và query suggestion index để quản trị vòng đời, quyền và refresh riêng.

### 14.4. Autocomplete bằng completion suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "product-autocomplete": {
        "prefix": "tai nghe blu",
        "completion": {
          "field": "product_suggest",
          "size": 5,
          "skip_duplicates": true,
          "contexts": {
            "category": ["audio"]
          }
        }
      }
    }
  }'
~~~

Kỳ vọng candidate audio gồm “Tai nghe Bluetooth chống ồn” và “Tai nghe Bluetooth thể thao”. Candidate gaming không thuộc context audio. Weight cao hơn có thể được ưu tiên khi các candidate cùng phù hợp.

### 14.5. Autocomplete bằng search_as_you_type

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "_source": ["product_id", "title", "category"],
    "query": {
      "multi_match": {
        "query": "tai nghe blu",
        "type": "bool_prefix",
        "fields": [
          "title_suggest",
          "title_suggest._2gram",
          "title_suggest._3gram"
        ]
      }
    }
  }'
~~~

Kỳ vọng product hits liên quan tới tai nghe Bluetooth được ưu tiên. Vì đây là search hits trên index lab trộn cả query documents, production nên dùng index riêng hoặc filter theo document type.

### 14.6. Query suggestions từ query catalog

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "popular-queries": {
        "prefix": "tai nghe",
        "completion": {
          "field": "query_suggest",
          "size": 5,
          "skip_duplicates": true
        }
      }
    }
  }'
~~~

Kỳ vọng các câu query bắt đầu bằng “tai nghe” được đề xuất theo weight: chống ồn, gaming và thể thao. Completion response chỉ chứa query candidates; backend có thể lấy normalized query và gọi search endpoint chính khi người dùng chọn.

### 14.7. Term suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "text": "tai nge bluetooth",
      "term-correction": {
        "term": {
          "field": "title",
          "suggest_mode": "missing",
          "size": 3,
          "sort": "score"
        }
      }
    }
  }'
~~~

Quan sát options theo từng token. Với corpus nhỏ, candidate có thể không xuất hiện nếu tần suất hoặc edit distance không đủ; tăng dữ liệu fixture và kiểm tra analyzer trước khi kết luận suggester không hoạt động.

### 14.8. Phrase suggester

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "suggest": {
      "text": "tai nge bluetooth",
      "phrase-correction": {
        "phrase": {
          "field": "title.trigram",
          "size": 3,
          "gram_size": 3,
          "direct_generator": [
            {
              "field": "title.trigram",
              "suggest_mode": "always"
            }
          ],
          "highlight": {
            "pre_tag": "<em>",
            "post_tag": "</em>"
          }
        }
      }
    }
  }'
~~~

Kỳ vọng candidate phrase gần với “tai nghe bluetooth”. Điểm và thứ tự phụ thuộc thống kê n-gram thực tế; không hardcode score tuyệt đối.

### 14.9. Fuzzy query để so sánh

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 5,
    "_source": ["product_id", "title"],
    "query": {
      "match": {
        "title": {
          "query": "tai nge bluetooth",
          "fuzziness": "AUTO",
          "prefix_length": 1,
          "max_expansions": 25
        }
      }
    }
  }'
~~~

Request này tìm document phù hợp với fuzzy-expanded terms. Nó không trả một câu correction trong suggest section. So sánh hits với phrase-correction options để thấy hai API giải quyết hai mục tiêu khác nhau.

### 14.10. Kiểm tra analyzer

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_analyze" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "field": "title",
    "text": "Tai nghe Bluetooth chống ồn"
  }'
~~~

Kiểm tra token stream và positions. Nếu dùng analyzer tiếng Việt tùy chỉnh, thay field/analyzer tương ứng và so sánh cả có dấu/không dấu.

### 14.11. Dọn index lab

Chỉ chạy khi xác nhận index do bạn tạo và không còn cần:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh này xóa toàn bộ index lab. Không chạy trên index nghiệp vụ hoặc index dùng chung.

## 15. Tích hợp Java và Spring Data Elasticsearch

### 15.1. Tách endpoint suggestion khỏi search endpoint chính

Một API suggestion thường cần latency thấp và response nhỏ:

~~~text
GET /api/search/suggestions?q=tai%20nghe
~~~

Backend có thể thực hiện:

1. Xác thực người dùng và lấy tenant/security context.
2. Chuẩn hóa input và áp giới hạn độ dài.
3. Chọn nhánh autocomplete/query suggestion.
4. Chỉ gọi spell correction khi điều kiện phù hợp.
5. Hợp nhất candidate, loại duplicate và giới hạn top N.
6. Trả response DTO đã chuẩn hóa.

Search endpoint chính xử lý filters, pagination, ranking và document retrieval sau khi người dùng chọn suggestion hoặc submit query.

### 15.2. DTO gợi ý

~~~java
public enum SuggestionType {
    PRODUCT,
    QUERY,
    CORRECTION
}

public record SearchSuggestion(
    String text,
    SuggestionType type,
    String targetId,
    String source,
    double score
) {}

public record SuggestionResponse(
    String normalizedInput,
    List<SearchSuggestion> suggestions,
    boolean spellingCorrectionAvailable
) {}
~~~

DTO là contract ứng dụng minh họa. Không trả nguyên response nội bộ Elasticsearch nếu frontend không cần.

### 15.3. Điều phối các nhánh

Pseudocode:

~~~java
public SuggestionResponse suggest(
    String rawInput,
    SearchContext context
) {
    String input = normalize(rawInput);

    validateLength(input);

    var products = productAutocomplete(input, context);
    var queries = querySuggestions(input, context);

    var corrections = shouldCheckSpelling(input)
        ? phraseCorrections(input, context)
        : List.<SearchSuggestion>of();

    var merged = mergeAndDeduplicate(
        products,
        queries,
        corrections
    );

    return new SuggestionResponse(
        input,
        limit(merged, 8),
        !corrections.isEmpty()
    );
}
~~~

Pseudocode mô tả orchestration, không phải implementation hoàn chỉnh. Các hàm gọi Elasticsearch cần có timeout riêng, giới hạn concurrency và metrics.

### 15.4. Spring Data Elasticsearch và Java API Client

Spring Data Elasticsearch cung cấp abstraction cho repository, query và SearchHits. Completion suggester và suggest API có thể cần native query/API builder phù hợp với version đang dùng. Nếu abstraction không biểu diễn đầy đủ suggestion section, dùng Elasticsearch Java API Client trong repository adapter/service chuyên trách.

Kiểm tra:

- Version Spring Data và Elasticsearch Java API Client tương thích.
- Completion field mapping và contexts.
- Prefix và size.
- suggest response parsing.
- Term/phrase suggester field và analyzer.
- Timeout, shard failures và latency.
- Tenant context được tạo ở backend.
- DTO không làm lộ query logs hoặc metadata nhạy cảm.

Không giả định repository method findByTitleContaining tự triển khai completion suggester hoặc phrase correction.

### 15.5. Caching

Suggestion thường được gọi nhiều lần với prefix giống nhau. Có thể cache ngắn hạn theo key:

- normalized input.
- tenant/context.
- locale/language.
- suggestion type.
- index/catalog version.

Không cache kết quả riêng tenant dưới key thiếu tenant ID. Khi query catalog hoặc product catalog thay đổi, cần invalidation/versioning hoặc TTL ngắn. Không dùng cache để giữ candidate đã bị disable.

## 16. Hiệu năng và vận hành

### 16.1. Debounce và minimum input length

Frontend nên debounce key strokes để không gửi request cho từng ký tự trong mọi trường hợp. Ví dụ chờ một khoảng ngắn sau lần gõ cuối, nhưng vẫn giữ cảm giác phản hồi nhanh.

Minimum input length nên được xác định theo ngôn ngữ và loại dữ liệu. Với prefix một ký tự, candidate có thể rất rộng. Với mã sản phẩm, có thể cần ít ký tự hơn so với query ngôn ngữ tự nhiên.

### 16.2. Giới hạn size và fan-out

- Completion size nhỏ, thường vài candidate.
- search_as_you_type chỉ trả vài hits và field cần hiển thị.
- Term/phrase suggester chỉ gọi khi input đủ dài hoặc search không có kết quả.
- Hạn chế số index và shard tham gia.
- Tránh chạy nhiều phrase suggesters với size lớn trên mỗi key stroke.
- Hủy request cũ nếu input mới đã được gửi.

### 16.3. Completion memory và indexing cost

Completion field dùng cấu trúc in-memory cho lookup. Theo dõi:

- Heap pressure.
- Số input trên mỗi document.
- Số document suggestion.
- Refresh/indexing latency.
- Suggest latency p95/p99.
- Duplicate rate và candidate count.

Không thêm completion field cho mọi text field. Chỉ tạo trên các field có UX autocomplete cụ thể.

### 16.4. Query catalog freshness

Query suggestions dựa trên logs cần cập nhật theo chu kỳ:

- Window ngắn để phát hiện xu hướng mới.
- Window dài để tránh dao động quá mạnh.
- Giảm weight khi query đã lâu không được chọn.
- Disable candidate không còn sản phẩm hoặc kết quả.
- Giữ curated candidates độc lập với popularity nếu cần.

### 16.5. Monitoring chất lượng

| Metric | Ý nghĩa |
|---|---|
| Suggest latency p50/p95/p99 | Độ nhanh của autocomplete |
| Suggest requests/sec | Tải theo phím gõ |
| Empty suggestion rate | Tỷ lệ không có candidate |
| Suggest click-through rate | Tỷ lệ người dùng chọn gợi ý |
| Search success rate | Query được chọn có tạo kết quả hữu ích không |
| Correction acceptance rate | Người dùng có chọn câu sửa không |
| Correction rejection rate | Candidate sửa sai hoặc không phù hợp |
| Duplicate rate | Gợi ý trùng lặp |
| No-result rate after suggestion | Gợi ý có dẫn đến query rỗng kết quả không |
| Candidate freshness | Tỷ lệ candidate lỗi thời |
| Heap/refresh metrics | Chi phí completion structures |

Không tối ưu click-through đơn lẻ. Một suggestion gây tò mò có thể có CTR cao nhưng không giúp người dùng hoàn thành tác vụ.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Completion không trả candidate | Field chưa map completion hoặc prefix không khớp | Kiểm tra mapping, indexed inputs và prefix |
| Candidate sai category | Context thiếu hoặc query context không đúng | Kiểm tra context khi index và suggest |
| Candidate trùng lặp | Nhiều document có cùng input | Dùng skip_duplicates hoặc quản lý catalog |
| Completion không tìm substring ở giữa | Dùng prefix suggester cho infix | Dùng search_as_you_type |
| search_as_you_type index tăng nhanh | Nhiều shingle subfields | Giữ max_shingle_size cần thiết |
| Term suggester sửa từng từ nhưng cả câu sai | Term suggester không xếp hạng phrase | Dùng phrase suggester hoặc logic ứng dụng |
| Phrase suggester không có candidate | Thiếu shingle field hoặc corpus quá nhỏ | Kiểm tra analyzer, gram_size và dữ liệu |
| Fuzzy query trả hits nhưng không có correction | Fuzzy query là query tìm document | Dùng term/phrase suggester |
| Tên model bị sửa sai | Spell correction không biết mã định danh | Bảo vệ field/token riêng, dùng exact matching |
| Gợi ý tiếng Việt thiếu dấu/không dấu không ổn định | Analyzer/normalization không phù hợp | Test Analyze API và field normalized |
| Query suggestions cũ | Query catalog không cập nhật | Dùng freshness window và disable stale candidate |
| Query nhạy cảm xuất hiện trong suggestions | Index raw logs không được lọc | Aggregate, redact, retention và moderation |
| Gợi ý lộ giữa tenant | Context bị xem như authorization | Kiểm soát scope ở backend hoặc index riêng |
| Suggest endpoint chậm | Chạy mọi suggester trên mỗi key stroke | Điều phối theo giai đoạn, giới hạn size và fan-out |
| Popular query lấn át prefix | Weight quá cao | Clamp weight và đánh giá prefix relevance |
| Người dùng thấy correction không đúng | Candidate score không phản ánh intent | Chỉ gợi ý khi confidence đủ cao, cho phép bỏ qua |

### 17.1. Trình tự chẩn đoán

1. Xác định tính năng cần sửa là autocomplete, correction hay query suggestion.
2. Kiểm tra mapping field và dữ liệu candidate đã index.
3. Dùng Analyze API để xác nhận tokenization.
4. Kiểm tra prefix, analyzer, completion contexts và size.
5. Với phrase suggester, kiểm tra shingle field, gram_size và corpus.
6. So sánh candidate với bộ truy vấn có nhãn đúng/sai.
7. Đọc response suggest riêng với hits.
8. Kiểm tra tenant, privacy và candidate freshness.
9. Đo latency, heap và số request theo key stroke.
10. Giảm fan-out hoặc chuyển nhánh correction thành fallback nếu cần.

## 18. Bài tập tự kiểm tra

1. Autocomplete khác query suggestion ở mục tiêu đầu ra nào?
2. Vì sao completion suggester không phải công cụ spell correction?
3. Completion field lưu input và weight như thế nào?
4. Khi nào search_as_you_type phù hợp hơn completion suggester?
5. bool_prefix kết hợp root field và shingle subfields có tác dụng gì?
6. Term suggester đề xuất candidate ở cấp nào?
7. Vì sao term suggester không chọn được cả câu sửa tối ưu?
8. Phrase suggester dùng shingle/ngram statistics để làm gì?
9. suggest_mode missing, popular và always khác nhau ra sao?
10. Fuzzy query khác phrase suggester như thế nào?
11. Vì sao query suggestions nên có index/catalog riêng?
12. Tính weight từ popularity và recency cần tránh vấn đề gì?
13. Làm sao tránh gợi ý query nhạy cảm từ search logs?
14. Vì sao completion contexts không thay thế tenant authorization?
15. Với tiếng Việt, cần kiểm tra gì trước khi dùng term/phrase suggester?
16. Thiết kế API trả product autocomplete, query suggestion và correction thành ba loại khác nhau.
17. Khi nào nên gọi phrase suggester để tránh tăng latency mỗi key stroke?
18. Đề xuất metrics để đo suggestion quality ngoài click-through rate.

## 19. Checklist trước khi đưa suggestions vào production

- [ ] Đã xác định endpoint đang phục vụ autocomplete, spell correction hay query suggestions.
- [ ] Chọn completion hoặc search_as_you_type theo prefix/infix và UX.
- [ ] Completion fields chỉ chứa input đã chuẩn hóa và có ý nghĩa.
- [ ] Weight được tính, giới hạn và kiểm thử.
- [ ] Context mappings được cung cấp khi index và query.
- [ ] Context không được dùng thay authorization.
- [ ] Search_as_you_type field có max_shingle_size phù hợp.
- [ ] bool_prefix query nhắm root và shingle subfields đúng mapping.
- [ ] Term suggester có analyzer/field phù hợp.
- [ ] Phrase suggester có shingle field và corpus đủ thống kê.
- [ ] Fuzzy query không bị nhầm với correction suggestion.
- [ ] Query catalog được deduplicate và cập nhật freshness.
- [ ] Search logs được lọc PII và dữ liệu nhạy cảm trước khi index.
- [ ] Tenant isolation được kiểm thử.
- [ ] Tên riêng, SKU và model code có chính sách không tự sửa.
- [ ] Có bộ truy vấn mẫu và nhãn candidate đúng/sai.
- [ ] Response phân biệt product, query và correction suggestions.
- [ ] Debounce, minimum input length, timeout và cancellation được thiết kế.
- [ ] Suggest size nhỏ và shard fan-out được giới hạn.
- [ ] Heap, refresh latency và suggest latency được theo dõi.
- [ ] Có cơ chế disable candidate lỗi thời hoặc không phù hợp.

## 20. Tài liệu tham khảo chính thức

- [Elasticsearch — Suggester examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters): term, phrase, completion suggesters, options và response.
- [Elasticsearch — Completion field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/completion): mapping completion, input, weight, contexts và giới hạn.
- [Elasticsearch — Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type): subfields, shingle, prefix và bool_prefix query.
- [Elasticsearch — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): bool_prefix và cách kết hợp field.
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): fuzziness và các tùy chọn match.
- [Elasticsearch — Match phrase query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query-phrase): tìm cụm từ và analyzer.
- [Elasticsearch — Analyzer mapping parameter](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/analyzer): index/search analyzer.
- [Elasticsearch — Search UI autocomplete configuration](https://www.elastic.co/docs/reference/search-ui/api-core-configuration): ví dụ autocomplete UX và query suggestions.

**Ghi nhớ:** completion và search_as_you_type giúp hoàn thành input; term và phrase suggesters đề xuất cách sửa; query catalog đưa ra các câu truy vấn phổ biến hoặc được biên tập. Chọn đúng cơ chế, kiểm tra analyzer, giới hạn candidate, bảo vệ dữ liệu truy vấn và đánh giá chất lượng bằng hành vi tìm kiếm thực tế.
