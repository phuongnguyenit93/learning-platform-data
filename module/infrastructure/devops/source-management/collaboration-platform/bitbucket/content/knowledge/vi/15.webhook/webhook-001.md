# Nguyên lý webhook và lựa chọn sự kiện push hoặc pull request

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển cộng tác thông qua workspace, repository Git, branch, pull request (PR), code review và Bitbucket Pipelines. Ngoài thao tác trực tiếp trên giao diện, một hệ thống khác có thể cần biết **ngay khi có push hoặc khi PR thay đổi** để chạy kiểm tra, tạo thông báo, cập nhật bảng theo dõi hay triển khai quy trình nội bộ. **Webhook** là cơ chế Bitbucket chủ động gửi thông báo HTTP đến hệ thống đó khi sự kiện được chọn xảy ra.

Sau bài học trong chương **Webhook**, bạn có thể:

- Giải thích webhook theo mô hình **sự kiện → HTTP POST → máy nhận → xử lý** và phân biệt với polling hoặc tự động chạy Bitbucket Pipelines.
- Biết các thành phần cấu hình: **subject, events, URL, Active và secret**.
- Chọn đúng trigger **`repo:push`** hoặc họ sự kiện **`pullrequest:*`** cho nhu cầu cụ thể.
- Đọc những trường cơ bản trong payload và header, nhận diện branch, commit, PR ID, source/destination và loại hành động.
- Tạo webhook ở repository thử nghiệm, kiểm tra request log và phản hồi của endpoint.
- Hiểu tại sao một quy trình có thể nhận nhiều sự kiện liên quan; thiết kế **idempotency**, lọc nhánh và xử lý bất đồng bộ.
- Bảo vệ webhook bằng HTTPS, **HMAC signature**, giới hạn quyền và cách lưu secret an toàn.
- Xử lý lỗi webhook không gửi, không tới đích, timeout, trả 4xx/5xx hoặc nhận payload không như dự kiến.

> **Phạm vi:** Bài áp dụng cho **Bitbucket Cloud** tại `https://bitbucket.org` và webhook được quản lý ở **repository**. Giao diện, giới hạn và danh sách event có thể được Atlassian cập nhật. Bitbucket Data Center có endpoint, cách cấu hình và cơ chế ký khác. Không tự kích hoạt webhook production hoặc đưa dữ liệu repository private đến dịch vụ công khai không được ủy quyền.

## 2. Nguyên lý webhook: Bitbucket gửi thông báo khi có sự kiện

### 2.1. Cấu trúc cơ bản

Webhook gồm ba thành phần chính:

1. **Subject:** Tài nguyên phát sinh sự kiện, trong luồng thực hành là **repository Bitbucket**.
2. **Events:** Một hoặc nhiều sự kiện mà máy nhận muốn đăng ký, mặc định thường là **Repository push**.
3. **URL:** Địa chỉ HTTPS của endpoint tiếp nhận **HTTP POST chứa JSON payload**.

```text
Lập trình viên push commit hoặc tạo pull request
                  |
                  v
         Bitbucket Cloud
         (repository cụ thể)
                  |
          Kiểm tra webhook active
          và danh sách events
                  |
                  v
        POST https://hooks.example.invalid/bitbucket
        Headers: X-Event-Key, X-Request-UUID, ...
        Body: JSON mô tả sự kiện
                  |
                  v
           Webhook receiver
        1. Kiểm tra HMAC signature
        2. Xác định event + repository + branch/PR
        3. Phát hiện sự kiện trùng
        4. Đưa công việc vào hàng đợi
        5. Trả HTTP 2xx nhanh
                  |
                  v
          Worker thực thi tác vụ
        - Gửi thông báo review
        - Đồng bộ dashboard
        - Gọi CI được ủy quyền
```

Webhook là dạng **push-based notification**: Bitbucket gửi request khi có sự kiện thay vì hệ thống ngoài liên tục gọi REST API để hỏi “có thay đổi chưa?”.

Một delivery thành công chỉ chứng minh **endpoint đã nhận request và trả phản hồi**. Nó **không tự chứng minh** tác vụ phía sau đã xử lý xong, test đã pass hoặc PR đủ điều kiện merge.

### 2.2. So sánh webhook, polling và Bitbucket Pipelines

| Phương án | Cơ chế | Phù hợp khi |
| --- | --- | --- |
| **Webhook** | Bitbucket gửi JSON event tới URL đã đăng ký. | Thông báo ứng dụng ngoài, đồng bộ dữ liệu, kích hoạt worker khi có event. |
| **REST API polling** | Ứng dụng ngoài chủ động gọi API theo lịch để tìm thay đổi. | Cần đối soát, khôi phục sự kiện lỡ hoặc nguồn không hỗ trợ webhook. |
| **Bitbucket Pipelines** | Bitbucket chạy step CI/CD theo trigger/cấu hình pipeline. | Build, test, kiểm tra mã, deploy có kiểm soát trong luồng Git/PR. |
| **Merge checks** | Kiểm tra điều kiện trước khi cho merge PR. | Bảo vệ nhánh đích bằng approvals, build, task theo chính sách. |

