# Kiểm thử API theo phiên bản và endpoint đã ngừng sử dụng

Một hệ thống có thể đã chuyển từ `/api/v1/orders` sang `/api/v2/orders`, cập nhật tài liệu và giao diện mới, nhưng **route v1 vẫn hoạt động** trong gateway, một service cũ hoặc một môi trường triển khai khác. Nếu v2 đã bổ sung kiểm tra quyền theo tenant, giới hạn dữ liệu trả về và validation chặt chẽ mà v1 không được cập nhật, người dùng hoặc client còn dùng v1 có thể đi vào một **đường xử lý bảo mật lỗi thời**. Ngược lại, có một route cũ còn phản hồi HTTP **không tự chứng minh có lỗ hổng**: một endpoint vẫn được duy trì theo hợp đồng, hoặc một câu trả lời `410 Gone`/redirect được thiết kế có thể là hành vi đúng.

Khó khăn cốt lõi là **kiểm kê phiên bản đang được triển khai và chứng minh mức độ tiếp cận của từng endpoint**, thay vì chỉ đọc file OpenAPI mới nhất hoặc chạy DAST trên URL của frontend hiện tại. Việc kiểm thử phải tính cả version trong path, host, header, query, media type, GraphQL field/schema và những route nội bộ được gateway ánh xạ. Một route “đã ngừng sử dụng” trong tài liệu chưa chắc đã bị gỡ khỏi ứng dụng đang chạy; cũng không nên gọi một route cũ là “zombie endpoint” nếu nhóm vẫn chủ đích cung cấp nó cho client được phép.

Bài thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là dùng **SAST với Semgrep/CodeQL** để xem định nghĩa route, handler và các biện pháp bảo vệ trong mã; dùng **DAST với OWASP ZAP**, browser và API contract tests để kiểm tra endpoint thực sự có thể truy cập; xử lý alert sai, khoảng trống coverage và báo cáo có bằng chứng; sau đó đưa kiểm thử hồi quy nhiều phiên bản vào **CI/CD**.

> **Phạm vi an toàn:** mọi ví dụ dùng staging/lab cô lập, tài khoản, tenant và dữ liệu giả. Chỉ kiểm tra hostname, gateway, method và route **được phép**. Không tự dò host/IP ngoài danh sách cho phép, không gửi payload tấn công vào production hoặc quét hàng loạt những phiên bản API không có trong phạm vi được duyệt. Nếu một endpoint cũ có tác dụng phụ, dùng bản sao có thể reset hoặc test double thay vì kích hoạt giao dịch thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **API version**, **deprecated**, **sunset**, **retired**, **disabled**, **orphan/shadow endpoint** và **compatibility route** theo bằng chứng.
2. Tạo inventory **version + host + method + route + môi trường + vai trò + trạng thái**, không bỏ qua version nằm trong header hoặc gateway.
3. Xác minh một endpoint cũ **còn nhận request, được định tuyến tới backend hay chỉ trả thông báo**, phân biệt `404/410` với `401/403/302→200 login` và lỗi môi trường.
4. Kiểm tra các nguy cơ cốt lõi **authentication, authorization/BOLA, dữ liệu trả về, mass assignment, validation và rate limits** trên những phiên bản được phép.
5. So sánh chính sách v1/v2 bằng **cùng một fixture, identity và business state**, phát hiện lỗ hổng do bảo vệ bị thiếu khi duy trì backward compatibility.
6. Kết hợp OpenAPI, code/routes, gateway config, access logs, ZAP History và Semgrep/CodeQL để nhận diện **route có trong nguồn nhưng chưa được test**.
7. Xử lý **false positive, false negative và analysis incomplete** với kết luận có phạm vi, confidence và severity tách riêng.
8. Thiết kế kiểm thử regression và quality gate khi deprecate, sunset hoặc gỡ một API trong **CI/CD**.

## 2. Hiểu vòng đời API: cũ không đồng nghĩa đã ngừng phục vụ

Các nhóm phát triển thường dùng các từ “legacy”, “deprecated”, “obsolete”, “sunset” và “retired” không thống nhất. Trước khi kiểm thử, cần thống nhất **nguồn sự thật về hợp đồng vòng đời**, ai sở hữu route và chính sách dành cho những client còn phụ thuộc.

| Trạng thái | Ý nghĩa thực hành | Hành vi runtime có thể đúng | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| **Active/current** | Phiên bản đang được hỗ trợ chính | Nhận request hợp lệ theo hợp đồng | Authentication, authorization, validation, dữ liệu và schema |
| **Supported legacy** | Phiên bản cũ nhưng còn được duy trì theo cam kết | Vẫn nhận request cho client phù hợp | Có được cập nhật bản vá bảo mật và giới hạn quyền giống chính sách hiện hành? |
| **Deprecated** | Được khuyến nghị ngừng dùng; thường có phiên bản thay thế | Có thể vẫn hoạt động trong thời gian chuyển đổi | Thông báo, kế hoạch chuyển đổi, độ bao phủ kiểm thử và mức phơi lộ |
| **Sunsetting / scheduled removal** | Đã thông báo mốc ngừng phục vụ | Có thể hoạt động trước mốc; sau mốc cần theo chính sách | Ngày hiệu lực, owner, traffic còn lại và lựa chọn migration |
| **Retired / disabled** | Theo quyết định đã ngừng cung cấp endpoint | 404, 410, cơ chế từ chối ổn định hoặc định tuyến chuyển đổi đã được duyệt | Có nhánh nào vẫn thực thi handler cũ khi đủ session/route/host không? |
| **Orphan/shadow/unmanaged** | Có thể tồn tại trong code/runtime nhưng thiếu quản trị/kiểm kê rõ | Tùy môi trường; không mặc định là public | Chủ sở hữu, mục đích, reachability, policy và biện pháp bảo vệ |

**Deprecated không đồng nghĩa disabled.** Một endpoint được gắn “deprecated” trong OpenAPI vẫn có thể được client gọi hợp lệ trong giai đoạn tương thích. Ngược lại, “retired” phải được định nghĩa bằng **hành vi kỳ vọng của deployment**: có nơi yêu cầu không route, nơi khác trả `410 Gone`, hoặc duy trì một đường chuyển đổi có kiểm soát. Đừng ép mọi tổ chức dùng cùng một status.

### 2.1. Các bước trong vòng đời có thể hình dung

```mermaid
flowchart LR
    A[API v1 đang hỗ trợ] --> B[Phát hành v2]
    B --> C[v1 được đánh dấu deprecated]
    C --> D[Thông báo và di chuyển client]
    D --> E[Sunset theo mốc được duyệt]
    E --> F[Gỡ route / chặn handler cũ]
    F --> G[Kiểm tra trên các môi trường và giám sát hồi quy]
    C --> H[Tiếp tục vá bảo mật v1 khi còn phục vụ]
    H --> D
```

Trong thực tế có thể có nhiều nhánh, hotfix và ngoại lệ được duyệt. Mục tiêu kiểm thử không phải buộc tất cả client nâng cấp ngay, mà là **không để một route được duy trì ngoài chính sách bảo mật hoặc một route tưởng đã gỡ còn xử lý dữ liệu**.

### 2.2. Deprecation và Sunset là thông tin vận hành, không phải xác minh bảo mật

OpenAPI có thể gắn `deprecated: true` cho operation hoặc thành phần. Một số API công bố kế hoạch chuyển đổi qua tài liệu, release notes, chính sách version support hoặc các header thông báo vòng đời như `Deprecation`/`Sunset` khi được triển khai đúng. Các tín hiệu ấy giúp client lập kế hoạch nhưng **không tự tắt endpoint, không chặn authentication và không sửa lỗi phân quyền**.

Không nên kết luận “route đã ngừng dùng” chỉ vì tài liệu mới không còn nêu nó. Cần hỏi **quyết định vòng đời, mốc hiệu lực, phạm vi host và hành vi dự kiến** từ chủ sở hữu API.

### 2.3. Phân biệt gỡ khỏi UI, gỡ khỏi tài liệu và gỡ khỏi runtime

| Bằng chứng | Điều có thể kết luận | Điều chưa được chứng minh |
| --- | --- | --- |
| Frontend không còn gọi v1 | Một UI/client đã chuyển đường gọi | Mobile app, đối tác hoặc người gọi trực tiếp không dùng v1 |
| OpenAPI mới không liệt kê v1 | Contract công bố có thể đã thay đổi | Router/gateway/backend thực tế không còn phục vụ |
| Controller v1 bị xóa từ repo chính | Không còn handler ở phần mã được xét | Có service phụ, artifact cũ, cache/gateway hoặc deployment khác |
| Gateway trả 404 cho một request guest | Guest không lấy được route ở tình huống đó | Request authenticated/host khác có tới backend cũ hay không |
| Lab đối chiếu mọi tuyến đã duyệt sau khi gỡ | Có cơ sở về việc retired trong **scope đã kiểm tra** | Tất cả môi trường và client ngoài scope cũng đã gỡ |

## 3. Vì sao API phiên bản cũ có thể làm tăng bề mặt tấn công?

### 3.1. Bản vá bảo mật không đồng đều

Ví dụ trong v2, service đã thêm điều kiện `tenant_id = currentTenant` và chỉ trả các trường dữ liệu cần thiết. V1 vẫn dùng repository query cũ theo `id` mà không ràng tenant, hoặc serialize entity chứa trường nội bộ. Client dùng v1 có thể làm lộ vấn đề **BOLA/excessive data exposure** dù UI chính đã dùng v2 an toàn hơn.

**Không thể khẳng định v1 lỗi chỉ vì nó cũ**. Cần so controller, service, repository, filter chain và response theo hợp đồng; một tổ chức có thể dùng chung implementation được vá cho cả hai version.

### 3.2. Auth/security policy khác nhau giữa gateway và backend

Một gateway có thể áp `JWT validation` cho `/api/v2/**` nhưng matcher cũ `/v1/**` chưa cập nhật. Backend v1 có thể tin gateway đã xác thực và bỏ kiểm tra object-level permissions. Hoặc API v1 tồn tại qua hostname legacy khác không đi qua gateway chính.

