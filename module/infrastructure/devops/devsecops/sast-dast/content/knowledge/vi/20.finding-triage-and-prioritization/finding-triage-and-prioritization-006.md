# Liên kết kết quả SAST và DAST mà không suy diễn tương đương

## Mục tiêu bài học

Trong quy trình DevSecOps, **SAST** có thể chỉ ra một lời gọi nguy hiểm trong repository, còn **DAST** có thể ghi nhận hành vi đáng ngờ tại một URL đang chạy. Hai kết quả cùng nhắc tới **SQL injection**, **XSS** hoặc một **CWE** không có nghĩa chúng mô tả **cùng một lỗ hổng**, cùng phạm vi ảnh hưởng hay cùng mức độ chắc chắn. Ngược lại, một vấn đề thật có thể xuất hiện ở nhiều cảnh báo SAST, nhiều URL DAST hoặc chỉ ở một trong hai công cụ.

Bài này thuộc chương **Phân loại và ưu tiên** trong module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, bạn sẽ dùng kết quả từ **Semgrep, CodeQL và OWASP ZAP** để nhận diện, xác minh, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Trọng tâm bài học là **liên kết những quan sát có quan hệ với nhau** mà không đồng nhất **mẫu mã tĩnh** với **bằng chứng runtime**, không gộp nhầm các nguyên nhân độc lập và không dùng sự im lặng của một scanner để phủ nhận scanner còn lại.

Sau bài học, bạn có thể:

- Nói rõ SAST và DAST quan sát **hai đối tượng và hai loại bằng chứng** khác nhau.
- Phân biệt **cùng loại điểm yếu**, **cùng khu vực chức năng**, **có thể cùng nguyên nhân gốc**, **cùng lỗ hổng đã xác minh** và **phát hiện trùng thực sự**.
- Đối chiếu finding theo **repository/commit ↔ deployment**, **hàm/sink ↔ route/operation**, **principal/role**, **dữ liệu kiểm thử** và **thời điểm**.
- Xây dựng bảng hoặc graph liên kết **một–nhiều, nhiều–một, nhiều–nhiều**, bảo toàn finding gốc.
- Phân tích các trường hợp Semgrep/CodeQL báo mà ZAP không báo và ngược lại, không suy diễn sai từ kết quả âm tính.
- Đặt **trạng thái tương quan** độc lập với **trạng thái triage** và **trạng thái khắc phục**.
- Tạo bằng chứng, ticket, kiểm thử hồi quy và chính sách CI/CD có thể kiểm toán.

## 1. Khái niệm trung tâm: tương quan không đồng nghĩa tương đương

Giả sử có hai dòng báo cáo:

~~~text
SAST — CodeQL
File: src/main/java/demo/repo/OrderRepository.java:58
Rule: dynamic SQL query constructed from request input
Severity: high (do rule định nghĩa trong ví dụ)

DAST — ZAP
URL: https://staging.example.test/api/orders/search
Method: GET
Alert: possible SQL injection
Risk: high (do rule định nghĩa trong ví dụ)
~~~

Chúng cùng liên quan SQL injection, nhưng từ hai dòng này **chưa đủ** để nói đây là cùng lỗi. Vì sao?

- CodeQL phân tích **mã của một commit**; ZAP kiểm thử **một bản deploy** có thể khác commit.
- URL có thể đi qua gateway, controller khác, microservice khác hoặc feature flag.
- Một service có thể có **nhiều query động** trong cùng endpoint.
- DAST có thể bị tác động bởi caching, WAF, lỗi backend hoặc dữ liệu thử.
- SAST có thể gắn cảnh báo cho **một đường source→sink theo mô hình tĩnh** chưa được kích hoạt bởi request đó.
- Severity từ hai rule có **thang đo và điều kiện phát hiện khác nhau**.

Chỉ sau khi xác minh **bản mã được deploy, đường xử lý, tham số, sink, hành vi và nguyên nhân** mới có thể kết luận chúng hỗ trợ cùng một giả thuyết bảo mật.

### Năm mức quan hệ cần phân biệt

| Mức liên hệ | Ý nghĩa | Có thể làm gì? |
| --- | --- | --- |
| **Cùng phân loại** | Cùng CWE/OWASP hoặc tên lỗi | Chỉ dùng để lọc nhóm, không gộp lỗ hổng |
| **Cùng khu vực** | Cùng service, URL hoặc chức năng nghiệp vụ | Ưu tiên điều tra chung, chưa coi là cùng root cause |
| **Có khả năng liên quan** | Có route mapping, function/sink hoặc dữ liệu trùng phù hợp | Tạo correlation hypothesis, ghi phần thiếu |
| **Cùng nguyên nhân đã xác minh** | Bằng chứng cho thấy các quan sát phát sinh từ cùng điểm sai trong bản mã/deploy liên quan | Có thể dùng một remediation plan và retest nhiều luồng |
| **Duplicate trong hệ thống quản lý** | Hai bản ghi cùng mô tả một đơn vị vấn đề theo chính sách dedup đã định nghĩa | Gộp ticket, **giữ nguồn và evidence gốc** |

**Cùng loại lỗi không phải cùng lỗi.** Cùng root cause cũng **không mặc nhiên** có cùng phạm vi, mức rủi ro hoặc trạng thái đã khắc phục tại mọi môi trường.

## 2. Đơn vị quan sát của SAST và DAST khác nhau

| Thuộc tính | SAST: Semgrep / CodeQL | DAST: OWASP ZAP |
| --- | --- | --- |
| Đối tượng đang xem | Mã nguồn, mô hình chương trình, cấu hình trong repository/build | Ứng dụng chạy và phản hồi HTTP/DOM |
| Vị trí chính | Tệp, dòng/cột, hàm, source/sink | Scheme/host, URL, method, parameter, request/response |
| Bối cảnh phiên bản | Commit, branch, ruleset, database/extractor | Deployment, container/image, gateway, build, thời điểm quét |
| Bằng chứng | Pattern, dataflow path, config/API misuse | Header, HTTP status/body, thay đổi quan sát, bằng chứng tương tác |
| Ngữ cảnh quyền | Có thể được suy ra từ code và policy | Tài khoản/token/role thực sự dùng khi gọi |
| Điều có thể bỏ sót | Runtime config, dynamic code, framework model, dịch vụ ngoài | Code không tiếp cận được, route chưa khám phá, thiếu auth/role, rule không phù hợp |
| Cách đánh giá | Đọc rule, source→sink, guard/sanitizer, caller | Kiểm tra request, response, side effect, scope và role |

**Semgrep pattern match** không nhất thiết có source–sink trace. **CodeQL path** là mô hình đường đi tĩnh, không phải request trace trong production. **ZAP alert** có thể là quan sát passive hoặc kết quả active; một HTTP status thay đổi không tự nó chứng minh lỗ hổng. Khi liên kết, phải giữ nguyên các giới hạn này.

### Một sơ đồ hai phía

~~~mermaid
flowchart LR
    subgraph Static["SAST: mã nguồn ở commit A"]
      S["Source: request parameter"] --> P["Propagation qua service"]
      P --> K["Sink: database query"]
    end
    subgraph Runtime["DAST: bản deploy B"]
      H["HTTP method + URL + role"] --> G["Gateway/controller"]
      G --> R["Response và side effect"]
    end
    K -. "Cần xác minh route, build và code path" .-> G
    R -. "Có thể hỗ trợ giả thuyết, không đồng nhất" .-> K
