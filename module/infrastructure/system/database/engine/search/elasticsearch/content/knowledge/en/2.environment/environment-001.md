# Lựa chọn triển khai tự quản lý, Elastic Cloud và Serverless

Elasticsearch có thể chạy trên hạ tầng do đội ngũ tự quản lý, trên **Elastic Cloud Hosted** hoặc dưới dạng **Elastic Cloud Serverless**. Cả ba đều phục vụ các bài toán lập chỉ mục document, tìm kiếm toàn văn, Query DSL, relevance scoring, aggregation và những tính năng tìm kiếm vector được hỗ trợ. Điểm khác biệt lớn nhất nằm ở **ai quản lý tài nguyên**, **mức độ kiểm soát cấu hình**, **cách mở rộng hệ thống** và **trách nhiệm vận hành**.

Bài học thuộc chương **Môi trường** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Mục tiêu là chọn được môi trường phù hợp trước khi đi sâu vào mapping, analyzer, Query DSL, shard, bảo mật, sao lưu và tích hợp Java/Spring Data Elasticsearch.

## 1. Ba mô hình triển khai là gì?

### 1.1. Tự quản lý (self-managed Elasticsearch)

Đội ngũ tự cài và vận hành Elasticsearch trên máy vật lý, VM, container hoặc Kubernetes. Có thể triển khai trong trung tâm dữ liệu riêng hoặc trên một nhà cung cấp hạ tầng đám mây. Dùng VM trên cloud **không đồng nghĩa** với dịch vụ Elasticsearch được quản lý: nếu đội ngũ vẫn cài bản phân phối, phân bổ node, cấu hình cluster và nâng cấp, đó vẫn là mô hình tự quản lý.

Các trách nhiệm chủ yếu:

- Thiết kế cluster: số node, vai trò node, vùng lỗi, shard và replica.
- Cài đặt, cấu hình, nâng cấp phiên bản, quản lý hệ điều hành/JVM và tài nguyên.
- Thiết lập TLS, xác thực, phân quyền, secrets và bảo vệ kết nối mạng.
- Giám sát sức khỏe cluster, độ trễ tìm kiếm, hàng đợi ghi, mức sử dụng disk/heap.
- Thiết kế snapshot repository, lịch sao lưu, quy trình khôi phục và phương án dự phòng.

**Phù hợp khi:** có yêu cầu hạ tầng tại chỗ, vị trí dữ liệu đặc thù, cần tùy chỉnh sâu hoặc đã có đội ngũ đủ năng lực vận hành hệ thống phân tán.

**Đổi lại:** đội ngũ chịu trách nhiệm cả lúc cluster gặp lỗi, ví dụ node hỏng, disk đầy, phân bổ shard bị kẹt hoặc mất vùng khả dụng.

### 1.2. Elastic Cloud Hosted

**Elastic Cloud Hosted** là dịch vụ Elasticsearch được quản lý, trong đó Elastic cung cấp môi trường vận hành và các khả năng quản lý deployment. Người dùng vẫn có những lựa chọn về cấu hình deployment, dung lượng tài nguyên, vị trí triển khai, phiên bản trong phạm vi được hỗ trợ và một phần cấu trúc tài nguyên.

Nhà cung cấp xử lý nhiều công việc cơ sở hạ tầng và cung cấp công cụ quản lý; đội ngũ ứng dụng tiếp tục chịu trách nhiệm về dữ liệu, mapping, truy vấn, cấp quyền truy cập, tính đúng đắn của index và các thiết lập mà dịch vụ cho phép điều chỉnh.

**Phù hợp khi:** cần giảm công sức vận hành nhưng vẫn muốn chủ động hơn trong việc lựa chọn cấu hình, theo dõi topology, xử lý shard, cấu hình vòng đời dữ liệu hoặc lập kế hoạch nâng cấp.

**Lưu ý:** không mặc định mọi plugin, tùy chọn JVM hoặc truy cập hệ điều hành đều được cung cấp. Khả năng này phụ thuộc dịch vụ và gói sử dụng.

### 1.3. Elastic Cloud Serverless