**Không đánh đồng:** Việc gửi `repo:push` sang một endpoint ngoài **không tự khởi chạy Bitbucket Pipelines**. Pipelines có **trigger riêng** theo cấu hình `bitbucket-pipelines.yml`; webhook có thể dùng để kích hoạt một CI **bên ngoài** nếu máy nhận được ủy quyền.

## 3. Chọn sự kiện `repo:push` khi nào?

### 3.1. Ý nghĩa chính xác của repository push

Event key là **`repo:push`**. Bitbucket phát sự kiện khi có push làm thay đổi Git refs của repository, chẳng hạn:

- Push commit mới lên nhánh `feature/login`.
- Push commit trực tiếp lên `main` nếu được cho phép.
- Push tag.
- Tạo hoặc xóa branch thông qua thay đổi ref được push.
- Force-push (khi policy cho phép).
- Một thao tác merge PR tạo thay đổi ở nhánh đích có thể dẫn đến event push liên quan.

**Đúng nhu cầu sử dụng:** “Một ref Git vừa đổi, hệ thống nào cần phản ứng?” Ví dụ cập nhật mirror chỉ đọc, làm mới index tìm kiếm mã, chạy kiểm tra thay đổi code hoặc thông báo có commit mới.

**Không đủ nếu câu hỏi là:** “Ai đã yêu cầu review?”, “PR được approve chưa?”, “PR vừa bị decline?” Những sự kiện này thuộc vòng đời PR, không thể suy ra an toàn chỉ từ việc branch đổi.

### 3.2. Những trường quan trọng trong payload push

Tài liệu Atlassian mô tả payload `repo:push` bao gồm:

- `actor`: người thực hiện thao tác được ghi nhận trong Bitbucket.
- `repository`: repository đã nhận thay đổi, ví dụ `full_name`.
- `push.changes[]`: danh sách các ref bị thay đổi.
- `changes[].old` và `changes[].new`: trạng thái trước và sau của ref.
- `created`, `closed`, `forced`: cờ ref mới, ref bị đóng/xóa hoặc force-push.
- `commits` và `truncated`: tập commit tóm tắt trong payload; **mảng commits chỉ gồm tối đa 5 commit gần nhất**. Khi `truncated=true`, phải truy vấn thêm qua API nếu cần danh sách đầy đủ.

Ví dụ **JSON rút gọn** để đọc cấu trúc (không phải payload đầy đủ):

```json
{
  "actor": { "display_name": "Linh" },
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/login",
          "target": { "hash": "a1b2c3d" }
        },
        "old": {
          "type": "branch",
          "name": "feature/login",
          "target": { "hash": "8e9f0a1" }
        },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [
          { "hash": "a1b2c3d", "message": "Add login validation" }
        ],
        "truncated": false
      }
    ]
  }
}
```

**Kiểm tra an toàn trước khi xử lý:** `push.changes` là **mảng**, không giả định chỉ một ref. Khi xóa branch, `new` có thể là `null`; khi tạo branch, `old` có thể là `null`. Với branch bị xóa hoặc force-push, không tự chạy deploy bằng cách giả định `new.target.hash` luôn tồn tại.

### 3.3. Lọc branch ở phía receiver

Khi webhook đăng ký `repo:push`, Bitbucket có thể gửi cho **mọi branch/tag** trong repository phù hợp. Nếu chỉ muốn chạy job khi push `main`, phía receiver cần duyệt `changes[]` và kiểm tra:

```text
event = repo:push
repository.full_name = nhom-san-pham/api-service
change.new != null
change.new.type = branch
change.new.name = main
change.closed = false
```

Những điều kiện trên giúp bỏ qua tag, branch tính năng, xóa nhánh hoặc dữ liệu không phù hợp. Chỉ được dùng **tên branch từ payload** sau khi **xác minh chữ ký và nguồn dữ liệu**; không truyền trực tiếp chuỗi branch vào câu lệnh shell không được kiểm soát.

## 4. Chọn sự kiện pull request khi nào?

PR biểu diễn **đề xuất đưa thay đổi từ source branch vào destination branch** và mang metadata về reviewer, thảo luận và trạng thái merge. Bitbucket Cloud có các event key thường dùng:

| Event key | Khi phát sinh | Ví dụ tác vụ nhận thông báo |
| --- | --- | --- |
| **`pullrequest:created`** | Tạo PR mới. | Báo nhóm reviewer, tạo mục review trong dashboard. |
| **`pullrequest:updated`** | Có cập nhật PR. | Làm mới thông tin PR; kiểm tra chi tiết trước khi quyết định làm gì. |
| **`pullrequest:approved`** | Một reviewer approve PR. | Cập nhật hiển thị trạng thái review. |
| **`pullrequest:unapproved`** | Reviewer bỏ approval. | Xóa trạng thái đã phê duyệt trong dashboard ngoài. |
| **`pullrequest:changes_request_created`** | Có yêu cầu thay đổi của reviewer. | Đánh dấu PR cần sửa. |
| **`pullrequest:changes_request_removed`** | Yêu cầu thay đổi được gỡ. | Đồng bộ lại tình trạng review. |
| **`pullrequest:fulfilled`** | PR được **merged**. | Thông báo thay đổi đã tích hợp; đồng bộ trạng thái phát hành. |
| **`pullrequest:rejected`** | PR được **declined**. | Đóng nhiệm vụ review bên ngoài. |
| **`pullrequest:comment_created`** | Có bình luận PR mới. | Thông báo thảo luận cho nhóm. |

