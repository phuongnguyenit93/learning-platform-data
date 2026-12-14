# Tạo một gói được kiểm tra rồi chuyển cùng gói qua các môi trường

Pipeline CI/CD thường đưa một thay đổi qua nhiều giai đoạn: build, kiểm thử, quét bảo mật, staging, pre-production và production. Để có thể tin cậy kết quả kiểm tra, tổ chức cần biết chính xác gói nào đã được tạo, được tạo bởi builder nào, từ source và dependency nào, theo workflow nào và với những tham số nào. Nếu chỉ có tên package hoặc tag, rất khó chứng minh gói đang được triển khai chính là gói đã được kiểm tra.

Một bản dựng có kiểm chứng gồm hai phần liên kết: artifact và bằng chứng mô tả cách artifact được tạo. Artifact được định danh bằng digest; provenance hoặc attestation mô tả source, builder, materials, workflow và invocation; chữ ký xác nhận bằng chứng đến từ identity được tin cậy. Consumer xác minh các bằng chứng này theo policy trước khi chấp nhận artifact. Sau khi được xác minh, chính artifact đó được chuyển qua các môi trường bằng digest, không tạo lại một package khác ở mỗi giai đoạn.

Cần phân biệt ba thuộc tính. **Build có thể kiểm chứng** nghĩa là có đủ bằng chứng để xác minh ai đã build, từ đầu vào nào và theo quy trình nào. **Build có thể tái lập** nghĩa là chạy lại cùng đầu vào trong điều kiện được xác định có thể tạo ra output tương đương hoặc giống hệt theo tiêu chí đã định. **Promotion giữ nguyên artifact** nghĩa là cùng nội dung đã được kiểm tra được chuyển qua các môi trường, được xác nhận bằng digest. Một hệ thống có thể promotion cùng artifact mà không tái lập build; ngược lại, build có thể tái lập nhưng vẫn cần kiểm tra artifact thực tế đã được triển khai có đúng là artifact đã được kiểm tra hay không.

Bài học này hướng dẫn tạo một gói được kiểm tra rồi chuyển cùng gói qua các môi trường. Nội dung tập trung vào builder identity, nguồn và materials, build isolation, digest, provenance, chữ ký, xác minh độc lập, chain of custody, cấu hình theo môi trường, promotion gate, deployment record và xử lý sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của artifact digest, provenance, signature và attestation trong bản dựng có kiểm chứng.
- Phân biệt build có thể kiểm chứng, build có thể tái lập và promotion giữ nguyên artifact.
- Xác định builder identity, source revision, workflow definition, materials và invocation parameters.
- Thiết kế môi trường build cô lập với đầu vào được pin và quyền tối thiểu.
- Tạo và bảo vệ provenance/attestation gắn với digest của artifact.
- Xác minh chữ ký, signer identity, builder policy và nội dung provenance trước khi tiêu thụ.
- Chuyển cùng artifact qua staging và production, xác minh digest ở mỗi chặng.
- Tách deployment configuration và secret khỏi package được build.
- Lưu bằng chứng, approval và deployment record để kiểm toán và rollback.
- Kiểm thử các trường hợp provenance sai, digest thay đổi, builder không được tin cậy và artifact bị thay thế.

## 1. Mô hình bản dựng có kiểm chứng

### Artifact phải đi kèm bằng chứng tạo ra nó

Artifact có thể là container image, binary, package, archive, firmware hoặc một tập file phát hành. Artifact digest xác định nội dung cụ thể. Provenance cung cấp thông tin về nguồn và quy trình tạo artifact. Signature hoặc attestation bảo vệ tính xác thực và tính toàn vẹn của bằng chứng.

Một bộ bằng chứng thường gồm:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Artifact subject digest | Chính xác nội dung nào được tạo? |
| Source identity | Artifact đến từ repository và revision nào? |
| Builder identity | Hệ thống hoặc workload nào đã thực hiện build? |
| Build definition | Workflow, pipeline hoặc build recipe nào được dùng? |
| Materials | Dependency, base image, toolchain và đầu vào nào tham gia? |
| Invocation | Build được gọi với tham số và trigger nào? |
| Provenance | Quan hệ giữa source, builder, materials và output là gì? |
| Signature/attestation | Bằng chứng có được tạo bởi identity được tin cậy và chưa bị sửa không? |
| Verification result | Policy nào đã được áp dụng và kết quả là gì? |
| Promotion/deployment record | Digest đó đã đi qua môi trường nào và được triển khai ở đâu? |

