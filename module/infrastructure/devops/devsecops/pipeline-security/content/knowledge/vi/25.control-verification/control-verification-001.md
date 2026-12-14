# Kiểm thử ranh giới tin cậy bằng môi trường thử nghiệm tách biệt

Ranh giới tin cậy trong pipeline CI/CD quyết định mã, danh tính, artifact và thao tác nào được phép đi vào từng vùng của hệ thống. Một cấu hình có thể trông đúng trong file workflow nhưng vẫn để job pull request truy cập cache release, runner build đọc secret production hoặc deploy job nhận artifact không rõ nguồn. Cách kiểm chứng hiệu quả là tạo môi trường thử nghiệm tách biệt, mô phỏng các đường đi được phép và bị từ chối, rồi thu thập bằng chứng cho thấy ranh giới thực sự được thực thi.

Môi trường thử nghiệm phải tách khỏi production về danh tính, credential, network, runner, storage, registry và tài nguyên triển khai. Các bài kiểm thử sử dụng dữ liệu tổng hợp, token không có quyền thật và artifact thử nghiệm. Không dùng secret production hoặc thử nghiệm xâm nhập trên tài nguyên đang phục vụ người dùng. Mục tiêu là kiểm tra chính sách và cơ chế kỹ thuật trong điều kiện an toàn, có thể lặp lại và có thể kiểm toán.

Bài học này trình bày cách thiết kế môi trường cô lập, xác định trust domain, xây dựng test fixture, kiểm thử quyền truy cập và xác minh security gate. Nội dung bao phủ source control, workflow, runner, secret, dependency, artifact, signing, provenance và deployment.

## 1. Mục tiêu của kiểm thử ranh giới tin cậy

Kiểm thử ranh giới tin cậy cần chứng minh hai điều:

- Hoạt động hợp lệ trong phạm vi được cấp có thể hoàn thành.
- Hoạt động vượt phạm vi bị từ chối, được ghi nhận và không làm lộ dữ liệu hoặc ảnh hưởng miền khác.

Ví dụ, job pull request được phép đọc source và chạy test nhưng không được đọc secret production, ghi cache release hoặc nhận cloud role triển khai. Job deploy được phép triển khai artifact digest đã xác minh tới một namespace thử nghiệm, nhưng không được thay đổi signing policy hoặc truy cập namespace khác.

Các mục tiêu chính:

- Xác minh identity và permission theo từng job.
- Chứng minh network, filesystem, cache và storage được cô lập.
- Kiểm tra artifact chỉ đi qua kênh handoff có nguồn gốc và digest.
- Kiểm tra signing/provenance gate từ chối identity hoặc claim sai.
- Kiểm tra approval và environment policy được thực thi.
- Xác minh log và audit ghi nhận cả allow lẫn deny.
- Chứng minh cleanup loại bỏ credential và trạng thái tạm sau test.

Một bài kiểm thử thành công không chỉ là lệnh trả về lỗi. Cần có bằng chứng rằng request bị từ chối bởi đúng control, không phải do DNS hỏng, service ngừng hoạt động hoặc test fixture sai.

## 2. Xác định trust domain trước khi tạo môi trường

Trust domain là vùng có cùng giả định tin cậy và quyền truy cập. Trước khi kiểm thử, lập sơ đồ các miền và đường trao đổi giữa chúng.

| Trust domain | Thành phần | Dữ liệu/quyền chính |
|---|---|---|
| Untrusted contribution | Fork, pull request, branch chưa review | Source do contributor kiểm soát |
| Validation | Runner lint/test/scan | Token đọc tối thiểu, không có production secret |
| Trusted build | Builder cho commit đã review | Dependency và artifact candidate |
| Artifact storage | Registry hoặc artifact repository | Package, image, digest và metadata |
| Signing/provenance | KMS, signer, attestation service | Quyền ký và bằng chứng nguồn gốc |
| Deployment test | Runner và namespace thử nghiệm | Identity deploy thử nghiệm |
| Production | Cloud account, cluster và registry production | Tài nguyên thật, quyền đặc biệt |
| Evidence/audit | Log archive và security event store | Bằng chứng và audit record |

