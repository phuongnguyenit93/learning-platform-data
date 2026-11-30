# Webhooks và callback chứa dữ liệu cá nhân

> **Chương:** API và microservices  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt webhook, callback API và URL chuyển hướng trong trình duyệt; chỉ ra các điểm mà dữ liệu cá nhân bị gửi cho hệ thống khác.
2. Thiết kế sự kiện và payload theo **mục đích rõ ràng, tối thiểu hóa dữ liệu, phạm vi người nhận và thời hạn lưu**.
3. Bảo vệ webhook ở cả chiều gửi và chiều nhận bằng TLS, xác thực thông điệp, kiểm tra quyền theo tenant, chống phát lại và phòng ngừa SSRF.
4. Triển khai xử lý bất đồng bộ có idempotency, retry, hàng đợi lỗi và quan sát vận hành mà không sao chép tràn lan dữ liệu cá nhân.
5. Tổ chức việc sửa/xóa dữ liệu, thu hồi quyền chia sẻ và phối hợp với bên nhận khi có yêu cầu của chủ thể dữ liệu hoặc sự cố.

## 1. Webhook và callback có gì đặc biệt đối với quyền riêng tư?

Trong kiến trúc API và microservices, **webhook** thường là một HTTP request do hệ thống phát sự kiện chủ động gửi đến endpoint đã đăng ký khi một sự kiện xảy ra. **Callback** là cách gọi rộng hơn cho một lời gọi/ngữ cảnh phản hồi được thực hiện sau một thao tác; có thể là HTTP callback giữa các dịch vụ hoặc URL điều hướng người dùng quay lại sau một quy trình. Cả hai đều có thể vô tình mang dữ liệu cá nhân.

Ví dụ, dịch vụ đơn hàng gửi webhook đến đối tác vận chuyển khi đơn được xác nhận. Nếu payload chứa họ tên, điện thoại, địa chỉ, email và toàn bộ lịch sử mua hàng, một sự kiện vận hành đã trở thành **hoạt động chia sẻ dữ liệu cá nhân** với nhiều trường có thể vượt nhu cầu giao hàng.

~~~mermaid
flowchart LR
    A["Ứng dụng / microservice A"] -->|"Sự kiện nghiệp vụ"| Q[("Outbox / hàng đợi")]
    Q -->|"HTTPS webhook"| R["Endpoint của bên nhận"]
    R -->|"Xử lý / lưu trữ"| D[("Hệ thống đối tác")]
    B["Đăng ký và chính sách<br/>mục đích, quyền, thời hạn"] -.-> A
    B -.-> Q
    B -.-> R
~~~

Một webhook có thể được gửi lặp lại khi lỗi mạng, bị lưu vào queue, dead-letter queue, API gateway log, monitoring và hệ thống đối tác. Vì vậy cần tính **số bản sao, số người có quyền truy cập và thời gian tồn tại**, không chỉ xét payload lúc gửi thành công.

### 1.1. Phân biệt ba luồng thường bị nhầm

| Cơ chế | Diễn giải | Ví dụ | Nguy cơ quyền riêng tư |
| --- | --- | --- | --- |
| **Webhook server-to-server** | Bên phát chủ động gửi sự kiện đến URL đăng ký | `POST /hooks/order.status` đến hệ thống đối tác | Gửi sang người nhận sai, lộ payload qua queue/retry, thiếu xác thực hoặc giới hạn dữ liệu |
| **Callback API server-to-server** | Hệ thống gọi lại endpoint khi tác vụ bất đồng bộ hoàn thành | Dịch vụ xác minh trả kết quả cho dịch vụ yêu cầu | Trả nhầm hồ sơ/tenant, đưa chi tiết nhạy cảm vào callback khi chỉ cần trạng thái |
| **Browser redirect/callback URL** | Chuyển trình duyệt người dùng về URL sau đăng nhập/thanh toán | `https://app.example.test/callback?code=...` | Dữ liệu trong URL có thể vào history, proxy log hoặc referrer; callback URL sai có thể làm lộ mã xác thực |

**Không nên coi callback từ trình duyệt là nguồn bằng chứng hoàn tất giao dịch.** Với thanh toán hoặc xác minh danh tính, backend phải xác minh trạng thái từ hệ thống tin cậy qua kênh phù hợp, áp dụng đối chiếu ID giao dịch và quyền truy cập; URL người dùng trở về chỉ phục vụ điều hướng hoặc hiển thị trạng thái.

## 2. Những dữ liệu nào có thể xuất hiện trong webhook?

| Nhóm | Ví dụ | Rủi ro | Cách tiếp cận |
| --- | --- | --- | --- |
| Định danh trực tiếp | Họ tên, số điện thoại, email, số giấy tờ, địa chỉ | Nhận diện cá nhân và mở rộng phạm vi chia sẻ | Chỉ gửi trường thực sự cần cho mục đích đã xác định |
| Định danh gián tiếp | `customerId`, `employeeId`, mã hồ sơ, mã thiết bị | Đối tác có thể nối dữ liệu với hồ sơ hoặc lịch sử hành vi | Dùng mã tham chiếu riêng phạm vi đối tác khi có thể; phân quyền truy xuất |
| Thuộc tính nhạy cảm | Thông tin sức khỏe, tài chính, vị trí chính xác, ghi chú tự do | Tác động lớn nếu lộ và có thể tiết lộ bối cảnh riêng tư | Tránh đưa vào webhook phổ thông; đánh giá nhu cầu và kiểm soát chuyên biệt |
| Dấu vết xác thực | Access token, refresh token, session cookie, API key | Nguy cơ chiếm quyền truy cập | Không đưa credential vào payload, URL hoặc log; dùng kênh quản lý bí mật riêng |
| Metadata | URL, IP, user-agent, header, trace baggage | Có thể liên kết cá nhân, chứa định danh bất ngờ | Không forward nguyên request/response; dùng danh sách trường cho phép |
| Thông tin sự kiện | Loại sự kiện, thời gian, trạng thái, số lượng | Có thể suy ra hành vi nhạy cảm nếu loại sự kiện quá cụ thể | Đánh giá cả tên sự kiện và bối cảnh; tổng hợp hoặc giảm độ chi tiết khi đủ |

