# Đánh giá độ trễ và chất lượng gợi ý với tiếng Việt

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Gợi ý tìm kiếm** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Gợi ý tìm kiếm xuất hiện khi người dùng mới nhập một phần truy vấn. Ứng dụng cần trả về candidate đủ nhanh để giao diện phản hồi tự nhiên, đồng thời đưa những gợi ý phù hợp lên đầu danh sách.

Với tiếng Việt, chất lượng gợi ý chịu ảnh hưởng bởi dấu thanh, chữ cái có dấu, cách gõ không dấu, Unicode, từ ghép nhiều âm tiết và lỗi gõ trên thiết bị di động. Một hệ thống có latency thấp nhưng gợi ý sai nghĩa vẫn gây khó chịu; một hệ thống gợi ý tốt nhưng trả kết quả quá chậm cũng làm trải nghiệm bị ngắt quãng.

Bài học tập trung vào cách **đo lường và cải thiện đồng thời độ trễ và chất lượng**, từ thiết kế tập dữ liệu đánh giá, chuẩn hóa tiếng Việt, lựa chọn suggester đến benchmark và theo dõi production.

Sau bài học, bạn có thể:

1. Phân biệt autocomplete, search-as-you-type và spelling suggestion.
2. Chọn completion, search_as_you_type, term hoặc phrase suggester theo mục tiêu.
3. Xử lý Unicode, dấu tiếng Việt, truy vấn có dấu/không dấu và phân đoạn từ.
4. Xây dựng tập test prefix cùng relevance judgments cho gợi ý.
5. Đo Coverage@k, Precision@k, Recall@k, MRR và NDCG.
6. Đo end-to-end latency, P50, P95, P99, throughput và error rate.
7. Hiểu ảnh hưởng của analyzer, fuzzy matching, duplicate filtering, source fetch và shard topology.
8. Dùng _rank_eval đúng phạm vi và xây evaluator riêng cho suggestion response.
9. Tổ chức A/B test và đọc các chỉ số hành vi người dùng.
10. Tích hợp benchmark và gợi ý tiếng Việt vào ứng dụng Java/Spring Boot.

> **Nguyên tắc:** Chất lượng suggestion và latency phải được đo trên cùng một bộ truy vấn đại diện. Mỗi thay đổi analyzer, candidate generator, ranking weight hoặc shard topology đều cần được so sánh với baseline bằng cùng dữ liệu và cùng điều kiện tải.

## 2. Các loại gợi ý và mục tiêu đánh giá

Không phải mọi chức năng hiển thị dưới ô tìm kiếm đều là cùng một bài toán.

| Chức năng | Mục tiêu | API/giải pháp thường dùng |
|---|---|---|
| Prefix autocomplete | Hoàn thành tên sản phẩm, địa điểm hoặc truy vấn từ prefix | Completion suggester |
| Search-as-you-type | Tìm kết quả khi người dùng nhập dần, có thể khớp từ ở giữa cụm | search_as_you_type và bool_prefix |
| Spelling correction | Đề xuất cách viết đúng cho token bị gõ sai | Term suggester |
| Phrase correction | Đề xuất cả cụm từ đã sửa dựa trên đồng xuất hiện | Phrase suggester |
| Query suggestion | Gợi ý truy vấn phổ biến hoặc truy vấn từng được chọn | Index suggestion riêng, completion hoặc query log đã tổng hợp |
| Personalized suggestion | Ưu tiên theo ngữ cảnh người dùng | Context, feature/ranking ở ứng dụng và bộ lọc được kiểm soát |

### 2.1. Hai nhóm chỉ số

**Chất lượng** trả lời: candidate có đúng ý định người dùng, đủ đa dạng và được xếp đúng thứ tự không?

**Độ trễ** trả lời: người dùng phải đợi bao lâu từ lúc nhập đến lúc thấy danh sách gợi ý?

Hai nhóm chỉ số có thể xung đột. Ví dụ fuzzy matching có thể tăng recall nhưng làm tăng CPU và đưa thêm candidate kém liên quan. skip_duplicates giảm trùng lặp nhưng completion suggester có thể phải duyệt thêm candidate để tìm đủ số lượng yêu cầu.

Vì vậy không tối ưu một metric đơn lẻ. Cần đặt ngưỡng chất lượng tối thiểu và SLO latency, sau đó chọn cấu hình nằm trong cả hai giới hạn.

## 3. Đặc thù tiếng Việt cần xử lý

### 3.1. Dấu thanh làm thay đổi nghĩa

Trong tiếng Việt, các chuỗi như ma, má, mà, mã, mạ là các từ khác nhau. Việc bỏ dấu có thể giúp truy vấn khi người dùng không gõ dấu, nhưng cũng làm nhiều từ khác nghĩa trở thành cùng một chuỗi.

Không nên bỏ dấu trên field chính rồi dùng kết quả đó làm văn bản hiển thị. Hãy giữ giá trị chuẩn có dấu và xem phiên bản không dấu là một tín hiệu matching bổ sung.

Một chiến lược thực tế:

- Field canonical lưu tên và cụm từ đúng dấu để hiển thị.
- Field normalized xử lý khác biệt hoa/thường và dạng Unicode tương đương.
- Field folded hoặc alias không dấu chỉ phục vụ matching khi người dùng thực sự nhập không dấu.
- Ứng dụng trả về canonical suggestion hoặc ID của thực thể, không hiển thị chuỗi đã bị biến đổi nếu không cần.

### 3.2. Unicode NFC và NFD

Một ký tự tiếng Việt có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chuỗi gồm chữ cái và combining mark. Hai chuỗi có thể nhìn giống nhau nhưng byte/code point khác nhau.

Ví dụ về mặt khái niệm:

- NFC: chữ cái và dấu được compose thành dạng chuẩn.
- NFD: chữ cái cơ sở và dấu được biểu diễn bằng các code point kết hợp.

Nếu dữ liệu index dùng một dạng nhưng truy vấn dùng dạng khác, matching có thể không như mong đợi. Hãy chuẩn hóa Unicode nhất quán ở ingest và search input, rồi kiểm thử bằng chuỗi NFC/NFD thực tế.

ICU Analysis plugin cung cấp Unicode normalization, Unicode-aware case folding, collation và transliteration. Plugin phải được cài trên các node phù hợp và cần được kiểm tra compatibility khi nâng cấp. ICU không tự giải quyết mọi vấn đề phân đoạn từ tiếng Việt.

Tài liệu: [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu).

### 3.3. Phân đoạn từ và âm tiết

Tiếng Việt thường viết các âm tiết cách nhau bằng dấu cách; ranh giới whitespace không phải lúc nào cũng là ranh giới từ vựng. Ví dụ, cụm nhiều âm tiết có thể biểu diễn một khái niệm hoặc tên riêng.

Standard tokenizer có thể tách theo khoảng trắng và dấu câu, nhưng không tự thực hiện phân đoạn từ vựng tiếng Việt như một bộ word segmenter chuyên dụng.

Nếu use case cần matching theo từ ghép, hãy đánh giá:

