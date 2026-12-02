# Sparse Vector, Semantic Text và điều kiện sử dụng theo phiên bản

## 1. Bài toán tìm kiếm theo ngữ nghĩa

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch hỗ trợ lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation, vector search và tích hợp Java hoặc Spring Data Elasticsearch. Tìm kiếm từ khóa truyền thống thường dựa vào term sau khi phân tích văn bản. Cách này hiệu quả khi người dùng nhớ đúng từ cần tìm, nhưng có thể bỏ lỡ document diễn đạt cùng ý bằng từ khác.

Ví dụ người dùng hỏi “làm sao giảm tiền điện khi bật điều hòa”, trong khi tài liệu lưu “các biện pháp tiết kiệm năng lượng cho máy lạnh”. Hai câu có ý nghĩa gần nhau nhưng ít từ trùng khớp. Semantic search dùng mô hình học máy để biểu diễn văn bản thành vector, từ đó tìm tài liệu theo mức độ liên quan về ngữ nghĩa.

Elasticsearch hỗ trợ nhiều cách lưu và truy vấn biểu diễn này. Bài học tập trung vào hai thành phần:

- **Sparse vector**: field lưu các feature/token cùng trọng số. Đây là lựa chọn thường gặp với mô hình learned sparse retrieval như ELSER.
- **Semantic text**: field suy luận ngữ nghĩa ở tầng mapping. Elasticsearch tự gọi inference endpoint, tạo vector và xử lý chunking cho văn bản.

Hai khái niệm có liên hệ nhưng không đồng nghĩa. Sparse vector là kiểu field chứa biểu diễn thưa; semantic text là kiểu field mức cao, có thể lưu sparse hoặc dense vector tùy inference endpoint.

Sau bài học, người học có thể:

1. Giải thích sparse representation, token-weight pair và learned sparse retrieval.
2. Tạo inference endpoint và ingest pipeline để sinh ELSER tokens vào sparse_vector.
3. Dùng sparse_vector query với query text hoặc vector đã tính sẵn.
4. Cấu hình semantic_text và hiểu vai trò của inference_id, search_inference_id, chunking.
5. Truy vấn semantic_text bằng match query và nhận biết truy vấn sparse/dense bên dưới.
6. Chọn ELSER hoặc multilingual embedding model theo ngôn ngữ dữ liệu.
7. Kiểm tra giới hạn version, license, index compatibility và thay đổi default inference endpoint.
8. Đánh giá khi nào nên dùng field thủ công, khi nào nên dùng semantic_text.

## 2. Sparse vector là gì?

### 2.1. Vector thưa và vector dày

Một vector dày (dense vector) có một số chiều cố định. Ví dụ một embedding có 768 chiều thường lưu một dãy 768 số:

```json
{
  "embedding": [0.12, -0.08, 0.41, 0.03]
}
```

Ví dụ rút gọn chỉ có bốn chiều; model thực tế thường tạo nhiều chiều hơn. Hầu hết chiều có một giá trị khác 0.

Sparse vector lưu các feature có trọng số khác 0 dưới dạng cặp tên và số:

```json
{
  "tokens": {
    "machine": 1.2,
    "learning": 2.1,
    "neural": 0.8,
    "network": 1.7
  }
}
```

Thay vì cấp phát một mảng lớn với phần lớn phần tử bằng 0, biểu diễn thưa chỉ ghi những feature có trọng số. Với learned sparse retrieval, feature thường là token do mô hình dự đoán; chúng không nhất thiết trùng với từ nguyên văn trong document.

### 2.2. Learned sparse retrieval và ELSER

ELSER (Elastic Learned Sparse EncodeR) là mô hình retrieval của Elastic. Nó chuyển văn bản thành tập token và trọng số được học từ dữ liệu huấn luyện. Các token này là learned associations phản ánh mức độ liên quan, **không đơn giản là danh sách từ đồng nghĩa**.

Ví dụ một đoạn nói về “car” có thể được mở rộng bằng các feature liên quan đến “vehicle”, “automobile” hoặc ngữ cảnh giao thông, ngay cả khi các từ đó không xuất hiện trực tiếp trong câu gốc.

Khi index và query:

1. Inference model biến nội dung document thành token-weight pairs.
2. Các cặp này được lưu trong field sparse_vector.
3. Query text được cùng inference model biến thành token-weight pairs.
4. Elasticsearch so khớp feature giữa query và document, sau đó tính điểm liên quan.

Về trực giác, điểm có thể hiểu như tổng tích giữa trọng số feature chung:

\[
score(d,q) \approx \sum_{t \in T_d \cap T_q} w_{d,t}\,w_{q,t}
\]

Trong đó \(T_d\) là tập feature của document, \(T_q\) là tập feature của query, còn \(w\) là trọng số tương ứng. Đây là mô hình giải thích trực quan cho sparse scoring; không nên xem nó là công thức đầy đủ cho mọi chi tiết nội bộ của từng phiên bản.

### 2.3. Đặc điểm của sparse_vector field

Sparse vector được thiết kế để lưu feature-weight pairs và phục vụ truy vấn sparse chuyên dụng:

- Dùng với query sparse_vector; có thể gặp text_expansion trong code cũ.
- Không hỗ trợ analyzer, sort hoặc aggregation như field text/keyword thông thường.
- Chỉ chấp nhận giá trị dương; giá trị âm bị từ chối.
- Độ chính xác lưu trữ có giới hạn khoảng 9 significant bits, tương đương sai số tương đối xấp xỉ 0,4%.
- Với index mới, token pruning có thể được bật mặc định để giảm feature ít ý nghĩa và cải thiện hiệu năng.
- Theo mặc định hiện hành, vector không được trả trong _source của các API search/get; có thể yêu cầu qua fields hoặc cấu hình lưu vector trong _source.

