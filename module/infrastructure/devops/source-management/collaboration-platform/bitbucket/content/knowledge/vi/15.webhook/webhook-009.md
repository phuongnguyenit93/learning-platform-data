# Ngăn vòng lặp khi hệ thống nhận lại ghi dữ liệu về Bitbucket Cloud

> **Chương:** Webhook  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Thiết kế integration **Bitbucket Cloud → webhook receiver → Bitbucket Cloud REST API/Git push** mà không tạo vòng lặp sự kiện vô hạn. Ví dụ về workspace, repository, tài khoản bot, endpoint và event đều là giả định.

Một dịch vụ nhận sự kiện `pullrequest:comment_created` để phân tích các bình luận trong pull request (PR). Sau khi đọc bình luận, dịch vụ tự động đăng một comment phản hồi lên PR. Bitbucket lại phát `pullrequest:comment_created` cho comment mới, receiver lại phản hồi, và quá trình cứ lặp lại. Một hệ thống CI cũng có thể gặp vấn đề tương tự: nhận `repo:commit_status_updated`, đánh giá lại một commit rồi **ghi một build status mới** vào Bitbucket; lần ghi ấy sinh ra một sự kiện status tiếp theo.

Vòng lặp này không phải lỗi riêng của webhook. Nó là một **vòng phản hồi (feedback loop)** trong kiến trúc event-driven: **hành động đầu ra của consumer lại trở thành đầu vào kích hoạt chính consumer hoặc chuỗi consumer liên kết**. Nếu không có điểm dừng, integration có thể tạo hàng nghìn bình luận, gọi REST API liên tục, tăng chi phí CI, chạm rate limit hoặc làm nhiễu lịch sử review.

Bài học đi từ cách nhận diện đường nhân quả đến lựa chọn trigger tối thiểu, lọc sự kiện tự sinh, idempotency, so sánh trạng thái trước khi ghi, durable inbox/outbox, giám sát, kiểm thử và quy trình xử lý khi vòng lặp đã xảy ra.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **delivery retry**, **duplicate delivery**, **duplicate business action** và **feedback loop**.
2. Vẽ đồ thị nhân quả giữa `repo:push`, `pullrequest:*`, `repo:commit_status_*` và các lệnh ghi Bitbucket REST API/Git.
3. Xác định tình huống nào **có thể sinh event mới** khi receiver đăng comment, sửa PR, cập nhật commit status hoặc push commit.
4. Thiết kế webhook chỉ đăng ký sự kiện cần thiết; dùng allowlist theo repository, branch, actor và resource.
5. Xác minh HMAC webhook trước khi tin các trường trong payload; hiểu giới hạn của `actor` và marker tự gắn.
6. Dùng **idempotency key** dựa trên delivery và **business operation key** dựa trên tài nguyên/trạng thái để ngăn hai loại lặp khác nhau.
7. Thực hiện **read-before-write / desired-state reconciliation**, tránh ghi khi giá trị đã đúng.
8. Thiết kế receiver có queue, transaction và retry sao cho không tạo tác dụng phụ nhiều lần dù webhook bị gửi lại.
9. Biết khi nào dùng **cập nhật cùng một commit status/comment** thay vì tạo đối tượng mới trên mỗi event.
10. Xây dựng bộ test cho kịch bản có vòng tự kích hoạt và cả vòng lặp qua nhiều dịch vụ.

**Điều kiện thực hành:** Có quyền xem repository Bitbucket Cloud và một môi trường sandbox dùng để tạo webhook, PR/branch thử nghiệm hoặc commit status thử nghiệm. Việc ghi PR/comment/status và cấu hình webhook yêu cầu quyền, credential và scope thích hợp. Không thử gây vòng lặp trên workspace production.

## 2. Đồ thị nhân quả: từ webhook đến sự kiện mới

### 2.1. Vòng lặp trực tiếp

```text
Bitbucket Cloud                         Receiver / Bot
      │                                        │
      │ pullrequest:comment_created           │
      ├───────────────────────────────────────►│
      │                                        │
      │                     Xử lý mọi comment │
      │                                        │
      │◄───────────────────────────────────────┤
      │ REST API: POST PR comment mới          │
      │                                        │
      │ pullrequest:comment_created            │
      ├───────────────────────────────────────►│
      │                                        │
      │ ... lặp vô hạn ...                    │
```

Phát hiện quan trọng: lần request thứ hai **không chỉ là retry của request cũ**. Việc bot đăng comment đã tạo **một sự kiện Bitbucket mới**, có thể mang comment ID và request UUID khác. Chỉ dedup theo `X-Request-UUID` không giải quyết được vòng lặp này.

### 2.2. Vòng lặp gián tiếp qua nhiều hệ thống

```text
Bitbucket repo:push
        │
        ▼
Jenkins chạy test
        │
        ▼
Ghi commit status SUCCESSFUL lên Bitbucket
        │
        ▼
Bitbucket repo:commit_status_created/updated
        │
        ▼
Notification service gọi pipeline "kiểm tra lại"
        │
        ▼
Jenkins cập nhật commit status lần nữa
        │
        └───────────────────► Lặp
```

Không cần một process tự gọi lại chính nó mới gọi là loop. Nhiều integration có thể kết hợp thành **chu trình A → B → C → A**. Vì vậy chỉ kiểm tra "bot của tôi có xử lý event tự tạo không" đôi khi vẫn chưa đủ; cần xem **toàn bộ chuỗi tác dụng phụ**.

### 2.3. Điều kiện để thành vòng lặp

Một chu trình có nguy cơ không dừng khi đồng thời:

1. Một sự kiện đầu vào làm consumer **ghi dữ liệu** vào Bitbucket.
2. Hành động ghi tạo ra **một loại sự kiện mà hệ thống đang lắng nghe**.
3. Event mới đủ điều kiện khiến consumer thực hiện **thêm một lần ghi có ý nghĩa tương tự**.
4. Không có tiêu chí dừng: không lọc event, không nhận diện chính tác dụng phụ, không kiểm tra trạng thái đích, không giới hạn lặp.

Nếu consumer chỉ nhận `repo:push` và **ghi commit status**, thì ghi status **không phải là một `repo:push` mới**. Trong trường hợp này không tự hình thành vòng trực tiếp từ hai thao tác đó. Nhưng nếu webhook còn đăng ký `repo:commit_status_created`/`updated`, hoặc một service khác chuyển status event thành push/build, vòng có thể xuất hiện.

## 3. Những thao tác Bitbucket dễ tạo phản hồi

Mỗi loại ghi có tác dụng và event liên quan khác nhau. Không nên đoán rằng **mọi** REST API `PUT` đều phát cùng một event.

| Receiver ghi hoặc thực hiện | Event có thể liên quan | Rủi ro khi lắng nghe | Gợi ý phòng ngừa |
| --- | --- | --- | --- |
| **POST bình luận PR** | `pullrequest:comment_created` | Bot trả lời chính comment của bot | Không đăng ký comment nếu không cần; lọc bot/marker; chỉ ghi một kết quả trên mỗi phiên bản |
| **Cập nhật bình luận PR** | `pullrequest:comment_updated` | Bot chỉnh comment rồi xử lý lại chính bản cập nhật | So sánh nội dung; bỏ qua comment do bot quản lý |
| **Cập nhật metadata PR** (ví dụ title/description) | `pullrequest:updated` trong các loại cập nhật tương ứng | Receiver liên tục thêm/sửa cùng metadata | Reconcile desired state; không PUT khi không thay đổi |
| **Ghi commit/build status mới** | `repo:commit_status_created` | Consumer status tạo tiếp status | Lọc theo status key/producer; tránh lắng nghe status nếu không dùng |
| **Sửa commit/build status** | `repo:commit_status_updated` | Consumer đọc status, ghi lại không đổi hoặc liên tục đổi state | So sánh state/key; update đúng lúc; không ghi lại kết quả do chính mình phát |
| **Git push commit vào branch** | `repo:push` | Auto-format bot sửa file rồi push, tự kích hoạt lại | Bỏ qua commit do bot quản lý, không push nếu tree không đổi |
| **PR automation tạo PR khác** | `pullrequest:created` | Mỗi PR tạo một PR khác | Lưu correlation, kiểm tra PR đã tồn tại |
| **Automation thay đổi reviewer/PR state** | Các PR/review event tương ứng nếu Bitbucket phát | Chuỗi thông báo qua nhiều hệ thống | Chỉ xử lý chuyển trạng thái thực; không đăng ký all events |

Đây là bảng **rủi ro theo luồng**; việc một thao tác nhất định có phát event nào còn phụ thuộc loại thay đổi và hợp đồng API. Xác nhận qua **Event payloads** và **Request history** của webhook thật, không suy diễn từ tên phương thức REST.

