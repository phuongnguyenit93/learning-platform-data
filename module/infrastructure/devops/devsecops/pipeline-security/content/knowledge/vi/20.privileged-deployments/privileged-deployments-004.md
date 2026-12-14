# Kiểm tra lại khi nguồn đầu vào đổi sau thời điểm phê duyệt

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một quyết định phê duyệt triển khai chỉ có giá trị đối với tập đầu vào, artifact, cấu hình, danh tính và môi trường đã được đánh giá tại thời điểm phê duyệt. Nếu một trong các yếu tố đó thay đổi trước hoặc trong lúc triển khai, nội dung thực tế có thể khác với nội dung reviewer đã xem. Đây là rủi ro đặc biệt quan trọng với triển khai đặc quyền, vì job deploy thường có quyền thay đổi workload, hạ tầng, secret reference, network policy hoặc tài nguyên production.

Ví dụ, reviewer phê duyệt image digest A và một kế hoạch hạ tầng đã kiểm tra. Sau đó tag image bị di chuyển sang digest B, module Terraform được cập nhật, policy bundle thay đổi hoặc quyền của deployment identity được mở rộng. Nếu job vẫn dùng approval cũ, hệ thống có thể triển khai một thay đổi chưa được đánh giá. Một phê duyệt an toàn vì vậy phải được ràng buộc với một snapshot đầu vào có thể xác định; khi snapshot thay đổi, pipeline phải xác định phần nào cần kiểm tra lại và khi nào cần xin phê duyệt mới.

Bài học tập trung vào cách nhận diện thay đổi sau approval, tính fingerprint cho đầu vào, phân biệt thay đổi không ảnh hưởng với thay đổi trọng yếu, tái xác minh bằng chứng và kiểm soát thời điểm cấp quyền đặc quyền. Mục tiêu là bảo đảm thứ được triển khai vẫn khớp với nội dung và phạm vi đã được phê duyệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao approval phải gắn với một snapshot đầu vào cụ thể.
- Liệt kê các nguồn có thể thay đổi giữa lúc phê duyệt và lúc triển khai.
- Tạo input fingerprint từ artifact, source, manifest, plan, policy, identity và environment.
- Phân loại thay đổi thành không ảnh hưởng, cần xác minh lại hoặc làm mất hiệu lực approval.
- Thiết kế revalidation và reapproval theo mức độ tác động.
- Ngăn TOCTOU khi tag, dependency, IaC plan, quyền hoặc secret reference thay đổi.
- Giới hạn thời gian và phạm vi của deployment approval/credential đặc quyền.
- Lưu bằng chứng, audit và xử lý khi phát hiện đầu vào đã đổi.

## 1. Vì sao approval có thể hết hiệu lực?

Approval là quyết định dựa trên thông tin có tại một thời điểm. Reviewer có thể đã xem source commit, artifact digest, rendered manifest, IaC plan, policy version, environment và danh tính thực hiện. Nếu các dữ liệu này thay đổi sau khi reviewer phê duyệt, quyết định cũ không tự động bao phủ nội dung mới.

Các tình huống thường gặp:

- Image tag hoặc package version trỏ tới digest khác sau khi scan.
- Artifact được build lại hoặc đóng gói lại sau approval.
- Dependency, base image, action hoặc build tool được cập nhật.
- Helm values, Kustomize overlay, manifest hoặc deployment template thay đổi.
- Terraform/Pulumi plan được tạo lại sau khi state hoặc module thay đổi.
- Policy bundle, admission rule hoặc security threshold được cập nhật.
- Secret reference chuyển sang version mới hoặc credential scope thay đổi.
- Deployment role được cấp thêm quyền hoặc trust policy được nới rộng.
- Target environment, cluster, account, namespace hoặc region thay đổi.
- Approval đã quá hạn hoặc release bị revoke/quarantine sau khi duyệt.
- Một bước tự động chèn sidecar, thay image hoặc sửa manifest sau review.

Nếu pipeline chỉ lưu trạng thái “approved=true” mà không lưu đối tượng được duyệt, nó không thể chứng minh lần triển khai hiện tại còn nằm trong phạm vi quyết định ban đầu. Approval cần gắn với dữ liệu có thể so sánh và có cơ chế tự hết hiệu lực khi các thành phần quan trọng thay đổi.

## 2. Phân biệt approval với trạng thái của pipeline

Các trạng thái sau không đồng nghĩa:

| Trạng thái | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Checks passed | Các kiểm tra đã chạy đạt policy trên một tập input | Đã kiểm tra commit, artifact digest và policy version nào? |
| Approved | Người/workload có thẩm quyền chấp nhận một thay đổi cụ thể | Approval áp dụng cho digest, plan, target và thời hạn nào? |
| Ready to deploy | Điều kiện triển khai tại thời điểm hiện tại vẫn hợp lệ | Input fingerprint hiện tại có còn khớp approval không? |
| Deploy authorized | Identity đặc quyền được phép thực hiện hành động đã xác định | Token/role có scope và TTL phù hợp không? |
| Deployed | Hành động đã được thực hiện trên target | Runtime/infra state thực tế có khớp intent được duyệt không? |

Một job có thể có test PASS nhưng chưa được phê duyệt. Một release có thể được phê duyệt nhưng sau đó input thay đổi nên không còn ready. Một deployment identity có thể được cấp token nhưng deployment vẫn phải bị chặn nếu digest hoặc plan không khớp approval. Tách các trạng thái giúp pipeline không suy luận rằng một lần PASS cũ là giấy phép triển khai vô thời hạn.

## 3. Ràng buộc approval với snapshot đầu vào

