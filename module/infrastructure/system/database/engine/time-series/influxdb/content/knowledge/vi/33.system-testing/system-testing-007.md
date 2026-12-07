# Kiểm thử hợp đồng HTTP API và ánh xạ lỗi SDK

## Mục tiêu và phạm vi

Kiểm thử hợp đồng HTTP API xác nhận client và InfluxDB 3 Enterprise thống nhất về endpoint, method, tham số, payload, response format, status code và cách xử lý lỗi. Kiểm thử SDK bổ sung một lớp nữa: cùng một phản hồi từ server phải được thư viện client chuyển thành exception, callback hoặc kết quả mà ứng dụng có thể xử lý an toàn.

Bài học tập trung vào InfluxDB 3 Enterprise, lấy tài liệu API và release notes hiện hành đến dòng 3.12 làm mốc. Nội dung bao gồm:

- Native v3 write API: **POST /api/v3/write_lp**.
- Compatibility write APIs: **POST /api/v2/write** và **POST /write**.
- Native v3 query APIs: **GET/POST /api/v3/query_sql** và **GET/POST /api/v3/query_influxql**.
- Compatibility query API: **GET/POST /query** cho InfluxQL v1.
- Authentication, health và readiness.
- Phân biệt lỗi client, lỗi quyền, lỗi schema, lỗi tài nguyên và lỗi tạm thời.
- Ánh xạ lỗi trong InfluxDB 3 Python/Go clients và client v1/v2.

Không được coi mọi endpoint là một hợp đồng giống nhau. Native v3 write hỗ trợ partial write; hai compatibility write endpoints không hỗ trợ partial write. Query SDK v3 có thể dùng Flight/gRPC thay vì HTTP, nên kiểm thử SDK query và HTTP query phải được thiết kế thành hai lớp riêng.

Sau bài học, bạn có thể xây dựng test matrix cho API, xác minh partial-write semantics, kiểm tra response body và content type, phân loại mã HTTP thành lỗi nghiệp vụ, ánh xạ lỗi vào SDK, thiết kế retry có giới hạn và phát hiện regression sau khi nâng phiên bản server hoặc client.

## 1. Hợp đồng API gồm những gì?

Một HTTP API contract không chỉ là kiểm tra endpoint trả 200 hay 204. Với mỗi request, cần xác minh đủ các thành phần:

| Thành phần | Câu hỏi cần kiểm tra |
|---|---|
| Method và path | Endpoint có chấp nhận đúng GET/POST và đường dẫn không? |
| Query parameters | db, q, precision, accept_partial, format có được xử lý đúng? |
| Headers | Authorization, Content-Type, Accept, Content-Encoding có đúng không? |
| Request body | Line protocol hoặc JSON có đúng cú pháp và encoding không? |
| Response status | Thành công, lỗi dữ liệu, lỗi quyền hay lỗi tạm thời được phân biệt đúng không? |
| Response body | Có cấu trúc lỗi và chi tiết dòng bị từ chối cần thiết không? |
| Side effect | Khi trả lỗi, dữ liệu nào đã được ghi hoặc không được ghi? |
| SDK behavior | Client trả exception, callback, retry hay kết quả theo đúng hợp đồng không? |
| Version | Hành vi có đúng với phiên bản InfluxDB và client đang triển khai không? |

Một test chỉ xác nhận status code có thể bỏ sót lỗi nghiêm trọng. Ví dụ, native v3 write trả 400 nhưng vẫn có các dòng hợp lệ đã được ghi. Nếu test chỉ coi mọi 400 là “không có dữ liệu nào được ghi”, test sẽ xác nhận sai hợp đồng.

### 1.1. Tách contract test khỏi performance test

Contract test dùng payload nhỏ, timestamp cố định và dữ liệu có thể truy vấn lại. Mục tiêu là kiểm tra tính đúng đắn và tính tương thích.

Performance test đo throughput, latency, batch size, concurrency, query memory và backpressure. Không dùng một bài benchmark lớn để thay thế contract test; khi benchmark thất bại, rất khó xác định lỗi đến từ schema, quyền, network hay giới hạn tài nguyên.

### 1.2. Pin phiên bản trong test

Ghi lại tối thiểu:

- Phiên bản InfluxDB 3 Enterprise và edition.
- Storage engine đang dùng nếu test liên quan hành vi engine.
- Phiên bản SDK và runtime (Python, Go, JavaScript...).
- Endpoint đang gọi: v1, v2 hay v3.
- Authentication mode.
- Cấu hình explicit/implicit schema và các giới hạn liên quan.

Không chỉ dựa vào tag latest trong CI. Khi nâng server hoặc SDK, chạy contract suite trên binary và package version cụ thể rồi mới cập nhật baseline.

## 2. Bản đồ endpoint cần kiểm thử

| Nhu cầu | Endpoint | Client phù hợp | Ghi chú |
|---|---|---|---|
| Ghi workload mới | POST /api/v3/write_lp | InfluxDB 3 clients hoặc HTTP client | Native v3; có accept_partial, no_sync, precision linh hoạt |
| Ghi workload v2 cũ | POST /api/v2/write | InfluxDB v2 clients, Telegraf outputs.influxdb_v2 | Tham số bucket mang tên database đích |
| Ghi workload v1 cũ | POST /write | InfluxDB v1 clients, Telegraf outputs.influxdb | Tham số db là database đích |
| Query SQL | GET/POST /api/v3/query_sql | HTTP client hoặc v3 SDK | Native v3 query |
| Query InfluxQL native | GET/POST /api/v3/query_influxql | HTTP client hoặc v3 SDK | Native v3 query |
| Query InfluxQL tương thích v1 | GET/POST /query | v1 client hoặc HTTP client | Compatibility API |
| Health | GET /health | Probe/monitoring | Kiểm tra server đang chạy |
| Readiness | GET /ready | Load balancer/orchestrator | Enterprise; kiểm tra server có truy cập được object storage |

InfluxDB 3 Enterprise không hỗ trợ /api/v2/query để query dữ liệu như InfluxDB 2.x. InfluxDB v2 client libraries tương thích cho write qua /api/v2/write, nhưng không vì thế mà v2 query API hoặc Flux client query trở thành tương thích với InfluxDB 3.

