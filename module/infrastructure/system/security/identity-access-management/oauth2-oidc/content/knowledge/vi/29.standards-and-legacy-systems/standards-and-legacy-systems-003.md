# OAuth 2.1 và theo dõi trạng thái chuẩn áp dụng

OAuth 2.1 là nỗ lực hợp nhất và cập nhật cách sử dụng OAuth 2.0 theo các khuyến nghị bảo mật đã được chuẩn hóa sau RFC 6749. Mục tiêu là đưa những lựa chọn an toàn hơn thành đường triển khai mặc định: Authorization Code với PKCE, so khớp redirect URI chính xác, loại bỏ các grant đã lỗi thời và kiểm soát chặt token. OAuth 2.1 không thay thế toàn bộ hệ sinh thái OAuth/OIDC bằng một giao thức hoàn toàn mới; nó gom các quy tắc cốt lõi và những cập nhật liên quan vào một đặc tả dễ áp dụng hơn.

Trạng thái tài liệu cần được theo dõi riêng với mức độ áp dụng trong sản phẩm. Một Internet-Draft có thể rất hoàn thiện và được nhiều nhà cung cấp triển khai, nhưng vẫn chưa phải RFC đã xuất bản. Ngược lại, một RFC đã xuất bản có thể là Informational hoặc Experimental, không nhất thiết là tiêu chuẩn giao thức bắt buộc. Khi đánh giá một hệ thống, cần xác định tài liệu nào đã được IETF thông qua, tài liệu nào vẫn đang thảo luận, phiên bản nào nhà cung cấp hỗ trợ và client legacy nào còn phụ thuộc hành vi cũ.

