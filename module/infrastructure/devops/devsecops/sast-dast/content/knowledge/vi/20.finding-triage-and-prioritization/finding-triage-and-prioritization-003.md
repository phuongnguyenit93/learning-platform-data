# Đánh giá mức phơi nhiễm, khả năng tiếp cận và điều kiện khai thác

## 1. Khi một cảnh báo Critical chưa chắc là rủi ro cần xử lý đầu tiên

Một nhóm phát triển nhận ba kết quả trong cùng bản triển khai staging. Semgrep báo đường dữ liệu không tin cậy tới thao tác truy vấn SQL ở một worker chỉ chạy khi nhập dữ liệu từ đối tác. CodeQL cảnh báo thiếu kiểm tra quyền khi tra cứu đơn hàng bằng ID trên một API công khai. ZAP tìm thấy header bảo vệ còn thiếu trên response của trang đăng nhập; đồng thời một phép thử tài khoản A/B có kiểm soát xác nhận người dùng B đọc được đơn của A.

Nếu chỉ sắp xếp theo nhãn `Critical/High/Medium` của từng công cụ, nhóm có thể sửa sai thứ tự hoặc đóng nhầm một cảnh báo đáng quan tâm vì “chưa tái hiện được”. Muốn quyết định chính xác cần trả lời:

- **Mức phơi nhiễm (exposure):** thành phần có mặt ở môi trường nào, lộ qua mạng hoặc bề mặt dữ liệu nào, ai có thể tương tác?
- **Khả năng tiếp cận (reachability):** từ vị trí và quyền của tác nhân, request/đầu vào có thực sự đến được **đường mã nguồn hoặc tài nguyên bị ảnh hưởng** không?
- **Điều kiện khai thác (exploitation prerequisites):** muốn gây ra tác động trái chính sách còn cần quyền, trạng thái, dữ liệu, thao tác của người khác hoặc điều kiện kỹ thuật nào?
- **Tác động và độ tin cậy:** nếu điều kiện đủ, mức mất bí mật/toàn vẹn/sẵn sàng là gì và chứng cứ đã xác minh đến đâu?

Bài học thuộc chương **Phân loại và ưu tiên** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt **SAST** với **DAST**, sử dụng công cụ như **Semgrep, CodeQL, OWASP ZAP**, đọc và xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Trong bài này, mục tiêu không phải “đoán điểm rủi ro” mà là **lập một đánh giá có căn cứ, nêu rõ giả định và thay đổi được khi bằng chứng mới xuất hiện**.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt exposure, network reachability, route reachability, code-path reachability, exploitability, impact và confidence.
2. Lập sơ đồ trust boundary từ tác nhân đến API/gateway/worker và điểm dễ bị tổn thương.
3. Dùng SAST, DAST, configuration inventory và logs để đánh giá đường thực thi mà không suy diễn từ một mã HTTP.
4. Liệt kê **điều kiện cần**, **điều kiện đã được chứng minh**, **điều kiện chưa rõ** và **biện pháp giảm thiểu độc lập**.
5. Xác minh an toàn trên staging bằng tài khoản/fixture test, positive controls, negative controls và request ID.
6. Xếp thứ tự ưu tiên theo tác động, mức phơi nhiễm, bằng chứng và thời gian có thể bị ảnh hưởng, không đánh đồng severity scanner với quyết định remediation.
7. Ghi nhận false positive, false negative, not covered, risk accepted và residual risk đúng nghĩa.
8. Thiết lập cơ chế đánh giá lại khi route, WAF, feature flag, quyền, dependency hoặc bản triển khai thay đổi.

## 2. Sáu khái niệm phải được tách riêng

| Khái niệm | Câu hỏi chính | Ví dụ | Không đồng nghĩa |
|---|---|---|---|
| **Exposure — phơi nhiễm** | Bề mặt bị ảnh hưởng có thể được tiếp xúc từ khu vực nào và bởi loại tác nhân nào? | API qua Internet, API chỉ qua VPN hoặc worker nội bộ. | Không chứng minh lỗ hổng có thể được kích hoạt. |
| **Network reachability** | Có đường mạng/DNS/TLS đến điểm vào phù hợp không? | Kết nối đến gateway staging qua 443. | Không chứng minh backend handler nhận request. |
| **Route/handler reachability** | Có thể gọi đúng method/route và đi qua auth/gateway tới handler không? | `GET /orders/{id}` trả JSON từ service. | Không chắc nhánh code lỗi đã chạy. |
| **Code/data-flow reachability** | Dữ liệu hoặc lời gọi có thể đến sink/nhánh dễ bị tổn thương không? | Input qua controller → service → SQL sink. | Chưa đủ chứng minh có hành vi khai thác thành công. |
| **Exploitability** | Tác nhân có thể thỏa các điều kiện và tạo tác động trái policy không? | Customer B dùng ID fixture A và nhận dữ liệu A. | Không tự xác định toàn bộ mức thiệt hại. |
| **Impact** | Hậu quả nếu khai thác thành công? | Lộ hồ sơ đa tenant, sửa giao dịch, gián đoạn service. | Không phải khả năng xảy ra hay số lần bị tấn công. |

**Độ tin cậy của kết luận (confidence)** là thuộc tính riêng của **bằng chứng**, không phải một loại tác động. Một lỗ hổng chưa được test do scanner không có quyền **không tự trở thành low risk**; nó cần nhãn chưa đủ bằng chứng cùng kế hoạch kiểm tra.

### 2.1. “Reachable” cũng có nhiều mức

```mermaid
flowchart TD
    A["Tác nhân từ vị trí đã xác định"] --> B{"DNS, route, port, TLS?"}
    B -- "Không" --> Z1["Không reach được qua đường đang xét"]
    B -- "Có" --> C{"Gateway/WAF/auth cho qua?"}
    C -- "Không" --> Z2["Đã tới edge; chưa tới handler"]
    C -- "Có" --> D{"Method/handler/feature flag được kích hoạt?"}
    D -- "Không" --> Z3["Không tới code path trong điều kiện này"]
    D -- "Có" --> E{"Input/operation đến nhánh hoặc sink bị cảnh báo?"}
    E -- "Không" --> Z4["Handler reached, sink chưa reached"]
    E -- "Có" --> F{"Điều kiện khai thác đã thỏa?"}
    F -- "Không hoặc chưa rõ" --> Z5["Cần đánh giá prerequisites"]
    F -- "Có" --> G["Đánh giá tác động và bằng chứng vi phạm policy"]
```

Một lần kiểm tra có thể chỉ chứng minh reachability ở mức **edge**, không phải **sink**. Khi báo cáo, hãy chỉ rõ mức nào được xác nhận và mức nào còn giả định.

## 3. Bối cảnh đánh giá: môi trường, bản build và tác nhân

### 3.1. Khóa ngữ cảnh của một finding

Cùng một đoạn code có thể có mức phơi nhiễm khác nhau khi chạy ở local, staging và production. Hồ sơ tối thiểu:

```text
Finding: AUTHZ-ORDER-017
Build/commit: orders-demo-17
Environment: staging / production
Entrypoint: https://staging.example.test/api/v1/orders/{id}
Service/route: gateway -> orders-service -> getOrder
Actor: unauthenticated / customer / staff / service identity
Asset: Order, tenant-bound
Finding type: object authorization
Policy: caller can view own orders only
Evidence timestamp: 2026-12-07T00:00:00Z (illustrative)
```

Mốc thời gian và build ở đây là **dữ liệu giả minh họa**, không phải thông tin đã xác minh về một hệ thống thật.

### 3.2. Những câu hỏi nền tảng

1. **Môi trường nào thực sự chịu ảnh hưởng?** Source chứa mã lỗi có ở production image không? Có config/profile khác?
2. **Tác nhân là ai?** Người ngoài Internet, khách hàng đăng nhập, người có VPN, đối tác tích hợp, nhân viên, job/service identity?
3. **Quyền khởi đầu của tác nhân?** Không cần tài khoản, tự đăng ký được, cần approval, cần admin hay credential bên thứ ba?
4. **Tài sản nào ở phía sau?** Dữ liệu khách hàng, secret, chức năng giao dịch, worker có quyền IAM cao, hệ thống quản trị?
5. **Điểm vào được bảo vệ ở những tầng nào?** CDN/WAF, gateway, mTLS, network policy, authentication, authorization, egress?
6. **Nhánh code có điều kiện gì?** Feature flag, loại file, queue event, trạng thái nghiệp vụ, phiên bản dependency, cấu hình parser?

Một kết quả triage thiếu build hoặc điểm vào có thể dẫn tới quyết định sai: ví dụ báo “không phơi nhiễm” từ staging khi production lại có một gateway public khác.

## 4. Xây bản đồ phơi nhiễm theo trust boundary

### 4.1. Các vùng truy cập thường gặp

