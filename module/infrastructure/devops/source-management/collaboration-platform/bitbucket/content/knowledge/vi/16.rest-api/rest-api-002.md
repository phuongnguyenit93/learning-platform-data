# Chọn phương thức xác thực và phạm vi quyền theo endpoint

Một công cụ nội bộ muốn đọc danh sách pull request (PR) trong Bitbucket; một bot khác cần tạo PR; hệ thống CI lại cần xem kết quả Pipelines và đôi khi kích hoạt một pipeline. Cả ba đều gọi **Bitbucket REST API**, nhưng **không nên dùng chung một credential có quyền quản trị toàn workspace**. Cách chọn đúng là đi từ **endpoint cần gọi**, tra **nhóm scope của cơ chế xác thực**, rồi cấp đúng **danh tính và phạm vi tài nguyên** cần thiết.

Bài thuộc chương **REST API** của mô-đun **COLLABORATION_BITBUCKET**: tổ chức cộng tác qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Ví dụ chính sử dụng **Bitbucket Cloud REST API 2.0** tại `https://api.bitbucket.org/2.0`. **Bitbucket Data Center có endpoint và cơ chế token/permission riêng**, vì vậy cần đối chiếu tài liệu của sản phẩm trước khi áp dụng. Tên workspace và repository trong bài là dữ liệu giả định.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **authentication** (xác thực), **authorization** (ủy quyền) và **scope**.
2. Phân biệt **API token gắn với tài khoản**, **OAuth 2.0 access token** và **repository/project/workspace access token** của Bitbucket Cloud.
3. Nhận ra hai hệ tên scope **OAuth/Connect kiểu `repository`** và **API token/Forge kiểu `read:repository:bitbucket`**; không tự thay thế lẫn nhau.
4. Đọc chính xác yêu cầu scope ở trang tài liệu **từng endpoint**, kể cả endpoint cần **nhiều scope**.
5. Lựa chọn thông tin xác thực cho tình huống chỉ đọc repository, đọc/tạo PR, xem/chạy Pipelines, quản lý webhook hoặc branch restrictions.
6. Thực hiện lời gọi GET an toàn bằng `curl` với Bearer hoặc Basic phù hợp, không để lộ secret.
7. Phân biệt quyền API token với **repository permissions**, **branch restrictions** và **merge checks**; xử lý lỗi 401, 403 và 404 có phương pháp.
8. Thiết kế cấp phát, thu hồi, xoay vòng và giám sát credential theo nguyên tắc **ít quyền nhất**.

## 2. Xác thực thành công chưa có nghĩa được phép thao tác

Ba câu hỏi cần được trả lời **riêng**:

1. **Bạn là ai?** Một người dùng Bitbucket, ứng dụng OAuth được ủy quyền, hay một token đại diện repository/project/workspace?
2. **Credential được phép gọi loại API nào?** Các **scopes** như `read:pullrequest:bitbucket`, `write:pipeline:bitbucket`, `repository:admin`.
3. **Danh tính đó được thao tác trên tài nguyên nào và trong điều kiện nào?** Repository private có cấp quyền không? Nhánh `main` có bị branch restriction bảo vệ không? PR có đáp ứng merge checks không?

```mermaid
flowchart TD
    A["Chọn nghiệp vụ<br/>ví dụ đọc PR"]
    B["Tra đúng endpoint<br/>GET /pullrequests"]
    C["Chọn cơ chế xác thực<br/>API token / OAuth / access token"]
    D["Cấp scope đúng hệ tên<br/>read:pullrequest hoặc pullrequest"]
    E["Kiểm tra danh tính và<br/>phạm vi repository"]
    F["Gửi HTTPS request"]
    G{"API cho phép?"}
    H["Xử lý response<br/>không lộ secret"]
    I["401/403/404<br/>chẩn đoán từng lớp"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Có"| H
    G -->|"Không"| I
```

**Ví dụ:** Một API token có `read:repository:bitbucket` có thể đọc mã nguồn mà danh tính được phép truy cập, nhưng **không vì thế mà đọc được các pull request**. Trên Bitbucket Cloud, pull request có **scope riêng**. Ngược lại, chỉ thêm `read:pullrequest:bitbucket` không tạo quyền xem tùy ý mọi repository private trong tổ chức.

### 2.1. Từ khóa cơ bản

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Credential** | Bí mật/đối tượng xác thực được gửi cùng request. | API token, OAuth access token. |
| **Principal** | Danh tính Bitbucket gắn với credential. | Người dùng An, repository access token tên `ci-readonly`. |
| **Scope** | Nhóm thao tác API mà credential hoặc ứng dụng được yêu cầu/cấp. | `read:pullrequest:bitbucket`. |
| **Resource boundary** | Phạm vi đối tượng mà credential có thể truy cập. | Chỉ repository `checkout-api`; toàn project hoặc workspace nếu được cấp. |
| **Repository permission** | Quyền thực tế trên repo, có thể qua thành viên hoặc group. | Read, Write, Admin. |
| **Branch restrictions** | Giới hạn hành động với branch/pattern cụ thể. | Không cho push trực tiếp `main`. |
| **Endpoint** | Một tổ hợp phương thức HTTP và đường dẫn cụ thể. | `GET /repositories/{workspace}/{repo_slug}/pullrequests`. |

Đừng nhầm **HTTP method** với scope: `POST` không luôn cần `write:repository:bitbucket`; ví dụ tạo PR thường cần **PR scopes**, còn gọi một endpoint quản trị có thể cần **Admin** ngay cả khi HTTP method là `GET`.

## 3. Các phương thức xác thực phổ biến của Bitbucket Cloud

### 3.1. Bảng so sánh để lựa chọn

| Phương thức | Đại diện cho ai? | Phạm vi tài nguyên | Trường hợp phù hợp | Điều cần nhớ |
| --- | --- | --- | --- | --- |
| **Atlassian API token có scopes** | **Một tài khoản người dùng**. | Những tài nguyên người dùng đó thực sự có quyền, giới hạn thêm bởi scopes của token. | Script cá nhân, kiểm thử, công cụ nhỏ chạy theo danh tính người dùng. | Với REST: Basic dùng **email Atlassian + API token** hoặc Bearer theo hướng dẫn; token có hạn và không được dùng như mật khẩu đăng nhập web. |
| **OAuth 2.0 authorization code** | Người dùng ủy quyền cho ứng dụng. | Phạm vi người dùng và consumer đã được cấp. | Tích hợp nhiều người dùng, ứng dụng yêu cầu consent, truy cập theo người đang sử dụng. | Access token Bearer, thời hạn ngắn; refresh token cần được bảo vệ. |
| **OAuth 2.0 client credentials** | Danh tính chủ sở hữu OAuth consumer theo cơ chế Bitbucket. | Phạm vi consumer và quyền của principal. | Backend-to-backend dùng consumer đã cấu hình đúng. | Không đồng nhất với việc có quyền Admin; tránh dùng consumer quá rộng. |
| **Repository access token** | Token gắn với **một repository**, không gắn cá nhân. | Chỉ repository đó. | CI/bot chỉ cần một repository, đọc mã hoặc thao tác PR theo scopes. | Dùng hệ scope resource-token/legacy, không phải tên scope granular của API token. |
| **Project access token** | Token gắn với một project. | Một project cùng các repository thuộc project. | Dịch vụ quản lý nhiều repository trong một project. | Là tính năng **Bitbucket Cloud Premium**; phạm vi rộng hơn repository token. |
| **Workspace access token** | Token gắn với một workspace. | Một workspace và các tài nguyên trong đó theo scopes. | Tích hợp cấp workspace có trách nhiệm rõ ràng. | **Premium**; tác động lớn hơn, không dùng mặc định cho một repo. |

