# Invalid_grant và yêu cầu người dùng đăng nhập lại

## Mục tiêu bài học

Sau bài học, người học có thể giải thích lỗi `invalid_grant` khi đổi refresh token; phân biệt lỗi này với lỗi mạng, lỗi xác thực client và lỗi tạm thời; nhận biết các nguyên nhân thường gặp như token hết hạn, bị thu hồi, không thuộc client hoặc đã bị sử dụng lại sau rotation; quyết định khi nào cần yêu cầu người dùng xác thực lại; và phục hồi phiên an toàn mà không tạo vòng lặp refresh hoặc làm lộ token.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Refresh token dùng để làm gì?

Refresh token là credential được authorization server cấp cho client để xin access token mới khi access token hiện tại hết hạn hoặc không còn đủ thời gian sử dụng. Client gửi refresh token đến token endpoint bằng grant type `refresh_token`, cùng phương thức xác thực client nếu client là confidential client.

Refresh token thường có vòng đời dài hơn access token và có thể cho phép client tiếp tục truy cập mà không yêu cầu người dùng đăng nhập lại mỗi lần. Vì vậy, refresh token là credential nhạy cảm: nếu bị đánh cắp, kẻ tấn công có thể đổi nó lấy access token mới trong phạm vi grant còn hiệu lực.

Ví dụ request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_VALUE
```

Client phải gửi refresh token đến token endpoint của đúng issuer qua HTTPS. Không gửi refresh token đến resource API, UserInfo endpoint, trình duyệt qua URL hoặc hệ thống log.

Nếu refresh thành công, authorization server trả access token mới và có thể trả refresh token mới. Khi server áp dụng refresh token rotation, refresh token cũ bị vô hiệu hóa sau khi đổi thành công; client phải lưu token mới và ngừng dùng token cũ.

## `invalid_grant` có nghĩa là gì?

`invalid_grant` là mã lỗi OAuth 2.0 được token endpoint trả về khi authorization grant hoặc refresh token trong request không hợp lệ, hết hạn, bị thu hồi, không phù hợp với client hoặc không còn được chấp nhận theo trạng thái grant. Với refresh request, đây là dấu hiệu authorization server không chấp nhận refresh token được gửi.

Ví dụ phản hồi:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "The refresh token is invalid or no longer active."
}
```

Nội dung `error_description` chỉ là ví dụ. Authorization server có thể dùng thông báo chung để không tiết lộ token bị thu hồi, hết hạn, đã bị sử dụng lại hay bị vô hiệu hóa vì lý do bảo mật. Client không nên dựa vào văn bản mô tả để suy ra nguyên nhân chính xác.

Khi nhận `invalid_grant`, client phải coi refresh token vừa gửi là không thể sử dụng cho giao dịch hiện tại. Không lặp lại request với chính token đó như thể đây là lỗi tạm thời.

## Các nguyên nhân thường gặp

| Nguyên nhân | Điều có thể đã xảy ra | Hướng xử lý |
|---|---|---|
| Refresh token hết hạn | Token đã vượt quá thời hạn hoặc thời hạn tuyệt đối của grant. | Yêu cầu người dùng thực hiện lại authorization flow nếu ứng dụng cần tiếp tục phiên. |
| Refresh token bị thu hồi | Người dùng, quản trị viên hoặc hệ thống bảo mật đã thu hồi grant/token. | Dừng refresh; yêu cầu người dùng đăng nhập và cấp quyền lại nếu vẫn muốn sử dụng. |
| Refresh token bị rotation thay thế | Server đã cấp token mới và vô hiệu hóa token cũ. | Dùng token mới nhất đã được lưu thành công; nếu không còn token mới hợp lệ, bắt đầu authorization flow mới. |
| Refresh token bị phát lại | Token cũ đã bị dùng lại sau rotation; server có thể xem đây là dấu hiệu credential bị sao chép. | Dừng refresh, xóa credential liên quan và yêu cầu xác thực lại; xử lý cảnh báo bảo mật theo chính sách. |
| Token thuộc client khác | Token được phát hành cho client khác hoặc không khớp client đang gửi. | Kiểm tra client registration, môi trường và kho token; không thử token của client khác. |
| Token sai định dạng hoặc bị cắt/hỏng | Lưu trữ, truyền tải hoặc serialize làm thay đổi giá trị token. | Kiểm tra luồng lưu trữ mà không in token; nếu không thể khôi phục token hợp lệ, yêu cầu authorization mới. |
| Grant hoặc phiên đã bị vô hiệu hóa | Tài khoản bị khóa, phiên bị chấm dứt hoặc policy không còn cho phép refresh. | Tôn trọng quyết định của authorization server và chuyển sang xác thực lại khi phù hợp. |

