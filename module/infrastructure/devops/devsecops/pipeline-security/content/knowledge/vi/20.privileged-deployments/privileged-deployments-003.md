# Phê duyệt gắn với đúng gói, cấu hình và phạm vi thay đổi

Triển khai đặc quyền có thể thay đổi trạng thái production, dữ liệu, quyền truy cập, network policy hoặc tài nguyên hạ tầng. Vì vậy, approval không nên chỉ xác nhận chung rằng “release này được phép triển khai”. Người phê duyệt cần biết chính xác **gói nào**, **cấu hình nào**, **thay đổi nào**, **trên môi trường và tài nguyên nào**, trong **thời hạn nào** được chấp thuận.

Một approval có giá trị khi nó gắn với một subject bất biến và một phạm vi thực thi xác định. Subject thường gồm artifact/package digest, deployment configuration revision hoặc digest, manifest/chart, source revision và các evidence bắt buộc. Phạm vi thay đổi gồm environment, cluster/account, namespace, resource, action, change diff, migration, network/IAM effect và thời gian được phép thực hiện. Nếu bất kỳ thành phần nào thay đổi sau khi duyệt, quyết định cũ không còn chứng minh rằng thay đổi mới đã được xem xét.

Cần tách ba vai trò: người tạo candidate, người phê duyệt và service thực thi. Approver xác nhận payload thay đổi; policy engine kiểm tra approval có đúng subject, đúng scope và còn hiệu lực; deployment service nhận credential ngắn hạn để thực hiện đúng payload đã duyệt. Không để workflow có thể tự sửa artifact hoặc manifest sau approval rồi dùng lại trạng thái đã duyệt.

Bài học này hướng dẫn ràng buộc approval với package, cấu hình và phạm vi thay đổi trong pipeline CI/CD. Nội dung bao gồm artifact identity, configuration identity, change diff, approval payload, approver authorization, separation of duties, hết hạn/thu hồi, just-in-time privilege, kiểm soát multi-artifact, audit và kiểm thử chống tái sử dụng approval sai ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao approval phải gắn với nội dung và phạm vi cụ thể.
- Xác định package identity bằng digest và các manifest liên quan.
- Xác định configuration identity bằng revision/digest và cách xử lý secret reference.
- Xây dựng change scope gồm environment, resource, action, diff và thời hạn.
- Tạo approval payload có thể chuẩn hóa, ký hoặc lưu bằng chứng bất biến.
- Xác minh approver identity, quyền phê duyệt và separation of duties.
- Vô hiệu hóa approval khi artifact, config, scope hoặc policy thay đổi.
- Cấp quyền triển khai đặc quyền theo cơ chế just-in-time và least privilege.
- Kiểm soát approval cho deployment gồm nhiều package hoặc nhiều loại tài nguyên.
- Ghi audit record và kiểm thử các trường hợp approval hợp lệ, sai subject, hết hạn hoặc bị replay.

## 1. Vì sao approval phải gắn với đúng subject

### Approval chung chung không xác định được điều đã duyệt

Một yêu cầu như “approve release 4.2” có thể không đủ rõ. Tag 4.2 có thể trỏ đến digest khác; manifest triển khai có thể thay đổi image, replica count, service account hoặc network policy; một Helm chart có thể render ra resource khác khi values thay đổi. Nếu approval chỉ lưu tên release hoặc số change ticket, hệ thống không chứng minh được người duyệt đã xem đúng nội dung thực tế được thực thi.

Các tình huống dễ gây nhầm:

- Artifact được scan và duyệt, sau đó package cùng version bị ghi đè.
- Image tag được di chuyển sang digest mới.
- Deployment manifest thay đổi image hoặc command sau khi approval.
- Helm values hoặc Kustomize overlay đổi sau khi người duyệt xem diff.
- Secret reference chuyển sang secret version khác.
- Scope ban đầu chỉ có một namespace nhưng job thực thi thêm namespace khác.
- Thời gian approval hết hạn nhưng pipeline vẫn dùng trạng thái cũ.
- Một approval của staging bị dùng lại cho production.
- Approval của một change request bị sao chép sang run hoặc repository khác.

Approval cần xác định nội dung và phạm vi đủ chi tiết để ngăn những trường hợp đó.

### Approval là một quyết định có điều kiện

Approval không phải quyền truy cập vĩnh viễn và không tự cấp credential. Nó là bằng chứng rằng một principal có thẩm quyền đã chấp thuận một payload trong phạm vi nhất định, theo policy version và thời điểm cụ thể.

Các thành phần cần phân biệt:

- **Review:** người có chuyên môn xem diff, rủi ro và bằng chứng.
- **Approval:** quyết định chấp thuận subject/scope cụ thể.
- **Authorization:** policy xác định principal có được phép thực hiện hành động hay không.
- **Execution:** deployment service thực hiện thay đổi bằng identity có quyền phù hợp.
- **Audit:** ghi lại nội dung, quyết định và hành động đã xảy ra.