Trước khi gửi yêu cầu phê duyệt, pipeline nên tạo một snapshot mô tả chính xác những gì sẽ được triển khai. Snapshot không nhất thiết là một file duy nhất; nó có thể là một tập manifest và reference bất biến được liên kết bằng một fingerprint tổng hợp.

Snapshot nên chứa các nhóm thông tin:

- Source repository, commit SHA, release ref và workflow revision.
- Artifact name, version, registry và digest.
- Provenance, signer identity, SBOM và kết quả security scan.
- Deployment manifest sau render và digest của cấu hình.
- IaC plan hoặc deployment plan đã tạo, cùng hash của plan.
- Module/provider/chart/action và dependency versions/digests.
- Policy bundle version và security gate result.
- Target environment, account, cluster, region, namespace và service.
- Deployment identity, role, trust policy version và permission scope.
- Secret/config references và version IDs, không chứa secret value.
- Thời điểm tạo snapshot, thời hạn approval và release/change ID.

Approval record cần tham chiếu snapshot ID hoặc fingerprint. Khi deploy, pipeline tạo fingerprint từ input hiện tại và so sánh với fingerprint đã được duyệt. Nếu không thể tính hoặc xác minh một thành phần bắt buộc, trạng thái phải là unverifiable; không mặc định là khớp.

### Approval không nên chỉ gắn với tên release

Tên như release-2026.12, service-api:3.4.0 hoặc production-plan không xác định nội dung bất biến. Cùng tên có thể được tái sử dụng, tag có thể di chuyển và plan có thể được tạo lại. Dùng digest, commit SHA, plan hash, policy version và target identity để ràng buộc quyết định.

## 4. Xác định các nguồn đầu vào có thể thay đổi

Trước khi thiết kế gate, lập danh mục nguồn đầu vào theo loại thay đổi và tác động của chúng.

| Nhóm | Ví dụ | Dấu hiệu thay đổi cần theo dõi |
|---|---|---|
| Source | Commit, submodule, Git LFS, generated source, release tag | Commit SHA hoặc source archive digest thay đổi. |
| Artifact | OCI image, package, binary, archive | Subject digest, signature hoặc provenance thay đổi. |
| Dependency | Lockfile, package registry, base image, plugin | Version, source, digest hoặc resolved graph khác. |
| Deployment config | Manifest, Helm chart/values, Kustomize overlay, startup args | Rendered output hoặc config digest thay đổi. |
| Infrastructure plan | Terraform/Pulumi plan, provider, module, state | Plan hash, resource action hoặc state serial khác. |
| Policy | Security policy, admission rule, exception, approval rule | Policy bundle version/digest hoặc decision logic khác. |
| Identity/access | OIDC claims, role, trust policy, permission boundary | Subject, audience, scope, role policy hoặc session context khác. |
| Secret/config | Secret reference, secret version, config map, certificate | Version ID, rotation state hoặc binding khác. |
| Environment | Cluster, account, namespace, region, endpoint | Target ID, environment class hoặc control plane khác. |
| External service | Registry, deployment API, mirror, admission service | Endpoint, signer, certificate hoặc service version khác. |
| Time/state | Approval expiry, release revoke, state drift, maintenance window | Approval hết hạn hoặc trạng thái target thay đổi. |

Không phải mọi thay đổi đều có cùng mức độ ảnh hưởng. Ví dụ, cập nhật một nhãn hiển thị có thể không thay đổi hành vi; đổi image digest hoặc IAM role có thể thay đổi hoàn toàn nội dung và quyền triển khai. Cần có quy tắc phân loại thay đổi để quyết định revalidation hay reapproval.

## 5. Tạo input fingerprint

Input fingerprint là định danh tổng hợp của các thành phần quyết định nội dung và phạm vi triển khai. Có thể tạo bằng cách chuẩn hóa manifest rồi tính digest, hoặc tạo một release snapshot record bất biến có các reference/digest con.

Một fingerprint hữu ích cần:

- Có schema và version rõ ràng.
- Bao gồm tất cả input trọng yếu, không chỉ source commit.
- Chuẩn hóa thứ tự trường và biểu diễn dữ liệu trước khi hash.
- Dùng digest mật mã phù hợp.
- Loại bỏ secret value nhưng giữ reference/version cần thiết.
- Ghi nguồn dữ liệu và thời điểm thu thập.
- Được tạo bởi hệ thống tin cậy, không chỉ do script từ source PR tự khai báo.
- Được lưu cùng approval record và deployment record.

Ví dụ cấu trúc snapshot:

    releaseSnapshot:
      schemaVersion: 1
      source:
        repository: org/service-api
        commit: FULL_COMMIT_SHA
      artifact:
        reference: registry.example.internal/team/service-api
        digest: sha256:APPROVED_DIGEST
      deployment:
        renderedManifestDigest: sha256:MANIFEST_DIGEST
        planDigest: sha256:PLAN_DIGEST
        target: production-cluster-a
      policy:
        bundleDigest: sha256:POLICY_DIGEST
      identity:
        deploymentRole: service-api-production-deployer
        trustPolicyVersion: 12
      approval:
        changeId: CHANGE-REFERENCE
        expiresAt: APPROVAL_EXPIRY

Đây là cấu trúc minh họa. Hệ thống thực tế cần dùng schema có version, xác minh kiểu dữ liệu và tạo digest từ biểu diễn canonical. Không ghi password, access token, private key hoặc secret value vào snapshot. Các trường giữ chỗ phải được thay bằng giá trị thực được lấy từ hệ thống có thẩm quyền.

### Fingerprint tổng hợp và digest thành phần

