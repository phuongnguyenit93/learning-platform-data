# Chuyển mô hình đe dọa thành yêu cầu và kiểm chứng bảo mật

## Mục tiêu học tập và bối cảnh

Trong chương **Mô hình đe dọa** của `DEVSECOPS_CONTAINER_SECURITY`, việc vẽ sơ đồ luồng dữ liệu, tìm điểm vào và liệt kê kịch bản tấn công mới chỉ là một nửa công việc. Giá trị thực sự xuất hiện khi nhóm chuyển các phát hiện đó thành **yêu cầu bảo mật rõ ràng, có người chịu trách nhiệm, có tiêu chí chấp nhận và có bằng chứng đã kiểm chứng**.

Module này tập trung bảo mật container xuyên suốt **build → phân phối image → triển khai → chạy workload → giám sát và ứng phó**, từ thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes và giám sát runtime. Bài này kết nối những chủ đề đó thành một vòng lặp ra quyết định có thể đưa vào backlog, CI/CD, quy trình phát hành và vận hành.

Sau bài học, người học có thể:

1. Diễn giải một phát hiện trong threat model thành yêu cầu bảo mật **cụ thể, kiểm thử được và gắn với rủi ro**.
2. Tách bạch **kịch bản đe dọa**, **mục tiêu kiểm soát**, **yêu cầu**, **cách triển khai**, **tiêu chí chấp nhận** và **bằng chứng**.
3. Tạo ma trận truy vết từ tài sản và kịch bản đe dọa tới owner, kiểm soát, phép thử, kết quả và trạng thái xử lý.
4. Thiết kế phép thử tích cực và tiêu cực cho image, registry, pipeline, Pod, Kubernetes RBAC, network, secrets và runtime monitoring.
5. Đưa kiểm chứng vào các mốc SDLC phù hợp, xử lý thất bại và ngoại lệ có thời hạn, rồi cập nhật mô hình đe dọa khi kiến trúc thay đổi.

**Tư tưởng cốt lõi:** câu “cần tăng bảo mật container” không đủ để kỹ sư triển khai hoặc QA kiểm chứng. Cần nói được **ai phải ngăn hành động nào, trong điều kiện nào, bằng cơ chế gì, và làm sao chứng minh cơ chế đang có hiệu lực**.

## 1. Từ phát hiện đến bằng chứng: một chuỗi có thể truy vết

Một bản threat model có thể mô tả actor, entry point, trust boundary, tài sản, điều kiện khai thác và hậu quả. Nhưng danh sách đe dọa tự nó không thay đổi cấu hình thực tế. Nhóm cần biến từng đe dọa ưu tiên thành công việc kỹ thuật và kiểm chứng kết quả.

```mermaid
flowchart TD
    A[Tài sản và ranh giới tin cậy] --> B[Kịch bản đe dọa có ID]
    B --> C[Đánh giá rủi ro và ưu tiên]
    C --> D[Mục tiêu kiểm soát]
    D --> E[Yêu cầu bảo mật đo được]
    E --> F[Thiết kế / cấu hình / quy trình]
    E --> G[Tiêu chí chấp nhận và kiểm thử]
    F --> H[Thực thi tại build / deploy / runtime]
    G --> I[Bằng chứng kết quả]
    H --> I
    I --> J{Đạt mục tiêu?}
    J -->|Đạt| K[Đóng yêu cầu có điều kiện và theo dõi thay đổi]
    J -->|Không đạt| L[Sửa lỗi hoặc quản lý ngoại lệ]
    L --> F
    K --> M[Đánh giá lại khi kiến trúc / mối đe dọa đổi]
    M --> B
```

Chuỗi trên có các đối tượng khác nhau:

| Đối tượng | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tài sản** | Điều gì cần bảo vệ? | Secret của database production và tính toàn vẹn image release |
| **Threat scenario** | Actor làm gì, qua điều kiện nào, gây hậu quả gì? | Người có token CI bị lộ push image thay thế lên repo production |
| **Mục tiêu kiểm soát** | Trạng thái an toàn mong muốn là gì? | Chỉ artefact từ pipeline release tin cậy được vào production |
| **Security requirement** | Hệ thống/quy trình **phải** bảo đảm điều gì? | Deployment production phải bị từ chối nếu image không thỏa chính sách xác minh nguồn gốc |
| **Implementation/control** | Kỹ thuật nào thực hiện yêu cầu? | Registry ACL, digest pinning, ký artefact và admission policy |
| **Acceptance criterion** | Khi nào có thể nói yêu cầu đạt? | Image hợp lệ được cho phép, image sai signer/digest bị từ chối |
| **Verification evidence** | Dữ kiện nào chứng minh kết quả? | Admission decision, CI result, digest, policy version, log có thời gian |
| **Residual risk** | Sau kiểm soát vẫn còn rủi ro gì? | Nếu signing identity/build pipeline bị chiếm, artefact độc hại vẫn có thể được ký |

Không đồng nhất một công cụ với một yêu cầu. Ví dụ “dùng Trivy” là một lựa chọn triển khai, chưa trả lời **quét cái gì, khi nào, ngưỡng xử lý, ai duyệt ngoại lệ và có được phát hành khi chưa xử lý không**. Tương tự, “có NetworkPolicy” không chứng minh CNI đã thực thi chặn lưu lượng không được phép.

### 1.1. Điều kiện đầu vào tối thiểu

Trước khi viết yêu cầu, nên có:

- Sơ đồ tài sản, dữ liệu, danh tính và **ranh giới tin cậy** của hệ thống thực tế.
- Các kịch bản có định danh ổn định (`T-001`, `T-002`...), nêu rõ actor, điểm vào, điều kiện cần, quyền ban đầu, đường tấn công, hậu quả.
- Quyền và kiểm soát đang tồn tại cùng **độ chắc chắn**: đã kiểm chứng, đang giả định hay chưa biết.
- Cách tổ chức đánh giá rủi ro: tác động, khả năng xảy ra, mức độ tiếp xúc, năng lực phát hiện, yêu cầu pháp lý/nghiệp vụ nếu áp dụng.
- Owner ứng dụng, CI/CD, registry, platform và security; môi trường được phép dùng để kiểm thử.

Khi thông tin chưa đủ, tạo yêu cầu **xác minh giả định** với thời hạn và owner. Không tự biến `Unknown` thành “đã an toàn” hoặc “chắc chắn khai thác được”.

## 2. Viết kịch bản đe dọa đủ cụ thể để sinh yêu cầu

Mẫu diễn đạt thực dụng:

> **T-[ID]:** Với quyền ban đầu `[actor + quyền T0]`, thông qua `[điểm vào/ranh giới]`, nếu `[điều kiện]`, actor có thể `[hành động]` lên `[tài sản]`, dẫn đến `[tác động]`. Kiểm soát hiện có: `[đã xác minh/chưa xác minh]`.

Ví dụ về chuỗi cung ứng:

**T-IMG-01:** Actor sử dụng credential registry có quyền push repository `team/catalog` có thể thay nội dung của tag đang được dùng để deploy nếu production tin vào tag mutable và thiếu chính sách xác minh artefact; kết quả là production có thể chạy image nằm ngoài quy trình release đã duyệt.

Ví dụ về runtime:

**T-POD-02:** Nếu API có lỗ hổng cho phép thực thi mã trong container và Pod tự mount service account token có quyền đọc Secret trên namespace, actor có thể dùng quyền đó truy cập Secret trái nhu cầu của ứng dụng, làm lộ credential và tăng vùng ảnh hưởng.

Ví dụ về mạng:

**T-NET-03:** Nếu một Pod bị chiếm và có egress không hạn chế, actor có thể kết nối đến dịch vụ nội bộ mà workload không cần dùng và thử lợi dụng chính sách truy cập yếu để tiếp cận dữ liệu khác.

Ba ví dụ này cần được phân biệt với **khẳng định thực trạng**. Trong threat model của dự án, điều kiện “registry có tag mutable”, “service account có quyền rộng”, “CNI thực thi NetworkPolicy” phải được kiểm chứng. Chỉ khi đó nhóm mới có thể kết luận rủi ro và ưu tiên một cách đáng tin cậy.

### 2.1. Đưa threat scenario về một trong bốn hướng xử lý