Một người có thể review nhưng không có quyền approve production. Một approval hợp lệ cũng không thay thế kiểm tra authorization của deployment service.

### Ràng buộc nhiều chiều

Approval nên gắn tối thiểu với:

1. Artifact/package digest.
2. Deployment configuration revision/digest.
3. Change diff hoặc change-set identity.
4. Environment và target resource scope.
5. Action được phép.
6. Policy version và required evidence.
7. Approver identity và thời điểm.
8. Expiry/validity window và nonce hoặc request ID.

Với thay đổi phức tạp, cần thêm migration, dependency, rollout strategy, rollback plan và maintenance window.

## 2. Xác định package identity

### Dùng digest thay cho tag mutable

Tên package và version giúp tìm artifact, nhưng không phải lúc nào cũng khóa nội dung. Với container image, deployment nên tham chiếu digest của manifest hoặc image index. Với package/archive, dùng checksum/digest trên file cuối cùng và tọa độ registry.

Ví dụ:

```yaml
image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
```

Tag như v4.2.0, stable hoặc production có thể được lưu để tra cứu, nhưng approval phải tham chiếu digest bất biến. Nếu tag thay đổi sau approval, deployment service vẫn phải dùng digest đã duyệt hoặc từ chối.

### Xác định đúng loại digest

Với OCI image, cần hiểu khác biệt giữa:

- Image index digest: định danh tập manifest đa nền tảng.
- Platform manifest digest: định danh image cụ thể cho OS/architecture.
- Config digest: định danh cấu hình image.
- Layer digest: định danh từng layer.

Approval có thể tham chiếu image index, platform manifest hoặc cả hai tùy cách runtime pull. Nếu production chạy nhiều kiến trúc, record cần đủ thông tin để xác định manifest thực tế được triển khai.

Với package manager, ghi ecosystem, registry, namespace, package name, version và checksum. Không chấp nhận package chỉ vì tên/version trùng nếu checksum khác.

### Gắn bằng chứng supply chain với cùng digest

Provenance, signature, SBOM, vulnerability scan và test report cần tham chiếu đúng subject digest. Approval payload có thể chứa reference hoặc digest của các evidence này.

- Provenance xác nhận source, builder và materials.
- Signature xác nhận signer theo trust policy.
- SBOM mô tả thành phần của artifact.
- Scan report mô tả kết quả đánh giá artifact.
- Test attestation liên kết kết quả test với candidate.

Nếu bất kỳ evidence nào tham chiếu digest khác, approval không được áp dụng cho artifact đang triển khai.

## 3. Xác định configuration identity

### Cấu hình triển khai cũng là một phần của subject

Cùng một image có thể tạo ra hành vi khác khi manifest, chart values, environment variables, IAM binding hoặc network policy thay đổi. Vì vậy, approval cần khóa cấu hình mà deployment service sẽ áp dụng.

Có thể dùng:

- Git commit của repository deployment configuration.
- Digest của manifest bundle đã canonicalize.
- Chart package/version và digest.
- Kustomize base/overlay revision.
- Terraform plan hoặc plan artifact digest.
- Rendered manifest digest sau khi áp dụng đúng values.
- Policy/config revision của admission controller hoặc deployment platform.

Chỉ lưu tên file hoặc branch là không đủ vì file có thể thay đổi sau khi duyệt.

### Render trước khi xin approval

Với Helm, Kustomize hoặc template engine, nội dung được triển khai là output sau render. Review nên hiển thị:

- Template/chart version và digest.
- Values/overlay revision.
- Rendered manifest hoặc plan.
- Resource được tạo, sửa, xóa.
- Image digest và command/entrypoint liên quan.
- Service account, role binding và permission thay đổi.
- Network policy, ingress/egress và exposure.
- Persistent volume, storage class và data migration.
- Các hook hoặc lifecycle action.

Approval cần gắn với rendered output hoặc plan digest, không chỉ với template đầu vào. Nếu renderer version hoặc biến môi trường ảnh hưởng output, ghi lại chúng trong build/deployment record.

### Secret không được đưa vào approval payload

Không đưa secret value, private key, password hoặc token vào diff, approval record hay audit log. Thay vào đó, ràng buộc với:

- Secret manager path/reference.
- Secret version ID nếu nền tảng hỗ trợ.
- Workload identity hoặc secret binding.
- Policy cho phép secret class đó ở environment.
- Quy tắc rotation/expiry nếu secret có thể thay đổi trong thời gian triển khai.

Nếu secret được resolve động và không có version cố định, ghi reference cùng policy/rotation context; deployment record ghi version thực tế được sử dụng nếu nền tảng cung cấp, không ghi giá trị. Nếu thay đổi secret version làm thay đổi rủi ro hoặc quyền của workload, yêu cầu approval mới theo policy.

### Cấu hình ngoài manifest

Một số tham số được lưu trong control plane, feature flag service, service mesh hoặc cloud console. Nếu chúng ảnh hưởng đến deployment, cần đưa revision hoặc snapshot identity vào change scope. Không giả định rằng approval của manifest bao phủ mọi cấu hình ngoài Git.