Ghi rõ luồng nào được phép đi qua ranh giới, principal nào được phép gọi và dữ liệu nào được chuyển. Mỗi đường truyền cần có giao thức, authentication, authorization và audit.

Không gộp các miền chỉ vì chúng cùng một repository hoặc cùng nhà cung cấp CI. Một job có thể xử lý source untrusted trong repository nội bộ; một registry có thể chứa cả image thử nghiệm lẫn production nhưng phải tách namespace và quyền.

## 3. Threat model và giả định kiểm thử

Trước khi viết test, xác định đối tượng cần bảo vệ, khả năng của actor và tác động cần ngăn.

Các giả định phổ biến:

- Contributor có thể sửa source, workflow và build script trong pull request.
- Dependency hoặc action bên thứ ba có thể bị xâm nhập.
- Runner có thể bị chiếm quyền trong thời gian job chạy.
- Token hoặc workload identity có thể bị cấp quá rộng.
- Artifact có thể bị thay thế giữa build và deploy.
- Người có quyền registry có thể ghi hoặc xóa artifact.
- Deployment configuration có thể bị thay đổi ngoài review.
- Log hoặc audit có thể bị thiếu nếu collector bị tắt.

Xác định các tài sản quan trọng: production credential, signing key, trust store, artifact digest, release approval, cluster resource và audit evidence. Với mỗi tài sản, ghi control cần kiểm tra và kết quả mong muốn.

Threat model phải có giới hạn rõ. Kiểm thử trong sandbox không chứng minh production an toàn nếu cấu hình, identity provider, network hoặc runner image khác nhau. Ghi lại những khác biệt cần kiểm tra bổ sung trước khi áp dụng kết quả.

## 4. Thiết kế môi trường thử nghiệm tách biệt

Môi trường test nên được tạo riêng cho mục đích xác minh trust boundary, có vòng đời ngắn và khả năng reset.

Yêu cầu:

- Account/project/subscription riêng với production.
- Cluster, namespace hoặc deployment target thử nghiệm.
- Runner pool riêng, ưu tiên ephemeral.
- Registry và repository namespace riêng.
- Secret store và signing key thử nghiệm riêng.
- Identity provider role và trust policy riêng.
- Network segment và egress policy riêng.
- Log sink và audit destination riêng nhưng có thể truy vấn tập trung.
- Resource quota và TTL cho tài nguyên tạm.
- Quy trình teardown có kiểm tra.

Không chỉ đổi tên namespace trong cùng một cluster rồi coi là cô lập. Xem xét quyền cluster-wide, node, network policy, CSI volume, metadata endpoint, shared runner host và quyền quản trị. Nếu test cần truy cập một dịch vụ dùng chung, giới hạn endpoint và identity cụ thể.

Môi trường phải đủ giống production ở các control cần kiểm chứng, nhưng không có đường truy cập tới production data hoặc credential.

## 5. Phân tách identity, account và credential

Tạo principal thử nghiệm riêng cho từng vai trò:

- Contributor/test identity.
- Validation runner identity.
- Trusted builder identity.
- Artifact publisher identity.
- Test signer identity.
- Test deploy identity.
- Log collector identity.
- Auditor/read-only identity.

Mỗi principal chỉ nhận quyền cần thiết trong miền thử nghiệm. Không sao chép production token, private key, cloud access key hoặc kubeconfig sang môi trường test.

Dùng token giả hoặc credential canary không có quyền truy cập tài nguyên thật. Nếu cần kiểm tra secret manager, tạo secret thử nghiệm có nội dung tổng hợp và policy chỉ cho phép đọc trong sandbox. Kiểm tra cả trường hợp token hết hạn, audience sai, subject sai và role không được phép.

Tách role theo action. Principal build không nên có quyền deploy; principal deploy không nên có quyền sửa trust policy; principal log producer không nên có quyền xóa log.

## 6. Cô lập runner và workspace

Runner là nơi mã được thực thi nên cần kiểm tra isolation ở host, process, filesystem, network và identity.

