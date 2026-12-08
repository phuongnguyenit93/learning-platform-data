# Xem, xuất hoặc nạp dữ liệu JSON để phục vụ điều tra có thể tái hiện

## Mục tiêu và bối cảnh

Khi điều tra một trace bất thường, việc chỉ gửi ảnh chụp màn hình Jaeger thường chưa đủ. Người khác cần mở lại đúng dữ liệu, kiểm tra span, attributes, events, links và timestamp, hoặc nạp một bản trace mẫu vào môi trường thử nghiệm để tái hiện cách phân tích. JSON giúp lưu và trao đổi dữ liệu có cấu trúc, đồng thời hỗ trợ tự động hóa truy xuất bằng API.

Jaeger v2 cung cấp giao diện truy vấn và Query API v3. Query API v3 trả dữ liệu trace theo định dạng OTLP JSON; Jaeger cũng nhận trace qua OTLP/HTTP. Điều này tạo ra một đường làm việc thuận tiện: truy vấn trace theo ID, lưu response JSON làm bằng chứng điều tra, rồi gửi dữ liệu OTLP JSON hợp lệ đến một Jaeger hoặc Collector thử nghiệm để kiểm tra lại.

Tuy nhiên, không phải mọi JSON có tên “trace” đều cùng định dạng. JSON tải từ một UI, response của Query API v3, Jaeger model JSON cũ và OTLP Export request có thể có cấu trúc khác nhau. Trước khi nạp dữ liệu, cần xác định schema và endpoint nhận. Bài học này hướng dẫn cách xem, xuất, xác minh, nạp và quản lý bản JSON sao cho cuộc điều tra có thể tái hiện mà không làm lẫn dữ liệu thử nghiệm với dữ liệu production.

## Những dạng JSON cần phân biệt

| Dạng dữ liệu | Nguồn | Mục đích | Có thể gửi thẳng đến OTLP receiver? |
|---|---|---|---|
| OTLP JSON trace data | Jaeger Query API v3 hoặc công cụ xuất OTLP | Lưu trữ và trao đổi trace theo cấu trúc OpenTelemetry | Có thể dùng làm OTLP/HTTP Export request nếu payload đúng schema `ExportTraceServiceRequest`. |
| OTLP JSON Export request | SDK, Collector hoặc công cụ tạo dữ liệu OTLP | Gửi trace đến receiver qua HTTP | Có, dùng `POST /v1/traces` với Content-Type phù hợp. |
| Jaeger model JSON cũ | API hoặc công cụ thuộc hệ Jaeger phiên bản cũ | Biểu diễn trace theo model Jaeger | Không mặc định; cần chuyển đổi sang OTLP nếu receiver chỉ nhận OTLP. |
| JSON log chứa trace ID | Hệ thống log của ứng dụng | Tương quan log với trace | Không; đây là log record, không phải payload trace. |
| JSON tùy biến của công cụ điều tra | Script hoặc hệ thống nội bộ | Báo cáo, snapshot hoặc metadata | Không; cần chuyển đổi sang schema OTLP trước khi ingest. |

**Nguyên tắc:** kiểm tra payload trước khi nạp. Endpoint OTLP/HTTP nhận OTLP Export request; nó không phải endpoint upload cho mọi file JSON có chứa trace ID hoặc span.

## Xem trace trong Jaeger UI

Khi đã có trace ID, mở Jaeger UI và tìm trực tiếp theo định danh. Trong môi trường local, URL mặc định thường là `http://localhost:16686`.

Khi xem một trace, nên kiểm tra các phần sau:

- **Trace ID:** định danh toàn bộ trace; lưu lại để có thể mở lại.
- **Service và operation:** xác định các dịch vụ cùng tham gia và thao tác của từng span.
- **Timeline và duration:** xem thứ tự, thời lượng, khoảng overlap và khoảng chờ.
- **Parent-child và links:** hiểu cấu trúc gọi đồng bộ và quan hệ bất đồng bộ.
- **Status và events:** tìm span lỗi, exception event và dấu mốc quan trọng.
- **Resource và span attributes:** ghi nhận service version, deployment, route, database hoặc messaging metadata cần cho điều tra.
- **Timestamp:** xác định thời điểm dữ liệu được ghi, lưu ý timezone và clock skew giữa các dịch vụ.

Nếu phiên bản Jaeger UI đang dùng có chức năng xem hoặc tải JSON của trace, có thể dùng nó để kiểm tra nhanh. Với quy trình tự động hoặc cần một endpoint ổn định, ưu tiên Query API v3 được tài liệu hóa. Không phụ thuộc vào các endpoint HTTP nội bộ mà UI tự gọi vì chúng có thể thay đổi giữa các phiên bản.

