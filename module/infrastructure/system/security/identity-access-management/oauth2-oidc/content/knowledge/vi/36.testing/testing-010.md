# Logout cục bộ, provider và back-channel

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào kiểm thử logout ở ba phạm vi: kết thúc phiên tại ứng dụng relying party (RP), đăng xuất tại OpenID Provider (OP/identity provider) và nhận thông báo Back-Channel Logout từ OP.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Logout là quy trình quản lý phiên có nhiều thành phần; một thao tác xóa cookie ở trình duyệt không tự động kết thúc phiên tại OP, các RP khác hoặc thu hồi mọi token đã phát hành.

## Phân biệt các phạm vi logout

Trong một hệ thống OIDC, người dùng có thể có nhiều phiên đồng thời: phiên tại RP, phiên SSO tại OP và phiên ở các ứng dụng khác đã dùng cùng OP. Cần xác định rõ thao tác logout nào đang được thực hiện.

| Phạm vi | Thành phần bị tác động | Điều không được mặc định |
|---|---|---|
| Local RP logout | Phiên và cookie của ứng dụng hiện tại; có thể xóa token cục bộ và thu hồi refresh token theo chính sách. | Không tự kết thúc phiên SSO tại OP hoặc phiên của RP khác. |
| RP-Initiated Logout / provider logout | RP điều hướng người dùng đến OP để kết thúc phiên provider theo khả năng của OP. | Không bảo đảm mọi RP khác lập tức kết thúc phiên nếu không có cơ chế thông báo và xử lý tương ứng. |
| Back-Channel Logout | OP gửi thông báo server-to-server đến endpoint của RP để RP vô hiệu hóa các phiên được chỉ định. | Không phụ thuộc browser đang mở, nhưng cần xử lý token, phiên và lỗi giao nhận đúng cách. |

Front-Channel Logout là cơ chế OP thông báo cho RP qua browser, thường bằng iframe hoặc điều hướng. Nó có thể bổ sung cho trải nghiệm logout nhưng phụ thuộc browser và cookie; chính sách chống theo dõi, chặn cookie bên thứ ba hoặc đóng tab có thể ảnh hưởng việc nhận thông báo. Bài này tập trung vào local, provider và back-channel; khi hệ thống có front-channel, cần kiểm thử riêng và không xem nó là thay thế cho xác minh thông báo server-to-server.

## Mô hình phiên cần kiểm thử

Ví dụ một người dùng đăng nhập vào ứng dụng A qua OP. Ứng dụng A tạo phiên cục bộ và lưu liên kết với subject cùng session identifier từ ID token nếu có. Người dùng cũng có thể đăng nhập vào ứng dụng B qua cùng OP.

```mermaid
flowchart TD
    U[Người dùng và browser] --> RP1[RP A: phiên ứng dụng A]
    U --> OP[OP / Identity Provider: phiên SSO]
    OP --> RP2[RP B: phiên ứng dụng B]
    OP -->|Back-channel Logout Token| RP1
    OP -->|Back-channel Logout Token| RP2
```

Một logout ở RP A có thể chỉ xóa phiên A. Khi RP A khởi tạo provider logout, OP có thể kết thúc phiên SSO. Nếu OP hỗ trợ Back-Channel Logout và các RP đã đăng ký endpoint, OP có thể gửi Logout Token để từng RP tìm và vô hiệu hóa phiên liên quan.

Mỗi RP cần có cách liên kết phiên cục bộ với danh tính OIDC đã xác minh. Thông thường lưu issuer (`iss`), subject (`sub`) và session ID (`sid`) nếu OP cung cấp. Không dùng `sub` đơn lẻ như định danh toàn cục giữa các issuer. `sid` nhận diện phiên OP trong phạm vi issuer/client theo đặc tả; cần lưu đúng liên kết khi tạo phiên.

## 1. Local RP logout

Local logout là thao tác ứng dụng kết thúc phiên của chính nó. Đây là hành vi cơ bản mà RP phải thực hiện ngay cả khi OP không hỗ trợ logout liên bang.

