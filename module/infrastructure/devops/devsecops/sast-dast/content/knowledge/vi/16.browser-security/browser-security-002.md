# XSS lưu trữ và yêu cầu dọn dữ liệu sau kiểm thử

## 1. Bối cảnh: XSS lưu trữ không kết thúc khi request kiểm thử kết thúc

Trong ứng dụng web, **Cross-Site Scripting (XSS)** là nhóm lỗi khiến dữ liệu ít tin cậy được trình duyệt diễn giải thành mã hoặc nội dung có khả năng thực thi ngoài ý muốn trong ngữ cảnh bảo mật của trang. Đối với **XSS lưu trữ (stored/persistent XSS)**, dữ liệu đầu vào có thể được ghi vào database, kho tệp, hàng đợi, chỉ mục tìm kiếm hoặc một nguồn dữ liệu bền vững; **người khác** có thể gặp lại nó khi xem một trang hoặc mở một giao diện quản trị về sau.

Điểm đặc biệt của chủ đề này: **một phép kiểm thử không an toàn có thể để lại dấu vết gây tác động sau khi scanner đã dừng**. Ví dụ, nếu một chuỗi kiểm thử được lưu dưới dạng bình luận và được render không an toàn, người kiểm duyệt nội dung mở trang ngày hôm sau vẫn có thể gặp sự cố. Do vậy, **khám phá và xác minh stored XSS bắt buộc đi đôi với kế hoạch dọn dữ liệu thử nghiệm**.

Đây là bài học thuộc chương **Bảo mật trình duyệt** trong module **DEVSECOPS_SAST_DAST**. **DAST** bằng **OWASP ZAP**, trình duyệt và test client giúp quan sát hành vi thực tế; **SAST** bằng **Semgrep/CodeQL** giúp xác định đường từ điểm nhận input đến sink HTML/DOM/template. Người học phải phân biệt kết quả đã xác minh với cảnh báo sai, kiểm thử trong môi trường được cấp quyền, đồng thời đưa **cleanup, xác minh cleanup và kiểm soát dư lượng** vào CI/CD.

### Mục tiêu

Sau khi học, bạn có thể:

1. Mô tả chuỗi **source → lưu trữ → truy xuất → render/DOM sink → trình duyệt** và phân biệt stored XSS với reflected XSS hoặc DOM-based XSS.
2. Xác định các kho lưu trữ và giao diện xem lại dễ bị bỏ sót: bình luận, nội dung Markdown/rich text, hồ sơ, bảng quản trị, log viewer, thông báo và báo cáo.
3. Lập một **test plan** gồm quyền kiểm thử, marker duy nhất, tài khoản/tenant giả, giới hạn hành động, phép đo và điều kiện dừng.
4. Nhận diện bằng chứng **đầu vào được lưu**, **đầu vào được phản chiếu** và **mã không mong muốn thật sự được thực thi**, không đánh đồng các mức này.
5. Áp dụng **output encoding theo ngữ cảnh**, sanitization cho rich text có chính sách, DOM API an toàn và các lớp giảm thiểu phù hợp.
6. Thực hiện **dọn dữ liệu có thể kiểm chứng**, bao gồm bản ghi nguồn, dữ liệu phát sinh, cache, chỉ mục, job/event và các bản sao có thời hạn lưu riêng.
7. Thiết kế bài thực hành, regression test và CI gate không tuyên bố thành công khi chưa xóa/cô lập xong dữ liệu thử.

**Giới hạn an toàn xuyên suốt:** chỉ kiểm tra trên **lab/staging được cấp phép** bằng **dữ liệu tổng hợp, tài khoản thử và đích nhận do nhóm sở hữu**. Không phát tán mã kiểm thử vào nội dung mà người dùng thật có thể xem; không dùng dữ liệu thật, cookie thật hay kịch bản thu thập token. Các ví dụ tập trung vào **marker vô hại** và cách xác minh bằng trình duyệt đã cách ly.

## 2. Phân biệt các dạng XSS

| Dạng | Dữ liệu đi qua đâu? | Ví dụ khái niệm | Điều kiện cần xác minh |
| --- | --- | --- | --- |
| **Reflected XSS** | Request hiện tại → response hiện tại | Tham số tìm kiếm được đưa ngay vào trang kết quả | Đầu vào làm trình duyệt thực thi ngoài ý muốn trong response đó |
| **Stored XSS** | Request ghi → lưu trữ → một lần đọc/render khác | Bình luận người dùng được lưu rồi xuất hiện trong trang quản trị | Dữ liệu được lưu và gây thực thi khi nội dung lưu trữ được render |
| **DOM-based XSS** | JavaScript phía client dùng dữ liệu ít tin cậy tại DOM sink | Mã JS lấy text từ URL/storage rồi dùng innerHTML | Browser diễn giải dữ liệu thành DOM/code nguy hiểm |

**Các loại này có thể chồng lấn:** một stored XSS có thể biểu hiện qua **DOM sink**, khi dữ liệu được lưu ở server, trả về dưới dạng JSON rồi JavaScript gắn nó bằng **innerHTML**. Vì thế không nên nói “trang API trả JSON nên không thể có stored XSS”: phải theo dõi **nơi JSON được dùng cuối cùng**.

### 2.1. So sánh hai chuỗi dữ liệu

~~~mermaid
flowchart LR
    R["Request chứa đầu vào"] --> P["Server xử lý"]
    P --> RR["Response ngay lập tức"]
    RR --> RB["Browser A"]
    S["Request tạo nội dung"] --> V["Validation và lưu trữ"]
    V --> DB[("Database / index / queue")]
    DB --> Q["Request đọc ở thời điểm khác"]
    Q --> E["Template / JSON + DOM renderer"]
    E --> B["Browser B / admin"]
~~~

Nhánh trên minh họa phản xạ; nhánh dưới minh họa dữ liệu tồn tại qua ít nhất một vòng lưu/đọc. **Lưu trữ không đồng nghĩa dữ liệu sẽ được thực thi**: một bình luận lưu được nhưng luôn hiển thị như text đã encode có thể không có XSS.

## 3. Mô hình đe dọa của stored XSS

Xét một ứng dụng quản lý hỗ trợ khách hàng:

1. User A gửi một **bình luận** vào ticket.
2. Server lưu comment trong database.
3. Một job lập chỉ mục comment cho tìm kiếm nội bộ.
4. Người hỗ trợ B mở **trang chi tiết ticket** hoặc **bảng điều khiển quản trị**.
5. Nội dung từ database được render thành HTML/DOM.

Nếu dữ liệu do A kiểm soát được render như **cú pháp có thể thực thi**, lỗi xảy ra ở **đường dữ liệu đầy đủ**, không phải chỉ ở bước nhập form.

~~~mermaid
flowchart TD
    A["Input ít tin cậy: bình luận / profile / message"] --> B["API lưu nội dung"]
    B --> C[("Bảng nội dung")]
    C --> D["API đọc / search / admin"]
    C --> E["Job / queue / export"]
    D --> F["HTML template hoặc JSON"]
    E --> G["Thông báo / dashboard / báo cáo"]
    F --> H["DOM sink ở trình duyệt"]
    G --> H
    H --> I{"Đúng ngữ cảnh an toàn?"}
    I -->|Có| J["Hiển thị văn bản / HTML đã làm sạch"]
    I -->|Không| K["Nguy cơ thực thi ngoài ý muốn"]
~~~

### 3.1. Những vai trò và trust boundary

| Vai trò/nguồn | Có thể kiểm soát gì? | Ai có thể gặp nội dung? |
| --- | --- | --- |
| User thường | Bình luận, tên hiển thị, ảnh đại diện metadata, nội dung hồ sơ | User khác, moderator, admin |
| Thành viên nhóm | Nội dung dự án, tài liệu chia sẻ, nhãn và tiêu đề | Đồng đội, reviewer, hệ thống báo cáo |
| Đối tác/API client | JSON field, webhook payload, ticket description | Hệ thống nội bộ và dashboard |
| Dịch vụ nhập liệu | CSV/import, feed ngoài, message | Quản trị viên xử lý dữ liệu |
| Người quản trị | Rich-text template và thông báo | Nhiều user; chính sách trust có thể khác |

**Không mặc định “nội bộ” là đáng tin.** Một ticket được nhập từ kênh bên ngoài rồi render trên dashboard quản trị vẫn là dữ liệu ít tin cậy. Tương tự, log chứa chuỗi từ header hoặc user-agent không tự trở nên an toàn chỉ vì nó được một hệ thống ghi log tạo ra.

### 3.2. Blind stored XSS

Một số nội dung không hiển thị với người tạo nhưng lại xuất hiện trong **giao diện khác hoặc ở thời điểm khác**. Người kiểm thử có thể không thấy dấu hiệu ở response ghi dữ liệu, trong khi một người kiểm duyệt hoặc job đã dùng lại nội dung đó. Đây thường được gọi là **blind stored XSS** khi vấn đề chỉ bộc lộ ở nơi tiêu thụ mà người tạo không trực tiếp quan sát.