~~~

Mũi tên nét đứt là **mối liên hệ cần chứng minh**, không phải việc một công cụ tự động biết mapping của công cụ còn lại.

## 3. Một hệ thống có nhiều dạng quan hệ giữa findings

### 3.1. Một finding SAST, nhiều cảnh báo DAST

Một helper **renderUntrustedHtml(...)** được gọi trên trang tìm kiếm, trang thông báo và trang bình luận. SAST có thể báo một sink trong helper; ZAP có thể tạo ba cảnh báo trên ba URL. Nếu tất cả đi qua cùng helper chưa bảo vệ, có thể có **một root cause** nhưng **nhiều đường tấn công hoặc tác động**. Khi sửa helper, cần retest **cả ba luồng**, không đóng ba cảnh báo chỉ vì một route đã sạch.

### 3.2. Nhiều findings SAST, một cảnh báo DAST

Một API search gọi hai repository: tìm khách hàng và tìm đơn hàng. Cả hai dùng query string động; SAST có hai sinks. DAST quan sát một phản hồi đáng nghi ở cùng URL search. Chưa biết phản hồi bắt nguồn từ query nào. Không gộp hai sinks vào một lỗ hổng chỉ vì ZAP báo một URL.

### 3.3. Nhiều–nhiều

Ứng dụng SPA có nhiều component dùng chung thư viện hiển thị; một component tồn tại ở nhiều route và các endpoint trả nội dung chung. Có thể có nhiều SAST findings và nhiều DAST alerts liên hệ theo một nhóm chức năng, nhưng quan hệ **không nhất thiết 1:1**.

### 3.4. Chỉ xuất hiện ở một phía

- SAST tìm code nguy hiểm ở nhánh chưa deploy hoặc chức năng chưa được DAST chạm tới.
- DAST thấy cookie thiếu Secure do reverse proxy, trong khi SAST chỉ quét repository ứng dụng.
- DAST phát hiện kiểm soát quyền không đúng theo **role cụ thể** mà SAST không có đủ thông tin policy.
- SAST phát hiện một query động mà active DAST rule không hỗ trợ, hoặc không có dữ liệu thử phù hợp.

**Không có cặp tương ứng** không tự làm cảnh báo mất giá trị. Có thể tiếp tục triage từng finding **độc lập**.

## 4. Mô hình hóa ba lớp: quan sát, giả thuyết và lỗ hổng đã xác minh

Để tránh nhập nhằng, hãy lưu thông tin trong ba lớp:

1. **Observation (quan sát gốc):** một bản ghi từ Semgrep, CodeQL hoặc ZAP, gồm rule, vị trí, evidence và metadata của lần quét.
2. **Correlation hypothesis (giả thuyết liên kết):** mối quan hệ đang được điều tra giữa các observations. Có thể là cùng service, cùng sink, route mapping dự kiến hoặc bằng chứng hỗ trợ nhau.
3. **Verified issue (vấn đề xác minh):** người triage đã kiểm tra root cause, tác động, phạm vi và bằng chứng đủ để kết luận theo policy; có remediation và acceptance criteria.

~~~mermaid
flowchart TB
    A["Semgrep observation S-01"] --> C["Correlation C-01: giả thuyết liên quan"]
    B["ZAP observation D-01"] --> C
    E["CodeQL observation S-02"] --> C
    C --> V{"Review code + build/route + runtime evidence"}
    V -->|Đủ bằng chứng| I["Verified issue I-01"]
    V -->|Chưa đủ| N["Needs information: không gộp kết luận"]
    V -->|Sai liên hệ| X["Not related: giữ findings độc lập"]
    I --> F["Fix + regression + retest từng luồng"]
~~~

Một bản ghi tương quan có thể được tạo **trước khi issue xác minh** để giúp đội làm việc, nhưng không nên tự gán **verified=true** chỉ vì correlation được tạo. Cần tách:

- **Correlation status:** candidate / under-review / linked-confirmed / not-related.
- **Finding verdict:** true-positive / false-positive / needs-information / not-applicable...
- **Remediation status:** open / in-progress / fixed-pending-retest / verified-fixed / risk-accepted...

Ba trường trạng thái có **ý nghĩa khác nhau**; đừng dùng một nhãn “resolved” cho cả ba.

## 5. Những khóa đối chiếu cần thu thập

### 5.1. Bản mã và bản deploy

| Câu hỏi | Dữ liệu tối thiểu | Vì sao quan trọng |
| --- | --- | --- |
| SAST phân tích commit nào? | Repo, commit SHA, branch, build ID | Biết chính xác mã được quét |
| DAST quét bản chạy nào? | Image digest/version, deploy ID, thời điểm | Không suy route hiện tại từ một commit cũ |
| Bản deploy chứa code nào? | Build provenance: deploy → image → commit | Chứng minh SAST finding có thể tồn tại trong runtime tương ứng |
| Có feature flag? | Trạng thái flag ở lần quét và role | Một path có thể chỉ chạy trong nhánh được bật |
| Có cấu hình gateway/WAF? | Route mapping, auth policy, proxy versions | Hành vi DAST có thể do tầng ngoài code ứng dụng |

Hai kết quả cùng **ngày quét** vẫn có thể khác version. Hai lần quét cùng **branch main** vẫn có thể khác commit. Nên ưu tiên **revision/content digest cụ thể**, không chỉ tên branch hoặc nhãn release.

### 5.2. Mapping route và đường thực thi

Một operation HTTP có thể đi theo đường:

~~~text
GET /api/orders/search?q=sample
  → API gateway
  → OrdersController.search(q)
  → OrderService.search(q)
  → OrderRepository.searchByStatus(q)
  → JDBC driver
~~~

Đường mapping cần được kiểm chứng bằng router/controller, telemetry được phép, source map hoặc tracing liên quan. **Không suy ra controller từ tên URL**: rewrite, alias, versioning, API gateway, GraphQL và function dispatch có thể làm quan hệ khác dự đoán.

Với API, đơn vị so khớp nên bao gồm **HTTP method + route template + operation logical + API version**, không chỉ URL string. Với GraphQL, nhiều query/mutation cùng POST /graphql; phải lưu operationName, field hoặc action được kiểm thử.

### 5.3. Principal, tenant và dữ liệu

Một DAST test không đăng nhập hoặc dùng role USER không chứng minh tình trạng của route chỉ dành cho ADMIN. Cần ghi:

- Tài khoản test hoặc loại principal (**không lưu token**).
- Các scope/role thực tế được hệ thống xác nhận.
- Tenant/đối tượng tổng hợp đang dùng; có được phép đọc/ghi?
- Phiên còn hiệu lực hay bị chuyển về login/401?
- Môi trường, cấu hình và thời điểm thực hiện.

Không dùng việc một URL trả 403 với anonymous để phủ nhận SAST finding ở luồng admin: **hai bối cảnh không tương đương**.

## 6. Mức mạnh của các tín hiệu liên kết