Không nên suy một endpoint public chỉ từ cấu hình bên ngoài: cần xác nhận **đường request thực tế, các lớp lọc và quyền đến từng dữ liệu**.

### 3.3. Không đồng nhất schema/validation

V2 có thể hạn chế trường được cập nhật và loại bỏ tham số nguy hiểm; v1 vẫn chấp nhận request body chứa các trường không được phép. Trong thiết kế API, đây có thể là **mass assignment/over-posting** nếu hệ thống bind trực tiếp dữ liệu client vào model và thay đổi trường nhạy cảm.

Những dấu hiệu cần rà:

- request DTO của v1 nhận nhiều field hơn cần thiết;
- dùng entity trực tiếp làm request body;
- các trường như `role`, `tenantId`, `ownerId` hoặc `status` do server quản lý lại được client gửi tới;
- xử lý dữ liệu qua ORM/serializer mặc định không có allowlist field;
- validation/mapping của v1 khác chính sách hiện hành.

### 3.4. API “đã nghỉ” nhưng vẫn có traffic

Một route không xuất hiện trong UI mới vẫn có thể được gọi bởi mobile app phiên bản cũ, đối tác, batch job hoặc service khác. Bất ngờ chặn nó có thể làm gián đoạn nghiệp vụ. Vì vậy kiểm thử bảo mật cần đi kèm **quan sát usage** và **kế hoạch migration**.

Traffic có thể bị ẩn sau gateway/CDN, job nội bộ hoặc log chưa đầy đủ. Không có request trong một cửa sổ đo **không chứng minh không còn client**, nhất là các job chạy theo tháng hoặc theo sự kiện.

### 3.5. Khác biệt version có thể gây lỗi ngoài bảo mật

Một thay đổi trả `404`/`410` hoặc redirect có thể phá client không hiểu phản hồi mới, dẫn đến retry storm hoặc queue backlog. Điều này là **nguy cơ tính sẵn sàng/khả năng tương thích**, không tự là lỗ hổng; cần test migration, health và thời gian giảm tải theo kế hoạch.

## 4. Version có thể nằm ở nhiều tầng, không chỉ /v1 trong URL

### 4.1. Các kiểu versioning

| Kiểu | Ví dụ | Điểm dễ bỏ sót |
| --- | --- | --- |
| Path prefix | `/api/v1/orders` → `/api/v2/orders` | Router v1 vẫn mở ở gateway/backend |
| Host/subdomain | `v1.api.example.test` → `api.example.test` | Host cũ còn DNS/ingress hoặc certificate |
| Query parameter | `/api/orders?apiVersion=1` | Code mặc định version khác hoặc thiếu allowlist |
| Header | `X-Api-Version: 1` | Gateway/cache xử lý thiếu nhất quán |
| Media type negotiation | `Accept: application/vnd.example.orders.v1+json` | Client mặc định sai hoặc endpoint chấp nhận cả kiểu cũ |
| GraphQL | Trường/query/mutation được đánh dấu deprecated | Cùng `POST /graphql`, field cũ vẫn được gọi |
| RPC/gRPC | Package/service/method version cũ | Không hiện như URL REST điển hình trong ZAP History |
| WebSocket message protocol | Operation/message type với version riêng | Handshake giống nhau nhưng hành vi bên trong khác |

Version trong path thường dễ tìm bằng crawler hơn version trong header hoặc GraphQL schema. Kiểm kê chỉ dựa trên “tập URL đã thấy” có thể **bỏ sót nhiều hợp đồng API thực tế**.

### 4.2. Bản đồ các lớp định tuyến

```mermaid
flowchart TD
    C[Web/mobile/partner clients] --> DNS[DNS / host / CDN]
    DNS --> GW[Ingress / API gateway / WAF]
    GW --> R[Application router / version negotiation]
    R --> V1[v1 controller / compatibility handler]
    R --> V2[v2 controller]
    V1 --> S1[Service / repository / data]
    V2 --> S2[Service / repository / data]
    GW --> GONE[410 / 404 / approved retirement response]
```

Một route cũ có thể bị chặn ở gateway nhưng handler vẫn tồn tại trong backend. Điều này cần phân biệt **lỗ hổng reachable trong scope hiện tại** với **code nguy hiểm có thể trở nên reachable khi thay đổi routing**. Nếu có đường truy cập trực tiếp backend **thuộc phạm vi được duyệt**, phải kiểm thử bằng phương thức được phép; không tự vượt firewall hoặc quét subnet để tìm IP trực tiếp.

### 4.3. Schema version và dữ liệu version

API version không phải lúc nào cũng tương ứng database schema version hoặc deploy artifact version. Một API v1 có thể chạy bằng cùng code và DB với v2; một client mới cũng có thể gửi format cũ. Khi báo cáo, ghi **API contract version**, **artifact commit**, **runtime environment** và **schema/feature flag liên quan** thành các trường riêng, tránh nhầm khái niệm.

## 5. Kiểm kê bề mặt API theo version: kết hợp nhiều nguồn bằng chứng

### 5.1. Nguồn cần đối chiếu

| Nguồn | Khám phá được gì? | Giới hạn |
| --- | --- | --- |
| OpenAPI/Swagger contracts | Routes, methods, schemas, security requirements, `deprecated` | Có thể không phản ánh đúng runtime hoặc không liệt kê internal routes |
| Controller/routes trong mã | Mapping và version negotiation được viết ở commit | Có thể chưa được deploy hoặc bị gateway chặn |
| Gateway/ingress policy đã được cấp quyền | Host, path rewrite, auth policies, routing | Không nói chắc handler có thực thi hay không |
| Access logs/APM | Request thực tế theo host/route/method, thời gian, lỗi | Thiếu traffic không chứng minh route không tồn tại; có thể thiếu header/version |
| ZAP Sites/History | URL, request/response thực đã đi qua proxy | Không nhìn thấy request từ client/server khác hoặc chưa qua proxy |
| Browser/mobile/API tests | Hành trình thực theo role/state | Chỉ bao phủ phiên bản/client được cấu hình |
| Semgrep/CodeQL | Định nghĩa route, đường dữ liệu đến sink trong mã | Không tự xác minh runtime reachability qua gateway |
| CMDB/API catalog và ticket retirement | Ownership, chính sách hỗ trợ, ngày ngừng | Có thể chậm cập nhật |

**Không có một nguồn đơn lẻ đáng coi là “toàn bộ bề mặt API”.** Mục tiêu là liên kết những nguồn này bằng version, service owner, method+route, môi trường, phiên bản deploy và mức tin cậy của kết luận.

### 5.2. Mẫu inventory

| Version | Host / method + route | Môi trường | Trạng thái dự kiến | Bằng chứng runtime | Owner |
| --- | --- | --- | --- | --- | --- |
| v1 | `GET api.staging.example.test /api/v1/orders/{id}` | staging | Deprecated, còn hỗ trợ có hạn | 200 JSON khi user test hợp lệ | Orders team |
| v1 | `POST ... /api/v1/orders/{id}/cancel` | staging | Retired theo kế hoạch | 410 khi test đúng method và phiên | Orders team |
| v2 | `GET ... /api/v2/orders/{id}` | staging | Active | 200 JSON và authZ assertion | Orders team |
| v2 | `PATCH ... /api/v2/profile` | staging | Active | Có trong contract; chưa quan sát | Identity team |
| header-v1 | `GET ... /api/reports`, `X-Api-Version: 1` | staging | Legacy | Chưa test version negotiation | Reports team |
| GraphQL | `POST /graphql`, mutation `cancelOrderLegacy` | staging | Deprecated field | Không có client test hiện tại | GraphQL team |

**Đây là dữ liệu giả định** để học cách lập bảng, không phải một hệ thống đã được quét. Route chưa quan sát phải có status **NOT_TESTED/UNKNOWN**, không tự coi là retired chỉ vì không có traffic.

### 5.3. Đơn vị inventory phù hợp cho bảo mật

Không dừng ở “một URL”, bởi cùng path có thể có GET/POST khác quyền, hoặc cùng GraphQL endpoint có nhiều operation.

```text
API test target =
    (environment + host + API version selector +
     HTTP method / operation + normalized route +
     credential type + role/tenant + business state)
```

Ví dụ một cặp `GET /api/v1/orders/{id}` cho **Alice đọc đơn A** khác với **Bob đọc đơn A**, dù method và path giống nhau: đây là điều kiện căn bản để kiểm tra BOLA/IDOR.

### 5.4. Chuẩn hóa nhưng không xóa thông tin quan trọng

Nhóm có thể gộp `/orders/ORDER-A` và `/orders/ORDER-B` thành `/orders/{id}` để thống kê route, nhưng **phải giữ test case, owner/tenant và bản ghi cụ thể** trong dữ liệu test đã vệ sinh. Với path rewriting, cũng phải ghi cả **external route** và **backend route sau rewrite** nếu thông tin được phép đọc, nếu không khó phân tích vì sao request bypass hoặc không tới handler.

Tránh đưa cookie, token, thông tin cá nhân, raw query string có secret hoặc response body nhạy cảm vào inventory phổ biến. Giữ **tên field và loại dữ liệu** thay vì giá trị thật khi chỉ cần thống kê.

## 6. Thiết kế preflight trước khi kiểm thử phiên bản cũ

Mục tiêu preflight là chứng minh **đúng deployment và đúng hợp đồng**, không vô tình dùng URL production hoặc rơi về trang login.

### 6.1. Những điều cần xác minh trước khi gửi request

