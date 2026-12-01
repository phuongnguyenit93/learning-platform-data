# Nhận diện chủ sở hữu kỹ thuật, nghiệp vụ và đầu mối hỗ trợ

Khi một dịch vụ gặp sự cố, nhóm xử lý cần biết ai có thể quyết định về tác động nghiệp vụ, ai hiểu hệ thống đủ sâu để khôi phục và ai tiếp nhận yêu cầu từ người dùng. Nếu hồ sơ dịch vụ chỉ có tên một nhóm chung chung hoặc một địa chỉ email không còn được theo dõi, việc tìm đúng người sẽ làm chậm phản ứng và kéo dài thời gian gián đoạn.

**Service profile (hồ sơ dịch vụ)** ghi lại thông tin cốt lõi để nhận diện dịch vụ, hiểu ranh giới trách nhiệm và liên hệ đúng đầu mối trong suốt vòng đời vận hành. Trong hồ sơ đó, cần phân biệt rõ **chủ sở hữu nghiệp vụ**, **chủ sở hữu kỹ thuật** và **đầu mối hỗ trợ**. Ba vai trò này phối hợp với nhau nhưng chịu trách nhiệm cho những quyết định khác nhau.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc xác định các vai trò này là một phần của đánh giá mức sẵn sàng vận hành. Một dịch vụ chỉ có thể được bàn giao an toàn khi trách nhiệm đã được chấp nhận, người cần liên hệ có thể được tìm thấy và tuyến hỗ trợ hoạt động trong thời gian dịch vụ được cam kết.

## 1. Service profile dùng để làm gì?

Service profile là nguồn thông tin vận hành có cấu trúc về một dịch vụ. Nó giúp người dùng nội bộ, nhóm hỗ trợ, kỹ sư trực, quản lý nghiệp vụ và các nhóm phụ thuộc trả lời nhanh những câu hỏi như:

- Dịch vụ này phục vụ quy trình hoặc nhóm người dùng nào?
- Ai chịu trách nhiệm về kết quả nghiệp vụ và mức độ ưu tiên?
- Nhóm nào chịu trách nhiệm về kiến trúc, mã nguồn, cấu hình và độ tin cậy kỹ thuật?
- Người dùng cần liên hệ đâu để báo lỗi hoặc yêu cầu hỗ trợ?
- Ai nhận cảnh báo ngoài giờ, ai xử lý cấp tiếp theo và ai có quyền quyết định khi tác động lớn?
- Dịch vụ phụ thuộc vào hệ thống nào, và cần liên hệ ai khi dependency gặp sự cố?

Hồ sơ dịch vụ không thay thế tài liệu kiến trúc, runbook, lịch trực, hệ thống quản lý sự cố hoặc danh bạ tổ chức. Nó đóng vai trò điểm bắt đầu, cung cấp thông tin đủ chính xác và đường dẫn tới các nguồn chi tiết đó.

Một hồ sơ tốt phải có chủ sở hữu cập nhật, có ngày xác minh gần nhất và có thể truy cập được bởi những người cần dùng trong tình huống vận hành. Nếu hồ sơ nằm trong một tài liệu cá nhân, chỉ một người có quyền truy cập hoặc không có quy trình cập nhật, hồ sơ sẽ nhanh chóng mất giá trị.

## 2. Phân biệt ba vai trò cốt lõi

### Chủ sở hữu nghiệp vụ (Business Owner)

Business Owner chịu trách nhiệm về mục đích và kết quả nghiệp vụ mà dịch vụ hỗ trợ. Người này hiểu dịch vụ quan trọng với quy trình nào, nhóm người dùng nào bị ảnh hưởng, mức độ tác động khi dịch vụ gián đoạn và ưu tiên khôi phục nên được xác định ra sao.

Trách nhiệm thường bao gồm:

- Xác nhận mục đích, phạm vi nghiệp vụ và nhóm người dùng của dịch vụ.
- Xác định hoặc phối hợp xác định mức độ quan trọng của các luồng nghiệp vụ.
- Làm rõ tác động của downtime, dữ liệu sai lệch, xử lý chậm hoặc mất chức năng.
- Thống nhất ưu tiên khôi phục, yêu cầu hỗ trợ và kỳ vọng truyền thông với các bên liên quan.
- Tham gia quyết định nghiệp vụ khi cần tắt tính năng, chuyển sang quy trình thủ công, giới hạn giao dịch hoặc thông báo cho khách hàng.
- Chấp nhận các rủi ro nghiệp vụ thuộc thẩm quyền và theo dõi những hành động giảm thiểu đã cam kết.

Business Owner không nhất thiết là người hiểu mã nguồn hoặc trực tiếp xử lý lỗi hạ tầng. Vai trò này cũng không tự động đồng nghĩa với người phê duyệt mọi thay đổi kỹ thuật. Người giữ vai trò cần có thẩm quyền nghiệp vụ tương ứng, hiểu hậu quả của các lựa chọn và có thể chỉ định người thay thế khi vắng mặt.

### Chủ sở hữu kỹ thuật (Technical Owner)

Technical Owner chịu trách nhiệm về sức khỏe kỹ thuật và khả năng duy trì dịch vụ. Đây thường là một vai trò thuộc nhóm phát triển hoặc nhóm nền tảng có hiểu biết về kiến trúc, triển khai, cấu hình, dữ liệu, dependency và cách hệ thống phản ứng khi lỗi.

Trách nhiệm thường bao gồm:

- Duy trì kiến trúc, sơ đồ dependency và thông tin kỹ thuật của dịch vụ.
- Đảm bảo có telemetry, dashboard, cảnh báo và SLI/SLO phù hợp.
- Xác định giới hạn năng lực, rủi ro kỹ thuật và kế hoạch xử lý điểm yếu.
- Duy trì quy trình build, release, rollback, migration và quản lý cấu hình.
- Xây dựng hoặc cập nhật runbook, hướng dẫn chẩn đoán và phương án phục hồi.
- Phối hợp xử lý sự cố kỹ thuật, điều tra nguyên nhân và theo dõi hành động khắc phục.
- Đảm bảo nhóm vận hành có quyền truy cập và kiến thức cần thiết để hỗ trợ dịch vụ.

Technical Owner không nên được xem là người phải tự mình trực mọi thời điểm. Cần có nhóm chịu trách nhiệm, lịch trực hoặc tuyến hỗ trợ đã thống nhất. Với hệ thống do nhiều nhóm cùng xây dựng, hồ sơ phải ghi rõ ranh giới giữa technical owner của dịch vụ và owner của từng dependency.

### Đầu mối hỗ trợ (Support Contact)

Support Contact là điểm liên hệ để người dùng, bộ phận hỗ trợ hoặc nhóm nội bộ báo vấn đề và nhận hướng dẫn. Đầu mối này có thể là service desk, support queue, helpdesk, nhóm customer support hoặc một kênh hỗ trợ chuyên trách.

Trách nhiệm thường bao gồm:

- Tiếp nhận yêu cầu, ghi nhận thời điểm, người bị ảnh hưởng, triệu chứng và mức độ khẩn cấp.
- Phân loại yêu cầu, kiểm tra thông tin ban đầu và chuyển đúng nhóm xử lý.
- Cập nhật trạng thái cho người báo lỗi theo quy trình truyền thông đã thống nhất.
- Theo dõi ticket đến khi có kết quả hoặc chuyển cấp đúng hạn.
- Tổng hợp các vấn đề lặp lại và phản hồi cho Business Owner, Technical Owner.

Support Contact không nhất thiết có quyền sửa hệ thống hoặc quyết định mức độ chấp nhận rủi ro. Hồ sơ cần nêu rõ đầu mối này tiếp nhận trong giờ hành chính hay 24/7, loại yêu cầu nào được hỗ trợ và cách chuyển sang tuyến kỹ thuật khi cần.

## 3. Các vai trò liên quan cần nhận diện thêm

Ba vai trò cốt lõi thường chưa đủ để vận hành một dịch vụ có nhiều thành phần hoặc mức độ quan trọng cao. Tùy quy mô, service profile nên chỉ rõ thêm:

