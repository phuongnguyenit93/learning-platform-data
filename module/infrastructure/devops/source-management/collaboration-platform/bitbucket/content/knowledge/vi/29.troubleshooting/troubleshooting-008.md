# Xử lý REST API trả 401, 403, 404 hoặc 429

## 1. Mục tiêu bài học

Bitbucket REST API hỗ trợ tự động hóa việc liệt kê repository, tạo pull request, kiểm tra build status, quản lý webhook, lấy thông tin commit và tích hợp Jira/CI. Khi request thất bại, mã HTTP là tín hiệu đầu tiên để phân loại nguyên nhân.

Bốn mã thường gặp có ý nghĩa tổng quát:

- **401 Unauthorized:** request chưa được xác thực hoặc credential không hợp lệ/hết hạn.
- **403 Forbidden:** principal đã được nhận diện nhưng thao tác bị từ chối theo scope, quyền, policy hoặc điều kiện dịch vụ.
- **404 Not Found:** endpoint hoặc tài nguyên không được tìm thấy tại địa chỉ được gọi.
- **429 Too Many Requests:** request vượt giới hạn tần suất hoặc bị throttling.

Không áp dụng một bảng nghĩa duy nhất cho mọi phiên bản Bitbucket. Tài liệu REST của **Bitbucket Data Center** mô tả một số trường hợp thiếu quyền tài nguyên ở 401, còn 403 có thể liên quan đến giới hạn license hoặc hành động làm giảm permission level. **Bitbucket Cloud** có API token, OAuth scopes và rate limits riêng.

Bài học thuộc chương **Xử lý sự cố** của module `COLLABORATION_BITBUCKET`. Lỗi API có thể làm gián đoạn bot tạo PR, automation cập nhật branch, webhook consumer, báo cáo repository, pipeline hoặc công cụ migration.

Sau bài, bạn có thể:
- Phân biệt 401, 403, 404 và 429 trong Bitbucket REST API.
- Xác định request đang gọi Bitbucket Cloud hay Bitbucket Data Center.
- Kiểm tra Basic authentication, Bearer token, OAuth và Personal Access Token.
- Phân biệt API token tài khoản với workspace/project/repository access token.
- Đối chiếu token scope với endpoint và quyền thực tế của user.
- Kiểm tra workspace slug, project key, repository slug, API version và context path.
- Phân tích JSON error response, response headers và request ID.
- Xử lý Cloud rate limit bằng queue, pagination, caching và exponential backoff.
- Phân biệt Cloud rate limiting với 429 do reverse proxy hoặc gateway ở Data Center.
- Xây dựng quy trình điều tra có thể tái hiện và cung cấp đủ bằng chứng cho Atlassian Support.

> **Phạm vi:** Nội dung tập trung vào REST API của Bitbucket Cloud 2.0 và Bitbucket Data Center. Mã lỗi có thể khác theo endpoint, phiên bản, reverse proxy, SSO, plugin hoặc gateway. Luôn đối chiếu tài liệu API đúng phiên bản đang chạy và response body thực tế.

## 2. Bước đầu tiên: xác định nền tảng và request

Trước khi thay token hoặc quyền, hãy ghi lại request chính xác.

### 2.1. Phân biệt Cloud và Data Center

| Nền tảng | API base URL thường dùng | Định danh thường gặp |
| --- | --- | --- |
| Bitbucket Cloud | https://api.bitbucket.org/2.0 | workspace slug, repository slug, UUID |
| Bitbucket Data Center | https://host/context/rest/api/latest | project key, repository slug |
| Data Center không có context path | https://host/rest/api/latest | project key, repository slug |

Ví dụ endpoint đọc repository:

```text
# Bitbucket Cloud
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}

# Bitbucket Data Center
GET https://bitbucket.example.com/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}
```

Không thay URL giao diện web bằng API URL theo suy đoán. URL trang repository trên trình duyệt và API endpoint có cấu trúc khác nhau.

### 2.2. Thu thập thông tin request

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Nền tảng | Cloud / Data Center | Auth, scopes, rate limits và error mapping khác nhau |
| HTTP method | GET / POST / PUT / DELETE | Endpoint có thể không hỗ trợ method đang dùng |
| API endpoint | /2.0/repositories/... | Phát hiện sai path hoặc API version |
| HTTP status | 401 / 403 / 404 / 429 | Phân loại lỗi |
| Response body | JSON error hoặc HTML | Tách lỗi Bitbucket với lỗi proxy/SSO |
| Response headers | WWW-Authenticate, Retry-After, X-RateLimit-* | Chẩn đoán auth và throttling |
| Thời điểm | UTC timestamp | Đối chiếu log server và rate window |
| Request ID | error.id nếu có | Hữu ích khi gửi Atlassian Support |
| Token type | API token / OAuth / access token / PAT | Kiểm tra đúng cách xác thực |
| Principal | user/service account/token | Xác định quyền và rate-limit identity |

Không gửi token, password, cookie hoặc header Authorization vào ticket, chat hoặc log công khai. Nếu cần chia sẻ request, hãy che credential trước.

### 2.3. Thu thập response an toàn bằng curl

Ví dụ Cloud dùng API token tài khoản:

```bash
# Đặt biến môi trường trong phiên shell an toàn:
export ATLASSIAN_EMAIL="developer@example.com"
export BB_API_TOKEN="replace-with-secret"

curl --silent --show-error --include \
  --user "$ATLASSIAN_EMAIL:$BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

Ví dụ Data Center dùng Personal Access Token:

```bash
export BB_DC_USER="api-user"
export BB_DC_PAT="replace-with-secret"

curl --silent --show-error --include \
  --user "$BB_DC_USER:$BB_DC_PAT" \
  --header "Accept: application/json" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}"