Không phải định dạng provenance nào cũng có đủ mọi trường. Tổ chức cần xác định tập trường bắt buộc theo threat model và policy. Thiếu trường quan trọng phải dẫn đến từ chối hoặc yêu cầu đánh giá ngoại lệ, không tự suy đoán giá trị.

### Phân biệt builder với người khởi chạy workflow

Người tạo pull request hoặc nhấn nút chạy pipeline không nhất thiết là builder identity. Builder identity là danh tính của hệ thống thực thi build và phát hành bằng chứng. Cần ghi riêng:

- Actor hoặc người khởi tạo workflow.
- Repository và source revision.
- Workflow definition và revision của nó.
- Runner hoặc managed build service.
- Service account/workload identity của builder.
- Principal ký provenance hoặc artifact.
- Principal phê duyệt và promotion.

Sự tách biệt này giúp xác định ai yêu cầu build, hệ thống nào thực thi và ai có quyền xác nhận kết quả.

### Provenance là bằng chứng, không phải bảo đảm tuyệt đối

Provenance có chữ ký hợp lệ chỉ chứng minh bằng chứng đến từ signer được xác thực và không bị sửa sau khi ký. Nó không tự chứng minh builder an toàn, source không độc hại hoặc dependency không có lỗ hổng. Consumer vẫn phải kiểm tra signer, builder identity, source, materials, workflow và policy.

Nếu một builder bị xâm nhập nhưng vẫn dùng đúng signing identity, nó có thể tạo provenance có chữ ký cho artifact độc hại. Vì vậy, bảo vệ builder và xác minh nội dung provenance là hai lớp bắt buộc.

## 2. Xác định trust boundary của quá trình build

### Source và workflow phải có nguồn gốc rõ ràng

Build cần xác định chính xác:

- Repository và immutable commit/revision.
- Submodule, generated source và source bundle.
- Workflow file hoặc build definition đã thực thi.
- Revision của workflow nếu workflow được lấy từ repository khác.
- Trigger: push, pull request, release tag, schedule hay manual dispatch.
- Branch/ref và protection status.
- Actor đã khởi tạo workflow.
- Policy xác định workflow nào được phép tạo release artifact.

Không dùng branch name hoặc tag mutable làm định danh source duy nhất. Lưu commit ID và thông tin ref tại thời điểm build. Với reusable workflow hoặc external action, ghi revision đã pin thay vì chỉ ghi tên action hoặc version alias.

### Materials phải được pin và ghi nhận

Materials là những đầu vào có ảnh hưởng đến output:

- Base image và image digest.
- Compiler, SDK, runtime và build tool.
- Package dependency và lockfile.
- Build plugin, action, reusable workflow và script.
- Generated source, schema hoặc code generator.
- Toolchain container và build environment.
- External input được tải trong lúc build.

Ưu tiên pin theo version bất biến và digest/checksum. Nếu một material không thể pin, ghi nguồn, phiên bản quan sát được và lý do. Không chỉ ghi tên package; hai package cùng tên nhưng đến từ registry khác hoặc có digest khác không phải cùng một material.

### Build arguments và environment

Ghi nhận tham số ảnh hưởng đến nội dung output, ví dụ target platform, build mode, compiler flags, feature selection và version metadata. Không ghi secret value vào provenance hoặc log; thay vào đó, ghi tên secret reference hoặc xác nhận một secret class đã được dùng nếu policy yêu cầu.

Nếu tham số chứa dữ liệu nhạy cảm, thiết kế schema provenance để không tiết lộ giá trị. Bằng chứng cần đủ để xác minh build policy mà không biến thành nơi lưu credential.

## 3. Thiết kế builder đáng tin cậy

### Tách build release khỏi build mã chưa tin cậy

Pull request từ fork hoặc branch chưa review có thể chạy script tùy ý. Job đó không nên có quyền tạo release artifact được production tin cậy, sử dụng signing identity phát hành hoặc ghi vào release registry.

Tách trust tier:

- PR/test builder: chạy mã chưa tin cậy, không có production secret hoặc release signing identity.
- Trusted build builder: chạy revision đã được chấp nhận, có quyền tạo candidate artifact.
- Release/promotion service: xác minh bằng chứng và chuyển artifact sau gate.
- Signing service: ký theo policy sau khi xác thực builder và digest.
- Deploy service: chỉ đọc artifact được phê duyệt và triển khai theo digest.

Không dựa vào điều kiện trong workflow do pull request có thể sửa để bảo vệ signing key hoặc release credential. Quyền phải được thực thi bởi control plane, identity provider, secret manager hoặc signing service độc lập.

### Build runner cần cô lập và có thể tái tạo

Builder là một phần của chuỗi cung ứng phần mềm. Cần:

- Dùng runner image hoặc managed build environment được quản lý.
- Tạo runner tạm thời hoặc reset trạng thái giữa job khác trust tier.
- Tách workspace, cache, process, network và identity.
- Hạn chế egress đến dependency proxy và dịch vụ cần thiết.
- Không mount Docker socket hoặc host filesystem rộng vào job không tin cậy.
- Không để job sửa runner agent, toolchain hoặc build policy.
- Thu hồi token và workload identity sau job.
- Ghi log ra hệ thống ngoài runner.
- Tái tạo runner từ image đã xác minh khi có drift hoặc sự cố.

Nếu builder có thể bị job sửa binary, script hoặc cấu hình trước khi tạo provenance, bằng chứng đầu ra có thể mô tả một quy trình khác với quy trình được policy phê duyệt.

### Least privilege cho builder

Builder chỉ cần quyền đọc source/materials, ghi candidate artifact và gửi metadata build. Nó không cần quyền xóa release, sửa registry policy, cấp principal, phê duyệt production hoặc thay đổi trust root.

Credential nên ngắn hạn, có audience và scope cụ thể. Signing key riêng không nên xuất hiện trong environment của build process; dùng signing service hoặc keyless signing với workload identity và policy xác minh.

## 4. Tạo artifact và ghi nhận digest

### Tính digest sau khi artifact hoàn tất

Digest phải được tính trên đúng nội dung sẽ được phát hành. Với container image, xác định rõ digest của manifest hoặc image index; với package/archive, tính checksum trên file cuối cùng sau khi đóng gói. Không tính digest trên thư mục trung gian rồi dùng nó để đại diện cho artifact khác.

Quy trình cơ bản:

1. Hoàn thành build và đóng gói.
2. Xác định artifact path/type và platform.
3. Tính digest bằng thuật toán được policy chấp nhận.
4. Upload vào candidate repository.
5. Đọc lại artifact theo digest từ registry.
6. Xác minh digest sau upload.
7. Tạo provenance với subject trỏ đến digest cuối cùng.
8. Lưu artifact, provenance và verification metadata theo cách có thể truy xuất.

Nếu registry tạo manifest mới hoặc chuẩn hóa nội dung khi upload, xác minh đối tượng mà consumer sẽ tải. Không lấy digest local rồi giả định registry đã lưu cùng nội dung.

### Artifact identity không phụ thuộc tên file

Tên file, package coordinate hoặc tag giúp tìm artifact nhưng có thể bị tái sử dụng. Hãy gắn metadata cho consumer:

- Artifact type và package coordinate.
- Version/tag hỗ trợ tìm kiếm.
- Digest bất biến.
- Source revision và build run ID.
- Builder identity.
- Provenance/attestation reference.
- SBOM reference.
- Signature reference.
- Trust tier và trạng thái verification.

Tên và version cần nhất quán với policy, nhưng digest là căn cứ xác nhận nội dung.

### Multi-platform artifact

Một OCI image index có thể tham chiếu nhiều manifest theo kiến trúc. Provenance cần chỉ rõ subject được chứng thực là index, manifest con hay cả hai. Khi runtime chọn platform manifest, consumer phải xác minh quan hệ giữa manifest con và index đã được phê duyệt.

Không gộp nhiều platform build thành một identity mơ hồ. Ghi digest index và danh sách manifest/platform liên quan để scanner và deployer có thể xác minh đúng nội dung được thực thi.

## 5. Tạo provenance và attestation

### Nội dung provenance cần đủ để xác minh policy

Một provenance statement nên mô tả:

- Subject: artifact name/type và digest.
- Builder: identity ổn định của build service/workload.
- Build definition: workflow hoặc build recipe và revision.
- Source: repository, commit và ref.
- Materials: dependency, base image, toolchain và digest.
- Invocation: trigger, tham số và context liên quan.
- Metadata: run ID, thời điểm và môi trường build.
- Predicate: thông tin theo schema provenance được tổ chức chấp nhận.

Có thể sử dụng chuẩn hoặc hệ sinh thái như in-toto/SLSA provenance nếu phù hợp. Chọn schema rõ ràng, version hóa và định nghĩa trường bắt buộc. Không tự tạo một JSON tùy ý rồi coi đó là provenance có thể tương tác giữa các hệ thống nếu chưa có schema và verifier tương ứng.

### Phân biệt build provenance với attestation khác

Các attestation có mục đích khác nhau:

- Build provenance mô tả cách artifact được tạo.
- SBOM mô tả thành phần phần mềm trong artifact.
- Vulnerability attestation ghi kết quả đánh giá lỗ hổng.
- Test attestation ghi kết quả test hoặc quality gate.
- Promotion attestation ghi sự kiện chuyển artifact giữa repository/môi trường.
- Deployment attestation ghi artifact và cấu hình thực tế đã được triển khai.

Không thay thế provenance bằng scan report hoặc deployment record. Chúng là các bằng chứng khác nhau và cần liên kết bằng subject digest.

### Subject digest phải khớp

Mọi attestation phải chỉ rõ artifact mà nó mô tả. Consumer xác minh subject digest bằng digest artifact thực tế. Nếu provenance ghi digest A nhưng package được tải là digest B, từ chối. Không chấp nhận chỉ vì package name hoặc version trùng.

Nếu một artifact có nhiều file, manifest có thể liệt kê path và digest từng file cùng digest của archive tổng. Quy tắc tính digest phải nhất quán để producer và consumer xác minh cùng một nội dung.

## 6. Ký và bảo vệ bằng chứng

### Chữ ký xác nhận nguồn phát hành bằng chứng

Signature bảo vệ tính toàn vẹn và xác thực của artifact hoặc attestation. Verifier cần biết:

- Key/certificate hoặc identity signer.
- Trust root và chuỗi chứng thư.
- Issuer/audience và subject của workload identity nếu keyless.
- Thời điểm ký và chính sách thời gian.
- Thuật toán và key status.
- Digest hoặc payload được ký.
- Trạng thái thu hồi hoặc trust policy hiện hành.

Không chấp nhận bất kỳ chữ ký hợp lệ về mặt mật mã nào. Signer phải thuộc allowlist và có quyền ký đúng loại artifact/attestation.

### Tách build identity khỏi signing authority

Build process tạo output và provenance; signing service kiểm tra identity và policy trước khi ký. Thiết kế này hạn chế job tùy ý lấy private key. Signing service nên kiểm tra:

- Builder identity được phép.
- Workflow/ref/repository đáp ứng policy.
- Digest có được ghi nhận từ build đáng tin cậy.
- Provenance schema và subject hợp lệ.
- Build không đến từ trigger hoặc trust tier bị cấm.
- Request có run ID và correlation ID hợp lệ.

Nếu dùng keyless signing, issuer và claims vẫn cần được kiểm tra. Một token hợp lệ từ repository bất kỳ không đủ quyền ký release artifact.

### Bảo vệ và lưu bằng chứng

Lưu artifact, provenance, signature, SBOM và attestation trong registry hoặc evidence store có quyền ghi giới hạn. Bảo vệ khỏi sửa/xóa, duy trì retention và backup phù hợp. Nếu registry lưu referrer hoặc signature trong repository riêng, bảo đảm replication/promotion không làm mất chúng.

Không để bằng chứng chỉ nằm trong log tạm của runner. Sau khi job kết thúc, consumer và auditor phải truy xuất được bằng chứng bằng digest hoặc reference bền vững.

## 7. Xác minh độc lập trước khi tiêu thụ artifact

### Producer và consumer phải tách vai trò

Producer tạo artifact và bằng chứng; consumer xác minh trước khi sử dụng. Consumer có thể là scanner, release gate, deployment controller hoặc downstream pipeline. Việc xác minh không nên chỉ dựa vào một boolean do producer tự khai báo.

Verifier độc lập cần:

1. Tải artifact theo digest.
2. Tải provenance/attestation theo reference hoặc subject digest.
3. Xác minh signature và signer identity.
4. Kiểm tra schema và subject digest.
5. Kiểm tra builder identity và workflow allowlist.
6. Xác minh source repository/revision và trigger.
7. Kiểm tra materials và build parameters theo policy.
8. Đánh giá SBOM, scan và test evidence.
9. Đưa ra pass/fail cùng policy version và lý do.
10. Lưu verification record để downstream sử dụng.

Verifier nên chạy dưới identity có quyền đọc evidence, không có quyền thay artifact. Kết quả verification cần được gắn với digest và policy version.

### Ví dụ policy xác minh

```text
ACCEPT artifact only when:
  subject.digest == downloaded_artifact.digest
  signature.signer in approved_builder_identities
  provenance.builder.id in approved_builders
  provenance.source.repository in approved_repositories
  provenance.source.revision is immutable
  provenance.workflow.definition is approved
  provenance.materials are pinned or policy-approved
  provenance.trigger is allowed for release
  sbom.subject.digest == downloaded_artifact.digest
  required_scan.attestation.subject.digest == downloaded_artifact.digest
  artifact.status is not revoked or quarantined
```

Đây là logic minh họa, không phải cú pháp của một verifier cụ thể. Khi triển khai, map từng điều kiện sang schema và claim thực tế; nếu một điều kiện không thể kiểm tra, nêu rõ giới hạn và quyết định policy thay vì bỏ qua âm thầm.

### Verification result cần có thể kiểm toán

Lưu lại:

- Artifact digest và repository.
- Attestation/provenance digest hoặc reference.
- Signer identity và verification status.
- Builder/source claims đã kiểm tra.
- Policy version và kết quả từng rule.
- Thời gian, verifier identity và request ID.
- Lý do từ chối hoặc exception được phê duyệt.

Không chỉ lưu kết quả pass/fail không có ngữ cảnh. Khi policy thay đổi, tổ chức cần biết artifact đã được đánh giá theo phiên bản nào.

## 8. Quét và kiểm tra đúng artifact

### Mọi kiểm tra phải gắn với digest

Vulnerability scan, malware scan, license check, test và SBOM đều cần tham chiếu đúng artifact digest. Nếu scan chạy trên tag mutable, tag có thể trỏ đến nội dung khác trước khi deploy.

- Scanner pull artifact theo digest.
- Scan report ghi subject digest.
- Test attestation ghi digest hoặc build output identity.
- Gate kiểm tra report không stale theo policy.
- Nếu artifact thay đổi, tạo lại scan/test evidence.
- Nếu scanner không thể truy xuất digest, ghi rõ artifact reference và xác minh nội dung trước/sau.

Kết quả test source code không tự chứng minh binary cuối cùng giống binary đã test. Tổ chức cần liên kết test evidence với build output hoặc chứng minh test chạy trên đúng package candidate.

### Gate theo rủi ro

Gate có thể kiểm tra:

- Build provenance và builder trust.
- Signature và signer identity.
- Dependency inventory/SBOM.
- Vulnerability severity và exploitability policy.
- License/compliance.
- Malware hoặc suspicious file.
- Test coverage và quality threshold.
- Artifact policy, package metadata và image configuration.
- Exception/waiver còn hiệu lực và gắn với digest.

Không cho phép exception chung theo package name nếu nội dung có thể thay đổi. Waiver cần gắn digest/version, lý do, owner, thời hạn và phạm vi.

## 9. Promotion cùng artifact qua các môi trường

### Chuyển artifact, không tạo lại artifact

Sau khi artifact vượt qua verification gate, pipeline chuyển chính artifact đó từ candidate sang staging và các môi trường tiếp theo. Có thể copy giữa repository hoặc registry, nhưng cần xác minh digest ở destination.

Quy trình:

1. Xác định candidate digest đã qua gate.
2. Kiểm tra trạng thái artifact chưa bị thu hồi/quarantine.
3. Copy manifest/blob hoặc package content sang repository đích.
4. Đọc lại artifact từ repository đích.
5. Tính hoặc lấy digest theo cùng quy tắc.
6. So sánh digest với candidate.
7. Xác minh provenance, signature, SBOM và attestation có thể truy xuất.
8. Ghi promotion event với source/destination, principal, approval và thời gian.

