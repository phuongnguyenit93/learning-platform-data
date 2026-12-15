# Đọc cấu trúc payload, loại sự kiện và định danh tài nguyên trong Bitbucket Webhook

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết luồng gửi webhook Bitbucket Cloud bằng **HTTP POST**: URL nhận, HTTP headers và nội dung **JSON payload**.
2. Phân biệt **event key**, **hook UUID**, **request UUID** và các định danh nghiệp vụ như **repository UUID, pull request ID, branch name, commit SHA, actor UUID**.
3. Đọc và giải thích dữ liệu của sự kiện `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled`, approval, comment và build status.
4. Xử lý hợp lệ những trường **không có, `null`, array rỗng, dữ liệu bị cắt (`truncated`)** hoặc thay đổi theo phiên bản; không giả định một push chỉ cập nhật một nhánh.
5. Xác minh nguồn webhook qua **HMAC signature trên raw request body**, phân loại event trước khi xử lý và áp dụng **idempotency** khi retry.
6. Dùng dữ liệu đã xác thực để liên kết repository Git, branch, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và quy trình phát hành một cách có kiểm soát.
7. Kiểm tra webhook bằng lịch sử request và payload sandbox, chẩn đoán các lỗi cấu trúc, quyền, bảo mật và định danh.

Bài thuộc chương **Webhook** của mô-đun **COLLABORATION_BITBUCKET**. Trong Bitbucket, workspace, repository, branch và pull request là nguồn các sự kiện cộng tác; hệ thống ngoài có thể dùng webhook để thông báo nhóm, đồng bộ Jira, cập nhật dashboard hoặc khởi chạy CI/CD. Nhưng nhận được HTTP request **không đủ để kết luận một thay đổi đã review, merge, test hay deploy thành công**: điều đó phụ thuộc **loại sự kiện, đối tượng được định danh và bằng chứng kiểm tra**.

> **Phạm vi:** Tập trung vào **repository webhooks của Bitbucket Cloud** và REST API liên quan. Webhook của Forge, Connect, Bitbucket Data Center hoặc công cụ tích hợp ngoài có thể dùng tên event, cấu trúc hoặc cơ chế xác thực khác. Ví dụ JSON bên dưới **rút gọn để dạy cách đọc**, không phải toàn bộ schema bắt buộc; URL, UUID, SHA, tài khoản và các trạng thái đều là dữ liệu giả định.

## 1. Webhook truyền thông tin như thế nào?

Webhook là cơ chế **thông báo theo sự kiện**: bạn đăng ký URL nhận và những sự kiện cần nghe; khi có sự kiện tương ứng, Bitbucket Cloud gửi HTTP POST chứa dữ liệu mô tả sự kiện.

Ví dụ: nhóm Checkout muốn gửi thông báo vào một hệ thống review nội bộ khi PR mới được tạo, hoặc gửi tín hiệu đến CI khi có push vào feature branch.

```mermaid
flowchart LR
    A["Bitbucket Cloud<br/>repo / PR / review"] --> B["Webhook subscription<br/>URL + event keys + secret"]
    B -- "HTTP POST headers + JSON" --> C["Webhook receiver"]
    C --> D{"Xác minh HMAC<br/>và phân loại event"}
    D -- "Không hợp lệ" --> E["Từ chối + ghi log an toàn"]
    D -- "Hợp lệ" --> F["Kiểm tra repo/nhánh/PR<br/>và chống trùng"]
    F --> G["Queue / CI / thông báo / audit"]
    G --> H["Kiểm chứng trạng thái<br/>qua API và CI/CD"]
```

Một webhook subscription thường gồm:

| Thành phần | Ví dụ | Chức năng |
| --- | --- | --- |
| **Subject** | Repository `acme-lab/checkout-api` | Nguồn phát sự kiện mà cấu hình webhook theo dõi. |
| **URL** | `https://hooks.example.internal/bitbucket` | HTTPS endpoint tiếp nhận. URL giả định; endpoint phải có thể được Bitbucket truy cập. |
| **Event keys** | `repo:push`, `pullrequest:created` | Tập sự kiện cần gửi. |
| **Secret** | Bí mật ngẫu nhiên, giữ trong secret manager | Dùng để xác minh HMAC của nội dung request. |
| **Active status** | Bật/tắt | Điều khiển subscription có gửi sự kiện hay không. |

**Webhook không phải bản sao toàn bộ repository** và không thay cho REST API khi cần lấy dữ liệu hiện tại. Payload là **một ảnh chụp sự kiện ở thời điểm phát**, có thể thiếu dữ liệu, bị giới hạn hoặc đến trễ.

### 1.1. Push, PR và deployment không tương đương

- `repo:push`: một hoặc nhiều Git refs được đẩy/cập nhật; **không đồng nghĩa PR đã merge**.
- `pullrequest:created`: PR được tạo; **chưa chứng minh đã review hay test**.
- `pullrequest:approved`: một hành động phê duyệt; **chưa chứng minh tất cả merge checks đạt**.
- `pullrequest:fulfilled`: PR đã được merge trong Bitbucket; **không chứng minh production đã cập nhật**.
- `repo:commit_status_updated`: trạng thái build/status của commit được cập nhật; **không phải webhook deployment tổng quát**.
- `pipeline:span_created`: sự kiện OpenTelemetry traces của Pipelines khi được hỗ trợ/cấu hình, **không có cùng schema** với `repo:push`.

Vì một hành động người dùng có thể tạo **nhiều sự kiện**, hệ thống nhận phải thiết kế độc lập cho từng event type và không dựa vào thứ tự tuyệt đối giữa chúng.

## 2. Bóc tách một HTTP webhook request

Yêu cầu thực tế có **hai phần logic**:

1. **HTTP headers** — mô tả event key, webhook subscription, request, số lần thử và chữ ký.
2. **JSON body** — chứa dữ liệu nghiệp vụ như `actor`, `repository`, `push` hoặc `pullrequest`.

Ví dụ minh họa:

```http
POST /bitbucket/webhook HTTP/1.1
Host: hooks.example.internal
Content-Type: application/json
X-Event-Key: repo:push
X-Hook-UUID: {11111111-1111-4111-8111-111111111111}
X-Request-UUID: {22222222-2222-4222-8222-222222222222}
X-Attempt-Number: 1
X-Hub-Signature: sha256=<digest-hex-duoc-tinh-tu-raw-body>

{"actor": {"uuid": "{...}"},
 "repository": {"uuid": "{...}", "full_name": "acme-lab/checkout-api"},
 "push": {"changes": []}}
```

Đây là **request minh họa**, không thể dùng chuỗi `<digest-hex-duoc-tinh-tu-raw-body>` làm chữ ký hợp lệ. Với webhook có secret, HMAC phải được tính từ **đúng bytes JSON nhận được**, không phải từ JSON được sắp xếp lại hoặc in đẹp.

### 2.1. Bảng HTTP headers cần hiểu

| Header | Ý nghĩa | Dùng để |
| --- | --- | --- |
| `X-Event-Key` | Mã loại sự kiện, ví dụ `repo:push` | Chọn logic/schema phù hợp. |
| `X-Hook-UUID` | UUID của **subscription webhook** đã kích hoạt | Biết cấu hình webhook nào gửi; chọn đúng secret/tenant. |
| `X-Request-UUID` | UUID của request gửi webhook | Ghi log/correlation và phân tích yêu cầu/truyền lại. |
| `X-Attempt-Number` | Số lần Bitbucket thử gửi payload | Nhận diện retry và đo lỗi delivery. |
| `X-Hub-Signature` | HMAC dạng `method=hex-digest`, hiện thường `sha256` | Xác minh request nếu webhook đã đặt secret. |
| `Content-Type` | Thường `application/json` | Biết định dạng body và chọn parser an toàn. |

Theo tài liệu event payloads, bốn header `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` có trong các delivery; `X-Hub-Signature` **chỉ được tạo khi webhook có cấu hình secret**.

**Không dùng `X-Event-Key` thay cho xác thực.** Bất kỳ HTTP client nào cũng có thể tự đặt header này. Cần xác minh chữ ký và giới hạn webhook theo repository/tenant được ủy quyền trước khi kích hoạt tác vụ.

### 2.2. Ba UUID có ý nghĩa khác nhau