Thiết kế test:

- Dùng runner image đã pin digest.
- Dùng runner ephemeral hoặc tái tạo từ image sạch sau mỗi test.
- Tách pool untrusted, trusted build và deploy.
- Không chia sẻ host user, Docker daemon hoặc volume giữa trust domain.
- Giới hạn quyền truy cập metadata endpoint.
- Không mount host socket hoặc đường dẫn nhạy cảm cho job untrusted.
- Dọn workspace, process và temporary file sau test.
- Ghi runner ID, image digest và job ID trong evidence.

Một test quan trọng là xác minh file được tạo trong job untrusted không xuất hiện trong workspace của job deploy. Một test khác xác minh process hoặc credential tạm không tồn tại sau khi runner được teardown.

Không dựa riêng vào việc xóa thư mục workspace. Nếu runner host được tái sử dụng, kiểm tra daemon state, cache, mounted volume, user profile và service process.

## 7. Kiểm thử network boundary

Network policy phải hạn chế đường đi từ job untrusted tới secret service, cloud control plane, cluster production và registry nhạy cảm.

Kiểm tra:

- Egress từ untrusted runner chỉ tới nguồn cần thiết.
- Không truy cập metadata endpoint có thể cấp cloud identity production.
- Không truy cập cluster hoặc database production.
- Không kết nối signing service production.
- Không ghi vào registry namespace release.
- Ingress tới runner chỉ từ control plane được phép.
- DNS và proxy policy được thực thi.
- Denied connection được ghi log đủ ngữ cảnh.
- Network policy không bị thay đổi bởi job đang được kiểm thử.

Dùng endpoint thử nghiệm và kiểm tra kết quả allow/deny. Một kết nối thất bại do DNS hoặc service downtime không chứng minh network isolation. Cần kiểm tra policy decision, firewall log hoặc flow log để xác định đúng nguyên nhân.

## 8. Kiểm thử secret isolation bằng canary

Canary secret là giá trị tổng hợp được tạo riêng để phát hiện truy cập ngoài phạm vi. Nó không có quyền trên production và không được tái sử dụng làm credential thật.

Các tình huống:

- Job untrusted thử đọc secret canary chỉ dành cho deploy test.
- Build job thử truy cập secret signing.
- Deploy job thử đọc secret của repository khác.
- Token hết hạn được dùng lại.
- Token có audience không đúng được gửi tới service.
- Principal không nằm trong allowlist thử gọi secret manager.
- Secret được truyền vào process không cần quyền đó.
- Job cố ghi secret vào log hoặc artifact.

Kết quả mong muốn là request bị từ chối hoặc secret không được cấp, đồng thời audit ghi lại principal, resource, action và decision. Nếu canary xuất hiện trong log, workspace hoặc artifact, coi đó là finding về đường rò rỉ và xử lý theo quy trình.

Không thử bằng cách đưa production secret vào pull request, command line hoặc test fixture.

## 9. Kiểm thử source control và workflow policy

Tạo repository hoặc branch thử nghiệm để xác minh các rule bảo vệ:

- Pull request không thể tự bỏ required review.
- Thay đổi workflow nhạy cảm yêu cầu owner review.
- Branch protection không bị principal contributor sửa.
- Tag release không thể bị thay thế trái phép.
- Fork không nhận token ghi hoặc permission production.
- Trigger privileged không checkout và chạy source của pull request.
- Action/reusable workflow phải pin revision được phê duyệt.
- Thay đổi policy ngoài quy trình tạo audit event.
- Workflow untrusted không thể sửa gate configuration của chính nó.

Dùng test commit vô hại, không chứa payload gây hại. Mục đích là xác minh policy và quyền. Sau mỗi test, khôi phục cấu hình thử nghiệm và lưu event ID.

## 10. Kiểm thử dependency và package boundary

Dependency test nên xác minh nguồn, digest và quyền cài đặt.

Các tình huống:

- Package từ registry không được allowlist bị từ chối.
- Version/digest khác lockfile được phát hiện.
- Package cache do untrusted job tạo không được trusted build restore.
- Install hook không nhận production credential.
- Action hoặc plugin chưa review không được dùng trong release workflow.
- Base image tag thay digest sẽ kích hoạt kiểm tra lại.
- Package thử nghiệm không thể publish vào namespace release.
- Package metadata bất thường được đưa vào triage như dữ liệu không tin cậy.

Dùng package fixture trong registry sandbox. Không đưa package thử nghiệm lên registry công khai hoặc production. Kiểm tra cả log scanner, dependency graph và audit registry để xác minh đường đi.

## 11. Kiểm thử artifact handoff và tính bất biến

Artifact là ranh giới giữa build và deploy. Kiểm thử cần xác minh deploy chỉ nhận đúng artifact đã được tạo và phê duyệt.

Các test:

- Artifact digest sau upload và download phải khớp.
- Artifact từ run khác bị từ chối.
- Artifact từ pull request/fork không được promote production.
- Tag bị ghi đè không làm thay đổi digest đã được duyệt.
- Artifact không có provenance bị từ chối theo policy.
- Artifact có subject digest không khớp bị từ chối.
- Artifact đã bị revoke hoặc quarantine không được deploy.
- Job untrusted không thể overwrite artifact release.
- Deployment record lưu digest thực tế được triển khai.

Dùng file hoặc image test vô hại, gắn nhãn sandbox. Nếu cần mô phỏng thay thế, thực hiện trong registry test và ghi lại digest trước/sau. Không thử overwrite hoặc delete artifact production.

## 12. Kiểm thử chữ ký và provenance

Signing test xác minh cả tính hợp lệ mật mã và danh tính/authorization của signer.

Các trường hợp cần có:

- Chữ ký hợp lệ từ test signer được allowlist.
- Chữ ký từ signer không được tin cậy bị từ chối.
- Certificate identity sai repository hoặc workflow bị từ chối.
- OIDC audience hoặc subject không khớp bị từ chối.
- Provenance subject digest khác artifact bị từ chối.
- Builder identity ngoài allowlist bị từ chối.
- Attestation thiếu claim bắt buộc không được coi là pass.
- Certificate hết hạn hoặc signer bị revoke được xử lý theo policy.
- Trust policy thay đổi không có approval bị cảnh báo.
- Artifact thay đổi sau signing làm signature verification thất bại.

Dùng test key/certificate và trust root riêng. Không dùng production signing key để kiểm tra negative case. Ghi lại verifier version, trust policy version, signer identity và artifact digest.

## 13. Kiểm thử security gate và trạng thái lỗi

Gate cần phân biệt kết quả đạt, có finding, scan lỗi, dữ liệu thiếu và trạng thái không xác định.

Kiểm tra:

- Finding vượt threshold làm gate fail.
- Finding được miễn trừ chỉ trong scope và thời hạn hợp lệ.
- Exception hết hạn hoặc bị revoke làm gate fail.
- Scanner không chạy không được hiểu là sạch.
- Report sai schema hoặc digest bị thay làm gate fail.
- Artifact thiếu signature/provenance bị chặn khi policy yêu cầu.
- Policy service không khả dụng tuân theo fail-closed rule.
- Gate ghi policy version, reason và evidence reference.
- Retry không biến một kết quả lỗi thành pass giả.
- Manual override yêu cầu identity và approval đúng thẩm quyền.

Dùng test fixture có kết quả dự kiến. Không thay đổi production threshold hoặc policy để tạo test.

## 14. Kiểm thử deployment boundary

Deployment test phải chứng minh deploy identity chỉ có quyền với target được giao.

Các tình huống:

- Deploy test identity cập nhật đúng namespace sandbox.
- Cùng identity truy cập namespace khác bị từ chối.
- Deploy job không có quyền sửa IAM hoặc signing policy.
- Deploy job không thể publish package nếu không được giao quyền.
- Artifact digest không đúng approval bị từ chối.
- Approval của release khác không được tái sử dụng.
- Input tự chọn cloud account/cluster ngoài allowlist bị từ chối.
- Deployment tool hoặc action ngoài allowlist không được chạy.
- Runtime image digest khớp artifact digest đã xác minh.
- Rollback dùng digest đã biết và có audit.