Payload ít trường hơn chưa chắc vô hại: sự kiện `medical_test.positive` gắn với một mã hồ sơ có thể tự tiết lộ tình trạng sức khỏe. Vì vậy phải đánh giá **ý nghĩa của sự kiện, khả năng liên kết và người nhận**, không chỉ kiểm tra sự hiện diện của email hay điện thoại.

### 2.1. Payload quá rộng và payload đề xuất

**Không nên gửi nguyên object nội bộ** (dữ liệu minh họa hoàn toàn giả):

~~~json
{
  "event": "order.confirmed",
  "order": {
    "id": "ord-4831",
    "customer": {
      "id": "cus-938127",
      "name": "Nguyen Van A",
      "email": "customer@example.test",
      "phone": "0900000000",
      "address": "123 Example Street",
      "birthDate": "1990-01-01"
    },
    "products": [{ "sku": "p-1", "name": "Example item" }],
    "internalNotes": "Ghi chú nội bộ không dành cho đối tác"
  }
}
~~~

**Nếu đối tác chỉ cần biết có thay đổi trạng thái**, có thể dùng **thông báo tham chiếu (thin event)**:

~~~json
{
  "schema_version": "1",
  "event_id": "evt_c7f4c69b-e4c0-45a4-92d8-c900f349b717",
  "event_type": "order.status_changed",
  "occurred_at": "2026-11-30T03:00:00Z",
  "resource_ref": "partner_order_ref_47e4",
  "status": "ready_for_pickup"
}
~~~

Mã `resource_ref` cần là mã riêng dành cho đối tác, khó đoán, không chứa thông tin nhận diện trực tiếp và chỉ có nghĩa trong phạm vi quyền đã cấp. **Mã tham chiếu vẫn có thể là dữ liệu cá nhân** nếu người nhận có thể gắn nó với một cá nhân. Tránh sử dụng số thứ tự dễ dò làm khóa tra cứu tài nguyên không có xác thực.

Nếu đối tác thật sự cần tên, số điện thoại và địa chỉ để vận chuyển, có hai thiết kế cần cân nhắc: (a) gửi **chỉ** những trường đã được thỏa thuận trong webhook có bảo vệ phù hợp; hoặc (b) gửi sự kiện tham chiếu rồi cho đối tác gọi **API truy xuất theo quyền** để lấy dữ liệu cần thiết, trong thời gian được phép. Phương án (b) giảm việc nhân bản dữ liệu trong mọi lần retry nhưng không loại bỏ nghĩa vụ chia sẻ và bảo vệ dữ liệu khi API được gọi.

## 3. Privacy by Design: quyết định trước khi gửi

Mỗi subscription hoặc tích hợp webhook nên gắn với một **hợp đồng dữ liệu**: lý do gửi, bên nhận, loại event, danh sách trường, thời điểm gửi, bảo mật, lưu giữ và trách nhiệm xử lý quyền của chủ thể dữ liệu.

| Câu hỏi thiết kế | Quyết định thực hành |
| --- | --- |
| Tại sao gửi? | Ghi mục đích cụ thể như cập nhật trạng thái giao hàng hoặc thông báo xử lý hồ sơ; không mở rộng sang quảng cáo/phân tích khi chưa đánh giá |
| Ai là bên nhận? | Xác minh tổ chức, endpoint, tenant, phạm vi hợp đồng và quyền nhận từng loại sự kiện |
| Gửi những trường nào? | Tạo schema allowlist và version; không serialize object toàn bộ; loại ghi chú và metadata tự do |
| Có cần định danh không? | Ưu tiên event ID, resource reference scoped hoặc API fetch-on-demand thay vì user ID gốc |
| Người dùng có được thông báo? | Nội dung minh bạch và cơ sở xử lý/chia sẻ theo pháp luật áp dụng; đánh giá trường hợp cần sự đồng ý |
| Dữ liệu đến đâu, giữ bao lâu? | Kiểm tra địa điểm xử lý, bên phụ, queue, log, backup và thời hạn ở hai phía |
| Khi quyền thay đổi hoặc hết mục đích? | Dừng subscription, thu hồi token, hỗ trợ sửa/xóa và xử lý bản sao đã gửi phù hợp nghĩa vụ |

Không thể khẳng định mọi webhook phải dựa trên đồng ý hoặc mọi webhook là “xử lý theo hợp đồng”: **cơ sở xử lý và vai trò pháp lý** của từng bên cần được xác định theo bối cảnh và pháp luật áp dụng. Với dữ liệu nhạy cảm, chia sẻ xuyên biên giới hoặc hoạt động theo dõi diện rộng, cần xem xét đánh giá tác động quyền riêng tư và biện pháp bổ sung.

