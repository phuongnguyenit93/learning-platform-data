# Giới hạn thời gian ngoại lệ và điều kiện kiểm tra lại

Security gate trong pipeline CI/CD thực thi các chính sách như kiểm tra lỗ hổng, license, secret, chữ ký, provenance, chất lượng cấu hình và quyền triển khai. Khi một điều kiện chưa đạt, tổ chức đôi khi cần cho phép một hoạt động tiếp tục trong thời gian giới hạn vì lý do kinh doanh hoặc vận hành. Quyết định đó là ngoại lệ bảo mật (security exception): chấp nhận một rủi ro cụ thể với phạm vi, người chịu trách nhiệm, biện pháp bù trừ và thời điểm xem xét lại đã được xác định.

Ngoại lệ không phải là cách tắt security gate vô thời hạn. Nó là một quyết định có thời hạn và có thể bị thu hồi. Khi hết hạn hoặc xuất hiện điều kiện kích hoạt, pipeline phải đánh giá lại rủi ro và chạy lại các kiểm tra liên quan. Nếu không có bằng chứng gia hạn hợp lệ, ngoại lệ phải tự động hết hiệu lực và gate trở lại hành vi mặc định.

Bài học này trình bày cách giới hạn thời gian ngoại lệ, định nghĩa điều kiện kiểm tra lại, tự động hóa việc hết hạn và thu hồi, cũng như lưu bằng chứng để có thể kiểm toán. Mục tiêu là bảo đảm mọi ngoại lệ trong pipeline đều có owner, lý do, phạm vi, thời hạn, điều kiện đóng và cơ chế thực thi rõ ràng.

## 1. Ngoại lệ bảo mật là quyết định chấp nhận rủi ro có kiểm soát

Một security gate có thể chặn build hoặc deploy khi phát hiện điều kiện không đáp ứng policy. Ví dụ:

- Dependency có lỗ hổng chưa có bản vá tương thích.
- Một image base chưa đạt baseline nhưng đang cần khắc phục theo kế hoạch.
- Scanner không hỗ trợ một định dạng đầu vào đặc thù.
- Artifact cũ chưa có provenance theo chuẩn mới.
- Một finding được xác nhận nhưng cần thời gian để thay thế thành phần.
- Một release khẩn cấp cần đi qua quy trình xử lý có kiểm soát.

Ngoại lệ chỉ phù hợp khi rủi ro được hiểu, người có thẩm quyền chấp nhận và có biện pháp giảm thiểu cụ thể. Không dùng ngoại lệ để bỏ qua việc điều tra, che giấu kết quả hoặc hợp thức hóa một kiểm soát không hoạt động.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Hành vi |
|---|---|---|
| Finding | Kết quả phát hiện của công cụ hoặc kiểm soát | Cần triage theo policy |
| False positive | Finding không phản ánh vấn đề thực tế, có bằng chứng | Đóng hoặc suppress theo quy trình riêng |
| Exception | Rủi ro thật được chấp nhận có thời hạn | Có owner, phạm vi, hạn và điều kiện kiểm tra lại |
| Waiver dài hạn | Miễn trừ chính sách kéo dài hoặc không có hạn | Không nên dùng như cơ chế vận hành thông thường |
| Gate failure | Điều kiện bắt buộc chưa đạt | Chặn luồng theo policy |
| Compensating control | Kiểm soát khác làm giảm rủi ro trong thời gian ngoại lệ | Phải có bằng chứng và owner |

Ngoại lệ không biến finding thành false positive. Finding vẫn tồn tại trong hồ sơ; ngoại lệ chỉ cho phép một hành động cụ thể trong điều kiện được phê duyệt.

## 2. Khi nào có thể xem xét ngoại lệ?

Ngoại lệ có thể được xem xét khi có lý do cụ thể và phương án giảm thiểu khả thi, chẳng hạn:

- Bản vá chưa được upstream phát hành hoặc chưa tương thích với ứng dụng.
- Việc thay đổi ngay có thể gây gián đoạn dịch vụ nghiêm trọng.
- Hệ thống cũ cần một khoảng chuyển đổi có kế hoạch.
- Finding cần thêm thời gian để xác minh tác động, nhưng có biện pháp tạm thời giảm phơi nhiễm.
- Một kiểm soát kỹ thuật đang được di chuyển sang nền tảng mới và có kiểm soát thay thế.
- Release khẩn cấp có rủi ro vận hành được đánh giá rõ và có người phê duyệt phù hợp.

Không nên cấp ngoại lệ nếu:

- Credential hoặc signing key có dấu hiệu bị lộ.
- Artifact có nguồn gốc không xác minh được và có thể bị thay thế.
- Có bằng chứng thành phần độc hại hoặc hành vi xâm nhập đang diễn ra.
- Không xác định được owner chịu trách nhiệm.
- Không có biện pháp bù trừ hoặc không thể giới hạn phạm vi.
- Người yêu cầu không cung cấp bằng chứng đủ để đánh giá.
- Ngoại lệ được dùng để né yêu cầu pháp lý, hợp đồng hoặc chính sách bắt buộc.

