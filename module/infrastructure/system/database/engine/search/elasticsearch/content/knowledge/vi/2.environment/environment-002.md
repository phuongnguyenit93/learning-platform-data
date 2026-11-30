# Đối chiếu phiên bản, giấy phép và phạm vi tính năng Elasticsearch

Elasticsearch là công cụ lưu trữ, lập chỉ mục, tìm kiếm và phân tích dữ liệu document phân tán. Trước khi học mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard hay tích hợp Java/Spring Data Elasticsearch, cần xác định **đúng phiên bản**, **đúng giấy phép** và **đúng môi trường triển khai**. Cùng một cú pháp API có thể được tài liệu mô tả nhưng chưa khả dụng trên cluster thực tế do phiên bản, gói thuê bao hoặc loại hình triển khai.

Trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, bài này giúp bạn:

1. Phân biệt phiên bản sản phẩm, giấy phép mã nguồn, giấy phép bản phân phối và cấp tính năng.
2. Chọn nhánh Elasticsearch phù hợp để học, thiết kế ứng dụng và nâng cấp.
3. Biết những nhóm tính năng thường dùng được với gói Basic và những nhóm phải kiểm tra quyền sử dụng.
4. Tự đối chiếu trạng thái cluster bằng API trước khi viết code hoặc áp dụng ví dụ trong tài liệu.

> **Mốc tham chiếu: 29/11/2026.** Bản Elasticsearch tự quản lý được Elastic công bố mới nhất tại thời điểm này là **9.5.7**, phát hành **23/11/2026**. Bảng giấy phép và ma trận tính năng có thể thay đổi; mọi quyết định cho môi trường thực tế cần đối chiếu lại tài liệu chính thức tại thời điểm triển khai.

## 1. Đối chiếu bốn trục độc lập

| Trục cần kiểm tra | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Phiên bản sản phẩm** | Elasticsearch đang chạy bản nào? API và định dạng index nào được hỗ trợ? | `8.19.x`, `9.5.7` |
| **Giấy phép mã nguồn/bản phân phối** | Quyền sử dụng, sửa đổi, phân phối phần mềm đến từ điều khoản nào? | AGPLv3, SSPL, ELv2; bản phát hành mặc định theo Elastic License |
| **Cấp tính năng (subscription/license tier)** | Cluster có quyền sử dụng tính năng nâng cao không? | Basic, trial, Platinum, Enterprise |
| **Mô hình triển khai** | Ai quản lý node, shard, nâng cấp, backup và tính tiền? | Self-managed, Elastic Cloud Hosted, Serverless |

Không suy luận từ một trục sang trục khác. Chẳng hạn, mã nguồn có phần được cung cấp dưới AGPLv3 **không** có nghĩa bản phân phối tải từ Elastic mang toàn bộ giấy phép AGPLv3; có quyền sử dụng Basic **không** có nghĩa mọi chức năng machine learning đều miễn phí; chạy Elasticsearch 9.x **không** có nghĩa Serverless cho phép quản trị shard giống self-managed.

## 2. Phiên bản Elasticsearch và khả năng tương thích

### 2.1. Hiểu cách đọc số phiên bản

Thông thường, số hiệu được viết theo dạng `MAJOR.MINOR.PATCH`:

- **Major** (`8` → `9`): có thể có thay đổi không tương thích, API hoặc cấu hình bị loại bỏ; phải đọc hướng dẫn nâng cấp.
- **Minor** (`9.4` → `9.5`): thường bổ sung tính năng và cải tiến; vẫn cần đọc release notes, deprecations và compatibility.
- **Patch** (`9.5.6` → `9.5.7`): chủ yếu sửa lỗi hoặc bảo mật; nên chọn bản vá được hỗ trợ mới nhất của nhánh mục tiêu.

Đây là cách diễn giải để quản lý phiên bản, **không phải cam kết rằng mọi thay đổi đều tuân thủ SemVer một cách tuyệt đối**. Một số bản phát hành thuộc các nhánh khác nhau có thể được phát hành không theo thứ tự số hiệu; lộ trình nâng cấp phải tuân theo hướng dẫn của Elastic.

