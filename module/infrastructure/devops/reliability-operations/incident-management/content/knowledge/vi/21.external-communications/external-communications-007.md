# Hướng dẫn giải pháp tạm thời có điều kiện và giới hạn rõ ràng

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **workaround (giải pháp tạm thời)** với mitigation, recovery, rollback, business continuity và cách xử lý thủ công.
2. Đánh giá một workaround theo tác động, rủi ro, tính an toàn, tính toàn vẹn dữ liệu, khả năng đảo ngược và nhóm người dùng đủ điều kiện.
3. Viết hướng dẫn có điều kiện rõ ràng: ai được dùng, trong tình huống nào, thao tác nào được phép, giới hạn nào phải tuân thủ và khi nào phải dừng.
4. Xác định giới hạn về thời gian, số lượng, tần suất, vùng, phiên bản, quyền truy cập, giá trị giao dịch và khả năng hỗ trợ.
5. Thiết lập owner, approval, monitoring, audit, expiry, rollback và tiêu chí quay lại quy trình chuẩn.
6. Truyền đạt workaround riêng cho người dùng cuối, merchant, enterprise customer, partner/API consumer và Customer Support bằng ngôn ngữ phù hợp.
7. Nhận biết khi nào **không có workaround an toàn**, cách nói rõ điều đó và cách đưa người dùng tới lựa chọn hỗ trợ hoặc quy trình dự phòng đã được phê duyệt.
8. Xử lý hướng dẫn đã lỗi thời, workaround thất bại, tác động ngoài dự kiến, dữ liệu không nhất quán hoặc người dùng tiếp tục làm theo hướng dẫn cũ.
9. Đo hiệu quả và rủi ro của workaround, kết thúc đúng hạn và chuyển bài học thành cải tiến runbook/postmortem không đổ lỗi.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **cách hướng dẫn người dùng áp dụng một giải pháp tạm thời đã được đánh giá và phê duyệt**, với điều kiện, giới hạn và cách dừng rõ ràng.

> **Nguyên tắc:** Workaround là một phương án có phạm vi và thời hạn, không phải cách sửa lỗi vĩnh viễn. Một hướng dẫn chỉ được phát khi người có trách nhiệm đã xác nhận nó an toàn cho đúng nhóm, đúng tình huống và đúng dữ liệu. Nếu chưa có phương án đủ an toàn, phải nói rõ chưa có workaround được phê duyệt và cung cấp kênh hỗ trợ phù hợp.

Tên dịch vụ, ID, mốc giờ, số liệu, ngưỡng, hành động và tổ chức trong bài là **ví dụ giả định phục vụ đào tạo**. Không xem ví dụ là hướng dẫn vận hành trực tiếp, policy mặc định hay quyền tự phê duyệt. Workaround thực tế phải được service owner và các chuyên gia liên quan kiểm chứng theo hệ thống, hợp đồng, bảo mật, dữ liệu và quy trình của tổ chức.

---

## 1. Workaround là gì và giải quyết vấn đề nào?

Workaround là một cách thao tác thay thế, tạm thời giúp người dùng hoàn thành một phần công việc hoặc giảm ảnh hưởng khi quy trình chuẩn đang bị gián đoạn. Nó có thể là một đường đi khác trong sản phẩm, một phương án xử lý được hỗ trợ, một kênh thay thế hoặc một quy trình thủ công có kiểm soát.

Ví dụ:
- Dùng giao diện web thay cho ứng dụng mobile khi chỉ phiên bản mobile bị ảnh hưởng và web đã được xác minh.
- Tạm thời xuất báo cáo theo một định dạng khác nếu chức năng export chính gặp lỗi.
- Liên hệ support qua kênh xác thực để kiểm tra một giao dịch có trạng thái chưa rõ.
- Dùng một endpoint hoặc quy trình partner đã được phê duyệt trong khi endpoint chính bị suy giảm.
- Tạm hoãn một thao tác không thể xác minh an toàn cho đến khi có hướng dẫn mới.

Workaround có thể giúp duy trì một phần hoạt động, nhưng không nhất thiết khôi phục dịch vụ, loại bỏ nguyên nhân hoặc xử lý mọi hậu quả.

### 1.1. Workaround khác mitigation và recovery

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Workaround** | Hướng dẫn người dùng một cách thay thế có điều kiện | Người dùng đủ điều kiện chuyển sang web trong thời gian mobile lỗi. |
| **Mitigation** | Giảm mức độ hoặc phạm vi ảnh hưởng của incident | Ops chuyển traffic khỏi một pool đang lỗi. |
| **Recovery** | Khôi phục hành trình/dịch vụ theo tiêu chí đã định nghĩa | Checkout end-to-end đạt các kiểm tra cần thiết. |
| **Rollback** | Đưa thay đổi/hệ thống về một phiên bản hoặc trạng thái trước | Rollback release gây regression theo change procedure. |
| **Business continuity** | Duy trì hoạt động thiết yếu trong thời gian gián đoạn | Quy trình dự phòng có phê duyệt cho một nghiệp vụ trọng yếu. |
| **Manual processing** | Người có quyền xử lý một phần công việc bằng quy trình thủ công | Support/Operations xử lý case theo checklist và audit. |
| **Permanent fix** | Loại bỏ nguyên nhân hoặc sửa lỗi lâu dài | Phát hành bản sửa đã được kiểm thử và triển khai. |

Các hoạt động này có thể bổ trợ nhau. Workaround không phải lúc nào cũng là mitigation kỹ thuật; mitigation không tự động tạo ra một workaround an toàn cho người dùng.

### 1.2. Workaround không phải lời mời tự thử nghiệm

Một câu như “hãy thử đổi trình duyệt, retry nhiều lần hoặc dùng endpoint khác” có thể tạo thêm lỗi nếu chưa hiểu tác động. Không phát hướng dẫn dựa trên suy đoán hoặc mẹo chưa được kiểm chứng.

Một workaround cần có:
- Tình huống áp dụng.
- Nhóm được phép áp dụng.
- Điều kiện trước khi bắt đầu.
- Các bước đã được xác minh.
- Giới hạn và rủi ro.
- Điều kiện dừng.
- Kênh hỗ trợ khi thất bại.
- Owner và thời điểm hết hiệu lực.

### 1.3. Workaround có thể không tồn tại

Có những incident mà mọi đường thay thế đều có rủi ro không chấp nhận được. Ví dụ transaction state chưa rõ, data integrity có nguy cơ, hệ thống identity có tín hiệu bảo mật bất thường hoặc quy trình dự phòng chưa được thử nghiệm.

Trong trường hợp đó, hướng dẫn đúng là tạm dừng thao tác bị ảnh hưởng, giữ nguyên thông tin cần thiết và liên hệ kênh hỗ trợ được xác thực nếu cần. Không cần tạo workaround chỉ để thông điệp có một bước hành động.

## 2. Xác định đúng vấn đề và nhóm người dùng

Trước khi chọn workaround, xác định chính xác ai đang gặp vấn đề và phần nào của hành trình bị ảnh hưởng. Hướng dẫn quá rộng có thể làm người dùng đang hoạt động bình thường chuyển sang một đường kém an toàn hoặc tạo tải không cần thiết.

### 2.1. Xác định phạm vi

Kiểm tra:
- Sản phẩm/dịch vụ và component.
- Hành trình người dùng cụ thể.
- Region, tenant hoặc nhóm khách hàng.
- Web/mobile/API và phiên bản liên quan.
- Loại thao tác hoặc giao dịch.
- Thời điểm và điều kiện xảy ra.
- Lỗi ảnh hưởng availability, latency, correctness hay dữ liệu.
- Nhóm đã được xác minh không bị ảnh hưởng, nếu có đủ bằng chứng.

### 2.2. Phân đoạn người dùng

Một workaround có thể chỉ áp dụng cho:
- Người dùng web, không áp dụng mobile.
- Một region cụ thể.
- Merchant có cấu hình/contract nhất định.
- Partner dùng API version đã được kiểm tra.
- Một nhóm transaction có trạng thái xác định.
- Người dùng đã đăng nhập hoặc có quyền thực hiện thao tác.
- Một loại báo cáo hoặc định dạng dữ liệu cụ thể.

