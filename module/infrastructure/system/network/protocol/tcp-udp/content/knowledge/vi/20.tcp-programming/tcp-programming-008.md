# Request ID, phản hồi nghiệp vụ và giới hạn của retry

TCP cung cấp một luồng byte tin cậy và có thứ tự giữa hai TCP stack, nhưng một ACK của TCP không chứng minh ứng dụng phía server đã đọc yêu cầu hoặc hoàn tất giao dịch. Nếu client gửi lệnh tạo đơn hàng rồi kết nối timeout, client không thể chỉ dựa vào timeout để biết server chưa xử lý lệnh. Yêu cầu có thể đã đến server và được commit, trong khi phản hồi bị mất trên đường về.

Để xử lý tình huống này, giao thức ứng dụng cần định nghĩa **Request ID** hoặc **Idempotency Key** ổn định cho một thao tác logic, phản hồi nghiệp vụ có trạng thái rõ ràng và chính sách retry có giới hạn. Server dùng ID để nhận ra yêu cầu gửi lại, trả lại kết quả đã lưu thay vì thực hiện tác vụ lần nữa. Retry phải tuân theo deadline, backoff, jitter và ngân sách thử lại để tránh tạo tải tăng vọt khi hệ thống đang lỗi.

## 1. TCP ACK không phải phản hồi nghiệp vụ

Khi client gọi `send()` hoặc `write()` trên TCP socket, lời gọi thành công thường chỉ cho biết một số byte đã được chấp nhận vào buffer gửi của hệ điều hành cục bộ. Nó không chứng minh các byte đã đến server.

Sau đó, TCP receiver có thể gửi ACK xác nhận các byte đã được TCP stack nhận theo sequence number. ACK này xác nhận tiến độ ở tầng vận chuyển; nó không chứng minh:

- Tiến trình server đã gọi `recv()` và đọc dữ liệu.
- Ứng dụng đã parse và xác thực yêu cầu.
- Nghiệp vụ đã chạy thành công.
- Database đã commit thay đổi.
- Tác vụ bên ngoài như gửi email, thanh toán hoặc gọi dịch vụ khác đã hoàn tất.

Phản hồi nghiệp vụ là một thông điệp do ứng dụng định nghĩa, được gửi sau khi server xử lý đến một mốc cụ thể. Giao thức cần nói rõ phản hồi xác nhận điều gì: đã nhận, đã chấp nhận vào hàng đợi, đang xử lý hay đã hoàn tất.

| Tín hiệu | Điều nó chứng minh | Điều nó không chứng minh |
|---|---|---|
| `send()` trả về số byte dương | Hệ điều hành cục bộ chấp nhận số byte đó để gửi | Server đã nhận hoặc xử lý yêu cầu |
| TCP ACK | TCP stack phía nhận đã nhận các byte được ACK | Ứng dụng đã đọc hoặc commit nghiệp vụ |
| Ứng dụng gửi `RECEIVED` | Server đã nhận/parse yêu cầu theo định nghĩa giao thức | Tác vụ đã hoàn tất |
| Ứng dụng gửi `ACCEPTED` | Server chấp nhận yêu cầu hoặc xếp nó vào xử lý | Tác vụ bất đồng bộ đã hoàn tất |
| Ứng dụng gửi `COMPLETED` | Server xác nhận thao tác đã hoàn tất theo hợp đồng API | Các hệ thống bên ngoài khác đã đồng bộ, trừ khi hợp đồng bao gồm chúng |

```mermaid
sequenceDiagram
    participant C as Client
    participant CT as TCP stack
    participant ST as Server TCP stack
    participant A as Server application
    participant DB as Database
    C->>CT: send(request bytes)
    CT->>ST: TCP segments
    ST-->>CT: TCP ACK
    Note over C,ST: Byte đã được TCP stack nhận
    ST->>A: Dữ liệu qua socket
    A->>DB: Thực hiện transaction
    DB-->>A: Commit thành công
    A-->>ST: Business response COMPLETED
    ST-->>CT: TCP segments của response
    CT-->>C: Ứng dụng đọc response
```

