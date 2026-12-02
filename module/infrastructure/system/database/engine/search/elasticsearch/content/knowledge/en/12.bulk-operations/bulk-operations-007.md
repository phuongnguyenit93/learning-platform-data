# Reindex từ cluster khác và điều kiện truy cập an toàn trong Elasticsearch

Khi chuyển dữ liệu giữa hai Elasticsearch cluster, có thể cần nâng cấp phiên bản, tách môi trường, chuyển workload sang hạ tầng mới, đổi mapping/analyzer hoặc hợp nhất dữ liệu. **Remote reindex** cho phép cluster đích đọc document từ một cluster nguồn qua HTTP và ghi chúng vào index đích. Thao tác này hữu ích, nhưng đòi hỏi chuẩn bị đúng **mạng, danh sách host được phép, TLS, xác thực, quyền truy cập, mapping đích và quy trình đồng bộ dữ liệu**.

Bài thuộc chương **Thao tác hàng loạt** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Nội dung kết nối REST API, bulk indexing, mapping, analyzer, Query DSL, quản trị shard, bảo mật, backup và tích hợp Java/Spring Data Elasticsearch. Mục tiêu là giúp bạn thực hiện một lần di chuyển có kiểm soát, có thể quan sát tiến độ và xác minh kết quả trước khi chuyển ứng dụng sang cluster mới.

Sau bài học, bạn có thể:

1. Giải thích remote reindex hoạt động từ **cluster đích gọi sang cluster nguồn**, phân biệt với Cross-cluster Search (CCS), Cross-cluster Replication (CCR) và snapshot/restore.
2. Chuẩn bị network, `reindex.remote.whitelist`, TLS và xác thực Basic/API key đúng chỗ.
3. Cấp quyền tối thiểu cho tài khoản nguồn và tài khoản gọi API trên cluster đích.
4. Tạo index đích với settings/mappings/templates cần thiết trước khi sao chép.
5. Chạy `_reindex` từ remote với query filter, batch size, timeout, throttling, async task và kiểm tra lỗi.
6. Hiểu version conflict, `op_type`, external versioning, routing, giới hạn slicing và yêu cầu riêng của data stream.
7. Thiết kế đồng bộ các ghi phát sinh trong lúc migration, xác minh dữ liệu và cutover ứng dụng an toàn.

> **Phạm vi phiên bản:** Các ví dụ REST API cơ bản phù hợp với Elasticsearch 8.19 và các phiên bản 9.x có hỗ trợ tương ứng. Tên setting `reindex.remote.whitelist` vẫn xuất hiện trong tài liệu Elastic hiện hành. Một số chi tiết phân trang, xác thực API key và giới hạn Elastic Cloud Serverless thay đổi theo phiên bản/deployment; bài sẽ chỉ rõ chỗ cần kiểm tra lại. Không giả định mọi cấu hình self-managed đều dùng được trên Serverless.

## 1. Remote reindex là gì?

Reindex API lấy nội dung `_source` của document từ nguồn, sau đó index document vào đích. Với remote reindex, **request `_reindex` được gửi đến cluster đích**; chính các node đích kết nối HTTP đến cluster nguồn để đọc dữ liệu.

```text
                 Ứng dụng / Admin
                        |
                        | POST /_reindex
                        v
               DESTINATION CLUSTER
             (cluster nhận dữ liệu mới)
                        |
            +-----------+-----------+
            |                       |
     Kiểm tra allowlist        Xác thực TLS/HTTP
     + quyền phía đích         tới source endpoint
            |                       |
            +-----------+-----------+
                        |
                        | HTTPS / REST API
                        v
                 SOURCE CLUSTER
             (cluster đang có dữ liệu)
                        |
                  Đọc _source
                  theo snapshot/query
                        |
                        v
               DESTINATION CLUSTER
               ghi bằng Bulk/index API
                        |
                        v
                INDEX ĐÍCH / ALIAS
```

Điểm quan trọng:

- Client quản trị chỉ cần gọi API trên **cluster đích**. Không cần chạy một vòng lặp tải từng document về máy cá nhân rồi gửi lại.
- Cluster đích phải truy cập được **HTTP endpoint** của nguồn, thường qua port 9200 hoặc endpoint HTTPS do nhà cung cấp cấp. Đây là kết nối REST/HTTP, không phải cấu hình transport port 9300 cho remote cluster search/replication.
- Credentials đọc nguồn được gửi trong `source.remote`; quyền ghi đích thuộc principal gọi API trên cluster đích.
- Reindex là thao tác sao chép theo batch, không tự đồng bộ liên tục các thay đổi mới sau snapshot.
- Nguồn phải bật và cung cấp `_source` cho các document cần sao chép.

### 1.1. So sánh với các cách di chuyển dữ liệu khác

| Cơ chế | Mục đích | Dữ liệu có được sao chép? | Phù hợp khi |
|---|---|---|---|
| **Remote `_reindex`** | Đọc document từ cluster khác và index vào đích | Có, theo một snapshot/truy vấn | Cần lọc, đổi mapping, transform, đổi ID hoặc chuyển phiên bản |
| **Cross-cluster Search (CCS)** | Query dữ liệu ở cluster remote mà không copy về local | Không tạo bản sao index đích | Cần tìm kiếm liên cluster trong thời gian vận hành |
| **Cross-cluster Replication (CCR)** | Đồng bộ index từ leader sang follower liên tục | Có, theo cơ chế replication | Cần bản sao gần thời gian thực, DR hoặc read locality |
| **Snapshot/restore** | Sao lưu và khôi phục shard/index từ repository | Có, ở mức snapshot/index | Chuyển hoặc phục hồi index tương thích, không cần biến đổi từng document |
| **Bulk API do ứng dụng điều khiển** | Ứng dụng tự đọc nguồn và gửi bulk tới đích | Có | Cần chuyển đổi nghiệp vụ phức tạp hoặc nguồn không phải Elasticsearch |

**Chọn remote reindex** khi cần thao tác trên từng document: lọc theo Query DSL, đổi field, đổi `_id`, sửa routing, áp ingest pipeline hoặc chuyển mapping. Nếu chỉ cần sao chép index tương thích mà không biến đổi dữ liệu, snapshot/restore có thể hiệu quả hơn. Nếu cần đồng bộ liên tục trong lúc hệ thống hoạt động, hãy xem CCR hoặc pipeline CDC phù hợp; remote reindex đơn lẻ không phải replication liên tục.

## 2. Điều kiện trước khi chạy

Remote reindex thường thất bại vì một trong các lớp điều kiện chưa sẵn sàng: source không cho phép truy cập, đích không tới được source, TLS không tin cậy, thiếu quyền, `_source` bị tắt hoặc index đích chưa được chuẩn bị.

### 2.1. Kiểm tra cluster nguồn

