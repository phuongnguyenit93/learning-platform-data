# Invalid_request, unauthorized_client và unsupported_grant_type

Khi OAuth 2.0 client gửi yêu cầu đến authorization server (AS), AS có thể từ chối vì request sai cấu trúc, client không được phép dùng một grant hoặc AS không hỗ trợ loại grant được yêu cầu. Ba lỗi **invalid_request**, **unauthorized_client** và **unsupported_grant_type** thường xuất hiện gần nhau trong log nhưng biểu thị ba nguyên nhân khác nhau. Chẩn đoán đúng giúp sửa đúng lớp cấu hình, tránh nới redirect URI, bỏ client authentication hoặc chuyển sang grant yếu hơn.

**invalid_request** chỉ ra request thiếu hoặc sai tham số/cấu trúc; **unauthorized_client** chỉ ra client đã được nhận diện nhưng không được phép dùng grant/flow; **unsupported_grant_type** chỉ ra AS không hỗ trợ giá trị grant_type được gửi đến token endpoint. Cần xác định endpoint, HTTP method, request parameters và response trước khi kết luận.

## 1. Đọc đúng OAuth error response

RFC 6749 quy định AS trả mã lỗi trong tham số error; có thể kèm error_description để mô tả dễ đọc và error_uri để trỏ đến tài liệu giải thích. Cách trả lỗi phụ thuộc endpoint:

| Vị trí | Hình thức thường gặp | Điều cần kiểm tra |
|---|---|---|
| Authorization endpoint | Redirect về redirect URI hợp lệ với error và có thể có state; hoặc trang lỗi cục bộ nếu không thể redirect an toàn. | Client ID, redirect URI, response type, scope, state và cấu trúc request. |
| Token endpoint | HTTP error response với JSON body chứa error, có thể có error_description và error_uri. | grant_type, tham số grant, client authentication và cấu hình grant của client. |

Ví dụ token endpoint:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_request",
  "error_description": "The grant_type parameter is missing"
}
~~~

Client nên dùng error làm mã máy đọc được. error_description chỉ là thông tin hỗ trợ, có thể khác nhau giữa provider và không nên được parse để điều khiển logic nghiệp vụ. Không hiển thị nguyên mô tả kỹ thuật cho người dùng nếu nó tiết lộ cấu hình hoặc dữ liệu nội bộ.

Không ghi access token, refresh token, authorization code, client secret, private key hoặc toàn bộ Authorization header vào log. Khi điều tra, ghi endpoint, thời điểm, client ID, correlation/request ID, error code và tên tham số liên quan sau khi loại bỏ giá trị nhạy cảm.

## 2. Phân biệt ba mã lỗi

| Mã lỗi | Ý nghĩa theo OAuth 2.0 | Nguyên nhân thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|---|
| invalid_request | Thiếu tham số bắt buộc, giá trị tham số không hợp lệ, tham số lặp hoặc cấu trúc request không hợp lệ. | Thiếu grant_type/code, redirect_uri sai, tham số sai vị trí/encoding, request malformed. | So sánh request thực tế với yêu cầu endpoint và flow. |
| unauthorized_client | Client không được phép sử dụng authorization grant hoặc response type tương ứng. | Grant chưa bật cho client, client type/policy không cho phép flow, response type không đăng ký. | Kiểm tra client registration và policy. |
| unsupported_grant_type | Token endpoint không hỗ trợ giá trị grant_type được gửi. | Sai chuỗi grant type, extension grant chưa được triển khai/bật, gọi nhầm endpoint. | Kiểm tra grant_type chính xác và capability của AS. |

Không suy ra nguyên nhân chỉ từ thông báo UI. Một số provider dùng thông báo chung hoặc mã nội bộ; hãy đối chiếu error code, endpoint và request thực tế với tài liệu provider.

## 3. invalid_request: request sai cấu trúc hoặc thiếu tham số

invalid_request thường chỉ ra lỗi ở request đang gửi, không nhất thiết là lỗi credential hoặc quyền của client. RFC 6749 dùng lỗi này khi request thiếu tham số bắt buộc, có giá trị không hợp lệ, tham số lặp hoặc không đúng cấu trúc.

Ví dụ token request thiếu grant_type:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
~~~