### 3.1. Chia sẻ đúng tenant và đúng quyền

Trong hệ thống đa tenant, việc kiểm tra webhook secret hợp lệ chỉ chứng minh request liên quan tới một subscription cụ thể. Còn phải xác nhận **subscription thuộc tenant nào, sự kiện thuộc tenant nào, và tenant đó đã cấp quyền nhận loại event/trường nào**.

Không lấy `tenant_id` từ header do bên ngoài tự khai rồi tin tưởng ngay. Phải gắn danh tính subscription với tenant và quyền trong cấu hình server đáng tin; kiểm tra quyền ở cả thời điểm tạo sự kiện và ngay trước khi gửi. Nếu quyền bị thu hồi trong khi sự kiện đang chờ retry, worker cần kiểm tra lại để không tiếp tục chia sẻ.

## 4. Bảo vệ kết nối, danh tính và nội dung thông điệp

Một webhook cần đáp ứng ba yêu cầu khác nhau:

1. **Bảo mật đường truyền:** sử dụng HTTPS/TLS với xác minh chứng chỉ và hostname; tránh chế độ bỏ qua xác minh. TLS bảo vệ chặng kết nối nhưng bên nhận vẫn đọc được payload.
2. **Xác thực nguồn gửi và toàn vẹn:** sử dụng cơ chế phù hợp như chữ ký HMAC trên toàn bộ raw body kèm timestamp, hoặc mTLS / xác thực danh tính service theo thiết kế. Chữ ký HMAC **không mã hóa nội dung**.
3. **Phân quyền cho đúng tài nguyên và bên nhận:** kiểm tra event type, tenant, subscription, quyền truy xuất resource và mục đích. Một request có chữ ký hợp lệ vẫn phải bị từ chối nếu không đủ quyền hoặc sai schema.

### 4.1. HMAC signature và chống replay

Một giao ước webhook có thể sử dụng các header:

~~~http
POST /webhooks/order HTTP/1.1
Host: receiver.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1796007600
X-Webhook-Signature: sha256=<64 hex characters>
~~~

Ý tưởng ký:

~~~text
signed_bytes = UTF8(timestamp + ".") || exact_raw_HTTP_body_bytes
signature = HMAC_SHA256(subscription_secret, signed_bytes)
~~~

Bên nhận tính lại HMAC từ **đúng bytes nhận qua HTTP**, so sánh an toàn về thời gian và chỉ chấp nhận timestamp nằm trong cửa sổ cho phép. Không parse JSON rồi serialize lại trước khi xác minh vì thứ tự key, khoảng trắng và escape có thể làm thay đổi bytes; không bỏ qua dấu chấm phân cách hay phiên bản định dạng ký khi hai bên đã thống nhất.

**Timestamp chỉ hạn chế cửa sổ phát lại, chưa đủ loại bỏ replay.** Cần lưu hoặc kiểm tra `event_id`/`delivery_id` đã nhận và bảo đảm xử lý idempotent trong thời gian phù hợp. Sự kiện retry hợp lệ có thể đến lại với body tương tự; phải xử lý nghiệp vụ tối đa một lần cho mỗi ID theo thiết kế.

Khóa ký nên **riêng theo subscription/bên nhận**, lưu trong secret manager/KMS hoặc cơ chế quản lý được phê duyệt, có rotation và khả năng thu hồi. Không đặt khóa vào URL, source, commit, trace, log hay báo cáo lỗi. Nếu tổ chức cần bảo đảm danh tính giữa các tổ chức bằng chữ ký bất đối xứng hoặc mTLS, chọn giao thức và quản lý khóa phù hợp thay vì tự phát minh định dạng mật mã.

### 4.2. Ví dụ TypeScript: xác minh chữ ký trên raw body

Đoạn mã sau mô tả một bộ kiểm tra HMAC tối thiểu cho **bên nhận**. Tên header và chuỗi ký chỉ đúng với **giao ước minh họa** ở trên; phải triển khai theo đặc tả của nhà cung cấp thực tế nếu dùng dịch vụ bên ngoài.

~~~typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type SignedHeaders = {
  "x-webhook-timestamp"?: string;
  "x-webhook-signature"?: string;
};

function verifyWebhook(
  rawBody: Buffer,
  headers: SignedHeaders,
  subscriptionSecret: Buffer,
  nowSeconds = Math.floor(Date.now() / 1000)
): boolean {
  const timestamp = headers["x-webhook-timestamp"];
  const signature = headers["x-webhook-signature"];

  if (!timestamp || !/^[0-9]{10,15}$/.test(timestamp)) return false;
  const sentAt = Number(timestamp);
  if (!Number.isSafeInteger(sentAt)) return false;
  if (Math.abs(nowSeconds - sentAt) > 300) return false;

  // Chỉ chấp nhận đúng định dạng sha256=<64 ký tự hex>.
  const match = /^sha256=([a-fA-F0-9]{64})$/.exec(signature ?? "");
  if (!match) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(timestamp + ".", "utf8"),
    rawBody,
  ]);
  const expected = createHmac("sha256", subscriptionSecret)
    .update(signedBytes)
    .digest();
  const provided = Buffer.from(match[1], "hex");

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
~~~