- Địa chỉ HTTP(S) của source có thể được **các node đích** truy cập.
- Có hostname và port chính xác; nếu qua reverse proxy, cần biết path prefix.
- HTTP endpoint đã bật TLS nếu truyền Basic credentials/API key.
- Tài khoản remote có quyền `monitor` ở cấp cluster và `read` trên source index/alias/data stream.
- `_source` phải được bật cho các document cần sao chép.
- Source index không ở trạng thái khiến việc đọc không thể thực hiện; nên xử lý cluster health và shard allocation trước migration.
- Có ước lượng document count, kích thước index, kích thước document lớn nhất, số lượng index và tốc độ ghi hiện tại.

### 2.2. Kiểm tra cluster đích

- Cluster đích có đủ disk, CPU, heap, network và shard capacity.
- Các node có thể điều phối reindex được cấu hình remote host allowlist.
- TLS trust/certificate của remote source đã được cấu hình nếu dùng CA riêng hoặc mutual TLS.
- Tài khoản gọi API có quyền ghi vào destination; nếu API tự tạo index/data stream thì có quyền tạo tương ứng.
- Index đích đã được tạo với settings, mappings, shard count, replicas, analyzers, aliases và lifecycle cần thiết.
- Ingest pipeline mà reindex tham chiếu đã tồn tại ở cluster đích.
- Có kế hoạch theo dõi task, retry, xử lý conflict và dọn index đích dở dang nếu migration thất bại.

### 2.3. Kiểm tra tương thích phiên bản

Remote reindex hỗ trợ nhiều phiên bản source, và thường được dùng để chuyển từ cluster Elasticsearch cũ lên cluster mới. Tuy nhiên, **Elasticsearch không hỗ trợ forward compatibility qua major version**: không thể mặc định reindex từ cluster major mới hơn sang cluster major cũ hơn. Hãy xác định hướng nâng cấp và đọc ma trận tương thích chính thức trước khi thực hiện.

Khi query được gửi tới source cũ, tham số `source.query` có thể được chuyển tiếp trực tiếp mà không được cluster đích kiểm tra/chỉnh sửa. Vì vậy, cú pháp Query DSL phải tương thích với source version; đừng chỉ kiểm thử query trên đích mới.

## 3. Network và remote host allowlist

### 3.1. Đường kết nối thực tế

Luồng kết nối là:

1. Người quản trị gửi `POST /_reindex` đến cluster đích.
2. Node đích điều phối request mở HTTP connection đến `source.remote.host`.
3. Source xác thực thông tin trong `source.remote` và kiểm tra quyền.
4. Source trả các batch document; destination index chúng vào đích.

Do đó, kiểm tra kết nối từ **môi trường/node của cluster đích** đến endpoint source. Việc máy tính cá nhân mở được Kibana hoặc curl tới source không chứng minh các node đích cũng có route/network access.

Nếu source ở private network, VPN, VPC peering hoặc sau proxy, cần thiết kế firewall/routing/DNS để các node đích kết nối đúng endpoint. Chỉ mở port từ laptop/admin subnet là chưa đủ.

### 3.2. `reindex.remote.whitelist` trên Elasticsearch self-managed

Với Elastic Stack self-managed, remote host phải được cho phép trong cấu hình **cluster đích**, trong file `elasticsearch.yml`:

```yaml
reindex.remote.whitelist:
  - "source-es.internal.example:9200"
  - "source-cloud.example.net:9243"
```

Tên setting có chữ `whitelist` là tên chính thức của cấu hình remote reindex. Giá trị là danh sách `host:port` hoặc pattern. **Scheme không được dùng để so khớp**: `https://source-es.internal.example:9200` vẫn đối chiếu theo `source-es.internal.example:9200`.

Ví dụ có thể dùng wildcard:

```yaml
reindex.remote.whitelist:
  - "*.example.net:9243"
```

Trong production, ưu tiên hostname và port cụ thể. Wildcard rộng hoặc `*:*` làm tăng phạm vi host có thể được gọi từ cluster. Đây là ranh giới bảo vệ quan trọng, nên cần review như một thay đổi bảo mật, không phải tiện ích cấu hình tạm.

**Setting này là static** và phải có trên mọi node có thể điều phối request reindex. Sau khi thay đổi `elasticsearch.yml`, cần áp dụng theo quy trình restart/rolling restart của cluster đích; không thể kỳ vọng cập nhật bằng `PUT /_cluster/settings`.

Ở các phiên bản hiện hành còn có `reindex.remote.blocklist` để chặn các host cụ thể ngay cả khi pattern whitelist bao phủ chúng. Khả năng và tên setting cần kiểm tra theo version đang chạy. Một số môi trường Elastic Cloud Hosted có mặc định allowlist rộng hơn; không nên giả định default đó áp dụng cho self-managed.

### 3.3. Khác biệt Elastic Cloud Serverless

Trên Elastic Cloud Serverless, remote reindex không cho phép tùy ý kết nối đến mọi endpoint Internet như self-managed. Tài liệu hiện hành giới hạn remote hosts vào các endpoint Elastic Cloud Hosted và Elastic Cloud Serverless. Vì vậy, hãy xác minh cả source và destination thuộc deployment type được hỗ trợ.

Không áp nguyên lệnh cấu hình `elasticsearch.yml` vào Serverless: người dùng không quản lý file cấu hình node ở mô hình này. Nếu endpoint source là self-managed hoặc nằm ngoài danh sách được hỗ trợ, cần lựa chọn phương án di chuyển khác theo khả năng dịch vụ.

## 4. TLS, xác thực và quyền truy cập

Remote reindex có hai lớp xác thực riêng:

- **Xác thực HTTP/TLS từ destination tới source:** chứng minh destination được phép đọc dữ liệu từ source.
- **Authorization trên destination:** người gọi `_reindex` được phép ghi vào index đích và tạo tài nguyên nếu cần.

Không dùng một tài khoản superuser chung cho cả hai cluster chỉ để migration chạy được.

### 4.1. Basic authentication: chỉ dùng HTTPS

Request body có thể truyền `username` và `password` trong `source.remote`:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "username": "<REMOTE_READ_USER>",
    "password": "<SECRET_FROM_SECRET_STORE>"
  }
}
```

**Không dùng HTTP không mã hóa** khi truyền Basic authentication. Username/password sẽ đi qua network dưới dạng có thể bị đọc nếu không có TLS. Không commit password vào Git, không lưu trong tài liệu hướng dẫn, không paste secret thật vào ví dụ dùng chung hoặc log.

Tài khoản nguồn nên là tài khoản riêng cho migration, chỉ được đọc đúng index/alias cần chuyển và có cluster privilege `monitor` theo yêu cầu remote reindex. Sau migration, thu hồi/rotate credential nếu không còn dùng.

### 4.2. API key khi môi trường hỗ trợ

Một số môi trường Elastic Cloud cho phép dùng API key qua header `Authorization`:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "headers": {
      "Authorization": "ApiKey <ENCODED_API_KEY>"
    }
  }
}
```