| Tín hiệu | Giá trị đối chiếu | Có đủ kết luận cùng lỗi không? |
| --- | --- | --- |
| Cùng CWE hoặc OWASP category | **Yếu:** cùng họ điểm yếu | Không |
| Tên rule/alert giống nhau | **Yếu:** phụ thuộc ruleset và cách đặt tên | Không |
| Cùng service/domain | **Yếu đến trung bình:** khoanh vùng | Không |
| URL và tên file/controller tương tự | **Gợi ý:** route mapping chưa chứng minh | Không |
| Cùng endpoint/method, đúng deployment | **Trung bình:** cùng ngữ cảnh chạy | Chưa |
| Route thật đi qua đúng hàm/sink SAST trong bản deploy | **Mạnh:** xác nhận code path | Chưa chắc cùng hành vi lỗi |
| Test có kiểm soát dẫn tới hành vi khớp cơ chế root cause | **Mạnh:** tăng độ chắc chắn | Cần xét guard, dữ liệu và nguyên nhân thay thế |
| Code review + runtime evidence + fix/retest cùng root cause | **Rất mạnh:** đầy đủ vòng đời | Có thể kết luận liên hệ đã xác minh |

Các mức “yếu/trung bình/mạnh” là **ngôn ngữ hướng dẫn triage**, không phải điểm đo xác suất chính thức. Không đưa một **điểm correlation 0–100 tự đặt** vào bảng rồi coi ngưỡng số nào đó tự chứng minh tương đương.

**Ưu tiên bảo toàn uncertainty:** nếu thiếu mapping build, route hoặc side effect, hãy ghi **needs information** thay vì bù bằng sự giống nhau của tên lỗi.

## 7. Ví dụ A — SAST báo SQL injection, DAST có phản ứng đáng nghi

Giả sử một API tìm danh sách hóa đơn nội bộ ở **staging có dữ liệu tổng hợp**. Code Java/Spring rút gọn:

~~~java
// Example: code CỐ Ý KHÔNG AN TOÀN để đọc dataflow.
@GetMapping("/api/invoices/search")
List<InvoiceDto> search(@RequestParam String code) {
    return invoiceService.searchByCode(code);
}
~~~

~~~java
List<InvoiceDto> searchByCode(String code) {
    String sql = "SELECT id, code FROM invoices WHERE code = '" + code + "'";
    return jdbcTemplate.query(sql, invoiceRowMapper);
}
~~~

Đây là **mẫu ghép dữ liệu không tin cậy vào cú pháp SQL**. Một finding CodeQL path query hoặc Semgrep rule phù hợp có thể chỉ ra source ở controller và sink tại lời gọi JDBC. Trong khi đó, ZAP có thể gắn alert cho URL **GET /api/invoices/search** sau khi gửi input thử được phê duyệt.

### Bảng hai observations trước khi ghép

| Thuộc tính | S-101 — SAST | D-201 — DAST |
| --- | --- | --- |
| Công cụ | CodeQL (minh họa) | ZAP (minh họa) |
| Định vị | InvoiceRepository.java, dòng ghép SQL và query | GET /api/invoices/search, tham số code |
| Phiên bản | Commit example-c1 | Deploy staging example-d1 |
| Bằng chứng | Code path request → query text → JDBC | Response thay đổi bất thường khi request test |
| Điều **chưa biết** | Route này có chạy trên deploy d1? | Vì sao response khác? DB error, validation, proxy hay query? |
| Kết luận ban đầu | Code đáng nghi, cần sửa | Hành vi cần xác minh, không mặc nhiên exploit |

**Không tự tạo payload khai thác để “đánh dấu match”**. Trong ví dụ học tập này, có thể kiểm chứng thiết kế bằng **code review + integration test** cho query parameterization, và dùng request nghiệp vụ vô hại trên dữ liệu staging để đối chiếu route/response.

### Các bước liên kết có căn cứ

1. Xác nhận deploy **example-d1 được build từ commit example-c1** hoặc xác định khác biệt cụ thể.
2. Xác nhận gateway route và controller thực sự xử lý **GET /api/invoices/search**.
3. Theo CodeQL path tới hàm **searchByCode** và lệnh JDBC được dùng ở request này.
4. Kiểm tra schema/validation và các biện pháp khác: đầu vào được đưa vào **SQL text** hay **bound parameter**?
5. Xem response trong ZAP và log staging an toàn: request nào tạo hành vi khác, có phải do query không?
6. Đánh giá dữ liệu/permission: principal có được tìm invoices này không; tác động rò rỉ hoặc sửa dữ liệu có căn cứ không?
7. Chỉ khi đủ evidence mới liên kết **S-101 ↔ D-201** là cùng root cause. Nếu DAST chỉ gặp lỗi gateway, đánh dấu **not-related** nhưng vẫn sửa/triage SAST độc lập.

### Sửa và retest

~~~java
List<InvoiceDto> searchByCode(String code) {
    String sql = "SELECT id, code FROM invoices WHERE code = ?";
    return jdbcTemplate.query(sql, invoiceRowMapper, code);
}
~~~

**Parameter binding** giữ code ở vai trò giá trị thay vì cấu trúc SQL. Cần test SQL template/arguments, kiểm tra quyền theo tenant nếu có, rồi retest **cùng endpoint, role và bản deploy đã sửa**. Một kết quả ZAP không còn alert chỉ có ý nghĩa nếu phép test thật sự được chạy, trong phạm vi tương đương.

**Kết luận đúng:** hai observations có thể hỗ trợ cùng giả thuyết injection. Không gọi chúng **tương đương** cho tới khi code path, behavior và root cause được kiểm chứng.

## 8. Ví dụ B — Semgrep/CodeQL báo DOM XSS, ZAP chỉ thấy marker phản chiếu

Một component JavaScript:

~~~javascript
const text = new URLSearchParams(window.location.search)
  .get("notice") || "";

const banner = document.querySelector("#notice");
banner.innerHTML = text; // HTML parsing sink.
~~~

Semgrep có thể match **banner.innerHTML = text**, còn CodeQL có thể mô hình hóa **location.search → text → innerHTML**. ZAP hoặc browser test trên staging nhận thấy một chuỗi marker vô hại được phản chiếu:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

### Những trường hợp khác nhau cần phân biệt

| Quan sát runtime | Điều có thể suy ra | Điều chưa được chứng minh |
| --- | --- | --- |
| Marker xuất hiện trong JSON response | Dữ liệu được API trả lại | Dữ liệu có được đưa vào DOM HTML sink không |
| Marker xuất hiện trong HTML **đã escape** | Response có phản chiếu nhưng thể hiện như text | XSS không tự phát sinh từ reflection này |
| Marker tạo một node em trong DOM | Dữ liệu được parse thành HTML tại điểm render | Chưa tự chứng minh script ngoài ý muốn đã chạy |
| Browser test đi tới đúng component và innerHTML nhận dữ liệu URL | Runtime củng cố SAST source→sink path | Mức tác động và các lớp bảo vệ vẫn cần đánh giá |
| ZAP không có XSS alert | Chưa có alert trong phạm vi/rule đã chạy | Không chứng minh component an toàn |

**Cách sửa nếu chức năng chỉ cần text:** dùng **banner.textContent = text**, rồi test rằng marker được hiển thị nguyên văn và không sinh node HTML. Không coi “ZAP không báo” là lý do bỏ qua một sink có dataflow rõ.