Danh sách đầy đủ còn có comment updated/deleted và các loại event khác trong **Manage webhooks / Event payloads**. Chỉ bật những event thực sự cần để giảm traffic, duplicate notification và quyền không cần thiết.

### 4.1. Dữ liệu trong payload PR

Payload `pullrequest:created`, `pullrequest:updated` hoặc `pullrequest:fulfilled` thường có:

- `actor`: người thực hiện hành động;
- `repository`: repository được Bitbucket gắn với event;
- `pullrequest`: thông tin PR như `id`, `title`, `state`, `source`, `destination`, `links`.

Ví dụ **rút gọn**:

```json
{
  "actor": { "display_name": "Minh" },
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "pullrequest": {
    "id": 36,
    "title": "Add login validation",
    "state": "OPEN",
    "source": {
      "branch": { "name": "feature/login" }
    },
    "destination": {
      "branch": { "name": "main" }
    }
  }
}
```

Trong PR từ fork, **source repository có thể khác destination repository**; nên đọc các trường repository trong source/destination khi cần thay vì giả định chỉ có một repo. Khi nhận `pullrequest:updated`, không suy rằng PR đã merge; muốn thông báo merge, ưu tiên `pullrequest:fulfilled`.

### 4.2. Lưu ý push và PR không tương đương

Một lập trình viên có thể:

1. Push branch `feature/login` → có `repo:push`.
2. Mở PR `#36` → có `pullrequest:created`.
3. Tiếp tục push commit vào source branch → vẫn có `repo:push`, và tùy thay đổi có thể có thêm cập nhật PR.
4. Reviewer approve → có `pullrequest:approved`, **không** bắt buộc có push.
5. Merge PR → có `pullrequest:fulfilled`; hành động tạo commit/cập nhật ref đích cũng có thể tạo tín hiệu push.

Nếu ứng dụng ngoài **đăng ký cả `repo:push` lẫn `pullrequest:fulfilled`** và cả hai đều khởi chạy “deploy main”, một lần merge có thể khiến **hai job deploy** bị xếp hàng. Đây là lỗi **trùng tác vụ do thiết kế trigger**, không phải nhất thiết Bitbucket gửi nhầm.

> **Quy tắc lựa chọn:** Cần biết **Git ref nào vừa đổi** → `repo:push`. Cần biết **trạng thái PR cụ thể** → họ event `pullrequest:*`. Cần cả hai → đăng ký cả hai nhưng đặt bộ lọc, idempotency và trách nhiệm riêng cho từng luồng.

## 5. Ma trận chọn trigger theo mục tiêu

| Mục tiêu của hệ thống ngoài | Trigger nên ưu tiên | Phân biệt và lưu ý |
| --- | --- | --- |
| Chạy CI ngoài mỗi khi có commit trên branch tính năng | `repo:push` | Lọc branch, `new.target.hash`; tránh dùng commit thiếu do `truncated`. |
| Chỉ cập nhật mirror hoặc cache khi `main` thay đổi | `repo:push` | Lọc `main`; cần kể cả thay đổi do merge PR hoặc push hợp lệ khác. |
| Báo reviewer khi PR mới mở | `pullrequest:created` | Không dùng mọi push vì push không nhất thiết có PR. |
| Đồng bộ metadata PR sang dashboard | `pullrequest:created`, `pullrequest:updated` | Xử lý trạng thái như nguồn dữ liệu PR; chống gửi thông báo dư thừa. |
| Gửi cảnh báo khi reviewer yêu cầu chỉnh sửa | `pullrequest:changes_request_created` | Không suy ra từ push hoặc từ số commit. |
| Ghi nhận PR đã merge | `pullrequest:fulfilled` | Kiểm tra destination repo/branch trước khi đánh dấu release. |
| Ghi nhận PR bị decline | `pullrequest:rejected` | Không nhầm với merge. |
| Gửi thông báo có bình luận review mới | `pullrequest:comment_created` | Không cần đăng ký toàn bộ event comment nếu chỉ dùng created. |
| Kích hoạt deploy production sau khi code thực sự có trên `main` | Thường `repo:push` đã lọc `main`, hoặc `pullrequest:fulfilled` khi chính sách chỉ deploy do PR merge | Chọn **một tín hiệu chính**; cần checks/quyền trước khi deploy, chống trùng và xác minh commit. |
| Yêu cầu PR đạt approval/build trước khi merge | **Merge checks**, không chỉ webhook | Webhook ngoài có thể hỗ trợ thông tin, không mặc nhiên cưỡng chế merge. |

