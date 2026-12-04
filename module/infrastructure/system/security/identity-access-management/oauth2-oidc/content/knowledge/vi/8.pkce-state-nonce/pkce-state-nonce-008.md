# Thời hạn, sử dụng một lần và dọn giao dịch

Trong OAuth 2.0 và OpenID Connect (OIDC), mỗi lần chuyển người dùng đến authorization server (AS) tạo ra một giao dịch xác thực/ủy quyền riêng. Giao dịch đó có thể chứa `state`, PKCE `code_verifier` và, nếu dùng OIDC, `nonce`. Sau khi người dùng quay lại, client kiểm tra phản hồi, đổi authorization code và xác minh token. Các giá trị tạm thời này cần được ràng buộc với đúng giao dịch, chỉ chấp nhận phản hồi hợp lệ một lần và được xóa khi giao dịch hoàn tất hoặc hết hạn.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, quản lý thời hạn và dọn giao dịch là phần thiết yếu để phòng CSRF, replay, nhầm lẫn giữa nhiều tab đăng nhập và rò rỉ dữ liệu nhạy cảm. Các nguyên tắc dưới đây áp dụng chung cho ứng dụng web, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Một giao dịch authorize gồm những gì?

Mỗi lần client khởi tạo Authorization Code Flow, nó nên tạo một bản ghi giao dịch riêng. Bản ghi có thể lưu ở phía máy chủ hoặc vùng lưu trữ tạm thời phù hợp với loại client.

| Giá trị | Được tạo ở đâu? | Vai trò trong giao dịch | Khi nào có thể xóa? |
| --- | --- | --- | --- |
| `state` | Client | Liên kết authorization response với yêu cầu đã khởi tạo; giúp phòng CSRF và nhầm phiên. | Sau khi callback đã được đối chiếu và tiêu thụ, hoặc giao dịch hết hạn. |
| `code_verifier` | Client | Bí mật tạm thời dùng để chứng minh bên đổi code giữ thông tin của yêu cầu ban đầu. | Sau khi đổi code thành công hoặc khi giao dịch thất bại/hết hạn. |
| `code_challenge` | Client gửi đến AS | Giá trị dẫn xuất từ verifier, được AS gắn với authorization code để kiểm tra PKCE. | AS giữ cùng authorization code trong thời gian code còn hiệu lực; client không cần giữ lâu hơn giao dịch. |
| `nonce` | Client trong OIDC | Liên kết ID Token với yêu cầu xác thực cụ thể và giúp phát hiện token bị phát lại hoặc ghép nhầm giao dịch. | Sau khi ID Token được xác minh và giao dịch hoàn tất, hoặc giao dịch hết hạn. |
| `authorization code` | AS | Bằng chứng ủy quyền tạm thời mà client đổi tại token endpoint. | AS phải hết hiệu lực code khi hết hạn hoặc sau lần đổi thành công. |

Các giá trị này không thể thay thế lẫn nhau. `state` kiểm tra mối liên hệ giữa request và response ở client; PKCE ràng buộc code với verifier; `nonce` liên kết ID Token với yêu cầu OIDC. Authorization code là dữ liệu do AS phát hành, còn state, verifier và nonce do client tạo cho giao dịch của mình.

## 2. Tạo một bản ghi giao dịch độc lập

Trước khi chuyển người dùng đến AS, client tạo các giá trị ngẫu nhiên cần thiết và lưu chúng cùng một mã giao dịch nội bộ. Ví dụ cấu trúc logic:

```json
{
  "transaction_id": "tx-opaque-random-id",
  "state_hash": "hash-of-random-state",
  "code_verifier": "random-pkce-verifier",
  "nonce_hash": "hash-of-random-nonce",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:05:00Z",
  "status": "PENDING"
}
```

Đây là ví dụ mô hình dữ liệu, không phải định dạng bắt buộc của OAuth/OIDC. Nếu ứng dụng cần so sánh state hoặc nonce mà không phải lưu giá trị gốc, có thể lưu bản băm và so sánh an toàn. PKCE verifier phải được giữ ở dạng có thể gửi lại đến token endpoint, nên cần được bảo vệ như một bí mật tạm thời. Không đưa verifier, state hoặc nonce vào log.

Một bản ghi cần tối thiểu có:

- Một định danh khó đoán để phân biệt các giao dịch đang chờ.
- `state` hoặc dữ liệu đủ để kiểm tra state được trả về.
- `code_verifier` nếu giao dịch dùng PKCE.
- `nonce` hoặc dữ liệu đủ để kiểm tra nonce trong ID Token nếu giao dịch dùng OIDC.
- Thời điểm tạo, thời hạn hết hiệu lực và trạng thái xử lý.
- Thông tin ràng buộc với phiên trình duyệt hoặc ngữ cảnh ứng dụng đã khởi tạo giao dịch.