### SAST có thể có hai alerts độc lập

Nếu một component khác cũng dùng innerHTML với nguồn riêng, **cùng CWE-79** không có nghĩa phải gộp. Ngay cả khi cùng thư viện frontend, hãy xác định source/sink và điểm sửa; việc dùng một sanitizer chung không tự làm mọi context an toàn.

## 9. Ví dụ C — DAST phát hiện sai phân quyền, SAST không báo

Một API tạo báo cáo dành cho role **ADMIN**; DAST dùng tài khoản **USER thử** và xác minh trên dữ liệu sandbox rằng request **đã tạo job** mặc dù theo policy phải bị từ chối.

~~~text
DAST observation D-301 (minh họa)
Principal : user-test, authorities=[profile:read]
Operation : POST /api/admin/reports/jobs
Expected  : rejected, 0 jobs created
Observed  : accepted, 1 synthetic job created
Evidence  : redacted HTTP pair + sandbox queue audit ID
~~~

Kết quả SAST có thể **không tìm thấy** vì:

- Rule set không có kiểm tra Broken Function Level Authorization.
- Permission được cấu hình ở gateway hoặc policy engine mà scanner chưa mô hình hóa.
- Controller dùng annotation nhưng đường gọi khác bỏ qua bảo vệ.
- Quyền phụ thuộc dữ liệu runtime hoặc tenant/feature flag.
- Build hoặc module chứa code chưa được đưa vào phân tích.

Đây **không phải mâu thuẫn bắt buộc**. Nếu bằng chứng DAST xác minh đúng principal, policy, request và side effect, có thể có **vấn đề quyền thật** dù Semgrep/CodeQL không báo gì. Người triage cần lần theo controller → service → worker/policy để tìm nguyên nhân.

**Không đồng nhất quyền với status HTTP:** 200/202 chưa đủ nếu không có side effect; 403 cũng chưa chứng minh an toàn nếu job đã được tạo trước khi trả lỗi. Điều kiện truy cập phải được kiểm chứng ở đúng ranh giới nghiệp vụ.

## 10. Ví dụ D — ZAP cảnh báo cookie nhưng SAST code không có dấu vết

ZAP quan sát header trên staging:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: session=REDACTED_TEST_VALUE; Path=/; HttpOnly; SameSite=Lax
~~~

Giả sử finding cho biết cookie phiên được phát hành **không có Secure** tại điểm ZAP quan sát. Không thể tự động ghép với một finding SAST về **một cookie khác** hoặc một lời gọi setCookie(...) trong file controller chỉ vì cùng loại lỗi.

Có thể cần kiểm tra:

1. Cookie này có thật là **session cookie nhạy cảm** không?
2. Cookie phát hành bởi application, gateway, IdP hay reverse proxy?
3. Header ở browser cuối có khác ở proxy/hop đã được scanner ghi nhận không?
4. Môi trường có HTTPS/TLS và chính sách cookie nào?
5. Commit và config infrastructure liên quan có được SAST quét không?

Nếu source repository không có dòng phát hành cookie này, kết quả SAST “không có finding” **không phủ định quan sát runtime**. Ngược lại, khi thấy một cookie flag khác với một cookie khác trong mã, không được tuyên bố hai finding là cùng lỗi.

## 11. Bốn tổ hợp kết quả và cách diễn giải

| SAST | DAST | Cách diễn giải an toàn | Bước tiếp theo |
| --- | --- | --- | --- |
| Có finding | Có alert phù hợp | **Ứng viên liên kết**, chưa mặc định cùng nguyên nhân | Đồng bộ revision, route, source/sink, runtime evidence |
| Có finding | Không có alert | SAST có thể đúng; DAST chưa tới code hoặc rule không phù hợp | Kiểm tra scope, role, dữ liệu test và path được chạy |
| Không có finding | Có alert | DAST có thể thấy runtime/config/logic mà SAST bỏ sót | Xác minh hành vi, tìm code/config owner và coverage SAST |
| Không có finding | Không có alert | **Không tìm thấy trong phạm vi đã kiểm tra**, không chứng nhận an toàn | Kiểm tra coverage, ruleset, auth, build và test plan |

Với cả bốn trường hợp, hãy tách thêm:

- **Có quét đủ không?** Build SAST thành công? ZAP có đăng nhập đúng? Passive queue/active rules có hoàn tất?
- **Bản mã và deploy có khớp không?**
- **Đơn vị kiểm thử có khớp không?** Role, operation, tham số, tenant, dữ liệu, feature flag?
- **Hai rule có thực sự kiểm tra cùng điều kiện không?**

### Vì sao không nên “lấy trung bình severity”?

Semgrep severity có thể là **ERROR/WARNING/INFO**; CodeQL query metadata có cấp độ/precision; ZAP có **risk/confidence** theo rule. Các nhãn không nằm trên một thang đo thống nhất. Không nên quy “High + Low = Medium” hoặc tự động tăng mức vì có hai tool cùng báo.

**Tác động thực tế** phải dựa trên mức phơi lộ, loại dữ liệu, quyền, khả năng tiếp cận, tác dụng phụ, biện pháp hiện có và chính sách tổ chức. **Confidence của mối tương quan** cũng không phải **severity của lỗ hổng**.

## 12. Ghi lại mối tương quan như một giả thuyết có thể kiểm toán

Một bản ghi chuẩn hóa nội bộ nên giữ **hai observations tách biệt** và một thực thể liên kết:

~~~yaml
correlation_case:
  id: "CORR-DEMO-001"
  status: "candidate"
  hypothesis: >-
    SAST dynamic-SQL finding và DAST search response có thể
    cùng liên quan OrderRepository.searchByCode.

  observations:
    - observation_id: "S-101"
      tool: "CodeQL"
      evidence_type: "static-dataflow"
      source_rule_id: "example/java/dynamic-sql"
      repository: "demo-orders"
      commit: "example-c1"
      primary_file: "src/main/java/demo/repo/OrderRepository.java"
      primary_line: 58
      evidence_ref: "secure-evidence://S-101"
    - observation_id: "D-201"
      tool: "ZAP"
      evidence_type: "http-observation"
      alert_id: "example-alert"
      environment: "isolated-staging"
      deployment: "example-d1"
      operation: "GET /api/orders/search"
      test_role: "customer-test"
      evidence_ref: "secure-evidence://D-201"

  links_under_review:
    - "deployment example-d1 contains commit example-c1?"
    - "GET search operation reaches OrderRepository.searchByCode?"
    - "DAST response is caused by that dynamic SQL construction?"

  evidence:
    same_cwe: true
    source_to_route_mapping_verified: false
    build_provenance_verified: false
    runtime_behavior_attributed_to_sink: false

  triage:
    verdict: "needs-information"
    root_cause_confirmed: false
    owner: "orders-security-review"
    next_action: "Verify deployment provenance and route-to-sink path"

  remediation:
    fix_plan: "Parameterize SQL after code-path verification"
    retest_required_for:
      - "GET /api/orders/search, customer-test"
    status: "not-started"
~~~

