# Tạo API token có phạm vi quyền cho Bitbucket Cloud

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, các thành viên phát triển sử dụng repository Git, branch, pull request (PR) và code review để phối hợp thay đổi mã nguồn. Các công việc tự động như đọc thông tin repository, cập nhật trạng thái build, điều khiển Bitbucket Pipelines, quản lý webhook hoặc runner có thể cần xác thực với API. **API token có phạm vi quyền** (scoped API token) giúp một công cụ thực hiện đúng thao tác được cho phép mà không cần dùng mật khẩu đăng nhập tài khoản.

Sau bài học thuộc chương **Xác thực**, bạn sẽ:

- Phân biệt API token gắn với người dùng, repository/project/workspace access token và khóa SSH.
- Tạo API token cho **Bitbucket Cloud** qua trang bảo mật của Atlassian account.
- Xác định chính xác scope cần cấp cho Git HTTPS, Bitbucket REST API và các tình huống cộng tác.
- Thử token bằng thao tác chỉ đọc, phân biệt tên đăng nhập Git và REST API.
- Lưu trữ, kiểm soát thời hạn, thay thế và thu hồi token an toàn.
- Chẩn đoán lỗi thường gặp như sai scope, sai danh tính, thiếu quyền repository hoặc token hết hạn.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud** tại https://bitbucket.org, không áp dụng nguyên xi cho Bitbucket Data Center. Tính đến tháng 12/2026, Atlassian đã thay **app passwords** bằng API tokens; app passwords cũ bị vô hiệu hóa từ **09/06/2026**. Quy trình và nhãn giao diện có thể thay đổi, vì vậy ưu tiên trang hướng dẫn Atlassian được liên kết ở cuối bài.

## 2. API token và nguyên tắc phân quyền

API token là chuỗi bí mật đại diện cho danh tính Atlassian account trong một tác vụ được chỉ định. Người tạo token chọn **scopes** để mô tả những hành động token có thể làm, ví dụ đọc repository hoặc tạo PR. Token có thể dùng cho Git HTTPS, Bitbucket REST API và công cụ tích hợp.

Một yêu cầu chỉ thành công khi đáp ứng đồng thời các điều kiện:

1. Token **còn hiệu lực** và được gửi đúng phương thức xác thực.
2. Token **có scope** cần thiết cho endpoint hoặc thao tác Git.
3. **Tài khoản sở hữu token** có quyền đối với repository, project hoặc tài nguyên đích.
4. Các chính sách khác như **branch restrictions** và **merge checks** cho phép thao tác.

Ví dụ: một token có `write:repository:bitbucket` nhưng người sở hữu chỉ được cấp **Read** đối với repository private thì token không thể tự tạo quyền push. Tương tự, người có quyền Write trên repository vẫn có thể bị chặn push vào nhánh `main` hoặc merge PR cho đến khi đủ điều kiện review và Pipelines.

### 2.1. Phân biệt các loại thông tin xác thực

| Loại | Gắn với ai/cái gì? | Phù hợp với | Cần nhớ |
| --- | --- | --- | --- |
| **API token có scopes** | Atlassian account của một người, có thể giới hạn tiếp theo workspace nếu tùy chọn được cung cấp. | Git HTTPS và gọi Bitbucket REST API theo quyền của người dùng. | Chọn scope lúc tạo; token chỉ hiện một lần, không sửa scope của token cũ. |
| **Repository access token** | Một repository; do người có quyền quản trị repository thiết lập. | Automation chỉ cần một repo. | Mô hình scope và quyền quản trị khác API token cá nhân. |
| **Project/workspace access token** | Project hoặc workspace; tùy tính năng/gói dịch vụ. | Tích hợp cần hoạt động trên nhiều repository trong một phạm vi xác định. | Không dùng thay cho token cá nhân khi chưa đánh giá quyền và chính sách nhóm. |
| **SSH key** | Khóa công khai gắn với tài khoản hoặc khóa truy cập theo cấu hình. | Git qua giao thức SSH. | Không phải API token, không dùng trực tiếp như token Bearer cho REST API. |
| **OAuth** | Ứng dụng được người dùng/tổ chức cho phép. | Tích hợp ứng dụng nhiều người dùng, khi phù hợp. | Atlassian khuyến nghị cân nhắc OAuth khi xây dựng ứng dụng tích hợp Bitbucket Cloud. |

