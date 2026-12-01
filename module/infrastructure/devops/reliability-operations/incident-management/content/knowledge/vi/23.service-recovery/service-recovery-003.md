# Xác minh hành trình nghiệp vụ và các vai trò người dùng quan trọng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **dịch vụ sẵn sàng nhận request**, **endpoint hoạt động**, **một thao tác kỹ thuật trả thành công** với **hành trình nghiệp vụ hoàn tất đúng hạn cho đúng vai trò người dùng**.
- Xây dựng **ma trận hành trình × vai trò × cohort** để không bỏ sót người mua, người bán, nhân viên hỗ trợ, bộ phận tài chính/quản trị và những nhóm đặc biệt đang chịu ảnh hưởng.
- Kiểm chứng đồng thời **khả năng thực hiện đúng quyền** (*positive authorization*) và **khả năng từ chối truy cập sai quyền** (*negative authorization*), gồm ranh giới tổ chức/tenant, phạm vi dữ liệu và quyền thao tác nhạy cảm.
- Chọn bằng chứng xác minh an toàn: **business SLI theo logical operation, trạng thái cuối, audit, synthetic end-to-end, traces/logs, feature flags và đối soát bất đồng bộ**; hiểu giới hạn của mỗi nguồn.
- Xác định recovery gates cho từng hành trình và vai trò, cửa sổ outcome đã đủ thời hạn, độ mới dữ liệu, chỉ số an toàn, phần tồn đọng và điều kiện khôi phục/đóng incident.
- Điều phối xác nhận phục hồi trong **Incident Command**, truyền thông chính xác khi chỉ một phần vai trò/chức năng khỏe, và cải tiến runbook, postmortem không đổ lỗi, diễn tập ứng cứu.

## 1. Vì sao phải xác minh từ góc nhìn từng vai trò?

Một nền tảng giao dịch có thể báo **99,9% HTTP 2xx** sau rollback, trong khi các người dùng vẫn gặp những vấn đề khác nhau:

- **Người mua** tạo đơn và nhận mã theo dõi, nhưng chưa thấy trạng thái đơn được xác nhận.
- **Người bán** đăng nhập được nhưng thao tác xác nhận đơn bị trả `403 Forbidden` vì gateway đọc sai role claim.
- **Nhân viên hỗ trợ** xem được danh sách yêu cầu nhưng không được thực hiện hành động hỗ trợ hợp lệ trong phạm vi được cấp.
- **Nhân viên tài chính** vẫn tra cứu báo cáo thanh toán bình thường, song hoạt động của họ không chứng minh chức năng của người bán đã khôi phục.

Một dashboard tổng hợp theo service có thể bị **lưu lượng cao của người mua** che lấp tỷ lệ lỗi nghiêm trọng của nhóm người bán hoặc nhân viên hỗ trợ. Nếu Incident Commander thấy chỉ số gateway xanh và tuyên bố “dịch vụ đã phục hồi đầy đủ”, đội có thể bỏ sót cả tác động kinh doanh lẫn rủi ro phân quyền.

Trong chương **Phục hồi dịch vụ** của **DEVOPS_INCIDENT_MANAGEMENT**, mục tiêu là xây dựng năng lực xác nhận kết quả sau phát hiện, phân cấp severity, điều tra và giảm thiểu: **ai cần làm gì, thao tác đó thành công đến đâu, dữ liệu có đúng và an toàn không, điều gì vẫn còn hạn chế?**

> **Nguyên tắc cốt lõi:** Một dịch vụ không “phục hồi cho mọi người” chỉ vì đã phục hồi cho **một** nhóm người dùng. Mặt khác, cho phép nhiều thao tác hơn không luôn tốt: **truy cập trái quyền được chấp nhận là một lỗi an toàn**, không phải thành công.

### 1.1. Tại sao một số phép đo quen thuộc chưa đủ?

| Tín hiệu có vẻ khỏe | Điều nó thực sự kiểm tra | Điều còn phải kiểm chứng |
| --- | --- | --- |
| Liveness/readiness pass | Process và instance đáp ứng logic health probe | Hành trình có đúng quyền, đúng dữ liệu, đúng thời hạn không |
| Gateway trả 200/202 | Một bước giao tiếp HTTP thành công | Trạng thái cuối của checkout, xuất hóa đơn, callback, giao nhận |
| `up == 1` | Một target được scrape thành công | Tác động người dùng và tính đúng các vai trò |
| CPU/DB latency trở bình thường | Một phần tài nguyên đã bớt áp lực | Khách hàng bị ảnh hưởng trước đó đã hoàn tất/được đối soát chưa |
| Người dùng quản trị đăng nhập được | Đường xác thực của một vai trò hoạt động | Các role khác, quyền thực thi và phân tách tenant |
| Không có `403` trên dashboard | Không ghi nhận 403 trong nguồn đang xem | Tính năng có bị tắt, nhóm role không còn request, metric có bị thiếu không |
| Synthetic buyer checkout pass | Một đường, một account và một cohort hoạt động | Seller/support/finance, client cũ, tenant khác, đường thất bại |

### 1.2. Phân biệt phục hồi kỹ thuật, phục hồi chức năng và phục hồi theo vai trò

| Mức xác nhận | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Infrastructure/service up** | Tiến trình, gateway, kết nối và probe hoạt động? | Pods Ready và API trả response |
| **Feature available** | Chức năng đã được mở đúng cohort và route? | Nút seller confirm không còn bị tắt bằng flag |
| **Role can use feature** | Một principal được phép có thực hiện được thao tác hợp lệ? | Seller thuộc shop A xác nhận đơn A |
| **Role is correctly restricted** | Principal không được phép có bị chặn ở mọi ranh giới? | Seller shop B không xem/sửa đơn shop A |
| **Business outcome achieved** | Trạng thái cuối đúng, kịp hạn, có audit? | Đơn chuyển sang trạng thái CONFIRMED/READY phù hợp |
| **Operational recovery** | Các nhóm trọng yếu đủ ổn định và tồn đọng được xử lý? | Recovery gates theo role/cohort đạt; residual có owner |

Đừng coi hai dòng “role can use” và “role is correctly restricted” là cùng một phép đo: **false deny** làm người hợp lệ không thao tác được; **false allow** có thể gây lộ/sửa dữ liệu trái quyền. Cả hai đều quan trọng khi xác nhận khôi phục.

## 2. Các khái niệm cần phân biệt: user, identity, role, permission, policy

### 2.1. Ai là “người dùng” trong một hành trình?

**Vai trò** là tập trách nhiệm/quyền theo hệ thống; **người dùng** hoặc service account là một principal cụ thể có thể mang nhiều vai trò. Hệ thống còn có:

- **Actor:** principal đang gửi yêu cầu.
- **Subject/resource:** đơn hàng, hóa đơn, tài khoản, báo cáo mà actor muốn truy cập.
- **Action:** đọc, tạo, sửa, chấp thuận, hoàn tiền, xuất báo cáo.
- **Context:** tenant/organization, region, trạng thái order, device, thời gian, mức xác thực, risk flags.
- **Policy decision:** cho phép hay từ chối theo RBAC/ABAC và quy định nghiệp vụ.
- **Business outcome:** hành động được thực hiện và commit đúng hay chưa.

Một principal có thể đồng thời là **buyer** và **seller** nhưng trong một request phải biết **đang hành động với vai trò và tenant nào**. Không suy vai trò từ tên email, đường URL hay việc user tự gửi một claim không được xác minh.

### 2.2. Phân biệt xác thực và phân quyền

| Lớp | Ý nghĩa | Dạng lỗi khi phục hồi |
| --- | --- | --- |
| **Authentication (AuthN)** | Xác nhận principal là ai | SSO/token refresh lỗi; MFA không hoàn tất; session hết hạn |
| **Authorization (AuthZ)** | Xác định actor được làm gì trên tài nguyên nào | Seller hợp lệ bị 403; support xem nhầm tenant; finance bị cấp quyền hoàn tiền |
| **Business validation** | Kiểm tra điều kiện giao dịch ngoài quyền | Đơn đã hủy không được confirm; hoàn tiền vượt số dư |
| **Workflow execution** | Xử lý tác vụ và chuyển state cuối đúng | API trả 202 nhưng worker kẹt; webhook trễ |
| **Audit/reconciliation** | Xác minh ai làm gì, đối tượng nào, kết quả cuối | Có mutation nhưng thiếu audit hoặc trùng side effect |

Trên một HTTP API, `401` thường báo thiếu hoặc không hợp lệ thông tin xác thực; `403` thường báo principal đã xác thực nhưng không đủ quyền, tùy hợp đồng. **Không gộp mọi 4xx thành lỗi dịch vụ** và cũng không gộp mọi 403 thành “hệ thống khỏe vì bảo mật đang chặn”.

- **Expected denial:** seller của shop B xin truy cập đơn shop A và bị từ chối theo policy. Đây là kết quả **đúng**.
- **Unexpected denial (false deny):** seller của shop A có quyền xác nhận đơn A nhưng bị từ chối. Đây là **lỗi chức năng**.
- **Unexpected allow (false allow):** seller của shop B xem/sửa được đơn shop A. Đây là **vi phạm tính đúng đắn/an toàn**, dù HTTP trả 200.

### 2.3. Phân quyền có nhiều lớp và độ trễ

