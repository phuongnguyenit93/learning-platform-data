# Bảo vệ endpoint bằng HTTPS và xác minh chữ ký với webhook secret

Một webhook giúp Bitbucket Cloud gửi sự kiện đến hệ thống khác gần như ngay khi có hoạt động trong repository: đẩy commit, mở hoặc merge pull request (PR), cập nhật trạng thái build, v.v. Nhóm có thể dùng các sự kiện này để kích hoạt CI, đồng bộ công việc, gửi thông báo hoặc bắt đầu một quy trình phát hành. Tuy nhiên, endpoint webhook thường là một địa chỉ mạng nhận `HTTP POST` từ bên ngoài. Nếu ứng dụng nhận mọi yêu cầu rồi thực thi hành động ngay, người khác cũng có thể giả mạo một sự kiện “PR đã merge” để kích hoạt thao tác không được phép.

Giải pháp là phối hợp **HTTPS có xác minh chứng chỉ máy chủ** với **webhook secret và chữ ký HMAC trên payload**. HTTPS bảo vệ kênh truyền; HMAC cho phép phía nhận kiểm tra body có thực sự được ký bằng khóa bí mật đã thỏa thuận với Bitbucket hay không. Cả hai đều cần thiết, nhưng chưa thay thế kiểm tra quyền và trạng thái nghiệp vụ trước những hành động quan trọng.

Bài thuộc chương **Webhook** của mô-đun **COLLABORATION_BITBUCKET**: học cộng tác phát triển trên workspace và Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật quy trình thay đổi/phát hành theo nhóm. Hướng dẫn chính sử dụng **Bitbucket Cloud**. Bitbucket Data Center hoặc app sử dụng cơ chế xác thực riêng có thể có header và cách tạo chữ ký khác; **không sao chép công thức Cloud sang sản phẩm khác khi chưa đối chiếu tài liệu**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích rủi ro khi một endpoint webhook công khai nhận yêu cầu chưa xác thực.
2. Phân biệt vai trò của **HTTPS/TLS**, **webhook secret**, **HMAC SHA-256**, **chữ ký header** và **IP allowlist**.
3. Tạo webhook Bitbucket Cloud với URL HTTPS, secret ngẫu nhiên đủ mạnh và kiểm tra chứng chỉ được bật.
4. Tính và xác minh `X-Hub-Signature` từ **raw request body** bằng so sánh có thời gian gần như hằng định.
5. Xử lý header hoặc chữ ký thiếu, sai định dạng, secret không khớp, payload bị sửa và các trường hợp sai repository/sự kiện.
6. Giải thích replay attack, sự kiện gửi lặp, timeout, retry và vì sao consumer cần **idempotency**.
7. Thiết kế lưu trữ/luân chuyển secret, logging an toàn và kiểm tra hiệu lực endpoint.
8. Thực hành kiểm tra chữ ký hợp lệ/không hợp lệ bằng dữ liệu mẫu và xây dựng checklist triển khai.

## 2. Mô hình tin cậy của một webhook

Giả sử repository private `acme-eng/checkout-api` có webhook tới endpoint:

```text
https://events.example.net/webhooks/bitbucket
```

Khi có `repo:push` hoặc `pullrequest:fulfilled`, Bitbucket gửi một yêu cầu `POST` chứa JSON về hoạt động. Kẻ tấn công biết URL vẫn có thể gửi HTTP request tới đó từ máy của họ nếu endpoint mở ra Internet. **URL khó đoán, secret đặt trong query string, hoặc một header `X-Event-Key` tự khai báo không đủ để xác thực nguồn gửi.**

```mermaid
flowchart LR
    BB["Bitbucket Cloud<br/>webhook + secret"]
    TLS["HTTPS / TLS<br/>xác minh chứng chỉ"]
    API["Webhook endpoint<br/>nhận raw body"]
    HMAC{"HMAC hợp lệ?"}
    SCOPE{"Đúng repo, event,<br/>policy, chưa xử lý?"}
    Q["Ghi nhận/đưa vào<br/>hàng đợi xử lý"]
    REJ["Từ chối / không chạy job"]
    BB --> TLS --> API --> HMAC
    HMAC -->|"Đúng"| SCOPE
    HMAC -->|"Sai"| REJ
    SCOPE -->|"Đúng"| Q
    SCOPE -->|"Sai"| REJ
```

Mỗi tầng giải quyết một mối đe dọa:

| Cơ chế | Đảm bảo chính | **Không** tự đảm bảo |
| --- | --- | --- |
| **HTTPS/TLS với chứng chỉ hợp lệ** | Mã hóa đường truyền, xác thực server endpoint với phía gửi và chống can thiệp trên mạng. | Yêu cầu do ai gửi đến server; client bất kỳ vẫn có thể POST qua HTTPS. |
| **Webhook secret + HMAC** | Body khớp với chữ ký tạo từ một secret mà phía ký biết. | Body chưa từng bị gửi lại; tài khoản người thực hiện sự kiện có đủ quyền cho mọi hành động bên nhận. |
| **Kiểm tra repo/event/policy** | Sự kiện thuộc repository, loại sự kiện và hành vi mà ứng dụng được phép xử lý. | Bảo mật đường truyền hoặc chống giả mạo khi chưa kiểm chữ ký. |
| **Idempotency và kiểm soát replay** | Tránh xử lý lặp hoặc thực thi hai lần do retry/replay. | Thay thế HMAC hoặc quyền truy cập. |
| **IP allowlist / firewall** | Thu hẹp nguồn mạng được gửi yêu cầu đến endpoint. | Chứng minh tính xác thực nội dung; IP có thể thay đổi và cấu hình proxy có thể sai. |

**Thứ tự chuẩn:** nhận body dưới dạng byte thô → kiểm HMAC → parse/validate dữ liệu → xác nhận repo và loại sự kiện → kiểm trùng/thẩm quyền → ghi job bền vững → trả HTTP response.