Giữ cả digest của từng thành phần và fingerprint tổng hợp. Khi tổng hợp thay đổi, hệ thống có thể xác định nhóm nào đã đổi thay vì chỉ báo một hash tổng khác. Điều này hỗ trợ phân loại thay đổi và tránh yêu cầu reviewer xem lại mọi thứ khi chỉ có một metadata không trọng yếu thay đổi.

## 6. Chuẩn hóa dữ liệu trước khi tính fingerprint

Hash trên JSON/YAML không chuẩn hóa có thể thay đổi chỉ vì thứ tự key, whitespace hoặc cách serialize. Ngược lại, chuẩn hóa quá mức có thể làm mất khác biệt có ý nghĩa. Cần định nghĩa canonicalization cho từng loại input.

Ví dụ:

- JSON: canonical key order, encoding và quy tắc number/string.
- YAML: parse thành cấu trúc dữ liệu, kiểm tra duplicate key, rồi serialize theo schema chuẩn.
- Kubernetes manifest: chuẩn hóa resource identity và các trường được policy xác định; không bỏ qua security context hoặc image.
- Terraform plan: dùng plan artifact chính xác và hash file; không tự tái tạo hash từ một phần output text.
- OCI image: dùng registry digest và xác định rõ index/manifest digest.
- Package: hash bytes thực tế và giữ package identity/version.
- Policy: pin bundle digest và policy engine version.

Không xóa trường “không quan trọng” khỏi fingerprint nếu chưa có owner policy xác định. Các trường bị loại khỏi fingerprint cần được ghi trong schema và có lý do, để reviewer biết approval không bao phủ chúng.

## 7. Phân loại thay đổi sau approval

Một thay đổi mới không phải lúc nào cũng cần phê duyệt lại toàn bộ. Tuy nhiên, pipeline phải chứng minh thay đổi không ảnh hưởng phạm vi đã duyệt trước khi tiếp tục.

| Loại thay đổi | Ví dụ | Hành động |
|---|---|---|
| Không ảnh hưởng nội dung/quyền | Thêm mô tả ticket hoặc nhãn hiển thị không tham gia triển khai | Có thể giữ approval nếu policy xác định trường đó không trọng yếu và audit ghi nhận. |
| Cần revalidation | Scanner database mới, chứng thư còn hiệu lực được gia hạn theo quy trình, registry mirror metadata cập nhật nhưng digest không đổi | Chạy lại phép xác minh liên quan; approval chỉ còn hiệu lực nếu kết quả vẫn đạt. |
| Làm mất hiệu lực approval | Artifact digest, source commit, manifest, IaC plan, target, policy hoặc deployment role thay đổi | Dừng triển khai; tạo snapshot mới và yêu cầu approval mới. |
| Không thể xác minh | Registry không trả digest, trust service lỗi, thiếu audit hoặc không xác định được version secret | Dừng hoặc chuyển trạng thái unverifiable theo policy; không suy luận là an toàn. |

Ví dụ, vulnerability feed cập nhật sau approval có thể làm xuất hiện advisory mới cho cùng artifact. Artifact digest không đổi nhưng quyết định rủi ro có thể đổi; cần re-evaluate scan và policy. Nếu policy mới thay threshold, cần xác định policy version nào có thẩm quyền và có cần approval mới theo quy trình quản trị policy hay không.

### Thay đổi nhỏ không đồng nghĩa với thay đổi vô hại

Một dòng thay đổi có thể mở rộng IAM permission, đổi namespace hoặc thay endpoint production. Ngược lại, một lượng lớn tài liệu có thể không ảnh hưởng deployment. Phân loại dựa trên ngữ nghĩa và tác động, không dựa vào số dòng diff.

## 8. Những thay đổi bắt buộc phải xem xét lại

Thông thường, các thay đổi sau phải làm mất hiệu lực approval hoặc kích hoạt reapproval theo policy:

- Artifact digest hoặc package bytes thay đổi.
- Source commit, submodule hoặc generated input thay đổi.
- Deployment manifest sau render thay đổi trường có ảnh hưởng runtime.
- IaC plan thay đổi resource, permission, network, secret hoặc dữ liệu.
- Target environment/account/cluster/namespace thay đổi.
- Deployment role, trust policy hoặc permission boundary được mở rộng.
- Secret reference/version hoặc certificate binding thay đổi theo cách ảnh hưởng hành vi.
- Policy/security gate hoặc admission rule thay đổi theo hướng ảnh hưởng quyết định.
- Provenance/signature không còn xác minh được hoặc signer bị thu hồi.
- Release bị revoke/quarantine hoặc có advisory mới vượt ngưỡng.
- Approval hết hạn hoặc change window đã đóng.

Nếu thay đổi chỉ làm giảm quyền hoặc thu hẹp phạm vi, vẫn cần chạy revalidation để chứng minh deployment plan mới đúng với policy. Việc giảm quyền thường có thể ít rủi ro hơn mở quyền, nhưng không nên tự động coi mọi thay đổi access là không trọng yếu.

## 9. Revalidation và reapproval khác nhau thế nào?

**Revalidation** là chạy lại các phép kiểm tra trên input hiện tại để xác nhận những điều kiện đã được duyệt vẫn đúng. **Reapproval** là xin quyết định mới từ người/workload có thẩm quyền khi nội dung, quyền, phạm vi hoặc rủi ro thay đổi vượt quá phạm vi approval cũ.

Ví dụ revalidation:

- Resolve lại digest và xác minh nó vẫn khớp release record.
- Kiểm tra chữ ký/provenance và trạng thái revoke.
- Re-run policy evaluation với cùng policy version.
- Kiểm tra approval chưa hết hạn và target vẫn đúng.
- Xác minh IaC state không drift theo điều kiện được cho phép.

