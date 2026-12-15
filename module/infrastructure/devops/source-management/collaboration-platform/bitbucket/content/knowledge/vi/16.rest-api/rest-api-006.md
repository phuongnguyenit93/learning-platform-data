# Tự động hóa bình luận, nhiệm vụ, phê duyệt và trạng thái build

## 1. Mục tiêu bài học

Trong nhóm phát triển dùng **Bitbucket Cloud**, việc kiểm tra pull request (PR) thường kéo theo nhiều tác vụ lặp: thông báo khi PR thiếu mô tả, tạo nhiệm vụ sửa lỗi từ kết quả kiểm tra, đọc trạng thái các nhiệm vụ, ghi nhận kết quả build từ công cụ CI bên ngoài, và theo dõi quyết định của reviewer. **Bitbucket Cloud REST API v2** cho phép thực hiện hoặc tra cứu các hành động này một cách có cấu trúc.

Tuy nhiên, một script có thể tạo hàng trăm bình luận trùng lặp, tự đóng nhiệm vụ chưa hoàn tất, ghi trạng thái build xanh lên **sai commit**, hoặc làm như một người review đã phê duyệt trong khi người đó chưa xem mã. Vì thế, mục tiêu của tự động hóa là **giảm thao tác cơ học và nâng khả năng kiểm chứng**, không thay thế quyết định chuyên môn hoặc vô hiệu hóa merge checks.

Bài thuộc chương **REST API** của module cộng tác phát triển trên Bitbucket, liên kết các kiến thức về workspace, repository Git, quyền, branch, pull request, code review, Bitbucket Pipelines, webhook, runner và bảo mật.

Sau bài học, bạn có thể:

1. Nhận diện các endpoint **comments, tasks, approvals, request changes và commit build statuses** của Bitbucket Cloud REST API v2.
2. Chọn phương thức xác thực, phạm vi quyền (scope) và tài khoản automation phù hợp từng thao tác.
3. Gửi comment tổng quát, comment tại dòng code và tạo task có thể kiểm chứng, không spam PR.
4. Đọc/cập nhật task theo chính sách, phân biệt **task RESOLVED** với **comment resolved**.
5. Hiểu API **approve/unapprove** và **request changes** hoạt động theo danh tính người đang xác thực; không giả mạo review.
6. Tạo/cập nhật build status gắn với **đúng commit SHA**, branch nguồn và job, chống callback cũ ghi đè kết quả hiện tại.
7. Thiết kế quy trình webhook/CI có idempotency, retry, rate-limit handling, audit và tách quyền.
8. Thực hiện bài lab với request read-only trước, chỉ thực hiện POST/PUT/DELETE trong repo thử nghiệm và khi có ủy quyền rõ.

> **Phạm vi:** Hướng dẫn dùng **Bitbucket Cloud** qua `https://api.bitbucket.org/2.0`, không dùng endpoint `/rest/api/latest/...` của **Bitbucket Data Center/Server**. Các tên workspace/repo/PR, Jira key, URL CI và commit SHA đều giả định; code ví dụ **không được tự động thực thi** trong bài này.

## 2. Luồng tự động hóa an toàn

~~~mermaid
flowchart TD
    E["Webhook PR updated hoặc CI event"] --> Q["Nhận sự kiện + xác thực nguồn"]
    Q --> GET["GET PR: state, source SHA, destination"]
    GET --> D{"Đúng repo, PR đang Open, SHA khớp?"}
    D -- "Không" --> STOP["Ghi skip/stale; không ghi trạng thái sai"]
    D -- "Có" --> CI["Chạy test, lint, scan"]
    CI --> S["POST/PUT build status đúng commit"]
    CI --> F{"Có phát hiện cần người xử lý?"}
    F -- "Có" --> CM["POST một comment có mã nhận diện"]
    CM --> TASK["POST task khi policy yêu cầu sửa"]
    F -- "Không" --> OK["Không tạo comment chỉ để nói tất cả đều xanh"]
    TASK --> REV["Human reviewer xem PR"]
    S --> REV
    OK --> REV
    REV --> A{"Review đã hoàn thành?"}
    A -- "Cần sửa" --> CHANGE["Request changes / tasks"]
    A -- "Đạt" --> APPROVE["Approve bằng danh tính reviewer thật"]
    APPROVE --> CHECKS["Merge checks + branch restrictions"]
    CHECKS --> M["Merge theo quyền và chính sách"]
~~~

**Ranh giới trách nhiệm:**

| Loại hành động | Có thể tự động? | Giới hạn cần giữ |
| --- | --- | --- |
| Đọc PR, comments, tasks, commit statuses | Có; thường là read-only. | Không đọc repo private ngoài quyền. |
| Ghi comment CI kết quả | Có, nếu nhóm cho phép và dữ liệu đã kiểm chứng. | Chống trùng, không đưa secret vào comment. |
| Tạo task từ phát hiện rõ ràng | Có, khi finding còn áp dụng cho source SHA hiện tại. | Không tự tạo hàng loạt tác vụ nhiễu. |
| Resolve task | Có thể hỗ trợ bằng kiểm tra khách quan. | Không tự resolve task của reviewer chỉ vì job xanh. |
| Ghi build status | Có, đây là use case automation phổ biến. | Commit SHA, status key, job identity và kết quả phải đúng. |
| Approve/unapprove | API hỗ trợ; chỉ dùng cho **quyết định của danh tính được phép**. | Không “auto-approve” thay người review hoặc đếm bot thay expert. |
| Merge PR | API có endpoint riêng, **không thuộc mục tiêu tự động mặc định của bài**. | Chỉ khi merge checks/branch restrictions và quy trình release cho phép. |

Một comment của bot kiểu “build xanh” và một build status **SUCCESSFUL** là hai loại dữ liệu khác nhau. Comment giúp trao đổi; build status mới phục vụ CI/merge checks theo cấu hình repo. Không dùng comment để thay thế kiểm tra build thực tế.

## 3. Chuẩn bị: danh tính, quyền và xác thực

### 3.1. Bốn nhóm định danh không được nhầm

Ví dụ repo giả định `engineering-demo/checkout-api` có PR `#57` từ `feature/APP-317-search` vào `main`.

| Giá trị | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `workspace` | `engineering-demo` | Định danh workspace trong URL API. |
| `repo_slug` | `checkout-api` | Slug repository, không nhất thiết bằng tên hiển thị. |
| `pull_request_id` | `57` | PR ID **trong repository đó**. |
| `commit` | SHA đầy đủ của source tip | Khóa cho build status và Code Insights; **không dùng tên branch thay SHA**. |
| `comment_id` | `1234` | ID comment đã được API tạo. |
| `task_id` | `77` | ID task đã được API tạo. |
| `status key` | `security-gate` | Khóa định danh một kiểm tra CI trên commit. |