| Vùng | Ví dụ | Điều cần xác minh |
|---|---|---|
| Public Internet | API công khai qua CDN/gateway | DNS, TLS, host/port, auth, route, rate limit và WAF policy đang áp. |
| Partner network | API chỉ cho đối tác có mTLS và allowlist | Ai được cấp cert/địa chỉ nguồn; partner có thể chuyển tiếp đầu vào người dùng không? |
| VPN/corporate network | Admin console chỉ từ mạng doanh nghiệp | VPN membership, MFA, split tunnel, public bypass và quyền thực của tài khoản. |
| Private VPC/Kubernetes | Service-to-service endpoint | Namespace/network policy, IAM, service identity và khả năng service khác gọi tới. |
| Batch/queue worker | Không có HTTP public entrypoint | Ai có thể gửi message/file/job để worker xử lý? |
| Client asset | JavaScript bundle/source map/public object storage | Tệp có thể tải bởi ai, chứa bí mật hay chỉ mã công khai? |
| Logs/telemetry | APM, log aggregation, object storage report | Ai có quyền xem, retention, dữ liệu nhạy cảm, downstream sharing? |

**“Chỉ nội bộ” không có nghĩa “không có rủi ro”.** Một dịch vụ nội bộ có thể xử lý dữ liệu từ Internet thông qua API khác hoặc queue; một tài khoản nhân viên bị lộ có thể tác động đến nó. Phải xác định **đường dữ liệu** lẫn **đường kết nối trực tiếp**.

### 4.2. Vẽ đường từ actor đến tài sản

```mermaid
flowchart LR
    U["Khách hàng / đối tác / nhân viên"] --> C["CDN + WAF"]
    C --> G["API Gateway + Authentication"]
    G --> S["Orders Service + Authorization"]
    S --> D[("Database tenant-bound")]
    G --> Q["Queue: import jobs"]
    Q --> W["Worker + privileged client"]
    W --> X["Remote endpoint / internal dependency"]
    V["VPN staff"] --> A["Admin gateway"]
    A --> S
```

Đối với một cảnh báo trong worker, hỏi: **ai có thể đưa dữ liệu vào queue**, không chỉ “worker có public IP không?”. Với một cảnh báo trên API, xác minh thực tế route tới **đúng service và đúng nhánh**.

### 4.3. Exposure thay đổi theo thời gian

Exposure là trạng thái triển khai, có thể đổi khi:

- Thêm route gateway hoặc tắt/bật feature flag.
- Mở một subnet/VPN hoặc sửa security group/network policy.
- Deploy phiên bản mới có controller hoặc thư viện khác.
- Thay đổi public DNS, CDN, reverse proxy hoặc WAF rule.
- Phát hành container/worker mới sử dụng cùng queue.
- Chuyển dữ liệu từ staging lên production hoặc bật tích hợp đối tác.

Nên lưu **bằng chứng thời điểm đánh giá** và trigger kiểm tra lại khi bề mặt thay đổi.

## 5. Phơi nhiễm dữ liệu khác với phơi nhiễm endpoint

Một API public không tự đồng nghĩa dữ liệu nhạy cảm được phơi ra. Ngược lại, một endpoint private hoặc log chỉ có một nhóm nhỏ truy cập vẫn có thể chứa credential rất nhạy cảm.

| Bề mặt | Điểm cần phân tích |
|---|---|
| Endpoint công khai chỉ đọc catalog | Có thể là tính năng hợp pháp; impact nếu lỗi thấp hơn dữ liệu tài khoản, nhưng vẫn có injection/rate limit risk. |
| API quản lý tài khoản có authentication | Internet-facing nhưng principal phải đăng nhập; cần xét account creation và scope. |
| Response API có field bí mật | Phơi dữ liệu nếu người nhận không được phép xem, dù route/auth hoạt động. |
| Debug route chỉ từ VPN | Mức phơi nhiễm mạng hẹp hơn Internet; tác động vẫn có thể lớn nếu trả credential/config. |
| Secret trong log | Phải xét viewer của log, export tới vendor, retention và quyền downstream. |
| Static asset chứa private key | Nếu browser có thể tải, bí mật đã vượt trust boundary; không cần truy cập backend route. |
| Worker chỉ chạy theo scheduled job | Phơi nhiễm qua đầu vào/job author/queue permissions; không đánh giá chỉ bằng URL. |

Một phép phân loại tốt tách **bề mặt tiếp cận** khỏi **tài sản và quyền được bộc lộ**.

## 6. Kiểm chứng network và route reachability đúng cách

### 6.1. Một chuỗi HTTP có thể bị chặn ở nhiều nơi

```text
Client → DNS → TCP/TLS → CDN/WAF → API Gateway → Auth
       → Route handler → Business branch → Vulnerable operation
```

| Quan sát | Kết luận có thể hỗ trợ | Điều chưa được chứng minh |
|---|---|---|
| DNS không phân giải từ runner | Runner chưa có route DNS phù hợp. | Dịch vụ không tồn tại hoặc không ai khác reach được. |
| TCP timeout | Đường mạng từ vị trí scanner thất bại. | Không có đường nào từ khu vực tác nhân khác. |
| `302` tới login | Request đã đến lớp điều hướng/login. | Đã đến protected handler. |
| `401` | Không có/không hợp lệ auth theo tầng trả. | Object authorization đã được kiểm tra. |
| `403` từ WAF | WAF chặn request ở edge. | Backend có an toàn trước input tương đương. |
| `404` | Route/object không tìm thấy hoặc được ẩn theo policy. | Code bị ảnh hưởng chắc chắn không deploy. |
| `200 text/html` | Có response HTML, có thể SPA fallback. | JSON API hoặc code path mục tiêu đã chạy. |
| `200 application/json` | Có response JSON. | Dữ liệu đúng quyền, nhánh sink đã tới hoặc không có side effect. |
| `429` | Rate limit/bot policy đang can thiệp. | Không tồn tại lỗ hổng hoặc scanner có quyền vượt rate limit. |
| `502/504` | Lỗi kết nối upstream hoặc timeout. | Nguyên nhân nằm ở code path bị báo. |

Phân biệt **network reachable**, **gateway reachable**, **handler reached** và **vulnerable branch executed** giúp tránh đóng finding sai chỉ từ status.

### 6.2. Một smoke test an toàn

Trong staging đã cấp phép, có thể dùng một URL đọc không gây side effect và kiểm tra **kết nối**, không dùng payload tấn công:

```bash
# Chỉ trên staging và endpoint đọc nằm trong scope.
# TEST_TOKEN_A là token thử nghiệm lấy từ secret manager/test harness.
curl --silent --show-error \
  --header "Authorization: Bearer $TEST_TOKEN_A" \
  --header "Accept: application/json" \
  --header "X-Request-ID: lab-exposure-003" \
  "https://staging.example.test/api/v1/orders/ORD-A-17"
```

Nếu test trả `200` JSON đúng chủ sở hữu và service trace xác nhận handler, có bằng chứng **đường GET này reachable bằng User A**. Nó **không tự chứng minh** một finding injection, BOLA hay mọi nhánh của API đều reachable.

Không ghi raw token/cookie vào log hoặc ticket. Không gọi endpoint ngoài scope hoặc thay ID khách hàng thật để đánh giá reachability.

### 6.3. Đối chiếu ba điểm quan sát

- **ZAP/Browser:** request và response mà client nhìn thấy.
- **Gateway/WAF:** route, challenge, block/rate limit, upstream target và request ID.
- **Service/application:** handler thực sự chạy, principal được giải mã đúng và nhánh logic quan tâm được vào.

Khi ba nguồn mâu thuẫn, ưu tiên làm rõ **origin của response** trước khi đánh giá nguy cơ.

## 7. Code-path reachability: SAST báo đường đi nào?

SAST có thể thấy một sink đáng nghi trong source, nhưng triage còn cần xác định có đường chạy hợp lệ đến sink đó từ **input do tác nhân kiểm soát** hay không.

### 7.1. Minh họa source-to-sink với Java/Spring

```java
@RestController
class OrdersSearchController {
    private final JdbcTemplate jdbc;

    OrdersSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/v1/orders/search")
    List<Map<String, Object>> search(@RequestParam String keyword) {
        // CỐ Ý KHÔNG AN TOÀN: nối input trực tiếp vào câu SQL.
        String sql = "SELECT id FROM orders WHERE title = '" + keyword + "'";
        return jdbc.queryForList(sql);
    }
}
```

Từ code minh họa, một SAST finding có thể chỉ ra:

```text
@ReqParam keyword    [untrusted source]
       |
       v
String concatenation [propagation]
       |
       v
JdbcTemplate query   [SQL sink]
```

Nhưng trước khi ưu tiên, cần xác minh:

1. Controller có nằm trong **artifact đang deploy** không?
2. Route có được gateway expose và bị giới hạn role/tenant/feature flag nào?
3. Input `keyword` có đi đến đoạn tạo SQL trong điều kiện bình thường không?
4. Có service/policy ở giữa mà đoạn code rút gọn không thể hiện không?
5. DB user có quyền gì, dữ liệu nào có thể bị ảnh hưởng?
6. Có WAF/query guard hoặc network boundary nào chặn đường request từ tác nhân đã xét?
7. Kết quả Semgrep/CodeQL có thực sự theo được source → sink hay chỉ pattern tên hàm?

