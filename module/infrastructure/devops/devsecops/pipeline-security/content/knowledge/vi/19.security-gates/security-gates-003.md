# Ưu tiên phát hiện theo mức nghiêm trọng, khả năng khai thác và ngữ cảnh

Security gate trong CI/CD có thể phát hiện hàng trăm vấn đề từ SAST, SCA, secret scanning, IaC scanning, container scanning, kiểm tra runner và xác minh provenance. Nếu mọi cảnh báo đều được xử lý như nhau, nhóm phát triển sẽ bị quá tải, các lỗi quan trọng bị chìm trong danh sách dài và người vận hành có xu hướng bỏ qua cảnh báo. Ngược lại, chỉ dựa vào điểm severity của scanner có thể khiến pipeline chặn một lỗi ít khả năng tác động trong khi bỏ sót một đường khai thác thực tế có thể làm lộ credential hoặc thay đổi artifact phát hành.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần ưu tiên phát hiện theo rủi ro thực tế: mức nghiêm trọng của tác động, khả năng khai thác, khả năng tiếp cận thành phần bị ảnh hưởng, vai trò của tài sản trong pipeline, giai đoạn phát hành và các biện pháp giảm thiểu đang có. Điểm CVSS, EPSS, danh sách lỗ hổng đã bị khai thác và kết quả scanner là đầu vào quan trọng; chúng không thay thế việc đánh giá ngữ cảnh. Security gate cần có quy tắc quyết định rõ ràng, người chịu trách nhiệm, thời hạn xử lý và cơ chế ngoại lệ có kiểm soát.

## 1. Phân biệt severity với priority

Hai khái niệm thường bị dùng thay thế cho nhau:

- **Severity (mức nghiêm trọng):** mô tả mức độ tác động kỹ thuật nếu vấn đề bị khai thác trong những giả định nhất định. Ví dụ, lỗ hổng có thể cho phép thực thi mã từ xa, đọc dữ liệu nhạy cảm hoặc vượt quyền.
- **Priority (mức ưu tiên xử lý):** xác định vấn đề nào cần được xử lý trước trong môi trường cụ thể, dựa trên severity, khả năng khai thác, mức phơi lộ, giá trị tài sản, phạm vi ảnh hưởng và thời gian khắc phục.

Một lỗ hổng có severity cao không phải lúc nào cũng là rủi ro tức thời cao nhất trong mọi ứng dụng. Một lỗ hổng severity trung bình nhưng nằm trong thành phần nhận dữ liệu không tin cậy, có exploit đang được sử dụng và chạy trên runner giữ credential phát hành có thể cần xử lý trước. Ngược lại, một cảnh báo nghiêm trọng trong dependency chỉ dùng ở môi trường thử nghiệm, không có đường thực thi trong sản phẩm và được cô lập tốt có thể được xếp sau một vấn đề khác đang mở đường đến secret production.

Không được dùng ngữ cảnh để tùy tiện hạ thấp mọi cảnh báo. Nếu có exploit đang hoạt động, tài sản quan trọng bị phơi lộ hoặc biện pháp giảm thiểu không được xác minh, phải nâng mức ưu tiên ngay cả khi điểm severity ban đầu không cao.

## 2. Những tín hiệu cần kết hợp khi xếp hạng

Một quyết định ưu tiên có thể dựa trên các nhóm tín hiệu sau:

| Nhóm | Câu hỏi cần trả lời | Dữ liệu tham khảo |
|---|---|---|
| Severity | Tác động kỹ thuật tối đa là gì? | CVSS, loại CWE, khả năng thực thi mã, đọc/ghi dữ liệu, vượt quyền |
| Exploitability | Có thể khai thác trong điều kiện thực tế không? | EPSS, exploit công khai, exploit maturity, yêu cầu xác thực và độ phức tạp |
| Known exploitation | Lỗ hổng đã bị khai thác ngoài thực tế chưa? | CISA KEV và cảnh báo từ vendor/đội threat intelligence |
| Reachability | Thành phần hoặc đường mã có thực sự được sử dụng không? | Call path, runtime inventory, package usage, route và cấu hình triển khai |
| Exposure | Ai có thể tiếp cận điểm yếu? | Internet-facing, network boundary, pull request, registry, runner hoặc control plane |
| Asset criticality | Thành phần bảo vệ tài sản nào? | Production, signing service, secret manager, release registry, build runner |
| Pipeline stage | Vấn đề xuất hiện ở giai đoạn nào? | Source, dependency, build, artifact, publish, signing hoặc deployment |
| Blast radius | Nếu bị khai thác, phạm vi ảnh hưởng ra sao? | Repository, project, tenant, environment, runner pool và credential scope |
| Mitigations | Có biện pháp giảm thiểu nào đang hoạt động và được kiểm chứng? | Network policy, feature disable, WAF, permission boundary, isolation |
| Confidence | Phát hiện có đáng tin và có thể tái hiện không? | Scanner evidence, file/line, package version, configuration và false-positive review |

Không phải mọi scanner đều cung cấp đủ các trường này. Cần ghi rõ trường nào là dữ liệu quan sát, trường nào là suy luận và trường nào còn thiếu. Thiếu dữ liệu quan trọng có thể làm tăng mức thận trọng thay vì tự động hạ priority.

## 3. Đánh giá mức nghiêm trọng

Severity là điểm bắt đầu để hiểu tác động, không phải kết luận cuối cùng. Khi đọc một finding, cần xem:

- Tài sản nào có thể bị ảnh hưởng: tính bí mật, toàn vẹn hay khả dụng.
- Kết quả khai thác: thực thi mã, đọc secret, sửa artifact, vượt quyền, từ chối dịch vụ hay thay đổi cấu hình.
- Phạm vi quyền cần có trước khi khai thác.
- Có cần tương tác người dùng hoặc điều kiện đặc biệt không.
- Tác động có giới hạn trong một job/repository hay lan sang runner pool, registry hoặc production.
- Có thể khôi phục hoặc phát hiện hành động trái phép không.

CVSS cung cấp một cách mô tả severity có cấu trúc. Cần đọc các vector và giả định của điểm số thay vì chỉ nhìn nhãn Critical/High/Medium/Low. Điểm CVSS không tự cho biết thành phần có được triển khai, có thể truy cập từ mạng hay đang bị khai thác trong môi trường cụ thể.

Với lỗi cấu hình pipeline, có thể không có CVSS. Ví dụ, một workflow cấp token ghi rộng cho mọi pull request là một rủi ro quyền và kiến trúc; cần đánh giá quyền token, nguồn event, repository, runner và tài nguyên mà token có thể thay đổi.

## 4. Đánh giá khả năng khai thác

Khả năng khai thác phụ thuộc vào điều kiện kỹ thuật và tình hình đe dọa:

- Có exploit công khai hoặc mã khai thác tự động không?
- Lỗ hổng có nằm trong danh sách đã bị khai thác thực tế như CISA Known Exploited Vulnerabilities (KEV) không?
- EPSS hoặc nguồn threat intelligence cho thấy xác suất khai thác trong thời gian gần có tăng không?
- Kẻ tấn công cần quyền truy cập ban đầu nào?
- Có thể khai thác từ xa, qua pull request, dependency hoặc artifact đầu vào không?
- Có yêu cầu cấu hình hiếm hoặc tương tác người dùng không?
- Có dấu hiệu scan/attempt trong log của tổ chức không?

EPSS là ước lượng xác suất khai thác trong một khoảng thời gian dựa trên dữ liệu và mô hình của FIRST; nó không phải xác suất một hệ thống cụ thể của tổ chức sẽ bị xâm nhập. KEV cho biết lỗ hổng đã được ghi nhận là bị khai thác trong thực tế; sự hiện diện trong KEV là tín hiệu ưu tiên mạnh, nhưng vẫn cần kiểm tra sản phẩm, phiên bản và mức phơi lộ có liên quan.

Không có exploit công khai không đồng nghĩa không thể khai thác. Các kỹ thuật có thể đã tồn tại riêng tư hoặc chưa được quan sát. Với tài sản đặc quyền như signing service, runner quản trị hoặc secret manager, cần thận trọng khi đánh giá exploitability chưa rõ.