**Elastic Cloud Serverless** cung cấp Elasticsearch theo mô hình trừu tượng hóa hạ tầng hơn nữa: nhóm phát triển tập trung vào project, document, index, API và workload; dịch vụ tự quản lý phần lớn việc cấp phát và mở rộng tài nguyên ở phía sau. Trong ngữ cảnh bài này, *Serverless* chỉ **Elastic Cloud Serverless**, không phải việc tự chạy Elasticsearch trong một hàm serverless hay một sản phẩm tìm kiếm khác có tên tương tự.

Serverless thường được cân nhắc khi nhu cầu thay đổi mạnh hoặc nhóm muốn giảm tối đa việc lựa chọn node, phân bổ dung lượng cluster và xử lý các chi tiết vận hành hạ tầng.

**Phù hợp khi:** ứng dụng sử dụng các API/tính năng được Serverless hỗ trợ, muốn triển khai nhanh và ưu tiên tự động mở rộng theo tải.

**Lưu ý:** Serverless không trao toàn bộ quyền điều chỉnh node, shard, plugin hay thiết lập cấp cluster như mô hình tự quản lý. Tập API, phương án quản lý vòng đời dữ liệu, tùy chọn kết nối, vùng triển khai và cách tính phí có thể khác Hosted. Cần kiểm tra tính năng thực tế trước khi chuyển một ứng dụng đã xây trên Hosted hoặc self-managed sang Serverless.

## 2. So sánh theo tiêu chí kiến trúc

| Tiêu chí | Tự quản lý | Elastic Cloud Hosted | Elastic Cloud Serverless |
|---|---|---|---|
| Ai vận hành hạ tầng | Đội ngũ sở hữu hệ thống | Elastic quản lý nền tảng và deployment; đội ngũ quản lý cấu hình được cung cấp | Elastic quản lý phần lớn hạ tầng và khả năng mở rộng |
| Quyền chọn node, topology | Rộng nhất | Có lựa chọn cấu hình trong phạm vi dịch vụ | Phần lớn được trừu tượng hóa |
| Shard/replica và tuning | Chủ động nhất | Vẫn có nhiều công cụ/chỉ số để tối ưu | Không nên giả định có đầy đủ thao tác quản trị shard/node |
| Nâng cấp | Tự lập kế hoạch và thực hiện | Quản lý theo cơ chế, phiên bản và lịch hỗ trợ của dịch vụ | Nền tảng quản lý thay đổi phía dịch vụ; kiểm tra tương thích API |
| Plugin/tùy chỉnh sâu | Có thể, tùy bản phân phối/giấy phép và môi trường | Hạn chế theo dịch vụ | Hạn chế hơn, cần xác minh cụ thể |
| Elasticity | Tự thiết kế và tự động hóa | Có công cụ thay đổi quy mô và khả năng autoscaling tùy cấu hình | Dịch vụ tự điều chỉnh tài nguyên theo workload và cơ chế của sản phẩm |
| Sao lưu/khôi phục | Tự triển khai và thử phục hồi | Có cơ chế snapshot/restore do dịch vụ cung cấp | Cơ chế bảo vệ dữ liệu và phục hồi phụ thuộc khả năng được công bố cho Serverless |
| Bảo mật | Tự xây dựng toàn bộ | Dùng tính năng nền tảng và cấu hình quyền truy cập | Dùng mô hình quyền truy cập, endpoint và network được Serverless hỗ trợ |
| Chi phí | Máy chủ, storage, network, vận hành, hỗ trợ | Tài nguyên deployment, storage, lưu lượng và dịch vụ liên quan | Tài nguyên/sử dụng theo cách tính phí của Serverless, có thể có mức cơ sở |
| Tốc độ bắt đầu | Phụ thuộc năng lực hạ tầng | Nhanh, qua bảng điều khiển/API | Nhanh, ít quyết định hạ tầng ban đầu |

**Đọc bảng đúng cách:** “được quản lý” không có nghĩa là không còn trách nhiệm. Cả ba mô hình đều yêu cầu đội ngũ ứng dụng thiết kế mapping, analyzer, chiến lược index, truy vấn, quyền của tài khoản ứng dụng và kế hoạch xử lý lỗi nghiệp vụ.

## 3. Tiêu chí lựa chọn quan trọng

### 3.1. Yêu cầu kiểm soát hạ tầng và tuân thủ