## 3. Cấu hình HTTPS cho endpoint nhận webhook

### 3.1. Các yêu cầu tối thiểu

1. Dùng URL bắt đầu bằng `https://` và tên miền mà nhóm quản lý.
2. Cấu hình chứng chỉ TLS hợp lệ, đúng hostname, chưa hết hạn và có chuỗi chứng chỉ trung gian đầy đủ; ưu tiên chứng chỉ được cấp bởi CA tin cậy.
3. Hệ thống nhận (hoặc reverse proxy/load balancer) phải xử lý TLS an toàn và chuyển request body tới ứng dụng mà **không tự ý sửa nội dung dùng để tính HMAC**.
4. Chỉ mở những cổng và đường dẫn thực sự cần. Nếu dùng HTTP phía sau TLS termination trong mạng nội bộ, phải bảo vệ đoạn truyền nội bộ theo mô hình tin cậy đã duyệt.
5. Có cơ chế gia hạn chứng chỉ và theo dõi lỗi TLS để tránh webhook ngừng gửi sau ngày hết hạn.

Một endpoint HTTPS dùng chứng chỉ tự ký có thể làm Bitbucket không xác minh được danh tính máy nhận. Trên giao diện Bitbucket Cloud có lựa chọn **Skip certificate verification**, nhưng **không nên bật**: tắt xác minh chứng chỉ làm suy yếu chống tấn công *man-in-the-middle*. Nếu môi trường thử nghiệm cần chứng chỉ đặc thù, hãy dùng một phương án kết nối an toàn được quản trị thay vì đưa ngoại lệ này lên production.

### 3.2. HTTPS khác HMAC như thế nào?

- HTTPS được thiết lập **trước khi server xử lý body**; nó bảo vệ dữ liệu khi di chuyển trên mạng và giúp Bitbucket biết đang gửi đúng máy chủ.
- HMAC được tính **trên nội dung body** và được server kiểm tra sau khi nhận yêu cầu.
- Một attacker có thể dùng HTTPS hợp lệ để gửi request giả đến endpoint của bạn; nếu không biết webhook secret, họ không tạo được HMAC hợp lệ cho nội dung tùy ý.
- Nếu secret bị lộ, HTTPS **không cứu được** quá trình xác thực payload: kẻ biết secret có thể ký body giả. Vì vậy phải bảo vệ và luân chuyển secret.

## 4. Tạo webhook có secret trong Bitbucket Cloud

Người tạo/cập nhật repository webhook cần quyền **repository administrator** theo hướng dẫn Bitbucket Cloud.

1. Mở đúng repository, xác nhận workspace và repository slug.
2. Bên cạnh tên repository, chọn **More actions (…) → Settings**.
3. Trong nhóm **Workflow**, chọn **Webhooks → Add webhook**.
4. Nhập **Title** mô tả mục đích, ví dụ `CI events receiver`.
5. Nhập **URL HTTPS** đã kiểm tra TLS và đường dẫn endpoint chính xác.
6. Tại trường **Secret**, chọn **Generate secret** hoặc nhập chuỗi ngẫu nhiên có entropy cao; dùng **secret riêng cho từng webhook/integration** nếu quản lý được.
7. Chuyển secret qua kênh an toàn tới **secret manager** hoặc cấu hình bảo mật của ứng dụng nhận; không dán vào Git repository, PR, tài liệu công khai hoặc URL.
8. Để webhook ở trạng thái **Active** khi sẵn sàng nhận. Chọn chỉ những **Triggers** thực sự cần, ví dụ Repository push hoặc PR merged.
9. **Không bật Skip certificate verification** cho production.
10. Chọn **Save** rồi kiểm tra danh sách webhook và cấu hình.

Theo tài liệu Atlassian, **secret không thể xem lại hoặc lấy lại từ giao diện sau khi đã lưu**. Nếu đánh mất secret, hãy tạo/đặt secret mới và cập nhật đồng bộ phía nhận thay vì cố tìm lại trong giao diện.

### 4.1. Nếu webhook được tạo qua REST API

Bitbucket Cloud REST API cho phép tạo/cập nhật webhook với thuộc tính `secret`. Khi webhook có secret, hệ thống tạo header `X-Hub-Signature` cho các delivery; nếu không có secret hoặc secret rỗng, chữ ký **không được tạo**.

Do đó, endpoint production nên có chính sách **từ chối request thiếu chữ ký**, không tự coi webhook thiếu chữ ký là “chế độ tương thích” và tiếp tục xử lý job.

## 5. Chữ ký HMAC SHA-256 hoạt động như thế nào?

Bitbucket Cloud hiện gửi chữ ký trong header:

```http
X-Hub-Signature: sha256=<64-ký-tự-hex>
```

Hình thức tổng quát là `method=signature` theo WebSub, trong đó:

- `method`: thuật toán băm được dùng trong HMAC; hiện Bitbucket Cloud dùng **sha256** nhưng Atlassian lưu ý có thể thay đổi trong tương lai.
- `signature`: **hex digest** của HMAC được tính từ **webhook secret** và **body nguyên bản**.
- Secret là **khóa HMAC**, không phải chuỗi được nối vào trước/sau body để băm SHA-256 thông thường.

Về mặt khái niệm:

```text
digest = HMAC_SHA256(key = webhook_secret, message = raw_request_body)
header = "sha256=" + lower_hex(digest)
```

### 5.1. Tại sao phải lấy raw request body?

HMAC phụ thuộc **từng byte**, không phụ thuộc ý nghĩa JSON. Hai chuỗi JSON biểu diễn cùng object nhưng có khoảng trắng khác nhau sẽ tạo chữ ký khác:

```json
{"event":"push","count":1}
```

```json
{
  "event": "push",
  "count": 1
}
```