Ví dụ cần reapproval:

- Image digest mới.
- Terraform plan mới có resource action khác.
- Deployment target chuyển sang production account khác.
- Role nhận thêm quyền write/delete hoặc quyền quản trị.
- Manifest thay đổi service account, privileged context, host mount hoặc network exposure.
- Policy exception được mở rộng hoặc kéo dài.

Revalidation không được tự chuyển thành reapproval tự động. Nếu policy yêu cầu con người phê duyệt, job máy chỉ có thể đánh giá và tạo yêu cầu mới, không tự chấp nhận thay người.

## 10. Kiểm tra artifact và provenance ngay trước deploy

Artifact cần được xác minh lại tại điểm sử dụng, kể cả khi đã được kiểm tra ở bước publish. Điều này ngăn tag, mirror, cache hoặc registry metadata thay đổi giữa scan và deploy.

Trước khi cấp quyền deploy:

1. Lấy artifact digest từ release record đã phê duyệt.
2. Resolve reference hiện tại và xác minh digest thực tế.
3. Kiểm tra chữ ký và signer identity.
4. Kiểm tra provenance subject khớp digest.
5. Xác minh source commit, builder identity và workflow revision.
6. Kiểm tra SBOM/scan result tham chiếu đúng digest.
7. Re-evaluate advisory/revocation state theo freshness policy.
8. Kiểm tra approval còn hiệu lực và áp dụng cho target hiện tại.
9. Ghi kết quả vào deployment authorization record.

Nếu digest khác, dừng ngay. Không cập nhật approval record để khớp digest mới một cách tự động. Artifact mới cần đi qua build/scan/attestation/approval theo quy trình.

## 11. Kiểm tra lại manifest và cấu hình sau render

Manifest đầu vào có thể được biến đổi bởi Helm, Kustomize, template engine, operator hoặc admission mutation. Reviewer cần phê duyệt nội dung cuối cùng sẽ được gửi tới control plane, hoặc phê duyệt một quy tắc render bất biến có thể tái tạo chính xác output.

Đối chiếu:

- Source commit của chart/template.
- Chart/package digest và dependency.
- Values file và overlay theo environment.
- Renderer/tool version và plugin.
- Rendered manifest digest.
- Admission policy và mutation webhook version.
- Image digest, service account, security context, volume, capability và network policy.

Nếu output sau render khác snapshot đã duyệt, tạo diff ngữ nghĩa và chạy lại policy. Các trường nhạy cảm gồm image, command/args, service account, hostPath, privileged flag, capability, hostNetwork, secret reference, ingress và network policy.

Không chỉ hash file values rồi coi đó là hash deployment. Cùng values có thể tạo output khác khi chart, plugin hoặc renderer thay đổi.

## 12. Kiểm tra lại IaC plan và remote state

Với Terraform, Pulumi hoặc công cụ IaC khác, approval thường dựa trên plan. Plan có thể trở nên lỗi thời khi remote state, provider, module hoặc resource ngoài hệ thống thay đổi.

Trước khi apply:

- Xác định đúng commit và version của module/provider.
- Dùng plan artifact đã được review, không tự tạo plan mới rồi apply dưới approval cũ.
- Xác minh plan hash và run identity.
- Kiểm tra remote state version/serial hoặc lock state theo cơ chế của công cụ.
- Xác định resource action: create, update, replace, delete và quyền liên quan.
- Revalidate drift và dependency bên ngoài theo policy.
- Kiểm tra target account, region, workspace và backend.
- Xác nhận plan chưa hết hạn theo change window.

Nếu phải tạo plan mới vì state đã đổi, so sánh plan mới với plan đã duyệt. Bất kỳ thay đổi resource action hoặc permission nào vượt policy đều yêu cầu approval mới. Không dùng plan cũ khi công cụ cảnh báo nó stale.

### Lưu ý với plan chứa dữ liệu nhạy cảm

Plan file có thể chứa giá trị nhạy cảm hoặc cấu hình nội bộ. Lưu plan trong artifact store có quyền truy cập hạn chế, mã hóa và retention phù hợp. Hash plan để ràng buộc approval nhưng không công khai nội dung plan hoặc secret. Không đưa raw secret vào approval record.

## 13. Kiểm tra lại danh tính và quyền triển khai đặc quyền

Ngay cả khi artifact và plan không đổi, quyền thực thi có thể đã thay đổi. Deployment identity cần được kiểm tra tại thời điểm cấp token hoặc session.

Các yếu tố cần xác minh:

- Issuer và audience của workload identity.
- Subject claims: repository, workflow, ref, environment và runner/service identity.
- Role/permission set được cấp.
- Permission boundary, trust policy và policy attachment hiện tại.
- Thời hạn credential và thời điểm hết hạn.
- Target account/project/cluster và namespace.
- Approval reference gắn với đúng service và environment.
- Break-glass state hoặc exception đang hoạt động.

Nếu role được mở rộng sau approval, không dùng approval cũ để thực hiện hành động mới. Nếu identity claim không khớp workflow hoặc repository được duyệt, từ chối cấp credential. Token ngắn hạn giảm thời gian lạm dụng nhưng không thay thế việc kiểm tra scope.

### Just-in-time privilege

Cấp quyền đặc quyền ngay trước thao tác cần thiết và thu hồi/hết hạn ngay sau đó. Job deploy không nên giữ quyền production từ lúc build bắt đầu. Việc cấp role cần được ràng buộc với deployment request, artifact digest, environment và TTL. Nếu input fingerprint đổi trước khi token được sử dụng, hủy request và không tái sử dụng credential.

