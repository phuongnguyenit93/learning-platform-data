# Phân quyền tải lên, tải xuống, thay thế và xóa gói

Artifact registry lưu trữ package, container image, build output và các thành phần được pipeline sử dụng hoặc phát hành. Registry thường nằm giữa nhiều giai đoạn: job build tải dependency, job đóng gói tải artifact, scanner đọc package, release job xuất bản phiên bản mới và deploy job tải đúng artifact đã được phê duyệt. Vì vậy, quyền truy cập registry ảnh hưởng trực tiếp đến tính toàn vẹn của build và khả năng kiểm soát phần mềm đi vào môi trường triển khai.

Một token có quyền ghi hoặc xóa quá rộng có thể cho phép job chưa tin cậy thay thế package, đẩy image giả mạo, xóa phiên bản đã phát hành hoặc làm gián đoạn hoạt động của đội khác. Ngược lại, nếu mọi job dùng chung một credential, rất khó xác định job nào thực sự cần quyền nào và khó thu hồi một quyền bị lộ mà không làm gián đoạn toàn bộ pipeline.

Cần phân quyền theo **danh tính, hành động, phạm vi và ngữ cảnh**. Tải xuống, tải lên, thay thế, xóa, promote và quản trị là các hành động khác nhau. Mỗi principal chỉ nhận quyền cần thiết trên đúng project, repository, namespace hoặc package; credential phải có thời hạn và được cấp theo job. Phiên bản phát hành cần được bảo vệ khỏi ghi đè, còn thao tác thay thế hoặc xóa phải có kiểm soát, phê duyệt và audit phù hợp.

Bài học này hướng dẫn thiết kế quyền cho artifact registry trong pipeline CI/CD, từ mô hình principal và scope đến policy cho upload/download, thay thế, xóa, promotion, retention và xử lý sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền đọc, tải xuống, tải lên, thay thế, xóa, promote và quản trị registry.
- Xác định principal là người dùng, service account, bot, runner hoặc workload identity.
- Thiết kế RBAC/ABAC theo project, repository, namespace, package và môi trường.
- Tách credential giữa build writer, scanner reader, release publisher, deploy reader và registry administrator.
- Giới hạn quyền upload theo workflow, branch/ref, artifact type và nguồn build đã được xác minh.
- Bảo vệ phiên bản phát hành khỏi bị ghi đè và kiểm soát việc thay thế tag hoặc manifest.
- Hạn chế quyền xóa, áp dụng retention/quarantine và bảo đảm khả năng khôi phục.
- Ghi audit log cho mọi thao tác nhạy cảm và kiểm thử policy trước khi áp dụng rộng.

## 1. Hiểu các hành động trên artifact registry

### Quyền registry không phải một quyền duy nhất

Một số registry cung cấp role tổng hợp như reader, writer hoặc administrator. Tuy nhiên, khi thiết kế pipeline, cần hiểu những hành động mà role đó cho phép. Một principal có thể cần đọc metadata nhưng không cần tải nội dung; một job có thể cần upload package mới nhưng không được thay thế package đã tồn tại.

| Hành động | Ý nghĩa | Rủi ro nếu cấp quá rộng |
|---|---|---|
| Discover/list | Liệt kê project, repository, package hoặc tag | Lộ tên package nội bộ, cấu trúc dự án và metadata |
| Read metadata | Xem version, manifest, digest, labels hoặc trạng thái | Lộ thông tin release hoặc inventory |
| Download/pull | Tải package, image hoặc artifact | Đưa nội dung không được phép vào build hoặc môi trường triển khai |
| Upload/push | Tạo package, version, manifest hoặc image mới | Đưa artifact chưa được duyệt vào registry |
| Replace/overwrite | Thay nội dung đã tồn tại dưới cùng tọa độ hoặc tag | Phá tính toàn vẹn và khả năng tái lập của release |
| Delete/unpublish | Xóa package, version, tag hoặc manifest | Làm hỏng build, rollback hoặc triển khai đang phụ thuộc |
| Promote/copy | Chuyển artifact giữa repository hoặc môi trường | Đưa nhầm artifact chưa qua gate sang kênh phát hành |
| Configure | Sửa policy, retention, access control hoặc repository settings | Làm suy yếu toàn bộ ranh giới bảo mật |
| Administer | Quản lý registry, principal, token và cấu hình nền tảng | Chiếm quyền điều khiển toàn bộ artifact store |