Nếu middleware parse JSON trước rồi `JSON.stringify` hoặc pretty-print để tính HMAC, byte có thể thay đổi do whitespace, thứ tự thuộc tính hoặc encoding. Kết quả sẽ không khớp chữ ký Bitbucket.

**Đúng:** Tính HMAC trên **Buffer raw bytes** mà HTTP server nhận được; chỉ sau khi chữ ký hợp lệ mới `JSON.parse` để đọc repository/event. Với body chứa tiếng Việt hoặc Unicode, cần giữ nguyên bytes UTF-8. Proxy, WAF hoặc middleware tự thay đổi body trước khi xác minh sẽ gây lỗi khó chẩn đoán.

### 5.2. Tại sao phải so sánh kiểu constant-time?

So sánh chuỗi bằng `===` hoặc `==` có thể dừng sớm ở byte đầu khác nhau. Trong một số mô hình đe dọa, khác biệt thời gian có thể lộ thông tin giúp đối thủ suy luận giá trị bí mật.

Dùng `crypto.timingSafeEqual` (Node.js), `hmac.compare_digest` (Python) hoặc API tương đương. Khi so sánh hai Buffer trong Node.js, **kiểm tra chiều dài bằng nhau trước** vì `timingSafeEqual` sẽ ném lỗi khi độ dài khác. Đồng thời, reject chữ ký không đúng định dạng trước khi giải mã từ hex.

### 5.3. Kiểm tra đúng thuật toán, không mở chế độ yếu

Endpoint có thể chấp nhận đúng `sha256=<64 hex>` theo Bitbucket Cloud hiện hành; nếu sau này Atlassian đổi thuật toán, hãy xem tài liệu và thêm thuật toán mới **qua danh sách cho phép**. Không tự động tin mọi chuỗi `method` do request tự khai báo và không bật các thuật toán cũ/yếu chỉ để “chạy được”.

## 6. Ví dụ Node.js/Express xác minh HMAC bằng raw body

Đoạn code dưới đây là một **receiver minh họa có thể chạy**. Nó chỉ xác minh delivery rồi trả `204 No Content`; **chưa thực hiện CI job, triển khai hoặc ghi queue**. Trong hệ thống thật, hãy ghi sự kiện vào hàng đợi bền vững và chỉ phản hồi thành công sau khi ghi nhận an toàn.

Giả định:

- Node.js và Express đã được cài trong dự án ứng dụng nhận webhook (không phải repository học liệu).
- Reverse proxy HTTPS chuyển `POST /webhooks/bitbucket` tới app mà không sửa payload.
- `BITBUCKET_WEBHOOK_SECRET` chứa secret đã lưu trong Bitbucket.
- `EXPECTED_REPOSITORY_UUID` chứa UUID chính xác của repository được phép gửi, lấy từ cấu hình đáng tin cậy.
- Webhook chỉ đăng ký sự kiện `repo:push` trong ví dụ này.

```javascript
"use strict";

const express = require("express");
const { createHmac, timingSafeEqual } = require("node:crypto");

const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const expectedRepoUuid = process.env.EXPECTED_REPOSITORY_UUID;
if (!secret || !expectedRepoUuid) {
  throw new Error("Missing required webhook configuration");
}

const app = express();

// QUAN TRỌNG: Route webhook dùng raw body trước mọi express.json() chung.
app.post(
  "/webhooks/bitbucket",
  express.raw({ type: "application/json", limit: "256kb" }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.sendStatus(415);
    }

    const supplied = req.get("X-Hub-Signature");
    if (
      typeof supplied !== "string" ||
      !/^sha256=[0-9a-f]{64}$/i.test(supplied)
    ) {
      return res.sendStatus(401);
    }

    // Tính HMAC SHA-256 trên BYTE GỐC, không JSON.stringify(body).
    const digest = createHmac("sha256", secret)
      .update(req.body)
      .digest();
    const received = Buffer.from(supplied.slice("sha256=".length), "hex");

    if (
      received.length !== digest.length ||
      !timingSafeEqual(received, digest)
    ) {
      return res.sendStatus(401);
    }

    // Chỉ parse JSON sau khi xác minh chữ ký thành công.
    let payload;
    try {
      payload = JSON.parse(req.body.toString("utf8"));
    } catch {
      return res.sendStatus(400);
    }

    if (payload?.repository?.uuid !== expectedRepoUuid) {
      return res.sendStatus(403);
    }
    if (req.get("X-Event-Key") !== "repo:push") {
      return res.sendStatus(403);
    }

    // DEMO: không thực thi hành động; chỉ xác minh yêu cầu hợp lệ.
    // Production: xác minh thêm cấu trúc sự kiện, chống replay,
    // ghi vào durable queue; chỉ ACK sau khi ghi thành công.
    return res.status(204).end();
  }
);

// Chạy nội bộ sau TLS reverse proxy, không public cổng này trực tiếp.
app.listen(Number(process.env.PORT || 3000), "127.0.0.1");
```

**Những điểm đúng về bảo mật trong ví dụ:**

1. Không có secret trong source code; app không khởi động khi thiếu secret.
2. `express.raw` nhận Buffer ở **đúng route webhook**. Đừng đặt `express.json()` hoặc body-parser tiêu thụ request trước route này.
3. Header `X-Hub-Signature` phải có định dạng rõ ràng, hiện chỉ nhận sha256.
4. `createHmac` dùng raw Buffer; `timingSafeEqual` so sánh hai digest nhị phân cùng chiều dài.
5. Request không có chữ ký hoặc sai chữ ký bị trả `401` trước khi parse JSON.
6. Body ký đúng nhưng JSON không hợp lệ nhận `400`; repository hoặc event không đúng chính sách nhận `403`.
7. Endpoint demo **không có side effect**: `204` chỉ xác nhận việc kiểm tra, không giả vờ đã chạy pipeline.