Một số rủi ro phải chặn tuyệt đối theo policy của tổ chức. Người phê duyệt không được dùng ngoại lệ để vượt qua điều kiện pháp lý hoặc kiểm soát mà họ không có quyền miễn trừ.

## 3. Phạm vi ngoại lệ phải cụ thể và nhỏ nhất có thể

Ngoại lệ mơ hồ như "bỏ qua cảnh báo dependency cho dự án" không thể được thực thi an toàn. Phạm vi phải xác định chính xác finding, artifact, repository, môi trường và hành động được phép.

Các thuộc tính nên có:

- Finding ID hoặc policy rule ID.
- Repository/project và service.
- Package/component, version hoặc image digest liên quan.
- Artifact digest hoặc build/run ID nếu đã biết.
- Branch, tag, workflow và ref được phép.
- Môi trường: development, test, staging hay production.
- Hành động được miễn: merge, build, publish, promote hay deploy.
- Điều kiện áp dụng: chỉ một run, một release hoặc một tập version.
- Thời hạn bắt đầu và kết thúc.
- Owner và người phê duyệt.
- Biện pháp bù trừ.
- Điều kiện kiểm tra lại và điều kiện thu hồi.

Không cấp ngoại lệ cho toàn repository nếu chỉ một package hoặc một finding cần xử lý. Không cho phép ngoại lệ production tự động áp dụng cho mọi branch hoặc mọi artifact. Nếu finding xuất hiện trong artifact digest khác, phải đánh giá lại thay vì giả định ngoại lệ cũ vẫn áp dụng.

## 4. Thời hạn phải có ngày hết hiệu lực rõ ràng

Mỗi ngoại lệ cần có thời điểm bắt đầu và kết thúc cụ thể. Không chấp nhận các giá trị mơ hồ như "tạm thời", "đến khi có thời gian", "cho đến release sau" hoặc "đến khi nhóm xử lý xong".

Thời hạn nên được biểu diễn bằng timestamp có timezone hoặc UTC, tránh diễn giải khác nhau giữa runner, approver và hệ thống quản lý finding.

Ví dụ:

- Bắt đầu: thời điểm ngoại lệ được phê duyệt và policy engine ghi nhận.
- Hết hạn: ngày giờ cụ thể đã được xác định trước.
- Kiểm tra nhắc hạn: trước khi hết hạn theo SLA nội bộ.
- Thời điểm chặn: ngay khi hết hạn nếu không có gia hạn hợp lệ.

Cần định nghĩa rõ thời điểm hết hạn có bao gồm hay không. Cách an toàn là ngoại lệ không còn hiệu lực tại thời điểm expiry; mọi lần đánh giá sau timestamp đó phải áp dụng gate mặc định.

Không dùng ngày hết hạn quá xa chỉ để tránh tạo yêu cầu gia hạn. Thời hạn phải phản ánh mức rủi ro và tốc độ có thể xử lý.

## 5. Chọn thời hạn theo mức độ rủi ro

Thời hạn không nên giống nhau cho mọi finding. Rủi ro càng cao, cửa sổ chấp nhận càng ngắn và điều kiện kiểm tra càng chặt.

| Mức rủi ro | Ví dụ | Cách đặt hạn |
|---|---|---|
| Rất cao/không chấp nhận | Secret đang hoạt động bị lộ, artifact có dấu hiệu bị xâm nhập | Không cấp ngoại lệ; chặn và xử lý sự cố |
| Cao | Lỗ hổng dễ khai thác trên thành phần exposed | Thời hạn rất ngắn nếu policy cho phép; approval cấp cao và kiểm tra thường xuyên |
| Trung bình | Lỗ hổng có điều kiện khai thác hạn chế, chưa có bản vá tương thích | Hạn ngắn theo SLA; có biện pháp bù trừ và ngày nâng cấp |
| Thấp | Finding ít tác động, có giới hạn rõ | Hạn có thể dài hơn nhưng vẫn phải review và có owner |
| Khoảng trống kiểm soát | Scanner chưa hỗ trợ định dạng hoặc bằng chứng chưa đầy đủ | Hạn gắn với kế hoạch bổ sung kiểm soát và đánh giá thủ công |

Đây là hướng dẫn khái niệm. Tổ chức cần định nghĩa ngưỡng cụ thể theo severity, exploitability, exposure, business impact, asset criticality và yêu cầu tuân thủ. Không tự động chuyển mức rủi ro thấp chỉ vì finding tồn tại lâu.

## 6. Owner và người phê duyệt phải khác vai trò khi cần

