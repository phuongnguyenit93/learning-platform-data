# Tiêu chí chấp nhận và phân loại mức rủi ro thay đổi

## 1. Vì sao cần tiêu chí chấp nhận và phân loại rủi ro?

Một thay đổi có thể vượt qua kiểm thử kỹ thuật nhưng vẫn chưa đủ điều kiện đưa vào production. Artifact có thể build thành công, unit test đạt và deployment manifest hợp lệ, nhưng thay đổi vẫn có thể ảnh hưởng đến dữ liệu, quyền truy cập, khả năng rollback, dependency hoặc quy trình vận hành. Nếu quyết định phát hành chỉ dựa trên trạng thái pipeline màu xanh, nhóm có thể bỏ sót những rủi ro chưa được kiểm tra.

Tiêu chí chấp nhận (acceptance criteria) xác định bằng chứng và điều kiện cần đạt để một thay đổi được xem là hoàn tất ở từng giai đoạn. Phân loại rủi ro thay đổi (change risk classification) đánh giá mức độ tác động có thể xảy ra, phạm vi ảnh hưởng và khả năng kiểm soát khi thay đổi gặp lỗi. Hai hoạt động bổ sung cho nhau: tiêu chí chấp nhận trả lời “cần chứng minh điều gì?”, còn phân loại rủi ro trả lời “cần mức kiểm soát nào trước khi cho phép thay đổi?”.

Ví dụ, nâng phiên bản thư viện logging trong một service nội bộ có thể có phạm vi ảnh hưởng nhỏ và dễ rollback. Thay đổi cơ chế xác thực dùng chung cho tất cả API có thể ảnh hưởng nhiều service, client và tenant; nó cần kiểm thử contract, kế hoạch tương thích, rollout theo giai đoạn, owner rõ ràng và giám sát sau phát hành chặt chẽ hơn.

Một quy trình quản trị thay đổi tốt cần xác định:

- Thay đổi giải quyết vấn đề gì và kết quả mong đợi là gì?
- Thành phần, môi trường, người dùng và dependency nào bị ảnh hưởng?
- Tiêu chí kỹ thuật, nghiệp vụ, bảo mật và vận hành nào phải đạt?
- Rủi ro trước và sau biện pháp giảm thiểu ở mức nào?
- Bằng chứng nào chứng minh các điều kiện đã được đáp ứng?
- Ai chịu trách nhiệm thực hiện, review, chấp nhận rủi ro và quyết định go/no-go?
- Khi điều kiện không đạt, thay đổi sẽ được giữ lại, sửa tiếp, rollback hay chuyển sang phương án khác?
- Sau phát hành, điều kiện nào xác nhận release đã được chấp nhận và bàn giao?

Tiêu chí chấp nhận phải đủ cụ thể để kiểm tra, có owner và gắn với đúng release. Phân loại rủi ro phải dựa trên bối cảnh và bằng chứng; một điểm số tổng hợp không thể thay thế việc xem xét các rủi ro nghiêm trọng riêng lẻ.

## 2. Phân biệt change request, acceptance criteria và release decision

Các khái niệm này thường xuất hiện cùng nhau nhưng có vai trò khác nhau.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Change request | Mô tả thay đổi được đề xuất, lý do và phạm vi | Nâng orders-api lên 4.8 để hỗ trợ delivery window |
| Change impact assessment | Xác định thành phần, người dùng, dữ liệu và dependency bị ảnh hưởng | API, database schema, worker và mobile client |
| Risk classification | Xác định mức rủi ro và mức kiểm soát cần áp dụng | High risk do schema và consumer compatibility |
| Acceptance criteria | Điều kiện đo được để chấp nhận thay đổi | p95 dưới ngưỡng, migration tương thích, test nghiệp vụ đạt |
| Evidence | Kết quả chứng minh tiêu chí đã đạt | Test report, scan report, metric snapshot, approval |
| Go/no-go decision | Quyết định có thực hiện hoặc tiếp tục rollout hay không | Cho phép canary 5%, chưa cho phép mở rộng |
| Release acceptance | Xác nhận kết quả phát hành đủ điều kiện bàn giao | Verification đạt, known risks có owner, on-call nhận bàn giao |

Change request là đầu vào. Assessment và risk classification xác định cách xử lý. Acceptance criteria xác định điều kiện cần chứng minh. Evidence lưu kết quả thực tế. Go/no-go là quyết định tại một checkpoint. Release acceptance xác nhận kết quả cuối cùng theo phạm vi đã thống nhất.

Không nên gộp tất cả thành một ô “approved”. Một thay đổi có thể được phê duyệt về mặt thiết kế nhưng chưa đạt pre-deployment checks; rollout có thể được phép bắt đầu nhưng chưa được mở rộng traffic; release có thể hoàn tất triển khai nhưng vẫn cần follow-up trước khi đóng change.

## 3. Viết acceptance criteria có thể kiểm chứng

Acceptance criteria cần mô tả trạng thái có thể quan sát hoặc kết quả có thể đo. Câu như “ứng dụng hoạt động tốt”, “bảo mật đầy đủ” hoặc “không có lỗi nghiêm trọng” không đủ rõ nếu không có cách kiểm tra và ngưỡng cụ thể.

Một tiêu chí tốt thường có:

- **Subject:** thành phần hoặc luồng cần kiểm tra.
- **Condition:** điều kiện phải đúng.
- **Measurement:** cách đo hoặc nguồn bằng chứng.
- **Threshold:** ngưỡng chấp nhận.
- **Scope:** môi trường, endpoint, cohort hoặc phiên bản áp dụng.
- **Time window:** khoảng thời gian hoặc số mẫu cần quan sát.
- **Owner:** người hoặc hệ thống chịu trách nhiệm xác nhận.
- **Failure action:** hành động nếu điều kiện không đạt.

Ví dụ:

| Tiêu chí mơ hồ | Tiêu chí có thể kiểm chứng |
|---|---|
| API phải nhanh | p95 latency của POST /orders không vượt 250 ms trong cửa sổ 15 phút ở mức tải kiểm thử đã định |
| Không được có lỗi | Tỷ lệ HTTP 5xx dưới 0,2% và tỷ lệ tạo đơn thành công không thấp hơn baseline quá mức cho phép |
| Database phải tương thích | Phiên bản N và N+1 đều đọc/ghi được schema sau migration expand trong rollback window |
| Bảo mật phải đạt | Không có finding Critical/High chưa xử lý theo policy; exception có owner và expiry |
| Rollback phải sẵn sàng | Artifact cũ còn truy cập được, rollback principal đủ quyền và bài kiểm thử rollback đã đạt |
| Bàn giao đầy đủ | Release report, dashboard, runbook và known risks được gửi tới service owner; acknowledgement được ghi khi policy yêu cầu |

### Tiêu chí phải phù hợp với loại thay đổi

Không phải mọi thay đổi đều cần cùng một bộ tiêu chí. Thay đổi UI có thể tập trung vào rendering, accessibility, browser compatibility và conversion. Thay đổi database cần schema compatibility, migration duration, lock impact, data invariants và restore plan. Thay đổi identity cần authentication, authorization, token lifetime, revocation và client compatibility.

Có thể chia tiêu chí thành nhóm chung và nhóm theo rủi ro:

- **Build/artifact:** artifact tạo thành công, digest bất biến, provenance và SBOM có sẵn theo policy.
- **Functional:** luồng nghiệp vụ và API contract đạt.
- **Compatibility:** phiên bản cũ/mới và dependency tương thích trong thời gian chuyển tiếp.
- **Security:** vulnerability, permission, secret, encryption và policy đạt.
- **Data:** migration, invariant, backup và khả năng phục hồi đạt.
- **Performance/capacity:** latency, throughput, saturation và quota trong ngưỡng.
- **Operational:** dashboard, alert, runbook, ownership và rollback path sẵn sàng.
- **Post-release:** observation window, verification và handoff hoàn tất.

### Điều kiện bắt buộc và điều kiện tư vấn

Phân biệt required criteria với advisory criteria. Required criteria không đạt thì không được đi tiếp theo policy. Advisory criteria cung cấp thông tin để người quyết định xem xét; chúng có thể tạo ra điều kiện follow-up hoặc giới hạn rollout.

Không được biến một required criterion thành advisory chỉ vì nó đang chặn release. Việc thay đổi phân loại phải có owner, lý do, bằng chứng và approval theo policy.

## 4. Acceptance criteria theo vòng đời triển khai

Tiêu chí chấp nhận nên được đặt tại nhiều checkpoint, vì mỗi giai đoạn có loại bằng chứng khác nhau.

| Giai đoạn | Tiêu chí ví dụ | Bằng chứng |
|---|---|---|
| Change intake | Mục tiêu, phạm vi, owner và impact đã rõ | Change record |
| Design/review | Kiến trúc, dependency, data flow và rủi ro được review | Design review, threat model |
| Build | Build tái lập, artifact đúng source revision | Build report, digest, provenance |
| Test | Unit, integration, contract và regression test đạt | Test report |
| Security/compliance | Scan, SBOM, license và policy đạt | Scan report, SBOM, exception record |
| Pre-deployment | Config, secret, permission, capacity và rollback preconditions đạt | Preflight report |
| Deployment | Workload, version, routing và rollout state đúng | Deployment status, release marker |
| Post-deployment | Smoke, synthetic, SLI/SLO và business checks đạt | Verification report, metric snapshot |
| Handoff | Owner nhận trạng thái, risk và follow-up | Handoff record, acknowledgement |

Một acceptance criterion phải gắn với checkpoint nơi có thể xác minh nó. Ví dụ, build provenance được kiểm tra trước deploy; error rate chỉ có thể được xác nhận trong observation window sau khi traffic được chuyển.

### Gate không đạt và trạng thái chưa biết

Phân biệt ba trường hợp:

- **FAIL:** kiểm tra đã chạy và phát hiện điều kiện không đạt.
- **BLOCKED:** thiếu điều kiện tiên quyết, approval hoặc dữ liệu để chạy kiểm tra.
- **UNKNOWN:** hệ thống không thể kết luận do telemetry, scanner hoặc test runner không khả dụng.

Không được diễn giải BLOCKED hoặc UNKNOWN thành PASS. Cần xác định hành động tiếp theo và người chịu trách nhiệm khôi phục khả năng đánh giá.

## 5. Phân loại mức rủi ro thay đổi

Risk classification là đánh giá có cấu trúc về khả năng thay đổi gây tác động và mức độ nghiêm trọng của tác động đó. Rủi ro không chỉ phụ thuộc số dòng code hoặc số file thay đổi. Một cấu hình nhỏ trong authentication gateway có thể ảnh hưởng toàn bộ hệ thống; một thay đổi lớn trong công cụ nội bộ có thể có phạm vi rất hẹp.

Một mô hình thực tế có thể phân loại thành:

| Mức | Đặc điểm | Kiểm soát thường áp dụng |
|---|---|---|
| Low | Phạm vi nhỏ, tác động giới hạn, đã có mẫu triển khai lặp lại, rollback đơn giản | Pipeline chuẩn, review thông thường, kiểm tra cơ bản |
| Medium | Có dependency hoặc workload liên quan, cần kiểm tra bổ sung, có thể rollback với điều kiện đã biết | Impact assessment, test mở rộng, rollout có quan sát, owner phê duyệt |
| High | Ảnh hưởng nhiều service/tenant, dữ liệu hoặc quyền quan trọng, độ không chắc chắn cao, rollback phức tạp | Review liên chức năng, staged rollout, explicit go/no-go, rollback/recovery rehearsal |
| Critical | Có thể gây gián đoạn diện rộng, mất dữ liệu, lộ thông tin, thay đổi trust boundary hoặc tác động pháp lý nghiêm trọng | Kiểm soát đặc biệt, phê duyệt có thẩm quyền, kế hoạch incident/recovery, giám sát trực tiếp và tiêu chí dừng chặt |

