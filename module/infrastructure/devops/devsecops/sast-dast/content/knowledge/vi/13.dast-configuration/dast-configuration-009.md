# Duy trì trạng thái cần thiết cho luồng nhiều bước

## 1. Vì sao DAST phải hiểu trạng thái của ứng dụng?

Một scanner **DAST (Dynamic Application Security Testing)** thường gửi request và quan sát phản hồi để tìm hành vi có thể không an toàn. Với endpoint đơn giản như **GET /products/{id}**, một request hợp lệ có thể đủ để quan sát hành vi ban đầu. Tuy nhiên, nhiều ứng dụng có **luồng nhiều bước**: đăng nhập → chọn tài nguyên → nhập dữ liệu → xác nhận → hoàn tất. Mỗi bước tạo ra hoặc kiểm tra **cookie, token, mã định danh phiên làm việc, số phiên bản bản nháp, điều kiện quyền và trạng thái nghiệp vụ**.

Nếu scanner phát lại request ở bước cuối mà không tái tạo các bước trước, nó có thể nhận **400, 401, 403, 404, 409, redirect về trang đăng nhập** hoặc phản hồi chứa trang lỗi. Những phản hồi đó **không tự chứng minh có lỗ hổng**; chúng cũng có thể làm scanner **bỏ sót** lỗi chỉ xuất hiện khi luồng được thực hiện hợp lệ.

Trong module **DEVSECOPS_SAST_DAST**, **SAST** bằng **Semgrep/CodeQL** xem mã nguồn, kiểm soát phiên, ranh giới tin cậy và các thao tác nhạy cảm; **DAST** bằng **OWASP ZAP** và test client kiểm tra đường chạy thực tế. Bài thuộc chương **Cấu hình DAST**, giải thích cách **duy trì đúng trạng thái cần thiết** để kiểm thử có ý nghĩa, không làm mất hoặc cố tình né những kiểm soát mà ứng dụng phải có.

Sau bài học, bạn có thể:

1. Phân biệt **trạng thái xác thực**, **trạng thái phiên HTTP** và **trạng thái nghiệp vụ** của một workflow.
2. Nhận diện các giá trị phải được **tạo mới, giữ nguyên, lấy lại hoặc thay thế sau từng bước**: cookie, CSRF token, workflow ID, nonce, state, ETag/version và idempotency key.
3. Lập **sơ đồ trạng thái** và ma trận request/response của luồng nhiều bước trước khi quét.
4. Thiết kế **test harness** duy trì phiên, cookie, token động, điều kiện chuyển bước và dữ liệu fixture.
5. Cấu hình ZAP để ghi nhận/kiểm tra phiên và chuỗi request mà không tự động gửi request có tác động ngoài ý muốn.
6. Phân biệt lỗi thực sự của kiểm soát luồng với **cảnh báo sai do scanner mất trạng thái**, đánh giá coverage và tự động hóa trên CI/CD.

**Điều kiện an toàn:** tất cả ví dụ dùng **lab/staging cô lập**, user test, dữ liệu giả và adapter giả cho thanh toán, gửi thư, webhook. Không dùng workflow thực trên production hoặc endpoint gây side effect ngoài phạm vi đã phê duyệt.

## 2. Ba tầng trạng thái cần tách riêng

| Tầng | Câu hỏi | Ví dụ | Lỗi suy luận khi quét |
| --- | --- | --- | --- |
| **Xác thực (authentication state)** | Request thuộc danh tính và mức xác thực nào? | Anonymous, login, MFA pending/complete, session hết hạn | Nhận 200 của trang login rồi nghĩ đang quét API có quyền |
| **Phiên/kênh HTTP (transport/session state)** | Các request có cùng phiên client và token hợp lệ không? | Cookie session, CSRF token, Authorization header, redirect, refresh token | Copy token cũ cho mọi bước, nhận 403 và tưởng có vấn đề |
| **Trạng thái nghiệp vụ (workflow state)** | Đối tượng đã được tạo, chuyển bước hoặc chốt chưa? | Draft ID, bước PROFILE, REVIEW, COMPLETED, version của draft | Chạy bước xác nhận mà chưa tạo draft hoặc thiếu dữ liệu bắt buộc |

Ba tầng có liên quan nhưng **không thay thế nhau**:

- Có **cookie còn hiệu lực** không bảo đảm user được phép thao tác trên **workflowId** đang dùng.
- Có **draft ID hợp lệ** không bảo đảm draft còn ở đúng bước, đúng phiên bản hoặc chưa hết hạn.
- Có **CSRF token hợp lệ** không thay thế phân quyền trên đối tượng.
- Có **session đã MFA** không tự động đáp ứng chính sách **step-up** cho thao tác nhạy cảm.
- Request được trả **HTTP 200** không bảo đảm tiến trình nghiệp vụ đã chuyển trạng thái như mong đợi.

### 2.1. Ví dụ một luồng đăng ký thử nghiệm

~~~text
GET  /lab/wizard/info                    (đọc điều kiện)
POST /lab/wizard/start                   (tạo draft giả)
POST /lab/wizard/{draftId}/details       (cập nhật dữ liệu)
POST /lab/wizard/{draftId}/review        (chuyển sang REVIEW)
GET  /lab/wizard/{draftId}/summary       (xem bản tóm tắt)
POST /lab/wizard/{draftId}/commit-mock   (chỉ fake adapter; không dùng trong crawl)
~~~

Những endpoint này là **hợp đồng giả định** phục vụ bài thực hành, không phải URL có sẵn trong repository này. Việc POST để tạo draft **vẫn làm thay đổi trạng thái lab**. Chỉ chạy sau khi đã được phép và biết cách reset fixture.

## 3. Mô hình hóa luồng thành state machine

Trước khi cấu hình scanner, nhóm cần định nghĩa **trạng thái và điều kiện chuyển**. Một biểu đồ đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Login test hợp lệ
    Authenticated --> Draft: Tạo draft giả
    Draft --> Details: Điền dữ liệu hợp lệ
    Details --> Review: Yêu cầu xem xét
    Review --> Details: Sửa lại
    Review --> Completed: Commit chỉ qua fake adapter được duyệt
    Draft --> Expired: TTL
    Details --> Expired: TTL
    Review --> Expired: TTL
    Authenticated --> Anonymous: Logout / revoke
    Completed --> [*]
~~~

Không phải mọi hệ thống đều có các trạng thái này. Điều quan trọng là **vẽ đúng hệ thống đang kiểm thử**, không áp một sơ đồ chung rồi đoán kết quả.

### 3.1. Một transition có hợp đồng riêng

| Transition | Tiền điều kiện | Input hợp lệ | Kết quả/side effect | Điều cần quan sát |
| --- | --- | --- | --- | --- |
| Start | User test đã xác thực | Loại workflow, tham số mặc định | Tạo draft và ID mới | ID, owner, status, version, token |
| Draft → Details | Draft thuộc user, chưa hết hạn | Body, token, version hiện tại | Cập nhật fixture | Response version mới, dữ liệu đã lưu |
| Details → Review | Các trường bắt buộc hợp lệ | Có thể cần CSRF/step token | Khóa hoặc chuẩn hóa nội dung | status=REVIEW và summary |
| Review → Details | Quy định cho sửa lại | Request chuyển bước hợp lệ | Hủy xác nhận trước đó nếu có | version/step token thay đổi |
| Review → Completed | Được phép và có xác nhận | Token/idempotency hợp lệ | **Có thể có side effect** | Chỉ fake/sandbox; bằng chứng duy nhất |
| Any → Expired | TTL hoặc chính sách thu hồi | Không nhất thiết có request | Draft không còn được xử lý | Request cũ bị từ chối phù hợp |

**State transition là phần của bảo mật nghiệp vụ.** Nếu một endpoint cho phép chuyển thẳng từ **Draft** sang **Completed** bất chấp yêu cầu review, đó có thể là lỗi quy trình. Nhưng không kết luận lỗi chỉ vì server chấp nhận một request lạ: cần xác minh **trạng thái thật, quyền, rule và side effect**.