```

Đây là mẫu minh họa; cách truyền username/PAT phụ thuộc loại token và phiên bản Data Center. Dùng HTTPS. Không bật verbose trace trong môi trường có thể lưu header Authorization. Nếu cần curl -v, hãy xử lý output như dữ liệu nhạy cảm và xóa credential trước khi chia sẻ.

## 3. Hiểu mã HTTP theo từng nền tảng

### 3.1. Bảng chẩn đoán tổng quát

| Mã | Bitbucket Cloud | Bitbucket Data Center | Bước đầu tiên |
| --- | --- | --- | --- |
| 401 | Credential sai/hết hạn, thiếu auth hoặc token không hợp lệ | Chưa gửi auth, auth thất bại; theo tài liệu REST, một số resource còn dùng 401 khi user thiếu quyền | Kiểm tra scheme, identity, token và expiry |
| 403 | Thiếu scope, thiếu quyền workspace/project/repository hoặc thao tác bị policy chặn | Có thể do license limit hoặc thao tác làm giảm permission level; kiểm tra mô tả endpoint | Đối chiếu permission, scope, policy và license |
| 404 | Endpoint hoặc resource không tồn tại/không được tìm thấy | Entity, project hoặc repository không tồn tại; có thể sai context path | Kiểm tra URL và định danh resource |
| 429 | Cloud API rate limit hoặc throttling | Kiểm tra proxy, gateway, WAF, plugin hoặc lớp throttling của môi trường | Đọc header, log và giảm tốc request |

Mã HTTP chỉ là bước phân loại. Response body, endpoint documentation và log của nền tảng mới giúp xác định nguyên nhân cụ thể.

### 3.2. Data Center có cách phân loại 401/403 riêng

Tài liệu Bitbucket Data Center REST API mô tả:
- **401:** authentication chưa được thử, authentication thất bại, hoặc authentication thành công nhưng user không có permission cần thiết cho resource.
- **403:** một số hành động bị cấm do vượt giới hạn licensed users hoặc làm giảm permission level của authenticated user.
- **404:** entity, project hoặc repository chứa entity đó không tồn tại.

Vì vậy, nếu Data Center trả 401 trong khi credential có vẻ đúng, đừng chỉ tạo token mới. Hãy xem endpoint yêu cầu quyền nào, permission của user và response body. Tương tự, 403 không nhất thiết chỉ có nghĩa user không có quyền đọc repository.

## 4. Xử lý 401 Unauthorized

401 cho biết request chưa được xác thực thành công. Nguyên nhân thường nằm ở credential, token type, username, auth header, expiry hoặc cấu hình proxy/SSO.

### 4.1. Kiểm tra authentication header

Các dạng phổ biến:

```http
Authorization: Basic <base64(username:token)>
Authorization: Bearer <access-token>
```

Không dùng username/password đăng nhập web thay cho API token nếu nền tảng yêu cầu token. Basic và Bearer không thể hoán đổi tùy ý: hãy dùng phương thức mà token/endpoint hỗ trợ.

### 4.2. Bitbucket Cloud: API token cho Basic authentication

Từ **09/06/2026**, API token là phương thức duy nhất được hỗ trợ cho Basic authentication với Bitbucket Cloud REST API. App passwords đã bị ngừng tạo từ 09/09/2025 và không còn là cách xác thực phù hợp cho API hiện tại.

Với API token tài khoản:
- Username của Basic auth là **Atlassian account email**.
- Password là **API token** được tạo với Bitbucket scopes.
- Không dùng Bitbucket username, tên token hoặc password đăng nhập Atlassian làm username/password của Basic auth.
- Token cần có scope phù hợp với endpoint.
- API token có thời hạn; tạo token mới nếu token hết hạn hoặc cần thay đổi scopes.

Ví dụ:

```bash
curl --include --user "$ATLASSIAN_EMAIL:$BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

Nếu API trả 401:
1. Xác minh email chính xác của tài khoản tạo token.
2. Xác minh token thuộc Bitbucket và chưa hết hạn/bị revoke.
3. Kiểm tra token có scopes cần thiết.
4. Tạo token mới nếu token cũ bị mất hoặc scope không đủ; không thể xem lại hoặc sửa scope của token đã tạo.
5. Cập nhật secret trong CI/CD hoặc secret manager.
6. Chạy lại request GET nhỏ để xác nhận.

API token không cho phép đăng nhập vào giao diện Bitbucket. Không dùng token tài khoản như mật khẩu web.

### 4.3. Bitbucket Cloud: Bearer token và OAuth

Bitbucket Cloud cũng hỗ trợ Bearer authentication cho các token phù hợp:

```bash
curl --include \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

Nếu dùng OAuth:
- Kiểm tra access token còn hạn.
- Kiểm tra token được cấp từ đúng OAuth consumer/client.
- Kiểm tra scope của consumer đã bao gồm quyền endpoint cần.
- Nếu access token hết hạn, dùng refresh token theo OAuth flow để lấy access token mới.
- Không gửi refresh token đến API resource endpoint; refresh token chỉ dùng ở token endpoint.

Tài liệu Atlassian nêu OAuth access token có thời hạn hai giờ. Khi hết hạn, API có thể trả 401; refresh token được dùng để cấp access token mới mà không cần người dùng đăng nhập lại trong mọi lần.

### 4.4. Bitbucket Cloud: phân biệt các loại token

| Loại token | Gắn với | Khi phù hợp |
| --- | --- | --- |
| API token tài khoản | Một Atlassian account | Script hoặc tích hợp thực hiện hành động theo quyền user |
| Repository access token | Một repository | Bot chỉ cần thao tác trong một repository |
| Project access token | Một project | Automation cần truy cập các repository trong project |
| Workspace access token | Một workspace | Automation có phạm vi workspace đã được cấp |

Repository/project/workspace access token không phải API token tài khoản. Access token được gắn với resource, có privilege scopes riêng và được hiển thị như principal của token trong Bitbucket. Chúng không thể đăng nhập giao diện web và không thể quản lý mọi loại permission API.

Nếu 401 xảy ra, xác minh token có thuộc đúng repository/project/workspace không, resource đó có còn tồn tại không và token đã bị revoke khi repository chuyển workspace hoặc bị xóa hay chưa.

### 4.5. Bitbucket Data Center: PAT và authentication

Với Bitbucket Data Center, Personal Access Token (PAT) có thể dùng thay password cho Git over HTTPS hoặc REST API theo phiên bản và cấu hình được hỗ trợ.

Kiểm tra:
- Token thuộc đúng user.
- Token chưa hết hạn hoặc bị thu hồi.
- Token có quyền phù hợp với resource.
- User không bị vô hiệu hóa hoặc khóa.
- Basic auth không bị chặn bởi policy của instance.
- SSO, reverse proxy hoặc authentication gateway không làm mất header Authorization.
- URL có đúng HTTPS và context path không.

Nếu instance bật SSO hoặc proxy auth, thử request từ cùng mạng bằng client được quản trị viên phê duyệt và so sánh với API request. Không tắt SSO hoặc security policy chỉ để làm request chạy.

### 4.6. Checklist xử lý 401

- [ ] Xác nhận Cloud hay Data Center.
- [ ] Xác nhận URL và endpoint đúng.
- [ ] Xác nhận Authorization header được gửi.
- [ ] Xác nhận Basic/Bearer đúng với token type.
- [ ] Kiểm tra email/username.
- [ ] Kiểm tra token expiry/revocation.
- [ ] Kiểm tra Cloud API token scopes hoặc Data Center PAT permissions.
- [ ] Kiểm tra OAuth access token expiry/refresh.
- [ ] Kiểm tra proxy, SSO, TLS và header forwarding.
- [ ] Kiểm tra response body và log cùng thời điểm.

## 5. Xử lý 403 Forbidden

403 thường có nghĩa request đã đến nền tảng nhưng thao tác bị từ chối. Trong Bitbucket Cloud, thường cần kiểm tra scope và quyền resource. Trong Data Center, cần đọc thông điệp cụ thể vì 403 còn có thể liên quan license hoặc hành động làm giảm permission level.

### 5.1. Phân biệt token scope và user permission

Hai lớp này độc lập:
- **Token scope:** giới hạn những API operations mà token được phép thực hiện.
- **User/resource permission:** giới hạn những gì principal được phép làm trên workspace, project hoặc repository.

Một token có scope rộng không thể vượt qua permission của user. Ngược lại, user có quyền Admin nhưng token thiếu scope vẫn có thể bị từ chối.

Ví dụ:
- User có quyền Read repository, nhưng token chỉ có scope cho user profile.
- Token có scope repository write, nhưng token được gắn vào một repository khác.
- User có quyền truy cập repository, nhưng endpoint pull request yêu cầu scope PR riêng.
- Access token có scope đọc repository nhưng không có scope ghi PR.

### 5.2. Kiểm tra Bitbucket Cloud API token scopes

Với API token tài khoản, chọn scopes theo endpoint và nguyên tắc least privilege. Ví dụ nhóm permission có thể gồm:

| Nhu cầu | Scope API token minh họa |
| --- | --- |
| Đọc repository | read:repository:bitbucket |
| Ghi repository | write:repository:bitbucket |
| Đọc pull requests | Pull requests: Read |
| Tạo/cập nhật pull request | Pull requests: Write |
| Đọc pipeline | Pipelines: Read |
| Quản lý webhook | Webhooks: Read/Write |

Tên và nhóm permission phải được đối chiếu với trang API token permissions và endpoint reference hiện hành. Không tự đoán scope từ tên endpoint.

Với repository/project/workspace access token, privilege scopes có cách đặt tên khác, ví dụ repository, repository:write, pullrequest, pullrequest:write, webhook, pipeline hoặc runner. Không copy scope của API token tài khoản sang access token hoặc OAuth consumer một cách máy móc.

### 5.3. Kiểm tra quyền resource

Xác minh principal có quyền:
- Truy cập workspace.
- Đọc hoặc ghi project.
- Đọc/ghi repository.
- Xem hoặc sửa pull request.
- Quản lý webhook.
- Xem/chạy pipeline hoặc runner.
- Thực hiện hành động cụ thể như merge, branch restriction hoặc project administration.

Dùng một user/token có quyền đã biết để so sánh. Nếu admin request thành công nhưng service account nhận 403, khả năng cao nằm ở scope, resource permission hoặc token association.

### 5.4. Data Center: kiểm tra permission và license

Với Data Center:
- Đọc endpoint documentation để biết permission bắt buộc.
- Kiểm tra user có quyền project/repository tương ứng.
- Kiểm tra token không yêu cầu permission cao hơn mức user hiện có.
- Xác minh license user limit và trạng thái licensed users.
- Kiểm tra hành động có làm giảm permission của authenticated user hoặc xóa quyền quản trị cuối cùng hay không.
- Kiểm tra policy hoặc plugin có can thiệp endpoint.

Không giải quyết 403 bằng cách cấp Global Admin cho bot. Tìm permission tối thiểu theo chức năng API.

### 5.5. Ví dụ điều tra 403

Giả sử automation gọi:

```http
POST /2.0/repositories/acme/platform/pullrequests
```

và nhận 403. Hãy kiểm tra lần lượt:
1. Token có scope pull request write không?
2. Token có quyền truy cập repository acme/platform không?
3. User/token có quyền tạo PR trên repository đó không?
4. Source branch và destination branch có tồn tại và nhìn thấy được không?
5. Endpoint có yêu cầu thêm permission hoặc điều kiện merge policy không?
6. Response JSON có message, detail hoặc fields nào giải thích lỗi không?

Nếu cùng token gọi GET repository thành công nhưng POST PR bị 403, điều đó không chứng minh token có đủ quyền ghi PR. Quyền đọc và quyền tạo PR là hai capability khác nhau.

### 5.6. Checklist xử lý 403

- [ ] Đọc response body và endpoint documentation.
- [ ] Kiểm tra token scope cho đúng loại token.
- [ ] Kiểm tra token gắn đúng resource.
- [ ] Kiểm tra quyền user/group trên workspace, project và repository.
- [ ] Kiểm tra permission inheritance và branch restrictions.
- [ ] Kiểm tra quyền riêng cho PR, webhook, pipeline, runner hoặc project.
- [ ] Với Data Center, kiểm tra license và thông điệp endpoint.
- [ ] Dùng token/user tối thiểu đã được xác nhận để so sánh.
- [ ] Không cấp quyền Admin rộng chỉ để che lỗi.

## 6. Xử lý 404 Not Found

404 có thể do endpoint không tồn tại hoặc resource không được tìm thấy. Trong Bitbucket, nguyên nhân thường gặp là sai workspace slug, project key, repository slug, context path hoặc API version.

### 6.1. Kiểm tra URL theo nền tảng

Cloud:

```text
https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
```

Data Center:

```text
https://bitbucket.example.com/{context}/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}
```

Kiểm tra:
- Có dùng nhầm URL giao diện web thay vì API URL không?
- Có thiếu /2.0 hoặc /rest/api/ không?
- Data Center có context path, ví dụ /bitbucket, không?
- Project key có đúng chính tả không?
- Repository slug có đúng không?
- Workspace slug có bị đổi tên hoặc repository đã chuyển workspace không?
- API resource có tồn tại trong version đang dùng không?

### 6.2. Phân biệt slug, display name và UUID

Tên hiển thị không phải lúc nào cũng là định danh endpoint.

| Định danh | Ý nghĩa |
| --- | --- |
| Workspace slug | Định danh workspace trong URL Cloud |
| Repository slug | Định danh repository trong path |
| Repository name | Tên hiển thị, có thể khác slug |
| Project key | Khóa project trong Data Center |
| Repository UUID | Định danh duy nhất trong Cloud API, hữu ích khi tên/slug thay đổi |

Khi repository được đổi tên hoặc chuyển workspace, script dùng slug cũ có thể trả 404. Nếu automation lưu UUID, có thể dùng API để xác định mapping mới thay vì suy đoán slug.

### 6.3. Kiểm tra API version và endpoint

Bitbucket Cloud REST API 2.0 sử dụng prefix /2.0. Một số resource legacy thuộc API 1.0 nhưng không nên mặc định endpoint cũ vẫn được hỗ trợ.

Bitbucket Data Center thường dùng /rest/api/latest hoặc API version cụ thể. latest trỏ đến API mới nhất được instance hỗ trợ, nhưng tính năng và endpoint có thể khác giữa các phiên bản Data Center. Dùng REST reference đúng version của instance.

Nếu gọi sai HTTP method, thường cần xem xét 405 Method Not Allowed thay vì 404. Nếu resource không có trong version đó hoặc path bị sai, 404 có thể xuất hiện.

### 6.4. Phân biệt 404 với thiếu quyền

Một số hệ thống hoặc endpoint có thể không tiết lộ sự tồn tại của tài nguyên private cho principal không được phép truy cập. Vì vậy, không kết luận resource đã bị xóa chỉ từ một response 404.

Cách kiểm tra:
1. Gọi cùng endpoint bằng tài khoản quản trị đã được xác nhận.
2. Mở resource trong UI bằng cùng tài khoản.
3. Xác nhận workspace/project/repository tồn tại.
4. So sánh endpoint và identifier với API response chứa link self hoặc UUID.
5. Kiểm tra permission của principal ban đầu.
6. Đối chiếu log server nếu dùng Data Center.

Nếu admin cũng nhận 404, ưu tiên kiểm tra path, resource lifecycle, version và context path.

### 6.5. Ví dụ tìm repository Data Center

```bash
# Kiểm tra project trước:
curl --include --user "$BB_DC_USER:$BB_DC_PAT" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}"

