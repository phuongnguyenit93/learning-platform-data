# Mã trạng thái HTTP, nội dung lỗi và chính sách thử lại

> **Chương:** HTTP API  
> **Phạm vi:** Đọc HTTP status, headers và response body khi ghi/đọc dữ liệu qua InfluxDB HTTP API; phân biệt hành vi theo endpoint của InfluxDB 1.x, 2.x OSS, Cloud TSM và 3 Core; thiết kế retry có giới hạn, xử lý partial write, timeout và lỗi tạm thời.

## 1. Mục tiêu học tập

Một pipeline metrics có thể gửi hàng nghìn point trong mỗi request. Khi client nhận 400, 413, 422, 429 hoặc timeout, hành động sai có thể khiến dữ liệu bị ghi lặp, backlog tăng hoặc che giấu lỗi schema. Mã HTTP là điểm bắt đầu chẩn đoán; muốn quyết định retry phải đọc cả **sản phẩm, endpoint, status, response body và headers**.

Sau bài này, người học có thể:

1. Đọc status line, Content-Type, Retry-After và body lỗi.
2. Phân biệt lỗi request, xác thực, resource, schema, payload size, quota và server tạm thời.
3. So sánh endpoint /write v1, /api/v2/write và /api/v3/write_lp.
4. Nhận biết batch đã bị từ chối toàn bộ hay đã ghi một phần.
5. Thiết kế exponential backoff có jitter, tôn trọng Retry-After và giới hạn retry.
6. Xử lý timeout/connection reset mà không tạo duplicate event do tự đổi timestamp.

## 2. Một HTTP response gồm những phần nào?

Ví dụ request ghi line protocol đến InfluxDB 2:

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

Response thành công thường có dạng:

~~~http
HTTP/1.1 204 No Content
Date: Tue, 01 Dec 2026 10:00:00 GMT
~~~

Response lỗi có thể chứa status, headers và body:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "code": "invalid",
  "message": "unable to parse line protocol"
}
~~~

| Thành phần | Câu hỏi | Cách dùng |
|---|---|---|
| Status line | Request thành công hay thất bại ở tầng HTTP? | Chọn nhánh xử lý theo endpoint |
| Response headers | Server yêu cầu client làm gì tiếp? | Đọc Retry-After, Content-Type, request/cluster ID |
| Response body | Dòng hoặc resource nào có vấn đề? | Parse theo JSON/CSV/text/HTML được trả về |
| Thời gian response | Server phản hồi chậm hay nhanh? | Đối chiếu timeout, latency và queue |
| Request context | Request nào, database/bucket nào, batch nào? | Gắn batch ID, environment, endpoint và time range vào log |

**Không giả định mọi response lỗi đều là JSON.** InfluxDB Cloud TSM có thể trả text/html cho một số quota errors; reverse proxy có thể trả HTML/plain text khi request bị chặn trước khi tới InfluxDB. Đọc Content-Type trước khi parse body.

### 2.1. Headers và tham số của request ghi

| Header / tham số | Vai trò | Sai cấu hình thường gây ra |
|---|---|---|
| Authorization | Token hoặc credential | 401/403 |
| Content-Type: text/plain; charset=utf-8 | Khai báo line protocol trong body | 400, 415 hoặc lỗi parser |
| Content-Encoding: gzip | Báo body đã nén gzip | Body không giải nén được nếu header không khớp |
| Accept: application/json | Đề nghị định dạng body lỗi | Body không theo định dạng client mong đợi nếu service/proxy chọn khác |
| precision | Đơn vị timestamp | Point có thể nằm sai thời gian nếu đơn vị không khớp |
| db, bucket, org, rp | Chọn nơi ghi theo API/version | 404 hoặc ghi nhầm đích |

Với curl, dùng --data-binary để giữ nguyên newline trong batch line protocol. Không gửi body line protocol với Content-Type application/json chỉ vì response lỗi là JSON.

## 3. Bản đồ endpoint và status theo thế hệ

| Sản phẩm / endpoint | Đích dữ liệu | Success điển hình | Khác biệt cần nhớ |
|---|---|---|---|
| InfluxDB 1.x OSS POST /write | db + tùy chọn rp | 204 | Precision mặc định nanoseconds; body lỗi thường có error; 400 có thể mô tả partial write |
| InfluxDB 2.x OSS POST /api/v2/write | org + bucket | 204 | Ghi đồng bộ; 400 malformed khác 422 semantic rejection |
| InfluxDB Cloud (TSM) POST /api/v2/write | Bucket gắn với token/org | 2xx, thường 204 | Request được queue và xử lý bất đồng bộ; có quota 429 |
| InfluxDB 3 Core POST /api/v3/write_lp | db | 204 | 400 có thể là partial write; accept_partial điều khiển all-or-nothing |
| InfluxDB 3 Core POST /api/v2/write | Database qua tham số tương thích bucket | 204 | Compatibility endpoint; batch lỗi bị từ chối toàn bộ |
| InfluxDB 3 Core POST /write | Database qua API v1 compatibility | 204 | Hành vi và body theo compatibility API; xác nhận release đang chạy |

