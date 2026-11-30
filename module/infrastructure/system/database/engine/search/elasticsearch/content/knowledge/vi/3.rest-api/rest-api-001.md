# Cấu trúc endpoint, HTTP method, query parameter và JSON body

## 1. REST API là cửa vào Elasticsearch

Elasticsearch cung cấp **HTTP REST API** để ứng dụng tạo index, ghi document, đọc dữ liệu, tìm kiếm, aggregation và thực hiện một số tác vụ quản trị. Một lệnh gọi API gồm: **HTTP method**, **endpoint (URL/path)**, **query parameter** nếu cần, **request headers** và **request body** nếu endpoint chấp nhận. Phản hồi trả về **HTTP status**, **headers** và thường là một **JSON response body**.

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, việc nắm chắc cú pháp API là nền tảng để thực hành lập chỉ mục, mapping, analyzer, Query DSL, relevance scoring, aggregation, vector search, quản trị shard, bảo mật, sao lưu và kết nối từ Java hoặc Spring Data Elasticsearch. Bài này tập trung vào **cách thiết kế, gửi và đọc một HTTP request Elasticsearch**, chưa đi sâu vào tối ưu từng loại truy vấn.

Mục tiêu sau bài học:

- Phân biệt phần **đường dẫn API** với **query string** và **JSON body**.
- Chọn đúng GET, HEAD, PUT, POST, DELETE cho các thao tác phổ biến.
- Hiểu những endpoint có tham số đường dẫn như tên index, ID document và những endpoint có tên bắt đầu bằng dấu gạch dưới.
- Đọc được các JSON body của thao tác indexing, update, search và hiểu điểm khác biệt của NDJSON trong Bulk API.
- Nhận diện mã trạng thái HTTP và dữ liệu phản hồi để xử lý lỗi đúng trong chương trình Java.

## 2. Giải phẫu một HTTP request

Xét lệnh tìm kiếm:

~~~http
POST /products/_search?pretty=true HTTP/1.1
Host: es.example.com
Authorization: ApiKey <API_KEY>
Content-Type: application/json
Accept: application/json

{
  "query": {
    "match": {
      "name": "bluetooth"
    }
  },
  "size": 5
}
~~~

Đọc các thành phần từ ngoài vào trong:

| Thành phần | Ví dụ | Chức năng |
|---|---|---|
| Scheme | https | Giao thức kết nối; dùng HTTPS để bảo vệ dữ liệu và thông tin xác thực |
| Host/port | es.example.com:443 | Địa chỉ endpoint Elasticsearch; cổng tùy cách triển khai |
| HTTP method | POST | Xác định thao tác trên tài nguyên hoặc API |
| Endpoint path | /products/_search | Tìm kiếm trong index *products* |
| Query parameter | pretty=true | Yêu cầu định dạng JSON phản hồi dễ đọc hơn |
| Header | Authorization: ApiKey … | Xác thực request; quyền của key quyết định hành động được phép |
| Header | Content-Type: application/json | Báo kiểu dữ liệu được gửi trong body |
| JSON body | query, size | Mô tả logic tìm kiếm và số kết quả mong muốn |

Với môi trường tự quản lý, Elasticsearch thường có cổng HTTP mặc định **9200** khi chưa được đặt sau reverse proxy hoặc load balancer. Với dịch vụ được quản lý, hãy dùng chính xác **endpoint HTTPS do dịch vụ cấp**; không giả định luôn cần ghi cổng 9200. Ví dụ xuyên suốt bài sử dụng biến môi trường **ES_URL** chứa URL cơ sở, không có dấu gạch chéo cuối.

Dạng tổng quát:

~~~text
METHOD {scheme}://{host}:{port}/{resource-path}?param1=value1&param2=value2
Headers

Request body (nếu có)
~~~

Không phải request nào cũng có đủ các thành phần. Chẳng hạn GET để đọc document thường không cần body, trong khi PUT để tạo index thường có JSON body mô tả cấu hình.

### 2.1. Endpoint path và path parameter

Một số endpoint điển hình:

| Endpoint | Tác vụ chính | Ví dụ |
|---|---|---|
| / | Thông tin kết nối và phiên bản cluster | GET / |
| /_cluster/health | Kiểm tra trạng thái cluster | GET /_cluster/health |
| /_cat/indices | Danh sách index dạng dễ đọc cho người vận hành | GET /_cat/indices?v |
| /{index} | Tạo, xem hoặc xóa index tùy HTTP method | PUT /products |
| /{index}/_mapping | Xem hoặc cập nhật mapping theo API được hỗ trợ | GET /products/_mapping |
| /{index}/_doc/{id} | Ghi, đọc, kiểm tra tồn tại hoặc xóa một document | GET /products/_doc/101 |
| /{index}/_doc | Tạo document với ID do Elasticsearch sinh | POST /products/_doc |
| /{index}/_update/{id} | Cập nhật từng phần của document | POST /products/_update/101 |
| /{index}/_search | Truy vấn document | POST /products/_search |
| /_search | Tìm kiếm theo phạm vi mặc định của API và quyền truy cập | POST /_search |
| /_bulk | Thực hiện nhiều tác vụ ghi trong một request | POST /_bulk |

**Path parameter** là phần nằm trong đường dẫn được thay bằng giá trị thực: **{index}** là tên index hoặc alias phù hợp với endpoint; **{id}** là ID document. Ví dụ:

~~~text
/products/_doc/101
  |        |   |
  |        |   +-- document ID = 101
  |        +------ thao tác _doc
  +--------------- index = products
~~~

Các phần bắt đầu bằng dấu **_** như **_search**, **_mapping**, **_doc** thường biểu thị API hoặc tài nguyên đặc biệt của Elasticsearch. Tên index do ứng dụng đặt phải tuân thủ quy tắc đặt tên của Elasticsearch; thông thường dùng chữ thường và tên mang ý nghĩa nghiệp vụ, ví dụ *products*, *orders-v1*, *application-logs*.

Khi đưa tên index hoặc ID động vào path, cần **URL-encode** đúng những ký tự đặc biệt. Không nối trực tiếp dữ liệu nhập không kiểm soát của người dùng vào URL hay cho người dùng tùy ý chỉ định index quản trị.

### 2.2. Endpoint của document và endpoint của search khác nhau

- **/{index}/_doc/{id}** nhắm tới **một document có ID xác định**. Đây không phải tìm kiếm theo nội dung.
- **/{index}/_search** nhắm tới **một tập document** và thường nhận Query DSL trong JSON body. API này có thể lọc, xếp hạng, phân trang và tính aggregation.
- **/{index}/_mapping** thao tác với **cấu trúc index**, không có ý nghĩa trả về các document khớp truy vấn.

Một lỗi phổ biến là gửi JSON Query DSL đến đường dẫn đọc document, hoặc gửi JSON document đến đường dẫn search. Elasticsearch không thể suy ra ý định nếu path/method sai.

## 3. Ý nghĩa của các HTTP method

| Method | Dùng khi nào trong Elasticsearch | Ví dụ |
|---|---|---|
| GET | Đọc tài nguyên hoặc lấy thông tin; một số API tìm kiếm cũng chấp nhận GET | GET /products/_doc/101 |
| HEAD | Kiểm tra sự tồn tại/khả dụng bằng HTTP status, không lấy response body | HEAD /products |
| PUT | Đặt nội dung tài nguyên tại định danh đã chỉ định, ví dụ tạo index hoặc ghi document có ID | PUT /products/_doc/101 |
| POST | Gọi tác vụ như tìm kiếm, update, bulk hoặc tạo document tự sinh ID | POST /products/_search |
| DELETE | Xóa index hoặc document theo đúng endpoint và quyền | DELETE /products/_doc/101 |

Elasticsearch **không dùng HTTP PATCH làm giao diện chuẩn để cập nhật từng phần document**. Thay vào đó dùng **POST /{index}/_update/{id}** với JSON body chứa trường *doc* hoặc kịch bản cập nhật được API hỗ trợ.

### 3.1. PUT và POST không thể hoán đổi tùy ý

Để ghi document với ID do ứng dụng quyết định:

~~~http
PUT /products/_doc/101
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth",
  "price": 1290000
}
~~~

Để Elasticsearch sinh ID:

~~~http
POST /products/_doc
Content-Type: application/json

{
  "name": "Loa Bluetooth",
  "price": 890000
}
~~~

Nếu **PUT /products/_doc/101** được gọi lại với document mới, Elasticsearch thực hiện thao tác index vào cùng ID, tạo phiên bản nội dung mới (thay thế nội dung document đang lưu). Đây không phải cập nhật riêng một trường. Với cập nhật từng phần:

~~~http
POST /products/_update/101
Content-Type: application/json

{
  "doc": {
    "price": 1190000
  }
}
~~~