Trong phạm vi `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, bài học này giúp nhóm kỹ thuật đọc đúng trạng thái tiêu chuẩn, cập nhật thiết kế OAuth/OIDC và lập lộ trình chuyển đổi hệ thống cũ. Các nội dung áp dụng chung cho ứng dụng web, mobile và dịch vụ; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. OAuth 2.1 là gì?

OAuth 2.0 được định nghĩa ban đầu trong RFC 6749 và cách dùng bearer token được mô tả trong RFC 6750. Sau khi OAuth 2.0 được triển khai rộng rãi, nhiều tài liệu bổ sung các yêu cầu bảo mật cho native app, browser-based application, PKCE, redirect URI, token binding và các luồng nguy hiểm.

OAuth 2.1 đưa những cập nhật đó vào một framework thống nhất. Bản thảo hiện tại mô tả OAuth 2.1 là đặc tả thay thế RFC 6749 và RFC 6750 nếu được phê duyệt; nó cũng hợp nhất nội dung từ các tài liệu liên quan như OAuth 2.0 for Native Apps, PKCE, OAuth Security Best Current Practice và OAuth 2.0 for Browser-Based Applications.

OAuth 2.1 vẫn giữ mô hình vai trò quen thuộc:

- **Resource Owner:** chủ thể có quyền cấp quyền truy cập tài nguyên, thường là người dùng.
- **Client:** ứng dụng yêu cầu quyền truy cập.
- **Authorization Server (AS):** xác thực người dùng, nhận consent và phát hành token.
- **Resource Server (RS):** API hoặc dịch vụ bảo vệ tài nguyên và kiểm tra access token.

OAuth 2.1 là framework ủy quyền. OpenID Connect (OIDC) vẫn là lớp xác thực xây dựng trên OAuth 2.0, với các đặc tả riêng như OIDC Core và Discovery. Không gọi OAuth 2.1 là “OIDC 2.1”; việc một sản phẩm hỗ trợ OAuth 2.1 không tự động chứng minh sản phẩm hỗ trợ đầy đủ OIDC.

## 2. Trạng thái OAuth 2.1 tại thời điểm 04-12-2026

Khi kiểm tra IETF Datatracker ngày 04-12-2026, bản mới nhất được công bố là `draft-ietf-oauth-v2-1-17`, phát hành ngày 31-10-2026. Datatracker hiển thị tài liệu ở trạng thái **Active Internet-Draft**, trạng thái Working Group là **WG Document**, trạng thái IESG là **I-D Exists** và chưa có RFC number hoặc RFC publication status. OAuth Working Group có milestone dự kiến gửi tài liệu lên IESG trong tháng 12-2026.

Điều đó có nghĩa OAuth 2.1 vẫn là tài liệu đang được chuẩn hóa tại mốc thời gian của bài học. Không nên ghi “OAuth 2.1 là RFC” hoặc yêu cầu hệ thống tuyên bố tuân thủ một RFC OAuth 2.1 khi chưa có RFC được xuất bản. Trạng thái và lịch trình có thể thay đổi; phải kiểm tra Datatracker trước khi đưa kết luận vào hồ sơ tuân thủ hoặc hợp đồng.

| Thuộc tính | Giá trị tại 04-12-2026 |
| --- | --- |
| Tên tài liệu | The OAuth 2.1 Authorization Framework |
| Bản mới nhất đã kiểm tra | `draft-ietf-oauth-v2-1-17` |
| Ngày bản thảo | 31-10-2026 |
| Loại tài liệu | Active Internet-Draft |
| Trạng thái OAuth WG | WG Document |
| Trạng thái IESG | I-D Exists |
| RFC number | Chưa có |
| Milestone của WG | Dự kiến submit lên IESG trong 12-2026 |
| Kết luận sử dụng | Theo dõi và thử nghiệm theo draft; không coi draft là RFC đã xuất bản |

Nguồn trạng thái chính thức: [IETF Datatracker – draft-ietf-oauth-v2-1](https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/) và [OAuth Working Group documents](https://datatracker.ietf.org/wg/oauth/documents/). Nếu trạng thái trên Datatracker thay đổi, trạng thái mới nhất ở đó có giá trị hơn ảnh chụp hoặc tài liệu đào tạo cũ.

## 3. Những thay đổi quan trọng trong OAuth 2.1

OAuth 2.1 tập trung vào việc loại bỏ các lựa chọn dễ gây lỗi và đưa các yêu cầu bảo vệ đã được chuẩn hóa vào luồng mặc định.

| Chủ đề | Hướng OAuth 2.1 | Ý nghĩa với hệ thống |
| --- | --- | --- |
| Authorization Code | Dùng PKCE; AS phải thực thi PKCE theo quy tắc của draft. | Giảm nguy cơ authorization code bị đánh cắp hoặc chèn vào giao dịch khác. |
| PKCE method | Chỉ dùng phương thức không làm lộ verifier; hiện tại là `S256`. | Không dùng `plain` trong triển khai theo OAuth 2.1. |
| Redirect URI | So khớp chính xác với URI đã đăng ký. | Không dựa vào wildcard hoặc pattern matching rộng. |
| Implicit Grant | Bị loại khỏi đặc tả. | Không phát access token trực tiếp trong authorization response bằng `response_type=token`. |
| Resource Owner Password Credentials Grant | Bị loại khỏi đặc tả. | Client không thu thập mật khẩu người dùng để đổi trực tiếp lấy token. |
| Bearer token trong URL | Không còn được sử dụng theo cách query string. | Truyền token qua Authorization header theo RFC 6750 và các cập nhật bảo mật. |
| Refresh token cho public client | Phải sender-constrained hoặc one-time-use theo yêu cầu tương ứng. | Cần DPoP/mTLS hoặc refresh token rotation/reuse detection phù hợp. |
| Redirect URI ở token request | Bản thảo OAuth 2.1 bỏ tham số `redirect_uri` trong code exchange. | Cần kiểm tra tương thích với AS và client OAuth 2.0 cũ. |
| Client credentials | AS phải hỗ trợ client credentials trong request content theo draft. | Cần kiểm tra cách client xác thực và khả năng tương thích implementation. |

Các mục trên mô tả bản draft được kiểm tra, không phải tuyên bố rằng mọi nhà cung cấp đã triển khai cùng một thời điểm. Một số yêu cầu đã có nền tảng trong RFC hoặc BCP riêng, chẳng hạn PKCE ở RFC 7636 và OAuth Security BCP ở RFC 9700.

## 4. Luồng Authorization Code và PKCE là đường chính

Với ứng dụng web, mobile và native app, Authorization Code Flow kết hợp PKCE là lựa chọn mặc định cần hướng tới. Client tạo `code_verifier` ngẫu nhiên và gửi `code_challenge` đến authorization endpoint. Khi nhận authorization code, client gửi code cùng verifier đến token endpoint. AS xác minh verifier khớp challenge đã ghi nhận trước khi phát hành token.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo code_verifier và code_challenge S256
    C->>AS: Authorization request + redirect_uri + code_challenge
    AS->>U: Xác thực và xin consent theo policy
    U->>AS: Chấp thuận
    AS-->>C: Redirect với authorization code và state
    C->>C: Kiểm tra state
    C->>AS: Token request + code + code_verifier
    AS->>AS: Kiểm tra code, client, redirect URI và PKCE
    AS-->>C: Access token (và refresh token nếu được cấp)
    C->>RS: API request với access token
    RS->>RS: Xác minh token, audience và quyền
```