### 2.1. Test đúng endpoint của từng workload

- Workload mới nên dùng /api/v3/write_lp.
- Workload v2 hiện có có thể tiếp tục dùng /api/v2/write.
- Workload v1 hiện có có thể dùng /write và /query trong phạm vi compatibility được hỗ trợ.
- Query mới nên dùng /api/v3/query_sql hoặc /api/v3/query_influxql.

Không kiểm tra một SDK bằng endpoint khác với endpoint mà SDK thực sự gọi. Nếu SDK dùng /api/v2/write, test riêng /api/v3/write_lp không chứng minh SDK đang dùng đúng hợp đồng.

## 3. Hợp đồng request ghi dữ liệu

### 3.1. Native v3 write

Endpoint:

```http
POST /api/v3/write_lp?db=telemetry&precision=nanosecond
Authorization: Bearer DATABASE_TOKEN
Content-Type: text/plain
Accept: application/json

temperature,site=plant-a,sensor_id=s-001 value=26.4 1700000000000000000
```

Các tham số quan trọng:

| Tham số | Ý nghĩa |
|---|---|
| db | Database đích, bắt buộc |
| precision | Đơn vị timestamp: second, millisecond, microsecond, nanosecond hoặc auto |
| accept_partial | Cho phép ghi các dòng hợp lệ khi batch có dòng lỗi; mặc định true |
| no_sync | Không chờ WAL synchronization; giảm độ trễ nhưng giảm bảo đảm durability |

Native v3 write mặc định dùng precision auto nếu bỏ qua precision. Cơ chế tự nhận diện dựa trên độ lớn timestamp. Trong contract test, nên truyền precision rõ ràng để test không phụ thuộc heuristic; test auto riêng bằng các giá trị timestamp đại diện cho giây, mili giây, micro giây và nano giây.

### 3.2. Partial write là điểm hợp đồng quan trọng nhất

Với accept_partial=true (mặc định):

- Các dòng hợp lệ trong batch được ghi.
- Các dòng lỗi bị từ chối.
- Server trả 400 Bad Request.
- Body chứa thông tin về các dòng bị từ chối; chi tiết có giới hạn, tài liệu ghi nhận tối đa 100 dòng lỗi.
- Thông báo thường có nội dung “partial write of line protocol occurred”.

Với accept_partial=false:

- Nếu có ít nhất một dòng lỗi, toàn bộ batch bị từ chối.
- Không có dòng nào trong batch được ghi.
- Server trả 400 Bad Request.
- Thông báo lỗi có thể bắt đầu bằng “parsing failed for write_lp endpoint”.

Ví dụ batch gồm hai dòng hợp lệ và một dòng có kiểu field sai:

```text
temperature,site=plant-a value=26.4 1700000000000000101
temperature,site=plant-a value=27.1 1700000000000000102
temperature,site=plant-a value="not-a-number" 1700000000000000103
```

Test cần query lại table sau write để xác nhận side effect:

| Cấu hình | HTTP | Hai dòng hợp lệ | Dòng lỗi |
|---|---:|---|---|
| accept_partial=true | 400 | Được ghi và query được | Không được ghi |
| accept_partial=false | 400 | Không được ghi | Không được ghi |

Không dùng assertion “status 400 nghĩa là batch không có side effect”. Phải kiểm tra dữ liệu thực tế.

### 3.3. Compatibility write v2 và v1

V2-compatible:

```http
POST /api/v2/write?bucket=telemetry&precision=ns
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain

temperature,site=plant-a value=26.4 1700000000000000000
```

V1-compatible:

```http
POST /write?db=telemetry&precision=ns
Authorization: Basic BASE64_USERNAME_COLON_TOKEN
Content-Type: text/plain

temperature,site=plant-a value=26.4 1700000000000000000
```

Hai endpoint này không hỗ trợ partial writes:

- Một dòng không hợp lệ làm toàn bộ batch bị từ chối.
- Không dòng nào được ghi.
- accept_partial nếu gửi đến sẽ bị bỏ qua.
- Dùng /api/v3/write_lp nếu ứng dụng cần xử lý các dòng hợp lệ và lỗi trong cùng batch.

Với /api/v2/write, tham số bucket được đặt tên để tương thích client v2 nhưng giá trị là tên database đích. Với /write, db là database đích. Trong InfluxDB 3, các endpoint compatibility có thể tự tạo database khi write đến database chưa tồn tại; do đó test “database chưa tồn tại” phải phân biệt write compatibility với query hoặc native API.

### 3.4. Timestamp precision là một phần của contract

| Endpoint | Precision mặc định | Giá trị hỗ trợ |
|---|---|---|
| /write v1 | Nanosecond | s, ms, u/µ, ns, m, h |
| /api/v2/write | Nanosecond | s, ms, us, ns |
| /api/v3/write_lp | Auto-detect | second, millisecond, microsecond, nanosecond, auto |

Các timestamp được lưu nội bộ ở độ chính xác nano giây. Test precision nên ghi một point có timestamp cố định rồi query theo đúng khoảng thời gian mong đợi. Không chỉ xác nhận server trả 204; timestamp sai đơn vị vẫn có thể được ghi thành công nhưng nằm ngoài time range dự kiến.

### 3.5. Compression và kích thước request

Các compatibility write endpoints hỗ trợ Content-Encoding: gzip hoặc identity. Contract test nên gửi cùng một batch ở dạng không nén và gzip, sau đó so sánh dữ liệu query được.

Kích thước payload vượt giới hạn được server hoặc proxy trả 413 Request Entity Too Large. Giới hạn có thể phụ thuộc cấu hình server, gateway và hạ tầng triển khai; không hard-code một ngưỡng duy nhất nếu môi trường test không pin cấu hình đó.

## 4. Hợp đồng response của write API

### 4.1. Bảng status cho native v3 write