**Không nhầm API token cá nhân với “Access tokens” trong Repository settings.** Hai cơ chế có đường tạo, phạm vi chủ sở hữu và tên scope khác nhau. Bài này tập trung vào **Create API token with scopes** trong **Atlassian Account → Security**.

## 3. Thiết kế scope theo tác vụ

Scope là quyền năng của token, không phải tên vai trò trong workspace. Hãy xác định thao tác cần làm **trước khi tạo token**. Bảng dưới dùng tên scope của **API token gắn với người dùng** dành cho Bitbucket Cloud.

| Tác vụ cần thực hiện | Scope tối thiểu nên cân nhắc | Giải thích |
| --- | --- | --- |
| Clone/fetch repository bằng Git HTTPS; đọc file và commit qua REST API | `read:repository:bitbucket` | Cho phép đọc repository mà tài khoản đã được quyền truy cập; **không tự cấp quyền đọc PR**. |
| Clone/fetch **và** push qua Git HTTPS | `read:repository:bitbucket` **và** `write:repository:bitbucket` | Scope Write **không tự bao gồm** Read. Quyền Write của người dùng và branch restrictions vẫn áp dụng. |
| Xem PR qua REST API | `read:pullrequest:bitbucket` | Scope PR riêng với repository; theo tài liệu Bitbucket, scope Read PR cũng bao gồm bình luận PR. |
| Tạo/cập nhật/duyệt/merge PR qua REST API | `write:pullrequest:bitbucket` và thêm các scope Read liên quan nếu ứng dụng cần đọc dữ liệu | Scope Write PR **không tự bao gồm** Write repository; các chính sách merge vẫn có hiệu lực. |
| Xem thông tin, log hoặc artifact Pipelines | `read:pipeline:bitbucket` | Dành cho dashboard hoặc kiểm tra trạng thái CI. |
| Khởi chạy/dừng Pipelines theo quy trình | `write:pipeline:bitbucket`; thêm Read nếu cần xem trạng thái | Đây là quyền có thể ảnh hưởng đến CI, chỉ cấp khi thực sự cần. |
| Quản trị biến Pipelines | `admin:pipeline:bitbucket` | Quyền nhạy cảm; không cần cho người chỉ xem build. |
| Đọc hoặc quản lý webhook | `read:webhook:bitbucket` / `write:webhook:bitbucket` | Tùy endpoint, có thể cần thêm quyền repository hoặc quyền khác. |
| Xem hoặc quản lý runner | `read:runner:bitbucket` / `write:runner:bitbucket` | Chỉ cấp quyền quản lý runner cho người phụ trách hạ tầng CI. |

**Lưu ý quan trọng về scope:** Các mức Read, Write, Admin của nhiều nhóm scope **không mặc nhiên bao hàm nhau**. Nếu workflow cần vừa đọc vừa ghi, hãy chọn cả các scope tương ứng theo yêu cầu API/Git. Đừng chọn mọi quyền chỉ để tránh lỗi 403; hãy mở tài liệu endpoint và xác định scope chính xác.

### Ba ví dụ phân quyền

**Ví dụ A — Công cụ kiểm tra mã nguồn chỉ đọc.** Một script liệt kê commit để tạo báo cáo phát hành của repository `api-service`. Chỉ chọn `read:repository:bitbucket`; không cần Write, Admin, Delete, webhook hay runner.

**Ví dụ B — Lập trình viên dùng Git HTTPS.** Người dùng cần clone/fetch và push nhánh tính năng lên repository mà nhóm đã cho phép. Chọn đồng thời `read:repository:bitbucket` và `write:repository:bitbucket`. Việc merge PR có thể cần scope PR và còn phải tuân thủ branch restrictions/merge checks.

**Ví dụ C — Dashboard theo dõi CI.** Dashboard chỉ đọc trạng thái, log và artifact Pipelines. Chọn `read:pipeline:bitbucket` và bổ sung scope repository nếu endpoint cụ thể yêu cầu. Không cấp quyền chạy lại pipeline hoặc chỉnh biến chỉ để xem kết quả.

## 4. Chuẩn bị trước khi tạo token