### 3.2. Các bất biến cần kiểm tra

Một **invariant** là điều phải đúng ở mọi bước:

1. Mọi draft luôn có **owner/tenant** được xác định bởi server.
2. Người thao tác phải có quyền với đúng **draft ID** và operation.
3. Dữ liệu bắt buộc phải được xác minh trước khi vào REVIEW.
4. Các yêu cầu cập nhật phải tuân theo cơ chế **version/ETag** nếu ứng dụng sử dụng optimistic locking.
5. **Mã xác nhận hoặc token bước** chỉ hợp lệ theo mục đích và vòng đời của nó.
6. Một bước đã hoàn tất không được tạo **side effect kép** do retry trừ khi nghiệp vụ cho phép.
7. Hết hạn/thu hồi phiên hoặc workflow phải dẫn đến hành vi từ chối đúng chính sách.
8. Dữ liệu của user A không được xuất hiện trong workflow của user B.

DAST có giá trị khi kiểm tra được **các bất biến này trong một chuỗi request hợp lệ**; một request tùy ý tới endpoint cuối thường không đủ.

## 4. Inventory các giá trị thay đổi trong mỗi bước

| Loại giá trị | Nguồn thường gặp | Vòng đời và cách xử lý | Có phải credential? |
| --- | --- | --- | --- |
| **Session cookie** | Set-Cookie sau login | Gửi đúng domain/path; mất hiệu lực khi hết hạn/logout | Thường là credential nhạy cảm |
| **Bearer access token** | Token endpoint/IdP test | Đúng audience/scope/TTL, lưu trong secret store | Có |
| **CSRF token** | Form HTML, API bootstrap, response/cookie theo thiết kế | Lấy theo session hoặc request; không giả định dùng vô hạn | Có thể nhạy cảm |
| **workflowId/draftId** | Response tạo workflow | Giữ đúng trong những bước thuộc draft; không lấy ID khác để bypass quyền | Không mặc định là secret nhưng có thể nhạy cảm |
| **Step token/nonce** | Response bước trước | Có thể một lần, gắn với bước và session | Thường cần bảo vệ |
| **state/nonce OIDC** | Luồng authorization request | Ràng buộc login, chống tráo/nhầm response; không dùng thay workflow state | Nhạy cảm theo ngữ cảnh |
| **ETag/version/revision** | Response GET/update | Gửi điều kiện cập nhật theo API; thay khi dữ liệu đổi | Thường không là credential |
| **Idempotency-Key** | Client/test harness tạo có kiểm soát | Cố định cho cùng một thao tác retry theo policy; tạo mới cho thao tác khác | Có thể là dữ liệu cần hạn chế |
| **Correlation ID** | Test harness/gateway | Dùng nối log/report; tránh nhét secret vào ID | Không nên chứa secret |
| **Temporary upload reference** | Response upload fixture | Gắn với file giả và thời hạn | Có thể trao quyền truy cập tạm |
| **Cursor/job ID** | API phân trang hoặc job nền | Chỉ dùng cho luồng và quyền hợp lệ | Có thể nhạy cảm |

**Không phải mọi token được gọi là “state” đều cùng mục đích.** OIDC state nhằm gắn request đăng nhập với callback; CSRF token bảo vệ một số thao tác khỏi request giả mạo; workflow ID xác định một draft; ETag quản lý điều kiện cập nhật. Công cụ không được hoán đổi hoặc tái sử dụng tùy tiện giữa các loại này.

### 4.1. Phân loại thao tác đối với biến

Khi soạn test harness, gắn nhãn:

- **Create:** giá trị phải được server/client test tạo mới cho mỗi workflow, như **draftId** hoặc correlation ID.
- **Extract:** lấy từ response hợp lệ của bước trước, như **csrfToken** hoặc **version**.
- **Persist:** giữ xuyên một số bước, như **session cookie**.
- **Refresh/rotate:** cập nhật sau login, một transition hoặc khi nhận cookie mới.
- **Invalidate:** không được dùng sau logout, expiry, commit hoặc bước đã hoàn tất.
- **Scope:** gắn user, tenant, draft, request/operation và môi trường phù hợp.

**Sai lầm phổ biến:** ghi một draftId, cookie và CSRF token từ file HAR rồi phát lại trong CI nhiều lần. Bản ghi có thể **hết hạn, đã tiêu thụ, thuộc account khác hoặc đã chuyển trạng thái**. Kết quả scan lúc này không đại diện hành vi trên một workflow mới.

## 5. Chuẩn bị test account, session và MFA/SSO

Với ứng dụng yêu cầu đăng nhập, workflow bắt đầu ở **trạng thái identity hợp lệ**, không đơn thuần có header Authorization.

| Trạng thái | Cách xác minh trong lab | Khi không đạt |
| --- | --- | --- |
| Anonymous | Endpoint chỉ dành cho user từ chối theo policy | Không ghi là scan authenticated |
| Đang login/SSO redirect | Browser đang thực hiện flow được duyệt | Không active scan host IdP ngoài scope |
| MFA pending | Các endpoint yêu cầu MFA chưa được cấp quyền | Không coi mật khẩu đúng là session đủ quyền |
| Authenticated | Endpoint /me hoặc fixture trả đúng ID/role/tenant | Dừng và tái xác thực hợp lệ |
| Session expired/revoked | Request bị từ chối, không rò dữ liệu | Không tiếp tục scan bằng cookie cũ |
| Wrong tenant/role | Response khác với account dự kiến | Tách báo cáo, điều tra nhầm session |

**Một session có thể được quản lý bởi cookie, token hoặc cơ chế framework.** Với ZAP, cần cấu hình **Context, authentication, session management, Users, login-state indicators** theo tính năng thực sự có ở phiên bản đang dùng. Nếu MFA không tự động hóa được, có thể dùng phiên test cấp qua browser/manual login theo thỏa thuận, nhưng phải ghi **đường MFA chưa được test bởi job phát lại session**.

### 5.1. Đừng lẫn session ứng dụng với workflow state

Sau login có thể có:

~~~text
Session S của user A
  ├── draft D1: state DETAILS, version 2
  ├── draft D2: state REVIEW, version 4
  └── draft D3: state EXPIRED
~~~

Tất cả có thể cùng một cookie; việc gửi cookie đúng không chứng minh một request cho D3 hợp lệ. Hơn nữa, có thể ứng dụng cho phép draft tồn tại sau khi session đăng nhập đổi; quan hệ này do chính sách nghiệp vụ quyết định, không nên tự suy từ tên trường.

### 5.2. Tránh dùng chung phiên giữa jobs

- Không chạy nhiều worker test **cùng tài khoản/draft** nếu app có rotate session, step token một lần hoặc locking.
- Tạo **fixture và account riêng cho từng job**, hoặc thực thi tuần tự.
- Gắn scan ID để nhận biết truy vấn/side effect của job nào.
- Khi hết hạn session, tạo workflow mới theo quy trình, không trộn kết quả trước và sau login của hai identity khác nhau.
- Không sử dụng session production hoặc token lấy từ user thật.

## 6. CSRF token, hidden field và điều kiện biểu mẫu

Một luồng form truyền thống có thể phản hồi:

~~~html
<form method="post" action="/lab/wizard/draft-101/details">
  <input type="hidden" name="_csrf" value="TEST_TOKEN_FROM_SERVER">
  <input type="hidden" name="revision" value="2">
  <input type="text" name="nickname" value="Lab User">
  <button type="submit">Continue</button>
</form>
~~~

**Đây là HTML minh họa, không phải mã token hợp lệ.** Để tiếp tục luồng, test client cần:

1. Gửi request **GET trang form** theo session test hiện tại.
2. Phân tích HTML/DOM với parser phù hợp để lấy **_csrf**, **revision** và các field bắt buộc.
3. Gửi POST đúng endpoint, cùng cookie/session và nội dung tương ứng form.
4. Kiểm tra kết quả để biết **revision/token có thay đổi** hay không.
5. Nếu bị trả 403, so sánh với mẫu ứng dụng thay vì tự kết luận CSRF bảo vệ sai; token có thể đã hết hạn hoặc session không khớp.

Không dùng regex rất rộng trên toàn HTML để trích token nếu có nhiều form hoặc cùng tên field; dễ trích nhầm token của operation khác. Với SPA/JSON API, token có thể nằm trong **meta tag, response bootstrap, header hoặc cookie theo framework**, không nhất thiết có hidden input.

### 6.1. Không tự tắt kiểm soát để workflow “chạy được”

Giải pháp không phù hợp:

- Tắt CSRF ở staging mà không ghi sai khác với cấu hình production.
- Dùng session admin bỏ qua bước review.
- Hardcode step token từ một lần chạy.
- Bỏ validate version/ETag vì scanner báo 409.
- Dùng account của người dùng thật để vượt hạn chế dữ liệu giả.

Mục tiêu đúng là **thực hiện luồng hợp lệ trong điều kiện kiểm thử**, rồi kiểm tra xem các kiểm soát có được áp dụng đúng ở mỗi transition hay không.

## 7. Tham số liên kết giữa các request

Một workflow thường có **data dependency**: response A cung cấp giá trị để request B chạy. Ví dụ:

~~~mermaid
flowchart LR
    A["POST /start"] -->|draftId, csrf, version=1| B["POST /details"]
    B -->|version=2, status=DETAILS| C["POST /review"]
    C -->|status=REVIEW, new stepToken| D["GET /summary"]
    D --> E["Dừng ở preview trong scan chỉ đọc"]
    E -.->|Chỉ khi có scope fake riêng| F["POST /commit-mock"]
~~~

Mỗi mũi tên cần trả lời:

- **Giá trị lấy từ đâu?** Header, body JSON, cookie, HTML form, redirect Location?
- **Giữ trong bao lâu?** Chỉ request kế tiếp, toàn phiên hay tới khi hoàn tất?
- **Gắn với ai?** User/tenant/draft/cùng tab/browser?
- **Nếu thiếu/sai?** API trả 400/401/403/409, hay tự tạo draft mới?
- **Có thay đổi sau retry?** Dùng lại idempotency key hay tạo mới?
- **Nếu bước trước thất bại?** Có được tiếp tục bước sau không?

Đừng chỉ lưu mỗi request như một tệp độc lập; phải biểu diễn **mối quan hệ dữ liệu và trạng thái** giữa chúng.

### 7.1. JSON response minh họa

~~~json
{
  "draftId": "draft-lab-101",
  "status": "DRAFT",
  "version": 1,
  "csrfToken": "<test-generated-token>"
}
~~~

Khi test chuyển bước, **draftId** có thể giữ nguyên còn **version** tăng. Nếu một hệ thống khác trả **stepToken** mới thay vì version, test harness cần lấy đúng trường mới. Không được suy rằng mọi ứng dụng có thể dùng cùng một quy trình trích xuất.

### 7.2. Response có thể chứa giá trị ở nhiều nơi

| Nguồn | Ví dụ | Cách dùng |
| --- | --- | --- |
| JSON body | draftId, version | Parse theo schema, kiểm tra type và presence |
| Response header | ETag, Location | Lấy header phù hợp và so với request kế tiếp |
| Set-Cookie | session rotation | Để cookie jar tuân theo domain/path/scope |
| HTML hidden field | CSRF/step token | Parse đúng form và field |
| Redirect URL | Return path, transaction reference | Xác minh host/path được phép trước khi theo redirect |
| WebSocket message | subscriptionId, event cursor | Duy trì trạng thái kết nối và message type |
| Async job API | jobId, status URL | Poll theo quota và timeout có kiểm soát |

**Location URL không mặc nhiên an toàn để follow.** Trong môi trường có SSO hoặc webhook, redirect có thể đưa tới host IdP/đối tác ngoài phạm vi. Test harness phải kiểm tra allowlist sau mỗi chuyển hướng và không gửi Authorization/cookie sang host không liên quan.

## 8. DAST với OWASP ZAP: cách giữ và tái hiện luồng

ZAP giúp thu **HTTP history**, phân tích request/response và hỗ trợ nhiều cơ chế **Context, session management, authentication, scripts/add-ons** tùy phiên bản. Tuy nhiên, không nên giả định rằng ZAP mặc định hiểu mọi **workflow state** hoặc tự nối được các token động.

### 8.1. Bắt đầu bằng luồng hợp lệ qua proxy

1. Xác nhận **lab/staging**, host, account, phạm vi và operation có side effect.
2. Mở browser test đi qua ZAP proxy, không dùng profile đăng nhập production.
3. Hoàn thành login/MFA được cho phép và kiểm tra endpoint identity/role.
4. Thực hiện các bước của **một workflow fixture mới** theo thứ tự chuẩn, dừng trước thao tác nhạy cảm nếu chưa có scope riêng.
5. Trong ZAP **HTTP history**, kiểm tra method, URL, cookie scope, request body, response body, token/version được trả về.
6. Ghi **cấu trúc tham số và dependency** vào sơ đồ transition; che token trong báo cáo.
7. Xác định các request chỉ đọc, request tạo fixture, và request tuyệt đối không tự động phát lại.
8. Thử lập một sequence test có thể tái chạy trên **workflow fixture mới**, không phát lại ID từ bản ghi cũ.

Chỉ khi request thành công ở trạng thái hợp lệ mới cân nhắc kiểm tra lỗ hổng trên bước đó. Một finding phát sinh sau **409 Conflict** do version cũ có thể thuộc nhánh xử lý lỗi, không đại diện luồng nghiệp vụ chính.

### 8.2. Công cụ/chức năng hỗ trợ và giới hạn

| Khả năng trong ZAP hoặc test harness | Hữu ích để làm gì? | Không tự giải quyết |
| --- | --- | --- |
| **HTTP history / Sites tree** | Xem các request đã gửi và trạng thái HTTP | Không tự nối biến động giữa các bước |
| **Context + authentication + Users** | Giới hạn scope và giữ session đăng nhập phù hợp | Không tự mô hình draftId/version/step token |
| **Manual explore bằng browser** | Ghi nhận luồng UI/SSO/MFA thực tế | Không bảo đảm phát lại tự động được |
| **Request editor / resend có kiểm soát** | Quan sát một request và response trong lab | Dùng lại token/ID có thể đã hết hạn hoặc tiêu thụ |
| **Script/HTTP sender hook (nếu hỗ trợ)** | Điều chỉnh request bằng giá trị được lấy hợp lệ ở bước trước | Cần code/test và giới hạn phạm vi rõ |
| **Sequence-related add-on hoặc extension** | Có thể tổ chức kiểm tra chuỗi request tùy phiên bản và tính năng | Không thay thế understanding state machine và side-effect policy |
| **AJAX/browser-based exploration** | Duy trì JavaScript/cookie và một số trạng thái UI | Có thể kích hoạt hành động và bỏ sót API không hiện trên UI |
| **API client/integration test** | Chủ động viết dependency giữa các bước và assertion | Không tự thay việc khám phá bề mặt của ứng dụng |

**Tính năng và tên lệnh ZAP có thể khác theo phiên bản/add-on**. Trước khi dùng một khả năng như script, sequence scan hoặc authentication hook trong CI, kiểm tra tài liệu phiên bản được cài, thử trên lab và kiểm tra log thực tế.

### 8.3. Một lỗi phổ biến khi gửi lại request

Giả sử request ở history:

~~~http
POST /lab/wizard/draft-lab-101/review HTTP/1.1
Host: 127.0.0.1:8000
Cookie: lab_session=<redacted>
X-CSRF-Token: <token-from-previous-step>
If-Match: "2"
Content-Type: application/json

