# Phân định kiểm tra tự động với quyết định chấp nhận rủi ro có trách nhiệm

Pipeline bảo mật chuỗi cung ứng có thể tự động quét dependency, mã nguồn, container image, Infrastructure as Code (IaC), secret và provenance của artifact. Các công cụ này phát hiện tín hiệu, đối chiếu policy và cung cấp bằng chứng để nhóm phát triển xử lý. Tuy nhiên, kết quả scanner không tự trả lời được một câu hỏi quản trị quan trọng: tổ chức có chấp nhận phần rủi ro còn lại để phát hành hay không?

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một golden path cần tự động hóa kiểm tra nhất quán nhưng cũng phải xác định rõ ai có thẩm quyền quyết định khi còn rủi ro. Scanner có thể phát hiện một dependency dễ bị tấn công; policy engine có thể chặn artifact theo quy tắc; nhưng việc chấp nhận rủi ro còn lại cần một người hoặc vai trò chịu trách nhiệm, có đủ ngữ cảnh, phạm vi, biện pháp giảm thiểu và thời hạn xem xét. Bài viết trình bày ranh giới này và cách đưa nó vào workflow phát hành.

## 1. Tách ba hoạt động: phát hiện, đánh giá và quyết định

Một quy trình supply chain security thường có ba hoạt động liên tiếp nhưng khác nhau:

1. **Phát hiện (detection):** công cụ thu thập bằng chứng như CVE, secret, license, malware indicator, cấu hình yếu hoặc provenance thiếu.
2. **Đánh giá (assessment):** kết hợp bằng chứng với bối cảnh của artifact, workload, môi trường, mức độ phơi lộ, khả năng khai thác và tác động nghiệp vụ để xác định mức rủi ro.
3. **Quyết định (decision):** chọn chặn phát hành, yêu cầu khắc phục, chấp nhận rủi ro có thời hạn, hoặc cho phép tiếp tục với biện pháp kiểm soát bổ sung.

Scanner thực hiện tốt phần phát hiện và cung cấp đầu vào cho đánh giá. Policy engine có thể tự động áp dụng quyết định đã được tổ chức định nghĩa trước, ví dụ chặn secret đã xác nhận trong artifact hoặc từ chối image không có provenance bắt buộc. Khi kết quả cần cân nhắc bối cảnh, trách nhiệm quyết định phải thuộc vai trò được ủy quyền.

### 1.1. Không đồng nhất điểm số với quyết định

Một vulnerability scanner có thể gán điểm CVSS cao. Điểm đó là thông tin về mức độ nghiêm trọng theo mô hình đánh giá của CVSS, không tự động phản ánh đầy đủ khả năng khai thác trong hệ thống cụ thể, phạm vi truy cập, mức phơi lộ hay biện pháp giảm thiểu đang có.

Ngược lại, một finding có điểm thấp vẫn có thể quan trọng nếu nó nằm trên đường truy cập dữ liệu nhạy cảm hoặc có exploit đang được khai thác thực tế. Vì vậy, không nên thiết kế quy tắc “CVSS dưới ngưỡng thì luôn pass” hoặc “CVSS trên ngưỡng thì luôn block” mà không xem xét loại finding, asset và môi trường.

### 1.2. Ba kết quả không được trộn lẫn

| Kết quả | Ý nghĩa | Ai hoặc hệ thống tạo ra |
|---|---|---|
| Finding | Bằng chứng về vấn đề hoặc điều kiện không phù hợp | Scanner, analyzer hoặc kiểm tra thủ công |
| Risk assessment | Nhận định về mức rủi ro trong một bối cảnh cụ thể | Policy engine, security analyst và service owner theo quy trình |
| Risk acceptance | Quyết định có trách nhiệm chấp nhận phần rủi ro còn lại trong phạm vi xác định | Risk owner hoặc approver được ủy quyền |

Một finding có thể được đánh dấu false positive sau khi có bằng chứng. Đó là kết luận về tính đúng của finding, không phải risk acceptance. Tương tự, việc policy engine trả `allow_with_exception` không có nghĩa scanner không còn phát hiện vấn đề.

## 2. Vai trò của tự động hóa trong supply chain security

Tự động hóa giúp kiểm tra mọi thay đổi theo cùng một tiêu chuẩn, giảm phụ thuộc vào trí nhớ và rút ngắn thời gian phản hồi. Nó đặc biệt hữu ích khi số lượng repository, image, dependency và lần triển khai tăng nhanh.

### 2.1. Các nhóm kiểm tra thường gặp

| Nhóm kiểm tra | Bằng chứng có thể phát hiện | Hành động tự động thường phù hợp |
|---|---|---|
| SCA/dependency scanning | CVE, dependency lỗi thời, package không được phép | Chặn dependency bị cấm; tạo finding và đề xuất nâng cấp |
| SAST | Pattern lỗi bảo mật trong source code | Chặn lỗi thuộc policy rõ; tạo finding cần review |
| Secret scanning | Credential hoặc key có khả năng bị commit | Chặn commit/artifact khi secret được xác nhận; kích hoạt quy trình revoke |
| Container/image scanning | Package OS/app có CVE, image cấu hình yếu | Chặn image vi phạm baseline hoặc vulnerability policy |
| IaC scanning | Public exposure, quyền quá rộng, encryption thiếu | Chặn cấu hình vi phạm guardrail đã định nghĩa |
| License compliance | License không được phép hoặc nghĩa vụ chưa đáp ứng | Chặn license bị cấm; chuyển review pháp lý khi cần |
| Malware/artifact analysis | Mẫu độc hại hoặc hành vi đáng ngờ | Quarantine hoặc block theo policy đã xác nhận |
| SBOM validation | Thiếu thành phần, metadata hoặc định dạng không hợp lệ | Yêu cầu tạo/cập nhật SBOM |
| Provenance/signature verification | Artifact không có nguồn gốc hoặc chữ ký hợp lệ | Chặn artifact không đáp ứng yêu cầu integrity |
| Policy-as-code | Vi phạm rule đã được chuẩn hóa | Enforce rule theo môi trường và mức rủi ro |

