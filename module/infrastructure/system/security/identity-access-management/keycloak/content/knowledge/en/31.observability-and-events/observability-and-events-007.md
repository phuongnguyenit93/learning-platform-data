# Tracing và tương quan yêu cầu qua ứng dụng

Một thao tác đăng nhập có thể đi qua trình duyệt, ứng dụng, ingress, Keycloak, nguồn danh tính bên ngoài và API. Khi có lỗi hoặc độ trễ, mỗi thành phần chỉ nhìn thấy một phần hành trình. Distributed tracing giúp nối những thao tác máy chủ có truyền ngữ cảnh; cơ chế tương quan ở ứng dụng giúp nối những request bị tách bởi redirect, callback và tương tác người dùng.

Hai cơ chế này bổ sung cho nhau. Không cần ép toàn bộ lần đăng nhập thành một trace kéo dài nhiều phút, và cũng không thể chỉ thêm một header rồi giả định mọi user event của Keycloak tự có cùng định danh.

Bài học này thiết kế cách truyền trace context, liên kết request qua ứng dụng và đọc bằng chứng trong một hệ thống sử dụng Keycloak. Nội dung áp dụng cho các ứng dụng và dịch vụ độc lập với ngôn ngữ hoặc framework.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt request ID, trace ID, span ID, login-attempt ID và session ID.
- Thiết kế propagation qua các lời gọi máy chủ nhưng không làm sai ràng buộc OIDC/SAML.
- Dùng liên kết giữa trace để theo dõi hành trình đi qua trình duyệt hoặc IdP ngoài.
- Xác định nơi cần instrumentation, collector, log correlation và synthetic test.
- Kiểm soát dữ liệu nhạy cảm, ranh giới tin cậy và sampling.
- Đọc trace để khoanh vùng độ trễ mà không suy luận vượt quá bằng chứng.

## 2. Các đơn vị quan sát có phạm vi khác nhau

### 2.1 Trace và span

**Trace** là tập các span được liên kết trong một ngữ cảnh xử lý phân tán. **Span** mô tả một thao tác có thời điểm bắt đầu, kết thúc và những thuộc tính liên quan.

Ví dụ, một request backend đổi authorization code có thể tạo chuỗi:

```text
Backend xử lý callback
└── HTTP client gọi token endpoint
    └── Keycloak xử lý token request
        └── Các thao tác nội bộ được instrumentation hỗ trợ
```

Không mặc định mọi dòng trong sơ đồ đều xuất hiện trong bản triển khai. Phiên bản Keycloak, cách bật tracing, instrumentation của ứng dụng và các thành phần phụ thuộc quyết định span thực tế được tạo.

Một span thành công ở mức HTTP chỉ chứng minh request tương ứng được xử lý theo quy tắc instrumentation. Nó không thay thế việc kiểm tra kết quả giao thức, token hoặc quyền truy cập.

### 2.2 Định danh hành trình khác định danh request

| Định danh | Mục đích | Điều không nên dùng thay |
|---|---|---|
| Request ID | Tìm một request theo quy ước của hệ thống | Danh tính người dùng hoặc bằng chứng xác thực |
| Trace ID | Nhóm span thuộc cùng trace | Token, session hoặc CSRF state |
| Span ID | Chỉ một thao tác trong trace | Toàn bộ hành trình đăng nhập |
| Login-attempt ID | Nối các bước của một lần thử do ứng dụng quản lý | Credential hoặc bằng chứng đăng nhập thành công |
| Session ID | Tham chiếu phiên theo vòng đời cụ thể | Định danh mọi request trước và sau xác thực |
| User ID | Chủ thể trong phạm vi danh tính phù hợp | Một lần đăng nhập duy nhất |

Trong một số hệ thống, request ID được giữ qua nhiều hop; hệ thống khác tạo request ID riêng ở mỗi hop và có correlation ID chung. Cần công bố quy ước rõ ràng. Không suy luận phạm vi chỉ từ tên header.

Trace ID không có tính chất xác thực. Người gọi có thể tạo một giá trị trông hợp lệ. Không dùng nó để quyết định quyền truy cập, bỏ qua MFA hoặc xác nhận hai request thuộc cùng người dùng.

