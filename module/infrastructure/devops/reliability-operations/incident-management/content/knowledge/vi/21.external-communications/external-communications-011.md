# Xử lý đính chính khi thông tin đã công bố không còn chính xác

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Nhận biết khi nào một thông tin đã công bố cần được đính chính, cập nhật, bổ sung hoặc thu hồi; phân biệt lỗi dữ kiện với thay đổi trạng thái tự nhiên trong incident.
2. Đánh giá mức độ nghiêm trọng của thông tin sai dựa trên tác động tới quyết định, hành động, an toàn, dữ liệu, quyền lợi và niềm tin của người nhận.
3. Kích hoạt quy trình correction với tốc độ phù hợp, bao gồm xác minh facts, xác định audience, dừng nội dung sai đang tiếp tục phát và phân công owner.
4. Viết correction rõ ràng: nêu nội dung cũ, nội dung đúng, phạm vi bị ảnh hưởng, thời điểm có hiệu lực, hành động người nhận cần thực hiện và nơi nhận hỗ trợ.
5. Xử lý trường hợp người dùng, Support, Account Manager hoặc partner đã hành động dựa trên thông tin sai; đánh giá hậu quả và chủ động follow-up.
6. Đồng bộ correction trên status page, help center, Support macro, ticket, email, account portal, partner portal, social và các kênh đã phát trước đó.
7. Phân biệt correction công khai với customer-specific correction; bảo vệ privacy, security, contract và dữ liệu bên thứ ba trong quá trình sửa.
8. Quản lý version, timestamp, approval, recipient list, delivery/acknowledgement và audit trail; không xóa dấu vết nội dung cũ.
9. Xử lý correction khi nguyên nhân, phạm vi hoặc số liệu chưa hoàn toàn rõ; công bố điều đã xác minh và nêu giới hạn đúng mức.
10. Diễn tập, đo chất lượng correction và chuyển bài học thành cải tiến quy trình truyền thông sự cố.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **xử lý đính chính khi thông tin đã công bố không còn chính xác**, nhằm giúp người nhận có thông tin đúng để quyết định và hành động an toàn.

> **Nguyên tắc:** Khi một thông tin quan trọng đã sai, hãy sửa sớm, nói rõ điều gì đã thay đổi và chủ động tiếp cận những người có thể đã dựa vào bản cũ. Không âm thầm sửa lịch sử, không đổ lỗi cho người viết và không thay một khẳng định chưa được kiểm chứng bằng một khẳng định chưa được kiểm chứng khác.

Tên dịch vụ, incident ID, khách hàng, mốc giờ, số liệu và tình huống trong bài là **ví dụ giả định phục vụ đào tạo**. Không xem đây là policy, nghĩa vụ pháp lý hoặc SLA mặc định. Thời hạn thông báo, authority, phân loại dữ liệu và quy trình xử lý disclosure thực tế phải theo quy định của tổ chức, hợp đồng và người có thẩm quyền.

---

## 1. Vì sao cần đính chính thông tin đã công bố?

Trong incident, facts thay đổi nhanh. Một thông tin có thể hợp lý tại thời điểm phát hành nhưng sau đó được chứng minh là sai, quá rộng, thiếu điều kiện hoặc không còn phù hợp. Khi đó, người nhận có thể tiếp tục dựa vào bản cũ nếu tổ chức chỉ cập nhật nội dung mới mà không chỉ ra thay đổi.

Ví dụ:
- Status page nói “Checkout đã phục hồi hoàn toàn”, nhưng Mobile vẫn lỗi.
- Support macro khuyên retry, sau đó Payments xác nhận một số giao dịch có thể đã commit.
- Account Manager gửi ETA 15:00, trong khi ETA đó chỉ là target nội bộ chưa được phê duyệt.
- Báo cáo sau sự cố ghi 2.000 khách hàng bị ảnh hưởng, sau đó phát hiện con số là request count chứ không phải unique customer count.
- Một hướng dẫn workaround đã hết hiệu lực nhưng vẫn xuất hiện trong email hoặc saved reply.
- Bản dịch biến “một số request có thể bị ảnh hưởng” thành “tất cả request đều bị lỗi”.

Đính chính kịp thời giúp người nhận sửa quyết định, dừng hành động có rủi ro, hiểu đúng scope và tiếp tục tin tưởng vào nguồn thông tin chính thức.

### 1.1. Correction không phải dấu hiệu của thất bại cá nhân

Trong môi trường incident, thông tin được công bố dựa trên bằng chứng sẵn có tại một thời điểm. Khi evidence mới làm thay đổi kết luận, correction là một phần bình thường của truyền thông có trách nhiệm.

Cần xem:
- Vì sao dữ liệu ban đầu chưa đầy đủ?
- Bằng chứng mới xuất hiện lúc nào?
- Ai nhận ra thông tin cũ không còn đúng?
- Có thể phát hiện sớm hơn bằng kiểm tra nào?
- Những kênh nào đã nhận bản cũ?
- Người nhận có thể đã hành động ra sao?

Không quy mọi correction thành lỗi của một cá nhân. Tập trung vào nguồn dữ liệu, review, ownership, công cụ, workflow và điều kiện ra quyết định.

### 1.2. Không correction cũng là một quyết định có hậu quả

Nếu tổ chức biết thông tin sai nhưng chỉ lặng lẽ thay trang:
- Người đã đọc email cũ vẫn có thể dựa vào nó.
- Agent vẫn có thể dùng macro cũ.
- Khách hàng có thể tiếp tục retry giao dịch.
- Partner có thể replay event sai thời điểm.
- Người nhận báo cáo có thể dùng số liệu cũ trong quyết định kinh doanh.
- Lịch sử công bố trở nên khó truy vết.

Vì vậy, correction cần bao gồm cả **sửa nguồn hiện tại** và **tiếp cận audience đã nhận thông tin sai** theo mức ảnh hưởng.

## 2. Phân biệt correction, update, addendum và withdrawal

Không phải mọi thay đổi đều là correction. Chọn đúng loại thông điệp để tránh làm người đọc hiểu nhầm lịch sử.

| Loại | Khi sử dụng | Cách xử lý |
| --- | --- | --- |
| **Correction** | Nội dung trước đó sai hoặc gây hiểu nhầm trọng yếu | Nêu rõ bản cũ sai ở đâu, thông tin đúng là gì và ai cần hành động. |
| **Update** | Trạng thái thay đổi theo diễn tiến bình thường | Cập nhật state mới, không nhất thiết nói bản trước sai. |
| **Addendum** | Thêm thông tin mới mà không làm sai kết luận trước trong scope lúc phát hành | Bổ sung facts, scope và thời điểm phát hiện mới. |
| **Clarification** | Câu chữ cũ có thể được hiểu rộng hơn ý định hoặc scope | Giải thích phạm vi/cách hiểu chính xác. |
| **Withdrawal** | Nội dung/hướng dẫn không còn được phép sử dụng hoặc có thể gây hại | Gỡ hoặc đánh dấu withdrawn, thông báo không tiếp tục dựa vào nó. |
| **Retraction** | Tổ chức rút lại một claim/kết luận đã công bố vì không còn cơ sở | Nêu rõ claim bị rút, lý do ở mức có thể chia sẻ và điều gì thay thế. |

### 2.1. Correction: dữ kiện trước đó sai

Ví dụ:

- Cũ: “Checkout đã phục hồi trên toàn bộ APAC.”
- Đúng: “Checkout Web APAC đã phục hồi trong scope kiểm tra; Mobile APAC vẫn đang được xác minh.”

Cần nói rõ câu cũ quá rộng và thay bằng scope đúng.

### 2.2. Update: trạng thái đã tiến triển

Ví dụ:
- 10:00: “Mobile đang được xử lý.”
- 10:30: “Mobile đã đạt recovery criteria.”

Nếu câu đầu đúng tại 10:00, đây là update bình thường. Không cần nói “thông tin trước đó sai”.