Không giả định rằng role có tên writer chỉ cho phép tạo mới. Trên một số nền tảng, quyền ghi có thể bao gồm overwrite hoặc delete. Đọc permission matrix của registry, kiểm tra API thực tế và thử nghiệm bằng principal giới hạn trước khi đưa vào production.

### Tách quyền metadata và quyền nội dung

Một scanner có thể chỉ cần đọc manifest, metadata hoặc digest để lập inventory. Một số công cụ cần tải layer/package để quét nội dung. Hai nhu cầu này có thể yêu cầu quyền khác nhau.

Cấp quyền tối thiểu theo tác vụ:

- Chỉ liệt kê package nếu cần kiểm kê.
- Chỉ đọc metadata nếu không cần nội dung.
- Chỉ pull đúng repository/package khi scanner cần tải file.
- Không cấp push cho scanner chỉ vì nó cần upload kết quả scan; lưu kết quả vào một repository hoặc hệ thống riêng có quyền ghi giới hạn.

## 2. Xác định principal và phạm vi quyền

### Các loại principal trong pipeline

| Principal | Nhu cầu thường gặp | Quyền nên có |
|---|---|---|
| Developer | Tải dependency, đọc package và kiểm tra metadata | Read/pull trên namespace cần thiết |
| Pull request job | Tải dependency công khai hoặc package được cho phép | Read-only, không có release credential |
| Build job | Đọc dependency và upload build artifact tạm | Read trên dependency; write vào repository build riêng |
| Scanner job | Đọc artifact và ghi kết quả scan | Read artifact; write vào security-results nếu cần |
| Release job | Xuất bản package/image đã được phê duyệt | Write vào release namespace cụ thể |
| Deploy job | Tải artifact đã phát hành | Read-only trên repository/version được triển khai |
| Cleanup service | Xóa cache hoặc artifact hết hạn | Delete trong namespace được quản lý, theo retention policy |
| Registry administrator | Quản lý principal, policy, repository và audit | Admin theo quy trình đặc quyền riêng |

Không dùng một service account chung cho tất cả các job. Nếu build job có quyền xóa release package, scanner có quyền publish image và deploy job có quyền thay thế manifest, một credential bị lộ sẽ gây tác động rộng hơn nhiều so với nhiệm vụ thực tế.

### Scope theo nhiều lớp

Phạm vi quyền nên được thu hẹp theo thứ tự:

1. **Registry/tenant:** nền tảng hoặc tổ chức lưu trữ.
2. **Project/team:** nhóm sở hữu package.
3. **Repository/namespace:** vùng package hoặc image.
4. **Package/artifact:** tên package hoặc image cụ thể.
5. **Version/tag/digest:** phiên bản hoặc nội dung cụ thể nếu nền tảng hỗ trợ.
6. **Action:** pull, push, overwrite, delete, promote hoặc administer.
7. **Context:** repository nguồn, workflow, branch/ref, environment, audience và thời hạn.

Không phải registry nào cũng hỗ trợ scope đến từng version hoặc từng action. Nếu scope nhỏ nhất chỉ là repository, hãy tách repository theo trust tier hoặc môi trường để tạo ranh giới tương đương.

### RBAC và ABAC

RBAC gán role cho principal, ví dụ reader hoặc publisher trên một repository. ABAC bổ sung điều kiện theo thuộc tính như repository nguồn, branch, workflow identity, environment, artifact type hoặc thời điểm.

Ví dụ về policy logic:

```text
ALLOW pull
  WHEN principal.type == "ci-workload"
   AND principal.repository == "org/service-a"
   AND resource.repository IN ["dependencies/runtime", "release/service-a"]
   AND token.audience == "artifact-registry"

ALLOW push
  WHEN principal.workflow == "release"
   AND principal.ref is protected
   AND resource.repository == "release/service-a"
   AND artifact.provenance is verified

DENY delete
  FOR all ordinary CI workloads
```

