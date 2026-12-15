# Tạo webhook và giới hạn phạm vi sự kiện cần nhận trong Bitbucket Cloud

> **Chương:** Webhook  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Webhook của **Bitbucket Cloud**: chọn tài nguyên phát sự kiện, đăng ký đúng loại trigger, tạo endpoint nhận thông báo, xác thực và chỉ xử lý những sự kiện thuộc phạm vi cần thiết. Các tên repository, endpoint và thông tin công ty trong bài là ví dụ giả định.

Một nhóm muốn Jenkins chạy kiểm thử khi mã được đẩy vào `main` của repository `payment-api` và muốn hệ thống quản lý phát hành nhận thông báo khi một pull request (PR) đã được merge. Nếu nhóm đăng ký **mọi sự kiện** cho **toàn workspace** rồi kích hoạt job trên mỗi request, hệ thống sẽ nhận cả bình luận, cập nhật issue, push lên nhánh thử nghiệm và những repository không liên quan. Hậu quả có thể là build dư thừa, tốn tài nguyên, gửi thông báo trùng hoặc phát hành nhầm phiên bản.

Cách thiết kế đúng là giới hạn theo **hai lớp**: (1) **subject** — repository hay workspace phát sự kiện; (2) **event keys** — loại sự kiện nào được Bitbucket gửi. Sau đó, tại **receiver**, kiểm tra thêm những điều kiện không được lựa chọn trực tiếp trong cấu hình trigger, chẳng hạn nhánh `main`, repository cụ thể trong workspace, trạng thái PR hoặc môi trường chạy.

**Nguyên tắc xuyên suốt:** *Chỉ đăng ký sự kiện cần thiết, xác minh nguồn gửi, lọc thêm theo nghiệp vụ và xử lý lặp lại một cách an toàn.*

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích một webhook gồm **subject**, **URL** và **tập event keys**, khác gì với API polling và Bitbucket Pipelines.
2. Chọn đúng phạm vi **repository** hoặc **workspace** tùy hệ thống nhận sự kiện.
3. Tạo webhook trên giao diện Bitbucket Cloud với Title, URL, Secret, Active và Triggers.
4. Phân biệt các sự kiện quan trọng như `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled`, `pullrequest:approved` và các sự kiện build status.
5. Thiết kế ma trận **nhu cầu → subject → trigger → bộ lọc tại receiver → hành động**.
6. Đọc những HTTP headers và trường payload thiết yếu để kiểm tra, định tuyến và ghi nhận delivery.
7. Xác minh `X-Hub-Signature` bằng HMAC trên **raw request body** và dùng secret an toàn.
8. Giới hạn xử lý theo branch/repository, chống xử lý trùng và tránh chạy tác vụ dài trước khi phản hồi webhook.
9. Sử dụng Request history/Request details để chẩn đoán webhook không tới, retry, timeout hoặc payload quá lớn.
10. Kiểm kê webhook, quản lý quyền admin và cập nhật phạm vi sự kiện theo nguyên tắc tối thiểu.

**Điều kiện thực hành:** Có quyền **Repository Admin** trên repository thử nghiệm Bitbucket Cloud và một endpoint HTTPS thử nghiệm do tổ chức kiểm soát. Nếu cần thao tác webhook ở cấp workspace hoặc dùng REST API, phải có quyền quản trị/credential phù hợp. Không trỏ webhook thử nghiệm đến hệ thống thanh toán hay deployment sản xuất.

## 2. Webhook là gì và hoạt động ở đâu?

Webhook là một **HTTP callback**: Bitbucket Cloud phát sinh request đến URL do bạn cấu hình khi có một sự kiện đã đăng ký. Người nhận quyết định sẽ dùng thông báo đó để làm gì.

```text
                     Bitbucket Cloud
           ┌──────────────────────────────────┐
           │ Repository: payment-api          │
           │ Webhook: payment-main-ci         │
           │ Events: repo:push                │
           └──────────────────────────────────┘
                            │
                            │ HTTP POST + JSON payload
                            │ X-Event-Key: repo:push
                            │ X-Hub-Signature: sha256=...
                            ▼
           ┌──────────────────────────────────┐
           │ HTTPS receiver                   │
           │ 1. Xác minh HMAC                 │
           │ 2. Xác nhận repo và branch       │
           │ 3. Chống xử lý trùng             │
           │ 4. Đưa sự kiện vào hàng đợi      │
           └──────────────────────────────────┘
                            │
                            ▼
              Worker / Jenkins / Notification
                            │
                       Kết quả CI
                            │
                            ▼
             Bitbucket build status / PR
```

Một webhook **không tự khởi chạy Pipelines, không tự merge PR và không tự thay đổi branch permission**. Tác động phụ thuộc logic của receiver, hệ thống CI và credential được cấp phép.

### 2.1. Ba thành phần cơ bản

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Subject** | Sự kiện xuất phát từ tài nguyên nào? | Repository `payment-api` |
| **Events / Triggers** | Hành động nào gây gửi request? | `repo:push`, `pullrequest:fulfilled` |
| **URL / Receiver** | Bitbucket gửi JSON đến đâu? | `https://hooks.example.test/bitbucket/payment-api` |

Một webhook có thể chọn **nhiều event keys**. Tuy nhiên, nếu những sự kiện đó cần xử lý, bảo mật và chủ sở hữu khác nhau, tách thành các webhook hoặc receiver riêng có thể dễ vận hành hơn.

### 2.2. Webhook khác polling REST API

| Tiêu chí | Webhook | Polling |
| --- | --- | --- |
| Cách bắt đầu | Bitbucket chủ động gửi khi event phát sinh | Ứng dụng định kỳ gọi API |
| Lưu lượng | Phụ thuộc loại trigger được chọn | Phụ thuộc tần suất polling |
| Độ trễ | Thường gần thời điểm sự kiện, không bảo đảm tức thời | Có thể trễ đến kỳ kiểm tra tiếp theo |
| Yêu cầu kỹ thuật | Endpoint nhận HTTP, xác thực, xử lý retry | API credential, lịch gọi, pagination/rate limits |
| Rủi ro | Delivery trùng, timeout, mất kết nối, payload lớn | Bỏ lỡ trạng thái chuyển tiếp, gọi API quá nhiều |
| Phù hợp | CI trigger, notification, tự động hóa theo sự kiện | Đối soát trạng thái, backfill, báo cáo định kỳ |

Webhook nên được xem là **tín hiệu có thể cần đối soát**. Với quy trình tài chính hoặc phát hành quan trọng, cân nhắc đối chiếu thêm trạng thái thực bằng Bitbucket API trước khi thực thi hành động không thể đảo ngược.

## 3. Lựa chọn phạm vi: repository và workspace

Có hai khái niệm **phạm vi tài nguyên** và **loại sự kiện** cần phân biệt trước khi bấm Add webhook.

### 3.1. Webhook ở repository

Theo hướng dẫn **Manage webhooks**, Repository Admin có thể tạo webhook ngay trong **Repository settings → Workflow → Webhooks**. Webhook này nhận các sự kiện thuộc repository được cấu hình.

Ví dụ:

```text
Workspace commerce-team
├── Repo payment-api       ← Webhook A: repo:push
├── Repo payment-worker    ← Không có Webhook A
└── Repo storefront-web    ← Không có Webhook A
```

Ưu điểm: phạm vi nhỏ, dễ gắn ownership vào từng dự án, giảm sự kiện nhiễu. Đây là lựa chọn mặc định hợp lý khi chỉ một repository cần tích hợp.

**Giới hạn hiện hành:** tài liệu Atlassian nêu tối đa **50 webhook cho một repository**. Không nên tạo một webhook riêng cho từng nhánh/từng developer để mô phỏng branch filter; thường dùng một webhook được đăng ký đúng event, rồi lọc nhánh trong receiver.

### 3.2. Webhook ở workspace

Bitbucket Cloud REST API hỗ trợ **workspace webhooks** qua endpoint:

```text
POST /2.0/workspaces/{workspace}/hooks
```

