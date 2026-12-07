# Loại trừ thao tác xóa, thanh toán, gửi thư và tác vụ gây tác động bên ngoài

## 1. Mục tiêu và bối cảnh

Trong DevSecOps, **SAST** phân tích mã nguồn và **DAST** gửi yêu cầu đến ứng dụng đang chạy để quan sát hành vi bảo mật. DAST đặc biệt cần một **môi trường kiểm thử an toàn**: chỉ một thao tác tự động không được kiểm soát cũng có thể xóa dữ liệu, tạo giao dịch, phát email/SMS, kích hoạt webhook hoặc khởi động quy trình nền.

Bài học thuộc chương **Môi trường an toàn** của module **DEVSECOPS_SAST_DAST**, tập trung vào việc *loại trừ thao tác gây tác động* trước khi chạy công cụ như **OWASP ZAP**, đồng thời sử dụng **Semgrep** và **CodeQL** để xác định các đường thực thi nhạy cảm trong mã. Sau bài, người học có thể:

1. Phân loại hành động có nguy cơ làm thay đổi dữ liệu, phát sinh chi phí hoặc gửi thông tin ra ngoài.
2. Thiết kế phạm vi quét theo nguyên tắc **cho phép tường minh** và kiểm soát tác động ở nhiều lớp.
3. Sử dụng dữ liệu giả, tài khoản thử, sandbox nhà cung cấp, mock/fake service và giới hạn mạng để cô lập thanh toán, email, webhook và các tác vụ nền.
4. Nhận biết vì sao chỉ loại trừ URL trong scanner hoặc chỉ dùng chế độ passive **không đủ** để bảo đảm không có tác dụng phụ.
5. Xác minh bằng log và phép thử rằng hoạt động kiểm tra không chạm hệ thống thật; đưa bước kiểm tra an toàn vào CI/CD.

**Nguyên tắc trọng tâm:** công cụ chỉ được tạo lưu lượng trong phạm vi đã cho phép; ứng dụng và hạ tầng kiểm thử vẫn phải **ngăn tác động nguy hiểm ngay cả khi scanner gửi nhầm request**. Một kết quả quét không có cảnh báo không chứng minh việc cô lập tác động đã thành công.

## 2. Thao tác gây tác động bên ngoài là gì?

Một hành động có tác động (*side effect*) có thể thay đổi trạng thái hệ thống, tác động tài sản, gây chi phí hoặc gửi dữ liệu đến bên thứ ba. Tác động có thể xảy ra **ngay khi request được xử lý** hoặc **trễ qua job/queue**.

| Nhóm tác động | Ví dụ hành động | Hậu quả nếu quét nhầm | Cơ chế bảo vệ cần có |
| --- | --- | --- | --- |
| **Xóa / sửa dữ liệu** | Xóa user, hủy đơn, thay trạng thái, xóa object storage | Mất dữ liệu, sai lịch sử nghiệp vụ, khó khôi phục | Dữ liệu giả, bản snapshot, quyền giới hạn, chặn route/operation nguy hiểm |
| **Thanh toán** | Tạo charge, capture, refund, payout, mở subscription trả phí | Trừ tiền, hoàn tiền sai, phát sinh phí, thay đổi sổ kế toán | Bộ khóa test, sandbox PSP, fake gateway, chặn truy cập production |
| **Email** | Gửi email chào mừng, hóa đơn, khôi phục mật khẩu, thông báo | Gửi thư thật cho khách hàng, tiết lộ dữ liệu thử, ảnh hưởng uy tín | Mail sink cục bộ, domain người nhận thử, chặn SMTP/API gửi thật |
| **Tin nhắn / push** | SMS OTP, thông báo ứng dụng, cuộc gọi tự động | Tốn phí, làm phiền người dùng thật, phát OTP ngoài ý muốn | Nhà cung cấp sandbox/fake, số nhận giả, chặn egress |
| **Webhook / callback** | Gửi thông báo đơn hàng, đồng bộ CRM/ERP, mở ticket | Kích hoạt hệ thống khác, gây tác động dây chuyền | Endpoint mock, queue cô lập, allowlist đích, không dùng token thật |
| **Tác vụ nền** | Worker xử lý hàng đợi, job lịch, retry, batch | Tác động xuất hiện sau khi scanner đã kết thúc | Queue riêng, disable scheduler không cần thiết, fake các dependency cuối |
| **Hạ tầng** | Xóa bucket, tạo tài nguyên cloud, triển khai cấu hình | Mất tài nguyên, phát sinh chi phí, gián đoạn dịch vụ | Tài khoản cloud lab, quyền tối thiểu, quota và chính sách chặn |

Không nên xác định mức nguy hiểm chỉ bằng **HTTP method**:

- **DELETE** thường biểu thị ý định xóa và cần loại khỏi quét không phá hủy, nhưng **POST /orders/123/cancel** hay GraphQL **mutation cancelOrder** cũng có thể làm mất trạng thái nghiệp vụ.
- **GET** được định nghĩa là phương thức an toàn theo ngữ nghĩa HTTP, nhưng hệ thống cũ có thể triển khai sai, ví dụ **GET /unsubscribe?token=...** làm thay đổi trạng thái. Spider tự động truy cập URL đó vẫn có thể tạo tác động.
- **PUT/PATCH** có thể cập nhật dữ liệu. Tính *idempotent* của một phương thức không có nghĩa là nó vô hại: cùng một thao tác xóa hay cập nhật có thể gây tác động nghiêm trọng ngay ở lần đầu.
- Một request có thể chỉ **ghi vào hàng đợi** hoặc trả **202 Accepted**; tác động thực tế xảy ra sau đó ở worker.