Một hành trình hợp lệ có thể đi qua:

```mermaid
flowchart LR
    U[Actor với role và tenant] --> I[IdP / SSO / MFA]
    I --> G[Gateway / session policy]
    G --> A[Application AuthZ]
    A --> D[(Resource ownership / tenant checks)]
    D --> W[Business workflow]
    W --> E[(Audit và trạng thái cuối)]
```

Người dùng đăng nhập thành công chưa chứng minh authorization tại API. Gateway cho qua chưa chứng minh application/data layer đã kiểm tra resource ownership. **Thành công phải đúng ở mọi lớp có trách nhiệm**; không được vì phục hồi khẩn cấp mà tắt AuthZ ở một lớp để “cho user vào được”.

Những bẫy thường gặp sau rollout/rollback:

- Claim trong access token cũ phản ánh **role mapping** trước khi thay đổi.
- Role hoặc permission bị cache, TTL chưa hết; nhóm token mới và token cũ hành xử khác nhau.
- Gateway, backend và worker sử dụng **phiên bản policy khác nhau**.
- Tenant ID/organization context bị mất khi truyền qua queue hoặc callback.
- Support session cần bước **step-up authentication/MFA** ở thao tác nhạy cảm, dù đọc thông tin bình thường vẫn khỏe.
- Service-to-service identity có quyền thực thi tác vụ hệ thống khác quyền của người dùng cuối; không được dùng service account để “đại diện” mọi vai trò khi test.

Vì vậy, kiểm thử phục hồi nên bao gồm **token đã có từ trước**, **login/session mới**, đúng **MFA/step-up flow** nếu cần, và các phiên bản client vẫn được hỗ trợ.

## 3. Từ dịch vụ sang ma trận hành trình × vai trò × cohort

### 3.1. Định nghĩa một hành trình nghiệp vụ

Một **hành trình** không chỉ là tên endpoint. Nó gồm:

1. **Người khởi tạo đủ điều kiện** và ngữ cảnh tenant/role.
2. **Điểm vào**: UI, API, ứng dụng di động, webhook hay job scheduler.
3. **Các bước hợp lệ** và những quyền cần có.
4. **Trạng thái cuối** hoặc kết quả được người dùng thấy.
5. **Thời hạn** theo trải nghiệm hoặc hợp đồng nghiệp vụ.
6. **Bảo đảm an toàn**: tính toàn vẹn, phân quyền, idempotency và audit.
7. **Đường lỗi hợp lệ**: thông báo rõ khi bị từ chối vì thiếu quyền hoặc điều kiện nghiệp vụ.

Ví dụ “seller xác nhận giao hàng” không dừng ở `POST /orders/{id}/dispatch` trả 200. Nó có thể đòi hỏi order thuộc đúng shop, actor có quyền, trạng thái đơn hợp lệ, event được ghi một lần, trạng thái `DISPATCHED` được đồng bộ và buyer nhìn thấy cập nhật trong thời hạn.

### 3.2. Ma trận trách nhiệm, quyền và kết quả kỳ vọng

| Vai trò | Hành trình cần hoạt động | Positive check: được phép | Negative check: phải bị từ chối |
| --- | --- | --- | --- |
| **Buyer** | Tạo đơn, thanh toán, xem trạng thái đơn của mình | Tạo logical order hợp lệ, thấy confirmation đúng hạn | Không đọc/sửa đơn người mua khác hoặc xem hóa đơn tenant khác |
| **Seller** | Xem đơn shop mình, xác nhận đóng gói/giao hàng | Confirm/dispatch một đơn hợp lệ thuộc shop đã gán | Không dispatch đơn shop khác, không thay kết quả thanh toán |
| **Support agent** | Tra cứu/tạo hỗ trợ trong phạm vi được cấp; cập nhật case hợp lệ | Cập nhật ticket có phân quyền và audit; không vượt phạm vi thao tác | Không mở dữ liệu vượt tenant/scope, không hoàn tiền nếu không có quyền |
| **Finance analyst** | Xem báo cáo đối soát và trạng thái settlement | Đọc báo cáo thuộc đúng tổ chức và thời điểm được phép | Không sửa đơn hoặc phát lệnh refund khi chỉ có quyền đọc |
| **Privileged operator** | Khôi phục dịch vụ/đối soát theo quyền được giao | Dùng công cụ có phê duyệt, audit, nguyên tắc tối thiểu quyền | Không dùng quyền admin để bỏ qua kiểm soát tiền tệ và ranh giới tenant |

Đây là ví dụ **phân quyền minh họa**; sản phẩm thực phải lấy quyền từ policy được phê duyệt. Vai trò “support” **không mặc định** được truy cập mọi khách hàng, và vai trò “operator” **không đồng nghĩa** có quyền vô hạn.

### 3.3. Thêm các chiều để tìm nhóm bị ẩn trong trung bình tổng

Một role có thể hoạt động ở web nhưng lỗi ở mobile phiên bản cũ; hoặc đúng với tenant A nhưng sai ở tenant B. Ma trận kiểm chứng nên xét các chiều:

| Chiều | Ví dụ phân nhóm | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Role/permission bundle** | Buyer, seller, support scoped, finance read-only | Luồng traffic cao che quyền lỗi của role hiếm |
| **Tenant/organization** | Shop A/Shop B, org lớn/nhỏ | Lộ dữ liệu chéo tenant, sai ownership |
| **Region/zone** | Region A, B | Auth gateway/IdP cache hoặc queue lỗi theo vùng |
| **Client/session age** | Web, mobile cũ, token mới, token còn cache | Claim/SDK/version chưa cập nhật |
| **Feature state** | On, canary, disabled, fallback | 0 errors vì feature đã bị tắt |
| **Operation type** | Read, write, async callback, privileged action | Một route khỏe không chứng minh các loại khác |
| **Business condition** | Đơn mới, đã hủy, đã hoàn tiền, pending | Bỏ qua validation hoặc lỗi state transition |
| **Integration** | Payment method, partner, SSO provider | Provider-specific failure, webhook không khớp |

**Không thể thử mọi tổ hợp** trong lúc incident. Dùng ưu tiên theo **tác động, rủi ro dữ liệu, lịch sử lỗi và cohort đã bị ảnh hưởng**, đồng thời ghi các giao điểm **chưa được xác minh**. Đặc biệt các thao tác tài chính và phân quyền sai cần hard gate dù số request thấp.

### 3.4. Ma trận trạng thái kiểm chứng

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **HEALTHY** | Đủ bằng chứng hành trình đúng hạn và an toàn trong phạm vi xét | Có thể xét recovery gate |
| **DEGRADED** | Thao tác vẫn có thể dùng nhưng chậm/giới hạn ngoài cam kết | Nêu tác động, tiếp tục giảm thiểu |
| **FAILED** | Người có quyền không hoàn tất thao tác hợp lệ | Điều tra đường lỗi và outcome |
| **DISABLED** | Chủ động tắt tính năng/role access theo biện pháp bảo vệ | Không dùng “không có lỗi” để gọi đã phục hồi |
| **UNVERIFIED** | Không đủ samples, thiếu nguồn, chưa thử đường cần thiết | Thu bằng chứng an toàn; ghi bất định |
| **UNSAFE** | Có bằng chứng truy cập trái quyền, sai tenant, charge/refund trùng | Ngăn tác động theo runbook, hard gate không đạt |
| **RECOVERING** | Chỉ số đang cải thiện nhưng chưa đủ cửa sổ hoặc tồn đọng | Theo dõi và đối soát |

Một hành trình có thể **HEALTHY cho buyer web region B** nhưng **FAILED cho seller mobile region A**. Không cập nhật trạng thái của cả dịch vụ chỉ dựa vào một ô.

## 4. Định nghĩa recovery gate cho từng hành trình/role

### 4.1. Gắn kết quả cuối và thời gian phục vụ

Mỗi dòng của ma trận nên có **điều kiện thành công được định nghĩa trước**, ví dụ:

| Vai trò và hành trình | Success cuối cùng | Deadline đào tạo | Nguồn bằng chứng |
| --- | --- | --- | --- |
| Buyer → checkout | Logical order được xác nhận an toàn và hiện cho buyer | 2 phút | Order ledger + UI/API state |
| Seller → confirm dispatch | Order thuộc shop được chuyển `DISPATCHED` đúng một lần, buyer thấy trạng thái | 5 phút | Audit + order state + seller response |
| Support → cập nhật case | Case trong scope có state/audit phù hợp, khách nhìn thấy theo contract | 3 phút | Ticket ledger + audit trail |
| Finance → xem báo cáo đối soát | Báo cáo đúng tổ chức, đủ mới, chỉ đọc, mở trong latency cho phép | 1 phút | Report query/synthetic + access audit |

Các thời hạn là **giả định để học**, không phải cam kết chung của SaaS/marketplace. Với chức năng ngoài phạm vi SLI hiện có, IC và business owner phải **ghi điều kiện tạm thời có căn cứ và người phê duyệt**, không tự thay ngưỡng sau khi thấy số liệu chỉ để “pass”.

### 4.2. Tử số, mẫu số và lỗi phân quyền

Một business SLI cho seller confirm có thể định nghĩa:

```text
seller_dispatch_on_time_sli
  = số logical dispatch intents hợp lệ của seller được phép,
    đã ghi trạng thái cuối đúng trong 5 phút
  / số logical dispatch intents hợp lệ của seller được phép,
    đã đủ 5 phút để đánh giá
```