Webhook cấp workspace có thể phát sự kiện từ **mọi repository thuộc workspace**. Tài liệu API quy định chỉ **workspace owner** được cài webhook cấp workspace; quyền này không mặc nhiên giống quyền Repository Admin.

Ví dụ:

```text
Workspace commerce-team
├── payment-api        ─┐
├── payment-worker      ├──► Workspace webhook → Central event service
├── storefront-web     ─┤
└── shared-tools       ─┘
```

Ưu điểm: hữu ích cho hệ thống kiểm kê/audit hoặc event bus dùng chung. Nhược điểm: nhiều dữ liệu hơn, yêu cầu receiver phải phân tuyến theo repository, nhóm sở hữu và chính sách bảo mật.

**Đừng suy ra rằng trang quản trị Project có một loại webhook riêng chỉ vì Bitbucket có Project.** Với các thao tác được nêu trong bài này, giao diện tạo webhook được xác nhận ở repository, còn REST API xác nhận thêm phạm vi workspace. Nếu muốn chính sách áp dụng cho một project, xác định những repository thuộc project rồi dùng cấu hình được hỗ trợ; đừng tự giả định một endpoint project webhook tồn tại.

### 3.3. So sánh phạm vi theo tình huống

| Yêu cầu | Subject khuyến nghị | Lý do |
| --- | --- | --- |
| Chỉ build `payment-api` khi push | Repository `payment-api` | Không cần nhận sự kiện repo khác |
| Gửi thông báo PR merge của `storefront-web` | Repository `storefront-web` | Ít nhiễu |
| Tổng hợp hoạt động Git của toàn workspace | Workspace | Quản trị tập trung |
| Thu thập hoạt động của ba repo trong cùng project | Repository từng repo hoặc workspace + lọc | Không giả định có project webhook |
| Audit toàn workspace nhưng chỉ quan tâm merge | Workspace + `pullrequest:fulfilled` | Đúng loại event, không nhận mọi comment |
| Bật deployment khi merge vào `release/*` | Repository + PR merged + kiểm tra destination | Trigger không tự lọc theo tên branch |

### 3.4. Tránh đăng ký trùng cấp

Nếu một receiver nhận **cùng event** từ webhook cấp repository và một webhook cấp workspace, hệ thống có thể nhận **hai request** đại diện cùng hành động. Không nên dùng số request nhận được làm số sự kiện nghiệp vụ khi chưa khử trùng.

Chọn một nguồn authoritative cho mỗi workflow, hoặc thiết kế idempotency rõ ràng khi buộc phải nhận qua nhiều cấu hình.

## 4. Những event keys cần biết

Bitbucket Cloud cung cấp danh sách sự kiện theo **subject type**. Giao diện hiện các nhãn thân thiện; REST API và HTTP header dùng **event key** như `repo:push`.

### 4.1. Sự kiện về repository

| Event key | Hành động nguồn | Use case |
| --- | --- | --- |
| `repo:push` | Push/cập nhật refs, có thể nhiều commit hoặc thay đổi branch trong một request | Kích hoạt build, đồng bộ chỉ mục, theo dõi thay đổi |
| `repo:fork` | Repository được fork | Theo dõi hoạt động cộng tác liên quan fork |
| `repo:updated` | Repository được cập nhật metadata/settings được sự kiện hỗ trợ | Đồng bộ thông tin repository |
| `repo:commit_comment_created` | Có comment tại commit | Thông báo review hoặc điều phối thảo luận |
| `repo:commit_status_created` | Có commit/build status mới | Ghi nhận kết quả tích hợp CI |
| `repo:commit_status_updated` | Một commit/build status được cập nhật | Theo dõi biến động trạng thái build |

Không nên đăng ký **cả `repo:push` và commit status events** cho một job chỉ cần chạy build khi có push: nếu receiver không phân loại chính xác, status cập nhật bởi chính CI có thể tạo vòng thông báo hoặc build thừa.

### 4.2. Sự kiện pull request

| Event key | Tình huống | Hành động phù hợp |
| --- | --- | --- |
| `pullrequest:created` | PR mới được tạo | Thông báo nhóm review, tạo ticket kiểm tra |
| `pullrequest:updated` | PR thay đổi theo các cập nhật mà Bitbucket phát sự kiện | Đồng bộ metadata hoặc trạng thái PR |
| `pullrequest:approved` | Reviewer approve | Cập nhật bảng theo dõi review |
| `pullrequest:unapproved` | Approval bị gỡ | Cập nhật thông báo/quy trình |
| `pullrequest:changes_request_created` | Reviewer yêu cầu thay đổi | Cảnh báo tác giả hoặc cập nhật task theo dõi |
| `pullrequest:changes_request_removed` | Yêu cầu thay đổi được gỡ | Đồng bộ trạng thái review |
| `pullrequest:fulfilled` | PR đã được merge | Kích hoạt bước sau merge, thông báo release |
| `pullrequest:rejected` | PR bị decline | Đóng theo dõi PR, không triển khai |
| `pullrequest:comment_created` | Comment PR được tạo | Gửi thông báo thảo luận nếu cần |
| `pullrequest:comment_updated` | Comment được sửa | Đồng bộ comment |
| `pullrequest:comment_deleted` | Comment bị xóa | Đồng bộ/xử lý theo retention policy |

**Chú ý:** nhãn trên giao diện là **Merged**, nhưng event key khi lập trình là `pullrequest:fulfilled`; nhãn **Declined** tương ứng `pullrequest:rejected`. Dùng đúng key theo tài liệu API, không tự đoán tên như `pullrequest:merged` hoặc `pullrequest:closed`.

### 4.3. Sự kiện issue và các loại khác

Bitbucket Cloud còn có thể cung cấp issue events như `issue:created`, `issue:updated`, `issue:comment_created` khi tính năng issue tracker phù hợp. Một số loại sự kiện khác, bao gồm dữ liệu liên quan Pipelines/telemetry, có thể xuất hiện trong danh sách kích hoạt tùy cấu hình sản phẩm.

Không giả định mọi event như `pipeline:completed` có sẵn chỉ vì hệ thống có Pipelines. **Nguồn xác nhận chính xác** là giao diện **Choose from a full list of triggers** hoặc endpoint liệt kê hook events hiện hành.

### 4.4. Tra cứu danh sách event chính thức bằng REST API

Danh mục loại subject:

```http
GET https://api.bitbucket.org/2.0/hook_events
```

Danh sách event hợp lệ cho một loại subject:

```http
GET https://api.bitbucket.org/2.0/hook_events/repository
```

Hoặc:

```http
GET https://api.bitbucket.org/2.0/hook_events/workspace
```

Các endpoint liệt kê này được Atlassian công bố là **public**, không yêu cầu authentication. Trường `event` trong kết quả là key để đưa vào cấu hình webhook bằng API.

## 5. Chọn trigger tối thiểu theo mục tiêu nghiệp vụ

Một webhook tốt bắt đầu bằng câu hỏi **“Ai cần làm gì sau hành động nào?”**, không bắt đầu bằng “Chọn hết event cho chắc”.

### 5.1. Ma trận quyết định

| Nhu cầu | Subject | Trigger cần đăng ký | Bộ lọc tại receiver |
| --- | --- | --- | --- |
| Build sau push vào `main` của `payment-api` | Repo `payment-api` | `repo:push` | `push.changes[].new.name === "main"` và `new.type === "branch"` |
| Thông báo PR mới của `payment-api` | Repo `payment-api` | `pullrequest:created` | Destination hoặc source branch nếu cần |
| Tạo release record khi PR merge vào `release/2.1` | Repo `payment-api` | `pullrequest:fulfilled` | `pullrequest.destination.branch.name === "release/2.1"` |
| Nhắc reviewer khi được yêu cầu sửa | Repo | `pullrequest:changes_request_created` | Nhóm/reviewer phù hợp |
| Đồng bộ approval sang hệ thống quản trị review | Repo | `pullrequest:approved`, `pullrequest:unapproved` | PR ID và trạng thái mới |
| Ghi nhận build status của nhiều repo | Workspace | `repo:commit_status_created`, `repo:commit_status_updated` | Repo trong allowlist, tránh vòng lặp |
| Đồng bộ thông tin repository của cả workspace | Workspace | `repo:updated` | Chỉ những trường metadata cần giữ |
| Cập nhật dashboard comment PR | Repo | `pullrequest:comment_created` | PR nằm trong phạm vi theo dõi |