- Giữ nguyên cụm canonical để completion theo prefix.
- Tạo field đã được phân đoạn từ ở tầng ingest bằng tokenizer/segmenter tiếng Việt phù hợp.
- Lưu cả field gốc và field đã phân đoạn để không mất khả năng hiển thị nguyên văn.
- Kiểm tra phiên bản plugin cộng đồng nếu chọn Vietnamese analysis plugin; xác nhận hỗ trợ đúng Elasticsearch version, quy trình cài trên mọi node và chi phí vận hành.

Không bật một plugin phân đoạn từ chỉ vì nó có tên “Vietnamese”. Hãy kiểm tra token stream bằng _analyze và so sánh trên bộ từ ghép, tên riêng, từ viết tắt và truy vấn thực tế.

### 3.4. Hoa/thường, ký tự đặc biệt và cách viết biến thể

Nên xác định chính sách cho:

- Chữ hoa/chữ thường: ĐIỆN THOẠI và điện thoại.
- Dấu gạch nối: wi-fi, wifi.
- Ký tự thương hiệu: iPhone, iPhone 15 Pro.
- Khoảng trắng thừa: đầu/cuối và nhiều khoảng trắng liên tiếp.
- Chữ số và đơn vị: s24 ultra, S24 Ultra, 24 inch.
- Từ viết tắt: TP HCM, TP. Hồ Chí Minh, Sài Gòn.

Không chuẩn hóa mọi ký tự dấu câu thành khoảng trắng nếu điều đó làm thay đổi mã model hoặc tên thương hiệu. Chính sách normalization cần dựa trên dữ liệu catalog và query log.

## 4. Xây dựng dữ liệu đánh giá

Chất lượng gợi ý không thể đánh giá chỉ bằng vài ví dụ tự nghĩ ra. Cần một tập test đại diện cho cách người dùng thực sự nhập.

### 4.1. Một test case nên có gì?

| Trường | Ý nghĩa |
|---|---|
| case_id | ID ổn định của test case |
| prefix | Chuỗi người dùng đã nhập tại thời điểm gợi ý |
| canonical_query | Ý định truy vấn đầy đủ đã được xác định |
| expected_suggestions | Danh sách suggestion ID hoặc văn bản được chấp nhận |
| relevance_grade | Mức liên quan của từng suggestion |
| input_mode | Có dấu, không dấu, sai dấu, sai chính tả, viết tắt |
| prefix_length | Độ dài prefix theo quy ước ký tự đã chọn |
| locale/device | Ngôn ngữ và loại thiết bị nếu cần phân tích |
| segment | Nhóm nghiệp vụ như sản phẩm, địa điểm, thương hiệu |
| source_version | Phiên bản catalog/query log dùng để tạo bộ test |

Ví dụ:

~~~json
{
  "case_id": "vi-audio-001",
  "prefix": "tai nghe chong",
  "canonical_query": "tai nghe chống ồn",
  "input_mode": "no_diacritics",
  "expected_suggestions": [
    { "id": "product-001", "grade": 3 },
    { "id": "product-019", "grade": 2 },
    { "id": "query-004", "grade": 1 }
  ]
}
~~~

Dùng ID thực thể thay vì chỉ so sánh chuỗi hiển thị. Hai suggestion có thể là alias khác nhau của cùng một sản phẩm; evaluator cần biết chúng trỏ về cùng entity hay là hai kết quả khác nhau.

### 4.2. Lấy dữ liệu từ query log

Có thể lấy prefix từ sự kiện người dùng nhập và lựa chọn suggestion, nhưng phải xử lý dữ liệu cá nhân và chính sách lưu trữ:

- Loại bỏ hoặc ẩn thông tin cá nhân trong truy vấn.
- Không lưu raw query lâu hơn chính sách cho phép.
- Tách truy vấn nội bộ, truy vấn thử nghiệm và traffic bot.
- Giữ phân bố theo giờ, thiết bị, category và độ dài prefix.
- Ghi lại suggestion được hiển thị và suggestion được chọn, không chỉ truy vấn cuối cùng.

Lựa chọn của người dùng là tín hiệu hữu ích nhưng có bias vị trí: candidate ở vị trí đầu dễ được click hơn. Kết hợp click log với đánh giá thủ công và thử nghiệm có kiểm soát.

### 4.3. Chia tập train/dev/test theo thời gian

Nếu dùng query log để xây dictionary hoặc ranking weights, tránh để cùng một intent/phiên bản dữ liệu xuất hiện ở cả train và test theo cách gây leakage.

Một cách chia:

- Train: dữ liệu lịch sử để tạo candidate dictionary hoặc tuning.
- Dev: dùng điều chỉnh analyzer, ranking và threshold.
- Test: giữ lại để đánh giá cuối, không liên tục điều chỉnh theo kết quả.
- Temporal holdout: dành một giai đoạn mới hơn để kiểm tra độ bền khi catalog và xu hướng truy vấn thay đổi.

Đảm bảo test có cả truy vấn phổ biến và truy vấn đuôi dài. Nếu chỉ đo top query, kết quả có thể tốt nhưng người dùng nhập tên mới, model mới hoặc địa danh ít phổ biến vẫn không có gợi ý.

### 4.4. Ma trận tình huống tiếng Việt

Bộ test nên bao gồm tối thiểu các nhóm:

| Nhóm | Ví dụ | Điều cần kiểm tra |
|---|---|---|
| Có dấu chuẩn | điện thoại samsung | Matching canonical |
| Không dấu | dien thoai samsung | Alias/folded matching |
| Khác Unicode form | NFC và NFD của cùng chuỗi | Normalization nhất quán |
| Sai dấu | điên thoai | Tolerant matching có kiểm soát |
| Sai ký tự | samsnug | Fuzzy candidate |
| Prefix ngắn | đi, sam | Độ nhiễu và số candidate |
| Prefix nhiều từ | tai nghe chong | Prefix phrase |
| Gõ thiếu khoảng trắng | tainghe | Policy separators |
| Tên model/số | iphone 15 pro | Giữ token chữ số và model |
| Tên riêng/địa danh | ho chi minh | Alias và thực thể canonical |
| Truy vấn không có kết quả | Chuỗi ngẫu nhiên hợp lệ | Empty-result rate |
| Query nhạy cảm/đa tenant | Prefix theo tenant | Không rò candidate ngoài quyền |

## 5. Chuẩn hóa và kiểm tra analyzer

### 5.1. Analyzer cơ bản cho suggestion

Có thể bắt đầu với analyzer chuẩn hóa Unicode nhất quán và lowercase. Ví dụ baseline:

~~~http
PUT /suggestions-vi-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_suggest": {
          "type": "custom",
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
      "title": {
        "type": "text",
        "analyzer": "vi_suggest"
      },
      "title_completion": {
        "type": "completion",
        "analyzer": "vi_suggest",
        "search_analyzer": "vi_suggest",
        "preserve_separators": true,
        "preserve_position_increments": true
      },
      "title_sayt": {
        "type": "search_as_you_type",
        "analyzer": "vi_suggest"
      }
    }
  }
}
~~~