### 2.2. Kiểm tra tự động không phải lúc nào cũng cần người duyệt

Nếu một điều kiện rõ ràng và ít cần diễn giải, tổ chức nên tự động quyết định. Ví dụ:

- Artifact không có chữ ký bắt buộc: từ chối deploy.
- Secret value được xác nhận nằm trong image: quarantine artifact và yêu cầu xử lý secret.
- Image chạy với cấu hình cấm rõ ràng: block theo baseline.
- License nằm trong danh sách bị cấm: chặn hoặc chuyển quy trình phê duyệt pháp lý đã định nghĩa.

Đưa mọi finding vào hàng đợi phê duyệt con người sẽ tạo nút thắt, khiến người duyệt bị quá tải và làm giảm ý nghĩa của guardrail. Tự động hóa nên xử lý những quyết định đã có quy tắc rõ, còn ngoại lệ và phần rủi ro còn lại cần được đánh giá theo thẩm quyền.

### 2.3. Khi nào cần quyết định của con người?

Con người cần tham gia khi:

- Scanner không đủ ngữ cảnh để phân biệt mức độ ảnh hưởng.
- Có rủi ro còn lại nhưng chưa thể khắc phục trước thời điểm cần phát hành.
- Finding có thể là false positive và cần xác minh bằng chứng.
- Có nhiều lựa chọn giảm thiểu với tác động vận hành hoặc nghiệp vụ khác nhau.
- Việc chấp nhận rủi ro vượt quyền của service owner hoặc liên quan dữ liệu/khách hàng quan trọng.
- Có xung đột giữa yêu cầu phát hành và policy bảo mật, pháp lý hoặc tuân thủ.

## 3. Đánh giá rủi ro theo ngữ cảnh

Risk assessment phải đặt finding vào bối cảnh artifact và hệ thống sử dụng nó. Một lỗ hổng trong package có thể không reachable từ code đang chạy, nhưng vẫn có thể ảnh hưởng đến build tool hoặc plugin được thực thi trong pipeline. Một image có CVE có thể nằm trong registry nhưng chưa được deploy; mức rủi ro khi đó khác với image đang phục vụ traffic production.

### 3.1. Các chiều bối cảnh cần xem xét

- **Severity:** mức nghiêm trọng theo CVSS hoặc taxonomy phù hợp.
- **Exploitability:** khả năng khai thác, điều kiện tiên quyết và độ phức tạp.
- **Exploit activity:** exploit đã được công bố, có trong danh mục exploited vulnerabilities hoặc có tín hiệu khai thác thực tế hay chưa.
- **Reachability:** thành phần có được sử dụng hoặc đường code có thể gọi đến không.
- **Exposure:** workload public-facing, internal-only, isolated hay chỉ tồn tại trong build environment.
- **Asset criticality:** dịch vụ có ảnh hưởng đến nghiệp vụ, dữ liệu hoặc nền tảng quan trọng không.
- **Environment:** development, staging, production hoặc build pipeline.
- **Privilege and data:** quyền mà thành phần có thể đạt được và loại dữ liệu có thể truy cập.
- **Compensating controls:** network isolation, runtime policy, WAF, sandbox, least privilege hoặc giám sát bổ sung.
- **Fix availability:** bản vá đã có chưa, có tương thích không và cần bao lâu để triển khai.

### 3.2. Dùng nhiều nguồn thông tin

CVSS mô tả mức độ nghiêm trọng của lỗ hổng theo các thuộc tính kỹ thuật. EPSS có thể cung cấp ước lượng xác suất khai thác trong một khoảng thời gian dựa trên mô hình thống kê. Danh mục như CISA Known Exploited Vulnerabilities (KEV) cho biết lỗ hổng đã được ghi nhận bị khai thác trong thực tế. Những nguồn này bổ sung cho nhau, nhưng không thay thế phân tích hệ thống nội bộ.

Khi sử dụng nguồn ngoài, cần lưu thời điểm dữ liệu và phiên bản feed. Điểm hoặc trạng thái exploit có thể thay đổi; quyết định phải có snapshot bằng chứng để giải thích vì sao được đưa ra tại thời điểm đó.

### 3.3. Reachability cần được diễn giải cẩn thận

Một công cụ có thể báo dependency không được gọi trong call graph hiện tại. Điều đó có thể giảm mức ưu tiên nhưng không nhất thiết chứng minh an toàn tuyệt đối. Dynamic loading, plugin, reflection, cấu hình runtime hoặc đường thực thi hiếm có thể khiến kết luận reachability chưa đầy đủ.

Nếu dùng reachability để giảm severity, cần biết công cụ đã phân tích loại code nào, test coverage ra sao và giới hạn nào còn tồn tại. Không biến `not reachable` thành miễn trừ vĩnh viễn nếu artifact hoặc cấu hình thay đổi.

### 3.4. Ví dụ ma trận đánh giá