| Hướng | Cách hiểu | Khi nào phù hợp | Ghi lại gì? |
| --- | --- | --- | --- |
| **Giảm thiểu** (*mitigate*) | Thêm hoặc siết kiểm soát để giảm xác suất/tác động | Có biện pháp kỹ thuật hoặc quy trình khả thi | Yêu cầu, owner, phép thử, residual risk |
| **Loại bỏ** (*avoid*) | Bỏ tính năng/đường truy cập gây rủi ro | Đường vào không cần thiết | Bằng chứng đường đã bị đóng, kiểm tra không còn phụ thuộc |
| **Chuyển giao/chia sẻ** (*transfer/share*) | Phân bổ trách nhiệm hay hậu quả qua hợp đồng/dịch vụ | Có đối tác hạ tầng hoặc điều khoản xử lý | Phạm vi trách nhiệm, SLA, bằng chứng và rủi ro còn lại |
| **Chấp nhận có kiểm soát** (*accept*) | Tạm không sửa vì đánh đổi được phê duyệt | Có người có thẩm quyền, thời hạn và kế hoạch theo dõi | Lý do, owner, phạm vi, thời hạn, kiểm soát bù, tiêu chí tái đánh giá |

Chuyển giao trách nhiệm hoặc chấp nhận rủi ro **không có nghĩa rủi ro biến mất**. Không nên biến một exception thiếu người phê duyệt thành phép bỏ qua vô thời hạn cho release pipeline.

## 3. Viết yêu cầu bảo mật có thể triển khai và kiểm thử

Một yêu cầu tốt diễn đạt **hành vi hoặc điều kiện an toàn cần đạt**, thay vì chỉ liệt kê tên sản phẩm/công cụ. Công thức gợi ý:

> **SEC-[ID]:** Trong `[phạm vi/môi trường]`, `[chủ thể hoặc thành phần]` **PHẢI** `[thực hiện/ngăn hành động]` trên `[đối tượng]` theo `[điều kiện/giới hạn]`. Khi vi phạm, hệ thống `[từ chối/cảnh báo/cô lập]`. Kết quả được kiểm chứng bằng `[phép thử và bằng chứng]`.

Ví dụ:

| Phát biểu chưa đủ | Yêu cầu cụ thể hơn | Kiểm chứng tương ứng |
| --- | --- | --- |
| “Bảo vệ image.” | `SEC-IMG-01`: Production chỉ chấp nhận image được tham chiếu bằng digest và đáp ứng chính sách trust của tổ chức tại thời điểm deploy | Artefact hợp lệ pass; image không thỏa policy bị admission từ chối; lưu digest và policy version |
| “Chạy container an toàn.” | `SEC-RUN-01`: Workload API chạy UID không phải 0, cấm privilege escalation, bỏ capabilities không cần, dùng seccomp profile theo baseline được duyệt | Pod chạy hợp lệ, Pod vi phạm bị admission từ chối; đối chiếu runtime spec |
| “Giới hạn quyền Kubernetes.” | `SEC-IAM-01`: `catalog-api` không có quyền đọc Secret hoặc sửa workload khi không có nhu cầu nghiệp vụ | Review RoleBinding/ClusterRoleBinding; kiểm tra RBAC; audit truy cập bị từ chối |
| “Chặn truy cập mạng không cần.” | `SEC-NET-01`: Pod chỉ được egress đến DNS và database đã định nghĩa trong ma trận luồng | Kết nối cho phép thành công, đích ngoài allowlist thất bại trên CNI đang enforce |
| “Không để lộ secrets.” | `SEC-SEC-01`: Secret production không nằm trong Dockerfile, image layer, build log hoặc artefact công khai | Kiểm tra nguồn, log/artefact được bảo vệ và secret scanning; luồng build thử nghiệm được xác nhận |
| “Có giám sát.” | `SEC-DET-01`: Sự kiện tạo process bất thường trong container API phải được gửi đến hệ thống giám sát theo độ trễ vận hành được phê duyệt | Test phát sự kiện vô hại có kiểm soát; xác nhận alert, timestamp và đường chuyển cho owner |

Những ngưỡng như thời gian cảnh báo, mức độ nghiêm trọng chặn release hay thời hạn rotation phải được tổ chức thống nhất từ nhu cầu và khả năng hệ thống. Tránh tự chọn một con số tùy ý rồi coi đó là chuẩn chung.

### 3.1. Sáu thuộc tính của một yêu cầu đạt chất lượng

1. **Có phạm vi rõ:** môi trường `prod` hay `staging`, namespace, loại workload, repository, release path; không dùng “mọi nơi” khi chưa biết vùng bao phủ.
2. **Gắn với nguy cơ cụ thể:** liên kết ít nhất một threat ID, tài sản và mục tiêu kiểm soát. Một yêu cầu có thể xử lý nhiều kịch bản.
3. **Có ngôn ngữ bắt buộc và hành vi quan sát được:** “PHẢI từ chối”, “PHẢI ghi log”, “KHÔNG được mount token”, thay cho “nên an toàn”.
4. **Có tiêu chí chấp nhận khách quan:** điều kiện pass/fail, cả trường hợp hợp lệ và vi phạm; không đánh giá bằng cảm nhận.
5. **Có ownership và thời điểm:** ai triển khai, ai xác nhận, mốc triển khai, quy trình exception và ngày xem xét lại.
6. **Có tính thực thi:** công cụ admission/CNI/runtime hỗ trợ được tính năng; không yêu cầu thứ nền tảng hiện tại không thể thực thi mà không ghi rõ phụ thuộc.

### 3.2. Phân biệt yêu cầu chức năng bảo mật và yêu cầu bảo đảm

**Yêu cầu kiểm soát/hành vi** nói hệ thống phải làm gì: chỉ cho phép image từ nguồn tin cậy, không chạy privileged container, chỉ cho workload đọc đúng Secret. **Yêu cầu bảo đảm/kiểm chứng** nói phải có bằng chứng kiểm soát làm đúng: policy test chạy ở mỗi release; kết quả admission và audit log được lưu; danh sách exception được review định kỳ.

Ví dụ `SEC-IMG-01` yêu cầu admission chặn image trái policy, còn `SEC-ASSURE-01` yêu cầu release pipeline lưu kết quả test admission có chứa image digest, policy revision, thời gian và người phê duyệt. Hai yêu cầu bổ trợ nhau; test chỉ kiểm tra manifest tĩnh không chứng minh admission đang thực sự thực thi trên cluster.

## 4. Ưu tiên yêu cầu theo rủi ro và mức độ bảo vệ cần thiết

Không phải mọi phát hiện đều dẫn đến một gate cứng ngay. Quyết định cần xét **tác động lên tài sản**, khả năng tiếp cận, điều kiện khai thác, độ rộng quyền, mức độ tin cậy của kiểm soát và độ chắc chắn của bằng chứng. Thang `Cao / Trung bình / Thấp / Chưa xác minh` có thể dùng khi chưa có hệ thống scoring chính thức.

Ví dụ: một CVE mức nghiêm trọng cao trong thư viện không sử dụng hoặc không thể tới được từ interface hiện tại có mức ưu tiên khác với một lỗ hổng thực thi mã dễ tiếp cận ở API production. Tuy nhiên, không suy ra “không dùng → hoàn toàn không có rủi ro” nếu thiếu bằng chứng. Với image scanning, CVSS/EPSS/KEV và thông tin môi trường có thể là **đầu vào** phân loại, không thay thế đánh giá kịch bản và mức ảnh hưởng.

Một hàng backlog nên chứa ít nhất:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `threat_id` | `T-IMG-01` | Định danh ổn định để đối chiếu threat model |
| `requirement_id` | `SEC-IMG-01` | Một yêu cầu có thể gắn nhiều threat ID |
| `risk_level` + lý do | Cao, vì image production có thể bị thay nếu token push bị chiếm | Giữ lý do, không chỉ nhãn |
| `assumption/confidence` | Registry tag mutable; trạng thái admission chưa xác minh | Phân biệt observed/assumed/unknown |
| `owner` | Platform + security reviewer | Một owner điều phối rõ ràng |
| `acceptance` | Image không phù hợp trust policy bị từ chối | Kiểm thử được, gồm negative test |
| `evidence_link` | Bản ghi test CI và audit admission | Không nhúng credential/secrets vào ticket |
| `due_date/status` | Mốc release đã chốt; `In progress` | Không tự coi đã hoàn thành khi mới merge code |
| `residual_risk/exception` | Rủi ro signing identity bị chiếm; exception có hạn nếu có | Được xác nhận lại sau triển khai |

### 4.1. Chọn điểm kiểm tra đúng vòng đời

