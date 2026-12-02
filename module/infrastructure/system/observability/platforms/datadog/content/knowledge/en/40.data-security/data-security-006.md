# Che hoặc loại bỏ dữ liệu tại ứng dụng, Agent và pipeline

Một bản ghi đã được che trong Log Explorer chưa chứng minh dữ liệu gốc chưa từng rời ứng dụng. Nó có thể đã nằm trong file cục bộ, đi qua một forwarder khác hoặc được sao chép sang một thuộc tính trước bước xử lý.

Muốn kiểm soát dữ liệu quan sát, cần chọn đúng nơi xử lý và xác minh kết quả trên toàn đường đi. Ứng dụng, Datadog Agent và pipeline giải quyết những ranh giới khác nhau.

Bài học tập trung vào logs, đồng thời chỉ ra các đường liên quan như APM spans, tags và bản sao điều tra. Tất cả tokens, payload và tên trường trong ví dụ là dữ liệu tổng hợp phục vụ học tập; không dùng bí mật thật để kiểm tra rule.

## 1. Bắt đầu từ dữ liệu cần cho công việc

Một lỗi tạo đơn thường cần:

- Service, môi trường và version.
- Thời điểm và loại sự kiện.
- Endpoint hoặc route đã chuẩn hóa.
- Kết quả và loại lỗi.
- Thời gian xử lý.
- Định danh kỹ thuật phù hợp để nối với trace.
- Thông tin cần thiết để phân biệt các đường xử lý.

Nó thường không cần toàn bộ request body, authorization header hoặc cookie.