**Những gì cần bổ sung trước production:** Middleware xử lý lỗi `413 Payload Too Large`, hạn mức theo IP, dedup bền vững, lưu event trong hàng đợi, giám sát, timeout và circuit breaker, xác minh payload schema chặt chẽ, retry nội bộ, xử lý rotation/multi-webhook secrets và chính sách gọi API Bitbucket để xác nhận trạng thái thực khi hành động quan trọng.

### 6.1. Vì sao thứ tự middleware rất quan trọng?

Nếu ứng dụng đã khai báo:

```javascript
app.use(express.json());
```

**trước** route webhook, `req.body` có thể trở thành object thay vì raw Buffer. Cần đặt route raw trước global JSON parser, dùng khả năng lưu rawBody của framework hoặc cơ chế tương ứng. Không chuyển object quay lại JSON rồi ký.

Nếu chạy sau reverse proxy, cần kiểm tra proxy không chuyển mã hóa, nén/giải nén hoặc biến đổi body trước khi tới đoạn kiểm HMAC. Trong trường hợp môi trường không cho lấy raw bytes, hãy sửa điểm nhận request thay vì tắt xác minh chữ ký.

## 7. Kiểm thử HMAC bằng vector chính thức của Atlassian

Atlassian cung cấp bộ kiểm thử độc lập với webhook thực:

| Thành phần | Giá trị |
| --- | --- |
| Secret (CHỈ DÙNG TEST) | `It's a Secret to Everybody` |
| Raw body | `Hello World!` |
| Thuật toán | `sha256` |
| Hex HMAC mong đợi | `a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9` |
| Header mong đợi | `sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9` |

**Secret trong bảng là chuỗi công khai để test, tuyệt đối không dùng làm webhook secret thật.**

Ví dụ JavaScript tự tính chữ ký:

```javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

const secret = "It's a Secret to Everybody"; // TEST VECTOR ONLY
const body = Buffer.from("Hello World!", "utf8");
const received =
  "sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9";
const calculated = "sha256=" +
  createHmac("sha256", secret).update(body).digest("hex");

const a = Buffer.from(calculated, "utf8");
const b = Buffer.from(received, "utf8");
console.log(a.length === b.length && timingSafeEqual(a, b));
// Kỳ vọng: true
```

Nếu vector chính thức không khớp, hãy kiểm tra ký tự nháy đơn trong secret, dấu chấm than, newline cuối body, UTF-8 và cách mã hóa đầu ra thành hex. Không chỉnh dữ liệu bằng cách trim hoặc format chỉ để chữ ký khớp: **trong request thật, body phải giữ nguyên như đã nhận**.

### 7.1. Ma trận kiểm thử bắt buộc

| Case | Dữ liệu gửi | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — HMAC chuẩn** | Secret/body theo vector chính thức. | Digest đúng; hàm so sánh trả true. |
| **T2 — Body bị sửa** | Thay `Hello World!` thành `Hello World?` nhưng giữ chữ ký cũ. | Reject HMAC. |
| **T3 — Secret sai** | Body đúng nhưng tính bằng secret khác. | Reject HMAC. |
| **T4 — Không có header** | POST không có `X-Hub-Signature`. | Trả 401, không xử lý event. |
| **T5 — Header sai định dạng** | `sha256=xyz`, hex thiếu hoặc thêm ký tự lạ. | Trả 401 mà không tạo exception. |
| **T6 — Thuật toán khác** | `sha1=...` khi chính sách chỉ cho sha256. | Reject theo allowlist. |
| **T7 — JSON bị format lại** | Ký chuỗi một dòng, truyền bản pretty-print. | Reject vì bytes khác. |
| **T8 — Body hợp lệ nhưng repo sai** | HMAC đúng với cùng secret nhưng `repository.uuid` khác. | Trả 403, không chạy job. |
| **T9 — Cùng event giao lại** | Delivery lặp do retry hoặc replay. | Không tạo tác dụng phụ lần thứ hai khi đã xử lý. |
| **T10 — Payload quá lớn** | Vượt giới hạn body của service. | Trả 413/đường xử lý lỗi phù hợp, không làm cạn tài nguyên. |

T1 là **unit test HMAC**, không phải bài kiểm tra trực tiếp endpoint trong ví dụ ở phần 6 (vì endpoint đó yêu cầu JSON và repo UUID). Để thử end-to-end, dùng một repository sandbox, secret thử riêng và sự kiện có payload JSON thực.

## 8. Những header nào nên đọc và tin tới đâu?

Bitbucket Cloud gửi một số header metadata:

| Header | Công dụng thực tế | Giới hạn bảo mật |
| --- | --- | --- |
| `X-Hub-Signature` | HMAC kiểm tra raw body khi webhook có secret. | Cần **tự tính và so sánh**; header chỉ là lời khai cho tới khi xác minh. |
| `X-Event-Key` | Xác định loại event như `repo:push`, `pullrequest:created`, `pullrequest:fulfilled`. | **Không phải chữ ký** và không tự chứng minh event hợp lệ. |
| `X-Hook-UUID` | Nhận diện webhook subscription phát sinh delivery. | Có thể làm **khóa tra secret ứng viên**, nhưng phải kiểm HMAC trước khi tin request. |
| `X-Request-UUID` | Hỗ trợ correlation/troubleshooting một request. | Không thay HMAC hay quy trình chống replay. |
| `X-Attempt-Number` | Phản ánh số lần Bitbucket thử gửi payload. | Không khẳng định request đã hay chưa từng được xử lý. |

Chữ ký Bitbucket Cloud được tính trên **body**, không phải toàn bộ header. Vì thế một header `X-Event-Key` có thể bị kẻ không có secret tự ý gửi; **chỉ kiểm HMAC của body chưa ràng buộc mật mã header với event type**. Sau khi xác thực body, ứng dụng vẫn phải kiểm:

- Event key có nằm trong tập được phép xử lý không?
- Payload có cấu trúc tương ứng event key không?
- `repository.uuid` hoặc định danh tương đương trong body có đúng repository đã đăng ký không?
- Branch/PR/commit có đúng chính sách nghiệp vụ không?
- Với hành động có tác động lớn (ví dụ triển khai), có cần gọi API Bitbucket bằng credential đọc riêng để xác nhận trạng thái hiện tại không?

Nếu nhiều webhook cùng trỏ vào một endpoint, lưu mapping **hook UUID → secret** trong kho bảo mật. Dùng `X-Hook-UUID` chỉ như **gợi ý tìm secret**, xác minh HMAC bằng secret đã tìm được, rồi kiểm tra metadata/body thuộc đúng đăng ký và repository. Không cấp quyền chỉ dựa trên giá trị hook UUID trong header.

## 9. Chống replay và xử lý sự kiện gửi lặp

### 9.1. HMAC không có timestamp freshness mặc định

Một kẻ có được **body và chữ ký hợp lệ trước đó** có thể thử gửi lại nguyên cặp dữ liệu ấy. HMAC vẫn đúng vì body không thay đổi. Chữ ký Bitbucket Cloud theo mô tả nêu trên **không tự ràng buộc hạn sử dụng của request**. Vì vậy, không nói rằng “có HMAC là hết replay attack”.

Biện pháp cần có:

1. Dùng TLS và hạn chế log payload/chữ ký để giảm nguy cơ lộ bản giao hợp lệ.
2. Ghi nhận khóa idempotency **bền vững** trước khi thực thi tác dụng phụ.
3. Tạo khóa theo **định danh nghiệp vụ** của sự kiện, ví dụ repository UUID + loại event + commit/PR ID + thay đổi trạng thái thích hợp.
4. Lưu trạng thái `PENDING`, `PROCESSING`, `DONE` hoặc tương đương, xử lý các lần gửi lại an toàn.
5. Với hành động nhạy cảm, xác nhận lại trạng thái PR/branch qua REST API và thực thi theo quyền tối thiểu.

`X-Request-UUID` có ích cho correlation nhưng **không nên là biện pháp chống replay duy nhất** nếu chưa kiểm chứng nó ổn định thế nào giữa các attempts. Với sự kiện không có định danh nghiệp vụ rõ, có thể dùng fingerprint trên raw body kèm hook/repository/event và cửa sổ lưu phù hợp; cần phân biệt hai sự kiện hợp lệ có nội dung giống nhau.

### 9.2. Thiết kế receiver dạng hàng đợi

```mermaid
flowchart TD
    A["HTTPS POST nhận raw body"]
    B{"Signature + repo/event hợp lệ?"}
    C{"Idempotency key đã xử lý?"}
    D["Ghi event vào queue/DB bền vững"]
    E["2xx ACK nhanh"]
    W["Worker xử lý có retry/backoff"]
    X["401/403 hoặc 400"]
    K["2xx: event đã được nhận trước đó"]
    Z["5xx khi không thể ghi nhận<br/>và cần Bitbucket retry"]
    A --> B
    B -->|"Không"| X
    B -->|"Có"| C
    C -->|"Đã xử lý"| K
    C -->|"Mới"| D
    D -->|"Thành công"| E --> W
    D -->|"Thất bại tạm thời"| Z
```

Nếu service trả `200/202/204` **trước khi ghi event vào queue** rồi crash, Bitbucket có thể coi delivery thành công và không gửi lại. Vì vậy, với công việc thật, chỉ ACK khi đã lưu dữ liệu để xử lý tiếp hoặc đã hoàn tất công việc một cách an toàn.

### 9.3. Timeout, retry và giới hạn payload

Theo hướng dẫn troubleshooting của Atlassian:

- Nếu Bitbucket không nhận response trong khoảng **10 giây**, delivery bị đánh dấu timeout; xử lý dài nên chuyển sang worker sau khi ACK nhanh.
- Khi response ở nhóm **HTTP 500–599**, Bitbucket có thể gửi lại tối đa **hai lần nữa**; receiver phải chịu được delivery lặp.
- Webhook payload Cloud có giới hạn khoảng **256 KB**; payload quá lớn có thể không được kích hoạt/gửi theo hành vi được tài liệu mô tả.

Đừng dựa vào retry vô hạn của Bitbucket. Đặt alert, lưu log tóm tắt delivery và có cơ chế đối soát những event quan trọng. Với lỗi xác thực rõ ràng, trả 401/403 thay vì 5xx để không giả vờ đó là lỗi server tạm thời.

## 10. Lưu trữ, phân quyền và luân chuyển webhook secret

### 10.1. Secret tốt trông như thế nào?

- Dùng bộ sinh số ngẫu nhiên mật mã hoặc nút **Generate secret** của Bitbucket, không dùng tên repository, mật khẩu của người dùng hay một chuỗi có thể đoán.
- Dùng secret khác nhau cho từng webhook/consumer nếu có thể.
- Secret không phải API token của Bitbucket, không có quyền gọi API, nhưng **ai biết secret có thể ký giả một payload** cho webhook tương ứng.
- Không chèn secret trong query parameter của URL, commit, `bitbucket-pipelines.yml`, Docker image, screenshot, PR comment hoặc file log.

Đặt secret trong secret manager hoặc biến môi trường được quản lý bảo mật; chỉ cấp quyền đọc cho process nhận webhook hoặc service cần kiểm chữ ký. Giới hạn quyền xem cấu hình trong CI và quản lý truy cập theo vai trò.

### 10.2. Quy trình rotate secret

1. Tạo secret mới ngẫu nhiên; xác định webhook nào sẽ thay đổi.
2. Cập nhật kho secret của receiver và chuẩn bị thời điểm chuyển đổi.
3. Nếu hệ thống hỗ trợ, dùng **khoảng giao thoa ngắn** để receiver tạm chấp nhận **cả secret cũ và mới** đã được cấu hình rõ ràng.
4. Cập nhật webhook Secret trong Bitbucket Cloud; xác thực delivery mới bằng secret mới.
5. Gỡ secret cũ ngay sau khi xác nhận luồng mới hoạt động; kiểm tra các phiên bản service/runner đã được cập nhật.
6. Ghi lại thời gian, người thực hiện, webhook ID, kết quả kiểm tra mà **không ghi giá trị secret**.

