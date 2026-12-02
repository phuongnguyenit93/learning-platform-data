# Sử dụng Kibana Dev Tools và curl để gửi yêu cầu đến Elasticsearch

## 1. Mục tiêu và vị trí của bài học

Trong chương **Môi trường** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, chúng ta thực hành gửi yêu cầu trực tiếp đến Elasticsearch bằng **Kibana Dev Tools Console** và **curl**. Đây là hai công cụ nền tảng để kiểm tra kết nối, tạo index, lập chỉ mục document, thử Query DSL, xem aggregation và chẩn đoán lỗi trước khi tích hợp Java hoặc Spring Data Elasticsearch.

Lộ trình học Elasticsearch còn bao gồm mapping, analyzer, relevance scoring, vector search, tối ưu truy vấn, quản trị shard, bảo mật và sao lưu. Khi đã biết gửi và đọc một HTTP request, bạn có thể tái sử dụng cách làm trong các phần sau mà không cần viết ứng dụng Java cho từng thử nghiệm nhỏ.

Sau bài này, bạn có thể:

1. Phân biệt điểm truy cập vào **Kibana** và endpoint **Elasticsearch REST API**.
2. Gửi các request `GET`, `PUT`, `POST`, `DELETE` bằng Console và curl.
3. Viết body JSON, xác thực và kiểm tra HTTPS/TLS khi gọi Elasticsearch.
4. Đọc mã HTTP, nội dung phản hồi và xử lý lỗi cấu hình thường gặp.
5. Thực hiện một quy trình nhỏ: tạo index → ghi document → tìm kiếm → aggregation → kiểm tra kết quả.

## 2. Hiểu đúng vai trò của Kibana, Console và curl

**Elasticsearch** cung cấp các HTTP REST API, thường thông qua endpoint như `https://localhost:9200` ở môi trường cài đặt trực tiếp. **Kibana** là ứng dụng web kết nối tới Elasticsearch, có thể được truy cập qua địa chỉ riêng, chẳng hạn `http://localhost:5601` ở môi trường phát triển. Những địa chỉ và cổng này chỉ là ví dụ phổ biến; hãy dùng endpoint thực tế được cấp cho môi trường của bạn.

**Dev Tools Console** là giao diện trong Kibana để viết và chạy API request bằng cú pháp HTTP rút gọn. **curl** là công cụ dòng lệnh gửi HTTP request trực tiếp đến endpoint Elasticsearch và thường được sử dụng trong terminal, script hoặc quy trình kiểm tra tự động.

| Tiêu chí | Kibana Dev Tools Console | curl |
|---|---|---|
| Nơi sử dụng | Trình duyệt, bên trong Kibana. | Terminal trên Linux, macOS, Windows hoặc môi trường chạy script. |
| Cú pháp chính | `GET /_cluster/health` | `curl -X GET "https://...:9200/_cluster/health"` |
| URL | Thường ghi **đường dẫn API tương đối** vì Console đã biết kết nối đến cluster. | Cần **URL đầy đủ** gồm giao thức, host, cổng và đường dẫn. |
| Xác thực | Thông qua phiên làm việc và quyền của người dùng trong Kibana. | Tự cung cấp credential hoặc API key theo cấu hình Elasticsearch. |
| Body và header | Editor hỗ trợ JSON, gợi ý cú pháp và định dạng. | Truyền `-H` và `--data-binary`, hoặc đọc body từ file/STDIN. |
| Điểm mạnh | Thử API, đối chiếu JSON và đọc phản hồi nhanh. | Dễ gọi từ CLI, tài liệu tái lập, script và môi trường không có Kibana. |

```mermaid
flowchart LR
    B["Trình duyệt"] --> K["Kibana / Dev Tools Console"]
    K --> E["Elasticsearch REST API"]
    T["Terminal / curl"] --> E
    E --> I["Index và các shard"]
```

Các request trong Console như `GET /_search` mặc định hướng đến **Elasticsearch API**. Console cũng có thể gọi **Kibana API** bằng tiền tố `kbn:`, ví dụ `GET kbn:/api/...`; API Kibana và API Elasticsearch là hai nhóm endpoint khác nhau. Không lấy URL trang Kibana trên cổng `5601` thay cho URL Elasticsearch trên cổng `9200` khi chuyển request Elasticsearch sang curl.

