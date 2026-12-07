# Xử lý phản hồi lỗi, ghi thành công một phần và dữ liệu bị từ chối

> **Chương:** Ghi dữ liệu. **Phạm vi:** Xử lý kết quả từ HTTP write API và khôi phục dữ liệu metrics, cảm biến, sự kiện khi InfluxDB không nhận toàn bộ batch. Lab chính dùng **InfluxDB OSS 1.8.x** với `POST /write`; phần so sánh phân biệt InfluxDB OSS 2.x, InfluxDB Cloud (TSM) và InfluxDB 3 Core. Bài tập trung vào **ý nghĩa phản hồi, điểm bị từ chối, retry, replay và đối soát**; cú pháp line protocol chi tiết và thiết kế schema được xem là kiến thức nền.

## 1. Vì sao HTTP request gửi xong chưa chắc đã ghi đủ dữ liệu?

Một collector gửi batch gồm 1.000 điểm đo CPU, nhiệt độ và trạng thái thiết bị. Server trả HTTP `400`. Có phải 1.000 điểm đều thất bại? Không nhất thiết. Trong một số phiên bản/tình huống, InfluxDB đã nhận các điểm hợp lệ nhưng từ chối một phần vì field type conflict, timestamp hoặc retention policy; response có thông tin `partial write` và số điểm bị loại. Nếu client bỏ qua response body và retry nguyên batch, dữ liệu có thể bị ghi trùng, còn những điểm sai vẫn tiếp tục thất bại.

Ngược lại, một HTTP `204 No Content` ở InfluxDB OSS đồng bộ có nghĩa batch được chấp nhận và có thể truy vấn; nhưng ở dịch vụ cloud ghi bất đồng bộ, `204` có thể chỉ là xác nhận đã kiểm tra và xếp hàng, trong khi một số điểm còn có thể bị từ chối ở bước xử lý sau.

Do đó, pipeline ingest cần biết **ba câu trả lời khác nhau**:

1. **Request có được server xử lý không?** Xác định qua HTTP status, header và body.
2. **Bao nhiêu point đã được chấp nhận và bao nhiêu bị từ chối?** Đọc thông báo partial write/rejected points và đối chiếu dữ liệu.
3. **Có thể gửi lại an toàn không?** Phân loại lỗi, sửa dữ liệu hoặc đợi dịch vụ phục hồi, sau đó replay đúng phần cần thiết.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lỗi ở cấp HTTP request, lỗi cú pháp/schema của point và kết quả ghi một phần.
- Đọc status/body của InfluxDB 1.x, 2.x và 3 Core mà không áp nhầm quy tắc giữa các endpoint.
- Nhận diện các nguyên nhân thường gặp: cú pháp, precision timestamp, type conflict, retention, quyền, tài nguyên và giới hạn payload.
- Thiết kế retry có backoff, replay phần bị từ chối, dead-letter queue (DLQ) và đối soát sau khi mất phản hồi.
- Xây lab InfluxDB 1.8.x tạo một batch có hai point hợp lệ và một point sai kiểu, sau đó kiểm tra dữ liệu thực tế.
- Theo dõi tỷ lệ ghi thành công, số điểm bị từ chối, backlog và chất lượng ingest để phát hiện mất dữ liệu sớm.

## 2. Hiểu đúng một phản hồi ghi dữ liệu

### 2.1. Một request chứa nhiều point

HTTP write API thường nhận một body chứa nhiều dòng line protocol. Một dòng biểu diễn một point; batch là tập point gửi trong cùng request. Khi server xử lý, có thể xảy ra:

| Kết quả | Ý nghĩa | Hành động của client |
|---|---|---|
| Toàn bộ hợp lệ | Mọi point trong batch được chấp nhận | Ghi nhận thành công; tiếp tục batch tiếp theo |
| Một phần hợp lệ | Có point được ghi, có point bị từ chối | Ghi nhận số đã nhận; chỉ sửa/replay phần bị từ chối |
| Toàn bộ bị từ chối | Request hoặc batch không thể ghi theo quy tắc endpoint | Sửa nguyên nhân trước khi retry |
| Không nhận được response | Client không biết server đã xử lý tới đâu | Xem trạng thái là **unknown**, đối soát trước khi gửi lại |

Không nên diễn giải một HTTP status độc lập mà bỏ qua **phiên bản server và endpoint**. Ví dụ, HTTP `400` có thể báo partial write ở một số đường ghi, nhưng trên endpoint tương thích khác của InfluxDB 3, `400` có thể có nghĩa toàn bộ batch bị từ chối.

### 2.2. Hai lớp thông tin cần ghi lại

**HTTP response** cho biết request-level result:

- Status code: `204`, `400`, `401`, `404`, `413`, `422`, `429`, `500`, `503` tùy server/edition.
- Header: ví dụ `Retry-After` nếu dịch vụ yêu cầu chờ trước khi thử lại.
- Body: thông báo lỗi, loại lỗi, dòng bị từ chối, số điểm bị drop hoặc chi tiết quyền/tài nguyên.

**Point-level result** cho biết dữ liệu nào có vấn đề:

- Line number hoặc nội dung dòng bị từ chối (nếu endpoint cung cấp).
- Measurement/table, field, kiểu dữ liệu hoặc timestamp liên quan.
- Số point bị từ chối, ví dụ `dropped=1` hoặc `1 out of 6 points rejected`.
- Lý do: parse error, type conflict, timestamp invalid, retention violation, schema limit...

Với InfluxDB 1.x, response body thường là JSON có key `error`. Với InfluxDB 2.x, body lỗi có thể có `code` và `message`; chi tiết point bị từ chối nằm trong message. InfluxDB 3 Core `/api/v3/write_lp` trả danh sách lỗi có thông tin dòng trong `data`. Không viết parser chỉ phụ thuộc vào một chuỗi thông báo cố định; giữ status, body nguyên bản (đã loại secret) và parser theo phiên bản.

