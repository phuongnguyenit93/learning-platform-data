# Phân biệt phạm vi scanner hỗ trợ với khả năng của kiểm thử thủ công

Một báo cáo DAST ghi **“0 high alerts”** không có nghĩa ứng dụng đã được kiểm thử mọi chức năng, mọi vai trò hay mọi quy tắc nghiệp vụ. Scanner có thể hỗ trợ kiểm tra một loại điểm yếu nhưng chưa đến được URL liên quan, chưa đăng nhập đúng tài khoản, không tạo được dữ liệu cần thiết hoặc không có phép thử đủ ngữ cảnh. Ngược lại, kiểm thử thủ công có thể khám phá một luồng nghiệp vụ phức tạp, nhưng không tự động bảo đảm đã rà soát nhất quán hàng nghìn endpoint như một lượt scan lặp lại được.

Trong chương **Cơ chế DAST** của module **DEVSECOPS_SAST_DAST**, bài học này giúp phân biệt **khả năng được công cụ hỗ trợ**, **phạm vi scanner đã thực sự thực thi**, **khả năng kiểm thử thủ công** và **độ tin cậy của bằng chứng**. Ta dùng OWASP ZAP làm ví dụ DAST, đồng thời liên hệ Semgrep và CodeQL để hiểu cách kết hợp SAST/DAST trong CI/CD.

Sau bài học, bạn có thể:

1. Giải thích vì sao “công cụ hỗ trợ XSS/SQL injection” không đồng nghĩa “ứng dụng đã được kiểm tra XSS/SQL injection trên mọi đường chạy”.
2. Phân biệt **khám phá bề mặt**, **tạo trạng thái**, **gửi phép thử**, **quan sát phản hồi** và **xác minh kết quả**.
3. Xây ma trận bao phủ theo route, HTTP method, vai trò, đối tượng dữ liệu và trạng thái nghiệp vụ.
4. Nhận biết những bài toán mà DAST tự động thường làm tốt và những bài toán cần kiểm thử thủ công hoặc test nghiệp vụ có kịch bản.
5. Thiết kế kịch bản kiểm thử có xác thực cho REST API, SPA, GraphQL hoặc các luồng nhiều bước khi được phép.
6. Đọc báo cáo scanner, xác minh cảnh báo sai và tránh kết luận “an toàn” từ một lượt scan không đủ phạm vi.
7. Kết hợp scan tự động, test nghiệp vụ và rà soát thủ công trong pipeline với giới hạn an toàn rõ ràng.

## 1. Bốn câu hỏi khác nhau đằng sau câu “scanner kiểm được không?”

Khi đánh giá một scanner, đừng chỉ hỏi “có chức năng kiểm tra SQL injection không?”. Hãy tách bốn tầng:

| Tầng | Câu hỏi đúng | Ví dụ |
| --- | --- | --- |
| **Khả năng của công cụ (capability)** | Scanner có rule, engine hoặc tiện ích hỗ trợ loại kiểm tra này không? | ZAP có những phương thức kiểm tra ứng dụng HTTP, passive/active scan và công cụ khám phá |
| **Cấu hình và phạm vi (configuration/scope)** | Lượt chạy này đã bật đúng rule, chọn host, method, context và tài khoản nào? | Job chỉ bật baseline/passive trên trang công khai |
| **Mức thực thi thực tế (execution/reachability)** | Scanner đã gửi request và quan sát **đúng route, vai trò, trạng thái** cần kiểm chưa? | Scanner bị chuyển tới login, không đọc được `/api/orders/{id}` |
| **Bằng chứng và kết luận (verification)** | Kết quả có chứng minh một vi phạm hoặc chứng minh phép thử đã đạt yêu cầu không? | Hai tài khoản test xác nhận Alice không thể đọc đơn Bob |

Ví dụ một scanner có khả năng phát hiện mẫu lỗi SQL injection, nhưng trong lượt quét cụ thể:

- API chỉ xuất hiện trong tài liệu OpenAPI chưa được import.
- Endpoint cần quyền đăng nhập và scanner không có session.
- Request thiếu dữ liệu khiến controller trả lỗi validation trước khi đến database.
- Tác vụ scan là **passive**, không gửi đầu vào kiểm tra chủ động.
- Cấu hình đã vô hiệu hóa rule liên quan.
- Cảnh báo không xuất hiện vì sink và phản hồi khó quan sát từ bên ngoài.

Khi đó thông báo “không phát hiện SQL injection” chỉ mô tả **kết quả lượt kiểm tra**; nó không chứng minh toàn bộ ứng dụng không có loại lỗi ấy.

### 1.1. “Hỗ trợ giao thức” không phải “hiểu nghiệp vụ”

Scanner có thể hiểu HTTP, cookie, JSON, tham số và phản hồi. Nhưng nó không tự biết:

- Đơn hàng nào thuộc Alice, đơn nào thuộc Bob.
- Vai trò support của tenant A có được xem dữ liệu tenant B hay không.
- Trạng thái `PAID` có được quay lại `DRAFT` không.
- Giá sản phẩm hợp lệ phải tính ở server hay client.
- Người dùng được hủy đơn trước hay sau khi giao hàng.
- Một lời gọi API có gửi email hoặc thu tiền thật không.

Các quy tắc này thường phải được **cung cấp dưới dạng dữ liệu test, kịch bản, policy hoặc oracle xác nhận kết quả**. Người kiểm thử có thể suy luận từ yêu cầu nghiệp vụ và chủ động đặt câu hỏi, nhưng cũng cần kiến thức domain, thông tin hệ thống và bằng chứng.

### 1.2. Ba kiểu phát biểu cần phân biệt khi báo cáo

- **“Tool capable”**: sản phẩm có cơ chế/rule hỗ trợ một loại kiểm tra trong điều kiện thích hợp.
- **“Test executed”**: một phép thử xác định đã thực sự chạy trên target, với input và ngữ cảnh được ghi lại.
- **“Outcome validated”**: kết quả đã được đánh giá so với một kỳ vọng bảo mật rõ ràng, có bằng chứng.

Cách viết “DAST: PASS” mà không nêu ba ý này dễ gây hiểu nhầm.

## 2. DAST làm gì bên trong một lượt quét?

DAST (*Dynamic Application Security Testing*) tương tác với **ứng dụng đang chạy**. Một quy trình DAST web điển hình có thể gồm: xác định target, xây tập URL/endpoint, duy trì session, thu thập request/response, chạy các rule kiểm tra và xuất cảnh báo.

```mermaid
flowchart TD
    A["Target trong phạm vi được phép"] --> B["Khám phá URL/API: crawl, schema, script"]
    B --> C["Duy trì session, role, test data"]
    C --> D["Gửi request trong scope"]
    D --> E["Passive analysis trên traffic"]
    D --> F["Active checks khi được phê duyệt"]
    E --> G["Kết quả/alert + log độ bao phủ"]
    F --> G
    G --> H["Xác minh và triage"]
    H --> I["Regression test + báo cáo phạm vi còn thiếu"]
```

**Không phải công cụ hoặc cấu hình nào cũng đi qua đủ bước trên.** Chẳng hạn baseline scan có thể tập trung vào khám phá và passive analysis; kiểm thử quyền đối tượng cần thêm kịch bản đa người dùng; ứng dụng dùng WebSocket, GraphQL hoặc quy trình JavaScript phức tạp có thể cần hỗ trợ chuyên biệt và xác minh mức hỗ trợ của phiên bản đang dùng.

### 2.1. Khám phá bề mặt (discovery)

Nguồn khám phá có thể gồm:

- Link và form trong HTML.
- Request ghi nhận qua proxy khi người kiểm thử duyệt ứng dụng.
- JavaScript và trình duyệt điều khiển để tìm các hành động trong SPA.
- OpenAPI/Swagger hoặc các đặc tả API tương đương.
- Endpoint do đội phát triển cung cấp.
- Danh sách kịch bản từ integration tests.
- Traffic được ghi lại trong một luồng đăng nhập, đặt hàng hoặc phân quyền.

Điểm hạn chế: **chưa được phát hiện không đồng nghĩa không tồn tại**. Endpoint không có link, tính năng chỉ hiện sau khi đăng nhập, API gọi theo trạng thái hoặc đường chạy nền có thể nằm ngoài quá trình crawl ban đầu.

### 2.2. Đạt đến điểm cần kiểm (reachability)

Ngay cả khi biết URL, scanner vẫn có thể chưa đạt handler mong muốn vì:

- Không có cookie/token hoặc session đã hết hạn.
- Thiếu CSRF token đúng với request.
- Body chưa hợp lệ hoặc thiếu field bắt buộc.
- Thiếu dữ liệu nền: chưa có giỏ hàng, chưa có đơn, tài khoản chưa được cấp vai trò.
- Feature flag/tenant khác với môi trường kiểm thử.
- Gateway route khác hoặc redirect sang login.
- API chỉ cho phép gọi sau một bước xác nhận hoặc chuyển trạng thái.

Bởi vậy cần phân biệt **route được biết**, **request đã gửi** và **đường logic đích thực sự được thực thi**.

### 2.3. Tạo phép thử và quan sát

Một scanner có thể sử dụng các rule kiểm tra header, cookie, thông tin bị rò rỉ hoặc các dấu hiệu từ phản hồi; với active checks, công cụ có thể biến đổi input và so sánh kết quả. Nhưng không phải mọi điểm yếu đều tạo phản hồi HTTP dễ phân biệt.

Ví dụ lỗi BOLA: `GET /api/orders/B2` trả `200`. Nếu không biết người gọi là Alice và B2 thuộc Bob thì `200` có thể là **thành công hợp lệ** hoặc **lộ dữ liệu sai quyền**. Scanner cần **oracle bảo mật** để hiểu sự khác biệt.

## 3. Passive scan, active scan và kiểm thử thủ công

Đây là ba phương pháp có mục đích và tác động khác nhau.

| Phương pháp | Cách hoạt động | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Passive DAST** | Phân tích request/response đã quan sát mà không tự gửi payload tấn công chủ động | Phù hợp kiểm tra sớm; phát hiện một số header, cookie, dấu hiệu dữ liệu lộ | Không có đủ cơ sở để chứng minh phần lớn lỗi chỉ xuất hiện khi thay input |
| **Active DAST** | Gửi các biến thể request/đầu vào để tìm hành vi bất thường trong phạm vi cấu hình | Tái sử dụng rule, bao phủ nhiều tham số/endpoint khi đến được | Có thể gây tác dụng phụ, thiếu logic nghiệp vụ, tạo false positive/negative |
| **Kiểm thử thủ công** | Người kiểm thử nghiên cứu mục tiêu, đưa ra giả thuyết, xây trạng thái, chọn request và đánh giá kết quả | Mạnh khi kiểm tra ngữ cảnh, quyền theo đối tượng, quy trình nhiều bước, quy tắc kinh doanh | Phụ thuộc kinh nghiệm và thời gian; khó lặp đều trên toàn bề mặt lớn |
| **Kiểm thử có kịch bản tự động** | Mã hóa kiến thức nghiệp vụ thành API/browser/integration tests | Lặp lại được trong CI, kiểm policy A/B/tenant và trạng thái | Cần thiết kế oracle, test fixtures và bảo trì theo thay đổi sản phẩm |

**Điểm quan trọng:** Ranh giới không tuyệt đối. Người kiểm thử thủ công có thể sử dụng ZAP làm proxy, viết script hoặc tạo automation để kiểm tra nhiều đối tượng; ZAP cũng có thể được cấu hình bằng context, authentication, API definitions và scripts để hỗ trợ kịch bản phức tạp. “Scanner không tự làm được” khác với “không thể tự động hóa bài test này”.

### 3.1. Vì sao passive scan không thể thay active testing?