Không thay endpoint chỉ để thử xem endpoint nào hết lỗi. Mỗi endpoint có contract riêng về authentication, resource naming, precision, partial write và response body.

### 3.1. InfluxDB 1.x — /write

~~~bash
curl --include --request POST \
  'http://localhost:8086/write?db=plant&rp=autogen&precision=ns' \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

| Status | Ý nghĩa ở v1 /write | Hành động ban đầu |
|---|---|---|
| 204 | Ghi thành công | Đánh dấu request thành công |
| 400 | Line protocol sai cú pháp hoặc field type conflict | Đọc error; kiểm tra partial write và số point bị drop |
| 401 | Không xác thực được khi auth được bật | Kiểm tra user/password hoặc cấu hình auth |
| 404 | Database không tồn tại | Sửa db/target |
| 413 | Request entity quá lớn | Giảm kích thước batch |
| 500 | Lỗi server; ví dụ retention policy không tồn tại | Kiểm tra rp, logs và trạng thái server |

Body lỗi có thể như sau:

~~~json
{"error":"partial write: invalid field type dropped=1"}
~~~

Với v1, **đừng suy rằng mọi 400 đều có nghĩa toàn batch chưa ghi gì**. Error message có thể báo partial write và số point bị drop; các point hợp lệ khác có thể đã được ghi. Hãy giữ body gốc và đối chiếu theo nội dung cụ thể.

### 3.2. InfluxDB 2.x OSS — /api/v2/write

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

InfluxDB OSS v2 xử lý ghi đồng bộ. Response 204 xác nhận batch được ghi theo API.

| Status | Ý nghĩa trong OSS v2 write | Hành động |
|---|---|---|
| 204 | Toàn bộ request data được ghi | Thành công |
| 400 | Request/line protocol malformed; toàn batch bị từ chối | Sửa cú pháp hoặc tham số; không retry nguyên payload |
| 401 | Header/token sai hoặc token thiếu quyền ghi bucket | Kiểm tra token và permission |
| 404 | Organization hoặc bucket không tồn tại | Xác minh org/bucket/ID |
| 413 | Payload vượt giới hạn đọc body | Chia nhỏ batch |
| 422 | Request đúng cú pháp nhưng point bị từ chối do lỗi ngữ nghĩa; một số point khác có thể đã ingest | Đọc message, rejected points và đối soát partial write |
| 500 | Lỗi server không dự kiến | Điều tra; retry có giới hạn nếu xác định là tạm thời |
| 503 | Server tạm thời không nhận ghi; có Retry-After | Chờ theo header rồi thử lại có giới hạn |

Ví dụ body 422 có thể mô tả schema conflict hoặc retention policy violation:

~~~json
{
  "code": "unprocessable entity",
  "message": "partial write: rejected points due to field type conflict"
}
~~~

422 không tương đương 400 malformed: response 422 có thể đi kèm point đã được chấp nhận. Đừng gửi lại toàn batch mà chưa xác định phần nào đã được ghi.

### 3.3. InfluxDB Cloud (TSM) — endpoint v2 và quota

Cloud TSM dùng endpoint /api/v2/write, nhưng write được validate rồi queue để xử lý bất đồng bộ. 2xx nghĩa là request được queue thành công; point có thể chưa query được ngay.

- 204 không chứng minh point đã xuất hiện trong query ngay tại thời điểm response.
- 400 có thể báo line protocol sai hoặc bucket schema conflict.
- 429 Too Many Requests có thể do quota write/query/delete của plan.
- Nếu rate limit có thể tự reset, response có thể có Retry-After.
- Một số quota không tự reset, ví dụ giới hạn cardinality; trường hợp đó có thể không có Retry-After.
- 503 cho biết dịch vụ tạm thời không sẵn sàng; đọc Retry-After trước khi thử lại.

Khi Cloud TSM trả 429, không tăng số request song song. Hãy giảm concurrency/throughput, đợi cửa sổ quota reset nếu có header và xem giới hạn plan. Lỗi quota không thể giải quyết bằng retry dồn dập.

### 3.4. InfluxDB 3 Core — native /api/v3/write_lp

| Status | Ý nghĩa |
|---|---|
| 204 | Toàn bộ batch được ingest |
| 400 | Một phần hoặc toàn bộ lines bị reject; mặc định accept_partial=true nên dòng hợp lệ có thể đã được ghi |
| 401 | Thiếu/sai Authorization hoặc token không có quyền |
| 403 | Truy cập bị từ chối |
| 404 | Database hoặc resource đích không tồn tại |
| 413 | Request entity quá lớn |
| 422 | Vượt giới hạn schema như số database, table, columns, tag columns hoặc fields |
| 500 | Internal server error |
| 503 | Server tạm thời không nhận ghi; Retry-After chỉ thời điểm thử lại |