# Sau đó kiểm tra repository:
curl --include --user "$BB_DC_USER:$BB_DC_PAT" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}"
```

Nếu project endpoint trả 200 nhưng repository endpoint trả 404, kiểm tra repository slug, project membership, trạng thái repository và endpoint path.

## 7. Xử lý 429 Too Many Requests

429 có nghĩa request vượt giới hạn hoặc bị throttling. Cần phân biệt chính sách rate limit của Bitbucket Cloud với giới hạn được cấu hình ở hạ tầng Data Center.

### 7.1. Bitbucket Cloud rate limits

Bitbucket Cloud dùng cửa sổ rolling một giờ. Theo tài liệu Atlassian:
- Request không xác thực được tính theo IP.
- Request xác thực được tính theo user ID hoặc identity tương ứng với loại xác thực.
- Anonymous requests có giới hạn 60 request/giờ.
- Các API endpoint có mức giới hạn khác nhau; tài liệu hiện nêu nhóm repository data có mức 1.000–10.000 request/giờ tùy điều kiện và scaled rate limits.
- Các mức giới hạn và page size có thể thay đổi theo thời gian.

Không áp dụng con số 1.000 hoặc 10.000 cho mọi endpoint. Endpoint, loại token, plan và cách xác thực có thể ảnh hưởng mức giới hạn thực tế.

### 7.2. Scaled rate limits

Theo tài liệu Atlassian hiện hành, scaled rate limits cho nhóm API đủ điều kiện cần:
- Workspace ở Standard hoặc Premium.
- Có ít nhất 100 paid users.
- Dùng workspace, project hoặc repository access token, hoặc Forge app với programmatic access theo cơ chế asApp.

Mức tăng được tính thêm 10 request/giờ cho mỗi paid user vượt 100 và bị giới hạn tối đa 10.000 request/giờ cho nhóm endpoint áp dụng. Đây là cơ chế có điều kiện; không phải mọi token hay endpoint đều tự động nhận mức tăng.

Một số response có các header:
- X-RateLimit-Limit: tổng số request được phép trong một giờ, không phải số request còn lại.
- X-RateLimit-Resource: nhóm resource áp dụng scaled limit.
- X-RateLimit-NearLimit: true khi lượng request còn lại dưới 20%.

Theo dõi header khi endpoint trả về. Đừng giả định header này xuất hiện trên mọi endpoint hoặc mọi loại token.

### 7.3. Bitbucket Data Center trả 429

Không lấy quota Cloud áp dụng cho Data Center. Nếu Data Center trả 429, kiểm tra:
- Reverse proxy hoặc API gateway.
- WAF/load balancer.
- Plugin hoặc integration có rate limiting.
- Chính sách throttling ở ingress/service mesh.
- Log của proxy và Bitbucket application.
- Header Server, Via, Retry-After và các header đặc thù.

Nếu response body là HTML của proxy thay vì JSON của Bitbucket, rất có thể request bị chặn trước khi vào REST resource. Xác định lớp tạo ra 429 trước khi chỉnh API client.

### 7.4. Retry-After và exponential backoff

Khi nhận 429:
1. Đọc Retry-After nếu response có header này.
2. Nếu không có, chờ một khoảng tăng dần theo exponential backoff.
3. Thêm random jitter để nhiều client không retry đồng thời.
4. Giới hạn số lần retry và đặt timeout tổng.
5. Đưa request vào queue thay vì tạo vòng lặp retry liên tục.
6. Theo dõi tỷ lệ 429 và thời gian chờ.
7. Không retry mutating request một cách mù quáng nếu chưa biết lần trước đã thực hiện thành công hay chưa.

Ví dụ backoff khái niệm:

```text
attempt 1 -> wait 1 second
attempt 2 -> wait 2 seconds
attempt 3 -> wait 4 seconds
attempt 4 -> wait 8 seconds
attempt 5 -> wait 16 seconds
...
Apply jitter and a maximum wait.
Respect Retry-After when supplied.
```

Các giá trị là ví dụ, không phải lịch retry bắt buộc của Atlassian. Nếu hệ thống liên tục nhận 429, giảm concurrency và điều chỉnh workload thay vì chỉ tăng số lần retry.

### 7.5. Giảm request rate

- Dùng pagination đúng cách, không tải lại toàn bộ danh sách trong mỗi vòng lặp.
- Cache metadata ít thay đổi như project/repository details.
- Dùng batch hoặc endpoint trả embedded objects khi API hỗ trợ.
- Chỉ poll resource khi có thay đổi cần biết; tăng khoảng polling.
- Xếp hàng request và giới hạn concurrency.
- Thêm khoảng nghỉ giữa các POST/PUT/DELETE; Atlassian Support khuyến nghị tối thiểu khoảng một giây giữa các mutative requests trong bối cảnh tránh rate limit.
- Tránh nhiều pipeline hoặc bot cùng gọi một endpoint bằng một identity.
- Theo dõi X-RateLimit-NearLimit nếu có.
- Xử lý pagination link next hoặc nextPageStart thay vì gọi lặp cùng trang.

Không tạo nhiều token hoặc account chỉ để né rate limit. Hãy thiết kế workload và identity phù hợp với phạm vi quyền, audit và chính sách tổ chức.

## 8. Đọc response body và headers

### 8.1. Bitbucket Cloud REST API 2.0

API 2.0 chuẩn hóa error response thành JSON có dạng:

```json
{
  "type": "error",
  "error": {
    "message": "Short description",
    "fields": {
      "fieldName": [
        "Validation message"
      ]
    },
    "detail": "Additional explanation",
    "id": "unique-error-id",
    "data": {
      "extra": "Endpoint-specific information"
    }
  }
}
```

Các trường có ý nghĩa:
- message: mô tả ngắn; luôn có mặt.
- fields: thông tin validation cho field, thường với POST/PUT.
- detail: giải thích chi tiết nếu được cung cấp.
- id: mã lỗi duy nhất trong hệ thống log Bitbucket; giữ lại khi cần gửi Support.
- data: thông tin bổ sung tùy endpoint.

Đừng chỉ lưu HTTP status. Error id và detail có thể giúp Atlassian tìm đúng log entry.

### 8.2. Data Center response

Data Center response body có thể khác theo REST resource và phiên bản. Một số endpoint trả JSON error, một số trả thông điệp ngắn hoặc HTML từ proxy/SSO.

Hãy lưu:
- HTTP status.
- Content-Type.
- Response body đã che dữ liệu nhạy cảm.
- WWW-Authenticate nếu có.
- X-Request-Id hoặc request identifier nếu proxy/server cung cấp.
- Server/application version.
- Timestamp và endpoint.

Nếu Content-Type là text/html trong khi mong đợi JSON, kiểm tra xem request có bị chuyển tới login page, reverse proxy hoặc error page hay không.

### 8.3. Xem headers mà không làm lộ token

Dùng curl -i để xem response headers và body. Không bật trace chứa Authorization trong log dùng chung. Khi gửi output cho người khác, che:
- Authorization.
- Cookie/Set-Cookie.
- API token, PAT, OAuth access/refresh token.
- Email hoặc username cá nhân nếu không cần.
- URL có chứa query secret hoặc signed URL.

## 9. Phân biệt lỗi xác thực với lỗi request

Không phải mọi 4xx đều là auth hoặc permission.

| Mã | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| 400 Bad Request | Thiếu field, JSON sai hoặc tham số không hợp lệ | Request body, schema và field validation |
| 401 Unauthorized | Authentication không thành công hoặc trường hợp riêng trong Data Center | Credential, token, permission theo endpoint |
| 403 Forbidden | Thao tác bị từ chối | Scope, resource permission, policy, license |
| 404 Not Found | Endpoint/resource không tìm thấy | URL, slug, project key, version, context path |
| 405 Method Not Allowed | HTTP method không được endpoint hỗ trợ | GET/POST/PUT/DELETE và API reference |
| 409 Conflict | Trạng thái resource xung đột | Version, PR state, duplicate resource, concurrent update |
| 415 Unsupported Media Type | Content-Type không được hỗ trợ | application/json nếu endpoint yêu cầu |
| 429 Too Many Requests | Rate limit/throttling | Queue, backoff, headers, proxy logs |
| 5xx | Lỗi server hoặc hạ tầng | Status page, logs, retry có kiểm soát và Support |

Ví dụ POST/PUT JSON cần header phù hợp:

```bash
curl --request POST \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"title":"Example pull request"}' \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests"
```

Body trên chỉ minh họa header và cách gửi JSON; endpoint thực tế yêu cầu schema đầy đủ như source/destination branch và title. Đọc endpoint reference trước khi gửi request.

## 10. Pagination và polling để tránh 429

### 10.1. Bitbucket Cloud pagination

Cloud REST API thường trả next URL khi còn trang tiếp theo. Hãy đi theo URL đó đến khi không còn next; không tự tăng page number nếu endpoint dùng cursor hoặc URL paging.

Mẫu logic:

```text
response = GET first_page

