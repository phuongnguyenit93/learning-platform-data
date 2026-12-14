# Kiểm tra ngoại lệ hết hạn và thay đổi đầu vào làm mất hiệu lực phê duyệt

Một ngoại lệ bảo mật hoặc approval trong pipeline CI/CD chỉ có giá trị với đúng nội dung, phạm vi, điều kiện và khoảng thời gian đã được chấp thuận. Waiver cho vulnerability có thể chỉ áp dụng với một artifact digest; approval triển khai có thể chỉ áp dụng cho một manifest, môi trường và change window; exception cho runner có thể chỉ cho phép một nhóm workflow sử dụng trong thời gian khắc phục. Khi thời hạn kết thúc, ngoại lệ phải ngừng có hiệu lực. Khi đầu vào quan trọng thay đổi, quyết định cũ không còn chứng minh rằng nội dung mới đã được đánh giá.

Rủi ro xuất hiện khi pipeline chỉ kiểm tra trạng thái approval ở thời điểm tạo request. Trong thời gian chờ, artifact có thể được build lại, tag có thể trỏ sang digest khác, dependency lockfile có thể đổi, manifest có thể được render lại, policy có thể được cập nhật hoặc approver có thể mất quyền. Một job retry cũng có thể dùng lại approval cũ sau khi change window đã hết. Nếu hệ thống chỉ kiểm tra một cờ `approved=true`, nó có thể thực thi một hành động chưa từng được duyệt.

Bài học này hướng dẫn kiểm tra thời hạn, thu hồi và tính hợp lệ của ngoại lệ/approval tại các điểm thực thi. Trọng tâm là ràng buộc quyết định với payload bất biến, xác định đầu vào nào làm approval mất hiệu lực, kiểm tra freshness của evidence, xác minh quyền approver và target, xử lý clock/revocation/cache, và kiểm thử các tình huống biên. Mục tiêu là bảo đảm mỗi hành động đặc quyền chỉ diễn ra khi quyết định vẫn còn hiệu lực và nội dung thực tế vẫn đúng với điều đã được duyệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt approval, waiver, exception, risk acceptance và break-glass.
- Mô tả thời hạn hiệu lực, thời điểm bắt đầu/kết thúc và trạng thái thu hồi.
- Xác định đầu vào bất biến cần được bind vào approval payload.
- Phân loại thay đổi làm mất hiệu lực và thay đổi metadata không ảnh hưởng quyết định.
- Kiểm tra expiry, revocation, approver authority và policy version trước hành động.
- Xác minh artifact/configuration/evidence vẫn khớp với payload đã duyệt.
- Thiết kế revalidation cho retry, promotion, multi-stage rollout và deployment.
- Xử lý clock skew, cache, outage và evidence stale.
- Ghi audit cho quyết định, lần kiểm tra và nguyên nhân invalidation.
- Kiểm thử expiry boundary, replay, mutation, revocation và bypass.

## 1. Phân biệt approval, exception và waiver

### Approval cho một hành động cụ thể

Approval là quyết định cho phép một thay đổi hoặc hành động trong phạm vi xác định. Ví dụ:

- Phê duyệt một release candidate có artifact digest cụ thể.
- Phê duyệt deployment plan cho một cluster/namespace.
- Phê duyệt thay đổi OIDC trust policy.
- Phê duyệt cập nhật runner image hoặc network profile.
- Phê duyệt promotion một digest từ candidate registry sang release registry.

Approval cần nêu ai có thẩm quyền đưa ra quyết định, nội dung nào được duyệt, môi trường/tài nguyên nào bị tác động, hành động nào được phép và thời hạn sử dụng.

### Exception và waiver

Exception/waiver là ngoại lệ có giới hạn đối với một control hoặc policy. Ví dụ:

- Tạm chấp nhận một finding cụ thể trong một artifact.
- Tạm thời cho phép một runner dùng network route đặc biệt.
- Miễn một scan rule trong thời gian khắc phục false positive.
- Cho phép một release dùng compensating control khi scanner phụ trợ không khả dụng.

Exception không thay thế approval cho mọi hành động liên quan. Một waiver vulnerability không tự cấp quyền production deploy; một exception runner không tự cho phép publish artifact.

### Risk acceptance và break-glass

Risk acceptance là quyết định của risk owner được ủy quyền về residual risk. Record cần xác định threat, tài sản, tác động, compensating control, phạm vi, expiry và điều kiện review. Risk acceptance không tự thay đổi trạng thái kỹ thuật của gate; policy engine phải biết chính xác control nào được miễn và trong giới hạn nào.

Break-glass là quyền khẩn cấp có phạm vi và thời hạn ngắn, được kích hoạt theo incident policy. Nó cần incident ID, principal được xác minh, approver/emergency authority, action, target, expiry và hậu kiểm. Không dùng break-glass làm cách gia hạn một waiver đã hết hạn.

| Loại | Câu hỏi được trả lời | Bằng chứng cần có |
|---|---|---|
| Approval | Thay đổi cụ thể này có được phép thực hiện không? | Payload, approver, scope, policy, validity |
| Waiver | Control/finding nào được miễn, trong giới hạn nào? | Finding/control ID, subject, compensating control, expiry |
| Risk acceptance | Ai chấp nhận residual risk và vì sao? | Risk statement, impact, owner, expiry |
| Break-glass | Ai được phép làm hành động khẩn cấp nào? | Incident, principal, scope, authority, audit |
| Revalidation | Quyết định cũ còn phù hợp trạng thái hiện tại không? | Current inputs, digest comparison, expiry/revocation check |