Không dùng sparse_vector để thay thế field text nếu ứng dụng vẫn cần highlight, analyzer, match từ khóa hoặc aggregation. Thường nên lưu cả nội dung gốc trong text và biểu diễn học máy trong sparse_vector.

## 3. Tạo sparse_vector thủ công với ELSER

Khi dùng sparse_vector trực tiếp, ứng dụng phải quản lý các bước inference và lưu token. Cách phổ biến là tạo inference endpoint, khai báo mapping, rồi dùng ingest pipeline để tạo sparse representation.

### 3.1. Tạo inference endpoint

Ví dụ tạo endpoint ELSER trên inference service của Elasticsearch:

```http
PUT _inference/sparse_embedding/elser-v2-endpoint
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".elser_model_2"
  }
}
```

elser-v2-endpoint là tên endpoint do ứng dụng đặt. model_id là ID model ELSER v2 được hỗ trợ trong deployment. Nếu model chưa được tải và deploy, Elasticsearch sẽ khởi tạo quá trình này; cần chờ endpoint sẵn sàng trước khi index hoặc query.

Trên deployment dùng Elastic Inference Service (EIS), cấu hình endpoint có thể khác. Hãy dùng đúng service và endpoint ID được hỗ trợ bởi loại deployment đang chạy.

Có thể kiểm tra inference trực tiếp:

```http
POST _inference/sparse_embedding/elser-v2-endpoint
{
  "input": "The vehicle needs regular maintenance and a reliable braking system."
}
```

Response trả về sparse_embedding, trong đó mỗi phần tử có embedding là object token-weight và is_truncated cho biết input có bị cắt hay không. Kiểm tra is_truncated khi nội dung dài; nếu bị truncate, phần cuối văn bản có thể không được mô hình xử lý.

### 3.2. Khai báo mapping

Lưu nội dung gốc và token vector ở hai field riêng:

```http
PUT /elser_manual_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_tokens": {
        "type": "sparse_vector"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

content giữ văn bản gốc để hiển thị hoặc tìm kiếm lexical. content_tokens chứa feature do ELSER sinh ra. Không tự tạo token bằng cách tách từ thông thường rồi đưa vào sparse_vector; các trọng số cần đến từ inference model tương thích.

### 3.3. Tạo ingest pipeline

Inference processor có thể gọi model khi document đi qua pipeline:

```http
PUT _ingest/pipeline/elser-manual-pipeline-006
{
  "description": "Generate ELSER sparse tokens from content",
  "processors": [
    {
      "inference": {
        "model_id": "elser-v2-endpoint",
        "input_output": [
          {
            "input_field": "content",
            "output_field": "content_tokens"
          }
        ]
      }
    }
  ]
}
```

model_id trong inference processor nhận inference endpoint ID. input_field chỉ ra văn bản nguồn; output_field là field nhận token-weight pairs. Pipeline giúp ứng dụng không phải gọi inference riêng rồi tự ghép response vào document.

### 3.4. Index document qua pipeline

```http
POST /elser_manual_006/_doc/1?pipeline=elser-manual-pipeline-006&refresh=wait_for
{
  "title": "Vehicle maintenance",
  "content": "Regular vehicle maintenance includes checking brakes, tires, engine oil, and battery condition.",
  "category": "automotive"
}
```

Pipeline chạy inference và bổ sung content_tokens trước khi document được index. Ứng dụng nên theo dõi lỗi inference, timeout, input bị truncate và throughput của model deployment.

### 3.5. Query sparse vector

Dùng cùng inference endpoint để biến query text thành sparse query vector:

```http
GET /elser_manual_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "elser-v2-endpoint",
      "query": "How can I keep my car safe and reliable?"
    }
  }
}
```

inference_id phải tương thích với model đã tạo token khi index. Không dùng endpoint khác model chỉ vì nó cũng trả sparse vector; không gian feature và trọng số có thể không tương thích.

Nếu ứng dụng đã tính sẵn query vector bằng chính model đó, có thể truyền query_vector để bỏ qua inference ở query time:

```json
{
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "query_vector": {
        "vehicle": 1.4,
        "brakes": 1.1,
        "maintenance": 0.9
      }
    }
  }
}
```

Các trọng số trong ví dụ chỉ minh họa cấu trúc request. Trong ứng dụng thật, không tự đoán feature hoặc trọng số; lấy chúng từ đúng inference model.

## 4. Token pruning cho sparse vector

Sparse representation có thể chứa nhiều token. Một số token rất phổ biến và có trọng số thấp, ít giúp phân biệt document. Token pruning loại bớt feature không đáng kể để giảm chi phí tìm kiếm.

### 4.1. Cấu hình pruning ở field

Ví dụ cấu hình index options:

```http
PUT /elser_pruned_006
{
  "mappings": {
    "properties": {
      "content_tokens": {
        "type": "sparse_vector",
        "index_options": {
          "prune": true,
          "pruning_config": {
            "tokens_freq_ratio_threshold": 5,
            "tokens_weight_threshold": 0.4
          }
        }
      }
    }
  }
}
```

Hai tham số chính:

| Tham số | Ý nghĩa |
| --- | --- |
| tokens_freq_ratio_threshold | Token có tần suất vượt quá bội số này so với tần suất trung bình có thể bị xem là outlier. |
| tokens_weight_threshold | Token có trọng số thấp hơn ngưỡng này có thể bị xem là không đáng kể. |

Theo cấu hình mặc định hiện hành, ngưỡng thường dùng là 5 và 0,4. Token chỉ bị loại khi cả điều kiện tần suất cao và trọng số thấp đều cho thấy nó không quan trọng. Các giá trị mặc định được lựa chọn dựa trên thử nghiệm ELSER v2; cần đánh giá lại trên dữ liệu riêng.

### 4.2. Query-time pruning

Query sparse_vector cũng có thể bật pruning:

```json
{
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "elser-v2-endpoint",
      "query": "How can I maintain a vehicle?",
      "prune": true,
      "pruning_config": {
        "tokens_freq_ratio_threshold": 5,
        "tokens_weight_threshold": 0.4,
        "only_score_pruned_tokens": false
      }
    }
  }
}
```

Phân biệt pruning trong index_options với pruning trong query:

- Field-level pruning kiểm soát cấu hình lưu/index sparse vector.
- Query-level pruning loại token ít ý nghĩa trong query vector để giảm công việc tìm kiếm.

Pruning query được thực hiện ở cấp shard. Trên index nhiều shard, tập token bị loại có thể khác nhau giữa shard do phân bố document khác nhau. Với truy vấn cần chất lượng cao, Elastic khuyến nghị cân nhắc rescore bằng các token đã bị prune để giảm sai khác này. Không bật pruning chỉ vì muốn query nhanh hơn; hãy so sánh recall và ranking trên bộ query đánh giá.

## 5. Semantic Text là gì?

semantic_text là field type mức cao cho semantic search trên văn bản. Nó tự động hóa phần lớn công việc trước đây phải tự lắp ghép:

- Chọn kiểu vector nội bộ (sparse_vector hoặc dense_vector) dựa trên inference endpoint.
- Sinh vector khi index document.
- Gọi inference khi xử lý query.
- Chia văn bản dài thành các chunk khi cần.
- Kết hợp các chunk để tính độ liên quan của document.

Ứng dụng gửi văn bản gốc vào field semantic_text; không phải tự tạo sparse_vector hoặc dense_vector ở tầng client.

### 5.1. Semantic Text chỉ nhận văn bản

semantic_text hỗ trợ text. Nếu cần embedding cho hình ảnh, audio, video hoặc PDF bằng inference endpoint đa phương thức, xem field type semantic cùng model tương thích. Không gửi binary hoặc object GeoJSON vào semantic_text với kỳ vọng nó tự hiểu mọi modality.

### 5.2. Khai báo mapping

Ví dụ mapping dùng inference endpoint cụ thể:

```http
PUT /semantic_text_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "my-text-inference-endpoint",
        "chunking_settings": {
          "strategy": "sentence"
        }
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