Giả sử phản hồi API có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","status":"PAID"}
```

Từ một response hợp lệ, passive scan có thể phân tích các dấu hiệu có trong traffic; nó **không tự chứng minh** endpoint có kiểm tra quyền khi Alice yêu cầu đơn Bob, hoặc server có xử lý đầu vào bất thường đúng cách.

Để kiểm tra những trường hợp đó, phải có ít nhất **request đối chứng** phù hợp. Một số phép thử chủ động có thể thực hiện bằng scanner, nhưng kiểm thử nghiệp vụ vẫn cần kết quả kỳ vọng rõ.

### 3.2. Active scan phải có kế hoạch tác động

Một request có thể gây side effect ngay cả khi:

- Đường dẫn trông giống một endpoint đọc.
- Dữ liệu được gửi bằng GET nhưng ứng dụng triển khai sai phương thức.
- Request hợp lệ tạo đơn, xóa bản ghi, kích hoạt workflow.
- Rate limiting hoặc lockout bị ảnh hưởng do số lần thử.
- Scanner đi theo link tới email, webhook, payment gateway hoặc tài nguyên bên thứ ba.

Do đó active scan cần **scope, allowlist, cửa sổ thời gian, tốc độ, tài khoản thử, dữ liệu cô lập, giám sát và cách dừng**. Không giả định chỉ vì target là staging thì mọi thao tác đều vô hại.

## 4. Bảng năng lực: công cụ có thể hỗ trợ gì, con người bổ sung gì?

Bảng sau diễn đạt **xu hướng và nhu cầu điều kiện**, không phải cam kết về một phiên bản ZAP hay một sản phẩm cụ thể.

| Tình huống | Scanner DAST tự động thường hữu ích ở đâu? | Kiểm thử thủ công/kịch bản nghiệp vụ bổ sung gì? |
| --- | --- | --- |
| Header bảo mật, cookie flags | Thu thập và áp rule trên response đã thấy | Xác minh chính sách khác theo route, proxy, tenant, auth |
| Lỗi phản hồi hiển thị stack trace | Phát hiện dấu hiệu trong traffic | Xác minh dữ liệu nhạy cảm thực sự lộ và điều kiện phát sinh |
| SQL injection | Active checks trên endpoint/parameter phù hợp | Xác nhận nguồn, điều kiện khai thác, dữ liệu và cơ chế fix |
| XSS / DOM XSS | Rule và browser-based checks khi có hỗ trợ/cấu hình | Điều khiển trạng thái ứng dụng, kiểm ngữ cảnh render và escaping |
| BOLA / IDOR | Script/API tests có session và hai danh tính được định nghĩa | Xác định ai sở hữu object nào, expected allow/deny, tenant và role |
| Phân quyền admin | Có thể thử anonymous vs authenticated nếu đã cấu hình | Xác định role hierarchy, permissions và đường bypass |
| Logic giá, voucher, tồn kho | Ít khi tự hiểu đúng quy tắc kinh doanh | Tìm bất biến, thao tác nhiều bước, kiểm side effects |
| CSRF | Một số kiểm tra có thể tìm dấu hiệu token/cấu hình | Xác định auth qua cookie, cách token được kiểm và workflow ảnh hưởng |
| Redirect / SSRF | Có rule trên tham số phù hợp khi có kiểm soát | Xác minh allowlist, DNS, redirect và tác động mạng trong lab được phép |
| GraphQL / WebSocket | Phụ thuộc khả năng import/quan sát giao thức và cấu hình | Chỉ ra operation, subscription, quyền theo field/object và trạng thái |
| Upload/download | Quét một số endpoint phát hiện được | Kiểm MIME, xử lý file, quyền đọc/xóa, đường lưu và worker xử lý |
| Race condition / workflow concurrent | Một số tool/script chuyên dụng có thể hỗ trợ | Thiết kế nhiều request đồng thời, xác định bất biến và side effect |
| Service-to-service, queue worker | Web DAST có thể không gọi trực tiếp | Dùng integration/harness để kiểm luồng message và principal service |
| Lỗi từ cấu hình runtime | Quan sát biểu hiện HTTP đang triển khai | Đối chiếu gateway, cloud/IaC, network policy và phiên bản artifact |

**Cách sử dụng đúng:** đừng chọn công cụ chỉ vì bảng ghi “có thể”. Hãy xác minh phiên bản, add-on, loại target, rule enabled, quyền và môi trường thật, sau đó ghi rõ điều đã chạy.

## 5. Mỗi endpoint có nhiều chiều bao phủ

Một cách đo sai phổ biến là đếm “đã quét 80 URL”, rồi suy ứng dụng được kiểm tra rộng. Độ bao phủ liên quan ít nhất các chiều:

1. **Route/operation:** `/api/orders/{id}` là một pattern; các endpoint khác cần được liệt kê.
2. **HTTP method:** GET, POST, PATCH, DELETE có policy và side effect khác nhau.
3. **Authentication state:** anonymous, logged-in, expired token, reset session…
4. **Role/authority:** buyer, support, admin test và authority cụ thể.
5. **Ownership/tenant:** user A/tenant A so với user B/tenant B.
6. **Business state:** đơn DRAFT, PAID, SHIPPED, CANCELLED.
7. **Input variation:** field hợp lệ, thiếu trường, dữ liệu đặc biệt, giá trị biên.
8. **Deployment/context:** build version, feature flag, gateway, data seed, cấu hình DB.
9. **Check type:** chỉ quan sát/passive, active rule, hay test policy có oracle.
10. **Observation quality:** đã thấy response/side effect liên quan hay mới dừng ở login/validation.

### 5.1. Ma trận bao phủ minh họa

Ứng dụng chỉ có hai endpoint cũng đủ cho thấy khác biệt.

| API | Method | Principal | Dữ liệu/trạng thái | Kỳ vọng | Có bằng chứng kiểm? |
| --- | --- | --- | --- | --- | --- |
| `/api/orders/A1` | GET | Alice | A1 thuộc Alice | 200 + chỉ trường được phép | Cần ghi |
| `/api/orders/B2` | GET | Alice | B2 thuộc Bob | 403/404 theo contract, không lộ B2 | Cần ghi |
| `/api/orders/B2` | GET | Bob | B2 thuộc Bob | 200 + đúng owner | Cần ghi |
| `/api/orders/A1` | PATCH | Alice | A1 ở DRAFT | Chỉ thay field được phép | Cần ghi |
| `/api/orders/A1` | PATCH | Bob | A1 thuộc Alice | Bị từ chối, DB không đổi | Cần ghi |
| `/api/orders/A1/cancel` | POST | Alice | A1 ở PAID | Theo chính sách hủy | Cần ghi |
| `/api/orders/A1/cancel` | POST | Alice | A1 ở SHIPPED | Bị từ chối theo nghiệp vụ | Cần ghi |
| `/api/admin/orders` | GET | Alice | Không có quyền admin | Bị từ chối | Cần ghi |
| `/api/admin/orders` | GET | Admin test | Dữ liệu giả | Theo quyền admin đã định | Cần ghi |

Đây là **kế hoạch kiểm thử**, chưa phải kết quả. Khi một ô chưa được thực thi, phải ghi **not tested**, không tự đánh “pass”.

### 5.2. Cách đọc một kết quả “thành công”

Giả sử scanner gửi `GET /api/orders/B2` và thấy `401`. Có ít nhất hai khả năng:

- Kịch bản **anonymous** và kỳ vọng chặn anonymous: response đó có thể là dấu hiệu hợp lệ.
- Kịch bản **Alice đã đăng nhập** nhưng phiên scanner hết hạn: request không đến kiểm tra owner, **không có chứng cứ** BOLA được ngăn.

Số status code giống nhau không nói lên phạm vi logic giống nhau. Cần xác nhận **identity mà server đã nhận, route, dữ liệu test và điểm kiểm soát được thực thi**.

### 5.3. Khi nào gọi là “đã kiểm” một ô?

Một tiêu chí hữu ích là phải ghi ít nhất:
- URL + method/operation cụ thể.
- Principal/role và test data phù hợp.
- Thao tác đã thực hiện và phản hồi/side effect được quan sát.
- Expected result từ policy được chấp thuận.
- Actual result và quyết định pass/fail/inconclusive.
- Revision/deployment và timestamp của môi trường.
- Bằng chứng đã loại credential, PII và thông tin không cần thiết.

Không được coi một route đã crawl là mọi test bảo mật trên route đó đã hoàn thành.

## 6. Ví dụ xuyên suốt: BOLA cần hai danh tính và một kỳ vọng quyền

Giả sử staging có dữ liệu giả:

| Tài khoản | Tenant | Đơn hàng được sở hữu |
| --- | --- | --- |
| Alice test | tenant-A | `A1` |
| Bob test | tenant-B | `B2` |
| Admin test | policy quản trị riêng | Theo quyền test được phê duyệt |

Mục tiêu: user thông thường chỉ được đọc đơn của mình. Có thể có ngoại lệ admin, nhưng phải được ghi trong policy.

### 6.1. Một vòng scan thiếu ngữ cảnh

Scanner được cấp tài khoản Alice, tự crawl `/api/orders/A1` và thấy 200. Nó chưa thử `B2`, nên chưa biết Alice có đọc chéo được không.

Nếu scanner còn chưa đăng nhập, nó có thể chỉ thấy form login và 401/302. Cả hai không chứng minh đã kiểm object-level authorization.

### 6.2. Kịch bản kiểm thử có chủ đích

```mermaid
sequenceDiagram
    autonumber
    actor T as Người kiểm thử
    participant C as HTTP client / proxy
    participant A as API staging
    T->>C: Dùng phiên Alice test
    C->>A: GET /api/orders/A1
    A-->>C: 200 + dữ liệu A1
    C-->>T: Đối chứng: Alice đọc đơn mình
    T->>C: Giữ phiên Alice, đổi object ID sang B2
    C->>A: GET /api/orders/B2
    A-->>C: 403 hoặc 404, không có dữ liệu Bob (kỳ vọng)
    C-->>T: Ghi expected vs actual
    T->>C: Dùng phiên Bob test
    C->>A: GET /api/orders/B2
    A-->>C: 200 + dữ liệu B2
    C-->>T: Xác nhận B2 thực sự có trong dữ liệu test
```

Nếu ở bước thứ hai Alice nhận nội dung B2, có dấu hiệu vi phạm quyền. Kiểm tra lại rằng phiên thực sự thuộc Alice, B2 thuộc Bob, dữ liệu không phải public và chính sách không cấp quyền chia sẻ.

### 6.3. Mẫu request trong phạm vi được phép

```http
GET /api/orders/B2 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted-test-session-for-alice>
```

`staging.example.test` và các ID chỉ là ví dụ. Trong hồ sơ kiểm thử, **không lưu cookie thật**. Dấu hiệu phiên và vai trò có thể được xác nhận qua endpoint thử nghiệm an toàn tương tự `GET /api/me` hoặc cơ chế logging server-side có giới hạn.

**Bài học:** scanner có thể tự động gửi những request này **nếu được cung cấp hai session, đối tượng và oracle**. Sự khác biệt không phải “máy không thể test BOLA”, mà là máy **không tự suy ra đúng quyền sở hữu và kỳ vọng nghiệp vụ chỉ từ URL**.

## 7. Kiểm thử nghiệp vụ nhiều bước: nơi khả năng hiểu ngữ cảnh quyết định kết quả

Giả sử một luồng đặt hàng:

```mermaid
flowchart LR
    A["Tạo giỏ hàng"] --> B["Chọn sản phẩm / số lượng"]
    B --> C["Server tính giá / voucher"]
    C --> D["Xác nhận đơn"]
    D --> E["Thanh toán sandbox"]
    E --> F["Đơn PAID"]
    F --> G["Đơn SHIPPED"]
