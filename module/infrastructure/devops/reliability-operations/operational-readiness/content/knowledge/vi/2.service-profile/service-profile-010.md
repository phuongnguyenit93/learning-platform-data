# Duy trì hồ sơ dịch vụ làm điểm bắt đầu cho đánh giá và bàn giao

Hồ sơ dịch vụ (service profile) là bản ghi tập trung giúp mọi người hiểu một dịch vụ production là gì, phục vụ ai, ai chịu trách nhiệm, phụ thuộc vào thành phần nào và cần tìm thông tin vận hành ở đâu. Đây là điểm bắt đầu cho Operational Readiness Review (ORR), bàn giao cho đội vận hành, điều tra sự cố và đánh giá lại khi dịch vụ thay đổi.

Trong phạm vi DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hồ sơ dịch vụ kết nối các nội dung thường nằm rải rác: quyền sở hữu, mức độ quan trọng, kiến trúc, phụ thuộc, SLI/SLO, năng lực, cảnh báo, runbook, ứng phó sự cố và bằng chứng kiểm thử. Hồ sơ không thay thế các tài liệu chuyên sâu. Nó mô tả bức tranh tổng thể, chỉ ra nguồn thông tin có thẩm quyền và cho biết ai duy trì từng phần.

Một hồ sơ tốt phải trả lời nhanh được bốn câu hỏi: dịch vụ có vai trò gì; ai vận hành và hỗ trợ; trạng thái sẵn sàng được đo và xác minh như thế nào; khi cần hành động thì tìm đúng quy trình và bằng chứng ở đâu. Hồ sơ cần ngắn gọn đủ để sử dụng trong tình huống thực tế, nhưng đủ cụ thể để người chưa tham gia xây dựng dịch vụ có thể bắt đầu công việc mà không phải dựa vào trí nhớ của một cá nhân.

## 1. Vai trò của hồ sơ dịch vụ

### 1.1. Một điểm bắt đầu thống nhất

Một dịch vụ thường có nhiều nguồn thông tin: kho mã nguồn, pipeline triển khai, hệ thống giám sát, danh sách trực, tài liệu kiến trúc, kho runbook, hệ thống quản lý thay đổi và hồ sơ nhà cung cấp. Nếu người vận hành phải tự tìm từng nguồn, việc bàn giao chậm và dễ bỏ sót thông tin.

Hồ sơ dịch vụ cung cấp một trang hoặc bản ghi đầu mối với các liên kết đã được xác minh. Khi có sự cố, người trực có thể tìm owner, dashboard, mức độ nghiêm trọng, phụ thuộc và runbook. Khi chuẩn bị phát hành, người đánh giá có thể xem phạm vi, tiêu chí SLI/SLO, kết quả kiểm thử, phương án quay lui và các rủi ro còn mở. Khi bàn giao, nhóm tiếp nhận có thể kiểm tra quyền truy cập, lịch trực và đầu mối hỗ trợ.

Hồ sơ là điểm bắt đầu, không phải bản sao của mọi tài liệu. Ví dụ, hồ sơ nên liên kết tới sơ đồ kiến trúc được duy trì trong kho kiến trúc thay vì sao chép toàn bộ sơ đồ vào một trang khác. Cách này giảm tình trạng nhiều bản mô tả khác nhau cùng tuyên bố là nguồn đúng.

### 1.2. Hồ sơ khác gì với runbook và tài liệu kiến trúc?

| Tài liệu | Câu hỏi chính | Nội dung điển hình |
|---|---|---|
| Service profile | Dịch vụ là gì, ai sở hữu và thông tin vận hành nằm ở đâu? | Mục đích, owner, mức quan trọng, phụ thuộc, SLI/SLO, liên kết vận hành và trạng thái sẵn sàng |
| Tài liệu kiến trúc | Dịch vụ được cấu thành và kết nối như thế nào? | Thành phần, luồng dữ liệu, ranh giới tin cậy, vùng triển khai và quyết định thiết kế |
| Runbook | Trong một tình huống cụ thể, người vận hành cần làm gì? | Dấu hiệu, bước chẩn đoán, lệnh hoặc thao tác, điều kiện dừng, khôi phục và chuyển cấp |
| Incident playbook | Đội ngũ phối hợp khi xảy ra sự cố như thế nào? | Vai trò điều phối, phân loại mức độ, kênh liên lạc, truyền thông và kết thúc sự cố |
| Hồ sơ ORR | Những tiêu chí sẵn sàng nào đã được kiểm tra và kết quả ra sao? | Tiêu chí, bằng chứng, phát hiện, quyết định và hành động còn mở |

Các tài liệu có thể liên kết chặt chẽ nhưng mỗi tài liệu cần có mục đích riêng. Service profile đóng vai trò mục lục vận hành có ngữ cảnh và là nơi thể hiện trạng thái tổng thể của dịch vụ.

### 1.3. Ai sử dụng hồ sơ?

- **Service owner:** theo dõi tình trạng tổng thể, khoảng trống vận hành, rủi ro và kế hoạch cải thiện.
- **Kỹ sư phát triển và technical owner:** tra cứu kiến trúc, cấu hình, pipeline, phụ thuộc và lịch sử thay đổi.
- **On-call engineer:** tìm dashboard, cảnh báo, runbook, người hỗ trợ và quy trình chuyển cấp.
- **Incident commander:** xác định mức ảnh hưởng, owner của các phụ thuộc và đầu mối truyền thông.
- **Người đánh giá ORR:** đối chiếu tiêu chí với nguồn bằng chứng có thể truy xuất.
- **Đội tiếp nhận vận hành hoặc support:** hiểu phạm vi hỗ trợ, cách nhận yêu cầu và giới hạn trách nhiệm.
- **Security, platform, data và các nhóm phụ thuộc:** tìm đúng dịch vụ, chủ sở hữu và ranh giới trách nhiệm khi phối hợp.

