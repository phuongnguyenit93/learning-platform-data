# Quản lý ngoại lệ, thay đổi tiêu chuẩn và kế hoạch ngừng tính năng

Một nền tảng nội bộ chỉ có thể tự phục vụ an toàn khi các đội biết tiêu chuẩn nào đang áp dụng, cách xin ngoại lệ và điều gì sẽ xảy ra khi tiêu chuẩn hoặc tính năng thay đổi. Nếu không có quy trình rõ ràng, Software Catalog dễ chứa metadata thiếu nhất quán, Software Templates tạo ra các service theo nhiều cách khác nhau, TechDocs hướng dẫn theo chuẩn cũ và plugin tích hợp có thể tiếp tục dùng API đã ngừng hỗ trợ.

Quản trị nền tảng (platform governance) tạo ra cách ra quyết định có thể kiểm chứng cho những thay đổi đó. Mục tiêu là giữ một baseline đủ nhất quán để portal dễ vận hành, đồng thời cho phép đội sản phẩm xử lý trường hợp đặc thù bằng ngoại lệ có phạm vi, người chịu trách nhiệm và ngày hết hạn. Tiêu chuẩn phải có vòng đời; tính năng cũ phải có lộ trình chuyển đổi và điều kiện ngừng rõ ràng.

Trong Backstage, Software Catalog giúp xác định service, owner, system và lifecycle; Software Templates có thể tạo cấu hình tuân thủ ngay từ đầu; TechDocs lưu tiêu chuẩn, hướng dẫn và runbook; plugin có thể trình bày trạng thái hoặc kết nối tới hệ thống phê duyệt. Backstage cung cấp nền tảng để xây dựng trải nghiệm này, còn quy trình phê duyệt ngoại lệ, change control và deprecation cần được thiết kế theo chính sách của tổ chức hoặc tích hợp qua plugin/workflow riêng.

Sau bài học, người học có thể:

- Xây dựng vòng đời tiêu chuẩn kỹ thuật từ đề xuất tới ngừng áp dụng.
- Phân biệt ngoại lệ, deviation, risk acceptance và emergency override.
- Đánh giá ngoại lệ theo phạm vi, rủi ro, compensating controls và thời hạn.
- Thiết kế luồng phê duyệt có owner, người chịu trách nhiệm rủi ro và audit trail.
- Quản lý thay đổi tiêu chuẩn với RFC, impact analysis, versioning và migration plan.
- Công bố tiêu chuẩn và trạng thái tuân thủ qua Software Catalog, TechDocs và portal plugin.
- Cập nhật Software Templates để tạo service mới theo chuẩn hiện hành.
- Lập kế hoạch deprecation cho API, plugin, template, action, annotation, workflow và tiêu chuẩn cũ.
- Đo adoption, exception debt, migration progress và tác động tới developer experience.
- Tổ chức review, communication, rollback và cleanup theo một quy trình có thể lặp lại.

## 1. Phạm vi và nguyên tắc quản trị

Quản trị nền tảng không chỉ là viết một tài liệu quy định. Một tiêu chuẩn chỉ có hiệu lực khi người dùng biết nó tồn tại, hiểu cách áp dụng, có công cụ để làm đúng và có quy trình xử lý khi không thể tuân thủ.

### 1.1. Ba loại quyết định

| Loại quyết định | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tiêu chuẩn (standard) | Điều gì phải đúng cho mọi workload thuộc phạm vi? | Service production phải khai báo owner và có health endpoint |
| Ngoại lệ (exception) | Trường hợp nào được phép khác tiêu chuẩn, trong bao lâu và ai nhận rủi ro? | Workload legacy chưa thể chuyển sang identity federation |
| Ngừng tính năng (deprecation/retirement) | Khi nào một capability cũ không còn được khuyến nghị hoặc không còn được hỗ trợ? | Template v1 ngừng nhận dự án mới sau ngày công bố |

Ba quyết định liên quan nhưng không thay thế nhau. Ngoại lệ không phải cách âm thầm sửa tiêu chuẩn; deprecation không tự động thu hồi ngoại lệ; thay đổi tiêu chuẩn không có nghĩa mọi service hiện hữu phải migrate ngay trong cùng một ngày.

### 1.2. Nguyên tắc nền tảng

1. **Rõ phạm vi:** tiêu chuẩn nêu đối tượng áp dụng, environment, loại workload và các trường hợp không thuộc phạm vi.
2. **Có lý do:** mỗi yêu cầu gắn với mục tiêu như bảo mật, độ tin cậy, khả năng vận hành, chi phí hoặc trải nghiệm phát triển.
3. **Có owner:** mỗi tiêu chuẩn, ngoại lệ và tính năng có người chịu trách nhiệm.
4. **Có bằng chứng:** tuân thủ được xác minh bằng metadata, cấu hình, pipeline hoặc kiểm tra vận hành.
5. **Ngoại lệ có hạn:** ngoại lệ có ngày hết hạn và kế hoạch thoát.
6. **Thay đổi có lộ trình:** tiêu chuẩn mới có đánh giá tác động, migration guidance và thời gian chuyển tiếp.
7. **Ngừng có trách nhiệm:** deprecation đi kèm thông báo, lựa chọn thay thế, hỗ trợ và điều kiện removal.
8. **Tự động hóa vừa đủ:** tự động hóa kiểm tra lặp lại được; không biến mọi quyết định ngữ cảnh thành một rule cứng thiếu khả năng giải thích.
9. **Không che giấu rủi ro:** dashboard phải phân biệt compliant, exception-approved, overdue và unknown.
10. **Review theo dữ liệu:** định kỳ xem lại tiêu chuẩn có còn giải quyết đúng vấn đề và có tạo gánh nặng không cần thiết không.

### 1.3. Quản trị không đồng nghĩa với tập trung mọi quyết định

Platform team nên sở hữu baseline, công cụ và quy trình. Service owner chịu trách nhiệm áp dụng tiêu chuẩn trong service của mình. Security, architecture, SRE hoặc data governance tham gia khi ngoại lệ chạm tới lĩnh vực họ quản lý. Quyết định cần được đưa tới đúng người có chuyên môn và quyền chấp nhận rủi ro.

## 2. Mô hình vai trò và trách nhiệm

Một quy trình không rõ vai trò thường tạo ra hai vấn đề: yêu cầu bị treo vì không ai có quyền quyết định, hoặc người thực hiện tự phê duyệt ngoại lệ cho chính mình. Xác định trách nhiệm trước khi đưa workflow vào portal.

### 2.1. Vai trò cốt lõi

| Vai trò | Trách nhiệm |
|---|---|
| Platform owner | Sở hữu roadmap, baseline và trải nghiệm self-service |
| Standard owner | Viết, duy trì, giải thích và đề xuất thay đổi một tiêu chuẩn |
| Service owner | Đảm bảo service tuân thủ, cập nhật metadata và thực hiện migration |
| Exception requester | Mô tả deviation, lý do, phạm vi, thời hạn và biện pháp giảm thiểu |
| Risk owner | Chấp nhận phần rủi ro còn lại trong phạm vi được ủy quyền |
| Security/architecture reviewer | Đánh giá chuyên môn theo domain |
| Change approver | Phê duyệt thay đổi có ảnh hưởng rộng hoặc production |
| Deprecation owner | Điều phối thông báo, migration, support và removal |
| Portal maintainer | Duy trì Catalog, Template, TechDocs và plugin/workflow hiển thị governance |

