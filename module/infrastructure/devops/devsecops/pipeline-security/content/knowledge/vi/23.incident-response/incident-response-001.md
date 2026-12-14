# Nhận diện dấu hiệu pipeline, máy chạy hoặc gói phần mềm bị can thiệp

Pipeline CI/CD là một chuỗi hệ thống có quyền truy cập source code, dependency, secret, signing service, artifact registry và môi trường triển khai. Khi một mắt xích bị xâm nhập, thay đổi có thể lan sang các bước sau mà vẫn tạo ra build hoặc release trông có vẻ bình thường. Vì vậy, ứng phó sự cố cần nhận diện được những dấu hiệu bất thường ở cả control plane, workflow, runner, danh tính, package, artifact và deployment.

Dấu hiệu bị can thiệp không phải lúc nào cũng là cảnh báo malware rõ ràng. Chúng có thể là workflow revision lạ, quyền token tăng đột ngột, runner chạy ngoài lịch, package có digest khác, artifact thiếu provenance, log bị gián đoạn, signing identity bất thường hoặc deployment không liên kết được với release đã duyệt. Một dấu hiệu riêng lẻ có thể do thay đổi hợp lệ; nhiều dấu hiệu tương quan theo cùng run, principal hoặc artifact có thể cho thấy sự cố chuỗi cung ứng.

Bài học này tập trung vào cách xây dựng baseline, nhận diện chỉ báo xâm nhập, liên kết sự kiện xuyên pipeline và phân biệt hoạt động bình thường với hành vi cần điều tra. Khi có dấu hiệu đáng tin, ưu tiên bảo toàn bằng chứng, cô lập phạm vi bị ảnh hưởng, thu hồi quyền có nguy cơ và xác minh lại artifact trước khi tiếp tục phát hành.

## 1. Phạm vi cần quan sát trong pipeline CI/CD

Một cuộc xâm nhập có thể bắt đầu ở source control, tài khoản developer, workflow, action bên thứ ba, runner, package registry, build dependency, signing service hoặc cloud account. Vì vậy, quan sát chỉ log của job build là không đủ.

Các miền cần theo dõi:

| Miền | Thành phần | Dấu hiệu cần nhận diện |
|---|---|---|
| Source control | Repository, branch, tag, pull request, ruleset | Thay đổi trái phép, review bị bỏ qua, actor lạ |
| Pipeline control plane | Workflow, CI settings, runner registration, secrets | Quyền hoặc cấu hình thay đổi bất thường |
| Runner | Host, image, agent, workspace, cache | Process, network, image hoặc persistence lạ |
| Identity | User, service account, OIDC, token, signing role | Token/role ngoài dự kiến, quyền tăng hoặc truy cập sai phạm vi |
| Dependency | Package, action, plugin, base image | Version/digest thay đổi, nguồn không được phép |
| Artifact | Binary, image, package, SBOM, provenance | Digest mismatch, chữ ký lạ, thiếu bằng chứng |
| Registry | Upload, overwrite, delete, promotion | Artifact bị thay hoặc phát hành ngoài quy trình |
| Deployment | Release, cluster, cloud resource, runtime | Deploy không có approval hoặc digest không khớp |
| Telemetry | Log, audit, alert, collector | Khoảng trống, timestamp lạ, log bị tắt hoặc bị sửa |

Inventory các thành phần và luồng tin cậy trước khi thiết kế detection. Nếu không biết runner nào được phép build production, workflow nào được phép ký hoặc registry nào là nguồn chuẩn, sẽ khó phân biệt hoạt động hợp lệ với dấu hiệu xâm nhập.

## 2. Xây dựng baseline cho hoạt động bình thường

Detection cần biết trạng thái bình thường để nhận ra sai lệch. Baseline không chỉ là danh sách IP hoặc tên runner; nó mô tả hành vi được phép theo repository, workflow, principal, thời gian và môi trường.

Các dữ liệu baseline nên có:

- Repository, branch và workflow được phép phát hành.
- Workflow revision, reusable workflow và action version đã duyệt.
- Runner pool, image digest, operating system và agent version.
- Principal/service account và role được phép dùng ở từng job.
- Issuer, audience và claim OIDC hợp lệ.
- Registry, namespace, package source và artifact destination.
- Dependency lockfile, version và digest được chấp nhận.
- Signing identity, key ID và policy ký.
- Mẫu build duration, job sequence và network egress bình thường.
- Environment approval, deployment target và rollout pattern.
- Nguồn log bắt buộc và chu kỳ heartbeat.

Baseline cần có owner, version, thời điểm cập nhật và lý do thay đổi. Không tự động học mọi hành vi mới thành bình thường vì attacker có thể tạo hành vi độc hại rồi khiến hệ thống học theo. Thay đổi baseline liên quan đến quyền, signer, runner hoặc release workflow cần review độc lập.

## 3. Phân biệt thay đổi hợp lệ với thay đổi đáng ngờ

