# Term suggester và Phrase suggester

**Chương:** Gợi ý tìm kiếm  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Sử dụng Term suggester để đề xuất cách sửa từng từ và Phrase suggester để đề xuất cụm từ phù hợp ngữ cảnh; hiểu analyzer, từ điển term, shingle/ngram, direct_generator, confidence, suggest_mode và collate; thiết kế REST API, đánh giá chất lượng gợi ý và tích hợp Java/Spring Data Elasticsearch.

## 1. Bài toán: người dùng gõ sai nhưng vẫn muốn tìm đúng

Một người dùng nhập:

- elastisearch
- spring data elsticsearch
- distrubuted search
- how to tunning relevnce

Hệ thống có thể không tìm thấy tài liệu nào hoặc trả về kết quả không đúng ý. Một trải nghiệm tìm kiếm tốt có thể đưa ra gợi ý:

- “elastisearch” → “elasticsearch”
- “elsticsearch” → “elasticsearch”
- “distrubuted search” → “distributed search”
- “how to tunning relevnce” → “how to tuning relevance”

Có hai cấp độ gợi ý khác nhau:

- **Term suggester:** đề xuất từ thay thế cho từng token dựa trên các term đã được index và độ tương tự chuỗi. Nó không hiểu đầy đủ ngữ cảnh cả câu.
- **Phrase suggester:** đề xuất cụm từ dựa trên xác suất các n-gram/shingle xuất hiện trong dữ liệu. Nó dùng ngữ cảnh các từ lân cận để chọn cụm từ có khả năng hợp lý hơn.

Cả hai đều là suggesters trong Search API. Chúng trả về các lựa chọn gợi ý; ứng dụng quyết định hiển thị, cho người dùng chấp nhận hoặc gửi lại truy vấn đã sửa. Suggester không tự động thay đổi truy vấn search ban đầu và không bảo đảm gợi ý đúng ý định.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích khác biệt giữa Term suggester và Phrase suggester.
- Tạo field và analyzer phù hợp cho spelling suggestions.
- Dùng suggest API ở cấp search request và đọc response.
- Tuning suggest_mode, max_edits, prefix_length, min_word_length, sort và size.
- Hiểu phrase suggester dùng shingle/ngram language model.
- Cấu hình direct_generator, gram_size, confidence và max_errors.
- Dùng collate để kiểm tra phrase suggestion có khớp tài liệu hay không.
- Phân biệt suggestion với fuzzy query, completion suggester và search_as_you_type.
- Thiết kế trải nghiệm an toàn cho tiếng Việt và dữ liệu đa ngôn ngữ.
- Tích hợp suggest request/response trong Java/Spring Data Elasticsearch.

## 2. Suggest API hoạt động ở đâu?

Suggesters được gửi trong Search API request, thông thường trong trường suggest ở cấp cao nhất:

~~~http
POST /articles/_search
{
  "size": 0,
  "suggest": {
    "title_suggest": {
      "text": "elastisearch",
      "term": {
        "field": "title"
      }
    }
  }
}
~~~

Trong request:

- title_suggest là tên do ứng dụng đặt cho suggest result.
- text là nội dung cần gợi ý.
- term chọn Term suggester.
- field là field được dùng làm từ điển term.
- size: 0 bỏ qua search hits cấp cao nhất khi chỉ cần suggestion response.

Có thể gửi cả query và suggest trong cùng request:

~~~http
POST /articles/_search
{
  "query": {
    "match": {
      "body": "elastisearch"
    }
  },
  "suggest": {
    "did_you_mean": {
      "text": "elastisearch",
      "term": {
        "field": "body"
      }
    }
  }
}
~~~

Response có hai phần độc lập:

- hits: kết quả tìm kiếm theo query.
- suggest: các gợi ý được tạo từ suggest request.

Ứng dụng có thể hiển thị hits hiện tại cùng một dòng “Bạn có muốn tìm…?” nếu có suggestion phù hợp. Nếu người dùng chọn gợi ý, ứng dụng gửi một Search API request mới với text đã sửa.

### 2.1. Text ở cấp toàn cục và text theo suggester

Có thể khai báo text chung cho tất cả suggesters:

~~~json
{
  "suggest": {
    "text": "elastisearch",
    "term_suggest": {
      "term": {
        "field": "title"
      }
    },
    "phrase_suggest": {
      "phrase": {
        "field": "body.trigram"
      }
    }
  }
}
~~~

Hoặc khai báo text riêng trong từng suggester. Text riêng hữu ích khi cùng một request cần gợi ý cho nhiều field hoặc nhiều nội dung khác nhau.

### 2.2. Nhiều suggester trong một request

Ví dụ chạy term suggestion cho title và phrase suggestion cho body:

~~~http
POST /articles/_search
{
  "size": 0,
  "suggest": {
    "title_terms": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "size": 3
      }
    },
    "body_phrases": {
      "text": "distrubuted search",
      "phrase": {
        "field": "body.trigram",
        "size": 3
      }
    }
  }
}
~~~

Tên suggest result do client chọn và sẽ xuất hiện tương ứng trong response. Không nên đặt tên trùng nhau trong cùng một suggest object.

## 3. Chuẩn bị index và dữ liệu ví dụ

Ta tạo index tài liệu kỹ thuật với title, body và một subfield dùng cho phrase suggestion.