Người yêu cầu ngoại lệ thường là nhóm sở hữu ứng dụng hoặc release. Người chấp nhận rủi ro phải có thẩm quyền tương ứng với mức tác động. Với hệ thống quan trọng, nên tách người triển khai remediation, người yêu cầu và người phê duyệt.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Cung cấp finding, lý do, phạm vi và kế hoạch xử lý |
| Service owner | Chịu trách nhiệm về tác động đến dịch vụ và remediation |
| Security reviewer | Đánh giá rủi ro, biện pháp bù trừ và điều kiện kiểm tra |
| Risk owner/approver | Chấp nhận rủi ro trong phạm vi thẩm quyền |
| Platform/pipeline owner | Cấu hình policy engine và bảo đảm enforcement |
| Auditor | Kiểm tra hồ sơ, thời hạn, quyết định và bằng chứng |

Người phê duyệt phải hiểu rủi ro và không chỉ xác nhận theo yêu cầu của release team. Nếu approver cũng là requester hoặc có xung đột lợi ích, cần một approver độc lập theo policy.

Không dùng một tài khoản dùng chung để tạo và phê duyệt ngoại lệ. Danh tính người yêu cầu, reviewer và approver phải được ghi riêng.

## 7. Nội dung bắt buộc trong một yêu cầu ngoại lệ

Một yêu cầu tốt phải giúp người phê duyệt hiểu chính xác điều gì đang được chấp nhận và trong bao lâu.

Nội dung tối thiểu:

1. Finding ID, rule và nguồn phát hiện.
2. Repository, service, component và artifact bị ảnh hưởng.
3. Mức độ, khả năng khai thác và tác động.
4. Lý do chưa thể remediation ngay.
5. Những phương án khác đã xem xét.
6. Hành động cụ thể được xin miễn.
7. Môi trường và phiên bản được phép.
8. Biện pháp bù trừ và bằng chứng triển khai.
9. Owner và nhóm chịu trách nhiệm.
10. Ngày hết hạn.
11. Mốc remediation và ngày kiểm tra lại.
12. Điều kiện thu hồi sớm.
13. Người phê duyệt và policy áp dụng.

Không đưa secret, token hoặc dữ liệu nhạy cảm vào mô tả ngoại lệ. Dùng finding reference và artifact digest. Nếu cần bằng chứng kỹ thuật, lưu trong kho được kiểm soát và tham chiếu bằng ID.

## 8. Biện pháp bù trừ phải có thể kiểm chứng

Biện pháp bù trừ là kiểm soát làm giảm khả năng hoặc tác động trong thời gian chưa khắc phục nguyên nhân gốc. Chỉ ghi "theo dõi chặt chẽ" hoặc "cẩn thận khi release" không đủ.

| Finding | Biện pháp bù trừ có thể xem xét |
|---|---|
| Dependency có lỗ hổng | Tắt code path bị ảnh hưởng, giới hạn input, chặn endpoint hoặc cô lập chức năng |
| Image base chưa đạt baseline | Hạn chế workload, giảm quyền container, tăng giám sát và giới hạn network |
| Thiếu provenance cho artifact cũ | Chỉ cho phép digest đã inventory, xác minh source/build record thay thế và chặn tag di động |
| Scanner thiếu hỗ trợ | Thực hiện kiểm tra thủ công hoặc scanner bổ sung, lưu bằng chứng và giới hạn phạm vi |
| Finding cấu hình | Áp policy runtime, network restriction hoặc admission control bổ sung |

Mỗi biện pháp phải có owner, trạng thái, bằng chứng, phạm vi và cách kiểm tra. Nếu biện pháp bù trừ không hoạt động hoặc không thể xác minh, ngoại lệ phải bị thu hồi.

Biện pháp bù trừ không nhất thiết loại bỏ rủi ro. Hồ sơ cần ghi phần rủi ro còn lại để approver hiểu quyết định mình đang chấp nhận.

## 9. Điều kiện kiểm tra lại phải được xác định trước

Ngoại lệ cần có trigger rõ ràng để hệ thống hoặc owner biết khi nào phải đánh giá lại. Chỉ kiểm tra khi gần đến ngày hết hạn là chưa đủ.

Các trigger phổ biến:

- Đến ngày review định kỳ.
- Đến ngày hết hạn.
- Có bản vá hoặc version an toàn được phát hành.
- Dependency hoặc base image thay đổi.
- Artifact digest hoặc build configuration thay đổi.
- Finding tăng severity hoặc có exploit mới.
- Có bằng chứng khai thác trong thực tế.
- Service được mở thêm ra Internet hoặc tăng exposure.
- Môi trường triển khai thay đổi.
- Biện pháp bù trừ bị gỡ hoặc thất bại.
- Owner, repository hoặc service ownership thay đổi.
- Scanner/policy được cập nhật làm thay đổi kết quả.
- Có incident liên quan đến component hoặc control đó.

Khi trigger xảy ra, hệ thống phải xác định ngoại lệ còn phù hợp không. Một finding ban đầu ít rủi ro có thể trở nên nghiêm trọng khi exploit được công bố hoặc hệ thống chuyển sang môi trường production.

