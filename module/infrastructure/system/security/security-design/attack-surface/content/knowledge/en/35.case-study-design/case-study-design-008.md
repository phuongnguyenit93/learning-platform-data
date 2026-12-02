# Lập attack path

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thiết kế case study**. Bài học hướng dẫn cách xây dựng một attack path có thể kiểm chứng để mô tả cách một tác nhân có thể đi từ điểm vào ban đầu đến tài sản hoặc mục tiêu có giá trị. Attack path giúp kết nối tài sản, điểm phơi bày, danh tính, quyền, luồng dữ liệu, trust boundary và điểm yếu thành một kịch bản thống nhất, từ đó xác định kiểm soát cần gia cố và bằng chứng cần thu thập.

## 1. Attack path là gì?

**Attack path** là chuỗi các bước và điều kiện mà một tác nhân có thể sử dụng để tiếp cận mục tiêu. Mỗi bước thường gồm một tài sản hoặc trạng thái, một hành động, một quyền hoặc điều kiện tiên quyết và kết quả cho phép chuyển sang bước tiếp theo.

Một attack path có thể bắt đầu từ:

- Endpoint công khai nhận dữ liệu do người dùng kiểm soát.
- Tài khoản người dùng, tài khoản quản trị hoặc credential bị lộ.
- Workload, container, máy chủ hoặc dependency có lỗ hổng.
- Tích hợp bên thứ ba, webhook, API đối tác hoặc luồng dữ liệu cloud.
- Pipeline build/deploy, registry, repository hoặc control plane.
- Thiết bị, mạng nội bộ hoặc tài sản có cấu hình yếu.

Mục tiêu cuối có thể là dữ liệu nhạy cảm, tài khoản đặc quyền, hệ thống thanh toán, database, cloud control plane, khả năng làm gián đoạn dịch vụ hoặc một thay đổi trái phép trong quy trình nghiệp vụ.

Attack path không chỉ là danh sách lỗ hổng. Một lỗ hổng riêng lẻ có thể không dẫn đến tác động lớn nếu không có quyền, đường mạng hoặc dữ liệu phù hợp. Ngược lại, nhiều điểm yếu nhỏ có thể kết hợp thành một chuỗi có hậu quả nghiêm trọng.

## 2. Phân biệt attack path, attack tree và attack surface

- **Attack surface:** tập hợp các điểm vào, dịch vụ, tài sản, giao diện và luồng có thể bị tác động từ các miền bên ngoài hoặc ít tin cậy.
- **Attack path:** một chuỗi cụ thể đi qua các điểm và điều kiện để đạt mục tiêu.
- **Attack tree:** cách phân rã một mục tiêu thành các nhánh phương án hoặc điều kiện thay thế.
- **Threat scenario:** mô tả tác nhân, động cơ, bối cảnh và kết quả có thể xảy ra.

Ví dụ, mục tiêu là đọc dữ liệu khách hàng. Attack tree có thể có các nhánh: khai thác API, chiếm credential quản trị hoặc truy cập backup công khai. Mỗi nhánh có thể được mô tả thành một hoặc nhiều attack path với bằng chứng và điều kiện riêng.

## 3. Xác định phạm vi và mục tiêu case study

Trước khi lập path, xác định phạm vi đánh giá để tránh suy diễn vượt quá dữ liệu. Ghi rõ:

- Hệ thống, môi trường, tenant, region và phiên bản được đánh giá.
- Tài sản hoặc mục tiêu cần bảo vệ.
- Loại tác nhân và năng lực giả định: anonymous user, authenticated user, partner, insider hoặc compromised workload.
- Điểm bắt đầu được phép xem xét và các ranh giới nằm trong phạm vi.
- Thời điểm, nguồn dữ liệu và giới hạn quan sát.
- Các hoạt động kiểm thử đã được cho phép, nếu case study có kiểm chứng thực nghiệm.