Mỗi lần đăng nhập cần một state, verifier và nonce mới. Không dùng lại cùng bộ giá trị cho nhiều tab, nhiều thiết bị hoặc nhiều lần đăng nhập. Điều này giúp một callback chỉ có thể khớp với đúng giao dịch đang chờ.

## 3. Thời hạn của state, verifier, nonce và authorization code

Không có một TTL cố định áp dụng cho mọi giá trị và mọi nhà cung cấp. Client cần đặt thời hạn cho giao dịch dựa trên thời gian người dùng có thể hoàn tất đăng nhập, đặc điểm ứng dụng và chính sách bảo mật. Thời hạn phải đủ cho tương tác bình thường nhưng ngắn để dữ liệu tạm thời không tồn tại vô ích.

| Thành phần | Quy tắc thời hạn | Hành động khi hết hạn |
| --- | --- | --- |
| Giao dịch client | Đặt deadline cho một lần authorize; TTL cụ thể do ứng dụng quyết định. | Đánh dấu giao dịch hết hạn, xóa verifier/nonce/state và yêu cầu bắt đầu lại nếu cần. |
| `state` | Chỉ hợp lệ trong giao dịch đã tạo ra nó; không chấp nhận callback đến sau deadline. | Từ chối callback và không tiếp tục đổi code. |
| `code_verifier` | Chỉ giữ đến khi code được đổi hoặc giao dịch kết thúc. | Xóa verifier; không dùng lại cho lần authorize mới. |
| `nonce` | Giữ đến khi nhận và xác minh ID Token của giao dịch OIDC. | Hủy nonce; không chấp nhận ID Token đến muộn thuộc giao dịch đã đóng. |
| Authorization code | AS phải đặt thời hạn ngắn. OAuth 2.0 khuyến nghị thời gian sống tối đa 10 phút. | AS từ chối code đã hết hạn; client bắt đầu giao dịch authorize mới. |

Thời hạn giao dịch ở client không nên dài hơn mức cần thiết chỉ vì authorization code của AS có thể còn hiệu lực. Code có thể hết hạn trước khi callback đến hoặc trước khi client đổi xong. Khi đó, client xử lý lỗi `invalid_grant` và bắt đầu luồng mới thay vì kéo dài hoặc tái sử dụng code cũ.

Với ứng dụng cần thời gian đăng nhập dài hơn do MFA hoặc phê duyệt, hãy thiết kế cơ chế khôi phục/tiếp tục giao dịch có kiểm soát theo khả năng của nhà cung cấp. Không nên chỉ tăng TTL vô hạn cho state, verifier và nonce.

## 4. Sử dụng state một lần và kiểm tra callback

`state` là giá trị client gửi trong authorization request và nhận lại trong authorization response. Client phải so sánh state trả về với giao dịch đã khởi tạo, đồng thời xác nhận giao dịch vẫn còn hiệu lực và gắn với đúng phiên hoặc ngữ cảnh trình duyệt.

Quy trình xử lý callback:

1. Nhận callback từ redirect URI đã đăng ký.
2. Lấy state trả về và tìm đúng bản ghi giao dịch đang chờ.
3. Kiểm tra state khớp chính xác, bản ghi chưa hết hạn và thuộc phiên/ngữ cảnh đã khởi tạo.
4. Chuyển giao dịch từ `PENDING` sang trạng thái đang xử lý theo thao tác nguyên tử để callback lặp hoặc đồng thời không thể cùng được chấp nhận.
5. Nếu response chứa lỗi như `access_denied`, ghi nhận kết quả, dọn dữ liệu tạm và hiển thị thông báo phù hợp.
6. Nếu có authorization code, dùng verifier và các dữ liệu gắn với chính giao dịch đó để gọi token endpoint.

State nên là chuỗi ngẫu nhiên khó đoán, không chứa dữ liệu cá nhân hoặc URL chuyển hướng tùy ý. Một cách triển khai là dùng state như khóa tra cứu ngẫu nhiên và lưu dữ liệu còn lại ở phía máy chủ. Nếu cần chứa thông tin trạng thái, phải bảo vệ tính toàn vẹn và không để dữ liệu nhạy cảm lộ ra ngoài.