| Vai trò | Trách nhiệm chính | Khi nào cần ghi riêng |
|---|---|---|
| Service Owner / Accountable Owner | Chịu trách nhiệm tổng thể về vòng đời, rủi ro và phối hợp giữa nghiệp vụ, kỹ thuật, vận hành | Khi tổ chức cần một người chịu trách nhiệm cuối cùng cho dịch vụ xuyên nhiều nhóm |
| Operations / On-call Team | Nhận cảnh báo, đánh giá sự cố ban đầu, thực hiện thao tác vận hành và chuyển cấp | Khi có lịch trực hoặc nhóm vận hành chuyên trách |
| Incident Manager / Incident Commander | Điều phối sự cố lớn, phân công xử lý, giữ nhịp cập nhật và ghi nhận quyết định | Khi dịch vụ có yêu cầu phản ứng sự cố chính thức |
| Dependency Owner | Chịu trách nhiệm cho API, nền tảng, dữ liệu hoặc nhà cung cấp mà dịch vụ phụ thuộc | Khi dependency có thể ảnh hưởng đáng kể đến SLI/SLO hoặc hoạt động nghiệp vụ |
| Security / Privacy Contact | Tiếp nhận và điều phối vấn đề an ninh, quyền truy cập hoặc dữ liệu cá nhân | Khi dịch vụ xử lý dữ liệu nhạy cảm hoặc thuộc phạm vi kiểm soát chuyên biệt |
| Data Owner / Data Steward | Xác định ý nghĩa, chất lượng, quyền sử dụng và trách nhiệm đối với dữ liệu | Khi dữ liệu có chủ sở hữu nghiệp vụ hoặc yêu cầu quản trị riêng |

Không phải dịch vụ nào cũng cần một người riêng cho từng vai trò. Một người có thể kiêm nhiệm nhiều vai trò nếu có đủ thẩm quyền và năng lực. Tuy nhiên, service profile phải cho thấy trách nhiệm nào đang được giao cho ai, ai là người dự phòng và vai trò nào cần tách biệt để tránh xung đột quyết định.

Đặc biệt, không nên tự suy ra rằng Business Owner là người trực sự cố, Technical Owner là đầu mối hỗ trợ người dùng, hoặc Support Contact có quyền phê duyệt thay đổi. Các mối quan hệ đó phải được xác nhận trong mô hình vận hành thực tế.

## 4. Phân định trách nhiệm bằng quyết định và tình huống

Tên vai trò chỉ hữu ích khi đi kèm quyết định mà vai trò đó được phép đưa ra. Có thể dùng bảng RACI hoặc một ma trận trách nhiệm tương đương để làm rõ ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai cần được thông báo (Informed).

Ví dụ dưới đây là mô hình tham khảo; tổ chức cần điều chỉnh theo quy trình và thẩm quyền thực tế:

| Hoạt động hoặc quyết định | Business Owner | Technical Owner | Support Contact | Operations / On-call |
|---|---|---|---|---|
| Xác định mục tiêu và mức độ quan trọng nghiệp vụ | A/R | C | C | C |
| Duy trì kiến trúc và tiêu chuẩn kỹ thuật | C | A/R | I | R/C |
| Tiếp nhận và ghi nhận yêu cầu người dùng | I | C | A/R | I |
| Phân tích, sửa lỗi kỹ thuật | I/C | A/R | C | R/C |
| Quyết định phương án nghiệp vụ tạm thời khi gián đoạn | A/R | C | C | C |
| Thực hiện thao tác vận hành đã được phê duyệt | I/C | C | I | A/R |
| Cập nhật trạng thái cho người dùng | A/C | C | R | C |
| Theo dõi hành động cải thiện kỹ thuật sau sự cố | I/C | A/R | C | R/C |

Trong bảng, A/R có nghĩa một vai trò vừa chịu trách nhiệm cuối cùng vừa trực tiếp thực hiện; C là tham vấn; I là được thông báo. Nếu có nhiều nhóm cùng tham gia, hãy chỉ định một bên Accountable cho từng quyết định để tránh tình trạng mọi người đều nghĩ nhóm khác sẽ quyết định.

