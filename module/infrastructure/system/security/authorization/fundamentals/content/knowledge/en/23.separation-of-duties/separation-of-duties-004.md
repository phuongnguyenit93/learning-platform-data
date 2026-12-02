# Maker-checker: tách người tạo và người kiểm tra/phê duyệt

Một nhân viên tài chính tạo yêu cầu thanh toán 250 triệu đồng, đồng thời có role `finance_approver`. Nếu API chỉ kiểm tra role rồi chấp nhận `POST /payments/P-17/approve`, người đó có thể **tự phê duyệt đề nghị do mình lập**. Đây là lỗ hổng *Separation of Duties* (SoD, phân tách nhiệm vụ): một chủ thể kiểm soát cả việc tạo giao dịch lẫn bước kiểm tra độc lập được thiết kế để ngăn sai sót hoặc gian lận.

Một tình huống khác: Mai là người lập đề nghị, Bình là người duyệt. Sau khi Bình duyệt bản 250 triệu, Mai sửa số tiền thành 900 triệu mà hệ thống vẫn giữ trạng thái “đã duyệt”. Dù người lập và người duyệt từng khác nhau, sự phê duyệt **không còn gắn với nội dung hiện tại**.

**Maker-checker** là cơ chế yêu cầu người **lập/khởi tạo hoặc sửa nội dung trọng yếu (maker)** và người **kiểm tra/phê duyệt (checker)** phải thỏa điều kiện độc lập theo chính sách. Cơ chế này còn được gọi là *four-eyes principle* trong những trường hợp yêu cầu ít nhất hai người thực sự tham gia. Mục tiêu không chỉ là có hai lần bấm nút, mà là bảo đảm **đúng người, đúng hành động, đúng phiên bản dữ liệu, đúng phạm vi và đúng thời điểm**.

Bài học thuộc chương **Separation of duties**, trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học sẽ kết hợp **authentication và authorization**, RBAC, ABAC, quyền theo đối tượng, tenant isolation, policy decision/enforcement, audit và kiểm thử lỗ hổng truy cập để triển khai maker-checker an toàn trên **server**.

## 1. Maker-checker giải quyết vấn đề gì?

Xét vòng đời một yêu cầu mua sắm:

```text
Mai (maker) tạo/sửa đề nghị PR-17
    -> gửi duyệt bản revision=5, amount=250.000.000
Bình (checker) xác minh chứng từ, nội dung và quyền
    -> approve đúng revision=5
Hệ thống mới được chuyển trạng thái/thi hành action được duyệt
```

Mục đích của bước checker độc lập:

- Giảm khả năng một người tự tạo và tự xác nhận giao dịch sai hoặc gian lận.
- Buộc nội dung quan trọng được kiểm tra trước khi phát sinh hậu quả như thanh toán, xuất dữ liệu lớn hoặc cấp quyền quản trị.
- Tạo bằng chứng kiểm toán: **ai lập, ai kiểm tra, bản nào, theo policy nào và kết quả thực thi thế nào**.
- Hạn chế việc role hoặc quyền tác nghiệp quá rộng bị dùng để bỏ qua kiểm soát nghiệp vụ.
- Phân chia trách nhiệm giữa người đề xuất, người phê duyệt và người thực hiện, khi quy trình yêu cầu.

**Maker-checker không bảo đảm chống thông đồng.** Hai người có thể cùng cố ý gian lận; cơ chế này là một lớp giảm rủi ro. Các biện pháp khác như hạn mức, phê duyệt nhiều cấp, phát hiện bất thường, đối soát và giám sát độc lập vẫn có thể cần thiết.

### Không phải mọi hành động đều cần maker-checker

Đọc báo cáo công khai trong phạm vi được cấp thường không cần hai người. Chuyển tiền lớn, hủy giao dịch kế toán, phê duyệt hợp đồng, thay policy authorization, cấp role quản trị hay xuất dữ liệu nhạy cảm có thể cần quy trình này tùy rủi ro.

**Chính sách phải định nghĩa rõ action nào cần checker**. Không dùng một rule chung “mọi POST đều cần duyệt” hoặc “người có role manager được tự bỏ qua duyệt”.

## 2. Những vai trò trong một giao dịch maker-checker

| Vai trò/khái niệm | Trách nhiệm | Điều cần phân biệt |
| --- | --- | --- |
| **Maker / proposer** | Soạn hoặc khởi tạo thay đổi, gửi bản cần duyệt | Không mặc định chỉ là `createdBy` |
| **Material editor** | Thay đổi dữ liệu trọng yếu sau khi tạo | Có thể phải tính là maker của revision mới |
| **Submitter** | Chính thức gửi đề nghị vào quy trình duyệt | Không nhất thiết là người tạo đầu tiên |
| **Checker / reviewer** | Kiểm tra độc lập tính đầy đủ, hợp lệ của nội dung | Review không nhất thiết đồng nghĩa approve cuối |
| **Approver** | Ra quyết định phê duyệt theo hạn mức, phạm vi và quyền | Role approver vẫn phải qua SoD trên request cụ thể |
| **Executor / finalizer** | Thực hiện hậu quả nghiệp vụ sau khi đủ approval | Có thể là service, worker hoặc người khác |
| **Policy owner** | Xác định quy trình, hạn mức, ngoại lệ | Không tự cho phép người này bỏ mọi kiểm tra |
| **Auditor** | Xem bằng chứng quy trình, độc lập đánh giá | Quyền xem audit không tự cho quyền approve |

Ví dụ `createdBy=Mai`, `submittedBy=Lan`, và `lastMaterialEditedBy=Bình`. Nếu chính sách maker-checker chỉ cấm Mai duyệt, Bình có thể tự duyệt chính thay đổi quan trọng do mình thực hiện.

Vì vậy cần xác định **tập maker của đúng phiên bản yêu cầu**:

```text
makerIdentityKeys(revision 5)
  = { người tạo, người submit, người sửa trường trọng yếu }
  theo chính sách đã công bố cho workflow
```

Không nhất thiết mọi hành động nhỏ đều làm người sửa trở thành maker: ví dụ sửa lỗi chính tả ở ghi chú nội bộ có thể không ảnh hưởng số tiền. Nhưng **quy tắc “material change” phải tường minh và có kiểm thử**, không được để client tự tuyên bố `isMaterial=false` để giữ approval cũ.

## 3. Maker-checker và hai kiểu Separation of Duties

### Static Separation of Duties (SSoD)

**Static SoD** đặt ràng buộc lên việc cấp role/quyền hoặc membership, ngăn một người đồng thời mang những role xung đột.

Ví dụ:

```text
User không thể cùng được cấp:
  role payment_creator
  VÀ role payment_approver
trong cùng phạm vi mà chính sách cấm.
```

Ưu điểm: ngăn xung đột ngay từ **provisioning**. Giới hạn: nhiều tổ chức nhỏ cần một người mang cả hai role cho **các giao dịch khác nhau**, nhưng không được tự duyệt giao dịch của mình.

### Dynamic Separation of Duties (DSoD)

**Dynamic SoD** xét quan hệ và lịch sử **trên từng giao dịch hoặc phiên thực thi**. Một user có thể mang cả role maker và approver nhưng:

```text
ALLOW approve(PR-17) khi:
  user có quyền approve trên PR-17
  AND user không là maker của revision cần duyệt
  AND các điều kiện bổ sung đều thỏa.
```

Ví dụ Mai vừa có role creator vừa có role approver. Mai có thể duyệt PR-18 do Lan lập, nhưng **không được duyệt PR-17 do chính Mai lập**.

| Tình huống | SSoD | DSoD |
| --- | --- | --- |
| Một user được cấp cả role maker và checker | Có thể chặn ngay khi gán role | Có thể cho phép nếu policy không cấm toàn cục |
| User vừa tạo vừa duyệt chính yêu cầu | Có thể ngăn gián tiếp nhờ role tách rời | **Chặn trực tiếp** theo transaction/revision |
| User duyệt yêu cầu do người khác tạo | Phụ thuộc role được cấp | Được xét trên transaction cụ thể |
| Kiểm tra lịch sử editor/submitter | Không giải quyết chỉ bằng role | Cần dữ liệu lịch sử đáng tin |
| Quyền thay đổi giữa hai thời điểm | Cần quy trình cấp/thu hồi role | Cần đánh giá lại khi duyệt/thực thi |

Hai cơ chế **có thể kết hợp**: không cấp đồng thời một số role rủi ro cao, **và** luôn kiểm tra người duyệt độc lập với maker trên đúng resource.

## 4. “Hai tài khoản” chưa chắc là “hai người độc lập”