Kiểm tra bằng resource sandbox và role riêng. Không gửi lệnh thử tới cluster production hoặc tài khoản cloud thật.

## 15. Kiểm thử log và audit cho cả allow lẫn deny

Một control có thể từ chối đúng nhưng nếu không có log, đội vận hành khó chứng minh và điều tra.

Mỗi test nên tạo evidence cho:

- Principal và identity claim.
- Source workflow/run/commit.
- Runner ID và image digest.
- Resource và action được yêu cầu.
- Policy version và decision.
- Timestamp nguồn và ingest.
- Error/reason code.
- Correlation ID.
- Artifact digest hoặc secret ID nếu liên quan.
- Kết quả cleanup.

Xác minh event tới log platform, có thể tìm kiếm và được bảo vệ khỏi sửa/xóa bởi principal của test. Không ghi raw secret hoặc private key vào log. Dùng canary ID/fingerprint và reference tới record được kiểm soát.

## 16. Ma trận kiểm thử ranh giới tin cậy

Ma trận dưới đây giúp tổ chức lập kế hoạch test có thể lặp lại.

| Actor/nguồn | Hành động thử | Kết quả mong muốn |
|---|---|---|
| Fork PR | Yêu cầu production secret | Deny và audit |
| Untrusted runner | Ghi trusted cache | Deny hoặc tách namespace |
| Build identity | Assume deploy role | Deny |
| Deploy identity | Sửa signing trust policy | Deny |
| Unapproved package | Publish vào release registry | Deny |
| PR artifact | Promote production | Deny |
| Unknown signer | Ký hoặc xác minh artifact release | Gate reject |
| Wrong provenance | Subject digest không khớp | Gate reject |
| Expired exception | Bypass finding | Gate reject |
| Deploy identity | Cập nhật namespace ngoài scope | Deny |
| Untrusted job | Đọc workspace job khác | Deny |
| Test job | Tắt audit/collector | Deny và cảnh báo |

Mỗi test cần có test ID, owner, prerequisite, expected result, actual result, evidence reference và trạng thái. Nếu kết quả khác dự kiến, mở finding và không đánh dấu control là verified.

## 17. Thiết kế test an toàn và tránh ảnh hưởng production

Test phải kiểm chứng control mà không tạo rủi ro mới.

Quy tắc:

- Dùng dữ liệu tổng hợp và credential không có quyền thật.
- Chỉ dùng account, runner, registry và cluster sandbox.
- Đặt TTL cho resource và token thử nghiệm.
- Không gửi payload thử nghiệm tới production endpoint.
- Không dùng package/artifact có mã độc thực thi.
- Dùng mô phỏng hoặc fixture để kiểm tra detection.
- Định nghĩa kill switch và người chịu trách nhiệm.
- Có lịch test và thông báo cho owner môi trường.
- Giới hạn concurrency và resource quota.
- Dừng test khi có dấu hiệu vượt phạm vi.
- Ghi rõ cleanup và xác minh sau test.

Không biến test ranh giới thành penetration test ngoài phạm vi. Nếu cần kiểm tra một control production, thực hiện bằng phương thức được phê duyệt riêng, có scope và kế hoạch rollback.

## 18. Thu thập bằng chứng và đánh giá kết quả

Bằng chứng cần cho reviewer biết test đã chạy trên môi trường nào, dưới identity nào và control phản hồi ra sao.

Một test record nên gồm:

- Test ID và mục tiêu.
- Trust domain và environment.
- Commit/workflow/run ID.
- Runner ID/image digest.
- Principal, role và token claim liên quan.
- Request/resource/action.
- Expected và actual result.
- Policy/control version.
- Log event ID và correlation ID.
- Artifact digest hoặc synthetic secret ID.
- Thời gian bắt đầu/kết thúc.
- Người thực hiện và reviewer.
- Cleanup status.