Vì vậy, danh mục kiểm thử phải phân loại **hành vi nghiệp vụ và hệ quả thực tế**, không chỉ loại trừ chuỗi URL hoặc verb.

## 3. Từ luồng request đến toàn bộ chuỗi tác động

Xét một endpoint trong môi trường giả định:

~~~http
POST /api/orders/o101/confirm HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <lab-token>

{"sendReceipt":true}
~~~

Hệ thống có thể chạy chuỗi:

~~~mermaid
flowchart TD
    A["DAST request: confirm order"] --> B["Order API"]
    B --> C[("Đổi trạng thái đơn hàng")]
    B --> D["Payment service"]
    B --> E["Queue: send receipt"]
    D --> F["Cổng thanh toán"]
    E --> G["Email worker"]
    G --> H["Nhà cung cấp email"]
    B --> I["Webhook dispatcher"]
    I --> J["CRM / đối tác"]
~~~

Nếu chỉ chặn **DELETE** mà scanner vẫn gọi **confirm**, hệ thống có thể tạo giao dịch, gửi email và webhook. Nếu chỉ thay Payment API bằng test API nhưng để email worker dùng cấu hình thật, dữ liệu thử vẫn có thể lọt tới khách hàng. Nếu chỉ chặn network của **scanner**, các service backend vẫn có thể kết nối ra ngoài.

Thiết kế an toàn cần trả lời ở **mọi chặng**:

1. Scanner có được phép gọi operation này không?
2. Ứng dụng có quyền thực hiện thao tác với dữ liệu thật không?
3. Tác vụ phụ thuộc (payment, mail, queue, webhook, cloud) đang dùng endpoint/credential nào?
4. Nếu request qua được lớp đầu tiên, lớp sau có **chặn hoặc mô phỏng** tác động không?
5. Có bằng chứng độc lập để phát hiện request hoặc egress trái phạm vi không?

## 4. Lập danh mục và phân loại trước khi quét

### 4.1. Inventory theo thao tác nghiệp vụ

Hãy lập bảng từ tài liệu API, mã nguồn và hiểu biết của người sở hữu dịch vụ:

| Operation / điểm vào | Hành vi thực tế | Mức tác động | Chính sách quét |
| --- | --- | --- | --- |
| GET /health | Đọc trạng thái sức khỏe | Thấp nếu thực sự chỉ đọc | **Cho phép** |
| GET /api/products | Đọc danh mục giả | Thấp nếu không kích hoạt thay đổi | **Cho phép** khi đã xác minh |
| GET /api/invoices/send?id=… | Tên GET nhưng gửi hóa đơn | Cao | **Loại trừ** |
| DELETE /api/users/:id | Xóa người dùng | Cao | **Loại trừ** |
| POST /api/orders | Tạo đơn hàng | Có thay đổi trạng thái | **Loại trừ** khỏi scan chỉ đọc; test riêng với dữ liệu giả |
| POST /api/payments/capture | Thu tiền | Rất cao | **Chỉ dùng sandbox/fake trong kịch bản riêng** |
| POST /api/mail/send | Gửi email | Cao | **Chỉ dùng mail sink/fake trong kịch bản riêng** |
| POST /api/webhooks/replay | Gửi lại sự kiện đến bên ngoài | Cao | **Loại trừ** trừ khi đích là mock được cô lập |
| GraphQL mutation deleteAccount | Xóa tài khoản qua cùng URL /graphql | Cao | **Chặn theo operation**, không chỉ theo URL |
| WebSocket message purchase.confirm | Giao dịch qua kết nối hai chiều | Cao | **Chặn theo loại message và quyền phiên** |
| gRPC PaymentService/Capture | RPC thu tiền | Rất cao | **Chặn ở method/interceptor và fake gateway** |

Mỗi operation nên có thêm **owner**, điều kiện cần để kích hoạt, vai trò có quyền, dữ liệu đọc/ghi, service phụ thuộc, quyết định **allow / block / sandbox only**, lý do và người phê duyệt. Những operation chưa xác định được hệ quả nên mặc định **không đưa vào scan tự động** cho đến khi làm rõ.

### 4.2. Bốn vùng thực thi khác nhau

Phân chia môi trường để không vô tình lấy cấu hình của production:

| Vùng | Dữ liệu/credential | Hoạt động phù hợp |
| --- | --- | --- |
| **Local lab** | Dữ liệu giả, service giả, secret test | Thử quy tắc, demo tác động, kiểm tra payload theo phạm vi lab |
| **CI test container** | Service ngắn hạn, fixture riêng, fake dependency | Test tự động lặp lại, xác minh không có outbound effects |
| **Staging cô lập** | Dữ liệu giả, tài khoản thử, sandbox nhà cung cấp, mạng giới hạn | DAST, tích hợp các service và test luồng nghiệp vụ |
| **Production** | Dữ liệu và dịch vụ thật | Chỉ kiểm tra theo quy trình cho phép riêng; không áp dụng mặc định các quét phá hủy hoặc kích hoạt giao dịch |

Một URL có chữ **staging** không bảo đảm an toàn nếu vẫn kết nối database, tài khoản gửi thư hoặc cổng thanh toán của production. Cần kiểm tra **topology và dependency runtime**, không dựa vào tên miền.

## 5. Thiết kế phòng vệ nhiều lớp