**Sửa gốc** bằng parameterized query và authorization phù hợp vẫn là lựa chọn bền vững hơn việc chỉ trông cậy vào WAF. Một đường mạng bị chặn ở staging không chứng minh code này vô hại khi route được bật ở môi trường khác.

### 7.2. Bảng code reachability

| Câu hỏi | Bằng chứng ưu tiên |
|---|---|
| Code tồn tại trong repository? | Source path, commit, rule/query và build scope. |
| Code có trong build đang chạy? | Build manifest/image digest, dependency tree, bytecode/artifact mapping phù hợp. |
| Function có thể được gọi? | Controller mapping, call graph, job handler, event consumers, feature flags. |
| Input do actor kiểm soát? | Taint/path trace, API contract và test input nguồn. |
| Input có qua kiểm tra/chuẩn hóa? | Validator implementation, unit corpus, service policy. |
| Sink có thực thi trong workflow? | Service trace, test harness có instrumentation hoặc bằng chứng runtime phù hợp. |
| Sink có quyền/tác động gì? | DB role, IAM, resource scope, outbound egress và object access. |

Một phương thức trong thư viện vulnerable **không tự được gọi chỉ vì thư viện có trong dependency graph**. Ngược lại, thiếu bằng chứng gọi phương thức chưa đủ để đóng finding nếu tracing/inventory chưa bao phủ worker hoặc build phù hợp.

## 8. Reachability của dependency và mã bên thứ ba

Một CVE trong dependency có thể ảnh hưởng khác nhau tùy:

- Phiên bản thực tế được đóng gói và được nạp khi runtime.
- Class/module/function bị ảnh hưởng có được sử dụng không.
- Input do tác nhân bên ngoài có thể đi tới chức năng vulnerable không.
- Cấu hình bật/tắt tính năng, kiểu parser, protocol hoặc decoder.
- Quyền của process khi chức năng chạy.
- Dependency chỉ phục vụ build/test hay cũng xuất hiện ở runtime.
- Network/identity boundary giữa input source và package.

### 8.1. Bốn trạng thái để theo dõi

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PRESENT_ONLY** | Package/version có mặt, chưa biết affected function chạy hay không. | Đối chiếu advisory, artifact và cách sử dụng. |
| **FUNCTION_USED** | Ứng dụng có gọi chức năng được nhắc tới. | Xác minh input và preconditions. |
| **ATTACKER_INPUT_REACHES** | Đã chứng minh input không tin cậy có thể tới affected function. | Ưu tiên review và kiểm thử an toàn theo chính sách. |
| **IMPACT_VERIFIED** | Có bằng chứng hành vi trái chính sách trong lab. | Xử lý theo tác động và phạm vi đã xác minh. |

Đây là **nhãn nội bộ minh họa**, không phải trạng thái tiêu chuẩn của mọi scanner/SBOM. Kết quả “not reachable” từ một công cụ phân tích call graph có thể thiếu dynamic dispatch, reflection, deserialization, plugin loading hoặc các ngôn ngữ khác. Vì vậy, ghi **độ tin cậy và giới hạn mô hình**.

### 8.2. Khi không thể chứng minh reachability

Không biến `UNKNOWN` thành `NOT_AFFECTED`. Có thể đánh dấu **needs investigation**, nâng ưu tiên theo tác động tiềm năng hoặc áp dụng bản vá/biện pháp cô lập an toàn trong khi xác minh, đặc biệt nếu thành phần có quyền cao.

## 9. Điều kiện khai thác: những cánh cửa còn phải mở

“Có lỗi trong code” và “actor có thể gây tác động” là hai câu hỏi khác nhau. Một mẫu triage hữu ích:

```text
Actor capability
  + Entry point access
  + Required authentication / role
  + Required input control
  + Required business/application state
  + Technical conditions (parser, dependency, configuration)
  + Effective route to affected operation
  ⇒ Possibility of policy-violating behavior
```

### 9.1. Phân loại prerequisites theo khả năng kiểm soát

| Điều kiện | Ví dụ | Ai kiểm soát / cần làm rõ |
|---|---|---|
| **Authentication** | Có tài khoản Customer hay cần Admin? | Người ngoài có thể tự đăng ký không? Có cần được phê duyệt? |
| **Privileges** | Có scope `orders.write` hoặc quyền quản trị dự án? | Token hợp lệ nhưng có thể bị giới hạn object/tenant. |
| **User interaction** | Nạn nhân cần mở trang hoặc duyệt tệp? | Có cần lừa/điều hướng người dùng khác hay không? |
| **Attacker-controlled input** | URL, JSON body, file upload, webhook message, query. | Actor có thực sự đặt giá trị vào sink không? |
| **Application state** | Đơn ở trạng thái draft, tính năng import đã bật. | State này có tồn tại hoặc tạo được hợp pháp không? |
| **Timing/race** | Hai thay đổi đồng thời, queue retry hoặc cache stale. | Mức độ ổn định và khả năng tái hiện của điều kiện. |
| **Environment/config** | Parser vulnerability chỉ trên phiên bản/tùy chọn cụ thể. | Có đúng trong build đang chạy không? |
| **Third-party action** | Đối tác hoặc nhân viên phải nhập tệp. | Người ngoài có ảnh hưởng gián tiếp tới tệp không? |
| **Network access** | Phải vào VPN, subnet hoặc egress path cụ thể. | Có bị giới hạn đáng tin bằng firewall/mTLS/identity không? |

Cần phân biệt điều kiện **bắt buộc theo thiết kế** với điều kiện chỉ xảy ra tình cờ trong một lần kiểm thử. Ví dụ một request bị WAF chặn tại thời điểm scan không có nghĩa mọi cách sử dụng hợp lệ của chức năng đó bị chặn.

### 9.2. Một biểu mẫu prerequisites

```yaml
# Pseudodata nội bộ; không phải schema của ZAP/CodeQL.
prerequisites:
  actor: customer-test
  authentication: "required, self-registration available in this lab"
  required_role: "SCOPE_orders.read"
  input_control: "orderId path variable"
  application_state: "an existing order owned by another test user"
  network_access: "public gateway"
  user_interaction: "none in this tested case"
  implementation_dependency: "owner check on repository lookup"
  evidence:
    authentication: VERIFIED
    input_control: VERIFIED
    application_state: VERIFIED
    backend_reached: VERIFIED
    owner_violation: VERIFIED
```

Các giá trị ví dụ chỉ dùng trong **lab**. Đánh giá chính xác phải gắn với policy và tài khoản thử; không tự giả định self-registration có ở production.

## 10. Không đánh đồng điều kiện khó với khả năng khai thác bằng không

Một lỗ hổng yêu cầu quyền admin có thể ít người ngoài trực tiếp khai thác hơn một lỗi anonymous. Tuy nhiên:

- Quyền admin có thể bị lạm dụng bởi insider hoặc chiếm từ tài khoản khác.
- Một chức năng admin có thể xử lý **input gián tiếp** do khách hàng đưa vào queue/file.
- Một tài khoản tự đăng ký được có thể có “cần xác thực” nhưng rào cản thực tế thấp.
- Một endpoint chỉ dành cho đối tác vẫn có thể có **nhiều đối tác** với quyền/hạn tin cậy khác nhau.
- Một điều kiện race hiếm không có nghĩa tác động nhỏ.
- Một tính năng chưa bật trên staging có thể đã bật ở production hoặc sắp bật trong release tiếp theo.

### 10.1. Ví dụ phụ thuộc đầu vào gián tiếp

```mermaid
flowchart LR
    U["Khách hàng upload file"] --> API["Public upload API"]
    API --> Q["Queue do team quản lý"]
    Q --> W["Internal parser worker"]
    W --> P["Library có finding"]
    P --> DB[("Data store")]
```

Worker không mở public listener nhưng **untrusted file vẫn đi từ Internet tới parser**. Triage chỉ nhìn firewall của worker sẽ đánh giá thấp reachability; cần theo dõi **luồng dữ liệu gián tiếp** và các bước chuyển đổi.

## 11. Vai trò của WAF, gateway và các biện pháp bù đắp

### 11.1. Root-cause fix khác compensating control

| Lớp | Ví dụ | Có thể làm gì? | Điều không chứng minh |
|---|---|---|---|
| **Code fix** | Query tham số hóa, kiểm tra owner tại repository. | Loại bỏ hoặc giới hạn trực tiếp nguyên nhân. | Chưa được chứng minh deploy đúng nếu thiếu regression. |
| **WAF rule** | Chặn mẫu request nghi ngờ. | Giảm exposure cho mẫu traffic đi qua WAF. | Không chứng minh code backend không còn lỗi. |
| **Gateway authorization** | Kiểm tra token/scope trước service. | Chặn một số actor/operation. | Không tự kiểm tra BOLA theo object cụ thể. |
| **Network ACL/VPN** | Chỉ cho subnet nguồn. | Hạn chế actor có kết nối trực tiếp. | Không ngăn actor ở subnet hợp lệ hoặc input qua service khác. |
| **Egress allowlist** | Worker chỉ kết nối tới đích duyệt. | Hạn chế SSRF outbound impact. | Không tự sửa validate URL, DNS/redirect hoặc mọi route. |
| **Read-only IAM/DB user** | Giới hạn ghi dữ liệu. | Giảm khả năng gây thay đổi. | Không ngăn rò rỉ đọc hoặc gián đoạn. |
| **Feature flag off** | Tắt đường gọi bị ảnh hưởng. | Có thể làm nhánh không reachable khi tắt. | Không bảo đảm flag không bị bật nơi khác. |
| **Rate limiting** | Giới hạn request theo actor. | Giảm tải và một số dạng khai thác lặp. | Không loại bỏ lỗi logic có thể xảy ra trong một request. |