Ví dụ body 400 khi accept_partial=true:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "factory_sensor,site=hcm temperature_c=\"hot\"",
      "line_number": 2,
      "error_message": "invalid column type"
    }
  ]
}
~~~

data liệt kê dòng bị reject (tối đa 100 điểm trong response troubleshooting hiện hành). Nếu muốn từ chối toàn bộ batch khi có một dòng lỗi, gửi accept_partial=false. Khi đó 400 nghĩa là toàn batch bị từ chối và không ghi point nào.

**Không nhầm với /api/v2/write compatibility trên Core:** endpoint v2 compatibility từ chối toàn bộ batch nếu có dòng không hợp lệ; tham số accept_partial bị bỏ qua. Partial-write behavior ở trên là của native /api/v3/write_lp.

### 3.5. 429 trên InfluxDB 3 Core theo phiên bản

Từ **InfluxDB 3 Core 3.12+**, giới hạn WAL buffered writes được enforce. Khi buffer đạt ngưỡng, request ghi có thể nhận:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{"error":"wal buffer is full; writes are temporarily rejected, retry shortly"}
~~~

Đây là backpressure của WAL, không phải lỗi token hay line protocol. Đợi flush giải phóng buffer rồi retry sau một khoảng ngắn; đồng thời theo dõi backlog, WAL flush và tốc độ ingest. Các bản trước 3.12 có thể không enforce giới hạn này theo cùng cách, vì vậy luôn ghi lại server version khi phân tích.

## 4. Bảng phân loại status HTTP

Bảng này là hướng dẫn chung. **Contract cụ thể của endpoint ở mục 3 luôn được ưu tiên** nếu có khác biệt.

| Status | Diễn giải | Retry nguyên request? | Việc cần làm |
|---|---|---|---|
| 2xx | Request thành công theo contract | Không | Ghi nhận success; với query vẫn kiểm tra body |
| 3xx | Redirect | Không tự động trong mọi trường hợp | Kiểm tra base URL, HTTPS và host đích; tránh chuyển credential sang host khác |
| 400 | Request/body/line protocol không hợp lệ | Không | Đọc body, sửa payload/params; xác định partial write |
| 401 | Thiếu hoặc sai xác thực | Không | Kiểm tra token/password/header và thời hạn |
| 403 | Đã nhận dạng nhưng không được phép | Không | Kiểm tra role/scope/ACL/policy |
| 404 | Sai route hoặc resource không tồn tại | Không | Kiểm tra endpoint/version/database/bucket/org |
| 405 | Dùng sai HTTP method | Không | Dùng đúng GET/POST theo API |
| 413 | Body vượt giới hạn | Không gửi lại nguyên cỡ | Chia batch; kiểm tra proxy và server limit |
| 415 | Content-Type/encoding không hỗ trợ | Không | Dùng đúng text/plain, charset hoặc encoding được API hỗ trợ |
| 422 | Request hợp cú pháp nhưng dữ liệu bị từ chối | Không gửi lại nguyên batch mù | Đọc rejected points; sửa schema/retention/limit |
| 429 | Quota hoặc buffer/rate limit | Có, sau khi chờ | Tôn trọng Retry-After, giảm tốc độ/concurrency |
| 500 | Lỗi nội bộ | Chỉ retry có giới hạn | Kiểm tra logs và nguyên nhân; tránh vòng lặp vô hạn |
| 502/504 | Gateway/proxy không nhận được response đúng hạn | Kết quả có thể chưa rõ | Đối soát trước khi retry; kiểm tra proxy/network |
| 503 | Server tạm thời không sẵn sàng | Có, theo chính sách | Đọc Retry-After; giữ batch và backoff |
| Timeout/connection reset | Không nhận được response | Trạng thái không xác định | Không giả định chưa ghi; dùng timestamp/event ID ổn định và đối soát |

## 5. Đọc response body theo đúng API

### 5.1. InfluxDB 1.x — trường error

Response lỗi v1 thường có dạng:

~~~json
{
  "error": "database not found: plant"
}
~~~

Một số lỗi ghi có thể có tiền tố partial write, kèm số point bị drop. Hãy giữ message đầy đủ vì nó thường cho biết:

- Database/retention policy không tồn tại.
- Line protocol không parse được.
- Field type conflict.
- Timestamp không hợp lệ.
- Một số point bị loại bỏ.

### 5.2. InfluxDB 2.x — code, message, op, err, line

Body lỗi v2 có thể có:

~~~json
{
  "code": "invalid",
  "message": "unable to parse line protocol",
  "op": "http",
  "err": "parsing failed",
  "line": 3
}
~~~