Đây là baseline, không phải analyzer tiếng Việt hoàn chỉnh. Nếu cần NFC/NFKC normalization bằng ICU, cấu hình char filter/token filter theo tài liệu plugin và kiểm thử trước khi index dữ liệu lớn. Cài plugin ICU trên mọi node Elasticsearch trước khi tạo index dùng analyzer đó.

### 5.2. Dùng _analyze để xem token thực tế

~~~http
POST /suggestions-vi-lab/_analyze
{
  "analyzer": "vi_suggest",
  "text": [
    "ĐIỆN THOẠI Samsung",
    "điện thoại samsung",
    "tai nghe chống ồn",
    "tai nghe chong on"
  ]
}
~~~

Kiểm tra:

- Token có giữ dấu tiếng Việt không?
- Hoa/thường có được chuẩn hóa nhất quán không?
- Dấu câu và số model có bị tách ngoài ý muốn không?
- NFC/NFD có tạo token tương đương sau bước normalization không?
- Bộ phân đoạn từ có tạo token phù hợp với truy vấn nhiều âm tiết không?

Không chỉ nhìn _source. Phải kiểm tra token stream vì analyzer là đầu vào thực tế của inverted index và suggester.

### 5.3. Field không dấu là một kênh matching riêng

Nếu sản phẩm cần hỗ trợ người dùng gõ không dấu, có thể tạo field phụ dùng folding/alias không dấu. Ví dụ:

~~~json
{
  "title": "Tai nghe chống ồn",
  "title_no_diacritics": "tai nghe chong on"
}
~~~

Ứng dụng có thể tìm trên cả field canonical và field không dấu, sau đó hợp nhất theo product ID và hiển thị title canonical. Với asciifolding, hãy kiểm tra đầu ra cho các ký tự tiếng Việt như đ, ă, â, ơ, ư; không giả định mọi ký tự sẽ được biến đổi đúng theo chính sách mong muốn.

Không gộp các biến thể có dấu vào cùng một field duy nhất nếu việc đó làm mất phân biệt từ. Ví dụ ma, má, mà có thể bị folded thành cùng dạng; cần đo precision của kết quả khi bật chế độ không dấu.

## 6. Completion suggester cho prefix autocomplete

Completion suggester được tối ưu cho lookup prefix nhanh. Field có kiểu completion tạo cấu trúc dữ liệu riêng phục vụ gợi ý; cấu trúc này cần bộ nhớ và có chi phí xây dựng khi index/refresh.

### 6.1. Index suggestion với input và weight

~~~http
PUT /suggestions-vi-lab/_doc/product-001?refresh=wait_for
{
  "product_id": "product-001",
  "title": "Tai nghe chống ồn không dây",
  "category": "audio",
  "title_completion": {
    "input": [
      "Tai nghe chống ồn không dây",
      "Tai nghe chống ồn",
      "tai nghe Bluetooth"
    ],
    "weight": 95
  }
}
~~~

Có thể đưa nhiều alias vào input. weight là số nguyên dương dùng để ảnh hưởng thứ tự gợi ý. Nên tạo weight từ tín hiệu có ý nghĩa như độ phổ biến đã chuẩn hóa, mức ưu tiên kinh doanh hoặc độ tin cậy dữ liệu.

Không dùng doanh thu thô hoặc số click tuyệt đối mà không chuẩn hóa, vì một nhóm sản phẩm lâu đời có thể lấn át sản phẩm mới dù query intent không phù hợp.

### 6.2. Truy vấn completion

~~~http
POST /suggestions-vi-lab/_search
{
  "_source": [
    "product_id",
    "title",
    "category"
  ],
  "suggest": {
    "product-suggest": {
      "prefix": "tai nghe chong",
      "completion": {
        "field": "title_completion",
        "size": 8,
        "skip_duplicates": true
      }
    }
  }
}
~~~

Các điểm cần lưu ý:

- prefix là chuỗi người dùng đã nhập.
- field trỏ tới completion field.
- size giới hạn số suggestion trả về.
- skip_duplicates loại suggestion trùng giữa các document nhưng có thể làm chậm vì phải xét thêm candidate.
- Suggestion response có thể fetch _source; source filtering giảm payload và chi phí fetch nếu ứng dụng chỉ cần một số field.

Completion suggester không phải công cụ sửa chính tả tổng quát. Dùng term/phrase suggester hoặc fuzzy completion khi cần xử lý lỗi gõ.

### 6.3. Context để lọc hoặc boost

Completion context hỗ trợ category và geo context. Ví dụ mapping category context:

~~~http
PUT /place-suggestions
{
  "mappings": {
    "properties": {
      "place_type": {
        "type": "keyword"
      },
      "suggest": {
        "type": "completion",
        "contexts": [
          {
            "name": "place_type",
            "type": "category",
            "path": "place_type"
          }
        ]
      }
    }
  }
}
~~~

Truy vấn có thể lọc hoặc boost theo context đã khai báo:

~~~http
POST /place-suggestions/_search
{
  "suggest": {
    "place-suggest": {
      "prefix": "ben thanh",
      "completion": {
        "field": "suggest",
        "size": 8,
        "contexts": {
          "place_type": [
            {
              "context": "market",
              "boost": 3
            },
            {
              "context": "landmark",
              "boost": 1
            }
          ]
        }
      }
    }
  }
}
~~~

Context mapping làm tăng kích thước completion index và cần cung cấp context khi index/query theo cấu hình. Dùng nó cho phân loại hoặc ranking theo ngữ cảnh. Không coi context do client gửi là ranh giới authorization; backend phải xác định tenant và quyền truy cập độc lập.

### 6.4. Fuzzy completion

Có thể bật fuzzy để xử lý lỗi gõ:

~~~http
POST /suggestions-vi-lab/_search
{
  "suggest": {
    "product-suggest": {
      "prefix": "samsnug",
      "completion": {
        "field": "title_completion",
        "size": 5,
        "fuzzy": {
          "fuzziness": 1,
          "min_length": 3,
          "prefix_length": 1,
          "unicode_aware": true
        }
      }
    }
  }
}
~~~

Fuzzy có thể tăng recall nhưng cũng mở rộng candidate và tăng chi phí. Chỉ bật khi prefix đủ dài, dùng giới hạn edit distance và benchmark riêng nhóm truy vấn sai chính tả. unicode_aware đo khoảng cách theo Unicode code point thay vì byte; điều này hữu ích với văn bản Unicode nhưng có thêm chi phí.

Với tiếng Việt, sai dấu có thể khác với sai phụ âm/nguyên âm. Không mặc định rằng edit distance sẽ hiểu ý nghĩa ngôn ngữ. Hãy đo precision theo từng nhóm lỗi và giữ chế độ exact/prefix làm baseline.

## 7. Search-as-you-type cho prefix và infix

Field search_as_you_type tạo các subfield shingle và prefix để hỗ trợ matching khi người dùng nhập dần. Nó có thể tìm prefix ở đầu hoặc giữa nội dung đã index, phù hợp khi người dùng bắt đầu nhập một từ không phải từ đầu tiêu đề.

Mapping:

~~~http
PUT /products-sayt-vi
{
  "mappings": {
    "properties": {
      "title": {
        "type": "search_as_you_type",
        "max_shingle_size": 3
      },
      "product_id": {
        "type": "keyword"
      }
    }
  }
}
~~~

Query theo bool_prefix:

~~~http
GET /products-sayt-vi/_search
{
  "size": 8,
  "query": {
    "multi_match": {
      "query": "tai nghe ch",
      "type": "bool_prefix",
      "fields": [
        "title",
        "title._2gram",
        "title._3gram"
      ]
    }
  }
}
~~~

search_as_you_type phù hợp khi cần tận dụng query DSL, relevance scoring và matching các token trong tiêu đề. Nó thường tốn index storage hơn một field text đơn giản vì có các subfield bổ sung.

### 7.1. Khi nào chọn completion, khi nào chọn search_as_you_type?

| Nhu cầu | Completion | Search-as-you-type |
|---|---|---|
| Prefix autocomplete rất nhanh | Phù hợp | Có thể dùng |
| Suggestion là danh sách input đã chuẩn bị | Rất phù hợp | Cần query/index text |
| Matching token ở giữa cụm | Hạn chế hơn | Có hỗ trợ infix |
| Ranking theo query DSL/BM25 | Dùng weight/context | Tận dụng query scoring |
| Index memory/storage | Completion index cần heap | Nhiều subfield làm tăng index size |
| Tìm kiếm có filter/query phức tạp | Context hỗ trợ một số filter/boost | Query DSL linh hoạt hơn |

Không có lựa chọn đúng cho mọi ứng dụng. Có thể dùng completion cho danh sách truy vấn/sản phẩm phổ biến và search_as_you_type cho tìm kiếm tên sản phẩm có nhiều token.

## 8. Term và phrase suggester cho sửa lỗi

### 8.1. Term suggester

Term suggester tạo đề xuất thay thế cho từng token dựa trên edit distance và tần suất term. Nó không xét query chính trong cùng search request để quyết định correction.

~~~http
POST /products-sayt-vi/_search
{
  "suggest": {
    "text": "samsnug",
    "brand-correction": {
      "term": {
        "field": "title",
        "size": 3,
        "suggest_mode": "popular"
      }
    }
  }
}
~~~

Term suggester phù hợp với spelling suggestion đơn giản, nhưng kết quả theo token có thể không tạo ra cụm tự nhiên. Với tên thương hiệu hoặc từ tiếng Việt, cần dictionary và đánh giá thủ công để tránh đề xuất một từ gần ký tự nhưng sai nghĩa.

### 8.2. Phrase suggester

Phrase suggester xếp candidate theo ngữ cảnh đồng xuất hiện của token, giúp chọn cả cụm thay vì sửa từng từ độc lập. Thông thường cần field được index với shingle/ngram phù hợp.

Ví dụ mapping:

~~~http
PUT /query-phrases-vi
{
  "settings": {
    "analysis": {
      "filter": {
        "vi_shingles": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3,
          "output_unigrams": true
        }
      },
      "analyzer": {
        "vi_phrase_analyzer": {
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "vi_shingles"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "query_text": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "vi_phrase_analyzer"
          }
        }
      }
    }
  }
}
~~~

Truy vấn phrase suggester:

~~~http
POST /query-phrases-vi/_search
{
  "suggest": {
    "text": "tai nghe chong on",
    "query-correction": {
      "phrase": {
        "field": "query_text.trigram",
        "size": 5,
        "gram_size": 3,
        "direct_generator": [
          {
            "field": "query_text.trigram",
            "suggest_mode": "always"
          }
        ]
      }
    }
  }
}
~~~

Phrase suggester dùng mô hình ngôn ngữ n-gram để xếp candidate. Nó không tự hiểu ngữ nghĩa tiếng Việt hoặc đảm bảo cụm sửa là đúng ý định. Đánh giá bằng query set có nhãn và kiểm tra các cụm có dấu/không dấu.

## 9. Thiết kế pipeline gợi ý tiếng Việt

Một pipeline thực tế có thể chia thành các bước:

~~~mermaid
flowchart TD
    INPUT["Người dùng nhập prefix"] --> NORMALIZE["Normalize Unicode, whitespace, case"]
    NORMALIZE --> ROUTE{"Loại truy vấn"}
    ROUTE -->|Prefix| COMPLETION["Completion suggester"]
    ROUTE -->|Infix| SAYT["Search-as-you-type"]
    ROUTE -->|Typo| FUZZY["Fuzzy / term / phrase"]
    COMPLETION --> MERGE["Merge theo entity ID"]
    SAYT --> MERGE
    FUZZY --> MERGE
    MERGE --> RANK["Business ranking + relevance"]
    RANK --> FILTER["Authorization, locale, availability"]
    FILTER --> RESPONSE["Canonical suggestions"]
~~~

### 9.1. Normalize trước khi query

Backend nên áp dụng cùng chính sách normalization mà index dùng. Tránh chuẩn hóa query theo một cách và dữ liệu index theo cách khác.

Ví dụ quy trình:

1. Trim khoảng trắng đầu/cuối.
2. Gộp nhiều khoảng trắng liên tiếp nếu nghiệp vụ cho phép.
3. Chuẩn hóa Unicode.
4. Chuyển case theo analyzer.
5. Giữ dấu tiếng Việt ở kênh canonical.
6. Chỉ query kênh không dấu khi input phù hợp hoặc khi exact channel không đủ candidate.
7. Gắn locale và tenant từ security context.

### 9.2. Merge và deduplicate

Một sản phẩm có thể được trả từ completion, search_as_you_type và folded field cùng lúc. Hợp nhất theo product_id hoặc entity ID ổn định, không chỉ theo display string.

Ranking có thể kết hợp:

- Completion weight.
- Text relevance score.
- Popularity đã chuẩn hóa.
- Availability/active status.
- Recency hoặc campaign boost có thời hạn.
- Locale, category và quyền truy cập.

Giữ log lý do ranking ở dạng feature an toàn để có thể giải thích vì sao suggestion đứng đầu. Không để một popularity boost lớn che khuất relevance.

### 9.3. Giới hạn candidate và fallback

Bắt đầu với số candidate nhỏ cho mỗi nguồn. Nếu nguồn chính trả không đủ gợi ý, có thể mở rộng sang folded/fuzzy channel theo policy.

Fallback cần có thứ tự và ngân sách latency rõ ràng. Không chạy mọi suggester với mọi prefix nếu chúng không tạo thêm giá trị.

## 10. Đánh giá chất lượng suggestion offline

### 10.1. Relevance judgments

Với mỗi prefix, người đánh giá gán mức liên quan cho các suggestion:

| Grade | Ý nghĩa |
|---:|---|
| 3 | Đúng ý định hoặc đúng thực thể người dùng muốn |
| 2 | Rất gần, có thể chấp nhận |
| 1 | Có liên quan nhưng ít phù hợp |
| 0 | Không liên quan hoặc gây hiểu nhầm |

Dùng ít nhất hai người đánh giá cho nhóm truy vấn mơ hồ hoặc giá trị cao. Thống nhất guideline trước khi chấm và ghi nhận trường hợp bất đồng.