## 2. Xác định thời hạn hiệu lực

### Dùng khoảng thời gian có biên rõ ràng

Một record nên có `notBefore` và `expiresAt`. Quy tắc dễ kiểm chứng là khoảng hiệu lực nửa mở:

~~~text
notBefore <= trusted_current_time < expiresAt
~~~

Tại thời điểm bằng `notBefore`, record bắt đầu có hiệu lực. Tại thời điểm bằng `expiresAt`, record đã hết hiệu lực. Không làm tròn timestamp theo phút hoặc ngày nếu điều đó kéo dài thời hạn ngoài ý muốn.

Dùng timestamp UTC có timezone rõ ràng, ví dụ ISO 8601. Không dùng chuỗi ngày không có timezone, giờ local của runner hoặc thời gian do job tự truyền làm nguồn quyết định.

### Xác định expiry theo mục đích

- Approval release: gắn với change window hoặc thời gian ngắn đủ để triển khai.
- Waiver vulnerability: đến ngày khắc phục đã cam kết, có review giữa kỳ nếu cần.
- Exception runner/network: giới hạn theo incident/change và thời gian cấu hình đặc biệt tồn tại.
- Trust policy exception: thời hạn ngắn, review thường xuyên và có điều kiện thu hồi.
- Break-glass: thời hạn ngắn nhất đủ cho hành động khẩn cấp.
- Evidence: freshness window riêng, có thể ngắn hơn expiry của approval.

Không đặt expiry dài chỉ để tránh quy trình xin duyệt lại. Nếu cần gia hạn, tạo quyết định mới hoặc renewal record theo policy, có review lại evidence và risk.

### Không gia hạn ngầm

Khi record sắp hết hạn:

- Gửi cảnh báo cho owner và approver.
- Yêu cầu review trước expiry.
- Kiểm tra finding/compensating control còn đúng không.
- Kiểm tra artifact, environment và scope có thay đổi không.
- Tạo record mới với expiry mới nếu được chấp thuận.

Không tự động đẩy `expiresAt` về phía trước chỉ vì pipeline vẫn còn chạy. Không sửa record đã ký hoặc record lịch sử; renewal phải tạo sự kiện mới có liên kết với record trước.

### Kiểm tra ở đúng thời điểm

Kiểm tra expiry ít nhất tại:

1. Khi tạo request hoặc đưa approval vào hàng đợi.
2. Khi approver ra quyết định.
3. Khi gate chuẩn bị cấp quyền tiếp theo.
4. Ngay trước publish, promotion, signing hoặc deploy.
5. Trước mỗi rollout wave hoặc thao tác tiếp theo nếu change window có thể hết giữa chừng.
6. Khi retry sau timeout hoặc worker restart.
7. Khi resume một pipeline bị pause.

Kiểm tra lúc request được tạo không đủ vì trạng thái có thể thay đổi trước khi hành động xảy ra.

## 3. Ràng buộc approval với payload bất biến

### Payload phải mô tả đúng điều được duyệt

Approval payload cần bao gồm các field quyết định nội dung và phạm vi:

- Change/request ID.
- Service, repository và source revision.
- Workflow definition/reusable workflow revision.
- Artifact/package coordinate và digest.
- Dependency lockfile hoặc materials digest nếu liên quan.
- SBOM, provenance, signature và scan evidence reference/digest.
- Deployment configuration revision và rendered manifest/plan digest.
- Environment, account, cluster, namespace và resource.
- Action được phép.
- Policy ID/version.
- Exception/waiver ID và control được miễn.
- Approver identity/authority.
- `notBefore`, `expiresAt`, nonce và execution intent.

Không phải mọi loại approval đều cần mọi field. Schema phải chỉ rõ field bắt buộc theo action và risk tier. Không bỏ field có ý nghĩa bảo mật chỉ để đơn giản hóa payload.

### Canonicalization và digest

Trước khi tính digest:

- Dùng schema version rõ ràng.
- Chuẩn hóa encoding và timestamp.
- Chuẩn hóa thứ tự key, resource và action.
- Quy định rõ field nào là material input.
- Giữ nguyên giá trị có ảnh hưởng đến quyền, artifact hoặc target.
- Loại bỏ field trình bày không ảnh hưởng thực thi theo policy.
- Không đưa secret value, token hoặc private key vào payload.
- Tính digest trên representation canonicalized.

Approval record cần lưu payload digest, schema/canonicalization version và reference đến nội dung bất biến. Nếu payload thay đổi ở field material, digest mới khác và approval cũ không thể áp dụng.

### Approval gắn với subject và scope

Một approval cho image digest A trong staging không thể tự áp dụng cho digest B trong production. Một waiver cho package cụ thể không thể được dùng cho package cùng tên nhưng digest khác. Một approval cho namespace A không được mở rộng sang namespace B.

Subject xác định nội dung; scope xác định nơi và hành động. Cả hai phải được xác minh độc lập.

### Không dùng tag mutable làm identity duy nhất