Tên mức và ngưỡng cụ thể phải được tổ chức định nghĩa. Có thể dùng ba mức hoặc bốn mức; điều quan trọng là mỗi mức dẫn tới một tập kiểm soát rõ ràng.

### Rủi ro nội tại và rủi ro còn lại

- **Inherent risk:** rủi ro trước khi áp dụng biện pháp kiểm soát.
- **Mitigation/control:** biện pháp làm giảm khả năng xảy ra hoặc mức tác động.
- **Residual risk:** rủi ro còn lại sau khi biện pháp được áp dụng.
- **Risk acceptance:** quyết định có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn cụ thể.

Không nên giảm mức rủi ro chỉ vì đã viết một rollback plan. Biện pháp giảm thiểu chỉ được tính khi có bằng chứng nó hoạt động, chẳng hạn rollback đã được diễn tập, canary có thể dừng traffic và dữ liệu vẫn tương thích.

## 6. Các chiều đánh giá rủi ro

Đánh giá rủi ro cần nhìn nhiều chiều. Không phải chiều nào cũng có trọng số như nhau ở mọi tổ chức, nhưng các nhóm dưới đây thường cần được xem xét.

| Chiều đánh giá | Câu hỏi | Dấu hiệu làm tăng rủi ro |
|---|---|---|
| Blast radius | Bao nhiêu service, region, tenant hoặc người dùng bị ảnh hưởng? | Shared platform, global config, nhiều tenant |
| Business criticality | Chức năng có quan trọng với doanh thu hoặc vận hành không? | Payment, identity, order processing |
| Data impact | Có ghi, xóa, chuyển đổi hoặc thay đổi schema không? | Irreversible migration, backfill, data loss |
| Security/privacy | Có đổi trust boundary, secret, permission hoặc dữ liệu nhạy cảm không? | Privilege expansion, key rotation, auth change |
| Dependency coupling | Có nhiều service hoặc vendor phụ thuộc không? | Shared database, API contract, event schema |
| Reversibility | Có thể rollback trong thời gian cho phép không? | Schema destructive, credential revoked |
| Change novelty | Giải pháp hoặc nền tảng đã được vận hành trước đây chưa? | New runtime, new cluster, unfamiliar tool |
| Operational readiness | Có owner, dashboard, runbook và recovery path không? | Thiếu on-call, không có telemetry |
| Performance/capacity | Có thay đổi workload, resource hoặc traffic pattern không? | Fan-out tăng, memory/CPU tăng, quota thấp |
| Timing/exposure | Thời điểm và môi trường có phù hợp không? | Peak traffic, freeze window, campaign |
| Compliance/legal | Có ảnh hưởng nghĩa vụ lưu trữ hoặc kiểm soát không? | Regulated data, audit boundary |
| Third-party impact | Có phụ thuộc hoặc thay đổi phía đối tác không? | API deprecation, quota, allowlist |

### Blast radius

Blast radius mô tả phạm vi ảnh hưởng tối đa nếu thay đổi thất bại. Một thay đổi chỉ ảnh hưởng một canary instance có blast radius nhỏ hơn thay đổi áp dụng ngay cho mọi region. Tuy nhiên, canary không tự giảm blast radius nếu thay đổi có side effect toàn cục như migration database hoặc thay đổi shared secret.

Cần tính cả tác động gián tiếp: service A có thể ít người dùng nhưng nằm trên critical path của nhiều service khác. Shared gateway, DNS, identity provider, KMS và database thường có blast radius lớn hơn tên workload gợi ý.

### Reversibility và recovery time

Đánh giá khả năng quay lại trạng thái hoạt động an toàn, không chỉ thời gian chạy lệnh rollback. Cần tính thời gian phát hiện, quyết định, thực thi, khởi động lại, warm cache, đối soát dữ liệu và xác minh service. Nếu recovery time dự kiến dài hơn thời gian chịu lỗi, rủi ro vận hành cao.

### Uncertainty

Rủi ro tăng khi thiếu dữ liệu, chưa kiểm thử trong điều kiện tương tự production, dependency không rõ hoặc behavior mới chưa được quan sát. “Chưa từng gặp lỗi” không có nghĩa “rủi ro thấp” nếu hệ thống chưa được thử trong điều kiện đại diện.

## 7. Ma trận khả năng xảy ra và mức độ tác động

Một cách đơn giản để hỗ trợ thảo luận là đánh giá likelihood và impact theo thang định tính.

| Mức | Likelihood | Impact |
|---|---|---|
| 1 - Rất thấp | Khó xảy ra với điều kiện hiện tại và có bằng chứng kiểm soát tốt | Ảnh hưởng nhỏ, có workaround dễ dàng |
| 2 - Thấp | Có thể xảy ra nhưng không thường xuyên | Ảnh hưởng giới hạn một chức năng hoặc nhóm nhỏ |
| 3 - Trung bình | Có tình huống hợp lý có thể kích hoạt | Giảm chất lượng đáng kể hoặc gián đoạn một phần |
| 4 - Cao | Khả năng xảy ra rõ ràng hoặc đã có tín hiệu cảnh báo | Gián đoạn dịch vụ quan trọng, nhiều người dùng |
| 5 - Rất cao | Đã xảy ra, đang diễn ra hoặc điều kiện kích hoạt gần như chắc chắn | Mất dữ liệu, lộ thông tin, outage diện rộng hoặc hậu quả nghiêm trọng |

Có thể dùng tích likelihood × impact để sắp xếp ưu tiên, nhưng không nên coi kết quả số là phép đo chính xác. Ví dụ, một rủi ro likelihood thấp nhưng impact rất nghiêm trọng vẫn có thể cần kiểm soát đặc biệt. Một số rủi ro security, privacy hoặc data integrity phải là hard gate dù điểm tổng không cao.

