# Đo phạm vi pipeline đã có kiểm soát thay vì chỉ đếm công cụ

Một tổ chức có thể triển khai nhiều scanner, secret manager, registry, hệ thống ký artifact và nền tảng CI nhưng vẫn không biết bao nhiêu pipeline thực sự được bảo vệ. Một công cụ đã cài đặt không chứng minh mọi repository đều được kết nối; một workflow có bước scan không chứng minh bước đó chạy trên artifact cuối; một policy tồn tại không chứng minh nó đang được enforce; một dashboard xanh không chứng minh dữ liệu đầu vào đầy đủ hoặc còn mới. Nếu chỉ báo cáo số lượng công cụ và số lần chạy, nhóm có thể tăng chỉ số hoạt động trong khi các pipeline quan trọng vẫn có đường phát hành không được kiểm soát.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần đo phạm vi theo pipeline, tài sản, giai đoạn và mục tiêu kiểm soát. Trước hết phải có inventory đáng tin cậy về repository, workflow, runner, dependency, secret, registry, artifact và deployment target. Sau đó ánh xạ các kiểm soát bắt buộc vào từng pipeline, thu bằng chứng cho thấy kiểm soát đã được cấu hình, thực thi, kiểm tra và duy trì hiệu lực. Báo cáo cần phân biệt coverage với effectiveness: một pipeline có thể có kiểm soát nhưng kiểm soát vẫn bị bypass, lỗi hoặc dùng dữ liệu cũ.

## 1. Vì sao số lượng công cụ không phải là thước đo coverage?

Các số liệu như số scanner đã mua, số agent đã cài, số workflow có bước security hoặc số finding đã đóng chỉ mô tả hoạt động. Chúng không trả lời:

- Bao nhiêu pipeline đang tồn tại và đã được phát hiện đầy đủ?
- Pipeline nào có thể publish artifact hoặc triển khai production?
- Pipeline nào chạy mã từ pull request/fork hoặc nguồn không tin cậy?
- Secret, token và quyền cloud nào có thể được job truy cập?
- Runner nào dùng chung giữa các trust tier?
- Artifact nào có provenance, chữ ký, SBOM và scan result gắn đúng digest?
- Deployment nào xác minh nguồn, approval và target trước khi cấp quyền?
- Kiểm soát có thực sự chặn request sai hoặc phát hiện bypass không?

Ví dụ, tổ chức có 12 scanner nhưng chỉ kết nối chúng vào 30 trong 100 repository. Một số repository có thể chứa workflow phát hành production mà chưa được inventory. Báo cáo “12 công cụ đang hoạt động” không cho biết rủi ro còn lại. Tương tự, 100% workflow có step scan vẫn có thể tạo false assurance nếu step không chạy trên nhánh release, không scan image cuối hoặc kết quả không được dùng làm gate.

Đếm công cụ hữu ích cho quản lý tài sản và chi phí, nhưng coverage phải dựa trên mẫu số là toàn bộ pipeline/tài sản thuộc phạm vi và tử số là các mục đã đáp ứng kiểm soát có bằng chứng.

## 2. Xác định đơn vị đo trước khi tính tỷ lệ

Từ “pipeline” có thể chỉ một workflow, một repository, một service, một release path hoặc toàn bộ chuỗi từ source tới production. Nếu không định nghĩa đơn vị, các nhóm có thể đếm khác nhau và tạo tỷ lệ không thể so sánh.

Nên phân biệt:

| Đơn vị | Định nghĩa | Dùng để đo |
|---|---|---|
| Repository/project | Kho mã hoặc project trong source provider | Phạm vi source và workflow được quản lý |
| Workflow/pipeline definition | Một định nghĩa tự động hóa có thể chạy job | Trigger, permission, runner và security gate |
| Pipeline execution/run | Một lần workflow thực thi | Tỷ lệ thực thi thành công, lỗi và bypass |
| Release path | Chuỗi bước tạo, xác minh, publish và promote artifact | Kiểm soát từ source tới release |
| Service/application | Sản phẩm hoặc workload được triển khai | Criticality, owner và phạm vi runtime |
| Artifact | Package, image, binary hoặc bundle theo digest | Provenance, signature, SBOM và scan |
| Deployment target | Environment, cluster, account hoặc resource đích | Approval, identity và enforcement |