Một người có thể đảm nhiệm nhiều vai trò ở đội nhỏ, nhưng requester không nên tự phê duyệt ngoại lệ rủi ro cao cho workload của mình. Với quyết định ảnh hưởng bảo mật hoặc dữ liệu nhạy cảm, người có thẩm quyền chấp nhận rủi ro phải được chỉ định rõ.

### 2.2. Ma trận trách nhiệm mẫu

| Hoạt động | Platform | Service owner | Security/Architecture | Change approver |
|---|---|---|---|---|
| Đề xuất tiêu chuẩn | R/A | C | C | I |
| Đánh giá tác động | R | C | C | A với thay đổi lớn |
| Áp dụng tiêu chuẩn | C | R/A | C | I |
| Yêu cầu ngoại lệ | C | R | C | I |
| Đánh giá rủi ro | C | R | R/C | A theo risk tier |
| Phê duyệt ngoại lệ | C | C | C | A hoặc risk owner được ủy quyền |
| Công bố deprecation | R | C | C | A nếu ảnh hưởng rộng |
| Migrate và remove | C | R/A | C | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Ma trận này là ví dụ; tổ chức phải xác định một Accountable cho từng quyết định.

### 2.3. Ownership trong Backstage Catalog

Mỗi component/service cần owner có thể liên hệ và một lifecycle hợp lệ. Owner có thể là group hoặc user tùy mô hình identity. Dùng entity reference nhất quán để portal có thể hiển thị ownership, liên kết tài liệu và định tuyến yêu cầu.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: developer-portal
  description: Internal developer portal
  annotations:
    backstage.io/techdocs-ref: dir:.
    governance.example.com/standard-set: platform-baseline-2026
    governance.example.com/exception-status: none
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-experience
~~~

Các annotation có prefix governance.example.com là metadata minh họa do tổ chức tự định nghĩa; Backstage không tự diễn giải chúng thành workflow ngoại lệ. Plugin hoặc automation cần đọc và kiểm tra các giá trị đó. Không dùng annotation để chứa nội dung nhạy cảm hoặc toàn bộ hồ sơ rủi ro; lưu bản ghi chính thức ở hệ thống có quyền truy cập và audit phù hợp.

## 3. Vòng đời của một tiêu chuẩn

Tiêu chuẩn cần trạng thái và lịch sử phiên bản để developer biết tài liệu nào đang có hiệu lực.

### 3.1. Các trạng thái đề xuất

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Draft | Đang soạn | Có owner và vấn đề cần giải quyết |
| Proposed | Đã gửi review | Có phạm vi, rationale và impact analysis |
| Accepted | Đã được chấp thuận | Review/approval hoàn tất |
| Active | Đang áp dụng | Có ngày hiệu lực và cách kiểm tra |
| Deprecated | Không khuyến nghị cho trường hợp mới | Có thông báo, replacement và deadline |
| Retired | Không còn áp dụng hoặc hỗ trợ | Đã xử lý workload/consumer còn lại |
| Superseded | Được thay bởi standard khác | Có liên kết tới tiêu chuẩn thay thế |

Không nên dùng một field status duy nhất cho mọi ý nghĩa. Trạng thái phê duyệt, trạng thái hiệu lực và trạng thái migration có thể là ba chiều khác nhau. Ví dụ, một standard version có thể đã Accepted nhưng ngày effective còn ở tương lai.

### 3.2. Nội dung tối thiểu của standard

Một tiêu chuẩn tốt nên có:

- ID ổn định và title.
- Owner/team.
- Mục đích và rủi ro cần giảm.
- Phạm vi áp dụng và các trường hợp loại trừ.
- Yêu cầu bắt buộc (MUST), khuyến nghị (SHOULD) và tùy chọn (MAY).
- Ví dụ cấu hình hợp lệ và không hợp lệ.
- Cách kiểm tra tuân thủ.
- Cách xin ngoại lệ.
- Version, ngày công bố và ngày hiệu lực.
- Tiêu chuẩn trước đó và tài liệu thay thế nếu có.
- Change log và lịch review tiếp theo.

### 3.3. Phân biệt MUST, SHOULD và MAY

- **MUST:** yêu cầu bắt buộc để đạt baseline; vi phạm cần remediation hoặc exception được duyệt.
- **SHOULD:** mặc định nên làm; có thể chọn cách khác nếu giải thích trade-off.
- **MAY:** lựa chọn được hỗ trợ, không phải điều kiện tuân thủ.

Không viết mọi điều thành MUST. Nếu tất cả đều bắt buộc, standard sẽ khó thích ứng và exception queue sẽ trở thành nơi xử lý mọi khác biệt nhỏ.

### 3.4. Versioning

Dùng version rõ ràng cho tiêu chuẩn có contract hoặc kiểm tra tự động:

- Patch: sửa lỗi diễn đạt, ví dụ hoặc link mà không thay đổi yêu cầu.
- Minor: thêm hướng dẫn hoặc yêu cầu tương thích, không phá vỡ cách tuân thủ hiện tại.
- Major: thay đổi yêu cầu, phạm vi hoặc bằng chứng khiến workload hiện tại phải migrate.

Đây là quy ước versioning gợi ý, không phải SemVer bắt buộc cho mọi tài liệu. Mỗi lần thay đổi phải ghi rõ liệu compliance check có thay đổi hay không.

## 4. Xây dựng danh mục tiêu chuẩn trong Backstage

Backstage Software Catalog là nơi khám phá component và ownership; TechDocs là nơi lưu hướng dẫn; Templates giúp tạo ra cấu hình đúng ngay từ đầu. Kết hợp chúng để giảm khoảng cách giữa chính sách và thao tác thực tế.

### 4.1. Cấu trúc danh mục

Có thể tổ chức tài liệu governance theo nhóm:

| Nhóm | Nội dung |
|---|---|
| Security baseline | Identity, secret, dependency, vulnerability và access |
| Service baseline | Owner, lifecycle, health, logging, SLO và runbook |
| Delivery baseline | CI/CD, artifact provenance, rollout và rollback |
| Documentation baseline | TechDocs, ownership docs và operational runbook |
| Data baseline | Classification, retention, migration và access |
| Plugin/integration baseline | API contract, credentials, permission và support |

### 4.2. Liên kết standard với Catalog entity

Dùng annotation hoặc link metadata để trỏ từ Component tới standard set, exception record và remediation guide. Giữ Catalog entity gọn; nội dung đầy đủ nằm trong TechDocs hoặc hệ thống governance có phân quyền.

Ví dụ annotation:

~~~yaml
metadata:
  annotations:
    governance.example.com/standard-set: platform-baseline-2026
    governance.example.com/standard-version: "2.1"
    governance.example.com/compliance-report: https://governance.example.com/components/developer-portal
    governance.example.com/exception-record: https://governance.example.com/exceptions/EXC-1042
~~~

Đường dẫn trên là ví dụ. Không đưa URL nội bộ chưa được kiểm soát vào entity nếu người dùng ngoài phạm vi được phép có thể đọc được.

### 4.3. Software Templates tạo baseline đúng

