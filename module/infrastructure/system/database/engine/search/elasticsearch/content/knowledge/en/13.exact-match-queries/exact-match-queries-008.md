# Fuzzy query, khoảng cách chỉnh sửa và giới hạn ứng viên trong Elasticsearch

## 1. Bài toán: người dùng gõ sai nhưng vẫn muốn tìm thấy dữ liệu

Trong chương **Truy vấn chính xác** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta tìm hiểu cách Elasticsearch xử lý những truy vấn gần đúng bằng **fuzzy query**. Module học cách lập chỉ mục và tìm kiếm toàn văn trên document, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và tích hợp Java hoặc Spring Data Elasticsearch. Fuzzy matching nằm ở ranh giới giữa truy vấn theo term và trải nghiệm tìm kiếm chịu lỗi gõ sai.

Ví dụ catalog có sản phẩm tên **Quick brown fox**. Người dùng nhập nhầm thành **quikc** vì đảo vị trí hai ký tự cuối. Truy vấn exact thông thường không tìm thấy term này, dù người dùng gần như chắc chắn muốn tìm **quick**.

Fuzzy query cho phép tìm các term có khoảng cách chỉnh sửa nằm trong giới hạn cho phép. Nhưng nếu cho phép quá nhiều chỉnh sửa hoặc mở rộng quá nhiều ứng viên, truy vấn có thể tốn CPU và trả về những kết quả không liên quan. Vì vậy cần hiểu ba vấn đề:

1. **Edit distance** đo mức độ khác nhau giữa hai term như thế nào?
2. **Fuzziness** quyết định số lần sửa tối đa được chấp nhận ra sao?
3. **Candidate expansion** được giới hạn bằng các tham số prefix, expansion count và rewrite như thế nào?

Sau bài học, bạn có thể chọn giữa fuzzy query và match có fuzziness, đọc các tham số chính, kiểm soát số ứng viên và kiểm tra tác động đến relevance cũng như hiệu năng.

## 2. Fuzzy matching hoạt động trên term đã được lập chỉ mục

Elasticsearch không so sánh chuỗi truy vấn với toàn bộ _source theo kiểu tìm chuỗi con. Fuzzy query tạo ra một tập các biến thể của term đầu vào trong giới hạn edit distance, sau đó tìm những term tương ứng trong inverted index.

Ví dụ:

```text
Term trong index:  quick
Term người dùng:   quikc

Biến đổi:
  quick -> quikc
          ^   ^
          hai ký tự liền kề đổi chỗ

Nếu transpositions=true:
  một phép chuyển vị liền kề được tính là một edit
```

Mô hình khái niệm:

```mermaid
flowchart TD
    A["Term truy vấn: quikc"] --> B["Tính giới hạn fuzziness"]
    B --> C["Sinh/duyệt các term ứng viên trong term dictionary"]
    C --> D["Giữ ứng viên trong edit distance cho phép"]
    D --> E["Giới hạn bằng max_expansions và prefix_length"]
    E --> F["Rewrite thành dạng truy vấn có thể thực thi"]
    F --> G["Tìm document chứa các term phù hợp"]
```

**Fuzzy matching là tìm term gần giống trong term dictionary**, không phải phép sửa chính tả trên nội dung _source. Elasticsearch không tự thay chuỗi người dùng nhập, không sửa document và không đảm bảo kết quả gần nhất sẽ đứng đầu.

## 3. Edit distance: chèn, xóa, thay thế và chuyển vị

Edit distance là số thao tác ký tự tối thiểu cần để biến một term thành term khác. Elasticsearch mô tả fuzziness theo **Levenshtein edit distance**, với tùy chọn cho phép chuyển vị hai ký tự liền kề.

| Loại thao tác | Ý nghĩa | Ví dụ | Số edit |
|---|---|---|---:|
| **Substitution** | Thay một ký tự bằng ký tự khác. | cat → bat | 1 |
| **Insertion** | Chèn thêm một ký tự. | cat → cart | 1 |
| **Deletion** | Xóa một ký tự. | black → lack | 1 |
| **Transposition** | Đổi chỗ hai ký tự liền kề khi transpositions=true. | act → cat | 1 |

Nếu tắt transposition, việc đổi chỗ hai ký tự liền kề được tính như hai phép thay thế trong ví dụ đơn giản này. Tham số transpositions mặc định là true.

### 3.1. Ví dụ khoảng cách