| HTTP status | Ý nghĩa | Xử lý phía client |
|---|---|---|
| 204 No Content | Toàn bộ batch được ghi và query được | Xác nhận thành công; không mong đợi response body |
| 400 Bad Request | Line protocol hoặc point không hợp lệ; có thể là partial write | Đọc body, phân tích dòng lỗi và kiểm tra side effect |
| 401 Unauthorized | Thiếu hoặc sai authentication | Sửa credential; không retry cùng request |
| 403 Forbidden | Token không được phép thực hiện hành động | Sửa permission; không retry cùng token |
| 413 Request Entity Too Large | Payload vượt giới hạn | Chia batch hoặc điều chỉnh giới hạn |
| 422 Unprocessable Entity | Vượt giới hạn schema như số database/table/column/tag/field | Sửa schema hoặc giới hạn; không retry nguyên payload |
| 500 Internal Server Error | Lỗi nội bộ không phân loại | Ghi log/trace, điều tra; retry chỉ theo chính sách đã kiểm chứng |
| 503 Service Unavailable | Server tạm thời không nhận write | Tôn trọng Retry-After, retry có giới hạn |

422 khác 400: 400 thường biểu thị cú pháp hoặc point bị từ chối; 422 biểu thị giới hạn schema. Một batch có thể bị từ chối do schema limit dù line protocol đúng cú pháp.

### 4.2. Bảng status cho compatibility write

| HTTP status | Ý nghĩa |
|---|---|
| 204 | Toàn bộ batch được ghi |
| 400 | Toàn bộ batch bị từ chối; không có partial write |
| 401 | Authentication thiếu hoặc không hợp lệ |
| 403 | Token hợp lệ nhưng không có quyền trên database/action |
| 404 | Resource không tồn tại ở endpoint/ngữ cảnh có kiểm tra resource |
| 413 | Payload quá lớn |
| 500 | Lỗi nội bộ |
| 503 | Server tạm thời không khả dụng; có thể có Retry-After |

Mã cụ thể có thể khác theo endpoint và release. Đặc biệt, từ InfluxDB 3.10, /api/v2/write trả 403 khi token hợp lệ nhưng thiếu quyền ghi, thay vì 401. Line protocol sai cú pháp ở /write và /api/v2/write cũng được chuẩn hóa thành 400 thay vì 500.

### 4.3. Response body không giống nhau ở mọi API

Không viết parser giả định mọi lỗi đều có cùng JSON shape:

- Native v3 write/query có thể trả object chứa error và data, cùng chi tiết lỗi theo endpoint.
- /api/v2/write đã chuẩn hóa error response từ 3.4.2 theo dạng code và message.
- V1-compatible endpoints có body mô tả dòng đầu tiên bị từ chối và thông điệp lỗi.

SDK hoặc HTTP adapter nên chuẩn hóa các trường có thể đọc được thành một error object nội bộ, ví dụ:

```json
{
  "endpoint": "/api/v3/write_lp",
  "status": 400,
  "category": "partial_write",
  "message": "partial write of line protocol occurred",
  "rejected_lines": [
    {
      "line_number": 3,
      "message": "field type conflict"
    }
  ],
  "retry_after_seconds": null
}
```

Đây là schema nội bộ minh họa cho ứng dụng, không phải JSON response cố định của InfluxDB. Lưu raw response để điều tra và chỉ dựa vào cấu trúc đã được tài liệu endpoint xác nhận.

## 5. Hợp đồng query API

### 5.1. SQL qua native v3 API

GET phù hợp với truy vấn đơn giản:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT time, site, value FROM temperature ORDER BY time DESC LIMIT 10" \
  --data-urlencode "format=json"
```

POST phù hợp với request dài hoặc truy vấn có tham số:

```http
POST /api/v3/query_sql
Authorization: Bearer DATABASE_TOKEN
Content-Type: application/json
Accept: application/json

