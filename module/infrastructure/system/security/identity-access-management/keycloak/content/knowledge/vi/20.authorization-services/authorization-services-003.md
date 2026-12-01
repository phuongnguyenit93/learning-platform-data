# Phân biệt policy decision point với nơi thực thi quyết định

Keycloak có thể đánh giá một yêu cầu phân quyền và kết luận chủ thể có được phép thực hiện hành động trên tài nguyên hay không. Để kết luận đó bảo vệ được dữ liệu, một thành phần nằm trên đường xử lý thật phải kiểm tra kết quả và chặn hành động không được phép.

Hai trách nhiệm này thuộc về **Policy Decision Point — PDP**, nơi ra quyết định, và **Policy Enforcement Point — PEP**, nơi thực thi quyết định. Hiểu đúng ranh giới giúp tránh tình trạng policy trong Keycloak hoàn toàn hợp lý nhưng API vẫn cho truy cập vì không có bước kiểm tra tương ứng.

Bài học dùng ví dụ dịch vụ `invoice-api`: người dùng muốn đọc hoặc duyệt một hóa đơn. Kiến trúc áp dụng cho ứng dụng và dịch vụ thuộc nhiều nền tảng, không phụ thuộc ngôn ngữ lập trình hay framework.

## 1. Quyết định và thực thi là hai hành động khác nhau

Giả sử hệ thống có quy tắc: chỉ người thuộc bộ phận kế toán và đáp ứng điều kiện tenant mới được duyệt hóa đơn.

- PDP nhận yêu cầu phân quyền, đánh giá những policy có liên quan rồi đưa ra kết quả cho tài nguyên và hành động được hỏi.
- PEP nhận request nghiệp vụ, xác định chính xác tài nguyên và hành động, lấy hoặc kiểm tra quyết định phù hợp, sau đó cho phép hay chặn việc thực hiện.

PDP không tự biết mọi HTTP request đi vào `invoice-api`. Nếu API không đưa yêu cầu tới PDP hoặc không kiểm tra quyền được cấp trong token, policy trung tâm không có cơ hội tác động đến request đó.

| Khía cạnh | PDP | PEP |
|---|---|---|
| Câu hỏi chính | Với dữ liệu đầu vào này, có cấp quyền không? | Request hiện tại có đủ điều kiện để đi tiếp không? |
| Đầu vào điển hình | Danh tính, tài nguyên, scope, thuộc tính và policy | Request thật, token, route, đối tượng nghiệp vụ và quyết định |
| Đầu ra hoặc hành động | Quyết định hoặc tập quyền được cấp | Chặn request hoặc cho phép phần xử lý được bảo vệ chạy |
| Vị trí thường gặp trong bài | Keycloak Authorization Services | Middleware API, gateway được thiết kế phù hợp hoặc lớp kiểm tra tại dịch vụ |
| Sai sót nguy hiểm | Đánh giá sai policy hoặc thiếu dữ liệu đáng tin | Không gọi kiểm tra, hỏi sai quyền, bỏ qua kết quả hoặc kiểm tra sau khi đã sửa dữ liệu |

Tên gọi mô tả vai trò, không bắt buộc mỗi vai trò phải là một máy chủ riêng. Cùng một ứng dụng có thể chứa nhiều điểm thực thi. Trong phạm vi phân quyền tài nguyên của bài này, Keycloak đảm nhiệm vai trò PDP, còn ứng dụng phục vụ tài nguyên cần có PEP. [Kiến trúc Authorization Services](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_overview_architecture) mô tả sự phân chia này.

## 2. Đặt PDP và PEP trong bức tranh đầy đủ

