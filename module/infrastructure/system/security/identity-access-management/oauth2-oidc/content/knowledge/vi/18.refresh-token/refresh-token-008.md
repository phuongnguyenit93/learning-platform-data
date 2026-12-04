# Ghi token mới nguyên tử và tránh mất trạng thái

Khi Authorization Server bật refresh token rotation, một lần refresh thành công có thể làm refresh token cũ mất hiệu lực và trả về refresh token mới. Client phải lưu token mới một cách an toàn trước khi cho request tiếp theo sử dụng nó. Nếu client ghi access token và refresh token ở các thao tác rời rạc, nhiều tiến trình refresh đồng thời hoặc ứng dụng bị dừng giữa chừng, hệ thống có thể rơi vào trạng thái nửa cũ nửa mới: access token mới đi cùng refresh token cũ, token mới bị ghi đè, hoặc refresh token đã bị Authorization Server tiêu thụ nhưng chưa được lưu bền vững.

Không có transaction ACID chung bao trùm cả token endpoint từ xa và kho dữ liệu của client. Vì vậy, “ghi nguyên tử” ở đây có nghĩa là client cập nhật toàn bộ trạng thái token liên quan trong một transaction cục bộ, dùng đồng bộ hóa để chỉ có một luồng refresh được quyền cập nhật, và thiết kế rõ cách xử lý khi kết quả từ Authorization Server không thể xác định. Client không được giả định có thể rollback một refresh đã được Authorization Server xử lý.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Vì sao phải ghi token mới nguyên tử?

Giả sử client đang giữ cặp token:

```text
Access token  = AT-1
Refresh token = RT-1
Version       = 7
```

Client gửi `RT-1` đến token endpoint. Authorization Server chấp nhận refresh, vô hiệu hóa `RT-1` theo rotation policy và trả:

```text
Access token  = AT-2
Refresh token = RT-2
```

Nếu client lưu `AT-2` trước rồi mới lưu `RT-2`, ứng dụng có thể bị crash giữa hai thao tác. Sau khi khởi động lại, kho dữ liệu giữ `AT-2` nhưng vẫn có `RT-1`. Lần refresh tiếp theo gửi `RT-1` có thể bị từ chối hoặc kích hoạt reuse detection, tùy provider.

Tình huống ngược lại cũng nguy hiểm: client lưu `RT-2` nhưng access token và metadata vẫn là `AT-1`. Request API có thể tiếp tục dùng access token cũ đã hết hạn, trong khi một tiến trình khác tưởng trạng thái token đã hoàn tất. Vì vậy, access token, refresh token, thời điểm hết hạn, scope và phiên bản token phải được cập nhật như một đơn vị trạng thái nhất quán.

Các lỗi thường gặp:

- Ghi access token và refresh token bằng hai lệnh độc lập, không có transaction.
- Ghi refresh token mới nhưng thất bại khi ghi access token hoặc metadata.
- Trả access token mới cho caller trước khi token pair được lưu bền vững.
- Hai request cùng refresh một refresh token cũ; response đến không theo thứ tự và response cũ ghi đè response mới.
- Một instance đã lấy lock hết hạn vẫn tiếp tục ghi dữ liệu sau khi instance khác đã refresh thành công.
- Retry refresh token cũ sau timeout mà không biết Authorization Server đã rotate token hay chưa.

## 2. Nguyên tắc thiết kế

Một triển khai bền vững nên tuân thủ các nguyên tắc sau:

1. **Một token pair là một bản ghi logic:** access token, refresh token và metadata cần thiết được lưu cùng nhau.
2. **Một refresh đang hoạt động cho mỗi grant/session:** các request đồng thời phải chờ kết quả refresh chung thay vì cùng gửi refresh token cũ.
3. **Cập nhật có điều kiện:** chỉ ghi đè nếu phiên bản bản ghi vẫn là phiên bản mà luồng refresh đã đọc.
4. **Lưu bền vững trước khi công bố:** không trả access token mới cho các request khác trước khi cặp token mới đã commit.
5. **Không rollback trạng thái phía Authorization Server:** transaction cục bộ có thể rollback, nhưng không thể khôi phục refresh token cũ nếu server đã vô hiệu hóa nó.
6. **Xử lý kết quả không xác định:** timeout hoặc mất kết nối sau khi gửi request không chứng minh server chưa xử lý refresh.
7. **Ràng buộc đúng ngữ cảnh:** token pair phải gắn với đúng issuer, client, user/session, tenant và resource.
8. **Bảo vệ dữ liệu:** mã hóa refresh token khi lưu, giới hạn quyền đọc, không ghi token vào log/trace và xóa token theo quy trình logout/revocation.