| Term gốc | Term nhập | Thao tác | Khoảng cách khi cho phép transposition |
|---|---|---|---:|
| quick | quikc | Đổi k và c ở cuối term | 1 |
| book | boook | Chèn một o | 1 |
| phone | fone | Thay p bằng f và xóa h | 2 |
| cat | cut | Thay a bằng u | 1 |
| search | searhc | Chuyển vị c và h | 1 |

Khoảng cách không đo độ gần về nghĩa. car và bus có thể gần nhau về ngữ cảnh giao thông nhưng edit distance lớn; cat và bat chỉ khác một ký tự nhưng nghĩa khác nhau. Fuzzy query giải quyết lỗi chính tả ở cấp term, không phải tìm kiếm đồng nghĩa.

### 3.2. Vì sao chỉ cho phép tối đa hai edit?

Fuzzy query của Elasticsearch giới hạn fuzziness ở mức tối đa **2**. Nếu cho phép nhiều thay đổi hơn, số biến thể có thể tăng nhanh và độ chính xác giảm mạnh. Với term ngắn, một ký tự khác biệt đã có thể làm thay đổi phần lớn chuỗi; vì vậy không nên áp dụng cùng một ngưỡng cho mọi độ dài term.

## 4. Fuzziness: chọn số edit được phép

Tham số fuzziness xác định khoảng cách chỉnh sửa tối đa:

| Giá trị | Ý nghĩa |
|---|---|
| 0 | Khớp chính xác, không cho phép edit. |
| 1 | Cho phép tối đa một edit. |
| 2 | Cho phép tối đa hai edit. |
| AUTO | Tự chọn ngưỡng theo độ dài term. |

Trong phần lớn tình huống tìm kiếm tự do, AUTO là điểm khởi đầu hợp lý vì term ngắn được xử lý nghiêm ngặt hơn term dài.

### 4.1. Ngưỡng mặc định của AUTO

AUTO mặc định tương đương AUTO:3,6:

| Độ dài term | Fuzziness | Ý nghĩa |
|---:|---:|---|
| 0–2 ký tự | 0 | Phải khớp chính xác. |
| 3–5 ký tự | 1 | Cho phép một edit. |
| Trên 5 ký tự | 2 | Cho phép tối đa hai edit. |

Ví dụ:

| Term | Độ dài | AUTO cho phép |
|---|---:|---:|
| id | 2 | 0 edit |
| cat | 3 | 1 edit |
| quick | 5 | 1 edit |
| search | 6 | 2 edit |
| elasticsearch | 13 | 2 edit |

AUTO:[low],[high] cho phép điều chỉnh các ngưỡng theo độ dài term. Hãy thử nghiệm trên bộ truy vấn thực tế trước khi thay đổi ngưỡng mặc định; tăng fuzziness không đồng nghĩa tăng chất lượng tìm kiếm.

### 4.2. Vì sao term ngắn cần nghiêm ngặt?

Giả sử người dùng nhập id, ip, db hoặc mã gồm hai ký tự. Nếu cho phép một edit, rất nhiều term không liên quan có thể trở thành ứng viên. AUTO giữ các term ngắn ở mức exact match để tránh mở rộng quá rộng.

Với mã nghiệp vụ ngắn, identifier hoặc SKU, thường nên ưu tiên keyword và exact query. Chỉ bật fuzzy khi đã xác định rõ cách người dùng thường nhập sai và có bộ kiểm thử cho các trường hợp đó.

## 5. Fuzzy query và match có fuzziness khác nhau

Đây là khác biệt quan trọng nhất khi thiết kế Query DSL.

| Tiêu chí | Fuzzy query | Match với fuzziness |
|---|---|---|
| Loại query | Term-level query. | Full-text query. |
| Phân tích chuỗi truy vấn | Không chạy analyzer toàn văn như match. | Phân tích chuỗi theo analyzer của field hoặc analyzer được chỉ định. |
| Phạm vi fuzzy | Một term được cung cấp trong value. | Fuzzy matching được áp dụng cho từng term sau khi phân tích query. |
| Phù hợp | Một term đã chuẩn hóa, field keyword hoặc term cụ thể. | Tên, tiêu đề, mô tả có nhiều từ. |
| Kiểm soát logic nhiều từ | Không tự phân tích câu thành các term. | Có operator, minimum_should_match và các tùy chọn full-text khác. |