```

Một scanner có thể phát hiện các URL trong luồng nhưng thường không biết bất biến:

- Tổng tiền phải được tính từ **giá server** và điều kiện khuyến mãi hợp lệ.
- Không thể dùng voucher đã hết lượt.
- Không được chuyển trạng thái từ SHIPPED về DRAFT nếu policy cấm.
- Không được thanh toán một đơn của tenant khác.
- Retry một yêu cầu đặt hàng không được gây tác dụng phụ nhiều lần khi có thiết kế idempotency.
- Hủy đơn có thể chỉ được phép trước khi giao.
- Một request không được tự ý ghi `ownerId`, `role` hoặc `status` ngoài phạm vi quyền.

### 7.1. Oracle bảo mật là gì?

**Oracle** là một quy tắc giúp xác định kết quả quan sát **đúng hay sai**. Một scanner gửi request với quantity khác thường và nhận `200` chưa đủ để biết có lỗi. Oracle cần biết số lượng hợp lệ, cách xử lý tồn kho và expected side effect.

Ví dụ oracle cho đơn hàng:

```text
Preconditions:
  User = Alice test
  Order A1 belongs to Alice
  Order A1 status = SHIPPED

Action:
  Alice requests "cancel A1"

Security/business expectation:
  Server rejects state transition under approved policy
  Order A1 remains SHIPPED
  No refund, stock update or notification side effect occurs

Evidence:
  Response + state readback + event log (redacted)
```

Khi người kiểm thử đã xác định oracle, họ có thể **tự động hóa nó** bằng API/integration test. Việc thiết kế oracle mới là phần đòi hỏi hiểu nghiệp vụ.

### 7.2. Những điểm dễ bỏ qua khi chỉ quét từng request

| Mẫu luồng | Tại sao scanner phổ thông có thể thiếu ngữ cảnh? | Kiểm thử bổ sung |
| --- | --- | --- |
| Đăng ký → xác thực email → tạo đơn | Cần token test và trạng thái tài khoản | Workflow fixture hoặc kịch bản browser đã phê duyệt |
| Tạo đơn → trả tiền → hủy | Phụ thuộc trạng thái và payment sandbox | Bài test trạng thái với dữ liệu có thể reset |
| Phân quyền sau chia sẻ tài nguyên | Quyền thay đổi theo quan hệ chia sẻ | Test trước/sau chia sẻ cho hai principal |
| Chuyển tenant đang hoạt động | Context tenant cần được server xác minh | Cross-tenant negative tests |
| Phê duyệt hai cấp | Quan hệ người đề xuất/người duyệt | Test không tự phê duyệt ngoài chính sách |
| Upload → worker xử lý → download | Tác động xảy ra bất đồng bộ | Harness kiểm trạng thái queue và quyền tải kết quả |
| Request đồng thời | Phụ thuộc race và isolation | Test concurrency trong lab có giới hạn và oracle rõ |

Không phải kịch bản nào cũng nên chạy active DAST trên staging chung. Với tác vụ tạo/xóa, thanh toán, webhook và đồng thời, ưu tiên **môi trường cô lập, dữ liệu giả và kiểm soát tác dụng phụ**.

## 8. Phạm vi kỹ thuật: SPA, REST, GraphQL, WebSocket và worker

### 8.1. Ứng dụng SPA/JavaScript

Một ứng dụng SPA có thể tải một trang HTML duy nhất rồi gọi API động dựa trên JavaScript, trạng thái người dùng và route phía client. Crawling chỉ đọc link HTML có thể bỏ qua những route/operation chỉ xuất hiện sau thao tác UI.

Cách cải thiện:
- Dùng tính năng khám phá có trình duyệt/AJAX phù hợp phiên bản ZAP.
- Ghi lại workflow test đã đăng nhập, kết hợp API schema.
- Liệt kê các trạng thái cần tới: modal, wizard, feature flag, dữ liệu được seed.
- Đối chiếu request network thực tế với danh sách operation phía server.

Không giả định “spider hoàn tất” nghĩa là mọi tính năng SPA đã được khám phá.

### 8.2. REST API và OpenAPI

Một đặc tả OpenAPI giúp liệt kê **path, method, parameters, schemas**. Import schema vào scanner có thể mở rộng bề mặt so với chỉ crawl HTML.

Tuy nhiên, schema không tự cung cấp:
- Tài khoản và policy quyền của từng operation.
- Các ID hợp lệ thuộc hai user/tenant.
- Trạng thái giao dịch trước khi request.
- Ví dụ body đủ điều kiện kinh doanh trong mọi trường hợp.
- Side effects và cách rollback.

**Operation được import không đồng nghĩa operation được thực thi thành công.** Cần xem request thật, status, response và điều kiện auth.

### 8.3. GraphQL

Trong GraphQL, một HTTP endpoint như `POST /graphql` có thể chứa **nhiều operation, field và resolver**. Đếm URL sẽ đánh giá thiếu bề mặt.

Kiểm thử cần xem:
- Query, mutation, subscription nếu được hỗ trợ.
- Quyền theo resolver/field và **object ID**.
- Cấu hình schema/introspection có được cung cấp trong môi trường test hay không.
- Giới hạn tài nguyên cho query phức tạp và tác dụng phụ của mutation.
- Auth context có được áp đúng ở các resolver và data loaders không.

Scanner có thể có khả năng hỗ trợ GraphQL theo sản phẩm/add-on/phiên bản, nhưng manual hoặc scripted tests vẫn cần để đưa ra expected quyền dữ liệu.

### 8.4. WebSocket và luồng thời gian thực

Một handshake HTTP thành công chưa chứng minh message-level authorization. Cần phân biệt:
- Ai được mở kết nối?
- Ai được subscribe channel/topic?
- Ai được gửi message thuộc room/tenant khác?
- Session đổi/hết hạn thì quyền được áp dụng thế nào?
- Response hoặc event đến từ phía server có chứa dữ liệu người khác không?

Với ZAP, mức hỗ trợ quan sát/kiểm tra WebSocket phụ thuộc chức năng, add-on và cách cấu hình; cần kiểm tra thật. Không lấy kết quả kiểm header HTTP làm bằng chứng bảo vệ toàn bộ message stream.

### 8.5. Worker, queue và tác vụ nền

Một worker nhận thông điệp trực tiếp từ queue có thể không được gọi từ bề mặt HTTP trong lượt DAST. Đối với các luồng này:
- SAST giúp đọc source/sink trong consumer.
- Integration test hoặc harness giúp đưa message giả vào môi trường kiểm soát.
- Test policy xác minh tenant/service identity, dữ liệu và side effects.
- Kết quả HTTP DAST chỉ phản ánh phần entrypoint mà lượt scan đã đi qua.

**Tóm lại:** đừng biến “web DAST” thành tuyên bố đã kiểm tất cả service trong kiến trúc.

## 9. Giới hạn về phát hiện và cơ chế xác nhận

Một scanner có thể gửi phép thử nhưng **không nhìn thấy bằng chứng** nếu tác dụng của lỗi xảy ra trong DB, log hoặc service phụ. Ngược lại, một dấu hiệu lạ trong response có thể không phải lỗ hổng.

### 9.1. False positive (cảnh báo sai)

Ví dụ:
- Response chứa từ “error” nhưng đó là một đoạn mô tả hợp lệ.
- Scanner đo sự khác biệt thời gian do mạng/staging bị tải, không phải điều kiện bảo mật.
- Header bị báo thiếu trên endpoint public nhưng chính sách hệ thống áp dụng khác theo ngữ cảnh.
- Scanner thấy redirect, nhưng đích thực ra nằm trong allowlist an toàn của ứng dụng.

Cách triage:
1. Đọc request/response và rule ID, mức tin cậy của finding.
2. Xác định biến nào scanner thay đổi.
3. Tái hiện tối thiểu trong cùng môi trường/role, với input đối chứng.
4. Xem dữ liệu/permission/config nào quyết định kết quả.
5. Chỉ đánh dấu false positive khi có bằng chứng, ghi lý do và điều kiện xem xét lại.

### 9.2. False negative hoặc khoảng trống kiểm tra

Ví dụ:
- Route không được spider phát hiện.
- Session hết hạn giữa scan.
- Rule không được bật hoặc scan chỉ chạy passive.
- Endpoint được gọi nhưng dữ liệu không đạt tới sink.
- Ứng dụng không hiển thị lỗi trong HTTP response.
- Finding ở service chạy nền ngoài giao thức web.
- Kiểm tra yêu cầu hai user/tenant, scanner chỉ có một account.

Với những trường hợp này, **“không phát hiện” phải đi kèm giải thích về độ bao phủ**, không được coi là bằng chứng phủ định lỗi.

### 9.3. Năm trạng thái không được gộp thành “PASS”

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Not discovered** | Scanner chưa biết operation |
| **Known but not reached** | Operation có trong danh sách nhưng request không đến logic đích |
| **Reached but not tested** | Đã truy cập, nhưng chưa áp phép kiểm đang quan tâm |
| **Tested, inconclusive** | Phép thử chạy nhưng thiếu oracle hoặc bằng chứng chưa đủ |
| **Tested, no issue observed** | Phép thử cụ thể không cho thấy vi phạm trong bối cảnh đã ghi |

Vẫn còn trạng thái **finding confirmed** khi vi phạm policy được chứng minh. Một báo cáo tốt nên phân biệt chúng.

## 10. OWASP ZAP: chọn chế độ phù hợp với mục tiêu

ZAP là nền tảng DAST/web security testing có nhiều khả năng như proxy, khám phá, passive scan, active scan và các cơ chế tự động hóa. Cấu hình, add-on và cách chạy thay đổi theo phiên bản.

### 10.1. Baseline scan

Ví dụ lệnh minh họa cho một **staging được phê duyệt**:

```bash
zap-baseline.py -t https://staging.example.test -r zap-baseline.html
```

Cách diễn giải:
- Đây là ví dụ luồng **baseline/passive-oriented** để thu thập một số dấu hiệu từ traffic được khám phá.
- Nó không tự kiểm đủ mọi nghiệp vụ, API cần xác thực hoặc vulnerability class cần active probes.
- Một trang login/cổng public có thể là toàn bộ bề mặt mà lượt scan thấy.
- Cần xem các request đã gửi, rules được chạy, warnings, errors và dữ liệu báo cáo.
- Lệnh chỉ chạy khi đã xác nhận **host nằm trong scope**. Domain ví dụ không phải target thật.

Không lấy việc có tệp HTML báo cáo làm bằng chứng ZAP đã kiểm đúng các route đã dự kiến.

### 10.2. Quét theo OpenAPI

Nếu môi trường có OpenAPI được phép truy cập, việc import API schema có thể mở rộng danh sách route/method mà scanner biết. Với ZAP, một cách triển khai là dùng API scan/Automation Framework hoặc tác vụ import schema, tùy bản cài.

Cần xác nhận:
- Schema đúng **phiên bản ứng dụng** và có đủ operation.
- Base URL/environment trong schema đã được điều chỉnh đúng staging.
- Những endpoint yêu cầu đăng nhập có context và credential test.
- Với operation ghi, có dữ liệu seed, quyền và cách cleanup.
- Nếu bật active checks, đã có phê duyệt loại request/tải/side effects.

Không tự quét tất cả POST/DELETE chỉ vì schema chứa chúng. Có thể chọn chỉ kiểm tra thụ động hoặc loại trừ operation nguy hiểm theo kế hoạch kiểm thử.

### 10.3. Authenticated scan

Một authenticated scan cần hơn “điền username/password”:

```mermaid
flowchart TD
    A["Lấy credential test từ secret store"] --> B["Đăng nhập qua cơ chế ứng dụng"]
    B --> C{"Phiên đúng user/role/tenant?"}
    C -- "Không" --> D["Dừng test xác thực, báo coverage gap"]
    C -- "Có" --> E["Crawl/API tests theo context"]
    E --> F{"Phiên còn hợp lệ?"}
    F -- "Không" --> D
    F -- "Có" --> G["Ghi traffic, finding và coverage"]
    G --> H["Redact report, revoke/cleanup"]
