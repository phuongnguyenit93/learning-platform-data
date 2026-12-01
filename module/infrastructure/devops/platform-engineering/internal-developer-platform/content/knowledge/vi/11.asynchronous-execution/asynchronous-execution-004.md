# Phân biệt lỗi tạm thời với lỗi dữ liệu hoặc chính sách cần người dùng sửa

## 1. Vì sao phải phân loại lỗi trong thực thi bất đồng bộ?

Internal Developer Platform (IDP) thường tiếp nhận yêu cầu qua portal, CLI hoặc API rồi chuyển cho workflow và worker thực hiện ở nền. Một yêu cầu có thể tạo repository, cấp database, cấu hình network, chạy pipeline và triển khai ứng dụng. Trong thời gian đó, hệ thống có thể gặp lỗi mạng, dịch vụ cloud quá tải, hết quota, dữ liệu đầu vào không hợp lệ hoặc người dùng không có quyền thực hiện hành động.

Những lỗi này không thể được xử lý giống nhau. Một lỗi kết nối tạm thời có thể tự hết sau vài giây và phù hợp để retry. Một tên service sai định dạng hoặc resource profile không được phép sẽ không tự trở nên hợp lệ khi worker thử lại. Retry vô hạn các lỗi không thể phục hồi chỉ làm tăng tải, kéo dài operation và che khuất nguyên nhân thật. Ngược lại, dừng ngay khi gặp một lỗi mạng thoáng qua khiến workflow thất bại không cần thiết.

**Phân loại lỗi đúng giúp hệ thống quyết định khi nào nên thử lại tự động, khi nào cần dừng và yêu cầu người dùng sửa dữ liệu hoặc xin phê duyệt, và khi nào cần đội vận hành can thiệp.** Người dùng cần thấy trạng thái dễ hiểu cùng bước tiếp theo; đội nền tảng cần giữ đủ thông tin kỹ thuật để xử lý an toàn.

## 2. Ba nhóm kết quả cần phân biệt

Trong workflow bất đồng bộ, có thể bắt đầu bằng ba nhóm chính:

| Nhóm | Đặc điểm | Cách xử lý chính | Ví dụ |
|---|---|---|---|
| Lỗi tạm thời (transient) | Điều kiện thất bại có khả năng tự thay đổi trong thời gian ngắn | Retry có giới hạn, backoff và kiểm tra kết quả trước khi thử lại | Timeout mạng, HTTP 503, rate limit có `Retry-After` |
| Lỗi dữ liệu hoặc yêu cầu (input/permanent) | Request sai, thiếu hoặc không tương thích; thử lại cùng dữ liệu không giúp ích | Dừng retry tự động, chỉ rõ trường hoặc điều kiện cần sửa | Tên service sai, runtime version không hỗ trợ, dependency không tồn tại |
| Lỗi chính sách hoặc quyền (policy/authorization) | Hành động không được phép theo quyền, guardrail hoặc quy trình phê duyệt | Chặn thao tác, giải thích điều kiện và hướng dẫn xin quyền/ngoại lệ nếu phù hợp | Không có quyền tạo production resource, profile vượt policy |

Trong thực tế còn có lỗi xung đột, lỗi không xác định kết quả và lỗi do hệ thống nguồn. Chúng cần được phân loại theo nguyên nhân và khả năng phục hồi, thay vì chỉ dựa vào mã HTTP hoặc tên exception.

Một điểm quan trọng: cùng một biểu hiện có thể thuộc các nhóm khác nhau tùy ngữ cảnh. Ví dụ `quota exceeded` có thể là quota tạm thời do tài nguyên đang được sử dụng, hoặc giới hạn policy cố định của nhóm. Trường hợp đầu có thể thử lại sau khi tài nguyên được giải phóng; trường hợp sau cần giảm profile hoặc yêu cầu tăng quota.

## 3. Nhận diện lỗi tạm thời

Lỗi tạm thời thường xuất hiện do sự cố hạ tầng, tải hệ thống, kết nối hoặc giới hạn tốc độ. Điều kiện gây lỗi có thể tự hết mà không cần thay đổi nội dung request.