Template nên:

- Tạo catalog-info.yaml có owner, system và lifecycle.
- Thêm TechDocs cấu trúc cơ bản.
- Thêm CI pipeline và security scanning phù hợp.
- Tạo health endpoint, logging và telemetry mặc định.
- Thêm CODEOWNERS hoặc cơ chế review.
- Khởi tạo các annotation/link governance cần thiết.
- Gắn tài liệu cách xin exception khi template không phù hợp.

Template không nên nhúng một bản copy tiêu chuẩn tĩnh vào mọi repository rồi để chúng lỗi thời. Dùng versioned template, reference tới standard hiện hành và cơ chế kiểm tra drift.

### 4.4. TechDocs làm nguồn hướng dẫn

Mỗi standard cần trang TechDocs dễ tìm với:

- Mục tiêu, phạm vi và phiên bản.
- Hướng dẫn tuân thủ theo từng loại service.
- Ví dụ cấu hình.
- Lệnh hoặc pipeline check.
- Cách xử lý false positive.
- Luồng exception.
- Change log và lịch deprecation.

Nếu TechDocs build từ repository, bảo đảm navigation, owner và link tới nguồn chính thức luôn đúng. Khi tiêu chuẩn thay đổi, cập nhật ví dụ/template/check cùng đợt để tránh documentation drift.

### 4.5. Plugin governance

Một plugin riêng có thể hiển thị:

- Standard set và version áp dụng cho component.
- Compliance state và thời điểm kiểm tra.
- Exception đang hiệu lực, owner và expiry.
- Các finding cần remediation.
- Deprecation notice liên quan component.
- Nút tạo request hoặc liên kết tới workflow phê duyệt.

Plugin nên lấy trạng thái từ nguồn dữ liệu chính thức qua API có authentication/authorization. Không biến frontend state thành nguồn quyết định hoặc cho phép sửa risk approval chỉ bằng một request không được xác thực.

## 5. Quản lý ngoại lệ

Ngoại lệ là quyết định có kiểm soát cho phép một workload không đáp ứng một hoặc nhiều yêu cầu trong một khoảng thời gian. Ngoại lệ không phải là miễn trừ vô thời hạn và cũng không xóa trách nhiệm của service owner.

### 5.1. Khi nào nên xin exception?

Một số trường hợp hợp lý:

- Workload legacy không thể đáp ứng chuẩn mới trước deadline vì phụ thuộc vendor.
- Ràng buộc pháp lý hoặc data residency yêu cầu cách triển khai khác.
- Thiết bị/edge environment không hỗ trợ baseline chung.
- Migration có nguy cơ downtime vượt change window.
- Một control thay thế cung cấp mức bảo vệ tương đương hoặc tốt hơn.

Không dùng exception để né công việc bảo trì thông thường, thiếu owner, bỏ qua review hoặc tránh khắc phục một lỗi đã biết mà không có kế hoạch.

### 5.2. Thông tin bắt buộc trong request

| Trường | Mục đích |
|---|---|
| Exception ID | Định danh duy nhất |
| Requester và service owner | Người yêu cầu và người chịu trách nhiệm |
| Catalog entity refs | Service/component bị ảnh hưởng |
| Standard ID/version | Yêu cầu nào không thể đáp ứng |
| Deviation | Mô tả chính xác điều khác biệt |
| Business/technical rationale | Vì sao cần ngoại lệ |
| Scope | Environment, region, data class, endpoint hoặc workload |
| Risk assessment | Threat, likelihood, impact và residual risk |
| Compensating controls | Biện pháp thay thế đang áp dụng |
| Expiry date | Ngày hết hiệu lực |
| Remediation plan | Các bước và milestone để thoát ngoại lệ |
| Evidence | Logs, scan, architecture review hoặc test |
| Approvers | Người đánh giá và người chấp nhận rủi ro |

Request không có scope hoặc expiry chưa đủ điều kiện để duyệt.

### 5.3. Đánh giá rủi ro

Có thể dùng ma trận đơn giản:

| Mức | Đặc điểm | Phê duyệt gợi ý |
|---|---|---|
| Low | Tác động nhỏ, không ảnh hưởng dữ liệu nhạy cảm hoặc security boundary | Standard owner |
| Medium | Ảnh hưởng một service hoặc control vận hành, có compensating control rõ | Platform owner và service owner |
| High | Có thể ảnh hưởng production availability, integrity hoặc access boundary | Domain risk owner/Security và change approver |
| Critical | Có nguy cơ nghiêm trọng tới dữ liệu, tenant isolation, compliance hoặc toàn nền tảng | Quy trình risk acceptance cấp cao; có thể từ chối |

Mức rủi ro không nên chỉ tính bằng một phép nhân likelihood × impact rồi tự động phê duyệt. Cần xét threat scenario, phạm vi phơi nhiễm, khả năng phát hiện, khả năng khôi phục và mức độ hiệu quả của compensating controls.

### 5.4. Compensating controls

Nếu service chưa thể đáp ứng standard, có thể áp dụng biện pháp giảm rủi ro tạm thời:

- Network segmentation hoặc allowlist.
- Giới hạn quyền bằng least privilege.
- Tăng logging/alerting và review truy cập.
- Giảm data sensitivity hoặc loại bỏ dữ liệu không cần thiết.
- Rate limit và quota.
- Backup/restore test bổ sung.
- Manual approval cho thao tác đặc quyền.
- Isolate workload khỏi public ingress.

Compensating control cần có owner, cách kiểm chứng và thời hạn. Một câu như “theo dõi chặt hơn” không phải control có thể audit nếu không chỉ ra metric, alert, người trực và ngưỡng phản ứng.

### 5.5. Quy trình phê duyệt

1. Service owner tạo request và liên kết Catalog entity.
2. Standard owner xác minh đúng yêu cầu và phiên bản.
3. Reviewer chuyên môn đánh giá threat, impact và compensating control.
4. Risk owner quyết định accept, reject hoặc yêu cầu thêm bằng chứng.
5. Nếu được duyệt, ghi expiry, remediation milestone và review date.
6. Công bố trạng thái trong portal theo quyền truy cập.
7. Nhắc owner trước expiry.
8. Khi hết hạn, đóng, gia hạn có review mới hoặc chuyển sang escalation.

Người phê duyệt phải có thẩm quyền theo loại rủi ro. Việc một request được tạo hoặc gắn nhãn Approved trong Catalog không tự chứng minh rằng phê duyệt hợp lệ đã xảy ra.

### 5.6. Trạng thái exception

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang chuẩn bị |
| Submitted | Đã gửi |
| In review | Đang đánh giá |
| Approved | Đã duyệt và có expiry |
| Rejected | Bị từ chối |
| Remediation | Đang thực hiện kế hoạch thoát |
| Expired | Đã quá hạn |
| Closed | Đã đáp ứng standard hoặc không còn áp dụng |
| Revoked | Bị thu hồi trước hạn |

Approved không đồng nghĩa permanent. Một exception không có expiry là dữ liệu governance không hợp lệ.

### 5.7. Gia hạn

Gia hạn là một quyết định mới, không phải thao tác kéo dài ngày cũ một cách tự động. Requester cần:

- Cập nhật tình trạng remediation và lý do chưa hoàn tất.
- Nêu rủi ro mới phát sinh.
- Chứng minh compensating controls vẫn hoạt động.
- Đề xuất expiry mới và milestone cụ thể.
- Có approver phù hợp với risk tier hiện tại.

Nếu ngoại lệ liên tục được gia hạn, standard owner nên xem lại tính khả thi của tiêu chuẩn hoặc đầu tư một migration path dùng chung. Không biến ngoại lệ thành một tiêu chuẩn ngầm.

### 5.8. Phân biệt deviation, exception, waiver và risk acceptance

Các tổ chức có thể dùng từ ngữ khác nhau, nhưng workflow cần phân biệt sự kiện vi phạm với quyết định cho phép và quyết định nhận rủi ro:

| Khái niệm | Ý nghĩa | Có cho phép tiếp tục không? |
|---|---|---|
| Deviation | Thực tế workload khác yêu cầu của standard | Không tự tạo quyền miễn trừ |
| Exception | Quyết định có thời hạn cho phép deviation trong scope đã duyệt | Có, trong đúng scope và thời hạn |
| Waiver | Hồ sơ miễn trừ chính thức theo policy của tổ chức; thường ghi requirement được miễn và điều kiện | Chỉ khi người có thẩm quyền phê duyệt |
| Risk acceptance | Quyết định của risk owner chấp nhận residual risk sau khi xem controls | Chấp nhận rủi ro không tự thay thế các approval hoặc nghĩa vụ pháp lý khác |
| Emergency override | Biện pháp tạm thời để xử lý incident hoặc giảm tác động ngay | Chỉ trong phạm vi emergency policy, phải có expiry và hậu kiểm |

Một deviation được phát hiện bởi scanner chưa phải exception. Một risk owner nói rằng họ chấp nhận rủi ro cũng chưa đủ nếu standard yêu cầu approval của security hoặc regulator. Waiver và exception có thể là hai tên cho cùng một workflow trong một tổ chức; điều quan trọng là định nghĩa rõ authority, scope, expiry và audit.

### 5.9. Emergency exception và override

Emergency override dùng khi cần hành động trước quy trình review thông thường, ví dụ tạm cho phép một integration hoạt động để phục hồi dịch vụ hoặc tạm cô lập một control gây false positive nghiêm trọng. Đây không phải con đường rút ngắn tùy tiện cho mọi request.

Quy trình tối thiểu:

1. Người có quyền emergency ghi incident ID, lý do, scope và hành động cần thực hiện.
2. Chọn thời hạn ngắn nhất phù hợp với việc khống chế incident; không để override không có expiry.
3. Áp dụng compensating control và theo dõi liên tục trong thời gian override.
4. Ghi actor, timestamp, before/after state và evidence vào audit log.
5. Thông báo risk owner và standard owner theo emergency policy.
6. Hậu kiểm sau incident: xác định residual risk, quyết định revoke/convert thành exception chính thức hoặc đóng.
7. Nếu cần tiếp tục sau thời hạn emergency, tạo exception thông thường với review và approval đầy đủ.

Nếu không thể ghi nhận trên portal trong lúc incident, lưu evidence ở incident system đã được phê duyệt và đồng bộ lại khi hệ thống phục hồi. Không xem một thay đổi thủ công không có audit là emergency override hợp lệ.

## 6. Ví dụ bản ghi ngoại lệ

Ví dụ dưới đây mô tả một service legacy chưa thể chuyển identity provider trong thời hạn hiện tại:

~~~yaml
apiVersion: governance.example.com/v1
kind: StandardException
metadata:
  id: EXC-1042
  title: Temporary identity integration deviation
spec:
  component: component:default/legacy-billing
  standard:
    id: SEC-IDENTITY-004
    version: "3.0"
    requirement: workload-identity-federation
  requester: user:default/alex
  serviceOwner: group:default/billing-team
  scope:
    environments:
      - production
    regions:
      - region-a
  rationale: Vendor integration requires a staged migration.
  risk:
    tier: high
    residualRisk: medium
  compensatingControls:
    - id: network-allowlist
      owner: group:default/platform-security
      evidence: https://evidence.example.com/EXC-1042/network
    - id: credential-rotation
      owner: group:default/billing-team
      frequency: 30d
  remediation:
    plan: Migrate to federated workload identity.
    milestones:
      - date: 2027-01-15
        action: Complete vendor compatibility test
      - date: 2027-02-15
        action: Migrate production workload
  approval:
    status: approved
    riskOwner: group:default/security-risk-owners
    approvedAt: 2026-12-01
  expiresAt: 2027-03-01
~~~

Schema trên là ví dụ khái niệm để thiết kế API hoặc workflow; Backstage không tự nhận kind StandardException này nếu chưa cài catalog processor/plugin và schema tương ứng. Các URL evidence là ví dụ. Hệ thống thực tế cần xác thực quyền đọc, kiểm tra entity reference và audit mọi thay đổi.

## 7. Thay đổi tiêu chuẩn kỹ thuật

Tiêu chuẩn cần thay đổi khi threat model, cloud service, framework, luật, chi phí hoặc cách vận hành thay đổi. Nhưng một thay đổi có thể ảnh hưởng hàng trăm component. Cần quy trình RFC để biết ai bị ảnh hưởng và họ cần làm gì.

### 7.1. Khi nào cần RFC?

- Thay đổi MUST/SHOULD.
- Thay đổi baseline security hoặc identity.
- Thay đổi yêu cầu CI/CD, artifact signing hoặc deployment.
- Thay đổi metadata bắt buộc trong Catalog.
- Thay đổi cấu trúc Software Template hoặc quy trình bootstrap.
- Ngừng API/plugin/action hoặc công cụ được nhiều đội sử dụng.
- Thay đổi tạo migration workload hoặc downtime đáng kể.

Sửa lỗi chính tả hoặc link không thay đổi contract có thể dùng editorial change đơn giản, nhưng vẫn nên ghi changelog.

### 7.2. Cấu trúc RFC

Một RFC nên nêu:

1. Problem statement và evidence.
2. Mục tiêu, non-goals và nguyên tắc.
3. Standard hiện tại và giới hạn của nó.
4. Proposed change và lựa chọn đã cân nhắc.
5. Security, privacy, reliability, cost và developer experience impact.
6. Danh sách component/team bị ảnh hưởng.
7. Compatibility và migration strategy.
8. Tooling/Template/TechDocs/plugin changes.
9. Rollout, rollback và success criteria.
10. Owner, approver, timeline và communication plan.

### 7.3. Impact analysis từ Catalog

Software Catalog có thể giúp tìm các component có owner, system, lifecycle, tags và annotation liên quan. Trước khi đổi standard:

- Xác định entity nào thuộc phạm vi.
- Tìm owner và group chịu trách nhiệm.
- Phân biệt production, experimental, deprecated và archived.
- Xác định template hoặc plugin nào tạo ra pattern cũ.
- Kiểm tra dependency hoặc integration dùng contract sắp thay đổi.
- Ghi nhận component thiếu metadata; đây là unknown, không mặc định compliant.

Catalog phản ánh dữ liệu đã ingest. Nếu metadata không đầy đủ hoặc entity chưa được đăng ký, impact analysis có thể thiếu. Bổ sung inventory từ CI, cloud account hoặc runtime telemetry nếu cần.