Nếu kết nối bị đứt sau khi database commit nhưng trước khi client đọc được business response, client rơi vào trạng thái **không biết kết quả**. Đây là lý do retry cần có định danh thao tác và cơ chế chống thực hiện trùng.

## 2. Phân biệt Request ID, Idempotency Key, Attempt ID và Trace ID

Các ID có mục đích khác nhau. Có thể một hệ thống dùng chung một giá trị cho một số mục đích, nhưng cần định nghĩa rõ vòng đời của từng loại.

| Định danh | Vòng đời | Mục đích |
|---|---|---|
| Request ID / Operation ID | Một thao tác logic, giữ nguyên qua các lần retry | Nhận diện cùng một yêu cầu nghiệp vụ |
| Idempotency Key | Một thao tác có thể được gửi lại an toàn | Yêu cầu server deduplicate và trả kết quả nhất quán |
| Attempt ID | Một lần gửi cụ thể | Phân biệt lần thử đầu và từng lần retry trong log |
| Trace ID | Một luồng quan sát/trace phân tán | Liên kết log, span và hoạt động qua nhiều dịch vụ |

Quy tắc quan trọng: nếu client retry cùng một thao tác vì không biết kết quả, **Operation ID/Idempotency Key phải giữ nguyên**. Attempt ID có thể đổi theo từng lần gửi để đo số lần retry. Nếu tạo Request ID mới cho mỗi lần retry, server có thể coi đó là các thao tác độc lập và thực hiện nhiều lần.

Ví dụ:

```text
operation_id = "op-7f3a..."     # giữ nguyên qua mọi lần retry

attempt 1: attempt_id = "try-01"
attempt 2: attempt_id = "try-02"
attempt 3: attempt_id = "try-03"
```

ID nên đủ duy nhất trong phạm vi hệ thống, khó đoán nếu được truyền qua ranh giới tin cậy và được gắn với người dùng/tenant cùng loại thao tác. Không dùng ID như một bí mật xác thực; biết Request ID không được phép cấp quyền đọc hoặc thực hiện giao dịch.

## 3. Request ID phải gắn với nội dung thao tác

Server cần xác định hai request có cùng ID có thực sự là cùng một thao tác hay không. Nếu cùng Idempotency Key nhưng payload khác nhau, server không nên âm thầm dùng kết quả cũ cho payload mới.

Một bản ghi idempotency có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| Scope | Tenant, user/service principal và loại operation |
| Idempotency Key | ID ổn định do client cung cấp hoặc được gateway cấp |
| Request Fingerprint | Hash/canonical representation của các trường nghiệp vụ liên quan |
| State | `IN_PROGRESS`, `COMPLETED` hoặc trạng thái lỗi đã định nghĩa |
| Result Reference | ID tài nguyên hoặc kết quả đã tạo |
| Response | Mã trạng thái và nội dung phản hồi cần trả lại |
| Created/Updated At | Thời điểm bắt đầu và lần cập nhật gần nhất |
| Expiry | Thời điểm hết hạn lưu key theo chính sách |

Khi nhận lại một key:

- Nếu key chưa tồn tại, server tạo bản ghi và bắt đầu xử lý.
- Nếu key tồn tại với fingerprint khác, server trả lỗi xung đột vì client đã dùng lại key cho nội dung khác.
- Nếu trạng thái là `IN_PROGRESS`, server chờ, trả trạng thái đang xử lý hoặc hướng client truy vấn sau theo hợp đồng.
- Nếu trạng thái là `COMPLETED`, server trả lại kết quả đã lưu mà không thực hiện tác vụ lần nữa.
- Nếu trạng thái lỗi, server áp dụng chính sách đã định nghĩa: lỗi vĩnh viễn được lưu để trả lại; lỗi tạm thời có thể cho phép retry theo quy tắc an toàn.

