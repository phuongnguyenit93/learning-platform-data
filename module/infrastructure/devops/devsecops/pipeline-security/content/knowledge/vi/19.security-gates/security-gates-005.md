# Xử lý dương tính giả bằng bằng chứng và người chịu trách nhiệm

Security scanner có thể báo một finding không phản ánh rủi ro thực tế trong ngữ cảnh đang kiểm tra. Ví dụ, SAST nhận diện một đường gọi nguy hiểm nhưng input không thể đến được; SCA ghép nhầm package do tên tương tự; secret scanner phát hiện chuỗi mẫu không phải credential; hoặc IaC scanner không nhận ra một kiểm soát được áp dụng ở lớp nền tảng. Nếu nhóm đóng finding chỉ bằng nhận xét “false positive”, vấn đề có thể bị che khuất và không ai chịu trách nhiệm khi code, cấu hình hoặc môi trường thay đổi. Nếu mọi finding đều bị giữ nguyên như lỗi thật, pipeline tạo quá nhiều nhiễu và developer dần bỏ qua security gate.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, dương tính giả phải được xác minh bằng bằng chứng cụ thể, có phạm vi rõ và có người chịu trách nhiệm. Cần phân biệt finding thực sự không áp dụng với rủi ro đã được giảm thiểu, finding trùng lặp, dữ liệu scanner sai và trường hợp chưa đủ thông tin. Suppression chỉ nên áp dụng cho finding đã được xác minh trong phạm vi xác định; exception là quyết định chấp nhận rủi ro còn tồn tại và cần risk owner cùng thời hạn. Mọi quyết định phải có lý do, bằng chứng, approver, ngày hết hạn hoặc điều kiện đánh giá lại và audit trail.

## 1. Dương tính giả là gì và không phải là gì?

Dương tính giả (false positive) xảy ra khi công cụ báo một vấn đề nhưng bằng chứng cho thấy điều kiện phát hiện không đúng hoặc không áp dụng cho đối tượng cụ thể. Chẳng hạn, scanner nhận diện một chuỗi giống token nhưng chuỗi đó là placeholder vô hiệu được dùng trong tài liệu mẫu.

Cần phân biệt bốn trường hợp:

| Trường hợp | Ý nghĩa | Cách xử lý |
|---|---|---|
| False positive đã xác minh | Rule nhận diện sai hoặc điều kiện phát hiện không tồn tại | Suppress có phạm vi, bằng chứng và owner |
| Finding không reachable/không áp dụng trong cấu hình hiện tại | Thành phần hoặc đường mã tồn tại nhưng không thể tác động theo bằng chứng hiện có | Đánh giá rủi ro, ghi điều kiện và ngày xem xét lại; không mặc định xóa cảnh báo vĩnh viễn |
| Rủi ro thật đã được giảm thiểu | Vấn đề vẫn tồn tại nhưng có biện pháp kiểm soát được xác minh | Ghi mitigation/exception; tiếp tục theo dõi hiệu lực |
| Chưa đủ thông tin hoặc scanner thiếu độ chính xác | Chưa thể kết luận finding đúng hay sai | Giữ trạng thái triage/manual review; thu thập thêm bằng chứng |

Một finding không có exploit công khai không tự động là false positive. Một dependency không được dùng ở runtime vẫn có thể chạy script trong lúc build. Một secret không được dùng trong production vẫn có thể là credential hợp lệ. Một control nằm ở lớp network có thể giảm exposure nhưng không làm mất lỗ hổng trong ứng dụng. Phải xác định chính xác claim mà scanner đưa ra và kiểm tra điều kiện đó.

## 2. Vì sao không nên đóng finding chỉ bằng nhận xét?

Các nhận xét như “không dùng”, “chỉ là test”, “đã có WAF”, “scanner nhầm” hoặc “không thể khai thác” không đủ để thay đổi quyết định security gate. Chúng không cho biết ai đã kiểm tra, dựa trên dữ liệu nào, trong phạm vi nào và khi nào cần đánh giá lại.

Việc đóng finding thiếu bằng chứng có thể dẫn đến:

- Một đường khai thác thật bị bỏ qua vì reviewer không kiểm tra đầy đủ call path hoặc cấu hình.
- Credential đã lộ tiếp tục tồn tại vì chuỗi trông giống placeholder nhưng thực tế vẫn hợp lệ.
- Một suppression áp dụng rộng cho tất cả repository hoặc package version.
- Finding bị che sau khi dependency, feature flag, route hoặc môi trường thay đổi.
- Developer khác không hiểu vì sao cảnh báo bị bỏ qua và sao chép cách xử lý sai.
- Auditor không thể tái dựng quyết định hoặc xác định người chấp nhận rủi ro.

Mục tiêu của quy trình không phải là loại bỏ càng nhiều cảnh báo càng tốt. Mục tiêu là phân loại đúng, xử lý rủi ro thật và giảm nhiễu mà không làm mất khả năng kiểm toán.

## 3. Quy trình triage một finding

Mỗi finding cần được kiểm tra theo một quy trình có thể lặp lại:

1. **Xác định finding:** ghi scanner, rule ID, phiên bản scanner, thời điểm, file/dòng, package hoặc resource và artifact/source revision liên quan.
2. **Hiểu claim:** xác định điều kiện mà rule cho rằng đang xảy ra, dữ liệu đầu vào và giới hạn phát hiện.
3. **Tái hiện hoặc kiểm tra:** dùng code, cấu hình, dependency metadata, runtime inventory hoặc môi trường thử nghiệm để kiểm chứng.
4. **Đánh giá ngữ cảnh:** xem reachability, exposure, quyền của job, asset criticality, build-time/runtime và phạm vi ảnh hưởng.
5. **Phân loại:** false positive, finding trùng, rủi ro đã giảm thiểu, finding thật hoặc chưa đủ dữ liệu.
6. **Chọn quyết định:** sửa lỗi, suppress có giới hạn, ghi exception hoặc giữ finding để điều tra thêm.
7. **Gán trách nhiệm:** chỉ định owner kỹ thuật, người review/phê duyệt và thời hạn.
8. **Ghi bằng chứng:** lưu dữ liệu hỗ trợ, phạm vi, policy, lý do và điều kiện đánh giá lại.
9. **Xác minh sau thay đổi:** khi code, package, cấu hình hoặc môi trường đổi, chạy lại scanner và đánh giá suppression liên quan.

Không chuyển thẳng từ trạng thái “new” sang “suppressed” mà không có bước xác minh. Nếu finding có khả năng ảnh hưởng signing service, release registry, secret manager, runner đặc quyền hoặc production deployment, cần review bởi security owner phù hợp.

## 4. Bằng chứng cần có cho từng loại scanner

Bằng chứng phù hợp phụ thuộc vào loại finding. Không dùng một lời giải thích chung cho mọi công cụ.

| Loại phát hiện | Bằng chứng có thể hỗ trợ kết luận false positive/không áp dụng |
|---|---|
| SAST | Call graph, data-flow, source/sink, validation thực tế, route và cấu hình feature |
| SCA/dependency | Package coordinate chính xác, lockfile, package metadata, dependency tree và artifact inventory |
| Secret scanning | Loại credential, trạng thái tại issuer, scope, kết quả revoke/disable hoặc xác nhận chuỗi là mẫu vô hiệu |
| IaC scanning | Cấu hình thực tế sau render, policy inheritance, network/security group và bằng chứng từ control plane |
| Container scanning | Image digest, layer/package inventory, base image, package đã loại bỏ và runtime deployment |
| License scanning | License file/metadata, nguồn package, cách phân phối và policy pháp lý được áp dụng |
| Provenance/signature | Subject digest, signer identity, certificate/trust policy, CI event và registry record |
| DAST/API scanning | Request/response tái hiện, authentication context, route, môi trường và cấu hình kiểm thử |

Bằng chứng phải gắn với đúng version hoặc digest. Một kết quả phân tích source ở commit cũ không chứng minh code mới vẫn an toàn. Một cấu hình staging không chứng minh production có cùng network policy. Một ảnh chụp màn hình không thay thế được dữ liệu máy có thể tái kiểm tra khi quyết định phụ thuộc vào trạng thái credential hoặc resource.

## 5. Ví dụ xử lý false positive theo từng loại finding

### 5.1. SAST: đường mã không thể được gọi

Scanner báo một hàm ghép câu lệnh SQL nguy hiểm. Reviewer không nên suppress chỉ vì “ứng dụng không gọi hàm này”. Cần kiểm tra:

- Hàm có được gọi trực tiếp hoặc gián tiếp qua interface, reflection, plugin hay dependency injection không?
- Input có thể đến từ request, queue, file, environment hoặc dữ liệu do người dùng kiểm soát không?
- Route/feature có được bật ở production không?
- Có cấu hình runtime hoặc entry point khác gọi cùng hàm không?
- Bằng chứng call graph có bao phủ build target và module thực tế không?

Nếu hàm không được đóng gói hoặc mọi call path đều bị loại bỏ bởi cấu hình build đã được kiểm chứng, có thể ghi nhận phạm vi và điều kiện đó. Nếu hàm vẫn tồn tại nhưng hiện chưa được gọi, nên theo dõi như finding không reachable trong cấu hình hiện tại và tự đánh giá lại khi route/module thay đổi.

### 5.2. SCA: package bị nhận diện nhầm

Scanner có thể ghép nhầm tên package, phiên bản hoặc hệ sinh thái. Kiểm tra package coordinate đầy đủ: ecosystem, namespace, name, version, source registry và digest. Đối chiếu lockfile, package manager resolution log, SBOM và nội dung artifact. Không kết luận false positive chỉ dựa vào tên hiển thị giống nhau.

Nếu package thật sự không nằm trong artifact cuối nhưng tồn tại trong build toolchain, vẫn đánh giá nguy cơ build-time: package có lifecycle script, plugin hoặc quyền truy cập nào trong lúc cài đặt/build? “Không được ship” không đồng nghĩa “không thể ảnh hưởng pipeline”.

### 5.3. Secret scanner: chuỗi trông giống credential

Kiểm tra chuỗi có phải placeholder, fixture hoặc ví dụ tài liệu không. Nếu có khả năng là credential thật, xác minh tại issuer hoặc hệ thống quản lý secret:

- Credential có tồn tại và còn hiệu lực không?
- Có thể revoke/disable hoặc kiểm tra trạng thái bằng ID mà không lộ giá trị không?
- Scope và quyền của credential là gì?
- Chuỗi đã xuất hiện trong commit, log, cache, artifact hoặc fork không?

Nếu credential có thể hợp lệ, xử lý như secret bị lộ: revoke/rotate và kiểm tra audit log. Không yêu cầu người dùng paste token vào ticket để chứng minh. Nếu là placeholder vô hiệu, ghi nguồn tạo, định dạng và bằng chứng hỗ trợ; không lưu giá trị nhạy cảm vào suppression record.

### 5.4. IaC: kiểm soát được áp dụng ở lớp khác

Một scanner báo storage không bật encryption vì module hiện tại không khai báo thuộc tính. Có thể policy được áp dụng ở account/project/organization level. Reviewer cần lấy cấu hình đã render và trạng thái từ control plane để chứng minh encryption thực sự bật cho resource đích. Nếu policy inheritance không được áp dụng cho resource này hoặc có đường bypass, finding vẫn là rủi ro thật.

### 5.5. Container: package không có trong image cuối

Nếu scanner phân tích Dockerfile hoặc build context và báo package đã được cài ở một stage trung gian, kiểm tra image digest cuối, layer và package inventory. Nếu package không tồn tại trong image cuối, có thể phân loại khác với lỗ hổng runtime. Tuy nhiên, nếu script cài package đã chạy trong build stage trên runner có secret, đánh giá riêng nguy cơ build-time.

## 6. Phân biệt suppression với exception

Hai cơ chế này có mục đích khác nhau:

- **Suppression:** loại một finding đã được xác minh là false positive hoặc không áp dụng khỏi một quyết định cảnh báo cụ thể trong phạm vi xác định. Suppression không khẳng định rủi ro thật đã được chấp nhận.
- **Exception/risk acceptance:** cho phép tạm thời tiếp tục dù finding là rủi ro thật hoặc chưa thể loại bỏ, dựa trên quyết định của risk owner và biện pháp giảm thiểu.

Không dùng suppression để che một lỗ hổng thật chỉ vì chưa có thời gian sửa. Không dùng exception để biến một cảnh báo sai thành vấn đề đã được chấp nhận. Phân loại đúng giúp người vận hành hiểu trạng thái và trách nhiệm.