| Nhánh | Vai trò trong bài học | Lưu ý sử dụng |
|---|---|---|
| `7.17.x` | Nhận diện hệ thống cũ, kịch bản di chuyển | Không dùng API/cấu hình 7.x làm mặc định cho project 9.x. Khi nâng lên 9.x phải đi qua nhánh 8.x được hỗ trợ. |
| `8.19.x` | Nhánh 8.x cuối, bước đệm lên 9.1+ | Rà soát deprecated API, dữ liệu index cũ và chạy Upgrade Assistant. |
| `9.0.x` | Major 9 ban đầu | Có ngoại lệ cho phép nâng từ `8.18.x` lên `9.0.x` theo hướng dẫn tương ứng. |
| `9.5.7` | Mốc phát hành self-managed mới nhất vào 29/11/2026 | Phù hợp làm mốc tham khảo cho lab mới nếu môi trường, plugin và client đáp ứng yêu cầu. |

### 2.2. Quy tắc nâng cấp đáng nhớ

Khi nâng từ Elasticsearch 8.x lên **9.1.0 trở lên**, cluster cần ở **8.19.x** trước khi nâng major. Riêng đường lên **9.0.x** có hỗ trợ bắt đầu từ **8.18.x** theo điều kiện được công bố. Từ 7.17 lên 9.x cần thực hiện hai chặng nâng cấp, thông qua 8.19.x. Không hỗ trợ downgrade một cluster đã nâng lên bản cao hơn về bản thấp hơn.

```text
Hệ thống 7.17  →  8.19.x  →  9.5.x
Hệ thống 8.18  →  8.19.x  →  9.5.x
Hệ thống 8.18  →  9.0.x   (ngoại lệ riêng cho 9.0)
```

Trước khi nâng:

1. Kiểm tra bản nguồn, bản đích và **đường nâng cấp chính thức**, kể cả thứ tự thời điểm phát hành.
2. Đọc breaking changes, deprecation logs; chạy **Upgrade Assistant** của Kibana khi áp dụng.
3. Kiểm tra các index tạo từ phiên bản quá cũ, yêu cầu reindex, plugin, cấu hình và phương án snapshot/restore.
4. Thử trong staging với truy vấn thật, đối chiếu mapping, analyzer, kết quả search, ứng dụng Java và quy trình rollback bằng phục hồi/migration đã chuẩn bị. Đừng coi downgrade là kế hoạch rollback.

### 2.3. Tương thích Elastic Stack và ứng dụng Java

Với các thành phần Elastic Stack cùng đợt cài mới (Elasticsearch, Kibana, Logstash, Beats...), hướng dẫn cài đặt của Elastic yêu cầu **cùng phiên bản**; chỉ áp dụng khác phiên bản khi có ngoại lệ tương thích được tài liệu xác nhận. Node trong cluster và các thành phần đang rolling upgrade cũng phải tuân theo quy tắc riêng.

Elasticsearch server đi kèm **JVM đã đóng gói**; nên sử dụng JVM này khi tự vận hành. Không suy ra rằng phải cài JDK 27 cho ứng dụng Java chỉ vì một bản vá server dùng JDK 27. Đó là hai tiến trình và hai ma trận tương thích khác nhau.

Với ứng dụng:

- **Elasticsearch Java API Client**: ưu tiên client cùng **major `9.x`** cho server `9.x` và kiểm tra minor khi muốn dùng API mới. Tài liệu client yêu cầu Java **17 trở lên**. Đừng dùng thư viện cũ `RestHighLevelClient` làm lựa chọn mặc định cho project mới.
- **Client 8.x gọi server 9.x**: có cơ chế REST API compatibility giúp nâng cấp theo giai đoạn; cơ chế này chủ yếu bảo toàn định dạng request/response cho những trường hợp được hỗ trợ, **không đảm bảo mọi khác biệt hành vi hoặc tính năng mới**.
- **Spring Data Elasticsearch**: kiểm tra bảng tương thích Spring Data release train, Elasticsearch và Spring Framework cùng BOM của Spring Boot. Chẳng hạn, tài liệu Spring Data tại mốc tham chiếu liệt kê dòng `6.2.x` (release train `2026.1`) gắn với Elasticsearch `9.5.x`; không tự gán một phiên bản Spring Data bất kỳ cho server 9.x.