## 3. Lưu token pair trong một transaction cục bộ

Kho lưu trữ nên biểu diễn trạng thái token của một grant/session thành một bản ghi logic. Ví dụ cấu trúc khái niệm:

```json
{
  "session_key": "sess-8d72",
  "issuer": "https://login.example.test",
  "client_id": "planner-web",
  "subject_key": "user-4821",
  "resource": "https://api.example.test",
  "access_token_ciphertext": "<encrypted AT>",
  "refresh_token_ciphertext": "<encrypted RT>",
  "access_token_expires_at": "2026-12-04T12:30:00Z",
  "scope": "profile tasks.read",
  "version": 7,
  "refresh_state": "READY"
}
```

Đây là mô hình minh họa, không phải schema chuẩn OAuth. `session_key` cần là định danh nội bộ ngẫu nhiên; token được mã hóa bằng KMS/secret store hoặc cơ chế bảo vệ phù hợp. Tránh dùng email hoặc tên người dùng làm khóa bản ghi. Nếu một client có nhiều resource/audience hoặc nhiều grant, cần phân biệt rõ từng token set để không ghi đè token của resource khác.

Sau khi nhận token response mới, client nên:

1. Kiểm tra response thành công và các trường bắt buộc theo token endpoint contract.
2. Xác định refresh token mới có được trả về hay không.
3. Chuẩn bị toàn bộ bản ghi mới trong bộ nhớ an toàn.
4. Mở transaction cục bộ.
5. Kiểm tra bản ghi hiện tại vẫn ở version mà luồng refresh đã đọc và vẫn thuộc đúng session/grant.
6. Cập nhật access token, refresh token, expiration, scope/token metadata và version trong cùng transaction.
7. Commit transaction.
8. Chỉ sau commit mới phát access token mới cho các request đang chờ.

Nếu transaction thất bại, client không được giả vờ refresh đã hoàn tất. Cần chuyển trạng thái sang xử lý lỗi/không xác định theo thiết kế, thay vì tiếp tục dùng cặp token không đồng bộ.

## 4. Không phải response nào cũng có refresh token mới

Theo RFC 6749, Authorization Server có thể phát hành refresh token mới trong refresh response. Nếu server phát hành refresh token mới, client phải loại bỏ refresh token cũ và thay bằng token mới. Tuy nhiên, không phải mọi provider đều rotate trong mọi lần refresh; response có thể không chứa `refresh_token` mới.

Client cần tuân theo contract của provider:

- Nếu response có refresh token mới: thay token cũ bằng token mới trong cùng transaction với access token và metadata.
- Nếu response không có refresh token mới và provider quy định token cũ tiếp tục dùng được: giữ nguyên refresh token hiện tại.
- Nếu provider có extension hoặc policy yêu cầu refresh token luôn được rotate: coi việc thiếu token mới là lỗi protocol/integration theo contract và không tự suy đoán.
- Không đặt refresh token thành `null` chỉ vì response không có trường đó, trừ khi provider quy định rõ hành vi này.
- Không giữ token cũ khi response đã cấp token mới; token cũ có thể đã bị vô hiệu hóa.

Pseudocode cho việc chọn refresh token:

```text
if token_response contains refresh_token:
    next_refresh_token = token_response.refresh_token
else if provider_contract says old token remains valid:
    next_refresh_token = current_refresh_token
else:
    mark refresh result as protocol/policy error
```

Việc thay token phải đi cùng cập nhật access token. Không lưu refresh token mới riêng lẻ rồi chờ một job khác cập nhật access token.

## 5. Single-flight: chỉ một luồng refresh cho mỗi grant

Một ứng dụng thường nhận nhiều API request gần như cùng lúc. Nếu access token sắp hết hạn, mỗi request có thể cùng phát hiện cần refresh và cùng gửi một refresh token. Với rotation, chỉ một request có thể thành công; các request còn lại dùng token cũ có thể nhận `invalid_grant` hoặc kích hoạt reuse detection.

