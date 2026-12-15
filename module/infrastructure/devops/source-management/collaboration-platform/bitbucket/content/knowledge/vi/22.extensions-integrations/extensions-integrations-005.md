# Kết nối ứng dụng bằng OAuth và quản lý quyền đã cấp

Một nhóm phát triển có thể kết nối **Bitbucket Cloud** với dashboard chất lượng mã, công cụ quản lý issue, dịch vụ nhận sự kiện pull request (PR), hệ thống thống kê code review hoặc ứng dụng nội bộ. Thay vì yêu cầu người dùng đưa mật khẩu Bitbucket cho ứng dụng, **OAuth 2.0** cho phép ứng dụng xin quyền truy cập có giới hạn, nhận token và gọi REST API trong phạm vi đã được cho phép.

Tuy nhiên, OAuth không đồng nghĩa “ứng dụng được tin cậy hoàn toàn”. Một OAuth consumer cấu hình quá nhiều scopes, một client secret bị lộ hoặc một ứng dụng được cấp phép rồi không còn ai quản lý đều có thể trở thành rủi ro với mã nguồn, branch, PR, webhook và dữ liệu trong workspace. Bài học này hướng dẫn **đăng ký OAuth consumer, kết nối ứng dụng, giới hạn scope, kiểm tra quyền thực tế, quản lý access/refresh token và thu hồi sự ủy quyền**.

Bài thuộc chương **Tích hợp mở rộng** trong mô-đun **`COLLABORATION_BITBUCKET`**: học cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, PR, code review, merge checks, Pipelines, webhook, runner và bảo mật.

> **Phạm vi:** Tập trung vào **Bitbucket Cloud OAuth 2.0** và REST API 2.0. Không áp dụng nguyên xi đường dẫn hoặc grant flow cho **Bitbucket Data Center**, Jira/Confluence Cloud OAuth hoặc một sản phẩm khác. Các domain `app.example.org`, repository `payments-api`, user, scope và callback bên dưới chỉ để minh họa. Atlassian đã thay đổi cơ chế OAuth trong **tháng 5/2026**; dùng tài liệu Developer hiện hành, không tái sử dụng tutorial cũ về implicit/password flow.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **OAuth consumer**, **client ID/key**, **client secret**, **authorization code**, **access token**, **refresh token** và **user authorization**.
2. Chọn đúng **Authorization Code (3-legged OAuth)** khi ứng dụng hành động thay mặt người dùng, so với **Client Credentials** khi cần ứng dụng tự thực thi theo danh tính app.
3. Đăng ký consumer ở workspace, đặt callback URL và chọn scopes tối thiểu.
4. Giải thích việc OAuth scope **không tự nâng quyền** người cấp phép trên repository hay workspace.
5. Thực hiện luồng đăng nhập/đồng ý: chuyển hướng người dùng, nhận code, đổi token và gọi API bằng Bearer header.
6. Xử lý **access token hết hạn, refresh token xoay vòng** và các request refresh đồng thời.
7. Phân biệt OAuth scopes truyền thống của Bitbucket Cloud với **granular scopes** dành cho Atlassian API tokens hoặc Forge.
8. Xem ứng dụng nào đã được cho phép và **revoke App authorization** ở tài khoản cá nhân.
9. Quản trị, đổi secret hoặc **xóa OAuth consumer** khi ngừng dùng hay gặp sự cố, hiểu tác động đến các token liên quan.
10. Kiểm thử quyền, callback, trạng thái 401/403, HTTPS, CSRF, logs và quy trình thu hồi cho tích hợp production.

## 2. OAuth là cơ chế ủy quyền, không phải chia sẻ mật khẩu

Ví dụ dashboard nội bộ **PR Review Metrics** cần đọc danh sách PR trong repository `acme-engineering/payments-api`. Phương án sai là yêu cầu mỗi developer nhập password Bitbucket vào dashboard và lưu lâu dài trong database. Phương án OAuth:

1. Dashboard đăng ký một **OAuth consumer** trong Bitbucket workspace.
2. Người dùng bấm **Connect Bitbucket**.
3. Trình duyệt chuyển đến trang cấp quyền của Bitbucket.
4. Người dùng xem ứng dụng và phạm vi quyền rồi chấp thuận.
5. Bitbucket trả **authorization code** về callback đã đăng ký.
6. Backend của dashboard đổi code lấy **access token** và **refresh token**.
7. Dashboard gọi Bitbucket REST API với access token để đọc PR trong phạm vi có quyền.
8. Người dùng hoặc quản trị viên có thể ngừng ủy quyền, thu hồi credential hoặc xóa consumer tùy vai trò.

~~~mermaid
sequenceDiagram
    participant U as "Người dùng"
    participant A as "Ứng dụng PR Review Metrics"
    participant O as "Bitbucket OAuth"
    participant B as "Bitbucket REST API"
    U->>A: "Connect Bitbucket"
    A-->>U: "Chuyển hướng sang authorize"
    U->>O: "Đăng nhập và chấp thuận quyền"
    O-->>U: "Redirect tới callback với code"
    U->>A: "Callback code + state"
    A->>O: "Đổi code lấy access/refresh token"
    O-->>A: "Token"
    A->>B: "GET pullrequests + Bearer access token"
    B-->>A: "PR theo scope/quyền thực"
    A-->>U: "Dashboard kết quả"
~~~

**Ranh giới quan trọng:** Token do Bitbucket cấp không phải mật khẩu đăng nhập web. Nó vẫn là **bearer credential có thể bị lạm dụng khi lộ**, nên phải giữ kín và bảo vệ vòng đời của nó.

## 3. Các thực thể trong OAuth

| Thuật ngữ | Được tạo/quản lý ở đâu? | Ý nghĩa |
| --- | --- | --- |
| **Resource owner** | Người dùng Bitbucket trong luồng 3LO. | Người chấp thuận để ứng dụng hành động trong phạm vi được phép. |
| **OAuth consumer/client** | Workspace Settings → OAuth consumers. | Định danh ứng dụng và cấu hình scopes/callback. |
| **Client ID / consumer key** | Được tạo khi đăng ký consumer. | Định danh ứng dụng; tự nó không phải secret. |
| **Client secret** | Bitbucket cung cấp khi tạo consumer. | Bí mật xác thực ứng dụng tại token endpoint; chỉ giữ ở backend. |
| **Redirect/callback URL** | Cấu hình trong consumer. | Đích Bitbucket trả người dùng về sau khi ủy quyền. |
| **Authorization code** | Trả về callback trong Authorization Code flow. | Mã ngắn hạn để backend đổi lấy token, không phải access token. |
| **Access token** | OAuth token endpoint. | Credential gửi đến REST API trong Authorization header. |
| **Refresh token** | Token response khi flow hỗ trợ. | Xin access token mới mà không cần người dùng chấp thuận lại ngay. |
| **Scope** | Cấu hình trên consumer. | Giới hạn loại thao tác API mà app có thể thực hiện. |
| **App authorization/grant** | Người dùng chấp thuận tại Bitbucket. | Quyền người dùng đã trao cho ứng dụng, có thể revoke. |
| **Repository permissions** | Workspace/project/repository settings. | Quyền thực tế của người dùng/tài nguyên, vẫn giới hạn API. |

### 3.1. Hai lớp quyền: scope và quyền của người dùng

