# Kiểm chứng pipeline triển khai cùng quyền truy cập theo môi trường

Một pipeline chạy xanh ở môi trường test chưa chứng minh dịch vụ có thể được triển khai an toàn lên production. Pipeline có thể dùng sai artifact, bỏ qua một bước kiểm tra, lấy nhầm secret, triển khai vào sai account hoặc cấp quyền quá rộng cho runner. Ngược lại, một pipeline có nhiều bước phê duyệt vẫn có thể không an toàn nếu credential dùng chung giữa các môi trường hoặc không có bằng chứng cho biết phiên bản nào đã được triển khai.

Đánh giá readiness cần kiểm chứng cả **đường đi của artifact** lẫn **quyền mà pipeline và người vận hành sử dụng ở từng môi trường**. Nhóm cần chứng minh artifact được xây dựng, kiểm tra, ký và promote có kiểm soát; mỗi môi trường có ranh giới truy cập phù hợp; thao tác triển khai được ghi nhận; và có thể dừng hoặc quay lui khi kết quả không đạt.

## 1. Mục tiêu của pipeline triển khai an toàn

Pipeline triển khai là chuỗi bước tự động hoặc có kiểm soát để đưa một phiên bản dịch vụ từ source code đến môi trường chạy. Một pipeline đáng tin cậy cần đạt các mục tiêu:

- **Tính lặp lại:** cùng source revision và build inputs tạo ra artifact có thể nhận diện và kiểm chứng.
- **Tính toàn vẹn:** artifact không bị thay thế hoặc sửa đổi ngoài quy trình đã phê duyệt.
- **Tính truy vết:** biết commit, build, dependency, kiểm tra, approver và môi trường gắn với một release.
- **Tính tương thích:** artifact và cấu hình phù hợp với runtime, schema, dependency và môi trường đích.
- **Tách biệt môi trường:** quyền, secret, network và tài nguyên của dev/test/staging/production được giới hạn đúng phạm vi.
- **Least privilege:** pipeline chỉ có quyền cần thiết cho bước đang chạy và môi trường đích.
- **Khả năng dừng và phục hồi:** có gate, rollout control, rollback/roll-forward và người chịu trách nhiệm.
- **Auditability:** các thao tác nhạy cảm có danh tính, thời điểm, mục đích và kết quả.

Pipeline là một phần của hệ thống production. Nếu pipeline có thể thay đổi code, cấu hình, IAM, secret hoặc database, nó có thể gây tác động tương đương quyền quản trị dịch vụ. Vì vậy, cần đánh giá pipeline như một thành phần vận hành và bảo mật trong ORR.

## 2. Phân biệt CI, artifact build và CD

Các giai đoạn thường được chia thành:

- **Continuous Integration (CI):** lấy source, kiểm tra format/lint, chạy unit/integration test, phân tích mã và build artifact.
- **Artifact publication:** lưu artifact vào registry hoặc kho lưu trữ có kiểm soát, gắn version/digest và metadata.
- **Continuous Delivery/Deployment (CD):** promote artifact đã được xác minh qua các môi trường, áp dụng cấu hình và triển khai workload.
- **Post-deployment verification:** kiểm tra health, smoke test, SLI, log, alert và hành vi nghiệp vụ sau triển khai.

CI thành công chỉ chứng minh các bước CI đã đạt tiêu chí được cấu hình. Nó không tự chứng minh production deployment có quyền đúng, cấu hình đúng hoặc phục hồi được. CD cũng không nên tự coi thao tác apply thành công là bằng chứng dịch vụ usable.

### Build một lần, promote cùng artifact

Một nguyên tắc hữu ích là build artifact một lần từ source revision đã xác định, sau đó promote cùng artifact qua test, staging và production. Không rebuild riêng cho từng môi trường vì các lần build có thể kéo dependency hoặc tạo nội dung khác nhau.

Mỗi artifact cần định danh bất biến, thường là digest hoặc version không thể ghi đè. Environment-specific configuration được nạp khi triển khai từ nguồn cấu hình tương ứng, còn binary/container image giữ nguyên. Nếu cần build khác nhau vì target platform hoặc yêu cầu kỹ thuật, phải ghi rõ lý do, build inputs và quan hệ giữa các artifact.

Ví dụ, image `order-api` được build từ commit `abc123` và có digest `sha256:...`. Pipeline deploy đúng digest đó lên staging, chạy kiểm tra, rồi promote digest đã được phê duyệt lên production. Không dùng tag có thể thay đổi như `latest` làm định danh duy nhất cho release.

## 3. Thiết kế các stage và quality gate

Một pipeline có thể gồm các stage sau:

1. **Source validation:** xác định repository, branch/tag, commit và trạng thái review.
2. **Build:** tạo binary hoặc image từ build definition đã kiểm soát.
3. **Automated tests:** chạy unit, integration, contract và regression test theo phạm vi.
4. **Security and dependency checks:** scan source, dependency, image, IaC và cấu hình theo policy.
5. **Artifact publication:** đẩy artifact lên registry, tính digest, lưu metadata và ký/attest nếu quy trình yêu cầu.
6. **Deploy to test/staging:** dùng identity và secret của đúng môi trường; kiểm tra migration, cấu hình và smoke test.
7. **Approval/protection gate:** kiểm tra điều kiện promote, người phê duyệt và change window nếu áp dụng.
8. **Production rollout:** canary, rolling, blue-green hoặc chiến lược phù hợp.
9. **Post-deployment verification:** kiểm tra health, giao dịch đại diện, SLI/SLO và alert.
10. **Release completion:** ghi nhận phiên bản, kết quả, người thực hiện và liên kết bằng chứng.

### Gate phải có điều kiện rõ ràng

Mỗi gate cần trả lời:

- Kiểm tra điều gì và nguồn dữ liệu nào được dùng?
- Tiêu chí pass/fail là gì?
- Kết quả nào được phép override và ai có thẩm quyền?
- Khi fail, pipeline dừng ở đâu và trạng thái tài nguyên ra sao?
- Có log hoặc artifact bằng chứng để review không?

Ví dụ, security scan không nên chỉ có trạng thái “passed” nếu policy cho phép bỏ qua mọi finding. Cần nêu severity được chặn, ngoại lệ được phê duyệt, thời hạn và owner. Tương tự, test coverage chỉ là một tín hiệu; không nên dùng một ngưỡng coverage đơn lẻ để khẳng định chất lượng release.

### Kiểm soát thay đổi pipeline

Pipeline definition, reusable workflow, build script và deployment template đều là mã có thể thay đổi hành vi release. Cần review thay đổi, bảo vệ branch, kiểm tra action/plugin được sử dụng và giới hạn quyền của pipeline. Tránh cho pipeline từ pull request không tin cậy quyền truy cập secret production hoặc quyền ghi vào registry/release chính thức.

## 4. Artifact provenance và tính toàn vẹn của release

Artifact provenance mô tả artifact được tạo ra từ đâu, bằng quy trình nào và với những đầu vào nào. Đây là cơ sở để xác minh artifact production đúng là artifact đã qua các bước kiểm tra.

Thông tin nên gắn với release:

- Repository và commit SHA.
- Build workflow/pipeline version và run ID.
- Builder identity, thời gian build và build environment.
- Dependency lockfile, base image và toolchain version.
- Artifact name, version và immutable digest.
- Test report, security scan, SBOM và các policy result liên quan.
- Signature hoặc attestation nếu tổ chức áp dụng.
- Approver và promotion history qua từng môi trường.

### Digest, signature và attestation

Digest xác định nội dung artifact tại thời điểm tính. Signature giúp xác minh nguồn ký và tính toàn vẹn theo trust policy. Attestation ghi nhận claim về build process hoặc kiểm tra đã thực hiện. Chúng bổ sung cho nhau; digest tự nó không chứng minh artifact được tạo từ source đáng tin cậy, còn signature chỉ có ý nghĩa khi key và danh tính signer được bảo vệ.

Pipeline production nên xác minh digest và, khi có policy, xác minh signature/attestation trước khi deploy. Registry cần hạn chế quyền overwrite/delete và có retention phù hợp. Không để mọi pipeline hoặc developer đều có quyền ghi vào repository artifact dùng cho production.

### SBOM và dependency provenance

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm trong artifact theo định dạng và mức độ chi tiết của công cụ. SBOM giúp điều tra ảnh hưởng khi có lỗ hổng dependency hoặc license issue. Cần gắn SBOM với đúng artifact digest và có quy trình cập nhật khi dependency thay đổi.

SBOM không tự chứng minh không có lỗ hổng. Cần kết hợp scan, policy, nguồn dữ liệu vulnerability và quy trình xử lý finding. Ghi rõ thời điểm scan vì dữ liệu lỗ hổng có thể thay đổi sau khi artifact được build.

## 5. Promotion giữa các môi trường

Promotion là đưa cùng một release đã được kiểm chứng sang môi trường tiếp theo theo các điều kiện được định nghĩa. Mỗi môi trường có thể có gate khác nhau vì mức rủi ro và mục đích sử dụng khác nhau.