Hãy xác định rõ dữ liệu có bắt buộc ở trung tâm dữ liệu của tổ chức hay không, có bị giới hạn về khu vực lưu trữ/xử lý không, và ứng dụng có cần endpoint riêng, kết nối mạng riêng hoặc tích hợp cơ chế bảo mật hiện có hay không.

- Nếu bắt buộc cài đặt trong hạ tầng nội bộ hoặc cần truy cập cấp máy chủ, tự quản lý thường là ứng viên chính.
- Nếu được phép dùng dịch vụ cloud nhưng vẫn cần chủ động cấu hình Elasticsearch, cân nhắc Hosted.
- Nếu có thể vận hành theo mô hình project và tính năng Serverless đáp ứng yêu cầu dữ liệu, cân nhắc Serverless.

Không mặc định một mô hình được chấp thuận về tuân thủ chỉ vì nó có tên “cloud” hay “serverless”. Phải xác minh region, nơi xử lý dữ liệu, thời hạn lưu giữ, network, logs và điều khoản phù hợp với chính sách tổ chức.

### 3.2. Loại workload và mô hình truy cập

Một cụm Elasticsearch có thể phục vụ những đặc tính tải khác nhau:

| Workload | Câu hỏi cần trả lời | Ý nghĩa khi chọn môi trường |
|---|---|---|
| Tìm kiếm sản phẩm | Lượng tìm kiếm mỗi giây, p95 latency, độ cập nhật giá/tồn kho? | Cần kiểm tra latency, khả năng mở rộng truy vấn, refresh và relevance |
| Log và sự kiện | Số document/giây, tốc độ tăng dữ liệu, thời gian lưu? | Storage, ingest pipeline, lifecycle và chi phí dữ liệu giữ lâu quyết định kiến trúc |
| Analytics | Aggregation lớn, nhiều truy vấn đồng thời, dữ liệu nhiều thời kỳ? | Đo memory/CPU, thời gian chạy aggregation, giới hạn và quota |
| Vector/semantic search | Số vector, số chiều, phương pháp kNN, yêu cầu lọc? | Xác minh hỗ trợ dense vector, vector index, truy vấn kết hợp và chi phí |
| Hệ thống nội bộ ít tải | Số người dùng nhỏ, lượng dữ liệu ổn định? | Đơn giản vận hành và chi phí tối thiểu có thể quan trọng hơn khả năng scale cực lớn |

Đừng chọn Serverless chỉ vì tải “khó đoán”. Nếu ứng dụng dùng API chưa được hỗ trợ hoặc cần tuning mà Serverless không cho phép, lợi ích tự động mở rộng không giải quyết được hạn chế tương thích.

### 3.3. Kiểm soát phiên bản và tính năng

Một hệ thống cũ có thể phụ thuộc vào script, analyzer đặc thù, plugin, một cấu hình ILM, snapshot repository, cross-cluster search hoặc API quản trị. Trước khi chọn môi trường, lập danh sách **tính năng đang dùng** và kiểm tra khả năng hỗ trợ ở từng lựa chọn.

Đặc biệt cần kiểm tra:

1. Kiểu field và mapping: text, keyword, date, nested, dense_vector.
2. Analyzer, tokenizer, token filter, synonym và plugin phân tích ngôn ngữ.
3. Index template, data stream, ingest pipeline và phương thức cập nhật document.
4. Query DSL, aggregation, full-text scoring, hybrid/vector search.
5. Lifecycle, snapshot/restore, reindex, API quản trị index và cluster.
6. Cơ chế xác thực, API key, quyền truy cập, network và client tương thích.
7. Phiên bản Java client/Spring Data Elasticsearch tương thích với API của dịch vụ.

Ví dụ, nếu nghiệp vụ tiếng Việt cần analyzer do nhóm tự cài plugin, đó là một ràng buộc đáng kể đối với Hosted/Serverless. Nếu chỉ cần các analyzer và bộ lọc được môi trường hỗ trợ sẵn, không nhất thiết phải tự quản lý.

### 3.4. Chi phí sở hữu thực tế

So sánh chi phí trên cùng workload và cùng mục tiêu chất lượng dịch vụ. Một cách lập ngân sách là:

**TCO = tài nguyên xử lý + lưu trữ + snapshot/backup + network/egress + hỗ trợ + công vận hành + rủi ro/sự cố.**

Các câu hỏi phải đưa vào thử nghiệm:

- Mức dữ liệu ban đầu là bao nhiêu và tăng bao nhiêu mỗi tháng?
- Giữ dữ liệu trong bao lâu? Có cần nhiều loại storage hoặc chính sách xóa?
- Tải cao điểm gấp bao nhiêu lần tải trung bình? Có giờ thấp điểm kéo dài không?
- Tỷ lệ ghi so với đọc, kích thước document và số truy vấn aggregation/vector thế nào?
- Phí kết nối liên vùng, lưu lượng ra ngoài, snapshot, logs hay tài nguyên tối thiểu có ảnh hưởng lớn không?
- Ai trực sự cố, xử lý nâng cấp, tuning và diễn tập phục hồi?

Serverless **không đương nhiên rẻ nhất**; self-managed **không đương nhiên rẻ nhất** dù đã có máy chủ; Hosted **không đương nhiên đắt hơn** khi tính thời gian vận hành. Hãy chạy workload đại diện và dùng bảng giá/chính sách hiện hành của nhà cung cấp để tính TCO.

## 4. Quyết định theo luồng

~~~mermaid
flowchart TD
    A["Xác định tính năng, SLO và ràng buộc dữ liệu"] --> B{"Bắt buộc on-premise hoặc tùy chỉnh hệ thống sâu?"}
    B -- "Có" --> C["Ưu tiên self-managed"]
    B -- "Không" --> D{"Cần kiểm soát topology, shard, phiên bản hoặc cấu hình deployment?"}
    D -- "Có" --> E["Đánh giá Elastic Cloud Hosted"]
    D -- "Không" --> F{"Toàn bộ API và vận hành cần dùng được Serverless hỗ trợ?"}
    F -- "Có" --> G["Thử nghiệm Elastic Cloud Serverless"]
    F -- "Không" --> E
    C --> H["PoC, đo SLO, TCO, kiểm thử phục hồi"]
    E --> H
    G --> H
    H --> I["Chọn mô hình đạt yêu cầu với chi phí và rủi ro chấp nhận được"]
~~~

Luồng này tạo **danh sách ứng viên**, không thay thế thử nghiệm thực tế. Ví dụ Hosted và Serverless đều có thể hợp lý cho một hệ thống tìm kiếm sản phẩm nếu chỉ dùng API phổ biến. Quyết định cuối cùng cần số đo truy vấn và ingest, giới hạn chi phí, yêu cầu bảo mật và kế hoạch vận hành.

## 5. Kiến trúc mẫu và ranh giới trách nhiệm

### 5.1. Tự quản lý: ứng dụng trực tiếp vào cluster do mình vận hành

~~~text
Ứng dụng Java/Spring Boot
          |
     HTTPS + API key
          |
     Load balancer / endpoint
          |
  Elasticsearch cluster
  [node A] [node B] [node C]
          |
   Persistent storage
          |
   Snapshot repository
~~~

Với production, thường cần nhiều node/vùng lỗi, replica hợp lý và storage bền vững. Phải theo dõi heap, disk watermarks, shard allocation, indexing pressure, thread pool rejection và các biểu đồ latency. Mô hình *một node chạy Docker* chỉ phù hợp để học hoặc thử nghiệm đơn giản, không đại diện cho độ sẵn sàng production.

### 5.2. Elastic Cloud Hosted: ứng dụng đến endpoint được quản lý

~~~text
Ứng dụng Java/Spring Boot
          |
      HTTPS / private networking (nếu hỗ trợ)
          |
   Elastic Cloud Hosted endpoint
          |
   Deployment được quản lý
          |
  Index + shard + replica + data lifecycle
~~~

Đội ngũ vẫn quyết định chiến lược index, mapping, số lượng shard/replica trong phạm vi API dịch vụ hỗ trợ, cấu hình mở rộng thích hợp và cảnh báo hiệu năng. Hosted giúp giảm công việc quản lý máy chủ nhưng không tự sửa mọi truy vấn chậm hoặc mapping sai.

### 5.3. Elastic Cloud Serverless: làm việc qua project và API