Không trộn dữ liệu production, staging và sơ đồ thiết kế mà không đánh dấu nguồn. Một kết nối xuất hiện trong kiến trúc dự kiến chưa chắc tồn tại trong runtime; một route quan sát được trong staging chưa chắc được mở ở production.

## 4. Chọn mục tiêu và tài sản cuối

Mục tiêu cần cụ thể và có thể đánh giá. Ví dụ:

- Đọc hồ sơ khách hàng ngoài tenant của tác nhân.
- Thực hiện thao tác quản trị mà principal không được cấp.
- Truy cập secret hoặc credential của workload khác.
- Thay đổi trạng thái thanh toán hoặc phê duyệt giao dịch.
- Truy cập database hoặc object storage từ một vùng không được phép.
- Làm gián đoạn dịch vụ quan trọng hoặc cản trở khả năng giám sát.

Với mỗi mục tiêu, xác định tài sản cuối, chủ sở hữu, loại dữ liệu, yêu cầu bảo mật bị ảnh hưởng và tác động nếu đạt được. Không dùng mục tiêu mơ hồ như “xâm nhập hệ thống” nếu có thể chỉ rõ dữ liệu hoặc hành động cụ thể.

## 5. Xác định điểm bắt đầu và năng lực tác nhân

Điểm bắt đầu mô tả vị trí và quyền ban đầu của tác nhân. Năng lực cần được ghi rõ để người đọc hiểu path có khả thi hay không.

| Điểm bắt đầu | Năng lực giả định cần ghi |
|---|---|
| Anonymous Internet user | Có thể gửi request đến endpoint công khai; chưa có tài khoản hợp lệ |
| Authenticated user | Có credential hợp lệ với vai trò và tenant cụ thể |
| Partner integration | Có credential hoặc kết nối đã được cấp cho một phạm vi API |
| Compromised workload | Có quyền thực thi trong workload và quyền mạng/identity hiện tại của workload |
| Insider | Có tài khoản nội bộ và phạm vi quyền được xác định |
| Compromised build runner | Có khả năng tác động artifact hoặc credential mà runner được phép sử dụng |

Không mặc định tác nhân có quyền quản trị, truy cập mạng nội bộ hoặc khả năng đọc secret nếu chưa có bằng chứng hoặc giả định được nêu rõ. Nếu cần một điều kiện bổ sung, ghi nó thành prerequisite riêng.

## 6. Mô hình hóa node và edge

Một attack path có thể được mô tả bằng **node** và **edge**:

- **Node:** tài sản, principal, trạng thái, vùng mạng, dữ liệu hoặc quyền mà tác nhân đạt được.
- **Edge:** hành động hoặc điều kiện cho phép chuyển từ node này sang node tiếp theo.

Mỗi edge nên ghi:

1. Hành động hoặc điểm yếu được sử dụng.
2. Điều kiện tiên quyết và quyền cần có.
3. Giao thức, endpoint hoặc luồng dữ liệu liên quan.
4. Trust boundary bị vượt qua.
5. Kiểm soát đang ngăn hoặc phát hiện hành động.
6. Bằng chứng quan sát được và mức độ tin cậy.

Ví dụ sơ đồ:

```mermaid
flowchart LR
    A[Internet user] -->|Request to public API| B[Public API]
    B -->|Weak object authorization| C[Cross-tenant record access]
    C -->|Sensitive data query| D[Customer database]
    D -->|Response includes private fields| E[Data disclosure]
    style C stroke-width:3px
```

Sơ đồ là giả thuyết minh họa. Khi dùng trong case study thực tế, từng node và edge phải được gắn với tài sản, endpoint, policy, log hoặc bằng chứng cụ thể. Không tô đậm một edge như lỗ hổng đã xác nhận nếu nó mới chỉ là giả thuyết.

## 7. Xây dựng path theo từng bước

Một phương pháp thực hành:

1. Chọn mục tiêu và tài sản cuối.
2. Liệt kê các điểm bắt đầu có thể tiếp cận trong phạm vi.
3. Xác định tài sản và principal có thể tiếp cận từ điểm bắt đầu.
4. Theo dõi các luồng mạng, API, identity, data flow và quyền được cấp.
5. Tìm điều kiện cho phép chuyển sang node kế tiếp: lỗ hổng, cấu hình yếu, quyền quá rộng, trust sai hoặc thao tác nghiệp vụ không được kiểm tra.
6. Ghi lại kiểm soát hiện có và đánh giá liệu chúng có ngăn edge hay không.
7. Tiếp tục đến mục tiêu hoặc dừng khi không còn đường có cơ sở.
8. Tạo các path thay thế nếu có nhiều cách đạt cùng mục tiêu.
9. Kiểm tra lại tính liên tục của chuỗi: mỗi edge phải có đầu vào từ node trước và điều kiện rõ ràng.
10. Đánh giá độ tin cậy, khả năng khai thác, tác động và biện pháp ngắt chuỗi.

Không nối hai node chỉ vì chúng cùng tồn tại trong một mạng hoặc cùng thuộc một tài khoản cloud. Cần chứng minh route, quyền, trust relationship hoặc cơ chế dữ liệu thực sự cho phép bước chuyển.

## 8. Phân tích trust boundary và privilege transition

Attack path thường đi qua nhiều ranh giới: Internet sang edge, edge sang application, application sang data, workload sang cloud control plane hoặc tenant này sang tenant khác.

Ở mỗi ranh giới, xác định:

- Danh tính của bên gửi và cách bên nhận xác minh.
- Audience, scope, role và quyền tài nguyên được truyền.
- Dữ liệu nào được xem là không đáng tin cậy và được kiểm tra ở đâu.
- Có cơ chế delegation hoặc service-to-service trust nào không.
- Principal có thể đạt quyền cao hơn hoặc mở rộng phạm vi tenant không.
- Kiểm soát mạng và kiểm soát ứng dụng có độc lập hay phụ thuộc lẫn nhau.

Một service nội bộ không mặc nhiên đáng tin. Nếu service trung gian nhận request từ client rồi dùng credential quyền cao để truy cập database, cần kiểm tra nguy cơ confused deputy: service có thể thực hiện hành động thay mặt client mà không xác minh quyền của principal gốc.

Ghi nhận mọi privilege transition, ví dụ từ anonymous sang authenticated, user sang service account, workload sang cloud role hoặc operator sang control plane. Một edge làm tăng quyền thường có ý nghĩa lớn đối với mức độ nghiêm trọng của path.

## 9. Thu thập bằng chứng và phân biệt giả thuyết

Mỗi bước cần có nguồn bằng chứng. Có thể phân loại:

- **Observed:** quan sát trực tiếp từ cấu hình, log, trace, request/response hoặc kết quả kiểm thử được phép.
- **Confirmed:** đã xác minh trong môi trường và điều kiện cụ thể, có bằng chứng tái hiện.
- **Inferred:** suy ra từ kiến trúc, quyền hoặc hành vi có liên quan nhưng chưa kiểm chứng trực tiếp.
- **Assumed:** điều kiện giả định để xây dựng kịch bản; cần ghi rõ và không trình bày như sự thật.
- **Unknown:** chưa có đủ dữ liệu để kết luận.

Một bảng evidence có thể gồm:

| Path element | Evidence source | Status | Confidence | Gap cần xác minh |
|---|---|---|---|---|
| Public API route | Gateway configuration và access log | Observed | High | Xác nhận tất cả region |
| Object authorization | Policy/code review và test có kiểm soát | Confirmed hoặc Inferred | Theo bằng chứng | Kiểm tra role khác |
| Service-to-database access | Network rule và workload identity | Observed | High | Kiểm tra credential rotation |
| Sensitive field returned | Response capture đã che dữ liệu | Confirmed | High | Xác định phạm vi record |