### Quy trình logout cục bộ

1. Nhận yêu cầu logout từ phiên hiện tại; với request thay đổi trạng thái, bảo vệ CSRF theo kiến trúc cookie/session.
2. Vô hiệu hóa session phía server để session ID cũ không còn được chấp nhận.
3. Xóa cookie phiên ở browser bằng cookie có cùng tên, `Path` và `Domain` tương ứng; giữ đúng thuộc tính `Secure`, `HttpOnly` và `SameSite` theo thiết kế.
4. Xóa token và dữ liệu xác thực được lưu cục bộ trong phạm vi ứng dụng, gồm access token, refresh token, ID token và cache nhạy cảm nếu ứng dụng đang giữ chúng.
5. Nếu chính sách yêu cầu, gửi refresh token đến revocation endpoint của authorization server theo RFC 7009; không ghi token vào log.
6. Chuyển người dùng đến trang đã định trước và hiển thị trạng thái logout rõ ràng.

Với ứng dụng dùng BFF, backend phải hủy phiên server-side và xóa cookie phiên ở browser. Với SPA giữ token trong bộ nhớ, ứng dụng phải xóa state token và cache; tuy nhiên, việc xóa ở một tab không thu hồi bản sao đã bị sao chép hoặc token đang được tiến trình khác giữ.

### Những điểm cần xác minh

- Session ID cũ bị từ chối ngay cả khi browser gửi lại cookie cũ.
- Cookie được xóa với đúng thuộc tính/path/domain; cookie có `Path` khác có thể vẫn tồn tại.
- Refresh token được xử lý theo chính sách; lỗi từ revocation endpoint không làm phiên RP tiếp tục hoạt động.
- Trang sau logout không tự đăng nhập lại bằng một phiên RP còn sót hoặc token cache cũ.
- Back button, tab khác và request đang chạy không khôi phục được phiên đã kết thúc.
- Một RP logout không vô tình xóa phiên của tenant hoặc tài khoản khác trên cùng browser.

Local logout nên kết thúc phiên RP trước, sau đó mới thực hiện các thao tác mạng như thu hồi refresh token. Nếu authorization server không sẵn sàng, ứng dụng vẫn phải giữ trạng thái local đã logout và ghi nhận công việc thu hồi cần retry theo chính sách.

## 2. Provider logout bằng RP-Initiated Logout

OIDC RP-Initiated Logout cho phép RP yêu cầu OP đăng xuất người dùng. RP thường điều hướng browser đến `end_session_endpoint` được công bố trong OpenID Provider Configuration.

Các tham số thường gặp:

| Tham số | Vai trò |
|---|---|
| `id_token_hint` | ID token đã phát hành trước đó, giúp OP nhận diện phiên/người dùng và RP liên quan. Đây là dữ liệu nhạy cảm, không ghi vào log. |
| `post_logout_redirect_uri` | URI mà OP có thể chuyển browser về sau khi logout; phải được đăng ký trước theo chính sách OP. |
| `state` | Giá trị do RP tạo để liên kết phản hồi sau logout với giao dịch logout đang chờ. |
| `client_id` | Có thể được dùng trong một số trường hợp theo đặc tả/triển khai, chẳng hạn khi xác định client mà không có `id_token_hint`. |
| `logout_hint` | Gợi ý định danh người dùng cho OP nếu triển khai hỗ trợ; không thay thế xác minh phiên hoặc `id_token_hint`. |

Ví dụ minh họa:

```http
GET /logout?
  id_token_hint=<previous-id-token>&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Fsigned-out&
  state=<random-logout-state>
```

Đường dẫn `/logout` chỉ là ví dụ; RP phải lấy `end_session_endpoint` từ metadata OP đáng tin cậy. Các tham số và yêu cầu cụ thể phụ thuộc đặc tả OIDC RP-Initiated Logout cùng khả năng của OP.

### Quy trình kiểm thử provider logout