| Mốc | Điều cần ngăn/chứng minh | Ví dụ phép thử và thông tin lưu |
| --- | --- | --- |
| **Design/review** | Sai sơ đồ tin cậy, thiếu owner, trust assumption sai | Threat-model review, security requirement checklist, ADR |
| **PR/pre-merge** | Lộ secret, phụ thuộc độc hại, Dockerfile/manifest sai baseline | Secret scanner, SCA, static policy validation, unit tests |
| **Build** | Artefact không biết nguồn, runner quyền rộng | Isolated builder, SBOM, provenance, image scan, build log |
| **Release/registry** | Push sai repo, thay tag/artefact, signer không tin cậy | ACL test, digest, chữ ký/attestation, registry audit |
| **Pre-deploy/admission** | Pod/image không phù hợp baseline | Admission policy test trong cluster thử nghiệm, deploy by digest |
| **Runtime** | Leo thang đặc quyền, di chuyển ngang, truy cập secret bất thường | Runtime behavior test, network verification, audit/alert check |
| **Định kỳ/after incident** | Drift, CVE mới, policy thay đổi, tín hiệu bị mất | Re-scan, access review, threat-model update, incident rehearsal |

Nếu kiểm soát là bắt buộc để bảo vệ production, phải quyết định gate nào **fail closed** khi không có kết quả hoặc tool lỗi. Chỉ có dashboard cảnh báo nhưng không ai xử lý thì chưa đáp ứng yêu cầu ngăn chặn.

## 5. Ma trận chuyển đe dọa thành yêu cầu và phép thử

Ma trận dưới đây minh họa cách bao phủ từ supply chain đến runtime. Các ID và yêu cầu là ví dụ; khi dùng thực tế cần đặt phù hợp hệ thống, ownership, rủi ro và chính sách tổ chức.

| Threat ID / rủi ro | Security requirement tối thiểu | Kiểm chứng tích cực (được phép) | Kiểm chứng tiêu cực (phải bị chặn/phát hiện) | Nơi thực thi và owner |
| --- | --- | --- | --- | --- |
| `T-BLD-01`: input PR không tin cậy chiếm runner/secret | `SEC-CI-01`: untrusted PR không được dùng credential release; job chỉ có quyền cần thiết | PR check không cần secret vẫn chạy | PR job không lấy được release secret/push production; CI log minh chứng | CI policy, DevOps |
| `T-DEP-01`: dependency bị thay không được nhận diện | `SEC-SBOM-01`: mỗi image release có SBOM gắn digest và lưu cùng release evidence | SBOM của image hợp lệ có thể truy xuất/đối chiếu digest | Release thiếu SBOM bị chặn hoặc xử lý theo exception đã duyệt | Build/release pipeline, AppSec |
| `T-CVE-01`: image có lỗ hổng chưa xử lý | `SEC-SCAN-01`: image được scan; phát hiện vượt ngưỡng rủi ro phải xử lý hoặc có ngoại lệ có hạn | Image đạt policy scan được phát hành | Image vượt policy không được phát hành không có approval | Scanner/gate, AppSec + owner ứng dụng |
| `T-IMG-01`: artefact bị thay | `SEC-IMG-01`: production chỉ deploy image theo digest và trust policy được duyệt | Image từ release tin cậy được chấp nhận | Image sai signer/registry/digest hoặc thiếu chứng thực theo policy bị từ chối | Registry + admission, Platform |
| `T-POD-01`: Pod có quyền Linux quá rộng | `SEC-POD-01`: Pod phải đáp ứng baseline non-root, drop capabilities, no privilege escalation, seccomp phù hợp | Pod compliant khởi động | Pod privileged hoặc bỏ seccomp trái policy bị từ chối | Admission/runtime, Platform |
| `T-IAM-01`: token Pod đọc Secret không cần thiết | `SEC-RBAC-01`: workload không gọi API không được mount token; SA không có quyền đọc Secret | Ứng dụng hoạt động không cần API token | SA không `get/list` Secret; truy vấn trái quyền bị từ chối | Kubernetes RBAC/SA, Platform |
| `T-SEC-01`: secret lộ trong artefact | `SEC-SECRET-01`: credential không tồn tại trong image, source, log build hay artefact phát hành | Build với secret mount được phê duyệt hoàn thành | Canary secret thử nghiệm không xuất hiện trong image/layer/log | CI/build + secrets, DevOps |
| `T-NET-01`: di chuyển ngang từ Pod bị chiếm | `SEC-NET-01`: default-deny và allowlist đúng luồng nghiệp vụ; CNI phải enforce | Pod kết nối được database/DNS đã chọn | Pod bị từ chối đến endpoint không allow | CNI/NetworkPolicy, Platform |
| `T-OBS-01`: tiến trình bất thường không bị phát hiện | `SEC-DET-01`: runtime alert của hành vi được chọn phải tới kênh trực có owner | Hoạt động hợp lệ không làm nhiễu bất thường | Test event an toàn kích hoạt alert và được ghi nhận | Runtime sensor + SIEM, SecOps |
| `T-IR-01`: credential bị lộ không thu hồi kịp | `SEC-IR-01`: có playbook thu hồi và redeploy theo image đã xác minh | Diễn tập rotate/redeploy trên staging thành công | Diễn tập credential bị revoke không dùng được nữa | IAM/incident process, Security + SRE |

**Một threat có thể cần nhiều control; một control có thể xử lý nhiều threat.** Ví dụ quy định `runAsNonRoot` giảm khả năng lạm dụng quyền process sau foothold nhưng không giải quyết image bị cài mã độc từ build. Nên tránh “đánh dấu đã xử lý” cho `T-IMG-01` chỉ vì container chạy non-root.

### 5.1. Lập ma trận truy vết với quan hệ nhiều-nhiều

```mermaid
flowchart LR
    T1[T-IMG-01: image substitution] --> R1[SEC-IMG-01: trust admission]
    T1 --> R2[SEC-REG-01: hạn quyền push]
    T2[T-BLD-01: CI compromise] --> R2
    T2 --> R3[SEC-CI-01: isolate runner/secret]
    R1 --> V1[VER-IMG-01: admission policy tests]
    R2 --> V2[VER-REG-01: registry access tests]
    R3 --> V3[VER-CI-01: PR job permission tests]
    V1 --> E1[Evidence: quyết định admission]
    V2 --> E2[Evidence: ACL + audit]
    V3 --> E3[Evidence: CI run + token scope]
```

Khuyến khích dùng ID riêng cho **threat**, **requirement**, **verification** và **evidence** để thay đổi thiết kế mà vẫn truy vết được: một test có thể xác nhận nhiều yêu cầu, và một yêu cầu có thể có cả static test, integration test và runtime test.

## 6. Phân rã một kịch bản thành yêu cầu: từ RCE đến lộ Secret

**Phạm vi ví dụ:** `catalog-api` chạy trong namespace `catalog-prod`, nhận HTTP từ ingress, truy cập database nghiệp vụ; ứng dụng **không cần gọi Kubernetes API**. Tác nhân ban đầu là HTTP client; **giả định có khả năng** giành thực thi mã từ một lỗ hổng ứng dụng, chưa khẳng định lỗi có thật.

```mermaid
flowchart LR
    A[HTTP client] -->|Input nguy hiểm| B[API process]
    B -. Nếu có RCE .-> C[Thực thi theo UID process]
    C -. Nếu có SA token .-> D[Kubernetes API]
    D -. Nếu RBAC rộng .-> E[Secret]
    E -. Nếu credential có quyền .-> F[Database / dữ liệu]
    C -. Nếu egress rộng .-> G[Dịch vụ nội bộ khác]
```

Không nhảy từ `RCE` trực tiếp tới `cluster-admin`; từng cạnh của chuỗi cần một điều kiện và một biện pháp kiểm soát.

| Bước của đường tấn công | Giả định cần kiểm tra | Yêu cầu phát sinh | Kiểm thử/chứng cứ |
| --- | --- | --- | --- |
| HTTP → API process | Endpoint public, authn/authz, dependency đang chạy | `SEC-APP-01`: các endpoint và dữ liệu nhạy cảm có xác thực/ủy quyền và kiểm thử input phù hợp | Endpoint inventory, kiểm thử quyền theo tài nguyên, scan và regression tests |
| Foothold → Linux privileges | UID process, capabilities, volume/mount, seccomp | `SEC-POD-01`: non-root, không privilege escalation, capabilities tối thiểu, seccomp và hạn quyền file | PodSpec, admission negative tests, runtime permission tests |
| Pod → Kubernetes API | Token có mount? Pod cần gọi API? | `SEC-RBAC-01`: không tự mount token khi không dùng; không bind quyền đọc Secret | SA/Pod config, RBAC permission check, audit deny |
| Pod → dịch vụ nội bộ | Có CNI enforcement và NetworkPolicy? | `SEC-NET-01`: egress chỉ tới database và DNS cần thiết | Allowed-flow pass, disallowed-flow fail, CNI flow records |
| Secret → dữ liệu | Database credential có scope nào? Có rotation không? | `SEC-DATA-01`: credential theo workload/schema, rotation và audit truy cập | Review DB grants, secret lifecycle, dữ kiện truy cập thử nghiệm |
| Bất thường → phát hiện và ứng phó | Runtime telemetry và audit có chuyển ra ngoài Pod? | `SEC-DET-01`, `SEC-IR-01`: giám sát, alert owner và playbook cô lập/revoke | Diễn tập sự kiện an toàn, log trail, biên bản IR |

