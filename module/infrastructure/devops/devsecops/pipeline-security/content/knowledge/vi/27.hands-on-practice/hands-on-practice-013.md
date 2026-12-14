# Diễn tập lộ thông tin xác thực và phục hồi từ môi trường sạch

Bài thực hành này mô phỏng một sự cố lộ thông tin xác thực trong pipeline CI/CD và hướng dẫn nhóm xử lý từ phát hiện đến phục hồi có kiểm chứng. Trong `DEVSECOPS_PIPELINE_SECURITY`, credential có thể xuất hiện trong log, workspace, cache, artifact, biến môi trường hoặc session được cấp cho runner. Một token có quyền đọc source có thể gây rủi ro khác với signing identity hoặc production deploy role; vì vậy, nhóm cần xác định đúng loại credential, phạm vi quyền và các tài nguyên đã được truy cập trước khi quyết định containment.

Bạn sẽ thực hiện một bài diễn tập có kiểm soát cho dịch vụ giả lập `payments-api`. Kịch bản bắt đầu khi log CI chứa một chuỗi được nhận diện như credential giả lập. Nhóm phải xác định nguồn phát sinh, đánh giá quyền liên quan, bảo toàn bằng chứng, ngăn session tiếp tục được sử dụng, cô lập runner nếu cần, tạo lại môi trường build sạch, tạo artifact mới và xác minh các gate trước khi mở lại release. Tất cả giá trị credential trong bài đều là placeholder vô hiệu; không đưa secret thật vào fixture, log hoặc tài liệu thực hành.

## 1. Mục tiêu và kết quả cần bàn giao

Sau bài thực hành, bạn có thể:

- Nhận diện dấu hiệu credential exposure trong log và các nguồn CI/CD.
- Phân loại credential theo loại, owner, scope, thời hạn và blast radius.
- Điều phối containment, thu thập evidence và ghi timeline.
- Phân biệt xóa secret khỏi cấu hình với revoke credential/session tại issuer.
- Xác định runner, workflow, cache, artifact và identity bị ảnh hưởng.
- Xoay vòng credential và xác minh trust policy mới bằng phép thử an toàn.
- Tái tạo runner/build environment từ image và source đã xác minh.
- Build lại artifact, tạo provenance/SBOM và chạy lại security gates.
- Phục hồi theo từng giai đoạn với approval và monitoring.

Sản phẩm cuối cùng gồm incident record, credential inventory, timeline, containment checklist, evidence register, recovery plan, build record và kết quả kiểm chứng. Mỗi hành động phải có owner và bằng chứng hoàn tất. Một lần thay secret trong CI settings hoặc một workflow run xanh chưa đủ để kết luận sự cố đã được xử lý.

## 2. Quy tắc an toàn của bài diễn tập

Đây là tabletop kết hợp lab trong môi trường sandbox. Dùng credential giả, principal thử nghiệm và tài nguyên không có quyền production. Không cố tình làm lộ token thật, không dùng token cá nhân, không gửi secret vào issue/chat, không tạo credential có quyền quản trị và không chạy payload phá hoại.

Các quy tắc bắt buộc:

- Dùng chuỗi đánh dấu vô hiệu như `FAKE_CI_TOKEN_DO_NOT_USE_001`, không dùng token có định dạng hoặc giá trị có thể xác thực.
- Không kết nối lab với production cloud account, production registry hoặc production signing key.
- Dùng repository, runner pool, secret store và registry riêng cho bài thực hành.
- Chỉ tạo role có quyền đọc một resource thử nghiệm hoặc ghi vào namespace sandbox.
- Không bật log toàn bộ environment để tìm secret; kiểm tra bằng fixture đã biết và metadata.
- Không đưa giá trị giả vào nơi có thể bị hệ thống thật nhận làm credential.
- Nếu phát hiện credential thật trong lúc thực hành, dừng lab và kích hoạt incident procedure thực tế.

Người điều phối cần xác nhận scope sandbox trước khi bắt đầu. Ghi tên account/project thử nghiệm, repository, runner group, registry namespace và environment đích. Nếu không thể chứng minh một resource thuộc sandbox, không thực hiện thao tác thay đổi trên resource đó.

## 3. Kịch bản sự cố

Acme vận hành `payments-api` với workflow release. Một job kiểm tra metadata đã in một biến môi trường có tên `PACKAGE_READ_TOKEN` để hỗ trợ debug. Hệ thống secret scanning phát hiện chuỗi giống credential trong log của run `RUN-SANDBOX-1042`. Chuỗi được dùng trong lab là `FAKE_CI_TOKEN_DO_NOT_USE_001`; nó không có khả năng xác thực.

Nhóm biết các dữ kiện ban đầu:

