# Xử lý retry, sự kiện lặp và phiên đã bị hủy

Đăng xuất OpenID Connect có thể liên quan đến nhiều thành phần: ứng dụng relying party (RP), OpenID Provider (OP), trình duyệt, các API và kho lưu phiên. Một yêu cầu logout có thể được gửi lại khi mạng timeout, một logout notification có thể đến nhiều lần, hoặc một phiên đã bị xóa trước khi sự kiện đến nơi. Nếu mỗi lần nhận đều tạo ra một thao tác mới, hệ thống có thể gây lỗi dây chuyền, xóa nhầm phiên khác hoặc báo trạng thái đăng xuất không nhất quán.

Thiết kế an toàn cần coi logout là một thao tác có thể được thực hiện lặp lại. Cùng một yêu cầu phải đưa hệ thống về cùng trạng thái cuối: phiên thuộc phạm vi logout không còn hoạt động, token và cache liên quan được xử lý theo chính sách, còn các phiên mới hoặc phiên của người dùng khác vẫn được bảo vệ. Retry, chống xử lý trùng và kiểm soát phạm vi phiên phải được thiết kế cùng nhau.

## 1. Những luồng logout có thể phát sinh retry

OIDC có nhiều cơ chế logout. Mỗi cơ chế có đường đi và đặc tính lỗi riêng, nên không thể dùng một quy tắc retry duy nhất cho tất cả.

### 1.1. RP-Initiated Logout

RP-Initiated Logout cho phép ứng dụng chuyển trình duyệt đến endpoint logout của OP, thường được công bố bằng metadata ở trường `end_session_endpoint`. RP có thể gửi `id_token_hint`, `post_logout_redirect_uri` đã đăng ký và `state` để liên kết phản hồi với yêu cầu ban đầu.

Ví dụ luồng:

1. Người dùng chọn đăng xuất trong ứng dụng.
2. RP kết thúc hoặc đánh dấu phiên cục bộ đang đăng xuất.
3. RP điều hướng trình duyệt đến `end_session_endpoint` cùng các tham số phù hợp.
4. OP xử lý phiên đăng nhập của người dùng.
5. OP có thể chuyển trình duyệt về `post_logout_redirect_uri` đã đăng ký.
6. RP xác minh `state` nếu được gửi về và hoàn tất giao diện logout.

Đây là luồng điều hướng trình duyệt. Nếu trình duyệt đóng tab, mất mạng hoặc người dùng không quay lại RP, RP có thể không nhận được dấu hiệu hoàn tất. Không nên coi việc không nhận được redirect là bằng chứng OP chưa xử lý logout. Khi cần thử lại, RP phải tạo một giao dịch logout mới có state mới và vẫn xác thực redirect URI theo cấu hình. Việc gửi lại một URL cũ không đảm bảo trình duyệt hay OP xử lý lại cùng trạng thái.

### 1.2. Back-Channel Logout

Back-Channel Logout cho phép OP gửi logout token trực tiếp đến back-channel logout URI của RP qua HTTP POST. Trình duyệt không nằm trên đường truyền giữa hai máy chủ, nên cơ chế này phù hợp để thông báo logout đến ứng dụng ngay cả khi người dùng không mở trang RP.

Logout token là JWT có chữ ký. RP phải xác minh issuer, audience, chữ ký, thời điểm phát hành, định danh `jti` và claim `events` đúng định dạng. Token phải có ít nhất một trong hai claim `sid` hoặc `sub`, và không được chứa claim `nonce`. Nếu có `sid`, RP dùng định danh phiên OP để tìm phiên tương ứng. Nếu chỉ có `sub`, sự kiện áp dụng cho các phiên của subject theo quy tắc Back-Channel Logout.

Claim `events` phải chứa event type `http://schemas.openid.net/event/backchannel-logout` với giá trị là một object JSON rỗng. Ví dụ payload rút gọn:

```json
{
  "iss": "https://identity.example",
  "aud": "web-client",
  "iat": 1796407500,
  "jti": "logout-event-789",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sid": "op-session-123"
}
```

Đây là payload minh họa; token thực tế phải được ký và có thể có các claim bổ sung được đặc tả cho phép. RP xác minh chữ ký bằng khóa của issuer tin cậy trước khi dùng `sid` hoặc `sub` để thay đổi trạng thái phiên.