1. RP kết thúc hoặc đánh dấu phiên local theo chính sách trước khi điều hướng, để người dùng không còn được coi là đăng nhập tại RP nếu OP gặp lỗi.
2. RP tạo `state` ngẫu nhiên và lưu transaction logout tạm thời gắn với phiên/browser hiện tại.
3. RP gửi browser đến `end_session_endpoint` của đúng OP, kèm `id_token_hint` và `post_logout_redirect_uri` đã đăng ký khi phù hợp.
4. OP xử lý phiên provider và có thể yêu cầu tương tác xác nhận hoặc áp dụng chính sách riêng.
5. Nếu OP chuyển browser về RP, RP kiểm tra `state` với transaction đang chờ trước khi hiển thị kết quả.
6. RP xóa transaction logout tạm và không tạo lại phiên chỉ vì browser quay về callback.

Không chấp nhận `post_logout_redirect_uri` tùy ý từ query string của request người dùng. Chỉ dùng URI đã đăng ký và so khớp theo chính sách OP. Nếu OP không chuyển browser về hoặc người dùng đóng tab, local RP vẫn phải ở trạng thái đã logout.

### Provider logout không đồng nghĩa với logout mọi ứng dụng

OP có thể kết thúc phiên SSO của người dùng, nhưng mỗi RP có session riêng. Các RP khác chỉ kết thúc phiên nếu OP và RP có cơ chế logout notification được cấu hình, ví dụ Back-Channel Logout hoặc Front-Channel Logout. Một RP không nên suy luận rằng tất cả phiên đã bị hủy chỉ vì browser quay về từ `end_session_endpoint`.

Kiểm thử nhiều RP cần xác nhận:

- Phiên OP đã kết thúc theo hành vi được công bố.
- Phiên local tại RP khởi tạo logout đã kết thúc.
- RP khác chỉ kết thúc khi nhận thông báo logout mà nó hỗ trợ và xác minh thành công.
- Nếu OP không hỗ trợ back-channel, ứng dụng không tuyên bố rằng mọi RP đã logout.
- Người dùng truy cập lại RP khác có thể phải xác thực lại nếu SSO session đã kết thúc, nhưng hành vi phụ thuộc cookie và chính sách OP.

## 3. Back-Channel Logout

Back-Channel Logout cho phép OP gửi thông báo trực tiếp đến endpoint của RP qua HTTP server-to-server. Browser không cần mở hoặc tham gia vào việc truyền thông báo này. Thông báo được đóng gói trong một Logout Token là JWT do OP ký.

RP phải đăng ký một `backchannel_logout_uri` và xác minh Logout Token trước khi kết thúc phiên. Không xử lý request chỉ vì nó đến endpoint có tên logout; request phải chứa token hợp lệ từ issuer được tin cậy và dành cho đúng client.

### Logout Token và các claim quan trọng

Logout Token tuân theo OIDC Back-Channel Logout. Các thành phần cần kiểm tra gồm:

| Thành phần | Quy tắc kiểm tra |
|---|---|
| JOSE header `typ` | Phải là `logout+jwt` theo đặc tả Back-Channel Logout. |
| Chữ ký và thuật toán | Chữ ký phải hợp lệ với khóa của issuer tin cậy; thuật toán phải nằm trong allowlist. |
| `iss` | Phải khớp chính xác issuer OP đã cấu hình. |
| `aud` | Phải chứa client ID của RP nhận thông báo. |
| `iat` | Thời điểm phát hành; áp dụng cửa sổ thời gian hợp lý theo chính sách đồng hồ. |
| `jti` | Định danh duy nhất của Logout Token; dùng để phát hiện replay. |
| `events` | Phải chứa event `http://schemas.openid.net/event/backchannel-logout` với giá trị object rỗng theo đặc tả. |
| `sub` và/hoặc `sid` | Phải có ít nhất một trong hai để xác định phiên hoặc chủ thể cần logout. |
| `nonce` | Không được có trong Logout Token. Nếu có, từ chối token. |