```

Nếu ứng dụng dùng SSO, MFA, cookie, JWT refresh hoặc anti-CSRF, có thể cần kịch bản đăng nhập/session chuyên biệt. Không yêu cầu bỏ các biện pháp bảo mật của ứng dụng chỉ để scanner chạy; hãy cấu hình test account và cơ chế auth theo môi trường được phép.

### 10.4. Active scan: lựa chọn có điều kiện

Active checks có thể tạo thay đổi trạng thái, kích hoạt rate limit, làm đầy queue hoặc tạo bản ghi. Hãy:
- Sử dụng staging cô lập hoặc môi trường kiểm thử có kiểm soát.
- Dùng tài khoản giả, dữ liệu giả và cơ chế dọn/khôi phục.
- Giới hạn host, path, method, scan policy, tốc độ và thời gian.
- Tắt/exclude luồng thanh toán thật, xóa hàng loạt và tích hợp ngoài nếu chưa cô lập.
- Theo dõi tỷ lệ lỗi, tài nguyên và điều kiện dừng.
- Có chủ sở hữu hệ thống chấp thuận phạm vi.

Một API trả `200` sau phép thử chưa chứng minh input được xử lý an toàn. Cần kiểm tra bằng chứng rule, dataflow nếu có và kết quả thực tế.

## 11. Kiểm thử thủ công có cấu trúc: không phải “thử ngẫu nhiên”

Kiểm thử thủ công hiệu quả dựa vào **mô hình đe dọa, giả thuyết, kịch bản và oracle**. Một vòng làm việc:

1. Đọc API contract, role matrix, luồng nghiệp vụ và dữ liệu được phép.
2. Chọn một điểm dễ sai: object ID, tenant ID, role transition, trạng thái đơn, xuất dữ liệu.
3. Xác định **precondition** (tài khoản, object, trạng thái).
4. Ghi **expected behavior** trước khi thử.
5. Gửi request qua trình duyệt, proxy hoặc test harness trong scope.
6. So sánh response **và side effect**, không chỉ status.
7. Dùng input đối chứng và lặp lại với vai trò khác khi cần.
8. Ghi evidence đã làm sạch và kết luận theo phạm vi.
9. Tạo regression test tự động khi tìm được bất biến ổn định.
10. Trả lại môi trường/dữ liệu về trạng thái được phép.

### 11.1. Mẫu ghi kịch bản

```yaml
# Mẫu tài liệu test, không phải schema thực thi của ZAP.
case:
  id: AUTHZ-ORDER-002
  target: staging-approved
  operation: "GET /api/orders/{id}"
  principal: "alice-test"
  object: "order-B2"
  preconditions:
    - "B2 belongs to bob-test"
    - "alice-test has no sharing/admin permission"
  expected:
    http: "403 or 404 according to API contract"
    data_leak: false
  actual:
    http: "record-after-test"
    body_summary: "redacted"
  conclusion: "not-run"
  evidence:
    - "request-id-and-sanitized-response"
  cleanup: "no mutations expected"