### 10.2. Precision@k

Precision@k đo tỷ lệ candidate liên quan trong top k:

\[
P@k = \frac{\text{số suggestion liên quan trong top k}}{k}
\]

Nếu giao diện hiển thị tối đa 5 suggestion và có 4 suggestion đạt ngưỡng relevant, P@5 = 0,8.

Nếu danh sách có ít hơn k candidate, hãy quy định rõ mẫu số là k hay số candidate thực tế. Khi so sánh hệ thống, giữ một quy ước nhất quán.

### 10.3. Recall@k

Recall@k đo tỷ lệ suggestion liên quan đã tìm được trong top k so với tổng số suggestion liên quan đã biết:

\[
R@k = \frac{\text{số suggestion liên quan trong top k}}{\text{tổng số suggestion liên quan đã gán nhãn}}
\]

Recall cao giúp tránh bỏ sót candidate đúng. Tuy nhiên, giao diện không cần hiển thị mọi candidate; nên kết hợp với Precision@k.

### 10.4. Mean Reciprocal Rank

MRR chú trọng vị trí candidate liên quan đầu tiên:

\[
MRR@k = \frac{1}{N}\sum_{i=1}^{N}\frac{1}{rank_i}
\]

Trong đó rank_i là vị trí suggestion liên quan đầu tiên của test case i; nếu không có candidate liên quan trong top k, reciprocal rank bằng 0.

MRR phù hợp khi người dùng thường chọn một suggestion đầu tiên đủ tốt. Nếu một prefix có nhiều đáp án hợp lệ, hãy xem thêm Recall@k và NDCG.

### 10.5. NDCG@k

NDCG hỗ trợ relevance grade nhiều mức và ưu tiên candidate liên quan cao xuất hiện ở vị trí đầu:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

Trong đó rel_i là grade của suggestion tại vị trí i; IDCG là DCG lý tưởng nếu sắp xếp theo grade giảm dần.

NDCG hữu ích khi candidate grade 3 phải được ưu tiên hơn grade 1, ngay cả khi cả hai đều được coi là có liên quan.

### 10.6. Các chỉ số riêng cho autocomplete

Ngoài ranking metrics, nên đo:

- **Coverage@k:** tỷ lệ prefix có ít nhất một suggestion liên quan trong top k.
- **Top-1 accuracy:** tỷ lệ prefix có suggestion đúng ở vị trí đầu.
- **Exact target hit:** tỷ lệ prefix mà target canonical xuất hiện trong danh sách.
- **Duplicate rate:** tỷ lệ candidate trùng entity hoặc trùng display string.
- **Empty suggestion rate:** tỷ lệ prefix không có candidate.
- **Invalid suggestion rate:** candidate đã hết hàng, bị xóa hoặc không còn được phép hiển thị.
- **Accent recovery rate:** tỷ lệ truy vấn không dấu vẫn trả về suggestion canonical có dấu đúng.
- **Typo recovery rate:** tỷ lệ prefix sai chính tả vẫn tìm được target liên quan.

Các chỉ số này cần định nghĩa rõ theo entity ID, canonical text và trạng thái dữ liệu. Không đếm alias khác nhau của cùng sản phẩm như hai suggestion đa dạng.

## 11. Dùng Elasticsearch _rank_eval đúng phạm vi

Elasticsearch có Ranking Evaluation API (_rank_eval) để đánh giá chất lượng kết quả search trên tập query mẫu và document relevance ratings. API hỗ trợ Precision, Recall, Mean Reciprocal Rank, DCG/NDCG và Expected Reciprocal Rank tùy cấu hình.

Ví dụ đánh giá query search sau khi người dùng chọn suggestion:

~~~http
POST /products-sayt-vi/_rank_eval
{
  "requests": [
    {
      "id": "vi-query-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "type": "bool_prefix",
            "fields": [
              "title",
              "title._2gram",
              "title._3gram"
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products-sayt-vi",
          "_id": "product-001",
          "rating": 3
        },
        {
          "_index": "products-sayt-vi",
          "_id": "product-019",
          "rating": 2
        }
      ]
    }
  ],
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
~~~

API trả metric_score, chi tiết theo từng request, thời gian took, hits và document chưa có rating. Điều này hữu ích để đánh giá ranking của search result sau khi suggestion được chọn.

**Giới hạn quan trọng:** _rank_eval đánh giá các search request cùng relevance ratings của document; nó không trực tiếp chấm mảng suggest.options của completion/term/phrase suggester. Với suggestion response, xây evaluator riêng trên prefix và expected suggestion IDs, rồi tính Precision@k, Recall@k, MRR và NDCG theo quy tắc ở phần 10.

Tài liệu: [Ranking evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval).

## 12. Đo độ trễ đúng cách

### 12.1. End-to-end latency

Người dùng cảm nhận thời gian từ lúc nhập ký tự đến lúc danh sách gợi ý được vẽ. Có thể phân rã:

\[
L_{e2e} = L_{debounce} + L_{network} + L_{queue} + L_{ES} + L_{render}
\]

Trong đó:

- L_debounce: thời gian client chờ để gom các phím gõ liên tiếp.
- L_network: thời gian truyền request/response.
- L_queue: thời gian chờ ở gateway, thread pool hoặc connection pool.
- L_ES: thời gian Elasticsearch xử lý request.
- L_render: thời gian ứng dụng xử lý và vẽ danh sách.

response.took là thời gian Elasticsearch báo cho request search, không đại diện toàn bộ thời gian người dùng chờ. Hãy đo cả client-side elapsed time và server-side took.

### 12.2. Percentile quan trọng hơn average

Theo dõi ít nhất:

- P50: trải nghiệm của request điển hình.
- P95: nhóm request chậm đáng kể.
- P99: tail latency ảnh hưởng người dùng nhiều nhất.
- Throughput: request/giây trong tải thực tế.
- Error/timeout rate: tỷ lệ request lỗi hoặc vượt deadline.
- Queue/rejection: request bị xếp hàng hoặc từ chối.

Average có thể đẹp trong khi một tỷ lệ nhỏ request rất chậm. Với autocomplete, tail latency thường làm giao diện có cảm giác thiếu ổn định.

### 12.3. Ví dụ SLO ban đầu

Một nhóm có thể đặt mục tiêu khởi đầu như:

| Chỉ số | Mục tiêu minh họa |
|---|---:|
| P50 end-to-end | dưới 50 ms |
| P95 end-to-end | dưới 150 ms |
| P99 end-to-end | dưới 300 ms |
| Error/timeout | dưới 0,1% |
| Suggestion coverage@5 | trên 90% |
| MRR@5 | trên 0,75 |

Đây chỉ là ví dụ để khởi tạo thảo luận, không phải chuẩn bắt buộc cho mọi hệ thống. SLO thật phải dựa trên thiết bị, mạng, quy mô index, số candidate, vùng triển khai và kỳ vọng sản phẩm.

### 12.4. Debounce là một phần của latency