Các dấu hiệu phổ biến:

- Kết nối bị reset, DNS tạm thời không phân giải được hoặc request timeout.
- Hệ thống nguồn trả `502`, `503` hoặc `504` trong thời gian quá tải hay bảo trì.
- API trả `429 Too Many Requests` và cung cấp thời gian thử lại.
- Worker không lấy được lease do lock hoặc tranh chấp tài nguyên tạm thời.
- Dịch vụ phụ thuộc đang khởi động hoặc chưa sẵn sàng.
- Một thao tác đọc trạng thái thất bại do lỗi kết nối nhất thời.

Không nên kết luận mọi lỗi `5xx` đều có thể retry vô điều kiện. Một lỗi `500` có thể do request gây ra lỗi logic lặp lại; một timeout có thể xảy ra sau khi hệ thống nguồn đã thực hiện thao tác. Cần kết hợp mã lỗi, loại API, ngữ cảnh bước, khả năng idempotent và thông tin từ nhà cung cấp để quyết định.

### 3.1. Retry có điều kiện

Retry phù hợp khi đồng thời đáp ứng các điều kiện:

1. Lỗi được phân loại là tạm thời hoặc có tín hiệu rõ ràng cho phép thử lại.
2. Thao tác có thể lặp an toàn, hoặc adapter có cơ chế idempotency/tra cứu kết quả trước khi gửi lại.
3. Operation còn trong deadline và retry budget.
4. Hệ thống nguồn chưa yêu cầu dừng hoặc chưa mở circuit breaker.
5. Việc thử lại không vi phạm policy hoặc tạo tác động phụ ngoài dự kiến.

Nếu không xác định được thao tác đã thành công ở hệ thống nguồn hay chưa, đừng gửi lại lệnh tạo tài nguyên một cách mù quáng. Hãy tra cứu theo resource key, idempotency key hoặc operation reference để xác định kết quả trước.

### 3.2. Backoff và jitter

Retry liên tục theo khoảng thời gian cố định có thể khiến nhiều worker cùng gọi lại một dịch vụ đang quá tải. Exponential backoff tăng dần thời gian chờ giữa các lần thử; jitter thêm độ ngẫu nhiên để phân tán các lần gọi.

Ví dụ, chính sách minh họa có thể chờ khoảng 1 giây, 2 giây, 4 giây rồi 8 giây, cộng thêm jitter và giới hạn tối đa. Các con số thực tế phải dựa trên latency, giới hạn của API và thời hạn operation. Nếu nguồn trả `Retry-After`, client nên tôn trọng giá trị đó trong giới hạn chính sách nội bộ.

```text
delay = min(max_delay, base_delay * 2^attempt)
wait  = delay + random_jitter
```

Đây là công thức khái niệm. Cần giới hạn số lần thử, tổng thời gian retry và mức tải đồng thời. Backoff không biến một lỗi vĩnh viễn thành lỗi có thể phục hồi.

## 4. Nhận diện lỗi dữ liệu hoặc yêu cầu cần người dùng sửa

Lỗi dữ liệu xuất hiện khi request không đáp ứng schema hoặc quy tắc nghiệp vụ. Nếu worker gửi lại cùng payload, kết quả thường không đổi.

Ví dụ trong IDP:

- Tên service chứa ký tự không được hỗ trợ hoặc đã được sử dụng.
- Owner không tồn tại, đã bị vô hiệu hóa hoặc không phải nhóm hợp lệ.
- Template ID hoặc runtime version không tồn tại trong catalog.
- Resource profile không tương thích với loại workload.
- Trường bắt buộc bị thiếu hoặc giá trị nằm ngoài giới hạn.
- Dependency được khai báo nhưng không có trong service catalog.
- Cấu hình môi trường mâu thuẫn với loại dữ liệu hoặc workload.