1. **Quyền và phạm vi:** host, port, đường path, phương thức và version selector đã được chủ sở hữu cho phép.
2. **Deployment:** đúng môi trường staging/lab, commit/artifact, gateway và chính sách route liên quan.
3. **Trạng thái phiên bản:** owner xác nhận `active/deprecated/retired` theo ngày và phạm vi đã biết.
4. **Tài khoản test:** guest, Alice, Bob, admin thử nghiệm nếu cần, không dùng đặc quyền production.
5. **Dữ liệu giả:** bản ghi A/B, tenant và workflow state để endpoint trả **kết quả có ý nghĩa**.
6. **Authentication canary:** server xác nhận đúng identity/role; request route bảo vệ không bị chuyển thành HTML login.
7. **Health và cleanup:** readiness, rate limit, giới hạn thao tác và phương án khôi phục fixture.
8. **Chế độ kiểm thử:** chỉ GET/read-only cho giai đoạn khám phá ban đầu; hành vi đổi state dùng test có kiểm soát, không để spider thực hiện tùy ý.

### 6.2. Positive và negative controls

Đối với một endpoint cũ được lên kế hoạch retired, hãy thiết kế:

| Đối chứng | Danh tính | Request | Điều muốn phân biệt |
| --- | --- | --- | --- |
| **Current positive** | Alice (hợp lệ) | `GET /api/v2/orders/ORDER-A` | Fixture và đường v2 thực sự hoạt động |
| **Legacy reachability** | Alice (hợp lệ) | `GET /api/v1/orders/ORDER-A` | V1 vẫn phục vụ JSON hay đã ngừng theo policy? |
| **Guest negative** | Chưa đăng nhập | Cùng path phù hợp | Authentication có được yêu cầu? |
| **Other-owner negative** | Bob | Cùng ID `ORDER-A` | Authorization/BOLA, không chỉ authentication |
| **Unknown resource** | Alice | `ORDER-UNKNOWN` | Phân biệt 404 do thiếu fixture với retired response |
| **Wrong method** | Alice | Method không thuộc contract | Phân biệt 405 do routing với route đã gỡ |

**Không được dùng một request guest trả 404 để khẳng định v1 đã bị gỡ.** Cần đối chứng với tài nguyên tồn tại, đúng method, đúng host và session hợp lệ; nhiều ứng dụng cố ý trả 404 thay 403 để che giấu tài nguyên.

### 6.3. Nguyên tắc an toàn cho negative test

Các ca kiểm thử phân quyền chỉ truy vấn **tài nguyên giả thuộc lab**. Không thử đoán ID thật của người dùng khác, không lấy dữ liệu ngoài chính sách và không mở rộng truy cập vì thấy route cũ. Với dữ liệu được trả ngoài dự kiến, giữ **bằng chứng tối thiểu đã che giá trị**, dừng theo chính sách và báo owner.

## 7. Kiểm chứng endpoint “ngừng sử dụng” còn phục vụ hay không

### 7.1. Cây quyết định

```mermaid
flowchart TD
    A[Endpoint v1 trong inventory] --> B{Owner xác nhận status và policy?}
    B -->|Không| U[UNKNOWN: cần làm rõ lifecycle, không đoán]
    B -->|Có| C{URL/host/method nằm trong approved scope?}
    C -->|Không| S[OUT_OF_SCOPE: không tự quét]
    C -->|Có| D[Thử read-only baseline có fixture đúng]
    D --> E{Response và session hợp lệ?}
    E -->|302 login/401/403| F[Kiểm tra identity, quyền, policy; chưa kết luận retired]
    E -->|404/410| G[Phân biệt route retirement với thiếu resource/gateway]
    E -->|200 JSON hoặc response nghiệp vụ| H[Route đang phục vụ hành vi trong scope]
    E -->|5xx/timeout| I[Analysis incomplete hoặc lỗi môi trường]
    G --> J[Đối chiếu positive control, gateway log và contract]
    H --> K{Có trái chính sách retirement?}
    K -->|Có| L[Review exposure và test security theo quyền]
    K -->|Không| M[Supported legacy: kiểm thử hồi quy bảo mật]
```

### 7.2. Đọc status HTTP đúng ngữ cảnh

| Quan sát | Điều có thể xảy ra | Bước xác minh |
| --- | --- | --- |
| `200 application/json` | V1 thật sự phục vụ; hoặc gateway trả compatibility response | So schema, fixture, backend trace và owner |
| `200 text/html` | Login page sau redirect, SPA fallback hoặc tài liệu | Xem redirect chain, Content-Type và final URL |
| `301/302/307/308` | Login, rewrite hoặc migration redirect | Xem đích và phương thức, không coi tự động là retired |
| `401` | Không có phiên/token hợp lệ | Dùng canary và tài khoản test hợp lệ |
| `403` | Sai quyền, WAF hoặc route policy | Tìm tầng phát response, đúng role và scope |
| `404` | Không có route, không có bản ghi hoặc che giấu theo quyền | Positive/negative fixture + gateway/router evidence |
| `405/415` | Sai method hoặc media type | Sửa request theo contract |
| `410 Gone` | Endpoint/tài nguyên được báo đã mất theo policy | Xác nhận đúng tầng, host, session và mọi version selector |
| `429` | Rate/quota bị chặn | Giảm tải, ghi coverage gap |
| `5xx/timeout` | Backend/gateway lỗi, hoặc test environment không khỏe | Health, trace, baseline và dừng nếu có tác động |

**410 là tín hiệu tốt cho chính sách retirement nhưng không tự chứng minh mọi đường cũ đã biến mất.** Có thể còn đường host khác, version selector khác hoặc route/backend khác. Không thử những đường đó nếu chúng chưa được duyệt; báo gap để owner bổ sung phạm vi kiểm thử.

### 7.3. Ví dụ cURL quan sát response gốc

```bash
# Chỉ dùng domain lab được cấp quyền, không truyền secret.
# Không auto-follow redirect để thấy tầng từ chối ban đầu.
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code} type=%{content_type}\n' \
  https://api.staging.example.test/api/v1/orders/ORDER-A
```

Theo mặc định cURL không follow redirect nếu không thêm `--location`. Lệnh này là **guest read-only probe**, chỉ giúp quan sát response ban đầu. Muốn xác nhận retired hay BOLA với dữ liệu bảo vệ, cần **session test qua kênh bí mật thích hợp** và một bộ assertion trong API test; không đưa cookie/Authorization vào command line hoặc log công khai.

### 7.4. Hợp đồng nghỉ hưu phải có test bất biến

Ví dụ owner định nghĩa: “sau mốc retirement, mọi lời gọi từ ingress công khai tới `/api/v1/orders/**` đều nhận 410 có cấu trúc, không tới business handler; v2 tiếp tục phục vụ.” Khi đó test phải kiểm tra:

- v2 positive control vẫn hoạt động với fixture đúng;
- v1 trả status và schema do hợp đồng xác định trên các method thuộc phạm vi;
- không có side effect ở v1, kể cả khi request có account hợp lệ;
- nếu có nhiều gateway/host được phép, mỗi nơi được kiểm tra riêng;
- log cho thấy handler cũ **không được gọi** khi có bằng chứng backend phù hợp.

Nếu status thực tế của tổ chức là 404 thay vì 410, không nên thay bằng 410 chỉ để “giống một lời khuyên”; điều quan trọng là **trùng với chính sách đã duyệt và có bằng chứng không thực thi đường cũ**.

## 8. Kiểm thử chênh lệch bảo mật giữa các phiên bản

Khi v1 và v2 đều còn phục vụ, mục tiêu không phải chỉ xác nhận chúng trả cùng JSON: **hợp đồng khác nhau có thể hợp lệ**, nhưng những bất biến bảo mật như **cô lập tenant, quyền sở hữu, trường dữ liệu nhạy cảm và thao tác không được phép** vẫn phải được duy trì trên mọi phiên bản đang hỗ trợ.

### 8.1. Ma trận kiểm thử theo user và tài nguyên

Giả sử lab có ba tài khoản thử và ba đơn hàng giả:

| Danh tính | Tenant | Tài nguyên sở hữu | Quyền theo chính sách |
| --- | --- | --- | --- |
| `alice` | `tenant-a` | `ORDER-A` | Đọc đơn của chính Alice |
| `bob` | `tenant-a` | `ORDER-B` | Không đọc đơn của Alice, trừ khi chính sách cho rõ |
| `chloe` | `tenant-b` | `ORDER-C` | Không đọc đơn của tenant khác |

Với một API v1 và v2 đang được phép gọi, thiết kế:

| ID | Version | Danh tính | Endpoint | Kết quả bảo mật kỳ vọng |
| --- | --- | --- | --- | --- |
| `V1-A` | v1 | Alice | `GET /api/v1/orders/ORDER-A` | Được đọc dữ liệu giả đúng policy |
| `V1-B` | v1 | Bob | `GET /api/v1/orders/ORDER-A` | Không lộ dữ liệu của Alice |
| `V1-C` | v1 | Chloe | `GET /api/v1/orders/ORDER-A` | Không vượt ranh giới tenant |
| `V1-G` | v1 | Guest | `GET /api/v1/orders/ORDER-A` | Bị từ chối khi route yêu cầu auth |
| `V2-A` | v2 | Alice | `GET /api/v2/orders/ORDER-A` | Được đọc đúng schema v2 |
| `V2-B` | v2 | Bob | `GET /api/v2/orders/ORDER-A` | Không lộ dữ liệu của Alice |
| `V2-C` | v2 | Chloe | `GET /api/v2/orders/ORDER-A` | Không vượt tenant |
| `V2-G` | v2 | Guest | `GET /api/v2/orders/ORDER-A` | Bị từ chối theo auth policy |

**Phép thử A thành công là điều kiện đối chứng quan trọng.** Nếu Bob nhận 404 nhưng Alice cũng nhận 404 với cùng `ORDER-A`, có thể fixture sai, backend v1 chưa được bật hoặc request dùng sai version selector. Không nên kết luận BOLA đã được bảo vệ chỉ từ một 404 không có đối chứng dương tính.

### 8.2. Cùng policy không đồng nghĩa cùng HTTP status

Một API có thể dùng `403` khi không có quyền, API khác dùng `404` để không tiết lộ sự tồn tại tài nguyên. Có khi v1 trả XML, v2 trả JSON; khi đó **response format có thể khác** mà vẫn đúng bảo mật. Nên kiểm tra các **bất biến**:

- Bob/Chloe **không nhận dữ liệu của Alice**, không tạo tác dụng phụ trên đơn A;
- Alice chỉ nhận field thuộc contract, không có secret hoặc dữ liệu nội bộ;
- login/role được server xác minh trên đúng version route;
- kiểm tra quyền xảy ra **trước khi trả dữ liệu hoặc gọi hành động gây side effect**;
- thay đổi version không âm thầm hạ yêu cầu bảo mật.

Trong báo cáo, lưu **expected status theo hợp đồng của từng phiên bản**; không ép mọi API phải trả một status giống nhau.

### 8.3. Thử ngữ cảnh version trong header

Nếu version được chọn qua header, hai request tới cùng route có thể dẫn đến handler khác. Một inventory chỉ lưu `GET /api/orders` sẽ không phân biệt chúng.

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: api.staging.example.test
Accept: application/vnd.example.orders.v1+json
Authorization: <test-identity-managed-securely>
```

Với version v2:

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: api.staging.example.test
Accept: application/vnd.example.orders.v2+json
Authorization: <test-identity-managed-securely>
```

Đây là cú pháp **minh họa** cho hợp đồng media type riêng; không giả định mọi API đều triển khai version negotiation như vậy. Trước khi so sánh, xác nhận header thực sự được gateway/router dùng để chọn version và response có media type theo contract.

### 8.4. Test business state cho thao tác thay đổi dữ liệu

Một endpoint hủy đơn v1 có thể thiếu kiểm tra “đơn chưa thanh toán”, trong khi v2 đã có. Nhưng một thử nghiệm hủy đơn có thể tạo side effect thật. Trong lab:

1. Seed `ORDER-A` trạng thái `CREATED` trong tenant A.
2. Xác minh Alice có quyền hủy đơn A trên version được hỗ trợ.
3. Với Bob hoặc tenant khác, dùng **bản ghi giả độc lập** và kiểm tra không có tác dụng phụ.
4. Reset fixture trước khi thử version khác, không so v1 lúc đơn CREATED với v2 lúc đã CANCELLED.
5. Kiểm tra audit/queue và trạng thái sau test; đóng transaction hoặc cleanup theo thiết kế.

Nếu route v1 theo chính sách đã retired, mục tiêu không phải **cố hủy đơn cho thành công** mà là chứng minh request không đi tới nhánh thay đổi trạng thái theo chính sách retirement.

## 9. Những nhóm vấn đề bảo mật cần so giữa v1 và v2

### 9.1. Authentication và token scope

Một endpoint v1 có thể nhận bearer token đã hết hiệu lực hoặc token cấp cho audience khác; v2 áp validation đầy đủ. Có thể xuất hiện ở gateway policy, filter chain hoặc thư viện xác thực cũ. Test theo **token thử hợp lệ và không hợp lệ do chủ sở hữu cung cấp**, không tự tạo token giả mạo bất hợp pháp hoặc dùng thông tin xác thực production.

Điểm phải ghi: **client type**, cơ chế auth, expected audience/scope/issuer nếu hệ thống dùng OIDC/JWT, kết quả server canary và vai trò. 401/403 từ gateway có thể cho thấy một lớp bảo vệ, nhưng muốn kết luận backend route v1 đã retired phải có thêm bằng chứng.

### 9.2. BOLA/IDOR và phân quyền theo đối tượng

BOLA xuất hiện khi user được xác thực nhưng truy cập hoặc thao tác tài nguyên **không được phép**. Nó khác với API không yêu cầu login. V1 có thể lọc theo ID mà thiếu `owner/tenant`; v2 có thể dùng policy ở service hoặc repository.

Test cần tài nguyên tồn tại, user A/B tách phiên và **cùng một ID giả**. Đừng chỉ thử ID ngẫu nhiên không tồn tại; một 404 không đủ đánh giá quyền trên tài nguyên thật.

### 9.3. Excessive data exposure

Một response v1 có thể trả entity ORM trực tiếp, bao gồm field `internalNotes`, `tenantId`, trạng thái kiểm duyệt hoặc metadata nhạy cảm; v2 sử dụng DTO hạn chế field. Có thể xác minh bằng **snapshot/schema diff** và fixture có giá trị giả rõ ràng.

Không chia sẻ response chứa dữ liệu thật trong issue hoặc PR. Khi phát hiện field lộ ra, ghi **tên trường, loại dữ liệu, policy và bằng chứng đã che giá trị**; severity còn phụ thuộc tài sản, quyền và khả năng tiếp cận.

### 9.4. Mass assignment / over-posting

V1 có thể bind JSON thẳng vào entity có các trường server quản lý. Kiểm tra an toàn bằng dữ liệu giả như `displayName` và một trường **không được client sửa** theo hợp đồng (ví dụ `isAdmin`), rồi xác minh server có từ chối/bỏ qua hợp lệ và state có giữ nguyên không.

**Không dùng tài khoản thật hoặc đổi quyền production** để chứng minh. Trong staging, ưu tiên integration test với DTO/mapper và dữ liệu giả, giữ nguyên phiên/quyền/CSRF, nhằm phân biệt lỗi schema với lỗi thay đổi trường bị cấm.

### 9.5. Validation, injection và xử lý đầu ra

V1 có thể nối `filter` vào SQL text hoặc xuất HTML thô, trong khi v2 dùng query binding/autoescaping. Kiểm tra:

- request có **đúng schema/version** và đủ fixture để đi tới sink;
- input nào do client kiểm soát, đi qua helper nào;
- có parameterization, output encoding hoặc sanitizer đúng ngữ cảnh không;
- scanner có bị 400/404/login trước khi đến sink không;
- alert Semgrep/CodeQL liên quan code được deploy ở v1 hay v2.

Không mặc định “DAST 0 alerts tại v1” nghĩa SQL injection đã được loại trừ nếu scanner chưa xác minh được session và reachability.

### 9.6. Rate limits, quota và chi phí tài nguyên

API v2 có thể bị giới hạn theo user/tenant, nhưng v1 dùng matcher legacy không có quota; một endpoint tốn tài nguyên có thể tạo rủi ro availability. Test trên staging với **mức tải được duyệt**, không cố stress hệ thống đến khi hỏng. Kiểm tra cấu hình gateway, response 429 trong điều kiện nhẹ, resource metrics và khả năng kiểm soát chi phí. Tỷ lệ giới hạn khác nhau có thể là hợp đồng có chủ đích; cần hỏi owner trước khi gọi là vulnerability.

### 9.7. Cấu hình CORS/CSRF và client web cũ

Nếu v1 hỗ trợ browser cookie-authenticated requests nhưng v2 chỉ có token do client gắn thủ công, rủi ro **CSRF** khác nhau. Cần kiểm tra cơ chế **credential tự động**, token chống CSRF, Origin/Fetch Metadata và CORS theo đúng thiết kế; không tự cho rằng API JSON hoặc route cũ đều có CSRF. Với version gắn header, cần xét khả năng browser/form tạo đúng request và chính sách preflight.

## 10. Ví dụ Java/Spring: route v1 và v2 phải chia sẻ bất biến quyền

### 10.1. Một mẫu v1 có dấu hiệu cần rà soát

Giả sử phiên bản cũ cho phép lấy đơn theo ID:

```java
// Ví dụ minh họa logic lỗi; không dùng trực tiếp trong ứng dụng thật.
@RestController
@RequestMapping("/api/v1/orders")
class OrdersV1Controller {

    private final OrderRepository repository;

    OrdersV1Controller(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    OrderEntity getOrder(@PathVariable String id) {
        return repository.findByExternalId(id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));
    }
}
```

Vấn đề cần xác minh ở đây là **controller trả entity theo ID mà không có kiểm tra chủ thể trong đoạn code này**. Nhưng không được khẳng định chắc chắn BOLA chỉ từ snippet: security filter, repository policy hoặc service khác có thể áp authorization. Cần xem **đường xử lý đầy đủ**, runtime routing và user/tenant policy.

### 10.2. Mẫu service tập trung quyền cho những version còn hỗ trợ

Một hướng thiết kế v2 và v1 còn được hỗ trợ là dùng **cùng một service bảo đảm quyền** thay vì sao chép logic:

```java
@Service
class OrderReadService {
    private final OrderRepository repository;

    OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderSummary readForUser(
            String externalId,
            String tenantId,
            String authenticatedSubject) {

        OrderEntity order = repository
            .findByExternalIdAndTenantId(externalId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        if (!order.getOwnerSubject().equals(authenticatedSubject)) {
            // Có thể chọn 403/404 theo chính sách thông báo tài nguyên.
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }

        // DTO chỉ chứa các trường được phép trả.
        return new OrderSummary(order.getExternalId(), order.getTotal());
    }
}
```

Đây là **một mô hình ví dụ**, không phải chính sách quyền toàn diện. Ứng dụng thực phải lấy tenant/subject từ **security context đã xác thực**, không tin các giá trị tenant/owner do client tự gửi, và có thể cần nhiều loại role/chia sẻ tài nguyên. Repository cần ràng scope truy cập thích hợp, phương thức truy vấn/transaction an toàn và chính sách xóa mềm khi cần.

Một số tổ chức cố ý cho phép agent hỗ trợ truy cập đơn thuộc tenant theo policy khác, vì vậy đoạn kiểm tra owner trong ví dụ cần được điều chỉnh theo chính sách đã phê duyệt.

### 10.3. Handler tương thích vẫn phải dùng service đúng