| Trường | Ý nghĩa |
|---|---|
| code | Mã lỗi dạng máy đọc được |
| message | Giải thích dễ đọc, có thể chứa partial-write details |
| op | Thao tác logic khi lỗi phát sinh |
| err | Chuỗi lỗi chi tiết hơn |
| line | Dòng đầu tiên có malformed data khi được trả về |

Không phải response nào cũng có đủ mọi trường. Code phải kiểm tra trường tồn tại trước khi đọc.

### 5.3. InfluxDB 3 Core — error và data

Native v3 write có thể trả:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "factory_sensor,site=hcm temperature_c=\"hot\"",
      "line_number": 2,
      "error_message": "invalid column type"
    }
  ]
}
~~~

Ghi lại line_number, original_line và error_message đã được làm sạch. Khi log production, cân nhắc che thông tin nhạy cảm trong line protocol; không log toàn bộ payload nếu field có dữ liệu cá nhân hoặc bí mật.

### 5.4. Body có thể là HTML hoặc CSV

Một số Cloud quota errors hoặc proxy errors không trả JSON. Client nên:

1. Đọc Content-Type.
2. Nếu là JSON, parse theo schema tương ứng.
3. Nếu là text/HTML, lưu một đoạn body đã giới hạn kích thước và loại bỏ thông tin nhạy cảm.
4. Nếu body rỗng (ví dụ 204), không gọi JSON parser.

Không bỏ qua response body chỉ vì status đã cho biết lỗi. Body thường là phần duy nhất cho biết dòng nào hoặc quota nào bị vi phạm.

## 6. HTTP 200 không phải lúc nào cũng có nghĩa query thành công

Các endpoint query cũng cần đọc body:

- **InfluxDB 1.x /query:** HTTP 200 có thể chứa results[] với một phần tử có error, ví dụ database không tồn tại. Kiểm tra từng results[i].error, nhất là khi gửi nhiều statement.
- **InfluxDB 2.x /api/v2/query:** HTTP 200 có thể trả CSV hoặc body có mảng errors; kiểm tra errors trước khi coi query thành công.
- **InfluxDB 3 Core query APIs:** thường trả 200 và results khi thành công; lỗi request, quyền, database hoặc method có thể trả 400, 401, 403, 404, 405, 422 tùy endpoint.

Ví dụ response v1:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {
      "error": "database not found: plant"
    }
  ]
}
~~~

Nếu client chỉ kiểm tra status_code == 200, ứng dụng có thể báo query thành công dù database không tồn tại. Với query APIs, phải kiểm tra cả status và error envelope của body.

## 7. Phân biệt lỗi dữ liệu và lỗi có thể thử lại

### 7.1. Lỗi không nên retry nguyên trạng

| Tình huống | Vì sao không retry nguyên payload? | Cách sửa |
|---|---|---|
| Line protocol sai cú pháp | Cùng payload sẽ tiếp tục lỗi parser | Sửa dấu phẩy, khoảng trắng, escape và field set |
| Timestamp sai precision | Request có thể được chấp nhận nhưng thời gian sai | Chỉ định precision đúng với timestamp |
| Field type conflict | Field đã có kiểu khác | Chuẩn hóa kiểu từ producer hoặc đổi field key/schema theo kế hoạch |
| Retention violation | Point nằm ngoài cửa sổ được giữ | Xác định dữ liệu cũ có cần backfill và target policy phù hợp không |
| Database/bucket không tồn tại | Retry không tự tạo resource trong mọi API | Tạo đúng resource bằng quy trình quản trị |
| Token hết hạn/thiếu quyền | Server tiếp tục từ chối | Sửa credential/scope qua quy trình quản trị |
| Body quá lớn | Cùng kích thước sẽ tiếp tục bị từ chối | Chia nhỏ batch hoặc nén khi endpoint hỗ trợ |
| Schema limit | Giới hạn tài nguyên đã đạt | Kiểm tra schema/table/column limits và thiết kế dữ liệu |

### 7.2. Lỗi có thể retry sau khi kiểm soát

| Tình huống | Điều kiện retry |
|---|---|
| 429 | Đợi Retry-After hoặc backoff; giảm concurrency/rate |
| 503 | Đợi Retry-After; giữ nguyên batch và retry trong budget |
| 500 | Chỉ retry hữu hạn nếu logs/monitoring cho thấy lỗi tạm thời |
| 502/504 từ proxy | Kiểm tra kết nối và trạng thái request; xử lý như kết quả chưa chắc chắn |
| Timeout/connection reset | Xác định request có thể đã tới server; dùng timestamp/event identity ổn định và đối soát |
| DNS/connect failure | Retry sau khi kiểm tra network, giới hạn số lần và thời gian |