~~~http
PUT /articles-suggest-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "filter": {
        "body_shingle": {
          "type": "shingle",
          "min_shingle_size": 2,
          "max_shingle_size": 3,
          "output_unigrams": true
        }
      },
      "analyzer": {
        "body_trigram": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": [
            "lowercase",
            "body_shingle"
          ]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "article_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "body": {
        "type": "text",
        "fields": {
          "trigram": {
            "type": "text",
            "analyzer": "body_trigram",
            "search_analyzer": "body_trigram"
          }
        }
      },
      "category": {
        "type": "keyword"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

### 3.1. Vì sao tạo field body.trigram?

Phrase suggester sử dụng thống kê term và các cụm từ liền nhau. Shingle token filter tạo các token ghép từ nhiều token liên tiếp:

Ví dụ đầu vào sau lowercase và standard tokenizer:

~~~text
Elasticsearch supports distributed search
~~~

Shingle với min_shingle_size 2, max_shingle_size 3 và output_unigrams true có thể tạo các token:

~~~text
elasticsearch
elasticsearch supports
elasticsearch supports distributed
supports
supports distributed
supports distributed search
distributed
distributed search
search
~~~

Các unigram, bigram và trigram cung cấp thông tin ngữ cảnh để phrase suggester đánh giá cụm từ. Đây là token stream minh họa; thứ tự và vị trí token thực tế cần kiểm tra bằng Analyze API với analyzer của index.

Field body gốc vẫn dùng cho search thông thường. Subfield body.trigram dành cho phrase suggestion, tránh buộc toàn bộ query search phải dùng analyzer shingle.

### 3.2. Nạp tài liệu mẫu

~~~http
POST /articles-suggest-lab/_bulk
{"index":{"_id":"a-101"}}
{"article_id":"a-101","title":"Elasticsearch fundamentals","body":"Elasticsearch supports distributed search and scalable indexing for documents.","category":"search","published_at":"2026-10-10T00:00:00Z"}
{"index":{"_id":"a-102"}}
{"article_id":"a-102","title":"Spring Data Elasticsearch","body":"Integrate Spring Boot with Elasticsearch repositories and the Java API client.","category":"java","published_at":"2026-10-11T00:00:00Z"}
{"index":{"_id":"a-103"}}
{"article_id":"a-103","title":"Distributed search architecture","body":"Distributed search uses shards, replicas, routing and cluster coordination.","category":"search","published_at":"2026-10-12T00:00:00Z"}
{"index":{"_id":"a-104"}}
{"article_id":"a-104","title":"Search relevance tuning","body":"Tune relevance with BM25, analyzers, field boosts and ranking evaluation.","category":"search","published_at":"2026-10-13T00:00:00Z"}
{"index":{"_id":"a-105"}}
{"article_id":"a-105","title":"Phrase and spelling suggestions","body":"Phrase suggestions use neighboring terms and shingle language models to recommend corrections.","category":"search","published_at":"2026-10-14T00:00:00Z"}
{"index":{"_id":"a-106"}}
{"article_id":"a-106","title":"Elasticsearch operations","body":"Operate Elasticsearch clusters, monitor nodes and maintain index lifecycle policies.","category":"operations","published_at":"2026-10-15T00:00:00Z"}
~~~

Kiểm tra Bulk response rồi refresh:

~~~http
POST /articles-suggest-lab/_refresh
GET /articles-suggest-lab/_count
~~~

Kỳ vọng sáu document nếu mọi item Bulk thành công.

## 4. Term suggester: sửa từng từ

Term suggester tạo đề xuất cho từng token trong text. Nó sử dụng các term có trong field đã index, tính độ tương tự giữa từ đầu vào và các term ứng viên, sau đó xếp hạng lựa chọn.

Ví dụ:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "size": 5
      }
    }
  }
}
~~~

Nếu term gần với một từ đã xuất hiện trong title, response có thể đưa Elasticsearch thành candidate. Kết quả phụ thuộc vocabulary trong index, analyzer và các option của suggester.

### 4.1. Cấu trúc response

Response term suggestion có dạng rút gọn:

~~~json
{
  "suggest": {
    "term_correction": [
      {
        "text": "elastisearch",
        "offset": 0,
        "length": 12,
        "options": [
          {
            "text": "elasticsearch",
            "score": 0.92,
            "freq": 6
          }
        ]
      }
    ]
  }
}
~~~

Các giá trị trên chỉ minh họa:

- text: token đầu vào.
- offset: vị trí bắt đầu trong chuỗi gốc.
- length: độ dài đoạn token đầu vào.
- options: danh sách candidate.
- options[].text: term được đề xuất.
- options[].score: độ tương tự chuỗi theo thuật toán suggester.
- options[].freq: tần suất document của candidate trong field.

Không hiểu score của term suggester như _score của Search API. Đây là điểm đánh giá candidate suggestion, không phải relevance score của một document search hit.

### 4.2. Chọn field làm từ điển

Term suggester lấy vocabulary từ field đã index. Nên chọn field có tokenization và nội dung phù hợp:

- title: thuật ngữ trong tiêu đề, thường ít nhiễu.
- body: vocabulary rộng hơn nhưng có thể chứa nhiều từ hiếm, mã và tên riêng.
- dedicated suggest field: có thể chỉ index từ đã được biên tập hoặc chuẩn hóa cho spelling.

Không chọn keyword field nguyên chuỗi nếu mong muốn sửa từng từ trong câu; keyword analyzer thường giữ cả chuỗi thành một term.

### 4.3. Analyzer của term suggester

Có thể chỉ định analyzer cho text đầu vào:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "Elastisearch",
      "term": {
        "field": "title",
        "analyzer": "standard",
        "size": 5
      }
    }
  }
}
~~~

Nếu không chỉ định analyzer, suggester dùng analyzer mặc định phù hợp với field. Analyzer quyết định text được tách thành token như thế nào trước khi so sánh.

Hãy kiểm tra analyzer bằng Analyze API:

~~~http
POST /articles-suggest-lab/_analyze
{
  "analyzer": "standard",
  "text": "Spring Data Elasticsearch"
}
~~~

Kết quả Analyze API giúp xác nhận tokenization và lowercase. Analyzer không tự biết từ nào đúng về mặt ngôn ngữ; nó chỉ chuẩn hóa và tách token theo cấu hình.

### 4.4. suggest_mode

Term suggester hỗ trợ ba chế độ phổ biến:

| suggest_mode | Ý nghĩa |
|---|---|
| missing | Chỉ gợi ý khi term đầu vào không có trong từ điển field |
| popular | Chỉ gợi ý candidate phổ biến hơn term đầu vào |
| always | Luôn tìm candidate, kể cả khi term đầu vào đã tồn tại |

Ví dụ missing:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "missing"
  }
}
~~~

