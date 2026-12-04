# Refresh đồng thời và token family bị vô hiệu

Refresh token cho phép client lấy access token mới mà không yêu cầu người dùng đăng nhập lại mỗi lần access token hết hạn. Để giảm rủi ro token bị đánh cắp và sử dụng lâu dài, authorization server có thể áp dụng refresh token rotation: mỗi lần refresh thành công, server phát hành refresh token mới và vô hiệu hóa token cũ.

Rotation tạo ra một tình huống dễ bị hiểu nhầm là tấn công phát lại. Nếu hai tab, hai request hoặc hai instance cùng dùng một refresh token gần như đồng thời, một request có thể đổi token thành công trong khi request còn lại gửi token cũ đã bị vô hiệu. Authorization server có thể xem lần dùng lại đó là dấu hiệu compromise và vô hiệu hóa token đang hoạt động trong cùng token family. Người dùng khi đó bị đăng xuất dù không có kẻ tấn công.

Bài học này giải thích vòng đời refresh token, race condition khi refresh đồng thời, reuse detection và cách thiết kế client/server để tránh tự kích hoạt cơ chế bảo vệ. Nội dung áp dụng cho SPA, web backend, BFF, mobile app và dịch vụ dùng OAuth 2.0/OIDC.

## 1. Refresh token và rotation

Access token thường có thời hạn ngắn và được gửi đến resource server để gọi API. Refresh token được gửi đến authorization server tại token endpoint để yêu cầu access token mới. Refresh token có giá trị cao hơn vì có thể tiếp tục tạo access token trong thời gian grant còn hiệu lực.

Một request refresh cơ bản dùng grant type `refresh_token`:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE
```

Confidential client còn phải xác thực client theo phương thức đã đăng ký. Public client không thể giữ client secret dùng chung; authorization server có thể ràng buộc refresh token với client và yêu cầu sender constraint như DPoP hoặc mTLS theo chính sách.

Với refresh token rotation, một lần refresh thành công có thể tạo chuỗi:

```text
R0 --refresh thành công--> R1 --refresh thành công--> R2 --refresh thành công--> R3
 |                         |                         |
 đã vô hiệu               đã vô hiệu               đã vô hiệu
```

Token mới thay thế token cũ. Authorization server giữ mối quan hệ giữa các token thuộc cùng grant hoặc phiên để phát hiện việc một token cũ được sử dụng lại. Nhóm token liên quan này thường được gọi là *token family*. Đây là khái niệm triển khai phía server; client không nên tự giả định có một claim hoặc endpoint tiêu chuẩn để truy vấn token family.

RFC 9700 khuyến nghị bảo vệ refresh token của public client bằng sender-constrained refresh token hoặc refresh token rotation có reuse detection. Khi rotation được dùng, authorization server cần giữ quan hệ giữa token cũ và token mới để có thể phát hiện token đã bị vô hiệu được gửi lại.

## 2. Race condition khi nhiều request cùng refresh

Race condition xảy ra khi nhiều tác vụ cùng đọc một refresh token hiện tại trước khi một tác vụ kịp lưu token mới. Các tác vụ sau đó cùng gửi token cũ đến token endpoint.

Ví dụ một SPA mở hai tab:

```text
Tab A                  Authorization Server                 Tab B
  |                              |                              |
  |---- refresh bằng R0 -------->|                              |
  |                              |<--------- refresh bằng R0 ---|
  |                              |                              |
  |<--- access A + R1 -----------|                              |
  |                              |--- R0 đã bị vô hiệu ----------|
  |                              |--- phát hiện reuse ------------|
  |                              |--- có thể vô hiệu family ------|
  |                              |                              |