## 3. Giấy phép mã nguồn khác với quyền dùng tính năng

### 3.1. Lịch sử giấy phép cần biết

| Thời điểm/dòng sản phẩm | Ý nghĩa |
|---|---|
| Trước thay đổi tại `7.11` | Từng có phần mã nguồn và bản phân phối Elasticsearch theo Apache License 2.0. |
| Từ `7.11` (2021) | Elastic ngừng phát hành bản Elasticsearch Apache 2.0 chính thức; phần mã nguồn tương ứng được cung cấp theo SSPL và Elastic License 2.0 (ELv2). |
| Từ thay đổi công bố năm 2024 | Elastic bổ sung **AGPLv3** — giấy phép nguồn mở được OSI phê duyệt — làm lựa chọn cho **phần mã nguồn miễn phí được áp dụng**, bên cạnh SSPL và ELv2. |
| Bản phân phối Elasticsearch mặc định do Elastic phát hành hiện nay | Elastic ghi rõ bản phát hành tải về chịu **Elastic License**; việc mã nguồn có lựa chọn AGPLv3 không tự đổi giấy phép của binary phát hành. |

Ba thuật ngữ dễ nhầm:

- **AGPLv3**: một lựa chọn giấy phép nguồn mở áp dụng cho phạm vi mã nguồn mà Elastic công bố.
- **SSPL**: giấy phép mã nguồn có nghĩa vụ riêng, không phải giấy phép nguồn mở được OSI phê duyệt.
- **ELv2 (Elastic License 2.0)**: điều khoản gắn với bản phân phối mặc định; cho phép nhiều hoạt động sử dụng miễn phí nhưng đặt ra hạn chế cụ thể (ví dụ với dịch vụ cung cấp Elasticsearch được quản lý cho bên thứ ba). Khi phân phối lại hoặc xây dựng dịch vụ thương mại cần đọc nguyên văn điều khoản áp dụng.

**Giấy phép phần mềm** trả lời câu hỏi về quyền sử dụng, chỉnh sửa, phân phối và cung cấp dịch vụ. **Subscription** trả lời câu hỏi một cluster được bật tính năng nào và có mức hỗ trợ nào. Hai vấn đề phải được xét riêng. Gói miễn phí cũng có nghĩa vụ tuân thủ giấy phép; bản trả phí không tự thay đổi toàn bộ nghĩa vụ pháp lý đối với phần mềm.

### 3.2. Các cấp quyền sử dụng tính năng trong self-managed

| Cấp | Phạm vi hiểu đúng | Lưu ý |
|---|---|---|
| **Basic** (Free and Open) | Miễn phí, license mặc định **không hết hạn** trên cài đặt self-managed mới; gồm nhiều chức năng tìm kiếm, phân tích, vận hành và bảo mật nền tảng. | Không đồng nghĩa mọi tính năng của Elastic đều có sẵn. |
| **Trial** | Cho dùng thử tính năng trong **30 ngày**, thông thường kích hoạt một lần trên mỗi major version. | Hết trial hoặc license trả phí, cluster quay về quyền Basic; tính năng ngoài Basic không tiếp tục dùng được. |
| **Platinum** | Cấp thương mại cho nhiều khả năng nâng cao. | Theo bảng self-managed năm 2026, chỉ còn dành cho **khách hàng hiện hữu**; cần đối chiếu hợp đồng. |
| **Enterprise** | Cấp thương mại cho nhu cầu nâng cao, mở rộng. | Không mặc định mọi dịch vụ bên ngoài/mô hình AI hoặc hạ tầng đều được bao gồm trong giá license. |
| **Gold** | Cấp lịch sử. | Đã ngừng bán cho khách hàng self-managed mới; không nên thiết kế lab mới với giả định có thể đăng ký Gold. |