**App passwords đã deprecated** và Atlassian hướng người dùng sang API tokens. Từ **09/06/2026**, theo tài liệu hỗ trợ Atlassian, **API token là lựa chọn cho Basic authentication với Bitbucket Cloud REST APIs**; không thiết kế tích hợp mới dựa trên app passwords. OAuth 2.0 và resource access tokens vẫn là những cơ chế khác với mục đích riêng. **Không dùng mật khẩu Atlassian/SSO thường** thay token cho API.

### 3.2. API token cá nhân

API token là credential có scopes được đặt khi tạo, gắn với tài khoản Atlassian:

- Khi gọi **REST API bằng Basic**, **username là email Atlassian**, **password là API token**. Không dùng Bitbucket username hoặc **tên token** vào chỗ email.
- Bitbucket Cloud cũng hỗ trợ **`Authorization: Bearer {api_token}`** theo tài liệu hỗ trợ API tokens. Với Bearer, không cần email trong request.
- Trong **Git HTTPS CLI**, cách nhập danh tính khác REST: dùng **Bitbucket username** và API token theo hướng dẫn Git của Atlassian. Không nhầm hai cách.
- Token chỉ có thể xem vào lúc tạo; không thể chỉnh lại scopes. Nếu thiếu scope hoặc bị lộ, tạo token mới với bộ scopes đúng, chuyển dịch rồi thu hồi token cũ.
- API token có **ngày hết hạn**, tài liệu Cloud nêu thời hạn tối đa một năm tại thời điểm tạo.

**Khi nên chọn:** một developer cần script lấy danh sách các PR của repository mà chính họ có quyền. **Khi không nên chọn:** một dịch vụ CI chạy tập trung lâu dài dùng **API token cá nhân của trưởng nhóm**, vì vòng đời và quyền token phụ thuộc tài khoản con người.

### 3.3. Repository/project/workspace access tokens

Các access tokens loại này **gắn với tài nguyên** chứ không phải user account và thường phù hợp hơn cho automation:

- **Repository token** giới hạn vào một repo cụ thể; phù hợp trước tiên cho CI chỉ làm việc với `checkout-api`.
- **Project token** giới hạn trong project; chỉ chọn khi thật sự cần nhiều repo cùng project.
- **Workspace token** rộng nhất; dùng khi tích hợp thực sự cần phạm vi workspace và có kiểm soát chặt.
- Token có thể có expiry, **không xem lại hoặc chỉnh sửa secret/scopes sau khi tạo**; có thể rotate/revoke theo tính năng được cung cấp.
- Bitbucket hiển thị tên resource token như một principal riêng khi token tạo comment, commit hoặc merge, giúp phân biệt nó với tài khoản cá nhân.
- Access tokens loại này có các **scope kiểu `repository`, `pullrequest`, `pipeline`, `webhook`** trên các màn hình/REST API tương ứng; không đồng nhất với `read:repository:bitbucket` của API token.

**Giới hạn chức năng:** Resource access tokens không truy vấn/chỉnh sửa tùy ý repository/project/workspace permissions như người quản trị, ngay cả khi có scope tưởng như tương đương; Atlassian cũng nêu một số API như thao tác deploy keys không hỗ trợ access tokens này. Nếu endpoint không hỗ trợ token đang dùng, **không tự tăng thành Admin** mà phải đối chiếu hỗ trợ cơ chế xác thực của endpoint.

### 3.4. OAuth 2.0 cho ứng dụng

OAuth consumer có **client ID/key**, **client secret**, danh sách scopes và luồng cấp access token:

- **Authorization code:** ứng dụng điều hướng người dùng tới Bitbucket để đồng ý rồi đổi authorization code lấy token; phù hợp tích hợp có người dùng.
- **Client credentials:** dịch vụ backend trao đổi client credentials lấy access token theo quyền của chủ consumer; phù hợp một số tích hợp server-to-server.
- Access token gửi bằng `Authorization: Bearer ...` đến `https://api.bitbucket.org`. Theo tài liệu cập nhật, từ **04/05/2026**, các yêu cầu OAuth 2.0 authenticated API phải tới host đó với **Bearer header**.
- OAuth access tokens có thời hạn ngắn (tài liệu hỗ trợ nêu khoảng **hai giờ**); lưu và dùng **refresh token** đúng cơ chế khi cấp.
- Scopes được cấu hình trên **OAuth consumer**. Bitbucket không coi yêu cầu token với scope subset là cách tự cắt bớt scopes đã cấp cho consumer ở từng lần gọi; cần tách consumer hoặc thiết kế cấp quyền khác nếu muốn giảm quyền thực tế.

**Không dùng OAuth 2.0 Resource Owner Password Credentials grant**: Bitbucket Cloud đã ngừng hỗ trợ grant này. Với ứng dụng mới, chọn luồng đang được Atlassian hỗ trợ và phù hợp mô hình danh tính.

## 4. Có **hai hệ tên scope** cần phân biệt

Trang tài liệu Bitbucket Cloud REST API hiện phân loại scope ở từng endpoint thành hai nhóm:

1. **OAuth 2.0 / Connect app scopes:** ví dụ `repository`, `pullrequest`, `pullrequest:write`, `repository:admin`.
2. **Forge app / API Token scopes:** ví dụ `read:repository:bitbucket`, `read:pullrequest:bitbucket`, `write:pullrequest:bitbucket`.

Repository/project/workspace access tokens dùng nhóm quyền tên **legacy/resource scopes** hiển thị trong tài liệu **Access tokens**, ví dụ `repository`, `pullrequest`, `pipeline`. Khi chọn scopes cho resource token, tra danh sách được cấp cho chính loại token đó; không dán tên granular từ phần API Token vào chỗ legacy scope rồi cho rằng tương đương.

| Nghiệp vụ | OAuth/Connect hoặc resource-token legacy scope tương ứng | Forge/API-token granular scope tương ứng |
| --- | --- | --- |
| Đọc repository/source | `repository` | `read:repository:bitbucket` |
| Ghi repository/source | `repository:write` | `write:repository:bitbucket` |
| Quản trị branch restrictions | `repository:admin` | `admin:repository:bitbucket` |
| Đọc PR | `pullrequest` | `read:pullrequest:bitbucket` |
| Tạo/cập nhật/merge PR | `pullrequest:write` | Thường cần **cả** `read:pullrequest:bitbucket` **và** `write:pullrequest:bitbucket` theo endpoint. |
| Xem Pipelines | `pipeline` | `read:pipeline:bitbucket` |
| Kích hoạt/chỉnh Pipelines | `pipeline:write` | Một số endpoint cần **cả** `read:pipeline:bitbucket` và `write:pipeline:bitbucket`. |
| Đọc webhook | `webhook` | `read:webhook:bitbucket` |
| Tạo webhook | `webhook` (và scopes cho event được đăng ký) | `read:webhook:bitbucket` và `write:webhook:bitbucket`; kiểm tra thêm yêu cầu event. |

