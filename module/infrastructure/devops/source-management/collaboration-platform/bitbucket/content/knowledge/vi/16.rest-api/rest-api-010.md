# Thiết kế tự động hóa có kiểm tra trạng thái trước khi thay đổi

Một bot Bitbucket có thể nhận webhook, đọc pull request (PR), sau đó **merge**, **đổi metadata**, **xóa branch** hoặc **dừng pipeline**. Những thao tác này rất tiện lợi, nhưng dễ gây sai sót nếu bot chỉ nhận thông báo rồi gửi ngay lệnh `POST`/`PUT`/`DELETE`: PR có thể đã bị decline, người khác vừa push commit mới, review đã bị rút, nhánh đích được cập nhật, một tác vụ CI chưa xong hoặc sự kiện webhook bị gửi hai lần. Giải pháp là thiết kế **tự động hóa kiểm tra trạng thái trước khi thay đổi** (*read–check–write–verify*), kết hợp kiểm tra phía server, xử lý cạnh tranh đồng thời và nhật ký kiểm toán.

Bài học thuộc chương **REST API** của mô-đun **COLLABORATION_BITBUCKET**. Người học vận dụng Bitbucket trong cộng tác qua workspace, Git repository, phân quyền, nhánh, PR/code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật trước khi phát hành thay đổi mã theo nhóm.

> **Quy tắc quan trọng:** Một lệnh `GET` trả về “PR có thể merge” chỉ phản ánh **trạng thái ở thời điểm đọc**. Trước khi ghi, bot phải kiểm tra đúng repository/PR/commit và điều kiện nghiệp vụ; khi gửi lệnh ghi, **Bitbucket vẫn là bên quyết định cuối cùng** theo quyền, Git conflicts và merge checks đang áp dụng. **Không coi preflight GET là khóa giao dịch, không tự retry bừa bãi một POST có tác dụng phụ.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt các hành động REST API **chỉ đọc** với hành động **thay đổi trạng thái** trên Bitbucket.
2. Thiết kế luồng **nhận sự kiện → GET trạng thái mới nhất → đánh giá policy → dry-run → ghi có điều kiện → kiểm chứng**.
3. Kiểm tra **PR state, draft, queued, source/destination branch, commit SHA, review, build và mergeability** trước khi merge.
4. Gọi **Bitbucket Cloud REST API v2** để đọc PR, branch refs và endpoint **`mergeability/checks`**.
5. Hiểu giới hạn **TOCTOU (time-of-check to time-of-use)**, optimistic concurrency và các cơ chế bảo vệ phía server.
6. Chọn cách **idempotent/reconcile** khi webhook gửi trùng, API timeout hoặc merge được xếp hàng.
7. Phân biệt **Cloud 200/202/409** và quá trình merge queue; kiểm tra trạng thái cuối qua task/status endpoint.
8. Thiết kế kiểm tra riêng cho **PR metadata, branch deletion, Pipeline stop, quyền merge và branch restrictions**.
9. Phân biệt **Bitbucket Data Center REST API** với Cloud, đặc biệt `version` và endpoint kiểm tra khả năng merge.
10. Lập checklist an toàn, triển khai thử trên sandbox và theo dõi audit/rollback.

## 2. Mẫu kiến trúc: read – check – write – verify

### 2.1. Vì sao không nên nhận event rồi lập tức thay đổi?

Ví dụ một hệ thống nhận webhook `pullrequest:approved` và được lập trình “hễ có approval thì merge PR”. Giữa thời điểm event được tạo và lúc bot xử lý:

- Có thể xuất hiện commit mới trên **source branch**.
- Một reviewer khác đã chọn **Request changes** hoặc rút approval.
- Pipeline security scan đã chuyển từ **SUCCESSFUL** sang **FAILED**.
- PR có thể đã **Merged**, **Declined** hoặc được đưa về **Draft**.
- **Destination branch** đã thay đổi, làm phát sinh conflict/merge checks mới.
- Tài khoản bot không còn có quyền merge.

Vì vậy **webhook chỉ là tín hiệu để kiểm tra lại**, không phải mệnh lệnh thay đổi hệ thống.

### 2.2. Sơ đồ luồng an toàn

~~~mermaid
flowchart TD
    A["Webhook / lịch chạy / yêu cầu người dùng"] --> B["Xác thực event, lọc repository"]
    B --> C["Ghi job bền vững và chống trùng"]
    C --> D["GET trạng thái mới nhất từ Bitbucket"]
    D --> E{"Đúng đối tượng, SHA và policy?"}
    E -->|"Không"| F["SKIPPED / BLOCKED + lý do"]
    E -->|"Chưa rõ"| G["RETRY_READ có giới hạn hoặc chuyển người duyệt"]
    E -->|"Có"| H["Dry-run / approval cho hành động nguy hiểm"]
    H --> I{"Được cho phép ghi?"}
    I -->|"Không"| F
    I -->|"Có"| J["Ghi API theo quyền tối thiểu"]
    J --> K["Đọc lại trạng thái / task status"]
    K --> L{"Hiệu ứng thật đã đạt?"}
    L -->|"Có"| M["COMPLETED + audit"]
    L -->|"Chưa"| N["PENDING / RECONCILE / ERROR"]
    N --> D
~~~

**Sáu nguyên tắc thiết kế:**

1. **Đọc chính nguồn sự thật:** trạng thái PR lấy từ Bitbucket hiện tại, không chỉ từ webhook payload hoặc cache.
2. **So sánh kỳ vọng trước khi ghi:** xác nhận đúng repo, PR ID, target branch và commit SHA đã được phê duyệt.
3. **Phân biệt “đủ điều kiện theo policy nhóm” với “Bitbucket sẽ chấp nhận lệnh”:** bot có thể khắt khe hơn merge checks của server, nhưng **không được yếu hơn chính sách**.
4. **Giới hạn quyền ghi:** token của bot chỉ có scopes/branch permissions cần dùng.
5. **Chống trùng và xung đột:** job phải có identity, idempotency và chính sách xử lý cạnh tranh.
6. **Kiểm chứng hậu điều kiện:** HTTP 200/202 không luôn đồng nghĩa kết quả nghiệp vụ cuối đã đạt; phải đọc lại.

## 3. Phân loại hành động và mức độ rủi ro

| Nhóm API | Ví dụ Cloud | Tác động | Thiết kế khuyến nghị |
| --- | --- | --- | --- |
| **Chỉ đọc** | `GET /pullrequests/{id}` | Không đổi PR | Có retry có giới hạn, cache ngắn khi phù hợp |
| **Chỉ đọc** | `GET /refs/branches/{name}` | Đọc branch head SHA | Kiểm tra lại ngay trước hành động quan trọng |
| **Chỉ đọc** | `GET /pullrequests/{id}/mergeability/checks` | Đọc kết quả kiểm tra khả năng merge | Xử lý `status/required/blocking` và lỗi API rõ ràng |
| **Tạo đối tượng** | `POST /pullrequests`, `POST /refs/branches` | Tạo PR/branch mới | Tra cứu trùng theo business key; xử lý kết quả không chắc |
| **Cập nhật** | `PUT /pullrequests/{id}` | Đổi title, description, reviewer... | Read-before-write, tránh ghi đè người khác, hậu kiểm |
| **Hành động review** | `POST /approve`, `DELETE /approve` | Đổi trạng thái review của caller | Xác minh đúng tài khoản/commit và ý định |
| **Hợp nhất** | `POST /pullrequests/{id}/merge` | Thay đổi nhánh đích, có thể đóng source | Phê duyệt, SHA pin, merge checks và task-status |
| **Đóng đề xuất** | `POST /decline` | Kết thúc PR không merge | Cần quyết định rõ; không dùng thay Request changes |
| **Xóa** | `DELETE /refs/branches/{name}` | Xóa remote branch | Allowlist branch, xác minh đã merge/không còn dùng, xác nhận riêng |
| **Dừng chạy** | `POST /pipelines/{uuid}/stopPipeline` | Yêu cầu dừng Pipeline | Kiểm tra trạng thái hiện tại và quyền, không coi 204 là stop tức thì |
| **Đổi policy** | `PUT/DELETE /branch-restrictions/{id}` | Ảnh hưởng bảo vệ nhánh | Quy trình admin, so sánh before/after và phê duyệt thay đổi |

Các đường dẫn trong bảng là **hậu tố minh họa**, không phải URL đầy đủ; mỗi endpoint có phương thức, path, scope và schema khác nhau. **Không dùng phương thức `PUT` theo thói quen** cho một API mà tài liệu chỉ hỗ trợ `POST`.

## 4. REST API Cloud, Data Center và vấn đề xác thực

### 4.1. Hai nền tảng có URL và schema khác nhau