## Xuất trace bằng Jaeger Query API v3

Jaeger v2 cung cấp HTTP Query API v3 trên query HTTP port, mặc định thường là `16686`. Lấy trace theo ID bằng:

```text
GET /api/v3/traces/{trace-id-hex-string}
```

Ví dụ dùng `curl`:

```bash
TRACE_ID=4bf92f3577b34da6a3ce929d0e0e4736

curl --fail --silent --show-error \
  "http://localhost:16686/api/v3/traces/${TRACE_ID}" \
  -H "Accept: application/json" \
  -o trace-${TRACE_ID}.json
```

Ví dụ PowerShell:

```powershell
$traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
$uri = "http://localhost:16686/api/v3/traces/$traceId"

Invoke-WebRequest `
  -Uri $uri `
  -Headers @{ Accept = "application/json" } `
  -OutFile ".\trace-$traceId.json"
```

API trả trace dưới dạng OTLP JSON trace data. Payload thường có trường gốc `resourceSpans`, bên dưới là `scopeSpans` và `spans`. Mỗi span chứa trace ID, span ID, tên, kind, timestamp, attributes, events, links và status tùy dữ liệu có sẵn.

Nếu API trả lỗi:

- `404` có thể nghĩa là trace không tồn tại trong backend query đang đọc hoặc ID không đúng.
- `401`/`403` thường liên quan authentication/authorization ở reverse proxy hoặc lớp bảo vệ API.
- `5xx` cần kiểm tra query service, storage backend và log Jaeger.
- Response rỗng hoặc không có span cần được kiểm tra cùng thời điểm, cluster và retention.

Không đưa trace ID vào metric label có cardinality cao. Trace ID phù hợp cho log, ticket, URL điều tra hoặc exemplar; không phù hợp làm nhãn của mọi time series.

## Đọc cấu trúc OTLP JSON

OTLP JSON dùng JSON mapping của Protocol Buffers. Một số trường bytes, chẳng hạn `traceId` và `spanId`, được biểu diễn dưới dạng Base64 trong OTLP JSON; chúng không nhất thiết giống chuỗi hexadecimal mà Jaeger UI hiển thị. Các trường integer 64-bit như `startTimeUnixNano` và `endTimeUnixNano` thường được biểu diễn thành chuỗi thập phân để tránh mất chính xác trong JSON number.

Ví dụ rút gọn của OTLP JSON Export request:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-service" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": { "name": "checkout-instrumentation" },
          "spans": [
            {
              "traceId": "S/kvNXezTaajzpKdDg5HNg==",
              "spanId": "APBnqgupArc=",
              "name": "POST /checkout",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1765192530125000000",
              "endTimeUnixNano": "1765192530450000000",
              "status": { "code": "STATUS_CODE_OK" }
            }
          ]
        }
      ]
    }
  ]
}
```

Đây là ví dụ rút gọn để minh họa cấu trúc; dữ liệu thực có thể có thêm attributes, events, links, dropped counts, instrumentation scope version và status message. Không tự thay Base64 bằng hexadecimal nếu chưa chuyển đổi bytes đúng cách.

### Những trường cần giữ khi xuất để tái hiện

| Trường | Vì sao quan trọng |
|---|---|
| `traceId`, `spanId`, `parentSpanId` | Giữ định danh và cấu trúc quan hệ span. |
| `startTimeUnixNano`, `endTimeUnixNano` | Giữ timeline và duration. |
| `name`, `kind` | Giữ ý nghĩa thao tác và chiều client/server/producer/consumer. |
| `status` | Giữ trạng thái thành công/lỗi. |
| `attributes` | Giữ service, route, dependency và metadata điều tra. |
| `events` | Giữ exception và các dấu mốc trong span. |
| `links` | Giữ quan hệ bất đồng bộ, fan-in hoặc trace liên kết. |
| `resource` | Giữ `service.name`, version, environment và metadata nguồn phát. |
| `scope` | Giữ tên và phiên bản instrumentation tạo span. |

Nếu công cụ export chỉ giữ timeline mà loại events hoặc links, bản xuất có thể không đủ để tái hiện câu hỏi điều tra ban đầu. Hãy xác định mục tiêu trước khi giảm payload.

## Xác minh file JSON trước khi lưu hoặc chia sẻ

Sau khi export, kiểm tra file có tồn tại, không rỗng và parse được. Với `jq`:

```bash
jq empty trace-4bf92f3577b34da6a3ce929d0e0e4736.json
jq '.resourceSpans | length' trace-4bf92f3577b34da6a3ce929d0e0e4736.json
```