## 10. Phân biệt review định kỳ với retest kỹ thuật

Review định kỳ và retest không phải cùng một việc.

- **Review định kỳ:** đánh giá lại lý do chấp nhận, owner, phạm vi, exposure, tiến độ remediation và biện pháp bù trừ.
- **Retest kỹ thuật:** chạy lại scanner, kiểm tra cấu hình, xác minh patch, test exploitability hoặc xác minh bằng chứng mới.
- **Revalidation:** xác minh ngoại lệ vẫn áp dụng cho đúng artifact, version, environment và policy.
- **Closure verification:** kiểm tra nguyên nhân đã được khắc phục và finding thực sự không còn áp dụng.

Một ngoại lệ có thể cần review thường xuyên nhưng retest chỉ khi có thay đổi kỹ thuật. Ngược lại, một bản vá mới hoặc thay đổi image digest có thể yêu cầu retest ngay, không chờ lịch review.

Hồ sơ phải phân biệt thời điểm review, retest và đóng ngoại lệ. Không đánh dấu retest hoàn tất chỉ vì approver đã đọc lại ticket.

## 11. Điều kiện kích hoạt retest ngay lập tức

Retest cần được kích hoạt khi có thay đổi có thể làm thay đổi rủi ro hoặc kết quả kiểm soát.

Ví dụ:

- Nhà cung cấp phát hành bản vá hoặc advisory mới.
- Package được nâng version hoặc thay nguồn registry.
- Container image được rebuild hoặc thay base image.
- Workflow, action, runner image hoặc toolchain thay đổi.
- Policy scanner hoặc rule set thay đổi.
- Finding được tái hiện hoặc có exploit proof mới.
- Artifact được ký lại hoặc provenance được tạo lại.
- Biện pháp bù trừ được chỉnh sửa.
- Service được chuyển sang production hoặc môi trường có dữ liệu nhạy cảm.
- Một security incident liên quan được xác nhận.

Retest phải sử dụng đúng artifact digest, commit, scanner version và policy context cần kiểm tra. Nếu artifact thay đổi, không dùng kết quả của artifact trước để chứng minh artifact mới đạt.

## 12. Hết hạn phải được enforcement tự động

Ngày hết hạn chỉ có ý nghĩa nếu pipeline thực thi. Một ticket có trường expiry nhưng gate không đọc trường đó thì ngoại lệ vẫn có thể tồn tại vô thời hạn trên thực tế.

Policy engine nên kiểm tra:

- Trạng thái ngoại lệ là approved và chưa revoked.
- Current time nằm trong khoảng hiệu lực.
- Finding ID và scope khớp yêu cầu hiện tại.
- Repository, artifact, branch, environment và action nằm trong phạm vi.
- Owner và approver còn hợp lệ theo policy.
- Biện pháp bù trừ còn active.
- Không có trigger thu hồi hoặc retest chưa đạt.
- Policy version và schema ngoại lệ được hỗ trợ.

Nếu thiếu dữ liệu, timestamp không hợp lệ hoặc dịch vụ kiểm tra trạng thái không khả dụng, xử lý theo fail-closed policy cho các gate bắt buộc. Không suy diễn trường trống là còn hiệu lực.

Không cho job build tự đặt expiry hoặc tự chuyển exception status sang approved. Quyền phê duyệt phải thuộc workflow hoặc service có danh tính và quyền riêng.

## 13. Ví dụ mô hình dữ liệu ngoại lệ

Một bản ghi có thể có cấu trúc khái niệm như sau:

~~~yaml
exceptionId: EXC-2026-0042
findingId: FIND-12345
repository: org/service-api
component: example-library
affectedVersion: 2.4.1
scope:
  actions:
    - build
    - deploy-staging
  environments:
    - staging
  artifactDigest: sha256:REPLACE_WITH_VERIFIED_DIGEST
risk:
  severity: high
  rationale: "Chưa có bản vá tương thích; chức năng bị ảnh hưởng đang được giới hạn."
compensatingControls:
  - id: CTRL-17
    owner: service-team
    evidenceRef: EVIDENCE-882
validity:
  approvedAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-08T09:00:00Z"
review:
  owner: service-owner
  approver: security-risk-owner
  nextReviewAt: "2026-12-04T09:00:00Z"
retest:
  triggers:
    - vendor-fix
    - artifact-change
    - new-exploit
  requiredBeforeExpiry: true
status: approved
~~~

Đây là ví dụ mô hình, không phải schema dùng trực tiếp. Tổ chức cần định nghĩa kiểu dữ liệu, timezone, trạng thái hợp lệ, định danh người dùng, cách lưu evidence và chữ ký/phê duyệt. Digest trong ví dụ là placeholder, không phải giá trị thực.

