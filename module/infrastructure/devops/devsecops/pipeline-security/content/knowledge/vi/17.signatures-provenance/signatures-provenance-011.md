# Xử lý khóa bị lộ, bằng chứng thiếu hoặc nguồn gốc không khớp

Chữ ký và provenance chỉ giúp bảo vệ pipeline khi hệ thống có thể tin cậy vào danh tính phát hành, khóa ký, nội dung statement và mối liên hệ giữa statement với artifact. Khi private key bị lộ, certificate bị thu hồi, attestation bị thiếu hoặc claim trong provenance không khớp với dữ liệu từ CI/registry, pipeline không còn đủ cơ sở để tự động phát hành artifact. Tiếp tục deploy vì chữ ký “vẫn verify được” có thể đưa package không rõ nguồn gốc vào production; xóa khóa hoặc artifact ngay lập tức cũng có thể phá hủy bằng chứng cần cho điều tra.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần có quy trình xử lý sự cố riêng cho signing identity và build evidence. Quy trình phải dừng promotion/deploy, cô lập artifact liên quan, xác định phạm vi thời gian và quyền bị ảnh hưởng, thu hồi hoặc thay khóa, đối chiếu bằng chứng từ các hệ thống độc lập, tạo lại artifact từ builder đáng tin cậy khi cần và chỉ khôi phục phát hành sau khi verifier chấp nhận digest cùng provenance mới. Việc rotate khóa không tự làm cho các chữ ký cũ trở nên đáng tin hoặc không đáng tin; từng artifact cần được đánh giá theo thời điểm, nguồn và bằng chứng còn lại.

## 1. Nhận diện ba loại sự cố khác nhau

Không phải mọi lỗi xác minh đều có cùng nguyên nhân hoặc mức độ nghiêm trọng. Cần phân loại trước khi chọn cách xử lý.

| Tình huống | Dấu hiệu | Ý nghĩa bảo mật |
|---|---|---|
| Khóa hoặc signing identity bị lộ | Private key xuất hiện ngoài vùng bảo vệ, signing request bất thường, token của signer bị đánh cắp | Người không được phép có thể tạo chữ ký hoặc attestation có vẻ hợp lệ |
| Bằng chứng thiếu | Không có provenance, chữ ký, SBOM, scan result hoặc approval record bắt buộc | Không thể chứng minh điều kiện phát hành; chưa đủ cơ sở kết luận artifact bị xâm nhập |
| Nguồn gốc không khớp | Digest, commit, workflow, builder, signer hoặc materials khác với dữ liệu độc lập | Có thể có lỗi quy trình, cấu hình sai, thay đổi ngoài ý muốn hoặc hành vi giả mạo |

Phân loại này giúp tránh hai sai lầm: coi mọi thiếu sót là bằng chứng chắc chắn có mã độc, hoặc coi mọi lỗi là vấn đề kỹ thuật có thể bỏ qua. Với artifact cần đi qua trust gate, thiếu bằng chứng bắt buộc phải dẫn đến từ chối hoặc quarantine cho đến khi được giải quyết.

## 2. Các dấu hiệu cần kích hoạt quy trình ứng phó

Một sự cố có thể được phát hiện bởi verifier, signing service, CI provider, registry, cloud audit hoặc người kiểm tra release. Các tín hiệu đáng chú ý gồm:

- Private key, seed, token signer hoặc backup key xuất hiện trong log, workspace, artifact, cache hoặc hệ thống không được phép.
- Signing service nhận yêu cầu từ repository, workflow, branch, event, runner hoặc environment không nằm trong policy.
- Một digest được ký nhiều lần bởi principal khác nhau hoặc có signing request ngoài thời gian build dự kiến.
- Certificate bị revoke, key bị disable hoặc trust root thay đổi trong khi artifact vẫn đang được promote.
- Attestation subject digest không khớp artifact trong registry hoặc digest được deploy.
- Provenance ghi commit, workflow revision, builder ID hoặc materials khác với CI control plane.
- SBOM hoặc scan result tham chiếu digest khác, policy version cũ hoặc thời điểm không phù hợp.
- Chữ ký verify được nhưng signer identity không được phép cho loại release hoặc môi trường đó.
- Transparency/audit log thiếu sự kiện, có timestamp bất thường hoặc không liên kết được với run/job.
- Artifact đã được phát hành nhưng không thể tìm thấy bằng chứng nguồn gốc tương ứng.