Logout Token là một JWT chuyên biệt cho sự kiện logout, không phải ID token và không phải access token. Không dùng token này để gọi API hoặc đăng nhập người dùng. Không bỏ qua kiểm tra `aud` chỉ vì chữ ký hợp lệ.

### Ý nghĩa của `sid` và `sub`

- Nếu có `sid`, RP tìm phiên OP tương ứng với issuer, client và session ID đó rồi vô hiệu hóa phiên cục bộ liên kết.
- Nếu chỉ có `sub`, thông báo áp dụng cho các phiên tại RP liên quan đến subject đó theo quy tắc của đặc tả.
- Nếu có cả `sub` và `sid`, RP có thể kiểm tra chúng nhất quán và xác định đúng phiên của subject.

Không xóa mọi phiên của một người dùng chỉ vì một `sid` bị logout nếu các phiên khác vẫn đang hoạt động. Ngược lại, khi token chỉ có `sub`, không xử lý nó như chỉ một tab nếu đặc tả yêu cầu logout các phiên của subject tại RP. Lưu liên kết session với `(iss, client_id, sid)` và `(iss, sub)` theo nhu cầu để xử lý đúng phạm vi.

### Luồng Back-Channel Logout

```mermaid
sequenceDiagram
    participant U as User browser
    participant OP as OpenID Provider
    participant RP1 as RP A
    participant RP2 as RP B
    U->>OP: RP-Initiated Logout
    OP->>OP: Kết thúc phiên provider theo chính sách
    OP->>RP1: POST Logout Token đã ký
    OP->>RP2: POST Logout Token đã ký
    RP1->>RP1: Xác minh token, tìm phiên theo sid/sub
    RP2->>RP2: Xác minh token, tìm phiên theo sid/sub
    RP1-->>OP: HTTP response
    RP2-->>OP: HTTP response
    OP-->>U: Redirect về post_logout_redirect_uri (nếu được hỗ trợ)
```

Thứ tự gửi thông báo và redirect phụ thuộc triển khai OP. RP phải xử lý back-channel độc lập với việc browser có quay lại hay không.

### Endpoint nhận Logout Token

OP thường gửi Logout Token trong body của HTTP POST đến `backchannel_logout_uri`, theo định dạng form tương ứng với đặc tả. Endpoint cần:

- Chỉ chấp nhận HTTPS trong môi trường production.
- Giới hạn kích thước request và kiểm tra content type.
- Parse JWT bằng thư viện chuẩn, không tự viết parser hoặc thuật toán xác minh.
- Lấy khóa từ JWKS của issuer đã cấu hình; không tải khóa từ URL trong token header.
- Xác minh `typ`, chữ ký, `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid` và sự vắng mặt của `nonce`.
- Kiểm tra replay bằng cách lưu `jti` đã xử lý trong khoảng thời gian phù hợp.
- Chỉ sau khi xác minh thành công mới vô hiệu hóa các phiên khớp.
- Xử lý lặp an toàn: nhận lại cùng một Logout Token không được tạo lỗi hoặc mở lại phiên.

Back-channel endpoint là giao diện bảo mật giữa OP và RP. Có thể bổ sung kiểm soát mạng, rate limit và xác thực ở tầng vận chuyển theo khả năng nhà cung cấp, nhưng các biện pháp đó không thay thế việc xác minh Logout Token.

## Phân biệt logout với token revocation

Logout và revocation có liên quan nhưng khác mục đích:

| Hành động | Tác động chính | Giới hạn |
|---|---|---|
| Local logout | Vô hiệu hóa phiên RP và xóa trạng thái cục bộ. | Không tự thu hồi token ở authorization server hoặc kết thúc SSO session. |
| RP-Initiated Logout | Yêu cầu OP kết thúc phiên provider. | Không tự xóa mọi phiên RP nếu không có thông báo logout tương ứng. |
| Back-Channel Logout | Thông báo để RP vô hiệu hóa phiên liên kết với subject/session. | Không nhất thiết thu hồi access token hoặc refresh token tại authorization server. |
| Token Revocation (RFC 7009) | Yêu cầu authorization server thu hồi token. | JWT access token tự xác minh có thể tiếp tục được chấp nhận đến `exp` nếu resource server không kiểm tra trạng thái bổ sung. |