## 4. Xác định phạm vi thay đổi (change scope)

### Scope phải chỉ rõ nơi và hành động

Một change scope tối thiểu cần xác định:

- Environment: staging, pre-production hoặc production.
- Cloud account/subscription/project.
- Cluster hoặc region.
- Namespace hoặc resource group.
- Service/application.
- Resource type và resource name.
- Action: create, update, delete, scale, migrate, expose, grant permission.
- Thời gian bắt đầu và kết thúc.
- Rollout strategy và giới hạn blast radius.

Tránh scope rộng như production, all clusters hoặc wildcard resource nếu thay đổi chỉ cần một service/namespace. Nếu nhiều target thực sự cần thiết, liệt kê rõ từng target hoặc dùng inventory snapshot có digest.

### Change diff cần có ngữ nghĩa

Diff văn bản không phải lúc nào cũng cho thấy tác động thực tế. Ví dụ, thay một label có thể không rủi ro; thay serviceAccountName, IAM role, network ingress hoặc persistent volume có thể mở quyền hoặc tác động dữ liệu lớn.

Phân loại change diff theo:

- Artifact identity: image/package digest thay đổi.
- Runtime behavior: command, args, env, port, probe.
- Privilege: service account, role, capability, security context.
- Network: ingress, egress, load balancer, public exposure.
- Data: schema migration, storage, backup, retention.
- Availability: replicas, autoscaling, rollout strategy.
- Configuration: feature flag, endpoint, resource limit.
- Platform: cluster, region, account hoặc namespace.

Policy có thể yêu cầu approver chuyên biệt cho nhóm thay đổi có rủi ro cao.

### Xác định dependency và thứ tự thực thi

Một deployment có thể tác động nhiều service hoặc resource phụ thuộc. Change scope cần ghi:

- Các component được cập nhật.
- Migration hoặc hook chạy trước/sau.
- Resource bị tạo, sửa hoặc xóa.
- Tác động đến consumer và dependency.
- Thứ tự rollout và điều kiện dừng.
- Rollback compatibility.

Nếu job phát hiện thêm resource ngoài scope trong lúc thực thi, dừng và yêu cầu approval mới. Không tự mở rộng scope chỉ vì tool plan/render phát hiện thêm thay đổi.

## 5. Tạo approval payload bất biến

### Payload là đối tượng người duyệt chấp thuận

Trước khi xin approval, tạo một payload canonical chứa subject, scope và evidence. Payload có thể được biểu diễn dưới dạng JSON hoặc một cấu trúc dữ liệu có schema version. Các field cần ổn định để hash/signature không thay đổi do thứ tự key, whitespace hoặc cách serialize.

Ví dụ cấu trúc logic:

```json
{
  "schemaVersion": "1",
  "changeId": "CHG-2026-00421",
  "environment": "production",
  "subject": {
    "artifact": {
      "repository": "release/service-a",
      "digest": "sha256:..."
    },
    "deploymentConfig": {
      "revision": "git:...",
      "renderedDigest": "sha256:..."
    }
  },
  "scope": {
    "cluster": "prod-cluster-a",
    "namespace": "service-a",
    "resources": ["deployment/service-a"],
    "actions": ["update"]
  },
  "evidence": {
    "provenanceDigest": "sha256:...",
    "sbomDigest": "sha256:...",
    "scanReportDigest": "sha256:..."
  },
  "policy": {
    "id": "production-deploy",
    "version": "7"
  },
  "validity": {
    "notBefore": "...",
    "expiresAt": "...",
    "nonce": "..."
  }
}
```

Đây là ví dụ schema minh họa, không phải format tiêu chuẩn của nhà cung cấp. Tổ chức cần định nghĩa schema, canonicalization, versioning và verifier. Không đưa secret value vào payload.

### Hash hoặc ký payload

Tính digest trên payload đã canonicalize. Approval record tham chiếu payload digest và lưu principal/decision. Nếu hệ thống hỗ trợ chữ ký số hoặc signed attestation, ký quyết định bằng identity của approver hoặc approval service.

Mục tiêu là bảo đảm rằng sau khi duyệt, không thể âm thầm thay:

- Artifact digest.
- Config revision/rendered digest.
- Change diff.
- Environment/resource scope.
- Action.
- Policy version.
- Expiry hoặc approver context.

Nếu payload thay đổi dù chỉ một field có ý nghĩa bảo mật, digest sẽ khác và approval cũ không còn khớp.

### Hiển thị nội dung dễ hiểu cho approver

Không yêu cầu người duyệt tự đọc một chuỗi hash. UI hoặc approval request nên hiển thị:

- Service và environment.
- Package/version/digest rút gọn có thể mở chi tiết.
- Config revision và rendered diff.
- Resource/action bị ảnh hưởng.
- Các quyền IAM/network/data thay đổi.
- Scan/provenance summary và exception.
- Change ticket, rollout window và rollback plan.
- Thời hạn approval.

UI có thể hiển thị tóm tắt, nhưng record máy đọc phải giữ payload đầy đủ và digest để verifier kiểm tra.

