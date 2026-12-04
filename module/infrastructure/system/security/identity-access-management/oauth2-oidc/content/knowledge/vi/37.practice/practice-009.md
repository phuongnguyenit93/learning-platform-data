# Luân chuyển refresh token và xử lý yêu cầu đồng thời

Trong ứng dụng OAuth 2.0/OpenID Connect (OIDC), nhiều request có thể cùng phát hiện access token sắp hết hạn và cùng yêu cầu refresh. Nếu các request dùng chung một refresh token, chúng có thể gửi cùng credential đến token endpoint gần như đồng thời. Với cơ chế refresh token rotation, authorization server có thể cấp refresh token mới và vô hiệu hóa token cũ. Request đến sau có thể sử dụng token cũ đã bị tiêu thụ, gây lỗi invalid_grant, phát hiện reuse hoặc thu hồi cả token family tùy chính sách của provider.

Bài thực hành này xây dựng và kiểm chứng một quy trình refresh an toàn: chỉ một thao tác refresh được thực hiện cho mỗi grant/session tại một thời điểm; token mới được lưu nguyên tử trước khi các request khác sử dụng; response cũ không thể ghi đè trạng thái mới; và timeout không khiến client mù quáng gửi lại refresh token có thể đã bị tiêu thụ.

Bài thuộc module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC. Người học thực hành vòng đời access token/refresh token, rotation, đồng bộ yêu cầu đồng thời, xử lý lỗi và thu hồi trong ứng dụng web hoặc service. Kiến thức áp dụng đa nền tảng, không phụ thuộc Java, Spring hoặc Spring Security.

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Mô tả trạng thái của access token, refresh token và grant.
2. Tái hiện race condition khi hai request cùng refresh một token.
3. Triển khai single-flight hoặc khóa theo grant/session để tuần tự hóa refresh.
4. Lưu refresh token mới và version theo thao tác nguyên tử.
5. Ngăn response cũ ghi đè token mới hoặc khôi phục session đã logout.
6. Xử lý timeout sau khi token endpoint có thể đã tiêu thụ refresh token.
7. Phân biệt lỗi token hết hạn với lỗi thiếu scope và lỗi grant bị thu hồi.
8. Kiểm thử rotation, reuse detection, retry, logout và nhiều instance backend.

## Bối cảnh và yêu cầu

Một ứng dụng quản lý đơn hàng dùng Authorization Code Flow để đăng nhập người dùng. Backend giữ refresh token trong kho lưu trữ được bảo vệ và dùng access token để gọi Orders API. Authorization server của môi trường thực hành hỗ trợ refresh token rotation: mỗi lần refresh thành công sẽ cấp refresh token mới và vô hiệu hóa refresh token trước đó. Provider có thể phát hiện việc dùng lại token cũ và xử lý theo chính sách riêng.

Giả sử trạng thái ban đầu của một grant:

~~~text
grant_id: grant-demo-42
subject: user-demo-17
client_id: orders-portal-test
audience: orders-api-test
access_token: AT-1
access_token_expires_at: 12:00:00 UTC
refresh_token: RT-1
token_version: 7
status: ACTIVE
~~~

Các giá trị AT-1 và RT-1 chỉ là nhãn giả lập, không phải token thật. Trong hệ thống thực, không đưa token vào log hoặc báo cáo.

Khi access token hết hạn, hai request R-A và R-B đến gần như cùng lúc. Cả hai đọc thấy access token hết hạn và cùng muốn dùng RT-1. Nếu không đồng bộ, một request có thể nhận AT-2/RT-2, request còn lại tiếp tục gửi RT-1.

### Phạm vi lab

- Một client test và một grant test.
- Một token endpoint sandbox hoặc authorization server giả lập có hành vi rotation xác định.
- Một Orders API test kiểm tra access token.
- Một token store có thể thực hiện cập nhật nguyên tử.
- Hai hoặc nhiều request worker có thể chạy đồng thời.
- Một cơ chế điều khiển thứ tự request/response để tái hiện race.