PR `#57` trong repository khác là PR khác; trước khi POST hoặc DELETE, luôn kiểm tra đủ **workspace/repo/PR ID**, source/destination branch và PR `state`.

### 3.2. Chọn credential theo mục đích

Bitbucket Cloud hỗ trợ các phương thức xác thực khác nhau, trong đó có **OAuth 2.0 bearer token** và **Atlassian API token với HTTP Basic** theo hướng dẫn chính thức. **Không** thể lấy bất kỳ API token nào rồi đặt sau `Authorization: Bearer` mà giả định hoạt động.

Ví dụ trong bài sử dụng một **OAuth access token hợp lệ** được cấp cho ứng dụng:

~~~bash
# Các biến được cấp qua secret store/env an toàn, không hardcode vào source.
# BB_OAUTH_TOKEN, BB_WORKSPACE, BB_REPO, BB_PR_ID, BB_SOURCE_SHA
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO"
~~~

Ví dụ `curl` này chỉ minh họa cấu trúc. Endpoint repository có thể cần **repository read scope** bên cạnh những scope cho PR. Nếu dùng Atlassian API token qua Basic, phải tuân thủ cú pháp và quyền của loại token đó; tránh truyền credential trên command line nếu process list/log có thể lộ chúng.

**Không dùng `curl -v` trong log công khai** và không copy access token vào issue, PR, pipeline YAML, screenshot hoặc chat. Với CI, giữ token trong secured variables/secret store, giới hạn runner tin cậy và thời hạn sử dụng.

### 3.3. Scopes cần hiểu chính xác

Trong Bitbucket Cloud có **hai cách gọi scope** tùy loại ứng dụng/token:

| Hoạt động | OAuth 2.0/Connect scope | Forge/API Token scope trong tài liệu Cloud |
| --- | --- | --- |
| Đọc PR, comments, tasks | `pullrequest` | `read:pullrequest:bitbucket` |
| Tạo comment, task; cập nhật task | `pullrequest` theo tài liệu các endpoint tương ứng | `read:pullrequest:bitbucket` theo tài liệu endpoint; vẫn là hành động thay đổi dữ liệu. |
| Approve/unapprove, request changes | `pullrequest:write` | `write:pullrequest:bitbucket`; một số endpoint còn liệt kê `read:pullrequest:bitbucket`. |
| Đọc commit build status | `repository` | `read:repository:bitbucket` |
| Tạo/cập nhật commit build status | `repository` | `read:repository:bitbucket` theo tài liệu endpoint. |

Điểm dễ nhầm là scope mang tên `read:pullrequest:bitbucket` **vẫn có thể được API Cloud dùng cho tạo comment/task**; đây là quy định endpoint hiện hành, **không có nghĩa toàn bộ REST API chỉ cần quyền read để sửa dữ liệu**. Ngoài scope, Bitbucket còn xét quyền repository, danh tính và một số giới hạn thao tác cụ thể.

**Nguyên tắc cấp quyền:** Đọc kỹ scope **theo loại credential và đúng endpoint**; không cấp `write:repository:bitbucket` hoặc quyền admin chỉ vì cần POST một comment. Approval phải được xem là **hành động có ý nghĩa review** và chỉ thực hiện theo danh tính thật của người phê duyệt.