### Không để điểm tổng che khuất rủi ro đơn lẻ

Báo cáo cần lưu cả từng chiều và lý do, không chỉ một con số. Nếu data-loss risk ở mức rất cao, không được làm nó biến mất bằng cách lấy trung bình với các chiều khác ở mức thấp. Dùng risk matrix để hỗ trợ trao đổi và ưu tiên; quyết định cuối phải xét các hard constraint và policy.

### Confidence của assessment

Ngoài mức rủi ro, ghi độ tin cậy của đánh giá:

- **High confidence:** có test, telemetry, lịch sử và dependency map đủ tốt.
- **Medium confidence:** một số giả định chưa được kiểm chứng.
- **Low confidence:** thiếu dữ liệu, hệ thống mới hoặc impact chưa rõ.

Rủi ro được đánh giá là Medium với confidence thấp có thể cần thêm discovery hoặc pilot trước khi được xử lý như thay đổi Medium thông thường.

## 8. Các loại thay đổi và mức kiểm soát

Có thể phân loại thay đổi theo tính chất vận hành để xác định quy trình phù hợp.

### Standard change

Standard change là thay đổi lặp lại, có rủi ro thấp, quy trình đã được phê duyệt và kết quả có thể dự đoán. Ví dụ cập nhật một cấu hình không nhạy cảm theo mẫu đã kiểm thử, hoặc phát hành patch nhỏ qua pipeline chuẩn.

Standard change vẫn cần acceptance criteria và evidence tự động. Việc được định nghĩa là standard không có nghĩa được bỏ qua kiểm tra. Nếu phạm vi, dependency hoặc điều kiện khác với mẫu đã phê duyệt, cần đánh giá lại.

### Normal change

Normal change cần đánh giá impact/risk và approval theo policy trước khi triển khai. Ví dụ thay đổi API contract, nâng runtime, migration schema, thay routing hoặc cập nhật permission của service.

Mức review và rollout phải tương ứng rủi ro; không phải mọi normal change đều cần cùng một hội đồng phê duyệt.

### Emergency change

Emergency change nhằm khôi phục dịch vụ hoặc xử lý mối đe dọa cần hành động nhanh. Quy trình có thể rút gọn một số bước phê duyệt trước, nhưng vẫn cần người có thẩm quyền, phạm vi tối thiểu, ghi nhận lý do và hậu kiểm sau khi tình huống ổn định.

Emergency không đồng nghĩa miễn kiểm soát. Cần có audit, verification tối thiểu, thông báo đúng owner và review retrospective. Không dùng nhãn emergency để né quy trình thông thường.

## 9. Risk score phải dẫn tới hành động cụ thể

Phân loại chỉ hữu ích khi quyết định được cách kiểm soát. Có thể lập control profile:

| Mức rủi ro | Review | Test/evidence | Rollout | Approval/monitoring |
|---|---|---|---|---|
| Low | Owner và peer review | Pipeline chuẩn, smoke check | Có thể rollout tự động | Owner chịu trách nhiệm |
| Medium | Service owner và nhóm phụ thuộc liên quan | Integration/contract, capacity hoặc security check theo impact | Canary hoặc batch có quan sát | Approval theo policy, post-deploy observation |
| High | Review liên chức năng và người chịu trách nhiệm hệ thống | Test mở rộng, rollback rehearsal, threat/data review nếu liên quan | Staged rollout, checkpoint và stop condition | Explicit go/no-go, on-call theo dõi |
| Critical | Người có thẩm quyền và chuyên gia liên quan | Bằng chứng độc lập, recovery exercise và kế hoạch incident | Phạm vi nhỏ nhất, triển khai có kiểm soát trực tiếp | Phê duyệt đặc biệt, monitoring tăng cường |

Đây là mẫu để tổ chức điều chỉnh. Nếu một thay đổi High risk có bằng chứng mạnh và blast radius giới hạn, nhóm có thể giảm một số thủ tục theo policy. Nếu một thay đổi Low risk có dấu hiệu compromise hoặc data integrity issue, phải nâng mức kiểm soát ngay.

### Risk-based control, không phải paperwork-based control

Không nên tạo thêm approval chỉ để có nhiều bước. Mỗi kiểm soát cần giảm một rủi ro cụ thể: contract test giảm nguy cơ incompatibility; canary giảm blast radius; backup/restore rehearsal giảm rủi ro phục hồi; independent approval giảm xung đột lợi ích; telemetry gate giảm nguy cơ tiếp tục rollout khi thiếu dữ liệu.

## 10. Đánh giá tác động và dependency mapping

Change impact assessment cần mô tả hệ thống và nhóm chịu ảnh hưởng. Bản đồ dependency nên thể hiện cả quan hệ đồng bộ và bất đồng bộ.

Cần xác định:

- Service, API, worker, job và data store trực tiếp bị sửa.
- Consumer hoặc producer phụ thuộc contract đang thay đổi.
- Shared infrastructure như gateway, DNS, identity, secret manager, KMS và network.
- External provider, quota, certificate và allowlist.
- Tenant, region, customer segment và business workflow.
- Dashboard, alert, runbook và on-call ownership.
- Backup, restore, replication và disaster recovery path.

### Phân loại dependency

- **Critical dependency:** nếu lỗi sẽ làm service không thể phục vụ luồng chính.
- **Important dependency:** có thể gây degraded mode hoặc giảm một phần chức năng.
- **Optional dependency:** có fallback hoặc có thể tắt tính năng.
- **Operational dependency:** công cụ cần để deploy, observe hoặc recover.

Operational dependency đặc biệt quan trọng. Nếu deployment thành công nhưng observability backend hoặc secret manager không sẵn sàng, nhóm có thể mất khả năng xác minh hoặc khôi phục.