1. Đăng nhập đúng **Atlassian account** được cấp quyền vào Bitbucket Cloud và xác nhận truy cập repository đích.
2. Ghi rõ mục đích token, ví dụ “đọc commit của api-service phục vụ báo cáo”, “Git HTTPS trên laptop công việc”.
3. Liệt kê endpoint, lệnh Git hoặc thao tác mà công cụ phải thực hiện; từ đó chọn bộ scope tối thiểu.
4. Chọn ngày hết hạn theo vòng đời công việc. Atlassian hỗ trợ thời hạn **1–365 ngày** khi tạo API token; hãy chọn hạn ngắn hợp lý theo chính sách tổ chức.
5. Chuẩn bị nơi lưu bí mật an toàn: trình quản lý mật khẩu, kho secrets của CI/CD, hoặc trình quản lý credential của hệ điều hành. Không chuẩn bị file nguồn để dán token vào.

Mỗi tích hợp hoặc thiết bị nên có token **riêng** với tên rõ mục đích, giúp xác định và thu hồi chính xác khi cần. Nếu doanh nghiệp yêu cầu tài khoản dịch vụ, token theo repository hoặc OAuth cho automation dài hạn, hãy tuân thủ cơ chế đó.

## 5. Các bước tạo API token có scope

### Bước 1 — Mở trang quản lý API token của Atlassian

Trong Bitbucket Cloud:

1. Chọn ảnh đại diện/hồ sơ ở góc phải trên.
2. Mở **Account settings** để đến trang Atlassian account.
3. Vào tab **Security → Create and manage API tokens**.

Có thể truy cập trực tiếp trang chính thức sau khi đăng nhập: **https://id.atlassian.com/manage-profile/security/api-tokens**. Hãy kiểm tra đúng tên miền trước khi nhập thông tin xác thực. Tùy cách đăng nhập, Atlassian có thể yêu cầu xác minh danh tính bằng mã một lần hoặc SSO.

### Bước 2 — Chọn loại token đúng

Nhấn **Create API token with scopes**. Đối với việc dùng Bitbucket APIs hoặc Git, phải dùng loại token **có scope**. Một token không có scope sẽ không đáp ứng yêu cầu xác thực Bitbucket Cloud hiện hành.

### Bước 3 — Đặt tên và ngày hết hạn

Đặt tên mô tả **ứng dụng + mục đích + môi trường**, ví dụ:

- `dev-laptop-git-https-feature-branches`
- `release-report-read-repository`
- `ci-dashboard-read-pipelines`

Chọn ngày hết hạn, rồi nhấn **Next**. Tên token giúp tìm kiếm và thu hồi về sau; nó không phải tên đăng nhập Git và không phải mật khẩu.

### Bước 4 — Chọn ứng dụng Bitbucket

Trong bước chọn ứng dụng, chọn **Bitbucket** rồi nhấn **Next**. Không chọn Jira hoặc Confluence nếu mục tiêu là thao tác với Bitbucket Cloud.

### Bước 5 — Chọn scope tối thiểu

Chọn các quyền đã xác định ở mục 3. Ví dụ, với token chỉ để clone/fetch, chọn `Repositories → Read` tương ứng `read:repository:bitbucket`. Nếu cần push, thêm `Repositories → Write`; nếu chỉ xem PR, chọn `Pull requests → Read`.

Nếu giao diện cung cấp tùy chọn giới hạn token trong **một workspace**, hãy chọn đúng workspace mục tiêu khi phù hợp; dù vậy token vẫn chỉ có thể thực hiện những việc mà tài khoản sở hữu đã được phép. Với nhóm scope nhạy cảm như Admin, Delete, Pipelines Write, Runners Write hoặc Webhooks Write, cần có lý do công việc cụ thể.

### Bước 6 — Xem lại rồi tạo token

Kiểm tra lần cuối **tên, ngày hết hạn, ứng dụng Bitbucket và các scope**. Nhấn **Create token**. Bitbucket/Atlassian chỉ hiển thị chuỗi token mới **một lần**; sao chép và lưu ngay vào nơi lưu bí mật được phê duyệt.

**Không chụp màn hình token, dán vào ticket/chat, chia sẻ qua email, ghi vào README, commit lên Git hoặc in ra log.** Nếu đóng trang mà chưa lưu, không có chức năng xem lại giá trị bí mật cũ: hãy tạo token mới rồi thu hồi token không còn dùng.