**Không có sự kiện “tốt nhất” cho mọi hệ thống.** Trigger được chọn theo **sự thật nghiệp vụ cần biết**, không theo tên event nghe giống quy trình nhóm.

## 6. Hướng dẫn cấu hình webhook trên repository Bitbucket Cloud

### 6.1. Chuẩn bị

1. Có quyền **repository Admin** để tạo webhook trong repository Bitbucket Cloud.
2. Chọn đúng workspace/repository thử nghiệm, ví dụ `nhom-san-pham/api-service-lab`.
3. Chuẩn bị **HTTPS endpoint** của ứng dụng nhận với chứng chỉ TLS hợp lệ từ CA được tin cậy.
4. Thiết kế event cần nhận, chẳng hạn chỉ `Repository push` hoặc `Pull request created/merged`.
5. Tạo **secret ngẫu nhiên entropy cao**, lưu trong secret manager an toàn và bảo đảm receiver có thể dùng để kiểm tra HMAC.
6. Thống nhất ai chịu trách nhiệm xử lý, bảo mật log và giới hạn mức dữ liệu gửi đến endpoint.

Bitbucket Cloud cho tạo tối đa **50 webhooks trên mỗi repository** theo tài liệu hỗ trợ. Tránh tạo nhiều webhook trùng mục đích; thay vào đó có thể xây dựng một receiver an toàn để định tuyến nội bộ khi phù hợp.

### 6.2. Các bước trên giao diện

1. Mở repository Bitbucket Cloud.
2. Chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, chọn **Webhooks**.
4. Chọn **Add webhook**.
5. Nhập **Title** dễ nhận biết, ví dụ `Notify PR review dashboard`.
6. Nhập **URL** HTTPS của endpoint được cấp phép, ví dụ `https://hooks.example.invalid/bitbucket`.
7. Nhập **Secret** (được khuyến nghị) để Bitbucket ký payload. **Không nhét secret vào query string URL**.
8. Giữ **Active** được chọn nếu muốn nhận event ngay sau khi lưu.
9. Trong **Triggers**, mặc định thường là **Repository push**. Nếu muốn PR, chọn **Choose from a full list of triggers**, bỏ event không cần và chọn event PR phù hợp.
10. Kiểm tra cài đặt TLS, giữ **certificate verification bật**. Không chọn **Skip certificate verification** cho endpoint production.
11. Chọn **Save** và xác nhận webhook xuất hiện trong danh sách.

Chỉ admin của repository mới được tạo webhook trong luồng UI này. API Webhooks cũng có khả năng quản lý bằng token có scope phù hợp và đôi khi cần thêm scope tương ứng với loại event; việc một token đọc được repository không tự cho phép tạo webhook.

### 6.3. Chọn quyền và phạm vi phù hợp

Webhook có thể được cấu hình ở cấp repository qua UI. REST API cũng có cấu trúc **workspace webhooks**, có thể nhận sự kiện từ nhiều repository trong workspace, nhưng phạm vi đó rộng hơn và cần quản trị phù hợp. Với mục tiêu học tập, hãy bắt đầu bằng **repository webhook** để kiểm soát nơi phát sinh event.

Không đưa webhook tới endpoint của bên thứ ba chỉ vì dịch vụ đó cung cấp “URL test” nếu payload có thể chứa tên repository private, commit message, đường dẫn hoặc dữ liệu nhạy cảm. Dùng endpoint nội bộ/được phê duyệt hoặc môi trường thử nghiệm không có dữ liệu bí mật.

## 7. Đọc request HTTP và các header quan trọng

Bitbucket gửi webhook bằng **HTTP POST** với body JSON. Những header quan trọng được tài liệu Atlassian mô tả:

| Header | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| **`X-Event-Key`** | Event key, ví dụ `repo:push` hoặc `pullrequest:created`. | Router chọn nhánh xử lý đúng loại sự kiện. |
| **`X-Hook-UUID`** | Định danh webhook đã tạo event. | Phân biệt các hook/nguồn được cấu hình. |
| **`X-Request-UUID`** | Định danh request/delivery. | Đối soát request logs và hỗ trợ nhận diện replay/duplicate. |
| **`X-Attempt-Number`** | Số lần thử gửi request. | Biết đây là lần đầu hay retry; không tạo side effect trùng. |
| **`X-Hub-Signature`** | HMAC của **raw request body**, chỉ có khi webhook có secret. | Xác minh integrity và nguồn gửi trước khi parse/xử lý. |

Ví dụ khái niệm:

```http
POST /bitbucket HTTP/1.1
Host: hooks.example.invalid
Content-Type: application/json
X-Event-Key: pullrequest:created
X-Hook-UUID: {webhook-uuid}
X-Request-UUID: {delivery-uuid}
X-Attempt-Number: 1
X-Hub-Signature: sha256=<64-hex-characters>

{ "repository": { "full_name": "nhom-san-pham/api-service" },
  "pullrequest": { "id": 36 } }
```