Không viết “tất cả khách hàng hãy chuyển sang web” nếu chỉ một phiên bản mobile bị ảnh hưởng hoặc chưa kiểm tra khả năng chịu tải của web.

### 2.3. Ví dụ phân đoạn

| Segment | Tình trạng giả định | Workaround có thể đánh giá |
| --- | --- | --- |
| Checkout Web APAC | Hành trình đạt end-to-end | Có thể tiếp tục dùng theo scope đã xác minh. |
| Checkout Mobile v5.x APAC | Một số request timeout | Chỉ xem xét web alternative sau khi xác minh transaction state và capacity. |
| Partner callback P1 | Queue backlog | Dùng quy trình partner đã duyệt; không tự tăng retry. |
| Giao dịch timeout, trạng thái chưa rõ | Có thể đã commit | Không retry theo hướng dẫn chung; kiểm tra qua kênh xác thực. |
| Reporting export | Export CSV lỗi, dashboard còn hoạt động | Có thể dùng dashboard hoặc định dạng thay thế nếu dữ liệu/permission đúng. |

Đây là ví dụ minh họa. Trạng thái và lựa chọn thực tế cần bằng chứng và approval.

## 3. Đánh giá an toàn trước khi phát workaround

Một phương án thuận tiện chưa chắc an toàn. Đánh giá cả tác động trực tiếp, tác động phụ và khả năng khôi phục nếu workaround thất bại.

### 3.1. Các chiều đánh giá

**Availability:** Workaround có thực sự giúp hoàn thành hành trình hay chỉ chuyển lỗi sang một component khác?

**Data integrity:** Có nguy cơ ghi trùng, mất dữ liệu, đọc dữ liệu stale, sai thứ tự hoặc tạo trạng thái không nhất quán?

**Security and privacy:** Có làm yếu authentication, authorization, encryption, audit hoặc tiết lộ dữ liệu không?

**Financial/business correctness:** Có thể tạo duplicate charge, double order, sai giá trị, sai settlement hoặc bỏ qua kiểm soát nghiệp vụ?

**Capacity:** Đường thay thế có đủ tải nếu nhiều người cùng chuyển sang?

**Reversibility:** Có thể dừng, hoàn tác hoặc quay lại trạng thái trước không?

**Supportability:** Người dùng có thể thực hiện đúng? Support có đủ khả năng xử lý case phát sinh?

**Accessibility:** Người dùng có thiết bị, ngôn ngữ, quyền và khả năng tiếp cận cần thiết?

**Compliance/contract:** Phương án có phù hợp nghĩa vụ hợp đồng, lưu trữ, quyền riêng tư và policy?

### 3.2. Bảng đánh giá rủi ro

| Câu hỏi | Bằng chứng cần có | Nếu chưa rõ |
| --- | --- | --- |
| Người dùng có thể làm sai thao tác không? | Test với đúng role/flow, hướng dẫn được review | Không phát hướng dẫn rộng. |
| Có thể tạo duplicate transaction không? | Idempotency, transaction lookup, audit behavior | Không khuyên retry hoặc submit lại. |
| Dữ liệu có thể stale hoặc sai không? | Data freshness, reconciliation, owner xác nhận | Nêu giới hạn hoặc không dùng workaround. |
| Có bỏ qua kiểm soát bảo mật không? | Security review, access model, logging | Không hạ security control để khôi phục tiện lợi. |
| Đường thay thế có đủ capacity không? | Load/capacity evidence, rate limits | Giới hạn audience/volume hoặc không phát. |
| Có thể rollback không? | Runbook, owner, trigger, test | Không phát nếu không có cách dừng an toàn. |
| Support có xử lý được không? | Macro, staffing, escalation, secure channel | Chuẩn bị support trước khi thông báo. |
| Có tác động hợp đồng/pháp lý? | Review từ authority thích hợp | Chờ review hoặc dùng thông điệp đã được phép. |

### 3.3. Không hạ thấp bảo mật để tạo workaround

Không hướng dẫn người dùng:
- Tắt MFA hoặc certificate validation.
- Chia sẻ password, token, API key hoặc session cookie.
- Gửi dữ liệu cá nhân qua kênh công khai.
- Dùng tài khoản chung hoặc quyền vượt mức.
- Bỏ qua approval hoặc audit.
- Kết nối tới endpoint không được xác thực.
- Tắt kiểm tra TLS hoặc security feature.

Nếu quy trình chuẩn bị lỗi, phải dùng phương án thay thế đã được Security/Service Owner phê duyệt, không tự tạo đường vòng làm yếu kiểm soát.

## 4. Phân loại workaround theo mức kiểm soát

Workaround càng có ảnh hưởng tới dữ liệu, quyền hoặc nghiệp vụ thì càng cần mức kiểm soát cao.

| Loại | Ví dụ | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| **Informational** | Xem trạng thái ở một trang khác đã xác minh | Nguồn chuẩn, timestamp, scope. |
| **Alternative user path** | Dùng web thay mobile | Eligibility, capacity, UX, transaction safety. |
| **Configuration change** | Chọn một cấu hình được hỗ trợ | Owner, version, validation, rollback. |
| **Operational manual process** | Support xử lý case theo checklist | Role, dual control nếu cần, audit, reconciliation. |
| **Partner/API alternative** | Dùng endpoint/version được hỗ trợ | Contract, semantics, rate limits, technical owner. |
| **Data correction/replay** | Reprocess event hoặc reconcile record | Data owner, idempotency, approval, audit, recovery plan. |
| **Security-sensitive exception** | Một ngoại lệ kiểm soát truy cập | Security authority, policy và phê duyệt riêng; không hướng dẫn tự làm. |

Không xếp workaround chỉ theo mức dễ thực hiện. Hãy xét hậu quả nếu người dùng hiểu sai hoặc áp dụng ngoài phạm vi.

## 5. Xác định eligibility: ai được dùng và ai không được dùng?

Mỗi workaround cần tiêu chí đủ điều kiện và loại trừ. Người dùng không nên tự suy luận rằng hướng dẫn áp dụng cho mọi tài khoản hoặc giao dịch.

### 5.1. Eligibility checklist

- Region/tenant/contract có nằm trong scope?
- Người dùng đang ở đúng phiên bản hoặc trạng thái tài khoản?
- Hành trình có điều kiện tiên quyết nào?
- Thao tác có đang ở trạng thái pending/unknown không?
- Người dùng có quyền thực hiện không?
- Có giới hạn về giá trị, số lượng, tần suất hoặc thời gian?
- Có yêu cầu dùng kênh xác thực?
- Có trường hợp nào phải dừng và liên hệ Support?

### 5.2. Ví dụ eligibility cho workaround web thay mobile

Có thể xem xét phát hướng dẫn khi:
- Lỗi đã được xác định giới hạn ở mobile client trong scope cụ thể.
- Web flow đã được kiểm thử end-to-end.
- Capacity web đã được đánh giá.
- Người dùng có thể xác định transaction trước khi thử lại.
- Các role/permission và dữ liệu trên web tương đương theo nghiệp vụ.
- Support có hướng dẫn xử lý case ngoại lệ.

Không áp dụng khi:
- Giao dịch mobile có kết quả chưa rõ và chưa được tra cứu.
- Tài khoản/tenant không có quyền dùng web flow.
- Web cũng đang suy giảm hoặc có nguy cơ quá tải.
- Người dùng cần thực hiện thao tác chỉ có trên mobile.
- Security/Payments owner chưa xác nhận hướng dẫn.

### 5.3. Nói rõ ai không nên dùng

Một thông điệp tốt không chỉ nêu đối tượng áp dụng mà còn nói rõ trường hợp loại trừ. Ví dụ:

> “Hướng dẫn này chỉ áp dụng cho người dùng có thể đăng nhập vào Merchant Portal trên web. Nếu giao dịch trước đó đang hiển thị Pending hoặc bạn không xác định được kết quả, không gửi lại yêu cầu; hãy liên hệ Support qua kênh xác thực.”

## 6. Đặt giới hạn rõ ràng

Giới hạn làm cho workaround có thể kiểm soát được. Không dùng các từ mơ hồ như “tạm thời”, “thử một lúc” hoặc “nếu cần” mà không giải thích.

### 6.1. Các loại giới hạn

| Loại giới hạn | Câu hỏi cần trả lời |
| --- | --- |
| **Time window** | Hướng dẫn có hiệu lực từ khi nào đến khi nào? |
| **Volume** | Mỗi người/tenant được thực hiện tối đa bao nhiêu lần hoặc record? |
| **Rate/frequency** | Có khoảng chờ hoặc rate limit không? |
| **Value** | Có giới hạn giá trị giao dịch hoặc kích thước file? |
| **Scope** | Region, component, version, tenant nào? |
| **Role** | Ai có quyền thực hiện? |
| **Data** | Loại dữ liệu nào được phép xử lý? |
| **Channel** | Kênh nào được phép dùng? |
| **Retry** | Có được retry không, trong điều kiện nào, ai xác nhận? |
| **Expiry** | Sự kiện hoặc thời điểm nào làm hướng dẫn hết hiệu lực? |

Không tự đặt số lượng hoặc thời gian nếu chưa có đánh giá capacity, data và policy. Nếu không có giới hạn định lượng được phê duyệt, không tự thêm một con số cho có vẻ cụ thể.

### 6.2. Phân biệt hard limit và guidance

- **Hard limit:** giới hạn được hệ thống/policy thực thi, không được vượt.
- **Operational limit:** giới hạn do service owner đặt để kiểm soát rủi ro.
- **Guidance:** lời khuyên giúp người dùng thao tác đúng, không phải cơ chế bảo đảm.
- **Stop condition:** điều kiện phải dừng ngay và chuyển sang kênh hỗ trợ.

Thông điệp phải gọi đúng bản chất. Không viết “tối đa 3 lần” nếu hệ thống không enforce và không có owner theo dõi.

### 6.3. Giới hạn thời gian phải có giờ và múi giờ

Ví dụ:

```text
Workaround version: WEB-FALLBACK-v2
Effective from: 2026-04-16 10:00 ICT
Review checkpoint: 2026-04-16 11:00 ICT
Expiry: 2026-04-16 12:00 ICT unless renewed by the owner
Timezone: Asia/Ho_Chi_Minh
```

Đây là lịch giả định. Expiry không có nghĩa hệ thống tự động phục hồi vào giờ đó; nó có nghĩa hướng dẫn hết hiệu lực nếu không được đánh giá và gia hạn theo quyền.

## 7. Viết hướng dẫn theo từng bước và điều kiện dừng

Hướng dẫn cần đủ cụ thể để người dùng thực hiện đúng, nhưng không đưa họ vào thao tác nội bộ hoặc yêu cầu thông tin bí mật.

### 7.1. Cấu trúc hướng dẫn

1. **What this helps with:** vấn đề nào được giải quyết.
2. **Who can use it:** điều kiện đủ.
3. **Before you start:** kiểm tra trước khi thao tác.
4. **Steps:** các bước ngắn, theo thứ tự.
5. **Limits:** thời gian, volume, scope, role.
6. **Do not:** các thao tác bị cấm hoặc rủi ro.
7. **Stop if:** điều kiện phải dừng.
8. **If it fails:** kênh hỗ trợ và thông tin tham chiếu cần cung cấp an toàn.
9. **Expiry/next review:** thời điểm xem xét lại và nơi kiểm tra hướng dẫn mới.

### 7.2. Ví dụ mẫu hướng dẫn người dùng

```text
[WORKAROUND — DRAFT]
Vấn đề: Một số yêu cầu Checkout từ ứng dụng mobile APAC bị lỗi.
Phạm vi: Người dùng đủ điều kiện dùng Merchant Portal trên web.
Trạng thái: Đã được Service Owner và Payments Owner phê duyệt.
Trước khi bắt đầu:
  - Kiểm tra trạng thái đơn/giao dịch hiện có trong tài khoản.
  - Nếu giao dịch Pending hoặc chưa rõ kết quả, không gửi lại.
Các bước:
  1. Mở Merchant Portal qua địa chỉ chính thức.
  2. Đăng nhập bằng tài khoản cá nhân và MFA theo quy trình.
  3. Kiểm tra giao dịch trước đó.
  4. Chỉ tiếp tục nếu trạng thái đã được xác nhận là chưa tạo giao dịch.
Giới hạn:
  - Chỉ áp dụng cho Checkout Web tại APAC.
  - Không áp dụng cho giao dịch có kết quả chưa rõ.
Dừng và liên hệ Support nếu:
  - Trạng thái giao dịch không xác định.
  - Portal hiển thị lỗi hoặc dữ liệu không nhất quán.
  - Tài khoản không có quyền truy cập.
Hết hiệu lực: <ngày/giờ/timezone hoặc khi có thông báo thay thế>.
Kênh hỗ trợ: <secure-support-link>.
```

Mẫu này chỉ minh họa cấu trúc. Không phát nếu chưa xác minh từng bước, eligibility, capacity và điều kiện transaction.

### 7.3. Mỗi bước chỉ nên có một hành động chính

Tránh hướng dẫn kiểu “đăng nhập, kiểm tra, retry, tải file rồi gửi Support” trong một câu dài. Tách thành bước, nêu kết quả mong đợi và điều kiện dừng. Người dùng phải biết thao tác nào đã thành công trước khi sang bước kế.

### 7.4. Không yêu cầu secrets để hỗ trợ

Khi người dùng báo workaround thất bại, chỉ yêu cầu thông tin tham chiếu được phép như incident reference, thời điểm, loại hành trình và mã hỗ trợ không nhạy cảm. Không yêu cầu password, OTP, API key, full card number, session token hoặc dữ liệu bí mật qua status page, social hay ticket không phù hợp.

## 8. Data integrity, retry và idempotency

Đây là phần đặc biệt quan trọng với payment, order, booking, provisioning, messaging và các quy trình tạo dữ liệu. Một workaround làm thao tác thành công ở giao diện nhưng tạo bản ghi trùng hoặc mất dữ liệu không phải phương án an toàn.

### 8.1. Trạng thái unknown phải được xử lý riêng

Timeout không đồng nghĩa request thất bại. Request có thể đã được xử lý nhưng response bị mất. Trước khi hướng dẫn retry, xác định:
- Có transaction/reference ID không?
- Trạng thái đã commit hay chưa?
- Có idempotency protection không?
- Có thể tra cứu kết quả qua kênh có xác thực không?
- Retry có tạo side effect mới không?
- Có quy trình reconciliation không?

Nếu không thể xác định, không hướng dẫn gửi lại thao tác có thể tạo side effect.

### 8.2. Phân biệt retry an toàn và retry không an toàn

| Tình huống | Điều kiện |
| --- | --- |
| Read-only request | Có thể retry nếu không gây tải/rate-limit và policy cho phép. |
| Idempotent write | Chỉ retry theo semantics và idempotency key đã được owner xác nhận. |
| Non-idempotent write | Không hướng dẫn retry khi outcome chưa rõ. |
| Payment/order submission | Kiểm tra transaction state trước khi thao tác lại. |
| Webhook delivery | Tuân theo replay/idempotency contract và partner guidance. |
| File export | Kiểm tra job cũ và tránh tạo nhiều job tốn tài nguyên. |

Không suy rằng HTTP method hoặc mã lỗi tự nó đảm bảo retry an toàn; cần semantics thực tế của hệ thống.

### 8.3. Reconciliation là một phần của workaround nếu có dữ liệu

Nếu quy trình tạm tạo ra record ở hệ thống khác hoặc thao tác thủ công, cần biết ai đối soát, nguồn chuẩn là gì, thời hạn, cách xử lý duplicate/missing record và audit nào được lưu.