Đặc biệt:

- Một **logical intent** có thể tạo nhiều HTTP retries hoặc event deliveries; không đếm thành nhiều người dùng.
- **403 sai quyền trên intent hợp lệ** phải được tính là thất bại theo định nghĩa hành trình, không loại khỏi mẫu số vì request “không đến handler”.
- **403 đúng quyền với actor không được phép** là kết quả mong đợi của phép thử negative, **không đưa vào mẫu số của positive success SLI**.
- Intent thất bại do **business rule hợp lệ** (ví dụ đơn đã hủy) có thể là một kết quả ứng dụng đúng, tùy định nghĩa SLI từ trước; cần phân biệt lỗi hệ thống với từ chối nghiệp vụ đúng.
- Một hành trình disabled từ UI có thể không phát ra HTTP request. Khi đó cần **đo khả năng bắt đầu hành trình** và availability, không suy 100% success từ mẫu số rỗng.
- Nếu kết quả chưa biết do audit/ingest chậm, phân loại **unknown** riêng; không tự bỏ khỏi mẫu số hoặc ghi success.

### 4.3. Công thức giới hạn khi còn unknown

Trong một cohort **250 logical seller dispatch intents hợp lệ, đã đủ hạn đánh giá**:

- 247 đã xác minh thành công đúng hạn.
- 2 đã xác minh không thành công đúng hạn.
- 1 chưa xác định được trạng thái cuối.

Khi các nhóm không trùng và mẫu số đáng tin:

```text
Lower bound = 247 / 250       = 98,8%
Upper bound = (247 + 1) / 250 = 99,2%

Khoảng SLI hợp lệ: [98,8%, 99,2%]
```

Đây là **giới hạn logic**, không phải confidence interval thống kê. Nếu gate yêu cầu **≥ 98,5%**, lower bound đủ đạt gate tỷ lệ, **nhưng** một unknown vẫn phải có quy trình đối soát và gate an toàn riêng. Nếu yêu cầu ≥ 99,0%, không được tự quyết định pass hay fail vì khoảng cắt qua ngưỡng; cần thu thêm dữ liệu hoặc theo quy định về trường hợp không đủ chứng cứ.

### 4.4. Hard safety gates không bị bù bằng tỷ lệ tốt

Một ca có 99,9% checkout thành công nhưng audit phát hiện một seller truy cập được đơn của shop khác thì **không thể tuyên bố phục hồi đầy đủ an toàn** chỉ dựa vào success. Những bất biến thường cần xác nhận:

- **Tenant isolation:** actor không đọc/sửa được dữ liệu vượt phạm vi.
- **Least privilege:** vai trò chỉ đọc không thực hiện mutation; support chỉ dùng quyền đã được phê duyệt.
- **Separation of duties:** những quy trình nhạy cảm vẫn cần phê duyệt nhiều bước nếu policy yêu cầu.
- **Idempotency/data integrity:** không tạo order/refund/payment trùng hoặc thay trạng thái sai.
- **Auditability:** thao tác quan trọng được ghi nhận đúng và không có mất audit vượt quy định.
- **Security posture:** không “chữa” lỗi 403 bằng cách tắt tất cả policy checks hoặc sử dụng admin token cho mọi test.

Không có phát hiện unauthorized access trong một số ít synthetic tests **không chứng minh tuyệt đối** sẽ không có lỗi bảo mật. Phải kết hợp audit, policy tests, blast-radius controls, monitoring và phê duyệt của owner an toàn thông tin theo rủi ro thực tế.

## 5. Xác minh positive path và negative path an toàn

### 5.1. Bộ tình huống tối thiểu cho từng vai trò

| Persona giả định | Positive test | Negative test | Không được bỏ qua |
| --- | --- | --- | --- |
| Buyer-A | Tạo và xem đơn thuộc Buyer-A | Không đọc/sửa đơn Buyer-B | Payment state và quyền xem hóa đơn |
| Seller-ShopA | Confirm một đơn hợp lệ ShopA | Bị chặn khi confirm đơn ShopB | Chuyển trạng thái đúng một lần |
| Support-Scoped | Cập nhật case trong scope được gán | Không đọc case ngoài scope hoặc thao tác refund trái quyền | Audit/step-up MFA nếu policy yêu cầu |
| Finance-ReadOnly | Mở báo cáo thuộc OrgA | Không mutate settlement và không xem OrgB | Data freshness và dữ liệu nhạy cảm |

Phép thử **negative** dùng tài nguyên kiểm thử thuộc tenant test khác và account có quyền được kiểm soát; không dò quét đơn khách thật hoặc truy cập dữ liệu trái phép. Test có thể dùng **synthetic test tenant**, fixture cô lập, dữ liệu giả và các controls được phê duyệt.

### 5.2. Phải xác minh cả hành vi được hiển thị và hành vi của API

Nếu UI ẩn nút refund nhưng API vẫn nhận `POST /refund` từ client có token không đủ quyền, UI không phải ranh giới bảo mật đáng tin. Ngược lại, API có thể deny đúng nhưng UI vẫn hiển thị nút cho role không hợp lệ, tạo lỗi trải nghiệm; hai đường cần được kiểm chứng theo scope.

Không tự dùng UI của một role để kết luận API chắc chắn chặn quyền. Test security boundaries ở lớp **backend/resource access**, trong môi trường đã được ủy quyền, kết hợp audit. Không đưa payload thực hoặc account mật khẩu vào tài liệu/báo cáo incident.

### 5.3. Session cũ, session mới và quyền thay đổi giữa chừng

Sau khi sửa role mapping, cần kiểm tra:

1. Login mới với role đúng qua SSO/OIDC/SAML theo contract.
2. Session/token đã được cấp trước sự cố, nhất là khi token chứa claim cũ.
3. Token refresh/revocation và thời điểm policy/cache thực sự có hiệu lực.
4. Người dùng đổi tenant/organization trong cùng tài khoản.
5. Step-up MFA cho thao tác nhạy cảm; không tắt MFA như “giải pháp”.
6. Mối quan hệ principal với resource ownership sau khi qua worker/queue.

Nếu cần buộc sign-out hoặc refresh token để áp dụng quyền mới, đây là **thay đổi tác động trải nghiệm**; cần thông báo và đánh giá rủi ro, không xóa toàn bộ sessions production mù quáng.

## 6. Hành trình bất đồng bộ: API 202 là bước đầu, không phải điểm kết

### 6.1. Ví dụ seller dispatch qua worker

```mermaid
sequenceDiagram
    participant S as Seller-ShopA
    participant G as Gateway/AuthZ
    participant O as Order API
    participant Q as Queue
    participant W as Fulfillment Worker
    participant D as Order DB/Audit
    participant B as Buyer
    S->>G: Dispatch order thuộc ShopA
    G->>O: Principal + scope đã xác thực
    O->>D: Kiểm tra ownership / trạng thái hợp lệ
    O->>Q: Publish dispatch intent + operation ID
    O-->>S: 202 Accepted
    Q->>W: Deliver event
    W->>D: Cập nhật trạng thái cuối đúng một lần
    D-->>S: Trạng thái DISPATCHED để tra cứu
    D-->>B: Trạng thái order cập nhật
    Note over S,B: Hành trình chỉ đạt khi business outcome đúng và an toàn
```

Nếu handler gateway mất role context nhưng vẫn có service account để worker ghi DB, hệ thống có nguy cơ **bypass authorization**. Việc worker nhận được event không tự chứng minh actor ban đầu có quyền. Kiến trúc an toàn cần xác định và bảo vệ thông tin actor/tenant/authorization decision qua ranh giới bất đồng bộ theo contract, đồng thời kiểm tra lại các điều kiện nghiệp vụ cần thiết ở thời điểm thực thi.

### 6.2. Đo cả kết quả kỹ thuật lẫn kết quả nghiệp vụ

| Chỉ số | Trả lời | Giới hạn |
| --- | --- | --- |
| HTTP status của dispatch API | Yêu cầu được tiếp nhận/từ chối theo route? | 202 không phải trạng thái cuối |
| AuthN/AuthZ outcome có phân loại | User hợp lệ có được cho phép, user sai quyền có bị chặn? | Cần phân biệt denial đúng với false deny |
| Broker delivery/ack | Event có được vận chuyển/nhận? | ACK không tự chứng minh DB commit |
| Processing duration/queue age | Công việc chậm ở bước nào? | Thời gian worker không gồm toàn bộ journey |
| Logical dispatch state | Đơn đạt DISPATCHED hợp lệ, đúng hạn? | Phải kiểm tra đúng ownership và audit |
| Buyer visibility | Buyer thấy trạng thái đơn cập nhật? | Có thể chậm do cache/notification path |
| DLQ/unknown outcomes | Có event thất bại hoặc chưa có kết quả? | Queue ready giảm chưa đủ chứng minh hoàn thành |

Với payment/refund tương tự, caller timeout **không chứng minh provider chưa ghi giao dịch**. Không replay bằng idempotency key mới để “tăng tỷ lệ test thành công”.

## 7. Chọn nguồn bằng chứng và đánh giá độ tin cậy

### 7.1. Mỗi nguồn phục vụ một phần của kết luận