Nếu một hệ thống vừa cần biết PR được **tạo** vừa cần biết PR đã **merge**, đăng ký hai key `pullrequest:created` và `pullrequest:fulfilled` là hợp lý. Không nhất thiết thêm mọi event liên quan comment, approval và repository push.

### 5.2. Nhánh `main` không phải một lựa chọn trigger riêng

Phần **Triggers** chọn theo **loại sự kiện**, không phải bộ lọc branch tùy ý. Ví dụ chọn `repo:push` không có nghĩa bạn chỉ nhận push vào `main`: có thể nhận cả push vào `feature/*`, tạo/xóa branch hoặc nhiều ref updates.

Receiver cần đọc `push.changes` và tự kiểm tra:

```text
Event: repo:push
Repository: commerce-team/payment-api
Changes:
  - new.type == "branch"
  - new.name == "main"
Decision:
  Process only if at least one change matches
```

Với `pullrequest:fulfilled`, lọc bằng **destination branch** của PR nếu mục tiêu là thông báo khi thay đổi được merge vào nhánh phát hành. Đây là hai kiểu payload khác nhau, không dùng chung một path.

### 5.3. Phạm vi ít hơn cũng giảm rủi ro

Chọn ít trigger giúp:

- Ít thông báo thừa, giảm log và chi phí nhận request.
- Giảm khả năng thực thi hành động ngoài ý muốn.
- Dễ xác định ai có quyền thay đổi workflow.
- Giảm dữ liệu không cần thiết được gửi tới dịch vụ bên ngoài.
- Dễ kiểm tra tính đúng đắn và xử lý sự cố.
- Giảm nguy cơ webhook từ event trả về chính hệ thống tạo ra vòng lặp.

Hãy rà lại danh sách trigger khi tính năng/nhánh phát hành mới xuất hiện; đừng để rule cũ vô thời hạn mà không ai sở hữu.

## 6. Tạo webhook ở repository trên giao diện Bitbucket Cloud

Người có quyền **Repository Admin** thực hiện trên repository **sandbox**:

1. Đăng nhập Bitbucket Cloud, mở đúng workspace và repository.
2. Bên cạnh tên repository, chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, mở **Webhooks**.
4. Chọn **Add webhook**.
5. Nhập **Title** ngắn và rõ mục đích, ví dụ `CI – payment-api main`.
6. Nhập **URL** của endpoint nhận, ví dụ `https://hooks.example.test/bitbucket/payment-main`.
7. Tạo **Secret** ngẫu nhiên có entropy cao bằng nút Generate secret hoặc cơ chế an toàn được tổ chức duyệt. Lưu vào secret manager của receiver.
8. Đánh dấu **Active** nếu muốn nhận event ngay; có thể bỏ dấu Active khi muốn cấu hình trước rồi kích hoạt sau.
9. **Không bật Skip certificate verification** trong môi trường vận hành bình thường. Endpoint HTTPS nên dùng chứng chỉ TLS hợp lệ được CA công khai tin cậy.
10. Tại **Triggers**, mặc định là **Repository push**. Nếu mục tiêu khác, chọn **Choose from a full list of triggers** và chỉ đánh dấu những event cần thiết.
11. Kiểm tra lại Title, URL, Secret đã lưu phía receiver, event keys và trạng thái Active; chọn **Save**.
12. Tạo hành động thử nghiệm phù hợp và kiểm tra **View requests**.

**Trường hợp mẫu:** webhook để trigger Jenkins khi push `main` nên đăng ký duy nhất `Repository push`. Bộ lọc `main` được thực hiện ở Jenkins/receiver, không bằng cách đánh dấu thêm PR Created, PR Updated hay Build Status Updated.

### 6.1. Một cấu hình minh họa

| Trường | Giá trị ví dụ |
| --- | --- |
| Title | `payment-api main CI` |
| URL | `https://hooks.example.test/bitbucket/payment-api` |
| Secret | Giá trị ngẫu nhiên trong secret manager; **không ghi vào tài liệu** |
| Active | `true` |
| Triggers | `Repository push` |
| Subject | Repository `commerce-team/payment-api` |
| Bộ lọc trong receiver | `repo:push`, repo đúng, `new.type=branch`, `new.name=main` |
| Hành động | Enqueue build Jenkins cho commit SHA mới |
| Owner | Nhóm Platform CI |
| Cơ chế theo dõi | Request history + logs + dashboard job |

### 6.2. Khi nào đặt Active = false?

- Muốn cấu hình sẵn trước một đợt chuyển hệ thống.
- Receiver chưa triển khai hoặc secret chưa khớp.
- Muốn vô hiệu hóa tạm trong lúc xử lý sự cố, có người phê duyệt.
- Cần dừng sự kiện không còn sử dụng nhưng chưa quyết định xóa webhook.

Không dùng Active=false để thay thế thiết kế lọc sự kiện khi hệ thống cần vận hành thường xuyên. Khi bật lại, không nên **giả định** tất cả sự kiện trong thời gian bị tắt sẽ tự được phát bù; cần cơ chế đối soát nếu dữ liệu quan trọng.

### 6.3. Vì sao URL phải hợp lệ?

Bitbucket Cloud phải kết nối được từ hệ thống của Atlassian tới endpoint đã khai báo. Địa chỉ `http://localhost:3000/hook`, IP private hay tên host nội bộ không có route công khai **không phải** URL mà Bitbucket Cloud tự truy cập được.

Nên dùng **HTTPS**, DNS hợp lệ, TLS certificate tin cậy và một gateway/receiver do tổ chức quản lý. Nếu receiver ở mạng công ty, xây dựng đường truy cập được phép như reverse proxy hoặc API gateway; không tùy tiện mở toàn bộ mạng nội bộ ra Internet để test.

## 7. Tạo webhook bằng Bitbucket Cloud REST API

Khi cần quản lý cấu hình có kiểm soát bằng mã hoặc tạo webhook cho nhiều repository, có thể dùng REST API 2.0.

### 7.1. Tạo ở repository

Endpoint:

```http
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/hooks
Content-Type: application/json
```

JSON minh họa:

```json
{
  "description": "payment-api main CI",
  "url": "https://hooks.example.test/bitbucket/payment-api",
  "active": true,
  "events": [
    "repo:push"
  ],
  "secret": "<VALUE_FROM_APPROVED_SECRET_STORE>"
}
```

`description` là trường REST thể hiện nội dung mô tả webhook. Nếu truyền `secret` rỗng hoặc bỏ qua nó, webhook sẽ **không có secret**, và Bitbucket sẽ không tạo `X-Hub-Signature` cho delivery đó. Trong triển khai thật, thay placeholder bằng một secret có entropy cao từ hệ thống lưu trữ bảo mật; không commit payload chứa secret vào source control.

Tạo thành công thường trả **HTTP 201 Created**. Kiểm tra lại response, `uuid`, `events` và `secret_set` (nếu được trả về), rồi xác minh cấu hình tại repository.

### 7.2. Tạo ở workspace

```http
POST https://api.bitbucket.org/2.0/workspaces/{workspace}/hooks
Content-Type: application/json
```

Ví dụ workspace hook chỉ nhận sự kiện merge PR:

```json
{
  "description": "Workspace release merge notifications",
  "url": "https://hooks.example.test/bitbucket/release-events",
  "active": true,
  "events": [
    "pullrequest:fulfilled"
  ],
  "secret": "<WORKSPACE_WEBHOOK_SECRET>"
}
```

Cấu hình này **không tự lọc `release/*`** và **không tự chọn từng repository**. Receiver cần xác minh payload thuộc repository/branch được cho phép rồi mới xử lý.

### 7.3. Scope và quyền khi gọi API