Ví dụ v1 còn được hỗ trợ chuyển request sang service an toàn:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrdersV1CompatibleController {

    private final OrderReadService service;

    OrdersV1CompatibleController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderV1Dto getOrder(@PathVariable String id,
                        Authentication authentication) {
        String subject = authentication.getName();
        String tenantId = resolveTenantFromTrustedContext(authentication);
        OrderSummary summary = service.readForUser(id, tenantId, subject);
        return OrderV1Dto.from(summary);
    }
}
```

Hàm `resolveTenantFromTrustedContext(...)` và DTO trong ví dụ là **cấu phần giả định**: không thể copy/paste chạy ngay nếu dự án chưa định nghĩa. Ý chính là v1 có thể giữ **schema response cũ** nhưng không được bỏ những **bất biến bảo mật hiện hành**. Nếu hợp đồng retirement yêu cầu không phục vụ v1, nên gỡ/chặn route theo chính sách thay vì duy trì controller tương thích.

### 10.4. Gỡ route trong code chưa chắc gỡ ở runtime

Giả sử controller cũ đã xóa ở commit mới, nhưng gateway vẫn route tới một pod giữ artifact cũ hoặc một deployment độc lập. SAST trên main branch có thể không thấy controller, trong khi DAST trên staging lại nhận response JSON từ v1.

Phải gắn **commit/build/container digest** của từng service với request từ gateway, đồng thời xác minh cấu hình route. Một finding “unexpected reachable legacy API” cần bằng chứng **runtime** và owner, không chỉ kết luận từ việc git không còn file.

## 11. Ví dụ test với Spring MockMvc và API test thực

### 11.1. Kiểm thử chính sách retirement

Giả sử **contract của lab** quy định v1 phải trả `410 Gone` ngay tại gateway/controller mà không thực hiện business action; v2 vẫn phục vụ tài nguyên test:

```java
// Minh họa một phần integration test có Spring Security test dependency.
@SpringBootTest
@AutoConfigureMockMvc
class ApiVersionContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void retiredV1DoesNotServeOrders() throws Exception {
        mvc.perform(get("/api/v1/orders/ORDER-A")
                .with(user("alice")))
            .andExpect(status().isGone());
    }

    @Test
    void currentV2StillServesAuthorizedOwner() throws Exception {
        mvc.perform(get("/api/v2/orders/ORDER-A")
                .with(user("alice")))
            .andExpect(status().isOk());
    }
}
```

**Giới hạn ví dụ:** các import và fixture/service được lược bớt; ứng dụng phải có tài khoản/test authentication và dữ liệu giả phù hợp. Nếu phiên bản thực được retired bằng **404 ở gateway**, MockMvc controller test **không kiểm chứng gateway**; cần thêm integration/E2E test từ cùng ingress mà client thực sử dụng. Một test GET v1 trả 410 cũng chưa chứng minh POST v1 không gây side effect.

### 11.2. Kiểm tra không có tác dụng phụ

Với endpoint legacy đổi state, cần xác minh **không gọi service thay đổi dữ liệu** khi policy yêu cầu đã retired. Có thể dùng:

- mock/spy service tại integration test để xác nhận handler không bị gọi;
- fixture DB và assertion về bản ghi trước/sau;
- sandbox queue/email để phát hiện tác vụ nền;
- audit trace có run ID và sự kiện test, không chứa secret.

Không chỉ dựa vào 410/404 ở client nếu có khả năng proxy trả response sau khi backend đã xử lý hoặc request bị queue lại. Tuy nhiên, không cần tạo tác động nặng chỉ để lấy thêm bằng chứng; owner có thể xác minh routing/handler bằng review cấu hình và test double.

### 11.3. Test phân quyền song song giữa các version

Một bài integration test có thể tái sử dụng bảng dữ liệu Alice/Bob:

```text
Arrange:
  ORDER-A owner=alice tenant-a
  ORDER-B owner=bob   tenant-a
  user alice/bob là hai test identities riêng

Test V1 (nếu v1 vẫn supported):
  alice GET ORDER-A => allowed
  bob   GET ORDER-A => denied; body không lộ dữ liệu A

Test V2:
  alice GET ORDER-A => allowed
  bob   GET ORDER-A => denied; body không lộ dữ liệu A

Verify:
  phiên không bị trộn, route đúng, response schema theo version,
  state không bị thay đổi bởi GET
```

Đừng dùng chung browser context hoặc cookie jar cho Alice/Bob, nhất là khi một test logout/refresh có thể làm hỏng phiên của test khác.

### 11.4. Kiểm tra từ ngoài gateway với Playwright APIRequestContext

Để kiểm thử route trên deployment thật, một test runner HTTP (Playwright hoặc client tương đương) có thể gọi từng version. Ví dụ sau giả định một token **lab** được cấp cho người dùng A, contract đã nêu v1 retired là 410 và v2 trả JSON:

```typescript
import { test, expect } from '@playwright/test';

test('version policy through approved staging ingress', async ({ request }) => {
  const token = process.env.LAB_TEST_ACCESS_TOKEN;
  if (!token) throw new Error('Missing lab test credential');

  const headers = { Authorization: `Bearer ${token}` };

  const oldResponse = await request.get('/api/v1/orders/ORDER-A', {
    headers,
    maxRedirects: 0,
  });
  expect(oldResponse.status()).toBe(410); // Chỉ đúng nếu policy đã chọn 410.

  const currentResponse = await request.get('/api/v2/orders/ORDER-A', {
    headers,
    maxRedirects: 0,
  });
  expect(currentResponse.status()).toBe(200);
  expect(currentResponse.headers()['content-type'])
    .toContain('application/json');
  const order = await currentResponse.json();
  expect(order.id).toBe('ORDER-A');
});
```

Ứng dụng lab cần có `baseURL` trong cấu hình Playwright, token được secret store cấp cho đúng **user/tenant**, và route/response như ví dụ. **Không chép token vào file**, không log header. Header Authorization là một biến thể; nếu app dùng session cookie, phải dùng context/cookie và canary phù hợp thay vì tự giả định Bearer.

**Lưu ý:** đoạn code trên là một mẫu kiểm thử **đặc tả hành vi**, không phải xác nhận đã chạy thành công trên một hệ thống thật.

## 12. Sử dụng OWASP ZAP để đối chiếu version ở runtime

### 12.1. Có nhiều nguồn traffic mới đủ bề mặt

ZAP có thể quan sát browser/API client qua proxy, tổ chức host/URL trong **Sites/History**, phân tích thụ động và chạy các phép kiểm thử động theo scope. Để thấy version cũ:

- cho test runner gọi **đúng v1/v2 được duyệt** qua ZAP proxy;
- nhập hoặc dùng mô tả API/OpenAPI cho từng version nếu được cung cấp, sau đó bổ sung session/fixture;
- quan sát client mobile/partner **trong lab** nếu có kịch bản và quyền;
- với GraphQL, ghi operation/field, không chỉ `POST /graphql`;
- với header/media type version, đảm bảo request được gắn header chọn version và lưu nó trong inventory đã vệ sinh.

Không giả định “ZAP có API import” nghĩa công cụ tự biết mọi bản triển khai hoặc tự đăng nhập và tạo dữ liệu hợp lệ.

### 12.2. Cần kiểm tra trong History

| Trường | Lý do |
| --- | --- |
| Timestamp, run ID, target build | Biết version artifact đã kiểm thử |
| Host/origin + gateway | Phân biệt host cũ với host mới |
| Method + normalized path | Cùng path có nhiều hành động |
| Version selector | Header, query, path, media type, GraphQL operation |
| Identity/role/tenant test | Biết authentication/authorization scope |
| Status + redirect chain | 200 login khác 200 JSON, 404 có nhiều nguyên nhân |
| Content-Type/schema marker | Phân biệt handler hoạt động với fallback |
| Business fixture/assertion | Xác định request đã vào nhánh thực |
| ZAP mode | Passive, spider, active test hay quan sát qua proxy |
| Evidence reference | Liên kết History/trace có quyền; không chép secret |

**Có URL trong Sites tree chỉ là tín hiệu URL đã quan sát.** Nó không chứng minh route v1 còn cung cấp dữ liệu hoặc đã được active scan. Nếu ZAP thấy 404, cần positive control và owner policy trước khi tuyên bố route đã retired.

### 12.3. ZAP baseline/passive không thay các test BOLA

Passive scan có thể kiểm tra vấn đề suy ra từ response, header và nội dung đã quan sát. **BOLA** phụ thuộc việc Alice/Bob gọi **cùng tài nguyên** và chính sách owner/tenant; không thể suy chắc chỉ từ việc quét anonymous hoặc spider.

Active scan có thể tạo request, thay đổi state và tăng tải; chỉ chạy trên môi trường được phép, đúng request baseline, giới hạn rate/concurrency và có cleanup. Không mở rộng sang host legacy ngoài scope chỉ vì bạn thấy một link hoặc redirect.

### 12.4. Response khi API cũ bị sunset

Một response retirement có thể cung cấp thông tin migration tối thiểu phù hợp:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
Cache-Control: no-store

{"error":"API_VERSION_RETIRED","migration":"Use supported API version"}
```

Đây chỉ là **ví dụ chính sách**; không phải chuẩn bắt buộc mọi endpoint phải dùng 410 hoặc trường `migration`. Không tiết lộ host nội bộ, token hoặc thông tin backend trong thông báo retired. Nếu response cần cache, chính sách cache phải được xem riêng để tránh giữ thông báo cũ sau thay đổi.

## 13. Kết hợp Semgrep và CodeQL để tìm chênh lệch trong source

### 13.1. Những câu hỏi SAST nên hỗ trợ

Khi API v1/v2 cùng tồn tại, reviewer cần tìm:

1. **Mapping route:** `@RequestMapping`, `@GetMapping`, router Express/NestJS hoặc cấu hình gateway (nếu thuộc phạm vi truy cập).
2. **Handlers khác nhau:** v1 gọi service cũ còn v2 gọi service đã sửa?
3. **Tầng authentication:** cả hai đi qua cùng filter chain/middleware không?
4. **Tầng authorization:** cả hai đều kiểm tra owner/tenant/role, không chỉ user có login?
5. **Input schema:** DTO của v1 có cho client gửi các trường nhạy cảm mà v2 cấm?
6. **Output serializer:** v1 có trả entity trực tiếp thay vì DTO giới hạn?
7. **Data flow:** input từ request có tới SQL/HTML/command/file sink theo đường xử lý lỗi thời?
8. **Dependency:** v1 chạy artifact/framework đã hết cập nhật hoặc library có lỗi công bố theo policy?