## 3. Mô hình truyền ngữ cảnh qua nhiều dịch vụ

### 3.1 Trace context theo chuẩn

Một hệ thống dùng W3C Trace Context có thể truyền header dạng:

```http
traceparent: 00-11111111111111111111111111111111-2222222222222222-01
```

Đây là giá trị minh họa, không dùng làm ID cố định trong vận hành. Trong định dạng phiên bản 00:

- Phần đầu chỉ phiên bản định dạng.
- Trace ID có 32 ký tự hex.
- Parent ID có 16 ký tự hex, chỉ span phía gửi để bên nhận liên kết.
- Trace flags mô tả cờ liên quan, trong đó có quyết định lấy mẫu.

Các giá trị ID phải đáp ứng quy tắc hợp lệ của chuẩn; dùng thư viện propagation phù hợp để tạo, phân tích và kiểm tra. Không tự nối chuỗi từ dữ liệu người dùng rồi coi đó là trace context hợp lệ.

`tracestate` có thể mang thông tin của nhà cung cấp tracing. `baggage` là cơ chế truyền cặp khóa/giá trị bổ sung khi hệ thống sử dụng nó. Chúng không phải nơi chứa token, mật khẩu, email, role nhạy cảm hoặc bí mật của ứng dụng.

### 3.2 Bên nhận tạo span của mình

Khi một request nội bộ đến:

1. Thành phần nhận áp dụng policy tin cậy và kiểm tra context.
2. Nếu được phép tiếp tục, nó tạo server span gắn với context đó.
3. Trong quá trình xử lý, những thao tác có instrumentation tạo child span.
4. Khi gọi dịch vụ tiếp theo, HTTP client chèn context của span gửi theo chuẩn.
5. Bên nhận tiếp theo lặp lại quy trình.

Mỗi thành phần tạo span ID riêng. Không sao chép cùng một span ID cho mọi thao tác trong hệ thống.

Một header request ID tùy chỉnh có thể cùng tồn tại để hỗ trợ tìm log, nhưng không tự tạo cây span. Ngược lại, tracing có thể hoạt động mà user event chưa chứa trace ID; cần xác minh khả năng tương quan từng loại dữ liệu.

### 3.3 Cấu hình propagation phải đủ hai phía

```mermaid
flowchart LR
    A[Backend có instrumentation phía gửi] -->|Trace context| P[Ingress hoặc proxy]
    P -->|Header được xử lý theo policy| K[Keycloak có instrumentation phía nhận]
    K --> E[Exporter]
    A --> E
    E --> C[Collector]
    C --> T[Kho trace]
```

Nếu backend không chèn context, Keycloak có thể tạo trace mới. Nếu proxy loại header, mối liên kết bị đứt. Nếu Keycloak chưa xuất trace hoặc sampler không giữ dữ liệu, bạn có thể chỉ thấy span phía client.

Bật tracing ở một thành phần không đồng nghĩa toàn bộ đường đi đã được quan sát.

## 4. Vì sao redirect đăng nhập thường làm trace bị tách?

### 4.1 Điều hướng trình duyệt khác HTTP client phía máy chủ

Trong OIDC, ứng dụng thường trả redirect để trình duyệt đi đến authorization endpoint. Một điều hướng trình duyệt thông thường không cho backend tự gắn tùy ý header trace vào request tiếp theo như HTTP client của nó.

Sau đó người dùng có thể:

- Nhập mật khẩu.
- Thực hiện MFA.
- Chuyển sang IdP ngoài.
- Quay lại Keycloak rồi quay lại callback ứng dụng.
- Mở nhiều tab hoặc thử lại.

Mỗi request có thể có trace riêng. Điều này không có nghĩa tracing bị cấu hình sai; nó phản ánh ranh giới thực tế của giao thức và trình duyệt.

CORS cho một lời gọi fetch là một vấn đề khác với redirect điều hướng. Không mở CORS rộng chỉ để cố truyền trace context qua flow đăng nhập.

### 4.2 Mô hình nhiều trace và một lần thử

Một mô hình hữu ích:

```mermaid
flowchart TD
    L[Login-attempt A do ứng dụng quản lý] --> T1[Trace 1: bắt đầu đăng nhập]
    L --> T2[Trace 2 hoặc nhiều trace: request tại Keycloak]
    L --> T3[Trace 3: xử lý callback tại ứng dụng]
    T3 --> X[Span client đổi code]
    X --> K[Span Keycloak token endpoint nếu context được truyền]
    T3 --> P[Span gọi API nếu có]
    L --> S[Bản tóm tắt kết quả và thời gian hành trình]
```

Các liên kết từ lần thử đến trace phải dựa trên cơ chế có thật. Không tự nối trace Keycloak bằng một login-attempt ID mà Keycloak chưa từng nhận hoặc chưa có khả năng ghi nhận.

Khi không có liên kết trực tiếp, có thể dùng user event, client, realm và khoảng thời gian để hỗ trợ điều tra, nhưng phải giữ mức độ không chắc chắn.

### 4.3 Không dùng state hoặc nonce như header tracing

`state`, `nonce`, PKCE và các ràng buộc OIDC phục vụ bảo vệ giao thức. Trace ID không thay thế chúng.

Ứng dụng có thể tạo một bản ghi phía máy chủ cho lần thử, trong đó liên kết trạng thái bảo mật của yêu cầu với mã hỗ trợ nội bộ. Khi callback hợp lệ trở về, ứng dụng cập nhật bản ghi đó bằng trace ID của callback.

Không ghi nguyên state, nonce, code hoặc verifier vào log để liên kết. Không nhét toàn bộ trace metadata và thông tin người dùng vào query string. Với SAML, RelayState cũng cần được xử lý theo thiết kế an toàn của ứng dụng, không biến nó thành một kho dữ liệu quan sát công khai.

Thông tin tương quan chỉ được dùng sau khi callback đã qua những kiểm tra bảo mật cần thiết. Một callback chứa mã hỗ trợ “đúng” không được bỏ qua kiểm tra state hoặc tương quan yêu cầu.

## 5. Thiết kế liên kết ở phía ứng dụng

### 5.1 Bản ghi lần thử phía máy chủ

Một bản ghi khái niệm có thể gồm:

```text
login_attempt:
  attempt_reference: mã ngẫu nhiên không mang danh tính
  started_at: thời điểm bắt đầu
  application: tên ứng dụng
  expected_issuer: issuer đã cấu hình
  expected_client: client đã cấu hình
  initiation_trace: trace bắt đầu nếu có
  callback_trace: trace callback sau khi xác minh liên kết
  token_exchange_trace: trace hoặc span liên quan nếu có
  outcome: trạng thái đã chuẩn hóa
  finished_at: thời điểm hoàn tất hoặc hết hạn
```

Đây là mô hình dữ liệu tự thiết kế, không phải schema Keycloak cung cấp sẵn. Bản ghi bảo mật của flow có thể nằm ở thành phần khác và phải được quản lý theo cơ chế OIDC/SAML thực tế.

Mã lần thử cần có vòng đời, giới hạn lưu và quyền đọc. Nó nên giúp hỗ trợ người dùng mà không tiết lộ user ID, token hoặc endpoint nhạy cảm.

### 5.2 Thời gian sống và nhiều tab

Một người dùng có thể mở hai lần đăng nhập đồng thời. Không dùng một trường “trace hiện tại” chung cho mọi hoạt động của user rồi ghi đè nó sau mỗi redirect.

Liên kết theo từng lần thử và ràng buộc với yêu cầu gốc. Xử lý trường hợp callback đến muộn, trình duyệt đóng, người dùng hủy và code bị retry.

Các lần thử không có callback cần được phân loại là hết hạn hoặc bỏ dở theo policy. Không tự coi tất cả là lỗi máy chủ hoặc sai mật khẩu.

### 5.3 Span link thay cho cây cha con giả

Một số hệ thống tracing hỗ trợ span link để liên kết các ngữ cảnh liên quan mà không tạo quan hệ cha con giả.

Ví dụ, trace xử lý callback có thể liên kết đến trace bắt đầu đăng nhập thông qua bản ghi ứng dụng đã xác minh. Hai trace vẫn có thời gian và sampling riêng.