**Đây là YAML quản trị nội bộ minh họa, không phải cấu hình mà Semgrep, CodeQL hoặc ZAP tự hiểu.** Các trường giá trị false thể hiện những điều **chưa được chứng minh**, không khẳng định liên hệ sai. Không gán true khi chưa có bằng chứng riêng.

### Không biến giá trị suy luận thành dữ kiện công cụ

Những trường do công cụ gốc ghi (**raw fields**) và những trường do người phân tích bổ sung (**derived fields**) nên được lưu riêng. Ví dụ:

- Raw: rule ID, file line, HTTP method/URL, tool severity, HTTP request ID.
- Derived: controller mapping, suspected root cause, business impact, severity triaged, reviewer verdict.

Với mỗi derived field quan trọng nên có **nguồn chứng minh, người xác nhận và thời điểm**. Không chép một URL suy đoán vào trường **observed_url** của SAST rồi để dashboard tưởng scanner đã kiểm tra runtime.

## 13. Xác định danh tính issue khi gộp hoặc liên kết

**Fingerprint** của Semgrep/CodeQL hoặc ID alert của ZAP hữu ích để theo dõi **observation** nhưng không nhất thiết là ID của **verified issue**. Một fingerprint có thể đổi sau refactor; ngược lại, các finding cùng rule/file có thể có hai source–sink độc lập.

### Các thực thể cần ID riêng

| ID | Định danh điều gì? | Có thay đổi khi nào? |
| --- | --- | --- |
| **Observation ID** | Một kết quả gốc từ một tool/run | Tool chạy lại có thể tạo bản ghi mới |
| **Correlation ID** | Một giả thuyết/nhóm quan sát đang đối chiếu | Có thể thêm/bớt thành viên khi review |
| **Verified issue ID** | Một root cause/trường hợp bảo mật đã xác minh theo policy | Duy trì qua nhiều tool/run nếu cùng issue |
| **Fix/retest ID** | Một bản sửa và lần chứng minh khắc phục | Mới cho từng commit/build/retest phù hợp |
| **Exception ID** | Quyết định chấp nhận rủi ro có thẩm quyền | Có owner, phạm vi, điều kiện và ngày hết hạn |

Khi gộp ticket, **không xóa source evidence**. Ticket issue nên liên kết mọi observation đã góp bằng chứng và mọi endpoint phải retest. Nếu sau đó phát hiện một trong các observation do nguyên nhân khác, cần **tách** mà vẫn lưu lịch sử.

### Những trường hợp không nên gộp

- Hai CWE giống nhau nhưng hai sink ở hai repository độc lập.
- Một endpoint có hai tham số dẫn đến hai truy vấn động khác nhau.
- ZAP thấy cookie thiếu Secure trong proxy, Semgrep thấy hàm tạo cookie không liên quan.
- SAST báo SQL injection ở nhánh admin, DAST báo response lỗi của route guest không đi qua nhánh đó.
- Hai kết quả khác commit nhưng chưa kiểm chứng thay đổi giữa hai bản.

### Những trường hợp có thể gộp sau xác minh

- CodeQL và Semgrep cùng chỉ ra một sink và một source trong đúng commit; root cause/fix giống nhau.
- Ba route DAST khác nhau đều dùng một helper render HTML không an toàn đã được xác minh.
- SAST chỉ ra serializer trả entity; DAST/API test xác nhận **chính** endpoint đó trả các trường cấm từ serializer này.

**Gộp để quản lý không đồng nghĩa bỏ qua phạm vi test:** một issue có thể cần danh sách dài các caller, role, tenant và URL cần retest.

## 14. Quy trình triage hai chiều

~~~mermaid
flowchart TD
    A["Nhận SAST/DAST observations"] --> B["Lưu nguyên dữ liệu nguồn, redact secrets"]
    B --> C["Xác nhận scan coverage và đúng revision/deploy"]
    C --> D["Chuẩn hóa rule, locations, route và principal"]
    D --> E["Đề xuất correlation candidates"]
    E --> F{"Có mapping source→route→sink và evidence?"}
    F -->|Chưa| G["Needs information: test/build/route mapping"]
    F -->|Không| H["Not related: xử lý độc lập"]
    F -->|Có| I["Review root cause + runtime behavior"]
    I --> J{"Cùng nguyên nhân đã được xác minh?"}
    J -->|Chưa| G
    J -->|Không| H
    J -->|Có| K["Linked-confirmed; issue và phạm vi"]
    K --> L["Ưu tiên, owner, fix, tests, retest"]
~~~

### Bước 1 — Giữ nguyên chứng cứ

Lưu bản ghi SAST với **tool/version/rule/commit/file/line/trace** và bản ghi DAST với **tool/version/URL/method/role/deploy/request/response**. Che Authorization, Cookie, API key, session và dữ liệu cá nhân thật trước khi đưa vào hệ thống theo dõi. Giữ một **reference tới artifact được phân quyền** thay vì sao chép raw request nhạy cảm vào ticket công khai.

### Bước 2 — Đánh giá chất lượng từng finding độc lập

Đối với SAST: rule là pattern hay taint? Đường source→sink thực sự hợp lý? Có sanitizer/authorization ngoài mô hình? Đối với DAST: response là gì, có side effect thật không, scanner có quyền và dữ liệu đúng không? Nếu một observation là false positive đã xác minh, không cần ép nó vào một finding còn lại chỉ để được “đồng thuận”.

### Bước 3 — Đối chiếu bản mã và runtime

Kiểm tra build/deploy provenance, route, function và feature flag. Nếu không xác minh được, ghi **candidate + needs information**. Đừng sử dụng mốc thời gian quét hoặc tên service như bằng chứng đủ.

### Bước 4 — Tìm nguyên nhân thay thế

Một phản hồi khác thường trong ZAP có thể do:

- Validation trả lỗi trước khi vào repository.
- Proxy/gateway đổi response hoặc cookie header.
- WAF/quota/rate limiting.
- Session hết hạn, redirect tới login, dữ liệu fixture không phù hợp.
- Cache hoặc async worker.
- Một sink thứ hai trong cùng endpoint.

Nếu một giả thuyết không giải thích được evidence, **không cưỡng ép gộp**. Tách rõ điều gì chỉ là hiện tượng và điều gì thực sự xuất phát từ code defect.

### Bước 5 — Đặt verdict riêng cho finding và mối liên hệ

| Thuộc tính | Ví dụ giá trị | Không được nhầm với |
| --- | --- | --- |
| SAST verdict | true-positive / false-positive / needs-information | DAST verdict |
| DAST verdict | verified-behavior / inconclusive / false-positive | SAST verdict |
| Correlation status | candidate / linked-confirmed / not-related | Remediation status |
| Issue risk | mức ảnh hưởng đã triage | Tool severity |
| Fix status | open / fixed-pending-retest / verified-fixed | “Alert không còn hiển thị” |

### Bước 6 — Chứng minh sửa đúng nguyên nhân

Khi có issue liên kết, xác định **vị trí sửa chung** hoặc nhiều vị trí sửa nếu cần; test:

- Unit/integration test cho điều kiện SAST báo.
- DAST/API/browser regression test cho operation và role đã quan sát.
- Các route/caller khác chia sẻ root cause.
- Đúng commit/build/deploy đã sửa.
- Không có scan incomplete và không vượt scope.