### 5.1. Fuzzy query: một term cụ thể

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1
      }
    }
  }
}
```

Giá trị quikc được dùng như term để tìm biến thể gần giống. Nếu field title là text và analyzer lúc index đã chuyển term thành chữ thường, hãy gửi giá trị phù hợp với term được lưu, ví dụ quikc. Fuzzy query không tự chạy toàn bộ pipeline analyzer để tách câu và chuyển chữ hoa/thường như match.

Vì thế, fuzzy query thích hợp khi bạn biết rõ term cần so sánh. Không nên gửi một câu nhiều từ vào value rồi mong Elasticsearch tự tách và fuzzy từng từ.

### 5.2. Match query: phân tích câu trước khi fuzzy

Ví dụ:

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": {
        "query": "QUikc fox",
        "fuzziness": "AUTO",
        "operator": "and"
      }
    }
  }
}
```

Với analyzer standard thông thường, chuỗi truy vấn được phân tích thành các term tương ứng, thường là quikc và fox, sau đó fuzzy matching được tạo cho từng term phù hợp. operator: and yêu cầu các term sau phân tích đều phải thỏa điều kiện.

Điều này phù hợp với tiêu đề hoặc mô tả có nhiều từ. Tuy nhiên, fuzziness không biến cả câu thành một phép đo edit distance duy nhất. Nó hoạt động trên **các term riêng lẻ** được analyzer tạo ra.

### 5.3. Tránh nhầm với exact match

Với field text dùng analyzer lowercase:

```http
GET /products/_search
{
  "query": {
    "term": {
      "title": "QUICK"
    }
  }
}
```

Truy vấn term không thực hiện phân tích toàn văn như match. Nếu inverted index lưu term quick, truy vấn QUICK có thể không khớp. Dùng match nếu muốn analyzer xử lý chữ hoa/thường; dùng term khi đã biết chính xác term cần tra.

## 6. Các tham số kiểm soát fuzzy expansion

Một fuzzy query có các tham số quan trọng sau:

| Tham số | Mặc định | Vai trò |
|---|---:|---|
| value | Bắt buộc | Term muốn tìm. |
| fuzziness | Tùy cấu hình query | Khoảng cách edit tối đa. |
| max_expansions | 50 | Số biến thể term tối đa được tạo/giữ cho expansion. |
| prefix_length | 0 | Số ký tự đầu phải giữ nguyên. |
| transpositions | true | Cho phép đổi chỗ hai ký tự liền kề tính là một edit. |
| rewrite | constant_score_blended | Cách chuyển multi-term fuzzy query thành dạng thực thi. |

### 6.1. Prefix length: giữ nguyên phần đầu

prefix_length xác định số ký tự đầu của term phải giống nhau. Ví dụ:

```json
{
  "value": "quikc",
  "fuzziness": 1,
  "prefix_length": 1
}
```

Với prefix_length: 1, ký tự đầu q phải giữ nguyên; các phép sửa chỉ được áp dụng sau phần prefix này.

| Giá trị | Hệ quả |
|---:|---|
| 0 | Không cố định ký tự đầu; có thể tìm cả lỗi ở đầu term nhưng phạm vi ứng viên rộng hơn. |
| 1 | Ký tự đầu phải trùng; giảm một phần ứng viên. |
| 2 | Hai ký tự đầu phải trùng; giảm thêm ứng viên nhưng bỏ qua lỗi ở hai ký tự đầu. |

Tăng prefix_length thường giúp giảm công việc expansion, nhưng có thể làm mất kết quả nếu người dùng gõ sai ngay phần đầu. Không có giá trị tối ưu cho mọi ngôn ngữ và mọi loại dữ liệu.

### 6.2. Max expansions: giới hạn số ứng viên

max_expansions giới hạn số term biến thể được xét. Mặc định là 50. Giá trị cao cho phép nhiều term tương tự hơn, nhưng cũng có thể làm truy vấn chậm, nhất là khi prefix_length bằng 0.

Ví dụ:

```json
{
  "value": "quikc",
  "fuzziness": "AUTO",
  "max_expansions": 25,
  "prefix_length": 1
}
```

Hãy hiểu max_expansions là giới hạn **term ứng viên**, không phải số document kết quả. Một term có thể xuất hiện trong rất nhiều document; ngược lại, nhiều term ứng viên có thể cùng dẫn đến một tập document.

Nếu giới hạn quá thấp, một số term hợp lệ trong edit distance có thể không được xét. Nếu quá cao, chi phí rewrite và thực thi tăng. Nên đo lường bằng tập dữ liệu và truy vấn đại diện.

### 6.3. Transpositions: xử lý lỗi đảo hai ký tự