| Môi trường | Mục tiêu | Kiểm tra thường gặp | Quyền triển khai |
|---|---|---|---|
| Development | Phản hồi nhanh cho developer | Build, unit test, lint, kiểm tra cơ bản | Developer hoặc CI identity trong phạm vi dev |
| Integration/Test | Xác minh tương tác giữa thành phần | Integration/contract test, schema, dependency và test data | CI/CD identity giới hạn trong test |
| Staging/Pre-production | Diễn tập gần production | Smoke, load, security, migration, config và release rehearsal | Deployment identity riêng, có gate phù hợp |
| Production | Phục vụ người dùng thật | Approval/protection, rollout, SLI, alert và post-deploy check | Identity production riêng và approver theo policy |

Không promote chỉ vì cùng một branch đã deploy ở staging. Cần chứng minh artifact digest giống nhau, cấu hình đích được xác thực, migration và dependency tương thích, cùng các gate bắt buộc đã đạt.

### Tách artifact và cấu hình môi trường

Artifact nên giữ nguyên giữa các môi trường. Các giá trị khác nhau như database endpoint, feature flag, resource limit và secret reference được lấy từ cấu hình riêng của môi trường. Cần xác thực cấu hình trước khi deploy và ghi lại config version/hash không chứa secret.

Nếu phải thay đổi artifact sau staging, release đó cần được xem là artifact mới và chạy lại các kiểm tra cần thiết. Không sửa trực tiếp image hoặc package sau khi đã ký/attest rồi vẫn giữ nguyên digest hoặc release identity cũ.

## 6. Ranh giới quyền truy cập giữa các môi trường

Mỗi môi trường cần có ranh giới danh tính và quyền rõ ràng. Mục tiêu là một lỗi hoặc credential bị lộ ở dev/test không tự động cho phép thay đổi production.

### Tách account, project, subscription hoặc cluster

Khi nền tảng hỗ trợ, nên tách môi trường theo ranh giới quản trị phù hợp. Ví dụ, dev/test và production có account hoặc subscription riêng, network segment riêng, secret store riêng và quota riêng. Tách cluster/namespace có thể hữu ích nhưng không thay thế hoàn toàn ranh giới account nếu quyền quản trị cluster hoặc cloud vẫn dùng chung.

Không có một mô hình phân tách duy nhất. Quyết định cần dựa trên blast radius, yêu cầu bảo mật, khả năng quản trị và chi phí. Dù dùng chung một nền tảng, cần chứng minh policy ngăn identity của môi trường thấp hơn truy cập tài nguyên production.

### Role-based access control

RBAC gán quyền theo vai trò thay vì cấp quyền tùy ý cho từng người. Các vai trò thường gồm:

- **Developer:** đọc log/metric và triển khai dev; không có quyền mặc định sửa production.
- **Test/QA:** chạy test và triển khai test theo quy trình.
- **Release manager:** điều phối release, xác nhận điều kiện và theo dõi rollout.
- **Production deployer:** identity tự động có quyền triển khai giới hạn trên tài nguyên production được chỉ định.
- **Approver:** phê duyệt promotion hoặc thay đổi nhạy cảm theo policy.
- **Operator/on-call:** quan sát, xử lý sự cố và thực hiện thao tác vận hành được cấp.
- **Security/platform administrator:** quản lý policy, identity và nền tảng theo quyền tách biệt.

Vai trò là ví dụ. Cần ánh xạ sang IAM/RBAC thực tế, xác định ai có thể cấp quyền, ai có thể approve và ai có thể thay đổi policy. Tránh để cùng một identity vừa thay đổi pipeline, tự phê duyệt và triển khai production mà không có kiểm soát bổ sung.

### Least privilege và quyền theo hành động

Quyền cần giới hạn theo:

- Môi trường/account/project/namespace.
- Resource cụ thể hoặc nhóm tài nguyên.
- Hành động cần thiết: read, deploy, update, delete, secret read, IAM change.
- Thời gian hiệu lực và điều kiện sử dụng.
- Nguồn gọi: workflow, branch, repository hoặc workload identity.

Ví dụ, pipeline deploy application có thể được phép cập nhật deployment và đọc secret tham chiếu của service trong namespace production, nhưng không được cấp quyền tạo IAM administrator, xóa backup hoặc thay đổi network policy toàn account.

## 7. Dùng workload identity và credential ngắn hạn

Credential dài hạn trong CI/CD là rủi ro lớn: nếu bị lộ trong log, artifact hoặc runner, kẻ tấn công có thể sử dụng cho đến khi credential bị thu hồi hoặc hết hạn. Khi nền tảng hỗ trợ, ưu tiên workload identity federation hoặc OIDC để pipeline nhận credential ngắn hạn.