Tag/version hỗ trợ tra cứu nhưng có thể di chuyển. Với artifact, bind digest. Với source, bind commit/revision. Với workflow/action, pin revision hoặc immutable reference theo policy. Với manifest, bind rendered digest/plan. Với configuration, bind version hoặc snapshot digest.

## 4. Những thay đổi đầu vào làm mất hiệu lực approval

### Thay đổi artifact và build materials

Các thay đổi sau thường phải invalidation:

- Artifact digest hoặc platform manifest digest thay đổi.
- Package repository, namespace hoặc coordinate thay đổi.
- Build lại cùng version nhưng output digest khác.
- Base image hoặc compiler/toolchain thay đổi khi chúng nằm trong build policy.
- Dependency lockfile, resolved dependency hoặc submodule revision thay đổi.
- Build parameter có ảnh hưởng output thay đổi.
- Provenance subject hoặc builder identity không còn khớp.
- Signature, signer identity hoặc trust root bị revoke.
- SBOM hoặc scan report tham chiếu subject khác.
- Artifact bị quarantine, revoked hoặc có finding mới vượt threshold.

Không coi version string giống nhau là bằng chứng artifact giống nhau.

### Thay đổi source, workflow và runner

Approval có thể mất hiệu lực khi:

- Source commit thay đổi.
- Workflow file hoặc reusable workflow revision thay đổi.
- External action/plugin reference thay đổi.
- Job permission hoặc token scope thay đổi.
- Runner image digest, agent version hoặc trust tier thay đổi.
- Build script hoặc command thay đổi.
- Cache/materials provenance thay đổi theo cách ảnh hưởng output.
- Runner được chuyển sang pool có isolation/network profile khác.
- Identity claims hoặc environment protection thay đổi.

Một workflow revision mới có thể làm thay đổi chính điều kiện đã tạo ra artifact. Cần bind đúng revision được thực thi, không chỉ repository và branch.

### Thay đổi deployment configuration và scope

Các thay đổi sau cần re-review/reapproval theo policy:

- Rendered manifest hoặc Terraform plan digest khác.
- Helm values, Kustomize overlay hoặc chart package thay đổi.
- Image digest trong manifest đổi.
- Resource, action, namespace, cluster, account hoặc region đổi.
- Service account, IAM role, capability hoặc network rule đổi.
- Migration, hook hoặc rollout strategy đổi.
- Change window hoặc target environment đổi.
- Secret reference/version đổi khi ảnh hưởng nội dung hoặc quyền.
- Admission/deployment policy version đổi và yêu cầu đánh giá lại.

Nếu một output plan được tính lại và khác plan đã duyệt, không apply plan mới bằng approval cũ.

### Thay đổi policy, approver hoặc trust context

Approval cần bị từ chối hoặc invalidation khi:

- Policy version bị thu hồi hoặc có rule yêu cầu reapproval.
- Approver mất role/authority trước khi thực thi.
- Approval bị revoke.
- Trust root, signer allowlist hoặc identity provider bị compromise.
- Exception bị thu hồi hoặc finding đã thay đổi mức độ.
- Evidence hết freshness window.
- Target bị quarantine hoặc incident hold.
- Approval được dùng cho execution intent khác.

Việc policy version mới xuất hiện không phải lúc nào cũng buộc mọi approval cũ mất hiệu lực. Policy cần định nghĩa compatibility và revalidation rule. Nếu không thể chứng minh version cũ vẫn được chấp nhận, fail closed.

## 5. Phân biệt material change và metadata change

### Không phải mọi thay đổi đều cần approval mới

Một thay đổi chỉ ảnh hưởng cách hiển thị có thể không làm thay đổi quyết định. Ví dụ:

- Sửa tiêu đề hoặc mô tả không tham gia execution.
- Thêm link tài liệu tham khảo.
- Cập nhật comment không ảnh hưởng script hoặc template.
- Sửa label phân loại không được dùng trong policy.

Chỉ loại field khỏi canonical payload khi schema và policy xác định rõ field đó không ảnh hưởng hành động. Không suy đoán rằng một field là metadata chỉ vì tên của nó có vẻ không quan trọng.

### Phân loại material input

- Identity inputs: subject, issuer, audience, principal, signer.
- Content inputs: source, artifact, dependency, build materials.
- Execution inputs: workflow, action, runner image, command, toolchain.
- Configuration inputs: manifest, plan, values, policy, environment variables.
- Scope inputs: target, resource, action, environment, account.
- Evidence inputs: provenance, SBOM, scan, test, approval, attestation.
- Validity inputs: time window, expiry, revocation, nonce, policy compatibility.

Nếu một nhóm input thay đổi, validator cần có rule rõ ràng về invalidation, evidence refresh hoặc review bổ sung.

### Change classification có kiểm soát

| Loại thay đổi | Hành vi |
|---|---|
| Non-material metadata | Giữ approval nếu schema xác nhận không ảnh hưởng execution |
| Evidence refresh cùng subject | Revalidate evidence; có thể giữ approval nếu policy cho phép |
| Evidence subject/digest đổi | Invalidate hoặc tạo approval mới |
| Artifact/config/scope đổi | Invalidate và yêu cầu review lại |
| Policy/authority đổi | Áp dụng compatibility/reapproval rule |
| Expiry/revocation | Từ chối thực thi |
| Unknown/ambiguous | Pause hoặc fail closed |