Một vài tình huống giúp kiểm tra ranh giới trách nhiệm:

- **Người dùng không đăng nhập được:** Support Contact ghi nhận phạm vi ảnh hưởng và hướng dẫn ban đầu; Technical Owner kiểm tra xác thực, dependency và telemetry; Business Owner đánh giá tác động tới quy trình nếu sự cố kéo dài.
- **Dịch vụ thanh toán chậm:** Technical Owner và Operations xác định lỗi ở dịch vụ nội bộ hay nhà cung cấp; Dependency Owner được liên hệ nếu cần; Business Owner quyết định có tạm dừng hoặc chuyển hướng nghiệp vụ hay không.
- **Cần tắt một chức năng để giảm tải:** Technical Owner đánh giá cách thực hiện an toàn; Business Owner đánh giá tác động và phê duyệt lựa chọn nghiệp vụ theo thẩm quyền; Operations thực hiện nếu quy trình cho phép; Support Contact truyền đạt ảnh hưởng tới người dùng.
- **Phát hiện rò rỉ dữ liệu hoặc truy cập trái phép:** kích hoạt tuyến phản ứng an ninh đã định nghĩa; Security Contact và người có thẩm quyền được gọi ngay, đồng thời phối hợp Technical Owner, Business Owner và bộ phận hỗ trợ theo quy trình ứng phó.

Các tình huống này cần được chuyển thành quy tắc liên hệ và escalation có thể thực hiện được, thay vì chỉ tồn tại dưới dạng hiểu biết không chính thức.

## 5. Thông tin liên hệ phải dùng được khi có sự cố

Một service profile cần lưu cách liên hệ theo vai trò hoặc nhóm, không chỉ lưu tên cá nhân. Nên ưu tiên địa chỉ nhóm, support queue, số trực hoặc hệ thống paging có cơ chế chuyển giao. Thông tin cá nhân như số điện thoại riêng chỉ nên lưu trong hệ thống được kiểm soát và khi có nhu cầu hợp lệ.

Với mỗi đầu mối, ghi rõ:

- Vai trò và phạm vi trách nhiệm.
- Nhóm hoặc cá nhân đang giữ vai trò, kèm người dự phòng.
- Kênh liên hệ chính và kênh thay thế khi kênh chính không hoạt động.
- Thời gian hỗ trợ: giờ hành chính, ngày làm việc, theo múi giờ nào hay 24/7.
- Loại vấn đề cần gửi tới đầu mối và thông tin tối thiểu cần cung cấp.
- Mục tiêu phản hồi hoặc quy tắc chuyển cấp nếu không có phản hồi.
- Quyền truy cập hoặc hệ thống cần thiết để thực hiện trách nhiệm.

Không nên ghi một địa chỉ email mà không kiểm tra nó có còn được theo dõi hay không. Trước khi bàn giao, hãy thử gửi một yêu cầu kiểm tra qua kênh đã khai báo, xác nhận ticket được tạo, thông báo đến đúng nhóm và người nhận có thể truy cập các tài liệu liên quan.

### Giờ hỗ trợ và mức độ ưu tiên

Hồ sơ cần phân biệt giờ tiếp nhận yêu cầu thông thường với thời gian trực sự cố. Một service desk có thể nhận ticket 24/7 nhưng nhóm kỹ thuật chỉ trực on-call cho sự cố nghiêm trọng. Ngược lại, một dịch vụ quan trọng có thể yêu cầu phản ứng kỹ thuật liên tục dù yêu cầu nghiệp vụ thông thường chỉ được xử lý trong giờ làm việc.

Mức độ ưu tiên nên dựa trên tác động và phạm vi ảnh hưởng, chẳng hạn số người dùng, quy trình bị dừng, dữ liệu có nguy cơ sai lệch và khả năng có giải pháp tạm thời. Không nên dùng mức độ ưu tiên chỉ dựa trên chức danh của người gửi yêu cầu.