Lệnh đầu xác nhận JSON hợp lệ về cú pháp. Lệnh thứ hai đếm số resource groups; kết quả lớn hơn 0 là dấu hiệu payload có dữ liệu, nhưng chưa chứng minh mọi span đều hợp lệ.

PowerShell có thể kiểm tra parse cơ bản:

```powershell
$file = ".\trace-4bf92f3577b34da6a3ce929d0e0e4736.json"
$json = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json

if ($null -eq $json.resourceSpans -or $json.resourceSpans.Count -eq 0) {
    throw "File không có resourceSpans"
}

$spanCount = 0
foreach ($resourceSpan in $json.resourceSpans) {
    foreach ($scopeSpan in $resourceSpan.scopeSpans) {
        $spanCount += @($scopeSpan.spans).Count
    }
}

"Span count: $spanCount"
```

Để có thể tái hiện, nên lưu kèm metadata ngoài payload như:

- Trace ID gốc và thời điểm export.
- Jaeger version, Query API version và môi trường nguồn.
- Service versions, namespace/cluster và khoảng thời gian sự cố.
- Sampling policy và retention liên quan nếu biết.
- Mục đích điều tra, giả thuyết và các log/metric tham chiếu.
- Hash SHA-256 của file để phát hiện thay đổi ngoài ý muốn.

Không chèn metadata điều tra vào resource hoặc span attributes của bản trace nếu mục tiêu là giữ nguyên dữ liệu nguồn. Có thể lưu metadata trong một file manifest riêng trong cùng hồ sơ điều tra, theo chính sách quản lý evidence của tổ chức.

## Nạp OTLP JSON vào Jaeger v2

Jaeger v2 nhận trace qua OTLP receiver. Với OTLP/HTTP, endpoint mặc định thường là `http://<jaeger-host>:4318/v1/traces`. Để nạp file JSON, payload phải là OTLP Export request JSON, thường có trường `resourceSpans` ở cấp gốc.

Ví dụ gửi file bằng `curl`:

```bash
curl --fail --show-error \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-export.json
```

Ví dụ PowerShell:

```powershell
$file = ".\trace-export.json"
$uri = "http://localhost:4318/v1/traces"
$body = Get-Content -LiteralPath $file -Raw

Invoke-RestMethod `
  -Uri $uri `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

Endpoint `4318` là OTLP/HTTP receiver; `4317` là OTLP/gRPC và không nhận HTTP POST. Không gửi file JSON vào cổng query `16686` hoặc remote sampling `5778`: đó là các API phục vụ mục đích khác.

### Query response và Export request

Query API v3 trả OTLP JSON trace data. Dữ liệu này có cấu trúc `resourceSpans` tương thích với nội dung chính của OTLP Export request, nhưng cần kiểm tra response có đúng dạng mà receiver mong đợi và không chứa wrapper hoặc trường chỉ dành cho query. Nếu file xuất từ UI hoặc API Jaeger cũ có cấu trúc Jaeger-specific, không gửi trực tiếp vào `/v1/traces`; hãy chuyển đổi sang OTLP Export request bằng công cụ tương thích.

Một HTTP success response từ receiver cho biết request đã được tiếp nhận theo ngữ nghĩa của pipeline. Nó không tự động chứng minh backend đã ghi bền vững. Sau khi nạp, cần query lại trace và kiểm tra storage.

## Nạp dữ liệu trong môi trường thử nghiệm

Để điều tra có thể tái hiện, nên nạp file vào Jaeger local hoặc một backend cô lập. Tránh gửi lại trace mẫu vào production storage vì:

- Có thể tạo bản ghi lặp hoặc kết quả query khó phân biệt với dữ liệu thật.
- Trace ID gốc có thể trùng với trace đang có trong storage.
- Timestamp cũ có thể nằm ngoài khoảng tìm kiếm mặc định.
- Bản trace có thể chứa dữ liệu nhạy cảm không phù hợp với môi trường thử nghiệm.
- Chính sách retention hoặc sampling của môi trường đích có thể khác môi trường nguồn.

Quy trình đề xuất:

1. Tạo Jaeger v2 local/staging với storage riêng.
2. Kiểm tra file JSON là OTLP Export request hợp lệ.
3. Gửi file đến OTLP/HTTP receiver `4318/v1/traces`.
4. Kiểm tra response code và body; ghi lại thời điểm nạp.
5. Query lại theo trace ID trong môi trường đích.
6. So sánh span count, IDs, parent relationships, timestamps, events và links với file gốc.
7. Ghi nhận khác biệt do processor, sampling, transform hoặc storage backend.
8. Xóa dữ liệu thử nghiệm theo retention hoặc quy trình cleanup đã định.

Nếu cần nhiều lần replay, dùng một backend dùng riêng cho fixture/test. Không thay trace ID hoặc span ID tùy tiện vì sẽ phá quan hệ parent-child và links. Nếu buộc phải remap ID để tách các lần replay, phải chuyển đổi nhất quán mọi tham chiếu và ghi lại mapping trong manifest.

## Ví dụ quy trình export rồi replay

Giả sử đã có trace `4bf92f3577b34da6a3ce929d0e0e4736` trong Jaeger nguồn và một Jaeger thử nghiệm đang nhận OTLP/HTTP ở `localhost:4318`.

**Bước 1: Export từ Query API**

```bash
TRACE_ID=4bf92f3577b34da6a3ce929d0e0e4736
curl --fail --silent --show-error \
  "http://source-jaeger:16686/api/v3/traces/${TRACE_ID}" \
  -o trace-${TRACE_ID}.json