## 3. Chuẩn bị môi trường và kết nối

### 3.1. Điều kiện thực hành

Cần có:

- Một Elasticsearch cluster đang chạy và có endpoint HTTP(S) truy cập được từ máy thực hành.
- Kibana kết nối tới cluster nếu thực hành với Console; tài khoản có quyền sử dụng Dev Tools và gọi API tương ứng.
- `curl` trong terminal nếu thực hành CLI. Kiểm tra bằng `curl --version` (trên Windows PowerShell nên dùng `curl.exe --version`).
- Thông tin xác thực phù hợp, chẳng hạn tên người dùng/mật khẩu hoặc API key; nếu Elasticsearch dùng HTTPS với CA riêng thì cần **CA certificate** được tin cậy.
- Quyền tạo index và ghi document nếu muốn chạy ví dụ có thao tác thay đổi dữ liệu.

Với nhiều bản cài Elasticsearch tự quản lý từ phiên bản 8 trở lên, cơ chế tự cấu hình bảo mật khi khởi tạo lần đầu sẽ bật xác thực và TLS cho HTTP, tạo mật khẩu ban đầu và chứng chỉ CA, thường có tên `http_ca.crt`. Một số cách cài đặt hoặc cấu hình có thể khác, vì vậy cần dựa vào endpoint, credential và CA **thực tế** của cluster đang học.

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Elasticsearch URL | `https://localhost:9200` | Đích REST API của Elasticsearch. |
| Kibana URL | `http://localhost:5601` | Giao diện web nơi mở Dev Tools. |
| CA certificate | `./http_ca.crt` | File để curl xác minh chứng chỉ HTTPS do CA của cluster ký. |
| User | `elastic` | Tài khoản quản trị thường có trong môi trường lab mới cài; nên dùng tài khoản có quyền tối thiểu cho ứng dụng thật. |
| Index thực hành | `lab-env-007-products` | Index riêng của bài, tránh ghi nhầm vào dữ liệu thật. |

**Lưu ý:** `localhost` chỉ máy đang chạy lệnh. Khi curl chạy trong container, máy ảo hoặc máy khác với Elasticsearch, `localhost:9200` có thể là địa chỉ sai; cần thay bằng DNS/IP và cổng đã được công bố đúng cách.

### 3.2. Kiểm tra bằng Kibana Dev Tools

1. Mở Kibana và đăng nhập.
2. Tìm **Dev Tools** từ menu điều hướng hoặc thanh tìm kiếm toàn cục, rồi mở **Console**.
3. Nhập một request đơn giản và bấm nút chạy hoặc tổ hợp `Ctrl + Enter` (`Cmd + Enter` trên macOS) khi con trỏ đặt trong request.

```http
GET /

GET /_cluster/health?pretty
```

Console nhận nhiều request trong cùng editor; hãy chọn hoặc đặt con trỏ đúng request cần chạy. Request `GET /` thường trả thông tin tên node, cluster và phiên bản Elasticsearch. `GET /_cluster/health` trả thông tin sức khỏe cluster, bao gồm `status` (`green`, `yellow` hoặc `red`) và số shard ở các trạng thái liên quan.

Một phản hồi minh họa **được rút gọn**, không phải giá trị phải xuất hiện y hệt:

```json
{
  "cluster_name": "search-lab",
  "status": "yellow",
  "number_of_nodes": 1,
  "active_primary_shards": 2,
  "unassigned_shards": 1
}
```

`yellow` không tự động có nghĩa dịch vụ không hoạt động: trong cluster một data node, replica thường chưa thể được phân bổ vì không được đặt cùng node với primary tương ứng. Trạng thái thực tế phải được đọc từ phản hồi của **cluster của bạn**.

### 3.3. Kiểm tra bằng curl với HTTPS

Ví dụ cho **Bash, Zsh, Git Bash hoặc WSL**, giả sử endpoint và file CA ở đúng vị trí sau:

```bash
ES_URL='https://localhost:9200'
ES_CA='./http_ca.crt'

# curl hỏi mật khẩu của người dùng elastic thay vì ghi mật khẩu trực tiếp trong lệnh.
curl --cacert "$ES_CA" --user elastic "$ES_URL/"

curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/_cluster/health?pretty"
```