## 5. Reachability và exposure trong ngữ cảnh CI/CD

Một dependency có lỗ hổng chỉ tạo ra rủi ro ứng dụng khi các điều kiện triển khai và thực thi phù hợp. Tuy nhiên, không nên dựa vào một kết luận “không reachable” nếu công cụ phân tích không bao phủ đầy đủ runtime, plugin hoặc đường gọi gián tiếp.

Các câu hỏi reachability:

- Package có nằm trong artifact hoặc image thực tế không?
- Thành phần có được gọi trong runtime hay chỉ tồn tại trong build/test toolchain?
- Code path dễ bị tấn công có được sử dụng bởi chức năng đang bật không?
- Kẻ tấn công có thể kiểm soát input đi tới code path đó không?
- Thành phần có được load động, gọi qua reflection, plugin hoặc native binding không?
- Dependency có được dùng trong build script, test runner hoặc action chạy trong pipeline không?

Exposure trong pipeline có thể khác exposure của ứng dụng:

- Một package không chạy trong production nhưng lifecycle hook của nó chạy trong lúc cài dependency trên runner có secret.
- Một action CI chỉ được gọi từ pull request nhưng có token ghi repository.
- Một service nội bộ không mở Internet nhưng runner có route tới nó và nhận mã từ contributor.
- Một container image không public nhưng được deploy vào production và có quyền truy cập dữ liệu quan trọng.

Vì vậy, đánh giá reachability phải bao gồm cả thời điểm build và thời điểm runtime. Một dependency “dev-only” vẫn có thể nguy hiểm nếu script của nó thực thi trong pipeline có quyền cao.

## 6. Đánh giá criticality và blast radius của tài sản

Không phải mọi runner, registry hay repository đều có cùng giá trị. Gắn criticality cho tài sản giúp ưu tiên phù hợp với tác động nếu bị xâm phạm.

| Tài sản | Ví dụ tác động nếu bị xâm phạm | Mức chú ý |
|---|---|---|
| Signing service/HSM/KMS | Ký artifact giả hoặc lạm dụng quyền ký | Rất cao |
| Release registry/package namespace | Thay package mà nhiều consumer tin cậy | Rất cao |
| Production deployment identity | Thay đổi workload hoặc môi trường production | Rất cao |
| Shared runner có secret/quyền rộng | Đọc credential, làm nhiễm cache hoặc ảnh hưởng nhiều repository | Rất cao |
| Secret manager | Đọc thêm credential và mở rộng phạm vi tấn công | Rất cao |
| Development runner cô lập | Ảnh hưởng một project hoặc môi trường thử nghiệm | Theo phạm vi |
| Test artifact store | Phát tán file độc hại hoặc làm lộ dữ liệu thử nghiệm | Theo quyền truy cập và consumer |

Blast radius tăng khi một principal dùng chung cho nhiều repository, runner có nhiều job trust tier, cache được chia sẻ rộng hoặc registry cho phép overwrite. Một finding trên thành phần dùng chung cần được xem xét ở cấp toàn bộ consumer, không chỉ repository nơi scanner phát hiện đầu tiên.

## 7. Xem xét giai đoạn pipeline nơi finding xuất hiện

Ngữ cảnh của finding thay đổi theo vị trí:

| Giai đoạn | Ví dụ finding | Câu hỏi ưu tiên |
|---|---|---|
| Source/workflow | Secret hardcoded, workflow injection, action không pin | Mã không tin cậy có thể lấy token hoặc thay workflow không? |
| Dependency fetch/install | Package độc hại, hook cài đặt, dependency confusion | Script chạy với quyền gì và có thể truy cập secret/network nào? |
| Build/runner | Runner hardening yếu, Docker socket, quyền host rộng | Job có thể ảnh hưởng host, job khác hoặc credential không? |
| Artifact | Secret trong package, binary bị thay, SBOM sai digest | Artifact cuối có đúng nội dung đã kiểm tra không? |
| Registry/publish | Token ghi rộng, tag mutable, package overwrite | Principal nào có thể thay artifact mà consumer tin cậy? |
| Signing/provenance | Signer identity không chặt, attestation sai subject | Ai có thể ký và verifier có kiểm tra đúng digest không? |
| Deployment | Approval bypass, deploy sai digest, quyền production rộng | Artifact và environment có được xác minh trước khi triển khai không? |