### 2.3. Addendum: có thêm kết quả điều tra

Ví dụ báo cáo ban đầu ghi root cause chưa xác định. Hai tuần sau, điều tra xác nhận một dependency timeout góp phần gây lỗi. Đây là addendum nếu báo cáo ban đầu đã nói rõ root cause còn mở.

### 2.4. Clarification: scope bị hiểu rộng

Ví dụ: “Web đã phục hồi” bị người nhận hiểu là toàn bộ Checkout. Nếu câu gốc không nói rõ region/client, cần clarification nêu rõ Web APAC và Mobile vẫn còn mở.

### 2.5. Withdrawal: hướng dẫn có thể gây hại

Nếu workaround khuyên retry transaction nhưng sau đó phát hiện trạng thái có thể đã commit, cần pause/withdraw hướng dẫn ngay theo stop authority, sau đó phát correction và hướng dẫn an toàn thay thế.

## 3. Khi nào thông tin cần correction?

Không phải mọi lỗi chính tả hoặc thay đổi nhỏ đều cần thông báo correction rộng. Hãy đánh giá tính trọng yếu dựa trên ảnh hưởng tới người nhận và khả năng họ đã hành động.

### 3.1. Các nhóm trigger

**Sai dữ kiện**
- Sai service, component, region, tenant hoặc customer scope.
- Sai thời gian, timezone, duration hoặc status.
- Sai số liệu impact hoặc cách tính.
- Sai nguyên nhân hoặc mức độ chắc chắn.
- Sai recovery confirmation.

**Sai hướng dẫn**
- Hướng dẫn retry/replay không an toàn.
- Workaround không còn active.
- Người nhận được hướng dẫn dùng đường thay thế ngoài eligibility.
- Kênh hỗ trợ hoặc link sai.
- Thiếu điều kiện dừng hoặc cảnh báo quan trọng.

**Sai kỳ vọng**
- ETA bị trình bày như cam kết.
- Target nội bộ bị công bố như recovery forecast.
- Next update time bị hiểu thành thời gian khôi phục.
- Nói “Resolved” khi scope vẫn ảnh hưởng người dùng.

**Sai audience hoặc disclosure**
- Gửi nhầm tenant/customer.
- Đưa dữ liệu restricted lên public page.
- Chia sẻ report/attachment sai recipient.
- Bản dịch làm thay đổi ý nghĩa hoặc mức certainty.

**Sai trạng thái tài liệu**
- Macro cũ vẫn active.
- Help article đã hết hạn nhưng vẫn được link.
- Email scheduled vẫn chứa thông tin cũ.
- Báo cáo đã phát có kết luận cần sửa.

### 3.2. Kiểm tra materiality

Hỏi:
1. Người nhận có thể đưa ra quyết định khác nếu biết thông tin đúng không?
2. Có thể gây mất dữ liệu, duplicate transaction, security exposure hoặc financial impact không?
3. Có thể khiến người dùng không sử dụng được dịch vụ hoặc dừng một hoạt động cần thiết không?
4. Có thể ảnh hưởng quyền lợi, nghĩa vụ hợp đồng hoặc thông báo bắt buộc không?
5. Thông tin sai có được nhiều người/kênh lặp lại không?
6. Có khả năng recipient đã hành động dựa trên bản cũ?
7. Sai lệch có làm giảm niềm tin hoặc tạo hiểu lầm đáng kể không?

Nếu có tác động đáng kể tới an toàn, dữ liệu, quyền lợi hoặc quyết định, cần correction rõ ràng và nhanh chóng theo authority.

### 3.3. Sai sót nhỏ nhưng lan rộng vẫn có thể trọng yếu

Một timezone sai một giờ có thể làm khách hàng bỏ lỡ maintenance window hoặc deadline. Một link sai có thể đưa nhiều người tới form không an toàn. Đừng chỉ đánh giá độ lớn của lỗi trong một câu; hãy xem phạm vi lan truyền và hậu quả.

## 4. Phân cấp mức độ và tốc độ correction

Correction cần tốc độ tương xứng với rủi ro. Không dùng một SLA tự đặt cho mọi trường hợp; áp dụng incident communication policy và authority matrix của tổ chức.

### 4.1. Ma trận ưu tiên tham khảo

| Mức | Ví dụ | Hành động ưu tiên |
| --- | --- | --- |
| **Critical** | Hướng dẫn có thể gây mất dữ liệu, duplicate payment, security exposure hoặc gửi nhầm dữ liệu nhạy cảm | Dừng/withdraw nội dung sai ngay theo quyền; báo IC và specialist; tiếp cận audience bị ảnh hưởng; theo dõi acknowledgement. |
| **High** | Sai impact, recovery state, ETA hoặc customer scope khiến người nhận có thể ra quyết định sai | Xác minh nhanh; phát correction tới các kênh/recipient liên quan; xử lý case đã hành động. |
| **Moderate** | Thiếu điều kiện, sai link hoặc sai timezone nhưng có ảnh hưởng giới hạn | Sửa nội dung, thông báo cho audience cần biết và kiểm tra channel consistency. |
| **Low** | Lỗi đánh máy không làm thay đổi ý nghĩa, không ảnh hưởng quyết định | Sửa theo editorial process; ghi change log nếu cần, không nhất thiết phát correction rộng. |

Đây là cách phân loại đào tạo. Tổ chức phải dùng severity/materiality model chính thức.

### 4.2. Tách urgency khỏi certainty

Nếu nghi ngờ một hướng dẫn có thể gây hại, có thể pause phát hành hoặc gắn cảnh báo tạm thời trong khi xác minh. Không cần đợi điều tra hoàn tất mới ngăn hành động nguy hiểm khi stop authority cho phép.

Tuy nhiên, thông điệp correction cuối cùng phải phân biệt:
- Điều đã xác minh.
- Điều đang được đánh giá.
- Hành động phòng ngừa tạm thời.
- Khi nào có thông tin tiếp theo.

### 4.3. Không đợi mọi kênh sẵn sàng mới dừng thông tin nguy hiểm

Nếu Support macro sai có thể tạo duplicate transaction, hãy ngăn agent dùng macro đó trước; sau đó đồng bộ status page, account và partner. Trình tự có thể khác nhau theo risk, nhưng phải có owner và audit.

## 5. Xác minh thông tin đúng trước khi correction

Correction sai lần thứ hai có thể làm tình hình tệ hơn. Cần xác minh facts mới và xác định chính xác phần nào của bản cũ cần thay.

### 5.1. Quy trình xác minh

1. Lấy bản nội dung đã công bố, version, thời điểm và audience.
2. Ghi lại claim cần kiểm tra.
3. Tìm source of truth và evidence hiện tại.
4. Xác định scope, timestamp, timezone và limitation.
5. Phân biệt fact, inference, hypothesis và unknown.
6. Hỏi technical/business/data/security owner phù hợp.
7. Xác định nội dung nào chắc chắn sai, nội dung nào chỉ cần làm rõ.
8. Xác định audience, recipient và kênh đã nhận.
9. Chốt hành động cần người nhận thực hiện.
10. Ghi người xác minh, approver và thời điểm.

### 5.2. Claim ledger

| Claim cũ | Evidence mới | Kết luận | Hành động |
| --- | --- | --- | --- |
| “Checkout toàn APAC đã phục hồi” | Mobile synthetic vẫn fail | Sai phạm vi | Correction scope Web-only; Mobile còn mở. |
| “Tất cả giao dịch đều thất bại” | Một số giao dịch đã commit | Sai trạng thái nghiệp vụ | Cảnh báo không retry; reconciliation. |
| “2.000 khách hàng bị ảnh hưởng” | Con số là request count | Sai đơn vị đo | Sửa thành request count; unique users chưa rõ. |
| “Root cause là deployment X” | Chưa chứng minh quan hệ nhân quả | Claim quá chắc | Rút lại root cause; ghi hypothesis. |
| “ETA 15:00” | Đó là internal target | Sai loại mốc | Correction; nêu no reliable ETA/next update. |