## 14. Secret và cấu hình thay đổi sau approval

Secret thường không nên đưa giá trị vào snapshot, nhưng version/reference của secret có thể ảnh hưởng kết quả. Ví dụ, deployment dùng secret version mới có thể kết nối tới endpoint khác, dùng certificate khác hoặc nhận quyền truy cập khác.

Ghi nhận:

- Secret manager/path/reference và version ID nếu có.
- Loại credential và scope/role.
- Certificate/key ID, issuer và expiry.
- Config map/version hoặc external config revision.
- Rotation event và thời điểm có hiệu lực.
- Owner và môi trường sử dụng.

Không ghi secret value, password, token hoặc private key vào fingerprint, log hay approval. Nếu secret manager dùng alias như current/latest thay vì version cố định, cần xác định policy có yêu cầu resolve version tại approval hay không. Với credential tự xoay vòng, revalidation có thể cần xác nhận scope và identity mới vẫn đúng; nếu quyền hoặc endpoint thay đổi, yêu cầu approval mới.

## 15. Policy và scanner data thay đổi sau approval

Approval có thể được tạo theo policy version P1. Trước khi deploy, policy P2 được kích hoạt hoặc vulnerability feed thêm advisory mới. Cần xác định kết quả đánh giá nào có thẩm quyền.

Các trường hợp:

- **Policy mới chặt hơn:** re-evaluate snapshot với policy mới; nếu không đạt, dừng và xử lý finding.
- **Policy mới nới lỏng:** không tự động dùng policy mới để hợp thức hóa release đã bị chặn; cần approval thay đổi policy theo governance.
- **Advisory mới:** kiểm tra package/materials của artifact; nếu affected, revoke hoặc yêu cầu remediation.
- **Scanner engine/rule mới:** chạy lại hoặc re-evaluate theo policy freshness; lưu phiên bản mới và report.
- **Exception thay đổi:** kiểm tra owner, scope, expiry và approval mới.

Không thay policy bundle hoặc suppression ngay trước deploy để làm gate xanh mà không có review độc lập. Policy version cần được ghi trong snapshot và deployment record.

## 16. Thời hạn approval và cửa sổ triển khai

Approval nên có expiry hoặc change window. Một plan được duyệt hôm nay có thể không còn phù hợp sau nhiều ngày nếu dependency, state, policy hoặc môi trường thay đổi.

Thiết lập:

- Thời điểm tạo snapshot và thời điểm approval.
- Thời hạn tối đa của approval theo loại thay đổi.
- Change window được phép triển khai.
- Điều kiện hết hiệu lực: input change, policy revoke, signer revoke, target change hoặc risk alert.
- Cơ chế revalidate ngay trước deploy.
- Người có quyền gia hạn và bằng chứng cần thiết.

Không gia hạn approval chỉ bằng cách cập nhật expiry field. Gia hạn cần kiểm tra lại snapshot, threat/advisory state, target drift và approval authority. Một release đặc quyền có thể cần thời hạn ngắn hơn một thay đổi cấu hình ít rủi ro.

## 17. Chống TOCTOU giữa approval và thực thi

TOCTOU xảy ra khi hệ thống kiểm tra một tập input rồi sử dụng tập input khác. Trong triển khai đặc quyền, khoảng thời gian giữa review và apply là một ranh giới quan trọng.

Biện pháp:

- Tạo snapshot bất biến trước approval.
- Gắn approval với fingerprint và target cụ thể.
- Không resolve lại tag mutable sau khi đã phê duyệt.
- Không tự build lại artifact ở deployment job.
- Apply đúng plan artifact đã duyệt; nếu plan stale, dừng và tạo plan mới.
- Kiểm tra fingerprint lần cuối ngay trước khi cấp credential.
- Dùng concurrency lock hoặc deployment queue để tránh hai release cạnh tranh.
- Kiểm tra target state và policy ngay trước thao tác.
- Ghi digest/plan hash vào request thực thi và audit.
- Sau deploy, đối chiếu trạng thái thực tế với snapshot.

Nếu nền tảng không thể khóa hoàn toàn mọi input, cần thu hẹp khoảng thời gian giữa revalidation và use, dùng immutable reference và kiểm tra tại điểm thực thi. Không dựa vào một lần check từ nhiều giờ trước.

## 18. Quy trình revalidation trước khi triển khai

Một pre-deploy gate có thể thực hiện theo trình tự:

1. Tải approval record và snapshot đã được duyệt.
2. Kiểm tra approval còn hiệu lực, đúng change ID, service và environment.
3. Thu thập fingerprint hiện tại từ registry, SCM, deployment config, IaC, policy và identity provider.
4. So sánh fingerprint tổng hợp và digest thành phần.
5. Phân loại mọi khác biệt theo policy.
6. Xác minh artifact signature, provenance, SBOM và trạng thái revoke.
7. Re-run security/policy checks bị ảnh hưởng bởi thay đổi.
8. Xác minh plan, target state và deployment role.
9. Nếu thay đổi trọng yếu, dừng và yêu cầu snapshot/approval mới.
10. Nếu không có thay đổi trọng yếu và mọi revalidation đạt, tạo deployment authorization ngắn hạn.
11. Ghi kết quả và fingerprint đã dùng vào deployment record.
12. Thực thi đúng digest/plan đã xác minh; kiểm tra runtime/infra state sau deploy.

Mỗi bước phải trả trạng thái rõ ràng: match, changed-and-revalidated, approval-required, expired, revoked hoặc unverifiable. Không dùng một boolean chung làm mất thông tin nguyên nhân.