### 2.3. `204` không phải lúc nào cũng có cùng mức đảm bảo

| Triển khai | Ý nghĩa `204` |
|---|---|
| InfluxDB OSS 1.x | Write thành công theo endpoint v1; response không có body |
| InfluxDB OSS 2.x | Ghi đồng bộ; toàn bộ dữ liệu request đã được ghi và có thể query |
| InfluxDB Cloud (TSM) | Request được validate và queue; xử lý bất đồng bộ, có thể phát sinh rejected points sau acknowledgement |
| InfluxDB 3 Core với `no_sync=false` (mặc định) | Acknowledge sau khi dữ liệu được flush/persist vào WAL theo cơ chế mặc định |
| InfluxDB 3 Core với `no_sync=true` | Acknowledge sớm, trước khi WAL persistence hoàn tất; độ trễ thấp hơn nhưng đảm bảo durability yếu hơn |

Vì vậy, dashboard chỉ đếm HTTP `204` chưa đủ để đánh giá mọi loại deployment. Cần biết đang dùng OSS, Cloud hay Core, endpoint nào và có bật chế độ ghi bất đồng bộ/`no_sync` không.

## 3. Phản hồi và partial write theo từng thế hệ

### 3.1. InfluxDB OSS 1.x — `POST /write`

Endpoint v1:

```http
POST /write?db=telemetry&rp=raw_7d&precision=ns
Content-Type: text/plain

cpu,host=edge-01 usage_user=18.5 1735689600000000000
cpu,host=edge-02 usage_user=21.0 1735689600000000000
```

Các status quan trọng:

| Status | Ý nghĩa trong write API v1 | Cách xử lý |
|---|---|---|
| `204` | Write thành công | Ghi nhận request và số point gửi |
| `400` | Bad request: cú pháp line protocol hoặc type conflict; một số lỗi point-level có thông báo `partial write` | Đọc body; tìm `partial write` và `dropped=N`; không suy luận toàn batch thành công/thất bại chỉ từ status |
| `401` | Không xác thực được | Kiểm tra user/password và cấu hình authentication |
| `404` | Database không tồn tại | Xác minh `db` và việc tạo database |
| `413` | Request quá lớn | Chia batch nhỏ hơn, kiểm tra giới hạn client/server/proxy |
| `500` | Internal server error; ví dụ retention policy không tồn tại | Kiểm tra log server, tên RP và trạng thái dịch vụ |

**Điểm đặc biệt của 1.x:** thông báo dạng:

```json
{
  "error": "partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type string, already exists as type float dropped=1"
}
```

cho biết có ít nhất một point bị drop vì field type conflict. Nếu batch có các point hợp lệ khác, không được giả định chúng đều bị loại. Đọc số `dropped`, sau đó **query đối soát** để xác định các point hợp lệ đã được ghi. Với lỗi parse toàn request không có thông tin partial, cũng không nên tự suy đoán trạng thái dữ liệu nếu chưa đối chiếu.

Các lỗi partial write thường gặp trong 1.x:

- `field type conflict`: field key nhận kiểu khác kiểu đã có trong shard.
- `points beyond retention policy dropped=N`: timestamp của một số point nằm ngoài thời gian RP cho phép.
- `invalid field name` hoặc `invalid tag key`: key không hợp lệ, ví dụ dùng `time` làm field/tag key.
- `max series per database exceeded` hoặc giới hạn cache/engine: một số point không thể được nhận vì vượt giới hạn.

**Lưu ý:** `dropped=N` là số point bị loại trong thông báo, không phải số request thất bại, cũng không cho biết line nào đã được ghi nếu response không liệt kê chúng. Trong trường hợp cần độ chính xác, phải kiểm tra dữ liệu đích bằng query theo timestamp/tag/measurement đã biết.

### 3.2. InfluxDB OSS 2.x — `POST /api/v2/write`

InfluxDB OSS 2.x xử lý write đồng bộ. Quy tắc response khác với 1.x:

| Status | Ý nghĩa | Kết quả batch |
|---|---|---|
| `204` | Thành công | Toàn bộ request đã được ghi và có thể query |
| `400` | Bad request, ví dụ dòng line protocol đầu tiên bị lỗi cú pháp | **Toàn bộ batch bị từ chối**, không ghi point nào |
| `401` | Token thiếu/sai hoặc không có quyền ghi bucket | Không ghi |
| `404` | Organization/bucket không tồn tại | Không ghi |
| `413` | Request quá lớn | Không ghi |
| `422` | Request hợp lệ về hình thức nhưng một phần hoặc toàn bộ point bị từ chối do lỗi ngữ nghĩa, schema conflict hoặc retention | Point hợp lệ vẫn được ghi và query; body mô tả lỗi |
| `500` | Internal server error | Kiểm tra log và trạng thái |
| `503` | Dịch vụ tạm thời không nhận write | Tôn trọng `Retry-After` nếu có; retry có giới hạn |

Điểm quan trọng là **`400` và `422` không thể hoán đổi** trong InfluxDB OSS 2.x: `400` cho malformed request và toàn batch bị loại; `422` có thể là partial write, các point không bị từ chối vẫn được ghi. Khi body `422` có `message` dạng `partial write`, đọc chi tiết nguyên nhân và số point bị từ chối trước khi replay.

Với InfluxDB Cloud (TSM), write được queue và xử lý bất đồng bộ. Một request trả `204` có thể đã được queue thành công nhưng vẫn có rejected points trong quá trình xử lý. Cloud cung cấp measurement `rejected_points` trong bucket `_monitoring` để theo dõi các point bị loại; cách giám sát này **không nên áp dụng mặc định cho mọi triển khai OSS**.