```

Trình tự thực tế phụ thuộc thời điểm request đến và cách authorization server xử lý giao dịch. Nếu Tab A được xử lý trước, R0 bị thay bằng R1. Khi Tab B đến sau, R0 đã cũ. Nếu server áp dụng reuse detection nghiêm ngặt, lần dùng R0 thứ hai có thể khiến R1 và các refresh token còn hoạt động trong family bị thu hồi.

Một race tương tự có thể xảy ra trong các tình huống:

- Hai request API cùng nhận `401` và cùng gọi hàm refresh.
- Nhiều tab dùng chung refresh token trong browser storage.
- Hai instance backend cùng xử lý request của một phiên người dùng.
- Nhiều worker cùng chạy lịch refresh một credential.
- Mobile app có hai tiến trình hoặc callback nền cùng thực hiện refresh.
- Một request refresh tự động chạy đồng thời với thao tác refresh do người dùng kích hoạt.

Vì vậy, refresh token rotation phải được coi là một thao tác tuần tự theo từng token family hoặc phiên, không phải thao tác có thể chạy song song tùy ý.

## 3. Vì sao server vô hiệu hóa cả token family?

Khi authorization server nhận một refresh token cũ đã bị thay thế, server không thể luôn phân biệt được ai đang gửi:

- Client hợp lệ nhưng có một request cũ bị chạy trễ hoặc retry.
- Kẻ tấn công đã sao chép refresh token cũ và đang cố sử dụng lại.

Nếu server chỉ từ chối token cũ mà giữ token mới hoạt động, kẻ tấn công có thể đã lấy được token mới từ một lần refresh khác hoặc tiếp tục khai thác một nhánh token đang hoạt động. RFC 9700 mô tả cách xử lý reuse detection: khi phát hiện refresh token đã bị vô hiệu được sử dụng lại, authorization server có thể thu hồi refresh token hiện còn hiệu lực trong cùng grant vì không thể biết bên nào là hợp lệ.

Hành vi cụ thể và phạm vi family bị thu hồi phụ thuộc triển khai authorization server, nhưng client cần chuẩn bị cho kết quả này. Một lần refresh cũ có thể làm mất khả năng refresh tiếp theo và buộc người dùng xác thực lại.

Không phải mọi `invalid_grant` đều chứng minh có token theft. Token có thể hết hạn, bị thu hồi do logout, grant bị disable, client không khớp hoặc server phát hiện reuse. Cần dùng thông tin vận hành đã được làm sạch để phân loại nguyên nhân; không log refresh token nhằm điều tra.

## 4. Race condition mẫu: hai request cùng dùng R0

Giả sử một backend lưu refresh token R0 cho phiên `session-42`. Hai request API đồng thời phát hiện access token đã hết hạn:

| Thời điểm | Request A | Request B | Trạng thái phía server |
|---|---|---|---|
| T0 | Đọc R0 | Đọc R0 | R0 đang hoạt động |
| T1 | Gửi refresh R0 | Gửi refresh R0 | Hai request đang đến token endpoint |
| T2 | Được xử lý trước | Đang chờ | R0 được tiêu thụ, R1 được phát hành |
| T3 | Nhận R1 | Gửi/được xử lý với R0 cũ | R0 đã vô hiệu |
| T4 | Lưu R1 | Nhận `invalid_grant` hoặc lỗi tương đương | Server có thể phát hiện reuse và thu hồi family |
| T5 | Request tiếp theo dùng R1 | Phiên có thể đã bị mất hiệu lực | Cần đăng nhập lại hoặc xử lý theo chính sách server |

Lỗi ở đây không phải do chữ ký access token hay scope. Cả hai request có thể đã bắt đầu từ một trạng thái client hợp lệ. Vấn đề là client đã dùng cùng một refresh token nhiều lần trong khi server yêu cầu rotation theo chuỗi.

## 5. Client phải tuần tự hóa refresh

Client cần bảo đảm chỉ có một thao tác refresh đang diễn ra cho cùng một phiên/token family. Các request khác nên chờ kết quả của thao tác đó rồi dùng access token mới.

### Single-flight trong một tiến trình

Trong một runtime, có thể giữ một promise/future dùng chung cho refresh đang chạy. Khi nhiều request cùng cần refresh, chúng cùng chờ một kết quả thay vì gọi token endpoint riêng.

Pseudocode:

```text
function getValidAccessToken(session):
    if accessTokenIsUsable(session.accessToken):
        return session.accessToken

    if session.refreshInFlight exists:
        return await session.refreshInFlight

    session.refreshInFlight = refreshOnce(session.refreshToken)
    try:
        result = await session.refreshInFlight
        atomicallyStore(result.accessToken, result.refreshToken)
        return result.accessToken
    finally:
        session.refreshInFlight = null