OP có thể không biết RP đã xử lý sự kiện hay chưa nếu request bị timeout sau khi RP đã commit thay đổi. Việc gửi lại có thể tạo ra sự kiện trùng. Giao thức không quy định một lịch retry phổ quát cho mọi triển khai; OP và RP cần có chính sách vận hành rõ ràng, trong đó RP xử lý lặp an toàn.

### 1.3. Front-Channel Logout

Front-Channel Logout sử dụng trình duyệt để thông báo logout đến các RP, thường qua iframe. Trình duyệt có thể chặn cookie bên thứ ba, không tải iframe, đóng trang hoặc bị giới hạn bởi chính sách quyền riêng tư. Vì vậy, RP có thể không nhận được thông báo dù OP đã kết thúc phiên.

Front-channel notification không phải một hàng đợi sự kiện bền vững. RP nên xử lý thông báo theo cách idempotent và không dựa vào một lần tải iframe để chứng minh mọi phiên đã được xóa. Với yêu cầu đồng bộ logout đáng tin cậy hơn, cần cân nhắc Back-Channel Logout và cơ chế kiểm tra trạng thái phiên ở phía server.

## 2. Xác định phạm vi phiên trước khi xử lý

Một hệ thống có thể có nhiều loại định danh:

- `sub`: định danh subject tại issuer.
- `sid`: định danh phiên đăng nhập tại OP, nếu được cung cấp.
- Session ID nội bộ: định danh phiên mà RP tạo và lưu trong kho session.
- Client ID: định danh ứng dụng đã đăng ký với OP.
- `jti`: định danh duy nhất của logout token, dùng để nhận diện sự kiện và chống phát lại.

Không được coi các định danh này là có thể thay thế cho nhau. `sub` thường tồn tại qua nhiều phiên; `sid` gắn với một phiên OP; session ID nội bộ do RP quản lý; còn `jti` nhận diện một logout token cụ thể.

Khi nhận Back-Channel Logout Token:

- Nếu token có `sid`, RP tìm và kết thúc phiên cục bộ gắn với cặp issuer và `sid` trong phạm vi client tương ứng.
- Nếu token chỉ có `sub`, RP áp dụng chính sách logout cho các phiên của subject đó tại RP.
- Nếu token có cả `sid` và `sub`, RP có thể dùng `sid` để xác định phiên và kiểm tra tính nhất quán của subject.
- Nếu không tìm thấy phiên tương ứng, RP vẫn có thể xử lý sự kiện như một thao tác không cần thay đổi trạng thái; không được tạo phiên mới hoặc suy đoán một phiên khác để xóa.

Nên phân vùng khóa phiên theo issuer và client. Ví dụ, khóa tra cứu có thể dựa trên `(iss, client_id, sid)`. Điều này tránh nhầm phiên giữa nhiều OP hoặc nhiều client có thể dùng chung một kho dữ liệu.

Nếu sự kiện chỉ có `sub`, phạm vi thường rộng hơn: các phiên hiện có của subject trong RP có thể cần kết thúc. Nếu sản phẩm cho phép người dùng đăng nhập lại ngay trong khi một sự kiện logout cũ đang được phân phối chậm, cần định nghĩa rõ cách phân biệt phiên cũ và phiên mới. Có thể lưu thời điểm tạo phiên và thời điểm logout event, hoặc dùng thế hệ phiên (session generation) để không áp dụng một sự kiện cũ lên phiên được tạo sau sự kiện đó. Cơ chế này phải phù hợp với ngữ nghĩa logout mà RP đã cam kết.

## 3. Idempotency: xử lý cùng sự kiện nhiều lần

Idempotency nghĩa là thực hiện cùng một thao tác một lần hay nhiều lần đều đưa hệ thống đến cùng trạng thái cuối. Đây là thuộc tính thiết yếu vì HTTP request có thể được gửi lại và hệ thống phân tán không thể luôn xác định request trước đã thất bại hay chỉ thất lạc response.

Với Back-Channel Logout, RP có thể lưu dấu `jti` đã xử lý theo issuer:

`dedup_key = (iss, jti)`