Đây là ví dụ logic, không phải cú pháp policy của một nhà cung cấp cụ thể. Khi triển khai, ánh xạ điều kiện sang claim và policy mà registry hỗ trợ. Nếu registry không thể kiểm tra workflow/ref, đặt enforcement ở broker hoặc publishing service có thể xác minh identity trước khi cấp credential ghi.

### Deny mặc định và xử lý quyền kế thừa

Bắt đầu từ deny-by-default. Cấp quyền rõ ràng cho từng principal và scope. Kiểm tra role kế thừa từ organization, project, group hoặc repository vì một quyền rộng ở cấp cha có thể vô hiệu hóa giới hạn ở cấp con.

- Kiểm tra quyền trực tiếp và quyền được kế thừa.
- Tránh wildcard trên toàn registry.
- Không cho phép mọi repository trong tổ chức publish vào namespace release.
- Thu hồi membership nhóm cũ và token không còn dùng.
- Đặt owner cho từng repository và policy.
- Review định kỳ principal không hoạt động hoặc có quyền cao.

## 3. Tách danh tính và credential theo nhiệm vụ

### Ưu tiên workload identity ngắn hạn

Nếu nền tảng hỗ trợ OIDC federation hoặc cơ chế workload identity, dùng nó để cấp token ngắn hạn cho job. Token nên được ràng buộc với issuer, audience, subject và claim về repository/workflow/ref/environment.

Tránh lưu credential registry dài hạn trong repository secret dùng chung nếu có thể dùng federation. Nếu phải dùng token tĩnh:

- Lưu trong secret manager hoặc secret store được kiểm soát.
- Giới hạn scope và thời hạn.
- Không dùng cùng token cho nhiều repository hoặc trust tier.
- Xoay vòng và thu hồi theo lịch hoặc khi có sự cố.
- Không in token, header Authorization hoặc file credential vào log.
- Không truyền token qua artifact, cache hoặc workspace.

### Credential tách theo job

Một cách phân chia hợp lý:

- Build job: pull dependency, push artifact vào repository build riêng.
- Scan job: pull artifact theo digest, push report vào repository kết quả.
- Release job: đọc artifact đã scan, push vào release namespace.
- Deploy job: pull digest đã được phê duyệt, không có quyền push/delete.
- Cleanup job: chỉ xóa cache hoặc version tạm theo retention policy.
- Admin job: thay policy hoặc quản lý principal qua pipeline quản trị riêng.

Nếu registry chỉ cung cấp token có scope rộng, cân nhắc dùng repository riêng hoặc một publishing broker để giới hạn thao tác.

### Không cấp release credential cho pull request chưa tin cậy

Workflow từ fork hoặc branch chưa được review có thể chạy mã tùy ý. Không cấp cho job đó token push, overwrite, delete hoặc quyền truy cập namespace phát hành. Ngay cả khi workflow chỉ dự định chạy test, script build hoặc dependency install có thể đọc mọi credential trong process environment.

Cấp credential sau khi xác minh nguồn chạy và approval, càng gần thời điểm sử dụng càng tốt. Không đặt token release trong job chung trước bước kiểm tra branch hoặc condition do chính mã chưa tin cậy kiểm soát.

## 4. Phân quyền tải xuống (pull/download)

### Read-only theo repository cần thiết

Job tải dependency hoặc artifact chỉ cần quyền đọc. Scope nên chỉ bao gồm package mà workflow thực sự sử dụng.

- Pull dependency từ repository đã duyệt.
- Tải artifact theo digest hoặc version cụ thể.
- Đọc metadata cần cho xác minh chữ ký/provenance.
- Không có push, overwrite, delete hoặc admin.
- Không liệt kê toàn bộ registry nếu chỉ cần một package cụ thể.

Với deploy job, quyền pull nên giới hạn vào repository phát hành và artifact digest được phê duyệt. Nếu registry không hỗ trợ scope theo digest, dùng repository/project riêng và xác minh digest sau khi tải.

### Kiểm tra nguồn và tính toàn vẹn sau khi tải