Nguồn: [Bitbucket Cloud REST API — Authentication and scopes](https://developer.atlassian.com/cloud/bitbucket/rest/), [REST API intro](https://developer.atlassian.com/cloud/bitbucket/rest/intro/).

## 4. Sổ tay endpoint Bitbucket Cloud REST v2

Các URL sau đều được ghép với:

~~~text
BASE=https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
PR={BASE}/pullrequests/{pull_request_id}
COMMIT={BASE}/commit/{commit}
~~~

| Hành động | HTTP | Đường dẫn tiếp theo |
| --- | --- | --- |
| Xem một PR | `GET` | `/pullrequests/{id}` |
| Liệt kê comments | `GET` | `/pullrequests/{id}/comments` |
| Gửi comment | `POST` | `/pullrequests/{id}/comments` |
| Đọc/sửa một comment | `GET/PUT` | `/pullrequests/{id}/comments/{comment_id}` |
| Liệt kê tasks | `GET` | `/pullrequests/{id}/tasks` |
| Tạo task | `POST` | `/pullrequests/{id}/tasks` |
| Đọc/sửa task | `GET/PUT` | `/pullrequests/{id}/tasks/{task_id}` |
| Approve | `POST` | `/pullrequests/{id}/approve` |
| Hủy approval của chính mình | `DELETE` | `/pullrequests/{id}/approve` |
| Request changes | `POST` | `/pullrequests/{id}/request-changes` |
| Hủy request changes của chính mình | `DELETE` | `/pullrequests/{id}/request-changes` |
| Xem PR statuses | `GET` | `/pullrequests/{id}/statuses` |
| Liệt kê commit statuses | `GET` | `/commit/{sha}/statuses` |
| Tạo build status | `POST` | `/commit/{sha}/statuses/build` |
| Đọc/sửa build status theo key | `GET/PUT` | `/commit/{sha}/statuses/build/{key}` |

Lưu ý **Cloud** dùng `/pullrequests` (không gạch nối), trong khi URL UI của PR thường chứa `/pull-requests/`. Không dùng URL UI làm API endpoint bằng cách ghép tùy tiện.

### 4.1. Kiểm tra PR trước khi ghi

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID"
~~~

Đối chiếu các trường trong response:

~~~json
{
  "id": 57,
  "state": "OPEN",
  "draft": false,
  "source": {
    "branch": { "name": "feature/APP-317-search" },
    "commit": { "hash": "SOURCE_SHA" }
  },
  "destination": {
    "branch": { "name": "main" },
    "commit": { "hash": "DESTINATION_SHA" }
  }
}
~~~

JSON là **phần minh họa được rút gọn**; `SOURCE_SHA`/`DESTINATION_SHA` không phải SHA hợp lệ. Trong code thật cần đọc đầy đủ object và quyền truy cập, kể cả `source.repository` khi PR đến từ fork.

### 4.2. Phân trang danh sách

Các endpoint list comments, tasks, statuses có thể trả về object phân trang gồm `values` và `next`. Không dừng ở trang đầu nếu PR có nhiều thảo luận.

~~~json
{
  "values": [
    { "id": 1234, "content": { "raw": "Review needed" } }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/pullrequests/57/comments?page=2"
}
~~~

Đây là response **giả định**. Khi đi theo `next`, chỉ dùng URL được trả về từ Bitbucket và kiểm tra domain/protocol tin cậy; không tự chuyển header Authorization tới URL ngoài domain. Nên xử lý `pagelen`, lỗi mạng và rate limit cho automation có lượng PR lớn.

## 5. Tự động hóa bình luận trên pull request

### 5.1. Comment tổng quát: một thông điệp có thể hành động

Ví dụ bot kiểm tra rằng PR lab chưa ghi cách kiểm thử. Với danh tính có quyền, payload Cloud có trường `content.raw`:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"content":{"raw":"[quality-bot:docs-check] PR này chưa ghi cách kiểm thử. Vui lòng bổ sung test command và kết quả thực tế."}}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/comments"
~~~

Nếu thành công, endpoint trả comment mới, thường với mã phản hồi `201 Created`, kèm `id`, `content`, người viết và link. Lưu **comment ID** để truy vết; không xem body response như một xác nhận rằng reviewer đã làm theo yêu cầu.

**Không spam:** Mỗi lần PR updated hoặc webhook được retry, đừng POST y hệt comment. Trước khi gửi:

1. Đọc comments của PR bằng `GET`, theo toàn bộ phân trang.
2. Tìm marker có namespace, ví dụ `[quality-bot:docs-check]` và **source SHA/policy version**.
3. Nếu comment phù hợp đã tồn tại, cập nhật nó khi API và quyền cho phép hoặc bỏ qua.
4. Nếu phát hiện mới thực sự khác, tạo comment mới với lời giải thích ngắn và link chứng cứ.
5. Không bình luận “PASS” trên mọi build nếu build status đã thể hiện đầy đủ.

### 5.2. Khi nào nên dùng comment inline?

Bitbucket hỗ trợ gửi comment tại file/dòng bằng object `inline`, ví dụ trên một dòng **được thay đổi** trong PR:

~~~json
{
  "content": {
    "raw": "[quality-bot:auth-check] Kiểm tra phân quyền tại đây và bổ sung test cho người dùng không có quyền."
  },
  "inline": {
    "path": "src/auth/permissions.ts",
    "to": 42
  }
}
~~~

Đây là payload **minh họa**; đường dẫn và dòng phải tồn tại trong diff phù hợp. Theo API, `inline.to` nói tới dòng ở phiên bản **mới** và `inline.from` nói tới dòng ở phiên bản **cũ**. Nếu cung cấp đồng thời `from` và `to`, API có quy tắc bỏ qua một phía; để tránh comment sai chỗ, chỉ chọn **một** anchor phù hợp.

Sau khi source branch có commit mới, một comment inline có thể bị **outdated** hoặc vị trí hiển thị thay đổi. Nên xác minh diff/source SHA trước khi gửi; nếu không xác định được anchor tin cậy, dùng **comment tổng quát** kèm file/path và link tới báo cáo, không tạo comment tại dòng đoán mò.

Nguồn: [Atlassian Developer — Pullrequests API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) và [Atlassian Developer Community — Inline comments](https://community.developer.atlassian.com/t/api-post-endpoint-for-inline-pull-request-comments/60452).

### 5.3. Phản hồi vào comment sẵn có

Một comment mới có thể tham chiếu **parent comment ID**, ví dụ:

~~~json
{
  "content": {
    "raw": "Đã chạy lại kiểm tra trên commit hiện tại; vui lòng xem log CI trong PR."
  },
  "parent": {
    "id": 1234
  }
}
~~~

Không gửi phản hồi tự động kiểu “đã giải quyết” nếu scanner chưa chạy lại hoặc code chưa được sửa. Luồng comment phải giữ **ngữ cảnh reviewer và source SHA**, và bot nên có identity/marker riêng để người đọc phân biệt với quyết định của con người.

### 5.4. Sửa và giải quyết comment

Bitbucket Cloud có `PUT /comments/{comment_id}` và các endpoint giải quyết thảo luận `POST /comments/{comment_id}/resolve`, `DELETE /comments/{comment_id}/resolve`. Tuy nhiên **comment resolution khác task resolution**: đừng dùng `PUT task` khi mục đích chỉ là đóng một discussion, cũng đừng coi một comment đã resolved là một task đã hoàn thành.

Không tùy tiện sửa/xóa comment của người khác. Giới hạn theo quyền người tạo và chính sách repo; giữ audit khi một bot cần sửa lời giải thích hoặc rút thông tin sai.

## 6. Tạo và quản lý nhiệm vụ (PR tasks)

### 6.1. Task khác comment ở đâu?

**Comment** có thể là câu hỏi, nhận xét hoặc đề xuất. **Task** là một mục việc cần hoàn thành trong PR; nếu nhóm bật merge check “No unresolved tasks”, việc còn task chưa xử lý có thể ảnh hưởng merge.

| Tình huống | Chọn gì? | Vì sao? |
| --- | --- | --- |
| CI đưa thông tin build thành công | Build status, không nhất thiết comment. | Tránh spam. |
| Scanner phát hiện bug cần sửa | Task + comment có context nếu cần. | Có việc cụ thể và trạng thái theo dõi. |
| Reviewer hỏi vì sao dùng thuật toán | Comment. | Chưa chắc là lỗi bắt buộc sửa. |
| Thiếu test phân quyền bắt buộc | Task. | Có điều kiện chấp nhận rõ. |
| Một test flaky do hạ tầng | Incident/CI issue và comment nếu liên quan. | Không tự quy trách nhiệm cho author. |

### 6.2. Tạo task đơn giản

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks
~~~

Payload tối thiểu:

~~~json
{
  "content": {
    "raw": "[quality-bot:authz-test] Bổ sung test đảm bảo người không có quyền không đọc được đơn hàng của người khác."
  }
}
~~~

Ví dụ gửi bằng Bash:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"content":{"raw":"[quality-bot:authz-test] Bổ sung test cho tài khoản không có quyền."}}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks"
~~~

Nếu thành công, API trả `201 Created` và `task_id`. Không hardcode ID trong automation; **lưu ID thực tế** từ response. Một task có thể được gắn với comment có sẵn qua trường `comment` dùng comment ID đúng; hữu ích khi reviewer đã tạo comment tại dòng cụ thể.

### 6.3. Đọc danh sách tasks và một task

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks"
~~~

Đọc một task đã biết:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks/$BB_TASK_ID"
~~~

Theo API Cloud, task có `id`, `content.raw`, `state`, người tạo, `resolved_on`/`resolved_by` khi được resolve và liên kết tới comment nếu có. Chỉ dùng dữ liệu được **GET từ server** để quyết định task nào đang chờ xử lý.

### 6.4. Resolve task có điều kiện

Cloud hỗ trợ:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks/{task_id}
~~~

Để cập nhật task, API cho phép các trường `state` và `content`. Payload minh họa:

~~~json
{
  "state": "RESOLVED"
}
~~~

Trước khi tự động resolve, phải xác minh:

1. Task được **bot tạo**, hoặc reviewer/người sở hữu đã **cho phép** bot cập nhật.
2. Kết quả test/scan cuối cùng thực sự chứng minh **yêu cầu của task** đã đạt.
3. Scan gắn đúng **source commit SHA hiện tại**, không phải build cũ.
4. Không có thay đổi code mới làm kết quả lại không áp dụng.
5. Không biến việc “resolve” thành cách vượt qua merge checks.

Nếu scanner không thể chứng minh nội dung đã sửa, thay vì tự resolve, **bình luận cập nhật bằng chứng** và yêu cầu reviewer xác nhận. Đừng xóa task để giảm số lượng blocker.

### 6.5. Khử trùng lặp task

`POST /tasks` **tạo task mới**; không mặc nhiên idempotent. Webhook retry có thể tạo nhiều task giống nhau:

~~~text
Key nội bộ:
workspace/repo/PR-ID + rule-id + issue-fingerprint + source-sha-policy
~~~

Trước POST, đọc tasks chưa giải quyết và so marker/rule, path, nội dung và commit nếu liên quan. Nếu đã tồn tại, **cập nhật task hiện có hoặc bỏ qua**. Khi scan mới thay finding cũ, ghi nhận rõ task đã lỗi thời thay vì xóa bằng chứng tùy tiện.

**Thận trọng:** Quy tắc “source SHA thay đổi → tạo task mới” có thể tạo nhiều task cho cùng một lỗi chưa sửa. Nên tách `finding fingerprint` ổn định khỏi `scan revision` để quyết định **giữ một task đang mở** khi lỗi còn tồn tại.

## 7. API phê duyệt: chỉ danh tính đang xác thực được ghi nhận

### 7.1. Approve thực sự làm gì?

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Theo Atlassian, thao tác này **approve PR với tư cách tài khoản đang xác thực** và trả về đối tượng `participant` phản ánh review decision của tài khoản đó. **Không** có tham số `user_id` để tùy ý approve thay người khác trong API này.

Ví dụ **chỉ để reviewer được giao thực hành trên PR lab**, sau khi đã đọc diff:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_REVIEWER_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/approve"
~~~

`BB_REVIEWER_OAUTH_TOKEN` phải đại diện cho **chính reviewer có quyền**, và hành động chỉ được thực hiện theo **quyết định phê duyệt của họ**. Không dùng token reviewer lưu trong CI để auto-approve khi unit tests xanh; điều đó đánh tráo một kết quả máy móc thành đánh giá con người.

### 7.2. Hủy phê duyệt của chính mình

~~~text
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Ví dụ trên PR lab:

~~~bash
curl --fail --silent --show-error \
  --request DELETE \
  --header "Authorization: Bearer $BB_REVIEWER_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/approve"
~~~

Nếu thành công, API thường trả **`204 No Content`**. Thao tác này rút **approval của tài khoản đang xác thực**, không phải hủy approval của reviewer khác.

### 7.3. Request changes khi reviewer chưa đồng ý

Ngoài approve, Cloud có:

~~~text
POST   /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/request-changes
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/request-changes
~~~

Các endpoint ghi nhận/rút lại **request changes của chính danh tính hiện tại** theo quyền. Chúng không thay thế việc tạo **task giải thích vấn đề cụ thể**. Một reviewer có thể request changes rồi comment hoặc tạo task; khi tác giả sửa, reviewer xem lại commit mới và rút request changes/approve **theo quyết định thực**.

### 7.4. Quy tắc không auto-approve dựa trên CI

**Không triển khai workflow:** “Nếu `security-scan` PASSED thì bot gọi `/approve` bằng token reviewer”. Những nguy cơ:

- Review chuyên môn và security threat modeling không được thực hiện.
- Approval được ghi dưới danh tính người thật nhưng họ chưa đọc commit mới.
- Đổi source/destination sau kết quả CI có thể khiến approval không còn phù hợp.
- Reviewer có thể bị coi là chịu trách nhiệm cho nội dung họ không xem.
- Merge checks về **minimum approvals** và default reviewers có thể có quy tắc tính riêng, không được suy rằng mọi approval bot đều được tính.

**Thay thế phù hợp:** CI công bố build status và, nếu cần, comment/task có bằng chứng; reviewer thật mới đưa ra `approve`/`request-changes`. Một ứng dụng có chức năng approve được dùng như giao diện kỹ thuật để **ghi đúng quyết định đã được con người đưa ra**, không phải sinh ra quyết định đó.

## 8. Tự động hóa commit build status

### 8.1. Build status khác Code Insights report

| Đối tượng | Endpoint | Vai trò |
| --- | --- | --- |
| **Commit build status** | `/commit/{sha}/statuses/build` | Ghi trạng thái CI trên commit, có thể liên quan merge checks. |
| **Code Insights report** | `/commit/{sha}/reports` | Ghi báo cáo phân tích và annotations, có `result` riêng. |
| **PR comment** | `/pullrequests/{id}/comments` | Trao đổi bằng ngôn ngữ tự nhiên, không phải build gate. |
| **PR task** | `/pullrequests/{id}/tasks` | Việc cần sửa, có trạng thái xử lý. |

Không nhầm các trạng thái:

~~~text
Build status: INPROGRESS / SUCCESSFUL / FAILED
Code Insights: PENDING / PASSED / FAILED
PR task: OPEN / RESOLVED
PR lifecycle: OPEN / MERGED / DECLINED
~~~

Chúng thuộc **các mô hình dữ liệu khác nhau**, không được dùng thay nhau trong JSON payload.

### 8.2. POST build status vào đúng SHA

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
~~~

Ví dụ thông báo một external CI job bắt đầu chạy trên source SHA đã được xác định:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"key":"external-ci-tests","state":"INPROGRESS","name":"External CI tests","description":"Test run started","url":"https://ci.example.invalid/builds/219","refname":"feature/APP-317-search"}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build"
~~~