### Luồng OIDC tổng quát

1. CI runner phát hành identity token có claim về issuer, audience, repository, branch/ref, workflow hoặc environment.
2. Cloud IAM hoặc identity provider xác minh issuer, audience và các điều kiện trust.
3. Nếu claim phù hợp policy, pipeline được cấp session credential ngắn hạn cho role được chỉ định.
4. Credential chỉ được dùng trong thời hạn và phạm vi quyền đã cấp.
5. Audit log ghi nhận principal/role, session, resource và hành động.

Trust policy cần giới hạn claim đủ chặt. Không chỉ kiểm tra issuer chung; cần giới hạn audience, repository/project, branch hoặc tag, workflow và environment theo khả năng của nền tảng. Tránh cho phép mọi branch hoặc mọi repository trong một tổ chức assume production role.

### Credential ngắn hạn không tự động an toàn

Token ngắn hạn vẫn có thể bị lạm dụng trong thời gian hiệu lực nếu workflow hoặc runner bị chiếm quyền. Cần giới hạn scope, kiểm soát source workflow, bảo vệ runner, tránh in token ra log và giám sát hành động nhạy cảm. Nếu buộc phải dùng secret tĩnh, cần có owner, storage an toàn, rotation, expiry, audit và kế hoạch thu hồi.

### Tách identity theo môi trường và mục đích

Không dùng một deploy role có quyền trên mọi môi trường. Tạo identity riêng cho dev/test/staging/production, cùng trust policy và permission set phù hợp. Build identity có thể chỉ được ghi artifact; deploy identity có thể chỉ được đọc artifact và cập nhật workload; migration identity có quyền riêng, được kích hoạt theo gate và có audit.

## 8. Quản lý secret trong pipeline

Pipeline có thể cần secret để truy cập registry, database migration, signing service hoặc nền tảng deploy. Secret cần được lấy từ secret manager theo identity của job, với quyền đọc giới hạn.

Các nguyên tắc:

- Không hard-code secret trong repository, Dockerfile, workflow YAML, script hoặc test fixture.
- Không truyền secret qua command line nếu có nguy cơ xuất hiện trong process listing hoặc shell history.
- Mask log là lớp giảm rủi ro, không phải lý do để in secret hoặc cho phép debug dump tùy ý.
- Hạn chế secret theo environment và theo job; không expose secret production cho pull request từ fork hoặc branch không tin cậy.
- Ưu tiên secret ngắn hạn, dynamic credential và workload identity.
- Có rotation, expiry, revocation và quy trình xử lý khi nghi ngờ lộ lọt.
- Tránh lưu secret trong artifact, cache, build log, test report hoặc file workspace sau khi job kết thúc.

Secret reference nên được version hoặc ghi metadata để biết release dùng credential nào, nhưng không ghi giá trị secret vào release manifest. Với certificate hoặc signing key, cần quản lý trust chain, rotation và khả năng xác minh artifact đã ký trước đó.

## 9. Approval, separation of duties và protected environment

Production deployment thường cần kiểm soát bổ sung so với test. Cơ chế có thể gồm protected environment, required reviewer, change window, branch protection, signed release tag hoặc change ticket.

### Phê duyệt phải có ngữ cảnh

Người phê duyệt cần xem được:

- Artifact digest và source revision.
- Test/security gate result và finding còn mở.
- Môi trường, phạm vi rollout và thời điểm.
- Migration/config change liên quan.
- Rủi ro, kế hoạch rollback và điều kiện dừng.
- Người chịu trách nhiệm sau deploy và dashboard cần theo dõi.

Một nút approve không có ngữ cảnh hoặc một approval tự động không kiểm tra điều kiện thực tế chỉ tạo cảm giác kiểm soát. Cần lưu danh tính approver, thời gian, đối tượng được duyệt và mọi override.

### Separation of duties

Với thay đổi có rủi ro cao, người đề xuất hoặc tạo artifact có thể không đồng thời là người phê duyệt production. Tổ chức có thể yêu cầu hai người review, security approval hoặc change authority theo loại thay đổi. Không nhất thiết áp dụng cùng mức cho mọi release; policy nên dựa trên rủi ro và quy định nội bộ.

### Emergency deployment

Quy trình khẩn cấp cần nhanh nhưng vẫn có kiểm soát: tiêu chí kích hoạt, người có quyền, phạm vi quyền tạm thời, audit, cách xác minh và review sau sự cố. Không dùng tài khoản admin dùng chung hoặc bỏ qua mọi gate mà không ghi nhận. Sau khi xử lý, cần thu hồi quyền tạm thời và cập nhật change record.