API key phải được tạo với privilege tối thiểu cho remote source và chỉ sử dụng qua HTTPS. Tài liệu API mới còn có trường `api_key` riêng trong `source.remote` ở một số phiên bản; không giả định trường này có trên mọi Elasticsearch 8.x. Dạng header là lựa chọn được tài liệu remote reindex mô tả cho các môi trường hỗ trợ.

Không gửi đồng thời hai cách xác thực nếu API quy định chúng loại trừ nhau. Không dùng API key có quyền quản trị toàn cluster chỉ để đọc một index.

### 4.3. Quyền cần có

| Principal | Nơi áp dụng | Quyền tham khảo | Vì sao |
|---|---|---|---|
| User/API key trong `source.remote` | Cluster nguồn | Cluster privilege `monitor`; index privilege `read` trên source index/alias/data stream | Đọc metadata cần thiết và document nguồn |
| User gọi `POST /_reindex` | Cluster đích | Index privilege `write` trên destination | Ghi document vào đích |
| User gọi API nếu đích chưa tồn tại | Cluster đích | `auto_configure`, `create_index` hoặc `manage` trên destination, theo API | Tạo index/data stream tự động |
| User triển khai mapping/template/pipeline | Cluster đích | Quyền quản trị tương ứng cho index template, mapping, ingest pipeline | Chuẩn bị schema trước migration |
| User kiểm tra kết quả | Cluster đích | `read`, `view_index_metadata` hoặc quyền phù hợp với API được dùng | Đếm document, đọc mapping và đối chiếu dữ liệu |

Theo prerequisites của Reindex API, quyền `read` trên source, `write` trên destination và quyền tạo đích nếu auto-create được nêu riêng; khi source là remote, `source.remote.user` phải có `monitor` cluster privilege và `read` index privilege. Tách rõ danh tính gọi API và danh tính remote để không cấp nhầm quyền.

### 4.4. Cấu hình TLS cho remote connection

Remote reindex hỗ trợ cấu hình TLS ở **cluster đích**. Những cấu hình thông thường đặt trong `elasticsearch.yml`; các mật khẩu/passphrase thuộc secure settings cần đưa vào **Elasticsearch keystore**. Không thể cấu hình đầy đủ SSL chỉ bằng JSON body của `_reindex`.

Ví dụ destination tin cậy CA của source:

```yaml
reindex.ssl.certificate_authorities:
  - "/etc/elasticsearch/certs/source-ca.pem"

reindex.ssl.verification_mode: full
```

Nếu source yêu cầu mutual TLS, destination có thể cần client certificate và private key, hoặc keystore chứa certificate/key phù hợp. Cấu hình phải đúng định dạng PEM/JKS/PKCS#12 và theo tài liệu phiên bản. Mật khẩu keystore/private key được lưu bằng secure settings trong keystore, không ghi plain text vào `elasticsearch.yml`.

Giữ `verification_mode: full` trong production: kiểm tra certificate chain và hostname. Không đặt `none` để “chữa nhanh” lỗi TLS vì nó loại bỏ xác minh chứng chỉ và tạo nguy cơ man-in-the-middle. Nếu TLS handshake lỗi, kiểm tra CA chain, SAN/hostname, expiry, thời gian hệ thống, client certificate và truststore trước.

## 5. Remote Reindex API: cấu trúc request

Request có dạng tổng quát:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1"
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

| Thuộc tính | Vị trí | Ý nghĩa |
|---|---|---|
| `source.remote.host` | `source.remote` | URL gồm scheme, host, port và có thể có path prefix |
| `source.remote.username/password` | `source.remote` | Basic authentication nếu được dùng |
| `source.remote.headers` | `source.remote` | Header HTTP, ví dụ Authorization API key |
| `source.index` | `source` | Index, alias hoặc nguồn dữ liệu cần đọc |
| `source.query` | `source` | Query DSL lọc document nguồn |
| `source.size` | `source` | Số document mỗi batch; mặc định thường 1000 |
| `source.socket_timeout` | `source.remote` | Timeout đọc response từ remote |
| `source.connect_timeout` | `source.remote` | Timeout mở kết nối remote |
| `dest.index` | `dest` | Index hoặc alias đích |
| `dest.op_type` | `dest` | `index` ghi đè theo ID hoặc `create` chỉ tạo document mới |
| `dest.version_type` | `dest` | Cách xử lý version khi ghi vào đích |
| `dest.pipeline` | `dest` | Ingest pipeline tại cluster đích |
| `dest.routing` | `dest` | Giữ, bỏ hoặc gán lại routing |

`host` cần có scheme, hostname/IP, port; có thể kèm path nếu endpoint đi qua reverse proxy. Ví dụ `https://source.example.net:9243/es-proxy`. Allowlist so khớp host/port, không so scheme hay path.

### 5.1. `source._source` và điều kiện dữ liệu nguồn

Reindex cần `_source` bật cho các document cần copy. Nếu source index tắt `_source`, Reindex API không có JSON gốc để index lại và không thể hoạt động như mong muốn.

Có thể giới hạn field nguồn cần chuyển:

```json
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1",
    "_source": [
      "course_id",
      "title",
      "description",
      "category",
      "published_at"
    ]
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

Chỉ lọc `_source` khi destination mapping và pipeline không cần các field bị loại. Nếu vô tình bỏ một field nghiệp vụ, document đích sẽ thiếu dữ liệu đó dù request hoàn tất thành công.

### 5.2. Lọc một phần dữ liệu bằng Query DSL

Ví dụ chỉ copy các khóa học đã xuất bản:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1",
    "query": {
      "term": {
        "status": "PUBLISHED"
      }
    }
  },
  "dest": {
    "index": "courses-published-v2"
  }
}
```

Query được chạy trên source cluster. Field `status` cần mapping phù hợp (thường là `keyword` hoặc subfield `.keyword`). Đừng giả định cluster đích sẽ phân tích lại query trước khi gửi sang source cũ.

## 6. Chuẩn bị index đích trước khi reindex

Một hiểu lầm phổ biến là `_reindex` sẽ copy toàn bộ index settings và mapping từ source. **Điều đó không đúng.** Reindex copy document `_source` và index chúng vào destination; không sao chép tự động:

- `index.number_of_shards`, `number_of_replicas`, refresh interval và các index settings khác;
- mappings, analyzers, normalizers, runtime fields;
- index templates/component templates;
- aliases;
- ingest pipeline definitions;
- ILM policy/data stream lifecycle;
- security roles, API keys, users, stored scripts hoặc cluster settings.

Hãy tạo destination với cấu hình mong muốn **trước khi** chạy reindex. Nếu để auto-create, index có thể được tạo với template/default không phù hợp và dynamic mapping có thể suy kiểu sai.

### 6.1. Tạo index đích có mapping rõ ràng

```http
PUT /courses-v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "description": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "published_at": {"type": "date"}
    }
  }
}
```