Không cho proposer tự chọn loại thay đổi để giữ approval. Classification phải do policy engine hoặc reviewer có thẩm quyền xác nhận.

## 6. Kiểm tra exception và waiver còn hiệu lực

### Record exception cần có scope cụ thể

Một exception record nên nêu:

- Exception ID và policy/control được miễn.
- Finding/risk ID.
- Subject artifact/config digest hoặc resource identity.
- Repository/service/environment.
- Action được phép và hành động bị cấm.
- Compensating control.
- Risk owner và approver.
- Created/notBefore/expiresAt.
- Review date và remediation deadline.
- Revocation status/reason.
- Evidence reference và audit ID.

Không dùng một waiver chung cho mọi artifact của repository nếu rủi ro chỉ được đánh giá cho một digest cụ thể.

### Kiểm tra status và revocation

Trước hành động, validator phải xác minh:

- Record tồn tại và signature/integrity hợp lệ.
- Record không bị revoked/suspended.
- Exception đúng control/finding.
- Subject và scope khớp.
- Thời điểm hiện tại nằm trong validity window.
- Risk owner/approver vẫn có authority theo policy.
- Compensating control còn hoạt động.
- Remediation deadline chưa bị vi phạm theo rule.
- Không có incident hold hoặc policy override mới.

Nếu service không thể xác minh trạng thái revoke hoặc record integrity, không giả định exception còn hiệu lực.

### Exception không mở rộng quyền

Một waiver cho phép tạm chấp nhận finding không tự cho phép:

- Thay artifact digest.
- Bỏ qua signature/provenance nếu waiver không nêu rõ.
- Deploy sang environment khác.
- Mở rộng resource scope.
- Tăng credential permission.
- Bỏ approval của change khác.
- Dùng lại waiver cho release khác.

Mỗi ngoại lệ chỉ miễn đúng control, subject và phạm vi được ghi.

## 7. Kiểm tra freshness của evidence

### Evidence có thời hạn riêng

Approval còn hạn không có nghĩa mọi evidence vẫn mới. Ví dụ:

- Vulnerability scan có thể cần chạy lại khi database cập nhật hoặc artifact thay đổi.
- Approval có thể hết hiệu lực khi change window kết thúc.
- Provenance có thể vẫn hợp lệ nếu subject digest không đổi và signer trust còn hiệu lực.
- Threat intelligence hoặc revocation list có thể cần refresh trước deploy.
- Test result có thể không còn áp dụng nếu source/config thay đổi.

Ghi riêng creation time, subject digest/revision, tool/version, policy version, database/feed version, freshness window, signature/integrity và revocation state.

### Freshness policy theo loại evidence

| Evidence | Điều kiện kiểm tra |
|---|---|
| Provenance | Subject, builder, materials và signature khớp |
| SBOM | Gắn đúng artifact digest và schema hợp lệ |
| Vulnerability scan | Subject khớp, scanner/database đủ mới theo policy |
| Secret scan | Source revision/artifact khớp và scan coverage đầy đủ |
| Test attestation | Source/artifact và test suite revision khớp |
| Approval | Payload digest, approver authority và expiry hợp lệ |
| Exception/waiver | Subject/control/scope khớp, chưa hết hạn/revoke |
| Trust/revocation data | Trust root/signer còn được chấp nhận tại thời điểm thực thi |

### Khi evidence stale

- Không chuyển evidence stale thành pass.
- Xác định có thể refresh evidence mà không đổi subject không.
- Nếu subject đổi, tạo evidence mới và đánh giá lại approval.
- Nếu tool/database version đổi nhưng subject giữ nguyên, áp dụng policy compatibility.
- Nếu không thể xác minh freshness, pause/block theo mức độ bắt buộc.

## 8. Revalidation tại từng trust boundary

### Không chỉ kiểm tra ở bước approval

Approval có thể được tạo ở release service nhưng hành động xảy ra tại registry hoặc deployment API. Mỗi boundary cần xác minh dữ liệu mà nó kiểm soát:

- Registry kiểm tra digest, publisher và promotion authorization.
- Signing service kiểm tra builder identity, provenance và policy.
- Credential broker kiểm tra approval/exception và scope trước khi cấp token.
- Deployment API kiểm tra target, action, plan digest và validity.
- Admission controller kiểm tra artifact identity, signer và policy runtime.
- GitOps controller kiểm tra revision và authorization trước reconcile.

Một gate phía trước không thay thế enforcement ở nơi hành động đặc quyền thực sự xảy ra.

### Trình tự validation chuẩn

1. Lấy approval/exception từ nguồn authoritative.
2. Xác minh signature/integrity và schema version.
3. Kiểm tra trạng thái revoked/suspended.
4. Lấy trusted current time và kiểm tra notBefore/expiresAt.
5. Xác minh approver/risk owner authority.
6. Tính hoặc lấy digest của payload hiện tại.
7. So sánh subject, configuration và scope.
8. Kiểm tra policy compatibility/version.
9. Xác minh evidence freshness và revocation.
10. Kiểm tra incident hold/quarantine.
11. Cấp quyền tối thiểu nếu tất cả điều kiện đạt.
12. Ghi decision event và liên kết execution ID.

Thứ tự có thể khác theo kiến trúc, nhưng không được bỏ qua bất kỳ điều kiện bắt buộc nào.

### Revalidate trước mỗi side effect