`invalid_grant` không luôn có nghĩa người dùng nhập sai mật khẩu. Ứng dụng không nên yêu cầu người dùng nhập mật khẩu trực tiếp vào form của mình để xử lý lỗi này; việc xác thực lại phải diễn ra tại OpenID Provider/authorization server thông qua authorization flow.

## Phân biệt `invalid_grant` với các lỗi khác

Không phải mọi lỗi refresh đều cần đăng nhập lại. Phải phân loại lỗi trước khi hành động.

| Lỗi/kết quả | Ý nghĩa thường gặp | Hành động phù hợp |
|---|---|---|
| `invalid_grant` | Refresh token hoặc grant không còn hợp lệ. | Dừng dùng token đó; khởi động lại authorization flow khi cần danh tính/quyền mới. |
| `invalid_client` | Client authentication sai hoặc client không được chấp nhận. | Kiểm tra cấu hình client, secret/certificate và phương thức xác thực; không yêu cầu người dùng đăng nhập lại chỉ vì lỗi này. |
| `invalid_request` | Request thiếu tham số, sai định dạng hoặc không tuân thủ giao thức. | Sửa request; không retry nguyên trạng. |
| `unauthorized_client` | Client không được phép dùng grant hoặc phương thức này. | Kiểm tra cấu hình và chính sách client. |
| `unsupported_grant_type` | Token endpoint không hỗ trợ grant type được gửi. | Kiểm tra endpoint và cấu hình provider. |
| HTTP 429 | Bị giới hạn tần suất. | Tôn trọng `Retry-After`, backoff có giới hạn; không xóa phiên người dùng chỉ vì bị throttling. |
| HTTP 5xx hoặc lỗi mạng | Provider hoặc kết nối tạm thời gặp sự cố. | Retry có giới hạn và backoff; giữ trạng thái hiện tại nếu chưa biết kết quả giao dịch. |
| Timeout không rõ kết quả | Request có thể đã được xử lý nhưng response bị mất. | Xử lý theo chiến lược rotation và tính nguyên tử; không mặc định gửi lại token cũ ngay lập tức. |

Lỗi client như `invalid_client` thường cần đội vận hành sửa cấu hình hoặc credential. Lỗi `invalid_grant` liên quan đến grant/refresh token cụ thể. Lỗi tạm thời có thể retry có kiểm soát; `invalid_grant` không nên được retry bằng cùng refresh token.

## Vì sao phải yêu cầu người dùng đăng nhập lại?

Refresh token cho phép tiếp tục grant đã được cấp trước đó. Khi authorization server từ chối refresh token bằng `invalid_grant`, client không còn cơ sở để lấy access token mới từ grant đó. Nếu ứng dụng cần tiếp tục truy cập API thay mặt người dùng, cần một authorization flow mới để người dùng xác thực và cấp quyền lại theo chính sách.

Với ứng dụng OIDC có người dùng, cách phổ biến là bắt đầu lại Authorization Code Flow, sử dụng PKCE cho public client và có thể dùng PKCE cho confidential client theo chính sách. Người dùng được chuyển đến issuer để đăng nhập hoặc xác nhận phiên SSO hiện có. Authorization server có thể yêu cầu consent lại nếu quyền đã thay đổi hoặc bị thu hồi.