Nếu term gõ vào đã tồn tại trong field, missing không đề xuất sửa term đó. Đây là chế độ thường phù hợp với chức năng “Bạn có muốn tìm…?” khi từ gõ sai không có trong vocabulary.

Ví dụ popular:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "popular"
  }
}
~~~

Popular hữu ích khi muốn sửa một từ ít phổ biến thành một từ phổ biến hơn. Tuy nhiên, một từ hiếm có thể là tên sản phẩm, mã hoặc tên riêng đúng; không nên tự động thay thế chỉ vì candidate phổ biến hơn.

Ví dụ always:

~~~json
{
  "term": {
    "field": "title",
    "suggest_mode": "always"
  }
}
~~~

Always hữu ích khi muốn xem candidate ngay cả khi term gốc đã có trong index, ví dụ thử nghiệm hoặc giao diện gợi ý chủ động. Chế độ này có thể tạo nhiều gợi ý không cần thiết.

### 4.5. max_edits và prefix_length

Các tham số điều khiển candidate generation:

- max_edits: khoảng cách chỉnh sửa tối đa; giá trị hỗ trợ là 1 hoặc 2.
- prefix_length: số ký tự đầu phải khớp chính xác trước khi xét phần còn lại.
- min_word_length: chỉ xem xét token đủ độ dài.
- size: số candidate tối đa trả về cho mỗi token.
- sort: xếp candidate theo score hoặc frequency.

Ví dụ:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "distrubuted",
      "term": {
        "field": "body",
        "suggest_mode": "always",
        "max_edits": 2,
        "prefix_length": 1,
        "min_word_length": 4,
        "size": 5,
        "sort": "score"
      }
    }
  }
}
~~~

Max edits lớn hơn làm tăng phạm vi candidate và có thể tăng nhiễu/chi phí. Giới hạn ở 1 hoặc 2 edit là một thiết kế có chủ đích của term suggester; nó không phải bộ sửa lỗi tùy ý cho từ rất khác.

Prefix length giúp giảm candidate bằng cách yêu cầu phần đầu giống nhau. Nhưng nếu lỗi nằm ở ký tự đầu, prefix_length lớn có thể loại candidate đúng. Hãy chọn theo đặc điểm lỗi gõ thực tế.

### 4.6. sort: score hay frequency

- score: ưu tiên candidate có độ tương tự chuỗi cao hơn.
- frequency: ưu tiên candidate xuất hiện thường xuyên hơn trong field.

Với spelling correction, score thường là lựa chọn dễ bắt đầu. Frequency có thể hữu ích khi muốn từ phổ biến đứng trước, nhưng dễ ưu tiên từ phổ biến sai ngữ cảnh.

~~~json
{
  "term": {
    "field": "body",
    "sort": "frequency",
    "size": 5
  }
}
~~~

### 4.7. min_doc_freq và max_term_freq

Hai tham số giúp kiểm soát vocabulary:

- min_doc_freq: bỏ candidate quá hiếm theo document frequency.
- max_term_freq: giới hạn tần suất của term đầu vào; term đầu vào đã quá phổ biến có thể được xem là đúng và không cần đề xuất sửa.

Chúng giúp giảm candidate không đáng tin cậy và chi phí. Cần kiểm tra semantics và giá trị mặc định của phiên bản Elasticsearch đang dùng trước khi tuning; ngưỡng quá cao có thể loại tên riêng hoặc thuật ngữ domain chỉ xuất hiện trong ít tài liệu.

### 4.8. shard_size và phân tán

Term candidates được tìm trên shard. shard_size điều khiển số candidate được lấy từ mỗi shard trước khi hợp nhất kết quả. Tăng shard_size có thể cải thiện khả năng tìm candidate tốt trong index nhiều shard, nhưng làm tăng công việc và dữ liệu trao đổi.

Bắt đầu với mặc định, sau đó benchmark trên index có số shard và vocabulary gần production. Không tăng shard_size một cách máy móc.

### 4.9. string_distance

Term suggester hỗ trợ các thuật toán đo độ tương tự chuỗi như:

- internal: thuật toán nội bộ được Elasticsearch tối ưu.
- damerau_levenshtein: xét chèn, xóa, thay thế và hoán đổi hai ký tự liền kề.
- levenshtein: xét chèn, xóa và thay thế.
- jarowinkler: hữu ích cho một số kiểu khác biệt chuỗi, đặc biệt ở tiền tố.
- ngram: so sánh dựa trên các đoạn ký tự.

Ví dụ:

~~~json
{
  "term": {
    "field": "title",
    "string_distance": "damerau_levenshtein",
    "max_edits": 2
  }
}
~~~

Thuật toán distance không thay thế vocabulary hay ngữ cảnh ngôn ngữ. Một candidate gần về ký tự chưa chắc đúng về nghĩa. Giữ thuật toán mặc định trừ khi có bộ query/typo test chứng minh một lựa chọn khác tốt hơn.

## 5. Phrase suggester: sửa cả cụm từ theo ngữ cảnh

Term suggester đánh giá từng token riêng. Với câu có nhiều từ sai, sửa từng token có thể tạo ra một cụm không tự nhiên.

Ví dụ:

~~~text
Input:  distrubuted seach archtecture
Term-level candidates:
        distributed / search / architecture
~~~

Phrase suggester dùng mô hình n-gram dựa trên thống kê các term liền nhau để chọn cụm có khả năng xuất hiện trong corpus. Nó có thể cân nhắc cả những token đã tồn tại nhưng ghép với nhau không phổ biến.

### 5.1. Vì sao cần shingle field?

Phrase suggester cần field có các shingle/ngram để tính xác suất cụm từ. Trong lab, field body.trigram đã được tạo bằng shingle filter với bigram và trigram.

Nếu chỉ dùng field text bình thường mà không có shingle terms phù hợp, phrase suggester không có đầy đủ thống kê phrase model như mong đợi. Hãy thiết kế mapping trước khi index dữ liệu và reindex nếu cần thay analyzer index-time.