Một repository có thể có nhiều workflow; một workflow có thể tạo nhiều artifact; một service có thể được triển khai từ nhiều repository. Vì vậy không nên dùng số repository thay cho số release path. Chọn đơn vị chính cho từng chỉ số, đồng thời giữ quan hệ để có thể truy ngược.

## 3. Xây dựng inventory đầy đủ của pipeline

Coverage chỉ đáng tin khi mẫu số được biết. Inventory nên được tổng hợp từ nhiều nguồn độc lập:

- Source provider: repository, organization, project, branch protection, workflow definition và event.
- CI control plane: workflow run, job, runner pool, reusable workflow, permission và artifact handoff.
- Runner management: self-hosted runner, image, machine identity, network zone và owner.
- Dependency/package platform: registry, package namespace, proxy, lockfile và build materials.
- Secret/identity platform: secret scope, workload identity, role, token issuer và trust relationship.
- Artifact registry: package/image, digest, signature, provenance, SBOM và consumer.
- Deployment platform: environment, cluster, account, application, release channel và actual digest.
- Cloud/IaC inventory: resource, service account, role binding và infrastructure pipeline.
- Change/release management: owner, criticality, approval và deployment window.

Không dựa duy nhất vào danh sách do team tự khai báo. Đối chiếu CI run gần đây với repository inventory; đối chiếu registry publish event với release workflow; đối chiếu deployment controller với service catalog. Chênh lệch giữa các nguồn là một finding về khả năng quan sát cần được xử lý.

### 3.1. Trường dữ liệu tối thiểu

Mỗi pipeline/release path nên có:

- Stable repository/project ID và owner.
- Workflow ID/path, revision và loại trigger.
- Service/application và business/technical criticality.
- Source, build, test, publish, sign, promote và deploy stage có liên quan.
- Runner pool, trust tier và quyền job.
- Secret, workload identity và resource scope mà pipeline có thể sử dụng.
- Artifact coordinate, digest và registry.
- Deployment target/environment.
- Các control ID bắt buộc, evidence reference và trạng thái.
- Ngày inventory được xác minh gần nhất và người chịu trách nhiệm.

Trường chưa biết phải được ghi là unknown, không tự gán giá trị mặc định “không áp dụng”. Pipeline không có owner hoặc không xác định được target là một khoảng trống governance, không phải pipeline đã an toàn.

## 4. Phân loại pipeline theo rủi ro

Không phải mọi pipeline cần cùng một bộ kiểm soát. Phân loại theo tác động và quyền:

| Tier | Ví dụ | Yêu cầu đo lường |
|---|---|---|
| Tier 0 - Critical | Build/sign/deploy platform, shared runner quản trị, release registry gốc | Coverage đầy đủ, evidence mới, kiểm thử deny/bypass và review độc lập |
| Tier 1 - High | Service production, pipeline truy cập dữ liệu hoặc credential quan trọng | Kiểm soát bắt buộc ở source, identity, build, artifact và deployment |
| Tier 2 - Standard | Service nội bộ, workload ít đặc quyền | Bộ baseline phù hợp và kiểm tra theo lịch |
| Tier 3 - Low/isolated | Sandbox, thử nghiệm không có quyền production | Kiểm soát tối thiểu, cách ly và ngăn promotion ra môi trường thật |

Tier phải dựa trên quyền thực tế và blast radius, không chỉ nhãn do owner tự chọn. Một pipeline thử nghiệm vẫn có thể là Tier 0 nếu nó có quyền ghi signing key hoặc đăng ký runner dùng chung.

## 5. Tạo catalog mục tiêu kiểm soát

Thay vì bắt đầu từ danh sách sản phẩm, bắt đầu từ câu hỏi: pipeline phải chứng minh điều gì trước khi được phép chuyển sang bước tiếp theo?