Đăng nhập lại không nhất thiết luôn yêu cầu nhập lại mật khẩu. Nếu OP còn phiên SSO hợp lệ và chính sách cho phép, người dùng có thể được xác thực lại mà không nhập thông tin đăng nhập. Nếu ứng dụng cần xác thực mới, có thể yêu cầu `max_age` phù hợp hoặc `prompt=login` theo OIDC; không sử dụng các tham số này một cách máy móc cho mọi lỗi.

Ứng dụng cần phân biệt hai câu hỏi:

- **Có cần xác thực lại người dùng không?** Phụ thuộc chính sách phiên, mức bảo đảm, thời điểm xác thực và nguyên nhân grant không còn hiệu lực.
- **Có cần xin consent lại không?** Phụ thuộc quyền đã bị thu hồi/thay đổi và chính sách authorization server. Không phải mọi lần đăng nhập lại đều phải yêu cầu consent cho toàn bộ scope cũ.

## Quy trình xử lý `invalid_grant` an toàn

Khi refresh request trả `invalid_grant`, client nên xử lý theo trình tự:

1. Dừng mọi lần refresh đang chờ cho cùng phiên hoặc cùng refresh token.
2. Đánh dấu refresh token đã gửi là không hợp lệ; không đưa nó trở lại hàng đợi hoặc thử lại.
3. Xóa hoặc cách ly credential cũ khỏi kho lưu trữ an toàn theo chính sách.
4. Kiểm tra xem có một refresh request khác đã thành công và lưu token mới hay không. Nếu có, dùng đúng token mới nhất đã được lưu nguyên tử.
5. Nếu không có refresh token mới hợp lệ, chuyển phiên ứng dụng sang trạng thái cần xác thực lại.
6. Thông báo cho người dùng rằng phiên đã hết hiệu lực và yêu cầu họ tiếp tục đăng nhập qua issuer tin cậy.
7. Bắt đầu authorization flow mới với `state`, `nonce` và PKCE phù hợp; kiểm tra callback và xác minh ID token trước khi tạo phiên mới.
8. Chỉ khôi phục dữ liệu ứng dụng không nhạy cảm đã được kiểm tra; không khôi phục access token hoặc quyền cũ từ client state.
9. Ghi sự kiện bảo mật ở mức đủ để điều tra, không ghi refresh token, access token hoặc dữ liệu xác thực.

Nếu ứng dụng không thể chuyển hướng người dùng ngay, có thể giữ một trạng thái cục bộ như `reauthentication_required` và chặn các thao tác cần access token. Không hiển thị giao diện như thể phiên vẫn được xác thực trong khi credential đã không còn khả năng gia hạn.

## Refresh token rotation và phát hiện reuse

Với refresh token rotation, mỗi lần refresh thành công server cấp một refresh token mới và vô hiệu hóa token vừa sử dụng. Client phải thay thế token cũ bằng token mới.

Ví dụ:

```text
Ban đầu:       RT-1 hợp lệ
Refresh RT-1:  server cấp AT-2 và RT-2
Sau thành công: RT-1 bị vô hiệu hóa, RT-2 hợp lệ
Refresh RT-2:  server cấp AT-3 và RT-3
Sau thành công: RT-2 bị vô hiệu hóa, RT-3 hợp lệ
```

Nếu kẻ tấn công hoặc một tiến trình cũ gửi lại `RT-1` sau khi token đã bị thay thế, authorization server có thể phát hiện reuse. Tùy chính sách, server có thể từ chối request và thu hồi cả token family/grant liên quan. Điều này giúp giới hạn thiệt hại khi refresh token bị sao chép.

Khi client nhận response refresh thành công có refresh token mới, phải lưu token mới một cách nguyên tử trước khi cho phép tiến trình khác refresh tiếp. Không giữ token cũ làm phương án dự phòng sau khi đã xác nhận token mới.

## Race condition khi nhiều request cùng refresh