Mặc định transpositions là true, nên đổi chỗ hai ký tự liền kề được tính như một edit:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": true
      }
    }
  }
}
```

So sánh với:

```http
GET /products/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": false
      }
    }
  }
}
```

Trong ví dụ quikc so với quick, bật transposition cho phép một lần đổi vị trí ký tự liền kề. Khi tắt, phép chuyển vị không còn được tính là một edit duy nhất; fuzziness bằng 1 có thể không đủ để khớp.

### 6.4. Rewrite: chuyển query để thực thi

Fuzzy là một dạng multi-term query. Lucene không thực thi trực tiếp cấu trúc fuzzy ở dạng ban đầu; Elasticsearch phải **rewrite** thành dạng đơn giản hơn như boolean query hoặc bit set.

rewrite ảnh hưởng:

- Cách tính relevance score cho document khớp.
- Cách query được chuyển đổi để thực thi.
- Các term nào được đưa vào boolean query nếu dùng cách rewrite dựa trên top terms.

Giá trị mặc định của fuzzy query là constant_score_blended. Các lựa chọn khác có thể bao gồm constant_score, constant_score_boolean, scoring_boolean, top_terms_blended_freqs_N, top_terms_boost_N và top_terms_N.

Đây là tham số dành cho người dùng có kinh nghiệm. Thay đổi rewrite có thể ảnh hưởng hiệu năng và relevance; hãy giữ mặc định cho tới khi có bằng chứng đo lường cho thấy cần thay đổi.

## 7. Fuzzy query không xếp hạng theo khoảng cách chỉnh sửa đơn thuần

Một hiểu lầm thường gặp là document có term cách query một edit sẽ luôn đứng trên document cách hai edit. Điều đó **không được bảo đảm**.

Với rewrite mặc định constant_score_blended, các document khớp được gán score theo boost của query. Vì vậy fuzzy query mặc định không phải bảng xếp hạng “term nào gần chính tả nhất thì đứng đầu”.

Trong match có fuzziness, rewrite mặc định khác: top_terms_blended_freqs_N, trong đó N được lấy từ max_expansions. Score chịu ảnh hưởng bởi cơ chế blended term frequencies và similarity. Dù vậy, _score vẫn không đơn giản bằng nghịch đảo edit distance.

Nếu sản phẩm cần hiển thị gợi ý chính tả theo thứ tự gần nhất, hãy đánh giá **Suggesters** hoặc một pipeline ranking riêng. Không suy luận thứ tự chính tả từ _score của fuzzy query.

## 8. Thực hành: tạo index và dữ liệu kiểm thử

Các bước dưới đây chạy trong **Kibana Dev Tools Console**. Dùng index lab riêng lab-fuzzy-search-008; cần cluster hoạt động và quyền tạo index, ghi document, tìm kiếm. Một primary shard và không replica chỉ giúp bài lab đơn giản trên cluster một data node, không phải cấu hình production.

### 8.1. Tạo mapping

```http
PUT /lab-fuzzy-search-008
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" }
    }
  }
}
```

Field title và description là text, phù hợp với full-text analyzer và match query. Field sku, product_id, category là keyword, phù hợp với exact match và aggregation. Lab không khai báo custom analyzer để người học quan sát hành vi mặc định.

Nếu index lab đã tồn tại, kiểm tra trước hoặc chọn tên khác; không xóa index khi chưa xác minh dữ liệu.

### 8.2. Ghi các document mẫu

```http
PUT /lab-fuzzy-search-008/_doc/p001?refresh=wait_for
{
  "product_id": "p001",
  "title": "Quick brown fox",
  "description": "A quick animal jumps over a fence",
  "sku": "FOX-1001",
  "category": "books"
}

PUT /lab-fuzzy-search-008/_doc/p002?refresh=wait_for
{
  "product_id": "p002",
  "title": "Quiet forest",
  "description": "A calm place for outdoor reading",
  "sku": "FOREST-1002",
  "category": "outdoor"
}

PUT /lab-fuzzy-search-008/_doc/p003?refresh=wait_for
{
  "product_id": "p003",
  "title": "Quack stories",
  "description": "Stories about ducks and birds",
  "sku": "DUCK-1003",
  "category": "books"
}

PUT /lab-fuzzy-search-008/_doc/p004?refresh=wait_for
{
  "product_id": "p004",
  "title": "Quick fox guide",
  "description": "A guide to fox behavior",
  "sku": "FOX-1004",
  "category": "books"
}
```

refresh=wait_for giúp các request search trong lab nhìn thấy document vừa ghi. Không cần dùng tham số này cho mọi thao tác ghi ở hệ thống ingest có tải cao.

## 9. Chạy fuzzy query và so sánh kết quả

### 9.1. Tìm term bị đảo ký tự

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": true
      }
    }
  }
}
```