Sau khi `verifyWebhook(...)` trả `true`, bên nhận còn phải thực hiện tuần tự: parse JSON có giới hạn kích thước và chiều sâu, kiểm tra schema và tenant/subscription, tra quyền theo event/resource, đối chiếu `event_id` trong kho idempotency, sau đó mới xử lý nghiệp vụ. Kiểm tra idempotency cần **nguyên tử** (ví dụ unique constraint/transaction) để hai request đồng thời không cùng thực thi.

Giới hạn của ví dụ: phần tích hợp HTTP framework phải giữ `rawBody` chính xác, chặn body quá lớn, áp dụng rate limit và timeout, nhận khóa từ hệ thống quản lý bí mật và xử lý rotation. Không in raw body hoặc signature header trong log lỗi. Nếu timestamp sender không đồng bộ hoặc quá hạn do retry, hãy thực hiện một lần gửi lại có timestamp/chữ ký mới theo hợp đồng; không tắt kiểm tra chống replay để “chữa lỗi”.

### 4.3. Không gửi dữ liệu cá nhân trong URL và query string

**Không tốt:**

~~~text
https://partner.example.test/callback?email=customer%40example.test&phone=0900000000&token=SECRET
~~~

URL có thể xuất hiện trong lịch sử trình duyệt, proxy log, access log, giám sát, báo cáo lỗi hoặc referrer. Dùng endpoint cố định, truyền event qua body tối thiểu và header xác thực phù hợp; credential không thuộc payload nghiệp vụ.

Đối với **OAuth/OpenID Connect redirect callback**, phải tuân thủ giao thức tương ứng: dùng redirect URI đã đăng ký, kiểm tra `state` và các cơ chế bảo vệ thích hợp (ví dụ PKCE cho authorization code), tránh đưa access token hoặc dữ liệu cá nhân trực tiếp vào URL. Không hoán đổi callback frontend với webhook đã xác thực giữa hai server.

## 5. Webhook URL là đầu ra mạng: phòng ngừa SSRF và gửi nhầm

Nếu khách hàng hoặc bên thứ ba có thể tự nhập `callback_url`, hệ thống phát webhook có thể bị lợi dụng để gọi tài nguyên nội bộ, địa chỉ loopback, máy metadata hoặc dịch vụ đặc quyền. Đây là nguy cơ **Server-Side Request Forgery (SSRF)**, đồng thời có thể làm rò rỉ dữ liệu cá nhân sang endpoint không được kiểm soát.

### 5.1. Kiểm soát endpoint đăng ký

- Chỉ cho phép đăng ký endpoint khi tài khoản/tenant có quyền và gắn endpoint với một subscription cụ thể.
- Ưu tiên danh sách miền/endpoint được thẩm định cho tích hợp doanh nghiệp. Nếu cho phép URL động, yêu cầu HTTPS, giới hạn port/protocol, xác thực quyền sở hữu endpoint và không chấp nhận userinfo trong URL.
- Phân giải và kiểm tra các địa chỉ đích (IPv4/IPv6); từ chối loopback, link-local, private/internal, IP metadata, IP đặc biệt và dải không được phê duyệt. Kiểm soát cả trường hợp DNS rebinding, CNAME và nhiều địa chỉ trả về; kiểm tra tại thời điểm kết nối, kết hợp egress policy.
- Không tự động theo HTTP redirect đến địa chỉ mới; mỗi đích redirect cần được kiểm tra lại hoặc tắt redirect hoàn toàn.
- Áp dụng proxy/egress firewall và phân tách mạng để worker phát webhook không thể truy cập dịch vụ nội bộ ngoài phạm vi.
- Giới hạn timeout, kích thước response, số lần retry và tần suất gửi; tránh dùng callback URL như công cụ quét mạng.
- Khi đối tác đổi domain hoặc subscription, có quy trình xác minh lại để ngăn gửi tiếp đến endpoint đã hết quyền sở hữu.

Chỉ kiểm tra URL “bắt đầu bằng `https://`” hoặc “không chứa `localhost`” là **chưa đủ**. Cũng không thể xác nhận hoàn toàn an toàn chỉ bằng DNS lookup một lần ở thời điểm lưu cấu hình.

### 5.2. Xác minh người nhận trước khi gửi PII

Khi đăng ký webhook mới, có thể sử dụng challenge/response để chứng minh endpoint do bên nhận kiểm soát, sau đó **chỉ gửi sự kiện thật khi đã phê duyệt subscription và phạm vi dữ liệu**. Cần có khả năng vô hiệu hóa nhanh endpoint bị sai/có dấu hiệu bị chiếm quyền. Nếu người nhận dùng nhiều môi trường, tách endpoint và khóa của staging khỏi production.

## 6. Thiết kế dữ liệu và hàng đợi bất đồng bộ

Sự kiện webhook thường được tạo khi một transaction hoàn tất, rồi phát từ worker. Mô hình **transactional outbox** giúp ghi sự kiện cùng giao dịch nghiệp vụ nhằm hạn chế mất sự kiện khi dịch vụ gặp lỗi giữa việc cập nhật DB và gửi HTTP.