Trường *doc* chỉ chứa những giá trị cần cập nhật; các trường khác của document được giữ lại theo ngữ nghĩa Update API. Update API có thể trả lỗi nếu document chưa tồn tại và request không chỉ định cách upsert phù hợp.

Về mặt **idempotency**, PUT cùng ID và cùng nội dung nhằm tạo cùng một trạng thái document, nhưng gọi lại vẫn có thể tạo lần ghi/phiên bản mới. POST tạo document với ID tự sinh thường không idempotent: gọi hai lần có thể tạo hai document. Vì vậy retry phải xét endpoint và hậu quả nhân bản dữ liệu, không suy từ tên method đơn thuần.

### 3.2. DELETE cần đúng phạm vi

Hai request sau có tác động rất khác nhau:

~~~http
DELETE /products/_doc/101
~~~

Xóa một document có ID 101.

~~~http
DELETE /products
~~~

Xóa **cả index products** cùng dữ liệu của index đó. Tài khoản ứng dụng nên được cấp quyền giới hạn để tránh xóa nhầm index, đặc biệt khi xây dựng endpoint quản trị hoặc automation.

## 4. Query parameter: tùy chọn trên URL

Query parameter nằm sau dấu **?**, nhiều cặp tham số được nối bằng **&**. Các giá trị phải URL-encode khi chứa khoảng trắng hay ký tự đặc biệt. Parameter tác động đến hành vi của **chính request đó**, không phải tất cả request sau này.

~~~text
PUT /products/_doc/101?refresh=wait_for&pretty=true
                             |                |
                             |                +-- JSON phản hồi dễ đọc
                             +------------------- đợi khả năng tìm kiếm sau ghi
~~~

Một số parameter hữu ích:

| Parameter | Ví dụ | Ý nghĩa / lưu ý |
|---|---|---|
| pretty | ?pretty=true | Định dạng JSON dễ đọc khi debug; làm response lớn hơn |
| human | ?human=true | Biểu diễn một số đại lượng ở dạng dễ đọc khi API hỗ trợ |
| filter_path | ?filter_path=took,hits.hits._source | Chỉ trả những phần nhất định của response; đây là lọc phản hồi, **không phải cơ chế phân quyền** |
| refresh | ?refresh=wait_for | Với API ghi hỗ trợ tham số này, đợi refresh khiến thay đổi có thể được tìm kiếm |
| routing | ?routing=customer-42 | Chỉ định giá trị routing trong mô hình có custom routing; phải thống nhất khi ghi và truy vấn |
| if_seq_no, if_primary_term | ?if_seq_no=7&if_primary_term=2 | Điều kiện optimistic concurrency cho những API hỗ trợ |
| q | ?q=name:bluetooth | Cú pháp tìm kiếm nhanh dạng query string trên Search API; hạn chế với truy vấn nghiệp vụ phức tạp |
| from, size | ?from=0&size=10 | Một cách yêu cầu phân trang trên Search API; thông thường đặt trong JSON body để dễ quản lý cùng Query DSL |

**Lưu ý phạm vi:** không phải parameter nào cũng áp dụng cho mọi endpoint. Ví dụ *refresh* là tùy chọn của một số request ghi, không phải một tham số chung cho GET đọc document. Tra cứu chữ ký API cụ thể khi dùng một parameter ít phổ biến.

### 4.1. Query parameter và JSON body khác nhau thế nào?

Xét hai request:

~~~http
POST /products/_search?pretty=true
Content-Type: application/json

{
  "query": {
    "term": { "brand": "Acme" }
  },
  "size": 10
}
~~~

- **pretty=true** quy định cách Elasticsearch **trình bày phản hồi**.
- **query** và **size** trong JSON body mô tả **dữ liệu cần tìm** và số kết quả.
- **brand** và **Acme** là thành phần của truy vấn nghiệp vụ, không phải query parameter HTTP.

Một số API cho phép biểu đạt cùng một tùy chọn ở URL hoặc body. Hãy chọn **một nơi nhất quán**, tránh gửi hai giá trị mâu thuẫn và tự suy đoán độ ưu tiên giữa chúng.

### 4.2. refresh và tính gần thời gian thực

Elasticsearch có cơ chế **near real-time search**. Document vừa ghi thành công không nhất thiết xuất hiện tức thời trong kết quả search, do refresh của index xảy ra theo cơ chế riêng.