## 10. Kiểm chứng quyền truy cập theo môi trường

Không nên chỉ đọc IAM policy rồi kết luận quyền đã đúng. Cần kiểm tra cả quyền được cấp, đường đi lấy credential và hành vi thực tế của identity.

### Ma trận quyền

| Identity | Dev | Test | Staging | Production |
|---|---|---|---|---|
| Developer user | Đọc/ghi theo vai trò | Đọc hoặc chạy test theo policy | Đọc giới hạn nếu cần | Không có quyền deploy mặc định |
| CI build identity | Build và ghi artifact theo scope | Không cần quyền deploy | Không cần quyền deploy | Không có quyền runtime |
| CI test deploy identity | Có thể deploy test | Deploy/test resource | Không có quyền mặc định | Không có quyền |
| Staging deploy identity | Không cần | Đọc artifact | Deploy staging | Không có quyền |
| Production deploy identity | Không cần | Đọc artifact nếu policy cho phép | Promote đã xác minh | Deploy workload giới hạn |
| Migration identity | Theo môi trường tương ứng | Chạy migration test | Diễn tập migration | Quyền riêng, thời hạn/gate và audit |
| Break-glass operator | Không dùng thường xuyên | Không dùng thường xuyên | Theo policy | Quyền khẩn cấp có thời hạn và audit |

Ma trận là mẫu tham khảo. Quyền thực tế cần dựa trên resource và hành động của nền tảng. Đặc biệt, quyền “deploy” có thể gián tiếp cho phép thực thi code với quyền của service account; cần đánh giá cả quyền runtime mà workload nhận được.

### Kiểm tra dương tính và âm tính

- **Positive test:** identity hợp lệ có thể thực hiện đúng thao tác được giao, ví dụ deploy đúng service vào namespace được chỉ định.
- **Negative test:** identity không thể thực hiện thao tác ngoài phạm vi, ví dụ staging role không đọc được production secret, developer không sửa production deployment, build identity không xóa artifact release.

Negative test rất quan trọng vì policy có thể chứa wildcard, inherited permission hoặc role binding rộng hơn dự kiến. Thử nghiệm cần được thực hiện an toàn trên tài nguyên test hoặc bằng cơ chế policy simulation phù hợp, không thử xóa/sửa tài nguyên production để chứng minh quyền bị từ chối.

### Kiểm tra quyền gián tiếp

Một pipeline có thể không có quyền trực tiếp vào database nhưng có quyền cập nhật deployment để chạy container tùy ý với service account có quyền database admin. Cần đánh giá chuỗi quyền:

`pipeline identity -> deploy permission -> workload/service account -> data/secret access`

Tương tự, quyền sửa pipeline template hoặc reusable workflow có thể dẫn đến thực thi code với secret production. Phải bảo vệ cả source workflow, runner, artifact và quyền deploy.

## 11. Chiến lược triển khai và điều kiện dừng

Pipeline cần triển khai theo cách giới hạn blast radius và có tín hiệu để quyết định tiếp tục.

### Rolling deployment

Thay instance cũ bằng instance mới theo từng nhóm. Cần kiểm tra readiness, capacity còn lại, PodDisruptionBudget nếu dùng Kubernetes, compatibility giữa phiên bản và hành vi khi rollout bị pause.

### Canary deployment

Đưa phiên bản mới đến một tỷ lệ nhỏ traffic hoặc nhóm người dùng trước. Theo dõi error rate, latency, saturation và chỉ số nghiệp vụ rồi mới mở rộng. Canary cần traffic đủ đại diện; 1% traffic có thể không bao phủ tenant hoặc luồng ít phổ biến.

### Blue-green deployment

Chuẩn bị môi trường mới song song, kiểm tra trước rồi chuyển traffic. Cần đánh giá chi phí nhân đôi tài nguyên, đồng bộ dữ liệu, session, queue, DNS và khả năng quay lại môi trường cũ. Nếu hai phiên bản cùng ghi dữ liệu, schema cần tương thích.

### Feature flag

Feature flag giúp tách triển khai code khỏi việc bật chức năng. Flag cần owner, scope, default an toàn, audit và ngày hết hạn. Tắt flag không nhất thiết hoàn tác dữ liệu hoặc side effect đã phát sinh.

### Điều kiện dừng rollout

Pipeline hoặc release controller nên dừng khi:

- Health check, smoke test hoặc giao dịch cốt lõi không đạt.
- Error rate, latency, availability hoặc burn rate vượt ngưỡng đã định.
- Có lỗi migration, config mismatch hoặc dependency compatibility.
- Replica mới không Ready, crash loop hoặc saturation tăng bất thường.
- Security gate hoặc artifact verification thất bại.
- Identity nhận quyền vượt phạm vi hoặc truy cập nhầm môi trường.

Ngưỡng phải được xác định trước và liên kết với hành động: pause, rollback, disable flag, chuyển traffic hoặc kích hoạt incident process. Không tự động rollback khi hành động đó có thể gây mất dữ liệu hoặc làm trạng thái tệ hơn; cần áp dụng runbook phù hợp.

## 12. Rollback và phục hồi release

Rollback release là đưa traffic hoặc workload về phiên bản trước đã biết là an toàn. Nó có thể gồm rollback image, manifest, configuration, feature flag hoặc traffic routing. Tuy nhiên, rollback ứng dụng không tự đảo ngược database migration hoặc side effect đã phát sinh.

Trước khi cho phép rollback tự động, cần xác nhận:

- Artifact cũ còn tồn tại, đúng digest và có thể pull từ registry.
- Phiên bản cũ tương thích với schema và dữ liệu hiện tại.
- Cấu hình và secret reference cũ còn hợp lệ.
- Queue/event được xử lý an toàn khi consumer quay về version trước.
- Không có migration phá hủy hoặc dữ liệu mới mà code cũ không hiểu.
- Traffic/session có thể chuyển về mà không gây duplicate hoặc mất request.
- Có smoke test và SLI để xác nhận rollback thành công.

Nếu rollback không an toàn, có thể cần roll-forward, tắt chức năng bằng feature flag, chuyển traffic sang chế độ suy giảm hoặc thực hiện phục hồi dữ liệu theo quy trình riêng. Quyết định cần có owner và bằng chứng.

### Kiểm thử rollback

Không chỉ lưu script rollback. Cần diễn tập trên staging hoặc môi trường đại diện, đo thời gian, xác minh trạng thái dữ liệu và kiểm tra alert. Ghi lại phiên bản ứng dụng, config, schema, secret version và thứ tự thao tác. Nếu quy trình cần quyền production đặc biệt, kiểm tra quyền đó trong một bài tập được phê duyệt.

## 13. Audit, logging và release evidence

Mỗi lần deploy cần tạo hồ sơ có thể truy vết từ source đến runtime. Tối thiểu nên ghi:

- Release ID, artifact digest và source commit.
- Pipeline/workflow ID, run URL hoặc log reference và phiên bản pipeline.
- Builder/deployer identity và môi trường đích.
- Config version/hash và secret reference metadata an toàn.
- Test, scan, signature/attestation và gate result.
- Approver, change ticket và override nếu có.
- Deployment strategy, thời điểm bắt đầu/kết thúc, rollout percentage và kết quả.
- Post-deployment verification, SLI snapshot, alert và incident nếu có.
- Rollback/roll-forward action, người thực hiện và kết quả.

Audit log cần được bảo vệ khỏi sửa/xóa trái phép theo yêu cầu tổ chức. Không ghi secret, token hoặc private key vào log. Khi cần điều tra, log phải cho phép xác định principal và hành động mà không làm lộ credential.

### Liên kết release với trạng thái runtime

Ứng dụng nên expose version/build metadata an toàn qua endpoint hoặc telemetry để operator biết instance nào đang chạy. Có thể gắn release ID, commit SHA và config version vào metric/log/trace theo cách kiểm soát cardinality. Không dùng label có giá trị biến thiên quá lớn hoặc dữ liệu nhạy cảm.

## 14. Ví dụ: promote một release qua staging đến production

Một nhóm phát hành `order-api` từ commit `f31a9c2`. CI chạy lint, unit test, integration test, dependency scan và build container image. Artifact được push lên registry với digest bất biến, kèm SBOM và metadata build.

Pipeline deploy identity của staging chỉ có quyền cập nhật workload trong staging account/namespace và đọc secret staging. Sau khi deploy, pipeline chạy smoke test, kiểm tra kết nối database, giao dịch đặt đơn giả lập và theo dõi error rate/latency. Release record lưu digest, config version và kết quả.

Khi promote production, protected environment yêu cầu approver xem release diff, scan result, migration plan, rollout strategy và rollback conditions. Production deploy identity được cấp credential ngắn hạn qua OIDC với trust policy giới hạn repository, workflow và environment. Identity này có quyền cập nhật workload được chỉ định và đọc các secret reference cần thiết, không có quyền quản trị toàn account.