Các nguyên tắc cần áp dụng:

- Sinh `code_verifier` bằng bộ sinh số ngẫu nhiên mật mã và giữ bí mật trong suốt giao dịch.
- Dùng `S256`; không dùng `plain` theo hướng OAuth 2.1.
- Mỗi giao dịch có `state` riêng, được kiểm tra khi nhận callback.
- Với OIDC, dùng `nonce` và xác minh nó trong ID Token.
- Redirect URI phải được đăng ký và so khớp chính xác.
- Authorization code có thời hạn ngắn, dùng một lần và gắn với client/redirect URI theo quy tắc AS.
- Không đưa access token vào URL hoặc log.

PKCE không biến public client thành confidential client. Ứng dụng native hoặc SPA không thể giữ một `client_secret` cố định làm bằng chứng xác thực đáng tin cậy chỉ vì secret được đóng gói trong binary hoặc JavaScript.

## 5. Các grant cũ bị loại khỏi OAuth 2.1

### Implicit Grant

Implicit Grant từng trả access token trực tiếp trong authorization response qua user-agent. Cách này làm token xuất hiện trong môi trường front-channel, nơi có nguy cơ rò rỉ hoặc injection và khó ràng buộc token với client. OAuth 2.1 bỏ `response_type=token`; ứng dụng nên chuyển sang Authorization Code + PKCE.

### Resource Owner Password Credentials Grant

Password Grant yêu cầu client thu thập username/password của người dùng rồi gửi đến AS. Điều này làm client có khả năng nhìn thấy mật khẩu, khiến người dùng phải tin client với credential đăng nhập và phá vỡ ranh giới xác thực tại OP. OAuth 2.1 không định nghĩa grant này; hệ thống không nên tiếp tục dùng nó cho ứng dụng mới.

### Thay thế cho hệ thống cũ

Không thay Password Grant bằng cách tự tạo một endpoint nhận mật khẩu rồi gọi token endpoint phía sau. Với người dùng tương tác, dùng Authorization Code + PKCE qua user-agent phù hợp. Với thiết bị hạn chế giao diện, xem xét Device Authorization Grant theo RFC 8628 nếu AS hỗ trợ. Với tác vụ service-to-service không có người dùng, dùng Client Credentials hoặc workload identity phù hợp.

## 6. Redirect URI phải so khớp chính xác

Redirect URI là nơi AS gửi authorization response. Nếu AS chấp nhận pattern quá rộng, attacker có thể lợi dụng một URI do client kiểm soát hoặc một open redirect để lấy authorization code.

Ví dụ một URI đã đăng ký:

```text
https://app.example.com/oauth/callback
```

Các URI sau không tự động được coi là tương đương:

```text
https://app.example.com/oauth/callback/
https://app.example.com/oauth/callback?next=/home
https://sub.app.example.com/oauth/callback
http://app.example.com/oauth/callback
```

AS phải so sánh theo quy tắc chính xác và không chấp nhận wildcard tùy tiện. Client không nên tự ghép redirect URI từ header `Host`, query parameter hoặc dữ liệu do người dùng nhập. Với hệ thống legacy đang dựa vào pattern matching, cần kiểm kê từng redirect URI thực tế, đăng ký cụ thể và kiểm thử trước khi bật enforcement.

## 7. Token và refresh token cần giới hạn quyền

OAuth 2.1 tiếp tục nhấn mạnh giới hạn phạm vi sử dụng token:

- Access token có TTL phù hợp với mức rủi ro.
- Scope chỉ chứa quyền client cần cho tác vụ.
- Audience/resource giới hạn token cho đúng API.
- Resource server kiểm tra issuer, audience, thời hạn và quyền nghiệp vụ.
- Refresh token được bảo vệ riêng, không gửi đến API nghiệp vụ.
- Public client cần sender-constrained refresh token hoặc cơ chế one-time-use/rotation theo yêu cầu.