Trình tự xử lý nên là:

1. Xác minh chữ ký và toàn bộ claim bắt buộc của logout token.
2. Kiểm tra `iss`, `aud`, `iat`, `jti`, `events` và sự hiện diện của `sid` hoặc `sub`.
3. Kiểm tra token không chứa `nonce` và áp dụng các giới hạn thời gian theo chính sách.
4. Tạo hoặc kiểm tra bản ghi nhận sự kiện theo `(iss, jti)`.
5. Kết thúc các phiên thuộc phạm vi `sid` hoặc `sub`.
6. Xóa hoặc vô hiệu hóa session cache, refresh state và dữ liệu liên quan theo thiết kế.
7. Đánh dấu sự kiện đã hoàn tất và trả phản hồi thành công.

Ví dụ pseudocode:

```text
handleBackChannelLogout(request):
    logoutToken = parseForm(request).logout_token
    claims = validateLogoutToken(logoutToken)

    key = (claims.iss, claims.jti)

    transaction:
        if inbox.contains(key) and inbox[key].status == "DONE":
            return SUCCESS_DUPLICATE

        inbox.insertOrLock(key, status="PROCESSING")

        if claims.sid exists:
            revokeSessionsByIssuerClientSid(
                claims.iss, configuredClientId, claims.sid
            )
        else:
            revokeSubjectSessions(
                claims.iss, configuredClientId, claims.sub
            )

        invalidateRelatedCaches(claims)
        inbox.markDone(key)

    return HTTP_200
```

Đây là pseudocode mô tả nguyên tắc. Trong hệ thống thực tế, việc ghi inbox, thay đổi trạng thái phiên và phát lệnh invalidation cần được thiết kế sao cho không có trạng thái “đã xử lý” trong khi phiên vẫn còn hoạt động. Nếu không thể cập nhật tất cả kho dữ liệu trong một transaction, dùng mô hình inbox/outbox, retry nội bộ và thao tác cập nhật idempotent.

### 3.1. Không chỉ dựa vào `jti`

`jti` giúp phát hiện cùng một logout token được gửi lại. Nhưng cùng một thao tác logout về mặt nghiệp vụ đôi khi có thể được biểu diễn bằng một token mới với `jti` khác. Vì vậy, idempotency của thao tác kết thúc phiên vẫn phải được bảo đảm ở tầng session.

Ví dụ, hai logout token khác nhau cùng yêu cầu kết thúc một `sid`. Lần đầu xóa session. Lần sau tìm không thấy session. Lần hai vẫn phải được coi là đã đạt mục tiêu, thay vì trả lỗi khiến OP tiếp tục retry mãi.

Có thể dùng hai lớp bảo vệ:

- Dedup theo `(iss, jti)` để tránh xử lý lại đúng một thông điệp.
- Thao tác kết thúc phiên idempotent theo `(iss, client_id, sid)` hoặc theo phạm vi subject để xử lý các thông điệp khác nhau cùng dẫn đến một trạng thái logout.

Không dùng `jti` đơn lẻ làm khóa toàn cục vì các issuer khác nhau có thể tạo ra cùng giá trị. Không dùng `sub` đơn lẻ làm khóa sự kiện vì một người dùng có thể có nhiều lần logout độc lập.

## 4. Retry ở phía gửi sự kiện

OP gửi back-channel notification qua HTTP. Khi gặp timeout, connection reset hoặc lỗi tạm thời, OP không biết RP đã xử lý xong hay chưa. Chính sách retry cần cân bằng giữa khả năng giao nhận và tải lên RP.

Một chính sách vận hành có thể gồm:

- Retry khi gặp lỗi kết nối hoặc phản hồi thuộc nhóm lỗi tạm thời như 5xx.
- Tôn trọng `Retry-After` nếu hạ tầng hoặc hợp đồng triển khai sử dụng header này.
- Dùng exponential backoff có jitter để các lần retry không dồn vào cùng thời điểm.
- Đặt giới hạn số lần và tổng thời gian retry.
- Giữ cùng định danh sự kiện để RP có thể nhận diện việc gửi lại.
- Đưa sự kiện vượt quá giới hạn vào hàng đợi lỗi hoặc cơ chế xử lý thủ công, có cảnh báo.
- Ghi nhận kết quả giao nhận mà không lưu logout token nguyên văn trong log.