Một lỗi nghiêm trọng là chỉ dùng điều kiện:

```ts
if (request.createdByUserId !== approverUserId) {
  allow();
}
```

Điều này chưa đủ trong những tình huống:

- Cùng người sở hữu hai tài khoản khác nhau.
- Một tài khoản dịch vụ duyệt theo ủy quyền của chính maker.
- Người quản lý đang `act as` người dùng khác.
- Một người duyệt qua cả tài khoản tổ chức và tài khoản hỗ trợ.
- Worker dùng `service-account`, làm cho `actorId != makerId` luôn đúng dù job do maker điều khiển.

Khi rủi ro yêu cầu độc lập giữa **con người thực sự**, cần một định danh hoặc quan hệ có thẩm quyền để nhận biết những tài khoản cùng đại diện cho một người. Tên minh họa: `verifiedHumanKey`, do IAM/identity governance xác minh. Không tự tạo key bằng email, display name hoặc `req.body.humanId` do client khai báo.

### Kiểm tra danh tính thực và chủ thể đại diện

| Thuộc tính | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| `authenticatedPrincipalId` | `user-binh` | Tài khoản/session đã xác thực |
| `verifiedHumanKey` | `human-204` | Danh tính cá nhân theo nguồn đáng tin |
| `actingOnBehalfOfHumanKey` | `human-101` | Người được đại diện trong luồng delegation |
| `tenantMembership` | Tenant A/P-10, active | Scope thực của chủ thể |
| `approvedDelegation` | Grant có target/action/hạn dùng | Cho phép đại diện hay không |
| `makerHumanKeys` | `human-101`, `human-103` | Những người không được làm checker của revision |
| `reviewerHumanKey` | `human-204` | Người đã review độc lập |
| `approverHumanKey` | `human-205` | Người approve |

**Nếu không thể xác minh tính độc lập cần thiết, không được tự coi hai account ID khác nhau là đủ.** Tùy policy, hệ thống cần chặn, đòi xét duyệt thủ công hoặc quy trình ngoại lệ đặc biệt được quản trị.

Cũng không nên tuyên bố chỉ một `verifiedHumanKey` có thể ngăn mọi thông đồng hoặc liên hệ lợi ích. Những kiểm soát về người thân, báo cáo trực tiếp hoặc xung đột lợi ích đòi dữ liệu và quy tắc riêng nếu tổ chức có yêu cầu.

## 5. Maker-checker trong mô hình subject–action–resource–context

Yêu cầu phê duyệt là một quyết định authorization đầy đủ:

```text
authorize(
  subject = checker đã xác thực,
  action = "purchase.approve",
  resource = PR-17 ở revision 5,
  context = makerSet, reviewer, project, tenant,
            hạn mức, trạng thái, phiên, policy
)
-> PERMIT | DENY | INDETERMINATE
```

| Thành phần | Thuộc tính cần tin cậy | Lỗi dễ mắc |
| --- | --- | --- |
| **Subject** | User ID, verified identity, membership, role, hạn mức | Tin role/identity trong body |
| **Action** | `purchase.review`, `purchase.approve`, `payment.execute` | Dùng quyền `purchase.update` cho approve |
| **Resource** | `tenantId`, `projectId`, amount, state, revision, snapshot hash | Approve tài nguyên khác qua ID |
| **Context** | Maker set, reviewer evidence, MFA, approval policy, thời điểm | Tin `isIndependent=true` do client gửi |

Một policy có thể yêu cầu đồng thời:

```text
PERMIT purchase.approve khi:
  authenticated subject có membership active
  AND subject.tenantId == purchase.tenantId
  AND subject có scope đối với purchase.projectId
  AND RBAC/ABAC cho phép purchase.approve
  AND subject nằm trong hạn mức và thỏa step-up nếu cần
  AND purchase.status == reviewed
  AND checker không trùng bất kỳ maker của revision được duyệt
  AND checker khác reviewer trước đó nếu policy bắt buộc
  AND review evidence thuộc đúng purchase/revision/content
  AND revision còn hiệu lực, không bị đổi nội dung sau review
  AND không có deny bắt buộc
```

**RBAC role approver là điều kiện cần nhưng không đủ.** Người đó còn phải có quyền trên **request cụ thể** và độc lập với maker, không được vượt tenant hoặc hạn mức.

### Tenant isolation và quyền theo đối tượng

Một approver của tenant A không thể duyệt PR-88 của tenant B dù cả hai tenant có project ID `P-10`. Trong tenant A, approver chỉ quản lý P-10 cũng không mặc định được duyệt request P-20.

Tenant từ URL/header chỉ là selector. Backend phải nạp **tenant và project thực từ resource**, xác minh membership/authority theo nguồn tin cậy, rồi mới đánh giá maker-checker.

## 6. Workflow minh họa: draft → submitted → reviewed → approved

Một quy trình hai bước kiểm tra:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: submit/revision được đóng băng
    submitted --> reviewed: independent reviewer xác nhận
    submitted --> rejected: reviewer từ chối
    reviewed --> approved: independent approver phê duyệt
    reviewed --> rejected: approver từ chối
    reviewed --> draft: material change, invalidate review
    submitted --> draft: maker sửa nội dung, tạo revision mới
    approved --> execution_pending: đủ điều kiện thi hành
    execution_pending --> executed: commit nghiệp vụ
    execution_pending --> execution_failed: lỗi thi hành
    rejected --> draft: sửa và gửi lại revision mới
```

Đây là **state machine minh họa**, không phải quy định rằng mọi workflow cần cả reviewer và approver. Một quy trình four-eyes đơn giản có thể chỉ gồm maker submit + checker approve. Quy trình phức tạp có thể yêu cầu ba hoặc nhiều approval độc lập.

| State | Ý nghĩa | Action hợp lệ minh họa |
| --- | --- | --- |
| `draft` | Maker đang soạn | `purchase.update`, `purchase.submit` |
| `submitted` | Nội dung được đóng băng, chờ reviewer | `purchase.review`, `purchase.reject` |
| `reviewed` | Có review hợp lệ trên revision hiện tại | `purchase.approve`, `purchase.reject` |
| `approved` | Đã có quyết định phê duyệt cuối | `purchase.execute` theo chính sách riêng |
| `execution_pending` | Chờ xử lý nghiệp vụ | Chỉ executor được ủy quyền thực hiện |
| `executed` | Hậu quả đã commit thành công | Không lặp thi hành nếu cùng giao dịch |
| `rejected` | Đã từ chối | Có thể cho phép sửa và gửi phiên bản mới |
| `execution_failed` | Đã duyệt nhưng thi hành lỗi | Retry/idempotency hoặc quy trình hoàn tác |

**Approved ≠ executed.** Ghi nhận checker đã Permit không có nghĩa thanh toán đã chuyển tiền, role đã được cấp hoặc file đã được phát hành. Audit phải tách **quyết định** khỏi **kết quả nghiệp vụ**.

### PEP không được cho chuyển trạng thái tùy ý

Một request:

```http
PATCH /purchases/PR-17
Content-Type: application/json

{ "status": "approved" }
```

không được tự thay thế action `purchase.approve`. Endpoint cập nhật draft phải có **allowlist field**: không cho client sửa `status`, `approvedBy`, `reviewedBy`, `makerHumanKeys`, `approvalRevision` hay `snapshotHash`.

Không dùng một `UPDATE purchases SET state=:req.body.state` cho mọi role, vì trạng thái workflow là **kết quả của action được phân quyền**, không phải trường input thông thường.

## 7. Approval phải gắn với một snapshot/revision bất biến

Đây là nguyên tắc cốt lõi của maker-checker:

> Người kiểm tra phải phê duyệt **chính nội dung sẽ được thi hành**, không phải một ID mà nội dung có thể đổi tự do sau khi ký duyệt.

Ví dụ:

```text
PR-17 revision 4: amount=250 triệu, recipient=Supplier-A
Bình review revision 4 -> APPROVED_REVIEW