OWASP khuyến nghị thiết kế logging có chủ đích và xử lý các loại dữ liệu không nên ghi trực tiếp, như credentials hoặc thông tin nhạy cảm không cần cho mục tiêu log. [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Câu hỏi đầu không phải “regex nào che được tất cả?”, mà là:

> Để điều tra sự kiện này, cần trường nào, ở độ chi tiết nào và trong bao lâu?

Khi không thu giá trị không cần thiết, hệ thống không phải tìm cách nhận diện và che mọi biến thể của giá trị đó về sau.

## 2. Phân biệt các thao tác xử lý

| Thao tác | Kết quả | Ví dụ |
| --- | --- | --- |
| Không ghi | Dữ liệu không được tạo trong log tại điểm đó | Không serialize authorization header |
| Xóa thuộc tính | Bỏ một field khỏi event ở bước xử lý | Bỏ raw request body |
| Redact | Thay phần match bằng một nhãn | `[REDACTED]` |
| Che một phần | Giữ lại một phần được chủ đích cho phép | Chỉ giữ đoạn cuối của mã không dùng để xác thực |
| Hash | Biến giá trị thành dạng băm theo cơ chế cụ thể | Tạo giá trị đối chiếu thay vì nội dung gốc |
| Mask có thể xem lại | Che theo cơ chế có quyền unmask | Dùng khi sản phẩm và policy cho phép |
| Loại bản ghi | Không chuyển tiếp event thuộc nhóm đã chọn | Bỏ diagnostic raw-payload event |
| Hạn chế truy cập | Giữ dữ liệu nhưng giới hạn người đọc | Chỉ nhóm được giao đọc tập log |

Các thao tác không thay thế nhau. Nếu xóa một field nhưng giá trị còn trong `message`, dữ liệu chưa được loại khỏi event.

Hash cũng không mặc nhiên biến dữ liệu thành vô danh. Giá trị đầu vào có tập khả năng nhỏ hoặc giá trị băm được nối với nguồn khác vẫn cần được đánh giá theo mục đích và chính sách.

Không gọi mọi thao tác trên bảng là “masking” khi triển khai. Tên action cụ thể ảnh hưởng khả năng khôi phục, nơi dữ liệu đã đi qua và cách xác minh.

## 3. Vẽ đường đi trước khi chọn lớp xử lý

Một đường đi giả định:

```mermaid
flowchart LR
    A[Ứng dụng] --> F[File hoặc stdout]
    F --> G[Datadog Agent]
    G --> P[Cloud log pipeline]
    P --> I[Index]
    P --> R[Archive hoặc forwarding]
    A --> T[APM SDK hoặc đường telemetry khác]
    F --> C[Collector khác nếu có]
```

Sơ đồ không nói mọi hệ thống đều có đủ các nhánh. Hãy thay bằng đường đi thực tế.

Bảng ranh giới:

| Lớp | Có thể ngăn dữ liệu đi tới đâu? | Điều cần kiểm tra riêng |
| --- | --- | --- |
| Ứng dụng trước logger | Tránh tạo giá trị ở output logging đã thiết kế | Framework hoặc SDK có đường tự thu khác không? |
| Agent trên đường thu log | Xử lý trước khi Agent gửi logs đã thu | File/stdout gốc và đường gửi khác |
| Pipeline trong môi trường của đội | Xử lý trước các destinations nằm sau nó | Nhánh bypass hoặc sink khác |
| Cloud pipeline | Xử lý dữ liệu sau khi nền tảng nhận | Dữ liệu đã rời môi trường nguồn |
| Quyền hiển thị | Giới hạn người đọc theo cơ chế | Không thay đổi dữ liệu đã gửi hoặc bản sao cũ |

Nếu yêu cầu là “giá trị không được gửi ra khỏi môi trường nguồn”, một rule chỉ chạy sau ingest không đáp ứng riêng yêu cầu đó. Cần xử lý ở ranh giới trước khi gửi.

## 4. Thiết kế log ở ứng dụng bằng danh sách trường được chọn

Tránh mô hình:

```text
logger.error("Request failed: " + serialize(entireRequest))
```

Nó có thể kéo theo headers, body, query string và các field mới được thêm vào object sau này.

Một cách thiết kế:

```text
event = {
    event_name: "order.create.failed",
    service: configured_service_name,
    env: configured_environment,
    version: configured_version,
    route: normalized_route,
    status_code: response_status,
    error_type: controlled_error_category,
    duration_ms: measured_duration,
    trace_id: tracing_context_id_if_available
}

logger.write(event)
```

Đây là pseudocode, không phải API của một logging library hoặc Datadog SDK.

Các giá trị được chọn có chủ đích. Một field mới trong request không tự xuất hiện trong logs chỉ vì object request thay đổi.

Giữ định nghĩa field rõ. `error_type` nên là loại kỹ thuật có thể nhóm, không phải toàn bộ thông báo chứa payload. `route` nên là mẫu đường dẫn phù hợp thiết kế thay vì URL đầy đủ có query parameters.

## 5. Ví dụ trước và sau ở ứng dụng

Bản ghi tổng hợp không nên tạo:

```json
{
  "event_name": "order.create.failed",
  "request": {
    "headers": {
      "authorization": "demo_secret_AB12CD34"
    },
    "body": {
      "contact": "sample-user@example.test",
      "note": "synthetic free-form text"
    }
  },
  "message": "Request failed with the complete request attached"
}
```

Token và địa chỉ ở đây chỉ là markers giả định. Trong môi trường thật, raw object có thể chứa dữ liệu không phù hợp.

Output ứng dụng được thiết kế lại:

```json
{
  "event_name": "order.create.failed",
  "service": "checkout-api",
  "env": "staging",
  "version": "lab-v1",
  "route": "POST /orders",
  "status_code": 503,
  "error_type": "inventory_timeout",
  "duration_ms": 2400,
  "request_body_logged": false
}
```

Ví dụ đã bỏ raw request, giữ thông tin hỗ trợ điều tra. Trường `request_body_logged` chỉ minh họa ý định; nó không phải bằng chứng tự động rằng mọi nhánh code đều tuân thủ.

Nếu cần nối request cụ thể, dùng định danh kỹ thuật được thiết kế cho việc đó. Không tái dùng access token hoặc session secret làm correlation ID.

Nếu trace ID có sẵn, ghi theo cơ chế tracing/log correlation đã được đội thiết lập để giữ định dạng đúng.

## 6. Đừng quên đường exception và debug

Một ứng dụng có thể không log request ở luồng thành công nhưng lại log nguyên object trong nhánh lỗi:

- Exception message của client thư viện chứa URL hoặc response body.
- Middleware tự ghi headers khi status code là lỗi.
- Debug mode in cấu hình hoặc biến môi trường.
- Object `toString()` chứa trường nhạy cảm.
- Validation error ghi lại giá trị người dùng gửi.
- Retry handler in toàn bộ payload.
- Stack trace có thông báo chứa dữ liệu nguồn.

Vì vậy, kiểm tra cả:

```text
Success path.
Expected rejection.
Timeout.
Dependency error.
Unexpected exception.
Retry.
Startup/configuration error.
Shutdown hoặc cleanup error.
```

Không thay mọi error log thành một chuỗi chung không có giá trị. Giữ loại lỗi, vị trí kỹ thuật và định danh phù hợp, đồng thời bỏ giá trị không cần thiết.

Nếu cần thông báo chi tiết cho điều tra, chọn nội dung cụ thể và kiểm tra nơi nhận. Một thông báo do bên ngoài cung cấp không nên được coi là nội dung an toàn chỉ vì nó nằm trong exception.

## 7. Agent xử lý trước khi gửi logs đã thu thập

Datadog Agent hỗ trợ `mask_sequences` để thay phần match và `exclude_at_match` để không gửi cả log khớp mẫu. Rules dùng cú pháp regex Go và chạy tuần tự. Integration config dùng `log_processing_rules`; global config dùng `logs_config.processing_rules`. Rules riêng của integration ghi đè rules global cho integration đó. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

Điểm cần hiểu:

- Agent chỉ xử lý logs đi qua đường collection của nó.
- Output gốc mà ứng dụng đã ghi vẫn cần được quản lý.
- Direct API sender hoặc một collector khác có thể không đi qua rule này.
- Một rule đúng nhưng không được gắn vào đúng source không tạo tác dụng mong muốn.

Khi thiết kế, ghi rõ tên source, file/container và phạm vi Agent. Không chỉ ghi “đã bật mask ở Agent” cho toàn hệ thống nếu mới cấu hình một nguồn.

## 8. Ví dụ Agent che một marker tổng hợp

Giả sử ứng dụng học tập ghi log vào file sau:

```yaml
logs:
  - type: file
    path: /var/log/checkout-lab/events.log
    service: checkout-lab
    source: java
    log_processing_rules:
      - type: mask_sequences
        name: redact_synthetic_demo_secret
        pattern: 'demo_secret_[A-Z0-9]{8}'
        replace_placeholder: '[REDACTED_TEST_SECRET]'
```

Đây là ví dụ theo cấu trúc Agent cho một nguồn file. Đường dẫn và service phải được điều chỉnh theo môi trường học tập được phép. Nó không phải regex nhận diện mọi loại credential.

Input tổng hợp:

```json
{"event_name":"lab.auth.error","credential":"demo_secret_AB12CD34","message":"Synthetic marker"}
```

Output mong đợi trên đường Agent đã áp rule:

```json
{"event_name":"lab.auth.error","credential":"[REDACTED_TEST_SECRET]","message":"Synthetic marker"}
```

Pattern chỉ khớp chuỗi marker trong giá trị, không lấy dấu ngoặc hoặc dấu nháy JSON. Cách thay này giúp giữ cấu trúc của ví dụ.

Giới hạn cần ghi:

- Marker có format khác sẽ không tự khớp.
- Giá trị bị tách nhiều dòng hoặc mã hóa có thể khác.
- Rule này không xóa file nguồn.
- Rule chưa chứng minh các trường metadata hoặc telemetry khác được xử lý.

Sau khi đưa cấu hình vào đúng nơi theo cách quản lý Agent, kiểm tra cấu hình được nạp và output thực tế. Không chỉ đọc file cấu hình rồi coi đã hoàn tất.

## 9. Phân biệt che chuỗi và loại cả bản ghi tại Agent

Một loại diagnostic event có thể chỉ dùng để in raw payload và không có giá trị cần giữ. Khi đã quyết định loại nó, có thể dùng rule exclusion có scope cụ thể.

Ví dụ học tập với JSON event name:

```yaml
logs:
  - type: file
    path: /var/log/checkout-lab/events.log
    service: checkout-lab
    source: java
    log_processing_rules:
      - type: exclude_at_match
        name: exclude_synthetic_raw_payload_event
        pattern: '"event_name"[[:space:]]*:[[:space:]]*"lab[.]diagnostic[.]raw_payload"'
      - type: mask_sequences
        name: redact_synthetic_demo_secret
        pattern: 'demo_secret_[A-Z0-9]{8}'
        replace_placeholder: '[REDACTED_TEST_SECRET]'
```

Ý định:

| Event | Kết quả mong đợi |
| --- | --- |
| `lab.diagnostic.raw_payload` | Không gửi cả event trên source này |
| Event lỗi khác có marker | Giữ event, thay marker |
| Event kỹ thuật không có marker | Giữ nguyên nội dung cần thiết |

Mẫu này dựa trên format JSON cụ thể, không thay thế parser JSON tổng quát. Nếu field nằm trong chuỗi lồng hoặc format khác, cần kiểm tra lại.

Không dùng regex rộng như “có chữ error thì bỏ” để tránh dữ liệu nhạy cảm. Nó có thể làm mất bằng chứng lỗi quan trọng và khiến dashboard trông khỏe vì thiếu dữ liệu.

Nếu loại cả event, tiêu chí xác minh phải chứng minh collector còn hoạt động bằng một event kiểm soát được giữ lại.

## 10. Kiểm tra cú pháp và escaping theo nơi cấu hình

Cùng một regex có thể đi qua YAML, JSON, biến môi trường hoặc annotation. Mỗi lớp biểu diễn có quy tắc escaping riêng.

Ví dụ, một backslash trong regex có thể cần biểu diễn khác trong JSON string. Vì vậy:

- Biết giá trị regex cuối cùng mà engine nhận.
- Không đếm số backslash chỉ bằng nhìn màn hình template.
- Dùng dữ liệu tổng hợp để kiểm tra hành vi.
- Kiểm tra cấu hình đã render, không chỉ template nguồn.
- Ghi rõ scope rules global và integration-specific.

Không sao chép một regex từ engine khác rồi mặc định Agent chấp nhận. Những khả năng như lookaround hoặc backreference có thể khác giữa engines.

Với structured log, kiểm tra output vẫn parse được. Regex match nhầm dấu nháy, dấu phân cách hoặc chuỗi quá dài có thể làm mất cấu trúc và kéo theo lỗi pipeline.

Đừng “sửa” bằng cách bỏ dấu nháy toàn bộ JSON. Hãy giới hạn match hoặc chuyển về xử lý theo cấu trúc tại nơi phù hợp.

## 11. Không nhầm Agent mask_sequences với SDS mask

Tên có chữ mask nhưng ngữ nghĩa có thể khác.

Trong ví dụ Agent, `mask_sequences` thay phần match bằng placeholder theo cấu hình. Còn mask action của Sensitive Data Scanner là cơ chế che có quyền unmask trên các bề mặt được hỗ trợ.

Datadog mô tả người có `Data Scanner Unmask` có thể xem lại dữ liệu SDS đã mask; có giới hạn riêng cho API, archive và rehydrated logs. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/#mask-action).

Do đó, trong hồ sơ cấu hình hãy ghi tên action đầy đủ và kết quả mong muốn:

```text
Thay marker bằng literal placeholder.
Xóa một thuộc tính.
Che có thể xem lại theo quyền.
Hash để đối chiếu.
Loại bản ghi.
```

Không cam kết “không thể xem lại” chỉ từ từ “masked” trên một trang cấu hình.

Nếu yêu cầu là không giữ secret sử dụng được, một cơ chế cho phép unmask cần được đánh giá theo mục tiêu đó. Không coi mask là bản sửa đầy đủ cho credential đã bị ghi ra ngoài ý định.

## 12. Pipeline trong cloud xử lý sau ranh giới gửi

Datadog cloud Sensitive Data Scanner nhận dữ liệu ở backend rồi quét/xử lý trước khi index và hiển thị. Vì vậy, dữ liệu đã rời môi trường nguồn trước khi được redact ở lớp này. Scanner có các actions như redact, partially redact, hash và mask theo nguồn hỗ trợ. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

Điều đó dẫn tới hai nhu cầu khác nhau:

| Mục tiêu | Lớp cần có |
| --- | --- |
| Không tạo dữ liệu không cần thiết | Ứng dụng hoặc nguồn phát |
| Không gửi giá trị gốc qua ranh giới môi trường | Lớp trước egress trên mọi đường liên quan |
| Xử lý dữ liệu đã vào backend theo policy | Pipeline/scanner cloud phù hợp |
| Giới hạn người xem dữ liệu còn được giữ | Access control theo cơ chế tổ chức |

Cloud processing vẫn có giá trị cho nguồn khó sửa hoặc lớp kiểm soát bổ sung. Chỉ cần không mô tả nó là xử lý “trước khi gửi” từ ứng dụng.

Trong sơ đồ kiến trúc, đặt pipeline ở đúng phía ranh giới để người review hiểu dữ liệu gốc đã đi qua đâu.

## 13. Xóa attribute bằng processor chuyên dụng

Datadog có Exclude Attribute Processor để xóa attribute trong pipeline trước indexes, archives và forwarding destinations. Nó không xóa tags hoặc reserved attributes như `message`; metering ingest xảy ra trước bước này. [Exclude Attribute Processor](https://docs.datadoghq.com/logs/log_configuration/processors/exclude_attribute_processor/).

Ví dụ payload của một processor, không phải toàn bộ pipeline:

```json
{
  "type": "exclude-attribute",
  "name": "remove-lab-request-body",
  "is_enabled": true,
  "attribute_to_exclude": "lab_request_body"
}
```

Giả sử log sau parse:

```json
{
  "service": "checkout-lab",
  "message": "Order operation failed",
  "error_type": "inventory_timeout",
  "lab_request_body": {
    "credential": "demo_secret_AB12CD34",
    "note": "synthetic free-form content"
  }
}
```

Output mong đợi không còn `lab_request_body`, nhưng vẫn giữ các field kỹ thuật.

Điều cần kiểm tra: cùng giá trị có còn trong `message`, một field `raw_event`, tag hoặc attribute đã sao chép trước đó không?

Xóa một field theo tên không phải tìm và loại mọi bản sao của nội dung đó. Nếu `message` vẫn chứa raw JSON, cần xử lý nguồn hoặc phần nội dung đó bằng cơ chế phù hợp.

## 14. Chọn thứ tự parse, trích xuất và loại bỏ

Một thiết kế pipeline có thể cần:

```text
Nhận log
→ parse cấu trúc cần thiết
→ giữ các field kỹ thuật được chọn
→ xử lý hoặc loại phần không cần
→ xác minh không còn bản sao gốc
→ gửi tới đích tiếp theo
```

Pipelines và processors của Datadog có thứ tự cùng quy tắc ghi đè theo loại processor. Cần đọc cấu hình thực tế, không mặc định processor cuối luôn ghi đè mọi loại field. [Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Hai lỗi thiết kế thường gặp:

| Luồng | Vấn đề |
| --- | --- |
| Parse raw body thành nhiều field, chỉ xóa raw body | Các field đã trích còn giữ dữ liệu |
| Che một field, sau đó dựng message từ raw copy | Nội dung gốc có thể xuất hiện lại |

Nếu muốn giữ `error_type` từ response nhưng bỏ response body, hãy chọn đúng phần cần giữ. Không trích toàn bộ object rồi xóa một trường theo cảm tính.

Trước và sau mỗi bước quan trọng, dùng marker để biết dữ liệu ở vị trí nào. Một log sạch ở cuối preview chưa xác minh mọi nhánh hoặc destination khác.

Không suy thứ tự giữa các sản phẩm chỉ từ thứ tự hiển thị của một trang. Xác định đường xử lý thực sự của integration đang dùng.

## 15. Cấu hình scanner theo phạm vi và dữ liệu thực tế

Một rule scanner cần có:

| Thành phần | Câu hỏi |
| --- | --- |
| Scope | Service hoặc loại telemetry nào được quét? |
| Field | Message, attribute cụ thể hay phạm vi được hỗ trợ? |
| Match | Pattern/library rule nào? |
| Điều kiện bổ sung | Có keywords hoặc điều kiện cần thiết không? |
| Action | Redact, partial redact, hash hay mask? |
| Output | Placeholder hoặc định dạng gì? |
| Quyền | Ai được sửa rule hoặc xem lại nếu có? |
| Xác minh | Mẫu nào phải match và không match? |

Sensitive Data Scanner có predefined library rules và custom rules. Custom regex dùng một tập con của PCRE2; không nên mặc định regex Agent và regex scanner có cùng khả năng. [Sensitive Data Scanning Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/), [Custom Rules](https://docs.datadoghq.com/security/sensitive_data_scanner/scanning_rules/custom_rules/).

Với marker học tập, có thể dùng cùng ý định nhận diện chuỗi `demo_secret_` theo format đã định, nhưng vẫn phải kiểm tra engine và action tại từng lớp.

Không chỉ thử một giá trị. Một rule quá hẹp bỏ sót biến thể; một rule quá rộng có thể che error codes, trace IDs hoặc dữ liệu kỹ thuật không thuộc mục tiêu.

## 16. Phân biệt chế độ phát hiện với chế độ xử lý toàn phạm vi

Sensitive Data Scanner cloud có sampling cho quan sát; khi quét sampled data, các actions obfuscation không được chọn. Tài liệu cũng nêu scanner không quét integer/float/double như chuỗi; giá trị dạng string được quét theo quy tắc tương ứng. [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/).

Hệ quả khi thiết kế:

- Một chương trình phát hiện trên mẫu không phải cam kết đã che toàn bộ dữ liệu.
- Cùng một giá trị dạng số và dạng chuỗi có thể đi qua khả năng xử lý khác nhau.
- Không dùng vài findings đã thấy để suy rằng mọi dữ liệu còn lại đều sạch.
- Cần xác định phạm vi và action thực sự có hiệu lực.

Ví dụ:

```text
Mục tiêu A:
Khảo sát dữ liệu đang có để tìm nguồn cần sửa.

Mục tiêu B:
Đảm bảo một trường cụ thể không được giữ ở output của luồng đã chọn.
```

Hai mục tiêu cần tiêu chí khác nhau. A cần độ bao phủ khảo sát được mô tả. B cần xử lý có hiệu lực trên toàn phạm vi cam kết và kiểm tra cả trường hợp format khác.

Không đổi mọi số thành string chỉ để scanner nhận ra mà không xem thiết kế logging. Nếu trường không cần thiết, bỏ nó ở nguồn có thể là quyết định rõ hơn.

## 17. Khi cần xử lý pipeline trong môi trường của tổ chức

Observability Pipelines có Sensitive Data Scanner processor xử lý logs bằng rules phù hợp. Processor có filter và phạm vi field; events không khớp filter vẫn đi tiếp, không tự bị loại. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/).

Điểm này quan trọng:

```text
Filter của processor:
Chọn event nào được scan.

Không có nghĩa:
Event ngoài filter bị chặn khỏi destination.
```

Nếu mục tiêu là “mọi logs tới destination X phải được xử lý”, kiểm tra các nhánh routing để không có đường bypass ngoài filter.

Ví dụ kiến trúc học tập:

```mermaid
flowchart TD
    A[Nguồn logs] --> P[Pipeline trong môi trường đội]
    P --> S[Chọn và xử lý nội dung]
    S --> D1[Datadog]
    S --> D2[Archive của đội]
```

Mọi destination trong sơ đồ đều nằm sau bước xử lý theo thiết kế. Nếu còn một nhánh từ A đi thẳng tới archive, nhánh đó phải được đánh giá riêng.

Không cần thêm Observability Pipelines nếu ứng dụng và Agent đã đáp ứng đầy đủ mục tiêu. Chỉ chọn khi có nhu cầu tập trung xử lý hoặc kiến trúc phù hợp.

## 18. Đánh giá hash và che một phần theo mục đích

Hash có thể giữ khả năng nhận ra hai giá trị giống nhau trong phạm vi cơ chế đó. Nhưng nó cũng giữ một dạng liên kết có thể không cần thiết.

Câu hỏi trước khi dùng:

- Có thật sự cần nối các sự kiện theo giá trị này không?
- Nối trong một service hay qua nhiều môi trường?
- Giá trị có tập khả năng nhỏ, dễ đoán không?
- Có nơi nào lưu mapping hoặc giá trị gốc không?
- Output có bị dùng làm tag metric không?
- Có thể dùng một định danh kỹ thuật khác được thiết kế cho truy vết không?

Không tự gọi hash là mã hóa. Không cam kết khả năng khôi phục hoặc mức bảo vệ ngoài đặc tính của cơ chế đang dùng.

Với partial redact, phần còn lại vẫn là dữ liệu. Giữ vài ký tự cuối có thể đủ cho một tác vụ hỗ trợ, nhưng cũng có thể không cần thiết. Chọn dựa trên công việc, không theo thói quen.

Với credentials, không cần giữ một phần token chỉ để nối log. Một identifier không dùng để xác thực thường phù hợp mục tiêu điều tra hơn, nếu hệ thống đã có thiết kế đó.

## 19. Giữ các trường cần cho correlation và vận hành

Một rule có thể đạt “không còn marker” nhưng làm mất mọi khả năng điều tra.

Bộ trường cần bảo toàn tùy tình huống:

| Nhóm | Ví dụ |
| --- | --- |
| Danh tính kỹ thuật | service, env, version |
| Thời gian | timestamp đúng và duration đúng đơn vị |
| Kết quả | status, error_type, operation |
| Phạm vi | region, workload hoặc host phù hợp |
| Truy vết | trace/span/request identifier được phép |
| Quản lý | team hoặc access classification đáng tin cậy |

Không đưa toàn bộ ID vào danh sách miễn xử lý chỉ vì tên field có chữ “id”. Một số định danh có thể là bí mật hoặc dữ liệu không cần lưu.

Cũng không che mọi chuỗi hexadecimal bằng một pattern chung nếu nó làm hỏng trace ID hoặc artifact digest cần thiết. Tăng độ chính xác của rule bằng ngữ cảnh và schema phù hợp.

Nếu phải bỏ một trường từng dùng cho dashboard hoặc monitor, đánh giá query phụ thuộc trước khi triển khai. Một biểu đồ trở về zero vì mất field không phải cải thiện chất lượng dịch vụ.

## 20. Kiểm tra các bản sao của cùng một giá trị

Một giá trị có thể tồn tại ở nhiều vị trí:

```text
message
request.body
raw_event
exception.message
http.url hoặc query string
custom attribute
tag
APM span
bản ghi do thư viện/collector khác tạo
```

Tạo bảng vị trí cho ca cụ thể:

| Vị trí | Có cần giữ không? | Lớp xử lý | Kết quả đã kiểm tra |
| --- | --- | --- | --- |
| Authorization trong request object | Không | Ứng dụng | Theo mẫu |
| Raw body trong diagnostic log | Không | Bỏ event hoặc nguồn | Theo mẫu |
| Marker trong message thư viện | Không | Rule phù hợp | Theo mẫu |
| Trace ID | Có theo thiết kế | Bảo toàn định dạng | Theo mẫu |
| Tag service/env | Có | Metadata tin cậy | Theo mẫu |
| APM attribute tương tự | Theo mục tiêu | SDK/đường telemetry riêng | Chưa tự suy từ logs |

Không kết luận APM đã sạch vì log Agent rule đã chạy. Hai đường có thể độc lập.

Nếu một giá trị được decode ở bước sau, việc quét bản encoded trước đó có thể không nhận ra nội dung cuối. Không biến pipeline thành bộ giải mã mọi dữ liệu tùy ý; xác định format và phạm vi cần xử lý.

## 21. Dữ liệu nhiều dòng, nested JSON và encoding cần ca thử riêng

Các biến thể có thể làm rule khác kỳ vọng:

- JSON lồng trong một string.
- Dấu nháy hoặc dấu gạch chéo đã escape.
- Trường viết hoa/viết thường khác.
- Khoảng trắng và xuống dòng.
- Stack trace nhiều dòng.
- Mảng có nhiều object.
- Một giá trị bị chia qua nhiều bản ghi.
- URL encoding hoặc format khác của thư viện.

Một regex chạy trên chuỗi raw không tự có hiểu biết cấu trúc như JSON parser. Ngược lại, một rule theo attribute không tự xử lý giá trị còn nằm trong message chưa parse.

Đặt kỳ vọng cho từng mẫu:

```text
Được xử lý.
Không thuộc scope nhưng không có dữ liệu cần bảo vệ.
Không thuộc scope và cần bổ sung thiết kế.
Sai format, cần báo hoặc xử lý theo quy trình.
```

Không gộp “không match” thành “an toàn”. Có thể không match vì giá trị khác format hoặc field chưa được quét.

Nếu output bị hỏng JSON, giữ đó là lỗi triển khai cần sửa. Không coi việc không tìm được field sau khi parser lỗi là đã loại dữ liệu thành công.

## 22. Tạo bộ mẫu thử không chứa bí mật thật

Một bộ kiểm tra gợi ý:

| Mẫu | Nội dung | Kỳ vọng |
| --- | --- | --- |
| T1 | Marker tổng hợp đúng format | Marker bị thay ở output thuộc scope |
| T2 | Event kỹ thuật không có marker | Giữ nguyên các trường cần thiết |
| T3 | Hai markers trong cùng event | Cả hai được xử lý theo rule |
| T4 | Marker trong field lồng | Kết quả theo phạm vi field đã chọn |
| T5 | Marker còn ở message và raw copy | Không bỏ sót bản sao thuộc cam kết |
| T6 | JSON escaped hoặc nhiều dòng | Không hỏng cấu trúc và không bỏ sót format được hỗ trợ |
| T7 | Trace ID/error code trông giống pattern | Không che nhầm ngoài mục tiêu |
| T8 | Event diagnostic cần bỏ | Không tới đích qua luồng đã chọn |
| T9 | Event ngoài filter scanner | Hành vi được ghi rõ, không giả định đã quét |
| T10 | Nguồn bypass Agent | Được phát hiện là đường cần xử lý riêng |

Mỗi mẫu nên có một ID kiểm thử độc lập, không dùng giá trị secret làm ID duy nhất. Sau khi redact marker, vẫn cần tìm được mẫu để xác minh nó đã đi qua pipeline.

Không dùng một credential thật rồi gọi là “test”. Nếu vô tình lộ credential thật, cần xử lý theo quy trình phản ứng của tổ chức; chỉnh rule cho dữ liệu tương lai chưa làm credential đó hết giá trị.

## 23. Xác minh tại từng ranh giới

Một bảng trước/sau:

| Điểm kiểm tra | Câu hỏi |
| --- | --- |
| Trước logger | Code có đưa raw object vào event không? |
| File/stdout nguồn | Giá trị nào đã được ghi thật? |
| Sau Agent trên luồng test | Marker có được thay hoặc event có bị loại không? |
| Sau parse/pipeline | Có field sao chép hoặc giá trị gốc tái xuất hiện không? |
| Log Explorer | Raw message và attributes có đúng không? |
| Archive/forwarding thuộc scope | Output có giữ policy như mong muốn không? |
| Traces hoặc telemetry liên quan | Có đường khác còn gửi dữ liệu đó không? |
| Notebook/export test nếu cần | Bản sao có đúng nội dung được phép không? |

Không cần thu packet hoặc dump toàn bộ production log để kiểm tra. Dùng môi trường và dữ liệu tổng hợp, cùng công cụ xác minh được đội cho phép.

Với event bị loại, cần một event kiểm soát chứng minh nguồn vẫn gửi. Nếu cả T8 và event kiểm soát đều không tới, có thể collector hỏng hoặc query sai.

Với redact, cần thấy event còn tồn tại cùng ID thử, trường kỹ thuật được giữ và marker không còn ở những vị trí đã cam kết.

“Không tìm thấy marker” đứng riêng chưa đủ kết luận.

## 24. Dùng preview nhưng vẫn kiểm tra đường thực thi

Datadog pipeline có khả năng preview tác động của thay đổi với dữ liệu theo cơ chế được hỗ trợ. [Preview Pipeline Changes](https://docs.datadoghq.com/logs/log_configuration/pipelines/#preview-pipeline-changes).

Preview giúp kiểm tra mapping và output của một cấu hình dự kiến. Nó không thay thế:

- Xác nhận pipeline được áp cho đúng source.
- Cấu hình Agent đã nạp.
- Routing tới destinations đúng.
- Dữ liệu nhiều phiên bản hoặc nhiều format.
- Rule trên đường gửi khác.
- Hành vi sau khi triển khai.

Giữ file mẫu và kỳ vọng dưới cách quản lý cấu hình của đội nếu cần duy trì lâu dài. Bài học không yêu cầu chạy test dự án hoặc thay cấu hình thật; phần này là quy trình áp dụng khi triển khai cơ chế xử lý.

Một thay đổi đơn giản vẫn cần kiểm tra có ý nghĩa. Không cần xây một bộ kiểm tra khổng lồ chỉ để xác nhận một field bị loại; chọn các biến thể thực tế có thể làm rò dữ liệu hoặc hỏng correlation.

## 25. Triển khai theo nguồn, không mở rộng mù

Một kế hoạch rollout có thể là:

1. Chọn một nguồn log có owner.
2. Ghi mục tiêu và ranh giới dữ liệu.
3. Thử trên markers tổng hợp.
4. Xác nhận output cùng các trường cần giữ.
5. Triển khai trong phạm vi đã được phép.
6. Theo dõi volume, parse errors và dữ liệu correlation.
7. Mở rộng sang nguồn có format tương tự sau khi kiểm tra.
8. Ghi ngoại lệ và đường chưa được bao phủ.

Không áp một global regex cho mọi nguồn chỉ vì nó chạy đúng trên một file. Một token pattern có thể match nhầm dữ liệu ở nguồn khác.

Đặc biệt, rules riêng của integration có thể làm cấu hình global không có hiệu lực ở nguồn đó như người vận hành tưởng. Hồ sơ source cần ghi cấu hình thực sự được dùng.

Khi phải khôi phục cấu hình do lỗi, xem tác động tới mục tiêu dữ liệu. Một rollback mở lại raw payload có thể không phù hợp; cần phương án giữ dữ liệu tối thiểu hoặc tạm ngăn nguồn không cần thiết theo quy trình của đội.

## 26. Xử lý dữ liệu đã gửi trước đó như một phạm vi riêng

Một rule mới chủ yếu thay đổi đường xử lý dữ liệu đi qua nó. Không mặc định nó sửa lại mọi bản ghi đã có trong index, archive hoặc bản sao bên ngoài.

Datadog hướng dẫn khi đã có dữ liệu nhạy cảm: xác định phạm vi, sửa nguồn upstream và xử lý dữ liệu đã gửi. [Manage Sensitive Logs Data Access](https://docs.datadoghq.com/logs/guide/manage-sensitive-logs-data-access/).

Hồ sơ cần phân biệt:

```text
Dữ liệu tương lai:
Đã sửa nguồn/rule từ thời điểm nào, phạm vi nào.

Dữ liệu lịch sử:
Cửa sổ, nơi lưu và nhóm có thể đã nhận.

Credentials nếu có:
Theo quy trình phản ứng và thay thế phù hợp.

Bản sao:
Notebook, export, incident hoặc hệ thống downstream.

Giới hạn:
Nguồn hoặc thời gian chưa xác định đầy đủ.
```

Không tự xóa hàng loạt dữ liệu hoặc đổi retention ngoài quyền được giao. Chọn cơ chế xử lý lịch sử theo khả năng sản phẩm và chính sách tổ chức.

Một access restriction có thể là biện pháp quản lý đọc, nhưng không tự thay thế xử lý credential đã lộ hoặc loại dữ liệu không cần thiết ở nguồn.

## 27. Theo dõi cơ chế xử lý mà không ghi lại dữ liệu gốc

Có thể quan sát:

- Rule/config version đang áp dụng.
- Số events qua source hoặc pipeline.
- Số match theo loại rule phù hợp.
- Tỷ lệ parse lỗi.
- Volume bị loại theo nhóm đã định.
- Độ trễ hoặc tài nguyên của tầng xử lý.
- Nguồn có dữ liệu nhưng không qua rule kỳ vọng.
- Correlation fields còn hoạt động.

Không log “giá trị trước khi che” để debug chính rule che dữ liệu. Dùng marker tổng hợp và metadata kết quả.

Một match count giảm có thể có nhiều lý do:

| Khả năng | Cách kiểm tra |
| --- | --- |
| Nguồn đã sửa, không còn gửi dữ liệu | So output nguồn và workload |
| Rule không còn match format mới | Thử bộ mẫu biến thể |
| Pipeline/source không còn hoạt động | Xem traffic và collector health |
| Filter đổi | Kiểm tra scope cấu hình |
| Dữ liệu được gửi qua đường khác | Kiểm kê routing |

Không dùng chỉ số thấp làm bằng chứng duy nhất rằng hệ thống sạch hơn.

## 28. Chi phí cần được đọc theo nơi xử lý

Một thay đổi có thể giảm payload mà không giảm mọi khoản usage. Ví dụ, Exclude Attribute Processor không giảm metering ingest theo tài liệu của nó vì xử lý xảy ra sau điểm tính đó.

Các loại chi phí cần xem:

| Lớp | Điều có thể thay đổi |
| --- | --- |
| Ứng dụng | Lượng serialization, IO và log volume |
| Agent | CPU của regex, lượng gửi trên đường đó |
| Pipeline trong môi trường | Tài nguyên worker và throughput |
| Cloud scanning | Phạm vi dữ liệu được quét theo cấu hình sản phẩm |
| Index/archive | Lượng dữ liệu lưu và chính sách tương ứng |
| Vận hành | Thời gian điều tra nếu dữ liệu bị mất hoặc khó nối |

Không suy “đã bỏ field nên hóa đơn ingest chắc chắn giảm”. Đối chiếu điểm metering và output thực tế của đường đang dùng.

Mục tiêu chính của xử lý dữ liệu là nội dung đúng với nhu cầu. Tối ưu chi phí nên đi cùng khả năng quan sát, không làm mất tín hiệu chỉ để volume thấp hơn.

Một log ngắn hơn nhưng thiếu error type có thể khiến đội tốn nhiều thời gian hơn khi sự cố xảy ra.

## 29. Phân công quyền và trách nhiệm

Một mô hình của đội:

| Trách nhiệm | Nội dung |
| --- | --- |
| Chủ sở hữu ứng dụng | Chọn trường logging và sửa nhánh code |
| Nhóm Agent/collection | Áp rule đúng source và vận hành collector |
| Chủ sở hữu pipeline | Scope, processor order và destinations |
| Data owner | Mục tiêu giữ/loại/che và xử lý lịch sử |
| Người điều tra | Xác nhận dữ liệu vẫn đủ để tìm lỗi |
| Người quản lý quyền | Quyền sửa rule, đọc dữ liệu và unmask nếu có |

Không bắt buộc mỗi dòng là một team riêng. Điều cần là có người chịu trách nhiệm cho từng ranh giới.

Quyền sửa một rule xử lý có thể thay đổi dữ liệu được giữ hoặc gửi. Vì vậy, cấu hình cần có owner và cách theo dõi thay đổi phù hợp.

Nếu một service mới tự thêm field hoặc đổi logger, quy trình phát triển cần xem lại contract logging. Một rule trung tâm không thể hiểu mọi thay đổi nghiệp vụ mà không có thông tin từ ứng dụng.

## 30. Mẫu hồ sơ hoàn tất

```text
Mục tiêu:
Dữ liệu nào cần không ghi, xóa hoặc che, để đáp ứng công việc nào?

Nguồn và đường đi:
Ứng dụng → file/stdout → collector → pipeline → destinations.
Liệt kê đường bypass nếu có.

Contract:
Field được giữ, field bị bỏ, loại event bị loại.

Cơ chế:
Tên action cụ thể và engine/config áp dụng.
Không dùng từ mask chung nếu ngữ nghĩa khác nhau.

Ranh giới:
Trước logger, trước egress hay sau ingest.

Xác minh:
Markers, output trước/sau, cấu trúc log và correlation.

Dữ liệu cũ:
Phạm vi lịch sử và cách xử lý theo quy trình.

Vận hành:
Owner, version cấu hình, điều kiện xem lại, cách theo dõi.

Giới hạn:
Format, source hoặc destination chưa được kiểm tra.
```

Một hồ sơ tốt không cần chứa chính giá trị nhạy cảm. Tên field, marker tổng hợp và kết quả đủ để người tiếp nhận hiểu cơ chế.

## 31. Bài thực hành với một nguồn log học tập

### Bước 1: Viết contract logging

Chọn một event lỗi. Liệt kê trường kỹ thuật cần giữ và trường không cần ghi. Dùng pseudocode hoặc logger của môi trường thử được phép.

### Bước 2: Tạo dữ liệu tổng hợp

Dùng markers như `demo_secret_AB12CD34`, một field body và một trace ID giả phù hợp mục tiêu. Không dùng credential thật.

### Bước 3: Thử ở ứng dụng

Xác nhận nhánh thành công, lỗi và exception không serialize nguyên request ngoài ý định. So output với contract.

### Bước 4: Thử Agent trên đúng source

Dùng rule mask hoặc exclusion theo mục tiêu. Xác nhận cấu hình được nạp, event kiểm soát vẫn tới và marker được xử lý.

### Bước 5: Thử pipeline

Nếu dùng attribute removal, kiểm tra field bị xóa và các bản sao còn lại. Nếu dùng scanner, kiểm tra scope, action và biến thể format.

### Bước 6: Kiểm tra kết quả quan sát

Log vẫn parse được; service/env/version, thời gian, error type và định danh cần thiết còn đúng. Dashboard hoặc correlation liên quan vẫn có dữ liệu theo kỳ vọng.

### Bước 7: Ghi ranh giới đã đạt

Nêu rõ dữ liệu không được tạo, không được gửi qua Agent hay chỉ được xử lý sau ingest. Nếu file gốc còn marker, ghi đúng thực tế.

### Bước 8: Viết hồ sơ

Dùng mẫu contract, đường đi, bằng chứng và giới hạn. Nếu có dữ liệu lịch sử, lập đầu việc riêng theo quyền của đội.

Sản phẩm là một đường xử lý nhỏ đã được kiểm chứng bằng dữ liệu tổng hợp, không phải một lời hứa “mọi dữ liệu nhạy cảm đã được che”.

## 32. Những cách hiểu cần điều chỉnh

| Cách hiểu | Điều cần phân biệt |
| --- | --- |
| “Explorer đã sạch nên dữ liệu chưa rời nguồn” | Cloud processing xảy ra sau khi dữ liệu được gửi |
| “Agent che xong thì file gốc cũng sạch” | Xử lý đường gửi khác với output đã ghi |
| “Xóa attribute là xóa mọi bản sao” | Message, raw copy, tags và telemetry khác cần xem riêng |
| “Filter scanner sẽ drop events ngoài filter” | Phạm vi scan khác với routing/drop |
| “Mask luôn không thể xem lại” | SDS mask có cơ chế unmask theo quyền |
| “Hash luôn là dữ liệu vô danh” | Còn liên kết và khả năng đoán theo ngữ cảnh |
| “Regex nào cũng dùng được ở mọi lớp” | Engine và escaping có thể khác |
| “Global rule luôn cộng với rule integration” | Kiểm tra hành vi override của Agent |
| “Không tìm thấy marker là đã đạt” | Cần event kiểm soát, dữ liệu sống và output còn cấu trúc |
| “Sampling phát hiện nghĩa là đã redact mọi event” | Phát hiện trên mẫu khác với xử lý toàn phạm vi |
| “Rule mới sửa luôn dữ liệu cũ” | Lịch sử và bản sao là phạm vi riêng |
| “Bỏ log lỗi là cách bảo vệ dữ liệu tốt nhất” | Giữ tín hiệu cần thiết, loại nội dung không cần |
| “Bỏ field ở cloud luôn giảm ingest cost” | Xem vị trí xử lý và metering |
| “Logs sạch thì traces cũng sạch” | Kiểm tra từng đường telemetry |

Che hoặc loại dữ liệu đạt mục đích khi đội biết giá trị được xử lý ở đâu, output nào đã được kiểm tra và thông tin kỹ thuật nào vẫn còn để điều tra. Chọn trường tại ứng dụng, dùng Agent đúng source và dùng pipeline đúng ranh giới giúp tạo một cơ chế rõ ràng, có thể duy trì khi hệ thống thay đổi.