Với browser-based application, refresh token có rủi ro cao nếu bị lấy cắp vì attacker có thể dùng nó để xin access token mới. Bản draft hiện tại đưa thêm yêu cầu về lifetime/idle expiration đối với refresh token cho browser-based clients. Khi thiết kế BFF hoặc token-mediating backend, cần tham khảo thêm RFC 10017 và threat model của ứng dụng trình duyệt.

## 8. OAuth 2.1 không phải toàn bộ bộ tiêu chuẩn OAuth/OIDC

OAuth 2.1 gom các quy tắc cốt lõi nhưng không thay thế mọi extension hoặc đặc tả liên quan. Hệ thống thực tế vẫn cần chọn đúng tài liệu theo chức năng.

| Chủ đề | Tài liệu nền tảng | Khi cần xem |
| --- | --- | --- |
| OAuth 2.0 framework | RFC 6749 | Vai trò, endpoint, grant và protocol nền tảng đang được sử dụng rộng rãi. |
| Bearer token usage | RFC 6750 | Cách gửi bearer token và xử lý lỗi resource request. |
| PKCE | RFC 7636 | Tạo challenge/verifier và bảo vệ authorization code. |
| Native applications | RFC 8252 (BCP 212) | Redirect URI, external user-agent và ứng dụng native. |
| OAuth Security BCP | RFC 9700 (BCP 240) | Khuyến nghị bảo mật hiện hành cho OAuth 2.0. |
| Authorization Server Metadata | RFC 8414 | Discovery metadata và endpoint của AS. |
| Issuer identification | RFC 9207 | Phòng chống authorization server mix-up. |
| Token revocation | RFC 7009 | Thu hồi access token/refresh token theo khả năng AS. |
| Token introspection | RFC 7662 | Kiểm tra trạng thái opaque token hoặc trạng thái tập trung. |
| Device Authorization Grant | RFC 8628 | Thiết bị/CLI có hạn chế về trình duyệt hoặc nhập liệu. |
| mTLS-bound token | RFC 8705 | Xác thực client bằng chứng thư và ràng buộc access token. |
| Resource indicators | RFC 8707 | Chỉ định resource/audience mà token được yêu cầu. |
| JWT access token profile | RFC 9068 | Chuẩn hóa cấu trúc JWT access token. |
| Pushed Authorization Requests | RFC 9126 | Đẩy authorization request qua back-channel. |
| Rich Authorization Requests | RFC 9396 | Biểu diễn quyền chi tiết hơn scope chuỗi đơn giản. |
| DPoP | RFC 9449 | Sender-constrained token bằng proof-of-possession. |
| Browser-based applications | RFC 10017 (BCP 212) | Mô hình BFF, token-mediating backend và SPA/browser threat model. |
| OpenID Connect Core | OIDC Core 1.0 | ID Token, UserInfo, nonce và xác thực người dùng. |
| OpenID Connect Discovery | OIDC Discovery 1.0 | Metadata của OP và endpoint OIDC. |

Không phải tất cả RFC trong bảng đều là thành phần bắt buộc của mọi triển khai. Chọn tài liệu theo kiến trúc và yêu cầu; ghi rõ phần nào là protocol nền tảng, phần nào là extension, profile hoặc best practice.

## 9. Phân biệt Internet-Draft, RFC, Standards Track và BCP

Một tài liệu IETF có thể đi qua nhiều trạng thái. Tên gọi hoặc số phiên bản của tài liệu không đủ để kết luận nó đã trở thành tiêu chuẩn.