- Run được kích hoạt từ branch `release-candidate` trong repository sandbox `acme-lab/payments-api`.
- Job chạy trên runner `runner-lab-07`, thuộc pool `sandbox-release`.
- Job có quyền đọc package từ registry sandbox.
- Một cache package được restore trước khi bước cài dependency chạy.
- Artifact image `payments-api:test` đã được upload vào namespace sandbox.
- Chưa xác định liệu cùng một workflow revision có được dùng ở repository khác hay không.
- Chưa xác nhận có session nào được tạo từ credential ngoài job này.

Bạn cần điều tra xem chuỗi giả xuất hiện ở đâu, job có quyền gì, dữ liệu nào được tạo/đọc, và liệu các thành phần liên quan có thể được tin cậy để phục hồi hay không. Không được giả định rằng secret scanner phát hiện một chuỗi là bằng chứng credential đã được sử dụng; cần phân biệt exposure, credential validity và access activity.

## 4. Thành lập nhóm và phân vai

Chỉ định một incident commander (IC) và owner theo từng lớp. Trong lab nhỏ, một người có thể kiêm nhiều vai trò nhưng phải ghi rõ.

| Vai trò | Trách nhiệm trong diễn tập | Đầu ra |
|---|---|---|
| Incident Commander | Điều phối, xác định severity/scope, phê duyệt containment | Incident summary, decision log |
| CI/CD Platform Owner | Xác minh run/job, workflow revision, permissions và queue | CI run record, workflow diff |
| IAM/Secret Owner | Xác định credential, issuer, scope, session và rotation | Credential inventory, revocation evidence |
| Runner Owner | Xác minh runner, image, workspace, cache và lifecycle | Runner record, isolation result |
| Registry/Artifact Owner | Truy vết package/image, digest, cache và consumer | Registry audit, quarantine status |
| Security Analyst | Phân tích alert, evidence và blast radius | Hypothesis register, findings |
| Recovery Lead | Lập kế hoạch clean rebuild và staged restoration | Recovery record, build evidence |
| Scribe/Evidence Custodian | Ghi timeline, evidence reference và custody | Timeline, evidence register |

IC cần chỉ định người có quyền thực hiện revoke/freeze trong sandbox và người phê duyệt gỡ hold. Người thực hiện không nên tự phê duyệt ngoại lệ production trong tình huống thực tế nếu chính sách yêu cầu phân tách nhiệm vụ.

## 5. Bước 1 — Mở incident và ghi nhận tín hiệu

Tạo incident ID, ví dụ `INC-LAB-013`. Ghi nguồn phát hiện, thời điểm, run/job ID, workflow revision và chuỗi fixture đã bị phát hiện. Không copy chuỗi giả hoặc bất kỳ giá trị secret nào vào các kênh ngoài lab.

Incident summary ban đầu cần có:

- Incident ID, trạng thái `triage` và severity ban đầu.
- Người phát hiện, IC, technical lead và các owner.
- Repository, branch/ref, commit SHA và workflow path.
- Run ID, attempt, job ID, runner ID và thời gian.
- Tên biến/secret reference, loại credential dự kiến và owner.
- Artifact/cache/registry namespace liên quan.
- Điều đã xác nhận, giả thuyết và unknown.
- Containment đang cân nhắc và quyền cần để thực hiện.

Không ghi giá trị token vào incident record. Dùng `credential_ref=secret://sandbox/package-read-token`, secret version ID hoặc key ID. Với fixture giả, ghi `fixture_id=FAKE-CREDENTIAL-01` và hash nếu cần xác định chính xác bộ dữ liệu.

## 6. Bước 2 — Phân loại credential và đánh giá blast radius

Không phải mọi credential đều có cùng tác động. Xác định loại credential, issuer, quyền, resource scope, thời hạn và nơi có thể đã được sử dụng.

| Loại credential | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|
| CI job token | Token do CI platform cấp cho job | Quyền repository, artifact, package và thời hạn job/session |
| Personal access token | Token người dùng hoặc bot | Scope, owner, expiry, nơi lưu và quyền ngoài CI |
| Registry token | Read/push/delete package | Namespace, package scope, tag overwrite và pull/push audit |
| OIDC workload identity | Token đổi lấy cloud role | Issuer, audience, subject, repository/ref/workflow claims và session |
| Cloud access key/session | IAM key hoặc assume-role session | API permissions, resource scope, session duration và persistence |
| Signing identity/key | Key hoặc service identity ký artifact | Artifact nào đã ký, key custody và trust policy |
| Deployment credential | Cloud/Kubernetes deploy identity | Environment, cluster, namespace, resource và quyền gián tiếp |
| Secret manager credential | Quyền đọc secret/version | Secret nào có thể truy cập và secret access audit |

Với credential trong kịch bản, hãy ghi:

- Credential reference và loại.
- Issuer/secret manager và owner.
- Principal/service account liên quan.
- Quyền cụ thể và resource scope.
- Thời điểm cấp, hết hạn và rotation gần nhất.
- Job/run/repository nào có thể đọc.
- Session hoặc API call nào được ghi nhận.
- Các bản sao có thể tồn tại trong log, cache, workspace hoặc artifact.