Quyền đọc chỉ kiểm soát ai được tải, không chứng minh nội dung an toàn. Consumer cần:

- Xác minh tọa độ package và registry source.
- Kiểm tra digest/checksum so với metadata đáng tin cậy.
- Xác minh chữ ký hoặc attestation theo trust policy.
- Kiểm tra provenance liên kết artifact với source revision và builder.
- Đảm bảo version/tag không bị thay đổi ngoài policy.
- Ghi lại digest thực tế được đưa vào build hoặc deploy.

Không chỉ dựa vào tag như stable hoặc latest. Với artifact phát hành, dùng digest bất biến để job tải đúng nội dung đã được kiểm tra.

### Giới hạn quyền tải và dữ liệu nhạy cảm

Một số package nội bộ có thể chứa source, model, cấu hình hoặc dữ liệu không được mọi repository truy cập. Cấp quyền theo team/project và mục đích. Không dùng một credential reader toàn tổ chức cho tất cả runner nếu package có phân loại truy cập khác nhau.

## 5. Phân quyền tải lên (push/upload)

### Chỉ job có nguồn tin cậy mới được publish

Upload tạo ra một đối tượng mà job khác có thể tiêu thụ. Vì vậy, push permission cần gắn với quy trình build/release được kiểm soát:

- Workflow nguồn đã được review và bảo vệ.
- Ref/branch hoặc tag đáp ứng policy.
- Artifact được build trong runner phù hợp với trust tier.
- Scan và security gate bắt buộc đã đạt.
- Provenance xác định builder, source revision và tham số quan trọng.
- Package name, version và destination repository nằm trong allowlist.
- Digest được ghi nhận trước khi publish hoặc promote.

Không để một job test từ pull request push vào repository mà deploy job tin cậy. Dùng namespace thử nghiệm riêng với quyền đọc/ghi giới hạn.

### Tách upload artifact tạm và package phát hành

Ví dụ tổ chức có thể dùng:

| Repository/namespace | Ai được ghi | Ai được đọc | Mục đích |
|---|---|---|---|
| build-temp/service-a | Build job của service A | Scanner, release pipeline | Artifact trung gian, có retention ngắn |
| security-results/service-a | Scanner job | Security team, release gate | Report và metadata scan |
| release/service-a | Release job được phê duyệt | Deploy job, consumer được phép | Package/image phát hành |
| cache/service-a | Cache publisher theo trust tier | Build job cùng trust tier | Cache dùng lại, không phải nguồn release |

Tên repository chỉ là minh họa. Điều quan trọng là permission boundary được áp dụng bằng registry policy, không chỉ quy ước đặt tên.

### Xác minh artifact trước khi cấp quyền push

Push job nên kiểm tra:

- Package/version có đúng convention và không xung đột release hiện có.
- Artifact digest được tính và lưu.
- SBOM/provenance/signature được tạo hoặc đính kèm.
- Scan result và approval gắn với cùng digest.
- Destination repository không phải namespace của dự án khác.
- Token chỉ cho phép push vào scope đã xác định.

Nếu registry hỗ trợ quarantine hoặc staging repository, upload vào đó trước rồi promote sau khi kiểm tra. Nếu không, dùng repository tạm có reader scope hạn chế và chỉ release service được phép publish vào repository chính thức.

## 6. Kiểm soát thay thế hoặc ghi đè package

### Release version nên bất biến

Thay thế package đã tồn tại dưới cùng version hoặc tag có thể phá vỡ khả năng tái lập. Hai consumer tải cùng tọa độ ở hai thời điểm khác nhau có thể nhận nội dung khác nhau. Điều này ảnh hưởng đến build, rollback, SBOM, chữ ký và điều tra sự cố.

Đối với release:

- Tắt overwrite/replace nếu registry hỗ trợ.
- Mỗi version phát hành chỉ được tạo một lần.
- Ghi nhận digest ngay khi publish.
- Dùng digest làm định danh triển khai.
- Nếu cần sửa package, phát hành version mới theo quy tắc versioning.
- Bảo vệ tag phát hành khỏi bị di chuyển hoặc xóa.
- Kiểm tra rằng copy/promote không làm thay đổi nội dung digest.