Không chỉ dựa vào một cảnh báo. Ghi nhận nguồn phát hiện, thời điểm, artifact digest, key/certificate ID, signer identity, run ID và hệ thống liên quan để điều tra chéo.

## 3. Hành động tức thời: dừng phát hành và giới hạn phạm vi

Khi có nghi ngờ hợp lý về khóa ký hoặc provenance:

1. Tạm dừng promotion, publish và deploy đối với artifact, signer hoặc pipeline bị ảnh hưởng.
2. Đưa artifact liên quan vào quarantine; ngăn consumer tự động tải hoặc triển khai.
3. Disable signing identity hoặc chặn signing request mới nếu có bằng chứng khóa bị lộ hoặc principal bị chiếm quyền.
4. Cô lập runner/workflow có liên quan và ngăn nhận job đặc quyền mới.
5. Bảo toàn signature, attestation, certificate chain, audit log, artifact và metadata cần điều tra.
6. Xác định các package, image, release và môi trường đã sử dụng signer hoặc builder đó.
7. Thông báo cho owner của service, security/incident response và release manager theo quy trình tổ chức.

Nếu chỉ thiếu một evidence record do hệ thống lưu trữ gián đoạn, không nhất thiết phải revoke mọi khóa. Tuy nhiên, artifact không được vượt qua gate bắt buộc cho đến khi có thể khôi phục bằng chứng đáng tin cậy hoặc thực hiện lại bước kiểm tra. Nếu có dấu hiệu private key bị lộ, ưu tiên containment và xử lý credential ngay cả khi chưa biết artifact nào đã bị ký trái phép.

## 4. Xử lý khi private key hoặc signing credential bị lộ

Mục tiêu là ngăn việc ký trái phép tiếp tục, xác định phạm vi chữ ký có thể bị ảnh hưởng và thiết lập một identity mới có thể kiểm chứng.

### 4.1. Cô lập và thu hồi

- Disable key hoặc certificate tại KMS/HSM/signing service theo quy trình khẩn cấp.
- Thu hồi certificate hoặc cập nhật trust policy để verifier từ chối signer bị ảnh hưởng theo phạm vi đã xác định.
- Thu hồi token/session của workload có thể đã truy cập signing service.
- Xóa hoặc khóa bản sao key ở secret manager, runner, backup và hệ thống triển khai; việc xóa bản sao chỉ là dọn dẹp, không thay thế revoke.
- Kiểm tra quyền IAM/API cho phép tạo key, export key, yêu cầu ký hoặc thay đổi policy.
- Chặn signer identity cũ khỏi các workflow release mới.

Nếu khóa nằm trong HSM/KMS và không thể export, vẫn cần điều tra khả năng principal bị lạm dụng để gọi API ký. Bảo vệ private key khỏi bị đọc không ngăn người có quyền ký tùy ý sử dụng dịch vụ. Thu hồi quyền gọi signing API và identity liên quan cũng quan trọng như disable key.

### 4.2. Tạo và triển khai identity mới

1. Tạo key/certificate mới trong vùng bảo vệ được phê duyệt.
2. Xác minh public key, certificate chain, issuer, subject và policy.
3. Cập nhật signing service để chỉ nhận workload identity được cho phép.
4. Cập nhật verifier trust policy theo quy trình change control.
5. Ký một artifact kiểm thử không nhạy cảm và xác minh end-to-end.
6. Kiểm tra job cũ hoặc runner bị nghi ngờ không thể yêu cầu ký bằng identity mới.
7. Bật lại release theo từng trust tier sau khi evidence và audit hoạt động đúng.