Không chấp nhận callback chỉ vì có tham số `code`. Nếu state thiếu, sai, đã dùng hoặc không gắn với phiên đang chờ, client phải từ chối phản hồi. Không tìm một giao dịch khác để ghép code vào và không tự tạo một phiên đăng nhập từ callback không khớp.

### Nhiều tab và callback đồng thời

Người dùng có thể mở nhiều tab đăng nhập cùng một ứng dụng. Nếu ứng dụng chỉ lưu một state hoặc một verifier toàn cục, giao dịch mới có thể ghi đè giao dịch cũ. Khi callback của tab đầu tiên quay về, ứng dụng có thể ghép nhầm verifier hoặc nonce.

Mỗi tab/giao dịch cần một bản ghi riêng. Khi callback đến, client tra cứu bằng state và thực hiện thao tác tiêu thụ nguyên tử. Nếu hai callback giống nhau đến gần như đồng thời, chỉ callback đầu tiên được chuyển từ `PENDING` sang `PROCESSING`; callback còn lại bị từ chối vì giao dịch đã được tiêu thụ.

Với ứng dụng web server-side, bản ghi giao dịch có thể nằm trong session store hoặc kho dữ liệu tạm thời dùng chung giữa các instance. Với SPA hoặc ứng dụng native, dữ liệu phải được liên kết với đúng browser context hoặc phiên ứng dụng và không dùng một biến toàn cục dùng chung cho mọi lần đăng nhập.

## 5. PKCE verifier và authorization code cũng chỉ dùng cho một giao dịch

PKCE tạo `code_verifier` ngẫu nhiên và gửi `code_challenge` tương ứng trong authorization request. Khi token request đến, AS kiểm tra verifier khớp challenge đã lưu cùng code. Client phải gắn verifier với đúng giao dịch và không tái sử dụng nó.

Authorization code do AS phát hành phải:

- Gắn với client đã yêu cầu code.
- Gắn với redirect URI được xác minh trong authorization request.
- Gắn với PKCE challenge nếu request đã sử dụng PKCE.
- Có thời hạn ngắn.
- Chỉ được đổi thành công một lần.

AS cần bảo đảm thao tác tiêu thụ code là nguyên tử. Nếu hai token request đồng thời gửi cùng một code, không được phát hành hai bộ token. Sau khi code được đổi thành công, AS đánh dấu code đã sử dụng và từ chối mọi lần sử dụng tiếp theo.

Client cũng phải xử lý code như dữ liệu dùng một lần. Nếu token request bị timeout, client không biết AS đã tiêu thụ code hay chưa. Gửi lại cùng code một cách mù quáng có thể dẫn đến `invalid_grant` hoặc tình huống không nhất quán. Theo thiết kế an toàn, client không retry code cũ khi kết quả không rõ; nó khởi tạo lại luồng authorize hoặc dùng cơ chế phục hồi đã được thiết kế rõ ràng.

## 6. Nonce và việc xác minh ID Token

`nonce` là tham số của OIDC. Client tạo nonce cho yêu cầu xác thực, gửi nó đến OP trong authorization request và nhận lại giá trị tương ứng trong claim `nonce` của ID Token. Client phải kiểm tra giá trị trong ID Token khớp với nonce được lưu cho chính giao dịch đó.

Các bước xử lý:

1. Tạo nonce ngẫu nhiên mới cho mỗi yêu cầu OIDC.
2. Lưu nonce trong bản ghi giao dịch cùng state và PKCE verifier.
3. Gửi nonce trong authorization request.
4. Khi token response có ID Token, xác minh chữ ký, issuer, audience, thời hạn và các claim OIDC bắt buộc.
5. Nếu request đã gửi nonce, so sánh claim `nonce` trong ID Token với giá trị đã lưu cho giao dịch đang xử lý.
6. Chỉ sau khi xác minh thành công mới dùng ID Token để thiết lập danh tính/phiên ứng dụng; sau đó tiêu thụ và xóa nonce.

Không so sánh nonce với một giá trị dùng chung cho mọi người dùng hoặc mọi phiên. Không bỏ qua kiểm tra nonce chỉ vì chữ ký ID Token hợp lệ: chữ ký chứng minh token do issuer ký, còn nonce chứng minh token gắn với yêu cầu xác thực cụ thể mà client đang xử lý.

Nonce không thay thế state. State được kiểm tra trong authorization response; nonce được kiểm tra trong ID Token. Một ứng dụng OIDC có thể cần cả hai để bảo vệ các ranh giới khác nhau của giao dịch.

## 7. Trạng thái giao dịch và thao tác dọn dữ liệu