Biện pháp bù đắp nên được ghi **trạng thái áp dụng thật, owner, phạm vi và cách xác minh**. Không chấp nhận “có WAF” làm lý do đóng tất cả findings đầu vào.

### 11.2. Kiểm tra nơi chặn mà không tìm cách vượt

Khi ZAP gửi một request test được cho phép và nhận `403`, đối chiếu:

1. WAF có record block rule ID cho đúng request ID không?
2. Gateway có forward tới service không?
3. Service logs/traces có chứng minh handler không chạy không? Log có sampling không?
4. Rule có áp cho mọi host, method, path, protocol đang phơi ra không?
5. Có route khác **được phép** trong inventory đi vòng qua tầng chặn không?
6. Có luồng nội bộ/queue khác đưa cùng input vào sink không?

Nếu chưa rõ, kết luận **“WAF chặn case đã thử; backend exploitability chưa được xác minh”**, không “finding false positive”.

## 12. Nguyên tắc xác minh không gây tác động ngoài phạm vi

### 12.1. Trước khi thử

- Sử dụng **staging/lab** với authorization và thời gian cụ thể.
- Chuẩn bị tài khoản A/B, roles, tenants và tài nguyên giả đã biết owner.
- Ghi chính sách expected (được phép/từ chối) và trạng thái nghiệp vụ.
- Xác nhận công cụ, request/second, timeout và giới hạn side effects.
- Không dùng credential thật trong log, HAR, ZAP session hoặc artifact CI.
- Với thao tác ghi, có transaction/cleanup và owner quan sát.
- Với outbound callbacks, chỉ dùng collector do team sở hữu.
- Với hệ thống ngoài scope (IdP, payment, đối tác), không active scan nếu chưa được cấp phép.

### 12.2. Trong phép thử

**Dùng positive control:** actor có quyền được phép truy cập fixture hợp lệ. **Dùng negative control:** actor không có quyền thử fixture đã biết theo chính sách. Chỉ thay **một điều kiện** mỗi lần để biết kết quả liên quan role, object, state hay route.

Không cần chứng minh bằng cách chiếm quyền, đọc dữ liệu thật hoặc làm gián đoạn dịch vụ. Nhiều lỗi BOLA/config có thể được xác minh bằng phản hồi và log từ **dữ liệu thử**. Nếu phát hiện side effect bất thường, dừng và phối hợp chủ sở hữu.

### 12.3. Sau phép thử

- Đối chiếu response với gateway/service logs và fixture readback.
- Ghi bằng chứng đã giảm dữ liệu nhạy cảm; không in raw tokens.
- Dọn job, data fixtures, callback messages và tệp test.
- Ghi rõ chính xác điều đã chứng minh và **điều chưa kiểm tra**.
- Nếu test setup lỗi, phân loại **SCAN_ERROR/NOT_COVERED**, không ghi “không thể khai thác”.

## 13. Thang bằng chứng cho reachability và exploitability

Để tránh nhận định mơ hồ, có thể dùng thang nội bộ:

| Cấp | Bằng chứng | Diễn giải |
|---|---|---|
| **E0 — scanner signal** | Semgrep/CodeQL/ZAP/SCA nêu pattern/CVE. | Cần điều tra; chưa xác minh đường runtime. |
| **E1 — artifact/config matched** | Xác nhận code/dependency và cấu hình thực nằm trong bản deploy. | Bề mặt có điều kiện tồn tại; chưa chứng minh actor tới được. |
| **E2 — edge or input reachability** | Đường request/input tới gateway hoặc queue được xác nhận. | Chưa chắc handler/sink đã chạy. |
| **E3 — affected operation reached** | Service trace/test chứng minh nhánh code hoặc affected function chạy với input test hợp lệ. | Chưa tự chứng minh vi phạm bảo mật. |
| **E4 — policy-violating behavior verified** | Có hành vi trái chính sách đã tái hiện trên fixture lab và đối chiếu. | Có finding xác minh trong phạm vi case; impact rộng hơn vẫn cần phân tích. |

Đây là **thang quản trị tham khảo**, không phải severity hay CVSS. Không buộc mọi loại finding đều lên E4 qua khai thác: một bí mật được công khai trong frontend bundle có thể xác minh bằng inspection artifact; một cấu hình TLS yếu có thể xác minh qua handshake policy; một lỗ hổng nguy hiểm có thể cần ưu tiên vá mà không chạy thử khai thác.

### 13.1. Confidence phải ghi theo từng mệnh đề

Có thể ghi:

```text
Version affected in deployed artifact: HIGH confidence
Public route exposed: HIGH confidence
Attacker input reaches affected function: MEDIUM confidence
Exploitability with ordinary customer role: UNKNOWN
Potential impact on confidential data: HIGH if condition met
Observed malicious exploitation: NOT ASSESSED
```

Đừng chuyển `UNKNOWN` thành “Low” chỉ vì thiếu dữ liệu. Một báo cáo tốt biết **đang thiếu bằng chứng gì** để lập kế hoạch tìm đúng thứ đó.

## 14. Từ khả năng khai thác đến tác động thực tế

### 14.1. Ba chiều cơ bản của tác động

- **Confidentiality (bí mật):** đọc được PII, hồ sơ khách hàng, API secrets hay dữ liệu đa tenant?
- **Integrity (toàn vẹn):** sửa owner, quyền, đơn hàng, giá, giao dịch hoặc tác vụ ngoài policy?
- **Availability (sẵn sàng):** làm nghẽn worker, mất dữ liệu, gây lỗi diện rộng hoặc gián đoạn tính năng thiết yếu?

Cần xét **blast radius**: một người dùng thử và một object chứng minh một ca lỗi, nhưng không tự xác nhận mọi object đều lộ. Đánh giá phạm vi qua thiết kế permission, query, segmentation và dữ liệu bị ảnh hưởng; phân biệt **tác động quan sát** với **tác động tiềm năng có căn cứ**.

### 14.2. Không bỏ qua quyền của thành phần bị khai thác

| Thành phần | Nếu bị tác động, điều đáng hỏi |
|---|---|
| Frontend bundle | Có chứa secret thật hoặc dữ liệu chỉ server nên biết không? |
| API customer | Dữ liệu/operation bị giới hạn theo principal/tenant chưa? |
| Admin API | Actor có cần quyền admin? Admin có thể được cấp từ đâu? |
| Import worker | Có đọc untrusted file? Process có credential/IAM/DB quyền cao? |
| Notification service | Có thể gửi email/SMS ngoài ý muốn hoặc rò rỉ nội dung không? |
| Analytics/log service | Có chứa dữ liệu nhạy và được export cho ai? |
| Shared library | Có nhiều service dùng cùng affected function/version? |

Không tự xác định “High” chỉ vì từ khóa như “admin”, “RCE”, “SQLi” trong alert. Nhưng nếu tác động giả định nghiêm trọng và reachability còn chưa rõ, nên **ưu tiên điều tra nhanh** chứ không mặc định chờ.

### 14.3. Exposure và impact tạo hai câu chuyện độc lập

Một lỗi thông tin nhỏ trên API public có thể cần sửa vì bề mặt rộng và khả năng khai thác dễ. Một lỗi yêu cầu VPN có thể đe dọa kho bí mật production và cần xử lý khẩn. **Bề mặt hẹp không tự làm impact thấp; impact cao không tự chứng minh actor đạt điều kiện khai thác.**

## 15. CVSS, EPSS và mức ưu tiên nội bộ: dùng đúng mục đích

Các hệ thống quản lý finding có thể hiển thị CVSS, đánh giá khả năng bị khai thác hoặc mức ưu tiên do tổ chức tự đặt. Chúng phục vụ các câu hỏi **khác nhau**.

### 15.1. CVSS không bằng “khả năng chắc chắn bị khai thác”

CVSS cung cấp khuôn khổ mô tả **đặc tính và tác động kỹ thuật của lỗ hổng** theo phiên bản, với metrics phụ thuộc phiên bản. Chẳng hạn ở **CVSS v3.1**, các yếu tố base gồm Attack Vector, Attack Complexity, Privileges Required, User Interaction, Scope và tác động Confidentiality/Integrity/Availability. CVSS v4.0 có cấu trúc metrics và cách biểu diễn điều kiện khác; không được trộn các metric/version khi tính.

Các lưu ý:

- `AV:N` (network) **không đồng nghĩa endpoint public Internet**; nó mô tả con đường tấn công theo định nghĩa vector, không phải bản đồ firewall hiện tại.
- `PR:L` hoặc `PR:H` liên quan mức quyền cần có để khai thác theo định nghĩa hệ thống chấm, không chỉ có hay không một token ở request.
- User Interaction, complexity, attack requirements và context cụ thể phải được đánh giá phù hợp phiên bản CVSS.
- CVSS base không thay thế dữ liệu deployment, compensating controls, tài sản, SLA hoặc mức chấp nhận rủi ro của tổ chức.
- Nếu chưa rõ điều kiện, **không bịa một vector CVSS chính xác** chỉ để dashboard đủ trường.

### 15.2. EPSS hoặc thông tin khai thác công khai

Nếu tổ chức dùng **EPSS**, hãy hiểu đó là một mô hình ước tính xác suất hoạt động khai thác thực tế trong một khung thời gian được định nghĩa bởi mô hình, **không phải** chỉ số tác động và cũng không chứng minh một ứng dụng cụ thể reachable. Nếu dùng dữ liệu về lỗ hổng đã bị khai thác thực tế hoặc advisory của vendor, cần kiểm tra **ngày cập nhật, CVE chính xác và build/version bị ảnh hưởng**.

Một CVE có thông tin khai thác rộng rãi có thể cần ưu tiên điều tra/khắc phục ngay dù chưa làm bài thử trên production. Không dùng thông tin động đã cũ làm số liệu hiện tại mà không kiểm chứng nguồn có thẩm quyền.

### 15.3. Mức ưu tiên nội bộ

**Priority** là quyết định vận hành: thứ tự sửa, người chịu trách nhiệm, mốc xử lý và biện pháp tạm thời. Nó có thể thay đổi theo exposure, reachability, prerequisites, impact, độ tin cậy và các biện pháp đã áp. **Severity scanner ≠ CVSS ≠ priority ≠ exploit probability**.

## 16. Ma trận ưu tiên định tính có thể kiểm toán

Một mô hình dễ áp dụng là đánh giá riêng bốn chiều, kèm confidence:

| Chiều | Low/Restricted | Medium/Conditional | High/Broad |
|---|---|---|---|
| **Exposure** | Chỉ một thành phần test/offline, giới hạn đã xác minh. | VPN/partner/internal hoặc public có authentication. | Internet-facing hoặc đầu vào không tin cậy đến từ nhiều kênh. |
| **Reachability** | Đường affected function bị tắt và có bằng chứng giới hạn. | Có route/handler nhưng sink chưa xác minh hoặc luồng gián tiếp. | Actor/test fixture đã tới affected operation/sink. |
| **Prerequisites** | Cần quyền hiếm hoặc chuỗi sự kiện khó, có bằng chứng. | Cần login/role/state hoặc người dùng khác tương tác. | Điều kiện dễ thỏa, không cần/ít quyền hoặc có thể tự đăng ký. |
| **Impact** | Ảnh hưởng hạn chế và có thể khôi phục. | Lộ/sửa dữ liệu phạm vi hẹp hoặc gián đoạn tính năng. | Đe dọa dữ liệu nhạy cảm đa tenant, quyền cao hoặc dịch vụ thiết yếu. |

Đây **không phải thang điểm CVSS**; những nhãn Low/Medium/High chỉ mô tả tương đối trong một tổ chức. Một chiều có thể là **UNKNOWN** và cần đầu tư xác minh.

### 16.1. Quy trình ra quyết định

1. Chốt finding, build, affected component và **policy**.
2. Đánh giá bề mặt tiếp xúc thực tế theo actor.
3. Chứng minh reachability ở cấp cao nhất có thể trong môi trường an toàn.
4. Liệt kê điều kiện khai thác cùng trạng thái **verified / plausible / unknown / not satisfied**.
5. Đánh giá CIA impact và asset criticality; tách observed khỏi potential.
6. Đối chiếu compensating controls và xem có được kiểm chứng đúng phạm vi không.
7. Quyết định priority cùng **lý do, confidence, owner và thời hạn xem xét lại**.
8. Gắn action: fix root cause, mitigation ngay, nghiên cứu thêm, regression hoặc risk acceptance có điều kiện.

### 16.2. Mức xử lý mẫu, không phải chuẩn chung

| Mức ưu tiên | Khi nào cân nhắc | Hành động |
|---|---|---|
| **P0 — Khẩn cấp** | Vi phạm bảo mật nghiêm trọng đã xác minh trên bề mặt rộng; hoặc rủi ro rất lớn với bằng chứng/đe dọa khẩn có căn cứ. | Kích hoạt quy trình ứng phó, giới hạn exposure ngay và sửa/rollback có kiểm soát. |
| **P1 — Cao** | Actor có thể reach affected function, điều kiện tương đối dễ hoặc impact đáng kể; hoặc bằng chứng rất mạnh về rủi ro cần xử lý sớm. | Owner rõ, khắc phục ưu tiên, test hồi quy và xác minh triển khai. |
| **P2 — Trung bình** | Cần nhiều điều kiện hoặc phơi nhiễm giới hạn đã xác minh, impact không quá lớn, kiểm soát bù đắp có bằng chứng. | Lập kế hoạch sửa theo SLA, theo dõi thay đổi điều kiện. |
| **P3 — Thấp/cải thiện** | Tác động thấp hoặc hardening finding không nhạy cảm với bối cảnh đã kiểm chứng. | Backlog có owner và review định kỳ. |
| **REVIEW_REQUIRED** | Thiếu bằng chứng trọng yếu; chưa biết route/actor/impact. | Thu thập dữ liệu trước hạn cụ thể; **không tự mặc định P3**. |

Các nhãn trên là **quy ước minh họa**, không phải SLA bắt buộc. Với một lỗ hổng nguy hiểm đã có thông tin bị khai thác, hành động bảo vệ có thể cần bắt đầu **trong lúc** xác minh chi tiết để giảm thời gian phơi nhiễm.

## 17. Ví dụ đối chiếu sáu finding trên cùng hệ thống

Tất cả là **kịch bản giả định**, không phải finding trên hệ thống thật:

| ID | Mô tả | Exposure / Reachability | Điều kiện | Tác động/ưu tiên minh họa |
|---|---|---|---|---|
| **F01** | Customer B đọc đơn A qua ID. | Public API; token B hợp lệ đến service; response chứa fixture A. | Chỉ cần account Customer, biết ID test của A; không có sharing. | Confidentiality đa tenant; **P0/P1 tùy độ nhạy và quy trình**. |
| **F02** | SQL sink nối chuỗi trong import worker. | Worker nội bộ có nhận file từ queue public upload; code path chưa trace đầy đủ. | File đúng định dạng, worker/feature flag hoạt động. | Potential high; **REVIEW_REQUIRED ưu tiên điều tra** và remediation bền vững. |
| **F03** | Admin debug endpoint trả stack trace. | Gateway chỉ qua VPN, MFA, admin role; đã kiểm tra route thực. | Phải có quyền admin được cấp. | Có thể P2 nếu nội dung không nhạy; tăng ưu tiên nếu có secrets. |
| **F04** | Cookie theme thiếu HttpOnly. | Browser public; cookie chỉ chứa theme, không dùng xác thực. | Script page có thể đọc theme. | Có thể **FP/valid exception** của rule; không coi là lỗi session. |
| **F05** | SSRF sink trong preview service. | Public preview API; egress policy đã chặn collector nằm ngoài allowlist. | URL do user nhập; network path ngoài allowlist bị chặn. | Code risk vẫn có, **đánh giá residual risk và fix**; không đóng FP chỉ vì firewall. |
| **F06** | Dependency vulnerable ở tính năng không bật. | Version có trong artifact; flag tắt trên staging, chưa rõ production. | Phải bật flag/call affected function. | **UNKNOWN/REVIEW_REQUIRED** cho production, không tự P3. |

### 17.1. Thứ tự điều tra thực tế

Một nhóm có thể:

1. **Xử lý ngay F01** vì đã xác minh rò rỉ dữ liệu trái policy.
2. **Xác minh nhanh F02 và F06**, vì impact tiềm năng có thể cao dù chưa có runtime proof.
3. **Đảm bảo F05 có defense-in-depth** và sửa input/egress theo kế hoạch; theo dõi mọi thay đổi policy.
4. **Xem nội dung thực của F03**, phạm vi VPN/admin và các bí mật có bị lộ; không tự hạ ưu tiên vì private.
5. **Phân loại F04 theo cookie purpose**, sửa rule hoặc ghi ngoại lệ phù hợp nếu chỉ là theme.

Cần ghi **tại sao** một finding được đặt trước finding khác. Đừng đưa ra thứ tự dựa duy nhất vào CVSS, risk name hay số request mà scanner tạo.

## 18. Tình huống chuyên sâu A: BOLA đã xác minh qua DAST

### 18.1. Fixture staging

```text
Customer A, Tenant Alpha  -> order ORD-A-17
Customer B, Tenant Beta   -> order ORD-B-19

Policy: chỉ chủ sở hữu được đọc order, ngoại trừ support đã được ủy quyền.
API: GET /api/v1/orders/{orderId}
```

Các positive controls:

- Customer A đọc `ORD-A-17` → `200 JSON` đúng A.
- Customer B đọc `ORD-B-19` → `200 JSON` đúng B.

Negative control có quyền kiểm thử: giữ token B, gọi `ORD-A-17` và ghi:

```http
GET /api/v1/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-B>
Accept: application/json
X-Request-ID: lab-f01
```

Response mô phỏng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: lab-f01

{"id":"ORD-A-17","owner":"customer-A-test","tenant":"Alpha"}
```

### 18.2. Đánh giá bốn chiều

**Exposure:** API public, nhưng yêu cầu một tài khoản Customer hợp lệ. **Reachability:** request với token B tới service và trả object A; tra service trace để loại cache sai. **Prerequisites:** tài khoản Customer và ID object đã biết; cần xét khả năng có ID của người khác qua chức năng bình thường, không đoán ID thật. **Impact:** trong case đã thử, dữ liệu A lộ sang B. Khả năng ảnh hưởng các object khác cần điều tra qua repository query và policy.

**Ưu tiên:** cao do policy violation đã được xác minh; mức xử lý cụ thể theo dữ liệu/khả năng mở rộng. Không cần chứng minh mọi đơn hàng đều lộ bằng cách truy cập dữ liệu thật.

### 18.3. Hướng sửa Java/Spring

Ví dụ không đủ:

```java
// Cố ý thiếu kiểm tra quyền object.
@GetMapping("/api/v1/orders/{id}")
public OrderResponse get(@PathVariable String id) {
    return mapper.toResponse(orderRepository.findById(id).orElseThrow());
}
```

Hướng phù hợp với **chính sách chỉ owner**:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse get(
        @PathVariable String id,
        Authentication authentication) {
    String subject = authentication.getName();
    OrderEntity order = orderRepository.findByIdAndOwnerSubject(id, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return mapper.toPublicResponse(order);
}
```

Đây là **đoạn minh họa** cần repository/mapper/security config và fixture thật trong dự án; tính an toàn phụ thuộc subject được xác thực, query thực sự ràng buộc owner/tenant và DTO chỉ trả field hợp lệ. Nếu nghiệp vụ có chia sẻ hoặc staff support, policy phải mở rộng **có kiểm soát**, không viết owner-only sai hợp đồng.

## 19. Tình huống chuyên sâu B: WAF chặn, code vẫn còn rủi ro

### 19.1. Quan sát hai nguồn

Semgrep/CodeQL cho thấy input query có thể tới SQL sink chưa được parameterized. Một request thử **không chứa payload nguy hiểm** bị WAF trả 403 do policy riêng.

```http
GET /api/v1/orders/search?keyword=LAB_SENTINEL HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-A>
```

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Blocked by policy</body></html>
```

**Không được kết luận** finding SQL đã hết vì test bị chặn; cũng không được kết luận một input khác chắc chắn vượt WAF. Kết luận đúng là **edge reached; handler/sink chưa được xác minh trong case này**.

### 19.2. Hướng điều tra

1. Xác minh source/commit và image chứa SQL sink.
2. Xác định request bị WAF/gateway chặn có được forward vào service không.
3. Review cách SQL được tạo; nếu nối chuỗi thiếu parameterization, sửa root cause ngay theo policy.
4. Dùng unit/integration test không tấn công để khẳng định query được tham số hóa sau sửa.
5. Nếu cần runtime test sâu hơn, phối hợp với đội bảo mật và môi trường test riêng đã phê duyệt; không tự bypass WAF ở production.
6. Ghi WAF là **compensating control** với phạm vi, thời hạn và owner, không gọi là false positive.

### 19.3. Điều cần nhớ

Một finding có thể có **impact tiềm năng cao nhưng runtime reachability chưa rõ**. Trạng thái phù hợp là **NEEDS_REVIEW, remediation recommended**; mức ưu tiên phụ thuộc độ nhạy dữ liệu và evidence hiện có, không phải “low vì WAF”.

## 20. Tình huống chuyên sâu C: worker không có route public

Một import worker dùng thư viện parser có vulnerability. Pod không expose port ra Internet. Nhưng khách hàng có thể upload một file tới API; sau đó queue chuyển file tới worker.

### 20.1. Hai cách diễn giải

**Sai:** “Không có public endpoint trên worker, nên không reachable”.

**Đúng hơn:** “Worker không có inbound route trực tiếp, nhưng cần kiểm tra **data-flow từ upload API đến parser**. Nếu file do khách hàng kiểm soát có thể vào parser và trigger affected operation, đường khai thác **gián tiếp** có thể tồn tại”.

### 20.2. Cần xác minh

- Endpoint upload có giới hạn role/file type/size không?
- File có được lưu và chuyển qua queue tới parser đúng version không?
- Worker có bật parser feature liên quan không?
- Parser có thực sự xử lý phần nội dung có thể bị ảnh hưởng theo advisory không?
- Worker chạy với quyền OS/IAM/DB nào và có network egress ở đâu?
- Có antivirus/sandbox/validation ở upstream không, và nó kiểm tra đúng loại nội dung không?
- Có thể test bằng **file fixture vô hại** để chứng minh route nhập mà không cần trigger hành vi nguy hiểm không?
- Vendor patch/version upgrade có sẵn và phù hợp với SLA không?

Nếu package version match nhưng chưa rõ parser invocation, để **PRESENT_ONLY + INVESTIGATION_REQUIRED**, không đánh giá “unreachable” một cách khẳng định.

## 21. Tình huống chuyên sâu D: SSRF và outbound reachability

Một API preview nhận URL do người dùng nhập; worker dùng HTTP client để tải tài nguyên. DAST trên staging chỉ dùng callback collector do team sở hữu:

```text
Input: URL thuộc collector.staging.example.test
Expected policy: chỉ gọi catalog.staging.example.test
Observed: egress firewall DENY tới collector
App response: 400 / blocked by policy
```

Kết quả này có thể chứng minh **một lớp chặn đang có hiệu lực với một đích test**, nhưng chưa chắc validator trong code an toàn hoặc mọi redirect/DNS đều được xử lý đúng. Cần:

- Xem **policy của ứng dụng** và vị trí validate URL.
- Kiểm tra auto-follow redirect, DNS tại thời điểm kết nối, IPv4/IPv6 và proxy routing.
- Xem egress rule áp ở process/namespace nào và có đường bypass hợp pháp khác không.
- Xác định identity/quyền của worker.
- Dùng unit tests với DNS/HTTP server giả lập và integration test có collector do team sở hữu.
- Không thử truy cập địa chỉ nội bộ, metadata, tài nguyên của bên thứ ba hoặc host ngoài scope.

Phân loại: **sink đáng nghi trong code; egress control được xác minh một phần; exploitability với đích cấm chưa được chứng minh**. Quyết định sửa root cause và ưu tiên điều tra tùy tác động tiềm năng, không biến phát hiện thành FP.

## 22. False positive, false negative, not covered và risk accepted

### 22.1. Bảng thuật ngữ

| Nhãn | Định nghĩa | Ví dụ |
|---|---|---|
| **VERIFIED_ISSUE** | Hành vi trái security policy đã có bằng chứng phù hợp. | Customer B nhận đơn A ở fixture test. |
| **VALID_FINDING_NOT_EXPLOITED** | Lỗi code/config được xác minh nhưng chưa chạy/không cần chạy khai thác. | SQL string concatenation trong code deploy; runtime chưa thử sâu. |
| **FALSE_POSITIVE** | Detector áp sai kết luận vào trường hợp đã được kiểm tra. | Rule báo token vì key `theme` nhưng giá trị chỉ là giao diện. |
| **FALSE_NEGATIVE** | Có lỗ hổng thật đã xác minh nhưng phép kiểm tra thuộc phạm vi cam kết lại bỏ sót. | Rule IDOR không model path body và không phát hiện ca đã chứng minh. |
| **NOT_COVERED** | Chưa test được operation, role, branch hoặc môi trường. | DAST bị 401 nên không vào worker. |
| **SCAN_ERROR** | Công cụ/kết nối/parser/credential lỗi và kết quả không đáng tin. | ZAP không giải được DNS staging. |
| **NEEDS_REVIEW** | Có tín hiệu nhưng thiếu một hoặc nhiều bằng chứng trọng yếu. | Dependency affected version có mặt, chưa biết code có gọi không. |
| **RISK_ACCEPTED** | Rủi ro thực được chấp nhận theo quy trình với điều kiện và thời hạn. | Finding chưa sửa có mitigation + business approval. |
| **NOT_APPLICABLE** | Điều kiện sản phẩm/kỹ thuật làm advisory không áp dụng, có bằng chứng. | Vulnerable module không nằm trong build đã deploy. |

**Không dùng false positive để biểu thị “chưa khai thác được”, “đã có WAF” hoặc “không đủ nhân lực sửa”.** Đó là các quyết định/trạng thái khác.

### 22.2. False negative khác coverage gap

Nếu DAST chưa kiểm tra vì không có token B, chưa thể nói scanner “bỏ sót BOLA” theo nghĩa FN đã chứng minh. Trước hết, đó là **NOT_COVERED**. Khi đã có một lỗi BOLA đã được xác minh và một bộ kiểm tra được kỳ vọng bao phủ nó nhưng không phát hiện, mới có cơ sở phân tích FN.

### 22.3. Risk acceptance phải có giới hạn

Một ngoại lệ nên ghi owner phê duyệt, dữ liệu/endpoint bị ảnh hưởng, rủi ro tồn dư, biện pháp bù đắp, thời hạn, trigger đánh giá lại và đường escalation. **Risk accepted không làm finding biến mất**; giảm exposure và theo dõi vẫn là nghĩa vụ kỹ thuật.

## 23. Mẫu hồ sơ triage và ưu tiên

```yaml
# Schema nội bộ minh họa, không phải file cấu hình ZAP/Semgrep/CodeQL.
finding:
  id: AUTHZ-ORDER-017
  service: orders-service
  build: orders-demo-17
  environment: staging
  scanner_sources: [CodeQL, ZAP, api-test]
  vulnerability_class: BOLA
  affected_operation: "GET /api/v1/orders/{orderId}"
  asset: "order data for separate tenants"
  exposure:
    entrypoint: public-api-gateway
    actor: customer-with-valid-test-account
    network_boundary: internet-to-resource-server
    verified: true
  reachability:
    gateway: verified
    handler: verified
    affected_lookup: verified
    observed_policy_violation: verified
  prerequisites:
    authentication: required
    required_scope: orders.read
    object_fixture: "order owned by a different test customer"
    required_user_interaction: none
    unknowns:
      - "how broadly object identifiers circulate in real workflows"
  impact:
    observed: "unauthorized read of one staging fixture"
    potential: "confidential order data across tenant boundary"
    unverified: "number of production objects impacted"
  compensating_controls:
    - "gateway verifies token; does not enforce object ownership"
  confidence: high-for-staging-case
  classification: VERIFIED_ISSUE
  priority: P1
  priority_rationale: "public entrypoint, low required role, confirmed BOLA"
  owner: team-orders
  recommended_fix: "scope repository lookup by subject/tenant"
  regression:
    - "A reads own order"
    - "B cannot read A's order"
  next_review_trigger: "fix deployed or gateway/auth policy changed"