### 3.3. InfluxDB 3 Core — phân biệt endpoint native và compatibility

InfluxDB 3 Core có nhiều endpoint ghi line protocol. Quy tắc partial write phụ thuộc **endpoint**:

| Endpoint | Hành vi khi một dòng lỗi |
|---|---|
| `POST /api/v3/write_lp` | Mặc định `accept_partial=true`: ghi các dòng hợp lệ, trả `400` và danh sách dòng bị từ chối. Đặt `accept_partial=false`: từ chối toàn batch |
| `POST /api/v2/write` (compatibility) | All-or-nothing: nếu một dòng lỗi, toàn batch bị từ chối với `400`; `accept_partial` bị bỏ qua |
| `POST /write` (v1 compatibility) | All-or-nothing theo tài liệu Core hiện hành; nếu có dòng sai, toàn batch bị từ chối với `400` |

Với `/api/v3/write_lp`, body có thể chứa:

```json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "home,room=Sunroom temp=\"hi\" 1735549200",
      "line_number": 2,
      "error_message": "invalid column type for column 'temp', expected float, got string"
    }
  ]
}
```

`accept_partial=true` là mặc định của endpoint native; những dòng hợp lệ được ghi. `accept_partial=false` bảo đảm nếu có dòng lỗi thì **không point nào trong batch được ghi**. Lựa chọn này hữu ích khi batch là một đơn vị nghiệp vụ không được phép cập nhật một phần, nhưng sẽ làm tăng lượng dữ liệu phải replay nếu chỉ một point lỗi.

InfluxDB 3 Core còn có thể trả `422 Unprocessable Entity` khi write vượt giới hạn schema (số database, table, column, tag column hoặc field); một partial write chạm giới hạn này cũng có thể trả `422`. Đừng phân loại `422` của 3 Core như `422` của OSS 2.x mà không xem body và endpoint.

**`no_sync` là quyết định durability:** `no_sync=true` có thể trả response sớm trước khi WAL được đồng bộ hoàn tất. Không dùng chỉ để giảm latency khi dữ liệu là sự kiện không thể tái tạo, giao dịch, audit hoặc telemetry cần bảo toàn nghiêm ngặt.

## 4. Phân loại nguyên nhân dữ liệu bị từ chối

### 4.1. Lỗi dữ liệu: cần sửa trước khi replay

| Nhóm lỗi | Ví dụ | Dấu hiệu | Hướng sửa |
|---|---|---|---|
| Line protocol parse | Thiếu field, dấu phân cách sai, ký tự escape lỗi | `unable to parse`, malformed line | Sửa encoder/serializer; kiểm tra dòng gốc |
| Timestamp/precision | Gửi Unix seconds nhưng API hiểu ns; timestamp ngoài miền hợp lệ | `bad timestamp`, time outside range, dữ liệu nằm gần 1970 | Đồng bộ precision, timezone và clock; replay với timestamp đúng |
| Field type/schema | Field float bị ghi string; tag/field conflict | `field type conflict`, schema conflict | Chuẩn hóa producer; nếu đổi schema có chủ đích, migration có kế hoạch |
| Retention | Point quá cũ so với RP/bucket | `points beyond retention policy dropped=N` | Chọn RP/bucket đúng; xem lại cửa sổ backfill và retention |
| Schema/cardinality limit | Tag có quá nhiều giá trị, vượt số series/cột cho phép | `max series...`, schema limit | Sửa mô hình tag/field; giảm cardinality hoặc nâng giới hạn có kiểm soát |
| Batch quá lớn | Body vượt giới hạn proxy/server | `413` hoặc client/proxy đóng kết nối | Giảm số point/byte mỗi batch; nén nếu endpoint hỗ trợ |

Các lỗi dữ liệu thường **không tự hết khi retry**. Gửi lại cùng một dòng sai kiểu 100 lần chỉ làm tăng log, queue và tải hệ thống. Phải sửa dữ liệu hoặc route vào DLQ để xử lý.

### 4.2. Lỗi quyền và tài nguyên: không sửa bằng cách đổi line protocol

| Nhóm lỗi | Dấu hiệu thường gặp | Hành động |
|---|---|---|
| Authentication | `401`, missing/invalid token | Xác minh credential, thời hạn token, header; rotate secret nếu lộ |
| Authorization | `403` hoặc lỗi quyền trong body | Kiểm tra quyền write trên đúng database/bucket |
| Resource not found | `404` | Kiểm tra tên database, bucket, organization, RP hoặc endpoint |
| Rate/quota | `429` trong dịch vụ có rate limit | Tôn trọng `Retry-After`, giảm concurrency/rate, kiểm tra quota |
| Service unavailable | `503`, có thể có `Retry-After` | Backoff, health-check, giữ dữ liệu trong buffer bền vững |
| Internal error | `500` | Kiểm tra server logs, dung lượng đĩa, WAL, shard/engine và sự cố hạ tầng |
| Network timeout/reset | Không có HTTP status hoặc client timeout | Kết quả **không xác định**; đối soát trước khi replay |

Một lỗi `401` không nên được retry liên tục bằng cùng token. Một lỗi `404` không được giải quyết bằng backoff nếu database/bucket thực sự chưa tồn tại. Một lỗi `503` là tình huống tạm thời có thể retry, nhưng phải giữ giới hạn và không tạo retry storm.

### 4.3. Phân biệt rejected, dropped, missing và duplicate