Trong quá trình giao thoa, secret cũ vẫn có giá trị xác thực, nên không kéo dài tùy tiện. Nếu secret đã lộ, phải rotate khẩn cấp và điều tra những hành động có thể đã được kích hoạt; đừng chỉ sửa URL.

### 10.3. Khi dùng nhiều webhook hoặc nhiều workspace

Không dùng chung một secret cho toàn bộ tổ chức nếu không cần. Mapping `X-Hook-UUID → secret` phải nằm trong cấu hình đáng tin cậy; sau khi HMAC hợp lệ, kiểm tra tiếp repository UUID và tập sự kiện được phép của hook đó. Một secret cho webhook repository A **không nên cho phép kích hoạt job repository B**.

## 11. Logging, giám sát và bảo vệ endpoint

Nên ghi những trường hữu ích nhưng không lộ dữ liệu nhạy cảm:

| Nên ghi | Tránh ghi |
| --- | --- |
| Thời gian nhận, route, mã HTTP, latency. | Webhook secret, Authorization header. |
| Hook UUID/request UUID khi cần correlation, đã lọc dữ liệu log. | Full raw body chứa thông tin repo, PR, người dùng, metadata nhạy cảm. |
| Event type, repository ID được phép, kết quả HMAC `valid/invalid`. | Chữ ký HMAC đầy đủ trong log công khai. |
| Idempotency key hoặc fingerprint không chứa secret. | Token trong URL, payload chứa credential hoặc dữ liệu cá nhân. |
| Mã lỗi, số retry, số job đã ghi queue, kết quả worker. | Stack trace hoặc phản hồi lộ thông tin cấu hình cho client. |

Các kiểm soát bổ sung:

- **Rate limit và body size limit** trước/ở route nhận, tránh lạm dụng CPU để tính HMAC hoặc làm đầy bộ nhớ.
- **IP allowlist** theo dải IP Bitbucket Cloud được Atlassian công bố nếu phù hợp với firewall, nhưng coi đó là lớp phụ; theo dõi thay đổi IP và cấu hình proxy đúng.
- **WAF/reverse proxy** không được sửa body trước khi xác minh chữ ký; hạn chế log body tại các tầng này.
- **Schema validation** sau khi HMAC hợp lệ: không tin path, URL hoặc shell arguments đến từ event; tránh SSRF/command injection.
- **Credential ít đặc quyền** cho worker đọc PR, gọi API, khởi động CI/CD hoặc deploy.
- **Giám sát tỷ lệ 401/403, 5xx, timeout, event trùng và queue backlog**; đặt alert khi tích hợp ngừng nhận event hợp lệ.

HMAC chứng minh một request được ký bằng shared secret, **không chứng minh người tạo commit hoặc PR có quyền triển khai lên production**. Nếu event có thể kích hoạt deployment, vẫn phải kiểm tra branch protection, approval/merge checks, môi trường triển khai, quyền CI runner và danh tính phát hành.

## 12. Thực hành: bảo vệ webhook của nhóm Payments

### 12.1. Bối cảnh

Nhóm có repository private giả định `acme-eng/checkout-api`. Webhook `payments-ci-events` gửi `repo:push` đến `https://events.example.net/webhooks/bitbucket`. Receiver cần xác minh secret trước khi tạo job CI. Nhân vật:

- **An**: developer có quyền Write trên feature branch.
- **Bình**: reviewer kiểm tra PR.
- **Chi**: repository admin cấu hình webhook và cấp secret theo quy trình.
- **Dũng**: người vận hành receiver/CI, quản lý secret và nhật ký.

Mục tiêu thực hành là chứng minh endpoint **không chấp nhận request chưa xác thực**, chứ không thực sự triển khai ứng dụng.

### 12.2. Bước thực hành

1. Chi tạo **webhook trong repository sandbox** với URL HTTPS thật do nhóm kiểm soát và bật xác minh chứng chỉ.
2. Chi tạo secret mạnh; Dũng lưu secret trong secret manager và cấu hình receiver; không sao chép secret vào Git.
3. Dũng xác minh hàm HMAC bằng vector `Hello World!` chính thức.
4. Dũng chạy receiver demo (hoặc triển khai phiên bản có queue) và kiểm tra cấu hình `EXPECTED_REPOSITORY_UUID`.
5. An push một commit **vào feature branch sandbox** để phát sinh `repo:push`; không cần push trực tiếp `main`.
6. Xem lịch sử delivery của webhook trong Bitbucket và quan sát request hợp lệ nhận `204` ở receiver demo.
7. Thực hiện các unit test T2–T8 để chứng minh body/header bị thay đổi bị từ chối; **không dùng secret production trong bài test**.
8. Mô phỏng một delivery lặp trong môi trường test và kiểm tra cơ chế idempotency nếu đã xây dựng worker.
9. Dũng bật giám sát lỗi và ghi nhận kết quả, Chi kiểm tra quyền webhook và chính sách luân chuyển secret.

### 12.3. Bảng kiểm chứng

| Điều cần xác nhận | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- |
| URL/Certificate | HTTPS hợp lệ; không bật Skip certificate verification. | Cấu hình webhook/TLS. |
| Secret | Được sinh ngẫu nhiên và lưu bảo mật. | Trạng thái `secret_set` hoặc cấu hình, **không lộ secret**. |
| HMAC test vector | Digest khớp chữ ký chính thức. | Kết quả unit test. |
| Delivery hợp lệ | Signature valid, đúng repo/event; demo trả 204. | Log chỉ ghi metadata đã lọc. |
| Delivery sai signature | Trả 401, không chạy job. | Test âm tính. |
| Repo/event không hợp lệ | Trả 403 hoặc kết quả từ chối tương ứng. | Test policy. |
| Body bị đổi | HMAC mismatch dù JSON có thể vẫn parse được. | Test raw-body tamper. |
| Delivery trùng | Không sinh thêm tác dụng phụ. | Idempotency record trong sandbox. |
| Secret rotation | Delivery bằng secret mới hoạt động, secret cũ bị loại. | Biên bản rotate đã che dữ liệu. |