### Thay đổi có phạm vi dùng chung

Thay đổi shared library, base image, cluster policy hoặc API gateway cần xác định toàn bộ consumer. Không nên chỉ đánh giá repository thực hiện commit. Có thể dùng dependency inventory, SBOM, service catalog, API catalog và deployment inventory để tìm phạm vi.

Nếu dependency map không đầy đủ, ghi rõ phạm vi chưa biết và hạ confidence của assessment. Không giả định “không thấy consumer” nghĩa là “không có consumer”.

## 11. Data impact và tính đảo ngược

Thay đổi dữ liệu thường làm tăng rủi ro vì rollback ứng dụng không thể tự đảo dữ liệu đã ghi. Cần xác định loại thay đổi:

- Additive schema: thêm bảng, cột hoặc index.
- Destructive schema: xóa hoặc đổi nghĩa cột, bảng, constraint.
- Data transformation: backfill hoặc chuyển đổi dữ liệu hiện có.
- Data deletion/retention: xóa hoặc rút ngắn thời gian lưu.
- Event/message schema: thay đổi payload hoặc ordering.
- Encryption format/key: thay đổi cách mã hóa hoặc giải mã.

### Expand-and-contract

Chiến lược expand-and-contract giảm rủi ro khi nhiều phiên bản cùng tồn tại:

1. Mở rộng schema hoặc contract để hỗ trợ cả cũ và mới.
2. Triển khai ứng dụng có thể làm việc với cả hai dạng.
3. Chuyển traffic và writer sang dạng mới.
4. Backfill và xác minh dữ liệu.
5. Chờ hết compatibility/rollback window.
6. Loại bỏ cấu trúc cũ trong một thay đổi riêng.

Acceptance criteria cần xác minh phiên bản cũ vẫn chạy trong giai đoạn chuyển, migration không gây lock hoặc latency vượt ngưỡng và data invariant được giữ.

### Data recovery và backup

Không chấp nhận “có backup” nếu chưa biết thời điểm, phạm vi, RPO/RTO và khả năng restore. Với thay đổi destructive, cần kiểm tra restore test hoặc phương án point-in-time recovery. Backup không thay thế kiểm thử tương thích và không đảm bảo rollback nhanh.

## 12. Security, privacy và compliance risk

Thay đổi security có thể tạo ra rủi ro lớn dù diff nhỏ. Các trường hợp cần đánh giá kỹ:

- Authentication, authorization và session handling.
- Secret, certificate, signing key và KMS key.
- IAM/RBAC, service identity và privilege boundary.
- Network exposure, firewall, ingress và trust relationship.
- Encryption in transit/at rest.
- Log, telemetry và dữ liệu cá nhân.
- Retention, deletion và data residency.
- Vulnerability remediation và dependency source.

Acceptance criteria cần có kết quả scan, permission review, threat model hoặc kiểm thử phù hợp. Nếu có finding được chấp nhận, phải ghi owner, phạm vi, biện pháp giảm thiểu và expiry. Không coi “scanner không phát hiện” là bằng chứng toàn diện rằng thay đổi an toàn.

### Security hard gates

Một số điều kiện nên là hard gate theo policy, ví dụ secret bị lộ, chữ ký artifact không hợp lệ, quyền vượt mức cấm hoặc xử lý dữ liệu vi phạm quy định. Không được bù một vi phạm nghiêm trọng bằng điểm thấp ở các chiều rủi ro khác.

## 13. Performance, capacity và timing risk

Thay đổi có thể làm tăng tài nguyên hoặc thay đổi traffic pattern mà không làm thay đổi chức năng nhìn thấy được. Ví dụ thêm một truy vấn cho mỗi request, tăng retry, bật cache warm-up đồng thời hoặc tăng worker concurrency.

Đánh giá cần xem:

- CPU, memory, disk, network và ephemeral storage.
- Connection pool, thread pool và worker concurrency.
- Database QPS, lock wait, replication lag.
- Queue arrival/service rate và oldest message age.
- API quota, rate limit và cloud resource quota.
- Rolling surge và capacity cần cho hai phiên bản cùng chạy.
- Thời gian scale-up và warm-up.
- Peak traffic, batch window và các sự kiện kinh doanh.

### Timing và change window

Một thay đổi có thể có rủi ro thấp vào giờ ít traffic nhưng High risk trong peak campaign, close-of-business hoặc thời gian có batch lớn. Đánh giá thời điểm triển khai như một chiều của risk, không chỉ dựa vào code change.

Change freeze hoặc maintenance window là công cụ điều phối, không phải bảo đảm an toàn. Emergency change vẫn có thể cần thực hiện trong freeze nếu lợi ích giảm rủi ro lớn hơn; quyết định phải có owner và bằng chứng.

## 14. Định nghĩa go/no-go decision

Go/no-go là quyết định tại một checkpoint dựa trên tiêu chí, evidence và risk còn lại. Quyết định cần ghi người chịu trách nhiệm và điều kiện đi kèm.

Các kết quả có thể gồm:

- **GO:** các required criteria đạt và residual risk trong ngưỡng được chấp nhận.
- **GO WITH CONDITIONS:** cho phép phạm vi giới hạn hoặc rollout có điều kiện, có owner và thời hạn.
- **HOLD:** tạm dừng vì thiếu evidence, phụ thuộc chưa sẵn sàng hoặc cần điều tra.
- **NO-GO:** có hard gate thất bại hoặc residual risk vượt mức được phép.
- **ROLLBACK/RECOVERY:** trạng thái sau triển khai đã vi phạm stop condition; kích hoạt phương án đã định.

GO WITH CONDITIONS không nên là cách hợp thức hóa một required criterion bị fail. Nó chỉ áp dụng cho điều kiện ngoại lệ đã được policy cho phép, với phạm vi, owner, deadline và risk acceptance rõ ràng.

### Go/no-go theo từng giai đoạn