`ci.example.invalid` là **địa chỉ minh họa**, không phải hệ thống build đang hoạt động. Trước khi chạy thật, dùng URL build nội bộ HTTPS hợp lệ, chỉ chứa dữ liệu được phép công bố. `BB_SOURCE_SHA` phải là **SHA của code thực sự được job test**, hoặc report phải diễn đạt rõ chế độ merge-result.

**Ý nghĩa trường:**

- `key`: định danh một status check, ví dụ `external-ci-tests`. Dùng namespace của team để tránh trùng.
- `state`: tiến độ/kết quả CI (`INPROGRESS`, `SUCCESSFUL`, `FAILED` theo use case ví dụ).
- `name`: tên hiển thị.
- `description`: mô tả ngắn, không để lộ secret.
- `url`: link tới build cụ thể.
- `refname`: **source branch** để liên kết status với PR khi cần, theo tài liệu Atlassian.

Atlassian nói rõ để liên kết commit status với PR, trường `refname` phải được đặt thành **source branch của PR**. Không dùng `main` làm `refname` khi build cho PR từ `feature/APP-317-search`.

Nguồn: [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

### 8.3. Chuyển status từ chạy sang kết quả cuối

Cloud API cho phép update theo **`key` và SHA**:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
~~~

Ví dụ job đã kết thúc thành công và CI owner xác minh đúng SHA:

~~~bash
curl --fail --silent --show-error \
  --request PUT \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"state":"SUCCESSFUL","name":"External CI tests","description":"All required tests passed on checked-out revision","url":"https://ci.example.invalid/builds/219","refname":"feature/APP-317-search"}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build/external-ci-tests"