### 3.1. Các event key dễ liên quan

- `repo:push`: repository nhận push/cập nhật refs.
- `repo:commit_status_created`, `repo:commit_status_updated`: build/commit status được tạo hoặc cập nhật.
- `pullrequest:created`, `pullrequest:updated`: PR được tạo/cập nhật theo sự kiện tương ứng.
- `pullrequest:comment_created`, `pullrequest:comment_updated`: comment PR được tạo/chỉnh.
- `pullrequest:approved`, `pullrequest:unapproved`: trạng thái approval thay đổi.
- `pullrequest:changes_request_created` và `pullrequest:changes_request_removed`: các trạng thái yêu cầu thay đổi.
- `pullrequest:fulfilled`: PR đã merge; không tự đồng nghĩa một push khác là webhook duplicate.

Bitbucket Cloud hiển thị nhãn "Merged" ở giao diện, nhưng event key sau merge là `pullrequest:fulfilled`. Khi cấu hình tự động hóa, phải dùng **key theo tài liệu hiện hành**.

### 3.2. Vì sao trạng thái build đặc biệt dễ gây loop?

Commit status thường được CI cập nhật qua nhiều giai đoạn:

```text
key=platform/payment-tests
INPROGRESS → SUCCESSFUL
```

Nếu receiver đăng ký `repo:commit_status_updated` và **mỗi lần nhận sự kiện lại PUT trạng thái `SUCCESSFUL`**, Bitbucket có thể phát sự kiện cập nhật tiếp theo. Dù giá trị status không đổi, không nên dựa vào suy đoán server sẽ tự loại bỏ update trùng; hãy **chặn ghi từ phía integration**.

Nếu có nhiều CI producer, mỗi hệ thống nên sở hữu **status key** riêng. Đừng tạo `key` ngẫu nhiên cho mỗi delivery, vì như vậy bạn tạo nhiều trạng thái mới trên cùng commit thay vì cập nhật một trạng thái logic.

## 4. Phân biệt bốn kiểu lặp và hậu quả

### 4.1. Delivery retry

Bitbucket gửi lại **một request/event** khi receiver lỗi theo quy tắc delivery. Những lần thử có thể cùng định danh request và khác `X-Attempt-Number`. Nếu lần đầu đã tạo comment nhưng trả 5xx, lần retry có thể tạo thêm comment nếu xử lý không idempotent.

**Biện pháp:** delivery inbox với khóa duy nhất và kiểm soát trạng thái xử lý.

### 4.2. Duplicate business event

Cùng một thay đổi nghiệp vụ có thể được nhìn thấy qua hai webhook khác nhau (ví dụ webhook cấp repository và cấp workspace), qua re-delivery thủ công hoặc qua đường integration khác. `X-Request-UUID` có thể **khác nhau** dù tác dụng nghiệp vụ được yêu cầu là một.

**Biện pháp:** khóa theo **repository + PR/commit + policy + phiên bản/desired state**, không chỉ theo request UUID.

### 4.3. Feedback loop

Một hành động ghi tạo một **sự kiện mới**, sự kiện ấy kích hoạt lại ghi. Ví dụ comment → comment hoặc build status updated → build status updated.

**Biện pháp:** cắt cạnh nhân quả bằng lọc trigger, loại trừ tác dụng tự sinh và kiểm tra no-op trước khi ghi.

### 4.4. Workflow oscillation

Hai hệ thống có desired state **mâu thuẫn nhau**:

```text
Service A: label "ready" phải có khi CI xanh
Service B: label "ready" phải bị xóa khi chưa có reviewer
```

A thêm nhãn, B xóa, A lại thêm, liên tục. Dù mỗi service có idempotency hoàn hảo theo chính state mình thấy, **toàn hệ thống vẫn dao động**.

**Biện pháp:** định nghĩa một **source of truth**, owner của trường dữ liệu và quy tắc chuyển trạng thái chung; đừng để hai automation cùng điều khiển một trường với điều kiện đối nghịch.

### 4.5. Bảng chẩn đoán nhanh

| Quan sát | Phỏng đoán hợp lý | Kiểm chứng |
| --- | --- | --- |
| Cùng request UUID, `X-Attempt-Number` tăng | Delivery retry | Request history và response code từng attempt |
| Request UUID khác, comment ID tăng liên tục do bot | Feedback loop comment | Log PR comment creation + actor |
| Event status created/updated liên tiếp cùng status key | Loop hoặc cập nhật CI liên tục | Status key/state/producer và API write logs |
| Hai bot luân phiên sửa cùng PR field | Oscillation | Audit actor và state trước/sau |
| Hai webhook khác UUID cùng thông báo một PR merge | Đăng ký trùng cấp hoặc nhiều subscribers | `X-Hook-UUID` và cấu hình webhook |
| Nhiều `repo:push` với SHA mới do bot tạo | Bot tự push lại | Git commits, actor, changed tree và task CI |

Không gán mọi sự kiện lặp là do Bitbucket lỗi; trước tiên tái tạo **đồ thị nhân quả**.

## 5. Lớp phòng thủ thứ nhất: chỉ đăng ký sự kiện cần thiết

**Cách rẻ nhất để ngăn vòng lặp là không nhận event có thể phản hồi vô ích.**

Đối với repository webhook:

1. Vào **Repository settings → Workflow → Webhooks**.
2. Mở webhook của integration hoặc chọn **Add webhook** cho sandbox.
3. Tại **Triggers**, không bật toàn bộ sự kiện theo thói quen.
4. Chọn các event key thật sự phục vụ mục tiêu.
5. Bật **Secret** và xác minh chữ ký tại receiver.
6. Lưu cấu hình, kiểm thử cả tình huống đúng và event do bot ghi ra.
7. Rà thêm webhook của workspace vì một service có thể nhận trùng từ nhiều scope.

### 5.1. Ma trận chọn trigger tối thiểu

| Mục tiêu | Đăng ký | Không cần đăng ký cho mục tiêu này | Hành động ghi ngược |
| --- | --- | --- | --- |
| Chạy CI sau push | `repo:push` | `repo:commit_status_created/updated` | POST/PUT build status |
| Nhắc reviewer khi PR mới | `pullrequest:created` | Comment events nếu không phân tích comment | POST comment thông báo, nếu thật sự cần |
| Đồng bộ review comment vào hệ thống ticket | `pullrequest:comment_created` | Comment updated nếu không cần sửa ticket | Ticket API; có thể phản hồi PR một lần |
| Thông báo sau merge | `pullrequest:fulfilled` | `pullrequest:updated` nếu không cần theo dõi metadata | Ghi release record hoặc comment |
| Theo dõi build statuses của công cụ khác | `repo:commit_status_created/updated` | `repo:push` nếu không chạy CI | Thường **chỉ đọc**, không ghi status mới |
| Chuẩn hóa mô tả PR | `pullrequest:created/updated` tùy hành vi | Bình luận PR nếu không dùng | PUT PR description chỉ khi giá trị thay đổi |

Đăng ký ít event không thay thế bộ lọc ở receiver. Cùng `repo:push` có thể bao gồm nhiều branch/tag, và PR event có thể đến từ nhiều người/bot khác nhau.

### 5.2. Repository scope khác event type

Webhook cấu hình tại repository nhận event của repository đó. Workspace webhook có phạm vi rộng hơn. Nếu dịch vụ chỉ phục vụ `payment-api`, ưu tiên webhook repository thay vì nghe mọi sự kiện của workspace rồi mới lọc.

Nếu cần workspace webhook, tại receiver bắt buộc có **allowlist repository**. Khi nhận cùng event qua cả hai cấp, kiểm tra `X-Hook-UUID` để biết nguồn và dedup theo **business key**.

### 5.3. Không dùng "receive all" để dễ debug

Bật tất cả triggers có thể tạm giúp thấy nhiều event, nhưng dễ tạo rủi ro production:

- Dịch vụ nhận những event không có parser tương ứng.
- Mỗi lần bot ghi status lại kích hoạt job.
- Lưu lượng PR comment tăng theo cấp số nhân.
- Log/dữ liệu cá nhân không cần thiết bị chuyển tới hệ thống ngoài.
- Khó phân biệt nhu cầu thật và sự kiện gây nhiễu.

Muốn debug, hãy dùng **sandbox** với allowlist/tắt side effects, ghi nhận event key và kích hoạt có chủ đích.

## 6. Lớp phòng thủ thứ hai: xác thực rồi lọc theo nguồn và bản chất sự kiện

Một webhook thường có các headers:

| Header | Mục đích | Không được suy ra |
| --- | --- | --- |
| `X-Event-Key` | Loại sự kiện, ví dụ `pullrequest:comment_created` | Bằng chứng request đến từ Bitbucket |
| `X-Hook-UUID` | Định danh webhook gửi request | Đây là auth token |
| `X-Request-UUID` | Định danh request/delivery hỗ trợ truy vết | Business operation duy nhất toàn hệ thống |
| `X-Attempt-Number` | Số lần thử gửi | Cứ attempt mới thì phải tạo task mới |
| `X-Hub-Signature` | Chữ ký HMAC nếu webhook có secret | Có thể bỏ qua kiểm tra repository/branch |

### 6.1. Xác minh HMAC trước khi tin payload

Khi webhook có Secret, Bitbucket Cloud ký request body bằng HMAC và gửi trong `X-Hub-Signature`, hiện dùng thuật toán SHA-256 (`sha256=...`). Receiver phải:

1. Giữ **raw request bytes** từ HTTP.
2. Tính HMAC bằng secret bí mật nhận qua kênh quản lý an toàn.
3. So sánh digest bằng phép so sánh thời gian gần hằng số.
4. Chỉ sau khi xác minh mới parse và sử dụng dữ liệu để quyết định hành động.
5. Áp rate limiting và giới hạn body để giảm rủi ro tải lớn.

**Không kiểm tra actor hoặc text marker trước thay cho HMAC.** `actor.display_name` hay `X-Event-Key` đều có thể bị giả mạo bởi request bên ngoài nếu không kiểm tra nguồn.

### 6.2. Actor giúp nhận diện bot nhưng không phải cơ chế duy nhất

Payload nhiều event của Bitbucket Cloud chứa trường `actor` đại diện cho người hoặc app gây hành động. Với bot dùng app user hoặc service account, có thể dùng account identifier ổn định để nhận diện hoạt động mà bot tạo ra.

Các nguyên tắc:

- Ưu tiên **account UUID/account_id** ổn định, không so tên hiển thị.
- Một app có thể thao tác "on behalf of" user; `actor` không luôn trùng định danh một bot duy nhất.
- Có thể có nhiều bot và credential cùng ghi vào một repository.
- Sau khi xác minh HMAC, dùng actor **cùng event key, owner status key, comment marker và trạng thái đích**.
- Không loại bỏ mọi event của bot một cách mù quáng nếu chính bot cũng có hoạt động cần giám sát, ví dụ bot tạo pull request mới quan trọng.

**Actor filter là một lớp tối ưu**, không phải bằng chứng đủ chắc rằng tác dụng phụ đã được xử lý đúng.

### 6.3. Chọn allowlist theo tài nguyên

Ví dụ một workflow chỉ xử lý PR của `payment-api` vào `main`:

```text
Event:             pullrequest:created hoặc pullrequest:updated
Repository:        commerce-team/payment-api
Destination:       main
Bot-owned field:   PR description section "Automation summary"
```

Ngay cả khi event hợp lệ, chỉ xử lý nếu repository, destination, PR state và điều kiện nghiệp vụ khớp. Các trường cần đọc từ payload phải được kiểm tra kiểu/giá trị null, không đoán mọi event có schema giống nhau.

## 7. Lớp phòng thủ thứ ba: idempotency theo hai tầng

Idempotency nghĩa là **cùng một tác vụ logic được yêu cầu nhiều lần nhưng chỉ tạo ra tác dụng phụ mong muốn một lần**, hoặc nhiều lần thực hiện đều dẫn tới cùng trạng thái đúng mà không sinh side effect mới.

### 7.1. Tầng A — Delivery idempotency

Khi Bitbucket retry cùng một delivery, receiver không được tạo thêm comment/status/PR hoặc chạy lại hành động không cần thiết.

Ví dụ khóa nhận:

```text
delivery_key =
  webhook_uuid + ":" + request_uuid + ":" + event_key
```

Lưu delivery key trong **durable inbox** với unique constraint. Nếu key đã tồn tại và công việc đã hoàn tất, ACK/skip. Nếu đang xử lý, không khởi tạo tác vụ thứ hai mà phải dùng lease/queue tương ứng.

**Chú ý:** header là thông tin vận hành, chỉ tin sau HMAC; không dùng làm khóa bảo mật. Tính ổn định của request UUID qua mọi hình thức replay không nên được giả định tuyệt đối — phải có tầng B.

### 7.2. Tầng B — Business idempotency

Khi bot tự tạo một event mới, `request_uuid` mới. Vì vậy cần khóa mô tả **ý nghĩa hành động**.

Ví dụ:

| Tác vụ | Business key hợp lý |
| --- | --- |
| Đánh giá test cho commit | `repo_uuid + commit_sha + test_suite + config_version` |
| Ghi status vào commit | `repo_uuid + commit_sha + status_key + desired_state_version` |
| Đăng summary comment cho PR | `repo_uuid + pr_id + summary_kind + source_sha + policy_version` |
| Cập nhật block mô tả PR | `repo_uuid + pr_id + owned_block_id + desired_content_hash` |
| Tạo ticket theo PR merge | `repo_uuid + pr_id + merged_commit_sha + ticket_type` |
| Triển khai bản build | `environment + artifact_digest + release_id` |

Nếu cùng nghiệp vụ đi qua hai webhook khác nhau, khóa này vẫn giúp chỉ tạo một kết quả. Phải định nghĩa rõ **phiên bản** nào khiến workflow được phép chạy lại; ví dụ source SHA mới có thể cần chạy kiểm thử mới.

### 7.3. Tại sao TTL không chữa vòng lặp?

Một cache `seen(request_uuid)` với TTL 5 phút chỉ chặn retry request cũ. Nếu bot ghi comment mới mỗi 100ms, mỗi comment tạo event UUID mới, hệ thống **vẫn lặp**. Tầng B và kiểm tra desired state mới cắt được chu trình.

TTL nên được chọn dựa trên nhu cầu chống replay, retention và đặc tính workflow; với nghiệp vụ cần exactly-once effect, dùng **unique constraint bền vững** thay vì chỉ Redis key hết hạn.

### 7.4. Không đánh đồng exactly-once delivery với exactly-once effect

Webhook không cam kết "mỗi event chỉ được gửi đúng một lần". Với mạng phân tán, bạn thường không thể bảo đảm một request tới đúng một lần. Điều có thể thiết kế là:

- Nhiều delivery vẫn cho **một thay đổi nghiệp vụ**.
- Có thể phục hồi khi crash ở giữa xử lý.
- Không mất tác vụ sau khi đã ACK.
- Có audit để biết quyết định thực hiện hoặc bỏ qua.

Muốn đạt điều đó cần kết hợp unique key, durable queue, trạng thái xử lý và kiểm tra đích trước khi thực hiện lại.

## 8. Lớp phòng thủ thứ tư: kiểm tra trạng thái trước khi ghi lại Bitbucket

**Read-before-write** là cách tránh thay đổi gây event mới khi dữ liệu đã đúng.

### 8.1. Ghi commit status theo trạng thái thực

Ví dụ app muốn đặt build status `platform/payment-tests` cho commit `abc123`.

```text
Desired:
  key         = platform/payment-tests
  commit_sha  = abc123
  state       = SUCCESSFUL
  description = 152 tests passed
```

Trước khi `POST`/`PUT`:

1. Đọc status hiện tại của **đúng commit và key**.
2. So sánh những trường do app sở hữu (`state`, `description`, `url`, `refname` nếu dùng).
3. Nếu giống desired state, **không gọi API write**.
4. Nếu chưa có hoặc khác, ghi đúng kết quả theo quyền API.
5. Khi ghi thành công, lưu business operation key và trạng thái mới.
6. Nếu nhận lại `repo:commit_status_updated` của chính status đó, không thực thi lại việc ghi tương tự.

Atlassian hỗ trợ endpoint đọc/ghi commit status:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}

POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

**Dùng `key` ổn định** cho một check logic. POST có thể ghi đè status khi key đã tồn tại theo hợp đồng API; quyền cập nhật status đã được tạo bởi tài khoản khác có giới hạn. Một hệ thống nên có owner riêng cho key và dùng cùng identity được phép khi cập nhật.

### 8.2. Tránh ghi status nếu event đó chỉ phục vụ đọc

Nếu receiver **chỉ cần đồng bộ trạng thái CI** sang dashboard nội bộ, hãy xử lý `repo:commit_status_created/updated` bằng cách lưu vào dashboard — **không ghi status mới lên Bitbucket**. Đó là cách trực tiếp nhất để cắt vòng.

Nếu workflow cần **gộp** kết quả của nhiều CI thành một status tổng hợp, chỉ tính khi thành phần đầu vào thay đổi, dùng status key riêng, bỏ qua event sinh từ chính aggregate key và chỉ PUT khi aggregate state khác giá trị hiện tại.