## 6. Xác thực và thẩm quyền của approver

### Identity phải được xác minh

Approval cần được liên kết với principal đã xác thực:

- User hoặc group identity từ identity provider.
- MFA hoặc authentication assurance theo policy.
- Role được phép approve loại thay đổi đó.
- Environment và project scope mà principal quản lý.
- Thời điểm xác thực và session context.
- Delegation/acting-on-behalf-of nếu có.

Không chấp nhận username hoặc tên hiển thị do workflow tự truyền mà không xác minh với identity provider.

### Separation of duties

Với production hoặc thay đổi đặc quyền cao:

- Người tạo change không tự phê duyệt nếu policy yêu cầu độc lập.
- Người có quyền sửa artifact/config không được tự cấp approval cho chính thay đổi đó.
- Approver không nên dùng cùng credential với deployment service.
- Người quản trị policy không tự phê duyệt việc hạ policy.
- Có thể yêu cầu hai approver cho thay đổi IAM, public exposure hoặc data migration lớn.

Tách vai trò giúp giảm khả năng một principal vừa thay đổi payload vừa tự cho phép payload đó.

### Approver đủ thẩm quyền theo loại thay đổi

Không phải mọi approver đều có thể duyệt mọi thay đổi. Ví dụ:

| Nhóm thay đổi | Approver phù hợp |
|---|---|
| Application release thông thường | Service owner/release approver |
| IAM role hoặc service account privilege | Security/IAM owner |
| Network exposure hoặc ingress public | Network/security owner |
| Database/schema migration | Data owner/DBA |
| Production infrastructure | Platform/infrastructure owner |
| Exception security policy | Risk owner/security approver |
| Break-glass | Incident commander và approver độc lập theo policy |

Approval từ một role không có thẩm quyền không được chấp nhận chỉ vì workflow nhận được trạng thái approved.

## 7. Trạng thái và vòng đời approval

### Các trạng thái rõ ràng

| Trạng thái | Ý nghĩa | Hành vi |
|---|---|---|
| DRAFT | Payload đang được chuẩn bị | Không thể thực thi |
| PENDING | Đã gửi yêu cầu duyệt | Chờ principal đủ thẩm quyền |
| APPROVED | Payload cụ thể được chấp thuận | Có thể tiếp tục preflight, chưa tự cấp quyền |
| REJECTED | Approver từ chối | Không thực thi |
| EXPIRED | Hết thời hạn | Yêu cầu mới |
| REVOKED | Approval bị thu hồi | Không thực thi |
| INVALIDATED | Subject/scope/policy thay đổi | Tạo payload và approval mới |
| EXECUTED | Hành động đúng payload đã hoàn tất | Lưu deployment record |

APPROVED không phải trạng thái vĩnh viễn. Deployment service cần kiểm tra lại approval ngay trước khi thực thi, gồm expiry, revocation, subject digest và scope.

### Hết hạn và cửa sổ triển khai

Approval cần có notBefore và expiresAt hoặc một change window rõ ràng. Nếu deployment không bắt đầu trong thời hạn, yêu cầu duyệt lại. Nếu deployment bắt đầu trong cửa sổ nhưng kéo dài quá giới hạn, policy cần xác định có được hoàn tất hay phải dừng an toàn.

Không dùng timestamp do runner tự đặt nếu không đáng tin cậy. Dùng clock của control plane và ghi thời gian UTC.

### Một approval chỉ được dùng cho đúng request

Dùng request ID hoặc nonce duy nhất để chống replay. Một approval có thể cho phép nhiều lần retry idempotent của cùng một deployment request nếu payload và operation ID không đổi; nó không được dùng cho một release hoặc scope khác.

Nếu cần triển khai nhiều cluster, có thể tạo một approval payload liệt kê chính xác tất cả cluster/resource hoặc tạo approval riêng cho từng đợt. Không để một nonce/approval có thể mở rộng tùy ý sang target mới.

### Thu hồi approval

Approval có thể bị revoke khi:

- Phát hiện artifact bị compromise hoặc quarantine.
- Có vulnerability mới vượt ngưỡng.
- Change window bị hủy.
- Config hoặc scope thay đổi.
- Approver mất vai trò hoặc session bị nghi ngờ.
- Policy version bị thu hồi.
- Incident commander yêu cầu dừng.
- Target environment không còn an toàn.

Deployment service phải kiểm tra trạng thái revoke gần thời điểm thực thi, không chỉ lúc request được tạo.

## 8. Vô hiệu hóa approval khi subject hoặc scope thay đổi

### Thay đổi nào buộc phải duyệt lại

Approval cũ phải được invalidate khi thay đổi một thành phần ảnh hưởng đến nội dung hoặc phạm vi:

- Artifact digest hoặc platform manifest.
- Package version/repository.
- Deployment config revision hoặc rendered digest.
- Helm values, Kustomize overlay hoặc Terraform plan.
- Resource list, namespace, cluster, region hoặc account.
- Action được thực hiện.
- IAM/network/data permission.
- Migration hoặc rollout strategy.
- Change window hoặc expiry.
- Policy version nếu policy yêu cầu reapproval.
- Secret reference/version khi thay đổi làm tăng quyền hoặc thay đổi rủi ro.