inference_id là endpoint dùng để tạo biểu diễn lúc index. Khi không khai báo search_inference_id, endpoint này cũng được dùng để tạo query representation. Tên endpoint trong ví dụ là placeholder; endpoint phải được tạo trước và có task type phù hợp.

### 5.3. Inference endpoint và model

semantic_text có thể dùng endpoint thực hiện:

- sparse_embedding: tạo sparse vector, ví dụ ELSER.
- text_embedding: tạo dense vector từ văn bản.
- embedding: một số endpoint tương thích khác.

Field type sẽ chọn representation nội bộ theo endpoint. Với semantic_text, không cần tự khai báo dims hoặc tự dựng vector field như khi dùng dense_vector thủ công.

Với văn bản tiếng Anh, ELSER là một lựa chọn sparse retrieval của Elastic. Với văn bản không phải tiếng Anh, tài liệu Elastic khuyến nghị E5 multilingual; ví dụ endpoint .multilingual-e5-small-elasticsearch dùng task text_embedding và tạo dense vectors. Cần đánh giá model trên ngôn ngữ và domain thực tế, đặc biệt với tiếng Việt, tên riêng, mã sản phẩm và thuật ngữ chuyên ngành.

### 5.4. Chunking văn bản dài

Inference endpoint có giới hạn lượng text mỗi lần xử lý. semantic_text tự chia văn bản dài thành các passage nhỏ (chunk), sinh vector cho từng chunk và lưu vị trí bắt đầu/kết thúc của chunk trong văn bản gốc.

Khi query, các chunk được tìm kiếm riêng; passage phù hợp nhất góp phần tính điểm cho document. Điều này giúp tài liệu dài không bị nén thành một biểu diễn duy nhất làm mất các đoạn nội dung quan trọng.

Có thể cấu hình chunking_settings theo strategy của endpoint, ví dụ sentence hoặc word, và điều chỉnh kích thước/overlap khi được hỗ trợ. Thay đổi chunking settings không tự áp dụng cho document đã index; cần reindex để tạo lại chunk theo cấu hình mới.

Không nên tắt chunking bằng strategy none nếu văn bản có thể vượt giới hạn token của model. Một số service có thể trả lỗi hoặc cắt input; hãy xác nhận behavior của endpoint cụ thể.

## 6. Truy vấn Semantic Text

### 6.1. Dùng match query

Với semantic_text, cách truy vấn được khuyến nghị là match query:

```http
GET /semantic_text_006/_search
{
  "size": 5,
  "query": {
    "match": {
      "content": {
        "query": "Làm thế nào để giảm điện năng tiêu thụ của máy lạnh?"
      }
    }
  }
}
```

Match query nhận văn bản tự nhiên và sử dụng inference endpoint gắn với field. Elasticsearch tự chọn cách tìm kiếm phù hợp với vector representation:

- Nếu endpoint tạo sparse embeddings, semantic search dùng sparse retrieval.
- Nếu endpoint tạo dense embeddings, match query thực hiện kNN search trên dense vectors.

Do đó, ứng dụng có thể giữ query DSL đơn giản ngay cả khi thay đổi loại vector bên dưới. Những tùy chọn dành riêng cho lexical search, như analyzer hoặc fuzziness, không có cùng ý nghĩa trên semantic_text vì field này không phải field lexical thông thường.

### 6.2. Dùng sparse_vector query trực tiếp trên semantic_text

Khi cần tùy chỉnh sparse retrieval, có thể dùng sparse_vector query trực tiếp trên semantic_text field đang dùng sparse inference model:

```http
GET /semantic_text_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content",
      "query": "How can I reduce electricity use from air conditioning?",
      "prune": true
    }
  }
}
```

Ví dụ này chỉ phù hợp khi field content được cấu hình với inference endpoint sparse tương thích. Nếu field dùng dense embedding như E5, hãy dùng match query hoặc kNN theo đúng trường hợp; không gửi sparse_vector query vào dense field.

Khi target field là semantic_text và inference endpoint đã được cấu hình, Elasticsearch có thể suy ra inference endpoint cho sparse_vector query. Với field sparse_vector thông thường, cần chỉ rõ inference_id hoặc truyền query_vector đã tính trước.

### 6.3. Không nhầm semantic query cũ với semantic_text

Query type có tên semantic từng được dùng để tìm trên semantic/semantic_text field. Tài liệu hiện hành không khuyến nghị semantic query cho dự án mới; dùng match query cho semantic_text. Các triển khai cũ vẫn có thể giữ semantic query trong giai đoạn tương thích, nhưng nên có kế hoạch chuyển đổi theo phiên bản.

### 6.4. Kết hợp lexical và semantic search

Semantic retrieval giúp tìm ý nghĩa tương đồng; lexical retrieval vẫn có ưu thế với mã sản phẩm, số hiệu, tên riêng, cụm từ chính xác hoặc thuật ngữ phải khớp. Nhiều hệ thống dùng hybrid search:

- BM25/Query DSL xử lý exact term và nội dung lexical.
- Sparse/dense semantic retrieval tìm nội dung gần nghĩa.
- Retriever fusion như Reciprocal Rank Fusion (RRF) hợp nhất thứ hạng của các nhánh.

Ví dụ minh họa kết hợp lexical và semantic_text bằng bool:

```http
GET /semantic_text_006/_search
{
  "size": 10,
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "title": {
              "query": "máy lạnh tiết kiệm điện",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "content": {
              "query": "cách giảm lượng điện tiêu thụ khi làm mát căn phòng"
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Boost trong ví dụ là điểm khởi đầu để thử nghiệm, không phải tỷ lệ chuẩn cho mọi dataset. Khi score lexical và semantic có thang đo khác nhau, RRF hoặc retriever fusion có thể ổn định hơn việc cộng trực tiếp score. Hãy đánh giá bằng bộ query và relevance judgments đại diện cho người dùng.

## 7. Chọn model theo ngôn ngữ và dữ liệu

Không phải model semantic nào cũng phù hợp như nhau cho mọi ngôn ngữ:

| Model/loại endpoint | Biểu diễn | Hướng sử dụng |
| --- | --- | --- |
| ELSER v2 | Sparse vector | Được Elastic khuyến nghị cho văn bản và query tiếng Anh. |
| Multilingual E5 | Dense vector | Được Elastic khuyến nghị cho văn bản và query không phải tiếng Anh. |
| Jina hoặc endpoint bên thứ ba | Dense hoặc loại được endpoint hỗ trợ | Kiểm tra danh sách model, modality, license và khả năng tương thích của endpoint. |
| Custom sparse model | Sparse vector | Chỉ dùng khi model hỗ trợ sparse_embedding và phù hợp ngôn ngữ/domain. |

Với nội dung tiếng Việt, không nên mặc định ELSER là lựa chọn tốt nhất chỉ vì nó tạo sparse vector. ELSER được tối ưu cho tiếng Anh; multilingual E5 là điểm bắt đầu phù hợp hơn cho semantic search không phải tiếng Anh. Cần kiểm thử bằng query tiếng Việt thật, có dấu/không dấu, tên riêng, mã sản phẩm và câu hỏi ngắn/dài.

Nếu ứng dụng cần cả tiếng Việt lẫn tiếng Anh, có thể dùng một model đa ngôn ngữ đã đánh giá hoặc tách các field/index theo model. Không trộn embeddings từ các model không tương thích trong cùng một không gian vector.

## 8. Điều kiện sử dụng theo phiên bản Elasticsearch

Tính năng vector và inference được bổ sung qua nhiều bản phát hành. Cần phân biệt **phiên bản cluster**, **phiên bản tạo index**, **phiên bản field type** và **trạng thái GA/beta**.

### 8.1. Ma trận phiên bản chính

| Tính năng | Mốc phiên bản | Điều kiện cần nhớ |
| --- | --- | --- |
| Sparse embedding inference API | Có từ 8.11 | Endpoint thực hiện task sparse_embedding. |
| Inference endpoint dùng service elasticsearch | Có từ 8.13 | Có thể tự tải/deploy ELSER hoặc E5 built-in model qua inference API. |
| sparse_vector field | Không dùng được trên index được tạo trong dải 8.0–8.10 | Tạo index mới trên phiên bản hỗ trợ (8.11+) rồi reindex nếu index cũ cần field này. |
| semantic_text | Giới thiệu trong 8.15 dưới dạng beta | Kiểm tra trạng thái beta và hướng dẫn migration nếu index được tạo trong các bản beta. |
| semantic_text GA | 8.18 | Từ mốc này field type được công bố GA; representation trong _source đã thay đổi so với beta. |
| semantic_text trên index cũ | Không hỗ trợ index tạo trước 8.11 | Nâng cluster không tự biến index cũ thành index tương thích; tạo index mới và reindex. |

Nếu cần chạy trên nhiều phiên bản, hãy đọc đúng tài liệu API/mapping của phiên bản mục tiêu. Không sao chép mapping hoặc query từ tài liệu 9.x vào cluster 8.x mà chưa xác nhận tham số và endpoint có tồn tại.

### 8.2. Thay đổi default inference endpoint

Khi semantic_text không khai báo inference_id, Elasticsearch có thể chọn default endpoint theo loại deployment và phiên bản. Ví dụ trên Elastic Cloud Hosted:

| Phiên bản/deployment | Default endpoint được tài liệu hiện hành nêu |
| --- | --- |
| 9.0–9.2 | .elser-2-elasticsearch |
| 9.3 | .elser-2-elastic |
| 9.4+ | .jina-embeddings-v5-text-small |
| Serverless | .jina-embeddings-v5-text-small |

Đây là ví dụ cho các loại deployment được tài liệu liệt kê; self-managed, EIS và deployment khác có thể có endpoint mặc định riêng. Không nên suy ra endpoint chỉ từ số version.

Nếu hai index được tạo ở các version khác nhau cùng bỏ trống inference_id, chúng có thể dùng model khác nhau. Điều này có thể dẫn đến:

- Score và thứ hạng không thể so sánh trực tiếp.
- Inference phải chạy nhiều lần ở query time cho từng endpoint.
- Alias, data stream rollover, multi-index search hoặc cross-cluster search trả ranking khó dự đoán.

ELSER và Jina có thể dùng thang score rất khác nhau. Một hệ thống alert dựa trên ngưỡng _score cố định cũng có thể sai sau khi model đổi.

**Thực hành an toàn:** khai báo inference_id rõ ràng cho index mới; giữ model tương thích giữa index-time và search-time; kiểm tra endpoint trước khi upgrade hoặc rollover; lập kế hoạch reindex nếu chuyển model.

### 8.3. Tương thích giữa index-time và search-time

semantic_text hỗ trợ hai endpoint:

- inference_id: endpoint sinh biểu diễn khi index document.
- search_inference_id: endpoint sinh biểu diễn của query khi search.

Nếu không khai báo search_inference_id, inference_id được dùng cho cả hai. Khi dùng hai endpoint riêng, chúng phải tạo vector tương thích: cùng underlying model và không gian biểu diễn phù hợp. Không chọn hai model chỉ vì chúng cùng trả dense vector hoặc cùng task type.

Với inference chạy trên ML node, endpoint riêng cho ingest và search có thể giúp tránh workload indexing chiếm tài nguyên tìm kiếm. Với Elastic Inference Service, tài liệu có thể không yêu cầu tách endpoint theo cách này.

### 8.4. License, quyền và khả năng triển khai model

Việc khai báo mapping semantic_text không nhất thiết bị chặn bởi license, nhưng thao tác inference thường yêu cầu license/subscription phù hợp. Nếu deployment không có quyền dùng Inference API hoặc model không thể deploy, index/reindex/search có thể thất bại.

Trước khi triển khai, xác nhận:

- License/subscription hoặc trial cho inference phù hợp.
- Model có sẵn cho loại deployment và hardware.
- Inference endpoint đã ở trạng thái sẵn sàng.
- Người dùng có quyền gọi API và truy cập endpoint.
- Tài nguyên ML/EIS đủ cho ingest và query throughput.
- Model có hỗ trợ ngôn ngữ và độ dài input của dữ liệu thực tế.

### 8.5. Các giới hạn của semantic_text

Theo tài liệu hiện hành, cần lưu ý:

- Chỉ nhận text; nội dung đa phương thức cần field semantic và endpoint phù hợp.
- Không hỗ trợ làm phần tử bên trong nested field.
- Không hỗ trợ dynamic templates.
- Không hỗ trợ Cross-Cluster Replication (CCR).
- Tự động chunking có thể tạo hidden nested documents; _cat/indices docs.count có thể cao hơn số root documents đã index. Dùng _count để đếm document cấp cao nhất.
- Đổi chunking settings không cập nhật các document cũ cho tới khi reindex.

### 8.6. Các giới hạn của sparse_vector

- Chỉ nhận giá trị dương.
- Không có analyzer, sort hoặc aggregation thông thường.
- Vector không được trả trong _source mặc định; có thể yêu cầu fields hoặc bật lưu vector trong _source.
- Khi rehydrate vector từ internal representation, giá trị có thể giảm độ chính xác; nếu cần giữ nguyên input để audit/round-trip, cân nhắc cấu hình lưu vector trong _source từ lúc tạo index.
- Partial update bằng doc có thể merge token map thay vì thay thế toàn bộ sparse vector. Muốn thay cả vector, dùng script update hoặc index lại document với payload hoàn chỉnh.

## 9. So sánh Sparse Vector và Semantic Text

| Tiêu chí | sparse_vector trực tiếp | semantic_text |
| --- | --- | --- |
| Mức trừu tượng | Thấp; ứng dụng quản lý inference, mapping và pipeline | Cao; Elasticsearch tự tạo vector và chunking |
| Dữ liệu lưu | Feature/token-weight pairs | Văn bản gốc và embedding nội bộ |
| Model | Thường dùng learned sparse model như ELSER | Sparse hoặc dense tùy inference endpoint |
| Indexing | Cần inference processor hoặc ứng dụng tự gọi inference | Ghi văn bản vào field; Elasticsearch gọi inference |
| Query | sparse_vector query | Thường dùng match query; có thể dùng sparse_vector/kNN trong trường hợp phù hợp |
| Chunking | Ứng dụng tự thiết kế hoặc pipeline hỗ trợ | Có chunking tự động và cấu hình |
| Kiểm soát chi tiết | Cao | Đơn giản hơn, có thể tùy chỉnh endpoint và chunking |
| Ngôn ngữ | Phụ thuộc sparse model | Phụ thuộc endpoint; E5 hỗ trợ đa ngôn ngữ |
| Dùng khi | Cần kiểm soát token/vector pipeline hoặc tích hợp hệ thống có sẵn | Cần semantic search văn bản với ít cấu hình thủ công |

Chọn sparse_vector trực tiếp khi hệ thống đã có pipeline tạo token-weight, cần kiểm soát rõ đầu ra inference hoặc phải tương thích với một cấu trúc dữ liệu sparse có sẵn. Chọn semantic_text khi mục tiêu là semantic search trên text và muốn Elasticsearch quản lý phần lớn vòng đời embedding.

## 10. Thực hành REST API: ELSER sparse và multilingual Semantic Text

Bài lab minh họa hai luồng độc lập:

1. Tạo sparse_vector thủ công bằng ELSER inference endpoint và ingest pipeline.
2. Tạo semantic_text dùng multilingual E5 để tìm kiếm nội dung tiếng Việt.

Lab dùng tên index riêng có hậu tố 006. Chạy request HEAD trước; chỉ tạo index nếu tên chưa tồn tại. Nếu tên đã được sử dụng, chọn tên khác và thay nhất quán trong mọi request. Các endpoint/model cần license phù hợp, ML node hoặc EIS tương ứng và tài nguyên đủ để deploy.

### Bước 1 — Kiểm tra môi trường

Xác nhận phiên bản cluster và trạng thái node:

```http
GET /
GET _nodes
```

Kiểm tra cluster có phiên bản hỗ trợ sparse_vector và semantic_text. Với index cũ được tạo trên 8.0–8.10, tạo index mới trên phiên bản tương thích thay vì cố thêm sparse_vector vào index đó. Nếu dùng semantic_text, index phải được tạo từ 8.11 trở lên và field type cần phiên bản cluster 8.15+.

### Bước 2 — Tạo ELSER inference endpoint

Ví dụ cho deployment dùng inference service Elasticsearch và ML node:

```http
PUT _inference/sparse_embedding/lab-elser-006
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".elser_model_2"
  }
}
```

Chờ model deployment hoàn tất trước khi tiếp tục. Nếu deployment dùng Elastic Inference Service, dùng endpoint/service được hỗ trợ cho EIS thay vì copy nguyên cấu hình ML node này.

### Bước 3 — Tạo mapping sparse và ingest pipeline

Kiểm tra index chưa tồn tại:

```http
HEAD /lab_sparse_006
```

Nếu index chưa tồn tại, tạo mapping:

```http
PUT /lab_sparse_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_tokens": {
        "type": "sparse_vector"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