Finding ở giai đoạn cuối có thể có blast radius lớn vì artifact đã gần production. Nhưng lỗi ở source/workflow hoặc dependency có thể mở đường cho nhiều giai đoạn sau. Xếp hạng cần xét cả khả năng lan truyền, không chỉ vị trí phát hiện.

## 8. Đưa ra quyết định ưu tiên bằng ma trận ngữ cảnh

Có thể dùng ma trận định tính để hỗ trợ triage. Ma trận không thay thế policy, nhưng giúp nhóm nhất quán hơn khi chưa có một mô hình định lượng được hiệu chỉnh.

| Điều kiện tổng hợp | Ưu tiên xử lý | Hành động gate gợi ý |
|---|---|---|
| Severity cao; exploit đang hoạt động hoặc có exploit tin cậy; tài sản quan trọng/phơi lộ | Khẩn cấp | Block release/deploy; mở incident hoặc hotfix; đánh giá phạm vi ảnh hưởng |
| Severity cao; reachable; có thể truy cập từ nguồn không tin cậy hoặc tác động credential | Rất cao | Block job/release liên quan; yêu cầu owner và thời hạn khắc phục ngắn |
| Severity trung bình nhưng có đường tới secret, signing, registry hoặc production identity | Cao | Block bước đặc quyền hoặc yêu cầu mitigation đã xác minh |
| Severity cao nhưng không reachable theo bằng chứng đầy đủ, thành phần không được triển khai và có cách ly hiệu quả | Có thể giảm sau review | Ghi bằng chứng, owner, điều kiện và ngày đánh giá lại; không tự động suppress |
| Severity thấp/trung bình, exposure hạn chế, không có exploit và tác động nhỏ | Theo kế hoạch | Tạo ticket, deadline theo SLA và theo dõi |
| Finding có confidence thấp hoặc có khả năng false positive | Triage xác minh | Chưa nên suppress; kiểm tra evidence và xác nhận bằng review |
| Thiếu dữ liệu về reachability, asset hoặc exploitability trên tài sản quan trọng | Thận trọng cao | Thu thập dữ liệu; giữ gate ở trạng thái block hoặc manual review theo policy |

Một quyết định giảm priority cần nêu rõ dữ kiện hỗ trợ. Ví dụ “không reachable” phải dựa trên kiến trúc, call graph, runtime configuration hoặc kiểm tra thực tế, không chỉ dựa vào việc package được đánh dấu development dependency.

## 9. Mô hình điểm rủi ro: dùng để sắp xếp, không tạo cảm giác chính xác giả

Một tổ chức có thể dùng thang điểm nội bộ để sắp xếp backlog. Nếu dùng, cần công khai các chiều đánh giá, trọng số, nguồn dữ liệu, cách xử lý dữ liệu thiếu và người chịu trách nhiệm hiệu chỉnh. Tránh cộng trực tiếp các thang đo khác bản chất như CVSS, EPSS và criticality mà không chuẩn hóa.

Một mô hình định tính có thể dùng các chiều:

- Severity: tác động kỹ thuật.
- Exploitability: khả năng và mức trưởng thành của khai thác.
- Exposure/reachability: khả năng kẻ tấn công tiếp cận.
- Asset criticality: giá trị và quyền của tài sản.
- Blast radius: phạm vi ảnh hưởng nếu bị khai thác.
- Mitigation confidence: mức độ hiệu quả và khả năng kiểm chứng của biện pháp giảm thiểu.

Có thể phân nhóm thành Critical/High/Medium/Low sau khi xem xét các chiều trên. Nếu tổ chức dùng công thức số, phải kiểm thử với dữ liệu lịch sử để tránh một chiều có trọng số quá lớn hoặc tạo kết quả bất hợp lý. Không nên tuyên bố một finding có “risk score 8.7” nếu dữ liệu đầu vào thiếu, mô hình chưa được hiệu chỉnh hoặc người đọc không thể hiểu cách tính.

