# Không kéo dài phiên ứng dụng chỉ vì còn token cũ

Phiên đăng nhập của ứng dụng và vòng đời của token OAuth 2.0/OpenID Connect (OIDC) là hai cơ chế liên quan nhưng độc lập. Access token có thể còn hạn, refresh token có thể vẫn đổi được token mới hoặc phiên Single Sign-On (SSO) tại OpenID Provider (OP) vẫn tồn tại; những điều đó không tự động có nghĩa phiên đăng nhập cục bộ của ứng dụng phải tiếp tục. Ứng dụng cần áp dụng thời hạn phiên riêng, dựa trên hoạt động của người dùng, mức độ nhạy cảm của chức năng và chính sách bảo mật.

Nếu ứng dụng coi việc refresh token thành công hoặc việc token còn hiệu lực là dấu hiệu người dùng vẫn đang hoạt động, một phiên có thể kéo dài vô hạn dù người dùng đã rời thiết bị. Kẻ tấn công lấy được cookie phiên hoặc thiết bị không được khóa có thể tiếp tục dùng phiên đó lâu hơn dự kiến. Vì vậy, cần phân biệt **token validity**, **application session lifetime** và **OP SSO session lifetime**, đồng thời bảo đảm refresh token không vô tình đặt lại bộ đếm không hoạt động của phiên ứng dụng.

## 1. Ba vòng đời không đồng nhất

Trong một hệ thống OIDC điển hình có ít nhất ba trạng thái:

| Thành phần | Được quản lý bởi | Mục đích | Khi hết hạn/kết thúc |
|---|---|---|---|
| Access token | Authorization server và resource server theo chính sách token | Cho phép gọi API trong audience và scope được cấp. | API từ chối token hết hạn; client có thể xin token mới nếu grant và refresh token còn hợp lệ. |
| Refresh token | Authorization server; client lưu và sử dụng theo grant | Xin access token mới mà không yêu cầu người dùng đăng nhập tương tác mỗi lần. | Không thể tiếp tục refresh; cần đăng nhập/ủy quyền lại theo chính sách. |
| Phiên ứng dụng (application session) | Chính ứng dụng hoặc backend của ứng dụng | Duy trì trạng thái đăng nhập cục bộ, cookie/session ID, quyền và ngữ cảnh người dùng. | Ứng dụng yêu cầu đăng nhập lại hoặc tái xác thực khi phiên hết hạn/bị thu hồi. |
| Phiên SSO tại OP | OpenID Provider | Cho phép OP nhận biết người dùng đã đăng nhập và có thể hỗ trợ đăng nhập cho client khác. | OP yêu cầu xác thực lại; ứng dụng cần xử lý kết quả đăng nhập tiếp theo. |

Một access token còn hạn chỉ cho biết token vẫn có thể được resource server chấp nhận theo chính sách của nó. Refresh token còn hiệu lực chỉ cho biết client có thể yêu cầu token mới. Cả hai không chứng minh người dùng vừa hoạt động trên ứng dụng. Tương tự, phiên SSO của OP còn tồn tại không bắt buộc ứng dụng phải giữ phiên cục bộ.

Ví dụ: người dùng đăng nhập vào cổng nhân sự, sau đó đóng laptop và rời đi. Backend vẫn có thể refresh access token để một tác vụ nền hoàn tất. Việc refresh thành công không phải hoạt động của người dùng và không nên tự gia hạn thời gian không hoạt động của phiên trình duyệt.

## 2. Phân biệt idle timeout và absolute timeout

Chính sách phiên ứng dụng thường kết hợp hai giới hạn:

- **Idle timeout (thời hạn không hoạt động):** phiên hết hạn nếu không có hoạt động hợp lệ của người dùng trong một khoảng thời gian. Hoạt động hợp lệ có thể đặt lại bộ đếm idle theo chính sách.
- **Absolute timeout (thời hạn tối đa):** phiên hết hạn tại một mốc cố định tính từ lúc được tạo hoặc xác thực gần nhất, bất kể người dùng có hoạt động hay không.