- **Rejected point:** server nhận request nhưng từ chối point theo một quy tắc xác định; response có thể mô tả line/reason.
- **Dropped point:** server loại point và thường có số lượng `dropped=N` trong thông báo; cần biết điểm bị drop do retention, schema hay giới hạn khác.
- **Missing point:** truy vấn không thấy dữ liệu. Có thể do chưa ingest, bị từ chối, sai DB/RP/bucket, sai timestamp/precision hoặc truy vấn sai thời gian; không đồng nghĩa chắc chắn đã có rejected response.
- **Duplicate point:** cùng measurement, tag set và timestamp được ghi lại. InfluxDB có thể hợp nhất field set và ghi đè field trùng key; vì vậy retry có thể không tạo thêm một point mới, nhưng payload khác có thể thay đổi giá trị cũ.

Không dùng từ “drop” như từ đồng nghĩa cho mọi trường hợp không nhìn thấy dữ liệu. Hãy lưu lại nguyên nhân từ server và kết quả đối soát.

## 5. Quy trình xử lý một batch bị lỗi

```mermaid
flowchart TD
    A["Gửi batch và chờ response"] --> B{"Có HTTP response?"}
    B -->|Không| C["Đánh dấu UNKNOWN<br/>giữ batch và đối soát"]
    C --> D{"Xác định point đã ghi?"}
    D -->|Có| E["Chỉ replay phần thiếu"]
    D -->|Chưa rõ| F["Query/điều tra theo key và timestamp<br/>không retry mù"]
    B -->|Có| G{"Status và body"}
    G -->|204| H["Ghi nhận thành công theo semantics phiên bản"]
    G -->|Partial / rejected| I["Tách accepted và rejected"]
    I --> J["Ghi nhận accepted"]
    J --> K["Sửa rejected, DLQ nếu chưa sửa được"]
    K --> L["Replay point đã sửa"]
    G -->|Auth / resource| M["Sửa credential hoặc resource"]
    G -->|429 / 503 / tạm thời| N["Backoff và retry có giới hạn"]
    G -->|Payload / schema| O["Sửa producer hoặc batch"]
```

### Bước 1 — Lưu request context trước khi gửi

Mỗi batch nên có một record ở tầng collector/ingest gateway:

| Trường | Mục đích |
|---|---|
| `batch_id` | Định danh batch ở tầng ứng dụng |
| `source_id` | Collector, gateway hoặc thiết bị gửi |
| `database/bucket` và `measurement set` | Xác định đích ghi |
| `server_version`, `endpoint` | Chọn parser/semantics đúng |
| `first_timestamp` / `last_timestamp` | Phạm vi thời gian dữ liệu |
| `point_count`, `payload_bytes` | Đối chiếu số lượng và dung lượng |
| `attempt`, `sent_at` | Theo dõi retry và latency |
| `payload_hash` | Kiểm tra tính toàn vẹn mà không cần ghi lặp payload nhạy cảm |

Nếu cần replay, phải có bản payload gốc hoặc dữ liệu chuẩn hóa tương đương trong queue/DLQ bền vững. Đừng chỉ lưu thông báo lỗi mà xóa mất point nguồn.

### Bước 2 — Đọc status, header và body

Dùng HTTP client có thể giữ response body khi status khác 2xx. Với `curl`:

```bash
curl -sS -i -XPOST \
  'http://localhost:8086/write?db=telemetry&rp=raw_7d&precision=ns' \
  --data-binary @batch.lp
```

`-i` hiển thị status và header; `--data-binary` giữ nguyên body batch. Trong ứng dụng, không chỉ kiểm tra exception hoặc cờ `success`; cần đọc response body theo đúng kiểu endpoint. Không in token, password hoặc payload chứa dữ liệu nhạy cảm vào log chung.

### Bước 3 — Phân loại lỗi và chia tập dữ liệu

Với response partial có line number hoặc rejected list, ánh xạ dòng đó về record nguồn và phân chia:

- `accepted`: đã được server chấp nhận; không cần gửi lại nếu đã đối soát.
- `rejected_permanent`: sai cú pháp, schema, precision hoặc retention; sửa dữ liệu hoặc cách ly.
- `retryable`: server tạm unavailable, rate limited, lỗi mạng có thể phục hồi.
- `unknown`: không có response, client mất kết nối hoặc timeout sau khi gửi; cần đối soát.

Nếu server chỉ trả số `dropped=N` mà không liệt kê từng dòng, dùng batch nhỏ hơn hoặc chia đôi batch để tìm nhóm point lỗi. Có thể thực hiện **binary split**: gửi nửa đầu/nửa sau theo từng lượt, tiếp tục chia nhóm có lỗi cho tới khi cô lập được point/đoạn lỗi. Chỉ áp dụng với lỗi dữ liệu có thể tái hiện; không dùng cách này để vượt quota hoặc retry một server đang quá tải.

### Bước 4 — Sửa nguyên nhân, không chỉ sửa response

Ví dụ:

- `temperature_c` vốn float nhưng producer gửi string: sửa chuyển đổi ở nguồn.
- Timestamp là giây nhưng request khai báo ns: sửa `precision`, không cộng/trừ timestamp bằng phỏng đoán.
- Point nằm ngoài retention: quyết định có backfill vào RP/bucket khác hay chấp nhận bỏ theo policy; không kéo dài retention production chỉ để che lỗi.
- Token thiếu quyền: cấp đúng quyền write hoặc sửa đích; không chuyển sang admin token dùng tạm.
- Payload quá lớn: chia batch và kiểm soát concurrency; không bỏ qua giới hạn proxy.

### Bước 5 — Replay và xác minh

Gửi lại **chỉ các point đã sửa hoặc point chưa được ghi**. Khi có thể, dùng timestamp và tag set ổn định để replay có tính idempotent. Sau đó query readback theo khoảng thời gian, measurement, tag và field cần thiết; so sánh số điểm và giá trị với record nguồn. Đánh dấu batch hoàn thành chỉ khi:

1. Mọi point đã được xác nhận ghi thành công; hoặc
2. Point bị từ chối đã được ghi bền vững vào DLQ theo policy và có owner xử lý; hoặc
3. Point được loại bỏ có chủ đích, kèm lý do và audit record.

## 6. Lab InfluxDB OSS 1.8.x: batch có hai point hợp lệ, một point bị drop

**Điều kiện:** InfluxDB OSS 1.8.x đang chạy ở `http://localhost:8086`; có CLI `influx`, `curl` và shell Bash. Chỉ thực hiện trong **database lab** riêng, không chạy trên production. Bài dùng timestamp lịch sử năm 2025 và retention policy vô hạn để dữ liệu không bị xóa khi người học chạy ở thời điểm khác.

### 6.1. Tạo database và RP

Từ shell:

```bash
influx -precision rfc3339
```

Trong InfluxDB CLI:

```sql
CREATE DATABASE "write_feedback_lab"
USE "write_feedback_lab"
CREATE RETENTION POLICY "lab_infinite" ON "write_feedback_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "write_feedback_lab"
```

Xác nhận `lab_infinite` là RP mặc định và có duration vô hạn. Các lệnh này dành cho InfluxDB 1.x; không dùng `CREATE RETENTION POLICY` trong lab 2.x/3.x.

### 6.2. Tạo schema nền có field float

Trong CLI:

```sql
INSERT sensor,device=baseline temperature_c=28.0 1735689600000000000
SHOW FIELD KEYS FROM "sensor"
```

Kỳ vọng `temperature_c : float`. Point nền đảm bảo schema của measurement `sensor` đã có field `temperature_c` kiểu float trong shard chứa timestamp 2025-01-01.

### 6.3. Gửi batch có một point sai kiểu

Trong shell Bash, tạo file `batch.lp`:

```bash
cat > batch.lp <<'EOF'
sensor,device=d-01 temperature_c=29.0 1735689600000000000
sensor,device=d-02 temperature_c="too-hot" 1735689660000000000
sensor,device=d-03 temperature_c=30.0 1735689720000000000
EOF
```

Gửi cả ba point trong một request:

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=write_feedback_lab&rp=lab_infinite&precision=ns' \
  --data-binary @batch.lp
```

**Kết quả dự kiến trên InfluxDB 1.8.x:** HTTP `400` và body có dạng `partial write: field type conflict ... dropped=1`. Point `d-02` bị từ chối vì `temperature_c` là string, trong khi field đã được xác định là float. Hai point `d-01` và `d-03` hợp lệ có thể đã được ghi.

Đừng kết luận chỉ dựa vào status `400`. Body `partial write` và `dropped=1` là tín hiệu point-level. Kiểm tra dữ liệu thực:

```sql
SELECT "temperature_c"
  FROM "lab_infinite"."sensor"
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-01T00:04:00Z'
  ORDER BY time ASC
```

Kỳ vọng có baseline, `d-01` và `d-03`; không có `d-02`. Nếu kết quả khác, hãy đọc nguyên response và log của server, kiểm tra đúng database/RP/timestamp rồi mới tiếp tục.

### 6.4. Sửa và replay đúng point bị từ chối

Sửa string thành float và chỉ gửi lại point `d-02`:

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=write_feedback_lab&rp=lab_infinite&precision=ns' \
  --data-binary 'sensor,device=d-02 temperature_c=29.5 1735689660000000000'
```

Kỳ vọng HTTP `204 No Content`. Truy vấn lại:

```sql
SELECT "temperature_c"
  FROM "lab_infinite"."sensor"
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-01T00:04:00Z'
  ORDER BY time ASC
```

Lúc này phải thấy đủ bốn thiết bị/điểm: baseline, `d-01`, `d-02`, `d-03`. Lab minh họa vì sao **không retry cả batch khi đã biết hai point khác được nhận**; chỉ replay point đã sửa giúp giảm nguy cơ ghi lại dữ liệu và dễ đối soát.

### 6.5. Thử tình huống sai timestamp/retention ở mức khái niệm

Nếu một request dùng timestamp Unix seconds nhưng bỏ `precision=s`, InfluxDB 1.x mặc định hiểu nanoseconds. Point có thể nằm gần năm 1970 và bị loại do retention policy hữu hạn. Nếu body báo `points beyond retention policy dropped=N`, hãy xác minh:

- Precision được gửi ở query parameter `precision`.
- Timestamp là event time hay ingest time.
- `db` và `rp` đang ghi có đúng không.
- RP hiện hành và shard group có giữ khoảng thời gian cần backfill không.

Không sửa bằng cách đổi retention của production trước khi biết timestamp thực tế; dữ liệu gửi sai precision có thể tạo ra lượng điểm lịch sử bất thường hoặc gây tải lớn khi replay.

## 7. Retry, idempotency và thứ tự ghi

### 7.1. Ma trận quyết định retry

| Tình huống | Retry ngay? | Hành động khuyến nghị |
|---|---|---|
| `204` và semantics đồng bộ | Không | Đánh dấu batch thành công; vẫn có thể đối soát định kỳ |
| `400` lỗi cú pháp/type ở v1 hoặc v2 | Không retry nguyên payload | Sửa line/schema; tách và replay point bị từ chối |
| `422` partial ở OSS 2.x | Không retry nguyên batch | Đọc body; replay point bị từ chối sau khi sửa |
| `400` partial ở v3 `/api/v3/write_lp` | Không retry nguyên batch | Dùng `data[].line_number`/`error_message`; sửa và gửi rejected lines |
| `400` ở v3 `/api/v2/write` hoặc `/write` compatibility | Không | Toàn batch bị từ chối; sửa batch rồi gửi lại |
| `401` / `403` | Không | Sửa authentication/authorization |
| `404` | Không | Xác minh resource/đích ghi |
| `413` | Không gửi lại cùng kích thước | Chia nhỏ payload |
| `429` / `503` kèm `Retry-After` | Có, sau thời gian chờ | Tôn trọng header; giới hạn concurrency và retry |
| `500` | Có điều kiện | Backoff có giới hạn; theo dõi log và trạng thái server |
| Timeout / mất kết nối không có response | Chưa được phép retry mù | Đánh dấu `unknown`; query đối soát hoặc replay theo idempotency key |