### Phân biệt version, tag và manifest

Một số hệ sinh thái cho phép nhiều tag trỏ đến cùng image digest; tag có thể được cập nhật mà không thay đổi nội dung image. Package version trong các registry khác có thể bị khóa bất biến hoặc cho phép publish lại tùy policy. Vì vậy, cần phân biệt:

- **Version/package coordinate:** tên và version mà package manager dùng để resolve.
- **Tag/alias:** nhãn có thể trỏ đến digest hoặc manifest khác.
- **Manifest:** mô tả nội dung hoặc tập layer của artifact.
- **Digest:** định danh nội dung dựa trên hash.
- **Signature/attestation:** bằng chứng về signer hoặc quy trình tạo artifact.

Nếu tag mutable được sử dụng cho kênh thử nghiệm, giới hạn ai được cập nhật và ghi audit mỗi lần di chuyển. Kênh production nên tham chiếu digest bất biến.

### Quy trình replace ngoại lệ

Nếu phải thay thế do publish nhầm hoặc sự cố:

1. Xác định package/version/tag và digest hiện tại.
2. Xác định consumer, deployment và workflow đã sử dụng digest đó.
3. Tạo incident/change record và chỉ định owner.
4. Đánh giá có thể phát hành version mới thay vì overwrite không.
5. Nếu overwrite bắt buộc, yêu cầu approval độc lập và quyền tạm thời.
6. Lưu bản cũ, digest cũ, lý do và bằng chứng trước khi thay.
7. Thực hiện thao tác qua principal chuyên biệt, không dùng token chung của build.
8. Ghi digest mới và tạo lại signature/provenance/SBOM nếu nội dung thay đổi.
9. Thông báo consumer và kiểm tra cache có thể giữ nội dung cũ.
10. Thu hồi quyền tạm thời và xác minh audit log.

Không thay thế âm thầm artifact đã được ký. Chữ ký cũ không còn chứng minh nội dung mới nếu digest thay đổi.

## 7. Hạn chế quyền xóa và quản lý vòng đời

### Delete là thao tác đặc quyền

Xóa package/version có thể làm hỏng build tái lập, rollback, triển khai đang chạy hoặc điều tra sự cố. Vì vậy:

- CI build/release thông thường không cần delete.
- Deploy job không có delete permission.
- Developer có thể yêu cầu xóa nhưng không nhất thiết được tự xóa release.
- Cleanup service chỉ xóa namespace tạm theo policy.
- Release package cần approval hoặc quy trình quản trị riêng.
- Registry administrator không dùng tài khoản admin hằng ngày.

Nếu registry cho phép xóa tag nhưng giữ manifest, hoặc xóa version nhưng giữ blob, hãy hiểu chính xác hành vi và tác động. Delete semantics khác nhau giữa các sản phẩm.

### Dùng retention thay cho xóa thủ công

Với cache và artifact tạm, đặt retention policy theo loại dữ liệu:

- Cache có thời hạn ngắn và có thể tái tạo.
- Build artifact tạm giữ đủ lâu cho scan, release và điều tra.
- Security report giữ theo yêu cầu audit.
- Release artifact giữ theo chính sách rollback và hỗ trợ.
- Artifact liên quan incident hoặc legal hold không bị cleanup tự động.

Retention job nên chạy dưới principal riêng, có scope namespace và action delete giới hạn. Cấu hình policy được review và audit; không để mọi pipeline tự thay đổi retention.

### Quarantine trước khi xóa

Khi package bị nghi ngờ hoặc không còn được phép sử dụng:

- Chặn download hoặc đánh dấu quarantine.
- Giữ digest, metadata, provenance, scan result và audit log.
- Xác định consumer và artifact phụ thuộc.
- Thông báo owner và security team.
- Xóa theo quy trình khi hết nhu cầu điều tra/retention.
- Giữ khả năng khôi phục nếu xóa nhầm.

Quarantine giúp ngăn sử dụng trong lúc điều tra mà vẫn bảo toàn bằng chứng. Nếu registry không có tính năng quarantine, có thể áp dụng deny policy hoặc proxy block theo package/version/digest.