### 5.2. Request phrase cơ bản

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "size": 5,
        "gram_size": 3
      }
    }
  }
}
~~~

- phrase chọn Phrase suggester.
- field trỏ tới field có shingle/ngram.
- size là số phrase candidate tối đa trả về.
- gram_size nên tương ứng với kích thước shingle lớn nhất được index.

### 5.3. direct_generator

Phrase suggester cần candidate term cho từng token. direct_generator cấu hình cách tạo candidate, thường dựa trên Term suggester ở field gốc:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2,
            "prefix_length": 1,
            "min_word_length": 3
          }
        ]
      }
    }
  }
}
~~~

direct_generator có thể có nhiều cấu hình field khác nhau. Ví dụ một generator dùng field title, một generator dùng body; điều này hữu ích khi vocabulary của title có tên sản phẩm và body có thuật ngữ rộng hơn.

Nếu generator dùng field không phù hợp analyzer hoặc vocabulary, candidate có thể thiếu hoặc quá nhiều. Hãy kiểm tra từng generator bằng term suggester trước khi thêm vào phrase suggester.

### 5.4. confidence

confidence điều chỉnh ngưỡng điểm cần đạt so với phrase đầu vào. Candidate thường chỉ được giữ khi score của nó đủ cao so với score của input theo hệ số confidence.

- confidence cao: thận trọng hơn, giảm số gợi ý yếu.
- confidence thấp: dễ đưa thêm candidate có score thấp hơn.
- confidence bằng 1.0: dùng score đầu vào làm ngưỡng tham chiếu.

Ví dụ:

~~~json
{
  "phrase": {
    "field": "body.trigram",
    "confidence": 1.0,
    "size": 5
  }
}
~~~

Không hiểu confidence là xác suất đúng tuyệt đối. Nó là ngưỡng tương đối trong mô hình scoring của phrase suggester; không phải calibration score 0–1 giống xác suất phân loại.

### 5.5. max_errors

max_errors xác định mức lỗi tối đa mà phrase suggester có thể chấp nhận khi thay token trong câu. Có thể biểu diễn số lỗi tối đa hoặc tỷ lệ so với số token trong phrase.

Giá trị lớn hơn cho phép thay nhiều token hơn và tăng khả năng tạo candidate khác xa input. Điều này có thể hữu ích với câu dài có nhiều lỗi, nhưng dễ sinh phrase không còn giữ ý định ban đầu.

Ví dụ:

~~~json
{
  "phrase": {
    "field": "body.trigram",
    "max_errors": 1.0,
    "size": 5
  }
}
~~~

Chọn max_errors dựa trên độ dài truy vấn và mức độ chấp nhận sửa. Với truy vấn ngắn, thay một token có thể đã làm thay đổi đáng kể ý nghĩa.

### 5.6. gram_size

gram_size là kích thước n-gram lớn nhất được dùng trong phrase model. Nếu analyzer tạo bigram và trigram, gram_size 3 là cấu hình tương ứng.

Nếu gram_size nhỏ hơn shingle lớn nhất, một phần thống kê đã index có thể không được tận dụng. Nếu lớn hơn kích thước shingle đã index, model không có đủ gram tương ứng. Hãy giữ mapping analyzer và phrase options nhất quán.

### 5.7. highlight

Phrase suggester có thể trả chuỗi được đánh dấu phần khác biệt:

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "highlight": {
          "pre_tag": "<em>",
          "post_tag": "</em>"
        }
      }
    }
  }
}
~~~

Response có thể chứa trường highlighted trong mỗi option. Dùng nó để trình bày phần được đề xuất; không render HTML không tin cậy trực tiếp. Nếu dùng pre_tag/post_tag tùy chỉnh, hãy escape phần text còn lại ở tầng UI.

### 5.8. collate: kiểm tra phrase suggestion có khớp tài liệu

Một phrase candidate có thể hợp lý theo thống kê n-gram nhưng không có tài liệu nào thực sự chứa cụm đó. collate cho phép chạy một query template với suggestion đã thay vào để kiểm tra có tài liệu match hay không.

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2
          }
        ],
        "collate": {
          "query": {
            "source": {
              "match_phrase": {
                "body": "{{suggestion}}"
              }
            }
          },
          "prune": true
        }
      }
    }
  }
}
~~~

Cách hoạt động:

1. Phrase suggester tạo candidate.
2. Elasticsearch thay placeholder suggestion trong query template bằng phrase candidate.
3. Query được chạy để kiểm tra có document nào match.
4. Với prune true, candidate không match được loại khỏi danh sách gợi ý.
5. Response có thể cung cấp collate_match để biểu thị candidate có match hay không.

collate là bước kiểm tra theo dữ liệu hiện có; nó không chứng minh phrase đúng về ngữ nghĩa. Nếu index thiếu tài liệu hoặc query match_phrase quá chặt, candidate hữu ích có thể bị loại.

Collate có thể chạy thêm query cho các candidate, nên tăng chi phí. Dùng khi lợi ích lọc suggestion không có kết quả đủ lớn và giới hạn size phù hợp.

## 6. Term và Phrase suggester: chọn đúng công cụ

| Tiêu chí | Term suggester | Phrase suggester |
|---|---|---|
| Đơn vị gợi ý | Từng token | Cả cụm từ |
| Cơ sở candidate | Term vocabulary và string distance | Candidate term kết hợp n-gram language model |
| Ngữ cảnh từ lân cận | Hạn chế | Có |
| Field | Field có term phù hợp | Field được index shingle/ngram |
| Tuning nổi bật | max_edits, prefix_length, suggest_mode, sort | gram_size, direct_generator, confidence, max_errors |
| Collate | Không có theo cách phrase suggester cung cấp | Có |
| Chi phí | Thường đơn giản hơn | Có thể cao hơn do phrase scoring và collate |
| Ví dụ | elastisearch → elasticsearch | distrubuted seach → distributed search |