| Trạng thái/loại | Ý nghĩa | Cách sử dụng trong thiết kế |
| --- | --- | --- |
| Individual Internet-Draft | Đề xuất do cá nhân/nhóm tác giả đưa ra. | Theo dõi để nghiên cứu; không tuyên bố sản phẩm tuân thủ tiêu chuẩn. |
| WG Document | Tài liệu được Working Group nhận làm công việc của nhóm. | Có thể là hướng triển khai tương lai; nội dung vẫn có thể thay đổi. |
| Working Group Last Call | Giai đoạn nhóm lấy ý kiến cuối trước khi đề xuất bước tiếp. | Đọc issue/review và kiểm tra thay đổi trước khi cập nhật implementation. |
| IESG review/approval | Tài liệu được đưa qua quy trình xem xét của IESG. | Theo dõi trạng thái, review và điều kiện còn mở; chưa đồng nghĩa đã xuất bản RFC. |
| RFC – Proposed Standard | RFC thuộc Standards Track ở mức Proposed Standard. | Có trạng thái tiêu chuẩn chính thức; nhiều tài liệu dừng ở mức này. |
| RFC – Internet Standard | Mức tiêu chuẩn Internet hoàn thiện hơn sau khi đáp ứng yêu cầu trưởng thành/interoperability. | Thể hiện mức triển khai và khả năng tương tác rộng. |
| RFC – Best Current Practice (BCP) | Tài liệu ghi nhận thực hành tốt nhất hoặc quy trình được cộng đồng IETF thông qua. | Quan trọng cho thiết kế và vận hành dù không phải mọi BCP là protocol standard. |
| RFC – Informational | Công bố thông tin, không tự đại diện cho đồng thuận hoặc khuyến nghị của cộng đồng. | Đọc để hiểu bối cảnh; không tự coi là yêu cầu chuẩn tắc. |
| RFC – Experimental | Tài liệu cho nghiên cứu/thử nghiệm. | Đánh giá phạm vi thử nghiệm và rủi ro trước khi dùng production. |

Internet-Draft là tài liệu làm việc, có thể được sửa, thay thế hoặc hết hạn. RFC là kết quả xuất bản trong chuỗi RFC, nhưng phải xem status của từng RFC để hiểu đúng tính chất tài liệu. Một RFC cũng có thể được cập nhật, thay thế hoặc chuyển Historic; vì vậy chỉ tra số RFC là chưa đủ.

Các từ khóa `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT` và `MAY` thể hiện mức yêu cầu trong văn bản kỹ thuật theo BCP 14/RFC 2119 và RFC 8174. Tuy nhiên, nếu chúng xuất hiện trong một Internet-Draft, bản thân tài liệu vẫn là draft và có thể thay đổi trước khi xuất bản.

## 10. Cách theo dõi trạng thái chuẩn

Nên dùng nguồn chính thức theo từng câu hỏi:

1. **IETF Datatracker:** phiên bản mới nhất, trạng thái WG/IESG, lịch sử phiên bản, milestone, review và quan hệ tài liệu.
2. **OAuth Working Group documents:** danh sách draft đang hoạt động, draft chờ IESG và tài liệu mới được nhóm nhận.
3. **RFC Editor:** RFC đã xuất bản, status, errata, quan hệ Obsoletes/Updates và trạng thái xuất bản.
4. **IANA registries:** giá trị được đăng ký như grant type, token type, parameter, error code và metadata field.
5. **OpenID Foundation:** đặc tả OIDC, errata, profile và certification program.
6. **Nhà cung cấp/IdP:** phiên bản sản phẩm, profile được hỗ trợ, giới hạn triển khai và lịch nâng cấp.

Không dùng blog, slide hội nghị hoặc bài viết của nhà cung cấp làm nguồn duy nhất để xác định trạng thái chuẩn. Các nguồn đó hữu ích để hiểu thực tế triển khai, nhưng trạng thái chuẩn cần đối chiếu Datatracker/RFC Editor và tài liệu gốc.

### Quy trình theo dõi định kỳ

```mermaid
flowchart TD
    A[Chọn RFC hoặc Internet-Draft liên quan] --> B[Kiểm tra Datatracker và phiên bản mới nhất]
    B --> C{Đã xuất bản RFC?}
    C -->|Chưa| D[Ghi trạng thái draft, WG/IESG, expiry và milestone]
    C -->|Rồi| E[Kiểm tra RFC status, BCP/STD và publication date]
    E --> F[Kiểm tra Updates, Obsoletes, Errata và IANA]
    D --> G[Đối chiếu implementation/vendor support]
    F --> G
    G --> H[Đánh giá tác động và lập migration/test plan]
    H --> I[Cập nhật standards register và lịch review]
```

Một thay đổi draft mới không nhất thiết yêu cầu cập nhật production ngay. Trước tiên cần xác định thay đổi có ảnh hưởng đến luồng đang dùng, yêu cầu bảo mật, tương thích client/server hoặc hợp đồng với nhà cung cấp hay không.

## 11. Ghi nhận một chuẩn trong standards register