- **Không truyền refresh**: dùng hành vi refresh thông thường, phù hợp phần lớn pipeline ghi.
- **refresh=wait_for**: chờ một lần refresh khiến thay đổi đủ điều kiện nhìn thấy khi search; hữu ích cho bài thực hành hoặc yêu cầu đọc ngay sau ghi có kiểm soát.
- **refresh=true**: yêu cầu refresh ngay những shard liên quan, có thể làm giảm hiệu năng khi lạm dụng.

Vì vậy không nên mặc định thêm **refresh=true** vào mỗi lệnh ghi production chỉ để tránh độ trễ nhìn thấy dữ liệu. Phải cân bằng throughput, latency và yêu cầu nghiệp vụ.

## 5. JSON request body: nội dung gửi lên server

JSON body mô tả dữ liệu hoặc lệnh cho API. Khi gửi JSON, đặt header:

~~~http
Content-Type: application/json
Accept: application/json
~~~

JSON có các kiểu cơ bản **object**, **array**, **string**, **number**, **boolean** và **null**. Trường trong JSON có thể là cấu hình Elasticsearch (ví dụ *mappings*, *query*) hoặc trường nghiệp vụ (*name*, *price*).

### 5.1. Body tạo index: cấu hình và mapping

~~~http
PUT /products
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name":      { "type": "text" },
      "brand":     { "type": "keyword" },
      "price":     { "type": "long" },
      "available": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Ở đây *mappings.properties* khai báo field và kiểu dữ liệu cho **document trong index**. Ví dụ *name* kiểu text để tìm toàn văn, *brand* kiểu keyword để lọc/aggregation chính xác, *price* kiểu long để lưu số tiền nguyên, *created_at* kiểu date. Không nên dùng kiểu *text* rồi kỳ vọng phân nhóm chính xác như *keyword* mà không thiết kế phù hợp.

### 5.2. Body indexing: document nghiệp vụ

~~~http
PUT /products/_doc/101
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chong on",
  "brand": "Acme",
  "price": 1290000,
  "available": true,
  "created_at": "2026-11-29T08:00:00Z"
}
~~~

Toàn bộ body là **nội dung document**. Các field không cần đặt trong đối tượng *doc* khi dùng Index API. Elasticsearch tự gắn metadata như *_index*, *_id*, *_version* trong phản hồi; không cần nhét các metadata này vào JSON nghiệp vụ.

### 5.3. Body search: Query DSL và điều khiển kết quả

~~~http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "bluetooth" } }
      ],
      "filter": [
        { "term": { "available": true } }
      ]
    }
  },
  "from": 0,
  "size": 5,
  "_source": ["name", "brand", "price"],
  "sort": [
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": { "field": "brand", "size": 10 }
    }
  }
}
~~~

Phân biệt các nhóm trường:

| Trường JSON | Vai trò |
|---|---|
| query | Chọn document phù hợp với truy vấn |
| bool.must | Các điều kiện có ý nghĩa truy vấn, thường tham gia tính relevance score |
| bool.filter | Điều kiện lọc không đóng góp điểm relevance; phù hợp với boolean, keyword, range |
| match | Tìm kiếm toàn văn có phân tích nội dung tùy mapping/analyzer |
| term | So khớp giá trị theo term; thích hợp với keyword, boolean và các trường chính xác |
| from, size | Lấy một trang kết quả; nên xem giới hạn phân trang sâu trước khi triển khai |
| _source | Quy định trường nguồn trả về trong kết quả; không phải quy tắc bảo mật |
| sort | Sắp xếp kết quả; khi sắp theo price, thứ tự không còn thuần theo score |
| aggs | Tính aggregation trên tập document của truy vấn |

Một JSON body hợp lệ không đồng nghĩa truy vấn hợp lệ về **ngữ nghĩa**. Ví dụ trường *brand* kiểu *text* có thể không được dùng cho *terms aggregation* theo cách mong muốn; cần kiểm tra mapping. Với full-text tiếng Việt, lựa chọn analyzer ảnh hưởng trực tiếp đến token và điểm relevance, là nội dung học sâu ở các bài khác.

### 5.4. Các lỗi cú pháp JSON thường gặp

**Sai:** dấu phẩy cuối phần tử, nháy đơn thay cho nháy kép hoặc ghi boolean dưới dạng string:

~~~json
{
  "available": "true",
  "price": 1290000,
}
~~~

**Đúng:**

~~~json
{
  "available": true,
  "price": 1290000
}
~~~