Debounce giúp tránh gửi request cho mọi phím gõ, nhưng làm tăng thời gian chờ trước khi request bắt đầu. Ví dụ debounce 200 ms có thể giảm tải đáng kể khi người dùng gõ nhanh nhưng cộng thêm khoảng chờ vào end-to-end latency.

Đo cả:
- Thời gian từ keypress đầu đến request.
- Thời gian từ keypress cuối đến request.
- Tỷ lệ request bị thay thế/hủy.
- Số request trên mỗi phiên tìm kiếm.
- Tỷ lệ response cũ đến sau response mới.

Frontend nên gắn sequence/request ID để response của prefix cũ không ghi đè suggestion mới hơn.

## 13. Thiết kế benchmark latency có thể lặp lại

Một benchmark có giá trị phải tái lập được. Không so sánh cấu hình A vào giờ thấp tải với cấu hình B vào giờ cao tải rồi kết luận khác biệt do analyzer.

### 13.1. Cố định workload

Ghi rõ:

- Snapshot index và số document.
- Số shard/replica và node topology.
- Phân bố prefix theo độ dài và tần suất.
- Tỷ lệ query có dấu, không dấu và typo.
- Tỷ lệ completion, search_as_you_type và fuzzy.
- size, context, source filtering và query filter.
- Tốc độ index/refresh đồng thời.
- Mức concurrency và request arrival pattern.

Dùng cùng một request corpus cho mọi lần benchmark. Giữ riêng test set không dùng để tune ranking.

### 13.2. Warm-up và cold behavior

Chạy warm-up trước khi đo steady-state. Completion structures được lưu trong bộ nhớ; lần truy vấn đầu, refresh hoặc cache lạnh có thể có profile khác so với trạng thái ổn định.

Đo riêng:
- Sau restart hoặc cold start.
- Sau refresh/index update.
- Steady state sau warm-up.
- Trong khi có indexing workload.
- Khi concurrency tăng dần.

Không bỏ cold-start nếu ứng dụng có autoscaling hoặc thường xuyên restart node.

### 13.3. Ma trận benchmark

| Trục | Giá trị nên thử |
|---|---|
| Prefix length | 1–2, 3–5, 6+ ký tự |
| Input mode | Có dấu, không dấu, typo, NFC/NFD |
| Suggester | Completion, search_as_you_type, phrase |
| Fuzzy | Tắt, bật có giới hạn |
| Result size | 5, 8, 10 |
| Concurrency | 1, 10, 50, 100 hoặc theo traffic thực |
| Source | Full source, filtered source, không fetch source nếu không cần |
| Shard | Một shard và topology production |
| Data update | Không update, refresh định kỳ, indexing đồng thời |

Đo tối thiểu nhiều lần trên mỗi kịch bản và báo percentile, không chỉ một con số.

### 13.4. Đo client và Elasticsearch riêng

Ở client, dùng monotonic clock để đo request duration, bao gồm network và xử lý ứng dụng. Ghi took, timed_out, _shards.failed, request type và correlation ID.

Ở Elasticsearch, có thể dùng:
- Query logging để quan sát thời gian request search end-to-end do Elasticsearch đo; đây là lựa chọn thống nhất cho search request.
- Search slow logs để xem thời gian thực thi ở cấp shard; số đo này không bao gồm toàn bộ network/queue delay mà client cảm nhận.
- Search Profile API để điều tra phần thực thi query.
- Node/Index stats để theo dõi heap, CPU, search thread pool và completion field size.

Profile API là công cụ debug có overhead đáng kể; không bật cho toàn bộ traffic production để làm benchmark latency.

Tài liệu: [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) và [Search query logging/slow logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs).

## 14. Các yếu tố ảnh hưởng latency

### 14.1. Completion index nằm trong bộ nhớ

Completion suggester dùng cấu trúc dữ liệu tối ưu lookup và giữ completion index trong memory. Vì vậy:

- Nhiều suggestion input và alias làm tăng footprint.
- Context mapping có thể tăng kích thước completion index.
- Một completion request qua nhiều shard có thể cần phase fetch từ shard, tăng overhead. Với một suggestion index nhỏ, một primary shard thường là điểm khởi đầu tốt cho benchmark; nếu completion structure chiếm quá nhiều heap, cần chia index hoặc domain thay vì cố giữ một shard bằng mọi giá.
- Một shard có thể nhanh hơn cho completion trong một số workload, nhưng không được hy sinh heap safety và khả năng phân tải chỉ để giảm shard count.

Theo dõi completion field size bằng index stats và kiểm tra heap headroom. Nếu dữ liệu lớn, chia index theo domain hoặc thiết kế suggestion index riêng có thể hợp lý hơn.

### 14.2. _source fetch và response size

Completion suggestion có thể trả _source của document. Nếu source lớn, fetch và network transport làm tăng latency. Dùng source filtering để chỉ trả ID, title, category hoặc field cần cho UI.

Không trả mô tả dài, ảnh dạng base64 hoặc toàn bộ nested document trong suggestion response.

### 14.3. Fuzzy và skip_duplicates

Fuzzy mở rộng tập candidate và có thể tăng công việc. skip_duplicates: true có thể cần duyệt thêm candidate để tìm đủ top N khác nhau.

Đánh giá các tùy chọn này trên nhóm query thực tế, đặc biệt prefix ngắn. Không bật fuzzy cho một hoặc hai ký tự nếu kết quả dễ nhiễu và chi phí cao.

### 14.4. Shard và replica

Shard topology ảnh hưởng số phần việc, network và reduce/fetch. Completion suggester có thể chịu overhead khi query nhiều shard; search_as_you_type cũng có chi phí query fan-out.

Đừng mặc định “càng nhiều shard càng nhanh”. Chọn số shard theo kích thước dữ liệu, heap, ingest, availability và workload. Benchmark với topology gần production.

### 14.5. Indexing và refresh

Suggestion mới chỉ xuất hiện sau khi refresh làm dữ liệu searchable. Refresh quá thường xuyên có thể tăng chi phí segment và ảnh hưởng indexing/search. Chọn refresh interval theo yêu cầu freshness, không ép refresh sau từng document production.

Nếu suggestion là truy vấn phổ biến, có thể cập nhật theo batch hoặc pipeline định kỳ. Đo thời gian từ khi nguồn dữ liệu thay đổi đến khi candidate mới xuất hiện.

## 15. Tối ưu chất lượng ranking

### 15.1. Weight và popularity

Completion weight có thể đưa candidate quan trọng lên đầu. Chuẩn hóa tín hiệu:

- Dùng log/count window thay vì count tích lũy suốt đời.
- Tách popularity theo category hoặc locale nếu phân bố khác nhau.
- Giới hạn boost tối đa để relevance vẫn có ảnh hưởng.
- Giảm weight của candidate hết hàng hoặc không còn hoạt động.
- Có cơ chế tăng ưu tiên tạm thời cho chiến dịch và tự hết hạn.

### 15.2. Freshness

Tên sản phẩm mới có thể không có click history. Nếu chỉ dùng popularity, candidate mới dễ bị chìm. Có thể kết hợp freshness boost hoặc một mức weight nền cho dữ liệu mới đã được kiểm duyệt.