Vì có nhiều nhóm sử dụng, hồ sơ phải dùng thuật ngữ nhất quán, tránh viết tắt không giải thích và không giả định người đọc đã biết lịch sử dự án.

## 2. Nguyên tắc thiết kế hồ sơ

### 2.1. Có một nguồn thông tin có thẩm quyền cho mỗi dữ kiện

Mỗi dữ kiện cần có nơi duy trì rõ ràng. Nếu lịch trực nằm trong hệ thống on-call, hồ sơ liên kết tới lịch trực đó. Nếu trạng thái triển khai lấy từ hệ thống release, không nên nhập thủ công một trạng thái khác rồi để nó lỗi thời. Khi cần tóm tắt một giá trị trong hồ sơ, ghi rõ nguồn và thời điểm xác minh.

Hồ sơ có thể lưu các dữ kiện ổn định như tên dịch vụ, mục đích và owner; các dữ kiện biến động như phiên bản đang chạy, người trực hiện tại hoặc trạng thái cảnh báo nên được lấy từ hệ thống nguồn hoặc gắn thời điểm cập nhật. Không nên biến hồ sơ thành một bảng nhập tay phải cập nhật nhiều lần mỗi ngày.

### 2.2. Rõ chủ sở hữu và trách nhiệm cập nhật

Mỗi hồ sơ cần có một service owner chịu trách nhiệm về tính đầy đủ và đúng đắn tổng thể. Từng phần có thể do owner chuyên môn duy trì, ví dụ technical owner cập nhật kiến trúc, nhóm SRE duy trì SLI/SLO, nhóm security duy trì thông tin kiểm soát bảo mật. Service owner chịu trách nhiệm điều phối khi có thay đổi và xác nhận rằng các liên kết vẫn dùng được.

Không nên chỉ ghi tên một nhóm chung chung. Cần có vai trò, nhóm hoặc cá nhân chịu trách nhiệm, kênh liên hệ và người thay thế. Nếu hồ sơ chứa thông tin liên hệ nội bộ, phải dùng kênh được tổ chức phê duyệt và kiểm soát quyền xem phù hợp.

### 2.3. Có thể xác minh và truy xuất

Mỗi liên kết quan trọng cần trỏ tới đúng môi trường, đúng dịch vụ và đúng tài liệu. Bằng chứng ORR cần gắn với phiên bản hoặc commit, môi trường, thời điểm, kết quả và người xác nhận. Một liên kết tới thư mục lớn mà không chỉ rõ tài liệu cần xem sẽ khiến người đánh giá mất thời gian và có thể chọn nhầm phiên bản.

Khi một mục chưa có bằng chứng, ghi trạng thái chưa có hoặc chưa xác minh cùng với owner và hành động tiếp theo. Không điền một liên kết dự kiến rồi trình bày như thể tài liệu đã tồn tại.

### 2.4. Đủ thông tin để hành động, không chứa bí mật

Hồ sơ phải giúp người đọc biết phải đi đâu và liên hệ ai, nhưng không lưu mật khẩu, token, private key, chuỗi kết nối có thông tin xác thực hoặc dữ liệu cá nhân không cần thiết. Với quyền truy cập đặc biệt, chỉ dẫn tới quy trình cấp quyền và kho bí mật được bảo vệ. Chỉ công bố thông tin ở phạm vi người dùng được phép xem.

### 2.5. Thiết kế theo mức độ quan trọng

Mọi dịch vụ production đều cần thông tin ownership, cách liên hệ, mục đích, phụ thuộc quan trọng và đường dẫn tới hướng dẫn vận hành. Dịch vụ có ảnh hưởng lớn đến doanh thu, an toàn, dữ liệu hoặc nghĩa vụ hợp đồng cần hồ sơ sâu hơn về SLI/SLO, RTO/RPO, hỗ trợ ngoài giờ, kiểm thử phục hồi, năng lực và phụ thuộc nhà cung cấp.

Không áp một bộ trường bắt buộc giống hệt nhau cho mọi hệ thống mà không xét rủi ro. Tuy nhiên, trường không áp dụng cần được ghi rõ là “không áp dụng” kèm lý do khi nó có ý nghĩa đối với quyết định ORR. Để trống không giúp người đánh giá phân biệt giữa không áp dụng và chưa hoàn thành.

## 3. Cấu trúc nội dung của service profile

Một hồ sơ có thể được trình bày dưới dạng trang nội bộ, bản ghi trong service catalog hoặc tài liệu Markdown có cấu trúc. Dù dùng công cụ nào, nên tổ chức nội dung theo các nhóm dưới đây.

### 3.1. Nhận diện và mục đích dịch vụ