## 19. Ví dụ logic gate so sánh fingerprint

Ví dụ pseudocode:

    approved = load_approval(change_id)
    current = collect_trusted_input_snapshot(deployment_request)

    if approved.is_expired or approved.is_revoked:
        deny("approval expired or revoked")

    if current.target_id != approved.snapshot.target_id:
        deny("deployment target changed")

    if current.artifact_digest != approved.snapshot.artifact_digest:
        require_new_approval("artifact digest changed")

    if current.plan_digest != approved.snapshot.plan_digest:
        require_new_approval("infrastructure plan changed")

    if current.policy_digest != approved.snapshot.policy_digest:
        revalidate_policy_and_require_approval_if_needed()

    if current.identity_scope != approved.snapshot.identity_scope:
        require_new_approval("deployment privilege changed")

    verify_signature_provenance_and_revocation(current)
    verify_security_gate_freshness(current)
    issue_short_lived_deploy_authorization(current)

Pseudocode chỉ minh họa quyết định. Trong triển khai thật, dữ liệu phải được lấy từ nguồn tin cậy, so sánh theo schema version và có xử lý lỗi. Không dùng object do request caller tự gửi làm nguồn duy nhất cho artifact digest, role scope hoặc target ID. Hàm deny phải dừng pipeline và ghi audit; hàm revalidate không được tự cấp approval mới thay con người.

## 20. Ví dụ manifest và approval record

Một deployment request có thể tham chiếu release record và snapshot:

    deploymentRequest:
      changeId: CHANGE-2026-0042
      releaseSnapshotId: release-snapshot-0184
      artifact:
        reference: registry.example.internal/team/api
        digest: sha256:APPROVED_DIGEST
      deployment:
        target: production-cluster-a
        namespace: api
        renderedManifestDigest: sha256:MANIFEST_DIGEST
        planDigest: sha256:PLAN_DIGEST
      policy:
        bundleDigest: sha256:POLICY_DIGEST
      identity:
        workloadSubject: repo:org/api:environment:production
        role: api-production-deployer
      approval:
        approvalId: APPROVAL-REFERENCE
        expiresAt: APPROVAL_EXPIRY

Approval record cần lưu fingerprint của snapshot và identity của approver. Khi request tới, control plane xác minh record này và tạo credential có thời hạn. Các giá trị trên là placeholder; không dùng làm cấu hình thực tế. Không đưa secret value vào record.

## 21. Xử lý thay đổi không trọng yếu

Không nên yêu cầu con người phê duyệt lại mọi thay đổi metadata. Nhưng pipeline phải chứng minh trường thay đổi không ảnh hưởng hành vi, quyền, target hoặc nội dung được triển khai.

Có thể xem xét không yêu cầu reapproval khi:

- Chỉ thay đổi mô tả/ticket annotation không được dùng trong deployment.
- Thay đổi thứ tự hoặc formatting sau canonicalization không làm thay đổi semantics.
- Một mirror thay đổi metadata nội bộ nhưng digest artifact được xác minh vẫn giữ nguyên.
- Scanner database được cập nhật và re-evaluation xác nhận artifact vẫn đạt policy hiện hành.

Điều kiện:

- Trường được phân loại non-material trong schema.
- Có test chứng minh canonical output/digest không đổi.
- Policy cho phép tự động giữ approval.
- Audit ghi giá trị trước/sau và lý do không yêu cầu reapproval.
- Không có thay đổi ẩn trong artifact, permission hoặc target.

Nếu không thể chứng minh điều kiện trên, chuyển sang revalidation hoặc yêu cầu approval mới. Không dựa vào lời giải thích “chỉ là metadata” mà không kiểm tra cách hệ thống sử dụng trường đó.

## 22. Xử lý thay đổi trọng yếu và approval mới

Khi input trọng yếu đổi, quy trình cần tạo release/deployment candidate mới thay vì sửa snapshot đã duyệt.

1. Dừng job đang chờ deploy và hủy deployment authorization chưa sử dụng.
2. Tạo snapshot mới từ input hiện tại.
3. Xác minh lại source, artifact, dependency, policy và target.
4. Chạy các security checks bị ảnh hưởng.
5. Tạo diff giữa snapshot cũ và mới.
6. Ghi lý do thay đổi và rủi ro mới.
7. Yêu cầu reviewer/approver phù hợp xem lại.
8. Thu hồi hoặc đánh dấu approval cũ superseded.
9. Chỉ cấp quyền deploy sau khi approval mới hợp lệ.
10. Lưu liên kết giữa approval cũ, snapshot mới và deployment cuối cùng.

Không sửa digest hoặc plan hash trong approval record cũ để làm chúng khớp với input mới. Cách làm đó phá vỡ audit trail và khiến không thể xác định reviewer đã phê duyệt nội dung nào.

## 23. Bảo vệ approval và deployment authorization

Approval record và deployment token đều là tài sản nhạy cảm. Kẻ tấn công có thể tìm cách sửa approval, tái sử dụng approval cũ hoặc lấy token sau khi input đã thay đổi.

Kiểm soát:

- Approval được ghi bởi identity riêng, có xác thực mạnh và audit.
- Approver không tự phê duyệt thay đổi do chính mình thực hiện nếu policy yêu cầu separation of duties.
- Approval gắn snapshot ID, target, action, expiry và change ID.
- Approval record có tính toàn vẹn; thay đổi tạo revision mới và audit.
- Deployment token chỉ được cấp sau revalidation.
- Token có TTL ngắn, audience và scope cụ thể.
- Token bị hủy nếu request hết hạn, fingerprint thay đổi hoặc approval bị revoke.
- Không lưu token trong artifact, log hoặc workspace dùng chung.
- Break-glass có lý do, approver độc lập, expiry và hậu kiểm.