Bản ghi cần được lưu ở hệ thống quản lý ngoại lệ hoặc policy service có kiểm soát. Không lấy nội dung YAML do pull request gửi lên làm quyền phê duyệt.

## 14. Trạng thái vòng đời ngoại lệ

Một vòng đời rõ ràng giúp tránh ngoại lệ bị treo hoặc gia hạn ngoài quy trình.

| Trạng thái | Ý nghĩa | Hành vi gate |
|---|---|---|
| Draft | Đang chuẩn bị yêu cầu | Không có hiệu lực |
| Submitted | Đã gửi, chờ đánh giá | Không có hiệu lực |
| Under review | Đang đánh giá rủi ro | Không có hiệu lực |
| Approved | Được phê duyệt, trong hạn và đúng scope | Chỉ cho phép hành động được nêu |
| Expiring | Sắp hết hạn, cần review/remediation | Có thể cảnh báo; không mở rộng scope |
| Expired | Đã quá hạn | Gate mặc định được áp dụng |
| Revoked | Bị thu hồi trước hạn | Gate mặc định được áp dụng |
| Superseded | Được thay bằng ngoại lệ mới có liên kết | Dùng bản ghi mới nếu hợp lệ |
| Closed | Finding đã được xử lý và xác minh | Không còn bypass |

Không dùng một trạng thái chung "accepted" mà không xác định nó có hiệu lực đến khi nào. Trạng thái Approved không tự cho phép mọi action; policy vẫn phải kiểm tra scope và thời gian.

## 15. Quy trình phê duyệt và separation of duties

Quy trình nên buộc người yêu cầu cung cấp đủ thông tin trước khi approver đánh giá.

~~~mermaid
flowchart TD
    A["Security gate phát hiện finding"] --> B["Owner triage và tạo yêu cầu"]
    B --> C["Đánh giá rủi ro và biện pháp bù trừ"]
    C --> D{"Đủ bằng chứng và có thẩm quyền?"}
    D -->|Không| E["Từ chối hoặc yêu cầu bổ sung"]
    D -->|Có| F["Approver độc lập phê duyệt"]
    F --> G["Policy service ghi scope và expiry"]
    G --> H["Gate kiểm tra ngoại lệ mỗi lần chạy"]
    H --> I{"Còn hạn, đúng scope và controls active?"}
    I -->|Không| J["Chặn; retest hoặc xử lý finding"]
    I -->|Có| K["Cho phép đúng action trong scope"]
    K --> L["Review/retest theo trigger"]
    L --> M["Đóng, gia hạn hoặc thu hồi"]
~~~

Người phê duyệt cần có quyền phù hợp với mức rủi ro. Một ngoại lệ production có thể cần security approver và business risk owner. Không để chính job đang bị gate chặn tự phê duyệt ngoại lệ bằng input hoặc biến môi trường.

Mọi thay đổi scope, expiry, compensating control hoặc approver đều là thay đổi quyết định rủi ro và cần audit/review.

## 16. Gia hạn không phải thao tác mặc định

Khi ngoại lệ sắp hết hạn, owner phải chứng minh lý do vẫn còn và remediation đã tiến triển. Không tự động gia hạn vì ticket chưa đóng hoặc sprint bị trễ.

Yêu cầu gia hạn cần có:

- Trạng thái finding hiện tại.
- Lý do remediation chưa hoàn tất.
- Bằng chứng đã thực hiện các bước trước đó.
- Tình trạng biện pháp bù trừ.
- Thay đổi về exploitability, exposure và business impact.
- Kết quả retest gần nhất.
- Thời hạn mới ngắn và có cơ sở.
- Kế hoạch remediation cập nhật.
- Approver có thẩm quyền cho thời hạn mới.

Mỗi lần gia hạn là một quyết định mới. Cần lưu liên kết tới bản ghi cũ, lý do gia hạn, người phê duyệt và timestamp. Không ghi đè lịch sử để che số lần gia hạn.

Có thể giới hạn số lần gia hạn hoặc yêu cầu cấp phê duyệt cao hơn sau mỗi lần. Ngoại lệ lặp lại nhiều lần thường cho thấy thiếu nguồn lực, kiến trúc khó thay đổi hoặc policy không phù hợp; cần xử lý nguyên nhân hệ thống.

## 17. Thu hồi ngoại lệ trước ngày hết hạn

Ngoại lệ cần bị thu hồi sớm khi điều kiện chấp nhận không còn đúng.

Các trigger thu hồi:

- Phát hiện exploit hoặc hoạt động khai thác.
- Credential hoặc signing material bị lộ.
- Component bị xác nhận độc hại.
- Artifact digest thay đổi ngoài scope.
- Biện pháp bù trừ thất bại hoặc bị gỡ.
- Owner không còn chịu trách nhiệm.
- Bằng chứng ban đầu sai hoặc bị giả mạo.
- Workflow/runner/builder bị xâm nhập.
- Policy bắt buộc thay đổi.
- Approver hoặc risk owner rút lại quyết định.
- Hệ thống chuyển sang môi trường có mức rủi ro cao hơn.