**Không biến mọi 5xx thành retry vô hạn.** 500 có thể là lỗi cấu hình hoặc lỗi phần mềm lặp lại; phải có retry budget và cảnh báo.

## 8. Exponential backoff và jitter

Khi server yêu cầu thử lại, các client không nên cùng gửi lại tại một thời điểm. Nếu 1.000 agent cùng retry sau đúng 5 giây, server có thể nhận một write spike mới.

Một chính sách thông dụng:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Sau đó thêm **full jitter**:

\[
\text{sleep}_n \sim U(0,d_n)
\]

Trong đó:

- d0: delay ban đầu, ví dụ 500 ms.
- n: số lần retry đã thực hiện.
- dmax: giới hạn, ví dụ 30 giây.
- U(0,dn): chọn ngẫu nhiên một khoảng chờ từ 0 đến dn.

Khi có Retry-After, không retry trước thời điểm server yêu cầu. Có thể cộng jitter nhỏ sau mốc đó:

\[
\text{sleep} = \text{RetryAfter} + U(0,j)
\]

### 8.1. Retry-After có hai định dạng

Header HTTP Retry-After có thể là:

~~~http
Retry-After: 5
~~~

Nghĩa là chờ ít nhất 5 giây, hoặc là HTTP-date:

~~~http
Retry-After: Tue, 01 Dec 2026 10:05:00 GMT
~~~

Client nên parse cả hai dạng. Nếu header sai định dạng, dùng backoff có giới hạn và ghi nhận header lỗi trong telemetry.

### 8.2. Retry budget

Đặt đồng thời:

- Số lần retry tối đa.
- Tổng thời gian retry tối đa cho một batch.
- Delay tối đa giữa hai lần thử.
- Giới hạn số batch đang retry đồng thời.
- Hạn mức backlog/queue và nơi giữ batch khi hết budget.

Khi hết budget, chuyển batch sang **dead-letter queue (DLQ)** hoặc durable outbox để điều tra/replay có kiểm soát. Không xóa batch âm thầm và không để retry loop giữ bộ nhớ vô hạn.

## 9. Xử lý partial write trước khi retry

Đây là phần dễ gây duplicate nhất.

| Endpoint | Trường hợp | Có thể đã ghi một phần? |
|---|---|---|
| v1 /write | 400 body có partial write/dropped=N | Có thể |
| v2 OSS /api/v2/write | 400 malformed line | Không; toàn batch bị từ chối |
| v2 OSS /api/v2/write | 422 semantic rejection | Có; point hợp lệ có thể đã được ghi |
| Cloud TSM /api/v2/write | 400 schema conflict/partial details | Có thể; đọc body và rejected-points details |
| v3 Core /api/v3/write_lp | 400, mặc định accept_partial=true | Có; dòng hợp lệ được ghi |
| v3 Core /api/v3/write_lp | 400 với accept_partial=false | Không; toàn batch bị từ chối |
| v3 Core /api/v2/write compatibility | 400 | Không; toàn batch bị từ chối |

### 9.1. Quy trình khi nhận partial write

1. Lưu response body và batch ID.
2. Đọc số dòng/point bị reject và lý do.
3. Xác định phần đã accepted và phần rejected.
4. Sửa payload của các dòng rejected.
5. Chỉ gửi lại phần đã sửa, nếu có thể xác định chính xác.
6. Nếu không thể xác định phần đã accepted, đối soát bằng timestamp/tag/event ID trước khi replay.
7. Ghi lại số accepted/rejected/replayed để phát hiện duplicate.

Ví dụ batch v3 có 3 dòng, dòng 2 sai kiểu field. Nếu accept_partial=true, dòng 1 và 3 có thể đã được ghi; retry cả ba dòng sau khi sửa dòng 2 sẽ gửi lại cả những dòng đã thành công.

### 9.2. Chọn all-or-nothing khi nghiệp vụ cần

Nếu batch là một đơn vị logic và không thể chấp nhận một phần:

- v3 native /api/v3/write_lp: đặt accept_partial=false.
- v3 compatibility /api/v2/write: batch lỗi bị từ chối toàn bộ.
- v2 OSS: 400 malformed từ chối toàn bộ; 422 vẫn có thể là partial semantic rejection, cần đọc body.

All-or-nothing ở endpoint chỉ áp dụng cho request đó; nó không tạo transaction bao trùm nhiều HTTP requests hoặc nhiều hệ thống.

## 10. Timeout, retry và nguy cơ ghi trùng

Tình huống:

1. Client gửi batch.
2. Server nhận và có thể đã ghi dữ liệu.
3. Response bị mất hoặc proxy timeout.
4. Client chỉ thấy timeout/504.

Không thể kết luận request chưa được xử lý. Đây là **ambiguous outcome**.

### 10.1. Quy tắc giảm duplicate