Một chiến lược thường dùng:
- Dùng Term suggester để sửa một từ đơn giản.
- Dùng Phrase suggester khi câu có nhiều token và cần ngữ cảnh.
- Chạy cả hai trong giai đoạn thử nghiệm để đo chất lượng trên query set thực tế.
- Chọn một chiến lược production dựa trên latency, precision của suggestion và hành vi chấp nhận của người dùng.

## 7. Suggesters khác gì fuzzy query, completion và search_as_you_type?

Các cơ chế này giải quyết những nhu cầu khác nhau:

| Cơ chế | Mục đích | Đặc điểm |
|---|---|---|
| Term suggester | Sửa token có thể gõ sai | Trả candidate term, dựa trên vocabulary |
| Phrase suggester | Sửa cụm từ | Dùng n-gram context để xếp phrase candidate |
| Fuzzy query | Tìm document có term gần giống input | Là query tìm document, không phải danh sách suggestion riêng |
| Completion suggester | Gợi ý khi người dùng đang nhập tiền tố | Dựa trên completion field/prefix-oriented lookup |
| search_as_you_type | Tìm khi nhập từng phần | Field mapping hỗ trợ prefix/infix-like search-as-you-type |

### 7.1. Fuzzy query

Fuzzy query dùng edit distance để match các term gần giống. Kết quả là search hits:

~~~http
POST /articles-suggest-lab/_search
{
  "query": {
    "match": {
      "title": {
        "query": "elastisearch",
        "fuzziness": "AUTO"
      }
    }
  }
}
~~~

Nếu mục tiêu là tìm document ngay cả khi có lỗi gõ, fuzzy query có thể phù hợp. Nếu muốn UI hiển thị một candidate sửa chính tả trước khi search lại, suggesters phù hợp hơn.

### 7.2. Completion suggester

Completion suggester thường dùng cho autocomplete tên sản phẩm, địa điểm hoặc tiêu đề khi người dùng đang gõ prefix. Nó cần mapping completion field và có cách index input riêng. Không dùng term/phrase suggester để thay autocomplete prefix.

### 7.3. Search-as-you-type

search_as_you_type tạo các subfield phục vụ truy vấn trong lúc người dùng nhập. Nó giải quyết matching prefix/word-order khác với việc phát hiện từ gõ sai. Một sản phẩm có thể kết hợp search_as_you_type cho autocomplete và phrase suggester cho spelling correction.

## 8. Gợi ý cho tiếng Việt và dữ liệu đa ngôn ngữ

Với tiếng Việt, lỗi gõ có thể gồm:
- Thiếu hoặc sai dấu thanh.
- Nhầm ký tự có dấu và không dấu.
- Gõ thiếu ký tự, đảo ký tự.
- Dính/tách từ không đúng.
- Viết tắt, tên sản phẩm, tên địa danh.
- Trộn tiếng Việt và tiếng Anh trong cùng truy vấn.

Term suggester dựa trên token vocabulary của field và thuật toán string distance. Nó không tự hiểu quan hệ ngôn ngữ giữa từ có dấu và không dấu, cũng không tự giải quyết mọi lỗi tách từ tiếng Việt.

### 8.1. Không giả định lowercase là đủ

Standard analyzer và lowercase có thể chuẩn hóa chữ hoa/thường và tách token theo quy tắc tokenizer. Nó không tự động biến mọi từ tiếng Việt có dấu thành không dấu hoặc bảo đảm tách từ theo đơn vị từ vựng tiếng Việt.

Nếu sản phẩm cần hỗ trợ không dấu:
- Xây dựng field riêng đã chuẩn hóa theo chính sách bỏ dấu được kiểm thử.
- Giữ field gốc có dấu để search chính xác và hiển thị.
- Có thể dùng multi-fields hoặc ingest pipeline để index song song.
- Đánh giá collision khi nhiều từ khác nghĩa trở thành cùng dạng không dấu.
- Không tự động thay query gốc nếu confidence của gợi ý chưa đủ.

### 8.2. Dùng field riêng cho suggestion

Có thể tạo các field:
- title: nội dung gốc phục vụ search.
- title.suggest: vocabulary đã chuẩn hóa cho term suggestion.
- body.trigram: shingle field cho phrase suggestion.
- title.raw: keyword phục vụ sort/filter.

Không nhất thiết dùng một analyzer cho mọi mục đích. Search relevance, sorting và spelling suggestion có yêu cầu khác nhau.

### 8.3. Tên riêng và từ hiếm

Một từ hiếm có thể là tên người, địa danh, SKU hoặc tên API đúng. Popular mode có thể ưu tiên từ phổ biến hơn nhưng lại làm sai tên riêng. Cần:
- Dùng missing hoặc always theo UX.
- Giữ original query để người dùng quay lại.
- Không auto-correct tên riêng chỉ dựa vào tần suất.
- Có dictionary/domain vocabulary nếu sản phẩm cần.
- Theo dõi tỷ lệ người dùng chấp nhận/bỏ qua suggestion.

### 8.4. Multi-language

Nếu corpus có nhiều ngôn ngữ:
- Dùng field hoặc index có analyzer phù hợp từng ngôn ngữ.
- Định tuyến suggestion theo locale hoặc language detection.
- Không gộp vocabulary khác ngôn ngữ nếu tạo candidate gây nhiễu.
- Kiểm thử query code-switching (trộn nhiều ngôn ngữ).
- Ghi nhận locale để đánh giá chất lượng theo nhóm.

## 9. Thiết kế trải nghiệm người dùng

Một suggestion tốt không chỉ có score cao. Nó cần đúng intent, dễ hiểu và không làm mất query gốc.

Luồng gợi ý:

~~~mermaid
flowchart TD
    A["Người dùng nhập query"] --> B["Gửi search + suggest"]
    B --> C["Nhận hits và suggestion options"]
    C --> D{"Có suggestion đủ tin cậy?"}
    D -- "Không" --> E["Hiển thị kết quả gốc"]
    D -- "Có" --> F["Hiển thị 'Bạn có muốn tìm...'"]
    F --> G{"Người dùng chọn?"}
    G -- "Không" --> E
    G -- "Có" --> H["Gửi search mới với query đã chọn"]
    H --> I["Hiển thị kết quả mới"]