Hai vai trò khác giúp hiểu dữ liệu quyết định đến từ đâu và ai quản lý quy tắc:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| PAP — Policy Administration Point | Quản lý mô hình tài nguyên, scope, permission và policy | Người quản trị cấu hình Authorization Services qua giao diện hoặc API phù hợp |
| PDP — Policy Decision Point | Đánh giá yêu cầu theo policy và dữ liệu hiện có | Keycloak tính quyền `approve` trên tài nguyên hóa đơn |
| PIP — Policy Information Point | Cung cấp thông tin cho quá trình đánh giá | Danh tính, role, group hoặc thuộc tính đã được đưa vào ngữ cảnh đáng tin |
| PEP — Policy Enforcement Point | Áp dụng kết quả tại nơi request có thể gây tác động | `invoice-api` chặn lời gọi duyệt hóa đơn khi không có quyền |

Các vai trò PAP, PDP, PIP và PEP được trình bày trong [tài liệu kiến trúc của Keycloak](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/auth-services-architecture.adoc).

Không nên suy ra rằng Keycloak tự động đọc được mọi trạng thái trong cơ sở dữ liệu nghiệp vụ. Nếu điều kiện phân quyền cần tenant của hóa đơn hoặc trạng thái chứng từ, phải có thiết kế đưa thông tin đó vào quá trình đánh giá hoặc kiểm tra tại API. Dữ liệu do caller tự khai không trở thành dữ liệu đáng tin chỉ vì được gửi đến PDP.

Ví dụ, header `X-Tenant: tenant-a` có thể là lựa chọn tenant mà người dùng muốn truy cập; nó chưa chứng minh người đó thuộc tenant này. API cần đối chiếu danh tính đã xác thực với tenant và đối tượng thực tế.

## 3. Tách xác thực, quyết định phân quyền và thao tác nghiệp vụ

Một token hợp lệ trả lời được một phần câu hỏi về danh tính và ngữ cảnh mà bên phát hành đã xác nhận. Nó không mặc nhiên cho phép mọi thao tác tại API.

Chuỗi xử lý nên có các bước rõ ràng:

1. API xác minh token theo hợp đồng bảo mật: cơ chế chữ ký hoặc kiểm tra phù hợp, issuer, audience dự kiến và thời hạn.
2. API nhận diện chủ thể cùng ngữ cảnh cần thiết từ dữ liệu đã được kiểm chứng.
3. PEP ánh xạ request thành tài nguyên và scope cụ thể.
4. PEP lấy hoặc kiểm tra quyết định phù hợp với cặp tài nguyên và scope đó.
5. Chỉ khi được phép, phần xử lý nghiệp vụ mới có thể thực hiện tác động được bảo vệ.

Không thay bước 4 bằng điều kiện “token có chữ ký đúng”. Cũng không dùng một role bất kỳ trong token để kết luận mọi resource đều được phép nếu mô hình phân quyền thực tế yêu cầu điều kiện theo từng tài nguyên.

Một endpoint có thể yêu cầu cả phân quyền và bất biến nghiệp vụ. Chẳng hạn người dùng có quyền `approve`, nhưng hóa đơn đã bị hủy hoặc số tiền thay đổi trong lúc xử lý. API vẫn phải bảo vệ tính đúng đắn của giao dịch bằng dữ liệu hiện hành và cơ chế nhất quán phù hợp.

## 4. Mô hình tài nguyên phải khớp với điều PEP bảo vệ

Giả sử trong Keycloak, `invoice-api` được cấu hình làm resource server. Hệ thống có một resource đại diện cho hóa đơn `1042`, với các scope `view` và `approve`.

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Resource server | `invoice-api` | Không gian cấu hình Authorization Services cho API |
| Resource | Resource của hóa đơn `1042` | Đối tượng được hỏi quyền |
| Scope | `view`, `approve` | Hành động được bảo vệ |
| Policy | Điều kiện về bộ phận, tenant hoặc thuộc tính đã thiết kế | Quy tắc đánh giá |
| Permission | Liên kết resource hoặc scope với policy | Xác định policy nào áp dụng cho yêu cầu quyền |
| PEP mapping | `POST /invoices/1042/approve` → resource tương ứng, scope `approve` | Nối request thật với mô hình phân quyền |