| Trường | Nội dung cần ghi |
|---|---|
| Tên dịch vụ và định danh duy nhất | Tên hiển thị, service ID hoặc tên chuẩn dùng trong hệ thống quản lý |
| Mô tả ngắn | Dịch vụ làm gì, phục vụ ai và giá trị nghiệp vụ nào |
| Phạm vi | Chức năng thuộc dịch vụ và những chức năng do hệ thống khác đảm nhiệm |
| Trạng thái vòng đời | Đang thiết kế, đang phát triển, chuẩn bị production, production, ngừng cung cấp hoặc lưu trữ |
| Môi trường | Các môi trường tồn tại và mục đích của từng môi trường |
| Kênh truy cập | Endpoint hoặc địa chỉ nội bộ phù hợp với quyền truy cập; không đưa thông tin xác thực vào hồ sơ |
| Phân loại dữ liệu | Loại dữ liệu dịch vụ xử lý và yêu cầu bảo vệ liên quan |

Mô tả nên tập trung vào kết quả nghiệp vụ. Câu “một ứng dụng Spring Boot chạy trên Kubernetes” nói về công nghệ nhưng chưa cho biết dịch vụ giải quyết vấn đề gì hoặc khi nào dịch vụ được xem là quan trọng.

### 3.2. Ownership và mô hình hỗ trợ

Ghi rõ service owner, technical owner, owner nghiệp vụ, nhóm phát triển, nhóm vận hành, người trực chính và đường chuyển cấp. Nêu giờ hỗ trợ, phạm vi hỗ trợ ngoài giờ, kênh nhận sự cố và đầu mối nhà cung cấp nếu có.

Với từng vai trò, cần trả lời được ai chịu trách nhiệm cuối cùng, ai thực hiện, ai cần tham vấn và ai cần được thông báo. Nếu một nhóm vừa phát triển vừa vận hành, mô tả rõ trách nhiệm trực và năng lực xử lý sự cố. Nếu có bàn giao sang một đội khác, ghi điều kiện bàn giao và xác nhận tiếp nhận.

### 3.3. Mức độ quan trọng và tác động nghiệp vụ

Hồ sơ cần mô tả hậu quả khi dịch vụ ngừng hoạt động, xử lý chậm, trả dữ liệu sai hoặc làm lộ dữ liệu. Có thể ghi phân loại mức độ quan trọng theo khung nội bộ, nhưng phải dẫn tới định nghĩa của khung đó thay vì chỉ ghi một nhãn không giải thích.

Nêu các luồng nghiệp vụ quan trọng, nhóm người dùng bị ảnh hưởng, thời điểm cao điểm và các dịch vụ khác phụ thuộc vào dịch vụ này. Ghi nhận nghĩa vụ hợp đồng hoặc yêu cầu thời gian hỗ trợ nếu có. Tác động nghiệp vụ là cơ sở để chọn SLI/SLO, mức ưu tiên cảnh báo, lịch trực và mục tiêu khôi phục.

### 3.4. Kiến trúc và phụ thuộc

Liên kết tới sơ đồ kiến trúc hiện hành và mô tả các thành phần chính: điểm vào, ứng dụng, kho dữ liệu, hàng đợi, bộ nhớ đệm, hệ thống định danh, dịch vụ bên ngoài, vùng triển khai và luồng dữ liệu. Ghi rõ ranh giới trách nhiệm giữa nhóm sở hữu dịch vụ và nhóm sở hữu nền tảng.

Với mỗi phụ thuộc quan trọng, ghi mục đích, owner, mức độ ảnh hưởng khi phụ thuộc lỗi, timeout hoặc giới hạn liên quan, cách phát hiện và đường chuyển cấp. Nêu các phụ thuộc dùng chung hoặc điểm lỗi tập trung. Nếu dịch vụ gọi một API của nhà cung cấp, cần có tên nhà cung cấp, mã dịch vụ hoặc hợp đồng phù hợp, kênh hỗ trợ và giới hạn đã biết.

### 3.5. SLI, SLO và khả năng quan sát

Hồ sơ cần liên kết tới định nghĩa SLI/SLO đã thống nhất, dashboard và nguồn dữ liệu. Tối thiểu, người đọc cần biết:

- SLI đo điều gì trong trải nghiệm hoặc kết quả nghiệp vụ.
- Cách tính tử số, mẫu số, sự kiện được tính và trường hợp loại trừ.
- Mục tiêu SLO, cửa sổ đo và owner theo dõi.
- Dashboard chính, logs, traces và các kiểm tra tổng hợp liên quan.
- Cảnh báo nào cần phản ứng, ai nhận và runbook nào hướng dẫn xử lý.

Không nên chỉ ghi “uptime 99,9%” mà không nói cách đo, khoảng thời gian hoặc điều kiện tính. Một SLI về yêu cầu thành công có thể không phát hiện được một luồng nghiệp vụ trả HTTP 200 nhưng ghi sai dữ liệu. Chỉ số cần phản ánh điều người dùng cần hoàn thành.

Hồ sơ cũng nên chỉ ra vị trí xem error budget hoặc báo cáo độ tin cậy nếu tổ chức sử dụng mô hình này. Khi SLO có nguy cơ không đạt, thông tin đó giúp nhóm cân nhắc ưu tiên độ tin cậy, thay đổi hoặc phát hành.

### 3.6. Năng lực, giới hạn và khôi phục

Ghi nhận mô hình tải dự kiến, lưu lượng đỉnh, xu hướng tăng trưởng và các giới hạn quan trọng như quota, kết nối, dung lượng lưu trữ, thông lượng hàng đợi hoặc giới hạn tốc độ của nhà cung cấp. Liên kết tới báo cáo load test, kết quả stress test, dashboard dung lượng và kế hoạch mở rộng.