**Không được dùng script gọi về một server ngẫu nhiên hoặc giấu tracking vào dữ liệu thật để “bắt admin”**. Cách kiểm chứng phù hợp là dùng **tài khoản moderator giả**, giao diện lab được phép và một **tín hiệu vô hại quan sát tại chỗ**, hoặc telemetry trong **receiver nội bộ do nhóm kiểm soát** khi thực sự cần và đã phê duyệt.

## 4. Nơi dữ liệu kiểm thử có thể tồn tại sau khi scanner dừng

Stored XSS khiến kế hoạch cleanup khó hơn vì dữ liệu có thể **được nhân bản**:

| Vị trí | Vì sao vẫn còn dữ liệu? | Yêu cầu dọn/kiểm chứng |
| --- | --- | --- |
| **Database chính** | Bình luận/record được lưu để xem lại | Xóa/cô lập đúng record bằng ID, quyền và tenant |
| **Bản nháp/chỉnh sửa/lịch sử** | Revision hoặc version giữ giá trị cũ | Rà soát policy xóa/sanitize revision và audit |
| **Search index** | Job đồng bộ chậm hoặc bản index riêng | Xóa khỏi index, xác minh truy vấn sau đồng bộ |
| **Cache ứng dụng/CDN** | HTML/API response đã cache | Invalidate đúng key/URL, xác minh không còn bản cũ |
| **Message queue/event stream** | Event chứa nội dung chờ consumer xử lý | Dừng/đánh dấu/cô lập, đảm bảo không tái tạo dữ liệu sau xóa |
| **Notification/email template** | Nội dung được đưa sang thông báo | Chỉ dùng mail sink/fake; kiểm tra outbox và queue test |
| **Export/report** | PDF/CSV/HTML tạm hoặc artifact đã tạo | Xóa/cô lập file preview/export test theo policy |
| **Object storage/attachment metadata** | Tên file, mô tả, ảnh preview, tệp Markdown | Dọn cả object và metadata, bản sao/thumbnail |
| **Browser storage/service worker** | localStorage/cache/IndexedDB hoặc cache offline | Reset browser profile test, xác minh giao diện không giữ nội dung |
| **Logs/APM/analytics** | Payload/marker được ghi vào telemetry | Redact/giới hạn quyền, áp retention; không tự xóa audit tùy tiện |
| **Backup/snapshot** | Bản sao theo lịch lưu riêng | Ghi thời hạn tồn tại và phương án xử lý khi restore |

**Không hứa “đã xóa sạch khỏi toàn hệ thống” nếu còn bản backup, audit bất biến hoặc replication chưa hội tụ.** Một quy trình đúng phải chỉ rõ **dữ liệu đã xóa ở nơi nào**, **nơi nào chỉ được cô lập/ẩn hoặc chờ retention**, **ai là owner** và **bằng chứng kiểm chứng**.

## 5. Chuẩn bị phạm vi an toàn trước khi thử

### 5.1. Những thông tin phải được đồng ý trước

| Hạng mục | Câu hỏi cần trả lời | Ví dụ phương án |
| --- | --- | --- |
| **Môi trường** | Có cô lập khỏi production và người dùng thật không? | Lab/staging riêng, DNS test, dữ liệu tổng hợp |
| **Nguồn đầu vào** | Những route và field nào được phép ghi? | Ticket description/comment trong project lab |
| **Giao diện đọc** | Ai/role nào sẽ render nội dung? | User A, moderator B, admin-lab |
| **Phương thức kiểm tra** | Chỉ marker/HTML text hay thử browser execution? | Bắt đầu bằng marker vô hại; bước tiếp cần duyệt |
| **Side effect** | Có email, webhook, chat, index, export, job nền? | Fake mail/queue, block egress Internet |
| **Tài nguyên** | Giới hạn số record, kích thước và tần suất? | Một vài fixture và quota theo thỏa thuận |
| **Cleanup** | Xóa qua API nào? Ai có quyền? | API delete lab, teardown job hoặc reset DB fixture |
| **Quan sát** | Bao lâu cần chờ index/cache/job hội tụ? | Timeout hữu hạn phù hợp hệ thống |
| **Sự cố** | Làm gì nếu nội dung hiện ở trang thật? | Dừng ngay, thông báo owner, cô lập/xóa |
| **Bằng chứng** | Chụp/lưu gì và giữ bao lâu? | Screenshot/sanitized HAR theo ACL |

Không mở rộng phạm vi từ **ứng dụng staging** sang **IdP, email thật, trình duyệt của nhân viên hoặc hệ thống thứ ba** nếu chưa có chấp thuận riêng. Sự đồng ý kiểm thử XSS không mặc định là quyền thu thập cookie của người khác.

### 5.2. Quy tắc tránh tác động bất ngờ

1. **Ưu tiên kiểm tra không thực thi:** gửi một marker chữ thuần để biết nơi nào lưu và hiển thị nó.
2. **Không để payload chạy trên giao diện có người dùng thật.** Nếu cần minh họa hành vi browser, chỉ bật ca trong trang/tenant lab với người kiểm thử là người xem.
3. **Không đưa script thu thập credential hoặc gọi ra Internet** vào fixture.
4. **Không gửi dữ liệu tới external webhook, email thật, thanh toán hoặc hệ thống không cho phép.**
5. **Không dùng crawler không phân loại operation:** spider có thể mở link gây gửi thông báo hoặc thao tác trạng thái.
6. **Không tạo lượng lớn record:** dữ liệu có thể lan sang search index và báo cáo nhiều lần, tăng chi phí cleanup.
7. **Đặt giới hạn thời gian và quota**, chỉ chạy các bước có thể kiểm chứng và có kế hoạch rollback/cleanup.
8. **Dừng và cô lập** nếu marker xuất hiện tại kênh hoặc tài khoản ngoài danh sách thử.

## 6. Dùng marker duy nhất để theo dõi dữ liệu thử nghiệm

Một **marker** cần đủ đặc trưng để tìm trong dữ liệu và log, nhưng không phải mã tấn công:

~~~text
LAB_XSS_CANARY_2026_12_07_RUN_A1
~~~

Đây là ví dụ format; mỗi lần kiểm thử nên tạo **run ID riêng không chứa bí mật**. Marker có thể xuất hiện ở:

- Nội dung bình luận, tên hiển thị, tiêu đề ticket, ghi chú.
- HTML response, JSON API, email sink hoặc preview.
- Log đã làm sạch và chỉ mục tìm kiếm.
- Cache/HTML snapshot, nội dung xuất file.

**Dấu marker xuất hiện không đồng nghĩa có XSS.** Nó chứng minh **dữ liệu đã đi tới một bề mặt**. Để chứng minh XSS, cần xác định dữ liệu được xử lý như **nội dung có thể thực thi** thay vì text an toàn, trong điều kiện browser thực tế của lab.

### 6.1. Mẫu gắn dấu và truy vết

~~~json
{
  "runId": "lab-run-a1",
  "owner": "appsec-lab",
  "comment": "LAB_XSS_CANARY_2026_12_07_RUN_A1",
  "expiresAt": "2026-12-08T00:00:00Z"
}
~~~

Chỉ là **schema nội bộ minh họa**; không giả định API ứng dụng có các field **runId/owner/expiresAt**. Nếu API không hỗ trợ, lưu ánh xạ marker ↔ record ID trong **harness riêng và kho artifact có quyền**, hoặc gắn metadata vào fixture theo cơ chế được owner chấp thuận. Không sửa schema production chỉ để test nếu chưa được phê duyệt.

### 6.2. Vì sao phải có run ID và record ID?

Một test có thể thất bại giữa chừng. Nếu chỉ ghi “đã thử stored XSS” mà không có **ID bản ghi**, khó xác định chính xác nội dung cần xóa, đặc biệt khi nhiều runner hoạt động đồng thời. Vì vậy trước khi bắt đầu một ca ghi dữ liệu:

1. Xác định **cleanup owner** và quyền xóa.
2. Tạo **scan ID/marker** riêng.
3. Ghi **môi trường, user, tenant, operation, thời điểm và TTL**.
4. Sau tạo, lấy **record ID** từ response.
5. Đưa ID vào **cleanup registry** hạn chế quyền.
6. Sau cleanup, xác nhận ID và marker không còn ở các bề mặt đã được kiểm tra.

## 7. Quy trình kiểm thử ba giai đoạn

~~~mermaid
flowchart TD
    A["Preflight: scope, fixture, permission"] --> B["Tạo marker vô hại"]
    B --> C["Ghi dữ liệu thử vào môi trường lab"]
    C --> D["Kiểm tra lưu trữ và các nơi render"]
    D --> E{"Dữ liệu bị diễn giải như mã?"}
    E -->|Chưa| F["Ghi nhận phản xạ/lưu trữ, chưa xác minh XSS"]
    E -->|Có trong lab được cấp phép| G["Đánh giá hành vi browser vô hại"]
    F --> H["Cleanup tất cả bản ghi và bản sao"]
    G --> H
    H --> I{"Cleanup đã xác minh?"}
    I -->|Không| J["BLOCKED/PARTIAL + escalation"]
    I -->|Có| K["Báo cáo có bằng chứng và giới hạn"]