Một cách tiếp cận là xây **danh sách route từ code**, so với OpenAPI và inventory runtime, rồi dùng Semgrep/CodeQL để ưu tiên những handler có dữ liệu không tin cậy đi tới sink hoặc bỏ qua kiểm tra quyền.

### 13.2. Semgrep: tìm pattern và rà thủ công ngữ cảnh

Semgrep phù hợp để tìm lời gọi API/mẫu cấu hình đáng ngờ hoặc viết quy tắc nội bộ cho mapping version cũ, nhưng **không phải công cụ tự biết endpoint nào đã retired**. Khái niệm “retired” nằm trong chính sách vận hành và hợp đồng API chứ không được suy đáng tin từ chuỗi `v1`.

Ví dụ lệnh minh họa cho repository đã có bộ rule nội bộ:

```bash
# Chạy trong dự án được phép, với rule đã được kiểm thử.
semgrep scan --config .semgrep/security.yml \
  --json --output reports/semgrep.json .
```

Khi triage finding, lưu rule ID, code location, commit, scanner/rule version và **đúng controller/handler bị tác động**. Một rule báo raw entity return ở v1 có thể là tín hiệu excessive data exposure nhưng cần xác minh serializer, field thực xuất hiện và quyền client; **không tự coi mọi entity return là lỗ hổng**.

### 13.3. CodeQL và phân tích xuyên nhiều hàm

CodeQL có thể hỗ trợ đường dữ liệu và lời gọi qua controller, service, repository với query/phạm vi/ngôn ngữ phù hợp. Ví dụ, một path có thể chỉ ra:

```text
HTTP input @RequestParam("sort")
  -> LegacyOrdersController.list(sort)
  -> LegacySearchService.buildSql(sort)
  -> dynamic SQL text argument
  -> JdbcTemplate.query(...)
```

Trong khi v2 dùng DTO và allowlist `sortBy` rồi bind giá trị. Điều này giúp ưu tiên kiểm tra **đường v1**, nhưng vẫn phải xác minh context, library model, driver/wrapper, route reachability và input validation thực. Một path tĩnh không tự chứng minh exploitability runtime.

Không mặc định CodeQL sẽ nhận ra mọi Spring filter hoặc gateway policy. Nếu model/framework không được hỗ trợ, ghi **giới hạn phân tích**, không đánh dấu “route đã an toàn”.

### 13.4. Chênh lệch phiên bản không tự đồng nghĩa lỗi

Nếu v1 trả tên trường `customerName` còn v2 trả `displayName`, đây có thể là thay đổi schema có chủ đích. Nếu v1 chỉ cho read-only còn v2 hỗ trợ update, đó cũng có thể là chiến lược sản phẩm. Cần đặt câu hỏi **bất biến bảo mật nào bị vi phạm theo policy?** thay vì flag tất cả khác biệt.

Với một alert không trùng runtime, phân biệt:

- **Code-level finding:** mã nguy hiểm được xác minh tại commit;
- **Runtime exposure:** handler có thể truy cập trong môi trường nào;
- **Business risk:** ai có thể thao tác và hậu quả;
- **Confidence:** kết luận đã có bao nhiêu bằng chứng;
- **Coverage:** phần nào chưa được kiểm tra.

Những trục này phải được ghi riêng, nhất là khi endpoint đang trên đường retirement.

## 14. Triage cảnh báo: false positive, false negative hay thiếu bằng chứng?

### 14.1. Các kết luận thường bị đánh đồng

| Tình huống | Phân loại phù hợp | Điều phải lưu |
| --- | --- | --- |
| Tool thấy `/api/v1` và báo “old API” nhưng owner còn hỗ trợ v1 đúng chính sách | **Finding cần review hoặc false positive** với giả thuyết “retired endpoint”; chưa kết luận an toàn security | Contract lifecycle, ngày, owner, kết quả kiểm tra authZ |
| OpenAPI bỏ v1, runtime với test user vẫn trả dữ liệu ở v1 dù owner xác nhận đã retired | **Unexpected reachable legacy endpoint** | Host, method, session, fixture, trace và chính sách retirement |
| V1 trả 404 cho guest, nhưng không thử tài khoản đúng quyền | **NOT_TESTED / insufficient evidence** về retirement | Thiếu authenticated positive/canary |
| Scanner chỉ thấy login 200 ở v1 | **AUTH_FAILURE / coverage incomplete** | Redirect chain, Content-Type, identity |
| ZAP 0 alerts trên v1 sau khi chỉ spider public UI v2 | **Coverage gap**, không phải v1 an toàn | Các version/route chưa được chạm tới |
| Semgrep báo BOLA vì controller không có kiểm tra role, nhưng service áp policy đúng | **Có thể false positive** cho đường báo đó sau khi xác minh | Filter/service/repository policy và test A/B |
| API v1 thực sự trả dữ liệu đơn A cho Bob trái policy | **Confirmed BOLA** trong scope đã kiểm tra | Hai identity test, tài nguyên tồn tại, response đã che dữ liệu |
| CodeQL báo đường SQL nguy hiểm ở v1, nhưng route bị chặn ở staging hiện tại | **Code-level risk; runtime not confirmed** | Commit, sink, config gateway, phạm vi triển khai |
| Scan bị 429 hoặc gateway 5xx suốt | **Analysis incomplete / environment issue** | Baseline, logs, rate, health, thời điểm |
| 410 ở v1 GET, chưa kiểm tra v1 POST hoặc header version | **Retirement partially verified** | Các method/version selector còn thiếu |

**False positive** đòi hỏi **bằng chứng bác bỏ giả thuyết cụ thể**. “Đội phát triển nói đã gỡ” chưa đủ khi runtime vẫn phản hồi; nhưng một route vẫn chủ đích supported cũng **không tự là lỗ hổng** chỉ vì tên chứa v1.

### 14.2. False negative của việc quét API cũ

Một scanner có thể không báo lỗ hổng dù tồn tại vì:

- chỉ có OpenAPI v2, không import/version-select v1;
- không biết host/subdomain legacy;
- gateway yêu cầu header chọn version, scanner dùng mặc định v2;
- authentication/CSRF/session không được thiết lập nên response 401/403/302;
- dùng `ORDER-UNKNOWN`, mọi request dừng trước nhánh authorization hoặc SQL;
- client/API test không thực sự qua ZAP proxy;
- rate limiter/WAF trả cùng một block page;
- GraphQL v1 field không được gọi, chỉ nhìn `POST /graphql`;
- backend v1 tồn tại trong một deployment được phép nhưng không được đưa vào scope;
- Semgrep/CodeQL thiếu module hoặc framework/extractor không phân tích được.

Khi không có bằng chứng về một lỗ hổng cụ thể, gọi chính xác là **coverage incomplete hoặc false-negative risk**, không tự bịa ra vulnerability rồi gọi nó là “đã bị bỏ sót”.

### 14.3. Độ tin cậy khác mức nghiêm trọng

Có thể có **confidence cao rằng v1 vẫn reachable** trên staging, nhưng chưa biết nó có lỗ hổng bảo mật hay không. Tương tự, **một code path thiếu tenant guard** có thể rất đáng quan tâm, nhưng chưa biết có reachable qua gateway production hay không. Severity/risk cần xét **tài sản, quyền, impact, khả năng truy cập thực và chính sách ứng dụng**; confidence mô tả độ chắc chắn của **từng kết luận cụ thể**.

Ví dụ ghi:

```text
Observation: GET /api/v1/orders/ORDER-A returned 200 JSON to Alice
Contract: v1 is scheduled for retirement, not yet past the cutoff
Conclusion: legacy route is serving within the approved test scope
Confidence: high for reachability in staging
Security finding: not yet established
Next step: compare authorization and output data with v2
```

Không dùng severity “Critical” chỉ vì endpoint cũ có thể truy cập, cũng không bỏ qua một BOLA đã xác nhận chỉ vì version được lên lịch retired vào tháng sau.

### 14.4. Khi chứng cứ “không có traffic” gây hiểu nhầm

Không thấy request đến v1 trong 7 ngày có thể là thông tin hữu ích nhưng không chứng minh endpoint không còn được sử dụng: có thể có client chạy định kỳ 30 ngày, traffic ở host khác, thiếu log hoặc request được cache. Trước khi gỡ route:

1. thống nhất thời gian quan sát theo lịch sử usage;
2. xác định hệ thống log/gateway quan sát được các version selector nào;
3. phối hợp owner và khách hàng/đối tác cần được thông báo;
4. lập kế hoạch rollback/khôi phục tương thích nếu có vấn đề;
5. kiểm tra nguy cơ giữ route ngoài chính sách trong thời gian hỗ trợ;
6. xác minh lại **trạng thái runtime sau đợt gỡ**.

Đây là quản trị vòng đời API, có liên hệ bảo mật nhưng không hoàn toàn tương đương kiểm thử lỗ hổng.

## 15. Tích hợp kiểm thử version và retirement vào CI/CD

Mục tiêu của pipeline là bảo đảm **không vô tình phát hành route đã retired, không giảm các bất biến bảo mật của version đang phục vụ và không báo PASS khi scanner không tới được endpoint**.

### 15.1. Các lớp kiểm tra trong quy trình

```mermaid
flowchart TD
    A[PR / commit] --> B[SAST Semgrep / CodeQL]
    A --> C[Route/contract inventory diff]
    B --> D[Review handlers, authZ, dangerous sinks]
    C --> E[Owner review API lifecycle change]
    E --> F[Build/deploy isolated staging]
    F --> G[Seed identities + synthetic fixtures]
    G --> H[Auth canary / health / expected versions]
    H --> I{Preflight đạt?}
    I -->|Không| X[NO-GO / COVERAGE INCOMPLETE]
    I -->|Có| J[Contract tests v1/v2 and retirement]
    J --> K[ZAP scoped discovery / approved checks]
    K --> L[Postflight health + state integrity]
    L --> M[Coverage by version/method/role]
    D --> N[Triage evidence + quality gates]
    M --> N
    N --> O[Report and approved release decision]
```