Đối với dữ liệu và dịch vụ quan trọng, ghi mục tiêu RPO/RTO đã được nghiệp vụ chấp nhận, chính sách backup, vị trí runbook restore/DR và kết quả diễn tập gần nhất. Phân biệt mục tiêu đã thống nhất với thời gian thực tế đã đo. Nếu chưa thử khôi phục, phải thể hiện khoảng trống đó.

### 3.7. Triển khai và thay đổi

Liên kết tới kho mã nguồn, pipeline, artifact, cấu hình triển khai và quy trình thay đổi. Ghi cách phát hành, cơ chế canary hoặc rollout nếu có, bước xác minh sau triển khai, điều kiện dừng và phương án quay lui hoặc sửa tiến.

Với migration dữ liệu hoặc thay đổi giao thức, nêu nơi lưu hướng dẫn tương thích và cách xử lý khi phiên bản mới không thể quay lui trực tiếp. Hồ sơ không cần lưu toàn bộ lệnh triển khai, nhưng phải giúp kỹ sư tìm được quy trình đúng và biết ai có quyền phê duyệt.

### 3.8. Bảo mật và quyền truy cập

Liên kết tới phân loại dữ liệu, mô hình quyền, quy trình cấp quyền, quản lý bí mật, quy trình vá lỗi và đầu mối security. Ghi các kiểm soát vận hành quan trọng như audit log, mã hóa, phân quyền tối thiểu, luân chuyển bí mật và cách báo cáo sự kiện bảo mật.

Không đưa bí mật hoặc thông tin nhạy cảm vào trường mô tả. Nếu người vận hành cần quyền đặc biệt, hồ sơ phải chỉ ra hệ thống yêu cầu quyền, người phê duyệt và quy trình truy cập khẩn cấp.

### 3.9. Rủi ro, phát hiện và ngoại lệ còn mở

Hồ sơ nên có liên kết tới danh sách rủi ro và phát hiện ORR chưa đóng. Mỗi mục cần có mô tả, ảnh hưởng, mức ưu tiên, biện pháp giảm thiểu, owner, hạn xử lý và người chấp nhận rủi ro nếu được phép.

Không xóa dấu vết của một ngoại lệ chỉ vì đã phát hành. Khi rủi ro được xử lý, cập nhật trạng thái và liên kết tới bằng chứng đóng. Khi chấp nhận rủi ro, ghi phạm vi, thời hạn hiệu lực và điều kiện phải đánh giá lại.

## 4. Mẫu service profile tham khảo

Mẫu dưới đây là cấu trúc gợi ý. Tên trường và công cụ lưu trữ có thể thay đổi theo service catalog của tổ chức. Không điền giá trị giả định thành dữ kiện thật; dùng trạng thái “chưa xác minh” khi chưa có bằng chứng.

```yaml
service:
  id: <service-id>
  name: <service-name>
  description: <business-purpose>
  lifecycle: <design|development|pre-production|production|retired>
  environments:
    - <environment-name>

ownership:
  service_owner: <team-or-role>
  technical_owner: <team-or-role>
  business_owner: <team-or-role>
  on_call: <schedule-or-contact-link>
  escalation: <escalation-path-link>

criticality:
  tier: <organization-defined-tier>
  business_impact: <impact-description>
  critical_user_journeys:
    - <journey>

architecture:
  diagram: <link>
  dependencies:
    - name: <dependency>
      owner: <owner>
      impact_if_unavailable: <impact>
      support_path: <link>

reliability:
  sli_slo: <definition-and-target-link>
  dashboards: <dashboard-link>
  alerts: <alert-catalog-link>
  runbooks: <runbook-index-link>

capacity_and_recovery:
  capacity_evidence: <test-or-report-link>
  known_limits: <limits-link>
  backup_restore: <procedure-link>
  rpo: <approved-target-or-not-verified>
  rto: <approved-target-or-not-verified>
  last_recovery_exercise: <date-and-result-or-not-tested>

delivery_and_security:
  source_repository: <repository-link>
  deployment_pipeline: <pipeline-link>
  rollback_or_forward_fix: <procedure-link>
  access_model: <access-procedure-link>
  security_controls: <evidence-link>

readiness:
  orr_record: <review-link>
  open_findings: <tracking-link>
  decision: <not-reviewed|go|conditional-go|no-go>
  decision_owner: <approver-role>
  reviewed_at: <timestamp>

governance:
  profile_owner: <owner>
  last_verified_at: <timestamp>
  next_review_at: <date>
  change_triggers:
    - <trigger>
```

Mẫu trên minh họa cách nhóm dữ liệu, không phải một schema chuẩn bắt buộc. Nếu tổ chức đã có service catalog hoặc hệ thống CMDB, hãy ánh xạ các trường vào cấu trúc hiện có và giữ một nguồn dữ liệu có thẩm quyền cho từng thông tin.

## 5. Cách xây dựng hồ sơ từ đầu

### Bước 1: Xác định ranh giới dịch vụ

Chốt tên và định danh duy nhất, mục đích nghiệp vụ, chức năng thuộc phạm vi và các hệ thống liên quan. Phân biệt dịch vụ với ứng dụng, cluster hoặc repository. Một dịch vụ nghiệp vụ có thể gồm nhiều ứng dụng; một ứng dụng dùng chung có thể phục vụ nhiều dịch vụ. Ranh giới phải đủ rõ để biết ai chịu trách nhiệm khi một luồng bị gián đoạn.