Không phải mọi thay đổi bất thường đều là xâm nhập. Release khẩn cấp, migration runner, nâng phiên bản action hoặc thay đổi registry có thể tạo tín hiệu mới.

Khi triage, kiểm tra:

1. Thay đổi có ticket/change record hoặc pull request được duyệt không?
2. Người thực hiện có đúng owner và role không?
3. Approval có xảy ra trước thay đổi không?
4. Thay đổi có nằm trong phạm vi và thời gian dự kiến không?
5. Có review độc lập cho thay đổi đặc quyền không?
6. Artifact digest, workflow revision và provenance có thay đổi như dự kiến không?
7. Các hệ thống liên quan có ghi nhận cùng một release/change ID không?
8. Có dấu hiệu khác đi kèm như token mới, runner lạ hoặc log gap không?

Một thao tác có change record vẫn có thể bị lạm dụng nếu tài khoản hoặc quy trình phê duyệt bị chiếm quyền. Change record là bằng chứng hỗ trợ, không phải lý do tự động đóng cảnh báo.

## 4. Dấu hiệu bất thường trong source control

Source control là nơi xác định mã và workflow được đưa vào build. Theo dõi các sự kiện:

- Thay đổi branch protection hoặc ruleset.
- Tắt required review, status check hoặc signed commit policy.
- Thêm hoặc thay đổi repository administrator.
- Thay đổi deploy key, webhook, app installation hoặc token permission.
- Tạo branch/tag release ngoài quy trình.
- Force-push hoặc xóa tag được bảo vệ.
- Pull request được merge bởi actor không có quyền.
- Thay đổi CODEOWNERS hoặc file workflow mà thiếu review bắt buộc.
- Thêm submodule, dependency source hoặc remote repository lạ.
- Thay đổi default branch hoặc repository visibility.
- Tạo release từ commit không có lịch sử review tương ứng.

Một dấu hiệu đáng chú ý là workflow hoặc policy bị thay đổi ngay trước một release, đặc biệt khi thay đổi làm giảm approval, tăng permission hoặc chuyển artifact destination. Đối chiếu commit SHA, author identity, approver, timestamp và workflow revision đã thực thi.

## 5. Dấu hiệu bất thường trong workflow và CI control plane

Workflow định nghĩa trigger, quyền, runner và thứ tự bước. Theo dõi cả file workflow trong Git lẫn cấu hình control plane ngoài repository.

Các dấu hiệu:

- Workflow mới xuất hiện hoặc workflow cũ được sửa ngoài change process.
- Trigger mới cho phép chạy trên event không dự kiến.
- Job nhận thêm quyền ghi, deploy hoặc OIDC.
- Secret được chuyển từ scope hẹp sang scope toàn workflow/repository.
- Action/reusable workflow đổi sang source hoặc revision chưa review.
- Job release bỏ qua scan, approval, signature hoặc provenance gate.
- Artifact được upload vào registry/namespace khác.
- Runner label hoặc pool thay đổi sang máy không được quản lý.
- Workflow schedule hoặc manual trigger được thêm ngoài lịch.
- CI administrator, webhook hoặc integration mới được cấp quyền.
- Log/audit configuration bị tắt hoặc giảm phạm vi.
- Workflow run xuất hiện từ branch, actor hoặc event không nằm trong baseline.

Đặc biệt chú ý thay đổi có thể làm giảm khả năng quan sát hoặc cho phép cùng một job vừa chạy mã không tin cậy vừa nhận quyền production.

## 6. Dấu hiệu runner bị xâm nhập

Runner thực thi mã và thường tiếp cận source, token tạm thời, cache và artifact. Dấu hiệu bất thường có thể xuất hiện ở host, container, process, network hoặc trạng thái sau job.

Các chỉ báo cần điều tra:

- Runner mới đăng ký hoặc runner cũ tái xuất hiện ngoài lịch.
- Runner image/agent version hoặc boot measurement thay đổi không có phê duyệt.
- Job chạy trên runner pool không đúng trust tier.
- Process hoặc service tồn tại sau khi job kết thúc.
- Workspace, startup script, scheduled task hoặc service configuration thay đổi ngoài baseline.
- Outbound connection tới domain/IP không thuộc dependency hoặc service allowlist.
- Runner truy cập metadata endpoint hoặc cloud API không cần cho job.
- Job đọc file, volume hoặc cache của job khác.
- CPU, network egress hoặc thời lượng job tăng bất thường.
- Runner không thực hiện cleanup hoặc báo cáo trạng thái offline không giải thích được.
- Log agent bị thiếu, bị dừng hoặc timestamp không liên tục.
- Host tạo artifact ngoài đường dẫn hoặc quy trình đã định nghĩa.