Mai sửa amount=900 triệu, recipient=Supplier-B
PR-17 revision 5
Nếu tiếp tục dùng review revision 4 -> LỖ HỔNG
```

Một approval record nên gắn với:

- `resourceId`, `tenantId` và phạm vi thực của request;
- `revision` hoặc version nội dung được xác định tường minh;
- `snapshotHash` của nội dung cần duyệt, nếu áp dụng;
- `action/stage` cụ thể: `review`, `approve`;
- actor và **verified human identity** đã thực hiện;
- thời điểm, policy version và những điều kiện phê duyệt;
- hiệu lực/expiry của approval và trạng thái bị thu hồi nếu có.

### Revision và hash cần được quản lý như thế nào?

`snapshotHash` là giá trị được server tính từ **biểu diễn chuẩn hóa** của dữ liệu trọng yếu: amount, currency, recipient, line items, scope và những trường policy coi là material. Không chấp nhận hash client gửi như bằng chứng nội dung chưa đổi.

Hash phải gắn với **đúng revision và tenant/resource**; không chỉ hash một chuỗi amount. Cần chuẩn hóa ổn định về thứ tự thuộc tính, kiểu số, đơn vị tiền tệ và encoding để các hệ thống không hiểu khác nhau.

Hash **không thay thế transaction, chữ ký phê duyệt hay phân quyền**. Nếu cả payload và hash đều có thể bị sửa sau khi duyệt bằng một endpoint khác, việc so sánh hash không có giá trị. Bản snapshot/revision phải được bảo vệ bởi cơ chế lưu trữ và workflow.

### Xử lý material change

| Thay đổi sau review | Chính sách minh họa | Vì sao? |
| --- | --- | --- |
| Tăng số tiền từ 250 lên 900 triệu | Revision mới; **invalidate review/approval cũ** | Checker chưa kiểm tra số tiền mới |
| Đổi người nhận hoặc tài khoản đích | Revision mới, review lại | Đổi rủi ro/hậu quả |
| Thêm dòng hàng hóa | Revision mới, review lại | Đổi giá trị nghiệp vụ |
| Đổi tenant/project của request | Quy trình riêng, thường invalidate | Đổi scope, approver có thể không còn quyền |
| Sửa ghi chú chính tả không trọng yếu | Có thể không invalidate nếu policy cho phép | Phải định nghĩa và test rõ |
| Thay approval policy hoặc hạn mức | Có thể cần đánh giá lại khi approve/execute | Chính sách/authority đã thay đổi |

Một cách an toàn là **đóng băng toàn bộ snapshot cần duyệt** từ lúc submit; nếu người dùng muốn sửa nội dung trọng yếu, đưa về draft, tăng revision và xóa hiệu lực các approval cũ theo quy tắc.

## 8. Quyết định maker-checker trong ví dụ mua sắm

Giả định:

- Mai lập PR-17, nội dung 250 triệu, thuộc tenant A/P-10.
- Bình là reviewer của A/P-10, Mai không được review chính yêu cầu.
- Lan là approver của A/P-10 với hạn mức 300 triệu.
- PR-17 đang `submitted` ở revision 5, snapshot hash `H5`.
- Reviewer phải khác maker; approver phải khác maker **và reviewer**.
- Khi mức tiền vượt 100 triệu, approver cần MFA gần đây theo chính sách minh họa.

| Yêu cầu | Điều kiện chi phối | Kết quả |
| --- | --- | --- |
| Bình review PR-17 | Bình khác maker, đúng tenant/project/role | **ALLOW** nếu các điều kiện khác đúng |
| Mai review PR-17 | Mai thuộc maker set | **DENY** |
| Mai approve PR-17 dù có role approver | Mai thuộc maker set | **DENY** |
| Bình approve PR-17 sau khi đã review | Checker hai giai đoạn phải độc lập | **DENY** theo policy ví dụ |
| Lan approve PR-17 sau review Bình | Hạn mức đủ, MFA hợp lệ, khác maker/reviewer | **ALLOW** |
| Approver có hạn mức 100 triệu approve 250 triệu | Vượt hạn mức | **DENY** |
| Lan approve request của tenant B | Sai tenant | **DENY** |
| Lan approve request P-20 ngoài scope | Không có quyền object/project | **DENY** |
| Lan approve revision 5 bằng review revision 4 | Không trùng snapshot/revision | **DENY** |
| Lan approve khi chưa review | Chưa đủ state/evidence | **DENY** |
| Người dùng có `purchase.update` dùng PATCH để đặt `approved` | Không có action approve | **DENY** |
| PDP không tải được lịch sử maker | Thiếu căn cứ SoD bắt buộc | **Không thực thi; fail closed** |

Hạn mức, số bước, tiêu chí MFA và thời gian chỉ là **policy đào tạo**; không nên coi đây là định mức tài chính hoặc quy định pháp lý áp dụng chung.

## 9. Phân loại xung đột: role, bản ghi, người đại diện và lợi ích

Không phải chỉ điều kiện `makerId != checkerId` là đủ cho mọi nghiệp vụ.

| Xung đột | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Role conflict** | Một người được cấp hai role cấm đồng thời | SSoD ở provisioning |
| **Same transaction** | Người tạo tự duyệt request | DSoD trên resource/revision |
| **Material editor** | Checker đã sửa amount của request | Thêm editor vào maker set của revision |
| **Delegation/proxy** | Maker nhờ trợ lý duyệt thay mình | Xác minh người được đại diện và quyền delegation |
| **Same human, different accounts** | Một người có tài khoản thường và tài khoản admin | Identity governance/verified identity key |
| **Same reviewer at multiple stages** | Bình vừa review vừa approve | Chặn nếu policy yêu cầu ba người |
| **Approval limit** | Checker quyền tối đa 100 triệu | ABAC hạn mức và currency |
| **Reporting line/related party** | Người duyệt có xung đột lợi ích | Conflict-of-interest policy riêng nếu cần |
| **Service account** | Worker thay người dùng gửi approval | Actor và delegated human được bảo vệ |
| **Tenant conflict** | Admin A approve tài nguyên B | Tenant isolation tuyệt đối trừ policy chia sẻ riêng |

**Độc lập vai trò** và **độc lập con người** không giống nhau. Một người có hai role khác nhau vẫn là **cùng người**. Và dù hai người khác nhau, nếu cùng thông đồng, maker-checker không tự phát hiện được.

### Một người sửa thay maker có được thành maker?

Nếu Bình được phép sửa trường `amountMinor` sau khi Mai tạo, cần quyết định **Bình có bị xem là material editor và không được approve revision đó không?** Với chính sách maker-checker nghiêm ngặt, câu trả lời thường là có.

Không nên xóa `makerHumanKeys` khi chuyển trạng thái, trừ khi có quy trình tạo revision và xác định lại maker set **theo lịch sử đáng tin**, tránh “rửa” danh tính maker qua submit hộ.

## 10. Kiến trúc: Policy Decision Point và Policy Enforcement Point

Một API `POST /tenants/A/purchases/PR-17/approve` cần đánh giá cả quyền cơ bản và SoD:

```mermaid
sequenceDiagram
    actor C as Checker
    participant PEP as API / PEP
    participant IAM as Membership + identity
    participant DB as Purchase + approvals
    participant PDP as Policy decision
    participant OUT as Audit / outbox
    C->>PEP: POST approve PR-17
    PEP->>IAM: Xác thực, tenant/project, verified human key
    IAM-->>PEP: Actor context đáng tin
    PEP->>DB: Lock request và nạp revision/snapshot/maker/review
    DB-->>PEP: Dữ liệu nhất quán
    PEP->>PDP: subject+action+resource+context
    alt DENY hoặc không đánh giá được
        PDP-->>PEP: DENY / INDETERMINATE
        PEP-->>C: Từ chối/lỗi; không approve
    else PERMIT
        PDP-->>PEP: PERMIT
        PEP->>DB: Conditional state transition
        PEP->>OUT: Ghi audit/outbox trong transaction
        OUT-->>PEP: Thành công
        PEP->>DB: Commit
        DB-->>PEP: Committed
        PEP-->>C: Approved revision hiện tại
    end