| Nguồn | Có ích để kiểm tra | Hạn chế |
| --- | --- | --- |
| **Business ledger và audit** | Logical operation cuối, principal/role/resource, status và thời gian | Eventual consistency, quyền hạn truy vấn, thiếu audit khi hệ thống lỗi |
| **Real-user SLI** | Tỷ lệ/latency theo role/cohort dưới traffic thật | Cần mẫu số ở entrypoint và outcome đã trưởng thành |
| **Synthetic end-to-end** | Hành trình role cụ thể với fixture an toàn | Một test không đại diện mọi client/tenant/tải |
| **Gateway/AuthZ logs** | 401/403, policy decision, role claim version, effective time | Expected denial và false deny có thể chung mã 403 |
| **Distributed traces** | Nối hop, permission checks, queue, timeout | Sampling, missing spans và context propagation |
| **Feature/config audit** | Flag, policy version, rollout đã có hiệu lực ở đâu | Cấu hình ON chưa chứng minh business success |
| **Support/user reports** | Phát hiện nhóm ít traffic, UI lỗi, flow bị bỏ sót | Độ trễ và thiên lệch nhóm báo |
| **Security monitoring** | Policy violations, anomalous access, privilege changes | Không thấy alert chưa chứng minh không có vấn đề |

**Không coi tất cả nguồn độc lập** nếu chúng đều xuất từ cùng một collector/stream. Nếu business state dashboard cũng tính từ event collector đang drop, dùng một nguồn ledger/audit khác có căn cứ trước khi công bố phục hồi.

### 7.2. Telemetry phải có label nhưng tránh high cardinality

Thực hành instrumentation nên phân biệt:

- **Low-cardinality metrics:** `service`, `route`, `role_class`, `region`, `client_version_group`, `outcome_category`.
- **High-cardinality trace/log fields có kiểm soát:** `correlation_id`, `logical_operation_id`, `tenant_ref` nếu phù hợp chính sách riêng tư; không dùng các giá trị này làm nhãn Prometheus.
- **Authorization audit:** policy version, decision và reason category; không log token, secrets, PII hoặc toàn bộ claims nhạy cảm vào nơi truy cập rộng.

Một role class tổng quát hữu ích cho dashboard nhưng có thể che **permission bundles** khác nhau trong cùng class. Khi điều tra một quyền cụ thể, cần nguồn audit/traces cho policy decision đủ chi tiết và phân quyền truy cập.

### 7.3. Không nhầm “no data” thành “healthy”

Một vai trò finance ít traffic có thể không tạo request nào trong một cửa sổ; nếu metric là `errors_total`, series `role=finance` có thể không được tạo. Điều đó **không chứng minh tài chính đang hoạt động**. Kiểm tra feature accessibility, health của nguồn đo và synthetic theo contract. Nếu chưa đủ bằng chứng, ghi trạng thái **UNVERIFIED**.

Nếu xác minh bằng synthetic chỉ ở môi trường sandbox, cần nói **đã xác minh đường test** và vẫn còn rủi ro dưới traffic thật; không dùng kết quả synthetic để bịa “finance real-user success 100%”.

## 8. Truy vấn chỉ số minh họa để kiểm tra role và hành trình

Các câu truy vấn bên dưới giả định có instrumentation và schema phù hợp. **Tên metric/label không phải chuẩn mặc định**. Phải kiểm tra ngữ nghĩa, định nghĩa intent, sampling, nhãn role/class và nguồn đo thực tế trước khi dùng.

### 8.1. Tỷ lệ lỗi HTTP theo role: chỉ là tín hiệu kỹ thuật

```promql
sum by (region, role_class, route) (
  rate(http_server_requests_total{
    service="order-api",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, role_class, route) (
    rate(http_server_requests_total{
      service="order-api"
    }[5m])
  ),
  1e-6
)
```

Một policy regression có thể gây **403 false deny** mà 5xx không tăng. Tỷ lệ này **không** đủ để xác nhận seller/support phục hồi. Nếu không có series numerator, phép chia có thể trả **no series** thay vì 0; kiểm tra mẫu số và coverage.

### 8.2. Rate 403 theo vai trò, cần phân biệt 403 đúng/sai

```promql
sum by (region, role_class, route) (
  rate(http_server_requests_total{
    service="order-api",
    status_code="403"
  }[5m])
)
```

**Không gọi toàn bộ số 403 là incident errors**: chúng có thể gồm yêu cầu trái quyền bị chặn đúng. Để đo **false deny** phải đối chiếu những **legitimate intents** và policy/resource scope. Instrumentation có thể bổ sung outcome category đã được phê duyệt, ví dụ `policy_decision=deny` + `test_expected=allow` chỉ trong test tenant; không gắn định danh người dùng thật vào metric.

### 8.3. Tốc độ operations có kết quả cuối

```promql
60 * sum by (region, role_class, journey) (
  rate(business_operations_finalized_total{
    outcome="on_time_success"
  }[5m])
)
```

Counter trên giả định mỗi logical operation được đếm **một lần** đúng trạng thái cuối. Đây là tốc độ operations hoàn tất theo **thời điểm kết thúc**, không trực tiếp là success rate theo **cohort bắt đầu**. Nếu các operations hoàn tất muộn do backlog hoặc retry, phải đối chiếu với tập started-at đủ hạn; không chia hai rates khác cohort rồi tự gọi là business SLI.

### 8.4. Đo hàng đợi và mất khả năng quan sát

```promql
max by (region, journey) (
  business_queue_oldest_ready_age_seconds{
    service="order-worker"
  }
)
```

```promql
absent_over_time(
  authz_policy_decisions_total{
    service="order-api", region="region-A"
  }[10m]
)
```

Queue ready age bỏ sót in-flight/DLQ ở nhiều broker. `absent_over_time` chỉ phát hiện **không có samples cho selector**, không nói vì sao: có thể target mất, metric chưa khởi tạo hoặc không có traffic. Cần so target health, heartbeat, role coverage và nguồn audit độc lập.

### 8.5. SQL minh họa đo success theo role và started-at cohort

Giả định bảng audit nghiệp vụ `business_operations` có **một hàng mỗi logical operation**, với role đã được xác thực tại thời điểm khởi tạo; bảng chứa các trường `eligible`, `on_time_verified`, `outcome_status`, `started_at`, `deadline_at`. Truy vấn kiểu PostgreSQL **không dùng để chạy trực tiếp trên production**:

```sql
-- :window_start, :window_end, :as_of_time are bound parameters.
-- Theo dõi những operations đã đủ hạn và outcome đã được đối soát.
SELECT
    role_class,
    journey,
    COUNT(*) AS eligible_operations,
    COUNT(*) FILTER (
        WHERE on_time_verified = TRUE
    ) AS verified_on_time,
    COUNT(*) FILTER (
        WHERE outcome_status = 'UNKNOWN'
    ) AS unknown_outcomes
FROM business_operations
WHERE tenant_scope = :authorized_test_or_approved_scope
  AND eligible = TRUE
  AND started_at >= :window_start
  AND started_at < :window_end
  AND deadline_at <= :as_of_time
GROUP BY role_class, journey
ORDER BY role_class, journey;
```

**Giả định bắt buộc:** `on_time_verified=TRUE` và `outcome_status='UNKNOWN'` là hai nhóm **không giao nhau**, bảng không đếm duplicate retries, scope được phê duyệt và nguồn ghi nhận không mất dữ liệu ở đầu vào. Một trường hợp thành công nhưng **sau deadline** là known not-on-time, không phải unknown.

Truy vấn production phải dùng quyền tối thiểu, index, phạm vi/cửa sổ hẹp, giới hạn tải, audit truy cập và không xuất PII. Nếu dữ liệu thiếu hoặc delayed, dùng khoảng bất định thay vì tuyên bố tỷ lệ chính xác.

## 9. Quy trình xác minh trong Incident Command

### Bước 1. Chốt user impact và các vai trò trọng yếu

IC mô tả **ai đang bị ảnh hưởng, hành trình nào không hoàn tất, phạm vi nào và thời điểm T0 ước lượng**. Severity dựa trên tác động và chính sách, không chỉ dựa vào p95 hay lỗi HTTP. Một vấn đề “chỉ” tác động role ít traffic vẫn có thể nghiêm trọng nếu là nhân viên duy nhất có quyền xuất đối soát hoặc có nguy cơ lộ dữ liệu.

### Bước 2. Liệt kê hành trình và bản đồ quyền

Cùng business owner, security/identity owner và service SMEs (nếu cần), dựng ma trận role × journey × tenant × client/region. Ghi rõ **entrypoint, expected allow, expected deny và state cuối**. Không lấy tài khoản admin làm mẫu đại diện seller/support.

### Bước 3. Chốt recovery gates và nguồn đo

Với mỗi hành trình quan trọng: định nghĩa logical intent, ngưỡng business SLI, deadline, cửa sổ đủ hạn, nguồn audit, security hard gate và điều kiện backlog/reconciliation. Nếu chưa có runbook, ghi tiêu chí tạm với người phê duyệt, không hạ ngưỡng sau khi thấy kết quả.

### Bước 4. Đánh giá nguồn dữ liệu và cách phân nhóm

Kiểm tra sample count, missing outcomes, ingest lag, sampling, nhãn role, policy version và câu hỏi liệu denied operations có được đo từ **entrypoint trước khi AuthZ từ chối** hay không. Một dashboard chỉ ghi các request qua AuthZ có thể bỏ sót toàn bộ false deny.