~~~

Các nguyên tắc:
- Giữ nguyên query người dùng đã nhập.
- Hiển thị suggestion như lựa chọn, trừ khi sản phẩm có chính sách auto-correction đã được đánh giá kỹ.
- Nếu suggestion thay đổi nhiều từ, hiển thị toàn bộ cụm để người dùng nhận biết.
- Tránh hiển thị quá nhiều lựa chọn; thường 1–3 lựa chọn đủ cho UI.
- Ghi nhận suggestion impression, acceptance và reformulation theo chính sách privacy.
- Không xem click suggestion là nhãn relevance tuyệt đối; vị trí hiển thị và wording cũng ảnh hưởng hành vi.

### 9.1. Không gộp suggestion với search hit

Suggestion không phải document. Response suggest chứa candidate text và metadata; hits chứa document và _score. UI nên có mô hình DTO riêng để không nhầm option suggestion với kết quả tìm kiếm.

### 9.2. Ngưỡng hiển thị

Có thể bắt đầu bằng chính sách:
- Term suggestion chỉ hiển thị khi token gốc không tồn tại hoặc candidate vượt ngưỡng kiểm thử.
- Phrase suggestion chỉ hiển thị top 1–3 candidate và collate match nếu yêu cầu phải có tài liệu.
- Nếu nhiều candidate có score gần nhau, không tự chọn một đáp án duy nhất.
- Nếu candidate không khác input, không hiển thị dòng “Bạn có muốn tìm…?”.
- Đo tỷ lệ accept, query reformulation và zero-result sau khi chọn suggestion.

Các ngưỡng cần hiệu chỉnh bằng dữ liệu thật, không dùng một số score cố định cho mọi ngôn ngữ hoặc field.

## 10. Lab 1 — Term suggester

### Bước 1 — Kiểm tra dữ liệu và analyzer

~~~http
GET /articles-suggest-lab/_count
POST /articles-suggest-lab/_analyze
{
  "field": "title",
  "text": "Elastisearch fundamentals"
}
~~~

Xác nhận index có dữ liệu và analyzer tạo token như dự kiến.

### Bước 2 — Tìm candidate cho một từ sai

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "term_correction": {
      "text": "elastisearch",
      "term": {
        "field": "title",
        "suggest_mode": "always",
        "max_edits": 2,
        "prefix_length": 1,
        "min_word_length": 4,
        "size": 5,
        "sort": "score"
      }
    }
  }
}
~~~

Quan sát:
- Token đầu vào trong suggest response.
- Các options candidate.
- Score và frequency.
- Sự khác nhau khi đổi sort sang frequency.

Không giả định candidate chính xác sẽ luôn xuất hiện: nó phụ thuộc vocabulary, shard và dữ liệu đã index.

### Bước 3 — So sánh suggest_mode

Chạy lại request với:
- missing
- popular
- always

Thử một từ chắc chắn có trong title và một từ sai chính tả. Ghi lại trường hợp mỗi mode trả về hoặc không trả về options.

### Bước 4 — Thử prefix_length và max_edits

So sánh:
- max_edits 1 và 2.
- prefix_length 0 và 2.
- min_word_length 3 và 5.

Ghi nhận số candidate, candidate đúng và candidate nhiễu. Đừng chỉ chọn cấu hình có nhiều gợi ý nhất.

### Bước 5 — Thử field vocabulary

Chạy cùng một input với field title và body. So sánh candidate. Field body có thể có vocabulary rộng hơn nhưng cũng có nhiều thuật ngữ hiếm hơn.

## 11. Lab 2 — Phrase suggester với shingle và collate

### Bước 1 — Xác nhận analyzer shingle

~~~http
POST /articles-suggest-lab/_analyze
{
  "analyzer": "body_trigram",
  "text": "Elasticsearch supports distributed search"
}
~~~

Quan sát unigram, bigram và trigram trong token output. Nếu không thấy shingle như mong đợi, kiểm tra analyzer, filter và mapping subfield.

### Bước 2 — Chạy Phrase suggester

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2,
            "prefix_length": 1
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

Quan sát phrase options, score và highlighted phrase nếu được trả về.

### Bước 3 — Thêm collate

~~~http
POST /articles-suggest-lab/_search
{
  "size": 0,
  "suggest": {
    "phrase_correction": {
      "text": "distrubuted seach",
      "phrase": {
        "field": "body.trigram",
        "gram_size": 3,
        "size": 5,
        "direct_generator": [
          {
            "field": "body",
            "suggest_mode": "always",
            "max_edits": 2
          }
        ],
        "collate": {
          "query": {
            "source": {
              "match_phrase": {
                "body": "{{suggestion}}"
              }
            }
          },
          "prune": true
        }
      }
    }
  }
}
~~~

So sánh options trước và sau collate. Candidate không có document match có thể bị loại khi prune true. Thử đổi match_phrase sang match để thấy sự khác nhau về điều kiện collate; chọn loại query phản ánh đúng yêu cầu sản phẩm.

### Bước 4 — Tuning confidence và max_errors

Thử các giá trị confidence và max_errors khác nhau trên cùng query set. Ghi:
- Số candidate trả về.
- Candidate người đánh giá xác nhận đúng.
- Candidate sai nghĩa hoặc thay đổi intent.
- Latency của suggest request.

Không tối ưu chỉ theo số lượng options. Một suggestion ít nhưng chính xác thường hữu ích hơn một danh sách dài nhiều nhiễu.

## 12. Đánh giá chất lượng suggestion

Cần một query set có nhãn tương tự đánh giá ranking, nhưng đơn vị đánh giá là suggestion.

Một bản ghi đánh giá có thể chứa:

| Field | Ý nghĩa |
|---|---|
| query_id | ID truy vấn |
| original_text | Query gốc |
| expected_correction | Cụm sửa mong muốn hoặc tập đáp án chấp nhận |
| suggestion_text | Candidate hệ thống trả |
| rank | Vị trí candidate |
| accepted | Người dùng có chọn không (nếu đo online) |
| locale | Ngôn ngữ/vùng |
| intent | Ý định truy vấn |