### 7.4. Compatibility assessment

Đánh giá thay đổi theo các lớp:

| Lớp | Câu hỏi |
|---|---|
| Catalog | Entity schema, owner, lifecycle hoặc annotation có thay đổi không? |
| Template | Template cũ còn tạo output hợp lệ không? |
| TechDocs | Navigation, plugin hoặc build requirement có đổi không? |
| Plugin/API | Endpoint, permission, event hoặc data contract có breaking không? |
| Identity | Group mapping, token claim hoặc role binding có đổi không? |
| CI/CD | Pipeline, secret, runner hoặc artifact policy có đổi không? |
| Runtime | Resource, probe, network hoặc deployment config có đổi không? |
| Data | Schema, retention, encryption hoặc migration có ảnh hưởng không? |

### 7.5. Phân loại thay đổi

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Editorial | Sửa diễn đạt/link | Review nhẹ, ghi changelog |
| Non-breaking | Thêm hướng dẫn hoặc kiểm tra optional | Công bố và cập nhật tooling |
| Breaking | Thay required metadata hoặc auth contract | RFC, migration window, compatibility bridge |
| Security emergency | Thu hồi một integration dễ bị khai thác | Emergency change, containment, post-review |

### 7.6. Thời gian chuyển tiếp

Đặt deadline theo khả năng migrate thực tế, không chọn một khoảng thời gian giống nhau cho mọi service. Xem xét:

- Số component bị ảnh hưởng và số team.
- Release cadence và change freeze.
- Độ phức tạp của migration.
- Tác động tới customer/data.
- Hỗ trợ từ platform team.
- Khả năng tự động hóa và rollback.

Trong giai đoạn chuyển tiếp, có thể chấp nhận cả standard version cũ và mới nếu có deadline và trạng thái rõ. Không nên duy trì hai baseline vô thời hạn.

## 8. Quy trình thay đổi tiêu chuẩn từ đề xuất tới áp dụng

### 8.1. Đề xuất và review

1. Standard owner tạo RFC.
2. Xác định mục tiêu và evidence.
3. Query Catalog để lập danh sách component/team bị ảnh hưởng.
4. Mời Security, SRE, Architecture và service owner liên quan review.
5. Ghi ý kiến, quyết định và trade-off.
6. Chọn effective date, migration window và deprecation date.

### 8.2. Chuẩn bị công cụ

Trước khi standard mới có hiệu lực:

- Cập nhật Software Template để tạo cấu hình mới đúng chuẩn.
- Cập nhật TechDocs, runbook và example repo.
- Cập nhật policy/check trong CI hoặc catalog validation.
- Cập nhật plugin hiển thị trạng thái và hướng dẫn remediation.
- Tạo dashboard adoption và exception.
- Kiểm thử rule với cả compliant, non-compliant và false-positive case.

Không bật enforcement trên toàn fleet trước khi test rule và chuẩn bị quy trình xử lý finding.

### 8.3. Rollout theo wave

Một cách triển khai:

1. Internal platform services.
2. Pilot teams đại diện cho nhiều loại workload.
3. Các service mới tạo từ Template.
4. Production services có migration đơn giản.
5. Legacy/regulated/high-dependency services.

Mỗi wave cần owner, completion criteria và cách escalation. Wave sau chỉ bắt đầu khi tooling, docs và support đủ đáp ứng.

### 8.4. Enforcement theo mức độ

| Giai đoạn | Cách kiểm soát |
|---|---|
| Informational | Hiển thị trạng thái và hướng dẫn |
| Advisory | Cảnh báo trong portal/CI nhưng chưa block |
| Required for new services | Chặn tạo mới nếu thiếu điều kiện |
| Required at release | Pipeline không promote nếu finding chưa xử lý |
| Runtime enforcement | Policy ngăn cấu hình/hành vi không an toàn |

Chọn mức enforcement theo rủi ro. Một policy bảo mật nghiêm trọng có thể cần block sớm; một thay đổi documentation thường chỉ cần advisory. Với exception được duyệt, enforcement phải kiểm tra exception hợp lệ, scope và expiry thay vì bỏ qua toàn bộ control.

### 8.5. Đánh giá sau triển khai

Sau effective date, xem:

- Bao nhiêu component đã migrate.
- Finding nào false positive.
- Bao nhiêu exception mới được tạo.
- Thời gian xử lý remediation.
- Template adoption.
- Tác động tới lead time và failure rate.
- Số team cần hỗ trợ ngoài dự kiến.

Nếu standard làm giảm an toàn hoặc tạo gánh nặng không tương xứng, standard owner cần sửa hoặc thu hồi thay đổi theo quy trình.

## 9. Kế hoạch deprecation và retirement

Deprecation là thông báo một capability không còn được khuyến nghị hoặc sẽ kết thúc hỗ trợ. Retirement/removal là thời điểm capability thực sự bị ngừng. Hai mốc này cần tách biệt để consumer có thời gian migrate.

### 9.1. Những thứ có thể deprecate trong Backstage ecosystem

- API/backend plugin hoặc extension point.
- Software Template và template action.
- Catalog annotation hoặc entity field do tổ chức tự định nghĩa.
- TechDocs plugin, generator hoặc publishing workflow.
- CI action, pipeline template hoặc container base image.
- Identity provider integration hoặc permission policy.
- Standard version hoặc quy trình cũ.
- Scheduled task, data source hoặc external integration.

### 9.2. Metadata của deprecation notice

Mỗi notice cần:

- Deprecation ID và capability bị ảnh hưởng.
- Owner và lý do.
- Ngày công bố.
- Ngày ngừng khuyến nghị.
- Ngày ngừng hỗ trợ (nếu khác).
- Ngày removal dự kiến.
- Replacement và migration guide.
- Consumer/component bị ảnh hưởng.
- Compatibility bridge nếu có.
- Kênh hỗ trợ và escalation.

### 9.3. Các giai đoạn deprecation

| Giai đoạn | Hành động |
|---|---|
| Announced | Công bố lý do, phạm vi, replacement và timeline |
| Migration available | Cung cấp tool, docs, template và hỗ trợ |
| Deprecated | Không khuyến nghị dùng cho workload mới; cảnh báo consumer hiện hữu |
| Sunset scheduled | Công bố ngày ngừng hỗ trợ và điều kiện removal |
| Read-only/frozen | Không nhận feature mới; chỉ xử lý bug/security theo policy |
| Retired | Ngừng phục vụ hoặc xóa capability |
| Archived | Lưu tài liệu, decision và artifact cần audit |

Không xóa một API hoặc Template ngay khi gắn nhãn deprecated. Phải biết consumer nào còn sử dụng và có lộ trình thay thế.

### 9.4. Đo adoption và usage

Không chỉ đếm số repository. Cần biết:

- Template được dùng bao nhiêu lần trong khoảng thời gian.
- API/plugin có request traffic không.
- Action còn xuất hiện trong Scaffolder template nào.
- Annotation còn tồn tại trong Catalog entity nào.
- TechDocs version cũ còn được publish hoặc link tới không.
- Service owner đã acknowledge notice chưa.
- Migration đã hoàn tất ở production chưa.