Ví dụ lịch retry minh họa: 2 giây, 5 giây, 15 giây, 45 giây, sau đó chuyển sang hàng đợi chờ xử lý. Đây chỉ là cấu hình tham khảo, không phải lịch bắt buộc của OIDC. Thời gian thực tế cần dựa vào timeout, tải của RP, yêu cầu logout và chính sách vận hành.

Nếu OP tạo lại logout token cho mỗi lần retry với `jti` mới, RP có thể không nhận ra đó là cùng một sự kiện. Khi có thể, nên gửi lại cùng token đã ký trong cửa sổ chấp nhận của RP. Nếu hệ thống phải phát hành token mới, cần duy trì một event identifier ổn định ở tầng truyền nhận hoặc dựa vào thao tác session idempotent để tránh tác dụng phụ. Không kéo dài thời hạn token chỉ để retry mà không có chính sách xác minh rõ ràng.

## 5. Retry ở phía RP khi xử lý sự kiện

RP cũng có thể gặp lỗi nội bộ sau khi nhận request: kho session tạm thời không truy cập được, cache không phản hồi, transaction bị deadlock hoặc dịch vụ phát sự kiện nội bộ gặp sự cố.

RP nên phân loại lỗi:

| Tình huống | Xử lý phù hợp |
|---|---|
| Logout token sai chữ ký hoặc claim không hợp lệ | Từ chối request; không thay đổi session |
| Issuer hoặc audience không được tin cậy | Từ chối request và ghi nhận sự kiện bảo mật an toàn |
| Sự kiện hợp lệ, phiên đã bị hủy | Xem là no-op thành công |
| Sự kiện hợp lệ, session store tạm thời lỗi | Không đánh dấu hoàn tất; trả lỗi tạm thời để sender có thể retry |
| Cache lỗi nhưng session store đã cập nhật | Ghi nhận công việc invalidation cần retry; bảo đảm session không còn được coi là active |
| Sự kiện đã xử lý và dedup record còn hiệu lực | Không thực hiện lại side effect; trả thành công |
| Payload hợp lệ nhưng không tìm thấy session | Không tạo session; ghi metric no-op và trả thành công theo chính sách |

Không trả HTTP 200 trước khi thay đổi bảo mật cốt lõi đã được lưu bền vững. Nếu RP trả thành công rồi mới bắt đầu một tác vụ nền nhưng tác vụ không được ghi bền vững, sự kiện có thể mất mà sender không biết để retry.

Nếu session store đã cập nhật nhưng cache invalidation thất bại, RP có thể trả thành công khi đã lưu một công việc invalidation bền vững trong outbox. Cache phải được kiểm tra lại với trạng thái session hoặc có TTL ngắn để tránh tiếp tục phục vụ session đã hủy. Thiết kế cần bảo đảm lỗi cache không làm session đã bị thu hồi trở lại active.

## 6. Xử lý phiên đã bị hủy trước khi sự kiện đến

Đây là tình huống bình thường trong hệ thống phân tán. Người dùng có thể logout tại RP trước, OP có thể đã xóa session, hoặc một sự kiện logout khác đã kết thúc cùng phiên. Sau đó, Back-Channel Logout Token mới đến RP.

Ví dụ:

1. Người dùng logout khỏi ứng dụng lúc 10:00.
2. RP xóa session nội bộ và xóa cookie phiên.
3. OP gửi Back-Channel Logout Token lúc 10:02.
4. RP tìm theo `sid` nhưng không còn session.
5. RP ghi nhận sự kiện đã xử lý hoặc kết quả no-op và trả thành công.

Không tìm thấy session không đồng nghĩa sự kiện sai. Có thể session đã được xóa, hết hạn hoặc đã bị một logout trước đó kết thúc. Với logout token hợp lệ, RP có thể coi trạng thái mong muốn đã đạt: không còn phiên hoạt động thuộc phạm vi sự kiện.

Các nguyên tắc cần giữ:

- Không tạo lại session chỉ vì nhận một logout event.
- Không xóa tất cả phiên của subject khi token chỉ định một `sid`.
- Không coi session không tồn tại là lỗi retry vô hạn.
- Vẫn ghi nhận `jti` đã xử lý trong khoảng thời gian cần chống phát lại.
- Ghi metric cho trường hợp no-op để phân biệt với sự kiện có thay đổi thực tế.
- Không tiết lộ cho bên gửi danh sách session hoặc thông tin người dùng không cần thiết.

Nếu event chỉ có `sub`, phạm vi logout rộng hơn. RP cần áp dụng đúng quy tắc cho các phiên của subject và client tương ứng. Khi dùng thời điểm `iat` để xử lý sự kiện đến trễ, cần định nghĩa cách so sánh với thời điểm tạo session và đồng hồ giữa các hệ thống; không tự đặt một quy tắc có thể khiến phiên hợp lệ bị xóa nhầm.

## 7. Tránh race condition và sự kiện đến sai thứ tự

Nhiều thông điệp có thể đến đồng thời. Ví dụ, người dùng logout tại RP trong khi OP đang gửi back-channel notification; hai worker cùng tìm và xóa một session. Hoặc một event cũ đến sau khi người dùng đã đăng nhập lại.

Để tránh race:

- Dùng cập nhật trạng thái một chiều: `ACTIVE -> REVOKED`, không dùng thao tác toggle.
- Dùng transaction, compare-and-set hoặc khóa theo session key khi thay đổi trạng thái.
- Gắn session với `sid` và issuer để sự kiện cũ chỉ tác động đúng phiên.
- Ghi thời điểm hoặc phiên bản trạng thái để xử lý event đến trễ theo chính sách.
- Đảm bảo cache và session store không thể ghi đè trạng thái REVOKED bằng bản sao ACTIVE cũ.
- Khi tạo session mới, tạo session ID và thế hệ phiên mới; không tái sử dụng định danh phiên đã bị hủy.

Một mô hình trạng thái đơn giản:

```text
ACTIVE
  |
  | logout local / back-channel logout
  v
REVOKED
  |
  | cleanup retention policy
  v
EXPIRED_RECORD
```

Một session đã chuyển sang REVOKED không được chuyển ngược về ACTIVE do nhận sự kiện lặp hoặc do một tác vụ đồng bộ cũ. Nếu người dùng đăng nhập lại, RP tạo một session mới với định danh mới. Trạng thái của phiên mới độc lập với bản ghi phiên đã hủy.

Đối với logout theo `sub`, nếu yêu cầu nghiệp vụ là hủy tất cả phiên đang tồn tại tại thời điểm sự kiện, có thể dùng subject-level generation hoặc logout watermark. Khi nhận sự kiện, RP tăng thế hệ hoặc ghi mốc thời gian; phiên cũ hơn mốc đó không được chấp nhận. Khi tạo phiên, RP ghi thế hệ hiện tại. Cách này cần được thiết kế cẩn thận để không chặn nhầm một phiên đăng nhập mới được OP cấp sau sự kiện logout.

## 8. Lưu dấu chống phát lại và thời gian lưu giữ

Dedup store phải giữ `(iss, jti)` đủ lâu để các lần gửi lại hợp lệ bị nhận diện. Thời gian lưu giữ cần xét thời hạn token, cửa sổ retry của OP, độ trễ hàng đợi và sai lệch đồng hồ. Nếu xóa dedup record quá sớm, một logout token cũ có thể được xử lý lại sau khi bản ghi đã biến mất.

Không nên giữ dữ liệu vô thời hạn. Có thể đặt TTL cho dedup record dài hơn cửa sổ chấp nhận logout token và cửa sổ retry tối đa, sau đó dọn bằng tác vụ nền. Nếu logout token có `exp`, không chấp nhận sau thời điểm hết hạn theo leeway cấu hình. Nếu không có `exp`, RP cần giới hạn độ cũ dựa trên `iat` theo chính sách đã công bố, đồng thời cân nhắc sai lệch đồng hồ.

Dedup record chỉ cần lưu dữ liệu tối thiểu:

- Issuer.
- `jti`.
- Client hoặc endpoint nhận sự kiện.
- Thời điểm nhận và trạng thái xử lý.
- Mã tương quan hoặc kết quả tổng quát.