Không kết luận runner bị xâm nhập chỉ từ một process lạ. Đối chiếu runner image, job command, toolchain, owner, thời gian và network destination. Nếu có dấu hiệu persistence hoặc credential access ngoài phạm vi, cô lập runner và bảo toàn disk/log theo quy trình.

## 7. Dấu hiệu bất thường về identity và credential

Credential bị lạm dụng có thể khiến pipeline chạy đúng workflow nhưng dưới principal sai hoặc với quyền vượt mức.

Theo dõi:

- Token được cấp cho workflow hoặc audience không mong đợi.
- OIDC subject, repository, ref hoặc environment claim khác baseline.
- Role assumption từ runner/job không có quyền.
- Service account mới hoặc role binding được mở rộng.
- Token được dùng sau thời điểm job kết thúc hoặc sau TTL dự kiến.
- Secret manager access từ runner, region hoặc service không liên quan.
- Nhiều lần xác thực thất bại hoặc truy cập secret bị từ chối.
- Signing request từ workflow không nằm trong allowlist.
- Key rotation, key disable hoặc trust policy change ngoài change process.
- Principal đọc secret không cần cho job hoặc môi trường.
- Credential được dùng từ nhiều runner hoặc vị trí không tương quan.
- Permission được nâng ngay trước khi publish hoặc deploy.

Kết hợp identity event với workflow run ID, runner ID, artifact digest và deployment ID. Không chỉ dựa vào tên account; dùng principal ID, token issuer, audience và resource scope.

## 8. Dấu hiệu dependency hoặc package bị can thiệp

Dependency có thể bị thay thế ở registry, package bị chiếm quyền phát hành hoặc lockfile bị chỉnh để kéo mã từ nguồn khác.

Các dấu hiệu:

- Package version thay đổi ngoài pull request được duyệt.
- Lockfile digest hoặc integrity field khác baseline.
- Dependency được tải từ registry/domain không được phê duyệt.
- Package metadata, maintainer hoặc signing identity thay đổi bất thường.
- Một version mới xuất hiện nhưng không có release provenance phù hợp.
- Install script hoặc plugin mới bắt đầu tạo network egress khác thường.
- Cache trả về package có digest khác nguồn chuẩn.
- Package archive chứa file thực thi hoặc cấu hình ngoài nội dung dự kiến.
- Base image tag trỏ tới digest mới ngoài lịch cập nhật.
- Build output thay đổi dù source và declared dependencies không đổi.
- Action hoặc reusable workflow được tham chiếu bằng tag di động thay vì revision cố định.

Không coi version pin là đủ. Cần xác minh digest và nguồn registry. Nếu package bị nghi can thiệp, ngừng sử dụng version liên quan, lưu bản sao phục vụ điều tra và xác định những artifact nào đã được build từ dependency đó.

## 9. Dấu hiệu artifact hoặc registry bị thay đổi

Artifact là đối tượng được triển khai; thay đổi ngoài quy trình có thể biến một release hợp lệ thành bản khác.

Các dấu hiệu:

- Digest khác với build output hoặc release record.
- Tag bị ghi đè hoặc chuyển sang digest khác.
- Artifact được upload bởi principal không phải publisher hợp lệ.
- Artifact được publish trước khi security gate hoàn tất.
- Signature không có, không hợp lệ hoặc signer identity không đúng.
- Provenance subject không khớp digest.
- Provenance chỉ tới repository, commit hoặc builder không được phép.
- SBOM hoặc scan result không tương ứng artifact digest.
- Artifact bị xóa, thay thế hoặc promote ngoài workflow.
- Có package/image được tạo ngoài thời gian build đã ghi nhận.
- Registry audit log có khoảng trống hoặc thay đổi policy bất thường.

Nếu digest không khớp, không triển khai artifact để "kiểm tra thử". Giữ artifact trong vùng cách ly, lấy metadata độc lập và xác minh nguồn. Không dùng tag để khôi phục nếu tag có thể đã bị ghi đè; truy xuất bằng digest và audit event.

## 10. Dấu hiệu signing service và provenance bị lạm dụng

Signing service có thể trở thành điểm nâng quyền trong chuỗi cung ứng. Theo dõi:

- Sign request từ workflow, repository hoặc environment không được phép.
- Nhiều digest khác thường được ký trong một khoảng ngắn.
- Signing identity không khớp release workflow.
- Key được dùng ngoài thời gian hoặc region bình thường.
- Trust root, issuer allowlist hoặc certificate policy thay đổi.
- Attestation thiếu source, builder hoặc invocation metadata bắt buộc.
- Provenance được phát hành từ runner tự quản lý không được tin cậy.
- Transparency log hoặc signing audit có gap.
- Key bị disable/rotate nhưng vẫn có request hoặc artifact cũ được chấp nhận.
- Artifact được ký nhưng không có scan/gate evidence tương ứng.

Chữ ký hợp lệ không loại trừ compromise. Nếu signer hoặc signing service bị lạm dụng, cần xác định thời gian bắt đầu, toàn bộ digest đã ký và các deployment liên quan. Thu hồi trust theo policy, không chỉ xóa key khỏi workflow.