| Finding | Bối cảnh | Hướng xử lý có thể phù hợp |
|---|---|---|
| CVE nghiêm trọng trong package public-facing, exploit đang hoạt động | Production, reachable, có dữ liệu quan trọng | Block release hoặc triển khai containment/patch khẩn cấp; chỉ ngoại lệ theo cấp thẩm quyền cao và thời hạn rất ngắn |
| CVE trong dependency không được nạp ở runtime nhưng nằm trong build tool | Build pipeline có quyền truy cập registry và signing credential | Đánh giá rủi ro pipeline; nâng cấp hoặc cô lập build step, không chỉ dựa vào runtime reachability |
| CVE mức trung bình trong image development dùng một lần | Không có dữ liệu nhạy cảm, runtime cô lập | Có thể cho phép theo policy với deadline cập nhật; theo dõi trong backlog |
| License chưa rõ trong dependency mới | Chưa có đánh giá nghĩa vụ phân phối | Tạm dừng phát hành artifact liên quan và chuyển review pháp lý/licensing |
| Secret scanner phát hiện token thật trong source | Credential có khả năng còn hiệu lực | Block, revoke/rotate và xử lý bản sao; không dùng risk acceptance để giữ secret đã lộ |

Bảng chỉ minh họa cách suy luận. Quyết định cụ thể phải theo policy, threat model, nghĩa vụ pháp lý và thẩm quyền của tổ chức.

## 4. Phân biệt false positive, accepted risk và remediation pending

Các trạng thái này thường bị gộp nhầm khiến dashboard báo “resolved” dù vấn đề vẫn tồn tại.

| Trạng thái | Khi sử dụng | Bằng chứng cần có |
|---|---|---|
| `false_positive` | Finding không đúng hoặc không áp dụng cho artifact/đường code đã phân tích | Lý do kỹ thuật, phạm vi, người xác minh và dữ liệu scanner liên quan |
| `accepted_risk` | Finding là thật hoặc rủi ro còn tồn tại nhưng được chấp nhận trong phạm vi/thời hạn | Risk assessment, owner, approver, rationale, controls và expiry |
| `remediation_pending` | Đã xác định cần khắc phục nhưng chưa hoàn tất | Ticket, owner, deadline và kế hoạch xử lý |
| `mitigated` | Biện pháp giảm thiểu đã được áp dụng và kiểm chứng | Bằng chứng control, phạm vi và thời điểm xác minh |
| `remediated` | Nguyên nhân/finding đã được xử lý và kiểm tra lại không còn áp dụng | Scan/test mới, artifact digest và kết quả xác minh |
| `risk_rejected` | Yêu cầu chấp nhận rủi ro bị từ chối | Approver, lý do và hành động tiếp theo |

### 4.1. False positive không phải ngoại lệ phát hành

Nếu scanner nhầm một file fixture với credential thật, nhóm có thể xác minh đó là dữ liệu giả và ghi nhận false positive theo rule hẹp. Không nên tạo một exception rộng cho toàn repository hoặc tắt secret scanning vì một finding sai.

### 4.2. Accepted risk không xóa finding

Finding vẫn cần được lưu và liên kết với exception. Dashboard có thể hiển thị trạng thái “được chấp nhận có thời hạn”, nhưng không nên biến nó thành “không có vấn đề”. Khi exception hết hạn, finding quay lại trạng thái cần quyết định nếu chưa được khắc phục.

### 4.3. Remediation pending không đồng nghĩa được phép deploy

Việc tạo ticket hoặc đặt deadline không tự cấp quyền phát hành. Policy có thể cho phép một số finding ở trạng thái remediation pending trong môi trường nhất định, nhưng điều đó phải là quy tắc đã được phê duyệt, có điều kiện và thời hạn rõ.

## 5. Xác định risk owner và thẩm quyền chấp nhận

Risk acceptance là quyết định quản trị: một người hoặc vai trò chịu trách nhiệm chấp nhận hậu quả tiềm tàng trong một phạm vi xác định. Người tạo finding hoặc người cần phát hành gấp không mặc nhiên có quyền tự chấp nhận.

### 5.1. Các vai trò thường gặp

| Vai trò | Trách nhiệm |
|---|---|
| Developer/Service team | Hiểu ứng dụng, cung cấp context, đề xuất remediation hoặc compensating controls |
| Service owner | Chịu trách nhiệm rủi ro vận hành và tác động của dịch vụ trong phạm vi được ủy quyền |
| Security reviewer | Đánh giá threat, mức rủi ro, control và tính hợp lệ của đề xuất |
| Risk owner | Chịu trách nhiệm chấp nhận phần rủi ro còn lại theo thẩm quyền |
| Compliance/legal owner | Đánh giá nghĩa vụ pháp lý, license, dữ liệu hoặc yêu cầu tuân thủ khi liên quan |
| Platform owner | Bảo đảm policy engine, evidence và exception workflow hoạt động đúng |
| Approver cấp cao | Phê duyệt rủi ro vượt ngưỡng hoặc liên quan hệ thống/dữ liệu trọng yếu |

Một người có thể giữ nhiều vai trò ở tổ chức nhỏ, nhưng cần tránh xung đột lợi ích. Người đề xuất ngoại lệ không nên tự phê duyệt ngoại lệ có tác động cao nếu policy yêu cầu độc lập.

### 5.2. Ma trận thẩm quyền

Tổ chức nên định nghĩa ma trận dựa trên criticality, environment và mức rủi ro. Ví dụ:

| Phạm vi | Người có thể quyết định | Điều kiện tham khảo |
|---|---|---|
| Development, rủi ro thấp | Service owner | Có deadline và không chứa dữ liệu nhạy cảm |
| Staging, rủi ro trung bình | Service owner + security reviewer | Có kiểm soát bổ sung và kế hoạch khắc phục |
| Production, rủi ro cao | Business/service risk owner + security approver | Có lý do, tác động, compensating controls và expiry ngắn |
| Rủi ro nghiêm trọng hoặc nghĩa vụ pháp lý | Cấp thẩm quyền được chỉ định, có thể gồm security/compliance/legal leadership | Không được tự động override bằng pipeline |

Đây là ví dụ cấu trúc. Tổ chức cần định nghĩa vai trò và ngưỡng cụ thể trong governance policy của mình.

### 5.3. Người chịu trách nhiệm phải hiểu điều gì đang được chấp nhận