**Tiêu chí đạt:** Người học nêu được vì sao **HTTPS và HMAC không thay thế nhau**, chỉ đúng byte dùng để tính HMAC và chứng minh request bị sửa hoặc không có secret sẽ bị từ chối; với hệ thống sản xuất phải mở rộng bằng idempotency và xác nhận quyền nghiệp vụ.

## 13. Chẩn đoán sự cố webhook

Bitbucket Cloud cung cấp giao diện xem lịch sử request của webhook:

1. Mở repository → **Settings → Webhooks**.
2. Tại webhook cần kiểm tra, chọn **View requests**.
3. Nếu chưa bật lịch sử, chọn **Enable history**; sau đó phát sinh một event thử.
4. Dùng **Load new requests**, mở **View details** để xem thời gian, status code và thông tin request/response.
5. Đối chiếu dữ liệu với log phía receiver, tránh sao chép secret hoặc payload nhạy cảm sang ticket công khai.

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không có delivery mới | Webhook inactive, sai trigger, payload quá lớn hoặc không có event. | Kiểm tra Active, Triggers, kích thước, xem View requests và event thực tế. |
| `NETWORK ERROR` | DNS, firewall, cổng, route hoặc server không thể kết nối. | Kiểm tra URL HTTPS, firewall và DNS; allowlist IP nếu dùng chính sách mạng. |
| Lỗi chứng chỉ TLS | Chứng chỉ hết hạn, sai hostname hoặc thiếu CA chain. | Sửa TLS/certificate; **không bật Skip certificate verification** để né lỗi production. |
| `401 Unauthorized` | Thiếu `X-Hub-Signature`, secret sai, body bị biến đổi hoặc thuật toán không hỗ trợ. | Kiểm tra secret hai phía, raw bytes, parser order và định dạng `sha256=hex`. |
| `403 Forbidden` | Repo UUID/event không đúng allowlist, hoặc policy từ chối. | Đối chiếu hook UUID, repo UUID, event và cấu hình phân quyền. |
| `400 Bad Request` | JSON hoặc schema lỗi sau xác minh. | Kiểm tra cấu trúc payload, charset và giới hạn input. |
| `413 Payload Too Large` | Receiver chặn payload vượt giới hạn. | Cấu hình size limit phù hợp, xử lý số lượng event; nhớ giới hạn phía Cloud. |
| `500–599` rồi delivery lặp | Receiver lỗi hoặc queue không khả dụng; Bitbucket thử lại theo chính sách. | Sửa lỗi tạm thời, dùng idempotency, kiểm tra retry/attempts. |
| `TIMEOUT` | Xử lý quá lâu, không phản hồi trước ngưỡng Cloud. | Ghi queue nhanh rồi ACK; xử lý nặng ở worker. |
| Signature mismatch chỉ với payload Unicode | Chuyển mã, thay line ending hoặc body bị serialize lại. | Tính HMAC trên raw Buffer, giữ nguyên UTF-8. |
| Chữ ký đúng nhưng job bị kích hoạt sai repo | Chỉ kiểm HMAC mà không kiểm `repository.uuid` hoặc scope. | Ràng buộc mapping hook/secret → repository/event và xác minh policy. |
| Nhiều job cho một push | Retry/replay hoặc nhiều webhook trùng subscription. | Dùng khóa idempotency và rà soát danh sách webhook/trigger. |

### 13.1. Trình tự điều tra nên theo lớp

**TLS/network → webhook Active/Triggers → header có chữ ký → raw body/HMAC → schema/repository/event → idempotency → queue/worker → hành động nghiệp vụ.**

Không vội tắt xác minh chứng chỉ, bỏ HMAC hoặc mở rộng quyền khi chưa biết lỗi ở lớp nào. Trong môi trường production, mọi thay đổi security control phải được review như một thay đổi mã quan trọng.

## 14. Checklist triển khai production

- [ ] URL nhận webhook dùng **HTTPS** với chứng chỉ CA đáng tin cậy, hostname chính xác, cơ chế gia hạn/giám sát.
- [ ] Không bật **Skip certificate verification**.
- [ ] Secret đủ ngẫu nhiên, riêng theo webhook/consumer, chỉ lưu trong secret manager.
- [ ] Không có secret trong URL, source, PR, pipeline YAML hoặc logs.
- [ ] Receiver từ chối request thiếu/sai `X-Hub-Signature`.
- [ ] HMAC tính trên **raw request body**; không parse/serialize JSON trước khi xác minh.
- [ ] Header chỉ chấp nhận thuật toán hash nằm trong allowlist; hiện Cloud dùng sha256.
- [ ] So sánh chữ ký bằng constant-time API và kiểm tra độ dài trước.
- [ ] Sau HMAC, kiểm tra repository, loại event, schema, branch/PR và policy.
- [ ] Không tin `X-Event-Key`, `X-Hook-UUID` hoặc IP nguồn như bằng chứng độc lập.
- [ ] Có body size limit, rate limit, timeout và hàng đợi bền vững.
- [ ] Ghi idempotency key để retry/replay không tạo tác dụng phụ lặp.
- [ ] ACK 2xx chỉ sau khi ghi nhận event an toàn; xử lý nặng ngoài request.
- [ ] Secret rotation có kế hoạch, thời gian giao thoa ngắn và khả năng thu hồi nhanh.
- [ ] Không ghi raw body/chữ ký/token nhạy cảm trong log hoặc error response.
- [ ] Có monitoring cho TLS lỗi, 401/403, 5xx, timeout, retry và backlog.
- [ ] Worker dùng quyền tối thiểu; tác vụ deploy kiểm tra lại trạng thái thực từ Bitbucket.
- [ ] Đã chạy unit test vector chính thức và test âm tính trong sandbox.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Endpoint đã dùng HTTPS. Có thể bỏ webhook secret vì đường truyền đã được mã hóa không?  
**Đáp án:** Không. HTTPS bảo vệ kết nối và xác thực server với Bitbucket, nhưng bất kỳ client nào cũng có thể gửi POST qua HTTPS. HMAC dùng secret giúp kiểm tra body của delivery.