Một thay đổi comment hoặc metadata không ảnh hưởng thực thi có thể không cần approval mới nếu canonicalization và policy loại bỏ field đó rõ ràng. Không tự loại bỏ field khỏi payload chỉ để giữ approval.

### Recompute trước khi deploy

Ngay trước khi cấp quyền đặc quyền:

1. Lấy artifact theo digest đã duyệt.
2. Lấy deployment config revision đã duyệt.
3. Render lại manifest/plan bằng toolchain và inputs được pin.
4. Tính rendered digest và change-set digest.
5. So sánh với approval payload.
6. Xác minh approval còn hiệu lực và chưa bị revoke.
7. Xác minh environment/resource/action vẫn khớp.
8. Kiểm tra evidence và policy version.
9. Chỉ thực thi nếu toàn bộ binding khớp.

Nếu bất kỳ binding nào khác, chuyển INVALIDATED và yêu cầu approval mới.

### Ngăn TOCTOU giữa approval và execution

Một lỗi phổ biến là review một plan, rồi deployment job chạy lại plan từ state hoặc config đã thay đổi. Để tránh:

- Lưu plan artifact bất biến hoặc canonical rendered manifest.
- Approval tham chiếu digest của plan/render output.
- Deployment service áp dụng đúng plan đã duyệt.
- Nếu cần regenerate plan, so sánh digest và xin approval lại khi khác.
- Pin provider/plugin version và state snapshot phù hợp.
- Revalidate resource inventory và target identity ngay trước execution.

Không dùng một approval cho ý định chung rồi cho phép deployment engine tự tính một thay đổi khác.

## 9. Ràng buộc approval với change diff và risk

### Diff phải được phân tích theo tác động

Một diff có thể thay đổi nhiều hơn nội dung file. Gate cần phân tích resource-level diff và tác động:

- Resource được tạo, cập nhật hoặc xóa.
- Image digest, command, entrypoint và environment.
- Service account, IAM role, policy attachment.
- Network route, firewall, security group, ingress/egress.
- Storage, volume, retention và backup.
- Database schema, migration và data transformation.
- Public endpoint, DNS và certificate.
- Autoscaling, availability zone và rollout settings.

Nếu diff chứa quyền mới hoặc exposure rộng hơn, yêu cầu approver có thẩm quyền tương ứng.

### Phạm vi không được mở rộng trong execution

Deployment service chỉ được phép thao tác resource đã nằm trong scope. Nếu API hoặc controller phát hiện thêm resource phụ thuộc, cần kiểm tra policy xem đó có phải side effect được mô tả trước hay là thay đổi mới.

- Side effect đã định nghĩa trong plan có thể được đưa vào payload.
- Resource phát sinh ngoài dự kiến phải pause/block.
- Không tự động thêm wildcard để deployment thành công.
- Không bỏ qua resource deletion hoặc permission change vì chúng nằm trong output phụ.

### Change ticket phải liên kết với payload

Change ticket hỗ trợ quản lý quy trình nhưng không thay thế payload binding. Ticket cần lưu reference đến:

- Approval request ID.
- Artifact digest.
- Config/plan digest.
- Environment và resource scope.
- Approver identity.
- Policy version.
- Execution/deployment ID.

Nếu ticket được cập nhật sau approval, hệ thống cần xác định thay đổi đó có ảnh hưởng subject/scope hay không. Ticket status approved một mình không đủ để cho phép deployment.

## 10. Cấp quyền triển khai đặc quyền sau approval

### Approval không tự cấp quyền lâu dài

Sau khi policy engine xác minh approval, hệ thống có thể cấp workload identity hoặc credential ngắn hạn cho deployment service. Quyền nên giới hạn theo:

- Environment/account/cluster.
- Namespace/resource group.
- Resource/action đã duyệt.
- Thời hạn và audience.
- Deployment run/request ID.
- Artifact/config payload digest.

Không cấp quyền admin toàn cluster nếu thay đổi chỉ cập nhật một deployment trong một namespace.

### Just-in-time privilege

Một quy trình JIT điển hình:

1. Pipeline tạo approval payload.
2. Approver xác nhận payload qua identity đã xác thực.
3. Policy engine xác minh identity, role, scope, expiry và evidence.
4. Credential broker cấp token ngắn hạn cho deployment service.
5. Deployment service gửi payload digest và request ID khi thực thi.
6. API gateway/admission layer kiểm tra token và scope.
7. Khi hoàn tất hoặc hết hạn, token bị thu hồi/không còn hiệu lực.
8. Audit liên kết approval, token grant và resource changes.

Credential không nên xuất hiện trong job build hoặc pull request. Approval không được phép biến thành token dùng lại cho các thao tác khác.

### Tách approver identity khỏi executor identity