### 4.1. Không tự suy ra scope này bao gồm scope khác

Ở hệ **legacy OAuth**, `repository:write` có thể ngầm bao gồm `repository`; `pullrequest:write` có quan hệ với `pullrequest` theo tài liệu scopes. **Tuy nhiên điều này không áp dụng máy móc cho nhóm granular.**

Ở hệ **granular API token/Forge**:

- `write:repository:bitbucket` **không tự bao gồm** `read:repository:bitbucket`.
- `admin:repository:bitbucket` **không tự bao gồm** quyền đọc source hoặc ghi mã.
- `read:repository:bitbucket` **không cấp** quyền đọc Pull Request API.
- `write:pullrequest:bitbucket` **không tự suy ra** `write:repository:bitbucket`.

Nếu endpoint liệt kê **hai scope**, cấp đủ **hai scope**, thay vì chỉ thấy từ `write` rồi nghĩ đã bao gồm `read`. Đồng thời, ngay cả khi có scope đúng, API vẫn kiểm tra quyền thực tế của principal và các quy tắc áp dụng trên repository/branch.

## 5. Cách đọc yêu cầu scope của một endpoint

**Quy trình chuẩn trước khi xin token:**

1. Mở [Bitbucket Cloud REST API reference](https://developer.atlassian.com/cloud/bitbucket/rest/).
2. Tìm đúng **resource và operation**: ví dụ *Pullrequests → List pull requests*, không chỉ “Pull request API”.
3. Kiểm tra **HTTP method + path**. `GET /pullrequests` khác `POST /pullrequests`, và `POST /pullrequests/{id}/merge` lại khác.
4. Tìm mục **Scopes** trong chính operation ấy.
5. Chọn đúng **cột hệ scope** theo credential định dùng: OAuth/Connect, Forge/API token, hoặc danh sách resource access token hỗ trợ.
6. Kiểm tra tài liệu **Request body**, **HTTP responses** và các hạn chế riêng của operation.
7. Xác nhận người/token có quyền trong repository, đúng target branch và quy trình (như branch restrictions/merge checks) trước khi gọi.
8. Chỉ cấp scopes **thực sự cần**, kiểm chứng bằng một API read-only trước và ghi lại lý do cấp quyền.

### 5.1. Ma trận endpoint đã đối chiếu với tài liệu Cloud

| Nghiệp vụ và operation | Phương thức + path (sau `/2.0`) | OAuth/Connect scopes | API token/Forge granular scopes |
| --- | --- | --- | --- |
| Lấy thông tin repository | `GET /repositories/{workspace}/{repo_slug}` | `repository` | `read:repository:bitbucket` |
| Lấy một commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}` | `repository` | `read:repository:bitbucket` |
| Liệt kê pull requests | `GET /repositories/{workspace}/{repo_slug}/pullrequests` | `pullrequest` | `read:pullrequest:bitbucket` |
| Tạo pull request | `POST /repositories/{workspace}/{repo_slug}/pullrequests` | `pullrequest:write` | `read:pullrequest:bitbucket` + `write:pullrequest:bitbucket` |
| Merge pull request | `POST /repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/merge` | `pullrequest:write` | `read:pullrequest:bitbucket` + `write:pullrequest:bitbucket` |
| Liệt kê Pipelines | `GET /repositories/{workspace}/{repo_slug}/pipelines` | `pipeline` | `read:pipeline:bitbucket` |
| Kích hoạt PR Pipeline theo operation tương ứng | `POST /repositories/{workspace}/{repo_slug}/pipelines` | `pipeline:write` | `read:pipeline:bitbucket` + `write:pipeline:bitbucket` |
| Liệt kê branch restrictions | `GET /repositories/{workspace}/{repo_slug}/branch-restrictions` | `repository:admin` | `admin:repository:bitbucket` |
| Xem repository webhooks | `GET /repositories/{workspace}/{repo_slug}/hooks` | `webhook` | `read:webhook:bitbucket` |
| Tạo repository webhook | `POST /repositories/{workspace}/{repo_slug}/hooks` | `webhook` + scope phù hợp loại sự kiện | `read:webhook:bitbucket` + `write:webhook:bitbucket`; xem thêm yêu cầu của event. |

**Lưu ý khi đọc bảng:** Phần tên scope và một số cặp scope phụ thuộc **loại token**. Bảng tập trung vào ví dụ điển hình, không phải lời cam kết mọi token có scope tương ứng sẽ dùng được mọi endpoint. Đặc biệt, **resource access token** có các hạn chế riêng về permissions APIs và các thao tác nhất định.

### 5.2. GET không có nghĩa chỉ cần scope Read

`GET /branch-restrictions` là ví dụ quan trọng: thao tác đọc danh sách cấu hình bảo vệ branch cần scope **`repository:admin`** hoặc `admin:repository:bitbucket`. Đó là thông tin quản trị, không phải nội dung repository thông thường.

Vì vậy **không cấp `admin:repository:bitbucket`** cho mọi dashboard chỉ vì chúng đều dùng GET; dashboard đọc PR có thể chỉ cần `read:pullrequest:bitbucket`. Nếu người vận hành thật sự cần kiểm tra chính sách branch, thiết kế một ứng dụng/credential quản trị riêng hoặc một báo cáo được ủy quyền.

### 5.3. POST không có nghĩa luôn cần Repository Write

`POST /pullrequests` và `POST /pullrequests/{id}/merge` dùng **PR scopes**, không mặc định đòi `write:repository:bitbucket` trong danh sách scope operation. Tuy nhiên, tạo/merge PR **vẫn cần các quyền và điều kiện nghiệp vụ** tương ứng:

- Tài khoản không có quyền trên repository/private project vẫn bị chặn.
- Branch restrictions có thể giới hạn ai được merge vào `main`.
- Merge checks có thể cảnh báo hoặc chặn merge tùy gói/cấu hình.
- Nếu repository có active merge queue, API merge PR có thể **đưa PR vào queue** và trả `202 Accepted`, không có nghĩa merge đã hoàn tất.

Không dùng scope rộng để vượt qua quy trình code review.

## 6. Chọn credential theo tình huống công việc

| Tình huống | Phương án ưu tiên | Scope và phạm vi tối thiểu cần xem | Tránh |
| --- | --- | --- | --- |
| Developer thử GET repo/PR trong terminal | **API token cá nhân** có scopes phù hợp. | `read:repository:bitbucket` cho repo; thêm `read:pullrequest:bitbucket` nếu đọc PR. | Dùng token Admin, dùng app password cũ. |
| Bot đọc PR trong **một** repo | **Repository access token** nếu endpoint hỗ trợ. | `pullrequest` và phạm vi repository duy nhất. | Workspace token cho một nhiệm vụ nhỏ. |
| Bot mở PR tự động trong **một** repo | Repository access token hoặc principal tự động được phép, có quyền PR phù hợp. | `pullrequest:write` theo hệ resource-token; quyền repo và policy áp dụng. | Token của cá nhân nghỉ việc, push/merge ngoài quy trình. |
| Ứng dụng web phục vụ nhiều người | **OAuth 2.0 authorization code**. | Consumer scopes theo nghiệp vụ người dùng. | Một API token cá nhân chia sẻ cho mọi khách hàng. |
| CI giám sát pipeline trên nhiều repo cùng project | **Project access token** khi có Premium và endpoint hỗ trợ, hoặc OAuth/service integration được duyệt. | `pipeline` trong project, không cần workspace-wide. | Scopes `repository:delete` hoặc `pipeline:write` nếu chỉ đọc. |
| Công cụ bảo vệ branch restrictions | Credential **quản trị được phê duyệt**. | Endpoint yêu cầu `repository:admin` / `admin:repository:bitbucket` và quyền thực tế. | Nhúng token Admin trong mọi pipeline PR. |
| Hệ thống tạo webhook đăng ký event mới | Credential có quyền quản lý webhook và scopes cần cho loại event. | `webhook` hoặc `read:webhook:bitbucket` + `write:webhook:bitbucket`. | Cấp webhook management cho bot chỉ nhận webhook. |
| Webhook **receiver** nhận payload Bitbucket | **Webhook secret** để xác minh HMAC của sự kiện gửi đến. | Không cần REST token chỉ để kiểm tra chữ ký. | Dùng webhook secret như `Authorization: Bearer` gọi REST API. |
| Pipeline cần đọc mã và đẩy commit | Credential scoped riêng theo repo/branch và cơ chế CI tin cậy. | `repository` + `repository:write` hoặc granular read+write nếu dùng API token. | Cấp quyền Write lên `main` cho mọi PR build. |

**Quy tắc chọn từ hẹp đến rộng:** Nếu một repository token làm được nhiệm vụ thì không cần project token; nếu project token đủ thì không mở toàn workspace. Với ứng dụng truy cập theo từng người dùng, OAuth authorization code thường giúp kiểm soát ai đang cho phép ứng dụng sử dụng quyền.

## 7. Thực hành cấp API token đúng scope

### 7.1. Chuẩn bị

Giả định repository test có:

```text
Workspace: acme-eng
Repository: checkout-api
API base: https://api.bitbucket.org/2.0
```

Người học cần tài khoản có quyền đọc repository đó. Những tên ở trên **chỉ là ví dụ**; không có yêu cầu kết nối tới repository thật trong khi làm bài viết này.

Đối với công việc **chỉ đọc repository và PR**, chọn các scope granular:

- `read:repository:bitbucket` để xem thông tin/source repo.
- `read:pullrequest:bitbucket` để xem PR.

Không thêm `write:repository:bitbucket`, `admin:repository:bitbucket`, `write:pullrequest:bitbucket` hay `delete:repository:bitbucket` vì không cần thiết.

### 7.2. Tạo API token

1. Trong cài đặt tài khoản Atlassian, tìm phần **Security / API tokens**.
2. Tạo một token có tên nhận diện mục đích, ví dụ `bb-pr-reader-lab`.
3. Chọn scopes Bitbucket Cloud như trên, đặt hạn dùng phù hợp chính sách.
4. Sao chép secret **ngay khi tạo** và đưa vào trình quản lý bí mật hoặc môi trường test bảo mật.
5. Xác minh token hoạt động với request **GET** trước khi thử các operation có side effect.

Tài khoản không có quyền đọc repository private sẽ không truy cập được dữ liệu chỉ bằng cách tạo API token có scope Read. Scope không tự cấp thành viên workspace hay quyền repo.

### 7.3. Kiểm thử GET bằng Bearer

Ví dụ chạy trong shell kiểu Bash của máy được phép test; `BB_API_TOKEN` được inject từ secret manager (không viết token thật vào tài liệu):

```bash
export BB_API_BASE="https://api.bitbucket.org/2.0"
export BB_WORKSPACE="acme-eng"
export BB_REPO="checkout-api"