Đánh giá ba câu hỏi riêng biệt: chuỗi có bị lộ không; credential có thực sự hợp lệ không; có bằng chứng credential đã được sử dụng không. Nếu fixture vô hiệu, câu trả lời về tính hợp lệ là “không có khả năng xác thực”; lab vẫn kiểm tra quy trình phản ứng với tín hiệu exposure.

## 7. Bước 3 — Dựng timeline và xác định phạm vi

Thu thập sự kiện từ CI platform, secret manager, identity provider, runner, registry và artifact store. Liên kết theo run ID, job ID, principal/session ID, cache key và digest.

| Mốc | Nguồn cần kiểm tra | Câu hỏi |
|---|---|---|
| Workflow trigger | CI event/audit | Ai hoặc event nào khởi chạy run? |
| Job start | CI job log | Job chạy trên runner nào, workflow revision nào? |
| Secret access | Secret manager audit | Job/principal nào đọc secret reference? |
| Token/session issuance | IAM/OIDC audit | Có token/session được cấp hoặc exchange không? |
| Cache restore | CI/cache audit | Cache key nào được đọc và ai đã ghi? |
| Dependency fetch | Registry/package audit | Package nào được tải từ nguồn nào? |
| Artifact upload | CI/artifact/registry audit | Artifact digest nào được tạo và upload? |
| Downstream use | Consumer/deployment audit | Có job/service nào tải hoặc deploy digest đó không? |
| Containment | CI/IAM/runner audit | Freeze, revoke, drain hoặc quarantine có hiệu lực lúc nào? |

Mỗi sự kiện ghi event time, ingestion time, timezone, nguồn, object ID và confidence. Nếu log không có sẵn hoặc đã hết hạn, ghi `unknown` và evidence gap; không kết luận không có hoạt động chỉ vì không tìm thấy log.

## 8. Bước 4 — Bảo toàn bằng chứng trước thao tác có tính phá hủy

Nếu an toàn, bảo toàn metadata và log trước khi xóa runner, workspace, cache hoặc artifact. Trong sự cố thật, containment khẩn cấp có thể cần ưu tiên hơn việc thu thập đầy đủ; khi đó ghi lại lý do và dữ liệu có thể bị mất.

Evidence nên thu thập:

- CI workflow/run/job logs, event payload và permission snapshot.
- Repository ID, commit SHA, PR/ref và workflow revision.
- Runner ID, group, image digest, instance ID và job assignment.
- Secret reference, secret version ID, owner và access audit.
- OIDC issuer/audience/subject metadata, principal và session ID.
- IAM role/policy snapshot và API audit event.
- Cache key, writer/reader run ID, scope và timestamp.
- Package coordinates, registry URI, artifact digest và tag history.
- Provenance/SBOM/signature/test/scan reference nếu đã tạo.
- Deployment record và runtime digest nếu có consumer.

Giữ bản export read-only trong evidence store. Ghi collector, thời điểm thu thập, checksum và access group. Không đưa token, private key hoặc secret value vào evidence register. Nếu log gốc chứa credential thật, hạn chế quyền truy cập bản gốc, tạo bản redacted để chia sẻ và thực hiện revoke/rotation theo incident procedure.

## 9. Bước 5 — Containment theo credential và control plane

Containment cần ngăn credential tiếp tục được cấp hoặc sử dụng. Xóa secret khỏi CI settings chỉ ngăn một số lần đọc trong tương lai; nó không nhất thiết thu hồi token đã phát hành hoặc session đang hoạt động.

Trình tự tham khảo trong sandbox:

1. Tạm dừng job/release queue thuộc scope nếu job có thể tiếp tục dùng credential.
2. Ngăn cấp credential/session mới từ issuer hoặc secret manager liên quan.
3. Revoke token/session/key theo cơ chế của provider.
4. Rotate credential nếu credential tĩnh cần tiếp tục sử dụng.
5. Kiểm tra access audit để xác định principal cũ còn hoạt động không.
6. Drain runner khỏi pool và cô lập instance nếu có dấu hiệu compromise.
7. Quarantine cache/artifact nếu nguồn hoặc nội dung không đáng tin.
8. Xác minh từ từng control plane rằng thao tác đã có hiệu lực.

Không dùng một thao tác chung cho mọi credential. OIDC session, PAT, registry token và signing key có cơ chế revoke khác nhau. Ghi rõ API/control plane đã sử dụng và bằng chứng xác nhận. Nếu issuer không hỗ trợ revoke session ngay, ghi thời điểm hết hạn, giảm trust policy, chặn API/resource và theo dõi principal cũ.

## 10. Bước 6 — Thực hành revoke/rotate với credential giả

Trong lab, tạo một secret reference giả hoặc credential test chỉ có quyền đọc một package mẫu. Giá trị fixture `FAKE_CI_TOKEN_DO_NOT_USE_001` không được nhập vào secret manager như một token có thể xác thực.