### 8.3. Không cập nhật PR description bằng cách nối lặp

Sai lầm thường gặp:

```text
Nhận pullrequest:updated
  → lấy description hiện tại
  → nối thêm dòng "Last checked by bot at <now>"
  → PUT description
  → nhận pullrequest:updated mới
  → nối thêm dòng với thời gian mới ...
```

Cách đúng là quản lý một **vùng nội dung được bot sở hữu** với desired content xác định:

```markdown
<!-- automation:quality-summary:start -->
Quality checks for SHA abc123: PASSED.
<!-- automation:quality-summary:end -->
```

Receiver tìm block có marker, tính nội dung mới **không phụ thuộc thời điểm event nhận**, so sánh với block hiện tại; chỉ PUT nếu thay đổi thật. Giữ nguyên các phần description do người viết PR sở hữu.

**Marker là quy ước ứng dụng, không phải cơ chế bảo mật.** Người dùng có thể sửa marker; phải có logic phục hồi/kiểm tra quyền và không dùng marker để tin một request chưa xác thực.

### 8.4. Idempotent comment thay vì "comment mới mỗi lần"

Nếu cần để lại kết quả scan trong PR:

- Dùng **một comment summary cho mỗi loại báo cáo hoặc mỗi phiên bản**.
- Lưu `comment_id` đã tạo trong database theo `repo + PR + policy`.
- Khi kết quả đổi, đọc comment hiện tại rồi **cập nhật** nó nếu API/quyền cho phép, hoặc dùng chính sách một comment mới theo source SHA khi có lý do rõ ràng.
- Trước khi POST lại sau lỗi mạng, tìm/đối chiếu comment đã tạo bằng marker/ID/owner vì API có thể đã tạo thành công nhưng client chưa nhận response.
- Không trả lời một comment có marker của chính app.
- Không tự động trả lời mọi reply của người dùng bằng nội dung y hệt.

Với review cần giữ lịch sử quyết định, không âm thầm sửa comment của người khác hoặc xóa thảo luận để giấu lỗi; phần nội dung do bot quản lý phải có ownership minh bạch.

## 9. Kiến trúc receiver an toàn: inbox, queue, worker và outbox

Một service thực tế không nên **nhận HTTP → ghi API ngay → trả 200** mà không có cách hồi phục.

```text
Bitbucket webhook
       │
       ▼
HTTPS ingress
 - kiểm tra method/path/body size
 - HMAC trên raw body
 - event/repo allowlist
       │
       ▼
Durable inbox (unique delivery key)
       │
       ▼
Job queue / transaction
       │
       ▼
Worker
 - acquire business key/lease
 - đọc trạng thái hiện tại
 - tính desired state
 - không đổi → DONE
 - cần đổi → outbox intent
       │
       ▼
Bitbucket API adapter
 - rate limits + retries
 - GET/compare + POST/PUT
 - ghi audit kết quả
       │
       ▼
Nhận echo event từ Bitbucket
 - actor/status key/marker + business state
 - no-op và ACK, không sinh side effect
```

### 9.1. Ghi nhận sự kiện và trả ACK

Receiver nên làm nhanh:

1. Kiểm tra request, signature và payload schema.
2. Xác định có cần quan tâm event không.
3. Ghi **delivery record** vào durable inbox, trong transaction/unique insert phù hợp.
4. Enqueue job bền vững hoặc dùng transactional outbox bảo đảm job sẽ được gửi.
5. Trả HTTP `202` khi đã nhận an toàn; trả `204` với event hợp lệ ngoài phạm vi.
6. Nếu không thể lưu một event **cần xử lý**, trả lỗi thích hợp và dựa trên retry/đối soát, không ACK thành công rồi mất dữ liệu.

Không đợi Git clone, Jenkins build hoặc gọi nhiều REST API trong request handler nếu có thể đẩy sang worker. Bitbucket Cloud có thời hạn phản hồi webhook; xử lý lâu gây timeout/retry.

### 9.2. Trạng thái xử lý nên được lưu

Một cấu trúc logic:

```text
webhook_inbox:
  delivery_key (UNIQUE)
  event_key
  repo_uuid
  payload_hash
  received_at
  status: RECEIVED | ENQUEUED | COMPLETED | IGNORED | FAILED

business_operations:
  operation_key (UNIQUE)
  desired_state_hash
  status: PENDING | RUNNING | COMPLETED | RETRYABLE | FAILED
  last_attempt_at
  result_resource_id

outbox:
  operation_key (UNIQUE)
  target_resource
  desired_payload
  status
```

Tên bảng là minh họa; không phải schema bắt buộc của Bitbucket. Khóa duy nhất nên được ràng buộc ở database để hai worker đồng thời không cùng tạo một comment/status.

### 9.3. Crash giữa API write và lưu kết quả

Một trường hợp nguy hiểm:

```text
Worker POST PR comment  → Bitbucket tạo comment thành công
Worker crash            → chưa kịp lưu comment_id
Job retry               → POST comment lần hai
```

Không thể chỉ dùng "đánh dấu COMPLETED sau POST" để loại trùng trong trường hợp crash. Trước retry, worker phải **reconcile đích**: tìm comment do bot sở hữu với marker/operation key và kiểm tra content. Nếu đã có, lưu lại `comment_id` rồi hoàn thành thay vì POST mới.

Một số API không có tham số idempotency-key phía server. Khi đó cần kết hợp **read/compare/unique marker**, thực hiện side effect một cách có kiểm soát và chấp nhận rằng race cần khóa/concurrency control.

### 9.4. Retry theo lớp lỗi

| Lỗi | Hành vi gợi ý |
| --- | --- |
| HMAC sai, payload giả mạo | Từ chối, không retry nghiệp vụ |
| Event ngoài allowlist | ACK 204, không ghi ngược |
| Business operation đã COMPLETED | ACK/skip, không tạo side effect |
| Bitbucket API 429 | Backoff theo header/limit, không request dồn dập |
| Bitbucket API 5xx hoặc network timeout | Retry có backoff; **reconcile trước khi ghi lại** |
| Bitbucket API 401/403 | Điều tra quyền/credential, không retry liên tục |
| Bitbucket API 409/412 nếu endpoint hỗ trợ điều kiện | Đọc state mới, giải quyết concurrency |
| Queue/database không khả dụng | Không ACK một event bắt buộc trước khi lưu bền vững |
| Validation nghiệp vụ fail | Ghi kết quả, thông báo hữu ích; không ghi thêm cùng thông điệp vô hạn |

Backoff giúp giảm tải, **không phải cơ chế cắt vòng logic**. Một chu trình không có điều kiện dừng vẫn sẽ lặp sau mỗi lần chờ.

## 10. Thuật toán mẫu: kiểm tra HMAC, nhận event và quyết định có xử lý

Mẫu dưới đây mô tả phần **ingress và routing** cho một integration chỉ muốn chạy CI sau `repo:push`. Bản thân nó **không ghi status**; việc ghi status được thực hiện ở worker riêng và dùng status key cố định.

### 10.1. HMAC trên raw bytes (Node.js)

```javascript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyBitbucketSignature(rawBody, signature, secret) {
  if (!Buffer.isBuffer(rawBody) || typeof signature !== "string" || !secret) {
    return false;
  }

  // Tài liệu Bitbucket Cloud hiện mô tả sha256=hex.
  const match = /^sha256=([a-f0-9]{64})$/i.exec(signature.trim());
  if (!match) return false;

  const provided = Buffer.from(match[1], "hex");
  const expected = createHmac("sha256", secret).update(rawBody).digest();

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
```

Giữ raw buffer khi lấy body từ HTTP framework. Không tính lại HMAC bằng `JSON.stringify` của object đã parse. Secret phải nằm trong secret manager, không hardcode. Nếu Bitbucket thay thuật toán theo hợp đồng chính thức, cần cập nhật parser được cho phép có kiểm thử.

### 10.2. Bộ lọc thuần theo sự kiện

Ví dụ nhận duy nhất push vào `main` của repository mục tiêu:

```javascript
const CONFIG = {
  repository: "commerce-team/payment-api",
  branches: new Set(["main"]),
  acceptedEvent: "repo:push"
};

function routeEvent(eventKey, body) {
  if (eventKey !== CONFIG.acceptedEvent) return { action: "IGNORE" };
  if (body.repository?.full_name !== CONFIG.repository) {
    return { action: "IGNORE" };
  }

  const changes = Array.isArray(body.push?.changes)
    ? body.push.changes
    : [];

  const refs = changes
    .filter(change =>
      change.new?.type === "branch" &&
      CONFIG.branches.has(change.new?.name)
    )
    .map(change => ({
      branch: change.new.name,
      commitSha: change.new.target?.hash
    }))
    .filter(item => typeof item.commitSha === "string");

  return refs.length > 0
    ? { action: "ENQUEUE_BUILD", refs }
    : { action: "IGNORE" };
}
```