### 7.2. Exponential backoff và giới hạn retry

Khi lỗi có thể phục hồi, dùng exponential backoff có jitter để nhiều collector không đồng loạt retry:

```text
delay_n = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Ví dụ policy minh họa: `base_delay=1s`, `max_delay=60s`, thêm jitter ngẫu nhiên; số lần thử và tổng thời gian retry phải phù hợp SLA của dữ liệu. Nếu response có `Retry-After`, ưu tiên thời gian server yêu cầu. Sau ngưỡng retry, chuyển batch sang queue/DLQ bền vững và phát cảnh báo, thay vì bỏ âm thầm.

Không retry song song vô hạn cùng một batch; điều đó có thể làm tăng tải, đảo thứ tự thời gian và gây duplicate/overwrite. Với InfluxDB OSS đồng bộ, đợi response của request trước khi gửi request tiếp theo nếu thứ tự ingest quan trọng.

### 7.3. Idempotency và duplicate point

InfluxDB định danh point bằng **measurement + tag set + timestamp**. Ghi lại cùng point thường hợp nhất field set; field trùng key có giá trị mới ghi đè giá trị cũ. Hệ quả:

- Retry một metric với timestamp, tags và field values giống hệt thường không tạo thêm một point logic mới.
- Nếu timestamp được server tự sinh (không truyền timestamp), lần retry có thể tạo point mới vì thời gian khác.
- Nếu cùng timestamp/tag set nhưng payload sửa khác, retry có thể ghi đè field cũ hoặc hợp nhất field khác.
- Event có timestamp bị làm tròn đến giây/millisecond có thể trùng identity với event khác; thêm `event_id` làm field **không** thay đổi identity của point.

Thiết kế retry an toàn:

1. Tạo timestamp ổn định từ nguồn khi dữ liệu cần replay chính xác; lưu lại timestamp/precision ban đầu.
2. Lưu `batch_id` và source offset/event ID ở hệ thống ingest/queue, không phụ thuộc riêng vào InfluxDB để theo dõi trạng thái giao nhận.
3. Khi timeout, query theo measurement, tags, time range và field đã biết để xem point có thể đã được ghi không.
4. Với event cần bảo đảm không mất/không nhân đôi, giữ một event ledger/queue có idempotency và đối soát; InfluxDB là kho time-series phục vụ truy vấn, không tự cung cấp giao dịch exactly-once cho cả pipeline.

### 7.4. Thứ tự ghi và dữ liệu đến muộn

Nếu gửi request mới trước khi nhận response request cũ, thứ tự xử lý/ack có thể khó suy luận trong pipeline. Với event có thứ tự quan trọng, đợi acknowledgement trước khi commit offset hoặc gửi batch tiếp theo cùng partition. Dữ liệu đến muộn vẫn có thể ghi nếu timestamp còn nằm trong retention và schema hợp lệ; nhưng query/cảnh báo thời gian thực có thể đã chạy qua cửa sổ đó. Vì vậy cần phân biệt **event time**, **ingest time** và **processing time**.

## 8. Dead-letter queue và replay dữ liệu bị từ chối

### 8.1. Khi nào dùng DLQ?

DLQ là nơi lưu bền vững các record/batch chưa thể ghi sau khi đã phân loại. Dùng khi:

- Lỗi dữ liệu cần producer hoặc người vận hành sửa.
- Một batch có point lỗi nhưng phần còn lại đã được chấp nhận.
- Dịch vụ không phục hồi trong ngưỡng retry.
- Không thể phân tích response để xác định point nào được ghi; cần giữ bản gốc cho đối soát.

Một record DLQ nên chứa:

| Trường | Nội dung |
|---|---|
| `source_event_id` / `batch_id` | ID nguồn và batch |
| `payload` hoặc payload đã mã hóa | Dữ liệu gốc cần replay |
| `endpoint`, `server_version` | Đích và semantics |
| `database/bucket`, `rp` nếu áp dụng | Nơi định ghi |
| `http_status`, `response_body` đã redact | Bằng chứng lỗi |
| `line_number` / `point_key` | Vị trí point bị từ chối nếu biết |
| `first_seen`, `last_attempt`, `attempt_count` | Vòng đời retry |
| `reason_code`, `owner`, `resolution` | Nguyên nhân, người xử lý và kết quả |

Không lưu API token, password, private key hoặc dữ liệu cá nhân thô trong DLQ nếu không cần thiết. Mã hóa dữ liệu lưu, giới hạn người đọc, đặt retention cho DLQ và có audit khi export/replay.

### 8.2. Trạng thái pipeline

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> InFlight: send batch
    InFlight --> Accepted: all points accepted
    InFlight --> Partial: some points rejected
    InFlight --> RetryWait: transient error
    InFlight --> Unknown: no response
    Partial --> Repaired: fix invalid points
    Partial --> DeadLetter: cannot repair yet
    RetryWait --> Pending: backoff elapsed
    Unknown --> Reconciled: query/ledger confirms result
    Unknown --> Pending: safe replay confirmed
    Repaired --> Pending: replay rejected subset
    DeadLetter --> Repaired: operator/producer fixes
    Accepted --> [*]
    Reconciled --> [*]
```