Thực hiện theo checklist:

- Xác nhận credential test có owner và scope hẹp.
- Ghi secret version ID hoặc test credential ID.
- Ghi job/service identity được phép đọc.
- Tạm dừng job thử nghiệm.
- Xóa/disable secret reference trong CI sandbox nếu phù hợp.
- Revoke credential test tại issuer/mock provider.
- Tạo credential mới nếu kịch bản yêu cầu tiếp tục build.
- Cập nhật secret reference và xác nhận consumer được phép mới đọc được.
- Thử credential cũ bằng mock validation endpoint hoặc provider test để xác nhận bị từ chối.
- Kiểm tra audit record của revoke và lần thử bị từ chối.

Không thử credential thật bằng cách gửi request đến production API. Nếu cần xác minh credential cũ vô hiệu, dùng issuer sandbox hoặc trạng thái revoke do provider cung cấp. Không ghi giá trị credential vào lệnh shell, process argument hoặc output.

## 11. Bước 7 — Xác minh OIDC trust và session

Nếu credential exposure liên quan workload identity, kiểm tra trust relationship chứ không chỉ secret store. Một workflow có thể không lưu token dài hạn nhưng vẫn nhận session quyền rộng nếu issuer/audience/subject condition quá lỏng.

Kiểm tra:

- Issuer có đúng CI platform/tenant được tin cậy không.
- Audience có giới hạn cho đúng resource/provider không.
- Subject có ràng buộc repository, workflow, ref và environment không.
- Pull request/fork có thể thỏa trust condition không.
- Workflow revision hoặc reusable workflow nào được phép yêu cầu token.
- Role có quyền tối thiểu và session duration phù hợp không.
- Session cũ đã hết hạn/revoke chưa và audit có API call sau thời điểm exposure không.
- Trust policy có thể được thay đổi bởi chính workflow đang dùng role không.

Thực hành trong sandbox bằng hai trường hợp: một identity từ repository/ref được phép và một identity từ repository/ref không được phép. Trường hợp đầu chỉ nhận role test với quyền đọc một resource; trường hợp thứ hai phải bị từ chối. Lưu claims đã được xác minh và audit event, không lưu token bearer.

## 12. Bước 8 — Đánh giá runner, workspace và cache

Credential có thể còn trong process memory, workspace, temporary file hoặc cache. Runner persistent có nguy cơ giữ lại dữ liệu từ job trước; runner ephemeral cũng có thể để lại volume, snapshot hoặc cache bên ngoài instance.

Kiểm tra:

- Runner ID, group, image version/digest và lifecycle.
- Job nào chạy trước/sau trên cùng runner.
- Workspace và temporary directory có thể chứa file credential không.
- Process/service có thể giữ session hoặc environment không.
- Cache key nào được restore/write và trust level của writer.
- Cache có thể chứa package archive, config hoặc credential không.
- Cleanup có chạy và được xác minh không.
- Instance, volume, snapshot và log được lưu ở đâu.

Nếu runner bị nghi compromise, drain khỏi pool; thu thập evidence cần thiết khi an toàn; revoke identity; sau đó tạo runner mới từ image đã xác minh. Không chỉ xóa workspace rồi đưa runner cũ trở lại. Cache không rõ nguồn cần quarantine/invalidate; không dùng cache đó cho clean rebuild.

## 13. Bước 9 — Xác định artifact và downstream consumer bị ảnh hưởng

Credential đọc package có thể chỉ cho phép download, nhưng credential publish hoặc deploy có thể làm thay đổi artifact và môi trường. Đánh giá đúng quyền giúp tránh bỏ sót hoặc mở rộng scope không cần thiết.

Thu thập:

- Artifact/package ID, name, version, digest và registry namespace.
- Producer run/job ID, commit SHA và workflow revision.
- Push/pull/delete/overwrite/retag events và principal.
- SBOM, provenance, signature và scan evidence.
- Downstream workflow/service đã tải digest.
- Deployment ID, environment, resource và runtime digest.
- Artifact/cache có được copy sang mirror hoặc store khác không.

Nếu credential chỉ có quyền đọc, xác định package nào có thể bị truy cập và liệu dữ liệu đó có nhạy cảm. Nếu credential có quyền ghi, kiểm tra package/tag/digest có bị thay đổi. Nếu deploy role có quyền cập nhật resource, đối chiếu cloud/Kubernetes audit với deployment record.

Không dùng tên tag làm bằng chứng nội dung. Ghi digest. Nếu artifact nghi vấn, quarantine theo digest và kiểm tra các consumer đã tải hoặc triển khai.

## 14. Bước 10 — Tạo kế hoạch clean rebuild

Trước khi build lại, xác định các đầu vào phải thay thế hoặc xác minh. Clean rebuild không nên sử dụng runner, workspace, cache hoặc workflow revision đang nằm trong scope nghi vấn.

Checklist đầu vào:

- Source repository và commit SHA đã được review.
- Workflow/action/reusable workflow đã pin và xác minh.
- Runner image mới có digest và baseline được phê duyệt.
- Toolchain/compiler/package manager có version và checksum/chữ ký.
- Dependency lockfile đã review; registry/namespace được allowlist.
- Cache cũ đã invalidate hoặc được chứng minh tin cậy.
- Build job không có signing key hoặc production deploy credential.
- Network egress giới hạn theo dependency/build service cần thiết.
- Artifact store đích có access control và digest immutability.
- Build record sẽ ghi source, workflow, builder, materials và output digest.

Nếu root cause chưa được xác định hoàn toàn, ghi giả thuyết còn mở và lý do các đầu vào của rebuild vẫn được tin cậy. Không dùng từ “clean” nếu chưa có evidence về nguồn image, provisioning và quyền runner.

## 15. Bước 11 — Tái tạo runner từ image sạch

Thực hiện trên sandbox runner pool:

1. Drain runner cũ và ghi runner ID/job liên quan.
2. Giữ log/snapshot cần thiết theo quy trình evidence.
3. Revoke registration/instance identity cũ nếu có nguy cơ.
4. Provision instance mới từ image digest đã được xác minh.
5. Cài runner agent và toolchain từ nguồn được phê duyệt.
6. Áp dụng user không đặc quyền, filesystem/workspace riêng và network egress giới hạn.
7. Cấu hình cleanup, ephemeral lifecycle và cache namespace riêng.
8. Cấp identity ngắn hạn chỉ có quyền cần thiết cho job test.
9. Chạy health/configuration test không có secret.
10. Chạy build fixture không publish/deploy và kiểm tra log/audit.

Không tái sử dụng snapshot của runner bị nghi compromise bằng cách đổi hostname hoặc registration token. Nếu runner image dùng chung, kiểm tra pipeline tạo image và các dependency của image. Ghi image digest, provisioning record, agent version và test result vào recovery record.

## 16. Bước 12 — Build lại artifact và tạo evidence mới

Build từ source revision và môi trường đã xác minh. Không dùng artifact cũ làm đầu vào nếu nó nằm trong scope nghi vấn.

Build record cần ghi:

- Repository ID và commit SHA.
- Workflow revision, run ID, attempt và job ID.
- Runner image digest và builder identity.
- Toolchain versions/digests và build flags.
- Lockfile digest, package coordinates và registry source.
- Cache được dùng hoặc xác nhận không dùng cache.
- Artifact type, size và digest sau đóng gói.
- SBOM, provenance, test/scan report và signature reference.
- Thời gian build và người/identity khởi chạy.

Artifact mới là đối tượng mới. Không ghi đè digest cũ hoặc tái sử dụng tag mà không lưu lịch sử. Nếu build output khác artifact cũ, giải thích khác biệt bằng toolchain, dependency, timestamp hoặc remediation; điều tra nếu khác biệt không giải thích được.

## 17. Bước 13 — Xác minh security gates trước promotion

Chạy lại các gate bắt buộc trên source snapshot hoặc artifact mới. Report cũ không tự động áp dụng cho digest mới.

| Gate | Cách kiểm tra | Bằng chứng mong đợi |
|---|---|---|
| Unit/integration test | Chạy test trên revision mới | Test suite revision, run ID, result |
| SAST | Quét source commit đã duyệt | Commit SHA, scanner/rule version, findings |
| SCA | Quét lockfile/SBOM | Package identity, database timestamp, policy result |
| Secret scan | Quét source và artifact metadata | Report không chứa secret value |
| Image scan | Quét image digest mới | Digest, scanner version, result |
| Provenance | Verify source, builder và invocation | Attestation subject/source/builder claims |
| Signature | Verify signer/issuer và subject digest | Signature result và signer identity |
| Approval | Kiểm tra environment/release approval | Approver, digest và target environment |
| Deployment policy | Kiểm tra identity/resource scope | Policy result, denied test và audit |

Gate phải fail-closed khi thiếu evidence, digest mismatch, scanner error hoặc approval không đúng. Không dùng `continue-on-error` để biến lỗi scanner thành pass. Ghi rõ `passed`, `failed`, `error`, `not_run` hoặc `stale`.

## 18. Bước 14 — Khôi phục theo từng giai đoạn

Không mở lại toàn bộ release/deploy cùng lúc. Dùng các giai đoạn có tiêu chí vào/ra:

| Giai đoạn | Hoạt động | Điều kiện chuyển tiếp |
|---|---|---|
| Contained | Job/release bị ảnh hưởng đã dừng; credential/session bị xử lý | Audit xác nhận không còn hoạt động nguy hiểm trong scope |
| Clean validation | Runner mới chạy lint/test/scan không có secret phát hành | Image, source, workflow và toolchain được xác minh |
| Trusted build | Build artifact mới từ commit đã duyệt | Digest, build record và provenance được tạo |
| Quarantine publish | Lưu artifact mới ở namespace chưa promote | Signature, SBOM và gates đạt |
| Staging | Deploy bằng staging identity riêng | Health, runtime digest và audit khớp |
| Canary production | Mở phạm vi nhỏ sau approval độc lập | Monitoring không phát hiện bất thường |
| Full restoration | Mở lại release/deploy theo policy | IC và service owner xác nhận tiêu chí phục hồi |