~~~

Nếu test thất bại, ghi `FAILED` cùng log/build link đúng. **Không** ghi `SUCCESSFUL` chỉ vì job runner chạy xong với exit code 0 nếu scanner/test thực tế báo fail hoặc việc upload kết quả không hoàn tất.

### 8.4. Đọc status và đối chiếu PR

~~~bash
# Tất cả commit statuses của SHA nguồn:
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses"

# Một status theo key:
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build/external-ci-tests"
~~~

Đối chiếu thêm:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/statuses
~~~

Nếu status có trên commit nhưng không hiển thị như mong đợi ở PR, kiểm tra **source SHA, source branch `refname`, nguồn repository/fork và PR state**, thay vì POST thêm hàng chục status với key khác.

### 8.5. Khóa status và quyền cập nhật

Theo REST docs, **POST với cùng `key` trên cùng commit có thể ghi đè status cũ**. Atlassian đã áp dụng quy tắc **chỉ creator của status (hoặc repository admin theo ngoại lệ) được sửa/overwrite status đã có**. Do đó:

- Cùng một status key nên được quản lý bởi **một integration identity** ổn định.
- Không dùng nhiều bot/tài khoản tranh nhau update cùng `key`.
- Nếu đổi integration, thiết kế migration/status key mới có kiểm soát.
- Không dùng quyền admin để bỏ qua xung đột ownership nếu chưa phân tích nguyên nhân.
- Khi retry, phải đối chiếu job ID/attempt và SHA để tránh callback cũ ghi đè kết quả mới.

Nguồn: [Atlassian — Updating commit status permissions](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/).

## 9. Ngăn kết quả build của commit cũ tác động lên commit mới

### 9.1. Race condition ví dụ

~~~text
09:00  PR source = A. CI job #100 bắt đầu test A.
09:02  Author push commit B. PR source = B.
09:04  CI job #101 của B hoàn tất SUCCESSFUL.
09:07  Job #100 hoàn tất sau, kết quả FAILED cho A.
~~~

**Đúng:** Job #100 cập nhật status **A**; job #101 cập nhật status **B**. Mỗi commit có bằng chứng riêng.

**Sai:** Job #100 lấy “branch tip mới nhất” là B tại thời điểm publish rồi ghi FAILED của A lên B, hoặc dashboard chỉ lấy **job kết thúc mới nhất** và tuyên bố B thất bại. Tương tự, tạo comment/task trong PR B dựa trên findings A mà không xác nhận còn áp dụng là thiếu an toàn.

### 9.2. Mô hình revision-aware

Một integration tốt lưu **ngay lúc enqueue job**:

~~~text
workspace + repository + PR ID
source repository + source SHA
destination repository + destination SHA (nếu test merge result)
job ID / attempt ID / status key
tool version + ruleset
analyzed commit/tree
~~~

Sau khi scan:

1. Kiểm tra **artifact và analyzed revision** thuộc job thật.
2. Ghi build status vào **SHA đã test**, không vào tip mới được tra sau cùng.
3. Nếu cần comment/task, GET PR để đối chiếu source hiện tại; nếu source đã đổi, ghi kết quả vào history/Audit, **không tự tạo blocker stale** trên PR B.
4. Nếu scan **merge result**, ghi rõ nguồn/destination SHA đã dùng; đích có thể đổi sau scan.
5. Với job retry cùng `key`/SHA, chỉ job attempt hợp lệ mới được cập nhật status.

### 9.3. Pseudocode tối thiểu

~~~text
on_job_start(event):
    job.source_sha = event.source_sha
    job.destination_sha = event.destination_sha
    job.id = unique_build_id
    job.status_key = approved_status_key

scan(job.checked_out_tree)
result = actual_test_result()

if job.checked_out_tree != job.expected_tree:
    record("INVALID_INPUT")
    do_not_mark_success()
else:
    publish_build_status(commit=job.source_sha,
                         key=job.status_key,
                         state=result)

pr = get_current_pr()
if pr.source.commit.hash != job.source_sha:
    record("STALE_FOR_CURRENT_PR")
    do_not_create_new_pr_task_from_old_finding()
else:
    update_bot_comment_or_task_if_policy_allows()
~~~

Pseudocode này minh họa **chính sách của nhóm**, không phải hàm SDK có sẵn. Nếu phân tích merge result, phần so sánh phải bổ sung destination SHA và loại cây mã; không áp dụng kiểm tra `HEAD = source SHA` máy móc cho mọi PR pipeline.

## 10. Webhook, Pipelines, runner và chống gửi lặp

### 10.1. Thiết kế pipeline

Một luồng CI thường gồm:

~~~text
PR created/updated -> trigger Pipelines hoặc webhook
 -> GET PR + source SHA
 -> run tests/security scan
 -> POST/PUT status theo SHA
 -> nếu có finding: comment/task đã deduplicate
 -> reviewer đọc và ra quyết định
 -> merge checks kiểm tra builds/approvals/tasks
~~~

Trong Bitbucket Pipelines, các biến như `BITBUCKET_COMMIT`, `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG`, `BITBUCKET_PR_ID`, `BITBUCKET_PR_DESTINATION_COMMIT` giúp gắn job với revision. Pipeline PR có thể kiểm thử **cây mã sau mô phỏng merge**, nên phải ghi thêm **commit/cây mã thực sự được test** và đích được sử dụng.

### 10.2. Webhook không luôn đến đúng một lần