Idle timeout giúp giảm thời gian một phiên bị bỏ quên có thể bị lợi dụng. Absolute timeout ngăn phiên tồn tại mãi vì người dùng liên tục tương tác hoặc vì ứng dụng tự động gia hạn. Khi đạt một trong hai giới hạn, ứng dụng phải kết thúc phiên hoặc yêu cầu xác thực lại theo chính sách.

Ví dụ chính sách minh họa:

| Loại ứng dụng | Idle timeout ví dụ | Absolute timeout ví dụ | Ghi chú |
|---|---:|---:|---|
| Ứng dụng đọc thông tin thông thường | 30 phút | 12 giờ | Có thể điều chỉnh theo rủi ro và môi trường thiết bị. |
| Cổng quản trị | 10 phút | 4 giờ | Yêu cầu tái xác thực trước hành động nhạy cảm. |
| Ứng dụng giao dịch tài chính | 5–10 phút | 1–2 giờ | Có thể yêu cầu xác thực tăng cường cho từng giao dịch. |

Các con số chỉ là ví dụ để thiết kế, không phải thời hạn bắt buộc chung cho mọi hệ thống. Tổ chức cần xác định giá trị dựa trên phân loại dữ liệu, thiết bị, mô hình đe dọa, yêu cầu pháp lý và trải nghiệm người dùng.

Không nên coi một lần refresh token, kiểm tra trạng thái nền, polling hoặc gọi API tự động là hoạt động người dùng để đặt lại idle timeout. Chỉ các hành động có ý nghĩa và gắn với người dùng, chẳng hạn thao tác giao diện đã được xác thực theo chính sách, mới có thể cập nhật thời điểm hoạt động. Cần tránh để script chạy nền hoặc trang mở không có người dùng làm phiên sống mãi.

## 3. Vì sao token còn hạn không được kéo dài phiên ứng dụng?

Access token và refresh token phục vụ việc truy cập tài nguyên, còn phiên ứng dụng biểu diễn trạng thái đăng nhập cục bộ. Nếu ứng dụng dùng token để quyết định phiên còn sống, các tình huống sau có thể kéo dài phiên ngoài ý muốn:

- Backend tự động refresh access token mỗi khi token sắp hết hạn.
- SPA chạy timer nền để lấy token mới dù người dùng không tương tác.
- Ứng dụng mobile thực hiện đồng bộ nền và coi lần đồng bộ là hoạt động người dùng.
- Một tác vụ API hoặc health check liên tục làm mới thời điểm truy cập cuối của phiên.
- Refresh token có thời hạn trượt (sliding expiration) được gia hạn sau mỗi lần sử dụng.

Những hành động này có thể cần thiết để hoàn tất công việc hoặc duy trì khả năng gọi API, nhưng không chứng minh người dùng còn hiện diện. Nếu mỗi lần refresh đều đặt lại idle timeout, phiên có thể kéo dài đến khi refresh token hết hạn hoặc lâu hơn nếu provider cho phép rotation và gia hạn liên tục.

Thiết kế đúng là duy trì đồng hồ phiên ứng dụng độc lập. Khi refresh token thành công, cập nhật thông tin token và trạng thái grant cần thiết, nhưng không thay đổi `last_user_activity_at` hoặc `absolute_expires_at` chỉ vì thao tác refresh. Nếu phiên ứng dụng đã hết hạn, token còn hiệu lực không được dùng để khôi phục phiên trình duyệt một cách âm thầm.

## 4. Mô hình dữ liệu và kiểm tra thời hạn phiên

Ứng dụng có thể lưu trạng thái phiên tối thiểu như sau:

```text
application_session
-------------------
session_id_hash
internal_user_id
created_at
authenticated_at
last_user_activity_at
idle_expires_at
absolute_expires_at
reauthentication_required
revoked_at
```