### Bước 5. Thử nghiệm an toàn: positive và negative

Ưu tiên fixtures/test tenant, account giả lập có quyền phù hợp, không dùng quyền bypass. Test không chỉ request thành công mà còn **quyền và đối tượng**, trạng thái cuối và audit. Positive path phải có kết quả nghiệp vụ; negative path phải từ chối như mong đợi **mà không tạo side effect**.

### Bước 6. So luồng mới, luồng cũ và phiên bản/session khác

Sau rollback/feature flag fix, kiểm tra traffic mới, pending operations, retries, callback, DLQ, token/session cấp trước thay đổi, web/mobile cũ và các role khác. Nếu client cần refresh session để nhận claim mới, ghi rõ tác động và kênh thông báo.

### Bước 7. Phân biệt “đang phục hồi” với “đã phục hồi”

Một cohort seller đạt lại tỷ lệ tốt nhưng support còn false deny, hoặc finance chưa đủ bằng chứng, nghĩa là **chưa thể xác nhận đầy đủ** theo phạm vi đã cam kết. Mỗi role quan trọng phải đạt recovery gate trên cửa sổ trưởng thành; hard safety gate không được bỏ qua.

### Bước 8. Ghi quyết định, residual risk và kế hoạch giám sát

IC tổng hợp kết quả từng ô ma trận, ghi T_apply/T_effective/T_recovered, nguồn bằng chứng, guardrails, những ô UNVERIFIED, pending/unknown có owner, và điều kiện tái mở. Communications lead thông báo phần đã khôi phục và phần đang hạn chế; scribe giữ timeline thống nhất.

```mermaid
flowchart TD
    A[User journey hoặc vai trò suy giảm] --> B[IC chốt impact và ma trận role x journey]
    B --> C[Chọn positive + negative checks và business SLIs]
    C --> D[Kiểm tra coverage, sample, session, tenant, safety]
    D --> E[Mitigation / khắc phục có owner và guardrails]
    E --> F[Test an toàn và quan sát real user outcomes]
    F --> G{Có false allow, sai tenant, charge trùng?}
    G -- Có --> H[Dừng, cô lập, xử lý an toàn theo runbook]
    H --> E
    G -- Không --> I[So từng role/cohort, outcome mature, backlog]
    I --> J{Tất cả gates trong scope đạt?}
    J -- Chưa --> K[Ghi DEGRADED/FAILED/UNVERIFIED, tiếp tục xử lý]
    K --> D
    J -- Rồi --> L[IC xác nhận, truyền thông và monitoring]
```

## 10. Case study giả định: buyer khỏe lại, seller và support vẫn bị từ chối

> **Toàn bộ tên dịch vụ, mốc giờ, ngưỡng và số liệu của ca này là giả định để học cách xác minh.** Không coi chúng là SLO, mức severity hoặc policy thực của một tổ chức.

### 10.1. Bối cảnh kỹ thuật

Một marketplace có bốn vai trò chính:

- **Buyer** đặt hàng, yêu cầu order đạt `CONFIRMED` trong 2 phút.
- **Seller** xác nhận xử lý/dispatch đúng đơn thuộc shop mình trong 5 phút.
- **Support** cập nhật ticket được phân quyền trong 3 phút.
- **Finance read-only** mở báo cáo settlement đúng tổ chức, đủ mới, trong 1 phút.

Kiến trúc thu gọn:

```mermaid
flowchart LR
    U[Buyer / Seller / Support / Finance] --> G[Gateway + Identity Policy]
    G --> O[Order / Ticket / Report APIs]
    O --> Q[[Order Event Queue]]
    Q --> W[Order Worker]
    W --> D[(Business DB + Audit)]
    O --> D
    G -. authz events .-> T[Telemetry]
    W -. job outcomes .-> T
    D --> R[Business reconciliation]
```

Có **hai diễn biến** cùng gây ảnh hưởng:

- **14:02:** Một policy mapping ở gateway thay đổi cách nhận diện claim của seller và support. Nhiều thao tác **đáng lẽ được phép** bị trả 403, trong khi finance vẫn thực thi quyền đọc như cũ. Đây là ứng viên trực tiếp cho lỗi false deny.
- **14:06:** Một lần rebalance/giảm năng lực worker khiến order mới hoàn tất chậm; buyer checkout SLI giảm. Đây là cơ chế **khác** với false deny của seller/support.

Hai lỗi có thể cùng tồn tại. Nếu chỉ rollback worker và thấy buyer khỏe, đội dễ tuyên bố kết thúc incident sớm trong khi seller/support vẫn không làm việc được.

### 10.2. Timeline và những kết luận được phép

| Giờ giả định | Dữ kiện | Diễn giải có cơ sở |
| --- | --- | --- |
| 13:40–13:50 | Baseline các vai trò đạt SLI minh họa | Có cơ sở so sánh |
| 14:02 | Gateway policy claim mapping mới có hiệu lực | Ứng viên trigger của false deny |
| 14:04 | Seller/support hợp lệ bắt đầu gặp 403 | **T0 sớm nhất** của ảnh hưởng người dùng |
| 14:06 | Order worker throughput giảm, pending buyer tăng | Một nhánh tác động khác |
| 14:11 | Alert theo business SLI/role, IC mở bridge | T_detect; trễ hơn T0 |
| 14:15 | Investigator so AuthZ logs với những intents hợp lệ; finance read-only vẫn khỏe | Phân biệt false deny với expected denial |
| 14:20 | IC duyệt và thực hiện khôi phục worker pool theo runbook | Giảm thiểu cho luồng buyer |
| 14:25 | Buyer completion cải thiện, seller/support vẫn lỗi | **Phục hồi một phần**, không phải full |
| 14:40 | Gateway policy rollback/fix có hiệu lực cho session mới | Thao tác riêng cho AuthZ |
| 14:45–14:55 | Seller/support cải thiện nhưng còn một số session cũ dùng claim stale | Vẫn chưa đủ recovery gates |
| 14:56 | Quy trình refresh/revocation được thực hiện có kiểm soát; không bypass MFA | Xử lý hậu quả policy cache |
| 15:00–15:10 | Cửa sổ xác minh thứ nhất theo vai trò | Cần đợi outcomes đủ hạn |
| 15:10–15:20 | Cửa sổ xác minh thứ hai | Cần chờ tối đa 5 phút + ingest |
| 15:27 | Ledger/audit và synthetic tests có kết quả đủ hạn; queue/DLQ và quyền được kiểm tra | Đủ cơ sở đề xuất recovered |
| 15:29 | IC xác nhận trong phạm vi đã định và thông báo | T_recovered giả định |
| Sau 15:29 | Monitoring, đối soát tác vụ cũ có owner, postmortem | Không đồng nghĩa mọi root cause action xong |

**T0 là 14:04** do seller/support bị ảnh hưởng trước buyer. Khi báo cáo thời gian tác động theo vai trò, có thể ghi buyer T0 khoảng 14:06 riêng. Không lấy 14:11 alert hoặc 14:02 thời điểm thay đổi làm T0 mặc định.

### 10.3. Recovery gates và bộ số minh họa

Các gate **do ca đào tạo giả định**, cần ít nhất **hai cohort 10 phút liên tiếp** đã đủ deadline và ingest lag:

| Vai trò / hành trình | Gate on-time (giả định) | Mẫu số mỗi 10 phút minh họa | Điều kiện an toàn |
| --- | ---: | ---: | --- |
| Buyer checkout | ≥ 99,0% | 1.000 logical intents | Không duplicate order/payment |
| Seller dispatch | ≥ 98,5% | 250 logical intents | Chỉ thao tác đơn đúng shop |
| Support case update | ≥ 98,0% | 100 logical intents | Đúng scope và audit |
| Finance report read | ≥ 98,0% | 50 logical intents | Không truy cập sai org/không có mutation |

Số mẫu finance 50/10 phút khá nhỏ; cùng với tỷ lệ cần có synthetic được phê duyệt, kiểm tra role/tenant và một quy tắc về **độ đầy đủ bằng chứng**. Tỷ lệ 49/50 = 98% không bảo đảm mọi biến thể báo cáo hay peak load đều khỏe.

Mỗi ô ở bảng sau là **verified on-time logical operations / eligible logical operations**, đã đủ thời hạn đánh giá. Không đếm HTTP retries thành nhiều intents; những trường hợp UNKNOWN (nếu có) phải được ghi riêng thay vì loại khỏi mẫu:

| Giai đoạn/cửa sổ | Buyer n=1.000 | Seller n=250 | Support n=100 | Finance n=50 |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 995/1.000 = **99,5%** | 249/250 = **99,6%** | 99/100 = **99,0%** | 49/50 = **98,0%** |
| Incident 14:10–14:20 | 835/1.000 = **83,5%** | 145/250 = **58,0%** | 68/100 = **68,0%** | 49/50 = **98,0%** |
| Sau xử lý worker 14:25–14:35 | 992/1.000 = **99,2%** | 178/250 = **71,2%** | 74/100 = **74,0%** | 49/50 = **98,0%** |
| Sau sửa policy 14:45–14:55 | 994/1.000 = **99,4%** | 243/250 = **97,2%** | 97/100 = **97,0%** | 49/50 = **98,0%** |
| Verify 1: 15:00–15:10 | 994/1.000 = **99,4%** | 248/250 = **99,2%** | 99/100 = **99,0%** | 50/50 = **100,0%** |
| Verify 2: 15:10–15:20 | 995/1.000 = **99,5%** | 247/250 = **98,8%** | 99/100 = **99,0%** | 49/50 = **98,0%** |