Đoạn này là **hàm quyết định**; dùng nó **sau** xác minh HMAC. Cần kiểm tra SHA/ref hợp lệ trước khi truyền vào Git/Jenkins, không ghép tên branch nhận từ webhook thành shell command không escape.

Vì chỉ nhận `repo:push`, khi worker ghi `repo:commit_status_created/updated`, webhook này **không nhận hai loại event đó**. Đó là một cách cắt cạnh nhân quả ngay từ thiết kế.

### 10.3. Pseudocode durable ingress

```text
function handleBitbucketWebhook(rawBody, headers):
    if not verifyHmac(rawBody, headers.signature, configuredSecret):
        return HTTP 401

    event = parseJson(rawBody)
    if not schemaValid(event):
        return HTTP 400

    decision = routeEvent(headers.eventKey, event)
    if decision.action == IGNORE:
        return HTTP 204

    deliveryKey = safeDeliveryKey(headers)
    transaction:
        inserted = inbox.insertIfAbsent(deliveryKey, event)
        if inserted:
            outbox.enqueueDelivery(deliveryKey, decision)

    return HTTP 202
```

**Không coi pseudocode là code có thể chạy nguyên xi.** `insertIfAbsent` và `outbox.enqueueDelivery` phải được hiện thực trong cùng một transaction hoặc cơ chế bền vững tương đương. Khi có lỗi database/queue, không trả 202 cho một event cần xử lý nếu chưa lưu an toàn.

### 10.4. Pseudocode worker không tạo echo vô ích

```text
function processBuildResult(repo, sha, result):
    statusKey = "platform/payment-tests"
    operationKey = hash(repo, sha, statusKey, result.version)

    if businessOperationCompleted(operationKey):
        return SKIP

    with operationLease(operationKey):
        current = bitbucket.getCommitStatus(repo, sha, statusKey)
        desired = {
            key: statusKey,
            state: result.state,
            description: result.summary,
            url: result.buildUrl
        }

        if normalizedCurrent(current) == normalizedDesired(desired):
            markCompleted(operationKey)
            return NO_OP

        bitbucket.writeCommitStatus(repo, sha, statusKey, desired)
        markCompleted(operationKey)
```

Không so sánh các trường do server tự cập nhật như `updated_on` để quyết định PUT, vì chúng thay đổi sau mỗi lần ghi và gây vòng lặp. Chỉ so sánh **các trường mà integration thật sự sở hữu**.

## 11. Kịch bản A — CI ghi status và chính nó nghe status event

### 11.1. Thiết kế gây lỗi

```text
Webhook đăng ký:
  repo:push
  repo:commit_status_created
  repo:commit_status_updated

Receiver:
  Bất kỳ event nào đến → chạy test → PUT status SUCCESSFUL

Hậu quả:
  Push → test → status created
       → webhook → test → status updated
       → webhook → test → status updated → ...
```

Nếu test thực sự mất vài phút, mỗi lần lặp có thể tạo thêm nhiều job Jenkins, làm chậm tất cả PR.

### 11.2. Sửa theo ba cấp

**Cấp 1 — Thay cấu hình webhook:** Đối với job chạy test sau push, chỉ đăng ký `repo:push`. Đây là giải pháp được ưu tiên.

**Cấp 2 — Receiver:** Nếu service vẫn cần nghe status events để làm dashboard, tách handler theo event key; status events chỉ cập nhật dashboard và **không gọi lại build**.

**Cấp 3 — Worker:** Ghi vào **một status key ổn định** và kiểm tra trạng thái hiện tại trước khi PUT. Chỉ viết khi một kết quả mới thật sự khác hoặc bắt đầu một build mới cho commit mới.

### 11.3. Status key và refname

Bitbucket Cloud commit status API sử dụng `key` để phân biệt nhiều hệ thống build gắn với cùng commit. Khi tạo status cho source branch của PR, tài liệu Atlassian nêu cần điền `refname` theo source branch để liên kết đúng PR.

Ví dụ payload minh họa:

```json
{
  "key": "platform/payment-tests",
  "state": "SUCCESSFUL",
  "name": "Payment unit tests",
  "description": "152 tests passed",
  "url": "https://ci.example.test/builds/payment-271",
  "refname": "feature/payment-timeout"
}
```

Ghi status cho **commit SHA xác định** và **branch phù hợp**, không dựa vào `HEAD` vừa mới đổi trên remote. Tránh dùng `key` khác nhau cho cùng suite trên mỗi lần retry.

### 11.4. Ownership của status

Atlassian có giới hạn đối với việc cập nhật status do identity khác tạo, ngoại trừ các trường hợp quyền phù hợp. Nên dùng một **service account/token đã được duyệt** cho một status key. Khi credential rotation hoặc chuyển chủ sở hữu app, rà lại việc cập nhật status cũ để tránh 401/403 và vòng retry vô ích.

## 12. Kịch bản B — Bot tự bình luận rồi phản hồi chính mình

### 12.1. Thiết kế gây lỗi

```text
PR human comment: "Please rerun checks"
         │
         ▼
Bot nhận pullrequest:comment_created
         │
         ▼
Bot POST "Checks scheduled"
         │
         ▼
Bitbucket phát pullrequest:comment_created cho comment bot
         │
         ▼
Bot lại POST "Checks scheduled"
```

Nếu receiver chỉ dựa vào `X-Request-UUID`, nó sẽ thấy mỗi comment là một request mới và không nhận ra vòng.

### 12.2. Cách ngăn theo nhiều lớp

1. Chỉ phản hồi **comment chứa lệnh hợp lệ** (ví dụ `"/ci rerun"`), không phản hồi mọi comment.
2. Xác nhận **comment actor** không phải bot account của chính integration.
3. Dùng `comment.id` làm một phần **business key** của lệnh, ví dụ `repo_uuid + PR_ID + comment_ID + command`.
4. Ghi nhận đã xử lý lệnh; nếu event bị gửi lại, không POST lần hai.
5. Comment do bot tạo có **marker cố định** hoặc định dạng riêng để receiver nhận ra; marker là lớp phụ.
6. Không coi một reply lặp của con người về kết quả cũ là lệnh mới nếu nó không thỏa cú pháp.
7. Nếu cần thông báo tiến độ, cân nhắc cập nhật **một comment do bot sở hữu** thay vì thêm comment mới ở mỗi trạng thái.

### 12.3. Ví dụ bộ lọc comment

```javascript
function classifyPrComment(eventKey, body, botAccountId) {
  if (eventKey !== "pullrequest:comment_created") {
    return { action: "IGNORE" };
  }

  const actorId = body.actor?.account_id;
  const text = body.comment?.content?.raw ?? "";
  const commentId = body.comment?.id;
  const prId = body.pullrequest?.id;
  const repoId = body.repository?.uuid;

  if (actorId === botAccountId) return { action: "IGNORE_SELF" };
  if (typeof text !== "string" || !/^\/ci rerun(?:\s|$)/i.test(text.trim())) {
    return { action: "IGNORE_OTHER_COMMENT" };
  }

  if (!repoId || !prId || !commentId) return { action: "INVALID" };

  return {
    action: "RERUN_CI",
    businessKey: `${repoId}:${prId}:${commentId}:rerun-ci`
  };
}
```

Mẫu trên là logic phân loại sau khi **HMAC đã được xác minh**. Dùng account ID của bot đúng loại danh tính mà integration hoạt động; khi app hoạt động thay mặt user hoặc payload không có ID mong đợi, cần bổ sung kiểm tra quyền và marker. Không dựa duy nhất vào tên hiển thị "CI Bot".

### 12.4. Marker giúp gì, và không giúp gì?

Ví dụ một comment do bot tạo:

```text
CI checks scheduled for abc123.
<!-- integration:payment-ci; operation=pr-42-ci-rerun-comment-188 -->
```

Marker giúp tìm comment do integration quản lý sau crash và tránh tạo nhiều comment giống nhau. Nhưng marker có thể bị copy hoặc sửa; nó **không chứng minh** quyền người gửi và không thay thế kiểm tra `actor`, PR/comment ID hay xác thực webhook.

### 12.5. Phân biệt bình luận và command

Một comment "Tôi đồng ý kết quả CI" không nên kích hoạt `rerun`. Một comment chứa `"/ci rerun"` nhưng từ tài khoản không được phép cũng không nên chạy job tốn tài nguyên hoặc có quyền nhạy cảm.