Không nên chỉ lưu một cờ “đã thấy ID” rồi bỏ request trùng mà không lưu kết quả. Client cần biết thao tác trước đã hoàn tất ra sao; trả lại response đã lưu giúp client phục hồi sau khi mất phản hồi.

## 4. Xử lý đồng thời hai request có cùng key

Hai lần retry có thể đến gần như đồng thời, ví dụ client timeout nhưng request đầu vẫn đang xử lý và retry thứ hai đã tới server. Nếu hai worker cùng kiểm tra “key chưa tồn tại” rồi cùng xử lý, thao tác có thể chạy hai lần.

Server cần bảo vệ việc chiếm quyền xử lý bằng unique constraint, transaction, compare-and-set hoặc cơ chế khóa phù hợp. Ví dụ, database có unique key trên `(tenant_id, operation_type, idempotency_key)` để chỉ một worker tạo được bản ghi đầu tiên.

```mermaid
flowchart TD
    A[Nhận request có Idempotency Key] --> B[Kiểm tra scope và fingerprint]
    B --> C{Key đã tồn tại?}
    C -->|Không| D[Tạo bản ghi IN_PROGRESS có tính nguyên tử]
    D --> E[Thực hiện nghiệp vụ]
    E --> F{Commit thành công?}
    F -->|Có| G[Lưu kết quả và COMPLETED]
    F -->|Không| H[Lưu lỗi hoặc cho phép phục hồi theo chính sách]
    C -->|Có| I{Fingerprint khớp?}
    I -->|Không| J[Trả lỗi key được dùng với payload khác]
    I -->|Có| K{Trạng thái hiện tại?}
    K -->|IN_PROGRESS| L[Trả trạng thái đang xử lý hoặc cho chờ]
    K -->|COMPLETED| M[Trả lại response đã lưu]
    K -->|Lỗi đã lưu| N[Trả lại lỗi hoặc hướng xử lý đã định nghĩa]
```

Unique constraint xử lý cuộc đua tạo bản ghi; transaction và quy trình xử lý bảo vệ phần tác động nghiệp vụ. Chỉ có unique key mà không có ranh giới transaction phù hợp vẫn có thể để lại trạng thái mồ côi nếu process chết giữa các bước.

## 5. Ghi nhận idempotency và cập nhật nghiệp vụ phải nhất quán

Với tác vụ nằm trong cùng một database, cách an toàn thường là ghi nhận kết quả idempotency và thay đổi nghiệp vụ trong cùng một transaction:

1. Bắt đầu transaction.
2. Tạo/khóa bản ghi idempotency cho key.
3. Kiểm tra fingerprint và trạng thái.
4. Thực hiện thay đổi nghiệp vụ.
5. Lưu kết quả hoặc response cần trả lại.
6. Đánh dấu `COMPLETED`.
7. Commit transaction.

Nếu transaction rollback, cả thay đổi nghiệp vụ và kết quả idempotency đều rollback theo. Nếu commit thành công nhưng response bị mất, lần retry tiếp theo đọc bản ghi `COMPLETED` và trả lại kết quả cũ.

### Khi tác vụ gọi dịch vụ bên ngoài

Một transaction database không thể tự động bao trọn một dịch vụ thanh toán, email provider hoặc hệ thống bên ngoài. Ví dụ, server có thể gọi thanh toán thành công rồi crash trước khi ghi `COMPLETED`. Khi retry, server không biết lần gọi ngoài đã tạo tác động hay chưa.

Các hướng xử lý thường dùng:

- Truyền cùng idempotency key sang dịch vụ bên ngoài nếu dịch vụ đó hỗ trợ.
- Dùng transactional outbox để ghi ý định gửi sự kiện trong cùng transaction với dữ liệu nghiệp vụ; worker gửi đi và xử lý việc gửi lặp bằng event ID.
- Dùng trạng thái workflow rõ ràng và đối soát với dịch vụ bên ngoài trước khi retry thao tác có tác dụng phụ.
- Thiết kế thao tác có thể truy vấn kết quả bằng một transaction/reference ID.