Tạo pipeline:

```http
PUT _ingest/pipeline/lab-elser-pipeline-006
{
  "description": "Create sparse tokens for lab documents",
  "processors": [
    {
      "inference": {
        "model_id": "lab-elser-006",
        "input_output": [
          {
            "input_field": "content",
            "output_field": "content_tokens"
          }
        ]
      }
    }
  ]
}
```

### Bước 4 — Index ba document tiếng Anh

ELSER được Elastic khuyến nghị cho tiếng Anh, vì vậy dữ liệu demo dùng tiếng Anh để kết quả dễ diễn giải:

```http
POST /lab_sparse_006/_doc/1?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Vehicle brake maintenance",
  "content": "Inspect brake pads regularly and replace worn components to keep a vehicle safe.",
  "category": "automotive"
}

POST /lab_sparse_006/_doc/2?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Reducing household electricity use",
  "content": "Improve home energy efficiency by insulating rooms, choosing efficient appliances, and managing air conditioning.",
  "category": "energy"
}

POST /lab_sparse_006/_doc/3?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Healthy sleep habits",
  "content": "A consistent sleep schedule and a quiet dark bedroom can improve sleep quality.",
  "category": "health"
}
```

Pipeline sinh content_tokens trước khi lưu document. Nếu inference timeout hoặc model chưa sẵn sàng, kiểm tra trạng thái endpoint và ingest response.

### Bước 5 — Tìm kiếm sparse theo ý nghĩa

Query dùng cách diễn đạt khác với nội dung đã index:

```http
GET /lab_sparse_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "lab-elser-006",
      "query": "How do I make my car safer when driving?"
    }
  }
}
```

Document về bảo dưỡng phanh có thể được xếp hạng cao dù query không chứa chính xác cụm “brake pads”. Kiểm tra _score và nội dung gốc để hiểu vì sao model đánh giá document liên quan.

### Bước 6 — Tạo multilingual E5 inference endpoint

Với dữ liệu tiếng Việt, dùng multilingual E5:

```http
PUT _inference/text_embedding/lab-e5-006
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".multilingual-e5-small"
  }
}
```