Ví dụ từ tình huống này có thể chọn các yêu cầu **ưu tiên theo mối nguy trực tiếp và quyền hiện có**. Nếu workload không mount token và không có RBAC, đường “đọc Kubernetes Secret qua SA token” được giảm đáng kể; vẫn cần đánh giá credential của database/cloud mà ứng dụng thật sự sử dụng. Quyền tối thiểu làm giảm vùng ảnh hưởng, không loại bỏ nhu cầu vá ứng dụng.

## 7. Từ yêu cầu đến tiêu chí chấp nhận và test case

Để kiểm chứng một yêu cầu, không chỉ hỏi “có cấu hình này không?” mà còn hỏi **“trường hợp hợp lệ còn hoạt động không, trường hợp bị cấm có thực sự bị chặn không, và có bằng chứng đủ tin cậy không?”**. Hầu hết kiểm soát bảo mật cần cả **positive test** và **negative test**.

### 7.1. Mẫu tiêu chí theo Given / When / Then

**Yêu cầu `SEC-IMG-01` — admission từ chối image không đạt chính sách nguồn gốc**:

```gherkin
Feature: Kiểm soát image được triển khai lên production

Scenario: Chấp nhận image release hợp lệ
  Given namespace production áp dụng chính sách xác minh image
  And image được tham chiếu bằng digest và có nguồn gốc đáp ứng chính sách
  When hệ thống yêu cầu tạo Pod sử dụng image đó
  Then yêu cầu được admission cho phép
  And quyết định cùng digest và policy revision được lưu làm bằng chứng

Scenario: Từ chối image ngoài nguồn tin cậy
  Given cùng namespace và chính sách còn hiệu lực
  And image không đáp ứng điều kiện signer hoặc provenance trong policy
  When hệ thống yêu cầu tạo Pod sử dụng image đó
  Then admission từ chối yêu cầu
  And hệ thống ghi lý do và danh tính/policy đã đánh giá
```

Điểm cần chú ý: **Pod Security Admission mặc định không xác minh chữ ký image**. Muốn thực thi yêu cầu signer/provenance phải tích hợp một cơ chế xác minh thực tế, ví dụ policy engine/admission controller phù hợp, và thử chính cơ chế đó. Nếu tool xác minh tạm thời không hoạt động, phải có quy tắc fail-open/fail-closed đã được phê duyệt trước; không được tự mặc định rằng mọi lỗi kiểm tra đều tương đương “đã pass”.

**Yêu cầu `SEC-RBAC-01` — workload không cần Kubernetes API thì không nhận quyền đọc Secret**:

```gherkin
Feature: Danh tính Kubernetes của catalog-api

Scenario: Ứng dụng hoạt động với quyền tối thiểu
  Given Pod không automount service account token
  And ứng dụng chỉ dùng database theo quyền được cấp
  When ứng dụng khởi động và thực hiện chức năng nghiệp vụ
  Then các luồng nghiệp vụ được phép hoạt động bình thường

Scenario: Quyền đọc Secret bị từ chối
  Given danh tính service account catalog-api
  When yêu cầu get hoặc list Secret được kiểm tra theo RBAC
  Then yêu cầu bị từ chối trong namespace liên quan
  And không có RoleBinding/ClusterRoleBinding cấp đường đọc tương ứng
```

Một kết quả `kubectl auth can-i get secrets = no` chỉ nói về **hành động và phạm vi đã hỏi**. Nếu threat đòi hỏi bảo vệ tất cả namespace, phải kiểm tra từng phạm vi liên quan và các quyền gián tiếp (`create pods`, `patch deployments`, quyền tạo workload tham chiếu secret...). Cần xem thêm cloud IAM và secret được cấp qua cơ chế ngoài Kubernetes.

### 7.2. Thiết kế phép thử có tính phản chứng

Một yêu cầu thường cần ba loại bằng chứng bổ sung:

| Loại | Câu hỏi kiểm tra | Ví dụ và giới hạn |
| --- | --- | --- |
| **Static/configuration** | Chính sách đã được khai báo đúng chưa? | Manifest có `readOnlyRootFilesystem: true`; chưa chứng minh runtime tuân thủ |
| **Enforcement/integration** | Nền tảng có thật sự từ chối vi phạm? | Pod yêu cầu `privileged: true` bị Pod Security Admission chặn trên cluster test |
| **Runtime/operational** | Khi hệ thống hoạt động, quyền và giám sát có đúng không? | Pod không ghi được root FS, alert của hành vi test đến đúng người trực |

Nếu chỉ có kết quả static linter `PASS`, cần ghi đúng phạm vi là **manifest đạt quy tắc tĩnh**, không tự nâng thành kết luận “mọi Pod chạy trong cluster đều tuân thủ”. Một admission policy có thể không phủ tất cả namespace; một sensor có thể bị tắt ở một node; NetworkPolicy có thể không được CNI hỗ trợ. Các lỗ hổng bao phủ này cần test ở tầng vận hành.

### 7.3. Thêm test âm cho đường vòng (*bypass path*)

Các kiểm soát dễ bị kiểm thử hời hợt nếu chỉ thử một biểu hiện trực tiếp. Ví dụ:

- Kiểm soát image: ngoài image sai signer, thử image **được ký bởi signer không tin**, image thiếu attestation bắt buộc, và trường hợp image được tag lại nhưng trỏ đến digest khác.
- Kiểm soát RBAC: ngoài `get secrets`, xem xét `list`, `watch`, quyền sửa workload có khả năng tham chiếu danh tính/volume và các namespace ngoài dự kiến.
- Kiểm soát mạng: ngoài đích IP bị cấm, xem các luồng Pod → Pod, Pod → service, Pod → DNS, Pod → metadata/Internet theo năng lực CNI. Không suy rằng NetworkPolicy hỗ trợ mọi loại luồng.
- Kiểm soát secret: kiểm tra source, build context, image layers, log, artefact và quyền người xem log; xoá token khỏi layer cuối chưa chắc loại bỏ nó khỏi cache/layer cũ.
- Runtime monitoring: thử sensor khi workload bị restart/reschedule và xem còn gửi event về hệ thống hay không.

Việc thực hiện các phép thử có nguy cơ gây gián đoạn phải diễn ra trong **môi trường thử nghiệm được phép**, dùng dữ liệu và credential giả lập; không dùng credential thật hoặc cố tình tạo xâm nhập production để “chứng minh” kiểm soát.

## 8. Ví dụ triển khai: yêu cầu non-root và default-deny trên Kubernetes

**Bài toán:** `catalog-api` phục vụ HTTP 8080, không sử dụng Kubernetes API, chỉ cần ghi tệp tạm `/tmp`, cần egress đến database và DNS. Từ threat model, nhóm đặt các yêu cầu:

- `SEC-POD-01`: Pod phải chạy non-root, cấm privilege escalation, bỏ mọi Linux capabilities không cần và dùng seccomp baseline.
- `SEC-FS-01`: root filesystem chỉ đọc; chỉ `/tmp` có vùng ghi tạm và vùng đó không phải lưu trữ bền vững.
- `SEC-RBAC-01`: không tự mount Kubernetes token; không cấp quyền API khi ứng dụng không cần.
- `SEC-NET-01`: chặn mặc định ingress/egress, chỉ mở các luồng đã ghi trong ma trận kết nối.
- `SEC-IMG-01`: image được triển khai bằng digest thật; có chính sách xác minh nguồn gốc/attestation tại điểm phù hợp.