{
  "db": "telemetry",
  "q": "SELECT time, value FROM temperature WHERE site = $site AND time >= $start",
  "params": {
    "site": "plant-a",
    "start": "2026-12-01T00:00:00Z"
  }
}
```

Dùng parameterized query cho giá trị đầu vào thay đổi theo người dùng. Không nối trực tiếp dữ liệu chưa tin cậy vào SQL string.

### 5.2. InfluxQL qua native v3 API

GET/POST /api/v3/query_influxql thực thi InfluxQL trong database được chỉ định. Response mặc định là JSON; có thể chọn các định dạng được API hỗ trợ.

### 5.3. InfluxQL qua v1 compatibility API

GET/POST /query phục vụ workload InfluxQL v1. API này không biến Flux thành ngôn ngữ query được hỗ trợ trong InfluxDB 3.

### 5.4. Query response formats

Các định dạng HTTP query được tài liệu API liệt kê:

| Format | Accept/media type | Kiểm tra chính |
|---|---|---|
| JSON | application/json | Object/array và kiểu dữ liệu |
| JSON Lines | application/jsonl | Mỗi dòng là một record hợp lệ |
| CSV | text/csv | Header, quoting và số cột |
| Parquet | application/vnd.apache.parquet | File signature, schema và row count |

Test từng format bằng query có dữ liệu, query không có rows và query trả nhiều rows. Query rỗng vẫn là kết quả thành công nếu server trả response hợp lệ; không biến “không có dữ liệu” thành lỗi transport.

### 5.5. Status code của query

| HTTP status | Ý nghĩa thường gặp |
|---|---|
| 200 | Query thành công; với streaming response phải đọc hết stream |
| 400 | Query hoặc request không hợp lệ |
| 401 | Thiếu/sai authentication |
| 403 | Không đủ quyền query database |
| 404 | Database không tồn tại |
| 405 | Method không được endpoint hỗ trợ |
| 422 | Request hợp lệ về cú pháp nhưng không thể xử lý theo contract |
| 429 | Query bị từ chối do cạn tài nguyên hoặc giới hạn concurrency trong các phiên bản/điều kiện được hỗ trợ |
| 500 | Lỗi server không phân loại |

Từ InfluxDB 3.10, query sai cú pháp được trả mã 4xx phù hợp thay vì 5xx. Đừng viết test mong một câu SQL sai phải luôn trả 500.

## 6. Kiểm thử streaming query và lỗi giữa luồng

Một query có thể trả 200 rồi stream rows dần. Nếu lỗi xảy ra sau khi response đã bắt đầu, server có thể kết thúc stream sớm; client phải kiểm tra việc đọc hết response chứ không chỉ nhìn status đầu tiên.

Release notes mô tả các thay đổi quan trọng:

- Trước 3.12.1, một số lỗi streaming CSV/JSON/JSON Lines xảy ra trước row đầu tiên có thể trả 200 rồi đóng kết nối.
- Từ 3.12.1, lỗi trước row đầu tiên được trả bằng error status và message.
- Lỗi xảy ra sau khi đã stream một số rows vẫn có thể kết thúc response sớm.
- Query vượt memory limit có thể được ánh xạ thành 429 trên Enterprise; hành vi còn phụ thuộc version, edition và output format.

Contract test cho streaming nên:

1. Tạo query trả nhiều rows, đọc stream đến EOF và xác nhận row count.
2. Kiểm tra JSONL từng dòng và phát hiện dòng cuối bị cắt.
3. Kiểm tra CSV có header và record hoàn chỉnh.
4. Tạo query cố ý vượt memory budget trong môi trường test có giới hạn tài nguyên.
5. Xác nhận lỗi trước row đầu tiên và lỗi sau khi stream bắt đầu được phân biệt đúng.
6. Không coi 200 là đủ nếu client chưa đọc hết stream.

Với JSON/CSV/JSONL, một lỗi sau row đầu tiên có thể không đổi status đã gửi. Nếu SDK cần bảo đảm toàn bộ kết quả, phải xử lý lỗi transport/truncated stream và không trả dataset dở dang như kết quả hoàn chỉnh.

## 7. Authentication contract

InfluxDB 3 Enterprise hỗ trợ nhiều cách xác thực, nhưng không phải scheme nào cũng dùng cho mọi endpoint:

| Scheme | Endpoint | Ghi chú |
|---|---|---|
| Bearer TOKEN | Tất cả endpoints | Scheme nên dùng cho client mới |
| Token TOKEN | V1/v2 compatibility endpoints | Tương thích cách gửi token của v2 |
| Basic base64(user:token) | V1-compatible /write và /query | Username bị bỏ qua; password là token |
| Query parameter p=TOKEN | V1-compatible /write và /query | Tương thích client cũ; tránh dùng nếu có thể vì token xuất hiện trong URL/log |

Contract test auth nên bao gồm:

- Không có Authorization header.
- Header sai scheme hoặc thiếu token.
- Token hợp lệ có quyền ghi/query.
- Token hợp lệ nhưng thiếu quyền ghi.
- Token có quyền trên database A nhưng request database B.
- Token hết hạn/đã bị thu hồi nếu hệ thống quản lý token có trạng thái đó.

Kỳ vọng chính:

- 401 biểu thị authentication không hợp lệ hoặc không được cung cấp.
- 403 biểu thị đã nhận diện credential nhưng không được phép thực hiện hành động.
- Token thiếu quyền không được phân loại thành lỗi mạng và không được tự động retry.

Không dùng token admin trong mọi test. Tạo token database-scoped để chứng minh permission boundary được thực thi.

## 8. Health và readiness contract

GET /health kiểm tra server đang chạy và có thể trả OK. Endpoint này không phải readiness check đầy đủ cho object storage. Trên Enterprise, health endpoint yêu cầu authentication theo mặc định trừ khi cấu hình thay đổi.

GET /ready kiểm tra server có thể truy cập object storage:

| Kết quả | Ý nghĩa |
|---|---|
| 200 OK | Server sẵn sàng nhận traffic theo readiness contract |
| 503 Service Unavailable | Server không truy cập được object storage |

Test load balancer/orchestrator phải dùng readiness contract khi quyết định đưa node vào traffic pool. Server process còn sống không đồng nghĩa node đã sẵn sàng phục vụ write/query.

## 9. Ánh xạ HTTP errors vào lỗi SDK

### 9.1. Phân loại lỗi ở tầng ứng dụng

Không để mọi lỗi SDK trở thành một exception tổng quát “InfluxDB failed”. Chuẩn hóa thành các nhóm để business logic quyết định hành động:

| Nhóm lỗi nội bộ | HTTP/transport thường gặp | Hành động |
|---|---|---|
| ValidationError | 400 | Sửa line protocol, query hoặc tham số |
| AuthenticationError | 401 | Cấp credential hợp lệ |
| PermissionError | 403 | Sửa token scope/RBAC |
| ResourceNotFoundError | 404 | Kiểm tra database/table/resource |
| MethodNotAllowedError | 405 | Sửa method hoặc endpoint |
| PayloadTooLargeError | 413 | Chia batch hoặc điều chỉnh giới hạn |
| SchemaLimitError | 422 | Sửa schema/giới hạn |
| ResourceExhaustedError | 429 | Giảm concurrency, thu nhỏ query hoặc đợi tài nguyên |
| ServiceUnavailableError | 503 | Retry có giới hạn; đọc Retry-After |
| GatewayTimeoutError | 504 từ proxy/gateway | Xem xét kết quả request có mơ hồ không trước khi retry |
| UnexpectedServerError | 500 hoặc lỗi 5xx khác | Ghi log và điều tra; không retry vô hạn |
| TransportError | DNS, TLS, timeout, connection reset | Phân biệt request chưa gửi, đã gửi nhưng chưa nhận response và response stream bị ngắt |

Bảng này là taxonomy của ứng dụng, không phải danh sách exception class được mọi SDK InfluxDB định nghĩa sẵn.

### 9.2. Không phân loại chỉ bằng nội dung message

Không nên viết logic dựa vào việc tìm một đoạn chữ cố định trong exception.message. Message có thể đổi theo release hoặc endpoint. Ưu tiên:

1. HTTP status code.
2. Error type/code có cấu trúc do SDK cung cấp.
3. Endpoint và operation.
4. Error body đã parse theo schema của endpoint.
5. Message chỉ dùng để log và hỗ trợ chẩn đoán.

Nếu SDK không công khai status code, dùng adapter quanh transport hoặc SDK error để giữ status/body; không parse chuỗi message làm giao diện ổn định nếu thư viện không cam kết điều đó.

### 9.3. Native v3 Python client

Tài liệu influxdb3-python mô tả exception InfluxDBError cho lỗi InfluxDB. Với synchronous write mặc định, client gửi request ngay và không tự retry failed requests. Batch writing có thể cấu hình retry, success_callback, error_callback và retry_callback.

Ví dụ xử lý synchronous write:

```python
from influxdb_client_3 import InfluxDBClient3, InfluxDBError

client = InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
)

line = "temperature,site=plant-a value=26.4 1700000000000000000"

try:
    client.write(record=line, write_precision="ns")
except InfluxDBError as exc:
    # Log exception and classify using documented SDK/transport details.
    # Do not retry every InfluxDBError indiscriminately.
    print(f"InfluxDB write failed: {exc}")
finally:
    client.close()
```

Trong batch mode, callback nhận InfluxDBError khi batch thất bại hoặc cần retry. Contract test phải xác nhận callback đúng loại dữ liệu, đúng batch và không đánh dấu success khi server trả non-204.

### 9.4. Native v3 Go client

influxdb3-go dùng net/http cho write và Flight/gRPC cho query. Write method trả error; query method cũng trả error nhưng lỗi query đến từ Flight/gRPC, không phải HTTP query endpoint.

Khi dùng native v3 endpoint và bật partial write, Go client có PartialWriteError để đọc từng LineError. Ví dụ:

```go
var err error
err = client.Write(ctx, []byte(lineProtocol))
if err != nil {
    var partialErr *influxdb3.PartialWriteError
    if errors.As(err, &partialErr) {
        for _, lineErr := range partialErr.LineErrors {
            log.Printf(
                "line %d rejected: %s (%s)",
                lineErr.LineNumber,
                lineErr.ErrorMessage,
                lineErr.OriginalLine,
            )
        }
    } else {
        log.Printf("write failed: %v", err)
    }
}
```

PartialWriteError và line-level details yêu cầu V3 API endpoint. Nếu client đang dùng V2 API endpoint, partial-write options bị bỏ qua. Trong test, đặt rõ UseV2Api: false khi muốn kiểm tra native v3 partial-write behavior.

### 9.5. InfluxDB v1/v2 clients

Các v1/v2 clients có thể tiếp tục ghi qua compatibility endpoints. Tuy nhiên:

- V2 client library dùng /api/v2/write để ghi.
- V2 /api/v2/query không phải query contract của InfluxDB 3.
- V1 query client có thể dùng /query với InfluxQL.
- Nếu ứng dụng cần query SQL/InfluxQL qua Flight, dùng InfluxDB 3 client tương ứng.

Không ánh xạ một HTTP status của compatibility API thành exception type cố định nếu SDK phiên bản cũ không cam kết giữ status. Contract test nên kiểm tra hành vi SDK thực tế và lưu lại endpoint mà nó gọi.

## 10. Retry, backoff và tính lặp an toàn

### 10.1. Không retry tất cả lỗi

Lỗi thường không nên retry nguyên request:

- 400: dữ liệu/query sai hoặc partial write; cần phân tích lỗi.
- 401: credential sai hoặc thiếu.
- 403: thiếu quyền.
- 404: resource không tồn tại.
- 405: method sai.
- 413: payload quá lớn.
- 422: vượt schema limit.

Lỗi có thể retry sau khi áp dụng backoff:

- 503: server tạm thời không khả dụng; đọc Retry-After nếu có.
- 429: resource exhaustion hoặc throttling theo contract/version; giảm concurrency và tuân thủ Retry-After nếu có.
- 504: thường do gateway timeout; phải xem request có thể đã được server xử lý hay chưa.
- Lỗi kết nối tạm thời: phân biệt lỗi trước khi gửi request với timeout sau khi body đã được gửi.

Không coi mọi 500 là transient. Lỗi 500 có thể là bug, schema/catalog issue hoặc lỗi không phục hồi được bằng cách gửi lại cùng payload.

### 10.2. Partial write không được retry như batch nguyên vẹn

Với native v3 accept_partial=true, 400 có thể đồng nghĩa một phần dữ liệu đã được ghi. Không retry toàn bộ batch mà không biết dòng nào đã được ghi.

Quy trình:

1. Parse rejected-line details.
2. Ghi log số dòng và nội dung lỗi, tránh log credential.
3. Sửa hoặc loại bỏ các dòng lỗi.
4. Chỉ gửi lại phần dữ liệu cần thiết.
5. Query xác minh kết quả sau khi sửa.

Với accept_partial=false hoặc compatibility endpoints, một batch bị từ chối toàn bộ khi có dòng sai. Vẫn phải phân biệt 400 do dữ liệu với lỗi transport không nhận được response.

### 10.3. Timestamp cố định khi retry

Một request bị timeout sau khi gửi có thể đã được server xử lý nhưng client chưa nhận được response. Nếu retry, hãy giữ nguyên line protocol và timestamp tường minh. Nếu bỏ timestamp, server gán thời gian hiện tại; gửi lại có thể tạo một point mới.

Một point được nhận diện bởi table, tag set và timestamp. Ghi lặp cùng identity sẽ hợp nhất field sets. Tuy nhiên, nếu các lần ghi cùng identity đặt giá trị khác nhau cho cùng field, InfluxDB 3 không bảo đảm overwrite nào thắng. Vì vậy:

- Chỉ xem retry là lặp an toàn khi payload và field values giống hệt nhau.
- Không dùng retry để cập nhật giá trị mới lên cùng timestamp.
- Dùng timestamp riêng cho mỗi event/state change.
- Với trạng thái cần giữ lịch sử, ưu tiên append-only và query phiên bản mới nhất theo time.

Không có một Idempotency-Key chung được tài liệu write API cam kết cho mọi endpoint; đừng tự giả định server khử trùng request theo header đó.

### 10.4. Backoff có giới hạn

Một chiến lược phổ biến là exponential backoff có jitter:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Đặt giới hạn số lần thử, tổng thời gian retry và số request đồng thời. Nếu Retry-After có mặt, dùng nó làm mức chờ tối thiểu hoặc tuân thủ đúng semantics của hạ tầng đang dùng. Không để hàng nghìn worker cùng retry một thời điểm sau khi server phục hồi.

## 11. Xây dựng contract test suite

### 11.1. Môi trường test

Tạo database riêng cho test và token chỉ có quyền cần thiết. Dùng timestamp cố định và tag values riêng cho mỗi test run để tránh dữ liệu từ lần chạy trước ảnh hưởng kết quả.

Pin phiên bản server, SDK, TLS/auth mode và schema mode. Nếu test cần kiểm tra 413, 422, 429 hoặc 503, cấu hình môi trường test để tái tạo được tình huống đó; không giả định status xuất hiện tự nhiên trong mọi máy.

### 11.2. Ma trận test tối thiểu

| Nhóm | Ca kiểm thử | Assertion |
|---|---|---|
| Health | /health | Server trả success theo cấu hình auth |
| Readiness | /ready với object store hoạt động | 200 |
| Readiness | /ready khi object store không truy cập được | 503 |
| Auth | Thiếu token | 401 |
| Auth | Token chỉ có quyền read dùng để write | 403 |
| Native write | Line protocol hợp lệ | 204, không body; query thấy point |
| Native write | Batch có một dòng lỗi, partial mặc định | 400; dòng hợp lệ vẫn tồn tại |
| Native write | Batch có một dòng lỗi, accept_partial=false | 400; không dòng nào tồn tại |
| V2 write | Batch có một dòng lỗi | 400; toàn batch không được ghi |
| V1 write | Batch có một dòng lỗi | 400; toàn batch không được ghi |
| Timestamp | Seconds/milliseconds/microseconds/nanoseconds | Query trả đúng thời điểm |
| Payload | Vượt body limit | 413 |
| Schema | Vượt giới hạn table/column | 422 |
| SQL query | Query hợp lệ | 200, đúng schema/rows |
| SQL query | SQL sai cú pháp | 4xx, không bị phân loại thành 5xx |
| Query auth | Token không có quyền đọc database | 403 |
| Query database | Database không tồn tại | 404 |
| Query format | JSON, JSONL, CSV, Parquet | Content type và dữ liệu hợp lệ |
| Query streaming | Đọc hết stream | Không mất rows/truncated payload |
| SDK | Python synchronous write lỗi | Exception được bắt và phân loại |
| SDK | Python batch write lỗi | Error/retry callback được gọi đúng |
| SDK | Go partial write | PartialWriteError chứa line details |
| SDK query | Flight/gRPC query lỗi | Lỗi Flight được xử lý riêng với HTTP errors |

### 11.3. Test side effects, không chỉ status

Một helper test nên gửi batch rồi query lại theo tag và time range riêng của test:

```sql
SELECT time, site, value
FROM contract_test
WHERE site = 'contract-run-001'
ORDER BY time;
```

Với accept_partial=true, xác nhận số rows/fields được ghi khớp các dòng hợp lệ. Với accept_partial=false và compatibility endpoints, xác nhận không có point nào thuộc batch.

### 11.4. Kiểm tra response body và header

Với success write 204, body phải rỗng. Với lỗi:

- Content-Type nên được kiểm tra theo response contract.
- Parse error, message, code hoặc line details theo endpoint.
- Với 503, kiểm tra Retry-After khi server trả header này.
- Với query, kiểm tra Content-Type khớp Accept/format.
- Không so sánh toàn bộ message string nếu release có thể thay câu chữ.

### 11.5. Test version regression

Ít nhất giữ các regression tests sau:

| Mốc phiên bản | Hành vi cần bảo vệ |
|---|---|
| 3.4.2 | /api/v2/write chuẩn hóa error body theo code và message |
| 3.10 | Token hợp lệ nhưng thiếu quyền trên /api/v2/write trả 403; line protocol lỗi ở /write và /api/v2/write trả 400; query sai cú pháp trả 4xx |
| 3.11.8 | Query vượt memory limit được ánh xạ thành 429 trong các trường hợp được release note mô tả; Enterprise đã có hành vi resource exhaustion tương ứng |
| 3.12.1 | Lỗi streaming trước row đầu tiên trả error status/message thay vì 200 rồi đóng kết nối; lỗi sau khi stream bắt đầu vẫn cần phát hiện truncated response |
| 3.12.3 | Dùng release hiện hành làm baseline; xác nhận các contract trên không bị regression |

Release notes là nguồn xác định mốc thay đổi. Khi test nhiều minor releases, không dùng một expected response cố định cho tất cả phiên bản nếu server đã thay đổi hành vi.

## 12. Ví dụ test HTTP bằng Python

Ví dụ dưới đây dùng requests để kiểm tra native v3 write và partial-write side effects. Đây là contract test HTTP; nó không thay thế test SDK Flight query.

```python
import requests