Tại Elastic Cloud Hosted và Elastic Cloud Serverless, chính sách subscription, tính phí và cách cấp tính năng có thể khác self-managed. Đặc biệt, Serverless dùng **feature tier/add-on theo project**, nên không lấy trực tiếp bảng Basic/Platinum/Enterprise của self-managed áp cho project Serverless.

### 3.3. Phân biệt miễn phí bản quyền và miễn phí vận hành

Ngay khi chạy Basic, người học vẫn phải trả chi phí máy chủ, ổ đĩa, RAM, lưu lượng mạng, backup, vận hành và các dịch vụ bên thứ ba (nếu dùng). Với semantic search, embedding do ứng dụng tự tạo bằng mô hình bên ngoài có thể phát sinh **phí API của nhà cung cấp mô hình**, độc lập với license Elasticsearch. Ngược lại, một tính năng inference tích hợp có thể yêu cầu **quyền subscription riêng**, kể cả mapping của nó tạo được trên Basic.

## 4. Ma trận nhóm tính năng cần đối chiếu

Bảng sau dùng để **định hướng học tập** ở self-managed, không thay thế ma trận entitlement theo đúng phiên bản và hợp đồng. Các ví dụ Basic mô tả năng lực cơ sở; một lựa chọn triển khai đặc biệt của cùng nhóm tính năng vẫn có thể yêu cầu license cao hơn.

| Nhóm chức năng | Có thể học/thực hành trên Basic | Cần kiểm tra thêm ở trường hợp nâng cao |
|---|---|---|
| **Indexing và mapping** | Tạo index, mapping `text`/`keyword`/`date`/`numeric`, bulk indexing, alias, data streams, ingest pipeline | Các processor/tích hợp có phụ thuộc dịch vụ hoặc tính năng thương mại |
| **Full-text search** | Analyzer/tokenizer, Query DSL (`match`, `term`, `bool`), BM25/relevance scoring, highlight, suggest | Công cụ AI hỗ trợ tìm kiếm hoặc dịch vụ tìm kiếm riêng có điều kiện sử dụng khác |
| **Aggregation và phân tích** | `terms`, `date_histogram`, `avg`, `sum`, `cardinality`; các truy vấn tổng hợp/ES\|QL cơ bản | Phân tích máy học, các dạng suy luận và khả năng truy vấn xuyên cụm nâng cao |
| **Vector search** | Lưu `dense_vector`, kNN trên vector đã có sẵn, kết hợp lọc/truy vấn văn bản ở mức được hỗ trợ | Inference endpoint, mô hình được quản lý, thuật toán/tối ưu chuyên biệt (ví dụ `bbq_disk` yêu cầu **Enterprise**) |
| **Quản trị dữ liệu** | Shard/replica, cluster health, snapshot/restore, index lifecycle cơ bản | Searchable snapshots, remote-cluster và chiến lược quản lý nâng cao tùy license |
| **Bảo mật nền tảng** | TLS, xác thực native/file, role-based access control (RBAC), API key | Document-/field-level security, audit/SSO/LDAP/AD hoặc chính sách doanh nghiệp: tra entitlement cụ thể |
| **Vận hành có quản lý** | Tự dựng Docker/VM, quản lý tài nguyên và backup | Cloud Hosted/Serverless, ECK/ECE có mô hình chi phí, trách nhiệm và khả năng cấu hình riêng |

Hai ví dụ giúp tránh kết luận sai:

**Ví dụ A — vector không mặc định là trả phí.** Một index lưu `dense_vector` và truy vấn kNN từ vector do chính ứng dụng cung cấp có thể thuộc lộ trình lab Basic. Nhưng tài liệu của kiểu tối ưu `bbq_disk` nêu rõ yêu cầu **Enterprise**; vì vậy không thể khẳng định mọi kiểu lưu trữ/tối ưu vector đều miễn phí.