{"confirmPreview":true}
~~~

Sau khi workflow đã vào **REVIEW**, phát lại request với **If-Match: "2"** có thể nhận **409**, hoặc token một lần có thể bị từ chối. Điều này có thể là **cơ chế đúng**. Muốn đánh giá hiệu quả bảo vệ, cần tạo **draft mới**, đưa nó tới đúng trạng thái, rồi so sánh với các trường hợp đối chứng.

### 8.4. Giữ authentication không có nghĩa được bỏ qua authorization

Nếu user A tạo **draft A**, còn user B có session hợp lệ, user B vẫn không được phép thao tác lên draft A trừ khi policy cho phép. Việc scanner duy trì session B chỉ chứng minh **B đã đăng nhập**, không chứng minh **B có quyền**. Các test cross-user/cross-tenant phải có fixture riêng và tuyệt đối không dùng dữ liệu khách hàng thật.

## 9. Viết test harness cho một workflow lab

Đoạn mã dưới đây mô tả một **API giả định chạy ở 127.0.0.1** với **test account, fixture reset được và không kết nối dịch vụ ngoài**. Nó chủ động tạo draft, cập nhật, chuyển đến REVIEW và **dừng trước commit**. Chỉ thực hiện khi bạn sở hữu server lab tương ứng; không thay URL bằng API ngoài scope.

### 9.1. Hợp đồng lab giả định

~~~text
POST /lab/wizard/start
  -> 201 {"draftId":"...","version":1,"csrfToken":"...","status":"DRAFT"}

POST /lab/wizard/{id}/details
  Headers: X-CSRF-Token, If-Match
  Body: {"nickname":"Lab User","locale":"vi"}
  -> 200 {"version":2,"csrfToken":"...","status":"DETAILS"}

POST /lab/wizard/{id}/review
  Headers: X-CSRF-Token, If-Match
  Body: {"confirmPreview":true}
  -> 200 {"version":3,"status":"REVIEW"}

GET /lab/wizard/{id}/summary
  -> 200 {"draftId":"...","status":"REVIEW","owner":"lab-user-a"}
~~~

Đây **không phải schema API tiêu chuẩn**. Header If-Match với số phiên bản là cơ chế giả định do bài lab quy định; hệ thống thực có thể dùng ETag với cách biểu diễn khác. Luồng cần được tùy biến theo hợp đồng ứng dụng.

### 9.2. Mẫu Python requests.Session

~~~python
import os
import requests

# Chỉ chạy sau khi có server lab địa phương và quyền kiểm thử.
BASE_URL = "http://127.0.0.1:8000"
TOKEN = os.environ["LAB_USER_A_ACCESS_TOKEN"]

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/json",
})

def require(response, expected):
    response.raise_for_status()
    if response.status_code != expected:
        raise AssertionError(
            f"Expected {expected}, got {response.status_code}"
        )
    return response.json()

def step_headers(csrf_token, version):
    return {
        "X-CSRF-Token": csrf_token,
        "If-Match": str(version),  # Hợp đồng riêng của lab
    }

def run_preview_only():
    # Có thay đổi fixture trong lab; KHÔNG dùng trên production.
    started = require(
        session.post(f"{BASE_URL}/lab/wizard/start", timeout=5),
        201,
    )
    draft_id = started["draftId"]
    version = started["version"]
    csrf_token = started["csrfToken"]
    assert started["status"] == "DRAFT"

    updated = require(
        session.post(
            f"{BASE_URL}/lab/wizard/{draft_id}/details",
            headers=step_headers(csrf_token, version),
            json={"nickname": "Lab User", "locale": "vi"},
            timeout=5,
        ),
        200,
    )
    assert updated["status"] == "DETAILS"
    version = updated["version"]
    csrf_token = updated["csrfToken"]  # Không dùng token cũ

    reviewed = require(
        session.post(
            f"{BASE_URL}/lab/wizard/{draft_id}/review",
            headers=step_headers(csrf_token, version),
            json={"confirmPreview": True},
            timeout=5,
        ),
        200,
    )
    assert reviewed["status"] == "REVIEW"

    summary = require(
        session.get(
            f"{BASE_URL}/lab/wizard/{draft_id}/summary",
            timeout=5,
        ),
        200,
    )
    assert summary["draftId"] == draft_id
    assert summary["status"] == "REVIEW"
    assert summary["owner"] == "lab-user-a"
    # Cố ý KHÔNG gọi /commit-mock hoặc endpoint thật.
    return {"draft_id": draft_id, "status": "REVIEW"}

if __name__ == "__main__":
    result = run_preview_only()
    print("Lab workflow preview OK:", result["status"])
~~~

**Giới hạn của ví dụ:**

- Mã yêu cầu thư viện **requests** và server lab triển khai đúng các endpoint giả định. Đây là **tài liệu hướng dẫn**, không phải kịch bản đã chạy trên môi trường thật.
- **requests.Session** quản lý cookie jar giữa các request, nhưng không tự xử lý **MFA, OIDC/SAML login, CSRF rotation, draft version hoặc step transitions**. Code phải xử lý từng giá trị.
- **Authorization test token** lấy từ biến môi trường và phải được cấp bởi hệ thống lab; không in ra log. Trong thực tế dùng secret store, TTL ngắn và revoke sau test.
- Bước **start/details/review** ghi trạng thái fixture; cần reset/cleanup sau bài thử. Không thể khẳng định “preview-only” là tuyệt đối read-only.
- Không dùng các biến và đường dẫn giả định làm **bypass** một policy thật; thứ tự và kiểm soát phải theo ứng dụng.
- Nên bổ sung **try/finally** hoặc fixture teardown riêng để reset bản nháp sau chạy, dù một assertion thất bại.

### 9.3. Điều gì làm ví dụ hữu ích cho DAST?

Một test harness tốt lưu **giá trị sinh động từ response hợp lệ**, không cứng hóa draftId hoặc CSRF token. Nó kiểm tra **status transition** và **owner** trước khi thực hiện bước sau. Khi tương tác qua ZAP proxy trong môi trường lab, nhóm có thể thu request/response của **một workflow hợp lệ** rồi so với request scanner tạo ra.

## 10. Test negative cho state machine

Sau khi có đường **happy path** hợp lệ, có thể lập các trường hợp **negative** trên fixture riêng:

| Ca | Điều kiện thử | Kỳ vọng theo hợp đồng | Ý nghĩa |
| --- | --- | --- | --- |
| N1 | Gọi REVIEW khi draft mới tạo, chưa có DETAILS | Bị từ chối mà không hoàn tất workflow | Không bỏ qua bước bắt buộc |
| N2 | Dùng version cũ sau update | Từ chối cập nhật không phù hợp | Kiểm soát phiên bản/concurrency |
| N3 | Thiếu hoặc sai CSRF token khi policy yêu cầu | Từ chối thay đổi trạng thái | Kiểm tra CSRF enforcement |
| N4 | User B thao tác draft của user A | Bị từ chối và không lộ dữ liệu A | Kiểm tra object-level authorization |
| N5 | Dùng draft đã hết hạn | Bị từ chối hoặc yêu cầu tạo mới | TTL/business state |
| N6 | Gửi lại operation đã chốt trong sandbox | Không tạo side effect kép theo policy | Idempotency/replay protection |
| N7 | Gửi request khi session hết hạn | Bị từ chối/reauth | Authentication continuity |
| N8 | Dùng step token của draft khác | Bị từ chối theo ràng buộc | Token scope và chống nhầm workflow |

Các kỳ vọng là **chính sách dự kiến cần xác nhận với owner**, không mặc định mọi ứng dụng đều trả 403 cho N3 hoặc 409 cho N2. Một API có thể trả 400, 401, 403, 404, 409, 422 hoặc lỗi domain riêng; cần kiểm tra cả **body, trạng thái lưu trữ và side effect**.