Single-flight gom các yêu cầu refresh đồng thời thành một thao tác duy nhất:

1. Request đầu tiên phát hiện access token cần refresh và trở thành refresh owner.
2. Owner lấy lock theo khóa grant/session.
3. Các request khác chờ promise/future hoặc kiểm tra lại token sau khi owner hoàn tất.
4. Owner refresh một lần, lưu token pair mới nguyên tử.
5. Owner phát kết quả; các request đang chờ dùng access token mới.
6. Lock được giải phóng và trạng thái chờ được xóa.

```mermaid
flowchart TD
    A[Nhiều request cần API] --> B{Access token còn đủ hạn?}
    B -- Có --> C[Gọi API bằng token hiện tại]
    B -- Không --> D{Đã có refresh đang chạy?}
    D -- Có --> E[Chờ kết quả refresh chung]
    D -- Không --> F[Trở thành refresh owner]
    F --> G[Lấy lock theo grant/session]
    G --> H[Gọi token endpoint một lần]
    H --> I[Transaction lưu token pair mới + version]
    I --> J[Commit thành công]
    J --> K[Phát token mới cho request đang chờ]
    E --> K
```

Lock cần được giới hạn theo grant/session, không khóa toàn bộ người dùng hoặc toàn ứng dụng nếu không cần. Nếu một người dùng có nhiều client hoặc resource độc lập, mỗi token set cần khóa riêng.

## 6. Nhiều instance: distributed lock và optimistic concurrency

Single-flight trong bộ nhớ chỉ giải quyết request đồng thời trong cùng một process. Khi ứng dụng chạy nhiều instance, mỗi instance có thể cùng đọc `RT-1` và cùng refresh. Cần đồng bộ hóa ở tầng dùng chung như database hoặc distributed coordination service.

Hai cơ chế thường dùng:

### Distributed lock/lease

- Khóa theo `session_key` hoặc grant ID.
- Lease có thời hạn để process chết không giữ khóa vĩnh viễn.
- Owner phải gia hạn lease nếu thao tác kéo dài theo policy.
- Request khác chờ hoặc đọc lại bản ghi sau khi lock được giải phóng.
- Khi lease hết hạn, process cũ không được mặc nhiên tiếp tục ghi.

### Optimistic concurrency / compare-and-swap

Mỗi bản ghi có `version`. Luồng refresh đọc version 7. Khi lưu, client chỉ cập nhật nếu version vẫn là 7:

```sql
UPDATE oauth_token_store
SET access_token_ciphertext = :new_access,
    refresh_token_ciphertext = :new_refresh,
    access_token_expires_at = :new_expiry,
    version = version + 1,
    refresh_state = 'READY'
WHERE session_key = :session_key
  AND version = :expected_version;
```

Nếu số dòng cập nhật là 0, bản ghi đã thay đổi hoặc session không còn tồn tại. Luồng này không được ghi đè bằng dữ liệu cũ; cần đọc lại trạng thái và xác định refresh khác đã hoàn tất hay có xung đột.

Trong hệ thống cần bảo vệ chặt hơn, dùng fencing token/monotonic generation gắn với lock lease. Mỗi owner nhận một generation tăng dần; kho lưu trữ chỉ chấp nhận ghi từ generation mới nhất. Điều này ngăn một process cũ tiếp tục ghi sau khi lease của nó đã hết và process khác đã nhận quyền refresh.

## 7. Crash window: Authorization Server đã rotate nhưng client chưa lưu

Đây là trường hợp khó nhất. Client gửi `RT-1`, Authorization Server xử lý thành công, vô hiệu hóa `RT-1` và tạo `RT-2`, nhưng response bị mất trên đường truyền hoặc process crash trước khi lưu `RT-2`.

Trạng thái sau sự cố:

- Authorization Server có thể chỉ chấp nhận `RT-2`.
- Kho dữ liệu client vẫn chỉ có `RT-1`.
- Client không biết chắc server đã xử lý request hay chưa.

Không thể dùng transaction database để rollback thao tác đã xảy ra ở Authorization Server. Việc gửi lại `RT-1` một cách mù quáng có thể nhận `invalid_grant` hoặc kích hoạt reuse detection và thu hồi cả token family.