## 11. Dấu hiệu bất thường trong deployment và runtime

Một pipeline có thể bị can thiệp ở bước deploy dù build và signature đều hợp lệ. Theo dõi:

- Deployment không có approval hoặc change reference.
- Deployment target, namespace, account hoặc region khác dự kiến.
- Runtime image digest không khớp release record.
- Rollout được khởi động bởi principal hoặc workflow lạ.
- Manifest, Helm values hoặc Terraform plan thay đổi ngoài review.
- Admission policy bị tắt hoặc bypass.
- Workload nhận service account hoặc privilege cao hơn baseline.
- Runtime image pull từ registry không được phép.
- Rollback hoặc scale event bất thường.
- Deployment xảy ra ngoài release window hoặc ngay sau thay đổi IAM.
- Cloud API ghi nhận tài nguyên bị sửa trực tiếp ngoài pipeline.
- Deployment controller hoặc agent bị thay đổi.

Đối chiếu digest thực tế đang chạy với digest đã được xác minh trước deploy. Nếu runtime drift, xác định nó đến từ pipeline, operator, controller hay thao tác trực tiếp qua cloud console/API.

## 12. Dấu hiệu từ network và hành vi tiến trình

Network telemetry có thể giúp nhận diện runner hoặc build script bị lạm dụng. Tập trung vào sai lệch so với nhu cầu công việc đã định nghĩa.

Các dấu hiệu:

- Egress tới domain/IP chưa có trong dependency hoặc service allowlist.
- Kết nối tới metadata endpoint từ job không cần cloud identity.
- Truy cập vào cluster, database hoặc control plane từ build runner.
- DNS query bất thường so với toolchain và package source.
- Upload dữ liệu lớn không tương quan với artifact publish.
- Process mở socket hoặc gọi executable ngoài baseline.
- Job tải script/tool từ URL không được pin hoặc phê duyệt.
- Runner truy cập registry khác với registry khai báo.
- Kết nối kéo dài sau khi workflow kết thúc.

Network anomaly cần được gắn với process, user, runner, job và thời điểm. IP hoặc domain lạ riêng lẻ chưa đủ kết luận; kiểm tra proxy, mirror, CDN và dịch vụ mới được phê duyệt. Không bỏ qua egress bất thường chỉ vì TLS connection thành công.

## 13. Dấu hiệu log bị gián đoạn hoặc bị thao túng

Khoảng trống telemetry có thể che hành vi xâm nhập. Theo dõi:

- Logging bị tắt hoặc collector config bị thay đổi.
- Runner ngừng gửi heartbeat trong lúc job đang hoạt động.
- Event sequence bị thiếu hoặc timestamp lệch bất thường.
- Audit log của source control, cloud hoặc registry không có sự kiện kỳ vọng.
- Storage retention, object lock hoặc bucket policy bị thay đổi.
- Delete/overwrite attempt hoặc bulk export bất thường.
- Collector nhận event trễ hàng loạt sau khoảng trống.
- Hash chain, signature hoặc anchor không xác minh được.
- Một nguồn log đột ngột giảm volume hoặc thay đổi schema.
- Job báo success nhưng không có log step hoặc artifact metadata tương ứng.

Không diễn giải "không có log" thành "không có hoạt động". Ghi nhận telemetry gap như một finding độc lập, xác định thời gian, nguồn và các quyết định đã được thực hiện trong khoảng đó.

## 14. Tương quan nhiều tín hiệu thay vì cảnh báo đơn lẻ

Detection mạnh hơn khi kết hợp nhiều sự kiện theo cùng run, principal, runner hoặc artifact.

Ví dụ các chuỗi đáng điều tra:

| Tín hiệu kết hợp | Khả năng cần kiểm tra |
|---|---|
| Workflow permission tăng + runner mới + signing request ngoài lịch | Đường phát hành có thể bị chiếm quyền |
| Lockfile đổi + package source lạ + build output digest thay đổi | Dependency có thể bị thay thế |
| Runner egress bất thường + secret manager access + log gap | Credential có thể bị thu thập và dấu vết bị giảm |
| Registry overwrite + signature mismatch + deploy digest khác | Artifact có thể bị thay sau gate |
| Branch protection giảm + release tag mới + approval thiếu | Release có thể đi vòng review |
| Provenance builder lạ + artifact được promote production | Artifact có thể đến từ build không tin cậy |
| Role binding tăng + deploy ngoài lịch + runtime image drift | Deployment identity hoặc control plane có thể bị lạm dụng |

Sử dụng correlation ID, run ID, commit SHA, runner ID, principal ID và artifact digest để liên kết. Đặt ngưỡng và cửa sổ thời gian phù hợp để tránh kết hợp các sự kiện không liên quan.

## 15. Đánh giá mức độ nghiêm trọng và phạm vi ảnh hưởng