Khi quy định thời gian phản hồi, hãy nêu rõ đây là mục tiêu tiếp nhận, mục tiêu bắt đầu xử lý hay cam kết khôi phục. Ba khái niệm này khác nhau. Nếu có SLA hoặc chính sách hỗ trợ chính thức, service profile cần liên kết tới nguồn quy định thay vì tự tạo một cam kết mới.

## 6. Ranh giới dịch vụ và các nhóm phụ thuộc

Owner của dịch vụ cần được phân biệt với owner của từng thành phần phụ thuộc. Ví dụ, nhóm sở hữu API đặt hàng có thể chịu trách nhiệm điều phối trải nghiệm tạo đơn, trong khi nhóm dữ liệu sở hữu database, nhóm định danh sở hữu identity provider và một nhà cung cấp bên ngoài sở hữu cổng thanh toán.

Service profile nên thể hiện:

- Các thành phần nằm trong phạm vi quản lý trực tiếp của dịch vụ.
- Dependency nội bộ và bên ngoài có ảnh hưởng tới luồng nghiệp vụ.
- Owner hoặc kênh hỗ trợ của từng dependency.
- Cách nhận biết dependency đang gây lỗi và dữ liệu cần cung cấp khi chuyển cấp.
- Cơ chế xử lý khi dependency không khả dụng, gồm timeout, retry, fallback hoặc quy trình thủ công nếu có.
- Các thỏa thuận dịch vụ hoặc giới hạn hỗ trợ có liên quan.

Đừng ghi một nhóm khác là owner của toàn bộ dịch vụ chỉ vì họ quản lý database hoặc hạ tầng. Trách nhiệm cần được gắn với phạm vi cụ thể. Khi có sự cố liên nhóm, Technical Owner của dịch vụ nên điều phối theo luồng người dùng và phối hợp với dependency owner để khoanh vùng, thay vì chuyển ticket qua lại mà không có người theo dõi tổng thể.

## 7. Mẫu thông tin cho một service profile

Tổ chức có thể dùng service catalog, CMDB, wiki hoặc một hệ thống quản lý dịch vụ làm nơi lưu hồ sơ. Dù dùng công cụ nào, cấu trúc cần nhất quán và có thể tìm kiếm. Mẫu YAML dưới đây minh họa các nhóm thông tin; tên trường cần điều chỉnh theo schema của nền tảng thực tế.

~~~yaml
service:
  name: order-api
  display_name: Order API
  description: API phục vụ tạo và tra cứu đơn hàng
  environment: production
  business_criticality: high
  lifecycle: active

ownership:
  business_owner:
    team: commerce-product
    contact: commerce-business-owners
    backup_contact: commerce-duty-manager
    responsibilities:
      - business_priority
      - customer_impact
      - business_continuity_decisions
  technical_owner:
    team: order-platform
    contact: order-platform-oncall
    backup_contact: platform-escalation
    responsibilities:
      - architecture
      - reliability
      - deployment_and_recovery
  support_contact:
    team: service-desk
    contact: order-support-queue
    hours: "24x7 intake; technical on-call by severity"
    responsibilities:
      - request_intake
      - triage
      - user_communications

operations:
  dashboard: "<internal-dashboard-reference>"
  runbook: "<internal-runbook-reference>"
  incident_process: "<incident-process-reference>"
  oncall_schedule: "<oncall-schedule-reference>"
  escalation_policy: "<escalation-policy-reference>"

dependencies:
  - name: payment-provider
    owner_contact: payment-integrations-oncall
  - name: customer-identity
    owner_contact: identity-platform-oncall

governance:
  last_verified: "YYYY-MM-DD"
  verified_by: order-platform
  review_interval: quarterly
  change_triggers:
    - ownership_change
    - major_architecture_change
    - support_hours_change
~~~

Đây là ví dụ minh họa, không phải dữ liệu thật của một dịch vụ. Không đưa password, API key, token, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết vào service profile. Nếu một liên kết chỉ dành cho nhóm có quyền, hãy bảo đảm người trực và người hỗ trợ có thể truy cập khi cần.

## 8. Cách xác định và xác nhận đúng owner