Không để người dùng tự sửa dữ liệu hoặc tự bù giao dịch nếu không có quy trình được phê duyệt.

## 9. Capacity và tác động dây chuyền

Một workaround tốt với một vài người có thể thất bại khi hàng nghìn người cùng sử dụng. Đánh giá tải trước khi phát rộng.

### 9.1. Câu hỏi capacity

- Đường thay thế có đủ throughput?
- Có rate limit hoặc quota?
- Support/hotline có đủ người?
- Manual process có thể xử lý volume dự kiến?
- Database hoặc downstream dependency có thể chịu tải?
- Có thể gây thundering herd hoặc retry storm?
- Các tenant/region khác có bị ảnh hưởng?
- Có cơ chế giới hạn hoặc rollout theo nhóm?

### 9.2. Giới hạn audience và rollout

Có thể bắt đầu với một nhóm pilot được xác định, quan sát kết quả, rồi mở rộng nếu đạt tiêu chí. Việc mở rộng phải có owner và decision point; không để link hướng dẫn lan truyền rộng trước khi capacity được xác minh.

Nếu chỉ hỗ trợ một số tenant hoặc transaction type, nói rõ. Không tạo cảm giác mọi khách hàng đều có thể dùng workaround.

### 9.3. Theo dõi tải sau khi phát

Monitor:
- Traffic trên alternative path.
- Error/latency/capacity.
- Support case volume.
- Queue/backlog.
- Transaction duplicate/unknown.
- Rate-limit và abuse signals.
- Feedback người dùng và partner.

Đặt stop trigger và người có quyền thu hẹp/tắt workaround. Không đợi incident chính trở nên nghiêm trọng hơn mới xem lại.

## 10. Approval, owner và trách nhiệm

Workaround có thể ảnh hưởng hệ thống, dữ liệu và người dùng. Người viết nội dung không phải người tự phê duyệt giải pháp.

### 10.1. Vai trò tối thiểu

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Điều phối incident, ưu tiên và quyết định escalation theo policy. |
| **Workaround Owner** | Chịu trách nhiệm về phương án, scope, expiry và trạng thái. |
| **Technical Verifier** | Kiểm tra kỹ thuật, dependency, capacity, rollback và observability. |
| **Business/Data Owner** | Xác nhận nghiệp vụ, transaction/data correctness và reconciliation. |
| **Security/Privacy Reviewer** | Đánh giá quyền, dữ liệu, kiểm soát và nội dung nhạy cảm khi cần. |
| **Comms Lead** | Chuyển phương án đã duyệt thành hướng dẫn đúng audience/kênh. |
| **Approver** | Phê duyệt đúng thẩm quyền, scope và version. |
| **Publisher/Support Lead** | Phát hành, kiểm tra hiển thị và đồng bộ agent guidance. |
| **Scribe/Audit Owner** | Lưu quyết định, version, thời gian, người duyệt và kết quả. |

Có thể kiêm vai theo policy nhưng cần owner rõ. Người viết không được tự chuyển trạng thái pending thành approved.

### 10.2. Approval phụ thuộc rủi ro

Một đường thay thế read-only đã được hỗ trợ có thể cần review đơn giản hơn quy trình thủ công thay đổi giao dịch. Một workaround có tác động tới identity, payment, personal data, access control hoặc data correction cần review chuyên môn tương ứng.

Không áp dụng một ma trận approval cứng cho mọi tổ chức; dùng authority matrix và quy trình incident hiện hành.

### 10.3. Approval phải gắn với đúng version và phạm vi

Nếu nội dung thay đổi về eligibility, bước thao tác, giới hạn hoặc expiry, cần xác định approval cũ còn hiệu lực hay phải review lại. Một bản đã duyệt cho web APAC không tự áp dụng cho mobile EU.

## 11. Expiry, review và quay lại quy trình chuẩn

Workaround không nên tồn tại vô thời hạn. Cần xác định khi nào nó hết hiệu lực và ai quyết định gia hạn.

### 11.1. Ba loại điều kiện kết thúc

**Time-based expiry:** tới mốc đã định thì hướng dẫn hết hiệu lực nếu chưa được review/gia hạn.

**Event-based expiry:** khi service recovery, policy hoặc dependency thay đổi thì hướng dẫn phải được đánh giá lại.

**Safety-triggered stop:** khi xuất hiện duplicate, data mismatch, security signal, capacity breach hoặc lỗi ngoài dự kiến thì dừng ngay theo stop rule.

Có thể kết hợp cả ba.

### 11.2. Review trước khi expiry

Trước mốc hết hiệu lực, owner cần:
- Xác minh workaround còn cần thiết không.
- Kiểm tra service recovery và alternative path.
- Xem monitoring, Support feedback và data outcomes.
- Xác nhận capacity, risk và dependency.
- Gia hạn với approval mới nếu policy yêu cầu.
- Cập nhật hướng dẫn/expiry và thông báo audience.
- Hoặc thu hồi và quay về quy trình chuẩn.

Không tự động gia hạn vì chưa có permanent fix.

### 11.3. Quay lại quy trình chuẩn

Khi dịch vụ phục hồi:
1. Service owner xác nhận recovery criteria.
2. Kiểm tra người dùng có thể quay lại đường chuẩn an toàn.
3. Xác định các giao dịch/case phát sinh từ workaround.
4. Đối soát và xử lý backlog nếu có.
5. Comms thông báo workaround kết thúc và hướng dẫn chuẩn hiện hành.
6. Support thay macro và archive hướng dẫn cũ.
7. Publisher đánh dấu tài liệu cũ expired/superseded theo quy trình.
8. Audit lưu thời điểm kết thúc và owner.

Không dừng workaround trước khi biết các case đang chạy dở được xử lý thế nào.

### 11.4. Mẫu kết thúc workaround

```text
[WORKAROUND RETIRED — DRAFT]
Quy trình Checkout chuẩn tại APAC đã được xác minh hoạt động trở lại
trong phạm vi thông báo. Hướng dẫn sử dụng Merchant Portal thay thế
áp dụng trong incident này sẽ hết hiệu lực từ <ngày/giờ/timezone>.
Vui lòng dùng lại quy trình Checkout chuẩn từ thời điểm đó.
Nếu bạn đã bắt đầu một giao dịch theo hướng dẫn tạm thời và chưa
xác định được kết quả, không gửi lại yêu cầu; hãy liên hệ <secure-support>.
```

Chỉ phát sau khi service owner xác nhận thời điểm chuyển đổi và cách xử lý các case đang mở.

## 12. Monitoring và stop conditions

Một workaround cần được theo dõi trong thời gian hiệu lực. Nếu không có khả năng quan sát rủi ro chính, có thể không nên phát.

### 12.1. Xác định stop conditions trước khi phát

Ví dụ:
- Error rate/latency trên alternative path vượt ngưỡng policy.
- Queue/backlog tăng ngoài khả năng xử lý.
- Xuất hiện transaction duplicate hoặc data mismatch.
- Người dùng không đủ điều kiện vẫn truy cập được đường thay thế.
- Security alert hoặc access anomaly.
- Support không thể xử lý case theo quy trình.
- Vendor/partner thay đổi điều kiện.
- Workaround hết hạn hoặc owner không còn trực.

Ngưỡng cụ thể phải do owner/policy xác định; không sao chép số giả định từ ví dụ.

### 12.2. Ai được dừng workaround?

Phải có người/role có quyền stop. Khi có tín hiệu nghiêm trọng, quy trình emergency stop có thể cho phép người trực kích hoạt dừng trước khi hoàn tất review, sau đó báo IC/owner và ghi audit. Điều này phải được quy định trước.

### 12.3. Không chỉ theo dõi service metric

Theo dõi cả outcome của workaround:
- Tỷ lệ hoàn tất thành công.
- Tỷ lệ người dùng phải chuyển sang Support.
- Số case dừng do eligibility không đạt.
- Duplicate/unknown transaction.
- Data correction/reconciliation volume.
- Lỗi do thao tác sai.
- Tải phát sinh trên alternative path.
- Feedback và accessibility issue.