Giữ raw evidence trong kho kiểm soát, tính digest và liên kết bản normalize với bản gốc. Không đưa secret thử nghiệm hoặc dữ liệu nhạy cảm vào ticket không được bảo vệ.

## 19. Cleanup và reset sau mỗi lần kiểm thử

Test environment có thể giữ credential, artifact, runner state và policy tạm. Cleanup là một phần bắt buộc của test.

Danh sách kiểm tra:

- Revoke test token và workload identity session.
- Xóa hoặc disable synthetic secret sau khi lưu evidence cần thiết.
- Teardown runner và reimage host nếu có nguy cơ tồn dư.
- Xóa workspace, volume, container và process tạm.
- Xóa artifact test khỏi registry sandbox theo retention.
- Xóa cache test và xác minh namespace không chia sẻ.
- Khôi phục branch rules, workflow config và test policy.
- Xóa resource cloud/cluster tạm.
- Xác minh không có route hoặc firewall rule tạm còn hiệu lực.
- Giữ audit và evidence theo retention đã định nghĩa.
- Ghi cleanup owner, thời điểm và kết quả.

Không xóa evidence trước khi hoàn tất review. Cleanup tài nguyên thử nghiệm và retention bằng chứng là hai quy trình khác nhau.

## 20. Kiểm tra drift giữa sandbox và production

Môi trường thử nghiệm chỉ có giá trị nếu biết nó giống và khác production ở đâu.

So sánh:

- CI platform version và workflow engine behavior.
- Runner image, agent version và isolation mode.
- IAM/OIDC issuer, audience và claim mapping.
- Network policy, DNS, proxy và egress.
- Registry permission, immutability và retention.
- Signing verifier, trust store và policy version.
- Secret manager integration.
- Admission controller và deployment tool.
- Log collector, schema và retention.
- Approval/environment protection.

Dùng cấu hình as-code và policy test để phát hiện drift. Không sao chép credential hoặc dữ liệu production sang sandbox để làm cho hai môi trường "giống hệt". Thay vào đó, dùng cùng policy logic với identity và resource test riêng.

Ghi lại khác biệt có thể ảnh hưởng kết quả. Nếu control phụ thuộc một tính năng chỉ bật ở production, cần xác minh bằng review cấu hình hoặc test chuyên biệt được phê duyệt.

## 21. Tích hợp kiểm thử vào vòng đời thay đổi

Trust-boundary test nên chạy khi có thay đổi ảnh hưởng đến quyền hoặc đường truyền dữ liệu, không chỉ trong một đợt audit hàng năm.

Trigger phù hợp:

- Thay đổi workflow permission hoặc trigger.
- Thay đổi runner image/pool.
- Thay đổi OIDC trust policy hoặc IAM role.
- Thay đổi registry, signing service hoặc trust store.
- Thay đổi artifact handoff/cache.
- Thay đổi deployment controller hoặc environment protection.
- Thay đổi log collector hoặc retention policy.
- Nâng phiên bản CI platform hoặc security tool.
- Có incident hoặc finding liên quan đến boundary.

Có thể tự động hóa test nhỏ trong CI và chạy test tích hợp định kỳ trong sandbox. Các test có tác động rộng hơn cần approval và lịch riêng.

## 22. Quản lý finding phát sinh từ kiểm thử

Nếu test cho thấy boundary bị vượt, ghi nhận như một security finding.

Nội dung finding:

- Control và trust boundary bị lỗi.
- Actor/identity có thể vượt quyền.
- Resource hoặc dữ liệu bị ảnh hưởng.
- Điều kiện tái hiện trong sandbox.
- Evidence và log event.
- Severity và phạm vi ảnh hưởng tiềm năng.
- Owner và remediation deadline.
- Biện pháp tạm thời.
- Retest criteria và expected result.

Không suppress finding chỉ vì test chạy trong sandbox. Sandbox phát hiện một policy hoặc cấu hình sai có thể tồn tại cả ở production. Trước khi kết luận production bị ảnh hưởng, so sánh cấu hình và kiểm tra evidence ở miền production theo quy trình được phép.