Các lỗi này nên được phát hiện càng sớm càng tốt, tốt nhất trước khi workflow bắt đầu tạo tài nguyên. Tuy nhiên, worker vẫn cần xác thực lại ở thời điểm thực thi vì metadata, catalog hoặc cấu hình có thể thay đổi sau khi request được tiếp nhận.

### 4.1. Dừng retry và chỉ rõ cách sửa

Khi xác định lỗi dữ liệu:

- Đánh dấu bước hiện tại là thất bại do request không hợp lệ hoặc chuyển operation sang trạng thái cần người dùng hành động.
- Không tự động gửi lại cùng payload.
- Ghi mã lỗi ổn định, trường hoặc đối tượng liên quan và điều kiện hợp lệ.
- Giữ lại các dữ liệu đã nhập hợp lệ để người dùng không phải làm lại từ đầu.
- Cung cấp cách sửa hoặc liên kết tới tài liệu phù hợp.
- Nếu workflow đã tạo tài nguyên ở bước trước, ghi rõ trạng thái một phần và cách tiếp tục hoặc bù trừ.

Ví dụ thông báo: “Runtime `java-17` không còn được hỗ trợ cho template này. Chọn một phiên bản đang được hỗ trợ hoặc cập nhật template trước khi gửi lại.” Thông báo cần giúp người dùng hành động mà không để lộ stack trace hoặc chi tiết nội bộ.

## 5. Nhận diện lỗi chính sách và quyền

Lỗi policy xảy ra khi request có thể đúng về mặt cú pháp nhưng hành động không được phép trong ngữ cảnh hiện tại. Nguồn quyết định có thể là RBAC, policy engine, quota, phân loại dữ liệu, vùng triển khai, quy tắc bảo mật hoặc yêu cầu phê duyệt.

Ví dụ:

- Người dùng có quyền tạo dịch vụ ở development nhưng không có quyền triển khai production.
- Nhóm không được phép tạo database ở region chứa dữ liệu ngoài phạm vi cho phép.
- Workload có phân loại dữ liệu `confidential` nhưng resource profile không đáp ứng yêu cầu mã hóa hoặc backup.
- Yêu cầu vượt quota tối đa đã được cấp cho nhóm.
- Image không đạt policy scan hoặc chưa được phê duyệt.
- Một hành động cần service owner hoặc approver xác nhận trước khi tiếp tục.

### 5.1. Phân biệt từ chối vĩnh viễn với chờ phê duyệt

Không phải mọi kết quả policy đều cần kết thúc operation ngay.

| Kết quả kiểm tra | Trạng thái phù hợp | Hành động |
|---|---|---|
| Hành động bị cấm rõ ràng | `blocked` hoặc `failed_policy` | Dừng bước; giải thích policy và lựa chọn hợp lệ |
| Thiếu quyền nhưng có quy trình cấp quyền | `waiting_approval` hoặc `action_required` | Tạo yêu cầu phê duyệt/cấp quyền và chờ kết quả |
| Cần xác nhận ngoại lệ có thời hạn | `waiting_approval` | Gửi lý do, phạm vi, rủi ro và thời hạn cho approver |
| Policy thay đổi trong lúc chờ | `revalidation_required` | Kiểm tra lại request trước khi tiếp tục |
| Quota tạm thời đang được sử dụng | `retry_scheduled` hoặc `blocked_capacity` | Chờ quota hoặc cho người dùng chọn thời điểm/profile khác |

Chỉ nên cho phép tiếp tục sau phê duyệt khi policy định nghĩa rõ loại ngoại lệ, người có thẩm quyền và phạm vi được phép. Phê duyệt không được dùng để vượt qua một lệnh cấm tuyệt đối.

### 5.2. Kiểm tra lại quyền trước hành động nhạy cảm

Một operation có thể chờ nhiều phút hoặc chờ phê duyệt nhiều giờ. Trong thời gian đó, người yêu cầu có thể rời nhóm, quyền có thể bị thu hồi hoặc policy có thể thay đổi. Vì vậy, cần kiểm tra lại quyền và policy ngay trước khi thực hiện thao tác nhạy cảm như cấp tài nguyên production, cấp credential hoặc triển khai.