Triage cần phân loại dựa trên tài sản, quyền, khả năng lan rộng và bằng chứng.

Các yếu tố:

- Có liên quan production, signing key hoặc cloud administrator không?
- Có credential thật bị truy cập hoặc sử dụng không?
- Có artifact đã được publish hoặc deploy không?
- Có thể xác định chính xác commit, digest và runner không?
- Có bằng chứng source, package hoặc builder bị sửa không?
- Phạm vi chỉ một job hay nhiều repository/runner?
- Có dấu hiệu persistence hoặc truy cập ngoài thời gian job không?
- Telemetry có đầy đủ để xác định phạm vi không?
- Có tác động tới khách hàng, dữ liệu hoặc dịch vụ không?

Ví dụ phân loại vận hành:

- **Critical:** signing key/production identity bị compromise; artifact độc hại có thể đã được deploy; control plane production bị kiểm soát.
- **High:** runner privileged bị nghi xâm nhập; package hoặc artifact release bị thay; workflow deploy bị sửa ngoài approval.
- **Medium:** thay đổi bất thường có phạm vi hẹp, chưa có bằng chứng credential/artifact bị lạm dụng.
- **Low/Informational:** sai lệch baseline đã được giải thích và có change record hợp lệ.

Mức độ cuối cùng phải theo policy incident của tổ chức. Khi chưa rõ phạm vi nhưng có quyền production hoặc signing liên quan, chọn mức xử lý thận trọng và mở điều tra.

## 16. Phản ứng ban đầu khi phát hiện dấu hiệu xâm nhập

Khi có chỉ báo đáng tin, không tiếp tục phát hành chỉ để xác nhận nghi ngờ. Thực hiện quy trình ban đầu:

1. Tạo incident/case ID và ghi thời điểm phát hiện.
2. Xác định repository, workflow, run, runner, principal và artifact liên quan.
3. Bảo toàn log, audit, metadata và artifact theo quy trình.
4. Đánh giá liệu pipeline hoặc credential còn đang bị lạm dụng không.
5. Tạm dừng workflow/release có rủi ro theo authority của incident team.
6. Cô lập runner hoặc principal bị nghi ngờ.
7. Thu hồi hoặc hạn chế credential có nguy cơ.
8. Chặn artifact/digest bị nghi ngờ khỏi promote/deploy.
9. Thông báo owner và incident commander theo quy trình.
10. Ghi lại mọi hành động containment và người phê duyệt.

Không xóa runner, workspace hoặc artifact trước khi xác định cần bảo toàn gì. Nếu cần dừng tiến trình để hạn chế tác động, ghi nhận quyết định và thời điểm trước khi thực hiện trong phạm vi có thể.

## 17. Cô lập runner và bảo toàn trạng thái

Runner bị nghi compromise cần được đưa khỏi pool nhận job mới. Cách cô lập phụ thuộc mức độ và khả năng bảo toàn evidence.

Các bước thường dùng:

- Disable runner registration hoặc mark offline qua control plane.
- Chặn runner nhận job mới.
- Cô lập network theo incident procedure.
- Thu thập runner ID, image digest, agent version và job history.
- Bảo toàn disk snapshot, process metadata và relevant logs khi cần.
- Ghi nhận container, workspace, cache và volume liên quan.
- Thu thập outbound connection và DNS/proxy evidence.
- Kiểm tra runner credential, service account và role.
- Không tái sử dụng host cho trusted build trước khi reimage.
- Thay runner bằng image sạch đã xác minh.

Nếu runner ephemeral đã bị hủy, thu thập log từ control plane, cloud audit, artifact metadata và network telemetry. Việc runner biến mất không đồng nghĩa rủi ro đã được loại bỏ; credential hoặc artifact tạo ra trước đó vẫn có thể bị ảnh hưởng.

## 18. Xử lý credential và identity có thể bị lộ

Khi runner hoặc workflow bị nghi xâm nhập, xem credential có thể đã được đọc hoặc sử dụng.

Xác định:

- Secret nào được cấp cho job và step.
- Token nào được mint và thời hạn.
- OIDC role nào được assume.
- Registry, signing, cloud và deployment API nào đã được truy cập.
- Service account nào có quyền kế thừa.
- Có credential tĩnh trong file, cache hoặc workspace không.

Hành động có thể gồm:

- Revoke token/session còn hiệu lực.
- Rotate secret và key bị nghi lộ.
- Disable hoặc giới hạn role.
- Thu hồi signing identity hoặc cập nhật trust policy.
- Kiểm tra audit access và hành vi bất thường.
- Cấp credential mới theo nguyên tắc least privilege.
- Xác minh credential cũ bị từ chối.

Không chỉ xóa secret khỏi workflow. Nếu credential đã bị đọc, phải coi nó có thể bị sao chép và thực hiện revoke/rotate theo quy trình. Giữ mapping giữa credential ID, owner và thời điểm thu hồi; không ghi giá trị secret vào incident record.