BASE = "http://localhost:8181"
TOKEN = "DATABASE_TOKEN"
DB = "telemetry"

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "text/plain",
    "Accept": "application/json",
}

good = "temperature,site=contract-run-001 value=26.4 1700000000000000101"
bad = 'temperature,site=contract-run-001 value="wrong-type" 1700000000000000102'

# Default accept_partial=true: valid line is persisted, bad line is rejected.
response = requests.post(
    f"{BASE}/api/v3/write_lp",
    params={"db": DB, "precision": "nanosecond"},
    headers=headers,
    data=f"{good}\n{bad}\n",
    timeout=10,
)

assert response.status_code == 400
error_body = response.json()
assert "error" in error_body or "message" in error_body

# A separate query must confirm the valid point exists.
query = requests.get(
    f"{BASE}/api/v3/query_sql",
    params={
        "db": DB,
        "q": "SELECT value FROM temperature WHERE site='contract-run-001' AND time=1700000000000000101",
        "format": "json",
    },
    headers={"Authorization": f"Bearer {TOKEN}"},
    timeout=10,
)
assert query.status_code == 200
```

Đoạn test dùng field value kiểu số. Nếu database/table đã có field type khác, hãy tạo table test riêng hoặc chọn field chưa được khai báo. Không tái sử dụng tag/time từ production.

### 12.1. Test atomic batch trên compatibility endpoint

```python
response = requests.post(
    f"{BASE}/api/v2/write",
    params={"bucket": DB, "precision": "ns"},
    headers={
        "Authorization": f"Token {TOKEN}",
        "Content-Type": "text/plain",
    },
    data=f"{good}\n{bad}\n",
    timeout=10,
)

assert response.status_code == 400

