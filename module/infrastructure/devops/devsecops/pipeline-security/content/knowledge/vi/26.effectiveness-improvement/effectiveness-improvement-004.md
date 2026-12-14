# Cân bằng tốc độ phản hồi với kiểm tra sâu theo mức rủi ro

Pipeline bảo mật có hai yêu cầu thường bị xem là đối lập: developer cần phản hồi nhanh để sửa lỗi khi thay đổi còn nhỏ, trong khi tổ chức cần kiểm tra đủ sâu trước khi artifact được ký, phát hành hoặc triển khai vào môi trường quan trọng. Nếu chạy toàn bộ bộ kiểm tra nặng trên mọi commit, thời gian chờ tăng, chi phí runner lớn và nhóm có thể tìm cách bỏ qua gate. Nếu chỉ chạy các kiểm tra nhanh, lỗ hổng trong dependency, cấu hình workflow, provenance hoặc quyền triển khai có thể đi tới production.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cách tiếp cận phù hợp là áp dụng mức kiểm tra theo rủi ro nhưng vẫn giữ baseline bắt buộc cho mọi thay đổi. Mọi thay đổi cần được kiểm tra nhanh những điều kiện nền tảng như tính hợp lệ của workflow, secret lộ, policy cơ bản và kiểm thử liên quan. Những thay đổi có quyền cao, ảnh hưởng rộng, dependency nhạy cảm, thay đổi trust boundary hoặc hướng tới release production cần thêm kiểm tra sâu, review độc lập và bằng chứng gắn với artifact cuối. Mức rủi ro quyết định độ sâu và thời điểm kiểm tra; nó không tự động miễn trừ một control bắt buộc.

## 1. Vì sao cần phân tầng kiểm tra?

Không phải mọi thay đổi đều có cùng khả năng gây tác động:

- Sửa văn bản trong tài liệu không có quyền build hoặc deploy thường có phạm vi thấp.
- Cập nhật thư viện xử lý dữ liệu đầu vào có thể làm thay đổi hành vi runtime và dependency tree.
- Sửa workflow có thể thay đổi trigger, permission, runner, secret exposure hoặc đường phát hành.
- Thay đổi OIDC trust policy có thể cấp quyền cloud cho principal mới.
- Sửa build script hoặc container base image có thể ảnh hưởng mọi artifact được tạo sau đó.
- Thay đổi signing hoặc deployment workflow có thể tác động trực tiếp tới tính xác thực của release và production.

Chạy cùng một bộ kiểm tra sâu trên mọi thay đổi gây lãng phí; chạy cùng một bộ kiểm tra tối thiểu cho mọi thay đổi lại bỏ qua khác biệt về rủi ro. Cần phân tầng kiểm tra để developer nhận phản hồi nhanh ở đầu vòng đời và hệ thống vẫn có đủ bằng chứng trước hành động đặc quyền.

## 2. Phân biệt tốc độ phản hồi và mức bảo đảm

Hai khái niệm này cần được đo riêng:

- **Tốc độ phản hồi:** thời gian từ khi thay đổi được gửi tới khi người tạo thay đổi nhận được kết quả có thể hành động.
- **Mức bảo đảm:** độ tin cậy rằng các rủi ro liên quan đã được kiểm tra và các điều kiện phát hành đã được đáp ứng.

Một kết quả nhanh không nhất thiết có mức bảo đảm cao. Ví dụ, secret scan nhanh có thể phát hiện credential lộ trong diff nhưng không chứng minh image cuối không có lỗ hổng. Một bộ kiểm tra sâu có thể mất nhiều thời gian hơn nhưng cần thiết trước khi ký hoặc triển khai.

Không nên tối ưu thời gian pipeline bằng cách làm giảm điều kiện bảo mật ở release gate. Tối ưu bằng cách chạy song song, chọn test theo tác động, cache có xác minh, cung cấp kết quả sớm và chỉ chạy lại phần thực sự bị ảnh hưởng. Các control bắt buộc vẫn phải được thực thi trước điểm chuyển giao mà chúng bảo vệ.

## 3. Thiết kế baseline bắt buộc cho mọi thay đổi