## 6. Xác minh token theo cách an toàn

Chọn thao tác **chỉ đọc** để xác nhận token thực sự hoạt động. Các đường dẫn và danh tính bên dưới chỉ là ví dụ: thay bằng repository bạn có quyền, tuyệt đối không đưa chuỗi token thật vào câu lệnh mẫu.

### 6.1. Kiểm tra Git HTTPS

Với **Git HTTPS**, Atlassian yêu cầu **Bitbucket username** (phân biệt chữ hoa/chữ thường), là giá trị trong **Personal Bitbucket settings → Bitbucket profile settings**. Không dùng tên token làm username. Bạn cũng có thể dùng tên đặc biệt `x-bitbucket-api-token-auth`.

Ví dụ chạy lệnh chỉ đọc:

```bash
# Thay username/workspace/repository bằng giá trị hợp lệ của bạn.
# KHÔNG đặt token trong URL.
git ls-remote https://bitbucket_username@bitbucket.org/nhom-san-pham/api-service.git HEAD
```

Khi Git yêu cầu password, nhập **API token** mới tạo vào prompt bảo mật hoặc trình quản lý credential được phê duyệt. Nếu một credential cũ đã được lưu, Git có thể dùng nó mà không hỏi lại; vì vậy cần bảo đảm đang thử đúng token, không chỉ dựa vào việc lệnh thành công.

Với token đọc repository, có thể dùng:

```bash
git clone https://bitbucket_username@bitbucket.org/nhom-san-pham/api-service.git
```

Lệnh clone tạo bản sao ở máy của bạn nhưng không sửa repository trên Bitbucket. Không cần thử push để xác minh token chỉ có quyền Read. Nếu repository trống thì `git ls-remote ... HEAD` có thể không trả ra tham chiếu HEAD; hãy xem mã thoát và trạng thái repository trong giao diện.

> **Không** dùng URL dạng `https://username:TOKEN@bitbucket.org/...` trong tài liệu, shell history, `git remote -v` hoặc cấu hình Git. Dù cú pháp này có thể hoạt động, nó dễ làm lộ bí mật qua lịch sử lệnh, log, screenshot và cấu hình remote.

### 6.2. Kiểm tra Bitbucket REST API

Với **REST API**, một cách dùng Basic authentication được Atlassian hỗ trợ là **Atlassian account email + API token**. Khác với Git HTTPS, ví dụ REST API sau dùng **email tài khoản Atlassian** làm username. `curl -u` chỉ chứa email nên sẽ hỏi password ở prompt; nhập API token khi được yêu cầu:

```bash
# Ví dụ chỉ đọc, chạy với curl trên máy cá nhân đã cài curl.
curl --fail-with-body --silent --show-error \
  --user 'dev@example.com' \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service'
```

Token phải có `read:repository:bitbucket` và người sở hữu phải được quyền đọc repository. Lệnh gọi endpoint `GET /2.0/repositories/{workspace}/{repo_slug}`, trả về thông tin repository dưới dạng JSON khi thành công; không tạo commit, branch, webhook hoặc pipeline.

Bitbucket REST API cũng hỗ trợ header `Authorization: Bearer <API_TOKEN>`, hữu ích với công cụ biết lấy secret từ secret manager. Khi viết script, tránh lộ token trong tham số lệnh, output, log hoặc tracing. Đối với ứng dụng tích hợp nhiều người dùng, hãy cân nhắc OAuth thay vì phát token của một cá nhân cho cả nhóm.

### 6.3. Đọc kết quả thử nghiệm