Side effect là hành động làm thay đổi trạng thái hoặc quyền: publish, sign, promote, grant credential, deploy, update policy hoặc modify resource. Kiểm tra lại ngay trước side effect để giảm cửa sổ TOCTOU giữa approval và execution.

Nếu một deployment gồm nhiều wave, mỗi wave cần xác minh approval còn hạn, target nằm trong scope và artifact/config vẫn khớp.

## 9. Xử lý retry, resume và replay

### Retry không tự tạo quyền mới

Khi request timeout, client có thể không biết server đã thực hiện side effect hay chưa. Dùng operation ID/idempotency key để truy vấn trạng thái. Retry chỉ được coi là cùng execution nếu payload digest không đổi, subject/scope không đổi, approval còn hiệu lực, exception chưa bị revoke, operation ID là cùng request và policy cho phép retry trong validity window.

Nếu đã hết hạn, không tiếp tục chỉ vì operation bắt đầu trước đó, trừ khi policy có quy tắc rõ cho operation đang chạy và không phát sinh side effect mới.

### Resume pipeline sau pause

Khi resume:

- Đọc lại approval/exception từ nguồn authoritative.
- Kiểm tra expiry và revocation hiện tại.
- Xác minh source/artifact/config digest.
- Kiểm tra evidence freshness.
- Xác minh identity và target.
- Kiểm tra change window và policy version.
- Tạo decision event mới cho lần resume.

Không dựa vào trạng thái approval được serialize trong workspace hoặc environment variable cũ.

### Ngăn replay

Dùng nonce/request ID duy nhất, liên kết với payload digest và execution intent. Approval đã dùng cho một release không được áp dụng cho release khác. Nếu cần triển khai lại, policy phải xác định đó là retry idempotent của cùng request hay một change mới cần approval mới.

## 10. Clock, cache và khả năng xác minh trạng thái

### Nguồn thời gian đáng tin cậy

Expiry check cần dùng thời gian từ control plane hoặc trusted time service. Không dùng clock runner nếu runner có thể bị chỉnh hoặc sai lệch. Ghi timestamp UTC và có cơ chế giám sát clock drift.

Quy định maximum tolerated clock skew, hành vi khi time source unavailable, cách xử lý timestamp thiếu timezone, biên notBefore/expiresAt, thời gian tối đa cache validity decision và cách ghi clock source/observed time.

Nếu clock uncertainty vượt giới hạn, pause hành động nhạy cảm thay vì nới rộng validity window.

### Cache approval và revocation

Cache có thể cải thiện availability nhưng tạo nguy cơ dùng record đã revoke hoặc hết hạn. Nếu cache được dùng:

- Chỉ cache signed immutable record.
- Cache key bao gồm approval ID và payload digest.
- TTL không vượt expiry của record.
- Revocation check phải online hoặc dùng revocation snapshot có freshness giới hạn.
- Không dùng cache khi incident hold hoặc trust compromise.
- Không cho job sửa cache entry.
- Ghi rõ cache hit và thời điểm dữ liệu được xác minh.

Nếu không thể xác minh revocation trong giới hạn freshness, fail closed cho hành động critical.

### Outage của approval service

Khi approval service hoặc policy engine không khả dụng:

- Không mặc định approval còn hiệu lực.
- Không tạo approval giả ở runner.
- Có thể pause và chạy các bước không có side effect.
- Fallback chỉ được dùng nếu có signed snapshot/verifier được policy phê duyệt.
- Fallback cần expiry, revocation freshness và audit.
- Sau phục hồi, reconcile mọi decision và execution trong outage.

## 11. Xử lý thay đổi xảy ra sau khi đã duyệt

### Phát hiện thay đổi

Nguồn thay đổi có thể đến từ commit mới/force push, workflow/reusable action update, runner image rollout, dependency resolution mới, artifact tag movement/registry overwrite, manifest render khác, policy update, permission/role change, secret version rotation, trust root/signer revocation, environment/resource drift, finding mới hoặc vulnerability threshold thay đổi.

Mỗi change event cần liên kết đến approval/exception đang chờ hoặc đã cấp.

### Invalidation và reapproval

Khi material input thay đổi:

1. Đánh dấu approval/exception liên quan là INVALIDATED hoặc SUSPENDED.
2. Ngăn side effect tiếp theo.
3. Lưu input cũ và input mới, digest và source event.
4. Xác định evidence nào cần tạo lại.
5. Tạo payload mới.
6. Chạy lại review và required gate.
7. Xin approval mới theo authority.
8. Ghi liên kết giữa record cũ và mới.
9. Chỉ resume sau khi mọi binding hợp lệ.

Không sửa payload đã duyệt hoặc đổi digest trong record lịch sử.

### Thay đổi giữa chừng khi rollout

Nếu policy, approval hoặc exception bị revoke giữa rollout:

- Dừng wave tiếp theo.
- Không cấp thêm credential.
- Thu hồi credential còn hiệu lực nếu có thể.
- Ghi nhận resource đã thay đổi và resource chưa thay đổi.
- Đánh giá rollback/forward-fix theo incident/change authority.
- Tạo approval mới nếu cần tiếp tục.
- Xác minh trạng thái thực tế trước khi resume.

Không mặc định rollback luôn an toàn; database migration hoặc thay đổi không đảo ngược cần quyết định riêng.