Mọi thay đổi trong release path cần qua một baseline thống nhất, bất kể risk score thấp hay cao. Baseline thường bao gồm:

- Xác thực repository, actor, event và ref.
- Kiểm tra quyền workflow và phát hiện permission tăng bất thường.
- Kiểm tra secret lộ trong diff hoặc file được thay đổi.
- Kiểm tra cấu hình workflow/action theo policy nền tảng.
- Chạy unit test, lint hoặc test nhanh phù hợp với phần code bị ảnh hưởng.
- Kiểm tra dependency manifest/lockfile và policy package cơ bản.
- Kiểm tra không có đường bypass gate hoặc cấp credential đặc quyền ngoài policy.
- Ghi nhận commit, workflow revision, run ID và kết quả.

Baseline cần đủ nhanh để chạy thường xuyên và đủ đáng tin để chặn các lỗi phổ biến. Không dùng risk score thấp để bỏ qua kiểm tra secret, xác thực nguồn, policy permission hoặc các điều kiện nền tảng khác đã được xác định là bắt buộc.

## 4. Xác định mức rủi ro của thay đổi

Đánh giá rủi ro dựa trên tác động có thể xảy ra nếu thay đổi sai hoặc bị khai thác. Các chiều thường dùng:

| Chiều đánh giá | Câu hỏi | Ví dụ làm tăng rủi ro |
|---|---|---|
| Criticality của service | Service ảnh hưởng tới dữ liệu hoặc hoạt động nào? | Payment, identity, control plane, production |
| Quyền của pipeline | Job có thể làm gì? | Sign, publish, đọc secret, deploy, sửa IAM |
| Phạm vi thay đổi | Bao nhiêu thành phần bị tác động? | Shared library, base image, reusable workflow |
| Trust boundary | Thay đổi có mở rộng ai được tin cậy không? | OIDC subject, branch protection, runner pool |
| Exposure | Thành phần có nhận input từ bên ngoài không? | Pull request, webhook, package public |
| Dependency risk | Có thêm hoặc nâng dependency nhạy cảm không? | Parser, crypto, auth, build plugin |
| Novelty | Công nghệ hoặc đường thực thi có mới không? | Toolchain mới, script tự động mới |
| Blast radius | Lỗi có thể lan tới đâu? | Shared runner, organization workflow, global registry |
| Reversibility | Có thể khôi phục an toàn không? | IAM, database migration, signing trust |
| Evidence confidence | Nguồn và kết quả có đáng tin không? | Lockfile thiếu, provenance không đầy đủ |

Không đánh giá chỉ dựa trên số dòng diff. Một thay đổi một dòng trong trust policy có thể mở quyền cho toàn bộ repository; một thay đổi lớn trong tài liệu có thể không tác động runtime.

## 5. Phân loại rủi ro theo thay đổi và theo target

Một thay đổi có thể ít rủi ro trong môi trường thử nghiệm nhưng rủi ro cao khi được dùng để phát hành production. Nên kết hợp:

1. **Change risk:** mức rủi ro do code, dependency, workflow, config hoặc infrastructure thay đổi.
2. **Pipeline privilege:** quyền mà job thực thi thay đổi có thể nhận.
3. **Target criticality:** mức độ quan trọng của environment hoặc resource đích.
4. **Artifact assurance:** độ tin cậy của source, builder, provenance và scan evidence.

Ví dụ, sửa một manifest có thể là thay đổi nhỏ, nhưng nếu manifest điều khiển production cluster thì target criticality và quyền deploy khiến bước triển khai cần kiểm tra sâu. Tương tự, cập nhật một action dùng chung có thể tác động nhiều repository dù diff rất nhỏ.

Phân loại nên được tính tự động từ metadata có thể xác minh, sau đó cho phép security owner điều chỉnh có lý do. Không để contributor tự khai risk thấp để rút ngắn pipeline.

## 6. Mô hình các tầng kiểm tra

Có thể dùng ba tầng thực thi:

| Tầng | Thời điểm | Mục tiêu | Ví dụ kiểm tra |
|---|---|---|---|
| Fast feedback | Khi mở/cập nhật pull request hoặc commit | Phát hiện lỗi sớm, chi phí thấp | Secret scan diff, lint, unit test, workflow policy, dependency diff |
| Risk-based deep checks | Khi thay đổi thuộc nhóm rủi ro cao hoặc trước merge/release | Đánh giá sâu tác động và trust boundary | SAST, SCA đầy đủ, IaC scan, container scan, fuzz/security test, review chuyên môn |
| Release/deployment assurance | Trước ký, promote hoặc deploy | Xác minh artifact và quyền thực thi | Provenance, signature, SBOM, scan theo digest, approval, target policy |

Tầng sâu có thể chạy song song với review hoặc build, nhưng release gate chỉ được mở khi mọi control bắt buộc của target đã có kết quả hợp lệ. Một test sâu hoàn tất sau khi production deploy không thể được tính là gate trước deploy.

## 7. Quy tắc chọn test theo rủi ro

Ánh xạ thay đổi tới nhóm test phù hợp:

- Code xử lý input không tin cậy: SAST, fuzzing hoặc security test tập trung vào parser/validation.
- Dependency mới hoặc nâng version: SCA, license, malware/package integrity và kiểm tra nguồn.
- Container base image: image scan, package inventory, runtime configuration và provenance.
- IaC/network/IAM: IaC policy scan, plan review, privilege diff và kiểm tra drift.
- Workflow/runner: workflow lint, permission diff, action pinning, trigger/runner isolation và negative test.
- Secret/identity/federation: secret scan, trust policy validation, audience/subject test và audit.
- Signing/provenance: signer policy, key access, attestation verification và transparency evidence.
- Deployment logic: approval binding, target allowlist, stale-run/concurrency test và rollback validation.

Test selection cần có rule version và giải thích được vì sao test được chạy hoặc không áp dụng. Nếu hệ thống không xác định được loại thay đổi hoặc thiếu metadata quan trọng, nâng mức kiểm tra hoặc yêu cầu review; không mặc định rủi ro thấp.

## 8. Những thay đổi luôn cần kiểm tra sâu

Một số thay đổi nên tự động kích hoạt deep checks vì ảnh hưởng tới ranh giới tin cậy hoặc quyền:

- Thay đổi workflow trigger, permission, environment hoặc reusable workflow.
- Thay đổi runner image, runner pool, network egress hoặc isolation.
- Thay đổi OIDC issuer, audience, subject, trust policy hoặc role binding.
- Thêm/sửa secret, signing key, deploy key hoặc service account.
- Thay đổi build script, compiler, package manager hoặc base image.
- Thay đổi dependency nhạy cảm hoặc dependency có lifecycle script.
- Thay đổi registry, artifact promotion, signing hoặc provenance verifier.
- Thay đổi security gate, exception rule hoặc cơ chế bypass.
- Thay đổi production deployment, migration, IAM hoặc infrastructure policy.

Không cho phép contributor đánh dấu một thay đổi như vậy là low-risk chỉ vì số dòng diff nhỏ hoặc test nhanh đã xanh.

## 9. Định nghĩa SLA cho phản hồi nhanh và kiểm tra sâu

Đặt mục tiêu thời gian theo loại feedback và mức rủi ro, dựa trên năng lực thực tế của runner và dịch vụ:

| Loại feedback | Mục tiêu vận hành | Hành động khi vượt mục tiêu |
|---|---|---|
| Kết quả nhanh tại pull request | Trả sớm để developer sửa lỗi | Tối ưu queue, parallelism, cache và phạm vi test |
| Deep check cho thay đổi rủi ro cao | Hoàn thành trước merge/release theo policy | Giữ gate đóng, ưu tiên tài nguyên và thông báo owner |
| Release assurance | Hoàn tất trước ký/promote/deploy | Không cấp credential hoặc không chuyển stage |
| Evidence/attestation verification | Kiểm tra tại mỗi lần promote/deploy | Từ chối nếu thiếu hoặc hết hiệu lực |

Không dùng timeout để tự động coi test là pass. Nếu dịch vụ scanner hoặc verifier không khả dụng, áp dụng fail-closed cho control bắt buộc; nếu policy cho phép fallback, fallback phải được xác định trước, có giới hạn và audit.