```

Mọi trường là dữ liệu giả minh họa. **Không suy rộng** từ staging sang production nếu chưa có bằng chứng deploy. Với finding thật, lưu liên kết tới log đã redacted, source line, build digest và testcase thay vì nhét raw token/body vào YAML.

## 24. Chuyển đánh giá thành quyết định khắc phục

### 24.1. Các kiểu hành động

| Kết luận | Hành động đúng hướng |
|---|---|
| Đã xác minh lộ dữ liệu qua public API | Fix authorization/DTO, đánh giá phạm vi và triển khai kiểm soát khẩn nếu cần. |
| Code sink tồn tại nhưng WAF chặn case | Fix root cause; giữ/kiểm thử WAF như mitigation; điều tra path khác. |
| Package affected nhưng chưa rõ function call | Review build, runtime usage, advisory; cân nhắc patch sớm khi impact cao. |
| Chỉ nội bộ qua VPN nhưng dữ liệu rất nhạy | Review VPN/MFA/role và mức tác động; không tự hạ severity. |
| Header/cookie rule báo một giá trị không nhạy | Triage FP hoặc cấu hình chấp nhận có chứng cứ; điều chỉnh rule nếu cần. |
| DAST 401/403 từ gateway, thiếu backend coverage | Sửa test auth/fixture, phân loại NOT_COVERED, không đóng issue. |
| Lỗ hổng ở worker gián tiếp từ queue | Sửa parser/validation/sandbox và kiểm tra nguồn dữ liệu/queue permissions. |
| Không rõ production có bật feature flag | Xác minh deployment/config có thẩm quyền, tạm giữ REVIEW_REQUIRED. |

### 24.2. Khắc phục phải được xác minh lại

Sau sửa, test:

1. **Positive control** vẫn hoạt động đúng (tính năng hợp lệ không bị hỏng).
2. **Negative control** không còn vi phạm security policy.
3. Request đúng principal/route đã đi tới **cùng tầng xử lý** dự kiến.
4. Code/bản build mới thật sự được deploy; SAST cũng không còn đường nguy hiểm hoặc có giải thích.
5. Side effects, dữ liệu lưu/cache/queue và tài khoản khác không bị ảnh hưởng.
6. Có cơ chế theo dõi nếu configuration/feature flag/route thay đổi.

Một alert biến mất sau khi scanner mất quyền không phải bằng chứng remediation thành công.

## 25. Đưa triage và thay đổi reachability vào CI/CD

```mermaid
flowchart TD
    A["PR source/config/dependency"] --> B["Semgrep / CodeQL / SCA + tests"]
    B --> C["Build artifact & deploy metadata"]
    C --> D["Staging: network + auth smoke"]
    D --> E["DAST/ZAP có scope và fixture"]
    E --> F["Correlate gateway/service/coverage"]
    F --> G["Triage exposure/reachability/prerequisites/impact"]
    G --> H{"Finding được xác minh hoặc còn unknown nghiêm trọng?"}
    H -- "Có" --> I["Block/review theo policy + mitigation"]
    H -- "Không; đã đạt coverage yêu cầu" --> J["Release evidence"]
    I --> K["Fix root cause + regression"]
    K --> A