Số shard/replica trong ví dụ chỉ để minh họa. Chọn số shard theo dung lượng, throughput, recovery và mô hình triển khai; không copy máy móc cấu hình từ source. Kiểm tra source mapping trước khi tạo đích, nhất là khi đổi `text`/`keyword`, date format, analyzer, nested/object hoặc vector field.

### 6.2. Kiểm tra index đích

```http
GET /courses-v2/_mapping
GET /courses-v2/_settings
GET /_cluster/health/courses-v2
```

Xác minh:

- Tất cả field quan trọng có đúng kiểu.
- Analyzer/normalizer và multi-fields có đúng phiên bản.
- Số primary shard, replica và refresh interval phù hợp.
- Đích có đủ disk và shard allocation không bị unassigned ngoài dự kiến.
- Template, ingest pipeline và alias đã được tạo riêng nếu migration cần chúng.

## 7. Chạy remote reindex có kiểm soát

### 7.1. Dry run với số lượng nhỏ

Trước khi chuyển toàn bộ, dùng `max_docs` và query giới hạn để kiểm tra network, auth, mapping, pipeline và dữ liệu:

```http
POST /_reindex
{
  "max_docs": 100,
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>",
      "connect_timeout": "10s",
      "socket_timeout": "1m"
    },
    "index": "courses-v1",
    "query": {
      "match_all": {}
    },
    "size": 100
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

Request trên là ví dụ cấu trúc; thay endpoint và credentials bằng giá trị của môi trường đã cấu hình an toàn. `max_docs: 100` giới hạn số document được xử lý. Nếu destination đã có ID trùng và dùng mặc định `op_type: index`, các document đó có thể bị ghi đè.

Sau thử nghiệm, kiểm tra response, mapping, một số document đại diện và kết quả query. Nếu đích thử có dữ liệu cũ, dọn hoặc dùng một index test riêng trước khi chạy full migration.

### 7.2. Chạy full reindex bất đồng bộ

Với index lớn, ưu tiên `wait_for_completion=false` để nhận task ID và theo dõi tiến độ:

```http
POST /_reindex?wait_for_completion=false&requests_per_second=500
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>",
      "connect_timeout": "10s",
      "socket_timeout": "2m"
    },
    "index": "courses-v1",
    "size": 250,
    "query": {
      "match_all": {}
    }
  },
  "dest": {
    "index": "courses-v2"
  },
  "conflicts": "abort"
}
```

Các giá trị `500` document/giây và batch `250` chỉ là ví dụ khởi đầu, không phải cấu hình tối ưu. Đo tải thực tế trên destination. Nếu source có document rất lớn, giảm `source.size` để giảm bộ nhớ on-heap cho remote batch. Theo tài liệu, remote reindex dùng on-heap buffer có giới hạn mặc định tối đa khoảng **100 MB**; batch mặc định thường là **1000** document. Batch size phải dựa vào kích thước trung bình/lớn của document, không chỉ tổng số document.

Response bất đồng bộ có `task` ID, ví dụ:

```json
{
  "task": "destination-node-id:123456"
}
```

Lưu task ID trong hệ thống vận hành để theo dõi và hủy nếu cần. Task được quản lý bởi cluster đích.

### 7.3. Theo dõi task

```http
GET /_tasks/destination-node-id:123456
```

Phản hồi task có thể chứa trạng thái tiến độ và kết quả. Khi hoàn tất, chú ý các trường:

| Trường | Ý nghĩa |
|---|---|
| `total` | Số document đã xử lý thành công theo response |
| `created` | Số document mới được tạo |
| `updated` | Số document đích đã tồn tại và được cập nhật |
| `batches` | Số batch search được lấy từ source |
| `version_conflicts` | Số xung đột version |
| `retries.bulk` / `retries.search` | Số lần retry nội bộ cho bulk/search |
| `throttled_millis` | Tổng thời gian chờ do throttling |
| `timed_out` | Có request con timeout hay không |
| `failures` | Danh sách lỗi không thể phục hồi làm task dừng |

`total` không nhất thiết bằng số document trong source nếu có query filter, `max_docs`, noop hoặc conflict. Hãy đọc cả `created`, `updated`, `noops`, `version_conflicts`, `failures` và so sánh với số document mong đợi.

### 7.4. Điều chỉnh tốc độ khi đang chạy

Có thể đổi throttle bằng Reindex Rethrottle API:

```http
POST /_reindex/destination-node-id:123456/_rethrottle?requests_per_second=200
```

Tăng tốc thường có hiệu lực ngay; giảm tốc có thể chờ batch hiện tại kết thúc. Dùng throttle để không làm ảnh hưởng search/indexing workload đang chạy. Không mặc định để `requests_per_second=-1` trên production tải cao chỉ vì muốn migration hoàn tất nhanh.

### 7.5. Hủy task khi cần

```http
POST /_tasks/destination-node-id:123456/_cancel
```

Hủy task không rollback những document đã ghi thành công. Destination có thể còn **index dở dang**. Khi chạy lại, cần quyết định có xóa index đích một phần, tiếp tục với `op_type: create`, dùng versioning hoặc đối soát/catch-up theo kế hoạch. Không dùng `conflicts: proceed` để che giấu mọi lỗi.

## 8. Batch size, timeout, throttling và giới hạn slicing

### 8.1. Batch size cho remote

`source.size` điều khiển số document mỗi batch đọc từ remote. Giá trị mặc định thường là 1000. Remote reindex dùng buffer on-heap giới hạn tối đa mặc định khoảng 100 MB; document lớn có thể khiến batch mặc định quá nặng.

Hướng xử lý:

- Bắt đầu với batch nhỏ, ví dụ 100–250, sau đó đo heap, GC, throughput và network.
- Nếu document có payload lớn hoặc `_source` nhiều field, giảm batch.
- Nếu document nhỏ, có thể thử batch lớn hơn trong staging và quan sát.
- Không tăng batch chỉ để giảm số request; batch quá lớn có thể tạo đợt ghi burst và memory pressure.
- Dùng `source._source` để chỉ lấy field thật sự cần thiết nếu mapping đích không cần các field khác.

### 8.2. Connection và socket timeout

Remote object hỗ trợ:

- `connect_timeout`: thời gian chờ thiết lập kết nối; mặc định thường 30 giây.
- `socket_timeout`: thời gian chờ đọc response từ remote; mặc định thường 30 giây.

Ví dụ:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "connect_timeout": "10s",
    "socket_timeout": "2m"
  },
  "index": "courses-v1",
  "size": 100
}
```

Tăng timeout không chữa được DNS/network lỗi hoặc source quá tải. Nếu thường xuyên timeout, đo latency network, source search thread pool, kích thước batch, GC và response time. Timeout phải đủ dài cho batch và mạng nhưng không nên đặt vô hạn.

### 8.3. Remote reindex không hỗ trợ slicing

Reindex nội bộ trong cùng cluster có thể dùng sliced scroll để song song hóa. **Remote reindex không hỗ trợ manual hoặc automatic slicing** theo tài liệu Reindex API. Vì vậy, không đưa `slices: auto` vào request remote rồi kỳ vọng Elasticsearch chia công việc.