## 10. Trả kết quả từng phần để developer không phải chờ tất cả

Một pipeline có thể công bố kết quả theo giai đoạn:

1. Xác thực request và trả lỗi cấu hình workflow sớm.
2. Chạy lint, secret scan diff và unit test song song.
3. Phân loại risk và xác định deep checks cần thiết.
4. Chạy deep checks song song với review hoặc build khi an toàn.
5. Tổng hợp kết quả theo commit/run và policy version.
6. Chỉ mở merge/release gate khi tất cả yêu cầu bắt buộc đạt.

Kết quả nhanh có thể giúp developer sửa ngay trong khi kiểm tra sâu vẫn chạy. UI cần phân biệt rõ “feedback tạm thời”, “deep check pending”, “gate passed” và “release authorized”. Không hiển thị toàn bộ pipeline là green khi mới chỉ hoàn tất tầng nhanh.

## 11. Song song hóa mà vẫn giữ đúng ngữ nghĩa

Có thể chạy đồng thời các bước độc lập:

- Lint và unit test.
- Secret scan và workflow static analysis.
- SCA và license check.
- IaC scan và configuration policy.
- Build metadata validation và source review.

Không chạy song song theo cách làm mất ranh giới:

- Không cấp production credential cho job deep scan chạy trên pull request không tin cậy.
- Không cho test job dùng chung writable cache với release job nếu cache có thể bị đầu vào không tin cậy sửa.
- Không cho job ký chạy trước khi artifact digest và provenance được xác minh.
- Không để job deploy tự chạy khi security gate còn pending.

Định nghĩa dependency giữa job rõ ràng. Một stage có thể chạy song song nhưng stage đặc quyền phải chờ các điều kiện bảo mật có liên quan hoàn tất.

## 12. Tái sử dụng kết quả và cache một cách an toàn

Cache có thể giảm thời gian kiểm tra nhưng dễ tạo kết quả sai nếu khóa cache không phản ánh đầy đủ đầu vào.

Chỉ tái sử dụng kết quả khi có thể chứng minh:

- Source commit hoặc tập file được phân tích không đổi.
- Dependency lockfile/materials digest không đổi.
- Tool, rule set và policy version giống nhau hoặc tương thích.
- Artifact digest được kiểm tra là cùng một digest.
- Kết quả chưa hết freshness window và chưa có advisory mới cần đánh giá lại.
- Cache provenance và integrity được bảo vệ.

Không dùng cache do pull request không tin cậy ghi để quyết định release production. Không tái sử dụng scan result của image tag mutable hoặc artifact trung gian cho digest cuối. Khi đầu vào thay đổi, invalidation phải xảy ra tự động.

## 13. Kiểm soát false positive và finding cần triage

Deep scan có thể tạo finding cần phân tích. Để giữ phản hồi hữu ích:

- Phân biệt finding mới, finding đã biết và finding đã được chấp nhận có thời hạn.
- Ưu tiên theo exploitability, reachability, privilege và asset criticality.
- Gắn finding với file, dependency, artifact digest và owner.
- Cho phép developer xem remediation guidance sớm.
- Yêu cầu security review cho suppression hoặc exception có phạm vi rộng.
- Giữ nguyên evidence gốc và lịch sử thay đổi policy.

Không hạ severity tự động chỉ để giảm thời gian pipeline. Suppression phải có lý do, owner, expiry và điều kiện xem xét lại. Finding chưa triage không tự động được coi là false positive.

## 14. Không để fast lane trở thành đường bypass

Fast lane là tập hợp kiểm tra nhanh, không phải luồng phát hành ít bảo mật. Các nguyên tắc:

- Fast lane chỉ có thể rút ngắn feedback, không được bỏ control bắt buộc trước release.
- Fast lane không nhận quyền ký, publish production hoặc deploy nếu chưa đáp ứng release policy.
- Contributor không thể chọn fast lane bằng input không được xác minh.
- Thay đổi trust boundary, permission, runner hoặc deployment tự động chuyển sang deep path.
- Nếu risk classification không rõ, chọn mức kiểm tra cao hơn hoặc yêu cầu review.
- Mọi override phải có identity, lý do, expiry và audit; không dùng cờ skip vô thời hạn.