Webhook có thể bị gửi lại sau timeout, hoặc đến không đúng thứ tự. Bộ nhận nên:

1. Xác thực nguồn webhook bằng cơ chế được Bitbucket hỗ trợ và kiểm tra repository được cho phép.
2. Tạo khóa theo `workspace/repo/event-id/PR-id/source-sha` hoặc dữ liệu tương đương đã xác minh.
3. Đọc lại trạng thái PR mới nhất trước tác vụ ghi.
4. Không retry POST comment/task mù quáng khi không biết request trước đã thành công.
5. Dùng hàng đợi với backoff cho lỗi tạm thời, và dead-letter/audit cho lỗi kéo dài.
6. Không chuyển secret hoặc toàn bộ diff/private comment vào log webhook.

### 10.3. Idempotency cho từng API

| Hành động | Nguy cơ khi retry | Cách xử lý |
| --- | --- | --- |
| `GET PR/comments/tasks/status` | Ít nguy cơ ghi, nhưng có pagination/rate limit. | Cache ngắn có điều kiện, vẫn đọc lại khi quyết định merge. |
| `POST comment` | Tạo nhiều comment giống nhau. | Dùng marker + tìm comment cũ trước POST; lưu ID. |
| `POST task` | Tạo nhiều task trùng. | Fingerprint finding và tra tasks hiện có. |
| `PUT task` | Resolve sai task khi finding đã khác. | GET task, kiểm tra ID/owner/source SHA và policy trước PUT. |
| `POST approve` | Ghi quyết định dưới danh tính đang xác thực. | Chỉ người thật quyết định, không retry tự động để đạt approvals. |
| `POST/PUT build status` | Ghi đè kết quả của job mới hơn. | Khóa SHA/key/job attempt và kiểm soát creator. |

**Idempotency không chỉ là tránh lỗi HTTP:** Một request có thể thành công trên server nhưng client timeout trước khi nhận response. Với POST comment/task, **GET để tìm dấu vết** trước khi thử lại; nếu chưa chắc, chọn phản hồi có điều kiện thay vì tạo hàng loạt.

## 11. Quyền riêng tư và an toàn khi bot ghi vào PR

### 11.1. Tách danh tính của bot và reviewer

Nên có:

- **Bot CI** dùng token riêng chỉ đủ để công bố build status, comment/task khi có nhu cầu; không dùng token cá nhân reviewer.
- **Human reviewer** dùng danh tính đã được tổ chức xác thực để approve/request changes, không đưa token vào CI.
- **Repo/project admin** quản lý branch restrictions, merge checks và quyền; không dùng token admin cho mọi job.
- **Webhook receiver** có quyền nhận event và chỉ gọi API được cho phép, không tự có quyền deploy production.

### 11.2. Không tiết lộ dữ liệu

| Dữ liệu | Cách bảo vệ |
| --- | --- |
| OAuth/API token | Secret store, rotation, không đưa vào `curl -v`/screenshot/log. |
| Log scanner | Link tới trang có phân quyền, không paste stack trace chứa PII/secret vào comment. |
| Security finding | Chỉ ghi mức chi tiết phù hợp người xem repo, tránh công bố bí mật khai thác hoặc khách hàng. |
| PR từ fork | Không tự chạy code chưa tin cậy với runner chứa production secrets. |
| Bot comment | Ghi source SHA, policy ID và link bằng chứng; tránh comment với lời lẽ như một con người đã review. |
| Quyền approve | Đảm bảo hành động được khởi tạo từ reviewer thật; không chia sẻ danh tính/chữ ký số. |
| Trạng thái build | Chỉ ghi kết quả thật; không ép SUCCESSFUL để cho qua merge check. |

### 11.3. Chặn merge không chỉ bằng bot

**Branch restrictions** có thể cấm push trực tiếp vào `main`. **Merge checks** kiểm tra approvals, unresolved tasks, successful builds và những điều kiện khác. Khả năng **enforce** các check trong Bitbucket Cloud tùy gói và cấu hình; với một số gói, check chỉ gợi ý/cảnh báo.

Đừng cho rằng một PR có comment “CI passed” hoặc task đã resolved đồng nghĩa Bitbucket sẽ **chặn mọi merge sai quy trình**. Kiểm tra thực tế trên repo lab, hạn chế direct push và có review của người phụ trách.

## 12. Phân biệt yêu cầu API hợp lệ và kết quả thao tác

### 12.1. HTTP response codes cần nắm

| HTTP | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| `200 OK` | Đọc/update/approve thành công tùy endpoint. | Kiểm tra body, `id`, `state` và SHA. |
| `201 Created` | Comment/task/status mới được tạo. | Lưu ID, location hoặc key nếu trả về. |
| `204 No Content` | DELETE approval/request changes thành công. | Không cố parse JSON từ body rỗng. |
| `400 Bad Request` | Payload sai schema, state, line anchor, trường bắt buộc. | Đọc lỗi, sửa request; không retry nguyên payload mãi. |
| `401 Unauthorized` | Credential sai/hết hạn/chưa xác thực. | Kiểm tra loại token, không in token. |
| `403 Forbidden` | Thiếu quyền/scope hoặc hành động không được phép. | Kiểm tra actor và scope; không lấy token admin để bypass. |
| `404 Not Found` | Sai repo/ID/SHA, resource không có hoặc quyền che dữ liệu. | Xác minh path, workspace, fork và tài khoản. |
| `409 Conflict` | Trạng thái resource hoặc cập nhật cạnh tranh, tùy endpoint. | GET lại resource và đối chiếu trước retry. |
| `429 Too Many Requests` | Rate limit. | Tôn trọng Retry-After khi có; backoff và giới hạn concurrency. |
| `5xx` | Lỗi máy chủ hoặc đường truyền. | Retry có backoff nhưng kiểm tra idempotency trước khi POST lại. |

Không tất cả endpoint đều trả đúng cùng một tập HTTP codes; bảng là **hướng dẫn chẩn đoán**, phải đối chiếu response và tài liệu của endpoint cụ thể.

### 12.2. Kiểm tra JSON thay vì chỉ kiểm tra HTTP

Sau `GET PR`, kiểm tra `state=OPEN`, `source.commit.hash` và `destination.branch.name`. Sau `POST comment`, lưu comment `id`. Sau `POST task`, lưu task `id/state`. Sau `POST approve`, kiểm tra `participant.user` có đúng tài khoản đang thực hiện hay không. Sau `PUT build status`, GET lại theo **commit SHA và key** để xác minh `state`, `refname`, `url`.

Nếu API trả 200 nhưng repo/PR không đúng, tác vụ vẫn sai nghiệp vụ. Không bỏ qua bước đối chiếu đầu vào và response.