Nếu công cụ không hỗ trợ span link, có thể dùng bảng tương quan hoặc event tóm tắt theo mã lần thử. Điều quan trọng là quan hệ có bằng chứng và truy vấn được, không phải bắt mọi dữ liệu hiển thị thành một cây duy nhất.

Một span mở trong nhiều phút chờ người dùng có thể gây khó cho timeout, sampling và cách đọc latency máy chủ. Tách các thao tác xử lý thật và đo hành trình người dùng riêng thường giúp diễn giải chính xác hơn.

## 6. Phần có thể nối trực tiếp: callback, đổi code và gọi API

### 6.1 Tạo trace ở callback

Khi callback đến ứng dụng, middleware hoặc instrumentation tạo server span theo policy của hệ thống. Ứng dụng kiểm tra callback theo giao thức trước khi ghi nhận nó thuộc lần thử nào.

Sau khi liên kết hợp lệ, ghi mã lần thử vào nguồn quan sát phù hợp và liên kết tới trace bắt đầu nếu có. Không coi thông tin correlation do query string đưa tới là đáng tin ngay lập tức.

### 6.2 Propagate khi gọi token endpoint

HTTP client phía backend có thể chèn trace context vào token request. Nếu Keycloak nhận, xử lý và xuất tracing theo cấu hình tương thích, token request có thể xuất hiện cùng trace với callback.

Mã giả minh họa:

```text
handle_callback(request):
    callback_span = instrumentation.current_server_span()

    verified_flow = oidc_client.verify_callback_and_request_binding(request)
    attempt = server_side_attempt_store.find(verified_flow.internal_reference)

    attempt.attach_callback_trace(callback_span.context)
    callback_span.link(attempt.initiation_trace_if_available)

    with instrumentation.client_span("exchange authorization code"):
        token_result = oidc_client.exchange_code(
            verified_flow,
            propagate_trace_context = policy_allows_trusted_endpoint,
            record_request_body = false,
            record_response_body = false
        )

    oidc_client.validate_protocol_result(token_result)
    application_session = create_application_session()
    attempt.complete_with_sanitized_outcome()
```

Đây là mã giả mô tả trách nhiệm, không phải API của một thư viện. Việc xác minh OIDC phải do thành phần tương thích đảm nhiệm. Những thuộc tính quan sát không được làm thay đổi nội dung credential hoặc bỏ qua kiểm tra bảo mật.

Cần xác minh instrumentation có tự ghi request/response body, header hoặc query hay không. Token endpoint là một nơi đặc biệt cần lọc vì request và response có thể chứa vật liệu bí mật.

### 6.3 Từ ứng dụng đến API

Sau khi nhận access token hợp lệ, backend có thể gọi API bằng token và truyền trace context theo policy của hai dịch vụ. Hai loại dữ liệu có vai trò khác nhau:

- Token phục vụ xác thực/ủy quyền theo giao thức.
- Trace context phục vụ liên kết quan sát.

Không đưa token vào trace attribute. Không dùng trace context làm bằng chứng API đã được phép truy cập.

Nếu ứng dụng trả token cho một client khác theo kiến trúc đã thiết kế, trace của request API sau đó có thể bắt đầu riêng. Liên kết phải theo khả năng instrumentation và policy thực tế của client đó.

### 6.4 Retry tạo nhiều span

Một lần đổi code bị timeout có thể khiến client retry. Authorization code có vòng đời và điều kiện sử dụng riêng; retry không được giả định luôn an toàn.

Trong trace, giữ riêng từng network attempt, thời gian và kết quả. Có thể nhóm chúng dưới thao tác logic của client, nhưng không gộp thành một request “thành công chậm” rồi làm mất lần thử thất bại.

Tương tự với refresh token: cơ chế xoay và giới hạn tái sử dụng có thể khiến retry đồng thời tạo kết quả khác nhau. Tracing giúp thấy sự đồng thời; nó không thay thế thiết kế retry phù hợp policy token.

## 7. Tương quan với Keycloak, log và user event

### 7.1 Kiểm tra khả năng của phiên bản

Trước triển khai, xác nhận:

1. Phiên bản và topology có hỗ trợ tracing theo cơ chế dự định không.
2. Những loại span nào được phát và thuộc tính nào có sẵn.
3. Cách xuất dữ liệu tới collector được hỗ trợ.
4. Quy tắc propagation, sampling và giới hạn dữ liệu.
5. Log có thể chứa trace/span context theo cấu hình nào.
6. User event có liên kết trực tiếp với trace hay cần nguồn tương quan khác.

Không sử dụng cấu hình của một phiên bản khác rồi mặc định nó có cùng tác dụng. Không khẳng định mọi thao tác database, LDAP hoặc provider đều có span nếu chưa xem dữ liệu thực tế.

### 7.2 Log correlation

Khi framework hoặc runtime hỗ trợ, log của request có thể mang trace ID và span ID hiện tại. Ví dụ **bản ghi chuẩn hóa tự thiết kế**:

```json
{
  "time": "2026-11-30T03:00:01.120Z",
  "service": "employee-portal",
  "stage": "token_exchange",
  "outcome": "failure",
  "error_group": "grant_rejected",
  "trace_id": "11111111111111111111111111111111",
  "span_id": "3333333333333333",
  "attempt_reference": "attempt-example-A",
  "issuer_reference": "workforce",
  "client_reference": "portal"
}
```

Các ID trên chỉ minh họa. Bản ghi không chứa authorization code, verifier, token, secret hoặc cookie.

Ghi rõ đâu là log của ứng dụng, đâu là Keycloak event và đâu là enrichment của collector. Không tự gắn trace ID vào event bằng cách chỉ chọn request gần thời gian nhất rồi trình bày như trường gốc.

### 7.3 User event và trace trả lời câu hỏi khác nhau

Một user event có thể cho biết đăng nhập hoặc code exchange thành công/thất bại. Trace cho biết một request đi qua thành phần nào và thời gian phân bố ra sao.

Ví dụ:

- Có sự kiện đăng nhập thành công nhưng callback trace ở ứng dụng thất bại trước token request.
- Token request trace có HTTP response nhưng kết quả OAuth bị từ chối.
- Token được phát hành thành công nhưng API trace từ chối audience hoặc quyền.

Keycloak không nhất thiết ghi một user event lỗi khi API xác minh token tại chỗ rồi từ chối. Nguồn bằng chứng của giai đoạn đó thuộc ứng dụng/API.

### 7.4 Chọn mức độ kết luận phù hợp

| Liên kết | Mức tin cậy điển hình |
|---|---|
| Trace context được truyền và xác nhận xuyên HTTP call | Trực tiếp |
| Callback đã được ràng buộc với lần thử trong kho ứng dụng | Có ràng buộc trạng thái |
| Session reference có vòng đời được hiểu rõ | Phụ thuộc phạm vi và thời điểm |
| Cùng user/client/realm trong vài giây | Suy đoán, có thể trùng |
| Cùng IP | Manh mối yếu, không định danh người dùng |

Khi thiếu liên kết, báo rõ khoảng mù. Một timeline không đầy đủ nhưng trung thực có giá trị hơn một cây trace đẹp được ghép bằng giả định.

## 8. Proxy, ranh giới tin cậy và dữ liệu truyền kèm

### 8.1 Quyết định tại biên hệ thống

Với request từ Internet, tổ chức cần policy cho trace context:

- Tiếp tục context hợp lệ hay tạo trace mới.
- Có giữ một link đến context ngoài hay không.
- Chấp nhận những propagator và baggage key nào.
- Giới hạn độ dài header, số trường và tập ký tự.
- Điều khiển sampling theo policy nào.
- Header nào được phép truyền tới dịch vụ nội bộ hoặc bên thứ ba.

Không để cờ lấy mẫu do người gọi tự đặt buộc hệ thống thu 100% dữ liệu ngoài kiểm soát. Context hợp lệ về cú pháp không có nghĩa là nguồn gửi đáng tin.

Trace ID cũng có thể bị người gọi cố tình tái sử dụng để làm rối điều tra. Hệ thống cần phân biệt context đến từ đâu và không dùng nó như một định danh bảo mật.

### 8.2 Baggage cần danh sách cho phép

Baggage có thể lan qua nhiều hop và tới những nơi người tạo request không hình dung. Chỉ truyền những trường có mục đích rõ ràng, giá trị được kiểm soát và không nhạy cảm.