Các metric có thể dùng:
- Suggestion Precision@k: tỷ lệ candidate trong top k được đánh giá đúng.
- Suggestion Recall@k: tỷ lệ query có ít nhất một đáp án đúng trong top k hoặc tỷ lệ đáp án được tìm thấy, tùy định nghĩa dataset.
- MRR: vị trí candidate đúng đầu tiên.
- Acceptance rate: tỷ lệ người dùng chọn suggestion được hiển thị.
- Reformulation success: tỷ lệ query sau sửa có kết quả phù hợp hơn theo nhãn/feedback.
- Zero-result reduction: mức giảm query không có kết quả sau khi chọn suggestion.

Cần định nghĩa rõ đơn vị đo và ground truth. Acceptance rate chịu ảnh hưởng của UI, vị trí, wording và thói quen người dùng; không thể xem nó là độ chính xác tuyệt đối.

### 12.1. Tách theo nhóm

Đánh giá riêng:
- Query ngắn và dài.
- Một lỗi và nhiều lỗi.
- Tiếng Việt có dấu/không dấu.
- Tiếng Anh và code-switching.
- Tên riêng, SKU, mã API.
- Query phổ biến và long-tail.
- Field title và body.

### 12.2. Offline và online

Offline test giúp so sánh analyzer/options trên tập query có nhãn cố định. Online experiment giúp biết suggestion có thực sự hữu ích trong UI hay không. Kết hợp cả hai trước khi tự động thay query gốc.

## 13. Java và Spring Data Elasticsearch

### 13.1. Gửi suggest bằng Elasticsearch Java API Client

REST JSON là cách dễ đối chiếu request nhất. Java API Client có typed builders cho SearchRequest và Suggest, nhưng tên class/builder phụ thuộc phiên bản client.

Pseudocode:

~~~java
// PSEUDOCODE: tên builder/generated type thay đổi theo Elasticsearch Java API Client version.
SearchRequest request = SearchRequest.of(s -> s
    .index("articles-suggest-lab")
    .size(0)
    .suggest(sg -> sg
        .suggesters("term_correction", t -> t
            .text("elastisearch")
            .term(ts -> ts
                .field("title")
                .suggestMode(SuggestMode.Always)
                .maxEdits(2)
                .prefixLength(1)
                .size(5)
            )
        )
    )
);

SearchResponse<Void> response =
    elasticsearchClient.search(request, Void.class);
~~~

Đoạn trên mô tả cấu trúc request; generated API có thể dùng kiểu Suggestion/TermSuggest hoặc overload khác. Kiểm tra phiên bản dependency và dùng IDE/compiler để xác định chính xác builder đang có. Không coi pseudocode là source code đảm bảo biên dịch nguyên trạng.

### 13.2. Phrase suggester

Pseudocode cấu trúc:

~~~java
// PSEUDOCODE: kiểm tra tên builder phrase/directGenerator/collate theo client version.
SearchRequest request = buildSearchRequestWithPhraseSuggestion(
    "articles-suggest-lab",
    "distrubuted seach",
    "body.trigram",
    3,
    true
);

SearchResponse<Void> response =
    elasticsearchClient.search(request, Void.class);
~~~

Trong ứng dụng thực tế, có thể tạo request bằng typed Java API Client hoặc dùng REST client phù hợp phiên bản để gửi JSON. Dù dùng cách nào, cần test request serialization và parse response.

### 13.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp ElasticsearchOperations và NativeQuery cho query native. Suggest API có thể cần dùng Elasticsearch Java API Client/transport bên dưới tùy version; không giả định mọi repository abstraction đều có API suggest chuyên biệt giống nhau.

Một kiến trúc service phù hợp:

1. SuggestionService nhận original query và locale.
2. Query validator giới hạn độ dài, số token và loại input.
3. Analyzer/field resolver chọn field suggestion theo locale.
4. Suggest query builder tạo term hoặc phrase request.
5. Elasticsearch client thực thi request.
6. Response mapper chuyển options thành Suggestion DTO.
7. UI hiển thị candidate; khi người dùng chọn, SearchService chạy query mới.

### 13.4. DTO response

~~~java
public record SuggestionOption(
    String text,
    double score,
    Long frequency,
    boolean collateMatch
) {}

public record SuggestionResponse(
    String originalText,
    String suggestionType,
    List<SuggestionOption> options
) {}
~~~

DTO là mô hình ứng dụng minh họa. Term options có thể có frequency; phrase options có thể có highlighted/collate_match. Mapper nên xử lý khác biệt response theo từng suggester thay vì giả định mọi option có cùng field.

### 13.5. Kiểm soát đầu vào và quyền truy cập

- Giới hạn độ dài query và số token.
- Allowlist field/analyzer theo locale.
- Không cho client truyền index hoặc field tùy ý.
- Giữ tenant/security filters khi chạy search sau suggestion.
- Không log nguyên văn query nếu có thể chứa dữ liệu cá nhân/nhạy cảm.
- Rate limit endpoint suggestion vì autocomplete/suggest có thể được gọi thường xuyên.
- Cache chỉ khi key bao gồm các yếu tố ảnh hưởng kết quả như locale, tenant, field và phiên bản dữ liệu phù hợp.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không có candidate | Từ điển field không chứa term phù hợp | Kiểm tra field, analyzer và dữ liệu đã index |
| Candidate sai ngôn ngữ | Trộn vocabulary nhiều ngôn ngữ | Tách field/index theo locale |
| Từ gõ sai nhưng missing không trả gợi ý | Token đầu vào vẫn tồn tại trong field vocabulary | Thử popular/always theo UX |
| Từ đúng bị sửa thành từ phổ biến | Dùng popular hoặc always không kiểm soát | Giữ original và chỉ gợi ý có ngưỡng |
| Candidate quá nhiều | max_edits/prefix/min length quá rộng | Giảm edit distance, tăng prefix hoặc min length |
| Không sửa được lỗi ở ký tự đầu | prefix_length quá lớn | Giảm prefix_length |
| Phrase suggester trả kết quả yếu | Field không có shingle/ngram phù hợp | Tạo shingle field và kiểm tra Analyze API |
| Phrase model thiếu trigram | gram_size không khớp analyzer | Đồng bộ gram_size với max_shingle_size |
| Phrase candidate không khớp document | Chưa dùng collate hoặc corpus thiếu tài liệu | Dùng collate phù hợp và kiểm tra qrels/corpus |
| Collate loại candidate hữu ích | Query collate quá chặt hoặc index chưa đủ | Điều chỉnh match/match_phrase và prune policy |
| Suggestion score bị hiểu như _score | Nhầm score candidate với relevance document | Xử lý response theo đúng loại score |
| Query gốc tự đổi ngoài ý muốn | Ứng dụng tự động thay text từ options | Giữ original, yêu cầu người dùng chọn hoặc có policy rõ |
| Latency tăng | Phrase scoring/collate hoặc nhiều suggester cùng lúc | Giảm size, candidate và collate; benchmark |
| Tên riêng bị sửa | Vocabulary frequency không phản ánh domain | Dictionary/domain field, allowlist và đánh giá riêng |