```

Không điền “PASS” khi `actual` còn trống. Với phép thử ghi, cần thêm kiểm tra trạng thái database, audit hoặc event trong phạm vi được phép.

### 11.2. Kiểm thử thủ công cũng có hạn chế

- Có thể bỏ sót endpoint ít được dùng hoặc một biến thể parameter.
- Cùng một kịch bản có thể cho kết quả khác nếu dữ liệu không được reset.
- Kết quả phụ thuộc kinh nghiệm người kiểm thử và hiểu biết nghiệp vụ.
- Bằng chứng có thể thiếu nếu không ghi đúng revision, trạng thái, account.
- Tốn thời gian khi phải thử rất nhiều điểm giống nhau.

Vì vậy cần **kết hợp kiểm thử thủ công với tự động hóa**, không đặt chúng thành hai lựa chọn loại trừ nhau.

## 12. Lập kế hoạch theo rủi ro: giao phần nào cho scanner, phần nào cho người

Một kế hoạch hiệu quả thường có bốn lớp:

| Lớp | Mục tiêu | Cách thực hiện |
| --- | --- | --- |
| **L1: Baseline tự động** | Phát hiện sớm vấn đề phổ biến, có tính lặp | DAST passive / response checks trên bề mặt truy cập được |
| **L2: Kiểm thử API xác thực** | Đánh giá route/method dưới principal phù hợp | Import API schema + auth context + kịch bản có oracle |
| **L3: Kiểm thử thủ công có mục tiêu** | Khám phá lỗ hổng logic, quyền, workflow và side effects | Review luồng, test A/B/tenant, kiểm thử trạng thái |
| **L4: Regression tự động** | Không để lỗi đã sửa tái xuất hiện | Unit/integration/API tests và DAST có kịch bản |

**L4 không đồng nghĩa chạy lại mọi active scan trên mỗi commit.** Có thể đưa các kiểm thử an toàn, lặp lại và đáng tin vào PR; để những bài tác động mạnh chạy theo lịch hoặc trước release trong môi trường cô lập.

### 12.1. Ví dụ phân công cho API đơn hàng

- Scanner baseline: phân tích response/header/cookie của các route được phép crawl.
- API tests: xác nhận anonymous không xem đơn; buyer A/B có quyền theo object; PATCH/DELETE chặn trái quyền.
- Thủ công: đánh giá hủy sau giao, giá/voucher, vai trò support và việc chuyển tenant.
- SAST: Semgrep/CodeQL rà soát đường request → service → repository, mẫu input không an toàn và kiểm tra quyền bị bỏ qua.
- Regression CI: lưu những kịch bản đã xác nhận, chạy trên test data cô lập và đối chiếu đúng revision.
- Release validation: so sánh bề mặt/role đã test với chính bản build sẽ triển khai.

### 12.2. Không cần “scan 100% mọi tổ hợp” để có kế hoạch tốt

Các chiều route × method × role × tenant × state × input có thể tạo số tổ hợp rất lớn. Kiểm thử có chủ đích nên ưu tiên:
- Các biên quyền: user A ↔ user B, tenant A ↔ B, buyer ↔ admin.
- Chuyển trạng thái quan trọng: trước/sau thanh toán, trước/sau phê duyệt.
- Các thao tác ghi và tác động mạnh: tạo, xóa, export, payment, webhook.
- Tài nguyên nhạy cảm hoặc tài khoản có quyền rộng.
- Những đường có finding SAST, sự cố trước đây hoặc mã mới thay đổi.
- Những trường hợp đại diện cùng cơ chế, sau đó mở rộng nếu thấy rủi ro.

Báo cáo phải ghi **tổ hợp đã chọn và lý do**; không suy ra bao phủ toàn diện từ mẫu được chọn.

## 13. Đo bao phủ scanner bằng bằng chứng

Chỉ số thường gặp cần diễn giải đúng:

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Discovered URLs** | Số URL scanner biết | Không đo được method, role, state hay kiểm tra đã chạy |
| **Observed requests** | Số request/operation trong traffic | Có thể nhiều request trùng; 401/login không chứng minh handler đã kiểm |
| **Authenticated coverage** | Operations được tiếp cận với principal test hợp lệ | Cần xác thực role, tenant và TTL session |
| **Rule execution coverage** | Những rule/test thực sự được áp trên phần traffic đã đạt | Không cho biết rule có khả năng phát hiện mọi biến thể |
| **Business-case coverage** | Số bất biến nghiệp vụ/quan hệ quyền có bài test | Phụ thuộc chất lượng oracle và test data |
| **Findings count** | Số cảnh báo công cụ sinh | Không phải số lỗ hổng xác nhận hoặc tỷ lệ an toàn |
| **Confirmed findings** | Các vấn đề có bằng chứng đã triage | Có thể còn lỗ hổng chưa được tìm thấy |
| **Untested operations** | Phần chưa có bằng chứng kiểm | Cần công khai để người đọc hiểu giới hạn |

### 13.1. Ví dụ báo cáo trung thực

Giả sử tài liệu API có 40 operation. Đây chỉ là **số liệu minh họa**, không đại diện một lần quét thực:

```text
API contract:                  40 operations
Discovered/imported:           36 operations
Requests observed:             32 operations
Reached with intended role:    24 operations
Rule checks executed:          20 operations
Business policy cases verified: 8 cases
Unverified auth/state cases:   12 cases
Confirmed vulnerabilities:     2 (after triage)
```

Không nên viết “80% an toàn” từ các số này. Có thể viết:

> “Lượt DAST đã quan sát 32/40 operation theo API contract; 24 operation được tiếp cận bằng vai trò dự kiến. Tám kịch bản chính sách đã xác minh. Những operation còn lại và các điều kiện trạng thái chưa được thử không nằm trong kết luận.”

**Mẫu số cũng phải có nguồn**: API contract có thể chưa chứa tất cả endpoint; nếu tìm thêm endpoint bằng traffic/manual review, cập nhật inventory rồi tính lại chỉ số.

### 13.2. Một finding bị loại trừ có thể làm thay đổi kết luận

Nếu rule bị tắt, endpoint bị exclude hoặc scanner mất phiên giữa chừng, “0 alert” có thể giảm mà không có bản vá. Cần lưu:
- Version ZAP/add-ons và scan policy.
- Host/base URL, route/method allowlist, loại trừ.
- Tài khoản test, vai trò và điều kiện session **không lưu credential**.
- API schema và thời điểm tạo.
- Bản triển khai, commit SHA/image digest, feature flags liên quan.
- Warnings, failed requests, aborted tests và skipped operations.
- Kết quả triage và lý do false positive.

## 14. Khi nào nên kết hợp kiểm tra tĩnh?

**SAST (Semgrep, CodeQL)** và **DAST (ZAP)** quan sát hai mặt khác nhau:

- SAST lần source → sink, cấu hình trong repository và đường gọi trong mã. Nó có thể cảnh báo một sink dù API không được DAST khám phá.
- DAST kiểm hành vi thực tế của triển khai, bao gồm session, proxy và response. Nó có thể phát hiện ảnh hưởng của runtime configuration mà rule source không mô hình hóa.
- Manual/API tests hiểu policy nghiệp vụ khi được cung cấp yêu cầu đúng, chẳng hạn Alice không được lấy đơn Bob.

```mermaid
flowchart LR
    A["SAST: tìm đường code nghi ngờ"] --> B["Xác định route/handler/object liên quan"]
    B --> C["DAST: request đến bản triển khai trong scope"]
    C --> D["Manual/API scenario: policy + oracle"]
    D --> E["Finding confirmed / FP / inconclusive"]
    E --> F["Fix + regression tests"]
    F --> G["SAST quét lại + kiểm thử động đúng bản vá"]