Nếu cần chia công việc lớn, có thể tạo nhiều request với các filter source **không chồng lấn** (ví dụ theo khoảng thời gian hoặc partition key) và quản lý từng task riêng. Cần bảo đảm các partition bao phủ toàn bộ dữ liệu, không trùng lặp ngoài ý muốn và có cách đồng bộ ghi mới. Không phân chia bằng sort và `max_docs` rồi giả định thứ tự ổn định; sort trong reindex đã bị deprecated và không bảo đảm thứ tự index.

## 9. Version conflict, ID, routing và data stream

### 9.1. Mặc định destination có thể bị ghi đè

Nếu không chỉ định `version_type`, hoặc đặt `internal`, Reindex API ghi theo internal versioning và có thể **ghi đè document đích có cùng `_id`**. Điều này nguy hiểm nếu destination đã chứa dữ liệu khác.

| `dest` option | Hành vi | Khi dùng |
|---|---|---|
| Mặc định / `version_type: internal` | Ghi document theo ID, có thể overwrite ID đã tồn tại | Destination mới, chưa có dữ liệu cần bảo toàn |
| `version_type: external` | Bảo toàn version từ source; tạo document mới hoặc cập nhật đích nếu source version lớn hơn | Đồng bộ từ nguồn có version semantics phù hợp |
| `op_type: create` | Chỉ tạo ID chưa có; ID đã tồn tại gây version conflict | Muốn tránh overwrite dữ liệu đích |
| `conflicts: proceed` | Bỏ qua version conflict và tiếp tục batch | Chỉ khi đã xác định conflict có thể bỏ qua/đối soát sau |

**Không nhầm `conflicts: proceed` với “tự merge”.** Nó cho phép tiến trình tiếp tục khi gặp version conflict, response sẽ đếm `version_conflicts`; document conflict không được tự hợp nhất. Các lỗi khác vẫn có thể làm task dừng.

### 9.2. `external` versioning

Nếu hệ thống nguồn có version document có ý nghĩa và cần giữ thứ tự đó, có thể dùng:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1"
  },
  "dest": {
    "index": "courses-v2",
    "version_type": "external"
  }
}
```

Khi external version được áp dụng, document source chỉ ghi nếu version của nó lớn hơn version hiện tại ở đích. Điều này có thể hữu ích khi đích có dữ liệu được đồng bộ từ một nguồn versioned. Nhưng `_version` nội bộ của Elasticsearch **không mặc nhiên là revision nghiệp vụ**. Chỉ dùng nếu semantics version ở source/destination được kiểm soát và phù hợp.

### 9.3. `op_type: create` và data stream

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "events-v1"
  },
  "dest": {
    "index": "events-destination",
    "op_type": "create"
  },
  "conflicts": "proceed"
}
```

`op_type: create` chỉ tạo document chưa có; ID đã tồn tại tạo conflict. Với destination là **data stream**, `op_type` bắt buộc là `create` vì data stream append-only: reindex chỉ thêm document, không update document đã có trong backing indices. Cần chuẩn bị data stream template đúng trước khi chạy.

### 9.4. ID collisions và routing

Reindex không tự giải quyết collision khi nhiều source index có document trùng `_id` cùng ghi vào một destination. Document ghi sau có thể thắng và thứ tự thường không được bảo đảm. Nếu gộp nhiều index, cần đảm bảo ID duy nhất hoặc dùng script đổi `_id` theo quy tắc ổn định.

Theo mặc định, routing của document được giữ lại nếu source có routing. Có thể cấu hình `dest.routing`:

- `keep`: giữ routing từ document nguồn (mặc định).
- `discard`: bỏ routing, dùng routing mặc định.
- `=<value>`: gán một routing cố định.

Nếu source dùng custom routing mà destination có cách phân bố khác, hãy kiểm tra lại chiến lược routing trước khi copy; sai routing có thể khiến query theo ID/routing không tìm được document hoặc gây hot shard.

## 10. Reindex có bắt kịp ghi mới trong lúc migration không?

**Không.** `_reindex` đọc một snapshot/consistent view của source. Những document được tạo hoặc cập nhật sau thời điểm snapshot không tự động được sao chép tiếp; việc xóa ở source sau snapshot cũng không tự sinh tombstone ở destination.

Đây là rủi ro lớn nhất khi chuyển cluster mà ứng dụng vẫn đang ghi dữ liệu.

### 10.1. Phương án A — Cửa sổ bảo trì, tạm dừng ghi

Phù hợp khi downtime ghi có thể chấp nhận:

1. Tạm dừng các writer hoặc đưa hệ thống vào read-only/maintenance.
2. Chờ các request ghi đang chạy hoàn tất.
3. Chạy remote reindex toàn bộ source.
4. Đối chiếu document count, dữ liệu và query.
5. Chuyển endpoint/connection ứng dụng sang cluster đích.
6. Mở lại writer trên cluster đích.

Cách này đơn giản nhất về tính nhất quán, nhưng cần tính thời gian downtime dựa trên khối lượng dữ liệu và tốc độ reindex đo được.

### 10.2. Phương án B — Initial copy + CDC/catch-up

Phù hợp khi cần giảm downtime:

1. Chạy lần reindex đầu trong khi source vẫn phục vụ.
2. Ghi nhận thay đổi mới qua CDC, transactional outbox, event log hoặc một cơ chế đồng bộ có thứ tự.
3. Áp dụng các event tạo/cập nhật/xóa lên destination theo ID và version/idempotency phù hợp.
4. Tại thời điểm cutover, chặn hoặc điều phối writer, đợi event backlog về 0 và đối soát lần cuối.
5. Chuyển ứng dụng sang destination, xác nhận health và mở ghi.
6. Theo dõi lỗi đồng bộ và giữ source ở trạng thái rollback có kiểm soát.

Chỉ dùng `updated_at` làm delta query khi hiểu rõ độ chính xác timestamp, độ trễ ingest, event đến muộn và cách xử lý **delete**. Nếu không có tombstone/change log cho delete, document bị xóa khỏi source có thể vẫn tồn tại ở đích.

### 10.3. Phương án C — Dual-write có kiểm soát

Ứng dụng ghi vào source và destination trong giai đoạn chuyển đổi. Cách này có thể giảm downtime nhưng dễ phát sinh ghi một bên thành công, bên còn lại thất bại; retry có thể tạo event trùng hoặc lệch thứ tự. Cần outbox/CDC, idempotency key, versioning và đối soát. Không triển khai dual-write tùy tiện chỉ bằng cách gửi hai HTTP request liên tiếp.

### 10.4. Quy trình cutover giữa hai cluster

Alias chỉ tồn tại **trong một cluster**. Khi di chuyển từ cluster A sang cluster B, không thể dùng một alias update để chuyển alias xuyên qua hai cluster. Alias trên cluster đích có thể giúp ứng dụng dùng tên index ổn định **sau khi đã kết nối tới B**, nhưng chuyển endpoint/connection của ứng dụng từ A sang B là bước riêng.