### 5.3. Nêu rõ giới hạn bằng chứng

Nếu evidence mới chỉ hỗ trợ một phạm vi:
- “Trong phạm vi log hiện có…”
- “Các kiểm tra đã xác nhận…”
- “Chưa đủ dữ liệu để xác định…”
- “Kết luận này áp dụng cho…”
- “Các segment khác vẫn đang được xác minh.”

Không dùng những câu này để làm yếu một fact đã được xác nhận.

## 6. Đánh giá ai có thể đã hành động dựa trên thông tin cũ

Correction chỉ hoàn tất khi tổ chức xem xét hậu quả đối với người nhận, không chỉ sửa câu chữ.

### 6.1. Những hành động có thể đã xảy ra

- Người dùng retry giao dịch.
- Merchant chuyển sang quy trình thủ công.
- Partner tăng retry/replay hoặc thay đổi cấu hình.
- Enterprise customer thông báo sai cho khách hàng của họ.
- Support đóng ticket hoặc đưa hướng dẫn cũ.
- Account Manager đưa ra cam kết nội bộ/đối ngoại.
- Người nhận báo cáo sử dụng số liệu sai trong quyết định.
- Nhân viên tải hoặc chuyển tiếp file restricted.
- Người dùng bỏ lỡ một bước cần thiết do ETA hoặc recovery notice sai.

### 6.2. Impact assessment

Ghi:
- Ai nhận bản cũ?
- Ai mở/đọc nếu có evidence?
- Ai đã thực hiện hành động?
- Hành động nào có thể đảo ngược?
- Có data/financial/security consequence không?
- Cần hỗ trợ từng trường hợp hay correction chung?
- Có nghĩa vụ escalation/notification riêng không?

Không giả định tất cả recipient đã đọc hoặc đã hành động. Phân biệt confirmed, likely và unknown.

### 6.3. Chủ động follow-up khi có khả năng người nhận đã hành động

Nếu một hướng dẫn sai có thể làm khách hàng retry giao dịch, không chỉ đăng correction lên status page. Cần xác định các case/recipient liên quan và tiếp cận qua kênh phù hợp, phối hợp Payments/Support/Account để kiểm tra hậu quả.

### 6.4. Không yêu cầu người dùng gửi dữ liệu nhạy cảm qua correction channel

Hướng họ tới secure support để tra cứu transaction, account hoặc personal data. Không yêu cầu password, OTP, token, full payment details hoặc dữ liệu nhạy cảm qua social/status page/email không phù hợp.

## 7. Thiết kế một correction rõ ràng

Người đọc không nên phải so sánh hai phiên bản để tự tìm điểm khác nhau. Correction phải tự giải thích điều gì đã sai và điều gì cần làm.

### 7.1. Sáu thành phần

1. **Reference:** incident/report/message ID và version liên quan.
2. **What was incorrect:** nội dung cũ hoặc phần bị hiểu sai.
3. **Correct information:** thông tin đã xác minh, scope và as-of.
4. **Impact:** vì sao thay đổi này quan trọng.
5. **Required action:** người nhận cần làm gì, dừng gì hoặc kiểm tra gì.
6. **Next contact/update:** nơi nhận hỗ trợ và mốc cập nhật tiếp nếu cần.

### 7.2. Nêu rõ bản cũ và bản đúng

Ví dụ:

- Đã công bố: “Checkout đã phục hồi trên toàn APAC.”
- Đính chính: “Thông tin này chưa chính xác về phạm vi. Checkout Web APAC đã phục hồi trong scope kiểm tra; Checkout Mobile APAC vẫn đang được xác minh.”

Cách viết này giúp người đã đọc bản cũ nhận ra correction liên quan trực tiếp tới họ.

### 7.3. Không dùng câu xin lỗi thay cho thông tin

“Chúng tôi xin lỗi vì sự bất tiện” không trả lời:
- Thông tin nào sai?
- Thông tin đúng là gì?
- Người nhận cần hành động gì?
- Có cần kiểm tra một giao dịch hoặc case không?

Có thể xin lỗi, nhưng phải đi kèm correction cụ thể.

### 7.4. Không viết correction như một update bình thường

Nếu bản cũ sai trọng yếu, tránh chỉ viết “Checkout hiện đang phục hồi một phần” mà không nói câu “đã phục hồi hoàn toàn” trước đó là sai. Người đọc có thể không nhận ra cần bỏ qua thông tin cũ.

## 8. Quy trình correction end-to-end

### 8.1. Quy trình mười bước

1. **Detect:** nhận ra claim sai từ monitoring, verifier, customer report, Support hoặc audit.
2. **Contain:** pause/withdraw nội dung có thể gây hại; dừng scheduled messages/macro nếu có quyền.
3. **Classify:** đánh giá materiality, urgency, privacy/security/contract impact.
4. **Verify:** technical/business/data owner xác nhận facts đúng.
5. **Map recipients:** xác định channel, audience và người đã nhận bản cũ.
6. **Assess action impact:** xác định người nhận có thể đã hành động và cần follow-up gì.
7. **Draft:** soạn correction theo từng audience, nêu cũ/đúng/impact/action.
8. **Approve:** lấy approval phù hợp, dùng emergency path nếu policy cho phép.
9. **Publish and reach:** sửa nguồn, phát correction, liên hệ recipient và thu ACK.
10. **Reconcile and learn:** kiểm tra mọi kênh, lưu audit, xử lý case và cải tiến workflow.

### 8.2. Sơ đồ luồng

```mermaid
flowchart TD
    A["Detect incorrect published information"] --> B["Assess materiality and urgency"]
    B --> C{"Could the old message cause harm?"}
    C -->|Yes| D["Pause or withdraw unsafe content"]
    C -->|No| E["Verify corrected facts"]
    D --> E
    E --> F["Map channels and recipients"]
    F --> G["Assess actions taken from old message"]
    G --> H["Draft audience-specific correction"]
    H --> I["Review and approve"]
    I --> J["Publish and contact recipients"]
    J --> K["Verify delivery, visibility and ACK"]
    K --> L["Reconcile stale copies and open cases"]
    L --> M["Audit and post-incident learning"]
```

### 8.3. Emergency correction path

Với thông tin có thể gây nguy hiểm, tổ chức có thể có fast path:
- Người có stop authority tạm dừng nội dung.
- Thông báo IC/Comms và specialist.
- Phát cảnh báo ngắn đã được phê duyệt trước hoặc dùng mẫu emergency correction.
- Xác minh facts và phát bản correction đầy đủ.
- Ghi lại quyết định, người kích hoạt, timestamp và phạm vi.
- Review sau sự kiện.

Fast path không có nghĩa bỏ qua authority; nó là một quy trình authority đã được định nghĩa trước.

## 9. Xác định các kênh và recipient cần correction

Một thông tin có thể đã lan qua nhiều kênh hơn bản gốc. Không chỉ sửa nơi đầu tiên phát hành.

### 9.1. Channel inventory

| Kênh | Ví dụ nội dung cũ | Hành động correction |
| --- | --- | --- |
| Public status page | Impact/status/ETA | Gắn correction/update rõ và giữ history. |
| Help center | Workaround/FAQ | Sửa version, đánh dấu cũ superseded, kiểm tra link. |
| Support macro | Do/don't, ETA, scope | Disable/retire macro cũ, phát agent delta và ACK. |
| Ticket/email | Câu trả lời cá nhân | Follow-up tới recipient bị ảnh hưởng. |
| Account portal/email | Tenant-specific statement | Account owner xác định recipients và gửi correction. |
| Partner portal/API advisory | Retry/replay/interface guidance | Partner owner gửi technical correction. |
| Social/community | Public claim/link | Reply/correction tại nơi thông tin cũ xuất hiện. |
| Scheduled notification | Message chưa phát | Hủy hoặc thay nội dung trước khi gửi. |
| Translation/localized page | Bản dịch sai nghĩa | Sửa tất cả locale và kiểm tra ngược. |
| Downloaded report/attachment | PDF/CSV/report version cũ | Phát bản corrected và chỉ rõ version thay thế. |

