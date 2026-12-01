# Truy vết đăng nhập, lỗi xác thực và cấp token

Một người dùng báo “không đăng nhập được” có thể đang gặp lỗi ở nhiều vị trí: không tới được Keycloak, sai credential, không hoàn tất MFA, lỗi nhà cung cấp danh tính, callback bị ứng dụng từ chối, đổi authorization code thất bại hoặc API không chấp nhận token đã phát hành.

Muốn điều tra đúng, cần dựng lại chuỗi sự kiện từ ứng dụng đến Keycloak rồi trở lại ứng dụng, đồng thời phân biệt điều gì đã được chứng minh ở mỗi bước. Bài học này trình bày cách kết hợp user event, log, request ID, trace và dữ liệu ở ứng dụng để tìm lỗi mà không làm lộ mật khẩu, code hoặc token.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách luồng đăng nhập thành các giai đoạn có kết quả và thời gian riêng.
- Phân biệt xác thực người dùng, xác thực client, đổi code, refresh và xác minh token ở tài nguyên.
- Kết hợp event, access log, application log và distributed trace theo mức độ tin cậy.
- Giải thích sự khác nhau giữa HTTP status, OAuth error và lỗi nội bộ trong event.
- Khoanh vùng lỗi theo realm, client, grant type, node, nguồn danh tính và thời điểm thay đổi.
- Lưu bằng chứng đủ cho điều tra nhưng tránh thu thập bí mật hoặc tạo dữ liệu nhạy cảm dư thừa.

## 2. Bản đồ luồng cần truy vết

### 2.1 Authorization code flow

Một luồng OIDC thông dụng có thể gồm:

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant A as Ứng dụng
    participant K as Keycloak
    participant I as IdP hoặc directory
    participant P as API
    U->>A: Yêu cầu đăng nhập
    A-->>U: Chuyển đến authorization endpoint
    U->>K: Yêu cầu xác thực
    K-->>U: Trang đăng nhập hoặc bước tiếp theo
    U->>K: Credential và MFA theo luồng
    K->>I: Tương tác nguồn danh tính nếu có
    I-->>K: Kết quả theo giao thức
    K-->>U: Chuyển hướng về callback với code
    U->>A: Callback
    A->>K: Đổi code tại token endpoint
    K-->>A: Token hoặc OAuth error
    A->>A: Xác minh kết quả và tạo phiên ứng dụng
    A->>P: Gọi API bằng access token
    P->>P: Xác minh token và quyền
    P-->>A: Cho phép hoặc từ chối