Một mô hình đơn giản có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Có được tiếp tục xử lý callback? |
| --- | --- | --- |
| `PENDING` | Client đã chuyển người dùng đến AS và đang chờ phản hồi. | Có, nếu chưa hết hạn và state hợp lệ. |
| `PROCESSING` | Callback hợp lệ đã được nhận và giao dịch đang được xử lý. | Không chấp nhận callback thứ hai cho cùng giao dịch. |
| `COMPLETED` | Token đã được nhận và các bước xác minh cần thiết đã hoàn tất. | Không. |
| `FAILED` | Người dùng từ chối, AS trả lỗi hoặc bước xác minh thất bại. | Không. |
| `EXPIRED` | Giao dịch vượt quá deadline. | Không. |

Đây là mô hình triển khai gợi ý; hệ thống có thể dùng tên trạng thái khác. Điều quan trọng là chuyển trạng thái có kiểm soát và không cho phép giao dịch đã đóng quay lại `PENDING`.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Callback state hợp lệ
    PENDING --> FAILED: Người dùng từ chối / lỗi
    PENDING --> EXPIRED: Quá deadline
    PROCESSING --> COMPLETED: Đổi code và xác minh token thành công
    PROCESSING --> FAILED: Đổi code hoặc xác minh thất bại
    COMPLETED --> [*]: Xóa dữ liệu tạm
    FAILED --> [*]: Dọn dữ liệu tạm
    EXPIRED --> [*]: Dọn dữ liệu tạm