~~~text
Ứng dụng Java/Spring Boot
          |
  HTTPS + API key / network policy
          |
   Elastic Cloud Serverless endpoint
          |
   Search / index / aggregation APIs
          |
  Tài nguyên nền tảng được dịch vụ quản lý
~~~

Ở đây cần tránh thiết kế phụ thuộc vào khả năng SSH, đổi JVM option, phân bố node thủ công hoặc API quản trị cluster vốn có ở self-managed. Tối ưu vẫn quan trọng: document lớn, mapping không phù hợp, truy vấn quét quá rộng hoặc aggregation tốn kém vẫn gây độ trễ và chi phí.

## 6. Thực hành kiểm chứng ba môi trường bằng cùng một workload

Mục đích lab là so sánh **hành vi ứng dụng** qua endpoint Elasticsearch. Mỗi môi trường cần một endpoint HTTPS, API key với quyền tối thiểu cho index lab, và chính sách network cho phép máy chạy thử kết nối. Trong ví dụ dùng biến môi trường để không đặt credential vào mã nguồn:

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
~~~

> Lưu ý: địa chỉ trên chỉ là placeholder. Đừng commit API key, in key vào log hoặc nhúng khóa production vào tài liệu. Với môi trường self-managed, trước khi thử cần cấu hình TLS và xác thực phù hợp.

### 6.1. Tạo index với mapping tường minh

~~~bash
curl --silent --show-error --request PUT "$ES_URL/lab_products" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "name":      { "type": "text" },
        "brand":     { "type": "keyword" },
        "price":     { "type": "float" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

Mapping được xác định trước giúp kết quả truy vấn và aggregation nhất quán giữa các lần chạy. Tên trường *brand* kiểu keyword phù hợp để phân nhóm theo hãng; *name* kiểu text phù hợp cho full-text query. Ví dụ sử dụng analyzer mặc định; tìm kiếm tiếng Việt thực tế cần đo chất lượng tokenization và cân nhắc analyzer phù hợp **được môi trường hỗ trợ**.

### 6.2. Ghi document kiểm thử

~~~bash
curl --silent --show-error --request PUT "$ES_URL/lab_products/_doc/1?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1250000,
    "available": true
  }'
~~~

Tham số *refresh=wait_for* dùng trong lab để đợi document có thể được tìm kiếm; không nên ép refresh cho từng thao tác ghi trong pipeline tải cao mà chưa đánh giá tác động throughput và latency.

### 6.3. Chạy Query DSL có filter và aggregation

~~~bash
curl --silent --show-error --request POST "$ES_URL/lab_products/_search" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "size": 10,
    "query": {
      "bool": {
        "must": [
          { "match": { "name": "Bluetooth" } }
        ],
        "filter": [
          { "term": { "available": true } }
        ]
      }
    },
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand", "size": 10 }
      }
    }
  }'
~~~

Kết quả mong đợi: document có *Bluetooth* trong trường *name* và *available=true* xuất hiện trong *hits*; *aggregations.by_brand* thống kê số document theo hãng. Bài lab chứng minh API ứng dụng hoạt động, **chưa chứng minh** môi trường đáp ứng quy mô production.

### 6.4. Chuyển từ “chạy được” sang “đạt yêu cầu”

Dùng tập dữ liệu đại diện và công cụ tải thích hợp để thực hiện thêm các phép đo:

| Phép đo | Ghi nhận | Vì sao quan trọng |
|---|---|---|
| Indexing | documents/giây, lỗi, thời gian dữ liệu xuất hiện trong search | Biết khả năng ingest và tính kịp thời |
| Search | p50/p95/p99 latency, throughput, tỷ lệ lỗi | Đối chiếu SLO của API |
| Aggregation | Latency, memory/compute usage được dịch vụ công bố | Xác định truy vấn phân tích tốn tài nguyên |
| Vector search | Recall/chất lượng, latency, kích thước index, throughput | Đánh giá tính năng embedding/kNN nếu có dùng |
| Scale | Thời gian và hành vi khi tải tăng/giảm | Tránh quyết định chỉ từ một điểm đo |
| Khả dụng | Ứng xử khi endpoint lỗi, timeout, 429, failover | Chuẩn bị retry/backoff và circuit breaker |
| Chi phí | Hóa đơn hoặc usage tương ứng thời gian chạy + storage | So sánh TCO trên tải giống nhau |