Kết hợp static search, Catalog inventory, CI scan, runtime telemetry và log. Không dùng một nguồn dữ liệu duy nhất nếu nó không bao phủ tất cả consumer.

### 9.5. Không còn usage chưa đủ để remove

Một capability có thể ít được dùng nhưng vẫn cần cho một workflow định kỳ hoặc disaster recovery. Trước removal, xác minh:

- Đã qua ít nhất một chu kỳ sử dụng quan trọng.
- Không còn consumer ẩn hoặc batch job.
- Owner đã xác nhận.
- Backup/export hoặc archive đã hoàn tất.
- Security/legal retention được đáp ứng.
- Rollback hoặc restore plan đã được cân nhắc.

## 10. Kế hoạch ngừng một Software Template hoặc plugin

Ví dụ tổ chức có Template v1 tạo service thiếu owner và không có TechDocs. Template v2 bổ sung metadata, CI và tài liệu vận hành.

### 10.1. Giai đoạn thông báo

1. Đánh dấu Template v1 deprecated trong danh mục/template docs.
2. Đặt v2 làm lựa chọn mặc định cho project mới.
3. Gửi notice tới owner của repository tạo từ v1 nếu có inventory.
4. Công bố migration guide và office hours.
5. Đặt ngày ngừng nhận project mới.

### 10.2. Giai đoạn migrate

- Cập nhật catalog-info.yaml với owner/system/lifecycle.
- Bổ sung TechDocs và runbook.
- Cập nhật pipeline theo template mới.
- Thay action hoặc dependency đã bị deprecate.
- Chạy compliance check và sửa finding.
- Ghi nhận component đã migrate trong Catalog/governance service.

### 10.3. Giai đoạn sunset

- Chặn tạo repository mới từ Template v1.
- Giữ template read-only hoặc archived trong khoảng hỗ trợ đã công bố.
- Theo dõi consumer còn lại và exception.
- Xác minh không còn pipeline phụ thuộc action cũ.
- Remove Template v1 sau khi đạt điều kiện.

### 10.4. Plugin/API removal

Với plugin hoặc API:

- Xác định route, permission, config key và data store bị ảnh hưởng.
- Kiểm tra frontend và backend consumer.
- Cung cấp API version mới hoặc adapter nếu cần.
- Log usage theo client/consumer ở mức privacy phù hợp.
- Tạo migration guide và contract test.
- Dừng nhận consumer mới trước removal.
- Lưu dữ liệu cần audit trước khi drop schema hoặc archive.

## 11. Ví dụ bản ghi deprecation

~~~yaml
apiVersion: governance.example.com/v1
kind: DeprecationNotice
metadata:
  id: DEP-2026-014
  title: Software Template v1 retirement
spec:
  capability:
    type: software-template
    name: service-template-v1
    version: "1.x"
  owner: group:default/platform-engineering
  status: announced
  announcedAt: 2026-12-01
  deprecatedAt: 2027-01-15
  newUsageBlockedAt: 2027-02-01
  removalAt: 2027-04-01
  replacement:
    name: service-template-v2
    docs: https://portal.example.com/docs/default/Component/service-template-v2
  migration:
    guide: https://portal.example.com/docs/default/Component/template-v1-migration
    supportChannel: "#platform-help"
  successCriteria:
    - all-production-components-have-owner
    - all-active-components-have-techdocs
    - no-template-v1-consumers
~~~

Đây là cấu trúc minh họa. Tổ chức cần định nghĩa schema, workflow và quyền ghi tương ứng. Ngày tháng trong ví dụ chỉ minh họa một timeline; thời hạn thật phải được phê duyệt và truyền thông trước.

## 12. Đưa governance vào trải nghiệm self-service

Developer không nên phải đọc nhiều tài liệu rồi tự đoán bước tiếp theo. Portal có thể biến tiêu chuẩn thành một luồng hành động có hướng dẫn.

### 12.1. Trên trang Component

Hiển thị:

- Owner, system, lifecycle và TechDocs.
- Standard set/version áp dụng.
- Compliance state: compliant, finding, approved exception hoặc unknown.
- Finding cần xử lý và hướng dẫn.
- Exception ID, expiry và remediation milestone.
- Deprecation notice liên quan.

Unknown phải hiển thị rõ. Thiếu dữ liệu không được tự động coi là compliant.

### 12.2. Trong Software Template

Template có thể:

- Yêu cầu owner/team và system.
- Sinh catalog-info theo schema.
- Thêm TechDocs và CI mặc định.
- Gắn baseline version.
- Chạy validation trước khi publish repository.
- Tạo issue hoặc task remediation khi thiếu thông tin.

Không tự động tạo exception chỉ vì người dùng bỏ trống một trường. Nếu Template không thể đáp ứng standard, hãy yêu cầu user chọn lý do và mở workflow exception có review.

### 12.3. Trong TechDocs

Tài liệu nên có:

- Standard hiện hành và version.
- Ví dụ áp dụng.
- Những thay đổi gần đây.
- Các standard đã deprecated.
- Link tới exception request.
- Link tới migration guide và support channel.

### 12.4. Trong plugin governance

Plugin có thể hiển thị trạng thái và khởi tạo request, nhưng nguồn quyết định phải là backend service có authentication, authorization và audit. Backend cần kiểm tra:

- Người gửi có quyền trên component/exception không.
- Standard ID/version có tồn tại và đang hiệu lực không.
- Expiry có nằm trong policy cho phép không.
- Approver có đúng risk role không.
- Evidence URL có thể truy cập theo policy không.
- Transition có hợp lệ với trạng thái hiện tại không.

### 12.5. Permission và identity

Dùng identity của Backstage để xác định user/group, nhưng phải map role tới quyền governance một cách rõ ràng. Không suy ra quyền phê duyệt chỉ từ việc user là owner của component. Owner có thể yêu cầu ngoại lệ nhưng người chấp nhận risk có thể là role khác.

Khi group membership thay đổi, quyền cần được cập nhật theo source of truth. Audit log nên lưu actor, role/claim đã dùng, thời điểm và decision để truy vết sau này.

## 13. Tự động hóa compliance và drift detection

Governance hiệu quả cần kiểm tra thường xuyên và phản hồi có thể hành động.

### 13.1. Các lớp kiểm tra

| Lớp | Ví dụ | Khi chạy |
|---|---|---|
| Template validation | Owner, lifecycle, TechDocs skeleton | Khi tạo service |
| Repository CI | catalog-info schema, required files, security config | Pull request |
| Catalog processor | Entity validity và relation | Ingestion/refresh |
| Runtime inventory | Image, deployment, network, identity | Theo lịch hoặc event |
| Governance service | Exception validity, expiry, standard version | Theo lịch và khi mở portal |
| Release gate | Finding nghiêm trọng, exception hết hạn | Trước production promotion |

### 13.2. Finding có thể hành động

Một finding nên có:

- Rule ID và standard version.
- Component entity reference.
- Severity/risk.
- Bằng chứng và thời điểm kiểm tra.
- Hướng dẫn sửa.
- Owner.
- Due date hoặc policy SLA.
- Exception link nếu có.

Tránh hiển thị lỗi chung chung như “not compliant” mà không có evidence và remediation.

### 13.3. Drift detection