Không cần lưu nguyên logout token sau khi xác minh. Nếu cần giữ bằng chứng vận hành, hãy lưu hash hoặc metadata đã được kiểm soát, tuân theo chính sách bảo vệ dữ liệu.

## 9. Thiết kế inbox/outbox để không mất sự kiện

Một lỗi phổ biến là đánh dấu sự kiện đã xử lý trước khi thay đổi session được commit. Nếu tiến trình dừng giữa hai bước, lần retry sau thấy dedup record và bỏ qua sự kiện, trong khi session vẫn active.

Có thể giải quyết bằng inbox pattern:

1. Xác minh logout token.
2. Trong một transaction, ghi inbox record theo `(iss, jti)` với trạng thái RECEIVED.
3. Worker lấy sự kiện chưa hoàn tất.
4. Worker cập nhật session thành REVOKED theo thao tác idempotent.
5. Worker ghi outbox event để các cache hoặc dịch vụ phụ trợ xử lý.
6. Sau khi trạng thái cốt lõi được commit, đánh dấu inbox DONE.
7. Outbox dispatcher retry các invalidation chưa gửi thành công.

Nếu session store và inbox cùng một cơ sở dữ liệu, có thể commit thay đổi session và trạng thái DONE trong cùng transaction. Nếu chúng ở các hệ thống khác nhau, cần trạng thái trung gian, retry và reconciliation. Không thể giả định transaction phân tán tự động tồn tại giữa mọi kho dữ liệu.

Đối với endpoint back-channel, có hai lựa chọn thường gặp:

- Xử lý đồng bộ: chỉ trả HTTP 200 sau khi session đã được đánh dấu revoked và công việc cần thiết đã được lưu bền vững.
- Tiếp nhận bền vững rồi xử lý nền: trả HTTP 200 sau khi inbox/outbox đã commit chắc chắn; worker tiếp tục thực hiện và có retry nội bộ.

Cả hai đều cần idempotency. Cách thứ hai giảm thời gian phản hồi nhưng đòi hỏi hàng đợi bền vững, giám sát backlog và quy trình xử lý sự kiện lỗi.

## 10. Bảo mật khi retry và ghi log

Logout token là JWT có chữ ký nhưng vẫn có thể chứa định danh subject và session. Nó không phải dữ liệu nên ghi nguyên văn vào log. Khi retry, tránh lưu token trong hàng đợi không mã hóa, URL, trace hoặc thông báo lỗi.

Các biện pháp cần có:

- Xác minh chữ ký bằng khóa tin cậy và kiểm tra `iss`, `aud`, `iat`, `jti`, `events`, `sid`/`sub` theo đặc tả.
- Từ chối logout token có `nonce`.
- Dùng allowlist thuật toán và kiểm tra loại JWT theo profile.
- Dedup theo issuer và `jti`, đồng thời chống xử lý trùng ở tầng session.
- Giới hạn kích thước request, tốc độ nhận sự kiện và số lần retry.
- Dùng TLS cho back-channel endpoint và bảo vệ endpoint khỏi truy cập không được phép theo thiết kế triển khai.
- Không trả chi tiết về sự tồn tại của subject hoặc session.
- Log mã tương quan, issuer đã cấu hình, client, kết quả và độ trễ; không log token.
- Bảo vệ inbox/outbox và dedup store khỏi sửa đổi trái phép.

Không nên cho phép một logout token hợp lệ từ issuer A xóa session của issuer B. Luôn gắn session key với issuer, client và định danh phiên. Nếu một OP được dùng bởi nhiều RP hoặc tenant, cần phân vùng dữ liệu đúng theo cấu hình.

## 11. Ví dụ xử lý sự kiện lặp

Giả sử OP gửi cùng một logout token có `iss=issuer-A`, `aud=client-web`, `jti=evt-789` và `sid=sid-123`. Lần đầu RP xác minh token, tìm session và chuyển trạng thái thành REVOKED. RP lưu `(issuer-A, evt-789)` vào dedup store và trả HTTP 200.

Do response bị mất trên mạng, OP gửi lại cùng token. RP xác minh token, tìm thấy dedup record DONE và trả HTTP 200 mà không lặp side effect. Nếu dedup record chưa tồn tại nhưng session đã bị xóa bởi logout cục bộ, thao tác thu hồi session trả về “đã ở trạng thái kết thúc”; RP vẫn ghi nhận event và trả thành công.