Không nên điền owner chỉ bằng cách suy ra từ tên repository, người commit gần nhất hoặc người đã tạo tài nguyên cloud. Những dữ liệu đó có thể giúp tìm đầu mối ban đầu nhưng không chứng minh người đó đã nhận trách nhiệm.

Một quy trình xác định owner có thể thực hiện theo các bước:

1. **Xác định dịch vụ và kết quả nghiệp vụ:** mô tả dịch vụ làm gì, ai sử dụng, luồng nào quan trọng và ranh giới với hệ thống khác.
2. **Tìm đầu mối hiện tại:** tham khảo service catalog, sơ đồ tổ chức, nhóm phát triển, bộ phận nghiệp vụ và nhóm hỗ trợ đang tiếp nhận yêu cầu.
3. **Xác nhận với người có thẩm quyền:** hỏi rõ người hoặc nhóm có chấp nhận trách nhiệm không, phạm vi trách nhiệm gồm những gì và ai thay thế khi vắng mặt.
4. **Làm rõ quyền quyết định:** xác định ai có thể chấp nhận rủi ro nghiệp vụ, ai quyết định thay đổi kỹ thuật, ai phê duyệt thao tác production và ai điều phối sự cố.
5. **Kiểm tra khả năng liên hệ:** thử kênh support, paging và escalation; xác minh người nhận có quyền truy cập dashboard, runbook và hệ thống cần thiết.
6. **Ghi nhận và công bố:** cập nhật service profile, liên kết tài liệu liên quan, ghi người xác minh và ngày xác minh.

Nếu chưa xác định được owner, hãy ghi rõ trạng thái chưa được xác nhận, người đang điều phối việc tìm owner và hạn xử lý. Không nên điền tên một cá nhân theo suy đoán để làm hồ sơ trông có vẻ hoàn chỉnh.

### Xác nhận trách nhiệm, không chỉ xác nhận tên

Khi đề nghị một nhóm nhận ownership, cần thống nhất tối thiểu:

- Phạm vi dịch vụ và các thành phần thuộc trách nhiệm.
- Mức độ hỗ trợ, lịch trực và năng lực xử lý dự kiến.
- Quyền truy cập, công cụ, ngân sách hoặc nguồn lực cần thiết.
- Trách nhiệm duy trì SLI/SLO, runbook, cảnh báo và kế hoạch phục hồi.
- Quy trình phối hợp với Business Owner, Support Contact và dependency owner.
- Cách xử lý khi owner thay đổi hoặc nhóm không còn đủ năng lực đảm nhiệm.

Một owner được ghi trong catalog nhưng không có quyền, thời gian hoặc nguồn lực để thực hiện vai trò là một rủi ro vận hành cần giải quyết trước khi bàn giao.

## 9. Duy trì tính chính xác của hồ sơ

Thông tin owner thường thay đổi khi tổ chức tái cấu trúc, nhân sự luân chuyển, dịch vụ chuyển nhóm hoặc nhà cung cấp thay đổi hợp đồng. Vì vậy, service profile cần có người chịu trách nhiệm rà soát và quy tắc cập nhật.

Nên xác minh hồ sơ theo chu kỳ phù hợp với mức độ quan trọng của dịch vụ, đồng thời cập nhật ngay khi xảy ra một trong các thay đổi:

- Business Owner, Technical Owner hoặc Support Contact thay đổi.
- Nhóm trực, thời gian hỗ trợ, kênh liên hệ hoặc escalation policy thay đổi.
- Dịch vụ chuyển môi trường, thay đổi ranh giới hoặc kiến trúc đáng kể.
- Dependency mới được thêm vào hoặc dependency quan trọng bị thay thế.
- Mức độ quan trọng nghiệp vụ, SLO hoặc cam kết hỗ trợ thay đổi.
- Sự cố cho thấy thông tin liên hệ, quyền truy cập hoặc trách nhiệm trong hồ sơ không chính xác.