### 9.2. Recipient mapping

Ghi:
- Recipient hoặc group.
- Kênh nhận.
- Nội dung/version đã nhận.
- Thời điểm gửi/delivery.
- Quyền tiếp cận.
- Mức độ bị ảnh hưởng.
- Có cần proactive follow-up không.
- Owner và trạng thái acknowledgement.

Không đưa recipient list chứa PII vào public incident record.

### 9.3. Sửa bản gốc và bản sao

Một số kênh có thể chỉnh sửa nội dung hiển thị; một số chỉ cho đăng message mới. Email đã gửi không thể thu hồi chắc chắn. Ticket, chat và downloaded attachment có thể còn bản cũ.

Hãy chọn biện pháp theo khả năng:
- Chỉnh nội dung hiện tại và gắn notice correction.
- Phát reply/update nối với message cũ.
- Đánh dấu file cũ superseded.
- Hủy scheduled send.
- Liên hệ trực tiếp recipient.
- Cập nhật macro/knowledge base và xác nhận agent đã nhận.

### 9.4. Không xóa lịch sử để làm như chưa từng có sai sót

Giữ bản cũ theo retention policy và liên kết tới bản correction. Người đọc cần biết version nào đã được phát, version nào thay thế và khi nào.

## 10. Correction trên status page

Status page thường là nguồn công khai nên correction cần dễ nhìn, đúng component và không làm sai lịch sử incident.

### 10.1. Các trường cần có

- Incident reference.
- Component/region/scope.
- Thời điểm correction.
- Nội dung cũ bị đính chính.
- Facts đúng và as-of.
- Hướng dẫn người dùng nếu có.
- Next update.
- Link tới nguồn chính thức.

### 10.2. Mẫu status page correction

```text
[CORRECTION — INCIDENT UPDATE]
Trong cập nhật lúc <time/timezone>, chúng tôi đã mô tả Checkout
đã phục hồi trên toàn APAC. Thông tin này chưa chính xác về phạm vi.
Các kiểm tra hiện xác nhận Checkout Web tại APAC đã phục hồi;
Checkout Mobile tại APAC vẫn đang được xác minh.
Nếu giao dịch đang Pending hoặc chưa rõ kết quả, vui lòng không
gửi lại yêu cầu và liên hệ <secure-support-link>.
Chúng tôi sẽ cập nhật tiếp vào <next-update/timezone>.
```

Mẫu chỉ được dùng khi Web/Mobile facts đã xác minh. Không ghi tenant detail trên trang công khai.

### 10.3. Gắn correction vào incident history

Nếu nền tảng hỗ trợ, dùng nhãn Correction/Clarification và liên kết với update cũ. Không chỉ thay status hiện tại vì người dùng có thể đã đọc nội dung cũ qua notification hoặc RSS.

## 11. Correction cho Customer Support

Support là nơi thông tin sai có thể tiếp tục được lặp lại qua nhiều agent, ticket và ca trực.

### 11.1. Hành động của Support Lead

- Pause macro cũ nếu có rủi ro.
- Xác nhận macro/brief mới và version.
- Gửi delta tới queue/shift.
- Nêu rõ câu cũ không còn được dùng.
- Cập nhật do/don't, eligibility và escalation.
- Xác định ticket đã nhận guidance sai.
- Yêu cầu agent ACK hoặc hoàn thành briefing theo quy trình.
- Kiểm tra sample conversation để xác nhận thay đổi được áp dụng.

### 11.2. Mẫu Support correction brief

```text
[SUPPORT CORRECTION — ACTION REQUIRED]
Incident: <ID>
Old guidance: "Retry the Checkout request if it times out."
Correction: Không retry nếu transaction status là Pending hoặc Unknown.
Reason: Một số request có thể đã được xử lý dù client không nhận response.
Required agent action:
  1. Dừng sử dụng macro <old-version>.
  2. Dùng macro <new-version>.
  3. Xác thực người dùng và tra cứu qua công cụ được cấp quyền.
  4. Escalate trường hợp chưa rõ tới <Payments queue>.
Affected tickets: <scope/reference list in approved system>
Owner: <Support Lead>
ACK by: <time/shift>
```

Không đặt transaction identifiers hoặc personal data trong brief gửi rộng nếu không cần thiết. Dùng reference trong hệ thống có quyền.

### 11.3. Follow-up với người đã nhận hướng dẫn sai

Nếu ticket đã khuyên retry, Support Lead phối hợp Payments xác định case nào có thể bị ảnh hưởng. Liên hệ người dùng qua kênh xác thực, giải thích bước cần thực hiện và hỗ trợ kiểm tra. Không chỉ sửa macro rồi bỏ các ticket đã gửi.

## 12. Correction cho Account Management và enterprise customers

Account Manager có thể đã gửi email, báo cáo hoặc lời nói trong cuộc họp dựa trên thông tin cũ. Correction cần chủ động, cá nhân hóa theo customer scope và giữ đúng authority.

### 12.1. Account Lead cần xác minh

- Khách hàng nào đã nhận thông tin?
- Tenant nào thực sự thuộc scope?
- Contact có quyền nhận correction?
- Có ai đã chuyển tiếp nội dung cho stakeholders?
- Có quyết định kinh doanh nào đã dựa vào thông tin?
- Có nghĩa vụ hợp đồng/notification?
- Có cam kết ETA, credit hoặc remediation nào đã được nêu?
- Ai duyệt correction và ai gửi?

### 12.2. Mẫu account correction

```text
[CORRECTION — CUSTOMER UPDATE]
Trong email lúc <date/time/timezone>, chúng tôi đã thông báo
Checkout đã phục hồi trên toàn bộ phạm vi APAC. Cách diễn đạt đó
chưa chính xác. Các bằng chứng hiện tại xác nhận Checkout Web
cho phạm vi <tenant/scope đã được phép chia sẻ> đã phục hồi;
Checkout Mobile vẫn đang được xác minh.
Vui lòng không gửi lại giao dịch có trạng thái Pending hoặc Unknown.
Đầu mối của quý khách sẽ phối hợp với Payments/Support qua kênh
được xác thực để kiểm tra các trường hợp liên quan.
Chúng tôi xin lỗi vì thông tin chưa chính xác và sẽ cập nhật
tiến độ tiếp theo vào <time/timezone>.
```

Chỉ đưa tenant scope sau khi mapping và quyền chia sẻ được xác nhận. Không dùng mẫu chung cho nhiều customer nếu có dữ liệu riêng.

### 12.3. Khi customer đã hành động

Nếu khách hàng đã thông báo cho lãnh đạo, thay đổi vận hành hoặc xử lý giao dịch dựa trên bản cũ:
- Hỏi rõ hành động nào đã xảy ra.
- Xác định có cần đảo ngược hoặc hỗ trợ không.
- Giao owner cho từng follow-up.
- Cung cấp correction có thể chuyển tiếp.
- Nêu mốc cập nhật và contact.
- Ghi nhận feedback cho postmortem.

Không yêu cầu khách hàng tự chịu trách nhiệm vì đã tin thông tin chính thức.

## 13. Correction cho partner/API consumers

Một sai sót về API, retry, replay hoặc event delivery có thể tạo tác động kỹ thuật dây chuyền.

### 13.1. Xác minh semantics trước khi correction

- Endpoint/API version.
- HTTP status và error semantics.
- Idempotency behavior.
- Retry/backoff/rate limit.
- Webhook ordering và delivery guarantee.
- Queue/backlog scope.
- Partner tenant/credential scope.
- Data consistency/reconciliation.
- Version của technical advisory.

Không thay hướng dẫn retry chỉ dựa trên một mã lỗi hoặc giả định chung.