`session_id_hash` đại diện cho định danh phiên đã được bảo vệ; không nhất thiết lưu cookie phiên dạng rõ. `last_user_activity_at` chỉ được cập nhật khi có hoạt động người dùng hợp lệ. `idle_expires_at` được tính từ chính sách idle timeout. `absolute_expires_at` được xác định khi tạo phiên và không được đẩy lùi bởi refresh token hoặc tác vụ nền.

Ví dụ logic kiểm tra:

```text
validate_application_session(session, now):
    if session.revoked_at is not null:
        reject_session()

    if now >= session.absolute_expires_at:
        expire_session()

    if now >= session.idle_expires_at:
        expire_session()

    if session.reauthentication_required:
        require_reauthentication()

    accept_session()
```

Khi người dùng thực hiện hoạt động hợp lệ:

```text
record_user_activity(session, now):
    require_session_not_expired(session, now)
    session.last_user_activity_at = now
    session.idle_expires_at = min(
        now + configured_idle_timeout,
        session.absolute_expires_at
    )
```

Các đoạn trên là giả mã khái niệm. Trong hệ thống phân tán, cập nhật phiên cần đồng bộ và có kiểm soát race condition. Nhiều request đồng thời không được ghi đè mốc absolute timeout hoặc làm sống lại phiên đã bị thu hồi. Thời gian hệ thống cần được đồng bộ; nên dùng đồng hồ phía server làm nguồn quyết định, không tin timestamp do trình duyệt hoặc thiết bị gửi lên.

## 5. Refresh token phải tuân theo vòng đời riêng

Refresh token được dùng tại token endpoint với grant `refresh_token`. Authorization server kiểm tra token, client, grant, scope và chính sách trước khi cấp access token mới. Với refresh token rotation, server có thể cấp refresh token mới và vô hiệu hóa token cũ; phát hiện token cũ bị sử dụng lại có thể dẫn đến thu hồi cả nhóm token liên quan theo chính sách.