| Giai đoạn | Mục tiêu kiểm soát | Ví dụ bằng chứng |
|---|---|---|
| Source/repository | Chỉ source/ref đã review và được bảo vệ được dùng cho release | Repository ID, branch protection, commit và review status |
| Workflow/trigger | Workflow, action và event nằm trong allowlist | Workflow revision, action pin, event và policy result |
| Identity/access | Job chỉ nhận quyền tối thiểu đúng context | OIDC claims, audience, subject, role binding và audit |
| Runner/execution | Mã không tin cậy không chạy chung trust zone với job đặc quyền | Runner inventory, image attestation, isolation và egress policy |
| Dependency | Package/materials được xác định và kiểm tra | Lockfile, digest, SBOM, SCA result và provenance |
| Secret | Secret được inject có scope, expiry và audit phù hợp | Secret inventory, access event, rotation và policy |
| Build | Artifact được tạo bởi builder/workflow được chấp nhận | Run ID, builder identity, source commit và invocation |
| Artifact/registry | Artifact bất biến, được scan và có evidence gắn digest | Registry digest, signature, SBOM và scan result |
| Provenance | Nguồn gốc được xác minh bằng trust policy | Attestation subject, signer, materials và verifier result |
| Promotion/deployment | Chỉ artifact được phép mới đến đúng environment | Approval, target policy, digest và deployment identity |
| Audit/incident | Có thể truy vết và xử lý khi kiểm soát thất bại | Audit log, consumer inventory, alert và incident record |

Catalog cần định nghĩa control ID, mục tiêu, phạm vi áp dụng, owner, tần suất, evidence schema, freshness window, cách test và tiêu chí pass/fail. Nếu hai control có mục tiêu khác nhau, không gộp chúng thành một checkbox “security enabled”.

## 6. Đo coverage theo từng pipeline và control bắt buộc

Với một pipeline cụ thể, xác định tập control áp dụng dựa trên tier, loại artifact, trigger, quyền và target. Một control chỉ được tính là covered khi:

1. Control áp dụng cho pipeline đã được xác định.
2. Cấu hình/implementation tồn tại ở đúng pipeline và scope.
3. Control được enforce ở điểm có thẩm quyền.
4. Có evidence cho thấy nó đã chạy hoặc trạng thái được xác minh.
5. Evidence còn mới và gắn đúng source/run/artifact/target.
6. Có owner và quy trình xử lý khi control fail.

Một control được ghi “configured” nhưng không chạy trong release workflow chưa đủ điều kiện covered. Một scan chạy trên artifact trung gian nhưng deployment dùng digest khác cũng không được tính cho control scan artifact cuối.

Ví dụ trạng thái cho từng control:

- NOT_IN_SCOPE: có lý do và approval xác nhận không áp dụng.
- NOT_IMPLEMENTED: chưa có control.
- CONFIGURED: có cấu hình nhưng chưa chứng minh enforcement.
- ENFORCED: control chạy tại điểm quyết định.
- VERIFIED: có evidence mới và test chứng minh hành vi.
- DEGRADED: control tồn tại nhưng có lỗi, dữ liệu thiếu hoặc bypass.
- EXCEPTION: risk owner chấp nhận tạm thời với expiry.
- UNKNOWN: chưa đủ dữ liệu để kết luận.

Không gộp EXCEPTION, UNKNOWN hoặc DEGRADED vào VERIFIED. Có thể báo tỷ lệ riêng cho từng trạng thái để thể hiện chính xác rủi ro còn lại.

## 7. Công thức coverage và cách đọc kết quả

Với một nhóm pipeline có cùng bộ control:

**Control coverage = số cặp pipeline-control đạt tiêu chí VERIFIED / tổng số cặp pipeline-control áp dụng.**

Ví dụ, 20 pipeline có 8 control bắt buộc mỗi pipeline tạo 160 cặp pipeline-control. Nếu 120 cặp có evidence đạt yêu cầu, coverage là 75%. Cách tính này tránh trường hợp một pipeline có nhiều control được tính như nhiều pipeline hoàn tất.

Có thể đo thêm:

- **Pipeline baseline coverage:** số pipeline đáp ứng toàn bộ baseline bắt buộc / tổng pipeline thuộc scope.
- **Evidence coverage:** số control có evidence hợp lệ, mới và truy xuất được / số control áp dụng.
- **Enforcement coverage:** số control được enforce tại điểm quyết định / số control áp dụng.
- **Verified effectiveness:** số control vượt qua test hoạt động và test deny/bypass / số control đã triển khai cần kiểm thử.
- **Critical-path coverage:** số release path Tier 0/1 đáp ứng đầy đủ control bắt buộc / tổng release path Tier 0/1.