Một standards register giúp nhóm vận hành biết hệ thống đang dựa vào tài liệu nào, phiên bản nào và ai chịu trách nhiệm theo dõi.

Các trường nên có:

| Trường | Nội dung cần ghi |
| --- | --- |
| Document ID | RFC number hoặc tên draft đầy đủ. |
| Title | Tên tài liệu. |
| Version | Phiên bản draft hoặc revision RFC đang tham chiếu. |
| Status | Active I-D, WG Document, IESG review, RFC Proposed Standard, BCP, Informational... |
| Last checked | Ngày kiểm tra Datatracker/RFC Editor. |
| Normative dependencies | RFC/BCP/đặc tả mà tài liệu phụ thuộc. |
| Updates/Obsoletes | Quan hệ cập nhật hoặc thay thế tài liệu cũ. |
| Product support | AS, client, gateway và SDK nào hỗ trợ. |
| Current usage | Flow, grant, response mode hoặc token profile đang chạy. |
| Risk/impact | Rủi ro bảo mật, khả năng tương thích và ảnh hưởng nghiệp vụ. |
| Owner | Nhóm chịu trách nhiệm cập nhật và quyết định chuyển đổi. |
| Next review | Ngày hoặc điều kiện cần kiểm tra lại. |

Ví dụ một bản ghi cho OAuth 2.1 tại ngày của bài học:

```yaml
document_id: draft-ietf-oauth-v2-1
version: "-17"
title: The OAuth 2.1 Authorization Framework
status: Active Internet-Draft / WG Document / I-D Exists
last_checked: 2026-12-04
latest_revision_date: 2026-10-31
published_rfc: null
wg_milestone: Submit to IESG, 2026-12
implementation_policy: Track draft; do not claim RFC conformance
owner: Identity and Access Management
next_review: Before production profile changes or next standards review
```

Đây là ví dụ về cách quản lý trạng thái, không phải metadata máy đọc chính thức của IETF. Khi Datatracker đổi trạng thái, cập nhật bản ghi và lưu lại ngày kiểm tra.

## 12. Lập lộ trình chuyển đổi hệ thống legacy

Một hệ thống cũ có thể hỗ trợ nhiều kiểu client và grant khác nhau. Bật chính sách OAuth 2.1 cho toàn bộ client cùng lúc có thể làm hỏng luồng đăng nhập hoặc automation đang chạy. Cần kiểm kê trước khi thay đổi.

### Bước 1: Kiểm kê

Lập danh sách client, loại client, redirect URI, grant type, PKCE, cách xác thực client, scope, refresh token, token endpoint behavior và resource server. Tìm các dấu hiệu:

- Implicit Grant hoặc `response_type=token`.
- Resource Owner Password Credentials Grant.
- Authorization Code không có PKCE.
- PKCE `plain`.
- Redirect URI dùng wildcard hoặc pattern matching.
- Bearer token trong query string.
- Refresh token public client không rotation hoặc không sender-constrained.
- Client/server phụ thuộc tham số `redirect_uri` trong token request theo hành vi cũ.
- Client nhúng shared secret trong SPA/mobile/native binary.

### Bước 2: Phân loại mức rủi ro và phụ thuộc

| Nhóm | Ví dụ | Hành động ưu tiên |
| --- | --- | --- |
| Rủi ro cao | Password Grant, Implicit, token trong URL, redirect wildcard. | Lập kế hoạch loại bỏ hoặc thay thế sớm; giám sát chặt trong thời gian chuyển đổi. |
| Thiếu bảo vệ code | Authorization Code không PKCE hoặc dùng `plain`. | Nâng cấp client và AS để dùng PKCE `S256`. |
| Credential yếu | Public client có secret tĩnh, refresh token sống lâu không rotation. | Phân loại lại client, dùng phương thức phù hợp và giới hạn refresh token. |
| Tương thích protocol | Client cũ yêu cầu `redirect_uri` trong token request hoặc phụ thuộc response khác. | Kiểm tra profile, cấu hình theo client và test trước khi enforcement. |
| Đã phù hợp | Authorization Code + PKCE, redirect chính xác, token hạn chế. | Giữ kiểm soát regression và theo dõi cập nhật chuẩn. |

### Bước 3: Nâng cấp theo nhóm client