**Một bước kiểm tra contract ở PR không thay được runtime smoke test sau deploy.** Cấu hình gateway, service routing, artifact cũ và client khác có thể khiến thực tế khác với mã của branch chính.

### 15.2. Phát hiện route mới/cũ bằng hợp đồng

Giả sử dự án quản lý OpenAPI v1 và v2 trong cùng repository. CI có thể so sánh hai snapshot/commit để tạo danh sách:

```text
Added:
  POST /api/v2/orders/{id}/refund

Changed:
  PATCH /api/v2/profile -> validation/schema updated

Deprecated:
  GET /api/v1/orders/{id}

Scheduled for retirement:
  POST /api/v1/orders/{id}/cancel

Removed from contract:
  GET /api/v1/reports/export
```

Đây là **ví dụ report diff**, không phải output của một công cụ cụ thể. Khi route bị xóa khỏi hợp đồng, CI nên tạo **test runtime xác minh retirement** thay vì tự cho là backend đã gỡ. Khi route mới được thêm, xác định owner, scope, authentication/authorization và test role/tenant trước khi coi release được bao phủ.

### 15.3. Pseudocode pipeline

Những script dưới đây là tên công việc **mang tính kiến trúc**, không phải file đã tồn tại; dự án phải xây dựng và kiểm chứng theo CI, ZAP và bộ test thực:

```yaml
# Pseudocode: điều chỉnh cho runner của dự án.
steps:
  - name: Build service and run SAST
    run: ./ci/build-and-sast.sh
  - name: Compare route and OpenAPI inventory with approved lifecycle policy
    run: ./ci/diff-api-versions.sh
  - name: Deploy isolated authorized staging
    run: ./ci/deploy-api-lab.sh
  - name: Seed identities, tenants and safe resource fixtures
    run: ./ci/seed-api-fixtures.sh
  - name: Verify target version, health, session and ownership controls
    run: ./ci/api-preflight.sh
  - name: Check supported-version and retired-route contracts
    run: ./ci/test-api-version-contracts.sh
  - name: Run safe cross-version authz and schema regression tests
    run: ./ci/test-api-version-security.sh
  - name: Capture authorized traffic through ZAP
    run: ./ci/capture-api-version-traffic.sh
  - name: Run only approved DAST checks
    run: ./ci/run-scoped-zap.sh
  - name: Verify postflight health, coverage and fixture integrity
    run: ./ci/api-postflight.sh
  - name: Publish sanitized findings and coverage
    run: ./ci/publish-safe-api-report.sh
  - name: Cleanup test sessions and fixtures even on failure
    run: ./ci/cleanup-api-lab.sh
```

Với GitHub Actions hoặc nền tảng khác, cleanup phải có cơ chế **always-run/finally** tương ứng. Không để một pull request không tin cậy sửa target base URL rồi khiến job DAST gửi request đến host ngoài danh sách duyệt; network egress, credentials và quyền runner phải được giới hạn.

### 15.4. Quality gate theo bằng chứng

| Trạng thái | Ví dụ | Quyết định hợp lý |
| --- | --- | --- |
| **PRECHECK_FAILED** | Staging sai artifact, không có user/fixture | Không chạy active DAST; sửa setup |
| **LIFECYCLE_POLICY_MISSING** | Route v1 xuất hiện nhưng không rõ owner/status | Yêu cầu owner review |
| **UNEXPECTED_LEGACY_ROUTE** | Version đã retired vẫn xử lý business request đúng scope | Chặn/điều tra theo policy, không tự coi mọi trường hợp là exploit |
| **AUTHZ_REGRESSION** | Bob đọc được ORDER-A qua v1, v2 chặn | Security finding, ưu tiên theo impact/risk |
| **SCHEMA_DATA_EXPOSURE** | V1 trả trường nội bộ trái policy | Triage security/privacy và sửa |
| **COVERAGE_INCOMPLETE** | Scanner chỉ thấy login hoặc chưa gọi header-v1 | Không công bố DAST “PASS” cho version chưa kiểm thử |
| **SCAN_INTERRUPTED** | 429, hết session, app unhealthy | Dừng, ghi phần chưa kiểm tra và chạy lại |
| **COMPLETED_NO_MATCHING_FINDINGS** | Test hợp lệ, không có alert khớp scope | Chỉ kết luận trong phạm vi/ruleset được dùng |
| **ACCEPTED_LEGACY_RISK** | Ngoại lệ đã duyệt với owner và thời hạn | Ghi rủi ro, biện pháp bù và ngày tái xem xét |

Không dùng cùng một gate “mọi v1 đều fail”, vì có thể v1 đang ở trạng thái **supported legacy**. Ngược lại, không suppress một finding BOLA đã xác nhận bằng câu “sắp retirement”: trong thời gian còn phục vụ, route vẫn phải tuân theo chính sách bảo mật.

### 15.5. Theo dõi việc migration và gỡ endpoint

Một dashboard quản lý an toàn API version có thể theo dõi:

- các route/version theo **owner**, trạng thái vòng đời, mốc sunset và môi trường;
- số phiên bản đang phục vụ dữ liệu, các đường legacy chưa rõ sở hữu;
- các version được gọi trong log theo client category (không lưu dữ liệu cá nhân không cần thiết);
- tỷ lệ route/method/role có baseline và security assertion hợp lệ;
- số endpoint có **retirement contract test** và kết quả sau deploy;
- chênh lệch authZ/response/schema giữa version còn hỗ trợ;
- những findings còn mở, confidence, risk acceptance có hạn và thời gian sửa;
- các khoảng trống do scan không vào được route, credential hoặc fixture.

Đừng tối ưu chỉ số bằng cách **xóa route khỏi inventory** mà không chứng minh runtime đã ngừng phục vụ. Khi dashboard ghi “0 exposed retired endpoints”, phải lưu **phạm vi, cách đo và thời điểm xác minh**.

## 16. Mẫu hồ sơ chứng cứ cho một endpoint legacy

Một bản ghi có giá trị cần cho người khác biết **điều gì đã được kiểm tra, theo contract nào và trong môi trường nào**.

```markdown
## API Version Finding — <ID>

**Route/version:** <host + method + normalized path + version selector>
**Owner / lifecycle:** <active | supported legacy | deprecated | sunset | retired>
**Policy source and effective date:** <internal approved reference>
**Commit/build / environment:** <identifier>
**Scanner/method:** <Semgrep/CodeQL/ZAP/API test, versions>

### Scope and prerequisites
- Approved target hosts and methods:
- Test user/role/tenant and credential type (no secret values):
- Business fixture/state:
- Auth canary and positive control:
- Gateway/router version selection:

### Observations
- Request method, route, version selector:
- HTTP status / redirect chain / Content-Type:
- Response schema/field names (sensitive values redacted):
- Backend trace or handler evidence, if authorized:
- Comparison to supported version:
- Authorization positive/negative test:
- Side effects / data integrity checks:

### Conclusions
- Confirmed observations:
- Contract/lifecycle mismatch:
- Security hypothesis confirmed or unresolved:
- Confidence and why:
- Severity / risk priority (separately assessed):
- Untested versions, methods, roles and hosts:

### Remediation and retest
- Owner / agreed action / target version policy:
- Commit/config/route change:
- New regression tests / ZAP or API test evidence:
- Post-deployment validation across approved ingress:
- Migration communications / exception expiry if applicable:
- Safe artifact links / access controls / retention:
```

**Không chứa session cookie, JWT, API key hoặc response cá nhân** trong report. Raw HAR/ZAP session nếu cần thiết phải lưu vùng có ACL/TTL và được loại dữ liệu nhạy cảm trước khi chia sẻ. Một link gắn commit và test ID thường tốt hơn chụp toàn bộ response vào ticket.

### 16.1. Hai mẫu kết luận có độ chính xác khác nhau

**Kết luận đủ căn cứ về đường vẫn hoạt động:**

> “Trên staging build X, `GET /api/v1/orders/ORDER-A` trả 200 JSON cho Alice sau khi canary xác nhận session đúng. Theo policy hiện tại v1 còn trong giai đoạn deprecated, vì vậy đây là **route legacy còn phục vụ theo hợp đồng**, chưa tự xác lập lỗ hổng. Bước tiếp theo: kiểm tra quyền Bob/tenant B và dữ liệu so với v2.”

**Kết luận cần điều tra về route lẽ ra đã retired:**

> “Policy quy định `POST /api/v1/orders/{id}/cancel` đã retired trước build Y. Trên staging Y, request có phiên lab hợp lệ vẫn gọi vào handler thay đổi state; fixture đơn giả đổi từ CREATED sang CANCELLED. Xác minh được **vi phạm retirement policy** trong scope đã thử; cần review authorization/tác động riêng, chặn route và chạy kiểm thử hồi quy.”

Hai câu đều mô tả **phạm vi cụ thể**. Chưa có căn cứ để tuyên bố route production cũng có hành vi đó nếu môi trường và gateway khác.

## 17. Bài tập thực hành có đáp án

### Bài 1 — V1 vẫn trả 200 dù đã được gắn deprecated

Tài liệu OpenAPI đánh dấu `GET /api/v1/orders/{id}` là deprecated, owner đã thông báo v1 sẽ hỗ trợ thêm ba tháng. Trong staging, Alice gọi v1 được 200 JSON.

**Câu hỏi:** đây có phải ngay lập tức là lỗ hổng bảo mật?

**Đáp án:** chưa. Deprecated không đồng nghĩa đã phải tắt; kết quả có thể đúng hợp đồng. Cần kiểm tra **authentication/authorization, trường dữ liệu, validation và migration policy**. Chỉ khi phát hiện điểm yếu hoặc vi phạm một yêu cầu cụ thể mới ghi security finding phù hợp.

### Bài 2 — 404 cho guest, 200 cho Alice

V1 được cho là retired. Guest gọi `/api/v1/orders/ORDER-A` nhận 404, nhưng Alice có session test hợp lệ lại nhận 200 JSON dữ liệu đơn giả.

**Câu hỏi:** test guest có chứng minh đã retired không?