Term quick trong inverted index khác quikc bởi một chuyển vị ký tự liền kề. Với các tham số trên, document p001 và p004 có thể khớp vì title chứa term quick.

### 9.2. Tắt transposition

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1,
        "prefix_length": 1,
        "max_expansions": 25,
        "transpositions": false
      }
    }
  }
}
```

Khi tắt transposition, term quick không còn cách quikc một edit theo cấu hình này. So sánh tập hit giữa hai request để hiểu vai trò của transpositions.

### 9.3. So sánh exact term và fuzzy

```http
GET /lab-fuzzy-search-008/_search
{
  "query": {
    "term": {
      "title": "quikc"
    }
  }
}

GET /lab-fuzzy-search-008/_search
{
  "query": {
    "fuzzy": {
      "title": {
        "value": "quikc",
        "fuzziness": 1
      }
    }
  }
}
```

Truy vấn term tìm đúng term quikc, thường không có hit trong dữ liệu mẫu. Fuzzy query tìm các term gần giống như quick. Điều này không có nghĩa fuzzy tự phân tích câu hoặc tự chuyển chữ hoa/thường.

## 10. Dùng match với fuzziness cho tiêu đề nhiều từ

Với dữ liệu văn bản, match thường là lựa chọn dễ kiểm soát hơn vì analyzer phân tích chuỗi truy vấn trước:

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title"],
  "query": {
    "match": {
      "title": {
        "query": "QUikc fox",
        "fuzziness": "AUTO",
        "operator": "and",
        "prefix_length": 1,
        "max_expansions": 25,
        "fuzzy_transpositions": true
      }
    }
  }
}
```

Analyzer standard thông thường chuẩn hóa chữ hoa/thường và tách chuỗi thành term. Fuzzy matching được tạo cho các term phù hợp sau phân tích. Với operator: and, cả quikc và fox phải tìm được term tương ứng trong document.

Thử thay operator: and bằng or để quan sát sự khác biệt. or có thể tăng recall nhưng trả thêm document chỉ khớp một phần truy vấn. Nếu cần kiểm soát số term bắt buộc, hãy tìm hiểu minimum_should_match.

### 10.1. Fuzzy trên nhiều field bằng multi_match

```http
GET /lab-fuzzy-search-008/_search
{
  "_source": ["product_id", "title", "description"],
  "query": {
    "multi_match": {
      "query": "quikc fox",
      "type": "best_fields",
      "fields": ["title^3", "description"],
      "fuzziness": "AUTO",
      "prefix_length": 1,
      "max_expansions": 25
    }
  }
}
```

title^3 tăng trọng số của field tiêu đề so với mô tả. best_fields tìm theo từng field và ưu tiên điểm của field phù hợp nhất. Fuzzy matching có thể giúp chịu lỗi gõ ở các term của truy vấn.

### 10.2. Những kiểu multi_match không hỗ trợ fuzziness

Không phải kiểu multi_match nào cũng nhận fuzziness:

| type | Fuzziness |
|---|---|
| best_fields | Hỗ trợ. |
| most_fields | Hỗ trợ. |
| phrase | Không hỗ trợ. |
| phrase_prefix | Không hỗ trợ. |
| cross_fields | Không hỗ trợ. |
| bool_prefix | Fuzzy có thể áp dụng cho các term tạo term query, nhưng không tác động lên prefix query của term cuối. |

Nếu yêu cầu nghiệp vụ là cụm từ chính xác hoặc prefix autocomplete, cần chọn query phù hợp thay vì cố bật fuzziness cho mọi kiểu.

## 11. Giới hạn hiệu năng và search.allow_expensive_queries

Fuzzy query phải tìm các term gần giống trong term dictionary, sinh hoặc duyệt các expansion, rồi rewrite query để thực thi. Chi phí phụ thuộc:

- Độ dài term và số edit được phép.
- prefix_length giữ nguyên bao nhiêu ký tự đầu.
- max_expansions cho phép bao nhiêu term ứng viên.
- Số term trong câu query khi dùng match hoặc multi_match.
- Kích thước term dictionary, số shard và cấu trúc dữ liệu.
- Rewrite method và các query khác được kết hợp.

**Không nên đặt max_expansions cao cùng prefix_length: 0 một cách tùy tiện.** Tài liệu Elastic cảnh báo cấu hình đó có thể làm hiệu năng kém do phải xem xét nhiều biến thể.