```

Directory như LDAP thường được gọi từ phía máy chủ. Với IdP ngoài, một phần tương tác có thể diễn ra qua trình duyệt và nhiều redirect. Sơ đồ trên là mô hình tổng quát; không giả định mọi tích hợp có cùng số request.

Mỗi mũi tên có thể thất bại mà những bước trước vẫn đã thành công. Đặc biệt:

- Keycloak xác thực người dùng thành công chưa chứng minh ứng dụng đã nhận callback.
- Callback đến ứng dụng chưa chứng minh code đã đổi được thành token.
- Token endpoint trả thành công chưa chứng minh ứng dụng chấp nhận ID token.
- API nhận token chưa chứng minh chủ thể có quyền thực hiện thao tác.

### 2.2 Những luồng không có đăng nhập người dùng

Client credentials thường không có trình duyệt hoặc người dùng nhập mật khẩu. Chủ thể được xác thực ở đây là client theo cấu hình, không phải một người dùng cuối vừa thực hiện đăng nhập tương tác.

Refresh token cũng không lặp lại mọi bước nhập credential. Nó sử dụng token và trạng thái liên quan để xin token mới theo policy.

Nếu gộp cả ba thành “login”, số liệu và điều tra dễ sai. Một đợt client secret hết hiệu lực có thể làm token máy với máy thất bại trong khi đăng nhập của con người vẫn bình thường.

## 3. Những nguồn bằng chứng khác nhau

| Nguồn | Câu hỏi trả lời tốt | Giới hạn |
|---|---|---|
| User event | Keycloak đã xử lý thao tác danh tính nào, thành công hay lỗi | Không bao phủ mọi request hoặc lỗi nằm trước/sau Keycloak |
| Admin event | Cấu hình hoặc dữ liệu quản trị nào đã thay đổi | Cần cấu hình và quyền truy cập phù hợp; không thay user event |
| Access log của ingress/proxy | Request tới endpoint nào, trạng thái và thời gian ra sao | HTTP thành công không luôn là xác thực thành công |
| Log runtime Keycloak | Lỗi kết nối, cluster, provider hoặc xử lý nội bộ | Có thể nhiều nhiễu; cần kiểm soát dữ liệu và mức log |
| Log ứng dụng/client | Callback, kiểm tra state, đổi code, xác minh token, tạo phiên | Không thấy đầy đủ xử lý nội bộ Keycloak |
| Log API/resource server | Token và quyền bị chấp nhận hay từ chối vì lý do nào | Không chứng minh lại toàn bộ lần đăng nhập |
| Distributed trace | Một request đi qua thành phần nào và tốn thời gian ở đâu | Không mặc nhiên nối liền qua redirect, trình duyệt và IdP ngoài |
| Metrics | Xu hướng lỗi, tải, độ trễ theo nhóm | Không đủ chi tiết để kết luận một lần đăng nhập cụ thể |

Không có một nguồn duy nhất thay thế mọi nguồn còn lại. Một cách làm hiệu quả là dùng metrics để tìm phạm vi bất thường, event để hiểu thao tác danh tính, rồi log và trace để giải thích request cụ thể.

## 4. User event: hiểu đúng kết quả ở từng giai đoạn

### 4.1 Nhóm sự kiện thường hữu ích

Tên và chi tiết event phải được đối chiếu với phiên bản Keycloak đang chạy. Những tên thường gặp trong các luồng tương ứng gồm:

| Nhóm thao tác | Ví dụ event thành công/lỗi | Cách diễn giải |
|---|---|---|
| Đăng nhập người dùng | `LOGIN`, `LOGIN_ERROR` | Kết quả giai đoạn đăng nhập mà Keycloak ghi nhận |
| Đổi authorization code | `CODE_TO_TOKEN`, `CODE_TO_TOKEN_ERROR` | Kết quả xử lý đổi code tại token endpoint |
| Làm mới token | `REFRESH_TOKEN`, `REFRESH_TOKEN_ERROR` | Kết quả thao tác refresh |
| Xác thực client hoặc luồng client liên quan | `CLIENT_LOGIN`, `CLIENT_LOGIN_ERROR` | Kết quả theo loại grant và cách triển khai đang dùng |

Không suy luận từ bảng rằng mọi grant hoặc mọi lần xác thực đều phát ra tất cả các event trên. Phải tạo một lần thử có kiểm soát để biết phiên bản, flow và listener của hệ thống thực tế ghi những gì.

Một event đăng nhập thành công không có nghĩa toàn bộ hành trình của ứng dụng thành công. Một event lỗi cũng cần được đọc trong bối cảnh có retry hay các bước tiếp theo, thay vì coi mỗi event là một người dùng duy nhất.

### 4.2 Lưu event và xuất event là hai việc cần phân biệt

Trong phạm vi realm, việc bật lưu user event, chọn loại event cần giữ và đặt thời gian lưu ảnh hưởng dữ liệu có thể xem hoặc truy vấn về sau. Cơ chế listener/xuất event ảnh hưởng nơi event được chuyển đến.

Không mặc định bật lưu trong database đồng nghĩa đã chuyển event tới nền tảng log tập trung. Cũng không mặc định một listener đang ghi log đồng nghĩa giao diện quản trị có đầy đủ lịch sử trong database.

Cần kiểm tra đường đi thực tế:

```text
Thao tác thử có kiểm soát
    -> Keycloak phát event phù hợp
    -> nơi lưu/listener đã cấu hình nhận được
    -> hệ thống thu thập không làm mất hoặc cắt trường cần thiết
    -> người điều tra có thể tìm lại trong thời gian cam kết