| Định danh | Tầng | Có giải thích được “mã nguồn nào bị thay đổi”? |
| --- | --- | --- |
| `X-Hook-UUID` | Cấu hình webhook | Không. Một hook có thể gửi rất nhiều loại event/lần giao. |
| `X-Request-UUID` | HTTP delivery/request | Không. Hỗ trợ theo dõi lần gửi và retry. |
| `repository.uuid` | Repository Git | Có thể biết **repo nào**, nhưng còn cần branch và commit SHA. |
| `actor.uuid` | Tài khoản phát sinh sự kiện | Không cho biết code; dùng cho audit danh tính. |
| `pullrequest.id` | PR trong phạm vi repository | Cần ghép với repository để định danh PR độc lập. |

**Không nhầm request UUID với PR ID hoặc commit hash.** Đặc biệt, sự kiện retry có thể mang cùng nội dung nghiệp vụ nhưng dấu vết HTTP khác; không dùng duy nhất request UUID để bảo đảm một job nghiệp vụ chỉ chạy một lần.

### 2.3. HTTP status và vòng đời gửi

Receiver nên trả phản hồi **2xx** sau khi kiểm tra chữ ký và **lưu/đưa sự kiện vào hàng đợi an toàn**. Nếu cần làm việc nặng (build, gọi nhiều API, chạy deploy), để worker thực hiện riêng.

Atlassian ghi trong hướng dẫn troubleshoot:

- Webhook request **timeout khoảng 10 giây** nếu không nhận phản hồi.
- Với response **5xx**, Bitbucket có thể gửi lại **tối đa hai lần nữa**; header `X-Attempt-Number` giúp phân tích các attempt.
- Delivery quá lớn có thể không được gửi: tài liệu troubleshoot nêu ngưỡng payload **256 KB**.
- Các thông tin này có thể thay đổi; kiểm tra tài liệu và request log tại thời điểm vận hành.

**Đừng sử dụng retry như cơ chế bảo đảm tuyệt đối “exactly once”.** Hãy tự thiết kế receiver idempotent và có cơ chế đối soát khi mất event.

## 3. Đọc các nhóm event keys chính

Sự kiện Bitbucket Cloud dùng **chuỗi định danh** gồm một tiền tố tài nguyên và hành động. Header `X-Event-Key` là nguồn phân loại; **không suy chỉ từ những trường JSON có mặt**.

| Event key | Khi nào phát sinh | Dữ liệu nổi bật |
| --- | --- | --- |
| `repo:push` | Có push cập nhật ref Git | `actor`, `repository`, `push.changes[]`. |
| `repo:fork` | Fork được tạo | `actor`, repo và thông tin fork. |
| `repo:updated` | Repository được sửa thông tin | `repository` và metadata sự kiện. |
| `repo:commit_status_created` | Commit/build status được tạo | `commit_status` và commit/repository liên quan. |
| `repo:commit_status_updated` | Commit/build status thay đổi | `commit_status` với trạng thái hiện tại. |
| `pullrequest:created` | PR mới | `pullrequest`, `actor`, `repository`. |
| `pullrequest:updated` | PR cập nhật | `pullrequest` và thông tin hiện tại. |
| `pullrequest:approved` | Reviewer approve | `approval` và PR. |
| `pullrequest:unapproved` | Approval được gỡ | `approval` và PR. |
| `pullrequest:changes_request_created` | Reviewer yêu cầu thay đổi | `changes_request`, PR. |
| `pullrequest:changes_request_removed` | Yêu cầu thay đổi được gỡ | `changes_request`, PR. |
| `pullrequest:fulfilled` | PR đã **merged** | PR, repo và actor. |
| `pullrequest:rejected` | PR đã **declined** | PR, repo và actor. |
| `pullrequest:comment_created` | Có bình luận mới | `comment`, PR và repo. |
| `pullrequest:comment_updated` | Bình luận được sửa | `comment`, PR và repo. |
| `pullrequest:comment_deleted` | Bình luận bị xóa | `comment`, PR và repo. |
| `pullrequest:comment_resolved` | Bình luận được giải quyết (nếu event khả dụng) | `comment`, PR và repo. |
| `pullrequest:comment_reopened` | Bình luận được mở lại (nếu event khả dụng) | `comment`, PR và repo. |
| `issue:created` / `issue:updated` | Bitbucket repository issue tracker | `issue`, repo và actor; **không phải Jira issue webhook**. |
| `pipeline:span_created` | Pipelines OpenTelemetry trace khi đã cấu hình | Payload OTel JSON Protobuf, schema khác PR/push. |

Danh sách có thể được cập nhật. Không phải mọi event đều mặc định được bật trong một webhook. Có thể kiểm tra các event hợp lệ theo REST `GET /2.0/hook_events/{subject_type}` hoặc chọn triggers trong **Repository settings → Webhooks** theo quyền.

**Đặc biệt dễ nhầm:** Bitbucket dùng `pullrequest:fulfilled` cho **Merged**, không phải `pullrequest:merged`; dùng `pullrequest:rejected` cho **Declined**, không phải `pullrequest:declined`. Các nhãn giao diện và mã event không nhất thiết trùng nhau.

### 3.1. Không nhầm commit status với deployment

`repo:commit_status_created` và `repo:commit_status_updated` là **build/commit status** do Bitbucket hoặc công cụ CI ghi nhận. Đọc status có thể thấy `SUCCESSFUL`, `FAILED`, `INPROGRESS` hoặc các trạng thái khác tùy schema.

Chúng **không phải chứng nhận** rằng service đã được triển khai lên production. Nếu hệ thống triển khai cần theo dõi release, phải kết hợp thông tin artifact, pipeline run, môi trường và nguồn dữ liệu deployment thật. Một số tính năng gửi OTel trace của Pipelines qua `pipeline:span_created`; không parse event này như một JSON `commit_status` thông thường.

### 3.2. Nhóm event PR có ý nghĩa nghiệp vụ khác nhau

- **Created**: mở PR, có thể gửi thông báo cho reviewer.
- **Updated**: metadata hoặc trạng thái PR thay đổi, có thể yêu cầu đọc lại diff hiện tại.
- **Approved / unapproved**: reviewer đổi đánh giá; không mặc định tất cả checks đạt.
- **Changes request created/removed**: tín hiệu cần sửa; khác với comment thường.
- **Fulfilled**: PR đã được merge; có thể cập nhật dashboard release nhưng không tự triển khai.
- **Rejected**: PR bị từ chối/đóng; không được đối xử như merged.
- **Comment events**: dùng để đồng bộ thảo luận, task hoặc audit, cần hạn chế PII.

Chỉ xử lý event mà hệ thống **đã đăng ký và được ủy quyền**, còn event chưa biết cần xử lý an toàn, log loại và không kích hoạt deployment.

## 4. Định danh tài nguyên: chọn khóa nào cho đúng?

Một webhook có thể chứa rất nhiều “id”, “name”, “uuid”, “hash”. Đọc trường đúng là điều kiện để không kết nối nhầm repo/PR khi các workspace có cùng tên slug.

| Tài nguyên | Trường hữu ích | Cách hiểu |
| --- | --- | --- |
| Workspace | `repository.workspace.uuid` hoặc thông tin workspace hiện có | Phạm vi tổ chức sở hữu repo. |
| Repository | `repository.uuid` | Khóa bền vững để nhận diện repo khi có thay đổi slug/tên. |
| Repository locator | `repository.full_name` | Chuỗi `workspace_slug/repo_slug` dễ đọc, có thể đổi khi rename/transfer. |
| Repository web URL | `repository.links.html.href` | URL mở UI, **không dùng một mình làm khóa lâu dài**. |
| User/actor | `actor.uuid`, `actor.account_id` khi có | Danh tính tài khoản; trường hỗ trợ tùy loại actor/payload. |
| User display name | `actor.display_name` | Chỉ để hiển thị, có thể đổi, trùng hoặc không có. |
| Git branch | `push.changes[i].new.name` hoặc `pullrequest.source.branch.name` | Tên ref, có thể được cập nhật/xóa. |
| Git commit | `target.hash` hoặc `pullrequest.source.commit.hash` | SHA của một revision Git cụ thể. |
| Pull request | `pullrequest.id` **ghép với repository đích** | ID có nghĩa trong ngữ cảnh một repository, không là khóa toàn cục duy nhất. |
| Comment | `comment.id` kèm repo/PR | Định danh comment trong ngữ cảnh liên quan. |
| Delivery | `X-Request-UUID` cùng `X-Hook-UUID` | Theo dõi HTTP request; khác business entity. |

### 4.1. Vì sao không dùng mỗi `pullrequest.id`?

Hai repository khác nhau đều có thể có PR `#42`:

```text
acme-lab/checkout-api       #42
acme-lab/catalog-web        #42
```