## 12. Các ví dụ invalidation điển hình

### Artifact được build lại cùng version

Một image tag `v5.1` đã được scan và approval. Sau đó build lại cùng tag nhưng digest đổi do dependency hoặc build environment thay đổi.

- Approval cũ tham chiếu digest trước.
- Scan/provenance cũ không áp dụng cho digest mới.
- Registry không được promote digest mới bằng approval cũ.
- Tạo evidence và approval mới cho digest mới.

### Manifest thay đổi sau approval

Một deployment manifest đã được render và duyệt. Trước khi apply, values thay đổi làm tăng privilege hoặc thêm resource.

- Rendered digest khác.
- Approval invalidated.
- Plan mới phải được review và approve.
- Deployment API từ chối plan mới bằng approval cũ.

### Waiver vulnerability hết hạn

Một waiver cho finding cụ thể hết hạn trong lúc release đang chờ production window.

- Gate kiểm tra expiry ngay trước promotion/deploy.
- Waiver không còn hiệu lực.
- Finding trở lại trạng thái block theo policy.
- Risk owner có thể xem xét record mới, nhưng không gia hạn ngầm.
- Không cấp production credential khi chưa có quyết định hợp lệ.

### Approver mất quyền

Một người approve release khi còn thuộc nhóm được ủy quyền, nhưng quyền bị thu hồi trước lúc deploy. Nếu policy yêu cầu authority còn hiệu lực tại thời điểm execution, approval bị invalidated hoặc yêu cầu reapproval. Validator kiểm tra current authority, không chỉ chữ ký cũ.

### Trust root bị revoke

Artifact có signature hợp lệ tại thời điểm build nhưng trust root bị revoke trước release. Verifier kiểm tra trust/revocation state hiện hành; nếu policy đánh dấu chain không còn tin cậy, release bị pause/block và cần re-evaluate theo incident/security policy.

## 13. Thiết kế policy cho expiry và invalidation

| Điều kiện | Quyết định | Hành động tiếp theo |
|---|---|---|
| Approval còn hạn, payload khớp | VALID | Tiếp tục trong scope |
| Approval hết hạn | EXPIRED | Chặn, yêu cầu approval mới |
| Exception bị revoke | REVOKED | Áp dụng gate gốc |
| Artifact digest khác | INVALIDATED | Scan/provenance/review lại |
| Config/plan digest khác | INVALIDATED | Render/review/approve lại |
| Target/scope khác | INVALIDATED | Tạo approval đúng scope |
| Evidence stale | PENDING/INVALID | Refresh evidence hoặc block |
| Approver mất authority | INVALIDATED theo policy | Reapproval bởi principal hợp lệ |
| Policy version bị thu hồi | INVALIDATED nếu không tương thích | Re-evaluate theo policy hiện hành |
| Revocation service unavailable | UNKNOWN | Fail closed cho action critical |
| Metadata-only change được schema cho phép | VALID | Ghi audit, không đổi payload |
| Input classification không rõ | UNKNOWN | Pause và review |

Các trạng thái cần phân biệt: VALID, EXPIRED, REVOKED, INVALIDATED, PENDING, UNKNOWN và REJECTED. Không ánh xạ UNKNOWN hoặc PENDING thành VALID. Không dùng boolean duy nhất nếu hệ thống cần phân biệt nguyên nhân và hành động xử lý.

Khi policy version thay đổi, quy định version cũ có được grandfather không, thay đổi nào buộc reapproval, evidence nào cần refresh, thời hạn migration, người quyết định compatibility và cách revoke approval/exception bị ảnh hưởng. Không để mỗi workflow tự chọn version thuận tiện.

## 14. Audit và bằng chứng kiểm chứng

### Ghi từng lần validation

Mỗi lần kiểm tra nên ghi:

- Approval/exception ID.
- Payload digest và schema version.
- Subject artifact/config/source digest.
- Policy ID/version.
- Current time và time source.
- notBefore/expiresAt.
- Revocation status và source.
- Approver/risk owner identity và authority status.
- Evidence references, digest và freshness.
- Target/environment/action.
- Decision status và reason code.
- Cache hit/revocation snapshot age nếu có.
- Pipeline run/job/execution ID.
- Principal thực thi và credential grant ID.

Không ghi token, secret value hoặc private key.

### Ghi sự kiện invalidation

Khi record mất hiệu lực, ghi record ID và trạng thái trước/sau, trigger event và nguồn, field/digest cũ và mới, thời điểm phát hiện, side effect đã xảy ra, credential cần thu hồi, owner được thông báo, remediation/reapproval và liên kết incident/change.

### Bảo vệ audit

Lưu audit ngoài runner/workspace, có quyền ghi/xóa tách biệt với executor và retention phù hợp. Nếu audit store không khả dụng và audit là điều kiện bắt buộc, pause hành động đặc quyền theo policy. Không để executor có quyền sửa approval history hoặc xóa invalidation event.

## 15. Runbook xử lý approval/exception hết hạn hoặc invalidated

### Khi phát hiện hết hạn

1. Chặn hành động chưa bắt đầu.
2. Không cấp hoặc thu hồi credential liên quan.
3. Ghi expiry decision và trusted timestamp.
4. Thông báo owner/approver.
5. Kiểm tra remediation status và residual risk.
6. Nếu cần tiếp tục, tạo request mới với evidence hiện tại.
7. Chạy lại approval và required gates.
8. Xác minh payload/scope trước khi resume.