Một quy trình quản lý hồ sơ có thể yêu cầu owner xác nhận định kỳ qua service catalog. Hệ thống có thể nhắc khi đến hạn rà soát, nhưng người có trách nhiệm vẫn cần xác minh nội dung và sửa thông tin sai. Nên lưu ngày xác minh gần nhất, người xác minh và lịch sử thay đổi để người review biết hồ sơ đáng tin đến đâu.

## 10. Đưa ownership vào Operational Readiness Review

Trong Operational Readiness Review (ORR), phần ownership cần được đánh giá bằng bằng chứng. Người review nên xác nhận:

| Câu hỏi kiểm tra | Bằng chứng phù hợp |
|---|---|
| Business Owner đã xác nhận mục đích, mức độ quan trọng và tác động nghiệp vụ chưa? | Service profile được xác nhận, phân tích tác động hoặc tài liệu continuity |
| Technical Owner đã nhận trách nhiệm kỹ thuật và có khả năng hỗ trợ chưa? | Xác nhận ownership, nhóm trực, repository, dashboard và runbook |
| Support Contact có tiếp nhận yêu cầu đúng kênh không? | Kết quả gửi ticket thử, quy trình phân loại và hướng dẫn người dùng |
| Có người dự phòng khi owner chính vắng mặt không? | Danh sách backup contact, lịch trực và quy tắc chuyển giao |
| Có tuyến escalation rõ ràng khi sự cố vượt khả năng tuyến đầu không? | Escalation policy và kết quả kiểm tra liên hệ |
| Dependency quan trọng có owner và kênh hỗ trợ không? | Dependency map, service catalog hoặc thỏa thuận hỗ trợ |
| Người nhận bàn giao có quyền truy cập cần thiết không? | Kiểm tra quyền thực tế vào dashboard, runbook và công cụ vận hành |

Nếu một vai trò chưa được xác nhận, cần ghi vấn đề vào danh sách rủi ro hoặc điều kiện phát hành, chỉ định người chịu trách nhiệm và thời hạn xử lý. Mức độ nghiêm trọng phụ thuộc vào tác động: thiếu đầu mối hỗ trợ cho một dịch vụ thử nghiệm nội bộ có thể được xử lý khác với thiếu owner hoặc lịch trực của dịch vụ xử lý giao dịch quan trọng.

Không nên kết luận ownership đã sẵn sàng chỉ vì service profile có đủ trường. Bằng chứng phải cho thấy người hoặc nhóm đã chấp nhận trách nhiệm, kênh liên hệ hoạt động và quyền quyết định phù hợp đã được phân định.

## 11. Ví dụ: xác định owner cho dịch vụ đặt hàng

Một công ty vận hành Order API để tạo đơn, tính trạng thái đơn và kết nối cổng thanh toán. Nhiều nhóm tham gia:

- Nhóm Commerce Product xác định quy trình đặt hàng, mức độ ảnh hưởng đến doanh thu và phương án nghiệp vụ khi không thể nhận đơn.
- Nhóm Order Platform phát triển API, theo dõi SLI/SLO, quản lý release, xử lý lỗi ứng dụng và duy trì runbook.
- Service Desk tiếp nhận ticket từ nhân viên cửa hàng và khách hàng, phân loại vấn đề, cập nhật trạng thái.
- Nhóm Payment Integrations quản lý kết nối nhà cung cấp thanh toán và có lịch trực riêng.

Service profile ghi Commerce Product là Business Owner, Order Platform là Technical Owner, Service Desk là Support Contact; Payment Integrations được ghi là dependency owner. Nhóm Order Platform có lịch on-call và escalation sang nhóm nền tảng khi lỗi liên quan đến hạ tầng dùng chung.

Khi người dùng báo không tạo được đơn, Service Desk ghi nhận thời điểm, cửa hàng hoặc nhóm người dùng bị ảnh hưởng và mã giao dịch liên quan theo quy định dữ liệu. Nếu nhiều người dùng cùng bị ảnh hưởng, ticket được chuyển theo mức độ sự cố. Order Platform kiểm tra tỷ lệ tạo đơn thành công, traces và dependency; nếu lỗi ở cổng thanh toán, nhóm này liên hệ Payment Integrations. Commerce Product quyết định có tạm dừng nhận đơn hoặc dùng quy trình thay thế hay không. Service Desk truyền đạt hướng dẫn và trạng thái đã được phê duyệt.