```

**PDP** có thể là hàm trong ứng dụng hoặc policy service. **PEP** là điểm thực thi trên server, nơi bảo đảm không có action nghiệp vụ nếu PDP không trả Permit hợp lệ.

Dùng policy chỉ ở frontend không đủ. Người dùng có thể gọi API trực tiếp, GraphQL mutation, RPC, batch, CLI hoặc job nền; mọi đường có thể duyệt hay thi hành phải tuân theo cùng các ranh giới.

### Fail closed khi thiếu dữ kiện

Nếu bảng lịch sử người sửa bị lỗi, service identity không xác minh được người thực, approval evidence không khớp hoặc database timeout, **không thể mặc định maker set rỗng** rồi cho phép.

Có thể phân biệt:

- **DENY:** dữ kiện đầy đủ, policy kết luận không đủ quyền.
- **INDETERMINATE:** không thể đánh giá do thiếu dữ liệu hoặc lỗi.
- **STEP_UP_REQUIRED:** có quyền cơ bản nhưng cần bằng chứng xác thực bổ sung.
- **PERMIT:** tất cả điều kiện và nghĩa vụ đã được xử lý đúng.

Chỉ Permit hợp lệ mới được đi tới thao tác thực. Endpoint có thể trả 403, 409 hoặc 503 tùy nguyên nhân, nhưng không được biến lỗi thành chấp thuận.

## 11. TypeScript: mô hình dữ liệu maker-checker

Để giữ ví dụ đủ chặt, giả định hai bước `review` và `approve`, các điều kiện:

1. Actor active, thuộc đúng tenant/project và có role cho stage.
2. Actor không là maker của revision; nếu đại diện cho người khác, **người được đại diện cũng không là maker**.
3. Review chỉ khi `submitted`, approve chỉ khi `reviewed`.
4. Approve cần review evidence hợp lệ trên **cùng revision và snapshot hash**.
5. Approver khác reviewer nếu policy yêu cầu ba vai trò.
6. Approve trong hạn mức; tiền trên ngưỡng cần MFA mới.
7. Không dùng dữ liệu từ client để tạo marker `verifiedHumanKey`, maker set, approval hash.

### 11.1. Kiểu dữ liệu và role

```ts
type Stage = "review" | "approve";
type Role = "maker" | "reviewer" | "approver";
type RequestState =
  | "draft" | "submitted" | "reviewed" | "approved"
  | "rejected" | "execution_pending" | "executed";

type Actor = {
  principalId: string;
  // IAM xác minh key này tương ứng cùng người thực.
  verifiedHumanKey: string;
  // Không null khi actor đang đại diện cho người khác;
  // cũng phải đến từ delegation đã xác minh.
  actingOnBehalfOfHumanKey: string | null;
  tenantId: string;
  active: boolean;
  projectIds: readonly string[];
  roles: readonly Role[];
  approveLimitMinor: number;
};

type PurchaseRequest = {
  id: string;
  tenantId: string;
  projectId: string;
  state: RequestState;
  amountMinor: number;
  currency: "VND";
  version: number;
  approvalRevision: number;
  snapshotHash: string;
  // Tập người tạo, submit và material editor của revision.
  makerHumanKeys: readonly string[];
};

type VerifiedReview = {
  requestId: string;
  tenantId: string;
  reviewerPrincipalId: string;
  reviewerHumanKey: string;
  approvalRevision: number;
  snapshotHash: string;
  status: "accepted" | "revoked";
};

type VerifiedContext = {
  nowMs: number;
  verifiedMfaAtMs: number | null;
  review: VerifiedReview | null;
};

type Decision =
  | { effect: "PERMIT"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: string }
  | { effect: "INDETERMINATE"; reason: string };

const HIGH_AMOUNT_MINOR = 100_000_000;
const APPROVAL_MFA_MAX_AGE_MS = 5 * 60 * 1000;

const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});

const unknown = (reason: string): Decision => ({
  effect: "INDETERMINATE", reason,
});
```

Số tiền `amountMinor` giả định VND và giá trị an toàn trong giới hạn minh họa. Nếu hỗ trợ nhiều tiền tệ, phải dùng money type/decimal theo quy tắc riêng, hạn mức theo currency và có nguồn tỷ giá đáng tin khi cần quy đổi. **Không áp limit VND lên mọi loại tiền**.

### 11.2. Hàm quyết định thuần

```ts
function authorizeMakerChecker(input: {
  actor: Actor | null;
  request: PurchaseRequest | null;
  stage: Stage;
  context: VerifiedContext;
}): Decision {
  const { actor, request, stage, context } = input;

  if (!actor || !actor.active || !request) {
    return deny("ACTOR_OR_RESOURCE_UNAVAILABLE");
  }
  if (!actor.verifiedHumanKey) {
    return unknown("HUMAN_IDENTITY_UNVERIFIED");
  }
  if (actor.tenantId !== request.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!actor.projectIds.includes(request.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (!Number.isSafeInteger(request.approvalRevision) ||
      request.approvalRevision < 1 ||
      !Number.isSafeInteger(request.version) ||
      request.version < 1 ||
      !Number.isSafeInteger(request.amountMinor) ||
      request.amountMinor < 0 ||
      !request.snapshotHash ||
      request.makerHumanKeys.length === 0) {
    return unknown("TRUSTED_REQUEST_DATA_INCOMPLETE");
  }

  const requiredRole: Role =
    stage === "review" ? "reviewer" : "approver";
  if (!actor.roles.includes(requiredRole)) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Xét cả actor thật và người được đại diện (nếu có).
  const approvalIdentities = [
    actor.verifiedHumanKey,
    actor.actingOnBehalfOfHumanKey,
  ].filter((key): key is string => key !== null);
  const isMaker = approvalIdentities.some((key) =>
    request.makerHumanKeys.includes(key)
  );
  if (isMaker) return deny("SELF_APPROVAL_FORBIDDEN");

  // Chỉ lấy state từ resource có thẩm quyền, không từ HTTP body.
  if (stage === "review") {
    if (request.state !== "submitted") {
      return deny("INVALID_REVIEW_STATE");
    }
    return { effect: "PERMIT", reason: "POLICY_MATCHED" };
  }

  if (request.state !== "reviewed") {
    return deny("INVALID_APPROVAL_STATE");
  }
  const review = context.review;
  if (!review || review.status !== "accepted" ||
      review.requestId !== request.id ||
      review.tenantId !== request.tenantId ||
      review.approvalRevision !== request.approvalRevision ||
      review.snapshotHash !== request.snapshotHash) {
    return deny("REVIEW_NOT_VALID_FOR_REVISION");
  }

  // Chính sách ví dụ yêu cầu reviewer và approver là người khác.
  if (approvalIdentities.includes(review.reviewerHumanKey)) {
    return deny("REVIEWER_CANNOT_APPROVE");
  }
  if (request.makerHumanKeys.includes(review.reviewerHumanKey)) {
    return deny("REVIEWER_IS_MAKER");
  }

  if (!Number.isSafeInteger(actor.approveLimitMinor) ||
      request.amountMinor > actor.approveLimitMinor) {
    return deny("APPROVAL_LIMIT_EXCEEDED");
  }

  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs <= 0) {
    return unknown("TRUSTED_TIME_UNAVAILABLE");
  }
  if (request.amountMinor >= HIGH_AMOUNT_MINOR) {
    const mfaAt = context.verifiedMfaAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > APPROVAL_MFA_MAX_AGE_MS) {
      return {
        effect: "STEP_UP_REQUIRED",
        reason: "RECENT_MFA_REQUIRED",
      };
    }
  }

  return { effect: "PERMIT", reason: "POLICY_MATCHED" };
}
```

**Điểm quan trọng về action:** `purchase.review` và `purchase.approve` là hai action tách biệt; việc user có role approver không cho phép dùng endpoint review để nhảy thẳng sang approved. Policy cũng xét **đúng phiên bản resource** và review của cùng revision.

**Giới hạn của ví dụ:** `Actor`, `VerifiedReview`, `makerHumanKeys`, `verifiedMfaAtMs` và `approvalLimitMinor` phải được lấy từ IAM, DB, policy/approval service đáng tin và kiểm tra runtime. Cái tên `VerifiedContext` hay kiểu TypeScript **không tự xác minh** dữ liệu nếu caller ép kiểu JSON tùy ý. Đặc biệt, khi không thể xác minh người được đại diện, phải từ chối việc dùng luồng delegation; `actingOnBehalfOfHumanKey=null` không có nghĩa proxy đã được chứng minh hợp lệ.

### 11.3. Phân biệt policy kiểm tra và dữ liệu client khai báo

Ví dụ body không đáng tin:

```json
{
  "requestId": "PR-17",
  "action": "purchase.approve",
  "makerHumanKeys": [],
  "isSelfApproval": false,
  "approvalRevision": 5,
  "snapshotHash": "fake-hash",
  "verifiedMfa": true,
  "approveLimitMinor": 9999999999
}
```

Mọi field trên có thể bị sửa. Endpoint phải tự gắn **action thực**, nạp snapshot/maker/review/limit/MFA và membership từ nguồn có thẩm quyền, chỉ chấp nhận những selector/input được thiết kế rõ.

## 12. TypeScript PEP: phê duyệt trong transaction và ghi audit

API minh họa:

```http
POST /tenants/A/projects/P-10/purchases/PR-17/approve
Content-Type: application/json

