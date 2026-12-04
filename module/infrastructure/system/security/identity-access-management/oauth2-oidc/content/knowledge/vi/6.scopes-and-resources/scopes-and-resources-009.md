# Không dùng một token cho mọi API hoặc mọi môi trường

Access token là credential mang quyền truy cập trong một ngữ cảnh cụ thể. Một token được cấp cho Calendar API không nên được dùng để gọi Billing API; token dành cho môi trường staging cũng không nên được chấp nhận ở production. Việc giới hạn token theo tài nguyên đích, client, chủ thể, scope và môi trường giúp giảm phạm vi ảnh hưởng khi token bị lộ hoặc một dịch vụ bị cấu hình sai.

Trong OAuth 2.0, authorization server cấp token theo grant và chính sách đã xác định. Client gửi access token đến resource server; resource server xác minh token và thực thi quyền trên API cùng tài nguyên cụ thể. OpenID Connect (OIDC) bổ sung xác thực danh tính cho client, nhưng ID token không thay thế access token khi gọi API. Bài học này tập trung vào cách ràng buộc access token theo đúng API và môi trường trong các ứng dụng web, mobile và dịch vụ.

## Vì sao không nên tái sử dụng một token ở mọi nơi?

Giả sử một nền tảng có các API sau:

- `profile-api`: đọc hồ sơ người dùng.
- `calendar-api`: đọc và cập nhật sự kiện lịch.
- `billing-api`: xem hóa đơn và thông tin thanh toán.

Nếu authorization server cấp một access token có quyền rộng và tất cả API đều chấp nhận token đó, việc lộ token từ một thành phần có thể mở đường truy cập đến nhiều dịch vụ. Một lỗi cấu hình tại một API cũng có thể làm lộ dữ liệu nằm ngoài mục đích ban đầu của client. Đây là rủi ro do token có phạm vi quá rộng và do các resource server không kiểm tra đúng đích nhận.

Ràng buộc token theo từng resource server tạo ra các giới hạn rõ ràng:

1. **Giới hạn audience:** token chỉ dành cho API hoặc resource server được chỉ định.
2. **Giới hạn scope:** token chỉ mang những thao tác cần thiết tại API đó.
3. **Giới hạn chủ thể và client:** token gắn với user hoặc workload, cùng client đã được cấp quyền.
4. **Giới hạn môi trường:** token của development, test, staging và production thuộc các miền tin cậy tách biệt.
5. **Giới hạn thời gian:** token có thời hạn phù hợp, giúp giảm khoảng thời gian sử dụng nếu credential bị lộ.

Các giới hạn này bổ sung cho nhau. Scope hẹp không bù được audience sai; audience đúng cũng không bù được scope quá rộng hoặc quyền đối với tài nguyên cụ thể không được kiểm tra.

## Audience xác định token dành cho ai

Audience (`aud`) cho biết resource server nào được phép nhận token theo profile token đã thỏa thuận. Với JWT access token, claim `aud` thường chứa một hoặc nhiều định danh tài nguyên. Với opaque token, thông tin audience có thể được trả về qua introspection. Cách biểu diễn và quy tắc so khớp phải theo hợp đồng giữa authorization server và resource server.

Ví dụ minh họa hai access token riêng biệt:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/calendar",
  "scope": "calendar.events.read",
  "exp": 1796400900
}
```

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/billing",
  "scope": "billing.invoices.read",
  "exp": 1796400900
}
```

Hai payload trên chỉ minh họa ý tưởng, không phải token thực. Token thứ nhất dành cho Calendar API và scope đọc sự kiện; token thứ hai dành cho Billing API và scope đọc hóa đơn. Một client có thể cần cả hai quyền, nhưng authorization server nên cấp token phù hợp cho từng tài nguyên thay vì tạo một token tổng quát rồi để mọi API tự suy đoán.

Resource server phải xác minh `aud` của token khớp với định danh resource server hiện tại theo đúng quy tắc của profile. Nếu Calendar API nhận token có audience chỉ dành cho Billing API, Calendar API phải từ chối. Không được chấp nhận token chỉ vì chữ ký hợp lệ hoặc scope có tên tương tự.