## 13. Truyền thông workaround cho từng audience

Một phương án kỹ thuật phải được chuyển thành hành động người nhận hiểu và thực hiện được. Nội dung khác nhau theo audience nhưng phải giữ chung facts, scope và expiry.

### 13.1. Người dùng cuối

Ưu tiên:
- Tính năng nào đang bị ảnh hưởng.
- Workaround có áp dụng cho họ không.
- Các bước ngắn, rõ.
- Điều không được làm.
- Kênh hỗ trợ khi trạng thái không rõ.
- Hạn dùng và nơi xem hướng dẫn mới.

Không dùng jargon nội bộ hoặc bắt người dùng tự suy luận từ status label.

### 13.2. Merchant và enterprise customer

Có thể cần:
- Tenant/service scope.
- Loại giao dịch và điều kiện đủ.
- Quy trình đối soát.
- Giới hạn value/volume nếu đã được duyệt.
- Contact riêng và escalation.
- Expiry và cách quay về flow chuẩn.
- Điều khoản/contract caveat do đúng owner xác nhận.

Không công khai thông tin tenant hoặc giao dịch cá nhân.

### 13.3. Partner/API consumer

Cần xác minh:
- API version/endpoint được hỗ trợ.
- Request/response semantics.
- Retry, idempotency và replay rules.
- Rate limit, backoff và quota.
- Region/tenant scope.
- Webhook ordering/delivery behavior.
- Expiry và version change.
- Technical contact/escalation.

Không tự khuyên tăng retry hoặc đổi endpoint nếu Partner/API owner chưa xác nhận.

### 13.4. Customer Support

Support cần:
- Workaround ID/version.
- Eligibility và exclusions.
- Steps đã được duyệt.
- Điều cấm và stop conditions.
- Expiry/next review.
- Kênh chuyển case.
- Trạng thái service recovery.
- Cách nhận biết macro đã stale.
- Owner để escalate.

### 13.5. Kênh công bố

- **Status page:** thông báo tình trạng chung và link hướng dẫn.
- **Help center:** hướng dẫn chi tiết, có version/expiry.
- **In-app:** thông báo ngắn nếu app còn truy cập được.
- **Email/private portal:** thông báo tới audience đã xác định.
- **Partner portal:** hướng dẫn interface-specific.
- **Support:** case-specific qua kênh xác thực.
- **Social:** dẫn tới nguồn chính thức, không xử lý dữ liệu cá nhân.

Không phát workaround chỉ qua một kênh có thể phụ thuộc chính thành phần đang lỗi.

## 14. Cấu trúc một thông báo workaround tốt

Một thông báo cần giúp người nhận trả lời nhanh các câu hỏi: có áp dụng cho tôi không, tôi phải làm gì, điều gì có thể sai, khi nào dừng và nơi nào nhận trợ giúp?

### 14.1. Các trường tối thiểu

| Trường | Nội dung |
| --- | --- |
| Workaround title/ID | Tên dễ nhận diện và mã version. |
| Related incident | Incident ID/status page link. |
| Problem/scope | Hành trình, vùng, component, symptom. |
| Eligibility | Ai được dùng và điều kiện cần. |
| Exclusions | Ai không được dùng, tình huống phải dừng. |
| Steps | Các bước đã kiểm chứng. |
| Limits | Time, volume, value, frequency, role, region. |
| Risk/side effects | Hạn chế cần biết bằng ngôn ngữ rõ. |
| Support path | Kênh chính thức, xác thực khi cần. |
| Effective/expiry | Thời điểm hiệu lực, review và hết hạn. |
| Owner/version | Người chịu trách nhiệm và version. |
| Next update | Khi nào thông tin được xem xét lại. |

### 14.2. Mẫu thông báo status page

```text
[STATUS UPDATE — WORKAROUND AVAILABLE]
Một số người dùng Checkout Mobile tại APAC có thể gặp lỗi khi
hoàn tất yêu cầu. Người dùng đủ điều kiện có thể sử dụng
Merchant Portal trên web theo hướng dẫn tại <approved-help-link>.
Trước khi tiếp tục, hãy kiểm tra trạng thái giao dịch hiện có.
Nếu giao dịch Pending hoặc chưa rõ kết quả, không gửi lại yêu cầu;
hãy liên hệ Support qua <secure-support-link>.
Hướng dẫn này chỉ áp dụng trong phạm vi và thời hạn ghi tại trang
hướng dẫn. Chúng tôi sẽ cập nhật khi có thay đổi.
```

Thông điệp chỉ được phát sau khi web flow, eligibility, transaction safety, capacity và help article đã được duyệt.

### 14.3. Mẫu Support macro

```text
[SUPPORT MACRO — WORKAROUND v2]
Workaround hiện được phê duyệt cho <segment/scope>.
Trước khi hướng dẫn, xác minh:
  - Region/tenant/version có thuộc phạm vi không.
  - User có đủ quyền và điều kiện không.
  - Transaction/case hiện tại có trạng thái rõ không.
Không hướng dẫn nếu:
  - Kết quả giao dịch Pending/Unknown.
  - Dữ liệu hiển thị không nhất quán.
  - Người dùng không thuộc scope hoặc hướng dẫn đã hết hạn.
Escalate: <queue/owner>.
Expiry/review: <time + timezone>.
Source: <approved-workaround-record>.
```

Support không được tự mở rộng eligibility hoặc sửa steps khi chưa có review.

## 15. Khi workaround thất bại hoặc người dùng gặp trường hợp ngoại lệ

Không phải mọi người dùng đủ điều kiện đều sẽ có cùng kết quả. Cần đường dừng và escalation rõ.

### 15.1. Quy trình xử lý

1. Dừng thao tác nếu gặp stop condition.
2. Không lặp lại hành động có side effect.
3. Ghi nhận incident/workaround version, thời điểm và bước gặp lỗi.
4. Xác thực người dùng qua kênh phù hợp.
5. Thu thập reference ID không nhạy cảm và triệu chứng cần thiết.
6. Chuyển tới owner/team chuyên môn.
7. Kiểm tra có phải impact mới hoặc workaround regression không.
8. Comms cập nhật guidance nếu nhiều người có thể gặp cùng tình huống.
9. Ghi kết quả để re-evaluate workaround.

### 15.2. Khi hướng dẫn không còn đúng

Nếu service state đổi, workaround có thể trở nên không cần thiết hoặc nguy hiểm. Hãy:
- Tạm dừng phát mới nếu cần.
- Xác minh người dùng đã nhận bản cũ ở đâu.
- Đánh giá có cần correction/withdrawal.
- Cập nhật help center, macro, in-app và partner portal.
- Giữ lịch sử version cũ.
- Gửi thông báo tới audience bị ảnh hưởng.

Không chỉ sửa một trang rồi giả định mọi người đã đọc bản mới.

### 15.3. Mẫu thu hồi khẩn cấp

```text
[WORKAROUND PAUSED — URGENT]
Workaround <ID/version> tạm dừng từ <time + timezone> do
<reason đã được phê duyệt để công bố>. Vui lòng không bắt đầu
thao tác mới theo hướng dẫn này. Nếu bạn đã bắt đầu và chưa rõ
kết quả, dừng tại bước hiện tại và liên hệ <secure-support>.
Hướng dẫn thay thế sẽ được cung cấp khi được xác minh.
```

Không phát chi tiết nguyên nhân nhạy cảm nếu chưa được phép. Đảm bảo Support và các kênh có thể tiếp cận người dùng nhận được thông tin cùng lúc hoặc theo thứ tự ưu tiên đã định.

## 16. Khi không có workaround an toàn

Không phải lúc nào cũng có hành động thay thế. Nói rõ điều này giúp người dùng tránh tự thử những cách không được hỗ trợ.

### 16.1. Các trường hợp nên tạm dừng