Approver cần thấy finding gốc, asset bị ảnh hưởng, môi trường, khả năng khai thác, tác động, control hiện có, phương án thay thế, thời hạn và hậu quả nếu xảy ra sự cố. Một nút “Approve” kèm điểm CVSS không cung cấp đủ cơ sở để quyết định có trách nhiệm.

## 6. Hồ sơ risk acceptance phải có cấu trúc

Một exception có giá trị khi người khác có thể đọc lại và hiểu quyết định đã được đưa ra trên cơ sở nào. Hồ sơ cần liên kết finding cụ thể với artifact, service và thời hạn.

### 6.1. Trường thông tin bắt buộc

- Finding ID và nguồn scanner.
- Package/component, version và artifact digest hoặc commit.
- Service, environment và asset criticality.
- Mô tả rủi ro, exploitability và impact.
- Lý do chưa thể remediation ngay.
- Phương án remediation và deadline.
- Compensating controls đang áp dụng.
- Risk owner và approver.
- Phạm vi exception: service, artifact, version, environment và rule.
- Ngày bắt đầu, ngày hết hạn và điều kiện revoke sớm.
- Liên kết evidence, ticket, incident hoặc change record.
- Trạng thái review và lịch sử gia hạn.

### 6.2. Ví dụ exception record

```yaml
apiVersion: security.platform.example.io/v1
kind: RiskAcceptance
metadata:
  id: risk-2026-0184
  serviceId: orders-api
  environment: staging
spec:
  finding:
    source: dependency-scanner
    findingId: VULN-4821
    component: example-library
    version: "4.2.1"
    artifactDigest: "sha256:ab12...ef90"
    severity: high
  assessment:
    exploitability: limited
    reachability: not-observed-in-current-build
    impact: "Có thể ảnh hưởng bước xử lý dữ liệu đầu vào nếu đường gọi được kích hoạt"
    rationale: "Bản vá đang được kiểm tra tương thích; staging được cô lập và không dùng dữ liệu production"
  controls:
    - "Không public endpoint staging"
    - "Giới hạn quyền workload và outbound network"
    - "Theo dõi request pattern liên quan"
  decision:
    status: accepted
    riskOwner: team-order-service-owner
    approvedBy: security-reviewer
    approvedAt: "2026-12-01T08:00:00Z"
    expiresAt: "2026-12-08T08:00:00Z"
  remediation:
    ticket: SEC-4821
    owner: team-order-platform
    dueDate: "2026-12-07"
```

Ví dụ chỉ minh họa cấu trúc và dữ liệu giả định. `not-observed-in-current-build` không phải bằng chứng tuyệt đối rằng dependency không thể được gọi; cần lưu giới hạn của reachability analysis.

### 6.3. Phạm vi exception phải hẹp

Không chấp nhận “bỏ qua mọi CVE của service này trong 30 ngày”. Exception nên gắn với finding ID, package/version, artifact hoặc rule cụ thể. Nếu package nâng version hoặc artifact digest thay đổi, hệ thống phải đánh giá exception còn áp dụng hay không.

### 6.4. Expiry và revalidation

Exception cần thời hạn. Khi hết hạn, hệ thống phải yêu cầu đánh giá lại hoặc chặn phát hành theo policy; không tự động gia hạn vì ticket chưa đóng. Nếu exploit intelligence thay đổi, có bản vá mới hoặc workload chuyển sang production, exception cần được xem xét sớm.

## 7. Compensating controls và kế hoạch remediation

Chấp nhận rủi ro không nên là hành động đơn độc. Nếu chưa thể loại bỏ finding, cần giảm khả năng khai thác hoặc tác động trong thời gian ngoại lệ.

### 7.1. Ví dụ compensating controls

- Giới hạn network exposure hoặc chỉ cho phép nguồn tin cậy.
- Giảm quyền workload/service account theo least privilege.
- Cô lập build job hoặc dependency trong sandbox.
- Bật runtime detection và tăng giám sát cho hành vi liên quan.
- Tắt feature hoặc code path dễ bị ảnh hưởng nếu có thể làm an toàn.
- Áp dụng WAF/rule bảo vệ ở lớp phù hợp, có test để tránh false confidence.
- Giới hạn dữ liệu, tenant hoặc environment được truy cập.
- Tăng tần suất review và kiểm tra artifact mới.

Control phải liên quan trực tiếp đến đường rủi ro. Ví dụ, WAF có thể giảm một số request khai thác qua HTTP nhưng không giải quyết lỗ hổng trong build plugin hoặc code signing process.

### 7.2. Kế hoạch remediation có owner

Mỗi exception nên có ticket hoặc action item với owner, due date và tiêu chí hoàn tất. “Sẽ nâng cấp sau” không phải kế hoạch đủ rõ. Kế hoạch có thể gồm nâng version, thay package, rebuild image, sửa code, thay pipeline tool hoặc loại bỏ component.

### 7.3. Kiểm chứng compensating controls

Không chỉ ghi rằng network policy đã bật. Cần có bằng chứng như policy ID, test result, configuration revision hoặc runtime observation. Control có thể bị thay đổi bởi một deployment khác; do đó cần kiểm tra trạng thái còn hiệu lực trong thời gian exception.

### 7.4. Không dùng risk acceptance cho hành vi bị cấm

Một số điều kiện có thể bị policy, pháp luật hoặc hợp đồng cấm tuyệt đối, ví dụ secret đã xác nhận bị lộ, artifact có dấu hiệu malware đáng tin cậy hoặc thiếu kiểm soát bắt buộc. Không nên biến mọi hard gate thành ngoại lệ tùy ý. Nếu tổ chức có quy trình break-glass cho tình huống đặc biệt, quy trình đó cần thẩm quyền cao hơn và không được làm mất nghĩa vụ xử lý nền tảng.