~~~

### Giai đoạn A — Chuẩn bị

- Đọc hợp đồng UI/API, schema, dataflow và các kho dữ liệu liên quan.
- Xác định **input source** và **render sinks** dự kiến.
- Tạo user A/B và moderator giả, dữ liệu lab có thể reset.
- Chặn hoặc giả lập email, notification, webhook và tác vụ xuất file.
- Chuẩn bị quyền cleanup, lịch TTL, người trực và ngưỡng dừng.
- Chạy preflight xác nhận **không có integration nào trỏ tới production**.

### Giai đoạn B — Ghi và quan sát

- Gửi **marker chữ thuần** qua một field được phép (ví dụ comment).
- Xác nhận server trả record ID và dữ liệu tồn tại đúng tenant.
- Đọc lại qua **API/HTML** và các role/route nằm trong phạm vi.
- Kiểm tra liệu nội dung đi qua template HTML, rich-text renderer, DOM API hay Markdown converter.
- Nếu nhận thấy sink xử lý không an toàn, thiết kế ca chứng minh vô hại **chỉ trong browser lab** và được owner duyệt.
- Lưu các request/response liên quan đã **redact** cookie/token/PII.

### Giai đoạn C — Dọn và kiểm chứng

- Xóa/cô lập bản ghi qua API fixture hoặc teardown có quyền.
- Kiểm tra **revision, search index, cache, notification, export, queue, attachment**.
- Chờ hệ thống eventual consistency theo timeout hữu hạn; nếu không hội tụ, báo blocker.
- Kiểm tra lại bằng API + browser test và log có quyền.
- Thu hồi phiên/tài khoản test theo quy trình và lưu bằng chứng cleanup.

**Công việc không kết thúc ở giai đoạn B.** Một cuộc quét phát hiện lỗ hổng nhưng để lại dữ liệu kiểm thử có thể tiếp tục tác động vào những người dùng xem nội dung đó về sau.

## 8. XSS lưu trữ trong bình luận: từ tạo đến đọc

Giả sử API lab:

~~~text
POST   /lab/tickets/{ticketId}/comments
GET    /lab/tickets/{ticketId}/comments
DELETE /lab/tickets/{ticketId}/comments/{commentId}
GET    /lab/moderation/tickets/{ticketId}
~~~

Chúng là **endpoint giả định**; phải được triển khai trong một server lab mới có thể chạy thực hành. DELETE là thao tác có tác động, chỉ test harness có quyền cleanup mới dùng.

### 8.1. Request tạo một record có marker

~~~http
POST /lab/tickets/ticket-lab-1/comments HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Authorization: Bearer <lab-token>

{"body":"LAB_XSS_CANARY_RUN_A1"}
~~~

Response giả định:

~~~json
{
  "id": "comment-lab-17",
  "ticketId": "ticket-lab-1",
  "body": "LAB_XSS_CANARY_RUN_A1",
  "status": "PUBLISHED"
}
~~~

**Kết quả này chỉ chứng minh giá trị được ứng dụng chấp nhận/lưu theo hợp đồng giả định**, chưa chứng minh XSS. Cần xem đường đọc và trình render.

### 8.2. Cùng dữ liệu, hai cách render khác nhau

**Cách hiển thị chuỗi dưới dạng văn bản:**

~~~javascript
const comment = await fetch("/lab/comments/comment-lab-17").then(r => r.json());
document.querySelector("#comment-body").textContent = comment.body;
~~~

**Cách phải review:**

~~~javascript
const comment = await fetch("/lab/comments/comment-lab-17").then(r => r.json());
document.querySelector("#comment-body").innerHTML = comment.body;
~~~

**textContent** đặt nội dung như **text node**, không phân tích HTML markup từ chuỗi. **innerHTML** phân tích chuỗi như HTML, có nguy cơ nếu dữ liệu ít tin cậy chưa được làm sạch đúng cách. Tuy vậy, **thấy innerHTML trong source chưa tự chứng minh khai thác**: cần xem dữ liệu từ đâu, sanitizer/guard, loại nội dung mong đợi và khả năng thực thi thực tế trong browser.

**Không coi JSON serialization là HTML sanitizer.** API trả một chuỗi JSON hợp lệ không quyết định việc JavaScript sau đó có đưa chuỗi ấy vào sink nguy hiểm hay không.

## 9. Output encoding phải theo đúng ngữ cảnh

Không có một hàm “escape mọi thứ” có thể dùng ở tất cả vị trí:

| Ngữ cảnh output | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| **HTML text node** | Nội dung bình luận trong một đoạn văn | Escape ký tự HTML hoặc dùng DOM **textContent** |
| **HTML attribute** | Giá trị title/data-* | Escape đúng attribute context và quote attribute; không đưa input vào event handler |
| **JavaScript literal** | Dữ liệu đưa vào script | Serialize theo JS context; tránh tự ghép script string |
| **URL/href** | Link do người dùng tạo | Parse và giới hạn scheme/destination + encode đúng URL context |
| **CSS/style** | Giá trị thuộc tính style | Không cho input tùy ý quyết định CSS; dùng API/style tokens được phép |
| **HTML rich text** | Bình luận được phép dùng một ít thẻ | HTML sanitizer theo allowlist có kiểm thử và output policy rõ |
| **DOM sink** | innerHTML, insertAdjacentHTML | Tránh sink hoặc sanitize HTML đáng tin theo ngữ cảnh |
| **Markdown render** | README/comment chứa Markdown | Cấu hình renderer, xử lý raw HTML, sanitizer cho HTML output |

### 9.1. Ví dụ Spring MVC và Thymeleaf

~~~html
<!-- Biểu diễn text của comment; engine template encode đúng HTML text -->
<p th:text="${comment.body}">Comment preview</p>

<!-- Cần review: cho phép HTML output không escaped -->
<p th:utext="${comment.body}">Comment preview</p>
~~~

Trong Thymeleaf, **th:text** sử dụng cách hiển thị text được escaped theo ngữ cảnh phù hợp, còn **th:utext** đưa nội dung không escape vào HTML. Nếu dữ liệu là nội dung do user tạo, **th:utext** cần quy trình sanitization được kiểm chứng; không thể dùng nó chỉ vì muốn giữ ký tự xuống dòng hay định dạng đơn giản.

Đối với thuộc tính URL, event handler hoặc script block, vẫn cần xem đúng **ngữ cảnh** thay vì đem nguyên chiến lược HTML text sang nơi khác.

### 9.2. Ví dụ React/JSX

~~~jsx
// Mặc định render text; React xử lý escaping của text.
function CommentText({ body }) {
  return <p>{body}</p>;
}

// Phải review và kiểm soát dữ liệu đầu vào thật sự.
function RichComment({ sanitizedHtml }) {
  return <article dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />;
}
~~~

Tên **sanitizedHtml** không tự chứng minh đã được sanitizer xử lý đúng. Nếu rich text được phép, phải xác minh **nơi tạo nội dung, policy thẻ/attribute, scheme URL, library/version và việc lưu cache**. Nếu không cần render HTML, hiển thị text là lựa chọn đơn giản hơn.

### 9.3. HTML sanitization khác encoding

- **Encoding** biến dữ liệu thành text theo ngữ cảnh output; phù hợp khi người dùng không cần HTML tùy chỉnh.
- **Sanitization** phân tích và loại/giới hạn các thành phần HTML nguy hiểm; dùng khi thực sự cần rich text.
- **Input validation** giới hạn kiểu, độ dài và quy tắc dữ liệu, nhưng không tự thay thế output encoding.
- **CSP** và **Trusted Types** có thể giảm rủi ro hoặc hạn chế DOM sinks ở browser được hỗ trợ, nhưng **không thay thế việc render an toàn**.

Với rich text, ưu tiên thư viện có bảo trì và kiểm thử rộng, ví dụ **DOMPurify** trong ngữ cảnh triển khai tương thích; dùng **phiên bản đã được kiểm tra** và tránh cấu hình cho phép unsafe tags, attributes hoặc protocol. Nếu server render HTML từ Markdown, cần sanitizer phía server hoặc luồng đảm bảo an toàn tương ứng — không giả định sanitizer chạy ở một màn hình SPA bảo vệ được mọi kênh email/export.

## 10. Xác minh bằng trình duyệt: marker khác với mã thực thi

Một phép kiểm tra có ba mức:

| Mức | Quan sát | Kết luận |
| --- | --- | --- |
| **M1 — Accepted/persisted** | API tạo record và đọc lại marker | Đầu vào được lưu qua vòng request |
| **M2 — Re-rendered** | Marker xuất hiện ở giao diện user B/admin lab | Đầu vào được phân phối đến một render surface |
| **M3 — Browser execution confirmed** | Tác động JavaScript vô hại do ca lab được phê duyệt thực sự xảy ra | Có bằng chứng thực thi ngoài ý muốn trong điều kiện kiểm thử |

**M1 và M2 không đồng nghĩa M3.** Một trang hiển thị **LAB_XSS_CANARY...** dưới dạng text đã escape có thể là hành vi đúng. Một alert chỉ dựa vào phản xạ HTML có thể cần thêm kiểm chứng.