Không dùng tài khoản, client secret, refresh token hoặc dữ liệu production. Không chạy thử reuse detection trên grant thật.

## Kiến trúc mục tiêu

~~~mermaid
sequenceDiagram
    participant A as Request R-A
    participant B as Request R-B
    participant M as Refresh coordinator
    participant S as Token store
    participant AS as Authorization server
    A->>S: Đọc token/version
    B->>S: Đọc token/version
    A->>M: Cần refresh grant G
    B->>M: Cần refresh grant G
    M->>M: Chỉ một refresh đang chạy cho G
    M->>S: Đọc lại trạng thái hiện tại
    M->>AS: Gửi RT-1
    AS-->>M: AT-2, RT-2
    M->>S: CAS version 7 -> 8, lưu AT-2/RT-2
    S-->>M: Commit thành công
    M-->>A: Trả token state version 8
    M-->>B: Trả cùng token state version 8
~~~

Điểm quan trọng là coordinator phải được chia sẻ trong phạm vi mọi request có thể dùng chung refresh token. Nếu backend có nhiều instance, khóa trong bộ nhớ của một instance không đủ; các instance khác vẫn có thể refresh cùng grant.

## Phần 1 — Xác định state machine cho token

Trước khi triển khai, định nghĩa trạng thái của token store. Một mô hình đơn giản:

| Trạng thái | Ý nghĩa | Hành vi với request cần token |
|---|---|---|
| ACTIVE | Token state hiện tại có thể dùng; access token có thể còn hạn hoặc sắp hết hạn | Dùng access token nếu còn đủ thời gian; nếu cần thì bắt đầu refresh |
| REFRESHING | Một request đang thực hiện refresh cho grant | Chờ kết quả hoặc dùng access token cũ nếu vẫn hợp lệ theo policy |
| REAUTH_REQUIRED | Grant bị thu hồi, refresh token không còn hợp lệ hoặc trạng thái không thể phục hồi an toàn | Không thử lại refresh token cũ; yêu cầu xác thực/ủy quyền lại |
| REVOKED | Session/grant đã bị thu hồi rõ ràng | Từ chối request cần credential của grant |

Một record token store nên có ít nhất:

~~~text
grant_id
subject_reference
client_id
audience/resource
encrypted_access_token
access_token_expires_at
encrypted_refresh_token
token_version
status
updated_at
~~~

subject_reference là định danh nội bộ hoặc giá trị giả danh có kiểm soát. Token cần được mã hóa khi lưu, và quyền truy cập token store phải giới hạn cho workload cần dùng. Không log record đầy đủ.

### Bài tập

- Vẽ state machine cho ACTIVE, REFRESHING, REAUTH_REQUIRED và REVOKED.
- Xác định chuyển trạng thái nào cần transaction nguyên tử.
- Quy định request đang chờ sẽ nhận kết quả gì khi refresh thành công, bị thu hồi hoặc timeout.
- Xác định cách ngăn một response refresh cũ ghi đè token state mới.

**Tiêu chí đạt:** mọi trạng thái đều có hành vi xác định; không có nhánh tự động quay lại ACTIVE bằng refresh token cũ khi kết quả của lần refresh trước chưa rõ.

## Phần 2 — Tái hiện race condition khi không có đồng bộ

Tạo một test harness có thể giữ response của token endpoint để điều khiển thứ tự. Không cần dùng framework cụ thể; có thể dùng mock server, fake token endpoint hoặc sandbox được kiểm soát.

### Kịch bản A: hai request cùng dùng một refresh token

1. Khởi tạo grant G với access token hết hạn và refresh token RT-1.
2. Cho R-A và R-B cùng đọc token state version 7.
3. Dùng barrier để cả hai cùng đi đến bước refresh trước khi có response.
4. Cho cả hai gửi RT-1 đến token endpoint.
5. Cấu hình token endpoint trả thành công cho request đầu tiên với AT-2/RT-2 và từ chối lần dùng lại RT-1.
6. Ghi nhận kết quả của hai request và trạng thái grant.

### Kết quả cần quan sát