Một số định dạng và profile cho phép `aud` có nhiều giá trị. Tuy nhiên, việc đưa nhiều API vào cùng một audience làm tăng số nơi có thể sử dụng token. Chỉ sử dụng nhiều audience khi kiến trúc và hợp đồng thực sự yêu cầu, tất cả resource server có chính sách tương thích và rủi ro được đánh giá. Mặc định nên giới hạn token cho đúng resource cần gọi.

## Scope không thay thế audience

Scope mô tả loại hành động client được phép yêu cầu hoặc đã được cấp. Audience xác định nơi token được sử dụng. Hai trường trả lời hai câu hỏi khác nhau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Audience | Token được gửi đến API nào? | `https://api.example.com/calendar` |
| Scope | Client được làm gì tại API đó? | `calendar.events.read` |
| Subject/client | Ai hoặc workload nào đang đại diện trong yêu cầu? | `sub=user-4821`, `client_id=calendar-mobile` |
| Thời hạn | Token còn hiệu lực trong khoảng nào? | `exp` hoặc `expires_in` theo hợp đồng |

Không nên dùng scope để đoán audience. Hai API có thể cùng dùng tên scope `read`, nhưng quyền đọc tại mỗi API có ngữ nghĩa và dữ liệu khác nhau. Ngược lại, một audience đúng không đồng nghĩa token được phép thực hiện mọi thao tác trên API đó. Resource server phải xác minh token, scope, subject/client và quyền đối với đối tượng cụ thể.

Ví dụ, token dành cho Calendar API với scope `calendar.events.read` vẫn không tự động cho phép người dùng đọc lịch của một tổ chức khác. API phải kiểm tra quan hệ giữa subject và lịch, workspace hoặc tenant được yêu cầu. Nếu bỏ qua kiểm tra cấp đối tượng, hệ thống có thể mắc lỗi Broken Object Level Authorization (BOLA), còn thường được gọi là IDOR.

## Yêu cầu token cho đúng tài nguyên

Client cần nêu rõ tài nguyên đích theo cách authorization server hỗ trợ. Một cơ chế tiêu chuẩn là Resource Indicators for OAuth 2.0 (RFC 8707), trong đó client có thể gửi tham số `resource` để chỉ định tài nguyên mà access token cần dùng. Authorization server quyết định có chấp nhận resource đó hay không, có thể giới hạn scope và audience theo đăng ký client, consent và chính sách.

Ví dụ minh họa một authorization request:

```text
GET https://identity.example.com/authorize?
    response_type=code&
    client_id=work-app&
    redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
    scope=openid%20calendar.events.read&
    resource=https%3A%2F%2Fapi.example.com%2Fcalendar&
    state=<random-state>&
    code_challenge=<pkce-challenge>&
    code_challenge_method=S256
```

Tham số `resource` là một ví dụ theo RFC 8707; không phải authorization server nào cũng hỗ trợ hoặc dùng cùng chính sách. Client phải kiểm tra metadata và tài liệu của issuer. Nếu không hỗ trợ resource indicators, client cần dùng cơ chế cấu hình tài nguyên đã được nhà cung cấp công bố; không tự thêm tham số không được hỗ trợ và không giả định server sẽ ràng buộc audience theo ý muốn.

Đối với token request, cách chỉ định resource cũng tùy grant và hỗ trợ của authorization server. Client nên dùng một định danh resource đã đăng ký và được tin cậy, không lấy URL tùy ý từ đầu vào người dùng. Authorization server phải kiểm tra client được phép xin token cho resource đó, sau đó phát hành token với audience và quyền phù hợp.

## Mỗi môi trường là một miền tin cậy riêng

Các môi trường development, test, staging và production có dữ liệu, người dùng, khóa, client và mục tiêu vận hành khác nhau. Dùng chung token hoặc cấu hình tin cậy giữa các môi trường có thể khiến token thử nghiệm truy cập dữ liệu thật, hoặc khiến credential production bị lộ qua pipeline kiểm thử.

Ví dụ, một hệ thống có thể tách môi trường như sau:

| Môi trường | Authorization server / issuer | Resource server | Client và dữ liệu |
|---|---|---|---|
| Development | Issuer riêng cho dev | API dev | Client ID và dữ liệu thử nghiệm |
| Staging | Issuer hoặc tenant riêng cho staging | API staging | Client ID, callback và dữ liệu staging |
| Production | Issuer production được kiểm soát chặt | API production | Client ID, callback và dữ liệu thật |