# Query the test timestamp range and assert neither point was written.
```

Phần query xác minh không có điểm nào phải được triển khai bằng một truy vấn đích riêng. Không dùng kết quả HTTP 400 làm bằng chứng duy nhất cho tính atomic.

## 13. Ví dụ kiểm tra SDK

### 13.1. Python client: synchronous và batch mode

Với influxdb3-python, synchronous write là mặc định và không tự retry failed requests. Batch mode cho phép cấu hình retry và callback:

```python
from influxdb_client_3 import (
    InfluxDBClient3,
    InfluxDBError,
    WriteOptions,
    write_client_options,
)

def on_success(config, data):
    print("batch written")

def on_error(config, data, exception: InfluxDBError):
    print(f"batch failed: {exception}")

def on_retry(config, data, exception: InfluxDBError):
    print(f"batch retry: {exception}")

options = WriteOptions(
    batch_size=100,
    flush_interval=1000,
    max_retries=3,
)

client_options = write_client_options(
    write_options=options,
    success_callback=on_success,
    error_callback=on_error,
    retry_callback=on_retry,
)

with InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
    write_client_options=client_options,
) as client:
    client.write(record="temperature,site=plant-a value=26.4 1700000000000000000")
```

Contract test cần kích hoạt cả success, permanent error và retryable error. Không chỉ kiểm tra callback được gọi; kiểm tra đúng callback và đúng batch data được truyền.

### 13.2. Go client: phân biệt partial write

Go v3 client có PartialWriteError khi dùng V3 API endpoint. Bật rõ UseV2Api: false nếu test cần partial write:

```go
client, err := influxdb3.New(influxdb3.ClientConfig{
    Host:     "http://localhost:8181",
    Token:    "DATABASE_TOKEN",
    Database: "telemetry",
    WriteOptions: &influxdb3.WriteOptions{
        UseV2Api: false,
        AcceptPartial: true,
    },
})
if err != nil {
    return err
}
defer client.Close()