### Bảo vệ artifact cần giữ

Release artifact có thể cần thiết cho rollback hoặc tái lập. Dùng retention lock, immutable repository, object lock hoặc backup được bảo vệ nếu nền tảng hỗ trợ. Kiểm tra ai có quyền phá retention lock hoặc xóa backup. Quyền đó nên nằm ngoài credential của pipeline thường ngày.

## 8. Promote artifact giữa các giai đoạn

### Promote đúng nội dung đã được kiểm tra

Một quy trình an toàn thường tách upload khỏi phát hành:

1. Build job push artifact vào repository tạm.
2. Scanner đọc artifact theo digest.
3. Security gate kiểm tra scan, signature, provenance và policy.
4. Approver hoặc policy engine cho phép promote.
5. Release service copy/promote đúng digest sang repository release.
6. Deploy job chỉ pull từ repository release.

Promote phải giữ nguyên digest. Nếu registry chuyển đổi manifest, nén lại layer hoặc tạo artifact mới, cần xác minh digest và tạo provenance phù hợp cho đối tượng đích.

### Tách quyền promote khỏi quyền push

Không để build job tự promote artifact vào release namespace chỉ vì build thành công. Build job tạo candidate; release principal có quyền promote sau khi gate đạt. Deploy principal chỉ đọc artifact được promote.

Nếu registry không có quyền promote riêng, dùng service hoặc pipeline trung gian có thể đọc candidate và ghi release. Credential của service đó chỉ cấp cho bước đã được approval.

### Không dùng tag mutable làm bằng chứng promote

Ghi nhận digest nguồn và đích, repository, thời gian, principal và approval. Nếu tag được cập nhật để trỏ đến digest mới, xác minh consumer dùng đúng digest đã được promote. Release record cần liên kết source commit, build run, scan result, provenance và deployment.

## 9. Audit và giám sát quyền registry

### Ghi nhận thao tác nhạy cảm

Audit log cần có tối thiểu:

- Principal và loại identity.
- Action: list, read, pull, push, replace, delete, promote hoặc configure.
- Resource: registry, project, repository, package, version/tag/digest.
- Kết quả: allowed/denied, success/failure.
- Thời gian và request/correlation ID.
- Source IP/network hoặc workload context nếu nền tảng cung cấp.
- Repository, workflow, ref, run ID và environment claim nếu có.
- Digest trước/sau cho thao tác thay thế hoặc promote.
- Approval/change ticket cho thao tác đặc quyền.

Không ghi token, password hoặc nội dung secret vào audit log. Bảo vệ log khỏi sửa/xóa bởi principal có quyền push package.

### Phát hiện hành vi bất thường

Cảnh báo khi:

- Pull request job cố push hoặc delete.
- Build job truy cập repository release không thuộc scope.
- Principal tải package từ namespace không liên quan.
- Version phát hành bị overwrite hoặc tag bị di chuyển ngoài quy trình.
- Có delete hàng loạt hoặc thay retention policy.
- Token được sử dụng từ workflow, ref hoặc network bất thường.
- Một principal mới có quyền admin hoặc wildcard.
- Artifact được deploy có digest khác scan/approval record.
- Credential tiếp tục hoạt động sau khi job kết thúc hoặc hết hạn.

Đánh giá cả denied event: các lần bị từ chối có thể cho thấy workflow cấu hình sai hoặc có nỗ lực truy cập ngoài phạm vi.

### Review quyền định kỳ

Theo lịch, rà soát:

- Principal không còn owner hoặc workflow không còn tồn tại.
- Token tĩnh cũ và credential có thời hạn dài.
- Role kế thừa quá rộng.
- Repository không có owner.
- Quyền delete/overwrite/admin không có lý do.
- Service account được dùng ở nhiều repository.
- Exception đã hết hạn nhưng chưa thu hồi.

Mỗi quyền cần có owner, mục đích và ngày review. Khi team hoặc pipeline thay đổi, cập nhật policy thay vì để quyền cũ tồn tại vô thời hạn.