### 13.2. Mẫu partner technical correction

```text
[PARTNER ADVISORY CORRECTION]
Trong advisory <ID/version>, chúng tôi đã hướng dẫn retry các request
có timeout. Hướng dẫn này không áp dụng cho request có outcome chưa rõ.
Vui lòng tạm dừng retry/replay cho các reference chưa xác minh và
thực hiện lookup theo quy trình <approved-reference>.
Các request read-only và các request đã được xác nhận idempotent
được xử lý theo semantics hiện hành trong tài liệu <version/link>.
Technical owner: <partner/API owner>
Next update: <time/timezone>
```

Không gửi credential, token hoặc dữ liệu partner khác trong advisory.

### 13.3. Partner đã triển khai thay đổi dựa trên hướng dẫn cũ

Xác định:
- Partner đã thay đổi config hay retry policy chưa?
- Có backlog/duplicate phát sinh không?
- Có cần rollback config?
- Ai hỗ trợ kiểm tra?
- Có thể dùng một advisory mới để các bên cùng đối chiếu không?

Technical correction cần có owner và kênh escalation hai chiều.

## 14. Correction cho báo cáo sau sự cố

Báo cáo sau sự cố có thể đã được tải xuống, dùng trong review nội bộ của khách hàng hoặc đưa vào hồ sơ audit. Sửa báo cáo cần quản lý version và recipient.

### 14.1. Correction hay addendum?

- Nếu con số ban đầu sai do nhầm request count với unique users: correction.
- Nếu report ghi root cause chưa xác định, sau đó có kết luận mới: addendum.
- Nếu report nêu tenant A nhưng thực tế là tenant B: correction và đánh giá disclosure/privacy.
- Nếu action item đã hoàn thành sau ngày phát hành: addendum/status update, không sửa âm thầm lịch sử.
- Nếu report chứa thông tin restricted gửi nhầm: xử lý disclosure incident theo policy, không chỉ phát bản mới.

### 14.2. Mẫu report correction notice

```text
[POST-INCIDENT REPORT CORRECTION]
Report: <report ID>
Previous version: <v1>
Corrected version: <v2>
Trong bản v1, số liệu <metric> được mô tả là <old statement>.
Sau khi kiểm tra lại phương pháp đo, con số này thực tế là
<correct statement and unit>. Số unique customers, nếu có,
được báo cáo riêng theo dữ liệu đã xác minh.
Các phần khác của báo cáo <không thay đổi / được liệt kê trong change log>.
Vui lòng sử dụng bản v2 thay cho v1.
```

Nếu có recipients đã sử dụng số liệu cũ trong quyết định, chủ động đánh giá và thông báo cho họ.

## 15. Ngôn ngữ correction: thẳng thắn, cụ thể và không phòng thủ

Correction cần ngắn đủ để người nhận nhận ra thay đổi, nhưng đủ chi tiết để hành động đúng.

### 15.1. Cấu trúc câu

- “Trong cập nhật lúc…, chúng tôi đã nói…”
- “Thông tin đó chưa chính xác vì…”
- “Thông tin đã xác minh hiện tại là…”
- “Điều này áp dụng cho…”
- “Nếu bạn đã…, hãy…”
- “Đầu mối hỗ trợ là…”
- “Thông tin tiếp theo sẽ có vào…”

### 15.2. Cách diễn đạt nên tránh

- “Có một chút nhầm lẫn.”
- “Một số thông tin có thể chưa hoàn toàn chính xác.”
- “Nếu bạn hiểu nhầm thì chúng tôi xin lỗi.”
- “Thông tin đã được cập nhật.”
- “Vui lòng tham khảo trang mới nhất.”

Các câu này không xác định điều gì sai hoặc người nhận cần làm gì.

### 15.3. Nhận trách nhiệm về nội dung đã phát

Dùng ngôi chủ thể rõ ràng: “Chúng tôi đã công bố…”, “Thông tin này chưa chính xác…”, “Chúng tôi đính chính…”. Không đổ lỗi cho người nhận, Support agent hoặc “hệ thống tự động” như một cách né trách nhiệm.

### 15.4. Xin lỗi đúng mức

Khi thông tin sai gây ảnh hưởng, lời xin lỗi có thể phù hợp. Hãy đặt sau hoặc cùng với correction cụ thể, không thay thế hành động khắc phục.

## 16. Correction khi chưa có đủ facts mới

Đôi khi biết bản cũ sai nhưng chưa biết kết luận đúng. Không nên đợi đến khi có toàn bộ root cause mới cảnh báo người nhận.

### 16.1. Tạm thời rút lại claim

Ví dụ:
- Bản cũ: “Không có giao dịch nào bị ảnh hưởng.”
- Phát hiện mới: dữ liệu đối soát chưa đầy đủ.
- Facts hiện tại: chưa thể xác nhận số giao dịch bị ảnh hưởng.

Thông điệp nên rút lại claim cũ và nói rõ phạm vi chưa biết. Không thay bằng con số ước đoán nếu chưa có phương pháp.

### 16.2. Mẫu correction chưa có kết luận thay thế

```text
[CORRECTION — INVESTIGATION CONTINUES]
Trong cập nhật trước, chúng tôi đã nói chưa có giao dịch nào bị ảnh hưởng.
Thông tin này hiện không còn đủ cơ sở vì quá trình đối soát chưa bao phủ
toàn bộ các giao dịch trong phạm vi incident. Hiện chúng tôi chưa thể
xác nhận số lượng hoặc trạng thái cuối cùng của tất cả giao dịch liên quan.
Vui lòng không gửi lại yêu cầu có trạng thái Pending/Unknown.
Chúng tôi sẽ cập nhật sau checkpoint đối soát tiếp theo vào <time/timezone>.
```

### 16.3. Không biến uncertainty thành im lặng

Có thể nói chưa biết, miễn là nói rõ điều chưa biết, lý do, biện pháp xác minh, owner và next update. Người nhận cần biết claim cũ không còn đáng tin.

## 17. Privacy, security, legal và contract trong correction

Một correction có thể làm lộ thêm dữ liệu hoặc vô tình xác nhận một kết luận nhạy cảm. Việc sửa phải giữ đúng audience và quyền.

### 17.1. Correction về disclosure sai

Nếu thông tin restricted hoặc personal data đã được công bố nhầm:
- Kích hoạt quy trình Security/Privacy/Legal incident theo policy.
- Hạn chế access hoặc thu hồi link nếu có thể.
- Xác định nội dung, recipient, thời gian và phạm vi.
- Giữ audit trail.
- Đánh giá nghĩa vụ thông báo.
- Phát correction/notification theo authority.
- Không tự kết luận rằng thu hồi link đã xóa bản người nhận tải.

### 17.2. Không lặp lại dữ liệu nhạy cảm trong correction công khai

Khi sửa một post chứa PII, không trích lại PII trong correction. Dùng incident/report reference, mô tả loại thông tin ở mức phù hợp và hướng người bị ảnh hưởng tới kênh xác thực.

### 17.3. Không công bố thêm security detail để chứng minh bản cũ sai

Nếu một claim security sai, correction nên đưa kết luận được Security authority duyệt. Không công bố exploit path, indicator hoặc chi tiết điều tra chỉ để giải thích.

### 17.4. Nghĩa vụ hợp đồng và notification

Account/Legal/Compliance owner xác định:
- Ai phải được thông báo.
- Thời hạn và kênh.
- Nội dung tối thiểu.
- Quyền nhận phụ lục.
- Yêu cầu lưu giữ và xác nhận.
- Có cần thông báo cơ quan hoặc bên thứ ba hay không.

Không dùng một status page correction để thay thế notification chuyên biệt nếu policy/hợp đồng yêu cầu kênh khác.

## 18. Approval, ownership và RACI cho correction

Correction cần owner rõ từ lúc phát hiện đến khi mọi kênh được reconcile.