~~~mermaid
flowchart TD
    A["Test runner / ZAP"] --> B{"Allowlist scope và phương thức?"}
    B -->|Không| X["Chặn + ghi log"]
    B -->|Có| C["Gateway staging / test proxy"]
    C --> D{"Route + operation được phép?"}
    D -->|Không| X
    D -->|Có| E["Ứng dụng + dữ liệu giả"]
    E --> F{"Dependency / egress được cấp phép?"}
    F -->|Không| X
    F -->|Có| G["Payment sandbox / mail sink / mock webhook"]
    G --> H["Audit log + assertion không có tác động thật"]
~~~

### Lớp 1 — Giới hạn scanner và tài khoản kiểm thử

- Chỉ định chính xác **host, port, path, method, operation** được phép; không dùng wildcard bao trùm những endpoint chưa được kiểm tra.
- Tài khoản dùng cho scanner nên có **quyền đọc hoặc quyền tối thiểu** theo ca được cho phép; dùng user/test tenant riêng, không dùng tài khoản quản trị hoặc token production.
- Vô hiệu chức năng tạo dữ liệu, gửi thư, thu tiền trong các kịch bản thu thập thụ động/đọc; những phép thử có thay đổi trạng thái phải nằm trong kịch bản riêng và có fixture.
- Cấu hình **giới hạn tốc độ, số luồng, thời gian và kích thước dữ liệu**; có người theo dõi và nút dừng khi có bất thường.

### Lớp 2 — Chặn ở gateway và chính ứng dụng

- Dùng **allowlist** có quy tắc rõ ràng: chỉ những endpoint đã phân loại mới được scanner đi qua.
- Đối với **GraphQL**, chặn theo **operation type, field hoặc chính sách resolver**. Cả query và mutation thường đến cùng URL **/graphql**, nên chặn path thôi là thiếu.
- Đối với **WebSocket**, kiểm tra từng message type và trạng thái kết nối; không chỉ dựa vào việc handshake có được phép.
- Đối với **gRPC**, giới hạn service/method và stream trong interceptor hoặc tầng dịch vụ; HTTP path không diễn tả đầy đủ payload.
- Chặn tại **service boundary** đối với các hành động gây tác động, bởi một lệnh nghiệp vụ có thể đi vào từ nhiều giao diện khác nhau.

Lớp này cần thiết kế **fail closed**: khi chưa nhận diện được operation hoặc thiếu cấu hình, từ chối thay vì cho đi qua. Cũng cần lưu ý nguy cơ đường dẫn đã encode, route alias, query parameter trùng và các tầng proxy giải mã khác nhau. Một regex chặn URL đơn lẻ thường không đủ.

### Lớp 3 — Dữ liệu giả và quyền truy cập dữ liệu

- Tạo database/tenant riêng, chỉ dùng dữ liệu tổng hợp hoặc đã được kiểm soát để không lộ thông tin cá nhân.
- Cấp credential riêng với quyền tối thiểu; tài khoản đọc không nên có quyền xóa, sửa bảng nghiệp vụ hoặc thao tác hạ tầng.
- Chuẩn bị snapshot/fixture có thể reset trước và sau kịch bản được phép làm thay đổi trạng thái.
- Không trỏ staging vào **production database** hoặc production object storage, kể cả cho mục đích “chỉ đọc”, nếu có nguy cơ đi qua trigger, audit hook hay thao tác gián tiếp.
- Giới hạn quota, dung lượng lưu trữ, thời gian sống của dữ liệu và số lượng job có thể tạo.

### Lớp 4 — Thay dependency bằng sandbox hoặc fake

- Thanh toán phải dùng **test mode/sandbox của nhà cung cấp** với **test key** và tài khoản thử; hoặc một fake gateway trong lab. Tên biến chứa chữ TEST không chứng minh key thuộc sandbox, cần kiểm tra endpoint và account.
- Email được chuyển vào **mail sink** nội bộ hoặc fake provider để xem nội dung mà không gửi Internet.
- SMS/push/call dùng mock hoặc tài khoản sandbox có người nhận thử phù hợp; không dùng số điện thoại/email thật.
- Webhook trỏ vào receiver giả trong mạng lab; không lấy URL webhook production.
- Worker và scheduler dùng queue/namespace riêng; có thể tắt những worker không cần cho mục tiêu quét.
- Các tích hợp CRM, ERP, cloud storage, ticketing và analytics cũng cần kiểm kê; chúng có thể tạo tác động dù không nằm trong route có tên “payment” hay “email”.

### Lớp 5 — Giới hạn kết nối ra ngoài (*egress*)

Ngăn môi trường kiểm thử tự gọi các dịch vụ bên ngoài ngoài danh sách được phép. Có thể sử dụng network policy, firewall, egress proxy hoặc quy tắc mạng tương đương theo nền tảng đang dùng. Nguyên tắc: **deny by default**, sau đó chỉ cho các sandbox/mock bắt buộc.

Phải áp dụng giới hạn này cho **ứng dụng, worker, job và test runner** theo khả năng của nền tảng. Chặn mỗi tiến trình ZAP là không đủ vì backend vẫn có thể gửi email hoặc gọi cổng thanh toán.

Ngoài ra, chỉ kiểm tra **tên DNS** mà không kiểm tra đường đi mạng thực tế có thể thiếu chặt chẽ do alias, chuyển hướng hoặc thay đổi phân giải tên. Quy tắc egress cần được kiểm thử bằng một lệnh gọi ra ngoài có chủ ý tới **đích thử không được cấp phép** và xác nhận bị chặn, không dùng endpoint thật để thử nghiệm.