Với Authorization Code Grant, request cần có grant_type=authorization_code và code; redirect_uri phải được gửi khi quy tắc flow yêu cầu đối chiếu với authorization request. Client dùng PKCE phải gửi code_verifier. Confidential client còn phải xác thực theo phương thức đã đăng ký.

Ví dụ cấu trúc cơ bản:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=ORIGINAL_PKCE_VERIFIER
~~~

Nguyên nhân thường gặp:

- Thiếu grant_type, code, refresh_token, client_id hoặc tham số bắt buộc của grant.
- Gửi tham số sai endpoint, ví dụ code_verifier ở authorization endpoint thay vì token endpoint.
- Gửi JSON trong khi token endpoint yêu cầu application/x-www-form-urlencoded theo OAuth core.
- URL/form encoding sai, làm thay đổi redirect_uri, scope hoặc grant parameter.
- Gửi cùng tham số nhiều lần với giá trị khác nhau.
- redirect_uri không giống URI đã dùng trong authorization request hoặc không khớp client registration.
- Dùng tham số extension nhưng AS chưa hỗ trợ hoặc profile yêu cầu khác.

Quy trình xử lý: xác định endpoint; ghi tên tham số nhưng không ghi secret/token; đối chiếu flow; kiểm tra content type và encoding; kiểm tra tham số thiếu/lặp/sai vị trí; đối chiếu redirect_uri; sau đó tạo request mới. Authorization code thường chỉ dùng một lần, không phát lại code cũ nếu không chắc AS chưa tiêu thụ code.

## 4. unauthorized_client: client không được phép dùng flow/grant

unauthorized_client không đồng nghĩa với “client ID hoặc secret sai”. Nó biểu thị client không được phép sử dụng authorization grant hoặc response type theo policy của AS. Client có thể tồn tại và được nhận diện đúng nhưng grant chưa được cấp quyền.

Ví dụ:

- Client web-reporting chỉ đăng ký Authorization Code Grant nhưng ứng dụng gửi grant_type=client_credentials.
- Public client cố dùng grant hoặc phương thức xác thực chỉ được cho phép với confidential client theo policy.
- Client yêu cầu response type/flow không nằm trong cấu hình được phép.
- Grant được bật ở môi trường test nhưng chưa được bật ở production.

Kiểm tra client registration, đặc biệt danh sách grant_types và response_types. Ví dụ:

~~~json
{
  "client_id": "web-reporting",
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"]
}
~~~

Nếu client này gửi Client Credentials Grant, AS có thể trả unauthorized_client vì grant không được bật. Không bật tất cả grant cho mọi client. Chọn flow theo use case: Authorization Code + PKCE cho ứng dụng có người dùng; Client Credentials/workload identity cho dịch vụ máy-máy; Device Authorization cho thiết bị hạn chế nhập liệu nếu AS hỗ trợ.

### Phân biệt với invalid_client

invalid_client liên quan đến xác thực client thất bại, ví dụ secret sai, client không được nhận diện hoặc phương thức xác thực không hợp lệ. unauthorized_client nói về quyền sử dụng grant/flow của client đã được nhận diện.

| Tình huống | Lỗi có thể gặp |
|---|---|
| Client ID không tồn tại hoặc secret không đúng. | invalid_client |
| Client xác thực thành công nhưng grant client_credentials chưa được cho phép. | unauthorized_client |
| Client gửi grant_type sai cú pháp hoặc thiếu tham số. | Có thể là invalid_request hoặc unsupported_grant_type tùy lỗi. |

Không thay secret hoặc reset credential khi response là unauthorized_client; thay đổi đó không sửa quyền grant.

## 5. unsupported_grant_type: AS không hỗ trợ grant được yêu cầu

unsupported_grant_type thường xuất hiện tại token endpoint khi giá trị grant_type không được AS hỗ trợ. Nguyên nhân có thể là sai chính tả/encoding, dùng grant type không được triển khai, extension grant chưa được bật hoặc gọi nhầm endpoint.

Ví dụ các giá trị grant type:

~~~text
authorization_code
refresh_token
client_credentials
urn:ietf:params:oauth:grant-type:device_code
urn:ietf:params:oauth:grant-type:token-exchange
~~~

Các URI trên là ví dụ theo đặc tả tương ứng; khả năng hỗ trợ phụ thuộc AS. Không giả định mọi provider hỗ trợ Device Authorization Grant hoặc Token Exchange.