Trong JSON tiêu chuẩn, tên field và string phải dùng dấu nháy kép. JSON không chấp nhận comment và dấu phẩy thừa. Kiểu dữ liệu của trường phải phù hợp mapping; string **"true"** có thể được một số đường xử lý chuyển kiểu nhưng không nên dựa vào chuyển đổi ngầm.

### 5.5. Một ngoại lệ quan trọng: Bulk API dùng NDJSON

**Bulk API** nhận nhiều thao tác trong một request, nhưng body dùng **NDJSON** (mỗi dòng là một JSON object), không phải một JSON object lớn hay JSON array.

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"products","_id":"201"}}
{"name":"Ban phim co","brand":"Acme","price":780000,"available":true}
{"index":{"_index":"products","_id":"202"}}
{"name":"Chuot khong day","brand":"Acme","price":350000,"available":true}
~~~

Mỗi dòng action *index* có dòng document ngay sau đó. Body **phải kết thúc bằng ký tự xuống dòng**; giữ nguyên newline khi gửi, chẳng hạn dùng **curl --data-binary**. Một số action khác, như *delete*, không có dòng document theo sau. Bulk API thường trả HTTP 200 khi request tổng thể được xử lý nhưng từng item vẫn có thể thất bại; cần đọc trường **errors** và từng phần tử **items** của response.

## 6. Thực hành đầy đủ bằng curl

Ví dụ dưới đây dùng cú pháp **Bash và curl**; người dùng PowerShell có thể điều chỉnh cách đặt biến môi trường, dấu nháy và lệnh curl theo shell đang dùng. Thực hiện trên môi trường thử nghiệm hoặc index không chứa dữ liệu quan trọng.

Chuẩn bị **endpoint HTTPS** và **API key** được cấp quyền thao tác trên index lab:

~~~bash
export ES_URL="https://your-es-endpoint.example.com"
export ES_API_KEY="your-api-key"
~~~

Không đưa giá trị thật của API key vào tài liệu, commit Git, log hoặc trao đổi công khai. Các lệnh dùng tùy chọn **--show-error** để dễ nhận lỗi kết nối và **-i** nếu cần quan sát HTTP status/headers.

### Bước 1: xác minh endpoint

~~~bash
curl -i --silent --show-error \
  --request GET "$ES_URL/" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Accept: application/json"
~~~

Với tài khoản có quyền phù hợp, endpoint thông tin cơ bản có thể trả metadata về Elasticsearch và phiên bản. Khả năng truy cập cụ thể phụ thuộc chính sách bảo mật và loại dịch vụ; không dùng việc endpoint gốc bị hạn chế để kết luận API tìm kiếm không hoạt động.

### Bước 2: tạo index và mapping

~~~bash
curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "name":      { "type": "text" },
        "brand":     { "type": "keyword" },
        "price":     { "type": "long" },
        "available": { "type": "boolean" }
      }
    }
  }'
~~~

Kết quả thành công thường bao gồm **acknowledged: true**. Nếu index đã tồn tại, Elasticsearch có thể trả lỗi thay vì ghi đè mapping; đổi tên index lab hoặc xóa bằng một thao tác chủ động, có kiểm tra dữ liệu.

### Bước 3: ghi hai document với ID rõ ràng

~~~bash
curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products/_doc/101?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1290000,
    "available": true
  }'

curl -i --silent --show-error \
  --request PUT "$ES_URL/lab_rest_api_products/_doc/102?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "name": "Loa di dong Bluetooth",
    "brand": "Wave",
    "price": 890000,
    "available": true
  }'
~~~

Nếu ID mới, response thường có HTTP **201 Created** và *result: created*; nếu ghi đè ID đã tồn tại, response thường có HTTP **200 OK** và *result: updated*. Đọc thêm *_index*, *_id*, *_version*, *_seq_no* và *_primary_term* để biết document và thông tin phục vụ điều kiện ghi an toàn.

### Bước 4: đọc đúng document theo ID

~~~bash
curl -i --silent --show-error \
  --request GET "$ES_URL/lab_rest_api_products/_doc/101" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Ví dụ cấu trúc response (giá trị metadata chỉ minh họa):

~~~json
{
  "_index": "lab_rest_api_products",
  "_id": "101",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "name": "Tai nghe Bluetooth chong on",
    "brand": "Acme",
    "price": 1290000,
    "available": true
  }
}
~~~