# BB_API_TOKEN phải được cấu hình bí mật từ trước.
test -n "$BB_API_TOKEN" || { echo "Missing token" >&2; exit 1; }

curl --silent --show-error --fail \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json"
```

Lời gọi **chỉ đọc** ở trên không push, không merge, không tạo webhook. Nếu token có đúng scope và danh tính có quyền, API trả thông tin repository. Nếu repository không tồn tại hoặc bị ẩn vì thiếu quyền, response có thể là 404; không suy ra token sai chỉ từ status đó.

**Không bật `set -x`**, `curl -v` hoặc ghi raw headers trên log có nhiều người xem, vì lệnh có thể làm lộ `Authorization`. Khi debug, chỉ log status code, endpoint không có secret, request correlation ID khi có và thông điệp lỗi đã lọc.

### 7.4. Kiểm thử GET pull requests

Với cùng token đã có `read:pullrequest:bitbucket`:

```bash
curl --silent --show-error --fail \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests?state=OPEN" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json"
```

Kết quả là một **paginated collection**; việc response không trả PR nào không đồng nghĩa credential bị lỗi. Có thể không có PR đang Open. Muốn đọc PR Merged hoặc Declined, kiểm tra tham số `state` theo tài liệu endpoint.

### 7.5. Basic với Atlassian email và API token

Khi chính sách của môi trường cần Basic HTTP Auth cho REST API, sử dụng **Atlassian email** chứ không dùng Bitbucket Git username. Ví dụ yêu cầu nhập token qua prompt của `curl`:

```bash
# ATLASSIAN_EMAIL là email tài khoản đã tạo API token.
# Không đưa token trực tiếp vào command line, URL hay shell history.
curl --silent --show-error --fail \
  --user "$ATLASSIAN_EMAIL" \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO" \
  --header "Accept: application/json"
```

`curl` sẽ hỏi password tương ứng; người dùng nhập **API token**, không nhập mật khẩu Atlassian. Cách này phù hợp thử nghiệm tương tác; tự động hóa nên ưu tiên secret manager và mô hình credential phù hợp. **Basic chỉ nên dùng qua HTTPS**; Base64 trong Basic header **không phải mã hóa dữ liệu bí mật**.

## 8. Ví dụ REST API có thay đổi dữ liệu: cần scope riêng

Để tạo PR, Bitbucket Cloud sử dụng:

```http
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

Với **API token granular**, operation này yêu cầu **cả** `read:pullrequest:bitbucket` **và** `write:pullrequest:bitbucket`. Với **OAuth/Connect legacy**, operation ghi `pullrequest:write`. Với repository access token, chọn quyền Pull requests phù hợp trên đúng repo và xác minh endpoint hỗ trợ.