Không cho freshness boost quá lớn khiến candidate mới nhưng không liên quan xuất hiện đầu tiên.

### 15.3. Diversity và deduplication

Nếu nhiều alias cùng trỏ đến một sản phẩm, merge theo entity ID trước khi trả UI. Nếu top 8 toàn cùng một brand/category, cân nhắc diversity constraint hoặc quota có kiểm soát.

Diversity phải phục vụ ý định người dùng. Không cố ép đa dạng nếu truy vấn cụ thể chỉ có một nhóm kết quả hợp lý.

### 15.4. Exact match và prefix match

Một query đã nhập đủ tên sản phẩm nên ưu tiên exact/strong prefix match. Candidate chỉ khớp qua fuzzy hoặc alias không dấu có thể xếp sau khi exact channel đã có kết quả phù hợp.

Có thể chia tầng:
1. Exact canonical.
2. Prefix canonical.
3. Alias/không dấu.
4. Fuzzy/spelling correction.

Nếu tầng trước đã đủ kết quả và chất lượng đạt ngưỡng, không cần gọi tầng sau.

## 16. A/B testing và chỉ số online

Offline metrics giúp so sánh ranking trên tập test; online metrics cho biết người dùng có thực sự thấy gợi ý hữu ích hay không.

### 16.1. Chỉ số online

| Chỉ số | Cách hiểu |
|---|---|
| Suggestion CTR | Số lượt click suggestion / số lượt suggestion impression |
| Acceptance rate | Số phiên chọn suggestion / số phiên có suggestion |
| Time to selection | Thời gian từ lúc bắt đầu nhập đến khi chọn |
| Query reformulation | Tỷ lệ người dùng sửa/nhập lại sau khi thấy suggestion |
| Zero-result after selection | Tỷ lệ chọn suggestion nhưng search không có kết quả |
| Downstream conversion | Tỷ lệ chuyển đổi sau khi chọn suggestion, nếu phù hợp mục tiêu |
| Abandonment | Tỷ lệ rời tìm kiếm mà không chọn hoặc submit |

Định nghĩa mẫu số theo session hoặc impression rõ ràng. Không so sánh CTR nếu cách ghi nhận impression khác nhau giữa hai phiên bản.

### 16.2. Thiết kế A/B test

- Chia traffic ngẫu nhiên theo user/session ổn định.
- Giữ cùng thời gian chạy và điều kiện traffic.
- Không để một user liên tục đổi giữa hai variant.
- Đặt guardrail cho latency, error rate, zero-result và abandonment.
- Kiểm tra sample size và độ bất định trước khi kết luận.
- Phân tích riêng query có dấu/không dấu, mobile/desktop và category chính.

Không triển khai toàn bộ traffic chỉ vì CTR tăng. Nếu P99 hoặc zero-result tăng đáng kể, cần xem xét trade-off và phân tích theo segment.

### 16.3. Tránh position bias

Suggestion ở vị trí đầu có cơ hội được click cao hơn. Một thay đổi ranking có thể tăng CTR đơn giản vì candidate được đẩy lên vị trí đầu, không nhất thiết vì candidate phù hợp hơn.

Kết hợp relevance judgments, randomization nhỏ có kiểm soát khi phù hợp và các metric khác như reformulation/zero-result. Không dùng click làm nhãn relevance tuyệt đối.

## 17. Java và Spring Boot

### 17.1. Đo latency ở tầng ứng dụng

Ví dụ dùng Java System.nanoTime() để đo thời gian request từ client:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SuggestionLatencyClient {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    public TimedResponse execute(HttpRequest request) throws Exception {
        long start = System.nanoTime();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        long elapsedNanos = System.nanoTime() - start;
        double elapsedMillis = elapsedNanos / 1_000_000.0;

        return new TimedResponse(
            response.statusCode(),
            elapsedMillis,
            response.body()
        );
    }

    public record TimedResponse(
        int statusCode,
        double elapsedMillis,
        String body
    ) {}
}
~~~

Trong service thực tế, dùng HTTP connection pooling, timeout theo SLO và metrics library để ghi histogram latency. Không tạo một HttpClient mới cho từng keypress.

### 17.2. Gửi completion request bằng Elasticsearch Java API Client

Ví dụ cấu trúc request với Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class ProductSuggestionService {
    private final ElasticsearchClient client;

    public ProductSuggestionService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> suggest(String prefix)
            throws Exception {
        return client.search(s -> s
            .index("suggestions-vi-lab")
            .source(src -> src.filter(f -> f
                .includes("product_id", "title", "category")
            ))
            .suggest(suggest -> suggest
                .suggesters("product-suggest", entry -> entry
                    .completion(c -> c
                        .field("title_completion")
                        .size(8)
                        .skipDuplicates(true)
                    )
                    .prefix(prefix)
                )
            ),
            ProductDocument.class
        );
    }
}
~~~

Tên builder và kiểu response có thể thay đổi theo version Java API Client. Kiểm tra dependency và generated API của version đang dùng. Với response suggest, ứng dụng cần parse đúng kiểu completion option và map về DTO; không giả định nó giống SearchHit thông thường.

### 17.3. Ghi metric và percentile

Trong Spring Boot, dùng Micrometer Timer/DistributionSummary hoặc hệ thống telemetry đang có để ghi:

- suggestion.request.duration
- suggestion.elasticsearch.took
- suggestion.result.count
- suggestion.empty
- suggestion.error
- suggestion.fuzzy.used
- suggestion.input.mode

Tag metric chỉ nên dùng giá trị có cardinality thấp như suggester type, locale, result channel hoặc device class. Không dùng raw query, user ID hoặc product ID làm metric tag vì tạo cardinality rất cao và có thể lộ dữ liệu.

### 17.4. Tách offline evaluator khỏi API production

Tạo job đánh giá đọc bộ test prefix, gọi suggestion pipeline ở môi trường staging hoặc index snapshot, rồi xuất:

- Prefix và test case ID.
- Candidate IDs/rank.
- Relevance grade.
- Precision/Recall/MRR/NDCG/Coverage.
- Latency từng request.
- Error/empty result.
- Analyzer/ranking configuration version.

Giữ cùng snapshot dữ liệu khi so sánh hai phiên bản. Nếu index thay đổi, ghi rõ snapshot/version để tránh nhầm cải thiện ranking với thay đổi catalog.