```

Đây là pseudocode cho một runtime. Nó không tự giải quyết nhiều tab, nhiều process hoặc nhiều instance. Nếu hai tiến trình có bộ nhớ riêng, mỗi tiến trình vẫn có thể tạo một refresh request.

### Nhiều tab trong trình duyệt

Các tab cùng origin có thể phối hợp bằng Web Locks API, SharedWorker hoặc một cơ chế điều phối tương đương. `BroadcastChannel` có thể phát tín hiệu như “refresh đang chạy” hoặc “session generation đã đổi”, nhưng không nên phát tán refresh token qua message channel. Dữ liệu credential cần ở kho lưu trữ có kiểm soát; các tab chỉ cần biết khi nào nên chờ hoặc tải lại trạng thái phiên.

Nếu ứng dụng lưu token trong browser storage dùng chung, thao tác đọc token, refresh và ghi token mới cần có cơ chế đồng bộ. Chỉ dùng một biến promise trong mỗi tab là chưa đủ.

### Backend nhiều instance

Với backend chạy nhiều instance, cần một cơ chế đồng bộ dùng chung, chẳng hạn distributed lock theo session/token family hoặc cập nhật nguyên tử bằng version/compare-and-swap trong kho phiên. Khóa phải có phạm vi hẹp theo đúng phiên, có timeout/lease phù hợp và xử lý trường hợp process chết giữa giao dịch.

Một quy trình tổng quát:

1. Đọc bản ghi phiên cùng version hiện tại.
2. Lấy lock hoặc quyền cập nhật nguyên tử cho phiên đó.
3. Đọc lại refresh token mới nhất sau khi đã có lock; không dùng bản sao đã đọc trước khi chờ lock.
4. Gọi token endpoint đúng một lần.
5. Lưu access token, refresh token mới và version mới như một cập nhật nguyên tử.
6. Giải phóng lock; các request đang chờ đọc lại phiên và tiếp tục bằng token mới.

Không dùng một lock toàn cục cho mọi người dùng vì sẽ làm nghẽn hệ thống. Không để lock hết hạn khi request token endpoint vẫn đang chạy, nếu không một instance khác có thể lấy lock và gửi cùng token cũ. Có thể dùng lease đủ dài, gia hạn an toàn hoặc fencing/version check để ngăn chủ sở hữu lock cũ ghi đè trạng thái mới.

## 6. Cập nhật token mới phải nguyên tử

Sau khi token endpoint trả thành công, client thường nhận access token mới và refresh token mới. Nếu lưu hai giá trị ở hai thao tác độc lập, crash có thể để lại trạng thái không nhất quán:

- Access token mới đã lưu nhưng refresh token vẫn là R0 đã bị vô hiệu.
- Refresh token mới đã lưu nhưng metadata phiên/access token chưa cập nhật.
- Một request cũ ghi đè R1 bằng R0 sau khi request mới đã lưu.

Hãy lưu toàn bộ kết quả refresh cùng một phiên bản trong một transaction hoặc thao tác atomic. Có thể dùng `session_version` tăng sau mỗi lần refresh; chỉ cho phép ghi kết quả nếu version vẫn bằng giá trị đã đọc trước khi gửi request. Nếu version đã thay đổi, bỏ kết quả cũ và tải lại trạng thái phiên.

Ví dụ trạng thái lưu:

```json
{
  "session_id": "session-42",
  "version": 18,
  "access_token_ref": "secret-store:access/current",
  "refresh_token_ref": "secret-store:refresh/current",
  "updated_at": "2026-12-04T12:00:00Z"
}
```

Ví dụ này chỉ minh họa metadata; không nên ghi token thật vào log hoặc lưu token rõ trong một kho không được bảo vệ. Kho phiên phải bảo đảm tính bí mật, toàn vẹn và phân quyền truy cập.

Khi lưu kết quả refresh, hãy bảo đảm logout hoặc thu hồi phiên không bị một response đến trễ làm sống lại. Có thể dùng trạng thái session `revoked` hoặc generation/tombstone; transaction ghi token mới phải kiểm tra phiên vẫn hoạt động và version chưa bị thay đổi bởi logout.

## 7. Request đang chờ phải dùng token mới

Sau khi một request refresh thành công, các request khác đang chờ cần tiếp tục bằng access token mới. Không được gửi lại request bằng token cũ đã hết hạn hoặc tiếp tục gọi refresh bằng refresh token cũ.

Một interceptor API có thể thực hiện:

1. Gửi request với access token hiện tại.
2. Nếu nhận lỗi token hết hạn theo hợp đồng API, tham gia hoặc khởi tạo single-flight refresh.
3. Chờ refresh hoàn tất.
4. Lấy access token mới nhất từ session store.
5. Retry request ban đầu tối đa theo chính sách, tránh vòng lặp vô hạn.

Không refresh với mọi HTTP 401. API có thể trả 401 vì token sai audience, chữ ký không hợp lệ hoặc session bị thu hồi; refresh trong các trường hợp này có thể không giải quyết được lỗi. Dựa vào error code hoặc challenge được định nghĩa, không chỉ dựa vào status code.

Các thao tác nghiệp vụ có side effect cũng cần idempotency hoặc cơ chế bảo vệ riêng trước khi retry. Một request tạo thanh toán có thể đã được xử lý dù client nhận lỗi mạng; retry mù có thể tạo giao dịch trùng.

## 8. Khi response refresh bị mất sau khi server đã rotate

Một tình huống khó hơn xảy ra khi authorization server đã tiêu thụ R0 và phát hành R1, nhưng response bị mất do timeout hoặc đứt kết nối trước khi client nhận được R1.

Client chỉ còn R0. Nếu client gửi lại R0, server có thể xem đó là reuse vì R0 đã bị vô hiệu. Nếu reuse detection được bật, server có thể thu hồi token family. Client không thể tự tạo ra R1 hoặc suy đoán giá trị token mới.

Đây là lý do retry refresh cần được thiết kế thận trọng:

- Không tự động retry cùng refresh token vô hạn khi kết quả không rõ.
- Phân biệt lỗi trước khi request được gửi, lỗi kết nối không biết server đã xử lý hay chưa và response OAuth rõ ràng.
- Nếu server có cơ chế recovery hoặc grace period riêng, chỉ sử dụng theo tài liệu và cấu hình chính thức của nhà cung cấp.
- Nếu không có cơ chế khôi phục an toàn, chuyển phiên sang trạng thái cần xác thực lại thay vì tiếp tục dùng token cũ.
- Có thể giữ access token hiện tại cho đến khi hết hạn nếu vẫn hợp lệ và chính sách cho phép, nhưng không coi đó là khả năng refresh tiếp theo.

OAuth không định nghĩa một idempotency key chung cho refresh request để client lấy lại cùng response sau timeout. Một số nhà cung cấp có thể hỗ trợ khoảng grace hoặc cơ chế retry riêng; đó là hành vi triển khai, cần ghi rõ trong hợp đồng và kiểm thử.

## 9. Reuse detection và hành vi token family

Reuse detection là cơ chế phát hiện một refresh token đã bị thay thế hoặc thu hồi vẫn được gửi đến authorization server. Server dùng quan hệ giữa token cũ và token mới để nhận ra việc sử dụng lại.

Khi phát hiện reuse, server có thể:

- từ chối refresh request với `invalid_grant` hoặc lỗi tương đương;
- ghi nhận sự kiện bảo mật ở phía server;
- thu hồi refresh token hiện hành trong cùng token family;
- yêu cầu người dùng xác thực lại để tạo grant/phiên mới;
- phát tín hiệu hoặc audit event để nhóm vận hành điều tra.

Client không nên phụ thuộc vào một response body chứa thông tin chi tiết về family. Những thông tin đó có thể nhạy cảm và thường thuộc log nội bộ của authorization server. Client cần xử lý an toàn khi refresh token không còn dùng được: dừng retry, xóa credential cục bộ theo chính sách, kết thúc phiên ứng dụng và yêu cầu đăng nhập lại.

Không nên tự triển khai “grace window” bằng cách tiếp tục gửi token cũ khi đã nhận token mới. Nếu authorization server cho phép một khoảng chuyển tiếp, client vẫn nên tuần tự hóa refresh để tránh tạo thêm các lần dùng lại. Grace period quá rộng làm giảm khả năng phát hiện token theft.

## 10. Phân biệt lỗi refresh với `invalid_client`

Khi refresh thất bại, cần phân loại lỗi trước khi quyết định hành động:

| Lỗi | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| `invalid_grant` | Refresh token hết hạn, bị thu hồi, không còn hợp lệ, không thuộc client/grant hoặc bị reuse | Dừng retry token cũ; kiểm tra trạng thái phiên và yêu cầu đăng nhập lại khi cần |
| `invalid_client` | Client authentication thất bại | Kiểm tra client registration và phương thức xác thực; không kết luận refresh token bị reuse |
| `invalid_request` | Request thiếu hoặc sai tham số | Kiểm tra `grant_type`, `refresh_token`, Content-Type và encoding |
| `invalid_scope` | Scope yêu cầu không hợp lệ hoặc vượt quyền ban đầu | Kiểm tra scope; không tự mở rộng quyền |
| HTTP 429/5xx hoặc lỗi mạng | Có thể là lỗi tạm thời; chưa chắc server đã xử lý request | Áp dụng retry policy có giới hạn và phân biệt kết quả không xác định |

RFC 6749 quy định refresh token không hợp lệ thường được trả về bằng `invalid_grant`. Tuy nhiên, không thể chỉ từ mã lỗi phía client mà xác định chính xác đó là expiry, revocation hay reuse. Cần correlation ID và log server-side đã redact để phân loại.

## 11. Logout, revoke và refresh đang chạy đồng thời

Logout có thể xảy ra đúng lúc refresh đang chạy. Nếu không phối hợp, một response refresh đến trễ có thể ghi token mới vào kho sau khi người dùng đã logout.

Client và backend cần coi logout là một chuyển trạng thái có ưu tiên:

1. Đánh dấu phiên là `logging_out` hoặc `revoked` và tăng session version.
2. Ngăn request mới khởi tạo refresh cho phiên đó.
3. Hủy request đang chờ nếu có thể; nếu không thể hủy token endpoint request, vẫn phải ngăn response đến trễ ghi đè trạng thái logout.
4. Gọi revocation endpoint với token phù hợp theo chính sách và xác thực client nếu cần.
5. Xóa token local/server-side và cookie phiên; bảo đảm request tiếp theo không thể sử dụng session cũ.
6. Khi response refresh đến, kiểm tra session version/status trước khi lưu. Nếu phiên đã revoked, bỏ token mới và không phục hồi phiên.

Revocation của refresh token không nhất thiết làm mọi access token JWT đã phát hành mất hiệu lực ngay lập tức ở resource server xác minh cục bộ. Tác động phụ thuộc cách API kiểm tra trạng thái, TTL access token, introspection, denylist hoặc cơ chế session validation. Hợp đồng cần nêu rõ độ trễ thu hồi được chấp nhận.

## 12. Giảm rủi ro bằng sender-constrained refresh token

Rotation và reuse detection giúp phát hiện một số trường hợp refresh token bị sao chép. Sender constraint bổ sung bằng chứng rằng bên sử dụng token kiểm soát khóa hoặc chứng thư đã liên kết.

- **DPoP:** refresh token có thể được ràng buộc với khóa công khai; client gửi DPoP proof được ký khi gọi token endpoint theo profile hỗ trợ.
- **mTLS:** refresh token hoặc client authentication có thể được ràng buộc với chứng thư client theo cấu hình RFC 8705.

Sender constraint làm giảm giá trị của token bị đánh cắp đơn lẻ, nhưng không thay thế serialization. Hai tab hợp lệ vẫn có thể cùng giữ private key hoặc dùng cùng credential và gây race. Nếu attacker kiểm soát tiến trình hoặc thiết bị có quyền sử dụng khóa, sender constraint cũng không đảm bảo an toàn tuyệt đối.

## 13. Thiết kế theo loại client

| Loại client | Rủi ro đồng thời | Cách điều phối phù hợp |
|---|---|---|
| SPA nhiều tab | Nhiều tab cùng đọc refresh token từ shared storage | Web Locks/SharedWorker hoặc BFF; dùng message channel chỉ để báo trạng thái, không phát tán token |
| Native mobile | Request foreground và background cùng refresh | Một token manager dùng chung; serialize theo account/device session và lưu token mới atomic trong secure storage |
| Web backend một instance | Nhiều request của cùng session | Single-flight theo session trong tiến trình và cập nhật session store nguyên tử |
| Web backend nhiều instance | Request cùng session đi đến nhiều node | Distributed lock hoặc compare-and-swap/version tại kho dùng chung |
| BFF | Nhiều request browser cùng cần token | Khóa theo browser session/token family ở backend; cookie session không chứa refresh token |
| Service/workload | Nhiều worker cùng refresh credential | Credential manager tập trung hoặc lock theo workload identity; cân nhắc Client Credentials nếu không cần refresh token |

Nếu dùng Client Credentials, thông thường workload có thể yêu cầu access token mới bằng client authentication thay vì duy trì refresh token; không nên áp dụng refresh token cho service chỉ vì tiện nếu grant và chính sách không cần.

## 14. Logging và quan sát an toàn

Để điều tra refresh race, hệ thống cần biết có bao nhiêu refresh được khởi tạo, phiên bản session nào được dùng và kết quả ra sao. Không cần ghi refresh token.

Thông tin có thể ghi:

- client alias, issuer alias và loại client;
- correlation ID và session reference đã pseudonymize;
- session version/generation trước và sau refresh;
- số refresh đang chờ hoặc số request được gộp vào một lần refresh;
- outcome chuẩn hóa như `success`, `invalid_grant`, `timeout`, `reuse_suspected`;
- thời gian xử lý, số lần retry và instance xử lý.

Không ghi access token, refresh token, token response nguyên vẹn, cookie phiên, client secret hoặc DPoP proof chứa dữ liệu có thể liên kết. Không đưa session ID hoặc subject có cardinality cao vào metric label. Dùng correlation ID ngẫu nhiên để nối log/trace có phân quyền.

Các metric hữu ích gồm:

- tỷ lệ refresh thành công và thất bại theo client class;
- số lần refresh đồng thời được gộp thành một request;
- số `invalid_grant` sau rotation;
- số sự kiện reuse detection do authorization server báo về;
- số phiên phải xác thực lại sau refresh failure;
- độ trễ token endpoint và số timeout;
- số response refresh đến sau khi phiên đã logout.

Nếu metric `invalid_grant` tăng đột ngột sau một đợt deploy, kiểm tra thay đổi token manager, nhiều tab, retry policy, clock và rollout nhiều instance trước khi kết luận có tấn công. Vẫn cần giữ nguyên quy trình ứng phó nếu log server-side cho thấy reuse thực sự.

## 15. Kiểm thử race condition và token family

Kiểm thử phải mô phỏng đồng thời và các điểm lỗi trong giao dịch, không chỉ kiểm tra một lần refresh tuần tự.

### Kiểm thử refresh đồng thời

- Hai request cùng phiên cùng đọc R0 và gọi refresh tại cùng thời điểm.
- Nhiều tab cùng origin phát hiện access token hết hạn.
- Hai backend instance nhận request cùng session.
- Worker nền refresh đồng thời với request người dùng.
- Kiểm tra chỉ có một token endpoint request được gửi cho cùng generation.
- Xác nhận mọi request chờ đều nhận access token mới và không gửi lại R0.

### Kiểm thử lỗi giữa các bước

- Token endpoint đã rotate nhưng response bị mất.
- Client nhận response nhưng crash trước khi lưu R1.
- Access token được lưu nhưng refresh token mới không được lưu.
- Lock hết lease trong lúc request token endpoint đang chạy.
- Response cũ đến sau response mới và cố ghi đè session store.
- Logout xảy ra trong lúc refresh đang chạy.
- Hai request refresh có thứ tự response đảo ngược.

### Kiểm thử reuse detection

- Dùng refresh token cũ sau khi đã nhận token mới.
- Dùng lại token cũ từ một client/thiết bị thử nghiệm khác.
- Xác minh authorization server áp dụng đúng chính sách family revocation.
- Xác minh client dừng retry, xóa trạng thái credential cũ và yêu cầu xác thực lại khi cần.
- Xác minh access token hiện có được xử lý theo TTL/revocation policy đã định.

Chỉ chạy kiểm thử reuse với client, user và môi trường thử nghiệm. Không thử phát lại refresh token production hoặc tài khoản thật để xác minh cơ chế.

## 16. Checklist khắc phục refresh đồng thời

- [ ] Xác nhận authorization server có bật refresh token rotation và reuse detection hay không.
- [ ] Xác định token family/grant được áp dụng theo client, session, device hay một phạm vi khác trong triển khai.
- [ ] Client chỉ có một refresh operation đang chạy cho mỗi phiên/token generation.
- [ ] Nhiều tab/process/instance dùng cơ chế điều phối chung phù hợp.
- [ ] Sau khi chờ lock, client đọc lại refresh token mới nhất thay vì dùng bản sao cũ.
- [ ] Access token và refresh token mới được lưu cùng nhau bằng cập nhật atomic/version check.
- [ ] Request đang chờ dùng access token mới; không tự refresh lại bằng token cũ.
- [ ] Retry phân biệt lỗi chắc chắn chưa gửi, lỗi tạm thời và kết quả không xác định sau timeout.
- [ ] Không retry mù cùng refresh token sau `invalid_grant` hoặc reuse detection.
- [ ] Có cách xử lý response bị mất sau rotation; grace/recovery chỉ dùng nếu nhà cung cấp hỗ trợ chính thức.
- [ ] Logout/revocation ngăn response refresh đến trễ phục hồi phiên đã kết thúc.
- [ ] Sender constraint, TTL, secure storage và client authentication được cấu hình theo loại client.
- [ ] Log/metric dùng correlation ID và outcome đã chuẩn hóa, không chứa token hoặc cookie.
- [ ] Có kiểm thử hai request đồng thời, nhiều instance, response mất, crash và logout race.

Refresh token rotation tăng khả năng phát hiện token bị sao chép, nhưng cũng yêu cầu client quản lý trạng thái tuần tự và lưu token mới nhất một cách nhất quán. Khi nhiều request cùng dùng một token cũ, server có thể xem đó là replay và vô hiệu hóa token family. Single-flight, distributed coordination, cập nhật atomic và xử lý rõ ràng các trường hợp timeout giúp tránh việc chính ứng dụng tạo ra tín hiệu reuse ngoài ý muốn.