Header và body trên là **ví dụ rút gọn**, không phải request thực tế có chữ ký hợp lệ. Đặc biệt, `X-Hub-Signature` chỉ hiện khi webhook được cấu hình **Secret**.

### 7.1. Response nào được coi là nhận thành công?

Receiver nên:

1. Đọc giới hạn dung lượng body, xác minh signature, nhận diện event và repo.
2. Ghi nhận/đưa công việc vào queue một cách an toàn và bền vững.
3. Trả **HTTP 2xx** nhanh để Bitbucket biết delivery đã được tiếp nhận.
4. Cho worker xử lý nghiệp vụ tiếp theo mà không giữ kết nối HTTP quá lâu.

Bitbucket có timeout khoảng **10 giây** nếu chưa nhận phản hồi. Khi endpoint trả status **5xx**, Bitbucket có thể tự thử lại **tối đa hai lần nữa**. Không thiết kế dựa trên giả định mọi lỗi mạng, 4xx hay timeout đều được retry giống 5xx; cần xem Request logs để biết delivery thực sự.

**Quan trọng:** Nếu receiver trả 2xx trước khi **lưu bền vững** event, sau đó process chết, tác vụ có thể bị mất mà Bitbucket vẫn ghi delivery thành công. Vì vậy chỉ trả success khi hệ thống đã tiếp nhận event đáng tin cậy; phần xử lý nặng diễn ra sau qua queue/worker.

## 8. Xác thực webhook bằng HMAC và TLS

### 8.1. Tại sao cần secret?

Webhook URL có thể bị dò hoặc bị lộ. Một đối tượng không được phép có thể thử gửi HTTP POST giả `repo:push`, ví dụ yêu cầu CI deploy một commit không tồn tại. Vì thế **không tin nội dung JSON hoặc header event chỉ vì request tới đúng URL**.

Bitbucket Cloud hỗ trợ secret được đặt khi tạo hoặc sửa webhook:

- Bitbucket tính **HMAC trên raw request body** với secret đã lưu.
- Hệ thống nhận tính lại HMAC bằng **cùng secret** và thuật toán trong header.
- Kết quả được so sánh bằng hàm **constant-time/timing-safe**.
- Chỉ sau khi chữ ký đúng mới tin và xử lý payload, đồng thời kiểm tra repository/event/branch được phép.

Hiện tài liệu Atlassian dùng **SHA-256**, header dạng `X-Hub-Signature: sha256=<hex-digest>`. Không hardcode “payload đã parse rồi stringify lại” vì chỉ đổi whitespace hoặc thứ tự trường cũng làm HMAC khác.

### 8.2. Mẫu receiver Node.js tối giản (minh họa)

Đoạn mã sau sử dụng Express và module `crypto` của Node.js, giả định dự án đã cài `express`. Đây là ví dụ hướng dẫn nhận `repo:push` và `pullrequest:created`, **không phải server production hoàn chỉnh**:

```javascript
const express = require('express');
const { createHmac, timingSafeEqual } = require('node:crypto');

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
if (!secret) throw new Error('Missing webhook secret');

// Giữ body nguyên bản, không parse JSON trước khi xác minh.
app.post('/bitbucket', express.raw({
  type: 'application/json',
  limit: '256kb'
}), (req, res) => {
  const signature = req.get('X-Hub-Signature') || '';
  const match = /^sha256=([0-9a-f]{64})$/i.exec(signature);
  if (!match || !Buffer.isBuffer(req.body)) {
    return res.sendStatus(401);
  }

  const expected = createHmac('sha256', secret).update(req.body).digest();
  const received = Buffer.from(match[1], 'hex');
  if (received.length !== expected.length ||
      !timingSafeEqual(received, expected)) {
    return res.sendStatus(401);
  }

  let payload;
  try {
    payload = JSON.parse(req.body.toString('utf8'));
  } catch {
    return res.sendStatus(400);
  }

  const event = req.get('X-Event-Key');
  const repo = payload.repository?.full_name;
  if (repo !== 'nhom-san-pham/api-service-lab') {
    return res.sendStatus(403);
  }

  if (event === 'repo:push') {
    const onMain = (payload.push?.changes || []).some(
      c => c.new?.type === 'branch' && c.new.name === 'main'
    );
    if (onMain) {
      // Production: lưu bền vững sự kiện vào queue và chống xử lý trùng.
      console.log('Accepted main push', req.get('X-Request-UUID'));
    }
  } else if (event === 'pullrequest:created') {
    // Production: enqueue review notification, dedupe theo PR/event.
    console.log('Accepted new PR', payload.pullrequest?.id);
  }

  // Demo: chỉ ghi log; thực tế chỉ trả 2xx khi queue lưu thành công.
  return res.sendStatus(204);
});

app.listen(3000, () => console.log('Receiver listening on 3000'));
```