### Bước 2: Thu thập thông tin từ nguồn có thẩm quyền

Làm việc với service owner, technical owner, product owner và các nhóm vận hành. Thu thập liên kết tới kho mã nguồn, pipeline, kiến trúc, lịch trực, dashboard, runbook, hệ thống ticket, kết quả kiểm thử và hồ sơ nhà cung cấp. Xác minh quyền truy cập của người sẽ sử dụng hồ sơ.

Không suy đoán những thông tin chưa rõ. Ghi “chưa xác minh”, chỉ rõ người cần xác nhận và thời hạn. Nếu hai nguồn mâu thuẫn, ghi nhận vấn đề và xác định owner có quyền quyết định nguồn chính xác.

### Bước 3: Xác định mức độ quan trọng và luồng quan trọng

Trao đổi với nghiệp vụ về tác động khi dịch vụ ngừng hoạt động hoặc xử lý sai. Chọn các hành trình người dùng và giao dịch cần bảo vệ. Từ đó xác định yêu cầu hỗ trợ, mức ưu tiên cảnh báo, mục tiêu SLO và yêu cầu khôi phục.

### Bước 4: Gắn liên kết vận hành và bằng chứng

Kiểm tra từng liên kết trong vai trò người đọc dự kiến. Xác minh dashboard hiển thị đúng dịch vụ, runbook khớp với phiên bản triển khai, pipeline dẫn tới đúng repository và kết quả kiểm thử có thông tin môi trường. Nếu liên kết yêu cầu quyền mà người nhận bàn giao chưa có, ghi rõ quy trình cấp quyền.

### Bước 5: Rà soát tính đầy đủ cùng các owner

Để từng owner chuyên môn xác nhận phần họ chịu trách nhiệm. Service owner kiểm tra tính nhất quán toàn hồ sơ, đặc biệt là ranh giới trách nhiệm, phụ thuộc, SLI/SLO, cảnh báo và đường chuyển cấp. Ghi ngày xác nhận và những điểm còn chưa rõ.

### Bước 6: Dùng hồ sơ trong ORR và bàn giao

Người đánh giá ORR bắt đầu từ hồ sơ để xác định phạm vi, tiêu chí và nguồn bằng chứng. Nhóm tiếp nhận dùng cùng hồ sơ để kiểm tra khả năng trực, truy cập, xử lý cảnh báo và tìm runbook. Các phát hiện từ ORR phải được liên kết lại trong hồ sơ để người vận hành nhìn thấy rủi ro còn mở.

## 6. Duy trì hồ sơ trong suốt vòng đời dịch vụ

Hồ sơ chỉ hữu ích khi phản ánh trạng thái hiện tại. Cần thiết lập cả lịch rà soát định kỳ lẫn cập nhật theo sự kiện.

### 6.1. Sự kiện kích hoạt cập nhật

Nên rà soát hồ sơ khi có một trong các thay đổi sau:

- Thay đổi service owner, technical owner, lịch trực hoặc mô hình hỗ trợ.
- Thêm, bỏ hoặc thay thế phụ thuộc quan trọng; đổi nhà cung cấp hoặc vùng triển khai.
- Thay đổi luồng nghiệp vụ, phân loại dữ liệu hoặc mức độ quan trọng.
- Thay đổi SLI/SLO, dashboard, tuyến cảnh báo hoặc quy trình ứng phó sự cố.
- Thay đổi lớn về tải, quota, giới hạn tài nguyên hoặc chiến lược mở rộng.
- Thay đổi cách triển khai, migration dữ liệu, backup, restore hoặc DR.
- Có sự cố nghiêm trọng, phát hiện bảo mật hoặc kết quả diễn tập cho thấy tài liệu sai.
- Bắt đầu ORR mới, chuyển giao sang đội vận hành khác hoặc ngừng dịch vụ.

Quy trình thay đổi nên yêu cầu cập nhật service profile khi thay đổi làm thông tin trong hồ sơ không còn đúng. Có thể gắn bước kiểm tra này vào pull request, release checklist hoặc change record để tránh phụ thuộc vào trí nhớ.

### 6.2. Rà soát định kỳ

Tần suất rà soát phụ thuộc vào mức độ quan trọng và tốc độ thay đổi. Dịch vụ có nhiều phụ thuộc hoặc yêu cầu hỗ trợ liên tục thường cần kiểm tra thường xuyên hơn một dịch vụ ít thay đổi. Điều quan trọng là đặt một mốc rà soát có owner và không để ngày rà soát trở thành hình thức.

Trong mỗi lần rà soát, xác minh:

1. Owner và kênh liên hệ còn đúng.
2. Các liên kết chính còn truy cập được và trỏ tới tài liệu hiện hành.
3. Kiến trúc, phụ thuộc, luồng nghiệp vụ và môi trường phản ánh thực tế.
4. SLI/SLO, dashboard và cảnh báo còn phù hợp.
5. Runbook, backup/restore và đường chuyển cấp vẫn dùng được.
6. Các phát hiện còn mở có owner, hạn xử lý và trạng thái chính xác.
7. Ngày xác minh và người thực hiện được cập nhật.

Không nên chỉ thay ngày “last reviewed” mà không kiểm tra nội dung. Một lần xác nhận có giá trị phải để lại dấu vết về phạm vi đã xem xét và vấn đề được phát hiện.

### 6.3. Quản lý phiên bản và thay đổi