Nếu lần đầu RP gặp lỗi cơ sở dữ liệu trước khi commit, RP không ghi DONE và trả lỗi tạm thời. OP có thể retry. Lần sau, RP thực hiện lại toàn bộ thao tác. Nếu lỗi xảy ra sau khi session đã REVOKED nhưng trước khi cache invalidation hoàn tất, outbox giữ công việc cần xử lý và worker retry; session store vẫn là nguồn trạng thái có thẩm quyền để không chấp nhận phiên đã hủy.

## 12. Kiểm thử và quan sát

Nên kiểm thử cả thứ tự sự kiện bình thường và các trường hợp lỗi:

- Gửi cùng một logout token nhiều lần; xác nhận session chỉ chuyển trạng thái một lần và mọi lần gửi lặp đều được xử lý an toàn.
- Gửi hai logout token khác `jti` nhưng cùng `sid`; xác nhận thao tác kết thúc session vẫn idempotent.
- Hủy session cục bộ trước khi back-channel event đến; xác nhận sự kiện hợp lệ trở thành no-op thành công.
- Gửi sự kiện chỉ có `sub`; xác nhận đúng phạm vi session của subject và client.
- Gửi token có `sid` của issuer khác; xác nhận không xóa session sai issuer.
- Làm mất response sau khi RP commit; xác nhận retry không lặp side effect.
- Làm lỗi session store trước commit; xác nhận RP không trả thành công và sender có thể retry.
- Làm lỗi cache sau khi session đã revoked; xác nhận outbox retry và cache không phục hồi session.
- Gửi event cũ sau khi người dùng đăng nhập lại; xác nhận session mới được xử lý theo quy tắc sid/generation đã chọn.
- Gửi hai event đồng thời cho cùng session; xác nhận transaction hoặc compare-and-set xử lý đúng.
- Gửi logout token sai chữ ký, issuer, audience, events, thiếu sid/sub hoặc có nonce; xác nhận bị từ chối.
- Làm consumer ngừng hoạt động rồi khởi động lại; xác nhận inbox/outbox tiếp tục xử lý và không mất sự kiện.

Theo dõi số lượng logout notification nhận được, số sự kiện trùng, số sự kiện không tìm thấy session, số lỗi xác minh token, số lần retry, tuổi backlog, độ trễ từ lúc OP gửi đến lúc session bị hủy và tỷ lệ outbox hoàn tất. Cảnh báo khi backlog tăng, retry vượt ngưỡng hoặc sự kiện hợp lệ không thể áp dụng trong thời gian mục tiêu.

## 13. Nguyên tắc cần nhớ

- Logout qua trình duyệt và Back-Channel Logout có đặc tính lỗi khác nhau; cần chính sách retry theo từng luồng.
- Back-Channel Logout Token phải được xác minh đầy đủ trước khi thay đổi session.
- Dùng `(iss, jti)` để dedup thông điệp và dùng `sid` hoặc `sub` để xác định phạm vi phiên.
- Cùng một logout event có thể đến nhiều lần; thao tác kết thúc session phải idempotent.
- Phiên đã bị hủy là kết quả no-op thành công khi nhận sự kiện hợp lệ; không tạo lại phiên hoặc retry vô hạn.
- Không trả thành công trước khi thay đổi cốt lõi được lưu bền vững hoặc được ghi vào inbox/outbox an toàn.
- Dùng trạng thái một chiều, transaction hoặc compare-and-set để xử lý race condition và event sai thứ tự.
- Lưu dedup record đủ lâu để chống replay trong cửa sổ chấp nhận, sau đó dọn theo chính sách.
- Retry có backoff, jitter, giới hạn và giám sát; không log logout token hoặc credential.
- Đo thời gian từ khi sự kiện được gửi đến khi từng RP thực sự ngừng chấp nhận phiên.

Một hệ thống logout đáng tin cậy phải duy trì được cùng một trạng thái bảo mật dù thông điệp bị gửi lặp, response bị mất, worker khởi động lại hoặc phiên đã được hủy trước khi sự kiện đến.