Sơ đồ:

```text
Cluster A (source)                         Cluster B (destination)
------------------                         -----------------------
courses-v1                                  courses-v2
    |                                           ^
    |-------- remote _reindex -----------------|
    |
    +-- CDC / catch-up events ----------------->|
                                                |
                                       Validate count + sample
                                                |
                                      Switch app endpoint to B
                                                |
                                     Keep A read-only for rollback
```

Sau cutover, không chuyển traffic ghi trở lại A nếu các thay đổi mới trên B chưa được đồng bộ ngược. Rollback cần chiến lược dữ liệu hai chiều hoặc khôi phục từ event log/backup, không chỉ đổi DNS.

## 11. Kiểm tra kết quả reindex

Không chỉ nhìn HTTP 200 hoặc task `completed`. Một lần migration chỉ được chấp nhận sau khi kiểm tra **đủ số lượng, nội dung, semantics và trạng thái vận hành**.

### 11.1. Đọc response

Response đồng bộ có các trường quan trọng:

```json
{
  "took": 12000,
  "timed_out": false,
  "total": 10000,
  "created": 10000,
  "updated": 0,
  "deleted": 0,
  "batches": 10,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "throttled_millis": 0,
  "failures": []
}
```

Đây là số liệu minh họa. Các trường cần kiểm tra:

- `timed_out` phải phản ánh đúng kỳ vọng; nếu `true`, cần điều tra.
- `failures` phải rỗng hoặc mọi lỗi phải được hiểu và xử lý có chủ đích.
- `version_conflicts` phải bằng 0 nếu kỳ vọng không có conflict; nếu có, phải đối soát document bị bỏ qua.
- `created`, `updated`, `deleted`, `noops` phải phù hợp với cách ghi và script.
- `total` phải được so với tập source **đã lọc** và số lượng kỳ vọng, không nhất thiết bằng tổng count của toàn index nguồn.

### 11.2. So sánh document count

```http
GET /courses-v1/_count
GET /courses-v2/_count
```

Nếu reindex dùng query filter, count đích phải so với count nguồn **cùng query**. Nếu nguồn tiếp tục nhận ghi trong lúc migration, count có thể lệch hợp lệ cho đến khi catch-up hoàn tất. Count bằng nhau vẫn chưa chứng minh mọi document có cùng nội dung.

### 11.3. So sánh mapping/settings

```http
GET /courses-v1/_mapping
GET /courses-v2/_mapping

GET /courses-v2/_settings
GET /_cluster/health/courses-v2
GET /_cat/shards/courses-v2?v=true
```

Mapping đích có thể cố ý khác source, ví dụ đổi analyzer hoặc shard count. Khi đó kiểm tra theo **schema đích mong muốn**, không đòi mapping phải giống hệt. Đặc biệt kiểm tra date formats, nested/object, vector dimensions/similarity, keyword subfields, dynamic settings và index sorting.

### 11.4. Kiểm tra dữ liệu mẫu và nghiệp vụ

- Lấy ngẫu nhiên document theo ID từ source và destination rồi so các field quan trọng.
- So sánh tổng hợp theo ngày/category/status và các chỉ số nghiệp vụ.
- Chạy bộ Query DSL chuẩn: match, term, range, aggregation, vector query nếu có.
- Kiểm tra routing, `_id`, `_source`, các field đã transform và pipeline.
- Đánh giá kết quả tìm kiếm/relevance sau khi mapping/analyzer thay đổi.
- Kiểm tra read-after-write và các event mới sau catch-up.
- Ghi nhận các document lỗi, bị bỏ qua hoặc conflict và có phương án xử lý.

Không nên tải toàn bộ source vào máy quản trị để so sánh nếu dữ liệu lớn hoặc nhạy cảm. Có thể đối chiếu theo partition, ID ranges, aggregate counts, checksum do ứng dụng tạo hoặc quy trình kiểm tra được kiểm soát.

## 12. Snapshot/restore hay remote reindex?

| Tiêu chí | Remote reindex | Snapshot/restore |
|---|---|---|
| Di chuyển document giữa cluster | Có | Có, qua snapshot repository |
| Đổi mapping/analyzer khi copy | Có thể tạo mapping đích mới và transform document | Thường khôi phục index theo cấu trúc snapshot, sau đó cần thao tác bổ sung nếu đổi schema |
| Lọc một tập document bằng Query DSL | Có | Không phải mục đích chính |
| Đổi `_id`/routing qua script | Có | Không phải thao tác thông thường |
| Giữ nguyên cấu trúc shard/index | Không; đích tự cấu hình | Có thể khôi phục index settings/mappings theo snapshot, tùy lựa chọn restore |
| Tác động network | Destination đọc HTTP từ source | Cần repository chung/được truy cập bởi hai cluster |
| Khối lượng rất lớn, không cần transform | Có thể chậm hơn vì đọc và index từng document | Thường là lựa chọn đáng xem xét nếu phiên bản/cấu hình tương thích |
| Cần đồng bộ liên tục | Không | Không; cần quy trình snapshot lặp lại hoặc replication phù hợp |

Remote reindex không thay thế backup. Nó cũng không đảm bảo snapshot nhất quán giữa nhiều hệ thống ngoài Elasticsearch. Nếu yêu cầu phục hồi thảm họa, vẫn cần snapshot repository và kiểm thử restore riêng.

## 13. Lỗi thường gặp và cách xử lý

| Lỗi/triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `remote_cluster_exception` hoặc host not allowed | Host/port chưa nằm trong `reindex.remote.whitelist` | Kiểm tra cấu hình trên node đích điều phối request; scheme bị bỏ qua khi match |
| `UnknownHostException` / DNS failure | Node đích không phân giải được hostname source | Kiểm tra DNS từ network của destination node |
| `ConnectException` / connection timeout | Firewall, route, port hoặc endpoint sai | Kiểm tra HTTP(S) source từ phía destination network |
| HTTP 401 | Username/password/API key sai hoặc hết hạn | Kiểm tra auth source, không paste secret vào log |
| HTTP 403 | Remote user thiếu `monitor`/`read`, hoặc caller thiếu quyền ghi đích | Kiểm tra role riêng trên source và destination |
| SSL handshake / PKIX path building failed | CA chưa được tin cậy, chain/hostname sai | Cấu hình `reindex.ssl.certificate_authorities` hoặc truststore; giữ verify full |
| HTTP 404 | Index/alias không tồn tại hoặc path prefix/proxy sai | Kiểm tra source index, host path và endpoint |
| `_source` không khả dụng | Source index tắt `_source` hoặc document không có source | Reindex không thể lấy document theo cách này; cần nguồn dữ liệu khác |
| `mapper_parsing_exception` | Mapping đích không nhận dữ liệu source | Sửa mapping/pipeline hoặc transform trước khi ghi |
| `version_conflict_engine_exception` | ID đã có ở đích, external version thấp hơn hoặc `op_type:create` gặp ID trùng | Đọc `version_conflicts`, quyết định overwrite/create/merge/skip |
| Task dừng với `failures` | Lỗi batch, node shutdown, mapping, disk hoặc network | Kiểm tra task/cluster logs, xử lý nguyên nhân và chạy lại theo chiến lược partial destination |
| Destination yellow/red | Replica chưa cấp phát hoặc primary lỗi | Kiểm tra health, shard allocation, dung lượng và node |
| Reindex chậm | Batch size chưa hợp lý, source/network/destination quá tải, throttle thấp | Đo CPU, heap, GC, disk, search/index thread pool; điều chỉnh size/throttle |
| Thiếu document mới sau migration | Source tiếp tục ghi sau snapshot | Chạy catch-up/CDC hoặc dùng cửa sổ bảo trì |
| Document bị ghi đè ngoài dự kiến | Mặc định `op_type:index` và ID trùng | Dùng destination sạch, `op_type:create` hoặc versioning phù hợp |
| Một số item mất sau khi `conflicts: proceed` | Conflict bị bỏ qua để tiếp tục | Đối soát ID/version conflict, không coi task complete là đầy đủ |
| Serverless từ chối endpoint nguồn | Remote host không thuộc deployment được phép | Kiểm tra quy tắc remote reindex của Serverless; cân nhắc phương án migration khác |