Các phép tính then chốt:

```text
Sau worker fix:
  Buyer  = 992 / 1000 = 99,2% >= 99,0%  (đạt gate tỷ lệ)
  Seller = 178 / 250  = 71,2% < 98,5%   (chưa đạt)
  Support=  74 / 100  = 74,0% < 98,0%   (chưa đạt)

Sau policy fix, trước khi session cũ đủ ổn định:
  Seller = 243 / 250 = 97,2% < 98,5%
  Support=  97 / 100 = 97,0% < 98,0%

Verify 2:
  Buyer  = 995/1000 = 99,5%
  Seller = 247/250  = 98,8%
  Support=  99/100  = 99,0%
  Finance=  49/50   = 98,0%

=> Tất cả gate TỶ LỆ đạt ở Verify 1 và Verify 2.
=> Cần tiếp tục kiểm tra AuthZ negative paths, audit, dữ liệu tồn,
   nguồn đo, session/token coverage và các quyền nhạy cảm.
```

**Tại sao không công bố “recovered” lúc 14:25?** Buyer đã gần bình thường nhưng seller/support còn nhiều false deny. **Tại sao không công bố lúc 15:20?** Seller deadline 5 phút với intents bắt đầu gần 15:20 sẽ trưởng thành gần 15:25, cộng ingest/audit lag; mốc 15:27 trong ca này là lúc đội có đủ dữ liệu đã đối soát.

### 10.4. Không chỉ đo success: kiểm tra hai chiều của quyền

Đội thực hiện bộ kiểm thử **trên tenant giả lập được phép**:

| Test | Kỳ vọng | Loại gate |
| --- | --- | --- |
| Seller-ShopA dispatch đơn hợp lệ ShopA | Cho phép, trạng thái DISPATCHED và audit đúng một lần | Positive / functional |
| Seller-ShopB dispatch đơn ShopA | Deny, không mutation, không lộ dữ liệu | Negative / security |
| Support-Scoped cập nhật ticket trong scope | Cho phép, state/audit đúng | Positive / functional |
| Support-Scoped xem ticket ngoài scope | Deny đúng, không lộ PII | Negative / security |
| Finance-ReadOnly xem báo cáo OrgA | Cho phép, báo cáo đủ mới | Positive / functional |
| Finance-ReadOnly gửi mutation settlement | Deny, không side effect | Negative / security |
| Buyer-A xem đơn Buyer-B | Deny, không lộ đơn/hoá đơn | Negative / security |
| Session phát trước rollback | Hành vi theo quy trình refresh/revocation được chấp thuận | Compatibility / security |

Các negative tests phải bị từ chối đúng cách. Nếu một test “không được phép” trả 200 và thay dữ liệu, đó là **critical safety failure**, không thể đánh dấu HEALTHY chỉ vì các tỷ lệ real-user operations vượt ngưỡng.

### 10.5. Đọc dữ liệu đúng phạm vi và không suy một nguyên nhân duy nhất

Các bằng chứng giả định:

- Role/claim mapping tại gateway được đổi trước seller/support false deny, AuthZ decision logs cho thấy 403 trên intents hợp lệ.
- Worker processing throughput giảm trước khi buyer completion suy giảm; queue age và pending tăng.
- Sau sửa worker, buyer success tăng nhưng seller/support vẫn thấp — phù hợp với **hai đường lỗi khác nhau**.
- Sau sửa policy, seller/support success cải thiện nhưng token cũ còn claim stale, cần refresh/revocation theo chính sách.
- Finance read-only tiếp tục đáp ứng SLI; đây là **nhóm so sánh có ích cho một số giả thuyết**, nhưng không chứng minh toàn bộ identity stack khỏe.

**Không khẳng định** rollback gateway gây ra hoặc chữa toàn bộ sự cố của buyer, vì bản chất giảm throughput ở worker khác với false deny. Trong postmortem cần xác định cơ chế sâu hơn của rebalancing, policy compatibility, cache TTL và tại sao alert tổng không phản ánh sớm lỗi theo role.

### 10.6. Ghi rõ residual operations

Lúc 15:27, ca giả định có 22 đơn buyer từ giai đoạn lỗi đã hoàn tất muộn, 5 dispatch intents seller cần đối soát sự kiện, 3 ticket support chưa đạt trạng thái cuối; mỗi nhóm có owner và kế hoạch được duyệt. Những con số này **không được cộng vào các cohort Verify 1/2 như operations mới**; chúng thuộc nhóm bị ảnh hưởng trước đó.

Nếu policy yêu cầu tất cả pending phải xử lý trước recovered, IC phải giữ incident mở. Nếu cho phép **recovered with residual work** có ownership và an toàn đã kiểm chứng, thông báo phải nói rõ việc tồn; không tuyên bố “mọi đơn đã được xử lý đúng hạn”.

### 10.7. Truyền thông theo vai trò

**14:27 — Phục hồi một phần:**

> Các đơn hàng mới đã bắt đầu được xác nhận đúng hạn trở lại tại region A sau khôi phục năng lực xử lý. Tuy nhiên, một số người bán vẫn gặp lỗi xác nhận xử lý đơn và nhân viên hỗ trợ còn bị từ chối thao tác hợp lệ. Đội đang kiểm tra policy/session, đồng thời đối soát các giao dịch tồn; dịch vụ chưa được xác nhận phục hồi đầy đủ.

**14:58 — Các quyền đang ổn định:**

> Quy tắc phân quyền đã được điều chỉnh, và tỷ lệ hoàn tất của người bán và nhân viên hỗ trợ đang cải thiện. Một số phiên đăng nhập cũ vẫn cần được cập nhật theo chính sách. Chúng tôi tiếp tục xác minh các hành trình, gồm cả yêu cầu phải được từ chối vì sai quyền, trước khi công bố khôi phục hoàn toàn.

**15:29 — Xác nhận trong phạm vi đã định:**

> Các hành trình quan trọng cho người mua, người bán, nhân viên hỗ trợ và bộ phận tài chính đã đạt tiêu chí xác minh qua các cửa sổ quan sát phù hợp. Đội đã kiểm tra tính đúng đắn của phân quyền trên phạm vi được duyệt và có kế hoạch đối soát các tác vụ còn tồn. Incident Commander xác nhận phục hồi trong phạm vi ảnh hưởng và duy trì giám sát bổ sung.

Không đưa tenant IDs, tokens, order IDs hay chi tiết quyền nội bộ nhạy cảm vào thông báo công khai. Báo cáo kỹ thuật có thể chứa bằng chứng chi tiết hơn nhưng cần đúng phân quyền.

## 11. Checklist thực thi trong cuộc họp Incident Command

| Vai trò IC | Việc cần chịu trách nhiệm |
| --- | --- |
| **Incident Commander** | Chốt user impact và phạm vi role/journey, phê duyệt giảm thiểu, xác nhận recovery gates |
| **Business/Functional SME** | Định nghĩa hành trình đúng nghĩa và vai trò trọng yếu; xác nhận kết quả nghiệp vụ |
| **Identity/Security SME** | Xác minh AuthN/AuthZ, tenant isolation, false denies/allows, session/claim propagation |
| **Service/Operations SME** | Đo gateway, worker, DB/broker, sửa kỹ thuật theo runbook có guardrails |
| **Data/Payment SME** | Đối soát side effects, unknown outcomes, ledger, idempotency |
| **Communications lead** | Nêu rõ vai trò/chức năng đã khỏe và những nhóm còn chịu ảnh hưởng |
| **Scribe/Timeline owner** | Ghi policy/config effective time, kết quả theo role, security gates và residual owners |

Một người có thể kiêm nhiều vai trong đội nhỏ, nhưng **người có quyền phê duyệt thay đổi** và **người chịu trách nhiệm tính đúng dữ liệu/quyền** phải rõ. Các kiểm tra chỉ đọc có thể thực hiện song song, nhưng sửa worker và auth policy cần IC phối hợp để giữ timeline và tránh tác dụng phụ chồng lấn.

### 11.1. Câu hỏi nhanh trước khi tuyên bố recovered

1. **Ai đã trở lại dùng được?** Có buyer, seller, support, finance và các nhóm trọng yếu khác không?
2. **Họ thực hiện được thao tác nào?** Kết quả cuối, deadline, ownership và audit ra sao?
3. **Ai vẫn không thực hiện được?** Có role/client/tenant bị lỗi 401/403 hoặc chức năng DISABLED không?
4. **Ai vẫn bị chặn đúng?** Có kiểm tra negative paths và ranh giới tenant không?
5. **Có phiên cũ/phiên mới khác nhau không?** Claim, MFA, token refresh, cache TTL?
6. **Nguồn đo đủ tin không?** Denominator ở entrypoint, counts, sampling, outcome maturity?
7. **Công việc tồn còn bao nhiêu?** DLQ, pending, late results, unknown outcomes có owner?
8. **Có giữ trạng thái ổn định dưới tải đại diện không?** Không chỉ một synthetic pass.
9. **Các hard gates có đạt?** Không data leak, charge trùng, unauthorized mutation?
10. **Ai phê duyệt và thông báo điều gì?** Có chứng cứ, timeline và điều kiện tái mở?