- Tạo timestamp từ event/source một lần và giữ nguyên qua retry; không gọi now() lại cho cùng event.
- Dùng cùng measurement, tag set và timestamp cho cùng point khi replay.
- Giữ event ID/sequence ở hệ thống upstream hoặc metadata có thể đối soát.
- Log batch ID, số dòng, time range, tag scope và target database/bucket.
- Khi cần exactly-once nghiệp vụ, dùng durable source queue/outbox, offset hoặc ledger ở tầng ứng dụng; không dựa vào HTTP write endpoint đơn lẻ.

InfluxDB xác định point dựa trên measurement, tag set và timestamp, nhưng điều đó không tương đương transaction exactly-once cho toàn pipeline. Hai producer cùng ghi một point hoặc retry với field values khác nhau có thể gây merge/overwrite semantics không mong muốn.

### 10.2. Khi nào query lại trước khi retry?

Với một batch quan trọng bị timeout:

1. Nếu có event ID/tag có thể lọc, query khoảng thời gian hẹp theo event timestamp.
2. Đối chiếu các point đã thấy với batch nguồn.
3. Chỉ replay phần thiếu khi có thể xác định chắc chắn.
4. Nếu không có khóa đối soát, giữ batch trong queue và yêu cầu reconciliation thay vì tạo timestamp mới.

Không query lại từng point cho mọi metrics throughput cao; dùng đối soát theo batch/time window hoặc sample verification để tránh tạo tải query quá lớn.

## 11. Ví dụ client phân loại lỗi và tính thời gian retry

Ví dụ Python dưới đây minh họa phần **chính sách chờ**. Phần gửi HTTP cần được nối với client của ứng dụng và phải giữ nguyên payload/batch ID qua mỗi lần thử.

~~~python
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import random

RETRYABLE_STATUSES = {408, 429, 500, 502, 503, 504}

