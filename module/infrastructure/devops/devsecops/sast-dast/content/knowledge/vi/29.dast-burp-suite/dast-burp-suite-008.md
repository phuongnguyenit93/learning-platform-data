# Xác minh tương tác ngoài băng trong phạm vi cho phép khi được hỗ trợ

## 1. Tình huống: ứng dụng không đổi response nhưng vẫn phát sinh lưu lượng bên ngoài

Một nhóm DevSecOps kiểm thử tính năng **“Xem trước URL tài liệu”** của Orders Service trên một môi trường staging riêng. Khi gửi URL thử nghiệm, API trả `202 Accepted`, không có nội dung tải về và cũng không trả thông báo lỗi. Các công cụ chỉ so status code hoặc body sẽ khó nhận biết server đã xử lý địa chỉ ấy ra sao. Sau một khoảng thời gian, nhóm quan sát thấy một truy vấn DNS đến hostname thử nghiệm độc nhất trên máy chủ giám sát được cấp phép.

Kết quả này có ý nghĩa gì? Nó **gợi ý có thành phần đã phân giải hostname**, nhưng chưa xác định chắc request HTTP đã được gửi, thành phần nào tạo tương tác, hoặc đây có phải **SSRF có tác động bảo mật** hay là chức năng preview đã được chủ đích cho phép. Nếu toàn bộ payload bị một link scanner hoặc proxy của hệ thống giám sát quét trước, truy vấn DNS còn có thể đến từ **thành phần trung gian**.

**Kiểm thử ngoài băng (Out-of-Band Application Security Testing — OAST)** bổ sung cho DAST bằng cách quan sát các tương tác đến một endpoint thử nghiệm **ở ngoài kênh phản hồi chính**. Trong Burp Suite, **Burp Collaborator** là cơ chế chính hỗ trợ việc này khi edition và cấu hình thực tế cho phép.

Bài thuộc chương **DAST với Burp Suite** trong module **DEVSECOPS_SAST_DAST**: phân biệt SAST và DAST; đọc, xác minh lỗ hổng, phối hợp Semgrep, CodeQL, OWASP ZAP với CI/CD. Trọng tâm ở đây là **xác minh tương tác ngoài băng trong phạm vi cho phép khi được hỗ trợ**, không phải hướng dẫn khai thác hệ thống không được ủy quyền.

> **Ranh giới bắt buộc:** Chỉ sử dụng trên ứng dụng, tenant, endpoint và môi trường đã được chủ sở hữu phê duyệt. Chỉ gửi hostname/URL hoặc marker **do đội kiểm thử kiểm soát**, không đưa cookie, token, dữ liệu người dùng, thông tin nội bộ, nội dung file hoặc địa chỉ hạ tầng nhạy cảm vào callback. Không thử các mục tiêu nội bộ/cloud metadata/địa chỉ loopback, không quét chủ động production hoặc cố tạo exfiltration.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích **in-band** so với **out-of-band** và vì sao HTTP response có thể không bộc lộ tương tác nền.
2. Phân biệt **DNS query**, **HTTP/HTTPS request**, **SMTP message**, retry và các sự kiện liên quan mà Collaborator thu nhận.
3. Kiểm tra tính năng Burp Collaborator theo **edition/version/license**, chọn public/private/disabled theo chính sách dữ liệu.
4. Chuẩn bị scope, test fixture, outbound allowlist, dữ liệu giả và cơ chế dừng thử nghiệm.
5. Sử dụng quy trình thủ công **generate unique payload → send one authorized request → poll → correlate evidence**.
6. Diễn giải tương tác DNS-only và HTTP callback, không tự suy ra SSRF khai thác được hoặc “không callback = an toàn”.
7. Phân biệt tương tác do backend, gateway, DNS resolver, email scanner, proxy hoặc tester tự kích hoạt.
8. Xây dựng negative/positive controls, ma trận callback, thời gian chờ và tiêu chí phát hiện false positive/false negative.
9. Phân loại vấn đề SSRF mù, xử lý URL bất đồng bộ và email/XXE/blind behavior ở mức **nhận diện và xác minh an toàn**.
10. Tổ chức báo cáo, dữ liệu và CI/CD để không che lỗi collector, coverage hoặc phát sinh ngoài phạm vi.

**Lưu ý phiên bản:** Các mô tả sản phẩm được đối chiếu với tài liệu chính thức PortSwigger cập nhật đến **02/12/2026**. Giao diện, feature availability, license và API có thể đổi; xác minh bản Burp đang dùng trước khi áp dụng. Tất cả request/log/hostname dưới đây là ví dụ lab, **chưa chạy trên một hệ thống thật**.

## 2. OAST khác DAST thông thường ở đâu?

DAST truyền thống thường quan sát trực tiếp:

```text
Tester/Scanner → HTTP request → Target API
Tester/Scanner ← HTTP status/body/headers ← Target API
```

OAST thêm một kênh:

```mermaid
sequenceDiagram
    participant T as Tester / Burp
    participant A as Authorized staging app
    participant W as App worker / proxy / resolver
    participant C as Approved Collaborator server
    T->>A: Request with unique test marker
    A-->>T: 202 Accepted (response looks unchanged)
    A->>W: Process job, URL, template or message
    W->>C: DNS query and/or HTTP(S)/SMTP interaction
    T->>C: Poll for interactions by payload identifier
    C-->>T: Protocol, timestamp and message evidence
    T->>T: Correlate app logs + scope + risk
```

**Điểm cần hiểu:** Callback phát sinh bên ngoài response trực tiếp; thời gian callback có thể trễ vì queue, DNS, scheduled worker hoặc retry. OAST không thay thế đánh giá **input validation, egress policy, authorization và business logic**.

### 2.1. Những gì OAST làm rõ và không làm rõ

| Quan sát | Có thể chứng minh | Không tự chứng minh |
|---|---|---|
| Unique DNS query đến Collaborator | Một resolver đã phân giải hostname có token. | Backend đã kết nối HTTP; server có quyền truy cập mạng nội bộ. |
| Unique HTTP/HTTPS request | Một thành phần đã kết nối đến endpoint kiểm thử. | Mọi URL đều truy cập được; exploit có tác động cao. |
| SMTP message | Một luồng mail đã gửi dữ liệu đến endpoint. | Header injection hay gửi mail trái phép nếu chức năng vốn cho phép. |
| Không có interaction | Chưa quan sát callback qua kênh/khung thời gian ấy. | Không có lỗ hổng; không có request nền; DNS/egress đã hoạt động. |
| Interaction trùng sau vài phút | Có thể có retry/worker khác. | Có nhiều lỗ hổng độc lập. |
| Burp báo issue từ scan tự động | Rule có evidence liên quan tới probe. | Vấn đề đã được triage chính xác về impact. |

## 3. Cấu trúc Burp Collaborator và các thành phần

Theo PortSwigger, **Collaborator server** cung cấp các dịch vụ mạng để nhận tương tác từ ứng dụng đã được kiểm thử:

- DNS authoritative cho domain/subdomains được cấu hình.
- HTTP/HTTPS trên host callback.
- SMTP/SMTPS cho hành vi gửi mail.
- Giao diện **polling** để client Burp lấy tương tác thuộc payload của mình.

Burp Suite Professional có **Collaborator tab** cho kiểm thử thủ công. **Burp Scanner** và một số extension/custom checks có thể dùng chức năng tự động trong **Burp Suite Professional** hoặc **Burp Suite DAST**; tên tùy chọn, phạm vi và quyền sử dụng phụ thuộc edition/version/scan configuration. Không mặc định Burp Suite Community Edition có cùng UI/tool automation.