Nếu registry chuyển đổi manifest/media type khiến digest thay đổi, không tiếp tục như thể artifact vẫn giống nhau. Điều tra semantics, xác định nội dung mới và tạo bằng chứng/approval phù hợp.

### Tách cấu hình theo môi trường

Artifact ứng dụng nên không chứa secret production hoặc endpoint chỉ dùng ở một môi trường. Mỗi môi trường có thể sử dụng:

- Deployment manifest/configuration riêng có version.
- ConfigMap hoặc runtime configuration.
- Secret manager reference hoặc workload identity.
- Network policy và service binding.
- Resource limit, replica count và rollout policy.
- Feature flag và telemetry configuration.

Deployment record cần lưu revision/digest của cấu hình, nhưng không ghi giá trị secret. Nếu cấu hình buộc phải compile vào package, coi mỗi biến thể là artifact riêng với digest, provenance, scan và approval riêng.

### Approval gắn với digest và môi trường

Staging approval và production approval có thể khác nhau. Mỗi quyết định cần tham chiếu:

- Artifact digest.
- Provenance/verification record.
- Environment đích.
- Deployment configuration revision.
- Policy version.
- Approver hoặc policy engine.
- Change/run ID và thời gian.

Nếu digest thay đổi sau approval, approval cũ không còn áp dụng. Gate phải chạy lại theo policy.

## 10. Ghi chain of custody và deployment record

### Theo dõi artifact từ source đến runtime

Chain of custody liên kết các sự kiện:

1. Source revision được chấp nhận.
2. Workflow/build definition được chọn.
3. Builder thực thi build.
4. Artifact digest được tạo.
5. Provenance và signature được phát hành.
6. SBOM, scan và test evidence được gắn với digest.
7. Verifier chấp nhận artifact theo policy.
8. Promotion chuyển digest qua repository/môi trường.
9. Approval cho phép deployment.
10. Runtime nhận digest và cấu hình cụ thể.

Mỗi sự kiện cần timestamp, principal, resource, kết quả và correlation ID. Không chỉ dựa vào tên tag hoặc một log line không liên kết được với run.

### Deployment record

Một record triển khai nên lưu:

- Service và environment.
- Artifact coordinate và digest.
- Source repository/revision.
- Builder identity và build run ID.
- Provenance/signature/SBOM references.
- Verification policy version và result.
- Scan/test evidence references.
- Deployment configuration revision/digest.
- Secret reference/version hoặc workload identity binding.
- Approval/change record.
- Promotion event ID và deploy run ID.
- Runtime/platform manifest digest nếu có.
- Thời điểm và rollout status.

Record này hỗ trợ trả lời artifact nào đang chạy, ai đã build, bằng chứng nào đã được xác minh và ai phê duyệt triển khai.

### Retention và tính toàn vẹn của log

Bằng chứng cần tồn tại ít nhất trong thời gian artifact có thể được triển khai, rollback hoặc điều tra. Lưu trữ với quyền ghi/xóa riêng, backup và retention phù hợp. Không để job tạo artifact có quyền xóa provenance, scan report hoặc deployment record của chính nó.

## 11. Rollback bằng artifact đã xác minh

Rollback nên chọn digest đã được triển khai trước đó và vẫn còn hợp lệ theo security policy. Không rebuild từ tag cũ rồi giả định output giống release trước.

Trước rollback:

- Xác minh artifact digest, signature và provenance còn hợp lệ.
- Kiểm tra artifact có bị thu hồi hoặc quarantine không.
- Kiểm tra vulnerability status và waiver hiện hành.
- Xác minh compatibility với database/schema và config.
- Lưu approval hoặc incident decision.
- Deploy theo digest và ghi deployment event mới.

Nếu artifact cũ bị thu hồi do compromise, không dùng nó chỉ vì rollback nhanh. Chọn một digest an toàn đã được xác minh hoặc build một candidate mới qua quy trình đầy đủ.

## 12. Ví dụ: build, xác minh và promotion cùng một image

Giả sử service A cần được phát hành qua staging và production. Pipeline dùng builder riêng, registry candidate và release repository.