### Khi phát hiện input thay đổi

1. Dừng side effect tiếp theo.
2. Ghi input cũ/mới và digest.
3. Xác định approval/exception phụ thuộc input đó.
4. Invalidate các record liên quan.
5. Đánh giá evidence nào vẫn áp dụng.
6. Tạo lại scan/provenance/test/plan khi cần.
7. Review diff và scope mới.
8. Xin approval mới.
9. Revalidate trước khi cấp quyền.
10. Ghi audit và cập nhật inventory/threat model nếu thay đổi có ý nghĩa.

### Khi trạng thái revocation không thể xác minh

- Pause hoặc block hành động critical.
- Không dùng cached VALID ngoài freshness window.
- Escalate đến approval/policy service owner.
- Khôi phục đường xác minh hoặc dùng fallback đã được phê duyệt.
- Sau phục hồi, reconcile các run bị pause và mọi side effect có thể đã xảy ra.

## 16. Kiểm thử expiry và invalidation

Kiểm thử trên sandbox/staging với clock và identity giả lập. Không thử bằng cách sửa giờ production hoặc làm suy giảm trust root thật.

| Tình huống | Kết quả mong đợi |
|---|---|
| Thời điểm trước notBefore | Từ chối |
| Thời điểm đúng notBefore | Có hiệu lực nếu điều kiện khác đạt |
| Thời điểm ngay trước expiresAt | Có hiệu lực |
| Thời điểm đúng expiresAt | Hết hiệu lực |
| Thời điểm sau expiresAt | Từ chối |
| Timestamp thiếu timezone | Từ chối hoặc chuẩn hóa theo schema rõ ràng |
| Runner clock lệch quá ngưỡng | Pause/block |
| Approval bị revoke sau khi tạo | Từ chối |
| Exception hết hạn trong queue | Revalidate và từ chối |
| Waiver gắn digest A nhưng artifact là B | Invalidate |
| Tag giữ nguyên nhưng digest đổi | Invalidate |
| Config/plan digest thay đổi | Yêu cầu approval mới |
| Scope/target/environment đổi | Từ chối approval cũ |
| Workflow/action revision đổi | Revalidate theo materiality policy |
| Dependency lockfile thay đổi | Tạo lại evidence và reapproval theo policy |
| Evidence scan hết freshness | Refresh hoặc block |
| Policy version bị thu hồi | Invalidate theo compatibility rule |
| Approver mất authority trước execution | Từ chối hoặc reapproval |
| Approval cache chưa nhận revocation mới | Không chấp nhận cache stale |
| Approval service unavailable | Fail closed cho action critical |
| Retry cùng operation ID, payload không đổi, còn hạn | Cho phép idempotent retry nếu policy cho phép |
| Retry sau expiry | Từ chối hoặc yêu cầu request mới |
| Metadata-only change được schema loại trừ | Giữ approval và ghi audit |
| Unknown input classification | Pause để review |
| Revoke giữa rollout | Dừng wave tiếp theo, thu hồi credential |
| Replay approval sang release khác | Từ chối |
| Break-glass hết hạn | Credential không còn hiệu lực |

### Tiêu chí chấp nhận

- Mỗi approval/exception có validity window và scope cụ thể.
- Expiry được kiểm tra bằng trusted time tại thời điểm side effect.
- Revocation được kiểm tra từ nguồn authoritative hoặc snapshot còn freshness.
- Payload bind đầy đủ material inputs.
- Artifact/config/scope/policy changes áp dụng invalidation rule rõ ràng.
- Metadata-only fields được định nghĩa trong schema, không do proposer tự quyết.
- Evidence có subject digest và freshness metadata.
- Retry/resume không bỏ qua expiry, revocation hoặc revalidation.
- Approval cache không thể giữ trạng thái valid quá expiry/revocation freshness.
- UNKNOWN/PENDING không được ánh xạ thành pass.
- Mọi trust boundary quan trọng có enforcement.
- Audit ghi decision, reason, digest, thời điểm và executor.
- Negative tests xác nhận expiry, mutation, revoke, replay và clock skew bị chặn.

## 17. Ví dụ: waiver hết hạn trước khi deploy

Một image có digest A đã được scan. Một finding mức độ cao được risk owner chấp nhận tạm thời bằng waiver có expiry. Release pipeline đã nhận approval cho deployment trong change window.

1. Pipeline lấy approval record và waiver record từ nguồn authoritative.
2. Validator xác minh signature, schema và trạng thái revoke.
3. Trusted time cho thấy waiver đã vượt expiresAt.
4. Gate đánh dấu waiver EXPIRED và finding trở lại trạng thái block theo policy.
5. Deployment service không nhận credential production.
6. Pipeline ghi decision event, waiver ID, finding ID, digest A và timestamp.
7. Owner được thông báo để khắc phục hoặc xin risk review mới.
8. Nếu tạo waiver mới, phải đánh giá lại evidence, compensating control và scope.
9. Approval deployment cũ cũng được kiểm tra expiry; nếu change window đã hết, cần approval mới.
10. Chỉ tiếp tục khi cả approval và exception đều hợp lệ và subject vẫn là digest A.