Receiver nên kiểm tra:

- Cú pháp command chính xác.
- Quyền của requester (theo chính sách nội bộ và dữ liệu đáng tin cậy).
- Repo/PR được phép.
- Lệnh đã xử lý chưa.
- Giới hạn số lần rerun trong một khoảng thời gian và chính sách quota.

Không chạy shell command trực tiếp bằng chuỗi comment do người dùng cung cấp.

## 13. Kịch bản C — Bot sửa PR description theo sự kiện `pullrequest:updated`

### 13.1. Nguyên nhân

Một service muốn thêm summary kiểm thử vào PR description. Mỗi lần nhận `pullrequest:updated`, nó nối dòng thời gian hiện tại vào description và PUT. Việc PUT có thể làm PR phát update event mới, lại kích hoạt service.

### 13.2. Sửa thành desired-state reconciliation

Thay vì "append status", hãy:

1. Chọn một block trong description mà bot được sở hữu.
2. Tính nội dung block từ **SHA và kết quả kiểm thử** đã có.
3. Đọc PR description hiện tại.
4. Thay thế chính block đó nếu nội dung khác.
5. Nếu không khác, **không ghi**.
6. Sau ghi thành công, lưu `desired_content_hash`.
7. Khi nhận echo event, nội dung đã đúng nên handler quyết định **NO_OP**.

Ví dụ:

```markdown
Description do tác giả PR viết vẫn giữ nguyên.

<!-- payment-ci:start -->
Commit abc123: tests PASSED; coverage 87%.
<!-- payment-ci:end -->
```

Giữ stable marker; không chèn `updated_at = now()` vào block mỗi lần xử lý, nếu thời gian đó không thực sự là một phần của desired state.

### 13.3. Xử lý concurrency

Trong lúc bot đọc description, người viết PR có thể sửa mô tả. Nếu bot PUT một bản description cũ, nó có thể **ghi đè nội dung người dùng mới thêm**.

Vì vậy:

- Ưu tiên API hỗ trợ điều kiện cập nhật/version/ETag nếu có.
- Nếu API không hỗ trợ điều kiện phù hợp, giảm phạm vi ghi, đọc lại ngay trước update và dùng lock theo PR.
- Tách nội dung máy tạo sang comment/status hoặc external report nếu việc đồng bộ description gây nguy cơ ghi đè.
- Sau PUT, xác minh những phần description ngoài block do bot sở hữu vẫn không mất.
- Không retry mù quáng với payload đã cũ.

**Chống loop không được đánh đổi bằng việc làm mất thay đổi của người dùng.**

## 14. Kịch bản D — Bot tạo commit và tự kích hoạt push tiếp

### 14.1. Khi nào xảy ra?

Một formatter bot nhận `repo:push`, chạy formatter, tạo commit nếu tệp thay đổi rồi push lại cùng branch. Push do bot phát `repo:push` mới; bot lại chạy formatter. Nếu formatter không ổn định, tạo timestamp vào file hoặc ghi metadata thay đổi liên tục, nhánh có thể nhận hàng loạt commit máy tạo.

### 14.2. Cách cắt vòng

- Chỉ chạy trên branch được phép; không cấp quyền direct push vào `main` chỉ vì bot cần format.
- Dùng formatter **deterministic**: cùng input tạo cùng output.
- **Không commit nếu working tree/tree không đổi** sau formatter.
- Nếu commit mới do bot tạo, đánh dấu/nhận diện bằng **bot identity + commit metadata** trong phạm vi tin cậy.
- Khi có push do bot, có thể bỏ qua phần **formatting write-back**, nhưng vẫn chạy những kiểm tra CI cần thiết nếu chính sách yêu cầu.
- Một nhánh đang có PR không nên bị force-push hoặc sửa lịch sử bởi bot nếu chưa được nhóm đồng ý.
- Đặt giới hạn số lần bot được tự sửa cùng branch/SHA hoặc chuỗi causal flow, rồi chuyển sang thông báo lỗi cho con người.

Ví dụ trước khi tạo commit:

```bash
# Trong sandbox/runner đã checkout nhánh đúng:
formatter-command

# Chỉ commit nếu thực sự có diff chưa được ghi.
git diff --exit-code
```

`git diff --exit-code` trả non-zero khi có thay đổi tracked files. Cần kiểm tra thêm staged/untracked files theo cách tổ chức dùng, và không bỏ qua exit code lỗi thật của formatter. Ví dụ này chỉ minh họa nguyên tắc **no-change → no-write**, không phải script CI có thể copy nguyên xi cho mọi công cụ.

### 14.3. Commit marker không phải quyền tin cậy

Một commit message chứa `[ci skip]` hoặc `generated-by-bot` có thể hỗ trợ quy ước của một hệ thống CI cụ thể, nhưng:

- Không phải mọi CI hay webhook đều hiểu marker đó.
- Người dùng có thể tự đặt marker.
- Marker không thay thế branch restrictions, Git author/signer verification hoặc credential permissions.
- Nếu bot ghi nhiều commit khác nhau, chỉ marker không cắt được chuỗi lặp khi handler vẫn ghi tiếp.

**Thiết kế dừng phải ở logic nghiệp vụ**, không chỉ ở một chuỗi text có thể bị sao chép.

## 15. Kịch bản E — Hai service sửa qua lại cùng dữ liệu

Một ví dụ vòng **không thể chữa bằng "bỏ qua comment do chính mình"**:

```text
Service A lắng nghe PR updated:
  Nếu CI xanh → đặt label/description "ready"

Service B lắng nghe PR updated:
  Nếu chưa có release approval → đặt label/description "not-ready"

A nhận "not-ready" → sửa "ready"
B nhận "ready"     → sửa "not-ready"
...
```

Mỗi service chỉ xử lý event từ **service còn lại**, nên actor filter self không cắt được loop. Cách xử lý:

1. Thống nhất **một owner duy nhất** cho trường trạng thái đích, hoặc gộp policy thành **một state machine**.
2. Phân tách dữ liệu sở hữu: `ci_state`, `review_state`, `release_ready`, không để hai service ghi đè một cờ mơ hồ.
3. Tính `release_ready` như một giá trị **derived** từ CI và review, do một component chịu trách nhiệm.
4. Không ghi nếu derived state đã đúng.
5. Ghi version hoặc correlation ID của quyết định, không dựa vào "ai ghi trước".
6. Có invariant: chẳng hạn `release_ready=true` chỉ khi CI và release approval đều đạt.
7. Khi phát hiện trạng thái dao động, dừng tác dụng ghi tự động và báo owner.

Một hệ thống có thể **hết vòng lặp** sau khi thêm idempotency nhưng vẫn liên tục đưa ra quyết định sai nếu policy mâu thuẫn; cần xử lý cả **nghĩa của trạng thái**, không chỉ traffic.

## 16. Quan sát, cảnh báo và xử lý sự cố đang diễn ra

### 16.1. Dấu hiệu vòng lặp

- Số `pullrequest:comment_created` tăng nhanh, các comment gần như giống hệt từ một bot.
- Cùng `commit_sha` và `status_key` bị update rất nhiều lần không có build mới.
- Một PR description thay đổi liên tiếp giữa hai giá trị.
- Nhiều `repo:push` do automation tạo trong thời gian ngắn.
- API `429 Too Many Requests` tăng, receiver queue dài nhanh, Jenkins liên tục chạy cùng job.
- Thời gian xử lý PR tăng, review bị nhiễu bởi hoạt động bot.

### 16.2. Log đủ để dựng causal chain

Các trường đề xuất:

| Trường log | Mục đích |
| --- | --- |
| `event_key` | Nhận diện loại webhook |
| `hook_uuid`, `request_uuid`, `attempt_number` | Phân biệt nguồn, delivery và retry |
| `repository_uuid`, `pr_id`, `commit_sha`, `status_key` | Xác định tài nguyên liên quan |
| `actor_id` | Hỗ trợ phân biệt người/app phát sự kiện |
| `business_operation_key` | Tập hợp sự kiện tương đương về nghiệp vụ |
| `correlation_id` | Nối webhook với API write hoặc CI job |
| `decision` | `ACCEPT`, `IGNORE_SELF`, `DUPLICATE`, `NO_OP`, `WRITE` |
| `api_method`, `api_resource`, `http_status` | Xem tác dụng phụ đã thực thi |
| `desired_state_hash`, `current_state_hash` | Chứng minh có thay đổi thật hay không |
| `queue_lag_ms`, `attempt_count` | Quan sát tải và retry |