### 13.1. Thứ tự chẩn đoán nhanh

1. Kiểm tra URL `source.remote.host`: scheme, hostname, port và path.
2. Kiểm tra allowlist trên destination node.
3. Kiểm tra DNS/network từ destination đến source.
4. Kiểm tra TLS trust/hostname và thời hạn certificate.
5. Kiểm tra remote user có `monitor` và `read`.
6. Kiểm tra caller có quyền ghi destination và tạo index nếu cần.
7. Kiểm tra source `_source`, source index/alias, mapping và document lớn.
8. Đọc `failures`, `version_conflicts`, task state và logs của cả hai cluster.

Không tắt TLS verification, không mở allowlist `*:*`, không cấp superuser vĩnh viễn và không tăng heap/batch vô hạn để xử lý lỗi tạm thời.

## 14. Lab tổng hợp: chuyển dữ liệu từ cluster nguồn sang đích

Lab này cần **hai Elasticsearch cluster riêng** hoặc hai endpoint thử nghiệm mà bạn có quyền quản trị. Một cluster đơn lẻ không mô phỏng được `source.remote` thực tế. Thay các placeholder bằng host, port và credentials của lab; không đưa secret thật vào source code hay tài liệu.

### Bước 1 — Trên source: tạo index và dữ liệu

Chạy trên **Kibana Dev Tools của cluster nguồn**:

```http
PUT /lab_courses_v1
{
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "updated_at": {"type": "date"}
    }
  }
}

PUT /lab_courses_v1/_doc/1?refresh=wait_for
{
  "course_id": "java-core",
  "title": "Java Core căn bản",
  "category": "programming",
  "status": "PUBLISHED",
  "updated_at": "2026-11-29T09:00:00+07:00"
}

PUT /lab_courses_v1/_doc/2?refresh=wait_for
{
  "course_id": "spring-ai",
  "title": "Tích hợp AI với Spring",
  "category": "ai",
  "status": "PUBLISHED",
  "updated_at": "2026-11-29T09:30:00+07:00"
}

PUT /lab_courses_v1/_doc/3?refresh=wait_for
{
  "course_id": "draft-course",
  "title": "Khóa học đang soạn",
  "category": "programming",
  "status": "DRAFT",
  "updated_at": "2026-11-29T10:00:00+07:00"
}
```

Tạo user/API key riêng ở source với quyền `monitor` và `read` trên `lab_courses_v1`. Địa chỉ nguồn cần có TLS hợp lệ và truy cập được từ node đích.

### Bước 2 — Trên destination: cấu hình allowlist và TLS

Với self-managed Elastic Stack, cấu hình trong `elasticsearch.yml` của cluster đích:

```yaml
reindex.remote.whitelist:
  - "source-es.lab.example:9200"
```

Nếu dùng CA riêng, cấu hình `reindex.ssl.certificate_authorities` và các TLS settings cần thiết trên cluster đích; đưa password/passphrase vào Elasticsearch keystore. Áp dụng static setting theo quy trình restart phù hợp. Bước này do administrator cluster đích thực hiện.

Nếu dùng Elastic Cloud/Serverless, làm theo quy tắc remote endpoint của deployment type; không chỉnh `elasticsearch.yml` theo ví dụ self-managed.

### Bước 3 — Tạo index đích

Chạy trên **Kibana Dev Tools của cluster đích**:

```http
PUT /lab_courses_v2
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "updated_at": {"type": "date"}
    }
  }
}
```

`number_of_replicas: 0` chỉ nhằm giúp lab một node không bị yellow do replica unassigned; không dùng mặc định cho production cần chịu lỗi. Đích phải được tạo bằng principal có quyền quản trị index.

### Bước 4 — Chạy reindex remote có filter

Chạy trên **cluster đích**:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "remote": {
      "host": "https://source-es.lab.example:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "lab_courses_v1",
    "query": {
      "term": {
        "status": "PUBLISHED"
      }
    },
    "size": 100
  },
  "dest": {
    "index": "lab_courses_v2",
    "op_type": "create"
  }
}
```

Nếu source của bạn chạy HTTP/port khác trong lab, thay URL đúng thực tế; với Basic authentication, **bắt buộc HTTPS**. Nếu dùng API key, cấu hình header `Authorization` phù hợp. Kết quả mong đợi là hai document `java-core` và `spring-ai` được tạo ở đích; `draft-course` bị loại bởi query.

### Bước 5 — Đối chiếu kết quả trên destination

```http
GET /lab_courses_v2/_count

GET /lab_courses_v2/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {"course_id": "asc"}
  ]
}