| Thuộc tính | Suppression | Exception |
|---|---|---|
| Cơ sở | Bằng chứng finding không áp dụng/false positive | Rủi ro còn tồn tại được chấp nhận tạm thời |
| Người quyết định | Owner kỹ thuật và reviewer/security theo policy | Risk owner có thẩm quyền, cùng security approver |
| Phạm vi | Finding/rule/object cụ thể | Rủi ro, tài sản, môi trường và hành động cụ thể |
| Thời hạn | Có ngày xem xét lại hoặc điều kiện hết hiệu lực | Có ngày hết hạn bắt buộc |
| Mitigation | Giải thích vì sao rule không áp dụng | Biện pháp giảm thiểu và kế hoạch xử lý |
| Khi ngữ cảnh thay đổi | Tự đánh giá lại suppression | Đánh giá lại risk acceptance và approval |

Một finding không thể xác minh nên ở trạng thái triage hoặc manual review, không được suppress để làm xanh pipeline.

## 7. Nội dung tối thiểu của một suppression record

Một suppression có thể kiểm toán cần ghi:

- Finding ID, scanner, rule ID và scanner/rule version.
- Repository, project, branch hoặc ref có liên quan.
- File/line, package coordinate, resource ID hoặc artifact digest.
- Source commit hoặc image/package digest đã được kiểm tra.
- Claim của scanner và lý do kỹ thuật để kết luận false positive/không áp dụng.
- Bằng chứng cụ thể, vị trí lưu và cách tái kiểm tra.
- Phạm vi suppression: một finding, một object hoặc một phiên bản.
- Owner kỹ thuật chịu trách nhiệm khi điều kiện thay đổi.
- Người review/phê duyệt theo policy.
- Ngày tạo, ngày xem xét lại, expiry hoặc điều kiện tự vô hiệu.
- Liên kết ticket/change/incident nếu có.

Không lưu secret thô, private key hoặc dữ liệu nhạy cảm trong record. Với secret scanner, chỉ lưu loại credential, ID an toàn, issuer, trạng thái và bằng chứng revoke/placeholder; không lưu token đã phát hiện.

## 8. Xác định owner và phân tách trách nhiệm

Một finding không nên chỉ có người “đóng ticket”. Cần xác định vai trò:

- **Technical owner:** hiểu code, dependency hoặc cấu hình; cung cấp bằng chứng và duy trì điều kiện khiến finding không áp dụng.
- **Security reviewer:** kiểm tra lập luận, chất lượng evidence và phạm vi suppression.
- **Risk owner:** chịu trách nhiệm nếu rủi ro thật được chấp nhận qua exception.
- **Approver:** người có thẩm quyền chấp thuận suppression/exception theo policy.
- **Platform/tooling owner:** xử lý rule scanner, integration hoặc dữ liệu sai từ nền tảng.

Người tạo finding không nhất thiết là người phê duyệt suppression. Với finding trên tài sản quan trọng hoặc quyền phát hành, nên có review độc lập. Người quản lý pipeline không nên tự chấp nhận rủi ro production chỉ vì finding làm chậm release.

Mỗi record cần owner cá nhân hoặc nhóm có thể liên hệ, không chỉ tên team chung. Khi owner rời nhóm hoặc thay đổi trách nhiệm, suppression phải được chuyển giao hoặc xem xét lại.

## 9. Phạm vi hẹp và thời hạn có ý nghĩa

Suppression càng rộng thì càng dễ che một vấn đề mới. Tránh:

- Suppress toàn bộ rule trên mọi repository khi chỉ một dòng code đã được xác minh.
- Suppress mọi phiên bản package khi chỉ một version cụ thể không bị ảnh hưởng.
- Suppress theo tên file chung nếu nhiều service dùng file đó với cấu hình khác nhau.
- Suppress vĩnh viễn chỉ vì scanner thường báo nhiễu.
- Dùng một suppression cho cả staging và production khi cấu hình khác nhau.

Ưu tiên phạm vi nhỏ nhất có thể: finding ID, package version, file/line, resource hoặc artifact digest. Nếu scanner không hỗ trợ suppression ở phạm vi hẹp, dùng triage workflow bên ngoài hoặc cải thiện rule/configuration thay vì tắt rule trên diện rộng.

Expiry nên phản ánh lý do tồn tại của suppression. Ví dụ, suppression dựa trên feature flag cần được xem lại khi flag đổi; suppression dựa trên package version cần hết hiệu lực khi nâng version; suppression dựa trên network control cần kiểm tra khi topology thay đổi. Một ngày hết hạn cố định không đủ nếu không có trigger tái đánh giá.