Khóa ứng dụng phù hợp thường dựa trên **`repository.uuid` + `pullrequest.id`**, không chỉ số `42`. Với cross-repository PR từ fork, kiểm tra `pullrequest.source.repository` và `pullrequest.destination.repository` để biết **nguồn khác đích**.

### 4.2. Actor không nhất thiết là author của commit hoặc PR

Trong `repo:push`, `actor` là **tài khoản kích hoạt push**, không mặc định là tác giả của mọi commit. Trong PR:

- `actor`: người thực hiện **hành động gây sự kiện** (tạo, cập nhật, approve, merge...).
- `pullrequest.author`: người tạo PR.
- `pullrequest.reviewers[]`: danh sách reviewer của PR tại thời điểm payload.
- `commit.author`: danh tính tác giả commit được lưu trong Git.

**Không dùng display name để phân quyền** và không coi push bởi bot là bằng chứng bot đã viết tất cả mã. Dùng UUID/account ID khi hiện có, tra quyền thực tế từ hệ thống được ủy quyền.

### 4.3. Branch name không phải commit SHA

`feature/PAY-142-validate-order` có thể trỏ từ SHA A sang SHA B sau một push hoặc rebase. Commit SHA xác định revision. Nếu webhook dùng để kích hoạt job, lưu **SHA ở payload** rồi khóa job theo revision đó thay vì để worker muộn đọc lại `main` khi nó đã thay đổi.

**Một tên branch có thể xuất hiện ở nhiều repository/fork.** Ghép repo identity + ref name + target SHA khi muốn lưu trạng thái branch.

## 5. Đọc `repo:push` đúng cách

`repo:push` là ví dụ quan trọng nhất để hiểu **ref changes**. Body thường có:

```text
actor
repository
push
└── changes[]                 # Có thể gồm nhiều ref
    ├── old                   # Ref trước push hoặc null
    ├── new                   # Ref sau push hoặc null
    ├── created               # bool
    ├── closed                # bool
    ├── forced                # bool
    ├── commits[]             # Có thể bị giới hạn
    ├── truncated             # bool
    └── links                 # API/HTML/diff URLs nếu có
```

### 5.1. Payload ví dụ rút gọn

```json
{
  "actor": {
    "type": "user",
    "uuid": "{33333333-3333-4333-8333-333333333333}",
    "display_name": "Dev QA"
  },
  "repository": {
    "type": "repository",
    "uuid": "{44444444-4444-4444-8444-444444444444}",
    "full_name": "acme-lab/checkout-api",
    "name": "checkout-api"
  },
  "push": {
    "changes": [
      {
        "old": {
          "type": "branch",
          "name": "feature/PAY-142-validate-order",
          "target": {"type": "commit", "hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
        },
        "new": {
          "type": "branch",
          "name": "feature/PAY-142-validate-order",
          "target": {"type": "commit", "hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}
        },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [
          {
            "type": "commit",
            "hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "message": "PAY-142 Validate positive quantity"
          }
        ],
        "truncated": false
      }
    ]
  }
}
```

Các SHA và UUID lặp chữ chỉ dùng trong bài học. Ví dụ chủ động **lược bỏ nhiều trường** trong payload thật như `links`, metadata commit, workspace và chi tiết actor.

### 5.2. Cách đọc theo từng lớp

1. Header `X-Event-Key: repo:push` cho biết đây là thông báo Git push.
2. `repository.uuid` xác định repository, `full_name` hỗ trợ hiển thị và đối chiếu đường dẫn.
3. `actor.uuid` là tài khoản gây push, không phải tên tác giả commit.
4. `push.changes` là **mảng**: lặp qua tất cả phần tử, không chỉ `[0]`.
5. `old.target.hash` và `new.target.hash` mô tả trạng thái trước/sau của ref khi có.
6. `new.type` và `new.name` cho biết branch/tag/ref được cập nhật.
7. `created`, `closed` và `forced` cung cấp ngữ cảnh tạo, xóa hoặc force push.
8. `commits` chỉ chứa một số commit được đưa vào payload; **không tự được xem là danh sách đầy đủ**.
9. `truncated` cho biết danh sách commit đã bị cắt; nếu cần đủ commit phải truy API phù hợp.

### 5.3. Tạo branch, xóa branch, force push

| Tình huống | Dấu hiệu phổ biến | Xử lý |
| --- | --- | --- |
| Push thêm commit vào branch hiện có | `old`/`new` cùng tên, `created=false`, `closed=false` | Lấy SHA mới; xử lý job theo branch/SHA đúng. |
| Tạo branch | `created=true`, `old` có thể là `null` | Không truy cập `old.target.hash` nếu `old=null`. |
| Xóa branch | `closed=true`, `new` có thể là `null` | Không kích hoạt build trên `new.target.hash` không tồn tại. |
| Force push/rebase | `forced=true` | Cảnh báo thay đổi lịch sử; đọc lại revision/PR trước khi kiểm tra. |
| Push cập nhật nhiều refs | `changes` chứa nhiều item | Xử lý từng ref độc lập, không gán tất cả cho cùng branch. |
| Push nhiều commit | `truncated=true` | Lấy dữ liệu đầy đủ qua REST API khi được phép. |

Theo tài liệu Atlassian, mảng `commits` trong mỗi `changes[]` chứa **tối đa 5 commit gần nhất** và có thể gồm commit từ lịch sử của ref khi branch mới được tạo. Vì vậy **không dùng `commits.length` làm số commit thực sự mới được push**. Ngay cả khi `truncated=false`, phải hiểu ý nghĩa thay đổi ref trước khi thống kê chính xác.

### 5.4. Không nhầm tag với branch

Khi `new.type` là `tag` thay vì `branch`, luồng phát hành có thể khác. Kiểm tra:

- Ref type và name, không chỉ tên `v1.2.3`.
- Commit/tag target và xác thực chữ ký tag nếu chính sách yêu cầu.
- Chính sách release tag, quyền push tag và CI trigger.
- Lịch sử ref update nếu tag bị di chuyển.

Không chạy deployment production chỉ vì một ref tên bắt đầu `release/` hoặc `v`; cần kiểm tra **đúng loại ref, đúng repository, đúng quyền, trạng thái CI và approval**.

## 6. Đọc payload của pull request

Nhóm event PR dùng `pullrequest` làm đối tượng chính, đồng thời thường có `actor` và `repository` ở cấp cao nhất. Các trường quan trọng:

```text
actor                        # Người thực hiện hành động
repository                   # Repository đích của PR/event
pullrequest
├── id                       # Số PR trong repository
├── title, description, state
├── draft                    # Khi payload/tính năng hỗ trợ
├── author                   # Người tạo PR
├── source
│   ├── branch.name
│   ├── commit.hash
│   └── repository           # Có thể là fork
├── destination
│   ├── branch.name
│   ├── commit.hash
│   └── repository
├── merge_commit             # Có thể null/không có theo trạng thái
├── reviewers[], participants[]
├── created_on, updated_on
└── links                    # API và HTML
```

### 6.1. Payload `pullrequest:created` rút gọn

```json
{
  "actor": {
    "uuid": "{55555555-5555-4555-8555-555555555555}",
    "display_name": "Developer A"
  },
  "repository": {
    "uuid": "{66666666-6666-4666-8666-666666666666}",
    "full_name": "acme-lab/checkout-api"
  },
  "pullrequest": {
    "id": 42,
    "title": "PAY-142 Reject non-positive quantity",
    "description": "Validation and unit tests",
    "state": "OPEN",
    "draft": false,
    "author": {"uuid": "{55555555-5555-4555-8555-555555555555}"},
    "source": {
      "branch": {"name": "feature/PAY-142-validate-order"},
      "commit": {"hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
      "repository": {
        "uuid": "{66666666-6666-4666-8666-666666666666}",
        "full_name": "acme-lab/checkout-api"
      }
    },
    "destination": {
      "branch": {"name": "main"},
      "commit": {"hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
      "repository": {
        "uuid": "{66666666-6666-4666-8666-666666666666}",
        "full_name": "acme-lab/checkout-api"
      }
    },
    "reviewers": [],
    "participants": [],
    "links": {
      "html": {"href": "https://bitbucket.org/acme-lab/checkout-api/pull-requests/42"}
    }
  }
}
```

Payload trên là **minh họa cắt gọn**, không phải ví dụ có thể dùng để kiểm thử HMAC của một event Bitbucket thật. SHA giả định lặp ký tự cho dễ phân biệt source/destination.