## 19. Cách ly package, artifact và release bị nghi can thiệp

Nếu dependency hoặc artifact có dấu hiệu bị thay, ngăn nó đi tiếp qua pipeline.

Thực hiện:

1. Ghi package coordinate, version, registry và digest.
2. Ghi artifact digest, tag, signature và provenance liên quan.
3. Chặn promote/deploy theo digest hoặc namespace.
4. Bảo toàn bản sao để điều tra trong kho cách ly.
5. Xác minh source registry, publisher identity và release metadata.
6. Tìm build run và repository đã tiêu thụ package/artifact.
7. Xác định artifact downstream được tạo từ dependency đó.
8. Kiểm tra deployment đã nhận digest bị ảnh hưởng.
9. Rebuild từ source/dependency đã xác minh.
10. Publish artifact mới và ký/attest lại.
11. Đánh dấu digest cũ không được chấp nhận.

Không chỉ xóa tag hoặc package metadata. Bản sao có thể tồn tại trong cache, mirror, registry vùng khác hoặc máy đã pull. Dùng digest để truy vết và phối hợp với owner registry theo quy trình thu hồi.

## 20. Xác định blast radius từ dependency tới production

Một package bị can thiệp có thể ảnh hưởng nhiều repository và artifact. Cần xây dựng đồ thị tác động thay vì chỉ xem job phát hiện đầu tiên.

Truy vấn theo:

- Package name/version/digest.
- Lockfile và dependency graph.
- Base image digest.
- Build run ID và builder identity.
- Artifact digest và provenance.
- Registry upload/download event.
- Deployment ID và runtime image digest.
- Repository, branch và release window.
- Runner pool và cache namespace.
- Signing identity và attestation records.

Xác định cả artifact chưa phát hành, artifact đã publish, artifact đã promote và workload đang chạy. Ghi rõ phạm vi chưa xác minh do thiếu log hoặc metadata. Nếu một nguồn telemetry bị gián đoạn, không giả định không có sự kiện trong khoảng đó.

## 21. Bảo toàn bằng chứng và chain of custody

Bằng chứng cần được giữ nguyên để điều tra có thể tái lập.

Danh mục thường cần thu thập:

- Source commit, diff, review và repository audit.
- Workflow revision, run metadata và job logs.
- Runner image, snapshot, process và network evidence.
- IAM/OIDC/secret manager access logs.
- Dependency package và digest.
- Artifact, signature, provenance và SBOM.
- Registry upload/download/overwrite events.
- Deployment approval, manifest và runtime digest.
- Exception/policy decision và audit.
- Timeline, correlation IDs và incident actions.

Với mỗi evidence, ghi source, người thu thập, thời điểm, timezone, tool/version, digest, nơi lưu và mọi thao tác sao chép/biến đổi. Giữ raw evidence ở nơi có quyền hạn chế và immutable retention nếu có. Phân tích trên bản sao; bản đã redact hoặc normalize phải được ghi là derived evidence và liên kết digest với bản gốc.

## 22. Xác minh tính toàn vẹn của bằng chứng

Khi có thể, tính digest ngay sau khi thu thập và đối chiếu với metadata nguồn. Với event stream hoặc log archive, xác minh sequence, signature, hash chain hoặc transparency anchor theo thiết kế.

Kiểm tra:

- Tệp có đúng kích thước và định dạng không?
- Digest có khớp metadata độc lập không?
- Timestamp nguồn và ingest có hợp lý không?
- Có event gap hoặc record bị truncate không?
- Evidence có được lưu trong immutable storage không?
- Ai có quyền đọc, ghi, delete hoặc thay retention?
- Có bản sao độc lập hoặc backup không?
- Công cụ phân tích có làm thay đổi raw file không?

Hash xác nhận nội dung không đổi so với digest tham chiếu; nó không tự chứng minh nội dung ban đầu là thật. Kết hợp nguồn tạo, audit event, chữ ký và chain of custody để đánh giá độ tin cậy.

## 23. Khôi phục pipeline từ trạng thái sạch

Không đưa runner hoặc workflow bị nghi xâm nhập trở lại sử dụng chỉ bằng cách xóa file đáng ngờ. Cần xây dựng lại từ nguồn đã xác minh.

Các bước phục hồi:

- Reimage runner từ image đã ký và được phê duyệt.
- Thay hoặc xác minh agent, toolchain và deployment tools.
- Khôi phục workflow/policy từ revision được review.
- Rotate credential và cập nhật trust policy.
- Xác minh dependency từ registry và digest đáng tin.
- Rebuild artifact trong trusted builder sạch.
- Tạo SBOM, provenance và signature mới.
- Chạy đầy đủ security gates.
- So sánh artifact digest và kết quả với baseline/release record.
- Chỉ mở lại publish/deploy khi incident owner chấp thuận.