| Quan sát | Kết quả mong đợi khi chưa có đồng bộ |
|---|---|
| Số lần token endpoint nhận RT-1 | Có thể là 2 |
| Một request refresh | Có thể thành công |
| Request refresh còn lại | Có thể nhận invalid_grant hoặc kết quả theo policy provider |
| Token store | Có nguy cơ response đến muộn ghi đè trạng thái mới |
| Grant/token family | Có thể bị thu hồi nếu provider phát hiện reuse |

Hành vi chính xác phụ thuộc authorization server. Không giả định mọi provider đều thu hồi token family khi phát hiện reuse; ghi nhận hành vi thực tế trong sandbox và cấu hình đang dùng.

### Bài tập

- Chạy kịch bản nhiều lần với response delay khác nhau.
- Đảo thứ tự response.
- Thêm trường hợp R-A nhận response thành công nhưng bị crash trước khi lưu RT-2.
- Ghi số lần gọi token endpoint, version token store và trạng thái grant.

**Tiêu chí đạt:** có thể tái hiện ít nhất một lịch thực thi mà hai request gửi cùng RT-1 hoặc response cũ làm sai token store. Lưu lại event order bằng request ID giả lập, không ghi token thật.

## Phần 3 — Triển khai single-flight theo grant

Single-flight đảm bảo nhiều request cần cùng một kết quả refresh sẽ cùng chờ một thao tác đang chạy, thay vì tự gọi token endpoint.

Khóa phải gắn với grant/session/token family, không khóa toàn bộ ứng dụng. Các grant khác nhau có thể refresh độc lập.

Pseudocode:

~~~text
get_valid_access_token(grant_id):
    state = token_store.read(grant_id)

    if state.status != ACTIVE:
        reject_or_require_reauthentication()

    if access_token_has_sufficient_lifetime(state):
        return state.access_token

    return single_flight.run(key=grant_id, task=refresh_once)

refresh_once(grant_id):
    state = token_store.read(grant_id)  # đọc lại sau khi lấy khóa

    if state.status != ACTIVE:
        reject_or_require_reauthentication()

    if access_token_has_sufficient_lifetime(state):
        return state.access_token

    response = token_endpoint.refresh(state.refresh_token)
    persist_rotated_tokens_atomically(state.version, response)
    return token_store.read(grant_id).access_token
~~~

Đây là pseudocode mô tả hành vi, không phải API của một thư viện cụ thể. single_flight cần bảo đảm mọi caller cùng khóa nhận cùng kết quả hoặc cùng lỗi của tác vụ refresh đang chạy.

### Vì sao phải đọc lại token sau khi lấy khóa?

Request có thể đã đọc state cũ trước khi chờ khóa. Trong thời gian chờ, request khác có thể refresh thành công và cập nhật token. Nếu request đang chờ không đọc lại, nó vẫn gửi refresh token cũ.

Vì vậy, sau khi lấy khóa:

1. Đọc lại token store.
2. Kiểm tra status và version.
3. Nếu access token đã được làm mới đủ hạn, trả token mới và không gọi token endpoint.
4. Chỉ refresh nếu state hiện tại vẫn cần refresh.

### Bài tập

- Thêm single-flight theo grant_id.
- Cho 20 request đồng thời yêu cầu access token.
- Xác minh chỉ có một request refresh được gửi đến token endpoint.
- Xác minh các request còn lại nhận cùng token state mới hoặc lỗi thống nhất.
- Chạy song song hai grant khác nhau và xác minh chúng không bị khóa lẫn nhau.

**Tiêu chí đạt:** với một grant, một đợt đồng thời chỉ phát sinh tối đa một thao tác refresh; grant khác vẫn có thể refresh độc lập.

## Phần 4 — Lưu token mới nguyên tử và chống stale response

Sau khi token endpoint trả token mới, client phải lưu access token, refresh token mới (nếu response có cấp), thời hạn và version theo một thao tác nhất quán. Không cập nhật access token trước rồi để refresh token cũ tồn tại trong một khoảng thời gian có thể bị request khác sử dụng.