Không nên tuyên bố “exactly once” chỉ vì đã thêm Request ID. Mạng có thể truyền nhiều lần hoặc không truyền được; mục tiêu thực tế là bảo đảm **một tác động nghiệp vụ duy nhất hoặc tương đương idempotent** trong ranh giới mà hệ thống kiểm soát, với khả năng phục hồi và đối soát cho các hệ thống ngoài.

## 6. Phản hồi nghiệp vụ cần có trạng thái rõ ràng

Giao thức request-response nên định nghĩa cấu trúc phản hồi độc lập với TCP ACK. Một phản hồi tối thiểu có thể gồm:

```json
{
  "operation_id": "op-7f3a",
  "status": "COMPLETED",
  "result_id": "order-5821",
  "error": null
}
```

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Hành động client |
|---|---|---|
| `RECEIVED` | Server đã nhận request | Chờ trạng thái tiếp theo nếu xử lý chưa xong |
| `ACCEPTED` | Server chấp nhận hoặc xếp việc vào queue | Poll/query hoặc chờ callback theo giao thức |
| `IN_PROGRESS` | Thao tác đang chạy | Không tạo operation ID mới; chờ hoặc truy vấn |
| `COMPLETED` | Tác vụ hoàn tất theo hợp đồng | Lưu kết quả, dừng retry |
| `REJECTED` | Request không được chấp nhận do validation/policy | Sửa request hoặc báo lỗi; không retry y nguyên |
| `FAILED_RETRYABLE` | Thất bại tạm thời và có thể thử lại theo chính sách | Retry cùng key trong giới hạn |
| `FAILED_FINAL` | Thất bại không thể phục hồi bằng retry giống hệt | Dừng retry |

Tên trạng thái chỉ là ví dụ; hệ thống cần định nghĩa một state machine nhất quán. Một HTTP `202 Accepted` thường chỉ biểu thị đã chấp nhận xử lý, không có nghĩa tác vụ bất đồng bộ đã hoàn tất. Client cần dùng operation ID để truy vấn trạng thái hoặc nhận callback theo giao thức.

Phản hồi lỗi cũng nên có mã máy đọc được, thông điệp phù hợp, operation ID và thông tin retry nếu có. Không dựa vào nội dung chuỗi lỗi tự do để quyết định retry.

## 7. Timeout tạo ra kết quả không xác định

Client có thể timeout ở nhiều thời điểm:

| Thời điểm timeout | Điều có thể đã xảy ra |
|---|---|
| Trước khi request rời máy | Server có thể chưa nhận request |
| Trong lúc gửi request | Một phần hoặc toàn bộ request có thể đã đến server |
| Sau khi server nhận request | Server có thể chưa xử lý, đang xử lý hoặc đã xử lý |
| Sau khi server commit | Response có thể bị mất hoặc đến sau deadline |
| Trong lúc client đọc response | Server có thể đã hoàn tất nhưng client chưa đọc đủ response |

Vì vậy, timeout không đồng nghĩa “server chưa làm”. Đối với thao tác có tác dụng phụ, client nên giữ nguyên operation ID và:

1. Truy vấn trạng thái của operation nếu API hỗ trợ.
2. Nếu retry được phép, gửi lại cùng key và cùng payload logic.
3. Nếu server báo `IN_PROGRESS`, chờ hoặc poll theo `Retry-After`.
4. Nếu server trả `COMPLETED`, dùng kết quả đã lưu.
5. Nếu không thể xác định trạng thái, đưa thao tác vào luồng đối soát thay vì tạo key mới và thực hiện mù quáng.

## 8. Retry chỉ dành cho lỗi có thể phục hồi

Không phải mọi lỗi đều nên retry. Phân loại lỗi trước khi gửi lại:

| Loại kết quả | Ví dụ | Chính sách |
|---|---|---|
| Lỗi mạng tạm thời | Kết nối reset, timeout, route tạm thời mất | Có thể retry cùng key nếu thao tác idempotent hoặc server deduplicate |
| Quá tải tạm thời | Server trả `503`, `429` hoặc trạng thái retryable | Tôn trọng `Retry-After`, backoff và retry budget |
| Đang xử lý | `IN_PROGRESS` hoặc `202 Accepted` | Chờ/poll; không tạo operation ID mới |
| Lỗi validation | Thiếu trường, định dạng sai | Không retry nguyên request; sửa dữ liệu |
| Lỗi xác thực/phân quyền | Credential hết hạn, không đủ quyền | Không retry liên tục; sửa xác thực hoặc dừng |
| Xung đột nghiệp vụ | Tài nguyên đã ở trạng thái không cho phép | Đọc trạng thái và quyết định nghiệp vụ; không retry mù |
| Lỗi vĩnh viễn | Operation không được hỗ trợ hoặc bị từ chối theo policy | Dừng retry |

Nếu client không biết request đã đến server hay chưa, retry an toàn phụ thuộc vào idempotency. Với thao tác không idempotent và server không hỗ trợ key, cần truy vấn/đối soát trước khi gửi lại.

## 9. Exponential backoff, jitter và giới hạn thử lại

Retry liên tục ngay khi timeout có thể tạo **retry storm**. Khi server đang quá tải, nhiều client cùng retry sẽ làm tải tăng thêm và kéo dài sự cố.

Exponential backoff tăng dần khoảng chờ giữa các lần thử. Jitter thêm độ ngẫu nhiên để các client không cùng thức dậy và retry tại một thời điểm.

Ví dụ full-jitter:

```text
cap = min(max_delay, base_delay * (2 ^ attempt))
wait = random(0, cap)
```

Ví dụ với base delay 200 ms, max delay 5 giây:

| Lần retry | Cap trước jitter | Khoảng chờ ngẫu nhiên |
|---:|---:|---:|
| 1 | 400 ms | 0–400 ms |
| 2 | 800 ms | 0–800 ms |
| 3 | 1600 ms | 0–1600 ms |
| 4 | 3200 ms | 0–3200 ms |
| 5 trở đi | 5000 ms | 0–5000 ms |

Đây là ví dụ minh họa, không phải cấu hình phù hợp cho mọi hệ thống. Chính sách thực tế cần kết hợp:

- **Max attempts:** số lần thử tối đa, tính rõ lần đầu có nằm trong số lần này hay không.
- **Absolute deadline:** tổng thời gian tối đa mà thao tác còn có giá trị.
- **Per-attempt timeout:** giới hạn thời gian cho mỗi lần gửi/đợi phản hồi.
- **Backoff cap:** giới hạn khoảng chờ tối đa.
- **Retry budget:** giới hạn tỷ lệ hoặc số retry trên tổng request để bảo vệ dịch vụ.
- **Jitter:** phân tán thời điểm retry giữa các client.
- **Retry-After:** tôn trọng thời gian server yêu cầu chờ nếu giao thức có trường này.

Không được retry vô hạn. Khi hết deadline hoặc retry budget, trả lỗi rõ ràng hoặc chuyển thao tác sang hàng đợi/luồng đối soát.

## 10. Tránh retry ở nhiều tầng cùng lúc

Một request có thể đi qua mobile client, SDK, API gateway, service A và service B. Nếu mỗi tầng tự retry ba lần, một thao tác có thể tạo ra nhiều lần gọi downstream hơn dự kiến. Khi nhiều tầng retry độc lập, số lần thử có thể nhân lên theo tầng.