## 8. Thiết kế policy gate theo mức độ và môi trường

Policy gate chuyển kết quả kiểm tra thành hành động nhất quán. Một policy tốt phân biệt hard fail, review required, allow with time-bound exception và informational finding.

### 8.1. Các hành động policy

| Hành động | Ý nghĩa | Ví dụ |
|---|---|---|
| `block` | Không cho tiếp tục workflow | Artifact có secret thật hoặc thiếu signature bắt buộc |
| `require_remediation` | Phải khắc phục trước khi qua gate | Finding thuộc ngưỡng không được chấp nhận |
| `require_review` | Cần người có thẩm quyền đánh giá | License chưa rõ hoặc rủi ro phụ thuộc bối cảnh |
| `allow_with_exception` | Cho phép trong phạm vi và thời hạn đã duyệt | Vulnerability có control bổ sung và kế hoạch vá |
| `allow` | Đáp ứng policy hiện hành | Không có finding vi phạm rule bắt buộc |
| `inform` | Ghi nhận và theo dõi | Dependency update được khuyến nghị |

### 8.2. Khác biệt theo môi trường

Development có thể cho phép một số finding để hỗ trợ thử nghiệm, nhưng không được mặc định rằng mọi thứ sẽ được phép vào production. Staging cần phản ánh policy production đủ gần để phát hiện vấn đề trước release. Production thường có yêu cầu chặt hơn về provenance, artifact integrity, critical vulnerability và approval.

Policy phải tránh lỗ hổng kiểu “scan pass ở dev nên deploy được production” nếu môi trường đích có tiêu chuẩn cao hơn. Khi promote, đánh giá lại artifact theo policy và context của môi trường đích.

### 8.3. Hard gate và review gate

Hard gate nên dành cho điều kiện rõ ràng, có bằng chứng đủ tin cậy và không được phép override bởi vai trò thông thường. Review gate dành cho tình huống cần diễn giải, nhưng phải có SLA xử lý để không biến thành hàng đợi không giới hạn.

### 8.4. Policy-as-code minh họa

```yaml
policy:
  id: production-artifact-gate
  version: 3
  target:
    environment: production
  checks:
    provenance:
      required: true
      onFailure: block
    confirmedSecret:
      onFinding: block
    criticalVulnerability:
      onFinding: require_remediation
    highVulnerability:
      onFinding: require_review
      exceptionAllowed: true
      maxExceptionDays: 7
    license:
      prohibitedLicenses: ["License-X"]
      onFinding: require_review
  exception:
    mustHaveRiskOwner: true
    mustHaveExpiry: true
    mustHaveRemediationTicket: true
    requireSecurityApproval: true
```

Đây là policy minh họa, không phải cấu hình của một engine cụ thể. Giá trị ngưỡng, loại finding và quyền exception phải được thống nhất với security, service owner và compliance.

## 9. Workflow từ scan đến quyết định phát hành

Một workflow tốt giữ bằng chứng từ lúc build đến lúc deploy và bảo đảm ngoại lệ gắn với đúng artifact.

```mermaid
flowchart TD
    A[Source change] --> B[Build immutable artifact]
    B --> C[Generate SBOM and provenance]
    C --> D[Run security and compliance checks]
    D --> E[Normalize and correlate findings]
    E --> F[Assess context and policy]
    F --> G{Policy outcome}
    G -->|Block/remediate| H[Stop promotion and create remediation work]
    G -->|Review required| I[Risk review with evidence]
    I --> J{Authorized decision?}
    J -->|Reject| H
    J -->|Accept with scope and expiry| K[Record risk acceptance and controls]
    G -->|Allow| L[Promote artifact]
    K --> L
    L --> M[Re-evaluate at target environment]
    M --> N[Deploy and monitor]
    N --> O[Track exception expiry and remediation]
```

### 9.1. Build và tạo bằng chứng

CI tạo artifact bất biến, SBOM và provenance liên kết với source revision, builder và build process. Scanner chạy trên đúng artifact sẽ được promote, không chỉ trên source tree trước build.

### 9.2. Chuẩn hóa findings

Nhiều scanner có thể báo cùng một CVE hoặc cùng một dependency. Cần chuẩn hóa finding ID, package identity, version, artifact digest, severity, source và timestamp để tránh tạo nhiều request risk acceptance trùng lặp.

### 9.3. Assessment và policy evaluation

Policy engine kết hợp finding với service metadata, criticality, environment, exposure, exploit intelligence và exception còn hiệu lực. Kết quả phải giải thích được rule nào được áp dụng và bằng chứng nào được dùng.

### 9.4. Human review

Nếu cần chấp nhận rủi ro, IDP tạo review request chứa finding, assessment, controls, remediation plan, owner và expiry. Approver xem xét, yêu cầu bổ sung bằng chứng, chấp nhận hoặc từ chối. Mọi quyết định đều được audit.

### 9.5. Re-evaluate khi artifact hoặc môi trường thay đổi

Exception không tự động chuyển sang artifact khác. Khi digest, dependency version, base image, service criticality hoặc target environment thay đổi, policy engine cần đánh giá lại applicability. Một exception staging không mặc nhiên áp dụng cho production.

## 10. Gắn quyết định với SBOM, provenance và artifact identity

Supply chain evidence cần gắn với đúng đối tượng. Nếu risk acceptance chỉ tham chiếu repository name, có thể vô tình cho phép nhiều artifact hoặc version chưa được đánh giá.

### 10.1. Artifact identity

Nên liên kết quyết định với:

- Artifact digest bất biến.
- Repository và source revision.
- Builder/workflow identity.
- SBOM reference và digest.
- Provenance/attestation reference.
- Package URL (PURL) hoặc định danh component phù hợp.
- Scanner run ID, policy version và timestamp.