| Nội dung | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| API base URL | `https://api.bitbucket.org/2.0` | `https://<instance>/rest/api/latest` hoặc version cụ thể |
| Định danh kho | `{workspace}/{repo_slug}` | `{projectKey}/repos/{repositorySlug}` |
| Đọc PR | `GET /repositories/{w}/{r}/pullrequests/{id}` | `GET /projects/{p}/repos/{r}/pull-requests/{id}` |
| Kiểm tra có thể merge | `GET .../pullrequests/{id}/mergeability/checks` | `GET .../pull-requests/{id}/merge` |
| Ghi merge | `POST .../pullrequests/{id}/merge` | `POST .../pull-requests/{id}/merge` |
| Kiểm tra tranh chấp | SHA và policy; không giả định API Cloud có tham số `version` như Data Center | PR có trường `version`; API update/merge có tham số version theo endpoint |
| Trạng thái merge bất đồng bộ | Cloud `202` + `Location` / task-status; merge queue nếu bật | Tùy phiên bản/API Data Center, không dùng task-status Cloud |
| Kiểu xác thực | OAuth 2.0, repository/workspace tokens, API tokens tùy loại | Personal access token hoặc cơ chế instance hỗ trợ |

**Không được** dùng endpoint `/2.0/repositories/...` trên Data Center hoặc `/rest/api/latest/projects/...` trên Cloud. Cùng từ “pull request”, trường JSON và quyền có thể khác.

### 4.2. Token và scopes

Với các ví dụ Cloud dùng **OAuth access token** hoặc access token hỗ trợ Bearer header:

~~~bash
# Ví dụ chỉ đọc; token phải được cấp từ secret manager
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42"
~~~

**Không nhầm các loại token:** API token gắn với Atlassian account có thể sử dụng cách xác thực khác repository/workspace access token. Atlassian cũng yêu cầu OAuth 2.0 REST requests sử dụng domain `api.bitbucket.org` với Bearer access token kể từ **04/05/2026**. Hãy chọn đúng phương thức theo loại token hiện hữu và tài liệu xác thực chính thức.

Theo REST API Cloud:

- **GET PR** và **GET mergeability/checks** cần quyền đọc PR, ví dụ OAuth/Connect scope `pullrequest`; Forge/scoped token cần `read:pullrequest:bitbucket`.
- **POST merge** cần quyền ghi PR, ví dụ `pullrequest:write` (OAuth/Connect) hoặc các scopes đọc/ghi PR do API chỉ ra.
- **GET branch** yêu cầu quyền đọc repository.
- **Thay branch restrictions** yêu cầu quyền quản trị repository; không cấp cho bot merge thông thường.
- **Đăng build status** và **gọi Pipelines** có scopes riêng.

**Scopes của token không thay thế repository permissions và branch restrictions.** Một token có scope ghi PR nhưng tài khoản/ứng dụng không được merge vào `main` vẫn không có quyền tự ý vượt qua.

### 4.3. Bảo vệ credential và thông tin trả về

- Truyền token bằng **Authorization header** qua HTTPS, không đặt token trong query string.
- Dùng token **riêng cho bot**, scope tối thiểu và thời hạn hợp lý.
- Không in token vào CI log hoặc ghi nguyên response header nhạy cảm vào kho mã.
- Cấu hình allowlist repository/destination branch ở **phía bot**.
- Cần tách quyền **read-only preflight** khỏi quyền mutation khi mô hình an toàn cho phép.
- Tự động hóa có quyền thay policy/merge cần audit và quy trình phê duyệt thay đổi.

## 5. Mẫu đọc trạng thái PR trước khi thay đổi

### 5.1. Lấy PR và kiểm tra trường cốt lõi

API Cloud:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
~~~

Ví dụ:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  -H "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42"
~~~

Đối tượng PR có thể bao gồm những trường:

~~~json
{
  "id": 42,
  "title": "PAY-247: validate coupon expiry",
  "state": "OPEN",
  "draft": false,
  "queued": false,
  "source": {
    "repository": {"full_name": "shop-team/checkout-api"},
    "branch": {"name": "feature/PAY-247-discount"},
    "commit": {"hash": "1111111111111111111111111111111111111111"}
  },
  "destination": {
    "repository": {"full_name": "shop-team/checkout-api"},
    "branch": {"name": "main"},
    "commit": {"hash": "2222222222222222222222222222222222222222"}
  },
  "reviewers": [],
  "participants": []
}
~~~

Đây là **JSON rút gọn do bài học tự tạo**, không đại diện toàn bộ response. Các hash là chuỗi giả lập 40 ký tự **không phải SHA của commit thật**.

**Preconditions cho PR 42:**

1. PR thuộc **đúng repository**, ID và mục đích được cấp phép.
2. `state === "OPEN"`; `MERGED` và `DECLINED` là trạng thái kết thúc, không được merge lại.
3. `draft === false`; Draft không phải một PR sẵn sàng merge.
4. `queued` chưa cho biết có đang có thao tác merge đang chờ hay không; nếu `true`, xử lý theo luồng queue, không tạo job merge mới.
5. `source.branch.name` và `destination.branch.name` đúng chính sách.
6. **Source commit SHA** trùng giá trị mà người duyệt/CI đã kiểm tra. Nếu SHA đổi, yêu cầu **review lại**, không dùng approvals/build của commit cũ.
7. **Destination commit SHA** được đọc lại vì `main` có thể thay đổi, ảnh hưởng conflicts và kết quả merge.

### 5.2. Pin cả repository ID thay vì chỉ PR ID

PR `#42` ở repository `A` không phải PR `#42` ở repository `B`. Khóa định danh nên gồm:

~~~text
workspace ID / repository UUID / PR ID
source repo ID + source branch + source SHA
destination repo ID + destination branch + destination SHA
business request ID / approval record
~~~

Đặc biệt với fork workflow, **source repository có thể khác destination repository**. Không ép hai trường repo phải giống nhau nếu nhóm cho phép PR từ fork; thay vào đó so khớp với allowlist repo/fork đã phê duyệt.

## 6. Đọc branch head để ngăn sử dụng snapshot cũ

Cloud:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches/{name}
~~~

Ví dụ đọc `main`:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/refs/branches/main"
~~~

Với nhánh có dấu `/`, như `feature/PAY-247-discount`, URL phải được **percent-encode đúng** khi điền vào path. Trong ứng dụng Node.js, dùng `encodeURIComponent(branchName)` thay vì nối raw user input vào URL.

Trường cần đọc:

~~~json
{
  "name": "main",
  "type": "branch",
  "target": {
    "hash": "2222222222222222222222222222222222222222"
  }
}
~~~

**Hai cách kiểm tra đồng thời:**

- PR `source.commit.hash` và `destination.commit.hash` mô tả snapshot gắn với PR.
- Branch refs `target.hash` mô tả **head hiện tại** của branch tương ứng tại lúc gọi GET.

Nếu head hiện tại khác giá trị đã được phê duyệt, bot nên **dừng, đọc lại PR và đánh giá lại policy**, không chỉ thay `EXPECTED_SHA` trong cấu hình để cho qua. Một SHA mới có thể chứa code chưa review hoặc phá tương thích với nhánh đích.

## 7. Đọc mergeability checks trực tiếp trên Bitbucket Cloud

### 7.1. Endpoint preflight quan trọng

Atlassian Cloud REST API hiện có endpoint:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/mergeability/checks
~~~

Ví dụ:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  -H "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42/mergeability/checks"
~~~

Endpoint mô phỏng các kiểm tra Bitbucket thực hiện khi merge, **không thực hiện merge**. Theo tài liệu chính thức, nó có thể trả:

| Loại check | Mục đích |
| --- | --- |
| `pullrequest_state_check` | PR đang Open/Ready và đủ điều kiện vòng đời? |
| `current_user_permission_check` | **Tài khoản đang gọi API** có quyền merge vào destination? |
| `git_mergeability_check` | Có thể hợp nhất về Git, có conflict? |
| `standard_merge_check` | Các branch restriction/merge checks tích hợp đang cấu hình |
| `custom_pre_merge_check` | Kết quả Forge custom pre-merge check đang kích hoạt |
| `custom_on_merge_check` | Check custom chạy tại thời điểm merge, nếu có |
| `merge_queue_check` | Trạng thái queue của destination khi merge queue được bật |

**Các check không được cấu hình có thể hoàn toàn không xuất hiện** trong response; không được xem “không có dòng security check” là “security check đã pass”.

### 7.2. Cách đọc `status`, `required` và `blocking`

Response là một tập hợp `values[]`, mỗi phần tử có `type` và những trường theo schema. Tài liệu nêu `blocking` cho biết check có ngăn merge ở thời điểm hiện tại hay không; `required` mô tả tính bắt buộc theo ngữ cảnh. Cần đánh giá **cả `type`, `status`, `required`, `blocking`** và schema thực tế.