Không dùng chính môi trường production để phát sinh dữ liệu thử gây ảnh hưởng người dùng. Với Elasticsearch, nhiều quyết định hiệu năng còn phụ thuộc kích thước shard, dữ liệu thực tế, cache, analyzer và cách viết Query DSL.

## 7. Ba kịch bản quyết định

### Kịch bản A: Dữ liệu bắt buộc ở hạ tầng nội bộ

Một hệ thống nghiệp vụ phải lưu document trong trung tâm dữ liệu riêng, dùng network kín và có đội vận hành chịu trách nhiệm theo dõi Elasticsearch. **Self-managed** là lựa chọn tự nhiên. Thiết kế cần tính tới cluster nhiều vùng lỗi, sao lưu tách biệt, TLS, phân quyền và quy trình thay node. Chi phí nguồn lực vận hành phải được đưa vào kế hoạch.

### Kịch bản B: Tìm kiếm thương mại điện tử cần tuning và kiểm soát nâng cấp

Ứng dụng Java/Spring Boot tìm kiếm sản phẩm, kết hợp full-text, filter, relevance tuning, aggregation và có thể thêm vector search. Đội kỹ thuật muốn quản lý mapping/analyzer, lifecycle, cấu hình deployment và chủ động thử phiên bản mới trước khi nâng cấp. **Elastic Cloud Hosted** là ứng viên mạnh vì cân bằng giữa khả năng kiểm soát và mức độ được quản lý. Vẫn nên PoC với Serverless nếu những API cụ thể đều được hỗ trợ và việc tự mở rộng đem lại lợi ích rõ rệt.

### Kịch bản C: Ứng dụng mới, tải biến thiên, đội hạ tầng nhỏ

Một ứng dụng thu thập document và phục vụ search API, tăng tải theo từng đợt, không cần plugin riêng hay can thiệp node/shard. **Elastic Cloud Serverless** đáng được thử nghiệm đầu tiên, với điều kiện kiểm chứng analyzer, lifecycle, security, vector search và giới hạn API thực tế. Hãy đo chi phí lúc tải thấp lẫn cao; nếu ràng buộc API hoặc chi phí không phù hợp, Hosted là phương án thay thế cần kiểm tra.

## 8. Các vấn đề vận hành không được bỏ qua

### 8.1. Bảo mật và kết nối

Dù sử dụng mô hình nào, ứng dụng nên kết nối bằng HTTPS, dùng API key hoặc phương thức xác thực được hỗ trợ, phân quyền theo nguyên tắc tối thiểu và quản lý secrets qua hệ thống chuyên dụng. Tách quyền của người quản trị, pipeline ghi dữ liệu và ứng dụng chỉ tìm kiếm. Kiểm tra khả năng giới hạn IP, network riêng, audit logs và quy định truy cập theo môi trường.

Khi tích hợp với **Java Elasticsearch Client** hoặc **Spring Data Elasticsearch**, cần dùng client/phiên bản API tương thích với endpoint, cấu hình timeout, connection pooling, retry có giới hạn và logging không lộ dữ liệu nhạy cảm. Đừng giả định tất cả API quản trị cluster đều có trên Serverless chỉ vì các API tìm kiếm giống nhau.

### 8.2. Sao lưu và khả năng khôi phục

Khả năng lưu dữ liệu bền vững không tự thay thế được một kế hoạch phục hồi sau thao tác xóa nhầm hoặc sự cố dữ liệu. Với self-managed, đội ngũ cần thiết kế snapshot repository, chính sách retention, quyền truy cập và diễn tập restore. Với Hosted hoặc Serverless, hãy kiểm tra rõ cơ chế backup/restore, RPO, RTO và trách nhiệm của nhà cung cấp thay vì suy ra rằng cùng một lệnh snapshot có mặt trên cả ba.

Đối với dữ liệu có nguồn gốc ở hệ thống khác như PostgreSQL hoặc object storage, cần quyết định Elasticsearch là hệ thống lưu trữ chính hay một chỉ mục có thể tái tạo. Nếu Elasticsearch chỉ là search index, kế hoạch reindex từ nguồn dữ liệu chuẩn có thể là một phần quan trọng của chiến lược phục hồi.