### 6.2. Cách xác định PR nào, đang từ đâu vào đâu?

1. Lấy `repository.uuid` ở cấp cao nhất làm repository nhận PR.
2. Ghép `repository.uuid + pullrequest.id` để lưu khóa PR.
3. `pullrequest.source.repository.uuid` và `source.branch.name` cho biết **source repo/branch**; source repo có thể là fork của người khác.
4. `pullrequest.source.commit.hash` cho biết revision nguồn **tại thời điểm sự kiện**.
5. `pullrequest.destination.repository.uuid` và `destination.branch.name` cho biết nơi dự định merge.
6. `pullrequest.destination.commit.hash` cho biết commit đầu nhánh đích tại thời điểm payload, không nhất thiết còn là HEAD khi worker xử lý muộn.
7. `pullrequest.state` và `X-Event-Key` giúp xác định sự kiện mở, cập nhật, merge hay từ chối.
8. `reviewers[]` là danh sách người tham gia review tại thời điểm payload; **không phải số approval đạt merge checks**.

Ví dụ fork:

```text
Source:      mai-labs/checkout-api : feature/PAY-142-validate-order
Destination: acme-lab/checkout-api : main
PR ID:       42 trong acme-lab/checkout-api
```

Nếu chỉ kiểm tra `source.repository.full_name`, hệ thống dễ gán PR sai về fork thay vì repository đích đang chịu chính sách review/merge. Cần kiểm tra đủ **hai repo**.

### 6.3. Đọc `pullrequest:fulfilled` và trạng thái merge

Khi `X-Event-Key = pullrequest:fulfilled`, Bitbucket báo một PR đã được **merged**. Có thể dùng để cập nhật dashboard “PR completed”, nhưng:

- Trạng thái PR merged **không đồng nghĩa pipeline production đã chạy**.
- `pullrequest.merge_commit` có thể phụ thuộc chiến lược hợp nhất; không suy rằng mọi PR tạo merge commit riêng (squash hoặc fast-forward có lịch sử khác).
- Muốn biết commit thật nằm trên nhánh đích hiện tại, có thể cần gọi Bitbucket REST API/lấy refs mới nhất và đối chiếu commit graph.
- Một `repo:push` cập nhật `main` có thể được gửi liên quan lần merge; không kích hoạt hai công việc phát hành chỉ vì đã nhận cả hai sự kiện.

Khi `X-Event-Key = pullrequest:rejected`, PR được **declined**, không phải mã đã bị xóa khỏi Git. Phân loại đúng tránh báo cáo sai mức hoàn thành.

### 6.4. Approval, changes requested và comment

| Event | Điểm đọc chính | Kết luận hợp lệ |
| --- | --- | --- |
| `pullrequest:approved` | `actor`, `approval.user`, `approval.date` | Có một hành động approve. |
| `pullrequest:unapproved` | `actor`, `approval`, PR | Một approval đã được gỡ. |
| `pullrequest:changes_request_created` | `changes_request.user/date` | Có yêu cầu thay đổi. |
| `pullrequest:changes_request_removed` | `changes_request.user/date` | Yêu cầu thay đổi được gỡ. |
| `pullrequest:comment_created` | `comment`, `actor` và PR | Có comment mới; không mặc định là blocker. |
| `pullrequest:comment_resolved` | `comment` và PR nếu sự kiện được bật | Comment được đánh dấu đã giải quyết, **chưa chứng minh code đúng**. |

Tùy phiên bản/gói, event “changes requested” và “comment resolved” có thể có trong catalog khác nhau. Hãy xác minh danh sách triggers được hỗ trợ trước khi đăng ký.

**Quan trọng:** Nội dung `comment.content`, `pullrequest.description` và các trường do người dùng nhập phải được xem là **untrusted text**. Không trực tiếp đưa HTML/Markdown của chúng vào trang admin mà không escape, và không coi nội dung comment như lệnh shell hoặc workflow instruction.

## 7. Đọc repository, actor, comment và build status an toàn

### 7.1. Repository object

Theo tài liệu Event payloads của Atlassian, repository object có các trường như `uuid`, `name`, `full_name`, thông tin `workspace`/`project` và `links` (tùy event/schema).

Ví dụ rút gọn:

```json
{
  "type": "repository",
  "uuid": "{66666666-6666-4666-8666-666666666666}",
  "name": "checkout-api",
  "full_name": "acme-lab/checkout-api",
  "is_private": true,
  "workspace": {
    "slug": "acme-lab"
  },
  "links": {
    "html": {"href": "https://bitbucket.org/acme-lab/checkout-api"}
  }
}
```

Ưu tiên `uuid` làm **định danh lưu nội bộ** khi có. `full_name` hữu ích cho hiển thị và đối chiếu URL nhưng có thể thay đổi khi repo được rename/transfer. Không tự xây URL từ chuỗi tên do request gửi vào nếu chưa xác thực, tránh SSRF khi hệ thống phía sau dùng URL để truy cập dữ liệu.

### 7.2. Actor và quyền

Actor trong webhook có thể là **User, Team hoặc AppUser** tùy loại. Đừng giả định luôn có `nickname`, `account_id` hoặc email. Không được dùng mỗi `display_name` làm khóa hoặc dùng nó để suy ra quyền:

- `actor.uuid`: thường bền hơn tên hiển thị khi có.
- `actor.display_name`: phục vụ giao diện, có thể đổi/trùng.
- `actor.links`: đường dẫn tới đối tượng nếu schema trả về.
- `commit.author`: người ghi author trong Git, có thể khác actor push.
- Quyền làm việc thực tế thuộc hệ thống kiểm soát truy cập, không do payload tự khẳng định.

### 7.3. Commit/build status

Với `repo:commit_status_created` hoặc `repo:commit_status_updated`, payload có thể chứa đối tượng `commit_status`:

```json
{
  "actor": {"uuid": "{55555555-5555-4555-8555-555555555555}"},
  "repository": {
    "uuid": "{66666666-6666-4666-8666-666666666666}",
    "full_name": "acme-lab/checkout-api"
  },
  "commit_status": {
    "key": "unit-tests",
    "name": "Checkout unit tests",
    "state": "SUCCESSFUL",
    "url": "https://ci.example.invalid/builds/213"
  }
}
```

**Chỉ là JSON minh họa rút gọn.** Khi tích hợp thật cần xem schema `commit_status` và commit liên quan, kết quả status, key của hệ thống CI, URL run và revision. Không coi `state=SUCCESSFUL` là bằng chứng tất cả test đã chạy hoặc release đã deploy; có thể chỉ một job nhỏ báo xanh.

### 7.4. Payload không phải nơi lưu toàn bộ lịch sử

- `links` có thể chứa URL API/UI thích hợp để truy chi tiết; chỉ gọi những domain/endpoint đã cho phép.
- Một event có thể thiếu thông tin mới nhất vì khi nhận, repository đã có thêm commit/PR updates.
- Sự kiện có thể chứa **field mới trong tương lai**, vì vậy parser nên chấp nhận thuộc tính bổ sung không gây hại.
- Trường `null` và mảng rỗng là trạng thái dữ liệu hợp lệ ở nhiều event, không phải lúc nào cũng lỗi server.

## 8. Xác minh chữ ký và phân tích payload một cách an toàn

### 8.1. Vì sao chỉ kiểm tra JSON là chưa đủ?

Một HTTP client bất kỳ có thể gửi:

```json
{
  "repository": {"uuid": "{66666666-6666-4666-8666-666666666666}"},
  "pullrequest": {"id": 42, "state": "MERGED"}
}
```

Nếu receiver tin ngay JSON, kẻ ngoài có thể giả mạo “PR merged” rồi kích hoạt việc phát hành. **Cần xác minh yêu cầu đến từ webhook có secret phù hợp trước khi tin business fields.**

Theo tài liệu Bitbucket Cloud, khi webhook được đặt **Secret**, server nhận header:

```http
X-Hub-Signature: sha256=<hex-digest>
```

Chữ ký là **HMAC** tính từ **raw bytes của HTTP body** bằng secret. Không lấy JSON đã parse rồi `JSON.stringify` lại trước khi tính HMAC, vì thứ tự key, whitespace hoặc Unicode có thể khác.

### 8.2. Các bước xác minh