Nhờ phân định như vậy, mỗi nhóm biết rõ phần việc của mình. Người dùng không phải tự tìm kỹ sư, kỹ sư không phải tự quyết định chính sách kinh doanh và Business Owner không cần trực tiếp truy cập hạ tầng để biết tác động.

## 12. Những lỗi thường gặp khi lập hồ sơ ownership

- **Chỉ ghi một tên cá nhân:** khi người đó nghỉ phép, chuyển nhóm hoặc rời công ty, không còn ai nhận trách nhiệm. Hãy ghi nhóm, kênh chính và người dự phòng.
- **Nhầm người tạo hệ thống với owner:** tác giả ban đầu có thể không còn phụ trách. Ownership phải được xác nhận theo trách nhiệm hiện tại.
- **Gộp nghiệp vụ và kỹ thuật:** quyết định ưu tiên kinh doanh và quyết định triển khai kỹ thuật có căn cứ khác nhau. Cần chỉ rõ ai có thẩm quyền cho từng loại quyết định.
- **Dùng support mailbox làm escalation:** kênh tiếp nhận ticket không nhất thiết được giám sát để xử lý sự cố khẩn cấp. Cần có tuyến trực và chuyển cấp riêng.
- **Không ghi giờ hỗ trợ:** người dùng không biết khi nào được phản hồi và người trực không biết phạm vi cam kết.
- **Không có backup contact:** một đầu mối duy nhất tạo điểm lỗi đơn cho quy trình liên hệ.
- **Không kiểm tra quyền truy cập:** người được giao trách nhiệm có thể không mở được dashboard, log hoặc công cụ production.
- **Bỏ qua dependency owner:** nhóm dịch vụ không thể tự xử lý lỗi ở hệ thống bên ngoài nếu không có kênh phối hợp.
- **Để hồ sơ lỗi thời:** thông tin không có ngày xác minh hoặc owner rà soát sẽ mất độ tin cậy theo thời gian.
- **Ghi bí mật vào hồ sơ:** service profile cần liên kết tới kho secrets hoặc hệ thống cấp quyền phù hợp, không lưu thông tin xác thực trực tiếp.

## 13. Checklist trước khi bàn giao

Trước khi xác nhận service profile sẵn sàng cho vận hành, hãy kiểm tra:

1. Dịch vụ, mục đích, môi trường, phạm vi và mức độ quan trọng đã được mô tả rõ.
2. Business Owner đã xác nhận tác động, ưu tiên và các quyết định nghiệp vụ thuộc thẩm quyền.
3. Technical Owner đã xác nhận phạm vi trách nhiệm, năng lực kỹ thuật và phương án hỗ trợ.
4. Support Contact có kênh tiếp nhận hoạt động, phạm vi hỗ trợ và thời gian phục vụ rõ ràng.
5. Có người dự phòng, lịch trực và escalation phù hợp với mức độ quan trọng của dịch vụ.
6. Dependency quan trọng có owner hoặc kênh hỗ trợ đã được xác minh.
7. Các vai trò biết ai quyết định, ai thực hiện, ai được tham vấn và ai cần được thông báo.
8. Người nhận bàn giao truy cập được dashboard, runbook, lịch trực và công cụ cần thiết.
9. Hồ sơ có người xác minh, ngày xác minh và quy tắc cập nhật khi có thay đổi.
10. Các khoảng trống ownership còn lại đã có owner xử lý, thời hạn và quyết định chấp nhận rủi ro nếu cần.

Service profile có giá trị khi nó giúp một người chưa quen dịch vụ tìm được đúng đầu mối và hiểu được bước tiếp theo trong lúc cần hỗ trợ. Việc phân biệt Business Owner, Technical Owner và Support Contact tạo nền tảng để phối hợp nghiệp vụ, kỹ thuật và vận hành, từ đó giảm thời gian tìm người chịu trách nhiệm và giúp quyết định trong ORR dựa trên thông tin có thể xác minh.