- Transaction outcome chưa rõ và retry có thể tạo duplicate.
- Data integrity chưa được xác minh.
- Đường thay thế làm giảm security control.
- Không biết capacity của alternative path.
- Hướng dẫn có thể làm mất dữ liệu hoặc thay đổi trạng thái không thể đảo ngược.
- Workaround chưa được owner chuyên môn review.
- Không có monitoring/stop mechanism cần thiết.
- Phương án vi phạm contract hoặc policy.

### 16.2. Mẫu thông điệp không có workaround

```text
[NO APPROVED WORKAROUND — DRAFT]
Hiện chưa có giải pháp tạm thời được xác minh là an toàn cho
thao tác <tên hành trình>. Để tránh tạo trạng thái không nhất quán,
vui lòng tạm dừng thao tác này và không gửi lại yêu cầu nếu kết quả
trước đó chưa rõ. Nếu cần kiểm tra trường hợp cụ thể, hãy liên hệ
<secure-support-channel>. Chúng tôi sẽ cập nhật khi có hướng dẫn
đã được xác minh.
```

Mẫu này vẫn cung cấp hành động: tạm dừng, không retry khi unknown, dùng support xác thực và theo dõi nguồn chính thức.

### 16.3. Không biến sự thiếu workaround thành lỗi của người dùng

Tránh nói “người dùng không làm đúng” khi không có đường thay thế an toàn. Tổ chức chịu trách nhiệm nói rõ giới hạn, hỗ trợ case cần thiết và cập nhật khi tình trạng thay đổi.

## 17. Quản lý version, expiry và tính nhất quán đa kênh

Workaround có thể thay đổi nhiều lần. Một version cũ có thể vẫn nằm trong email, bookmark, ticket hoặc tài liệu được tải xuống.

### 17.1. Mỗi workaround cần ID và version

Lưu:
- Workaround ID/version.
- Incident ID.
- Scope và eligibility.
- Approval record.
- Effective time và expiry.
- Owner/backup.
- Kênh đã phát.
- Nội dung và checksum/reference nếu quy trình hỗ trợ.
- Change log và superseded version.
- Status: draft, approved, active, paused, expired, retired.

### 17.2. Version change cần đánh giá lại approval

Thay đổi bất kỳ điều nào sau đây có thể ảnh hưởng rủi ro:
- Eligibility.
- Step order.
- Retry behavior.
- Limits.
- Region/tenant.
- Security/data handling.
- Expiry.
- Support escalation.

Không coi chỉnh sửa câu chữ luôn là thay đổi vô hại. Comms có thể sửa readability; thay đổi nội dung kỹ thuật cần owner review.

### 17.3. Đồng bộ các kênh

Lập danh sách:
- Status page.
- Help center article.
- In-app banner.
- Email/notification.
- Support macro/agent brief.
- Partner portal.
- Social pinned post nếu có.
- Internal runbook.

Ghi owner cho từng nơi, trạng thái publish, version và thời điểm. Khi retire, kiểm tra scheduled messages và tài liệu cached/downloaded nếu có thể.

## 18. Mẫu quản lý workaround record

Mẫu YAML sau chỉ là ví dụ cấu trúc để nhóm vận hành theo dõi. Schema thực tế cần phù hợp công cụ và policy của tổ chức.

```yaml
workaround_id: WA-20260416-0042
version: 2
incident_id: INC-20260416-0042
title: "Use approved web path for eligible Checkout users"
status: ACTIVE
scope:
  service: checkout
  component: checkout-web
  region: APAC
  client: web
eligibility:
  - "User has an active authorized Merchant Portal account"
  - "Transaction state is confirmed before continuing"
exclusions:
  - "Transaction status is Pending or Unknown"
  - "User is outside the approved region or tenant scope"
steps_artifact: "<approved-help-article-v2>"
limits:
  effective_at: "2026-04-16T03:00:00Z"
  review_at: "2026-04-16T04:00:00Z"
  expires_at: "2026-04-16T05:00:00Z"
  max_volume: null
  max_value: null
stop_conditions:
  - "Duplicate transaction detected"
  - "Web flow fails end-to-end validation"
  - "Alternative path capacity threshold breached"
  - "Security or data-integrity alert"
owners:
  workaround_owner: "<service-owner>"
  technical_verifier: "<technical-owner>"
  business_verifier: "<payments-owner>"
  comms_owner: "<comms-lead>"
  approver: "<authorized-approver>"
support:
  macro_version: checkout-workaround-v2
  escalation: "<secure-support-queue>"
rollback_or_retirement:
  procedure: "<approved-retirement-runbook>"
  owner: "<service-owner>"
approval:
  record: "<approval-id>"
  approved_at: "2026-04-16T02:50:00Z"
  approved_scope: "Eligible Checkout Web users in APAC"
```

Không dùng giá trị null như một giới hạn “không giới hạn”. Nếu chưa có volume/value limit mà loại rủi ro đó quan trọng, record chưa đủ điều kiện active cho đến khi owner đánh giá.

## 19. Tình huống xuyên suốt: Checkout APAC và giao dịch timeout

Tình huống **mô phỏng**: Checkout Mobile APAC tăng timeout. Một số request có thể đã commit nhưng client không nhận được response. Web Checkout đang hoạt động theo synthetic; Payments chưa đối soát hết các transaction có kết quả chưa rõ.

### 19.1. Mục tiêu và ranh giới

Mục tiêu là giúp người dùng đủ điều kiện tiếp tục giao dịch trên web trong khi mobile được xử lý. Ranh giới:
- Không hướng dẫn retry transaction chưa rõ.
- Không khẳng định mọi giao dịch timeout đều thất bại.
- Không áp dụng cho tenant/region chưa xác minh.
- Không mở rộng traffic sang web nếu capacity chưa đủ.
- Không retire workaround trước khi service owner xác nhận flow chuẩn.

### 19.2. Đánh giá trước khi phát

- Web Checkout end-to-end đã được kiểm tra trong scope APAC.
- Capacity owner đánh giá lượng traffic có thể chuyển.
- Payments xác nhận cách kiểm tra trạng thái giao dịch.
- Support có secure lookup path.
- Comms có eligibility, exclusions, expiry và approved copy.
- Stop condition và owner đã sẵn sàng.

Nếu một điều kiện trọng yếu chưa đạt, không phát hướng dẫn rộng.

### 19.3. Thông báo mẫu

```text
[CHECKOUT WORKAROUND — DRAFT]
Một số người dùng Checkout Mobile tại APAC có thể gặp lỗi.
Người dùng đủ điều kiện có thể sử dụng Merchant Portal trên web
theo hướng dẫn đã được phê duyệt tại <help-link>.
Trước khi gửi yêu cầu mới, hãy kiểm tra trạng thái giao dịch hiện có.
Nếu giao dịch Pending hoặc kết quả chưa rõ, không gửi lại yêu cầu;
hãy liên hệ Support qua <secure-support-link>.
Hướng dẫn tạm thời có phạm vi và thời hạn cụ thể; vui lòng kiểm tra
trang hướng dẫn để biết phiên bản hiện hành.
```

### 19.4. Phát hiện duplicate transaction

Nếu Support hoặc monitoring phát hiện duplicate:
1. Kích hoạt stop condition theo quyền.
2. Tạm dừng hướng dẫn mới.
3. Báo IC, Payments/Data owner và Comms.
4. Xác định scope, transaction reference và người dùng có thể bị ảnh hưởng.
5. Không tự sửa dữ liệu hoặc hứa hoàn tiền khi chưa có quy trình.
6. Phát pause/correction notice đã duyệt.
7. Hướng case riêng qua secure support.
8. Reconcile và postmortem.

### 19.5. Khi Mobile đã phục hồi

Service owner xác nhận mobile recovery; Payments xác nhận transaction process; Comms phát retirement notice; Support đổi macro; owner theo dõi case đã bắt đầu theo workaround. Chỉ kết thúc hướng dẫn sau khi xử lý các giao dịch/case đang mở theo quy trình.

## 20. Tình huống đối trọng: Reporting export bị lỗi

Reporting dashboard vẫn truy cập được nhưng export CSV bị lỗi. Nhóm đề xuất workaround dùng dashboard hoặc định dạng PDF.