### 8.1. Manifest tham khảo cho namespace và workload

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: catalog-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_IMAGE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Chú thích để sử dụng:** `REPLACE_WITH_VALID_IMAGE_DIGEST` là placeholder; thay bằng digest hợp lệ của image đã được kiểm thử và xác minh trước khi triển khai. Bản minh họa chưa bao gồm Service, liveness/readiness probe, image pull identity, database credential hoặc policy admission cho chữ ký; cần bổ sung theo kiến trúc. Đảm bảo binary/image và file ownership tương thích UID/GID 10001. `fsGroup` hỗ trợ quyền nhóm trên volume được hỗ trợ nhưng vẫn cần kiểm thử quyền ghi `/tmp` thực tế. `readOnlyRootFilesystem` không làm các volume gắn vào cũng tự động read-only.

PSA `restricted` kiểm soát các yêu cầu Pod Security Standards khi tạo Pod, không tự kiểm tra image signer hoặc RBAC. Trước khi bật `enforce` trên namespace hiện hữu, phải rà soát workload đang chạy và xử lý workload không tương thích. Kiểm chứng admission ở **thao tác tạo Pod thực tế trên cluster thử nghiệm**; không chỉ dựa vào việc tạo/sửa đối tượng Deployment thành công.

### 8.2. Chính sách mạng và điều kiện kiểm chứng

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-default-deny
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-allow-database
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: catalog-db
      ports:
        - protocol: TCP
          port: 5432
```

Policy này minh họa **default-deny cho chính các Pod có nhãn `app: catalog-api`**, đồng thời cho phép egress đến Pod `app: catalog-db` **trong cùng namespace** trên TCP 5432. Nó **không tự mở DNS** và **không mở ingress từ ingress controller**; hai luồng đó phải được mô hình hóa và thêm allow policy theo label/namespace/IP thực tế của cluster. Nếu database ở namespace khác, dùng `namespaceSelector`/`podSelector` thích hợp và kiểm tra nhãn có đúng không.

Kubernetes NetworkPolicy là tập hợp các quyền **cộng gộp (union)** của những policy cùng chọn Pod; một default-deny không phủ định một allow khác. Chính sách chỉ có tác dụng nếu CNI thực thi NetworkPolicy; hành vi host, node, DNS và một số luồng đặc thù có thể cần biện pháp bổ sung. Vì vậy `SEC-NET-01` chỉ được đóng khi có **test kết nối được phép thành công** và **test kết nối trái allowlist thất bại** trong môi trường tương ứng.

### 8.3. Các phép kiểm chứng có thể ghi vào runbook

Ví dụ dùng namespace và danh tính được cấp quyền để đọc thông tin cấu hình hoặc kiểm thử ở cluster thử nghiệm:

```bash
# Xác minh policy labels của namespace và cấu hình workload
kubectl get namespace catalog-prod --show-labels
kubectl -n catalog-prod get deployment catalog-api -o yaml
kubectl -n catalog-prod get serviceaccount catalog-api -o yaml

# Tìm các Role/Binding đang áp dụng trong namespace
kubectl -n catalog-prod get roles,rolebindings

# Kiểm tra một quyền cụ thể của service account nếu được phép impersonate
kubectl auth can-i get secrets \
  --as=system:serviceaccount:catalog-prod:catalog-api \
  -n catalog-prod
kubectl auth can-i list secrets \
  --as=system:serviceaccount:catalog-prod:catalog-api \
  -n catalog-prod

# Quan sát cấu hình network policy và sự kiện Kubernetes
kubectl -n catalog-prod get networkpolicy -o yaml
kubectl -n catalog-prod get events --sort-by=.lastTimestamp
```

Các lệnh `--as` cần quyền **impersonate** phù hợp; nếu không có, dùng tài khoản thử nghiệm và quy trình xác minh do platform team cung cấp. Kết quả `no` chỉ phản ánh action/namespace đã hỏi, cần mở rộng ma trận kiểm tra nếu mô hình đe dọa đề cập khả năng tạo Pod, sửa Deployment hoặc đọc Secret ở nơi khác.

Để kiểm tra `SEC-POD-01`, trong namespace thử nghiệm đã bật PSA `restricted`, tạo lần lượt (a) Pod compliant với cấu hình bảo mật đúng và (b) Pod cố ý yêu cầu `privileged: true` hoặc thiếu điều kiện bắt buộc; xác nhận Pod (a) được nhận và Pod (b) bị từ chối, lưu event/admission response. **Đừng coi `kubectl apply --dry-run=client` là bằng chứng admission**: client dry-run không thực thi chính sách trên API server. Server dry-run có thể hỗ trợ kiểm tra một phần, nhưng vẫn phải có kiểm thử admission/runtime thực tế và lưu ngữ cảnh policy/Webhook trong môi trường đã cho phép.

Để kiểm tra `SEC-FS-01`, chạy phép thử vô hại tại runtime theo quyền non-root: đọc tài nguyên cần thiết, ghi tệp trong `/tmp`, và xác nhận việc ghi vào một đường trên root filesystem không được mount writable bị chặn. Đừng giả định container có shell hoặc công cụ `touch`; với distroless image hãy dùng test harness hoặc ứng dụng thử được cấp quyền trong cluster test.

Để kiểm tra `SEC-NET-01`, dùng test client cùng namespace và cùng nhãn/workload identity như Pod thật, thử đúng các đích/port đã phê duyệt và một đích ngoài allowlist. Thu network flow logs từ dataplane nếu có. Việc kết nối thất bại chỉ là bằng chứng policy chặn khi đã loại trừ các nguyên nhân khác như DNS hỏng, service không lắng nghe hoặc firewall khác chặn; cần đối chiếu rule/CNI log và phép thử đối chứng.

## 9. Tổ chức verification pipeline theo vòng đời image và workload

Một pipeline đủ kiểm soát thường chia công việc theo **khi nào có thông tin mới và quyền nào được trao ở thời điểm đó**. Kiểm thử sớm để giảm chi phí sửa lỗi, sau đó kiểm thử điểm thực thi để tránh nhầm đánh giá cấu hình với đánh giá hành vi.

### 9.1. Một luồng minh họa

```mermaid
flowchart TD
    A[Pull request] --> B[Review + unit/security tests]
    B --> C{PR gate đạt?}
    C -->|Không| F[Chặn merge, tạo issue]
    C -->|Có| D[Build cô lập bằng quyền tối thiểu]
    D --> E[Image digest + SBOM + scan]
    E --> G{Risk policy đạt?}
    G -->|Không| H[Sửa/vá hoặc ngoại lệ được duyệt]
    G -->|Có| I[Release signing / provenance]
    I --> J[Registry restricted push]
    J --> K[Deploy staging + admission tests]
    K --> L{Policy + regression đạt?}
    L -->|Không| F
    L -->|Có| M[Triển khai có phê duyệt]
    M --> N[Runtime monitoring / access audit]
    N --> O[Continuous verification]
    O --> A