### 10.2. SBOM là bằng chứng thành phần, không phải kết luận an toàn

SBOM giúp biết artifact chứa những package nào và hỗ trợ đối chiếu khi có vulnerability mới. Nó không chứng minh mọi dependency an toàn, không tự xác định exploitability và không thay thế scan hoặc risk assessment.

### 10.3. Provenance và chữ ký

Provenance cho biết artifact được tạo từ source/builder/process nào theo một attestation format. Chữ ký giúp xác minh tính toàn vẹn và nguồn phát hành. Một artifact có chữ ký hợp lệ vẫn có thể chứa vulnerability; một artifact không có finding scanner cũng không đáng tin nếu không xác minh được nguồn gốc theo policy.

### 10.4. Exception không được làm yếu provenance gate

Risk acceptance cho một vulnerability không nên tự động cho phép artifact không có chữ ký hoặc không rõ nguồn gốc. Đây là các loại rủi ro khác nhau và cần policy riêng. Chỉ approver có thẩm quyền cho từng loại gate mới có thể quyết định ngoại lệ nếu tổ chức cho phép.

## 11. Quản lý exception theo vòng đời

Exception là một tài nguyên quản trị có lifecycle, không phải nhãn tự do trong ticket.

### 11.1. Các trạng thái exception

| Trạng thái | Ý nghĩa |
|---|---|
| `draft` | Đang chuẩn bị hồ sơ |
| `submitted` | Đã gửi xin quyết định |
| `under_review` | Đang được đánh giá |
| `approved` | Được chấp nhận trong phạm vi và thời hạn cụ thể |
| `rejected` | Không được chấp nhận |
| `expired` | Đã quá hạn |
| `revoked` | Bị thu hồi trước thời hạn |
| `superseded` | Được thay thế bởi quyết định hoặc finding version mới |
| `closed` | Rủi ro đã được xử lý hoặc exception kết thúc |

### 11.2. Trigger review sớm

Exception cần được đánh giá lại khi:

- Có exploit mới hoặc finding được đưa vào KEV.
- Có bản vá hoặc workaround an toàn.
- Service chuyển sang production hoặc tăng criticality.
- Artifact digest/package version thay đổi.
- Compensating control không còn hoạt động.
- Risk owner hoặc service owner thay đổi.
- Incident mới cho thấy tác động lớn hơn dự kiến.

### 11.3. Gia hạn không được tự động

Gia hạn phải có lý do cập nhật, trạng thái remediation, control còn hiệu lực và phê duyệt theo cùng hoặc cao hơn cấp ban đầu. Nếu chỉ bấm “renew” vì deadline đến gần, quy trình không còn là risk acceptance có trách nhiệm.

### 11.4. Revocation

Risk acceptance có thể bị thu hồi khi điều kiện đã thay đổi hoặc bằng chứng mới làm tăng rủi ro. Policy engine cần có cách vô hiệu exception và chặn promotion tiếp theo. Nếu artifact đã chạy production, cần incident/change workflow để xử lý deployment hiện tại theo mức độ ảnh hưởng.

## 12. API và dữ liệu cho risk decision trong IDP

IDP có thể cung cấp một giao diện thống nhất để tạo, xem và phê duyệt exception. API phải kiểm tra quyền phía server; không tin các trường `approvedBy` hoặc `riskOwner` do client tự gửi.

### 12.1. Request contract

Một request có thể gồm:

- Finding ID, scanner run và artifact digest.
- Service/environment và component/version.
- Assessment cùng nguồn bằng chứng.
- Rationale và phương án remediation.
- Compensating controls và cách xác minh.
- Risk owner, approver route và expiry đề xuất.
- Ticket/incident/change reference.

### 12.2. API minh họa

```http
POST /api/v1/risk-acceptances
Idempotency-Key: 6c1a9a10-8a21-4f0e-8f12-3b6c2e5a71d0
Content-Type: application/json
```

```json
{
  "findingId": "VULN-4821",
  "artifactDigest": "sha256:ab12...ef90",
  "serviceId": "orders-api",
  "environment": "staging",
  "rationale": "Bản vá đang được kiểm tra tương thích",
  "compensatingControls": [
    "staging-is-not-public",
    "workload-egress-restricted"
  ],
  "remediationTicket": "SEC-4821",
  "requestedExpiry": "2026-12-08T08:00:00Z"
}
```

Server trả về request ID và trạng thái `submitted` hoặc `under_review`. Việc gửi request không đồng nghĩa đã được chấp nhận.

### 12.3. Approval contract

Approver phải xác thực bằng identity phù hợp và có entitlement cho loại rủi ro, service và environment đó. Server lưu actor thực tế, thời điểm, policy version, decision, rationale và expiry. Nếu yêu cầu dual control, người đề xuất không được tự approve.

### 12.4. Idempotency và concurrency

Retry cùng request không được tạo nhiều exception. Nếu hai approver cập nhật cùng một request, dùng version/precondition để tránh ghi đè quyết định. Exception đã approve không được sửa âm thầm; thay đổi scope hoặc expiry cần tạo revision và approval mới.

### 12.5. Audit trail

Audit ghi:

- Ai tạo request và từ finding/artifact nào.
- Ai đánh giá, ai phê duyệt hoặc từ chối.
- Bằng chứng và policy version tại thời điểm quyết định.
- Scope, controls, expiry và remediation ticket.
- Mọi thay đổi, gia hạn, revoke và trạng thái áp dụng tại gate.

Không chỉ lưu trạng thái cuối. Cần giữ lịch sử để giải thích quyết định sau incident hoặc audit.

## 13. Bảo vệ khỏi exception bị lạm dụng

Một quy trình exception có thể trở thành đường vòng nếu dễ tạo, phạm vi rộng hoặc không hết hạn. Cần áp dụng guardrail cho chính quy trình chấp nhận rủi ro.