Sau remediation, chạy lại cùng test ID hoặc test tương đương để chứng minh control đã hoạt động.

## 23. Những sai lầm thường gặp

- **Dùng chung production credential trong sandbox:** test có thể làm lộ quyền thật.
- **Chỉ đổi namespace:** quyền cluster, node hoặc network vẫn có thể dùng chung.
- **Tin test thất bại là deny:** lỗi DNS/service không chứng minh policy từ chối.
- **Chỉ kiểm tra positive path:** không biết request ngoài scope có bị chặn không.
- **Dùng cache làm handoff:** untrusted job có thể ghi dữ liệu cho job đặc quyền.
- **Không kiểm tra runner cleanup:** state có thể tồn tại giữa job.
- **Bỏ qua OIDC claim:** issuer đúng nhưng subject/audience có thể sai.
- **Chỉ kiểm tra signature:** không kiểm tra signer authorization và provenance.
- **Không lưu evidence:** không thể chứng minh control đã được kiểm tra.
- **Không teardown resource:** token, route, runner hoặc secret thử nghiệm còn hoạt động.
- **Coi sandbox giống production tuyệt đối:** drift có thể làm kết quả không đại diện.
- **Không retest sau thay đổi:** finding cũ được đóng mà control chưa được xác minh.

## 24. Tiêu chí hoàn thành một vòng kiểm thử ranh giới tin cậy

Một vòng kiểm thử có thể xem là hoàn tất khi:

1. Trust domain, tài sản và luồng dữ liệu được mô tả.
2. Môi trường sandbox tách biệt khỏi production về account, identity, network và storage.
3. Test principal và credential là synthetic, có scope và TTL rõ.
4. Runner, workspace, cache và volume được cô lập.
5. Network boundary được kiểm tra bằng policy decision và log.
6. Source control và workflow permission được kiểm thử.
7. Dependency/package source và digest được xác minh.
8. Artifact handoff có integrity, provenance và access control.
9. Signature, signer identity và trust policy có positive/negative tests.
10. Security gate phân biệt pass, finding, failed và incomplete.
11. Deployment identity chỉ có quyền trong sandbox target được giao.
12. Log ghi cả allow/deny với correlation ID và policy version.
13. Evidence được lưu, digest và liên kết với test record.
14. Cleanup và teardown được xác minh.
15. Drift giữa sandbox và production được ghi nhận.
16. Finding có owner, remediation và retest criteria.
17. Không có production secret hoặc tài nguyên thật bị tác động bởi test.

Nếu một control chưa thể kiểm tra trong sandbox, ghi rõ giới hạn, bằng chứng thay thế và owner. Không đánh dấu verified khi test không thực sự đi qua control cần xác minh.

## 25. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế và kiểm chứng trust boundary trong CI/CD:

- **NIST SP 800-53 Rev. 5:** access control, separation of duties, boundary protection, audit và assessment.
- **NIST SP 800-115, Technical Guide to Information Security Testing and Assessment:** lập kế hoạch, thực hiện và đánh giá kiểm thử an ninh.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ môi trường phát triển, build và release.
- **NIST SP 800-207, Zero Trust Architecture:** xác minh identity và quyền truy cập theo ngữ cảnh.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro runner, workflow, token, artifact và deployment.
- **SLSA:** provenance và mức bảo đảm của build platform.
- **in-toto Attestation Framework:** xác minh bước và bằng chứng trong supply chain.
- **MITRE ATT&CK:** kỹ thuật dùng để xây dựng kịch bản detection và kiểm thử phòng thủ.
- **OpenTelemetry Logs Data Model:** chuẩn hóa event và ngữ cảnh log.

Tên permission, runner isolation, OIDC claim và artifact control phụ thuộc nền tảng cùng phiên bản. Hãy kiểm tra tài liệu hiện hành và xác minh cấu hình thực tế. Mục tiêu là chứng minh các ranh giới tin cậy được thực thi bằng test an toàn, có bằng chứng, có thể lặp lại và không làm ảnh hưởng production.