Theo REST reference Bitbucket Cloud:

- Thao tác trên repository webhooks cần quyền phù hợp; UI yêu cầu Repository Admin.
- Workspace webhook yêu cầu **workspace owner** theo tài liệu API.
- OAuth/Connect dùng scope `webhook` và quyền phụ theo các event đăng ký.
- API token hoặc Forge dùng các scope webhook tương ứng như `read:webhook:bitbucket`, `write:webhook:bitbucket` khi API yêu cầu; loại event có thể cần scope bổ sung.

**Không** giả định một token chỉ có quyền Read repo đã đủ tạo webhook. Không dùng token thuộc nhân viên cá nhân cho automation lâu dài; chọn identity/credential được quản trị, scope tối thiểu và vòng đời rõ ràng.

### 7.4. Quản lý sau khi tạo

REST API của repository hỗ trợ liệt kê, lấy chi tiết, cập nhật và xóa webhook:

```text
GET    /2.0/repositories/{workspace}/{repo_slug}/hooks
GET    /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
PUT    /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
DELETE /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
```

Dùng thao tác **edit/PUT** khi cần đổi URL, secret hoặc danh sách `events` thay vì tạo nhiều webhook gần giống nhau. Trước khi xóa, kiểm tra hệ thống consumer nào đang phụ thuộc để tránh dừng CI/release bất ngờ.

## 8. Payload và headers: hiểu thông tin cần lọc

Khi một sự kiện khớp trigger, Bitbucket gửi request HTTP với JSON payload và một số header chuyên dụng.

### 8.1. Các HTTP headers quan trọng

| Header | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `X-Event-Key` | Event key, ví dụ `repo:push` | Chọn nhánh xử lý phù hợp |
| `X-Hook-UUID` | UUID của webhook đã phát delivery | Gắn log với cấu hình webhook |
| `X-Request-UUID` | UUID của request/delivery | Theo dõi và hỗ trợ idempotency |
| `X-Attempt-Number` | Số lần thử gửi | Phân biệt delivery retry khi điều tra |
| `X-Hub-Signature` | HMAC chữ ký trên raw body nếu webhook có Secret | **Xác thực trước khi xử lý nội dung** |
| `Content-Type` | Định dạng body do sender gửi | Kiểm tra request là JSON phù hợp |

**Không coi `X-Event-Key`, `X-Hook-UUID` hoặc `X-Request-UUID` là bằng chứng xác thực.** Client bất kỳ có thể giả mạo header. Chỉ sau khi xác minh HMAC hoặc cơ chế xác thực được tổ chức duyệt mới dùng payload làm tín hiệu tin cậy.

### 8.2. Ví dụ `repo:push` rút gọn

```json
{
  "actor": {
    "display_name": "Developer Demo"
  },
  "repository": {
    "full_name": "commerce-team/payment-api",
    "name": "payment-api"
  },
  "push": {
    "changes": [
      {
        "old": {
          "type": "branch",
          "name": "main"
        },
        "new": {
          "type": "branch",
          "name": "main",
          "target": {
            "hash": "abcdef1234567890"
          }
        }
      }
    ]
  }
}
```

Đây là ví dụ **rút gọn**. Payload thực tế có thêm nhiều trường. `push.changes` có thể chứa **nhiều phần tử**, nên cần duyệt tất cả thay đổi chứ không chỉ `changes[0]`.

Khi một branch bị xóa, `new` có thể là `null`. Khi một branch được tạo mới, `old` có thể là `null`. Vì vậy, code chỉ đọc `change.new.name` mà không dùng optional chaining/kiểm tra null có thể gây lỗi.

### 8.3. Ví dụ `pullrequest:fulfilled` rút gọn

```json
{
  "repository": {
    "full_name": "commerce-team/payment-api"
  },
  "pullrequest": {
    "id": 42,
    "state": "MERGED",
    "source": {
      "branch": {
        "name": "feature/payment-timeout"
      }
    },
    "destination": {
      "branch": {
        "name": "release/2.1"
      }
    }
  }
}
```

Để kích hoạt workflow sau khi merge vào `release/2.1`, receiver kiểm tra `X-Event-Key === "pullrequest:fulfilled"`, repository phù hợp và `pullrequest.destination.branch.name === "release/2.1"`.

**Không dùng source branch làm đích phát hành.** Một PR từ `feature/payment-timeout` vào `main` có thể chứa từ khóa `release` trong title, nhưng điều đó không chứng minh đã merge vào nhánh phát hành.

### 8.4. Mỗi event có schema khác nhau

- `repo:push` thường có cấu trúc `push.changes`.
- `pullrequest:*` có cấu trúc `pullrequest` và trạng thái liên quan.
- `issue:*` có đối tượng issue.
- `repo:commit_status_*` có cấu trúc build/commit status tương ứng.

Receiver phải **phân loại event trước khi đọc trường chuyên biệt**. Không viết một parser yêu cầu mọi payload có `push.changes` rồi cho tất cả event vào đó.

## 9. Xác thực nguồn bằng webhook Secret và HMAC

Một webhook receiver công khai có thể bị các request giả mạo gửi đến. Nếu receiver kích hoạt Jenkins hoặc deployment khi thấy `X-Event-Key: repo:push` mà không kiểm tra chữ ký, bên ngoài có thể cố kích hoạt job trái phép.

### 9.1. Cơ chế Bitbucket Cloud

1. Admin tạo **Secret** ngẫu nhiên và cấu hình trên webhook.
2. Receiver lưu cùng secret trong secret manager hoặc biến môi trường bảo vệ.
3. Bitbucket tạo chữ ký **HMAC** từ **raw request body** và secret.
4. Header `X-Hub-Signature` có dạng `method=hex_digest`, hiện tại thông thường là `sha256=...`.
5. Receiver tạo HMAC trên **chính raw bytes** đã nhận, so sánh theo thời gian gần hằng số.
6. Chỉ khi chữ ký hợp lệ mới parse JSON, lọc event và đưa job vào queue.

**Không ký lại JSON đã parse rồi `JSON.stringify`**: thứ tự trường, khoảng trắng hoặc encoding có thể thay đổi, làm chữ ký tính được không khớp. So sánh digest bằng `timingSafeEqual` hoặc cơ chế tương đương, không dùng so sánh chuỗi đơn giản.

### 9.2. Ví dụ Node.js: xác minh và lọc ngay tại receiver

Đây là **mẫu logic thử nghiệm**, sử dụng Node.js có sẵn `node:http` và `node:crypto`. Không cần thêm thư viện. Mẫu chỉ in kết quả và trả HTTP response, **không tự triển khai queue/Jenkins**.

```javascript
import { createServer } from "node:http";
import { createHmac, timingSafeEqual } from "node:crypto";

const SECRET = process.env.BITBUCKET_WEBHOOK_SECRET;
const PORT = Number(process.env.PORT ?? 3000);
const EXPECTED_REPO = "commerce-team/payment-api";
const MAX_BODY_BYTES = 300 * 1024; // Giới hạn của receiver ví dụ.

if (!SECRET) {
  throw new Error("BITBUCKET_WEBHOOK_SECRET is required");
}

function validSignature(rawBody, supplied) {
  if (typeof supplied !== "string") return false;

  // Ví dụ chấp nhận SHA-256 theo cơ chế Bitbucket hiện hành.
  const match = /^sha256=([a-f0-9]{64})$/i.exec(supplied.trim());
  if (!match) return false;

  const actual = Buffer.from(match[1], "hex");
  const expected = createHmac("sha256", SECRET).update(rawBody).digest();

  return actual.length === expected.length &&
    timingSafeEqual(actual, expected);
}

createServer(async (req, res) => {
  if (req.method !== "POST" || req.url !== "/hooks/bitbucket") {
    res.writeHead(404).end();
    return;
  }

  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) {
      res.writeHead(413).end();
      return;
    }
    chunks.push(chunk);
  }

  const rawBody = Buffer.concat(chunks);

  if (!validSignature(rawBody, req.headers["x-hub-signature"])) {
    res.writeHead(401).end();
    return;
  }

  let payload;
  try {
    payload = JSON.parse(rawBody.toString("utf8"));
  } catch {
    res.writeHead(400).end();
    return;
  }

  const event = req.headers["x-event-key"];
  const isExpectedRepo = payload.repository?.full_name === EXPECTED_REPO;

  if (!isExpectedRepo || event !== "repo:push") {
    res.writeHead(204).end();
    return;
  }

  const changes = Array.isArray(payload.push?.changes)
    ? payload.push.changes : [];

  const mainPush = changes.some(
    change => change.new?.type === "branch" &&
              change.new?.name === "main"
  );

  if (!mainPush) {
    res.writeHead(204).end();
    return;
  }

  const hashes = changes
    .filter(change => change.new?.name === "main")
    .map(change => change.new?.target?.hash)
    .filter(Boolean);

  // Demo: chỉ ghi metadata tối thiểu, không chạy build production.
  console.log({
    event,
    hook: req.headers["x-hook-uuid"],
    request: req.headers["x-request-uuid"],
    hashes
  });
  res.writeHead(202).end();
}).listen(PORT);
```