Có thể có nhiều quyết định:

1. Approve change design.
2. Authorize production deployment.
3. Allow canary traffic.
4. Increase traffic to next stage.
5. Accept release and hand off.

Một thay đổi được phép deploy không có nghĩa được phép chuyển 100% traffic. Mỗi checkpoint có thể yêu cầu evidence khác nhau.

## 15. Approval, ownership và separation of duties

Quản trị thay đổi cần phân biệt người đề xuất, người thực hiện, người review và người chấp nhận rủi ro. Với thay đổi rủi ro cao, không nên để cùng một người tự tạo, tự xác nhận và tự chấp nhận toàn bộ ngoại lệ nếu policy yêu cầu kiểm soát độc lập.

Vai trò thường gặp:

- **Change requester:** mô tả mục tiêu, phạm vi và lý do.
- **Implementer/release engineer:** chuẩn bị artifact và thực hiện rollout.
- **Service owner:** chịu trách nhiệm behavior và readiness của service.
- **Dependency owner:** xác nhận tác động đến hệ thống phụ thuộc.
- **Security/data owner:** review thay đổi về quyền, dữ liệu hoặc trust boundary.
- **Change approver:** ra quyết định theo policy.
- **Incident commander/on-call:** điều phối khi rollout gây incident.
- **Risk owner:** chịu trách nhiệm theo dõi rủi ro còn lại và expiry.

Không phải mọi thay đổi đều cần tất cả vai trò. Vai trò phải được chọn theo risk profile và quyền quyết định rõ ràng.

### Approval phải gắn với phạm vi cụ thể

Approval cần gắn với Change ID, artifact digest hoặc release candidate, environment, scope và thời gian. Nếu artifact, config hoặc scope thay đổi đáng kể sau approval, cần đánh giá lại. Không tái sử dụng approval cho một digest khác chỉ vì version string giống nhau.

### Approval không thay thế evidence

Một người có thẩm quyền có thể chấp nhận residual risk theo policy, nhưng approval không làm cho test thất bại trở thành test đạt. Báo cáo phải giữ nguyên kết quả thực tế và ghi rõ ngoại lệ nào đã được chấp nhận.

## 16. Risk acceptance và exception management

Risk acceptance là quyết định có ý thức chấp nhận rủi ro còn lại trong giới hạn quyền hạn. Nó cần khác với việc không xử lý finding hoặc để một cảnh báo tồn tại không owner.

Một exception tối thiểu cần:

- Risk/finding ID và mô tả.
- Artifact, service, environment và scope.
- Inherent và residual risk.
- Lý do chưa thể khắc phục.
- Biện pháp giảm thiểu đang áp dụng.
- Owner chịu trách nhiệm.
- Người phê duyệt theo policy.
- Ngày tạo và ngày hết hạn.
- Điều kiện review hoặc thu hồi.
- Evidence liên quan.

### Exception có thời hạn

Exception không nên tồn tại vô thời hạn. Khi hết hạn, hệ thống cần yêu cầu review, đóng, gia hạn có lý do hoặc chặn release tiếp theo theo policy. Nếu artifact hoặc môi trường thay đổi, cần xác định exception có còn áp dụng không.

Không dùng exception rộng cho toàn bộ service nếu rủi ro chỉ áp dụng một package hoặc một release. Scope càng cụ thể, khả năng kiểm soát càng tốt.

## 17. Rollout strategy theo risk profile

Risk classification nên ảnh hưởng cách triển khai.

| Chiến lược | Phù hợp khi | Điều cần xác minh |
|---|---|---|
| Recreate | Service có thể chấp nhận downtime hoặc không cần chạy song song | Downtime, startup và routing |
| Rolling update | Workload hỗ trợ coexistence giữa phiên bản | Compatibility, surge capacity và readiness |
| Blue-green | Cần chuyển traffic nhanh giữa hai môi trường | Environment parity, data compatibility và switchback |
| Canary | Muốn giới hạn exposure và đo tác động trên cohort nhỏ | Traffic attribution, sample size và stop condition |
| Feature flag | Có thể deploy code trước rồi bật chức năng sau | Flag compatibility, propagation và side effect |
| Shadow traffic | Cần đánh giá behavior trên request copy mà không ảnh hưởng kết quả người dùng | Không ghi dữ liệu thật, privacy và dependency load |
| Maintenance window | Có thay đổi cần phối hợp downtime hoặc data operation | Thông báo, backup, owner và recovery |

Chiến lược phức tạp không tự động làm rủi ro thấp. Blue-green có thể giảm thời gian switchback nhưng vẫn chia sẻ database và secret. Canary giảm blast radius của traffic nhưng không giảm tác động của migration global. Shadow traffic có thể tăng tải dependency gấp đôi.

### Chọn rollout theo rủi ro và khả năng quan sát

Nếu không thể phân biệt traffic theo version, canary có thể không cung cấp bằng chứng đủ tốt. Nếu service có traffic thấp, cần synthetic test hoặc cửa sổ quan sát dài hơn. Nếu thay đổi dữ liệu không thể đảo ngược, phải giải quyết compatibility trước khi chọn rollout strategy.

## 18. Stop conditions và rollback triggers

Stop condition xác định khi nào không được tiếp tục mở rộng thay đổi. Rollback trigger xác định khi nào cần khôi phục hoặc chuyển sang phương án recovery.

Ví dụ stop conditions:

- Error rate hoặc business failure vượt ngưỡng.
- p95/p99 latency vượt SLO hoặc regression threshold.
- CPU/memory/connection pool/queue saturation kéo dài.
- Database lock wait, replication lag hoặc migration duration vượt giới hạn.
- Authentication/authorization failure tăng.
- Security scan hoặc runtime policy phát hiện vi phạm.
- Metrics stale, sample size không đủ hoặc verification runner không khả dụng.
- Dependency hoặc quota bị từ chối.

Mỗi trigger cần có:

- Metric/test và nguồn dữ liệu.
- Ngưỡng, thời gian duy trì và sample requirement.
- Scope: service, region, endpoint hoặc cohort.
- Hành động tự động hay người quyết định.
- Owner và runbook.
- Điều kiện tiếp tục sau khi đã xử lý.

### Stop rollout khác rollback

Nếu canary có dấu hiệu xấu nhưng phiên bản cũ vẫn phục vụ tốt, hold traffic ở mức hiện tại có thể là bước đầu. Rollback chỉ nên thực hiện sau khi xác minh tương thích dữ liệu, secret, permission và dependency. Trong tình huống security compromise, phải ưu tiên containment và thu hồi credential; không cố rollback theo cách khôi phục trạng thái không an toàn.

## 19. Evidence và audit trail cho quyết định

Một quyết định chấp nhận thay đổi cần có thể kiểm tra lại sau này. Evidence phải gắn với đúng change, artifact, environment và checkpoint.

Evidence thường gồm:

- Change request và impact assessment.
- Risk assessment, assumptions và residual risk.
- Design/security/data review.
- Build report, artifact digest và provenance.
- Unit/integration/contract/performance test reports.
- SBOM, vulnerability scan, license report và exception.
- Config/secret/policy revision references.
- Pre-deployment check và capacity report.
- Deployment event, rollout marker và traffic weight.
- Post-deployment verification và metric snapshot.
- Approval, go/no-go decision và handoff acknowledgement.
- Rollback/recovery test và incident record nếu có.

### Evidence phải có tính toàn vẹn

Không chỉ lưu screenshot hoặc log rời rạc. Nên lưu report có ID ổn định, timestamp, source tool, version và liên kết tới artifact digest. Nếu kết quả được thay thế hoặc chạy lại, giữ lịch sử attempt và trạng thái cuối theo quy tắc rõ ràng.

Không ghi secret, token, private key hoặc dữ liệu cá nhân không cần thiết vào evidence. Quyền truy cập và retention phải phù hợp với chính sách audit.

### Thiếu evidence

Nếu một required check chưa có bằng chứng, trạng thái là BLOCKED hoặc UNKNOWN tùy nguyên nhân. Người quyết định có thể yêu cầu bổ sung test, giảm scope hoặc chuyển sang quy trình ngoại lệ nếu policy cho phép; không được tự suy diễn kết quả.

## 20. Quy trình đánh giá và chấp nhận thay đổi

Một quy trình thực tế có thể đi theo các bước sau:

1. **Intake:** tạo Change ID, mô tả mục tiêu, lý do và owner.
2. **Scope:** xác định service, environment, region, tenant, data và dependency.
3. **Impact:** lập dependency map, blast radius và nhóm người dùng bị ảnh hưởng.
4. **Risk:** đánh giá likelihood, impact, reversibility, uncertainty và residual risk.
5. **Criteria:** xác định required/advisory acceptance criteria, threshold và evidence source.
6. **Controls:** chọn review, test, rollout strategy, approval và rollback/recovery.
7. **Preflight:** xác minh artifact, config, secret, permission, capacity và readiness.
8. **Go/no-go:** người có thẩm quyền quyết định theo evidence.
9. **Progressive execution:** triển khai theo checkpoint và theo dõi stop conditions.
10. **Acceptance:** xác minh kết quả, ghi residual risk và handoff.
11. **Review:** thu thập feedback, incident và cải tiến policy.

### Thay đổi phạm vi trong lúc thực hiện

Nếu rollout phát hiện cần đổi artifact, config, database plan hoặc target environment, cần đánh giá xem thay đổi có nằm trong phạm vi approval ban đầu không. Một sửa đổi nhỏ về nội dung có thể làm thay đổi rủi ro hoặc invalidates test evidence. Khi cần, tạo revision mới của change record và chạy lại các gate bị ảnh hưởng.

## 21. Ví dụ: đánh giá và chấp nhận thay đổi orders-api

Một nhóm đề xuất phát hành orders-api 4.8.0. Thay đổi bổ sung trường delivery_window, cập nhật API response và phát event OrderUpdated v2. Database được thêm cột mới; worker downstream sẽ đọc event schema mới.

### Impact và risk assessment

- API client cũ có thể bỏ qua field mới, nhưng một consumer strict schema có thể từ chối response.
- Worker cũ có thể không hiểu event v2 nếu producer chuyển format ngay.
- Migration additive có thể an toàn, nhưng backfill có thể tăng database load.
- Rollback ứng dụng chỉ an toàn nếu schema cũ vẫn tồn tại và event mới không làm consumer cũ lỗi.
- Thay đổi ảnh hưởng luồng tạo đơn quan trọng, nên business criticality cao.
- Có thể canary theo traffic, nhưng migration schema được dùng chung nên cần kiểm soát riêng.

Nhóm xếp thay đổi ở mức High vì có API/event compatibility, data migration và ảnh hưởng luồng nghiệp vụ quan trọng. Confidence ở mức Medium vì chưa có production traffic với event mix mới.

### Acceptance criteria

| Nhóm | Tiêu chí | Bằng chứng |
|---|---|---|
| Artifact | Image digest gắn với source revision đã review | Build/provenance report |
| API | Client cũ và mới parse response đúng | Contract test |
| Event | Consumer cũ/new xử lý event trong compatibility window | Consumer contract/replay test |
| Data | Migration additive, không xóa field cũ, invariant giữ nguyên | Migration report và data checks |
| Capacity | Backfill không làm query latency vượt ngưỡng | Load test và database metrics |
| Security | Không thêm quyền ngoài scope đã duyệt | IAM diff và security review |
| Rollback | Phiên bản 4.7 đọc được schema và dữ liệu trong rollback window | Rollback rehearsal |
| Operations | Dashboard, alert, runbook và owner đã sẵn sàng | Readiness checklist |

### Go/no-go và rollout