Nếu approval service hoặc identity provider không khả dụng, không bỏ qua kiểm tra để deploy đặc quyền. Sử dụng quy trình khẩn cấp đã được phê duyệt trước, có bằng chứng và audit; nếu không có, dừng triển khai.

## 24. Audit trail cho revalidation và reapproval

Mỗi lần so sánh input cần lưu lại dữ liệu đủ để tái dựng quyết định:

- Approval ID và snapshot/fingerprint đã duyệt.
- Fingerprint hiện tại và thời điểm thu thập.
- Các thành phần thay đổi, giá trị cũ/mới hoặc digest cũ/mới.
- Nguồn dữ liệu và identity thu thập.
- Phân loại materiality và policy version.
- Kết quả revalidation từng bước.
- Quyết định giữ approval, yêu cầu approval mới, deny hoặc exception.
- Approver, owner và change/ticket reference.
- Deployment authorization ID, role scope và expiry.
- Digest/plan hash thực tế đã được thực thi.
- Deployment result và post-deploy verification.

Không ghi secret value hoặc token. Với secret rotation, lưu reference/version ID và kết quả xác minh scope. Audit nên được gửi tới hệ thống độc lập với runner và deployment job; không cho job có quyền production xóa log của chính nó.

## 25. Xử lý khi phát hiện input đổi trong lúc deploy

Nếu phát hiện input thay đổi sau revalidation nhưng trước hoặc trong quá trình thực thi, cần dừng phần chưa thực hiện và đánh giá trạng thái đã áp dụng.

1. Dừng các bước tiếp theo và không cấp thêm quyền.
2. Hủy token/session còn hiệu lực nếu request không còn hợp lệ.
3. Ghi lại fingerprint đã duyệt, fingerprint quan sát và thời điểm phát hiện.
4. Xác định thao tác nào đã chạy và tài nguyên nào đã thay đổi.
5. Nếu chưa có thay đổi thực tế, tạo candidate mới và yêu cầu revalidation/approval.
6. Nếu đã thay đổi một phần, kiểm tra trạng thái target và quyết định rollback hoặc hoàn tất theo incident/change procedure.
7. Bảo toàn log, plan, artifact digest, registry audit và control-plane event.
8. Kiểm tra quyền hoặc credential đã được sử dụng trong khoảng thời gian sai lệch.
9. Thu hồi identity/token nếu có dấu hiệu lạm dụng.
10. Tạo deployment record phản ánh chính xác trạng thái cuối cùng.

Không chạy rollback mù quáng nếu nó có thể xóa dữ liệu hoặc làm trạng thái hạ tầng tệ hơn. Chọn hành động phục hồi dựa trên plan, state và tác động thực tế; cần người có thẩm quyền quyết định khi có rủi ro production.

## 26. Ví dụ tình huống

### Tình huống A: image tag thay đổi sau approval

Reviewer phê duyệt service-api:3.4.0 sau khi scanner kiểm tra digest A. Trước khi deploy, registry trả digest B cho tag đó.

Xử lý:

- So sánh digest hiện tại với release record.
- Dừng deploy vì digest B chưa được duyệt.
- Kiểm tra registry audit và publisher identity.
- Giữ digest A cùng chữ ký/provenance đã được duyệt.
- Nếu B là bản phát hành mới hợp lệ, chạy scan và approval mới.
- Deploy bằng digest cụ thể, không tiếp tục dùng tag.

### Tình huống B: IaC plan stale do remote state đổi

Plan được duyệt tạo một resource và cập nhật một policy. Trước apply, state serial đã thay đổi do một change khác.

Xử lý:

- Không apply plan stale.
- Tạo plan mới từ state hiện tại.
- So resource actions và permission diff với plan cũ.
- Nếu có thay đổi trọng yếu, xin approval mới.
- Ghi plan hash và state version vào snapshot mới.

### Tình huống C: deployment role được mở rộng quyền

Approval cũ giới hạn deployer vào một namespace. Trust policy sau đó được sửa để role có thể thay đổi nhiều namespace.

Xử lý:

- Revalidate role policy và trust policy version.
- Dừng cấp token theo role đã thay đổi.
- Khôi phục scope tối thiểu hoặc tạo approval mới cho phạm vi được yêu cầu.
- Kiểm tra audit xem role mới đã được sử dụng chưa.
- Tách role theo service/environment nếu phạm vi quyền quá rộng.

### Tình huống D: vulnerability feed có advisory mới

Artifact digest không đổi nhưng feed mới đánh dấu một dependency là affected.

Xử lý:

- Re-evaluate SBOM của đúng digest.
- Xác minh affected range và applicability.
- Áp dụng policy mới nhất hoặc policy có hiệu lực theo governance.
- Nếu vượt ngưỡng, revoke approval hoặc yêu cầu exception có thời hạn.
- Nếu không affected, lưu bằng chứng và giữ approval theo policy.

## 27. Kiểm thử cơ chế phát hiện thay đổi