**Commit offset:** Với Kafka hoặc message broker, chỉ commit/ack offset khi dữ liệu đã được chấp nhận theo semantics endpoint hoặc record lỗi đã được lưu bền vững vào DLQ. Nếu commit ngay khi gửi HTTP request, một timeout hoặc partial write có thể làm mất dữ liệu trước khi consumer kịp đối soát.

### 8.3. Replay không được làm hỏng dữ liệu đã đúng

Quy trình replay:

1. Đọc một nhóm record DLQ theo reason/tenant/measurement.
2. Kiểm tra phiên bản schema và quy tắc chuyển đổi đang áp dụng.
3. Tạo payload mới, giữ source event ID và timestamp cần thiết.
4. Gửi batch nhỏ; giữ response body; xác minh số accepted/rejected.
5. Query readback và đối chiếu; chỉ đánh dấu DLQ record đã xử lý khi xác minh đạt.
6. Nếu vẫn lỗi, cập nhật reason/attempt và quay lại DLQ, không tạo vòng lặp replay liên tục.

Đối với backfill lịch sử, chia theo time range/measurement và giữ giới hạn tải; đừng phát lại toàn bộ tháng dữ liệu trong một request. Nếu RP đã xóa dữ liệu raw hoặc timestamp đã ngoài retention, cần quyết định nghiệp vụ về lưu trữ/backfill trước khi gửi lại.

## 9. Giám sát chất lượng ghi và phát hiện mất dữ liệu

### 9.1. Metrics cần theo dõi

| Chỉ số | Cách hiểu | Dấu hiệu cần điều tra |
|---|---|---|
| `write_requests_total` theo status | Số request 2xx/4xx/5xx | Tăng 400/422/401/503 bất thường |
| `points_sent_total` | Tổng point client đã gửi | So với accepted/rejected |
| `points_accepted_total` | Point được xác nhận hoặc đối soát là đã ghi | Thấp hơn lượng gửi |
| `points_rejected_total` theo reason | Điểm bị từ chối theo cú pháp/schema/retention | Một reason tăng đột ngột |
| `write_latency` | Thời gian server phản hồi | p95/p99 tăng, timeout |
| `retry_attempts_total` | Số lần retry | Retry storm hoặc batch mắc kẹt |
| `dlq_depth` và `oldest_dlq_age` | Backlog và tuổi record lỗi | DLQ tăng liên tục, không có owner xử lý |
| `ingest_lag` | Chênh lệch event time và ingest time | Dữ liệu đến muộn |
| `queue_lag` / buffer usage | Khả năng collector/gateway theo kịp nguồn | Buffer đầy, nguy cơ drop tại client |
| `readback_gap` | Chênh lệch giữa nguồn và dữ liệu query được | HTTP success nhưng thiếu dữ liệu |

Đếm request thành công không thay thế đếm point thành công: một request có thể chứa hàng nghìn point, hoặc một phần point bị từ chối.

### 9.2. Theo dõi rejected points theo triển khai

- **InfluxDB 1.x:** thu thập error body/log server; các message `partial write` và `dropped=N` giúp phân loại lỗi. Có thể kết hợp metrics của collector và query đối soát.
- **InfluxDB OSS 2.x:** xử lý đồng bộ, đọc `422`/`message` và ghi nhận rejected points ở tầng client/ingest gateway.
- **InfluxDB Cloud (TSM):** do write bất đồng bộ, ngoài response cần theo dõi measurement `rejected_points` trong `_monitoring` theo tài liệu Cloud.
- **InfluxDB 3 Core:** với `/api/v3/write_lp`, lưu `data[].line_number` và `error_message`; nếu endpoint compatibility thì áp dụng semantics all-or-nothing.

Không gộp tất cả lỗi thành một counter `write_error_total` duy nhất. Ít nhất cần phân loại theo status, reason, endpoint, database/bucket và producer version để người trực vận hành tìm ra nơi cần sửa.

### 9.3. Cảnh báo theo ý nghĩa dữ liệu

- Metrics CPU/temperature bị từ chối có thể tạo khoảng trống dashboard; cảnh báo nếu không có mẫu mới trong khoảng kỳ vọng.
- Counter request bị mất mẫu làm tốc độ/delta sai; kiểm tra ingest lag và số sample trước khi báo throughput.
- Event cảnh báo hoặc sự kiện audit bị từ chối cần DLQ và xử lý ưu tiên; không bỏ chỉ vì dashboard tổng hợp vẫn có dữ liệu.
- Nếu server trả `204` nhưng readback gap kéo dài ở dịch vụ Cloud bất đồng bộ, kiểm tra rejected points/monitoring và queue state thay vì retry vô hạn.

## 10. Checklist runbook cho người trực vận hành

Khi phát hiện mất dữ liệu hoặc write error:

1. Xác định **server version, edition, endpoint** và database/RP/bucket đích.
2. Lưu HTTP status, header và body; redact credentials/secret trước khi đưa vào log hoặc ticket.
3. Tìm `partial write`, `dropped=N`, `line_number`, `message` hoặc `Retry-After`.
4. Xác định lỗi ở cấp request hay point; phân chia accepted, rejected, retryable và unknown.
5. Kiểm tra cú pháp, field type/schema, timestamp precision, retention, resource, quyền và payload size.
6. Dừng retry liên tục với lỗi dữ liệu cố định; đưa record chưa sửa vào DLQ.
7. Với timeout/mất response, đối soát trước khi replay; dùng timestamp/point key ổn định.
8. Replay phần bị từ chối hoặc chưa ghi; theo dõi accepted/rejected count.
9. Query readback đúng measurement, tags, time range, DB/RP/bucket; so sánh với nguồn.
10. Cập nhật incident với số point mất/khôi phục, nguyên nhân gốc, thay đổi producer và biện pháp ngăn tái diễn.

## 11. Bài tập củng cố