def retry_after_seconds(value):
    """Parse Retry-After as delta-seconds or HTTP-date."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return max(0.0, (retry_at - now).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None

def classify_write_response(status, headers, body):
    if 200 <= status < 300:
        return "SUCCESS"
    if status in {400, 422}:
        # Inspect body for partial write and rejected lines.
        return "FIX_PAYLOAD_OR_RECONCILE"
    if status in {401, 403}:
        return "FIX_CREDENTIALS_OR_PERMISSIONS"
    if status in {404, 405, 415}:
        return "FIX_ENDPOINT_OR_RESOURCE"
    if status == 413:
        return "SPLIT_BATCH"
    if status in RETRYABLE_STATUSES:
        return "RETRY_WITH_BACKOFF"
    return "STOP_AND_INVESTIGATE"

def retry_delay(attempt, headers, base=0.5, cap=30.0):
    retry_after = retry_after_seconds(headers.get("Retry-After"))
    if retry_after is not None:
        # Never retry before the server-requested time.
        return retry_after + random.uniform(0.0, 0.5)
    ceiling = min(cap, base * (2 ** attempt))
    return random.uniform(0.0, ceiling)
~~~

Trong ứng dụng thực tế:

- body phải được parse để phân biệt malformed batch và partial write.
- 400/422 không được đưa vào retry loop như lỗi mạng.
- 413 cần chia batch; không gửi lại cùng kích thước.
- 429/503 cần giảm tốc độ và tôn trọng header.
- 500/502/504/timeout cần retry hữu hạn, có cảnh báo và cơ chế đối soát.
- Hết retry budget thì giữ batch trong durable queue/DLQ.

## 12. Chẩn đoán bằng curl

### 12.1. Lưu headers và body riêng

~~~bash
curl --silent --show-error \
  --dump-header response.headers \
  --output response.body \
  --write-out 'HTTP %{http_code}\n' \
  --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp
~~~

Đọc response.headers để xem Retry-After/Content-Type; đọc response.body để xem code, message hoặc rejected lines. Các file trong ví dụ chỉ là output tạm của terminal, không phải file cấu hình cần commit.

### 12.2. Kiểm tra payload và endpoint

Trước khi retry, xác minh:

1. URL đúng host/port và endpoint của phiên bản đang chạy.
2. HTTP method đúng (POST cho write).
3. db/bucket/org/rp đúng và tồn tại.
4. Authorization đúng scheme cho sản phẩm (Token v2, Bearer cho Core native).
5. Content-Type là line protocol text.
6. Timestamp precision khớp số timestamp trong payload.
7. Batch có newline đúng và không chứa dòng malformed.
8. Nếu gzip, body đã nén và có Content-Encoding: gzip.

### 12.3. Giảm batch khi nhận 413

Nếu batch 8 MB bị 413, chia đôi thành hai batch 4 MB, sau đó tiếp tục nếu vẫn vượt giới hạn. Ghi lại batch lineage để biết hai batch con bắt nguồn từ batch nào. Đừng chia batch nếu response cho biết request đã được chấp nhận một phần mà bạn chưa đối soát; khi đó cần tách phần accepted/rejected trước.

## 13. Xử lý lỗi ở lớp proxy và mạng

HTTP response không nhất thiết do InfluxDB tạo ra:

| Dấu hiệu | Có thể phát sinh ở đâu | Cách xác minh |
|---|---|---|
| 502 Bad Gateway | Reverse proxy không kết nối được upstream | Kiểm tra proxy logs, DNS, upstream health |
| 504 Gateway Timeout | Proxy hết thời gian chờ | Đối chiếu request duration và InfluxDB logs; server có thể vẫn xử lý |
| 413 HTML body | Proxy/load balancer giới hạn body trước InfluxDB | So sánh body/headers và server logs |
| 401 HTML body | API gateway auth layer | Kiểm tra gateway identity policy |
| TLS handshake error | CA, hostname, certificate, protocol | Kiểm tra TLS chain và đồng hồ máy |
| Connection reset | Client/proxy/server/network | Kết quả write chưa xác định; đối soát trước replay |

Khi có proxy, đặt timeout theo thứ tự hợp lý: client timeout nên dài hơn proxy timeout, proxy timeout nên đủ cho write latency dự kiến. Nếu client timeout trước, ứng dụng có thể retry trong khi request đầu vẫn đang chạy.

## 14. Logging, metrics và cảnh báo cho retry policy

Mỗi write attempt nên có các trường log:

| Trường | Mục đích |
|---|---|
| request_id / batch_id | Ghép các lần retry cùng một batch |
| endpoint và product_version | Xác định contract HTTP |
| database/bucket/org | Biết đích ghi |
| http_status | Phân loại lỗi |
| content_type | Chọn parser body |
| retry_after_ms | Kiểm tra client có tuân thủ server không |
| attempt | Biết batch đã retry bao nhiêu lần |
| batch_points/payload_bytes | Phân tích batch size và 413 |
| accepted_points/rejected_points | Phát hiện partial write |
| latency_ms | Theo dõi hiệu năng |
| error_class | Dashboard và alert theo nhóm lỗi |

Metrics nên theo dõi:

- influx_write_requests_total{status}.
- influx_write_retries_total{reason}.
- influx_write_rejected_points_total{reason}.
- influx_write_partial_batches_total.
- influx_write_batch_bytes.
- influx_write_latency_seconds.
- influx_retry_queue_depth.
- influx_retry_oldest_batch_age_seconds.
- influx_write_timeout_total.

Alert khi:

- 401/403 tăng đột biến: credential hoặc permission có vấn đề.
- 400/422 tăng: producer/schema/retention drift.
- 429/503 kéo dài: quota, WAL buffer hoặc server overload.
- Retry queue tăng liên tục: throughput đầu ra thấp hơn đầu vào.
- Oldest batch age vượt SLO: dữ liệu đang bị trễ ingest.
- Partial write xuất hiện: phải kiểm tra accepted/rejected ratio.

Không ghi token, password hoặc toàn bộ line protocol nhạy cảm vào logs/metrics.

## 15. Runbook quyết định hành động

~~~mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Status 2xx?"}
    B -->|Có| C["Kiểm tra body nếu là query<br/>ghi nhận success theo API"]
    B -->|Không| D["Đọc Content-Type, headers và body"]
    D --> E{"400 hoặc 422?"}
    E -->|Có| F["Parse rejected lines / partial write<br/>sửa payload và đối soát"]
    E -->|Không| G{"401 hoặc 403?"}
    G -->|Có| H["Sửa credential / permission"]
    G -->|Không| I{"404 / 405 / 415?"}
    I -->|Có| J["Sửa endpoint / resource / method / content type"]
    I -->|Không| K{"413?"}
    K -->|Có| L["Chia batch hoặc điều chỉnh encoding"]
    K -->|Không| M{"429 hoặc 503?"}
    M -->|Có| N["Tôn trọng Retry-After<br/>giảm concurrency và retry budget"]
    M -->|Không| O{"Timeout / 5xx / gateway?"}
    O -->|Có| P["Đánh dấu outcome chưa rõ<br/>đối soát và retry có giới hạn"]
    O -->|Không| Q["Dừng và điều tra"]
~~~

| Tình huống | Quyết định |
|---|---|
| 204 từ write endpoint | Hoàn tất theo contract endpoint |
| 200 từ query endpoint | Kiểm tra results[].error hoặc errors[] trước khi báo query thành công |
| 400/422 | Đọc body, sửa và xác định partial trước khi gửi lại |
| 401/403 | Dừng retry, sửa quyền |
| 404/405/415 | Sửa target/method/content type |
| 413 | Chia batch |
| 429/503 | Chờ theo Retry-After, giảm tốc độ |
| 500/502/504 | Retry hữu hạn sau khi kiểm tra logs và trạng thái request |
| Timeout không có response | Outcome chưa rõ; đối soát trước khi replay |

## 16. Bài tập thực hành

### Bài tập 1 — Phân biệt 400 và 422 trên v2 OSS

Một request /api/v2/write nhận 400 với thông báo malformed line. Một request khác nhận 422 do field type conflict và body nói có point bị reject. Hành động nào khác nhau?

**Đáp án:** Với 400 malformed trên OSS v2, toàn batch bị từ chối; sửa cú pháp rồi gửi lại. Với 422, một số point có thể đã được ghi; phải đọc rejected details và chỉ replay phần đã sửa sau khi đối soát.

### Bài tập 2 — v3 native partial write

/api/v3/write_lp trả 400 và error = "partial write of line protocol occurred". Có nên gửi lại nguyên batch?

**Đáp án:** Không. Mặc định accept_partial=true; các dòng hợp lệ có thể đã được ghi. Parse data, sửa các dòng bị reject và chỉ gửi lại phần cần thiết. Nếu muốn all-or-nothing, đặt accept_partial=false ngay từ đầu.

### Bài tập 3 — Core compatibility API

Trên InfluxDB 3 Core, client gọi /api/v2/write và thêm accept_partial=true, nhưng batch lỗi vẫn bị từ chối toàn bộ. Vì sao?

**Đáp án:** Endpoint compatibility v2 không hỗ trợ partial write; tham số này bị bỏ qua. Partial-write option thuộc native /api/v3/write_lp.

### Bài tập 4 — Cloud TSM 429

Cloud TSM trả 429 cùng Retry-After: 30. Một nhóm agent lập tức retry 1 giây sau. Sai ở đâu?

**Đáp án:** Client không tuân thủ Retry-After; cần chờ ít nhất 30 giây, thêm jitter, giảm concurrency và xem quota nào đã vượt. Nếu không có header, dùng backoff có giới hạn và xác minh loại quota.

### Bài tập 5 — InfluxDB 3 Core 3.12+

Core 3.12 trả 429 với body wal buffer is full. Có nên đổi token hoặc sửa line protocol?

**Đáp án:** Không. Đây là giới hạn WAL buffer đã được enforce ở 3.12+. Chờ flush giải phóng buffer, giảm tốc độ/concurrency và theo dõi write backlog.

### Bài tập 6 — HTTP 200 query

InfluxDB v1 /query trả 200 OK, nhưng body là {"results":[{"error":"database not found"}]}. Client có nên báo thành công?

**Đáp án:** Không. Với v1 query, kiểm tra từng results[i].error; status 200 chỉ cho biết request HTTP đã được thực thi, không chứng minh mọi statement thành công.

### Bài tập 7 — Timeout sau POST

Client timeout sau khi POST batch, không nhận status. Có nên tạo lại timestamp hiện tại và gửi lại?

**Đáp án:** Không. Request đầu có thể đã được ghi. Giữ timestamp/event identity ban đầu, đối soát theo batch/time window và replay có kiểm soát để tránh tạo point mới cho cùng event.

## 17. Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Write API và response codes](https://docs.influxdata.com/influxdb/v1/api/write/).
2. [InfluxDB 1 OSS — Query API và response body](https://docs.influxdata.com/influxdb/v1/api/query/).
3. [InfluxDB 1 OSS — Line protocol và lỗi partial write](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
4. [InfluxDB OSS v2 — Write API và Cloud/OSS khác biệt](https://docs.influxdata.com/influxdb/v2/api/write/).
5. [InfluxDB OSS v2 — Troubleshoot write responses, 400/422/503](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
6. [InfluxDB OSS v2 — Response codes tổng quát](https://docs.influxdata.com/influxdb/v2/api/response-codes/).
7. [InfluxDB Cloud TSM — Troubleshoot write errors và quota](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).
8. [InfluxDB 3 Core — Native write API và partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
9. [InfluxDB 3 Core — Write troubleshooting và status codes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
10. [InfluxDB 3 Core — Write endpoints, compatibility API và response](https://docs.influxdata.com/influxdb3/core/api/write-data/).
11. [InfluxDB 3 Core — Query API và response codes](https://docs.influxdata.com/influxdb3/core/api/query-data/).
12. [InfluxDB 3 Core — Configuration options, WAL buffer và HTTP 429 từ 3.12+](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Điểm chốt:** Mã HTTP là điểm bắt đầu để chẩn đoán, không phải toàn bộ kết luận. Hãy đọc body và headers theo đúng endpoint/version, xác định batch đã được ghi toàn bộ hay một phần, rồi mới quyết định sửa dữ liệu, chia batch, chờ Retry-After, retry có giới hạn hay dừng để điều tra. Một retry policy tốt giữ được dữ liệu, tránh tạo tải lặp và làm cho mọi lỗi có thể truy vết.