Không đưa token, password, private key hoặc dữ liệu cá nhân nguyên vẹn vào case study. Dùng giá trị đã che, ID giả lập và correlation ID. Bảo vệ log, snapshot và tài liệu kiến trúc vì chúng có thể tiết lộ cấu trúc nội bộ.

## 10. Đánh giá khả năng và điều kiện khai thác

Một path có thể có nhiều bước; nếu một edge không thể xảy ra, toàn bộ chuỗi có thể bị ngắt. Với từng edge, đánh giá:

- Tác nhân có thể tiếp cận điểm vào không?
- Có cần tài khoản, tương tác người dùng, quyền đặc biệt hoặc điều kiện thời gian không?
- Dữ liệu cần thiết có thể đến được code path hoặc service không?
- Kiểm soát hiện có có chặn, giới hạn hoặc phát hiện hành động không?
- Điều kiện có ổn định giữa các môi trường và phiên bản không?
- Có phụ thuộc vào một sự kiện hiếm hoặc trạng thái tạm thời không?

Có thể mô tả path bằng mức khả thi như cao, trung bình, thấp hoặc chưa xác định, kèm lý do. Không cộng điểm một cách máy móc nếu các edge phụ thuộc lẫn nhau. Một điều kiện tiên quyết có thể làm thay đổi khả năng của nhiều bước cùng lúc.

## 11. Đánh giá tác động và mức ưu tiên

Tác động cần gắn với mục tiêu cuối và phạm vi tài sản:

- Confidentiality: dữ liệu nào có thể bị đọc hoặc xuất?
- Integrity: cấu hình, giao dịch, trạng thái hoặc dữ liệu nào có thể bị sửa?
- Availability: dịch vụ hoặc quy trình nào có thể bị gián đoạn?
- Privilege: tác nhân có thể đạt vai trò hoặc quyền nào?
- Blast radius: có bao nhiêu tenant, workload, region hoặc hệ thống phụ thuộc bị ảnh hưởng?
- Detectability: hoạt động có tạo log/alert đủ để phát hiện không?
- Recovery: có thể thu hồi quyền, khôi phục dữ liệu hoặc cô lập nhanh không?

Ưu tiên path theo khả năng tiếp cận, độ tin cậy của bằng chứng, mức quyền đạt được và giá trị tài sản cuối. Path ít bước không luôn nguy hiểm hơn path dài; một chuỗi dài qua nhiều kiểm soát có thể khó khai thác, nhưng cũng có thể dẫn đến control plane hoặc dữ liệu đặc biệt nhạy cảm.

## 12. Ví dụ case study: từ API công khai đến dữ liệu khác tenant

Giả sử một nền tảng SaaS có API công khai, service xử lý hồ sơ, workload identity và database dùng chung nhiều tenant. Mục tiêu case study là đánh giá khả năng một người dùng đã đăng nhập đọc hồ sơ của tenant khác.

**Phạm vi và điểm bắt đầu:** anonymous Internet user không được giả định có quyền truy cập nội bộ. Điểm bắt đầu được chọn là tài khoản user hợp lệ thuộc tenant A.

**Path giả thuyết:** user A gọi endpoint xem hồ sơ và thay `profileId` bằng ID thuộc tenant B. API xác minh token nhưng có thể chỉ kiểm tra quyền ở mức chức năng, không ràng buộc object với tenant. Service truy vấn database bằng workload identity có quyền đọc nhiều tenant. Nếu response serializer trả trường hồ sơ mà không lọc theo principal, dữ liệu tenant B có thể được trả về.

```mermaid
flowchart TD
    U[User authenticated in tenant A]
    API[Public profile API]
    AUTH[Token validation]
    OBJ[Object authorization check]
    SVC[Profile service identity]
    DB[(Shared multi-tenant database)]
    R[Response serializer]
    DATA[Other tenant data]
    U --> API --> AUTH --> OBJ
    OBJ -. missing tenant binding .-> SVC
    SVC --> DB --> R --> DATA
```