Không để key cũ và mới cùng được chấp nhận vô thời hạn. Nếu có giai đoạn chuyển tiếp, xác định chính xác loại artifact, signer, thời gian và điều kiện được phép; ghi lại ngày kết thúc và người phê duyệt.

## 5. Xác định khoảng thời gian và artifact có thể bị ảnh hưởng

Không thể chỉ lấy thời điểm phát hiện làm mốc bắt đầu. Khóa có thể đã bị lộ trước đó. Cần xác định khoảng thời gian từ thời điểm cuối cùng có bằng chứng key/signing identity còn an toàn đến lúc bị revoke.

Thu thập:

- Key ID, certificate serial, issuer, subject, trạng thái và thời điểm revoke.
- Audit event tạo, đọc, export, rotate, disable key hoặc thay đổi policy.
- Signing request theo thời gian, principal, source IP, runner, run ID và digest.
- Transparency log hoặc timestamp record nếu có.
- CI run/job và workflow revision tương ứng.
- Registry publish, retag, delete và download event.
- Deployment event ghi digest thực tế trong từng environment.
- Các backup, replica, secret version và runner image có thể đã chứa credential.

Lập danh sách mọi artifact được ký bởi key/identity liên quan trong khoảng nghi ngờ. Đánh dấu trạng thái: được xác minh độc lập, cần điều tra thêm, không thể xác minh hoặc có dấu hiệu ký trái phép. Không kết luận tất cả artifact trong khoảng thời gian đều độc hại; cũng không tự động chấp nhận chỉ vì timestamp nằm trước thời điểm phát hiện.

### 5.1. Đánh giá chữ ký lịch sử

Certificate hết hạn hoặc key bị revoke không tự trả lời liệu một chữ ký cũ có hợp lệ tại thời điểm ký hay không. Cần xem xét:

- Có trusted timestamp hoặc transparency entry chứng minh chữ ký đã tồn tại vào thời điểm cụ thể không?
- Thời điểm đó có trước khoảng nghi ngờ lộ khóa không?
- Certificate/key có bị revoke do lộ khóa với hiệu lực hồi tố theo policy hay chỉ ngừng sử dụng từ thời điểm nhất định?
- Có bằng chứng signer identity và workflow hợp lệ cho artifact đó không?
- Digest của artifact hiện tại có khớp subject đã ký không?
- Policy lưu trữ có cho phép xác minh chữ ký lịch sử sau rotation không?

Nếu không thể chứng minh chữ ký được tạo trong điều kiện đáng tin, không dùng nó làm cơ sở duy nhất để tiếp tục phân phối artifact. Có thể cần build và ký lại từ source đã xác minh bằng identity mới.

## 6. Xử lý khi provenance hoặc evidence bị thiếu

Evidence có thể thiếu do lỗi upload, retention quá ngắn, service outage, cấu hình workflow sai hoặc producer không tạo statement. Thiếu evidence không đồng nghĩa artifact chắc chắn bị sửa, nhưng làm giảm khả năng chứng minh nguồn gốc.

Quy trình:

1. Xác định loại evidence thiếu và gate nào yêu cầu nó.
2. Kiểm tra CI provider, registry, scanner, signing service và evidence store xem có bản ghi độc lập tương ứng không.
3. Xác minh artifact digest hiện tại và giữ artifact ở quarantine trong khi điều tra.
4. Nếu có thể tái tạo evidence từ nguồn đáng tin, tạo lại statement với provenance về cách phục hồi và nguồn dữ liệu.
5. Không tạo claim hồi tố dựa trên trí nhớ hoặc metadata do artifact tự khai.
6. Nếu không thể khôi phục đủ bằng chứng, build lại từ source đã review trên builder tin cậy và chạy lại security gate.
7. Ghi nguyên nhân thiếu, owner, quyết định và biện pháp khắc phục retention/telemetry.

Một báo cáo được tạo sau sự kiện không nên giả vờ là attestation được phát hành trong lúc build. Phải phân biệt rõ evidence gốc, evidence được khôi phục và kết quả xác minh lại sau đó.