Nếu hồ sơ được lưu trong Git, lịch sử commit giúp xác định ai thay đổi nội dung và thay đổi nào đã được xem xét. Nếu dùng service catalog, cần bật lịch sử chỉnh sửa hoặc audit log tương đương. Với thay đổi ảnh hưởng lớn, yêu cầu owner chuyên môn xác nhận trước khi công bố.

Các trường biến động nhanh như phiên bản đang chạy nên được lấy tự động nếu có tích hợp đáng tin cậy. Nếu nhập thủ công, ghi thời điểm xác minh và tránh dùng dữ liệu cũ làm cơ sở cho quyết định phát hành.

### 6.4. Chất lượng và tính nhất quán dữ liệu

Có thể áp dụng các kiểm tra chất lượng như:

- Trường nhận diện và owner bắt buộc không được để trống.
- Mỗi dịch vụ có định danh duy nhất và không trùng với dịch vụ khác.
- Liên kết tới dashboard, runbook, pipeline và ORR phải hợp lệ.
- Trạng thái lifecycle phải thuộc tập giá trị được tổ chức quy định.
- Các trường RPO/RTO phải phân biệt mục tiêu đã phê duyệt với giá trị chưa xác minh.
- Mọi phát hiện còn mở phải có owner và thời hạn hoặc lý do ngoại lệ.
- Hồ sơ production phải có ngày xác minh và người chịu trách nhiệm cập nhật.

Tự động hóa có thể phát hiện liên kết hỏng, trường thiếu hoặc hồ sơ quá hạn rà soát. Kết quả kiểm tra nên tạo công việc cho owner thay vì chỉ sinh báo cáo mà không có người xử lý.

## 7. Dùng service profile làm đầu vào cho ORR

ORR bắt đầu bằng việc hiểu dịch vụ và rủi ro của nó. Hồ sơ dịch vụ giúp người đánh giá xác định những gì phải xem xét, nhưng bản thân hồ sơ đầy đủ không chứng minh dịch vụ đã sẵn sàng.

### 7.1. Lập phạm vi review

Từ mục đích, luồng nghiệp vụ và mức độ quan trọng, xác định phạm vi kiểm tra. Từ sơ đồ và danh sách phụ thuộc, xác định nhóm cần tham gia. Từ SLI/SLO và mô hình hỗ trợ, xác định các tình huống cần diễn tập. Từ phần bảo mật và khôi phục, xác định yêu cầu bằng chứng phù hợp.

### 7.2. Lần theo từng tuyên bố tới bằng chứng

| Tuyên bố trong hồ sơ | Bằng chứng cần kiểm tra |
|---|---|
| Có người trực và đường chuyển cấp | Lịch trực, thử gửi cảnh báo, xác nhận người nhận và người dự phòng |
| Dịch vụ có mục tiêu độ tin cậy | Định nghĩa SLI/SLO, dashboard, truy vấn nguồn và kết quả đo |
| Phụ thuộc quan trọng đã được nhận diện | Sơ đồ hiện hành, danh sách owner và diễn tập lỗi phụ thuộc |
| Có thể phát hành và quay lui | Pipeline, kế hoạch release, điều kiện dừng và kết quả diễn tập rollback hoặc forward-fix |
| Có thể phục hồi dữ liệu | Chính sách backup, kết quả restore, thời gian thực tế và đối chiếu RPO/RTO |
| Runbook dùng được | Người trực thực hiện kịch bản, kiểm tra quyền và ghi nhận bước thiếu |
| Kiểm soát bảo mật đang hoạt động | Kết quả rà soát quyền, kiểm soát bí mật, audit log và phát hiện còn mở |

Người đánh giá cần xác nhận bằng chứng thuộc đúng dịch vụ, môi trường và phiên bản. Nếu hồ sơ trỏ tới một tài liệu thiết kế nhưng cấu hình production đã khác, phải cập nhật hồ sơ hoặc ghi nhận sai lệch trước khi kết luận.

### 7.3. Ghi nhận quyết định và hành động

Kết quả ORR cần liên kết từ hồ sơ tới biên bản review, quyết định Go/Go có điều kiện/No-go và danh sách hành động. Mỗi hành động có owner, hạn xử lý, biện pháp giảm thiểu và cách xác nhận đóng. Người phê duyệt cần biết những giả định và ngoại lệ nào đang được chấp nhận.

Khi phát hiện rủi ro nghiêm trọng, hồ sơ phải làm rõ tình trạng đó để nhóm vận hành không nhầm dịch vụ đã được bàn giao đầy đủ. Không nên xóa hoặc che khuất phát hiện chưa đóng khi thay đổi người sở hữu.

## 8. Dùng service profile trong bàn giao vận hành

Bàn giao là quá trình chuyển giao kiến thức, quyền hạn và trách nhiệm. Việc gửi một đường dẫn tới hồ sơ không đủ để chứng minh đội nhận đã sẵn sàng. Cần dùng hồ sơ làm chương trình bàn giao và kiểm tra người nhận có thể thực hiện các nhiệm vụ chính.

### 8.1. Nội dung bàn giao