Tên miền trên chỉ mang tính minh họa. Điều cốt lõi là mỗi môi trường phải có cấu hình trust được quản lý riêng. Production API không nên tin issuer dev hoặc staging; issuer production không nên phát hành token có audience là API staging trừ khi có trường hợp tích hợp được phê duyệt rõ ràng.

Các cấu hình cần tách biệt gồm:

- Issuer, tenant hoặc authorization server; resource server phải kiểm tra đúng issuer của môi trường.
- Client registration, `client_id`, redirect URI, client authentication và secret/key tương ứng.
- Audience/resource identifier và scope được cấp cho từng API trong từng môi trường.
- Khóa ký, JWKS, chứng thư, khóa DPoP hoặc mutual TLS; không dùng chung khóa bí mật giữa các môi trường nếu không có thiết kế tin cậy được đánh giá.
- Token, refresh token, consent và phiên người dùng; không sao chép credential production vào môi trường thử nghiệm.
- Endpoint discovery, token, revocation và introspection; không để cấu hình staging trỏ nhầm sang production hoặc ngược lại.

Việc tách biệt không chỉ là dùng hostname khác. Resource server phải xác minh issuer, audience và khóa theo cấu hình môi trường của chính nó. Nếu một staging API chấp nhận token production, hoặc production API chấp nhận token staging, ranh giới môi trường đã bị phá vỡ.

## Không chuyển tiếp token đến API khác một cách tùy tiện

Trong kiến trúc microservices, một service có thể nhận request từ client rồi cần gọi service phía sau. Một lỗi thường gặp là chuyển tiếp nguyên access token đầu vào đến mọi dịch vụ downstream. Cách này chỉ phù hợp khi token thực sự được phát hành cho resource server nhận tiếp theo và hợp đồng cho phép chuyển tiếp. Nếu audience của token là API gateway hoặc service A, service B không nên chấp nhận token đó chỉ vì nó đã được service A xác minh.

Có ba hướng thiết kế thường gặp:

1. **Token riêng cho từng API:** client lấy access token có audience phù hợp cho từng resource server cần gọi. Đây là lựa chọn đơn giản khi client có thể tương tác trực tiếp với authorization server.
2. **Backend lấy token thay mặt workload hoặc người dùng:** backend xác thực với authorization server theo grant phù hợp và lấy token có audience của dịch vụ downstream. Cần bảo đảm ngữ nghĩa delegation và quyền được cấp rõ ràng.
3. **Token exchange:** nếu authorization server hỗ trợ OAuth 2.0 Token Exchange (RFC 8693), service có thể đổi token đầu vào lấy token mới có audience và quyền giới hạn cho downstream service. Việc đổi token phải tuân theo chính sách trust và delegation của authorization server.

Token exchange không phải cơ chế tự động có sẵn trong mọi OAuth server. Không được tự tạo token mới hoặc sửa claim `aud` của token cũ. Resource server phải xác minh token do issuer đáng tin cậy phát hành, và token mới phải thể hiện đúng chủ thể, actor, audience, scope cùng chuỗi delegation theo hợp đồng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Service A
    participant AS as Authorization server
    participant B as Service B
    C->>A: Request + token có aud=A
    A->>A: Xác minh token cho A
    A->>AS: Token exchange (nếu được hỗ trợ)
    AS-->>A: Token mới có aud=B và scope giới hạn
    A->>B: Request + token có aud=B
    B->>B: Xác minh token dành cho B
    B-->>A: Kết quả
    A-->>C: Kết quả phù hợp