Nếu quyền không còn hợp lệ, dừng operation tại bước đó, lưu lý do và yêu cầu hành động phù hợp. Không nên tiếp tục dùng kết quả authorization cũ chỉ vì request ban đầu đã được chấp nhận.

## 6. Những lỗi cần phân loại riêng

Một số lỗi không thuộc hoàn toàn vào nhóm transient hoặc user-fixable. Cần có mã và hành vi riêng để tránh retry sai.

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Xác thực hết hạn | Access token hết hạn | Làm mới credential theo cơ chế an toàn; không yêu cầu người dùng sửa dữ liệu nghiệp vụ |
| Không đủ quyền | HTTP 403 hoặc policy deny | Dừng hành động; hướng dẫn xin quyền/phê duyệt nếu được phép |
| Xung đột trạng thái | Tên service vừa được nhóm khác đăng ký; resource version đã thay đổi | Đọc lại trạng thái, yêu cầu người dùng chọn tên hoặc xác nhận thay đổi |
| Tài nguyên không tồn tại | Repository hoặc dependency đã bị xóa | Xác minh nguồn; yêu cầu chọn dependency hợp lệ hoặc phục hồi tài nguyên |
| Hệ thống nguồn không sẵn sàng | API cloud bảo trì | Retry có giới hạn hoặc mở circuit breaker và chờ |
| Kết quả không xác định | Timeout sau lệnh tạo database | Tra cứu resource trước khi retry |
| Lỗi hệ thống không phân loại được | Exception chưa có mapping | Dừng retry theo budget, lưu chẩn đoán an toàn và chuyển vận hành điều tra |

HTTP status là tín hiệu hữu ích nhưng không đủ để quyết định. Ví dụ, `401` thường cần làm mới token; `403` thường là từ chối quyền/policy; `409` có thể cần đọc lại và giải quyết xung đột; `429` thường cần chờ; `5xx` có thể tạm thời nhưng vẫn cần kiểm tra tính an toàn của thao tác. Hợp đồng API của từng hệ thống nguồn mới là căn cứ để xác định hành vi chính xác.

## 7. Thiết kế error taxonomy và hợp đồng lỗi

Các thành phần API, workflow engine, worker và adapter nên dùng một taxonomy thống nhất. Không nên để mỗi connector tự trả thông báo tùy ý rồi buộc giao diện suy đoán.

Một lỗi chuẩn hóa có thể có các trường:

| Trường | Ý nghĩa |
|---|---|
| `category` | `transient`, `input`, `authorization`, `policy`, `conflict`, `dependency` hoặc `unknown` |
| `code` | Mã lỗi ổn định để xử lý bằng logic |
| `retryable` | Có thể retry tự động trong điều kiện nào |
| `retryAfter` | Thời điểm hoặc khoảng chờ do nguồn đề xuất nếu có |
| `field` / `resourceRef` | Trường hoặc tài nguyên liên quan |
| `userMessage` | Thông báo an toàn, dễ hiểu cho người dùng |
| `remediation` | Cách sửa, xin phê duyệt hoặc kiểm tra lại |
| `source` | Hệ thống hoặc bước phát sinh lỗi, hiển thị theo quyền |
| `correlationId` | Mã tra cứu log và dấu vết kỹ thuật |

Ví dụ response nội bộ đã chuẩn hóa:

```json
{
  "category": "input",
  "code": "UNSUPPORTED_RUNTIME_VERSION",
  "retryable": false,
  "field": "runtimeVersion",
  "userMessage": "Phiên bản runtime đã chọn không được template hỗ trợ.",
  "remediation": "Chọn phiên bản được liệt kê trong catalog runtime.",
  "correlationId": "corr-51a8"
}
```

Ví dụ lỗi tạm thời:

```json
{
  "category": "transient",
  "code": "PROVISIONING_API_UNAVAILABLE",
  "retryable": true,
  "retryAfter": 15,
  "userMessage": "Hệ thống cấp phát đang bận. Yêu cầu sẽ được thử lại.",
  "correlationId": "corr-51a9"
}
```