- Giải thích mục đích dịch vụ, luồng nghiệp vụ quan trọng và mức ảnh hưởng khi gián đoạn.
- Xác nhận service owner, technical owner, người trực và đầu mối phụ thuộc.
- Đi qua kiến trúc, luồng dữ liệu, giới hạn và các điểm lỗi quan trọng.
- Mở dashboard, xác nhận cảnh báo, xem logs/traces và tìm runbook.
- Thực hiện một tình huống diễn tập như tăng lỗi, phụ thuộc chậm hoặc hàng đợi tích tụ.
- Xem quy trình phát hành, xác minh sau triển khai, quay lui và khôi phục dữ liệu.
- Xác nhận quyền truy cập, quy trình xin quyền khẩn cấp và kênh liên hệ.
- Rà soát rủi ro còn mở, điều kiện Go có điều kiện và lịch hoàn thành hành động.

### 8.2. Xác nhận tiếp nhận

Nhóm nhận nên xác nhận rằng họ có thể tìm thông tin, nhận cảnh báo, liên hệ đúng người và thực hiện các bước cơ bản theo runbook. Nếu một thao tác chỉ có tác giả cũ mới làm được, cần lên kế hoạch đào tạo hoặc giảm phụ thuộc cá nhân trước khi coi bàn giao hoàn tất.

Biên bản bàn giao nên ghi người bàn giao, người nhận, phạm vi, thời điểm, các kịch bản đã thực hành, quyền còn thiếu, rủi ro còn mở và người chấp nhận các điều kiện. Service profile cần cập nhật owner và mô hình hỗ trợ sau khi trách nhiệm chính thức thay đổi.

### 8.3. Tránh bàn giao kiến thức lỗi thời

Trước buổi bàn giao, xác minh lại phiên bản production, dashboard, runbook, danh sách phụ thuộc và lịch trực. Nếu có thay đổi sau lần ORR gần nhất, đánh giá xem thay đổi đó ảnh hưởng đến tiêu chí nào và có cần review bổ sung không. Tài liệu phải phản ánh hệ thống đang chạy, không chỉ thiết kế ban đầu.

## 9. Ví dụ minh họa: service profile cho Inventory API

Giả sử Inventory API cung cấp số lượng tồn kho cho trang sản phẩm và kiểm tra tồn kho trước khi tạo đơn. Dịch vụ phụ thuộc vào cơ sở dữ liệu tồn kho, bộ nhớ đệm và một luồng sự kiện nhận cập nhật từ kho hàng.

**Nhận diện và tác động:** hồ sơ mô tả hai hành trình quan trọng: hiển thị số lượng tồn kho và xác nhận khả năng đặt hàng. Nếu API chậm hoặc trả dữ liệu cũ, khách hàng có thể thấy số lượng không chính xác hoặc không thể hoàn tất đơn. Vì vậy, hồ sơ ghi rõ tác động nghiệp vụ và owner sản phẩm.

**Ownership:** service owner chịu trách nhiệm tổng thể; technical owner phụ trách ứng dụng và tích hợp; nhóm dữ liệu sở hữu cơ sở dữ liệu; nhóm nền tảng sở hữu cache và hạ tầng sự kiện. Lịch trực chỉ rõ người nhận cảnh báo đầu tiên và đường chuyển cấp khi cơ sở dữ liệu hoặc luồng sự kiện gặp lỗi.

**Kiến trúc và phụ thuộc:** hồ sơ liên kết sơ đồ luồng từ client tới API, cache và cơ sở dữ liệu. Với luồng sự kiện, hồ sơ nêu owner, cách quan sát độ trễ tiêu thụ và hành vi khi sự kiện bị tồn đọng. Một phụ thuộc không khả dụng có thể khiến dữ liệu tồn kho cũ; hồ sơ liên kết tới runbook kiểm tra tuổi dữ liệu và quy trình đồng bộ lại.

**SLI/SLO và cảnh báo:** SLI có thể đo tỷ lệ truy vấn tồn kho trả kết quả hợp lệ trong giới hạn độ trễ đã thống nhất. Một chỉ số nghiệp vụ khác theo dõi độ mới của dữ liệu tồn kho. Hồ sơ liên kết tới dashboard và giải thích cách tính; cảnh báo độ trễ sự kiện tăng liên tục dẫn tới runbook kiểm tra consumer, backlog và nguồn phát sự kiện.

**Năng lực và khôi phục:** hồ sơ trỏ tới kết quả load test trong giai đoạn cao điểm, giới hạn kết nối database và quota cache. Nếu dữ liệu có thể tái tạo từ nguồn chuẩn, hồ sơ mô tả quy trình tái đồng bộ; nếu không thể tái tạo, cần liên kết tới backup/restore và mục tiêu RPO/RTO đã được phê duyệt.

**Bằng chứng và bàn giao:** trong ORR, người đánh giá kiểm tra cảnh báo backlog, yêu cầu on-call thực hiện runbook và xem bằng chứng thử phục hồi. Trong buổi bàn giao, người nhận tự tìm owner của từng phụ thuộc và diễn tập trường hợp cache trả dữ liệu cũ. Các điểm chưa đạt được ghi vào danh sách phát hiện, kèm owner và hạn xử lý.

Ví dụ cho thấy service profile hữu ích khi nối thông tin nghiệp vụ với hành động vận hành. Nếu hồ sơ chỉ ghi framework, số lượng replica và địa chỉ endpoint mà không nói ai sở hữu hoặc dữ liệu sai ảnh hưởng ra sao, nó chưa đủ để làm đầu vào cho ORR.

## 10. Những lỗi thường gặp khi quản lý hồ sơ

**Hồ sơ chỉ được tạo trước ngày phát hành.** Sau khi production thay đổi, hồ sơ nhanh chóng lỗi thời. Hãy gắn cập nhật vào quy trình thay đổi và chỉ định owner chịu trách nhiệm.