Giả sử dashboard yêu cầu scope `pullrequest`, nhưng user không có quyền vào một private repository khác. **Scope `pullrequest` không giúp dashboard đọc private PR mà user không được xem**. Ngược lại, người dùng có quyền quản trị repo nhưng consumer chỉ được cấp scope đọc PR thì dashboard không tự có quyền chỉnh branch restrictions.

Trong luồng 3LO, quyền thực tế thường là **giao của quyền token/consumer và quyền người dùng cấp phép**, kết hợp các policy của endpoint.

~~~text
Quyền có thể sử dụng = Quyền consumer/token
                   ∩ Quyền danh tính được ủy quyền
                   ∩ Chính sách của tài nguyên/endpoint
~~~

Đây là mô hình tư duy, không phải công thức kỹ thuật Bitbucket trả về. Khi cần quyết định chính xác, xem **Scopes** của REST operation và thực hiện kiểm thử bằng danh tính có quyền phù hợp.

## 4. Khi nào dùng 3LO, Client Credentials, API token, OIDC?

| Trường hợp | Cơ chế phù hợp | Vì sao |
| --- | --- | --- |
| Dashboard hiển thị PR theo quyền mỗi người đăng nhập | **OAuth Authorization Code (3LO)** | Người dùng chấp thuận app; kết quả gắn quyền user. |
| Backend integration tự vận hành không đại diện user cụ thể | **OAuth Client Credentials** nếu hợp đồng hỗ trợ | Token đại diện app/consumer owner, không phải từng user. |
| Script quản trị đơn giản hoặc công cụ cá nhân đã được duyệt | **Atlassian API token** với scopes thích hợp | Không cần tương tác cấp quyền 3LO, nhưng token gắn danh tính cá nhân. |
| CI bot chỉ cần một repository, không cần thay mặt user | **Repository access token** nếu endpoint hỗ trợ | Giảm phạm vi xuống repo/tài nguyên. |
| Pipelines cần nhận credential cloud deployment tạm thời | **Pipelines OIDC**, không phải OAuth consumer thông thường | Workload identity từ CI được resource server xác minh theo issuer/audience/subject. |
| Forge extension mới trên Atlassian Cloud | **Forge authentication model** | Forge là nền tảng extension được Atlassian ưu tiên hiện nay. |

**Không chọn Client Credentials chỉ để bỏ qua bước người dùng chấp thuận** nếu nghiệp vụ thật sự cần hành động theo từng user. Theo thay đổi có hiệu lực từ tháng **5/2026**, client-credentials token được xác thực như **app_user**; với consumer thuộc personal workspace, phạm vi tài nguyên có giới hạn theo owning workspace. Không mặc nhiên coi nó là token quản trị toàn bộ Bitbucket.

### 4.1. Phân biệt Connect và Forge

Atlassian thông báo **Bitbucket Connect** đang được loại bỏ dần; từ **02/02/2026**, app Connect mới không còn được đăng ký hoặc cài vào workspace. **Forge** là nền tảng được ưu tiên cho extension mới. Bài này vẫn hướng dẫn **OAuth consumer** vì đây là cơ chế tích hợp REST riêng và có thể gặp trong các hệ thống đang vận hành.

Không lấy ví dụ trao đổi JWT của Connect app cũ rồi coi đó là cách mặc định để phát triển tích hợp mới. Với Forge, quyền/ứng dụng và managed auth có hợp đồng riêng.

Nguồn: [Atlassian — OAuth consumer module / Connect lifecycle](https://developer.atlassian.com/cloud/bitbucket/modules/oauth-consumer/) và [Integrating with Bitbucket Cloud](https://developer.atlassian.com/cloud/bitbucket/).

## 5. Đăng ký OAuth consumer trong workspace

Theo hướng dẫn Bitbucket Cloud:

1. Đăng nhập tài khoản có quyền quản lý consumer của workspace.
2. Mở workspace cần tích hợp, ví dụ `acme-engineering`.
3. Vào **Workspace settings → Apps and features → OAuth consumers**.
4. Chọn **Add consumer**.
5. Điền **Name** (ví dụ `PR Review Metrics`) và **Description** rõ chức năng, owner.
6. Điền **Callback URL** HTTPS của backend, ví dụ `https://app.example.org/oauth/bitbucket/callback`.
7. Chọn những **Permissions/Scopes tối thiểu** consumer cần sử dụng.
8. Lưu cấu hình, sau đó ghi nhận **Key/Client ID** và **Secret** an toàn.
9. Lưu bản ghi inventory: workspace, app owner, callback, scopes, nơi lưu secret, ngày rà soát và quy trình thu hồi.
10. Kiểm thử bằng workspace/repository thử nghiệm trước khi mời người dùng production cấp quyền.

**Mục tiêu của Description:** giúp người dùng nhận ra vì sao ứng dụng muốn đọc repository hoặc PR. Một ứng dụng không có owner hoặc scope không giải thích được nên được xem xét lại trước khi cấp quyền.

### 5.1. Callback URL là ranh giới bảo mật

Callback ví dụ:

~~~text
https://app.example.org/oauth/bitbucket/callback
~~~

Các nguyên tắc:
- Dùng **HTTPS** ngoài môi trường phát triển cục bộ được phê duyệt.
- Đăng ký host và path rõ ràng; không cho người gửi request tự thay callback bằng URL tùy ý.
- Theo tài liệu Bitbucket, callback trong request nếu cung cấp phải nằm dưới callback đã đăng ký theo quy tắc của consumer; phía ứng dụng vẫn nên áp dụng **allowlist khớp chính xác** cho redirect mục tiêu.
- Không tạo **open redirect** từ callback sang URL tùy ý do query parameter điều khiển.
- Không gửi authorization code vào analytics URL, third-party scripts hoặc log không cần thiết.
- Dùng mã `state` để liên kết yêu cầu cấp quyền với phiên người dùng đã khởi tạo.
- Với OAuth client chạy ở browser/mobile, không đưa client secret vào frontend; chỉ sử dụng flow thực sự được Bitbucket hỗ trợ và theo hướng dẫn bảo mật cập nhật.

### 5.2. Chọn môi trường consumer tách biệt

| Consumer | Callback | Scopes đề xuất | Mục tiêu |
| --- | --- | --- | --- |
| `pr-metrics-test` | `https://staging.app.example.org/oauth/bitbucket/callback` | Đọc PR, có thể thêm quyền đọc user khi cần. | Kiểm thử phát triển. |
| `pr-metrics-prod` | `https://app.example.org/oauth/bitbucket/callback` | Scope đọc PR tối thiểu. | Ứng dụng production. |
| `pr-commenter-prod` | Callback riêng của dịch vụ commenter. | Scope cần cho comment theo API hiện hành. | Bình luận PR có kiểm soát. |

Không dùng một consumer production với secret giống ở laptop developer, staging và production. Nếu môi trường test bị xâm phạm thì chỉ nên ảnh hưởng consumer test.

Nguồn: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/).

## 6. Chọn scopes tối thiểu và hiểu hệ quả

Bitbucket Cloud có **OAuth scopes truyền thống** như `repository`, `repository:write`, `pullrequest`, `pullrequest:write`, `webhook`, `pipeline`. Chúng **khác** các granular scopes dành cho API tokens hoặc Forge như `read:repository:bitbucket` hoặc `read:pullrequest:bitbucket`.