```

Nếu cần điều tra việc thay đổi client secret, redirect URI, flow hoặc mapper, dùng thêm lịch sử quản trị phù hợp. Không bật ghi toàn bộ biểu diễn dữ liệu quản trị mà chưa đánh giá khả năng chứa thông tin nhạy cảm.

### 4.3 Sự vắng mặt của event là bằng chứng có điều kiện

Không tìm thấy `CODE_TO_TOKEN` có thể do ứng dụng chưa gọi token endpoint. Nhưng cũng có thể vì loại event đó chưa được lưu, listener lỗi, dữ liệu đã hết hạn, truy vấn sai múi giờ hoặc pipeline đang trễ.

Trước khi kết luận “request chưa bao giờ tới”, cần chứng minh phạm vi quan sát có đầy đủ và thời gian truy vấn đúng. Dùng access log hoặc trace bổ sung để phân biệt không có request với không có event được lưu.

## 5. HTTP status, OAuth error và lỗi event không phải một thứ

### 5.1 HTTP status mô tả xử lý giao thức HTTP

Một trang đăng nhập trả HTTP 200 có thể đang hiển thị thông báo sai mật khẩu. Một redirect 302 có thể là bước bình thường. Vì thế, đếm toàn bộ 2xx/3xx là “đăng nhập thành công” sẽ tạo số liệu sai.

Ngược lại, token endpoint có thể trả 400 khi grant không hợp lệ; đó không tự động là sự cố hạ tầng. Cần phân biệt lỗi do request không đúng với lỗi máy chủ, nhưng vẫn phải xem request hợp lệ có đang bị từ chối do một thay đổi sai hay không.

### 5.2 OAuth error là hợp đồng ở biên giao thức

Các mã như `invalid_client`, `invalid_grant`, `invalid_request`, `unauthorized_client` hoặc `invalid_scope` giúp client biết nhóm lỗi theo giao thức.

Ví dụ, `invalid_grant` có thể liên quan code hết hạn, code đã dùng, ràng buộc redirect hoặc PKCE không đúng, refresh token không còn hợp lệ hoặc trạng thái khác theo grant đang xử lý. Nó không đủ để tự kết luận người dùng sai mật khẩu.

### 5.3 Chi tiết nội bộ giúp khoanh vùng nhưng cần được bảo vệ

Event hoặc runtime log có thể ghi mã lỗi cụ thể hơn, chẳng hạn lỗi credential, tài khoản bị vô hiệu hóa hoặc code không hợp lệ. Tên trường và giá trị phụ thuộc luồng và phiên bản.

Thông tin chi tiết giúp người vận hành điều tra; không nhất thiết nên trả nguyên vẹn cho người dùng cuối. Một hệ thống có thể cố ý hiển thị thông báo chung để không tiết lộ tài khoản có tồn tại hay không.

Đừng dùng toàn bộ `error_description` hoặc một stack trace làm nhãn metrics. Chúng có thể chứa dữ liệu người dùng, tạo số lượng nhãn rất lớn và làm mất khả năng tổng hợp.

## 6. Tương quan: nối bằng định danh đúng

### 6.1 Các định danh có phạm vi khác nhau

| Định danh | Phạm vi hữu ích | Giới hạn |
|---|---|---|
| Request ID | Một request qua proxy hoặc dịch vụ nếu được truyền đúng | Không tự kéo dài qua nhiều redirect |
| Trace ID | Các span thuộc một trace đã được truyền context | Không đồng nghĩa toàn bộ lễ đăng nhập là một trace |
| Span ID | Một thao tác trong trace | Không đại diện cho người dùng hoặc session |
| Session ID | Một trạng thái phiên cụ thể | Có thể chưa tồn tại trước khi xác thực; thay đổi theo vòng đời |
| User ID | Một tài khoản trong phạm vi hệ thống/realm | Một user có thể đăng nhập song song nhiều lần |
| Client ID | Ứng dụng đang yêu cầu | Rất nhiều người dùng và request cùng dùng một client |
| Realm ID/name | Ranh giới cấu hình danh tính | Không định danh một lần thử |
| Mã lần thử ở ứng dụng | Một hành trình do ứng dụng quản lý | Không tự xuất hiện trong event Keycloak nếu chưa có cơ chế liên kết |

Không dùng IP làm định danh chắc chắn của một người dùng. NAT, proxy, mạng di động và truy cập đồng thời khiến nhiều người dùng có thể cùng IP hoặc một người đổi IP trong một luồng.

Trước khi tin IP phía client, kiểm tra chuỗi proxy tin cậy và cách xử lý header chuyển tiếp. Header do người gọi tự gửi không mặc nhiên là địa chỉ nguồn đáng tin.

### 6.2 Mức độ tin cậy của liên kết

Có thể phân loại:

- **Trực tiếp:** cùng request/trace context được kiểm soát và truyền xuyên suốt thành phần liên quan.
- **Có ràng buộc trạng thái:** liên kết qua session hoặc mã lần thử do ứng dụng quản lý, hiểu rõ vòng đời và phạm vi.
- **Suy đoán:** gần thời gian, cùng client, realm, user hoặc IP nhưng không có định danh nối trực tiếp.

Kết luận điều tra nên phản ánh mức độ này. Hai event gần nhau của cùng user không tự động thuộc cùng một lần đăng nhập, đặc biệt khi client retry hoặc người dùng mở nhiều tab.

### 6.3 Liên kết qua trình duyệt

Một hành trình OIDC gồm nhiều HTTP request và có thời gian người dùng nhập thông tin. Trình duyệt không tự truyền distributed trace context từ backend ứng dụng qua mọi redirect đến Keycloak và IdP ngoài.

Ứng dụng có thể quản lý một mã lần thử ở phía máy chủ và liên kết nó với trạng thái yêu cầu/callback bằng cơ chế an toàn đã thiết kế. Không biến `state`, `nonce`, authorization code hoặc cookie phiên thành nội dung log công khai để tiện nối.

Muốn đưa một định danh riêng vào event hoặc trace của Keycloak cần có cơ chế mà phiên bản, tích hợp hoặc provider hỗ trợ. Không giả định thêm một header bất kỳ từ ứng dụng sẽ tự được gắn vào tất cả user event.

Request ID nhận từ bên ngoài phải được giới hạn độ dài, tập ký tự và chính sách tin cậy; có thể tạo lại ở biên hệ thống. Điều này tránh log injection, xung đột và việc người gọi dùng cùng một ID để làm rối bằng chứng.

## 7. Distributed tracing: thấy thời gian máy chủ nhưng không tự thấy toàn bộ hành trình

### 7.1 Kiểm tra khả năng của bản triển khai

Tracing của Keycloak phụ thuộc phiên bản, tính năng, cấu hình và tích hợp đang dùng. Trước khi thiết kế dashboard, cần xác nhận bản triển khai có thể xuất những span nào, dùng giao thức nào, cấu hình collector ra sao và có thể tương quan log với trace ở mức nào.

Không mặc định bật một biến môi trường sẽ tự tạo span chi tiết cho mọi LDAP call, provider tùy chỉnh hoặc IdP ngoài. Phải tạo thao tác thử và xem span thực tế.

Khi có tracing, gắn resource metadata ổn định như tên dịch vụ, môi trường, phiên bản và node theo khả năng nền tảng. Không dùng token, mật khẩu hoặc thông tin cá nhân làm resource attribute.

### 7.2 Những mốc thời gian cần tách

| Khoảng thời gian | Ý nghĩa |
|---|---|
| Ứng dụng bắt đầu đăng nhập đến callback | Hành trình gồm mạng, redirect, tương tác người dùng và IdP |
| Một request vào Keycloak | Thời gian xử lý request cụ thể tại máy chủ và phụ thuộc |
| Chờ LDAP hoặc dịch vụ ngoài | Thời gian phụ thuộc nếu có bằng chứng đo trực tiếp |
| Đổi code tại token endpoint | Thời gian gọi và xử lý token request |
| Xác minh token/tạo session ứng dụng | Chi phí ở client backend hoặc ứng dụng |
| Gọi API | Thời gian xử lý tài nguyên sau đăng nhập |

Không gọi toàn bộ 25 giây người dùng nhập MFA là “Keycloak xử lý chậm 25 giây”. Ngược lại, một token request mất 8 giây cần được phân tích ở đường máy chủ dù tổng hành trình người dùng có thể dài hơn nhiều.

Đối với IdP ngoài, thời gian giữa redirect đi và callback về là thời gian vòng ngoài, có thể gồm thao tác người dùng. Chỉ kết luận IdP xử lý chậm khi có telemetry hoặc phép đo phù hợp, thay vì gán toàn bộ khoảng này cho một lời gọi máy chủ.

### 7.3 Sampling và khoảng mù

Nếu trace được lấy mẫu, không thấy trace của một lỗi không chứng minh lỗi chưa xảy ra. Pipeline event và log cũng có thể bị rơi, trễ hoặc giới hạn tốc độ.

Có thể ưu tiên giữ trace lỗi hoặc độ trễ cao khi nền tảng hỗ trợ, nhưng phải hiểu cách lấy mẫu ở đầu nguồn và collector. Một chính sách giữ lỗi ở cuối pipeline không thể giữ span đã không được thu ở đầu nguồn.

Audit và event quan trọng cần chính sách lưu riêng. Không dùng một tập trace lấy mẫu nhỏ thay thế hoàn toàn lịch sử sự kiện bảo mật.

## 8. Chuẩn hóa bằng chứng để truy vấn

### 8.1 Trường nào nên có?

Một bản ghi điều tra hữu ích thường cần:

- Thời gian xảy ra và thời gian hệ thống thu thập nhận được.
- Nguồn bản ghi: event, ingress, runtime, ứng dụng hay API.
- Realm, client và loại flow/grant khi xác định được.
- Giai đoạn: authorization, credential, MFA, callback, code exchange, refresh hoặc API validation.
- Kết quả, nhóm lỗi chuẩn hóa và mã lỗi nguồn được phép lưu.
- Request ID, trace ID, session reference hoặc mã lần thử nếu thực sự có.
- Node, phiên bản và nơi triển khai để tìm cấu hình lệch.
- Thời lượng ở giai đoạn có thể đo chính xác.

Không phải mọi nguồn đều có mọi trường. User ID có thể chưa xác định khi lỗi xảy ra trước bước nhận diện tài khoản; session ID có thể chưa được tạo. Để trống có ý nghĩa tốt hơn tự điền một giá trị phỏng đoán.

### 8.2 Ví dụ bản ghi đã chuẩn hóa

Ví dụ dưới đây là **schema của hệ thống thu thập tự thiết kế**, không phải định dạng log mặc định của Keycloak và không khẳng định mọi trường được Keycloak phát sẵn:

```json
{
  "occurred_at": "2026-11-30T02:10:15.420Z",
  "observed_at": "2026-11-30T02:10:15.870Z",
  "source": "keycloak_user_event",
  "event_type": "CODE_TO_TOKEN_ERROR",
  "stage": "code_exchange",
  "outcome": "failure",
  "realm_ref": "workforce",
  "client_ref": "employee-portal",
  "grant_type": "authorization_code",
  "error_group": "grant_rejected",
  "source_request_ref": "<present-only-if-actually-correlated>",
  "trace_ref": "<present-only-if-exported-and-linked>",
  "node_ref": "iam-node-02",
  "runtime_version": "<exact-version>"
}
```

Pipeline phải phân biệt trường lấy trực tiếp, trường enrichment và trường suy luận. Nếu request ID được nối qua một phép tương quan thời gian không chắc chắn, nên ghi rõ mức tin cậy thay vì trình bày như một liên kết trực tiếp.

Không tự thêm code hoặc token thô vào bản ghi vì nghĩ rằng chúng giúp tìm kiếm chính xác hơn.

### 8.3 Truy vấn theo giả thuyết

Thay vì mở toàn bộ log rồi đọc từ đầu, đặt câu hỏi cụ thể:

- Lỗi chỉ ở một realm hay mọi realm?
- Chỉ một client hay tất cả client dùng cùng IdP?
- Chỉ code exchange hay cả refresh/client credentials?
- Có bắt đầu sau thay đổi secret, hostname, flow hoặc phiên bản không?
- Chỉ một node hay mọi node?
- Có tăng độ trễ phụ thuộc trước khi lỗi xuất hiện không?

Một truy vấn khái niệm có thể là:

```text
Nguồn: kho sự kiện đã chuẩn hóa
Khoảng thời gian: 02:00–02:20 UTC
Bộ lọc:
  realm_ref = workforce
  client_ref = employee-portal
  stage IN (authentication, callback, code_exchange)