### 10.1. Kiểm chứng an toàn từng bước

1. Dùng marker text để biết **đường lưu và nơi đọc**.
2. Đối chiếu **HTML/DOM thực**, đặc biệt trường hợp JSON được gắn vào DOM sau khi tải trang.
3. Xem source/sink trong code và các cơ chế HTML sanitization/encoding.
4. Nếu cần minh họa thực thi, chuẩn bị **ca thử vô hại trong browser cô lập do nhóm kiểm soát**. Ca test chỉ được phép đổi **một trạng thái DOM/test flag cục bộ**, không đọc cookie/token, không gọi mạng ra ngoài và không tự nhân bản.
5. Thu evidence bằng screenshot/DOM assertion đã làm sạch và ghi chính xác các điều kiện.
6. **Dọn dữ liệu thử ngay sau lượt quan sát**, không chờ tới khi hoàn tất mọi mục tiêu khác.

Không cần triển khai trang phishing hoặc trích xuất secret để kết luận stored XSS. Việc trình duyệt lab thực thi hành vi ngoài ý muốn theo đường dữ liệu không đáng tin đã đủ là bằng chứng kỹ thuật cho loại lỗi đã thử; tác động lên user thật phải được **đánh giá**, không tự giả định.

### 10.2. Những kiểm soát có thể ảnh hưởng đến kết quả

- **CSP:** script có thể bị chặn trong một số trường hợp; điều đó không tự chứng minh sink đã được viết an toàn.
- **Sanitizer hoặc template encoder:** có thể làm đầu vào trở thành text hoặc HTML an toàn.
- **Trusted Types:** có thể ngăn một số cách đưa string vào sink nguy hiểm, tùy browser/policy.
- **Browser engine:** cùng dữ liệu có thể được xử lý khác nhau theo ngữ cảnh/phiên bản.
- **User role:** user thường có thể thấy text an toàn, trong khi admin dashboard dùng renderer khác.
- **Cache hoặc phiên bản deploy:** một màn hình có thể đang dùng template cũ.
- **HTML qua email/export:** kết quả có thể khác với browser app, cần giả lập đúng client trong phạm vi kiểm thử.

Nếu test chỉ thấy marker mà không xác nhận thực thi, ghi **needs verification**, đừng tự biến thành true positive chỉ từ tên rule.

## 11. OWASP ZAP với stored XSS

ZAP có thể ghi **HTTP history**, phân tích **passive/active scanning** và hỗ trợ trình duyệt/proxy. Với stored XSS, việc gửi input và xem response ngay chưa đủ: cần **lưu dữ liệu rồi quay lại nơi nó được render**, có thể dưới role hoặc phiên đăng nhập khác.

### 11.1. Preflight ZAP

| Kiểm tra | Yêu cầu |
| --- | --- |
| **Target scope** | Chỉ host và path lab/staging được phê duyệt |
| **Auth/session** | Account A/B hoặc admin-lab; identity được xác minh trước mỗi lượt |
| **Bề mặt ghi** | Chỉ field/endpoint test có fixture và quota |
| **Bề mặt đọc** | Trang user/moderator/admin được phép; không dùng tài khoản thật |
| **Active rules** | Quy tắc gửi payload được review riêng, không bật đại trà |
| **Redirect và egress** | Không theo URL ra host ngoài được phép, không phát webhook/email thật |
| **Cleanup hook** | Có cơ chế xóa/revoke/reset và người chịu trách nhiệm |
| **Artifact** | Redact cookie, token, headers nhạy cảm, dữ liệu cá nhân |
| **Stop conditions** | Dừng khi thấy dữ liệu ngoài tenant, job bất ngờ, token lộ hoặc cleanup lỗi |

### 11.2. Chuỗi quét minh họa

~~~mermaid
sequenceDiagram
    actor T as Tester / runner
    participant Z as ZAP proxy
    participant A as App lab
    participant D as Store/index
    participant B as Browser moderator lab
    T->>Z: POST comment chứa marker vô hại
    Z->>A: Forward request trong scope
    A->>D: Ghi comment fixture
    A-->>T: Record ID và trạng thái
    T->>B: Đăng nhập moderator test
    B->>Z: GET trang có comment
    Z->>A: Request đọc theo role
    A->>D: Đọc comment fixture
    D-->>A: Nội dung đã lưu
    A-->>B: HTML/JSON với comment
    B-->>T: Kết quả render có kiểm soát
    T->>A: DELETE/reset fixture qua harness
    A->>D: Xóa/cô lập comment
    T->>A: Verify cleanup bằng API/UI
~~~

**Không tự suy rằng ZAP luôn xử lý đúng chuỗi này:** việc login hai role, đổi session, ghi record, nhận ID, reload và cleanup phải được thiết kế phù hợp với version/add-on và test harness. Nếu không duy trì được workflow, báo cáo phải ghi **partial coverage**.

### 11.3. Đọc một alert

Khi ZAP báo dấu hiệu XSS:

1. Kiểm tra **rule ID, risk/confidence, URL, parameter, attack/evidence** nếu có.
2. Xác định request đó **ghi hay chỉ đọc** dữ liệu.
3. Xác định evidence là **marker được phản xạ/lưu** hay là **hành vi browser đã xác minh**.
4. Mở response và DOM renderer: dữ liệu được encode, sanitize hay đi đến DOM sink?
5. Kiểm tra **role và trạng thái** khi nội dung xuất hiện.
6. Tìm **record ID** liên quan để thực hiện cleanup.
7. Đánh dấu **confirmed/FP/needs verification/scan failure** có giải thích.

**Confidence của scanner không phải xác suất chắc chắn khai thác** và không thay thế quan sát browser. Một finding high risk nhưng thiếu đối chứng vẫn cần triage; một ca xác minh được trong lab phải ghi rõ **phạm vi của dữ liệu và người xem**.

## 12. SAST: lần theo source qua lưu trữ đến render sink

Một sơ đồ source-to-sink cho stored XSS:

~~~text
HTTP comment body            [source]
  -> DTO / service
  -> repository.save(...)
  -> database field          [persistent propagation]
  -> repository.find(...)
  -> response DTO / template
  -> HTML/DOM unsafe sink    [render]
~~~

Điểm khó: **SAST có thể không nối được hai lần request hoặc hai tiến trình thông qua database/queue.** Một scanner chỉ theo call graph của request tạo comment có thể không thấy DOM sink trong request GET; một scanner JavaScript chỉ thấy giá trị API response đi vào innerHTML nhưng không biết ai có thể ghi field.

### 12.1. Semgrep: rule review cho DOM sink

Ví dụ rule Semgrep **mang tính huấn luyện**, nhắm đến assignment trực tiếp trong JavaScript:

~~~yaml
rules:
  - id: training.js.innerhtml-assignment-review
    languages: [javascript]
    severity: WARNING
    message: "Review dynamic HTML assignment; require safe rendering or approved sanitizer"
    pattern: $ELEMENT.innerHTML = $VALUE
~~~

Rule tìm một **mẫu code cần xem xét**, không tự chứng minh stored XSS. Nó có thể báo cả khi value là hằng an toàn; đồng thời có thể bỏ sót helper, template abstraction, React **dangerouslySetInnerHTML**, Vue **v-html** và các sink khác. Khi triển khai thật nên có test **positive/negative**, kiểm tra version/rule scope và không coi tên biến **sanitized** là bằng chứng sanitizer.

### 12.2. CodeQL: dataflow và mô hình framework

CodeQL có thể cung cấp query liên quan XSS và đường đi dữ liệu khi ngôn ngữ/framework được hỗ trợ. Khi đọc finding:

- **Source:** request input, API response hoặc giá trị lưu trữ do user ảnh hưởng?
- **Propagation:** biến, object, Promise/observable, template, serializer và wrapper nào?
- **Sink:** DOM API, HTML template, URL có khả năng thực thi hoặc sink khác?
- **Guard:** encode đúng ngữ cảnh hay sanitizer nào được áp dụng?
- **Reachability:** code có chạy trong build, user role và route đã kiểm tra?
- **Stored boundary:** data từ DB/queue có cần được coi là source mới ở màn hình đọc không?

**Không mặc định query pack phát hiện hết stored XSS qua nhiều service hoặc browser framework.** Nếu thiếu model cho renderer nội bộ, có thể viết rule/query riêng và regression fixture theo khả năng công cụ. DAST trên browser lab sẽ giúp xác minh rằng một đường đi **thực sự có thể dẫn đến hiệu ứng không mong muốn**.

### 12.3. Ví dụ code server và client phải xem cùng nhau

~~~java
// Spring REST service: lưu giá trị như dữ liệu.
@PostMapping("/lab/comments")
public CommentDto create(@RequestBody CreateCommentRequest request) {
    return commentService.create(request.body());
}
~~~

~~~javascript
// SPA ở route admin: giá trị được đọc từ API rồi đưa vào DOM.
const response = await fetch("/lab/comments");
const comments = await response.json();
for (const comment of comments) {
  const node = document.createElement("p");
  node.textContent = comment.body; // Safe text rendering theo ngữ cảnh này
  document.querySelector("#list").appendChild(node);
}
~~~

