# Tích hợp API với đăng nhập, refresh token và xử lý lỗi mạng

Dự án này xây một API client cho ứng dụng di động có đăng nhập, phiên làm việc được khôi phục, access token ngắn hạn, refresh token và các tình huống mạng không ổn định. Thành công không chỉ là gọi được một endpoint sau khi đăng nhập: nhiều requests có thể cùng gặp token hết hạn, một refresh response có thể đến sau logout, hoặc server đã ghi dữ liệu nhưng response bị mất. Client phải giữ đúng session, phân loại lỗi và biết request nào được phép gửi lại.

Bài thuộc chương **Dự án thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc; xử lý quyền, vòng đời, lưu trữ ngoại tuyến và tác vụ nền; đánh giá giải pháp đa nền tảng khi phù hợp. Người học triển khai cùng một hợp đồng API/session trên Android Kotlin và iOS Swift, với transport và secure storage native tương ứng.

> **Nguyên tắc dự án:** thông tin phiên có một owner; refresh có một coordinator; mọi response gắn với session đã tạo request; retry tuân semantics của operation; lỗi mạng không tự biến thành logout hoặc xóa dữ liệu offline.

Các endpoints, accounts, tokens dạng nhãn, dữ liệu, thời gian và kết quả trong bài là **synthetic**. Snippets là thiết kế/skeleton chưa build hoặc chạy trên thiết bị trong lần soạn. Khi dùng OAuth/OIDC, chọn SDK/provider flow được duy trì và kiểm tài liệu đúng version; không tự dựng giao thức xác thực từ các đoạn mã rút gọn.

## 1. Mục tiêu và phạm vi dự án

### 1.1. Kết quả học tập

Sau dự án, người học có thể:

1. Tách authentication, authorization và session state của client.
2. Tích hợp đăng nhập native app theo flow phù hợp với nhà cung cấp.
3. Bảo vệ access/refresh credentials và không để chúng vào UI saved state/log.
4. Gắn token snapshot với request để xử lý 401 đến muộn.
5. Thiết kế single-flight refresh cho nhiều callers đồng thời.
6. Ngăn refresh cũ khôi phục session sau logout hoặc account switch.
7. Phân biệt refresh rejection, network failure và outcome không chắc chắn.
8. Phân loại HTTP, transport, decoding và cancellation errors.
9. Giới hạn retry, backoff, replay body và idempotency.
10. Kiểm Android/iOS bằng scripted server, native storage và release-like build.
11. Bảo toàn pending records, originals và operation ownership khi auth gián đoạn.
12. Bàn giao evidence cùng quyết định GO/NO-GO có phạm vi.

### 1.2. Ngoài phạm vi trực tiếp

Bài không xây identity provider production, không thiết kế password hashing server, không viết database migration hoặc toàn bộ sync engine. Database/outbox xuất hiện như nơi giữ công việc bền vững; cơ chế khôi phục UI/process và migration có chuyên đề thực hành riêng.

Client không tự xác nhận quyền đọc tài nguyên chỉ bằng account ID trong UI. Server vẫn phải kiểm credential, scope, tenant và resource ownership theo contract. Đăng nhập thành công không có nghĩa mọi endpoint đều được phép.

### 1.3. Hai mức hoàn thành phải tách

| Mức | Điều đã chứng minh | Điều chưa tự suy ra |
| --- | --- | --- |
| Contract prototype | State machine, scripted requests và fake storage đúng | Secure storage/OS integration thật |
| Native integration | Android/iOS transport/storage hoạt động trong scope | Mọi mạng/thiết bị production đều đạt |
| Release candidate | Bản ký đúng được kiểm với backend/kênh thử cho phép | Đã publish hoặc có approval thật |

Nếu chỉ làm mức prototype, ghi rõ. Không đưa một mock token vào app rồi gọi đó là đăng nhập production đã tích hợp.

## 2. Project brief: FieldLog API Session

### 2.1. Sản phẩm và nhu cầu

FieldLog cho nhân viên hiện trường tạo phiếu, chụp ảnh, lưu offline và đồng bộ khi có mạng. API cần biết người dùng thuộc khu vực nào và có quyền đọc/sửa phiếu nào. App có thể ở nền lâu, access token hết hạn và nhiều requests cùng chạy lúc người dùng mở lại.

Dự án có:

- Android Kotlin với coroutine-based networking/repository.
- iOS Swift với URLSession và một session owner có isolation rõ.
- Authorization server thử nghiệm hoặc SDK giả lập kiểm soát được.
- Resource API thử nghiệm có scripted failures.
- Secure credential-store adapters theo nền tảng.
- Persistent pending-operation store đã tồn tại dưới một interface.

### 2.2. Fixture nghiệp vụ

| Mục | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| API origin | `https://api.fieldlog.example` | Placeholder, không gọi dịch vụ thật |
| Auth origin | `https://auth.fieldlog.example` | Authorization server giả |
| User A | `INSPECTOR-A / AREA-NORTH` | Owner của dữ liệu lab |
| User B | `INSPECTOR-B / AREA-SOUTH` | Negative authorization |
| Phiếu | `FL-310`, revision 6 | Dữ liệu synthetic |
| Pending operation | `OP-FL-310-1` | ID mutation bền vững |
| Local reports | 32 | Phải giữ khi session hết hạn |
| Pending originals | 7 | Chưa canonical server ACK |
| Session epoch A | 41 | Client generation minh họa |
| Access generation | 5 | Tăng sau token update trong cùng session |
| Access token label | `AT-A-5` | Nhãn, không JWT/token thật |
| Refresh token label | `RT-A-8` | Nhãn, không credential dùng được |

Epoch và token generation là metadata nội bộ client, không gửi để thay server authorization. Mỗi bài tập nói rõ các ca độc lập hay cùng timeline; không cộng counts giữa các ca.

### 2.3. API surface của lab

| Operation | Endpoint giả định | Auth/replay contract |
| --- | --- | --- |
| Login authorization | Provider authorize/token endpoints | Theo SDK OAuth/OIDC phù hợp |
| Refresh | Token endpoint | Không đi qua resource 401-refresh loop |
| Current user | `GET /v1/me` | Bearer access token, replayable read |
| Read report | `GET /v1/reports/FL-310` | Server kiểm owner/tenant |
| Create/update command | `POST /v1/report-commands` | Operation ID + idempotency contract |
| Query operation | `GET /v1/operations/OP-FL-310-1` | Reconcile khi response mutation mất |
| Revoke/logout | Provider/app contract | Best effort server action, local fence ngay |

Tên paths không phải chuẩn OAuth. Chỉ authorize/token semantics theo provider; resource endpoints và idempotency trong bảng là hợp đồng riêng của lab cần backend thực hỗ trợ khi triển khai.

### 2.4. Mutation fixture

~~~json
{
  "operationId": "OP-FL-310-1",
  "reportId": "FL-310",
  "expectedRevision": 6,
  "changes": {
    "priority": "HIGH"
  }
}
~~~

Retry cùng logical mutation giữ ID và semantic payload. User sửa nội dung thành command khác cần operation/revision policy riêng. Client không đổi operation ID mỗi lần refresh hoặc mỗi attempt mạng.

### 2.5. Những bất biến bắt buộc

1. Không gửi bearer token tới origin ngoài allowlist đã duyệt.
2. Không có client secret nhúng trong app để giả native app là confidential client.
3. Nhiều resource 401 cùng generation chỉ khởi động một refresh flight.
4. Refresh response chỉ commit nếu epoch và credential version còn hợp lệ.
5. Logout/account switch làm response cũ không thể ghi lại credentials hoặc dữ liệu vào session mới.
6. Resource request chỉ replay tối đa một lần do auth recovery trong lab.
7. Transport timeout không tự chứng minh mutation chưa commit.
8. Refresh transient failure không tự xóa toàn bộ pending data.
9. 32 reports và 7 originals được giữ trước ACK theo fixture.
10. B không đọc/sửa `FL-310` của A dù client thay header/account string.

## 3. Kiến trúc client và phân chia trách nhiệm

### 3.1. Luồng chính

~~~mermaid
flowchart TD
  UI["Native UI / ViewModel"] --> USE["Authenticated use case"]
  USE --> API["Resource API client"]
  API --> SESSION["Session coordinator"]
  SESSION --> STORE["Secure credential store"]
  SESSION --> AUTH["Auth/token transport"]
  API --> HTTP["Resource HTTP transport"]
  USE --> DATA["Account-scoped repository/outbox"]
  HTTP --> SERVER["Resource API"]
  AUTH --> PROVIDER["Authorization server"]
~~~

Auth/token transport không dùng chính resource client có interceptor tự refresh 401. Tách đường này tránh refresh endpoint gọi lại coordinator theo vòng đệ quy.

### 3.2. Owner cho từng quyết định

| Thành phần | Chịu trách nhiệm | Không tự làm |
| --- | --- | --- |
| Login coordinator | Authorization transaction và callback validation | Ghi token vào mọi ViewModel |
| Session coordinator | Current epoch, credentials, refresh flight | Parse business errors của từng màn |
| Credential store | Protected storage và durable replace/clear | Chọn retry HTTP |
| Resource API client | Attach token, auth recovery budget | Tự xóa pending originals |
| Transport | TLS, request/response, cancellation | Quyết định 403 là logout |
| Repository/use case | Owner, operation ID, persistence và business mapping | Tin client account string là authz |
| UI | Loading, actionable errors, reauth CTA | Giữ refresh token hoặc gọi refresh song song |

Một single source of truth cho session giảm việc mỗi màn hình giữ token riêng rồi cập nhật lệch nhau.

### 3.3. Session state không phải một Boolean

~~~text
Bootstrapping
  -> SignedOut
  -> Authorizing
  -> Authenticated
  -> Refreshing (current session still identifiable)
  -> TemporarilyUnavailable
  -> ReauthenticationRequired
  -> SigningOut
~~~