## 15. Ưu tiên: không cộng số lượng alert thành mức độ nghiêm trọng

Hai scanner cùng báo có thể tăng **độ chắc chắn trong triage** nếu hai bằng chứng độc lập và tương thích. Nhưng số lượng scanner không phải phép tính rủi ro. Một vấn đề có **một** DAST observation chứng minh truy cập chéo tenant có thể cần ưu tiên cao hơn **mười** pattern matches chưa được xác minh.

### Yếu tố ưu tiên theo ảnh hưởng thực

| Nhóm yếu tố | Câu hỏi |
| --- | --- |
| Tài sản/dữ liệu | Có token, dữ liệu tài chính, thông tin riêng tư, dữ liệu tenant khác không? |
| Quyền và bề mặt | Anonymous/user thường/admin? Internet, intranet hay staging riêng? |
| Tác động | Đọc, sửa, xóa, leo quyền, chiếm phiên, gián đoạn dịch vụ? |
| Khả năng tiếp cận | Route/feature có bật, input có tới sink, guard có hiệu lực? |
| Phạm vi | Một endpoint hay helper chung nhiều service/tenant? |
| Kiểm soát bù trừ | WAF, CSP, database permissions, rate limit có thực và phù hợp không? |
| Chất lượng bằng chứng | Đã review code, test runtime, side effect và đúng revision chưa? |
| Thời hạn xử lý | Chính sách nội bộ, cam kết sản phẩm, release gần kề? |

**Severity khác confidence.** Severity nói về ảnh hưởng; confidence nói về độ chắc chắn của đánh giá; correlation status nói hai observations có liên hệ thế nào. Không tự động tăng severity khi tìm thấy CWE trùng và không hạ severity vì DAST im lặng.

### Ưu tiên trước khi kết luận tương quan

Nếu DAST đã xác minh một lỗi lộ dữ liệu nhạy cảm nhưng chưa biết file code, **vẫn tạo issue và ưu tiên** theo ảnh hưởng, không đợi gắn được SAST ID. Nếu SAST có dynamic SQL rõ ràng nhưng DAST chưa tới endpoint, vẫn có thể **sửa thiết kế code** ngay; correlation là công việc hỗ trợ, không phải điều kiện cần cho mọi remediation.

## 16. SAST/DAST không đồng nhất về coverage và “bằng chứng âm tính”

### 16.1. Khi SAST không có finding

Để diễn giải đúng, hãy xem:

- Ngôn ngữ và module liên quan có được quét không?
- CodeQL database có build/extract đủ source không?
- Semgrep ruleset có source/sink/framework model phù hợp không?
- Có file bị exclude, generated code, dependency, wrapper không được theo dõi?
- Có parse error, timeout hoặc rule bị disable không?

**Không có finding** chỉ là **không quan sát thấy điều kiện được rule tìm trong phạm vi đã phân tích**. Nó không chứng minh ứng dụng không có lỗ hổng.

### 16.2. Khi DAST không có alert

Xem:

- Scanner có tới đúng URL + method + operation + role không?
- Đăng nhập có thành công và session còn hiệu lực không?
- Dữ liệu fixture có đi vào đường xử lý nguy hiểm không?
- Rule DAST có phù hợp kiểu input/JSON/GraphQL/SPA không?
- Có WAF, cache, CSRF, rate limit hoặc redirect làm thay đổi request không?
- Active scan/passive queue có chạy hết trong giới hạn không?

DAST không báo alert **không phải bằng chứng endpoint an toàn**, đặc biệt khi test không chạm tới sink hoặc không biết expected authorization.

### 16.3. Khi các kết quả trái chiều

Ghi một **coverage matrix** thay vì chọn bên thắng:

| Operation | SAST code path | DAST role | DAST reached? | Relevant rule ran? | Coverage gap |
| --- | --- | --- | --- | --- | --- |
| GET /api/invoices/search | Có controller → JDBC path | customer-test | Có | Chưa rõ | Cần xác nhận active rule và fixture |
| POST /api/admin/reports/jobs | Authz ở service/worker chưa được model | user-test | Có | API contract test đã chạy | Kiểm tra side effect |
| GET /api/internal/debug | Có code nhưng feature flag tắt trên staging | admin-test | Không | Không | DAST chưa thể đánh giá path này |
| GET /account | Cookie từ proxy ngoài repo app | customer-test | Có | ZAP passive có quan sát | SAST không bao phủ proxy config |

Các giá trị trên là **tình huống minh họa**, không phải kết quả scan thật.

## 17. Báo cáo liên kết cho developer, security và vận hành

Một ticket đối chiếu cần làm rõ không chỉ “hai tools đều báo SQLi”, mà còn:

~~~text
Issue               : Possible dynamic SQL in invoice search
Correlation         : CORR-DEMO-001 — candidate, NOT verified equivalent
SAST observation    : CodeQL S-101, commit example-c1
DAST observation    : ZAP D-201, deploy example-d1

SAST evidence       : HTTP parameter may flow to constructed SQL query
DAST evidence       : HTTP response differs on an approved test request
Known difference    : Deploy-to-commit mapping not verified
Other explanations  : Validation, gateway, alternate query path possible

Next verification   : Map deploy to commit; trace route to JDBC query
Current verdict     : needs-information
Proposed remediation: Use SQL parameter binding if construction confirmed
Acceptance criteria : Bound parameter verified in tests and endpoint retested
Owner               : invoice-platform
Evidence storage    : restricted references, no secrets in ticket
~~~

Đây là **mẫu ticket đang điều tra**, không phải finding đã được chứng minh. Khi xác minh xong, cập nhật riêng từng observation, trạng thái liên kết và kết luận issue. Không biến phần “proposed remediation” thành xác nhận nguyên nhân nếu mapping chưa đủ.

### Vai trò phối hợp

- **Developer:** xác minh route/call graph/dataflow, sửa tại root cause, viết unit/integration tests.
- **Security:** xác minh rule/evidence, phân loại tác động, bảo đảm kết luận không bị suy diễn, thống nhất policy gate.
- **Operations/Platform:** xác minh image/deploy/gateway/feature flag và hành vi runtime, hỗ trợ quan sát staging.
- **Product/Data owner:** xác nhận quyền và mức nhạy cảm của dữ liệu, hậu quả nghiệp vụ.

Owner có thể là một người hoặc nhóm đầu mối; vẫn cần ghi **ai chịu trách nhiệm next action và hạn rà soát**.

## 18. Thiết kế CI/CD để liên kết chứ không “đếm cặp”

~~~mermaid
flowchart LR
    A["PR / commit"] --> S["Semgrep + CodeQL (SAST)"]
    S --> B["Build + image provenance"]
    B --> D["Deploy staging"]
    D --> Z["ZAP + API/browser tests (DAST)"]
    S --> N["Chuẩn hóa static observations"]
    Z --> M["Chuẩn hóa dynamic observations"]
    N --> C["Correlation candidates có điều kiện"]
    M --> C
    B --> C
    C --> T["Triage: code path, runtime, role, root cause"]
    T --> G{"Policy gate và coverage check"}
    G -->|Không đạt| F["Fix + retest"]
    F --> A
    G -->|Đạt| R["Lưu evidence và release"]
~~~

### 18.1. Điều pipeline cần lưu