Khi logout, RP có thể cần vừa kết thúc session vừa yêu cầu thu hồi refresh token. Nếu access token là JWT tự xác minh, cần biết resource server xử lý trạng thái thu hồi ra sao. Không báo rằng “đã thu hồi toàn bộ token” chỉ vì browser đã được chuyển về trang logout.

## Kiểm thử các tình huống thực tế

### Bộ kiểm thử local logout

| Tình huống | Kết quả mong đợi |
|---|---|
| Logout từ phiên hợp lệ | Session server-side bị vô hiệu hóa; cookie được xóa. |
| Replay cookie/session ID cũ | Request bị từ chối và không tạo phiên mới. |
| Logout khi OP không truy cập được | RP vẫn kết thúc phiên local; revocation có thể retry theo chính sách. |
| Mở nhiều tab cùng RP | Các tab không tiếp tục dùng phiên đã bị vô hiệu hóa sau khi server xác nhận logout. |
| Cookie có Path/Domain khác nhau | Cookie phiên đúng phạm vi được xóa; không còn cookie trùng gây tái sử dụng. |
| Người dùng quay lại bằng Back button | Nội dung nhạy cảm không được tải từ cache theo cách làm lộ phiên đã kết thúc; API yêu cầu xác thực lại. |

### Bộ kiểm thử RP-Initiated Logout

| Tình huống | Kết quả mong đợi |
|---|---|
| `end_session_endpoint` lấy từ metadata OP đã tin cậy | Browser được điều hướng đến đúng OP. |
| `id_token_hint` hợp lệ | OP nhận diện client/session theo chính sách. |
| `post_logout_redirect_uri` đã đăng ký | OP chỉ redirect về URI được phép. |
| `post_logout_redirect_uri` tùy ý hoặc sai | OP từ chối hoặc không redirect đến URI đó. |
| `state` trả về không khớp | RP không chấp nhận kết quả như giao dịch logout hợp lệ. |
| Người dùng đóng browser trước khi OP hoàn tất | Phiên local RP vẫn đã kết thúc. |
| OP kết thúc SSO nhưng không gửi notification | RP khác không được giả định đã logout; hành vi được ghi nhận theo cấu hình. |

### Bộ kiểm thử Back-Channel Logout

| Tình huống | Kết quả mong đợi |
|---|---|
| Logout Token có chữ ký hợp lệ, issuer/audience đúng và event hợp lệ | RP xác định phiên theo `sid`/`sub` và vô hiệu hóa đúng phạm vi. |
| Chữ ký sai hoặc `kid` không thuộc JWKS tin cậy | Từ chối thông báo, không thay đổi phiên. |
| `iss` không khớp | Từ chối token. |
| `aud` không chứa client ID của RP | Từ chối token. |
| Thiếu `events` hoặc sai event URI | Từ chối token. |
| Có `nonce` | Từ chối token theo đặc tả. |
| Thiếu cả `sub` và `sid` | Từ chối token. |
| `iat` quá cũ hoặc nằm ngoài cửa sổ thời gian cho phép | Từ chối theo chính sách chống replay/thời gian. |
| `jti` đã xử lý | Không xử lý lại; trả phản hồi phù hợp và giữ thao tác idempotent. |
| `sid` khớp một phiên trong nhiều phiên của cùng subject | Chỉ vô hiệu hóa phiên được chỉ định. |
| Chỉ có `sub` | Vô hiệu hóa các phiên của subject tại RP theo phạm vi đặc tả. |
| Phiên đã logout trước đó | Xử lý thành công theo hướng idempotent; không phát sinh lỗi làm OP retry vô hạn. |
| RP nhận thông báo nhưng kho session tạm thời lỗi | Không xác nhận hoàn tất nếu chưa bảo đảm xử lý; dùng retry/queue theo thiết kế. |

## Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ xóa cookie phía browser | Session server-side có thể vẫn còn hiệu lực. | Vô hiệu hóa session phía server và xóa cookie. |
| Nghĩ local logout đã logout khỏi OP | SSO session vẫn có thể còn hoạt động. | Dùng RP-Initiated Logout nếu cần kết thúc phiên provider. |
| Nghĩ provider logout tự kết thúc mọi RP session | RP khác có thể vẫn giữ session local. | Cấu hình Back-Channel Logout hoặc cơ chế thông báo được hỗ trợ. |
| Tin request back-channel mà không xác minh JWT | Kẻ tấn công có thể gửi logout giả để đăng xuất người dùng. | Xác minh Logout Token đầy đủ trước khi vô hiệu hóa session. |
| Không kiểm tra audience | Logout Token của client khác có thể tác động RP hiện tại. | Yêu cầu `aud` chứa đúng client ID. |
| Dùng `sub` đơn lẻ giữa nhiều issuer | Có thể logout nhầm tài khoản cùng giá trị subject. | Namespace theo issuer và client; dùng `sid` khi có. |
| Không chống replay `jti` | Một thông báo cũ có thể được phát lại. | Lưu `jti` đã xử lý trong cửa sổ phù hợp và xử lý idempotent. |
| Không xử lý retry hoặc lỗi kho session | OP có thể không biết RP đã nhận nhưng chưa hoàn tất. | Thiết kế xác nhận, retry và xử lý bền vững theo hợp đồng OP. |
| Coi token revocation là logout | Phiên RP hoặc OP có thể vẫn hoạt động. | Điều phối local session, provider session và token revocation riêng. |
| Ghi `id_token_hint` hoặc Logout Token vào log | Dữ liệu xác thực và thông tin phiên bị lộ. | Redact token, chỉ ghi issuer/client/correlation ID/jti theo chính sách. |

## Checklist kiểm thử trước khi phát hành

- [ ] Xác định rõ phạm vi local logout, provider logout và back-channel logout.
- [ ] Local logout vô hiệu hóa session server-side, xóa cookie đúng phạm vi và xóa token cache.
- [ ] Xử lý refresh token qua revocation endpoint nếu chính sách yêu cầu; không phụ thuộc thành công mạng để kết thúc local session.
- [ ] `end_session_endpoint` được lấy từ metadata OP đáng tin cậy.
- [ ] `id_token_hint` được xử lý như dữ liệu nhạy cảm và không ghi log.
- [ ] `post_logout_redirect_uri` chỉ dùng URI đã đăng ký; không nhận URL tùy ý.
- [ ] `state` logout được tạo mới, lưu theo transaction và xác minh khi callback.
- [ ] Back-channel endpoint xác minh `typ=logout+jwt`, chữ ký, issuer, audience, thời gian, `jti`, event và `sub`/`sid`.
- [ ] Logout Token không có `nonce`; `jti` được chống replay.
- [ ] Session được liên kết với issuer, subject và `sid`; xử lý đúng phạm vi một phiên hoặc mọi phiên của subject.
- [ ] Back-channel logout xử lý lặp an toàn, lỗi kho session, timeout và retry.
- [ ] Kiểm thử nhiều RP dùng chung OP và xác nhận đúng phiên bị kết thúc.
- [ ] Log không chứa ID token, access token, refresh token, Logout Token hoặc cookie session.
- [ ] Tài liệu hóa giới hạn của OP và các RP không hỗ trợ logout liên bang.

Logout đáng tin cậy cần phối hợp trạng thái tại RP, OP và các ứng dụng liên quan. Kiểm thử phải chứng minh phiên cục bộ đã bị vô hiệu hóa, yêu cầu provider logout được xử lý đúng và mỗi Back-Channel Logout Token chỉ tác động đến phiên thuộc đúng issuer/client/subject/session sau khi đã xác minh đầy đủ.