## 10. Tự động vô hiệu hoặc đánh giá lại khi điều kiện thay đổi

Suppression không phải giấy phép lâu dài. Có thể kích hoạt review lại khi:

- Source commit hoặc call graph thay đổi.
- Package version, lockfile hoặc dependency tree thay đổi.
- Artifact digest hoặc base image thay đổi.
- Feature flag, route, authentication hoặc network exposure thay đổi.
- Runner được cấp thêm secret, token hoặc quyền network.
- IaC module, organization policy hoặc security group thay đổi.
- Scanner/rule version cập nhật và cách phát hiện thay đổi.
- Mitigation bị tắt, hết hạn hoặc telemetry không còn chứng minh hoạt động.
- Service chuyển sang production hoặc asset criticality tăng.

Nếu điều kiện làm cơ sở suppression không còn đúng, tự động mở lại finding hoặc yêu cầu review trước khi gate cho phép release. Không giữ trạng thái suppressed chỉ vì record vẫn còn hạn theo lịch nếu trigger kỹ thuật đã xảy ra.

## 11. False positive trong gate có mức độ quan trọng khác nhau

Không phải mọi suppression cần cùng cấp phê duyệt. Có thể phân cấp theo tài sản và quyền:

| Phạm vi finding | Review gợi ý |
|---|---|
| Test report hoặc rule chất lượng không ảnh hưởng artifact phát hành | Technical owner và reviewer của nhóm |
| SAST/SCA trong code ứng dụng không có quyền đặc biệt | Technical owner và security reviewer |
| Dependency/build script trên runner có thể đọc secret | Security reviewer và platform/runner owner |
| Secret, signing identity, release registry hoặc production deployment | Security owner/risk owner có thẩm quyền; yêu cầu evidence mạnh |
| Provenance, signature hoặc digest mismatch | Không suppress để tiếp tục phát hành; cần điều tra và xác minh lại |

Một số finding không phù hợp để suppression trực tiếp, ví dụ digest mismatch của artifact đang phát hành, signer identity không được phép hoặc credential có bằng chứng đang hoạt động và bị lộ. Cần xử lý nguyên nhân và xác minh lại thay vì tắt gate.

## 12. Ví dụ cấu trúc record có thể kiểm toán

Ví dụ YAML sau minh họa metadata cần lưu cho một suppression. Các giá trị là giả định; cấu trúc phải được ánh xạ vào hệ thống finding/exception của tổ chức.

~~~yaml
finding:
  id: SAST-12345
  scanner: sast-engine
  rule: SQL-UNTRUSTED-INPUT
  rule_version: "4.2"
  repository: organization/service-api
  commit: FULL_COMMIT_SHA
  location: src/legacy/reporting.py
decision:
  type: false_positive_suppression
  rationale: "Đường gọi không được đưa vào build target đang phát hành"
  evidence:
    - "build-manifest:sha256:..."
    - "call-graph-report:..."
  scope:
    artifact_digest: "sha256:..."
    build_target: "production-api"
owner:
  technical: "service-api-maintainers"
  security_reviewer: "application-security"
  approver: "security-owner"
lifecycle:
  created_at: "2026-12-14"
  review_by: "2027-01-14"
  expiry_condition: "Reevaluate when build target or module inclusion changes"
~~~

Record này chỉ có giá trị khi evidence có thể truy cập và được xác minh. Trường rationale không thay thế bằng chứng; scope cần khớp chính xác đối tượng scanner và pipeline đang xử lý. Với hệ thống hỗ trợ chữ ký hoặc audit immutable, lưu actor và thời điểm phê duyệt từ control plane thay vì tin vào giá trị do người tạo record tự ghi.

## 13. Kiểm tra lại sau khi áp dụng suppression

Sau khi suppression được chấp thuận:

1. Chạy lại scanner trên đúng commit/package/resource đã review.
2. Xác nhận chỉ finding trong phạm vi được phê duyệt bị suppress.
3. Kiểm tra các finding khác vẫn được phát hiện và gate vẫn hoạt động.
4. Xác minh pipeline không bỏ qua toàn bộ scanner hoặc thay đổi ngưỡng chung.
5. Ghi decision ID, policy version và kết quả gate.
6. Theo dõi trigger làm suppression hết hiệu lực.

Không dùng thao tác chỉnh trực tiếp database hoặc sửa output scanner để làm mất finding. Suppression phải đi qua cơ chế có audit và có thể truy ngược tới người phê duyệt.