Không chỉ báo một tỷ lệ tổng. Một coverage 90% có thể che một pipeline production chưa có deploy gate. Luôn phân rã theo tier, stage, team, environment và loại control; nêu rõ pipeline nào còn thiếu.

## 8. Coverage có trọng số rủi ro

Một tổ chức có thể tính coverage có trọng số để ưu tiên đầu tư. Gán trọng số cho pipeline hoặc control theo criticality, blast radius và mức đặc quyền. Ví dụ, thiếu kiểm soát trên signing service có trọng số cao hơn thiếu một control tương tự trong sandbox.

**Risk-weighted coverage = tổng trọng số của các cặp pipeline-control VERIFIED / tổng trọng số của tất cả cặp áp dụng.**

Không dùng weighted score thay cho coverage thô. Trọng số có thể che một nhóm pipeline ít quan trọng nhưng vẫn cần baseline. Báo cáo cả hai và công bố cách gán trọng số, người phê duyệt, ngày hiệu chỉnh. Không cho team tự hạ trọng số pipeline để cải thiện điểm.

## 9. Evidence phải có chất lượng và freshness

Một evidence record có giá trị cần trả lời:

- Nguồn nào tạo ra evidence?
- Evidence áp dụng cho repository, workflow, run, artifact digest hoặc target nào?
- Control/policy version nào được dùng?
- Khi nào control được thực thi hoặc trạng thái được xác minh?
- Kết quả là pass, fail, exception hay unknown?
- Có thể truy cập bản gốc hoặc kiểm tra chữ ký/integrity không?
- Owner nào chịu trách nhiệm?
- Evidence hết hiệu lực khi nào hoặc điều kiện nào thay đổi?

Ví dụ, ảnh chụp cấu hình branch protection từ sáu tháng trước không chứng minh policy hiện tại. Scan report không có digest không chứng minh package được triển khai đã được scan. Một attestation hợp lệ nhưng subject khác artifact cuối không phải evidence cho release đó.

Đặt freshness window theo loại control: identity/permission có thể cần xác minh tại mỗi run hoặc mỗi lần deploy; inventory runner có thể cập nhật theo thay đổi và lịch; evidence của artifact phải gắn với digest bất biến. Nếu nguồn dữ liệu không cập nhật trong window, chuyển trạng thái sang DEGRADED hoặc UNKNOWN.

## 10. Đo coverage theo các trust boundary quan trọng

Pipeline security không chỉ là danh sách stage. Cần đo các ranh giới mà dữ liệu hoặc quyền chuyển từ vùng này sang vùng khác:

- Từ fork/pull request sang repository nội bộ.
- Từ source workflow sang runner có secret.
- Từ runner không tin cậy sang runner build/release.
- Từ dependency bên ngoài sang build environment.
- Từ build output sang artifact registry.
- Từ artifact candidate sang signed release.
- Từ release registry sang production deployment.
- Từ workload identity sang cloud/resource permission.

Với mỗi boundary, xác định:

1. Principal nào có thể vượt qua?
2. Điều kiện trust nào phải được kiểm tra?
3. Control nằm ở producer, broker hay resource đích?
4. Evidence nào chứng minh quyết định?
5. Test nào chứng minh request sai bị từ chối?

Một pipeline có scanner đầy đủ nhưng không kiểm soát boundary từ pull request tới runner có secret vẫn có rủi ro nghiêm trọng. Dashboard nên thể hiện boundary nào chưa có enforcement.

## 11. Ví dụ ma trận coverage theo stage

| Stage/control | Pipeline A - production | Pipeline B - internal | Pipeline C - sandbox |
|---|---|---|---|
| Protected source/ref | VERIFIED | VERIFIED | NOT_IN_SCOPE theo policy |
| Workflow/action pin | VERIFIED | CONFIGURED | NOT_IMPLEMENTED |
| OIDC least privilege | VERIFIED | DEGRADED | NOT_IN_SCOPE |
| Runner isolation | VERIFIED | VERIFIED | VERIFIED |
| Dependency lock/SCA | VERIFIED | VERIFIED | CONFIGURED |
| Secret scope/audit | VERIFIED | VERIFIED | NOT_IN_SCOPE |
| Build provenance | VERIFIED | VERIFIED | NOT_IMPLEMENTED |
| Artifact digest/signature | VERIFIED | DEGRADED | NOT_IN_SCOPE |
| Deployment approval/gate | VERIFIED | VERIFIED | NOT_IN_SCOPE |
| Runtime digest audit | VERIFIED | UNKNOWN | NOT_IN_SCOPE |