| Kết quả | Ý nghĩa thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| HTTP **200** hoặc Git đọc được repository private | Xác thực và phạm vi đọc phù hợp với tài nguyên đã thử. | Đối chiếu danh tính/token thực dùng nếu máy có nhiều credential. |
| HTTP **401** | Không xác thực được: token sai, hết hạn, bị thu hồi hoặc gửi sai cách. | Kiểm tra đúng Atlassian email khi dùng Basic REST, đúng Bitbucket username khi dùng Git, token còn hiệu lực và credential cache. |
| HTTP **403** | Đã nhận diện nhưng thao tác bị từ chối; có thể thiếu scope hoặc quyền. | So sánh endpoint với scope; kiểm tra quyền của người sở hữu token trên repository. |
| HTTP **404** với repository private | Có thể sai workspace/repository slug hoặc tài nguyên bị ẩn do thiếu quyền. | Đối chiếu URL trên trình duyệt, quyền truy cập và tên repository. |
| Git báo `remote: Invalid username or password` | Sai username Git, credential cũ, token bị thu hồi/hết hạn hoặc thiếu phạm vi. | Kiểm tra Bitbucket username đúng chữ hoa/thường, token có scope và trình quản lý credential của máy. |
| Đọc được repo nhưng push không thành công | Token thiếu Write, tài khoản thiếu quyền Write hoặc branch bị bảo vệ. | Kiểm tra cả `read:repository:bitbucket` + `write:repository:bitbucket`, quyền repository và branch restrictions. |

**Đừng phản ứng bằng cách cấp mọi scope.** Hãy xác định lỗi xác thực, lỗi quyền tài khoản và lỗi scope trước. Token không làm tăng quyền truy cập vốn có của người sở hữu.

## 7. Lưu trữ, giới hạn và vòng đời token

### 7.1. Lưu giữ token

- Dùng password manager, credential manager hoặc kho secrets dành cho CI/CD. Nếu dùng Bitbucket Pipelines, dùng biến bảo mật được đánh dấu secured và tránh in giá trị ra log.
- Không để token trong source code, file `.env` được commit, script dùng chung, ảnh chụp màn hình, tài liệu nội bộ hoặc cấu hình remote chứa URL có token.
- Không gửi token cho đồng nghiệp. Token gắn với **một danh tính cá nhân**; chia sẻ khiến các hoạt động khó truy vết đúng người.
- Phân chia token theo mục đích: token đọc repository và token chạy Pipelines nên có tên, scope và thời hạn riêng.
- Token API **không dùng để đăng nhập giao diện** bitbucket.org và không thể xem hay sửa scope sau khi tạo.

### 7.2. Hết hạn, thay thế và thu hồi

API token có ngày hết hạn được chọn khi tạo. Trước ngày hết hạn, lập lịch thay thế credential cho script hoặc ứng dụng đang phụ thuộc vào token. Vì không thể xem lại secret hoặc thay scope của token hiện hữu, khi thay đổi nhu cầu:

1. Tạo một token **mới** với scope tối thiểu và thời hạn phù hợp.
2. Cập nhật secret trong ứng dụng/công cụ, thử lại bằng một thao tác chỉ đọc.
3. Khi tích hợp đã dùng token mới, **Revoke** token cũ.

Để thu hồi ngay token không còn cần hoặc nghi bị lộ: **Atlassian account → Security → Create and manage API tokens → chọn token → Revoke → xác nhận**. Sau khi revoke, các công cụ dùng token đó sẽ mất quyền truy cập; rà soát log và tạo lại secret nếu cần.

Khi token bị lộ trong Git history hoặc log CI, phải coi secret đã bị xâm phạm: thu hồi ngay, phát hành token mới với scope tối thiểu, cập nhật các nơi tham chiếu và xử lý bản sao bí mật theo quy trình bảo mật tổ chức. Chỉ xóa dòng secret khỏi phiên bản mới của mã nguồn không bảo đảm secret đã an toàn.

### 7.3. Đối chiếu API token và app password cũ

Atlassian dừng **tạo app password mới từ 09/09/2025**; **app passwords còn tồn tại bị vô hiệu hóa ngày 09/06/2026**. Vì vậy các tài liệu cũ hướng dẫn tạo app password để clone Git HTTPS hoặc dùng REST API không còn phù hợp với Bitbucket Cloud hiện hành. Hãy tạo **API token with scopes**, cấu hình username theo từng giao thức và thử xác thực lại.

## 8. Tình huống thực hành có hướng dẫn

**Bối cảnh:** Nhóm đang phát triển `api-service` trong workspace `nhom-san-pham`. Bạn được giao viết một script chỉ đọc thông tin repository phục vụ báo cáo phát hành; công cụ không cần push commit, tạo PR, sửa webhook, điều khiển runner hay chạy Pipelines.

**Yêu cầu thiết kế:**