Kiểm tra grant_type chính xác, đặc biệt URI extension; không gửi nhầm response_type vào grant_type; kiểm tra gateway/proxy có rewrite/decode request không; xác nhận token endpoint đúng issuer; kiểm tra phiên bản AS và capability metadata/tài liệu provider.

Khác biệt cốt lõi:

- **unsupported_grant_type:** AS không hỗ trợ grant type được chỉ định.
- **unauthorized_client:** AS nhận diện client nhưng client không được phép dùng grant đó.

Một AS có thể hỗ trợ client_credentials cho một số client nhưng không cho client web-reporting dùng grant này; đó là unauthorized_client. Nếu AS không triển khai Token Exchange, yêu cầu grant type tương ứng có thể nhận unsupported_grant_type, kể cả khi client được cấu hình đúng cho các grant khác.

## 6. Chẩn đoán theo endpoint và flow

| Giai đoạn | Request chính | Lỗi/điểm cần xem |
|---|---|---|
| Discovery/configuration | Metadata của issuer | Issuer có đúng không; token endpoint là gì; AS có hỗ trợ capability cần dùng không? |
| Authorization endpoint | response_type, client_id, redirect_uri, scope, state, nonce, PKCE challenge | invalid_request do thiếu/sai tham số; unauthorized_client nếu response type/flow không được phép. |
| Token endpoint – authorization code | grant_type=authorization_code, code, redirect_uri, code_verifier | invalid_request do tham số; unauthorized_client do client policy; unsupported_grant_type nếu AS không hỗ trợ grant. |
| Token endpoint – refresh | grant_type=refresh_token, refresh_token | Grant có được phép không; token còn hiệu lực không; rotation/reuse policy ra sao? |
| Token endpoint – client credentials | grant_type=client_credentials, client authentication, scope | Client có được phép dùng grant và scope có hợp lệ không? |
| Token endpoint – extension | URI grant type và tham số extension | AS có triển khai extension và client có quyền sử dụng không? |

Authorization endpoint có quy tắc trả lỗi khác token endpoint. Nếu redirect_uri hợp lệ và AS có thể xác định response an toàn, lỗi có thể được gửi về client qua redirect kèm state. Nếu redirect URI không hợp lệ hoặc không thể tin cậy, AS không được redirect đến URI đó chỉ để báo lỗi; AS có thể hiển thị lỗi cục bộ.

## 7. Quy trình khoanh vùng có thể lặp lại

1. Ghi nhận error code, HTTP status, endpoint, thời điểm, client ID và correlation ID.
2. Xác định authorization endpoint hay token endpoint; không trộn lỗi callback với lỗi đổi token.
3. Xác định flow: Authorization Code, Refresh Token, Client Credentials, Device Authorization hay extension grant.
4. Kiểm tra method, content type, tham số bắt buộc, tên tham số, encoding và tham số trùng.
5. Kiểm tra grant_type có đúng theo đặc tả và AS có hỗ trợ không.
6. Kiểm tra client đã đăng ký grant/response type này chưa và client type có phù hợp không.
7. Nếu lỗi là invalid_client, kiểm tra phương thức và credential; không nhầm với unauthorized_client.
8. Kiểm tra provider-specific policy: consent, scope, resource, tenant, environment hoặc extension configuration.
9. Thử nghiệm có kiểm soát bằng request và mã giao dịch mới; không phát lại authorization code hoặc refresh token đã bị rotation.
10. Cập nhật cấu hình đúng client/environment, thêm regression test và lưu correlation ID.

### Cây quyết định rút gọn

~~~mermaid
flowchart TD
    A[OAuth request thất bại] --> B{Endpoint nào?}
    B -->|Authorization| C{Request thiếu/sai tham số?}
    C -->|Có| D[Kiểm tra client_id, redirect_uri, response_type, scope, state]
    C -->|Không| E[Kiểm tra client policy và response type]
    B -->|Token| F{grant_type có hiện diện và đúng cú pháp?}
    F -->|Không| G[invalid_request: sửa cấu trúc request]
    F -->|Có| H{AS có hỗ trợ grant type?}
    H -->|Không| I[unsupported_grant_type: kiểm tra capability/endpoint]
    H -->|Có| J{Client được phép dùng grant?}
    J -->|Không| K[unauthorized_client: kiểm tra client registration]
    J -->|Có| L[Kiểm tra tham số grant, token và client authentication]