GET /lab_courses_v2/_mapping
GET /_cluster/health/lab_courses_v2
```

Kỳ vọng `_count` bằng 2, cả hai document có `status=PUBLISHED`, mapping đúng như đã tạo và index health phù hợp với số node/replica của lab. Kiểm tra thêm ID và `_source` từng document.

### Bước 6 — Thử conflict có chủ đích

Tạo trước một document có cùng `_id` trên destination:

```http
PUT /lab_courses_v2/_doc/1?refresh=wait_for
{
  "course_id": "existing-course",
  "title": "Dữ liệu có sẵn tại đích",
  "category": "test",
  "status": "DRAFT",
  "updated_at": "2026-11-29T11:00:00Z"
}
```

Chạy lại một request nhỏ với `op_type: create` cho document ID 1. Elasticsearch sẽ gặp version conflict vì ID đã tồn tại. Nếu đặt `conflicts: proceed`, task tiếp tục với document khác và đếm conflict; document ID 1 **không bị merge**. Nếu bỏ `op_type: create`, default index có thể ghi đè document hiện có.

Lab này giúp thấy rõ tại sao phải biết destination có dữ liệu trước khi reindex.

### Bước 7 — Dọn dữ liệu lab

Chỉ trên hai cluster thử nghiệm do bạn quản lý:

```http
DELETE /lab_courses_v1
```

```http
DELETE /lab_courses_v2
```

Xác nhận đúng endpoint cluster trước khi xóa. Các lệnh trên xóa index và toàn bộ document của chúng.

## 15. Checklist trước khi cutover

### Nguồn và đích

- [ ] Đã xác định đúng source/destination cluster, version, index/alias/data stream và hướng tương thích.
- [ ] `_source` được bật cho document cần copy.
- [ ] Mapping, settings, templates, pipeline, aliases và lifecycle của destination đã được tạo rõ ràng.
- [ ] Destination đủ disk, shard capacity, CPU, heap và replica allocation.
- [ ] Đã quyết định xử lý ID collision, routing, external version và conflict.

### Mạng và bảo mật

- [ ] Node đích truy cập được source HTTP(S) qua network/DNS/firewall.
- [ ] Remote host/port nằm trong allowlist hẹp, cấu hình trên các node điều phối cần thiết.
- [ ] TLS certificate/CA/hostname được xác minh đầy đủ; không dùng `verification_mode: none`.
- [ ] Remote user chỉ có `monitor` và `read` cần thiết trên source.
- [ ] Caller có quyền `write` destination và quyền tạo index nếu cần.
- [ ] API key/password được giữ trong secret store/keystore thích hợp, không commit hoặc ghi log.
- [ ] Có kế hoạch rotate/revoke credentials sau migration.

### Thực thi và xác minh

- [ ] Đã thử với một tập nhỏ và kiểm tra query, mapping, pipeline.
- [ ] Đã chọn batch size theo document size và giới hạn buffer remote.
- [ ] Đã đặt throttle phù hợp với workload production.
- [ ] Đã chạy async task nếu thời gian migration dài và lưu task ID.
- [ ] Đã kiểm tra `failures`, `version_conflicts`, `timed_out`, `created`, `updated`, `noops`.
- [ ] Đã đối chiếu document count theo cùng query và kiểm tra sample/aggregate.
- [ ] Đã có phương án catch-up cho create/update/delete phát sinh sau snapshot.
- [ ] Đã xác định cửa sổ cutover, endpoint ứng dụng, rollback và thời gian giữ source.
- [ ] Đã kiểm tra kết quả search/aggregation và SLO sau khi chuyển.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Remote reindex được gọi trên cluster nào? Node nào kết nối HTTP đến source?  
*Đáp án:* Gọi `POST /_reindex` trên **destination**; các node đích điều phối reindex kết nối đến source.

**Câu 2.** Vì sao mở port source từ laptop admin vẫn chưa đủ?  
*Đáp án:* Kết nối remote được thực hiện từ **node/network của destination cluster**, không phải trình duyệt/laptop.

**Câu 3.** Trên self-managed, `reindex.remote.whitelist` được cấu hình ở đâu và có hỗ trợ wildcard không?  
*Đáp án:* Trong `elasticsearch.yml` của destination; hỗ trợ pattern nhưng production nên giới hạn host/port cụ thể.

**Câu 4.** Remote source user cần quyền gì?  
*Đáp án:* Cluster privilege `monitor` và index privilege `read` trên source index/alias/data stream.

**Câu 5.** `_reindex` có tự copy mappings, settings và aliases từ source không?  
*Đáp án:* Không. Phải chuẩn bị destination và các tài nguyên liên quan trước.

**Câu 6.** Vì sao phải dùng HTTPS với Basic authentication/API key?  
*Đáp án:* Để credential và nội dung request được bảo vệ trên đường truyền; HTTP không mã hóa có thể làm lộ secret.

**Câu 7.** Remote reindex có hỗ trợ `slices: auto` không?  
*Đáp án:* Không hỗ trợ manual/automatic slicing cho remote source. Có thể chia thành các query partition không chồng lấn nếu quản lý cẩn thận.

**Câu 8.** Khi destination có cùng `_id`, default reindex có thể làm gì?  
*Đáp án:* Với `op_type: index` mặc định, document đích có thể bị ghi đè. `op_type: create` chỉ tạo ID chưa tồn tại và báo conflict nếu trùng.

**Câu 9.** `conflicts: proceed` có merge dữ liệu conflict không?  
*Đáp án:* Không. Nó cho phép tiến trình tiếp tục và đếm conflict; document bị conflict không được tự merge.

**Câu 10.** Vì sao reindex ban đầu không đủ để chuyển cluster khi source vẫn nhận ghi?  
*Đáp án:* Reindex đọc snapshot; các thay đổi mới và thao tác xóa sau snapshot không tự động được chuyển. Cần catch-up/CDC hoặc cửa sổ dừng ghi.

**Câu 11.** Alias có thể được swap nguyên tử xuyên qua hai cluster không?  
*Đáp án:* Không. Alias chỉ thuộc một cluster; chuyển ứng dụng giữa hai cluster cần đổi endpoint/connection riêng.

**Câu 12.** Khi nào nên xem snapshot/restore thay cho remote reindex?  
*Đáp án:* Khi cần di chuyển index tương thích, không cần lọc/transform từng document và có repository/phiên bản phù hợp.

## 17. Tài liệu tham khảo chính thức

1. [Reindex API — Elasticsearch 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/docs-reindex.html).
2. [Reindex documents API — Elasticsearch hiện hành](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
3. [Reindex indices — ví dụ, async task, conflicts và vận hành](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices).
4. [Index management settings — `reindex.remote.whitelist`, blocklist và TLS](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-management-settings).
5. [Security privileges — cluster và index privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
6. [Elasticsearch secure settings và keystore](https://www.elastic.co/docs/deploy-manage/security/secure-settings).
7. [TLS/SSL settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings).
8. [Bulk API — cơ chế ghi batch](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
9. [Task management API — theo dõi và hủy task](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-tasks).
10. [Reindex rethrottle API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex-rethrottle).
11. [Cross-cluster search](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/cross-cluster-search).
12. [Cross-cluster replication](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cross-cluster-replication-settings).
13. [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore).
14. [Elastic Cloud Serverless — giới hạn và hành vi deployment](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/serverless).

Tên setting, quyền và giới hạn remote host có thể thay đổi theo version/deployment. Khi thực hiện migration thật, đối chiếu Reindex API, Index Management Settings và Security Privileges của đúng phiên bản destination và source.

## 18. Dọn dữ liệu lab

Sau khi xác minh xong, chỉ xóa các index được tạo trong lab trên đúng cluster thử nghiệm:

```http
DELETE /lab_courses_v1
```

```http
DELETE /lab_courses_v2
```

Các lệnh xóa index và toàn bộ document bên trong. Không chạy trên production hoặc tài nguyên dùng chung.