## 7. Xử lý khi provenance không khớp

Sai lệch có thể do build không tái lập, cấu hình sai, artifact bị thay đổi, metadata lấy từ nguồn không đáng tin hoặc hành vi giả mạo. Cần so sánh theo từng claim thay vì chỉ báo “provenance invalid”.

| Claim không khớp | Nguồn cần đối chiếu | Hướng điều tra |
|---|---|---|
| Subject digest | File package, registry manifest, deployment digest | Kiểm tra repack, overwrite, copy hoặc chọn nhầm artifact |
| Source commit | CI checkout event, source provider commit API | Kiểm tra ref mutable, checkout sai SHA hoặc source bị thay |
| Workflow revision | CI control plane, workflow file và action pin | Kiểm tra workflow bị sửa, action khác revision hoặc metadata giả |
| Builder identity | Runner manager, instance identity, build service | Kiểm tra runner pool, image và machine identity |
| Materials/dependencies | Lockfile, registry digest, package manager log | Kiểm tra dependency drift, mirror hoặc cache bị đầu độc |
| Invocation/parameters | CI job log, command record, build configuration | Kiểm tra build flags, script hoặc bước xử lý ngoài dự kiến |
| Timestamp | CI, registry, signer và transparency log | Kiểm tra clock skew, dữ liệu cũ hoặc chỉnh sửa thời gian |
| Scan/approval | Scanner service, policy version, environment audit | Kiểm tra scan sai digest, kết quả stale hoặc approval thiếu |

Không sửa statement để làm cho các trường khớp. Giữ nguyên bản gốc và tạo incident record. Nếu sai lệch chỉ do lỗi ánh xạ hoặc đồng bộ metadata, cần chứng minh bằng nguồn độc lập và phát hành evidence sửa đổi có liên kết tới statement cũ.

## 8. Quarantine và quyết định xử lý artifact

Artifact có bằng chứng thiếu hoặc không khớp cần được ngăn khỏi luồng phát hành tự động. Quarantine phải thực thi ở registry/deployment layer, không chỉ thêm nhãn trong dashboard.

Một quarantine record nên có:

- Artifact coordinate và digest.
- Signer/key/certificate ID liên quan.
- Producer repository, commit, workflow, run/job và builder.
- Lý do quarantine và claim không khớp.
- Thời điểm, actor và incident/reference ID.
- Consumer hoặc environment đã tải/triển khai artifact.
- Trạng thái điều tra và điều kiện để gỡ quarantine.

Chỉ role được ủy quyền mới có thể gỡ quarantine. Không cho producer job tự chuyển artifact sang trusted zone hoặc sửa metadata để bỏ cảnh báo. Nếu artifact đã được deploy, ghi nhận digest đang chạy và đánh giá rollback/redeploy theo quy trình ứng phó.

## 9. Tạo lại artifact từ nguồn tin cậy

Khi không thể xác minh artifact cũ, tạo lại từ source và materials đã được chấp nhận. Quy trình rebuild cần:

1. Chọn commit SHA đã review và xác minh source repository.
2. Xác minh workflow revision, action/plugin và build definition.
3. Dùng runner ephemeral hoặc builder sạch từ image có provenance.
4. Khôi phục dependency từ registry được phép và xác minh lockfile/hash.
5. Không dùng cache hoặc workspace từ runner nghi bị xâm nhập; nếu dùng cache, phải xác minh producer và digest.
6. Build lại, tạo package cuối và tính digest mới.
7. Quét artifact cuối, tạo SBOM và provenance cho digest mới.
8. Ký bằng identity mới đã xác minh.
9. Xác minh signature, subject, signer policy và evidence độc lập.
10. Promote artifact mới; ghi rõ artifact cũ đã bị supersede hoặc quarantine.

Không cố giữ version string cũ nếu việc đó có thể làm consumer nhầm lẫn. Dùng release metadata thể hiện bản thay thế, ghi digest cũ/mới và phát hành thông báo theo quy trình change/release của tổ chức.