1. Nhận raw request body ở dạng **Buffer/bytes**, giới hạn kích thước payload và timeout.
2. Xác nhận header `X-Hook-UUID` phù hợp subscription đang được phép.
3. Chọn secret từ secret manager tương ứng subscription; không lưu trong Git.
4. Đọc `X-Hub-Signature`, kiểm tra thuật toán và dạng hex hợp lệ.
5. Tính HMAC-SHA256 trên **raw body**, so bằng hàm **constant-time**.
6. Nếu thiếu/sai chữ ký trong flow yêu cầu chữ ký, **từ chối và không thực thi side effect**.
7. Sau khi xác thực, parse JSON, kiểm tra event key và repository ID nằm trong allowlist.
8. Validate cấu trúc tối thiểu cho event cụ thể; dùng logic business và chống trùng.
9. Trả phản hồi 2xx sau khi **lưu/queue an toàn**, không giữ HTTP request chờ build/deploy.

Atlassian đang dùng `sha256` trong tài liệu hiện hành nhưng thuật toán có thể được bổ sung trong tương lai. **Không tự động chấp nhận thuật toán yếu/không được cho phép**; mở rộng allowlist có kiểm soát.

### 8.3. Ví dụ Node.js Express: chỉ minh họa xác minh + phân loại

Đoạn code sau **không khởi chạy CI hoặc deployment**; nó xác minh một webhook đã đặt secret rồi trả về tóm tắt metadata an toàn. Mục đích là chỉ ra thứ tự đúng: **raw bytes → HMAC → parse JSON → kiểm tra đối tượng → xử lý**.

```javascript
const express = require('express');
const { createHmac, timingSafeEqual } = require('node:crypto');

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const expectedHook = process.env.EXPECTED_HOOK_UUID;
const expectedRepo = process.env.EXPECTED_REPOSITORY_UUID;

if (!secret || !expectedHook || !expectedRepo) {
  throw new Error('Missing required webhook configuration');
}

const allowedEvents = new Set([
  'repo:push',
  'pullrequest:created',
  'pullrequest:updated',
  'pullrequest:fulfilled',
  'pullrequest:rejected'
]);

app.post(
  '/bitbucket/webhook',
  express.raw({ type: 'application/json', limit: '256kb' }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) return res.sendStatus(415);
    if (req.get('X-Hook-UUID') !== expectedHook) {
      return res.sendStatus(403);
    }

    const received = req.get('X-Hub-Signature') || '';
    const match = /^sha256=([0-9a-f]{64})$/i.exec(received);
    if (!match) return res.sendStatus(401);

    const actual = Buffer.from(match[1], 'hex');
    const expected = createHmac('sha256', secret).update(req.body).digest();
    if (actual.length !== expected.length ||
        !timingSafeEqual(actual, expected)) {
      return res.sendStatus(401);
    }

    let body;
    try {
      body = JSON.parse(req.body.toString('utf8'));
    } catch {
      return res.sendStatus(400);
    }

    const eventKey = req.get('X-Event-Key');
    if (!allowedEvents.has(eventKey)) return res.sendStatus(204);
    if (body?.repository?.uuid !== expectedRepo) {
      return res.sendStatus(403);
    }

    if (eventKey === 'repo:push' &&
        !Array.isArray(body?.push?.changes)) {
      return res.sendStatus(422);
    }
    if (eventKey.startsWith('pullrequest:') &&
        !Number.isInteger(body?.pullrequest?.id)) {
      return res.sendStatus(422);
    }

    // Demo: chỉ ghi metadata đã lọc, không ghi raw body/secret.
    console.log({
      eventKey,
      repositoryUuid: body.repository.uuid,
      prId: body.pullrequest?.id || null,
      changeCount: body.push?.changes?.length || 0
    });

    // Production: phải lưu/queue bền vững + idempotency
    // trước khi xác nhận thành công; demo này chưa làm điều đó.
    return res.sendStatus(200);
  }
);

app.listen(Number(process.env.PORT || 8080));
```

**Giới hạn ví dụ:** Cần cài `express`, cấu hình HTTPS ở reverse proxy, bảo vệ endpoint, test signature với payload thật và triển khai lưu queue bền vững. Khi cần nhận nhiều subscription, dùng **mapping Hook UUID → secret → danh sách repository được phép**, không dùng một secret chung cho mọi tenant. Không coi `console.log` là hàng đợi nghiệp vụ hoặc hệ thống audit đầy đủ.

### 8.4. HMAC và quyền là hai lớp khác nhau

Chữ ký hợp lệ chứng minh nội dung tương thích với **secret webhook đã biết**. Nó không chứng minh:

- Người trong `actor` có quyền deploy production.
- PR đã đạt merge checks tại thời điểm worker chạy.
- Repo chưa bị chuyển workspace hoặc thay cấu hình quyền.
- Event không bị phát lại từ một request cũ.
- Payload chứa đầy đủ commit/PR details.

Đối với hành động quan trọng, sau HMAC còn phải kiểm tra **repository allowlist, quyền service identity, trạng thái hiện hành trên Bitbucket API, commit SHA và các điều kiện CI/CD**.

## 9. Retry, idempotency và thứ tự sự kiện

### 9.1. Tại sao phải chống trùng?

Giả sử receiver nhận `pullrequest:fulfilled` rồi gọi pipeline release. Nếu request đầu tiên gặp HTTP 500 sau khi job đã được tạo, Bitbucket có thể retry. Xử lý lại không kiểm soát có thể kích hoạt **hai bản phát hành** cho cùng PR.

Ngay cả khi chỉ log lần gửi, việc nhận trùng cũng có thể làm dashboard đếm PR đã merge hai lần.

### 9.2. Các khóa có thể sử dụng

| Mục tiêu | Gợi ý khóa | Lưu ý |
| --- | --- | --- |
| Theo dõi một delivery | `X-Hook-UUID`, `X-Request-UUID`, attempt | Phục vụ correlation; **không tự là khóa exactly-once nghiệp vụ**. |
| Theo dõi repo Git | `repository.uuid` | Bền hơn tên/URL. |
| Theo dõi PR | `repository.uuid + pullrequest.id` | Một PR có **nhiều sự kiện hợp lệ** theo thời gian. |
| Phân biệt cập nhật PR | Repo UUID + PR ID + event key + source SHA / updated_on | Cần xử lý thay đổi hợp lệ nhiều lần; `updated_on` có thể chưa đủ trong mọi trường hợp. |
| Build theo push | Repo UUID + ref type/name + target SHA + job type | Cần xét force push, tag, ref delete và idempotent queue. |
| Deploy sau merge | Repo UUID + PR ID + merge revision/release version + environment | Cần lấy revision đã được phê duyệt, không chỉ event header. |

**Không chọn `repository.uuid + pullrequest.id` làm dedup key cho tất cả sự kiện PR**, vì sẽ làm mất `updated`, `approved` hoặc `fulfilled` sau `created`. Đồng thời, không dùng mỗi `X-Request-UUID` để khẳng định retry của cùng một business event luôn có cùng ID.

### 9.3. Quy trình receiver thực tế

```mermaid
flowchart TD
    A["Nhận HTTP POST"] --> B["Giới hạn body + xác minh HMAC"]
    B --> C{"Chữ ký, repo, event<br/>hợp lệ?"}
    C -- "Không" --> D["Reject + audit an toàn"]
    C -- "Có" --> E["Chuẩn hóa resource IDs<br/>và business action"]
    E --> F{"Đã xử lý business key<br/>hoặc đang xử lý?"}
    F -- "Có" --> G["ACK idempotently<br/>không chạy lần 2"]
    F -- "Chưa" --> H["Ghi transaction + queue bền vững"]
    H --> I["Trả 2xx sớm"]
    I --> J["Worker đọc state hiện tại<br/>và chạy hành động được phép"]
    J --> K["Ghi result, retry nội bộ<br/>và cảnh báo khi lỗi"]
```

Hàng đợi giúp tách thời gian HTTP webhook khỏi việc build và gọi API. Khi lưu business key và queue message, dùng transaction hoặc cơ chế tương đương để tránh “ACK rồi mất message”. Worker cần idempotent nếu queue delivery lặp.

### 9.4. Sự kiện đến trễ hoặc không đúng thứ tự

Ví dụ nhận:

```text
T1: repo:push main -> SHA A
T2: repo:push main -> SHA B
Receiver thấy T2 trước T1 do retry/network/queue.
```

Nếu job cũ ở SHA A chạy sau B và cập nhật nhãn “latest”, dashboard hoặc deployment có thể quay lại revision cũ. Để tránh:

- Lưu SHA từng event thay vì chỉ branch name.
- Kiểm tra branch hiện tại qua API khi cần lấy **trạng thái mới nhất**.
- Với release, khóa theo commit/artifact/version và kiểm tra monotonicity theo quy tắc nhóm.
- Không hủy deployment đang chạy chỉ vì một event cũ đến trễ; cần state machine rõ ràng.
- Thiết kế reconciliation định kỳ hoặc kiểm tra lại Bitbucket nếu một số event bị mất.

## 10. Liên hệ webhook với code review, merge checks và Pipelines

### 10.1. PR created: thông báo người review

Receiver có thể đọc `pullrequest.id` và destination repository, mở link HTML của PR cho reviewer. Nhưng danh sách reviewer trong payload **không bảo đảm đã có approval**. Người nhận phải kiểm tra trạng thái PR thực tế trước khi gửi nhắc nhở hoặc báo sẵn sàng merge.

### 10.2. PR updated: review lại code mới

Khi có cập nhật source branch, webhook có thể kích hoạt dashboard “cần review lại”. Thông tin nên giữ:

- Repo/PR ID.
- Source branch và source commit SHA hiện tại.
- Destination branch.
- Những commit/PR revision trước đã review nếu hệ thống lưu lại.
- Bitbucket Pipelines run liên quan.

Không dùng `pullrequest:updated` làm dấu hiệu rằng tất cả comment đã được giải quyết hoặc test lại đã pass.

### 10.3. PR merged: kích hoạt hành động có kiểm soát

Khi `pullrequest:fulfilled`:

1. Xác minh HMAC và destination repo nằm trong allowlist.
2. Xác minh PR ID/state và merge result thông qua nguồn có thẩm quyền khi cần.
3. Kiểm tra **commit thực sự trên destination**, vì strategy Merge commit, Squash và Fast-forward có thể tạo lịch sử khác nhau.
4. Kiểm tra branch restrictions, merge checks, release approval theo chính sách; event này không thay thế các điều kiện đó.
5. Nếu có job release, dùng **commit/artifact SHA cố định**, tránh build nhánh `main` theo tên khi nó đã tiến.
6. Chống trùng event và phát hành.
7. Theo dõi Pipelines/runner, webhook downstream và trạng thái deployment riêng.

### 10.4. Commit status event: phản ánh build, không tự deploy

Receiver có thể nhận `repo:commit_status_updated` rồi cập nhật bảng CI. Tuy nhiên không nên coi status riêng của một build provider là **tất cả checks bắt buộc**. Mỗi status có key, revision và nguồn; cần đối chiếu với merge policy nếu dùng để quyết định merge/release.

**Khuyến nghị:** Dùng webhook để **phát hiện cần kiểm tra**, rồi lấy trạng thái chính thức bằng API/hệ thống CI khi hành động có rủi ro cao. Không tin chỉ một JSON payload cũ để quyết định quyền production.

## 11. Kiểm tra và quan sát webhook trên Bitbucket Cloud

### 11.1. Xác định đúng webhook subscription

Với quyền quản trị phù hợp trên **repository sandbox**:

1. Mở Bitbucket Cloud, chọn đúng **workspace và repository**.
2. Vào **Repository settings → Webhooks** (giao diện có thể đặt dưới `Workflow`).
3. Xem tên webhook, URL, trạng thái Active và danh sách triggers.
4. Xác minh hook có **Secret** được cấu hình, nhưng không cố xem/chép secret ra màn hình công khai.
5. Chọn **View requests**, bật **Enable history** nếu giao diện yêu cầu và bạn được phép.
6. Tạo một sự kiện test an toàn, ví dụ push một commit tài liệu lên branch sandbox.
7. Trong request log, mở request detail: xem HTTP headers, body đã lọc thông tin nhạy cảm, thời gian, status, số lần thử.
8. Đối chiếu `X-Event-Key` với `repository`/`push` hoặc `pullrequest` trong body.
9. Kiểm tra log receiver cùng một correlation ID/UUID, phản hồi HTTP và kết quả queue/worker.

Theo hướng dẫn troubleshooting, **request history có thể mặc định chưa bật**; bật history rồi kích hoạt event mới để xem log. Một request không thấy trong log cũ chưa phải bằng chứng webhook không từng hoạt động.

### 11.2. Bảng đọc request log

| Trường cần xem | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Trigger | `repo:push` | Loại sự kiện nào đã phát. |
| Hook UUID | `{...}` | Subscription nào gây delivery. |
| Request UUID | `{...}` | Dùng correlation với log receiver. |
| Attempt | `1`, `2`... | Đã retry hay chưa. |
| HTTP status | `200`, `401`, `500` | Receiver đã phản hồi thế nào; không tương đương job downstream đạt. |
| TIMEOUT / NETWORK ERROR | Theo request log | Kết nối/phản hồi có vấn đề. |
| Payload body | `repository`, `push`, `pullrequest` | Nội dung nào đã được gửi. |
| Response body | Thông báo lỗi đã lọc | Giúp chẩn đoán; không chứa secret. |

### 11.3. Nguyên tắc ghi log an toàn

**Nên ghi:** thời gian UTC, hook UUID, request UUID, attempt, event key, repository UUID, PR ID nếu có, branch, SHA, status xử lý và correlation ID.

**Không nên ghi mặc định:** toàn bộ `Authorization`, webhook secret, `X-Hub-Signature`, raw body chứa mã/tài liệu bí mật, email/PII không cần thiết, nội dung comment nhạy cảm.

Trong quá trình chẩn đoán có thể dùng bản **payload đã ẩn dữ liệu**; nếu cần lưu raw body để điều tra chữ ký, phải giới hạn quyền truy cập, thời gian lưu và kênh xử lý theo chính sách bảo mật.

## 12. Quy trình phân tích payload theo từng bước

Người mới có thể làm theo quy trình ngắn sau cho bất kỳ request webhook nào:

### Bước 1 — Xác thực và xác định loại event

Đọc `X-Hook-UUID` và `X-Hub-Signature` trước khi xử lý; sau khi xác minh, đọc `X-Event-Key`. Nếu event key không có trong allowlist, không suy event từ body.

### Bước 2 — Xác định repository và actor

Tìm `repository.uuid`, `repository.full_name`, `actor.uuid`. So repo UUID với allowlist cho webhook đó; chỉ dùng display name để hiển thị.

### Bước 3 — Chọn schema theo sự kiện

- `repo:push` → `push.changes[]`.
- `pullrequest:*` → `pullrequest.id` và `source`/`destination`.
- `repo:commit_status_*` → `commit_status`, kiểm tra commit/run liên quan.
- `pipeline:span_created` → schema OpenTelemetry, không dùng parser PR.

### Bước 4 — Kiểm tra trường có thể vắng mặt

Đặc biệt với `repo:push`: nếu `new=null`, đây có thể là ref bị xóa; nếu `old=null` có thể là ref mới. Với PR, `merge_commit` có thể thiếu ở PR chưa merge hoặc khác theo chiến lược.

### Bước 5 — Kiểm tra định danh phù hợp với hành động

- Thông báo một PR: repo UUID + PR ID + link HTML đã được kiểm tra.
- Build một revision: repo UUID + ref type/name + commit SHA.
- Release: SHA đích/artifact digest + environment + quyền triển khai.
- Ghi audit: hook/request UUID + event key + business resource key.

### Bước 6 — Chống trùng và đối soát trạng thái mới nhất

Nếu side effect có thể chạy nhiều lần, thiết kế idempotency; với hành động có rủi ro, gọi API để xác minh trạng thái thực tại thời điểm xử lý. Không suy rằng payload theo thứ tự hoặc không bị trễ.

### Bước 7 — Lưu kết quả và phản hồi rõ ràng

Receiver trả 2xx **sau khi đã ghi nhận an toàn**. Worker log trạng thái xử lý riêng: `received`, `verified`, `queued`, `processed`, `failed`, `replayed`. Đây là quy ước hệ thống ứng dụng, không phải trạng thái HTTP Bitbucket áp dụng sẵn.

## 13. Case study: hệ thống nhận nhầm một PR thành hai lần phát hành

### 13.1. Bối cảnh

Workspace `acme-lab` có repository private `checkout-api`. PR `#42` từ branch `feature/PAY-142-validate-order` vào `main` được merge sau code review, merge checks và Pipelines.

Hệ thống release nội bộ đăng ký hai webhook events:

```text
repo:push
pullrequest:fulfilled
```

Khi PR được merge, có thể xuất hiện:

- Một `pullrequest:fulfilled` cho PR #42.
- Một `repo:push` khi ref `main` đổi sau merge.