1. Workflow trusted chạy trên commit đã được chấp nhận.
2. Builder tạm thời lấy source và dependency đã pin.
3. Builder tạo image, tính digest và upload candidate.
4. Builder phát hành provenance với source revision, builder identity, workflow, materials và subject digest.
5. Signing service xác minh claims rồi ký provenance/attestation.
6. SBOM và scan report được tạo, đều tham chiếu cùng digest.
7. Independent verifier kiểm tra signer, builder, source, materials, subject digest và policy.
8. Release gate chỉ chấp nhận khi mọi evidence bắt buộc đạt.
9. Promotion service copy image và evidence sang staging repository, xác minh digest sau copy.
10. Staging deploy job pull bằng digest và áp dụng staging config riêng.
11. Test kết quả staging; approval ghi cùng digest và config revision.
12. Promotion service chuyển chính digest đó sang release repository và xác minh lại.
13. Production deploy job pull theo digest, áp dụng production config riêng.
14. Deployment record lưu digest, evidence, approvals và run ID.

Ví dụ tham chiếu image:

```yaml
image: registry.example/release/service-a@sha256:<VERIFIED_DIGEST>
```

Tag release có thể được gắn để tìm kiếm, nhưng runtime phải dùng digest. Nếu bước promotion tạo ra digest khác, pipeline dừng và coi đối tượng đích là một candidate cần xác minh lại.

Mô hình luồng:

```mermaid
flowchart TD
    SRC["Source revision + workflow được bảo vệ"] --> BUILD["Isolated trusted builder"]
    BUILD --> ART["Artifact + digest"]
    BUILD --> PROV["Provenance"]
    ART --> SIGN["Signing service"]
    PROV --> SIGN
    SIGN --> EVID["Signed evidence"]
    ART --> VERIFY["Independent verifier"]
    EVID --> VERIFY
    VERIFY --> GATE{"Policy and security gate"}
    GATE -->|Fail| HOLD["Reject / quarantine"]
    GATE -->|Pass| PROMOTE["Promote same digest"]
    PROMOTE --> STAGE["Staging + staging config"]
    STAGE --> APPROVE["Production approval"]
    APPROVE --> PROD["Production + production config"]
    PROD --> RECORD["Deployment and custody record"]
```

## 13. Kiểm thử bản dựng có kiểm chứng

Thực hiện trên registry và runner staging. Dùng artifact thử nghiệm để xác nhận cả trường hợp được phép lẫn bị từ chối.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Artifact có provenance và signature hợp lệ từ builder được duyệt | Verifier chấp nhận |
| Provenance subject digest khác artifact tải về | Từ chối |
| Signature hợp lệ nhưng signer không nằm trong trust policy | Từ chối |
| Builder identity không nằm trong allowlist | Từ chối |
| Source revision là branch/tag mutable, không có commit identity | Từ chối hoặc yêu cầu bằng chứng bổ sung theo policy |
| Workflow definition không được phê duyệt | Từ chối |
| Material digest không khớp lock/build record | Từ chối |
| Provenance thiếu trường bắt buộc | Từ chối |
| PR builder cố tạo release attestation | Signing service từ chối |
| Artifact candidate được copy sang staging | Digest đích bằng digest nguồn |
| Registry copy làm mất signature/referrer | Promotion dừng |
| SBOM hoặc scan report tham chiếu digest khác | Gate từ chối |
| Tag di chuyển sau khi scan | Consumer phát hiện digest không khớp |
| Config staging và production khác nhau nhưng được version hóa | Cho phép theo policy |
| Job cố rebuild trong promotion stage | Policy từ chối |
| Approval gắn với digest cũ nhưng artifact đã thay đổi | Yêu cầu approval mới |
| Artifact bị thu hồi hoặc quarantine | Không thể promote/deploy |
| Deployment record thiếu evidence hoặc digest | Gate không hoàn tất |

### Tiêu chí chấp nhận

- Builder identity và workflow definition được xác định rõ.
- Source revision và materials quan trọng được pin hoặc ghi nhận theo policy.
- Build chạy trong môi trường cô lập và có quyền tối thiểu.
- Artifact digest được tính trên nội dung cuối và xác minh sau upload.
- Provenance có schema được chấp nhận và subject digest khớp.
- Signature được xác minh với signer identity/trust root được duyệt.
- Verifier độc lập kiểm tra builder, source, materials, invocation và policy.
- SBOM, scan và test evidence tham chiếu đúng digest.
- Promotion chuyển cùng artifact và xác minh digest ở destination.
- Cấu hình môi trường được version hóa riêng, secret không nhúng trong artifact.
- Approval và deployment record tham chiếu digest cụ thể.
- Rollback dùng artifact đã xác minh, không rebuild từ tag cũ.
- Có log và quy trình ứng phó khi provenance, signature hoặc digest sai.