Ví dụ **giản lược, chỉ để diễn giải**:

~~~json
{
  "values": [
    {
      "type": "pullrequest_state_check",
      "status": "PASSED",
      "required": true,
      "blocking": false
    },
    {
      "type": "current_user_permission_check",
      "status": "PASSED",
      "required": true,
      "blocking": false
    },
    {
      "type": "standard_merge_check",
      "status": "FAILED",
      "required": true,
      "blocking": true
    }
  ]
}
~~~

**Không hardcode rằng mọi response đều chỉ có ba mục này** hay áp đặt hình dạng minh họa lên schema mới. Ngoài `FAILED`, check có thể ở trạng thái chưa biết/chưa tính xong. Nếu bot không hiểu trạng thái, hãy **fail closed** khi hành động có rủi ro cao.

### 7.3. Đừng coi response là phép bảo đảm nguyên tử

Atlassian nêu rõ:

- Endpoint `mergeability/checks` **không phải toàn bộ** điều kiện có thể xảy ra trong lệnh merge, ví dụ một số ràng buộc chỉ đánh giá được lúc merge thật.
- Nếu **custom merge checks** đang cấu hình nhưng kết quả chưa lấy được, API có thể trả **500**.
- Một PR đã **queued** có thể chỉ trả check trạng thái PR và queue, không tính lại mọi check khác.
- Với queue, việc thiếu `merge_queue_check` khi queue không cấu hình là bình thường.
- Một check **failed** không nhất thiết **blocking** khi thuộc loại **recommended**.

Vì vậy: **GET 200 không đồng nghĩa PR đủ điều kiện merge**. Bot phải đánh giá từng check và chính sách tổ chức, rồi vẫn để **POST merge** thực thi bảo vệ ở phía server.

### 7.4. Bổ sung những gì ngoài mergeability?

Trước hành động merge nhạy cảm, có thể đọc thêm:

~~~text
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/statuses
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/activity
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/commits
GET /repositories/{workspace}/{repo_slug}/branch-restrictions
~~~

- `statuses` trả commit/build statuses liên quan đến PR. Kiểm tra status của **commit cuối**, không dùng build cũ.
- `activity` chứa bình luận, approvals và change requests để giải thích quyết định.
- `commits` cho biết lịch sử PR; một nhánh bị xóa có thể ảnh hưởng danh sách commits.
- `branch-restrictions` giúp audit cấu hình branch, nhưng bot không nên tự thay policy nếu chỉ được phép merge.

**Không dùng số `reviewers.length` làm số approvals**, cũng không dùng `task_count` như số task chưa xử lý: phải đọc trạng thái review/task thực tế hoặc mergeability check tương ứng.

## 8. Merge checks là chính sách, không phải tín hiệu tuyệt đối ở mọi gói

Trên Bitbucket Cloud:

- Free/Standard có thể **đưa ra cảnh báo** về approvals, unresolved tasks và build status.
- Premium có **Prevent a merge with unresolved merge checks** để bắt buộc chặn khi rule chưa đạt, nếu được bật.
- Premium **không tự enforce** chỉ vì workspace đã nâng cấp.
- Custom Forge checks có thể được đánh dấu `required` trên Premium.
- Branch restrictions giới hạn **quyền push/merge** và cần được thiết lập riêng.

| Trường hợp | UI/REST biểu hiện | Hành vi bot đúng |
| --- | --- | --- |
| PR Open, Ready nhưng thiếu 2 approvals | Standard check có thể chỉ warning | **Không merge** nếu policy nhóm yêu cầu 2 approvals, dù server không enforce |
| Premium, required successful build fail | Check chặn theo cấu hình | **Không merge**, điều tra CI |
| PR Draft | Chưa sẵn sàng merge | Không chuyển Ready một cách tự động để vượt bước review |
| PR có Changes requested | Có reviewer phản đối | Yêu cầu xử lý, không dựa vào số approvals tổng |
| Source SHA đổi | Code khác bản đã duyệt | Dừng và review/test lại |
| Destination `main` đổi | Base mới có thể sinh conflict | Đánh giá lại Git mergeability và CI policy |
| Không có Forge security check dù policy yêu cầu | Check có thể chưa cấu hình | Báo **POLICY_MISSING**, không xem là PASSED |
| Bot không có merge permission | `current_user_permission_check` không đạt | Báo thiếu quyền, không nâng quyền tự động |

**Quy tắc vận hành:** chính sách tổ chức có thể khắt khe hơn merge checks tích hợp; nếu sản phẩm/gói chỉ cảnh báo, **bot phải tự từ chối hành động**, đồng thời quản trị viên cần bảo vệ branch và quyền bot để tránh đường bypass.

## 9. Ví dụ preflight **chỉ đọc** bằng Node.js

Ví dụ sau là **tài liệu minh họa**, chạy với Node.js phiên bản có `fetch` (Node.js 18+). Nó chỉ thực hiện **GET**, không merge, không đổi PR, không có nhánh ghi ẩn. Các mục tiêu được chỉ định qua biến môi trường thay vì copy từ webhook chưa tin cậy.

### 9.1. Điều kiện chạy

~~~text
BB_TOKEN                 = Bearer token chỉ đọc PR/repository
BB_WORKSPACE             = shop-team
BB_REPO                  = checkout-api
BB_PR_ID                 = 42
EXPECTED_SOURCE_BRANCH   = feature/PAY-247-discount
EXPECTED_SOURCE_SHA      = 40-char SHA đã được review
EXPECTED_DEST_BRANCH     = main
EXPECTED_DEST_SHA        = SHA nhánh đích đã được phê duyệt tại thời điểm lập kế hoạch
~~~

Các biến có chữ `EXPECTED` phải lấy từ record phê duyệt/decision riêng; **không tự đặt bằng SHA vừa nhận từ webhook rồi coi như đã duyệt**. Trong thực tế nên bổ sung repository UUID và source repository ID khi dùng fork.

### 9.2. Mã `preflight.mjs`

~~~javascript
// Node.js 18+. CHỈ GET; không có API ghi.
const requiredEnv = [
  "BB_TOKEN", "BB_WORKSPACE", "BB_REPO", "BB_PR_ID",
  "EXPECTED_SOURCE_BRANCH", "EXPECTED_SOURCE_SHA",
  "EXPECTED_DEST_BRANCH", "EXPECTED_DEST_SHA"
];
for (const name of requiredEnv) {
  if (!process.env[name]) throw new Error("Missing variable: " + name);
}

const token = process.env.BB_TOKEN;
const workspace = encodeURIComponent(process.env.BB_WORKSPACE);
const repo = encodeURIComponent(process.env.BB_REPO);
const id = Number(process.env.BB_PR_ID);
if (!Number.isInteger(id) || id < 1) throw new Error("Invalid PR id");

const origin = "https://api.bitbucket.org";
const base = "/2.0/repositories/" + workspace + "/" + repo;
const prPath = base + "/pullrequests/" + id;

async function getJson(path) {
  // Chỉ cho phép yêu cầu đến đúng Bitbucket Cloud API origin.
  const url = new URL(path, origin);
  if (url.origin !== origin || !url.pathname.startsWith("/2.0/")) {
    throw new Error("Unexpected API URL");
  }
  const resp = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    redirect: "error",
    signal: AbortSignal.timeout(10000)
  });
  if (!resp.ok) {
    throw new Error("GET failed: HTTP " + resp.status);
  }
  return resp.json();
}

function requireMatch(actual, expected, label) {
  if (actual !== expected) {
    throw new Error("Preflight mismatch: " + label);
  }
}