**Đáp án:** không. 404 guest có thể che giấu route hoặc dữ liệu theo policy. Positive control cho Alice cho thấy route vẫn phục vụ trong điều kiện đã thử; so với quyết định retirement của owner. Nếu endpoint lẽ ra phải tắt cho mọi user, đây là **retirement policy mismatch**, cần điều tra và sửa.

### Bài 3 — V1 đọc được đơn của user khác

Alice đọc `ORDER-A` ở cả v1 và v2. Bob đọc cùng ID ở v2 bị từ chối; ở v1 Bob nhận dữ liệu A.

**Câu hỏi:** kết luận và bằng chứng nào cần lưu?

**Đáp án:** với fixture tồn tại, hai session độc lập và policy không cho Bob đọc đơn A, có cơ sở cho **BOLA/IDOR trong đường v1**. Lưu host/method/route, version, build, expected policy, canary A/B, response schema đã che dữ liệu và state trước/sau. Severity phụ thuộc tài sản/phạm vi, không chỉ vì v1 “cũ”.

### Bài 4 — ZAP báo 0 alerts sau khi import OpenAPI v2

ZAP chỉ import contract v2 và spider bằng guest, không có test header-version v1. CodeQL chỉ ra SQL text concatenation ở một handler legacy.

**Câu hỏi:** dùng ZAP 0 alerts để đóng CodeQL false positive được không?

**Đáp án:** không. Đây là **DAST coverage gap**. Cần rà code/source→sink, driver/wrapper, gateway status của v1 và xây request baseline đúng session/fixture; nếu v1 không thuộc scope được phép, ghi rõ giới hạn và chuyển yêu cầu xác minh cho owner.

### Bài 5 — 410 nhưng một phương thức khác vẫn hoạt động

Theo policy, tất cả method ở `/api/v1/orders/{id}` phải retired. Test `GET` nhận 410. Tuy nhiên test hợp lệ trong lab cho thấy `POST` cập nhật trạng thái đơn giả.

**Câu hỏi:** có thể đóng việc gỡ v1 là hoàn tất?

**Đáp án:** không. Retirement mới được chứng minh cho GET trong scope; POST vẫn có tác dụng phụ trái policy. Cần kiểm tra routing/method matcher và hủy khả năng xử lý ở POST, kiểm tra state, thêm regression test từng method nằm trong hợp đồng và xác minh tại ingress.

### Bài 6 — Bỏ qua một bản cũ chạy trên hostname khác

OpenAPI hiện tại chỉ mô tả `api.staging.example.test`. Chủ sở hữu cho biết một host legacy **thuộc phạm vi đã duyệt** đang trỏ tới phiên bản cũ, nhưng scanner chưa có test nào cho host đó.

**Câu hỏi:** có thể kết luận toàn bộ API đã được kiểm thử không?

**Đáp án:** không. Phải bổ sung host vào inventory/scope kiểm thử được phê duyệt (nếu có), xác minh auth, route, version và fixture trong môi trường đó. Không tự mở rộng sang các host khác không được owner nêu, và không coi host legacy là lỗ hổng chỉ vì tồn tại.

### Bài 7 — GraphQL field deprecated

GraphQL schema đánh dấu mutation `updateOrderLegacy` deprecated; trên cùng endpoint `POST /graphql`, một test chỉ gọi mutation mới.

**Câu hỏi:** route coverage 100% có đồng nghĩa kiểm tra field cũ rồi không?

**Đáp án:** không. GraphQL operation/field là một chiều coverage riêng; cùng URL vẫn có resolver và kiểm tra quyền khác nhau. Cần có test operation cũ **nếu vẫn trong scope/supported**, hoặc test retirement/migration theo chính sách, với fixture và state an toàn.

### Bài 8 — API bị gỡ khỏi code nhưng vẫn hoạt động

Developer xóa `OrdersV1Controller` khỏi nhánh main, test unit không còn thất bại; tuy nhiên staging vẫn trả dữ liệu ở `/api/v1/orders/ORDER-A`.

**Câu hỏi:** điều này có chứng minh mã main vẫn chứa controller cũ không?

**Đáp án:** không. Có thể staging dùng artifact cũ, gateway route tới service khác, route compatibility ở thành phần chưa xét hoặc cache/fallback. Phải xác minh **deployed artifact, routing, response schema và backend trace**. Ghi “unexpected reachable legacy behavior” trong scope, không gán nguyên nhân root cause trước khi có bằng chứng.

### Bài 9 — Tự lập test matrix

Chọn một API lab có ít nhất hai version hoặc một operation deprecated, rồi điền:

```text
API owner, approved environment, build/commit:
Version selector (path/host/header/media type/operation):
Lifecycle status and policy effective date:
Method + normalized route:
Role/tenant and test credential mechanism:
Valid resource fixture + business state:
Positive control (current/supported route):
Guest negative and other-owner negative:
Retired route behavior expected:
Observed status/redirect/content type:
Evidence handler reached or not reached:
Response/schema differences and security invariants:
ZAP/SAST result and coverage gaps:
Conclusion, confidence, severity, owner, retest:
```

Mục tiêu là **lập luận bằng bằng chứng về version và behavior** thay vì biến tên v1/v2 hoặc status 404 thành câu trả lời sẵn.

## 18. Checklist khi kiểm thử API theo version và endpoint đã nghỉ

### Vòng đời và inventory

- [ ] Có owner và nguồn policy cho **active, supported legacy, deprecated, sunset, retired**?
- [ ] Có ngày hiệu lực và phạm vi môi trường/host/method cho quyết định retirement?
- [ ] Đã phân biệt route gỡ khỏi tài liệu/UI với route gỡ khỏi runtime?
- [ ] Đã kiểm kê version theo path, host, header, media type, query và operation GraphQL nếu có?
- [ ] Có đối chiếu OpenAPI, source, gateway, logs và ZAP History trong phạm vi được phép?
- [ ] Từng route có **method, normalized path, version selector, host, environment và owner**?
- [ ] Có ghi những route/host chưa thể quan sát, không tự coi là đã retired?

### Preflight và an toàn test

- [ ] Target/hostname/artifact đúng staging/lab đã được cấp quyền?
- [ ] Tài khoản A/B/tenant và dữ liệu giả có thật, trạng thái nghiệp vụ phù hợp?
- [ ] Session/authentication canary xác nhận đúng user/role/tenant?
- [ ] Không nhầm HTML login 200, 401/403 hoặc 404 thiếu fixture với retirement?
- [ ] Mọi thao tác tạo/sửa/xóa có giới hạn, dữ liệu có thể reset và cleanup?
- [ ] Không tự gửi request tới host legacy ngoài scope hoặc dò IP/đường ẩn không được phép?

### Bất biến bảo mật và độ bao phủ

- [ ] Version còn supported có test owner/tenant BOLA/IDOR cả positive lẫn negative?
- [ ] Có so output field/schema, kiểm tra secret/excessive data exposure?
- [ ] Có xem mass assignment và những trường chỉ server được sửa?
- [ ] Có kiểm tra input validation, query parameterization và output encoding theo sink?
- [ ] Có so auth/CSRF/CORS/rate policy theo đúng loại client?
- [ ] Với retired endpoint, có bằng chứng không còn **thực thi handler/tạo side effect**?
- [ ] Có kiểm tra từng method/operation/version selector trong scope, không chỉ GET?
- [ ] Có xác minh request qua gateway thật khi test ở controller không bao phủ ingress?
- [ ] Có phân biệt route observed, authenticated reachable, security tested và confirmed finding?
- [ ] Có ghi các khoảng trống của GraphQL, gRPC, async job hoặc client đặc thù nếu nằm trong hệ thống?

### Kết luận và CI/CD

- [ ] Alert Semgrep/CodeQL được đọc cùng source→sink và runtime deployment, không chỉ severity?
- [ ] Không dùng “ZAP 0 alerts” của một scan chỉ thấy v2/login làm bằng chứng v1 an toàn?
- [ ] False positive có lý do và bằng chứng bác bỏ **giả thuyết cụ thể**?
- [ ] Confidence, severity, impact, coverage và lifecycle status được ghi **riêng**?
- [ ] CI có test retirement contract và security regression cho version đang hỗ trợ?
- [ ] Có fail/needs-review khi route retired vẫn reachable, missing policy hoặc test thiếu coverage?
- [ ] Có giữ kiểm soát secret, ACL, TTL cho HAR/ZAP report/log và session lab?
- [ ] Có owner, phương án migration/rollback, kế hoạch retest sau deploy?
- [ ] Báo cáo chỉ kết luận trong **scope được cấp quyền, đúng commit/build và thời điểm kiểm tra**?

## 19. Kết luận

**Kiểm thử API theo phiên bản và endpoint đã ngừng sử dụng** không chỉ là thử xem `/v1` trả 404 và `/v2` trả 200. Nó đòi hỏi hiểu **vòng đời được chủ sở hữu phê duyệt**, cơ chế version selector, các tầng gateway/router/backend và những bất biến bảo mật áp dụng cho mỗi route còn phục vụ. Một endpoint deprecated có thể được hỗ trợ hợp lệ; một endpoint retired có thể vẫn hoạt động do sai cấu hình hoặc artifact cũ. Cả hai phải được đánh giá bằng **request đúng phiên, đúng tài nguyên, đúng vai trò và bằng chứng runtime**, không chỉ từ nhãn version.

Quy trình bền vững là **inventory nhiều nguồn → xác minh owner và lifecycle → preflight với fixture/auth canary → positive/negative tests theo version → kiểm tra bảo vệ và side effects → ZAP runtime evidence → đối chiếu Semgrep/CodeQL → triage theo phạm vi → CI/CD regression và retirement tests**. Khi tách bạch **reachability, security finding, confidence và coverage**, nhóm DevSecOps có thể loại bỏ phiên bản cũ đúng kế hoạch, không bỏ quên đường legacy nguy hiểm, đồng thời tránh kết luận sai từ “0 alerts” hoặc từ một response 404 thiếu ngữ cảnh.