Với refresh token rotation, nếu authorization server cấp refresh token mới thì client phải thay thế token cũ theo quy tắc của giao thức/provider. Không được tiếp tục dùng refresh token cũ sau khi đã nhận token thay thế.

### Cập nhật có compare-and-swap

Ví dụ token store có token_version = 7. Khi refresh response đến, thực hiện cập nhật có điều kiện:

~~~sql
UPDATE token_grants
SET access_token = :new_access_token,
    refresh_token = :new_refresh_token,
    access_token_expires_at = :new_expiry,
    token_version = 8,
    status = 'ACTIVE'
WHERE grant_id = :grant_id
  AND token_version = 7
  AND status = 'ACTIVE';
~~~

Đây là SQL minh họa. Trong hệ thống thật, token phải được mã hóa phù hợp và transaction phải bảo đảm cập nhật các trường liên quan cùng nhau. Nếu số hàng cập nhật bằng 0, state đã thay đổi hoặc grant không còn active; không ghi đè bằng response cũ.

### Fencing/version cho khóa phân tán

Nếu dùng distributed lock với lease, một worker có thể bị pause lâu hơn lease. Worker khác lấy lock mới và hoàn tất refresh; worker cũ tỉnh lại rồi ghi response cũ. Chỉ dựa vào lock không đủ.

Dùng token version hoặc fencing number:

- Mỗi lần bắt đầu thao tác có một version/fencing value.
- Chỉ cho phép commit nếu version vẫn là version dự kiến.
- Response từ worker cũ bị từ chối khi version đã tăng.
- Không cho trạng thái REVOKED hoặc REAUTH_REQUIRED bị đổi ngược thành ACTIVE bởi response cũ.

### Bài tập

- Cố tình trì hoãn response của request refresh đầu tiên.
- Cho một request khác hoàn tất refresh và cập nhật version.
- Trả response cũ sau cùng.
- Xác minh compare-and-swap/fencing từ chối response cũ.
- Kiểm thử logout/revocation trong lúc refresh đang chạy.

**Tiêu chí đạt:** token version chỉ tăng theo thứ tự hợp lệ; response cũ không thể ghi đè token mới hoặc làm sống lại grant đã bị thu hồi.

## Phần 5 — Xử lý timeout và kết quả không chắc chắn

Một tình huống khó là client gửi refresh token RT-1 nhưng timeout trước khi nhận response. Có hai khả năng:

1. Request chưa đến authorization server; RT-1 có thể chưa bị tiêu thụ.
2. Authorization server đã xử lý RT-1, cấp RT-2 và vô hiệu hóa RT-1 nhưng response bị mất trên đường về.

Client không thể phân biệt hai khả năng chỉ từ timeout. Gửi lại RT-1 một cách mù quáng có thể bị xem là reuse.

### Quy tắc xử lý

- Không retry vô hạn refresh token cũ sau timeout.
- Đặt trạng thái grant vào nhánh kết quả chưa rõ hoặc trạng thái tương đương trong thiết kế.
- Kiểm tra xem provider có cơ chế grace period, idempotency hoặc recovery được tài liệu hóa không.
- Chỉ dùng cơ chế retry/recovery nếu provider hỗ trợ rõ ràng và đã kiểm thử.
- Nếu không thể xác định token state an toàn, yêu cầu xác thực/ủy quyền lại thay vì đoán.
- Ghi request ID, thời gian, endpoint alias và kết quả timeout; không ghi refresh token.

Một số provider có khoảng thời gian dung sai hoặc cơ chế phát hiện reuse riêng. Không tự giả định rằng token cũ được phép dùng lại trong một khoảng thời gian chung cho mọi authorization server.

### Bài tập

1. Cho token endpoint nhận RT-1 và cập nhật nội bộ thành RT-2.
2. Làm mất response trước khi client nhận được.
3. Cho client timeout.
4. Kiểm tra hành vi của client khi request tiếp theo cần refresh.
5. Đối chiếu với chính sách rotation/reuse của provider sandbox.
6. Xác minh client không tự gửi lại RT-1 liên tục.