async function main() {
  const pr = await getJson(prPath);
  requireMatch(pr.id, id, "PR id");
  requireMatch(pr.state, "OPEN", "PR state");
  requireMatch(pr.draft, false, "PR draft flag");
  if (pr.queued === true) throw new Error("PR already queued");
  requireMatch(
    pr.source?.branch?.name,
    process.env.EXPECTED_SOURCE_BRANCH,
    "source branch"
  );
  requireMatch(
    pr.destination?.branch?.name,
    process.env.EXPECTED_DEST_BRANCH,
    "destination branch"
  );
  requireMatch(
    pr.source?.commit?.hash,
    process.env.EXPECTED_SOURCE_SHA,
    "source SHA"
  );
  requireMatch(
    pr.destination?.commit?.hash,
    process.env.EXPECTED_DEST_SHA,
    "PR destination SHA"
  );

  // Kiểm tra ref HEAD hiện tại của destination.
  const branchPath = base + "/refs/branches/" +
    encodeURIComponent(process.env.EXPECTED_DEST_BRANCH);
  const branch = await getJson(branchPath);
  requireMatch(
    branch.target?.hash,
    process.env.EXPECTED_DEST_SHA,
    "current destination HEAD"
  );

  // Kiểm tra trạng thái mergeability hiện hành của Bitbucket.
  const checks = await getJson(prPath + "/mergeability/checks");
  if (!Array.isArray(checks.values) || checks.values.length === 0) {
    throw new Error("Mergeability response missing checks");
  }
  const essential = new Set([
    "pullrequest_state_check",
    "current_user_permission_check",
    "git_mergeability_check"
  ]);
  const presentTypes = new Set(checks.values.map((c) => c.type));
  for (const type of essential) {
    if (!presentTypes.has(type)) {
      throw new Error("Expected mergeability check missing: " + type);
    }
  }

  // Policy minh họa KHẮT KHE: không chấp nhận check chưa PASSED,
  // kể cả warning advisory. Cần thêm kiểm tra policy riêng của tổ chức.
  const notPassed = checks.values.filter((c) => c.status !== "PASSED");
  if (notPassed.length > 0) {
    console.log("Checks requiring attention:", notPassed.map((c) => ({
      type: c.type,
      status: c.status,
      required: c.required,
      blocking: c.blocking
    })));
    throw new Error("Preflight not approved by conservative policy");
  }

  console.log(JSON.stringify({
    decision: "READ_ONLY_PREFLIGHT_PASSED",
    pr: id,
    sourceSha: pr.source?.commit?.hash,
    destinationSha: branch.target?.hash,
    checks: checks.values.length,
    warning: "No mutation performed; conditions can change"
  }, null, 2));
}

main().catch((err) => {
  console.error("PRECHECK_BLOCKED:", err.message);
  process.exitCode = 2;
});
~~~

**Cách hiểu code:**

- Code không gửi `POST`/`PUT`/`DELETE`, nên an toàn hơn để chạy thử trong môi trường có token chỉ đọc.
- Code cố tình yêu cầu một số **check cốt lõi phải có**, rồi đòi mọi check trả `PASSED`. Đây là **policy minh họa khắt khe hơn server**, không phải một contract “mọi repository luôn có đúng tập checks đó”.
- Với **merge queue/đã queued**, một số checks không được đánh giá; code cố ý dừng và chuyển sang luồng queue riêng.
- Một số điều kiện không nằm trong mergeability; production cần đọc thêm policy, approvals, status CI cụ thể và đối chiếu **target repo UUID**, nhất là khi có fork.
- `redirect: "error"` ngăn token vô tình được gửi đến một origin khác do redirect trong quá trình GET.
- Nếu endpoint không khả dụng trong instance/đặc điểm tài khoản hiện hữu, **không suy diễn là check đã pass**; tìm hướng đọc tương ứng trong tài liệu sản phẩm.

### 9.3. Chạy trong môi trường thực hành

Chạy bằng các biến môi trường đã được tổ chức cấp phù hợp. Ví dụ trên Bash:

~~~bash
export BB_WORKSPACE="shop-team"
export BB_REPO="checkout-api"
export BB_PR_ID="42"
export EXPECTED_SOURCE_BRANCH="feature/PAY-247-discount"
export EXPECTED_DEST_BRANCH="main"

# Nhập đúng SHA 40 ký tự từ record phê duyệt; không chép ví dụ giả.
export EXPECTED_SOURCE_SHA="<approved-source-sha>"
export EXPECTED_DEST_SHA="<approved-destination-sha>"

# BB_TOKEN phải được inject bởi secret manager, không gõ token thật vào tài liệu.
node preflight.mjs
~~~

**Không dùng các giá trị `<...>` nguyên văn như dữ liệu thật.** Nếu thiếu biến hoặc SHA không khớp, script dừng với mã thoát khác 0 mà không làm thay đổi Bitbucket. Một job CI nên lưu lý do fail dưới dạng log đã loại bỏ token.

## 10. Khi nào mới được gọi POST merge?

### 10.1. Điều kiện phê duyệt bên ngoài script

Không thêm dòng `fetch(..., {method:"POST"})` ngay cuối `preflight.mjs`. Nên có một **job/phase riêng** với:

1. **Change request ID** và quyết định chấp thuận hành động merge (ai, PR nào, SHA nào).
2. Danh sách **approved repository/destination branches** cố định.
3. Token ghi được cấp quyền tối thiểu và chỉ có sẵn trong job ghi.
4. **Recheck ngay trước POST**, không tái sử dụng kết quả preflight lưu nhiều phút trước.
5. Quy trình chống **hai worker merge cùng một PR**.
6. Hậu kiểm nếu nhận `200`, `202`, `409`, timeout hoặc lỗi mạng.

### 10.2. Endpoint và payload Cloud

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/merge
~~~

Payload minh họa cho **chiến lược merge_commit**:

~~~json
{
  "type": "pullrequest",
  "merge_strategy": "merge_commit",
  "close_source_branch": false,
  "message": "Merge PAY-247 after approved checks"
}
~~~

**Chỉ gọi trong repository thử hoặc hành động đã phê duyệt.** API cho phép chọn merge strategy theo cấu hình repository; có thể có `squash`, `rebase_merge` hoặc các chiến lược khác tùy nhánh. Không hardcode một chiến lược mà admin đã vô hiệu hóa.

Ví dụ **curl là thao tác GHI thật** — không chạy cho PR sản xuất chỉ để xem output:

~~~bash
# CHỈ THỰC HIỆN SAU KHI PRECHECK MỚI NHẤT ĐẠT VÀ ĐƯỢC PHÉP.
curl --fail-with-body --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/merge" \
  --header "Authorization: Bearer $BB_WRITE_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "type": "pullrequest",
    "merge_strategy": "merge_commit",
    "close_source_branch": false,
    "message": "Merge after approved checks"
  }'
~~~

Thực tế production nên gửi `POST` qua một **hàm ghi được kiểm soát** có request logging, per-PR lock và xử lý các mã trả về. **Không dùng cú pháp `curl --retry` mặc định cho POST merge** vì có thể gây gọi lại khi kết quả của lần trước chưa rõ.

### 10.3. Phản hồi merge Cloud không chỉ có 200

Theo REST API Cloud:

| HTTP result | Ý nghĩa | Hành động bot |
| --- | --- | --- |
| `200 OK` | API trả PR đã xử lý merge đồng bộ | Đọc lại PR, xác nhận `state=MERGED` và merge commit |
| `202 Accepted` | Merge bất đồng bộ hoặc PR được đưa vào **merge queue** | Lấy URL từ header `Location`, **poll task-status** theo hướng dẫn |
| `400 Bad Request` | Yêu cầu/payload/strategy không hợp lệ hoặc điều kiện bị từ chối | Không retry y nguyên; kiểm tra lỗi chi tiết |
| `401/403` | Thiếu xác thực hoặc quyền | Dừng, không tự nâng quyền |
| `409 Conflict` | Trạng thái/điều kiện thay đổi hoặc có tranh chấp | **GET lại PR/checks**, không cố ép merge |
| `503` / timeout | Kết quả chưa chắc đã xảy ra hay chưa | **Đối chiếu trạng thái trước retry** |

Khi destination có **merge queue active**, Cloud trả `202` và `Location` dẫn tới task-status **kể cả khi query `async=false`**. Gửi lại `POST merge` cho PR đã nằm trong queue có thể nhận cùng đường dẫn task; tuy nhiên không nên dùng điều đó để thiết kế retry mù quáng cho mọi môi trường.

### 10.4. Poll task-status và kiểm tra trạng thái cuối

Định dạng:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/merge/task-status/{task_id}
~~~

Phản hồi có thể có:

~~~json
{
  "task_status": "PENDING",
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42/merge/task-status/example-task-id"
    }
  }
}
~~~

Hoặc khi đã xong:

~~~json
{
  "task_status": "SUCCESS",
  "merge_result": {
    "id": 42,
    "state": "MERGED"
  }
}
~~~

**Quan trọng:** `202` không có nghĩa đã merge. Một `PENDING` lâu hoặc task ID hết hạn có thể cần xử lý điều tra; theo tài liệu Cloud, **unknown/expired task IDs có thể trả PENDING**, vì vậy không đợi vô hạn. Luôn giới hạn số lần poll, thời gian chờ của job và đọc lại `GET PR`; nếu còn mơ hồ, chuyển **RECONCILE/NEEDS_ATTENTION**, không báo thành công giả.

## 11. Vấn đề cạnh tranh đồng thời (TOCTOU) và cách giảm rủi ro

### 11.1. Khoảng trống giữa GET và POST

~~~mermaid
sequenceDiagram
    participant A as Bot A
    participant B as Bitbucket Cloud
    participant U as Developer B
    A->>B: GET PR (source SHA = X)
    A->>B: GET mergeability/checks (PASSED)
    U->>B: Push source SHA = Y
    A->>B: POST merge (muốn merge X)
    B-->>A: Đánh giá điều kiện và xử lý theo trạng thái hiện hành
    A->>B: GET PR để đối chiếu kết quả