Ví dụ **payload lý thuyết** cho môi trường sandbox:

```json
{
  "title": "PAY-184: Validate cart quantities",
  "description": "Validate non-positive quantities before checkout.",
  "source": {
    "branch": {
      "name": "feature/PAY-184-cart-validation"
    }
  },
  "destination": {
    "branch": {
      "name": "main"
    }
  }
}
```

Nếu cần kiểm thử operation ghi trong repository **sandbox được phê duyệt**, có thể lưu JSON này thành tệp rồi gọi:

```bash
# CHỈ CHẠY trên repository sandbox khi đã được phép tạo PR.
curl --silent --show-error --fail \
  --request POST \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_PR_WRITER_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @create-pr.json
```

**Không dùng token chỉ đọc để thử POST với hy vọng nó “có thể vẫn chạy”**. Nếu thiếu quyền, hãy ghi nhận 401/403/response rồi quay lại đối chiếu scope, không tự nâng token thành Admin. Nếu muốn test API mà không tạo dữ liệu, dùng **GET** với token Read và chỉ thảo luận cấu trúc POST bằng payload ví dụ.

### 8.1. Khi nào operation merge PR cần thêm chính sách?

`POST /pullrequests/{id}/merge` có cùng nhóm PR scopes ghi nêu trên, nhưng phải xem xét:

- Nhánh đích và quyền merge thực tế.
- Branch restrictions về merge via pull request.
- Reviewers, approvals, tasks và merge checks được cấu hình.
- Active merge queue: API có thể trả **`202 Accepted`** và **Location header** để theo dõi tác vụ, **không chứng minh PR đã merge xong**.

Không xây automation chỉ dựa vào một câu “HTTP 2xx = PR đã hoàn tất”. Với operation bất đồng bộ, đọc kết quả task và trạng thái PR sau cùng.

## 9. OAuth 2.0: ứng dụng nhiều người dùng và token ngắn hạn

### 9.1. Authorization code flow ở mức khái niệm

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Ứng dụng
    participant BB as Bitbucket Cloud
    U->>APP: Yêu cầu kết nối Bitbucket
    APP->>BB: Chuyển đến /site/oauth2/authorize
    BB->>U: Hiển thị consent
    U->>BB: Đồng ý scopes của consumer
    BB->>APP: Redirect + authorization code
    APP->>BB: Đổi code lấy access token
    BB-->>APP: Access token / refresh token nếu có
    APP->>BB: API request với Bearer token
    BB-->>APP: Dữ liệu theo scope và quyền
```

Trong triển khai thực tế, phải dùng `state` chống CSRF, xác thực redirect URI, lưu client secret và refresh token trong backend bảo mật, và chỉ dùng flow/option được Bitbucket Cloud hỗ trợ. Đừng đưa client secret vào JavaScript phía trình duyệt hoặc mobile app không thể giữ bí mật.

### 9.2. Các endpoint OAuth

```text
Authorize:
https://bitbucket.org/site/oauth2/authorize

Token exchange/refresh:
https://bitbucket.org/site/oauth2/access_token