Ví dụ phản hồi refresh:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "ROTATED_REFRESH_TOKEN",
  "scope": "profile orders.read"
}
```

Việc phản hồi có refresh token mới phụ thuộc chính sách authorization server. Client phải lưu thay thế refresh token cũ một cách an toàn khi rotation được sử dụng và tránh hai tác vụ đồng thời dùng cùng token gây replay hoặc mất đồng bộ.

Refresh token có thể có thời hạn tuyệt đối, thời hạn không hoạt động, giới hạn số lần sử dụng hoặc điều kiện thu hồi. Một số nhà cung cấp áp dụng sliding expiration; một số yêu cầu reauthentication sau một thời gian cố định. Client cần hiểu chính sách của provider, nhưng không được lấy thời hạn refresh token làm thời hạn phiên ứng dụng.

Khi application session hết hạn, ứng dụng nên ngừng dùng refresh token cho hoạt động gắn với phiên đó và thực hiện cleanup/revocation theo thiết kế. Một tác vụ nền độc lập chỉ được tiếp tục nếu có danh tính dịch vụ, grant và chính sách riêng; không nên mượn phiên người dùng đã hết hạn để tiếp tục hoạt động.

## 6. Tái xác thực khi cần thay vì âm thầm kéo dài phiên

Một số hành động yêu cầu xác thực gần thời điểm thực hiện, chẳng hạn đổi thông tin bảo mật, thêm phương thức thanh toán, xuất dữ liệu nhạy cảm hoặc phê duyệt giao dịch. Phiên ứng dụng còn hạn không có nghĩa lần xác thực ban đầu vẫn đủ mới cho hành động đó.

OIDC cung cấp các tham số và claim hỗ trợ kiểm soát độ mới của xác thực:

- `max_age` trong Authentication Request yêu cầu OP xác thực người dùng trong khoảng thời gian tối đa được chỉ định.
- `auth_time` trong ID token cho biết thời điểm OP xác thực người dùng.
- `prompt=login` có thể yêu cầu OP hiển thị bước đăng nhập tương tác, tùy khả năng và chính sách OP.
- `acr` có thể thể hiện ngữ cảnh/mức xác thực theo quy ước giữa client và OP.
- `amr` có thể liệt kê phương thức xác thực theo quy ước của OP.

Ví dụ yêu cầu tái xác thực gần đây:

```text
response_type=code
scope=openid profile
max_age=300
prompt=login
```

Ví dụ này yêu cầu OP thực hiện xác thực mới hoặc xác nhận lần xác thực gần đây không quá 300 giây theo chính sách. Sau khi nhận ID token, client kiểm tra `auth_time` và các yêu cầu liên quan. Không phải mọi OP đều xử lý tham số theo cách giống nhau; cần theo OIDC và metadata/chính sách của provider.

Tái xác thực tại OP không tự động thay thế chính sách phiên ứng dụng. Sau khi hoàn tất, ứng dụng có thể tạo phiên mới hoặc cập nhật `authenticated_at` theo chính sách, đồng thời giữ giới hạn absolute phù hợp. Không nên kéo dài absolute timeout vô hạn chỉ vì người dùng được yêu cầu đăng nhập lại nhiều lần; nếu cần bắt đầu chu kỳ mới, hãy tạo phiên mới với audit rõ ràng.

## 7. Kết thúc phiên ứng dụng, phiên OP và token

Đăng xuất cần phân biệt các thao tác:

1. **Kết thúc application session:** vô hiệu hóa session ID/cookie của ứng dụng, xóa trạng thái phiên phía máy chủ và ngăn request tiếp theo sử dụng phiên đó.
2. **Đăng xuất OP/SSO:** dùng RP-Initiated Logout hoặc cơ chế OIDC được hỗ trợ để yêu cầu OP kết thúc phiên SSO.
3. **Thu hồi token/grant:** gọi revocation endpoint nếu ứng dụng cần thu hồi refresh token hoặc access token theo RFC 7009 và chính sách provider.
4. **Dọn token cục bộ:** xóa access token, refresh token và dữ liệu xác thực khỏi bộ nhớ/kho lưu trữ khi không còn cần.

Các bước này có thể phối hợp nhưng không đồng nghĩa. Xóa cookie phiên ứng dụng không tự thu hồi token tại OP. Gọi logout endpoint của OP không bảo đảm mọi access token đã phát hành lập tức mất hiệu lực. Thu hồi refresh token có thể ngăn cấp token mới và có thể ảnh hưởng access token liên quan theo chính sách server, nhưng resource server vẫn cần kiểm tra thời hạn/trạng thái token.

Khi phiên ứng dụng hết hạn do idle hoặc absolute timeout, ứng dụng nên vô hiệu hóa session ID và cookie ngay. Nếu refresh token gắn với phiên đó không còn mục đích sử dụng, thu hồi token theo chính sách và xóa token khỏi nơi lưu. Nếu ứng dụng hỗ trợ tác vụ nền cần tiếp tục sau khi người dùng rời đi, phải tách tác vụ đó khỏi phiên tương tác và cấp danh tính/quyền riêng biệt, có thời hạn và audit.

## 8. Áp dụng cho website, SPA, mobile và dịch vụ

### Website có backend hoặc BFF

Backend/BFF giữ token phía máy chủ và trình duyệt sử dụng cookie phiên. Backend kiểm tra idle timeout, absolute timeout và trạng thái thu hồi ở mỗi request nhạy cảm. Khi refresh access token, backend chỉ cập nhật token trong kho; không đặt lại thời điểm hoạt động của phiên. Cookie cần có `Secure`, `HttpOnly`, `SameSite` phù hợp và session ID phải được xoay sau đăng nhập hoặc thay đổi mức đặc quyền.

### SPA chạy trong trình duyệt

SPA có thể dùng Authorization Code Flow với PKCE. Token có thể được quản lý trong bộ nhớ hoặc qua BFF. Nếu SPA có cơ chế làm mới token nền, việc làm mới không được coi là hoạt động người dùng. Khi idle timeout hoặc absolute timeout đạt ngưỡng, giao diện phải chuyển về trạng thái cần đăng nhập lại và không tiếp tục gọi API bằng token còn lưu.

### Ứng dụng mobile/desktop

Ứng dụng native có thể lưu token trong vùng lưu trữ an toàn do hệ điều hành cung cấp. Tuy vậy, token còn trong secure storage không có nghĩa phiên giao diện còn hợp lệ. Ứng dụng cần lưu mốc idle/absolute phía tin cậy, khóa giao diện khi hết hạn và yêu cầu xác thực lại. Đồng bộ nền phải có chính sách riêng và không tự gia hạn phiên tương tác.

### Dịch vụ và tác vụ nền

Dịch vụ máy-máy thường không có phiên người dùng tương tác. Nên dùng client credentials hoặc cơ chế danh tính dịch vụ phù hợp, với quyền và thời hạn riêng. Nếu tác vụ chạy thay mặt người dùng, cần xác định grant, consent, phạm vi và thời hạn của tác vụ; không giữ refresh token người dùng vô hạn chỉ vì một scheduler còn hoạt động.

## 9. Lỗi thường gặp và checklist

Các lỗi cần tránh:

- Coi access token còn hạn là bằng chứng phiên ứng dụng còn hợp lệ.
- Đặt lại idle timeout mỗi khi refresh token thành công hoặc có request nền.
- Không có absolute timeout, khiến phiên kéo dài vô hạn khi có hoạt động liên tục.
- Dùng thời hạn refresh token thay cho thời hạn phiên ứng dụng.
- Cho phép refresh token khôi phục phiên đã hết hạn mà không có tương tác hoặc xác thực lại.
- Coi phiên SSO của OP còn tồn tại là lý do giữ phiên cục bộ.
- Không vô hiệu hóa session ID/cookie sau logout, hết hạn hoặc thu hồi.
- Cho tác vụ nền sử dụng phiên tương tác của người dùng sau khi phiên đã hết hạn.
- Chỉ kiểm tra thời hạn ở giao diện mà không kiểm tra phía server.

Trước khi triển khai, hãy xác nhận:

1. Có chính sách idle timeout và absolute timeout riêng cho application session.
2. `last_user_activity_at` chỉ được cập nhật bởi hoạt động người dùng hợp lệ, không bởi refresh/polling/health check.
3. `absolute_expires_at` không bị đẩy lùi bởi refresh token hoặc request nền.
4. Access token, refresh token, application session và OP SSO session được quản lý như các vòng đời riêng.
5. Refresh token có rotation/expiration/reuse detection phù hợp với khả năng của authorization server.
6. Khi application session hết hạn, token còn hiệu lực không thể âm thầm tạo lại phiên cục bộ.
7. Hành động nhạy cảm có chính sách tái xác thực, kiểm tra `auth_time`/`max_age` hoặc mức xác thực cần thiết.
8. Logout kết thúc phiên ứng dụng; OP logout và token revocation được xử lý theo yêu cầu riêng.
9. Session ID được bảo vệ, xoay khi cần, vô hiệu hóa phía server và cookie được xóa đúng cách.
10. Tác vụ nền có danh tính/quyền riêng và không kéo dài phiên tương tác của người dùng.
11. Có kiểm thử cho token còn hạn nhưng phiên đã hết, refresh thành công sau idle timeout, absolute timeout, logout, refresh token reuse và nhiều request đồng thời.

Phiên ứng dụng thể hiện quyền tiếp tục sử dụng ứng dụng trong một khoảng thời gian do chính ứng dụng kiểm soát. Token còn hạn hoặc refresh thành công chỉ phản ánh trạng thái ủy quyền tại authorization server. Khi hai vòng đời được tách biệt, ứng dụng có thể duy trì hoạt động API cần thiết mà không biến refresh nền thành lý do giữ phiên người dùng mở mãi.