### 6.1. Ma trận nghiệp vụ và OAuth scopes

| Nhu cầu tích hợp | OAuth scope thường cần | Cần lưu ý |
| --- | --- | --- |
| Đọc source/repo metadata | `repository` | Rất nhạy cảm với repo private; không cấp nếu chỉ cần PR. |
| Đọc danh sách PR và bình luận/task theo API | `pullrequest` | Scope này ngầm gồm quyền đọc repo đích theo tài liệu OAuth cũ; vẫn chịu quyền user. |
| Tạo/merge/decline PR | `pullrequest:write` | Scope ghi rộng; ngầm có các quyền khác theo mô tả OAuth. |
| Push code qua HTTPS | `repository:write` | Ngầm có `repository`; không cấp cho dashboard chỉ xem. |
| Thao tác quản trị repository | `repository:admin` | Không tự ngầm có read/write source; có thể điều chỉnh quyền rất nhạy cảm. |
| Xem và quản lý webhooks | `webhook` cùng scope tài nguyên/sự kiện khi API yêu cầu | Có quyền đọc/cấu hình subscriptions; tránh cấp nếu không dùng. |
| Đọc thông tin account cần thiết | `account` hoặc `email` theo endpoint | Đây là dữ liệu cá nhân; xin đúng trường cần thiết. |
| Thao tác Pipelines | `pipeline` hoặc `pipeline:write` theo operation | Không cấp cho app chỉ hiển thị PR. |
| Quản lý runner hoặc pipeline variables | Scope riêng theo API | Rủi ro truy cập CI secrets/infrastructure; review đặc biệt. |

**Điểm dễ nhầm:**
- Scope **`repository`** không tự cấp quyền đọc **pull requests API**; API có scope `pullrequest` riêng.
- Scope **`pullrequest:write`** mang những khả năng thay đổi/merge, không dành cho mọi integration đọc PR.
- Scope **`repository:admin`** là đặc quyền quản trị rất mạnh; không cần cho việc clone.
- Scope **`webhook`** có thể cho phép xem subscription, nhưng thao tác tạo webhook cho event loại nào có thể cần **thêm scope tài nguyên tương ứng**.
- Khi thiếu scope sẽ xuất hiện lỗi API; không sửa bằng cách bật **tất cả** scopes mà không có đánh giá.

Nguồn: [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/).

### 6.2. Scope được cấu hình ở consumer, không tùy ý giảm khi xin token

Đây là khác biệt quan trọng của Bitbucket OAuth:
- Scope được xác định tại **OAuth consumer**.
- Gửi tham số `scope` ở một lần OAuth grant **không làm token chỉ có tập con** nếu consumer đã được cấu hình nhiều scopes hơn.
- Nếu yêu cầu thêm scope ngoài consumer, Bitbucket có thể từ chối.
- Đừng viết ứng dụng giả định “lần này chỉ xin `pullrequest`” là đủ để thu hẹp consumer vốn có `repository:admin`.

**Hệ quả kiến trúc:** Muốn tách app đọc PR và app sửa webhook, hãy cân nhắc **hai consumers khác nhau** với scopes riêng, thay vì một consumer có mọi quyền rồi dựa vào tham số `scope` của từng lần login.

### 6.3. Mẫu quyết định trước khi thêm scope

Trước khi nâng scope, ghi lại:
1. Chức năng người dùng thực sự cần.
2. REST endpoint sẽ gọi.
3. Scope yêu cầu trong tài liệu endpoint.
4. Phạm vi ảnh hưởng nếu token bị lấy cắp.
5. Những users có thể cấp phép; có tài khoản admin nào cần tránh dùng?
6. Kế hoạch review, kiểm thử âm và rollback.

Scope phải theo **nghiệp vụ**, không theo danh sách “có thể dùng trong tương lai”.

## 7. Authorization Code Grant: người dùng cấp quyền

### 7.1. Bước 1 — Chuyển người dùng đến authorize endpoint

Bitbucket OAuth endpoint:

~~~text
https://bitbucket.org/site/oauth2/authorize
~~~

Một URL ví dụ (placeholder chưa thay, không dùng nguyên văn):

~~~text
https://bitbucket.org/site/oauth2/authorize?client_id=CLIENT_KEY&response_type=code&state=UNGUESSABLE_STATE
~~~

Trong ứng dụng thực:
1. Backend tạo chuỗi `state` ngẫu nhiên có đủ entropy, gắn với **phiên người dùng đã bắt đầu kết nối**.
2. Lưu state ở session store có TTL ngắn, đánh dấu **single-use**.
3. Sinh redirect URL theo consumer key đã cấu hình.
4. Người dùng được đưa đến trang Bitbucket để xem quyền và chấp thuận.
5. Không cho phép caller tùy ý thay client ID, redirect destination hoặc scope từ query chưa xác minh.

**`state` là chống CSRF/cross-account connection:** callback từ lần cấp quyền của user khác không được ghép nhầm vào phiên hiện tại.

### 7.2. Bước 2 — Callback nhận code

Callback minh họa:

~~~text
https://app.example.org/oauth/bitbucket/callback?code=AUTHORIZATION_CODE&state=UNGUESSABLE_STATE
~~~

Backend cần:
- Kiểm tra `state` được tạo cho đúng user session, chưa hết hạn và chưa dùng.
- Phân biệt callback thành công với callback bị từ chối/đưa về lỗi OAuth.
- Xử lý `code` như giá trị nhạy cảm, **không log**.
- Không truyền code xuống frontend analytics, query tracking hoặc redirect bên ngoài.
- Chỉ chấp nhận callback tại endpoint HTTPS đã đăng ký.
- Đánh dấu state đã tiêu thụ khi token exchange hoàn tất hoặc khi quyết định từ chối.

### 7.3. Bước 3 — Đổi code lấy token ở backend

Token endpoint:

~~~text
https://bitbucket.org/site/oauth2/access_token
~~~

Theo tài liệu Atlassian, backend gửi **HTTP POST** với client ID/secret xác thực client và form body:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE
~~~

Đây là **minh họa wire format**, không phải request có thể gửi nguyên văn. Client secret phải nằm ở **backend/secret manager**, không trong URL, JavaScript frontend hoặc app mobile. Sử dụng thư viện OAuth đáng tin và truyền client credential bằng cơ chế HTTP client không in ra CLI arguments hoặc debug logs.

Ví dụ dạng `curl` đơn giản để học cú pháp, không dùng trong log CI:

~~~bash
# OAUTH_CLIENT_ID/OAUTH_CLIENT_SECRET được cấp từ secret manager.
# OAUTH_AUTH_CODE là mã vừa nhận tại backend callback.
curl --fail --show-error --silent \
  --request POST \
  --url "https://bitbucket.org/site/oauth2/access_token" \
  --user "$OAUTH_CLIENT_ID:$OAUTH_CLIENT_SECRET" \
  --data-urlencode "grant_type=authorization_code" \
  --data-urlencode "code=$OAUTH_AUTH_CODE"
~~~

**Cảnh báo:** `curl --user` có thể làm credential xuất hiện trong process arguments hoặc công cụ quan sát trên một số môi trường. Đây là ví dụ cú pháp; trong production ưu tiên SDK/HTTP client bảo vệ secret, tránh shell tracing, command history và log token response. Nếu phải chạy CLI, sử dụng runner cô lập, secret file/credential helper phù hợp và không in response.