Khi thu hồi, policy service phải cập nhật trạng thái và gate phải từ chối ngay các lần chạy tiếp theo. Với job đang chạy hoặc release đã được phê duyệt trước đó, cần xác định chính sách xử lý: dừng, hủy, yêu cầu phê duyệt lại hoặc tiếp tục có kiểm soát. Không giả định cập nhật ticket tự động dừng mọi job.

## 18. Xử lý khi hết hạn nhưng remediation chưa hoàn tất

Khi ngoại lệ hết hạn, gate phải trở về trạng thái mặc định. Nếu finding vẫn còn, build/publish/deploy bị chặn theo policy.

Owner có thể:

1. Hoàn thành remediation và yêu cầu retest.
2. Gửi yêu cầu gia hạn mới trước hạn, kèm bằng chứng cập nhật.
3. Giảm scope để loại bỏ hành động/môi trường không còn cần thiết.
4. Chuyển sang giải pháp kỹ thuật khác làm giảm rủi ro.
5. Chấp nhận gate block và điều chỉnh kế hoạch release.

Không tự động cho phép tiếp tục chỉ vì yêu cầu gia hạn đang chờ. Một yêu cầu chưa được phê duyệt không có hiệu lực. Nếu cần emergency exception, phải dùng quy trình khẩn cấp riêng với approver và thời hạn ngắn hơn, có audit đầy đủ.

## 19. Tự động nhắc hạn và lập kế hoạch remediation

Nhắc hạn giúp owner xử lý trước khi gate chặn, nhưng cảnh báo không thay thế enforcement.

Thông báo có thể được gửi:

- Khi ngoại lệ được phê duyệt.
- Trước ngày review.
- Trước ngày hết hạn theo các mốc SLA.
- Khi có advisory hoặc bản vá mới.
- Khi retest được yêu cầu.
- Khi compensating control không còn báo cáo trạng thái.
- Khi ngoại lệ hết hạn hoặc bị thu hồi.

Thông báo cần chứa exception ID, finding ID, owner, expiry, trạng thái và liên kết tới hồ sơ. Không gửi secret hoặc dữ liệu nhạy cảm trong nội dung.

Hệ thống nên tạo task remediation có deadline và owner. Nếu task quá hạn, escalates theo policy. Không coi việc gửi email/notification thành bằng chứng ngoại lệ đã được review.

## 20. Kiểm tra lại sau khi remediation

Khi nhóm báo đã khắc phục, cần retest để xác nhận finding không còn áp dụng.

Tùy loại finding:

- Dependency: kiểm tra lockfile, dependency graph và package version đã cập nhật.
- Container: xác minh base image digest, layer và cấu hình image.
- Secret: xác nhận credential cũ bị revoke và không còn trong source/history/artifact theo phạm vi.
- Provenance/signature: xác minh evidence mới gắn với đúng digest và signer identity.
- Workflow permission: chạy lại policy test để xác nhận quyền đã thu hẹp.
- Infrastructure/configuration: chạy lại scanner và kiểm tra cấu hình triển khai thực tế.
- License: xác minh component/license metadata sau thay đổi.

Retest cần gắn với commit, artifact digest, scanner version, ruleset/policy version và thời điểm. Nếu artifact được build lại, dùng digest mới. Không đóng finding dựa trên kết quả scan của commit hoặc artifact cũ.

Sau retest đạt, owner hoặc reviewer có thẩm quyền xác nhận closure. Lưu evidence và giữ liên kết giữa finding, exception, remediation change và build/release mới.

## 21. Tích hợp expiry và retest vào CI/CD gate

Pipeline nên truy vấn trạng thái ngoại lệ từ nguồn quản lý có thẩm quyền tại thời điểm quyết định. Không nhúng danh sách ngoại lệ tĩnh lâu dài vào workflow hoặc cache.

Một lần đánh giá có thể thực hiện:

1. Thu thập finding ID, repository, commit, artifact digest, action và environment.
2. Truy vấn exception service bằng principal chỉ đọc.
3. Xác minh chữ ký hoặc nguồn dữ liệu của exception record nếu cần.
4. Kiểm tra status, start time và expiry.
5. So khớp scope chính xác.
6. Kiểm tra compensating controls còn active.
7. Kiểm tra có retest trigger chưa được xử lý không.
8. Kiểm tra approver có thẩm quyền.
9. Ghi decision và policy version.
10. Cho phép đúng hành động hoặc chặn.

Ví dụ logic:

~~~text
ALLOW ONLY IF
  exception.status == approved
  AND now >= exception.valid_from
  AND now < exception.expires_at
  AND finding_id IN exception.findings
  AND repository == exception.repository
  AND artifact_digest MATCHES exception.artifact_scope
  AND action IN exception.allowed_actions
  AND environment IN exception.allowed_environments
  AND compensating_controls == active
  AND no_unresolved_retest_trigger