Các test nên chạy trong môi trường thử nghiệm để xác nhận approval không được tái sử dụng khi input trọng yếu thay đổi.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Artifact tag đổi sang digest khác | Revalidation phát hiện mismatch và yêu cầu approval mới. |
| Source commit thay đổi | Snapshot fingerprint khác; approval cũ không áp dụng. |
| Rendered manifest đổi service account hoặc image | Gate yêu cầu review lại. |
| IaC plan hash khác do remote state | Không apply plan cũ; tạo plan và approval mới nếu cần. |
| Deployment target đổi cluster/account | Dừng vì approval ràng buộc target cũ. |
| Role permission được mở rộng | Từ chối cấp credential cho tới khi scope được duyệt. |
| Secret reference chuyển version | Chạy policy revalidation; reapprove nếu semantics/quyền thay đổi. |
| Vulnerability feed mới thêm CVE ảnh hưởng artifact | Re-evaluate và revoke/block theo policy. |
| Policy bundle thay đổi | Chạy lại gate với policy có hiệu lực; approval mới nếu governance yêu cầu. |
| Approval hết hạn | Không cấp deployment token. |
| Approval bị revoke | Dừng deployment dù các scan trước đó PASS. |
| Revalidation service unavailable | Trạng thái unverifiable; fail closed theo policy. |
| Input đổi sau khi token được cấp | Hủy token/request và dừng bước chưa thực hiện. |
| Chỉ thay đổi formatting sau canonicalization | Giữ approval chỉ khi schema/policy chứng minh semantics không đổi và audit ghi nhận. |

Kiểm thử cả trường hợp positive và negative. Không chỉ xác nhận pipeline chặn; cần xác minh audit ghi đúng input cũ/mới, approval ID, decision và identity đã thực hiện phép so sánh.

## 28. Chỉ số vận hành

Theo dõi chất lượng cơ chế revalidation:

- Tỷ lệ deployment có input snapshot và fingerprint đầy đủ.
- Tỷ lệ approval gắn với artifact digest, plan hash và target ID.
- Số approval bị invalidated do input thay đổi.
- Số lần phát hiện tag, manifest, plan hoặc permission drift.
- Tỷ lệ revalidation hoàn tất trước khi cấp credential đặc quyền.
- Số deployment bị chặn vì approval hết hạn hoặc bị revoke.
- Thời gian từ phát hiện thay đổi tới reapproval.
- Số exception/break-glass và tỷ lệ được hậu kiểm đúng hạn.
- Số lần revalidation không thể thực hiện do verifier/registry/state service unavailable.
- Tỷ lệ deployment record có fingerprint và post-deploy evidence.

Không tối ưu tỷ lệ approval bị invalidated về zero. Việc phát hiện thay đổi thật và dừng đúng lúc là dấu hiệu kiểm soát hoạt động. Tập trung giảm thay đổi ngoài quy trình và rút ngắn thời gian đánh giá mà vẫn giữ bằng chứng.

## 29. Checklist kiểm tra lại khi nguồn đầu vào đổi sau thời điểm phê duyệt

- [ ] Approval gắn với snapshot/fingerprint có schema version và được lưu bất biến.
- [ ] Snapshot ghi source commit, artifact digest, dependency/materials và provenance.
- [ ] Deployment manifest sau render và IaC plan có digest/hash được lưu.
- [ ] Target environment/account/cluster/namespace được ràng buộc trong approval.
- [ ] Policy bundle, scanner/rule version và kết quả gate được ghi nhận.
- [ ] Deployment identity, trust policy, role scope và permission boundary được xác minh.
- [ ] Secret/config reference và version được ghi mà không lưu secret value.
- [ ] Revalidation thu thập input từ registry, SCM, IaC state, policy và identity provider đáng tin cậy.
- [ ] Thay đổi được phân loại material/non-material theo policy; không dựa vào số dòng diff.
- [ ] Artifact digest, source, plan, target hoặc privilege thay đổi làm approval mất hiệu lực theo policy.
- [ ] Advisory/policy mới kích hoạt re-evaluation trước khi cấp quyền deploy.
- [ ] Plan stale hoặc state drift làm dừng apply và tạo plan mới.
- [ ] Deployment token chỉ được cấp sau revalidation, có TTL/audience/scope giới hạn.
- [ ] TOCTOU được giảm bằng immutable reference, concurrency control và check ngay trước use.
- [ ] Approval expiry/revoke được kiểm tra tại thời điểm thực thi.
- [ ] Reapproval được tạo thành record mới; không sửa snapshot/approval cũ để khớp input mới.
- [ ] Audit lưu fingerprint cũ/mới, diff, nguồn dữ liệu, decision và identity.
- [ ] Sau deploy, runtime/infra state được đối chiếu với snapshot đã thực thi.
- [ ] Có quy trình dừng, hủy token, bảo toàn bằng chứng và xử lý partial deployment.

Nếu một mục chưa đạt, ghi rõ input, target, quyền hoặc bằng chứng chưa xác minh, owner và điều kiện cần hoàn tất trước khi triển khai đặc quyền. Ưu tiên các thay đổi có thể thay artifact, mở rộng quyền, chuyển target hoặc làm thay đổi resource action.

## Kết luận

Approval chỉ bảo vệ đúng tập đầu vào đã được reviewer đánh giá. Trước khi triển khai đặc quyền, pipeline cần thu thập lại fingerprint từ artifact, source, manifest, IaC plan, policy, identity, secret reference và target; so sánh với snapshot đã duyệt; sau đó revalidate hoặc yêu cầu approval mới theo mức độ tác động. Thay đổi digest, plan, target hoặc quyền không được kế thừa approval cũ. Credential đặc quyền chỉ được cấp sau kiểm tra cuối cùng, có scope và TTL giới hạn; mọi thay đổi và quyết định phải được audit. Khi revalidation diễn ra ngay trước khi sử dụng và trạng thái sau deploy được đối chiếu, pipeline giảm được rủi ro TOCTOU và bảo đảm thao tác production vẫn nằm trong phạm vi đã được phê duyệt.