{ "comment": "Đã kiểm tra chứng từ" }
```

`comment` là input có thể validate, **không phải bằng chứng** đã được approve. PEP sẽ tự xác định action `purchase.approve`, khóa request hiện tại, nạp identity/role/maker/reviewer và chỉ commit nếu policy Permit.

```ts
async function approvePurchaseEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const comment = parseOptionalApprovalComment(request.body.comment);
  if (comment === null) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Resource thật được nạp theo tenant/project từ URL.
      // Cơ chế khóa phải tuân quy ước của mọi state mutation.
      const purchase = await tx.purchases.findForUpdate({
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
        id: request.params.purchaseId,
      });
      if (!purchase) return notFound();

      // Bao gồm verified human key, role, delegated identity, limit.
      const actor = await tx.memberships.loadVerifiedApprover({
        principalId: principal.id,
        tenantId: purchase.tenantId,
        projectId: purchase.projectId,
      });
      if (!actor) return forbidden();

      // Dữ liệu bản được submit, makers và review phải thống nhất.
      const snapshot = await tx.purchases.loadApprovedScopeSnapshot({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });
      if (!snapshot ||
          snapshot.contentHash !== purchase.snapshotHash ||
          snapshot.amountMinor !== purchase.amountMinor) {
        return conflict(); // Không duyệt bản đã bị thay đổi.
      }

      const makerKeys = await tx.makerHistory.loadVerifiedHumanKeys({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });

      const review = await tx.reviews.loadAcceptedForRevision({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
        snapshotHash: purchase.snapshotHash,
      });

      const mfa = await loadTrustedSessionMfa(principal);
      const context: VerifiedContext = {
        nowMs: Date.now(),
        verifiedMfaAtMs: mfa.lastVerifiedAtMs,
        review,
      };

      const decision = authorizeMakerChecker({
        actor,
        request: { ...purchase, makerHumanKeys: makerKeys },
        stage: "approve",
        context,
      });

      if (decision.effect === "DENY") return forbidden();
      if (decision.effect === "INDETERMINATE") {
        return serviceUnavailable();
      }
      if (decision.effect === "STEP_UP_REQUIRED") {
        // Chưa thay đổi trạng thái. Step-up thành công phải
        // gửi request mới, nạp và đánh giá lại toàn bộ policy.
        return await issueStepUpChallenge({
          principalId: principal.id,
          action: "purchase.approve",
          resourceId: purchase.id,
          tenantId: purchase.tenantId,
        });
      }

      // Điều kiện commit gồm state, revision, hash và version.
      const changed = await tx.purchases.approveConditionally({
        tenantId: purchase.tenantId,
        id: purchase.id,
        projectId: purchase.projectId,
        expectedState: "reviewed",
        expectedVersion: purchase.version,
        expectedRevision: purchase.approvalRevision,
        expectedSnapshotHash: purchase.snapshotHash,
        approverUserId: principal.id,
        approverHumanKey: actor.verifiedHumanKey,
      });
      if (changed !== 1) throw new Error("STALE_APPROVAL_STATE");

      const eventId = createEventId();
      await tx.approvals.insert({
        eventId,
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        stage: "approve",
        approvalRevision: purchase.approvalRevision,
        snapshotHash: purchase.snapshotHash,
        actorUserId: principal.id,
        actorHumanKey: actor.verifiedHumanKey,
        comment,
        result: "APPROVED",
      });
      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        action: "purchase.approve",
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
        policyDecision: "PERMIT",
        businessOutcome: "APPROVAL_COMMITTED",
      });
      await tx.outbox.insert({
        eventId,
        type: "purchase.approved",
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });

      return ok({
        requestId: purchase.id,
        state: "approved",
        approvalRevision: purchase.approvalRevision,
      });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed, không báo approved.
  }
}
```

Đây là **pseudocode**, các helper không thuộc API chuẩn của ORM. Một triển khai thực phải bảo đảm:

- `findForUpdate` và các bảng lịch sử/approval được đọc trong phạm vi giao dịch nhất quán; các write trên request phải cùng tuân quy ước khóa hoặc version.
- `loadVerifiedApprover` xác minh danh tính, membership, limit và delegation **từ nguồn có thẩm quyền**, không dựa vào role client khai báo.
- `snapshot.contentHash` được tính/bảo vệ bởi server; snapshot và maker history không thể bị thay đổi tùy ý sau submit.
- `approveConditionally` ràng buộc state, version, revision và hash; **affectedRows phải bằng 1**.
- Review evidence được gắn với revision, đúng checker; approval không tái sử dụng sau material change.
- Chỉ ghi audit/outbox thành công **cùng transaction** khi thao tác approval commit; rollback nếu nghĩa vụ bắt buộc thất bại.
- Nếu user hoàn tất MFA sau khi nhận step-up challenge, **request mới phải tái đánh giá quyền**, không phát hiệu ứng approve ngay từ callback.
- Endpoint này **chỉ phê duyệt**, không tự thực hiện chuyển tiền nếu nghiệp vụ đòi bước executor độc lập.

### Bẫy rollback khi trả giá trị từ transaction

Một số transaction API cho phép callback `return forbidden()` rồi **commit một transaction không có thay đổi**; điều này ổn nếu chưa có write. Nhưng nếu trước đó đã ghi dữ liệu rồi mới Deny, việc `return` có thể commit các write không mong muốn. Cần đặt mọi kiểm tra quan trọng **trước side effect**, hoặc throw/rollback theo semantics ORM thật.

Nếu `audit.insert` sau `approveConditionally` thất bại mà framework không rollback tự động, trạng thái `approved` có thể được lưu mà không có audit. Phải kiểm chứng hành vi transaction bằng integration test, không chỉ đọc code.

## 13. SQL: khóa phiên bản và kiểm tra maker trước commit

Ví dụ mô hình dữ liệu quan hệ:

```text
purchase_requests(
  tenant_id, id, project_id, state,
  amount_minor, currency, content_revision,
  snapshot_hash, version, submitted_by_user_id
)
request_makers(
  tenant_id, request_id, content_revision,
  verified_human_key, source_event_id
)
request_reviews(
  tenant_id, request_id, content_revision,
  snapshot_hash, reviewer_user_id,
  reviewer_human_key, decision, revoked_at
)
project_memberships(
  tenant_id, project_id, user_id, role, active,
  approval_limit_minor
)
approval_events(
  tenant_id, request_id, content_revision,
  snapshot_hash, actor_user_id, actor_human_key,
  stage, decision, event_id
)
```

### Lấy request đúng tenant và project

```sql
-- Tenant được xác minh từ principal/membership, không từ body.
SELECT p.*
FROM purchase_requests AS p
WHERE p.tenant_id = :trustedTenantId
  AND p.project_id = :verifiedProjectId
  AND p.id = :requestId
FOR UPDATE;
```

Câu truy vấn này bảo vệ tenant/project ở mức dữ liệu, **chưa tự chứng minh** người gọi được approve. Phải kiểm tra project membership, action permission, hạn mức, maker history và review evidence.

### Kiểm tra maker set

```sql
-- Liệt kê các danh tính maker của revision được duyệt.
SELECT m.verified_human_key
FROM request_makers AS m
WHERE m.tenant_id = :trustedTenantId
  AND m.request_id = :requestId
  AND m.content_revision = :approvalRevision;
```

Nếu danh sách rỗng do dữ liệu bị thiếu hoặc lỗi lịch sử, **không được coi request chắc chắn không có maker** rồi Permit. Cần bất biến rằng mọi revision được submit có lịch sử maker đáng tin, và policy từ chối khi không thể chứng minh.

### Atomic conditional approve

```sql
-- Pseudocode SQL: các điều kiện subject authority khác
-- đã được PDP kiểm tra trong transaction nhất quán.
UPDATE purchase_requests AS p
SET state = 'approved',
    version = version + 1
WHERE p.tenant_id = :trustedTenantId
  AND p.project_id = :verifiedProjectId
  AND p.id = :requestId
  AND p.state = 'reviewed'
  AND p.content_revision = :expectedRevision
  AND p.snapshot_hash = :expectedSnapshotHash
  AND p.version = :expectedVersion
  AND NOT EXISTS (
    SELECT 1 FROM request_makers AS m
    WHERE m.tenant_id = p.tenant_id
      AND m.request_id = p.id
      AND m.content_revision = p.content_revision
      AND m.verified_human_key = :verifiedApproverHumanKey
  )
  AND EXISTS (
    SELECT 1 FROM request_reviews AS r
    WHERE r.tenant_id = p.tenant_id
      AND r.request_id = p.id
      AND r.content_revision = p.content_revision
      AND r.snapshot_hash = p.snapshot_hash
      AND r.decision = 'accepted'
      AND r.revoked_at IS NULL
      AND r.reviewer_human_key <> :verifiedApproverHumanKey
  )