Tên states là mô hình lab. Không cần mọi state là màn hình toàn app; một refresh nền có thể giữ cached data hiển thị đúng owner trong khi requests mới chờ. `Authenticated` cũng không có nghĩa access token được server chấp nhận ở mọi resource.

### 3.4. Request context được chụp khi gửi

~~~yaml
requestContext:
  sessionEpoch: 41
  accountScope: "INSPECTOR-A / AREA-NORTH"
  tokenGeneration: 5
  accessTokenReference: "private in-memory value, never log"
  operationId: "OP-FL-310-1 if mutation"
  authReplayCount: 0
  transportAttempt: 1
~~~

Khi response về, context giúp biết nó thuộc phiên/token nào. Không đọc “current account” lúc callback hoàn tất rồi gán response vào account hiện tại; account có thể đã đổi từ A sang B.

### 3.5. Kết quả network và UI state tách nhau

Một API client trả typed result như `Forbidden`, `Validation`, `TemporaryFailure` hoặc `SessionChanged`. UI quyết text/CTA theo màn hình. Không đưa localized server message trực tiếp thành logic hoặc HTML hiển thị không kiểm.

Cached content phải có owner và freshness label. User signed out không đồng nghĩa dữ liệu offline đã được quyền chuyển cho người đăng nhập kế tiếp; query/repository phải giữ partition đúng.

## 4. Tích hợp đăng nhập phù hợp native app

### 4.1. Dùng flow được provider hỗ trợ

Với OAuth/OIDC native public client, dùng authorization code flow với PKCE qua external user-agent được nền tảng hỗ trợ, thay vì thu password trong một embedded WebView tự quản. SDK/provider hướng dẫn sẽ nối authorize, redirect và code exchange. [RFC 8252 — OAuth for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)

Lab không hướng dẫn password grant cho OAuth. Nếu hệ thống có API login riêng, đó là protocol khác cần security review, MFA/session/credential policy của hệ thống; không gọi nó chuẩn OAuth chỉ vì response có `access_token`.

### 4.2. Authorization transaction là state có phạm vi

Các dữ kiện transaction cần được SDK/coordinator quản:

~~~text
provider/issuer and expected authorization server
registered client ID and exact redirect URI
PKCE verifier/challenge through supported SDK
state and other anti-forgery/correlation data
nonce when required by the OIDC flow
transaction ID, owner and expiration
user cancellation and callback-consumed state
~~~

Không log verifier, authorization code hoặc token response. Callback phải thuộc transaction đang chờ và được consume theo contract, không tạo session mới từ một URL bất kỳ mở app.

### 4.3. Không nhầm ID token với API access token

OIDC ID token phục vụ thông tin authentication cho client theo validation của protocol. Resource API cần credential mà API contract chấp nhận, thường là access token đúng audience/scope. Đừng lấy một token có tên dễ hiểu rồi gắn vào mọi request.

SDK phải validate issuer/audience/nonce/signature theo flow và provider; app không chỉ base64-decode JWT rồi coi payload đáng tin. Access token cũng có thể opaque; client không cần buộc nó là JWT để refresh đúng.

### 4.4. Login completion cần persistence boundary

Quy trình lab:

1. SDK hoàn tất code exchange/validation.
2. Map token response sang credential set có metadata cần thiết.
3. Kiểm transaction/session intent còn hợp lệ.
4. Ghi credential set theo secure-store contract.
5. Publish session authenticated sau khi commit đạt.
6. Load `/v1/me` hoặc resource profile theo provider/API contract.
7. Nếu profile load tạm lỗi mạng, giữ phân biệt credentials đã có với profile chưa tải được.

Không báo login failed rồi chạy lại browser flow chỉ vì API `/me` timeout sau khi token exchange đã thành công.

### 4.5. User hủy login

Hủy browser/system authentication sheet là outcome bình thường. App trở về SignedOut hoặc phiên trước còn hợp lệ theo product policy; không hiện một lỗi “mất mạng” giả và không retry authorization tự động vô hạn.

Nếu callback cũ đến sau hủy, SDK/transaction owner phải loại nó theo consumed/expired transaction state. Một screen mới không được nhận authorization code của transaction đã bị hủy chỉ vì cùng redirect scheme.

### 4.6. Client public không giữ bí mật server

Native app không bảo vệ được một shared client secret nhúng trong binary như server confidential client. Không thêm secret vào BuildConfig, Info.plist hoặc remote config rồi cho rằng người dùng không thể trích.

PKCE và provider mechanisms không thay backend authorization. Server vẫn quyết account/tenant/resource theo token hợp lệ; client label `tenant=AREA-NORTH` chỉ là input cần kiểm.

## 5. Credential store và khôi phục phiên

### 5.1. Credential set phải có version

~~~kotlin
data class CredentialSet(
    val accessToken: String,
    val refreshToken: String?,
    val accessExpiresAtEpochSeconds: Long?,
    val tokenGeneration: Long,
    val accountScope: String
)

data class SessionSnapshot(
    val epoch: Long,
    val credentials: CredentialSet
)
~~~

`accountScope` ở đây là client partition đã được xác định qua flow/API đáng tin của lab, không là authority server. Tokens không được data class tự log/toString trong implementation production; dùng secret wrappers/redaction hoặc loại khỏi diagnostic output.

### 5.2. Lưu trữ theo nền tảng