Ma trận chỉ là ví dụ. NOT_IN_SCOPE cần rationale và policy xác nhận; không dùng để tránh ghi nhận control còn thiếu. DEGRADED và UNKNOWN không được tính là covered. Với pipeline production, một control bắt buộc chưa VERIFIED có thể khiến baseline coverage của pipeline chưa đạt dù các control khác đều xanh.

## 12. Đo baseline hoàn chỉnh thay vì trung bình che lấp lỗ hổng

Tỷ lệ trung bình có thể tạo cảm giác tốt khi một pipeline thiếu đúng control quan trọng. Nên báo cáo thêm:

- Số pipeline đáp ứng toàn bộ baseline bắt buộc.
- Số pipeline có ít nhất một control Tier 0/1 chưa VERIFIED.
- Số pipeline không có owner hoặc không có inventory đầy đủ.
- Số release path có thể deploy mà không qua gate.
- Số artifact production thiếu provenance hoặc scan evidence.
- Số runner có thể nhận mã không tin cậy và đồng thời truy cập secret.
- Số exception quá hạn hoặc không có risk owner.

Một pipeline được coi là baseline-compliant khi tất cả control bắt buộc cho tier và loại release của nó đạt tiêu chí. Nếu có exception, báo riêng “compliant under approved exception” thay vì gộp với compliant không ngoại lệ.

## 13. Đo effectiveness bằng kiểm thử hành vi

Implementation coverage chỉ cho biết control được đặt ở đâu. Effectiveness cần chứng minh control thực sự thực hiện mục tiêu:

- Pull request từ fork không nhận secret hoặc deploy identity.
- Token sai audience/subject/repository bị từ chối.
- Job không được phép không thể truy cập runner pool đặc quyền.
- Dependency không đạt policy bị block hoặc quarantine.
- Artifact thiếu provenance hoặc digest mismatch không được promote.
- Signing identity sai không thể ký release được tin cậy.
- Deployment approval không khớp digest/environment bị từ chối.
- Run cũ không thể ghi đè deployment mới.
- Audit log ghi được actor, request, digest và quyết định.

Dùng positive và negative test. Positive test chứng minh workload hợp lệ vẫn hoạt động; negative test chứng minh đường không hợp lệ bị chặn. Một control chỉ có test pass theo hướng hợp lệ có thể không phát hiện policy quá rộng.

Kiểm thử nên chạy trong sandbox hoặc với resource canary. Với production control, dùng dry-run hoặc test account được phê duyệt để không tạo side effect ngoài ý muốn. Lưu test ID, policy version, evidence và kết quả.

## 14. Đo khả năng phát hiện và phản ứng

Coverage cũng cần bao gồm việc phát hiện khi control bị bypass hoặc degraded:

- Alert khi workflow thay permission hoặc trust policy.
- Phát hiện runner mới, runner image lạ hoặc job chạy ngoài trust tier.
- Cảnh báo khi secret được truy cập từ principal/runner bất thường.
- Phát hiện registry publish/retag/pull không phù hợp.
- Phát hiện provenance thiếu, signer lạ hoặc digest mismatch.
- Phát hiện deployment không có approval hoặc không ghi actual digest.
- Gắn alert với owner, severity, incident route và thời gian xử lý.

Đo mean time to detect, mean time to contain và tỷ lệ alert có owner. Một control preventive có thể giảm sự cố nhưng vẫn cần detective control để nhận biết khi preventive layer bị bypass.

## 15. Chỉ số bổ sung để hiểu chất lượng kiểm soát

Không nên biến một chỉ số coverage thành KPI duy nhất. Kết hợp:

| Chỉ số | Câu hỏi trả lời |
|---|---|
| Inventory completeness | Có biết đầy đủ pipeline/release path đang tồn tại không? |
| Baseline compliance | Bao nhiêu pipeline đạt toàn bộ control bắt buộc? |
| Evidence freshness | Evidence có còn mới và đúng đối tượng không? |
| Enforcement success/failure | Gate thực sự quyết định bao nhiêu request? |
| Negative-test pass rate | Request sai có bị từ chối như policy yêu cầu không? |
| Bypass rate | Có bao nhiêu lần control bị bỏ qua hoặc vượt qua ngoài policy? |
| Exception debt | Bao nhiêu rủi ro đang được chấp nhận, quá hạn hoặc thiếu owner? |
| Time to remediate | Khoảng trống control tồn tại bao lâu trước khi đóng? |
| Artifact traceability | Bao nhiêu release truy được source, run, builder và digest? |
| Deployment evidence completeness | Bao nhiêu deploy có approval, identity, digest và actual state? |
| Control availability | Gate có hoạt động khi pipeline cần quyết định không? |
| False-positive burden | Bao nhiêu finding cần triage và bao lâu để xử lý? |

Đo cả số lượng và tỷ lệ. Ví dụ, bypass rate 1% có thể là 2 trên 200 hoặc 200 trên 20.000; cần bối cảnh số request, mức độ nghiêm trọng và loại control.

## 16. Xử lý exception và khoảng trống coverage

Không phải khoảng trống nào cũng có thể khắc phục ngay. Cần quản lý như risk item:

- Pipeline/control nào chưa đạt?
- Vì sao chưa đạt và có thể bị khai thác theo đường nào?
- Tài sản, environment và blast radius liên quan?
- Mitigation tạm thời nào đang có và evidence chứng minh?
- Risk owner và approver là ai?
- Thời hạn/expiry và kế hoạch khắc phục?
- Điều kiện nào buộc phải dừng release?

Exception không làm control trở thành VERIFIED. Báo cáo coverage cần thể hiện riêng:

- Verified without exception.
- Verified with compensating control.
- Approved exception.
- Overdue exception.
- No owner/unknown.
- Not implemented.

Không để exception tự gia hạn. Khi hết hạn, pipeline phải được đánh giá lại hoặc block theo policy. Nếu control bắt buộc bảo vệ signing, production deploy hoặc secret access bị thiếu, risk owner phải quyết định rõ có cho phép release tiếp hay không.

## 17. Gắn owner cho từng control và pipeline

Coverage không cải thiện nếu dashboard chỉ hiển thị phần trăm mà không ai chịu trách nhiệm. Mỗi pipeline cần owner kỹ thuật; mỗi control cần owner nền tảng/security; mỗi exception cần risk owner.

Vai trò gợi ý:

- **Service/pipeline owner:** xác nhận inventory, target, criticality và remediation.
- **Platform owner:** vận hành CI, runner, registry, identity hoặc deployment control.
- **Security control owner:** định nghĩa policy, evidence schema và test.
- **Security reviewer:** kiểm tra control có được enforce đúng boundary.
- **Risk owner:** phê duyệt exception và chấp nhận rủi ro còn lại.
- **Audit/compliance:** kiểm tra nguồn evidence và khả năng tái dựng quyết định.

Khi owner thay đổi, cập nhật inventory và routing. Pipeline không có owner phải được xem là khoảng trống ưu tiên, nhất là nếu nó có quyền publish hoặc deploy.

## 18. Thiết kế dashboard để hỗ trợ quyết định

Dashboard nên trả lời được câu hỏi hành động, không chỉ trình bày nhiều biểu đồ:

- Tổng số pipeline/release path trong scope và số mới phát hiện.
- Baseline coverage theo tier và team.
- Control coverage theo stage và trust boundary.
- Pipeline có control critical chưa VERIFIED.
- Evidence hết hạn hoặc không truy xuất được.
- Exception đang mở, quá hạn và thiếu owner.
- Negative test thất bại hoặc bypass được phát hiện.
- Artifact/deployment thiếu provenance, digest hoặc approval.
- Runner và identity có quyền vượt quá tier.
- Tuổi của gap và tiến độ remediation.

Cho phép drill down từ tỷ lệ tới pipeline, control ID, evidence reference và owner. Hiển thị mẫu số, thời điểm cập nhật và quy tắc tính. Không dùng màu xanh nếu dữ liệu thiếu; UNKNOWN phải hiện rõ.