## 14. Giám sát và ứng phó khi bằng chứng không hợp lệ

### Tín hiệu cần theo dõi

Cảnh báo khi:

- Builder identity hoặc workflow definition thay đổi ngoài policy.
- Provenance thiếu materials hoặc ghi source revision không hợp lệ.
- Signature đến từ signer không được duyệt.
- Subject digest không khớp artifact.
- Scan/SBOM/test evidence tham chiếu digest khác.
- Artifact bị thay sau khi verification hoặc approval.
- Promotion làm mất referrer hoặc thay đổi digest.
- Job PR yêu cầu signing/release identity.
- Deployment dùng tag mutable hoặc digest không có verification record.
- Bằng chứng bị xóa, sửa hoặc không truy xuất được.

### Ứng phó

Khi phát hiện artifact hoặc provenance không hợp lệ:

1. Dừng promotion/deployment tiếp theo.
2. Lưu digest, provenance, signature, verification result và run ID.
3. Quarantine artifact và evidence đáng ngờ.
4. Xác định builder, workflow, source revision và principal liên quan.
5. Thu hồi workload identity hoặc signing permission có nguy cơ bị lạm dụng.
6. Xác định các môi trường và consumer đã nhận artifact.
7. Kiểm tra registry, cache, runner image và signing service.
8. Rebuild từ source/materials đã xác minh nếu cần; tạo digest và evidence mới.
9. Chạy lại scan, verification và approval.
10. Cập nhật deployment record và bảo toàn audit evidence.

Nếu builder hoặc signing service bị xâm nhập, cần đánh giá toàn bộ artifact đã được ký trong khoảng thời gian ảnh hưởng. Chữ ký hợp lệ trong giai đoạn đó không đủ để kết luận artifact đáng tin cậy.

## 15. Checklist review build và promotion có kiểm chứng

- [ ] Source repository, immutable revision và workflow definition được ghi nhận.
- [ ] Builder identity tách biệt với actor khởi chạy và principal phê duyệt.
- [ ] Runner/build service được bảo vệ, cô lập và có thể tái tạo.
- [ ] Materials, dependency, base image và toolchain được pin hoặc ghi digest.
- [ ] Build arguments ảnh hưởng output được ghi nhận; secret value không xuất hiện trong evidence.
- [ ] Artifact digest được tính trên output cuối cùng.
- [ ] Digest được xác minh sau khi upload vào candidate registry.
- [ ] Provenance có subject digest và schema được chấp nhận.
- [ ] Signing service hoặc keyless identity được bảo vệ và áp dụng allowlist.
- [ ] Verifier độc lập kiểm tra signer, builder, source, materials và policy.
- [ ] SBOM, scan report và test evidence tham chiếu đúng digest.
- [ ] Promotion copy cùng artifact và xác minh digest tại repository đích.
- [ ] Signature/referrer/attestation vẫn truy xuất được sau promotion.
- [ ] Environment config và secret được quản lý ngoài artifact.
- [ ] Approval gắn với digest, environment và config revision.
- [ ] Deployment record lưu source, builder, evidence, digest và principal.
- [ ] Rollback dùng digest đã xác minh và còn được phép.
- [ ] Có cảnh báo và quy trình xử lý khi builder, signer, provenance hoặc digest bị xâm phạm.

Tạo một gói được kiểm tra rồi chuyển cùng gói qua các môi trường giúp nối bằng chứng của quá trình build với nội dung thực tế được triển khai. Builder được xác thực, đầu vào được ghi nhận, artifact có digest bất biến, provenance được ký và verifier độc lập kiểm tra trước khi promotion. Khi mỗi môi trường sử dụng cùng digest nhưng có cấu hình và approval riêng, tổ chức có thể chứng minh gói đã được kiểm tra chính là gói được triển khai, đồng thời duy trì chain of custody từ source revision đến runtime.