~~~mermaid
sequenceDiagram
    participant App as Dịch vụ nghiệp vụ
    participant DB as DB + Outbox
    participant Worker as Delivery worker
    participant Partner as Bên nhận
    App->>DB: Cập nhật trạng thái + ghi event tối thiểu (1 transaction)
    Worker->>DB: Lấy sự kiện cần gửi
    Worker->>Worker: Kiểm tra subscription, tenant, phạm vi, ký payload
    Worker->>Partner: POST HTTPS webhook
    alt Phản hồi thành công theo giao ước
        Partner-->>Worker: 2xx
        Worker->>DB: Ghi nhận delivery đã nhận
    else Timeout hoặc lỗi tạm thời
        Partner-->>Worker: Timeout / retryable error
        Worker->>DB: Lên lịch retry có backoff
    end
~~~

**Outbox không bắt buộc phải chứa toàn bộ dữ liệu cá nhân**. Có thể lưu sự kiện tối thiểu và tham chiếu tài nguyên, rồi khi worker chuẩn bị gửi mới tra dữ liệu theo quyền. Cách này cần bảo đảm snapshot/ngữ nghĩa của event: nếu dữ liệu đã thay đổi hoặc quyền bị thu hồi, worker phải có quy tắc rõ ràng về phát sự kiện hiện tại, hủy hoặc tái dựng dữ liệu đã được cho phép tại thời điểm phù hợp.

### 6.1. Retry, idempotency và thứ tự

| Vấn đề | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Request gửi thành công nhưng mất response | Bên phát retry, bên nhận xử lý hai lần | `event_id` ổn định; idempotency nguyên tử theo phạm vi subscription và event |
| Gửi lại khi endpoint sai | Một payload nhạy cảm bị chia sẻ nhiều lần cho nơi không phù hợp | Xác minh endpoint, quyền nhận và trạng thái subscription trước từng lần gửi |
| Hàng đợi tích tụ sự kiện cũ | Dữ liệu cá nhân tồn tại lâu và có thể quá hạn | TTL, giới hạn lần retry và chính sách xóa event hết hạn; giám sát backlog |
| Event tới không theo thứ tự | Cập nhật trạng thái cũ đè trạng thái mới | Event version/sequence, kiểm tra version hoặc truy xuất trạng thái hiện tại |
| Payload xuất hiện trong dead-letter queue | Mở rộng nơi lưu dữ liệu nhạy cảm | Tránh lưu bản rõ dư thừa; mã hóa, RBAC, TTL và cơ chế xử lý có kiểm toán |
| Lỗi 4xx/5xx xử lý không nhất quán | Retry vô hạn hoặc bỏ sự kiện cần thiết | Hai bên thống nhất mã phản hồi, retryable error, backoff, dead-letter và cảnh báo |
| Endpoint nhận quá chậm | Tắc worker, tăng bản sao và rủi ro quá tải | Timeout, concurrency limit, rate limit và phản hồi chấp nhận nhanh sau khi ghi bền vững |

Không mặc định tất cả HTTP 4xx đều không cần retry hoặc tất cả 5xx đều an toàn để retry; cần theo **hợp đồng giao nhận**. Thông thường, bên nhận xác minh và ghi sự kiện bền vững rồi phản hồi nhanh, xử lý nghiệp vụ bất đồng bộ. Chỉ phản hồi “thành công” khi đã đạt mức bảo đảm nhận dữ liệu đã cam kết; đừng phản hồi 2xx trước khi bảo đảm sự kiện đã được lưu hoặc xử lý theo giao ước.

### 6.2. Quyền bị thu hồi giữa hai lần gửi

Giả sử người dùng rút lại quyền chia sẻ hoặc hợp đồng đối tác đã chấm dứt trong lúc queue còn nhiều event. Worker không nên cố gửi nốt chỉ vì event từng được tạo hợp lệ. Cần tra trạng thái quyền hiện tại và thực hiện quy tắc hủy, xóa hoặc giữ theo nghĩa vụ áp dụng. Với sự kiện có giá trị pháp lý/phải gửi theo nghĩa vụ độc lập, cần chính sách và căn cứ rõ ràng, không tự áp dụng một hành vi cho tất cả.

## 7. Hai chiều dữ liệu và ranh giới tin cậy

Tổ chức có thể là **bên phát webhook**, **bên nhận webhook**, hoặc cả hai. Mỗi vai trò có trách nhiệm riêng.

### 7.1. Khi tổ chức là bên phát

1. Xác định đối tác hợp lệ, mục đích, quyền và các trường được nhận.
2. Chuẩn hóa schema allowlist và giới hạn payload; không đưa thêm dữ liệu nhạy cảm “để tiện debug”.
3. Bảo vệ endpoint đăng ký, DNS/redirect/egress, secret ký, TLS và giới hạn tần suất.
4. Có trạng thái subscription theo tenant và cơ chế dừng gửi ngay khi điều kiện thay đổi.
5. Ghi lịch sử giao nhận ở mức cần thiết mà không ghi nguyên dữ liệu cá nhân vào mọi log.
6. Quản lý dữ liệu còn lại ở queue, dead-letter queue, bản sao lưu và thời hạn xóa.

### 7.2. Khi tổ chức là bên nhận

1. Xác thực chữ ký hoặc danh tính phía gửi và kiểm tra timestamp/replay.
2. Kiểm tra event type/schema, tenant, subscription và quyền truy cập trước khi thực thi nghiệp vụ.
3. Chấp nhận xử lý idempotent; giới hạn kích thước, tần suất, loại dữ liệu và thời gian xử lý.
4. Từ chối trường không được phép, tránh lưu payload lạ và tránh parse không an toàn.
5. Chỉ đưa dữ liệu được phép vào DB, trace và log; hạn chế quyền truy cập, chia sẻ và TTL.
6. Hỗ trợ xóa/sửa dữ liệu theo hợp đồng, mục đích và pháp luật áp dụng.