### 10.1. Phân biệt lỗi bảo vệ với lỗi kiểm thử

Một request nhận **403** có thể là:

- CSRF token không đúng hoặc không tương ứng session.
- User không có quyền với draft.
- MFA/step-up chưa hoàn tất.
- Operation bị cấm theo business policy.
- WAF/gateway rule chặn.
- Session bị hết hạn.

Vì vậy phải ghi rõ **trạng thái trước request, tài khoản, token nguồn và expected behavior**. Không đặt nhãn “CSRF được bảo vệ” chỉ vì 403 nếu nguyên nhân thật là user đã logout.

### 10.2. Kiểm tra side effect sau error/timeout

Một response HTTP lỗi hoặc timeout **không chứng minh không có tác động**. Ví dụ backend có thể đã enqueue một email hoặc ghi bản nháp rồi gặp lỗi ở bước trả phản hồi. Với workflow bất đồng bộ cần quan sát **fake queue, database fixture, log/correlation ID, job status** trong thời gian phù hợp, thay vì kết luận chỉ từ status HTTP.

## 11. Token một lần, retry và idempotency

### 11.1. Một request được phát lại có thể không tương đương request mới

Ví dụ gửi lần đầu với idempotency key **K1** thành công, lần hai dùng lại **K1** và payload **không đổi**: một số API có thể trả kết quả đã lưu thay vì thực hiện lại. Nếu phát một thao tác mới, cần key mới. Nếu dùng lại key với payload khác, policy có thể từ chối hoặc trả conflict.

Hành vi cụ thể phụ thuộc thiết kế API; **Idempotency-Key không có ngữ nghĩa bảo mật chuẩn duy nhất cho mọi ứng dụng**. Test harness phải xem hợp đồng, quyền, TTL của key và phạm vi **user/tenant/operation**.

### 11.2. Phân biệt retry an toàn với replay gây tác động

| Loại thao tác | Retry tự động? | Ghi chú |
| --- | --- | --- |
| Đọc resource fixture | Có thể phù hợp nếu idempotent và không side effect | Giới hạn tốc độ và session |
| Tạo draft mới | Chỉ khi API có policy idempotency rõ | Có thể tạo nhiều draft nếu retry thiếu kiểm soát |
| Cập nhật với version/ETag | Phải đọc kết quả và điều kiện trước khi retry | Có thể gặp 409 sau lần đầu thành công |
| Gửi email | Chỉ fake/mail sink theo thỏa thuận | Tránh spam hoặc tác động thật |
| Thanh toán/hoàn tiền | Chỉ sandbox/fake với key/fixture riêng | Tránh xử lý kép, không chạy vào production |
| Xóa dữ liệu | Không đưa vào crawler | Cần ca test riêng với cleanup/backup |

Không cấu hình tự động retry mọi POST khi timeout. Với request có tác động, việc retry có thể **tạo side effect lần thứ hai**, đặc biệt nếu lần thứ nhất đã được xử lý nhưng phản hồi bị mất.

## 12. State ở browser, SPA và framework

Không phải trạng thái nào cũng nằm ở cookie/response JSON. Với SPA hoặc ứng dụng server-rendered có JavaScript, dữ liệu luồng có thể nằm ở:

- **URL/path/query:** stepId, returnUrl, transaction reference.
- **Cookie:** session, CSRF token hoặc preference.
- **HTML hidden input:** token, revision, giá trị điều hướng.
- **localStorage/sessionStorage:** client state, dữ liệu tạm; cần tránh ghi token nhạy cảm vào log.
- **JavaScript memory/store:** form wizard, router state, state management library.
- **Server-side session/store/cache:** draft đã lưu hoặc status của workflow.
- **Message queue/background job:** tiến trình tiếp tục sau HTTP response.

**ZAP HTTP history không nhất thiết thấy client-side state nếu nó chưa được gửi qua mạng.** Một test thuần HTTP cũng có thể bỏ qua những bước JavaScript cần để chuẩn bị request hợp lệ. Dùng browser automation có kiểm soát khi cần, đồng thời phải nhận biết thao tác UI nào gây tác động.

### 12.1. Browser state khác server authority

Một ứng dụng có thể hiển thị nút **Continue** chỉ sau khi JavaScript xác thực dữ liệu. Tuy nhiên, server vẫn phải kiểm tra thứ tự bước và dữ liệu đầu vào. **Ẩn nút trên UI không phải một kiểm soát phân quyền đầy đủ.** Khi kiểm chứng server-side enforcement trong lab, đừng nhầm dữ liệu tự quản ở client với trạng thái đã được backend phê duyệt.

### 12.2. Nhiều tab và session song song

Hai tab có thể cùng sửa draft, tạo **race** và phiên bản cũ. Có trường hợp sessionStorage riêng theo tab nhưng cookie dùng chung. DAST cần ghi đúng **ngữ cảnh tab, user, draft, thời điểm và version**; không đưa request từ hai tab vào một chuỗi mà không nhận diện sự khác biệt.

## 13. API nhiều giao thức và luồng bất đồng bộ

### 13.1. REST/JSON

Luồng có thể trải qua **POST tạo đối tượng → GET status → PATCH cập nhật → POST xác nhận**. Cần dùng đúng status và ID do server cấp, kiểm soát retry và precondition. Không coi mọi **202 Accepted** là công việc đã hoàn tất.

### 13.2. GraphQL

Một endpoint **POST /graphql** có thể mang các operation **startDraft**, **updateDraft**, **reviewDraft** trong request body. HTTP 200 có thể chứa **errors** và dữ liệu một phần. Mỗi mutation phải được nhận diện bằng **operationName/variables và trạng thái nghiệp vụ**; scan chỉ URL /graphql là không đủ.

### 13.3. WebSocket

Trạng thái có thể bao gồm **handshake/auth, subscribe, subscription ID, message sequence và acknowledgment**. Một kết nối được chấp nhận không có nghĩa mỗi message hoặc kênh đã được phân quyền. Khi xác minh luồng nhiều bước, cần tách **state của kết nối** và **state của business operation**, tránh trộn event từ hai user.

### 13.4. gRPC

Tham số/step có thể nằm trong **protobuf messages**, gRPC metadata và streaming RPC. Ghi **service/method, message fields, grpc-status và các điều kiện stream**; HTTP-centric scanner không tự theo dõi đầy đủ mọi flow gRPC.

### 13.5. Background job và callback

Ví dụ:

~~~text
POST /lab/exports        -> 202 {"jobId":"job-lab-7"}
GET  /lab/exports/job-lab-7/status -> {"status":"RUNNING"}
GET  /lab/exports/job-lab-7/status -> {"status":"READY"}
GET  /lab/exports/job-lab-7/download -> fixture file
~~~

Test client cần **poll có hạn**, không loop vô tận; nếu job timeout, ghi **UNTESTED/PARTIAL** cho bước chưa đến. Một job còn chạy sau response phải được cleanup theo kế hoạch.

## 14. Cấu hình bộ test để có thể chạy lại

### 14.1. Fixture và reset

| Thành phần | Trước run | Sau run |
| --- | --- | --- |
| User/role test | Xác minh đúng tenant/role | Logout/revoke theo chính sách |
| Draft/transaction | Tạo mới với ID riêng | Xóa hoặc reset **bằng test harness có quyền**, không dùng crawler |
| Database | Snapshot/fixture cô lập | So trạng thái dự kiến, reset |
| Email/payment | Fake adapter, mail sink/payment sandbox | Kiểm tra số thao tác, xóa fixture |
| Queue/job | Topic/queue riêng, correlation ID | Chờ/stop/cleanup theo policy |
| CSRF/step token | Được cấp theo flow thật | Không lưu để tái sử dụng |
| Report | Redaction/ACL/retention | Lưu artifact đã làm sạch, thu hồi secret |