- **_source** chứa dữ liệu nghiệp vụ đã lưu.
- **found** xác nhận document có được tìm thấy hay không.
- **_seq_no** và **_primary_term** là metadata cần quan tâm khi dùng optimistic concurrency; không nên tự đoán các giá trị này trong request cập nhật.

Nếu chỉ cần biết index tồn tại, có thể dùng **HEAD /lab_rest_api_products** và đọc mã HTTP; HEAD không trả body.

### Bước 5: tìm kiếm bằng POST + JSON body

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_search?pretty=true" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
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
    "size": 5,
    "sort": [
      { "price": "asc" }
    ],
    "aggs": {
      "by_brand": {
        "terms": { "field": "brand", "size": 10 }
      }
    }
  }'
~~~

Với hai document trong lab, dự kiến có hai hit và aggregation đếm theo từng brand; thứ tự hit theo **price tăng dần** (Wave trước Acme). Một response tìm kiếm thường có cấu trúc:

~~~json
{
  "took": 3,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": { "value": 2, "relation": "eq" },
    "hits": [
      {
        "_index": "lab_rest_api_products",
        "_id": "102",
        "_source": {
          "name": "Loa di dong Bluetooth",
          "brand": "Wave",
          "price": 890000,
          "available": true
        },
        "sort": [890000]
      },
      {
        "_index": "lab_rest_api_products",
        "_id": "101",
        "_source": {
          "name": "Tai nghe Bluetooth chong on",
          "brand": "Acme",
          "price": 1290000,
          "available": true
        },
        "sort": [1290000]
      }
    ]
  },
  "aggregations": {
    "by_brand": {
      "buckets": [
        { "key": "Acme", "doc_count": 1 },
        { "key": "Wave", "doc_count": 1 }
      ]
    }
  }
}
~~~

Đây là **minh họa đã lược bớt một số metadata**; thời gian *took*, tổng số shard, thứ tự bucket khi bằng số lượng, ID và các trường phụ thuộc phiên bản/môi trường có thể khác. Không viết chương trình phụ thuộc vào giá trị số cụ thể của ví dụ.

### Bước 6: cập nhật một phần và đọc lại

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_update/101?refresh=wait_for" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "doc": {
      "price": 1190000
    }
  }'

curl -i --silent --show-error \
  --request GET "$ES_URL/lab_rest_api_products/_doc/101" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Kiểm tra *price* thay thành **1190000**, trong khi *name*, *brand* và *available* vẫn còn. Điều này thể hiện sự khác biệt giữa **Update API với doc** và **Index API** ghi toàn bộ JSON document.

### Bước 7: kiểm tra một URL với filter_path

~~~bash
curl -i --silent --show-error \
  --request POST "$ES_URL/lab_rest_api_products/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "query": { "match_all": {} },
    "size": 2
  }'
~~~

Response ngắn hơn do **filter_path** chỉ chọn một số field trả về. Query vẫn được thực thi như bình thường. Không dùng filter_path để ngăn lộ dữ liệu: hệ thống vẫn cần phân quyền đọc index/field theo chính sách phù hợp và giới hạn dữ liệu ứng dụng được phép truy cập.

### Bước 8: dọn dữ liệu lab

~~~bash
curl -i --silent --show-error \
  --request DELETE "$ES_URL/lab_rest_api_products" \
  --header "Authorization: ApiKey $ES_API_KEY"
~~~

Chỉ chạy lệnh này nếu **lab_rest_api_products** thực sự là index thử nghiệm do bạn tạo và không còn cần dữ liệu. DELETE tại cấp index xóa cả index, không chỉ hai document.

## 7. Đọc HTTP response và phân loại lỗi

Trong một ứng dụng thực tế, không nên chỉ kiểm tra JSON body mà bỏ qua **HTTP status**. Những mã thông dụng:

| HTTP status | Diễn giải thường gặp | Cách xử lý phù hợp |
|---|---|---|
| 200 OK | API thành công, ví dụ search hoặc update | Parse JSON; vẫn kiểm tra thông tin lỗi từng phần nếu API có |
| 201 Created | Tạo document mới thành công | Lưu ID/metadata cần thiết |
| 400 Bad Request | JSON, Query DSL, mapping hoặc tham số không hợp lệ | Đọc *error.type*, *error.reason*; sửa request |
| 401 Unauthorized | Thiếu hoặc sai xác thực | Kiểm tra API key/credential, HTTPS |
| 403 Forbidden | Xác thực được nhưng không đủ quyền | Kiểm tra role, privilege, network/security policy |
| 404 Not Found | Index/document/endpoint không tồn tại theo ngữ cảnh | Phân biệt document không có với sai path |
| 409 Conflict | Xung đột điều kiện ghi, ID/phiên bản hoặc cập nhật cạnh tranh | Đọc nguyên nhân, nạp lại trạng thái rồi quyết định retry |
| 429 Too Many Requests | Quá tải hoặc bị giới hạn request/tài nguyên | Retry có backoff và giới hạn, giảm tốc độ gửi |
| 500/503 | Lỗi server hoặc dịch vụ chưa sẵn sàng | Ghi log có ngữ cảnh, điều tra, retry thận trọng nếu an toàn |