Nên quy định tầng nào sở hữu retry cho từng operation. Các tầng khác có thể chuyển lỗi lên hoặc chỉ retry những thao tác thực sự an toàn. Dùng deadline truyền xuyên suốt để downstream không tiếp tục xử lý khi caller đã hết thời gian chờ. Với dịch vụ quá tải, circuit breaker hoặc load shedding có thể ngăn client tiếp tục gửi request không có khả năng thành công.

## 11. Ví dụ: tạo đơn hàng qua TCP khi response bị mất

Client gửi yêu cầu:

```json
{
  "operation_id": "create-order-2026-0042",
  "attempt_id": "attempt-1",
  "operation": "CREATE_ORDER",
  "items": [
    {"sku": "BOOK-01", "quantity": 1}
  ]
}
```

Server nhận yêu cầu, xác thực, tạo đơn `order-5821`, ghi kết quả và đánh dấu operation `COMPLETED`. Nhưng kết nối TCP bị reset trước khi client đọc được response.

Client không biết đơn đã tạo hay chưa. Nó gửi lại cùng operation ID, cùng nội dung logic, nhưng attempt ID mới:

```json
{
  "operation_id": "create-order-2026-0042",
  "attempt_id": "attempt-2",
  "operation": "CREATE_ORDER",
  "items": [
    {"sku": "BOOK-01", "quantity": 1}
  ]
}
```

Server tìm thấy operation đã `COMPLETED`, kiểm tra fingerprint khớp và trả lại kết quả `order-5821`. Server không tạo đơn thứ hai. Nếu client dùng operation ID mới, server có thể hiểu đây là yêu cầu tạo đơn mới và tạo một đơn khác.

## 12. Thời hạn lưu Idempotency Key

Server cần lưu key đủ lâu để bao phủ khoảng thời gian client có thể retry và thời gian xử lý/đối soát. Nếu xóa key quá sớm, một retry đến muộn có thể bị xem như thao tác mới.

Khi chọn TTL:

- Tính cả thời gian retry tối đa, queue delay và thời gian client có thể gửi lại sau khi reconnect.
- Với thao tác tài chính hoặc tạo tài nguyên quan trọng, có thể cần lưu dấu vết nghiệp vụ lâu hơn TTL cache thông thường.
- Nếu xóa response body lớn, vẫn có thể giữ tombstone gồm key, fingerprint, trạng thái và result reference.
- Xác định hành vi khi key hết hạn; client không nên tiếp tục retry một thao tác cũ sau thời hạn bảo đảm.
- Scope key theo tenant/principal và operation để tránh va chạm giữa người dùng hoặc endpoint khác nhau.

Key không phải dữ liệu xác thực. Server vẫn phải xác minh quyền của caller trước khi trả lại kết quả, tránh để người khác đoán hoặc lấy operation ID để đọc dữ liệu của chủ thể khác.

## 13. Observability: theo dõi một thao tác qua nhiều lần gửi

Log và metric nên phân biệt operation với attempt:

| Trường log/metric | Mục đích |
|---|---|
| `operation_id` | Liên kết mọi lần retry của cùng thao tác |
| `attempt_id` / `attempt_number` | Xác định lần gửi cụ thể |
| `trace_id` | Theo dõi qua các service và span |
| `idempotency_state` | `NEW`, `IN_PROGRESS`, `COMPLETED` hoặc trạng thái lỗi |
| `response_status` | Kết quả nghiệp vụ |
| `elapsed_ms` | Thời gian xử lý hoặc thời gian chờ |
| `retry_reason` | Timeout, reset, 429, 503 hoặc lý do khác |
| `dedupe_hit` | Cho biết request được trả kết quả cũ |

Các metric hữu ích gồm tỷ lệ timeout, số lần retry trung bình, retry budget bị tiêu thụ, số operation ở trạng thái `IN_PROGRESS` quá lâu, tỷ lệ dedupe hit, độ trễ hoàn tất và số operation cần đối soát. Không ghi token, mật khẩu hoặc payload nhạy cảm vào log chỉ để hỗ trợ retry.