## 10. Nếu artifact đã được publish hoặc deploy

Phạm vi ứng phó mở rộng ra khỏi pipeline khi artifact đã đến registry công khai, mirror, khách hàng hoặc production.

- Chặn download hoặc promotion tiếp theo nếu registry hỗ trợ quarantine/disable.
- Xác định package/image digest đã phân phối, tag từng trỏ tới digest nào và các mirror đã replicate.
- Xác định deployment nào đang chạy digest có vấn đề.
- Đánh giá khả năng rollback về artifact trước đó đã được xác minh.
- Nếu không có artifact trước đáng tin, rebuild và phát hành bản thay thế từ builder sạch.
- Thu hồi credential ứng dụng hoặc signing/deployment credential nếu có nguy cơ bị lộ.
- Kiểm tra hành động sau triển khai bằng audit log của cloud, cluster, registry và ứng dụng.
- Ghi lại thời điểm thông báo, người nhận và quyết định theo quy trình incident communication.

Không xóa mọi bản sao ngay nếu cần giữ bằng chứng hoặc cần biết package nào đã được tải. Quản lý việc disable phân phối, bảo toàn forensic evidence và retention theo hướng dẫn incident response.

## 11. Phòng ngừa sự cố khóa và provenance

Các kiểm soát phòng ngừa:

- Giữ private key trong HSM/KMS hoặc signing service; tránh đưa key thô vào runner.
- Dùng workload identity ngắn hạn và trust policy giới hạn repository, workflow, ref, event và environment.
- Tách quyền tạo artifact, yêu cầu ký, phê duyệt promotion và deploy.
- Audit signing request theo principal, digest, run ID và policy.
- Dùng key ID/version rõ ràng và lịch rotation; kiểm thử revoke trước khi cần khẩn cấp.
- Hạn chế export, backup và quyền quản trị key; kiểm soát thao tác recovery.
- Gắn attestation với digest cuối và lưu evidence ở hệ thống độc lập.
- Đối chiếu provenance với CI control plane, registry, scanner và deployment record.
- Giữ audit/attestation theo retention đủ dài để điều tra và xác minh lịch sử.
- Diễn tập quy trình key compromise, missing evidence và provenance mismatch.

### 11.1. Tách quyền trong signing service

Signing service nên xác minh workload identity và policy cho từng request. Một job có thể được phép yêu cầu ký một loại statement với subject digest thuộc run của chính nó, nhưng không được ký tùy ý cho repository khác hoặc release environment khác.

Tách ít nhất:

- Quyền provision/rotate key.
- Quyền gọi signing API.
- Quyền sửa trust policy.
- Quyền xác minh và phê duyệt artifact.
- Quyền publish/promote.

Mỗi quyền cần owner, scope và audit riêng. Người có quyền quản trị key không nên mặc nhiên có quyền deploy production; job tạo artifact không nên tự phê duyệt provenance của chính nó.

## 12. Ví dụ runbook xử lý khóa ký bị nghi lộ

Ví dụ sau là khung vận hành, cần thay tên hệ thống và người chịu trách nhiệm theo môi trường thực tế:

~~~text
TRIGGER:
  Secret/key exposure, unexpected signing request, or signer identity anomaly.

CONTAIN:
  1. Pause release and deployment gates for the affected signer.
  2. Disable the signing identity/key at the signing service.
  3. Revoke workload sessions and block new token exchange where required.
  4. Quarantine artifacts signed in the suspected exposure window.

PRESERVE:
  1. Export signing audit events and key/certificate metadata.
  2. Preserve CI, registry, transparency and deployment records.
  3. Record artifact digests, run IDs, principals and timestamps.

INVESTIGATE:
  1. Establish the last known-good time and suspected compromise window.
  2. Inventory signatures and artifacts from the affected identity.
  3. Compare provenance claims with independent control-plane records.
  4. Identify consumers and deployments of affected digests.