**Giới hạn của ví dụ:**

- Mã minh họa cách **verify trước, filter sau**; chưa có durable queue, deduplication, rate limiting, metrics, shutdown handling hoặc kiểm soát quyền gọi Jenkins.
- Lệnh `console.log` không phải là xử lý nghiệp vụ đáng tin cậy. Khi thực tế cần trigger CI, phải **ghi công việc vào queue bền vững trước khi trả 2xx**, tránh xác nhận thành công rồi mất sự kiện.
- HTTPS nên được kết thúc tại reverse proxy/gateway đáng tin cậy; không mở trực tiếp HTTP receiver thử nghiệm ra Internet.
- Mẫu chỉ hỗ trợ `sha256` hiện hành. Nếu Bitbucket đổi thuật toán theo tài liệu, cập nhật chính sách và implementation có kiểm thử thay vì chấp nhận mọi thuật toán tùy ý từ request.
- Mặc dù Bitbucket có giới hạn payload riêng, receiver vẫn phải đặt ngưỡng body an toàn và xử lý request bất thường.
- Dùng secret riêng cho mỗi webhook hoặc nhóm webhook theo chính sách; không dùng một secret toàn tổ chức nếu không cần.

### 9.3. Kiểm thử xác minh HMAC

Atlassian công bố một bộ dữ liệu kiểm thử:

```text
Secret:    It's a Secret to Everybody
Payload:   Hello World!
Method:    sha256
Expected:  sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9
```

Đây là **test vector công khai** để kiểm tra code HMAC, **không dùng làm secret thật**. Trong hệ thống thật, secret phải có entropy cao và không xuất hiện ở source/log.

Kiểm thử các trường hợp:

- Chữ ký hợp lệ → cho qua lớp xác thực.
- Thiếu `X-Hub-Signature` → HTTP 401/403.
- Digest sai, độ dài sai hoặc thuật toán không được hỗ trợ → từ chối.
- Body bị thay đổi dù chỉ một ký tự → chữ ký không còn đúng.
- Chữ ký hợp lệ nhưng event không nằm trong allowlist → bỏ qua có kiểm soát.
- Chữ ký hợp lệ nhưng repo/branch ngoài scope → không trigger CI.

## 10. Lọc sự kiện trong receiver: không xử lý mọi webhook như nhau

Sau xác thực, sử dụng cấu trúc **allowlist** cho event, repository, branch và thao tác được phép.

### 10.1. Trình tự bộ lọc gợi ý

```text
Raw HTTP request
      │
      ▼
Kiểm tra HTTPS/gateway và giới hạn kích thước
      │
      ▼
Xác minh HMAC X-Hub-Signature
      │
      ▼
Đọc X-Event-Key và parse JSON
      │
      ▼
Kiểm tra repository UUID/full_name theo allowlist
      │
      ▼
Kiểm tra branch / PR destination / trạng thái
      │
      ▼
Dedup delivery và kiểm tra quyền job
      │
      ▼
Đưa vào queue bền vững
      │
      ▼
Trả 2xx nhanh
```

Không nên gọi Jenkins trước khi đã chắc chắn repo/branch đúng, vì webhook có thể bao gồm thông tin ngoài phạm vi người tiêu thụ thực sự cần.

### 10.2. Lọc push khi một payload có nhiều thay đổi

Một lần push có thể làm thay đổi nhiều ref. Đừng chỉ xét phần tử đầu:

```javascript
const changes = Array.isArray(body.push?.changes)
  ? body.push.changes : [];

const relevant = changes.filter(c =>
  c.new?.type === "branch" &&
  c.new?.name === "main"
);

if (relevant.length === 0) {
  // Không phải push vào nhánh main cần xử lý.
}
```

Nếu workflow còn phải xử lý **xóa nhánh**, cần thiết kế nhánh logic riêng cho `old` tồn tại và `new === null`. Không trộn xóa branch với “commit mới vào main”.

### 10.3. Lọc PR merge theo destination

```javascript
const matched =
  eventKey === "pullrequest:fulfilled" &&
  body.repository?.full_name === "commerce-team/payment-api" &&
  body.pullrequest?.destination?.branch?.name === "release/2.1";

if (matched) {
  // Đưa release notification vào queue sau khi xác minh HMAC.
}
```

`pullrequest:fulfilled` chỉ báo PR đã merge; nếu cần **triển khai** thì receiver phải đối soát thêm trạng thái commit, quyền và chính sách release. Không suy ra rằng một PR merge vào `release/2.1` luôn được deploy production ngay.

### 10.4. Nếu muốn lọc theo đường dẫn file, tác giả hoặc labels?

Webhook trigger list **không phải ngôn ngữ truy vấn tùy ý**. Khi điều kiện nằm ngoài event keys/branch, receiver có thể:

1. Đọc những thông tin thực sự có trong payload.
2. Nếu chưa đủ, gọi Bitbucket Cloud REST API để lấy PR/commit/diff với credential chỉ có quyền cần thiết.
3. Đối chiếu với điều kiện nghiệp vụ.
4. Chỉ tạo tác vụ khi điều kiện được xác nhận.

**Ví dụ:** “Chỉ chạy security scan khi PR đụng `infra/terraform/`” có thể cần lấy danh sách file từ PR/commit API. Đừng đoán rằng một trường JSON `changed_files` luôn tồn tại trong mọi payload webhook.

## 11. Delivery, retry và idempotency

Webhook là HTTP notification, không phải transaction đồng bộ với hệ thống nhận. Receiver phải sẵn sàng cho **delivery lặp**, chậm hoặc lỗi mạng.

### 11.1. Thời gian phản hồi và retry

Theo tài liệu **Troubleshoot webhooks** của Atlassian:

- Nếu receiver không phản hồi trong khoảng **10 giây**, request có thể bị đánh dấu **TIMEOUT**.
- Với response **HTTP 500–599**, Bitbucket tự thử gửi lại tối đa **hai lần nữa**.
- Header `X-Attempt-Number` và Request history giúp xem số lần gửi.
- Nếu không kết nối được, giao diện có thể hiển thị **NETWORK ERROR**.

Không dựa vào giả định mọi loại lỗi `4xx`, mọi timeout và mọi gián đoạn đều chắc chắn được retry. Nếu việc không mất event là yêu cầu bắt buộc, cần có **đối soát** hoặc quy trình khôi phục ngoài webhook.

### 11.2. Trả 2xx khi nào?

| Hành vi receiver | Hệ quả | Đánh giá |
| --- | --- | --- |
| Trả 2xx ngay trước khi lưu sự kiện | Có thể mất công việc khi process chết | **Không an toàn** cho quy trình quan trọng |
| Xử lý build dài rồi mới trả response | Dễ timeout, có thể phát sinh delivery trùng | Không khuyến nghị |
| Xác minh HMAC, lọc, lưu queue bền vững rồi trả 2xx | Giảm timeout và tránh mất việc sau ACK | **Khuyến nghị** |
| Trả 5xx nếu queue/bộ lưu sự kiện không khả dụng | Có thể kích hoạt retry theo quy tắc Bitbucket | Phù hợp khi không thể nhận an toàn |
| Trả 2xx/204 cho event hợp lệ nhưng ngoài phạm vi | Không tạo job không cần thiết | Phù hợp khi đã xác thực và lọc rõ |