```

Khi giao dịch kết thúc, client nên dọn:

- State hoặc khóa tra cứu của state.
- PKCE verifier.
- Nonce và dữ liệu phụ trợ chỉ dùng cho xác minh giao dịch.
- Authorization code nếu client có giữ tạm trong bộ nhớ.
- Thông tin lỗi hoặc callback chứa bí mật trong buffer, URL và log nếu có thể loại bỏ an toàn.

Việc dọn nên diễn ra cả ở đường xử lý thành công lẫn đường lỗi, từ chối, người dùng đóng trình duyệt và timeout. Nếu ứng dụng bị dừng đột ngột, một tác vụ dọn định kỳ hoặc TTL của kho dữ liệu cần xóa các bản ghi `PENDING` đã hết hạn. Dọn dữ liệu không được xóa session đăng nhập đang hoạt động hoặc refresh token còn hiệu lực nếu chúng thuộc vòng đời khác.

## 8. Lưu trữ giao dịch an toàn theo loại ứng dụng

| Loại ứng dụng | Cách lưu trữ phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Web có backend | Lưu transaction server-side và liên kết với cookie phiên trình duyệt. | Cookie phiên nên dùng thuộc tính bảo vệ phù hợp như `Secure`, `HttpOnly`, `SameSite`; không đặt verifier trong URL. |
| SPA | Dùng vùng lưu trữ theo giao dịch và theo tab, chẳng hạn session-scoped storage, với cân nhắc rủi ro XSS. | Không dùng biến toàn cục cho nhiều tab; giảm thời gian tồn tại của verifier và không lưu token/secret không cần thiết vào local storage. |
| Mobile | Lưu dữ liệu giao dịch tạm thời trong vùng riêng của ứng dụng và gắn với phiên đăng nhập đang chờ. | Dùng trình duyệt hệ thống cho authorization; bảo vệ dữ liệu tạm và xóa khi callback hoặc timeout. |
| Desktop | Lưu transaction theo lần mở trình duyệt/loopback callback hoặc theo browser context. | Ràng buộc callback với đúng tiến trình đang chờ và chỉ lắng nghe loopback trong thời gian cần thiết. |

Không có một kho lưu trữ duy nhất phù hợp cho mọi client. Dữ liệu cần bảo vệ theo khả năng của nền tảng, nhưng các nguyên tắc vẫn giống nhau: tách giao dịch, giới hạn TTL, không ghi log bí mật, kiểm tra đúng phiên và tiêu thụ một lần.

## 9. Các tình huống lỗi và cách phục hồi

| Tình huống | Xử lý an toàn |
| --- | --- |
| Người dùng từ chối consent | Đối chiếu state, ghi nhận lỗi `access_denied`, đóng giao dịch và xóa verifier/nonce. |
| Callback không có state hoặc state không khớp | Từ chối callback; không đổi code và không tạo phiên. Ghi log sự kiện đã loại bỏ dữ liệu nhạy cảm. |
| Callback đến sau deadline | Đánh dấu giao dịch hết hạn và từ chối; yêu cầu người dùng bắt đầu lại nếu cần. |
| Callback bị gửi lại hoặc mở lại URL cũ | Từ chối vì giao dịch đã được tiêu thụ hoặc hết hạn. |
| PKCE verifier không khớp | AS trả lỗi đổi code; client đóng giao dịch và không thử verifier khác với code cũ. |
| Nonce trong ID Token không khớp | Không thiết lập phiên từ ID Token; đánh dấu giao dịch thất bại và điều tra khả năng nhầm phiên/replay. |
| Token request timeout | Không gửi lại code cũ một cách mù quáng; bắt đầu lại luồng hoặc dùng cơ chế phục hồi đã xác định. |
| Người dùng mở nhiều tab | Dùng state và transaction record riêng; không ghi đè dữ liệu giao dịch trước. |
| Ứng dụng bị đóng giữa luồng | TTL và tác vụ dọn định kỳ loại bỏ bản ghi đang chờ sau deadline. |

Không được giảm kiểm tra để “cứu” một giao dịch lỗi. Nếu không thể chứng minh callback thuộc giao dịch đang chờ, cách xử lý an toàn là từ chối và bắt đầu một giao dịch mới.

## 10. Ví dụ: hai tab đăng nhập đồng thời

Một người dùng mở ứng dụng quản lý công việc ở hai tab và bấm đăng nhập ở cả hai tab gần như cùng lúc.

1. Tab A tạo `state-A`, `verifier-A`, `nonce-A` và bản ghi giao dịch A.
2. Tab B tạo `state-B`, `verifier-B`, `nonce-B` và bản ghi giao dịch B.
3. AS trả callback của tab B trước. Client tìm đúng giao dịch B bằng `state-B`, kiểm tra phiên, tiêu thụ B và đổi code bằng `verifier-B`.
4. Sau đó callback của tab A đến. Client tìm giao dịch A, kiểm tra state và đổi code bằng `verifier-A`.
5. Nếu callback B được gửi lại, trạng thái B đã là `PROCESSING` hoặc `COMPLETED`, nên callback lặp bị từ chối.
6. Khi mỗi giao dịch hoàn tất, client xóa verifier, nonce và state tương ứng. Nếu tab A bị bỏ dở, TTL sẽ đưa giao dịch A sang `EXPIRED` và dọn dữ liệu tạm.

Nếu ứng dụng chỉ lưu một biến `state` hoặc một `code_verifier` cho toàn bộ người dùng, tab B có thể ghi đè dữ liệu của tab A. Khi callback A quay lại, client có thể ghép sai verifier hoặc nonce và gây lỗi xác thực. Lưu trạng thái theo từng giao dịch giải quyết vấn đề này.

## 11. Checklist về thời hạn, dùng một lần và cleanup

- [ ] Mỗi authorization request có state ngẫu nhiên riêng và được liên kết với đúng phiên/ngữ cảnh client.
- [ ] Mỗi giao dịch PKCE có verifier riêng; mỗi yêu cầu OIDC có nonce riêng.
- [ ] Giao dịch có `created_at`, deadline và trạng thái xử lý rõ ràng.
- [ ] Callback kiểm tra state trước khi xử lý code hoặc lỗi và chỉ được tiêu thụ một lần.
- [ ] Callback đồng thời hoặc phát lại không thể đổi cùng một giao dịch hai lần.
- [ ] AS gắn code với client, redirect URI và PKCE challenge; code hết hạn nhanh và chỉ đổi được một lần.
- [ ] Client gửi đúng verifier cho đúng code và không retry code cũ khi kết quả không rõ.
- [ ] Client xác minh nonce trong ID Token trước khi thiết lập phiên OIDC.
- [ ] Thành công, thất bại, từ chối và timeout đều kích hoạt cleanup.
- [ ] TTL hoặc tác vụ định kỳ dọn các giao dịch bỏ dở; dữ liệu tạm không xuất hiện trong log.
- [ ] Nhiều tab, nhiều cửa sổ và nhiều thiết bị có transaction record độc lập.

Quản lý thời hạn và dọn giao dịch giúp mỗi phản hồi chỉ được ghép với đúng yêu cầu đã tạo ra nó. State bảo vệ ranh giới request/response, PKCE bảo vệ bước đổi code, nonce bảo vệ mối liên hệ giữa yêu cầu OIDC và ID Token. Khi từng giá trị được tạo riêng, kiểm tra đúng, tiêu thụ một lần và xóa đúng lúc, ứng dụng giảm nguy cơ CSRF, replay và nhầm lẫn giữa các phiên đăng nhập.