### Cách giảm cửa sổ lỗi

- Lưu trạng thái refresh bắt đầu và version trước khi gửi request, để sau crash biết có thao tác dở dang.
- Giữ refresh owner duy nhất và tránh các request khác dùng token cũ trong lúc đang refresh.
- Sau khi nhận response, ghi token pair trong một transaction cục bộ nhanh và bền vững.
- Chỉ phát access token mới sau commit.
- Dùng idempotency/retry mechanism chỉ khi Authorization Server công bố rõ hỗ trợ cho refresh operation; OAuth core không cung cấp cơ chế idempotency phổ quát cho refresh request.
- Nếu provider có rotation grace period hoặc cơ chế khôi phục token response, áp dụng chính xác theo tài liệu provider.
- Nếu không thể khôi phục và refresh token cũ không còn hợp lệ, chuyển phiên sang trạng thái cần reauthentication thay vì retry vô hạn.

### State machine gợi ý

```text
READY(version=7, RT-1)
    |
    | persist refresh intent
    v
REFRESH_IN_PROGRESS(version=7, operation_id=op-123)
    |
    | request sent to Authorization Server
    +---- response success + local commit ----> READY(version=8, RT-2)
    |
    +---- definitive OAuth error ------------> REAUTH_REQUIRED or READY by policy
    |
    +---- timeout/crash/unknown outcome ------> OUTCOME_UNKNOWN
```

`OUTCOME_UNKNOWN` không đồng nghĩa refresh thất bại. Đây là trạng thái cần xử lý theo khả năng phục hồi mà provider hỗ trợ. Client không được tự chuyển về `READY(RT-1)` rồi tiếp tục gửi token cũ như chưa có gì xảy ra.

## 8. Giao dịch cục bộ không thể làm giao dịch phân tán với token endpoint

Một database transaction chỉ kiểm soát dữ liệu trong database đó. Nó không thể rollback việc Authorization Server đã tiêu thụ refresh token. Vì vậy, quy trình thực tế là phối hợp state machine và transaction cục bộ, không phải một transaction ACID xuyên hai hệ thống.

Một mẫu triển khai có thể gồm:

1. Đọc token record và version hiện tại.
2. Lấy distributed lock/lease hoặc giành quyền bằng compare-and-swap.
3. Ghi `REFRESH_IN_PROGRESS`, operation ID và version/lease generation vào kho dữ liệu.
4. Gọi token endpoint bằng refresh token hiện tại.
5. Khi nhận response, chuẩn bị bản ghi token mới.
6. Trong transaction database, kiểm tra owner/generation/version vẫn hợp lệ.
7. Ghi access token, refresh token được giữ/thay, expiration, scope và version mới trong một commit.
8. Chuyển trạng thái về `READY`.
9. Chỉ sau commit mới trả access token cho caller và giải phóng lock.

Nếu process chết ở giữa, một recovery worker có thể thấy `REFRESH_IN_PROGRESS` đã quá hạn. Worker không nên tự động gửi lại refresh token cũ. Nó phải kiểm tra provider có khả năng idempotent recovery, grace period, token family status hoặc API hỗ trợ khôi phục hay không. Nếu không, chuyển sang `OUTCOME_UNKNOWN` và yêu cầu authorization lại khi không thể khôi phục an toàn.

## 9. Tránh response cũ ghi đè response mới

Ngay cả khi đã dùng lock, response có thể đến chậm hoặc một process cũ có thể tiếp tục chạy sau khi lease hết. Version/CAS và fencing giúp ngăn stale writer.

Ví dụ:

- Instance A đọc version 12 và bắt đầu refresh.
- Lease của A hết hạn do mạng chậm.
- Instance B nhận generation mới, refresh theo cơ chế provider cho phép và lưu version 13.
- A nhận response cũ muộn rồi cố lưu kết quả.

Nếu A chỉ dùng lệnh `UPDATE` không điều kiện, nó có thể ghi đè token mới của B. Nếu A phải cập nhật `WHERE version = 12` hoặc generation cũ, thao tác sẽ thất bại vì bản ghi đã ở version 13. A phải bỏ response stale và không trả token cũ cho caller.