**Chữ ký hợp lệ không có nghĩa nội dung đáng tin ở mức nghiệp vụ.** Payload có thể chứa một `resource_ref` đã hết hạn, một ID tài nguyên không thuộc tenant của subscription hoặc trạng thái bị đảo thứ tự. Luôn kiểm tra quyền và trạng thái bằng dữ liệu server đáng tin.

## 8. Log, tracing và giám sát không làm lộ payload

Khi webhook bị lỗi, kỹ sư thường muốn lưu raw request/response để debug. Điều này có thể sao chép email, địa chỉ, token hoặc tình trạng nhạy cảm sang logging, APM, alert và chat của đội vận hành.

**Một log delivery tối thiểu có thể như sau:**

~~~json
{
  "timestamp": "2026-11-30T03:00:01Z",
  "event_name": "webhook.delivery",
  "subscription_ref": "sub_7f4a",
  "delivery_id": "dlv_c9d4",
  "event_type": "order.status_changed",
  "attempt": 2,
  "http_status": 503,
  "latency_ms": 450,
  "outcome": "retry_scheduled"
}
~~~

Log này phục vụ giám sát mà không cần tên, số điện thoại, raw body, query string hoặc header chứa secret. Tuy vậy, `subscription_ref` và `delivery_id` vẫn có thể cho phép tra ngược đến một đơn hàng nên cũng cần phân quyền, retention và giám sát truy cập.

Không ghi nguyên payload, Authorization header, ký tự chữ ký, secret, URL chứa query nhạy cảm hoặc object error có raw body. Với tracing, dùng route template và mã sự kiện thay cho định danh cá nhân trong span attributes/baggage. Alert chỉ nên chứa mã tham chiếu sự cố và link đến dashboard có kiểm soát truy cập.

Các chỉ số vận hành hữu ích: số webhook theo loại event, tỷ lệ delivery thành công, độ trễ, lần retry, backlog, dead-letter count, lỗi signature, replay bị chặn, thay đổi bất thường về kích thước payload và số lần export log. Các cảnh báo phải tránh lộ thông tin người dùng mà chúng đang cố bảo vệ.

## 9. Lưu giữ, quyền chủ thể dữ liệu và đánh giá tác động

Một webhook chứa dữ liệu cá nhân có thể được giữ ở hệ thống nguồn, outbox, queue, service trung gian, endpoint nhận, DB của đối tác, backup và log. Khi nhận yêu cầu truy cập, sửa, xóa hoặc hạn chế xử lý, cần **biết bên nào đang nắm giữ bản sao nào**.

| Giai đoạn vòng đời | Câu hỏi | Hướng xử lý |
| --- | --- | --- |
| **Xác định mục đích** | Có cần gửi event và trường này không? | Định nghĩa hợp đồng sự kiện, mục đích, cơ sở xử lý và trường tối thiểu |
| **Thông báo minh bạch** | Người dùng có biết nhóm bên nhận và mục đích chia sẻ không? | Cung cấp thông tin phù hợp về bên nhận, mục đích, quyền và kênh liên hệ |
| **Truyền và xử lý** | Ai có quyền xem bản rõ? | TLS, xác thực, phân quyền subscription/tenant, chỉ cấp dữ liệu cần thiết |
| **Chia sẻ với bên thứ ba** | Ai quyết định mục đích, ai là bên xử lý? Có đối tác phụ không? | Xác định vai trò pháp lý, hợp đồng xử lý/chia sẻ, giới hạn mục đích và chuyển tiếp |
| **Lưu giữ** | Queue, dead-letter và bên nhận giữ đến khi nào? | TTL theo mục đích và nghĩa vụ, kiểm soát backup, log, export và bản sao |
| **Sửa dữ liệu** | Nếu địa chỉ/điện thoại sai thì cập nhật bên nhận thế nào? | Event cập nhật hoặc API đồng bộ theo quyền, kiểm tra version/thứ tự |
| **Xóa/rút quyền** | Có dừng các event chờ gửi và xóa bản đã nhận được không? | Dừng subscription theo phạm vi, hủy queue khi áp dụng, phối hợp bên nhận và theo dõi xác nhận |
| **Đánh giá tác động** | Nếu payload bị gửi nhầm, mức ảnh hưởng là gì? | Lập sơ đồ luồng dữ liệu, phân tích rủi ro, ghi nhận kiểm soát và rủi ro còn lại |

**Webhook đã gửi không thể được “thu hồi khỏi mạng” bằng cách xóa event ở nguồn.** Quy trình cần phối hợp với bên nhận để xử lý dữ liệu đã lưu, các bản export và bản sao theo thỏa thuận và nghĩa vụ pháp lý. Dữ liệu đã lưu phải được xử lý theo phạm vi quyền của chủ thể, yêu cầu bảo toàn chứng cứ hoặc nghĩa vụ lưu giữ nếu áp dụng; không hứa hẹn xóa ngay lập tức mọi bản sao trong mọi tình huống.

Mã hóa khi lưu, mã hóa khi truyền và bút danh hóa có giá trị bảo vệ nhưng **không tự làm mất tính chất dữ liệu cá nhân** nếu vẫn có khả năng liên kết, giải mã hoặc xác định chủ thể.