Một webhook receiver tốt **không chờ Jenkins chạy hết suite test** mới trả phản hồi; việc build được thực hiện bất đồng bộ bởi worker/CI sau khi event đã được lưu nhận bền vững.

### 11.3. Thiết kế idempotency

Ví dụ khóa theo delivery:

```text
webhook_uuid + request_uuid + event_key
```

Sau khi xác minh chữ ký, có thể dùng metadata này để nhận diện một delivery đã xử lý. Tuy nhiên, một nghiệp vụ có thể phát lại bằng **request khác**, hoặc cùng thay đổi tạo request từ hai webhook (repo và workspace). Với hoạt động quan trọng, nên có thêm khóa idempotency **nghiệp vụ** như:

```text
repository + event_type + commit_sha + workflow_name
```

Hoặc với PR merged:

```text
repository + pull_request_id + destination_branch + merged_commit_sha
```

Chọn khóa dựa trên payload và trạng thái thật, không giả định một header luôn duy nhất cho mọi biểu diễn của một sự kiện nghiệp vụ. Lưu kết quả xử lý đủ lâu để chịu được retry và thao tác phát lại.

### 11.4. Không giả định thứ tự tuyệt đối

Một lần push mới có thể đến receiver trước khi job từ lần push cũ kết thúc. Với build và deploy, cần cơ chế:

- Kiểm tra commit SHA tại thời điểm làm việc.
- Gán build theo SHA cụ thể, không chỉ tên branch.
- Hủy hoặc đánh dấu obsolete job cũ khi chính sách cho phép.
- Với release, xác nhận HEAD/commit được duyệt vẫn là phiên bản cần deploy.

Webhook chỉ nói một event **đã xảy ra**; nó không đảm bảo đó vẫn là trạng thái mới nhất khi worker bắt đầu chạy.

## 12. Giới hạn kích thước, mạng và bảo mật

### 12.1. Payload tối đa 256 KB

Atlassian ghi nhận webhook payload Bitbucket Cloud có giới hạn **256 KB**. Nếu event payload quá lớn, webhook có thể **không được kích hoạt** mà không có thông báo lỗi rõ ràng trong một số trường hợp.

Điều này có thể xảy ra khi một push chứa nội dung commit message hoặc metadata quá lớn. Thiết kế tiếp nhận không nên phụ thuộc vào việc webhook luôn chứa toàn bộ dữ liệu commit; dùng Bitbucket API lấy thêm dữ liệu theo SHA khi cần.

### 12.2. IP allowlist chỉ là lớp bổ sung

Bạn có thể cần allowlist địa chỉ IP phát webhook của Bitbucket Cloud trong firewall/reverse proxy. Dùng **dải IP chính thức hiện hành** từ Atlassian, tránh sao chép danh sách cũ vào mã.

Tuy nhiên, **địa chỉ IP không thay thế chữ ký HMAC**: mạng có thể thay đổi, gateway có thể làm khác địa chỉ nguồn được nhìn thấy, và một số cấu hình mở rộng sẽ cần quy tắc riêng. Thiết kế tốt dùng TLS, HMAC, giới hạn network và authorization cho hành động phía sau.

### 12.3. Không vô hiệu hóa TLS verification cho production

Tùy chọn **Skip certificate verification** có thể giúp một số môi trường thử nghiệm dùng self-signed certificate, nhưng Atlassian cảnh báo giảm khả năng xác định server nhận thực sự. Trong môi trường có dữ liệu nhạy cảm, **không nên bật** tùy chọn này. Hãy dùng certificate hợp lệ và endpoint HTTPS được giám sát.

### 12.4. Bảo vệ secret và dữ liệu

- Secret phải đủ ngẫu nhiên, lưu trong secret store, chỉ app receiver được đọc.
- Không nhúng secret vào URL, query string, commit, file cấu hình công khai hoặc screenshot.
- Nếu thay secret, cập nhật receiver phối hợp với webhook theo kế hoạch cutover; tránh để hai phía dùng giá trị khác nhau.
- Hạn chế quyền admin được sửa URL webhook: URL nhận có thể là một điểm rò rỉ metadata về repository.
- Không ghi nguyên request body hoặc header HMAC vào log ứng dụng thông thường; log chỉ event key, repo, SHA, delivery/request ID và status cần thiết.
- Không cho payload chưa xác thực quyết định tên job Jenkins, shell command hoặc URL gọi bên ngoài.
- Không chạy code tự nhận từ event mà không kiểm tra repo/branch/permissions.

## 13. Kiểm thử webhook đúng phạm vi

Sau khi tạo webhook ở repo sandbox:

### 13.1. Bài thử repo push

1. Bật **Request history** ở webhook.
2. Tạo một commit vô hại trên `feature/webhook-test` và push vào repository sandbox.
3. Kiểm tra event `repo:push` có xuất hiện trong Request history.
4. Xác minh receiver trả **2xx/204** và **không kích hoạt main CI** vì branch không khớp.
5. Tạo commit vào nhánh sandbox được chỉ định là target, ví dụ `main` của repo thử nghiệm, nếu được phép.
6. Kiểm tra receiver nhận event, lọc đúng repo/branch và tạo **một job** có SHA tương ứng.
7. Lặp một delivery đã có bằng cơ chế thử nghiệm có kiểm soát để kiểm tra idempotency.

Không thực hiện push trực tiếp lên `main` production để kiểm thử. Branch restrictions có thể chặn direct push; không yêu cầu nới rule production cho bài tập.

### 13.2. Bài thử PR merged

1. Tạo PR trong repository sandbox với destination `release/training`.
2. Cấu hình webhook nhận `pullrequest:fulfilled`.
3. Tạo và merge PR theo quyền/chính sách sandbox.
4. Kiểm tra event header `X-Event-Key` có đúng `pullrequest:fulfilled`.
5. Xác minh receiver đọc đúng `pullrequest.destination.branch.name`.
6. Thử PR khác merge vào `develop`, đảm bảo không kích hoạt workflow release nếu filter chỉ cho `release/training`.
7. Kiểm tra trường hợp PR bị decline: không xử lý như merged.

### 13.3. Ma trận kiểm thử

| ID | Hành động | Webhook có gửi? | Receiver có tạo job? |
| --- | --- | --- | --- |
| T1 | Push `feature/*`, đăng ký `repo:push` | Có | Không, nếu job chỉ dành cho main |
| T2 | Push `main`, đăng ký `repo:push` | Có | Có, khi HMAC và repo hợp lệ |
| T3 | Thêm comment PR, webhook chỉ đăng ký push | Không vì trigger không khớp | Không |
| T4 | PR được tạo, webhook đăng ký `pullrequest:created` | Có | Có nếu workflow cần |
| T5 | PR được merge, webhook đăng ký `pullrequest:fulfilled` | Có | Có nếu destination khớp |
| T6 | PR bị decline, webhook chỉ đăng ký merged | Không vì trigger không khớp | Không |
| T7 | Gửi HTTP POST giả với `X-Event-Key` nhưng không có HMAC hợp lệ | Không phải delivery Bitbucket hợp lệ | **Không** |
| T8 | Delivery hợp lệ được gửi lại | Có thể có retry | Không tạo job trùng |
| T9 | Bitbucket gửi event hợp lệ của repo khác qua workspace webhook | Có | Không nếu repo ngoài allowlist |
| T10 | Receiver timeout hoặc trả 503 | Có log lỗi; 5xx có retry | Không mất job sau ACK sai |
| T11 | Webhook `Active=false` | Không phát event mới theo cấu hình | Không |
| T12 | Payload vượt giới hạn nền tảng | Có thể không gửi được | Cần cơ chế đối soát nếu quan trọng |