**Tiêu chí đạt:** trạng thái không chắc chắn được xử lý có chủ đích; không có retry storm và không dùng refresh token cũ vô hạn.

## Phần 6 — Phân biệt lỗi và quyết định có refresh hay không

Không phải mọi lỗi API đều cần refresh token:

| Tình huống | Phản ứng phù hợp |
|---|---|
| Access token sắp hết hạn theo exp | Refresh có kiểm soát nếu grant còn active |
| API trả 401 với invalid_token do token hết hạn | Có thể refresh một lần rồi retry request theo policy |
| API trả 403 insufficient_scope | Không refresh để tìm cách tăng quyền; yêu cầu quyền phù hợp hoặc từ chối chức năng |
| Token có audience sai | Không refresh mù quáng; sửa resource/audience request theo cấu hình |
| Issuer/chữ ký không hợp lệ | Từ chối token và điều tra trust configuration |
| Refresh token bị revoke/invalid_grant | Chuyển REAUTH_REQUIRED hoặc REVOKED theo kết quả |
| Client authentication sai | Xử lý credential/client registration; không retry cùng request vô hạn |
| API trả 429 hoặc 5xx | Áp dụng retry/backoff cho API theo idempotency; không mặc định refresh |

Nếu refresh thành công sau 401, chỉ retry API request một lần hoặc theo giới hạn đã định. Với request ghi dữ liệu/thanh toán, cần idempotency key và quy tắc xử lý kết quả không chắc chắn để tránh thực hiện hành động hai lần.

### Bài tập

- Tạo test 401 invalid_token, 403 insufficient_scope, 401 audience mismatch và 5xx.
- Xác minh chỉ lỗi phù hợp mới kích hoạt refresh.
- Xác minh 403 không gây refresh loop.
- Với request ghi, kiểm thử idempotency khi retry sau refresh.

**Tiêu chí đạt:** số lần refresh có giới hạn; lỗi authorization không bị xử lý nhầm thành lỗi hết hạn token.

## Phần 7 — Mở rộng từ một instance sang nhiều instance

Single-flight trong bộ nhớ chỉ bảo vệ request đến cùng một process. Khi backend có nhiều instance, R-A có thể đến instance 1 và R-B đến instance 2; cả hai có khóa local riêng và vẫn refresh đồng thời.

Các lựa chọn:

- **BFF/session affinity:** giữ token ở một backend/session owner khi kiến trúc cho phép; vẫn cần xử lý failover.
- **Distributed lock:** khóa theo grant/session trong hệ thống đồng bộ dùng chung.
- **Database row lock hoặc transaction:** tuần tự hóa thao tác trên bản ghi token.
- **Compare-and-swap/version:** chỉ commit nếu token version vẫn đúng.
- **Dedicated token broker:** một thành phần chịu trách nhiệm refresh và cấp token state cho các service.

Distributed lock cần timeout, lease, fencing/version và xử lý node crash. Không giữ lock vô hạn nếu token endpoint treo. Không coi cache local là nguồn sự thật cho refresh token hiện tại.

### Bài tập

- Chạy hai worker/process độc lập cùng yêu cầu token cho một grant.
- Xác minh khóa được chia sẻ hoặc transaction DB ngăn hai refresh đồng thời.
- Dừng worker đang giữ lock để kiểm tra lease recovery.
- Làm worker cũ hoạt động trở lại sau khi lease hết hạn và xác minh fencing ngăn commit stale.
- Chạy nhiều grant song song để kiểm tra khóa không gây nghẽn toàn hệ thống.

**Tiêu chí đạt:** concurrency được kiểm soát trên toàn bộ backend cluster, không chỉ trong một instance.

## Phần 8 — Kiểm thử logout, revoke và account switch trong lúc refresh

Một refresh response có thể về sau khi người dùng logout, đổi tài khoản hoặc grant bị thu hồi. Nếu response đó được lưu mà không kiểm tra trạng thái hiện tại, token mới có thể làm sống lại phiên cũ.