Một lỗi phổ biến xảy ra khi nhiều request đồng thời phát hiện access token sắp hết hạn và cùng gửi refresh token hiện tại. Với rotation, request đầu có thể thành công và làm token cũ mất hiệu lực; request thứ hai gửi lại token cũ có thể nhận `invalid_grant` hoặc kích hoạt reuse detection.

Thiết kế nên có cơ chế **single-flight refresh**:

- Mỗi phiên hoặc token family chỉ có một refresh operation đang hoạt động tại một thời điểm.
- Các request khác chờ kết quả của operation đó thay vì gửi refresh request riêng.
- Khi thành công, cập nhật access token và refresh token mới trong một thao tác lưu trữ nhất quán.
- Khi thất bại bằng `invalid_grant`, chuyển cả phiên sang trạng thái cần xác thực lại; không để request khác tiếp tục dùng token cũ.
- Với nhiều instance/server, dùng khóa phân tán, compare-and-swap hoặc transaction phù hợp; mutex trong một tiến trình không đủ nếu cùng phiên được xử lý ở nhiều máy.

Pseudocode minh họa:

```text
function refreshSession(sessionKey):
    return singleFlight(sessionKey, function():
        current = tokenStore.read(sessionKey)
        result = tokenEndpoint.refresh(current.refreshToken)

        if result.success:
            tokenStore.atomicReplace(
                sessionKey,
                expectedVersion = current.version,
                accessToken = result.access_token,
                refreshToken = result.refresh_token if present else current.refreshToken
            )
            return result.access_token

        if result.error == "invalid_grant":
            tokenStore.markReauthenticationRequired(sessionKey)
            tokenStore.removeInvalidRefreshCredential(sessionKey)
            throw ReauthenticationRequired

        handleOtherTokenEndpointError(result)
    )
```

Đây là pseudocode mô tả nguyên tắc, không phải thư viện hoặc API cụ thể. Cách lưu token cần tuân theo hợp đồng provider. Nếu provider rotation bắt buộc trả refresh token mới, client phải coi việc thiếu token mới trong response thành tình huống cần xử lý theo hợp đồng, không tự đoán rằng token cũ vẫn hợp lệ.

## Timeout sau khi gửi refresh request

Timeout là trường hợp khó: client không nhận được response nên không biết authorization server đã xử lý refresh token hay chưa. Nếu server đã rotation token nhưng response bị mất, refresh token cũ có thể đã bị vô hiệu hóa. Gửi lại token cũ ngay có thể bị coi là reuse.

Client nên:

1. Kiểm tra xem một refresh operation khác có thể đã nhận và lưu token mới hay không.
2. Không để các request song song cùng gửi token cũ.
3. Tuân theo cơ chế retry/grace period do provider công bố nếu có.
4. Nếu không có cơ chế khôi phục được hỗ trợ và không thể xác định token mới, chuyển sang authorization flow mới khi cần tiếp tục phiên.
5. Không tự tạo token, không suy đoán token mới và không gửi refresh token cũ liên tục.

Một số provider có khoảng thời gian grace cho refresh token cũ hoặc cơ chế idempotency riêng. Chỉ dựa vào các cơ chế này khi được tài liệu chính thức của provider xác nhận và đã đánh giá rủi ro replay.

## Access token hiện tại có còn dùng được không?

`invalid_grant` đối với refresh token không tự động chứng minh access token đã phát hành trước đó lập tức mất hiệu lực. Access token có thể vẫn được resource server chấp nhận đến khi hết hạn hoặc bị thu hồi theo cơ chế mà resource server thực thi.

Ứng dụng cần phân biệt:

- Refresh token không còn dùng được để lấy access token mới.
- Access token cũ có thể còn hiệu lực độc lập trong một khoảng thời gian.
- Local application session có thể cần bị kết thúc theo chính sách bảo mật.
- OP SSO session có thể vẫn còn hoặc đã bị hủy; `invalid_grant` không đủ để kết luận trạng thái SSO.