Nếu một giai đoạn phát hiện credential cũ còn hoạt động, runner drift, digest mismatch hoặc gate error, dừng mở rộng và quay lại containment. Freeze chỉ được gỡ bởi principal có thẩm quyền và trong đúng scope được phê duyệt.

## 19. Bước 15 — Theo dõi sau phục hồi

Sau khi mở lại, tăng cường monitoring trong khoảng thời gian được IC/security owner xác định theo rủi ro.

Theo dõi:

- Access từ principal/token cũ hoặc session bất thường.
- OIDC exchange từ repository/ref/workflow ngoài trust policy.
- Secret manager access không phù hợp với job/service.
- Runner image drift, runner registration mới hoặc cleanup failure.
- Cache writer/reader bất thường hoặc cache restore ngoài trust level.
- Registry push/overwrite/delete/retag từ principal lạ.
- Artifact digest không khớp provenance, signature hoặc deployment record.
- Security gate bị skip, timeout hoặc dùng database quá cũ.
- Deployment ngoài release record hoặc environment approval.
- Alert về service health, error rate và runtime behavior.

Ghi owner theo dõi, dashboard/query reference, alert route và điều kiện kết thúc heightened monitoring. Nếu phát hiện tái diễn, mở incident hoặc kích hoạt containment theo runbook; không chờ hết thời gian monitoring.

## 20. Bài tập tabletop theo inject

Người điều phối đọc lần lượt các inject sau. Nhóm có thời gian ngắn để thống nhất quyết định, owner và evidence cần thu thập. Không thực hiện thay đổi trên production.

| Inject | Thông tin mới | Câu hỏi cho nhóm |
|---|---|---|
| I-01 | Secret scanner tìm thấy fixture trong CI log | Ai là IC? Dữ liệu nào cần bảo toàn? |
| I-02 | Job có quyền đọc package registry sandbox | Credential scope là gì? Có cần revoke không? |
| I-03 | Runner là persistent và đã chạy job PR trước đó | Có cần drain/cô lập? Evidence nào cần giữ? |
| I-04 | Cache được tạo bởi job PR và restore trong release job | Cache có còn đáng tin? Artifact nào bị ảnh hưởng? |
| I-05 | Registry audit cho thấy image digest đã được upload | Digest và downstream consumer nào cần truy vết? |
| I-06 | OIDC role trust chỉ kiểm tra organization | Điều kiện subject/ref/environment nào cần thêm? |
| I-07 | Credential cũ bị xóa khỏi CI nhưng session còn hiệu lực | Ai revoke session tại issuer và xác minh bằng gì? |
| I-08 | Runner mới đã tạo nhưng dùng lại cache cũ | Clean rebuild có thực sự sạch không? |
| I-09 | Scan report mới không tham chiếu artifact digest | Có được promotion không? |
| I-10 | Staging deploy đạt health check, production approval chưa có | Có được gỡ freeze production không? |

Với mỗi inject, ghi quyết định, owner, deadline, evidence và điều kiện chuyển trạng thái. Người điều phối không nên cung cấp câu trả lời ngay; yêu cầu nhóm giải thích dựa trên policy và dữ liệu.

## 21. Worksheet — Credential inventory

Điền một dòng cho mỗi credential hoặc identity liên quan. Không ghi giá trị secret.

| ID | Credential reference | Type | Issuer/owner | Scope | Consumers | Expiry/session | Exposure state | Action/evidence |
|---|---|---|---|---|---|---|---|---|
| C-01 | `secret://sandbox/package-read-token` | Registry read | Registry owner | Sandbox package namespace | Build job | Theo provider test | Fixture found in log | Revoke/verify test result |
| C-02 | `oidc://sandbox/release-role` | OIDC role | IAM owner | Sandbox release resource | Release workflow | Session-limited | Unknown | Review claims/audit |
| C-03 | `signer://sandbox/test-signer` | Signing identity | Signing owner | Test artifact namespace | Sign job | Theo policy lab | Not exposed | Verify isolation |

Thêm trạng thái `confirmed`, `suspected`, `unknown` hoặc `ruled_out`. Nếu một credential không tồn tại trong lab, ghi `not_present` thay vì tạo credential mới chỉ để điền bảng.

## 22. Worksheet — Incident timeline và evidence register