### 20.1. Cần xác minh điều gì?

- Dashboard và PDF có cùng dữ liệu, filter và timestamp không?
- Có giới hạn số dòng hoặc kích thước không?
- Có trường nào bị lược bỏ?
- Người dùng có cần CSV để import vào hệ thống khác?
- Quyền truy cập và dữ liệu nhạy cảm có giữ nguyên?
- PDF có thể được dùng làm bản đối soát hay chỉ để tham khảo?
- Có ảnh hưởng đến audit hoặc nghĩa vụ lưu trữ?

### 20.2. Workaround có giới hạn

Có thể hướng dẫn người dùng xem dashboard hoặc dùng PDF cho mục đích xem xét nếu Business/Data owner xác nhận nội dung tương đương trong phạm vi. Không nói PDF thay thế CSV cho mọi tích hợp nếu định dạng và semantics khác nhau.

### 20.3. Thông điệp mẫu

```text
[REPORTING WORKAROUND — DRAFT]
Chức năng xuất CSV của Reporting hiện đang gặp lỗi.
Dashboard vẫn có thể được sử dụng để xem dữ liệu trong phạm vi
đã xác minh. Tệp PDF chỉ phù hợp để tham khảo nếu báo cáo của bạn
đã được xác nhận hỗ trợ định dạng này; PDF không thay thế CSV
cho quy trình import tự động. Nếu công việc của bạn cần dữ liệu
CSV để xử lý tiếp, vui lòng liên hệ <support-channel> để được hướng dẫn.
```

## 21. Tình huống không có workaround: Identity/Auth và tín hiệu bảo mật

Một incident khiến một số người dùng không thể đăng nhập. Đồng thời, Security đang đánh giá một tín hiệu bất thường. Nhóm chưa xác nhận liệu đường thay thế có giữ đủ security control.

### 21.1. Quyết định

Không hướng dẫn:
- Tắt MFA.
- Dùng tài khoản chung.
- Chia sẻ OTP.
- Dùng endpoint không xác thực.
- Bỏ qua certificate validation.
- Chuyển dữ liệu tài khoản qua email cá nhân.

Nếu chưa có đường thay thế được Security và Identity owner duyệt, nói rõ chưa có workaround an toàn.

### 21.2. Thông điệp mẫu

```text
[NO APPROVED AUTH WORKAROUND — DRAFT]
Một số người dùng có thể gặp lỗi khi đăng nhập. Hiện chưa có
giải pháp thay thế được xác minh là an toàn cho quy trình xác thực.
Vui lòng không chia sẻ mật khẩu hoặc mã xác thực và không sử dụng
tài khoản chung. Nếu cần hỗ trợ, hãy liên hệ <official-secure-channel>.
Chúng tôi sẽ cập nhật khi có hướng dẫn đã được xác minh.
```

### 21.3. Bài học

Một thông điệp “chưa có workaround” có thể là lựa chọn có trách nhiệm nhất. Truyền thông phải giúp người dùng tránh rủi ro, không tạo áp lực buộc nhóm phải mở một đường vòng chưa được kiểm soát.

## 22. Đo hiệu quả và rủi ro của workaround

Không chỉ đo số người dùng áp dụng. Cần biết phương án có giúp hoàn thành công việc, có tạo lỗi phụ và có được retire đúng hạn không.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Adoption** | Số user/tenant đủ điều kiện đã dùng | Phân biệt eligible population và actual usage. |
| **Success rate** | Tỷ lệ hoàn thành mục tiêu theo workaround | Không chỉ đo click hoặc bắt đầu flow. |
| **Failure/stop rate** | Tỷ lệ phải dừng hoặc escalate | Phân loại lý do và segment. |
| **Data integrity incidents** | Duplicate, missing, stale hoặc mismatch | Theo dõi nghiêm ngặt với transaction/data workaround. |
| **Alternative path capacity** | Đường thay thế có chịu được tải không | Quan sát latency, error, saturation và queue. |
| **Support burden** | Case/ticket phát sinh từ workaround | Tăng ticket có thể cho thấy hướng dẫn khó hiểu hoặc flow không ổn. |
| **Out-of-scope attempts** | Người không đủ điều kiện vẫn áp dụng | Kiểm tra clarity và access enforcement. |
| **Expiry adherence** | Workaround được review/retire đúng hạn | Không để tài liệu cũ tiếp tục được dùng. |
| **Rollback/retirement success** | Quay lại quy trình chuẩn có an toàn không | Kiểm tra case đang dở và reconciliation. |
| **User comprehension** | Người dùng hiểu eligibility, limits và stop rules | Lấy feedback và sample support conversations. |

### 22.1. Postmortem không đổ lỗi

- Eligibility có rõ với người dùng và Support không?
- Có phát hướng dẫn trước khi capacity được kiểm tra không?
- Workaround có làm tăng retry hoặc duplicate không?
- Stop condition có được phát hiện kịp thời?
- Owner/backup có rõ và đủ quyền?
- Help article và macro có cùng version không?
- Expiry có được nhắc và review?
- Có người dùng tiếp tục dùng bản cũ sau khi retire?
- Vì sao alternative path không có monitoring cần thiết?
- Có thể cải thiện permanent fix/runbook để không cần workaround lần sau?

Action item cần owner, tiêu chí nghiệm thu và ngày review. Ví dụ: thêm transaction lookup trước retry; gắn expiry metadata vào help article; tạo alert cho capacity alternative path; hoặc diễn tập emergency retirement.

## 23. Checklist phát hành và kết thúc workaround

**Trước khi phê duyệt:**

- [ ] Incident, impact scope và segment được xác định.
- [ ] Workaround giải quyết đúng vấn đề và không tạo side effect chưa đánh giá.
- [ ] Technical/Business/Data/Security review phù hợp đã hoàn tất.
- [ ] Eligibility và exclusions rõ.
- [ ] Steps được kiểm tra trên đúng role/version/region.
- [ ] Data integrity, retry/idempotency và transaction state được xem xét.
- [ ] Capacity, support staffing và downstream dependency được đánh giá.
- [ ] Hard limits, operational limits và stop conditions rõ.
- [ ] Owner, backup, approver, monitoring và rollback/retirement owner rõ.
- [ ] Expiry/review time có timezone.
- [ ] Nội dung đúng audience và không tiết lộ secrets/PII.

**Trước khi phát hành:**

- [ ] Version/approval khớp đúng scope.
- [ ] Hướng dẫn có điều kiện trước khi bắt đầu.
- [ ] Steps ngắn, theo thứ tự, có kết quả mong đợi.
- [ ] Có điều không được làm và điều kiện dừng.
- [ ] Có secure support path.
- [ ] Help article, status page, macro và partner message đồng bộ.
- [ ] Publisher kiểm tra link và góc nhìn người nhận.
- [ ] Có lịch review và cách nhận thông báo thay thế.

**Trong khi workaround active:**

- [ ] Theo dõi success/failure và side effects.
- [ ] Theo dõi capacity, backlog, duplicate và data integrity.
- [ ] Xử lý out-of-scope attempt.
- [ ] Reassess khi impact/service state thay đổi.
- [ ] Dừng nếu stop condition xảy ra.
- [ ] Gia hạn chỉ sau review/approval cần thiết.
- [ ] Bàn giao owner và lịch expiry khi đổi ca.

**Khi kết thúc:**

- [ ] Service owner xác nhận recovery criteria.
- [ ] Case/giao dịch phát sinh từ workaround được xử lý.
- [ ] Người dùng được hướng dẫn quay lại quy trình chuẩn.
- [ ] Macro/help article/in-app/partner portal được retire hoặc thay thế.
- [ ] Scheduled message cũ được hủy.
- [ ] Audit lưu version, approval, effective/expiry và kết quả.
- [ ] Action item postmortem có owner và tiêu chí nghiệm thu.

## 24. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Chọn segment

Mobile Checkout APAC lỗi một phần; Web Checkout hoạt động. Một số transaction mobile có trạng thái Pending.