### 18.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander | Đánh giá incident state, ưu tiên và kích hoạt escalation. |
| Fact owner/verifier | Xác minh claim đúng, scope, evidence và limitation. |
| Comms Lead | Điều phối correction, message variants và consistency. |
| Channel owner | Dừng/sửa/phát nội dung trên kênh của mình. |
| Support Lead | Retire macro sai, brief agent và follow-up ticket. |
| Account Lead | Xác định customer recipients, gửi correction và quản lý commitments. |
| Partner/API owner | Xác minh semantics và gửi technical correction. |
| Security/Privacy/Legal | Review các disclosure/obligation thuộc chuyên môn. |
| Approver | Duyệt đúng authority và audience. |
| Scribe/Audit owner | Lưu claim, evidence, version, approval, recipients và outcome. |

### 18.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | IC | Verifier | Comms | Channel owner | Support/Account | Approver | Scribe |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Đánh giá materiality | A | C | R | C | C | I | I |
| Xác minh facts đúng | C | A/R | C | I | C | I | C |
| Pause nội dung nguy hiểm | A | C | R | R | R | I | I |
| Soạn correction | C | C | A/R | C | R theo audience | C | I |
| Review privacy/security | I | C | C | I | C | A theo authority | I |
| Publish/distribute | I | I | A | R | R theo channel | C/approve | I |
| Recipient follow-up | I | C | C | I | A/R | C | I |
| Channel reconciliation | C | I | A | R | R | I | C |
| Audit và postmortem | C | C | C | I | C | I | A/R |

RACI là mẫu. Mỗi hoạt động thực tế phải có một A rõ ràng và authority phù hợp.

### 18.3. Approval theo risk

Một correction nhỏ về timezone có thể theo editorial approval. Một correction về transaction retry, security, data exposure hoặc contractual impact cần specialist/authority phù hợp. Không để tốc độ trở thành lý do bỏ qua quyền phê duyệt đã quy định.

## 19. Version, audit và correction register

Một correction cần liên kết được bản cũ, bản mới, nguồn facts và audience đã nhận.

### 19.1. Các trường cần lưu

- Correction ID.
- Incident/report/message ID.
- Previous version và corrected version.
- Claim cũ.
- Claim đúng.
- Reason/category.
- Materiality/urgency.
- Evidence/source và as-of.
- Fact owner/verifier.
- Approver và approval time.
- Audience/channel/recipient groups.
- Pause/withdraw action.
- Published/sent/delivered/acknowledged time.
- Recipient action impact.
- Follow-up owner/status.
- Change log và closure evidence.

### 19.2. Ví dụ correction register

```yaml
correction_id: COR-20260416-0042-01
incident_id: INC-20260416-0042
target:
  channel: public_status_page
  message_id: UPDATE-04
  previous_version: 4
  corrected_version: 5
category: SCOPE_ERROR
materiality: HIGH
claim:
  previous: "Checkout recovered across APAC"
  corrected: "Checkout Web APAC recovered; Mobile remains under validation"
evidence:
  as_of: "2026-04-16T03:20:00Z"
  sources:
    - "Web end-to-end validation"
    - "Mobile synthetic test"
owners:
  verifier: "<service-owner>"
  comms: "<comms-lead>"
  approver: "<authorized-approver>"
actions:
  - "Correct status page history"
  - "Update Support macro"
  - "Notify affected account recipients"
state: IN_PROGRESS
next_review_at: "2026-04-16T03:40:00Z"
```

Mẫu minh họa; dùng schema và access control của tổ chức. Không để dữ liệu cá nhân trong register công khai.

### 19.3. Không ghi đè bản cũ

Giữ bản cũ với nhãn superseded/corrected theo retention policy. Báo cáo audit cần cho biết người nhận đã có thể nhìn thấy version nào và correction được phát lúc nào.

## 20. Đồng bộ đa kênh và kiểm tra hoàn tất

Correction không hoàn tất khi Comms bấm Publish. Cần xác minh từng kênh có bản đúng và recipient cần thiết đã được tiếp cận.

### 20.1. Channel reconciliation checklist

- Status page current message/history.
- Help center/FAQ/workaround article.
- Support macros, saved replies và agent brief.
- Ticket/email đã gửi.
- Account portal và account email.
- Partner portal/API advisory.
- Social/community post.
- In-app banner/push.
- Scheduled notifications.
- Localized pages/translations.
- Downloaded report/attachment.
- Internal runbook/incident brief.

### 20.2. Phân biệt các trạng thái

| State | Ý nghĩa |
| --- | --- |
| Drafted | Đã soạn correction. |
| Verified | Facts đã được xác minh. |
| Approved | Đúng version/audience đã duyệt. |
| Published | Kênh xác nhận đã phát. |
| Visible | Đã kiểm tra nội dung hiển thị. |
| Delivered | Provider xác nhận delivery nếu có. |
| Acknowledged | Owner/recipient xác nhận đã nhận. |
| Actioned | Hành động cần thiết đã được thực hiện. |
| Reconciled | Các kênh và recipients liên quan đã được đối chiếu. |

Không gộp Published, Delivered, Acknowledged và Actioned thành một checkbox.

### 20.3. Khi không thể xác nhận recipient đã đọc

Ghi rõ delivery/ack state. Với correction có rủi ro cao, dùng kênh follow-up phù hợp hoặc escalation theo policy. Không tuyên bố “mọi khách hàng đã được thông báo” nếu chỉ status page đã cập nhật.

### 20.4. Correction closure criteria

Có thể đóng correction khi:
- Claim đúng đã được xác minh và duyệt.
- Nội dung sai đã dừng/được đánh dấu.
- Các kênh cần thiết đã phát bản mới.
- Recipient follow-up theo risk đã hoàn tất hoặc được bàn giao.
- Case phát sinh được xử lý/assign.
- Audit/version evidence lưu đầy đủ.
- Owner chấp nhận phần còn mở và next checkpoint.

## 21. Bản dịch và correction đa ngôn ngữ

Correction có thể được phát bằng nhiều ngôn ngữ. Bản dịch sai có thể tiếp tục lan truyền ngay cả khi source đã đúng.

### 21.1. Kiểm tra các yếu tố dễ đổi nghĩa

- Phủ định: “không retry” không được thành “retry”.
- Certainty: “có thể bị ảnh hưởng” không thành “đã bị ảnh hưởng”.
- Scope: “Web APAC” không thành “toàn bộ APAC”.
- Time: UTC/ICT và ngày tháng.
- Obligation: “ước tính” không thành “cam kết”.
- Status: “Monitoring” không thành “Resolved”.
- Action: điều kiện dừng và eligibility.

### 21.2. Dịch theo version

Mỗi locale cần:
- Source message version.
- Translation version.
- Reviewer.
- Approval.
- Publish time.
- Status hiện tại.
- Link tới correction source.

Khi source thay đổi, đánh giá mọi bản dịch liên quan. Không chỉ sửa ngôn ngữ mặc định.

### 21.3. Mẫu ghi chú bản dịch

```text
Bản dịch này thay thế nội dung <version cũ> và phản ánh correction
đã được xác minh tại <source reference>. Nếu bản dịch trước đã được
chuyển tiếp, vui lòng sử dụng nội dung hiện tại và thông báo lại
cho người nhận theo quy trình của nhóm.
```

## 22. Trường hợp correction đến sau khi người nhận đã ra quyết định

Một correction có thể tới sau khi khách hàng đã thay đổi hoạt động, Support đã đóng case hoặc partner đã triển khai cấu hình.

### 22.1. Quy trình hậu quả

1. Xác định quyết định/hành động dựa trên thông tin cũ.
2. Đánh giá tác động còn có thể đảo ngược không.
3. Xác định người có thẩm quyền hỗ trợ hoặc remediation.
4. Liên hệ recipient qua kênh phù hợp.
5. Cung cấp facts đúng và lựa chọn đã được phê duyệt.
6. Giao owner theo dõi từng case.
7. Ghi kết quả và phản hồi.
8. Escalate nếu có data, financial, security hoặc contractual impact.