## 10. Tình huống thực tế: webhook giao hàng của nền tảng thương mại

Một nền tảng có dịch vụ `OrderService` và đối tác `DeliveryPartner`. Khi đơn hàng được xác nhận, nhóm kỹ thuật đề xuất gửi nguyên JSON order (bao gồm email, số điện thoại, địa chỉ, ghi chú nội bộ, lịch sử sản phẩm) đến URL callback mà đối tác tự cung cấp. Payload được lưu trong retry queue 30 ngày; khi có lỗi, logger in toàn bộ request.

### 10.1. Nhận diện các vấn đề

- Đối tác giao hàng thường cần **một tập trường có giới hạn** để nhận hàng và giao hàng, không mặc nhiên cần toàn bộ lịch sử mua sắm hay ghi chú nội bộ.
- URL đăng ký tự do có thể bị chiếm hoặc trỏ vào đích không hợp lệ, dẫn đến gửi PII nhầm và SSRF.
- Không có mô hình quyền theo tenant, loại event, trường và trạng thái subscription.
- Retry queue giữ nhiều bản sao PII quá lâu; log lỗi tiếp tục nhân bản dữ liệu.
- Chưa có cơ chế xác thực thông điệp, chống replay, idempotency và cập nhật/xóa dữ liệu khi đơn bị hủy hay khách sửa địa chỉ.

### 10.2. Thiết kế cải tiến

1. Xác định mục đích duy nhất cho subscription `shipment.created` và những trường giao hàng cần thiết; ghi lại thông báo/điều kiện chia sẻ phù hợp.
2. Nếu khả thi, gửi **thin event** gồm `event_id`, `shipment_ref` và trạng thái; đối tác lấy thông tin vận chuyển qua API có xác thực, chỉ trong khoảng thời gian cần thiết.
3. Nếu tích hợp bắt buộc gửi thông tin người nhận trong payload, dùng schema riêng chỉ gồm các trường được duyệt, ví dụ tên người nhận, số điện thoại giao hàng và địa chỉ giao hàng; không gửi email, ngày sinh, ghi chú cá nhân hoặc mặt hàng không cần thiết.
4. Xác minh chủ sở hữu endpoint, chặn địa chỉ nội bộ/redirect không hợp lệ, dùng HTTPS và signature theo khóa riêng của đối tác.
5. Thực hiện outbox, retry có backoff, idempotency và kiểm tra subscription còn hiệu lực trước mỗi lần gửi; giảm dữ liệu trong queue và đặt TTL có lý do.
6. Thay log raw body bằng `delivery_id`, `subscription_ref`, loại lỗi, mã HTTP và thời gian; bảo vệ log và dashboard.
7. Khi khách cập nhật địa chỉ, gửi bản sửa đúng version hoặc cho đối tác truy vấn trạng thái mới; khi hết mục đích, hỗ trợ xóa và xác nhận xử lý phía nhận.

**Kết quả cần đạt:** đối tác vẫn thực hiện được giao hàng, nhóm vận hành vẫn điều tra được lỗi delivery, trong khi quyền chia sẻ và số bản sao dữ liệu cá nhân được giới hạn có chủ đích.

## 11. Kiểm thử bảo mật và quyền riêng tư

### 11.1. Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Bên nhận thiếu chữ ký hoặc chữ ký sai | Từ chối request trước khi xử lý; không log raw payload |
| Timestamp ngoài cửa sổ hoặc request phát lại | Từ chối hoặc không xử lý lặp theo idempotency; có thống kê lỗi không lộ dữ liệu |
| Hai request hợp lệ cùng `event_id` đến đồng thời | Chỉ một lần thay đổi trạng thái nghiệp vụ; xử lý nguyên tử |
| Event thuộc tenant A được gửi cho subscription tenant B | Chặn trước khi gửi hoặc từ chối khi nhận, không tiết lộ dữ liệu chéo tenant |
| Payload chứa trường lạ như `email` hoặc `internalNotes` | Schema allowlist loại bỏ trước khi gửi; bên nhận xử lý theo quy tắc kiểm tra |
| Callback URL trỏ `127.0.0.1`, IP private, metadata endpoint hoặc DNS rebinding | Bị từ chối theo chính sách URL/egress; không truy cập mạng nội bộ |
| Endpoint HTTP redirect sang miền khác | Không tự động gửi payload đến đích mới chưa được kiểm tra/phê duyệt |
| Subscription bị thu hồi khi queue chưa gửi xong | Không phát webhook mới trái với quyền hiện hành; xử lý event tồn theo chính sách |
| Endpoint lỗi liên tục | Retry có giới hạn; dead-letter có TTL, mã hóa và quyền tối thiểu; không spam alert có PII |
| Callback có URL/query token, header bí mật hoặc raw body | Không bị ghi vào log/tracing/monitoring hay exception |
| Sửa địa chỉ, hủy đơn hoặc yêu cầu xóa | Bên nhận được cập nhật/xử lý theo quy trình, version và nghĩa vụ áp dụng |
| Mất quyền sở hữu domain/đổi endpoint đối tác | Subscription dừng hoặc được xác minh lại trước khi gửi tiếp |

### 11.2. Dữ liệu kiểm thử và bằng chứng