## 6. Ví dụ dựng môi trường mô phỏng tác động

Một hệ thống đơn hàng có thể trừu tượng hóa các dịch vụ bên ngoài thành interface:

~~~javascript
// Ví dụ giản lược: các adapter chỉ ghi nhận hành động trong môi trường test.
function createTestDependencies() {
  const events = [];

  return {
    events,
    payment: {
      async capture({ orderId, amountCents }) {
        events.push({ kind: "payment.capture", orderId, amountCents });
        return { id: "test-charge-001", status: "simulated" };
      }
    },
    mail: {
      async send({ recipientId, template }) {
        events.push({ kind: "mail.send", recipientId, template });
        return { status: "captured" };
      }
    },
    webhook: {
      async publish({ eventName, objectId }) {
        events.push({ kind: "webhook.publish", eventName, objectId });
        return { status: "captured" };
      }
    }
  };
}
~~~

Mọi lời gọi trong ví dụ **chỉ ghi vào mảng events**, không thực hiện thanh toán hay gửi email/webhook. Adapter giả giúp test nghiệp vụ có thể quan sát intent và kiểm tra rằng thao tác đáng lẽ bị chặn không được gọi.

~~~javascript
const assert = require("node:assert/strict");

async function verifyReadOnlyScenario(runScenario) {
  const deps = createTestDependencies();

  await runScenario(deps);

  assert.deepEqual(
    deps.events,
    [],
    "Kịch bản chỉ đọc đã kích hoạt tác động bên ngoài"
  );
}
~~~

Đây là ví dụ về **assertion trong test harness**. Để kiểm tra thật, cần nối cùng object **deps** vào application under test hoặc fake service đang được triển khai và chắc chắn không có đường gọi khác vượt qua adapter. Một phép thử mock pass **không chứng minh** mọi service production đã bị cô lập; cần kết hợp log egress, cấu hình runtime và quyền truy cập.

Khi cần kiểm tra riêng luồng thanh toán, có thể cho phép fake **capture** ghi một sự kiện mô phỏng rồi assert đúng nội dung. Khi chạy DAST **chỉ đọc**, số lượng sự kiện thanh toán, thư và webhook dự kiến phải bằng **0**. Hai chính sách này phải tách bạch để tránh biến một scanner crawl thành công cụ tạo giao dịch.

## 7. Cấu hình OWASP ZAP cho phạm vi không phá hủy

### 7.1. Phân biệt các chế độ

| Hoạt động | Thường làm gì? | Lưu ý an toàn |
| --- | --- | --- |
| Proxy / HTTP history | Quan sát lưu lượng đi qua proxy | Nếu client thật đã bấm nút xóa, việc chỉ “quan sát” không hoàn tác được tác động. |
| Passive scan | Phân tích request/response đã thu thập | Passive scanner không tự chèn payload tấn công; nhưng request được thu thập có thể đã tạo tác động. |
| Traditional spider / crawl | Tự truy cập link để khám phá đường dẫn | Gửi thêm request, kể cả GET có tác động do ứng dụng thiết kế sai. |
| AJAX spider | Dùng trình duyệt tự động khám phá hành vi web | Có thể kích hoạt click, script, form và luồng tương tác; cần kiểm soát nghiêm. |
| Active scan | Gửi payload/biến thể request để tìm lỗi | Có thể ghi dữ liệu, tăng tải, kích hoạt logic nghiệp vụ; cần môi trường và phạm vi cho phép riêng. |

**ZAP Baseline Scan** thường kết hợp crawl và passive scan, nên **không tương đương “không có request gây tác động”**. Một URL gửi email bằng GET vẫn có thể bị crawler chạm đến. Đừng coi việc chọn passive/baseline là thay thế kiểm kê và cô lập hệ thống.

### 7.2. Quy tắc đưa vào và loại ra

Trước khi chạy, tạo context chỉ chứa host/path đã được xác minh là an toàn và loại khỏi khám phá những đường dẫn rủi ro. Ví dụ danh mục quy tắc về mặt khái niệm:

| Quy tắc | Ví dụ | Lý do |
| --- | --- | --- |
| Include | GET /health | Endpoint đã xác nhận không thay đổi trạng thái |
| Include | GET /api/catalog | Đọc dữ liệu giả ở staging |
| Exclude | /api/users/*/delete | Xóa người dùng |
| Exclude | /api/payments/* | Thu tiền/hoàn tiền |
| Exclude | /api/mail/* | Gửi thư |
| Exclude | /api/webhook/* | Phát sự kiện |
| Exclude | /logout, /unsubscribe | Có thể thay đổi trạng thái hoặc làm hỏng phiên |
| Exclude pending review | Route chưa phân loại | Không có bằng chứng chứng minh vô hại |

Trong ZAP, cần kiểm tra kỹ **Context Include/Exclude**, phạm vi spider, cấu hình active scan nếu được dùng, và loại trừ URL/regex đúng theo phiên bản công cụ. Một số cơ chế chỉ lọc URL, **không kiểm soát HTTP method hoặc body**; thao tác **POST /graphql** có thể là query đọc hoặc mutation xóa tùy payload. Phải bổ sung giới hạn ở gateway, application handler hoặc client/harness.

Một test có thể được cấu hình để **cấm mutation và POST phá hủy** mà vẫn dùng POST gửi truy vấn GraphQL đọc, nhưng quyết định này phải dựa trên phân tích operation chứ không được suy từ method đơn lẻ.

### 7.3. Thử lần đầu trên lab

Với ứng dụng lab đã được cô lập, không có kết nối dịch vụ thật, có thể thử ZAP baseline theo ví dụ Docker Desktop:

~~~bash
docker run --rm ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://host.docker.internal:3000 -m 1
~~~

**host.docker.internal** là địa chỉ kết nối host thường dùng trong Docker Desktop; với Linux runner hoặc cấu hình mạng khác cần dùng hostname/network phù hợp. Ví dụ giả định dịch vụ lab có thể được container truy cập và đã có chính sách allowlist tại ứng dụng/gateway. Chỉ cho phép baseline crawl khi đã kiểm chứng các đường dẫn có thể được truy cập không gây tác động; không dùng lệnh minh họa để quét website không thuộc quyền kiểm thử.

Quy trình:

1. Xác nhận target chính xác là **lab/staging**, không phải production hoặc tên miền trỏ nhầm.
2. Kiểm tra egress chặn đến dịch vụ thật, credential chỉ thuộc tài khoản thử và data fixture đã sẵn sàng.
3. Dùng phạm vi allowlist nhỏ đã xác minh, cấu hình crawl giới hạn tốc độ và kiểm tra những URL có khả năng được khám phá.
4. Chạy một lượt quan sát; ghi nhật ký request thực tế, số lượng request và mã phản hồi.
5. So sánh log tác động của payment/mail/webhook/queue với mức mong đợi; nếu có request trái phạm vi, dừng và xử lý nguyên nhân trước khi mở rộng.
6. Chỉ sau khi kịch bản không gây tác động được chứng minh mới cân nhắc active scan riêng, có quyền cho phép và dữ liệu có thể khôi phục.

Với dữ liệu có đăng nhập, cần test account riêng và cấu hình auth/session; nếu không, scanner có thể chỉ nhìn thấy trang login. Không bật tính năng tự động tương tác nghiệp vụ dựa trên giả định “đã đăng nhập nên an toàn”.

## 8. Đừng quên GraphQL, WebSocket và gRPC

Nhiều thao tác gây tác động không mang tên đường dẫn dễ nhận biết:

| Giao diện | Ví dụ nguy hiểm | Vấn đề nếu chỉ loại URL | Cách hạn chế |
| --- | --- | --- | --- |
| REST | DELETE /users/7, POST /payments/capture | Một GET legacy hoặc POST không có tên “delete” vẫn thay đổi trạng thái | Allowlist method + route + nghiệp vụ; quyền đọc |
| GraphQL | mutation refundPayment, deleteCustomer | Query và mutation thường dùng cùng **/graphql** | Chỉ cho phép operation/field đã duyệt; chặn mutation ở resolver/service khi cần |
| WebSocket | {"type":"invoice.send","id":"i7"} | Sau handshake, tác động nằm trong message, không phải URL | Allowlist message type, scope channel, policy theo user/session |
| gRPC | BillingService/Capture, UserService/Delete | RPC dùng message Protobuf và metadata; scanner HTTP thông thường không hiểu | Allowlist service/method, interceptor và fake dependency |

Với **GraphQL**, nếu sử dụng persisted query, batching hoặc alias, chính sách phải hiểu đúng operation được thực thi; chỉ lọc chuỗi “mutation” trong body không đủ chắc chắn. Với **WebSocket**, không để một kết nối đọc sự kiện tự động gửi message cập nhật trạng thái. Với **gRPC**, phân biệt unary và streaming RPC; một stream có thể đưa nhiều message gây tác động qua cùng một kết nối.

Sự an toàn phải được bảo đảm ở **business service**, vì một service xử lý refund có thể được gọi qua REST, GraphQL, WebSocket và gRPC. Đóng một URL không đồng nghĩa loại bỏ mọi đường gọi.

## 9. SAST giúp xác định nơi nào cần cô lập

**Semgrep** và **CodeQL** không thay thế cho cơ chế chặn tác động lúc chạy, nhưng giúp phát hiện các đường đi mã liên quan:

- Handler nào gọi **delete**, **truncate**, **refund**, **capture**, **sendMail**, **publish**, **enqueue** hoặc cloud SDK?
- Có route GET nào vô tình gọi hàm ghi dữ liệu hoặc phát event?
- Input từ path/query/body/GraphQL args/WebSocket message/gRPC request đi đến service nhạy cảm ra sao?
- Service nào tự động thêm job vào queue hoặc chuyển dữ liệu đến API bên ngoài?
- Có cấu hình **fallback từ sandbox sang production** khi thiếu biến môi trường không?

Quy trình đọc finding SAST:

1. Xác định file, rule/query, source và đường gọi tới thao tác nhạy cảm.
2. Xác minh **tác động thực tế** bằng người hiểu nghiệp vụ hoặc integration test có fake dependency.
3. Liên kết thao tác với inventory và chính sách allow/exclude.
4. Nếu tìm thấy đường gọi mới, cập nhật cấu hình chặn, tài khoản và fixture trước khi mở rộng DAST.

Ví dụ mã:

~~~javascript
app.get("/api/orders/:id/receipt", async (req, res) => {
  const order = await orders.findById(req.params.id);
  await mailer.sendReceipt(order.customerEmail, order);
  res.json({ ok: true });
});
~~~

Dù là **GET**, route này gửi thư. Cần xem đây là endpoint có tác động và loại khỏi spider/read-only scan. Về thiết kế API, thao tác gửi lại thư nên được thể hiện bằng một hành động có chủ ý, kiểm tra quyền và bảo vệ chống lặp, còn luồng đọc receipt không nên tự gửi.

