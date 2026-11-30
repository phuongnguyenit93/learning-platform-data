# Lựa chọn analyzer hoặc plugin tiếng Việt theo phiên bản và giấy phép

**Chương:** Ngôn ngữ tìm kiếm  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Mục tiêu:** Lựa chọn giải pháp phân tích tiếng Việt phù hợp cho Elasticsearch dựa trên chất lượng tách từ, phiên bản Elasticsearch/Lucene/JDK, hình thức triển khai, khả năng vận hành và quyền sử dụng phần mềm. Từ đó thiết kế mapping, Query DSL, đánh giá relevance, quản lý index/alias và tích hợp an toàn qua Java hoặc Spring Data Elasticsearch.

## 1. Vấn đề: cùng một câu tiếng Việt có thể được phân tích theo nhiều cách

Giả sử một hệ thống tìm kiếm tài liệu kỹ thuật lưu các tiêu đề sau:

- "Tối ưu cơ sở dữ liệu Elasticsearch"
- "Học máy và xử lý ngôn ngữ tự nhiên"
- "Bảo mật thông tin khách hàng"
- "Hướng dẫn lập trình Spring Boot"

Người dùng có thể tìm bằng "co so du lieu", "cơ sở dữ liệu", "xu ly ngon ngu" hoặc các cụm đã được viết tắt. Tìm kiếm toàn văn phải giải quyết **nhiều bài toán riêng**:

1. **Chuẩn hóa ký tự:** chữ hoa/thường, Unicode, dấu thanh, dấu phụ, ký tự "đ", dấu câu và khoảng trắng.
2. **Tách từ tiếng Việt:** một từ có thể gồm nhiều âm tiết cách nhau bằng khoảng trắng, ví dụ "cơ sở", "dữ liệu", "ngôn ngữ", "lập trình".
3. **Tìm kiếm có/không dấu:** kết quả phải đủ rộng nhưng không gộp nhầm mọi từ vốn khác nghĩa.
4. **Từ đồng nghĩa và từ chuyên ngành:** "ES" ↔ "Elasticsearch", "CSDL" ↔ "cơ sở dữ liệu"; kiểm soát độ chính xác thay vì mở rộng tràn lan.
5. **Chất lượng xếp hạng:** BM25, phrase query và boost phụ thuộc token, vị trí và thống kê term.
6. **Khả năng triển khai:** analyzer chỉ hữu ích khi tất cả node cần nó có thể chạy cùng phiên bản và phần mềm được phép sử dụng.

Vì vậy câu hỏi **"dùng analyzer hay plugin tiếng Việt?"** thực chất là một quyết định về **ngôn ngữ, kỹ thuật, vận hành và pháp lý**. Không có một tên plugin hay một cấu hình analyzer luôn đúng cho tất cả hệ thống.

### Bạn sẽ học được gì?

Sau bài này, người học có thể:

- Nhận biết sự khác biệt giữa chuẩn hóa ký tự và tách từ theo nghĩa tiếng Việt.
- Dùng analyzer có sẵn để tạo một baseline không phụ thuộc plugin.
- So sánh analyzer tự cấu hình, ICU, plugin cộng đồng và phương án tách từ bên ngoài Elasticsearch.
- Lập **ma trận tương thích** theo phiên bản, phân phối, hình thức hosting, hệ điều hành/JDK và dependency.
- Kiểm tra **giấy phép của Elasticsearch, gói dịch vụ hosting và toàn bộ chuỗi giấy phép plugin/thư viện/từ điển**.
- Thiết kế thử nghiệm trên staging trước khi đưa plugin vào production.
- Định nghĩa quy trình nâng cấp, reindex, chuyển alias và rollback khi analyzer thay đổi.

## 2. Analyzer trong Elasticsearch xử lý tiếng Việt như thế nào?

Analyzer thường có ba lớp:

~~~mermaid
flowchart LR
    A["Văn bản: Học cơ sở dữ liệu"] --> B["Character filters"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Term để index / search"]
~~~

| Lớp | Ví dụ | Công dụng | Điều không bảo đảm |
|---|---|---|---|
| Character filter | `mapping`, `html_strip` | Chuẩn hóa ký tự trước khi tách token | Không tự hiểu rằng "cơ sở" là một từ |
| Tokenizer | `standard`, `whitespace`, tokenizer của plugin | Quyết định ranh giới token | Standard tokenizer không mặc định có bộ từ điển tách từ tiếng Việt |
| Token filter | `lowercase`, `asciifolding`, `synonym_graph` | Chuẩn hóa, mở rộng hoặc loại token | Không tự sửa mọi trường hợp phân đoạn sai của tokenizer |

Ví dụ minh họa hai kết quả phân đoạn có thể khác nhau:

~~~text
Input: "tìm kiếm cơ sở dữ liệu"

Cách tách theo âm tiết:
["tìm", "kiếm", "cơ", "sở", "dữ", "liệu"]

Cách tách theo một số đơn vị từ ghép:
["tìm kiếm", "cơ sở", "dữ liệu"]
~~~

Đây là **minh họa hai chiến lược**, không phải kết quả được bảo đảm bởi một plugin cụ thể. Tokenizer có thể kết hợp từ khác tùy bộ từ điển, mô hình, phiên bản và ngữ cảnh. Hai chiến lược trên sẽ có tác động khác nhau đến phrase search, recall, precision và scoring.

### Tách từ khác với bỏ dấu

Với "Đà Nẵng", ta có hai quyết định riêng:

- Có muốn từ "Đà Nẵng" được xem như một đơn vị địa danh không?
- Có muốn query "Da Nang" tìm được "Đà Nẵng" không?

Token filter `asciifolding` hỗ trợ chuyển nhiều ký tự Latin có dấu về dạng gần ASCII, nhưng **không phải bộ tách từ tiếng Việt** và không bảo đảm mọi phép chuyển ký tự theo ý muốn của ứng dụng. Đặc biệt, phải thử ký tự `đ`/`Đ` và các tổ hợp Unicode thay vì suy đoán kết quả.

Giảm dấu quá mạnh cũng có mặt trái: "má"/"ma", "bàn"/"ban" hoặc những tên riêng khác nhau có thể bị gộp về cùng tín hiệu tìm kiếm. Với bộ dữ liệu đòi độ chính xác cao, nên cân nhắc giữ **cả field gốc và field được chuẩn hóa** để chấm điểm khác nhau.

## 3. Có "Vietnamese analyzer" tích hợp sẵn không?

Danh sách **language analyzers** tiêu chuẩn trong tài liệu Elasticsearch bao gồm nhiều ngôn ngữ (ví dụ English, French, Thai, Hindi) nhưng **không liệt kê analyzer tích hợp mang tên `vietnamese`** trong danh sách đã đối chiếu. Vì thế không nên tự viết:

~~~http
PUT /vi-wrong-assumption
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vietnamese"
      }
    }
  }
}
~~~

**Đây là ví dụ cố ý không hợp lệ trên cluster không có analyzer tên `vietnamese`.** Không chạy như một bước triển khai thành công. Tên analyzer do plugin cung cấp cũng không nhất thiết là `vietnamese`; nhiều plugin cộng đồng đặt tên như `vi_analyzer`, tùy dự án và bản phát hành.

Nếu chưa cài plugin, vẫn có thể xây analyzer tùy biến bằng các thành phần tiêu chuẩn như `standard`, `lowercase`, `asciifolding`, `mapping`, `stop` và `synonym_graph`. Cách này là baseline minh bạch, dễ triển khai nhưng thường **chưa giải quyết đầy đủ phân đoạn từ ghép tiếng Việt**.

