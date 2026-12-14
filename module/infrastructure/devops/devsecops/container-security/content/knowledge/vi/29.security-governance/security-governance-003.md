# Phân loại rủi ro để áp dụng yêu cầu theo mức độ tin cậy

> **Chương:** Quản trị bảo mật  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container phải xuyên suốt từ mã nguồn, image, SBOM, quét lỗ hổng, registry, cấp danh tính và secrets đến giới hạn Linux, chính sách Kubernetes, giám sát runtime và ứng phó sự cố. Không phải tất cả workload đều có mức phơi nhiễm, dữ liệu, quyền và khả năng gây hại như nhau; đồng thời, không phải mọi image hoặc node báo “sạch” đều có **bằng chứng đủ tin cậy**. Quản trị tốt là phân loại rủi ro có giải thích, kiểm chất lượng bằng chứng về mức độ tin cậy, áp yêu cầu tương xứng và ghi rõ quyết định khi điều kiện chưa đạt.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **rủi ro cố hữu (inherent risk)**, **rủi ro còn lại (residual risk)**, **tác động**, **khả năng xảy ra**, **độ phơi nhiễm**, **mức độ tin cậy**, **mức nhạy cảm dữ liệu** và **mức độ chắc chắn của bằng chứng**.
2. Xây mô hình phân loại rủi ro minh bạch với giả định, dữ liệu đầu vào, ma trận impact × likelihood, giới hạn định lượng và cơ chế override cho sự kiện tác động cao.
3. Đánh giá mức tin cậy **theo đối tượng và bằng chứng**: nguồn Git/CI, image digest/signature/provenance, SBOM, registry, workload identity, cấu hình Pod, node/RuntimeClass, data flow và runtime telemetry.
4. Ánh xạ phân loại thành chính sách tối thiểu và yêu cầu tăng cường cho CI/CD, admission, Linux securityContext, RBAC, Secrets, network, storage, tenant isolation, monitoring và recovery.
5. Hiểu **Pod Security Standards (PSS)**, **Pod Security Admission (PSA)**, policy-as-code, cách cấp ngoại lệ hẹp, vùng cách ly và fail-closed khi thông tin quan trọng chưa có.
6. Thực hành phân loại workload từ dữ liệu giả lập, viết kiểm thử positive/negative cho decision gates và thử PSA trên `kind` sandbox mà không tạo container đặc quyền.
7. Thiết kế hồ sơ phê duyệt, chủ sở hữu rủi ro, phân tách quyền, thời hạn ngoại lệ, bằng chứng nghiệm thu, quy trình tái đánh giá khi có thay đổi.
8. Xây checklist review workload/namespace/node pool theo trust tier, nêu các khoảng trống quan sát và xử lý sự cố khi nguồn bảo đảm bị suy giảm.

**Phạm vi và ràng buộc:** Ví dụ mức phân loại trong bài là **mô hình đào tạo**, không phải tiêu chuẩn pháp lý hay bảng chấm điểm áp dụng mặc định cho mọi doanh nghiệp. Tổ chức phải điều chỉnh theo ngành, dữ liệu, hợp đồng, cloud/Kubernetes phiên bản cụ thể và threat model thực tế. Lab offline không đụng hạ tầng; lab Docker/`kind` chỉ dành cho môi trường riêng do người học sở hữu; bài đọc-only cần quyền phê duyệt. Không đọc Secret values, không chạy privileged/hostPath thực, không cấp cluster-admin, không giảm security policy ở production và không dùng bằng chứng giả làm kết quả kiểm thực tế.

## 1. Tại sao phải phân loại, nhưng không được “cho điểm để bỏ bảo mật”?

Một web API chứa dữ liệu cá nhân, một CI runner chạy pull request chưa được review, một job xử lý ảnh công khai và một node agent CNI có host privileges đều là “container workloads”, nhưng rủi ro khác nhau:

- Web API có thể tác động **bí mật dữ liệu** và khách hàng nếu lộ Secret/DB credentials.
- CI runner chạy mã bên ngoài có **nguồn code ít tin cậy** và nguy cơ container escape/lateral movement, dù bản thân nó chưa giữ dữ liệu nhạy cảm.
- Batch job xử lý dữ liệu công khai có thể có **business impact** thấp, nhưng vẫn cần baseline; không được bật privileged chỉ vì “rủi ro thấp”.
- CNI/CSI/observability agents đôi khi cần host access được kiểm soát, nhưng nếu bị chiếm có thể tác động nhiều tenant/Node; chúng cần **bảo đảm cao hơn**, không được tự phân loại an toàn chỉ vì là “system component”.

Phân loại để **ưu tiên kiểm soát, đặt ranh giới tin cậy, phân bổ nguồn lực và quyết định ứng phó**, không phải tạo giấy phép bỏ qua tất cả hard gates. Có các nguyên tắc tối thiểu áp dụng rộng rãi (least privilege, patching, nguồn image rõ, secrets hygiene, monitoring, incident response) ngay cả khi workload được xếp rủi ro thấp.

### 1.1. Những câu hỏi chính

1. **Chúng ta đang bảo vệ cái gì?** Dữ liệu, integrity của hệ thống, dịch vụ thiết yếu, quyền cloud/cluster, tenant và supply chain.
2. **Ai có thể tác động?** Người dùng bên ngoài, mã PR chưa được tin, tenant khác, insider, tài khoản CI/registry bị lộ, attacker trên Node.
3. **Hành vi nào có thể xảy ra?** RCE, lấy token, image tampering, privilege escalation, egress/exfiltration, phá dữ liệu, DoS, supply-chain compromise.
4. **Bằng chứng nào đáng tin?** Git approval, image digest/signature với signer identity, provenance, node image/attestation, API audit, runtime sensor health.
5. **Kiểm soát nào chặn hoặc làm giảm hậu quả?** Admission, RBAC/IAM, Linux isolation, sandbox/Node pool, network/storage controls, detection và response.
6. **Rủi ro còn lại là bao nhiêu và ai chấp nhận?** Có decision owner, các giả định, bằng chứng, điều kiện kiểm lại và thời hạn.

### 1.2. Ví dụ quyết định thất bại

Một nhóm gán nhãn “Low Risk” cho job chạy code từ Internet vì nó chỉ dùng dữ liệu công khai, rồi cho job mount `/var/run/docker.sock` trên worker dùng chung. Đây là sai lầm: **dữ liệu ít nhạy cảm** không làm **mã thực thi chưa tin** trở thành an toàn. Host runtime socket có thể mở quyền ảnh hưởng toàn Node và các workloads khác. Phải xét khả năng vượt ranh giới host và blast radius, không chỉ phân loại dữ liệu.

## 2. Bảy khái niệm phải phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Asset criticality** | Mất tài sản gây tổn thất gì? | API thanh toán liên quan giao dịch doanh thu |
| **Data classification** | Dữ liệu có yêu cầu bảo mật/riêng tư nào? | Public, internal, confidential, restricted |
| **Exposure** | Có những đường tiếp xúc attacker nào? | Public ingress, untrusted payload, egress Internet |
| **Threat likelihood** | Kịch bản tấn công khả dĩ đến đâu? | Known exploited RCE, quyền bị lộ, tenant code |
| **Impact** | Hậu quả nếu kịch bản xảy ra? | Data theft, cluster outage, business integrity |
| **Trust/assurance** | Ta có bằng chứng nào về nguồn và ranh giới? | Signed digest đúng signer; node image được kiểm |
| **Residual risk** | Sau kiểm soát, còn lại điều gì chưa giảm? | Vẫn có zero-day hoặc cloud/registry account risk |

**Trust không phải “mức độ an toàn tuyệt đối”.** Một image được ký có thể chứa CVE; một node có Secure Boot có thể vận hành với IAM quá rộng; một CI pipeline có provenance nhưng signing identity bị đánh cắp không còn là nguồn bảo đảm như trước. Bằng chứng phải được đánh giá theo threat model và **khả năng nguồn tin bị xâm nhập**.

### 2.1. Inherent và residual risk

**Rủi ro cố hữu:** nguy cơ của một kịch bản trước khi tính các biện pháp giảm thiểu đang triển khai.  
**Rủi ro còn lại:** nguy cơ sau khi đã kiểm chứng hiệu lực của các biện pháp đó, gồm cả **blind spots**, lỗi cấu hình, phụ thuộc bên thứ ba và khả năng vượt kiểm soát.

Ví dụ CI runner thực thi untrusted code có rủi ro cố hữu cao; sau khi chuyển sang ephemeral sandbox trên Node pool riêng, không có cluster/cloud credentials và egress chặt, rủi ro có thể giảm. Không tự cho điểm giảm chỉ vì policy **đã được viết** nhưng chưa kiểm CNI/RuntimeClass/identity/sandbox thực thi.

### 2.2. Độ tin cậy của bằng chứng khác độ đầy đủ của bằng chứng

- **Đúng nguồn nhưng chưa đủ:** Cosign xác minh image signer nhưng không biết image có nguy cơ zero-day; chưa kiểm Node hoặc ServiceAccount.
- **Nhiều nguồn nhưng cùng gốc bị chiếm:** Git, CI status và signature đều từ cùng tài khoản compromised không tạo ba bằng chứng độc lập.
- **Gần thời gian nhưng không xác thực:** Node `Ready` và Pod `Running` không chứng minh node/image clean.
- **Không thấy cảnh báo:** Có thể do log agent/audit backend thiếu dữ liệu hoặc detection rule bị tắt.

Mỗi phán quyết “trusted/verified” phải nêu **đối tượng, khẳng định cụ thể, bằng chứng, người kiểm, thời điểm và trust root**; không gán một nhãn “trusted” chung chung cho toàn cluster.

## 3. Phân loại dữ liệu và tác động nghiệp vụ

### 3.1. Bốn mức dữ liệu đào tạo

| Mức | Mô tả | Ví dụ | Nguyên tắc |
| --- | --- | --- | --- |
| D0 — Public | Công khai có chủ đích | Ảnh/metadata đã xuất bản | Không đồng nghĩa cho phép thực thi code bất kỳ |
| D1 — Internal | Chỉ dành cho nội bộ | Log vận hành đã loại thông tin mật | Cần access controls và retention |
| D2 — Confidential | Bí mật kinh doanh hoặc dữ liệu cá nhân có yêu cầu bảo vệ | Hồ sơ khách hàng, billing metadata | Encryption/least privilege, hạn chia sẻ |
| D3 — Restricted | Dữ liệu cực nhạy cảm hoặc quyền có thể gây hậu quả rất lớn | Khóa ký, KMS admin, dữ liệu quan trọng được quy định | Segregation mạnh, approval, quan sát và response cao |

Đây là **nhãn bài học**, không phải hệ phân loại chính thức của bất kỳ tổ chức nào. GDPR, HIPAA, PCI DSS, quy định nội địa hoặc hợp đồng có thể bổ sung nghĩa vụ và phạm vi; không suy rằng chỉ gán D2/D3 đã đạt compliance. Secrets như tokens/private keys thường được xử lý theo chính sách riêng và tránh đưa raw values vào log/manifest.

### 3.2. Tác động phải xét CIA và phạm vi

**Confidentiality:** Lộ credentials, PII, dữ liệu tenant/khách hàng.  
**Integrity:** Thay image/DB/transactions, thay policy, ký artifact giả.  
**Availability:** Mất năng lực compute, storage, cluster control plane, toàn dịch vụ.  
**Blast radius:** Một Pod, namespace, tenant, Node pool, cluster, cloud account hoặc supply chain downstream.  
**Obligations:** Hợp đồng/SLO, pháp luật, khả năng báo cáo sự cố và chi phí khôi phục.

Một workload D0 nhưng có RoleBinding cho phép sửa `clusterrolebindings` có **impact rất cao** do quyền của nó, không bị xếp thấp chỉ vì dữ liệu vào là public.

### 3.3. Giá trị mặc định không xóa nhiệm vụ xác minh

Đối tượng vừa tạo chưa có owner hoặc data classification không được mặc định vào D0 hay “low risk”. Ghi **UNKNOWN** và chặn đường triển khai nhạy cảm cho đến khi có owner, classification và quyền đã được kiểm. Nếu cần phát triển nhanh, dùng namespace sandbox cách ly, service account không quyền, dữ liệu giả và đường mạng tối thiểu.

## 4. Phân loại mức tin cậy theo bằng chứng

Mức tin cậy là **mức bảo đảm đã xác minh ở một trust boundary**, không phải lời khen cho nhà cung cấp hoặc đội phát triển.

### 4.1. Mô hình T0–T3 tham khảo

| Mức | Định nghĩa có điều kiện | Ví dụ bằng chứng | Quyết định mặc định |
| --- | --- | --- | --- |
| **T0 — Unknown/Unverified** | Không xác định được source, signer, runtime boundary, hoặc nguồn có dấu compromise | Image `latest` từ registry tùy ý, node không rõ image/identity | Không cho production nhạy cảm; chỉ đánh giá trong quarantine/sandbox |
| **T1 — Identified** | Có owner, nguồn và version; đã kiểm baseline tối thiểu nhưng thiếu assurance đầy đủ | Image từ approved registry và immutable digest, CI/source identified nhưng attestation chưa đầy đủ | Chỉ workload phù hợp với blast radius thấp, tách quyền nghiêm ngặt |
| **T2 — Verified** | Có chain of evidence đúng policy từ source/build/digest/signature, security config/node identity và kiểm runtime/monitoring | CI provenance, signer được phép, SBOM/scan gate, Pod restricted, node pool được quản trị | Eligible cho workloads yêu cầu kiểm soát tăng cường khi risk gates PASS |
| **T3 — High assurance** | Đáp ứng T2 cộng cô lập/identity/integrity/monitoring đặc biệt theo yêu cầu tài sản | Independent trust roots, dedicated hardened pool, strong IAM/data controls, attestation nếu nền tảng hỗ trợ | Dành cho critical assets, nhưng vẫn cần threat monitoring và response |

**Không bắt buộc công nghệ attestation ở mọi T3** nếu nền tảng không hỗ trợ; khi policy quy định attestation mà không có, phải ghi control gap và **NO-GO/exception có quyền**, không tự gọi Node T3. Attestation nếu có cũng phải kiểm verifier/measurement/nonce/trust roots chứ không tin một Boolean trên label.

### 4.2. Trust tier không gắn vĩnh viễn vào image hoặc Pod

Một image digest có thể được verify T2 lúc phát hành nhưng:

- Signing key/CI builder bị lộ → phải **hạ assurance** của release liên quan, điều tra phạm vi.
- Xuất hiện CVE đang bị khai thác → **rủi ro tăng** dù digest và chữ ký không đổi.
- Pod nhận Secret/cluster-admin mới → trust về nguồn image không đổi, nhưng **exposure và residual risk** tăng.
- Node pool mất runtime sensor/attestation hoặc bị nghi compromise → mức bảo đảm của **runtime boundary** giảm, dù container image vẫn signed.

Vì vậy hệ thống cần các dimensions riêng (artifact, deployment configuration, workload identity, node/runtime, data controls, telemetry) rồi dùng **minimum required assurance** và hard gates cho từng use case. Không dùng điểm trung bình để che một thành phần nghiêm trọng bị thiếu.

### 4.3. Ví dụ vector assurance thay cho “điểm tin cậy” duy nhất

~~~yaml
workload: billing-api
environment: training
assurance:
  source_build: T2
  image_signature: T2
  pod_policy: T2
  node_runtime: T1
  workload_identity: T2
  data_protection: T3
  monitoring: T2
decision:
  required_minimum: T2
  outcome: NO_GO
  reason: node_runtime_below_required_assurance
~~~

Đây là **mẫu hồ sơ bài học**, không phải CRD hoặc AdmissionPolicy có sẵn. Điểm cốt lõi: năm thành phần đạt T2/T3 **không bù được** một Node runtime chỉ T1 khi use case yêu cầu tối thiểu T2.

## 5. Mô hình phân loại rủi ro cụ thể và giới hạn

### 5.1. Ma trận impact × likelihood 4×4

Mô hình thử nghiệm dùng hai trục từ 1 đến 4:

**Impact:** 1 = cục bộ/ít gián đoạn; 2 = service/nhóm nhỏ; 3 = dữ liệu/hệ thống nhạy cảm hoặc tenant nhiều; 4 = tài sản thiết yếu, cluster/cloud/supply chain hoặc hậu quả nghiêm trọng.  
**Likelihood:** 1 = khó với controls được kiểm; 2 = có khả năng; 3 = dễ trước exposure/weak control; 4 = hiện hữu hoặc dễ bị khai thác theo evidence. Đây là thứ tự để triage, **không phải xác suất thống kê**.

| Likelihood ↓ / Impact → | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 4 — Rất cao | 4 (R2) | 8 (R3) | 12 (R4) | 16 (R4) |
| 3 — Cao | 3 (R1) | 6 (R2) | 9 (R3) | 12 (R4) |
| 2 — Trung bình | 2 (R1) | 4 (R2) | 6 (R2) | 8 (R3) |
| 1 — Thấp | 1 (R1) | 2 (R1) | 3 (R1) | 4 (R2) |

Quy ước demo cho `score = impact × likelihood`: R1 = 1–3; R2 = 4–6; R3 = 7–9; R4 = 10–16. **Không áp thẳng những ngưỡng này vào tổ chức**. Impact/likelihood thường không tuyến tính, xác suất hiếm có hậu quả lớn không được tự coi nhẹ; cần hard overrides.