Nguồn: [Burp Collaborator](https://portswigger.net/burp/documentation/collaborator), [Collaborator server](https://portswigger.net/burp/documentation/collaborator/server).

### 3.1. Bốn khái niệm tách biệt

1. **Payload identifier:** hostname/token độc nhất gắn với một phép thử.
2. **Interaction receiver:** máy chủ nhận DNS/HTTP/SMTP.
3. **Polling client:** instance Burp thu hồi thông tin và gắn với payload.
4. **Target egress:** DNS/network từ ứng dụng, worker, resolver hay proxy.

Bật Collaborator trong Burp **không tạo quyền egress cho target**. Một callback chỉ xảy ra khi có đường mạng tương ứng và test code thật sự kích hoạt.

## 4. Khi nào không nên dùng OAST?

Không phải một kỹ thuật bắt buộc cho mọi endpoint:

- Response đã hiển thị dữ liệu và có thể xác minh in-band an toàn, không cần callback.
- Use case không cho phép ứng dụng phát kết nối ra ngoài hoặc liên lạc với public receiver.
- Thiếu phê duyệt cho domain third-party hoặc việc chuyển request metadata.
- Ứng dụng đang ở production và request tạo side effect không thể đảo ngược.
- Có thể kích hoạt email, đăng ký tài khoản, webhook thương mại hoặc callbacks cho người thật.
- Thiết bị mạng chỉ cho phép domain do tổ chức kiểm soát; không có private Collaborator.
- Cần gửi dữ liệu cá nhân/secrets mới phân biệt được phản hồi.
- Collector/polling chưa hoạt động và không thể phân biệt false negative.

Trong các tình huống này, chọn **test harness nội bộ**, logging/tracing đã cấp quyền hoặc SAST bổ trợ, ghi **OAST_NOT_AVAILABLE/NOT_AUTHORIZED** chứ không coi kết quả OAST âm tính.

## 5. Một bài test hợp lệ phải có hai phạm vi

| Phạm vi | Câu hỏi cần duyệt |
|---|---|
| **Target** | Endpoint và identity nào được phép gửi request kiểm thử? |
| **Callback destination** | Domain/IP dịch vụ ngoài nào target được phép DNS/query/kết nối? |
| **Protocol** | Chỉ DNS hay HTTP(S) hoặc SMTP cũng được? |
| **Environment** | Staging/lab được phép; không trỏ production? |
| **Data** | Chỉ marker giả, không gửi PII, session token hay source content? |
| **Time/rate** | Khung giờ, RPS, số lần lặp, độ trễ queue và timeout? |
| **Ownership** | Ai sở hữu app, callback endpoint, DNS và CI runner? |
| **Safety** | Có kill switch, cleanup, log correlation và giới hạn egress? |

**Scope của Burp Proxy** không tự đồng nghĩa authorization cho callback **từ target ra bên ngoài**. Một địa chỉ Collaborator là destination có thể không nằm trong target scope; đây là hai ranh giới khác nhau cần phê duyệt.

### 5.1. Ví dụ hồ sơ được phép

```yaml
# Hồ sơ minh họa — KHÔNG phải định dạng cấu hình Burp.
oast_authorization:
  test_id: "OAST-008"
  app_build: "orders-staging:sha-example"
  approved_targets:
    - "https://staging.example.test/api/v1/previews"
  approved_callback:
    type: "private-collaborator"
    domain: "collab.test.example"
    protocols: ["dns", "https"]
  test_account: "user-oast-lab"
  payload_policy:
    unique_per_case: true
    contains_real_data: false
    max_requests: 10
  disallowed:
    - "production hosts"
    - "internal/cloud metadata addresses"
    - "real email recipients"
    - "file/secrets exfiltration"
  logging:
    correlation: "X-Test-Run-Id"
    retention_days: 7
  owner: "appsec-and-service-owner"
```

`collab.test.example` là hostname giả; muốn thực nghiệm phải có domain/NS và server được đội vận hành cấp phép, **không lấy ví dụ làm cấu hình chạy được ngay**.

## 6. Public, private và disabled: chọn theo quyền dữ liệu

| Chế độ | Đặc điểm | Khi dùng |
|---|---|---|
| **Public Collaborator** | Dùng hạ tầng chung do PortSwigger cung cấp; được bật mặc định trong cấu hình hỗ trợ. | Được tổ chức phê duyệt egress/data-sharing, test marker không nhạy. |
| **Private Collaborator** | Tổ chức quản lý domain, DNS, server, network và nơi nhận tương tác. | Yêu cầu data residency, closed network, tenant riêng, policy nghiêm. |
| **Disabled / None** | Không có Burp Collaborator callbacks. | Phạm vi không được phép hoặc thiếu điều kiện bảo vệ dữ liệu. |

Burp Suite Professional có tùy chọn **Settings → Project → Collaborator**. Burp Suite DAST có cài đặt Collaborator trong **custom scan configuration**. Cần xem docs đúng edition và vị trí UI ở phiên bản hiện tại.

Nguồn: [Collaborator settings](https://portswigger.net/burp/documentation/desktop/settings/project/collaborator), [DAST custom scan settings](https://portswigger.net/burp/documentation/dast/user-guide/reference/custom-scan-config-settings).

### 6.1. “Public” không có nghĩa dữ liệu được an toàn cho mọi use case

PortSwigger cho biết server công cộng lưu thông tin tương tác ở mức hạn chế và cơ chế retrieval gắn với client có secret riêng. **Tuy vậy một callback có thể mang application-specific content**, ví dụ email do chức năng đăng ký tự động gửi. Đội kiểm thử **không được giả định rằng payload luôn chỉ chứa tên miền**. Nếu chưa được duyệt gửi metadata/app content ra dịch vụ chung, dùng private hoặc dừng.

Nguồn: [Burp Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security).

## 7. Điều kiện phần mềm và giấy phép phải xác minh trước

Bảng dưới đây chỉ là **câu hỏi thẩm định**, không phải bảng quyền cố định:

| Môi trường | Kiểm tra trước khi học |
|---|---|
| Burp Suite Professional Desktop | Có tab Collaborator, settings public/private và Poll now? |
| Burp Suite Community Edition | Có được phép/dùng thủ công tính năng tương ứng? **Không mặc định có.** |
| Burp Suite DAST | Scan config có collaborator type Public/Private/None và OAST checks? |
| Burp Scanner / extensions / BChecks | Rule có dùng Collaborator và được bật trong scan policy? |
| Private server | Domain, authoritative DNS, TLS, event-capture, polling, license và vận hành? |
| CI/CD | Có CI-driven scan/DAST server/API integration phù hợp phiên bản và gói? |

**Không tự gọi một CLI giả định** để bật OAST. Tên API, YAML settings, image và check profiles được xác định từ tài liệu **edition/version đã triển khai**; mẫu code trong bài chỉ trình bày quy trình kiểm thử.

## 8. Preflight trước khi tạo payload: health check của Collaborator

Health check của Burp giúp đánh giá liệu client có giao tiếp với server bằng các giao thức được hỗ trợ và **lấy lại interactions qua polling** hay không.

Các bước khởi động an toàn:

1. Xác nhận chế độ public/private đã được duyệt.
2. Mở **Settings → Project → Collaborator**, chọn đúng server.
3. Chạy **health check** trong Burp Suite Professional nếu phiên bản hỗ trợ.
4. Quan sát kiểm tra DNS/HTTP(S)/SMTP/polling tương ứng.
5. Ghi thời gian, server, Burp version và kết quả, không lưu raw secret.
6. Nếu thất bại, sửa mạng/DNS/TLS của client/collaborator **trước khi gửi test vào target**.

**Health check thành công chỉ kiểm tra client ↔ Collaborator**; nó không chứng minh target có thể egress đến server.

### 8.1. Test hai hướng mạng

```mermaid
flowchart LR
    B["Burp client"] -->|"health check / polling"| C["Collaborator"]
    A["Authorized staging app"] -->|"allowed DNS / HTTPS egress"| C
    D["DNS resolver / proxy"] -->|"may be on path"| C
    C -->|"interaction data"| B
```

Nếu client poll được nhưng target không thể DNS egress, **OAST có thể bỏ sót**. Nếu target gửi DNS được nhưng proxy không cho HTTP, **chỉ có DNS evidence**.

## 9. DNS-only không phải chứng minh HTTP request

Một payload Collaborator thường là **subdomain ngẫu nhiên, duy nhất**. Khi hệ thống xử lý hostname, có thể xảy ra:

```text
1. Resolver asks authoritative DNS: unique-token.collab.test.example
2. DNS returns configured address
3. (Optional) Application/proxy opens TCP/TLS connection
4. (Optional) HTTP request is sent
5. Collaborator records observed interactions
```

Có nhiều tình huống chỉ có bước 1: URL validator gọi DNS, egress firewall chặn TCP, HTTP client từ chối scheme, DNS prefetch, security gateway kiểm tra domain, hoặc cơ chế đang cố chặn SSRF.

### 9.1. Cách diễn giải theo từng giao thức

| Events | Kết luận ở mức bằng chứng | Cần bổ sung |
|---|---|---|
| DNS query có token đúng, không có HTTP | Có phân giải domain. | Source resolver, ứng dụng/gateway trace, HTTP egress controls. |
| DNS + HTTP request cùng token | Có network request ngoài băng. | Origin, user-agent/proxy, trigger và policy. |
| HTTP request nhưng không quan sát DNS | Có thể dùng cache, resolver khác hoặc direct connection. | Không yêu cầu DNS+HTTP là điều kiện bắt buộc tuyệt đối. |
| SMTP mail tới token | Có outbound email interaction. | Email workflow authorized? Nội dung giả? Recipient đúng? |
| Không events | Chưa thấy callback. | Health check, target egress, wait window, queue. |

## 10. Các use case OAST thường gặp

| Nhóm | Vì sao có thể cần OAST? | Giới hạn diễn giải |
|---|---|---|
| **External service interaction / blind SSRF** | Server xử lý URL và phát request nền nhưng API chỉ trả 202. | Callback có thể là chức năng hợp lệ được cho phép. |
| **Blind XXE** | XML parser có thể cố phân giải external entity mà không trả nội dung. | Chỉ thử trong XML processing lab đã cấp phép; không tải local files. |
| **Blind command/injection behavior** | Một backend operation có thể chạy hành vi ngoài băng không hiện ở response. | Không dùng payload chạy lệnh hệ thống hoặc đọc dữ liệu thật trong bài. |
| **Email/header workflow** | Mail được gửi tới địa chỉ test hoặc hệ thống tạo mail không đồng bộ. | Outbound mail bình thường không tự là header injection. |
| **Asynchronous jobs/webhooks** | Callback diễn ra sau queue/retry. | Job có thể không có lỗi bảo mật nếu URL đã được allowlist/authorize. |
| **Out-of-band XSS** | Một thành phần render/preview nội dung có thể kích hoạt request khác. | Cần xác minh đúng rendering context, không lấy mọi pixel fetch làm XSS. |

PortSwigger nêu rõ **một tương tác external service không nhất thiết là lỗ hổng**. Vai trò của tester là xác minh policy boundary và tác động, không chỉ đếm DNS events.

Nguồn: [Typical uses for Burp Collaborator](https://portswigger.net/burp/documentation/collaborator/uses).

## 11. Lựa chọn test case an toàn trước khi dùng Burp

Một lab phù hợp có endpoint **được thiết kế chủ động để nhận URL và callback đến domain kiểm thử**, ví dụ:

```http
POST /api/v1/lab/url-preview HTTP/1.1
Host: staging.example.test
Content-Type: application/json
X-Test-Run-Id: OAST-008-case01

{"previewUrl":"https://<unique-approved-collaborator-host>/test-ping"}
```

Response giả định:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"preview-lab-101","state":"queued"}
```

**Lưu ý:** `<unique-approved-collaborator-host>` là placeholder, không phải hostname hoạt động. Chỉ dùng nếu contract lab cho phép callback; không đưa URL vào webhook, image URL, import endpoint hay parameter của hệ thống khác khi chưa có phê duyệt.

### 11.1. Không kiểm thử bằng dữ liệu nhạy

Sai: đưa `Authorization: Bearer <token>`, DB record, local file path hoặc email của người thật vào hostname/query/path.

Đúng: dùng một **marker ngẫu nhiên không mang dữ liệu**, ví dụ `case01-run008` trong local test ledger, cùng payload Collaborator **do Burp tạo**. Hạn chế path và query ở mức cố định để tránh phát tán payload của ứng dụng.

## 12. Quy trình thủ công Burp Collaborator Professional

Theo hướng dẫn hiện hành, trong Burp Suite Professional có thể:

1. Mở project đã kiểm tra đúng scope và cấu hình Collaborator server được phép.
2. Mở **Collaborator tab**.
3. **Generate payloads** (số lượng tối thiểu cần thiết) và **Copy to clipboard**.
4. Ghi test case, payload ID và thời gian vào ledger riêng theo quyền truy cập.
5. Gửi **một request được cấp phép** qua Repeater hoặc workflow kiểm thử đang dùng.
6. Ghi HTTP response; nếu bất đồng bộ, giữ `jobId`/correlation ID.
7. Chờ khoảng thời gian hợp lý, xem tab Collaborator; **Poll now** khi cần.
8. Phân tích DNS/HTTP/SMTP interactions, message details và timestamps.
9. Đối chiếu với app/gateway/worker logs đã được phép truy cập.
10. Phân loại evidence và lưu report đã loại bỏ dữ liệu nhạy.

Burp Collaborator tự poll định kỳ khoảng **60 giây** theo tài liệu hiện hành; **Poll now** cho phép chủ động hỏi lại. **Không có event trong vài giây đầu không có nghĩa không có callback**.

Nguồn: [Manual Burp Collaborator usage](https://portswigger.net/burp/documentation/desktop/tools/collaborator), [Getting started](https://portswigger.net/burp/documentation/desktop/tools/collaborator/getting-started).

### 12.1. Chú ý khi dùng Intruder

PortSwigger ghi nhận payloads được đưa qua **Intruder** có thể hiển thị tương tác trong **cửa sổ kết quả Intruder**, không nhất thiết xuất hiện ở Collaborator tab như các payload tạo thủ công tại đó. Nếu không thấy trong tab, đừng vội kết luận âm tính; kiểm tra **đúng nơi Burp ghi nhận và version đang dùng**, đồng thời lưu attack/project theo chính sách.

## 13. Tại sao mỗi case cần một payload riêng?

Nếu dùng cùng một hostname cho 5 requests và có 2 callbacks, không thể biết request nào đã kích hoạt. Ví dụ:

| Case | Input type | Unique payload | Expected |
|---|---|---|---|
| C01 | Lab preview URL | `p01.<collab-host>` | Callback HTTPS nếu job cho phép. |
| C02 | Lab report URL | `p02.<collab-host>` | Không callback nếu allowlist chặn. |
| C03 | Lab async webhook | `p03.<collab-host>` | Callback sau queue trong cửa sổ. |
| C04 | Lab email target | `p04.<collab-host>` | Không dùng nếu chưa duyệt SMTP. |

**Tên `p01`... ở đây chỉ là cách chú giải**; Burp thực tế cấp các payload IDs ngẫu nhiên và có cơ chế truy xuất tương tác. Không tự gắn thêm label vào hostname theo cách phá vỡ correlation hoặc làm sai cú pháp domain. Nên liên kết nhãn trong **test ledger** với token Burp cấp thực.

### 13.1. Tính toàn vẹn của bảng tương quan

```yaml
# Ledger minh họa, không phải Burp native artifact.
oast_test:
  run_id: "OAST-008"
  case_id: "C01"
  burp_payload_ref: "<generated-secret-independent-payload-id>"
  method: "POST"
  target_route: "/api/v1/lab/url-preview"
  target_build: "<staging-build-sha>"
  test_user: "oast-lab-user"
  request_time_utc: "<UTC-timestamp>"
  request_id: "X-Test-Run-Id: OAST-008-C01"
  background_job_id: "preview-lab-101"
  receiver: "private-approved-collaborator"
  expected_protocol: "HTTPS"
  poll_time_utc: "<UTC-timestamp>"
  callback_count: "UNKNOWN_UNTIL_POLL"
  analysis: "PENDING_CORRELATION"
```

Không gửi payload retrieval secrets hoặc file project Burp vào repo công khai. Metadata có thể tiết lộ hệ thống nội bộ, giữ ACL và retention.

## 14. Đọc Collaborator interaction theo một quy trình cố định

Trong Collaborator tab, kết quả có thể được lọc theo **HTTP, DNS, SMTP**. Khi mở một interaction:

1. Xác minh payload ID khớp case đang xử lý.
2. Ghi protocol và thời gian theo múi giờ rõ ràng.
3. Đọc DNS query type/name, source resolver nếu có.
4. Nếu HTTP, xem method, Host, path, user-agent và headers **sau khi redact**.
5. Xem có retry hoặc interaction lặp theo TTL không.
6. Xác định request gốc nào đã trigger từ Burp Repeater/Scanner/Intruder.
7. So server logs/test-run-id và background job nếu có.
8. Kiểm tra callback domain đúng destination được phép.
9. Tách **tương tác đã quan sát** với **lỗ hổng được xác minh**.
10. Ghi verdict và bằng chứng để người khác tái kiểm.

**Không kết luận chỉ từ địa chỉ IP nguồn**. DNS query thường đến từ recursive resolver; HTTP có thể đến từ NAT/proxy/egress gateway. IP có ích nhưng không phải định danh chắc chắn của app instance.

## 15. Evidence tối thiểu để nâng một callback thành finding

Có ba mức:

| Mức | Bằng chứng | Verdict phù hợp |
|---|---|---|
| **Observed interaction** | DNS/HTTP/SMTP có token từ một thời điểm. | `INTERACTION_OBSERVED`; chưa kết luận issue. |
| **Correlated application-triggered interaction** | Token unique + request/job/log tương ứng + controls. | `APPLICATION_EGRESS_CONFIRMED`. |
| **Verified security boundary violation** | Callback thể hiện user input vượt policy/allowlist/trust boundary và có impact có căn cứ. | `VERIFIED_FINDING` với severity được triage. |

### 15.1. Câu hỏi triage bắt buộc

- Ứng dụng có **được thiết kế** để fetch URL bên ngoài không?
- User/role có quyền kích hoạt kết nối ấy không?
- Domain đích có bị policy chặn không, allowlist có áp dụng không?
- Có redirect hoặc DNS re-resolution nào ngoài dự kiến không?
- Thông tin nào được gửi đi và có chứa dữ liệu bảo mật không?
- Thành phần thực hiện là app, proxy, antivirus hay hệ thống preview của người dùng?
- Có cần tester chứng minh tác động bằng phương pháp **không đụng internal assets** không?
- Có test hồi quy để chặn tái diễn không?

## 16. DNS-only: bốn nguyên nhân không phải SSRF thành công

1. **DNS pre-resolution** để kiểm tra domain nhưng HTTP được chặn bởi egress firewall.
2. **Security scanner** hoặc link-preview middleware phân tích URL.
3. **Recursive DNS** kiểm tra danh sách domain hoặc anti-abuse trước khi app xử lý.
4. **App validates hostname**, gọi DNS nhưng từ chối scheme/port/target theo chính sách.

Một truy vấn DNS duy nhất có thể được ghi là **suspicious external name resolution** hoặc **needs verification**; không khẳng định đã truy cập tài nguyên ngoài, đọc file hoặc vượt egress policy.

### 16.1. Test không gây hại để tăng tin cậy

- Chạy một **positive control** trên lab route được biết có fetch tới callback được phép.
- Chạy một **negative control** trên route phải từ chối callback.
- So token giữa controls, request IDs và timestamps.
- Nếu được duyệt, đọc app worker logs để xác định module gọi DNS.
- Xem HTTP callback có xuất hiện khi egress allowlist cho phép không.
- Không tự “leo thang” thử địa chỉ nội bộ chỉ để có HTTP interaction.

## 17. HTTP/HTTPS callback: bằng chứng mạnh hơn nhưng chưa tự là lỗ hổng

Ví dụ interaction giả:

```http
GET /test-ping HTTP/1.1
Host: <unique-approved-collaborator-host>
User-Agent: OrdersPreviewWorker/lab
X-Test-Run-Id: OAST-008-C01
```

Các header ở đây chỉ là ví dụ lab; app thực tế có thể không giữ `X-Test-Run-Id` trong outbound request, và không nên dựa vào nó nếu chưa cấu hình.

Điều có thể kết luận khi correlate: một worker của hệ thống đã gọi **đúng receiver**. Điều còn phải xác minh là **URL có nằm trong chức năng được phép**, caller có quyền, host allowlist có hợp lệ, redirect policy, rate limits và dữ liệu gửi đi có đúng ranh giới. Một service URL preview hợp lệ vẫn có thể có tương tác ngoài băng **theo thiết kế**.

## 18. SMTP callback: phải đặc biệt cẩn thận với dữ liệu email

Burp Collaborator có thể nhận SMTP/SMTPS, hữu ích cho các luồng email và một số kiểm thử email/header trong môi trường lab. Nhưng nhiều hệ thống gửi email có **recipient, subject, template, user profile, reset link**; callback có thể mang thông tin không nên gửi tới server chung.

**Nguyên tắc:**

- Chỉ dùng email synthetic hoặc internal test mailboxes do đội sở hữu.
- Không đăng ký website bên ngoài bằng địa chỉ Collaborator công cộng.
- Không dùng thực tế reset password, invitation hay magic link của người dùng thật.
- Nếu cần SMTP test, ưu tiên **private Collaborator** hoặc mail sink nội bộ.
- Không đưa nội dung email có token/PII vào báo cáo công khai.
- Một email tới địa chỉ đã chủ động cung cấp là **hành vi hợp lệ**, không tự chứng minh header injection.

PortSwigger cảnh báo trường hợp **email chứa identifier của nhiều Collaborator clients** có thể làm nội dung đến được nhiều phía khi dùng public server. Do đó, yêu cầu data governance là phần của tính hợp lệ test, không chỉ “best practice”.

Nguồn: [Burp Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security).

## 19. Bất đồng bộ, queue, retry và các callback trễ

Tương tác có thể xuất hiện sau nhiều giây hoặc phút:

```text
10:00:00 Tester sends C01 request -> app returns 202
10:00:02 Job queued
10:01:00 Burp polls, no interaction
10:03:30 Worker picks job
10:03:31 DNS request reaches Collaborator
10:03:32 HTTP interaction reaches Collaborator
10:04:00 Burp polls and retrieves callbacks
```

Một phép kiểm thử không được chốt âm tính lúc 10:01 nếu service có SLA queue 5 phút. Nhưng cũng không poll vô hạn: cần thời hạn do chủ hệ thống duyệt, ví dụ queue SLA + margin + polling interval.

### 19.1. Quy trình chờ đúng

1. Ghi thời gian gửi request chính xác và job ID.
2. Xác định max processing delay theo spec của application.
3. Poll sau một khoảng hợp lý trong window có ngân sách.
4. Theo dõi queue/retries không chứa dữ liệu nhạy.
5. Hết thời hạn, ghi `NO_INTERACTION_OBSERVED_WITHIN_WINDOW`.
6. Nếu có callback sau giờ chốt, ghi bổ sung với run ID và mở lại triage.
7. Không biến timeout/callback-server outage thành `SECURITY_SAFE`.

## 20. DNS cache và polling tạo false negatives

Một số đường gây thiếu callback:

- DNS resolver cache hostname khi **tái sử dụng token**.
- Egress ACL không cho public Collaborator.
- TLS trust/policy ngăn HTTP(S).
- Proxy chặn POST hoặc yêu cầu authentication.
- Firewall không cho DNS đến authoritative server qua đường cần thiết.
- Collaborator public có outage/slow polling.
- Target job chưa chạy khi hết window.
- Payload bị transform/normalize và không còn hostname hợp lệ.
- Scanner không bật OAST checks hoặc edition không hỗ trợ.
- Polling client không có quyền/secret phù hợp.
- Kết quả nằm ở **Intruder attack window**, không phải tab Collaborator.
- Tiện ích bảo mật/anti-malware chặn callback trước khi hoàn thành.

Để giảm DNS caching, **không tái sử dụng cùng payload** giữa các case. Cần biết log DNS có đến từ resolver nào và đừng suy DNS query trễ thành app gọi lần nữa.

## 21. False positive: callback do scanner hoặc middleware gây ra

Một ví dụ:

1. Tester gửi URL có marker trong header của HTTP request lab.
2. Một security appliance tại gateway chủ động kiểm tra URL trong header.
3. Collaborator ghi DNS/HTTP request từ security appliance.
4. Backend application chưa từng đọc header ấy.

Nếu tester kết luận server app có SSRF, đó có thể là **false positive attribution**.

### 21.1. Xác minh nguồn tương tác

| Bằng chứng | Giúp phân biệt |
|---|---|
| Backend application logs theo run ID | Endpoint/worker có xử lý URL hay không. |
| Gateway/WAF/link scanner logs | Thành phần nào kiểm tra URL trước backend. |
| User-Agent và HTTP headers | Gợi ý client/proxy, **không phải chứng cứ quyết định**. |
| Unique token và negative controls | Callback có đến cả khi app không xử lý không? |
| Response/job status | Request đã được business logic nhận hay từ chối trước đó? |
| Egress/NAT logs | Host/service nào kết nối đến receiver. |
| Timing/retries | App async job hay external prefetcher. |

Nếu chưa xác định được nguồn, dùng `SOURCE_UNATTRIBUTED`. Không ghi một phát hiện severity cao chỉ dựa trên IP hoặc User-Agent có thể spoof.

## 22. False negative: OAST không thấy gì không có nghĩa không có SSRF

Một ứng dụng có thể có rủi ro xử lý URL nhưng không kết nối đến Collaborator vì:

- URL policy cho phép một số internal destinations nhưng chặn public egress.
- Worker không có outbound DNS.
- DNS-only do endpoint chặn HTTP.
- Network proxy kết nối chỉ tới destinations được duyệt.
- Client thực thi request ở queue sau window.
- Target chỉ xử lý URL theo state chưa được tạo.
- Endpoint chưa được scanner khám phá hoặc user không có quyền.
- Rule không được bật hoặc scanner không hỗ trợ chính use case.
- Collaboration server không reachable hoặc polling fail.

**Không dùng thiếu callback như một kiểm thử âm tính có sức chứng minh cao** trừ khi positive control xác nhận toàn bộ đường app → egress → receiver → polling hoạt động trong cùng điều kiện.

## 23. Các positive và negative controls cần có

| Control | Cách bố trí trên lab | Kỳ vọng |
|---|---|---|
| **C-POS1** | Endpoint đã thiết kế để gửi HTTPS callback tới receiver được phép. | Có callback và log worker. |
| **C-POS2** | Endpoint được phép chỉ phân giải DNS. | DNS event, không yêu cầu HTTP. |
| **C-NEG1** | Endpoint từ chối external URL không thuộc allowlist. | Không callback; app báo policy violation. |
| **C-NEG2** | Request không được xử lý bởi app (disabled route). | Không callback; kiểm tra gateway không tự prefetch. |
| **C-NEG3** | Token đã sử dụng ở case khác. | Không dùng để chấm vì correlation không đáng tin; tạo token mới. |
| **C-CONTROL** | Health check của Burp client/receiver. | DNS/HTTP/poll được phép và hoạt động. |

**Chú ý C-POS2:** DNS-only là hành vi mong đợi của một endpoint test cụ thể; với một endpoint cần chứng minh HTTP fetch, DNS-only chưa đủ. Mỗi control phải ghi expected protocol.

## 24. Bảng xác minh OAST theo từng tình huống

| Tình huống | DNS | HTTP(S) | SMTP | Kết luận ban đầu |
|---|---|---|---|---|
| Callback lab chuẩn, đúng worker | Có | Có | Không | Kênh HTTP OAST hoạt động. |
| DNS resolver chỉ kiểm tra domain | Có | Không | Không | DNS interaction only. |
| API trả 202, worker chưa chạy | Không | Không | Không | Pending job/window; chưa âm tính. |
| Gateway kiểm tra link | Có | Có | Không | Source attribution chưa chắc app. |
| Email sandbox gửi tới receiver | Có thể | Không | Có | Mail flow; xét dữ liệu và permission. |
| Endpoint URL validator chặn hợp lệ | Có thể | Không | Không | Cần xem policy và logs. |
| Public collaborator bị chặn | Không | Không | Không | OAST unavailable, không security PASS. |
| Burp không poll được | Có thể | Có thể | Có thể | Evidence không truy xuất, test inconclusive. |

### 24.1. Cách trình bày độ tin cậy

Đề xuất các mức:

```text
LOW      Observed an interaction but source unattributed.
MEDIUM   Unique token + authorized request + timing consistent.
HIGH     Unique token + trace/worker evidence + controls passed.
VERIFIED Security property violated and risk/impact reviewed.
```

Đây là **mức nội bộ minh họa**, không phải field Confidence mặc định của một phiên bản Burp. Đừng tự động dùng một mức để thay cho policy severity.

## 25. Blind SSRF: phân biệt tương tác với vi phạm trust boundary

**Server-Side Request Forgery (SSRF)** có thể xảy ra khi server dùng dữ liệu do client kiểm soát để quyết định đích outbound request **trái với chính sách bảo mật**. Với **blind SSRF**, HTTP response gốc không hiển thị kết quả outbound.

Một callback **không đủ** để khẳng định SSRF nếu chức năng URL preview/webhook được phép gọi domain bên ngoài. Muốn xác minh rủi ro:

- Endpoint có cần allowlist/protocol restriction không?
- Có quyền phân biệt giữa user A và user không đủ quyền không?
- URL do user cung cấp được validate trước mọi DNS/redirect không?
- Egress policy có ngăn internal/link-local/metadata destinations không?
- Ứng dụng có thể gửi headers/secrets đi khi outbound không?
- Có rate limit, timeout và audit?
- Callback đến receiver có đúng source service hay gateway?
- Có thể chứng minh vấn đề bằng **test-only external host** mà không cần chạm internal assets không?

**Không đưa payload nhằm truy cập địa chỉ nội bộ, cloud metadata hay trích xuất dữ liệu thật** vào tài liệu; việc đó không cần để học cách đọc và tương quan OAST evidence.

## 26. XML, email và template processing: nhận diện mà không mở rộng thử nghiệm

OAST cũng xuất hiện trong các hệ thống xử lý XML, template hoặc mail không đồng bộ:

- **XML external reference:** parser cố mở external resource. Trong lab chỉ dùng external **dummy reference** nếu parser test harness cho phép; không đọc files nội bộ.
- **Notification/email templates:** một link trong nội dung mail có thể bị mail security crawler mở; không lập tức quy callback cho application.
- **Document conversion:** converter/thumbnail service có thể fetch images/stylesheets từ URL; xác minh policy và egress.
- **Webhook background delivery:** nhiều lần callback có thể là **retry hợp lệ**, không là lỗi injection.
- **Audit or observability exporters:** service giám sát có thể kiểm tra link; cần tách khỏi business worker.

Nên phối hợp **source review/SAST** để xác định nơi URL được parse, validate, redirect-follow và network client sử dụng, nhưng không suy từ mã “có HttpClient” rằng có SSRF.

## 27. Custom server: khi nào private Collaborator cần thiết?

Một private Collaborator phù hợp khi:

- Ứng dụng ở closed network không cho Internet công cộng.
- Tổ chức yêu cầu kiểm soát data residency.
- Cần kiểm soát DNS, certificates, event capture, polling endpoints.
- Cần giảm phụ thuộc dịch vụ công cộng khi test gắn với release gate.
- Nhiều tester cần tách môi trường và quản lý quyền.

**Private không tự động an toàn.** Nếu server cấu hình rộng, DNS/SMTP mở Internet hoặc polling không kiểm soát, private infrastructure vẫn có rủi ro.

Nguồn: [Deploying a private Collaborator server](https://portswigger.net/burp/documentation/collaborator/server/private).

## 28. Private Collaborator: DNS và network là phần của độ đúng kỹ thuật

Để hỗ trợ đầy đủ DNS-based detections, cần domain và DNS authority thực:

```text
Test-controlled domain: collab.test.example
Authoritative nameserver: ns1.collab.test.example
DNS NS delegation -> Collaborator nameserver
A/AAAA for event-capture / nameserver
Firewall: approved paths for DNS / HTTPS / required SMTP
Polling: client endpoint reachable via trusted TLS
```

Trong public documentation, server có thể được cài theo domain đầy đủ hoặc dùng IP-only. **IP-only/basic server** không hỗ trợ các kiểm tra cần DNS resolution theo cách hostname độc nhất, và có thể thiếu TLS certificate tin cậy.

### 28.1. Không dùng máy chủ không kiểm soát làm DNS thay thế

Việc sửa `hosts` file trên target không thay thế được wildcard/authoritative DNS cho subdomains ngẫu nhiên. Theo PortSwigger, cần cấu hình DNS phù hợp nếu muốn full Collaborator functionality. Trong môi trường nội bộ, phối hợp đội DNS/network thay vì tự chỉnh routing của ứng dụng.

### 28.2. Cổng mặc định theo docs

| Dịch vụ | Cổng mặc định |
|---|---|
| DNS | UDP 53 |
| HTTP | TCP 80 |
| HTTPS | TCP 443 |
| SMTP | TCP 25, 587 |
| SMTPS | TCP 465 |

Các cổng có thể cấu hình khác tùy server và NAT. **Không mở toàn bộ chỉ vì danh sách trên**; chỉ cho phép protocols cần cho lab và tuân theo firewall/security policy.

## 29. Vùng bảo vệ dữ liệu của private server

Khi triển khai private:

1. Tách **event capture** và **polling interface** nếu mạng yêu cầu.
2. Bảo vệ polling bằng TLS và quyền truy cập; không tắt TLS validation vô lý.
3. Giới hạn logs chứa HTTP/SMTP message bodies.
4. Thiết lập retention rõ ràng, xem data classification.
5. Quản lý certificates, DNS zones và server images như hạ tầng bảo mật.
6. Theo dõi health của authoritative DNS, HTTP, SMTP và polling.
7. Có cơ chế tránh DoS/overload khi nhiều scans chạy.
8. Xác minh cross-tenant data isolation nếu có nhiều đội dùng.
9. Không cho CI không đáng tin giữ admin credentials của collaborator server.
10. Có kế hoạch restore/rotation/audit khi server upgrade.

Burp mặc định polling qua HTTPS; tùy chọn không mã hóa tồn tại trong một số cấu hình nhưng cần **đánh giá rủi ro**, không coi là workaround mặc định.

## 30. OAST qua proxy, service mesh, WAF và DNS egress

Đường network thực có thể là:

```mermaid
flowchart TD
    A["Staging API / worker"] --> B["Outbound client library"]
    B --> C["Service mesh / HTTP proxy"]
    C --> D["Egress gateway / WAF"]
    D --> E["Approved Collaborator"]
    A --> F["Recursive DNS resolver"]
    F --> G["DNS firewall / forwarding"]
    G --> E
    H["Burp client"] -->|"TLS polling"| E
```

Nếu không biết đường đi, khó xác định false negatives và source attribution. Ví dụ:

- DNS query từ recursive resolver **không chứng minh** pod thực hiện HTTP.
- HTTP egress từ NAT IP **không xác định trực tiếp** container nguồn.
- Proxy có thể sửa User-Agent hoặc bỏ header correlation.
- Service mesh có thể deny request vì SNI/hostname không allowlisted.
- App trả `202` nhưng queue job không được worker xử lý.
- WAF/link scanner có thể kích hoạt callback trước khi backend nhận input.

**Không tắt egress policy hoặc WAF trên production để làm test “ra callback”.** Tạo route/test allowance hẹp trong lab được duyệt.

## 31. Timestamps, deduplication và retry

Có thể có nhiều interaction cho cùng payload:

```text
C01 10:00:02 DNS A query (resolver 1)
C01 10:00:03 DNS AAAA query (resolver 1)
C01 10:00:03 HTTP GET (egress gateway)
C01 10:02:09 HTTP GET (retry after worker timeout)
C01 10:03:00 DNS A query (resolver 2)
```

Đây là **một test case với nhiều sự kiện**, không mặc định là năm lỗ hổng. Các câu hỏi:

- A và AAAA queries có phải cùng một lookup phase?
- HTTP retry thuộc background job nào?
- Event có cùng payload và window?
- Một event đến từ link scanner/email gateway?
- Có cần đếm unique payloads, unique request IDs, unique business operations không?

Cách tính tốt là **số case hợp lệ có callback đúng giao thức**, kèm tổng số raw events để hỗ trợ điều tra.

## 32. Độ bao phủ OAST: phải có mẫu số kỳ vọng

Không lấy `interactions_count` làm coverage. Hãy tạo ma trận dựa trên endpoint và state mà OAST phù hợp và **được phép**.

| Case | Endpoint | Principal | Expectation | Observed |
|---|---|---|---|---|
| O01 | Lab URL preview | User A | HTTPS callback test hostname | Có DNS+HTTP |
| O02 | URL allowlist deny | User A | Không kết nối khi từ chối | Không callback + backend denied |
| O03 | Async webhook lab | User A | HTTPS sau queue | Callback trễ |
| O04 | Email sandbox | Test recipient | SMTP nếu được phê duyệt | Không thử |
| O05 | Unsupported endpoint | N/A | Không nằm trong OAST scope | N/A |
| O06 | Business route không khám phá | User B | Chưa đủ điều kiện | NOT_COVERED |

Với các case bắt buộc đã được phê duyệt, có thể tự tính:

\[
Coverage_{OAST} = \frac{\text{số case được xác minh đủ theo tiêu chí}}{\text{số case OAST bắt buộc trong inventory}}
\]

**Không cộng “không có callback” vào tử số** khi positive control không đạt hoặc app không thực sự chạy đoạn code cần kiểm thử.

## 33. CI/CD: phối hợp DAST tự động và OAST có điều kiện

Burp Suite DAST hiện hỗ trợ **CI-driven scans**: chạy Burp Scanner trong Docker theo pipeline, báo cáo về DAST server và có kết quả JUnit/Burp XML tùy cấu hình. Không nhất thiết môi trường CI chạy **Burp Suite Professional desktop** hoặc tự gọi tab Collaborator.

Khi dùng chức năng này, cần xác nhận:

- Đã có Burp Suite DAST server với quyền/entitlement phù hợp.
- API user của pipeline có quyền tối thiểu.
- Scanner image/driver đã được pin theo chính sách.
- Site/scan config có đúng URL, scope, login và Collaborator type.
- Public/private/None có đúng chính sách dữ liệu.
- Scan complete, crawler/auth coverage và out-of-band callback window được xử lý.
- Report thuộc đúng run/app build.
- Có đường đẩy kết quả/quyết định gate mà không dựa vào alerts count đơn lẻ.

Nguồn: [CI/CD integration](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd), [CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans).

### 33.1. Không sử dụng CI snippet không có quyền kiểm tra

Tránh giả định những option `--oast-host`, `--collaborator-api-token` hoặc file YAML tùy tiện là **chính thức** của mọi Burp version. Nếu đưa vào pipeline thật, lấy mẫu từ trang CI-driven scan **đúng release** và verify từ runner, thay placeholder bằng secret reference an toàn.

## 34. CI gate: ba điều kiện phải độc lập

```mermaid
flowchart TD
    A["Approved staging build + OAST authorization"] --> B["Burp/Collaborator health check"]
    B --> C{"OAST capability ready?"}
    C -- "Không" --> X["NOT_AVAILABLE / BLOCK_OR_REVIEW"]
    C -- "Có" --> D["Run scoped DAST with unique markers"]
    D --> E{"Scanner and required callbacks processed?"}
    E -- "Không" --> Y["SCAN_INCOMPLETE / REVIEW"]
    E -- "Có" --> F["Correlate interactions and safe controls"]
    F --> G{"Required OAST coverage met?"}
    G -- "Không" --> Z["COVERAGE_GAP"]
    G -- "Có" --> H["Triage verified security findings"]
    H --> I{"Unwaived risk blockers?"}
    I -- "Có" --> J["BLOCK_RELEASE"]
    I -- "Không" --> K["PASS_WITHIN_SCOPE"]
```

Phân loại tách biệt:

1. **Capability/health:** collector, polling, auth, network.
2. **Coverage:** test case/host/role/protocol được kiểm tra.
3. **Findings:** có violation thật cần sửa không?

Một scan **OAST disabled by policy** có thể được báo **NOT_APPLICABLE** nếu không bắt buộc. Nếu policy yêu cầu OAST mà Collector outage, báo `NOT_EVALUATED`; không đổi thành “0 findings”.

## 35. Bảng quyết định của release gate

| OAST required? | Collector | Tests | Findings | Quyết định |
|---|---|---|---|---|
| Không | Disabled theo policy | N/A | N/A | Tiếp tục các gates khác, công bố OAST không thuộc scope. |
| Có | Healthy | Đủ coverage | Không có blockers | Có thể PASS OAST gate. |
| Có | Healthy | Callback cho positive control không xuất hiện | Unknown | **BLOCK/REVIEW** vì path chưa chứng minh. |
| Có | Unreachable | Không đánh giá | Unknown | **BLOCK/REVIEW**, không coi là âm tính. |
| Có | Healthy | Đủ coverage | Verified critical boundary violation | **BLOCK** theo policy. |
| Có | Healthy | Một case thiếu do auth hết hạn | Không rõ | **COVERAGE_GAP**, phải chạy lại có auth hợp lệ. |
| Có | Healthy | Callback từ middleware, không phải app | FP attribution | Điều tra/reclassify, giữ audit. |
| Có | Healthy | Lab endpoint chủ đích fetch URL | Authorized interaction | Không tự ghi SSRF vulnerability. |

### 35.1. Khi có exception

Ngoại lệ bảo mật có thể tồn tại nếu policy cho phép nhưng phải **scope cụ thể, approver độc lập, owner, mitigation và TTL**. Không dùng `allow_failure: true` ở toàn bộ DAST stage để che collector/polling failures.

## 36. Báo cáo machine-readable cho một run

```yaml
# Schema minh họa NỘI BỘ; không phải Burp XML hay REST/GraphQL API.
oast_run:
  id: "OAST-008"
  app_build: "<staging-build-sha>"
  environment: "authorized-staging"
  burp:
    product: "Burp Suite Professional or DAST"
    version: "<captured-version>"
    oast_mode: "private"
    collaborator_health: "PASS"
  permissions:
    scope_id: "APPSEC-APPROVAL-008"
    allowed_protocols: ["DNS", "HTTPS"]
    allowlisted_callback: "<approved-domain>"
  tests:
    required: 4
    verified: 3
    missing: 1
  interactions:
    dns_events: 4
    http_events: 2
    smtp_events: 0
  classification:
    verified_security_findings: 0
    intended_egress: 2
    unattributed_interactions: 1
  result:
    state: "COVERAGE_GAP"
    decision: "BLOCK_OR_REVIEW"
  evidence:
    redacted_bundle: "<restricted-report-link>"
    owner: "team-appsec"
```

Các con số là ví dụ. Một callback event chỉ được map vào case khi payload/token, protocol, timeframe và source phù hợp; đừng lấy aggregate event count thay cho kiểm chứng.

## 37. Bảo vệ artifacts và dữ liệu polling

Collaborator interactions có thể chứa:

- Payload ID và tên domain nội bộ.
- HTTP method/path/headers, User-Agent, proxy details.
- SMTP envelope và nội dung email.
- DNS names chứa cấu trúc test hoặc dữ liệu đáng lẽ không được gửi.
- Timestamps/egress IP liên quan hạ tầng.
- Project/session metadata.

PortSwigger cho phép **export interactions thành CSV**, và SMTP interaction đơn lẻ có thể được xuất `.eml`. Theo tài liệu, DNS và HTTP interactions trong CSV được biểu diễn bằng **Base64** — đây là **định dạng mã hóa trình bày, không phải cơ chế bảo mật hay redaction**.

### 37.1. Checklist dữ liệu

- Không xuất nguyên email chứa reset link/token.
- Không commit Burp project file, Collaborator secret hay raw CSV vào repository.
- Redact HTTP headers, cookies và PII theo chính sách.
- Chia sẻ trong kho có ACL, mã hóa và retention ngắn.
- Gắn run ID + provenance, không sửa âm thầm evidence gốc.
- Nếu phải chia sẻ với vendor, theo quy trình pháp lý/data processing.
- Khi dùng public server, kiểm tra data-sharing policy trước.
- Không lưu callback payloads làm cache dùng lại giữa jobs.

## 38. Burp Scanner findings và manual evidence: tránh đếm trùng

Một Burp Scanner issue có thể dựa trên Collaborator interaction; đồng thời tester manual nhìn thấy callback tương tự. Cần correlate theo:

- App build/commit.
- Target URL, method, parameter.
- Payload identifier và test window.
- HTTP interaction metadata.
- Root cause/egress trust boundary.
- Rule/check ID nếu scanner có.
- Request/response gốc và backend trace.

Đừng đếm **một root cause** thành hai vulnerability tickets chỉ vì có một phát hiện tự động và một chứng cứ thủ công. Nhưng cũng không gộp **hai endpoints khác nhau** nếu chúng có authorization/data exposure khác nhau.

## 39. Khi cần SAST để kiểm tra tác động OAST

Một callback DAST là tín hiệu runtime. **Semgrep** có thể tìm code paths xử lý URL, allowlist check hoặc dataflow đến HTTP client theo ruleset, và **CodeQL** có thể giúp phân tích source-to-sink/interprocedural flow khi extractor và queries hỗ trợ. Hai nguồn này giúp trả lời:

1. Input user có thể điều khiển destination không?
2. Validation có xảy ra **trước** network call không?
3. Có path khác bypass validation không?
4. Redirect được kiểm tra lại destination thế nào?
5. Token/authorization header nào được outbound HTTP client đính kèm?
6. Có error handling/retry làm phát sinh callback ngoài dự kiến?
7. Network client có cấu hình egress/proxy/timeout nào?
8. Tầng nào chịu trách nhiệm kiểm tra host/scheme/port/IP resolution?

**SAST finding chưa chắc exploit thực tế**, và **Burp OAST callback chưa chắc có policy violation**. Correlate source evidence với runtime trace trong staging; không khẳng định lỗ hổng chỉ vì có mã `HttpClient`.

## 40. Báo cáo một finding OAST có giá trị

Một finding nên có:

| Trường | Mục đích |
|---|---|
| Title | Loại vấn đề và trust boundary cụ thể. |
| Target & build | Endpoint/role/staging/commit đã kiểm thử. |
| Scope authorization | Phê duyệt nào cho callback host và protocol. |
| Input location | Request parameter/header/body field liên quan. |
| Unique payload/ref | ID để truy vết, không chứa dữ liệu nhạy. |
| Interaction evidence | DNS/HTTP/SMTP messages đã redact. |
| Attribution | Worker/service/gateway nào tạo outbound request. |
| Impact | Vi phạm policy và rủi ro thực tế, không suy diễn rộng. |
| Negative/positive controls | Loại trừ app/collector outage/false attribution. |
| Remediation | Fix theo root cause, egress controls, logging. |
| Verification | Retest trên build mới, expected no unauthorized callback. |
| Limitations | Những protocol/scope/state không kiểm tra. |

### 40.1. Ví dụ mô tả kết luận chặt chẽ

**Chưa đủ:** “Gửi hostname Collaborator thấy DNS. SSRF Critical.”

**Tốt hơn:** “Tài khoản thử A gửi URL kiểm thử tới endpoint preview trong staging. Có truy vấn DNS cho token C01; chưa quan sát HTTP và chưa xác định resolver nào kích hoạt. Việc phân giải domain có thể nằm trong bước validation hợp lệ. Cần đối chiếu worker logs và policy egress, **chưa chấm severity SSRF**.”

**Khi đã xác minh:** “Từ log worker và unique HTTPS callback, endpoint đã kết nối tới receiver dù policy chỉ cho phép các host đã đăng ký. Không có credential/PII gửi đi. Root cause là thiếu kiểm tra allowlist ở bước xử lý URL của worker; cần sửa và test hồi quy.”

## 41. Tình huống A — DNS callback nhưng không có HTTP

### 41.1. Bối cảnh

Endpoint staging nhận URL test. Burp ghi DNS A/AAAA queries cho đúng payload nhưng không nhận HTTP. Backend logs cho thấy URL checker phân giải hostname rồi từ chối đích ngoài allowlist trước fetch.

### 41.2. Phân tích

- DNS callback **có thật**, không nên bỏ qua như “Burp lỗi”.
- Nhưng đây là **validation/egress boundary có thể đang hoạt động đúng**.
- Không khẳng định HTTP SSRF hoặc đọc được dữ liệu.
- Kiểm tra việc DNS lookup itself có được phép trong policy và có leak thông tin qua query không.
- Kết quả tạm: `DNS_INTERACTION_OBSERVED / NO_HTTP_FETCH_VERIFIED`.
- Regression: với hostname thuộc allowlist, expected fetch; ngoài allowlist, expected deny.

## 42. Tình huống B — Callback đến từ link scanner

### 42.1. Bối cảnh

Tester gửi test marker trong header được chuyển qua gateway. Một email/link protection appliance mở hostname trước khi request tới app. Collaborator có HTTP event, nhưng app logs không có job tương ứng.

### 42.2. Hướng xử lý

1. So timestamp với gateway logs.
2. So proxy/network source IP; không lấy IP làm bằng chứng duy nhất.
3. Gửi negative control qua đường không kích hoạt app code (trong lab).
4. Kiểm tra link scanner có được phép đọc marker không.
5. Chỉ coi app-controlled SSRF khi có correlation tới backend handler/worker.
6. Cập nhật finding `SOURCE_UNATTRIBUTED` hoặc `MIDDLEWARE_PREFETCH` khi có chứng cứ.
7. Không tắt security appliance production để “cho callback từ app”.

## 43. Tình huống C — Callback trễ do queue retry

API trả 202 và job background chậm. Tester poll ngay 20 giây, không thấy gì và báo “an toàn”. Ba phút sau Collaborator nhận DNS+HTTPS từ worker.

**Bài học:** OAST âm tính tại thời điểm ngắn không có giá trị nếu processing window chưa kết thúc. Cần ghi `jobId`, queue SLA và deadline, sau đó poll đủ thời hạn; khi callback đến muộn, gắn nó vào đúng run/case chứ không mở ticket trùng.

Một callback lặp do retry **không chứng minh thêm lỗ hổng mới**; đọc logs về số lần thực hiện và idempotency.

## 44. Tình huống D — Public Collaborator bị chặn bởi egress policy

Burp health check của client đạt, payload đúng và app xử lý input; không có interactions. Network team xác nhận staging chỉ cho DNS tới internal resolver và HTTPS tới allowlist, không cho domain Collaborator công cộng.

**Phân loại đúng:** `OAST_CHANNEL_UNAVAILABLE_FROM_TARGET`. Nếu policy cho phép, triển khai **private Collaborator** trên domain approved; nếu không, dùng telemetry nội bộ/test harness thay thế. **Không gỡ firewall để tạo callback hoặc coi no events là an toàn**.

## 45. Bài thực hành A — đọc dữ liệu tương tác

Cho các quan sát giả:

| Case | Lưu lượng | Tác nhân | Yêu cầu |
|---|---|---|---|
| A01 | DNS A/AAAA token C01 | Resolver chưa xác minh | Có kết luận HTTP SSRF không? |
| A02 | DNS+HTTPS C02 | Worker đã xác minh qua trace | Có vi phạm policy không? |
| A03 | HTTP C03 đến từ email link scanner | Gateway logs | Phân loại FP attribution? |
| A04 | Không callback C04, client health check fail | Unknown | Có thể kết luận negative không? |
| A05 | SMTP C05 chứa test email synthetic | Mail sandbox | Có phải header injection? |
| A06 | HTTP C06 sau queue 4 phút | Background job | Có ghi nhận ngoài window 20s không? |
| A07 | Ba HTTP callbacks cùng token C07 | Retry worker | Đếm mấy findings? |
| A08 | DNS-only C08 với allowlist deny | URL validator | Vi phạm gì đã chứng minh? |

### 45.1. Đáp án định hướng

- A01: chưa; DNS-only xác nhận resolution.
- A02: cần đối chiếu allowance, role, data và impact; outbound request không tự là vulnerability.
- A03: middleware prefetch; không gán source app sai.
- A04: channel failure; `INCONCLUSIVE`.
- A05: email được cho phép chưa phải header injection.
- A06: update case theo SLA/window; không chốt sớm.
- A07: một case có retries, deduplicate theo root cause.
- A08: có thể là validation hợp lệ; ghi đúng DNS evidence.

## 46. Bài thực hành B — thiết kế phép thử có kiểm soát

Một lab có `POST /api/v1/lab/url-preview` trả 202 và worker có thể fetch URL. Đội cho phép callback tới private Collaborator qua DNS+HTTPS.

**Nhiệm vụ:**

1. Viết hai ranh giới scope (target và callback destination).
2. Chọn edition/version có Collaborator manual hoặc automated được hỗ trợ.
3. Tạo positive control để chứng minh worker fetch URL hợp lệ.
4. Tạo negative control khi URL ngoài allowlist bị từ chối.
5. Lập test ledger với token Burp độc nhất cho mỗi case.
6. Ghi request ID, user alias, build SHA và expected response.
7. Định thời gian poll theo queue SLA.
8. Chọn bằng chứng xác định nguồn egress.
9. Viết cách xử lý no callback khi health check fail.
10. Viết regression assertion sau khi sửa allowlist.

### 46.1. Mẫu đáp án

```yaml
# Test design record minh họa; không phải Burp config.
lab:
  run: OAST-008-LAB
  target: "https://staging.example.test/api/v1/lab/url-preview"
  caller: "user-A-test"
  collaborator: "approved-private-receiver"
  case_positive:
    input_url: "<burp-generated-token-on-allowed-test-host>"
    expect: "worker HTTPS callback after queue"
  case_negative:
    input_url: "<burp-generated-token-on-denied-test-host>"
    expect: "policy deny, no app-originated callback"
  evidence:
    - "Burp interaction IDs"
    - "worker correlation logs"
    - "staging build SHA"
  safety:
    - "synthetic-only"
    - "no internal or metadata URL"
    - "no production run"
```

Đề bài không yêu cầu bypass allowlist; negative control được xác minh bằng **response policy + logs** chứ không chỉ absence of callback.

## 47. Bài thực hành C — xử lý quyền riêng tư và collector lỗi

Một tổ chức đang dùng public Collaborator mặc định. Quy định nội bộ mới yêu cầu mọi callback metadata nằm trong mạng quản lý. Một số developers đề xuất tắt Collaborator nhưng vẫn giữ scan status “passed”; nhóm khác đề xuất mở egress production không giới hạn.

Hãy trả lời:

1. Vì sao hai lựa chọn đều không đáp ứng nếu OAST coverage là bắt buộc?
2. Thiết kế private Collaborator cần DNS authority, event-capture và polling ra sao?
3. Cần kiểm soát HTTP/SMTP nội dung gì?
4. Tại sao IP-only setup không hỗ trợ đầy đủ DNS-based detection?
5. Nếu public bị chặn, trạng thái run hiện tại là gì?
6. Cần health check nào ở client và target?
7. Cách chuyển sang private mà không làm lộ payload secrets?
8. Ai chịu trách nhiệm vận hành, patch và incident response?
9. Kế hoạch regression sau đổi receiver?
10. Khi nào được công bố OAST là `NOT_APPLICABLE`?

**Gợi ý:** Nếu OAST là requirement, phải có collector được cấp phép/kiểm chứng hoặc quy trình chấp nhận giới hạn riêng. Không mở production egress tùy tiện; không tự viết kết quả PASS khi collector bị disable.

## 48. Bài thực hành D — thiết kế quality gate trong CI

Giả sử DAST có 12 OAST cases bắt buộc; 9 cases đạt, 1 case thiếu auth, 1 case target egress bị chặn, 1 case receiver polling timeout. Burp Scanner không báo issue High.

**Câu hỏi:**

1. Đã đủ 12/12 OAST coverage chưa?
2. Vì sao 0 High không làm gate PASS?
3. Từng case thiếu thuộc health, coverage hay finding triage?
4. Nên re-run vào thời điểm nào và bằng marker nào?
5. Cách chống callback từ run trước?
6. Có cần regression với positive control trước retry không?
7. DAST API scan của Burp và SAST Semgrep/CodeQL có thay OAST không?
8. Viết trạng thái tổng hợp và release decision.

### 48.1. Đáp án

\[
Coverage_{verified}=9/12=75\%.
\]

Trạng thái là `REQUIRED_COVERAGE_MISSING`, trong đó có `AUTH_NOT_READY`, `TARGET_EGRESS_NOT_AVAILABLE` và `POLLING_UNAVAILABLE`. Không thể kết luận an toàn/đủ coverage; cần sửa nguyên nhân và tái kiểm với **payload mới**, correlation mới, positive controls. Nếu chính sách yêu cầu tất cả 12 cases, quyết định là **BLOCK/REVIEW**; không ghi `0 High = PASS`.

## 49. Checklist trước khi tin một kết quả OAST

| Nhóm | Câu hỏi nghiệm thu |
|---|---|
| **Authorization** | Có phê duyệt rõ target, receiver, protocol, thời gian? |
| **Product** | Edition/version thực tế hỗ trợ Collaborator/check cần dùng? |
| **Receiver mode** | Public/private/disabled đúng data governance? |
| **DNS/private setup** | Authoritative DNS/NS/A/AAAA và wildcard resolution đúng? |
| **TLS/polling** | Client có polling qua TLS và lấy lại interactions? |
| **Egress** | Target/worker được phép kết nối receiver theo policy? |
| **Health check** | Cả client channel và target positive control đã kiểm thử? |
| **Scope** | Không thử internal, loopback, metadata hay production ngoài phép? |
| **Synthetic data** | Không đưa PII, token, file content vào callbacks? |
| **Unique tokens** | Mỗi case/run dùng Burp-generated payload riêng? |
| **Time window** | Queue SLA, poll interval, retries và deadline có rõ? |
| **Auth state** | User/role còn hợp lệ khi background job chạy? |
| **Origin** | App worker hay DNS resolver/proxy/link scanner tạo interaction? |
| **Protocols** | DNS-only, HTTP(S), SMTP được phân loại chính xác? |
| **Evidence** | Burp interaction ID, request ID, app logs, build SHA khớp? |
| **Controls** | Có positive/negative controls với expected protocol? |
| **Deduplication** | Events retry không biến thành findings trùng? |
| **False negatives** | DNS cache, firewall, proxy, server outage, missed window được xét? |
| **False positives** | Middleware/prefetcher attribution đã loại trừ? |
| **Finding severity** | Có policy violation và impact, không chỉ callback? |
| **CI health** | Collector/polling failure không bị đổi thành 0 alerts PASS? |
| **Artifacts** | CSV/Base64/email/logs đã redact, ACL/retention phù hợp? |
| **Remediation** | URL allowlist, redirects, egress, permissions được sửa ở root cause? |
| **SAST complement** | CodeQL/Semgrep giúp kiểm tra source flow nhưng không thay runtime evidence? |
| **Retest** | Payload mới, app build mới, cùng controls và regression assertions? |
| **Documentation** | Limitations và owner/deadline cho gaps được ghi? |

## 50. Nguồn chính thức và kiểm chứng phiên bản

| Nguồn | Cần đối chiếu khi triển khai |
|---|---|
| [Burp Collaborator overview](https://portswigger.net/burp/documentation/collaborator) | Nguyên lý OAST và Burp Suite Professional/DAST. |
| [Desktop Collaborator tool](https://portswigger.net/burp/documentation/desktop/tools/collaborator) | Generate payload, Poll now, interaction filtering/export và Intruder. |
| [Getting started with Collaborator](https://portswigger.net/burp/documentation/desktop/tools/collaborator/getting-started) | Quy trình thử thủ công trên lab có quyền. |
| [Collaborator server](https://portswigger.net/burp/documentation/collaborator/server) | DNS, HTTP(S), SMTP, public/private/disabled. |
| [Typical uses](https://portswigger.net/burp/documentation/collaborator/uses) | Các nhóm external interactions và giới hạn suy luận. |
| [Collaborator data security](https://portswigger.net/burp/documentation/collaborator/server/security) | Data retrieval, token isolation, public SMTP/email risk. |
| [Collaborator project settings](https://portswigger.net/burp/documentation/desktop/settings/project/collaborator) | Public/private/disabled, health check, TLS polling. |
| [Deploy private Collaborator](https://portswigger.net/burp/documentation/collaborator/server/private) | Domain, DNS, ports/firewall, closed network. |
| [Private server configuration](https://portswigger.net/burp/documentation/collaborator/server/private/configuring) | TLS, polling interface, retention/message limits. |
| [Burp Suite DAST custom scan config](https://portswigger.net/burp/documentation/dast/user-guide/reference/custom-scan-config-settings) | Collaborator type trong DAST. |
| [Burp Suite DAST CI/CD integration](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd) | CI-driven scans và các phương án tích hợp. |
| [CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans) | Docker scanner, config YAML, JUnit/Burp XML. |
| [DAST API overview](https://portswigger.net/burp/documentation/dast/user-guide/api-documentation) | GraphQL/REST, roles, API users và automation. |

Mọi tên nút, cấu hình và tên sản phẩm cần kiểm tra với **version/edition đã triển khai**; các ví dụ ở đây chỉ để học và thiết kế phép thử trên lab, không có nghĩa đã kích hoạt một callback thật.

## 51. Tổng kết

**Tương tác ngoài băng là một nguồn bằng chứng bổ sung cho DAST, không phải lối tắt để kết luận có lỗ hổng.** Burp Collaborator cho phép phát hiện DNS, HTTP(S), SMTP interactions mà HTTP response gốc không thể hiện. Tuy nhiên **DNS-only không chứng minh HTTP fetch**, **HTTP callback chưa chứng minh vi phạm trust boundary**, và **không có callback không chứng minh an toàn** nếu client polling, target DNS/egress, auth hoặc background job chưa được kiểm chứng.

Một phép thử OAST đáng tin cần: **(1)** hai phạm vi được phê duyệt (target và callback destination), **(2)** marker độc nhất không chứa dữ liệu nhạy cùng health check/positive control, **(3)** correlation với logs và negative controls để loại trừ proxy/link scanner/retry, **(4)** impact/risk triage theo chính sách, và **(5)** kết quả CI tách capability, coverage và findings.

Trong module **DEVSECOPS_SAST_DAST**, dùng **Burp Suite** hoặc **ZAP** để quan sát ứng dụng đang chạy, kết hợp **Semgrep và CodeQL** để xem dữ liệu người dùng tới network client trong source khi queries/ruleset hỗ trợ. Với OAST, chỉ coi **PASS trong phạm vi đã kiểm chứng** là kết quả có giá trị; collector outage, thiếu quyền, callback ngoài scope, thiếu role/endpoint hoặc timeout cần được báo đúng giới hạn, không biến thành “0 High = an toàn”.