Sử dụng dữ liệu giả dạng canary như `privacy-webhook-canary@example.test`, `CANARY_PHONE_001` và `INTERNAL_NOTE_SHOULD_NOT_LEAVE`. Gửi qua cả đường thành công và đường lỗi, rồi kiểm tra **request thực tế, outbox, queue, dead-letter, log, APM, dashboard, alert và dữ liệu phía nhận**. Không dùng PII thật, token thật hoặc khóa ký thật trong test công khai.

Cần kiểm thử riêng việc thay đổi schema, thêm event, thay nhà cung cấp, đổi callback URL, thay khóa, khôi phục backup và xử lý nhiều tenant. Lưu bằng chứng về các trường được gửi và thời hạn lưu để việc đánh giá tác động quyền riêng tư có thể kiểm tra lại.

## 12. Những hiểu lầm thường gặp

| Nhận định sai | Vì sao nguy hiểm | Cách nhìn đúng |
| --- | --- | --- |
| “Dùng HTTPS nghĩa là webhook đã an toàn” | Vẫn có thể gửi nhầm, bị lộ ở phía nhận hoặc thiếu quyền | Kết hợp TLS với xác thực nguồn, phân quyền, hạn chế payload và kiểm soát bên nhận |
| “Có chữ ký HMAC tức payload đã được mã hóa” | HMAC chỉ chứng minh toàn vẹn/nguồn theo khóa chia sẻ | Bảo vệ bí mật bằng TLS, mã hóa nơi lưu và giới hạn quyền |
| “Callback URL do khách hàng nhập thì gửi được mọi nơi” | Có thể là điểm SSRF hoặc địa chỉ bị chiếm | Xác minh endpoint, kiểm soát DNS/redirect/egress và quyền subscription |
| “UUID hoặc mã hash không còn là dữ liệu cá nhân” | Có thể liên kết với hồ sơ cá nhân hoặc lịch sử hành vi | Phân loại theo khả năng nhận diện và dữ liệu đối chiếu |
| “Retry chỉ là thao tác kỹ thuật, không ảnh hưởng privacy” | Mỗi lần gửi tăng khả năng phát tán; queue/log giữ bản sao | Xác thực lại quyền, TTL, retry có giới hạn, idempotency |
| “Chỉ cần xóa event ở phía gửi” | Bên nhận, export, cache, backup có thể còn dữ liệu | Quản trị vòng đời và phối hợp xóa/sửa với các bên |
| “Chữ ký hợp lệ thì dữ liệu được phép xử lý” | Chữ ký không thay thế quyền theo tenant/resource và mục đích | Kiểm tra authorization, schema và trạng thái nghiệp vụ |

## 13. Checklist triển khai và nghiệm thu

- [ ] Mỗi webhook/callback có mục đích xác định, bên nhận đã xác minh và danh sách trường được phê duyệt.
- [ ] Xác định cơ sở xử lý, thông báo, vai trò pháp lý các bên, nghĩa vụ chia sẻ và đánh giá tác động khi áp dụng.
- [ ] Dùng schema allowlist, version và mã tham chiếu theo phạm vi; không gửi object nội bộ hoặc payload nhạy cảm không cần thiết.
- [ ] Phân biệt webhook server-to-server với browser redirect/callback; không tin URL người dùng như bằng chứng nghiệp vụ.
- [ ] Endpoint HTTPS được xác minh, chống SSRF/DNS rebinding/redirect sai và giới hạn egress.
- [ ] Webhook có cơ chế xác thực thông điệp và bảo vệ chống replay; khóa được tách theo subscription, lưu và luân chuyển an toàn.
- [ ] Bên nhận kiểm tra tenant, resource, event type và authorization sau khi xác minh chữ ký.
- [ ] Retry, idempotency nguyên tử, thứ tự/version và dead-letter queue được thiết kế, thử nghiệm, giám sát.
- [ ] Queue, log, trace, alert, dashboard và backup không giữ bản rõ vượt mục đích/thời hạn cần thiết.
- [ ] Dừng gửi khi subscription/ quyền bị thu hồi; có quy trình sửa/xóa dữ liệu ở hai phía và xử lý bản đã chia sẻ.
- [ ] Có kiểm thử thực tế cho signature, replay, SSRF, tenant isolation, canary data và quyền truy cập.
- [ ] Hợp đồng/biện pháp với đối tác quy định mục đích, bảo mật, lưu giữ, bên phụ, phản ứng sự cố và việc thực hiện quyền của chủ thể dữ liệu.

## 14. Ghi nhớ

**Webhook và callback là ranh giới chia sẻ dữ liệu giữa các hệ thống.** Một HTTP POST nhỏ vẫn có thể mang định danh, tiết lộ hành vi và tạo nhiều bản sao trong queue, log, retry hoặc nền tảng đối tác. Đảm bảo an toàn không dừng lại ở HTTPS và signature; cần chọn đúng bên nhận, đúng tenant, đúng mục đích và đúng trường dữ liệu.

Hãy thiết kế từ **Privacy by Design**: thu thập tối thiểu, thông báo minh bạch, kiểm soát chia sẻ, bảo vệ khóa và endpoint, xác minh từng lần nhận/gửi, giới hạn lưu giữ, thực thi quyền sửa/xóa và đánh giá rủi ro còn lại. Đó là cách webhook và microservices hỗ trợ nghiệp vụ mà vẫn tôn trọng quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân.