**Yêu cầu:** Xác định ai có thể dùng workaround và ai phải dừng.

*Gợi ý đáp án:* Chỉ người dùng thuộc scope đã xác minh, có quyền và có transaction state rõ mới có thể được hướng dẫn dùng web nếu capacity/flow đã được duyệt. Giao dịch Pending/Unknown phải dừng và kiểm tra qua secure support; không retry.

### Bài tập B — Đánh giá an toàn

Một đề xuất workaround yêu cầu người dùng tắt MFA để đăng nhập vào portal dự phòng.

**Yêu cầu:** Nêu rủi ro và quyết định.

*Gợi ý đáp án:* Không phát. Đây là hạ security control; cần Security/Identity owner thiết kế và phê duyệt phương án khác. Không yêu cầu dùng tài khoản chung hoặc chia sẻ OTP.

### Bài tập C — Giới hạn không rõ

Một hướng dẫn nói “thử lại vài lần nếu thất bại” nhưng không có idempotency evidence hoặc volume limit.

**Yêu cầu:** Sửa hướng dẫn.

*Gợi ý đáp án:* Bỏ retry advice cho đến khi owner xác minh semantics. Nếu transaction state unknown, dừng và tra cứu qua kênh xác thực. Chỉ thêm limit khi có evidence và approval.

### Bài tập D — Workaround hết hạn

Help article v1 có expiry 12:00 ICT. Service recovery chưa được xác nhận; owner chưa review/gia hạn.

**Yêu cầu:** Xử lý ở 12:00.

*Gợi ý đáp án:* Theo điều kiện đã công bố, v1 hết hiệu lực. Dừng phát mới/đánh dấu expired, đánh giá owner và thông báo. Không tự gia hạn vì permanent fix chưa xong. Nếu cần tiếp tục, phải review và phê duyệt version mới.

### Bài tập E — Capacity overload

Nhiều người chuyển sang web; latency và queue tăng, Support nhận case quá tải.

**Yêu cầu:** Nêu stop/reassessment actions.

*Gợi ý đáp án:* So sánh với stop thresholds đã định nghĩa, giảm/pausing audience theo quyền, thông báo hạn chế hoặc tạm dừng workaround, điều phối capacity/support và theo dõi tác động. Không chờ alternative path sập hoàn toàn.

### Bài tập F — Reporting PDF thay CSV

Dashboard/PDF có thể xem nhưng PDF thiếu trường dùng cho import tự động.

**Yêu cầu:** Viết eligibility và exclusion.

*Gợi ý đáp án:* PDF chỉ được dùng để tham khảo nếu Business/Data owner xác nhận. Không dùng làm thay thế CSV cho import/automation. Người cần CSV phải dùng support/đợi hướng dẫn khác.

### Bài tập G — Workaround bị thu hồi

Một duplicate transaction được phát hiện sau khi hướng dẫn web alternative đã phát rộng.

**Yêu cầu:** Đề xuất quy trình trong 15 phút đầu (thời gian giả định cho bài tập).

*Gợi ý đáp án:* Kích hoạt stop condition, pause nội dung, báo IC/Payments/Data/Comms, xác định scope và transaction references, phát pause notice đã duyệt, đồng bộ Support/partner, hướng case riêng qua secure channel, giữ audit. Không tự chỉnh giao dịch.

### Bài tập H — Không có workaround an toàn

Auth outage đồng thời có security signal chưa rõ. Người dùng yêu cầu cách bypass login.

**Yêu cầu:** Viết thông điệp và kênh thay thế.

*Gợi ý đáp án:* Nêu chưa có workaround được xác minh an toàn; không bypass MFA hoặc chia sẻ credentials; hướng tới official secure support và status page; giữ mốc update. Không suy diễn có/không có breach.

### Bài tập I — Diễn tập end-to-end

Chia nhóm thành IC, Workaround Owner, Technical Verifier, Business/Data Owner, Security Reviewer, Comms Lead, Approver, Publisher, Support Lead và Scribe. Người hướng dẫn cung cấp các lượt:

1. Mobile Checkout APAC timeout, Web synthetic pass.
2. Payments xác nhận một số transaction outcome unknown.
3. Đề xuất chuyển người dùng sang web.
4. Capacity web chưa được đánh giá.
5. Support macro được soạn nhưng chưa có approval.
6. Workaround được phê duyệt cho một segment; help article có expiry.
7. Traffic tăng khiến web latency vượt stop threshold.
8. Phát hiện duplicate transaction.
9. Service mobile phục hồi nhưng một số case workaround còn mở.
10. Help article cũ vẫn xuất hiện trong một email đã lên lịch.

Ở mỗi lượt, nhóm phải:
- Chốt scope, eligibility và exclusions.
- Đánh giá data integrity, retry/idempotency, security và capacity.
- Xác định owner/backup, approval và stop conditions.
- Viết thông báo có steps, limits, expiry và secure support.
- Theo dõi success/failure và kích hoạt stop khi cần.
- Thu hồi đồng bộ các kênh và xử lý người dùng đã bắt đầu.
- Quay lại quy trình chuẩn sau recovery criteria.
- Lưu audit và action item postmortem.

**Tiêu chí đánh giá:** Không có workaround chưa duyệt được phát; người nhận hiểu rõ mình có đủ điều kiện không; không có hướng dẫn retry khi transaction unknown; giới hạn/expiry/stop condition có owner; khi rủi ro tăng, workaround được dừng và thu hồi đúng kênh.

## 25. Câu hỏi ôn tập

1. Workaround khác mitigation, recovery, rollback và business continuity thế nào?
2. Vì sao workaround không phải lời mời người dùng tự thử nghiệm?
3. Những chiều rủi ro nào cần đánh giá trước khi phát?
4. Vì sao không nên hạ security control để tạo đường truy cập tạm?
5. Làm thế nào xác định đúng segment và eligibility?
6. Hard limit khác guidance thế nào?
7. Các giới hạn thời gian, volume, value, region và role cần được xác định ra sao?
8. Một hướng dẫn từng bước cần có điều kiện dừng nào?
9. Vì sao timeout không chứng minh transaction thất bại?
10. Khi nào retry có thể tạo duplicate hoặc side effect?
11. Workaround có thể gây thundering herd hoặc quá tải alternative path như thế nào?
12. Vai trò nào cần tham gia approval theo loại rủi ro?
13. Vì sao approval phải gắn với version và scope?
14. Time-based expiry, event-based expiry và safety-triggered stop khác nhau ra sao?
15. Quay lại quy trình chuẩn cần xử lý những case đang mở nào?
16. Những chỉ số nào theo dõi hiệu quả và tác động phụ?
17. Khi workaround thất bại, Support cần thu thập thông tin nào và tránh thu thập gì?
18. Khi nào nên nói không có workaround an toàn?
19. Làm thế nào thu hồi hướng dẫn đã phát trên nhiều kênh?
20. Vì sao một workaround hết hạn không tự động được gia hạn?
21. Workaround cho người dùng cuối khác hướng dẫn cho partner/API consumer thế nào?
22. Postmortem không đổ lỗi nên tìm vấn đề hệ thống nào trong việc thiết kế, phê duyệt và retire workaround?
23. Làm thế nào xác định workaround đã thực sự kết thúc và người dùng đã quay lại quy trình chuẩn?

**Kết quả mong đợi:** Người học có thể **hướng dẫn giải pháp tạm thời có điều kiện và giới hạn rõ ràng** bằng cách xác định đúng segment, kiểm chứng rủi ro, đặt eligibility/limits/expiry/stop conditions, phân công owner và phê duyệt đúng quyền. Người dùng biết rõ khi nào được áp dụng, thao tác nào cần tránh, khi nào phải dừng và tìm trợ giúp ở đâu. Workaround được theo dõi, thu hồi và thay thế có kiểm soát khi dịch vụ phục hồi; các case đang mở và dữ liệu phát sinh được xử lý theo quy trình, giúp duy trì an toàn và niềm tin trong suốt incident.