```

Phần sơ đồ là ý tưởng thiết kế, **không phải lệnh CI chạy được nguyên xi**. Tên job, công cụ và ngưỡng phải phù hợp công nghệ thực tế. Các bước ký/attestation nên thực hiện bởi danh tính release tin cậy sau khi hoàn thành policy gate; khóa ký và credential production không được phát cho job xử lý nội dung PR không tin cậy.

### 9.2. Một gate phải trả lời rõ năm câu hỏi

1. **Phạm vi:** kiểm tra commit, image digest, namespace, policy revision hoặc cluster nào?
2. **Nguồn quyết định:** dùng luật nào, phiên bản nào, danh tính ký nào, nguồn dữ liệu lỗ hổng nào?
3. **Pass/fail:** thế nào là thành công, sai cấu hình, kết quả thiếu, tool hỏng, timeout, false positive?
4. **Hậu quả:** block merge/release/deploy, chỉ cảnh báo hay yêu cầu approval và exception?
5. **Bằng chứng:** ai lưu, lưu ở đâu, bao lâu, liên kết về threat ID/requirement ID ra sao?

Đối với các kiểm soát bắt buộc như xác minh image từ nguồn tin cậy hoặc cấm privileged Pod, quy tắc an toàn thường là **không cho triển khai khi không xác minh được**. Mức độ fail-closed phải được tổ chức phê duyệt với quy trình khôi phục khi controller hoặc kho chứng thực gặp sự cố; không tự động bỏ gate vô thời hạn vì áp lực phát hành.

### 9.3. Phân biệt gate kỹ thuật với quyết định chấp nhận rủi ro

Giả sử scan image phát hiện một CVE mức cao. Một quy tắc chỉ theo severity có thể chặn nhầm trong trường hợp thư viện không được dùng, hoặc bỏ sót một vấn đề ít điểm hơn nhưng đã bị khai thác trên môi trường cụ thể. Luồng thực dụng là:

1. Xác định **image digest, package, version, CVE, bề mặt tiếp xúc và đường thực thi** liên quan.
2. Kiểm tra bản vá/sửa đổi khả thi, mức ảnh hưởng và tính cấp bách theo chính sách tổ chức.
3. Nếu không thể xử lý ngay, lập exception gồm người chịu trách nhiệm, lý do, các rào chắn bù và thời hạn.
4. Gate chỉ cho qua theo đúng phạm vi exception đã được duyệt; mọi kết quả và quyết định được lưu để audit.
5. Khi có CVE mới, advisory thay đổi hoặc image/ứng dụng đổi, đánh giá lại; exception cũ không tự áp dụng sang image digest khác.

`SBOM` giúp truy ra thành phần và phiên bản, `image scan` giúp tìm rủi ro đã biết, `provenance` giúp mô tả nguồn/quá trình tạo artefact, `signature` gắn artefact với danh tính ký theo trust policy. Chúng giải quyết **các câu hỏi khác nhau** và phải được liên kết bằng một **digest cụ thể** để bằng chứng không bị nhầm sang image khác.

## 10. Thiết kế bằng chứng kiểm chứng và quản lý kết quả

Yêu cầu “đã chạy test” chưa đủ cho review hoặc ứng phó sự cố. Một kết quả hữu ích phải có **ngữ cảnh, phiên bản, trạng thái mong đợi, trạng thái quan sát và khả năng tái kiểm tra**.

### 10.1. Bộ trường evidence tối thiểu

| Trường | Ý nghĩa | Ví dụ (minh họa) |
| --- | --- | --- |
| `evidence_id` | Định danh duy nhất | `EV-IMG-2026-01` |
| `threat_ids` / `requirement_ids` | Dấu vết ngược về threat và control | `T-IMG-01`, `SEC-IMG-01` |
| `verification_id` | Phép thử đã thực hiện | `VER-IMG-NEG-01` |
| `environment` | Cluster/namespace/runner/repository áp dụng | `staging`, `catalog-test` |
| `subject` | Artifact/workload/danh tính được thử | Image digest, service account, Pod UID |
| `policy_version` | Phiên bản kiểm soát đang đánh giá | Git revision của admission policy |
| `expected` / `observed` | Kết quả mong đợi và quan sát | `deny` / `deny` |
| `result` | `PASS`, `FAIL`, `INCONCLUSIVE` | `PASS` chỉ khi đủ điều kiện |
| `timestamp` / `owner` | Khi nào, ai chịu trách nhiệm | UTC timestamp, nhóm Platform |
| `evidence_reference` | Nơi lưu log/report đã bảo vệ | URI đến báo cáo CI và audit event |
| `limitations` | Giới hạn đáng kể | CNI test mới chạy trên staging, chưa có production flow evidence |

### 10.2. Ví dụ một bản ghi kiểm chứng (dữ liệu mẫu, chưa thực thi)

```yaml
evidence_id: EV-IMG-EXAMPLE-001
threat_ids:
  - T-IMG-01
requirement_ids:
  - SEC-IMG-01
verification_id: VER-IMG-NEG-01
environment: staging-security-test
subject:
  workload: catalog-api
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
policy_version: git-revision-of-admission-policy
test:
  condition: reject_image_without_required_provenance
  expected: DENY
  observed: DENY
  result: PASS
timestamp_utc: REPLACE_WITH_TEST_TIMESTAMP
owner: platform-security
evidence_reference: REPLACE_WITH_INTERNAL_CI_RESULT_LINK
limitations:
  - This is illustrative data; no test has been run here.
```

**Đây là mẫu hồ sơ, không phải chứng cứ đã chạy test.** Khi triển khai, kết quả cần do công cụ/thao tác kiểm thử thật ghi nhận. Không lưu token, giá trị Secret, private key hoặc dữ liệu nhạy cảm chưa được che vào report. Với bằng chứng dùng cho kiểm toán hoặc điều tra, cân nhắc phân quyền, retention, timestamp đồng bộ, tính toàn vẹn và khả năng tái hiện tương xứng mức quan trọng.

### 10.3. Phân loại kết quả để tránh báo “PASS” sai

| Trạng thái | Điều kiện | Hành động tiếp theo |
| --- | --- | --- |
| `PASS` | Có bằng chứng test đúng phạm vi, expected và observed khớp | Gắn evidence, theo dõi drift/tái kiểm tra |
| `FAIL` | Yêu cầu bị vi phạm hoặc hành vi ngoài quyền được cho phép | Chặn gate theo policy, mở issue, xử lý nguyên nhân |
| `INCONCLUSIVE` | Không đủ bằng chứng, môi trường lỗi hoặc không đo được enforcement | Điều tra và chạy lại; không tự tính là PASS |
| `NOT_APPLICABLE` | Kịch bản được chứng minh ngoài phạm vi workload | Ghi lý do và bằng chứng phạm vi, xem xét lại khi thay đổi |
| `EXCEPTION_APPROVED` | Rủi ro được owner có thẩm quyền chấp nhận có hạn | Theo dõi hạn, compensating controls và review định kỳ |

Một phép thử “kết nối tới database bị thất bại” có thể là `INCONCLUSIVE` nếu database thực tế đang tắt, vì không phân biệt được lỗi ứng dụng với NetworkPolicy chặn. Test cần có đối chứng, môi trường ổn định và ghi nhận đúng nơi kiểm soát được thực thi.

### 10.4. Lưu traceability như một dữ liệu có thể cập nhật

Có thể dùng ma trận sau làm trung tâm quản lý việc chuyển threat model thành hành động:

| Threat | Requirement | Implementation owner | Verification | Evidence | Trạng thái / việc kế tiếp |
| --- | --- | --- | --- | --- | --- |
| `T-IMG-01` | `SEC-IMG-01` | Platform | `VER-IMG-POS`, `VER-IMG-NEG` | Chưa có | Thiết lập admission engine và test |
| `T-POD-02` | `SEC-POD-01`, `SEC-RBAC-01` | Platform + App | `VER-POD-NEG`, `VER-RBAC` | Chưa có | Soát PodSpec, SA/RBAC trên staging |
| `T-NET-03` | `SEC-NET-01` | Network/Platform | `VER-NET-ALLOW`, `VER-NET-DENY` | Chưa có | Xác minh CNI + ma trận luồng |
| `T-IR-01` | `SEC-DET-01`, `SEC-IR-01` | SecOps/SRE | `VER-ALERT`, `VER-REVOKE` | Chưa có | Chạy diễn tập an toàn có biên bản |

Các dòng trên đều ở trạng thái **chưa có bằng chứng**. Bài học không có quyền tự suy ra dự án đạt bảo mật. Trong vận hành thực tế, nên liên kết requirement với issue/PR, policy, CI job, release digest và audit artifact. Khi một policy hoặc ứng dụng đổi, có thể xác định ngay các test và kịch bản cần đánh giá lại.

## 11. Vận hành vòng lặp: từ phát hiện lỗi đến kiểm chứng lại

### 11.1. Khi kiểm thử không đạt

Ví dụ negative test của `SEC-POD-01` cho thấy một Pod `privileged: true` vẫn tạo được trong namespace nhắm tới. Chuỗi xử lý:

1. **Ghi nhận bằng chứng và phạm vi:** policy namespace, Pod YAML, phiên bản Kubernetes/admission controller, event và thời gian. Không kết luận “cluster không an toàn” khi chưa biết policy nào được bật.
2. **Tách loại lỗi:** requirement sai, manifest thiếu, admission không bật, namespace được miễn trừ, cấu hình webhook lỗi, hay test vào nhầm cluster?
3. **Tạm giảm rủi ro:** ngăn đường tạo workload nguy hiểm bằng hạn RBAC hoặc quy trình triển khai được kiểm soát, theo thẩm quyền hiện có.
4. **Sửa nguyên nhân:** điều chỉnh policy/enforcement/coverage và ngăn ngoại lệ ngoài ý muốn; giữ các workload hợp lệ hoạt động.
5. **Chạy lại positive + negative tests:** xác nhận Pod compliant vẫn tạo được và Pod vi phạm bị từ chối; lưu bản ghi mới có policy revision.
6. **Cập nhật ma trận:** threat, requirement, kết quả, residual risk, ngày review. Nếu phát hiện lỗ hổng mới của thiết kế, cập nhật threat model.

Chỉ “fix để test xanh” mà không kiểm tra khả năng chạy của workload hợp lệ có thể làm mất dịch vụ và dẫn tới việc tắt policy khẩn cấp. Positive test bảo đảm nhóm không vô tình biến biện pháp bảo vệ thành lỗi vận hành.

### 11.2. Khi phải cấp ngoại lệ

Giả sử một container cũ chưa thể bật `readOnlyRootFilesystem` ngay vì ghi cache vào root filesystem. Ngoại lệ có kiểm soát nên ghi:

```yaml
exception_id: EX-POD-EXAMPLE-01
related_threats:
  - T-POD-01