| Event ID | Event time | Source | Object ID | Mô tả | Confidence | Evidence ID |
|---|---|---|---|---|---|---|
| EV-01 | <RFC3339> | CI platform | `RUN-SANDBOX-1042` | Run phát hiện fixture | Confirmed | E-001 |
| EV-02 | <RFC3339> | Secret audit | <secret-version-id> | Job đọc secret reference | Unknown | E-002 |
| EV-03 | <RFC3339> | Runner audit | `runner-lab-07` | Runner thực thi job | Confirmed | E-003 |
| EV-04 | <RFC3339> | Registry audit | <artifact-digest> | Artifact upload | Confirmed | E-004 |
| EV-05 | <RFC3339> | IAM audit | <session-id> | Session issuance/revocation | Pending | E-005 |

Đây là dữ liệu minh họa. Khi thực hành, thay bằng timestamp và ID từ sandbox. Evidence register cần thêm collector, collection time, storage reference, checksum, classification và access owner. Không điền giá trị đoán vào cột event time hoặc object ID.

## 23. Worksheet — Containment decision log

| Decision ID | Quyết định | Scope | Người quyết định | Owner thực hiện | Verification |
|---|---|---|---|---|---|
| D-01 | Pause release queue | Repository sandbox | IC | CI owner | CI admin audit |
| D-02 | Revoke test credential | Package read identity | IAM owner | IAM owner | Provider revoke record + denied test |
| D-03 | Drain runner | `sandbox-release` | IC/runner owner | Runner owner | Runner state/assignment audit |
| D-04 | Quarantine artifact | Digest trong sandbox | Registry owner | Registry owner | Promotion denied test |

Mỗi decision cần có rationale, evidence, risk còn lại và thời điểm review. Nếu một quyết định bị thay đổi, tạo decision record mới liên kết record cũ; không xóa lịch sử.

## 24. Worksheet — Clean rebuild record

| Trường | Giá trị cần ghi |
|---|---|
| Incident ID | `INC-LAB-013` |
| Repository/commit SHA | Full immutable SHA đã review |
| Workflow revision | Commit SHA của workflow và reusable workflow |
| Runner image | Version và digest đã xác minh |
| Toolchain | Tên, version, digest/checksum |
| Dependency | Lockfile digest, package coordinates, registry source |
| Cache | Invalidated hoặc evidence xác minh writer/integrity |
| Build run/job | Run ID, attempt, job ID |
| Builder identity | Principal/service identity |
| Artifact | Type, size, digest |
| SBOM/provenance | Reference và subject digest |
| Security gates | Tool/rule/database version và status |
| Signature | Signer identity, issuer và verify result |
| Approval | Approver, digest, environment và timestamp |

Không đánh dấu clean rebuild hoàn tất khi thiếu source SHA, runner image digest hoặc artifact digest. Nếu một trường không áp dụng, ghi lý do và approver.

## 25. Mẫu recovery decision