`--cacert` giúp curl tin cậy CA ký chứng chỉ HTTP của Elasticsearch; `--user elastic` yêu cầu Basic authentication và thông thường sẽ nhắc nhập mật khẩu khi chưa được truyền kèm. Nếu CA đã nằm trong kho chứng chỉ mà curl sử dụng, tùy môi trường có thể không cần chỉ định `--cacert`.

Với cluster cấu hình HTTP không mã hóa chỉ dành cho môi trường nội bộ đã chủ đích tắt TLS, địa chỉ có thể là `http://...`. Không tự động đổi `https` thành `http` khi kết nối thất bại: cần xác nhận cấu hình thực tế. Không dùng `-k`/`--insecure` làm cách khắc phục mặc định cho lỗi chứng chỉ.

## 4. Cú pháp request trong Kibana Console

Một request trong Console có dạng:

```http
METHOD /duong-dan-api?query_parameter=value
{
  "field": "value"
}
```

- `METHOD` là phương thức HTTP như `GET`, `PUT`, `POST`, `DELETE`.
- `/duong-dan-api` là đường dẫn, ví dụ `/_search`, `/_cluster/health`, `/ten-index/_doc/id`.
- Phần `?query_parameter=value` là tham số URL; không phải JSON body.
- JSON body xuất hiện ngay dưới dòng phương thức/đường dẫn khi API yêu cầu nội dung.
- Trong Console có thể viết comment bằng `#` hoặc `//`. Khi chuyển nguyên văn JSON sang curl/file `.json`, phải bỏ comment vì JSON chuẩn không cho phép comment.

Ví dụ:

```http
# Xem sức khỏe cluster
GET /_cluster/health?pretty

# Xem index và số document
GET /_cat/indices?v

# Chạy search với JSON body
GET /_search
{
  "query": {
    "match_all": {}
  },
  "size": 3
}
```

Console hỗ trợ gợi ý API, tự căn chỉnh nội dung, lịch sử request và xem phản hồi gồm **HTTP status**, JSON response cùng thời gian thực thi. Chức năng **Copy as → cURL** có thể xuất một request thành lệnh curl; khi chạy lệnh đã sao chép bên ngoài Kibana, thường vẫn phải bổ sung xác thực, URL và CA phù hợp với môi trường thực tế.

## 5. Thực hành hoàn chỉnh bằng Dev Tools

Tình huống: một cửa hàng muốn lập chỉ mục sản phẩm và tìm kiếm theo tiêu đề, lọc theo danh mục, đồng thời thống kê số sản phẩm theo thương hiệu. Ta dùng index `lab-env-007-products` để tách khỏi dữ liệu thật. Mỗi đoạn bên dưới là một request có thể thực hiện trong Console.

### Bước 1: Tạo index và mapping

```http
PUT /lab-env-007-products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
```

Ý nghĩa:

- `PUT /lab-env-007-products` tạo index mới; thông thường phản hồi thành công có `acknowledged: true` và `index` là tên vừa tạo.
- `title` kiểu `text` dành cho tìm kiếm toàn văn; `brand`, `category` kiểu `keyword` dành cho lọc và aggregation chính xác.
- `number_of_shards: 1` tạo một primary shard; `number_of_replicas: 0` phù hợp **chỉ cho lab một data node** để không có replica chờ phân bổ. Hệ thống cần chịu lỗi phải có thiết kế replica, node và snapshot phù hợp.

Nếu index đã tồn tại, Elasticsearch có thể trả lỗi `resource_already_exists_exception`; dùng index tên mới hoặc chủ động kiểm tra index hiện có, không tự động xóa dữ liệu để chạy lại ví dụ.

### Bước 2: Ghi hai document với ID tự chọn

```http
PUT /lab-env-007-products/_doc/p001
{
  "title": "Tai nghe Bluetooth khong day",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true
}

PUT /lab-env-007-products/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 690000,
  "in_stock": false
}
```

Ở đây `_doc` là đường dẫn Document API, `p001` và `p002` là ID được ứng dụng gán. Nếu `PUT` cùng ID thêm lần nữa, nội dung document ở ID đó sẽ được ghi đè. Phản hồi thành công thường có `_index`, `_id`, `_version` và `result` (`created` hoặc `updated`).

Xem lại document cụ thể:

```http
GET /lab-env-007-products/_doc/p001
```

Phản hồi chứa `_source` với JSON đã gửi nếu tính năng lưu `_source` đang bật. Đọc theo ID và tìm kiếm toàn văn có đặc điểm thời điểm nhìn thấy dữ liệu khác nhau: Elasticsearch là hệ thống **near real-time search**.

### Bước 3: Refresh rồi tìm kiếm

Để bài lab có thể thấy document vừa ghi trong kết quả tìm kiếm mà không phải chờ refresh tự động:

```http
POST /lab-env-007-products/_refresh
```

Chỉ gọi refresh thủ công có chủ đích khi học hoặc khi nghiệp vụ thực sự yêu cầu; gọi sau mọi document gây tốn tài nguyên. Tìm document chứa từ `Bluetooth` trong tiêu đề:

```http
GET /lab-env-007-products/_search
{
  "query": {
    "match": {
      "title": "Bluetooth"
    }
  }
}
```

Với hai document mẫu, ta dự kiến nhận **hai hit** trong `hits.hits`, có `_id` là `p001` và `p002`. Field `title` được phân tích bằng analyzer; `match` là truy vấn toàn văn, khác với so khớp chính xác của `term` trên `keyword`.

Lọc danh mục và thống kê thương hiệu:

```http
GET /lab-env-007-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

Với dữ liệu vừa tạo, bucket `Acme Audio` trong `aggregations.by_brand.buckets` có `doc_count: 2`. `size: 0` chỉ bỏ danh sách hit trong phản hồi, không bỏ bước tính aggregation.

### Bước 4: Xem thông tin index và shard

```http
GET /lab-env-007-products/_mapping
GET /lab-env-007-products/_settings
GET /_cat/indices/lab-env-007-products?v
GET /_cat/shards/lab-env-007-products?v
```

`_mapping` cho biết kiểu field; `_settings` cho biết các cấu hình index; `_cat/indices` và `_cat/shards` hữu ích khi quan sát số document, shard, replica và trạng thái phân bổ. CAT API chủ yếu phục vụ người vận hành đọc dữ liệu; với chương trình tự động, ưu tiên API JSON ổn định hơn khi thích hợp.

## 6. Gửi các request tương đương bằng curl

Trong curl, bạn phải diễn đạt đầy đủ phương thức, URL, xác thực, TLS và header. Những lệnh dưới đây dành cho **Bash/Zsh/Git Bash/WSL**, giả định các biến `ES_URL`, `ES_CA` đã được khai báo như mục 3 và index bài lab đã được tạo.

### 6.1. Đọc thông tin cluster và một document

```bash
# GET mặc định, không cần -X GET.
curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/_cluster/health?pretty"

curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/lab-env-007-products/_doc/p001?pretty"
```

`?pretty` chỉ định dạng JSON phản hồi dễ đọc, không làm thay đổi kết quả nghiệp vụ. Trước khi so sánh hai công cụ, xác nhận rằng Console và curl đang trỏ **cùng một cluster** và người dùng có quyền tương ứng.

### 6.2. Ghi document bằng PUT và body JSON

Lệnh sau thêm document `p003` vào index thực hành:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request PUT \
  "$ES_URL/lab-env-007-products/_doc/p003?refresh=wait_for" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "title": "Bluetooth headset for travel",
    "brand": "Demo Brand",
    "category": "audio",
    "price_vnd": 899000,
    "in_stock": true
  }'
```

Giải thích các phần:

| Phần lệnh | Vai trò |
|---|---|
| `--request PUT` / `-X PUT` | Chọn phương thức HTTP. |
| `--header 'Content-Type: application/json'` / `-H ...` | Thông báo body gửi đi là JSON. |
| `--data-binary '...'` | Chuyển nguyên nội dung body theo chuỗi hoặc file; phù hợp khi muốn bảo toàn nội dung JSON. |
| `--cacert "$ES_CA"` | Kiểm tra chứng chỉ TLS từ CA tin cậy của cluster. |
| `--user elastic` / `-u elastic` | Dùng Basic authentication; khi không cung cấp mật khẩu, curl có thể nhắc nhập. |
| `?refresh=wait_for` | Chờ một đợt refresh thích hợp để document đã ghi có thể thấy trong search trước khi request ghi kết thúc. |