### 5.2. Hard override phải vượt bảng điểm

Không cho score nhỏ bỏ qua các tình huống:

- Workload hoặc Node có bằng chứng **compromise đang tiếp diễn**.
- Artifact có source/signer không được verify hoặc CI/key bị nghi chiếm.
- Yêu cầu privileged/hostPath/runtime socket ngoài approved platform exception.
- Identity được cấp cloud admin, Kubernetes cluster-admin hoặc quyền đọc hàng loạt Secrets.
- Tenant code không được review chạy chung ranh giới với dữ liệu/credentials nhạy cảm.
- Log/audit/control plane đang mất dữ liệu quan trọng trong môi trường cần phát hiện.
- Nguy cơ safety/law/contract yêu cầu kiểm soát nghiêm hơn.

Đây là **policy fail-closed hoặc escalation**, không phải cộng vài điểm rồi lấy trung bình. Nếu không đủ evidence, ghi `UNKNOWN`, không giả lập likelihood=1 để ra R1.

### 5.3. Rủi ro theo kịch bản, không chỉ theo tên workload

Một workload có thể chứa nhiều kịch bản:

| Kịch bản | Impact | Likelihood | Phân loại minh họa |
| --- | --- | --- | --- |
| Job chuyển ảnh công khai bị dừng 5 phút | 1 | 2 | R1 |
| Public web service bị RCE qua dependency có PoC | 3 | 3 | R3 |
| CI runner PR ngoài được mount runtime socket trên Node dùng chung | 4 | 4 | R4 + hard override |
| ServiceAccount có quyền Secret namespace rộng bị token leak | 4 | 3 | R4 |
| Internal exporter có quyền read metrics và không có secrets | 2 | 2 | R2 |

Sử dụng **risk scenario cao nhất có liên quan** để định hướng hard controls; có thể tổng hợp thêm về tác động và business portfolio nhưng không lấy trung bình làm mất kịch bản R4.

## 6. Ánh xạ phân loại thành security profiles thực thi được

### 6.1. Từ hai chiều sang quyết định

Quy trình quyết định:

1. **Xác nhận môi trường và owner:** Production, staging, sandbox, dữ liệu thật hay giả; xác định team chịu trách nhiệm.
2. **Liệt kê kịch bản rủi ro:** Asset, data D0–D3, external exposure, untrusted code, privileges, multi-tenancy, likelihood và impact.
3. **Xếp R1–R4:** Theo kịch bản và override; không bỏ qua unknowns.
4. **Đánh giá assurance T0–T3 theo từng trust boundary:** Source/build, image, Pod policy, identity, Node/runtime, data và monitoring.
5. **Áp profile/hard gates phù hợp:** Nếu thiếu yêu cầu tối thiểu, `NO-GO`, hoặc đánh giá trong sandbox cách ly; không “tăng điểm trust” bằng tuyên bố.
6. **Tính residual risk:** Chỉ ghi lợi ích giảm rủi ro với control đã được test và còn hiệu lực; risk owner phê duyệt.
7. **Giám sát và tái đánh giá:** On change, new CVE, token exposure, Node image drift, data classification change hoặc hết exception.

### 6.2. Bốn profiles minh họa

| Profile | Ví dụ phạm vi | Yêu cầu điển hình | Quy tắc quan trọng |
| --- | --- | --- | --- |
| **G0 — Quarantine/Experiment** | T0 code/artifact chưa verify, untrusted CI job | Dữ liệu giả, credentials rỗng/tối thiểu, ephemeral runner/Node pool cách ly, không route tới production | Không “nới” Node bảo mật chỉ để job lạ chạy |
| **G1 — Baseline controlled** | R1–R2 production workload đã có owner và evidence tối thiểu theo policy | Reviewed source, immutable image, restricted Pod controls, least privilege, logs, admission | Không cho T0 source chạy production |
| **G2 — Enhanced** | R3, D2, public ingress, multi-tenant exposure đáng kể | Verified digest/signature/provenance, strict identity/egress, dedicated security monitoring, strong policy/review | Cần evidence cho mọi trust boundary trọng yếu |
| **G3 — High assurance/critical** | R4, D3, supply-chain signing, high-impact operators hoặc untrusted code có host blast radius | Separation/strong sandbox or dedicated hardened pool, high-assurance identity/keys, strict approval, independent monitoring, fail-closed gates | Nếu không có assurance yêu cầu, không cấp quyền lên production |

**G0 không phải “mức rủi ro thấp”.** Nó là **quarantine profile cho nguồn chưa đủ tin**. Một untrusted job có thể R4 nhưng bắt buộc G0 isolated execution cho tới khi xác minh được đường triển khai hoặc giới hạn tác hại. Một platform agent có host capabilities có thể cần G3 dù chỉ chạy một container.

### 6.3. Bảng đối chiếu minh họa R–T–G

| Use case | Rủi ro | Evidence hiện có | Gợi ý xử lý |
| --- | --- | --- | --- |
| Public image processing, source đã review, Pod không có secrets | R1–R2 | T2 source/image/policy, T2 node | G1, theo dõi và patch bình thường |
| Production API với PII, external ingress | R3 | T2 artifact, T2 policy/IAM, T1 node | **NO-GO** cho prod cho tới khi Node đủ control; không lấy trung bình |
| Public PR CI runner thực thi mã chưa tin | R4 | Code T0, sandbox/Node verified T3 | G0 cách ly mạnh; code chưa được công nhận là trusted |
| Registry signing/CI release controller | R4 | T3 signing/CI, T2 host, log gap | **NO-GO/critical gap**, bù bằng assurance ở host/audit theo policy |
| Internal metric exporter với quyền admin vô tình | R4 do privilege override | Image T2, IAM config quá quyền | Thu hồi quyền, không coi là G1 chỉ vì internal |

**Không có tiêu chuẩn chung rằng R3 luôn đòi T2 hay R4 luôn T3.** Bảng này là decision policy luyện tập; tổ chức quy định mandatory controls theo luật/criticality, assurance gap và khả năng kỹ thuật. Với yêu cầu không thể đáp ứng, cần risk-owner decision và phương án thay thế có kiểm, không tự thay định nghĩa tier.

## 7. Baseline không được miễn trừ bởi mức rủi ro thấp

Một profile tối thiểu cho workloads ứng dụng container (trừ ngoại lệ nền tảng đã được review) thường bao gồm:

- **Build:** Protected source/branch, dependency pinning phù hợp, CI identity không dùng credential dài hạn, reproducible/verifiable provenance khi policy yêu cầu.
- **Image:** Chọn minimal base, không nhúng Secret, scan CVE và SBOM, version/digest rõ, registry ACL; không dùng `latest` như bằng chứng.
- **Registry:** Least-privilege push/pull, phân biệt publisher và consumer, log push/tag/delete, xử lý key/signing compromise.
- **Pod:** Non-root khi ứng dụng hỗ trợ, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` nếu không cần quyền bổ sung, seccomp `RuntimeDefault`, tránh privileged/host namespaces/hostPath.
- **Identity:** Dedicated ServiceAccount, hạn RBAC, `automountServiceAccountToken: false` nếu không cần API token, hạn cloud IAM/federation.
- **Network/data:** Chỉ cho lưu lượng/phạm vi dữ liệu cần thiết; Secret manager, encryption, storage ACL và retention.
- **Platform:** Chạy trên nodes/kernel/runtime được quản trị, có patch/hardening, không dùng Node mất kiểm.
- **Observability:** Pod/CRI/host logs, API audit và alert coverage phù hợp, có retention/PII redaction và incident owner.
- **Recovery:** Có nguồn image/config đáng tin để thay thế, test rollback không quay về vulnerable release, xử lý credentials khi có exposure.

Nếu một sản phẩm không thể chạy với tiêu chuẩn này do kỹ thuật, yêu cầu **exception scoped và compensating controls**; không âm thầm xếp R1 để khỏi bị áp chính sách.

### 7.1. Điều kiện bắt buộc khác điều kiện theo profile

| Control | Baseline | Tăng cường ở G2/G3 |
| --- | --- | --- |
| Image identity | Owner, digest hoặc immutable release reference theo policy | Verified signature/attestation và issuer identity, protected registry |
| Dependency hygiene | SBOM/scan, xử lý critical findings có SLA | Provenance checks, policy exceptions chặt, independent promotion gates |
| Pod permissions | Không privileged/hostPath mặc định; least privilege | PSA Restricted, fine-grained policy fields, sandbox/attested pool khi cần |
| Identity | SA/IAM scoped, rotated secrets, no raw token logs | Per-workload federation, short-lived credentials, approval cho sensitive access |
| Network | Least-needed ingress/egress & segmentation theo capability CNI | Default-deny + explicit peer/DNS/egress gateway, stronger mTLS/isolation |
| Storage | PVC/CSI access đúng owner, encrypted khi yêu cầu | Key separation, immutable backups, restore drill, multi-writer fencing |
| Monitoring | Logs/events/audit source health và owner | Runtime process/FIM alerts, independent telemetry, faster response |
| Change control | Reviewed release, audit trails | Separation of duties, two-person approval cho high-impact controls |
| Recovery | Tested rollout/rollback | Node/identity/cluster trust re-establishment, forensic chain of custody |

Một vài controls tăng cường vẫn có thể là **bắt buộc ở G1** do luật/contract/threat model. Bảng mang tính phân lớp, không giới hạn tối đa bảo vệ được áp.

## 8. Chuỗi tin cậy supply chain tương ứng với mức rủi ro

### 8.1. Bằng chứng từ source đến image

~~~mermaid
flowchart LR
  S["Reviewed source / commit"] --> C["Trusted CI builder"]
  C --> B["SBOM + vulnerability scan"]
  C --> P["Build provenance / attestation"]
  B --> I["OCI immutable digest"]
  P --> I
  I --> R["Protected registry"]
  R --> V["Signature + identity verification"]
  V --> A["Admission / promotion gate"]
  A --> W["Kubernetes workload"]
~~~

Từng bước phải xác định nguồn trust:

1. **Source Git:** Ai được merge, branch protection, signed commits có được yêu cầu không, submodules/dependencies và runner trust.
2. **Builder:** Build workflow/runner identity, artifact identity, inputs/materials, provenance format và tamper protection.
3. **SBOM/vulnerability:** Components và CVE policy tại thời điểm kiểm; kiểm exemptions có owner/TTL, không chỉ một nhãn “PASS”.
4. **Digest:** OCI image index/manifest, platform architecture; tag mutable không thay thế digest.
5. **Signature:** Kiểm signer identity/issuer, trust roots, key rotation/revocation và verification behavior, không chỉ “có chữ ký”.
6. **Registry:** Authorized publisher, tag immutability nếu dùng, retention và audit của push/delete/replication.
7. **Deployment/admission:** Mapping từ approved artifact tới workload, protected CI promotion, immutable reference.
8. **Runtime:** Node thực có imageID nào, process/volume/identity có giữ policy sau deploy không.

### 8.2. Một chữ ký không thay được rủi ro ứng dụng

Image có digest và Cosign signature đúng signer vẫn có thể:

- Bị khai thác qua CVE vừa có PoC sau release;
- Chứa logic độc hại từ source đã được attacker merge bằng quyền hợp lệ;
- Nhận cloud IAM quá quyền hoặc chạy với host mount/privileged;
- Được triển khai lên Node/kernel/CRI bị compromise;
- Kết nối tới backend dữ liệu không được phân quyền.

Chữ ký chứng minh **claim xuất xứ/integrity theo trust policy**, không bảo đảm “an toàn tuyệt đối”. Định kỳ đánh giá lại khi CVE/advisory, signing-key incident hoặc trust requirements thay đổi.

### 8.3. Cấu hình mô tả policy cho release

~~~yaml
release_id: billing-api-2026-training
source_commit: reviewed-commit-123
artifact:
  image: registry.example.invalid/billing/api
  digest: sha256:<APPROVED_REAL_DIGEST>
  platform: linux/amd64
  signature:
    required: true
    issuer: approved-ci-oidc-issuer
    identity: approved-release-workflow
  provenance:
    required: true
    builder: approved-builder
  sbom:
    required: true
  vulnerability_policy: versioned-policy-id
target:
  cluster: training-cluster
  risk: R3
  profile: G2
  required_assurance: T2
  approval_ticket: SEC-TRAINING-123
~~~

Đây là **policy document minh họa**, không phải file cấu hình chạy trực tiếp của Cosign/Kyverno/Flux hay CRD Kubernetes. Các chuỗi placeholder không thể verify. Trong hệ thống thật, công cụ verifier cần kiểm signature/attestation bằng trust root đúng và trả evidence có thể audit; không tin một YAML do user tự gõ `required: true` làm bằng chứng đã verify.

## 9. Rủi ro identity, secrets và blast radius

### 9.1. Quyền thường quyết định impact hơn tên workload

Một ServiceAccount có quyền `get pods` trong namespace không tương đương một ServiceAccount có `list secrets`, `create pods/exec` hoặc quyền patch ClusterRoleBinding. Cloud role với `s3:*`, KMS decrypt/sign hoặc sửa node groups có thể tạo blast radius vượt cluster. Phân loại phải hỏi:

- Kubernetes verbs/resources/subresources nào được cấp? Namespace-scoped hay cluster-scoped?
- Có `impersonate`, cấp rolebinding, CSR, admission webhook, debug/exec hoặc edit Secret không?
- Cloud IAM grants, STS/federation, KMS keys, metadata endpoint và workload identity binding?
- Secret có được mount toàn bộ namespace hoặc chỉ đúng Secret/key cần thiết?
- Token TTL/audience, issuer, auto-mount, rotation và khả năng thu hồi khi bị lộ?
- Một container bị chiếm có thể tác động tới tenant/Node/registry/CI nào khác?

### 9.2. Access decision dựa trên cả principal và target

| Trường hợp | Rủi ro nổi bật | Chính sách thực hành |
| --- | --- | --- |
| App chỉ phục vụ ảnh D0, không cần Kubernetes API | Token không cần thiết dễ bị lộ vô ích | `automountServiceAccountToken: false` |
| API D2 cần đọc một Secret cụ thể | Lộ token → đọc nhiều Secret nếu RBAC rộng | Dedicated SA, resourceNames khi phù hợp, scoped RBAC và audit |
| CI job chạy untrusted code | Attacker có thể đọc injected credentials | Không truyền secrets vào PR jobs, ephemeral isolated worker |
| Release controller ký image | Signing key có impact supply chain | Isolated signing service, short-lived OIDC, separation of duties |
| Node agent có host access | Runtime/Node/cloud privilege rộng | Image/provenance bảo đảm cao, dedicated identity, exceptions review |

**Lưu ý Kubernetes RBAC:** `resourceNames` có thể giới hạn một số actions trên resources cụ thể, nhưng không hỗ trợ mọi trường hợp list/watch theo cách tương tự; cần kiểm API/RBAC semantics. Không giả định một mẫu Role có `resourceNames` là đủ cho mọi request hoặc thay được admission.

### 9.3. Secrets là nghĩa vụ bảo vệ xuyên vòng đời

Không ghi token/private keys trong image layers, Git, `docker inspect` output được chia công khai, log body, incident ticket hoặc SBOM. Dùng Secret manager/KMS, short-lived identities và redaction; giới hạn ai có thể `get pods/log` vì app có thể vô tình log Secret. Nếu token đã lộ, **rotate/revoke tại issuer và downstream systems**, đừng chỉ xóa Pod; credentials/STS sessions có thể còn hiệu lực.

## 10. Mức độ cô lập: namespace, Node, RuntimeClass và data

### 10.1. Namespace không phải hypervisor boundary

Kubernetes namespace cung cấp ranh giới API/resource ownership, RBAC quota và policy matching; **không** tự cho isolation mạnh giữa tiến trình trên cùng kernel. Các Pods cùng Node chia sẻ kernel và nhiều platform agents. Với untrusted tenants/codes:

- Sử dụng Node pools riêng hoặc sandbox runtimes hỗ trợ cô lập bổ sung khi threat model yêu cầu.
- Ngăn privileged/hostPath/hostPID/hostNetwork, service account quá quyền và runtime socket.
- Giới hạn network ingress/egress, metadata service, cross-namespace discovery và storage access.
- Phân tách CI/release signer và workload secrets khỏi untrusted compute.
- Kiểm RuntimeClass handler thực đã cài và được enforce, không chỉ một chuỗi trong PodSpec.

Dedicated Node pool có thể giảm blast radius nhưng không thay cho hardening của cloud account, cluster control plane, CNI/CSI, IAM hoặc firmware/kernel. Runtime sandbox cũng có limitations/versions/guest visibility riêng, cần test compatibility/monitoring.

### 10.2. Chia sẻ workload ở mức R4 mà code T0

CI runner với nguồn PR không trusted:

1. Không mount Docker/containerd socket hay hostPath, không dùng privileged cho app code.
2. Không chạy cùng node với workload chứa dữ liệu restricted trừ khi boundary được thiết kế/đánh giá thích hợp.
3. Không cấp publish/sign/registry credentials cho PR không được review; secrets chỉ cấp ở protected workflow.
4. Dùng ephemeral runner, sandbox runtime/VM isolation hoặc dedicated pool theo threat model.
5. Giới hạn outbound network và time/resources; theo dõi process/network/audit, không dựa một scanner.
6. Sau job, xóa/replace runner theo policy và kiểm không có trạng thái chia sẻ tiếp tục tồn tại.

**Không đưa untrusted code vào G1 chỉ vì image được build bởi CI có chữ ký.** Chữ ký của build pipeline không làm code PR trở thành code đã được security review.

## 11. Kubernetes Pod Security Standards và profile theo namespace

### 11.1. PSS khác với bảng R–T–G

Kubernetes **Pod Security Standards (PSS)** xác định ba mức: `Privileged`, `Baseline` và `Restricted`. Đây là các chuẩn ràng buộc **Pod security fields**, không phải hệ phân loại R1–R4 hay assurance T0–T3 của bài:

| Mức PSS | Ý nghĩa | Không được hiểu thành |
| --- | --- | --- |
| Privileged | Không áp ràng buộc PSS theo profile đó | “Đã kiểm nên an toàn”; mức này ít bảo vệ nhất |
| Baseline | Ngăn các kiểu nâng quyền/host access thường gặp, cho phép tính tương thích rộng hơn | Trust tier tương đương R2 hoặc policy image signature |
| Restricted | Ràng buộc nghiêm hơn về uid, privileges, seccomp, capabilities, volume/host access | Toàn bộ Pod/Node/identity/network/data đều đã an toàn |

**Pod Security Admission (PSA)** dùng namespace labels để chọn `enforce`, `warn`, `audit` và có thể pin phiên bản policy bằng `pod-security.kubernetes.io/enforce-version`. Không có một label PSA sẵn tương đương `G3` hoặc `R4`; cần thêm admission policies, RBAC/IAM, NetworkPolicy, node placement và runtime controls.

### 11.2. Ví dụ namespace cho ứng dụng G2/G3

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-restricted
  labels:
    owner: payments-security-team
    security.example.invalid/risk-profile: G2
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

**Cảnh báo:** Label `security.example.invalid/risk-profile` do chúng ta tự đặt **không có cơ chế enforce sẵn**; nếu bất kỳ người có quyền sửa Namespace nào có thể đổi label, chúng cũng không phải căn cứ trust. Muốn profile governance có hiệu lực, admission/IaC/RBAC phải bảo vệ label và kiểm matching. PSA `audit` không tự bật Kubernetes API audit sink; hai cơ chế không được đánh đồng.

### 11.3. Tại sao Namespace riêng cho policy profile?

PSA `enforce` được áp ở **namespace level**, không chọn riêng theo từng Pod/Deployment chỉ vì annotation risk tier. Nếu workloads có nhu cầu khác nhau, thiết kế namespaces hoặc policy layer khác theo ownership và risk. Với platform agents cần host access, dùng **platform-controlled namespace** và exception hẹp ở policy layer phù hợp, không tắt Restricted cho toàn namespace chứa ứng dụng.

**Không được** đưa agent thực sự cần quyền host vào một tenant namespace rồi đổi toàn namespace sang `privileged` để nó chạy. Điều đó có thể tạo cửa mở cho mọi Pod khác trong namespace.

### 11.4. PSA không đủ để bảo đảm G3

Restricted không tự kiểm:

- OCI image **đã ký** hay chưa, signer identity và builder provenance;
- Kubernetes ServiceAccount có quyền đọc nhiều Secrets hay không;
- Node image/golden build, kubelet/kernel/CRI integrity hoặc attestation;
- Egress ra Internet, cloud IAM metadata endpoint, DNS, TLS/mTLS;
- Dữ liệu PVC/Secret/CSI volumes có được phân loại, encryption và backup đúng không;
- Runtime process thực hiện bất thường hoặc application logic bugs.

Để kiểm các phần này cần **chính sách bổ sung với công cụ phù hợp**, không ghi “PSA Restricted = high assurance” trên bảng risk.

### 11.5. ValidatingAdmissionPolicy, policy engines và boundaries

Kubernetes ValidatingAdmissionPolicy sử dụng CEL để kiểm những điều kiện dựa trên object/request và các API fields hỗ trợ; nó hữu ích cho các ràng buộc như registry allowlist hoặc một subset của PodSpec. Những yêu cầu verify chữ ký/provenance/attestations thông qua network thường cần **verifier/admission architecture riêng** (ví dụ policy engine và image verifier phù hợp), không giả định một CEL expression có thể gọi registry hoặc xác minh chữ ký trực tiếp.

Nếu dùng Kyverno, Gatekeeper, OPA, custom webhooks hay image admission controller, phải xem **phiên bản, quyền, fail-open/fail-closed policy, exclusions, timeouts, availability** và upgrade path. Exception governance cần kiểm cả cấu hình của policy engine, không chỉ Pod manifests.

## 12. Risk-based network, data, resource và availability controls

### 12.1. Network isolation

Kubernetes NetworkPolicy bản chuẩn mô tả ingress/egress theo Pod/namespace selectors, IPBlock và ports với **CNI hỗ trợ enforcement**. Có object NetworkPolicy không chứng minh CNI thực thi đúng. NetworkPolicy không cung cấp FQDN-aware rules trong API chuẩn; giải pháp DNS-aware egress cần extension/proxy/firewall tương ứng.

| Profile | Hướng kiểm soát network | Kiểm chứng |
| --- | --- | --- |
| G0 | Block truy cập nội bộ/metadata/production secrets; egress gần như bằng 0 trừ dependencies đã phê duyệt | Sandbox flow/egress test, Node isolation |
| G1 | Chỉ exposed ports và dependencies cần; service-to-service auth | CNI coverage, ingress/egress inventory |
| G2 | Default-deny trên phạm vi phù hợp, explicit egress/DNS, mTLS khi cần | Positive/negative connectivity tests, flow logs |
| G3 | Dedicated segmentation, controlled egress gateway hoặc account/VPC separation theo threat model | Independent network/cloud evidence, incident drills |

DNS, metrics, health probes, CNI/CSI control traffic và registry pulls có thể cần ngoại lệ; phải xác định chính xác nguồn/đích/port, tránh tắt toàn bộ NetworkPolicy để Pods “Ready”. Một default-deny sai có thể gây outage; rollout theo pha, test canary và rollback.

### 12.2. Storage và data controls

Những yêu cầu theo data sensitivity/trust tier:

- PVC/CSI volumes có owner, namespace/tenant binding, correct access modes và explicit mounting;
- Encryption at rest/in transit theo chính sách, KMS key separation và hạn IAM;
- Pod/volume/file-system `readOnly` khi nghiệp vụ cho phép, không dùng writable hostPath làm shortcut;
- Backup/restore drills, retention, object versioning và data integrity checks;
- Đối với DB/writers, storage fencing/quorum và split-brain prevention trong node replacement;
- Ghi rõ shared storage có thể tồn tại qua Pod/image replacement, không coi Pod mới là “trạng thái dữ liệu sạch”.

**RWO ≠ chỉ một Pod:** `ReadWriteOnce` ràng buộc theo node, có thể có nhiều Pods trên cùng node dùng một volume; `ReadWriteOncePod` có semantics riêng với CSI support. Access modes không tự thay application-level fencing.

### 12.3. Resource availability và DoS

Một workload dùng mã ít tin cậy nhưng không có limits/quota có thể làm cạn CPU, memory hoặc ephemeral storage trên Node/cluster. Profile quản trị cần:

- Requests/limits phù hợp workload, quota/LimitRange cho tenant, capacity isolation;
- PodDisruptionBudget/replicas cho dịch vụ critical; hiểu PDB không thay node failure response;
- Autoscaling/SLO/backpressure, timeout/rate limiting, storage quota;
- Scheduler placement và dedicated pools khi impact cao;
- Đánh giá noisy-neighbor và volumetric denial of service.

Không dùng CPU/memory limits như một biện pháp ngăn mọi container escape; chúng giảm **một phần availability risk**, không bảo đảm confidentiality/integrity.

### 12.4. Độ phơi nhiễm công khai không đồng nghĩa high trust

Public web application có thể dùng signed image T2 nhưng phục vụ input từ attacker mỗi giây. Risk profile phải xét WAF/rate limiting, authenticated endpoints, SSRF/egress controls, CVE patch SLA, logs/anomaly alerts và dữ liệu truy cập. Mức assurance của artifact và tần suất tiếp xúc attacker là **hai trục khác nhau**.

## 13. Quản trị Node/runtime profile và placement

### 13.1. Node image là một phần của quyết định trust

Pod image đã ký chạy trên Node/kernel/CRI bị nghi chiếm không đủ an toàn. Dành cho G2/G3:

| Hạng mục | Ví dụ bằng chứng yêu cầu |
| --- | --- |
| Base OS/golden image | Approved image ID/checksum/provenance, OS patch version |
| Kernel/kubelet/CRI/OCI runtime | Inventory và supported versions, vulnerability policy |
| Launch template/cloud identity | Reviewed IaC, instance role, metadata exposure, bootstrap chain |
| Node agent policy | CNI/CSI/logging/security agents healthy, required LSM/seccomp |
| RuntimeClass/sandbox | Handler available, configured, actual Pods use intended isolation |
| Attestation khi dùng | Trusted verifier, measurements, nonce/policy, trust roots |
| Scheduling controls | Node labels/taints/tolerations được quản lý từ nguồn đáng tin |
| Incident recovery | Có khả năng cordon/quarantine/fence/rebuild Node từ verified image |

Node `Ready` báo kubelet health, **không** là chứng thư rằng firmware, signing keys hay host processes không bị xâm nhập.

### 13.2. Đặt workload trên trusted pool

Với workload sensitive, `nodeSelector`/nodeAffinity và taints/tolerations hữu ích để đặt Pod lên Node pool phù hợp. Tuy vậy:

- Một Pod creator có thể tự đặt tolerations, nodeName hoặc selectors nếu không có admission ràng buộc.
- Node labels có thể không đáng tin nếu kubelet/tenant có quyền tự sửa label đó; cần scheme bảo vệ như NodeRestriction/prefix phù hợp và platform-controlled labeling.
- `spec.nodeName` có thể bỏ qua scheduler selection thông thường; policy phải xét đường này.
- RuntimeClass name không chứng minh sandbox thực hoạt động; cần Node/runtime handler evidence và negative tests.

**Placement claim không được tự chứng minh bằng nhãn một chiều.** Bảo vệ nguồn cấp labels, quyền API, admission và độc lập kiểm cluster/cloud inventory khi assurance yêu cầu.

### 13.3. Ví dụ PodSpec constrained để tham khảo

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: classified-api
  namespace: payments-restricted
spec:
  serviceAccountName: payments-api
  automountServiceAccountToken: false
  nodeSelector:
    security.example.invalid/trust-pool: verified-nodes
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/payments/api@sha256:<APPROVED_REAL_DIGEST>
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
~~~

**Đây là cấu trúc minh họa, không được apply nguyên xi:** Image digest placeholder không tồn tại; namespace/SA/Node label/registry credentials chưa tạo. Không có readiness probe, NetworkPolicy, TLS/data policy. Node selector key tự đặt **không phải protected label** nếu platform không bảo vệ; phải kiểm validation/ownership, còn những yêu cầu G3 như sandbox, dedicated nodes/identity/attestation không thể suy từ manifest này.

### 13.4. Platform components không phải “ngoại lệ tự động”

Một CNI/CSI plugin hoặc host-security DaemonSet có thể cần host mounts/capabilities, nhưng cần:

1. Inventory owner, scope của node/tenant, privilege/capabilities/paths cụ thể;
2. Signed/pinned image và source provenance, CVE patch/upgrade plan;
3. Dedicated ServiceAccount với RBAC/IAM tối thiểu và policy exceptions được version;
4. Node pool/namespace được platform bảo vệ, egress restrictions và logging;
5. Approval độc lập, expiry/review cadence và incident procedures.

Không cho đội ứng dụng self-declare `platform-agent: true` rồi bypass policy. Nếu agent nằm trong privileged namespace, tách đường deploy/permission để tenant không tạo được Pod tùy ý.

## 14. Quy trình đăng ký và phê duyệt workload theo risk tier

### 14.1. Hồ sơ bắt buộc của một workload

~~~yaml
schema_version: training-v1
workload_id: billing-api
owner_team: payments
environment: production
data_classification: D2
business_criticality: high
external_exposure: public-ingress
code_source: reviewed-company-repo
untrusted_code_execution: false
privileges:
  host_access: false
  cluster_admin: false
  cloud_admin: false
  secret_scope: billing-api-only
risk_scenarios:
  - scenario: exposed-api-rce
    impact: 3
    likelihood: 3
    preliminary_risk: R3
assurance:
  artifact: T2
  workload_policy: T2
  node_runtime: T2
  workload_identity: T2
  telemetry: T2
required_profile: G2
decision:
  status: PENDING_APPROVAL
  change_ticket: TRAINING-GOV-003
  security_reviewer: pending
  owner_acceptance: pending
  reevaluate_on:
    - source_or_image_change
    - privilege_or_data_change
    - new_exploited_vulnerability
    - assurance_evidence_expiry
~~~

Đây là **mẫu hồ sơ governance**, không phải Kubernetes policy resource. Giá trị tự khai cần được **đối chiếu** với Git/registry/CI/admission/cloud IAM và cơ chế review; nếu developer có quyền tự thay cả `impact`/`likelihood` và `status=APPROVED` thì chính governance model bị bypass.

### 14.2. Bốn trạng thái quyết định

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `APPROVED` | Đã đủ evidence và các mandatory gates đạt | Deploy/continue theo approved scope và monitoring |
| `CONDITIONALLY_APPROVED` | Có residual gap được phê duyệt có hạn và compensating controls | Chỉ vận hành trong scope/timebox, giám sát và plan sửa |
| `NO_GO` | Vi phạm hard gate hoặc không đạt điều kiện bắt buộc | Không promote/deploy; tìm biện pháp thay thế |
| `UNKNOWN/REVIEW` | Thiếu owner, evidence, classification hay nguồn telemetry | Không suy là APPROVED; yêu cầu điều tra/giới hạn sandbox |

**Một security hard gate bắt buộc không được vượt bằng chữ ký của chính người đề xuất**. Tổ chức phải định nghĩa ai được phép chấp nhận residual risk và điều kiện nào **không được override** (chẳng hạn hành vi bất hợp pháp, credentials không được bảo vệ hoặc node compromise đang tiếp diễn).

### 14.3. Phân tách trách nhiệm

| Vai trò | Trách nhiệm | Không nên tự phê duyệt |
| --- | --- | --- |
| Workload owner | Data/impact/exposure, architecture, business recovery SLO | Ngoại lệ bảo mật của chính mình không review |
| Platform/SRE | Namespace, Node/RuntimeClass, network/CSI, rollout, observability | Tự miễn trừ shared-host risks không có Security |
| AppSec/DevSecOps | Threat model, image/CI/signature, detection/controls, policy review | Business acceptance thay chủ sở hữu tài sản |
| IAM/Data owner | RBAC/cloud IAM, secrets and data classification | Privilege grant cho chính mình không kiểm độc lập |
| Risk/compliance officer | Risk appetite, contracts, exception governance, evidence retention | Khẳng định kỹ thuật “control PASS” khi chưa kiểm |
| Incident commander/Security IR | Compromise scope, containment, emergency access | Ký nhận clean bill mà không có evidence |

### 14.4. Tái phân loại là quá trình liên tục

Trigger reevaluation không chỉ là kỳ review quý:

- Deployment chuyển từ internal sang public ingress hoặc phục vụ dữ liệu D2/D3;
- Image/CI signing issuer, registry, Node pool hoặc RuntimeClass thay đổi;
- Container nhận thêm Linux capability, hostPath, ServiceAccount/cloud permissions;
- Multi-tenant workload bắt đầu chạy user code hoặc có external plugin;
- Critical CVE được khai thác, token leak, compromised signer/Node hoặc detection gap;
- App thêm PVC, KMS, external API dependencies hoặc dữ liệu đi sang region khác;
- Exception hết hạn, SLO/impact thực tế lớn hơn đánh giá ban đầu.

Một thay đổi **được phê duyệt kỹ thuật** vẫn có thể cần nâng risk tier. Không giữ điểm cũ chỉ vì đã từng đạt security gate sáu tháng trước.

## 15. Ngoại lệ, compensating controls và thời hạn hiệu lực

### 15.1. Ngoại lệ không phải một trust tier mới

Nếu app không chạy dưới Restricted vì cần một Linux capability đặc biệt, không đổi nó thành T3 hoặc R1 để làm nhãn “đẹp”. Giữ **mức rủi ro thực** và ghi exception cho một điều kiện **chính xác**, đã được risk/security owner phê duyệt. Ví dụ:

~~~yaml
exception_id: SEC-EXC-TRAINING-003
owner: platform-network-team
asset: node-agent
namespace: platform-agents
service_account: node-agent
policy_id: disallow-host-access
requested_deviation:
  type: hostPath_mount
  allowed_path: /var/log/containers
  access: readOnly
justification: approved-node-log-collector
compensating_controls:
  - pinned-signed-image
  - restricted-service-account
  - no-unrelated-host-mounts
  - platform-owned-namespace
  - runtime-audit-and-agent-health
ticket: SEC-CHANGE-123
approval:
  security_reviewer: approved-reviewer
  risk_owner: approved-owner
expires_at: "2027-01-15T00:00:00Z"
review_on:
  - image-change
  - mount-path-change
  - service-account-change
  - trust-boundary-change
~~~

Đây là **ví dụ dữ liệu hồ sơ**, không phải admission exception resource có hiệu lực. `readOnly` giúp giảm một dạng sửa dữ liệu nhưng **không** vô hiệu rủi ro đọc host logs/credentials; ví dụ chỉ khả dĩ khi host path, scope và data retention được duyệt. Platform system agents có thể cần exception nhưng phải nằm trong **đường triển khai riêng** với quyền RBAC/CI quản lý.

### 15.2. Điều kiện của một ngoại lệ được chấp nhận

| Điều kiện | Yêu cầu |
| --- | --- |
| Scope | Chính xác cluster/namespace/workload/SA/UID hoặc owner, action/field/path, release |
| Reason | Business/technical necessity, why safer alternative not viable |
| Owner | Người chịu rủi ro và người phê duyệt bảo mật độc lập |
| Expiry | Hạn rõ, tự hết hạn khi hệ thống cho phép; tránh exception vĩnh viễn |
| Compensating controls | Bằng chứng hoạt động của network/isolation/monitoring/IAM thay thế |
| Evidence | Ticket, test, audit logs, exception hit count và impacted assets |
| Re-evaluation triggers | Code/node/policy changes, incident, data shift, new CVE |
| Exit plan | Kế hoạch bỏ ngoại lệ, nguồn lực, kiểm thử rollback và deadline |

Không dùng wildcard như `namespace=*`, `serviceAccount=*` hoặc `all-registry-images` chỉ để giải quyết một Pod khó triển khai. Nếu có rủi ro bất hợp pháp hoặc control bắt buộc theo policy “no exceptions”, phải **NO-GO**.

### 15.3. Maintenance window và break-glass

Một bảo trì khẩn có thể cần thay policy trong thời gian giới hạn; yêu cầu break-glass:

1. Approval và người trực có thẩm quyền, identity ngắn hạn;
2. Phạm vi tài nguyên/field nhỏ nhất, ghi đầy đủ API/cloud audit;
3. TTL tự thu hồi, thông báo cho on-call/Security;
4. Không tắt toàn bộ audit/monitoring; chỉ giảm notification noise nếu cần nhưng giữ evidence;
5. Post-change review và chứng minh baseline/controls đã được phục hồi.

Một break-glass account **không** nên được dùng để bỏ qua code review hằng ngày hoặc tạo image không có provenance.

## 16. Đo hiệu lực governance, không chỉ đếm nhãn

### 16.1. Chỉ số phù hợp

| Metric | Ý nghĩa | Bẫy diễn giải |
| --- | --- | --- |
| Workloads classified (%) | Coverage owner/data/risk inventory | 100% nhãn không đồng nghĩa 100% nhãn chính xác |
| Assurance evidence completeness | Bao nhiêu nguồn build/image/node/IAM có evidence | Claim tự khai không phải verification |
| Hard-gate failure rate | Những yêu cầu bị chặn | Giảm về 0 có thể do policy bị disable |
| Exception count/age/expiry | Residual gaps có owner/TTL? | Nhiều ngoại lệ chưa chắc xấu nếu là remediation discovery |
| Critical privilege exposure | Số workloads có hostPath/privileged/cloud admin | Cần biết approved platform exceptions và node blast radius |
| Mean time to patch critical CVEs | Tốc độ xử lý lỗ hổng theo risk | CVE severity không bằng exploitability/risk context |
| Workloads outside verified pool | Sai lệch placement/trust tier | Node labels có thể bị tự khai, phải kiểm độc lập |
| Telemetry coverage/lag | Nguồn monitoring đủ để phát hiện? | No alerts không bảo đảm no threats |
| Incident impact/time-to-contain | Controls giảm hậu quả thực tế? | RTO/MTTR không thay security recovery |
| Risk classification churn | Bao nhiêu workloads đổi risk tier khi thay đổi | Ít thay đổi có thể do review không xảy ra |

Để đo precision/false negatives của detector, cần ground truth và incident review; không dùng số alert đơn thuần làm thước đo governance. Khi G2/G3 có diện tích thiếu dữ liệu audit, nên nâng priority khắc phục coverage thay vì ghi “không phát hiện vi phạm”.

### 16.2. Dashboard không phải nguồn chứng thực

Dashboard có thể truy vấn cached labels, stale admission reports hoặc SIEM với source outages. Muốn kết luận “profile PASS” cần một **decision record** có artifact release digest, policy version, Node/identity evidence và thời điểm kiểm; khi những evidence đó hết hạn hoặc source đổi, tự động chuyển trạng thái về **REVIEW/UNKNOWN** theo policy.

### 16.3. Evidence sampling và kiểm độc lập

Với asset critical, kiểm mẫu liên tục hoặc theo thay đổi:

- Rút một Pod UID thực và đối chiếu imageID với approved digest/platform index;
- Kiểm ServiceAccount RBAC/cloud IAM và sự hiện diện của mounted Secrets;
- Kiểm Node pool/image/RuntimeClass của Pod từ cloud/platform inventory;
- Kiểm negative admission test vẫn từ chối Pod đặc quyền;
- Kiểm pipeline không bị bypass bởi manual rollout, tag mutable hoặc missing signature;
- Kiểm source of logs và time/retention của API audit/runtime sensor.

Lấy bằng chứng **đúng quyền**, không cần đọc nội dung Secret hoặc chạy privileged forensic Pod để thu dashboard.

## 17. Tích hợp decision gates vào vòng đời sản phẩm

### 17.1. Trước build

Source owner cung cấp business impact, data classification, untrusted code exposure, threat scenarios, dependency requirements và initial risk profile. Security/AppSec review architecture nếu rủi ro cao. Nếu thiếu owner, source trust hoặc permissions, gắn **REVIEW/UNKNOWN**, không “tự động R1”.

### 17.2. Trong CI/CD

Chạy static checks cho container build:

- Không nhúng credential vào Dockerfile/ARG/ENV và artifact layers;
- Base image/dependencies từ nguồn phê duyệt, SBOM và vulnerability policy;
- Build provenance từ verified CI runner; registry push/signing identity tách PR jobs;
- Manifest policy cho SecurityContext, SA/RBAC, Node placement, volumes, image digest;
- Positive và negative tests cho từng hard gate; không chỉ test pass condition.

Một low-risk workload vẫn cần CI baseline. High-risk workload có thể cần independent approval và manual promote với release digest/ticket.

### 17.3. Admission và deploy

Admission nên kiểm:

1. Container registry/digest allowlist hoặc signed artifact theo công cụ verifier;
2. Namespace/SA/Pod policy, seccomp, capabilities, privileged/hostPath/host namespaces;
3. Node pool/RuntimeClass/taints và restrictions chống self-placement;
4. Object ownership, resource quota và NetworkPolicy baseline;
5. Exceptions có scope/TTL, record reason và owner.

**Không để admission phụ thuộc vào một annotation của chính app tự khai** mà không có cách xác minh nguồn, ví dụ `trusted=true`. Các trường metadata thuận tiện cho hiển thị nhưng phải được đối chiếu với decision store/CI/registry/cloud nguồn đáng tin.

### 17.4. Runtime và incident response

Sau khi Pod đã chạy:

- Runtime sensors/FIM, policy drift detection, API audit/cloud IAM/registry events và data access logs;
- Heartbeat/ingestion lag để phát hiện vùng mù;
- Gắn risk tier/asset owner vào alert routing, tránh cả false positives và bỏ lọt high-impact events;
- Khi nghi compromise, containment theo trust boundary, revoke secrets/IAM, thay image/node từ verified source;
- Sau sự cố, cập nhật threat model, assurance requirements và regression tests, không chỉ ghi “false positive”.

### 17.5. Khi gỡ bỏ workload

Governance không kết thúc khi Deployment bị xóa. Phải rà PVC/object storage, cloud roles, tokens, registry credentials, DNS/ingress, secrets, backups/retention và audit evidence. Một orphaned RoleBinding/Secret/KMS grant có thể giữ blast radius sau khi Pod biến mất.

## 18. Ranh giới giữa risk acceptance và security verification

Risk owner có thể chấp nhận một **rủi ro còn lại có giới hạn** theo chính sách, nhưng không thể bằng chữ ký thay đổi sự thật rằng:

- Không có dữ liệu audit vì backend đang mất logs;
- Chưa verify được image signer hoặc Node image;
- Pod đang dùng hostPath/runtime socket ngoài control cho phép;
- Token đã bị lộ và chưa xử lý;
- NetworkPolicy object tồn tại nhưng CNI không enforce.

**Decision nên biểu diễn hai trường riêng:**

~~~yaml
technical_evidence:
  image_signature_verified: true
  pod_pss_restricted: true
  node_provenance_verified: false
  logging_health: UNKNOWN
risk_decision:
  status: NO_GO
  reason:
    - node_provenance_missing
    - monitoring_source_unknown
  approving_authority: not_applicable_until_gates_pass
~~~

Đó là một hồ sơ **giả lập**, các boolean không phải verification tự động. Nếu một tổ chức có policy cho phép compensating controls ở một số gaps, trạng thái có thể là `CONDITIONALLY_APPROVED` nhưng phải ghi rõ lý do, scope, TTL, giảm thiểu và người phê duyệt. Không được đổi `node_provenance_verified: false` thành `true` để kết quả trông đẹp.

### 18.1. Ngăn conflict of interest

Không để cùng một người vừa:

- Tự gán data D0 và risk R1;
- Tự khai artifact/node T3;
- Tự tạo exception bypass image/Pod security;
- Tự xác nhận kiểm soát đạt và đóng incident.

Thiết kế approvals theo ownership: app owner xác nhận business impact, Security kiểm threat/hard gates, platform xác minh Node/network/isolation, IAM/Data xác minh quyền và dữ liệu, risk owner chấp nhận residual exposure. Automation chỉ thực thi chính sách đã review, không thay trách nhiệm của con người.

## 19. Lab A — phân loại R–T–G bằng JSON và kiểm GO/NO-GO offline

**Mục tiêu:** Dùng dữ liệu hoàn toàn giả lập để phân loại risk R1–R4, gợi ý profile G0–G3 và thực hiện hard-gate decisions theo **bằng chứng assurance T0–T3**. Tập kiểm thử phải chứng minh: một source không đáng tin chỉ được ở sandbox cách ly, một Pod production trên Node thiếu assurance không được promote, và một thiếu dữ liệu không thể tự biến thành APPROVED.

**Điều kiện:** Bash trên Linux/WSL, `jq` 1.6+ và quyền tạo một scratch directory trong `/tmp`. Không cần Docker, Kubernetes, cloud account hay secrets. **Mọi ID, scores và evidence trong lab là giả lập**; không đưa file này vào hệ thống admission production.

### Bước 1. Tạo thư mục lab riêng

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/governance-risk-lab.XXXXXX)"
cd "$LAB_DIR"
printf 'Training scratch: %s\n' "$LAB_DIR"
~~~

### Bước 2. Tạo sáu kịch bản để kiểm tính công bằng của rule

~~~bash
cat > cases.json <<'JSON'
[
  {
    "id": "static-public",
    "environment": "production",
    "data": "D0",
    "impact": 1,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T2", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "billing-node-gap",
    "environment": "production",
    "data": "D2",
    "impact": 3,
    "likelihood": 3,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T1", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "untrusted-pr-sandbox",
    "environment": "sandbox",
    "data": "D0",
    "impact": 4,
    "likelihood": 4,
    "untrusted_code": true,
    "host_access": false,
    "cluster_admin": false,
    "sandbox_isolated": true,
    "has_secrets": false,
    "network_egress": false,
    "assurance": {"artifact": "T0", "node": "T2", "identity": "T0", "monitoring": "T2"}
  },
  {
    "id": "privileged-proxy",
    "environment": "production",
    "data": "D0",
    "impact": 4,
    "likelihood": 4,
    "untrusted_code": false,
    "host_access": true,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T3", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "metrics-exporter",
    "environment": "production",
    "data": "D1",
    "impact": 2,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "node": "T2", "identity": "T2", "monitoring": "T2"}
  },
  {
    "id": "unknown-node",
    "environment": "production",
    "data": "D2",
    "impact": 3,
    "likelihood": 2,
    "untrusted_code": false,
    "host_access": false,
    "cluster_admin": false,
    "assurance": {"artifact": "T2", "identity": "T2", "monitoring": "T2"}
  }
]
JSON

jq -e '(type == "array") and (length == 6)' cases.json >/dev/null
echo "PASS: six synthetic scenarios parsed"
~~~

**Chú ý:** Trường `assurance` và `sandbox_isolated` ở đây do bài học giả lập, **không phải xác nhận cryptographic/runtime thật**. Production phải lấy trust evidence từ CI/registry/admission/cloud/telemetry và các owner phê duyệt riêng.

### Bước 3. Tạo policy decision logic minh họa

~~~bash
cat > classify.jq <<'JQ'
def risk($w):
  if (($w.impact | type) != "number")
     or (($w.likelihood | type) != "number")
     or ($w.impact < 1) or ($w.impact > 4)
     or ($w.likelihood < 1) or ($w.likelihood > 4)
  then "UNKNOWN"
  else
    ($w.impact * $w.likelihood) as $s
    | if $s <= 3 then "R1"
      elif $s <= 6 then "R2"
      elif $s <= 9 then "R3"
      else "R4" end
  end;

def missing_assurance($w):
  ($w.assurance | type) != "object"
  or ([ $w.assurance.artifact,
        $w.assurance.node,
        $w.assurance.identity,
        $w.assurance.monitoring ] | any(. == null));

def verified_for_production($w):
  ($w.assurance | type) == "object"
  and ([ $w.assurance.artifact,
         $w.assurance.node,
         $w.assurance.identity,
         $w.assurance.monitoring ]
       | all(. == "T2" or . == "T3"));

.[] as $w
| (risk($w)) as $risk
| (if $w.untrusted_code == true then "G0"
   elif $risk == "R4" then "G3"
   elif $risk == "R3" then "G2"
   else "G1" end) as $profile
| (if $risk == "UNKNOWN" then "REVIEW"
   elif $w.host_access == true or $w.cluster_admin == true then "NO_GO"
   elif $w.untrusted_code == true then
     if $w.environment == "sandbox"
        and $w.sandbox_isolated == true
        and $w.has_secrets == false
        and $w.network_egress == false
        and ($w.assurance.node == "T2" or $w.assurance.node == "T3")
     then "SANDBOX_ONLY"
     else "NO_GO" end
   elif $w.environment == "production" and missing_assurance($w) then "REVIEW"
   elif $w.environment == "production"
        and (verified_for_production($w) | not) then "NO_GO"
   else "APPROVED" end) as $decision
| {
    id: $w.id,
    data: $w.data,
    risk: $risk,
    profile: $profile,
    decision: $decision,
    source: "synthetic-training-only"
  }
JQ

jq -c -f classify.jq cases.json > decisions.jsonl
jq . decisions.jsonl
~~~

**Lưu ý về policy:** Logic này cố ý đơn giản để minh họa một **decision gate**, không phải risk engine production. Chưa kiểm business criticality, complex IAM, signer identity, active compromise, actual SLO, evidence expiry hoặc custom exceptions. `APPROVED` chỉ nghĩa các checks **giả lập trong lab** phù hợp; không được dùng làm giấy phép triển khai.

### Bước 4. Positive và negative assertions

~~~bash
jq -e -s '
  (length == 6)
  and (map(select(.id == "static-public") | .decision) == ["APPROVED"])
  and (map(select(.id == "billing-node-gap") | .decision) == ["NO_GO"])
  and (map(select(.id == "untrusted-pr-sandbox") | .decision) == ["SANDBOX_ONLY"])
  and (map(select(.id == "privileged-proxy") | .decision) == ["NO_GO"])
  and (map(select(.id == "metrics-exporter") | .decision) == ["APPROVED"])
  and (map(select(.id == "unknown-node") | .decision) == ["REVIEW"])
' decisions.jsonl >/dev/null

echo "PASS: approved, denied, sandbox-only and missing-evidence tests"
~~~

**Kỳ vọng:**

| Case | Risk | Profile | Decision |
| --- | --- | --- | --- |
| `static-public` | R1 | G1 | APPROVED (chỉ trong mô phỏng) |
| `billing-node-gap` | R3 | G2 | NO_GO |
| `untrusted-pr-sandbox` | R4 | G0 | SANDBOX_ONLY |
| `privileged-proxy` | R4 | G3 | NO_GO |
| `metrics-exporter` | R2 | G1 | APPROVED (chỉ trong mô phỏng) |
| `unknown-node` | R2 | G1 | REVIEW |

Nếu lệnh parse hoặc assertion thất bại, **không** ghi “policy detected risk PASS” chỉ vì `jq` trả non-zero; phải kiểm đúng case/exit và sửa lỗi dữ liệu/logic.

### Bước 5. Giải thích vì sao hai điều kiện không được “cộng bù”

Trong `billing-node-gap`, ba components đạt T2 và một Node T1. Quyết định vẫn **NO_GO** vì một critical trust boundary thiếu assurance. Trong `privileged-proxy`, dù Node T3, yêu cầu host access ngoài ngoại lệ là **hard override**. Với `untrusted-pr-sandbox`, R4 không được biến thành G3 trusted workload: code vẫn T0, chỉ được **đánh giá trong vùng cách ly có kiểm** và không có secrets/egress.

**Thực hành nâng cao:** Sửa tạm dữ liệu giả `sandbox_isolated` từ `true` sang `false` rồi chạy lại rule. Kỳ vọng `SANDBOX_ONLY` chuyển thành `NO_GO`. Sửa `unknown-node` từ thiếu bằng chứng sang `T2` trong input **mô phỏng** rồi xem `REVIEW` có thể đổi `APPROVED`; ngoài đời không được tự khai T2 khi thiếu evidence.

### Bước 6. Cleanup

~~~bash
printf 'Lab scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/cases.json" "$LAB_DIR/classify.jq" \
  "$LAB_DIR/decisions.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab A:** Các trường hợp dương và âm đúng như bảng; data D0 không hạ rủi ro khi có host access; T0 untrusted code bị hạn sandbox; missing evidence trả REVIEW; người học nêu được giới hạn của score và dữ liệu tự khai.

## 20. Lab B — policy-as-code Conftest/Rego v1 cho hard gates

**Mục tiêu:** Viết một policy **tĩnh** kiểm các trường privilege của manifest Pod trước deploy. So sánh một Pod đáp ứng baseline với một Pod có privileged/hostPath/no-new-privileges bị vi phạm; xác minh Conftest trả nonzero **đúng vì các rules**. Bài minh họa một tập con hard gates; không giả vờ xác minh signature, Node attestation hay cluster RBAC bằng Rego này.

**Điều kiện:** Bash/Linux/WSL, `conftest` phiên bản hỗ trợ Rego v1 (OPA `import rego.v1`), và thư mục scratch local. Không cần Kubernetes cluster; chỉ kiểm YAML files giả lập. Nếu môi trường không có Conftest, làm phần review policy bằng mắt và ghi `NOT_EXECUTED` thay vì tuyên bố PASS.

### Bước 1. Tạo policy directory độc lập

~~~bash
set -euo pipefail
command -v conftest
conftest --version
LAB_DIR="$(mktemp -d /tmp/governance-policy-lab.XXXXXX)"
cd "$LAB_DIR"
mkdir -p policy
~~~

### Bước 2. Viết Rego v1

~~~bash
cat > policy/hardening.rego <<'REGO'
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "privileged", false) == true
  msg := sprintf("privileged must be false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some v in object.get(input.spec, "volumes", [])
  object.get(v, "hostPath", null) != null
  msg := sprintf("hostPath is disallowed: %s", [v.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "allowPrivilegeEscalation", null) != false
  msg := sprintf("allowPrivilegeEscalation must explicitly be false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  podsc := object.get(input.spec, "securityContext", {})
  seccomp := object.get(podsc, "seccompProfile", {})
  object.get(seccomp, "type", null) != "RuntimeDefault"
  msg := "this training policy requires pod-level seccomp RuntimeDefault"
}
REGO
~~~

Đây là **policy đào tạo intentionally strict**, không phải toàn bộ Kubernetes Pod Security Standards. PSS có semantics riêng cho container-level seccomp, initContainers, ephemeral containers, permitted volume types và version; rule trên cố ý kiểm `input.spec.containers` và pod-level seccomp để dễ học. Production cần policy engine đánh giá đầy đủ các loại container và nguồn ngoại lệ; không đem file này làm policy duy nhất.

### Bước 3. Tạo Pod hợp lệ

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: baseline-good
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

conftest test --policy policy good.yaml
echo "PASS: good manifest satisfies the training hardening rules"
~~~

Chữ `good` chỉ nghĩa YAML **đạt bốn checks trong policy local**. Image tag vẫn là mutable tag của bài lab, chưa verify chữ ký; không có bằng chứng Node/cluster/NetworkPolicy/secrets/data.

### Bước 4. Negative test: Pod nguy hiểm chỉ là file dữ liệu

~~~bash
cat > bad.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-privileged
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
  volumes:
    - name: hostlogs
      hostPath:
        path: /var/log
        type: Directory
YAML

if conftest test --policy policy bad.yaml > bad-result.txt 2>&1; then
  echo "FAIL: dangerous Pod unexpectedly satisfied policy" >&2
  exit 1
else
  cat bad-result.txt
  grep -Fq 'privileged must be false' bad-result.txt
  grep -Fq 'hostPath is disallowed' bad-result.txt
  grep -Fq 'allowPrivilegeEscalation must explicitly be false' bad-result.txt
  grep -Fq 'pod-level seccomp RuntimeDefault' bad-result.txt
  echo "PASS: all four intended policy denials were reported"
fi
~~~

**Không chạy** `kubectl apply -f bad.yaml` hoặc `docker run --privileged`. Lab chỉ kiểm YAML bằng Conftest. Nếu Conftest bị lỗi parse/policy import, test **không** tự PASS; grep phải tìm đúng các reasons ở output, sửa phiên bản tool/policy rồi chạy lại.

### Bước 5. Thêm một negative về thiếu trường

Một developer không đặt `allowPrivilegeEscalation` không có nghĩa policy nên đoán `false`. Rule dùng `object.get(..., null) != false` để **yêu cầu khai báo rõ**; khi field thiếu, rule deny. Tùy cấu hình thực, admission/defaulting có thể thêm giá trị hoặc container-level override; cần chuẩn hóa đúng theo API semantics, không áp một heuristic duy nhất cho mọi cluster.

Lưu ý ngoại lệ: platform host agents đôi khi cần quyền khác. Hãy cấp exception qua kênh được kiểm có owner/TTL, không thêm `if input.metadata.name == "..." then allow` không có nguồn trust.

### Bước 6. Cleanup

~~~bash
rm -f "$LAB_DIR/good.yaml" "$LAB_DIR/bad.yaml" \
  "$LAB_DIR/bad-result.txt" "$LAB_DIR/policy/hardening.rego"
rmdir "$LAB_DIR/policy"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab B:** Good manifest passes; bad manifest fails với bốn lý do cụ thể; người học nêu rõ Rego này chỉ cover một subset và không cấp chứng nhận profile G2/G3, signer/Node/identity.

## 21. Lab C — kind: PSA Baseline và Restricted theo profile

**Mục tiêu:** Trên một cluster `kind` được tạo riêng, thấy hai namespace với PSA khác nhau chấp nhận/từ chối những PodSpec nào. Kiểm một Pod thiếu một số controls bằng **server-side dry-run**, không tạo Pod thiếu bảo vệ; xác minh Pod privileged bị chặn ở cả hai namespace; tạo **một Pod an toàn** trong Restricted và quan sát trạng thái. Lab giúp hiểu `G1/G2` là governance labels, còn PSA mới thực thi `baseline/restricted`.

**Điều kiện:** Docker/container runtime hỗ trợ kind trên máy local, `kind`, `kubectl`, Bash/WSL và đủ RAM/CPU cho cluster test. Không dùng Kubernetes context production, không thay chính sách của namespace thật, không bật host networking/privileged mode. Image `busybox:1.36` chỉ cho lab, chưa được verify signer.

### Bước 1. Tạo cluster đúng tên và kiểm context

~~~bash
set -euo pipefail
LAB_CLUSTER="governance-tier-lab"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/governance-kind-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster with this name already exists" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Cảnh báo:** `kind create cluster` có thể đổi kubeconfig current context. **Mọi lệnh Kubernetes tiếp theo trong lab đều dùng `--context "$CTX"`**. Nếu cluster trùng tên hoặc Node NotReady, dừng và điều tra; không chuyển sang context khác chỉ để hoàn thành bài.

### Bước 2. Tạo hai namespace với enforcement khác nhau

~~~bash
cat > namespaces.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: gov-baseline
  labels:
    owner: governance-training
    security.example.invalid/profile: G1
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: baseline
    pod-security.kubernetes.io/audit: baseline
---
apiVersion: v1
kind: Namespace
metadata:
  name: gov-restricted
  labels:
    owner: governance-training
    security.example.invalid/profile: G2
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespaces.yaml
kubectl --context "$CTX" get ns gov-baseline gov-restricted --show-labels
~~~

**Giới hạn:** Nhãn `security.example.invalid/profile` là **metadata do lab tự đặt**; Kubernetes không tự dùng chúng để thực thi risk profile G1/G2. Chỉ `pod-security.kubernetes.io/*` tác động tới PSA đã bật theo cấu hình cluster. Việc kiểm G2 thật còn cần CI/signatures/IAM/network/Node controls ngoài bài này.

### Bước 3. Manifest thiếu controls: chỉ dry-run

~~~bash
cat > partial.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: incomplete-hardening
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
YAML

# Baseline thường không bắt runAsNonRoot/drop ALL/RuntimeDefault.
kubectl --context "$CTX" -n gov-baseline \
  create --dry-run=server -f partial.yaml

# Restricted phải từ chối thiếu security requirements.
if output="$(kubectl --context "$CTX" -n gov-restricted \
  create --dry-run=server -f partial.yaml 2>&1)"; then
  echo "FAIL: Restricted unexpectedly accepted incomplete PodSpec" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq 'PodSecurity' &&
     printf '%s\n' "$output" | grep -Fq 'restricted'; then
    echo "PASS: Restricted rejected Pod missing required hardening"
  else
    echo "FAIL: error was not the expected PSA denial" >&2
    exit 1
  fi
fi
~~~

**Ý nghĩa:** Một Pod có thể đạt **PSS Baseline** nhưng không đạt **PSS Restricted**. Điều này **không** nói mọi workload G1 nên được phép chạy thiếu controls; tổ chức có thể yêu cầu Restricted cho tất cả application namespaces. Đây chỉ là lab phân biệt cơ chế của PSA, với policy version đang dùng bởi cluster kind.

### Bước 4. Privileged Pod phải bị chặn ở cả hai namespace

~~~bash
cat > privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

for NS in gov-baseline gov-restricted; do
  if output="$(kubectl --context "$CTX" -n "$NS" \
    create --dry-run=server -f privileged.yaml 2>&1)"; then
    echo "FAIL: privileged Pod was accepted in $NS" >&2
    exit 1
  else
    printf '%s\n' "$output"
    if printf '%s\n' "$output" | grep -Fq 'PodSecurity' &&
       printf '%s\n' "$output" | grep -Fq 'privileged'; then
      echo "PASS: $NS denied privileged Pod for intended reason"
    else
      echo "FAIL: unexpected API/RBAC/network error in $NS" >&2
      exit 1
    fi
  fi
done
~~~

**Không apply/create thực** `partial.yaml` hoặc `privileged.yaml`. Server-side dry-run đi qua nhiều validation/admission steps nhưng không tạo Pod chạy; lỗi RBAC, sai context hoặc connection refused **không được tính là policy test PASS**.

### Bước 5. Kiểm một Pod thực sự phù hợp Restricted

~~~bash
cat > safe.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: safe-governance
  namespace: gov-restricted
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo '{"event":"training-ready","secret":"none"}'
          exec sleep 3600
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 128Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f safe.yaml
kubectl --context "$CTX" apply -f safe.yaml
kubectl --context "$CTX" -n gov-restricted wait \
  --for=condition=Ready pod/safe-governance --timeout=180s
kubectl --context "$CTX" -n gov-restricted logs \
  safe-governance -c app --tail=20
kubectl --context "$CTX" -n gov-restricted get pod safe-governance -o wide
~~~

**Kỳ vọng:** Pod Ready và ghi một log `training-ready` nếu image pull/Node runtime thành công. Nếu gặp `ImagePullBackOff` hoặc Node NotReady, không tuyên bố PSA đã chặn; đọc Events/Pod conditions theo scope. `secret: none` là chuỗi giả trong app log, không phải Kubernetes Secret.

### Bước 6. Phân biệt bằng chứng và coverage gaps

~~~bash
kubectl --context "$CTX" -n gov-restricted get events \
  --sort-by=.lastTimestamp

kubectl --context "$CTX" -n gov-restricted get pod safe-governance \
  -o jsonpath='{.metadata.uid}{" imageID="}{.status.containerStatuses[0].imageID}{"\n"}'
~~~

| Bằng chứng | Kết luận đúng | Chưa chứng minh |
| --- | --- | --- |
| Partial Pod Baseline dry-run PASS | Baseline không bắt các trường Restricted đó | App thiếu controls đáng được promote |
| Partial Pod Restricted deny | PSA Restricted đã áp ràng buộc trên request | CI/registry signer đã verify |
| Privileged Pod deny ở cả hai | Admission chặn privileged Pod tạo mới | Existing Pod khác đã clean |
| Safe Pod Ready | Pod chạy được và pass điều kiện readiness lab | Node image/firmware hoặc data đã verified |
| ImageID có giá trị | Runtime báo image content dùng | Digest thuộc approved signed release |
| Namespace `audit` label | PSA audit mode theo namespace | API audit backend/SIEM đã thu request |

**PSA là một thành phần của governance, không tự gắn G2/T2.** Để kiểm mạng, phải có CNI thực sự hỗ trợ NetworkPolicy và tests kết nối; kind mặc định không nên bị giả định đã enforce network restrictions chỉ vì object tồn tại.

### Bước 7. Dọn đúng cluster và scratch đã tạo

~~~bash
kind delete cluster --name governance-tier-lab

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/namespaces.yaml" "$LAB_DIR/partial.yaml" \
  "$LAB_DIR/privileged.yaml" "$LAB_DIR/safe.yaml"
cd /tmp
rmdir "$LAB_DIR"
~~~

Không dùng `kubectl delete pods --all -A`, `kubectl drain --all`, `docker system prune` hoặc lệnh xóa cluster khác. **PASS lab C:** Dry-run Baseline/Restricted phân biệt đúng controls, cả hai chặn privileged, Pod hợp lệ chạy trong Restricted, người học nhận ra giới hạn PSA so với profile risk/trust toàn diện.

## 22. Lab D — Docker sandbox: chứng minh giới hạn đặc quyền, không “nâng trust”

**Mục tiêu:** Tạo container training non-root, root filesystem read-only, không network, không Linux capabilities, `no-new-privileges` và giới hạn resources. Kiểm cấu hình runtime báo qua `docker inspect`; giải thích tại sao những controls giảm một số rủi ro nhưng **không tự biến image không được verify thành trusted artifact T2**.

**Điều kiện:** Docker Engine Linux containers trên máy lab riêng, Docker CLI, Bash/WSL và `jq`. Không dùng Docker daemon production hoặc remote/shared daemon; **kiểm `docker context show` trước mọi thao tác**. Lab có thể pull tag `busybox:1.36` nhưng đây không phải pinned signed release.

### Bước 1. Preflight

~~~bash
set -euo pipefail
docker context show
docker version
command -v jq

# Chỉ tiếp tục khi daemon thuộc sandbox mà bạn được phép quản lý.
docker pull busybox:1.36
LAB_CONTAINER="governance-sandbox-$(date +%s)-$$"
~~~

Không tạo volume host, không mount `docker.sock`, không đổi daemon security settings, không dùng `--privileged`. Nếu runtime là Windows containers, các Linux flags khác nhau; chuyển sang Linux lab đã được phép thay vì bỏ controls.

### Bước 2. Chạy một process vô hại dưới quyền giới hạn

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --label security.training.example.invalid/profile=G0 \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=8m,mode=1777 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --pids-limit 64 \
  --memory 64m \
  --cpus 0.5 \
  busybox:1.36 sh -ec '
    echo "{\"event\":\"sandbox-started\",\"credential\":\"none\"}"
    printf "training-only\n" > /tmp/check.txt
    test -r /tmp/check.txt
    echo "PASS: local writable tmpfs is available"
  '

docker start -a "$LAB_CONTAINER"
test "$(docker inspect "$LAB_CONTAINER" --format '{{.State.ExitCode}}')" = "0"
~~~

**Kỳ vọng:** App ghi một log JSON giả lập, có thể dùng `/tmp` mounted tmpfs nhưng không cần writable root filesystem hoặc network. `noexec` hạn thực thi file **từ mount tmpfs** theo kernel semantics, không ngăn mọi mã độc trong memory hay executable ở image. Label `G0` là **nhãn do người dùng đặt**, không được Docker tự hiểu như policy engine.

### Bước 3. Kiểm thực tế một tập controls từ Docker

~~~bash
docker inspect "$LAB_CONTAINER" | jq -e '
  (length == 1)
  and (.[0].HostConfig.ReadonlyRootfs == true)
  and (.[0].HostConfig.NetworkMode == "none")
  and (.[0].Config.User == "10001:10001")
  and ((.[0].HostConfig.CapDrop // []) | index("ALL") != null)
  and ((.[0].HostConfig.SecurityOpt // [])
       | any(test("no-new-privileges")))
  and (.[0].HostConfig.PidsLimit == 64)
' >/dev/null

docker logs "$LAB_CONTAINER"
docker diff "$LAB_CONTAINER"
echo "PASS: configured runtime restrictions match the training policy"
~~~

**Giới hạn quan trọng:** `docker inspect` cho thấy Docker daemon báo cấu hình; không tự chứng minh kernel/daemon không compromised, container image đã ký, SBOM/CVE đạt hoặc Node host có trust root độc lập. `docker diff` không quan sát file nằm trong tmpfs; không suy diff trống = không có state change.

### Bước 4. Liên hệ R–T–G và residual risk

| Câu hỏi | Lab đã chứng minh gì? | Còn UNKNOWN |
| --- | --- | --- |
| Process có UID thấp đặc quyền không? | Config User là `10001:10001` và container exit 0 | Host/kernel user namespace internals nếu có |
| Container có network không? | NetworkMode được cấu hình `none` | Tính toàn vẹn Docker daemon/host |
| Có writable rootfs không? | `ReadonlyRootfs=true` | Volume/tmpfs và external data changes |
| Có caps không? | `CapDrop: ALL` trong cấu hình | Kernel exploit hoặc platform agent privileges |
| Có giới hạn tài nguyên? | PIDs/memory/CPU flags đã cấu hình | DoS ở mức Node/daemon toàn diện |
| Artifact đã verify T2? | **Chưa.** Image dùng public tag | Signer, provenance, release source, SBOM |
| Có thể tự gán G3? | **Không.** Label chỉ là metadata | Independent Node/CI/IAM/data assurance |

### Bước 5. Cleanup đúng container được tạo

~~~bash
docker rm "$LAB_CONTAINER"
~~~

Không dùng `docker system prune`, `docker rm $(docker ps -aq)` hoặc xóa image/containers không thuộc lab.

**PASS lab D:** Container chạy với hạn chế đã kiểm, không cần network/host mount/privileged; người học phân biệt **control configuration evidence** với **artifact/node/source trust evidence**, không tự tuyên bố T3.

## 23. Lab E — kiểm toán read-only: nguồn evidence theo profile

**Mục tiêu:** Lập bảng khoảng trống giữa “Pod có nhãn/Ready” và “workload đạt profile risk/trust”, **chỉ đọc** những thông tin Kubernetes mà người học được cấp quyền. Không đọc Secrets, không mở exec session, không sửa policy/namespace/Node và không kết luận đã verify Node/CI từ một API object.

**Điều kiện:** Kubernetes context/namespace và Pod được platform owner phê duyệt, `kubectl` và `jq`. Người dùng có thể chỉ có quyền namespace-level; nếu không có quyền cluster-scope, ghi `NOT_VERIFIED`. **Không** dùng `-A` để quét toàn cluster ngoài quyền.

### Bước 1. Xác minh context và quyền đọc

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list deployments -n "$NS"
kubectl auth can-i list networkpolicies -n "$NS"
kubectl auth can-i list rolebindings -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i get nodes
~~~

`no` cho `get secrets` hoặc `pods/exec` có thể là kết quả **đúng least privilege**. Chỉ chạy các bước read-only mà RBAC đã cho phép; không sửa role, không dùng service-account token của người khác để tăng quyền. Một RBAC result “yes” chỉ nghĩa được phép, **không** phải yêu cầu phải thực hiện thao tác đó.

### Bước 2. Lấy thông tin Pod đã lọc

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    podUID: .metadata.uid,
    node: .spec.nodeName,
    serviceAccount: .spec.serviceAccountName,
    tokenAutoMount: .spec.automountServiceAccountToken,
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {
        name,
        image,
        securityContext,
        volumes: .volumeMounts
      }
    ],
    runtimeImages: [
      .status.containerStatuses[]? |
      {name, image, imageID, ready, restartCount}
    ]
  }'
~~~

Lọc dữ liệu không in `env`, `envFrom`, Secret contents, container logs hay token. Tuy nhiên, image path/SA/Node và mount metadata vẫn có thể nhạy cảm; lưu trong kênh evidence được cấp quyền. Nếu Pod bị hủy/tái tạo trong lúc đọc, Pod UID và `imageID` có thể thay đổi; ghi thời điểm.

### Bước 3. Nếu có quyền, kiểm namespace/PSS và policies

~~~bash
kubectl get namespace "$NS" --show-labels
kubectl get networkpolicies -n "$NS"
kubectl get rolebindings -n "$NS"
~~~

Nếu không được phép get namespace hoặc list networkpolicies/rolebindings, **bỏ qua lệnh đó** và ghi thiếu evidence. NetworkPolicy object có mặt không chứng minh CNI enforce; namespace label `security.example.invalid/profile: G2` không chứng minh approved risk record. RoleBinding name cũng không cho biết tất cả effective permissions; cần review Role/ClusterRole và cloud IAM ở đúng owner.

### Bước 4. Chỉ khi được cấp quyền Node-scope

~~~bash
NODE="APPROVED_NODE_NAME"

kubectl get node "$NODE" -o json |
  jq '{
    name: .metadata.name,
    providerID: .spec.providerID,
    unschedulable: (.spec.unschedulable // false),
    osImage: .status.nodeInfo.osImage,
    kernelVersion: .status.nodeInfo.kernelVersion,
    kubeletVersion: .status.nodeInfo.kubeletVersion,
    runtimeVersion: .status.nodeInfo.containerRuntimeVersion,
    conditions: [
      .status.conditions[]? |
      {type, status, reason}
    ]
  }'
~~~

**Giới hạn:** Node object/status có thể đến từ kubelet trên Node; đây không phải nguồn độc lập để chứng minh golden image, measured boot hoặc cloud IAM provenance, nhất là khi nghi compromised host. Platform/Cloud owner phải cung cấp image catalog/launch template/boot identity evidence và attestation nếu chính sách yêu cầu.

### Bước 5. Lập kết quả theo từng trust boundary

| Boundary | Evidence cần hỏi/kiểm | Kết luận được phép |
| --- | --- | --- |
| Business/data | Owner, data D0–D3, impact/likelihood scenarios | R1–R4 nếu có căn cứ; UNKNOWN nếu thiếu |
| Source/CI | Protected commit, signed release, builder provenance | T0–T3 với verifier report; chưa đủ thì UNKNOWN |
| OCI image | Actual imageID + registry signature/digest/platform | Content identity; chữ ký phải kiểm riêng |
| Pod/admission | Effective securityContext, PSS, policies và dry-run tests | Một subset kiểm soát, không toàn bộ trust |
| SA/RBAC/cloud IAM | Bound roles, tokens/audience/cloud grants | Least-privilege review với owner |
| Network | NetworkPolicy + CNI/flow tests | Đúng policy hay chỉ object tồn tại |
| Data/storage | PVC/CSI, encryption/retention/backup owner | Data risk controls có chứng cứ |
| Node/runtime | Cloud image/Node identity, kernel/CRI, sandbox | Tài liệu Node + independent trusted source |
| Monitoring | API audit/host sensors, ingestion coverage và incident owner | Observed coverage hoặc GAP/UNKNOWN |
| Exceptions | Scope, owner, TTL, approval, hit count | Valid hoặc expired/no evidence |

**PASS lab E:** Chỉ dùng quyền được cấp; có bảng phân loại evidence/unknowns; không tự nâng tier dựa trên Pod Ready, Node Ready hoặc một nhãn tự khai; không chỉnh cluster.

## 24. Runbook quản trị: từ yêu cầu workload đến quyết định GO/NO-GO

### 24.1. Khi nào kích hoạt?

- Workload mới muốn deploy lên production/staging có dữ liệu thật;
- Thêm public ingress/egress, external code execution, plugin hoặc tenant mới;
- Đổi OCI registry/signer/build runner, Node pool/RuntimeClass, KSA/cloud IAM;
- Nâng nhạy cảm data, sửa PVC/CSI, KMS, Secret access hoặc backup retention;
- Một exception/hardening policy sắp hết hạn hoặc bị vi phạm;
- Có CVE đang bị khai thác, incident hoặc mất nguồn log/assurance;
- Người vận hành yêu cầu `privileged`, `hostPath`, runtime socket, cluster-admin.

### 24.2. Mẫu intake có thể copy vào change ticket

~~~text
WORKLOAD_RISK_REVIEW_ID:
Workload / namespace / environment / service owner:
Business owner and data owner:
Data classification D0–D3 and regulatory/contractual obligations:
Customer-facing? public ingress? outbound dependencies?
Untrusted input, code execution, plugins, tenant model:
Cluster/Node IAM, Kubernetes RBAC, ServiceAccount, secrets:
Host privileges, capabilities, mounts, runtime socket:
PVC/CSI/DB and cross-tenant/data-sharing risks:
Asset criticality: confidentiality / integrity / availability:
Threat scenarios and evidence for likelihood/impact:
Inherent risk R1–R4 with hard overrides:
Approved source commit / CI builder / image digest:
Signature/provenance/SBOM/vulnerability decision:
Admission, Pod policy, Node image/RuntimeClass/placement:
Telemetry/audit coverage and incident response owner:
Assurance vector T0–T3 with verifier/source/date:
Required profile G0/G1/G2/G3:
Residual risks, exceptions, compensating controls, expiry:
Approval from App, Platform, Security, IAM/Data and risk owner:
Decision: APPROVED / CONDITIONALLY_APPROVED / NO_GO / REVIEW
Re-evaluation triggers and evidence links:
~~~

Không gửi tokens, private keys, full customer data, kubeconfigs, raw Secret values hoặc unredacted logs vào ticket này. Evidence link nên yêu cầu viewer permission.

### 24.3. Các bước quyết định

1. **Kiểm tính đầy đủ:** Workload owner, data/asset scope, scenario và environment rõ chưa? Nếu thiếu → `REVIEW`.
2. **Threat model:** Từ user input/PR code/registry/tenant/network/Node có những đường tấn công nào? Tính likelihood/impact theo phương pháp đã duyệt; lưu giả định và độ không chắc chắn.
3. **Classify:** Đánh D0–D3 và R1–R4; áp hard overrides khi quyền hoặc compromise nghiêm trọng.
4. **Verify evidence:** Kiểm image digest/signer/provenance, Git/CI source, Pod policy, SA/IAM, Node/runtime, storage, network, telemetry; đánh T0–T3 **riêng từng boundary**.
5. **Select profile:** G0/G1/G2/G3, mandatory hard gates và compensating controls; nếu T0, giới hạn sandbox/quarantine chứ không promoted production.
6. **Evaluate gates:** Control nào đủ bằng chứng? Cái nào chỉ có annotation/label tự khai? Cái nào đang `UNKNOWN` hoặc nguồn không khỏe?
7. **Exception review:** Có ngoại lệ thật cần thiết? Scope, TTL, risk owner và exit plan rõ không? Hard gate non-waivable thì NO-GO.
8. **Approval:** App/platform/Security/IAM/Data xác minh phần của mình; risk owner ghi residual risk, không thay kiểm định kỹ thuật.
9. **Deployment:** Chỉ promote qua CI/registry/admission/GitOps đã duyệt, monitor source health và release/Node placement.
10. **Reassess:** Theo thời điểm hết hạn, change trigger, critical vulnerability, privileges/Node/source changes, và incident postmortem.

### 24.4. Stop conditions

**NO-GO hoặc chỉ quarantine** khi có một trong các trạng thái:

- Source/OCI image signer/CI/registry bị nghi compromised, chưa lập trust root mới;
- Untrusted tenant code có host access, runtime socket hoặc production credentials;
- Một Pod ứng dụng ngoài ngoại lệ cần privileged/hostPath để chạy;
- Production R3/R4 yêu cầu isolation/Node assurance mà backend chưa cung cấp;
- RBAC/cloud IAM cho phép escalation lớn chưa được review;
- Dữ liệu D3 xuất hiện ở logging/registry/test environment không được phê duyệt;
- Security policy hoặc SIEM/audit/agent quan trọng đang bị disable mà không có biện pháp được duyệt;
- Data/storage split-brain hoặc tenant separation chưa đủ bằng chứng;
- Không có owner/incident response plan hoặc technical evidence bị tự khai thay vì verify.

Một số tình huống có thể chấp nhận **degraded/limited business operation** được risk owner phê duyệt, nhưng không biến trạng thái kỹ thuật chưa đạt thành PASS. Khi đang có xâm nhập, incident commander có thể yêu cầu containment ngay thay vì đi đủ các bước hồ sơ trước.

### 24.5. Điều kiện hoàn thành review

**Decision record** phải chứa: risk scenarios, impact/likelihood evidence, trust boundary vector, hard-gate test results, exceptions/expiry, approved scope, sign-offs, time và review triggers. Hồ sơ cần được tham chiếu bởi rollout/release chứ không chỉ nằm trong bảng tính không có liên hệ Pod/Node artifacts.

## 25. Runbook khi mức tin cậy suy giảm trong runtime

Trust tier có thể mất hiệu lực **sau** khi deploy. Ví dụ:

~~~text
00:00  CI signed image digest accepted in production
02:00  CI signing identity reported compromised
02:05  New high-risk clusterrolebinding observed outside change window
02:07  Node runtime sensor heartbeat missing on a sensitive node pool
02:10  Dashboard still says "R2/G2 APPROVED"
~~~

Lúc này quyết định hồ sơ cũ **không còn đủ bằng chứng**. Phải tách những thứ quan sát được và những thứ suy đoán.

### 25.1. Những gì có thể đổi mà không thay Pod YAML

- Signing key hoặc builder source bị compromise → artifact assurance bị nghi.
- Node image/CRI/kubelet/LSM policy drift → runtime boundary assurance giảm.
- IAM/RoleBinding/Secret access thay đổi → blast radius tăng.
- Registry tag/image index bị retag hoặc release signers thay → artifact identity/path thay.
- Cloud KMS grant, PVC/CSI permission, network policy/CNI enforcement đổi → dữ liệu hoặc egress rủi ro cao.
- Agent logs/API audit bị mất → **monitoring assurance UNKNOWN**, không chứng minh không có hành vi.

### 25.2. Quy trình vận hành khi có bằng chứng nghiêm trọng

1. **Open incident/triage:** Phân biệt evidence đáng tin, thời gian, asset/Node/workload impact và unknowns; không chỉ sửa nhãn risk dashboard.
2. **Preserve:** Giữ API/registry/cloud audit, CI/attestation evidence, Pod UID/imageID/Node inventory, runtime logs theo quyền và chain of custody.
3. **Contain:** Hạn traffic/egress, revoke credentials hoặc quarantine Node theo incident commander. Cordon không tự là network isolation; không tùy ý force-delete stateful Pod trước fencing.
4. **Reclassify:** Đánh rủi ro mới và hạ assurance của thành phần bị nghi; yêu cầu đánh giá lại các workloads đồng trú hoặc cùng signer/registry.
5. **Restore trust:** Bảo vệ source Git/CI/signing, rebuild image từ nguồn được verify, replace workload/node nếu cần, rotate IAM/Secrets, review RBAC/policy.
6. **Validate:** Independent image signatures/provenance, live Pod security, Node identity, egress/data/CI restore, monitor/audit health và functional SLO.
7. **Close:** Risk/security owner ký quyết định mới và ghi residual gaps; không đóng chỉ vì Pod Ready hay alert volume về 0.

### 25.3. Ví dụ phân vai bằng chứng

| Điều tra | Owner thường phù hợp | Nguồn bằng chứng |
| --- | --- | --- |
| Signer/builder compromise | Supply-chain Security/CI team | Trusted CI audit, issuer, key revocation, rebuild |
| API privilege change | IAM/Kubernetes Security | API audit, RoleBinding diff, token identity |
| Node integrity loss | Cloud/Platform/IR | Golden image/instance audit, host sensor, bootstrap |
| Potential data exposure | Data owner/DB/Security | IAM/KMS, DB audit, object access, privacy team |
| Outage and recovery | App/SRE | Deployment, health probes, SLO, synthetic tests |
| Missing monitoring | Logging/Security operations | Collector heartbeat, audit sink, ingest loss metrics |

**Không dùng chính nguồn bị nghi compromised làm bằng chứng độc lập**: Ví dụ một signer key đã lộ không thể tự tái chứng nhận artifact bằng cách ký lại bằng key cũ; Node host root compromised có thể thao túng log cục bộ.

## 26. Bốn tình huống risk review có đáp án mẫu

### 26.1. Case A — CI runner với pull request từ Internet

**Tình huống:** Một đội phát triển muốn chạy code từ PR công khai. Code đi qua CI nên Docker image build có digest; runner cần tải dependencies, dùng container CLI và tạo artifacts.

**Đầu vào giả lập:**

~~~yaml
case: ci-untrusted-pull-request
data: D0
code_trust: T0
exposure: arbitrary-external-code
requested_controls:
  docker_runtime_socket: true
  cloud_role: artifact-publisher
  runner_pool: shared-with-production
  egress: unrestricted
claimed_risk: R1
~~~

**Đánh giá:** Data D0 không xóa rủi ro container escape, credential theft, supply-chain poisoning và tác động tới nhiều production workers. Hard override cho runtime socket, cloud publisher và shared production pool phải tạo **NO-GO** dù score form tự khai “R1”. Gợi ý chọn **G0 quarantine** với ephemeral runner/VM hoặc sandbox mạnh, không có secrets/production roles, egress hạn, build PR không được ký/publish release. Signed image ở bước build chỉ nói container artifact xuất xứ, **không** làm PR code đáng tin.

**Kết quả mong đợi:** `NO_GO` cho phương án ban đầu. Có thể chạy PR testing trong G0 nếu sandbox/identity/egress/Node boundary được xác minh; không có nghĩa code T0 được nâng thành T3.

### 26.2. Case B — API khách hàng D2 với Node assurance chưa đủ

**Tình huống:** API có public ingress và đọc một database chứa thông tin khách hàng. CI build, image signature, SBOM scan và PSA Restricted đều đạt. Nhưng Node pool do một script cũ provision; không có approved golden image/launch template inventory, kubelet/CRI version drift chưa kiểm. SRE đề xuất đặt Pod và “xem kết quả sau”.

**Đầu vào giả lập:**

~~~yaml
case: external-billing-api
risk: R3
profile: G2
assurance:
  artifact: T2
  pod_policy: T2
  identity: T2
  node_runtime: T1
  logging: T2
request: deploy_to_unverified_node_pool
~~~

**Đánh giá:** Không lấy trung bình (T2+T2+T2+T1+T2)/5 và gọi T2. Nếu G2 policy quy định Node T2, kết quả **NO-GO** cho target hiện tại. Remediation: dùng Node pool từ trusted image/launch template được review, kiểm IAM/bootstrap, node agent health và actual placement. Nếu có phương án compensating controls thực sự giảm boundary risk, risk owner/Security phải quyết định theo exception policy; không tự nâng Node T1 thành T2.

**Kết quả mong đợi:** Chỉ promote khi **critical boundaries** có evidence phù hợp và được phê duyệt, hoặc theo chế độ giảm phạm vi có risk acceptance hợp lệ.

### 26.3. Case C — Platform log agent cần host log mount

**Tình huống:** DaemonSet thu log container từ host Node cần host mount read-only cho đúng paths; PSA Restricted từ chối cấu hình đó. Một người đề xuất đổi `enforce=privileged` cho namespace đang chứa cả ứng dụng.

**Đánh giá:**

1. Không tắt Restricted cho toàn bộ tenant app namespace.
2. Chuyển agent sang platform-owned namespace với RBAC/CI và policy exception được quản trị.
3. Xác định path/mount permissions thực, signer/provenance, node pool, SA/cloud IAM, network egress tới log backend và retention.
4. Hạn scope host access và khả năng tạo Pod khác, review log PII/credential exposure.
5. Có ticket, owner, TTL/periodic review và kiểm agent health; phát hiện thay image/mount path.

**Kết quả mong đợi:** **CONDITIONALLY_APPROVED** nếu host access thực cần, risk/owner/security controls đầy đủ và chính sách cho phép; **NO-GO** nếu chỉ gán `platform-agent=true` để bypass tất cả security gates.

### 26.4. Case D — Signer compromised, dashboard vẫn “Approved”

**Tình huống:** Một image đã ký, có SBOM và được triển khai trên G3 Node pool. Security phát hiện CI signing identity bị sử dụng ngoài workflow được duyệt; một số pod vẫn Ready, alert runtime không có findings.

**Đánh giá:** Bằng chứng nguồn artifact bị nghi compromise. “Ký đúng key” không đủ khi chính signer không còn đáng tin; Pod Ready không kiểm signer. Cần freeze promotion, đánh giá phạm vi digests/releases và signing root, thu hồi/rotate keys/permissions theo incident plan, rebuild trên trusted builder và xác minh lại chain. Kiểm Cloud/API audit, data, credentials và telemetry coverage. Không đóng risk case bằng cách gắn lại annotation `T3`.

**Kết quả mong đợi:** `REVIEW/NO_GO` cho releases bị ảnh hưởng theo impact, chuyển sang incident triage khi có signs of misuse, không cấp production rollout mới từ nguồn đang bị nghi.

### 26.5. Case E — CNI không enforce NetworkPolicy dù object tồn tại

**Tình huống:** Namespace có NetworkPolicy default-deny và Dashboard ghi “Network compliant”, nhưng platform migration thay CNI và chưa chạy connectivity negative tests.

**Đánh giá:** NetworkPolicy **object state** chưa đủ chứng minh traffic bị chặn. Phải kiểm CNI capabilities, rollout/migration version, test allow/deny từ các Pods thử nghiệm được phép, cloud security groups/egress proxy và telemetry. Nếu yêu cầu G2/G3 dựa trên isolation, đánh `NETWORK_ASSURANCE=UNKNOWN` cho tới khi có evidence.

**Kết quả mong đợi:** Chặn promotion nhạy cảm hoặc dùng path đã verify; không đổi profile về G1 chỉ để không cần kiểm CNI.

## 27. Các lỗi governance dễ dẫn tới rủi ro hệ thống

### 27.1. Dùng một con số duy nhất quyết định mọi thứ

Rủi ro là thuộc tính của **kịch bản**. Hai asset cùng score 8 có thể có hành động khác nhau nếu một là sensitive signing key và một là user-facing outage. Dùng hard overrides và asset/likelihood evidence, không chỉ score threshold.

### 27.2. Nhầm data tier với trust tier

D0 public data có thể đi cùng T0 untrusted code hoặc host privileges cực rộng; D3 data có thể xử lý trong image có T2 provenance nhưng cần G3 isolation. Không đổi nhãn dữ liệu để hạ policy.

### 27.3. Tuyên bố “Kubernetes namespace = tenant isolation hoàn chỉnh”

Namespace phân vùng API ownership, không tự có host-kernel boundary; co-located Pods dùng cùng runtime/kernel/cloud context. Chọn sandbox/dedicated Node pool theo threat model và kiểm network/CSI/host controls.

### 27.4. Coi signed image là bảo đảm code không có lỗ hổng

Signature/provenance không thay scan, threat review, runtime detection hoặc incident response. Một signed vulnerable release cần remediation theo exploitability/impact và nguồn patch.

### 27.5. Lấy labels do workload tự khai làm bằng chứng

`security.example.invalid/profile=G3` hoặc `verified=true` có thể do người tạo Pod gắn. Nếu không có protected admission/decision store, label chỉ là **metadata**, không phải verification.

### 27.6. Chỉ kiểm PSA mà bỏ qua RBAC và cloud IAM

Một Pod Restricted vẫn có thể gọi Kubernetes API với token có quyền Secret/exec hoặc cloud role quá rộng nếu cấu hình identity sai. Cần riêng IAM/SA guardrails và kiểm external sessions.

### 27.7. Một policy namespace áp vào tất cả workload

App không cần host access và node security agents có nhu cầu khác. Cho cùng namespace `privileged` làm rộng quyền của ứng dụng; chia ownership và approval paths, dùng exception hẹp có kiểm.

### 27.8. Điểm trung bình che lỗ hổng nghiêm trọng

Artifact T3, IAM T3, data T3 nhưng Node T0 không thành T2; score trung bình không bảo đảm boundary. Dùng required minimum/hard gates.

### 27.9. Evidence cũ bị coi hợp lệ vô thời hạn

Key rotation, new exploited CVEs, release/Node changes hoặc mất log có thể làm assurance đổi. Chỉ định expiry/review triggers, không dựa một scan PASS cách đây lâu.

### 27.10. Exception rộng, không hết hạn

Wildcard silence cho `namespace=*`, global privileged PSA hoặc `imageVerify=disabled` thường nguy hiểm hơn một workload đang lỗi. Exceptions phải hẹp, có owner, TTL và kiểm hit count.

### 27.11. Có NetworkPolicy không nghĩa CNI enforce

Nếu CNI không hỗ trợ NetworkPolicy, hoặc selectors/ports/DNS rules sai, object vẫn có thể tồn tại mà traffic không như mong muốn. Cần positive/negative connectivity tests.

### 27.12. Coi No Alerts là No Risk

Collector/audit/runtime sensor có thể mất dữ liệu, agent DaemonSet không phủ node mới, log backend thiếu quyền. Hãy phát coverage alert và ghi `UNKNOWN`, không nâng assurance.

### 27.13. Tự động giảm tier để hệ thống đạt policy

Nếu G2 check fail, cách đúng là khắc phục control hoặc có decision record được duyệt, không đổi `impact`, data class, trust label, namespace level để tạo PASS giả.

### 27.14. Thay Pod rồi bỏ qua identity/data compromise

Pod mới có thể dùng lại token/DB credentials đã lộ hoặc PVC chứa persistence. Governance recovery phải đánh giá IAM/key sessions, data integrity và Node trust, không chỉ Deployment Ready.

### 27.15. Không có owner cho quyết định chấp nhận residual risk

App developer có thể biết business impact, platform biết Node capabilities, Security biết controls, Data owner biết classification. Nếu không có người chịu trách nhiệm quyết định cuối cùng và thời hạn review, exception có thể tồn tại lâu và không được khắc phục.

## 28. Checklist nghiệm thu governance theo mức rủi ro và trust tier

| Nhóm | Câu hỏi kiểm chứng | Bằng chứng cần lưu |
| --- | --- | --- |
| Asset owner | Có team/business owner và on-call chịu trách nhiệm? | Ownership registry, change ticket |
| Data class | D0–D3 được Data owner xác nhận? | Classification/retention policy |
| Impact | Đã đánh Confidentiality/Integrity/Availability và blast radius? | Threat scenarios và business impact |
| Likelihood | Có căn cứ exposure, exploitability, existing controls? | Threat model, CVE/incident data |
| Risk tier | R1–R4 theo từng scenario, hard overrides? | Review record, rationale, dates |
| Unknowns | Không thiếu owner/data/exposure/trust evidence? | Gap list và người xử lý |
| Profile decision | G0/G1/G2/G3, mandatory gates rõ? | Decision record, reviewer |
| Source | Git/commit/PR được bảo vệ và review? | Protected branch, approved commit |
| CI builder | Runner/workflow/trust identity phù hợp? | Build provenance, workflow evidence |
| Artifact | Image dùng immutable digest; platform/index rõ? | OCI manifest digest + release catalog |
| Signature | Signer/issuer/trust root phù hợp policy? | Cryptographic verifier result |
| SBOM | Thành phần và coverage/format hợp lệ? | SBOM artifact + version |
| Vulnerability | CVEs và exploitability xử lý theo SLA/tier? | Scan results, patch plan, exceptions |
| Registry | Push/pull/tag/delete phân quyền, audit enabled? | Registry IAM/audit |
| Pod privileges | No privileged/hostPath/host namespaces ngoài ngoại lệ? | PodSpec, admission negative tests |
| Linux controls | UID/non-root, no-new-privs, seccomp, caps, rootfs? | PSS/policy validation, runtime observation |
| Namespace/PSS | PSA Restricted/Baseline theo profile/role? | Namespace labels/admission tests |
| Policy engines | VAP/webhooks/OPA/Kyverno/Gatekeeper healthy? | Policy version, failurePolicy, exclusions review |
| Policy exceptions | Scope/owner/TTL/compensating controls? | Exception register và approvals |
| ServiceAccount | SA riêng và đúng RBAC scope? | Authorization test và RoleBinding review |
| Cloud IAM | Workload identity/federation/STS least privilege? | IAM policy, cloud audit, trust bindings |
| Secrets | No secrets in image/log/CI PR; rotation design? | Secret manager audit/redaction tests |
| Node image | Approved golden image, kernel/kubelet/CRI/OS versions? | Cloud image catalog, node inventory |
| Node trust | RuntimeClass/Node labels/scheduling protected? | Trusted pool review, admission/placement tests |
| Tenant isolation | Untrusted code/data không chung trust boundary trái policy? | Architecture/security isolation review |
| Network | CNI NetworkPolicy thật sự enforce và egress scoped? | Positive/negative flow tests |
| Data storage | PVC/CSI/DB ownership, encryption/retention/backup? | Data owner/storage audit |
| Resource safety | Requests/limits/quota/DoS isolation phù hợp? | Metrics, quotas, load test |
| Logging | App/CRI/runtime/host/API audit được thu đúng scope? | Source health, backend retention |
| Runtime detection | FIM/process/egress signals và blind spots hiểu rõ? | Detection tests, rule versions |
| Privacy | Alerts/logs không lộ token/PII không cần? | Redaction/unit tests, SIEM ACL |
| Incident response | Có runbook containment/credentials/data recovery? | IR drill và owner |
| Trusted rollback | Rollback không về artifact vulnerable/compromised? | Signed catalog/release verification |
| Automation | Manual bypass/disabled rules được phát hiện? | GitOps drift và API audit |
| Evidence expiry | Tiers/keys/node/CVE evidence có review cadence? | Expiration/trigger scheduler |
| Final approval | Đúng role ký, không self-approve toàn bộ? | App/Platform/Security/Risk sign-offs |
| Residual risk | Gap và giới hạn minh bạch, có owner? | Risk acceptance/NO-GO record |

**Tiêu chí GO:** Các controls **bắt buộc của profile đã đạt bằng chứng**, không có hard overrides chưa xử lý, data/identity/node boundaries hợp scope và owner phê duyệt. Một bảng checklist được điền `PASS` theo lời khai không chứng minh công cụ enforce ngoài thực tế.

### 28.1. Ma trận bài lab và bằng chứng

| Lab | Positive test | Negative test | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **A — JSON risk gate** | R1/R2 có evidence T2 → APPROVED **giả lập** | R3 Node T1, host privileges → NO_GO; thiếu Node → REVIEW | Trust claims chưa được cryptographic/cloud verify |
| **B — Rego hard gates** | Pod non-root/no-new-privs pass local policy | Privileged/hostPath/APE/thiếu seccomp bị deny | Toàn bộ PSS, K8s admission, image signer/Node trust |
| **C — kind PSA** | Safe Pod Restricted được nhận | Pod thiếu requirements bị Restricted deny; privileged bị cả hai deny | G2/T2 assurance đầy đủ hoặc production SIEM audit |
| **D — Docker sandbox** | Non-root, network none, caps drop ALL, RO rootfs | Không giả định signed image/trusted Node chỉ từ config | Supply-chain assurance, microVM/cross-tenant isolation |
| **E — Read-only inventory** | Pod/Node/RBAC scope được ghi có nguồn | Thiếu evidence phải là UNKNOWN, không nâng trust | Independent cloud/CI/signer/attestation truth |

### 28.2. Các cổng kiểm soát bắt buộc theo tình huống

| Nếu workload… | Cần thêm kiểm nào? |
| --- | --- |
| Chạy code từ PR bên ngoài | T0 code quarantine, no prod creds, ephemeral strong isolation, restricted egress |
| Giữ dữ liệu D3 hoặc KMS signing | Strong identity/key separation, higher assurance Node/source, data access audit |
| Có public ingress | Threat model SSRF/RCE/DoS, egress, patch SLA, WAF/rate limits khi phù hợp |
| Có host privileges vì platform duty | Dedicated platform namespace/pool, scoped exception, signed image, audit và TTL |
| Chạy đa tenant | Namespace/RBAC không đủ, đánh host/kernel/network/storage boundary và isolation |
| Dùng PVC/shared DB | Ownership, encryption, snapshots, integrity, multi-writer/fencing |
| Đã bị compromise hoặc signer nghi lộ | Freeze/preserve/revoke/rebuild trust chain, không promote theo nhãn cũ |
| Không có API audit/agent coverage | Mark UNKNOWN, restore telemetry hoặc dùng controlled compensating path |

### 28.3. Quy tắc báo cáo hoàn thành bài học

Người học phải có thể **trình bày bằng chứng**, không chỉ thao tác thành công:

1. Vì sao rủi ro được phân loại ở mức đó và giả định nào còn chưa rõ?
2. Vì sao profile yêu cầu các controls tương ứng?
3. Bằng chứng về artifact/Pod/Node/identity/telemetry đến từ nguồn nào?
4. Negative test nào chứng minh hard gate đang thực thi?
5. Nếu còn exception/gap, ai phê duyệt, tới khi nào và sẽ bỏ bằng cách nào?
6. Nếu xảy ra incident, ai có quyền containment và nguồn sạch để recovery?

## 29. Câu hỏi tự đánh giá và đáp án gợi ý

### 29.1. Câu hỏi

**Câu 1.** Khác biệt giữa inherent risk và residual risk là gì?

**Câu 2.** Vì sao không thể gán “risk thấp” chỉ dựa vào dữ liệu D0 công khai?

**Câu 3.** D0–D3, R1–R4, T0–T3 và G0–G3 biểu diễn bốn thuộc tính nào?

**Câu 4.** Một asset có impact 3 và likelihood 3 theo bảng đào tạo sẽ là mức R nào? Nó có luôn đúng cho mọi tổ chức không?

**Câu 5.** Nếu một critical signing service có xác suất bị xâm nhập thấp nhưng hậu quả cực lớn, vì sao không chỉ tin score nhỏ?

**Câu 6.** Khi workload thiếu owner/data classification hoặc không có evidence về Node, nên đặt trạng thái gì?

**Câu 7.** Một image được ký đúng signer có được gọi là an toàn tuyệt đối không?

**Câu 8.** Phân biệt image digest, tag, signature, build provenance và SBOM.

**Câu 9.** Nếu signer/CI builder bị chiếm, một image đã ký trước đó có còn tự động T2 không?

**Câu 10.** Vì sao một Pod có image đã verify T2, policy T2 nhưng Node T1 không thể “lấy trung bình” thành T2?

**Câu 11.** Tại sao code PR chưa được review có thể rủi ro R4 nhưng phải chạy profile G0 quarantine?

**Câu 12.** Một untrusted CI job được phép mount Docker socket vì “không có secrets trong job” không?

**Câu 13.** PSS có những mức nào và chúng có tương ứng R1/R2/R3/G1/G2/G3 không?

**Câu 14.** PSA `enforce` là theo Pod hay namespace? Hậu quả khi sửa nhãn namespace thành `privileged`?

**Câu 15.** `pod-security.kubernetes.io/audit=restricted` có tự bật API audit backend/SIEM không?

**Câu 16.** Vì sao PSA Restricted không xác minh image signer/Node/image provenance?

**Câu 17.** Một CEL ValidatingAdmissionPolicy tự gọi registry để verify chữ ký Cosign có phải khả năng mặc định không?

**Câu 18.** Namespace tách riêng có đủ bảo đảm hai Pods của tenant khác nhau không chia kernel không?

**Câu 19.** Vì sao label `security.example.invalid/trust-pool=verified` không đủ chứng minh Node trusted?

**Câu 20.** Node `Ready=true` cho biết gì? Nó chưa chứng minh được những gì?

**Câu 21.** NetworkPolicy object có mặt có chứng minh traffic bị CNI chặn đúng không?

**Câu 22.** Kubernetes NetworkPolicy chuẩn có tự định nghĩa egress tới FQDN như `api.example.invalid` không?

**Câu 23.** Tại sao ServiceAccount không cần Kubernetes API nên thường dùng `automountServiceAccountToken: false`?

**Câu 24.** Vì sao `get pods/log` cũng có thể làm lộ Secrets dù không có `get secrets`?

**Câu 25.** Cấp `cluster-admin` cho một app được ký image T3 có thể làm thay mức rủi ro không?

**Câu 26.** Vì sao một Pod Restricted vẫn có thể gây rủi ro dữ liệu qua PVC hoặc cloud IAM?

**Câu 27.** Ngoại lệ hostPath cho một platform log agent phải có những thông tin nào?

**Câu 28.** Vì sao wildcard exception `namespace=*` hoặc không có thời hạn là rủi ro?

**Câu 29.** Một exception được business owner ký có đủ thay thế evidence technical gate FAIL không?

**Câu 30.** Nếu scan PASS lúc build nhưng ngày mai có CVE đang bị khai thác, cần đổi gì?

**Câu 31.** Nếu hệ thống không ghi nhận alert sau khi upgrade logging agent, có thể nâng monitoring assurance không?

**Câu 32.** Trong Lab A, tại sao `billing-node-gap` phải NO-GO còn `unknown-node` phải REVIEW?

**Câu 33.** Trong Lab A, kết quả `SANDBOX_ONLY` có nghĩa có thể deploy vào production không?

**Câu 34.** Trong Lab B, Rego good Pod PASS có chứng minh Kubernetes PSA và image signature PASS không?

**Câu 35.** Trong Lab C, tại sao partial Pod có thể qua Baseline dry-run nhưng không qua Restricted?

**Câu 36.** Trong Lab C, privileged dry-run bị từ chối có chứng minh SIEM production đã phát alert không?

**Câu 37.** Trong Lab D, network none/cap drop/rootfs RO có xác thực code/CI/node trust không?

**Câu 38.** Trong Lab E, người học không được quyền đọc Node/RoleBinding, nên ghi PASS hay NOT_VERIFIED?

**Câu 39.** Khi signing identity hoặc Node bị nghi compromised trong runtime, phải cập nhật hồ sơ R/T/G thế nào?

**Câu 40.** Ngoài deployment, khi xóa workload cần thu hồi những tài nguyên và quyền nào?

### 29.2. Đáp án gợi ý

1. **Inherent risk** là rủi ro của kịch bản trước khi xét hiệu lực controls; **residual risk** còn lại sau khi các controls đã được chứng minh hoạt động, không chỉ được viết trên giấy.
2. D0 chỉ nói dữ liệu công khai; untrusted code, host socket, Kubernetes/cloud IAM hoặc service outage vẫn có thể gây hậu quả lớn.
3. D = nhạy cảm dữ liệu; R = rủi ro theo threat scenario; T = mức bảo đảm evidence ở trust boundary; G = profile các controls/đường triển khai.
4. `3 × 3 = 9` → R3 theo bảng minh họa. Ngưỡng không phải tiêu chuẩn phổ quát; luật, impact và overrides có thể khác.
5. Kịch bản high-impact đặc biệt có hard gate/obligation, không giảm nhẹ vì một điểm trung bình hoặc likelihood thiếu evidence.
6. `UNKNOWN/REVIEW`, hoặc `NO-GO` khi mandatory gate thiếu. Chỉ dùng sandbox cách ly nếu policy cho phép và có owner.
7. **Không.** Signature kiểm integrity/identity claim theo trust root; không chứng minh code không có CVE, signer chưa bị lộ hoặc runtime/Node sạch.
8. Tag là tên có thể thay; digest định danh OCI content; signature xác thực claim nguồn bằng key/identity; provenance mô tả source/builder/materials; SBOM liệt kê components với coverage hữu hạn.
9. Không tự động. Phải điều tra phạm vi compromise, signer/key/issuer revocation, release pipeline và tái xác minh từ nguồn độc lập.
10. Node là một boundary có thể điều khiển Pods/volumes/credentials; T1 ở critical boundary phải được khắc phục hoặc có approved compensating path, không cho trung bình che gap.
11. R4 phản ánh khả năng gây hại nếu mã chưa tin thoát sandbox; G0 là **đường thực thi cách ly**, không phải chứng chỉ nâng code T0 thành trusted.
12. **Không theo mặc định.** Runtime socket có thể tạo hoặc quản trị containers/host và ảnh hưởng tenant khác; thiếu Secret trong job không bảo đảm Node/daemon không có quyền.
13. `Privileged`, `Baseline`, `Restricted`. Chúng là standards của Pod security, **không** phải R/T/G framework.
14. PSA mode xác định theo namespace; downgrade về Privileged có thể cho phép Pods nguy hiểm ngoài exception, ảnh hưởng cả tenant workloads trong namespace.
15. **Không.** PSA audit mode và Kubernetes API audit sink/policy là cơ chế khác nhau; cần kiểm backend/ingestion thực.
16. Restricted kiểm subset Pod security fields; signer/registry/CI, IAM, Node, network, data và runtime cần controls riêng.
17. Không. CEL admission expression không tự có network verification tới registry/Cosign; cần verifier/admission architecture được tích hợp.
18. **Không.** Pods khác namespace vẫn có thể dùng chung Node/kernel/runtime; cần đánh isolation, network, storage và cloud IAM.
19. Label có thể do actor hoặc kubelet tự gắn/sửa nếu policy không bảo vệ; cần protected labeling, Node/RuntimeClass/IaC verification và placement tests.
20. Node Ready cho biết kubelet báo trạng thái health; không chứng minh golden image/firmware/kernel integrity, cloud IAM hoặc attacker chưa chiếm host.
21. **Không.** Phải có CNI hỗ trợ, selectors/ports đúng và positive/negative connectivity tests.
22. Native NetworkPolicy chuẩn không có FQDN egress policy; dùng CNI extension/proxy/egress gateway được platform quản trị nếu cần.
23. Giảm bề mặt lộ API token và blast radius. Nếu app cần API phải cấp audience/TTL/RBAC phù hợp, không copy token cứng vào image.
24. Ứng dụng có thể log nhầm JWT/Secret; người đọc `pods/log` xem được output đó, dù không có API quyền `get secrets`.
25. **Có.** Image trust không bù cloud/Kubernetes privilege escalation; quyền admin tạo high-impact override.
26. PSS không tự kiểm DB permissions, PVC data integrity, cloud IAM, token disclosure hoặc cross-tenant egress.
27. Namespace/SA/image/path/read-only/owner/ticket, nguyên nhân, controls bù, approval độc lập, TTL, hit count và exit plan.
28. Wildcard có thể mở rộng tới tài sản khác và tồn tại qua thay đổi/incident; thiếu hạn làm security downgrade lâu dài.
29. **Không.** Risk acceptance chỉ chấp nhận residual risk theo policy; không biến `unverified` thành `verified` và không vượt non-waivable gates.
30. Re-evaluate exploitability/impact, nâng risk/priority nếu cần, kiểm runtime exposure, patch/rebuild release từ nguồn verify, xét compensating controls và incident handling.
31. **Không.** No alerts có thể do collection gap; kiểm heartbeat/drops/ingest lag/rules, giữ trạng thái `UNKNOWN` nếu thiếu.
32. Billing Node T1 **đã biết không đạt** required assurance → NO-GO; unknown-node **thiếu dữ liệu** → REVIEW. Cả hai chưa được promote.
33. Không. Đây là quyền **chạy kiểm thử trong sandbox cách ly** khi conditions PASS, không có nghĩa code T0 được approve production.
34. **Không.** Conftest chỉ chạy static checks trong policy demo, không xác minh API server admission, signer, CI hay Node/cloud evidence.
35. Baseline không yêu cầu mọi controls của Restricted như runAsNonRoot/explicit APE false/drop ALL/RuntimeDefault; Restricted kiểm nhiều hơn.
36. Không. Dry-run chứng minh admission decision trên kind, chưa chứng minh API audit backend/SIEM được bật hoặc detector nhận record.
37. **Không.** Các flags hạn quyền ở runtime theo Docker; artifact digest/signature/provenance và Node trust phải kiểm riêng.
38. `NOT_VERIFIED/UNKNOWN`, không tự nâng quyền hoặc suy từ Pod Ready; liên hệ owner có quyền để thu evidence phù hợp.
39. Hạ/đánh lại assurance ở boundary bị ảnh hưởng, reclassify exposure/risk, freeze/preserve/contain, revoke credentials và rebuild/verify trust chain; không giữ nhãn Approved cũ.
40. Rà ServiceAccounts/RBAC, cloud IAM/STS, Secrets, PVC/object storage/backups, ingress/DNS, registry credentials, CI grants, encryption/KMS, audit/retention và orphaned resources.

### 29.3. Bài tập tổng hợp có thể chấm theo bằng chứng

Một nhóm nộp hồ sơ “G3/T3” cho hệ thống xử lý tài liệu restricted:

~~~text
Data: D3 — regulated customer documents
Public exposure: upload API to external clients
CI: image digest pinned, a signature exists
Signer: identity not validated by independent verifier
Pod: PSA Restricted, non-root, drop ALL capabilities
KSA: one RoleBinding grants list secrets in namespace
Node: Ready, no approved image/boot attestation evidence
NetworkPolicy: default-deny object exists, CNI enforce untested
SIEM: 0 alerts in 7 days, collector heartbeats absent for 2 nodes
Backup: last restore drill UNKNOWN
Approval: application team self-signed the entire profile
Requested decision: APPROVED for production
~~~

**Yêu cầu người học:**

1. Nêu ít nhất tám điểm **không đủ bằng chứng** hoặc vượt quyền theo các trust boundaries.
2. Phân biệt điều nào đã thấy (PodSpec, Node Ready, policy object) và điều nào chỉ được khẳng định tự khai (signer trusted, CNI enforce, T3).
3. Xác định data/risk/profile được yêu cầu, nhưng **không tự đoán likelihood=1** khi chưa có threat review.
4. Đề xuất **NO-GO/REVIEW** với các prerequisites cụ thể để chuyển thành APPROVED, và ai chịu từng việc.
5. Đưa ra một positive/negative admission test và một network connectivity test trong sandbox thích hợp, không tác động production.
6. Nêu cách cấp quyền hẹp hơn thay `list secrets`, nhưng không đọc Secret values trong quá trình review.
7. Nêu phương án nếu risk owner yêu cầu triển khai khẩn nhưng các hard gates thuộc diện non-waivable.

**Định hướng chấm:** Signature có mặt chưa đủ nếu không kiểm issuer/identity; Pod Restricted không bảo đảm IAM/Node/network/storage; Node Ready không chứng minh golden image; NetworkPolicy presence không chứng minh CNI; “0 alerts” khi agent không heartbeat là **coverage gap**; quyền `list secrets` và self-approval cần sửa; restore drill UNKNOWN ảnh hưởng recovery readiness. Người học phải có decision record với technical gaps, owners, remediation, re-test, expiry; không dùng một nhãn G3 để kết luận đã an toàn.

## 30. Tài liệu tham khảo và thực hành tiếp nối

### 30.1. Risk management và container governance

- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): phương pháp xác định threat, likelihood, impact và uncertainty khi đánh giá rủi ro; không có bảng R/T/G y hệt mô hình đào tạo.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): Govern, Identify, Protect, Detect, Respond, Recover và các nguyên tắc quản trị theo rủi ro.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): phân tầng image/registry/orchestrator/container/host, risk và security controls.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): governance của secure development, build/release practices và artifact integrity.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): phản ứng, phục hồi và cải tiến quy trình theo risk/impact.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): các kiểm soát Kubernetes hardening có thể kiểm.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle, rotation/revocation và bảo vệ credentials.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security logging, privacy, redaction và bảo vệ evidence.

### 30.2. Kubernetes admission, policy, Node và identity

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): ba mức Privileged, Baseline, Restricted và security controls theo policy version.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): labels enforce/warn/audit, namespace policy và version pinning.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): các bước admission trong API request lifecycle.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation có giới hạn và policy bindings.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, rootfs và privilege escalation.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Binding, verbs/resources và `resourceNames`.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identities, token projection và Kubernetes API authorization.
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): hạn quyền, rotation và không để lộ Secret.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress/API semantics, khả năng hỗ trợ của CNI.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, conditions và kubelet.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): kubelet permissions và NodeRestriction.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): sandbox handler và scheduling requirements.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): hạn resource usage giữa namespaces/tenants.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): authenticated API actor/action evidence theo audit policy/backend.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): container/CRI/node logs và collection.

### 30.3. Supply chain, policy-as-code và runtime

- [OCI — Image Specification](https://github.com/opencontainers/image-spec): image manifests, platform indexes và content-addressed digests.
- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/): xác minh signatures, identity/issuer/trust policy cho OCI artifacts.
- [SLSA — Supply-chain Security Framework](https://slsa.dev/spec/): build provenance, trustworthy builder và attack scenarios.
- [Open Policy Agent — Rego](https://www.openpolicyagent.org/docs/policy-language): policy language cho kiểm quyết định theo dữ liệu với quy tắc rõ.
- [Conftest — Documentation](https://www.conftest.dev/): kiểm YAML/JSON/Terraform/Kubernetes manifests bằng OPA/Rego trong CI.
- [OpenGitOps — Principles](https://opengitops.dev/): desired state được version và reconcile liên tục.
- [Falco — Runtime Security](https://falco.org/docs/): behavioral process/file/network detection và source limitations.
- [Docker — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory constraints và giới hạn Docker container.
- [Docker — Container Run CLI](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--cap-drop`, `--network`, `--user`, `--tmpfs`.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): cách tạo cluster Kubernetes sandbox và dọn đúng tên.
- [jq — Manual](https://jqlang.org/manual/): xử lý JSON/JSONL và unit checks trong lab phân loại.

### 30.4. Từ tài liệu sang chính sách tổ chức

Các bước chuyển mô hình bài học thành quy trình thực tế:

1. **Chọn khung risk chính thức:** Risk appetite, impact categories, likelihood criteria, required evidence, legal obligations và người có thẩm quyền. R1–R4/D0–D3/T0–T3/G0–G3 chỉ là điểm xuất phát, không phải tiêu chuẩn doanh nghiệp tự có.
2. **Xây inventory có owner:** Workload, data, tenant, image/Node pools, namespace, Secret/IAM/CSI/network dependencies và incident contacts.
3. **Thực thi hard gates:** CI/source, signed/approved artifacts, admission, RBAC/IAM, Node/security baseline; mỗi control có positive/negative tests.
4. **Bảo vệ decision inputs:** Không tin application labels do tenant tự khai; verification reports và approvals cần quyền ghi/đọc phù hợp và audit.
5. **Theo dõi residual risk:** Exceptions có TTL/owner, posture drift, CVE/signing incidents, loss of telemetry, Node/IAM changes; tự động yêu cầu review lại.
6. **Tập response/recovery:** Dựng lại image/Node từ nguồn đã kiểm, rotate credentials, xử lý data integrity và tránh quay lại trạng thái lỗi.

**Giới hạn áp dụng:** Các ví dụ và ngưỡng trong bài không thay văn bản pháp luật, kiểm toán tuân thủ hoặc security architecture review. Trước triển khai thật, đối chiếu Kubernetes/OPA/Conftest/Docker/CSI/CNI/cloud versions, khả năng cấp quyền, managed control-plane features và chính sách an toàn riêng của tổ chức. Không coi lệnh lab chưa chạy là bằng chứng kiểm một cluster production.

---

**Điểm cốt lõi:** **Phân loại rủi ro, độ nhạy dữ liệu, mức bảo đảm và profile kiểm soát là các trục khác nhau.** Một workload không trở nên an toàn vì chỉ được gắn nhãn R1 hoặc T3, có image signature hay Pod `Ready`. Quyết định DevSecOps phải dựa trên **threat scenarios và impact**, kiểm bằng chứng ở từng trust boundary **source/build → image/registry → Pod/identity → Node/network/storage → runtime/monitoring**, áp **hard gates và separation of duties**, đồng thời ghi rõ ngoại lệ/expiry và residual risk. **UNKNOWN không phải PASS; không lấy trung bình các bằng chứng tốt để bù một ranh giới quan trọng không đạt.** Khi bằng chứng suy giảm, đánh giá lại và khôi phục từ nguồn đủ tin cậy trước khi tiếp tục quyền truy cập hoặc traffic nhạy cảm.