~~~

Khoảng thời gian từ lần kiểm tra cuối tới lệnh ghi gọi là **TOCTOU**. Một GET không thể giữ nhánh đứng yên trong toàn bộ chu trình mạng.

### 11.2. Biện pháp giảm rủi ro

1. **Pin SHA:** record phê duyệt lưu source/destination SHA, recheck ngay trước POST.
2. **Bật server-side merge checks:** approvals, successful builds trên last commit, task, Changes requested, custom required checks.
3. **Bật reset approvals** khi source branch đổi nếu gói Cloud/nhánh cho phép và rủi ro yêu cầu.
4. **Hạn chế direct push** vào `main`, vì local merge rồi push trực tiếp có thể đi vòng luồng PR merge checks.
5. **Per-resource mutex/lease:** không để hai bot worker cùng xử lý một PR/branch trong hệ thống của bạn.
6. **Tách người phê duyệt và người thực thi** cho hành động nguy hiểm; record xác nhận phải gắn với SHA.
7. **Hậu kiểm + reconciliation:** sau POST đọc lại PR và kiểm tra merge commit/branch head thực sự.

**Không tuyên bố `GET mergeability/checks` đã khóa PR hoặc là compare-and-swap.** Nó là phép kiểm tra thông tin, không phải lệnh ghi có điều kiện nguyên tử.

### 11.3. ETag và If-Match: chỉ dùng nếu endpoint hỗ trợ

HTTP có các cơ chế điều kiện như `ETag` và `If-Match`, nhưng **không phải mọi Bitbucket Cloud POST/PUT** đều công bố hỗ trợ chúng. Không tự đặt header `If-Match` rồi khẳng định sẽ ngăn stale write nếu endpoint Cloud đó không định nghĩa semantics tương ứng.

Nếu một API cụ thể hỗ trợ **version, ETag, conditional update**, hãy dùng đúng trường/header và xử lý `409/412` theo tài liệu. Nếu **không hỗ trợ**, kết hợp:

- So sánh snapshot ngay trước ghi.
- Server permissions và enforced merge checks.
- Lock/queue phía ứng dụng.
- Xác minh kết quả/compensating action nếu cần.

Đây là giới hạn quan trọng khi thiết kế hệ thống tự động hóa, không phải lỗi do `curl` hoặc tốc độ mạng.

## 12. Idempotency: sự kiện trùng không được làm thay đổi hai lần

### 12.1. Vì sao webhook và scheduled jobs có thể chạy lặp?

- Bitbucket có thể gửi webhook lại khi delivery lỗi.
- Consumer/queue có thể chạy lại job sau crash.
- Cùng một PR có thể phát nhiều sự kiện update hợp lệ.
- Người dùng có thể bấm chạy tác vụ thủ công trong lúc bot đang xử lý.
- Lần POST trước có thể đã thành công nhưng client timeout trước khi nhận kết quả.

**Idempotent behavior** nghĩa là chạy lại cùng một **ý định nghiệp vụ** không gây thêm tác dụng phụ ngoài mong muốn.

### 12.2. Mẫu dữ liệu job

~~~json
{
  "job_key": "shop-team/checkout-api:PR-42:merge:source-sha-X",
  "action": "MERGE_PR",
  "repository": "shop-team/checkout-api",
  "pr_id": 42,
  "expected_source_sha": "1111111111111111111111111111111111111111",
  "expected_destination_sha": "2222222222222222222222222222222222222222",
  "decision_id": "approval-2026-247",
  "state": "PLANNED"
}
~~~

Đây là cấu trúc **minh họa do ứng dụng tự quản lý**, không phải một Bitbucket API schema. Trong production, unique constraint trên `job_key` hoặc một record lock giúp chống tạo hai job cùng ý định.

### 12.3. State machine cho automation

~~~text
NEW
  -> VALIDATING
  -> BLOCKED (không đạt điều kiện)
  -> READY (đúng SHA, policy và approval)
  -> SUBMITTED (đã gửi lệnh mutation)
  -> PENDING (merge/task queue chưa xong)
  -> COMPLETED (đã đọc lại, hiệu ứng đạt)
  -> RECONCILE (kết quả không chắc, đọc lại trước retry)
  -> FAILED (lỗi đã xác minh, không tự ghi tiếp)
~~~

Một job `RECONCILE` **không phải lý do gửi POST thêm**. Ví dụ API merge timeout: hãy đọc PR hiện tại trước. Nếu đã `MERGED` và commit đúng, ghi `COMPLETED`; nếu còn `OPEN` nhưng job nằm queue, poll queue; nếu có thay đổi SHA hoặc quyền, chuyển `BLOCKED`/đánh giá lại.

### 12.4. Sự kiện webhook ≠ business operation

Webhook header ID giúp tương quan request, nhưng idempotency key nên dựa trên **đối tượng và ý định**:

~~~text
repo UUID + PR id + action + expected source SHA + decision id
~~~

Không chỉ dùng `PR ID` vì một PR có thể có nhiều revision và nhiều hành động hợp lệ. Không chỉ dùng `X-Request-UUID` vì cùng event có thể được gửi lại hoặc kích hoạt từ nguồn khác; một key correlation không tự bảo vệ mọi business side effect.

## 13. Các thao tác thay đổi khác cũng cần kiểm tra trạng thái

### 13.1. Cập nhật PR metadata

**Tình huống:** bot thêm một dòng “CI report” vào phần mô tả PR. Nếu bot đọc mô tả lúc 9:00 rồi `PUT` vào 9:05, tác giả có thể đã sửa acceptance criteria trong khoảng đó. Bot có nguy cơ ghi đè những cập nhật hợp lệ.

**Cách làm:**

1. `GET PR`, đọc title/description/reviewers và `updated_on`.
2. Tính **đúng phần** cần thay đổi; đừng copy cả object nhận được làm PUT body thiếu kiểm soát.
3. Đọc lại trước khi ghi và so với snapshot ban đầu.
4. Nếu metadata thay đổi, **dừng hoặc merge nội dung theo quy tắc rõ**, không ghi đè mù.
5. Dùng API update đúng schema, quyền và khả năng concurrency mà Atlassian công bố.
6. `GET PR` hậu kiểm phần bot vừa chỉnh, giữ audit trước/sau.

**Nên ưu tiên app property/comment được thiết kế riêng** nếu mục tiêu chỉ là lưu trạng thái bot thay vì sửa mô tả PR do con người sở hữu. Nếu thêm comment, phải chống gửi comment trùng.

### 13.2. Tạo branch an toàn

**Tình huống:** bot tạo `release/2026-12` nếu chưa tồn tại.

1. `GET /refs/branches/release%2F2026-12`.
2. Nếu `200`, so sánh base SHA/ownership: branch đã tồn tại **không có nghĩa** bot phải ghi đè.
3. Nếu `404`, phân biệt “branch không tồn tại” với token thiếu quyền hoặc repository sai; kiểm tra repo bằng GET.
4. Xác nhận base branch/commit tồn tại và thuộc repo được phép.
5. `POST /refs/branches` với JSON đúng schema, xử lý conflict nếu ai đó tạo branch cùng tên trong lúc chờ.
6. `GET branch` lại và xác minh head SHA/branch name sau tạo.

**Không force update** branch chỉ vì nhận `409`/“already exists”. Đối với release branch, một lần tạo trùng có thể được xem là “đã làm” **chỉ khi** nội dung và policy thực sự tương đương.

### 13.3. Xóa branch sau khi merge

Đây là tác vụ **rủi ro cao**. Không chỉ kiểm tra “branch cũ hơn 30 ngày” rồi gửi `DELETE`:

- Branch đúng **pattern cho phép xóa**, không phải `main`, `develop`, release/hotfix đang vận hành.
- Xác minh PR liên quan đã **MERGED** và không còn PR open/khác đang dùng branch.
- So sánh branch head SHA hiện tại với SHA được phê duyệt để dọn dẹp.
- Xác minh không có deploy/runner hoặc task khác còn phụ thuộc ref.
- Nếu repository dùng fork/submodule/tag hoặc chính sách retention, kiểm tra các ràng buộc đó.
- Có **dry-run/report** cho người sở hữu trước khi xóa hàng loạt.

**Lưu ý TOCTOU:** Cloud branch DELETE không nên được giả định hỗ trợ điều kiện “chỉ xóa nếu HEAD vẫn là SHA X” trừ khi endpoint công bố cơ chế này. Nếu không có conditional delete đáng tin cậy, hạn chế quyền và cân nhắc dọn dẹp bằng quy trình người phê duyệt cho nhánh nhạy cảm.

### 13.4. Dừng Pipelines chỉ khi còn chạy

REST API Cloud:

~~~text
GET  /2.0/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}
POST /2.0/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/stopPipeline
~~~

Theo tài liệu Atlassian, POST stop trả **204 No Content** khi đã **gửi tín hiệu yêu cầu dừng**. `204` không chứng minh tất cả steps đã ngừng ngay.

**Trước stop:**

1. Đọc pipeline theo `uuid`, repository, target SHA, branch và trạng thái hiện tại.
2. Xác nhận pipeline do bot quản lý/được phép dừng; một pipeline đang deploy production không nên bị dừng từ webhook PR tùy ý.
3. Nếu đã completed/stopped, **không gửi stop thêm**; trả trạng thái “không cần hành động”.
4. Nếu còn đang chạy, gọi `stopPipeline` theo quyền, sau đó poll `GET pipeline` để kiểm chứng.
5. Nếu `400`/`409` hoặc timeout, kiểm tra lại trước khi lặp.

**Runner tự lưu trữ** có thể chậm phản ánh trạng thái khi không kết nối; cần kiểm tra job/step thực tế và runbook vận hành.

### 13.5. Đổi branch restrictions và merge policies

Một bot có quyền repository admin có thể sửa hoặc xóa branch restriction. Trước khi thực hiện:

- Đọc **toàn bộ rule** hiện có, loại rule, branch pattern, nhóm và kế thừa project/workspace.
- So sánh expected state, không ghi đè rule vừa được admin khác cập nhật.
- Yêu cầu approval ngoài luồng và thay đổi có kế hoạch rollback.
- Hậu kiểm rule đã lưu và thử PR sandbox.
- Không tự tắt **Prevent a merge with unresolved merge checks** chỉ để merge được một PR.

**Tách bot quản trị policy khỏi bot merge PR** để hạn chế tài khoản có thể vừa nới policy vừa tự merge.

## 14. Pagination, partial responses và lọc danh sách an toàn

REST API Cloud trả collections ở dạng phân trang, ví dụ:

~~~json
{
  "pagelen": 2,
  "values": [
    {"id": 41, "state": "OPEN"},
    {"id": 42, "state": "OPEN"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests?page=2"
}
~~~

**Đừng giả định trang đầu là toàn bộ kết quả.** Khi xử lý dọn branch, kiểm tra task còn mở hoặc tìm PR trùng, việc bỏ sót trang sau có thể dẫn đến xóa/merge sai.

Theo tài liệu Atlassian:

- Đi theo trường **`next` như một opaque URL**, không tự tính `page + 1` hoặc suy cấu trúc cursor.
- Dừng khi không còn `next`, hoặc khi đạt giới hạn an toàn đã xác định.
- Với URL do API trả về, **kiểm tra hostname/origin** trước khi gửi Authorization header; không chuyển token sang host lạ.
- Sử dụng filter/query được API hỗ trợ, nhưng không coi filter là một lớp kiểm soát quyền.
- Nếu dùng **partial responses/`fields`**, đừng loại bỏ những trường cần kiểm tra policy chỉ để tiết kiệm băng thông.

Ví dụ giả mã:

~~~text
url = URL danh sách ban đầu
while url exists:
  xác minh URL thuộc API Bitbucket đã tin cậy
  GET url với token phù hợp
  validate response.values và schema
  xử lý từng item theo khóa ổn định
  url = response.next (opaque)
  nếu vượt maxPages/maxItems hoặc gặp lỗi -> STOP/NEEDS_ATTENTION
~~~

**Một danh sách đang thay đổi trong lúc phân trang** có thể trả item lặp/bỏ sót nếu thứ tự không ổn định. Dùng key duy nhất, checkpoint/reconciliation hoặc snapshot phù hợp; không lấy một lần scan làm bằng chứng trạng thái không đổi mãi.

## 15. Rate limits, timeout và retry

Bitbucket Cloud có **API request limits** khác nhau theo loại tài nguyên, xác thực và điều kiện scaled rate limits; con số có thể thay đổi. Khi bị giới hạn có thể nhận `429 Too Many Requests`.

| Tình huống | Nguyên tắc xử lý |
| --- | --- |
| GET 429 | Backoff có giới hạn và jitter; tôn trọng header rate-limit/Retry-After nếu có |
| GET 503/timeout | Retry số lần hữu hạn khi phù hợp, theo dõi tổng thời gian |
| POST/PUT/DELETE 409 | **Không retry ngay**, đọc lại đối tượng và xác định xung đột |
| POST merge timeout | **Không biết chắc đã ghi hay chưa**; GET PR/task status trước |
| POST tạo branch timeout | GET branch theo tên, so SHA/metadata rồi mới quyết định |
| API 401/403 | Dừng và thông báo owner, không tự dùng token mạnh hơn |
| API 404 | Phân biệt đối tượng không có với quyền hạn chế hoặc đường dẫn sai |
| API 500 khi đọc mergeability | Có thể do custom check/merge queue không truy xuất được; **không coi là PASSED** |

**Exponential backoff + jitter** giúp tránh nhiều bot gọi dồn. Nhưng đối với **mutation không idempotent**, backoff không giải quyết được vấn đề **không biết lần ghi đầu đã thành công hay chưa**. Quy trình đúng là **reconciliation theo business state trước retry**.

### Đừng chọn retry vô hạn

Một automation cần có:

- Số lần retry tối đa và deadline rõ.
- Distinction giữa **transient error** và **permanent/policy error**.
- Dead-letter queue hoặc trạng thái **NEEDS_ATTENTION** để người vận hành xem.
- Log correlation `job_id`, `PR id`, `source SHA`, `HTTP status` và request ID (nếu có).
- Không spam bình luận PR hoặc tạo trùng Jira tickets sau mỗi lần retry.

## 16. HTTP status và quyết định hậu kiểm

| HTTP status | Có thể là gì trong Bitbucket Cloud | Nên làm |
| --- | --- | --- |
| `200 OK` | GET thành công, update thành công hoặc merge đồng bộ | Kiểm tra body; nếu mutation thì GET xác minh hậu điều kiện |
| `201 Created` | Tạo đối tượng mới | Ghi ID/location, GET lại theo ID |
| `202 Accepted` | Hành động được nhận nhưng **chưa hoàn tất** | Đọc `Location`/task status, giới hạn poll |
| `204 No Content` | Hành động được chấp nhận mà không có body | GET lại đối tượng, không parse body JSON rỗng |
| `400 Bad Request` | Input sai, rule/method/payload không hợp lệ | Sửa request, không retry y nguyên |
| `401 Unauthorized` | Token thiếu/hết hạn/sai cách auth | Dừng, xử lý credential |
| `403 Forbidden` | Không có quyền tương ứng | Báo owner; không bypass |
| `404 Not Found` | ID/path sai, đối tượng không có hoặc bị che bởi quyền | Kiểm tra mục tiêu an toàn |
| `409 Conflict` | State đã đổi hoặc tranh chấp | Re-read, quyết định lại |
| `412 Precondition Failed` | Nếu endpoint có conditional request và điều kiện thất bại | Re-read, không tự bỏ precondition |
| `429 Too Many Requests` | Vượt giới hạn | Retry GET có backoff; mutation cần xét idempotency |
| `5xx` | Lỗi Bitbucket/proxy/tích hợp | Dừng hoặc reconcile, không coi thất bại chắc chắn của mutation |

Một API có thể có **mã trả về riêng** không nằm trong bảng; luôn xem tài liệu của endpoint và body lỗi thực tế. **Không nuốt exception để bot cứ chạy sang bước ghi kế tiếp**.

## 17. Bitbucket Data Center: dùng version và kiểm tra merge theo instance

Bitbucket Data Center REST API là giao diện của **instance do tổ chức tự quản lý**. Endpoint phổ biến:

~~~text
GET  https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}
GET  https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}/merge
POST https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}/merge
~~~

### 17.1. GET khả năng merge trên Data Center

Theo tài liệu Atlassian, `GET .../pull-requests/{id}/merge` **thử xem PR có thể merge không**, phát hiện **Git conflicts** hoặc **merge checks veto**.

Response có thể chứa:

~~~json
{
  "outcome": "CLEAN",
  "conflicted": false,
  "vetoes": []
}
~~~

Đây là kết quả **minh họa**. Không chỉ kiểm tra `outcome`; cần đánh giá `conflicted` và `vetoes[]` vì một check/plugin có thể ngăn merge dù Git diff không conflict.

### 17.2. Trường `version` hỗ trợ kiểm soát tranh chấp

Data Center PR có trường `version` và REST operations cập nhật/merge có thể chấp nhận `version` trong body hoặc query theo tài liệu từng phiên bản.

Ví dụ **lược đồ minh họa** khi POST merge trên instance thử:

~~~json
{
  "version": 7,
  "strategyId": "squash",
  "message": "Merge PAY-247 after approved checks",
  "autoMerge": false
}
~~~

