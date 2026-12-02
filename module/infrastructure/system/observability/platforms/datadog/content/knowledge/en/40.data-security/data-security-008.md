# Bảo vệ secrets, debug snapshots và dữ liệu Session Replay

## 1. Mục tiêu: điều tra được lỗi mà không thu thập dư dữ liệu

Một request lỗi có thể để lại log, span, snapshot biến trong bộ nhớ và bản ghi tương tác trên trình duyệt. Các tín hiệu đó giúp tìm lỗi và độ trễ, nhưng cũng có thể chứa token, mật khẩu, thông tin khách hàng hoặc nội dung nghiệp vụ không cần cho điều tra.

Bài thuộc chương **Bảo mật dữ liệu** của module Datadog, tập trung vào ba nhóm:

- **Secrets**: thông tin xác thực hoặc giá trị có thể dùng để truy cập hệ thống.
- **Debug snapshots**: trạng thái biến và ngữ cảnh thực thi thu trong lúc chạy.
- **Session Replay**: dữ liệu dùng để dựng lại tương tác giao diện.

Mục tiêu là chọn đúng dữ liệu cần quan sát, đặt biện pháp bảo vệ đúng chỗ, kiểm chứng bằng dữ liệu giả và biết xử lý khi dữ liệu nhạy cảm đã đi vào telemetry.

Sau bài học, bạn cần phân biệt được:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Có cần thu giá trị gốc không? | Quyết định tại thiết kế instrumentation |
| Giá trị bị xử lý ở đâu? | Trước upload hay sau khi tới Datadog |
| Ai có thể xem hoặc khôi phục? | Quyền đọc và khả năng unmask của từng cơ chế |
| Dữ liệu đã thu được lưu ở đâu? | Sản phẩm, bản sao và đường chia sẻ |
| Khi phát hiện lộ dữ liệu phải làm gì? | Ngăn phát sinh, thu hồi secret, xử lý dữ liệu tồn tại |

Tên hệ thống, người dùng, marker và số liệu dưới đây là **ví dụ giả lập**. Tính năng được đối chiếu với tài liệu Datadog ngày 29/11/2026; cần kiểm tra SDK, runtime, site và cấu hình thực tế trước khi áp dụng.

## 2. Lập bản đồ dữ liệu nhạy cảm trước khi bật thêm thu thập

Một giá trị có thể xuất hiện ở nhiều nơi:

```mermaid
flowchart LR
    A["Request hoặc tương tác người dùng"] --> B["Logs"]
    A --> C["APM traces"]
    A --> D["Debug snapshots"]
    A --> E["RUM events"]
    A --> F["Session Replay"]
    B --> G["Truy vấn, dashboard, thông báo, bản sao"]
    C --> G
    D --> G
    E --> G
    F --> G
```

Sơ đồ minh họa các đường cần xem xét. Không phải ứng dụng nào cũng gửi đủ mọi loại tín hiệu.

Phân loại dữ liệu trong ứng dụng giả lập:

| Nhóm | Ví dụ | Cách xử lý cần cân nhắc |
| --- | --- | --- |
| Credential | Access token, refresh token, private key, mật khẩu | Tránh thu giá trị gốc; có kế hoạch thu hồi nếu lộ |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, định danh người dùng | Chỉ thu phần cần thiết; bảo vệ theo mục đích |
| Nội dung nghiệp vụ | Ghi chú khách hàng, tài liệu, số dư | Xác định nhu cầu quan sát và người được xem |
| Ngữ cảnh kỹ thuật | Service, env, version, error code | Giữ để điều tra nhưng kiểm tra giá trị có bị dùng sai không |
| Dữ liệu dẫn xuất | Hash, mã rút gọn, nhóm phân loại | Đánh giá khả năng liên kết và thông tin còn lộ |