Điểm số giúp sắp xếp danh sách; quyết định block, exception hoặc deploy cần theo policy và evidence cụ thể.

## 10. Áp dụng priority vào security gate

Security gate cần biến kết quả scanner thành quyết định nhất quán:

### 10.1. Block

Block khi finding vượt ngưỡng policy hoặc tạo rủi ro không thể chấp nhận cho bước tiếp theo. Ví dụ:

- Secret đang hoạt động trong source hoặc artifact.
- Dependency có exploit đang được khai thác và reachable từ input không tin cậy.
- Workflow cấp quyền ghi rộng cho job chạy pull request.
- Runner đặc quyền có thể bị mã không tin cậy truy cập.
- Artifact cuối không có provenance bắt buộc hoặc digest không khớp.
- Signing identity không hợp lệ hoặc release principal không được phép.
- Lỗ hổng/ cấu hình cho phép thay đổi production hoặc registry quan trọng ngoài policy.

Block cần chỉ rõ finding, rule, evidence, owner và hành động để mở lại. Không nên chỉ trả về “pipeline failed” mà không cho developer biết cách xử lý.

### 10.2. Warn hoặc tạo ticket

Warn phù hợp khi vấn đề cần được khắc phục nhưng chưa vượt ngưỡng block hiện tại, ví dụ finding mức thấp trong thành phần ít phơi lộ hoặc technical debt có thời hạn. Warn không được dùng để bỏ qua một vấn đề đã biết có thể làm lộ secret hoặc thay artifact tin cậy.

Ticket cần có severity, priority, exploitability, affected asset, evidence, owner, due date và trạng thái. Khi context thay đổi, phải tính lại priority.

### 10.3. Manual review

Manual review phù hợp khi:

- Scanner confidence thấp hoặc dữ liệu reachability chưa đủ.
- Có mitigation nhưng cần xác minh hoạt động.
- Finding tác động đến tài sản quan trọng nhưng không có exploit path rõ ràng.
- Cần đánh giá ảnh hưởng tới nhiều consumer hoặc môi trường.

Manual review phải có người chịu trách nhiệm và thời hạn. Không để finding ở trạng thái pending vô thời hạn trong khi pipeline tiếp tục phát hành không giới hạn.

## 11. SLA và thứ tự khắc phục

SLA nên gắn với priority và loại tài sản, không chỉ severity. Tổ chức cần tự đặt thời hạn theo khả năng vận hành và yêu cầu tuân thủ. Một ví dụ chính sách minh họa:

| Priority | Hành động | Thời hạn mục tiêu minh họa |
|---|---|---|
| P0 - Critical | Contain ngay, block phát hành liên quan, incident response | Ngay lập tức; đánh giá liên tục đến khi giảm thiểu |
| P1 - High | Giao owner, mitigation/hotfix và xác minh | Trong vài ngày làm việc theo policy |
| P2 - Medium | Lập kế hoạch sửa và theo dõi release | Trong sprint hoặc chu kỳ đã định |
| P3 - Low | Ghi backlog, xử lý cùng bảo trì định kỳ | Theo lịch bảo trì |

Các mốc thời gian chỉ là ví dụ để thiết kế SLA; không phải chuẩn bắt buộc cho mọi tổ chức. Finding có exploit đang hoạt động, secret bị lộ hoặc nguy cơ ảnh hưởng signing/deploy có thể cần xử lý ngay bất kể nhãn severity. Nếu không đạt SLA, phải escalation tới owner và risk approver; không tự động kéo dài thời hạn bằng cách đổi nhãn.

## 12. Ví dụ so sánh hai finding trong pipeline

**Trường hợp A:** Một dependency có CVSS cao xuất hiện trong công cụ phát triển, không có trong artifact production. Build chạy trong runner ephemeral không có secret; call path bị loại bỏ khỏi cấu hình build; bằng chứng runtime inventory và package scan xác nhận không được đóng gói. Finding vẫn cần được theo dõi và cập nhật khi dependency thay đổi, nhưng có thể được ưu tiên sau một lỗi đang phơi lộ release credential.