while response.next exists:
    process(response.values)
    response = GET response.next
```

Đừng gọi lại trang đầu trong mỗi vòng lặp hoặc đặt page size quá lớn khi endpoint có giới hạn.

### 10.2. Data Center pagination

Nhiều Data Center endpoints dùng start, limit, isLastPage và nextPageStart.

Mẫu logic:

```text
start = 0

repeat:
    page = GET endpoint?start=start&limit=100
    process(page.values)

    if page.isLastPage:
        stop

    start = page.nextPageStart
```

Kiểm tra response schema cụ thể vì không phải endpoint nào cũng dùng cùng pagination format.

### 10.3. Polling hợp lý

Ví dụ xấu: bot gọi API mỗi giây để kiểm tra pipeline hoặc PR dù không có thay đổi.

Tối ưu:
- Dùng webhook nếu event phù hợp và webhook có thể bảo đảm delivery/retry.
- Nếu phải poll, tăng interval theo trạng thái và thời gian chờ.
- Dùng updated_on, status hoặc cursor để chỉ truy vấn phần thay đổi.
- Cache dữ liệu tĩnh.
- Phân tán lịch chạy của nhiều bot.
- Có circuit breaker khi tỷ lệ 429/5xx tăng cao.

Webhook cũng có API quota riêng cho một số thao tác quản lý webhook. Đừng thay polling bằng cách liên tục tạo/xóa webhook.

## 11. Quy trình chẩn đoán theo từng bước

Dùng quy trình sau cho mỗi incident:

1. **Xác định nền tảng:** Cloud hay Data Center, version và API base URL.
2. **Tái hiện tối thiểu:** một request GET đọc resource ít rủi ro.
3. **Ghi request:** method, endpoint, query parameters, Content-Type và thời gian.
4. **Đọc status/body/headers:** lưu error message, error id và rate-limit headers.
5. **Xác minh identity:** token type, principal và expiry.
6. **Xác minh authorization:** token scope và quyền resource.
7. **Xác minh định danh:** workspace, project, repository, slug, UUID và context path.
8. **Kiểm tra hạ tầng:** proxy, SSO, WAF, network và TLS.
9. **Kiểm tra tải:** request rate, concurrency, polling và pagination.
10. **Thực hiện một thay đổi có kiểm soát:** sửa đúng một nguyên nhân giả định.
11. **Chạy lại request:** dùng cùng endpoint và ghi kết quả.
12. **Lưu kết luận:** nguyên nhân gốc, cách sửa, owner và biện pháp phòng ngừa.

Không thay token, permission, URL và proxy cùng lúc. Nếu request thành công sau nhiều thay đổi đồng thời, bạn sẽ không biết nguyên nhân gốc và dễ lặp lại lỗi.

## 12. Ví dụ incident thực tế

### 12.1. Bot tạo PR nhận 401

**Triệu chứng:** job CI gọi POST tạo pull request và nhận 401.

**Điều tra:**
- Xác định API là Bitbucket Cloud.
- Script đang dùng Bitbucket username và app password cũ.
- Tại thời điểm hiện tại, Basic auth REST API yêu cầu Atlassian account email và API token.
- Token mới tạo chưa có Pull requests: Write scope.

**Khắc phục:**
1. Tạo API token mới với scopes tối thiểu cần thiết.
2. Lưu token trong CI secret store.
3. Đặt email Atlassian account làm username.
4. Dùng token làm password trong Basic auth.
5. Chạy GET repository trước.
6. Sau đó chạy POST PR với body hợp lệ.
7. Thu hồi credential cũ và cập nhật runbook.

### 12.2. GET repository thành công nhưng POST PR nhận 403

**Triệu chứng:** automation đọc được repository nhưng không tạo được PR.

**Nguyên nhân có thể:** token chỉ có read repository scope, thiếu PR write scope hoặc principal không có quyền cần thiết.

**Khắc phục:**
- Đối chiếu endpoint PR với token permission reference.
- Bổ sung scope PR write cần thiết cho token.
- Xác nhận token/user có quyền trên repository.
- Kiểm tra source branch và destination branch.
- Test POST trên repository thử nghiệm.
- Giữ quyền token ở mức tối thiểu.

### 12.3. Repository private trả 404

**Triệu chứng:** API trả 404 nhưng repository hiển thị trong UI của quản trị viên.

**Nguyên nhân có thể:**
- Script dùng workspace slug cũ.
- Repository đã chuyển workspace hoặc đổi slug.
- Token không có quyền đọc resource.
- API URL dùng nhầm repository display name thay cho slug.

**Khắc phục:**
- Mở repository bằng admin và xác nhận slug/workspace.
- Lấy link/API self URL từ UI/API.
- Gọi cùng endpoint bằng token admin đã được phê duyệt.
- So sánh permission của service account.
- Sửa mapping trong automation.

### 12.4. Báo cáo repository nhận 429

**Triệu chứng:** job đêm liệt kê hàng nghìn repositories và commits, sau một thời gian nhận 429.

**Nguyên nhân có thể:**
- Một job lặp lại các trang đầu.
- Nhiều worker cùng gọi endpoint repository bằng một identity.
- Polling quá thường xuyên.
- Không có queue hoặc cache.

**Khắc phục:**
- Dùng pagination link.
- Lưu cursor/checkpoint.
- Giảm concurrency.
- Cache project/repository metadata.
- Thêm exponential backoff và jitter.
- Theo dõi rate-limit headers.
- Chia job theo workspace hoặc thời gian, không vượt giới hạn của từng resource.

### 12.5. Data Center trả 403 sau thay đổi license

**Triệu chứng:** một số thao tác quản trị REST API trả 403 sau thay đổi license hoặc user limit.

**Điều tra:**
- Đọc response body và endpoint documentation.
- Xác nhận license hiện tại và licensed users.
- Xem thao tác có làm giảm quyền quản trị của principal không.
- Kiểm tra Bitbucket application logs cùng thời điểm.

**Khắc phục:** xử lý license hoặc permission state theo hướng dẫn quản trị. Không cấp thêm quyền repository cho user nếu nguyên nhân thực tế là license limit.

## 13. Logging, monitoring và escalation

### 13.1. Log tối thiểu cần có

Mỗi API call trong automation nên ghi:
- Timestamp UTC.
- Service/job name và version.
- HTTP method và endpoint đã loại bỏ secret.
- Status code.
- Duration.
- Retry count.
- Error message và error ID nếu có.
- Principal/token label không chứa token value.
- Workspace/project/repository identifier.
- Rate-limit headers nếu có.

Không log:
- Raw Authorization header.
- API token/PAT/OAuth token.
- Cookie/session ID.
- Password hoặc private key.
- Payload chứa source code hoặc dữ liệu nhạy cảm nếu không cần.

### 13.2. Metrics nên theo dõi

| Metric | Mục đích |
| --- | --- |
| Request count theo endpoint/status | Nhìn thấy endpoint thường lỗi |
| 401 rate | Phát hiện token expiry hoặc credential regression |
| 403 rate | Phát hiện scope/permission/policy change |
| 404 rate | Phát hiện slug drift hoặc endpoint sai |
| 429 rate | Phát hiện quota/throttling |
| Request latency p50/p95/p99 | Phát hiện suy giảm hiệu năng |
| Retry count và retry success | Kiểm tra backoff có hiệu quả |
| Token expiry date | Chủ động rotate credential |
| Pagination pages processed | Phát hiện job không đi hết dữ liệu |
| Webhook delivery failure | Kiểm tra tích hợp event-driven |

Tạo cảnh báo khi tỷ lệ 401/403/404/429 tăng bất thường so với baseline, không chỉ khi một request đơn lẻ thất bại.

### 13.3. Khi nào cần Atlassian Support?

Escalate khi:
- Request đúng endpoint, auth và permission nhưng vẫn lỗi lặp lại.
- Nhiều user hoặc nhiều workspace gặp lỗi cùng lúc.
- Có 5xx hoặc lỗi dịch vụ diện rộng.
- Data Center REST API trả kết quả bất thường so với tài liệu/version.
- Cloud rate limiting không giải thích được bằng workload và headers.
- Cần xác định error ID hoặc request trong backend logs.

Chuẩn bị:
1. Product: Bitbucket Cloud hoặc Data Center.
2. Data Center version/build nếu áp dụng.
3. Endpoint và HTTP method.
4. Timestamp UTC và timezone.
5. Status code, response body đã che thông tin nhạy cảm.
6. Response headers có liên quan.
7. Error ID/request ID.
8. Token type và scopes (không gửi token value).
9. Principal và permission đã kiểm tra.
10. Các bước tái hiện tối thiểu.

## 14. Bài thực hành: điều tra bốn mã lỗi

### 14.1. Bối cảnh

Một nhóm DevOps vận hành automation cho workspace acme-platform. Trong cùng một ngày, nhóm nhận được bốn lỗi:

| Incident | Request | Response |
| --- | --- | --- |
| A | GET repository Cloud | 401 |
| B | POST tạo PR Cloud | 403 |
| C | GET repository Data Center | 404 |
| D | GET commits Cloud chạy hàng loạt | 429 |

### 14.2. Phần A — Điều tra 401

Token hiện tại được lưu trong pipeline. Hãy xác định:
- Token là API token, OAuth hay access token?
- Nếu dùng Basic auth Cloud, username phải là gì?
- Token có hết hạn hoặc thiếu scope không?
- Có thể kiểm tra bằng GET endpoint nào trước khi chạy POST?

Viết kết luận nguyên nhân và cách cập nhật secret mà không để lộ token.

### 14.3. Phần B — Điều tra 403

GET repository thành công, POST tạo PR bị từ chối.

Hãy kiểm tra:
- Scope repository và PR.
- Quyền của user/service account.
- Token có thuộc đúng workspace/repository không.
- Source/destination branch có hợp lệ không.
- Response body có message, detail hoặc fields gì?

Đề xuất permission tối thiểu để bot tạo PR.

### 14.4. Phần C — Điều tra 404

Data Center URL đang dùng:

```text
https://bitbucket.example.com/rest/api/latest/projects/PLAT/repos/backend-service
```

UI cho thấy repository vẫn tồn tại. Hãy kiểm tra:
- Instance có context path hay không.
- Project key có đúng không.
- Repository slug có đổi không.
- Token/user có quyền truy cập không.
- API version có hỗ trợ resource không.
- Admin request có trả 200 không?

### 14.5. Phần D — Điều tra 429

Job gọi API theo vòng lặp 10 worker và mỗi worker poll commit list liên tục.

Hãy đề xuất:
- Pagination strategy.
- Queue/concurrency limit.
- Cache.
- Backoff và jitter.
- Cách ghi rate-limit headers.
- Cách xác định quota đang áp dụng cho token/identity.
- Điều kiện dừng job để tránh tiếp tục tạo tải.

### 14.6. Biên bản incident

```text
Incident ID: [id]
Product: [Cloud / Data Center]
Version: [version if applicable]
Timestamp UTC: [time]
HTTP method: [GET / POST / PUT / DELETE]
Endpoint: [sanitized path]
Status: [401 / 403 / 404 / 429]
Response message: [sanitized]
Error ID: [id or none]
Auth method: [API token / OAuth / access token / PAT]
Principal: [service account or token label]
Scopes/permissions checked: [list]
Resource identity checked: [workspace/project/repo]
Headers: [relevant response headers]
Proxy/gateway involved: [yes/no/unknown]
Root cause: [cause]
Resolution: [action]
Validation: [request/test and result]
Preventive action: [monitoring/runbook]
Owner: [role]
```

## 15. Câu hỏi tự kiểm tra

1. Vì sao phải xác định Cloud hay Data Center trước khi xử lý mã lỗi?
2. 401 và 403 khác nhau thế nào trong trường hợp Cloud thông thường?
3. Vì sao Data Center REST API có thể dùng 401 cho trường hợp user thiếu resource permission?
4. 403 ở Data Center có thể liên quan đến license trong tình huống nào?
5. Từ ngày 09/06/2026, Basic authentication với Cloud REST API dùng credential nào?
6. API token tài khoản khác repository access token như thế nào?
7. Vì sao user có quyền Admin nhưng API vẫn có thể trả 403?
8. Scope repository Read có tự động cho phép đọc pull request không?
9. Khi nào OAuth token cần refresh?
10. Những nguyên nhân nào có thể làm endpoint trả 404?
11. Vì sao display name và repository slug có thể khác nhau?
12. Data Center context path ảnh hưởng URL API ra sao?
13. Vì sao không kết luận repository đã bị xóa chỉ từ 404?
14. Rate limit Cloud được tính theo cửa sổ thời gian nào?
15. Anonymous request có giới hạn thế nào theo tài liệu hiện hành?
16. Scaled rate limits yêu cầu điều kiện plan/user/token gì?
17. X-RateLimit-Limit có nghĩa là số request còn lại hay tổng giới hạn?
18. Vì sao không áp dụng quota Cloud cho Data Center?
19. Khi nhận 429, nên dùng Retry-After và exponential backoff ra sao?
20. Vì sao không retry POST/DELETE một cách mù quáng?
21. Pagination và cache giúp giảm 429 thế nào?
22. Những trường nào cần ghi lại để gửi Atlassian Support?

## 16. Checklist hoàn thành

- [ ] Tôi xác định được API thuộc Bitbucket Cloud hay Data Center.
- [ ] Tôi ghi lại method, URL, status, body, headers và timestamp.
- [ ] Tôi biết 401 thường liên quan authentication nhưng cần xét endpoint semantics của Data Center.
- [ ] Tôi xác thực Cloud bằng Atlassian email + API token khi dùng Basic auth.
- [ ] Tôi biết app passwords không còn là phương thức phù hợp cho Cloud REST API hiện tại.
- [ ] Tôi phân biệt API token, OAuth token, repository/project/workspace access token và Data Center PAT.
- [ ] Tôi kiểm tra token expiry, scope và resource association.
- [ ] Tôi kiểm tra quyền user/group ở workspace, project và repository.
- [ ] Tôi biết 403 có thể liên quan scope, permission, policy hoặc license.
- [ ] Tôi kiểm tra workspace slug, project key, repository slug, UUID và context path khi gặp 404.
- [ ] Tôi không kết luận resource bị xóa chỉ dựa trên 404.
- [ ] Tôi phân biệt Cloud API rate limits với throttling ở Data Center.
- [ ] Tôi biết rate limits Cloud dùng rolling one-hour window và thay đổi theo resource.
- [ ] Tôi theo dõi X-RateLimit-Limit, X-RateLimit-Resource và X-RateLimit-NearLimit khi có.
- [ ] Tôi triển khai queue, pagination, cache, concurrency limit và exponential backoff.
- [ ] Tôi không retry mutation mù quáng hoặc ghi lộ token trong logs.
- [ ] Tôi lưu error ID/request ID và bằng chứng cần thiết cho Support.
- [ ] Tôi có runbook xử lý 401, 403, 404 và 429 cho automation.

**Kết luận:** Xử lý REST API lỗi hiệu quả bắt đầu bằng việc xác định đúng sản phẩm, request và principal. Với 401, kiểm tra credential và cách xác thực; với 403, đối chiếu token scope, resource permission và policy; với 404, xác minh endpoint cùng định danh resource; với 429, giảm tải và retry có kiểm soát. Bitbucket Cloud và Data Center có các chi tiết khác nhau, vì vậy hãy dùng tài liệu đúng nền tảng/phiên bản và giữ lại response evidence để chẩn đoán có thể tái hiện.

## Tài liệu tham khảo chính thức

- [The Bitbucket Cloud REST API — Authentication methods and errors](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Using API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [API token permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/)
- [API request limits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/)
- [Bitbucket Cloud Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)
- [Getting 401 HTTP error when using Basic authentication with Bitbucket Cloud REST APIs](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/)
- [The Bitbucket Data Center REST API — Authentication and errors](https://developer.atlassian.com/server/bitbucket/rest/v1004/)
- [Personal access tokens — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver076/personal-access-tokens-1026534797.html)
- [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/)