Trong sơ đồ, edge nét đứt là giả thuyết về kiểm soát object authorization bị thiếu. Chỉ xác nhận khi review policy/code và thực hiện test có kiểm soát trên dữ liệu thử. Nếu kiểm tra quyền đã ràng buộc `tenantId` từ principal và truy vấn database giới hạn tenant, path này bị ngắt tại edge đó.

**Bằng chứng cần thu thập:** API contract, access log, principal/tenant context, policy authorization, query scope, response DTO và kết quả test bằng hai tài khoản thử thuộc hai tenant khác nhau. Không dùng dữ liệu khách hàng thật để kiểm thử vượt quyền.

**Biện pháp ngắt path:** kiểm tra quyền trên từng profile theo principal và tenant, giới hạn query ở lớp dữ liệu, không nhận tenant ID từ client làm nguồn quyết định, kiểm thử response minimization và audit truy cập cross-tenant.

## 13. Ghi nhận path trong case study

Một bản ghi path nên có các trường:

| Trường | Nội dung |
|---|---|
| Case ID | Mã định danh case study |
| Objective | Mục tiêu hoặc tài sản cuối |
| Scope | Hệ thống, môi trường, tenant và thời gian |
| Actor profile | Năng lực và quyền ban đầu |
| Entry point | Endpoint, identity, workload hoặc tài sản khởi đầu |
| Path sequence | Danh sách node và edge theo thứ tự |
| Preconditions | Điều kiện cần cho từng bước |
| Trust boundaries | Ranh giới và privilege transition |
| Weakness/control | Điểm yếu và kiểm soát hiện có tại từng edge |
| Evidence | Nguồn, thời điểm, trạng thái và confidence |
| Impact | CIA, quyền, dữ liệu và blast radius |
| Feasibility | Khả năng path xảy ra và lý do |
| Mitigation | Kiểm soát giúp ngắt hoặc giảm path |
| Owner and status | Người phụ trách, finding và trạng thái xử lý |

Ví dụ chuỗi bước dạng văn bản:

```text
Path ID: AP-CASE-014
Objective: Read profile data outside actor tenant
Start: Authenticated user in tenant A

1. Request public profile endpoint with a client-controlled profile ID
2. API validates token but object authorization is not yet confirmed
3. Profile service queries shared database using workload identity
4. Query scope may omit tenant binding
5. Response serializer may return fields beyond caller permission

Required evidence:
  - API contract and route
  - token principal and tenant context
  - object authorization policy
  - query predicate and response schema
  - controlled cross-tenant test result

Target impact: unauthorized disclosure of tenant B profile data
```

Đây là kịch bản giả định dùng để cấu trúc điều tra. Chỉ chuyển trạng thái edge sang confirmed khi có bằng chứng thực tế.

## 14. Xác định điểm ngắt path và khuyến nghị kiểm soát

Một path có thể bị ngắt ở nhiều vị trí. Ưu tiên kiểm soát tại edge có thể giảm nhiều nhánh hoặc bảo vệ trực tiếp tài sản cuối:

- Giảm exposure hoặc loại bỏ endpoint không cần thiết.
- Xác thực danh tính và audience tại service nhận.
- Kiểm tra authorization theo object, function, tenant và action.
- Giới hạn service identity, scope và quyền database.
- Validate dữ liệu, schema và trạng thái nghiệp vụ tại server.
- Tách mạng và giới hạn egress để giảm di chuyển ngang.
- Tối thiểu hóa response và kiểm soát cache.
- Bảo vệ secret, thu hồi credential và giám sát bất thường.
- Tăng logging/audit ở edge quan trọng nhưng tránh ghi dữ liệu nhạy cảm.