**Không phải mọi phản hồi 404 đều là lỗi giống nhau**. Chẳng hạn **GET /products/_doc/missing** có thể trả dữ liệu chỉ ra *found: false*, trong khi **POST /wrong-index/_search** có thể trả một JSON *error* cho index không tồn tại.

Ví dụ cấu trúc lỗi:

~~~json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [missing-index]"
  },
  "status": 404
}
~~~

Thực tế *error* có thể chứa nhiều trường khác như *root_cause*, *caused_by* hoặc chi tiết môi trường. Code client nên dùng **status + loại lỗi + thông tin request có kiểm soát** để phân loại; không viết logic so khớp chính xác chuỗi tiếng Anh của *reason*.

Lưu ý ba trường hợp dễ bỏ sót:

1. **Search thành công với HTTP 200** nhưng cần xem *timed_out* và *_shards.failed* để phát hiện timeout hoặc lỗi từng shard nếu API cho phép kết quả từng phần.
2. **Bulk trả HTTP 200** nhưng *errors: true* có nghĩa **một hoặc nhiều item thất bại**; phải xét từng item.
3. **Retry thao tác ghi** có thể tạo tác dụng phụ nếu request không idempotent. Nên có chiến lược ID, xác nhận kết quả và backoff phù hợp khi gặp timeout/429.

## 8. Từ curl đến Java/Spring Data Elasticsearch

Bất kỳ client nào cũng phải gửi đúng **HTTP method + endpoint + headers + body**. Một ví dụ Java 17 dùng HTTP Client chuẩn giúp nhìn rõ các thành phần đó:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public class ElasticsearchRestDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = Objects.requireNonNull(System.getenv("ES_URL"));
        String apiKey = Objects.requireNonNull(System.getenv("ES_API_KEY"));

        String requestBody = """
            {
              "query": {
                "match": {
                  "name": "Bluetooth"
                }
              },
              "size": 3
            }
            """;

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(endpoint + "/lab_rest_api_products/_search"))
            .timeout(Duration.ofSeconds(10))
            .header("Authorization", "ApiKey " + apiKey)
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                requestBody, StandardCharsets.UTF_8))
            .build();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        if (status >= 200 && status < 300) {
            System.out.println(response.body());
        } else {
            System.err.println("Elasticsearch status=" + status);
            // Parse mã lỗi và log thông tin an toàn trong ứng dụng thực.
        }
    }
}
~~~

Khi triển khai thực tế, nên sử dụng **Elasticsearch Java API Client** hoặc cơ chế tích hợp phù hợp của **Spring Data Elasticsearch** để được hỗ trợ serialize request, parse response, mapping kiểu dữ liệu và quản lý kết nối. Tuy nhiên những thư viện này vẫn gọi Elasticsearch API về mặt ngữ nghĩa: các lỗi path, mapping, quyền và truy vấn sai vẫn cần được xử lý.

Ví dụ trên minh họa cú pháp thô để học; code sản xuất nên quản lý client dùng lại, timeout kết nối, retry/backoff, phân loại response và parse JSON bằng thư viện phù hợp. Phiên bản Spring Data Elasticsearch và Java client cần tương thích với Elasticsearch đang kết nối.

## 9. An toàn và các nguyên tắc triển khai