Pipeline triển khai canary 5% traffic, theo dõi giao dịch tạo đơn, p95 latency, error rate và database saturation. Nếu các điều kiện giữ trong ngưỡng, rollout mở rộng theo từng bước. Nếu lỗi vượt ngưỡng, pipeline pause và kích hoạt runbook; nhóm xác nhận schema tương thích trước khi rollback image cũ.

Trong ORR, nhóm cung cấp artifact digest giống nhau ở staging và production, provenance, gate reports, OIDC trust policy, IAM matrix, negative test chứng minh staging identity không đọc được production secret, approval record, canary metrics, rollback drill và audit log. Như vậy, kết luận readiness dựa trên hành vi và bằng chứng thay vì chỉ dựa vào trạng thái pipeline xanh.

## 15. Quy trình kiểm chứng pipeline và quyền theo môi trường

```mermaid
flowchart TD
    A[Source revision được review] --> B[CI build và automated tests]
    B --> C[Scan, SBOM và policy checks]
    C --> D[Publish artifact bất biến và provenance]
    D --> E[Deploy test bằng identity test]
    E --> F[Integration/smoke/performance checks]
    F --> G[Promote cùng digest đến staging]
    G --> H[Protected gate và approval]
    H --> I[Verify artifact, config và production identity]
    I --> J[Canary/rolling/blue-green deployment]
    J --> K[Post-deploy SLI và business verification]
    K --> L{Đạt điều kiện?}
    L -->|Có| M[Hoàn tất release và audit]
    L -->|Không| N[Pause, rollback hoặc roll-forward]
    N --> O[Xác minh phục hồi và ghi nhận]
    O --> M
```

### Các bước kiểm chứng

1. **Review pipeline definition:** xác nhận source, action/plugin, runner, permission và điều kiện trigger.
2. **Kiểm tra artifact:** build một release mẫu, xác minh digest, provenance, SBOM và signature theo policy.
3. **Kiểm tra promotion:** chứng minh staging và production nhận cùng artifact digest.
4. **Kiểm tra identity:** xác minh principal thực tế, token claims, role assumption và quyền theo môi trường.
5. **Negative access test:** xác minh identity môi trường thấp hơn bị từ chối khi truy cập resource production.
6. **Kiểm tra secret:** xác minh secret được lấy đúng store/environment, không xuất hiện trong log/artifact và có rotation/revocation.
7. **Diễn tập release:** chạy deploy, pause, resume và post-deploy verification trong môi trường phù hợp.
8. **Diễn tập rollback:** khôi phục release trước và kiểm tra schema, config, secret, queue và SLI.
9. **Review audit:** truy vết một release từ commit đến runtime và xác nhận mọi thao tác có danh tính.

## 16. Những sai lầm thường gặp

- **Pipeline xanh đồng nghĩa production ready:** pipeline có thể bỏ qua kiểm tra runtime, quyền hoặc cấu hình.
- **Build riêng cho mỗi môi trường:** artifact có thể khác nhau dù cùng release label; khó chứng minh thứ đã test là thứ đã deploy.
- **Dùng tag mutable làm định danh release:** tag có thể trỏ sang nội dung khác sau khi test.
- **Một credential cho mọi môi trường:** lỗi ở test có thể mở đường đến production.
- **Runner có quyền admin để tránh lỗi permission:** blast radius quá lớn và khó audit.
- **Chỉ kiểm tra quyền trực tiếp:** quyền deploy có thể gián tiếp cấp quyền runtime cho workload.
- **Dùng OIDC là đủ an toàn:** trust policy quá rộng hoặc workflow không được bảo vệ vẫn có thể nhận role production.
- **Mask log là đủ bảo vệ secret:** secret vẫn có thể lọt vào artifact, cache, debug output hoặc process arguments.
- **Approval không cần ngữ cảnh:** approver không biết digest, test, migration và rollback được duyệt.
- **Staging giống production nghĩa là quyền giống production:** môi trường cần cấu hình tương tự nhưng identity và secret phải tách biệt.
- **Rollback image luôn an toàn:** schema, dữ liệu, event và side effect có thể không tương thích với version cũ.
- **Deploy command thành công nghĩa là release hoàn tất:** cần kiểm tra giao dịch và SLI sau deploy.
- **Không cần negative test IAM:** policy có thể vô tình cấp quyền qua wildcard hoặc inherited role.
- **Emergency access dùng chung không cần audit:** khó xác định ai đã thay đổi production và khó thu hồi quyền.

## 17. Bằng chứng cần có trong Operational Readiness Review