RETURNING p.id;
```

Query này là một **lớp kiểm tra bổ sung** để tránh approve state/revision cũ; chưa bao gồm toàn bộ actor scope/limit, maker qua delegation hoặc mọi rule SoD. Những điều kiện đó phải được PDP/PEP thực thi đáng tin trong transaction. **Không dùng SQL này như bằng chứng đầy đủ** rằng một người độc lập đã duyệt chỉ vì có row hợp lệ.

Nếu SQL update trả 0 row, không được báo approved hay ghi audit success. Nếu trả trên 1 row, đó là lỗi ràng buộc dữ liệu nghiêm trọng cần rollback.

### Constraint và unique approval

Có thể thêm unique constraint ngăn một stage/revision được approve hai lần, nhưng thiết kế phải tính đến các yêu cầu retry, rejected→resubmitted, multi-approver và hồi tố:

```sql
-- Ví dụ nếu mỗi request/revision chỉ có một approval cuối.
CREATE UNIQUE INDEX uq_final_approval_per_revision
ON approval_events (tenant_id, request_id, content_revision, stage)
WHERE stage = 'approve' AND decision = 'approved';
```

Constraint này ngăn trùng dòng approved cho cùng revision, **không tự bảo đảm maker và checker khác người**. Muốn kiểm tra liên bảng và lịch sử identity có thể cần transaction với PDP hoặc cơ chế dữ liệu bổ sung, không chỉ một CHECK constraint đơn giản.

## 14. Hạn mức và multi-level approvals

Một quy trình có thể cần nhiều người:

```text
<= 100 triệu: reviewer + approver trong dự án
100–500 triệu: reviewer + approver cấp phòng ban
> 500 triệu: reviewer + approver cấp phòng ban + finance director
Tất cả phải tuân SoD và tenant/object scope.
```

Các ngưỡng này chỉ là **ví dụ minh họa**, không phải quy định áp dụng chung.

### N approval không đồng nghĩa N người độc lập

Không đủ nếu database có ba dòng `APPROVED` nhưng cả ba do **một người dùng ba tài khoản** hoặc dùng ba role khác nhau thực hiện. Đối với chính sách “3 người độc lập”, cần kiểm tra **số danh tính con người khác nhau** đã được xác minh và sự độc lập với maker theo điều kiện quy định.

Ví dụ:

```text
required approvers = 2 people
makerHumanKeys = {human-101}
reviewHumanKey = human-202
approvalRecords = [
  {humanKey: human-303, stage: approve},
  {humanKey: human-303, stage: approve_again}
]

=> Mới có 1 người approve thực, không phải 2.
```

### Ai được đếm là đủ quorum?

Cần định nghĩa rõ:

- Có yêu cầu người approve thứ hai **khác reviewer** không?
- Có cần một người ở role finance và một người ở role compliance không?
- Có cấm hai approver từ cùng nhóm báo cáo trực tiếp không?
- Có yêu cầu approval của người đang active tại thời điểm thi hành không?
- Khi một approver rời tổ chức hoặc bị revoke quyền, approval cũ còn giá trị không?
- Khi policy/hạn mức thay đổi, các approval cũ có phải đánh giá lại không?

Một quy tắc “đủ 2 approval” thiếu bối cảnh có thể mở lỗ hổng nếu cả hai approval không còn phù hợp revision/hạn mức/tenant.

## 15. Phòng chống TOCTOU: nội dung và quyền thay đổi giữa check và commit

**Time-of-check to time-of-use (TOCTOU)** có thể xảy ra ở hai phía:

**Thay nội dung:** request được review ở revision 5, nhưng maker sửa amount trước khi checker approve; nếu backend chỉ kiểm tra `status=reviewed` thì duyệt nội dung chưa được xem.

**Thay quyền:** Lan có role approver tại T1, bị thu hồi quyền trước T2, nhưng endpoint vẫn dùng cache Permit cũ để commit.

Các biện pháp:

1. Khóa/transaction hoặc version đủ để chặn cập nhật nội dung trong khi duyệt.
2. Ràng buộc approval với revision, hash và source policy.
3. Đánh giá membership, role, limit và SoD từ dữ liệu có độ mới phù hợp; bảo vệ nhất quán tới commit khi chính sách yêu cầu.
4. Một state transition có điều kiện: `WHERE tenant_id, id, state, version, revision, snapshot_hash`.
5. Mọi mutation material sau submit phải reset/revoke approval cũ theo policy.
6. Retry sau conflict phải **tái nạp dữ liệu và quyết định mới**, không sử dụng Permit của bản cũ.
7. Đặt audit/outbox bắt buộc trong transaction hoặc cơ chế bảo đảm phù hợp.

### Hai checker approve đồng thời

Hai checker gọi `POST /approve` cùng lúc. Cả hai có thể thấy `state=reviewed`; nếu không khóa/version, hệ thống ghi hai approval, phát hai event hoặc thi hành giao dịch hai lần.

Dùng conditional update + optimistic version, unique event/idempotency và transaction bảo đảm chỉ một chuyển trạng thái được commit theo policy. Nếu quy trình cần nhiều checker, chúng phải ghi **các approval riêng** rồi finalizer đánh giá quorum trên snapshot bất biến, không để mọi approval tự thi hành.

### Approval và execute cách nhau vài giờ

Giả sử PR-17 được approve lúc 10:00, worker trả tiền lúc 13:00. Tại 11:00, người nhận bị thay hoặc request bị cancel. Worker **không được chỉ nhìn flag `approved=true`**.

Cần xác minh đúng approval revision, state, recipient, tenant, hạn mức/quorum còn hiệu lực theo hợp đồng và quyền executor. Một token/capability thi hành có thể giới hạn scope và expiry, nhưng không được dùng chung cho request khác.

## 16. Delegation, service account, job và exception

### Delegated approval

Trợ lý có thể được ủy quyền duyệt thay manager. Nhưng nếu chính trợ lý là maker, họ không được dùng ủy quyền để **tự duyệt giao dịch của mình**. Và nếu manager là maker, trợ lý duyệt “thay manager” cũng có thể vi phạm chính sách độc lập.

Một policy bảo thủ kiểm tra **cả identity của người thao tác và người được đại diện** với maker set. Tùy quy định, có thể cần cấm delegation hoàn toàn cho các action có yêu cầu chữ ký trách nhiệm cá nhân.

Delegation hợp lệ phải có actor, grantor, target, action, tenant, thời hạn và nguồn phê duyệt được xác minh. Tránh gửi `onBehalfOf=other-user` trong body rồi dùng nó làm bằng chứng proxy hợp lệ.

### Service-to-service và background job

Một service có thể submit đề nghị thay người dùng, nhưng cần ghi rõ:

```text
authenticated actor: service:procurement-api
initiatedBy: human-101
actingOnBehalfOf: human-101 (nếu có delegation hợp lệ)
resource: PR-17
action: purchase.submit
```

Khi job checker chạy nền, principal `service:approval-worker` **không tự là một người độc lập**. Nếu policy đòi quyết định con người, worker chỉ được hoàn tất tác động đã được quyết định/ủy quyền theo đúng evidence, chứ không tự tạo dấu “approved by worker” để vượt four-eyes.

Đối với tác vụ tự động do rule engine phê duyệt, phải có **policy exception được thiết kế riêng**, hạn mức, giám sát và audit. Không giả vờ bot là “người thứ hai” để thỏa điều kiện hai con người.

### Break-glass

Tình huống khẩn cấp có thể cần quyền xử lý khác thường. **Break-glass không phải bỏ maker-checker bằng `if (isAdmin) return true`**.

Một exception phải có scope, chủ thể, lý do, thời hạn, kiểm soát thay thế, approval hoặc giám sát hậu kiểm phù hợp. Nếu chính sách không cho phép exception, khi checker không có mặt thì giao dịch phải chờ; thiếu người duyệt **không biến thành Permit**.

## 17. Bảo vệ mọi đường thực thi, không chỉ nút Approve

| Đường thao tác | Lỗ hổng nếu không dùng maker-checker | Kiểm soát cần có |
| --- | --- | --- |
| REST `POST /approve` | Maker gọi trực tiếp dù UI ẩn nút | Server kiểm tra SoD và action |
| GraphQL mutation `approvePurchase` | Resolver không gọi PDP | Dùng cùng PEP/policy |
| Generic PATCH `state=approved` | Bypass state machine | Field allowlist, action chuyên biệt |
| SQL admin script | Chuyển state thủ công không có approval | Quy trình quản trị và audit riêng |
| Background worker | Bot tự gắn approved | Validate evidence và scope |
| Bulk approve | Chỉ kiểm tra phần tử đầu | Mỗi request và revision phải hợp lệ |
| Import CSV | Ghi đè `approvedBy` / `state` | Không tin dữ liệu import cho state |
| WebSocket/RPC | Thiếu middleware authz | Enforcement tại ranh giới nghiệp vụ |
| Search/list | Rò request chưa được quyền xem | Tenant/object-level trên dữ liệu |
| Cache/replica | Dùng approval của revision cũ | Version/epoch, kiểm tra lại trước thi hành |
| Cross-tenant admin | Role A approve request B | Tenant guard và scope |
| External payment API | Thi hành trước approval | Finalizer cần evidence và idempotency |

**Four-eyes không thay thế object-level authorization.** Checker của P-10 không vì vậy được đọc mọi dữ liệu đính kèm của P-20. Nếu tài liệu/chứng từ có field restricted, phải áp field-level và classification policy khi checker xem.

### Hiển thị dữ liệu phê duyệt đúng scope

Người duyệt cần thấy những thông tin cần thiết để đánh giá, nhưng không mặc nhiên được xem tất cả dữ liệu cá nhân hay thông tin bí mật. Response của trang review phải được projection/masking theo permission riêng; không trả toàn bộ ORM entity rồi chỉ ẩn field ở UI.

## 18. Audit: chứng minh hai người thực sự tham gia

Audit cần phân biệt **đề xuất**, **review**, **phê duyệt** và **thi hành**:

```json
{
  "schemaVersion": 1,
  "eventType": "PURCHASE_APPROVAL_COMMITTED",
  "eventId": "evt-410",
  "tenantId": "tenant-A",
  "projectId": "P-10",
  "requestId": "PR-17",
  "action": "purchase.approve",
  "actorPrincipalId": "user-lan",
  "actorHumanKey": "human-205",
  "makerHumanKeys": ["human-101"],
  "reviewerHumanKey": "human-204",
  "approvalRevision": 5,
  "snapshotHash": "server-verified-hash-of-revision-5",
  "policyVersion": "maker-checker-v3",
  "decision": "PERMIT",
  "businessOutcome": "APPROVAL_COMMITTED",
  "correlationId": "req-715"
}
```

Hash minh họa ở đây là **nhãn thay cho digest thực**, không dùng chuỗi trên làm giá trị mật mã. Trong production, event có thể ghi hash đã được xác minh, ID snapshot, policy version và reason code.

Audit nên trả lời:

- Ai lập bản cần duyệt? Có những material editor nào?
- Người nào đã review và approve, theo định danh thực đáng tin?
- Hai người có độc lập theo chính sách hay dùng delegation/proxy?
- Đã duyệt **revision/hash nào** và action nào?
- Actor có role, tenant, project, hạn mức tại lúc quyết định không?
- Đã có MFA/step-up, approval mức cao hoặc exception nào?
- Giao dịch đã **commit approval** chưa, và sau đó **execute thành công** hay chưa?
- Có lần Deny/Indeterminate, timeout, sửa nội dung sau approve hoặc retry bất thường không?

**Không ghi** token, OTP, cookie, bí mật tài khoản thanh toán, số thẻ đầy đủ hoặc payload nhạy cảm vào audit chỉ để thuận tiện điều tra. Kho audit phải có quyền truy cập, retention và tính toàn vẹn phù hợp.

### Review/approval bị Deny không được ghi là success

Khi maker cố tự approve, có thể ghi event `AUTHORIZATION_DENIED` kèm reason `SELF_APPROVAL_FORBIDDEN`. Nhưng không được ghi `PURCHASE_APPROVAL_COMMITTED` hoặc phát event `purchase.approved`.

Khi policy trả Permit nhưng transaction rollback vì conflict, audit quyết định Permit và audit kết quả nghiệp vụ **phải phân biệt**, không tự ghi đã approve thành công.

## 19. Ma trận kiểm thử maker-checker

Để phát hiện BOLA/IDOR, self-approval, delegation abuse và lỗi workflow, hãy dùng fixture **hai tenant, nhiều project, nhiều tài khoản và nhiều revision**.

Fixture:

```text
Tenant A / Project P-10
  Mai: maker PR-17, human-101, role maker + approver
  Bình: reviewer, human-204, role reviewer
  Lan: approver, human-205, role approver, limit 300 triệu
  Hạnh: approver, human-206, limit 100 triệu
  Phụ tá của Mai: principal khác, đại diện human-101
  Mai-admin: principal thứ hai, cũng human-101
  PR-17: amount 250 triệu, revision 5, state reviewed
          makerSet={human-101}, review by human-204 on hash H5
  PR-18: amount 90 triệu, revision 2, state submitted
          makerSet={human-205}
  PR-19: amount 500 triệu, revision 3, state reviewed
          makerSet={human-101}