- **SAST:** tool version, ruleset/query pack, commit, scan root, languages, excludes, errors, SARIF/JSON.
- **Build:** artifact version/image digest, source revision, dependency/config revision khi phù hợp.
- **DAST:** target, environment, deployed build, tool/scan policy, auth role, route/method/operation coverage, request/response đã redacted.
- **Correlation:** candidate links, lý do link, mapping được xác minh, điều chưa rõ, ai review.
- **Triage:** verdict từng finding, root cause, impact, owner, ưu tiên, ngoại lệ có hạn.
- **Retest:** code fix commit, deploy mới, test IDs, kết quả cho mọi route/role liên quan.

### 18.2. Gate dựa trên điều kiện đã xác minh

| Trạng thái | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **SAST_COMPLETED** | Rule chạy đủ theo scope SAST đã định | Chấp nhận đầu vào cho triage, không tự chứng nhận code an toàn |
| **DAST_COMPLETED** | DAST chạy đủ operation/role theo plan | Chấp nhận evidence runtime, không tự chứng nhận toàn ứng dụng |
| **INCOMPLETE_COVERAGE** | Thiếu build/route/role/rule hay scan timeout | Báo thiếu, bổ sung kiểm thử; không gộp vào pass |
| **CORRELATION_CANDIDATE** | Có dấu hiệu liên hệ nhưng chưa xác minh | Điều tra, không tự động đóng finding |
| **CORRELATION_CONFIRMED** | Mapping và root cause đã có bằng chứng | Có thể quản lý dưới một verified issue |
| **CONFIRMED_SECURITY_ISSUE** | Vi phạm policy được xác minh | Xử lý theo severity/ưu tiên đã triage |
| **FIXED_PENDING_RETEST** | Có thay đổi code/config nhưng chưa chứng minh | Chạy lại SAST/DAST/test liên quan |
| **VERIFIED_FIXED** | Bản sửa và hành vi đã được kiểm chứng | Đóng issue nhưng giữ audit trail |
| **RISK_ACCEPTED** | Vấn đề thật được chấp nhận có thẩm quyền và hạn | Theo dõi owner, expiry và phạm vi |

Đừng gộp **“correlation confirmed”** với **“issue fixed”**. Xác minh rằng hai kết quả cùng root cause không có nghĩa root cause đã được sửa.

### 18.3. Đặc biệt cẩn trọng với auto-dedup

Một hệ thống dashboard có thể tự nhóm theo **CWE + endpoint** để giảm trùng. Nhóm đó nên chỉ là **suggested cluster**. Nếu dùng làm quy tắc xóa cảnh báo, nó có thể **gộp hai sink độc lập** trong cùng endpoint và che mất một lỗ hổng. Ngược lại, chỉ dùng file/line chính xác có thể **không gộp** những cảnh báo cùng helper sau khi đổi số dòng.

Giải pháp thực tế là giữ **raw observations bất biến**, có **link relation với bằng chứng**, cho phép **split/merge có lịch sử**, và không xóa các yêu cầu retest theo route/role.

## 19. Kiểm thử hồi quy sau khi hai phía được liên kết

Một bộ retest đúng nên có **ít nhất hai mục tiêu độc lập**:

1. **Static condition:** mã còn cho dữ liệu không tin cậy đi vào sink theo cách nguy hiểm không?
2. **Runtime condition:** với đúng endpoint/role/data test, hành vi sai trước đó có còn không?

### Ví dụ DOM XSS với unit test

~~~javascript
function showNotice(target, value) {
  target.textContent = value;
}

test("untrusted notice is shown as text", () => {
  const target = document.createElement("div");
  const marker = "<em>qa-marker-001</em>";

  showNotice(target, marker);

  expect(target.textContent).toBe(marker);
  expect(target.querySelector("em")).toBeNull();
});
~~~

**Test này xác minh** một biện pháp sửa cho text-only banner, không tự chứng minh mọi trang hoặc mọi cơ chế XSS đều an toàn.

### Ví dụ API phân quyền theo dữ liệu thử

~~~text
Given  : principal user-test không có report:generate
When   : POST /api/admin/reports/jobs ở isolated staging
Then   : bị từ chối và số job được tạo phải bằng 0

Given  : principal admin-test có report:generate
When   : gửi request sandbox hợp lệ
Then   : được phép, tạo đúng job tổng hợp đã duyệt
~~~

Không dùng HTTP 403 là assertion duy nhất nếu thao tác ghi có thể xảy ra **trước khi trả lỗi**. Phải kiểm tra queue/database/audit trên fixture.

### Ma trận retest cho issue liên kết

| Nguồn | Retest | Điều kiện PASS |
| --- | --- | --- |
| Semgrep finding | Rule/path trên commit sửa | Pattern nguy hiểm được xử lý đúng nguyên nhân; scanner chạy đủ |
| CodeQL path | Query/source–sink sau rebuild | Không còn đường nguy hiểm do biện pháp thật, không phải ruleset bị tắt |
| ZAP/API finding | Cùng role, operation, fixture, bản deploy mới | Hành vi không còn vi phạm policy, không gây tác động ngoài phạm vi |
| Các route khác dùng chung helper | Integration/browser test | Không còn đường lỗi và chức năng hợp lệ vẫn hoạt động |
| Pipeline metadata | Compare coverage/build provenance | Không có thiếu role, module, scan rule hoặc lỗi build bị giấu |

**Một fix code ở commit mới nhưng ZAP vẫn quét bản deploy cũ không phải retest của fix.** Tương tự, DAST sạch trên bản mới không chứng minh một SAST rule đã chạy đúng nếu scanner bỏ module.

## 20. Bài tập tình huống: sáu quan sát, không phải sáu lỗ hổng độc lập

Giả sử có sáu kết quả **giả định** trong môi trường demo:

| ID | Nguồn | Vị trí và bằng chứng |
| --- | --- | --- |
| S1 | Semgrep | src/ui/banner.js:18 dùng innerHTML |
| S2 | CodeQL | location.search → src/ui/banner.js:18 innerHTML ở commit c1 |
| D1 | ZAP | GET /notices phản chiếu marker trong HTML response ở deploy d1 |
| D2 | Browser test | /notices dùng marker và tạo một node em trong DOM ở deploy d1 |
| S3 | CodeQL | OrderRepository.java:58 xây SQL động ở commit c2 |
| D3 | ZAP | GET /api/orders/search trả HTTP 500 trong một request staging ở deploy d1 |

### Câu hỏi

1. Có nên gộp **S1 và S2** ngay khi cùng file/line không?
2. **D1** đã chứng minh XSS chưa?
3. **D2** hỗ trợ nhận định gì mạnh hơn D1?
4. **S3 và D3** cùng endpoint/tên SQL có chắc là cùng vấn đề không?
5. Nếu deploy d1 được build từ commit c1, có nên tự ghép S3 ở c2 với D3 không?
6. Có thể đóng tất cả báo cáo sau khi sửa banner.js rồi thấy Semgrep không còn báo không?

### Đáp án tham khảo

**1.** Có thể tạo **candidate cluster** vì cùng sink/commit, nhưng vẫn phải xem Semgrep chỉ match cấu trúc hay CodeQL có cùng source và root cause. Nếu cùng nguyên nhân đã xác minh, gộp ticket có giữ hai evidence.