Nguồn chính thức để kiểm tra lại trên phiên bản cụ thể:

- [Elasticsearch language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer)
- [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins)

## 4. Bốn hướng lựa chọn chính

| Phương án | Cần cài mã plugin vào node? | Tách từ ghép tiếng Việt | Hình thức triển khai thích hợp | Chi phí/rủi ro nổi bật |
|---|---|---|---|---|
| **A. Custom analyzer tiêu chuẩn** (`standard`, `lowercase`, `asciifolding`) | Không | Không chuyên biệt | Self-managed, managed/Serverless nơi cấu hình analysis tương ứng được hỗ trợ | Chất lượng tách từ, gộp nghĩa do bỏ dấu |
| **B. Analysis ICU chính thức** | Có plugin nếu môi trường chưa tích hợp | Hỗ trợ Unicode tốt hơn, **không mặc định là bộ phân đoạn từ ghép Việt** | Nơi plugin ICU được nhà cung cấp hỗ trợ | Khả dụng theo môi trường, chi phí cấu hình và thử nghiệm |
| **C. Plugin tiếng Việt bên thứ ba** | Thường có | Có thể cung cấp tokenizer tiếng Việt chuyên dụng | Self-managed hoặc managed cho phép custom plugin phù hợp | Tương thích phiên bản, bảo mật, bảo trì, bản quyền, thư viện native |
| **D. Tách từ ở ứng dụng/dịch vụ bên ngoài** | Không cần plugin Elasticsearch | Có nếu dùng segmenter được kiểm thử | Khi không thể cài plugin nhưng vẫn kiểm soát pipeline ingest và query | Đồng bộ phiên bản segmenter, độ trễ, vận hành dịch vụ và tính nhất quán |

Không nên xem phương án B hoặc C là "tốt hơn" theo mặc định. Ví dụ, với hệ thống chỉ cần filter `sku`/`category` hoặc tìm chính xác bằng `keyword`, bộ phân đoạn tiếng Việt có thể không mang lại lợi ích tương xứng.

### Cây quyết định

~~~mermaid
flowchart TD
    S["Yêu cầu tìm kiếm tiếng Việt"] --> Q{"Chất lượng của baseline đã đạt chuẩn?"}
    Q -- Có --> A["Dùng analyzer tiêu chuẩn; đo đạc định kỳ"]
    Q -- Không --> H{"Môi trường cho phép cài plugin?"}
    H -- Không --> X["Tách từ ngoài Elasticsearch hoặc thiết kế field/query khác"]
    H -- Có --> L{"Plugin đáp ứng version + giấy phép + an toàn?"}
    L -- Không --> X
    L -- Có --> P["Thử plugin trong staging, so relevance và chi phí"]
    P --> W{"Thắng baseline trên bộ test?"}
    W -- Có --> R["Triển khai có rollback và reindex"]
    W -- Không --> A
~~~

Mọi nhánh đều cần kiểm tra relevance trên dữ liệu đại diện. Không chọn plugin chỉ vì tên gọi của nó gắn với tiếng Việt.

## 5. Phương án A — Baseline không phụ thuộc plugin

Hướng này dùng tokenizer và token filter có sẵn trong Elasticsearch để tạo một bản đầu tiên có thể chạy ngay trong các môi trường hỗ trợ custom analyzer.

### 5.1. Thiết kế hai nhánh: giữ dấu và chuẩn hóa không dấu

Chúng ta sẽ tạo:

- `vi_basic`: `standard` + `lowercase`, giữ nhiều khác biệt về dấu ở mức token.
- `vi_folded`: có character filter minh họa xử lý `đ`/`Đ`, sau đó `standard`, `lowercase`, `asciifolding`.
- `title`: field `text` dùng `vi_basic`.
- `title.folded`: multi-field `text` dùng `vi_folded`, giúp tăng khả năng tìm không dấu.
- `title.raw`: `keyword`, phục vụ so khớp nguyên chuỗi hoặc sort khi có yêu cầu.