Chờ endpoint sẵn sàng. Nếu deployment không hỗ trợ service elasticsearch hoặc không có ML node phù hợp, chọn inference endpoint multilingual khác mà deployment hỗ trợ.

### Bước 7 — Tạo semantic_text index

Kiểm tra index chưa tồn tại:

```http
HEAD /lab_semantic_text_006
```

Nếu index chưa tồn tại:

```http
PUT /lab_semantic_text_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "lab-e5-006",
        "chunking_settings": {
          "strategy": "sentence"
        }
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

Index này dùng endpoint E5 rõ ràng, tránh phụ thuộc default inference endpoint có thể thay đổi theo version/deployment.

### Bước 8 — Index document tiếng Việt

```http
POST /lab_semantic_text_006/_doc/1?refresh=wait_for
{
  "title": "Tiết kiệm điện khi sử dụng máy lạnh",
  "content": "Để giảm điện năng tiêu thụ, hãy đặt nhiệt độ hợp lý, vệ sinh lưới lọc định kỳ, đóng kín cửa và chọn máy có hiệu suất năng lượng cao.",
  "category": "gia-dung"
}

POST /lab_semantic_text_006/_doc/2?refresh=wait_for
{
  "title": "Bảo dưỡng hệ thống phanh ô tô",
  "content": "Kiểm tra má phanh, đĩa phanh và dầu phanh theo lịch bảo dưỡng. Thay thế linh kiện mòn để bảo đảm an toàn khi vận hành xe.",
  "category": "oto"
}