Khuyến nghị nên gắn với edge cụ thể, owner, mức ưu tiên, tiêu chí hoàn thành và cách retest. Tránh đề xuất chung như “tăng bảo mật” mà không xác định kiểm soát nào làm path mất khả thi.

## 15. Kiểm chứng attack path

Kiểm chứng phải nằm trong phạm vi được cho phép. Có thể dùng review cấu hình, code review, log/trace, policy evaluation và test có kiểm soát. Với mỗi edge:

1. Xác nhận node nguồn và node đích tồn tại trong cùng phạm vi, phiên bản và thời điểm.
2. Xác minh route, quyền, trust relationship hoặc data flow cho phép chuyển tiếp.
3. Kiểm tra điều kiện tiên quyết bằng dữ liệu thử và principal được phê duyệt.
4. Quan sát log, trace hoặc phản hồi để xác định edge có thực sự xảy ra.
5. Kiểm tra kiểm soát ngăn path và khả năng bypass qua đường tương đương.
6. Ghi rõ kết quả pass/fail, evidence, confidence và giới hạn kiểm thử.

Không tự ý khai thác production, truy cập dữ liệu ngoài phạm vi hoặc tạo tác động làm gián đoạn dịch vụ. Nếu cần kiểm chứng xâm nhập, sử dụng môi trường thử nghiệm hoặc kế hoạch được phê duyệt với giới hạn rõ ràng.

## 16. Các lỗi thường gặp khi lập attack path

- Nối các hệ thống chỉ vì chúng cùng mạng mà không chứng minh được route hoặc quyền.
- Coi mọi dữ liệu nội bộ là đáng tin và bỏ qua trust boundary.
- Giả định tác nhân có quyền hoặc credential chưa được chứng minh.
- Gộp nhiều môi trường hoặc tenant vào một path mà không phân biệt.
- Trình bày giả thuyết như một lỗ hổng đã xác nhận.
- Bỏ qua điều kiện tiên quyết, kiểm soát hiện có hoặc đường thay thế.
- Chỉ đánh giá bước khai thác mà không xác định tài sản và tác động cuối.
- Đưa secret, token hoặc dữ liệu thật vào sơ đồ và báo cáo.
- Đề xuất biện pháp chung nhưng không chỉ rõ edge cần ngắt và cách retest.

## 17. Checklist lập attack path

- [ ] Mục tiêu và tài sản cuối được xác định cụ thể.
- [ ] Phạm vi, môi trường, tenant và thời điểm được ghi rõ.
- [ ] Actor profile và quyền ban đầu có cơ sở.
- [ ] Entry point và các node/edge được liệt kê theo thứ tự.
- [ ] Mỗi edge có hành động, prerequisite, quyền và trust boundary.
- [ ] Điểm yếu và kiểm soát hiện có được mô tả tại từng bước.
- [ ] Evidence phân biệt observed, confirmed, inferred, assumed và unknown.
- [ ] Khả năng khai thác, tác động và blast radius được đánh giá.
- [ ] Path thay thế và điều kiện ngắt chuỗi được xem xét.
- [ ] Khuyến nghị có owner, priority, tiêu chí hoàn thành và retest.
- [ ] Kiểm thử tuân thủ phạm vi và bảo vệ dữ liệu bằng chứng.
- [ ] Case study được cập nhật khi kiến trúc, quyền hoặc exposure thay đổi.

## Kết luận

Lập attack path là cách nối các điểm vào, quyền, luồng dữ liệu, trust boundary và điểm yếu thành một chuỗi có thể đánh giá. Một path tốt nêu rõ mục tiêu, năng lực tác nhân, điều kiện của từng bước, bằng chứng và kiểm soát có thể ngắt chuỗi. Phân biệt giả thuyết với điều đã xác minh giúp case study đáng tin cậy và chuyển thành hành động giảm bề mặt tấn công có thể kiểm thử.