~~~http
PUT /vi-analysis-baseline-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "char_filter": {
        "vi_d_mapping": {
          "type": "mapping",
          "mappings": ["đ => d", "Đ => D"]
        }
      },
      "analyzer": {
        "vi_basic": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase"]
        },
        "vi_folded": {
          "type": "custom",
          "char_filter": ["vi_d_mapping"],
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_basic",
        "search_analyzer": "vi_basic",
        "fields": {
          "folded": {
            "type": "text",
            "analyzer": "vi_folded",
            "search_analyzer": "vi_folded"
          },
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "body": {
        "type": "text",
        "analyzer": "vi_basic"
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

**Ghi chú:**

- Mapping ký tự `đ → d` chỉ được dùng trong **nhánh folded**, không áp dụng lên `title` chính. Đây là quyết định chuẩn hóa tìm kiếm, **không** là quy tắc đúng cho mọi bài toán tiếng Việt.
- `standard` tokenizer có thể chia "cơ sở dữ liệu" thành những token đơn, không có tri thức đầy đủ về "cơ sở" hay "dữ liệu" như từ ghép. Vì vậy thiết kế này là **baseline**, không phải một bộ phân đoạn tiếng Việt chất lượng cao.
- Chế độ một shard/không replica chỉ dành cho lab. Production cần cấu hình shard/replica theo tải và tính sẵn sàng.
- Khi thay `index-time analyzer` cho field đã lập chỉ mục, thông thường phải lập lại index dữ liệu để nhận token mới.

### 5.2. Xem token bằng `_analyze`

~~~http
POST /vi-analysis-baseline-lab/_analyze
{
  "analyzer": "vi_basic",
  "text": "Đà Nẵng - Cơ sở dữ liệu"
}

POST /vi-analysis-baseline-lab/_analyze
{
  "analyzer": "vi_folded",
  "text": "Đà Nẵng - Cơ sở dữ liệu"
}
~~~

Hãy ghi **token text, position, start_offset và end_offset** từ phản hồi thật. Đầu ra kỳ vọng về ý tưởng: `vi_basic` còn các chữ có dấu và `vi_folded` chuẩn hóa thêm dấu/ký tự. Nhưng cần kiểm chứng token thực tế vì Unicode, tokenizer và thứ tự filter quyết định kết quả.

Đừng chỉ thử một câu. Tối thiểu cần các nhóm dữ liệu:

| Dạng dữ liệu | Cặp kiểm thử | Cần đánh giá |
|---|---|---|
| Từ ghép | "cơ sở dữ liệu" / "co so du lieu" | Khả năng khớp và mức ưu tiên cụm từ |
| Địa danh | "Đà Nẵng" / "Da Nang" | Chuẩn hóa dấu, chữ `đ` và tên riêng |
| Thuật ngữ | "lập trình" / "lap trinh" | Recall không dấu nhưng không tăng nhầm lẫn quá mức |
| Câu có HTML | `"<p>Bảo mật</p>"` / "bao mat" | Có cần `html_strip` riêng không? |
| Kỹ thuật | "Spring Boot" / "springboot" | Dấu cách và biến thể tên công nghệ |
| Mã sản phẩm | "AB-123" / "ab123" | Không làm hỏng các mã cần đối sánh chính xác |
| Unicode | Chuỗi ký tự dựng sẵn và ký tự tổ hợp | Hai cách nhập Unicode có tạo token nhất quán không? |
| Từ đổi nghĩa vì dấu | "má" / "ma" | False positive khi bỏ dấu |

### 5.3. Index dữ liệu và chạy hai nhánh tìm kiếm

~~~http
PUT /vi-analysis-baseline-lab/_doc/a1
{
  "title": "Học cơ sở dữ liệu Elasticsearch",
  "body": "Hướng dẫn tối ưu tìm kiếm toàn văn",
  "category": "search",
  "published_at": "2026-10-10T00:00:00Z"
}

PUT /vi-analysis-baseline-lab/_doc/a2
{
  "title": "Du lịch Đà Nẵng",
  "body": "Khám phá địa danh và văn hóa",
  "category": "travel",
  "published_at": "2026-10-11T00:00:00Z"
}

PUT /vi-analysis-baseline-lab/_doc/a3
{
  "title": "Lập trình Java cơ bản",
  "body": "Hướng dẫn cho người mới bắt đầu",
  "category": "programming",
  "published_at": "2026-10-12T00:00:00Z"
}

POST /vi-analysis-baseline-lab/_refresh
~~~

Chạy truy vấn trên hai field:

~~~http
GET /vi-analysis-baseline-lab/_search
{
  "query": {
    "multi_match": {
      "query": "co so du lieu",
      "type": "best_fields",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

`title` được boost cao để ưu tiên tín hiệu giữ dấu khi query thích hợp. `title.folded` bổ sung khả năng khớp truy vấn không dấu. Đây là **điểm khởi đầu để thử**, không phải cấu hình ranking mặc định tối ưu.

Kiểm tra tiếp:

~~~http
GET /vi-analysis-baseline-lab/_search
{
  "query": {
    "multi_match": {
      "query": "da nang",
      "fields": ["title^3", "title.folded"]
    }
  }
}
~~~

Để xác định kết quả có hợp lý, xem nội dung hit, `_score`, token được tạo bằng `_analyze` và danh sách những tài liệu **lẽ ra phải có** nhưng không xuất hiện. Không chỉ kết luận bằng việc query trả ít nhất một hit.

### 5.4. Khi nào không cần plugin?

Giữ baseline khi:

- Bộ query đánh giá của ứng dụng đã đạt mục tiêu Precision@k/Recall@k/NDCG@k.
- Nhiều trường được tìm bằng `keyword`, `term`, `range` hoặc filter thay vì phụ thuộc phân đoạn từ ghép.
- Môi trường triển khai không hỗ trợ custom plugin.
- Đội vận hành chưa thể đảm bảo quy trình bảo trì, nâng cấp và kiểm soát an ninh cho plugin.
- Chi phí plugin vượt lợi ích relevance khi đo trên workload thật.

Tuy nhiên cần phân biệt **"chưa cần plugin"** với **"Elasticsearch đã có sẵn tokenizer tiếng Việt chuyên dụng"**; hai nhận định không tương đương.

## 6. Phương án B — ICU analysis plugin: hỗ trợ Unicode, không thay thế tokenizer tiếng Việt

Elasticsearch có plugin chính thức **`analysis-icu`** với các thành phần phân tích dựa trên thư viện ICU: Unicode normalization, folding, collation, transliteration và các chức năng liên quan.

ICU có thể có ích cho:

- Chuẩn hóa Unicode với nhiều dạng dấu/ký tự tổ hợp.
- Phân tích hỗn hợp nhiều hệ chữ và đối chiếu khác biệt về cách viết.
- Các trường hợp yêu cầu collation/so sánh theo quy tắc locale phù hợp.

Nhưng **ICU không đồng nghĩa với plugin phân đoạn từ ghép tiếng Việt theo từ điển**. Không coi việc cài `analysis-icu` là giải pháp tự động biến "cơ sở dữ liệu" thành những đơn vị ngữ nghĩa mong đợi.

### Kiểm tra khả năng sử dụng

- **Self-managed:** nếu bản phân phối hỗ trợ, người vận hành có thể cài `analysis-icu` theo quy trình plugin chính thức.
- **Elastic Cloud Hosted:** chọn plugin chính thức do deployment cung cấp, nếu khả dụng theo version/deployment.
- **Serverless:** không mặc định có thể cài thêm plugin bằng CLI hoặc upload ZIP; cần xem danh sách tính năng được dịch vụ cung cấp sẵn.

Ví dụ lệnh **dành riêng cho máy chủ Elasticsearch self-managed**:

~~~bash
bin/elasticsearch-plugin install analysis-icu
~~~

Không chạy lệnh này trên máy ứng dụng Java rồi kỳ vọng cluster tự nhận plugin. Việc cài đặt phải thực hiện trên node Elasticsearch theo quy trình của hình thức triển khai, và node cần restart để nạp plugin nếu tài liệu yêu cầu.

Tài liệu:

- [Analysis ICU plugin](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-icu)
- [Elasticsearch plugin CLI](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin)

## 7. Phương án C — Plugin tiếng Việt từ cộng đồng

Tài liệu Elastic có nhắc đến **Vietnamese Analysis Plugin** trong nhóm plugin do cộng đồng đóng góp. Một số dự án công khai cung cấp `vi_analyzer`, `vi_tokenizer` hoặc token filter phụ trợ.

Ví dụ để **nghiên cứu**, không phải bảo chứng tương thích hiện tại:

- [duydo/elasticsearch-analysis-vietnamese](https://github.com/duydo/elasticsearch-analysis-vietnamese): một dự án plugin tiếng Việt do cộng đồng phát triển.
- [sun-asterisk-research/elasticsearch-analysis-vi](https://github.com/sun-asterisk-research/elasticsearch-analysis-vi): một triển khai khác có analyzer `vi_analyzer`, tokenizer `vi_tokenizer` và filter `vi_stop`; tài liệu dự án cho biết sử dụng Cốc Cốc tokenizer.

**Cảnh báo quan trọng:** README hoặc bảng phiên bản của một repository cũ không phải xác nhận rằng binary mới nhất tương thích với Elasticsearch đang chạy năm 2026. Có dự án ghi các nhánh hỗ trợ dòng Elasticsearch cũ, hoặc mô tả phạm vi rộng nhưng chưa phát hành/kiểm thử cho mọi bản minor/patch. Phải xác minh **release artifact cụ thể**, build descriptor, dependency, môi trường và thử khởi động trên staging.

### 7.1. Plugin cần cung cấp điều gì?

Một plugin đáng xem xét phải có:

| Tiêu chí | Câu hỏi bắt buộc |
|---|---|
| Chức năng | Có thực sự tách từ tiếng Việt hay chỉ lowercase/stop words? |
| Input | Xử lý tiếng Việt có dấu, không dấu, từ ghép, ký tự tổ hợp, URL, mã kỹ thuật thế nào? |
| Output | Token có position/offset phù hợp phrase/highlight không? |
| Cấu hình | Analyzer/tokenizer/filter tên gì? Có cần từ điển ngoài hoặc thư viện native? |
| Hiệu năng | Throughput indexing, p95 search, CPU/heap/native memory ra sao? |
| Vận hành | Có bản phát hành lặp lại, test, changelog, cách rebuild và người duy trì không? |
| Phiên bản | Dùng classic plugin API hay stable analysis plugin API; hỗ trợ bản Elasticsearch cụ thể nào? |
| Bảo mật | Artifact lấy từ đâu? Có thể kiểm chứng checksum/signature/SBOM và phụ thuộc không? |
| Giấy phép | Plugin, tokenizer, từ điển, thư viện JNI/native và dữ liệu đi kèm có giấy phép gì? |

Tên `vi_analyzer` **chỉ dùng được khi một plugin cụ thể đã cung cấp tên đó trên node**. Không nên khai báo `"analyzer": "vi_analyzer"` rồi mong Elasticsearch tự tải plugin.

### 7.2. Minh họa kiểm tra sau khi cài plugin

Khi đã có xác nhận plugin tương thích, đã cài trên các node cần thiết và cấu hình không đòi tham số bổ sung:

~~~http
GET /_nodes/plugins
GET /_cat/plugins?v

POST /_analyze
{
  "analyzer": "vi_analyzer",
  "text": "Hệ quản trị cơ sở dữ liệu và lập trình Java"
}
~~~

**Yêu cầu `_analyze` trên chỉ là minh họa có điều kiện:** hợp lệ khi plugin đã đăng ký `vi_analyzer`. Nếu plugin được chọn dùng tên khác, phải thay bằng tên thực của nó. Trên cluster không cài plugin phù hợp, API sẽ trả lỗi về analyzer không tồn tại.

So output với `vi_basic` và `vi_folded` trên cùng câu. Một tokenizer Việt có thể ghép một số từ đa âm tiết thành một token; hãy đọc `tokens[].token` và `position` thực tế thay vì áp đặt sẵn một câu trả lời "đúng".

### 7.3. Ví dụ mapping dùng plugin chỉ sau khi kiểm tra

~~~http
PUT /vi-plugin-staging-lab
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "vi_analyzer"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

Chỉ chạy khi `vi_analyzer` được plugin đã cài công bố và hỗ trợ trên tất cả node cần thiết. Ví dụ không cố định tên plugin, số phiên bản hay đường dẫn ZIP vì những thông tin đó **khác nhau theo gói phát hành**.

Lưu ý: nếu một bản sao shard được chuyển đến node không có plugin cần thiết, thao tác lập chỉ mục hoặc mở index có thể thất bại. Plugin phải được đưa vào **kế hoạch bootstrap và upgrade node**, không chỉ cài trên một node thử nghiệm.

## 8. Ma trận tương thích: không chỉ là số phiên bản Elasticsearch

Quyết định cài plugin cần ít nhất các chiều sau:

| Chiều kiểm tra | Thu thập như thế nào? | Tiêu chí chấp nhận |
|---|---|---|
| **Elasticsearch version** | `GET /`, thông tin node | Artifact phù hợp chính xác theo loại plugin/API và phiên bản cần dùng |
| **Loại plugin API** | Descriptor/build của plugin, tài liệu nhà phát triển | Classic plugin hay stable analysis plugin; hiểu hợp đồng nâng cấp |
| **Lucene API** | Dependency/bundle của plugin và Elasticsearch | Không có xung đột binary/API |
| **Java/JDK** | Runtime Elasticsearch, build metadata, yêu cầu plugin | Bytecode và thư viện tương thích runtime được hỗ trợ |
| **OS và CPU** | Node Linux/Windows/architecture, kiến trúc container | Native/JNI tokenizer có binary tương thích nếu có |
| **Phân phối Elasticsearch** | Elastic chính thức, bản tự xây, sản phẩm khác | Không mặc định plugin cho Elasticsearch dùng được với OpenSearch |
| **Hình thức triển khai** | Self-managed, Elastic Cloud Hosted, Serverless, nhà cung cấp khác | Có phương thức cài đặt và quyền triển khai hợp lệ |
| **Gói dịch vụ/giấy phép** | Subscription/contract thực tế | Cho phép dùng hoặc upload plugin theo tính năng và hợp đồng |
| **Plugin license/dependency** | LICENSE, NOTICE, manifest, SBOM | Tuân thủ các điều kiện sử dụng, sửa đổi, phân phối |
| **Tình trạng bảo trì** | Bản phát hành, test CI, security issue, changelog | Có đường nâng cấp/rollback với nguồn artifact đáng tin cậy |

### 8.1. Classic plugin API và stable analysis plugin API

Theo tài liệu hiện hành của Elastic:

- **Classic plugin** gắn với phiên bản Elasticsearch cụ thể; phần lớn plugin dạng này phải khớp **đúng version** của node, kể cả khi nâng patch release, và thường phải rebuild/cập nhật plugin khi nâng cấp.
- **Text analysis plugin xây trên stable plugin API** có mô hình tương thích ổn định hơn trong **cùng major version**, theo điều kiện của API và phiên bản nền tảng. Đây là **ngoại lệ dành cho plugin thực sự dùng stable API**, không phải bảo đảm cho mọi plugin có chức năng analyzer.

Không áp dụng quy tắc "cùng major là chạy được" cho một plugin classic cũ chỉ vì nó cũng cung cấp tokenizer.

Ví dụ kiểm tra:

| Tình huống | Cách xử lý |
|---|---|
| Elasticsearch 8.x với artifact classic build cho 8.y.z khác | **Không tự giả định tương thích**; tìm bản build đúng hoặc rebuild/kiểm thử |
| Elasticsearch trong cùng major với plugin stable API được build đúng chuẩn | Kiểm tra điều kiện tương thích stable API, phiên bản tối thiểu và dependency |
| Upgrade lên major Elasticsearch mới | Coi là đợt xác nhận tương thích mới dù plugin trước đó chạy tốt |
| Node có nhiều runtime/CPU khác nhau | Kiểm thử mọi target, đặc biệt thư viện tokenizer native |
| Repository chỉ nói "support 7.4+" | Không coi đây là ma trận đã kiểm chứng cho mọi 8.x/9.x |

Nguồn: [Elasticsearch plugin CLI — version compatibility](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin) và [Stable plugin API cho text analysis](https://www.elastic.co/docs/extend/elasticsearch/creating-stable-plugins).

### 8.2. Lệnh kiểm tra version và plugin

~~~http
GET /

GET /_nodes/plugins

GET /_cat/plugins?v
~~~

`GET /` báo phiên bản cluster mà endpoint phục vụ; `_nodes/plugins` giúp kiểm tra plugin từng node, còn `_cat/plugins` là dạng bảng phù hợp điều tra thủ công. Trong môi trường thật, cần có quyền truy cập API tương ứng.

Đừng chỉ kiểm tra một node:

1. Xác định toàn bộ node Elasticsearch có liên quan tới index/search và shard allocation.
2. Xác minh plugin có trên từng node cần đến, cùng phiên bản và cấu hình.
3. Tạo index và chạy `_analyze` trên staging.
4. Kiểm tra khả năng restart node, shard recovery và rollback trước khi production rollout.

Trong các đợt rolling upgrade, cần thiết kế thứ tự triển khai plugin và Elasticsearch sao cho node không khởi động với artifact không tương thích.

## 9. Phân biệt ba loại giấy phép hoặc quyền sử dụng

Từ "giấy phép" trong câu hỏi này có **ít nhất ba nghĩa**:

### 9.1. Giấy phép/phân phối Elasticsearch

Phần mềm Elasticsearch, từng phần mã nguồn và bản phân phối có điều khoản giấy phép cụ thể tùy phiên bản/cách phát hành. Không dùng câu đơn giản như "Elasticsearch luôn là Apache 2.0" hoặc "mọi phiên bản đều có cùng giấy phép".

Phải xác định **artifact thực tế đang triển khai**, không chỉ gọi tên "Elastic":

- Bản phân phối và phiên bản nào?
- Sản phẩm self-managed hay dịch vụ cloud do đơn vị nào cung cấp?
- Chính sách sử dụng, phân phối lại hoặc cung cấp dịch vụ có yêu cầu gì?

Các điều khoản cấp phép của Elasticsearch **không tự xác định** quyền dùng lại mã hoặc thư viện của một plugin cộng đồng.

### 9.2. Gói dịch vụ/subscription của nhà cung cấp

Subscription có thể quyết định **quyền bật hoặc upload custom plugin**, khác với quyền đọc mã nguồn hay license file.

Theo tài liệu Elastic Cloud Hosted được đối chiếu, **upload custom plugin** dưới dạng extension yêu cầu các cấp **Gold, Platinum hoặc Enterprise**; các bundle cấu hình có quy tắc riêng. Nhưng thông tin thương mại có thể thay đổi, nên cần xác nhận gói và tài liệu áp dụng **tại thời điểm triển khai**.

Với **Elastic Cloud Serverless**, không có phương thức cài plugin node tùy ý tương tự self-managed; nếu tính năng plugin không khả dụng, phải chọn giải pháp không phụ thuộc custom plugin hoặc chuyển hình thức hosting.

Với **self-managed**, có quyền quản trị hệ thống không tự chứng minh rằng mọi plugin có thể dùng theo mọi giấy phép. Vẫn phải xem chính sách tổ chức, điều khoản Elasticsearch và plugin.

Nguồn: [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license), [Elastic Cloud Hosted plugins/extensions](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions), [Plugins and configuration files](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files).

### 9.3. Giấy phép plugin, tokenizer, thư viện và dữ liệu từ điển

Một plugin có thể gồm nhiều thành phần:

~~~mermaid
flowchart TD
    A["Plugin Elasticsearch"] --> B["Mã Java plugin"]
    A --> C["Tokenizer native / JNI"]
    A --> D["Từ điển, mô hình, dữ liệu ngôn ngữ"]
    A --> E["Thư viện phụ thuộc"]
    B --> F["LICENSE / NOTICE"]
    C --> F
    D --> F
    E --> F
    F --> G["Đánh giá pháp lý và SBOM"]
~~~

Ví dụ một repository công khai về Vietnamese analysis có file **LGPL-3.0**, còn repository khác có thể công bố **Apache-2.0** cho phần mã của họ. Không suy rộng giấy phép của một dự án sang dự án khác hoặc từ mã wrapper sang thư viện/tokenizer/dictionary được đóng gói kèm.

Trước khi tải artifact vào production cần xác nhận:

- License của **đúng tag/release/commit**, không chỉ trang chủ README.
- Các dependency trực tiếp, chuyển tiếp, native library và data/dictionary có điều khoản gì.
- Nghĩa vụ bảo lưu copyright/NOTICE, phân phối source/đối tượng, sửa đổi, dynamic/static linking và cách cung cấp dịch vụ nếu có liên quan.
- Quyền sử dụng thương mại và phân phối artifact/container image theo quy trình của tổ chức.
- Tính toàn vẹn artifact: checksum, nguồn tải, build reproducibility nếu cần và kết quả rà soát lỗ hổng.

Đây là checklist kỹ thuật phục vụ thẩm định, **không thay thế ý kiến pháp lý**. Khi có thành phần LGPL/GPL hoặc license khác có điều kiện, cần cho bộ phận phụ trách pháp lý và an ninh rà soát theo cách phân phối thực tế.

## 10. Hình thức triển khai quyết định giải pháp có khả thi hay không

| Môi trường | Analyzer tiêu chuẩn | Plugin ICU | Plugin tiếng Việt bên thứ ba | Ghi chú |
|---|---|---|---|---|
| **Self-managed** | Có nếu tính năng analysis được hỗ trợ | Có thể cài theo bản phát hành tương thích | Có thể cài khi đáp ứng điều kiện phiên bản, OS, quyền và giấy phép | Tự chịu trách nhiệm cập nhật tất cả node, backup và restart |
| **Elastic Cloud Hosted** | Theo tính năng cluster | Có thể chọn plugin chính thức nếu được cung cấp | Có thể cần upload custom extension và subscription phù hợp | Cần kiểm tra chính sách/version được hỗ trợ |
| **Elastic Cloud Serverless** | Theo tập tính năng dịch vụ | Không được giả định có khả năng tự cài plugin | Không có đường upload plugin tùy ý kiểu self-managed | Ưu tiên analyzer sẵn có hoặc tách từ ngoài |
| **Dịch vụ Elasticsearch của bên khác** | Phụ thuộc sản phẩm | Phụ thuộc allowlist và cấu hình | Phụ thuộc nhà cung cấp | Không suy ra từ tài liệu Elastic Cloud Hosted |
| **OpenSearch** | Có cơ chế phân tích riêng | Kiểm tra tài liệu OpenSearch | **Không tự coi plugin Elasticsearch tương thích** | Khác phân phối/API, cần bản build/plugin đúng hệ |

### 10.1. Tự quản lý (self-managed)

Quy trình hợp lý:

1. Chốt phiên bản Elasticsearch, OS/CPU, Java và loại plugin.
2. Thẩm định license, dependency, nguồn artifact.
3. Tạo môi trường thử với cấu hình tương tự production.
4. Cài plugin trên **từng node Elasticsearch cần plugin** bằng công cụ được hỗ trợ cho dạng cài đặt. Với official Docker image mới, tham khảo cấu hình plugin khai báo thay vì sửa container thủ công.
5. Restart node theo kế hoạch; xác minh `_nodes/plugins` và khả năng tạo index/analyze.
6. Đo tốc độ ingest, search p95/p99, tài nguyên và khả năng recover shard.
7. Chuẩn bị automation cài cùng bản plugin cho node mới khi autoscaling/replacement.

Ví dụ khái niệm với ZIP plugin cộng đồng **đã kiểm định**:

~~~bash
# Lệnh minh họa trên máy chủ Elasticsearch self-managed.
# ZIP phải là artifact tương thích, đã kiểm tra license/checksum.
bin/elasticsearch-plugin install file:///opt/artifacts/vietnamese-analysis-plugin.zip

# Liệt kê plugin đã cài; restart node theo hướng dẫn triển khai.
bin/elasticsearch-plugin list
~~~

Không coi `/opt/artifacts/vietnamese-analysis-plugin.zip` là tệp tồn tại sẵn. Đó là placeholder, **không** phải URL tải plugin được xác thực.

### 10.2. Elastic Cloud Hosted

Trong Elastic Cloud Hosted, plugin chính thức được cung cấp có thể bật theo giao diện quản lý deployment; plugin cộng đồng có thể cần upload **custom extension** khi subscription và chính sách cho phép. Không thể chạy `bin/elasticsearch-plugin` trực tiếp trên máy cá nhân để sửa node do Elastic vận hành.

Trước khi chọn phương án này, xác minh:

- Deployment có cho phép loại custom plugin cần dùng không?
- Tài khoản đang ở subscription/tier nào; tính năng đó có được mở không?
- Gói ZIP có descriptor, artifact và kiến trúc phù hợp với phiên bản cluster không?
- Quy trình upgrade deployment có giữ hoặc cập nhật custom extension đúng phiên bản không?
- Có thể rollback deployment/index/alias nếu plugin lỗi không?

Tài liệu: [Add plugins and bundles in Elastic Cloud Hosted](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions).

### 10.3. Serverless hoặc môi trường không cho phép cài code

Nếu chính sách không cho phép custom plugin, đừng cố "đóng gói tokenizer vào REST request" rồi mong server chạy mã bất kỳ. Các lựa chọn còn lại:

- Dùng analyzer cấu hình được với thành phần sẵn có.
- Chuẩn hóa/tách từ tiếng Việt **trong ứng dụng** trước khi gửi document và query.
- Dùng một search service khác hỗ trợ analyzer chuyên dụng nếu nhu cầu relevance thực sự đòi hỏi và ngân sách/chính sách cho phép.

Trong mọi trường hợp, việc tách từ bên ngoài vẫn phải gắn với mapping, query và quy trình reindex nhất quán.

## 11. Phương án D — Tách từ tiếng Việt ở ứng dụng thay vì cài plugin

Một dịch vụ Java có thể sử dụng tokenizer tiếng Việt độc lập trước khi lập chỉ mục, tạo trường riêng `title_segmented` và xử lý query qua cùng pipeline trước khi gửi Elasticsearch.

Ví dụ dữ liệu mô tả:

~~~json
{
  "title": "Học cơ sở dữ liệu",
  "title_segmented": "Học cơ_sở dữ_liệu",
  "category": "search"
}
~~~

`title_segmented` là **chuỗi do ứng dụng chủ động tạo**, không phải định dạng Elasticsearch tự phát sinh. Ký tự gạch dưới ở đây đại diện cho các âm tiết đã được ghép theo kết quả tokenizer ngoài, chỉ để minh họa một cách biểu diễn.

### Mapping minh họa

~~~http
PUT /vi-presegmented-lab
{
  "settings": {
    "analysis": {
      "analyzer": {
        "presegmented_vi": {
          "type": "custom",
          "tokenizer": "whitespace",
          "filter": ["lowercase"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "title_segmented": {
        "type": "text",
        "analyzer": "presegmented_vi",
        "search_analyzer": "presegmented_vi"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
~~~

`whitespace` tokenizer giữ các chuỗi nối bằng gạch dưới trong một token nếu không có khoảng trắng, giúp ứng dụng sử dụng một quy ước đã phân đoạn. Tuy nhiên **chính ứng dụng phải bảo đảm** dữ liệu nguồn và câu query được xử lý tương đương.

~~~http
PUT /vi-presegmented-lab/_doc/article-01?refresh=wait_for
{
  "title": "Học cơ sở dữ liệu",
  "title_segmented": "Học cơ_sở dữ_liệu",
  "category": "search"
}

GET /vi-presegmented-lab/_search
{
  "query": {
    "match": {
      "title_segmented": "cơ_sở dữ_liệu"
    }
  }
}
~~~

**Quan trọng:** Lệnh tìm kiếm trên giả định query đã qua cùng tokenizer ngoài và chuẩn hóa thành `"cơ_sở dữ_liệu"`. Nếu gửi `"cơ sở dữ liệu"` thẳng vào `title_segmented`, whitespace tokenizer sẽ tạo bộ term khác và có thể bỏ sót dữ liệu.

### Trade-off của tách từ ngoài

| Lợi ích | Chi phí |
|---|---|
| Không cần cài custom code vào Elasticsearch | Phải vận hành tokenizer ở service ingest và query |
| Có thể chọn thư viện NLP độc lập với phiên bản Elasticsearch | Cần quản lý version tokenizer, dictionary và chất lượng kết quả |
| Có thể tạo nhiều trường phục vụ các chiến lược ranking | Tăng dung lượng index và độ phức tạp mapping |
| Phù hợp môi trường hạn chế plugin | Query latency tăng nếu cần gọi tokenizer từ xa |
| Tự kiểm soát pipeline tiếng Việt | Sai lệch tokenizer giữa index-time và query-time làm giảm recall |

**Quy tắc an toàn:** Gắn phiên bản tokenizer vào cấu hình pipeline và bộ test. Nếu đổi bộ phân đoạn/từ điển, phải đánh giá khả năng reindex `title_segmented` và triển khai query service đồng bộ; không được nâng một phía rồi để phía kia dùng version cũ kéo dài.

## 12. Đánh giá chất lượng: plugin có thực sự tốt hơn baseline?

Một plugin có tên tiếng Việt nhưng tách từ sai domain nghiệp vụ có thể kém hơn baseline đơn giản. Cần đánh giá bằng **cùng dữ liệu, cùng mapping mục tiêu, cùng bộ truy vấn và cùng phương pháp chấm điểm**.

### 12.1. Bộ query tối thiểu

Tạo bộ kiểm thử gồm nhiều nhóm:

| Nhóm | Ví dụ query | Kỳ vọng cần ghi nhãn |
|---|---|---|
| Từ ghép | "cơ sở dữ liệu", "xử lý ngôn ngữ" | Tài liệu về đúng khái niệm đứng top |
| Không dấu | "co so du lieu", "lap trinh java" | Tìm được tài liệu có dấu mà vẫn giới hạn false positive |
| Viết tắt | "CSDL", "ES", "JVM" | Chỉ mở rộng các đồng nghĩa có kiểm soát |
| Tên riêng | "Đà Nẵng", "Hồ Chí Minh" | Địa danh đúng, tránh gộp nhầm |
| Thuật ngữ kỹ thuật | "Spring Boot", "PostgreSQL", "REST API" | Giữ tên sản phẩm/công nghệ |
| Lỗi gõ | "elastisearch", "datasbase" | Đánh giá fuzzy/autocomplete riêng, không quy toàn bộ cho analyzer |
| Truy vấn ngắn | "má", "ma", "an" | Tránh gộp quá rộng khi bỏ dấu |
| Mã nghiệp vụ | "SKU-A12", "AB-123" | Không làm hỏng exact-match ID |
| Văn bản dài | Một câu hỏi đầy đủ | Phân đoạn và scoring ổn định |
| Nội dung nhiễu | HTML, emoji, Unicode tổ hợp | Không sinh token bất thường hay lỗi xử lý |

Mỗi query nên có **tập document liên quan được gán nhãn**, gồm mức độ liên quan nếu có. Chỉ dùng số lượng hit là thước đo chất lượng không đủ.

### 12.2. Các chỉ số cần đo

| Nhóm | Chỉ số/kiểm tra | Ý nghĩa |
|---|---|---|
| Retrieval | Recall@k, Precision@k | Có tìm được tài liệu liên quan, có nhiều kết quả nhiễu không? |
| Ranking | MRR, NDCG@k | Kết quả tốt có đứng ở đầu danh sách không? |
| Text analysis | Tập token, position, offset, độ dài token graph | Vì sao plugin tạo khác biệt? |
| Indexing | Documents/s, Bulk throughput, CPU, heap/native memory | Chi phí khi nạp dữ liệu |
| Search | p50/p95/p99, timeout/error ratio | Chi phí truy vấn ở tải thực |
| Storage | Index size, number of terms/segments, merge load | Chi phí duy trì chỉ mục |
| Operations | Restart, recovery, rolling upgrade, behavior khi mất node | Plugin có làm tăng rủi ro sẵn sàng? |

Lưu ý `_score` của Elasticsearch không phải thước đo chất lượng có thể so trực tiếp giữa hai index khác tokenization. Hãy chấm **thứ hạng trên cùng bộ query có nhãn**.

### 12.3. Thử nghiệm A/B đúng nghĩa

~~~mermaid
flowchart LR
    D["Một tập document cố định"] --> I1["Index A: baseline analyzer"]
    D --> I2["Index B: Vietnamese plugin / presegment"]
    Q["Một tập query có nhãn"] --> S1["Search index A"]
    Q --> S2["Search index B"]
    I1 --> S1
    I2 --> S2
    S1 --> C["So relevance, latency, resource"]
    S2 --> C
    C --> R["Quyết định có bằng chứng"]
~~~

Giữ nhất quán những yếu tố không phải đối tượng thử nghiệm: bộ document, filters, cấu hình shard nếu có thể, phiên bản Elasticsearch, số lượng tài nguyên được cấp và cách đo latency. Kiểm tra `_analyze` trước rồi dùng Query DSL và `_explain`/`_profile` khi cần chẩn đoán.

Trong hệ thống nhiều shard, thống kê và lựa chọn shard có thể ảnh hưởng BM25; hãy xây bài thử hợp lý để không kết luận sai rằng mọi khác biệt scoring đều do tokenizer.

## 13. Quy trình triển khai có rollback

### Giai đoạn 1 — Khóa lựa chọn công nghệ

1. Ghi lại phiên bản Elasticsearch **chính xác** và hình thức hosting.
2. Xác định có custom plugin được phép hay không.
3. Chốt giải pháp baseline, plugin hoặc external segmenter dựa trên test và checklist giấy phép.
4. Ghi tên artifact, hash/checksum, source repository/tag, dependency và người phụ trách.
5. Lập kế hoạch cho sự cố plugin không khởi động hoặc không tương thích khi nâng cấp.

### Giai đoạn 2 — Tạo index phiên bản mới

Không thay analyzer index-time của field đang dùng trong production rồi kỳ vọng dữ liệu cũ tự được phân tích lại. Nên:

- Tạo `kb-vi-v2` hoặc index version mới với mapping/analyzer đã chọn.
- Dùng component/index template để áp dụng cấu hình nhất quán nếu hệ thống có nhiều index.
- Reindex từ nguồn đáng tin cậy hoặc dùng `_reindex` khi phù hợp, đồng thời xử lý cập nhật phát sinh trong thời gian di chuyển.
- Đối chiếu document count, lỗi Bulk API theo item, quyền truy cập và bộ query chất lượng.
- Chuyển alias đọc/ghi theo thiết kế và giám sát sau chuyển đổi.

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "kb-vi-v1",
        "alias": "kb-search"
      }
    },
    {
      "add": {
        "index": "kb-vi-v2",
        "alias": "kb-search"
      }
    }
  ]
}
~~~

**Đây là ví dụ thao tác cutover có điều kiện.** Chỉ chạy khi hai index và alias tương ứng đã tồn tại, dữ liệu v2 đã đầy đủ, và ứng dụng đã được kiểm chứng. Chuyển alias trong một request không tự đồng bộ dữ liệu và cũng không tự tạo bản rollback.

### Giai đoạn 3 — Quan sát và rollback

Kiểm tra:

- Search error, query latency, p95/p99, timeout.
- CPU, heap, native memory, tốc độ index, merge và trạng thái shard.
- Tỷ lệ lỗi query tiếng Việt, đặc biệt query có/không dấu.
- Lỗi khởi động node/plugin sau thay đổi hạ tầng.
- Khả năng truy vấn index cũ còn nguyên khi cần quay lui.

Nếu cần rollback, chuyển alias về v1 theo kế hoạch đã thử. **Không gỡ plugin khi index v2 còn phụ thuộc nó**, trừ khi đã đảm bảo node/index khác có thể phục vụ dữ liệu và toàn bộ cấu hình liên quan được xử lý. Quản trị plugin sai thứ tự có thể khiến node không khởi động hoặc index/shard không hoạt động như dự kiến.

## 14. Lab hướng dẫn ra quyết định cho một hệ thống cụ thể

Một dự án Java/Spring Data Elasticsearch cần tìm tài liệu tiếng Việt, chạy trên một trong ba môi trường: self-managed, Elastic Cloud Hosted hoặc Serverless.

### Bước 1 — Thu thập dữ kiện môi trường

~~~http
GET /
GET /_nodes/plugins
GET /_license
~~~

`GET /_license` có thể hỗ trợ quan sát license cluster trong các triển khai áp dụng API đó, **nhưng không đủ để kết luận** subscription của Elastic Cloud Hosted cho phép custom extension hay plugin cộng đồng hợp pháp. Cần xem console, hợp đồng và chính sách dịch vụ.

Điền bảng trước khi quyết định:

| Thuộc tính | Giá trị điền trong lab |
|---|---|
| Distribution và Elasticsearch version | ... |
| Hình thức triển khai | ... |
| Gói dịch vụ/quyền custom plugin | ... |
| JVM/OS/architecture | ... |
| Plugin/analyzer hiện có từng node | ... |
| Khả năng thay đổi cluster/config | ... |
| Giấy phép tokenizer/plugin/dependencies | ... |
| Yêu cầu relevance (ví dụ NDCG@10) | ... |

### Bước 2 — Tạo baseline

Chạy cấu hình index `vi-analysis-baseline-lab` ở mục 5, index ba document mẫu, rồi dùng `_analyze` và `multi_match`. Ghi lại token và danh sách top-k.

### Bước 3 — Đánh giá khả thi của plugin

Không vội cài. Với một candidate cụ thể:

1. Chỉ ra repo/tag/release và artifact được chọn.
2. Chứng minh artifact phù hợp Elasticsearch version, kiểu plugin API, JDK và OS.
3. Kiểm tra LICENSE/NOTICE/dependency/dictionary.
4. Kiểm tra hosting cho phép cài; nếu không, ghi phương án external segmenter.
5. Cài **trên staging**, chạy `_nodes/plugins` và `_analyze` với corpus đại diện.

### Bước 4 — So sánh hai giải pháp

| Query | Baseline top 3 | Plugin/external top 3 | Kết quả nhãn đúng | Giải thích chênh lệch |
|---|---|---|---|---|
| "co so du lieu" | Ghi thực tế | Ghi thực tế | ... | Khác biệt bỏ dấu/tách từ |
| "xử lý ngôn ngữ" | Ghi thực tế | Ghi thực tế | ... | Từ ghép/phrase |
| "lap trinh java" | Ghi thực tế | Ghi thực tế | ... | Kỹ thuật và tiếng Việt |
| "da nang" | Ghi thực tế | Ghi thực tế | ... | Ký tự đ và địa danh |
| "má" | Ghi thực tế | Ghi thực tế | ... | Tránh gộp nghĩa |

Với từng phương án, đo p95 search và tốc độ indexing đủ lâu trong điều kiện đại diện, không chỉ chạy một query thủ công.

### Bước 5 — Dọn index lab

~~~http
DELETE /vi-analysis-baseline-lab
DELETE /vi-presegmented-lab
~~~

Chỉ xóa **những index lab do bạn tạo** trong môi trường thử nghiệm. `vi-plugin-staging-lab` nếu đã tạo thì cần dọn riêng khi chắc chắn không có dữ liệu và không còn phụ thuộc cấu hình.

## 15. Lỗi phổ biến khi chọn analyzer hoặc plugin tiếng Việt

| Nhận định sai | Vì sao sai | Cách khắc phục |
|---|---|---|
| "Elasticsearch luôn có analyzer `vietnamese`" | Không được liệt kê trong danh sách built-in language analyzer đã đối chiếu | Kiểm tra docs và `_analyze` trên cluster thực |
| "ICU = Vietnamese word segmenter" | Unicode normalization khác phân đoạn từ ghép bằng ngôn ngữ học | Đánh giá tokenizer thật trên từ ghép |
| "Plugin ghi hỗ trợ 7.4+ nên chắc chắn chạy được 9.x" | README rộng không thay thế bản build/release cụ thể | Kiểm tra descriptor, API, test và version thật |
| "Cùng major là mọi plugin chạy được" | Ngoại lệ stable API không áp dụng cho plugin classic | Xác định loại plugin trước khi nâng version |
| "Plugin open source là không có nghĩa vụ giấy phép" | Plugin, tokenizer, dictionary, dependency có thể có giấy phép khác nhau | Làm inventory và legal review |
| "Chỉ cài plugin trên node ingest là đủ" | Shard/search/khởi động index có thể cần analyzer ở các node khác | Cài theo hướng dẫn trên tất cả node liên quan |
| "Serverless có REST API nên upload plugin được" | Quyền sử dụng API không đồng nghĩa có quyền chạy code trên node | Kiểm tra chính sách dịch vụ; dùng baseline/external |
| "Bỏ dấu luôn tăng chất lượng" | Tăng recall nhưng có thể giảm precision | Giữ nhánh gốc và nhánh folded, đo ranking |
| "Sửa analyzer thì index cũ tự đổi term" | Inverted index đã tạo không tự viết lại | Tạo index v2, reindex và chuyển alias |
| "Một query ra hit chứng minh plugin tốt" | Không phản ánh ranking, false positives và performance | Đánh giá bộ query có nhãn và tải thực |
| "Search-time tokenizer có thể khác index-time tùy ý" | Term không tương ứng có thể làm mất recall | Test hai pipeline `_analyze` và đồng bộ version |
| "Bản plugin chạy ở dev sẽ chạy tại Cloud Hosted" | Khác quyền cài, runtime, security policy và packaging | Kiểm tra deployment target trước |

## 16. Câu hỏi tự kiểm tra

1. Vì sao `standard` + `asciifolding` không đồng nghĩa với tách từ tiếng Việt?
2. Tách "cơ sở dữ liệu" thành sáu âm tiết hay ba từ ghép có thể ảnh hưởng phrase search như thế nào?
3. Khi nào multi-field `title` và `title.folded` hữu ích hơn gộp mọi thứ vào một analyzer?
4. `analysis-icu` giải quyết lớp vấn đề nào, và điều gì nó không bảo đảm cho tiếng Việt?
5. Hai plugin cùng cung cấp `vi_analyzer` có nhất thiết có cùng kết quả tokenization và license không?
6. Phân biệt plugin classic và plugin text analysis dùng stable plugin API khi nâng Elasticsearch patch/minor.
7. Ngoài Elasticsearch version, những yếu tố nào có thể khiến plugin không khởi động trên node?
8. Tại sao giấy phép của wrapper plugin không đủ để đánh giá tokenizer native và dữ liệu từ điển?
9. Elastic Cloud Hosted và Serverless khác self-managed ra sao về cài plugin?
10. Nếu không được phép cài plugin, cách dùng `title_segmented` yêu cầu điều gì ở cả ingest và query service?
11. Tại sao phải đo NDCG@k/Recall@k thay vì so trực tiếp giá trị `_score` của hai index?
12. Vì sao không nên gỡ plugin trước khi ngừng sử dụng index đang cần analyzer của nó?
13. Khi nâng cluster từ một major version sang major khác, cần xác minh lại những lớp tương thích nào?
14. Điều gì có thể khiến query "da nang" tìm không ra "Đà Nẵng" dù đã có `asciifolding`?

### Bài tập tình huống

Bạn phụ trách tìm kiếm tài liệu của công ty với khoảng 2 triệu document tiếng Việt. Cluster hiện chạy Elasticsearch trên một dịch vụ managed; chưa chắc tài khoản có quyền cài custom plugin. Nhóm sản phẩm đặt mục tiêu cải thiện truy vấn không dấu và từ ghép, nhưng đội bảo mật yêu cầu có SBOM và license review cho mọi thành phần ngoài.

Hãy chuẩn bị một **biên bản quyết định kỹ thuật** gồm:

1. Phiên bản/distribution/hosting/subscription đã xác minh bằng bằng chứng.
2. Hai baseline custom analyzer và cách đối chiếu token `_analyze`.
3. Một plugin tiếng Việt candidate với release cụ thể, ma trận compatibility, artifact, license/dependency và rủi ro hỗ trợ.
4. Phương án dự phòng tách từ ngoài nếu không được upload plugin.
5. Bộ query nhãn, chỉ số relevance, latency, indexing throughput và kích thước index.
6. Kế hoạch index v2, reindex, alias switch, rolling upgrade và rollback.
7. Quyết định cuối cùng cùng điều kiện phải kiểm tra lại khi nâng phiên bản Elasticsearch.

## 17. Tài liệu tham khảo và nguồn kiểm chứng

**Tài liệu Elastic chính thức:**

- [Language analyzers](https://www.elastic.co/docs/reference/text-analysis/analysis-lang-analyzer): danh sách language analyzer tiêu chuẩn.
- [Analysis plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins/analysis-plugins): plugin phân tích chính thức và plugin cộng đồng.
- [Elasticsearch plugins](https://www.elastic.co/docs/reference/elasticsearch/plugins): phân loại plugin, phương pháp quản lý.
- [Manage plugins — self-managed](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/self-managed/manage-plugins): cài đặt và khởi động node.
- [Elasticsearch plugin command](https://www.elastic.co/docs/reference/elasticsearch/command-line-tools/elasticsearch-plugin): version compatibility, cài và gỡ plugin.
- [Stable plugin API for text analysis](https://www.elastic.co/docs/extend/elasticsearch/creating-stable-plugins): phạm vi tương thích stable API.
- [ASCII folding token filter](https://www.elastic.co/docs/reference/text-analysis/analysis-asciifolding-tokenfilter): chuẩn hóa ký tự và `preserve_original`.
- [Plugins on Elastic Cloud Hosted](https://www.elastic.co/docs/deploy-manage/plugins-and-custom-configuration-files/elastic-cloud/add-plugins-extensions): plugin chính thức, custom extension và subscription.
- [Licenses and subscriptions](https://www.elastic.co/docs/deploy-manage/license): license theo hình thức triển khai.

**Repository cộng đồng để thẩm định, không phải chứng thực cho một phiên bản cụ thể:**

- [Duy Do — Elasticsearch Vietnamese Analysis](https://github.com/duydo/elasticsearch-analysis-vietnamese).
- [Sun Asterisk Research — Elasticsearch Analysis VI](https://github.com/sun-asterisk-research/elasticsearch-analysis-vi).

Các điều kiện tương thích, dịch vụ cloud và subscription có thể đổi theo bản phát hành. **Luôn đối chiếu release và hợp đồng hiện hành trước khi triển khai; không dựa vào bảng license/version lịch sử làm cam kết hỗ trợ.**

**Tiêu chí hoàn thành bài học:** Người học chứng minh được lựa chọn analyzer hoặc plugin tiếng Việt bằng tokenization test, quality metrics và ma trận kỹ thuật–giấy phép; giải thích rõ vì sao giải pháp tương thích với phiên bản/hình thức hosting đã chọn; xây được index thử và kế hoạch nâng cấp, reindex, alias switch, rollback an toàn. Không đánh dấu một plugin được chấp thuận cho production chỉ vì nó tạo ra token tiếng Việt trong một lần gọi `_analyze`.