### 13.1. Nguyên tắc kiểm soát

- Deny by default khi thiếu finding ID, artifact identity, owner hoặc expiry.
- Không cho phép wildcard exception rộng cho mọi repository/package.
- Tách quyền đề xuất, review và approve theo risk tier.
- Giới hạn thời hạn tối đa và số lần gia hạn.
- Yêu cầu remediation ticket và owner cụ thể.
- Kiểm tra compensating controls còn hiệu lực.
- Re-evaluate khi artifact hoặc environment thay đổi.
- Tạo alert trước expiry và khi exception bị áp dụng ngoài scope.
- Giữ nguyên hard gates không được phép override theo policy.

### 13.2. Không dùng exception để bỏ qua finding mới

Một exception cho `example-library@4.2.1` không nên tự động cho phép `example-library@5.0.0` hoặc một package khác. Exception cho một CVE cũng không bao phủ CVE mới trong cùng package.

### 13.3. Không biến approval thành thao tác hình thức

Nếu approver chỉ nhìn thấy điểm severity và nút approve, họ không thể chịu trách nhiệm thực chất. Giao diện cần nêu rủi ro, tác động, controls, phương án thay thế và thời hạn. Có thể yêu cầu approver xác nhận họ hiểu phạm vi và hậu quả.

### 13.4. Giám sát hành vi exception

Theo dõi service có nhiều exception, team thường xuyên gia hạn, loại scanner có false positive cao hoặc policy gate bị bypass nhiều lần. Những xu hướng này có thể cho thấy cần cải thiện tool, template, dependency management hoặc quy trình phát hành.

## 14. Xử lý false positive và chất lượng scanner

Scanner có thể tạo false positive, duplicate hoặc finding không đủ ngữ cảnh. Nếu không quản lý chất lượng, nhóm phát triển mất niềm tin và có xu hướng yêu cầu ngoại lệ cho cả finding đúng.

### 14.1. Quy trình xác minh false positive

1. Kiểm tra raw evidence và rule/scanner version.
2. Xác định artifact, file, package hoặc code path cụ thể.
3. Tái hiện hoặc kiểm tra bằng nguồn độc lập khi phù hợp.
4. Ghi rõ lý do finding không áp dụng.
5. Giới hạn suppression theo rule, path, component hoặc artifact cần thiết.
6. Đặt review date nếu suppression phụ thuộc cấu hình có thể thay đổi.

### 14.2. Suppression phải có phạm vi

Không nên tắt toàn bộ rule chỉ vì một finding sai. Suppression cần lưu owner, lý do, phạm vi và expiry/review date. Khi source hoặc dependency thay đổi, cần đánh giá suppression còn hợp lệ hay không.

### 14.3. Theo dõi scanner quality

Đo false-positive rate, duplicate rate, finding reopen rate, thời gian triage và tỷ lệ finding có evidence đầy đủ. Nếu một scanner liên tục tạo finding không thể hành động, cần cải thiện cấu hình hoặc quy trình tích hợp.

## 15. Ví dụ end-to-end: dependency có vulnerability chưa thể vá ngay

Giả sử `orders-api` dùng `example-library@4.2.1`. Scanner phát hiện vulnerability mức cao. Bản vá đã có nhưng cần kiểm tra tương thích với một integration quan trọng. Artifact đang được đề xuất cho staging.

### 15.1. Tự động phát hiện và đánh giá

CI tạo artifact, SBOM và provenance. Dependency scanner báo finding với package/version, CVE, severity và advisory reference. Policy engine liên kết finding với digest, service catalog, environment và asset criticality.

Security reviewer xác minh:

- Dependency có nằm trong artifact thực tế không.
- Đường code liên quan có thể được gọi không và giới hạn của phân tích reachability.
- Có exploit activity hoặc advisory mới không.
- Staging có public exposure hoặc dữ liệu production không.
- Compensating controls nào đang có.
- Bản vá có khả năng triển khai trong thời gian ngắn không.

### 15.2. Quyết định theo môi trường

Nếu policy cho phép, service owner có thể đề xuất exception staging có thời hạn ngắn. Production promotion vẫn phải được đánh giá lại và có thể bị block nếu điều kiện rủi ro hoặc thẩm quyền khác.

### 15.3. Ghi exception

Request liên kết `VULN-4821`, artifact digest, package version, rationale, controls, ticket và expiry. Security reviewer đánh giá; risk owner có thẩm quyền phê duyệt. Exception không thay đổi kết quả scanner và không xóa finding.

### 15.4. Áp dụng tại gate

Khi staging promotion diễn ra, policy engine kiểm tra exception còn hiệu lực và artifact digest khớp. Nếu artifact được rebuild với digest khác, hệ thống cần xác minh SBOM và finding mới; không tự động áp dụng exception cũ nếu applicability không chứng minh được.

### 15.5. Khắc phục và đóng exception

Nhóm nâng dependency, chạy test và build artifact mới. Scanner xác nhận finding đã được xử lý trên digest mới. Sau khi bằng chứng đạt, exception được đóng và dashboard ghi nhận remediation. Artifact cũ vẫn giữ lịch sử quyết định để phục vụ audit.

## 16. Đo lường chất lượng quyết định rủi ro