Đây là cấu trúc minh họa. `retryable: true` không nên là chỉ thị retry vô điều kiện; workflow vẫn phải kiểm tra retry budget, deadline, idempotency và trạng thái hệ thống nguồn. Thông báo cho người dùng cũng cần được tách khỏi chi tiết lỗi kỹ thuật chỉ dành cho operator.

## 8. Luồng quyết định retry hay yêu cầu người dùng sửa

Một worker có thể áp dụng quy trình phân loại sau mỗi lần gọi connector:

1. Nhận kết quả hoặc exception từ hệ thống nguồn.
2. Chuẩn hóa lỗi thành category và code theo hợp đồng của connector.
3. Kiểm tra xem kết quả thao tác có xác định hay không; nếu chưa rõ, tra cứu resource hoặc operation trước.
4. Nếu là transient và thao tác an toàn, kiểm tra retry budget, deadline và `Retry-After` rồi lên lịch retry.
5. Nếu là input error, dừng bước và gắn lỗi với trường hoặc đối tượng cần sửa.
6. Nếu là policy/authorization, dừng hoặc chuyển sang chờ phê duyệt theo quy trình được phép.
7. Nếu là conflict, đọc lại trạng thái mới nhất và quyết định có thể tự hòa giải hay cần người dùng xác nhận.
8. Nếu là unknown hoặc vượt retry budget, chuyển sang trạng thái cần điều tra, lưu correlation ID và thông tin an toàn.

```mermaid
flowchart TD
    A[Worker gọi hệ thống nguồn] --> B{Có kết quả thành công?}
    B -->|Có| C[Ghi kết quả bước và tiếp tục]
    B -->|Không| D[Chuẩn hóa lỗi và kiểm tra kết quả thao tác]
    D --> E{Kết quả có chưa xác định?}
    E -->|Có| F[Tra cứu resource / idempotency key]
    F --> G[Phân loại lại theo trạng thái thực tế]
    E -->|Không| H{Nhóm lỗi?}
    G --> H
    H -->|Transient, retry an toàn| I{Còn retry budget và deadline?}
    I -->|Có| J[Backoff + jitter rồi retry]
    I -->|Không| K[Đánh dấu cần vận hành xử lý]
    H -->|Input/data| L[Dừng retry, yêu cầu sửa dữ liệu]
    H -->|Policy/authorization| M[Chặn hoặc chờ phê duyệt]
    H -->|Conflict| N[Đọc lại trạng thái và giải quyết xung đột]
    H -->|Unknown| K
    C --> O[Cập nhật operation]
    J --> A
    L --> O
    M --> O
    N --> O
    K --> O
```

Việc phân loại nên nằm trong lớp workflow hoặc error handling dùng chung, còn adapter cung cấp thông tin cụ thể về lỗi của từng hệ thống nguồn. Nhờ đó, các lộ trình tạo repository, database và deployment có hành vi nhất quán.

## 9. Ví dụ: workflow tạo dịch vụ và cấp database

Một lập trình viên gửi yêu cầu tạo `order-status-api`, dùng runtime Java và profile database `standard` trong development. Workflow gồm các bước tạo repository, đăng ký catalog, cấp database, thiết lập pipeline và triển khai.

### Trường hợp A: API cloud tạm thời không sẵn sàng

Worker gọi provisioning API và nhận `503 Service Unavailable`. Adapter ánh xạ lỗi thành `transient` với mã `PROVISIONING_API_UNAVAILABLE`. Vì thao tác tạo database có idempotency key, worker có thể tra cứu theo key hoặc resource reference để bảo đảm lần gọi trước chưa tạo database. Nếu chưa có tài nguyên, workflow lên lịch retry theo backoff và jitter. Operation vẫn ở trạng thái đang xử lý hoặc retry scheduled; portal cho người dùng biết hệ thống đang thử lại.

### Trường hợp B: Resource profile không hợp lệ