**Chỉ đánh dấu PASS khi đã quan sát bằng chứng** ở cả Bitbucket Request history và receiver/queue. Không kết luận trigger “không chạy” chỉ vì hệ thống tiêu thụ không tạo job: có thể request đã tới rồi bị lọc đúng.

## 14. Xem Request history và xử lý lỗi giao nhận

Bitbucket Cloud cung cấp màn hình theo dõi delivery:

1. Mở **Repository settings → Webhooks**.
2. Tại webhook muốn kiểm tra, chọn **View requests**.
3. Nếu chưa bật lịch sử, chọn **Enable history**.
4. Kích hoạt một sự kiện thử **sau khi bật history**.
5. Chọn **Load new requests** để tải request mới.
6. Mở **View details** để xem event, request/response headers, body (theo quyền) và các lần thử gửi.

### 14.1. Diễn giải các trạng thái

| Trạng thái | Diễn giải thường gặp | Hướng điều tra |
| --- | --- | --- |
| `200`, `202`, `204` | Receiver đã trả mã thành công/chấp nhận | Kiểm tra queue và workflow thực sự được xử lý |
| `400` | Body/định dạng không hợp lệ tại receiver | Kiểm tra schema, content type và parser |
| `401`/`403` | Xác thực hoặc quyền từ chối | Kiểm tra secret, HMAC, gateway auth |
| `404` | URL route sai hoặc endpoint không tồn tại | Kiểm tra path và cấu hình reverse proxy |
| `429` | Receiver quá tải/rate limit | Kiểm tra backpressure và kế hoạch retry riêng |
| `500`–`599` | Server lỗi | Bitbucket có thể tự thử thêm tối đa hai lần |
| `TIMEOUT` | Không nhận response trong thời gian giới hạn | Kiểm tra network, xử lý quá lâu trước ACK |
| `NETWORK ERROR` | Không kết nối được tới URL | DNS, firewall, TLS, IP allowlist |

### 14.2. Phân biệt “không phát” và “phát nhưng không xử lý”

**Không có entry trong Request history:**

- History có được bật trước sự kiện chưa?
- Webhook có `Active=true` không?
- Có chọn đúng event key không?
- Sự kiện có thuộc repo/workspace subject không?
- Payload có vượt giới hạn 256 KB không?
- Có xảy ra hành động thật sau khi webhook được lưu không?

**Có entry, HTTP 2xx nhưng không có job:**

- Receiver lọc đúng nhánh nên bỏ qua?
- Receiver đã ACK trước khi enqueue và bị lỗi sau đó?
- Job bị dedup do đã xử lý?
- Có sai tên queue hoặc Jenkins job?
- Event key/payload schema có đúng với parser không?

**Có entry, HTTP 5xx hoặc TIMEOUT:**

- Receiver có chạy tác vụ nặng trước khi trả response?
- Queue hoặc hệ thống phụ thuộc đang không khả dụng?
- TLS/network có lỗi?
- Có sử dụng request body quá lớn hoặc xử lý JSON bất thường?
- Cần kiểm tra X-Attempt-Number và log theo request ID để phát hiện trùng.

## 15. Tình huống xuyên suốt: chỉ chạy Jenkins khi `payment-api/main` được push

### 15.1. Bối cảnh

Nhóm có ba repository:

```text
Workspace: commerce-team
├── payment-api
│   ├── main
│   ├── develop
│   └── feature/*
├── payment-worker
└── storefront-web
```

Yêu cầu:

- Chạy Jenkins `payment-api-main-ci` khi có push làm cập nhật `main` của `payment-api`.
- Không chạy job này cho `feature/*`, `develop` hoặc repository khác.
- Không kích hoạt từ PR comment, approvals hoặc build status events.
- Không để request giả từ Internet kích hoạt Jenkins.
- Không chạy job trùng do webhook retry.

### 15.2. Thiết kế

| Lớp | Quyết định |
| --- | --- |
| Subject | Repository `commerce-team/payment-api` |
| Trigger | Duy nhất `repo:push` |
| Receiver URL | `https://hooks.example.test/bitbucket/payment-api` |
| Authentication | HMAC `X-Hub-Signature` với secret riêng |
| Filter repo | Đối chiếu full_name/UUID với allowlist |
| Filter branch | `push.changes` có `new.type=branch`, `new.name=main` |
| Event identity | X-Hook-UUID/X-Request-UUID và SHA sau khi verify |
| Enqueue | Lưu job bền vững trước HTTP 202 |
| Worker | Gọi Jenkins bằng credential tối thiểu và SHA cụ thể |
| Audit | Request history, queue metrics, Jenkins build log |
| Owner | Platform CI, có người thay thế |

### 15.3. Các bước triển khai

1. Repository Admin tạo webhook với Title rõ ràng và chỉ chọn Repository push.
2. Secret được lưu ở receiver, không ghi trong Git hoặc URL.
3. Receiver xác minh raw-body HMAC.
4. Receiver đọc `repo:push`, repository, thay đổi branch.
5. Push `feature/payment-timeout` được ghi nhận nhưng **không** tạo Jenkins job `payment-api-main-ci`.
6. Push `main` hợp lệ được enqueue cho commit SHA tương ứng.
7. Nếu Bitbucket gửi lại cùng request, dedup không tạo job trùng.
8. Jenkins chạy CI; build status và kết quả test được công bố về commit theo cách tích hợp đã phê duyệt.
9. Nhóm đối chiếu Request history với job ID.
10. Nếu không có job trong khi có push mới, phân tích lớp phát/sender, receiver, filter và queue thay vì lập tức thêm mọi trigger.

### 15.4. Kết quả mong đợi

- Webhook ở đúng **repository**.
- Danh sách trigger ngắn, chỉ có `repo:push`.
- Không có CI dư thừa do push vào branch khác.
- Không có đường kích hoạt job từ request thiếu HMAC.
- Job tham chiếu tới commit SHA chính xác, có chống trùng.
- Có thể chẩn đoán được lỗi mà không xem secret.
- Không cần cấp quyền push vào `main` để webhook hoạt động; push/merge vẫn chịu branch restrictions và policy của nhóm.

## 16. Tình huống thứ hai: thông báo khi PR merge vào nhánh release

Yêu cầu: nhóm release muốn được thông báo khi PR của `payment-api` **đã merge** vào bất kỳ branch `release/*`.

**Thiết kế:**

- Subject: repository `payment-api`.
- Trigger: `pullrequest:fulfilled`.
- Receiver filter: `pullrequest.destination.branch.name` bắt đầu bằng `release/`.
- Hành động: tạo release notification có PR ID, destination và commit liên quan.
- Không gửi thông báo khi PR mới được tạo, được approve hoặc bị decline.
- Không coi notification này là một lệnh production deployment nếu chưa có approval và hệ thống phát hành riêng.

Đoạn kiểm tra minh họa:

```javascript
const isReleaseMerge =
  eventKey === "pullrequest:fulfilled" &&
  payload.repository?.full_name === "commerce-team/payment-api" &&
  payload.pullrequest?.destination?.branch?.name?.startsWith("release/");

if (isReleaseMerge) {
  // Đưa một notification có idempotency key vào queue.
}
```

Nếu cần phân biệt nhánh `release/2.1` với `release/2.2`, lọc tên chính xác hoặc mẫu đã được đội đồng thuận. Không xây dựng lệnh shell từ tên branch chưa được kiểm tra.

## 17. Checklist quản trị và bảo trì webhook

### Trước khi tạo

- [ ] Đã xác định **người sở hữu** integration và hệ thống receiver.
- [ ] Chọn subject nhỏ nhất đáp ứng mục tiêu (ưu tiên repository nếu chỉ một repo).
- [ ] Chọn đúng event keys, tránh đánh dấu tất cả.
- [ ] Ghi rõ điều kiện lọc thêm: repo, branch, destination PR, loại thao tác.
- [ ] Endpoint HTTPS có TLS certificate hợp lệ, route công khai có kiểm soát.
- [ ] Có Secret ngẫu nhiên và nơi lưu Secret an toàn.
- [ ] Có kế hoạch retry, dedup, queue, timeout và observability.