### 7.4. Bước 4 — Gọi REST API bằng Bearer

Sau khi backend lưu access token an toàn:

~~~http
GET /2.0/repositories/acme-engineering/payments-api/pullrequests HTTP/1.1
Host: api.bitbucket.org
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
~~~

Hoặc bằng curl với token lấy từ credential store:

~~~bash
curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api/pullrequests" \
  --header "Authorization: Bearer $OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

**Quy định hiện hành từ 04/05/2026:**
- Gửi OAuth-protected API calls tới **`https://api.bitbucket.org`**.
- Access token phải nằm trong **`Authorization: Bearer` header**.
- Không truyền OAuth access token qua URL query parameter hoặc form body.
- Hai endpoint trên `bitbucket.org/site/oauth2/...` vẫn dùng cho **authorization và token exchange**; đừng nhầm chúng với REST API hostname.

Nguồn: [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/) và [OAuth & API authentication changes 2026](https://community.developer.atlassian.com/t/oauth-2-0-and-api-authentication-changes-for-bitbucket-cloud/99003).

## 8. Token lifecycle: hết hạn và refresh token rotation

### 8.1. Access token ngắn hạn

Theo tài liệu Bitbucket Cloud REST API Developer cập nhật, OAuth access token thường **hết hạn sau khoảng một giờ**. Khi hết hạn, REST API có thể trả `401 Unauthorized`. Không dùng thông tin cũ “hai giờ” từ một số trang hỗ trợ chưa được cập nhật làm giá trị cố định trong code. Luôn đọc `expires_in` của token response và trừ một biên an toàn trước khi token hết hạn.

Ví dụ response rút gọn:

~~~json
{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "bearer",
  "expires_in": 3600,
  "refresh_token": "REFRESH_TOKEN_PLACEHOLDER",
  "scope": "pullrequest"
}
~~~

Ví dụ này chỉ mô tả cấu trúc, không phải token thật. **Không dựa vào việc decode access token rồi đọc `scope` claim như một hợp đồng ổn định.** Atlassian thông báo ngày **10/12/2026** rằng cách thể hiện scopes trong token có thể thay đổi, có thể được encode thành opaque claim; nếu cần xác minh quyền, dùng API introspection/metadata được Atlassian hỗ trợ hoặc xử lý lỗi của endpoint, không tự parse token layout không công bố.

### 8.2. Refresh token cũng phải được quản lý như secret

Token endpoint hỗ trợ:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN
~~~

Quy tắc quan trọng theo tài liệu:
- Kết quả của `authorization_code` grant thường gồm refresh token.
- Khi dùng refresh token để lấy access token mới, Bitbucket cấp **refresh token mới**.
- Refresh token cũ sẽ hết hiệu lực sau một khoảng ngắn và **không nên tái sử dụng**.
- Refresh token **không được sử dụng trong ba tháng** có thể hết hạn, buộc user làm lại authorization flow.
- `client_credentials` từ thay đổi tháng 5/2026 **không cấp refresh token**; cần xin access token mới theo client credentials khi hết hạn.

### 8.3. Tránh refresh đồng thời

Một lỗi điển hình:

~~~text
10:00 User dashboard có access token gần hết hạn.
10:01 Worker A dùng refresh_token_1 --> nhận access_token_2 + refresh_token_2.
10:01 Worker B cũng dùng refresh_token_1 --> có thể thất bại vì rotation.
10:02 Worker A ghi token mới, Worker B ghi đè bản cũ hoặc báo lỗi liên tục.
~~~

Thiết kế phù hợp:
1. Lưu token theo **connection ID của người dùng + consumer**, mã hóa tại nơi lưu trữ.
2. Với mỗi connection, chỉ **một refresh operation** được chạy tại một thời điểm (lock/single-flight).
3. Lưu **access token mới và refresh token mới một cách nguyên tử**.
4. Dùng version/compare-and-swap để tránh worker cũ ghi đè bản mới.
5. Nếu đã có token mới do worker khác, dùng token mới thay vì retry refresh token cũ.
6. Nếu refresh thất bại do revocation/expiration, đánh dấu connection cần **re-authorize**, không lặp vô hạn.
7. Không giữ refresh token trong browser localStorage, log, trace hoặc CI artifacts.

### 8.4. Xử lý 401/403 có kiểm soát

| Lỗi | Có thể do | Cách xử lý |
| --- | --- | --- |
| **401** sau một thời gian | Access token hết hạn. | Thử refresh một lần theo flow, lưu token xoay vòng, gửi lại GET an toàn. |
| **401** sau refresh | Refresh token hết hạn, grant bị thu hồi hoặc token invalid. | Ngừng retry, yêu cầu người dùng kết nối lại. |
| **403** khi đọc private repo | User không có repo permission hoặc consumer thiếu scope. | Kiểm tra quyền user và scope của consumer, không tự tăng admin. |
| **403** khi tạo/merge PR | App chỉ có quyền đọc hoặc branch/merge checks chặn. | Đọc API scope và chính sách merge, không bypass. |
| **400 invalid_grant** | Code đã dùng/hết hạn, refresh token cũ hoặc callback/flow sai. | Làm flow mới; kiểm tra clock, state, storage và rotation. |
| **429** | Quá quota resource/client/user. | Backoff có jitter, giảm polling, cache và webhook. |
| **5xx/timeout** | Sự cố mạng/server. | Retry có giới hạn cho request an toàn, đối soát thao tác ghi. |

**Không refresh mọi 403**. Nếu quyền repo bị thu hồi hoặc scope thiếu, access token mới từ cùng consumer vẫn không làm xuất hiện quyền đó.

## 9. Client Credentials Grant không thay người dùng chấp thuận

Client Credentials Grant nhận token cho ứng dụng/consumer, **không đại diện một end user đang tương tác**.

Request minh họa:

~~~http
POST /site/oauth2/access_token HTTP/1.1
Host: bitbucket.org
Authorization: Basic <base64(client_id:client_secret)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
~~~

Ví dụ giả định:
- Một backend tích hợp được workspace phê duyệt cần đồng bộ metadata theo lịch.
- Consumer có scope đủ và owner được xác minh.
- Ứng dụng xin token khi cần, gọi API, hết hạn thì xin token mới.
- Không dùng grant này để giả mạo user vừa nhấn nút approval.

Những thay đổi có hiệu lực tháng 5/2026:
- Token từ **client_credentials** không đi kèm **refresh token**.
- API thực thi theo **app_user** thay vì giả định một user tự nhiên.
- Với consumer thuộc **personal workspace**, truy cập bị giới hạn vào dữ liệu trong workspace sở hữu.
- OAuth access token vẫn phải gửi bằng Bearer header tới `api.bitbucket.org`.

Cần kiểm tra quyền thực tế của app_user/consumer trên repository, workspace và endpoint. **Không mặc định OAuth consumer được quyền truy cập tất cả tài nguyên của mọi workspace** chỉ vì đã đăng ký.

## 10. Xem và thu hồi quyền ứng dụng mà người dùng đã cấp

Một rủi ro thường bị bỏ qua: người dùng từng chấp thuận ứng dụng phục vụ dự án cũ, nhưng ứng dụng vẫn còn trong danh sách authorization dù không ai sử dụng.

### 10.1. Người dùng quản lý App authorizations

Theo hướng dẫn Bitbucket Cloud:
1. Đăng nhập tại `https://bitbucket.org` bằng đúng tài khoản đã cấp quyền.
2. Mở **Personal Bitbucket Settings** (giao diện có thể đổi vị trí theo thời điểm).
3. Chọn **App authorizations**.
4. Xem tên những ứng dụng đã được chấp thuận.
5. Đối chiếu app với owner, mục đích và scopes/phạm vi được hiển thị.
6. Với app không còn cần hoặc không nhận diện được, chọn **Revoke**.
7. Xác nhận thu hồi, sau đó kiểm tra ứng dụng không còn truy cập tài nguyên với grant đó.
8. Nếu ứng dụng đang dùng ở quy trình quan trọng, báo owner để họ xử lý kết nối lại nếu cần.

Đường dẫn trực tiếp được Atlassian công bố:

~~~text
https://bitbucket.org/account/settings/app-authorizations/
~~~

**Revoke App authorization** là thao tác từ phía **người dùng** đối với sự ủy quyền của họ. Nó không có nghĩa người dùng được xóa cả consumer khỏi workspace hoặc được quyền thu hồi token của mọi user.

Nguồn: [Atlassian — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/).

### 10.2. Những dấu hiệu cần thu hồi

- Ứng dụng không còn được dùng hoặc dự án ngừng hoạt động.
- Không xác định được app owner hoặc nhà cung cấp.
- App yêu cầu repository admin/write, nhưng nghiệp vụ hiện nay chỉ cần đọc.
- Có nghi vấn client secret hoặc refresh token bị lộ.
- Người dùng không muốn ứng dụng tiếp tục hành động thay mình.
- Một ứng dụng bị thay đổi operator/domain hoặc chính sách dữ liệu mà chưa được review lại.
- Có phát hiện API calls bất thường, PR comments hoặc webhook lạ có thể liên quan app.

Không chờ đến khi có vụ việc mới rà soát quyền đã cấp. Nên có lịch **định kỳ kiểm kê** các kết nối còn hoạt động.

## 11. Quản trị OAuth consumers ở workspace

Người dùng có thể revoke grant cá nhân; **workspace admin/owner đủ quyền** quản lý consumer của workspace.

### 11.1. Kiểm kê những consumer còn tồn tại

Ở **Workspace settings → Apps and features → OAuth consumers**, với mỗi consumer nên lưu:

| Trường kiểm kê | Ví dụ | Mục đích |
| --- | --- | --- |
| Consumer name | `pr-review-metrics-prod` | Dễ nhận diện owner. |
| Workspace | `acme-engineering` | Đúng phạm vi tạo consumer. |
| App owner | Platform Integrations | Người chịu trách nhiệm kỹ thuật. |
| Business owner | Engineering Productivity | Người xác nhận nhu cầu còn tồn tại. |
| Callback | `https://app.example.org/oauth/bitbucket/callback` | Ngăn redirect tới host lạ. |
| OAuth scopes | `pullrequest` | Đánh giá least privilege. |
| Storage/rotation owner | Secret manager, integration team | Quản lý client secret. |
| Users/connections | Theo danh sách nội bộ được phép | Đánh giá số người còn phụ thuộc. |
| Chức năng | Dashboard đọc PR | Quy chiếu scope với mục tiêu. |
| Review date | Theo lịch nội bộ | Rà soát và thu hồi đúng kỳ. |

**Không lưu client secret trong bảng inventory.** Chỉ lưu tên vị trí secret, thông tin hết hạn/rotation và người chịu trách nhiệm.

### 11.2. Đổi scope và thay đổi consumer là thay đổi bảo mật

Khi một app muốn thêm `repository:write` hoặc `webhook`:
1. Yêu cầu thay đổi nêu rõ endpoint và lý do.
2. Đánh giá phạm vi user đã cấp quyền, tài nguyên có thể bị ảnh hưởng.
3. Cân nhắc tạo **consumer mới ít quyền** chỉ phục vụ chức năng cần thiết.
4. Kiểm thử ở môi trường staging/repository thử.
5. Xác minh consent/reauthorization cần thực hiện theo thực tế Bitbucket.
6. Ghi lại PR/changelog, người phê duyệt, rollback và ngày rà soát lại.
7. Không “thêm tất cả scopes cho khỏi lỗi 403”.

Nếu consumer được nhiều ứng dụng dùng chung, thêm scope cho một chức năng có thể **mở rộng quyền của những chức năng khác**. Đây là lý do nên tách consumer theo mục đích và mức tin cậy.

### 11.3. Xóa OAuth consumer khi ngừng sử dụng

Tài liệu Atlassian:
1. Mở workspace đã tạo consumer.
2. Đi đến **Workspace settings → OAuth consumers**.
3. Tìm đúng consumer.
4. Chọn **Delete** từ menu hành động và xác nhận.

**Xóa consumer cũng loại bỏ các token liên kết với consumer đó**. Hệ quả là tất cả user integrations/app workflows đang dùng consumer này có thể mất quyền truy cập. Cần:
- Kiểm tra consumer có còn được dùng trong production không.
- Thông báo owner/nhóm liên quan trước khi xóa theo chính sách.
- Kiểm tra không có consumer khác dùng chung secret hoặc callback một cách mập mờ.
- Nếu nghi ngờ bị lộ credential, ưu tiên phản ứng bảo mật; không chờ quy trình thay đổi thông thường.
- Giữ lại audit về người xóa, thời điểm và những kết nối cần khôi phục.

Nguồn: [Atlassian — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/).

## 12. Phân biệt ba thao tác thu hồi

| Thao tác | Ai thực hiện? | Phạm vi tác động | Dùng khi |
| --- | --- | --- | --- |
| **Revoke App authorization** | User trong Personal Bitbucket Settings. | Thu hồi ủy quyền của user cho app. | User không còn đồng ý hoặc muốn kết nối lại sạch. |
| **Rotate client secret/consumer credential** | Người quản trị consumer theo UI/quy trình hỗ trợ. | Thay credential xác thực backend, có thể làm integration cũ lỗi nếu chưa cập nhật. | Secret lộ, rotation định kỳ, chuyển owner. |
| **Delete OAuth consumer** | Workspace admin đủ quyền. | Chấm dứt consumer và các token liên kết. | Ứng dụng retired hoặc sự cố nghiêm trọng. |

Ngoài ra, **repository/project/workspace access token** là loại credential **khác** OAuth consumer. Chúng có trang **Access tokens → Revoke** riêng ở mức tài nguyên. **Atlassian API token cá nhân** cũng có trang quản lý riêng ở tài khoản Atlassian. Không nhầm bốn hệ thống với nhau.

### 12.1. Thu hồi grant không xóa dữ liệu đã được ứng dụng sao chép

Nếu app đã dùng quyền đọc để lấy source code, metadata PR hoặc thông tin account, việc revoke **ngăn hoạt động ủy quyền về sau theo cơ chế áp dụng**, nhưng không tự xóa dữ liệu app đã lưu ở database hay bản sao xuất ra bên ngoài. Khi offboarding cần:
- Yêu cầu ứng dụng xóa/cache dữ liệu theo chính sách.
- Thu hồi webhook và credential phụ nếu được tạo.
- Kiểm tra repository permissions và deploy keys nếu app từng thay đổi chúng.
- Rà soát những hành động ghi đã thực hiện: comment, PR, webhook, pipeline, v.v.
- Kiểm tra logs/audit và dữ liệu lưu giữ bởi nhà cung cấp bên thứ ba.

## 13. Webhook và OAuth là hai cơ chế khác nhau

Một integration có thể vừa đọc PR qua OAuth, vừa nhận event qua webhook:
- **OAuth:** ứng dụng gọi **Bitbucket REST API**; cần token/scope/quyền thích hợp.
- **Webhook:** Bitbucket gửi sự kiện **đến endpoint của ứng dụng**; receiver cần xác minh event, source và secret/signature theo tính năng hỗ trợ.

Ví dụ dashboard:
1. User dùng OAuth cấp `pullrequest` để dashboard đọc dữ liệu.
2. Repo admin cấu hình webhook PR-created/updated cho receiver.
3. Webhook đánh thức queue xử lý.
4. Worker dùng access token hợp lệ để GET chi tiết PR nếu cần.
5. Khi user revoke authorization, worker phải ngừng gọi API thay người dùng đó.
6. Nếu bỏ hẳn integration, phải xử lý cả webhook cấu hình còn lại.

**Không giả định revoke OAuth token tự xóa webhook** đã được tạo trong quá khứ. Webhook subscription là tài nguyên riêng; cần rà soát và loại bỏ qua UI/API có quyền nếu không còn cần.

### 13.1. Scope webhook phải được thẩm định riêng

`webhook` scope có thể cho phép đọc/cấu hình subscription; các event thuộc repo/issue tracker còn có thể cần scope tài nguyên tương ứng khi tạo hook. Không xin `webhook` cho một dashboard chỉ GET PR nếu app không thực sự quản lý subscriptions.

### 13.2. Giảm polling và rate-limit

Webhook giúp ứng dụng hạn chế polling liên tục. Nhưng webhook có thể gửi lại event khi lỗi, nên receiver phải:
- Xác minh nguồn/chữ ký theo hợp đồng webhook.
- Lưu event ID hoặc dấu vết chống xử lý trùng.
- Đưa xử lý vào queue.
- Giới hạn số API calls theo credential/resource.
- Retry GET an toàn với backoff và jitter khi 429/5xx.
- Không chạy hành động ghi PR/merge nếu không có policy nghiệp vụ.

## 14. OAuth không thay thế phân quyền PR, merge và pipeline

| Lớp | Kiểm soát điều gì? | Điều OAuth không thay thế |
| --- | --- | --- |
| **Consumer scopes** | Nhóm API app được phép gọi. | Repo/PR permissions thực tế. |
| **User grant** | User đã đồng ý để app hành động. | Việc app cần tiếp tục hoạt động mãi mãi. |
| **Repository permission** | User/app có quyền đọc/ghi kho hay không. | Least privilege của token. |
| **Branch restrictions** | Ai có thể push/merge vào branch. | OAuth không tự bỏ qua protected branch. |
| **Merge checks** | Build, approval, task và policy merge. | App có write không tự đồng nghĩa được merge. |
| **Pipelines permission** | Ai được trigger/chỉnh CI, deployments. | Client secret không tự là deployment approval. |
| **Runner/secret isolation** | Script chạy ở đâu, chạm tài nguyên gì. | OAuth scopes không cô lập mã chưa tin cậy. |
| **Webhook validation** | Chứng minh event nhận đúng nguồn. | OAuth token không tự xác minh mọi inbound event. |

**Ví dụ sai:** “Consumer có `pullrequest:write` nên bot có thể merge mọi PR dù branch đang được bảo vệ.” Thực tế API vẫn phải xét permission, branch restrictions và merge policies tương ứng. Không dùng admin consumer hoặc user admin chỉ để né quality gate.

## 15. Bảo vệ client secret, token và callback

### 15.1. Các bề mặt rủi ro

| Thành phần | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Client secret** | Bị commit vào Git, frontend bundle hoặc CI log. | Chỉ giữ backend/secret manager, rotation và audit. |
| **Authorization code** | Rò qua callback/query logs hoặc open redirect. | HTTPS, state, TTL, single-use, không log code. |
| **Access token** | Bị dùng để gọi API khi lộ. | Bearer header, server-side storage, HTTPS, hạn dùng ngắn. |
| **Refresh token** | Cho phép duy trì quyền lâu dài khi lộ. | Encryption at rest, rotation atomically, lock/single-flight. |
| **Callback URL** | Redirect đến website không tin cậy. | Allowlist đúng host/path, chống open redirect. |
| **Scopes** | Quá rộng, có quyền admin/merge/write ngoài nhu cầu. | Tách consumers, scope review, kiểm thử âm. |
| **Runner** | Script PR có thể đọc environment hoặc secret lưu trên host. | Tách trust zone, không cấp OAuth secret cho PR không tin cậy. |
| **Webhook receiver** | Event giả kích hoạt hành động có quyền cao. | Xác minh nguồn/sig, authorization của thao tác tiếp theo. |
| **Token response/log** | In access/refresh token trong stdout. | Redact, tắt shell tracing, không log HTTP auth body. |
| **Cached data** | Dữ liệu repo vẫn tồn tại sau revoke. | TTL, deletion policy và offboarding. |

### 15.2. Bảo vệ phiên và state

Ở backend:
- Gắn mỗi OAuth request với user session được xác thực.
- Tạo state ngẫu nhiên, khó đoán; TTL ngắn và **một lần dùng**.
- Kiểm tra callback đến từ flow vừa khởi tạo, không gắn nhầm token của user A vào account user B.
- Không dựa vào `Referer` hoặc tên user hiển thị để xác thực callback.
- Với user logout hoặc hủy kết nối, xóa local session/token record và xử lý revoke phù hợp.
- Nếu framework hỗ trợ PKCE với **Bitbucket flow cụ thể**, dùng theo tài liệu provider; **không tự giả định** Bitbucket consumer hỗ trợ mọi extension của OAuth.
- Dùng backend confidential client khi cần client secret; không chôn secret trong app browser/mobile.

### 15.3. Cẩn thận với redirects và host khi gửi Bearer

Khi HTTP client tự đi theo redirect, **không truyền Authorization header sang hostname không nằm trong allowlist**. Địa chỉ REST mặc định cho Bitbucket Cloud là `api.bitbucket.org`; nếu có proxy nội bộ, phải rà soát trust/network rõ ràng, không lấy URL tùy ý từ payload webhook rồi gửi token đến đó.

## 16. Thiết kế dữ liệu quản lý quyền đã cấp

Ứng dụng nội bộ nên lưu connection metadata vừa đủ để quản trị, không chỉ lưu nguyên token rồi quên.

Ví dụ **schema logic**, không phải bảng hay JSON Bitbucket tự sinh:

~~~json
{
  "connection_id": "conn-payments-user-042",
  "consumer_name": "pr-review-metrics-prod",
  "bitbucket_workspace": "acme-engineering",
  "bitbucket_user_id": "example-stable-id",
  "granted_scopes": ["pullrequest"],
  "status": "active",
  "last_successful_api_call": "2026-12-15T03:00:00Z",
  "access_token_secret_ref": "vault/bitbucket/connections/042/access",
  "refresh_token_secret_ref": "vault/bitbucket/connections/042/refresh",
  "review_owner": "engineering-productivity"
}
~~~

**Lưu ý:** `granted_scopes` là dữ liệu do hệ thống tích hợp ghi/kiểm chứng theo tài liệu token/grant, không phải đọc và tin vào cấu trúc JWT tự đoán. Không lưu access token/refresh token trực tiếp trong bảng metadata. Có thể lưu **secret reference**, mã hóa tại nơi lưu và dùng ACL riêng.

### 16.1. Trạng thái connection

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `pending_authorization` | User chưa hoàn tất flow hoặc callback không hợp lệ. | Hết TTL thì xóa state. |
| `active` | Token hợp lệ và có thể sử dụng. | Theo dõi last used và phạm vi. |
| `refreshing` | Một worker đang xoay refresh token. | Lock/single-flight, không refresh song song. |
| `reauthorization_required` | Refresh/grant hết hạn hoặc user revoke. | Dừng API calls và xin người dùng kết nối lại. |
| `revoked` | Connection bị rút quyền hoặc user chủ động ngắt. | Xóa local credential, giảm tiếp cận dữ liệu đã cache. |
| `retired` | App không còn được sử dụng. | Thu hồi grants/consumer theo quyền, dọn dữ liệu và audit. |

Trạng thái này là **mô hình ứng dụng đề xuất**, không phải trạng thái chính thức trong Bitbucket OAuth API.

## 17. Bài tập thực hành: ứng dụng PR Review Metrics

### 17.1. Bối cảnh

Nhóm Payments cần một dashboard đọc PR trong repo `acme-engineering/payments-api`, cập nhật biểu đồ thời gian review và thông báo những PR đang chờ người duyệt. Dashboard **không được merge, push, xóa repository hoặc quản trị webhook**. Nhóm muốn người dùng có thể tự ngắt kết nối.

### 17.2. Yêu cầu triển khai

1. Chọn Bitbucket Cloud và loại **OAuth Authorization Code (3LO)**; nêu lý do không cần client credentials.
2. Xác định endpoint cần đọc và scope **`pullrequest`**, không chọn `pullrequest:write` hoặc `repository:admin`.
3. Tạo consumer thử nghiệm trong workspace test với callback HTTPS được duyệt.
4. Lưu client secret ở secret manager; không đưa vào frontend/README/Git.
5. Tạo flow **Connect Bitbucket** với state ngẫu nhiên, TTL và single-use.
6. Đăng nhập user test có quyền xem repo, chấp thuận grant.
7. Ở backend, đổi authorization code lấy access/refresh token; log đã khử token.
8. GET danh sách PR bằng Bearer header tại `api.bitbucket.org/2.0`.
9. Thử user test không có repo permission: chỉ có `pullrequest` scope không giúp đọc repo private.
10. Thử một thao tác ghi trong môi trường test để xác nhận app chỉ đọc không được merge/push.
11. Kiểm tra access token hết hạn và cơ chế refresh token rotation với lock chống concurrency.
12. Tạo chức năng **Disconnect**: ngừng API calls, xóa local token, hướng dẫn người dùng revoke tại App authorizations.
13. Sau revoke, kiểm tra app không còn làm việc như trước; xử lý trạng thái cần reauthorize.
14. Kiểm tra admin xóa consumer ở workspace **test** sẽ ảnh hưởng tất cả connections liên quan.
15. Nếu tích hợp dùng webhook, rà soát webhook còn lại độc lập với OAuth revoke.
16. Lập inventory consumer/grant, owner, scopes, callback, last used và lịch review.
17. Nộp báo cáo luồng OAuth, kết quả test, chính sách secret và kế hoạch xử lý sự cố.

### 17.3. Ma trận kiểm thử

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T1** | User có Read repo, consumer có `pullrequest` | Có thể GET PR trong quyền user. |
| **T2** | User không có quyền vào private repo | Không đọc được PR chỉ nhờ consumer scope. |
| **T3** | Consumer chỉ đọc PR cố merge PR | Không có đủ scope/quyền; từ chối. |
| **T4** | Callback có `state` sai | Backend từ chối, không lưu token. |
| **T5** | Callback cố chuyển hướng tới domain lạ | Bị allowlist/URL validation chặn. |
| **T6** | Authorization code đã dùng hoặc hết hạn | Token exchange thất bại, phải tạo flow hợp lệ mới. |
| **T7** | Access token hết hạn | Refresh một lần, dùng token mới cho GET. |
| **T8** | Hai workers refresh đồng thời | Chỉ một refresh thực; không ghi đè refresh token mới. |
| **T9** | Refresh token hết hạn/đã revoke | Dừng retry, yêu cầu user cấp quyền lại. |
| **T10** | User revoke từ App authorizations | Connection không tiếp tục được quyền đã thu hồi; hệ thống xử lý disconnect. |
| **T11** | Admin xóa consumer test | Các token liên kết consumer không còn hợp lệ; các user affected được ghi nhận. |
| **T12** | App có `pullrequest` nhưng muốn tạo webhook | Thiếu scope webhook/endpoint requirement; không nâng quyền bừa bãi. |
| **T13** | Client truyền access token trong query string | Vi phạm cách gọi API hiện hành; phải chuyển sang Bearer header. |
| **T14** | Client Credentials cố lấy refresh token | Không coi refresh token được cấp ở flow này sau thay đổi 2026. |
| **T15** | Callback/token bị in vào job logs | Phải fail security check, redaction và xử lý secret nếu cần. |
| **T16** | App đã revoke nhưng webhook còn hoạt động | Rà soát và xử lý subscription riêng. |

**Quan trọng:** Chỉ thực hiện các negative tests trong **repo/consumer thử nghiệm được phê duyệt**. Không thử merge hoặc sửa webhook của repository production để minh họa lỗi quyền.

## 18. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Không mở được trang authorize | Sai client ID, consumer/callback hoặc URL. | Kiểm tra consumer settings và endpoint. |
| Redirect quay về URL lạ | Callback sai hoặc open redirect ở ứng dụng. | Cố định callback HTTPS, allowlist host/path và kiểm tra state. |
| Callback không có `code` | User từ chối grant hoặc lỗi ủy quyền. | Xử lý error response, không assume success. |
| Callback báo invalid state | State đã dùng, hết TTL hoặc khác browser session. | Tạo flow mới, không tắt state validation. |
| Token exchange trả `invalid_grant` | Code sai/hết hạn/đã dùng hoặc refresh token cũ. | Kiểm tra callback, rotation, thời gian. |
| Token exchange trả `invalid_client` | Consumer key/secret sai hoặc client auth lỗi. | Kiểm tra secret store và rotation, không log secret. |
| GET API trả 401 | Token hết hạn, revoke, thiếu Bearer/host sai. | Refresh hợp lệ một lần hoặc yêu cầu reauthorize. |
| GET PR trả 403 | Consumer thiếu `pullrequest` hoặc user thiếu repo permission. | So scopes và quyền user; không nâng admin. |
| Client dùng `bitbucket.org` cho REST API Bearer | Không theo yêu cầu OAuth API sau 04/05/2026. | Gọi `api.bitbucket.org`, Bearer header. |
| App yêu cầu ít scope hơn khi token exchange nhưng vẫn có quyền rộng | Consumer scopes cố định. | Tạo consumer least-privilege mới/giảm quyền ở consumer theo review. |
| Client Credentials thiếu refresh token | Thay đổi tháng 5/2026. | Xin access token mới bằng client credentials khi cần. |
| Refresh token lỗi sau khi có nhiều workers | Reuse token cũ đã rotate. | Single-flight/atomic update. |
| User revoke nhưng app vẫn hiện dữ liệu cũ | App đã cache dữ liệu; token không còn cần để xem cache. | Dọn cache theo retention/deletion policy và cập nhật UI. |
| App authorizations không hiển thị consumer dự kiến | Sai account/grant flow, consumer chưa được user chấp thuận hoặc client credentials. | Kiểm tra đúng user, 3LO vs app-user flow. |
| Xóa consumer làm nhiều dashboards ngừng hoạt động | Consumer dùng chung nhiều tích hợp. | Quản trị owner/dependencies và tách consumer theo mục đích. |
| Access token `scope` claim không như tài liệu cũ | OAuth token layout không ổn định theo changelog 10/12/2026. | Không tự parse JWT; dùng nguồn kiểm chứng quyền do Atlassian hỗ trợ. |
| 429 do polling | Nhiều API requests cùng OAuth consumer. | Webhooks, pagination, cache, backoff và giảm concurrency. |

**Thứ tự chẩn đoán:** đúng provider/consumer → callback/state → code exchange → access/refresh token → Bearer header/host → scope → user permissions → branch/PR policy → app grant/revocation → logs/audit.

## 19. Checklist an toàn trước khi phát hành tích hợp

**Consumer và quyền**
- [ ] Đã xác định ứng dụng 3LO, client credentials hay Forge.
- [ ] Consumer có owner, purpose, callback HTTPS và environment tách biệt.
- [ ] Scopes đúng API operations, không thêm `repository:admin`/write nếu chỉ đọc.
- [ ] Biết rằng scope đặt ở consumer, không tự giảm qua request token.
- [ ] Không nhầm OAuth scopes với granular scopes của API tokens/Forge.
- [ ] Đã kiểm tra quyền user trên từng private repository.

**Luồng authorization**
- [ ] Authorization Code flow được dùng cho end-user consent.
- [ ] Có `state` chống CSRF, TTL và single-use.
- [ ] Callback HTTPS được validate và không có open redirect.
- [ ] Client secret chỉ ở backend/secret manager.
- [ ] Không dùng implicit/password flow đã ngừng hỗ trợ.
- [ ] REST API luôn nhận Bearer tại `api.bitbucket.org`, không qua URL/body.

**Token lifecycle**
- [ ] Access token expiry được theo dõi bằng `expires_in`.
- [ ] Refresh token được rotate, lưu mới atomically và chống refresh đồng thời.
- [ ] Không kỳ vọng client credentials có refresh token.
- [ ] 401/403/429 được phân loại, retry có giới hạn.
- [ ] Không parse access token `scope` như schema ổn định.
- [ ] Token/code/secret không nằm trong log, browser storage, cache hay artifacts.

**Quản lý quyền đã cấp**
- [ ] Có hướng dẫn user xem App authorizations và Revoke.
- [ ] Có chức năng disconnect/xóa local credential và quản lý cached data.
- [ ] Workspace admin kiểm kê consumers, scopes và owner định kỳ.
- [ ] Biết xóa consumer sẽ loại bỏ token của mọi user liên kết.
- [ ] Có quy trình xử lý client secret bị lộ/rotate/revoke.
- [ ] Khi nghỉ dùng integration, đã xử lý webhook và credential phụ riêng biệt.

**Vận hành và kiểm thử**
- [ ] Đã kiểm thử user có/không có repo permission.
- [ ] Đã test scope chỉ đọc không merge/push.
- [ ] Đã test callback state sai và redirect ngoài allowlist.
- [ ] Đã test token expiry, refresh rotation, revoke và consumer deletion trên môi trường thử.
- [ ] Có audit logs, incident response và quy trình đổi owner.
- [ ] Không cho untrusted PR/run trên self-hosted runner có OAuth secret production.
- [ ] Merge checks, branch restrictions và permissions được kiểm chứng độc lập.

## 20. Tài liệu chính thức

1. [Atlassian Developer — Bitbucket Cloud REST API authentication and OAuth 2.0](https://developer.atlassian.com/cloud/bitbucket/rest/) — authorization code, client credentials, token rotation, hiệu lực access token và quy tắc Bearer tại `api.bitbucket.org`.
2. [Atlassian Support — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/) — tạo/xóa workspace OAuth consumer, callback URL và cấu hình scopes. **Lưu ý:** một số nội dung cũ về implicit flow/thời hạn access token không còn đồng nhất với Developer reference 2026; ưu tiên hướng dẫn Developer mới.
3. [Atlassian Developer — Scopes for the Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/) — `repository`, `pullrequest`, `webhook`, `pipeline` và scope implication.
4. [Atlassian Support — Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/) — cách người dùng rút quyền tại `App authorizations`.
5. [Atlassian Developer — Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — cập nhật 10/12/2026 về `scope` claim/token format; không dùng layout không công bố làm contract.
6. [Atlassian Developer Community — OAuth 2.0 and API authentication changes for Bitbucket Cloud](https://community.developer.atlassian.com/t/oauth-2-0-and-api-authentication-changes-for-bitbucket-cloud/99003) — yêu cầu có hiệu lực 04/05/2026, app_user client credentials, refresh rotation và truyền access token qua header.
7. [Atlassian Developer — OAuth consumer / Connect lifecycle](https://developer.atlassian.com/cloud/bitbucket/modules/oauth-consumer/) — vòng đời Connect/Forge, callback và consumer.
8. [Atlassian Support — Integrate another application through OAuth](https://support.atlassian.com/bitbucket-cloud/docs/integrate-another-application-through-oauth/) — ứng dụng kết nối qua consumer trong workspace.
9. [Atlassian Support — Bitbucket Cloud apps overview](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-cloud-apps-overview/) — phân biệt scopes cài app và OAuth consumer permissions.
10. [Atlassian Developer — Integrating with Bitbucket Cloud](https://developer.atlassian.com/cloud/bitbucket/) — Forge, OAuth 3LO, hệ sinh thái extension và bảo mật.

## 21. Ghi nhớ

**Kết nối ứng dụng với Bitbucket bằng OAuth là cấp quyền có kiểm soát, không phải chia sẻ tài khoản.** Ứng dụng đăng ký OAuth consumer, định nghĩa callback HTTPS và scopes tối thiểu; người dùng chấp thuận Authorization Code flow; backend đổi code lấy token và gửi **Bearer access token tới `api.bitbucket.org`**. Scope nằm ở **consumer**, không tự thu hẹp bằng token request; token cũng không được vượt quyền thật của người dùng đối với repository/PR. Access token có hạn ngắn và refresh token phải **xoay vòng, được lưu kín và xử lý đồng thời an toàn**. Người dùng thu hồi quyền trong **App authorizations**; workspace admin có thể **xóa consumer**, kéo theo các token liên kết. Khi app ngừng hoạt động, phải dọn cache, webhook, credential phụ và kiểm kê quyền đã cấp. Cuối cùng, bảo vệ Git branch, review, merge checks, runner và CI secrets như những lớp kiểm soát riêng: một OAuth token hợp lệ không chứng minh một thay đổi hay triển khai đã được phê duyệt.