Tài liệu JSON phải dùng encoding **UTF-8**. Cú pháp dấu nháy đơn bao trùm JSON trong ví dụ này được thiết kế cho Bash/Zsh; **không thể giả định cách quote tương tự hoạt động y hệt trong Windows PowerShell**.

### 6.3. Gửi truy vấn Query DSL

Console cho phép `GET` kèm body. Với curl ta có thể dùng `POST /_search` (API search hỗ trợ cả `GET` và `POST`) để biểu diễn dễ dàng request có JSON body:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request POST \
  "$ES_URL/lab-env-007-products/_search?pretty" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "query": {
      "match": { "title": "Bluetooth" }
    }
  }'
```

Do đã thêm `p003`, kết quả ví dụ này dự kiến có **ba hit** (`p001`, `p002`, `p003`) sau khi đã refresh các document cũ. Việc sử dụng `--data-binary` hoặc `--data` với curl mà không chỉ định `--request` sẽ khiến curl mặc định thực hiện **POST** trong nhiều tình huống; vì thế phải kiểm tra đúng phương thức mà endpoint cho phép.

Đối với dữ liệu dài, có thể lưu body JSON vào file trên máy đang chạy curl rồi gửi bằng `--data-binary @request.json`. Cách này giảm rủi ro lỗi dấu nháy khi viết lệnh dài:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request POST \
  "$ES_URL/lab-env-007-products/_search" \
  --header 'Content-Type: application/json' \
  --data-binary @request.json
```

Ở ví dụ cuối, `request.json` phải được người học tạo trước, chứa một JSON body hợp lệ tương tự truy vấn phía trên; đây không phải một file có sẵn trong module.

### 6.4. Trường hợp dùng API key

Nếu môi trường cấp một API key có quyền phù hợp, Elasticsearch nhận header `Authorization: ApiKey ...`. Ví dụ với biến môi trường `ES_API_KEY` đã được nạp an toàn trước đó và chứa **encoded API key**:

```bash
curl --cacert "$ES_CA" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  "$ES_URL/_cluster/health?pretty"
```

Không ghi API key thật vào bài giảng, commit Git, log terminal hoặc ảnh chụp màn hình. Không nhầm **encoded API key** với cặp `id` và `api_key` tách rời trong phản hồi tạo key. Quyền của key phải vừa đủ cho endpoint đang gọi; nhiều API quản trị cluster yêu cầu quyền khác API đọc index.

## 7. Dùng curl trên Windows PowerShell

Trong **Windows PowerShell 5.1**, từ `curl` có thể là alias của `Invoke-WebRequest` thay vì chương trình curl thực. Dùng **`curl.exe`** khi muốn chắc chắn chạy curl theo đúng các tùy chọn trong bài. Trong PowerShell, các biến được tham chiếu bằng `$env:...` hoặc `$tenBien`, và ký tự xuống dòng của Bash (`\`) không phải cú pháp nối lệnh của PowerShell.

Ví dụ kiểm tra cluster bằng PowerShell (chạy trên máy có `curl.exe`):

```powershell
$esUrl = 'https://localhost:9200'
$esCa = '.\http_ca.crt'

curl.exe --cacert $esCa --user elastic "$esUrl/_cluster/health?pretty"
```

Khi cần body JSON có nhiều dấu nháy và ký tự tiếng Việt, cách ít phụ thuộc vào quy tắc quote của từng phiên bản PowerShell là viết body ra file **UTF-8 không BOM**, sau đó dùng `--data-binary @file`:

```powershell
$json = @'
{
  "query": {
    "match": { "title": "Bluetooth" }
  }
}
'@

$bodyPath = Join-Path (Get-Location) 'es-search-request.json'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($bodyPath, $json, $utf8NoBom)

curl.exe --cacert $esCa --user elastic --request POST "$esUrl/lab-env-007-products/_search" --header 'Content-Type: application/json' --data-binary '@es-search-request.json'
```

Lệnh này tạo file `es-search-request.json` **trên máy của người học** ở thư mục PowerShell hiện hành; có thể xóa file thực hành sau khi chạy. Với PowerShell 7, thao tác UTF-8 mặc định khác PowerShell 5.1, nhưng cách viết file không BOM ở trên vẫn biểu đạt rõ encoding yêu cầu.

## 8. Cách đọc phản hồi và chẩn đoán lỗi

Một HTTP response gồm **status code**, **header** và **body**. Elasticsearch thường phản hồi JSON có cấu trúc mô tả kết quả thành công hoặc lỗi, ví dụ:

```json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [unknown-index]"
  },
  "status": 404
}
```

Đây là hình dạng phản hồi minh họa rút gọn, không phải cấu trúc lỗi đầy đủ của mọi phiên bản.

Trong Console, xem status bên cạnh khung phản hồi. Với curl, có thể xem cả header bằng `-i`, chỉ in header bằng `-I` **khi endpoint hỗ trợ phương thức HEAD**, hoặc thêm `-w` để in mã HTTP:

```bash
curl --cacert "$ES_CA" --user elastic \
  --silent --show-error \
  --write-out '\nHTTP status: %{http_code}\n' \
  "$ES_URL/_cluster/health?pretty"