### 22.2. Không hứa bồi thường hoặc kết quả nghiệp vụ

Support/Account có thể ghi nhận ảnh hưởng và chuyển đúng owner. Không tự hứa refund, credit, compensation hoặc outcome pháp lý khi chưa được authority phê duyệt.

### 22.3. Mẫu follow-up cá nhân

```text
Chúng tôi liên hệ để đính chính thông tin đã gửi cho quý khách
vào <date/time>. Hướng dẫn trước đó về <nội dung> chưa chính xác
trong trường hợp <scope>. Vui lòng tạm dừng <action cũ> và thực hiện
<action đã được phê duyệt> nếu áp dụng. Chúng tôi muốn xác minh
liệu quý khách đã thực hiện thao tác theo hướng dẫn cũ hay chưa,
để chuyển trường hợp tới nhóm phụ trách qua kênh an toàn.
Đầu mối hỗ trợ: <verified contact>.
```

Không hỏi thông tin nhạy cảm trong email không bảo mật; chuyển lookup sang kênh xác thực.

## 23. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Âm thầm sửa trang | Người đã đọc bản cũ không biết claim đã sai | Gắn correction và giữ history. |
| Chỉ xin lỗi, không nêu điều đúng | Người nhận vẫn không biết phải làm gì | Nêu old claim, corrected fact và action. |
| Đợi root cause hoàn tất mới sửa hướng dẫn nguy hiểm | Người nhận tiếp tục hành động sai | Pause/withdraw theo authority ngay, điều tra tiếp. |
| Gọi mọi thay đổi là correction | Làm người nhận mất niềm tin vào update bình thường | Phân biệt correction/update/addendum. |
| Correction dùng facts chưa xác minh | Tạo lỗi thứ hai | Verifier và evidence trước khi publish. |
| Chỉ sửa status page | Support/Account/partner tiếp tục dùng bản cũ | Channel inventory và reconciliation. |
| Không kiểm tra recipient đã hành động | Hậu quả thực tế không được xử lý | Action impact assessment và proactive follow-up. |
| Đổ lỗi cho agent/khách hàng | Cản trở báo lỗi và học tập | Tập trung vào process, source và controls. |
| Xóa message cũ | Mất audit và recipient context | Giữ history, đánh dấu superseded. |
| Gửi correction quá rộng | Lộ dữ liệu hoặc gây nhiễu | Segment theo audience và recipient. |
| Không sửa bản dịch | Người đọc ngôn ngữ khác vẫn nhận thông tin sai | Locale inventory và version control. |
| Dùng “đã gửi” như “đã nhận” | Đánh giá sai mức reach | Theo dõi sent/delivered/ACK/actioned riêng. |
| Hứa refund/credit để xoa dịu | Cam kết ngoài authority | Chuyển Account/Finance/Legal owner. |
| Không theo dõi scheduled messages | Nội dung sai vẫn được gửi sau correction | Kiểm tra queue và hủy bản cũ. |

## 24. Đo chất lượng correction

Không chỉ đo thời gian sửa nội dung. Cần biết người nhận có được tiếp cận thông tin đúng, có dừng hành động nguy hiểm và các kênh có thực sự nhất quán không.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Time to detect** | Thời gian từ lúc claim sai xuất hiện tới khi được phát hiện | Xem theo loại claim và mức rủi ro. |
| **Time to contain** | Thời gian tới khi nội dung nguy hiểm được pause/withdraw | Không chờ correction hoàn chỉnh nếu cần stop. |
| **Time to correct** | Thời gian từ xác minh tới correction được phát | Đọc cùng approval và risk. |
| **Recipient reach** | Tỷ lệ recipient mục tiêu được tiếp cận | Phân biệt sent, delivered, acknowledged. |
| **Channel reconciliation coverage** | Tỷ lệ kênh liên quan được đối chiếu | Include macro, email, translation, scheduled content. |
| **Action follow-up coverage** | Tỷ lệ case đã hành động dựa trên bản cũ được đánh giá | Không chỉ đo public view. |
| **Repeat correction rate** | Correction lại vì bản sửa cũng sai | Gợi ý vấn đề verification hoặc review. |
| **Stale content exposure** | Người dùng/agent còn thấy bản cũ | Theo dõi saved replies, cache và attachment. |
| **Customer comprehension** | Người nhận hiểu điều gì thay đổi và phải làm gì | Feedback và ticket sampling. |
| **Audit completeness** | Evidence, approval, version, recipients và outcome có đủ | Kiểm tra sample correction. |

### 24.1. Không tạo KPI khuyến khích giấu lỗi

Nếu nhóm bị phạt vì correction count cao, họ có thể tránh đính chính. Nên đánh giá:
- Tốc độ phát hiện và containment.
- Chất lượng evidence.
- Tỷ lệ reach.
- Tác động được giảm.
- Mức minh bạch.
- Học tập và giảm tái diễn.

### 24.2. Câu hỏi postmortem không đổ lỗi

- Claim sai bắt nguồn từ nguồn dữ liệu nào?
- Vì sao review không phát hiện?
- Scope/tenant mapping có rõ?
- Có ai dùng chat hypothesis như fact?
- Macro/email cũ có cơ chế retire không?
- Ai biết correction cần phát và lúc nào?
- Recipient mapping có đầy đủ?
- Có kênh nào không có owner?
- Bản dịch hoặc scheduled message có bị bỏ sót?
- Người nhận đã hành động ra sao?
- Công cụ có lưu version và evidence?
- Fast path có đủ authority nhưng vẫn audit được không?

Action item cần owner, due date và acceptance criteria. Ví dụ: thêm source/version vào macro, tạo cảnh báo khi ETA source cũ, hoặc tự động sinh channel inventory từ incident record.

## 25. Checklist xử lý correction

**Khi phát hiện thông tin sai:**

- [ ] Lưu bản cũ, message ID/version và thời điểm phát.
- [ ] Xác định claim nào sai hoặc gây hiểu nhầm.
- [ ] Đánh giá materiality và urgency.
- [ ] Nếu có nguy cơ, pause/withdraw nội dung theo quyền.
- [ ] Báo IC/Comms và specialist liên quan.

**Trước khi soạn correction:**

- [ ] Facts đúng có source và verifier.
- [ ] Scope/timezone/as-of rõ.
- [ ] Fact, inference, hypothesis và unknown được phân biệt.
- [ ] Audience, channels và recipient groups được xác định.
- [ ] Đánh giá người nhận có thể đã hành động.
- [ ] Required action và support path được duyệt.
- [ ] Privacy/security/contract boundary được giữ.

**Trước khi phát:**

- [ ] Nêu rõ nội dung cũ và thông tin đúng.
- [ ] Giải thích tác động nếu cần.
- [ ] Ngôn ngữ thẳng thắn, không đổ lỗi.
- [ ] Approval đúng authority/version/audience.
- [ ] Status page, Support, Account, partner và translations được phân công.
- [ ] Scheduled messages và macros cũ đã được xử lý.
- [ ] Recipient list và kênh phân phối được kiểm tra.

**Sau khi phát:**

- [ ] Publish/visibility/delivery evidence được lưu.
- [ ] Support/Account/Partner ACK.
- [ ] Kênh cũ được đánh dấu superseded hoặc withdrawn.
- [ ] Người đã hành động được follow-up theo risk.
- [ ] Case có owner và next update.
- [ ] Correction register/audit hoàn chỉnh.
- [ ] Postmortem/action items được tạo khi cần.

## 26. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Sai scope phục hồi

Status page nói “Checkout toàn APAC đã phục hồi”. Sau đó phát hiện Web đã phục hồi nhưng Mobile còn lỗi.

**Yêu cầu:** Viết correction 3–5 câu.