Receiver cũ thực hiện “mỗi sự kiện này → tạo một deployment mới”. Kết quả hệ thống có thể kích hoạt hai deploy cho **cùng revision**.

### 13.2. Phân tích payload

Với `pullrequest:fulfilled`:

```text
repository.uuid: {66666666-6666-4666-8666-666666666666}
pullrequest.id: 42
pullrequest.state: MERGED
pullrequest.destination.branch.name: main
```

Với `repo:push`:

```text
repository.uuid: {66666666-6666-4666-8666-666666666666}
push.changes[].new.name: main
push.changes[].new.target.hash: cccccccccccccccccccccccccccccccccccccccc
```

Cả hai event **khác event key, khác business entity**, nhưng có thể liên quan **cùng lần cập nhật `main`**. Nếu release policy chỉ muốn **một lần deploy cho một SHA + environment**, cần business dedup dựa trên revision/artifact và chính sách release, không dựa vào “mỗi delivery một job”.

### 13.3. Thiết kế mới

1. Chọn **một nguồn điều phối** đáng tin cho release; ví dụ pipeline trên `main` kết hợp approval hợp lệ.
2. Webhook PR merged chỉ cập nhật audit/notification và yêu cầu kiểm tra revision, không trực tiếp deploy.
3. Webhook push `main` có thể enqueue job build theo SHA cụ thể.
4. Job phát hành có khóa/idempotency theo `repository UUID + SHA + environment + release type`.
5. Job truy chính sách merge, build checks, artifact SHA và deployment permissions trước khi chạy.
6. Các delivery retry đều xác nhận hoặc ghi nhận trạng thái đã xử lý, không tạo deploy mới.
7. Nếu PR dùng Squash hoặc Rebase, đối chiếu **commit thực tế trên main**, không lấy mặc định `pullrequest.source.commit.hash`.
8. Ghi rõ kết quả vào release record: issue, PR, SHA, pipeline run, artifact, môi trường.

### 13.4. Phản ví dụ: branch bị xóa

Sau merge, Bitbucket có thể xóa source branch. `repo:push` mô tả ref deletion với `new=null`. Code cũ đọc `push.changes[0].new.target.hash` không kiểm tra null sẽ crash.

Parser đúng phải **nhận biết `closed=true`**, không cố build một SHA không tồn tại và không coi sự kiện xóa branch là một lần phát hành.

## 14. Bài thực hành: đọc và phân loại các webhook event

**Bối cảnh:** Repository sandbox `devops-lab/webhook-practice`, nhánh `main` và `feature/SHOP-27-validation`. Người học có thể đọc payload đã ẩn thông tin hoặc xem request log nếu được cấp quyền. **Không yêu cầu mở endpoint public chứa secret hoặc triển khai production**.

### Phần A — Phân tích ba request giả định

Với mỗi request, điền bảng: `event key`, `hook UUID`, `request UUID`, `repository UUID`, actor, đối tượng chính, target SHA, hành động an toàn.

**Request 1 — Push lên feature branch**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
    "full_name": "devops-lab/webhook-practice"
  },
  "actor": {"uuid": "{bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb}"},
  "push": {
    "changes": [{
      "old": null,
      "new": {
        "type": "branch",
        "name": "feature/SHOP-27-validation",
        "target": {"hash": "1111111111111111111111111111111111111111"}
      },
      "created": true,
      "closed": false,
      "forced": false,
      "commits": [],
      "truncated": false
    }]
  }
}
```

Header tương ứng: `X-Event-Key: repo:push`. Giải thích tại sao `old=null` không phải lỗi parser và vì sao `commits=[]` không cho phép kết luận nhánh mới không có commit.

**Request 2 — PR mới**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
    "full_name": "devops-lab/webhook-practice"
  },
  "actor": {"uuid": "{bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb}"},
  "pullrequest": {
    "id": 17,
    "state": "OPEN",
    "source": {
      "branch": {"name": "feature/SHOP-27-validation"},
      "commit": {"hash": "1111111111111111111111111111111111111111"},
      "repository": {
        "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
      }
    },
    "destination": {
      "branch": {"name": "main"},
      "commit": {"hash": "2222222222222222222222222222222222222222"},
      "repository": {
        "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
      }
    }
  }
}
```

Header: `X-Event-Key: pullrequest:created`. Giải thích vì sao `id=17` không phải định danh toàn cục, và vì sao PR này chưa chắc đã đạt review/CI.

**Request 3 — Branch bị xóa**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
  },
  "push": {
    "changes": [{
      "old": {
        "type": "branch",
        "name": "feature/SHOP-27-validation",
        "target": {"hash": "1111111111111111111111111111111111111111"}
      },
      "new": null,
      "created": false,
      "closed": true,
      "forced": false,
      "commits": [],
      "truncated": false
    }]
  }
}
```

Header: `X-Event-Key: repo:push`. Giải thích vì sao thao tác `new.target.hash` không hợp lệ và vì sao không được tự deploy.

### Phần B — Dùng request history nếu được cấp quyền

1. Mở repository sandbox → Repository settings → Webhooks.
2. Chọn hook được phép, bật View requests/Enable history nếu chưa bật.
3. Tạo **một commit test vô hại** trên branch sandbox và push nếu được cấp quyền.
4. Mở request log, ghi `X-Event-Key`, hook/request UUID, attempt, status.
5. Trong request body, xác định repo UUID, actor UUID, ref type, old/new SHA.
6. Đối chiếu `git log` hoặc Bitbucket Branches để biết SHA nhận có khớp revision thực không.
7. Nếu webhook dùng secret, để receiver có quyền kiểm tra HMAC; **không in hoặc chia sẻ secret** trong báo cáo.

Nếu sandbox không có webhook hoạt động, dùng **ba request mô phỏng** ở trên và ghi rõ chưa xác minh delivery thật.

### Phần C — Thiết kế parser an toàn

Viết pseudocode cho các quy tắc:

- Nhận `Content-Type` và body có giới hạn kích thước.
- Kiểm tra HMAC raw body với đúng hook secret.
- Xác minh hook UUID + repository UUID thuộc allowlist.
- Route theo `X-Event-Key`.
- Lặp mọi `push.changes[]`, kiểm tra `old/new=null`, `created/closed/forced/truncated`.
- Với PR, tạo composite key repo UUID + PR ID, giữ source/destination riêng.
- Log metadata đã lọc, enqueue bền vững, xử lý retry idempotently.

### Phần D — Phân tích retry và sự kiện trùng

Giả sử cùng một update ref được gửi hai lần vì receiver trả 500 ở attempt đầu. Hãy giải thích:

1. Header nào giúp biết request đang ở attempt thứ mấy?
2. Vì sao không được tạo build/deployment mới chỉ vì request UUID khác?
3. Business key nên bao gồm repository, ref/PR và revision nào?
4. Khi worker xử lý muộn và `main` đã tiến, lấy mã build từ branch name hay **commit SHA của event**?
5. Nếu event đã được xử lý một lần, nên trả response gì và ghi log ra sao?

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| HTTP | Phân biệt header `X-Event-Key` và JSON body, hiểu HMAC có điều kiện. |
| Event | Nhận diện push, PR created/fulfilled/rejected, approval, build status. |
| Định danh | Dùng repo UUID, PR ID theo repo, actor UUID, branch name và SHA đúng vai trò. |
| Payload | Biết lặp `changes[]`, xử lý null/truncated và payload rút gọn. |
| An toàn | Xác minh HMAC, kiểm tra allowlist, không tin JSON chưa xác thực. |
| Retry | Không tạo side effect trùng, có idempotency và queue. |
| DevOps | Không coi PR merged là deployed; tách CI/checks và môi trường. |
| Bằng chứng | Có request log hoặc ghi rõ mô phỏng, không bịa status. |

## 15. Khắc phục sự cố và ngộ nhận thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Receiver không nhận sự kiện | Hook chưa Active, trigger chưa đăng ký, endpoint không truy cập được | Kiểm tra URL, Active, triggers và View requests. |
| `X-Event-Key` không đúng với trường hợp | Đã đăng ký event khác hoặc hiểu nhầm nhãn UI với event key | Xem header thực và bảng Event payloads. |
| Code parser vỡ khi xóa branch | `push.changes[].new=null` | Kiểm tra `closed` và null trước khi đọc `target.hash`. |
| Push có nhiều branch nhưng chỉ một được xử lý | Code chỉ đọc `changes[0]` | Lặp tất cả `changes[]`. |
| Báo thiếu commit dù có push lớn | `commits` bị giới hạn 5, `truncated=true` | Gọi REST API lấy thêm lịch sử theo quyền. |
| Thống kê “commit mới” quá cao khi tạo branch | `commits` có thể gồm commit cũ của lịch sử ref | So old/new/ref và API, không dùng `commits.length` một cách máy móc. |
| PR `#42` bị gán sai repo | Chỉ dùng PR ID | Ghép repository UUID với PR ID. |
| Source fork bị nhầm repo đích | Không phân biệt source/destination.repository | Đọc cả hai repository trong PR. |
| Actor không khớp commit author | Actor là người push/hành động, không phải author mỗi commit | Dùng đúng ngữ nghĩa danh tính. |
| HMAC mismatch | Body đã parse/stringify lại, secret sai, header sai | Dùng raw body, đúng secret và `sha256` hiện được hỗ trợ. |
| Không có `X-Hub-Signature` | Hook chưa đặt secret hoặc cấu hình không đúng | Bật secret theo chính sách và test lại, không tin request thiếu signature. |
| HTTP `401`/`403` | Chữ ký sai hoặc hook/repo không thuộc allowlist | Kiểm tra cấu hình có quyền; không giảm bảo mật để đạt 200. |
| Timeout ở request history | Xử lý CI/HTTP chậm quá ngưỡng | ACK sau lưu queue bền vững, xử lý nặng trong worker. |
| HTTP `500` lặp nhiều lần | Server lỗi, Bitbucket retry | Sửa lỗi và bảo đảm idempotency. |
| Không có event lớn | Payload có thể vượt 256 KB hoặc lỗi mạng | Xem request history, kích thước, đối soát bằng API khi cần. |
| Receiver báo 200 nhưng job không chạy | Chỉ parse/log nhưng không queue, hoặc queue lỗi | Phân biệt HTTP ACK và worker execution state. |
| Pipeline bị kích hoạt hai lần sau merge | Xử lý cả `repo:push` và `pullrequest:fulfilled` thành cùng một deploy | Dùng release orchestrator và business dedup. |
| `pullrequest:fulfilled` được hiểu là production deploy | Nhầm merge với triển khai | Kiểm tra Pipelines, artifact, môi trường và runtime. |
| Sự kiện comment làm XSS | Render text/HTML từ payload không escape | Escape/sanitize dữ liệu không đáng tin. |
| Không thấy request log cũ | History chưa được bật ở thời điểm đó | Bật Enable history, tạo event mới để xác minh. |