**Không dùng `version=7` cố định**: phải lấy version hiện tại từ `GET PR` và đối chiếu policy trước POST. `409 Conflict` có thể báo version stale; không retry bằng cách thay version mới nhất mà bỏ qua nội dung vừa thay đổi. Cần **re-read và đánh giá lại**.

Tùy phiên bản Data Center, body merge có thể có `autoMerge` hoặc các thuộc tính khác; dùng đúng REST reference của phiên bản instance. **Cloud không dùng chính mẫu `version` này**.

### 17.3. Một số điểm khác

- Quyền Data Center như **REPO_READ** và **REPO_WRITE** khác scoped Cloud API tokens.
- Application Links, personal access tokens và audit có thể do quản trị viên Data Center cấu hình.
- Plugin merge checks/custom policies có thể bổ sung veto riêng.
- Data Center có `GET merge` để kiểm tra khả năng merge; **Cloud dùng `GET mergeability/checks`**.
- Nếu instance dùng proxy, cổng nội bộ hoặc TLS tự ký, cấu hình trust store/CA đúng thay vì tắt xác minh TLS.
- Một số REST API Data Center không hỗ trợ Forge/OAuth2 app access như Cloud; phải theo docs instance.

## 18. Tình huống thực hành: PR được duyệt nhưng source SHA đổi

**Bối cảnh:** nhóm thanh toán có PR `#42` trong repo `shop-team/checkout-api`. Quy tắc nhóm:

~~~text
Target: main (protected branch)
Minimum approvals: 2 từ reviewer hợp lệ
No changes requested: true
No unresolved tasks: true
Successful builds on last commit: >= 1
Security scan: không có finding Critical chưa duyệt ngoại lệ
Cloud plan: Premium, enforced merge checks bật
Hành động bot: chỉ merge sau approval record gắn với source SHA
~~~

### Dòng thời gian

| Lúc | Sự kiện | Trạng thái |
| --- | --- | --- |
| 09:00 | Reviewer duyệt PR | `source SHA = A`, build A xanh |
| 09:01 | Bot tạo job với record `expected SHA = A` | `NEW` |
| 09:02 | Developer push commit mới | `source SHA = B` |
| 09:03 | Bot GET PR | `state=OPEN` nhưng source SHA = B |
| 09:03 | Bot so sánh | **B ≠ A** → `BLOCKED_SOURCE_CHANGED` |
| 09:04 | Bot báo nhóm | Yêu cầu review/test lại B, không gửi POST merge |
| 09:20 | Reviewer kiểm tra B và phê duyệt mới | Lập record/decision mới |
| 09:21 | Bot GET PR + refs + mergeability | Xác minh SHA B và checks đúng |
| 09:21+ | Job ghi đã được phê duyệt có thể POST merge | Cần hậu kiểm task/status |

### Tại sao không chỉ xem approval count?

Vì approval có thể được giữ hoặc reset tùy cấu hình; **điều người phê duyệt thực sự đã xem** là **SHA A**. Bot chỉ kiểm tra “đủ 2 approvals” có thể nhầm rằng commit B cũng đã được duyệt. **Lưu approval record theo SHA** và dùng policy reset approvals giúp tránh sai sót.

### Nếu hai bot cùng nhìn thấy PR đủ điều kiện

1. Hai worker cùng GET và thấy PR OPEN.
2. Cả hai định gửi POST merge.
3. Hệ thống bot nên có **per-PR lock/job key** để chỉ một worker ghi.
4. Nếu request khác đã gửi, worker còn lại chuyển `RECONCILE`, GET PR và xem task/queue.
5. `409` hoặc `202` được xử lý theo trạng thái thật; không merge lần hai vì “lần trước chưa thấy 200”.

## 19. Ma trận kiểm thử automation trên sandbox

| Kịch bản | Snapshot GET | Quyết định đúng | Kiểm chứng |
| --- | --- | --- | --- |
| PR Open, Ready, đúng SHA, checks đạt | `OPEN`, `draft=false` | `READY/ALLOW` theo policy | Chỉ có thể ghi khi đã phê duyệt |
| PR Draft | `draft=true` | `BLOCKED_DRAFT` | Không auto chuyển Ready |
| PR Declined | `state=DECLINED` | `SKIPPED_CLOSED` | Không POST merge |
| PR Merged | `state=MERGED` | `ALREADY_DONE` sau xác minh | Không gửi POST lại |
| Source SHA khác decision | SHA B thay A | `BLOCKED_SOURCE_CHANGED` | Không dùng approval A |
| Destination SHA thay | Main head đổi | `RECHECK_BASE` | Đánh giá lại conflict/CI |
| Missing required custom check | Check không có trong list | `POLICY_MISSING` | Không coi missing = pass |
| Failed advisory check nhưng policy nhóm yêu cầu | `FAILED`, có thể không blocking | `BLOCKED_POLICY` | Bot khắt khe hơn server |
| Bot thiếu quyền merge | Permission check fail | `BLOCKED_PERMISSION` | Không cấp quyền tự động |
| API mergeability 500 | Không đọc được checks | `RETRY_READ/NEEDS_ATTENTION` | Không gửi POST |
| POST merge 202 | Task pending/queue | `PENDING` | Poll Location + GET PR |
| POST merge timeout | Kết quả không chắc | `RECONCILE` | GET trước khi retry |
| Hai job cùng PR | Cùng business key | Một job ghi, một job dedup | Audit một mutation |
| Pipeline đã completed | `GET Pipeline` trạng thái cuối | `NOOP` | Không stop lại |
| Branch đã tồn tại | `GET Branch 200` | `NOOP` hoặc conflict nếu SHA khác | Không force update |
| Nhánh định xóa có PR mở | List PR cho thấy đang dùng | `BLOCKED_IN_USE` | Không DELETE |

Không chạy **merge, delete branch hoặc stop production pipeline thật** chỉ để hoàn thành bài tập. Dùng token chỉ đọc cho hầu hết kiểm tra; nếu cần thử mutation, thực hiện trên **sandbox** với quyền phê duyệt và kịch bản có thể hoàn tác.

## 20. Theo dõi hoạt động và phản ứng khi có sự cố

### 20.1. Mẫu audit log không chứa secret

~~~json
{
  "job_id": "merge-shop-team-checkout-api-pr42-shaA",
  "action": "MERGE_PR",
  "decision": "BLOCKED_SOURCE_CHANGED",
  "workspace": "shop-team",
  "repository": "checkout-api",
  "pr_id": 42,
  "expected_source_sha": "1111111111111111111111111111111111111111",
  "observed_source_sha": "3333333333333333333333333333333333333333",
  "http_status": 200,
  "mutation_attempted": false,
  "reason": "Source changed after approval"
}
~~~

Khi có mutation thật, ghi thêm:

- Actor/service account và approval ID (không ghi token).
- Mốc thời gian **before GET**, **decision**, **mutation**, **after GET**.
- PR ID, repo UUID, source/destination SHA, merge strategy.
- API endpoint/method và status code, `Location`/task ID khi `202`.
- Trạng thái `COMPLETED` hoặc `RECONCILE` theo kết quả hậu kiểm.
- Đường dẫn tới CI/job logs đã làm sạch và kênh thông báo lỗi.

### 20.2. Những cảnh báo đáng có

- Nhiều jobs `RECONCILE` kéo dài.
- Liên tục gặp `403` hoặc thiếu scopes.
- Tăng `409` do cạnh tranh đồng thời.
- Mergeability trả `500` vì custom check/queue không lấy được.
- Job dùng stale source SHA thường xuyên; có thể do workflow phê duyệt không gắn revision.
- Token bị sử dụng để chỉnh branch restrictions ngoài kế hoạch.
- API `429` hoặc 5xx tăng, ảnh hưởng độ tin cậy.
- Job có hành động ghi nhưng không có **hậu kiểm**.

**Không đưa toàn bộ private PR payload, raw Authorization header, access token hoặc secret của runner vào audit log**. Logs cũng cần quyền truy cập, retention và redaction theo chính sách.