Một service có thể tuân thủ lúc tạo nhưng drift sau đó vì config thủ công, pipeline cũ hoặc plugin integration. Kết hợp:

- Git repository scan.
- Catalog entity metadata.
- Runtime/cloud inventory.
- CI policy result.
- Secret/identity configuration state.
- Version và artifact provenance.

Mỗi nguồn cần freshness timestamp. Dữ liệu stale hoặc collector lỗi phải được thể hiện là unknown, không phải pass.

### 13.4. Không block mọi thứ ngay từ đầu

Trước khi bật hard enforcement:

1. Chạy ở audit-only mode.
2. Đo false positive và coverage.
3. Sửa rule hoặc docs.
4. Thông báo team bị ảnh hưởng.
5. Bắt đầu enforcement cho service mới.
6. Mở rộng tới production sau migration window.

Với critical security control, có thể cần enforcement sớm hơn, nhưng vẫn phải có quy trình emergency exception và người trực xử lý false positive.

## 14. Theo dõi exception debt và adoption

Ngoại lệ là một loại nợ quản trị. Nếu số lượng hoặc tuổi ngoại lệ tăng, có thể tiêu chuẩn không thực tế, tooling thiếu hoặc các đội không có nguồn lực migration.

### 14.1. Metric gợi ý

| Metric | Cách hiểu |
|---|---|
| Active exceptions | Số ngoại lệ còn hiệu lực |
| Expired exceptions | Số ngoại lệ quá hạn chưa đóng |
| Exception age | Tuổi ngoại lệ từ ngày duyệt |
| Renewal rate | Tỷ lệ ngoại lệ được gia hạn |
| High-risk exception count | Ngoại lệ rủi ro cao còn mở |
| Remediation completion | Milestone đã hoàn tất |
| Standard adoption | Tỷ lệ component trong scope đã đạt |
| Unknown coverage | Tỷ lệ component chưa đủ dữ liệu đánh giá |
| Template adoption | Tỷ lệ service mới dùng template hiện hành |
| Deprecation migration | Tỷ lệ consumer đã chuyển khỏi capability cũ |

### 14.2. Phân tích theo owner và standard

Nhóm exception theo:

- Standard ID/version.
- Service owner/team.
- Risk tier.
- Environment/region.
- Reason category.
- Expiry bucket.

Nếu nhiều team cùng xin một ngoại lệ cho cùng một standard, có thể cần sửa standard hoặc cung cấp platform capability hỗ trợ. Nếu chỉ một service liên tục gia hạn, cần xem lại remediation plan và ownership.

### 14.3. Tránh KPI sai

Không đặt mục tiêu “zero exception” bằng mọi giá. Điều đó có thể khiến team che giấu deviation hoặc không báo cáo rủi ro. Mục tiêu tốt hơn là exception có owner, thời hạn, risk acceptance hợp lệ, compensating control được xác minh và remediation tiến triển.

Tương tự, không đo thành công deprecation chỉ bằng số capability đã xóa. Đo số consumer đã migrate, lỗi sau migration và mức độ sử dụng replacement.

## 15. Audit, security và data protection

Governance record có thể chứa thông tin về lỗ hổng, kiến trúc, dependency, data classification hoặc kiểm soát bảo mật. Phải bảo vệ cả dữ liệu lẫn quyền thay đổi trạng thái.

### 15.1. Audit event

Ghi nhận:

- Actor và identity/group context.
- Hành động và object ID.
- Giá trị trước/sau hoặc diff.
- Thời điểm và request/correlation ID.
- Lý do/ticket.
- Reviewer/approver và quyết định.
- Evidence reference.
- Config/schema version.

Audit log nên append-only hoặc có cơ chế bảo vệ tính toàn vẹn. Không để requester xóa dấu vết của một exception đã bị từ chối.

### 15.2. Bảo vệ evidence

- Không lưu password, token hoặc private key trong exception record.
- Che dữ liệu cá nhân và customer data không cần thiết.
- Dùng link tới evidence repository có RBAC.
- Đặt retention theo policy.
- Ghi ai đã xem hoặc export hồ sơ nhạy cảm nếu yêu cầu.
- Không công khai finding bảo mật chi tiết trên trang Catalog cho mọi người dùng.

### 15.3. Separation of duties

Với rủi ro cao:

- Requester không tự approve.
- Service owner xác nhận kế hoạch remediation.
- Risk owner chấp nhận residual risk.
- Security/architecture reviewer cung cấp đánh giá chuyên môn.
- Change approver xác nhận rollout có kiểm soát.

Emergency action có thể cần quyết định nhanh, nhưng phải audit và review lại sau incident.

## 16. Runbook: tiêu chuẩn mới ảnh hưởng nhiều service

### 16.1. Trước khi công bố

1. Pin standard ID/version và owner.
2. Viết RFC với rationale, scope và compatibility.
3. Query Catalog và các nguồn inventory khác.
4. Phân loại component theo mức độ ảnh hưởng.
5. Kiểm tra Template, TechDocs, plugin và CI policy.
6. Xác định ngày hiệu lực, deadline và exception process.
7. Chuẩn bị migration guide, support channel và dashboard.
8. Kiểm thử rule trên sample compliant/non-compliant/unknown.

### 16.2. Khi công bố

1. Publish standard và changelog.
2. Đặt version mới trong portal.
3. Thông báo tới owner/group bị ảnh hưởng.
4. Bật informational/advisory checks.
5. Tổ chức Q&A/office hours nếu thay đổi rộng.
6. Theo dõi request exception và false positive.

### 16.3. Trong migration window

1. Theo dõi adoption và remediation milestone.
2. Hỗ trợ service owner có dependency khó migrate.
3. Review exception theo risk tier.
4. Cập nhật template/docs khi phát hiện vấn đề.
5. Không gia hạn hàng loạt nếu chưa review.
6. Chuẩn bị enforcement cho wave tiếp theo.

### 16.4. Sau effective date

1. Xác minh compliance theo dữ liệu mới nhất.
2. Escalate expired exception và finding nghiêm trọng.
3. Đánh giá SLO/developer experience.
4. Đóng RFC với kết quả và follow-up.
5. Đặt lịch review tiêu chuẩn.

## 17. Runbook: deprecate một capability

1. Xác định owner và lý do ngừng.
2. Xác định replacement đã sẵn sàng.
3. Thu thập consumer từ Catalog, source scan và runtime telemetry.
4. Phân loại consumer theo mức độ quan trọng.
5. Công bố timeline và migration guide.
6. Ngừng nhận consumer mới.
7. Cung cấp adapter/tooling nếu cần.
8. Theo dõi migration progress và hỗ trợ owner bị chặn.
9. Xác minh không còn usage qua một chu kỳ quan trọng.
10. Lưu/export dữ liệu cần audit.
11. Remove capability theo change window.
12. Theo dõi lỗi sau removal và giữ rollback option nếu khả thi.
13. Archive docs, changelog và decision record.

Nếu phát hiện consumer chưa biết trước removal, dừng bước destructive, đánh giá impact và cập nhật inventory. Không bỏ qua consumer chỉ vì không có owner trong Catalog.

## 18. Ví dụ workflow từ request tới quyết định

Một service muốn giữ credential tĩnh thêm 60 ngày vì nhà cung cấp chưa hỗ trợ workload identity.