Không dùng timestamp đơn thuần để quyết định response nào mới hơn nếu đồng hồ giữa các instance có thể lệch. Version tăng đơn điệu hoặc fencing token phù hợp hơn.

## 10. Xử lý lỗi và quyết định retry

| Tình huống | Có nên gửi lại refresh token cũ ngay? | Hành vi phù hợp |
|---|---|---|
| Nhận `invalid_grant` rõ ràng | Không | Dừng dùng token cũ; đánh dấu cần reauthentication hoặc xử lý theo provider policy. |
| Nhận `invalid_client` | Không | Sửa client authentication/configuration; không lặp token cũ. |
| Nhận lỗi mạng trước khi request được gửi chắc chắn | Có thể, nếu transport chứng minh request chưa được gửi và provider policy cho phép | Retry có giới hạn, vẫn giữ single-flight. |
| Timeout sau khi request có thể đã đến AS | Không retry mù quáng | Đánh dấu outcome unknown; dùng recovery/grace/idempotency của provider nếu có. |
| Nhận response thành công nhưng database commit thất bại | Không gửi token cũ lại ngay | Cố gắng hoàn tất persistence từ response còn trong bộ nhớ an toàn; nếu process đã mất response, xử lý như outcome unknown. |
| CAS/version update thất bại | Không ghi đè | Đọc lại bản ghi; nếu refresh khác đã commit, dùng trạng thái mới; nếu không xác định, điều tra conflict. |
| Access token hết hạn nhưng refresh đang chạy | Không khởi động refresh thứ hai | Chờ refresh owner hoặc trả lỗi tạm thời theo UX/API policy. |

Retry cần phân biệt lỗi transport với lỗi OAuth. Không dùng exponential backoff để lặp một `invalid_grant`; đây thường là trạng thái credential/grant không còn hợp lệ chứ không phải lỗi tạm thời.

## 11. Lưu trữ bền vững và bảo vệ dữ liệu token

Ghi nguyên tử không đủ nếu kho dữ liệu chứa token dạng plaintext hoặc có quyền truy cập quá rộng.

- Mã hóa refresh token khi lưu bằng KMS/envelope encryption hoặc secret store phù hợp.
- Giới hạn quyền đọc/ghi theo service identity; không để mọi backend service truy cập kho token.
- Tách khóa mã hóa khỏi dữ liệu được mã hóa; có quy trình rotation khóa.
- Không ghi token vào application log, SQL query log, tracing, crash dump hoặc audit event.
- Không đưa token vào cache dùng chung nếu cache không có access control, encryption và TTL phù hợp.
- Xóa token khi logout/revoke/session expiry theo chính sách; xem xét bản sao và backup theo retention.
- Gắn token record với issuer, client, subject, tenant, resource và grant để ngăn ghi nhầm chéo tài khoản.
- Bảo vệ transaction store khỏi rollback/restore snapshot cũ có thể làm refresh token cũ sống lại ở phía client.

Nếu khôi phục database từ backup cũ, refresh token trong backup có thể đã bị Authorization Server rotate hoặc revoke. Không mặc định token trong bản backup còn dùng được; phải kiểm tra trạng thái grant/provider hoặc yêu cầu người dùng authorization lại.

## 12. Khác biệt theo loại client

| Client | Nơi lưu token | Đồng bộ refresh | Lưu ý |
|---|---|---|---|
| Web backend/BFF | Server-side session/token store được mã hóa | Distributed lock/CAS nếu chạy nhiều instance | Browser chỉ giữ session cookie; không gửi refresh token cho frontend hoặc API downstream. |
| SPA | Hạn chế lưu lâu dài; cân nhắc BFF | Single-flight trong tab; phối hợp nhiều tab nếu provider hỗ trợ | XSS có thể đọc token trong runtime; rotation và storage không loại bỏ rủi ro XSS. |
| Mobile native | Secure storage của hệ điều hành | Một refresh owner theo account/client session | Xử lý app bị kill, mất mạng, background suspension và token rotation. |
| CLI | OS credential store hoặc secret manager | Lock theo profile/account | Tránh nhiều terminal process cùng refresh một token; dùng lock liên tiến trình. |
| Machine-to-machine | Secret manager/HSM/workload identity | Cache access token và single-flight lấy token mới | Client Credentials không dùng refresh token theo RFC 6749; thường xác thực workload lại. |