API nguồn trả lỗi vì profile `ultra` không tồn tại trong catalog được hỗ trợ. Worker phân loại thành `input` hoặc `unsupported_configuration`, dừng retry và gắn lỗi với trường `databaseProfile`. Portal hiển thị các profile hợp lệ hoặc hướng dẫn cập nhật lựa chọn. Các bước trước đó như repository creation được ghi nhận để tránh tạo lại.

### Trường hợp C: Vượt giới hạn policy

Nhóm đã được cấp quota tối đa cho production database. Request đúng schema nhưng vượt quota policy. Workflow chuyển sang `waiting_approval` nếu policy cho phép yêu cầu tăng quota; nếu không, chuyển sang `blocked` và hướng dẫn chọn profile thấp hơn hoặc môi trường phù hợp. Worker không retry cùng request vì việc thử lại không thay đổi quyết định policy.

### Trường hợp D: Timeout sau khi database có thể đã được tạo

Worker không nhận response do kết nối bị ngắt. Không thể kết luận database chưa được tạo. Worker truy vấn hệ thống nguồn bằng idempotency key hoặc resource tag. Nếu database đã tồn tại và khớp request, ghi nhận thành công rồi tiếp tục; nếu chưa tồn tại, có thể gửi lại thao tác theo cơ chế idempotent.

| Trường hợp | Phân loại | Hành vi worker | Thông tin người dùng thấy |
|---|---|---|---|
| API trả 503 | Transient | Tra cứu kết quả rồi retry có giới hạn | Đang thử lại do hệ thống cấp phát tạm thời bận |
| Profile không tồn tại | Input | Dừng retry | Chọn profile hợp lệ |
| Vượt quota policy | Policy | Chặn hoặc chờ phê duyệt | Chọn profile khác hoặc xin ngoại lệ nếu được phép |
| Timeout sau thao tác tạo | Unknown outcome | Tra cứu trước khi retry | Đang xác minh kết quả cấp phát |

## 10. Trạng thái operation và trải nghiệm người dùng

Trạng thái kỹ thuật của từng bước có thể chi tiết, nhưng giao diện nên ánh xạ thành một số trạng thái dễ hiểu:

| Trạng thái hiển thị | Ý nghĩa | Người dùng cần làm gì? |
|---|---|---|
| Đang xử lý | Worker đang chạy hoặc retry lỗi tạm thời | Theo dõi; chưa cần gửi lại request |
| Đang chờ | Chờ quota, dependency hoặc phê duyệt | Xem điều kiện đang chờ và người cần hành động |
| Cần bạn sửa | Dữ liệu hoặc lựa chọn không hợp lệ | Sửa trường được chỉ ra rồi gửi lại hoặc tiếp tục theo workflow |
| Bị chặn bởi chính sách | Hành động không được phép | Xem policy, chọn phương án hợp lệ hoặc xin ngoại lệ nếu có |
| Cần đội vận hành | Lỗi không phân loại được hoặc hết retry budget | Dùng correlation ID và kênh hỗ trợ được chỉ định |
| Hoàn tất | Tất cả bước bắt buộc đã thành công | Mở liên kết kết quả |

Không nên bắt người dùng hiểu exception, stack trace hoặc mã HTTP. Hãy trình bày vấn đề theo ngôn ngữ công việc, chỉ rõ bước nào thất bại và có thể tiếp tục hay phải tạo request mới.

Nếu người dùng cần sửa request, hệ thống có thể tạo một operation mới liên kết với operation cũ hoặc cho phép sửa và resume nếu thiết kế workflow hỗ trợ. Không âm thầm thay đổi payload gốc trong một operation đã được audit. Cần lưu phiên bản request, người sửa và thời điểm tiếp tục.

## 11. Dead-letter queue và chuyển xử lý cho đội vận hành

Dead-letter queue (DLQ) giữ các message không thể xử lý sau số lần thử hoặc điều kiện được cấu hình. DLQ hữu ích để điều tra lỗi poison message, lỗi mapping hoặc sự cố consumer. Nó không phải nơi đẩy mọi lỗi dữ liệu để người dùng tự tìm.