## 21. Các lỗi tư duy thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách đúng |
| --- | --- | --- |
| “Webhook báo PR approved → merge ngay” | Event có thể cũ, PR/CI thay đổi | GET PR/checks, pin SHA |
| “GET trả 200 → đủ điều kiện merge” | 200 chỉ là request đọc thành công | Parse state, mergeability và policy |
| “Hai approvals → được merge” | Task, Changes requested, build, quyền vẫn có thể chặn | Kiểm tra đầy đủ |
| “Warning đỏ tức API chắc chắn từ chối merge” | Cloud Free/Standard checks có thể chỉ cảnh báo | Tự enforce policy ở bot, bảo vệ branch |
| “Mergeability PASSED → SHA không thể đổi” | TOCTOU: code có thể được push tiếp | Recheck, server enforcement, hậu kiểm |
| “Gửi POST timeout → chắc chắn chưa merge” | Mutation có thể đã thực hiện | GET lại, kiểm tra queue/task |
| “`202` nghĩa là hoàn thành” | Chỉ accepted/queued | Poll task-status, GET PR |
| “`If-Match` là bảo hiểm cho mọi API” | Endpoint có thể không hỗ trợ conditional write | Theo contract từng endpoint |
| “Không thấy check là đã pass” | Có thể không được cấu hình | Yêu cầu hiện diện check theo policy |
| “Chỉ cần 1 build SUCCESSFUL” | Security gate cụ thể có thể chưa chạy | Kiểm tra đúng commit/build key |
| “404 luôn nghĩa là branch không có” | Có thể sai path/permission | Kiểm tra repository/quyền |
| “Retry mọi 5xx bằng cùng POST” | Tạo mutation trùng/ghi sai | Reconciliation trước khi retry |
| “Có server merge checks là mọi direct push bị chặn” | Git push có đường riêng | Branch Write restrictions |
| “Cloud API và Data Center giống nhau” | URL, schema, version khác | Dùng tài liệu đúng nền tảng |
| “Pipeline stop 204 nghĩa các steps đã dừng” | Chỉ báo đã gửi tín hiệu dừng | Poll trạng thái thực |

## 22. Câu hỏi tự kiểm tra

1. **Vì sao event webhook không đủ để quyết định merge?** Vì event có thể tới trễ/trùng và trạng thái PR/branch/CI thay đổi sau khi event phát sinh.
2. **Endpoint Cloud nào cho biết các mergeability checks trước khi merge?** `GET /2.0/repositories/{w}/{r}/pullrequests/{id}/mergeability/checks`.
3. **Những check cốt lõi trong mergeability là gì?** PR state, quyền người gọi, Git mergeability; có thể có standard/custom checks và queue.
4. **Vì sao phải lưu source SHA gắn với approval?** Để tránh merge commit mới chưa được reviewer kiểm tra.
5. **GET mergeability/checks có giữ khóa PR cho tới khi POST không?** Không.
6. **Nếu GET checks không có Forge security check mà policy yêu cầu thì sao?** Báo missing policy/configuration, không xem là pass.
7. **Nếu POST merge Cloud trả 202?** Dùng `Location`, poll `merge/task-status/{taskId}` và GET PR để xác nhận.
8. **Nếu POST merge timeout?** Không gọi lại ngay; GET PR/task status để phân loại kết quả trước retry.
9. **Vì sao cần xử lý nhánh đích thay đổi?** Có thể phát sinh conflicts, thay đổi merge result hoặc điều kiện CI.
10. **`GET /refs/branches/main` cho biết gì?** Head SHA hiện tại của branch, khác dữ liệu lịch sử từ webhook.
11. **Cloud Standard có đảm bảo build check failed chặn merge?** Không; built-in checks có thể chỉ cảnh báo.
12. **Có thể dùng `If-Match` để chống stale write trên mọi endpoint Cloud không?** Không; chỉ khi endpoint công bố hỗ trợ.
13. **Trên Data Center, đọc khả năng merge qua API nào?** `GET /rest/api/latest/projects/{p}/repos/{r}/pull-requests/{id}/merge`.
14. **Trường nào của Data Center PR thường giúp kiểm soát tranh chấp?** `version`, sử dụng theo contract của endpoint.
15. **Khi xóa branch, chỉ cần kiểm tra tuổi branch không?** Không, cần xác nhận PR sử dụng, SHA, policy và quyền.
16. **Một pipeline stop trả 204 chứng minh đã ngừng ngay không?** Không; poll status.
17. **Tại sao pagination phải theo `next`?** Vì URL phân trang được coi là opaque, không phải lúc nào cũng dùng số trang dự đoán.
18. **Idempotency key nên dựa vào gì?** Repo, PR/branch ID, action, SHA kỳ vọng và decision ID.

## 23. Checklist trước khi chạy automation ghi dữ liệu

**Nguồn dữ liệu và trạng thái**

- [ ] Đúng workspace, repository UUID, PR ID và quyền truy cập.
- [ ] `GET PR` mới nhất đã xác minh `OPEN`, `draft=false`, không queued.
- [ ] Source/destination branch và SHA khớp quyết định phê duyệt.
- [ ] Đã kiểm tra branch HEAD hiện tại và không có thay đổi bất ngờ.
- [ ] `GET mergeability/checks` trả hợp lệ; check cốt lõi và các check policy bắt buộc có mặt.
- [ ] Đã kiểm tra CI/build trên last commit, Changes requested, approvals và tasks theo yêu cầu.
- [ ] Policy Cloud Free/Standard/Premium và các merge checks được hiểu đúng.

**Quyền và khả năng cạnh tranh**

- [ ] Bot dùng token scopes tối thiểu, không dùng admin token chung.
- [ ] Nhánh đích có branch restrictions chống direct push trái quy trình.
- [ ] Decision/approval record gắn với **source SHA**.
- [ ] Preflight được đọc lại ngay trước mutation.
- [ ] Không giả định ETag/If-Match/version ngoài contract endpoint.
- [ ] Có per-PR/per-branch lock và business idempotency key.
- [ ] Có dry-run và approval riêng với merge/delete/change policy.

**Gọi API và hậu kiểm**

- [ ] Gọi đúng HTTP method, endpoint, payload, merge strategy theo nền tảng.
- [ ] Xử lý `200/201/202/204` theo nghĩa khác nhau.
- [ ] Với `202`, đọc Location/task status thay vì ghi COMPLETED ngay.
- [ ] Với `409`/timeout/5xx, đọc lại trước khi retry mutation.
- [ ] Sau khi ghi, GET xác minh trạng thái cuối và commit/branch.
- [ ] Mọi job có audit, deadline, retry budget và cảnh báo.
- [ ] Không tiết lộ token/secret hoặc dữ liệu private trong logs.

## 24. Tổng kết và tài liệu tham khảo

**Tự động hóa an toàn không phải chỉ là chuỗi lệnh REST API chạy thành công.** Đây là một **quy trình ra quyết định theo trạng thái thực tế**, trong đó:

1. **Read:** đọc đúng đối tượng, PR state, draft, SHA, refs, CI và mergeability.
2. **Check:** đối chiếu với approval record, quyền, ràng buộc branch và policy.
3. **Write:** chỉ gửi mutation khi được phép, có chống trùng và kiểm soát tranh chấp.
4. **Verify:** GET lại trạng thái cuối; xử lý merge queue, pending/timeout và reconciliation.

Trên **Bitbucket Cloud**, endpoint `GET .../mergeability/checks` là công cụ quan trọng để đánh giá trước merge, nhưng vẫn là **snapshot chứ không phải transaction**. Trên **Data Center**, endpoint `GET .../pull-requests/{id}/merge` và trường `version` cung cấp những điểm kiểm soát riêng. Với cả hai nền tảng, **server-side merge checks, quyền nhánh, CI, trạng thái người review và audit** vẫn là lớp bảo vệ thiết yếu.

**Nguồn Atlassian chính thức đã đối chiếu:**

1. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — GET PR, merge, `mergeability/checks`, task-status, activity và statuses.
2. [Bitbucket Cloud REST API — Refs](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/) — đọc/tạo/xóa branch và target commit hash.
3. [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — build statuses gắn với SHA.
4. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — GET Pipeline, `stopPipeline` và trạng thái steps.
5. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — đọc/cập nhật rules và quyền admin.
6. [Bitbucket Cloud REST API — Authentication methods và Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — tokens, scopes, link `next` và partial responses.
7. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Cloud Free/Standard warnings và Premium enforcement.
8. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — merge checklist, trạng thái và merge strategies.
9. [Atlassian — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/) — tài nguyên API, phân trang và xử lý rate limit.
10. [Atlassian — Why a PR merged despite failing enforced checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/) — nguy cơ local merge/direct push đi vòng kiểm tra PR.
11. [Bitbucket Data Center REST API 11.0 — Pull Requests](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-pull-requests/) — GET PR, GET merge test, POST merge, version và trạng thái review.
12. [Atlassian — Manage webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — webhook như tín hiệu đồng bộ và yêu cầu bảo mật.

*Lưu ý thời điểm:* Nội dung được biên soạn và đối chiếu REST API Atlassian vào **tháng 12/2026**. Endpoint, scope, merge queue, tên trạng thái và tính năng theo gói có thể thay đổi. **Không thử POST merge, DELETE branch hoặc thay branch restrictions trong repository production** chỉ để làm bài thực hành; hãy xác minh trong môi trường sandbox và tuân thủ chính sách phê duyệt trước hành động ghi.