```

**Bước 2: Kiểm tra cấu trúc**

```bash
jq -e '(.resourceSpans | type == "array") and (.resourceSpans | length > 0)' \
  trace-${TRACE_ID}.json
```

**Bước 3: Replay vào Jaeger thử nghiệm**

```bash
curl --fail --show-error \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-${TRACE_ID}.json
```

**Bước 4: Xác minh lại**

```bash
curl --fail --silent --show-error \
  "http://localhost:16686/api/v3/traces/${TRACE_ID}" \
  -o replayed-${TRACE_ID}.json
```

So sánh hai file về số span, trace ID, span ID, parent span ID, start/end timestamp, status, attributes, events và links. Nếu dữ liệu khác, kiểm tra processor đang chạy trong môi trường đích và khả năng storage backend biến đổi hoặc giới hạn dữ liệu. Query lại thành công là bằng chứng trace đã có thể đọc ở backend đích; vẫn cần đối chiếu nội dung để xác nhận replay không bị thiếu span.

## Khi file JSON không nạp được

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP `404` | Sai path; gửi vào query/UI port hoặc endpoint không tồn tại | Dùng OTLP/HTTP `POST /v1/traces` trên receiver port. |
| Connection refused | Receiver chưa bật, container chưa publish port hoặc bind sai interface | Kiểm tra Jaeger config, listener và Docker/Kubernetes Service. |
| HTTP `415` | Content-Type không phù hợp | Dùng `Content-Type: application/json` cho OTLP JSON. |
| HTTP `400` hoặc lỗi decode | JSON sai cú pháp, không phải OTLP Export request hoặc bytes/enum sai format | Parse JSON và kiểm tra OTLP JSON mapping. |
| Receiver trả partial success | Một phần span bị từ chối | Đọc `rejectedSpans`/error message; không gửi lặp toàn bộ payload mà chưa hiểu phần đã nhận. |
| Receiver trả success nhưng UI không thấy trace | Processor lọc, storage exporter lỗi, query đọc backend khác hoặc time range không phù hợp | Kiểm tra metrics/log pipeline, storage alias và query theo trace ID. |
| Trace có span nhưng thiếu quan hệ | File thiếu parent span, links hoặc pipeline đã filter một phần | So sánh IDs và parent references với bản export gốc. |
| File JSON quá lớn | Trace có quá nhiều span/events/attributes | Dùng công cụ hỗ trợ chia lô đúng cách hoặc nạp qua Collector; không cắt JSON thủ công làm hỏng cấu trúc. |
| Replay tạo kết quả trùng | Cùng trace được ingest nhiều lần hoặc storage không deduplicate theo mong muốn | Dùng backend fixture riêng và ghi nhận số lần replay. |

## Bảo toàn tính toàn vẹn và quyền riêng tư của bản xuất

Trace có thể chứa URL, query parameter, user ID, email, SQL statement, exception message, request metadata và các thuộc tính nghiệp vụ. File JSON export vì vậy có thể nhạy cảm như log production hoặc dữ liệu hỗ trợ khách hàng.

- Chỉ export trace cần thiết cho câu hỏi điều tra.
- Lưu file trong vùng có quyền truy cập giới hạn và thời hạn lưu rõ ràng.
- Không đính kèm file trace vào ticket công khai hoặc kho lưu trữ không được phê duyệt.
- Redact dữ liệu nhạy cảm trước khi chia sẻ; giữ một bản gốc chỉ trong kho evidence được kiểm soát nếu quy trình yêu cầu.
- Tính SHA-256 để kiểm tra file không bị thay đổi sau khi thu thập.
- Ghi nguồn export, thời điểm, trace ID, Jaeger version và người thực hiện.
- Không dùng trace ID làm cơ chế xác thực hoặc cấp quyền query.

Ví dụ tính hash:

```bash
sha256sum trace-export.json
```

PowerShell:

```powershell
Get-FileHash -LiteralPath ".\trace-export.json" -Algorithm SHA256
```

Nếu redaction làm thay đổi payload, lưu hash và ghi rõ bản nào là bản gốc, bản nào đã được xử lý. Không tuyên bố bản đã redacted là bản nguyên trạng.

## Tạo fixture JSON cho kiểm thử lặp lại

Ngoài export trace production, có thể tạo một tập OTLP JSON fixture nhỏ cho các tình huống đã biết: trace thành công, trace lỗi, trace có nhiều service, trace có async links hoặc trace có span duration cao. Fixture giúp kiểm tra cấu hình pipeline, query và UI sau khi nâng phiên bản Jaeger.

Một fixture tốt nên:

- Có `service.name` và resource attributes xác định rõ môi trường test.
- Giữ trace ID/span ID hợp lệ và quan hệ parent-child nhất quán.
- Có timestamp rõ ràng, duration hợp lý và không dùng thời gian tương lai ngoài chủ đích.
- Có ít nhất một ví dụ status error và exception event nếu test error visualization.
- Có span links nếu test async/fan-in.
- Không chứa dữ liệu cá nhân hoặc credential thật.
- Có manifest mô tả mục tiêu test và kết quả mong đợi.

Khi chạy test lặp lại, cần kiểm tra storage behavior với trace ID trùng. Nếu backend gộp hoặc ghi đè dữ liệu theo cách riêng, kết quả có thể khác giữa các storage implementation. Không dựa vào giả định deduplication chung cho mọi Jaeger storage backend.

## Checklist điều tra có thể tái hiện

- [ ] Đã xác định đúng trace ID và Jaeger cluster nguồn.
- [ ] Đã export bằng Query API v3 hoặc công cụ có schema rõ ràng.
- [ ] Đã xác định file là OTLP JSON, Jaeger model JSON hay JSON tùy biến.
- [ ] File JSON parse được và có `resourceSpans`/span data cần thiết.
- [ ] Đã giữ trace ID, span ID, parent references, timestamps, attributes, events và links.
- [ ] Đã ghi metadata môi trường, thời điểm export, version và mục tiêu điều tra.
- [ ] Đã lưu hash SHA-256 nếu cần bảo toàn evidence.
- [ ] Đã kiểm tra dữ liệu nhạy cảm và quyền truy cập file.
- [ ] Đã nạp vào backend thử nghiệm qua OTLP/HTTP `4318/v1/traces`.
- [ ] Đã query lại và so sánh span count/IDs/relationships với bản gốc.
- [ ] Đã ghi nhận processor hoặc storage behavior có thể làm thay đổi dữ liệu.
- [ ] Đã dọn dữ liệu fixture/replay theo quy trình môi trường thử nghiệm.

## Ghi nhớ

Query API v3 của Jaeger v2 có thể xuất trace dưới dạng OTLP JSON. Dùng trace ID để truy xuất, lưu file, xác minh cấu trúc và ghi kèm metadata điều tra. OTLP JSON Export request có thể được nạp vào Jaeger qua OTLP/HTTP `POST /v1/traces` trên cổng `4318`; cổng query `16686` chỉ phục vụ đọc dữ liệu. JSON từ Jaeger UI/API cũ hoặc công cụ tùy biến không mặc định tương thích với OTLP receiver.

Để replay có thể tái hiện, giữ nguyên IDs, parent references, timestamps, resource, events và links; dùng backend thử nghiệm riêng; query lại sau khi nạp và so sánh nội dung. File trace có thể chứa dữ liệu nhạy cảm, vì vậy cần kiểm soát quyền truy cập, redaction, hash và thời hạn lưu.

## Tài liệu tham khảo

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): HTTP Query API v3, lấy trace theo ID và OTLP JSON response.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Jaeger UI, truy vấn và cổng mặc định.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình OTLP receiver và pipeline.
- [OpenTelemetry Protocol – OTLP JSON](https://opentelemetry.io/docs/specs/otlp/): encoding JSON, ExportTraceServiceRequest và response.
- [OpenTelemetry Protocol – HTTP](https://opentelemetry.io/docs/specs/otlp/#otlphttp): endpoint, HTTP method, content type và status behavior.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): trace/span identifiers, parent relationships, events và links.
- [OpenTelemetry – Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): tương quan trace context và log records.