**Giới hạn ví dụ:** Endpoint `localhost:3000` **không thể được Bitbucket Cloud gọi trực tiếp** từ Internet. Để thử trên Bitbucket, hệ thống cần một HTTPS endpoint được cấp phép và được định tuyến đến receiver. Mã trên chưa có queue, persistence, rate limiting, audit logging hoặc xác thực bổ sung; không dùng làm dịch vụ production nguyên trạng.

### 8.3. Bảo mật nâng cao

- **HTTPS:** dùng chứng chỉ CA tin cậy; không tắt certificate verification.
- **HMAC:** dùng secret ngẫu nhiên entropy cao, giữ trong secret manager, xoay vòng theo chính sách.
- **Allowlist IP:** có thể bổ sung danh sách IP của Bitbucket Cloud theo tài liệu, nhưng không thay thế HMAC và phải cập nhật khi Atlassian thay đổi IP.
- **Giới hạn body:** webhook payload có giới hạn khoảng **256 KB** theo tài liệu hỗ trợ; receiver cũng nên giới hạn kích thước đầu vào.
- **Chống SSRF/command injection:** không đưa commit message, branch name hoặc link payload vào shell, request URL hay database query mà không kiểm tra/escape.
- **Không log bí mật:** không in raw payload hoặc header chữ ký/token vào log production khi chưa loại dữ liệu nhạy cảm.
- **Nguyên tắc quyền tối thiểu:** receiver chỉ có quyền gọi CI và API cần thiết, không dùng tài khoản workspace Admin chỉ để gửi thông báo.
- **Khi thay secret:** cập nhật secret phía receiver và phía Bitbucket theo quy trình đồng bộ, tránh gián đoạn; secret đã lưu trong Bitbucket không thể xem lại ở UI.

## 9. Chống xử lý trùng và thiết kế tin cậy

### 9.1. Vì sao một sự kiện có thể tới nhiều lần?

Webhook hoạt động qua mạng và có retry; Bitbucket gửi thêm attempt khi nhận lỗi server phù hợp. Đồng thời một hành động người dùng có thể tạo **nhiều event khác loại**. Ví dụ merge PR có thể phát `pullrequest:fulfilled` và gây thay đổi `main` dẫn đến `repo:push`.

Do đó:

1. **Dedupe delivery:** dựa trên `X-Hook-UUID` và `X-Request-UUID`/ID event trong log để phát hiện cùng request được gửi lại.
2. **Dedupe nghiệp vụ:** tạo khóa theo **repository + event + entity + revision**, ví dụ `repo-full-name:push:main:commit-hash` cho deploy `main` hoặc `repo-full-name:pr-merged:pr-id` cho thông báo merge.
3. **Gắn commit cụ thể:** khi khởi chạy job, lưu hash nguồn từ payload và xác minh nó còn hợp lệ trước tác vụ quan trọng.
4. **Không giả định thứ tự delivery:** nhiều sự kiện có thể xử lý đồng thời/khác thứ tự; khi cần quyết định mới nhất nên hỏi lại REST API.
5. **Xử lý replay:** chỉ chấp nhận event được ký đúng, thuộc repository đúng, không cho thực thi lại tác vụ phá hủy/triển khai nếu đã có kết quả.

**Ví dụ:** Deploy dựa trên `repo:push` của `main` dùng khóa `deploy:api-service:main:a1b2c3d`. Nếu receiver nhận lại cùng push hoặc cùng hash từ con đường PR-merge, hệ thống không tạo một lần deploy thứ hai ngoài ý muốn.

### 9.2. Hàng đợi và thời gian phản hồi

Với công việc kéo dài như chạy test, phân tích mã hay gửi yêu cầu deployment:

```text
Webhook HTTP POST
    |
    +--> Kiểm tra HMAC + input
    |
    +--> Lưu queue/dedupe transaction
    |
    +--> HTTP 2xx nhanh (sau khi nhận bền vững)
                       |
                       v
                  Worker tiêu thụ
                   - Retry nội bộ có giới hạn
                   - Ghi trạng thái/job ID
                   - Xử lý dead-letter nếu cần
```

Không giữ kết nối webhook cho đến khi toàn bộ pipeline chạy xong; Bitbucket có thời hạn phản hồi. Phía receiver cần tự quản lý retry sau khi đã xác nhận nhận event.

## 10. Theo dõi delivery và khắc phục lỗi

Bitbucket Cloud cung cấp **Request logs** cho webhook. Khi webhook không kích hoạt như mong đợi:

1. Mở **Repository → Settings → Webhooks**.
2. Mở webhook cần kiểm tra rồi chọn **View requests**.
3. Chọn **Enable history** nếu chưa bật; theo tài liệu, history chỉ ghi **những request mới sau khi bật**, không tự phục hồi log cũ.
4. Tạo một sự kiện được phép trên repository thử nghiệm.
5. Chọn **Load new requests** nếu cần; xem **event, thời điểm, trạng thái và View details**.
6. Mở chi tiết để so sánh request headers/body, HTTP response và các attempts.

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có request trong lịch sử | Webhook inactive, chưa chọn đúng event, chưa bật history, sự kiện không thuộc repo | Kiểm tra Active, Triggers, repo đúng và thời điểm bật history. |
| Có `repo:push` nhưng không có PR notification | Chỉ chọn Repository push hoặc chưa có PR event phù hợp | Bật `pullrequest:created`/`updated`/`fulfilled` tùy mục tiêu. |
| Có PR created nhưng receiver không xử lý | Router không đọc `X-Event-Key`, sai kiểm tra JSON/payload | Xem Request details, match đúng event key và schema PR. |
| Trả HTTP **401/403** | Secret sai/HMAC lỗi, repo không được cho phép hoặc endpoint cần auth khác | Kiểm tra secret, raw body, kiểm tra repo allowlist và reverse proxy. |
| Trả HTTP **404** | Sai URL/path hoặc endpoint chưa deploy | So sánh URL đã cấu hình và route của ứng dụng. |
| Trả HTTP **5xx**, có nhiều attempts | Receiver bị lỗi, queue/database không sẵn sàng | Xem log ứng dụng, sửa lỗi; Bitbucket có thể thử lại tối đa 2 lần. |
| **TIMEOUT** | Endpoint chậm hoặc không trả response trong khoảng 10 giây | Đưa việc nặng vào queue, trả 2xx nhanh sau khi nhận bền vững. |
| **NETWORK ERROR** | DNS, firewall, TLS hoặc URL không reachable | Kiểm tra HTTPS, chứng chỉ, DNS, allowlist IP và kết nối Internet. |
| Event không xuất hiện khi push rất lớn | Payload vượt khoảng 256 KB | Kiểm tra kích thước; cân nhắc REST API để đối soát. |
| Signature không khớp | Đọc body sau khi parse/stringify, nhầm secret hoặc encoding | Dùng raw UTF-8 bytes, đúng hash và so sánh timing-safe. |
| Nhận push nhưng branch null | Branch bị xóa, `new=null` | Kiểm tra `closed`/`new` trước khi dùng target hash. |
| Chỉ thấy 5 commits trong push lớn | Payload `commits` bị cắt | Đọc `truncated` và lấy danh sách đầy đủ qua API nếu cần. |
| Một merge tạo hai thông báo/deploy | Đăng ký cả push và PR merged | Lọc mục tiêu, một tín hiệu chính và idempotency theo commit/PR. |

Đừng ghi nguyên payload private repository lên các trang hỗ trợ công khai. Khi nhờ admin, cung cấp **webhook UUID, event key, request UUID, attempt number, HTTP status, timestamp** và log đã che nội dung nhạy cảm.

## 11. Bài thực hành có hướng dẫn

**Bối cảnh:** Nhóm phát triển repository private `nhom-san-pham/api-service-lab` có quyền tạo webhook trên repository thử nghiệm. Có hai yêu cầu:

- **Yêu cầu A:** Khi lập trình viên push commit mới vào `feature/*`, ứng dụng CI bên ngoài ghi nhận commit mới để lên lịch test.
- **Yêu cầu B:** Khi PR mới được tạo vào `main`, dashboard review nhận thông báo; khi PR được merge, dashboard cập nhật trạng thái “merged”.

### Phần A — Quyết định trigger

| Yêu cầu | Event key | Bộ lọc ở receiver |
| --- | --- | --- |
| A: Push code vào branch tính năng | `repo:push` | `changes[].new.type=branch` và tên bắt đầu bằng `feature/`; bỏ branch deleted. |
| B1: PR mới tạo | `pullrequest:created` | `pullrequest.destination.branch.name=main` và repository đúng. |
| B2: PR được merge | `pullrequest:fulfilled` | Kiểm tra PR ID/destination, không nhầm với rejected. |

Không dùng `pullrequest:updated` làm dấu hiệu chắc chắn “đã merge”: đó là event cập nhật PR, không phải event merge chuyên biệt.

### Phần B — Cấu hình

1. Chọn HTTPS endpoint **của môi trường thử nghiệm được phê duyệt** và triển khai receiver có HMAC verification.
2. Tại **Repository settings → Webhooks**, tạo webhook tên `Development event receiver`.
3. Điền URL, secret, bật Active và chọn **Repository push**, **Pull request created** và **Pull request merged**.
4. Bật request history để quan sát các delivery tiếp theo.
5. Xác nhận HMAC hợp lệ trước khi nhận JSON; ghi log ngắn gọn gồm request UUID và event key.

### Phần C — Phát sự kiện thử nghiệm hợp lệ

Thực hiện trên repository **đã được giao quyền Write**, không trên nhánh production:

```bash
# Trong clone repository thử nghiệm:
git fetch origin
git switch -c feature/webhook-demo origin/main

# Chỉnh một tệp tài liệu hoặc test đã được nhóm cho phép.
git status
git diff
git add docs
git commit -m "docs: demonstrate Bitbucket webhook events"
git push -u origin feature/webhook-demo
```

Lệnh minh họa giả định có nội dung đã sửa dưới `docs/`. Nếu không có thay đổi, Git sẽ không tạo commit; không tạo commit rỗng chỉ để ép event trên repository sản xuất. Lệnh `git push` thực sự thay đổi repository từ xa; chỉ dùng với quyền và môi trường được ủy quyền.