related_requirements:
  - SEC-FS-01
scope:
  environment: staging
  namespace: catalog-test
  workload: legacy-api
reason: application_writes_to_root_filesystem
owner: application-owner
approver: designated-risk-owner
expiry: REPLACE_WITH_APPROVED_EXPIRY
compensating_controls:
  - restrict_filesystem_permissions_and_mounts
  - keep_process_non_root
  - strengthen_runtime_file_change_alerting
remediation: move_writable_cache_to_dedicated_volume
recheck: repeat_positive_and_negative_runtime_filesystem_tests
```

Đây là **mẫu ngoại lệ**, không phải một ngoại lệ đã được phê duyệt hoặc policy engine có thể sử dụng trực tiếp. Các cơ chế bù phải có bằng chứng vận hành. Phạm vi và thời hạn phải đủ hẹp; khi thời hạn hết, hệ thống cần tái đánh giá và quy trình release phải xử lý đúng theo policy, thay vì tiếp tục bỏ qua mặc định.

### 11.3. Cập nhật threat model khi có sự kiện kích hoạt

Nên đánh giá lại yêu cầu và test khi có một trong các thay đổi:

- Bổ sung API public, webhook, đường nhận file, tích hợp đối tác hoặc dữ liệu nhạy cảm mới.
- Đổi Dockerfile/base image, gói phụ thuộc quan trọng, công cụ build, CI runner, quyền token hoặc kho chứa artefact.
- Đổi registry ACL, image signing mechanism, admission policy, release process hay GitOps controller.
- Thay service account, RoleBinding/ClusterRoleBinding, cloud IAM role, secret manager hoặc vòng đời credential.
- Thêm namespace/node pool, đổi CNI, NetworkPolicy, service mesh hoặc đường egress/ingress.
- Xuất hiện CVE/advisory liên quan, phát hiện drift, runtime alert đáng tin hoặc kết quả diễn tập ứng phó không đạt.

Với mỗi thay đổi, tìm ngược **tài sản và trust boundaries bị ảnh hưởng → threat IDs → requirement IDs → test IDs**. Nếu không có thay đổi liên quan thì không cần chạy lại mọi test một cách máy móc; nhưng yêu cầu có nguy cơ drift hoặc phụ thuộc nguồn dữ liệu thời gian thực cần được xác minh theo chu kỳ đã được chốt.

## 12. Chỉ số hiệu quả: đo khả năng bảo vệ thay vì đếm công cụ

Một dashboard hữu ích tập trung vào **mức bao phủ, độ tin cậy và thời gian phản ứng**. Các chỉ số dưới đây là gợi ý; phải xác định mẫu số, nguồn dữ liệu và cadence trước khi áp dụng.

| Chỉ số | Cách tính/định nghĩa | Quyết định hỗ trợ | Điều dễ hiểu sai |
| --- | --- | --- | --- |
| **Traceability coverage** | Số threat ưu tiên có requirement + owner + test / tổng threat ưu tiên | Threat nào chưa được chuyển thành hành động | Có link test không đồng nghĩa test đã pass |
| **Enforcement coverage** | Workload cần kiểm soát được thực thi policy trên đúng môi trường / tổng workload cần kiểm soát | Tìm namespace/cluster thiếu policy | Chỉ nhìn manifest mà không kiểm thử runtime sẽ đánh giá sai |
| **Negative-test pass rate** | Negative test hợp lệ cho thấy hành vi ngoài quyền bị chặn / tổng negative test đã chạy đúng điều kiện | Có lỗ hổng enforcement hoặc bypass mới không | Mẫu thử phải bao phủ đường vòng, tránh chọn test quá dễ |
| **Evidence freshness** | Tỷ lệ bằng chứng còn trong kỳ hạn kiểm chứng chính sách | Kiểm soát nào đã đổi hoặc chưa được đánh giá lại | Chứng cứ cũ có thể không áp dụng cho image/policy revision mới |
| **Exception exposure** | Số và độ nghiêm trọng exception đang hiệu lực/quá hạn | Rủi ro còn treo và nơi cần đầu tư sửa lỗi | Đếm exception không đánh giá được mức ảnh hưởng nếu thiếu scope |
| **Time to contain** | Thời gian từ phát hiện được xác nhận đến khi cô lập hiệu quả trong diễn tập/sự cố | Cần cải thiện playbook, quyền/automation nào | Phải xác định mốc bắt đầu/kết thúc và chất lượng dữ liệu |
| **Credential scope review** | Tỷ lệ danh tính quan trọng có review quyền trong kỳ | Nơi tồn tại quyền CI/registry/SA/IAM quá rộng | Review hình thức không chứng minh quyền thật đã giảm |

Một hệ thống có 100% image được scan vẫn có thể thiếu kiểm tra admission, quyền Pod quá rộng hoặc không phát hiện runtime compromise. Vì vậy nên nối chỉ số về **kịch bản đe dọa và mục tiêu kiểm soát**, thay vì chỉ báo số lượng lần chạy scanner.

## 13. Bài thực hành tích hợp: từ threat model đến bằng chứng

### 13.1. Bối cảnh

Đội phát triển có dịch vụ `orders-api` chạy trên Kubernetes namespace `orders-prod`. Dịch vụ nhận HTTPS qua ingress, dùng PostgreSQL và một secret để gọi API đối tác. Code được build trên CI, push private registry và triển khai bằng GitOps. Threat model đã ghi bốn tình huống *giả định*:

| ID | Kịch bản đe dọa | Trạng thái thông tin |
| --- | --- | --- |
| `T1` | CI job chạy input từ PR không tin cậy có thể tiếp cận credential push production | Chưa xác minh secret scope và runner isolation |
| `T2` | Registry tag mutable có thể bị thay trước khi production pull image | Đã thấy Deployment đang tham chiếu tag; chưa kiểm tra signing/admission |
| `T3` | API bị RCE có thể dùng quyền Pod để đọc Kubernetes Secret hoặc kết nối sang dịch vụ không cần thiết | Chưa kiểm tra SA token, RBAC, CNI và policy mạng |
| `T4` | Khi có process bất thường trong Pod, không có alert hoặc không ai nhận alert | Chưa có kết quả diễn tập runtime detection |

Mục tiêu là tạo tài liệu **có thể giao cho nhóm triển khai và kiểm thử**. Không giả định những rủi ro chưa kiểm chứng là lỗi đã tồn tại.

### 13.2. Nhiệm vụ cho người học

1. Xác định tài sản bị ảnh hưởng và actor/quyền T0 của từng kịch bản; ghi rõ **điều kiện cần** để đường tấn công có thể đi tiếp.
2. Viết tối thiểu **sáu security requirements** có ID, động từ bắt buộc, phạm vi, owner và trường hợp thất bại.
3. Mỗi yêu cầu phải có ít nhất một **positive test** và một **negative test hoặc phép xác minh từ chối tương ứng**; phân biệt kiểm tra khai báo với thử enforcement.
4. Lập ma trận truy vết `Threat → Requirement → Verification → Evidence` và đánh dấu `Unknown` khi thiếu thông tin.
5. Đặt gate vào giai đoạn phù hợp của CI/CD; đề xuất cách xử lý scanner lỗi, admission unavailable hoặc exception có thời hạn.
6. Chọn một kịch bản và viết kế hoạch kiểm chứng ở môi trường thử nghiệm, gồm dữ liệu test, điều kiện pass/fail, nguồn log, owner và cách tránh gián đoạn.
7. Nêu rủi ro còn lại sau khi các control hoạt động và một sự kiện sẽ kích hoạt việc cập nhật threat model.

### 13.3. Gợi ý đáp án tối thiểu để đối chiếu

| Threat | Requirement mẫu | Acceptance/test mẫu | Phụ thuộc cần xác nhận |
| --- | --- | --- | --- |
| `T1` | `SEC-CI-01`: PR workflow không nhận token release/push production | PR check hợp lệ chạy; job không có quyền đọc secret release hoặc push production | Token scope, secret injection policy, runner isolation |
| `T2` | `SEC-IMG-01`: production chỉ deploy image theo digest và trust policy | Image tin cậy pass; image giả lập sai signer/provenance fail trên admission test cluster | Cơ chế signature verification, policy và registry ACL |
| `T3` | `SEC-POD-01`: non-root, cap drop, seccomp, no escalation | Workload hợp lệ chạy; Pod privileged bị chặn | PSA/admission coverage và node runtime |
| `T3` | `SEC-RBAC-01`: `orders-api` không có quyền K8s API không cần thiết | API chạy không cần SA token; quyền đọc Secret bị từ chối | SA, Role/ClusterRoleBinding và cloud identity |
| `T3` | `SEC-NET-01`: egress đến DB/DNS theo allowlist, từ chối đích khác | Luồng DB/DNS pass; egress trái allowlist fail | NetworkPolicy, CNI enforcement, labels, metadata/network exceptions |
| `T4` | `SEC-DET-01`: event runtime test phải đến alert queue với owner | Event test vô hại tạo alert đúng; nếu pipeline quan sát tắt test không được báo PASS | Sensor coverage, alert routing, retention, on-call ownership |

Đáp án mẫu không có nghĩa các kịch bản đã được kiểm chứng. Trước khi đánh dấu `CLOSED`, người học phải chỉ ra bằng chứng thực tế trên môi trường có chính sách tương ứng và chứng minh workload **vẫn hoạt động đúng**. Nếu một test không thể tiến hành vì thiếu quyền, ghi `INCONCLUSIVE` và giao bước xác minh cho owner, không tự ghi `PASS`.

### 13.4. Mẫu hoàn chỉnh của một ticket kỹ thuật

```text
ID: SEC-IMG-01
Title: Enforce trusted image admission for orders-api production
Linked threats: T2; T1 (related)
Asset: Integrity of production workload
Scope: orders-prod namespace, production release deployment
Owner: Platform Engineering
Reviewer: Application Security / Release Owner