## 13. Đặt tiêu chuẩn vận hành cho automation

### 13.1. Một tập quy tắc mẫu

| Rule ID | Trigger | Hành động bot | Điều kiện chống lỗi |
| --- | --- | --- | --- |
| `docs-required` | PR Open, có thay đổi API. | Comment yêu cầu mô tả docs/test nếu thiếu. | Chỉ gửi một comment theo PR+rule khi phát hiện còn đúng. |
| `authz-test` | Scanner phát hiện test quyền thiếu. | Tạo task với source SHA và bằng chứng. | Kiểm tra finding hiện tại, không tạo task trùng. |
| `external-ci-tests` | CI job bắt đầu/kết thúc. | POST INPROGRESS, PUT SUCCESSFUL/FAILED. | Đúng SHA, key, build attempt và actor. |
| `review-needed` | PR Ready, thiếu reviewer. | Tạo thông báo hoặc comment theo policy. | Không auto-approve thay reviewer. |
| `stale-ci-result` | PR source tip đã đổi. | Không dùng result cũ, yêu cầu chạy lại. | So source SHA trước khi tuyên bố current. |

### 13.2. Chỉ số nên theo dõi

- **Duplicate comments/tasks per PR:** đo nhiễu do webhook/retry.
- **Wrong-commit status incidents:** đo số lần báo cáo gắn sai SHA.
- **Time to first actionable review:** xem bot có giúp đưa PR tới đúng người không.
- **Task false positive rate:** có task không còn áp dụng hoặc scanner báo sai?
- **CI freshness lag:** thời gian từ push mới đến status cuối đúng SHA.
- **Rate-limit/error counts:** phát hiện integration thiếu backoff hoặc quyền.
- **Unauthorized write attempts:** theo dõi lỗi scope/quyền, tránh mở rộng permission bừa bãi.

Không dùng “số comment do bot tạo” làm KPI thành công; mục tiêu là **ít nhiễu, bằng chứng rõ, không bỏ sót kiểm soát**.

### 13.3. Checklist phát hành một bot mới

1. Chạy **read-only** ở repository lab để xác nhận endpoint và response.
2. Dùng credential riêng theo least privilege, có owner/rotation.
3. Bật **dry-run** hiển thị request dự kiến nhưng không POST.
4. Chỉ mở quyền ghi cho repo lab khi được phê duyệt.
5. Thử duplicate webhook, network timeout và commit A→B trong khi job còn chạy.
6. Thử 401/403/404/429/5xx trong môi trường kiểm soát; không tạo sự cố trên production.
7. Kiểm tra UI Bitbucket có đúng comment/task/status sau mỗi request.
8. Ghi audit: request ID nếu có, nguồn event, PR/SHA, action, actor, kết quả.
9. Xác nhận branch restrictions và merge checks còn được tuân thủ.
10. Xây rollback/killswitch để dừng bot khi nó gửi spam hoặc công bố status sai.

## 14. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| API trả 401 | Dùng API token Basic như Bearer, token hết hạn. | Xác định loại credential, sửa auth, không log secret. |
| API trả 403 khi approve | Thiếu `pullrequest:write` hoặc người dùng không có quyền review. | Kiểm tra actor/scope, không giả mạo người khác. |
| Comment POST thành công nhưng không thấy trên PR mong muốn | Sai workspace/repo/PR ID hoặc đang xem nhầm tab. | GET lại PR, GET comments theo đúng path, xác minh comment ID. |
| Comment inline xuất hiện ở đầu/cuối thay vì đúng dòng | Dùng `inline.from/to` sai, dòng không thuộc diff. | Xác minh file/diff, dùng một phía anchor, xem comment response. |
| Webhook tạo nhiều comment giống nhau | Retry, nhiều worker, không có idempotency. | Marker, GET trước POST, lưu comment ID và khóa theo rule/fingerprint. |
| Task bị resolve dù lỗi vẫn còn | Bot chỉ nhìn status xanh hoặc kết quả commit cũ. | Kiểm tra source SHA và evidence; reviewer xác nhận trước resolve. |
| Task không hiện dưới comment | Payload liên kết comment ID sai hoặc chỉ tạo standalone task. | GET comment/task, kiểm tra `comment` của task. |
| Approval của bot không được tính theo mong đợi | Tài khoản/role/merge checks không hợp lệ, bot không thay reviewer thật. | Đọc participant/merge checks, yêu cầu review thực. |
| Reviewer đã push thêm commit sau approval | Quy trình reset approvals hoặc review cần cập nhật. | Xem latest diff, mời reviewer xem lại. |
| Build status đã POST nhưng PR không hiển thị | Sai SHA hoặc `refname`, nhầm source fork/repo. | Đối chiếu PR source commit và path status. |
| PUT status bị từ chối | Status do actor khác tạo; scope/quyền không phù hợp. | Dùng cùng integration identity hoặc cơ chế di chuyển có quản trị. |
| Job cũ ghi đè trạng thái job mới | Cùng SHA/key nhưng không kiểm tra attempt ID. | Khóa job và quyền update, chống callback cũ. |
| Pipeline xanh nhưng Code Insights đỏ | Hai hệ thống kết quả/gate khác nhau. | Xem từng report/check thực tế, không quy đổi trạng thái. |
| Merge check chỉ cảnh báo | Chưa bật enforce hoặc gói không hỗ trợ. | Kiểm tra policy/plan, không tuyên bố PR đã được chặn. |
| Pagination làm bot bỏ sót task cũ | Chỉ đọc trang đầu của `/tasks` hoặc `/comments`. | Theo `next`, có giới hạn an toàn và quyền truy cập đúng. |
| 429/timeout gây spam | Retry POST không kiểm tra đã tạo thành công chưa. | Backoff và kiểm tra idempotency trước retry. |
| PR từ fork không lấy đúng source commit | Script luôn đọc branch cùng tên ở destination repo. | Dùng `source.repository` và `source.commit.hash` của PR. |
| Log chứa token hoặc dữ liệu bảo mật | In header `Authorization`, payload scanner, diff. | Thu hồi/rotate secret, hạn chế log, xử lý dữ liệu đã lộ. |

## 15. Bài thực hành: CI bot hỗ trợ reviewer mà không auto-approve

### 15.1. Môi trường

Repository private **lab** `training-team/checkout-lab`, PR giả định `#57` từ `feature/APP-317-review` vào `main`. Người hướng dẫn cung cấp quyền **read-only** để quan sát và, nếu được phê duyệt, **credential bot riêng** chỉ cho các thao tác comment/task/status trong repo lab. Một reviewer thật có tài khoản riêng để thực hành approve/unapprove.