Call Bitbucket API:
https://api.bitbucket.org/2.0/...
```

Token exchange dùng thông tin OAuth consumer và grant tương ứng; **request tới REST API dùng `Authorization: Bearer`**, không đưa access token trong query string nếu có thể tránh. Bảo vệ refresh token như một secret có thể kéo dài quyền truy cập.

### 9.3. OAuth scope được chọn khi cấu hình consumer

Trong Bitbucket Cloud, scopes của OAuth consumer xác định quyền ứng dụng có thể xin. Không dựa vào tham số `scope` ở mỗi lần đổi token để đảm bảo token được thu hẹp khi consumer đã được cấp scopes rộng. Tạo các consumers riêng cho tích hợp đọc dữ liệu và tích hợp có quyền ghi nếu tổ chức cần phân tách rõ.

## 10. Token cho automation: lựa chọn giữa repo, project và workspace

### 10.1. Quy tắc phân quyền theo phạm vi

Giả sử tổ chức có:

```text
Workspace: acme-eng
Project:   PAYMENTS
Repos:     checkout-api, billing-worker, payment-webhooks
```

| Nhu cầu của bot | Token nên xem xét | Vì sao |
| --- | --- | --- |
| Đọc PR chỉ ở `checkout-api` | Repository access token | Giảm phạm vi sự cố lộ token xuống một repo. |
| Đọc CI của ba repository trong `PAYMENTS` | Project access token (nếu Premium) | Một project, không cấp toàn workspace. |
| Quản lý nhiều project có phê duyệt rõ | Workspace access token (nếu Premium) | Phạm vi đủ dùng nhưng cần kiểm soát đặc biệt. |
| App cho nhiều người từ những workspace khác nhau | OAuth 2.0 theo người dùng | Tránh dùng token tài nguyên của một workspace cho tất cả. |

Repository access token thường là **điểm bắt đầu tốt** cho một bot chỉ cần một repository. Chỉ nâng phạm vi khi có danh sách endpoint, yêu cầu nghiệp vụ và phê duyệt rõ ràng.

### 10.2. Tạo repository access token

Theo giao diện Bitbucket Cloud hiện hành:

1. Mở đúng repository.
2. Chọn **More actions (…) → Settings**.
3. Trong phần **Security**, chọn **Access tokens**.
4. Chọn **Create access token**.
5. Đặt tên theo nhiệm vụ, ví dụ `checkout-pr-reader`, chọn scopes ít nhất và ngày hết hạn theo chính sách.
6. Lưu giá trị token vào secret manager tại thời điểm tạo; test endpoint đọc.

Trên màn hình chọn quyền resource token, nhóm mục như **Repositories**, **Pull requests**, **Webhooks**, **Pipelines**, **Runners** có thể có mức Read/Write/Admin tùy loại. Đọc mô tả từng scope và endpoint, **không suy ra cấp Repo Admin bao gồm mọi quyền PR**.

### 10.3. Gắn danh tính và quyền thực tế

Một **repository access token** không phải user con người. Một comment do bot tạo có thể xuất hiện dưới tên token đó. Điều này hữu ích để truy vết automation nhưng cũng đòi hỏi quản lý tên, người sở hữu, quy trình rotate và thu hồi sau khi công cụ ngừng dùng.

Nếu tổ chức muốn chỉ một người có quyền merge vào `main`, branch restrictions và quyền merge phải được cấu hình độc lập. Không tự cho một bot quyền merge vào nhánh được bảo vệ chỉ vì bot có token với `pullrequest:write`.

## 11. Xử lý response, phân trang và rate limiting

### 11.1. HTTP status thường gặp

| Mã HTTP | Ý nghĩa thực hành | Kiểm tra trước tiên |
| --- | --- | --- |
| **200 OK** | Operation đọc/trả dữ liệu thành công. | Schema, đúng đối tượng, phân trang. |
| **201 Created** | Đối tượng mới đã được tạo. | ID/Location, người tạo, trạng thái mới. |
| **202 Accepted** | Yêu cầu đã nhận, có thể đang xử lý bất đồng bộ. | Task/status URL, poll có giới hạn, kết quả cuối. |
| **204 No Content** | Operation thành công nhưng không trả body. | Đừng ép parse JSON rỗng. |
| **400 Bad Request** | Payload, query hoặc tên trường không hợp lệ. | API schema, Content-Type, URL encoding. |
| **401 Unauthorized** | Thiếu/sai/hết hạn credential hoặc kiểu xác thực không đúng. | Header, email Basic, token hết hạn, OAuth refresh. |
| **403 Forbidden** | Danh tính đã xác thực nhưng thiếu scope/quyền, hoặc chính sách từ chối. | Endpoint scopes, repo/branch permissions, loại token. |
| **404 Not Found** | Sai URL/resource, hoặc private resource không hiển thị do quyền. | Workspace slug, repo slug, ID, access — không mặc định resource đã bị xóa. |
| **409 Conflict** | Trạng thái đối tượng không cho phép operation hiện tại. | PR/branch state, tình trạng merge hoặc xung đột. |
| **429 Too Many Requests** | Bị giới hạn tốc độ. | Retry/backoff và hướng dẫn rate limits của Atlassian. |
| **5xx** | Lỗi phía server hoặc dịch vụ phụ thuộc. | Retry có giới hạn, idempotency cho write operations, monitoring. |

Không ghi token, header Authorization hoặc payload có dữ liệu nhạy cảm trong log khi chẩn đoán. **403 không phải bằng chứng API token “hỏng”**; nó có thể xác thực tốt nhưng không được phép thao tác.

### 11.2. Phân trang

Các endpoint liệt kê như `GET /pullrequests`, `GET /pipelines` thường trả JSON có mảng `values` cùng `pagelen` và liên kết `next` khi còn dữ liệu:

```json
{
  "pagelen": 2,
  "values": [
    {"id": 41, "title": "Fix checkout"},
    {"id": 42, "title": "Add tests"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/pullrequests?page=2"
}
```

**Đây là dữ liệu minh họa**. Không giả định mọi endpoint đều dùng `page=2`; với API pagination, ưu tiên đi theo **URL `next` do server trả** và giới hạn số trang/đối tượng theo nhu cầu. Khi dùng URL server trả về trong client, chỉ chuyển Authorization tới host API được tin cậy, không cho phép redirect hoặc URL không mong đợi làm lộ token.

### 11.3. Retry đúng cách

- GET/read-only request có thể thử lại khi 429/5xx theo exponential backoff và chỉ dẫn `Retry-After` nếu có.
- POST/PUT/DELETE cần thiết kế **idempotency** hoặc kiểm tra trạng thái trước khi gửi lại; ví dụ tạo PR lặp có thể tạo đối tượng trùng.
- OAuth access token hết hạn cần refresh theo cơ chế OAuth, **không** vòng lặp vô hạn đổi token hay gửi 401 nhiều lần.
- Giới hạn concurrency của automation, tránh để một bot dùng token có quyền rộng spam API và ảnh hưởng toàn workspace.

## 12. Bảo mật token trong Pipelines, runner và tích hợp ngoài

Một credential cho REST API thường cho phép đọc mã, xem PR hoặc thực hiện thao tác ghi — cần xử lý như secret:

- **Lưu trong secured variables hoặc secret manager**, không commit vào `bitbucket-pipelines.yml`, file `.env` đã track, script, container image hoặc artifact.
- **Không đưa token vào URL** như `https://TOKEN@...`: có nguy cơ xuất hiện trong log, browser history hoặc process listing.
- **Không bật shell tracing** (ví dụ `set -x`) ở bước chạy chứa token. Tránh in request headers khi debug.
- **Không cho pipeline chạy trên mã PR không tin cậy truy cập token có quyền Write/Admin**. Tách job read-only, review file Pipelines và dùng runner có phạm vi mạng tối thiểu.
- **Không chia sẻ API token cá nhân** cho nhiều người; bot lâu dài nên có principal và lifecycle riêng.
- **Đặt expiry/rotation**, gỡ token khỏi CI khi không cần nữa, và thu hồi ngay khi có nghi vấn lộ.
- **Ghi danh mục credential**: tên, chủ sở hữu, endpoint dùng, scopes, repo/project/workspace boundary, ngày hết hạn, nơi lưu và kế hoạch rotate.
- **Không tạo một secret “dùng cho mọi thứ”**: webhook signature secret, OAuth client secret, API token và repository token có mục đích khác nhau.

### 12.1. Webhook secret không phải REST access token

Webhook secret được dùng để **xác minh HMAC chữ ký của request Bitbucket gửi tới endpoint của bạn**. REST API token/OAuth access token lại được dùng khi **ứng dụng của bạn gọi API Bitbucket**. Một webhook receiver chỉ cần xác thực `X-Hub-Signature` và đưa event vào queue **không cần** token REST; chỉ khi worker gọi thêm API để xác nhận PR hoặc trạng thái branch mới cần credential REST với scope phù hợp.

Điều này giúp giảm rủi ro: một endpoint webhook public không nên mang theo token Admin nếu nhiệm vụ nhận event không cần quyền đó.

### 12.2. Review quyền định kỳ

Mỗi lần thêm một endpoint mới vào bot, thực hiện lại chu trình:

1. Tra operation và scopes chính xác.
2. Kiểm xem có thể tách một job token hẹp hơn thay vì mở rộng credential cũ không.
3. Đánh giá quyền và resource boundary mới.
4. Chạy thử trên sandbox.
5. Cập nhật danh mục quyền, owner và giám sát.

## 13. Troubleshooting: chọn sai scope hay sai quyền?

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `GET /repositories/...` thành công, `GET /pullrequests` trả 403. | Token có repository Read nhưng thiếu PR Read. | Thêm `read:pullrequest:bitbucket` ở token granular mới hoặc `pullrequest` trong resource/OAuth model. |
| API token Basic trả 401 dù token còn hạn. | Dùng Bitbucket username thay Atlassian email, token sai hoặc hết hạn. | Kiểm tra Basic dùng email Atlassian + token; không thử mật khẩu SSO. |
| Git clone dùng API token không hoạt động trong khi REST GET hoạt động. | Git dùng **Bitbucket username** và scopes Git tương ứng; khác Basic REST. | Kiểm tra username Git, quyền repo và scopes read/write repository. |
| Token có `write:repository:bitbucket` nhưng không đọc source được. | Granular Write **không ngầm bao gồm** granular Read. | Cấp thêm `read:repository:bitbucket` nếu endpoint yêu cầu. |
| Token có `admin:repository:bitbucket` nhưng đọc PR bị từ chối. | Admin repository scope không mặc định cấp PR Read. | Cấp `read:pullrequest:bitbucket` và kiểm tra quyền đối tượng. |
| `POST /pullrequests` trả 403 với token chỉ có `write:pullrequest:bitbucket`. | Endpoint cần **cả** granular PR Read và Write. | Tạo token mới với đủ cặp scopes. |
| Repository token muốn xem repo khác bị 403/404. | Token bị ràng buộc một repository. | Không coi là lỗi; chọn token theo project/workspace chỉ nếu nhiệm vụ cần và được phép. |
| OAuth Bearer trả 401 sau một thời gian chạy. | Access token hết hạn. | Dùng refresh token/grant phù hợp, cập nhật bảo mật và retry có giới hạn. |
| Bot mở PR được nhưng merge `main` bị chặn. | Branch restrictions, approval, tasks, CI hoặc merge queue. | Xem chính sách branch/PR; không cấp Admin để bypass. |
| GET branch restrictions bị 403 dù repo Read hoạt động. | Operation yêu cầu scope Admin riêng. | Dùng credential quản trị được phê duyệt, không cấp Admin cho công cụ chỉ đọc PR. |
| Create webhook trả 403. | Thiếu webhook write/read hoặc scope event, hoặc quyền repo. | Xem chính operation và loại sự kiện; kiểm tra scopes, không chỉ `repository:write`. |
| Lệnh `curl` trả 404 trên repo private. | URL/slug sai hoặc tài nguyên bị che do thiếu quyền. | Xác nhận workspace/repo slug, token principal và quyền, không công bố tên tài nguyên nhạy cảm. |
| API trả 429 khi bot chạy hàng loạt. | Rate limit. | Tôn trọng Retry-After, backoff, pagination và concurrency. |
| Resource access token có repo Admin vẫn không gọi được permissions API. | Loại access token có **giới hạn endpoint riêng**. | Đối chiếu auth support và thiết kế principal quản trị được phép, không lách bằng token khác không kiểm soát. |

### 13.1. Chuỗi kiểm tra năm câu hỏi

Khi API từ chối, kiểm theo đúng thứ tự:

1. **Đúng host/phương thức/đường dẫn?** Cloud REST 2.0 sử dụng `https://api.bitbucket.org/2.0`.
2. **Đúng phương thức auth?** Basic email+API token, hay Bearer token/OAuth tương ứng?
3. **Token còn hạn và có scope của operation?** Chọn đúng nhóm OAuth legacy hay API token granular.
4. **Principal có quyền trên repo và branch không?** Token scope không tự tạo repo membership.
5. **Có chính sách phụ nào không?** Merge checks, branch restrictions, active merge queue, resource-token limitations.

Chỉ sau khi xác định thiếu điều gì mới điều chỉnh quyền. Không nâng cấp toàn bộ lên Admin chỉ vì thấy một mã 403.

## 14. Bài tập tình huống: một hệ thống có ba tác vụ

### 14.1. Bối cảnh

Nhóm giả định `PAYMENTS` quản lý repository `checkout-api` và có ba nhu cầu:

- **Dashboard A** cần đọc tất cả PR Open, hiển thị tác giả, tiêu đề và số task chưa hoàn thành.
- **Bot B** cần mở PR cập nhật version từ một feature branch đã push, không được tự merge.
- **Service C** cần xem danh sách pipeline chạy gần đây; không được kích hoạt hay xóa pipeline.

Không có yêu cầu quản lý quyền repository, xóa source, tạo webhook hoặc ghi trực tiếp vào `main`.

### 14.2. Thiết kế credential

| Dịch vụ | Endpoint chính | Credential đề xuất | Scope hợp lý |
| --- | --- | --- | --- |
| Dashboard A | `GET /pullrequests`, `GET /pullrequests/{id}/tasks` | Repository token chỉ đọc PR, hoặc OAuth/API token hẹp nếu chạy theo user. | Resource token `pullrequest` hoặc API token `read:pullrequest:bitbucket`. |
| Bot B | `POST /pullrequests` | Repository access token gắn bot nếu endpoint hỗ trợ, giới hạn repo. | `pullrequest:write` resource scope; nếu dùng API token granular, cần PR Read + Write. |
| Service C | `GET /pipelines` | Repository access token chỉ đọc pipeline. | `pipeline` resource scope hoặc API token `read:pipeline:bitbucket`. |

**Tại sao không dùng một token Admin?** Nếu dashboard A bị lộ credential, attacker không nên có khả năng merge PR hoặc chỉnh branch restrictions. Tách token giúp giới hạn phạm vi ảnh hưởng; đổi hoặc thu hồi một token không làm đứt hai dịch vụ còn lại.

### 14.3. Quy trình kiểm chứng trên sandbox

1. Tạo các credentials theo scopes của từng endpoint.
2. Với Dashboard A, gọi GET danh sách PR; xác minh 200 và dữ liệu phân trang.
3. Với Service C, gọi GET Pipelines; xác minh 200 và không thử gọi POST/DELETE.
4. Với Bot B, chuẩn bị **PR sandbox** từ nhánh thử; chỉ khi có quyền mới thử POST và xác nhận PR Open.
5. Thử token A trên một **operation read-only ngoài scope**, ví dụ `GET /pipelines` nếu nó không có Pipeline Read; xác minh bị từ chối trong môi trường test.
6. Ghi kết quả quyền và chứng cứ đã che secret; không thực hiện merge hoặc quản trị nhánh thật.

### 14.4. Ma trận kết quả cần ghi

| Case | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Dashboard A xem PR Open | Thành công trong repo được phép. | Endpoint, HTTP status, số item, scope. |
| Dashboard A xem Pipelines khi không có Pipeline Read | Bị từ chối nếu endpoint yêu cầu scope ấy. | HTTP status và phạm vi token. |
| Bot B tạo PR thử | Thành công nếu có quyền và branch phù hợp. | PR ID, source/destination và audit. |
| Bot B merge `main` | **Không được thiết kế cho phép**; không chạy thử trên production. | Policy branch, credential/scope và kiểm soát merge thực tế. |
| Service C đọc pipeline | Thành công. | Pipeline ID và kết quả, không lộ log secret. |
| Service C kích hoạt pipeline | Không được cấp quyền trong thiết kế. | Danh sách scopes, kiểm thử từ chối nếu sandbox cho phép. |
| Token hết hạn hoặc bị revoke | API không còn chấp nhận credential. | Kết quả kiểm tra và kế hoạch rotate. |

Không đánh dấu `PASS` nếu chỉ “có token”: phải đối chiếu scopes thực tế, operation và quyền trên repository.

## 15. Checklist cấp quyền cho từng endpoint

- [ ] Tôi đã ghi **HTTP method + path** chính xác, không chỉ tên nhóm API.
- [ ] Tôi đã mở mục **Scopes** của chính endpoint đó trong tài liệu Cloud mới nhất.
- [ ] Tôi xác định đúng **loại token**: API token, OAuth consumer hay resource access token.
- [ ] Tôi không trộn `repository` với `read:repository:bitbucket` hoặc `pullrequest` với `read:pullrequest:bitbucket`.
- [ ] Nếu endpoint cần **nhiều scope**, credential được cấp đủ từng scope.
- [ ] Tôi đã kiểm tra principal được truy cập **workspace/repository** cần thao tác.
- [ ] Tôi đã kiểm tra quyền thực tế và **branch restrictions/merge checks** nếu operation có side effect.
- [ ] Tôi chọn repository token khi chỉ cần một repo; không mở project/workspace nếu chưa có lý do.
- [ ] Tôi chỉ dùng API token cá nhân cho công việc phù hợp; không chia sẻ giữa nhiều dịch vụ lâu dài.
- [ ] Tôi không dùng app password deprecated hoặc mật khẩu Atlassian thông thường cho API.
- [ ] Secrets chỉ nằm trong secret manager/secured variables; không xuất hiện trong Git/log/URL.
- [ ] Token có owner, expiry, rotation và quy trình revoke khi lộ.
- [ ] Tôi đã thử **GET an toàn** trước và chỉ thử POST/PUT/DELETE trên sandbox có phê duyệt.
- [ ] Tôi xử lý **401/403/404/429/202** theo ý nghĩa của từng status, không tự tăng quyền.
- [ ] Tôi đã kiểm tra sự khác biệt giữa REST API Cloud và Data Center.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Một token có `read:repository:bitbucket` có chắc đọc được PR không?  
**Đáp án:** Không. PR có scope `read:pullrequest:bitbucket` riêng; principal còn phải có quyền với repository phù hợp.

**Câu 2.** Khi gọi REST API bằng Basic với API token cá nhân, phần username nên là gì?  
**Đáp án:** **Email tài khoản Atlassian**, không phải Bitbucket Git username hay tên token. Password là API token.

**Câu 3.** Cùng API token đó dùng Git HTTPS thì username có giống REST Basic không?  
**Đáp án:** Không nhất thiết; tài liệu Git với API token sử dụng **Bitbucket username** cùng token, còn REST Basic dùng email Atlassian.

**Câu 4.** API token granular có `write:repository:bitbucket` đã tự có `read:repository:bitbucket` chưa?  
**Đáp án:** Chưa. Scopes granular không tự ngầm bao gồm nhau theo cách legacy; cần tra endpoint và cấp thêm Read khi được yêu cầu.

**Câu 5.** Một OAuth consumer chỉ cần đọc PR thì scope nên thuộc nhóm nào?  
**Đáp án:** Legacy OAuth scope `pullrequest`; không nhập trực tiếp tên granular API token vào cấu hình consumer.

**Câu 6.** API token muốn `POST /pullrequests` cần scope granular nào?  
**Đáp án:** `read:pullrequest:bitbucket` và `write:pullrequest:bitbucket` theo tài liệu operation.

**Câu 7.** Một dashboard chỉ GET branch restrictions, tại sao Repository Read chưa đủ?  
**Đáp án:** Endpoint này yêu cầu quyền quản trị repository: `repository:admin` / `admin:repository:bitbucket`.

**Câu 8.** Repository access token được cấp scope đọc PR có thể tự đọc repo của project khác không?  
**Đáp án:** Không. Token gắn một repository; scope không nới rộng resource boundary.

**Câu 9.** Một hệ thống cần đọc ba repo trong một project, nên cấp Workspace Admin token luôn không?  
**Đáp án:** Không. Xem xét project access token (nếu Premium và endpoint hỗ trợ) hoặc OAuth/integration theo quyền cần thiết; chỉ dùng workspace-wide khi thật sự cần.

**Câu 10.** API token có đúng scopes nhưng PR merge bị chặn. Có thể bỏ branch restrictions không?  
**Đáp án:** Không. Scopes không thay branch permissions, review, merge checks hoặc merge queue. Cần xác định điều kiện nào chưa đạt.

**Câu 11.** OAuth access token hết hạn thường gây mã lỗi gì, xử lý thế nào?  
**Đáp án:** Có thể gây **401**. Refresh theo cơ chế OAuth nếu có refresh token, không ghi lộ secret.

**Câu 12.** Webhook secret có thể dùng làm Bearer token gọi Bitbucket REST API không?  
**Đáp án:** Không. Webhook secret để kiểm tra HMAC request **đi vào** receiver; REST token/OAuth để gọi API **đi tới** Bitbucket.

**Câu 13.** `POST /pullrequests/{id}/merge` trả `202` khi active merge queue. Đã chắc PR Merged chưa?  
**Đáp án:** Chưa. 202 là yêu cầu được chấp nhận; cần theo dõi tác vụ và trạng thái PR.

**Câu 14.** Dùng token có `admin:repository:bitbucket` có tự cho quyền đọc source/PR không?  
**Đáp án:** Không. Granular Admin không mặc định bao gồm repository Read hoặc PR Read.

**Câu 15.** Nếu `GET /pullrequests` trả 404 ở repo private, có thể kết luận repo bị xóa không?  
**Đáp án:** Không. 404 có thể do sai URL/resource hoặc việc thiếu quyền làm tài nguyên không hiển thị. Kiểm tra repo slug, token principal, scope và quyền.

**Câu 16.** Vì sao cần làm mới token khi cần thêm scope?  
**Đáp án:** Atlassian API tokens được tạo với scopes cố định; không sửa scopes trên token cũ. Tạo token mới phù hợp, chuyển dịch và thu hồi token cũ.

## 17. Ghi nhớ

Chọn quyền cho Bitbucket REST API phải đi từ **operation cụ thể**, không đi từ tên nhóm API hay thói quen cấp Admin. Với Bitbucket Cloud: **API token cá nhân** dùng scopes granular `read:...:bitbucket` / `write:...:bitbucket`; **OAuth 2.0 và resource access tokens** dùng hệ scopes theo cơ chế của chúng, thường có tên như `repository` và `pullrequest`. Scope đúng vẫn cần **principal có quyền trên repository/branch** và tuân thủ quy trình review, merge checks. Đối với automation, ưu tiên **credential có phạm vi hẹp, hạn dùng rõ và được giữ trong secret manager**, kiểm thử read-only trước, không trộn REST auth với Git auth hoặc webhook secret, và xem chính trang tham chiếu endpoint khi khả năng sản phẩm thay đổi.

### Tài liệu tham khảo chính thức

- [Atlassian Developer — Bitbucket Cloud REST API: Authentication methods and scopes](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): các nhóm token, scope kiểu OAuth/Connect và API Token/Forge, quan hệ scope và hạn chế của access tokens.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): GET repository, repository webhooks và scopes theo operation.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): GET PR, POST PR, merge PR, granular scopes và tình huống merge queue trả 202.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): xem và kích hoạt Pipelines, yêu cầu scope.
- [Atlassian Developer — Bitbucket Cloud REST API: Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): quyền Admin ngay cả với GET branch restrictions.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): Basic với email Atlassian, Bearer token, Git username và scopes.
- [Atlassian Support — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): resource-bound access tokens, giới hạn và khả năng Premium.
- [Atlassian Support — Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/): quyền và vòng đời repository token.
- [Atlassian Support — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): OAuth consumer, authorization code, client credentials và refresh tokens.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): chi tiết quan hệ scope và nguyên tắc ít quyền nhất.
- [Atlassian Support — Getting 401 HTTP error with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/): khác nhau giữa API token và app password đã deprecated.