Với dữ liệu nhạy cảm, ứng dụng có thể chặn các thao tác mới ngay khi phát hiện refresh token bị từ chối, dù access token cũ chưa hết hạn. Resource server vẫn phải xác minh access token theo chính sách. Nếu cần thu hồi ngay, authorization server và resource server cần cơ chế thu hồi/introspection hoặc danh sách chặn phù hợp; không giả định mọi JWT tự chứa đều bị vô hiệu hóa tức thì.

## OIDC: refresh không đồng nghĩa xác thực mới

Refresh token giúp client lấy token mới trong grant hiện có. Nó không chứng minh người dùng vừa nhập mật khẩu, hoàn tất MFA hoặc thực hiện xác thực mới.

Với OIDC, khi nghiệp vụ yêu cầu xác thực gần đây hoặc mức bảo đảm cao hơn, client cần kiểm tra chính sách về `auth_time`, `acr` và các điều kiện xác thực liên quan. Có thể yêu cầu `max_age` hoặc `prompt=login` trong authorization request để OP thực hiện xác thực theo yêu cầu. Client phải xác minh các claim trong ID token mới và không coi việc refresh access token là bằng chứng người dùng đã xác thực lại.

Ví dụ: ứng dụng ngân hàng có thể cho phép refresh access token để tiếp tục xem số dư, nhưng yêu cầu xác thực gần đây hoặc MFA khi người dùng thêm người thụ hưởng mới. Đây là hai quyết định khác nhau: gia hạn quyền truy cập kỹ thuật và xác minh mức bảo đảm cho hành động nhạy cảm.

## Người dùng đăng nhập lại như thế nào?

Với ứng dụng web, khi không còn refresh token hợp lệ, backend chuyển phiên sang trạng thái cần xác thực lại và chuyển hướng trình duyệt đến authorization endpoint của issuer đã cấu hình. Luồng mới cần dùng `state` chống CSRF, `nonce` cho OIDC và PKCE theo loại client/chính sách.

Với ứng dụng mobile hoặc public client, khởi động Authorization Code Flow với PKCE qua user-agent phù hợp. Không nhúng client secret và không thu thập mật khẩu của người dùng trong ứng dụng.

Với CLI hoặc thiết bị không thuận tiện mở trình duyệt, có thể khởi động Device Authorization Grant mới nếu authorization server hỗ trợ. Không tái sử dụng `device_code` hoặc `user_code` của giao dịch đã hết hạn/đã kết thúc.

Sau callback, client phải kiểm tra state, issuer và các tham số giao dịch; đổi authorization code tại token endpoint; xác minh ID token gồm chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc; rồi mới tạo phiên ứng dụng mới. Chỉ cấp lại quyền API trong phạm vi token mới được phát hành.

## Consent có cần xin lại không?

`invalid_grant` không tự nói rằng consent đã bị thu hồi. Token có thể hết hạn do chính sách vòng đời, bị rotation thay thế hoặc không còn hợp lệ vì nguyên nhân khác. Authorization server quyết định quyền nào còn được cấp trong lần authorization mới.

Khi bắt đầu lại flow:

- Yêu cầu scope tối thiểu mà chức năng hiện tại cần.
- Không mặc định yêu cầu lại tất cả scope cũ.
- Nếu consent đã bị thu hồi, provider có thể yêu cầu người dùng xem và chấp thuận lại.
- Chỉ dùng `prompt=consent` khi có nhu cầu thực sự và phù hợp với hành vi provider; không dùng để xử lý mọi `invalid_grant`.
- Nếu người dùng từ chối, tôn trọng kết quả và không lặp lại prompt liên tục.

Nếu authorization server cấp scope ít hơn trước, ứng dụng phải cập nhật quyền thực tế và ẩn/chặn chức năng không còn được cấp. Không giữ quyền cũ trong cache chỉ vì giao diện từng hiển thị chúng.

## Ví dụ xử lý trong ứng dụng web

Một cổng quản lý nhân sự có access token hết hạn sau 10 phút và refresh token được rotation. Backend lưu token theo phiên người dùng trong kho mã hóa.