**Câu 2.** Header nào chứa chữ ký trên webhook Bitbucket Cloud khi đã cấu hình secret?  
**Đáp án:** `X-Hub-Signature`, hiện có định dạng `sha256=<64 ký tự hex>`.

**Câu 3.** HMAC được tính trên JSON object sau khi parse hay raw body?  
**Đáp án:** Trên **raw request body** nguyên byte, trước khi parse hoặc format lại JSON.

**Câu 4.** Nếu hai payload JSON có ý nghĩa giống nhau nhưng khoảng trắng khác nhau, chữ ký có chắc giống không?  
**Đáp án:** Không. HMAC phụ thuộc bytes thực tế; định dạng whitespace khác có thể tạo digest khác.

**Câu 5.** Vì sao không dùng `===` để so sánh HMAC?  
**Đáp án:** So sánh thông thường có thể rò rỉ thông tin qua thời gian. Dùng `timingSafeEqual` hoặc API constant-time tương đương và kiểm tra độ dài trước.

**Câu 6.** Nếu secret không được thiết lập trong webhook, Bitbucket Cloud có tự gửi `X-Hub-Signature` không?  
**Đáp án:** Không. Endpoint production cần reject delivery thiếu chữ ký nếu chính sách yêu cầu secret.

**Câu 7.** Có nên bật `Skip certificate verification` để sửa nhanh lỗi chứng chỉ hết hạn không?  
**Đáp án:** Không trên production. Cần sửa chứng chỉ/CA chain và hostname; tắt xác minh tạo rủi ro MITM.

**Câu 8.** Signature valid nhưng `repository.uuid` khác repository được phép. Có được kích hoạt CI không?  
**Đáp án:** Không. Phải kiểm tra binding secret/hook với repository và loại event, sau đó mới cho xử lý.

**Câu 9.** Header `X-Event-Key: pullrequest:fulfilled` có tự chứng minh PR đã merge không?  
**Đáp án:** Không. Header không phải chữ ký và có thể bị giả mạo. Sau HMAC, kiểm cấu trúc payload và khi cần gọi REST API xác nhận trạng thái PR trước hành động quan trọng.

**Câu 10.** HMAC giúp chống mọi replay attack chưa?  
**Đáp án:** Chưa. Bản request cũ có body và chữ ký hợp lệ có thể bị phát lại; cần idempotency, kiểm tra trạng thái và biện pháp bổ sung.

**Câu 11.** Một request mất 30 giây để xử lý build rồi mới trả 200. Có phù hợp với webhook Bitbucket Cloud không?  
**Đáp án:** Không. Cloud có ngưỡng timeout khoảng 10 giây; nên ghi queue nhanh rồi ACK, xử lý lâu ở worker.

**Câu 12.** Webhook nhận lại cùng sự kiện hai lần do retry. Consumer nên thực thi deploy hai lần không?  
**Đáp án:** Không. Consumer cần idempotency và kiểm tra trạng thái thực; một event chỉ tạo tác dụng phụ hợp lệ theo quy trình.

**Câu 13.** Secret vừa được thay trong Bitbucket, receiver vẫn dùng secret cũ. Điều gì xảy ra?  
**Đáp án:** HMAC không khớp và receiver trả 401. Cần cập nhật đồng bộ secret, xác minh delivery mới và thu hồi secret cũ.

**Câu 14.** Trong trường hợp cần xác thực webhook từ nhiều repository, có thể chọn secret dựa trên `X-Hook-UUID` và tin ngay vào UUID đó không?  
**Đáp án:** Có thể dùng UUID như **gợi ý chọn secret ứng viên**, nhưng phải xác minh HMAC rồi đối chiếu repository/event với mapping tin cậy trước khi xử lý.

## 16. Ghi nhớ

Một webhook an toàn trên Bitbucket Cloud cần **HTTPS hợp lệ và bật xác minh chứng chỉ**, **secret mạnh**, **HMAC trên raw body** và **so sánh constant-time**. Header `X-Hub-Signature` chỉ đáng tin khi được tính lại và so sánh thành công; sau đó ứng dụng vẫn phải kiểm tra repository, event, quyền và trạng thái nghiệp vụ. Khi vận hành thật, bổ sung **idempotency chống replay/duplicate, ghi queue bền vững, phản hồi nhanh, giới hạn tài nguyên, luân chuyển secret và logging an toàn**. Không đổi sự an toàn lấy việc “webhook chạy được” bằng cách tắt TLS verification hoặc bỏ bước kiểm chữ ký.

### Tài liệu tham khảo chính thức

- [Atlassian — Manage webhooks (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): tạo webhook, Secret, `X-Hub-Signature`, raw body, HMAC SHA-256, kiểm soát certificate verification và test vector.
- [Atlassian — Event payloads (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` và cấu trúc event.
- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): View requests, Enable history, lỗi network/TIMEOUT, retry và giới hạn payload.
- [Atlassian — Bitbucket Cloud REST API: repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): tạo và cập nhật thuộc tính secret, chỉ có chữ ký khi secret được đặt.
- [Atlassian — Verify webhook signature with example Python code](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/): đối chiếu chữ ký với payload thực của Bitbucket Cloud.