Tenant A / Project P-20
  PR-20: state reviewed, reviewer khác maker
Tenant B / Project P-10
  PR-30: state reviewed, id/project name có thể trùng A
```

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan approve PR-17, MFA đủ mới, review đúng revision | **PERMIT** nếu đủ quyền khác |
| 2 | Mai approve PR-17 mình tạo dù có role approver | **DENY** |
| 3 | Mai-admin approve PR-17 với account khác nhưng cùng human key | **DENY** |
| 4 | Phụ tá của Mai approve theo delegation của Mai | **DENY** nếu người được đại diện là maker |
| 5 | Bình, reviewer PR-17, cũng approve | **DENY** theo chính sách ba người |
| 6 | Hạnh approve PR-17 amount 250 triệu > limit 100 | **DENY** |
| 7 | Lan approve PR-19 amount 500 triệu > limit 300 | **DENY** |
| 8 | Lan approve PR-17 với MFA 10 phút trước, policy yêu cầu 5 | **STEP_UP_REQUIRED** |
| 9 | Lan approve PR-17 không có MFA evidence | **STEP_UP_REQUIRED** nếu quyền khác đủ |
| 10 | Client gửi `mfaVerified=true` trong body | Không tự thỏa yêu cầu |
| 11 | Client gửi `makerHumanKeys=[]` để tự duyệt | Không thay maker set server |
| 12 | Client gửi `role=approver` nhưng membership không có | **DENY** |
| 13 | Lan duyệt PR-30 tenant B bằng role ở A | **DENY** |
| 14 | Lan duyệt PR-20 ngoài project P-10 được phân công | **DENY** |
| 15 | Actor role maker nhưng không có approve | **DENY** |
| 16 | User chỉ có `purchase.update` gọi generic PATCH `approved` | Không chuyển trạng thái |
| 17 | User gọi `purchase.approve` khi PR state draft | **DENY** |
| 18 | User gọi `purchase.approve` khi state submitted chưa review | **DENY** |
| 19 | User gọi `purchase.review` khi state reviewed | **DENY/conflict** |
| 20 | Review revision 4 được tái dùng cho revision 5 | **DENY** |
| 21 | Review hash H4 nhưng request hash H5 | **DENY** |
| 22 | Maker đổi recipient/amount sau review | Invalidate approval, không thi hành nội dung mới |
| 23 | Client gửi snapshotHash giả | Server không tin |
| 24 | Một material editor có trong maker set cố approve | **DENY** |
| 25 | Actor proxy không có delegation đáng tin | **DENY/INDETERMINATE** |
| 26 | IAM không xác minh được human key | Không tự coi hai account độc lập |
| 27 | Reviewer của revision trước đã bị revoke evidence | Không dùng review đó |
| 28 | User bị thu hồi membership trước commit | Không commit trái chính sách hiệu lực |
| 29 | Approver limit bị hạ trong khi request xử lý | Kiểm tra theo mốc nhất quán yêu cầu |
| 30 | Hai approver gọi approve cùng revision đồng thời | Không hai lần final commit |
| 31 | Request bị sửa sau PDP trước SQL UPDATE | WHERE revision/hash/version chặn |
| 32 | Audit insert bắt buộc thất bại | Rollback, không có approved state |
| 33 | Outbox insert thất bại | Rollback nếu outbox bắt buộc |
| 34 | Retry cùng idempotency key sau commit | Không tạo approval/execute lặp |
| 35 | Request bị cancel sau approval trước execute | Không thi hành trái contract |
| 36 | Worker execute dựa trên `approved=true` nhưng revision đã đổi | Không thi hành |
| 37 | Batch approve có PR-17 và PR-30/B | Không approve request tenant B |
| 38 | GraphQL mutation approve không có REST middleware | Phải thực thi cùng SoD policy |
| 39 | Search/list trả request ngoài quyền reviewer | Không rò dữ liệu/metadata |
| 40 | Approval hai cấp đều do cùng human qua hai account | Không thỏa quorum hai người |
| 41 | Review và final approve cùng human nếu policy cấm | **DENY** |
| 42 | External approval provider timeout | **Fail closed**, không phát lệnh thi hành |
| 43 | Action `purchase.execute` dùng token của maker | Không vượt quyền executor |
| 44 | User cố thay trường `approvedBy` qua CSV import | Không thể thay quyết định |
| 45 | Approver tenant A thử dùng project ID trùng B | Tenant guard phải chặn |
| 46 | User không có quyền đọc chứng từ restricted nhưng có role approve | Áp field/object policy khi xem |
| 47 | Approver có grant đã hết hạn | Không dùng quyền cũ |
| 48 | Audit viewer của tenant B truy vấn log PR-17/A | **DENY** theo audit scope |
| 49 | Policy engine trả NOT_APPLICABLE/INDETERMINATE | **Không thi hành** |
| 50 | Exception break-glass thiếu approval/lý do/audit | Không tự bypass quy trình |

### Ví dụ kiểm thử tích hợp

```ts
test("maker không thể tự approve dù có role approver", async () => {
  const response = await api.post(
    "/tenants/A/projects/P-10/purchases/PR-17/approve",
  ).asUser("mai-maker-with-approver-role");

  expect(response.status).toBe(403);
  expect(await purchases.stateOf("A", "PR-17"))
    .toBe("reviewed");
  expect(await outbox.count("purchase.approved", "PR-17"))
    .toBe(0);
});