~~~

Cây quyết định giúp định hướng; response thực tế của AS và đặc tả flow vẫn là căn cứ cuối cùng.

## 8. Ví dụ chẩn đoán theo tình huống

**Tình huống A – quên grant_type:** Client gửi authorization code đến token endpoint nhưng thiếu grant_type. AS trả invalid_request. Kiểm tra form body và thêm grant_type=authorization_code đúng vị trí; không thay client secret hoặc bật grant mới.

**Tình huống B – client chưa được bật Client Credentials:** Service xác thực thành công nhưng gửi grant_type=client_credentials trong khi registration chỉ cho authorization_code và refresh_token. AS trả unauthorized_client. Nếu use case máy-máy là đúng, cấu hình confidential client riêng với quyền tối thiểu; không bật grant cho browser client.

**Tình huống C – AS không hỗ trợ Token Exchange:** Client gửi urn:ietf:params:oauth:grant-type:token-exchange nhưng AS không triển khai RFC 8693. AS trả unsupported_grant_type. Xác nhận capability/provider version; không tự đổi grant type sang giá trị khác.

**Tình huống D – nhầm invalid_client:** Secret sai có thể tạo invalid_client; secret đúng nhưng client không được phép dùng grant có thể tạo unauthorized_client. Kiểm tra client authentication riêng với grant authorization.

## 9. Bảo mật log, retry và xử lý lỗi ở client

Nên ghi timestamp, environment, issuer alias, endpoint name, client ID, grant/response type, error code, HTTP status, correlation ID, tên tham số thiếu/sai và provider request ID nếu có.

Không ghi authorization code, access token, refresh token, ID token, device code, client secret, private key, client assertion, Authorization header, PKCE verifier, session cookie, CSRF token hoặc URL callback chứa code/state.

Không retry vô hạn với invalid_request, unauthorized_client hoặc unsupported_grant_type; đây thường là lỗi cấu hình/request cần sửa. Retry chỉ phù hợp với lỗi tạm thời theo policy, có backoff và giới hạn. Không phát lại authorization code đã dùng hoặc refresh token đã rotation; hãy bắt đầu giao dịch mới theo đúng flow.

Client nên hiển thị thông báo an toàn, dễ hiểu cho người dùng, đồng thời giữ error detail kỹ thuật ở log nội bộ có kiểm soát. Không hiển thị nguyên error_description nếu nội dung có thể tiết lộ cấu hình hoặc dữ liệu nhạy cảm.

## 10. Checklist trước khi kết luận và sửa lỗi

1. Đã xác định lỗi phát sinh ở authorization endpoint hay token endpoint.
2. Đã ghi đúng error, HTTP status và correlation ID.
3. Đã xác định flow/grant mà client thực sự muốn dùng.
4. invalid_request: đã kiểm tra tham số bắt buộc, tham số lặp, content type, encoding và redirect URI.
5. unauthorized_client: đã kiểm tra grant/response type được phép trong client registration và policy của AS.
6. unsupported_grant_type: đã kiểm tra giá trị grant type chính xác, endpoint và capability của AS.
7. Đã phân biệt unauthorized_client với invalid_client (xác thực client thất bại).
8. Đã kiểm tra public/confidential client và phương thức client authentication phù hợp.
9. Đã kiểm tra environment/config version để tránh khác biệt giữa test và production.
10. Không bật grant không cần thiết hoặc hạ cấp flow chỉ để làm lỗi biến mất.
11. Không ghi token, code, secret, verifier, cookie hoặc private key vào log.
12. Có regression test cho request đúng, request thiếu tham số, grant không được phép và grant không được hỗ trợ.

invalid_request, unauthorized_client và unsupported_grant_type lần lượt chỉ ra lỗi cấu trúc request, quyền sử dụng grant của client và khả năng hỗ trợ grant của AS. Chẩn đoán chính xác cần đọc endpoint, request và response cùng nhau. Khi phân biệt được ba lớp này, nhóm vận hành có thể sửa tham số, client registration hoặc capability của authorization server đúng nơi, đồng thời giữ nguyên các lớp bảo vệ OAuth/OIDC.