Các thành phần resource, scope, policy và permission thuộc mô hình Authorization Services; cách biểu diễn chi tiết cần phù hợp quy mô ứng dụng. Có thể dùng resource cho từng đối tượng hoặc mô hình theo loại tài nguyên, nhưng phải hiểu mức chi tiết mà mỗi mô hình thực sự bảo vệ.

Nếu Keycloak chỉ biết một resource chung “hóa đơn”, quyết định về resource đó không tự chứng minh người dùng được đọc hóa đơn của mọi tenant. Kiểm tra cấp đối tượng cần được biểu diễn trong policy và dữ liệu đánh giá hoặc được bổ sung tại API một cách nhất quán.

Mapping tại PEP phải do phía máy chủ quản lý. Với endpoint duyệt hóa đơn, không nhận nguyên một scope từ request body rồi kiểm tra scope đó. Caller có thể gửi `view` để né kiểm tra `approve` nếu API cho phép chọn quyền cần kiểm tra.

Tương tự, không hỏi quyền trên hóa đơn `1042` rồi dùng ID `2048` từ một trường khác để cập nhật. Đối tượng được kiểm tra và đối tượng được tác động phải là cùng một đối tượng theo quy ước định danh của hệ thống.

## 5. Cách thứ nhất: PEP hỏi PDP trong lúc xử lý request

Ở cách này, API xác thực request rồi hỏi Keycloak về quyền cho thao tác đang chuẩn bị thực hiện.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as invoice-api / PEP
    participant K as Keycloak / PDP
    participant D as Dữ liệu hóa đơn
    C->>P: POST /invoices/1042/approve + token
    P->>P: Xác minh token, xác định resource và scope approve
    P->>K: Yêu cầu quyết định cho resource và scope này
    K->>K: Đánh giá policy và permission
    alt Được cấp quyền
        K-->>P: Kết quả cho phép
        P->>D: Duyệt hóa đơn sau kiểm tra nghiệp vụ
        P-->>C: Kết quả
    else Không được cấp quyền
        K-->>P: Từ chối
        P-->>C: Từ chối, không duyệt hóa đơn
    end
```

### 5.1. Ví dụ yêu cầu quyết định của Keycloak

Keycloak 26.2.5 hỗ trợ yêu cầu quyền tại token endpoint bằng UMA grant. Ví dụ sau hỏi một cặp resource và scope, với `response_mode=decision` để lấy kết quả quyết định. `KC_RESOURCE_ID` là ID của resource đã được phía máy chủ xác định; `SUBJECT_ACCESS_TOKEN` là token đại diện cho chủ thể cần được đánh giá.

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/token' \
  --header "Authorization: Bearer ${SUBJECT_ACCESS_TOKEN}" \
  --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:uma-ticket' \
  --data-urlencode 'audience=invoice-api' \
  --data-urlencode "permission=${KC_RESOURCE_ID}#approve" \
  --data-urlencode 'response_mode=decision'
```

Kết quả cho phép có dạng:

```json
{
  "result": true
}
```