## 10. Ví dụ thiết kế quyền cho một luồng build và release

Giả sử service A có repository dependency, build artifact và release image. Một mô hình principal có thể như sau:

| Principal | Dependency repo | Build-temp | Release repo | Security-results | Quyền delete |
|---|---|---|---|---|---|
| PR workflow | Pull | Không push hoặc push vào sandbox riêng | Không | Không | Không |
| Trusted build | Pull | Push | Không | Không | Không |
| Scanner | Pull | Pull | Không | Push report | Không |
| Release workflow | Pull | Pull | Push/promote, không overwrite | Read report | Không |
| Deploy workflow | Không hoặc pull tối thiểu | Không | Pull | Read trạng thái nếu cần | Không |
| Cleanup service | Không | Delete theo retention | Không | Theo retention riêng | Chỉ scope được quản lý |
| Registry admin | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Admin qua quy trình đặc quyền |

Luồng tham khảo:

```mermaid
flowchart LR
    PR["PR job<br/>read-only"] --> DEP["Dependency registry"]
    BUILD["Trusted build<br/>build-temp writer"] --> TEMP["Build-temp repository"]
    TEMP --> SCAN["Scanner<br/>read-only"]
    SCAN --> RESULT["Security results"]
    RESULT --> GATE{"Release gate"}
    GATE -->|Pass + approval| REL["Release publisher"]
    REL --> RELEASE["Immutable release repository"]
    RELEASE --> DEPLOY["Deploy job<br/>read-only"]
    CLEAN["Cleanup service"] --> TEMP
```

Các principal là danh tính riêng. Không chia sẻ token build-temp writer cho scanner hoặc deploy. Cleanup service chỉ có quyền xóa trong repository tạm và phải tuân theo retention.

Ví dụ policy dạng mô tả:

```yaml
principals:
  trusted-build:
    allow:
      - action: pull
        scope: dependency/service-a/*
      - action: push
        scope: build-temp/service-a/*
    deny:
      - action: overwrite
      - action: delete
      - action: administer

  release-publisher:
    require:
      workflow: protected-release
      approval: release-gate
      provenance: verified
    allow:
      - action: promote
        scope: build-temp/service-a/*
      - action: push
        scope: release/service-a/*
    deny:
      - action: delete
```

Đây là policy minh họa để thể hiện ý định. Cần chuyển thành cú pháp và cơ chế enforcement thực tế của registry hoặc publishing broker. Xác minh rằng quyền push không ngầm bao gồm overwrite; nếu có, phải dùng immutable repository hoặc lớp kiểm soát bổ sung.

## 11. Kiểm thử quyền upload, download, replace và delete

Kiểm thử bằng principal thử nghiệm và repository staging, không dùng release artifact thật. Mỗi thao tác cần xác nhận cả đường được phép và đường bị từ chối.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| PR job pull dependency đã được duyệt | Cho phép |
| PR job push vào release repository | Từ chối |
| Trusted build push vào build-temp của service mình | Cho phép |
| Trusted build push sang repository service khác | Từ chối |
| Trusted build overwrite version đã tồn tại | Từ chối |
| Scanner pull artifact theo digest | Cho phép |
| Scanner push image vào release repository | Từ chối |
| Deploy job pull release digest đã phê duyệt | Cho phép |
| Deploy job push, replace hoặc delete package | Từ chối |
| Release publisher promote khi thiếu scan/approval | Từ chối |
| Release publisher promote đúng digest sau gate | Cho phép |
| Cleanup service xóa cache hết hạn trong scope | Cho phép và audit |
| Cleanup service xóa release artifact | Từ chối |
| Developer đổi retention hoặc cấp quyền admin | Từ chối nếu không có role/approval |
| Token hết hạn hoặc sai audience | Từ chối |
| Principal dùng token từ workflow/ref không hợp lệ | Từ chối |
| Tag production bị di chuyển ngoài quy trình | Cảnh báo hoặc policy chặn |
| Digest deploy khác digest đã scan | Deploy gate từ chối |
| Principal bị thu hồi tiếp tục gọi registry | Từ chối |

### Tiêu chí chấp nhận