Nếu control plane hoặc signing service bị ảnh hưởng, phải khôi phục trust root và policy trước khi tin artifact mới. Không sử dụng chữ ký từ identity chưa được xác minh lại.

## 24. Xác minh sau khôi phục và theo dõi tăng cường

Sau khi khôi phục, cần chứng minh các đường xâm nhập đã bị loại bỏ và pipeline hoạt động từ trạng thái tin cậy.

Kiểm tra:

- Runner mới dùng image/version đã xác minh.
- Không còn process, account, key hoặc scheduled task bất thường.
- Workflow permissions trở về baseline.
- Branch protection, approval và required checks được khôi phục.
- OIDC trust policy chỉ chấp nhận workflow/job được phép.
- Secret cũ bị revoke; credential mới có scope/TTL đúng.
- Dependency và artifact digest được xác minh.
- Signature/provenance gắn đúng source và builder.
- Registry không còn promote digest bị block.
- Runtime deployment dùng digest được phê duyệt.
- Log/telemetry đầy đủ và collector hoạt động.
- Detection rule được cập nhật từ indicator đã xác nhận.

Theo dõi tăng cường trong khoảng thời gian do incident commander và security owner quyết định. Theo dõi runner mới, signing request, package download, role assumption và deployment event. Chỉ đóng incident khi bằng chứng cho thấy containment, eradication và recovery đã đạt tiêu chí.

## 25. Runbook theo loại chỉ báo

Bảng dưới đây giúp chuyển alert thành bước triage đầu tiên:

| Chỉ báo | Kiểm tra đầu tiên | Hành động thận trọng |
|---|---|---|
| Workflow permission thay đổi | Diff, actor, approval, run gần nhất | Tạm dừng release nếu quyền production bị mở rộng trái phép |
| Runner lạ hoặc image đổi | Runner ID, image digest, registration audit | Cách ly runner và bảo toàn evidence |
| Token/role bất thường | Issuer, audience, subject, resource audit | Revoke token/role nếu có dấu hiệu lạm dụng |
| Package digest mismatch | Lockfile, registry metadata, cache và consumer builds | Block package/digest và xác định downstream |
| Artifact signature/provenance sai | Digest, signer identity, builder và source claims | Quarantine artifact, chặn deploy |
| Registry overwrite/delete | Principal, timestamp, digest và promotion record | Khóa quyền ghi liên quan và giữ audit |
| Deploy ngoài approval | Deployment ID, approver, principal, runtime digest | Dừng rollout hoặc cô lập workload theo incident policy |
| Log gap hoặc retention change | Collector health, control-plane audit, storage policy | Bảo toàn nguồn thay thế và điều tra tampering |
| Egress từ runner bất thường | Process, destination, job context và network flow | Cô lập runner nếu không giải thích được |

Runbook cần chỉ định owner, escalation path, quyền ra quyết định và cách liên hệ incident response. Không tự động thực hiện thao tác phá hủy hoặc xóa bằng chứng chỉ dựa trên một alert chưa xác minh.

## 26. Kiểm thử detection và diễn tập

Detection cần được kiểm thử định kỳ bằng dữ liệu giả và kịch bản không gây ảnh hưởng production.

Các bài kiểm thử:

- Thay đổi workflow permission trong branch thử nghiệm và xác minh alert.
- Đăng ký runner thử nghiệm ngoài pool chuẩn và kiểm tra phát hiện.
- Dùng package test có digest khác baseline để kiểm tra quarantine.
- Tạo artifact thử nghiệm thiếu provenance để kiểm tra gate.
- Dùng OIDC identity không nằm trong allowlist để xác minh bị từ chối.
- Mô phỏng log collector mất kết nối và kiểm tra telemetry-gap alert.
- Mô phỏng artifact tag bị thay trong registry thử nghiệm.
- Tạo deployment test không có approval để xác minh policy.
- Kiểm tra alert có đủ run ID, principal, runner và digest để triage.
- Diễn tập thu thập evidence, cô lập runner và khôi phục từ image sạch.

Không dùng production secret, signing key hoặc artifact thật bị nghi xâm nhập để tạo tình huống diễn tập. Ghi expected result, actual result, detection latency và điểm thiếu trong runbook.

## 27. Chỉ số đánh giá khả năng nhận diện và phản ứng

Một số chỉ số vận hành:

- Tỷ lệ repository, workflow, runner và registry được giám sát.
- Tỷ lệ event có principal ID, run ID và artifact digest.
- Mean time to detect (MTTD) theo loại sự cố.
- Mean time to contain (MTTC) và thời gian revoke credential.
- Thời gian từ package alert đến khi xác định downstream artifact.
- Tỷ lệ release có signature/provenance được xác minh.
- Tỷ lệ runner image và workflow revision khớp baseline.
- Số telemetry gap và thời gian khôi phục log.
- Tỷ lệ alert được triage có owner và kết luận.
- Tỷ lệ diễn tập đạt và số detection gap còn mở.
- Số artifact/deployment bị block đúng policy.
- Số lần false positive và tỷ lệ cảnh báo được điều chỉnh có review.