Không gia hạn waiver cũ bằng cách sửa ngày hết hạn. Nếu artifact được rebuild thành digest B, waiver gắn digest A không áp dụng cho B; cần đánh giá lại finding và evidence trên B.

## 18. Ví dụ: configuration thay đổi sau approval

Một deployment plan đã được duyệt cho image digest A, namespace `payments`, action update. Trước execution, một values file được cập nhật làm thay đổi service account và thêm một network rule.

1. Deployment controller render lại manifest/plan.
2. Rendered digest mới khác digest trong approval payload.
3. Validator xác định thay đổi là material vì ảnh hưởng privilege và network.
4. Approval cũ chuyển INVALIDATED.
5. Không cấp JIT credential và không apply plan mới.
6. Hệ thống lưu diff giữa plan đã duyệt và plan hiện tại.
7. Security/platform reviewer đánh giá IAM/network effect.
8. Proposer tạo change request mới và evidence.
9. Approver duyệt payload mới.
10. Deployment service revalidate và chỉ áp dụng plan có digest khớp.

Nếu thay đổi chỉ là comment không tham gia rendering/execution và schema cho phép loại trừ, approval có thể vẫn hợp lệ. Quyết định classification cần có rule và audit.

## 19. Mẫu record approval và exception

### Approval record

~~~yaml
approval:
  id: "APR-0001"
  schema_version: "1"
  subject:
    source_revision: "git:..."
    workflow_revision: "git:..."
    artifact_digest: "sha256:..."
    config_digest: "sha256:..."
    plan_digest: "sha256:..."
  scope:
    environment: "production"
    targets:
      - "cluster-a/namespace/service-a"
    actions:
      - "deploy"
  evidence:
    provenance_digest: "sha256:..."
    sbom_digest: "sha256:..."
    scan_report_digest: "sha256:..."
  policy:
    id: "production-release"
    version: "8"
  decision:
    approver: "authorized-principal"
    authority: "production-release-approval"
    result: "approved"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-14T12:00:00Z"
    nonce: "unique-request-id"
  payload_digest: "sha256:..."
~~~

### Exception/waiver record

~~~yaml
exception:
  id: "EXC-0001"
  control_id: "required-vulnerability-threshold"
  finding_id: "FIND-0001"
  subject:
    artifact_digest: "sha256:..."
  scope:
    service: "service-a"
    environment: "production"
    actions:
      - "release"
  risk:
    owner: "authorized-risk-owner"
    rationale: "Documented temporary residual risk"
    compensating_controls:
      - "restricted-rollout"
      - "enhanced-runtime-monitoring"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-15T10:00:00Z"
  state:
    status: "active"
    revoked_at: null
    revocation_reason: null
  evidence_refs:
    - "risk-review"
    - "scan-report"
~~~

Đây là schema minh họa. Tổ chức cần định nghĩa canonicalization, signature, authoritative store, revocation API, schema validation và policy enforcement. Không lưu secret value hoặc credential trong record.

## 20. Checklist kiểm tra expiry và invalidation

- [ ] Approval và exception có ID, owner, scope, action và policy version.
- [ ] notBefore/expiresAt dùng UTC và có biên hiệu lực rõ ràng.
- [ ] Trusted time được dùng thay cho runner clock không đáng tin.
- [ ] Expiry được kiểm tra tại thời điểm publish/promote/sign/deploy.
- [ ] Revocation được kiểm tra ngay trước side effect.
- [ ] Approval payload bind source, workflow, artifact, config, plan và target theo action.
- [ ] Artifact được định danh bằng digest, không chỉ bằng tag/version.
- [ ] Evidence tham chiếu đúng subject và còn freshness.
- [ ] Material input change làm invalidation hoặc yêu cầu review theo policy.
- [ ] Metadata-only exception được định nghĩa trong schema.
- [ ] Approver/risk owner authority còn hợp lệ tại thời điểm thực thi.
- [ ] Policy compatibility và revoked version có rule rõ ràng.
- [ ] Retry/resume kiểm tra lại expiry, revoke, subject và scope.
- [ ] Cache có TTL và revocation freshness giới hạn.
- [ ] Outage không biến UNKNOWN thành VALID.
- [ ] Revoke giữa rollout dừng wave tiếp theo và xử lý credential.
- [ ] Audit lưu reason code, digest, time source, actor và execution ID.
- [ ] Renewal tạo record mới, không sửa lịch sử hoặc gia hạn ngầm.
- [ ] Đã kiểm thử boundary time, clock skew, mutation, replay, stale evidence và revoke.

Kiểm tra ngoại lệ hết hạn và thay đổi đầu vào làm mất hiệu lực phê duyệt bảo đảm quyết định bảo mật vẫn gắn với đúng nội dung và đúng thời điểm. Approval/waiver cần có validity window, subject, scope, policy và owner rõ ràng; validator phải kiểm tra expiry, revocation, authority, evidence freshness và digest ngay trước hành động đặc quyền. Khi input material thay đổi, record cũ phải bị invalidated và quy trình review được chạy lại. Khi trạng thái không thể xác minh, pipeline giữ hành động ở trạng thái chờ hoặc từ chối theo policy. Cách làm này ngăn approval cũ bị tái sử dụng cho artifact, cấu hình, quyền hoặc môi trường khác và tạo audit đủ để giải thích vì sao một hành động được cho phép hay bị chặn.