1. Thử nghiệm với client ít rủi ro và môi trường non-production.
2. Cập nhật thư viện/client để hỗ trợ PKCE `S256` và redirect URI chính xác.
3. Đăng ký redirect URI cụ thể; loại bỏ endpoint không còn dùng.
4. Cấu hình AS enforcement theo từng client registration nếu nền tảng hỗ trợ.
5. Chuyển refresh token public client sang rotation/reuse detection hoặc sender constraint.
6. Loại bỏ Implicit/Password Grant sau khi client đã chuyển đổi và telemetry xác nhận không còn traffic.
7. Thu hẹp hoặc tắt compatibility mode theo mốc thời gian được phê duyệt.
8. Kiểm thử rollback có kiểm soát; không khôi phục grant nguy hiểm chỉ để giải quyết lỗi vận hành.

### Bước 4: Quản lý thời gian chạy song song

AS có thể hỗ trợ client OAuth 2.0 cũ và client theo OAuth 2.1 trong giai đoạn chuyển đổi. Bản draft nêu rằng quy tắc áp dụng cho từng client do cấu hình AS quyết định và không định nghĩa một cơ chế negotiation version chung giữa client và AS.

Vì vậy, không nên dựa vào một tham số “version=2.1” tự đặt trong request. Hãy quản lý profile theo client registration, môi trường và cấu hình AS. Mỗi client cần có chủ sở hữu, ngày chuyển đổi và tiêu chí kết thúc compatibility mode.

## 13. Kiểm thử tương thích trước khi enforcement

Kiểm thử cần bao gồm cả luồng thành công, lỗi và hành vi tương thích:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Authorization Code có PKCE `S256` | Code exchange thành công khi verifier khớp. |
| Thiếu PKCE với client phải dùng PKCE | AS từ chối authorization/token flow theo policy. |
| PKCE verifier sai | AS từ chối đổi code. |
| Redirect URI chỉ khác dấu `/` hoặc scheme | Không được coi là match nếu không đúng URI đã đăng ký. |
| Implicit Grant | Client mới không dùng; AS không cấp access token theo `response_type=token` trong profile OAuth 2.1. |
| Password Grant | Client mới không dùng; AS từ chối theo policy. |
| Bearer token trong query | API không khuyến khích/không chấp nhận theo policy triển khai. |
| Refresh token public client bị replay | AS phát hiện reuse hoặc từ chối theo cơ chế rotation/sender constraint. |
| Client legacy gửi `redirect_uri` trong token request | Hành vi được kiểm tra theo profile tương thích đã cấu hình. |
| Native app | Authorization request mở external user-agent và dùng redirect phù hợp. |
| Browser-based app | BFF/token-mediating/browser pattern được đánh giá theo RFC 10017. |
| Nhiều issuer | Client ràng buộc transaction với issuer và chống mix-up. |

Kiểm thử không chỉ dựa vào response code. Cần kiểm tra audit log, token claims, grant được cấp, redirect thực tế, refresh behavior và khả năng từ chối token tại resource server.

## 14. Phân biệt trạng thái chuẩn với trạng thái sản phẩm

Một tiêu chuẩn đã xuất bản không có nghĩa mọi sản phẩm đã triển khai đầy đủ. Ngược lại, một sản phẩm có thể hỗ trợ một draft trước khi draft trở thành RFC. Standards register cần ghi riêng hai trạng thái:

- **Specification status:** IETF/RFC đang ở giai đoạn nào.
- **Implementation status:** AS, client, gateway, SDK và resource server đã hỗ trợ phần nào.

Ví dụ:

| Tình huống | Cách diễn giải |
| --- | --- |
| Draft đang hoạt động, nhà cung cấp có hỗ trợ thử nghiệm | Có thể đánh giá pilot; không tuyên bố RFC compliance. |
| RFC đã xuất bản, sản phẩm chưa hỗ trợ | Có chuẩn để triển khai nhưng cần kế hoạch nâng cấp hoặc giải pháp tương thích. |
| RFC đã xuất bản và sản phẩm hỗ trợ một phần | Ghi rõ profile/feature được hỗ trợ, không ghi chung “OAuth compliant”. |
| BCP mới cập nhật khuyến nghị bảo mật | Đánh giá lại cấu hình và threat model dù framework core chưa đổi. |
| RFC bị obsoleted hoặc có errata | Xác định phần nào bị thay thế, sửa lỗi và ảnh hưởng đến implementation. |