Một pull request có thể merge sau các điều kiện merge policy đã đạt, nhưng release pipeline vẫn phải chạy các kiểm tra bắt buộc cho artifact và target. Việc merge không đồng nghĩa artifact đã được phép triển khai.

## 15. Release gate phải dựa trên artifact cuối

Trước khi promote hoặc deploy, cần xác minh:

- Artifact digest cuối và registry location.
- Provenance subject trùng digest.
- Builder/workflow/source/ref/run/attempt nằm trong trust policy.
- Signature và signer identity hợp lệ.
- SBOM và scan result tham chiếu đúng digest.
- Policy version còn hiệu lực.
- Approval gắn với digest, environment và change scope.
- Deployment identity có quyền tối thiểu cho target.
- Không có finding hoặc incident block theo policy.

Nếu build, signing, repack hoặc promotion làm digest thay đổi, evidence cần được tạo/xác minh lại theo quy trình. Không lấy kết quả fast scan của source hoặc intermediate artifact làm bằng chứng duy nhất cho artifact production.

## 16. Ví dụ luồng phản hồi theo mức rủi ro

~~~mermaid
flowchart TD
    A["Thay đổi được gửi"] --> B["Xác thực source, actor và trigger"]
    B --> C["Baseline nhanh bắt buộc"]
    C --> D{"Baseline đạt?"}
    D -- "Không" --> X["Block và trả feedback sớm"]
    D -- "Có" --> E["Phân loại rủi ro"]
    E --> F{"Có yếu tố rủi ro cao?"}
    F -- "Có" --> G["Deep checks và review chuyên môn"]
    F -- "Không" --> H["Kiểm tra bổ sung theo policy"]
    G --> I["Tổng hợp evidence"]
    H --> I
    I --> J{"Release conditions đạt?"}
    J -- "Không" --> K["Giữ gate đóng, remediation/exception"]
    J -- "Có" --> L["Xác minh digest, provenance và approval"]
    L --> M["Cấp quyền ngắn hạn và deploy theo policy"]
~~~

Sơ đồ mô tả nguyên tắc. Tập deep check cụ thể được xác định bởi risk policy; mọi release condition bắt buộc vẫn phải đạt trước khi cấp quyền triển khai.

## 17. Ví dụ ma trận chọn mức kiểm tra

| Thay đổi | Fast feedback | Deep checks | Release assurance |
|---|---|---|---|
| Sửa tài liệu không chạy trong pipeline | Lint/format và policy baseline | Theo scope, thường không cần scan runtime | Không áp dụng nếu không tạo artifact |
| Sửa code service xử lý input | Secret scan, unit test, lint | SAST/fuzz/security test theo component | Scan artifact cuối, provenance và approval |
| Nâng dependency parser/auth/crypto | Manifest/lockfile validation, secret scan | SCA sâu, license, malware/integrity, test tương thích | SBOM/scan theo digest, provenance |
| Sửa workflow/permission | Workflow lint, permission diff | Review trust boundary, trigger/runner/secret negative tests | Xác minh workflow revision và release identity |
| Sửa OIDC/IAM policy | Policy syntax và diff | Claim matrix, least-privilege review, negative federation tests | Xác minh audience/subject/target trước deploy |
| Sửa base image/build toolchain | Manifest validation, build smoke test | Image scan, materials, provenance và reproducibility check | Verify final digest, signer và SBOM |
| Sửa deploy/migration/IaC | Syntax/plan validation | State drift, concurrency, policy và rollback test | Approval, target check và actual-state audit |

Ma trận cần được điều chỉnh theo service, criticality và threat model. Một thay đổi có thể thuộc nhiều hàng; chọn tập kiểm tra là hợp của các yêu cầu áp dụng.

## 18. Ví dụ policy routing theo risk signal

Pseudocode sau minh họa logic phân tầng. Tên signal và threshold phải được định nghĩa trong policy nội bộ, kiểm tra theo lịch và không để contributor tự sửa.

~~~text
required_checks = baseline_checks(change)