```

### 25.1. Chia gate theo loại bằng chứng

| Gate | Kiểm tra | Nếu lỗi |
|---|---|---|
| Source/SAST | Rules chạy đủ source roots; findings được triage. | Không dùng scan parser error làm “0 findings”. |
| SCA/build | Phiên bản affected trong artifact và runtime usage được đánh giá. | Giữ needs-review nếu chưa xác định reachability. |
| Deployment | Route/gateway/feature flag/identity/egress đúng build. | Chặn release hoặc kiểm tra lại exposure theo chính sách. |
| Authentication | Token test hợp lệ, API JSON đúng principal. | AUTH_NOT_READY, không tính authenticated DAST coverage. |
| DAST/API tests | Case có owner/role/fixture, backend trace và assertions. | NOT_COVERED/SCAN_ERROR riêng với finding. |
| Triage | Exposure, reachability, prerequisites và impact có owner/confidence. | REVIEW_REQUIRED, ưu tiên thu bằng chứng. |
| Remediation | Regression positive/negative, code fix và build đã deploy. | Không đóng ticket chỉ vì scanner hết alert. |

### 25.2. Những trigger bắt buộc tái đánh giá

- Public route/host/cổng mới.
- Thay đổi WAF, gateway authorization, VPN, firewall hoặc egress.
- Bật feature flag hoặc chuyển module từ admin-only sang customer.
- Đổi cách người dùng đăng ký tài khoản/được cấp role.
- Dependency mới hoặc advisory đổi phạm vi ảnh hưởng.
- Workflow mới đưa dữ liệu từ public API vào internal worker.
- Sự cố truy cập trái quyền, log hay credential lộ.
- Một finding trước đó “not reachable” nay có service trace/callback.
- Mở rộng dữ liệu được xử lý hoặc thay retention.
- Regression lỗi, scanner mất authentication hoặc coverage suy giảm.

Không chờ đến kỳ kiểm tra tiếp theo nếu một thay đổi vừa làm tăng exposure hoặc xuất hiện bằng chứng đe dọa cần xử lý ngay.

## 26. Bài thực hành: xếp ưu tiên mà không suy diễn từ severity

### 26.1. Tình huống lab

Nhóm chịu trách nhiệm một hệ thống staging gồm Orders API public, Admin API qua VPN, import worker nội bộ và một trang frontend. Sáu cảnh báo sau đều dùng **dữ liệu giả**:

| Mã | Tool/signal | Bằng chứng đã có | Điều chưa rõ |
|---|---|---|---|
| T01 | ZAP/API test: customer xem đơn tenant khác | A/B fixture và service trace chứng minh đọc trái policy. | Số object production chịu ảnh hưởng. |
| T02 | Semgrep: SQL được ghép từ input | Source trong commit hiện tại; WAF chặn request test. | Handler/sink có reachable ở runtime public không. |
| T03 | SCA: affected parser dependency | Package có trong worker image; upload API đẩy file vào queue. | Affected function có xử lý file thật không. |
| T04 | ZAP: theme cookie thiếu HttpOnly | Cookie chỉ giữ theme; session cookie khác đã HttpOnly. | Rule có cho phép ngoại lệ theo policy không. |
| T05 | Code review: debug route trả dữ liệu config | Route chỉ qua VPN/MFA, nội dung response chưa được đọc. | Có secret/token thật trong nội dung không. |
| T06 | SAST: SSRF URL vào HTTP client | Preview API có input URL; egress DENY collector ngoài allowlist. | Có redirect/DNS bypass hoặc đường egress khác không. |

### 26.2. Câu hỏi

1. Với T01, mức nào đã được chứng minh: network reachable, handler reachable hay policy violation?
2. T02 nhận 403 từ WAF; có đủ cơ sở đóng false positive không? Vì sao?
3. T03 không có public port trên worker; có thể tuyên bố “not reachable” không?
4. T04 liên quan mục đích cookie thế nào? Nó có rủi ro session tự động không?
5. T05 nên hạ ưu tiên chỉ vì VPN/MFA, hay phải đánh giá nội dung response trước?
6. T06 đã chứng minh những gì về egress, và chưa chứng minh những gì về URL validation?
7. Hãy chọn hai finding cần xử lý/nghiên cứu trước, nêu lý do dựa trên dữ liệu đã có.
8. Đề xuất một positive control và một negative control cho T01 trên staging.
9. Nêu một thay đổi deployment có thể làm T03/T05/T06 tăng mức exposure.
10. Viết hồ sơ ngắn cho T02 với `confidence` tách theo source, gateway, handler và exploitability.
11. Nếu ZAP nhận 401 suốt lượt chạy sau khi token hết hạn, trạng thái phù hợp là gì?
12. Vì sao “CVSS cao” chưa đủ làm câu trả lời duy nhất khi xếp remediation?

### 26.3. Hướng giải

| Mã | Đánh giá phù hợp |
|---|---|
| T01 | **Verified BOLA policy violation** trong case A/B; ưu tiên cao vì đã reach và lộ dữ liệu trái quyền. |
| T02 | **Code risk còn cần xử lý; WAF chặn case DAST**. Không kết luận sink an toàn hoặc tự gắn FP. |
| T03 | Đường gián tiếp từ upload → queue → parser có thể tồn tại; **investigate affected function**. |
| T04 | Cookie theme không chứa credential nên thiếu HttpOnly không tự là session vulnerability; xem policy và rule. |
| T05 | VPN/MFA hạn chế actor nhưng impact có thể cao nếu response chứa secret; cần xem nội dung an toàn. |
| T06 | Egress DENY được kiểm chứng ở một đích test; code validator/redirect/DNS và những route khác chưa được bao phủ. |

Một phương án hành động hợp lý là **xử lý T01 ngay**, đồng thời **điều tra nhanh T03/T02** vì impact tiềm năng lớn dù reachability còn unknown. T05/T06 cần phân tích bối cảnh/mitigation; T04 có thể đóng FP nếu bằng chứng và policy phù hợp. Đây **không phải bảng ưu tiên tuyệt đối**: nếu T05 lộ production secret hoặc T03 có bằng chứng khai thác thực tế, thứ tự có thể đổi ngay.

### 26.4. Mẫu bản ghi bài tập

```text
Finding ID:
Build/environment:
Actor/source:
Exposure: VERIFIED / PLAUSIBLE / UNKNOWN
Network/route reachability:
Code-path reachability:
Prerequisites (verified/unknown):
Security impact (observed/potential):
Compensating controls and limits:
Evidence references (redacted):
Priority and rationale:
Owner + next action:
Re-evaluation trigger:
```

Học viên phải điền bằng chứng hoặc ghi **UNKNOWN**, không được tự đoán cho đủ trường.

## 27. Ngộ nhận phổ biến

**“Severity do scanner xếp là thứ tự vá bắt buộc.”** Sai. Ưu tiên còn phụ thuộc tài sản, exposure, reachability, điều kiện và operational context.

**“Code vulnerable nằm trong repository thì production chắc chắn khai thác được.”** Sai. Cần xác minh build, route, feature flag và input path.

**“Không có public IP nghĩa là không bị tấn công.”** Sai. Queue, file import và service-to-service có thể mang input từ nguồn không tin cậy tới worker.

**“WAF 403 chứng minh backend đã hết lỗi.”** Sai. Nó chứng minh một request bị chặn ở một tầng cụ thể.

**“Có authentication nghĩa là attack vector không còn network.”** Không đúng. Quyền truy cập và vị trí mạng là những yếu tố khác nhau, phải dùng định nghĩa của mô hình chấm điểm tương ứng.

**“Phải khai thác thành công trên production mới được ưu tiên sửa.”** Sai. Có thể xác minh bằng source, lab và bằng chứng triển khai, đặc biệt khi tác động tiềm năng lớn.

**“Một request 200 chứng minh affected sink đã chạy.”** Sai. Có thể là cache, mock, HTML fallback hoặc nhánh khác.

**“Không tái hiện nghĩa là false positive.”** Sai. Có thể thiếu auth/fixture, bị WAF chặn hoặc tool không hỗ trợ.

**“Đường khai thác hiếm thì tác động chắc chắn thấp.”** Sai. Điều kiện và tác động là hai chiều độc lập.

**“CVSS hoặc EPSS thay thế được review bối cảnh.”** Sai. Cần xem version, actor, asset, compensating controls và evidence.

**“Một rule được tắt trên staging chứng minh production an toàn.”** Sai. Phải xem đúng environment/config.

**“Accept risk đồng nghĩa false positive.”** Sai. Chấp nhận rủi ro xác nhận vẫn còn một nguy cơ cần owner/time limit.

**“Không có alert DAST nghĩa thư viện vulnerable không reachable.”** Sai. Scanner có thể không tới worker hoặc nhánh code đó.

**“Một lần WAF deny cho SSRF nghĩa đã chặn mọi địa chỉ/hop.”** Sai. Redirect/DNS/IPv6/proxy và route thay đổi cần được đánh giá riêng.

**“Đã sửa code thì ticket tự đóng.”** Sai. Phải xác minh bản build deploy, regression positive/negative và exposure còn lại.

## 28. Checklist trước khi chốt mức ưu tiên

| Chủ đề | Câu hỏi tự kiểm tra |
|---|---|
| **Metadata** | Tool/rule, commit/build, môi trường, timestamp, owner đủ chưa? |
| **Asset** | Dữ liệu, quyền hoặc chức năng nào có thể chịu ảnh hưởng? |
| **Actor** | Anonymous, customer tự đăng ký, partner, VPN user, admin hay service identity? |
| **Entrypoint** | Public origin/route, queue/job, client artifact hoặc log access nào? |
| **Exposure** | Đường hiện tại có public/private/partner boundary gì, đã xác minh chưa? |
| **Network** | DNS/TCP/TLS/gateway có tới đúng nơi không? |
| **Routing** | WAF/gateway có chặn trước backend? Có alternate paths được phép không? |
| **Handler** | Service/controller/job nào thực sự chạy, theo trace/build nào? |
| **Source-to-sink** | Input không tin cậy có tới affected function trong điều kiện cần không? |
| **Prerequisites** | Authentication, privileges, state, user interaction, race/config, dependency? |
| **Indirect input** | Worker có nhận dữ liệu từ API public/queue/partner không? |
| **Compensating controls** | WAF/IAM/network/egress/feature flags có được kiểm tra đúng phạm vi không? |
| **Impact** | CIA, asset sensitivity, blast radius; observed và potential tách riêng? |
| **Evidence** | SAST path, DAST HTTP, logs, positive/negative controls và confidence? |
| **Uncertainty** | Những trường chưa rõ có bị đánh nhầm thành low risk không? |
| **Classification** | FP, FN, NOT_COVERED, SCAN_ERROR, valid finding, risk acceptance đúng nghĩa? |
| **Priority** | Lý do/owner/action/thời hạn có phản ánh bối cảnh hay chỉ severity? |
| **Safety** | Test có scope, fixture giả, throttle/cleanup và không in token/PII không? |
| **Remediation** | Fix root cause, mitigation tạm và regression đã được định nghĩa? |
| **Reassessment** | Có trigger khi code, route, WAF, dependency, privilege hay exposure đổi? |

## 29. Tổng kết

**Đánh giá finding cần tách ba câu hỏi:** bề mặt nào đang phơi ra và với ai (**exposure**), tác nhân và dữ liệu có đến được route/nhánh thực thi bị ảnh hưởng không (**reachability**), và còn những quyền, trạng thái hay điều kiện nào để gây tác động (**exploitation prerequisites**). Sau đó mới đánh giá **impact**, compensating controls, confidence và mức ưu tiên vận hành. Một đoạn source đáng nghi, một response `200` hoặc một WAF `403` đều chỉ là **một phần bằng chứng**, không phải kết luận cuối cùng.

Trong module **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** giúp nhận diện nguồn dữ liệu, đường thực thi và sink ở code; **OWASP ZAP cùng API tests** hỗ trợ quan sát đường request/response, trạng thái xác thực và hành vi runtime. Kết hợp chúng với cấu hình gateway/WAF, logs, asset inventory và fixture được cấp phép giúp phân biệt **finding thật, cảnh báo sai, thiếu độ bao phủ và rủi ro còn cần xác minh**. Không cần chạy payload nguy hiểm trên production để đánh giá có căn cứ.

Một hồ sơ triage có giá trị phải trình bày rõ **điều đã xác minh, điều chưa rõ, tác động quan sát, tác động tiềm năng, biện pháp đang hoạt động và lý do ưu tiên**. Khi đưa hồ sơ, regression tests và trigger tái đánh giá vào CI/CD, nhóm có thể xử lý nguy cơ đúng thứ tự mà không bị dẫn dắt chỉ bởi severity của scanner hay một lần kiểm thử không đầy đủ.