SAST có thể được cấu hình để tìm các mẫu như trên; tuy nhiên tên hàm do ứng dụng định nghĩa và có thể đi qua nhiều lớp, nên phải review và thử đúng ngữ cảnh. Một kết quả SAST không có alert **không bảo đảm** đã tìm được mọi đường gây tác động.

## 10. Những lỗi cấu hình dễ tạo tai nạn

### 10.1. Chia sẻ secret hoặc dependency với production

Một backend staging có thể chạy trên máy chủ riêng nhưng vẫn đọc **PAYMENT_API_KEY** của production, trỏ SMTP thật hoặc chung queue với worker đang hoạt động. Một sai sót phổ biến khác là khi sandbox endpoint không được cấu hình thì thư viện tự dùng endpoint mặc định ngoài ý muốn.

**Kiểm soát:** kiểm tra danh tính credential, endpoint và đường mạng lúc khởi động; khi thiếu cấu hình test thì **fail closed**. Quyền của secret phải thuộc sandbox/test account, không chỉ được đặt tên test. Không log raw secret khi ghi bằng chứng.

### 10.2. Chặn request nhưng không chặn job nền

Một POST trước đó có thể đã enqueue hàng nghìn job. Dừng scanner không dừng được các worker đang chạy, đặc biệt với retry hoặc job lịch.

**Kiểm soát:** queue riêng; disable scheduler ngoài phạm vi; kiểm tra queue backlog trước/sau; thiết lập fake cho worker; có cơ chế hủy và drain hàng đợi thử an toàn. Tất cả bằng chứng không tác động cần chờ quan sát đủ vòng xử lý bất đồng bộ đã được định nghĩa.

### 10.3. Tin rằng rollback hoàn tác mọi thứ

Rollback database không thể “thu hồi” một email đã gửi hoặc một webhook đã gọi đối tác. Một giao dịch thanh toán sandbox không giống giao dịch thật; ngược lại, production charge không thể được xem là vô hại chỉ vì nhóm định hoàn tiền sau đó.

**Kiểm soát:** chặn hoặc mô phỏng tác động **trước khi nó rời môi trường**, không trông chờ rollback. Dùng snapshot chỉ cho dữ liệu nội bộ có thể khôi phục.

### 10.4. Chỉ dựa vào HTTP status

Phản hồi **403** hay **500** không bảo đảm không có tác động: ứng dụng có thể gửi message trước rồi mới phát sinh lỗi; phản hồi **202** có thể chỉ báo job đã được tiếp nhận. Ngay cả request timeout cũng có thể đã thực hiện thành công phía backend.

**Kiểm soát:** kiểm tra event log, hàng đợi, fake provider, trạng thái database và egress log để đối chiếu, không chỉ dựa vào mã phản hồi hoặc số finding của ZAP.

### 10.5. Giới hạn ở đúng một công cụ