ELSE APPLY_DEFAULT_GATE
~~~

Đây là logic minh họa. Cần xử lý timezone, clock skew, dữ liệu stale, lỗi dịch vụ và cache trạng thái. Không để một bản cache exception cũ được sử dụng sau khi bản ghi đã bị thu hồi.

## 22. Bảo vệ exception service và audit

Exception service là điểm kiểm soát có thể cho phép vượt gate, vì vậy phải được bảo vệ như một hệ thống nhạy cảm.

Yêu cầu:

- Authentication bằng danh tính cá nhân/workload.
- Authorization theo role và mức rủi ro.
- Separation of duties giữa requester và approver.
- Immutable hoặc tamper-evident audit.
- Versioning của record và policy.
- Chống sửa expiry, scope hoặc status trái phép.
- Ghi lại ai tạo, sửa, approve, renew, revoke và close.
- API token ngắn hạn và quyền tối thiểu.
- Không cho job pull request ghi exception.
- Backup/restore và kiểm tra tính toàn vẹn.
- Giám sát thay đổi bất thường, số lượng exception và thời gian tồn tại.

Nếu exception service không khả dụng, định nghĩa hành vi fail-closed cho gate bắt buộc. Không tự động cho qua vì không thể truy vấn trạng thái. Với quy trình khẩn cấp, cần một kênh approval có kiểm soát và lưu evidence để đồng bộ sau đó.

## 23. Xử lý thời gian, timezone và dữ liệu lỗi

Lỗi thời gian có thể khiến ngoại lệ tồn tại lâu hơn dự kiến.

Thực hành tốt:

- Lưu timestamp theo UTC hoặc ISO 8601 có timezone.
- Đồng bộ clock của runner, policy service và audit backend.
- Dùng thời gian do policy service xác thực làm nguồn quyết định.
- Xác định clock skew tolerance.
- Từ chối expiry thiếu timezone hoặc không parse được.
- Không dùng ngày địa phương không rõ múi giờ.
- Kiểm tra expiresAt lớn hơn validFrom.
- Giới hạn thời hạn tối đa theo policy.
- Xử lý dữ liệu trùng ID hoặc version cũ.
- Không chấp nhận record chưa được ký/phê duyệt đầy đủ.

Khi service bị lệch giờ, không tự cộng thêm thời gian để tránh gate failure. Ghi nhận sự cố đồng hồ và dùng nguồn thời gian được quản lý. Nếu không thể xác định trạng thái hiệu lực, áp dụng policy an toàn đã định nghĩa.

## 24. Ví dụ: ngoại lệ dependency có hạn và retest khi có bản vá

Một ứng dụng đang dùng dependency có lỗ hổng mức cao. Upstream chưa có bản vá tương thích, nhưng nhóm cần duy trì dịch vụ trong thời gian ngắn.

**Yêu cầu và đánh giá**

- Xác định package, version, dependency path và artifact bị ảnh hưởng.
- Kiểm tra khả năng khai thác và code path sử dụng.
- Xác định môi trường và release được xin phép.
- Đề xuất tắt chức năng bị ảnh hưởng hoặc giới hạn input.
- Ghi owner, approver, ngày hết hạn và kế hoạch nâng cấp.
- Không áp dụng ngoại lệ cho mọi package hoặc mọi môi trường.

**Enforcement**

- Gate chỉ cho phép đúng repository, artifact scope và action được nêu.
- Production cần approval phù hợp và biện pháp bù trừ được xác minh.
- Hệ thống nhắc owner trước review/expiry.
- Nếu bản vá xuất hiện, tạo retest trigger ngay.

**Retest và closure**

- Nâng dependency và cập nhật lockfile.
- Chạy test hồi quy, SCA và kiểm tra dependency graph.
- Build artifact mới và ghi digest/provenance.
- Xác minh finding không còn áp dụng.
- Đóng ngoại lệ sau khi retest đạt.
- Nếu hết hạn trước khi xử lý xong, gate chặn và yêu cầu gia hạn mới.

Ví dụ cho thấy ngoại lệ có thể giúp duy trì hoạt động nhưng vẫn giữ deadline và đường quay lại trạng thái kiểm soát đầy đủ.

## 25. Chỉ số theo dõi chất lượng quản lý ngoại lệ

Một số chỉ số hữu ích:

- Số ngoại lệ đang active theo severity và môi trường.
- Tỷ lệ ngoại lệ có owner và approver hợp lệ.
- Tỷ lệ ngoại lệ có compensating controls với evidence.
- Số ngoại lệ sắp hết hạn và đã quá hạn.
- Thời gian trung bình từ phê duyệt đến remediation.
- Số lần gia hạn theo finding/service.
- Tỷ lệ retest đúng hạn.
- Số ngoại lệ bị thu hồi do trigger.
- Tỷ lệ ngoại lệ được đóng sau retest đạt.
- Số lần gate cho phép ngoài scope hoặc sau expiry.
- Số ngoại lệ production và tổng thời gian risk exposure.