RECOVER:
  1. Provision a new key/identity and restrictive signing policy.
  2. Rebuild affected artifacts on a verified builder if evidence is insufficient.
  3. Re-scan, create new provenance, sign and verify final digests.
  4. Resume promotion gradually after approval.
~~~

Runbook phải chỉ rõ người có thẩm quyền dừng release, ai có thể revoke key, nơi lưu evidence, kênh liên lạc khẩn cấp và tiêu chí khôi phục. Không để duy nhất một người hoặc một runner đang bị nghi ngờ nắm toàn bộ quyền containment và recovery.

## 13. Tiêu chí cho phép khôi phục phát hành

Không bật lại release chỉ vì đã tạo key mới. Các điều kiện nên bao gồm:

- Key/identity cũ đã bị disable hoặc policy đã chặn theo phạm vi sự cố.
- Credential/session liên quan đã được revoke hoặc có biện pháp giảm thiểu được phê duyệt.
- Runner/builder và signing service đã được xác minh hoặc tái tạo.
- Artifact bị ảnh hưởng đã được inventory, quarantine hoặc rebuild.
- Provenance và signature của artifact mới khớp digest, source, workflow và builder.
- Scan/SBOM/security gate tham chiếu đúng digest cuối.
- Registry và deployment record phản ánh đúng artifact được promote.
- Audit log và evidence store hoạt động, quyền sửa/xóa được kiểm soát.
- Incident owner và release approver chấp thuận khôi phục theo policy.

Khôi phục theo từng trust tier và theo dõi chặt signing request, publish event và deployment trong giai đoạn đầu. Nếu có sai lệch mới, quay lại quarantine thay vì nới policy để tránh gián đoạn.

## 14. Checklist xử lý khóa bị lộ hoặc provenance không khớp

- [ ] Release/promotion/deploy bị dừng trong phạm vi signer hoặc artifact liên quan.
- [ ] Artifact được quarantine theo digest và không thể được consumer thông thường sử dụng.
- [ ] Signing key, certificate, workload identity và session có nguy cơ được revoke/disable đúng nơi.
- [ ] Audit signing request, key access, CI, registry, cloud và deployment được bảo toàn.
- [ ] Khoảng thời gian nghi ngờ và danh sách artifact được ký đã được xác định.
- [ ] Chữ ký lịch sử được đánh giá bằng timestamp, transparency record, trạng thái revoke và trust policy.
- [ ] Evidence thiếu được phân biệt với evidence mâu thuẫn; không tạo claim hồi tố không có căn cứ.
- [ ] Provenance được đối chiếu theo digest, source, workflow, builder, materials và invocation.
- [ ] Artifact không thể xác minh được rebuild từ source/materials và builder tin cậy.
- [ ] Key/identity mới có policy hẹp và được kiểm thử end-to-end.
- [ ] SBOM, scan result, provenance và signature gắn với digest cuối mới.
- [ ] Artifact đã publish/deploy và các consumer/mirror liên quan được rà soát.
- [ ] Chỉ khôi phục release khi điều kiện kỹ thuật, evidence và approval đều đạt.
- [ ] Có incident record, owner, timeline, quyết định và hành động phòng ngừa.

## Kết luận

Khóa ký bị lộ, evidence bị thiếu hoặc provenance không khớp đều làm giảm cơ sở tin cậy của artifact, nhưng cần được phân loại và điều tra theo nguyên nhân. Khi nghi ngờ signer bị xâm nhập, dừng phát hành, quarantine artifact, revoke identity/credential và bảo toàn audit evidence. Khi bằng chứng thiếu hoặc mâu thuẫn, đối chiếu với CI, registry, scanner và deployment record độc lập; không tự tạo claim hồi tố hoặc sửa statement để làm cho dữ liệu khớp. Nếu không thể xác minh artifact, build lại từ source và builder tin cậy, tạo digest, SBOM, provenance và chữ ký mới. Chỉ khôi phục promotion/deploy sau khi verifier xác nhận đúng subject, signer policy và toàn bộ security gate bắt buộc.