## 14. Kiểm thử các trường hợp lỗi

Một triển khai request-response có retry nên được kiểm thử ít nhất các tình huống:

1. Request mất trước khi đến server.
2. Server nhận request nhưng client timeout trước khi server xử lý xong.
3. Server commit thành công nhưng response bị mất.
4. Client retry khi request đầu vẫn đang `IN_PROGRESS`.
5. Hai retry cùng key đến đồng thời.
6. Cùng key nhưng payload/fingerprint khác nhau.
7. Server crash trước commit, trong transaction hoặc sau commit nhưng trước response.
8. Dịch vụ ngoài thực hiện tác vụ nhưng server crash trước khi lưu kết quả.
9. Retry budget hoặc absolute deadline hết hạn.
10. Client gửi retry sau khi key đã hết TTL.

Kiểm thử phải xác nhận số tác động nghiệp vụ, không chỉ số response. Ví dụ, khi client retry ba lần cùng operation ID, database chỉ có một đơn hàng và mọi response hợp lệ đều tham chiếu cùng result ID.

## 15. Những hiểu lầm cần tránh

**“TCP ACK nghĩa là server đã xử lý request.”** Không đúng. TCP ACK chỉ xác nhận byte ở tầng TCP; ứng dụng cần business response để xác nhận trạng thái nghiệp vụ.

**“Timeout chứng minh request bị mất.”** Không đúng. Request có thể đã được xử lý và response bị mất hoặc đến muộn.

**“Mỗi lần retry phải tạo Request ID mới.”** Không đúng. Cùng một thao tác logic phải giữ Operation ID/Idempotency Key; chỉ Attempt ID thay đổi.

**“Có Idempotency Key là hệ thống chắc chắn exactly once.”** Không đúng. Key cần được kiểm tra và lưu nhất quán với tác động nghiệp vụ; hệ thống ngoài và crash window vẫn cần cơ chế phục hồi/đối soát.

**“Retry càng nhiều thì khả năng thành công càng cao.”** Không đúng. Retry không giới hạn có thể tạo retry storm và làm hệ thống quá tải hơn.

**“HTTP 202 nghĩa là tác vụ đã hoàn tất.”** Không đúng. 202 thường biểu thị đã chấp nhận xử lý; client cần truy vấn trạng thái hoặc nhận thông báo hoàn tất.

**“Request ID là thông tin xác thực.”** Không đúng. ID dùng để tương quan/deduplicate, không thay thế authentication hoặc authorization.

## 16. Quy trình thiết kế và xử lý timeout

Khi xây dựng API chạy trên TCP:

1. Định nghĩa operation ID ổn định và scope của idempotency key.
2. Định nghĩa fingerprint để phát hiện key bị tái sử dụng với payload khác.
3. Thiết kế state machine cho `IN_PROGRESS`, `COMPLETED` và lỗi retryable/final.
4. Lưu idempotency record và thay đổi nghiệp vụ trong cùng transaction khi có thể.
5. Dùng outbox, downstream idempotency hoặc đối soát cho tác vụ ngoài transaction.
6. Định nghĩa business response cho nhận, chấp nhận, đang xử lý và hoàn tất.
7. Chỉ retry lỗi tạm thời, giữ nguyên operation ID và giới hạn bằng attempts, deadline, backoff, jitter và retry budget.
8. Ghi log/metric theo operation ID và attempt ID; kiểm thử response bị mất, retry đồng thời và crash.

TCP giúp truyền byte tin cậy và theo thứ tự, nhưng không thể thay thế hợp đồng nghiệp vụ giữa client và server. Request ID ổn định, phản hồi có trạng thái rõ ràng, idempotency được lưu nhất quán và retry có giới hạn giúp client phục hồi khi kết quả chưa rõ mà không vô tình lặp lại tác động. Thiết kế đúng phải xem timeout là “chưa biết kết quả”, rồi dùng ID và trạng thái server để xác định bước tiếp theo.