### 11.1. Khi cluster tắt expensive queries

Nếu cluster đặt:

```yaml
search.allow_expensive_queries: false
```

Fuzzy query sẽ không được thực thi. Match query có fuzziness cũng trả lỗi khi fuzzy matching cần chạy; trường hợp lenient: true có thể khiến field đó không khớp document thay vì ném lỗi theo cách thông thường.

Đây là kiểm soát cấp cluster nhằm hạn chế các query có chi phí cao. Không nên tự bật setting trên production chỉ để làm một request fuzzy chạy được. Hãy xem lại nhu cầu, giới hạn ứng viên, prefix, query design và chính sách vận hành.

### 11.2. Chiến lược giảm số ứng viên

| Cách làm | Lợi ích | Đánh đổi |
|---|---|---|
| Dùng AUTO | Giữ term ngắn nghiêm ngặt hơn. | Term dài vẫn có thể cho phép hai edit. |
| Tăng prefix_length | Giảm số term có prefix không phù hợp. | Lỗi ở đầu từ có thể không được tìm thấy. |
| Giảm max_expansions | Giới hạn số term expansion. | Có thể bỏ lỡ term hợp lệ. |
| Giới hạn field bằng multi_match.fields | Tránh fuzzy trên mọi field. | Cần chọn field đúng theo nghiệp vụ. |
| Giảm số token truy vấn | Giảm số fuzzy query con được tạo. | Cần UX hoặc logic xử lý query phù hợp. |
| Dùng exact match trước, fuzzy fallback sau | Truy vấn phổ biến có thể dùng đường đi rẻ hơn. | Cần thiết kế hai giai đoạn và xử lý kết quả. |

### 11.3. Dùng filter để thu hẹp tập document

Có thể kết hợp fuzzy với điều kiện filter nghiệp vụ:

```http
GET /lab-fuzzy-search-008/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "quikc",
              "fuzziness": "AUTO",
              "prefix_length": 1,
              "max_expansions": 25
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "books"
          }
        }
      ]
    }
  }
}
```

Filter giúp giới hạn document theo điều kiện cấu trúc như category, tenant hoặc trạng thái. Nó không làm thay đổi edit distance của fuzzy query, nhưng có thể giúp kết quả phù hợp hơn với phạm vi nghiệp vụ.

## 12. Analyzer, normalization và fuzzy matching

Fuzzy matching so sánh term trong inverted index. Do đó cần hiểu analyzer đã biến đổi chuỗi như thế nào:

```text
_source.title: "QUICK Brown Fox"
        |
        v
standard analyzer
        |
        +--> quick
        +--> brown
        +--> fox
```

Với match query, analyzer cũng xử lý chuỗi truy vấn trước khi fuzzy matching. Với fuzzy query trực tiếp, không có bước phân tích toàn văn tương tự; giá trị phải tương thích với term đã được index.

### 12.1. Case và dấu

Nếu analyzer lowercase, term được index có thể là quick, không phải QUICK. Một fuzzy query trực tiếp gửi QUICK có thể không khớp term quick vì query không chạy lowercase analyzer. Match query sẽ phân tích input theo analyzer tương ứng.

Tương tự, fuzzy không tự hiểu hai từ khác dấu là tương đương. Nếu analyzer dùng asciifolding hoặc ICU folding, term trong index có thể đã được chuẩn hóa. Hãy kiểm tra _analyze trước khi điều chỉnh fuzziness.

### 12.2. Stop words và synonym

Fuzziness trong match không được áp dụng cho các term có synonym hoặc các trường hợp analyzer tạo nhiều token tại cùng một position. Những trường hợp đó được xử lý bằng synonym query chuyên biệt và không hỗ trợ fuzzy expansion theo cùng cách.

Nếu pipeline có synonym, hãy kiểm tra analyzer và Query DSL bằng những ví dụ nhỏ. Đừng giả định tất cả token được sinh ra đều nhận cùng hành vi fuzzy.

### 12.3. Không dùng fuzzy để thay thế stemming

Fuzzy xử lý lỗi ký tự, ví dụ runing gần running. Stemming xử lý quan hệ hình thái như running, runs, ran theo thuật toán/ngôn ngữ. Hai vấn đề khác nhau:

| Nhu cầu | Công cụ thường phù hợp |
|---|---|
| Sai một ký tự khi nhập | Fuzzy query. |
| Thiếu dấu hoặc khác dạng Unicode | Analyzer/normalizer phù hợp. |
| Khác dạng biến đổi của một từ | Stemming hoặc lemmatization theo ngôn ngữ. |
| Từ đồng nghĩa | Synonym filter/query. |
| Tìm theo nghĩa gần nhau | Semantic/vector search. |
| Tìm prefix khi đang nhập | Prefix, edge n-gram hoặc search-as-you-type. |

## 13. Fuzzy không phải autocomplete, wildcard hay semantic search

| Cơ chế | Câu hỏi nó giải quyết | Ví dụ |
|---|---|---|
| Exact term | Có đúng term này không? | quick |
| Fuzzy | Có term nào sai một/vài ký tự nhưng vẫn gần giống không? | quikc → quick |
| Prefix | Có term nào bắt đầu bằng chuỗi nhập không? | qui → quick |
| Wildcard | Có term nào khớp mẫu ký tự không? | qu*ck |
| Phrase | Các term có xuất hiện đúng thứ tự/gần nhau không? | quick brown |
| Semantic/vector | Nội dung có gần về ý nghĩa không? | fox tìm nội dung về động vật tương tự |

Không dùng fuzzy để tìm chuỗi con tùy ý hoặc để thay thế autocomplete. Nếu người dùng mới gõ vài ký tự đầu, prefix hoặc search-as-you-type thường phù hợp hơn. Nếu họ nhập từ sai chính tả, fuzzy có thể phù hợp.

## 14. Đọc relevance và kiểm tra truy vấn

Để kiểm tra vì sao document khớp, có thể thêm explain: true vào Search API:

```http
GET /lab-fuzzy-search-008/_search
{
  "explain": true,
  "query": {
    "match": {
      "title": {
        "query": "quikc",
        "fuzziness": "AUTO"
      }
    }
  }
}
```

Response có thể chứa explanation dài cho từng hit. Dùng nó để hiểu các term/query con và score, nhưng không nên bật explain cho mọi truy vấn production vì phần giải thích làm tăng chi phí và kích thước response.

Một số nguyên tắc:

- Fuzzy query không xếp hạng trực tiếp theo edit distance.
- Match fuzzy có scoring dựa trên các term được rewrite và similarity.
- Boost field có thể làm title quan trọng hơn description.
- Filter giới hạn ngữ cảnh nhưng không thay thế analyzer.
- Tập hit và thứ tự cần được đánh giá bằng truy vấn thực tế, không chỉ bằng một ví dụ typo.

## 15. Mô hình triển khai: exact-first, fuzzy fallback

Một trải nghiệm tìm kiếm có thể thực hiện hai bước:

1. Chạy exact/full-text query thông thường trước.
2. Nếu kết quả quá ít, chạy fuzzy query với AUTO, prefix_length và max_expansions giới hạn.

Luồng khái niệm:

```mermaid
flowchart TD
    A["Người dùng gửi query"] --> B["Chuẩn hóa và phân tích query"]
    B --> C["Exact / match search"]
    C --> D{"Đủ kết quả?"}
    D -->|Có| E["Trả kết quả"]
    D -->|Không| F["Fuzzy fallback có giới hạn"]
    F --> G["Gộp và loại trùng kết quả"]
    G --> H["Xếp hạng / trả kết quả"]
```

Ưu điểm là phần lớn truy vấn viết đúng không cần trả chi phí fuzzy expansion. Nhưng cần quy định rõ:

- Ngưỡng nào được xem là “đủ kết quả”.
- Fuzzy fallback có dùng cùng filter/tenant/permission không.
- Kết quả exact có được ưu tiên hơn fuzzy không.
- Có loại trùng document giữa hai lượt không.
- Có giới hạn thời gian và số kết quả hay không.

Đây là chiến lược ứng dụng, không phải hành vi tự động của Elasticsearch.