### Khi cấu hình

- [ ] Title, URL và quyền Admin đúng repository/workspace.
- [ ] Chỉ các triggers được yêu cầu được chọn.
- [ ] Active được đặt theo kế hoạch triển khai.
- [ ] Không bật Skip certificate verification trên production.
- [ ] Secret được cấu hình ở cả sender và receiver, không bị lộ trong file/log.
- [ ] Không vượt số webhook tối đa, không tạo bản cấu hình trùng.
- [ ] Có giới hạn body và xử lý JSON lỗi tại receiver.

### Sau khi tạo

- [ ] Bật Request history rồi kích hoạt event thử.
- [ ] Quan sát X-Event-Key, HTTP status và Request details.
- [ ] Thử sự kiện **đúng** và **ngoài phạm vi**.
- [ ] Test chữ ký sai bị từ chối trước khi tạo job.
- [ ] Test retry không tạo hành động trùng.
- [ ] Trả phản hồi nhanh sau enqueue bền vững.
- [ ] Có log/metrics theo webhook ID và request ID.
- [ ] Có thể xác minh job CI theo SHA/PR ID.
- [ ] Có kế hoạch cập nhật secret và xử lý khi chủ sở hữu nghỉ việc.
- [ ] Định kỳ rà event list, webhook không dùng, URL và phạm vi quyền.

**Tiêu chí hoàn tất:** webhook phát đúng loại event từ đúng subject; receiver chỉ xử lý đúng repo/nhánh/PR sau xác thực; có log và hành vi an toàn khi request bị lặp hoặc lỗi.

## 18. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Thiết kế cấu hình webhook theo nhu cầu

Cho các yêu cầu, hãy chọn **subject**, **triggers**, **lọc receiver** và **action**:

| Yêu cầu | Cấu hình khuyến nghị |
| --- | --- |
| Chạy test khi có push vào main của một repo | Repo + `repo:push` + lọc main |
| Thông báo PR được tạo | Repo + `pullrequest:created` |
| Chỉ báo khi PR merge vào release | Repo + `pullrequest:fulfilled` + lọc destination `release/*` |
| Audit merge ở mọi repo trong workspace | Workspace + `pullrequest:fulfilled` + phân tuyến repo |
| Theo dõi approval PR | Repo + `pullrequest:approved` và `pullrequest:unapproved` |
| Đồng bộ status CI thay đổi | Repo + `repo:commit_status_created/updated` theo key thực, tránh vòng lặp |

**Yêu cầu giải thích:** Vì sao lựa chọn “all events ở all repositories” thường không phù hợp cho job Jenkins đơn lẻ?

### Bài B — Tạo webhook sandbox

1. Mở repository sandbox mà bạn có quyền Repository Admin.
2. Vào **Repository settings → Workflow → Webhooks → Add webhook**.
3. Đặt Title `training-main-webhook`.
4. Chọn endpoint HTTPS sandbox do bạn/nhóm kiểm soát.
5. Tạo Secret và lưu qua secret manager, không chụp màn hình secret.
6. Chỉ chọn `Repository push`, giữ Active theo kế hoạch.
7. Save, bật View requests → Enable history.
8. Tạo push thử vào một feature branch, quan sát delivery.
9. Xác nhận receiver không chạy main CI.
10. Với một nhánh được phép dùng để test như `main` trong sandbox, xác nhận filter hoạt động.
11. Ghi các thông tin không nhạy cảm: event key, status HTTP, request ID và kết quả filter.

### Bài C — Phân tích payload

Giả sử nhận:

```json
{
  "repository": {
    "full_name": "commerce-team/payment-api"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/cache",
          "target": { "hash": "aaa111" }
        }
      },
      {
        "new": {
          "type": "branch",
          "name": "main",
          "target": { "hash": "bbb222" }
        }
      }
    ]
  }
}
```

Header:

```text
X-Event-Key: repo:push
```

Câu hỏi:

1. Nếu chỉ dùng `changes[0]`, receiver có bỏ sót push vào main không?
2. Có nên trigger Jenkins build theo `aaa111` hay `bbb222`?
3. Nếu payload được gửi lại, làm sao tránh job trùng?
4. Cần làm gì nếu request không có chữ ký HMAC hợp lệ?

**Đáp án gợi ý:** Duyệt mọi `push.changes`; chọn thay đổi `main` với SHA `bbb222`; áp idempotency; từ chối request không qua xác minh HMAC.

### Bài D — Sự cố sau khi cấu hình

Webhook đã được tạo, một PR được merge nhưng receiver không nhận thông báo. Hãy kiểm tra:

- Có chọn `pullrequest:fulfilled` thay vì chỉ `repo:push` không?
- Webhook có đang Active?
- PR thuộc repository/workspace của webhook không?
- History đã được bật trước khi merge chưa?
- Có Request log với status HTTP hay TIMEOUT/NETWORK ERROR không?
- Endpoint HTTPS và firewall có chặn request không?
- Receiver có vô tình lọc nhầm destination branch?
- HMAC secret hai phía có khớp không?

### Câu hỏi tự đánh giá

1. Ba thành phần cơ bản của webhook trong Bitbucket Cloud là gì?
2. Tại sao webhook ở repository thường phù hợp hơn webhook ở workspace cho một job chỉ phục vụ một repo?
3. Trigger mặc định khi tạo repo webhook là gì?
4. Có thể trực tiếp chọn “chỉ nhánh main” ở danh sách event keys không? Nếu không, phải làm gì?
5. Khác nhau giữa `pullrequest:created` và `pullrequest:fulfilled`?
6. Vì sao `pullrequest:fulfilled` phù hợp cho thông báo **sau merge**?
7. Một webhook có thể chọn nhiều event keys không?
8. `X-Event-Key` và `X-Hub-Signature` có vai trò khác nhau thế nào?
9. Tại sao phải tính HMAC trên raw body?
10. `X-Request-UUID` dùng để hỗ trợ gì, có tự đảm bảo an toàn/idempotency không?
11. Khi payload `push.changes` có nhiều phần tử, cần xử lý ra sao?
12. Khi branch bị xóa, vì sao `change.new` có thể gây lỗi nếu code không kiểm tra null?
13. Bitbucket phản ứng ra sao với HTTP 5xx từ receiver?
14. Vì sao receiver nên ACK sau khi enqueue thay vì chờ Jenkins build xong?
15. Nếu webhook Request history có 202 nhưng Jenkins không chạy, cần kiểm tra lớp nào?
16. Tại sao không nên bật Skip certificate verification trong production?
17. Những nguyên nhân nào khiến một event không xuất hiện ở Request history dù người dùng nói đã thao tác?
18. Vì sao Code review/merge checks không được thay thế bằng một webhook tự động?

**Tiêu chí đạt:** Người học tạo được webhook cấp repository trên sandbox, chỉ đăng ký event cần thiết, đọc request payload/headers, lọc đúng repo/nhánh/PR, nêu được cách xác minh HMAC và xử lý retry/idempotency.

## 19. Tài liệu tham khảo chính thức

Nguồn được dùng để đối chiếu hành vi **Bitbucket Cloud**:

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud Webhooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Repository hooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Workspace hooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Webhook fails without an error message — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/)
- [Bitbucket Cloud IP addresses — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud Python sample to verify webhook signature — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/)
- [Node.js crypto — HMAC and timingSafeEqual](https://nodejs.org/api/crypto.html)

**Ghi nhớ:** Webhook hiệu quả không phải webhook nhận nhiều sự kiện nhất. Đó là webhook có **subject đúng**, **trigger đủ dùng**, **endpoint HTTPS an toàn**, **HMAC được xác minh trên raw body**, **lọc đúng repo/branch/PR**, **xử lý trùng và retry**, đồng thời có **Request history** để đối chiếu. Những điều kiện này giúp tự động hóa trên Bitbucket Cloud chính xác, tiết kiệm tài nguyên và không làm suy yếu quyền/merge checks hiện hành.