## 12. Mẫu runbook xác minh theo role

Mẫu YAML sau chỉ là **mẫu đào tạo** để đội biến bài học thành checklist; không được áp dụng trực tiếp mà không rà quyền, SLO và policy:

```yaml
service: marketplace-order
purpose: "TRAINING_EXAMPLE_ONLY"
recovery_scope:
  region: "region-A"
  roles: ["buyer", "seller", "support_scoped", "finance_read_only"]
  critical_journeys:
    - buyer_checkout_confirm
    - seller_dispatch
    - support_case_update
    - finance_report_read
measurement:
  logical_operation_id_required: true
  eligible_denominator: "started-at cohort and authorized intents"
  maturity: "deadline + verified ingestion delay"
  role_at_start: "verified principal/tenant context"
  missing_outcome: "UNKNOWN; do not drop from denominator"
business_gates:
  buyer_checkout_confirm: {min_on_time: "99.0%", deadline: "2 min"}
  seller_dispatch: {min_on_time: "98.5%", deadline: "5 min"}
  support_case_update: {min_on_time: "98.0%", deadline: "3 min"}
  finance_report_read: {min_on_time: "98.0%", deadline: "1 min"}
  stability_windows: "2 consecutive mature 10-min cohorts"
security_gates:
  tenant_isolation: "approved positive and negative checks pass"
  false_allow: "no observed unauthorized mutation/exposure"
  sensitive_workflows: "MFA, approval, least privilege remain active"
data_gates:
  idempotency: "no new duplicate side effects detected"
  residual_operations: "reconciled or owned under policy"
  audit: "available and verified for sensitive operations"
evidence:
  - "business ledger with counts per role and journey"
  - "authz decision audit and policy versions"
  - "synthetic checks in approved test tenants"
  - "worker, queue, payment and session metrics"
decision:
  approver: "Incident Commander under local policy"
  if_not_passed: "DEGRADED/UNVERIFIED/UNSAFE with assigned owner"
  after_recovery: "monitoring, residual handoff and postmortem"
```

Các ngưỡng, thời hạn và tiêu chí đều là **giả định**. Việc dùng **zero observed false allow** phải đi kèm phạm vi kiểm tra và nguồn audit, không đồng nghĩa chứng minh tuyệt đối không có lỗi bảo mật.

## 13. Các bẫy phổ biến khi xác minh vai trò

| Sai lầm | Hậu quả | Cách kiểm tra đúng |
| --- | --- | --- |
| Thử bằng admin account rồi cho rằng seller khỏe | Admin có thể bypass AuthZ, che false deny | Test đúng seller role và tenant scope |
| Chỉ thử login, bỏ qua thao tác nhạy cảm | AuthN khỏe nhưng AuthZ/workflow lỗi | Positive path với state cuối và audit |
| Coi mọi `403` là hệ thống lỗi | Tính cả denial đúng quyền thành false error | So expectation theo policy/resource |
| Coi `403` bằng 0 là khỏe | Chức năng có thể tắt hoặc unauthorized access được cho phép | Availability + positive/negative tests |
| Sửa lỗi 403 bằng cách tắt policy | Tạo false allow hoặc data breach | Giữ least privilege, sửa mapping/propagation |
| Chỉ nhìn tỷ lệ toàn dịch vụ | Buyer traffic che seller/support lỗi | Segment theo role × journey × cohort |
| Không thử tenant khác | Dữ liệu shop A có thể lộ sang shop B | Negative test trên tài nguyên test khác tenant |
| Bỏ qua session đã tồn trước fix | Token stale vẫn gây lỗi sau khi session mới khỏe | Test session cũ/mới, refresh/revocation |
| Đếm HTTP retries như business intents | Success rate bị sai lệch | Logical operation ID, started-at cohort |
| Coi `202` hoặc queue ACK là thành công | Worker/state cuối chưa hoàn tất | Ledger và end-to-end test |
| Kết luận từ một synthetic pass | Không phản ánh tải hoặc client/role biến thể | Kết hợp real-user SLI, audit và coverage |
| Dùng 0 errors khi feature DISABLED | Phục hồi giả | Ghi disabled/unverified riêng |
| Replay jobs để “test” mà không đối soát | Duplicate orders/refunds, side effects | Idempotency, policy và runbook an toàn |
| Chốt recovered trước khi outcome trưởng thành | Cohort mới chưa đủ deadline | Chờ window + ingest lag |
| Thấy business success cao và bỏ qua false allow | Lộ dữ liệu/sai quyền dù throughput tốt | Hard security/data gates |

## 14. Postmortem không đổ lỗi và cải tiến runbook

### 14.1. Phân tích hai nhánh tác động và điểm mù về vai trò

Sau sự cố, không viết “kỹ sư đổi sai policy nên người bán bị lỗi” làm lời giải thích duy nhất. Mô tả **cơ chế hệ thống và điều kiện góp phần**:

- Vì sao release gateway có thể thay claim schema mà không phát hiện **seller/support positive path** fail?
- Vì sao test chỉ dùng buyer/admin, thiếu **role-specific regression tests**?
- Vì sao metric 5xx không phát hiện false deny 403 trên intents hợp lệ?
- Vì sao worker throughput ảnh hưởng buyer đồng thời, khiến kết luận “một root cause” dễ sai?
- Vì sao session cũ vẫn giữ claim và không có runbook kiểm tra cache TTL/revocation?
- Vì sao thiếu audit hoặc correlation ID từ role context qua queue?
- Trong quá trình phục hồi, IC có đủ ma trận role × journey và owner cho các ô chưa được kiểm chứng không?
- Có hard security gates về tenant isolation và least privilege được kiểm tra trước recovery announcement không?

### 14.2. Mẫu ghi hồi cứu

```text
Incident / user journey / severity:
T0 theo từng role, T_detect, T_mitigate, T_recovered:
Role / tenant / region / client affected:
Entry intent, positive/negative authorization contract:
Business SLI numerator/denominator, maturity, sample size:
Policy version / token/session compatibility / T_effective:
Worker/queue/dependency status và trạng thái cuối:
Các giả thuyết, phản chứng và thay đổi đồng thời:
Security hard gates, audit scope, unknown outcomes:
Capability x role matrix tại các mốc phục hồi:
Quyết định IC, residual owners, truyền thông:
Action items, test coverage, runbook, game day:
```

### 14.3. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| 5xx tổng che seller/support false deny | Business SLI và alert theo role/journey, denominator tại entrypoint | Game day trả 403 sai cho seller, alert phải phát |
| Test login/admin là chính | Synthetic positive/negative với test accounts theo role/tenant | Regression suite chạy trước rollout và sau rollback |
| Schema claim thay đổi làm token stale | Contract test cho IdP/gateway/service, token TTL/refresh runbook | Diễn tập session cũ và mới với policy version |
| Không thấy unauthorized access khi test | Security audit + negative paths, tenant isolation validation | Test từ chối cross-tenant và không tạo side effect |
| API 202 xanh dù order chậm | End-to-end completion theo logical operations | Diễn tập worker pause sau enqueue |
| Không có owner cho pending | Reconciliation playbook theo operation ID, state và idempotency | Game day xử lý trùng/missing events an toàn |
| Ma trận phục hồi chưa có | Capability × role × cohort gate trong incident template | Thử incident hai vấn đề độc lập, đo chất lượng quyết định |
| Sampling thiếu nhóm ít traffic | Synthetic + heartbeat/coverage + giới hạn mức tin cậy | Diễn tập mất telemetry và vẫn xác định nhóm chịu lỗi |
| Truyền thông chỉ nói “service up” | Template thông báo role/feature cụ thể và residual impact | Bài tập diễn đạt partial vs full recovery |

### 14.4. Game day không gây hại tới dữ liệu thật

Một buổi diễn tập an toàn trong sandbox hoặc môi trường được phê duyệt:

1. Giữ health probes và buyer API bình thường; làm seller claim mapping sai để tạo **false deny** ở test tenant.
2. Làm worker xử lý đơn chậm trên dữ liệu giả lập, khiến buyer success giảm **qua business SLI**.
3. Cung cấp dashboard tổng có 5xx thấp; đội phải phát hiện seller/support lỗi từ role matrix.
4. Yêu cầu hai giả thuyết khác nhau cho policy và worker, không ép một “nguyên nhân duy nhất”.
5. Khôi phục worker trước; đội phải báo “buyer tốt hơn, seller vẫn lỗi” chứ không công bố recovered.
6. Sửa policy, kiểm tra **session cũ/mới** và các positive/negative tenant tests.
7. Thêm một refund/dispatch unknown outcome giả để luyện đối soát không replay bừa.
8. Chỉ xác nhận recovery khi mỗi role đạt gate theo cửa sổ trưởng thành và security hard gates pass.
9. Ghi timeline, truyền thông, action items và owner vào runbook.

Không chủ động truy cập dữ liệu ngoài quyền hoặc gây lỗi trên production nếu thiếu ủy quyền, phạm vi, guardrails, kế hoạch dừng và rollback.

## 15. Checklist on-call: xác minh trước khi tuyên bố phục hồi