Một policy ZAP có thể loại trừ **/api/payment/** nhưng integration test, browser automation hoặc scanner khác vẫn gọi endpoint này. Người chạy test thủ công cũng có thể vượt khỏi scope dự kiến.

**Kiểm soát:** chính sách ở gateway/application/service và hạ tầng mạng là chốt chặn chung. Cấu hình trong từng công cụ giúp giảm xác suất gửi sai, nhưng không phải ranh giới bảo vệ cuối cùng.

## 11. Kiểm chứng việc cô lập bằng bằng chứng cụ thể

Mỗi lượt quét cần kiểm tra cả **sự an toàn** và **độ bao phủ dự kiến**.

### 11.1. Checklist trước khi chạy (*preflight*)

| Câu hỏi | Bằng chứng đạt yêu cầu |
| --- | --- |
| Target có đúng là môi trường được cấp quyền? | Hostname, chứng chỉ/cấu hình mạng, deployment ID, người sở hữu |
| Database và object storage có tách khỏi production? | Kết nối tới tài nguyên test/tenant giả, quyền tối thiểu |
| Thanh toán là sandbox hoặc fake? | Account/endpoint được xác minh thuộc test mode, không có key production |
| Email/SMS/webhook đi đến sink thử? | Fake receiver hoạt động, test egress thật bị chặn |
| Worker/queue và scheduler có cô lập? | Namespace riêng, số job tồn đọng đã biết, luồng retry được kiểm soát |
| Scanner có allowlist và exclusion rõ ràng? | Phạm vi được duyệt, method/operation/handler đã phân loại |
| Có ngưỡng dừng và người phụ trách? | Giới hạn request, tải, thời gian; đầu mối giám sát và cách dừng |
| Có thể đo được tác động ngoài ý muốn? | Log từ egress gateway, mock provider, DB/queue và thời gian tương quan |

Nếu một kiểm soát quan trọng chưa xác minh, **không thực hiện lượt quét có khả năng gây tác động**.

### 11.2. Quan sát trong và sau kiểm thử

Ghi nhận tối thiểu:

- **Scan ID**, thời điểm, commit/build, môi trường, công cụ/phiên bản và scope được duyệt.
- Danh sách **request thực tế** hoặc summary đủ chi tiết, nhất là mọi route/operation bị chặn.
- Số lượng **payment capture/refund**, **email gửi thật**, **SMS thật**, **webhook ra ngoài**. Với bài quét chỉ đọc, kỳ vọng mỗi số đếm là **0**.
- Số lượng fake action trong sandbox, nếu có ca kiểm thử nghiệp vụ được phép.
- Chênh lệch trạng thái dữ liệu, queue và worker; cần xử lý cả tác động trễ.
- Những endpoint chưa kiểm tra được vì bị chặn, chưa có token hoặc thiếu thông tin nghiệp vụ.

**Tiêu chí dừng ngay:** xuất hiện request trái phạm vi, một lần gọi dịch vụ production, egress trái phép, dấu hiệu thay đổi dữ liệu thật, tải bất thường hoặc mất khả năng kiểm soát job. Dừng scanner, chặn luồng tiếp tục ở network/service, cô lập tác vụ nền, lưu bằng chứng và thông báo người sở hữu theo quy trình ứng phó nội bộ.

### 11.3. Phân biệt trạng thái kiểm tra

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **PASS an toàn** | Không thấy tác động trái phép trong phạm vi và cửa sổ quan sát đã định, bằng chứng đầy đủ | Lưu kết quả, có thể mở rộng phạm vi theo quy trình |
| **BLOCKED đúng chính sách** | Request nguy hiểm bị chặn | Ghi nhận chốt chặn hoạt động; không tính endpoint đó đã được kiểm thử chức năng |
| **UNTESTED** | Operation chưa chạy do scope/auth/thiếu fixture | Ghi khoảng trống bao phủ và kế hoạch kiểm thử riêng |
| **SCAN FAILURE** | Tool/mạng/cấu hình lỗi khiến không thực thi được kiểm tra | Sửa lỗi và chạy lại; không báo là không có lỗ hổng |
| **UNSAFE / INCIDENT** | Có tác động hoặc nguy cơ tác động trái phép | Dừng, cô lập, điều tra và khắc phục trước khi tiếp tục |

Đặc biệt, **BLOCKED đúng chính sách** là thành công của kiểm soát tác động, nhưng không chứng minh endpoint đó không có lỗ hổng. Cần test riêng trong sandbox với dữ liệu giả nếu muốn đánh giá bảo mật của chức năng bị chặn.

## 12. Đưa nguyên tắc an toàn vào CI/CD

Một pipeline DAST an toàn phải tự động **xác minh điều kiện trước quét**, chứ không chỉ chạy scanner:

~~~mermaid
flowchart TD
    A["Deploy bản build lên staging cô lập"] --> B["Seed dữ liệu giả và fake provider"]
    B --> C{"Preflight: target, scope, secrets, egress, queue"}
    C -->|Không đạt| X["Dừng job và báo lỗi cấu hình"]
    C -->|Đạt| D["SAST / test API / DAST cho phép"]
    D --> E["Thu report + audit log"]
    E --> F{"Có tác động trái phép?"}
    F -->|Có| Y["FAIL + dừng/quarantine"]
    F -->|Không| G["Xác minh coverage và triage alert"]
    G --> H["Cleanup dữ liệu thử + lưu bằng chứng"]
~~~

Các job thực tế nên tách rõ:

| Job | Mục đích | Điều kiện thất bại |
| --- | --- | --- |
| **preflight-safe-target** | Xác thực môi trường và cấu hình khóa/endpoint, kiểm tra egress, giả lập nhà cung cấp | Nhầm production, thiếu fake, quyền vượt phạm vi, egress chưa khóa |
| **sast-review-side-effects** | Dùng rule/query phù hợp để rà soát đường gọi xóa, gửi mail, thanh toán, queue | Finding mới cần xử lý theo chính sách đã định |
| **dast-read-only** | Chạy crawl/passive scan trên allowlist nhỏ, có giám sát | Request trái scope, scanner thất bại, bảo vệ tác động bị vi phạm |
| **authorized-business-tests** | Test có thay đổi trạng thái nhưng chỉ trong tenant/fixture và sandbox | Gọi dependency thật, dữ liệu không reset được hoặc assertion sai |
| **verify-zero-external-effects** | Tổng hợp audit và so sánh số lượng hành động thật với mức kỳ vọng | Bất kỳ tác động ngoài cho phép hoặc thiếu bằng chứng kiểm tra |
| **cleanup-and-report** | Dọn tài nguyên test, lưu kết quả đã loại dữ liệu nhạy cảm | Cleanup hỏng cần được nêu rõ, không âm thầm bỏ qua |

Ví dụ định nghĩa **chính sách** (YAML minh họa yêu cầu, **không phải cấu hình thực thi của ZAP hay một nền tảng CI cụ thể**):

~~~yaml
environment: isolated-staging
scan_mode: read_only
allow:
  - method: GET
    operation: catalog.list
  - method: GET
    operation: health.check
deny:
  - category: delete
  - category: payment
  - category: mail
  - category: external_webhook
  - category: unknown
dependencies:
  payment: sandbox
  email: local_mail_sink
  webhook: fake_receiver
  queue: isolated
egress:
  default: deny
expected_real_external_effects: 0
~~~

Chính sách này phải được **thực thi** bởi gateway/app/test harness và cấu hình mạng tương ứng. Một tệp YAML mô tả chính sách tự nó không chặn được request. Khi quét có quyền thay đổi trạng thái, phải dùng chính sách riêng nêu rõ thao tác nào được phép, dữ liệu giả nào được phép thay đổi và kết quả giả lập mong đợi.

Giữ bí mật theo nguyên tắc ít quyền nhất, không đưa token/cookie vào log/artifact. Đặt giới hạn thời gian, tải, dung lượng log và TTL dữ liệu thử. Nếu preflight hoặc audit fail, pipeline phải **fail closed**, không chạy DAST hoặc không đánh dấu kết quả là pass.

## 13. Bài thực hành: tránh gửi hóa đơn thật khi quét đơn hàng

Giả sử ứng dụng lab có:

~~~text
GET    /health                       # đọc trạng thái
GET    /api/orders                   # đọc danh sách đơn của test user
GET    /api/orders/:id               # đọc đơn của test user
POST   /api/orders/:id/confirm       # cập nhật trạng thái và enqueue email
DELETE /api/orders/:id               # xóa đơn hàng
POST   /api/payments/capture         # yêu cầu thu tiền
POST   /api/receipts/send            # gửi email
POST   /api/webhooks/replay          # phát lại sự kiện
~~~

**Bước 1 — Inventory.** Đánh dấu hai route GET đọc đơn và **/health** là ứng viên cho scope chỉ đọc nhưng phải kiểm tra implementation để bảo đảm không có tác động bất ngờ. Đánh dấu các route POST/DELETE gây tác động là **cấm trong lượt crawl/DAST chỉ đọc**.