## 19. Ví dụ tính coverage

Giả sử một nhóm có 10 release path production, mỗi path áp dụng 8 control bắt buộc, tổng cộng 80 cặp pipeline-control.

- 56 cặp VERIFIED.
- 8 cặp CONFIGURED nhưng chưa có evidence enforcement.
- 6 cặp DEGRADED do evidence hết hạn.
- 4 cặp có approved exception.
- 3 cặp NOT_IMPLEMENTED.
- 3 cặp UNKNOWN vì inventory chưa đủ.

Control coverage theo định nghĩa VERIFIED là 56/80 = 70%. Không tính 8 CONFIGURED, 6 DEGRADED, 4 EXCEPTION, 3 NOT_IMPLEMENTED hoặc 3 UNKNOWN vào tử số.

Nếu 7 trong 10 release path đáp ứng toàn bộ baseline thì pipeline baseline compliance là 70%. Hai tỷ lệ có thể khác nhau vì một pipeline có thể thiếu nhiều control trong khi các pipeline khác hoàn toàn đạt.

Nếu 4 exception thuộc các pipeline ít criticality, risk-weighted coverage có thể cao hơn 70%; vẫn phải báo coverage thô và liệt kê exception. Không được dùng weighted score để che việc một pipeline Tier 0 chưa có signer verification.

## 20. Ví dụ schema cho control evidence

Một evidence record có thể lưu dưới dạng:

~~~yaml
pipeline:
  repository_id: repo-123
  workflow_id: release-production
  service_id: service-api
  tier: 1
control:
  id: ARTIFACT-PROVENANCE-VERIFY
  objective: "Chỉ promote artifact có provenance hợp lệ"
  stage: promotion
result:
  state: VERIFIED
  policy_version: "3.4"
  evaluated_at: "2026-12-14T10:30:00Z"
  evidence_reference: "audit/evidence/run-456"
  artifact_digest: "sha256:EXAMPLE_DIGEST"
  verifier_identity: "release-policy-verifier"
ownership:
  pipeline_owner: "service-api-team"
  control_owner: "platform-security"
freshness:
  valid_until: "2026-12-15T10:30:00Z"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Evidence reference phải trỏ tới dữ liệu có thể truy xuất và integrity được bảo vệ. Nếu control không gắn với artifact cụ thể, bỏ trường digest hoặc dùng đối tượng phù hợp; không gán một digest giả chỉ để lấp schema.

## 21. Tránh gaming và chỉ số gây hành vi sai

Một metric có thể bị tối ưu theo cách làm giảm bảo mật nếu không định nghĩa rõ:

- Đếm workflow có scanner dù scanner chỉ chạy trên branch thử nghiệm.
- Đếm tool được cài thay vì pipeline có control được enforce.
- Đếm một lần scan thành nhiều pipeline được bảo vệ.
- Đưa pipeline khó vào NOT_IN_SCOPE để tăng tỷ lệ.
- Đóng finding bằng suppression rộng để giảm backlog.
- Coi exception là control hoàn tất.
- Đo số run thành công mà bỏ qua run bị bypass hoặc bị hủy.
- Báo coverage trung bình và không nêu pipeline critical chưa đạt.
- Dùng evidence cũ hoặc không gắn digest.
- Cho owner tự khai báo và tự phê duyệt control của chính mình.

Giảm gaming bằng cách xác định mẫu số độc lập, audit sampling, evidence gắn đối tượng, approval phân tách, metric theo tier và kiểm tra hành vi deny/bypass. Thay đổi định nghĩa metric phải được version hóa và thông báo để số liệu giữa các kỳ còn so sánh được.

## 22. Chu kỳ đo lường và cải tiến

Một chu kỳ vận hành có thể gồm:

1. **Discover:** đối chiếu source provider, CI, registry, identity và deployment inventory.
2. **Classify:** xác định service, tier, release path, owner và control áp dụng.
3. **Map:** liên kết control ID với pipeline stage, boundary và evidence source.
4. **Measure:** tính coverage, evidence freshness, effectiveness và exception debt.
5. **Validate:** chạy positive/negative test, lấy mẫu và xác minh evidence.
6. **Prioritize:** xử lý pipeline critical, control thiếu ở boundary đặc quyền và evidence không đáng tin trước.
7. **Remediate:** triển khai control, sửa integration, cải thiện logging hoặc đóng exception.
8. **Re-measure:** xác nhận trạng thái sau thay đổi và ghi policy/version.