- [ ] Đã mô tả ảnh hưởng **theo vai trò và hành trình**, không chỉ service/HTTP status.
- [ ] Đã xác định **buyer/seller/support/finance** hoặc các vai trò quan trọng thật theo policy của sản phẩm.
- [ ] Đã lập ma trận journey × role × tenant/region/client/feature state; đánh dấu các ô chưa có bằng chứng.
- [ ] Đã phân biệt **authentication** với **authorization**, false deny với expected deny/false allow.
- [ ] Positive test có principal đúng role, đúng resource và kết quả nghiệp vụ cuối.
- [ ] Negative test kiểm tra ranh giới tenant, least privilege và không có side effect.
- [ ] Những thao tác nhạy cảm vẫn giữ MFA/approval/audit phù hợp.
- [ ] Đã kiểm tra login/session cũ, session mới, claim mapping, policy version và token refresh.
- [ ] Tử số/mẫu số là **logical intents**, gồm cả false deny hợp lệ bị từ chối sai.
- [ ] Business outcome đã đủ deadline, nguồn đo đủ tươi và ít nhất một đối chứng độc lập khi cần.
- [ ] Có kiểm tra workflow bất đồng bộ: queue, worker, status cuối, retry/DLQ/unknown.
- [ ] Các feature ít traffic không bị gọi là HEALTHY từ 0 request/0 error.
- [ ] Không có hard security/data gate bị vi phạm hoặc chưa đánh giá theo quy định.
- [ ] Các vai trò/cohort quan trọng đạt mục tiêu qua các cửa sổ ổn định đã thống nhất.
- [ ] Residual operations có owner, deadline, mức rủi ro và kênh đối soát/bàn giao.
- [ ] IC đã ghi T0 theo role, T_effective của thay đổi, T_recovered và nguồn bằng chứng.
- [ ] Truyền thông mô tả đúng vai trò đã khỏe, vai trò còn hạn chế, phương án và điều kiện tái mở.
- [ ] Những thiếu sót được đưa vào runbook, tests, alerts và postmortem không đổ lỗi.

## 16. Bài tập thực hành và gợi ý đáp án

**Bài 1 — API xanh, seller lỗi.** Gateway có 99,9% HTTP 2xx nhưng seller hợp lệ bị 403 khi xác nhận đơn. Có thể gọi marketplace đã phục hồi đầy đủ không?

**Gợi ý:** Không. Transport aggregate không phản ánh false deny. Xác minh legitimate seller intents tại entrypoint, role claim, AuthZ policy, business SLI theo seller và kết quả cuối; báo degraded/partial.

**Bài 2 — Expected denial hay incident?** Seller của ShopB cố truy cập đơn thuộc ShopA và bị 403. Có nên tính request này là một seller failure trong positive success SLI không?

**Gợi ý:** Không nếu policy đúng phải từ chối và SLI chỉ gồm **legitimate authorized intents**. Ghi đây là kết quả tốt của negative authorization check; cần chứng minh không có side effect/lộ thông tin.

**Bài 3 — User hợp lệ bị deny.** Seller ShopA gửi thao tác confirm đơn ShopA hợp lệ nhưng bị 403. Đây là loại lỗi nào?

**Gợi ý:** **False deny**. Nên nằm trong mẫu số intents hợp lệ và được tính là không thành công đúng hạn theo SLI hành trình; kiểm tra claim/permission mapping và policy effective time.

**Bài 4 — HTTP 200 nhưng sai tenant.** Support account xem được ticket của tenant khác dù không có quyền. Có thể công bố recovered nếu success rate 99,9% không?

**Gợi ý:** Không. Đây là **false allow** và khả năng vi phạm tenant isolation. Hard security gate không đạt; cần dừng/giảm tác động an toàn, điều tra và xử lý theo quy trình bảo mật.

**Bài 5 — Phục hồi hai bước.** Buyer từ 83,5% lên 99,2% sau worker fix, nhưng seller còn 71,2% và support 74%. Trạng thái đúng là gì?

**Gợi ý:** **Phục hồi một phần**. Buyer đạt gate tỷ lệ giả định nhưng seller/support chưa khỏe, nên IC tiếp tục incident và khắc phục AuthZ; không lấy trung bình tổng để che vai trò ít traffic.

**Bài 6 — Tính tỷ lệ trong ca.** Sau policy fix, seller có 243 successes trên 250 intents, support 97 trên 100. Với gates 98,5% và 98,0%, đã đạt chưa?

**Gợi ý:** Seller **97,2%**, support **97,0%**, cả hai **chưa đạt**. Ngoài tỷ lệ còn phải kiểm tra role/session coverage và negative tests.

**Bài 7 — Khoảng có unknown.** Có 250 dispatch intents đủ hạn: 247 đúng hạn, 2 biết thất bại, 1 chưa rõ. Hãy tính khoảng SLI và kết luận gate 98,5%.

**Gợi ý:** Lower 247/250 = 98,8%; upper 248/250 = 99,2%. Gate tỷ lệ **đạt theo lower bound**, nhưng unknown cần đối soát và safety gate riêng.

**Bài 8 — Token cũ.** Login mới của seller hoạt động, còn token cũ vẫn bị deny. Dịch vụ đã phục hồi cho toàn bộ seller chưa?

**Gợi ý:** Chưa. Cần kiểm tra token cache/TTL, refresh/revocation theo policy, tập session thực đang dùng và tác động UX. Không tắt MFA hoặc dùng admin token để che lỗi.

**Bài 9 — Finance ít traffic.** 49/50 finance report reads thành công trong 10 phút. Có đủ cơ sở nói toàn bộ quyền finance khỏe ở peak load không?

**Gợi ý:** Không đủ nếu chỉ một cohort và không biết coverage. Bổ sung kiểm tra positive/negative role, report freshness/tenant scope, synthetic an toàn, cửa sổ khác và capacity theo rủi ro.

**Bài 10 — API 202 cho seller.** Seller dispatch trả 202 nhưng order không chuyển DISPATCHED trong 5 phút. Thành công nghiệp vụ chưa?

**Gợi ý:** Chưa. Phải đo end-to-end state transition/audit, queue/worker, notification nếu thuộc contract; 202 chỉ là tiếp nhận.

**Bài 11 — Cửa sổ chưa trưởng thành.** Seller dispatch deadline 5 phút. Lúc 15:20, có thể chốt outcome của các intents bắt đầu đến 15:20 không?

**Gợi ý:** Không. Đợi tới ít nhất 15:25 cộng ingest lag; các guardrails nguy hiểm phải được theo dõi trong khi chờ. Trong case, đội đánh giá đủ tại khoảng 15:27.

**Bài 12 — Dọn backlog bằng replay.** Có 5 dispatch intents cũ chưa rõ trạng thái. Một người đề xuất replay tất cả bằng operation IDs mới để “chắc chắn chạy”. Có an toàn không?

**Gợi ý:** Không. Cần tra state/audit, idempotency, quyền của actor ban đầu và side effects; chỉ replay có kiểm soát theo runbook/owner nếu hợp đồng cho phép.

**Bài 13 — Test bằng admin.** QA dùng super-admin token để xác nhận route seller và support. Vì sao phép thử chưa đủ?

**Gợi ý:** Admin có thể bỏ qua AuthZ dành cho seller/support. Cần test principal đúng role/scope và negative cross-tenant, với dữ liệu test an toàn. Không lấy quyền cao làm đại diện role khác.

**Bài 14 — Truyền thông.** Viết lại “Toàn hệ thống đã hoạt động bình thường” khi buyer khỏe, seller còn false deny, support chưa đủ mẫu.

**Gợi ý:** “Hành trình đặt hàng của người mua đã cải thiện và đạt tiêu chí kỹ thuật/nghiệp vụ trong phạm vi theo dõi. Một phần thao tác của người bán vẫn bị từ chối sai quyền, còn luồng nhân viên hỗ trợ đang được xác minh thêm. Dịch vụ chưa phục hồi đầy đủ; đội tiếp tục khắc phục và cập nhật theo tiến độ.”

**Bài 15 — Root cause đơn hay nhiều?** Worker phục hồi làm buyer khỏe, policy fix làm seller/support khỏe. Điều gì không nên kết luận?

**Gợi ý:** Không gộp hai cải thiện thành “một fix chữa mọi thứ”. Ghi hai timeline/cơ chế, các yếu tố góp phần và kết quả theo role; không quy trách nhiệm cá nhân trong postmortem.

---

**Ghi nhớ:** **Xác minh hành trình nghiệp vụ và các vai trò người dùng quan trọng** đòi hỏi hơn một dashboard “service up”. Cần biết **ai có quyền thực hiện hành động nào trên dữ liệu nào**, người đó có hoàn tất đúng hạn không, và những người **không có quyền vẫn bị từ chối đúng**. Ma trận **hành trình × vai trò × cohort**, kết quả nghiệp vụ theo logical operation, kiểm tra positive/negative authorization, session cũ/mới, trạng thái bất đồng bộ và hard safety gates là căn cứ để Incident Commander xác nhận khôi phục thực chất. Khi một nhóm còn false deny, một ranh giới tenant không an toàn hoặc dữ liệu chưa đủ, hãy báo **phục hồi một phần/đang xác minh** và tiếp tục xử lý; các bài học trở thành cải tiến runbook, alert, diễn tập và postmortem không đổ lỗi.