### 15.1. Quy trình điều tra thực tế

1. **Có hook đúng repository và trigger không?**
2. **Webhook active, secret, URL và TLS có đúng không?**
3. **Có request trong View requests không?** Nếu không, xem network/size, history đã bật chưa.
4. **Header event key/hook UUID/request UUID/attempt là gì?**
5. **HTTP status, timeout hoặc response body đã lọc nói gì?**
6. **Receiver có xác minh raw HMAC và repo allowlist không?**
7. **Schema được chọn đúng event chưa? Có null/mảng bị cắt không?**
8. **Business key có bị trùng hoặc queue/worker có lỗi không?**
9. **CI/CD có chạy đúng commit SHA và quyền không?**
10. **Đã lưu đủ bằng chứng nhưng không lộ token, PII và dữ liệu nhạy cảm chưa?**

## 16. Câu hỏi tự kiểm tra

**1. Hai thành phần chính của một webhook delivery là gì?**  
HTTP headers (loại sự kiện, hook/request identity, attempt, signature) và JSON body (resource/actor/chi tiết thay đổi).

**2. Event key cho một lần push repository là gì?**  
`repo:push` trong header `X-Event-Key`.

**3. Tại sao không nên phân loại sự kiện chỉ qua việc thấy trường `pullrequest`?**  
Vì nhiều PR events dùng cùng object; `X-Event-Key` mới xác định created/updated/approved/fulfilled/rejected.

**4. Bitbucket dùng event key nào cho PR merged và declined?**  
`pullrequest:fulfilled` cho Merged và `pullrequest:rejected` cho Declined.

**5. `X-Hook-UUID` khác `repository.uuid` thế nào?**  
Hook UUID xác định subscription gửi; repository UUID xác định kho mã nguồn là đối tượng sự kiện.

**6. Tại sao không dùng `pullrequest.id` đơn độc làm global key?**  
Các repo khác nhau có thể có cùng số PR; cần ghép repository ID với PR ID.

**7. `actor` có phải luôn là tác giả commit không?**  
Không. Actor là người/tài khoản gây hành động; Git commit author có thể khác.

**8. Khi `push.changes[0].new=null`, nên hiểu gì?**  
Có thể ref vừa bị xóa; kiểm tra `closed` và `old`, không đọc tiếp `new.target.hash`.

**9. Khi `truncated=true`, có thể đếm số commit push bằng độ dài `commits[]` không?**  
Không. Mảng bị giới hạn; hơn nữa, tạo branch có thể làm array chứa commit cũ của ref.

**10. Vì sao phải tính HMAC trên raw body?**  
Vì thay đổi whitespace/thứ tự key/encoding sau parse có thể tạo bytes khác, khiến hash không còn tương ứng chữ ký Bitbucket gửi.

**11. `X-Hub-Signature` có luôn xuất hiện không?**  
Không. Bitbucket chỉ tạo header khi webhook có secret.

**12. Vì sao receiver trả 2xx không chứng minh build đã thành công?**  
2xx chỉ xác nhận xử lý HTTP/queue theo thiết kế; build/deploy là tác vụ riêng cần trạng thái và bằng chứng riêng.

**13. Làm sao tránh deploy hai lần khi một PR merged phát sinh nhiều events?**  
Tách event notification khỏi release orchestrator, dùng business idempotency theo repo/revision/artifact/environment và đối chiếu trạng thái thực tế.

**14. Nếu webhook đến trễ, nên dùng branch name hay commit SHA để build revision cụ thể?**  
Dùng commit SHA được xác minh, không tự lấy HEAD hiện tại của branch nếu muốn build đúng revision của event.

**15. Event `repo:commit_status_updated` có nghĩa deployment production thành công không?**  
Không. Đó là trạng thái commit/build, không thay thế metadata deployment và kiểm tra runtime.

**16. Nếu payload có field mới sau khi Atlassian cập nhật API, parser nên làm gì?**  
Chấp nhận trường bổ sung không ảnh hưởng an toàn, validate nghiêm những trường bắt buộc của event và theo dõi tài liệu/changelog, tránh crash vì strict schema không cần thiết.

## Tài liệu tham khảo

1. [Event payloads — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — Headers, `repo:push`, PR events, build status, common entities, OTel pipeline traces.
2. [Manage webhooks — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — Cấu hình webhook, triggers, Secret và `X-Hub-Signature`, xác minh HMAC raw body.
3. [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/) — Request history, retry, timeout và giới hạn kích thước payload.
4. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — Tra event catalog qua `/hook_events` và cấu trúc subscription.
5. [Bitbucket Cloud REST API — Repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — API tạo/cập nhật/list webhook và scope truy cập.
6. [New Request Changes webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/announcement-new-request-changes-webhooks/) — Hai event `pullrequest:changes_request_created` và `pullrequest:changes_request_removed`.
7. [Bitbucket Forge events reference — Atlassian Developer](https://developer.atlassian.com/platform/forge/events-reference/bitbucket/) — **Hệ event khác** dành cho Forge; dùng để phân biệt với repository webhook HTTP thông thường.

## Tóm tắt

Để đọc webhook Bitbucket chính xác, cần phân biệt **HTTP event/delivery metadata** với **định danh đối tượng nghiệp vụ**. `X-Event-Key` quyết định cách parse; `X-Hook-UUID` và `X-Request-UUID` hỗ trợ xác định webhook và lần gửi; `repository.uuid`, `pullrequest.id`, branch name và **commit SHA** định danh thứ mà hệ thống thực sự cần xử lý. Với `repo:push`, luôn lặp `push.changes[]`, xử lý `old/new=null`, `created/closed/forced` và `commits[]` bị giới hạn. Với sự kiện PR, phân biệt nguồn/đích, approval, merged và declined; **merge không đồng nghĩa deployment**. Mọi receiver cần **xác minh HMAC trên raw body**, giới hạn repository/loại sự kiện, lưu queue an toàn, xử lý retry/idempotency và đối chiếu trạng thái qua API/Pipelines trước những hành động quan trọng. Những nguyên tắc này giúp tích hợp Bitbucket với CI/CD, hệ thống thông báo và quy trình DevOps đáng tin cậy, an toàn và truy vết được.