Tiếp theo, tạo PR `feature/webhook-demo` → `main` qua giao diện. **Không cần merge PR để hoàn thành bài**, trừ khi nhóm cho phép thực hành `pullrequest:fulfilled` trên môi trường thử nghiệm.

### Phần D — Xem request logs và đối chiếu payload

1. Trong Webhooks → View requests, xác nhận có `repo:push` cho branch `feature/webhook-demo`.
2. Xem `push.changes[].new.name`, commit hash và `truncated`.
3. Khi tạo PR, xác nhận `pullrequest:created`, `pullrequest.id` và destination `main`.
4. Kiểm tra receiver không vô tình chạy job deploy `main` chỉ vì push branch tính năng.
5. Gửi lại cùng request trong **môi trường test do nhóm kiểm soát** nếu có công cụ, xác nhận dedupe ngăn tác vụ trùng.
6. Xác nhận HMAC sai bị từ chối (401) trong môi trường test và không tạo job.

### Phần E — Biên bản kết quả

| Nội dung | Giá trị cần ghi |
| --- | --- |
| Workspace / repository | Workspace, tên repo thử nghiệm |
| Webhook | Title, UUID, Active, URL đã che dữ liệu nhạy cảm |
| Events đã đăng ký | `repo:push`, `pullrequest:created`, `pullrequest:fulfilled` |
| Delivery | X-Request-UUID, X-Attempt-Number, HTTP status |
| Push | Branch, commit hash, kết quả lọc |
| PR | PR ID, source/destination, kết quả lọc |
| Security | HMAC có được xác minh, TLS hợp lệ không? |
| Độ tin cậy | Có dedupe, queue và xử lý timeout/5xx không? |
| Kết luận | Trigger có đáp ứng đúng mục tiêu không, còn việc nào cần sửa? |

## 12. Câu hỏi tự kiểm tra

1. Webhook khác polling REST API ở điểm nào?
2. Ba thành phần thiết yếu của webhook là gì?
3. Nếu muốn chạy CI ngoài khi bất kỳ branch nào nhận commit mới, nên chọn event nào?
4. Nếu muốn thông báo PR mới và PR đã merge, phải chọn event key nào?
5. `repo:push` có luôn chứa đầy đủ mọi commit của một lần push lớn không?
6. Khi `push.changes[].new=null`, receiver cần hiểu điều gì?
7. Vì sao cần kiểm tra cả `X-Event-Key`, repository và branch/PR ID?
8. `X-Hub-Signature` được tạo từ dữ liệu nào và xuất hiện khi nào?
9. Vì sao không nên trả 2xx trước khi event được lưu bền vững?
10. Nếu endpoint trả 5xx hoặc phản hồi sau 10 giây, Bitbucket làm gì?
11. Một PR merge có thể tạo cả PR event và push event không? Ngăn deploy trùng thế nào?
12. Nếu webhook trả 2xx, điều đó có đồng nghĩa CI đã thành công không?

## 13. Checklist hoàn thành

- [ ] Tôi diễn giải được cơ chế event-driven HTTP POST của webhook Bitbucket Cloud.
- [ ] Tôi phân biệt được webhook, REST polling, Pipelines và merge checks.
- [ ] Tôi biết các cấu hình subject, URL, Active, Secret và Triggers.
- [ ] Tôi chọn được `repo:push` cho thay đổi Git ref và `pullrequest:*` cho vòng đời PR.
- [ ] Tôi biết `pullrequest:fulfilled` là merged, `pullrequest:rejected` là declined.
- [ ] Tôi biết payload push có mảng `changes[]`, old/new nullable và commits có thể truncated.
- [ ] Tôi biết dùng `X-Event-Key`, `X-Request-UUID`, `X-Attempt-Number` và HMAC.
- [ ] Tôi kiểm tra signature trên raw body, dùng HTTPS và không log secret.
- [ ] Tôi thiết kế bộ lọc repo/branch/PR, idempotency và queue trước khi xử lý tác vụ.
- [ ] Tôi biết xem Webhook Request logs, timeout/5xx, lỗi TLS và lỗi kích thước payload.
- [ ] Tôi không coi một delivery thành công là build thành công hay PR đã được phép merge.
- [ ] Tôi chỉ thực hành trên repo và endpoint đã được ủy quyền.

Webhook giúp hệ sinh thái Bitbucket liên kết code review, công cụ CI ngoài, hệ thống thông báo và quy trình phát hành theo sự kiện. Thiết kế tốt bắt đầu bằng **chọn đúng event theo nhu cầu**, sau đó **xác minh payload, giới hạn phạm vi, chống trùng và ghi nhận kết quả** để workflow đáng tin cậy và an toàn.

## Tài liệu tham khảo chính thức

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Create and trigger a webhook tutorial — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-trigger-a-webhook/)
- [Troubleshoot Webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud REST API: Webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Bitbucket Cloud REST API: Repositories (including repository hooks) — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