test("không được dùng review revision cũ", async () => {
  await purchases.updateMaterialFields("A", "PR-17", {
    amountMinor: 900_000_000,
  }); // Service phải tăng revision và invalidate review.

  const response = await api.post(
    "/tenants/A/projects/P-10/purchases/PR-17/approve",
  ).asUser("lan-approver");

  expect(response.status).not.toBe(200);
  expect(await purchases.stateOf("A", "PR-17"))
    .not.toBe("approved");
});

test("hai request approve đồng thời không nhân đôi commit",
  async () => {
    const results = await Promise.all([
      approveAs("lan-approver", "PR-17"),
      approveAs("another-valid-approver", "PR-17"),
    ]);

    expect(results.filter((r) => r.status === 200).length)
      .toBeLessThanOrEqual(1);
    expect(await outbox.count("purchase.approved", "PR-17"))
      .toBeLessThanOrEqual(1);
  }
);

test("approval rollback khi audit bắt buộc lỗi", async () => {
  auditRepository.failNextInsert();
  const response = await approveAs("lan-approver", "PR-17");

  expect(response.status).not.toBe(200);
  expect(await purchases.stateOf("A", "PR-17"))
    .toBe("reviewed");
});
```

Đây là **pseudocode kiểm thử**, helper/fixture phải được triển khai cho framework thực và đặt trạng thái đầu vào đúng trước từng test. Kiểm thử âm tính phải chứng minh **không có side effect trái phép** (không chuyển state, không phát lệnh thanh toán, không tạo file, không ghi audit success giả), không chỉ status HTTP.

## 20. Bài tập tình huống: phê duyệt thay đổi quyền quản trị

Một nền tảng nhiều tenant muốn áp maker-checker cho action `role.grant_admin`:

- User ở tenant A có thể **đề xuất** cấp role admin cho người dùng khác, nhưng không tự approve đề xuất của mình.
- Checker phải có role `security_approver` trong đúng tenant và có quyền trên target user.
- Request phải ghi rõ subject được cấp, role, tenant, scope và thời hạn; snapshot được bảo vệ ở từng revision.
- Checker phải khác maker, người đề xuất và người sửa nội dung trọng yếu.
- Việc cấp role thực tế chỉ diễn ra sau khi approval hợp lệ; worker phải kiểm tra đúng snapshot và trạng thái.
- Các quyền quản trị tenant A không tự áp dụng ở B.
- Lỗi policy/IAM/audit không được thành Permit.

Fixture:

| Chủ thể/tài nguyên | Thông tin |
| --- | --- |
| An | Người đề xuất grant admin cho Mai ở tenant A |
| Bình | Security approver của tenant A |
| Chi | Có role security_approver ở tenant B |
| Mai | Người nhận role admin trong A |
| R-10 | Request cấp admin cho Mai/A do An tạo, revision 3 |
| R-20 | Request ở tenant B |
| R-30 | Request cấp admin do Bình tạo, revision 2 |

**Hãy quyết định:**

| Hành động | Kết quả gợi ý |
| --- | --- |
| An tự approve R-10 sau khi tự tạo | **DENY** |
| Bình approve R-10 với snapshot/authority hợp lệ | **ALLOW** nếu mọi điều kiện khác đủ |
| Chi approve R-10 bằng role của tenant B | **DENY** |
| Bình tự approve R-30 do mình tạo | **DENY** dù có role |
| An sửa target user của R-10 sau khi Bình review | Revision mới, **không dùng approval cũ** |
| Worker cấp admin cho user khác với approved snapshot | **Không được thi hành** |
| An dùng generic PATCH để đặt `state=approved` | **DENY/bỏ input**, không bypass |
| Một account thứ hai của An approve R-10 | **DENY** nếu cùng người đã xác minh |
| Proxy của An dùng delegated token để approve R-10 | **DENY** theo policy độc lập |
| Service IAM không xác minh được maker set | **Không approve**, fail closed |
| Bình approve R-20/B bằng quyền A | **DENY** cross-tenant |
| R-10 đã approved nhưng execution thất bại | Audit **approval** riêng; không ghi **grant thành công** nếu chưa cấp |
| Role admin đã bị thu hồi trước khi job chạy | Worker kiểm tra contract, không tái cấp ngoài ý định |

**Câu hỏi mở:** Tại sao không thể cho một người có role `security_approver` tự cấp `security_approver` cho tài khoản phụ của mình, rồi tài khoản phụ dùng để duyệt đề xuất của tài khoản chính?

**Gợi ý:** Đây là đường **nâng quyền gián tiếp và phá tính độc lập người duyệt**. Cần bảo vệ action cấp role bằng policy/SoD riêng, xác minh danh tính con người và delegation, ràng buộc approval vào actor/resource/revision, quản lý account liên quan và kiểm tra mọi đường cấp đặc quyền trước khi thay quyền.

### Bài luyện tập thiết kế

Thiết kế dữ liệu cho `payment_request` với những trường tối thiểu:

```text
tenantId, requestId, projectId, makerHumanKeys,
amountMinor, currency, recipient, state,
approvalRevision, snapshotHash, version,
reviewedByHumanKey, reviewRevision, reviewHash,
approvedByHumanKey, approvalEventId
```

Hãy mô tả:

1. API nào cho `submit`, `review`, `approve` và `execute`?
2. Những field nào phải **server-owned** và cấm mass assignment?
3. Những bảng/nguồn nào chứng minh checker độc lập với maker?
4. Điều kiện gì khiến approval cũ mất hiệu lực?
5. SQL conditional update cần kiểm tra các field nào?
6. Audit ghi gì khi PDP Permit nhưng transaction rollback?
7. Làm sao kiểm thử song song hai checker hoặc worker retry?
8. Làm sao đảm bảo tenant isolation khi ID project trùng nhau?

Một phương án hợp lệ phải có **đối tượng request/revision bất biến**, actor được xác minh, kiểm tra SoD ở server, approval evidence đúng snapshot, commit nguyên tử, và kiểm thử tất cả đường bypass.

## Ghi nhớ

**Maker-checker** yêu cầu **người lập/sửa nội dung trọng yếu** và **người kiểm tra/phê duyệt** độc lập theo chính sách trên **đúng giao dịch và revision**. Việc một tài khoản có role approver hoặc hai tài khoản có ID khác nhau chưa đủ chứng minh độc lập. Hãy kết hợp **RBAC, Dynamic/Static SoD, ReBAC, ABAC, tenant/object scope, hạn mức, MFA khi cần, approval snapshot/revision và state machine**. Backend phải lấy danh tính, maker set, nội dung, reviewer và approval từ nguồn tin cậy; thực thi qua **PDP/PEP tại server**, commit với transaction/version, ghi audit/outbox nhất quán và chặn đường vòng qua PATCH, batch, GraphQL hoặc worker. Khi dữ kiện thiếu, policy lỗi, revision thay đổi hay không thỏa SoD, phải **deny by default / fail closed**, không để một lần bấm nút hoặc role rộng biến thành sự phê duyệt hợp lệ.