```yaml
incident_id: INC-LAB-013
recovery:
  repository: acme-lab/payments-api
  source_commit: <REVIEWED_FULL_COMMIT_SHA>
  workflow_revision: <REVIEWED_WORKFLOW_SHA>
  runner_image_digest: sha256:<LAB_RUNNER_IMAGE_DIGEST>
  credential_rotation_ref: <SANDBOX_PROVIDER_EVENT>
  old_credential_state: revoked_or_not_applicable
  artifact_digest: sha256:<NEW_ARTIFACT_DIGEST>
  provenance_ref: <VERIFIED_ATTESTATION_REF>
  sbom_ref: <SBOM_REF>
  required_gates:
    tests: passed
    sast: passed
    sca: passed
    image_scan: passed
    provenance: verified
    signature: verified
  deployment:
    environment: staging
    approval_ref: <APPROVAL_RECORD>
    runtime_digest: sha256:<DEPLOYED_DIGEST>
decision:
  state: staged_restore_allowed
  approved_by: <AUTHORIZED_LAB_APPROVER>
  decided_at: <RFC3339_TIMESTAMP>
  monitoring_owner: <ON_CALL_OWNER>
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Schema chỉ minh họa; hệ thống thực tế cần validate theo schema nội bộ. Không lưu credential value. `old_credential_state` cần dựa trên kết quả issuer/provider hoặc ghi `unknown`; không mặc định revoked chỉ vì secret reference đã bị xóa.

## 26. Tiêu chí đánh giá bài diễn tập

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Điều phối | Có IC, owner và escalation rõ | Không ai chịu trách nhiệm quyết định |
| Credential assessment | Phân biệt exposure, validity, scope và usage | Chỉ ghi “secret bị lộ” mà không xác định quyền |
| Evidence | Có log/reference, timestamp, collector và checksum | Chỉ có ảnh chụp màn hình hoặc chat |
| Containment | Revoke/freeze/isolate được xác minh từ control plane | Chỉ gửi yêu cầu hoặc xóa secret trong CI |
| Runner/cache | Đánh giá persistence, writer/reader và nguồn image | Dùng lại runner/cache không rõ nguồn |
| Artifact | Truy vết digest và consumer | Chỉ dựa vào tag hoặc artifact name |
| Clean rebuild | Source, workflow, runner, toolchain và dependency được xác minh | Build trên môi trường cũ hoặc đầu vào không rõ |
| Security gates | Report mới gắn đúng digest và policy context | Dùng report cũ hoặc bỏ qua scanner error |
| Recovery | Mở theo giai đoạn và có approval | Gỡ freeze toàn bộ sau một lần build pass |
| Handoff | Có summary, decisions, actions và next checkpoint | Người trực mới phải tự suy luận trạng thái |

Nhóm có thể chấm mỗi tiêu chí `0 = chưa có`, `1 = một phần`, `2 = đạt`. Ghi rõ evidence cho điểm 2. Tổng điểm dùng để theo dõi cải thiện qua các lần diễn tập, không thay thế severity hoặc risk assessment chính thức.

## 27. Những lỗi thường gặp trong diễn tập lộ credential

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ xóa secret khỏi CI | Token/session đã cấp có thể còn hoạt động | Revoke tại issuer/provider và kiểm tra audit |
| Không xác định scope | Bỏ sót registry, cloud role hoặc consumer | Lập credential inventory và blast-radius map |
| Rotate mà không lưu evidence | Khó xác định thời điểm và credential nào bị ảnh hưởng | Ghi key/version/session ID và provider event |
| Log raw environment để điều tra | Tạo thêm nơi rò rỉ secret | Thu thập metadata có kiểm soát, không in secret |
| Chỉ xóa workspace | Runner persistence hoặc cache vẫn tồn tại | Drain/cô lập và tái tạo runner sạch |
| Dùng lại cache cũ | Có thể đưa dữ liệu đầu độc vào clean build | Invalidate/quarantine cache không rõ nguồn |
| Chỉ đổi tag artifact | Digest cũ có thể vẫn được consumer sử dụng | Quarantine digest và truy vết deployment |
| Rebuild từ cùng runner | Không loại bỏ được builder compromise | Tạo runner image sạch và xác minh toolchain |
| Dùng scan report cũ | Evidence không mô tả artifact mới | Chạy lại gate trên đúng digest |
| Gỡ freeze khi alert biến mất | Persistence hoặc credential cũ có thể còn | Dùng recovery criteria và approval |
| Không có handoff | Ca sau lặp thao tác hoặc mở sai quyền | Dùng handoff record và next action owner |

## 28. Checklist hoàn thành bài thực hành

- [ ] Scope sandbox và quy tắc dùng credential giả đã được xác nhận.
- [ ] Incident ID, IC, technical lead và workstream owners được chỉ định.
- [ ] Credential inventory ghi loại, issuer, owner, scope, expiry và consumers.
- [ ] Exposure, credential validity và access activity được đánh giá riêng.
- [ ] CI run/job, workflow revision, commit SHA và runner ID được ghi.
- [ ] Secret manager/IAM/OIDC audit được kiểm tra theo quyền được phép.
- [ ] Evidence được bảo toàn với source, timestamp, collector và checksum.
- [ ] Release queue/job liên quan được pause và hiệu lực được xác minh.
- [ ] Credential/session test được revoke tại issuer/mock provider.
- [ ] Runner được drain/cô lập khi cần; runner mới được tạo từ image sạch.
- [ ] Cache không rõ nguồn được invalidate/quarantine.
- [ ] Artifact digest và downstream consumer được xác định.
- [ ] Source/workflow/toolchain/dependency được xác minh trước rebuild.
- [ ] Artifact mới có digest, SBOM và provenance.
- [ ] Test/scan/signature/approval evidence gắn đúng artifact digest.
- [ ] Staging được phục hồi trước; production chỉ mở sau approval riêng.
- [ ] Monitoring tăng cường có owner và điều kiện kết thúc.
- [ ] Decision log, action tracker và on-call handoff được cập nhật.
- [ ] Không có secret thật trong fixture, log chia sẻ hoặc tài liệu lab.

## 29. Kết luận thực hành

Diễn tập lộ credential cần kiểm tra toàn bộ chuỗi phản ứng: phát hiện, phân loại quyền, bảo toàn evidence, containment, revoke/rotate, cô lập runner/cache, truy vết artifact, clean rebuild và staged recovery. Hãy xác minh credential tại issuer thay vì chỉ xóa secret reference; xác định runner và cache có thể giữ dữ liệu; dùng source, workflow, toolchain và dependency đã được xác minh để tạo artifact mới; rồi chạy lại các security gate trên đúng digest.

Kết quả tốt không được đo bằng tốc độ bật lại pipeline. Nó được đo bằng khả năng chứng minh credential cũ không còn được chấp nhận, phạm vi ảnh hưởng đã được đánh giá, artifact mới có nguồn gốc xác minh được và deployment chỉ được mở lại theo quyền cùng approval phù hợp. Incident record, evidence register và handoff rõ ràng giúp nhóm duy trì trạng thái an toàn qua nhiều nhóm và ca trực.