User ID, email, group, role, tenant secret hoặc access token không nên được lan truyền như baggage. Nếu cần phân tích theo tenant, chọn định danh được phép, chính sách phân loại và phạm vi xuất dữ liệu tương ứng.

Một trường hợp cần chú ý là dữ liệu từ header của người dùng được đưa nguyên vào span/log. Phải kiểm tra và giới hạn để tránh log injection, dữ liệu quá lớn và giả mạo thuộc tính vận hành.

### 8.3 IdP và dịch vụ bên ngoài

Chỉ propagate context tới bên ngoài theo thỏa thuận và policy được chấp nhận. Những header tưởng như vô hại vẫn có thể tiết lộ khả năng liên kết hoạt động giữa các hệ thống.

Một IdP không hỗ trợ hoặc không chia sẻ trace là trạng thái bình thường. Có thể đo thời gian trước redirect và sau callback, nhưng phải gọi đúng đó là thời gian vòng ngoài, gồm cả phần người dùng.

Nếu một giao thức có callback hoặc công việc bất đồng bộ, dùng cơ chế liên kết theo thông điệp/trạng thái đã xác minh và span link khi phù hợp. Không giả lập một HTTP parent liên tục khi thực tế không có lời gọi trực tiếp.

## 9. Pipeline thu thập và sampling

### 9.1 Kiến trúc thu thập

Một mô hình phổ biến:

```mermaid
flowchart LR
    A[Ứng dụng và API] -->|Exporter| C[Collector]
    K[Keycloak] -->|Exporter được hỗ trợ| C
    C --> F[Lọc và giới hạn dữ liệu]
    F --> S[Sampling theo policy]
    S --> T[Kho trace]
    C --> M[Metrics về pipeline]
    L[Log tập trung] --> Q[Tra cứu bằng trace ID khi có]
    T --> Q
```

Đây là kiến trúc khái niệm; thứ tự xử lý và khả năng sampling tùy nền tảng. Collector cần quyền, kết nối được bảo vệ, giới hạn tài nguyên và giám sát hàng đợi/dropped data.

Trace export nên có cơ chế không làm đường xác thực phụ thuộc chặt vào sự sẵn sàng của kho trace. Khi collector gặp lỗi, hệ thống phải có hành vi đã định về đệm, giới hạn và bỏ dữ liệu, đồng thời phát cảnh báo quan sát phù hợp.

### 9.2 Head sampling và tail sampling

Head sampling quyết định từ sớm có lấy trace hay không. Tail sampling có thể quyết định sau khi đã nhận dữ liệu, chẳng hạn ưu tiên trace lỗi hoặc chậm.

Tail sampling không thể giữ span vốn đã bị bỏ ngay từ đầu. Nó còn cần dữ liệu liên quan được định tuyến và chờ đủ theo thiết kế collector. Phải thử các điều kiện này thay vì chỉ bật một rule “giữ lỗi”.

Với một login-attempt gồm nhiều trace, mỗi trace có thể có quyết định sampling riêng. Bản ghi tương quan nên chấp nhận việc một số trace không có trong kho; không biến ID không tìm thấy thành kết luận request chưa xảy ra.

### 9.3 Không suy ra tỷ lệ lỗi từ tập trace lệch mẫu

Nếu kho trace cố ý giữ toàn bộ lỗi nhưng chỉ giữ một phần thành công, tỷ lệ trace lỗi trong giao diện không phải tỷ lệ request lỗi thực tế.

Dùng metrics với định nghĩa mẫu số rõ ràng để đo tỷ lệ. Dùng trace để giải thích những ví dụ được giữ. Event/audit quan trọng có chính sách lưu riêng, không phụ thuộc hoàn toàn vào sampling phục vụ hiệu năng.

### 9.4 Cardinality và chi phí

Tên span nên mô tả thao tác ổn định, chẳng hạn “token exchange”, thay vì chứa token, user ID hoặc URL đầy đủ. Khi instrumentation hỗ trợ route template, ưu tiên route đã chuẩn hóa.