## 18. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đo average latency | Bỏ sót tail latency | Theo dõi P50/P95/P99 |
| Chỉ dùng query tiếng Việt có dấu | Không biết chất lượng với input không dấu | Tạo test segment có dấu/không dấu |
| Bỏ dấu trên field canonical | Mất phân biệt từ tiếng Việt | Giữ canonical và dùng field phụ |
| Không normalize Unicode | Chuỗi nhìn giống nhau nhưng không match | Chuẩn hóa nhất quán và test NFC/NFD |
| Nghĩ standard tokenizer phân đoạn từ tiếng Việt | Token nhiều âm tiết không theo ý nghĩa từ vựng | Đánh giá segmenter và lưu field phụ |
| Bật fuzzy cho prefix ngắn | Nhiều candidate nhiễu, tăng latency | Giới hạn min_length và fuzziness |
| Dùng completion cho mọi use case | Không có ranking/query semantics mong muốn | Cân nhắc search_as_you_type hoặc phrase suggester |
| Không source-filter completion response | Fetch payload lớn | Chỉ trả field cần thiết |
| Bật skip_duplicates mà không benchmark | Có thể tăng thời gian tìm top N | Đo theo tỷ lệ alias trùng |
| Tăng shard_size/size vô hạn | Tăng memory, network và response | Đặt giới hạn theo UI và SLO |
| Dùng click làm relevance tuyệt đối | Position bias làm sai đánh giá | Kết hợp judgments và A/B test |
| Dùng _rank_eval để chấm suggest options | Đánh giá sai API | Viết evaluator riêng cho suggestion candidates |
| Dùng context như authorization | Có thể lộ candidate ngoài quyền | Backend áp dụng tenant/security filter |
| Không kiểm tra freshness sau refresh | Gợi ý mới xuất hiện trễ | Đo index-to-visible latency |
| So sánh hai benchmark trên hai snapshot khác nhau | Kết luận không công bằng | Cố định data snapshot và workload |
| Log raw prefix có dữ liệu cá nhân | Rủi ro privacy | Mask/anonymize và đặt retention |

## 19. Quy trình đánh giá và cải thiện theo vòng lặp

Một chu kỳ cải thiện nên có các bước:

1. **Chốt baseline:** lưu index snapshot, analyzer, suggester config, ranking weights và query corpus.
2. **Đo offline quality:** tính Coverage@k, Precision@k, Recall@k, MRR@k, NDCG@k và các metric tiếng Việt.
3. **Đo latency:** chạy workload cố định, warm-up, concurrency ramp và ghi P50/P95/P99.
4. **Phân tích segment:** tách có dấu/không dấu, typo, prefix ngắn/dài, mobile/desktop và category.
5. **Thay một nhóm biến:** analyzer, fuzzy, source filtering, shard topology hoặc ranking weight.
6. **So sánh guardrail:** quality không giảm quá ngưỡng; latency/error/empty rate nằm trong SLO.
7. **A/B test:** xác nhận bằng hành vi người dùng và theo dõi position bias.
8. **Release có kiểm soát:** rollout từng phần, theo dõi metric và rollback nếu guardrail xấu.
9. **Cập nhật test set:** thêm query mới, query thất bại và biến thể tiếng Việt vào bộ test kế tiếp.

Không điều chỉnh nhiều biến cùng lúc nếu chưa có lý do. Nếu đổi analyzer và ranking weight cùng lúc, sẽ khó biết nguyên nhân của thay đổi chất lượng.

## 20. Bài tập thực hành

### Bài 1 — Xây bộ test prefix tiếng Việt

Tạo ít nhất 500 prefix gồm truy vấn có dấu, không dấu, typo, NFC/NFD, tên thương hiệu, địa danh và model sản phẩm. Gán expected entity ID cùng relevance grade.

### Bài 2 — So sánh completion và search_as_you_type

Chạy cùng prefix set qua hai phương án. Đo Coverage@5, MRR@5, NDCG@5, P50/P95/P99 và index size. Giải thích use case nào phù hợp mỗi phương án.

### Bài 3 — Đánh giá normalization

Chạy _analyze với NFC/NFD, hoa/thường, có dấu/không dấu và dấu câu. Xây field canonical và field phụ không dấu. Đo precision/recall trước và sau normalization.

### Bài 4 — Fuzzy matching

Thử fuzzy tắt, fuzziness 1 và fuzziness 2 với prefix độ dài khác nhau. Đo typo recovery, false suggestion rate và P99 latency. Chọn ngưỡng min_length.

### Bài 5 — Ranking metrics

Viết evaluator tính Precision@5, Recall@5, MRR@5 và NDCG@5. Dùng relevance grade 0–3 và kiểm tra kết quả bằng một tập test nhỏ tính tay.

### Bài 6 — Benchmark concurrency

Chạy concurrency 1, 10, 50 và 100. Đo throughput, P50/P95/P99, error rate, heap và search queue. So sánh steady-state với cold-start.

### Bài 7 — Source filtering và duplicate

So sánh full _source, filtered _source và skip_duplicates bật/tắt. Đo payload byte, latency và duplicate rate.

### Bài 8 — A/B test

Thiết kế A/B test thay đổi ranking weight hoặc analyzer. Đặt guardrail latency, zero-result và abandonment; phân tích riêng query không dấu và mobile.

### Bài 9 — Spring Boot metrics

Tạo endpoint suggestion có timeout, debounce-friendly response, request sequence ID và Micrometer metrics. Đảm bảo raw prefix không trở thành metric tag hoặc log không kiểm soát.

## 21. Kiến thức cần ghi nhớ

- Completion suggester phù hợp prefix autocomplete tốc độ cao; search_as_you_type hỗ trợ prefix/infix bằng query DSL.
- Term suggester sửa token riêng lẻ; phrase suggester xếp cả cụm theo n-gram language model.
- Completion index dùng bộ nhớ; source filtering, context, shard topology và số alias ảnh hưởng tài nguyên.
- Với tiếng Việt, giữ canonical có dấu; chuẩn hóa Unicode nhất quán và đánh giá riêng kênh không dấu.
- Standard tokenizer không đồng nghĩa với Vietnamese lexical word segmentation; dùng segmenter phù hợp nếu use case yêu cầu.
- Không bỏ dấu trên field canonical; field folded/alias chỉ là kênh matching bổ sung và phải đo false positives.
- Chất lượng offline nên đo Coverage@k, Precision@k, Recall@k, MRR@k, NDCG@k, duplicate và typo recovery.
- _rank_eval đánh giá search result ranking; suggestion options cần evaluator riêng theo prefix và expected suggestion IDs.
- Đo end-to-end latency cùng Elasticsearch took; theo dõi P50/P95/P99, throughput và error rate.
- Profile API có overhead và dùng để debug; không dùng làm benchmark traffic bình thường.
- Fuzzy, skip_duplicates, shard fan-out và source fetch có thể làm latency tăng; benchmark từng yếu tố.
- Click/CTR có position bias; kết hợp relevance judgments, A/B test và guardrail.
- Cố định snapshot dữ liệu và workload khi so sánh cấu hình; lưu phiên bản analyzer/ranking để kết quả có thể tái lập.
- Bảo vệ tenant, query log và dữ liệu cá nhân; context suggester không thay thế authorization.

Một hệ thống gợi ý tiếng Việt tốt phải đưa đúng candidate lên sớm, xử lý được biến thể dấu và cách gõ, đồng thời giữ latency ổn định khi tải tăng. Đo chất lượng và hiệu năng trên cùng một tập test, sau đó cải thiện từng thành phần theo dữ liệu thay vì dựa vào cảm giác.

## 22. Tài liệu tham khảo

- [Elasticsearch Suggesters](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters)
- [Completion field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/completion)
- [Search-as-you-type field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/search-as-you-type)
- [Ranking evaluation API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [ICU analysis plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu)
- [Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Search query logging and slow logs](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