Không chạy bài lab trên repo production. Nếu chưa có quyền ghi, hoàn thành phần **GET/dry-run** và ghi `NOT RUN — no authorized write credential`.

### Phần A — Khám phá PR và dữ liệu có sẵn

1. GET PR, ghi `state`, `source.branch.name`, `source.commit.hash` và `destination.branch.name`.
2. GET comments/tasks/statuses, xử lý `next` khi có.
3. Kiểm tra user bot và quyền được cấp theo tài liệu API.
4. Viết bảng các thao tác dự kiến; đánh dấu thao tác nào chỉ đọc, thao tác nào ghi.

### Phần B — Comment và task không trùng

1. Trong repo lab, giả lập một PR thiếu cách kiểm thử.
2. Bot POST một comment `[quality-bot:docs-check]` chứa yêu cầu rõ ràng.
3. GET comments, lưu comment ID; gửi lại cùng webhook/event giả lập và kiểm tra bot **không tạo bản sao**.
4. Tạo một task `[quality-bot:authz-test]` nếu nội dung lab thật sự còn thiếu test quyền.
5. Ghi task ID và `state`; khi author hoàn tất, người được giao xác minh test rồi mới PUT `RESOLVED`.

### Phần C — Build status trên đúng SHA

1. Lấy SHA đầy đủ **A** của PR.
2. POST build status `external-ci-tests` với `INPROGRESS` và `refname` đúng source branch.
3. Chạy test lab hoặc dùng kết quả CI thực tế đã chuẩn bị.
4. PUT `SUCCESSFUL` hoặc `FAILED` theo kết quả thực; GET lại status trên **A**.
5. Push commit **B** mới trong lab; giải thích vì sao status A không tự chứng minh B.
6. Chạy lại test B và ghi status **B**, không ghi đè status A.

### Phần D — Phê duyệt có chủ đích

1. Reviewer mở PR và đọc diff, comments, tasks và CI mới nhất.
2. Nếu chưa đạt, reviewer dùng **Request changes** kèm lý do/task phù hợp.
3. Nếu đã đạt, reviewer **đích thân quyết định** có approve hay không.
4. Trong lab có ủy quyền, reviewer có thể gọi API `POST /approve` bằng danh tính của mình, rồi GET PR để xác nhận `participant`.
5. Nếu muốn rút approval, reviewer dùng `DELETE /approve` với chính danh tính đó.
6. Xác nhận việc bot có build status **không tự tạo approval**.

### Phần E — Kiểm tra và báo cáo

1. Xem PR trên Bitbucket để xác minh comment, task, reviewer và build status.
2. Đối chiếu branch restrictions/merge checks với trạng thái PR.
3. Thử tình huống callback job A về sau job B và mô tả cách bot tránh đăng nhầm status.
4. Ghi những tác vụ `NOT RUN` nếu không có quyền thật.
5. Đề xuất ít nhất một cải tiến về idempotency, logging hoặc tách quyền.

### Mẫu báo cáo

~~~text
Workspace/repository/PR: ...
Source -> Destination: ...
Source SHA A / B: ...
Bot identity / credential type / scopes: ...
API GET PR/comments/tasks/statuses: PASS / FAIL / NOT RUN
Comment marker và comment ID: ...
Kết quả thử webhook trùng: ...
Task ID / trạng thái / bằng chứng resolve: ...
Build status key / SHA / refname: ...
Kết quả CI thật, build URL: ...
Reviewer identity và quyết định: ...
Approve/unapprove API: PASS / FAIL / NOT RUN
Merge checks và branch restrictions: ...
HTTP errors/rate limit (nếu có): ...
Rủi ro secret hoặc dữ liệu nhạy cảm: ...
Audit log / người phụ trách / bước tiếp: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Endpoint** | Phân biệt comments, tasks, approvals và statuses của Cloud REST v2. |
| **Quyền** | Dùng scope/credential phù hợp, không chia sẻ token reviewer. |
| **Bình luận** | POST được comment hữu ích trong lab và ngăn bản sao do retry. |
| **Nhiệm vụ** | Task có ID/owner, chỉ RESOLVED sau khi có bằng chứng. |
| **Phê duyệt** | Approval là quyết định của danh tính đang xác thực, không phát sinh từ CI xanh. |
| **Build status** | Đúng SHA, key, refname, job và kết quả thật. |
| **Race/idempotency** | Không để job A ghi nhầm status/comment cho source B. |
| **Kiểm soát merge** | Không dùng bot để lách review, merge checks hoặc branch restrictions. |
| **Truy vết** | Có request, response, ID và kết quả thực nghiệm; ghi NOT RUN trung thực. |

## 16. Ghi nhớ

- **Bitbucket Cloud REST API v2** có các nhóm endpoint riêng cho **PR comments, tasks, approve/unapprove, request changes và commit statuses**.
- Tạo comment/task bằng `POST` có thể gây **trùng lặp** khi webhook retry; dùng marker, fingerprint, kiểm tra dữ liệu trước khi ghi và lưu ID.
- Task `RESOLVED` không phải trạng thái comment resolved; không đánh dấu task đã xong khi chưa có bằng chứng sửa lỗi.
- `POST /approve` và `POST /request-changes` ghi quyết định của **tài khoản đang xác thực**, không phải quyền phê duyệt thay người khác.
- **Build status gắn với commit SHA**; `refname` nên là source branch khi liên kết với PR. Không lấy kết quả job A viết vào SHA B.
- `POST` cùng status key có thể ghi đè status cũ trên commit; giới hạn quyền cập nhật theo **creator/admin**, cùng với job ID và attempt ID.
- Code Insights report, commit build status, PR tasks, approvals và merge checks **khác nhau**; một lớp xanh không thay thế toàn bộ quy trình review.
- Dùng **least privilege, secret store, audit, idempotency, retry/backoff và branch restrictions** để tự động hóa mà không làm suy yếu an toàn phát hành.

## Tài liệu tham khảo chính thức

- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests (comments, tasks, approve)](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Atlassian Developer — Bitbucket Cloud REST API: Authentication, scopes](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Atlassian Developer — Bitbucket Cloud REST API: Introduction, filtering, pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [Atlassian Developer — Updating commit status permissions](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/)
- [Atlassian Support — Mention a user in PR comment via API](https://support.atlassian.com/bitbucket-cloud/kb/how-to-tag-a-user-in-a-comment-using-pull-request-api-in-bitbucket-cloud/)
- [Atlassian Support — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Support — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian Support — Event payloads for webhooks](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Atlassian Developer — Code Insights Reports API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