## 15. Checklist trước khi đưa vào production

- [ ] Đã xác định cần sửa từng token hay cả phrase?
- [ ] Field suggestion có analyzer và vocabulary phù hợp?
- [ ] Phrase field đã index shingle/ngram đúng kích thước?
- [ ] Analyze API xác nhận token stream?
- [ ] suggest_mode phù hợp UX?
- [ ] max_edits, prefix_length, min_word_length và size đã được benchmark?
- [ ] Field title/body/dedicated suggestion đã được chọn có chủ đích?
- [ ] Phrase gram_size khớp analyzer?
- [ ] confidence và max_errors được đánh giá bằng query set?
- [ ] collate có thật sự cần và query template đúng?
- [ ] Original query luôn được giữ lại?
- [ ] Candidate không tự động thay query nếu chưa có chính sách?
- [ ] Locale và vocabulary đa ngôn ngữ được tách phù hợp?
- [ ] Tên riêng, mã sản phẩm và thuật ngữ hiếm đã được kiểm thử?
- [ ] Có metric offline và online để đo suggestion quality?
- [ ] Endpoint có rate limit, input validation và privacy policy?
- [ ] Đã đo latency và payload trên dữ liệu gần production?

## 16. Câu hỏi tự kiểm tra

1. Term suggester và Phrase suggester khác nhau ở đơn vị gợi ý nào?
2. Vì sao Term suggester không hiểu đầy đủ ngữ cảnh câu?
3. suggest_mode missing, popular và always khác nhau thế nào?
4. max_edits có các giá trị hỗ trợ nào?
5. prefix_length có thể làm mất candidate đúng trong trường hợp nào?
6. sort score khác sort frequency thế nào?
7. Vì sao không nên dùng keyword field nguyên chuỗi làm field sửa từng token?
8. Shingle filter tạo ra những token gì?
9. Phrase suggester cần field nào và vì sao?
10. gram_size nên liên hệ với cấu hình shingle ra sao?
11. direct_generator có nhiệm vụ gì?
12. confidence có phải xác suất candidate đúng không?
13. max_errors ảnh hưởng số token có thể được sửa thế nào?
14. collate chạy query gì và prune true có tác dụng gì?
15. Vì sao collate có thể làm tăng latency?
16. Fuzzy query khác suggest API ở loại kết quả trả về nào?
17. Completion suggester khác phrase suggester ra sao?
18. Vì sao lowercase không đủ để xử lý mọi lỗi tiếng Việt?
19. Acceptance rate có phải precision tuyệt đối không?
20. Ứng dụng nên xử lý original query và suggestion options thế nào?

### Bài tập tình huống

Một cổng tài liệu kỹ thuật có truy vấn tiếng Việt, tiếng Anh và code-switching. Người dùng thường gõ sai tên công nghệ, tên API, từ chuyên môn và cụm từ dài. Nhóm sản phẩm muốn hiển thị tối đa hai gợi ý, giữ nguyên query gốc và không làm thay đổi kết quả nếu người dùng không chọn.

Hãy thiết kế:

1. Mapping cho title, body, dedicated term-suggest field và body shingle field.
2. Analyzer cho từng locale và quy tắc chọn field.
3. Term suggester cho typo một token.
4. Phrase suggester với direct_generator và gram_size.
5. Confidence, max_errors và collate policy.
6. Query set có nhãn cho tiếng Việt có dấu/không dấu, tiếng Anh, code-switching và tên riêng.
7. DTO Java/Spring cho term options và phrase options.
8. UI flow giữ original query và gửi search mới khi người dùng chọn.
9. Offline metrics, acceptance rate, zero-result reduction và latency guardrails.
10. Chính sách bảo vệ query text trong log và analytics.

Giải thích vì sao không thể chọn suggestion chỉ theo tần suất hoặc tự động thay mọi từ hiếm bằng từ phổ biến hơn.

## 17. Tài liệu tham khảo

- [Term suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#term-suggester) — candidate term, suggest_mode, edit distance và các option.
- [Phrase suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#phrase-suggester) — n-gram language model, direct_generator, confidence và collate.
- [Suggesters](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters) — cấu trúc suggest API và các loại suggester.
- [Shingle token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-shingle-tokenfilter) — tạo n-gram token liền nhau.
- [Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query) — tìm kiếm term theo edit distance.
- [Completion suggester](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-suggesters#completion-suggester) — autocomplete theo prefix.

**Tiêu chí hoàn thành:** Người học chạy được Term suggester để đề xuất candidate cho từng token; cấu hình Phrase suggester với shingle field, direct_generator và collate; giải thích được suggest_mode, max_edits, prefix_length, confidence và max_errors; phân biệt suggesters với fuzzy/completion/search_as_you_type; thiết kế được trải nghiệm giữ nguyên query gốc; và tích hợp được request/response vào Java/Spring Data Elasticsearch với kiểm soát locale, hiệu năng và quyền riêng tư.