SAST ở server có thể thấy input được lưu; SAST ở client có thể thấy **textContent** được dùng. Khi cả hai phần được kiểm chứng, đây là bằng chứng về cách render an toàn trong **đường đã xem**; chưa thể kết luận mọi trang admin/export/email đều dùng cùng implementation.

## 13. Dọn dữ liệu là một phần của điều kiện hoàn tất kiểm thử

Không thể coi stored XSS test **COMPLETED** chỉ vì đã phát hiện hay chụp màn hình. Test phải có **kế hoạch cleanup trước khi tạo record**, và có **bằng chứng cleanup sau khi tạo**.

### 13.1. Kế hoạch cleanup tối thiểu

| Hạng mục | Cần ghi trước khi chạy | Cách xác minh sau |
| --- | --- | --- |
| **Record ID** | Lấy được từ response, ghi theo run ID | GET/search không còn trả giá trị ngoài policy |
| **Owner/tenant** | User test nào tạo, ai có quyền xóa | Không xóa nhầm record người khác |
| **TTL** | Thời hạn tự xóa hoặc người phụ trách | Quá hạn phải escalation |
| **API cleanup** | Endpoint/teardown job có quyền | Response + trạng thái DB/API sau xóa |
| **Search index** | Có lập chỉ mục async không? | Query index không còn marker sau khi hội tụ |
| **Cache/CDN** | Key/URL và TTL cache | Invalidate và xác minh cache không còn trang chứa marker |
| **Jobs/events** | Queue/topic, consumer và thời gian chạy | Không có job chờ tái tạo nội dung |
| **Email/notification** | Chỉ fake adapter/mail sink | Outbox đã cleanup, không phát ra ngoài |
| **Export/attachment** | File/object nào đã phát sinh | Xóa/cô lập file theo owner và retention |
| **Log/backup** | Có lưu bản sao không thể xóa tức thời? | Lưu giới hạn/retention và biện pháp cô lập khi restore |
| **Evidence** | Report/screenshot/HAR lưu ở đâu? | Redaction, quyền và hạn lưu được xác minh |

### 13.2. Không xóa tùy tiện audit hoặc backup

Một số nguồn như **audit log bất biến, backup, snapshot, data warehouse** có quy định lưu giữ riêng. Việc dọn test record ở database chính **không đảm bảo** xóa nó khỏi bản sao. Cách làm đúng:

1. Tránh đưa nội dung có khả năng thực thi vào **hệ thống không thể dọn** ngay từ đầu.
2. Cô lập môi trường lab khỏi các pipeline ETL/analytics/notification thật.
3. Nếu dữ liệu vẫn đi vào nguồn lưu giữ, ghi **owner, đường truy cập, thời hạn và biện pháp ngăn render/restore không an toàn**.
4. Không tự xóa hoặc làm hỏng log kiểm toán để che dấu vết kiểm thử; làm việc với chủ hệ thống theo chính sách lưu giữ.
5. Với bản backup được khôi phục, đảm bảo **quy trình restore** không vô tình đưa lại dữ liệu thử vào giao diện hoặc index công khai.

## 14. Quy trình cleanup có thể lặp lại

~~~mermaid
flowchart TD
    A["Danh sách run ID, marker và record IDs"] --> B["Ngăn phát sinh bản sao mới"]
    B --> C["Xóa/cô lập bản ghi nguồn có quyền"]
    C --> D["Kiểm tra revisions và dữ liệu phát sinh"]
    D --> E["Xử lý cache, index, queue, export, file"]
    E --> F["Chờ hội tụ theo timeout hữu hạn"]
    F --> G["Verify API + browser + search + fake sinks"]
    G --> H{"Không còn dữ liệu hiển thị?"}
    H -->|Có| I["Cleanup verified + evidence đã redact"]
    H -->|Không| J["PARTIAL/FAILED, owner escalation, cô lập"]
~~~

### 14.1. Thứ tự và an toàn của cleanup

1. **Dừng job tạo dữ liệu** và tránh consumer tạo lại record sau khi xóa.
2. **Khóa danh sách ID** của run (không tìm/xóa theo prefix chung rồi vô tình chạm dữ liệu khác).
3. **Xóa đúng record nguồn** qua API/teardown có quyền, kiểm tra owner/tenant trước khi xóa.
4. Dọn **revision, draft, attachment, thumbnail, export, queue/outbox** theo chính sách.
5. Invalidate **cache và search index** thông qua cơ chế quản trị chính thức của lab.
6. Đợi **eventual consistency** trong giới hạn thời gian được phê duyệt; không chờ vô hạn.
7. Kiểm tra lại từ **user A**, **moderator lab**, API search, trang admin và fake notification sinks.
8. Reset **browser profile/session storage**, thu hồi token/test account và đưa artifact có dữ liệu nhạy cảm vào kho hạn chế quyền.
9. Lưu báo cáo **đã cleanup, chưa cleanup hoặc retention exception** kèm owner và bằng chứng.

Nếu một dịch vụ phụ không thể dọn trong thời hạn, **không ghi CLEANUP_PASS**. Chuyển sang trạng thái **CLEANUP_PARTIAL** và ngăn môi trường đó được mở cho người dùng khác tới khi rủi ro được giải quyết.

### 14.2. Thế nào là cleanup “thành công”?

Tối thiểu, với các bề mặt trong scope:

- Record không còn đọc được bởi những actor/route đã kiểm tra theo policy.
- Marker không còn xuất hiện trong **HTML/JSON**, search result, cache page hoặc dashboard.
- Không có notification/job đang chờ tái phát nội dung.
- Không có bản export/file thử còn accessible với quyền vốn không được phép.
- Các bản sao theo retention được **ghi nhận và kiểm soát**, không im lặng coi như đã xóa.
- Cleanup có **timestamp, run ID, owner, kết quả từng bước**.

**Không được kết luận chỉ từ HTTP 204 của DELETE.** Xóa một bản ghi nguồn không bảo đảm index/cache/outbox đã cập nhật; cần có kiểm tra sau xóa ở từng sink.

## 15. Ví dụ harness Python: tạo, đọc, dọn trong finally

Đoạn dưới đây chỉ là **mô hình cho API lab ở localhost**, giả định API có đúng những endpoint và hợp đồng nêu ra. Nó không gửi payload thực thi, không gọi site ngoài phạm vi, không thử trên người dùng thật.

### 15.1. Hợp đồng API giả định

~~~text
POST   /lab/comments
  Body: {"body":"LAB_XSS_CANARY_RUN_A1"}
  -> 201 {"id":"comment-lab-17","body":"LAB_XSS_CANARY_RUN_A1"}

GET    /lab/comments/{id}
  -> 200 {"id":"...","body":"..."}

DELETE /lab/comments/{id}
  -> 204 No Content

GET    /lab/comments/{id} sau xóa
  -> 404 Not Found
~~~

**DELETE là side effect được phép duy nhất trong thao tác teardown này**; chỉ thực hiện với ID do chính lần chạy tạo. Trong hệ thống có soft-delete và retention, 404 từ API là một bằng chứng nhưng **chưa thay thế kiểm chứng cache/index**.

### 15.2. Ví dụ kiểm thử

~~~python
import os
import uuid

import requests

BASE_URL = "http://127.0.0.1:8000"
TOKEN = os.environ["LAB_TEST_TOKEN"]   # Chỉ tài khoản lab, không in token

def create_comment(session, marker):
    response = session.post(
        f"{BASE_URL}/lab/comments",
        json={"body": marker},
        timeout=5,
    )
    response.raise_for_status()
    assert response.status_code == 201
    data = response.json()
    assert data["body"] == marker
    return data["id"]