Trước deploy, nhóm yêu cầu các required criteria đạt. Sau đó triển khai schema expand và worker tương thích, rồi đưa orders-api 4.8.0 vào canary 5%. Pipeline theo dõi create-order success, p95 latency, database load, event publish error và consumer lag.

Nếu contract test của consumer cũ thất bại, quyết định là HOLD hoặc NO-GO cho bước chuyển producer, dù application smoke test đạt. Nếu canary đạt nhưng consumer lag tăng trong ngưỡng cảnh báo, có thể GO WITH CONDITIONS với traffic giới hạn và owner theo dõi. Nếu data invariant sai hoặc error rate vượt stop threshold, dừng rollout và kích hoạt phương án recovery đã duyệt.

Sau khi rollout hoàn tất, release report ghi digest, migration revision, metric snapshot, residual risks và follow-up. Service owner/on-call nhận handoff và acknowledgement theo policy.

## 22. Các sai lầm thường gặp khi chấp nhận thay đổi

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Tiêu chí như “hoạt động tốt” | Không thể xác minh nhất quán | Ghi metric, threshold, scope và time window |
| Chỉ đánh giá số lượng dòng code | Bỏ qua thay đổi cấu hình hoặc shared dependency | Đánh giá blast radius và data/security impact |
| Dùng một risk score duy nhất | Che khuất hard gate nghiêm trọng | Lưu từng chiều, residual risk và confidence |
| Cho rằng có rollback plan là rủi ro thấp | Plan có thể chưa được thử hoặc dependency đã đổi | Diễn tập và kiểm tra preconditions |
| Approval không gắn artifact | Có thể deploy digest khác với digest đã review | Gắn approval với Change ID và immutable digest |
| Dùng canary cho mọi loại thay đổi | Migration hoặc shared state vẫn có blast radius toàn cục | Đánh giá side effect ngoài traffic |
| Biến required check thành advisory | Release có thể đi tiếp khi điều kiện bắt buộc thất bại | Quản lý policy change và exception |
| Không ghi UNKNOWN | Thiếu telemetry bị hiểu nhầm là không có lỗi | Dùng trạng thái UNKNOWN/BLOCKED |
| Exception không có expiry | Rủi ro tồn tại không được review | Owner, deadline và điều kiện đóng |
| Không đánh giá thời điểm triển khai | Rollout trùng peak hoặc batch window | Đưa timing vào impact assessment |
| Handoff chỉ gửi thông báo thành công | Owner không biết giới hạn và follow-up | Bàn giao evidence, known risks và acknowledgement |

## 23. Checklist quản trị và chấp nhận thay đổi

**Intake và impact:**

- [ ] Change ID, mục tiêu, lý do và owner đã rõ.
- [ ] Service, environment, region, tenant và user impact đã được xác định.
- [ ] Dependency map bao gồm shared platform và external provider.
- [ ] Blast radius và business criticality được đánh giá.
- [ ] Data, security, privacy và compliance impact được xem xét.
- [ ] Timing, peak traffic và change freeze được xem xét.

**Risk classification:**

- [ ] Inherent risk và residual risk được ghi riêng.
- [ ] Likelihood, impact, reversibility và uncertainty được đánh giá.
- [ ] Hard gate không bị che bởi điểm tổng hợp.
- [ ] Confidence của assessment được ghi.
- [ ] Risk level dẫn tới control profile cụ thể.
- [ ] Exception có owner, approval, scope và expiry.

**Acceptance criteria và evidence:**

- [ ] Required và advisory criteria được phân loại.
- [ ] Mỗi tiêu chí có scope, threshold, time window và evidence source.
- [ ] Build, test, security, data, capacity và operational criteria phù hợp.
- [ ] Evidence gắn với Change ID, artifact digest và environment.
- [ ] FAIL, BLOCKED và UNKNOWN được xử lý riêng.
- [ ] Approval gắn với đúng artifact và phạm vi.

**Go/no-go và vận hành:**

- [ ] Rollout strategy phù hợp với blast radius và khả năng quan sát.
- [ ] Stop conditions và rollback/recovery triggers đã định nghĩa.
- [ ] Owner, approver, implementer và on-call rõ ràng.
- [ ] Preflight và rollback preconditions đã kiểm tra.
- [ ] Go/no-go được ghi tại từng checkpoint cần thiết.
- [ ] Post-deployment verification và observation window đạt.
- [ ] Handoff có dashboard, runbook, known risks và follow-up owner.
- [ ] Feedback và incident được đưa vào cải tiến policy.

## 24. Kết nối acceptance criteria và risk classification với quản trị phát hành

Tiêu chí chấp nhận biến kỳ vọng của thay đổi thành điều kiện có thể kiểm tra. Phân loại rủi ro xác định mức review, test, rollout, approval và giám sát cần thiết. Khi hai hoạt động được liên kết, quyết định phát hành dựa trên bằng chứng và phạm vi tác động thay vì chỉ dựa vào trạng thái build hoặc cảm nhận chủ quan.

Một change record có giá trị cần giữ mục tiêu, impact, dependency, risk dimensions, residual risk, acceptance criteria, evidence, owner và go/no-go decision. Mỗi checkpoint phải dùng đúng bằng chứng của artifact, environment và release đang thực hiện. Thay đổi phạm vi hoặc artifact cần kích hoạt đánh giá lại những gate bị ảnh hưởng.

Không có một risk score duy nhất phù hợp cho mọi hệ thống. Blast radius, data integrity, security, reversibility và uncertainty cần được xem riêng; một hard gate nghiêm trọng không thể được bù bằng điểm thấp ở chiều khác. Ngoại lệ cần có thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn.

Khi tiêu chí đo được, rủi ro được phân loại có căn cứ, rollout có stop condition và handoff có owner, tổ chức có thể đưa ra quyết định go/no-go nhất quán, giới hạn tác động khi thay đổi thất bại và cải thiện quy trình quản trị qua từng release.