Approver chứng minh quyết định; executor chứng minh danh tính workload đang thực hiện. Cả hai phải được ghi lại riêng. Không chia sẻ user token của approver với runner. Deployment service chỉ nhận credential do broker cấp sau khi kiểm tra approval.

## 11. Approval cho deployment nhiều artifact và nhiều service

### Tất cả subject phải được liệt kê

Một release có thể bao gồm:

- Nhiều container image.
- Helm chart và values.
- Operator/controller.
- Migration job.
- Sidecar hoặc init container.
- Infrastructure module/plan.
- Policy bundle hoặc configuration package.

Approval cần gắn với manifest tổng hợp (release bundle) có danh sách digest từng thành phần. Mỗi component cần evidence riêng hoặc một attestation tổng hợp liên kết rõ ràng với từng subject.

Nếu một image được thay đổi, approval của bundle phải được invalidate hoặc tính lại theo policy. Không giữ approval của release bundle cũ khi một thành phần mới được thay thế.

### Thứ tự và dependency

Ghi rõ thứ tự triển khai và dependency:

- Database migration trước hay sau application rollout.
- CRD/operator cần được cài trước workload nào.
- Network/IAM policy cần thay đổi ở giai đoạn nào.
- Component nào có thể rollback độc lập.
- Thành phần nào không thể rollback sau khi thay đổi dữ liệu.

Approver cần thấy tác động liên thành phần và blast radius, không chỉ danh sách package.

### Approval theo đợt rollout

Có thể chia production rollout theo region/canary/wave. Mỗi wave cần scope và điều kiện cụ thể. Một approval có thể bao phủ nhiều wave nếu payload liệt kê tất cả target, giới hạn tỷ lệ rollout và thời hạn; nếu target hoặc strategy thay đổi ngoài payload, yêu cầu duyệt lại.

## 12. Kiểm soát policy và workflow approval

### Enforcement phải độc lập với workflow chưa tin cậy

Không để một điều kiện trong workflow là lớp bảo vệ duy nhất. Người có thể sửa workflow hoặc runner environment có thể bỏ qua điều kiện đó.

Enforcement nên đặt tại:

- Approval service có identity và audit riêng.
- Policy engine kiểm tra payload digest.
- Credential broker cấp JIT privilege.
- Deployment API kiểm tra approval token/scope.
- Admission controller xác minh artifact và deployment policy.
- Cloud IAM condition hoặc role session policy giới hạn resource/action.
- GitOps controller chỉ áp dụng revision đã được phê duyệt.

Mọi đường deploy, bao gồm CLI, manual dispatch, scheduled job, GitOps và break-glass, phải đi qua enforcement boundary tương đương.

### Bảo vệ thay đổi policy

Policy định nghĩa ai được approve và điều gì cần duyệt. Thay đổi policy có thể làm mất hiệu lực separation of duties hoặc mở rộng scope.

- Policy có version và owner.
- Thay đổi policy cần review độc lập.
- Policy bundle được ký hoặc lưu bất biến.
- Approval payload ghi policy version.
- Thay đổi policy có hiệu lực với approval đang chờ theo quy tắc rõ ràng.
- Không cho deployment workflow tự sửa policy để vượt gate.

Nếu policy version bị thu hồi, các approval dựa trên version đó có thể phải invalidate.

### Không chấp nhận approval ngoài kênh được công nhận

Một lời nhắn trong chat, email hoặc comment không tự động là approval nếu hệ thống không xác minh identity, payload và thời điểm. Nếu tổ chức hỗ trợ kênh phê duyệt phụ, phải có cơ chế xác thực, liên kết payload digest và audit tương đương.

## 13. Ví dụ: approval production gắn với image, manifest và scope

Giả sử service A cần cập nhật image và tăng replicas trong production namespace. Pipeline tạo một change-set gồm image digest, deployment manifest và phạm vi resource.

Quy trình:

1. Build job tạo image và ghi digest.
2. Scanner, provenance verifier và SBOM service tạo evidence tham chiếu digest.
3. Deployment pipeline render manifest bằng chart/values đã pin.
4. Diff xác định chỉ cập nhật deployment/service A và replicas trong namespace đã định.
5. Policy engine phân loại thay đổi, kiểm tra IAM/network/data side effect.
6. Approval payload ghi image digest, chart digest, rendered manifest digest, cluster, namespace, resource, action, change ticket, policy version và expiry.
7. Approver xác thực MFA và xem summary/diff cùng evidence.
8. Approval service ghi quyết định gắn với payload digest và nonce.
9. Ngay trước deploy, service render/verify lại manifest, kiểm tra image/config/scope và approval status.
10. Credential broker cấp token ngắn hạn chỉ cho update resource đã duyệt.
11. Deployment service áp dụng đúng manifest/plan.
12. Admission layer kiểm tra image digest và policy.
13. Deployment record ghi approver, executor, token grant, digest, config revision và resource changes.
14. Nếu manifest, digest hoặc target thay đổi sau bước 7, approval bị invalidate và yêu cầu duyệt lại.

Mô hình luồng:

```mermaid
flowchart TD
    A["Build artifact + digest"] --> B["Create provenance, SBOM and scan evidence"]
    B --> C["Render deployment config and change diff"]
    C --> D["Create canonical approval payload"]
    D --> E["Verify approver identity and authority"]
    E --> F{"Approve exact payload?"}
    F -->|No| R["Reject / revise change"]
    F -->|Yes| G["Store approval bound to payload digest"]
    G --> H["Recompute artifact, config and scope"]
    H --> I{"All bindings still match?"}
    I -->|No| X["Invalidate approval; request new review"]
    I -->|Yes| J["Issue scoped JIT credential"]
    J --> K["Execute exact approved plan"]
    K --> L["Admission check and deployment audit"]
```

## 14. Audit và bằng chứng phê duyệt

### Approval record cần lưu

Một approval record nên chứa:

- Approval request ID và payload digest.
- Schema version và canonicalization method.
- Artifact/package coordinate và digest.
- Configuration revision/rendered digest.
- Change diff/plan digest.
- Environment, target resource và actions.
- Change ticket/incident reference.
- Evidence references và digests.
- Policy ID/version.
- Approver principal, role, authentication context và decision.
- Thời điểm tạo, phê duyệt, hết hạn hoặc thu hồi.
- Nonce/request ID và execution ID.
- Lý do reject/waiver nếu có.

Không lưu secret value, token hoặc private key. Record cần được bảo vệ khỏi sửa/xóa bởi pipeline executor.

### Deployment record liên kết approval với thực tế

Sau thực thi, ghi:

- Approval request ID và payload digest đã dùng.
- Executor identity và credential grant ID.
- Artifact digest thực tế được runtime nhận.
- Configuration/plan digest thực tế được áp dụng.
- Resource changes thực tế.
- Environment, cluster, namespace và rollout wave.
- Kết quả health check và admission decision.
- Thời gian bắt đầu/kết thúc.
- Rollback event nếu có.

So sánh intended change với actual change. Nếu actual change vượt scope, tạo incident và dừng các bước tiếp theo.

### Audit phải chống sửa đổi

Lưu record trong hệ thống có retention và quyền ghi/xóa tách biệt. Dùng append-only log, signed event hoặc tamper-evident storage nếu phù hợp. Approval service, credential broker và deployment controller nên có correlation ID để nối các sự kiện.

## 15. Xử lý approval sai, hết hạn hoặc bị replay

### Approval không khớp subject

Nếu artifact digest hoặc config digest khác payload:

- Từ chối execution.
- Đánh dấu approval INVALIDATED.
- Lưu digest cũ và mới.
- Tạo payload mới và yêu cầu review lại.

Không tự cập nhật digest trong approval record để đồng bộ với artifact mới.

### Approval hết hạn hoặc bị thu hồi

Kiểm tra expiry và revocation ngay trước khi cấp credential và ngay tại enforcement point nếu có thể. Nếu approval bị revoke trong lúc rollout, dừng wave tiếp theo và đánh giá trạng thái resource đã thay đổi.

### Replay và duplicate request

Dùng nonce/request ID duy nhất và ràng buộc approval với một execution intent. Với retry do network timeout, idempotency key cho phép truy vấn trạng thái hoặc tiếp tục cùng một operation mà không tạo side effect mới.

Một approval không được dùng lại cho:

- Release khác.
- Digest khác.
- Config revision khác.
- Environment khác.
- Resource ngoài scope.
- Action khác.
- Change window khác.

Nếu cần triển khai lại cùng nội dung sau khi lần trước thất bại, policy phải xác định đó là retry cùng execution hay request mới cần approval mới.

## 16. Xử lý sự cố và break-glass

### Khi phát hiện approval bị lạm dụng

1. Dừng promotion/deployment tiếp theo.
2. Thu hồi credential JIT còn hiệu lực.
3. Xác định payload digest, approver, executor và resource changes.
4. Kiểm tra approval record, authentication context và audit event.
5. Xác định artifact/config/scope có bị thay sau approval không.
6. Cô lập runner hoặc service có dấu hiệu compromise.
7. Kiểm tra deployment thực tế và quyết định rollback/containment.
8. Thu hồi approval và policy exception liên quan.
9. Xoay vòng credential nếu identity bị lộ.
10. Bảo toàn bằng chứng và cập nhật test regression.

### Break-glass phải có payload giới hạn

Trong incident, có thể cần hành động khẩn cấp. Break-glass vẫn cần:

- Incident ID và lý do.
- Principal được xác minh.
- Resource/action cụ thể.
- Artifact digest và config identity nếu có thể.
- Thời hạn credential ngắn.
- Approver độc lập hoặc incident commander.
- Audit riêng và review hậu kiểm.

Không dùng break-glass để bỏ qua việc xác định target hoặc cho phép quyền admin vô thời hạn. Nếu không thể ràng buộc chính xác subject/scope, phải ghi nhận rõ rủi ro và dùng quy trình incident cấp cao hơn.

### Review sau triển khai khẩn cấp

Sau khi khôi phục:

- Thu hồi quyền tạm thời.
- Đối chiếu payload đã duyệt với resource changes thực tế.
- Xác minh artifact digest runtime.
- Hoàn tất approval/change record còn thiếu theo quy trình hậu kiểm.
- Đánh giá tác động và xác định cần rollback không.
- Thêm kiểm soát ngăn lặp lại.

## 17. Kiểm thử approval binding

Kiểm thử trên staging hoặc sandbox với artifact và resource thử nghiệm. Mỗi test cần xác minh cả quyết định của approval service lẫn hành động thực tế của deployment API.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Artifact digest khớp payload và evidence | Có thể approve |
| Artifact tag giữ nguyên nhưng digest đổi | Approval bị invalidate |
| Deployment config revision thay đổi sau approval | Từ chối execution |
| Rendered manifest khác digest đã duyệt | Yêu cầu approval mới |
| Resource/namespace nằm ngoài scope | Deployment API từ chối |
| Action mới được thêm sau approval | Từ chối execution |
| Target cluster/account khác | Từ chối execution |
| Secret value bị đưa vào payload/log | Test bảo mật thất bại; không lưu dữ liệu |
| Secret reference/version đổi theo policy yêu cầu binding | Invalidate approval |
| Approver không có role phù hợp | Từ chối approval |
| Người tạo change tự approve trái separation policy | Từ chối |
| Approval hết hạn | Từ chối cấp credential |
| Approval bị revoke sau khi duyệt | Từ chối execution |
| Nonce/request ID đã dùng cho change khác | Từ chối replay |
| Retry cùng operation ID sau timeout | Không tạo side effect trùng |
| Policy version thay đổi và yêu cầu reapproval | Approval cũ invalidated |
| Actual plan phát sinh resource ngoài scope | Pause/block và ghi audit |
| Credential JIT cố thực hiện action khác | Authorization từ chối |
| Deployment dùng digest khác runtime record | Admission/audit phát hiện |
| Break-glass hết hạn | Credential không còn sử dụng được |

### Tiêu chí chấp nhận

- Approval payload có schema version và canonicalization xác định.
- Payload gắn artifact digest, config/plan digest và change scope.
- Secret value không xuất hiện trong approval payload hoặc log.
- Approver identity và authority được xác minh.
- Separation of duties được enforcement.
- Approval có expiry, revocation và chống replay.
- Bất kỳ thay đổi subject/scope quan trọng nào đều invalidate approval.
- Deployment service revalidate ngay trước execution.
- JIT credential chỉ có scope/action/time được duyệt.
- Admission/control plane enforce cùng subject và scope.
- Actual changes được so sánh với approved change-set.
- Audit record liên kết approval, executor, credential grant và runtime state.
- Các test sai digest, sai config, sai scope, hết hạn, replay và bypass đều đạt.

## 18. Checklist review approval cho triển khai đặc quyền

- [ ] Artifact được định danh bằng digest, không chỉ bằng tag/version.
- [ ] Package provenance, signature, SBOM và scan evidence tham chiếu đúng digest.
- [ ] Deployment configuration có revision/digest bất biến.
- [ ] Rendered manifest hoặc infrastructure plan được tạo trước approval.
- [ ] Change diff mô tả resource, action và tác động IAM/network/data.
- [ ] Scope ghi rõ environment, account/cluster, namespace, resource và thời hạn.
- [ ] Secret chỉ được tham chiếu bằng path/version/identity binding; không ghi secret value.
- [ ] Approval payload có schema version, canonicalization và digest.
- [ ] Approver identity, role, MFA và separation of duties được xác minh.
- [ ] Approval có expiry, revocation và nonce/request ID chống replay.
- [ ] Thay đổi artifact/config/scope/policy buộc reapproval theo policy.
- [ ] Deployment service re-render/revalidate đúng payload trước khi thực thi.
- [ ] Credential được cấp JIT, ngắn hạn và giới hạn theo resource/action.
- [ ] Mọi đường deploy và admission đều enforce approval binding.
- [ ] Multi-artifact release liệt kê đầy đủ digest và dependency.
- [ ] Actual change được so sánh với approved change-set.
- [ ] Audit lưu approver, executor, payload digest, credential grant và runtime digest.
- [ ] Break-glass có incident ID, scope, expiry, approver và hậu kiểm.
- [ ] Đã kiểm thử mismatch, replay, expiry, revoke, scope expansion và TOCTOU.

Phê duyệt gắn với đúng gói, cấu hình và phạm vi thay đổi giúp quyết định của con người có thể được thực thi chính xác. Artifact digest xác định nội dung được phát hành; configuration/plan digest xác định cách triển khai; change scope xác định nơi và hành động được phép; approval payload liên kết các yếu tố đó với approver, policy và thời hạn. Khi deployment service xác minh lại toàn bộ binding, nhận credential JIT và so sánh thay đổi thực tế với change-set đã duyệt, pipeline ngăn được việc thay package, mở rộng quyền hoặc chuyển sang target khác sau approval mà không có review mới.