`audience` chọn resource server có mô hình quyền cần đánh giá; `permission` chỉ ra tài nguyên và scope cần hỏi. Đây là giao thức cụ thể của Authorization Services, không phải API JSON tùy ý gồm các trường subject, action, resource. Cú pháp và chế độ phản hồi được mô tả trong [Obtaining permissions của Keycloak 26.2.5](https://github.com/keycloak/keycloak/blob/26.2.5/docs/documentation/authorization_services/topics/service-authorization-obtaining-permission.adoc).

Không thay token chủ thể bằng token `client_credentials` của chính API nếu mục tiêu là đánh giá quyền của người gọi. Việc đó có thể khiến PDP đánh giá danh tính máy của API thay vì người dùng. Với các mô hình ủy quyền phức tạp, cần một cơ chế truyền danh tính được thiết kế rõ ràng.

Nếu hỏi nhiều quyền một lần, không suy ra rằng một kết quả tổng thể cho phép nghĩa là mọi resource và scope đều được cấp. Cần hiểu ngữ nghĩa phản hồi và kiểm tra đủ tập quyền mà thao tác nghiệp vụ yêu cầu. Ví dụ trong bài cố ý chỉ hỏi một cặp resource và scope để ranh giới quyết định rõ ràng.

### 5.2. PEP phải xử lý cả lỗi kỹ thuật

PEP chỉ cho thao tác chạy khi nhận được một kết quả cho phép hợp lệ, khớp với yêu cầu đã gửi và đáp ứng hợp đồng tích hợp. Các trường hợp timeout, TLS lỗi, HTTP lỗi hoặc JSON sai cấu trúc không phải kết quả cho phép.

Cần phân biệt hai tình huống:

- PDP đã đánh giá và từ chối: trả kết quả từ chối truy cập theo hợp đồng API, thường là `403` cho chủ thể đã xác thực nhưng không đủ quyền.
- PEP không xác định được quyền vì phụ thuộc gặp lỗi: giữ thao tác không được thực hiện và báo lỗi dịch vụ phù hợp, có thể là `503`, để vận hành nhận diện đúng nguyên nhân.

Cả hai đều không cho thực hiện tác động được bảo vệ, nhưng ý nghĩa vận hành khác nhau. Không biến sự cố Keycloak thành lý do tự động cho phép truy cập.

## 6. Cách thứ hai: PDP cấp quyền trong token, PEP kiểm tra khi nhận request

Keycloak Authorization Services có thể cấp access token chứa quyền được cấp, gọi là **Requesting Party Token — RPT**. PEP sử dụng các quyền này để kiểm soát tài nguyên. Khả năng cấp và thực thi quyền trong RPT được mô tả trong [tổng quan Authorization Services](https://www.keycloak.org/docs/26.2.5/authorization_services/#_overview_architecture).

Luồng khái quát:

1. Chủ thể hoặc thành phần tích hợp theo luồng đã thiết kế yêu cầu quyền từ Keycloak.
2. PDP đánh giá policy và cấp RPT chứa các quyền được chấp thuận.
3. Client gửi RPT đến API.
4. PEP xác minh token rồi kiểm tra đúng resource và scope của request hiện tại.
5. PEP cho phép hoặc chặn thao tác.

Một phần payload minh họa có thể như sau:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "resource-id-of-invoice-1042",
        "scopes": ["view"]
      }
    ]
  }
}
```

Đây chỉ là phần minh họa quyền; token thật còn cần những claim và điều kiện kiểm tra theo cấu hình. Không chấp nhận một JSON rời do caller tự tạo như bằng chứng phân quyền.

Với payload này, PEP có thể nhận diện quyền `view` trên resource tương ứng. Nó không được suy ra có quyền `approve`, cũng không được cho phép xem hóa đơn khác chỉ vì mảng `permissions` không rỗng.

Ở cách này, PDP vẫn là nơi đã đưa ra quyết định để cấp quyền. PEP đang áp dụng kết quả được mang trong token; nó không nhất thiết hỏi lại PDP cho mọi request. Điều này giúp giảm số lần gọi mạng, nhưng quyết định có thể phản ánh trạng thái policy và thuộc tính tại thời điểm đánh giá trước đó.

| Tiêu chí | Hỏi PDP trực tuyến | Kiểm tra quyền trong RPT |
|---|---|---|
| Thời điểm lấy quyết định | Trong luồng request hoặc theo cache quyết định | Khi quyền được cấp vào token, rồi được kiểm tra lúc sử dụng |
| Phụ thuộc mạng trên đường gọi | Thường cần gọi Keycloak khi không có cache phù hợp | Có thể xác minh cục bộ theo kiến trúc token |
| Tác động của thay đổi policy | Được xét ở lần đánh giá tiếp theo; dữ liệu đầu vào vẫn có thể cũ | Token cũ có thể còn mang quyền đã cấp |
| Trách nhiệm PEP | Gửi đúng câu hỏi, nhận và thực thi đúng kết quả | Xác minh token, kiểm tra đủ quyền đúng tài nguyên và hành động |

Không chọn cách tích hợp chỉ vì số lượng HTTP request ít hơn. Cần cân bằng yêu cầu về độ trễ, mức sẵn sàng, tốc độ thay đổi quyền và thời gian chấp nhận quyền cũ tiếp tục có hiệu lực.

## 7. Đặt PEP ở đâu để không bị đi vòng?

### 7.1. PEP trong API

PEP trong API thường gần dữ liệu nghiệp vụ: nó biết object thực tế, tenant, thao tác và trạng thái đối tượng. Điều này thuận lợi cho kiểm tra quyền theo từng hóa đơn và cho việc bảo đảm không có tác động trước khi kiểm tra.

Cần bao phủ mọi đường vào tương đương: REST endpoint, GraphQL resolver, consumer xử lý message, tác vụ nền hoặc đường gọi nội bộ. Bảo vệ một route HTTP không tự bảo vệ một consumer có thể sửa cùng dữ liệu.

### 7.2. PEP tại gateway

Gateway có thể là PEP nếu nó có đủ thông tin để hỏi hoặc kiểm tra đúng quyền, và mọi request liên quan bắt buộc đi qua nó.

Với kiểm tra mức thô, gateway thường biết method, path và danh tính. Với kiểm tra cấp đối tượng, nó có thể không biết hóa đơn thuộc tenant nào hoặc trạng thái hiện hành ra sao. Khi đó API vẫn cần điểm thực thi phù hợp cho những điều kiện còn thiếu.

Nếu API có thể được gọi trực tiếp qua địa chỉ nội bộ mà không có kiểm tra tương đương, caller có thể vượt qua PEP ở gateway. Thiết kế phải bảo đảm ranh giới mạng và danh tính giữa gateway với API, hoặc kiểm tra tại chính API theo mô hình đã chọn.

### 7.3. Giao diện không phải ranh giới bảo vệ dữ liệu

Frontend có thể dùng kết quả quyền để ẩn nút duyệt hóa đơn, giúp trải nghiệm nhất quán hơn. Tuy nhiên người dùng có thể tự gửi HTTP request mà không dùng giao diện. API hoặc thành phần đáng tin trên đường xử lý vẫn phải thực thi quyền.

Nếu frontend gọi PDP và nhận `true`, rồi gửi một trường `allowed=true` cho API, trường đó không phải bằng chứng đáng tin. API phải tự thực thi theo quyết định hoặc token được xác minh theo giao thức đã thiết kế.

## 8. Mã giả cho một PEP có ranh giới rõ ràng

Mã dưới đây mô tả thứ tự trách nhiệm, không phải SDK hoặc API thực thi của Keycloak:

```text
handleApproveInvoice(request):
    identity = verifyAccessToken(request.token)
    if identity is invalid:
        rejectAuthentication()

    invoice = loadMinimalInvoiceMetadata(request.invoiceId)
    target = resolveTrustedAuthorizationResource(invoice)
    requiredScope = "approve"

    decision = evaluatePermission(
        subject = identity,
        resource = target,
        scope = requiredScope,
        trustedContext = buildContext(invoice, identity)
    )

    if decision is unavailable or malformed:
        recordAuthorizationDependencyError()
        stopWithoutApproving()

    if decision does not explicitly allow target and requiredScope:
        recordAuthorizationDenied()
        rejectAuthorization()

    approveInvoiceWithBusinessConsistencyChecks(invoice)
    recordBusinessOutcome()