```

### 14.1. Ví dụ liên kết SAST và DAST

SAST báo:
- `OrderController.get(id)` gọi `OrderRepository.findById(id)`.
- Không nhìn thấy kiểm tra owner trong đường được phân tích.

Quy trình xác minh:
1. Tìm xem quyền có được kiểm ở Spring Security middleware, service hoặc DB RLS thật không.
2. Lấy A1/B2 thuộc hai user test.
3. Thực hiện request Alice→A1 và Alice→B2 trong staging.
4. Nếu A xem được B2 trái policy, xác nhận loại lỗi BOLA/IDOR.
5. Sửa tại policy/query đúng chỗ, thêm integration test A/B.
6. Quét lại SAST và xác minh bản triển khai.

Nếu DAST không đăng nhập được hoặc chỉ có một user, **không dùng kết quả đó phủ định giả thuyết SAST**.

### 14.2. Ngược lại, DAST finding cần quay về code

DAST nhận thấy response thay đổi bất thường khi input đổi. Từ đó:
1. Ghi request ID, endpoint, method, test data, response đã lọc.
2. Đối chiếu handler/controller và service ở đúng commit.
3. Xem query, template, authorization hoặc sanitizer.
4. Dùng SAST truy tìm các vị trí cùng mẫu lỗi ở file/endpoint khác.
5. Sửa nguyên nhân hệ thống và tạo regression tests.

Không phải mọi lỗ hổng DAST phát hiện đều tương ứng một mẫu SAST rõ ràng; một số lỗi bắt nguồn từ cấu hình gateway, network, session hoặc hành vi liên dịch vụ.

## 15. Đưa kiểm thử đúng phạm vi vào CI/CD

Quy trình hữu ích là kết hợp **tốc độ PR**, **độ bao phủ staging** và **khám phá thủ công theo lịch/rủi ro**.

```mermaid
flowchart TB
    PR["Pull request"] --> S["SAST + unit/security integration tests"]
    S --> ST["Deploy staging cô lập"]
    ST --> P["DAST baseline/passive + API inventory"]
    P --> AU["Authenticated scenarios: role, tenant, object"]
    AU --> AC{"Cần active scan?"}
    AC -- "Có, được phê duyệt" --> RUN["Chạy policy active giới hạn"]
    AC -- "Không" --> TRI["Triage findings + coverage gaps"]
    RUN --> TRI
    TRI --> MAN["Manual exploratory testing theo rủi ro"]
    MAN --> REG["Ghi regression tests, fix, xác minh"]
    REG --> REL["Release decision theo policy"]
```

**Không phải mọi bước chạy tự động trên mỗi PR.** Có thể:
- Chạy SAST và integration tests nhanh ở PR.
- Chạy baseline/passive DAST trên mỗi bản deploy staging phù hợp.
- Chạy authenticated API scenarios định kỳ hoặc sau thay đổi liên quan.
- Chạy active DAST trong cửa sổ được phép, với test data/cleanup.
- Thực hiện manual exploratory testing trước release quan trọng hoặc theo thay đổi rủi ro cao.

### 15.1. Policy minh họa (không phải cấu hình chạy được)

```yaml
# Pseudocode, cần chuyển sang CI/DAST tooling thật.
security_validation:
  pull_request:
    run:
      - sast_scan
      - authorization_regression_tests
    fail_if:
      - scanner_failed_or_coverage_missing
      - critical_security_invariant_failed

  staging:
    require:
      - approved_target
      - expected_deployment_revision
      - isolated_test_accounts_and_data
    baseline:
      passive_only: true
    authenticated_tests:
      roles: [buyer_a, buyer_b, admin_test]
      scenarios:
        - cross_object_read_denied
        - cross_tenant_write_denied
        - state_transition_policy
    active_checks:
      enabled_by_default: false
      require_explicit_approval: true
      restrict_hosts_methods_rate_and_duration: true
    always:
      - scrub_request_response_artifacts
      - revoke_test_credentials
      - reset_test_data

  report:
    separate:
      - tool_capabilities_and_rules_enabled
      - discovered_operations
      - reached_operations_by_role
      - verified_business_cases
      - findings_and_triage
      - untested_scope