Mỗi token store cần có trạng thái và version. Khi logout/revoke:

1. Đánh dấu grant/session REVOKED hoặc trạng thái tương ứng một cách nguyên tử.
2. Tăng version hoặc fencing value để vô hiệu hóa thao tác cũ đang chạy.
3. Xóa hoặc vô hiệu hóa token state theo policy.
4. Gửi revocation request đến authorization server nếu cần và provider hỗ trợ.
5. Resource server phải kiểm tra trạng thái hoặc giới hạn hiệu lực bằng TTL phù hợp.
6. Response refresh đến muộn phải bị từ chối khi commit vì grant không còn active/version đã thay đổi.

Khi account switch, token cache và grant của principal cũ không được dùng cho principal mới. Không tái sử dụng refresh token chỉ vì cùng browser session hoặc cùng client ID.

### Bài tập

- Bắt đầu refresh và giữ response lại.
- Thực hiện logout/revoke trước khi response về.
- Trả response refresh sau cùng.
- Xác minh token store vẫn ở trạng thái revoked và không lưu token mới.
- Lặp lại với account switch P1 sang P2.

**Tiêu chí đạt:** logout/revoke/account switch thắng mọi response cũ; không có đường phục hồi session từ callback hoặc refresh response đến muộn.

## Bộ kiểm thử nghiệm thu

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| RT-01 | Một request refresh khi access token hết hạn | Nhận token mới, version tăng một lần |
| RT-02 | 20 request cùng cần refresh một grant | Chỉ một refresh request được gửi |
| RT-03 | Hai grant refresh đồng thời | Hai grant xử lý độc lập |
| RT-04 | Request chờ single-flight sau khi token đã mới | Đọc lại state và dùng token mới |
| RT-05 | Response cũ đến sau response mới | CAS/fencing từ chối response cũ |
| RT-06 | Token endpoint timeout trước khi rõ kết quả | Không retry refresh token cũ vô hạn |
| RT-07 | Provider báo refresh token invalid/reused | Grant chuyển trạng thái theo policy; không tiếp tục refresh |
| RT-08 | API trả 403 insufficient_scope | Không refresh loop |
| RT-09 | Logout trong lúc refresh đang chạy | Response đến muộn không khôi phục session |
| RT-10 | Account switch trong lúc refresh đang chạy | Token principal cũ không được ghi vào session mới |
| RT-11 | Hai backend instance cùng refresh | Chỉ một thao tác được phép commit token state |
| RT-12 | Worker giữ lock bị crash | Lock được giải phóng theo lease; state vẫn nhất quán |
| RT-13 | Worker cũ quay lại sau lease expiry | Fencing/version ngăn stale commit |
| RT-14 | Token response không có refresh token mới | Xử lý theo đặc tả/provider; không tự đặt giá trị rỗng |
| RT-15 | Credential bị lộ trong log test | Test redaction phát hiện và pipeline từ chối |

## Tiêu chí hoàn thành lab

Lab đạt khi tất cả điều kiện sau được chứng minh bằng test:

- Một grant không có hai refresh operation đồng thời.
- Các request đang chờ sử dụng token state mới nhất.
- Token mới và version được lưu nguyên tử.
- Response cũ không ghi đè token mới hoặc khôi phục grant đã revoke.
- Timeout có kết quả không rõ không dẫn đến retry token cũ vô hạn.
- 401 token expiry được xử lý khác 403 insufficient_scope.
- Logout, revoke và account switch có hiệu lực trước response cũ đến muộn.
- Cơ chế đồng bộ hoạt động khi có nhiều backend instance.
- Log và test report không chứa token, cookie, authorization code hoặc client secret.
- Toàn bộ thử nghiệm dùng client, user, grant và dữ liệu test.

## Bằng chứng cần nộp

Tạo báo cáo thực hành không chứa credential, gồm:

1. Sơ đồ token lifecycle và state machine.
2. Event timeline của race condition trước khi đồng bộ.
3. Event timeline sau khi triển khai single-flight/locking.
4. Số lần gọi token endpoint cho một đợt 20 request.
5. Kết quả test CAS/fencing với response cũ.
6. Kết quả timeout sau khi token endpoint đã xử lý refresh.
7. Kết quả logout/revoke trong lúc refresh đang chạy.
8. Ma trận RT-01 đến RT-15 với PASS/FAIL và request ID giả lập.
9. Mô tả cách bảo vệ token store và cách redaction log.
10. Các giới hạn phụ thuộc provider đã xác minh trong sandbox.

Không nộp access token, refresh token, ID token, client assertion, cookie, private key hoặc ảnh chụp chứa các giá trị này. Nếu cần minh họa token, dùng nhãn giả như RT-1 và RT-2.

## Những lỗi thường gặp

- Dùng một mutex toàn cục khiến mọi grant phải chờ nhau.
- Dùng khóa trong bộ nhớ một instance trong khi backend chạy nhiều instance.
- Không đọc lại token state sau khi lấy lock.
- Lưu access token và refresh token mới ở hai thao tác rời nhau.
- Dùng response đến muộn ghi đè token version mới.
- Không dùng fencing/CAS khi distributed lock có thể hết lease.
- Retry refresh token cũ sau timeout mà không biết server đã tiêu thụ hay chưa.
- Refresh khi API trả 403 insufficient_scope.
- Gửi lại API request ghi mà không có idempotency protection.
- Để refresh response đến sau logout làm sống lại grant.
- Giả định mọi authorization server có cùng hành vi reuse detection/grace period.
- Ghi refresh token hoặc token response vào log để debug.

## Checklist triển khai

- [ ] Token store có grant ID, status, expiry và token version.
- [ ] Refresh coordinator khóa theo grant/session/token family.
- [ ] Sau khi lấy khóa, đọc lại trạng thái token.
- [ ] Access token được refresh trước expiry theo buffer có cấu hình.
- [ ] Token response được lưu nguyên tử; refresh token mới thay thế token cũ khi được cấp.
- [ ] Có CAS hoặc fencing để ngăn stale response.
- [ ] Distributed lock có lease, timeout và xử lý node crash.
- [ ] Timeout có trạng thái xử lý riêng; không retry token cũ vô hạn.
- [ ] 401 invalid_token và 403 insufficient_scope được xử lý khác nhau.
- [ ] Retry API request có giới hạn và idempotency phù hợp.
- [ ] Logout/revoke/account switch tăng version hoặc vô hiệu hóa grant nguyên tử.
- [ ] Refresh response đến muộn không thể khôi phục session.
- [ ] Hành vi rotation/reuse của provider được xác minh trong sandbox.
- [ ] Token store được mã hóa và giới hạn quyền truy cập.
- [ ] Log, trace, metric và test report không chứa credential.

## Tự kiểm tra

1. Vì sao refresh token rotation tạo race khi nhiều request cùng dùng một grant?
2. Single-flight khác gì với việc chỉ kiểm tra access token hết hạn trước khi gọi API?
3. Vì sao cần đọc lại token state sau khi lấy lock?
4. Compare-and-swap hoặc fencing giúp ngăn response cũ ghi đè như thế nào?
5. Vì sao timeout sau khi gửi refresh token tạo ra trạng thái không chắc chắn?
6. Khi nào nên yêu cầu người dùng xác thực lại thay vì retry refresh token cũ?
7. Vì sao 403 insufficient_scope không nên kích hoạt refresh?
8. Tại sao mutex trong bộ nhớ không đủ cho backend nhiều instance?
9. Logout/revoke trong lúc refresh chạy cần được ưu tiên như thế nào?
10. Cần chứng minh những gì để xác nhận hệ thống xử lý đồng thời an toàn?

Người học hoàn thành bài khi có thể tái hiện race condition, triển khai refresh coordination và atomic token rotation, xử lý timeout/reuse theo chính sách provider, đồng thời chứng minh bằng test rằng request đồng thời, logout và revoke không làm sai lệch hoặc hồi sinh token state.