Nhiều ca test cần **workflow mới cho mỗi negative test** để tránh ca trước đã thay đổi trạng thái, ảnh hưởng kết quả ca sau. Nếu tạo nhiều fixture vượt quota hoặc cleanup thất bại, dừng thay vì tiếp tục tích lũy dữ liệu.

### 14.2. State log có kiểm soát

Một bản ghi hữu ích:

~~~text
run_id: lab-scan-2026-example
environment: isolated-staging
actor: lab-user-a
role: USER
workflow_id: draft-lab-101
state_before: DETAILS
operation: POST /lab/wizard/{id}/review
expected_state_after: REVIEW
observed_state_after: REVIEW
response_status: 200
cookie/token_values: REDACTED
csrf_source: previous_step_response
version_source: previous_step_response
scanner: ZAP / test-harness (versions recorded separately)
~~~

ID và tên ở đây là **giả định**. Bản ghi không cần chứa raw session/OTP/token hoặc thông tin người dùng thật; nếu muốn liên hệ được nhiều log, dùng correlation ID không phải credential.

## 15. Đọc kết quả DAST khi trạng thái bị lệch

| Quan sát | Giải thích có thể | Bước xác minh |
| --- | --- | --- |
| Hầu hết endpoint trả login HTML | Session hết hạn hoặc chưa MFA | Kiểm tra /me, role và redirect, không chỉ HTTP 200 |
| Request review trả 403 | CSRF, authorization, step-up hoặc WAF | Xem token/session/role và code tương ứng |
| Bước cập nhật trả 409 | ETag/version cũ, concurrent update | Xem version trước/sau và draft ID |
| Bước hoàn tất trả 400 | Thiếu bước/field hoặc token một lần | Xem precondition, không gọi ngay là false positive |
| Request mới không có alert | Scanner không đến được business logic | Kiểm tra coverage và state của từng request |
| User B thấy draft A | Có thể là BOLA hoặc nhầm session | Dùng fixture A/B, xác minh identity, body và policy |
| Sau timeout có hai email giả | Retry hoặc side effect xảy ra trước lỗi | Đối chiếu queue/mail sink và idempotency |
| ZAP history có request nhưng không có token động | Browser sinh token ở JS/response chưa được ghi nhận | Kiểm tra request chain và client state |

### 15.1. True positive hay false positive?

Một finding có thể là **true positive (TP)** khi chứng minh workflow cho phép vi phạm thuộc tính bảo mật đã định nghĩa, ví dụ **user B hoàn tất draft thuộc A** trái policy. Một finding là **false positive (FP)** khi xác minh rằng cảnh báo không mô tả lỗ hổng trong điều kiện thực tế, chẳng hạn scanner tưởng endpoint bị lỗi do input nhưng thực tế đã gửi **version cũ và nhận 409 hợp lệ**.

Nếu chưa biết token hết hạn, session sai hay code path chưa chạy, trạng thái đúng là **needs verification**, không tự gắn nhãn FP. Nếu scanner không hoàn thành chuỗi request, đó là **coverage gap/scan failure**, không phải xác nhận an toàn.

## 16. Các thử nghiệm bảo mật riêng cho trình tự và trạng thái

### 16.1. Bỏ qua bước (*step skipping*)

Kiểm tra trên **workflow giả** rằng server từ chối transition không hợp lệ, ví dụ **DRAFT → REVIEW** khi còn thiếu thông tin. Không chỉ xem UI có ẩn nút hay không; cần xác minh guard thực thi ở backend.

### 16.2. Thao tác ngoài thứ tự

Khi API nhận request cập nhật sau khi đã REVIEW/COMPLETED, hành vi kỳ vọng có thể là từ chối, mở lại draft hoặc tạo phiên bản mới tùy nghiệp vụ. Cần xác nhận với owner rồi test trên fixture; **chấp nhận một request không đúng thứ tự** chưa đủ gọi là lỗ hổng nếu hợp đồng cho phép chỉnh sửa.

### 16.3. Cross-user/cross-tenant

Tạo draft A bằng user A, đăng nhập bằng user B (và tenant khác nếu có) rồi kiểm tra rằng **không thấy/chỉnh được dữ liệu ngoài quyền**. Không chỉ dựa vào status; kiểm tra nội dung, database fixture và event giả. Hết hạn/chuyển session giữa hai user phải được xử lý rõ ràng.

### 16.4. Token reuse/replay

Nếu thiết kế có **step token một lần**, test lặp lại trong lab phải tạo **trạng thái và phiên hợp lệ** trước mỗi ca, rồi xác minh token cũ không còn được sử dụng theo hợp đồng. Đừng gửi lặp vào thanh toán/gửi mail thật.

### 16.5. Concurrency và race condition

Hai request cùng cập nhật version 2 có thể dẫn đến một request thành công, request khác bị từ chối, hoặc cơ chế merge theo thiết kế. Chỉ đánh giá trong lab với hạn mức concurrency nhỏ, fixture riêng và log chi tiết; không flood endpoint để “thử race”.

### 16.6. Hết hạn và khôi phục

Kiểm tra TTL của draft, session và token trong lab, không tự rút ngắn timeout production. Sau expiry, ứng dụng có thể yêu cầu login, phục hồi draft hoặc tạo workflow mới. Khi đo, ghi rõ tài nguyên cũ còn tồn tại và được truy cập như thế nào.

### 16.7. Authorization sau step-up hoặc MFA

Một thao tác có thể cần **MFA/step-up** bổ sung ở bước cuối. Nếu scanner không hoàn tất step-up, một phản hồi từ chối không có nghĩa endpoint đã được quét đầy đủ. Không dùng session đặc quyền để bypass rồi suy ra user thường có cùng quyền.

## 17. Từ luồng DAST sang kiểm tra SAST

SAST không cần điều khiển browser hoặc giữ cookie, nhưng có thể hỗ trợ hiểu **state transitions và guard trong code**:

| Điều cần xem | Semgrep/CodeQL có thể hỗ trợ | DAST cần xác minh |
| --- | --- | --- |
| Endpoint và thứ tự bước | Controller/router, method calls, workflow service | Bước thực sự reachable và xử lý điều kiện ra sao |
| Authorization | Có/lệch guard theo path, repository scoping | User B có xem/sửa được fixture A không |
| CSRF/session | Middleware/config và nơi tạo/đọc token | Server chấp nhận/từ chối theo phiên thực không |
| State/version validation | So sánh revision, transition logic | Replay/version cũ có bị từ chối không |
| SQL/file/HTTP sink | Taint source → sink, dangerous API | Có tác động bảo mật khi chạy không |
| Retry/queue | Gọi adapter và task dispatch | Có side effect ngoài dự kiến hoặc xử lý kép không |
| Custom wrapper | Source, sink, propagator/sanitizer model | Hành vi wrapper đúng với contract không |

Ví dụ Java Spring:

~~~java
@PostMapping("/lab/wizard/{id}/review")
public ResponseEntity<ReviewDto> review(
        @PathVariable String id,
        @RequestHeader("If-Match") String version,
        Authentication authentication) {
    return ResponseEntity.ok(
        workflowService.reviewIfAllowed(
            id, version, authentication.getName()));
}
~~~

Mã controller cho thấy các tham số **id**, **version** và **principal** được truyền xuống service. Nó **không tự chứng minh** service kiểm tra owner, valid state hay version đúng. Reviewer cần mở implementation, test và đối chiếu bằng chứng DAST trên user/fixture. Ngược lại, nếu SAST không có alert, điều đó không có nghĩa logic luồng đã an toàn: nhiều lỗi nghiệp vụ không thể được một rule taint tổng quát phát hiện.

## 18. Đưa workflow nhiều bước vào CI/CD

### 18.1. Hai lớp kiểm thử

1. **PR nhanh:** unit/component/integration tests với fake dependencies, kiểm tra state transition, version, authorization và kết quả scanner SAST; không cần thao tác MFA từ người thật cho mọi PR.
2. **Staging theo lịch hoặc trước release:** login theo scope đã duyệt, test workflow end-to-end bằng fixture, ZAP quan sát/crawl phần an toàn, kiểm tra phản hồi và side effect giả; không dùng production.