def verify_readback(session, comment_id, marker):
    response = session.get(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    response.raise_for_status()
    assert response.json()["body"] == marker

def delete_comment(session, comment_id):
    response = session.delete(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    assert response.status_code in (204, 404)

def verify_deleted(session, comment_id):
    response = session.get(
        f"{BASE_URL}/lab/comments/{comment_id}",
        timeout=5,
    )
    assert response.status_code == 404

def run_test_with_cleanup():
    run_id = uuid.uuid4().hex[:12]
    marker = f"LAB_XSS_CANARY_{run_id}"
    created_id = None

    with requests.Session() as session:
        session.headers["Authorization"] = f"Bearer {TOKEN}"
        try:
            created_id = create_comment(session, marker)
            verify_readback(session, created_id, marker)
            # Chỉ xác minh marker đã lưu.
            # Browser rendering và cleanup các bản sao phải test riêng.
        finally:
            if created_id is not None:
                delete_comment(session, created_id)
                verify_deleted(session, created_id)

if __name__ == "__main__":
    run_test_with_cleanup()
~~~

### 15.3. Những giới hạn cần giải quyết trước CI thật

- Nếu **POST thành công ở server nhưng response bị mất**, **created_id có thể là None** và đoạn **finally** không biết ID để xóa. Hệ thống thực cần **run ID có thể tra cứu**, registry/tombstone hoặc endpoint cleanup theo ownership được phê duyệt; không xóa bừa theo từ khóa.
- Nếu test assertion thất bại hoặc DELETE lỗi, job phải báo **cleanup failure**, không che lỗi bằng một log “done”. Nên giữ cả lỗi kiểm thử ban đầu lẫn lỗi teardown trong báo cáo.
- Với **soft delete**, cần xác minh search/index/cache và đường render; 404 API đơn lẻ chưa đủ.
- Với hệ thống **eventual consistency**, thêm polling giới hạn và thời gian chờ theo quy định, không sleep vô hạn.
- Nếu hệ thống tự gửi email/webhook khi thêm comment, phải **giả lập dependency và kiểm tra số tác vụ** trước khi chạy.
- Việc xóa record cần nằm trong quyền của tài khoản test hoặc **cleanup service** chuyên biệt, không tạo superuser credential cho DAST runner.
- Test chỉ xác minh **persistence và API cleanup**; chưa chứng minh stored XSS hay browser execution.

## 16. Kiểm chứng browser bằng UI automation

Ở môi trường lab, Playwright hoặc công cụ browser test tương đương có thể xác nhận **một marker được hiển thị như text** và không bị đưa trực tiếp vào một sink đã biết. Ví dụ minh họa:

~~~javascript
// Test dùng trong ứng dụng lab đã có fixture comment.
import { test, expect } from "@playwright/test";

test("render stored comment as text", async ({ page }) => {
  await page.goto("http://127.0.0.1:8000/lab/comments");
  const comment = page.getByTestId("comment-body");
  await expect(comment).toContainText("LAB_XSS_CANARY_");

  // Kiểm tra trực tiếp cơ chế DOM của render surface theo fixture.
  // Đây không phải phép chứng minh mọi biến thể XSS đều bất khả thi.
  await expect(comment.locator("script")).toHaveCount(0);
});
~~~

Giả định UI lab có thuộc tính **data-testid="comment-body"** và đã tạo fixture tương ứng. Test chỉ xác minh marker hiển thị và không có phần tử script bên trong vùng được chọn; **XSS vẫn có thể xảy ra qua event handler, URL hoặc những DOM sink khác**. Không dùng phép assertion này như chứng nhận “không có XSS”.

Đối với ca cần chứng minh tác động thực thi, phối hợp owner thiết kế một **tín hiệu JavaScript cục bộ hoàn toàn vô hại** trên browser lab, có thể được kiểm chứng bằng một trạng thái DOM/counter trong test, không gửi bất kỳ dữ liệu nào ra ngoài. Dữ liệu chứa markup/JavaScript, nếu được phép sử dụng, phải được giữ **chỉ trong fixture cô lập và xóa ngay sau ca**.

## 17. DAST scan có thể nhân bản dữ liệu theo cách nào?

Các hoạt động sau có thể làm marker xuất hiện nhiều hơn một lần:

| Hoạt động | Nguy cơ dư lượng |
| --- | --- |
| Spider truy cập liên kết tạo bình luận bằng GET do ứng dụng thiết kế sai | Tạo record ngoài dự kiến |
| Active scanner phát nhiều biến thể vào một form lưu nội dung | Tạo nhiều record chứa giá trị thử |
| Retry khi request timeout | Tạo bản ghi trùng nếu API không idempotent |
| Auto-save draft | Lưu nhiều phiên bản của nội dung |
| Notification worker | Gửi bản sao tới fake mail hoặc dashboard |
| Search indexing | Chỉ mục giữ giá trị sau khi record nguồn đã xóa |
| Export/snapshot | Tạo file HTML/PDF/CSV chứa marker |
| Report aggregator | Ghi payload vào log/artifact, có thể xem qua UI khác |

Một chương trình DAST cho stored XSS cần **phân biệt khám phá với chèn giá trị thử**. Nên dùng **fixture đã biết, hạn mức tạo record, request ID/idempotency nếu API hỗ trợ**, và một **bước cleanup bắt buộc** sau mỗi nhóm test. Nếu scanner không kiểm soát được số record tạo ra, **không bật active scan** trên bề mặt ghi cho đến khi có biện pháp cô lập.

## 18. Xử lý false positive và false negative

| Quan sát | Kết luận vội thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Marker được lưu thành công | “Đã có stored XSS” | Chỉ chứng minh lưu trữ; kiểm tra render và execution |
| Marker nằm trong HTML response | “Trình duyệt chắc đã thực thi” | Xem escaping, context và DOM thực |
| DOM có innerHTML | “Tất cả comment đều bị XSS” | Xem dataflow, sanitizer, template và role |
| Trang user an toàn | “Trang admin cũng an toàn” | Test role admin lab, renderer khác |
| Scanner không có alert | “Không có XSS” | Xem crawler có tới sink, auth/session, JS/browser support |
| DELETE trả 204 | “Đã xóa sạch payload” | Kiểm tra index/cache/queue/revision và UI |
| Browser lab không chạy script | “Không có sink nguy hiểm” | Kiểm tra CSP/Trusted Types/browser và khả năng công cụ nhìn thấy |
| App không cho tạo script từ form | “Không ai đưa được HTML vào DB” | Xem import, API khác, legacy data, webhook, migration |

**True positive (TP)** là khi chứng minh được dữ liệu ít tin cậy đã được lưu và gây thực thi ngoài ý muốn trong một render surface thuộc phạm vi. **False positive (FP)** cần bằng chứng rằng đường được cảnh báo thực tế xử lý dữ liệu an toàn hoặc không thể xảy ra như mô tả. Khi chưa đủ dữ liệu, dùng **needs verification**; nếu scanner bỏ qua role/route hoặc không chạy được, ghi **coverage gap/scan failure**.

### 18.1. Tác động đến admin chưa chắc đã xảy ra

Nếu một record của user A được lưu và có thể đọc bởi admin-lab, **đó chưa tự chứng minh admin đã thực thi script**. Phải xác minh **renderer của admin**, quyền đọc, chính sách, điều kiện browser và trạng thái thực thi. Không xem “admin sẽ mở trang” là sự kiện đã xảy ra trên hệ thống thật.

## 19. Phân loại mức độ rủi ro và phạm vi ảnh hưởng

Không gán một mức severity cố định cho mọi stored XSS. Cần xem:

- **Ai có thể đưa dữ liệu vào?** Public, user đã đăng nhập, partner, admin.
- **Ai có thể xem?** Chính người tạo, user khác, moderator, admin, tài khoản đặc quyền.
- **Nội dung hiển thị ở đâu?** Trang công khai, dashboard, email HTML, thông báo, PDF/HTML export.
- **Context thực thi:** origin, CSP/Trusted Types, sandboxing, iframe và khả năng truy cập API.
- **Chính sách phiên:** cookie flag, token storage và các kiểm soát phụ trợ; không tự suy rằng cookie sẽ bị lộ.
- **Đường nhân bản:** cache, search index, notification, khu vực xem lịch sử.
- **Khả năng tồn tại:** nội dung còn nhiều ngày hay chỉ một bản nháp ngắn hạn?
- **Phạm vi đã đo:** role, build, browser, fixture và những kênh chưa được kiểm tra.

Một trường hợp **self-XSS** chỉ xuất hiện ở trang riêng của người tạo có mô hình đe dọa khác với stored XSS mà **admin hoặc người dùng khác** thực sự mở. Tuy nhiên, có các luồng nhập liệu từ bên khác làm cho một vị trí tưởng là self-only thực tế có thể bị điều khiển. Đánh giá cần dựa vào **mức kiểm soát nguồn và người xem**, không chỉ tên loại bug.

## 20. Kế hoạch xử lý khi cleanup thất bại

### 20.1. Các trạng thái phải phân biệt

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **CLEANUP_PASS** | Đã kiểm tra các bề mặt bắt buộc; không còn marker accessible theo scope | Lưu chứng cứ và đóng ca |
| **CLEANUP_PARTIAL** | Xóa record chính nhưng còn index/cache/export/retention chưa xử lý | Cô lập dữ liệu, giao owner, không đóng ca hoàn toàn |
| **CLEANUP_FAILED** | Không xóa được record hoặc còn render payload có nguy cơ | Dừng thử, chặn quyền truy cập lab, escalation |
| **CLEANUP_UNVERIFIED** | Đã gửi lệnh xóa nhưng không có readback/quan sát | Không coi pass; bổ sung verification |
| **RETAINED_BY_POLICY** | Dữ liệu còn trong backup/audit theo retention bắt buộc | Ghi owner, TTL, quyền truy cập và plan khi restore |

### 20.2. Runbook xử lý khẩn

1. **Dừng** gửi request mới, tắt job hoặc bước tạo record theo cách được cấp quyền.
2. **Cô lập** bề mặt chứa marker khỏi tài khoản không thuộc nhóm thử; nếu cần chặn route/feature ở staging, thông báo owner.
3. **Ghi lại ID và bằng chứng tối thiểu đã redact** để hỗ trợ sửa và cleanup, không phát tán giá trị có thể thực thi.
4. **Thực hiện xóa có mục tiêu** qua API/DB teardown đã được duyệt.
5. **Dọn các bản sao**: index, cache, queue, notifications, export.
6. **Xác minh lại** từ nhiều role và kênh phù hợp, có thời gian chờ hữu hạn.
7. Nếu không thể xử lý, **escalate** tới app owner, security, data/platform owner và ghi trạng thái partial/failed.
8. **Không trả staging về dùng chung** cho tới khi bề mặt gây nguy cơ đã được xử lý theo chính sách.

Nếu dữ liệu thử vô tình đi vào môi trường production hoặc tới người dùng thật, phải chuyển sang **quy trình xử lý sự cố** của tổ chức; không tự xử lý bằng cách xóa log hoặc che kết quả.

## 21. Báo cáo phát hiện stored XSS kèm chứng cứ dọn dữ liệu

### 21.1. Hồ sơ finding

| Trường | Nội dung nên ghi |
| --- | --- |
| **Finding ID** | Mã theo dõi nội bộ và loại stored XSS |
| **Nguồn đầu vào** | Method/path/field, actor và trust boundary |
| **Storage** | Record ID, bảng/đối tượng theo mức thông tin được phép |
| **Render surface** | URL/view/role, output context và DOM sink |
| **Build/tool versions** | App commit, browser, ZAP, Semgrep/CodeQL ruleset |
| **Quan sát** | Marker được ghi/đọc và evidence trong response |
| **Xác minh thực thi** | Có/không, phương pháp vô hại, điều kiện lab |
| **Risk/impact** | Người xem và tác động tiềm năng theo ngữ cảnh |
| **Phân loại** | TP/FP/needs verification/coverage gap |
| **Khuyến nghị** | Encoding/sanitization/DOM changes và regression |
| **Cleanup manifest** | Run ID, record IDs, các bản sao/các sink đã dọn |
| **Cleanup status** | PASS/PARTIAL/FAILED/UNVERIFIED và retention exceptions |
| **Owner/time** | Người chịu trách nhiệm, ngày kiểm tra, deadline nếu chưa hoàn tất |

### 21.2. Tách quan sát và kết luận

Ví dụ báo cáo đúng mức:

~~~text
Observed:
  Marker LAB_XSS_CANARY_RUN_A1 đã được lưu tại comment ID test.
  Marker hiển thị trên trang moderator-lab dưới dạng text.
Inference:
  Dữ liệu của user A có thể tới renderer của moderator.
Verified:
  Chưa có bằng chứng browser thực thi ngoài ý muốn.
  Phân loại: Needs verification (không gọi confirmed XSS).
Cleanup:
  Comment nguồn đã xóa; API GET trả 404.
  Search index vẫn còn marker -> CLEANUP_PARTIAL.
Next owner:
  Search/platform team xử lý index và kiểm tra lại trước khi đóng run.
~~~

Nếu đã xác minh XSS trong lab, cần ghi **bằng chứng thực thi vô hại** và mốc thời gian, không ghi mô tả mơ hồ “script chạy”. Nếu output được xử lý an toàn, tài liệu có thể là **FP có căn cứ** hoặc **not reproduced**, tùy độ đầy đủ của phép kiểm tra.

## 22. Đưa kiểm thử và cleanup vào CI/CD

### 22.1. Bốn lớp kiểm soát

| Lớp | Nội dung | Ý nghĩa |
| --- | --- | --- |
| **SAST PR** | Semgrep/CodeQL tìm DOM/template sinks, unsafe rendering, dataflow | Ngăn thay đổi nguy hiểm trước deploy |
| **Unit/component** | Test output encoding/sanitizer với nhiều ngữ cảnh | Bảo đảm logic render có regression cases |
| **Integration/DAST lab** | Tạo record marker, đọc qua nhiều role/render surfaces | Kiểm tra luồng lưu → đọc → browser thực |
| **Cleanup gate** | Xóa fixture, đồng bộ bản sao, xác minh không còn accessible | Không để bài test tạo tồn dư gây tác động |

### 22.2. Luồng pipeline

~~~mermaid
flowchart TD
    A["PR / scheduled test"] --> B["Preflight: lab, quota, owner, fake deps"]
    B --> C["SAST + unit security tests"]
    C --> D["Tạo fixture và marker duy nhất"]
    D --> E["DAST / browser tests theo scope"]
    E --> F["Thu evidence đã redact"]
    F --> G["Cleanup trong finally/teardown"]
    G --> H["Verify DB/API + index/cache + fake sink"]
    H --> I{"Cleanup complete?"}
    I -->|Không| J["FAIL/PARTIAL + escalation"]
    I -->|Có| K["Publish report, coverage và gate"]
~~~

### 22.3. Sơ đồ chính sách không phải cấu hình chạy trực tiếp

~~~yaml
# Mẫu trách nhiệm nội bộ, không phải GitHub Actions/ZAP YAML executable.
stored_xss_test:
  scope:
    environment: isolated-staging
    allowed_writes:
      - POST /lab/comments
    allowed_reads:
      - GET /lab/comments/{id}
      - GET /lab/moderation/comments
    forbidden:
      - production-data
      - external-mail
      - external-webhook
  safety:
    marker_prefix: LAB_XSS_CANARY
    synthetic_accounts: true
    default_external_egress: deny
    max_records_per_run: 3
  tests:
    - verify_persistence
    - verify_render_for_user_and_moderator
    - verify_context_appropriate_output_handling
    - record_scanner_health_and_coverage
  cleanup:
    - stop_replication_jobs_for_fixture_if_approved
    - delete_created_records_by_id
    - clear_derived_test_artifacts
    - invalidate_cache_and_search_index
    - check_browser_and_fake_notification_sink
    - verify_cleanup_with_bounded_retries
    - revoke_test_session
  gate:
    fail_on_confirmed_security_regression: true
    fail_on_required_cleanup_failure: true
    do_not_treat_scan_failure_as_no_findings: true
~~~

Các trường ví dụ **không tự enforce** network ACL hay quota. CI thật phải thực thi bằng **job, secret manager, test harness, gateway, fake dependencies và artifact ACL**. Bước cleanup không được phụ thuộc vào job test trước đó thành công: dùng **finally/after hooks** và có phương án dọn độc lập khi runner mất kết nối.

### 22.4. Các kết quả CI cần phân biệt

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Test bắt buộc chạy đủ và cleanup đạt, không có vi phạm theo gate |
| **SECURITY_FAIL** | Regression test xác minh stored XSS hoặc vấn đề bảo mật khác |
| **SCAN_FAILURE** | Tool lỗi hoặc không đến được render surface |
| **PARTIAL_COVERAGE** | Chỉ một số role/route được test |
| **CLEANUP_FAILED** | Dữ liệu thử còn accessible hoặc không dọn được |
| **CLEANUP_UNVERIFIED** | Chưa có bằng chứng readback sau xóa |
| **NEEDS_TRIAGE** | Alert chưa đủ bằng chứng để kết luận |

**Không cộng dồn trạng thái thành “0 finding = PASS”.** Một scan không phát hiện XSS nhưng để lại marker trong cache/admin dashboard không phải hoàn tất kỹ thuật an toàn.

## 23. Khi dữ liệu được lưu qua nhiều service

Trong microservices hoặc kiến trúc event-driven:

~~~mermaid
flowchart LR
    A["Comments API"] --> B[("Primary DB")]
    B --> C["Outbox event"]
    C --> D["Search service/index"]
    C --> E["Notification service/mail sink"]
    B --> F["Admin API"]
    D --> G["Search UI"]
    E --> H["Moderator inbox"]
    F --> I["Admin dashboard"]
~~~

Một DELETE ở Comments API có thể chỉ xóa record chính. **Search service** chưa nhận event delete, **notification outbox** vẫn giữ message cũ, và **admin dashboard** có cache riêng. Đó là lý do cần:

- **Correlate run ID/record ID** qua service boundaries.
- Dùng **event tombstone** hoặc cơ chế delete propagation do hệ thống hỗ trợ.
- Đảm bảo các consumer **không tạo lại bản ghi** từ event cũ.
- Thiết kế **idempotent cleanup**: chạy lại an toàn khi lần đầu bị timeout.
- Có **quarantine** cho pipeline phụ chưa thể xóa/cô lập.
- Xem xét hệ thống backup/restore, search snapshots và retention riêng.
- Ghi rõ **phần nào chưa được kiểm chứng**, không suy ra kết quả từ một API.

Nếu kiến trúc không thể bảo đảm cleanup có kiểm chứng, hãy **giảm phép thử xuống marker text vô hại** và giữ việc kiểm tra execution ở môi trường lab đơn dịch vụ có thể reset toàn bộ; không chấp nhận rủi ro để lại nội dung có khả năng thực thi ngoài phạm vi.

## 24. Bài thực hành: stored XSS và cleanup có chứng cứ

### 24.1. Bối cảnh

Một ứng dụng support desk lab có:

~~~text
POST   /lab/tickets/{ticketId}/comments
GET    /lab/tickets/{ticketId}
GET    /lab/moderation/tickets/{ticketId}
GET    /lab/search?q=...
DELETE /lab/tickets/{ticketId}/comments/{commentId}
~~~

Tài khoản:

- **user-a-lab:** có quyền tạo bình luận trong ticket giả.
- **moderator-lab:** được đọc và duyệt ticket giả.
- **cleanup-bot-lab:** có quyền dọn đúng fixture được tạo bởi run.

Hệ thống có **DB, search index và notification fake**. Không có email/webhook thật. Bài thực hành chỉ yêu cầu marker vô hại; nếu muốn xác minh browser execution thì phải có bước lab riêng và phê duyệt bổ sung.

### 24.2. Các bước

1. **Lập sơ đồ:** input comment → DB → API read → template/DOM của user và moderator → search result → fake notification.
2. **Preflight:** xác nhận DNS/host lab, user/role, fake dependency, quyền cleanup, quota và giới hạn network.
3. **Sinh marker riêng:** ví dụ **LAB_XSS_CANARY_...**; ghi run ID và hạn dọn.
4. **Tạo một record:** dùng test client qua ZAP proxy; lưu comment ID đã trả về.
5. **Đọc bằng user A:** xác minh marker xuất hiện và vị trí trong HTML/DOM.
6. **Đọc bằng moderator lab:** kiểm tra màn hình khác và nhận diện cách render, không dùng admin thật.
7. **Xem search/fake notification:** xác định dữ liệu có bị nhân bản và đường truy xuất.
8. **Đối chiếu SAST:** xem controller/service lưu giá trị, template và DOM sinks; ghi cơ chế encoding/sanitizer của mỗi view.
9. **Triage:** phân biệt “đã lưu”, “đã render” và “thực thi trong browser”; không tự gắn confirmed nếu chỉ thấy marker.
10. **Cleanup:** xóa record nguồn theo ID, dọn search/cache/outbox/export theo quy trình lab.
11. **Verify:** API, UI user/moderator, search và fake notification không còn marker accessible.
12. **Báo cáo:** findings, coverage, cleanup status, retention exceptions và người chịu trách nhiệm.

### 24.3. Mẫu bảng nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Scope và quyền | Lab host, tài khoản test, danh sách route được phép |
| Marker và fixture | Run ID, comment ID, thời gian tạo |
| Dataflow | Source → storage → render surfaces |
| Browser evidence | Marker hiển thị dưới dạng text hay HTML/JS, role và build |
| SAST | Semgrep/CodeQL findings, custom sinks, giới hạn model |
| DAST | ZAP history, request/response đã redact, trạng thái auth |
| Phân loại | TP, FP, needs verification hoặc scan failure |
| Xử lý đúng nguyên nhân | Encoding/context, sanitizer policy hoặc DOM text API |
| Cleanup nguồn | Delete/teardown đã thực thi, API readback |
| Cleanup bản sao | Index, cache, outbox, export và browser test |
| Retention | Backup/log chưa xóa, owner và thời hạn |
| Kết luận | PASS/SECURITY_FAIL/PARTIAL/CLEANUP_FAILED đúng thực tế |

## 25. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Comment được lưu là stored XSS.” | Lưu trữ chưa đủ; phải xem đường render và khả năng thực thi. |
| “API trả JSON thì không thể XSS.” | Client có thể gắn JSON vào innerHTML hoặc template khác. |
| “Marker xuất hiện trong HTML nghĩa là script chạy.” | Cần kiểm tra encoding/DOM và bằng chứng thực thi thực tế. |
| “Chỉ kiểm tra trang user là đủ.” | Admin, moderator, search, email và export có renderer khác. |
| “Xóa record là xóa mọi dữ liệu thử.” | Index, cache, queue, revision, backup và artifact có vòng đời riêng. |
| “DELETE 204 là cleanup pass.” | Cần readback và xác minh bản sao. |
| “CSP thay thế output encoding.” | CSP là lớp giảm thiểu, không thay thế render đúng ngữ cảnh. |
| “HTML sanitizer dùng được cho mọi URL, CSS, script.” | Mỗi ngữ cảnh có chính sách riêng, cần test sanitizer/validator phù hợp. |
| “Rule Semgrep thấy innerHTML chứng minh stored XSS.” | Cần source, sanitizer, reachability, persistence và browser evidence. |
| “0 ZAP alert nghĩa hệ thống sạch.” | Có thể chưa crawler đến màn hình, mất session hoặc rule không hỗ trợ. |
| “Cleanup có thể thực hiện sau khi báo cáo đóng.” | Cần plan và verify trước khi tuyên bố ca kiểm thử hoàn tất. |
| “Xóa audit logs để hết payload.” | Không được tự phá bằng chứng/lưu giữ; xử lý theo retention và cô lập đúng quy trình. |

## 26. Câu hỏi tự đánh giá

**Câu 1.** Dữ liệu bình luận có marker được lưu vào DB và hiển thị đúng text trên trang user. Có thể khẳng định stored XSS không?

**Câu 2.** Vì sao giao diện moderator/admin trong lab cần được kiểm tra riêng dù trang user đã escape an toàn?

**Câu 3.** Cùng một chuỗi JSON được trả về hợp lệ, khi nào nó có thể tạo nguy cơ XSS ở client?

**Câu 4.** Sự khác biệt giữa **textContent** và **innerHTML** quan trọng như thế nào?

**Câu 5.** Một comment bị xóa thành công nhưng search index còn marker. Trạng thái cleanup là gì?

**Câu 6.** Khi POST tạo record thành công nhưng response timeout nên harness không nhận ID, phải xử lý thế nào?

**Câu 7.** Có được gửi một phép thử XSS chứa mã gọi về máy ngoài vào trang có admin thật truy cập không?

**Câu 8.** Vì sao phải dùng run ID, owner và TTL riêng cho mọi dữ liệu test?

**Câu 9.** Chỉ có marker trong ZAP evidence, nhưng browser lab không thực thi mã. Nên ghi true positive hay needs verification?

**Câu 10.** CSP chặn script trong một trường hợp. Có thể bỏ output encoding/sanitizer không?

**Câu 11.** Sau cleanup, backup bất biến vẫn có record. Có nên tự xóa audit/backup để báo pass không?

**Câu 12.** Tại sao một CI job quét XSS không có finding nhưng cleanup thất bại vẫn không nên pass?

**Câu 13.** Stored XSS có thể đi qua queue và search service thì SAST trong một repository có thể gặp giới hạn nào?

**Câu 14.** Một renderer dùng th:utext cho rich text đã qua sanitizer. Cần xác minh gì trước khi coi là an toàn?

### Đáp án gợi ý

1. Không. Có persistence, nhưng nếu mọi render surface liên quan đều xử lý dữ liệu như text thì chưa có bằng chứng thực thi.
2. Chúng có thể dùng template/DOM sink và quyền khác; không thể suy từ một giao diện.
3. Khi JavaScript đưa giá trị ít tin cậy vào DOM sink phân tích HTML hoặc một ngữ cảnh có thể thực thi mà thiếu kiểm soát phù hợp.
4. textContent đặt text node; innerHTML phân tích HTML markup, cần đặc biệt kiểm soát khi dữ liệu ít tin cậy.
5. **CLEANUP_PARTIAL** hoặc **CLEANUP_FAILED** theo chính sách và khả năng người dùng truy cập, không phải pass.
6. Cần cơ chế tìm lại fixture theo run ID/ownership, có quyền cleanup và kiểm chứng; không xóa bừa dữ liệu của user khác.
7. Không. Chỉ kiểm thử trên lab/role thử và đích do nhóm kiểm soát; không thu thập dữ liệu thật.
8. Để truy vết, dọn có mục tiêu, hạn chế nhầm record và xử lý nếu job thất bại giữa chừng.
9. **Needs verification** hoặc FP có căn cứ tùy điều kiện và mức kiểm tra; evidence marker một mình chưa chứng minh stored XSS.
10. Không. CSP chỉ là lớp giảm thiểu, ngữ cảnh render vẫn cần đúng cơ chế.
11. Không. Làm việc theo retention, cô lập quyền truy cập, ghi ngoại lệ và kiểm soát restore; không xóa log kiểm toán trái chính sách.
12. Vì dữ liệu test có thể tiếp tục tác động tới người xem trong tương lai; cleanup là điều kiện an toàn độc lập với số alert.
13. Luồng lưu/truy xuất qua storage và service boundaries có thể không được nối bởi query/rule đang chạy; cần bổ sung model và DAST evidence.
14. Chính sách allowlist HTML, thư viện/version, cách xử lý URL/attribute, nơi dữ liệu đi vào sanitizer, đường render khác và test hồi quy.

**Ghi nhớ:** Stored XSS phải được nhìn như **một vòng đời dữ liệu**, không chỉ một response đáng ngờ: **input ít tin cậy → lưu trữ → nhân bản → render → trình duyệt → cleanup**. Để DAST/SAST có giá trị, cần xác minh **lỗi thực thi trong lab đúng phạm vi**, khắc phục bằng **output handling theo ngữ cảnh**, và **dọn/cô lập toàn bộ bản sao kiểm thử với bằng chứng đọc lại**. Không thể tuyên bố ca kiểm thử hoàn tất nếu vẫn còn dữ liệu thử có thể gây tác động ở giao diện, index, queue hoặc môi trường khác.