### 8.3. Theo dõi lỗi và hiệu năng

Lỗi *401/403* thường liên quan xác thực hoặc quyền; *400* có thể do mapping/query; *404* có thể do sai đường dẫn hoặc index; *429* có thể báo tình trạng giới hạn tài nguyên hay yêu cầu. Cần đọc nội dung phản hồi thực tế và telemetry của môi trường, không quy mọi lỗi về “cluster yếu”.

Với self-managed và Hosted, có thể cần theo dõi thêm heap, disk, shard health, allocation và queue/rejection. Với Serverless, tập trung vào các metrics hiệu năng, usage và quota mà dịch vụ cung cấp. Từ các chỉ số đó, thiết kế cảnh báo bám sát SLO ứng dụng: ví dụ p95 search latency, indexing lag và error rate.

### 8.4. Di chuyển giữa các mô hình

Không giả định có thể di chuyển bằng một bước snapshot/restore giống hệt giữa mọi mô hình. Hãy kiểm chứng phương án được hỗ trợ, có thể gồm reindex, dữ liệu xuất/nhập, pipeline ingest hoặc snapshot khi tương thích. Lập kế hoạch cho mapping/index template, analyzer, quyền truy cập, alias, data stream, lifecycle và chuyển endpoint ở ứng dụng.

Thực hiện thử nghiệm trên dữ liệu mẫu, xác nhận số document và chất lượng kết quả search, đo độ trễ, sau đó mới lên kế hoạch cắt chuyển với cơ chế quay lại phù hợp.

## 9. Checklist trước khi chốt môi trường

- [ ] Đã xác định mục tiêu: số document, tốc độ tăng, throughput và p95/p99 latency.
- [ ] Đã liệt kê API, mapping, analyzer, Query DSL, aggregation và vector search bắt buộc.
- [ ] Đã xác minh vùng dữ liệu, quyền truy cập, endpoint, network và yêu cầu tuân thủ.
- [ ] Đã đối chiếu các tính năng **thực sự được hỗ trợ** của mô hình/region/phiên bản dự kiến.
- [ ] Đã thử ingest, search, truy vấn nặng và tải tăng/giảm trên dữ liệu đại diện.
- [ ] Đã đánh giá kế hoạch backup, restore, xóa nhầm, migration và khả năng phục hồi.
- [ ] Đã so sánh chi phí toàn phần, gồm tài nguyên tối thiểu, lưu trữ, traffic và vận hành.
- [ ] Đã kiểm tra Java/Spring Data Elasticsearch, secrets, TLS và xử lý lỗi ở ứng dụng.

## 10. Tự kiểm tra kiến thức

1. Vì sao chạy Elasticsearch trên VM của AWS/Azure/GCP vẫn có thể là *self-managed*?
2. Một tổ chức cần plugin tùy chỉnh và quyền truy cập cấu hình máy chủ nên kiểm tra mô hình nào trước?
3. Vì sao cùng một truy vấn Query DSL chạy được ở Hosted và Serverless chưa đủ để chứng minh khả năng di chuyển?
4. Trong tình huống tải biến thiên, phải đo những gì trước khi kết luận Serverless tiết kiệm chi phí?
5. Với hệ thống tìm kiếm sản phẩm bằng Spring Boot, ai chịu trách nhiệm nếu mapping sai hoặc relevancy kém khi dùng Hosted?
6. Khác biệt giữa snapshot/restore và reindex từ dữ liệu nguồn là gì? Khi nào mỗi cách hữu ích?

**Kết luận thực hành:** chọn môi trường theo yêu cầu ứng dụng, khả năng API, quyền kiểm soát, SLO và chi phí toàn phần. *Self-managed* tối đa quyền điều khiển và trách nhiệm; *Elastic Cloud Hosted* cân bằng mức kiểm soát và vận hành được quản lý; *Elastic Cloud Serverless* giảm quyết định hạ tầng nhưng cần xác minh tương thích và chi phí theo workload. Kết quả PoC trên dữ liệu thật là bằng chứng quan trọng nhất để chốt lựa chọn.