~~~mermaid
flowchart TD
    A["PR hoặc lịch scan"] --> B["Preflight: scope, user, fixture, fake adapter"]
    B --> C["Tạo session test và xác minh identity"]
    C --> D["Tạo workflow mới"]
    D --> E["Chạy chuỗi request có assertion"]
    E --> F{"State/role đúng ở mọi bước?"}
    F -->|Không| G["FAIL/PARTIAL, giữ bằng chứng"]
    F -->|Có| H["DAST được duyệt + SAST correlation"]
    H --> I["Triage TP/FP/coverage"]
    I --> J["Cleanup/revoke và report"]
    G --> J
~~~

### 18.2. Kịch bản CI dạng khái niệm

~~~yaml
# Sơ đồ trách nhiệm; không phải file ZAP/CI có thể chạy trực tiếp.
workflow_security_test:
  preflight:
    - confirm_isolated_target_and_approved_scope
    - verify_test_identity_tenant_role
    - verify_fake_integrations_and_reset_capability
  preparation:
    - obtain_approved_test_session
    - verify_authenticated_identity
    - create_fresh_workflow_fixture
  execution:
    - run_valid_steps_and_extract_dynamic_values
    - assert_state_and_version_after_each_step
    - run_approved_negative_cases_on_separate_fixtures
    - run_zap_only_within_reviewed_scope
  validation:
    - distinguish_scanner_errors_from_findings
    - verify_no_unplanned_side_effects
    - correlate_semgrep_codeql_and_runtime_evidence
  cleanup:
    - reset_lab_fixtures
    - revoke_test_session
    - publish_redacted_artifacts
~~~

**Trong CI thật**, các dòng này phải được triển khai bằng lệnh/tool cụ thể, quyền trên runner, secret manager, network policy, log và artifact ACL. Việc ghi “verify_fake_integrations” vào YAML minh họa không tự cách ly thanh toán hoặc webhook. Cần có bước preflight kiểm tra thực tế và quyền dừng chạy.

### 18.3. Gate phù hợp

| Trạng thái | Ý nghĩa | Quyết định |
| --- | --- | --- |
| **PASS** | Đúng scope, session, state, assertions và scan health | Tiếp tục theo policy |
| **SECURITY_FAIL** | Bằng chứng vi phạm quyền/trạng thái/nghiệp vụ | Chặn theo chính sách, triage |
| **TEST_SETUP_FAIL** | Sai IdP, thiếu fixture, thiếu fake dependency | Dừng, không tính như PASS |
| **AUTH_EXPIRED** | Session hết hạn hoặc role không đúng giữa run | Dừng/đánh dấu phạm vi chưa test |
| **WORKFLOW_PARTIAL** | Không đến được bước bắt buộc hoặc bị timeout | Chưa thể kết luận toàn workflow |
| **SCAN_FAILURE** | Scanner/parser/script/add-on lỗi | Điều tra công cụ, không ghi zero findings |
| **NEEDS_TRIAGE** | Alert heuristic chưa chứng minh tác động | Xác minh trước khi phân loại TP/FP |

**Một job xanh nhưng chưa thực hiện được bước REVIEW không thể được dùng làm bằng chứng rằng bước REVIEW không có lỗ hổng.**

## 19. Đo coverage của luồng nhiều bước

Chỉ đếm endpoint đã gọi sẽ gây hiểu nhầm: một endpoint có thể cần nhiều **state × role × input variant**.

| Chỉ số | Cách xác định |
| --- | --- |
| **Operation coverage** | Method/endpoint trong scope đã quan sát hoặc test |
| **Transition coverage** | Chuyển trạng thái hợp lệ/không hợp lệ nào đã có assertion |
| **Role/tenant coverage** | Actor nào đã thực hiện hoặc bị từ chối ở từng transition |
| **Token lifecycle coverage** | Fresh/expired/rotated/reused token theo chính sách |
| **Concurrency coverage** | Các nhánh cập nhật đồng thời đã thử trong fixture lab |
| **Failure coverage** | Timeout, logout, CSRF fail, version conflict, retry |
| **Side-effect coverage** | Fake payment/mail/queue có xác nhận số thao tác |
| **Scan health** | Job/tool có chạy, bị skip hay lỗi? |

Ví dụ minh họa:

~~~text
Workflows in inventory: 3
Scannable in isolated staging: 2
Transitions documented: 14
Transitions exercised with assertions: 9
Roles exercised: lab-user-a, lab-user-b
MFA step-up: not exercised (human-assisted test pending)
Commit stage: excluded from automated scan; fake-only test planned
Conclusion: PARTIAL, not "complete DAST coverage"
~~~

Đây là **số liệu giả định** để học cách viết báo cáo, không phải thống kê từ hệ thống thật. Luôn giải thích **mẫu số** và lý do các trạng thái chưa được thực thi.

## 20. Xử lý lỗi thường gặp khi phát lại chuỗi

### 20.1. Đăng nhập đã hết hạn

**Triệu chứng:** response của business endpoint giống HTML login; cookie test hết TTL. **Cách xử lý:** dừng, kiểm tra identity endpoint và tái tạo session/workflow theo thỏa thuận. Không tiếp tục đo lỗ hổng trên trang đăng nhập rồi quy cho business API.

### 20.2. Token hoặc version cũ

**Triệu chứng:** 403, 409 hoặc lỗi “invalid step”. **Cách xử lý:** kiểm tra nguồn response trước đó, token có rotate, draft có bị cập nhật bởi job khác không. Không tắt validation để tiếp tục scan.

### 20.3. Cookie thuộc sai host

**Triệu chứng:** login thành công trên browser nhưng API request không có cookie. **Cách xử lý:** kiểm tra domain/path/SameSite/Secure, redirect và liệu API dùng bearer token riêng. Không gửi credential thủ công sang host ngoài scope.

### 20.4. Cache hoặc load balancing

**Triệu chứng:** state lúc có lúc không. **Cách xử lý:** xác minh session store/distributed cache/TTL, instance affinity nếu thiết kế yêu cầu, và dùng correlation ID. Không kết luận bug bảo mật chỉ vì môi trường staging cấu hình thiếu dependency.

### 20.5. Tác vụ bất đồng bộ chưa hoàn tất

**Triệu chứng:** 202 Accepted nhưng bản ghi chưa xuất hiện. **Cách xử lý:** poll theo giới hạn, kiểm tra job ID và queue giả. Đừng phát lại thao tác khởi tạo ngay khi chưa biết job cũ đã thực hiện hay chưa.

### 20.6. Chuỗi test không độc lập

**Triệu chứng:** test chạy riêng đạt, chạy theo suite thất bại. **Cách xử lý:** tạo draft mới, account/job tách biệt, cleanup rõ, không chia sẻ one-time token giữa test cases. Kiểm tra thứ tự thực thi và side effects của test trước.

### 20.7. Script ZAP sửa quá nhiều request

**Triệu chứng:** hook chèn token/ID không đúng vào endpoint khác. **Cách xử lý:** lọc theo **method, path, role, context và workflow ID**, có unit test cho script và ghi số request được sửa. Không gửi một CSRF token duy nhất cho toàn bộ các service.

## 21. Quy trình triage một finding state-related

Giả sử ZAP hoặc test harness ghi nhận một response **200** khi gọi **/review** mà thiếu request **/details**.