1. Một request cần API nhận thấy access token hết hạn.
2. Backend bắt đầu một refresh operation duy nhất cho phiên đó.
3. Token endpoint trả `invalid_grant`.
4. Backend đánh dấu refresh token không hợp lệ, xóa credential cũ và đặt phiên ở trạng thái `reauthentication_required`.
5. Các request đồng thời chờ operation kết thúc; không tiếp tục gửi refresh token cũ.
6. Ứng dụng hiển thị thông báo phiên đã hết hiệu lực và chuyển người dùng đến issuer.
7. Người dùng hoàn tất Authorization Code Flow với PKCE; backend xác minh callback và ID token.
8. Backend tạo phiên mới và lưu token mới theo đúng chính sách.

Nếu người dùng đóng trình duyệt hoặc hủy đăng nhập, ứng dụng kết thúc phiên cục bộ và yêu cầu đăng nhập khi họ quay lại. Không tiếp tục gửi API bằng token cũ chỉ để tránh làm gián đoạn giao diện.

## Ví dụ xử lý trên mobile

Một ứng dụng mobile lưu refresh token trong kho credential được bảo vệ bởi hệ điều hành. Khi refresh trả `invalid_grant`, ứng dụng:

1. Xóa refresh token không còn hợp lệ khỏi secure storage.
2. Ngừng các tác vụ nền đang phụ thuộc token đó.
3. Đánh dấu tài khoản cần đăng nhập lại và hiển thị trạng thái rõ ràng.
4. Khi người dùng chọn tiếp tục, mở user-agent hệ thống để chạy Authorization Code Flow với PKCE.
5. Xác minh kết quả OIDC, sau đó lưu credential mới vào secure storage.

Không lưu refresh token trong log, clipboard, backup không được bảo vệ hoặc cơ sở dữ liệu ứng dụng dạng rõ. Không yêu cầu người dùng gửi refresh token cho bộ phận hỗ trợ.

## M2M và Client Credentials khác với refresh token người dùng

Trong Client Credentials Grant, workload thường lấy access token mới bằng cách xác thực lại client tại token endpoint. Theo OAuth 2.0, authorization server không nên phát hành refresh token cho Client Credentials Grant. Vì vậy, nếu một dịch vụ M2M gặp lỗi `invalid_grant` trong một luồng refresh mở rộng của nhà cung cấp, cần kiểm tra hợp đồng riêng; không áp dụng máy móc quy trình đăng nhập người dùng.

Với M2M, lỗi có thể yêu cầu workload lấy token mới bằng client authentication hoặc sửa credential/cấu hình. Không chuyển hướng người dùng cuối để đăng nhập nếu giao dịch không có người dùng. Nếu client credential bị thu hồi, quản trị viên hoặc quy trình cấp phát workload cần phát hành credential mới theo chính sách.

## Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Retry vô hạn khi nhận `invalid_grant` | Gây tải, tạo cảnh báo và có thể kích hoạt reuse detection. | Dừng refresh với token đó và chuyển sang reauthentication khi cần. |
| Coi `invalid_client` là lỗi người dùng | Người dùng bị yêu cầu đăng nhập lại dù lỗi nằm ở credential/cấu hình client. | Phân loại lỗi và chuyển cho vận hành xử lý. |
| Nhiều request cùng refresh một token | Rotation có thể làm request sau bị từ chối hoặc bị coi là replay. | Dùng single-flight và cập nhật token nguyên tử. |
| Ghi đè token mới bằng response cũ đến trễ | Token mới nhất bị mất hoặc phiên bị hỏng. | Dùng version/CAS hoặc transaction để chỉ chấp nhận cập nhật hợp lệ. |
| Retry refresh token cũ sau timeout | Server có thể đã rotation; lần gửi lại bị xem là reuse. | Kiểm tra token mới đã lưu, tuân theo grace/idempotency được hỗ trợ hoặc yêu cầu authorization mới. |
| Nghĩ access token cũ lập tức mất hiệu lực | Xử lý sai trạng thái hoặc đánh giá sai rủi ro. | Phân biệt refresh token, access token và local session; kiểm tra theo chính sách resource server. |
| Nghĩ refresh thành công là xác thực mới | Bỏ qua yêu cầu MFA hoặc xác thực gần đây cho hành động nhạy cảm. | Kiểm tra `auth_time`, `acr` và dùng `max_age`/`prompt=login` khi phù hợp. |
| Tự thu thập mật khẩu để phục hồi phiên | Tăng rủi ro lộ credential và phá vỡ ranh giới OIDC. | Chuyển người dùng đến issuer qua authorization flow chuẩn. |
| Luôn yêu cầu lại toàn bộ consent | Gây phiền và yêu cầu dữ liệu/quyền vượt nhu cầu. | Xin scope tối thiểu; để provider quyết định consent cần thiết. |
| Không xóa token sau khi bị từ chối | Ứng dụng có thể tiếp tục sử dụng credential đã biết là không hợp lệ. | Cách ly/xóa credential cũ và chặn thao tác cần token mới. |