## 16. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Fuzzy query không tìm thấy term dù chỉ sai một ký tự | Fuzziness thấp, prefix không trùng hoặc term query không đúng dạng đã index. | Kiểm tra analyzer/mapping, prefix_length, transpositions. |
| quikc không khớp quick với fuzziness 1 | transpositions bị tắt hoặc prefix constraint không phù hợp. | Bật transpositions: true và kiểm tra prefix. |
| Từ ngắn trả quá nhiều kết quả | Fuzziness cố định quá rộng. | Dùng AUTO hoặc exact match cho term ngắn. |
| Fuzzy query chậm | max_expansions cao, prefix_length thấp, nhiều term hoặc nhiều field. | Giảm ứng viên, giới hạn field và đo hiệu năng. |
| Fuzzy query bị từ chối | search.allow_expensive_queries đang tắt. | Kiểm tra policy cluster và thiết kế query thay thế. |
| Fuzzy trực tiếp không khớp chữ hoa | Giá trị không cùng dạng term đã index; term-level query không chạy full analyzer. | Dùng match fuzziness hoặc gửi term đã chuẩn hóa. |
| Fuzzy không tìm được từ đồng nghĩa | Edit distance không đo quan hệ ngữ nghĩa. | Dùng synonym hoặc semantic search. |
| multi_match báo tham số fuzziness không hợp lệ | Chọn phrase, phrase_prefix hoặc cross_fields. | Chọn kiểu query hỗ trợ hoặc thiết kế truy vấn khác. |
| Kết quả không đứng theo độ gần chính tả | Rewrite mặc định không xếp hạng đơn thuần theo edit distance. | Dùng suggest/ranking riêng nếu cần. |
| max_expansions thấp làm mất kết quả mong muốn | Số term ứng viên bị giới hạn. | Đo lường và tăng có kiểm soát; cân nhắc prefix. |

## 17. Bài tập thực hành

Thực hiện trên lab-fuzzy-search-008:

**Bài 1 — Đếm edit.** Tính số edit để biến quick thành quikc khi cho phép transposition.

*Đáp án:* một phép chuyển vị hai ký tự liền kề.

**Bài 2 — AUTO.** Term dài 2, 4 và 8 ký tự được AUTO mặc định cho phép bao nhiêu edit?

*Đáp án:* lần lượt 0, 1 và 2 edit.

**Bài 3 — Prefix.** Nếu prefix_length: 2, người dùng nhập sai ký tự đầu tiên có thể được fuzzy tìm thấy không?

*Đáp án:* không nếu phần prefix bắt buộc phải giữ nguyên; fuzzy expansion chỉ sửa phần sau prefix.

**Bài 4 — Expansion.** Vì sao max_expansions: 500 cùng prefix_length: 0 có thể làm truy vấn tốn kém?

*Đáp án:* số term biến thể được xét có thể lớn, làm tăng chi phí expansion và rewrite.

**Bài 5 — Fuzzy vs match.** Gửi fuzzy với value: QUikc trên field đã lowercase và so sánh với match có fuzziness. Vì sao kết quả khác?

*Đáp án:* match phân tích query bằng analyzer; fuzzy là term-level query, không chạy toàn bộ analyzer.

**Bài 6 — Multi-match.** Thử best_fields và phrase với fuzziness. Kiểu nào hỗ trợ?

*Đáp án:* best_fields hỗ trợ; phrase không hỗ trợ fuzziness.

**Bài 7 — Expensive query.** Nếu search.allow_expensive_queries là false, điều gì xảy ra?

*Đáp án:* fuzzy query không được thực thi; match có fuzziness cũng báo lỗi trong trường hợp thông thường.

**Bài 8 — Đánh giá chất lượng.** Tạo danh sách 20 lỗi gõ thực tế và ghi lại recall, false positives, latency với các cấu hình AUTO, prefix_length 0/1 và max_expansions 25/50.

*Đáp án:* không có một cấu hình tối ưu chung. Chọn cấu hình theo chất lượng và hiệu năng đo được trên dữ liệu thực.

## 18. Tài liệu tham khảo

- [Elastic — Fuzzy query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-fuzzy-query): edit distance, expansion, max_expansions, prefix_length, transpositions, rewrite.
- [Elastic — Fuzziness](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options#fuzziness): giá trị 0, 1, 2, AUTO và các ngưỡng theo độ dài term.
- [Elastic — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query): analyzer, fuzziness theo từng term, rewrite và giới hạn khi có synonym.
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query): kiểu best_fields, most_fields, phrase, cross_fields, bool_prefix và khả năng hỗ trợ fuzziness.
- [Elastic — Rewrite parameter](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-term-rewrite): các phương thức rewrite và tác động đến score/hiệu năng.

**Ghi nhớ:** fuzzy query tìm những term gần giống theo số phép chỉnh sửa ký tự. Hãy chọn fuzziness phù hợp với độ dài term, giới hạn ứng viên bằng prefix_length và max_expansions, hiểu tác động của transpositions và rewrite, đồng thời phân biệt term-level fuzzy với full-text match có fuzziness. Fuzzy matching chỉ nên được bật khi chất lượng kết quả và chi phí truy vấn đã được kiểm thử trên dữ liệu thật.