err = client.Write(ctx, []byte(lineProtocol))
if err != nil {
    var partialErr *influxdb3.PartialWriteError
    if errors.As(err, &partialErr) {
        for _, lineErr := range partialErr.LineErrors {
            log.Printf(
                "line %d rejected: %s",
                lineErr.LineNumber,
                lineErr.ErrorMessage,
            )
        }
    } else {
        log.Printf("non-partial write error: %v", err)
    }
}
```

PartialWriteError và line-level details yêu cầu V3 API endpoint. Nếu client đang dùng V2 API endpoint, partial-write options bị bỏ qua. Trong test, đặt rõ UseV2Api: false khi muốn kiểm tra native v3 partial-write behavior.

Query của Go v3 client dùng Flight/gRPC. Nếu mục tiêu là kiểm thử HTTP /api/v3/query_sql, hãy gửi HTTP request trực tiếp trong test suite riêng. Nếu mục tiêu là kiểm thử client.Query, kiểm tra Flight errors, iterator và việc đọc hết kết quả.

## 14. Kiểm thử SDK query và Flight/gRPC

InfluxDB 3 Python client dùng HTTP cho write và Flight/gRPC cho query. Go v3 client cũng dùng net/http cho write và Flight cho query. Do đó:

- HTTP write contract test kiểm tra request/response của write API.
- HTTP query contract test kiểm tra /api/v3/query_sql, /api/v3/query_influxql hoặc /query.
- SDK query test kiểm tra Flight authentication, query execution, Arrow schema, iterator/stream và cancellation.

Không suy ra Flight query hoạt động chỉ vì HTTP query thành công. Ngược lại, Flight query thành công không chứng minh reverse proxy hoặc HTTP API được cấu hình đúng.

SDK query tests nên kiểm tra:

1. Query thành công trả schema đúng.
2. Không có rows trả kết quả rỗng nhưng không phát sinh lỗi giả.
3. SQL/InfluxQL sai được ánh xạ thành query error.
4. Token không có quyền đọc được xử lý đúng.
5. Query timeout/cancel không làm iterator bị dùng tiếp như kết quả đầy đủ.
6. Lỗi resource exhaustion được phân biệt với lỗi cú pháp.
7. Đọc hết iterator/stream trước khi đánh dấu query hoàn tất.

## 15. Test observability và chẩn đoán

Khi contract test thất bại, log đủ dữ liệu để xác định lỗi nhưng không làm lộ token:

- Test case ID và correlation ID nội bộ.
- Server version, SDK version và endpoint.
- HTTP method, path và query parameters đã loại credential.
- Status code, response headers quan trọng và error body đã redacted.
- Request payload hash hoặc fixture ID; tránh log toàn bộ dữ liệu nhạy cảm.
- Số batch lines, timestamp range và precision.
- Retry attempt, backoff duration và kết quả cuối.
- Query format, rows đã nhận và trạng thái stream/iterator.

Với 503, ghi lại Retry-After. Với 429, ghi lại loại tài nguyên bị cạn nếu response có chi tiết. Với partial write, lưu rejected line numbers và lý do để có thể tái tạo lỗi mà không cần ghi lại token hoặc toàn bộ payload.

## 16. Lỗi thường gặp trong contract tests

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Test mong 400 đồng nghĩa không có point nào được ghi | Quên partial write mặc định của /api/v3/write_lp | Query lại dữ liệu; dùng accept_partial=false nếu muốn atomic batch |
| V2 write test mong partial write | /api/v2/write không hỗ trợ partial write | Kiểm tra toàn batch bị từ chối |
| SDK báo lỗi nhưng HTTP test pass | SDK đang gọi endpoint khác hoặc dùng Flight thay HTTP | Ghi lại transport và endpoint thực tế |
| /api/v2/query trả lỗi | V2 query API không phải contract query của InfluxDB 3 | Dùng v3 SQL/InfluxQL API hoặc v1 /query |
| Token thiếu quyền bị retry liên tục | Gộp 401 và 403 vào nhóm transient | Phân biệt authentication và authorization |
| V2 write parse error trả 500 trong test cũ | Test dùng baseline trước thay đổi 3.10 | Cập nhật expected contract theo version |
| Query trả 200 nhưng thiếu rows | Stream bị kết thúc sớm sau khi bắt đầu | Kiểm tra EOF, parse record cuối và query error path |
| Query memory error mong 500 | Release mới ánh xạ resource exhaustion thành 429 | Pin version và cập nhật status mapping |
| Retry tạo thêm point ngoài dự kiến | Request không có timestamp tường minh | Gửi timestamp ổn định và cùng payload |
| Retry làm giá trị cũ/mới không xác định | Ghi khác field values vào cùng time/tag identity | Dùng append-only timestamp, không dựa vào overwrite |
| SDK không cung cấp rejected line details | Đang dùng V2 API endpoint hoặc compatibility client | Dùng V3 endpoint và SDK hỗ trợ partial-write details |
| Test 413 không ổn định giữa môi trường | Body-size limit khác nhau ở proxy/server | Pin cấu hình và kiểm tra request vượt ngưỡng có kiểm soát |

## 17. Bài thực hành

### Bài A — Phân biệt ba write endpoints

Gửi một batch có hai dòng hợp lệ và một dòng sai kiểu field đến /api/v3/write_lp, /api/v2/write và /write. Nêu status và side effect mong đợi.

**Đáp án:** Native v3 mặc định trả 400 nhưng ghi các dòng hợp lệ; nếu accept_partial=false, không ghi dòng nào. Hai compatibility endpoints trả 400 và từ chối toàn bộ batch.

### Bài B — Token thiếu quyền

Một token hợp lệ có quyền đọc nhưng không có quyền ghi database. Client gọi /api/v2/write trên server 3.10+. Nên phân loại response như thế nào?

**Đáp án:** 403 Forbidden là authorization error, không phải transient network error. Sửa token scope/permission; không retry nguyên request bằng cùng token.

### Bài C — Query streaming

Query SQL trả 200, client đọc được 500 rows rồi kết nối kết thúc trước khi hết dữ liệu. Có thể đánh dấu query thành công không?

**Đáp án:** Không. Kiểm tra stream/iterator có kết thúc bình thường, parse record cuối và xác định lỗi sau khi stream bắt đầu. Không trả kết quả dở dang như dataset hoàn chỉnh.

### Bài D — SDK query path

Python InfluxDBClient3.query() thành công nhưng /api/v3/query_sql bị proxy trả 404. Điều gì có thể giải thích khác biệt?

**Đáp án:** Python v3 client dùng Flight/gRPC cho query, không nhất thiết gọi HTTP query endpoint. Kiểm tra Flight path riêng; kiểm tra reverse proxy và HTTP endpoint bằng HTTP contract test riêng.

### Bài E — Retry sau timeout

Write request timeout sau khi gửi body. Ứng dụng tạo timestamp mới khi retry. Rủi ro là gì?

**Đáp án:** Nếu lần đầu đã được server xử lý, retry với timestamp mới tạo một point khác thay vì cùng identity. Giữ timestamp tường minh và payload ổn định; không dùng retry để ghi giá trị mới lên cùng point identity.

## 18. Checklist release contract

- [ ] Đã pin InfluxDB Enterprise version, SDK version và runtime.
- [ ] Đã ghi endpoint/method thực tế của từng client.
- [ ] Đã test native v3, v2 compatibility và v1 compatibility theo hợp đồng riêng.
- [ ] Đã kiểm tra Content-Type, Accept, Authorization và precision.
- [ ] Đã test success response 204 không body.
- [ ] Đã test partial write mặc định và accept_partial=false.
- [ ] Đã xác minh side effects bằng query sau write.
- [ ] Đã test atomic batch behavior của /api/v2/write và /write.
- [ ] Đã test 401, 403, 404, 405, 413, 422 theo quyền/cấu hình.
- [ ] Đã test 503 và Retry-After.
- [ ] Đã test query SQL/InfluxQL, response formats và empty result.
- [ ] Đã test streaming EOF và phát hiện response bị cắt.
- [ ] Đã test Flight/gRPC query riêng với HTTP query.
- [ ] Đã kiểm tra SDK exception/callback/PartialWriteError.
- [ ] Đã phân biệt permanent errors với transient errors.
- [ ] Đã giới hạn retry, backoff và concurrency.
- [ ] Đã dùng timestamp tường minh và payload ổn định khi retry.
- [ ] Đã chạy regression suite theo mốc 3.10, 3.11.8, 3.12.1 và release đang triển khai.
- [ ] Đã redacted token và dữ liệu nhạy cảm khỏi logs.

## 19. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Enterprise — HTTP API](https://docs.influxdata.com/influxdb3/enterprise/api/) — danh mục endpoint, request và response schemas.
2. [InfluxDB 3 Enterprise — Write data API](https://docs.influxdata.com/influxdb3/enterprise/api/write-data/) — native v3/v2/v1 write endpoints, precision, partial write và response status.
3. [InfluxDB 3 Enterprise — Query data API](https://docs.influxdata.com/influxdb3/enterprise/api/query-data/) — SQL/InfluxQL HTTP endpoints, formats và query status.
4. [InfluxDB 3 Enterprise — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/enterprise/write-data/troubleshoot/) — write responses, rejected lines và Retry-After.
5. [InfluxDB 3 Enterprise — Authentication](https://docs.influxdata.com/influxdb3/enterprise/api/authentication/) — Bearer, Token, Basic và v1 compatibility authentication.
6. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — thay đổi API và lỗi theo từng phiên bản, gồm 3.10 và 3.12.1.
7. [InfluxDB 3 Enterprise — Python client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/python/) — InfluxDBError, synchronous/batch write, callbacks và Flight query.
8. [InfluxDB 3 Enterprise — Go client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/go/) — HTTP write, Flight query và PartialWriteError.
9. [InfluxDB 3 Enterprise — Line protocol reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — duplicate points, primary identity và giới hạn overwrite.
10. [InfluxDB 3 Enterprise — Query with SQL parameters](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/parameterized-queries/) — parameterized SQL qua HTTP API.

**Ghi nhớ:** Contract test phải kiểm tra cả status, response body, transport và side effect. Native v3 write có partial-write semantics; compatibility v1/v2 write là atomic theo batch. 401/403 là lỗi xác thực/quyền, 400/413/422 cần sửa request hoặc schema, còn 429/503 cần xử lý tài nguyên và retry có giới hạn. Với SDK v3, write thường đi qua HTTP nhưng query có thể đi qua Flight/gRPC; luôn kiểm thử đúng transport mà ứng dụng đang sử dụng và pin hành vi theo phiên bản InfluxDB cụ thể.