Những trường như trace ID phù hợp cho tìm từng bản ghi, nhưng không nên làm nhãn metrics. Với realm/client/tenant có số lượng lớn, cần chọn mức tổng hợp và giới hạn chi phí phù hợp.

## 10. Đọc trace để khoanh vùng độ trễ

### 10.1 Thời gian toàn phần và thời gian tự xử lý

Một span server dài 900 ms có thể chứa lời gọi phụ thuộc 800 ms. Không kết luận Keycloak tốn 900 ms CPU.

Ngược lại, không cộng tất cả thời gian child span vào parent một cách máy móc: các thao tác có thể chạy song song hoặc lồng nhau. Đọc quan hệ và timeline, không chỉ cộng số.

Độ lệch đồng hồ giữa host có thể làm waterfall trông sai thứ tự. Dùng đồng bộ thời gian và các phép đo duration phù hợp; điều tra clock skew khi thấy span con có vẻ nằm ngoài khoảng không hợp lý.

### 10.2 Ranh giới có span trống

Nếu chỉ thấy span HTTP client gọi Keycloak trong 5 giây nhưng không thấy span máy chủ, những khả năng gồm:

- Keycloak chưa xuất tracing.
- Header bị loại hoặc bên nhận tạo trace mới.
- Sampling bỏ phần dữ liệu.
- Exporter/collector lỗi.
- Request chưa tới Keycloak.
- Lỗi mạng hoặc TLS xảy ra trước khi tạo server span.

Cần access log, log exporter và kiểm thử propagation để phân biệt. Không tự gán toàn bộ 5 giây cho xử lý nội bộ Keycloak.

### 10.3 Kết quả HTTP khác kết quả danh tính

Một 200 của trang đăng nhập có thể hiển thị lỗi credential. Một 302 có thể là redirect bình thường. Token endpoint trả OAuth error cũng có ý nghĩa khác lỗi kết nối.

Quy tắc span status của instrumentation HTTP có thể không phản ánh toàn bộ kết quả nghiệp vụ. Có thể bổ sung event hoặc thuộc tính kết quả đã chuẩn hóa ở ứng dụng, như giai đoạn code exchange bị từ chối, nhưng không ghi payload bí mật.

Dùng user event và kết quả xác minh ở client/API để hiểu kết quả danh tính, thay vì chỉ nhìn màu đỏ hoặc xanh của một span.

## 11. Kiểm thử cơ chế tương quan trước khi dựa vào nó

### 11.1 Bộ thử tối thiểu

| Ca thử | Điều cần chứng minh |
|---|---|
| Backend gọi token endpoint | Context được truyền và span hai phía được nối nếu triển khai hỗ trợ |
| Callback hợp lệ | Liên kết đúng login-attempt với trace callback |
| Hai tab đăng nhập đồng thời | Hai lần thử không bị ghép nhầm |
| Callback đến muộn hoặc không hợp lệ | Không tạo liên kết đáng tin hoặc phiên ứng dụng trái policy |
| Proxy loại context | Hệ thống phát hiện trace bị tách và vẫn xử lý xác thực đúng |
| Header context sai định dạng/quá lớn | Được xử lý theo policy, không gây lỗi không kiểm soát |
| Sampler bỏ một trace | Báo cáo thể hiện khoảng mù, không kết luận request chưa xảy ra |
| Collector tạm ngừng | Đường đăng nhập có hành vi đúng và telemetry pipeline báo lỗi |
| Luồng dùng IdP ngoài | Không giả định context chạy xuyên bên thứ ba |
| Kiểm tra dữ liệu xuất | Không có code, verifier, token, cookie hoặc secret trong span/log |

Dùng tài khoản và client thử theo phạm vi được phép. Dữ liệu diễn tập cần có vòng đời; không để token thử và thông tin cá nhân tồn tại lâu dài trong kho quan sát.

### 11.2 Đối chiếu ở từng hop

Theo dõi một request thử từ client span đến proxy, server span và collector. Kiểm tra trace ID, parent relation, tên service và thời gian nhận.

Nếu có custom request ID, thử cả trường hợp người gọi cố tình dùng cùng ID cho nhiều request. Kết quả điều tra vẫn phải phân biệt được từng request bằng context và nguồn tin cậy phù hợp.