**Ví dụ B — mapping tạo được chưa chắc ingest chạy được.** Kiểu `semantic_text` có thể khai báo dù trạng thái license khác nhau. Tuy nhiên nó thường gọi **Inference API** để sinh embedding; nếu endpoint cần license phù hợp mà cluster không có, thao tác indexing/reindexing có thể thất bại. Khi thử tính năng AI, phải kiểm tra đồng thời **mapping, endpoint, license, tài nguyên và chi phí mô hình**.

Đối với tính năng chưa nắm rõ, quy trình đúng là: xác định **tên API/tính năng**, xem mục **Subscriptions** và ghi chú license trên chính trang tài liệu API, kiểm tra `GET /_license`, rồi thử trên môi trường kiểm thử. Tránh suy luận quyền dùng chỉ từ việc giao diện Kibana có menu hoặc API trả HTTP 200 cho một thao tác khác.

## 5. Triển khai nào mang lại phạm vi chức năng nào?

| Mô hình | Ai quản lý? | Tác động lên bài tập Elasticsearch |
|---|---|---|
| **Self-managed** (máy cá nhân, VM, Docker, server riêng) | Người vận hành quản lý node, version, storage, shard, snapshot, bảo mật và nâng cấp | Phù hợp nhất để học sâu cấu hình cluster, shard, index lifecycle và khắc phục lỗi. |
| **Elastic Cloud Hosted** | Elastic cung cấp hạ tầng quản lý; người dùng chọn cấu hình deployment và thời điểm nâng cấp | Tiện cho học API và hệ thống thật; vẫn có quyền kiểm soát nhiều cấu hình, nhưng phụ thuộc gói Cloud. |
| **Elastic Cloud Serverless** | Elastic tự quản lý node, phân bổ shard, nâng cấp, backup và tự mở rộng | Tập trung API và ứng dụng; một phần REST API/chức năng quản trị cluster không khả dụng, không thực hành tự phân bổ shard như self-managed. |
| **ECK/ECE** | Dùng bộ điều phối Elastic trên Kubernetes hoặc hạ tầng doanh nghiệp | Có lớp quản lý và quyền sử dụng riêng; cần kiểm tra tương thích operator/stack và entitlement. |

Ví dụ: một bài về **thêm replica và phân bổ shard trên node** nên dùng self-managed. Một bài về **gửi truy vấn full-text từ Java** có thể chạy trên self-managed, Cloud Hosted hoặc Serverless nếu API đó được hỗ trợ. Không nên lấy ví dụ thao tác node/shard của self-managed làm tiêu chí đánh giá trên Serverless, nơi Elastic chịu trách nhiệm vận hành phần này.

## 6. Thực hành: kiểm tra thực tế phiên bản và license

Các lệnh dưới đây có thể nhập trong **Kibana Dev Tools > Console** trên cluster đang chạy và đã đăng nhập bằng tài khoản có đủ quyền. Không chạy được nếu bạn chưa có Elasticsearch; kết quả ví dụ chỉ minh họa cấu trúc.

### 6.1. Kiểm tra phiên bản cluster

```http
GET /
```

Phản hồi có phần giống sau:

```json
{
  "cluster_name": "my-es-lab",
  "version": {
    "number": "9.5.7",
    "build_flavor": "default"
  },
  "tagline": "You Know, for Search"
}
```

Đọc `version.number` để biết server đang chạy bản nào. `build_flavor` là thông tin bản build, **không** dùng nó để suy ra đã mua Enterprise hay đang dùng trial.

Nếu cần kiểm tra một cluster có nhiều node:

```http
GET /_nodes?filter_path=nodes.*.name,nodes.*.version
```

Khi rolling upgrade, cần đánh giá các node theo hướng dẫn tương thích thay vì chỉ nhìn phiên bản được một HTTP endpoint trả về.