Không log token, secret, toàn bộ PR description hoặc nội dung comment chứa dữ liệu nhạy cảm nếu không có lý do và chính sách lưu trữ phù hợp.

### 16.3. Chỉ số và cảnh báo

Tổ chức có thể theo dõi:

- Webhook deliveries/phút theo event key và repository.
- Tỷ lệ request `IGNORED`, `DUPLICATE`, `NO_OP`.
- Tỷ lệ **API write / business event**; tăng bất thường là dấu hiệu đáng điều tra.
- Số lần cùng PR/comment/status key được thay đổi trong một cửa sổ thời gian.
- Số job Jenkins trên một commit SHA.
- HTTP 429/5xx, timeout và queue backlog.
- Số causal chain vượt **ngưỡng bước** hoặc thiếu điểm kết thúc.

**Ngưỡng ví dụ sandbox:** một command comment hợp lệ chỉ nên tạo tối đa một comment xác nhận và một CI job cho một `comment_id`. Nếu thấy hơn một, cảnh báo và dừng side effect của operation đó. Đây là quy tắc ứng dụng, không phải giới hạn Bitbucket.

### 16.4. Quy trình ngăn sự cố

1. Xác định webhook/receiver/operation đang tạo vòng và mức ảnh hưởng.
2. **Tạm dừng action ghi ngược** ở receiver hoặc disable webhook liên quan theo quyền được cấp; không đổi tất cả webhooks trên workspace khi chưa biết phạm vi.
3. Giữ log, request IDs và commit/PR/status keys để điều tra.
4. Không xóa dữ liệu PR hoặc force-push hàng loạt để "dọn sạch" khi chưa đánh giá hậu quả.
5. Thực hiện rollback/hotfix logic lọc + idempotency/no-op.
6. Xác minh hệ thống không còn sinh API write mới cho các echo events.
7. Phân loại các tác dụng phụ đã xảy ra: comment trùng, status bị ghi sai, commit bot tạo.
8. Khôi phục có kiểm soát, theo dõi tần suất và giới hạn số action cho mỗi operation.
9. Ghi postmortem: nguyên nhân, đường phản hồi, thiếu guard nào và bài test hồi quy phải bổ sung.

Không dùng cách chặn thô mọi event của bot nếu điều đó làm mất các tín hiệu quan trọng của release/security. Hãy ưu tiên tắt **side effect gây vòng** và giữ lại logging/đối soát.

## 17. Webhook delivery, retry, rate limit và bảo mật

### 17.1. Quy tắc giao nhận của Bitbucket Cloud

Theo hướng dẫn Atlassian:

- Nếu receiver trả HTTP **500–599**, Bitbucket có thể tự retry thêm **tối đa hai lần**.
- Nếu không có response trong khoảng **10 giây**, delivery có thể bị ghi nhận **TIMEOUT**.
- Header `X-Attempt-Number` giúp xác định các lần thử.
- Request history có thể xem tại **Repository settings → Webhooks → View requests**, sau khi bật history.
- Webhook payload bị giới hạn khoảng **256 KB**; một event quá lớn có thể không được gửi như mong muốn.

Không giả định mọi lỗi, mọi timeout hoặc webhook bị vô hiệu hóa đều tự được phát bù. Với workflow quan trọng, thiết kế đối soát ngoài event stream.

### 17.2. Rate limiting không phải bộ chống vòng lặp

API ghi Bitbucket Cloud có rate limits. Nếu receiver gọi PUT status 500 lần trong vài phút, có thể gặp HTTP 429. Backoff giúp giảm tải nhưng **sau khi hết thời gian chờ**, vòng logic vẫn còn.

Biện pháp đúng là bỏ điều kiện ghi sai và trạng thái không hội tụ, sau đó mới kết hợp rate limit, backpressure và circuit breaker.

### 17.3. Circuit breaker và giới hạn số lần ghi

Một lớp bảo vệ dự phòng:

```text
For each (repo, PR/commit, operationType):
  if write_count_per_window > approved_limit:
      stop mutating actions
      record incident
      notify integration owner
      continue accepting/logging events safely
```

Áp dụng ở **business operation level**, không chỉ HTTP request. Với workflow retry hợp lệ, cần phân biệt "thử lại để hoàn tất một việc" với "sinh việc mới không có điểm dừng".

Đây là **hàng rào cuối**, không thay thế định nghĩa state machine đúng.

### 17.4. Không trả 2xx trước khi nhận an toàn

Nếu một event hợp lệ và cần xử lý, nên ghi durable inbox/outbox trước HTTP 202. Nếu event được nhận nhưng sau đó mất vì server crash, hệ thống bên ngoài không thể chắc chắn có retry.

Ngược lại, với event hợp lệ đã được xác thực nhưng **ngoài phạm vi hoặc đã hoàn tất**, trả `204` là hợp lý; không nên trả 5xx để Bitbucket cứ retry một event mà receiver quyết định bỏ qua có chủ đích.

### 17.5. Bảo vệ điểm ghi ngược

- Token Bitbucket chỉ cấp scope/permission cần để đọc/ghi đúng tài nguyên.
- Service account được quản trị, không dùng token cá nhân của nhân viên đã chuyển nhóm.
- Không đưa credential vào URL webhook, Git commit, JSON debug hoặc message log.
- Giới hạn khả năng ghi vào branch bảo vệ; automation phải tuân thủ branch restrictions.
- Chỉ cho phép workflow đã xác thực thực hiện side effect; hạn chế các đường gọi Jenkins thông qua comment không có quyền.
- Ghi rõ owner của mỗi status key, comment format và PR field.
- Kiểm tra webhook secret, rotation và HTTPS; IP allowlist chỉ là lớp bổ sung, không thay thế HMAC.
- Phân biệt quyền ghi status/PR với quyền merge: webhook không phải cách bypass merge checks.

## 18. Kiểm thử hồi quy: chứng minh vòng lặp đã được cắt

### 18.1. Bộ test cho retry và echo

| ID | Input | Kết quả kỳ vọng |
| --- | --- | --- |
| T1 | Một `repo:push` vào `main` | Đúng một CI job cho commit/SHA phù hợp |
| T2 | Bitbucket retry cùng delivery/request UUID | Không tạo job thứ hai |
| T3 | Hai webhook khác nhau gửi cùng push | Business key khiến chỉ một job cần thiết |
| T4 | CI tạo `repo:commit_status_created` | Handler chỉ `repo:push` không chạy job mới |
| T5 | CI cập nhật `repo:commit_status_updated` | Không ghi tiếp cùng status key/state |
| T6 | Human comment `/ci rerun` | Một command được xử lý nếu người gửi có quyền |
| T7 | Bot POST comment xác nhận | Event comment của bot bị bỏ qua, không có reply mới |
| T8 | Retry webhook comment của human | Không POST comment xác nhận lần thứ hai |
| T9 | PR description đã chứa desired block | `NO_OP`, không PUT |
| T10 | Hai service muốn sửa ngược một field | State owner/policy ngăn dao động |
| T11 | Bot formatter chạy trên commit đã format | Không tạo commit mới |
| T12 | Request thiếu hoặc sai `X-Hub-Signature` | HTTP 401/403; không enqueue/write |
| T13 | API write thành công nhưng worker crash trước khi lưu result | Worker retry reconciles, không tạo tài nguyên trùng |
| T14 | API trả 429/5xx | Retry có giới hạn và backoff; không tạo causal loop |
| T15 | Event từ repository ngoài allowlist | ACK/ignore, không ghi sang Bitbucket |

### 18.2. Thử với trạng thái có thể quan sát

Trong sandbox:

1. Tạo repo và PR thử nghiệm với webhook chỉ nhận các event cần kiểm tra.
2. Bật **View requests → Enable history**.
3. Thiết lập receiver có HMAC, logging và trạng thái **dry-run** trước.
4. Gửi một event người dùng có chủ đích; xác minh decision hợp lệ.
5. Bật side effect sandbox có giới hạn.
6. Quan sát **event A → API write → event B**; xác minh B bị `IGNORE_SELF` hoặc `NO_OP`.
7. Thử delivery retry và crash mô phỏng bằng cách tái chạy job trên dữ liệu đã lưu; không đẩy code nguy hiểm vào production.
8. Xác minh số comment/status/build job không vượt số lượng mong đợi.
9. Tạo PR/commit mới để chắc chắn bộ lọc **không chặn nhầm hoạt động hợp lệ**.
10. Ghi kết quả PASS/FAIL bằng request IDs, business keys, action logs và commit SHA.

### 18.3. Chỉ số "không còn loop"

Đối với một `repo:push` hợp lệ kích hoạt CI:

```text
1 business event repo:push
  → 1 job request for (repo, commit, suite)
  → 0 hoặc 1 status create (INPROGRESS)
  → 0 hoặc 1 status update final (SUCCESSFUL/FAILED)
  → 0 job requests từ status echo
```

Số lần trạng thái được cập nhật phụ thuộc workflow thật, nhưng phải có **giới hạn biết trước** và mỗi lần ghi phải được giải thích. Nếu integration xuất status tiến độ nhiều lần có chủ đích, dùng một state machine và mỗi transition hợp lệ vẫn phải có điểm dừng.

## 19. Bài tập tình huống và câu hỏi tự đánh giá

### Bài A — Vẽ vòng lặp từ status event

Một webhook đăng ký `repo:push`, `repo:commit_status_created`, `repo:commit_status_updated`. Receiver thực hiện `POST` build status trên **mọi event** và dùng status key ngẫu nhiên.

Hãy trả lời:

1. Vòng phản hồi diễn ra thế nào?
2. Tại sao chỉ lưu `X-Request-UUID` không ngăn loop?
3. Event nào nên được giữ nếu mục tiêu chỉ là CI sau push?
4. Vì sao nên dùng `status_key` ổn định?
5. Trước PUT/POST, worker cần so sánh trạng thái nào?

**Gợi ý:** cắt đường status → status, giới hạn trigger còn `repo:push`, business key theo `(repo, sha, suite)`, đọc status hiện tại và không ghi nếu giống desired state.

### Bài B — Sửa bot trả lời comment

Bot được cấu hình "mỗi PR comment có chữ `test` thì POST `Tests scheduled`". Comment xác nhận của bot cũng chứa từ `test`, nên hệ thống lặp.

Hãy đề xuất:

- Cú pháp command rõ ràng, ví dụ `"/ci rerun"` thay vì tìm từ `test`.
- Bộ lọc actor/identity cho bot.
- Một business key dựa trên `comment.id`.
- Kiểm tra quyền của người gọi.
- Xử lý duplicate delivery và crash sau POST.
- Quy tắc ghi comment một lần rồi hoàn tất.
- Test chứng minh comment của bot không kích hoạt comment mới.

### Bài C — Thiết kế trạng thái hội tụ

Một receiver nghe `pullrequest:updated` và muốn đặt khối summary trong PR description:

```text
CI: SUCCESSFUL
Coverage: 87%
Commit: abc123
```

Hãy mô tả thuật toán:

1. Đọc PR hiện tại và source SHA.
2. Tính desired block thuần từ kết quả CI gắn với SHA.
3. So sánh block với hiện tại.
4. Nếu giống → `NO_OP`.
5. Nếu khác → cập nhật đúng block sau khi bảo vệ thay đổi của người dùng.
6. Echo event đến → so sánh lại, tiếp tục `NO_OP`.

Vì sao việc thêm `updated_at = now()` trong mỗi lần xử lý có thể phá tính hội tụ?

### Bài D — Phân biệt retry với vòng tự kích hoạt

| Dữ liệu log | Kết luận sơ bộ |
| --- | --- |
| Cùng request UUID, attempt 1 → 2 sau HTTP 503 | Delivery retry |
| Năm comment ID khác nhau, cùng bot trong 2 giây | Nhiều event mới, nghi feedback loop |
| Hai webhook UUID khác nhau, cùng PR merge | Có thể đăng ký chồng lấn scope |
| Status key đổi ngẫu nhiên mỗi lần ghi | Có thể tạo status mới liên tục |
| PR field luân phiên `ready/not-ready` bởi hai bot | Oscillation do policy đối nghịch |
| Một push SHA mới, một build job và một status final | Workflow có thể lành mạnh |

### Câu hỏi tự đánh giá

1. Feedback loop khác delivery retry ở đâu?
2. Vì sao bot comment mới có thể sinh `pullrequest:comment_created` mới?
3. Vì sao ghi build status không tự tạo `repo:push`?
4. Nếu CI chỉ cần chạy sau push, có cần subscribe status updated không?
5. Header nào dùng để biết loại event và header nào dùng kiểm tra HMAC?
6. Vì sao `actor.display_name` không đủ để phân biệt bot đáng tin?
7. Delivery idempotency key và business operation key khác nhau thế nào?
8. Một cache UUID có TTL ngắn có chữa được vòng comment → comment không?
9. Vì sao `PUT` cùng status cũ vẫn không nên thực hiện nếu không có thay đổi?
10. Tại sao `status_key` nên ổn định theo công cụ/suite?
11. Để tránh comment trùng khi crash sau POST, worker cần làm gì?
12. Sửa PR description thế nào để không ghi đè nội dung của human?
13. Hai bot với hai desired state mâu thuẫn cần được sửa bằng cơ chế gì?
14. Tại sao throttling/backoff chỉ làm chậm vòng lặp chứ không chấm dứt nó?
15. Trường hợp nào nên ACK 204 và trường hợp nào nên trả lỗi?
16. Cần dùng những log fields nào để dựng causal chain?
17. Vì sao cần thử cả event do bot tạo và event từ human mới?
18. Nếu phát hiện loop trên production, hành động đầu tiên nên là gì?
19. Vì sao không dùng token Admin hoặc bỏ branch restrictions để "fix" loop?
20. Làm sao chứng minh một webhook vẫn phục vụ nghiệp vụ đúng sau khi thêm guard?

**Tiêu chí đạt:** Người học phân tích được một vòng phản hồi webhook → Bitbucket write → webhook, chỉ ra điểm dừng ở ít nhất hai lớp, thiết kế idempotency/desired state và mô tả kiểm thử cho cả retry lẫn event mới do bot tạo.

## 20. Checklist áp dụng trong dự án thật

### Trước khi triển khai

- [ ] Ghi rõ **workflow owner**, service account và các Bitbucket resources được phép ghi.
- [ ] Vẽ đồ thị event nhận và REST/Git side effects tạo ra.
- [ ] Chỉ đăng ký event keys tối thiểu; tránh overlap repo/workspace không cần thiết.
- [ ] Xác minh HMAC, HTTPS và giới hạn request body.
- [ ] Đặt actor/repo/branch allowlist cho các handler có ghi ngược.
- [ ] Chọn business key và unique constraint chống duplicate.
- [ ] Quy định stable status key/comment marker/PR field owner.
- [ ] Có read-before-write và no-op trên desired state hiện tại.
- [ ] Có durable queue/inbox/outbox khi tác vụ cần bảo đảm.
- [ ] Có giới hạn rate, retry và circuit breaker.

### Khi triển khai

- [ ] Test trên sandbox, không dùng production webhook làm nơi thử vòng lặp.
- [ ] Dùng dry-run trước khi bật tác dụng ghi.
- [ ] Kiểm tra T1–T15 và yêu cầu ít nhất một test tự kích hoạt.
- [ ] Có metric số ghi theo PR/commit và tracing correlation.
- [ ] Không log secret/token hoặc nội dung nhạy cảm.
- [ ] Có người đủ quyền dừng ghi ngược khi gặp sự cố.
- [ ] Có cơ chế rollback và đối soát sau khi ngừng loop.

### Khi vận hành

- [ ] Rà webhook triggers và chủ sở hữu định kỳ.
- [ ] Theo dõi số comment/status/commit do bot tạo bất thường.
- [ ] Cập nhật credential khi nhân sự hoặc phân quyền đổi.
- [ ] Xem xét workflow mới có tạo event mà workflow cũ subscribe không.
- [ ] Kiểm tra lại sau khi Bitbucket hoặc CI tool đổi loại event/API.
- [ ] Định kỳ diễn tập xử lý "bot đăng comment liên tục" hoặc "status update loop".
- [ ] Ghi nhận những ngoại lệ và lý do business operation được phép chạy lại.

## 21. Tài liệu tham khảo chính thức

Các nguồn dành cho **Bitbucket Cloud**; không sử dụng API `/rest/api/latest` của Bitbucket Data Center cho bài này:

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Webhooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Commit statuses REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Pull requests REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Repository access token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Change notice: Updating commit status permissions — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/)
- [Bitbucket Cloud rate limit troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Node.js crypto HMAC/timingSafeEqual — Node.js](https://nodejs.org/api/crypto.html)

**Ghi nhớ:** Chặn vòng lặp không chỉ là chặn duplicate request. **Retry** thường lặp lại cùng delivery; **feedback loop** tạo ra **event mới** sau mỗi lần bot ghi ngược Bitbucket. Cần phối hợp **trigger tối thiểu → xác thực và lọc → hai tầng idempotency → so sánh desired state trước ghi → durable processing → giám sát/circuit breaker**, đồng thời xác định một chủ sở hữu nhất quán cho từng trường hoặc trạng thái mà automation được phép thay đổi.