- Mỗi job có principal riêng hoặc identity có scope tương đương riêng.
- Download/pull không ngầm cấp upload, replace, delete hoặc admin.
- Upload chỉ vào namespace được chỉ định.
- Release version bất biến hoặc overwrite được kiểm soát độc lập.
- Delete không có trong credential pipeline thường ngày.
- Promote yêu cầu provenance, scan và approval theo policy.
- Token có thời hạn, audience và scope tối thiểu.
- Audit log ghi principal, action, resource và kết quả.
- Các test allow/deny bao phủ cả thao tác hợp lệ và vượt scope.
- Có quy trình thu hồi credential, quarantine và khôi phục artifact.

## 12. Ứng phó khi credential hoặc artifact bị lạm dụng

Khi phát hiện push, overwrite hoặc delete trái phép:

1. Thu hồi token/session hoặc workload identity của principal liên quan.
2. Chặn các request mới từ workflow/runner có dấu hiệu bị xâm nhập.
3. Xác định repository, package, version, tag và digest bị tác động.
4. So sánh audit log với release record và provenance.
5. Xác định consumer đã tải hoặc deploy artifact bị ảnh hưởng.
6. Quarantine package/tag/digest đáng ngờ để ngăn sử dụng tiếp.
7. Khôi phục artifact từ bản sao hoặc build lại từ source và dependency đã xác minh.
8. Tạo lại signature, provenance và SBOM cho artifact mới.
9. Kiểm tra cache của consumer và buộc xác minh digest trước khi tiếp tục.
10. Xoay vòng credential liên quan và rà soát quyền kế thừa.
11. Xác định nguyên nhân: token quá rộng, workflow không tin cậy, policy sai hay registry bị xâm nhập.
12. Cập nhật policy, test regression và lưu bằng chứng điều tra.

Nếu artifact đã được deploy, kiểm tra môi trường đang chạy và quyết định rollback hoặc redeploy theo quy trình incident. Xóa package khỏi registry không tự động thu hồi bản đã được tải hoặc đang chạy.

## 13. Checklist review quyền registry

- [ ] Đã liệt kê các hành động list/read/pull/push/replace/delete/promote/configure/administer.
- [ ] Đã xác minh ý nghĩa thực tế của từng role trên registry đang sử dụng.
- [ ] Principal được tách theo developer, PR, build, scan, release, deploy, cleanup và admin.
- [ ] Quyền có scope theo project/repository/namespace/package và context khi nền tảng hỗ trợ.
- [ ] Policy deny-by-default; quyền kế thừa và wildcard đã được rà soát.
- [ ] PR job không có release credential hoặc quyền push/delete.
- [ ] Build job chỉ push vào repository tạm của service.
- [ ] Scanner và deploy job chỉ có quyền đọc cần thiết.
- [ ] Release publisher chỉ hoạt động sau security gate và approval.
- [ ] Release version được bảo vệ khỏi overwrite; tag mutable được kiểm soát riêng.
- [ ] Delete được giới hạn cho cleanup service hoặc admin theo retention.
- [ ] Artifact được promote theo digest và provenance giữ nguyên nội dung.
- [ ] Token có scope, audience, thời hạn và quy trình thu hồi.
- [ ] Audit log ghi principal, action, resource, result và digest liên quan.
- [ ] Có cảnh báo cho overwrite, delete, quyền admin mới và truy cập ngoài scope.
- [ ] Đã kiểm thử allow/deny trên repository staging.
- [ ] Có quy trình quarantine, khôi phục, rebuild và incident response.

Phân quyền tải lên, tải xuống, thay thế và xóa gói là một phần của chuỗi tin cậy CI/CD. Khi mỗi job có danh tính riêng, quyền được giới hạn theo hành động và repository, release artifact không thể bị ghi đè tùy tiện, còn thao tác xóa được quản lý bằng retention và audit, registry trở thành điểm kiểm soát có thể kiểm toán. Artifact chỉ nên được tiêu thụ hoặc triển khai theo digest đã xác minh, với quyền của consumer đủ để đọc đúng nội dung nhưng không đủ để thay đổi nguồn phát hành.