| Thuộc tính | Quyết định |
| --- | --- |
| Mục đích | Báo cáo thông tin repository và lịch sử mã nguồn |
| Tên minh họa | `release-report-read-repository` |
| App | Bitbucket |
| Scope | `read:repository:bitbucket` |
| Thời hạn | Theo đợt báo cáo hoặc chính sách tổ chức, trong khoảng hỗ trợ 1–365 ngày |
| Danh tính sở hữu | Atlassian account đã được cấp quyền đọc repo |
| Lưu secret | Password manager / secret store của công cụ |
| Xác minh | REST API GET repository hoặc `git ls-remote` chỉ đọc |

**Các bước thực hiện:**

1. Xác minh tài khoản công việc mở được repository private trên giao diện Bitbucket.
2. Vào trang quản lý API tokens của Atlassian, chọn **Create API token with scopes**.
3. Đặt tên `release-report-read-repository`, chọn ngày hết hạn; chọn ứng dụng **Bitbucket**.
4. Chỉ chọn **Repositories → Read**, đọc lại danh sách scope và tạo token.
5. Lưu token vào nơi lưu bí mật; không đưa token thật vào bài nộp hoặc ảnh minh họa.
6. Dùng ví dụ REST API `GET /2.0/repositories/{workspace}/{repo_slug}` ở mục 6 để xác minh quyền đọc. Ghi lại HTTP status và endpoint, không ghi chuỗi token.
7. Xác nhận script không có nhu cầu ghi. Nếu về sau cần chạy pipeline hoặc cập nhật PR, thiết kế **token riêng** với scope phù hợp thay vì mở rộng vô tội vạ quyền hiện tại.
8. Khi hoàn thành đợt báo cáo, thu hồi token nếu không còn nhu cầu.

**Kết quả cần đạt:** Token hoạt động cho đúng thao tác đọc, có tên và thời hạn rõ ràng, không được dùng cho push/merge/quản trị. Bạn hiểu rằng tài khoản vẫn phải có quyền truy cập repository.

### Câu hỏi tự kiểm tra

1. Tại sao token có scope `write:repository:bitbucket` vẫn không push được nếu tài khoản chỉ có quyền Read?
2. Token chỉ dùng để clone/fetch Git HTTPS cần scope nào? Khi cần push thì bổ sung những scope nào?
3. Tại sao `read:repository:bitbucket` không đủ để bảo đảm đọc mọi endpoint pull request?
4. Trong Git HTTPS và Basic REST API, username dùng với API token có điểm gì khác?
5. Nếu bị mất chuỗi token đã tạo, bạn có thể mở lại để xem hay thay scope hay không?
6. Khi token bị lộ trong pipeline log, hành động nào cần thực hiện trước?

## 9. Checklist hoàn thành

- [ ] Tôi phân biệt API token cá nhân, repository/project/workspace access token, SSH key và OAuth.
- [ ] Tôi xác định rõ mục đích, tài nguyên, scope và thời hạn trước khi tạo token.
- [ ] Tôi vào đúng trang **Security → Create and manage API tokens** và chọn **Create API token with scopes**.
- [ ] Tôi chọn ứng dụng **Bitbucket**, kiểm tra scope theo nguyên tắc cấp quyền tối thiểu.
- [ ] Tôi hiểu scope Read/Write/Admin có thể độc lập và không làm tăng quyền của tài khoản sở hữu.
- [ ] Tôi đã lưu secret an toàn và biết rằng token chỉ hiển thị một lần.
- [ ] Tôi biết cách thử bằng Git HTTPS hoặc REST API **chỉ đọc** và phân biệt username tương ứng.
- [ ] Tôi biết kiểm tra lỗi 401/403/404, credential cache và branch restrictions.
- [ ] Tôi biết cách tạo token thay thế, cập nhật ứng dụng và revoke token cũ/bị lộ.

Khi hoàn thành, bạn đã có cơ sở xác thực an toàn để thao tác với repository Git, PR và Bitbucket Pipelines trong quy trình cộng tác nhóm. Các quyền cho merge checks, webhook, runner và phát hành chỉ nên được cấp khi nhu cầu thực tế được xác định rõ.

## Tài liệu tham khảo chính thức

- [Create an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/)
- [API token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Using API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Revoke an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/)
- [Manage API tokens for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Revoke an App password — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