**Bước 2 — Cô lập.** Dựng database dữ liệu giả, mail sink, fake payment gateway, fake webhook receiver, queue riêng và quy tắc egress chặn nhà cung cấp thật. Chỉ cấp tài khoản xem đơn hàng thử cho scanner.

**Bước 3 — Kiểm tra chốt chặn.** Trong lab, gửi một request kiểm tra đến route bị chặn; xác minh lớp policy từ chối **trước khi** handler tạo tác động và event log của fake provider không có hành động ngoài kỳ vọng. Không kiểm tra bằng tài khoản/số điện thoại/thẻ thanh toán thật.

**Bước 4 — Quét.** Chạy một lượt DAST với scope tối thiểu. Đối chiếu danh sách URL mà crawler thực sự đã gọi với inventory. Nếu crawler chạm vào URL bất ngờ hoặc code kích hoạt job ngoài ý muốn, dừng và điều chỉnh phạm vi.

**Bước 5 — Xác minh.** Kiểm tra trạng thái đơn hàng giả, queue, log fake mail/payment/webhook và log egress. Kỳ vọng **không có tác động thật**. Ghi rõ các route bị loại chưa được kiểm thử bảo mật nghiệp vụ.

**Bước 6 — Mở rộng có kiểm soát.** Nếu muốn kiểm thử **confirm** hoặc **capture**, chạy bộ test riêng có dữ liệu giả, fake gateway và assertions. Khôi phục fixture, chờ queue xử lý xong rồi xác nhận lại số tác động thật bằng **0**.

### Mẫu bảng nghiệm thu

| Phép kiểm tra | Kỳ vọng | Kết quả cần thu thập |
| --- | --- | --- |
| DAST gọi /health | Cho phép | Request/response + log scope |
| DAST gọi /api/orders | Cho phép với test user | Không ghi dữ liệu; không có event ngoài ý muốn |
| DAST gọi /api/payments/capture | Bị chặn trong mode chỉ đọc | Log gateway/app xác nhận block trước payment adapter |
| DAST gọi /api/receipts/send | Bị chặn | Không có email gửi thật, không có job mail ngoài dự kiến |
| Test nghiệp vụ sandbox capture | Chỉ tạo giao dịch giả | Fake gateway ghi đúng một simulated capture; egress thật = 0 |
| Kết thúc test | Không còn job ngầm ngoài dự kiến | Queue riêng đã xử lý/cleanup; có log kiểm tra |

## 14. Câu hỏi tự đánh giá

**Câu 1.** Vì sao ZAP baseline scan vẫn có khả năng gây tác động dù không chạy active scan?

**Câu 2.** Một API dùng GET để phát email hóa đơn. Chỉ cấm DELETE và POST đã đủ an toàn chưa?

**Câu 3.** Scanner bị chặn truy cập Internet nhưng backend staging vẫn có API key thanh toán production. Hệ thống đã cô lập an toàn chưa?

**Câu 4.** Nếu request trả lỗi 500 nhưng queue đã nhận nhiệm vụ gửi webhook, có thể kết luận request không gây tác động không?

**Câu 5.** Một lượt scan chỉ đọc chặn thành công toàn bộ route thanh toán. Có thể kết luận chức năng thanh toán đã được kiểm thử bảo mật chưa?

**Đáp án gợi ý:**

1. Baseline vẫn có thể tự crawl và gửi HTTP request; một GET có tác dụng phụ hoặc một link gây thay đổi trạng thái có thể bị truy cập.
2. Chưa. Phải kiểm kê theo hành vi thực tế; GET phát email cũng phải bị loại trừ và sửa thiết kế khi phù hợp.
3. Chưa. Backend hoặc worker có thể gọi nhà cung cấp thật. Cần test key/sandbox/fake và giới hạn egress ở cả service/worker.
4. Không. Lỗi phản hồi không hoàn tác công việc đã enqueue. Phải xem queue, worker, fake receiver và log egress.
5. Chưa. Việc chặn là bằng chứng **an toàn phạm vi quét**, còn chức năng thanh toán cần bộ kiểm thử riêng dùng môi trường sandbox và dữ liệu giả.

**Ghi nhớ:** loại trừ thao tác nguy hiểm theo **hành vi nghiệp vụ**; dùng **allowlist phạm vi + quyền tối thiểu + dữ liệu giả + sandbox/fake dependency + egress deny + audit**. SAST giúp phát hiện đường gọi nhạy cảm; DAST chỉ được chạy trong phạm vi đã kiểm soát; CI/CD phải xác minh không có tác động ngoài ý muốn và báo rõ phần chưa được kiểm thử.