### 6.2. Kiểm tra license đang có

```http
GET /_license
```

Ví dụ phản hồi rút gọn:

```json
{
  "license": {
    "type": "basic",
    "status": "active"
  }
}
```

Các trường cần đọc là `license.type`, `license.status` và `license.expiry_date` nếu có. Lệnh kiểm tra license yêu cầu quyền cluster phù hợp (tài liệu API chỉ rõ quyền `monitor`); việc thao tác trong trang License Management của Kibana cần quyền quản trị tương ứng. Không viết logic ứng dụng phụ thuộc vào một ngày hết hạn cụ thể đối với Basic.

Nếu sử dụng command line với cluster **đã bật TLS** (thông thường Elasticsearch 8+ tự cấu hình bảo mật khi cài mới), hãy dùng HTTPS và CA certificate thay vì tắt kiểm tra chứng chỉ:

```bash
# Ví dụ khi đã có ELASTIC_PASSWORD và tệp http_ca.crt
curl --cacert ./http_ca.crt -u "elastic:$ELASTIC_PASSWORD" \
  https://localhost:9200
curl --cacert ./http_ca.crt -u "elastic:$ELASTIC_PASSWORD" \
  https://localhost:9200/_license
```

Không hard-code mật khẩu, API key hoặc token vào repository. Đường dẫn certificate và cách lấy thông tin xác thực phụ thuộc cách cài đặt.

### 6.3. Thử năng lực tìm kiếm cơ bản trên Basic

Ví dụ tạo index, gán mapping và tìm kiếm full-text (chạy trong Dev Tools):

```http
PUT version_license_lab
{
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}

PUT version_license_lab/_doc/1?refresh=true
{
  "title": "Elasticsearch hỗ trợ tìm kiếm toàn văn",
  "category": "search",
  "created_at": "2026-11-29"
}

GET version_license_lab/_search
{
  "query": {
    "match": { "title": "tìm kiếm toàn văn" }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
```

Kết quả dự kiến: document có `_id = 1` được tìm thấy; aggregation `by_category` có bucket `search` với `doc_count = 1`. Điểm `_score` và token được phân tách phụ thuộc analyzer; ví dụ tiếng Việt ở đây chỉ để minh họa khả năng full-text, **không** chứng minh đã cấu hình analyzer tiếng Việt chuyên biệt.

Để thử vector search thuần túy mà không phụ thuộc một dịch vụ sinh embedding:

```http
PUT vector_license_lab
{
  "mappings": {
    "properties": {
      "title": { "type": "keyword" },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}

PUT vector_license_lab/_doc/1?refresh=true
{
  "title": "tài liệu A",
  "embedding": [0.2, 0.5, 0.1]
}

PUT vector_license_lab/_doc/2?refresh=true
{
  "title": "tài liệu B",
  "embedding": [0.1, 0.2, 0.8]
}

GET vector_license_lab/_search
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.2, 0.5, 0.1],
    "k": 2,
    "num_candidates": 10
  }
}
```

Vector ba chiều chỉ phục vụ giải thích API; ứng dụng semantic search thực tế cần embedding có ý nghĩa từ mô hình phù hợp, cùng số chiều với mapping. Truy vấn kNN sẽ trả về hai document với document A gần vector truy vấn nhất. Thứ tự còn chịu ảnh hưởng độ gần và cách tính điểm. Không dùng ví dụ này để so hiệu năng, recall hay chi phí production.

Sau khi thực hành, có thể xóa hai index **chỉ trong môi trường lab** để giải phóng dữ liệu:

```http
DELETE /version_license_lab
DELETE /vector_license_lab
```

### 6.4. Khi API bị từ chối, kiểm tra theo thứ tự