```

Sơ đồ minh họa token exchange theo chính sách. Nếu authorization server không hỗ trợ hoặc không cho phép delegation, service cần dùng cơ chế xác thực service-to-service được thiết kế riêng; không chuyển tiếp token sai audience.

## Resource server phải kiểm tra gì?

Trước khi xử lý request, resource server cần thực hiện các bước theo profile token và hợp đồng của issuer:

1. Xác minh token được phát hành bởi issuer tin cậy của môi trường hiện tại.
2. Kiểm tra audience khớp với resource server hoặc API đang nhận request.
3. Kiểm tra thời hạn và trạng thái token; với JWT thì kiểm tra chữ ký và claim theo profile, với opaque token thì dùng introspection hoặc cơ chế đã thỏa thuận.
4. Kiểm tra scope cần thiết cho endpoint và hành động.
5. Kiểm tra subject, client hoặc workload có quyền trên đối tượng, tenant và workspace được yêu cầu.
6. Áp dụng chính sách bổ sung như trạng thái tài khoản, mức rủi ro, ràng buộc người giữ token và giới hạn tốc độ nếu phù hợp.

Nếu token không hợp lệ, hết hạn hoặc sai audience, API thường trả `401 Unauthorized` với challenge phù hợp. Nếu token hợp lệ nhưng thiếu scope hoặc quyền trên đối tượng, API thường trả `403 Forbidden`. Phản hồi không nên tiết lộ token hoặc chi tiết nội bộ của quy trình xác minh.

## Ví dụ: ứng dụng quản lý công việc gọi nhiều API

Lan dùng một ứng dụng web để quản lý công việc. Ứng dụng cần đọc hồ sơ, đọc sự kiện lịch và xem hóa đơn. Ba API nằm ở ba resource server riêng.

1. Ứng dụng yêu cầu quyền cần thiết theo từng tài nguyên, hoặc dùng cơ chế được authorization server hỗ trợ để nhận token phù hợp cho từng audience.
2. Authorization server cấp token hồ sơ với audience của Profile API và scope `profile.read`.
3. Ứng dụng nhận token lịch với audience của Calendar API và scope `calendar.events.read`.
4. Khi tính năng thanh toán cần xem hóa đơn, ứng dụng nhận token khác với audience của Billing API và scope `billing.invoices.read` theo consent/chính sách.
5. Mỗi API chỉ chấp nhận token dành cho chính API đó, xác minh issuer và thời hạn, kiểm tra scope rồi kiểm tra Lan có quyền trên hồ sơ, lịch hoặc hóa đơn cụ thể hay không.
6. Khi triển khai sang staging, ứng dụng dùng client registration, issuer, token và API staging. Production API chỉ tin issuer và audience production đã cấu hình.

Nếu token lịch bị lộ, token đó không nên mở quyền xem hóa đơn. Nếu token staging bị lộ, token đó không nên truy cập dữ liệu production. Những giới hạn này giúp khoanh vùng tác động của sự cố và giảm rủi ro do cấu hình nhầm.

## Nguyên tắc thiết kế

- Cấp token theo đúng resource server và audience; tránh token dùng chung cho nhiều API nếu không có lý do kiến trúc rõ ràng.
- Cấp scope tối thiểu cho từng API; không dùng scope rộng để thay thế kiểm tra quyền trên đối tượng.
- Tách issuer, client, khóa, redirect URI, audience và dữ liệu giữa dev, test, staging và production.
- Resource server phải xác minh issuer, audience, thời hạn, trạng thái, scope và quyền tài nguyên trước khi xử lý request.
- Không chuyển tiếp token đến service khác nếu audience không dành cho service đó; dùng token riêng hoặc token exchange khi được hỗ trợ và cho phép.
- Không sửa claim hoặc tự tạo token để đổi audience; chỉ authorization server đáng tin cậy mới phát hành token.
- Giữ thời hạn token hợp lý, bảo vệ refresh token và có quy trình thu hồi khi credential bị lộ.
- Ghi log các quyết định xác thực/ủy quyền ở mức đủ điều tra nhưng không ghi giá trị token hoặc bí mật.

Các nguyên tắc này áp dụng cho ứng dụng web, SPA, mobile, API gateway và microservices. Công nghệ triển khai có thể khác nhau, nhưng ranh giới audience, scope và môi trường phải được thực thi ở resource server và trong cấu hình tin cậy của authorization server.

## Tự kiểm tra

1. Audience và scope trả lời hai câu hỏi khác nhau như thế nào?
2. Vì sao Calendar API phải từ chối token chỉ có audience dành cho Billing API, kể cả khi chữ ký token hợp lệ?
3. Vì sao staging token không nên được chấp nhận ở production?
4. Khi Service A cần gọi Service B nhưng token đầu vào có audience là A, có những cách thiết kế nào an toàn?
5. Token exchange có cho phép service tự sửa `aud` của token cũ không? Giải thích.

Người học nắm vững bài này khi có thể thiết kế token theo đúng API và môi trường, giải thích được audience khác scope ra sao, và chỉ ra cách xử lý an toàn khi một dịch vụ cần gọi dịch vụ downstream.