**Trường hợp B:** Một dependency có severity trung bình được cài trên runner nhận mã từ pull request. Lifecycle hook của package chạy khi install; runner có token ghi repository và network egress tới registry. Dù severity thấp hơn, khả năng lạm dụng token và thay workflow/package khiến finding này có priority cao. Gate có thể block quyền hoặc bước install cho đến khi job không còn secret/token ghi và network được giới hạn.

Hai trường hợp cho thấy priority không thể lấy trực tiếp từ một con số severity. Cần đánh giá đường thực thi và tài sản mà mã có thể tác động.

## 13. Ví dụ finding liên quan secret và quyền

Secret scanner phát hiện một token trong file cấu hình. Trước khi quyết định, xác minh:

- Token còn hoạt động không, thuộc principal nào và có scope gì?
- Token có thể ghi repository, registry, cloud resource hay đọc secret khác không?
- File đã được commit, upload thành artifact hoặc ghi vào log/cache chưa?
- Repository có public hoặc consumer không được phép truy cập không?
- Có audit log cho thấy token đã được sử dụng không?

Nếu token đang hoạt động và có quyền ghi release registry, ưu tiên containment và revoke ngay; không đợi đến chu kỳ ticket thông thường. Nếu chuỗi phát hiện là placeholder vô hiệu, có thể xác nhận false positive bằng evidence và ghi lại lý do. Không suppress chỉ dựa trên tên biến hoặc nhận xét “đây là token test”.

## 14. False positive, suppression và ngoại lệ

False positive là finding không phản ánh một vấn đề thực tế trong ngữ cảnh đã kiểm tra. Suppression là hành động loại finding khỏi một hoặc nhiều quyết định gate. Đây là quyền có rủi ro vì có thể che mất cảnh báo thật.

Một suppression hợp lệ cần:

- Finding ID và rule/scanner version.
- Repository, branch, package/version, file hoặc resource cụ thể.
- Lý do kỹ thuật có thể kiểm chứng.
- Evidence hỗ trợ: code path, cấu hình, test hoặc xác nhận token không hợp lệ.
- Người yêu cầu và người phê duyệt.
- Phạm vi áp dụng và thời hạn.
- Ngày đánh giá lại hoặc điều kiện tự hết hiệu lực.

Không dùng suppression rộng cho cả rule hoặc toàn tổ chức khi chỉ một finding được xác minh. Khi package version, code path, môi trường hoặc exposure thay đổi, phải đánh giá lại. Nếu mitigation phụ thuộc vào WAF, network rule hoặc feature flag, cần có telemetry/health check chứng minh biện pháp vẫn bật.

Exception cho phép tạm chấp nhận rủi ro đã biết. Nó cần risk owner, lý do, phạm vi, thời hạn, mitigation và approval. Exception không biến finding thành false positive và không được xóa audit trail.

## 15. Tránh đếm trùng và quản lý finding theo nguồn gốc

Một lỗ hổng có thể được nhiều scanner báo cáo: SCA, container scanner, runtime inventory và SBOM analyzer. Nếu mỗi cảnh báo thành một ticket riêng, nhóm có thể xử lý trùng lặp hoặc bỏ sót nhiều artifact bị ảnh hưởng.

Nên chuẩn hóa finding theo:

- CVE/CWE hoặc rule ID.
- Package/component và phiên bản.
- Artifact digest hoặc source revision.
- Repository, service và environment.
- Scanner, policy version và thời điểm phát hiện.
- Reachability và exploitability evidence.

Gộp finding trùng khi chúng cùng một nguyên nhân và cùng phạm vi xử lý; vẫn giữ liên kết tới mọi artifact và consumer bị ảnh hưởng. Một dependency lỗi trong nhiều image có thể có một root cause nhưng cần nhiều release action. Không gộp các finding khác nhau chỉ vì cùng CVE nếu quyền, exposure hoặc mitigation khác nhau.

## 16. Tự động cập nhật priority khi ngữ cảnh thay đổi

Priority không phải nhãn cố định trong suốt vòng đời finding. Cần tính lại khi:

- CVE được thêm vào KEV hoặc exploit công khai xuất hiện.
- EPSS hoặc threat intelligence thay đổi đáng kể.
- Service chuyển từ nội bộ sang Internet-facing.
- Dependency được đưa vào artifact production hoặc code path mới.
- Runner được cấp thêm secret, token hoặc network access.
- Registry/package namespace bắt đầu được nhiều consumer tin cậy.
- Mitigation hết hạn, bị tắt hoặc không còn telemetry chứng minh.
- Artifact được promote sang môi trường có criticality cao hơn.
- Key/signing identity hoặc provenance policy thay đổi.

Scanner và vulnerability platform nên giữ lịch sử priority, lý do thay đổi, dữ liệu đầu vào và người phê duyệt. Khi priority tăng, có thể cần mở lại gate hoặc yêu cầu đánh giá lại artifact đã phát hành.

## 17. Báo cáo và đo chất lượng của quá trình ưu tiên

Không chỉ đo số lượng finding đóng. Một quy trình ưu tiên tốt cần giúp nhóm giảm rủi ro thực tế và xử lý đúng vấn đề trước.

Các chỉ số có thể theo dõi:

- Thời gian từ phát hiện đến triage và từ triage đến mitigation.
- Số finding P0/P1 quá SLA theo asset/team.
- Tỷ lệ finding có owner, evidence và priority rationale.
- Tỷ lệ suppression/exception còn hiệu lực và quá hạn.
- Số finding bị mở lại khi exploitability hoặc exposure thay đổi.
- Tỷ lệ false positive sau review và thời gian xác minh.
- Số artifact/release bị block do digest, provenance hoặc signer mismatch.
- Tỷ lệ dependency có reachability evidence.
- Tỷ lệ finding có nhiều consumer được liên kết đúng.
- Số trường hợp đã deploy artifact bị ảnh hưởng trước khi phát hiện.

Tránh tối ưu theo mục tiêu “giảm số cảnh báo” hoặc “đóng nhiều ticket”. Điều đó có thể khuyến khích suppression rộng hoặc hạ priority. Báo cáo cần cho thấy rủi ro còn lại, tuổi của finding, phạm vi tài sản và chất lượng evidence.

## 18. Checklist ưu tiên phát hiện trong security gate

- [ ] Severity được phân biệt với priority và có giải thích.
- [ ] CVSS/vector được đọc cùng giả định; không dùng điểm số làm quyết định duy nhất.
- [ ] Exploitability, EPSS, KEV và threat intelligence được xem xét khi phù hợp.
- [ ] Reachability được đánh giá ở cả build-time và runtime.
- [ ] Exposure, asset criticality và blast radius của pipeline được ghi nhận.
- [ ] Finding trên runner, secret manager, signing service và release registry được nâng mức chú ý phù hợp.
- [ ] Thiếu dữ liệu quan trọng không tự động làm giảm priority.
- [ ] Gate có quyết định block/warn/manual review rõ và có owner.
- [ ] SLA và escalation được gắn với priority, asset và exploit context.
- [ ] False positive/suppression có evidence, scope, approver và expiry.
- [ ] Exception có risk owner, mitigation, deadline và audit record.
- [ ] Finding trùng được liên kết mà không làm mất danh sách artifact/consumer bị ảnh hưởng.
- [ ] Priority được tính lại khi threat, exposure, dependency hoặc môi trường thay đổi.
- [ ] Dashboard thể hiện rủi ro còn lại và finding quá hạn, không chỉ số lượng đã đóng.

## Kết luận

Ưu tiên phát hiện trong CI/CD cần kết hợp severity, khả năng khai thác, reachability, exposure, criticality của tài sản, blast radius và độ tin cậy của biện pháp giảm thiểu. CVSS, EPSS, KEV và kết quả scanner là tín hiệu đầu vào; chúng không tự quyết định finding nào phải block. Một vấn đề có thể cần ưu tiên cao nếu mở đường tới secret, runner, signing identity hoặc release registry, kể cả khi severity không phải mức cao nhất. Security gate cần chuyển đánh giá thành quyết định rõ ràng, có evidence, owner, SLA, exception có thời hạn và cơ chế cập nhật khi ngữ cảnh thay đổi. Nhờ vậy, nhóm xử lý trước các đường rủi ro có tác động thực tế mà vẫn giữ được tính nhất quán và khả năng kiểm toán.