Android Keystore bảo vệ cryptographic key material; nó không phải API để lưu trực tiếp refresh token như một string preference. Có thể dùng key được bảo vệ để mã hóa credential blob trong storage phù hợp và quản lifecycle/backup theo thiết kế. [Android Keystore system](https://developer.android.com/privacy-and-security/keystore)

iOS có Keychain Services cho secrets, với accessibility/access-group policy cần chọn theo use case. Không chọn khả năng đọc khi locked/background theo thói quen; kiểm nhu cầu, bảo vệ dữ liệu và deployment context. [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services)

### 5.3. Một logical replace cho bộ credentials

Khi refresh rotation cấp access token mới và refresh token mới, tránh ghi hai keys rời rạc mà crash giữa chừng để lại cặp không nhất quán. Credential store cần expose logical atomic replace/versioned record hoặc protocol recovery tương đương.

~~~text
SecureCredentialStore:
  load() -> credential record or missing/locked/corrupt error
  replace(expectedRecordVersion, completeNewRecord) -> committed/conflict/error
  clear(expectedSessionIdentity) -> committed/conflict/error
~~~

Implementation phải chứng minh semantics thực trên storage. Không giả Room transaction bao gồm Keychain/Keystore và mọi memory state; cross-store consistency cần protocol của session owner.

### 5.4. Publish sau commit

Nếu memory có token mới nhưng secure-store write fail, session owner cần state rõ. Không báo refresh hoàn tất bền vững rồi restart dùng refresh token cũ có thể đã bị rotation invalidated.

Trong lab, commit failure chuyển `CredentialPersistenceFailure/reauth recovery` theo policy và chặn giả readiness. Có thể cho phép in-memory operation trong thiết kế khác, nhưng phải có explicit risk/recovery contract; không im lặng.

### 5.5. Bootstrapping không tự là SignedOut

Khi app khởi động, secure store có thể đang đọc, bị locked hoặc lỗi. UI chưa nên chớp Login rồi Home vì coi “chưa load” bằng “không có credentials”. Tách Loading, Missing, ProtectedDataUnavailable và Corrupt/ReadFailure.

Khi có credential record, session owner dựng epoch/session context mới và kiểm expiry/profile theo policy. Không cần gọi refresh ngay nếu access còn dùng được và không có trigger; cũng không coi cache token có nghĩa server session chắc chắn chưa revoke.

### 5.6. Expiry chỉ là tín hiệu cục bộ

`expires_in`/expiry metadata giúp refresh chủ động trước khi gửi khi phù hợp. Device clock có thể lệch hoặc thay; thêm skew margin có chủ đích và dùng clock abstraction để test. Không hardcode “token luôn hết sau 15 phút” nếu provider response khác.

Resource 401 có thể đến trước thời gian client dự đoán vì revocation hoặc server policy. Ngược lại, clock đi lùi không cho phép client kéo dài quyền server. Server vẫn quyết credential có hợp lệ không.

### 5.7. Logout fence trước, cleanup theo policy

Khi user logout:

~~~text
increment/invalidate session epoch immediately
stop accepting new requests under the old scope
detach or cancel old session-owned tasks as designed
clear credentials through protected-store protocol
attempt server revoke/logout if required and possible
apply local cache/pending-data policy without reassigning ownership
publish signed-out or cleanup-error state honestly
~~~

Server revoke có thể thất bại khi offline; local session vẫn phải bị fence ngay. Refresh response cũ không được ghi lại credentials sau logout. Không xóa pending originals theo một generic clear-all nếu product chưa có dữ liệu/consent policy.

## 6. Single-flight refresh: một coordinator cho nhiều requests

### 6.1. Vì sao refresh theo từng 401 là sai?

Giả sử năm resource requests cùng gửi `AT-A-5`. Tất cả nhận 401 vì token không còn hợp lệ. Nếu mỗi callback tự dùng `RT-A-8` để refresh, authorization server có thể nhận năm lần cùng refresh token. Với rotation, một lần có thể thành công còn các lần dùng token cũ bị từ chối hoặc kích hoạt cơ chế phát hiện reuse.

Đối với public clients có refresh tokens, OAuth security BCP yêu cầu cơ chế sender constraint hoặc rotation theo điều kiện nêu trong chuẩn. Lab chọn rotation để thiết kế tình huống kiểm. [RFC 9700 — Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700#section-4.14)

### 6.2. Single-flight nghĩa là gì?

Trong một session/credential generation, chỉ một refresh operation đang active. Callers khác cùng chờ outcome của flight ấy. Sau khi thành công, họ dùng snapshot mới nếu session vẫn là scope gốc; không mỗi caller tạo thêm một refresh chỉ vì response 401 của nó đến sau.

~~~mermaid
sequenceDiagram
  participant R1 as Request 1
  participant R2 as Request 2
  participant C as Session coordinator
  participant AS as Auth server
  R1->>C: 401 under epoch 41/gen 5
  C->>AS: Refresh using RT-A-8
  R2->>C: 401 under epoch 41/gen 5
  Note over C: Join existing flight
  AS-->>C: New credential set
  C->>C: Validate epoch/version, persist, publish gen 6
  C-->>R1: Snapshot gen 6
  C-->>R2: Snapshot gen 6
~~~

Các callers có thể replay resource request theo budget riêng. Single-flight refresh không tự giải quyết body replayability hoặc mutation idempotency.

### 6.3. Hai generations khác mục đích

| Giá trị | Khi nào đổi? | Ngăn lỗi gì? |
| --- | --- | --- |
| Session epoch | Login mới, logout, account/session replacement | Response A ghi vào B hoặc resurrect logout |
| Token generation | Credential update trong cùng session | 401 cũ gây refresh thừa sau khi đã có token mới |
| Flight identity | Mỗi refresh attempt/coordinator job | Flight cũ dọn state của flight mới |
| Credential record version | Protected-store compare/replace | Ghi credentials lên record đã được thay bởi thao tác khác |

Không dùng access token string làm correlation log. Metadata generation đủ để kiểm ordering trong client; token bytes cần giữ riêng tư.

### 6.4. Thuật toán recovery sau 401

Pseudocode là contract chuẩn của lab, cần hiện thực bằng synchronization thật:

~~~text
recoverAfter401(failedRequestContext):
  under coordinator isolation:
    current = currentSession
    if current missing or current.epoch != failed.epoch:
      return SessionChanged

    if current.tokenGeneration != failed.tokenGeneration:
      return current snapshot
      # A prior refresh already replaced the token used by failed request.

    if an active flight belongs to current epoch/credential version:
      flight = that flight
    else:
      require current refresh credential exists and is usable by policy
      create a shared flight with captured epoch + record version
      publish the flight in coordinator state before yielding isolation
      start refresh through token transport, outside coordinator lock

  await flight without letting one caller's cancellation destroy all waiters
  return the flight's committed snapshot or typed failure
~~~

So generation trước khi tạo flight là bước quan trọng cho delayed 401. Không chỉ kiểm `isRefreshing=false` rồi tạo refresh mới khi token đã được cập nhật.

### 6.5. Commit refresh outcome

~~~text
when refresh network operation returns:
  validate token response structurally and according to provider contract

  under coordinator isolation:
    if epoch or expected credential version no longer matches:
      discard credentials from this response
      finish this flight as SessionChanged
    else if response is a valid new credential set:
      persist complete replacement using expected record version
      only after durable success, publish new token generation
      finish flight with committed snapshot
    else:
      classify rejection / transient / ambiguous / persistence failure
      apply state transition only to the captured current session

    clear active-flight reference only if its identity is this flight
~~~

Không ghi secure store trước rồi mới kiểm epoch. Nếu epoch đã đổi sang B, ghi dù sau đó “ignore UI response” vẫn có thể đè credentials B bằng A.

### 6.6. Lock và network I/O

Không giữ một global lock chặn logout trong toàn thời gian network refresh. Ghi flight vào state dưới isolation rồi thực hiện I/O ngoài lock; khi về, kiểm lại epoch/version trước commit. Actor cũng có thể reentrant khi await, nên vẫn cần kiểm lại state.

Nếu chọn một implementation giữ mutex qua I/O vì đơn giản, phải hiểu logout/account switch có bị chờ tới timeout không. Lab yêu cầu local fence không phụ thuộc mạng nên chọn flight + guarded commit.

### 6.7. Một caller cancel không làm hỏng những callers còn lại

Request màn hình đóng có thể ngừng chờ refresh, nhưng background sync khác vẫn cần cùng flight. Shared refresh cần owner session/coordinator, không sống trong coroutine/Task của caller đầu tiên một cách vô tình.

Coordinator vẫn có timeout và teardown theo session. Nếu session logout, flight cũ được cancel/fence theo contract. Nếu mọi waiters đã rời, policy có thể cancel hoặc hoàn tất vì session benefit; chọn rõ và test, không dùng leak toàn cục.

### 6.8. Rotation response và token cũ

Lab giả định refresh thành công cấp cặp mới `AT-A-6/RT-A-9` và vô hiệu `RT-A-8`. Client phải thay complete record. Nếu provider cho phép response không có refresh token mới, adapter cần giữ token cũ **chỉ theo semantics provider đã xác nhận**, không tự áp quy tắc này cho server yêu cầu rotation.

Không gửi refresh token tới resource API. Không gắn refresh token làm bearer access token khi access hết hạn. Hai credential có vai trò khác nhau dù cùng là chuỗi.

### 6.9. Invalid grant không được xóa session mới

Giả sử flight của epoch 41 bị server reject, nhưng trong lúc chờ user đã đăng nhập B ở epoch 43. Handler rejection chỉ được xử lý scope epoch 41, không gọi `clearAllCredentials()` rồi logout B.

Trong lab, definitive refresh rejection của **current** credential record chuyển ReauthenticationRequired. Vẫn giữ pending data theo owner cũ và hiển thị CTA phù hợp. Không biến invalid grant thành retry vô hạn vì đây không là một lỗi mạng tạm thông thường.

## 7. Refresh failure và outcome không chắc chắn

### 7.1. Bốn loại kết quả cần phân biệt

| Loại | Ví dụ lab | Chuyển trạng thái |
| --- | --- | --- |
| Success committed | New record được persist và epoch/version khớp | Authenticated generation mới |
| Definitive rejection | Provider trả invalid_grant cho current refresh credential | ReauthenticationRequired |
| Transient known failure | DNS/offline trước khi gửi, retryable service error theo contract | Temporary unavailable, giữ scope/data |
| Ambiguous outcome | Server có thể đã rotate nhưng response mất | Recovery theo provider, không replay cũ mù quáng |

Transport thường không biết chính xác server đã nhận/commit hay chưa. `timeout` không tự chứng minh refresh token cũ vẫn dùng lại an toàn.

### 7.2. Response mất sau rotation

Timeline giả định:

~~~text
Client sends RT-A-8.
Server accepts and issues RT-A-9, invalidating RT-A-8.
Response is lost before client persists RT-A-9.
Client still only has RT-A-8.
~~~

Client không thể tự tái tạo RT-A-9. Khả năng recovery phụ thuộc authorization server: có grace/replay-safe handling, sender-constrained design, transaction recovery hoặc cần authorization lại. Không tự thêm retry POST token endpoint ở mọi network exception khi chưa có provider semantics.

### 7.3. Process death giữa token response và persistence

Tình huống tương tự có thể xảy ra khi app nhận response rồi process chết trước secure-store commit. Local atomic replace giúp tránh half-record nhưng không rollback server rotation. Đây là giới hạn distributed protocol cần được chấp nhận/giảm thiểu cùng provider.

Test lab cần fault point trước response, sau response trước persist, sau persist trước publish. Expected phải theo provider fixture; không hứa “không bao giờ cần đăng nhập lại” bằng một local transaction.

### 7.4. Refresh outage không đồng nghĩa user logout

Nếu auth server tạm 503 hoặc thiết bị offline, app nên giữ dữ liệu đúng scope và báo tạm chưa thể kết nối. Không dẫn user qua login browser liên tục mỗi lần mở màn hình khi dịch vụ đang outage.

Requests cần network có thể fail tạm hoặc chờ theo policy bounded. Cached content/offline editing có thể tiếp tục trong phạm vi sản phẩm cho phép; không tự cho người dùng thao tác server-only khi token chưa được xác nhận.

### 7.5. Phân biệt user cancellation

User hủy login khác user hủy một resource request và khác session logout. Caller cancellation cũng khác token endpoint timeout. Mỗi outcome cần code/state để UI chọn đúng CTA và diagnostics không đếm nhầm cancellation bình thường thành lỗi server.

Không catch CancellationException hoặc Swift CancellationError rồi refresh/retry. Owner đã không còn cần kết quả; tiếp tục retry sẽ giữ tài nguyên và có thể gây callback muộn.

### 7.6. Proactive refresh có giới hạn

Có thể refresh trước expiry theo skew margin để giảm 401 đầu tiên. Nó vẫn đi qua cùng coordinator và flight policy. Không tạo một timer refresh riêng trong mỗi ViewModel hoặc worker.

App background/process suspension làm timer không chạy đúng lịch; khi trở lại, kiểm snapshot/expiry và gọi coordinator khi cần. Không yêu cầu OS giữ app sống chỉ để refresh token đúng phút.

## 8. Android implementation theo ranh giới

### 8.1. Interfaces có thể fake

~~~kotlin
interface AuthTokenTransport {
    suspend fun refresh(refreshToken: String): RefreshNetworkOutcome
}

interface SecureCredentialStore {
    suspend fun load(): StoredCredentialRecord?
    suspend fun replaceIfVersion(
        expectedVersion: Long,
        next: StoredCredentialRecord
    ): StoreCommitOutcome
    suspend fun clearIfSession(sessionIdentity: String): StoreCommitOutcome
}

interface ResourceTransport {
    suspend fun execute(request: PreparedRequest): RawResponse
}
~~~

`StoredCredentialRecord`, outcomes và request models là types của dự án cần hoàn thiện. Interfaces giúp scripted tests kiểm network/commit ordering mà không phải mở Activity cho mọi trường hợp.

### 8.2. Coordinator sketch dùng Mutex và shared flight

~~~kotlin
class SessionCoordinator(
    private val sessionScope: CoroutineScope,
    private val tokenTransport: AuthTokenTransport,
    private val store: SecureCredentialStore
) {
    private val mutex = Mutex()
    private var current: SessionSnapshot? = null
    private var active: RefreshFlight? = null

    suspend fun recoverAfter401(failed: RequestAuthContext): Recovery {
        val decision = mutex.withLock {
            val session = current
                ?: return@withLock Decision.Done(Recovery.SignedOut)
            if (session.epoch != failed.epoch) {
                return@withLock Decision.Done(Recovery.SessionChanged)
            }
            if (session.credentials.tokenGeneration != failed.tokenGeneration) {
                return@withLock Decision.Done(Recovery.Ready(session))
            }
            active?.takeIf { it.matches(session) }?.let {
                return@withLock Decision.Wait(it)
            }
            val flight = createFlightFor(session)
            active = flight
            Decision.Start(flight)
        }

        return when (decision) {
            is Decision.Done -> decision.recovery
            is Decision.Wait -> decision.flight.awaitForCaller()
            is Decision.Start -> {
                launchRefreshInSessionScope(decision.flight)
                decision.flight.awaitForCaller()
            }
        }
    }

    // createFlightFor, launchRefreshInSessionScope and guarded commit implement
    // the algorithm in section 6; they are not empty production placeholders.
}
~~~

Đây là architecture sketch, không compile-ready class vì supporting models/flight/store protocol chưa khai báo. `createFlightFor` phải tạo shared completion được publish trước khi launch; `awaitForCaller` không để một waiter cancel shared owner; commit phải kiểm epoch/record version và flight identity.

### 8.3. Vì sao không đưa toàn logic vào interceptor ngắn?

Một header interceptor có thể lấy access snapshot, nhưng refresh có concurrency, persistence và session transitions riêng. Nhét tất cả vào một synchronous callback dễ tạo blocking/deadlock, nhiều lần retry hoặc gọi token endpoint qua chính client đang chờ refresh.

Nếu dùng OkHttp Authenticator, tuân callback/threading và follow-up semantics của version đã chọn, dùng token transport độc lập và response-chain limit. Nếu networking layer đã có auth recovery ở repository wrapper, không thêm một authenticator refresh thứ hai ngầm bên dưới.

### 8.4. Authenticated execution wrapper

~~~text
executeAuthenticated(operation):
  captured = coordinator.snapshotFor(operation.requiredScope)
  request = prepare(operation, captured.accessToken)
  response = resourceTransport.execute(request)

  if response is not a recoverable resource authentication failure:
    return mapResponseUnderCapturedScope(response, captured)

  if operation.authReplayCount >= 1:
    return AuthenticationRejected

  if operation cannot safely replay its body/semantics:
    return NeedsReconciliationOrUserAction

  replacement = coordinator.recoverAfter401(captured.context)
  require replacement belongs to the same original session scope
  replay using replacement access token and authReplayCount + 1
  map result only if originating scope is still valid
~~~

Pseudocode tách replay decision khỏi refresh. Nếu một request body là stream đã consume, không chỉ đổi Authorization header rồi gửi lại body rỗng.

### 8.5. Không block main thread

Network/secure-store operations chạy qua APIs/executors phù hợp; UI quan sát session state và domain result. Đừng gọi `runBlocking` trên main để lấy token hay chờ refresh. State update cần đúng dispatcher; network callback không tự mutate Compose state không có owner.

Coroutine scope refresh thuộc session coordinator được quản, không GlobalScope vô hạn. Requests UI có thể cancel khi màn hình đóng, còn durable sync do owner khác điều khiển theo product policy.

### 8.6. Connectivity callbacks chỉ là hint

Network monitor có thể nói có transport Wi-Fi/cellular nhưng API vẫn không reachable vì captive portal, DNS hoặc server outage. Luôn xử lý kết quả request thực. Không skip toàn bộ I/O vì một cached connectivity flag và không loop retry khi flag chuyển true.

Android network callback được dùng đúng lifecycle/permission context của project. Evidence mạng cần ghi exact fault injected, không chỉ “tắt Wi-Fi” trong khi cellular vẫn truyền dữ liệu.

## 9. iOS implementation và actor reentrancy

### 9.1. URLSession transport

~~~swift
import Foundation

struct HTTPPayload {
    let data: Data
    let response: HTTPURLResponse
}

final class ResourceTransport {
    private let session: URLSession

    init(session: URLSession) {
        self.session = session
    }

    func send(_ request: URLRequest) async throws -> HTTPPayload {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw ClientFailure.invalidResponse
        }
        return HTTPPayload(data: data, response: http)
    }
}
~~~

URLSession trả data và response; HTTP 4xx/5xx không được coi là success nghiệp vụ chỉ vì await không throw transport error. `ClientFailure` là model dự án. Cần configuration, timeouts, cancellation và redirect/auth-header policy phù hợp. [URLSession](https://developer.apple.com/documentation/foundation/urlsession)

### 9.2. Actor vẫn cần flight state

~~~swift
actor SessionCoordinator {
    private var current: SessionSnapshot?
    private var activeFlight: RefreshFlight?

    func recoverAfter401(_ failed: RequestAuthContext) async -> Recovery {
        guard let snapshot = current else { return .signedOut }
        guard snapshot.epoch == failed.epoch else { return .sessionChanged }

        if snapshot.tokenGeneration != failed.tokenGeneration {
            return .ready(snapshot)
        }
        if let flight = activeFlight, flight.matches(snapshot) {
            return await flight.waitForCaller()
        }

        let flight = makeFlight(snapshot)
        activeFlight = flight
        startSessionOwnedRefresh(flight)
        return await flight.waitForCaller()
    }

    // Completion re-enters the actor and validates epoch, record version,
    // persistence result and flight identity before publishing credentials.
}
~~~

Snippet là shape, chưa có supporting models/task owner và Swift Sendable/isolation implementation. Khi actor method await, actor có thể xử lý logout hoặc request khác. Vì thế kiểm snapshot trước await không đủ cho commit sau await; completion cần guarded state check như phần 6.

### 9.3. Tránh hai refresh vì actor reentrant

Một lỗi:

~~~text
actor method checks token expired
await refresh network call
store new tokens
~~~

Nếu không set `activeFlight` trước await, request thứ hai vào actor trong lúc network chờ cũng thấy expired rồi refresh lần nữa. Actor bảo vệ truy cập state theo từng đoạn, không tự serialize toàn transaction kéo dài qua await.

Test deterministic dùng barrier cho token response để đưa nhiều callers vào khoảng chờ; assert server chỉ nhận một refresh và store chỉ commit một replacement cho generation ấy.

### 9.4. UI MainActor khác session actor

Session coordinator quản credentials/concurrency; UI model trên MainActor map states thành thông báo. Không cần đặt toàn transport trên MainActor. Khi network result về, UI phải kiểm request owner/session context trước publish.

`Task.cancel()` không tự rollback server request đã commit. Nếu caller task hủy, giữ phân biệt “không còn chờ UI” và “operation outcome server không rõ”; mutation/outbox cần reconcile theo protocol.

### 9.5. Keychain errors có ý nghĩa

Keychain locked/protected-data unavailable, item missing và read/write failure không nên bị gộp thành SignedOut. Nếu refresh token chưa đọc được do device state, app có thể đợi điều kiện hợp lệ hoặc yêu cầu user mở app/đăng nhập lại theo policy.

Không fallback sang UserDefaults/plain file khi Keychain gặp lỗi. Record error category không chứa secret; kiểm behavior trên thiết bị thật nếu accessibility/background access là yêu cầu của sản phẩm.

### 9.6. Background networking và token expiry

Một background transfer có thể sống theo cơ chế OS khác foreground URLSession task. Thiết kế upload/auth cần biết ai tạo request, credential lifetime, cách nhận completion và recovery khi server từ chối. Không assume foreground refresh coordinator tự cập nhật header của request đã handed off cho OS.

Lab tập trung resource API foreground và owner-managed tasks; nếu mở rộng background transfer, tạo test/contract riêng. Không dùng một simulator successful request để tuyên bố mọi background token expiry đã được xử lý.

## 10. Phân loại lỗi mạng và HTTP thành outcome có hành động

### 10.1. Một request có nhiều điểm thất bại

~~~text
prepare/encode request
  -> resolve host/connect/TLS
  -> send headers and body
  -> server authenticates and authorizes
  -> server applies business operation
  -> response headers/body arrive
  -> decode/validate response
  -> persist canonical result under original scope
~~~

Lỗi ở cuối chuỗi không chứng minh các bước trước chưa xảy ra. Client cần phân loại theo những gì thật sự biết, không gán “chưa gửi” cho mọi exception.

### 10.2. Taxonomy cho lab

~~~kotlin
sealed interface ApiFailure {
    data object OfflineOrUnreachable : ApiFailure
    data object ConnectionTimeout : ApiFailure
    data object ResponseTimeout : ApiFailure
    data object TransportSecurity : ApiFailure
    data object Cancelled : ApiFailure
    data object AuthenticationRequired : ApiFailure
    data object Forbidden : ApiFailure
    data class Validation(val fields: Map<String, String>) : ApiFailure
    data class Conflict(val currentRevision: Long?) : ApiFailure
    data class RateLimited(val retryAfter: RetrySchedule?) : ApiFailure
    data class ServerUnavailable(val status: Int) : ApiFailure
    data object InvalidResponse : ApiFailure
    data object SessionChanged : ApiFailure
    data object OutcomeUnknown : ApiFailure
}
~~~

Types là gợi ý, supporting `RetrySchedule` và details mapping cần hoàn thiện. Không ép mọi lỗi I/O thành Offline; DNS, connect timeout, TLS trust, connection reset và read timeout có nguyên nhân khác. UI có thể dùng wording chung khi cần, diagnostics vẫn giữ category an toàn.

### 10.3. Bảng xử lý theo contract lab

| Quan sát | Hành động mặc định của lab | Không tự làm |
| --- | --- | --- |
| Recoverable resource auth failure | Một auth recovery/replay có điều kiện | Refresh vô hạn |
| 403 forbidden | Hiển thị không có quyền, giữ session đúng scope | Refresh để “xin thêm quyền” |
| 400/422 validation theo API | Map field errors đã allowlist | Retry cùng payload vô hạn |
| 409 conflict | Reload/reconcile revision theo nghiệp vụ | Ghi đè server mù quáng |
| 429 | Tôn trọng schedule/limit theo server contract | Hammer endpoint ngay |
| 5xx được phân loại retryable | Bounded retry nếu operation an toàn | Retry mọi POST không kiểm |
| TLS trust failure | Fail connection, diagnostics an toàn | Tắt certificate validation |
| Malformed success body | InvalidResponse, giữ dữ liệu pending | Mark synced vì status 200 |
| Cancellation | Dừng chờ theo owner | Đếm thành lỗi mạng để auto-retry |
| Mutation response mất | OutcomeUnknown/reconcile | Tạo operation ID mới |

HTTP semantics cung cấp nền tảng cho status, method semantics và Retry-After; quyết định tự động retry vẫn phải xét operation contract và replay safety. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)

### 10.4. Không refresh mọi 401 từ mọi origin

Resource API và authorization server có vai trò khác. Refresh trigger cần được giới hạn đúng endpoint/origin, response contract và attempt budget. Proxy authentication hoặc response từ một dịch vụ khác không được dẫn token tới nơi tùy ý.

Với bearer resource errors, protocol có thể cung cấp `WWW-Authenticate`/error để phân biệt invalid token và insufficient scope. Dùng API/provider contract, không parse một localized body message như “expired” để quyết định. [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)

### 10.5. 200 chưa là canonical success

Response 200 có thể body không đúng schema, thiếu operation ID hoặc chứa revision không hợp lệ. Client decode/validate và persist canonical result trước khi UI báo synced. Nếu persistence fail sau response hợp lệ, server có thể đã commit nhưng local state chưa cập nhật; cần reconciliation chứ không gửi mutation mới không có idempotency.

Đối với fixture, ACK phải gắn `OP-FL-310-1`, report/owner hợp lệ và server revision theo contract. Không xóa 7 originals chỉ vì socket nhận bytes.

### 10.6. Error payload không phải UI content mặc định

Server thử có thể trả:

~~~json
{
  "error": {
    "code": "revision_conflict",
    "correlationId": "CORR-LAB-771",
    "currentRevision": 7,
    "message": "Diagnostic text may change"
  }
}
~~~

Logic dựa stable code/typed fields, UI localize CTA như “Tải phiên bản mới để đối chiếu”. Không render raw HTML/stack trace hoặc phản chiếu token từ body vào màn hình/log.

## 11. Retry, backoff và replay request

### 11.1. Ba ngân sách riêng

~~~yaml
budgets:
  authReplay:
    maximumPerResourceInvocation: 1
  transportRetry:
    maximumAttemptsForApprovedRead: 3
  durableMutation:
    scheduling: "outbox policy, not a nested UI retry loop"
~~~

Số trên là policy lab, không chuẩn chung mọi hệ thống. Tách budgets tránh ba transport attempts × hai auth attempts × worker retries tạo nhiều calls ngoài dự kiến. Ghi attempt reason và total elapsed budget.

### 11.2. Backoff có jitter

Ví dụ policy học tập:

~~~text
base = 0.5 seconds
cap = 8 seconds
retry number k starts at 0
upperBound(k) = min(cap, base * 2^k)
chosenDelay = random value within [0, upperBound(k)]
~~~

Jitter giúp clients không cùng retry đúng nhịp sau outage. Clock/scheduler/random source có thể inject để test deterministic. Không dùng sleep thật hàng chục giây trong unit tests; assert schedule được tính và advancement của virtual time.

### 11.3. Retry-After và deadline

Khi server gửi Retry-After hợp lệ theo contract, parse cả representation được API hỗ trợ, tính thời gian chờ có giới hạn và xét deadline của operation. Một HTTP-date chịu clock skew; ghi parsing/default behavior rõ.

Nếu server yêu cầu đợi lâu hơn UI request budget, trả state rate-limited/scheduled thay vì giữ spinner vô hạn. Worker có thể lưu next-attempt time theo policy, nhưng không cần migration chi tiết trong dự án này.

### 11.4. Body replayability

| Body/operation | Có thể replay ngay? | Điều kiện |
| --- | --- | --- |
| GET read không side effect theo contract | Thường có | Scope/session còn đúng và budget |
| Immutable JSON command | Có thể | Idempotency/rejection semantics được backend bảo đảm |
| Stream từ source tạm | Chưa chắc | Có thể mở lại đúng bytes và access còn |
| Multipart upload đã consume | Chưa chắc | Rebuild body từ durable source/session protocol |
| Payment/destructive command | Không mặc định | Protocol idempotency/reconciliation riêng |
| Request có nonce one-time | Theo protocol | Không phát lại nonce sai semantics |

Không nói “401 nghĩa server chưa xử lý gì” cho mọi custom API. Lab backend cam kết auth check trước business mutation; khi triển khai thật cần xác nhận contract. Nếu request không safely replayable, refresh có thể hoàn tất nhưng operation vẫn cần user action/reconcile.

### 11.5. Timeout sau mutation

Timeline:

~~~text
Client sends OP-FL-310-1 with expected revision 6.
Server commits revision 7 under that operation ID.
Response is lost.
Client times out.
~~~

Expected: giữ operation pending/unknown, query operation status hoặc retry cùng idempotency contract. Không tạo `OP-FL-310-2` chỉ vì timeout. Nếu server không hỗ trợ cách xác định outcome, client không thể tự bảo đảm exactly-once; nêu giới hạn và thay API design nếu nghiệp vụ cần.

### 11.6. Auth replay không đổi payload nghiệp vụ

Sau refresh, request có thể cần Authorization header mới nhưng giữ logical command/operation ID. Không tự đổi `expectedRevision` sang mới nhất và gửi lại để tránh conflict; điều đó có thể ghi đè thay đổi người khác.

Nếu server trả conflict sau replay, xử lý conflict bình thường. Refresh giải quyết credential freshness, không cấp quyền bỏ qua optimistic concurrency.

### 11.7. Không tự retry security/configuration failures

TLS trust failure, wrong issuer/audience, malformed token response hoặc unsupported protocol không là các lỗi nên loop retry cùng input. Dừng đúng phạm vi, hiển thị thông tin có hành động và giữ diagnostics đã redacted.

Trong test có thể dùng test certificate/trust configuration được giới hạn ở test environment. Không ship trust-all delegate hoặc cleartext fallback để “ổn định mạng”.

### 11.8. Cancellation và durable intent

User rời màn hình có thể cancel read request. Một mutation đã được persist theo user intent có owner outbox khác; screen cancellation không tự xóa nó. Logout có policy dừng/fence theo account và không gửi lại operation A bằng credential B.

Nếu user muốn hủy nghiệp vụ, cần command/protocol hủy có nghĩa, không chỉ cancel HTTP task rồi báo chắc chắn server chưa làm. UI cần dùng wording trung thực khi outcome chưa rõ.

## 12. Mock server và fault injection cho dự án

### 12.1. Chọn hai môi trường kiểm

**Deterministic scripted layer** kiểm ordering/state machine mà không cần internet thật. **Native integration environment** kiểm SDK login, TLS, secure storage và actual transport của bản app. Hai lớp bổ sung nhau.

Backend thật dùng tài khoản test được cấp phép, không dùng user/refresh token production. Không dump token response để “đối chiếu” trong report; test harness có counters/correlation labels thay raw secrets.

### 12.2. Script scenario model

~~~yaml
scenario: parallel-expired-access
resourceRequests:
  initialCount: 5
  initialTokenLabel: AT-A-5
  response: "recoverable authentication failure"
refresh:
  expectedRequestCount: 1
  blockUntilReleasedByTest: true
  result:
    accessTokenLabel: AT-A-6
    refreshTokenLabel: RT-A-9
    newTokenGeneration: 6
replayedResources:
  expectedCount: 5
  tokenLabel: AT-A-6
  response: "valid synthetic report payload"
assertions:
  secureStoreReplaceCount: 1
  oldRefreshTokenReused: false
  finalAccountScope: "A/NORTH"
~~~

Labels được test server hiểu trong fixture, không có token thật. Counter assertions chỉ có ý nghĩa nếu harness quan sát calls ở layer thật cần kiểm; fake coordinator trả Ready không kiểm được single-flight network behavior.

### 12.3. Barrier thay sleep cho concurrency

Test tạo năm requests, chặn refresh response bằng controllable barrier, đợi các callers khác tham gia flight rồi release. Assert số calls/commits, không mong race xuất hiện bằng delay ngẫu nhiên.

Fault points cần điều khiển:

~~~text
before resource 401 delivery
after first flight published
while token endpoint is pending
after token response before secure-store commit
after secure-store commit before snapshot publish
after logout/account switch before old response arrives
before resource replay body is rebuilt
after server mutation commit before response delivery
~~~

### 12.4. Delayed 401 script

1. R1 và R2 gửi access generation 5.
2. R1 nhận 401; coordinator refresh và publish generation 6.
3. R2 mới nhận 401 cũ của generation 5.
4. R2 gọi recover với context generation 5.
5. Expected: dùng snapshot generation 6, không có refresh thứ hai.

Case này bắt implementation chỉ dùng `isRefreshing` Boolean: lúc R2 đến, flag đã false nhưng token thực đã đổi. So failed generation với current generation mới là điều cần.

### 12.5. Logout race script

~~~text
T0: epoch 41 refresh starts using RT-A-8.
T1: local logout fences epoch 41.
T2: B login commits credentials under epoch 43.
T3: old refresh returns AT-A-6/RT-A-9.
T4: guarded commit sees epoch mismatch and discards old response.
~~~

Assert secure store cuối thuộc B; không có clear/write của A sau T2; UI/repository B không nhận data A. Test cần đặt barrier cả write failure/rejection path vì old invalid_grant handler cũng có thể logout B nếu không guard.

### 12.6. Mạng thật cần ghi đúng thao tác

Tắt Wi-Fi chưa chắc offline nếu cellular vẫn bật. DNS failure khác server 503; captive portal khác không có transport. Ghi fault thực, response/transport category và device/OS/build context.

Nếu không tái hiện được OS/network condition dự kiến, ghi NOT_REPRODUCED hoặc NOT_RUN theo test plan. Không dùng unit test giả exception để khẳng định native TLS/radio behavior thật đã được kiểm.

### 12.7. Secure-store integration tests

Kiểm read/write/replace/clear trên native adapter bằng credentials test. Bao gồm locked/unavailable state khi áp dụng, write failure injection ở abstraction, restart load và backup/restore policy theo sản phẩm.

Không khẳng định test fake store atomic replace chứng minh Keychain/Android encrypted record thực có cùng semantics. Adapter implementation và persistence/readback evidence cần riêng.

### 12.8. Kiểm release-like artifact

Bản debug có trust settings/logging khác release; callback redirects/app identity cũng có thể khác. Kiểm login callback registration, API/auth origins, secure storage groups/aliases và redaction trên candidate ký đúng kênh thử.

Đây không phải yêu cầu publish production để thử. Dùng build, account và test track được phép, giữ dữ liệu synthetic và record limitation rõ.

## 13. Ma trận 48 ca API-A01–API-A48

### 13.1. Quy ước execution

Các ca là **test designs**, mặc định NOT_RUN. Mỗi record cần platform/build, scenario ID, expected/observed, server call counters, session/token generations không chứa bytes và evidence. N/A cần lý do kiến trúc; BLOCKED không được cộng PASS.

### 13.2. Login và storage: A01–A08

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A01 | Login qua SDK/flow được chọn | Transaction/callback validation đúng scope |
| API-A02 | User hủy login | Outcome cancelled, không retry ép |
| API-A03 | Callback sai/expired transaction | Không tạo session |
| API-A04 | Token exchange xong, `/me` timeout | Không nhầm credentials success với profile failure |
| API-A05 | Secure store missing | SignedOut sau bootstrap, không trước read |
| API-A06 | Secure store locked/unavailable | State riêng, không plain-storage fallback |
| API-A07 | Token pair replacement fail | Không publish durable success giả |
| API-A08 | Restart đọc credentials | Record consistency và scope đúng |

### 13.3. Refresh concurrency: A09–A16

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A09 | Một 401 hiện tại | Một refresh, replay tối đa một lần |
| API-A10 | Năm 401 cùng epoch/gen | Một shared refresh flight |
| API-A11 | 401 cũ đến sau token update | Dùng current snapshot, không refresh thừa |
| API-A12 | Một waiter cancel | Các waiters hợp lệ khác không bị mất flight |
| API-A13 | Refresh endpoint reject | Không chạy resource auth loop đệ quy |
| API-A14 | Replayed resource vẫn 401 | Dừng budget, không refresh vô hạn |
| API-A15 | Proactive refresh cùng lúc 401 | Cùng coordinator/admission policy |
| API-A16 | Swift actor await reentrancy | Flight published trước await, không duplicate |

### 13.4. Session và rotation races: A17–A24

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A17 | Logout khi refresh đang pending | Old response không resurrect session |
| API-A18 | B login trước A refresh success | Không ghi credential A lên B |
| API-A19 | B login trước A invalid_grant | Không clear/logout B |
| API-A20 | Rotation success | Complete new credential record committed |
| API-A21 | Rotation response mất | Ambiguous handling theo provider, không blind replay |
| API-A22 | Process death trước token persist | Recovery limitation/state được kiểm đúng |
| API-A23 | Current refresh rejected definitively | Reauth required, pending data giữ đúng owner |
| API-A24 | Auth server transient outage | Không tự clear credentials/data |

### 13.5. Network và replay: A25–A32

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A25 | 403 resource | Forbidden, không refresh |
| API-A26 | Validation payload | Field/domain error, không retry vô hạn |
| API-A27 | Conflict revision | Reconcile, không overwrite mù |
| API-A28 | 429 Retry-After | Bounded schedule/deadline đúng |
| API-A29 | TLS trust error | Fail connection, không trust-all fallback |
| API-A30 | 200 malformed body | InvalidResponse, không mark synced |
| API-A31 | One-shot stream body sau 401 | Không replay body rỗng/không tái tạo được |
| API-A32 | Mutation commit rồi response mất | Same operation/reconcile, không ID mới |

### 13.6. Scope, dữ liệu và privacy: A33–A40

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A33 | A response đến khi B active | Không persist/render trong scope B |
| API-A34 | Worker A sau logout/B login | Không dùng token B gửi operation A |
| API-A35 | B request FL-310 của A | Backend DENY dù client đổi account string |
| API-A36 | Refresh failure với 32 reports/7 originals | Counts/bytes/owner giữ trước ACK |
| API-A37 | Logs token/error bodies | Redaction không lộ credentials/payload |
| API-A38 | Redirect resource sang origin khác | Không forward bearer ngoài policy |
| API-A39 | ID token bị dùng làm resource token | Contract/configuration fail được phát hiện |
| API-A40 | Saved UI state có refresh token | Storage/privacy gate FAIL |

### 13.7. Native và release evidence: A41–A48

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| API-A41 | Android coroutine cancellation | Không map thành transient retry |
| API-A42 | iOS URLSession HTTP 500 không throw | Status vẫn được map, không success |
| API-A43 | Device clock thay đổi | Expiry heuristic không thay server authority |
| API-A44 | Captive portal/network hint true | Actual transport/response xử lý đúng |
| API-A45 | Native secure-store readback | Adapter thật đúng protected-storage contract |
| API-A46 | Signed test candidate login/API | Origins/redirect/storage config đúng artifact |
| API-A47 | Mandatory check BLOCKED, tổng rate cao | Decision BLOCKED, không giả PASS |
| API-A48 | E2E login → refresh → retry → logout | Evidence đủ scope, không lộ dữ liệu/credentials |

### 13.8. Mẫu record một ca

~~~yaml
caseId: API-A10
platform: "actual Android or iOS"
appBuild: "exact candidate reference"
scenario: parallel-expired-access
sessionEpoch: 41
initialTokenGeneration: 5
expected:
  resourceInitialCalls: 5
  tokenRefreshCalls: 1
  credentialStoreReplacements: 1
  resourceAuthReplays: 5
  finalTokenGeneration: 6
observed: NOT_RUN
status: NOT_RUN
evidence: []
privacy: "no token bytes or report content in evidence"
owner: "assigned API/session reviewer"
~~~

Báo cáo thật điền observed counters/state, không chỉ đổi chữ NOT_RUN thành PASS. Nếu chỉ fake layer chạy, ghi layer ấy; native/device scope vẫn cần evidence tương ứng.

## 14. Milestones và đầu ra triển khai

### 14.1. M0 — Chốt contract với backend/provider

Nộp API map, login flow, token response/error semantics, rotation policy, resource auth failure trigger, idempotency/reconciliation và retryable conditions. Phải biết endpoint nào là authorization server, endpoint nào resource API và origin nào được phép nhận bearer token.

Exit criterion: reviewer có thể xác định một request được refresh/replay hay không từ contract, không cần đoán theo tên method. Nếu backend chưa bảo đảm idempotency, ghi giới hạn thay vì viết client “exactly-once” trên giấy.

### 14.2. M1 — Session và secure-store adapter

Triển khai bootstrap state, credential record, protected storage load/replace/clear, epoch fencing và logout. Tạo fake store cho deterministic failures và native integration tests cho persistence thật.

Exit criterion: login mới/logout/account switch không bị response cũ ghi đè; missing khác locked/read failure; tokens không xuất hiện trong saved UI state hoặc diagnostic output.

### 14.3. M2 — Resource client và error taxonomy

Triển khai prepare request, auth context, origin allowlist, response decoding và typed failures. Chưa cần automatic retry rộng; trước hết mọi error phải được phân loại đúng và không làm mất pending data.

Exit criterion: 403/validation/conflict/invalid body không bị map thành token expiry hoặc network offline chung. UI có CTA đúng phạm vi, server correlation được giữ an toàn.

### 14.4. M3 — Refresh coordinator

Triển khai flight state, generation check, independent token transport, guarded credential commit và waiter cancellation semantics. Test barriers cho parallel 401, delayed 401 và logout/account switch.

Exit criterion: một flight cho cùng current generation, không refresh recursion, không resurrect/clear session mới. Chứng minh bằng counters và state/store assertions, không chỉ xem UI cuối cùng.

### 14.5. M4 — Retry và mutation safety

Thêm bounded transport retry cho operation được duyệt, backoff/jitter, Retry-After/deadline và body replay contract. Nối outbox với operation ID đúng owner; test commit-then-response-loss.

Exit criterion: cùng logical mutation không tạo side effect trùng do retry; request body không bị gửi rỗng; cancellation không tự biến thành retry; token refresh không tự thay expected revision.

### 14.6. M5 — Native/device và release candidate

Kiểm Android/iOS transport/storage, browser callback flow, network fault categories, locked-device conditions nếu áp dụng và exact signed test build. Thu evidence của các mandatory cases cùng limitations.

Exit criterion: không còn data/security/session race bắt buộc FAIL; các cases chưa có môi trường được ghi BLOCKED; release decision có owner và scope thật.

## 15. Bài tập độc lập A–J

### 15.1. Quy ước

Các phần A–J độc lập, trừ timeline bên trong từng phần. Dùng dữ liệu synthetic. Người học tự viết expected state, số calls, persistence effect và decision trước khi đọc mục 16.

Mỗi câu trả lời phải nói được **đang biết gì, chưa biết gì và lớp nào quyết định**, không chỉ nêu một status HTTP hoặc viết “retry”.

### 15.2. A — Năm requests hết access token

Đề:

~~~text
Current session epoch = 41, token generation = 5.
Five resource requests are sent with AT-A-5.
All five receive recoverable auth failures.
No logout/account change occurs.
Refresh completes successfully and durable commit succeeds.
New token generation = 6.
All requests are approved replayable reads.
~~~

Nộp số refresh calls kỳ vọng, số resource calls ban đầu/replays tối đa và vì sao mỗi callback không được tự dùng refresh token riêng. Chưa có execution evidence thì test status là gì?

### 15.3. B — 401 đến muộn

Đề:

~~~text
R1 and R2 use generation 5.
R1 receives 401 and refreshes successfully to generation 6.
The shared flight completes and activeFlight becomes empty.
R2's old 401 is delivered afterward.
~~~

Nộp hành động recovery của R2, dữ kiện cần chụp vào original request và lỗi của implementation chỉ kiểm `isRefreshing=false`.

### 15.4. C — Refresh A thành công sau B login

Timeline:

~~~text
10:00 UTC: epoch 41/A refresh starts with record version 8.
10:01 UTC: A logout invalidates epoch 41.
10:02 UTC: B login commits epoch 43/B record version 1.
10:03 UTC: A refresh response returns new A tokens.
~~~

Nộp credential record cuối, response nào bị loại, và vì sao kiểm UI account sau khi đã ghi secure store là quá muộn. Không gán token A cho B để “giữ đăng nhập”.

### 15.5. D — Refresh rejection đến muộn

Đề giống C nhưng response 10:03 là `invalid_grant` của A. Một handler gọi `clearAllCredentials()` ngay khi thấy code ấy.

Nộp bug, guard cần có và expected session B. Tại sao chỉ guard success path chưa đủ?

### 15.6. E — Response rotation mất

Đề:

~~~text
Client knows only RT-A-8.
Server accepts RT-A-8, invalidates it and issues RT-A-9.
The response never reaches client storage.
Provider recovery/grace policy has not been specified.
~~~

Nộp những điều client có thể/không thể kết luận, vì sao blind retry RT-A-8 không được tự coi an toàn và phần contract cần hỏi backend/provider. Không tự tạo RT-A-9 hoặc giả local rollback khôi phục server.

### 15.7. F — Ba loại thất bại

Ba ca độc lập:

| Ca | Quan sát |
| --- | --- |
| F1 | Resource trả 403 với stable forbidden code |
| F2 | Token endpoint không reachable vì fault offline được test xác nhận |
| F3 | Resource mutation timeout sau khi server có thể đã commit |

Nộp refresh/retry/logout/reconcile action cho từng ca và dữ liệu offline nào phải giữ. Không dùng cùng một “phiên hết hạn” banner cho cả ba nếu semantics khác.

### 15.8. G — Backoff và deadline

Policy bài tập dùng `upperBound(k)=min(8,0.5×2^k)` seconds với k=0,1,2,3. Bỏ random selection, chỉ tính bốn upper bounds. Một response 429 yêu cầu Retry-After 30 seconds, trong khi UI request còn deadline 5 seconds.

Nộp bốn giới hạn delay, cách xử lý 429 theo deadline và vì sao không nên giữ spinner chờ 30 seconds rồi gọi đó là retry trong budget 5 seconds.

### 15.9. H — Mutation ACK bị mất

Đề:

~~~text
OP-FL-310-1 updates expected revision 6.
Server commits revision 7 under OP-FL-310-1.
Client receives no response.
After access refresh, client is ready to retry.
Backend supports idempotency by operation ID and operation-status query.
~~~

Nộp ID/payload cần giữ, cách query/retry có nghĩa và thời điểm được mark local operation acknowledged. Vì sao refresh thành công không đủ để xóa original?

### 15.10. I — Tỷ lệ test và gate

Kế hoạch có 48 checks: 41 PASS, 2 FAIL, 3 BLOCKED, 1 NOT_RUN và 1 N/A có lý do. Một FAIL là A refresh ghi đè B credentials, thuộc mandatory security/session gate.

Nộp số checks có kết quả PASS/FAIL, số chưa đủ evidence, tỷ lệ PASS trong checks đã có kết quả và quyết định. Không đổi denominator để che mandatory FAIL.

### 15.11. J — Offline data sau reauthentication

Trước refresh rejection, app có 32 reports và 7 originals pending thuộc A. Sau handler, report count vẫn 32 nhưng chỉ 6 originals đọc được; một row metadata còn path nhưng file đã bị xóa. B sau đó đăng nhập.

Nộp gate dữ liệu, tỷ lệ originals còn dùng được, điều B được phép thấy/gửi và cách xử lý pending operation A. Không xem metadata row là bản sao của original bytes.

### 15.12. Hồ sơ người học nộp

1. API/provider contract và login/refresh assumptions.
2. Session state machine cùng epoch/token generation rules.
3. Secure-store persistence/readback contract và native adapter evidence.
4. Single-flight algorithm/implementation với guarded success và rejection paths.
5. Error taxonomy, retry budgets, body replay/idempotency policy.
6. Scripted scenarios và API-A01–A48 statuses.
7. Android/iOS native integration scope và limitations.
8. Bài A–J đã giải, phép tính có đơn vị và decision.
9. Data/privacy invariants, runbook và owner bàn giao.

Không nộp raw credentials, database người dùng hoặc ảnh thật. Evidence dùng fixtures/counters/correlation labels đủ để reviewer xác định behavior.

## 16. Tự đối chiếu bài tập

### 16.1. Đáp án A — một refresh flight

Kỳ vọng **1 refresh call**, 5 resource calls ban đầu và tối đa 5 auth replays, tổng tối đa 10 resource calls trong setup đã cho. Các callers cùng chờ snapshot generation 6 sau durable commit, không refresh riêng từng 401.

Nếu chưa chạy, status **NOT_RUN**. Con số expected không là evidence. Test cần đếm token endpoint calls, store replacements và token generation dùng cho replays.

### 16.2. Đáp án B — dùng generation mới

R2 đưa context generation 5 vào coordinator; current generation 6 trong cùng epoch nên dùng snapshot mới, không mở refresh flight khác. Vì vậy request phải giữ epoch/token generation nó đã dùng khi gửi.

Boolean `isRefreshing` lúc R2 đến đã false nhưng không trả lời token đã được thay hay chưa. Generation comparison giải quyết delayed 401 mà flag trạng thái flight không đủ.

### 16.3. Đáp án C — B giữ credential record

Credential record cuối vẫn thuộc **epoch 43/B**. A response bị loại vì captured epoch/record version không còn phù hợp current session; không được commit vào secure store rồi mới bỏ UI callback.

Guard trước write là bắt buộc. Sau khi overwrite B bằng A, việc UI vẫn hiển thị B chỉ làm trạng thái mâu thuẫn và có thể khiến request sau dùng A token dưới B screen.

### 16.4. Đáp án D — rejection cũng cần scope guard

Handler clear-all có thể logout B vì lỗi của refresh A đã cũ. Rejection path chỉ được invalidate current credentials nếu epoch/session identity và expected credential record còn khớp flight ấy.

B phải giữ phiên của mình. Guard success path không bảo vệ một cleanup/revoke/error handler xóa session mới; tất cả side effects auth state cần cùng ownership check.

### 16.5. Đáp án E — không có local phép màu

Client biết response chưa được persist nhưng không biết credential mới. Server đã invalidated RT-A-8 theo dữ kiện; client không thể tự tái tạo RT-A-9 hoặc rollback server bằng cách giữ record cũ.

Recovery cần provider semantics: grace/replay-safe retry, sender constraint/transaction recovery hoặc authorization lại. Khi chưa có contract, ghi **ambiguous outcome/reauth recovery gap**, không triển khai blind refresh POST retry rồi hứa an toàn.

### 16.6. Đáp án F — ba lớp hành động

| Ca | Kết luận |
| --- | --- |
| F1 | Forbidden; không refresh để vượt quyền, không tự logout mọi session |
| F2 | Temporary unavailable theo fault được biết; giữ current scope/pending data và bounded recovery |
| F3 | OutcomeUnknown; reconcile/query hoặc retry cùng idempotency contract, không operation ID mới |

Cả ba đều không tự cho phép xóa reports/originals pending. UI cần CTA phù hợp: quyền truy cập, kết nối lại hoặc xác minh trạng thái operation.

### 16.7. Đáp án G — 0,5; 1; 2; 4 giây

Bốn upper bounds là **0,5 s, 1 s, 2 s và 4 s**. Jitter trong implementation thật chọn trong khoảng tương ứng theo policy, không bắt buộc luôn đợi đúng upper bound.

Retry-After 30 s vượt deadline UI 5 s; trả state rate-limited/next attempt theo sản phẩm hoặc schedule ngoài request hiện tại nếu có policy. Không giữ request 30 s rồi báo đáp ứng deadline 5 s.

### 16.8. Đáp án H — giữ logical operation

Giữ `OP-FL-310-1` và semantic payload/revision đã gửi. Query operation status hoặc retry cùng ID theo backend idempotency contract; nếu đã commit, server trả canonical result tương ứng thay side effect mới.

Chỉ mark ACK khi client nhận, validate và persist canonical result theo protocol. Refresh chỉ thay credentials để giao tiếp; nó không chứng minh mutation đã thành công hoặc cho phép cleanup originals trước điều kiện retention/ACK.

### 16.9. Đáp án I — điểm cao vẫn NO-GO

Có **43 checks có PASS/FAIL**: 41 PASS và 2 FAIL. Có **4 checks chưa đủ evidence**: 3 BLOCKED và 1 NOT_RUN. N/A không là PASS. Tỷ lệ trong checks có kết quả là `41/43≈95,35%`.

A overwrite B credentials là mandatory FAIL nên **NO-GO**, bất kể tỷ lệ. Những checks còn thiếu vẫn cần xử lý theo scope, không được ghi xanh để tăng coverage.

### 16.10. Đáp án J — một original mất là data failure

Chỉ `6/7≈85,71%` originals còn dùng được, có **1 original mất khả năng đọc**. Gate dữ liệu **FAIL/NO-GO** theo fixture. Metadata path còn không thay bytes.

B không được nhìn/gửi pending data của A hoặc dùng B token cho `OP-FL-310-1`. Giữ operation owner A, dừng/fence theo session policy và cung cấp reauthentication/recovery phù hợp. Không gỡ app hoặc clear-all để che dữ liệu đã mất.

## 17. Runbook chẩn đoán và vận hành

### 17.1. Dữ kiện cần giữ khi điều tra

~~~text
app/platform/build and networking/auth SDK versions
API/auth environment and allowlisted origin references
scenario/request correlation ID, no token bytes
session epoch and token generation used by request
refresh flight identity and credential record version references
resource attempt/auth replay/transport attempt counters
observed HTTP or transport category and stage
secure-store commit/readback outcome
operation ID and account-scope test labels
expected/observed plus pending-data invariants
~~~

Không cần raw token để biết generation 5 đã được thay bởi 6. Token dumps, request bodies và screenshots chứa credentials không phải evidence chấp nhận được cho lab report.

### 17.2. Refresh storm

Kiểm số coordinator instances, mỗi caller có tạo refresh riêng không, flight có được publish trước await không, delayed 401 có so generation không và proactive timer có đi cùng coordinator không. Kiểm token transport có bị resource auth recovery bao lại không.

Fix bằng single owner/flight/guarded commit, rồi chạy barrier scenarios. Không giảm log hoặc tăng auth-server rate limit để gọi storm đã xử lý.

### 17.3. Login loop hoặc logout khi mạng chập chờn

Phân biệt definitive rejection với timeout/offline/503. Kiểm handler có clear credentials cho mọi exception không; `/me` failure có bị hiểu là token exchange fail không; callback transaction có bị consume nhiều lần không.

Giữ temporary unavailable khác reauth required. Nếu provider rotation outcome ambiguous, dùng recovery policy đã xác nhận; không xoay vòng login browser tự động để tạo cảm giác client luôn đang cố.

### 17.4. Refresh xong nhưng vẫn 401

Kiểm resource request có gắn access token mới không, token audience/scope/origin đúng không, server đã revoke/session policy khác không và replay count có dừng đúng không. Kiểm ID token/refresh token có bị dùng nhầm vị trí không.

Sau một auth replay thất bại, dừng theo lab budget và ghi category. Không gọi refresh lần thứ ba chỉ vì “có thể token endpoint cấp nhầm”; điều tra contract/provider evidence.

### 17.5. B bị logout hoặc thấy dữ liệu A

Truy epoch context của success và failure paths, credential-store writes/clears và callback persistence point. Kiểm old invalid_grant handler, revoke completion hoặc profile response có side effect lên current global session không.

Đây là session/data boundary failure cần chặn release. Sửa UI hide không đủ nếu store hoặc repository đã bị mutate sai. Thêm A→B success/rejection/transport-failure race regressions.

### 17.6. Duplicate mutation sau retry

So operation ID/payload across attempts, auth replay và worker restarts. Kiểm timeout handler có tạo UUID mới không, backend idempotency record có authorize owner không và status query có được dùng đúng contract không.

Nếu backend chưa có semantics cần thiết, ghi giới hạn thay vì hứa client có exactly-once. Không xóa outbox để hết retry khi chưa biết server outcome.

### 17.7. Native-only failures

Android/iOS có thể khác error types, secure-store availability hoặc redirect configuration. So cùng scenario semantics rồi kiểm platform adapter, build environment và OS state. Một iOS URLSession 500 không throw là HTTP result cần map, không là transport success nghiệp vụ.

Không sửa shared retry policy để che platform mapping sai. Khi secure-store fail, giữ cause/category an toàn và không fallback plaintext. Khi TLS fail, sửa trust/environment đúng lớp.

## 18. Nghiệm thu, rubric và nguồn đối chiếu

### 18.1. Mười sáu gate của dự án

| Gate | Điều phải đạt khi áp dụng | Evidence |
| --- | --- | --- |
| AUTH-01 | Login flow/callback đúng provider | SDK/native integration |
| AUTH-02 | Public-client config và origin đúng | Configuration review |
| AUTH-03 | Tokens ở protected storage đúng contract | Native adapter/readback |
| AUTH-04 | Complete credential replacement nhất quán | Failure/restart tests |
| AUTH-05 | Single-flight refresh | Parallel counters/barriers |
| AUTH-06 | Delayed 401 không refresh thừa | Generation scenario |
| AUTH-07 | Success/rejection không vượt epoch | Logout/A→B races |
| AUTH-08 | Rotation ambiguity có policy | Provider contract và fault tests |
| AUTH-09 | Auth replay có giới hạn | Attempt/body assertions |
| AUTH-10 | HTTP/transport/cancel mapping đúng | Error taxonomy tests |
| AUTH-11 | Retry/backoff/deadline có giới hạn | Virtual-time/schedule tests |
| AUTH-12 | Mutation idempotency/reconcile đúng | Commit-response-loss test |
| AUTH-13 | Backend authorization/isolation | A/B negative resource tests |
| AUTH-14 | Pending data/originals giữ đúng owner | 32/7 fixture assertions |
| AUTH-15 | Logs/artifacts không lộ credentials | Redaction/artifact review |
| AUTH-16 | Android/iOS candidate có scope/evidence | Release dossier và owner |

Mandatory FAIL dẫn NO-GO; mandatory thiếu evidence dẫn BLOCKED. Không đổi status thành N/A vì chưa có device/backend quyền test. Một prototype chưa dùng native storage không đáp ứng AUTH-03 cho sản phẩm thật.

### 18.2. Rubric học tập

| Tiêu chí | Trọng số | Đầu ra |
| --- | ---: | --- |
| API/provider/session contract | 20% | Assumptions, states, scope và errors |
| Refresh/persistence concurrency | 30% | Flight/epoch/generation và guarded commit |
| Network/replay/mutation safety | 20% | Retry budgets, body và idempotency |
| Android/iOS implementation | 15% | Native transport/storage/callback evidence |
| Testing/observability/handover | 15% | Scenarios, reports, runbook và owner |

Điểm số không bù auth/data boundary fail, token leak, mất original hoặc duplicate mutation nghiêm trọng. Dossier phải nói rõ tests đã chạy và phần còn NOT_RUN/BLOCKED.

### 18.3. Checklist bàn giao

- [ ] API/auth origins, redirect và provider flow được xác nhận.
- [ ] Token storage/readback không dùng UI state/plaintext fallback.
- [ ] Epoch, token generation, flight identity và store version có ý nghĩa riêng.
- [ ] Flight được publish trước network await; commit kiểm lại scope.
- [ ] Success, rejection và cleanup đều không mutate session mới.
- [ ] Token transport không gọi lại resource auth recovery.
- [ ] Một caller cancellation không phá flight của callers khác ngoài policy.
- [ ] Rotation timeout/process-death ambiguity có recovery contract trung thực.
- [ ] 403/validation/conflict/TLS/cancel không bị refresh/retry tùy tiện.
- [ ] Resource auth replay và transport retries có budgets riêng.
- [ ] Mutation retry giữ operation ID/payload và reconcile khi outcome unknown.
- [ ] Backend vẫn kiểm owner/tenant; token freshness không cấp thêm quyền.
- [ ] 32 reports/7 originals pending còn trước ACK và không sang B.
- [ ] Android/iOS native adapter và signed test build có evidence theo scope.
- [ ] Logs, fixtures và reports không chứa credentials/user data thật.
- [ ] Release decision, open findings và maintainer được ghi rõ.

### 18.4. Mẫu dossier ngắn

~~~yaml
project: FieldLog-API-Session
candidate: "exact Android/iOS build references"
providerAndApiContract: "approved references"
loginFlow: "actual SDK and transaction configuration"
credentialStore: "platform adapter and replacement semantics"
refreshCoordinator: "epoch/generation/flight implementation reference"
retryPolicy: "auth replay, transport and durable-operation budgets"
testPlan: "API-A01..API-A48 statuses with evidence"
serverScenarios: "script revisions and observed counters"
nativeScope: "devices/OS/storage/redirect/network cases"
dataInvariant: "32 reports / 7 originals / original owner before ACK"
privacyCheck: "redaction and protected artifact references"
openFindings: "owner and remediation"
decision: "GO / NO_GO / BLOCKED within stated scope"
approval: "actual authorized workflow reference or NOT_APPROVED"
~~~

Không ghi một hash/provider approval giả để hoàn thiện biểu mẫu. Dossier local hoàn chỉnh về mặt học tập vẫn có thể giữ device tests NOT_RUN; đó là trạng thái cần tiếp tục làm khi có môi trường.

### 18.5. Tài liệu chính thức để đối chiếu

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, native public clients và PKCE.
- [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo vệ OAuth và refresh credentials.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách dùng bearer và resource authentication errors.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status/method/retry-related semantics cần đối chiếu.
- [Android Keystore system](https://developer.android.com/privacy-and-security/keystore): bảo vệ cryptographic keys trên Android.
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services): protected credential storage trên Apple platforms.
- [Apple URLSession](https://developer.apple.com/documentation/foundation/urlsession): native URL loading và task APIs.

Provider/SDK/version thực quyết định signatures, token policies và recovery options. Dự án phải đọc tài liệu của chính provider, pin dependencies và kiểm những assumptions quan trọng bằng sandbox được phép. Những endpoint/limits của FieldLog là fixture riêng, không là chuẩn chung mọi API.

### 18.6. Kết thúc dự án

Một API client đáng tin giữ cùng một session contract từ login, token storage, resource request, refresh và retry tới persistence. Nó nhận ra response cũ, phân biệt tạm mất kết nối với credentials bị từ chối và không dùng refresh để vượt authorization. Với mutation, nó giữ operation identity và thừa nhận khi server outcome chưa rõ.

Bằng chứng quan trọng nằm ở các lần gián đoạn: nhiều 401 cùng lúc, rotation response mất, logout trong khi refresh, B login trước A callback, hoặc server commit trước timeout. Khi các tình huống ấy được kiểm trên đúng Android/iOS scope, dữ liệu pending được giữ và limitations được ghi trung thực, dự án mới có cơ sở tiến tới quyết định phát hành.