Không phải mọi chuỗi tên “token” có cùng chức năng. RUM client token được thiết kế để xuất hiện ở phía client và dùng cho gửi dữ liệu tới ứng dụng RUM; nó khác credential đọc hoặc quản lý API phía server. Vẫn cần quản lý việc sử dụng và tránh nhầm lẫn credential. [RUM client token](https://docs.datadoghq.com/data_security/real_user_monitoring/#client-token)

Trong sổ dữ liệu, ghi cả **nơi phát sinh**, **nguồn telemetry**, **nơi xử lý**, **người được xem** và **người chịu trách nhiệm**. Một chính sách chỉ bảo vệ log không tự chứng minh snapshot hoặc replay chứa cùng giá trị đã được bảo vệ.

## 3. Giảm dữ liệu ngay từ cách viết log và instrumentation

Trước khi thêm bộ lọc, xem có thể bỏ giá trị nhạy cảm khỏi dữ liệu chẩn đoán hay không. Khi điều tra một lỗi xác thực, thường cần biết bước nào thất bại, loại credential, mã lỗi và thời gian; không nhất thiết cần toàn bộ credential.

Ví dụ log thiết kế kém:

```text
Login failed: request=<toàn bộ request>, credentials=<toàn bộ object>
```

Ví dụ cấu trúc tự soạn cho ứng dụng giả:

```json
{
  "event": "auth.validation_failed",
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "reason_code": "TOKEN_EXPIRED",
  "credential_kind": "access_token",
  "trace_reference": "TRACE-LAB-001",
  "duration_ms": 12
}
```

Mẫu không chứa credential gốc. `trace_reference` là tên minh họa, không phải hướng dẫn thay các trường correlation chuẩn của Datadog.

Một nguyên tắc thiết kế thực hành là xây object chẩn đoán từ các trường đã chọn:

```text
diagnostic = {
  operation,
  reason_code,
  attempt_number,
  dependency_name,
  elapsed_ms
}

Không đưa toàn bộ request, session, account hoặc secret container
vào diagnostic chỉ để tiện xem khi lỗi.
```

Cách chọn trường giúp hiểu dữ liệu trước khi gửi. Bộ lọc theo pattern vẫn có thể cần để xử lý các đường phát sinh ngoài dự kiến, nhưng không nên là lý do tiếp tục xuất toàn bộ object chứa secret.

Cũng kiểm tra exception message, URL, query string, header, tên action và thuộc tính tùy chỉnh. Một giá trị được bỏ khỏi body vẫn có thể xuất hiện trong thông báo lỗi hoặc đường dẫn.

## 4. Phân biệt các điểm bảo vệ trên đường đi dữ liệu

| Điểm bảo vệ | Mục đích | Giới hạn cần nhớ |
| --- | --- | --- |
| Tại ứng dụng hoặc SDK | Không tạo telemetry chứa dữ liệu dư; scrub trước gửi khi có hỗ trợ | Cần kiểm tra từng đường instrumentation |
| Pipeline trong môi trường của bạn | Xử lý trước khi chuyển tới đích ngoài | Filter và thứ tự processor phải đúng |
| Datadog ingestion | Phát hiện hoặc xử lý phần khớp rule | Dữ liệu đã tới backend |
| Quyền đọc | Giới hạn ai xem dữ liệu đã thu | Không xóa giá trị đã ingest |
| Retention và deletion | Quản lý dữ liệu tồn tại theo vòng đời | Không thay cho thu hồi credential bị lộ |

Sensitive Data Scanner trong cloud xử lý dữ liệu sau khi dữ liệu rời môi trường của bạn. Cơ chế scanner trong Observability Pipelines có thể xử lý logs trong môi trường trước khi chuyển đi. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

Với pipeline, chỉ event khớp filter của processor mới được scan; event không khớp vẫn đi tiếp tới bước sau. Do đó phải kiểm tra phạm vi filter, không chỉ kiểm tra rule có tồn tại. [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/)

Trong Session Replay, dữ liệu đã mask không được thu ở dạng gốc để gửi lên và masking không thể đảo ngược. Cách đó khác hành động Mask của Sensitive Data Scanner có khả năng unmask bằng quyền tương ứng. [Replay privacy](https://docs.datadoghq.com/session_replay/privacy_options/)

Không dùng từ “masked” một mình trong hồ sơ. Hãy ghi tên cơ chế, vị trí xử lý và có thể khôi phục giá trị hay không. Hai màn hình cùng hiển thị dấu che có thể đại diện cho hai mức bảo vệ khác nhau.

## 5. Debug snapshots chứa những gì cần quan tâm

Live Debugger thu ngữ cảnh thực thi, giá trị biến và tham số tại logpoint mà không dừng ứng dụng. Logpoint hết hiệu lực khi Debug Session kết thúc; Dynamic Instrumentation còn có spans, tags và metrics tồn tại đến khi bị tắt. Hai sản phẩm dùng chung công nghệ instrumentation nhưng có vòng đời khác. [Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/)

Các quyền hiện có gồm `live_debugger_read`, `live_debugger_write` và `live_debugger_redaction_write`; quyền cuối dùng để đổi redaction mode. Runtime, SDK, Agent và site phải đáp ứng điều kiện hỗ trợ. [Live Debugger permissions](https://docs.datadoghq.com/tracing/live_debugger/#permissions)

Một object được capture có thể chứa nhiều hơn giá trị bạn đang quan tâm:

```text
CheckoutContext
  ├─ operation
  ├─ retryCount
  ├─ customerProfile
  ├─ authorization
  ├─ paymentSession
  └─ privateMemo
```

Nếu câu hỏi chỉ là “retryCount có tăng sai không?”, capture toàn bộ CheckoutContext làm tăng phạm vi dữ liệu cần bảo vệ. Có thể bắt đầu bằng trường hoặc điều kiện nhỏ hơn, tùy khả năng SDK và logpoint hiện hành.

Hết hạn một logpoint nghĩa là ngừng cơ chế thu đó theo vòng đời của nó. Điều này không tự chứng minh các snapshot hoặc log đã upload trước đó đã được xóa. Hồ sơ thực hành cần tách thời điểm ngừng thu với việc quản lý dữ liệu đã tồn tại.

Trước tạo Debug Session, ghi:

| Nội dung | Ví dụ giả lập |
| --- | --- |
| Câu hỏi | Vì sao retry tăng từ 1 lên 4? |
| Phạm vi | Checkout trong env lab, version lab-v1 |
| Dữ liệu cần | Retry count, branch, reason code |
| Dữ liệu tránh thu | Credential, profile đầy đủ, ghi chú |
| Thời hạn | Đủ cho ca thử đã định nghĩa |
| Người theo dõi | Chủ ứng dụng trong buổi thực hành |
| Tiêu chí dừng | Đã trả lời câu hỏi hoặc cần đổi hướng |

## 6. Redaction theo identifier và type

Live Debugger có rule theo identifier và type xử lý trong hạ tầng trước upload; Sensitive Data Scanner của cloud xử lý sau upload. SDK có danh sách identifier nhạy cảm mặc định và có thể bổ sung cấu hình ở **môi trường ứng dụng**, không phải chỉ ở Agent. [Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/)

Ví dụ cấu hình minh họa theo tài liệu, cần kiểm tra hỗ trợ của SDK đang dùng:

```text
DD_DYNAMIC_INSTRUMENTATION_REDACTED_IDENTIFIERS=customerEmail,resetCode,privateMemo
DD_DYNAMIC_INSTRUMENTATION_REDACTED_TYPES=com.example.auth.SecretBundle
```

Type redaction có thể chặn upload nội dung type đã chọn và ngăn đặt probe trong class được redact. Các lựa chọn loại trừ identifier khỏi danh sách mặc định cần được đánh giá vì có thể làm hiện lại giá trị trước đó được bảo vệ. [Identifier và type rules](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/)

Các tên trong ví dụ là tự đặt. Cấu hình chỉ có tác dụng khi khớp cấu trúc và runtime thực tế.

Bộ thử tự soạn:

| Vị trí giá trị giả | Điều cần xác nhận |
| --- | --- |
| Tham số tên resetCode | Có được scrub theo identifier không? |
| Local variable cùng tên | Cơ chế có áp dụng ở vị trí này không? |
| Field privateMemo trong object | Có bị lộ qua cách hiển thị object khác không? |
| Object thuộc SecretBundle | Type có khớp tên và được xử lý không? |
| Chuỗi secret đặt ở tên trung tính payload | Identifier rule có đủ hay cần giảm capture hoặc lớp khác? |

Không đổi tên biến để né redaction nhằm làm bài debug dễ hơn. Nếu redaction làm thiếu ngữ cảnh, hãy tìm dấu hiệu thay thế như mã lý do, loại giá trị, trạng thái xử lý hoặc số lần thử.

Một tên biến trung tính có thể vẫn chứa secret; một giá trị số có thể vẫn là mã nhạy cảm. Việc dữ liệu không khớp một tên phổ biến không có nghĩa dữ liệu đó phù hợp để thu.

## 7. Strict Mode và Targeted Mode không thay cho phân loại dữ liệu

Live Debugger hiện có Strict Mode, chỉ giữ hiển thị số và Boolean, và Targeted Mode, xử lý các pattern nhạy cảm cùng phát hiện secret có entropy cao. Mode không thể tắt hoàn toàn; đổi mode cần quyền riêng. [Mode-based redaction](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/#mode-based-redaction)

Chọn mode theo câu hỏi điều tra và yêu cầu dữ liệu của môi trường, sau đó kiểm chứng bằng mẫu. Không tự hạ mức bảo vệ chỉ vì một giá trị trong snapshot bị che.

| Câu hỏi điều tra giả lập | Dữ liệu có thể đủ |
| --- | --- |
| Có đi vào nhánh retry không? | Boolean hoặc nhãn nhánh không nhạy cảm |
| Retry có vượt giới hạn không? | Số lần thử và ngưỡng |
| Credential có hết hạn không? | Kết quả validation và reason code |
| Object có được tạo không? | Trạng thái tồn tại hoặc loại object |
| Dependency nào lỗi? | Tên dependency đã được phép thu |

Strict Mode giữ số và Boolean không có nghĩa mọi giá trị số đều vô hại. Một mã định danh tài khoản, số dư hoặc mã khôi phục có thể ở dạng số. Với dữ liệu như vậy, vẫn phải giảm capture và kiểm tra quy tắc phù hợp.

Targeted Mode không tạo ra bảo đảm mọi secret với mọi định dạng đều được nhận diện. Bộ thử cần gồm giá trị giả có tên trường lạ, lồng trong object và xuất hiện trong message. Những trường hợp không được xử lý phải được ghi thành khoảng trống cụ thể.

## 8. Thiết kế một phiên debug có phạm vi và điểm dừng

Một phiên debug cần một câu hỏi, một phạm vi và một điều kiện hoàn tất. Bật thu biến rộng trong thời gian dài làm khó xác định dữ liệu nào thực sự cần cho điều tra.

Ví dụ kế hoạch tự soạn:

```text
Câu hỏi: Tại sao checkout retry lần thứ tư?
Môi trường: lab
Service: checkout-api
Version: lab-v1
Điểm quan sát: Nhánh quyết định retry
Giá trị cần: attempt, maxAttempts, reasonCode
Giá trị tránh thu: request đầy đủ, auth context, customer profile
Điều kiện: Chỉ ca thử có marker LAB-RETRY-CASE
Người theo dõi: Chủ buổi thực hành
Điểm dừng: Có đủ ví dụ để xác định điều kiện nhánh
```

Không dùng một điều kiện có secret thật trong cấu hình logpoint. Điều kiện cũng là nội dung cần được quản lý và có thể xuất hiện trong lịch sử cấu hình.

Trình tự thực hành đề xuất:

1. Kiểm tra runtime, SDK, mode và các rule đang có.
2. Tạo dữ liệu giả cho ca lỗi.
3. Bắt đầu với dữ liệu nhỏ đủ trả lời câu hỏi.
4. Quan sát cả thông tin cần và dấu hiệu thu dư.
5. Dừng nếu thấy dữ liệu ngoài phạm vi hoặc tác động không mong muốn.
6. Kết thúc thu khi đã trả lời câu hỏi.
7. Ghi dữ liệu đã tạo, nơi lưu và phần cần xử lý tiếp.

Sổ kết thúc phiên:

| Mục | Nội dung cần ghi |
| --- | --- |
| Điều đã biết | Nhánh nào khiến retry vượt dự kiến |
| Bằng chứng | Liên kết được phép và đoạn mô tả tối thiểu |
| Phạm vi dữ liệu | Loại snapshot hoặc log đã tạo |
| Redaction | Cơ chế và kết quả kiểm tra bằng marker giả |
| Trạng thái logpoint | Đã ngừng hoặc hết phiên theo xác nhận |
| Dữ liệu tồn tại | Retention, quyền và nhu cầu xử lý tiếp |
| Người chịu trách nhiệm | Người đóng phiên và chủ dữ liệu |

Đừng dán nguyên snapshot vào kênh chung để chứng minh đã tìm thấy lỗi. Có thể mô tả “attempt vượt maxAttempts tại nhánh X” và dẫn tới nguồn có quyền phù hợp.

## 9. Exception Replay cũng cần nằm trong bản đồ thu thập

Exception Replay thu stack trace, ngữ cảnh và giá trị biến quanh exception rồi đưa vào Error Tracking. Tài liệu hiện mô tả hỗ trợ theo runtime và SDK, có trường hợp bật mặc định khi đủ điều kiện. Sản phẩm áp dụng cho exception từ APM, không phải mọi lỗi logs hoặc RUM. [Exception Replay in Error Tracking](https://docs.datadoghq.com/error_tracking/backend/exception_replay/)

Điều này có nghĩa bản đồ dữ liệu cần xem cả nguồn thu tự động quanh exception, không chỉ các logpoint do người dùng chủ động tạo.

Tình huống giả lập:

```text
Phương thức validatePayment nhận:
- request metadata
- retry state
- secret container
- customer note

Exception xảy ra trong validatePayment.
Câu hỏi bảo vệ:
- Những biến nào có thể được snapshot?
- Identifier/type rule có khớp secret container không?
- Exception message có tự chứa giá trị gốc không?
- Ai có quyền mở dữ liệu chẩn đoán của issue?
```

Tài liệu Exception Replay liên hệ cơ chế scrubbing với công nghệ instrumentation tương ứng. Cần đối chiếu thiết lập theo SDK thực tế thay vì sao chép cấu hình của ngôn ngữ khác. [Sensitive data trong Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/)

Trong buổi thực hành, tạo exception bằng object giả. Không dùng credential production để kiểm tra cơ chế redact. Nếu không có snapshot, kiểm tra enablement, điều kiện hỗ trợ, thời gian và dữ liệu được giữ trước khi kết luận redaction đã hoạt động.

Việc không nhìn thấy marker trong một snapshot không chứng minh marker đã bị scrub nếu snapshot chưa từng được tạo. Cần có một trường chẩn đoán không nhạy cảm đi kèm để xác nhận đúng ca thử đã được quan sát.

## 10. Session Replay trên Browser: mặc định và ngoại lệ nhỏ

Với Browser SDK, `defaultPrivacyLevel` hỗ trợ các mức như `mask`, `mask-user-input`, `allow`; tài liệu hiện ghi mặc định là `mask`. Chỉ che input không có nghĩa che mọi text được render ở nơi khác. Có thể đặt privacy cho từng HTML element bằng thuộc tính hoặc class. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/)

Ví dụ phần cấu hình cần ghép vào cấu hình RUM Browser đã có:

```javascript
const replayPrivacyOptions = {
  defaultPrivacyLevel: 'mask',
  enablePrivacyForActionName: true
};
```

Mẫu tập trung vào privacy, không phải cấu hình SDK đầy đủ. Cần đối chiếu phiên bản và cách tích hợp của ứng dụng.

Ví dụ HTML giả:

```html
<section data-dd-privacy="hidden">
  <p>Hồ sơ khách hàng giả</p>
  <p>LAB-PRIVATE-NOTE-001</p>
</section>

<button data-dd-privacy="allow"
        data-dd-action-name="Submit checkout">
  Xác nhận
</button>
```

Trong ví dụ, vùng hồ sơ cần được ẩn; phần được cho phép là nội dung tĩnh đã chọn. Không gắn `allow` lên một container lớn chứa nội dung động mà chưa kiểm tra.

`hidden` thay phần tử bằng một vùng che; `enablePrivacyForActionName` dùng cùng mức `mask` để bảo vệ tên action mặc định, có tương tác với các override. [Element và action privacy](https://docs.datadoghq.com/session_replay/privacy_options/)

Các giá trị nhạy cảm thường không chỉ nằm trong input:

| Vị trí giao diện | Ca thử cần có |
| --- | --- |
| Ô nhập | Nhập marker rồi gửi form |
| Text sau submit | Marker xuất hiện trong kết quả hoặc thông báo lỗi |
| Modal | Mở chi tiết hồ sơ sau khi trang đã chạy |
| Tooltip hoặc menu | Nội dung chỉ xuất hiện sau tương tác |
| Nội dung lazy load | Dữ liệu thêm vào DOM sau khi bắt đầu phiên |
| Ảnh hoặc canvas | Kiểm tra kiểu nội dung ứng dụng thực sự dùng |
| Nút có text động | Xem action name có vô tình chứa dữ liệu người dùng không |

Không áp dụng nguyên cấu hình Browser cho Mobile hoặc Electron. Mỗi SDK có API và giới hạn riêng; chọn đúng phần tài liệu của nền tảng đang dùng.

## 11. RUM metadata phải được kiểm tra riêng với replay

Một vùng trong replay đã che vẫn có thể đi kèm RUM event chứa URL, tên action, lỗi hoặc custom context cần xem xét riêng. Cần đặt phép kiểm tra cho từng nguồn, không dùng một hình replay để đại diện cho mọi telemetry.

Browser RUM cung cấp `beforeSend` để xem, thay đổi các thuộc tính được hỗ trợ hoặc bỏ một số event trước khi gửi. Phải đối chiếu danh sách trường được sửa và quy tắc của SDK. [Enrich and control Browser RUM data](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/)

Kế hoạch kiểm soát tự soạn:

```text
URL:
- Tránh đưa credential vào URL ngay từ thiết kế.
- Kiểm tra view URL, resource URL và referrer theo dữ liệu thực tế.

Action:
- Dùng tên ổn định mô tả thao tác.
- Tránh dùng email hoặc giá trị người dùng nhập làm tên action.

Error:
- Tránh nối secret hoặc toàn bộ response vào error message.

Context:
- Chọn các trường cần cho điều tra.
- Không gán toàn bộ user profile hoặc session object vào context.
```

Mẫu tên action phù hợp cho bài tập: `Submit checkout`, `Open payment form`, `Retry request`. Một tên như `Submit order for <email>` tạo thêm nơi chứa thông tin người dùng mà thường không cần cho việc đếm thao tác.

`beforeSend` trong tài liệu trên xử lý RUM events. Không coi việc đã sửa callback là bằng chứng riêng rằng DOM được record trong Session Replay đã được bảo vệ; replay cần kiểm tra bằng cơ chế privacy của nó.

Bộ kiểm chứng nên mở cả:

- Replay của ca thử.
- RUM view, action, error và resource liên quan khi có.
- Logs hoặc spans được liên kết nếu ứng dụng có gửi.
- Các thuộc tính tùy chỉnh do nhóm tự thêm.

RUM có các lựa chọn cấu hình thu thập và quyền xem riêng; việc thêm tên hoặc email vào user context là lựa chọn của ứng dụng, không phải điều bắt buộc để quan sát phiên. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/)

## 12. Sensitive Data Scanner: chọn đúng phạm vi và hành động

Sensitive Data Scanner có thể phát hiện và xử lý dữ liệu theo rule; cloud scanner hỗ trợ các phần dữ liệu khác nhau theo sản phẩm. Logs gồm message và attributes, trong khi APM/RUM được mô tả theo span hoặc event attribute values. Không giả định một rule cho Logs cũng đã quét mọi payload của mọi sản phẩm. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

Các hành động cần phân biệt:

| Hành động | Ý nghĩa cần hiểu khi thiết kế |
| --- | --- |
| Redact | Thay toàn bộ phần khớp bằng giá trị đã chọn |
| Partially redact | Chỉ che một phần giá trị |
| Hash | Thay bằng định danh dẫn xuất không đảo ngược theo cơ chế được mô tả |
| Mask | Có khả năng xem lại bằng quyền unmask tương ứng |

Người có `data_scanner_unmask` có thể xem giá trị đã Mask. Datadog không khuyến nghị Mask cho credentials nếu không có kế hoạch xử lý và thay credential lộ. Sampling để scan không cho phép chọn hành động obfuscate; muốn xử lý phần khớp phải cấu hình phạm vi scan phù hợp. [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/)

Một setup cần trả lời:

```text
Nguồn dữ liệu nào được scan?
Filter của group có khớp các event cần bảo vệ không?
Rule nhận diện pattern nào?
Rule áp dụng cho field nào?
Hành động gì xảy ra khi khớp?
Dữ liệu không khớp hoặc không được scan đi đâu?
Ai có thể sửa rule hoặc unmask?
Marker giả nào chứng minh từng trường hợp?
```

Không dùng “đã phát hiện” thay cho “đã xử lý”. Một rule chỉ gắn dấu phát hiện hoặc chỉ scan mẫu có thể cung cấp cảnh báo mà không làm thay đổi giá trị gốc.

Hash cũng cần được đánh giá theo mục tiêu. Dù không đọc lại giá trị gốc bằng thao tác đảo ngược của cơ chế, một mã ổn định có thể vẫn cho phép liên kết nhiều sự kiện. Hãy ghi đó là dữ liệu dẫn xuất cần quản lý, không tự coi mọi hash là dữ liệu vô danh.

Regex cho marker giả giúp kiểm tra pipeline, nhưng không chứng minh rule đã bao phủ mọi secret thật. Rule thực tế cần bộ ca đại diện, sai định dạng, lồng field và trường hợp gần giống nhưng không nhạy cảm.

## 13. Quyền đọc, quyền cấu hình và vòng đời dữ liệu

Phân tách người có nhu cầu đọc thông tin chẩn đoán với người có thể bật thu thập hoặc giảm redaction. RUM có quyền xem replay riêng; Live Debugger có quyền ghi và quyền đổi redaction mode; Sensitive Data Scanner có quyền quản lý rule và unmask. Đối chiếu danh mục quyền hiện hành khi gán role. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Ma trận nhu cầu giả lập:

| Vai trò công việc | Nhu cầu | Phần cần cân nhắc riêng |
| --- | --- | --- |
| Kỹ sư trực checkout | Xem dữ liệu lỗi được giao | Raw snapshot, replay hoặc unmask có thực sự cần không |
| Chủ ứng dụng | Quản lý instrumentation của ứng dụng | Thay cấu hình có làm tăng dữ liệu thu không |
| Chủ nền tảng | Quản lý pipeline và quyền | Phạm vi ảnh hưởng nhiều service |
| Nhóm xử lý sự cố dữ liệu | Đánh giá phạm vi và khắc phục | Quyền cần có thời hạn và bằng chứng |
| Người xem dashboard chung | Thông tin vận hành tổng quan | Có cần log/snapshot chi tiết không |

Cần xem cả dashboard, notebook, thông báo, file export và ảnh chụp. Sao chép snapshot vào một tài liệu rộng quyền có thể tạo đường truy cập ngoài cấu hình ban đầu.

Retention là một quyết định về thời gian dữ liệu tồn tại; permission là quyết định ai xem được trong thời gian đó. Khi giảm retention hoặc quyền, không tự suy rằng mọi bản sao đã được xử lý.

Với buổi thực hành, ghi nơi tạo dữ liệu giả, thời hạn cần giữ và người đóng phiên. Với hệ thống thật, đối chiếu retention theo sản phẩm cùng các yêu cầu của tổ chức; không áp dụng một thời hạn mặc định cho mọi loại dữ liệu.

## 14. Bộ thử bằng marker giả

Dùng marker chỉ dành cho kiểm tra, không có quyền truy cập bất kỳ hệ thống nào. Mục tiêu là nhận diện đường đi của dữ liệu, không thử bằng secret production.

Bộ dữ liệu tự soạn:

```text
Secret giả:       LAB_SECRET_Q7W8E9R0
Email giả:        replay-lab@example.invalid
Ghi chú giả:      LAB_PRIVATE_NOTE_001
Mã định danh giả: 70000042
Trường kỹ thuật:  attempt=4, maxAttempts=3
```

Một regex chỉ phục vụ thử đường xử lý marker có thể là:

```text
LAB_SECRET_[A-Z0-9]{8}
```

Rule này không phải bộ phát hiện secret tổng quát. Khớp marker chỉ chứng minh đường dữ liệu và hành động đã chọn trong ca thử.

Ma trận kiểm chứng:

| Ca | Nơi đặt marker | Điều cần quan sát |
| --- | --- | --- |
| D1 | Biến tên resetCode | Identifier redaction có xử lý không |
| D2 | Field của SecretBundle | Type redaction có khớp không |
| D3 | Biến tên payload | Phát hiện khoảng trống của rule theo tên |
| D4 | Exception message giả | Message có tạo đường chứa dữ liệu khác không |
| R1 | Input trên form | Replay có bảo vệ đúng không |
| R2 | Text lỗi sau submit | Nội dung render lại có còn lộ không |
| R3 | Modal lazy load | Privacy còn áp dụng sau khi DOM đổi không |
| R4 | URL hoặc action name giả | RUM metadata có được xử lý riêng không |
| L1 | Log message | Scanner có scan đúng source và field không |
| L2 | Nested attribute | Quy tắc có bao phủ field lồng không |
| N1 | Giá trị số giả | Có đang giả định mọi số đều an toàn không |
| A1 | Tài khoản giới hạn | Người không có nhiệm vụ có xem dữ liệu không |

Cần một trường kỹ thuật không nhạy cảm để xác nhận event đã được thu. Nếu cả marker lẫn trường kỹ thuật đều không xuất hiện, có thể ca thử chưa được record, không khớp query hoặc chưa được ingest.

Ghi expected trước actual:

```text
Ca: R2
Marker: LAB_PRIVATE_NOTE_001
Vị trí: Text lỗi sau submit
Expected replay: Không xuất hiện nội dung gốc.
Expected RUM metadata: Không chứa marker trong action/error/context.
Actual: Chưa kiểm tra trong ví dụ.
Bằng chứng: Chỉ điền sau khi thực sự quan sát.
```

Kiểm tra thêm dữ liệu hợp lệ gần giống để phát hiện che quá rộng. Ví dụ reason code hoặc tên dependency cần cho điều tra phải còn sử dụng được sau khi bổ sung rule.

## 15. Tình huống giả lập: replay đã che nhưng dữ liệu vẫn đi qua nguồn khác

Giả sử nhóm checkout thử một màn hình khôi phục phiên. Kết quả quan sát được dựng cho bài:

| Bằng chứng | Quan sát giả lập |
| --- | --- |
| E01 | Replay che vùng chứa LAB_PRIVATE_NOTE_001 |
| E02 | RUM error context vẫn có LAB_PRIVATE_NOTE_001 |
| E03 | Debug snapshot có field payload chứa secret giả |
| E04 | Biến resetCode đã được scrub |
| E05 | Một log hiển thị dấu Mask, tài khoản có quyền unmask xem lại được |
| E06 | Trường attempt và reason code vẫn đủ giúp tái hiện lỗi retry |

Cách đánh giá:

**E01 chỉ xác nhận một phần của replay.** Nó không chứng minh RUM error context đã được xử lý. E02 yêu cầu sửa nguồn tạo context hoặc cơ chế điều khiển event phù hợp.

**E04 không đại diện mọi tên biến.** E03 cho thấy secret giả còn tồn tại ở một field trung tính. Cần giảm capture, xem lại type chứa dữ liệu và kiểm tra lớp nhận diện giá trị, thay vì chỉ thêm một tên quen thuộc.

**E05 là khác biệt giữa che và loại bỏ giá trị gốc.** Với credential thật đã bị thu, việc một tài khoản đọc thông thường không thấy chưa giải quyết vòng đời credential.

**E06 là tiêu chí giữ giá trị điều tra.** Có thể loại bỏ các nội dung nhạy cảm mà vẫn giữ attempt, maxAttempts và reason code để giải thích lỗi.

Kế hoạch thay đổi tự soạn:

```text
1. Bỏ private note khỏi error context.
2. Không capture toàn bộ payload khi chỉ cần retry state.
3. Kiểm tra identifier và type rules bằng D1–D3.
4. Đánh giá lại hành động scanner cho loại credential.
5. Giữ replay privacy và thử thêm modal, text sau submit.
6. Chạy lại ca lỗi với dữ liệu giả.
7. Ghi dữ liệu đã thu trước thay đổi và nhu cầu xử lý riêng.
```

Không kết luận “đã sửa xong” ngay khi E01 trông đúng. Mỗi nguồn có một actual và một bằng chứng kiểm tra riêng.

## 16. Khi secret hoặc dữ liệu nhạy cảm đã đi vào telemetry

Tách ba việc: ngăn phát sinh thêm, xử lý quyền sử dụng secret và xử lý dữ liệu đã tồn tại.

| Mục tiêu | Công việc cần xác định |
| --- | --- |
| Ngăn phát sinh | Dừng đường capture không phù hợp, sửa log hoặc privacy, xác nhận bằng mẫu |
| Chấm dứt khả năng dùng secret | Thu hồi hoặc thay credential tại hệ thống phát hành |
| Giới hạn người tiếp cận | Kiểm tra quyền đọc, unmask và nơi chia sẻ |
| Xác định phạm vi | Nguồn, field, cửa sổ thời gian, các bản sao |
| Xử lý dữ liệu đã có | Theo cơ chế deletion và yêu cầu của sản phẩm |
| Xác nhận hoàn tất | Kiểm tra credential cũ, dữ liệu mới và phạm vi còn lại |

Với API/application key Datadog bị lộ, tài liệu hướng dẫn thu hồi, tạo key mới, cập nhật consumer và xem hoạt động liên quan; thứ tự cần xét tác động nếu consumer còn chưa rõ. Xóa một file công khai không chứng minh secret chưa bị lấy. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#what-to-do-if-an-api-or-application-key-was-exposed)

Với secret do hệ thống khác phát hành, thu hồi ở hệ thống đó theo quy trình của chủ sở hữu. Mask log hoặc hạn chế người xem không làm credential gốc hết hiệu lực.

Datadog có cơ chế xóa Logs với quyền phù hợp; dữ liệu sản phẩm khác cần đối chiếu quy trình và liên hệ Support theo tài liệu. Xóa một record không tự xóa dữ liệu dẫn xuất, ví dụ metric tạo từ log; dữ liệu đến trễ cũng cần xem xét. [Delete Data](https://docs.datadoghq.com/account_management/delete_data/)

Trước yêu cầu xóa, cần có phạm vi đủ chính xác:

```text
Sản phẩm:
Organization/site:
Service/env:
Từ–đến và timezone:
Query hoặc định danh dữ liệu:
Loại giá trị nhạy cảm:
Nguồn còn tiếp tục phát sinh không:
Bản sao hoặc dữ liệu dẫn xuất đã biết:
Người chịu trách nhiệm:
Cách xác nhận sau xử lý:
```

Không gửi secret nguyên vẹn trong ticket xử lý chỉ để tìm lại nó. Có thể dùng ID credential, dấu vết không nhạy cảm, loại field và phạm vi thời gian theo cách tổ chức cho phép.

Đối với dữ liệu replay, kiểm tra quy trình sản phẩm trước khi hứa có thể xóa một ứng dụng hoặc một phiên theo ý muốn. Khả năng xóa và phạm vi tác động cần được xác nhận, không suy từ cơ chế Logs.

Trong sự cố thật, bảo toàn bằng chứng tối thiểu cần cho điều tra theo quy trình tổ chức. Tránh tạo thêm bản sao rộng quyền của chính dữ liệu đang cần xử lý.

## 17. Quản lý thay đổi privacy và thu thập

Một thay đổi từ mask sang allow, bật Capture Variables hoặc thêm context vào RUM có thể làm tăng dữ liệu thu. Cần xem nó như thay đổi instrumentation có tác động tới dữ liệu và chi phí.

Mẫu yêu cầu tự soạn:

| Trường | Nội dung cần ghi |
| --- | --- |
| Câu hỏi cần trả lời | Điều gì đang thiếu trong điều tra |
| Phạm vi | Service/application, env, version, route hoặc màn hình |
| Dữ liệu bổ sung | Trường cụ thể thay vì “toàn bộ context” |
| Mức nhạy cảm | Secret, thông tin cá nhân, nghiệp vụ hoặc kỹ thuật |
| Lớp bảo vệ | Vị trí scrub, mode, privacy và quyền |
| Thời hạn | Khi nào ngừng hoặc đánh giá lại |
| Người chịu trách nhiệm | Chủ ứng dụng và chủ dữ liệu liên quan |
| Kiểm chứng | Marker giả và tiêu chí giá trị điều tra còn dùng được |
| Phục hồi | Cách ngừng thu hoặc quay lại cấu hình trước |

Một ngoại lệ cho phép xem nội dung tĩnh phải có phạm vi nhỏ. Khi component được tái sử dụng để hiển thị nội dung động, kiểm tra lại privacy của nó.

Khi nâng SDK hoặc đổi runtime, chạy lại bộ ca bảo vệ liên quan. Giá trị của phép kiểm tra nằm ở hành vi quan sát được trên phiên bản triển khai, không chỉ ở cấu hình được giữ nguyên trong source.

Các yếu tố chi phí cần cân nhắc cùng mục đích thu:

- Bao nhiêu request hoặc session nằm trong phạm vi.
- Snapshot hoặc log có tạo nhiều dữ liệu hơn dự kiến không.
- Scanner có scan đúng nguồn và mức bao phủ đã chọn không.
- Retention có phù hợp thời gian cần điều tra không.
- Có thể dùng error code, số đếm hoặc span thay cho payload lớn không.

Giảm sampling không phải cơ chế bảo vệ giá trị gốc. Nếu một phần dữ liệu vẫn được thu chứa secret, secret vẫn có thể bị lộ trong phần được chọn.

## 18. Bài tập thực hành

### Bài tập A: Chọn dữ liệu đủ để debug

Một snapshot có request object, profile, token, attempt và maxAttempts. Câu hỏi là vì sao request retry quá số lần cho phép.

Hãy đề xuất tập trường nhỏ hơn, điều kiện capture và tiêu chí kết thúc. Giải thích bằng chứng nào đủ để kiểm tra điều kiện nhánh mà không dùng token thật.

### Bài tập B: Phân biệt cơ chế che dữ liệu

Điền vị trí xử lý, khả năng xem giá trị gốc và giới hạn cho:

| Cơ chế | Điều phải giải thích |
| --- | --- |
| Identifier redaction | Có xử lý trước upload không, có phụ thuộc tên field không |
| Type redaction | Type nào khớp và tác động tới instrumentation |
| Cloud scanner Mask | Ai có thể unmask và credential có còn hiệu lực không |
| Scanner Redact | Phần nào khớp rule và nguồn nào được scan |
| Session Replay mask | Dữ liệu gốc của vùng được mask có được gửi không |
| RBAC đọc dữ liệu | Giới hạn người xem có thay cho việc scrub không |

### Bài tập C: Kiểm tra replay và RUM cùng một ca

Tạo trang giả có input, thông báo lỗi, modal và nút text động. Dùng marker không có chức năng xác thực. Viết expected cho replay, action name và error context. Giữ actual là “chưa kiểm tra” cho tới khi thực sự chạy trên môi trường được phép.

### Bài tập D: Phát hiện suy luận sai

| Nhận định | Điều cần sửa |
| --- | --- |
| “Replay đã che nên mọi RUM event đều sạch” | Kiểm tra metadata và context riêng |
| “Biến password che rồi nên payload không chứa secret” | Kiểm tra cấu trúc và giá trị ở field khác |
| “Strict Mode chỉ còn số nên không còn dữ liệu nhạy cảm” | Phân loại cả số định danh và dữ liệu nghiệp vụ |
| “Logpoint hết hạn thì snapshot cũ đã xóa” | Tách ngừng thu với vòng đời dữ liệu đã upload |
| “Scanner phát hiện được là đã redact” | Kiểm tra action và phạm vi xử lý |
| “Secret bị mask thì không cần rotate” | Khả năng dùng credential gốc cần được xử lý riêng |
| “Không thấy marker tức redaction đúng” | Xác nhận ca thử thực sự được thu |
| “Scan ít hơn thì giá trị đã được bảo vệ” | Sampling không thay cho xử lý dữ liệu được chọn |

Đầu ra đạt yêu cầu gồm bản đồ nguồn dữ liệu, một phiên debug có giới hạn, cấu hình privacy mẫu, ma trận marker và kế hoạch xử lý dữ liệu tồn tại.

## 19. Hồ sơ bàn giao sau khi hoàn tất

Một hồ sơ ngắn cần đủ cho người trực sau biết điều đã được bảo vệ và phần chưa xác nhận.

```text
MỤC TIÊU
Câu hỏi lỗi/latency cần điều tra

PHẠM VI
Service/application, env, version, thời gian

NGUỒN THU
Logs, APM, snapshots, RUM metadata, Session Replay

DỮ LIỆU ĐÃ CHỌN
Các trường kỹ thuật cần cho điều tra

BIỆN PHÁP
Identifier/type rule, mode, replay privacy, scanner, quyền

KIỂM CHỨNG
Marker giả, expected, actual, bằng chứng
Trường kỹ thuật xác nhận đúng ca thử đã được quan sát

VÒNG ĐỜI
Logpoint đã ngừng chưa
Dữ liệu cũ còn ở đâu
Retention/deletion cần xử lý gì
Credential thật có cần thu hồi hay không

CÒN LẠI
Khoảng trống, người phụ trách và mốc cập nhật
```

Giữ riêng “đã lưu cấu hình”, “đã quan sát đúng hành vi” và “đã xử lý dữ liệu cũ”. Ba trạng thái đó có thể hoàn tất ở các thời điểm khác nhau.

Một bản bàn giao không cần chứa secret hoặc snapshot nguyên vẹn. Đủ để giải thích dữ liệu nào đã được kiểm tra, nguồn nào còn giới hạn và ai chịu trách nhiệm bước tiếp theo.

## 20. Tài liệu đối chiếu

Nguồn chính thức để kiểm tra tính năng theo SDK, runtime và sản phẩm:

- [Live Debugger](https://docs.datadoghq.com/tracing/live_debugger/): logpoints, permissions và vòng đời Debug Session.
- [Live Debugger Sensitive Data Scrubbing](https://docs.datadoghq.com/tracing/live_debugger/sensitive-data-scrubbing/): mode, identifier và type redaction.
- [Exception Replay](https://docs.datadoghq.com/error_tracking/backend/exception_replay/): snapshot quanh exception.
- [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/): privacy theo nền tảng và từng element.
- [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/): dữ liệu RUM và lựa chọn thu thập.
- [beforeSend trong Browser RUM](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/): điều khiển RUM events.
- [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/): nguồn được scan và hành động xử lý.
- [Set Up Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/): scope, permissions và giới hạn.
- [Sensitive Data Scanner Processor](https://docs.datadoghq.com/observability_pipelines/processors/sensitive_data_scanner/): xử lý logs trong pipeline.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): xử lý credential Datadog bị lộ.
- [Delete Data](https://docs.datadoghq.com/account_management/delete_data/): phạm vi và quy trình xử lý dữ liệu đã ingest.

Hãy lưu mục đích thu thập, nguồn dữ liệu, điểm bảo vệ, kết quả kiểm chứng và vòng đời xử lý. Chỉ thu phần cần để trả lời câu hỏi vận hành, rồi xác nhận từng đường dữ liệu bằng hành vi thực tế.