Requirement:
  Production Pods MUST use an approved image digest and satisfy the
  image provenance/signature policy at admission time.

Acceptance criteria:
  A. Approved release digest is admitted and workload passes smoke test.
  B. Image outside approved signer/provenance rules is rejected.
  C. Admission controller failure follows documented fail-closed policy.
  D. Evidence records release digest, policy revision, decision and time.

Verification IDs: VER-IMG-01, VER-IMG-NEG-01, VER-APP-SMOKE-01
Evidence: Pending test in approved staging cluster
Dependencies: Admission verifier, registry IAM, trusted build identity
Residual risk: Signing identity / build compromise requires separate controls
Status: OPEN - evidence pending
```

Khi đội đang dùng hệ thống issue khác, chỉ cần giữ **ý nghĩa các trường**; không bắt buộc đúng cú pháp trên. Điều quan trọng là người triển khai hiểu việc cần làm, người test biết kết quả phải quan sát và người review có đường truy vết về threat model.

### 13.5. Tiêu chí đánh giá kết quả bài tập

| Tiêu chí | Đạt khi |
| --- | --- |
| **Truy vết** | Mỗi threat ưu tiên có ít nhất một requirement liên quan và owner rõ |
| **Chính xác phạm vi** | Các giả định chưa xác nhận được đánh dấu; không suy từ RCE sang cluster-admin |
| **Đo được** | Requirement có điều kiện pass/fail và ngữ cảnh môi trường/tài nguyên |
| **Hai chiều kiểm thử** | Có phép chứng minh hành vi hợp lệ hoạt động và vi phạm bị chặn/phát hiện |
| **Enforcement thật** | Không đánh đồng YAML/static scan với admission, RBAC, CNI hoặc runtime test |
| **Bằng chứng đáng tin** | Có ID, thời gian, artefact/policy revision, kết quả, owner, hạn chế |
| **Xử lý thất bại** | Có owner, cách sửa/exception, rủi ro còn lại và phép chạy lại |

## 14. Sai lầm thường gặp khi chuyển threat model thành công việc

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Ghi “cài scanner” và coi threat đã xử lý | Tool chạy không chứng minh gate, scope, triage hoặc quyền runtime | Viết yêu cầu có phạm vi, quyết định phát hành, negative test và bằng chứng |
| Chỉ yêu cầu “không có CVE” | Thiếu tiêu chí thực tế, khả năng khai thác và cách xử lý bản vá chưa có | Đánh giá theo chính sách rủi ro, ngữ cảnh workload và exception có hạn |
| Đánh dấu `PASS` khi đã `kubectl apply` manifest | API chấp nhận cấu hình không bảo đảm dataplane/runtime enforce | Test hành vi thật, đọc audit/admission/CNI evidence |
| Chỉ viết positive test | Không biết liệu hành vi bị cấm có vẫn thực hiện được | Thêm negative test và đường vòng quan trọng |
| Viết yêu cầu “chỉ chạy image ký” nhưng không xác minh ở deploy | Artefact không tin cậy vẫn có thể được sử dụng | Thiết lập trust policy và admission verification tại đúng điểm |
| Dùng `kubectl auth can-i no` để tuyên bố toàn cluster an toàn | Phép thử chỉ xét action/resource/namespace nhất định | Kiểm tra quyền hiệu dụng và đường gián tiếp theo threat |
| Dùng NetworkPolicy để thay cho authorization ứng dụng | Hạn chế mạng không xác minh user và quyền trên dữ liệu | Kết hợp kiểm tra authn/authz với policy mạng |
| Quản lý ngoại lệ bằng comment trong YAML | Dễ bị quên, không có owner/hạn hoặc bằng chứng | Dùng exception record có approval, expiry và kiểm soát bù |
| Chạy sensor nhưng không có owner nhận alert | Có dữ liệu nhưng không có khả năng phản ứng | Kiểm thử end-to-end từ sensor đến on-call và playbook |
| Không cập nhật mô hình sau thay đổi kiến trúc | Requirement/test cũ không còn đúng với quyền hoặc network mới | Liên kết change review với threat ID và lịch tái kiểm chứng |

## 15. Checklist dùng trong review thiết kế và release

- [ ] Threat model ghi rõ tài sản, actor, quyền T0, entry point, trust boundary, tác động và độ chắc chắn của giả định.
- [ ] Mỗi kịch bản ưu tiên có quyết định xử lý và ID yêu cầu; không còn threat quan trọng “không owner”.
- [ ] Yêu cầu có phạm vi, hành vi bắt buộc, điều kiện thất bại, owner và deadline rõ ràng.
- [ ] Quyền CI/registry được phân tách; secret release không cấp cho job PR không tin cậy.
- [ ] Image release có nguồn gốc nhận diện được, SBOM/scan gắn với digest và quy trình xử lý phát hiện được chốt.
- [ ] Quy tắc pull/push, signer/provenance và admission được mô tả; có phép thử chấp nhận/từ chối tương ứng.
- [ ] Pod securityContext, quyền Linux, filesystem, SA/RBAC và cloud identity đáp ứng nhu cầu ứng dụng thực tế.
- [ ] NetworkPolicy gắn với ma trận luồng cần thiết và đã kiểm chứng CNI thực thi, gồm cả allowed/denied flows.
- [ ] Secret không nằm trong image/build logs; quyền cấp phát, rotation và phạm vi sử dụng được kiểm tra.
- [ ] Runtime telemetry, audit và playbook incident response có owner; đã có phép thử phát hiện và thu hồi an toàn.
- [ ] Kết quả test có môi trường, digest/config/policy version, expected/observed, timestamp, owner, trạng thái và giới hạn.
- [ ] `FAIL`/`INCONCLUSIVE` được xử lý theo policy; mọi exception có approver, phạm vi, thời hạn và lịch review.
- [ ] Sau khi triển khai hoặc thay đổi kiến trúc, liên kết threat → requirement → verification → evidence được cập nhật.

## Kết luận

Một threat model hữu ích phải dẫn đến **hành động bảo mật có thể kiểm tra được**. Với container security, đường đi đầy đủ là **kịch bản và rủi ro → yêu cầu đo được → kiểm soát ở build/registry/deploy/runtime → phép thử tích cực và tiêu cực → bằng chứng có ngữ cảnh → sửa lỗi hoặc quản lý rủi ro còn lại**. Khả năng truy vết giúp đội ngũ biết vì sao một policy tồn tại, test nào chứng minh nó đang hoạt động, ai chịu trách nhiệm khi test thất bại và khi nào cần đánh giá lại. Khi quy trình này được tích hợp vào SDLC và vận hành, bảo mật container trở thành một thuộc tính được chứng minh liên tục thay vì chỉ là danh sách cấu hình hoặc công cụ đã cài.