ORR cần một bộ bằng chứng nối pipeline, artifact, identity, deployment và phục hồi.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Pipeline definition | Workflow, trigger, runner, reusable action, permission và gate | Pipeline có được review và bảo vệ khỏi thay đổi không tin cậy không? |
| Build provenance | Commit, build ID, builder, toolchain và dependency | Có xác định được artifact được tạo từ đâu không? |
| Artifact integrity | Digest, registry policy, signature/attestation, SBOM | Artifact production có đúng artifact đã kiểm tra không? |
| Promotion history | Digest theo môi trường, config version và gate result | Có promote cùng artifact và cấu hình đúng đích không? |
| IAM/access matrix | User, CI identity, deploy role, approver và resource scope | Quyền có tách theo môi trường và least privilege không? |
| OIDC/trust policy | Issuer, audience, repository, branch, workflow và environment claims | Chỉ workflow đáng tin cậy mới nhận được production role không? |
| Secret controls | Secret manager, reference, rotation, audit và log handling | Secret có bị lộ hoặc dùng chéo môi trường không? |
| Approval/change record | Approver, release scope, risk, exception và thời điểm | Quyết định production có đủ ngữ cảnh và separation of duties không? |
| Deployment verification | Rollout log, smoke test, SLI, alert và business checks | Dịch vụ có usable sau deploy không? |
| Recovery evidence | Rollback drill, compatibility, RTO và kết quả phục hồi | Có quay lui an toàn khi release lỗi không? |
| Audit | Principal, action, resource, timestamp và outcome | Có truy vết đầy đủ ai làm gì ở môi trường nào không? |

Bằng chứng nên ghi thời điểm, môi trường, release ID, artifact digest, policy version và người xác nhận. Ảnh chụp cấu hình IAM tại một thời điểm chưa đủ nếu quyền được kế thừa từ group, organization policy hoặc role khác; cần truy vết effective permission và kiểm tra hành vi thực tế.

### Câu hỏi review trước go-live

- Pipeline có source control, review và trigger đáng tin cậy không?
- Artifact được build một lần, định danh bất biến và promote cùng digest không?
- Build provenance, SBOM, signature/attestation và scan result có gắn với đúng artifact không?
- Quality gate có pass/fail, exception và owner rõ ràng không?
- Dev/test/staging/production có identity, secret và quyền tách biệt không?
- OIDC trust policy giới hạn đúng repository, branch, workflow, audience và environment không?
- Developer hoặc staging identity có bị từ chối khi truy cập production resource không?
- Deploy role có quyền gián tiếp vượt quá phạm vi workload không?
- Approval production có đủ thông tin, separation of duties và audit không?
- Canary/rollout có điều kiện dừng dựa trên health, SLI và giao dịch nghiệp vụ không?
- Rollback đã được diễn tập và tương thích với schema, config, secret và event chưa?
- Có thể truy vết một release từ commit đến instance production và người phê duyệt không?

## 18. Checklist kiểm chứng pipeline và quyền truy cập

1. Pipeline definition, runner và reusable workflow đã được review, version và bảo vệ chưa?
2. Source revision, build inputs, dependency và artifact digest có thể truy vết không?
3. Artifact được build một lần, lưu bất biến và promote đúng digest qua các môi trường chưa?
4. Test, security scan, SBOM, signature/attestation và policy gate có kết quả rõ ràng không?
5. Mỗi môi trường có account/project/namespace, network, secret store và identity phù hợp không?
6. CI build, test deploy, staging deploy, production deploy và migration có identity riêng không?
7. Permission có least privilege theo resource, action, environment và thời hạn không?
8. OIDC trust policy có giới hạn issuer, audience, repository, branch, workflow và environment không?
9. Negative test chứng minh identity dev/test/staging không thể truy cập production resource chưa?
10. Secret có được lấy an toàn, không xuất hiện trong log/artifact/cache và có rotation/revocation không?
11. Production approval, separation of duties và emergency access có policy/audit không?
12. Rollout có canary/health/SLI gate, điều kiện pause và người chịu trách nhiệm không?
13. Rollback/roll-forward đã được thử với schema, config, secret và message compatibility chưa?
14. Release record có commit, digest, config version, identity, approver, kết quả và audit link không?
15. Các ngoại lệ và rủi ro còn lại có owner, thời hạn và người có thẩm quyền chấp nhận không?

Kiểm chứng pipeline triển khai cùng quyền truy cập theo môi trường giúp nhóm chứng minh đúng artifact đã được đưa vào đúng nơi, bởi identity có quyền vừa đủ và qua các gate đã thống nhất. Khi provenance, promotion, environment isolation, approval, rollout và rollback đều có bằng chứng, ORR có thể đánh giá việc triển khai production dựa trên một chuỗi kiểm soát có thể truy vết và vận hành được.