## 14. Xử lý khi phát hiện suppression sai

Nếu review sau này cho thấy finding bị suppress nhầm:

1. Reopen finding và khôi phục gate theo policy.
2. Đánh giá artifact/release đã vượt qua gate trong thời gian suppression.
3. Xác định code, package, resource và consumer bị ảnh hưởng.
4. Gỡ suppression ở phạm vi sai; tránh xóa audit record.
5. Sửa lỗi hoặc áp dụng mitigation được xác minh.
6. Kiểm tra các suppression tương tự có cùng rationale hoặc owner.
7. Rà soát quy trình phê duyệt và đào tạo nếu nguyên nhân là thiếu bằng chứng hoặc xung đột trách nhiệm.
8. Ghi nhận thời điểm phát hiện, quyết định, owner và hành động khắc phục.

Nếu suppression sai liên quan secret hoặc quyền phát hành, xử lý như sự cố credential/pipeline: revoke token có nguy cơ, kiểm tra audit log và xác định liệu artifact đã được publish hoặc deploy có cần thay thế không.

## 15. Đo chất lượng của quy trình false-positive handling

Chỉ số hữu ích:

- Tỷ lệ suppression có evidence, owner, approver và expiry đầy đủ.
- Số suppression quá hạn hoặc chưa được review.
- Tỷ lệ finding bị reopen sau khi suppression được áp dụng.
- Thời gian triage và thời gian xác minh false positive.
- Số exception rủi ro thật đang còn hiệu lực.
- Tỷ lệ suppression phạm vi rộng hoặc không gắn digest/version.
- Số finding trên tài sản đặc quyền được review độc lập.
- Tỷ lệ suppression tự hết hiệu lực khi code/config/dependency thay đổi.
- Số release bị block do suppression sai hoặc evidence thiếu.

Không đặt KPI chỉ nhằm giảm tỷ lệ finding hoặc tăng số suppression được duyệt. Điều đó có thể khuyến khích nhóm hạ chất lượng bằng chứng. Mục tiêu là giảm nhiễu có kiểm soát và giữ lại các cảnh báo có ý nghĩa bảo mật.

## 16. Checklist xử lý dương tính giả

- [ ] Finding được định danh bằng scanner, rule, version, object và source/artifact revision.
- [ ] Claim của scanner được hiểu và kiểm tra theo điều kiện kỹ thuật cụ thể.
- [ ] Bằng chứng phù hợp với loại finding: code path, package, issuer, IaC state, image digest hoặc provenance.
- [ ] Reachability, exposure, build-time và runtime context được xem xét.
- [ ] Finding được phân loại là false positive, không áp dụng, mitigation, duplicate hoặc chưa đủ dữ liệu.
- [ ] Suppression không được dùng để che rủi ro thật chưa khắc phục.
- [ ] Exception có risk owner, mitigation, approval và expiry.
- [ ] Suppression có phạm vi hẹp, rationale và evidence có thể tái kiểm tra.
- [ ] Technical owner và security reviewer được chỉ định; finding quan trọng có approval độc lập.
- [ ] Không lưu secret hoặc credential thô trong record.
- [ ] Có expiry hoặc trigger đánh giá lại khi code, package, cấu hình hoặc môi trường thay đổi.
- [ ] Chạy lại scanner và xác nhận chỉ finding được duyệt bị suppress.
- [ ] Audit trail ghi actor, approver, thời điểm, policy và quyết định.
- [ ] Có quy trình reopen và đánh giá artifact/release nếu suppression sai.

## Kết luận

Dương tính giả cần được xử lý bằng bằng chứng có thể tái kiểm tra và một người chịu trách nhiệm, không bằng nhận xét chung hoặc thao tác tắt rule. Cần phân biệt false positive đã xác minh với rủi ro đã giảm thiểu và exception chấp nhận rủi ro thật. Suppression phải có scope hẹp, gắn đúng source/artifact version, rationale, evidence, owner, reviewer và thời điểm hoặc điều kiện đánh giá lại. Khi code, dependency, cấu hình, exposure hoặc môi trường thay đổi, finding phải được đánh giá lại. Quy trình có audit, phân tách trách nhiệm và khả năng reopen giúp security gate giảm nhiễu mà vẫn bảo vệ các ranh giới quan trọng của pipeline.