## Checklist xử lý `invalid_grant`

- Client có dừng retry với refresh token vừa bị từ chối không?
- Có phân biệt `invalid_grant` với `invalid_client`, `429`, `5xx` và timeout không?
- Có bảo đảm một refresh operation cho mỗi phiên/token family không?
- Nếu rotation, token mới có được lưu nguyên tử trước khi request khác sử dụng không?
- Có xử lý timeout không rõ kết quả mà không phát lại token cũ mù quáng không?
- Credential cũ có được xóa/cách ly khỏi kho lưu trữ an toàn không?
- Phiên có chuyển sang `reauthentication_required` khi không còn refresh token hợp lệ không?
- Luồng đăng nhập lại có dùng issuer tin cậy, state, nonce và PKCE phù hợp không?
- ID token mới có được xác minh đầy đủ trước khi tạo phiên không?
- Có phân biệt việc refresh token bị từ chối với trạng thái access token cũ và local session không?
- Các yêu cầu xác thực gần đây/MFA có kiểm tra `auth_time`, `acr` hoặc `max_age` khi cần không?
- Scope/consent mới có được yêu cầu theo nguyên tắc tối thiểu không?
- Log có tránh ghi access token, refresh token, client secret và dữ liệu xác thực không?
- Với M2M, quy trình phục hồi có dựa trên client credential/workload identity thay vì đăng nhập người dùng không?

## Tự kiểm tra

1. `invalid_grant` tại token endpoint cho biết điều gì khi client đang dùng refresh token?
2. Vì sao client không nên retry vô hạn cùng refresh token sau `invalid_grant`?
3. `invalid_grant` khác `invalid_client` và lỗi mạng tạm thời như thế nào?
4. Refresh token rotation có thể dẫn đến `invalid_grant` ra sao nếu nhiều request refresh đồng thời?
5. Vì sao timeout sau refresh request cần được xử lý thận trọng khi server có rotation?
6. `invalid_grant` có chứng minh access token đang dùng đã lập tức mất hiệu lực không?
7. Refresh access token có chứng minh người dùng vừa xác thực hoặc hoàn tất MFA không?
8. Khi nào ứng dụng cần yêu cầu consent lại và vì sao nên xin scope tối thiểu?
9. Quy trình đăng nhập lại OIDC cần kiểm tra những gì trước khi tạo phiên mới?
10. M2M xử lý việc lấy token mới khác với phiên người dùng như thế nào?

Khi refresh token bị từ chối bằng `invalid_grant`, hãy dừng sử dụng credential đó, phân biệt nguyên nhân giao thức với lỗi tạm thời, xử lý rotation và request đồng thời một cách nhất quán, rồi yêu cầu authorization flow mới nếu ứng dụng cần tiếp tục phiên người dùng. Chỉ tạo phiên mới sau khi callback và ID token được xác minh; không coi refresh là xác thực mới và không suy đoán rằng mọi access token cũ đã tự động bị thu hồi.