```

Điểm quan trọng là `requiredScope` được quyết định từ chức năng máy chủ và `target` được giải từ đối tượng thật. Hàm `evaluatePermission` phải được hiện thực theo cách tích hợp đã chọn: gọi PDP trực tuyến hoặc kiểm tra quyền trong token đã xác minh.

Việc tải metadata phải được giới hạn để phục vụ kiểm tra, không vô tình trả dữ liệu nhạy cảm cho caller trước khi phân quyền. Nếu cần tránh tiết lộ đối tượng có tồn tại hay không, thiết kế mã phản hồi và thời điểm phản hồi thống nhất theo yêu cầu hệ thống.

Sau khi PDP cho phép, dữ liệu vẫn có thể thay đổi trước lúc cập nhật. Ví dụ hóa đơn đổi tenant, đổi người sở hữu hoặc bị hủy. Cần kiểm soát tính nhất quán tại dịch vụ dữ liệu: dùng transaction, phiên bản đối tượng hoặc điều kiện cập nhật phù hợp. Một lời gọi quyết định từ xa không tự tạo giao dịch nguyên tử với cơ sở dữ liệu nghiệp vụ.

## 9. Cache và thay đổi quyền: quyết định có thời hạn sử dụng

Cache có thể xuất hiện ở nhiều vị trí: token đang được client giữ, cache quyết định tại PEP, cache metadata tài nguyên hoặc thuộc tính danh tính dùng khi đánh giá. Cần biết chính xác lớp nào đang được sử dụng.

Không cache kết quả chỉ theo user ID. Một người có thể được `view` hóa đơn `1042` nhưng không được `approve` hóa đơn đó, cũng không được xem hóa đơn của tenant khác.

Khóa cache quyết định phải bao gồm các yếu tố thực sự ảnh hưởng đến policy, chẳng hạn issuer, subject, resource server, resource, scope và ngữ cảnh liên quan. Khi không biểu diễn được ngữ cảnh động an toàn trong cache key hoặc không kiểm soát được độ cũ, nên giảm phạm vi cache hoặc hỏi lại theo yêu cầu.

Thay đổi policy không đồng nghĩa mọi kết quả đã cấp đều lập tức biến mất. Với RPT còn hạn hoặc cache còn hiệu lực, PEP có thể tiếp tục thấy quyền cũ theo thiết kế. Token chứa role hoặc thuộc tính cũng có thể phản ánh giá trị ở thời điểm phát hành, ngay cả khi PEP đang hỏi PDP trực tuyến.

Đối với thao tác nhạy cảm như duyệt khoản chi lớn, cần đặt yêu cầu rõ về độ mới của quyền và dữ liệu. TTL ngắn, đánh giá lại hoặc cơ chế vô hiệu hóa phù hợp là lựa chọn kiến trúc cần kiểm chứng, không phải hệ quả tự động của việc dùng Keycloak.

## 10. Những hiểu nhầm thường gây hở kiểm soát

| Hiểu nhầm | Hệ quả | Cách sửa ranh giới |
|---|---|---|
| Đã tạo policy trong Keycloak thì endpoint được bảo vệ | API vẫn chạy mà không hỏi hoặc kiểm tra quyền | Chỉ rõ PEP và nơi nó chặn request trước tác động |
| Token hợp lệ đồng nghĩa được duyệt hóa đơn | Bỏ qua phân quyền theo resource và scope | Tách xác thực khỏi quyết định cho thao tác |
| Có bất kỳ permission nào là đủ | Quyền xem được dùng để duyệt hoặc quyền tài nguyên khác bị tái sử dụng | Khớp chính xác tài nguyên và các scope bắt buộc |
| PDP timeout thì cho đi để tránh gián đoạn | Phụ thuộc gặp sự cố trở thành đường bỏ qua quyền | Chỉ thực hiện khi có kết quả cho phép hợp lệ |
| API gọi PDP bằng danh tính máy của mình để kiểm tra quyền người dùng | Đánh giá nhầm chủ thể | Giữ đúng danh tính mà yêu cầu nghiệp vụ đại diện |
| Gateway đã kiểm tra nên đường nội bộ có thể bỏ kiểm tra | Caller đi vòng qua gateway | Bảo đảm mọi đường vào được bao phủ |
| Ẩn nút trên giao diện là đã thực thi quyền | Người dùng tự gửi request vẫn có thể thực hiện | Thực thi tại thành phần máy chủ đáng tin |
| Mô phỏng Evaluate cho phép thì toàn bộ tích hợp đã đúng | Policy đúng nhưng mapping hoặc PEP sai vẫn không bị phát hiện | Kiểm tra bằng request thật qua đường nghiệp vụ |

Ngoài ra, cần phân biệt chế độ đánh giá policy của resource server trong Keycloak với sự có mặt của PEP tại API. Một chế độ trung tâm có thể cho phép khi thiếu policy hoặc bỏ đánh giá theo cấu hình; dù cấu hình trung tâm chặt chẽ, nó vẫn không tự buộc một API chưa tích hợp phải gọi PDP. Tài liệu [resource server settings](https://www.keycloak.org/docs/26.2.5/authorization_services/index.html#_resource_server_settings) mô tả các chế độ của Keycloak.

## 11. Quan sát được cả quyết định và việc thực thi

Để giải thích một trường hợp truy cập, nên ghi nhận dữ liệu ở nơi thực thi:

- Request ID hoặc trace ID, dịch vụ và môi trường.
- Issuer và định danh chủ thể đã được xác minh.
- Resource và scope mà PEP thực sự kiểm tra.
- Cách lấy quyết định: trực tuyến, quyền trong token hay cache.
- Kết quả phân quyền, lỗi phụ thuộc và kết quả nghiệp vụ tách biệt.
- Thời gian đánh giá hoặc tuổi cache khi có và phù hợp nhu cầu vận hành.

Không ghi access token, credential hoặc toàn bộ dữ liệu nghiệp vụ chỉ để chứng minh đã kiểm tra quyền. Nếu ghi phiên bản policy hoặc mã quyết định, chỉ ghi giá trị thực sự do tích hợp cung cấp hoặc hệ thống triển khai quản lý; không giả định Keycloak luôn trả một trường như vậy cho mọi chế độ phản hồi.

Một kết quả cho phép tại PDP chứng minh điều đã được đánh giá trong ngữ cảnh đó. Một bản ghi tại PEP chứng minh request thật đã được kiểm tra và được cho qua hoặc bị chặn. Kết quả nghiệp vụ tiếp theo mới cho biết việc duyệt hóa đơn có hoàn tất hay không.

## 12. Tiêu chí đánh giá một thiết kế PDP/PEP

Khi xem sơ đồ kiến trúc hoặc tài liệu tích hợp, cần xác định được:

1. Thành phần nào đánh giá policy và thành phần nào chặn thao tác thực tế.
2. Danh tính nào được đánh giá, đến từ nguồn nào và đã được xác minh ra sao.
3. Request được ánh xạ thành resource và scope bằng quy tắc máy chủ nào.
4. Quyền nào phải có đầy đủ, thay vì chỉ kiểm tra có một kết quả dương tính bất kỳ.
5. Điều gì xảy ra khi thiếu mapping, thiếu policy, token sai, PDP từ chối hoặc phụ thuộc mất kết nối.
6. Mọi đường truy cập dữ liệu có đi qua một điểm thực thi phù hợp hay không.
7. Token và cache có thể giữ quyết định cũ trong bao lâu, và hệ thống chấp nhận giới hạn đó đến mức nào.

Thiết kế đạt yêu cầu khi quyết định trung tâm được gắn với đúng request, đúng chủ thể, đúng đối tượng và đúng hành động trước khi có tác động. Tách PDP khỏi PEP giúp quản lý policy tập trung; bảo vệ thực tế vẫn phụ thuộc vào việc điểm thực thi áp dụng đầy đủ và nhất quán quyết định đó.