POST /lab_semantic_text_006/_doc/3?refresh=wait_for
{
  "title": "Cải thiện chất lượng giấc ngủ",
  "content": "Duy trì giờ ngủ ổn định, giảm ánh sáng trong phòng và hạn chế caffeine vào buổi tối để ngủ ngon hơn.",
  "category": "suc-khoe"
}
```

Elasticsearch gọi inference endpoint và tạo embedding khi index. Nếu nội dung dài, semantic_text có thể chia thành nhiều chunk theo chunking settings.

### Bước 9 — Truy vấn semantic_text bằng match

```http
GET /lab_semantic_text_006/_search
{
  "size": 5,
  "query": {
    "match": {
      "content": {
        "query": "Làm thế nào để hóa đơn tiền điện thấp hơn khi dùng điều hòa?"
      }
    }
  }
}
```

Query dùng cách diễn đạt khác với document “Tiết kiệm điện khi sử dụng máy lạnh”. Kiểm tra document trả về và thứ hạng để đánh giá semantic retrieval.

### Bước 10 — Kiểm tra mapping và số document

```http
GET /lab_sparse_006/_mapping
GET /lab_semantic_text_006/_mapping
GET /lab_sparse_006/_count
GET /lab_semantic_text_006/_count
```

Với semantic_text, _cat/indices docs.count có thể cao hơn số document cấp cao nhất vì các chunk được lưu dưới dạng hidden nested documents. Dùng _count để kiểm tra số root documents.

### Bước 11 — Dọn dữ liệu thực hành

Chỉ xóa khi đã xác nhận các index và pipeline đúng là tài nguyên của lab:

```http
DELETE /lab_sparse_006
DELETE /lab_semantic_text_006
DELETE _ingest/pipeline/lab-elser-pipeline-006
```

Sau khi đã xóa index tham chiếu endpoint và xác nhận không có workload nào dùng chung, có thể xóa endpoint lab:

```http
DELETE _inference/sparse_embedding/lab-elser-006
DELETE _inference/text_embedding/lab-e5-006
```

Không xóa endpoint dùng chung của ứng dụng khác, không dùng wildcard và không xóa data directory/Docker volume để dọn bài học.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Mapping sparse_vector bị từ chối trên index cũ | Index được tạo trong dải version 8.0–8.10 | Tạo index mới trên version hỗ trợ rồi reindex document. |
| Không tạo được semantic_text | Cluster hoặc index chưa đáp ứng điều kiện version | Kiểm tra cluster version, index creation version và trạng thái GA/beta. |
| Indexing semantic_text thất bại | Inference endpoint chưa sẵn sàng hoặc license không đủ | Kiểm tra endpoint state, quyền và subscription. |
| Inference trả lỗi model unavailable | Model chưa tải/deploy hoặc thiếu ML resource | Chờ deployment hoàn tất, kiểm tra ML node/EIS và capacity. |
| Query sparse trả 0 kết quả | Query endpoint khác model đã dùng lúc index | Dùng đúng inference_id hoặc endpoint tương thích. |
| Kết quả tiếng Việt kém | Dùng model tối ưu cho tiếng Anh | Đánh giá multilingual model như E5 trên query tiếng Việt thực tế. |
| Semantic score giữa index không so sánh được | Index dùng model hoặc endpoint mặc định khác nhau | Khai báo inference_id rõ ràng, chuẩn hóa model và đánh giá lại ranking. |
| Query chậm khi indexing đồng thời | Inference endpoint dùng chung tài nguyên cho ingest và search | Cân nhắc search_inference_id riêng hoặc tăng capacity; đo lại latency. |
| Văn bản dài không tìm thấy đoạn quan trọng | Chunking không phù hợp hoặc input bị truncate | Kiểm tra is_truncated, chunking settings và reindex khi thay đổi. |
| _source không có sparse vector | Vector bị loại khỏi _source mặc định | Dùng fields để đọc hoặc cấu hình index.mapping.exclude_source_vectors khi tạo index nếu cần giữ nguyên vector. |
| Sparse vector có giá trị âm | Payload không phù hợp field type | Dùng feature weights dương do inference model sinh ra. |
| Partial update làm token cũ còn lại | Sparse vector merge object khi dùng doc update | Dùng script để thay toàn bộ vector hoặc index lại document. |
| _cat/indices báo nhiều document hơn mong đợi | semantic_text tạo hidden nested documents cho chunks | Dùng _count để đếm root documents. |
| Tạo được field nhưng query không hoạt động | Dùng query type hoặc field representation không tương thích | Dùng sparse_vector cho sparse field; match cho semantic_text; kNN cho dense vector theo use case. |

## 12. Checklist triển khai

### Model và ngôn ngữ

1. Model có phù hợp ngôn ngữ và domain của tài liệu không?
2. ELSER hay multilingual E5 đã được so sánh bằng query thực tế chưa?
3. Endpoint index-time và search-time có cùng không gian biểu diễn không?
4. Model có giới hạn input, truncation hoặc chunking nào cần xử lý không?
5. Model có được hỗ trợ trên deployment và subscription đang dùng không?

### Mapping và ingest

1. Index được tạo trên version hỗ trợ field type chưa?
2. Có cần giữ field text gốc để hiển thị, lexical search hoặc highlight không?
3. Với sparse_vector, inference pipeline có output đúng field và đúng model không?
4. Có theo dõi lỗi inference, timeout, retry và is_truncated không?
5. Chunking có phù hợp độ dài tài liệu và cấu trúc đoạn không?
6. Có cần lưu vector gốc trong _source để audit hoặc reindex không?

### Search và relevance

1. Query có dùng đúng loại field và query type không?
2. Có dùng match query cho semantic_text theo khuyến nghị không?
3. Có cần kết hợp lexical search với semantic retrieval không?
4. Có benchmark recall, MRR/NDCG và latency trên query set đại diện không?
5. Có đánh giá score scale trước khi hợp nhất kết quả từ nhiều model không?
6. Token pruning có làm giảm recall hay không?

### Vận hành và nâng cấp

1. inference_id có được khai báo tường minh để tránh default thay đổi không?
2. Có kiểm tra endpoint/model sau upgrade hoặc rollover không?
3. Có kế hoạch reindex khi đổi model hoặc chunking không?
4. Có kiểm tra tương thích CCR, nested field và dynamic templates nếu dùng semantic_text không?
5. Có capacity cho inference đồng thời với ingest và search không?

## 13. Bài tập củng cố

1. **Sparse representation:** tạo một sparse vector giả lập với năm feature và trọng số. Tính điểm trực quan khi query chỉ chia sẻ ba feature với document.
2. **ELSER pipeline:** tạo inference endpoint, sparse_vector mapping và inference ingest pipeline. Xác minh field tokens được sinh khi index.
3. **Model consistency:** index document bằng một endpoint, sau đó thử query bằng endpoint khác. Giải thích vì sao phải giữ model tương thích.
4. **Token pruning:** chạy query có và không có pruning. So sánh số token, latency và ranking trên cùng query set.
5. **Semantic text:** tạo field semantic_text dùng endpoint multilingual E5. Index một số đoạn tiếng Việt và query bằng cách diễn đạt khác.
6. **Chunking:** index tài liệu dài với sentence chunking, sau đó thay đổi chunking settings. Giải thích vì sao cần reindex để áp dụng cấu hình mới.
7. **Version compatibility:** giả lập kế hoạch nâng cấp index được tạo trên 8.10 lên cluster mới. Xác định index nào cần reindex trước khi thêm sparse_vector hoặc semantic_text.
8. **Default endpoint:** so sánh mapping không có inference_id với mapping khai báo endpoint tường minh. Đánh giá rủi ro khi alias trỏ tới index được tạo ở nhiều version.
9. **Hybrid search:** kết hợp lexical match trên title với semantic match trên content. Điều chỉnh boost hoặc thử RRF và ghi lại khác biệt.
10. **Đánh giá ngôn ngữ:** tạo query tiếng Việt có dấu, không dấu, từ viết tắt và mã sản phẩm. So sánh ELSER và multilingual E5 trên cùng tập judgments.

**Tiêu chí hoàn thành:** người học phân biệt được sparse_vector và semantic_text, tự tạo được ELSER sparse pipeline, cấu hình semantic_text với inference endpoint tương thích, chọn query đúng, giải thích được giới hạn version/model/license và xây dựng được kế hoạch đánh giá relevance trước khi triển khai.

## 14. Tài liệu tham khảo chính thức

- [Elastic — Sparse vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/sparse-vector)
- [Elastic — Sparse vector query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-sparse-vector-query)
- [Elastic — Semantic text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text)
- [Elastic — Semantic text field reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-reference)
- [Elastic — Set up and configure semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-setup-configuration)
- [Elastic — Search and retrieve semantic_text fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-search-retrieval)
- [Elastic — Create an Elasticsearch inference endpoint](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-put-elasticsearch)
- [Elastic — Create an ELSER inference endpoint](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-put-elser)
- [Elastic — ELSER model](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-elser)
- [Elastic — E5 model](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-e5)
- [Elastic — Elasticsearch 8.18 release notes](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/release-notes-8.18.0.html)

Các giới hạn và default endpoint có thể thay đổi theo version và loại deployment. Hãy xác nhận tài liệu đúng phiên bản cluster, dùng inference_id rõ ràng, kiểm tra license/model availability và benchmark trên dữ liệu thực tế trước khi đưa semantic search vào production.