Không tối ưu bằng cách giảm số alert hoặc đóng incident nhanh. Đánh giá chất lượng dựa trên coverage, độ chính xác, khả năng liên kết bằng chứng và việc ngăn artifact không tin cậy tới production.

## 28. Những sai lầm thường gặp

- **Chỉ theo dõi build failure:** bỏ sót thay đổi quyền, runner, registry và deploy.
- **Không có baseline:** khó phân biệt migration hợp lệ với hành vi lạ.
- **Tin branch protected là đủ:** workflow hoặc token policy vẫn có thể bị sửa.
- **Coi runner ephemeral là không thể bị xâm nhập:** credential và artifact tạo ra vẫn có thể bị ảnh hưởng.
- **Chỉ kiểm tra package version:** bỏ qua digest và nguồn registry.
- **Tin chữ ký hợp lệ là artifact an toàn:** signer hoặc builder có thể bị lạm dụng.
- **Xóa runner ngay lập tức:** làm mất bằng chứng cần cho điều tra.
- **Chỉ rotate secret mà không truy vết:** bỏ sót credential liên quan và hoạt động đã xảy ra.
- **Chỉ xóa tag artifact:** bản sao vẫn còn trong cache, mirror hoặc deployment.
- **Bỏ qua log gap:** attacker có thể đã làm giảm telemetry.
- **Khôi phục bằng workflow cũ chưa xác minh:** tái đưa cấu hình bị can thiệp vào pipeline.
- **Không kiểm tra runtime digest:** artifact triển khai thực tế có thể khác artifact đã duyệt.

## 29. Tiêu chí hoàn thành một vòng nhận diện và xử lý dấu hiệu pipeline bị can thiệp

Một quy trình có thể được xem là đủ cơ sở khi:

1. Các miền source, control plane, runner, identity, dependency, artifact, registry và deployment có inventory.
2. Baseline workflow, runner image, permission, signer và package source được quản lý.
3. Thay đổi quyền, policy, workflow và runner được audit.
4. Có detection cho credential misuse, package digest mismatch và artifact provenance failure.
5. Network, process và telemetry gap được theo dõi.
6. Alert có đủ principal, run ID, commit SHA, runner ID và artifact digest.
7. Nhiều tín hiệu có thể được tương quan theo release và trust boundary.
8. Có quy trình severity/triage và escalation.
9. Runner nghi compromise có thể bị cô lập mà vẫn bảo toàn evidence cần thiết.
10. Credential và identity bị ảnh hưởng được revoke/rotate và kiểm tra audit.
11. Package/artifact nghi bị can thiệp được quarantine và truy vết downstream.
12. Evidence có digest, nguồn, người thu thập và chain of custody.
13. Pipeline được phục hồi từ runner image, workflow, dependency và trust root đã xác minh.
14. Artifact mới có signature/provenance và scan result hợp lệ.
15. Runtime deployment khớp digest đã phê duyệt.
16. Detection và runbook được kiểm thử bằng diễn tập an toàn.

Nếu telemetry thiếu hoặc không thể xác minh nguồn, ghi rõ khoảng trống và mở rộng điều tra. Không kết luận pipeline sạch chỉ vì không có alert; cần chứng minh các nguồn log và kiểm soát quan trọng đã hoạt động trong khoảng thời gian liên quan.

## 30. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ nhận diện và ứng phó sự cố chuỗi cung ứng phần mềm:

- **NIST SP 800-61 Rev. 2, Computer Security Incident Handling Guide:** chuẩn bị, phát hiện, phân tích, containment, eradication và recovery.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ source, build và release.
- **SLSA:** provenance, builder identity và bảo đảm quy trình build.
- **in-toto Attestation Framework:** bằng chứng cho các bước trong software supply chain.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro pipeline, runner, credential và artifact.
- **MITRE ATT&CK:** kỹ thuật và hành vi liên quan đến credential access, persistence và execution; dùng để xây dựng detection theo môi trường.
- **CISA Secure Software Development guidance:** thực hành giảm rủi ro chuỗi cung ứng phần mềm.
- **NIST SP 800-53 Rev. 5:** audit, access control, incident response và configuration management.

Tên event, log field và khả năng phát hiện phụ thuộc nền tảng CI/CD, cloud provider và phiên bản công cụ. Hãy xây dựng baseline theo môi trường thực tế, kiểm tra nguồn sự kiện và diễn tập các tình huống an toàn. Mục tiêu là phát hiện sớm thay đổi trái phép trong pipeline, runner hoặc package, liên kết được dấu hiệu với artifact và deployment chịu ảnh hưởng, rồi phục hồi từ trạng thái đã xác minh.