**2.** Chưa. Marker xuất hiện trong HTML response có thể được escape hoặc chỉ là dữ liệu chưa đi tới sink.

**3.** D2 cho thấy dữ liệu được **parse thành HTML node** trong DOM trên đường kiểm thử đó; nó củng cố khả năng dữ liệu đi tới HTML parsing sink. Tuy nhiên không tự chứng minh script đã thực thi hoặc mọi lớp phòng vệ đều thất bại.

**4.** Không. HTTP 500 có thể do validation, database, gateway hoặc lỗi khác. Cần route mapping, request/response, code path và nguồn lỗi.

**5.** Không. Commit c2 có thể không nằm trong deploy d1. Phải có **build provenance** và kiểm tra thay đổi giữa c1/c2 trước khi liên kết.

**6.** Không. Phải retest hành vi ở /notices trên bản deploy sửa, kiểm tra rule/coverage CodeQL và xử lý riêng S3/D3. Việc một Semgrep alert biến mất **không xác nhận** mọi issue liên quan đã được sửa.

### Bài tập thực hành bổ sung

Hãy lập một bảng correlation gồm các cột:

~~~text
Correlation ID | Observation IDs | Hypothesis
Evidence verified | Evidence missing | Relationship status
Owner | Next check | Expected retest | Deadline
~~~

Một lời giải tốt sẽ không gán **linked-confirmed** cho mọi cặp cùng CWE. Đối với S3/D3 thiếu build/route/evidence, giữ **candidate** hoặc **not-related** sau khi điều tra, không tự thêm URL quan sát vào finding CodeQL.

## 21. Những lỗi triage thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Cùng CWE nghĩa là cùng lỗ hổng | Gộp hai root cause độc lập | Ghép theo evidence/call path và bản deploy |
| Hai tool cùng báo High nên tăng risk | Đếm trùng severity | Đánh giá tác động nghiệp vụ riêng |
| DAST không có alert → SAST false positive | Bỏ sót nhánh không được kiểm thử | Xem coverage/role/rule/fixture và code path |
| SAST không có finding → DAST sai | Bỏ qua runtime/config hoặc rule thiếu | Xác minh HTTP/side effect và SAST scope |
| Ghép URL với file dựa vào tên | Mapping sai service/route | Đối chiếu router, gateway, build và telemetry được phép |
| Chỉ so cùng branch hoặc ngày | Bản mã/deploy không tương đương | Dùng commit/image digest/deploy provenance |
| Coi 200/500 là proof injection | False positive do lỗi khác | Xác định cause, parameter, DB/runtime evidence |
| Coi marker reflected là XSS | Suy diễn mức độ | Đọc HTML context, DOM và phòng vệ |
| Coi HTTP 403 là authorization PASS | Có thể do CSRF hoặc side effect trước lỗi | Test principal/permission và trạng thái |
| Gộp alert rồi xóa evidence gốc | Mất khả năng audit/retest | Giữ raw observations và link lịch sử |
| Coi correlation confirmed là fixed | Đóng ticket quá sớm | Trạng thái liên kết khác trạng thái remediation |
| Chỉ retest một URL của helper chung | Các route khác vẫn lỗi | Test mọi caller/route/role liên quan |
| Chạy DAST quá phạm vi để chứng minh | Gây tải hoặc thay đổi dữ liệu | Staging có phép, dữ liệu giả, RPS/budget |
| Chép token hoặc PII vào ticket đối chiếu | Tạo sự cố mới | Redact, RBAC, retention và evidence refs |
| Chỉ dùng số findings giảm làm KPI | Báo cáo đẹp vì thiếu quét | Kiểm tra scan coverage, ruleset và chất lượng triage |

## 22. Checklist đối chiếu SAST–DAST trước khi bàn giao

**Quan sát gốc**

- [ ] Có tool/version/rule ID và raw result an toàn của từng bên.
- [ ] SAST có repository, commit, file/line, source–sink khi rule hỗ trợ.
- [ ] DAST có scheme/host, method, route, role, deploy và HTTP evidence.
- [ ] Đã che token, cookie, API key và dữ liệu cá nhân khỏi artifact công khai.
- [ ] Đã kiểm tra scan/build/parse/auth coverage và lỗi công cụ.

**Xác minh liên hệ**

- [ ] Không dùng chung CWE hoặc rule name làm bằng chứng đủ.
- [ ] Đã đối chiếu deploy/image → source revision; ghi mọi sai khác.
- [ ] Đã kiểm tra mapping route/controller/service/sink, không đoán từ tên URL.
- [ ] Đã xác minh role, tenant, fixture, feature flag và operation logic.
- [ ] Đã xem các nguyên nhân thay thế của hành vi DAST.
- [ ] Đã phân biệt source–sink tĩnh với request/response runtime.
- [ ] Đã xét quan hệ một–nhiều, nhiều–một và những finding không có cặp.

**Triage và khắc phục**

- [ ] Có correlation status riêng với verdict finding và fix status.
- [ ] Findings độc lập vẫn được xử lý dù chưa ghép được.
- [ ] True positive/false positive/needs information có lý do và evidence.
- [ ] Mức ưu tiên dựa trên tác động thực, không cộng số alert/severity.
- [ ] Nếu gộp ticket, đã giữ tất cả observation IDs, URL/caller và nguồn chứng cứ.
- [ ] Fix nhắm đúng root cause; có unit/integration regression tests.
- [ ] DAST retest chạy trên **bản deploy đã sửa** và đúng role/operation.
- [ ] Có owner, hạn, ngoại lệ có phê duyệt nếu chấp nhận rủi ro.

**CI/CD**

- [ ] Pipeline lưu ruleset, build provenance, scan scope và coverage.
- [ ] Không coi SAST hoặc DAST im lặng là bằng chứng âm tính tuyệt đối.
- [ ] Không để tool failure/incomplete auth/incomplete coverage thành PASS.
- [ ] Auto-correlation chỉ đề xuất liên kết khi evidence chưa đủ.
- [ ] Có lịch sử merge/split và cập nhật verdict khi thêm evidence mới.
- [ ] Dashboard có thể giải thích **vì sao** hai finding được liên kết.

## Ghi nhớ

**SAST và DAST bổ sung bằng chứng, không tạo ra hai bản sao tương đương của cùng một thực tế.** Semgrep và CodeQL quan sát **mã, vị trí và đường dữ liệu theo mô hình tĩnh**; OWASP ZAP quan sát **request/response và hành vi trên một bản deploy với vai trò, dữ liệu và phạm vi cụ thể**. Hãy coi liên kết giữa hai phía là **giả thuyết có kiểm chứng**, đối chiếu source revision, route, sink, principal, fixture và root cause trước khi gộp. **Cùng CWE không đủ để deduplicate, không có alert không đủ để phủ định lỗi và hai severity không được cộng/trung bình.** Giữ evidence gốc, trạng thái tương quan và trạng thái khắc phục riêng; ưu tiên theo tác động thật, rồi retest cả code lẫn các luồng runtime sau sửa. Đó là cách làm cho triage và CI/CD phản ánh đúng rủi ro thay vì chỉ tạo dashboard ít cảnh báo.