Chỉ số tốt cần đo cả hiệu quả kiểm tra tự động và chất lượng governance. Mục tiêu không phải làm số exception bằng không bằng cách che finding, cũng không phải giảm thời gian phát hành bằng cách hạ thấp policy.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Detection coverage | Tỷ lệ artifact có SBOM, scan và provenance theo yêu cầu | Đánh giá độ bao phủ kiểm tra |
| Finding quality | False-positive rate, duplicate rate và reopen rate | Đánh giá độ tin cậy của scanner |
| Triage efficiency | Thời gian từ finding đến assessment | Đánh giá chất lượng context và quy trình |
| Decision latency | Thời gian từ request đến quyết định có thẩm quyền | Phát hiện nút thắt approval |
| Exception hygiene | Exception quá hạn, gia hạn lặp và scope quá rộng | Đánh giá kỷ luật quản trị |
| Remediation performance | Tỷ lệ finding được khắc phục trước deadline | Đánh giá khả năng xử lý gốc |
| Policy effectiveness | Tỷ lệ block đúng, bypass và incident liên quan gate | Đánh giá policy có phù hợp không |
| Risk exposure | Thời gian finding thật còn mở trong production | Theo dõi mức phơi lộ |
| Control effectiveness | Tỷ lệ compensating controls được xác minh | Đánh giá hiệu lực giảm thiểu |
| Audit completeness | Tỷ lệ decision có owner, approver, evidence và expiry | Đánh giá khả năng truy vết |

### 16.1. Phân tích theo service và loại finding

Một team có nhiều exception có thể đang dùng dependency cũ, thiếu năng lực nâng cấp hoặc có pipeline scanner chất lượng thấp. Cần phân tích theo package, base image, template và loại finding để cải thiện golden path thay vì chỉ nhắc team tuân thủ.

### 16.2. Đo risk exposure thay vì chỉ đếm CVE

Số finding không phản ánh đầy đủ rủi ro. Có thể theo dõi thời gian từ phát hiện đến remediation, số ngày exception còn hiệu lực, số artifact production bị ảnh hưởng và mức criticality của service. Những chỉ số này giúp ưu tiên công việc theo tác động.

## 17. Những sai lầm thường gặp

- **Dùng CVSS làm quyết định duy nhất:** bỏ qua exploitability, exposure và asset context. Kết hợp nhiều nguồn bằng chứng.
- **Coi scanner pass là bảo đảm an toàn:** scanner có giới hạn coverage và false negative. Kết hợp kiểm soát supply chain khác và threat modeling.
- **Để developer tự approve risk của service mình:** có thể tạo xung đột lợi ích. Xác định risk owner và thẩm quyền độc lập theo mức độ.
- **Dùng accepted risk để che finding:** mất khả năng theo dõi vấn đề còn tồn tại. Giữ finding và liên kết exception.
- **Exception không có expiry:** rủi ro tạm thời trở thành vĩnh viễn. Bắt buộc thời hạn và revalidation.
- **Exception áp dụng cho cả repository hoặc package:** phạm vi quá rộng. Gắn với finding, version, digest và environment.
- **Không có compensating controls:** chấp nhận rủi ro mà không giảm khả năng xảy ra/tác động. Yêu cầu control có thể kiểm chứng.
- **Tạo ticket được xem như đã remediation:** công việc chưa hoàn tất. Theo dõi đến khi scan lại xác nhận.
- **Tự động cho phép mọi finding có ticket:** ticket không phải bằng chứng chấp nhận rủi ro. Dùng policy và approver có thẩm quyền.
- **Không re-evaluate khi promote:** exception staging có thể lọt vào production. Đánh giá lại ở target environment.
- **Gia hạn tự động:** không xem xét exploit intelligence và control mới. Yêu cầu review mới.
- **Không lưu policy/evidence version:** không giải thích được quyết định cũ. Lưu snapshot và audit trail.
- **Tắt scanner vì false positive:** làm mất coverage. Sửa rule hoặc suppression có phạm vi.

## 18. Checklist phân định kiểm tra tự động và quyết định chấp nhận rủi ro

Trước khi công bố security gate trong golden path, hãy xác nhận:

- [ ] Mỗi loại kiểm tra có mục tiêu, coverage và giới hạn được mô tả.
- [ ] Finding được liên kết với artifact digest, source revision, component và scanner run.
- [ ] Policy phân biệt hard block, remediation, review, exception và informational result.
- [ ] Risk assessment dùng context như exploitability, reachability, exposure, criticality và environment.
- [ ] Nguồn intelligence có timestamp/version và được ghi vào evidence.
- [ ] False positive, accepted risk và remediation pending có trạng thái riêng.
- [ ] Risk owner và approver được xác định theo thẩm quyền.
- [ ] Người đề xuất không tự phê duyệt khi policy yêu cầu separation of duties.
- [ ] Exception có rationale, scope, artifact identity, controls, remediation ticket và expiry.
- [ ] Compensating controls có bằng chứng và được theo dõi trong thời hạn exception.
- [ ] Hard gates không được override tùy ý bằng risk acceptance thông thường.
- [ ] Exception được re-evaluate khi artifact, environment, exploit intelligence hoặc control thay đổi.
- [ ] Promotion sang production thực hiện policy evaluation lại.
- [ ] API kiểm tra authorization phía server, idempotency và audit.
- [ ] Expiry, revoke, renewal và remediation được theo dõi bằng workflow.
- [ ] Dashboard phân biệt finding còn mở với finding được chấp nhận có thời hạn.
- [ ] Metrics đo detection coverage, decision latency, exception hygiene và remediation.
- [ ] Có review định kỳ để cải thiện scanner, policy, template và quy trình phát hành.

Phân định kiểm tra tự động với quyết định chấp nhận rủi ro có trách nhiệm giúp supply chain security vừa nhất quán vừa có thể giải trình. Scanner cung cấp bằng chứng; policy engine áp dụng những quy tắc đã được xác định; người có thẩm quyền đánh giá và chịu trách nhiệm cho phần rủi ro còn lại trong phạm vi, thời hạn và điều kiện rõ ràng. Khi IDP gắn quyết định với artifact bất biến, service owner, compensating controls, remediation plan và audit trail, ngoại lệ trở thành một cơ chế quản trị có thể theo dõi thay vì đường vòng để bỏ qua bảo mật.