*Gợi ý đáp án:* Nêu rõ câu trước quá rộng; Web APAC đã phục hồi trong scope kiểm tra; Mobile APAC vẫn đang được xác minh; hướng dẫn phù hợp và next update. Giữ history của update cũ.

### Bài tập B — Sai hướng dẫn retry

Support macro khuyên retry mọi timeout. Payments phát hiện một số request có thể đã commit.

**Yêu cầu:** Nêu hành động trong vài phút đầu và correction.

*Gợi ý đáp án:* Pause macro, báo IC/Payments/Support Lead, phát delta không retry Pending/Unknown, xác định ticket đã nhận guidance cũ, follow-up qua secure channel và lưu audit. Không chờ root cause.

### Bài tập C — Sai số liệu impact

Báo cáo ghi 5.000 khách hàng bị ảnh hưởng nhưng thực tế là 5.000 failed requests, chưa có unique customer count.

**Yêu cầu:** Chọn correction hay addendum và viết câu đúng.

*Gợi ý đáp án:* Correction vì đơn vị đo sai. Nêu 5.000 failed requests trong scope/time window; unique customers chưa xác định hoặc đang đối chiếu. Phát version mới tới recipients đã nhận report.

### Bài tập D — ETA là target nội bộ

Account Manager gửi khách hàng “dịch vụ sẽ phục hồi trước 15:00”. Sau đó phát hiện 15:00 là target của nhóm kỹ thuật, không phải ETA được duyệt.

**Yêu cầu:** Viết correction và xác định owner.

*Gợi ý đáp án:* Account Lead/Comms phối hợp verifier xác định trạng thái; correction nêu mốc trước là target nội bộ chưa được xác nhận làm ETA; công bố forecast/no reliable ETA đúng evidence và next update. Không tự hứa mốc thay thế.

### Bài tập E — Sai tenant recipient

Một báo cáo customer-confidential của Tenant A được gửi cho contact Tenant B.

**Yêu cầu:** Xử lý như thế nào?

*Gợi ý đáp án:* Kích hoạt Security/Privacy/Legal process theo policy; xác định recipients, access và nội dung; thu hồi link nếu có thể nhưng giữ audit; đánh giá notification obligations; phát correction/notification theo authority. Không chỉ gửi email “ignore previous”.

### Bài tập F — Bản dịch đảo nghĩa

Bản tiếng Anh ghi “Do not resubmit if status is unknown”; bản dịch tiếng Việt lại ghi “Hãy gửi lại nếu chưa rõ trạng thái”.

**Yêu cầu:** Xác định mức độ và hành động.

*Gợi ý đáp án:* High/Critical tùy transaction risk. Pause bản dịch, sửa mọi kênh/locale, thông báo Support và recipients đã nhận, đánh giá ai đã retry, chuyển Payments lookup và giữ translation version history.

### Bài tập G — Root cause bị khẳng định quá sớm

Public report v1 khẳng định deployment X là root cause. Điều tra mới cho thấy chỉ có correlation, chưa xác định cơ chế.

**Yêu cầu:** Chọn correction hay addendum và diễn đạt.

*Gợi ý đáp án:* Correction vì kết luận cũ vượt evidence. Rút lại claim root cause; nói deployment đang được đánh giá như một hypothesis/contributing factor; nêu điều chưa biết và lịch cập nhật. Giữ v1 và phát corrected version.

### Bài tập H — Diễn tập end-to-end

Chia nhóm thành IC, Fact Verifier, Comms Lead, Support Lead, Account Lead, Partner Owner, Security/Privacy Reviewer, Approver, Publisher và Scribe. Người hướng dẫn đưa các lượt:

1. Status page công bố “Checkout Resolved”.
2. Mobile vẫn lỗi ở một region.
3. Support macro khuyên retry khi timeout.
4. Payments xác nhận một số transaction có thể đã commit.
5. Account Manager đã gửi ETA nội bộ như cam kết.
6. Một customer report dùng request count thành customer count.
7. Bản dịch đảo nghĩa một điều kiện dừng.
8. Email correction đã soạn nhưng recipient list thiếu một enterprise contact.
9. Status page đã sửa nhưng scheduled email cũ vẫn pending.
10. Partner đã bật retry theo advisory cũ.
11. Root cause report cần rút lại một claim.
12. Correction đã phát nhưng một số recipients chưa ACK.

Nhóm phải:
- Phân loại correction/update/addendum/withdrawal.
- Chấm materiality và urgency.
- Pause nội dung nguy hiểm.
- Xác minh facts, scope và evidence.
- Map channels/recipients và hành động đã xảy ra.
- Viết correction theo từng audience.
- Review/approve đúng quyền.
- Phát, kiểm tra visibility/delivery/ACK.
- Xử lý case, partner config và scheduled message.
- Lưu audit và action item postmortem.

**Tiêu chí đánh giá:** Người nhận được cảnh báo kịp thời; correction nói rõ old/new fact; không tạo thêm claim chưa xác minh; kênh cũ được xử lý; recipients có thể đã hành động được follow-up; quyền dữ liệu được giữ; audit đầy đủ.

### Bài tập I — Thiết kế correction register

Tạo một register giả định cho một incident có 4 correction trên status page, 2 macro, 3 account emails và 1 partner advisory.

**Yêu cầu:** Ghi old/new version, claim, evidence, materiality, approver, recipient group, delivery/ACK, action impact và closure criteria.

*Gợi ý đáp án:* Mỗi correction có ID riêng hoặc liên kết cùng incident; không gộp các audience khác nhau thành một trạng thái chung. Kênh nào chưa ACK phải giữ trạng thái pending và có owner.

## 27. Câu hỏi ôn tập

1. Correction khác update, addendum, clarification, withdrawal và retraction thế nào?
2. Những trigger nào cho thấy một claim đã công bố cần correction?
3. Materiality được đánh giá dựa trên những yếu tố nào?
4. Vì sao một lỗi nhỏ nhưng lan rộng vẫn có thể trọng yếu?
5. Khi nào cần pause nội dung trước khi có correction đầy đủ?
6. Làm thế nào xác minh facts đúng và giới hạn evidence?
7. Claim ledger giúp kiểm soát điều gì?
8. Vì sao phải đánh giá người nhận đã hành động dựa trên thông tin cũ?
9. Một correction tốt cần những thành phần nào?
10. Vì sao không nên chỉ xin lỗi hoặc âm thầm sửa trang?
11. Quy trình correction end-to-end gồm những bước nào?
12. Các kênh nào cần kiểm tra ngoài status page?
13. Support Lead cần làm gì khi macro sai đã được dùng?
14. Account Manager xử lý thế nào khi customer đã nhận ETA sai?
15. Partner/API correction cần kiểm tra semantics nào?
16. Khi nào report cần correction thay vì addendum?
17. Những rủi ro privacy/security/legal nào cần xem xét?
18. RACI và authority giúp ngăn lỗi correction như thế nào?
19. Correction register cần lưu trường nào?
20. Sent, Delivered, Acknowledged, Actioned và Reconciled khác nhau thế nào?
21. Bản dịch có thể làm thay đổi điều kiện hoặc certainty ra sao?
22. Khi nào cần proactive follow-up tới recipient?
23. Chỉ số nào đo correction có hiệu quả?
24. Postmortem không đổ lỗi cần tìm nguyên nhân hệ thống nào trong quá trình phát hiện và sửa thông tin sai?

**Kết quả mong đợi:** Người học có thể **xử lý đính chính khi thông tin đã công bố không còn chính xác** bằng cách phát hiện và phân loại sai lệch, xác minh facts, đánh giá mức độ và hậu quả, dừng nội dung có rủi ro, soạn correction rõ ràng cho từng audience, tiếp cận người đã nhận bản cũ, đồng bộ mọi kênh và giữ audit trail. Quy trình correction giúp người nhận có cơ sở hành động đúng, giảm tác động của thông tin sai và cải thiện năng lực truyền thông trong các incident tiếp theo.