```

`--silent --show-error` giảm thông tin tiến trình nhưng vẫn hiện lỗi mạng; không tự khiến curl báo exit code khác 0 cho mọi HTTP 4xx/5xx. Khi tự động hóa, cần kiểm tra cả mã HTTP hoặc chọn cờ xử lý lỗi phù hợp với phiên bản curl đang dùng.

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `curl: (7) Failed to connect` / connection refused | Elasticsearch chưa chạy, sai host/cổng, endpoint chưa được mở. | Kiểm tra dịch vụ, URL, network hoặc port mapping container. |
| `curl: (60) SSL certificate problem` | CA chưa được tin cậy, thiếu CA hoặc certificate/hostname không hợp lệ. | Dùng CA đúng, kiểm tra tên host trên chứng chỉ và cấu hình TLS. |
| Lỗi HTTP/HTTPS, ví dụ server từ chối plaintext | Đang gọi `http://` vào endpoint chỉ cho phép HTTPS, hoặc ngược lại. | Xác nhận protocol từ cấu hình/deployment thực tế. |
| HTTP `400` | Body JSON sai cú pháp hoặc tham số API không hợp lệ. | Đọc `error.type` và `error.reason`; kiểm tra dấu ngoặc, dấu phẩy, kiểu dữ liệu, `Content-Type`. |
| HTTP `401` | Chưa gửi xác thực hoặc credential không hợp lệ. | Kiểm tra tài khoản/mật khẩu, API key, header `Authorization`. |
| HTTP `403` | Đã xác thực nhưng thiếu quyền để thực hiện thao tác. | Kiểm tra quyền tài khoản hoặc role/API key tương ứng API. |
| HTTP `404` | Index hoặc đường dẫn API không tồn tại, tùy request. | So lại tên index, ID, endpoint và phương thức. |
| HTTP `405` | Phương thức HTTP không được endpoint hỗ trợ. | Đối chiếu REST API; ví dụ `POST /_search` khi gửi body từ curl. |
| HTTP `409` | Xung đột thao tác, phiên bản hoặc tài nguyên tùy API. | Đọc chi tiết lỗi trước khi thử lại. |
| HTTP `429` / `503` | Cluster từ chối/tạm thời không thể xử lý do tải, trạng thái hoặc tài nguyên. | Kiểm tra sức khỏe, tải, log và chính sách retry có giới hạn. |

### Quy trình xử lý một request lỗi

1. Xác nhận **đích** đang gọi là Elasticsearch hay Kibana, có đúng scheme/host/port không.
2. Với curl, kiểm tra kết nối và chứng chỉ TLS trước khi kiểm tra Query DSL.
3. Xem **HTTP status** và `error.type`, `error.reason` trong JSON phản hồi.
4. Kiểm tra phương thức HTTP, tên index, đường dẫn, query parameters, JSON và `Content-Type`.
5. Kiểm tra quyền của credential/API key, sau đó mới xem các yếu tố shard/cluster nếu lỗi liên quan tới dữ liệu.

Hãy thử thay `GET /lab-env-007-products/_doc/p001` thành `GET /lab-env-007-products/_doc/unknown` để quan sát ý nghĩa `found: false` và HTTP `404` khi document không tồn tại; sau đó so sánh với lỗi index không tồn tại (`GET /unknown-index/_search`). Cả hai có thể cùng mã `404` nhưng ý nghĩa khác nhau.