**Bước 1 — Request:** service owner tạo exception cho standard SEC-IDENTITY-004, scope chỉ production region A, nêu ngày kết thúc và migration milestone.

**Bước 2 — Review:** security reviewer đánh giá credential exposure, rotation và network path; standard owner xác minh requirement đúng version.

**Bước 3 — Decision:** risk owner có thể duyệt 30 ngày trước, yêu cầu allowlist, secret manager, rotation 7 ngày và alert khi credential được dùng từ source lạ. Mốc 60 ngày phải được đánh giá lại, không tự động chấp thuận.

**Bước 4 — Portal:** Catalog entity liên kết tới exception ID; governance plugin hiển thị approved, expiry và owner. TechDocs mô tả cách migrate.

**Bước 5 — Review:** automation nhắc trước expiry; service owner cập nhật milestone. Nếu migration xong, đóng exception và cập nhật compliance. Nếu chưa xong, tạo renewal request có risk review mới.

**Bước 6 — Audit:** decision log lưu actor, approver, scope, controls, evidence và ngày hết hạn.

Workflow minh họa cách kết hợp Catalog, TechDocs và plugin; phần approval backend phải được triển khai và bảo vệ riêng.

## 19. Bài thực hành: thay đổi standard và retire Template v1

Thực hiện trong môi trường Backstage lab hoặc repository thử nghiệm. Không thay đổi production policy hoặc xóa template đang được sử dụng nếu chưa có change approval.

### Bối cảnh

Platform team quyết định cập nhật service baseline:

- Mọi production Component phải có owner hợp lệ.
- Component active phải có TechDocs hoặc operational documentation link.
- Service phải khai báo lifecycle và system.
- Template v1 sẽ được thay bằng Template v2 có các trường và file mặc định này.

### Phần A — Tạo standard

1. Viết standard ID, version, owner, rationale và scope.
2. Định nghĩa MUST/SHOULD/MAY.
3. Viết ví dụ catalog-info.yaml đạt và không đạt.
4. Định nghĩa cách kiểm tra owner, lifecycle, system và TechDocs.
5. Định nghĩa exception fields, risk tier và expiry.

### Phần B — Impact analysis

1. Tìm các Component trong Catalog thiếu owner hoặc TechDocs.
2. Phân nhóm production, experimental và archived.
3. Ghi owner/team của từng nhóm.
4. Xác định Template nào tạo entity cũ.
5. Ghi component thiếu dữ liệu inventory là unknown.

### Phần C — Exception workflow

1. Tạo request cho một service legacy.
2. Ghi scope, risk, compensating controls và expiry.
3. Chọn reviewer và risk owner phù hợp.
4. Mô phỏng approve/reject/renew/expire.
5. Kiểm tra portal chỉ hiển thị dữ liệu theo quyền.

### Phần D — Template deprecation

1. Đánh dấu Template v1 deprecated và công bố replacement v2.
2. Cập nhật v2 để tạo owner, system, lifecycle và TechDocs.
3. Viết migration guide cho repository cũ.
4. Thêm validation trong CI hoặc workflow.
5. Theo dõi consumer còn dùng v1.
6. Xác định điều kiện chặn project mới và ngày removal.

### Phần E — Change rollout

1. Viết RFC và impact analysis.
2. Chạy policy ở audit-only mode.
3. Sửa false positive.
4. Thử trên internal service.
5. Mở rộng tới pilot team.
6. Đo adoption, exception debt và lead time.
7. Ghi quyết định promote, hold hoặc rollback.

### Deliverables

- Standard document có ID/version/owner/scope.
- RFC và impact analysis.
- Một exception record hoàn chỉnh.
- Catalog entity có metadata/link governance.
- Template v2 và migration guide.
- Deprecation notice cho Template v1.
- Dashboard hoặc bảng theo dõi adoption/exception.
- Decision log và runbook.

### Tiêu chí hoàn thành

- Tiêu chuẩn phân biệt rõ MUST/SHOULD/MAY và có cách kiểm chứng.
- Exception có scope, expiry, risk owner và compensating control.
- Người yêu cầu không tự phê duyệt rủi ro cao.
- Catalog entity liên kết được tới tiêu chuẩn và exception record.
- Template mới tạo metadata và docs đúng baseline.
- Deprecation có replacement, consumer inventory và timeline.
- Enforcement phân giai đoạn, xử lý unknown/false positive.
- Có audit trail và cách đóng/renew/revoke exception.

## 20. Checklist quản trị nền tảng

### Tiêu chuẩn

- [ ] Có ID, owner, version và mục đích.
- [ ] Phạm vi và loại workload được mô tả.
- [ ] MUST/SHOULD/MAY dùng nhất quán.
- [ ] Có ví dụ, validator và cách remediation.
- [ ] Có quy trình exception và lịch review.
- [ ] Template, TechDocs và CI dùng cùng version.

### Ngoại lệ

- [ ] Request có service owner và Catalog entity.
- [ ] Standard ID/version và deviation chính xác.
- [ ] Scope, rationale và risk assessment đầy đủ.
- [ ] Compensating controls có owner và evidence.
- [ ] Risk owner/approver đúng thẩm quyền.
- [ ] Có expiry, milestone và reminder.
- [ ] Renewal được review lại.
- [ ] Expired/revoked/closed được phản ánh trong portal.

### Thay đổi tiêu chuẩn

- [ ] RFC có problem statement và impact analysis.
- [ ] Consumer được tìm từ Catalog và nguồn inventory bổ sung.
- [ ] Compatibility và migration strategy được kiểm thử.
- [ ] Template, plugin, TechDocs và policy đã cập nhật.
- [ ] Effective date và migration window được công bố.
- [ ] Enforcement tăng dần theo risk.
- [ ] Có rollback và post-change review.

### Deprecation

- [ ] Có owner, lý do, replacement và timeline.
- [ ] Consumer inventory đủ tin cậy.
- [ ] Migration guide và support channel sẵn sàng.
- [ ] Ngừng nhận consumer mới trước removal.
- [ ] Usage được kiểm tra qua chu kỳ quan trọng.
- [ ] Data/evidence cần giữ đã được archive.
- [ ] Removal có change approval và verification.

### Portal và bảo mật

- [ ] Catalog ownership và lifecycle hợp lệ.
- [ ] TechDocs hiển thị tiêu chuẩn hiện hành.
- [ ] Template tạo cấu hình đúng mặc định.
- [ ] Governance plugin lấy dữ liệu từ backend có auth.
- [ ] Permission phân tách requester, reviewer và risk owner.
- [ ] Audit log bảo vệ được tính toàn vẹn.
- [ ] Unknown/stale data không bị coi là compliant.
- [ ] Evidence và exception record không lộ secret/PII.

**Nguyên tắc vận hành:** tiêu chuẩn cần owner, version và cách kiểm chứng; ngoại lệ cần scope, compensating control, người chấp nhận rủi ro và ngày hết hạn; thay đổi tiêu chuẩn cần RFC và migration window; deprecation cần consumer inventory, replacement và điều kiện removal. Backstage giúp đưa những quyết định này tới đúng service owner qua Catalog, Templates, TechDocs và plugin, còn tính hợp lệ của quyết định phải được bảo vệ ở backend workflow và hệ thống audit.