Chỉ công bố tương quan event–trace sau khi đã thấy cách liên kết hoạt động trong dữ liệu thực tế.

## 12. Tình huống thực tế

Một portal báo đăng nhập mất 20 giây. Ban đầu đội vận hành nhìn thấy một span bắt đầu khi người dùng bấm đăng nhập và kết thúc khi callback hoàn tất, rồi kết luận Keycloak chậm 20 giây.

Sau khi tách mô hình quan sát:

- Request mở trang đăng nhập ở Keycloak mất 120 ms.
- Người dùng mất khoảng 14 giây để nhập credential và MFA.
- Vòng đi IdP ngoài và quay về mất khoảng 4 giây, nhưng chưa có telemetry đủ tách thời gian người dùng khỏi xử lý IdP.
- Callback backend đổi code mất 180 ms.
- Ứng dụng gọi API và tạo nội dung mất phần thời gian còn lại.

Kết luận ban đầu đã gán thời gian tương tác người dùng cho máy chủ. Mô hình mới giữ một login-attempt summary để đo trải nghiệm đầu cuối, đồng thời giữ trace riêng cho xử lý request.

Trong một sự cố khác, code exchange tăng lên 6 giây. Trace có span client nhưng không có server span Keycloak. Kiểm thử propagation phát hiện proxy đã loại header và sampler phía Keycloak chỉ giữ một phần request. Access log cho thấy Keycloak xử lý ngắn hơn nhiều; phần còn lại cần điều tra đường mạng/proxy. Việc thiếu span không đủ để quy kết Keycloak chậm.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng trace ID thay state | Làm sai bảo vệ tương quan yêu cầu OIDC | Giữ cơ chế giao thức, liên kết quan sát qua bản ghi phía máy chủ |
| Ghi token vào span để dễ tìm | Kho trace trở thành nơi chứa credential | Dùng mã lần thử và metadata đã lọc |
| Mở một span chờ người dùng nhiều phút | Sai cách đọc latency, khó sampling | Tách xử lý máy chủ và đo hành trình riêng |
| Giả định redirect tự mang header | Mất liên kết mà không biết | Thiết kế nhiều trace và cơ chế tương quan ứng dụng |
| Ghép event gần thời gian thành một trace | Kết luận sai khi retry hoặc nhiều tab | Ghi mức tin cậy, ưu tiên liên kết có ràng buộc |
| Tin sampled flag từ Internet tuyệt đối | Chi phí và dữ liệu thu vượt kiểm soát | Áp policy tại biên |
| Dùng trace lấy mẫu làm audit duy nhất | Thiếu lịch sử bảo mật | Tách chính sách event/audit |
| Chỉ bật exporter rồi không thử | Không biết trường, span và propagation thực tế | Kiểm thử từng hop và dữ liệu xuất |

## 14. Bài tập áp dụng

Thiết kế quan sát cho portal OIDC, Keycloak, một IdP ngoài và hai API. Portal có backend đổi code, client có thể mở nhiều tab và một API gọi tiếp API còn lại.

Hãy chuẩn bị:

1. Sơ đồ các HTTP call có thể truyền context trực tiếp và các redirect không được giả định truyền header.
2. Quy ước request ID, trace ID, login-attempt ID và vòng đời lưu trữ.
3. Cách liên kết callback đã xác minh với trace bắt đầu mà không ghi state/code/token.
4. Danh sách propagation được phép tại biên, nội bộ và tới bên thứ ba.
5. Các span/thuộc tính cần có, cùng những trường bị loại khỏi telemetry.
6. Chính sách sampling và cách đo tỷ lệ lỗi từ nguồn không bị lệch mẫu.
7. Bộ thử hai tab, callback lỗi, collector gián đoạn và trace bị thiếu.
8. Một ví dụ timeline nêu rõ những liên kết trực tiếp và những khoảng mù.

Thiết kế đạt yêu cầu phải nối được các bước có bằng chứng, giữ nguyên bảo vệ giao thức và thể hiện trung thực nơi không quan sát được. Tracing có ích khi nó giúp giải thích đường đi của request; sự tương quan chỉ đáng tin khi phạm vi và nguồn gốc của mỗi định danh được hiểu rõ.