1. **Xác định request/response và build:** đúng lab, đúng method, có cookie/role/CSRF không?
2. **Đọc trạng thái trước:** draft thật sự ở DRAFT, hay fixture đã được cập nhật bởi một run trước?
3. **Viết giả thuyết:** “Có thể chuyển DRAFT → REVIEW trái yêu cầu phải có DETAILS”.
4. **Tạo draft mới:** cùng user và fixture, không tái sử dụng ID cũ.
5. **Chạy đối chứng:** happy path DRAFT → DETAILS → REVIEW, kiểm tra trạng thái và summary.
6. **Thử negative hợp lệ:** bỏ DETAILS trên draft mới theo thỏa thuận, chỉ thay một biến là thứ tự bước.
7. **Kiểm tra tác động:** status HTTP, body và state thực trong database fixture; 200 có thể kèm thông báo lỗi.
8. **Đối chiếu code:** guard tại workflowService, authorization, version và validation; có framework/sự kiện nền không?
9. **Phân loại:** confirmed violation, FP có căn cứ, needs verification hoặc scan failure.
10. **Sửa và regression:** bảo đảm negative bị từ chối, happy path vẫn hoàn thành các bước được phép.

Nếu “lỗi” chỉ xuất hiện khi scanner dùng **một draft đã hoàn tất từ hôm trước**, phải viết rõ đó là **state drift** và tạo lại fixture trước khi kết luận.

## 22. Bài thực hành cuối bài

**Đề bài:** một API lab có luồng **đặt lịch tư vấn giả**:

~~~text
POST /lab/appointments/start            -> draftId, version=1, token
POST /lab/appointments/{id}/contact     -> version=2, token mới
POST /lab/appointments/{id}/slot        -> version=3, token mới
GET  /lab/appointments/{id}/preview     -> thông tin xem trước
POST /lab/appointments/{id}/confirm-mock -> chỉ ghi vào fake calendar
~~~

Hai user test A và B thuộc hai tài khoản khác nhau; không có email/đặt chỗ thật. Những hoạt động tạo/cập nhật fixture chỉ chạy trong môi trường cô lập; confirm-mock **bị loại khỏi crawler** và chỉ thực hiện trong ca test riêng đã được phê duyệt.

### Yêu cầu thực hiện

1. Vẽ state machine với **DRAFT, CONTACT, SLOT, PREVIEW, CONFIRMED** và **EXPIRED**; ghi tiền điều kiện của mọi transition.
2. Liệt kê những giá trị cần truyền: session, token, draftId, version, owner, idempotency key nếu hợp đồng sử dụng.
3. Dùng browser/API client đã proxy qua ZAP để ghi nhận một **happy path** đến **preview**, sau đó tạo test harness **không hardcode** token và draft ID.
4. Thiết kế tối thiểu bốn negative tests: bỏ qua CONTACT, version cũ, user B dùng draft A, session expired.
5. Xác minh mỗi test dùng fixture riêng và không gọi fake calendar nếu chưa được cấp quyền.
6. Chỉ ra một **false positive do state drift** và một lỗi bảo mật có thể được xác nhận, nêu bằng chứng cần thu.
7. Liên hệ Semgrep/CodeQL với code xử lý **authorize(), transition(), validateVersion()**; giải thích vì sao chỉ có trace SAST chưa xác minh được luồng runtime.
8. Thiết kế gate CI phân biệt **PASS/SECURITY_FAIL/WORKFLOW_PARTIAL/SCAN_FAILURE**.
9. Viết báo cáo coverage gồm số transition và vai trò đã test, bước chưa kiểm thử và cách cleanup.

### Mẫu bảng nghiệm thu

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Scope an toàn | Host lab, operation được phép, fake adapter và tài khoản test |
| Sơ đồ luồng | Mọi state, transition, precondition và side effect |
| Biến động | Nguồn của token/ID/version và vòng đời |
| Happy path | Request/response đã che credential và assertion trạng thái |
| Negative tests | Ca bỏ bước, sai phiên bản, sai user, hết hạn |
| Session hợp lệ | Identity/role check trong suốt run |
| ZAP phù hợp | Chỉ scan phần scope, có bằng chứng request sequence |
| Kết hợp SAST | Điểm guard/source/sink trong code, giới hạn phân tích |
| CI và cleanup | Gate chính xác, reset dữ liệu, revoke session |
| Kết luận | TP/FP/needs verification/coverage gap rõ ràng |

## 23. Câu hỏi ôn tập và đáp án gợi ý

**Câu 1.** Vì sao giữ cookie đúng chưa đủ để một request chuyển workflow sang bước REVIEW được chấp nhận?

**Câu 2.** Tại sao không nên phát lại một request POST từ file HAR cũ trong CI mà không tạo draft mới?

**Câu 3.** Khi gặp HTTP 409, có thể tự kết luận “vulnerability” hoặc “CSRF protected” không?

**Câu 4.** Một GET trả 202 và jobId. Có thể coi job đã hoàn thành và bắt đầu lại thao tác không?

**Câu 5.** Một workflow có idempotency key. Có thể dùng một key duy nhất cho mọi thao tác mới không?

**Câu 6.** Nếu test dùng một test-only session đã được cấp sẵn, điều gì chưa được chứng minh về luồng MFA/SSO?

**Câu 7.** ZAP có thể tự hiểu mọi state transition và token một lần khi đã có HTTP history không?

**Câu 8.** Vì sao test user B sử dụng draft của A cần cả fixture và kiểm tra identity đúng?

**Câu 9.** Một script ZAP chèn CSRF token vào tất cả POST có thể tạo vấn đề gì?

**Câu 10.** Một lần quét không có finding nhưng chỉ thực thi được 5/12 transitions. Nên báo cáo thế nào?

**Câu 11.** Vì sao một response HTTP lỗi không chứng minh backend chưa tạo side effect?

**Câu 12.** Semgrep/CodeQL tìm thấy guard authorize() ở controller. Có đủ để kết luận luồng nhiều bước đã phân quyền đúng không?

### Đáp án gợi ý

1. Cần state nghiệp vụ đúng, owner/tenant, version, CSRF/step token và điều kiện hợp lệ của transition, tùy hợp đồng.
2. ID và token có thể hết hạn, đã tiêu thụ hoặc draft đã thay đổi; phải dùng fixture mới, giá trị được lấy động.
3. Không. 409 có thể là version conflict/duplicate operation; cần ngữ cảnh và đối chứng.
4. Không. 202 thường chỉ cho biết yêu cầu được chấp nhận xử lý; kiểm tra job theo policy trước khi quyết định retry.
5. Không. Key có scope/vòng đời theo operation; retry cùng thao tác khác với thao tác mới.
6. Chưa chứng minh handshake/flow MFA/SSO thực sự được thực thi trong run, nếu sử dụng session đã xác thực.
7. Không. Cần mô hình dependency, script/add-on hoặc harness được kiểm thử, tùy tính năng phiên bản ZAP.
8. Nếu session thuộc sai user hoặc draft không thuộc A, một response có thể bị diễn giải sai thành BOLA hoặc FP.
9. Dùng sai token theo session/operation, che mất negative test hoặc gửi credential sai context; phải lọc theo method/path/workflow.
10. Ghi **PARTIAL**, 5 transitions đã có assertion, 7 chưa test, lý do và hành động tiếp theo; không ghi full pass.
11. Tác vụ có thể đã ghi dữ liệu/enqueue event trước lỗi hoặc timeout; cần quan sát fake adapter và state.
12. Chưa. Phải xem implementation, mọi đường gọi, quyền thực tế và kiểm chứng runtime bằng các actor/fixture.

**Ghi nhớ:** DAST cho luồng nhiều bước phải duy trì **đúng danh tính → đúng session → đúng workflow ID → đúng token/version → đúng transition → đúng bằng chứng sau bước**, đồng thời ghi rõ tình trạng hết hạn, retry, side effect và phạm vi được phép. ZAP thu thập và hỗ trợ kiểm tra traffic; Semgrep/CodeQL hỗ trợ phân tích guard/luồng dữ liệu; test harness với dữ liệu giả giúp kiểm chứng logic. Một báo cáo **không có alert** chỉ có ý nghĩa khi các bước cần thiết **thực sự được thực thi và xác minh**.