Không đặt mục tiêu chỉ giảm số ngoại lệ bằng cách từ chối mọi yêu cầu. Cần theo dõi cả chất lượng quyết định, thời gian xử lý và rủi ro còn lại. Ngoại lệ kéo dài hoặc lặp lại cần được đưa vào kế hoạch xử lý nguyên nhân gốc.

## 26. Những sai lầm thường gặp

- **Không đặt ngày hết hạn:** ngoại lệ trở thành bypass vĩnh viễn.
- **Dùng expiry mơ hồ:** mỗi hệ thống diễn giải khác nhau.
- **Tự động gia hạn:** không đánh giá lại rủi ro và tiến độ remediation.
- **Phạm vi quá rộng:** một finding cho phép bỏ qua nhiều artifact hoặc môi trường.
- **Không có owner:** không ai chịu trách nhiệm đóng ngoại lệ.
- **Requester tự phê duyệt:** thiếu separation of duties.
- **Không có compensating control:** rủi ro được chấp nhận mà không giảm thiểu.
- **Chỉ nhắc hạn mà không enforce:** gate vẫn cho qua sau expiry.
- **Không retest khi có bản vá:** finding đã thay đổi nhưng ngoại lệ vẫn được dùng.
- **Dùng kết quả scan cũ:** artifact mới được chấp nhận dựa trên bằng chứng không còn phù hợp.
- **Không thu hồi khi có exploit mới:** risk context đã thay đổi nhưng exception vẫn active.
- **Cache trạng thái exception quá lâu:** gate tiếp tục dùng quyết định đã bị thu hồi.
- **Không lưu lịch sử gia hạn:** không thể kiểm toán thời gian chấp nhận rủi ro.
- **Coi exception là false positive:** làm mất finding và che rủi ro thực.

## 27. Tiêu chí hoàn thành một vòng quản lý ngoại lệ có thời hạn

Một ngoại lệ có thể được xem là quản lý đúng khi:

1. Finding và rủi ro được xác định bằng ID, severity và bằng chứng.
2. Phạm vi repository, artifact, action, branch và environment cụ thể.
3. Lý do chấp nhận và phương án thay thế được ghi nhận.
4. Owner, requester và approver có danh tính riêng theo policy.
5. Biện pháp bù trừ có thể kiểm tra và có owner.
6. Thời điểm bắt đầu, expiry và timezone rõ ràng.
7. Gate tự kiểm tra hiệu lực mỗi lần chạy và không dựa vào cache stale.
8. Ngoại lệ hết hạn tự động quay về hành vi gate mặc định.
9. Trigger review và retest được xác định trước.
10. Có retest ngay khi bản vá, exploit, artifact hoặc môi trường thay đổi.
11. Gia hạn là quyết định mới với evidence và approval.
12. Có cơ chế revoke trước hạn khi rủi ro thay đổi.
13. Closure chỉ sau remediation và retest đạt.
14. Audit giữ lịch sử tạo, approve, renew, revoke và close.
15. Kiểm thử âm chứng minh ngoại lệ sai scope, quá hạn hoặc bị thu hồi bị từ chối.

Nếu hệ thống không thể xác minh expiry, owner, scope hoặc trạng thái phê duyệt, không coi ngoại lệ còn hiệu lực. Giữ gate ở trạng thái an toàn cho đến khi có bằng chứng hợp lệ.

## 28. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ quản lý ngoại lệ, chấp nhận rủi ro và kiểm soát thay đổi:

- **NIST SP 800-53 Rev. 5:** kiểm soát quản lý rủi ro, phân tách nhiệm vụ, giám sát và đánh giá.
- **NIST SP 800-37 Rev. 2, Risk Management Framework:** quy trình đánh giá, chấp nhận và giám sát rủi ro.
- **NIST SP 800-30 Rev. 1:** đánh giá rủi ro bảo mật thông tin.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành bảo vệ quy trình phát triển và phát hành.
- **OWASP Risk Rating Methodology:** cấu trúc hóa đánh giá likelihood và impact.
- **OWASP CI/CD Security Cheat Sheet:** bảo vệ pipeline, security gate và luồng phát hành.
- **CIS Controls:** quản lý lỗ hổng, kiểm soát truy cập và audit theo chương trình bảo mật.

Yêu cầu cụ thể về người phê duyệt, thời hạn và SLA phải theo chính sách tổ chức, mức phân loại hệ thống và nghĩa vụ pháp lý. Hãy cấu hình policy engine để thực thi đúng phạm vi, expiry và retest trigger. Mục tiêu là mọi ngoại lệ đều có thời hạn kết thúc, có bằng chứng giảm thiểu, được kiểm tra lại khi điều kiện thay đổi và không thể âm thầm tồn tại sau khi hết hạn.