| Biểu hiện | Khả năng cần đối chiếu | Hành động |
|---|---|---|
| `404` do endpoint không tồn tại | API không có ở phiên bản/loại hình triển khai đang dùng | Đọc tài liệu **đúng version** và Serverless API support nếu liên quan. |
| `401` hoặc `403` | Thiếu thông tin xác thực, quyền role hoặc policy | Kiểm tra API key/user/role; không tắt security để né lỗi. |
| Thông báo `license` hoặc `non-compliant` | Tính năng bị giới hạn bởi gói hiện tại hoặc trial đã hết | `GET /_license`, xem trang entitlement của tính năng; chọn đường thực hành Basic khác hoặc license phù hợp. |
| Lỗi mapping/query dù API tồn tại | Kiểu field, cấu trúc JSON, trạng thái index hoặc hành vi giữa version khác nhau | Xem nội dung lỗi, validate mapping và đọc breaking changes. |
| API cluster admin không dùng được trên Serverless | API không thuộc tập thao tác người dùng được quyền tự quản lý | Dùng Hosted/self-managed cho bài quản trị cluster. |

## 7. Chọn cấu hình theo mục tiêu học hoặc dự án

| Mục tiêu | Lựa chọn khởi đầu hợp lý | Điều cần xác nhận trước |
|---|---|---|
| Học indexing, mapping, analyzer, Query DSL, scoring, aggregation | **Elasticsearch self-managed 9.5.x + Basic**, Kibana cùng phiên bản | Máy có đủ tài nguyên; bảo mật/TLS và dữ liệu mẫu hoạt động. |
| Thực hành snapshot, shard, replica, tinh chỉnh hiệu năng | **Self-managed** để có quyền thao tác node và cluster | Path snapshot, disk, bản sao dữ liệu thử nghiệm, số node phù hợp. |
| Xây ứng dụng Java/Spring Data Elasticsearch | Client/BOM tương thích server **major 9**, chọn release train theo bảng Spring Data | Yêu cầu Java, API thay đổi giữa 8 và 9, cách quản lý dependency. |
| Làm tìm kiếm vector bằng embedding tự sinh | Bắt đầu từ `dense_vector` + kNN theo tài liệu, thử trên Basic | Model embedding, kích thước vector, chi phí inference ngoài hệ thống và lựa chọn tối ưu vector có điều kiện license. |
| Dùng SSO doanh nghiệp, bảo vệ từng field/document, ML nâng cao | Kiểm tra ma trận **Platinum/Enterprise** và khả năng triển khai | License thực tế, hợp đồng, phiên bản, giới hạn API và quyền vận hành. |
| Ưu tiên API, giảm công vận hành cloud | Cân nhắc **Elastic Cloud Serverless** | Tập API hỗ trợ, feature tier theo project, không tự chỉnh shard/node và cách tính phí. |

### Ví dụ ra quyết định

**Tình huống:** nhóm phát triển muốn xây chức năng tìm kiếm bài học bằng Spring Boot, trước mắt dùng text search và aggregation để lọc theo chủ đề, sau đó bổ sung semantic search.

1. Dựng cluster **9.5.x self-managed Basic** và Kibana đúng phiên bản; xác nhận `GET /`, `GET /_license`.
2. Tạo mapping `text` cho nội dung, `keyword` cho danh mục, Query DSL và aggregation; lưu các câu truy vấn mẫu để so kết quả khi nâng phiên bản.
3. Chọn Java API Client/Spring Data phù hợp với BOM của dự án; không ghép dependency chỉ theo số major Elasticsearch.
4. Khi mở rộng sang vector, bắt đầu bằng `dense_vector` và embedding do ứng dụng tạo; ghi riêng chi phí mô hình, giới hạn độ trễ và dung lượng index.
5. Nếu cần inference tự động, document-level security, kỹ thuật vector chuyên biệt hoặc Cloud Serverless, **tra điều kiện license và phạm vi API của từng chức năng trước khi chọn kiến trúc**.

Lộ trình này giúp phần học mapping, search, aggregation và Java có thể tiến hành sớm, trong khi các quyết định thương mại và vận hành nâng cao dựa trên yêu cầu thực tế.

## 8. Checklist tự đối chiếu trước khi bắt đầu một bài lab