Một chính sách DLQ nên xác định:

- Điều kiện message được chuyển vào DLQ, ví dụ vượt retry budget hoặc payload không thể parse.
- Dữ liệu tối thiểu cần lưu để điều tra, không bao gồm secret hoặc payload nhạy cảm không cần thiết.
- Owner chịu trách nhiệm theo dõi và thời hạn xử lý.
- Quy trình sửa nguyên nhân, xác minh trạng thái tài nguyên và replay có kiểm soát.
- Cách liên kết message với operation ID, step ID và correlation ID.

Lỗi dữ liệu hoặc policy có thể được ghi thành kết quả nghiệp vụ `action_required`/`blocked` để portal hiển thị trực tiếp, không cần retry qua queue. Lỗi không xác định được hoặc lỗi consumer có thể được chuyển DLQ sau khi retry theo quy tắc. Operator phải kiểm tra tác động trước khi replay để tránh lặp thao tác đã thành công một phần.

## 12. Bảo đảm retry không tạo tác dụng phụ

Retry chỉ an toàn khi thao tác được thiết kế cho việc gọi lặp hoặc có thể xác minh kết quả trước khi gửi lại.

- Dùng idempotency key ổn định cho cùng một ý định nghiệp vụ.
- Gắn resource key hoặc tag để tra cứu tài nguyên đã tạo.
- Lưu kết quả từng bước trước khi chuyển sang bước tiếp theo.
- Xử lý event giao ít nhất một lần; không giả định message chỉ được nhận đúng một lần.
- Dùng conditional update hoặc version để tránh worker cũ ghi đè trạng thái mới.
- Phân biệt retry cùng attempt với tạo operation mới sau khi người dùng sửa request.
- Đặt deadline và retry budget ở cấp operation, không chỉ ở từng HTTP call riêng lẻ.
- Có circuit breaker khi hệ thống nguồn lỗi liên tục để tránh khuếch đại sự cố.

Nếu một workflow gồm nhiều bước đã tạo tài nguyên một phần, cần xác định bước nào có thể retry, bước nào phải bù trừ và bước nào cần người có thẩm quyền quyết định. Không xóa database hoặc repository chỉ để làm cho operation có vẻ như thất bại hoàn toàn.

## 13. Bảo mật và kiểm soát thông tin lỗi

Thông tin lỗi cần đủ để người dùng sửa nhưng không làm lộ cấu trúc nội bộ hoặc dữ liệu nhạy cảm.

- Tách `userMessage` khỏi exception và log kỹ thuật.
- Không trả credential, token, secret, private endpoint hoặc stack trace cho người dùng không có quyền.
- Kiểm tra quyền trước khi hiển thị operation, resource reference hoặc log liên quan.
- Không cho người dùng tự gán lỗi là retryable hoặc thay đổi category qua request.
- Ghi audit cho quyết định policy, phê duyệt, override và thao tác retry thủ công.
- Giới hạn quyền của worker và connector; không dùng credential quản trị rộng cho mọi operation.
- Làm sạch dữ liệu đầu vào trước khi đưa vào log hoặc thông báo để tránh log injection.

Thông báo policy nên nêu quy tắc hoặc điều kiện ở mức người dùng được phép biết. Nếu cần tra cứu sâu, cung cấp correlation ID để đội vận hành xem log có phân quyền.

## 14. Đo lường chất lượng phân loại và phục hồi lỗi

Một hệ thống có retry nhiều không nhất thiết đáng tin cậy. Cần đo xem retry có phục hồi được lỗi hay chỉ kéo dài operation và tạo tải.