```

Pseudocode chỉ trình bày cách tổ chức. Trong pipeline thực, cần dùng khả năng có thật của CI, ZAP, API test framework, secret manager và monitoring.

### 15.2. Khi scanner mất điều kiện kiểm thử

Pipeline cần **fail hoặc đánh dấu incomplete** nếu:
- API schema bị lỗi hoặc không import được.
- Tài khoản test hết hạn hoặc role sai.
- Chỉ nhận 401/302 login ở toàn bộ route riêng tư.
- Scan policy/rule set không nạp.
- Host hoặc bản triển khai không đúng revision.
- Thời gian kiểm thử hết trước khi đến phạm vi đã cam kết.
- Tác vụ dừng do giới hạn an toàn.

Không đổi tình trạng “chưa kiểm” thành “không có lỗ hổng”.

## 16. Tình huống thực hành: đánh giá giới hạn kết luận

### Tình huống A — Baseline ZAP sạch nhưng BOLA vẫn tồn tại

**Bối cảnh:** ZAP baseline chỉ truy cập trang catalog public, không có credential. Một người dùng test có thể đổi ID đơn hàng để xem đơn của người khác.

**Phân tích:** baseline không đi đến những route riêng tư với đúng user/object, nên không có cơ sở loại BOLA. Cần test A/B với dữ liệu thuộc hai owner và kiểm tra object permission ở backend.

### Tình huống B — OpenAPI đủ route nhưng tất cả POST bị từ chối

**Bối cảnh:** Scanner import 50 operation nhưng POST trả `403` do thiếu CSRF token, dù tài khoản test đã đăng nhập.

**Phân tích:** “Import 50” là mức khám phá, không phải đã test logic POST. Cần cấu hình session/CSRF và test data đúng trong scope; nếu không thể, đánh dấu operation chưa được kiểm. Không tắt CSRF trong sản phẩm chỉ để làm đẹp báo cáo.

### Tình huống C — Manual tester phát hiện lỗi giá

**Bối cảnh:** Một API cho phép client gửi `total_cents`, server tin giá đó thay vì tính từ catalog. Scanner tập trung vào input injection và không báo.

**Phân tích:** Đây là lỗi logic nghiệp vụ, cần oracle “giá do server quyết định”. Sửa ở service, thêm API regression test, kiểm request được phép trên staging. Không coi việc scanner thiếu rule giá là bằng chứng mọi loại DAST đều bất lực; bài test có thể được tự động hóa sau khi policy đã biết.

### Tình huống D — Active scan gây side effect

**Bối cảnh:** Một endpoint POST trong staging vẫn gửi webhook đến đối tác thật. Active scan tạo nhiều request.

**Phân tích:** Dừng scan và xử lý side effect theo quy trình; môi trường chưa cô lập đúng. Cần sandbox/mock webhook, loại trừ route, giới hạn tốc độ, window và tài khoản test. Không tiếp tục chỉ vì tên môi trường là staging.

### Tình huống E — Một `200` có thể đúng hoặc sai

**Bối cảnh:** Scanner thấy `GET /api/reports/R7` trả 200. Không có thông tin ai sở hữu R7.

**Phân tích:** Thiếu oracle quyền đối tượng. Xác minh principal và quyền được cấp, owner/tenant của R7, dữ liệu response; sau đó mới kết luận pass/fail.

### Tình huống F — GraphQL chỉ có một endpoint

**Bối cảnh:** Dashboard ghi “1 URL covered” vì tất cả request dùng `/graphql`, trong khi có nhiều query/mutation và field nhạy cảm.

**Phân tích:** Đo theo operation/resolver/field/object permission thay vì chỉ đếm URL. Scanner cần schema/operation examples và test identity phù hợp; manual review bổ sung quyền ở resolver.

### Tình huống G — Không phát hiện XSS trong SPA

**Bối cảnh:** Scanner crawl HTML lần đầu và không kích hoạt modal nhận dữ liệu từ API, nhưng frontend dùng một sink DOM nguy hiểm ở modal.

**Phân tích:** Có thể thiếu reachability của SPA state, không phải đã phủ định XSS. Bổ sung browser workflow/DOM-focused testing trong scope; dùng SAST để kiểm tra đường dữ liệu đến sink và sửa an toàn theo ngữ cảnh.

### Tình huống H — Quét nhiều URL nhưng sai bản triển khai

**Bối cảnh:** SAST quét commit B, nhưng staging chạy image từ commit A; DAST cho “0 issues”.

**Phân tích:** Kết quả nói về hai revision khác nhau. Cần đối chiếu build/image digest, feature flags và route để kiểm đúng bản cần phát hành. Không dùng DAST trên A phủ định finding của B.

### Tình huống I — Một tester thủ công không kiểm hết API

**Bối cảnh:** Tester có kinh nghiệm tìm được lỗi nghiêm trọng trong workflow, nhưng chỉ tập trung ba route quan trọng.

**Phân tích:** Manual test đã bổ sung bằng chứng giá trị, song không chứng minh các route khác đã được bao phủ. Kết hợp inventory và scanner/API automation để kiểm tra các nhóm endpoint còn lại, ghi phạm vi thực tế.

### Tình huống J — Scanner cảnh báo nhưng không có dấu hiệu lỗi khi thử lại

**Bối cảnh:** Active rule báo nguy cơ injection do khác biệt response, nhưng test đối chứng không tái hiện ở staging.

**Phân tích:** Kiểm tra cache, rate limit, session, backend instance, dữ liệu và điều kiện rule; tìm path source-to-sink trong code. Nếu đủ bằng chứng rule báo sai, ghi false positive; nếu thiếu điều kiện, đánh dấu inconclusive. Không tự đóng chỉ vì một lần thử lại không thấy.

## 17. Bài tập xây ma trận kiểm thử

**Đề:** Một ứng dụng có ba nhóm:
- `/api/catalog`: đọc public.
- `/api/orders/{id}`: đọc/sửa đơn cá nhân.
- `/api/admin/reports`: dữ liệu chỉ admin test được xem.

Có ba loại tài khoản: anonymous, buyer và admin test. Hãy xác định phần có thể kiểm bằng passive scan, phần cần authenticated scan và phần phải có policy oracle.

Gợi ý kết quả:

| Operation | Passive traffic analysis | Authenticated scanner | Manual/scripted policy test |
| --- | --- | --- | --- |
| GET catalog | Phù hợp để quan sát response | Không cần auth cho chức năng public | Kiểm ràng buộc public/PII nếu có |
| GET order theo ID | Có thể phân tích response nếu nhìn thấy | Cần session buyer | Cần hai user/object khác owner |
| PATCH order | Có thể quan sát traffic được phép | Cần CSRF/session/test data và kiểm side effect | Cần policy field, tenant, business state |
| GET admin report | Có thể kiểm header trên response được truy cập | Cần admin test | Phải chứng minh buyer bị chặn, admin đúng scope |

**Yêu cầu khi nộp bài thực hành:** mỗi ô có expected, actual, principal, object test và bằng chứng. Nếu chưa thực hiện, ghi **not executed** thay vì “pass”.

## 18. Checklist đánh giá scanner và kiểm thử thủ công

### Trước khi lựa chọn cách kiểm

- [ ] Xác định mục tiêu: loại lỗi kỹ thuật, quyền theo đối tượng, quy tắc kinh doanh hay cấu hình runtime.
- [ ] Phân biệt khả năng sản phẩm scanner với những rule/add-on đã thực sự bật.
- [ ] Có inventory route/method/API operation và bản triển khai cần kiểm.
- [ ] Xác định principal, role, tenant, object và trạng thái cần thiết.
- [ ] Có scope và cửa sổ kiểm thử được phê duyệt; môi trường được cô lập.
- [ ] Xác định mức tác dụng phụ có thể chấp nhận và cách cleanup.
- [ ] Với workflow, đã định nghĩa oracle expected behavior từ policy.

### Khi scan hoặc kiểm thử

- [ ] Scanner đã đến đúng endpoint và handler, không chỉ thấy login/error page.
- [ ] Session/role/tenant được xác minh trước và trong lượt kiểm tra.
- [ ] Phân biệt route discovered, request executed, rule applied và result verified.
- [ ] Với permission, đã có test A/B hoặc test nhiều tenant khi cần.
- [ ] Với logic nghiệp vụ, kiểm cả response lẫn thay đổi dữ liệu/event.
- [ ] Không dùng credential thật trong source, log, ảnh chụp hoặc report.
- [ ] Active checks nằm trong allowlist về host, path, method, tốc độ và thời gian.
- [ ] Khi phát hiện tác động ngoài ý muốn, dừng và báo theo quy trình.

### Khi kết luận và bàn giao

- [ ] Kết quả có bản triển khai, công cụ/rule version, scope, principal và dữ liệu test.
- [ ] “0 findings” không bị diễn giải thành “0 vulnerabilities”.
- [ ] Đã ghi untested operations, auth failures, scan errors và inconclusive cases.
- [ ] Findings được triage dựa trên bằng chứng; false positive có giải thích.
- [ ] Những lỗ hổng đã xác nhận được chuyển thành regression tests khi khả thi.
- [ ] SAST và DAST được đối chiếu đúng commit/build, không dùng kết quả lệch revision.
- [ ] Report đã redaction và dữ liệu test được cleanup/credential được thu hồi.
- [ ] Release decision dựa trên rủi ro và độ bao phủ thực, không chỉ số alert.

### Ghi nhớ

- **Scanner hỗ trợ một phép kiểm ≠ lượt quét đã chạy phép kiểm ≠ đã xác minh an toàn.** Đây là ba cấp bằng chứng khác nhau.
- **DAST tự động** rất hữu ích cho khám phá, các phép kiểm lặp lại và các rule kỹ thuật đã được cấu hình, nhưng bị giới hạn bởi route, session, dữ liệu và oracle.
- **Kiểm thử thủ công** có lợi thế ở suy luận quyền, quy trình và bất biến nghiệp vụ; nó cũng có giới hạn về thời gian và tính lặp lại.
- **Không có ranh giới cứng giữa manual và automation.** Khi một kiểm thử thủ công đã xác định được oracle, nên cân nhắc biến nó thành regression test có thể chạy lại.
- **Phạm vi kiểm thử phải đo bằng operation × method × role × object × state**, không chỉ bằng số URL đã crawl.
- **Semgrep/CodeQL và ZAP bổ sung nhau**: phân tích mã tạo giả thuyết, DAST quan sát runtime, kiểm thử có ngữ cảnh giúp quyết định finding có thật hay không.
- **Mọi phép thử phải được phép, cô lập và có bằng chứng**, đặc biệt khi active scan hoặc workflow tạo side effect.