## 13. Kiểm thử các cửa sổ lỗi

Kiểm thử cần mô phỏng không chỉ refresh thành công mà cả crash, timeout, concurrency và response đến sai thứ tự.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Một request cần refresh | Token pair mới được lưu cùng một transaction và version tăng. |
| 20 request đồng thời trong một process | Chỉ một refresh request được gửi; các request còn lại dùng kết quả chung. |
| Nhiều instance cùng thấy access token hết hạn | Chỉ một owner refresh; các instance khác chờ hoặc đọc lại trạng thái. |
| Process crash trước khi gửi token request | Lease hết hạn; trạng thái có thể phục hồi mà không gửi trùng request. |
| Process crash sau khi AS rotate nhưng trước local commit | Đánh dấu outcome unknown; không replay token cũ mù quáng. |
| Database commit thất bại sau response thành công | Không phát token mới cho caller trước khi persistence hoàn tất; phục hồi theo provider policy. |
| Response cũ đến sau khi version mới đã commit | CAS/fencing ngăn stale response ghi đè token mới. |
| Token response không chứa refresh token mới | Giữ token cũ chỉ khi provider contract cho phép; không xóa nhầm. |
| Token response có refresh token mới | Thay token cũ cùng access token trong một commit. |
| Refresh token reuse bị phát hiện | Xử lý revoke family/reauthentication theo provider policy. |
| Restore database snapshot cũ | Không giả định refresh token cũ còn hợp lệ; xác minh hoặc yêu cầu authorization lại. |
| Logout xảy ra trong lúc refresh | Không ghi token mới vào session đã bị revoke/deleted; hủy hoặc loại bỏ kết quả theo trạng thái session. |

## 14. Checklist triển khai

- [ ] Token pair được lưu như một bản ghi logic, cập nhật trong một transaction cục bộ.
- [ ] Refresh token được mã hóa khi lưu và chỉ service cần thiết có quyền truy cập.
- [ ] Mỗi grant/session chỉ có một refresh owner tại một thời điểm.
- [ ] Nhiều instance được đồng bộ bằng distributed lock/lease và/hoặc CAS.
- [ ] Có version/fencing để ngăn stale writer ghi đè kết quả mới.
- [ ] Không phát access token mới cho caller trước khi token pair đã commit bền vững.
- [ ] Client xử lý đúng trường hợp provider không trả refresh token mới.
- [ ] Có state `REFRESH_IN_PROGRESS` và cách xử lý `OUTCOME_UNKNOWN` sau timeout/crash.
- [ ] Không retry refresh token cũ mù quáng sau khi request có thể đã đến Authorization Server.
- [ ] Có recovery policy theo provider: grace period, idempotency hoặc reauthentication.
- [ ] Logout/revocation không bị ghi đè bởi một refresh response đến muộn.
- [ ] Log, tracing, crash report và backup không làm lộ token.
- [ ] Kiểm thử concurrency, process crash, network timeout, commit failure và restore snapshot.

## 15. Ghi nhớ

Khi refresh token rotation được bật, Authorization Server có thể vô hiệu hóa refresh token cũ ngay khi cấp token mới. Client phải cập nhật access token, refresh token và metadata liên quan trong một transaction cục bộ, chỉ phát token mới sau commit. Single-flight ngăn nhiều request cùng refresh; distributed lock, version/CAS và fencing ngăn nhiều instance hoặc stale writer ghi đè kết quả mới. Không có transaction ACID chung giữa client database và token endpoint. Nếu Authorization Server đã rotate nhưng response bị mất trước khi client lưu, kết quả là không xác định; không gửi lại token cũ mù quáng vì có thể kích hoạt reuse detection. Hãy dùng recovery/grace/idempotency chỉ khi provider hỗ trợ rõ ràng, nếu không thể phục hồi an toàn thì yêu cầu authorization lại. Bảo vệ token store, xử lý logout/revocation trong lúc refresh và kiểm thử các cửa sổ crash/timeout/concurrency.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 1.5 Refresh Token và 6 Refreshing an Access Token.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, refresh token rotation, reuse detection và sender-constrained token.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 6819 — *OAuth 2.0 Threat Model and Security Considerations*.