Tần suất nên dựa trên rủi ro và tốc độ thay đổi. Inventory có thể cập nhật theo event; identity/approval kiểm tra mỗi lần cấp quyền hoặc deploy; evidence artifact kiểm tra theo digest; dashboard tổng hợp theo tuần/tháng. Khi có incident hoặc thay đổi trust boundary, thực hiện đo lại ngay thay vì chờ chu kỳ.

## 23. Lộ trình nâng maturity

| Mức | Đặc điểm | Bước tiếp theo |
|---|---|---|
| 1 - Ad hoc | Không có inventory đáng tin, báo cáo theo tool count | Tập hợp nguồn inventory và owner |
| 2 - Visible | Có danh sách pipeline và baseline control | Chuẩn hóa control catalog và scope |
| 3 - Measured | Có coverage theo pipeline/control và evidence reference | Thêm freshness, tier và exception tracking |
| 4 - Verified | Có positive/negative tests và kiểm tra enforcement | Tự động hóa evidence và drift detection |
| 5 - Adaptive | Coverage cập nhật theo event, policy và risk context | Re-evaluate tự động và ưu tiên remediation theo blast radius |

Không cần đợi maturity cao mới báo cáo. Bắt đầu với inventory có giới hạn, nêu rõ unknown và cải thiện theo từng vòng. Không gọi một tổ chức là mature chỉ vì có nhiều công cụ hoặc dashboard đẹp.

## 24. Checklist đo phạm vi pipeline đã có kiểm soát

- [ ] Đơn vị đo được định nghĩa: repository, workflow, release path, artifact hay deployment target.
- [ ] Inventory được đối chiếu từ source provider, CI, runner, registry, identity và deployment.
- [ ] Pipeline có owner, service, tier và target rõ ràng.
- [ ] Control catalog có ID, objective, applicability, owner và pass/fail criteria.
- [ ] Mẫu số bao gồm mọi pipeline trong scope; unknown không bị coi là out-of-scope.
- [ ] Coverage chỉ tính control có enforcement và evidence mới, đúng đối tượng.
- [ ] CONFIGURED, DEGRADED, EXCEPTION và UNKNOWN được báo riêng với VERIFIED.
- [ ] Có baseline compliance theo pipeline, không chỉ trung bình control.
- [ ] Có risk-weighted coverage nhưng vẫn báo tỷ lệ thô và gap critical.
- [ ] Evidence có nguồn, policy version, timestamp, scope, integrity và owner.
- [ ] Có positive/negative tests chứng minh control hoạt động và từ chối request sai.
- [ ] Coverage bao phủ source, workflow, identity, runner, dependency, secret, build, artifact và deployment.
- [ ] Có metric cho freshness, bypass, exception debt, remediation và traceability.
- [ ] Dashboard drill down được tới pipeline, control, evidence và owner.
- [ ] Có audit sampling và phân tách trách nhiệm khi phê duyệt exception.
- [ ] Inventory và coverage được cập nhật khi pipeline, permission, artifact hoặc target thay đổi.

## Kết luận

Phạm vi pipeline được bảo vệ phải được đo từ inventory đầy đủ và bằng chứng cho thấy từng control bắt buộc được enforce đúng đối tượng, đúng giai đoạn và còn hiệu lực. Số lượng công cụ, agent hoặc bước scan chỉ mô tả hoạt động; chúng không chứng minh release path đã an toàn. Hãy đo theo cặp pipeline-control, báo riêng baseline compliance, evidence freshness, enforcement và effectiveness, đồng thời phân rã theo tier và trust boundary. Exception, unknown và control degraded phải hiển thị như khoảng trống có owner và thời hạn. Khi coverage được liên kết với evidence, test deny/bypass và trách nhiệm khắc phục, dashboard trở thành công cụ quyết định đầu tư và giảm rủi ro thay vì chỉ là bảng đếm sản phẩm.