- **Luôn ưu tiên HTTPS**, lưu API key trong secret manager hoặc cấu hình môi trường an toàn; giới hạn quyền theo index và hành động.
- Không gửi secret, token, dữ liệu cá nhân hoặc câu truy vấn chứa dữ liệu nhạy cảm lên URL nếu URL có thể bị lưu trong proxy/access log. Body cũng có thể bị ghi lại nếu cấu hình logging sai.
- Tránh cho frontend trình duyệt gọi trực tiếp Elasticsearch với quyền ghi/xóa; đặt API ứng dụng làm lớp kiểm soát xác thực, đầu vào, giới hạn truy vấn và tốc độ.
- Khi truy vấn động, kiểm tra tên index được phép, *size* tối đa, loại filter, field sort, pagination và tài nguyên aggregation để giảm nguy cơ truy vấn quá tốn kém.
- Dùng **GET/HEAD** cho thao tác đọc đơn giản; dùng **POST với JSON body** cho truy vấn phức tạp để tránh vấn đề hỗ trợ GET có body giữa các HTTP client/proxy.
- Không dùng **pretty=true** như mặc định trong luồng dữ liệu lớn; hạn chế payload bằng cách lựa chọn trường phù hợp.
- Đặt timeout và xử lý tình huống mất kết nối; tránh retry vô hạn, đặc biệt với POST tạo document tự sinh ID.
- Đọc **status** và **body**. Nếu Elasticsearch trả lỗi về mapping/Query DSL, đừng sửa bằng cách chỉ tăng timeout.

## 10. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| GET luôn chỉ đọc một document | GET còn dùng cho cluster, mapping và một số API search |
| POST chỉ dùng để tạo document | POST còn dùng cho search, partial update, bulk và nhiều API thao tác |
| Chỉ cần URL đúng là request hợp lệ | Method, quyền, header, query parameter và JSON body đều phải phù hợp |
| Mọi parameter đều truyền được cho mọi endpoint | Mỗi API định nghĩa riêng những parameter được hỗ trợ |
| JSON body của search giống JSON body của document | Search dùng Query DSL và tùy chọn kết quả; indexing dùng dữ liệu document |
| Elasticsearch hỗ trợ PATCH như REST API CRUD thông thường | Partial update thường dùng POST /{index}/_update/{id} |
| Ghi xong là search nhìn thấy ngay lập tức | Khả năng tìm thấy document chịu tác động của refresh |
| HTTP 200 nghĩa là mọi thao tác con đều thành công | Bulk có thể lỗi từng item; search có thể có thông tin lỗi từng phần |
| filter_path ẩn trường nên bảo mật hơn | filter_path chỉ lọc response, không thay thế phân quyền |
| Endpoint chạy được qua curl thì client Java luôn chạy được | Vẫn cần cấu hình URL, TLS, xác thực, JSON serialization, timeout và tương thích API |

## 11. Bài tập tự kiểm tra

1. Với URL **/catalog/_doc/abc123?refresh=wait_for**, hãy xác định path parameter, API endpoint và query parameter; vì sao request này thích hợp với PUT hơn là POST tạo ID tự động?
2. Một ứng dụng cần tìm sản phẩm chứa “bluetooth”, lọc *available=true*, trả về 10 kết quả và đếm theo *brand*. Hãy xác định HTTP method, endpoint, header bắt buộc và cấu trúc JSON body.
3. Vì sao dùng **POST /catalog/_search** với JSON body thường dễ duy trì hơn một query string dài khi nghiệp vụ có nhiều điều kiện lọc và aggregation?
4. Khi nhận HTTP 200 từ **POST /_bulk**, bạn cần kiểm tra thêm những trường nào để biết thực sự tất cả document đã ghi thành công?
5. Ghi **PUT /catalog/_doc/12** thành công nhưng ngay sau đó tìm kiếm không thấy document. Cơ chế nào có thể giải thích hiện tượng này? Nêu cách kiểm chứng trong môi trường lab.
6. Phân biệt **DELETE /catalog/_doc/12** và **DELETE /catalog**. Bạn sẽ giới hạn quyền API key ra sao để giảm rủi ro?
7. Một request trả HTTP 409 khi sử dụng **if_seq_no** và **if_primary_term**. Điều đó cho biết điều gì về trạng thái document kể từ lần đọc trước?
8. Viết một ví dụ Java/Spring gửi request có **Content-Type: application/json** đến **/{index}/_search**, xử lý ít nhất các trường hợp 2xx, 400, 401/403 và 429.

**Ghi nhớ:** đường dẫn chọn tài nguyên hoặc API, HTTP method xác định hành động, query parameter điều chỉnh request, JSON body mang document hoặc logic truy vấn, còn HTTP status và response body cho biết kết quả thực tế. Hiểu rạch ròi năm thành phần này giúp đọc tài liệu Elasticsearch, thử API bằng curl và tích hợp Java/Spring Data Elasticsearch một cách có kiểm soát.