### Bài 1 — Đọc thông báo partial write 1.x

Một InfluxDB OSS 1.8.x trả:

```json
{
  "error": "partial write: field type conflict: input field \"temperature_c\" on measurement \"sensor\" is type string, already exists as type float dropped=2"
}
```

Batch có 100 point. Hãy giải thích điều gì đã biết, điều gì chưa biết và bước tiếp theo.

**Đáp án:** Đã biết có ít nhất 2 point bị drop do field type conflict; không được kết luận cả 100 point thất bại. Response không nêu chính xác hai point nào đã ghi hay bị drop, vì vậy cần query đối soát theo timestamp/tag hoặc chia batch/replay có kiểm soát. Sửa producer để field `temperature_c` giữ kiểu float, sau đó chỉ gửi lại point bị từ chối.

### Bài 2 — Phân biệt InfluxDB 2.x `400` và `422`

Một request `/api/v2/write` có một dòng malformed và một request khác có field type conflict. Trong OSS 2.x, status nào thường tương ứng? Có thể retry nguyên batch ngay không?

**Đáp án:** Malformed request trả `400` và toàn batch bị từ chối. Lỗi ngữ nghĩa/schema có thể trả `422`; point hợp lệ vẫn được ghi, point bị từ chối được mô tả trong body. Không retry nguyên batch mù quáng; đọc response, sửa và replay phần bị từ chối.

### Bài 3 — Endpoint InfluxDB 3 Core

Một batch có ba dòng, dòng thứ hai sai schema. So sánh `/api/v3/write_lp?accept_partial=true`, `accept_partial=false` và `/api/v2/write`.

**Đáp án:** `write_lp` với `true` (mặc định) ghi dòng hợp lệ và trả `400` cùng danh sách lỗi; với `false` từ chối toàn batch. Endpoint compatibility `/api/v2/write` không hỗ trợ partial write, trả `400` và không ghi dòng nào nếu một dòng lỗi.

### Bài 4 — Mất response sau khi gửi

Client gửi batch, chờ 10 giây thì timeout. Không có status hay body. Hãy nêu hai việc cần làm trước khi retry.

**Đáp án:** Đánh dấu batch là `unknown`, giữ payload và batch ID; kiểm tra server/network logs và query readback theo measurement/tag/timestamp để xác định point có thể đã ghi. Chỉ replay phần thiếu khi đã đối soát hoặc có cơ chế idempotency đủ tin cậy.

### Bài 5 — Thiết kế retry cho ba loại lỗi

Chọn hành động cho: (a) `401 Unauthorized`; (b) `503 Service Unavailable` kèm `Retry-After: 10`; (c) `partial write: points beyond retention policy dropped=5`.

**Đáp án:** (a) dừng retry, sửa token/quyền; (b) chờ ít nhất 10 giây, retry có giới hạn/backoff và giữ buffer; (c) không retry nguyên batch, kiểm tra RP/timestamp và quyết định sửa đích hoặc cách ly 5 point bị drop.

### Bài 6 — Idempotency khi replay event

Một event được gửi hai lần với cùng measurement/tag set nhưng client không gửi timestamp. Vì sao có thể tạo hai point? Nếu gửi timestamp cố định thì điều gì thay đổi?

**Đáp án:** Không có timestamp, server gán thời điểm nhận cho mỗi lần ghi; hai lần gửi có thể tạo hai point ở hai timestamp khác nhau. Với timestamp cố định và cùng measurement/tag set, lần ghi trùng có thể hợp nhất field set/ghi đè field trùng key. Đây là hành vi giúp retry ổn định hơn nhưng không phải giao dịch exactly-once; pipeline vẫn cần event ID/ledger và đối soát.

## 12. Ghi nhớ và tài liệu tham khảo

- **Không suy luận partial write chỉ từ HTTP status.** Luôn đọc body và đối chiếu endpoint/phiên bản.
- InfluxDB 1.x có các lỗi `partial write` và `dropped=N` trong response; HTTP `400` có thể đi cùng point-level drop.
- InfluxDB OSS 2.x: `204` là toàn bộ batch thành công; `400` malformed request từ chối toàn batch; `422` có thể từ chối một phần theo lỗi ngữ nghĩa.
- InfluxDB 3 Core: native `/api/v3/write_lp` mặc định chấp nhận partial; compatibility `/api/v2/write` và `/write` là all-or-nothing.
- **Retry dữ liệu lỗi không làm nó đúng.** Phân loại permanent/transient/unknown, sửa schema hoặc precision, dùng backoff và DLQ.
- **Không retry mù khi timeout.** Đối soát trước; giữ timestamp/identity ổn định để giảm duplicate và ghi đè ngoài ý muốn.
- Theo dõi **point-level accepted/rejected**, ingest lag, retry, DLQ và readback gap; không chỉ đếm HTTP request thành công.

Tài liệu chính thức:

1. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — status của `POST /write`, `db`, `rp`, precision và giới hạn request.
2. [InfluxDB OSS 1.x — Error messages](https://docs.influxdata.com/influxdb/v1/troubleshooting/errors/) — lỗi parse, type conflict, retention và `partial write`.
3. [InfluxDB OSS 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — gửi line protocol qua API và ví dụ `curl`.
4. [InfluxDB OSS 2.x — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — `204`, `400`, `422`, rejected points và `Retry-After`.
5. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — endpoint `/api/v2/write` và response.
6. [InfluxDB Cloud (TSM) — Troubleshoot writes](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/) — asynchronous writes, rejected points và measurement `rejected_points`.
7. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — precision, `accept_partial`, `no_sync` và response theo endpoint.
8. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — accepted/rejected lines và lựa chọn partial write.
9. [InfluxDB 3 Core — Troubleshoot writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — status, rejected lines, schema và giới hạn ingest.