| Nhóm đo lường | Chỉ số | Ý nghĩa |
|---|---|---|
| Phân loại | Tỷ lệ lỗi theo category và code; tỷ lệ unknown | Error taxonomy có đủ rõ không? |
| Retry | Retry success rate, số lần retry trung bình, retry exhausted | Retry có phục hồi đúng lỗi tạm thời không? |
| Độ trễ | Thời gian từ lỗi đến retry, thời gian operation hoàn tất | Backoff có phù hợp deadline không? |
| Người dùng | Tỷ lệ lỗi cần người dùng sửa, tỷ lệ sửa thành công, thời gian tới khi tiếp tục | Thông báo có giúp người dùng tự xử lý không? |
| Chính sách | Tỷ lệ blocked, thời gian chờ phê duyệt, số ngoại lệ | Policy có rõ và phù hợp không? |
| Hệ thống nguồn | Timeout, 429, 5xx, circuit breaker open, DLQ depth | Dependency nào gây ảnh hưởng workflow? |
| Tác dụng phụ | Tài nguyên trùng, operation một phần, lỗi bù trừ | Retry có an toàn không? |

Nên theo dõi tỷ lệ lỗi bị phân loại sai qua kết quả xử lý thực tế. Nếu lỗi dữ liệu bị retry nhiều lần, taxonomy hoặc mapping của connector chưa đúng. Nếu lỗi transient thường xuyên bị chuyển DLQ quá sớm, retry budget hoặc timeout có thể quá chặt. Nếu người dùng thường xuyên xin ngoại lệ cho cùng một profile, cần xem lại catalog và policy.

## 15. Những sai lầm thường gặp

- **Retry mọi exception:** lỗi dữ liệu và policy sẽ lặp lại vô ích. Hãy phân loại theo category và code.
- **Dựa duy nhất vào HTTP status:** cùng status có thể có ngữ nghĩa khác nhau giữa API. Hãy dùng hợp đồng của hệ thống nguồn và ngữ cảnh thao tác.
- **Coi timeout là thao tác chưa xảy ra:** tài nguyên có thể đã được tạo. Hãy tra cứu theo idempotency key trước khi retry.
- **Retry không có deadline hoặc budget:** operation có thể chạy vô hạn và gây tải dây chuyền. Hãy giới hạn lần thử và tổng thời gian.
- **Không tách quota tạm thời với quota policy:** người dùng có thể bị yêu cầu sửa sai hoặc worker retry vô ích. Hãy xác định quota động hay giới hạn được cấp.
- **Coi mọi policy deny là lỗi cuối cùng:** một số yêu cầu có quy trình phê duyệt hợp lệ. Hãy phân biệt blocked với waiting approval.
- **Chỉ ghi lỗi trong log:** người dùng không biết yêu cầu cần sửa gì. Hãy cập nhật operation và hiển thị remediation.
- **Đẩy mọi lỗi vào DLQ:** lỗi nghiệp vụ cần được xử lý qua giao diện hoặc quy trình phê duyệt. Hãy dành DLQ cho message không thể xử lý tự động theo chính sách.
- **Replay DLQ mà không kiểm tra trạng thái:** có thể tạo tài nguyên trùng. Hãy xác minh tác dụng trước đó và dùng thao tác idempotent.

## 16. Kết luận

Lỗi tạm thời có thể phục hồi khi điều kiện bên ngoài thay đổi và phù hợp với retry có giới hạn, backoff, jitter cùng kiểm tra idempotency. Lỗi dữ liệu cần người dùng sửa payload hoặc lựa chọn; lỗi policy và quyền cần dừng hành động, giải thích điều kiện và chuyển sang phê duyệt khi quy trình cho phép. Lỗi xung đột, xác thực hết hạn và kết quả không xác định cần được nhận diện riêng để tránh quyết định retry sai.

Một IDP đáng tin cậy chuẩn hóa lỗi từ API và connector, lưu trạng thái operation rõ ràng, cung cấp remediation cho người dùng, bảo vệ tác dụng phụ khi retry và chuyển các trường hợp không thể tự phục hồi tới đúng người chịu trách nhiệm. Khi mỗi lỗi dẫn tới một hành động phù hợp, workflow vừa phục hồi tốt hơn trước sự cố tạm thời vừa tránh lặp lại những yêu cầu vốn cần được sửa hoặc phê duyệt.