if change.touches_workflow_or_permissions:
    required_checks += workflow_trust_checks

if change.touches_identity_or_secret_policy:
    required_checks += federation_and_secret_checks

if change.adds_or_updates_dependency:
    required_checks += dependency_deep_checks

if change.touches_runner_or_build_toolchain:
    required_checks += runner_and_builder_checks

if target.is_production or pipeline.has_signing_or_deploy_privilege:
    required_checks += release_assurance_checks

if risk_classification_is_unknown:
    require_security_review = true
    select_higher_assurance_profile()

block_transition_until(required_checks.all_pass)
~~~

Điểm quan trọng là baseline luôn được giữ; risk signal bổ sung kiểm tra sâu. Không dùng logic kiểu “risk thấp thì không cần security gate” cho các control bắt buộc. Policy engine cần log rule nào đã kích hoạt và lý do.

## 19. Quản lý exception và tình huống scanner không khả dụng

Có thể xảy ra scanner lỗi, service identity provider gián đoạn hoặc deep check vượt thời gian. Cần phân loại:

- **Lỗi hạ tầng tạm thời:** retry có giới hạn, giữ gate đóng cho control bắt buộc.
- **Finding cần triage:** chuyển owner/security reviewer, không tự bỏ qua.
- **False positive đã xác minh:** suppression có scope, expiry và evidence.
- **Exception khẩn cấp:** approval của risk owner, phạm vi hẹp, thời hạn ngắn và audit.
- **Control không áp dụng:** rationale được ghi trong catalog và phê duyệt trước.

Không dùng một cơ chế “continue on error” chung cho mọi scanner. Policy cần chỉ rõ control nào fail closed, control nào có thể dùng compensating control và ai có quyền phê duyệt. Khi scanner không hoạt động, không báo kết quả là clean; trạng thái phải là unavailable/unknown.

## 20. Đo hiệu quả cân bằng tốc độ và độ sâu

Theo dõi các chỉ số riêng:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first actionable feedback | Thời gian đến lỗi đầu tiên có thể sửa |
| Fast-check duration | Thời gian hoàn tất baseline |
| Deep-check duration | Thời gian hoàn tất kiểm tra theo rủi ro |
| Queue time | Thời gian chờ runner/scanner |
| Release assurance latency | Thời gian từ artifact cuối đến quyết định release |
| Gate bypass/override rate | Tần suất có ngoại lệ hoặc bỏ qua |
| Detection before merge/release | Tỷ lệ finding được phát hiện trước điểm phát hành |
| Post-release escape rate | Finding/sự cố chỉ được phát hiện sau release |
| Evidence freshness | Tỷ lệ kết quả còn mới và gắn đúng digest |
| Rework rate | Tỷ lệ run phải chạy lại do test selection hoặc input sai |

Không tối ưu time-to-first-feedback bằng cách giảm deep-check coverage. Đặt mục tiêu đồng thời cho tốc độ và mức bảo đảm; phân tích theo tier và loại thay đổi để tìm điểm nghẽn thật.

## 21. Phân tích nút thắt và cải tiến

Khi pipeline chậm, phân tích thời gian theo:

- Queue và thiếu runner capacity.
- Scanner cold start hoặc cập nhật database.
- Dependency download và registry latency.
- Test chạy tuần tự dù độc lập.
- Build lại nhiều lần do input không được cố định.
- False positive cần triage thủ công.
- Evidence không được tái sử dụng an toàn.
- Approval chờ người duyệt.
- Policy engine hoặc identity provider không ổn định.

Ưu tiên tối ưu phần tốn thời gian mà không làm suy yếu trust boundary. Ví dụ, prewarm scanner database, tăng runner pool riêng cho deep checks, parallelize SCA/SAST, dùng dependency proxy có integrity, hoặc cung cấp review queue cho change có rủi ro cao. Không cache kết quả scan qua digest/policy version khác nhau.

## 22. Kiểm thử policy routing và đường bypass

Kiểm thử cả việc chọn đúng tầng và enforcement:

- Thay đổi rủi ro thấp vẫn chạy baseline.
- Thay đổi workflow tự kích hoạt deep trust checks.
- Thay đổi OIDC/IAM kích hoạt federation negative tests.
- Thay đổi dependency nhạy cảm kích hoạt deep SCA và integrity checks.
- Thay đổi runner/build toolchain kích hoạt isolation/provenance checks.
- Production target luôn yêu cầu release assurance.
- Risk classification unknown không tự chọn fast lane.
- Contributor không thể thay risk signal hoặc tắt deep check bằng input.
- Scanner timeout không trở thành pass.
- Một finding block không thể bị bỏ qua bằng retry hoặc rerun.
- Fast lane không thể cấp signing/deployment credential.
- Artifact digest thay đổi buộc scan/provenance/approval phù hợp chạy lại.

Lưu test ID, policy version, input change class, checks được chọn, kết quả và audit event. Chạy regression khi policy routing, CI workflow hoặc control catalog thay đổi.

## 23. Lộ trình triển khai theo giai đoạn

1. **Đo hiện trạng:** thu thời gian fast/deep, queue, bypass và post-release finding.
2. **Chuẩn hóa baseline:** xác định các kiểm tra bắt buộc cho mọi pipeline.
3. **Định nghĩa risk signal:** dùng metadata về permission, target, dependency, trust boundary và blast radius.
4. **Tạo profile kiểm tra:** ánh xạ risk class tới deep checks và reviewer.
5. **Tách feedback khỏi release authorization:** cho phép trả kết quả sớm nhưng giữ release gate đóng.
6. **Gắn evidence với artifact:** digest, provenance, SBOM, scan, approval và policy version.
7. **Thử nghiệm trên một nhóm service:** đo cả latency và detection/escape rate.
8. **Mở rộng có kiểm soát:** thêm service tier, runner capacity, ownership và audit.
9. **Review định kỳ:** hiệu chỉnh profile khi threat model, công nghệ hoặc mức rủi ro thay đổi.

Không bật risk routing diện rộng trước khi có inventory và policy owner. Một rule sai có thể bỏ sót kiểm tra ở nhiều pipeline cùng lúc.

## 24. Checklist cân bằng tốc độ phản hồi với kiểm tra sâu

- [ ] Baseline bắt buộc được định nghĩa và chạy trên mọi thay đổi thuộc release path.
- [ ] Risk classification dùng criticality, privilege, trust boundary, dependency và blast radius.
- [ ] Contributor không thể tự hạ risk class hoặc chọn fast lane để né gate.
- [ ] Workflow, runner, identity, secret, signing và deployment changes tự kích hoạt deep checks.
- [ ] Deep checks chạy song song khi an toàn và có dependency rõ ràng.
- [ ] Kết quả nhanh được phân biệt với release authorization.
- [ ] Release gate yêu cầu provenance, signature, SBOM/scan, approval và digest đúng.
- [ ] Cache chỉ tái sử dụng khi input, tool, policy và digest tương ứng.
- [ ] Scanner unavailable/timeout không bị coi là clean hoặc pass.
- [ ] Exception có owner, scope, expiry, rationale và audit.
- [ ] Fast lane không có signing/publish/deploy privilege trước release assurance.
- [ ] Metrics đo cả feedback latency, deep-check latency, bypass và post-release escape.
- [ ] Có negative tests cho risk routing, stale evidence, timeout và đường bypass.
- [ ] Policy routing có version, owner và regression suite.
- [ ] Đã thử nghiệm theo tier trước khi mở rộng toàn bộ module.

## Kết luận

Cân bằng tốc độ và độ sâu bằng cách cung cấp baseline nhanh cho mọi thay đổi, sau đó chọn deep checks theo criticality, quyền, trust boundary, dependency và target. Thay đổi có thể cấp signing/deploy privilege hoặc mở rộng trust phải luôn kích hoạt kiểm tra sâu và review phù hợp. Kết quả nhanh giúp developer sửa sớm nhưng không đồng nghĩa release được phép; release gate chỉ mở khi artifact cuối có digest, provenance, signature, scan evidence và approval hợp lệ. Đo riêng latency, coverage, bypass và post-release escape để tối ưu pipeline mà không biến fast lane thành đường bỏ qua bảo mật.