Tránh dùng nhãn mơ hồ như “OAuth 2.1 ready” nếu không có danh sách tính năng và phiên bản cụ thể. Một tuyên bố tương thích nên nêu grant, PKCE method, redirect policy, client authentication, token profile, revocation/introspection và các extension được hỗ trợ.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| OAuth 2.1 đã là RFC vì có số draft cao. | Phiên bản draft không phải RFC number; phải xem trạng thái Datatracker. |
| OAuth 2.1 là một giao thức hoàn toàn mới. | Đây là bản hợp nhất và cập nhật framework OAuth 2.0 cùng các BCP/RFC liên quan. |
| OAuth 2.1 thay thế OIDC. | OIDC Core/Discovery vẫn là đặc tả riêng cho lớp xác thực. |
| Mọi RFC đều là Internet Standard. | RFC có thể là Proposed Standard, BCP, Informational, Experimental hoặc trạng thái khác. |
| Có PKCE là không cần kiểm tra redirect URI. | PKCE và redirect URI bảo vệ các ranh giới khác nhau; cần cả hai. |
| Public client có thể giữ secret nếu obfuscate binary. | Secret nhúng trong public client không phải bằng chứng xác thực đáng tin cậy. |
| Chỉ cần cập nhật AS là xong. | Client, redirect URI, refresh token, API và quy trình vận hành cũng cần tương thích. |
| Draft mới nhất luôn phải đưa ngay vào production. | Cần theo dõi trạng thái, đánh giá thay đổi, hỗ trợ nhà cung cấp và thử nghiệm. |

## 16. Checklist theo dõi và áp dụng chuẩn

- [ ] Xác định RFC, BCP, OIDC specification và Internet-Draft liên quan đến từng tính năng.
- [ ] Kiểm tra phiên bản mới nhất trên IETF Datatracker; lưu ngày kiểm tra.
- [ ] Phân biệt Active Internet-Draft, WG Document, IESG review và RFC đã xuất bản.
- [ ] Kiểm tra RFC status, BCP/STD label, Updates, Obsoletes và Errata.
- [ ] Kiểm tra IANA registry khi dùng grant type, token type, parameter hoặc error code mở rộng.
- [ ] Không tuyên bố tuân thủ draft như một RFC đã xuất bản.
- [ ] Ghi rõ tính năng OAuth/OIDC mà AS, client và resource server thực sự hỗ trợ.
- [ ] Ưu tiên Authorization Code + PKCE `S256` và redirect URI exact match.
- [ ] Loại bỏ Implicit Grant và Resource Owner Password Credentials Grant khỏi ứng dụng mới.
- [ ] Không truyền bearer token trong URL; bảo vệ token và refresh token theo threat model.
- [ ] Kiểm tra refresh token rotation hoặc sender constraint cho public clients.
- [ ] Kiểm kê client legacy trước khi enforcement và chuyển đổi theo nhóm.
- [ ] Có compatibility mode theo client registration với thời hạn kết thúc rõ ràng.
- [ ] Kiểm thử authorization flow, refresh, redirect, revocation và resource-server validation sau mỗi đợt nâng cấp.
- [ ] Có owner và lịch review định kỳ cho standards register.

OAuth 2.1 giúp chuẩn hóa cách triển khai OAuth an toàn hơn bằng cách đưa PKCE, redirect URI chính xác và việc loại bỏ các grant rủi ro vào một framework thống nhất. Để áp dụng đúng, nhóm cần theo dõi trạng thái IETF thay vì chỉ dựa vào tên phiên bản, phân biệt draft với RFC/BCP đã xuất bản, kiểm kê hành vi legacy và nâng cấp từng nhóm client có kiểm soát. Tại ngày 04-12-2026, `draft-ietf-oauth-v2-1-17` vẫn là Active Internet-Draft; cần kiểm tra lại Datatracker trước mọi quyết định dựa trên trạng thái chuẩn.

## Tài liệu tham khảo chính thức

- [The OAuth 2.1 Authorization Framework – IETF Datatracker](https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/)
- [OAuth Working Group – Documents and status](https://datatracker.ietf.org/wg/oauth/documents/)
- [IETF Guide to the Standards Process](https://www.ietf.org/process/process/)
- [IETF RFC status categories](https://www.ietf.org/process/rfcs/)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7636 – Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 10017 – OAuth 2.0 for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc10017)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