Nhóm:
  theo stage, outcome, error_group, node_ref
Sắp xếp:
  theo occurred_at trong từng mã lần thử có liên kết đáng tin cậy
```

Đây là mô tả truy vấn, không phải tên bảng hay API có sẵn của Keycloak. Phải dùng quyền đọc giới hạn và cú pháp phù hợp với nền tảng lưu trữ.

### 8.4 Chống đếm hai lần

Một hành động có thể có user event, access log, runtime log và application log. Đếm bốn bản ghi thành bốn lần thất bại sẽ làm tỷ lệ lỗi sai.

Tương tự, một người dùng có thể tạo nhiều lần thử và client có thể retry. Tách đơn vị đo: request, event, lần thử hay người dùng. Nếu pipeline cần loại bản ghi trùng, dùng định danh nguồn khi có và cơ chế idempotency phù hợp; không chỉ dùng timestamp vì nhiều event có thể cùng thời gian.

Đừng cộng số `LOGIN` và `CODE_TO_TOKEN` rồi gọi kết quả là tổng số đăng nhập. Chúng đo các giai đoạn khác nhau của một luồng.

## 9. Dựng một timeline điều tra

Giả sử một lần thử được ứng dụng quản lý bằng mã nội bộ A. Các nguồn cung cấp bằng chứng sau:

| Thời điểm UTC | Nguồn | Bằng chứng |
|---|---|---|
| 02:10:00 | Ứng dụng | Khởi tạo lần thử A và gửi redirect |
| 02:10:01 | Ingress Keycloak | Authorization request tới endpoint, có request ID riêng |
| 02:10:08 | User event | `LOGIN` thành công cho realm/client tương ứng |
| 02:10:08 | Ứng dụng | Callback hợp lệ thuộc lần thử A |
| 02:10:09 | Ứng dụng và ingress | Gọi token endpoint, request ID/trace context của token request được liên kết |
| 02:10:09 | User event | `CODE_TO_TOKEN_ERROR` theo cơ chế liên kết đã xác nhận |
| 02:10:09 | Ứng dụng | Token endpoint trả OAuth error; chưa tạo session ứng dụng |

Kết luận có thể đưa ra là người dùng đã qua giai đoạn đăng nhập ở Keycloak nhưng thất bại khi đổi code. Chưa đủ bằng chứng để kết luận nguyên nhân cụ thể là PKCE, code hết hạn hoặc client credential; phải xem chi tiết ở token request đã được che dữ liệu và cấu hình liên quan.

Những request ở hai giai đoạn không cần có cùng trace ID để dựng timeline. Cần một cơ chế liên kết đáng tin cậy và ghi nhận rõ liên kết nào trực tiếp, liên kết nào chỉ là suy đoán.

Nếu event `LOGIN` chỉ được nối bằng user/client/thời gian, phải giữ độ không chắc chắn đó. Không ép mọi bản ghi vào cùng một hành trình chỉ vì chúng “trông có vẻ khớp”.

## 10. Quy trình khoanh vùng một báo cáo không đăng nhập được

### 10.1 Thu thập điểm bắt đầu tối thiểu

Cần biết thời gian gần đúng, realm hoặc địa chỉ ứng dụng, client liên quan, loại lỗi người dùng thấy và mã hỗ trợ/correlation ID nếu có. Không yêu cầu mật khẩu, OTP, refresh token hoặc ảnh có chứa code trên URL.

Đổi thời gian về một múi giờ chung và mở một khoảng tìm kiếm phù hợp. Đồng hồ của máy người dùng có thể lệch; thời gian báo cáo không nhất thiết chính là thời gian request.

### 10.2 Xác định giai đoạn cuối đã thành công

Lần lượt hỏi bằng chứng:

1. Request có tới ingress và Keycloak không?
2. Authorization request có hợp lệ không?
3. Người dùng có hoàn tất credential/MFA/IdP không?
4. Keycloak có trả callback không?
5. Ứng dụng có nhận và chấp nhận callback không?
6. Code có được đổi thành token không?
7. Ứng dụng có chấp nhận token và tạo session không?
8. API có chấp nhận token và quyền không?

Giai đoạn cuối đã chứng minh thành công giúp thu hẹp phạm vi điều tra. Không cần tăng mức log cho toàn bộ hệ thống khi lỗi rõ ràng nằm ở kiểm tra audience của một API.

### 10.3 Kiểm tra thay đổi và phụ thuộc

Đối chiếu thời điểm lỗi với:

- Nâng cấp hoặc thay cấu hình trên một phần node.
- Xoay client secret, khóa ký hoặc chứng thư.
- Thay redirect URI, hostname hoặc cách hiểu proxy.
- Thay authentication flow, MFA, client scope hoặc mapper.
- Lỗi database, cache, DNS, LDAP hoặc IdP ngoài.
- Quá tải, giới hạn kết nối, timeout và retry.

Tương quan thời gian là một manh mối, chưa phải bằng chứng nhân quả. Muốn kết luận thay đổi gây lỗi, cần cơ chế giải thích và kiểm thử có kiểm soát hoặc bằng chứng trực tiếp tương ứng.

## 11. Các tình huống điển hình

### 11.1 Có đăng nhập thành công nhưng không có token thành công

Dấu hiệu: có `LOGIN`, ứng dụng báo lỗi sau callback, không thấy code exchange thành công.

Các hướng kiểm tra:

- Ứng dụng có thực sự nhận callback hay bị DNS, proxy hoặc lỗi route?
- State và ràng buộc yêu cầu có được kiểm tra đúng không?
- Code có bị đổi hai lần do retry hoặc nhiều instance cùng xử lý?
- Redirect URI gửi khi đổi code có khớp yêu cầu ban đầu?
- PKCE có dùng đúng verifier của lần thử?
- Client bí mật có dùng đúng credential và phương thức xác thực?
- Code có hết hạn do chậm hoặc sai thời gian?
- Pipeline event có bao phủ loại event cần tìm không?

Không đặt lại mật khẩu người dùng khi bằng chứng đã chỉ vào bước code exchange.

### 11.2 Chỉ client credentials thất bại

Dấu hiệu: người dùng đăng nhập bình thường, nhưng một tác vụ máy với máy không lấy được token.

Kiểm tra client có được phép dùng grant tương ứng, credential có còn đúng, phương thức xác thực có khớp và quyền của service account/client có phù hợp không. Đối chiếu lần xoay secret và nơi ứng dụng lấy giá trị secret.

Không tìm lỗi MFA của người dùng trong một flow vốn không có người dùng tương tác.

### 11.3 Token endpoint thành công nhưng API trả lỗi

Nếu token đã phát hành, chuyển sang bằng chứng của client/API:

- Issuer có đúng realm được tin cậy không?
- Audience có chứa API mục tiêu không?
- API có tìm được khóa từ JWKS tin cậy không?
- Cache khóa có bị cũ hoặc sai issuer không?
- Token có hết hạn, chưa hiệu lực hoặc bị kiểm tra sai đồng hồ không?
- Ứng dụng có gửi đúng access token thay vì ID token không?
- Role, scope và mapping có đáp ứng thao tác không?

Keycloak không nhất thiết tạo một event lỗi khi API tự xác minh và từ chối token. Không thấy lỗi Keycloak là điều có thể dự kiến trong trường hợp đó.

### 11.4 Đăng nhập chậm với LDAP hoặc IdP ngoài

So sánh thời gian request Keycloak, thời gian phụ thuộc có đo được và thời gian tương tác người dùng. Kiểm tra kết nối mạng, TLS, pool kết nối, timeout và tình trạng hệ thống ngoài.

Nếu chỉ thấy khoảng dài giữa redirect đi và callback về, chưa thể tách phần người dùng nhập thông tin khỏi phần IdP xử lý. Báo cáo nên mô tả đúng giới hạn phép đo.

Một event thường phản ánh kết quả khi một thao tác hoàn tất. Một request đang treo chưa phát ra event kết thúc không có nghĩa hệ thống không nhận nó. Trace/access log và số request đang xử lý giúp lấp khoảng mù này.

### 11.5 Chỉ một node phát sinh lỗi

Nhóm kết quả theo node và phiên bản. Kiểm tra config hiệu lực, secret mount, truststore, provider, clock, cluster membership và khả năng kết nối phụ thuộc của node đó.

Nếu request được cân bằng ngẫu nhiên, người dùng có thể thấy lúc được lúc không. Một lần thử thành công không loại bỏ lỗi cục bộ. Cần kiểm tra tập node mà lưu lượng có thể đi qua.

## 12. Bảo vệ dữ liệu trong quá trình quan sát

### 12.1 Những dữ liệu không nên ghi nguyên văn

- Mật khẩu, OTP, recovery code và vật liệu MFA.
- Authorization header, cookie phiên và thông tin xác thực client.
- Access token, ID token, refresh token và assertion SAML.
- Authorization code, code verifier, device code và giá trị tương tự.
- Request/response body có credential hoặc dữ liệu người dùng nhạy cảm.
- URL đầy đủ, query string hoặc referrer có thể mang code và trạng thái.
- Thuộc tính người dùng không cần thiết cho mục đích điều tra.

Phải áp dụng lọc ở cả ingress, ứng dụng, runtime, collector và giao diện hỗ trợ. Keycloak che dữ liệu không giúp nếu proxy vẫn ghi nguyên query string callback vào access log.

Log ở mức debug không mặc nhiên an toàn. Khi cần tăng chi tiết, giới hạn thành phần, thời gian, đối tượng thử và người đọc; kiểm tra dữ liệu thực sự được tạo ra rồi hoàn nguyên sau điều tra.

### 12.2 Định danh cũng có thể là dữ liệu cá nhân

User ID, IP, session reference và tên client có thể liên quan người dùng hoặc cấu trúc tổ chức. Dùng quyền truy cập theo nhiệm vụ, thời gian lưu phù hợp và cơ chế giả danh hóa khi có ích.

Giả danh hóa không đồng nghĩa dữ liệu không còn nhạy cảm. Nếu vẫn nối được nhiều hành vi của cùng một người, dữ liệu tiếp tục cần được bảo vệ.

Không làm mất khả năng điều tra cần thiết bằng cách xóa ngẫu nhiên mọi định danh. Thiết kế chính sách trường nào giữ, ai xem được, giữ bao lâu và mục đích sử dụng.

### 12.3 Tính toàn vẹn và độ tin cậy của pipeline

Hạn chế quyền sửa/xóa log, ghi nhận truy cập và bảo vệ kênh truyền. Theo dõi lỗi gửi, hàng đợi, độ trễ ingest, dropped event và thời gian lưu.

Đồng bộ đồng hồ và lưu cả thời gian xảy ra lẫn thời gian nhận giúp phân biệt “sự kiện xảy ra muộn” với “pipeline đến muộn”. Không sắp mọi timeline chỉ theo thời gian ingest rồi suy ra thứ tự xử lý.

## 13. Từ điều tra đơn lẻ đến quan sát thường xuyên

Từ các trường đã chuẩn hóa, xây dựng nhóm số liệu:

| Nhóm số liệu | Ý nghĩa |
|---|---|
| Thành công/lỗi theo giai đoạn | Biết lỗi ở login, code exchange, refresh hay client credentials |
| Độ trễ token endpoint | Theo dõi xử lý cấp/làm mới token tách khỏi thời gian người dùng |
| Lỗi theo realm/client hoặc nhóm tích hợp | Phát hiện phạm vi ảnh hưởng |
| Lỗi theo node/phiên bản | Phát hiện cấu hình lệch và lỗi khi rollout |
| Tình trạng thu thập event/log | Biết khi bằng chứng bị thiếu hoặc trễ |
| Kết quả synthetic flow | Kiểm tra hành vi đăng nhập và gọi tài nguyên theo lịch |

Dùng nhãn có số lượng giá trị kiểm soát được. Không đưa user ID, IP, session ID, trace ID hoặc error message đầy đủ thành nhãn metrics. Với rất nhiều tenant/client, cần chiến lược tổng hợp để không tạo số lượng chuỗi thời gian quá lớn.

Một tỷ lệ lỗi phải ghi rõ mẫu số. Tỷ lệ code exchange lỗi trên tổng code exchange khác tỷ lệ người dùng không đăng nhập được trên tổng hành trình bắt đầu. Dữ liệu event máy chủ không tự đo chính xác số người bỏ dở trang đăng nhập.

Khi cảnh báo, phân biệt lỗi do credential sai, hành vi thử đăng nhập và lỗi hệ thống. Tuy nhiên, không bỏ qua mọi lỗi 4xx như “lỗi người dùng”: xoay secret sai hoặc cấu hình PKCE sai có thể làm nhiều request hợp lệ bị từ chối đồng loạt.

## 14. Bài tập áp dụng

Một portal dùng authorization code flow với PKCE, có MFA và một IdP ngoài. Người dùng báo lỗi tăng sau khi đổi cấu hình client. Metrics HTTP tổng thể vẫn cho thấy phần lớn request trả 200 hoặc 302.

Hãy lập kế hoạch điều tra gồm:

1. Sơ đồ những giai đoạn cần có bằng chứng.
2. Các user event, log ứng dụng, ingress và trace cần kiểm tra.
3. Cách nối callback với token request mà không ghi code, state hoặc token thô.
4. Truy vấn phân biệt login thành công nhưng code exchange thất bại với token thành công nhưng API từ chối.
5. Cách kiểm tra pipeline để không suy luận sai từ event bị thiếu.
6. Danh sách dữ liệu cần che và quyền đọc log cần cấp.
7. Một bảng timeline nêu rõ liên kết trực tiếp và liên kết suy đoán.
8. Những metrics nên bổ sung để nhận ra lỗi cùng loại trong lần sau.

Một kết quả điều tra tốt chỉ ra giai đoạn cuối đã thành công, giai đoạn thất bại, bằng chứng nối giữa chúng và giới hạn còn lại. Kết luận phải đủ cụ thể để sửa đúng thành phần, đồng thời không biến hệ thống quan sát thành nơi lưu mật khẩu và token.