## 9. Thói quen vận hành an toàn khi thực hành

- **Luôn chọn đúng cluster và index:** tên index `lab-env-007-products` trong bài chỉ là dữ liệu mẫu; `PUT`, `POST` và `DELETE` có thể thay đổi dữ liệu thật nếu trỏ sai môi trường.
- **Giữ bí mật credential:** không đưa mật khẩu vào URL, file được commit, transcript hoặc screenshot; ưu tiên tài khoản và API key có quyền tối thiểu. Lệnh `curl -u elastic` với mật khẩu được nhập tương tác phù hợp cho lab nhỏ.
- **Duy trì kiểm tra TLS:** dùng CA tin cậy, kiểm tra hostname và dùng HTTPS cho đường truyền có thông tin nhạy cảm.
- **Giữ request tái lập được:** ghi rõ phương thức, URL, JSON, header cần thiết, phiên bản API và điều kiện đầu vào. Console có History và chức năng Copy as để tiện thử nghiệm.
- **Hiểu tác động của refresh:** dữ liệu vừa ghi có thể đọc theo ID trước khi xuất hiện trong tìm kiếm; `?refresh=wait_for` hoặc refresh thủ công chỉ nên dùng khi có lý do.
- **Chỉ xóa khi chủ động:** muốn dọn index thực hành, phải chắc chắn rằng đây là index riêng của bạn rồi mới chạy request dưới đây. Lệnh này xóa toàn bộ document và cấu hình của index đó:

```http
# CHỈ dùng sau khi đã xác nhận đúng index của bài lab.
DELETE /lab-env-007-products
```

Không chạy lệnh xóa trước khi hoàn thành các ví dụ truy vấn và đối chiếu kết quả.

## 10. Bài tập củng cố

1. Trong Dev Tools, dùng `GET /` và `GET /_cluster/health?pretty` để ghi nhận tên cluster, phiên bản Elasticsearch và trạng thái hiện tại. Chạy lệnh curl tương đương và so sánh phản hồi.
2. Tạo index `lab-env-007-products`, thêm `p001` và `p002`; giải thích vì sao `title` chọn `text` nhưng `brand` chọn `keyword`.
3. Gửi truy vấn `match` từ cả Console và curl; xác nhận `_id` và số hit sau refresh. Sau khi thêm `p003`, giải thích vì sao số hit tăng từ 2 lên 3.
4. Gửi `term` query với `category: audio` và một `terms` aggregation trên `brand`; dự đoán và kiểm tra `doc_count` của từng bucket sau khi có đủ ba document.
5. Cố tình gọi một document ID không tồn tại và một index không tồn tại. So sánh HTTP status và JSON body, phân biệt lỗi với tình trạng dữ liệu không có kết quả.
6. Giải thích vì sao lệnh `curl` chạy được trên máy host nhưng lỗi khi thay `localhost` và chạy trong một container khác.

**Tự kiểm tra kết quả mong đợi:** trước khi thêm `p003`, truy vấn `match` theo `Bluetooth` có 2 hit và bucket `Acme Audio` có 2 document; sau khi thêm `p003`, truy vấn `match` có 3 hit, `Acme Audio` vẫn có 2 và `Demo Brand` có 1. Các số liệu này đúng khi chỉ có ba document mẫu trong index và quá trình ghi/refresh đã hoàn tất.

## 11. Tài liệu tham khảo

- [Elastic — Run API requests with Console](https://www.elastic.co/docs/explore-analyze/query-filter/tools/console): cú pháp, cách chạy request, comment, lịch sử, Copy as và các chức năng của Console.
- [Elastic — Elasticsearch API conventions](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions): giao thức HTTP, yêu cầu `Content-Type` và UTF-8 cho JSON.
- [Elastic — Automatic security setup](https://www.elastic.co/docs/deploy-manage/security/self-auto-setup): cách bảo mật được cấu hình tự động và chứng chỉ `http_ca.crt`.
- [Elastic — Set up security in self-managed deployments](https://www.elastic.co/docs/deploy-manage/security/self-setup): lưu ý khi bật xác thực, TLS và cấu hình Kibana.
- [curl — Everything curl](https://everything.curl.dev/): cách dùng phương thức HTTP, header, body, chứng chỉ và mã lỗi trong curl.