- [ ] Đã ghi nhận phiên bản Elasticsearch, Kibana và loại triển khai (self-managed/Hosted/Serverless).
- [ ] Đã kiểm tra `GET /_license`: loại license, trạng thái và thời hạn nếu có.
- [ ] Đã kiểm tra trang tài liệu **đúng version** của API/feature, bao gồm ghi chú license và giới hạn Serverless.
- [ ] Đã phân biệt gói license với chi phí hạ tầng, dịch vụ AI/inference và hỗ trợ thương mại.
- [ ] Đã đối chiếu Java Client/Spring Data với server và JDK của ứng dụng.
- [ ] Nếu nâng cấp, đã có đường nâng cấp được hỗ trợ, snapshot hợp lệ, Upgrade Assistant và bài kiểm thử staging.
- [ ] Đã bật và kiểm tra TLS, xác thực, phân quyền; không đưa secret vào code hoặc log.

## 9. Những hiểu lầm thường gặp

1. **“Elasticsearch 9.x hoàn toàn theo AGPLv3.”** Sai vì AGPLv3 là một lựa chọn cho một phạm vi mã nguồn; binary mặc định do Elastic phân phối được phát hành theo Elastic License.
2. **“Basic miễn phí nghĩa là không có giới hạn hoặc chi phí.”** Sai vì Basic không bao gồm mọi tính năng và người dùng vẫn trả chi phí vận hành hoặc mô hình AI nếu có.
3. **“Muốn tìm kiếm vector thì bắt buộc Enterprise.”** Sai ở mức khái quát: `dense_vector`/kNN và các tối ưu cụ thể phải xét riêng. Chẳng hạn `bbq_disk` yêu cầu Enterprise.
4. **“API chạy được trên Hosted sẽ chạy y hệt trên Serverless.”** Sai; Serverless giới hạn một số API cluster, shard và cách vận hành.
5. **“Client Java 8.x giao tiếp với 9.x là không có rủi ro.”** Sai; REST API compatibility là hỗ trợ chuyển tiếp, không bảo đảm toàn bộ hành vi/tính năng và cần kiểm tra client chính thức.
6. **“Đã nâng 8.x → 9.x thì chỉ cần cài lại bản cũ để rollback.”** Sai; Elasticsearch không hỗ trợ downgrade trực tiếp, cần kế hoạch phục hồi dữ liệu hoặc migration được kiểm thử.

## Tài liệu tham khảo chính thức

Các liên kết dưới đây dùng để tự kiểm tra theo thời điểm và phiên bản; đặc biệt nên xem lại ma trận Subscription nếu dùng vào môi trường thật:

1. [Elasticsearch downloads — phiên bản và ngày phát hành](https://www.elastic.co/downloads/elasticsearch).
2. [Elasticsearch release notes](https://www.elastic.co/docs/release-notes/elasticsearch) và [breaking changes](https://www.elastic.co/docs/release-notes/elasticsearch/breaking-changes).
3. [Upgrade paths của Elastic Stack](https://www.elastic.co/docs/deploy-manage/upgrade) và [chuẩn bị nâng cấp](https://www.elastic.co/docs/deploy-manage/upgrade/prepare-to-upgrade).
4. [Cài đặt và yêu cầu tương thích Elastic Stack/JVM](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch).
5. [Elastic licensing FAQ — AGPLv3, SSPL, ELv2](https://www.elastic.co/pricing/faq/licensing).
6. [Ma trận Elastic self-managed subscriptions](https://www.elastic.co/subscriptions) và [quản lý license self-managed](https://www.elastic.co/docs/deploy-manage/license/manage-your-license-in-self-managed-cluster).
7. [Get license API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-license-get).
8. [Dense vector](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector), [semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text), [BBQ / điều kiện Enterprise](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/bbq).
9. [So sánh Elastic Cloud Hosted và Serverless](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/differences-from-other-elasticsearch-offerings).
10. [Tương thích Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) và [Spring Data Elasticsearch versions](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html).