**Có nhiều bản sao của cùng một thông tin.** Lịch trực, SLO hoặc sơ đồ được chép vào nhiều tài liệu khiến các bản không đồng nhất. Hãy chọn nguồn có thẩm quyền và liên kết tới nó.

**Không phân biệt dữ liệu thiếu với dữ liệu không áp dụng.** Trường trống có thể bị hiểu là đã quên. Hãy dùng trạng thái rõ ràng như chưa xác minh, không áp dụng hoặc đang xử lý, kèm owner khi cần.

**Chỉ ghi tên nhóm mà không có đường liên hệ.** Khi có sự cố, người trực không biết ai cần phản hồi. Hãy xác định kênh liên hệ, lịch trực và đường chuyển cấp thực tế.

**Liên kết không kiểm tra quyền truy cập.** Tài liệu có thể tồn tại nhưng người nhận bàn giao không mở được. Kiểm tra bằng vai trò của người dùng dự kiến và mô tả cách xin quyền.

**Đưa bí mật vào hồ sơ.** Thông tin xác thực có thể bị lộ khi hồ sơ được chia sẻ rộng. Chỉ dẫn tới kho bí mật và quy trình cấp quyền phù hợp.

**Dùng hồ sơ như bằng chứng duy nhất của ORR.** Việc một trường ghi “backup đã kiểm thử” không chứng minh restore thành công. Người đánh giá phải mở kết quả thử nghiệm và xác minh thời điểm, phạm vi, phiên bản.

**Không cập nhật phát hiện sau khi đóng.** Rủi ro đã xử lý nhưng hồ sơ vẫn thể hiện trạng thái cũ, hoặc rủi ro được chấp nhận nhưng không có thời hạn. Liên kết tới ticket và bằng chứng đóng hoặc quyết định chấp nhận.

**Không kiểm tra hồ sơ khi chuyển giao.** Người nhận có thể được thêm vào danh sách liên hệ nhưng chưa có quyền, kiến thức hoặc khả năng thực hiện runbook. Dùng diễn tập và xác nhận tiếp nhận để kiểm tra bàn giao thực tế.

## 11. Checklist chất lượng service profile

### Nhận diện và ownership

- [ ] Có tên chuẩn, định danh duy nhất và mô tả mục đích nghiệp vụ.
- [ ] Ranh giới dịch vụ, môi trường và trạng thái vòng đời được nêu rõ.
- [ ] Có service owner, technical owner, owner nghiệp vụ và kênh liên hệ.
- [ ] Có lịch trực, người dự phòng và đường chuyển cấp phù hợp với mức độ quan trọng.

### Kiến trúc và vận hành

- [ ] Sơ đồ kiến trúc phản ánh hệ thống đang chạy.
- [ ] Phụ thuộc quan trọng có owner, tác động và hướng hỗ trợ.
- [ ] Có liên kết tới SLI/SLO, dashboard, cảnh báo và runbook hiện hành.
- [ ] Có thông tin về tải, giới hạn, backup/restore và RPO/RTO khi áp dụng.
- [ ] Có quy trình triển khai, xác minh, quay lui hoặc sửa tiến.
- [ ] Có thông tin về quyền truy cập, bí mật và đầu mối bảo mật.

### Bằng chứng và quản trị

- [ ] Liên kết được kiểm tra và người nhận có quyền truy cập.
- [ ] Bằng chứng gắn với đúng dịch vụ, môi trường, phiên bản và thời điểm.
- [ ] Trạng thái chưa xác minh, không áp dụng và ngoại lệ được phân biệt rõ.
- [ ] Phát hiện còn mở có owner, hạn xử lý và biện pháp giảm thiểu.
- [ ] Có profile owner, ngày xác minh gần nhất và mốc rà soát tiếp theo.
- [ ] Có sự kiện kích hoạt cập nhật khi dịch vụ hoặc mô hình hỗ trợ thay đổi.
- [ ] ORR và bàn giao liên kết tới hồ sơ, kết quả và quyết định liên quan.

## 12. Tiêu chí hoàn tất và duy trì giá trị

Service profile có thể được xem là sẵn sàng làm đầu vào cho ORR khi người đánh giá nhận diện được dịch vụ và luồng quan trọng, biết ai chịu trách nhiệm, lần được các phụ thuộc, truy cập được nguồn bằng chứng và nhìn thấy rõ các khoảng trống còn mở. Hồ sơ có thể vẫn ghi nhận một số mục chưa hoàn tất; điều quan trọng là chúng được thể hiện trung thực, có đánh giá tác động và có người xử lý.

Hồ sơ có thể được xem là đủ cho bàn giao khi nhóm nhận có thể sử dụng nó để tìm dashboard, nhận cảnh báo, liên hệ owner, mở runbook và hiểu cách chuyển cấp. Với các thao tác quan trọng, cần có diễn tập hoặc xác nhận thực hành thay vì chỉ xác nhận đã đọc tài liệu.

Giá trị của service profile đến từ việc nó được sử dụng trong thay đổi, ORR, ứng phó sự cố và bàn giao. Khi mỗi dữ kiện có nguồn đáng tin cậy, mỗi phần có owner và mỗi thay đổi quan trọng kích hoạt cập nhật, hồ sơ trở thành điểm khởi đầu nhất quán để đánh giá mức sẵn sàng và duy trì trách nhiệm vận hành trong suốt vòng đời dịch vụ.
