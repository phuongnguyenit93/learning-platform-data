# Quản lý phản hồi và giả thuyết sản phẩm trong từng vòng cải tiến

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Xây dựng cơ chế học hỏi liên tục từ phản hồi nhà phát triển để lựa chọn, kiểm chứng và đánh giá những cải tiến đối với service catalog, software template, self-service API, golden path, guardrail và vận hành nền tảng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phản hồi (feedback)**, **tín hiệu (signal)**, **vấn đề (problem)**, **insight**, **giả thuyết (hypothesis)**, **thử nghiệm (experiment)** và **quyết định sản phẩm**.
2. Thiết kế hệ thống tiếp nhận phản hồi đa nguồn mà không đánh đồng ý kiến của một nhóm nổi bật với nhu cầu chung.
3. Tái dựng **Jobs to Be Done** và hành trình người dùng từ ticket, log, phỏng vấn và quan sát thay vì lập tức triển khai giải pháp được đề xuất.
4. Viết giả thuyết có thể kiểm chứng hoặc bác bỏ, nêu rõ đối tượng, can thiệp, cơ chế, outcome, kỳ đo, điều kiện thành công và guardrail.
5. Chọn phép thử phù hợp cho một khả năng IDP, từ nghiên cứu định tính, thử usability, prototype, pilot cho đến thử nghiệm so sánh khi điều kiện cho phép.
6. Đo đầy đủ cả tỷ lệ hoàn tất self-service, thời gian làm việc, mức bao phủ, hỗ trợ thủ công, chi phí và độ an toàn.
7. Phân biệt bằng chứng ủng hộ giả thuyết với tương quan hoặc tín hiệu chưa đủ mạnh để kết luận nhân quả.
8. Vận hành một vòng cải tiến có owner, quyết định, nhật ký học hỏi và phản hồi trở lại cho người dùng.

## 1. IDP là sản phẩm phải học từ người dùng liên tục

Một Internal Developer Platform không hoàn thành mục tiêu chỉ vì đã triển khai portal, service catalog, template và API. Giá trị của nó được xác định bởi việc lập trình viên có thể **tự hoàn thành công việc** với thời gian, rủi ro và công sức hợp lý.

Ví dụ: nhóm nền tảng phát hành API cấp namespace dev/test. Monitoring cho thấy API sẵn sàng 99,9% thời gian, nhưng người dùng vẫn gửi nhiều ticket xin môi trường. Có thể nguyên nhân là:

- Người dùng không biết API tồn tại.
- Họ không đủ quyền hoặc không hiểu cách xin quyền.
- Form yêu cầu quá nhiều thông số chuyên môn.
- Workflow thường thất bại khi quota cạn, nhưng lỗi không có cách khắc phục.
- API trả thành công khi nhận yêu cầu, trong khi tài nguyên thực tế chưa ở trạng thái READY.
- Phạm vi hỗ trợ chỉ bao phủ một phần nhỏ các yêu cầu thật sự.

Không nên tự động kết luận “cần làm một dashboard đẹp hơn” hoặc “người dùng phải được đào tạo thêm”. Cần **thu thập tín hiệu, hiểu nguyên nhân, xây giả thuyết và kiểm tra bằng chứng**.

Vòng học hỏi cốt lõi:

~~~mermaid
flowchart LR
    A["Thu thập phản hồi và dữ liệu"] --> B["Phân loại, hiểu JTBD và xác minh vấn đề"]
    B --> C["Viết giả thuyết có thể kiểm chứng"]
    C --> D["Chọn can thiệp / thử nghiệm nhỏ"]
    D --> E["Đo outcome và guardrail"]
    E --> F["Ra quyết định + lưu bài học"]
    F --> G["Phản hồi cho người dùng"]
    G --> A
~~~

Vòng lặp phải gắn với những lời hứa sản phẩm có thật: khả năng nào đang được hỗ trợ, ai được dùng, điều kiện hoàn tất, giới hạn và trách nhiệm vận hành. Nếu người dùng phàn nàn về production trong khi IDP mới chỉ hỗ trợ dev/test, phản hồi đó có thể là **nhu cầu mở rộng phạm vi**, không nhất thiết là lỗi của workflow hiện tại.

### 1.1. Các khái niệm dễ bị trộn lẫn

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Feedback** | Điều người dùng nói hoặc ghi nhận từ trải nghiệm | “Tạo môi trường mất quá nhiều thời gian” |
| **Signal** | Quan sát định tính/định lượng đáng để xem xét | 18 ticket giống nhau; p75 provisioning tăng |
| **Problem** | Trở ngại cụ thể trong một công việc | Nhóm dev/test phải chờ duyệt thủ công vì quota khó hiểu |
| **Insight** | Hiểu biết về nguyên nhân hoặc hành vi được nhiều bằng chứng hỗ trợ | Người dùng không biết có thể giảm preset để nằm trong quota |
| **Hypothesis** | Mệnh đề kiểm chứng được về thay đổi và kết quả | Hiện quota còn lại ngay trên form sẽ giảm lần gửi sai |
| **Experiment** | Can thiệp có phạm vi và kế hoạch thu thập bằng chứng | Thử form mới với nhóm dev/test trong hai tuần |
| **Decision** | Hành động dựa trên kết quả và ràng buộc | Phát hành rộng, chỉnh sửa, kiểm tra thêm hoặc dừng |

Một insight tốt không phải “có nhiều người yêu cầu nút X”, mà là “những người làm công việc Y thường dừng ở bước Z vì thiếu thông tin Q, khiến họ phải nhờ đội nền tảng”.

### 1.2. Đừng hiểu “feedback-driven” là làm mọi điều người dùng yêu cầu

Lập trình viên là người hiểu rõ trở ngại của họ nhưng không phải lúc nào cũng biết nguyên nhân hạ tầng, chính sách bảo mật hoặc giải pháp tổng thể. Họ có thể đề xuất “cho quyền cluster-admin để tự sửa deployment”, trong khi nhu cầu gốc là “xem tiến trình và khôi phục rollout nhanh, không phải chờ SRE”.

Nhóm nền tảng cần **tôn trọng vấn đề người dùng gặp**, đồng thời kiểm tra giải pháp bằng trách nhiệm về quyền, chính sách, chi phí và vận hành. Phản hồi là đầu vào quyết định sản phẩm, không phải phiếu lệnh phát triển.

## 2. Xác định người dùng và công việc muốn cải thiện

Không có một chỉ số trải nghiệm chung giải thích mọi trường hợp. Nhóm ứng dụng mới thường gặp ma sát ở onboarding; nhóm có nhiều dịch vụ gặp vấn đề lặp lại ở upgrade và triển khai; SRE cần truy vết owner, telemetry và rollback; nhóm bảo mật cần chính sách được áp nhất quán.

Trước khi phân tích feedback, ghi rõ:

1. **Persona hoặc phân khúc:** Developer mới, tech lead, đội vận hành, nhóm có workload đặc thù?
2. **Jobs to Be Done:** Họ muốn hoàn thành công việc nào, trong hoàn cảnh nào?
3. **Kết quả quan sát được:** Dịch vụ chạy, database kết nối được, deployment rollback thành công hay tìm đúng owner?
4. **Phạm vi đủ điều kiện:** Runtime, environment, loại tài nguyên, quyền, data classification, quota?
5. **Đường làm hiện tại:** Portal, CLI, API, ticket, script, copy-paste từ repository cũ?
6. **Chi phí và rủi ro:** Thời gian chờ, thao tác thủ công, lỗi policy, sự cố, tài nguyên mồ côi?

Một JTBD dạng:

> Khi nhóm bắt đầu một dịch vụ HTTP mới trên dev, tôi muốn tạo repo, pipeline và namespace theo cấu hình được hỗ trợ mà không phải trao đổi thủ công với nhiều nhóm, để có bản deploy thử đầu tiên và biết cách xem trạng thái của nó.

Dữ liệu feedback cần gắn với công việc này, không chỉ gắn với tên công cụ như Terraform hoặc một plugin portal.

### 2.1. Bản đồ hành trình để đặt feedback đúng vị trí

| Giai đoạn | Câu hỏi người dùng | Dấu hiệu ma sát |
| --- | --- | --- |
| Khám phá | “Tôi nên chọn offering nào?” | Tìm kiếm không có kết quả, chọn nhầm template |
| Chuẩn bị | “Tôi có quyền và quota chưa?” | Bị từ chối, phải hỏi người khác |
| Gửi yêu cầu | “Thông số nào tôi cần cung cấp?” | Thoát form, gửi đi gửi lại |
| Chờ thực thi | “Tài nguyên đã tạo xong chưa?” | Không có status, yêu cầu bị kẹt |
| Hoàn tất | “Ứng dụng chạy được chưa?” | API accepted nhưng health check thất bại |
| Vận hành | “Tìm log, owner và runbook ở đâu?” | Link sai, thiếu metadata |
| Thay đổi / thu hồi | “Làm sao nâng cấp hoặc xóa tài nguyên?” | Phải gửi ticket hoặc tạo workaround |

Cùng một câu than phiền “IDP chậm” có thể đại diện cho nhiều vấn đề. Gắn feedback vào đúng bước giúp tránh cải thiện nhầm thành phần.

## 3. Nguồn phản hồi: nghe từ nhiều phía

Một vòng cải tiến mạnh kết hợp **điều người dùng kể**, **điều họ thật sự làm** và **trạng thái vận hành mà hệ thống ghi nhận**.

| Nguồn | Điều có thể học | Giới hạn |
| --- | --- | --- |
| Phỏng vấn theo lần thực hiện gần đây | Động cơ, hoàn cảnh và bước khó hiểu | Mẫu nhỏ và ảnh hưởng trí nhớ |
| Quan sát thực hiện tác vụ | Chỗ người dùng dừng, chuyển công cụ, workaround | Tốn công, người được quan sát có thể thay đổi hành vi |
| Ticket hỗ trợ và chat | Vấn đề lặp, sự cố, nhu cầu chưa được đáp ứng | Thiên về nhóm chủ động hỏi; có thể trùng nhiều tin cho một vấn đề |
| Portal / CLI / API events | Funnel, tỷ lệ hoàn tất, độ trễ, lỗi theo bước | Không luôn giải thích được vì sao hành động xảy ra |
| CI/CD và provisioning state | Thời điểm, kết quả, retry, provider failure | Không tính thời gian trước khi job được khởi chạy nếu không instrument |
| Service catalog metadata | Missing owner, stale links, dịch vụ đang phụ thuộc template | Độ đúng phụ thuộc nguồn dữ liệu và cập nhật |
| Incident review và policy exception | Rủi ro hệ thống, bypass và nhu cầu ngoại lệ | Sự kiện hiếm, cần xét mức ảnh hưởng |
| Khảo sát theo tác vụ | Cảm nhận dễ dùng, tin cậy, mức tự chủ | Có thiên lệch phản hồi và cách đặt câu hỏi |
| Dữ liệu chi phí và vận hành | TCO, ticket load, tài nguyên vô chủ | Cần phân bổ đúng nhóm và capability |

Nên kết hợp tối thiểu một nguồn định tính với một nguồn định lượng khi ra quyết định đầu tư đáng kể. Số lượt gọi API chỉ cho biết hoạt động kỹ thuật; không tự phản ánh người dùng đã đạt kết quả.

### 3.1. Phỏng vấn: hỏi trải nghiệm thật, tránh câu hỏi dẫn dắt

Nên hỏi:

- “Lần gần nhất bạn tạo môi trường là khi nào? Bạn bắt đầu ở đâu?”
- “Có bước nào bạn phải chờ, thử lại hoặc tìm người hỗ trợ?”
- “Bạn nhận ra workflow thành công bằng cách nào?”
- “Nếu làm lại ngày mai, bạn sẽ chọn đường nào và vì sao?”
- “Bạn đang có cách làm thay thế nào?”
- “Trường hợp nào khiến golden path hiện tại không phù hợp?”

Tránh hỏi:

- “Bạn có thích chúng tôi xây dashboard mới không?”
- “Bạn thấy plugin này giúp tiết kiệm rất nhiều thời gian đúng không?”
- “Bạn có muốn chúng tôi thêm AI vào portal không?”

Các câu hỏi dẫn dắt dễ sinh feedback xác nhận ý tưởng có sẵn thay vì khám phá vấn đề.

### 3.2. Những người ít phát biểu cũng là một nhóm cần hiểu

Nhóm sử dụng IDP thường xuyên có thể phản hồi nhiều nhất. Nhưng cần chủ động tìm:

- Nhóm đủ điều kiện nhưng chưa từng thử.
- Nhóm bắt đầu rồi bỏ dở.
- Nhóm dùng script hoặc ticket bên ngoài để tránh nền tảng.
- Nhóm cần một workload khác giới hạn golden path.
- Developer mới hoặc người không quen công cụ hạ tầng.

Nếu chỉ hỏi những người đang hài lòng với portal, sản phẩm có thể tối ưu cho nhóm đã giỏi mà bỏ quên những người có trở ngại lớn nhất.

## 4. Thiết kế taxonomy phản hồi để dữ liệu có thể phân tích

Khi số lượng phản hồi tăng, việc gắn nhãn thống nhất giúp gom tín hiệu mà không đánh mất ngữ cảnh.

Một taxonomy tham khảo:

| Chiều | Các giá trị ví dụ | Vì sao hữu ích |
| --- | --- | --- |
| **Loại** | Bug, how-to, feature request, reliability, exception, docs, security | Chọn đường xử lý đúng |
| **Job** | Create service, provision resource, deploy, discover owner, debug, retire | Liên kết feedback với nhu cầu |
| **Bước** | Discover, configure, authorize, execute, verify, operate | Nhận diện điểm nghẽn |
| **Capability** | Service template, self-service API, catalog, guardrail, CI/CD | Tìm owner kỹ thuật |
| **Cohort** | Developer mới/cũ, runtime, môi trường, loại workload | Phát hiện khác biệt nhóm |
| **Tác động** | Cosmetic, mất thời gian, chặn công việc, rủi ro nghiêm trọng | Phân loại mức ưu tiên |
| **Tình trạng bằng chứng** | Unverified, corroborated, measured, disproven | Tránh khẳng định quá sớm |
| **Trạng thái xử lý** | New, triaged, investigating, decided, resolved, closed | Theo dõi vòng phản hồi |
| **Phạm vi** | Supported, assisted, preview, out-of-scope | Phân biệt bug với nhu cầu mở rộng |

Đừng dùng quá nhiều tag không ai có thời gian nhập. Bắt đầu từ số chiều giúp trả lời quyết định thật; mở rộng khi đã biết câu hỏi phân tích cần giải quyết.

### 4.1. Ghi phản hồi có cấu trúc nhưng không mất lời kể gốc

Ví dụ bản ghi minh họa:

~~~yaml
apiVersion: platform.example.org/v1
kind: DeveloperFeedback
metadata:
  id: feedback-2026-072
  receivedAt: "2026-11-18"
  source: support-ticket
  relatedRequestId: req-63a
spec:
  userSegment: onboarding-developer
  team: team-orders
  job: provision-dev-environment
  journeyStep: configure
  capability: namespace-self-service
  offeringVersion: "1"
  category: usability
  originalObservation: "Khong biet con bao nhieu quota CPU"
  observedEffect: "Thu lai nhieu lan truoc khi gui ticket"
  evidence:
    - request-status-link
    - sanitized-support-ticket
  eligibility: supported-scope
  evidenceLevel: unverified
  privacyClass: internal
  status: triaged
  owner: platform-product
~~~

Đây là schema **minh họa**, không phải định dạng chuẩn của một sản phẩm cụ thể. Cần giữ nội dung gốc hoặc tham chiếu hợp lệ để người phân tích không làm biến dạng ý người gửi. Trường mô tả nên loại bỏ secret, token, log nhạy cảm và dữ liệu cá nhân không cần thiết.

### 4.2. Phân biệt số lượt phản hồi với số vấn đề độc lập

Một người có thể đăng cùng một lỗi ở chat, ticket và incident. Ba bản ghi không nhất thiết là ba người bị ảnh hưởng.

Cần duy trì tối thiểu:

- Feedback ID để lưu nguồn và sự kiện.
- **Problem ID** để gom phản hồi về cùng một trở ngại.
- **Affected team/request/journey** để ước lượng độ phủ.
- Trạng thái duplicate hoặc liên kết vấn đề.
- Độ tin cậy và ngày dữ liệu được cập nhật.

Một phản hồi lặp của nhiều người vẫn là tín hiệu quan trọng, nhưng không được cộng trùng vô hạn khi tính tần suất.

## 5. Vòng đời tiếp nhận và đóng phản hồi

Feedback nên được xử lý như một tài sản sản phẩm có người phụ trách, không phải tin nhắn trôi trong chat.

~~~mermaid
flowchart TD
    A["Feedback mới từ nhiều kênh"] --> B["Ghi nguồn và phân loại"]
    B --> C{"Incident / security risk?"}
    C -->|Có| D["Tuyến khẩn cấp, on-call hoặc policy owner"]
    C -->|Không| E["Gắn job, scope, problem ID"]
    E --> F{"Đủ ngữ cảnh?"}
    F -->|Không| G["Xin thông tin cần thiết"]
    G --> E
    F -->|Có| H["Triangulate + discovery"]
    H --> I["Giả thuyết / backlog / tài liệu / no action"]
    I --> J["Thử nghiệm và quyết định"]
    D --> K["Kết quả và thông báo"]
    J --> K
    K --> L["Đóng vòng phản hồi + lưu bài học"]
~~~

Không đưa incident nghiêm trọng vào hàng chờ bình thường của product discovery. Ngược lại, không biến mọi ý tưởng về template thành incident chỉ vì người gửi muốn triển khai nhanh.

### 5.1. Trạng thái feedback khác trạng thái roadmap

| Trạng thái feedback | Ý nghĩa |
| --- | --- |
| **Received** | Đã nhận được, có ID và nơi theo dõi |
| **Triaged** | Đã phân loại và có owner xử lý tiếp |
| **Needs context** | Cần dữ liệu bổ sung để hiểu vấn đề |
| **Investigating** | Đang xác minh nguyên nhân và mức độ ảnh hưởng |
| **Linked to hypothesis** | Đã gắn với giả thuyết hoặc nghiên cứu đang tiến hành |
| **Resolved by guidance/fix** | Đã giải quyết bằng tài liệu, cấu hình hoặc sửa lỗi |
| **Considered for roadmap** | Được cân nhắc ưu tiên, chưa đồng nghĩa cam kết giao |
| **Deferred / declined** | Chưa đầu tư, có lý do và lựa chọn khác nếu có |
| **Closed with outcome** | Người gửi có thể xem kết quả và liên kết liên quan |

**Được ghi nhận không có nghĩa được chấp thuận**, và **vào backlog không có nghĩa có ngày phát hành**. Đóng vòng phản hồi là cung cấp một quyết định rõ, không nhất thiết phải xây tính năng theo đề xuất ban đầu.

### 5.2. Trách nhiệm tối thiểu

| Việc | Owner gợi ý | Kết quả |
| --- | --- | --- |
| Tiếp nhận, routing và phản hồi ban đầu | Developer Experience / support | Request ID, loại, owner |
| Phân tích vấn đề, phỏng vấn, ưu tiên | Platform product owner | Problem statement, evidence |
| Telemetry và root cause kỹ thuật | Capability owner / platform engineer | Error pattern, baseline |
| Rủi ro bảo mật và ngoại lệ | Security/policy owner | Kiểm soát bắt buộc và quyết định |
| Thiết kế/thực hiện thay đổi | Nhóm sở hữu capability | Experiment, release |
| Theo dõi outcome và guardrail | Product + engineering + SRE khi cần | Decision report |
| Cập nhật tài liệu/roadmap và trả lời người gửi | Product / DevEx | Closed loop, link, lý do |

Các chức danh có thể khác theo tổ chức. Điều cần có là ai chịu trách nhiệm cuối cho mỗi bước.

## 6. Từ phản hồi rời rạc đến một vấn đề có bằng chứng

Một cụm phản hồi về “cấp namespace khó dùng” có thể có nhiều nguyên nhân:

- Người mới không biết tìm offering.
- Người dùng hiểu sai quyền hiện có.
- Preset tài nguyên mặc định quá lớn so với quota còn lại.
- API đôi khi trả lỗi 500 thay vì một thông báo quota rõ ràng.
- Việc chờ phê duyệt nằm ngoài thời gian đo của workflow.
- Tài nguyên đã tạo nhưng không có status để kiểm tra.

Cần **phân tách vấn đề** trước khi quyết định can thiệp. Một bảng phân tích:

| Tín hiệu | Giả thuyết nguyên nhân ban đầu | Kiểm tra tiếp theo |
| --- | --- | --- |
| Nhiều ticket hỏi “cấp namespace ở đâu?” | Khả năng khám phá chưa tốt | Test tìm offering từ portal |
| Nhiều lỗi QUOTA_EXCEEDED khi dùng preset small | Preset và quota không phù hợp | Phân tích quota khả dụng theo cohort |
| Nhiều request PENDING quá lâu | Workflow hoặc dependency bị kẹt | Event timeline theo bước, provider state |
| API thành công nhưng app không deploy được | Tiêu chí READY chưa phản ánh sử dụng thực | Connectivity/access smoke test |
| Người dùng xin cluster-admin | Thiếu đường xử lý tác vụ đặc thù | Phỏng vấn JTBD, tìm quyền tối thiểu tương ứng |
| Ít ticket nhưng adoption thấp | Nhóm có thể đang dùng workaround | Phỏng vấn non-users, đo coverage và exposure |

Các nguyên nhân trong bảng đều là **giả thuyết**, chưa phải root cause. Chỉ sau khi có bằng chứng mới chuyển thành insight.

### 6.1. Mẫu problem statement

Một mô tả đủ dùng:

> Đối với **nhóm phát triển đủ điều kiện tự cấp namespace dev/test**, ở bước **chọn cấu hình**, nhiều người không thấy quota còn lại. Họ gửi request vượt quota và phải thử lại hoặc mở ticket. Dữ liệu ticket và event ban đầu cho thấy đây là trở ngại lặp lại; chưa xác định được bao nhiêu lỗi do default so với do hướng dẫn.

Câu này chỉ ra **ai**, **ở đâu**, **hậu quả**, **bằng chứng** và **điều còn chưa biết**. Nó không mặc định giải pháp phải là “thêm wizard AI”.

## 7. Quản lý problem backlog và evidence map

Một IDP có thể nhận hàng trăm đề xuất nhưng chỉ một số ít vấn đề lõi. Nên duy trì **problem backlog** riêng hoặc phân biệt rõ với delivery backlog.

| Trường | Mô tả |
| --- | --- |
| Problem ID | Định danh ổn định để gom feedback |
| JTBD/persona | Công việc và người dùng bị ảnh hưởng |
| Scope | Workload, environment, runtime, đội đủ điều kiện |
| Baseline | Tần suất, thời gian, completion, ticket hoặc rủi ro |
| Evidence | Interview, logs, events, quan sát, ngày thu thập |
| Severity/impact | Tác động đến công việc và nghĩa vụ |
| Confidence | Mức tin cậy của phân tích hiện tại |
| Related hypotheses | Các lý giải hoặc can thiệp cần kiểm tra |
| Dependencies | API, service catalog, IAM, policy, CI/CD, template |
| Status/owner | Ai đang nghiên cứu, chờ gì, khi nào xem lại |

### 7.1. Evidence map tránh kết luận từ một nguồn

Ví dụ với vấn đề quota:

| Bằng chứng | Ủng hộ điều gì? | Chưa chứng minh điều gì? |
| --- | --- | --- |
| 14/60 lượt provisioning đủ điều kiện bị từ chối vì quota | Lỗi quota phổ biến trong mẫu đo | Vì sao người dùng chọn cấu hình vượt quota |
| 9 ticket hỏi về quota | Có người không hiểu đường khắc phục | Mọi người bị từ chối đều cần hỗ trợ |
| 5 cuộc phỏng vấn đều nói “không thấy quota còn lại” | UX hiện thiếu thông tin rõ với nhóm này | Hiện quota lên form chắc chắn tăng completion |
| Một nhóm có nhiều request retry | Retry làm tăng độ trễ và ticket | Các request là nhu cầu độc lập |

Đừng đưa tổng số **14 lỗi + 9 ticket + 5 phỏng vấn** vào một phép đếm “28 người bị ảnh hưởng”; nhiều dòng có thể thuộc cùng những hành trình.

### 7.2. Mức độ tin cậy là một thuộc tính có thể thay đổi

Một nhãn định tính đơn giản:

- **Thấp:** chỉ có ý kiến/giả định đơn lẻ, chưa biết tần suất.
- **Trung bình:** nhiều nguồn độc lập chỉ cùng vấn đề, baseline còn thiếu.
- **Cao:** có định nghĩa cohort, phép đo và tái hiện được nguyên nhân hoặc hành vi.

Không gán độ chính xác giả bằng các điểm 0,873 khi tổ chức chưa định nghĩa cách tính. Có thể ghi confidence cùng lý do và bằng chứng sẽ làm thay đổi mức đánh giá.

## 8. Viết giả thuyết sản phẩm có thể bác bỏ

Giả thuyết tốt là một mệnh đề có điều kiện mà kết quả thực tế **có thể khiến chúng ta kết luận rằng giả định ban đầu không đúng hoặc chưa được chứng minh**.

Công thức:

> **Với** [phân khúc/điều kiện], **nếu** [thay đổi], **thì** [outcome] sẽ [mức thay đổi trong kỳ đo], **vì** [cơ chế tác động]. **Thành công khi** [tiêu chí], **với điều kiện** [guardrail]; **nếu không đạt** thì [quyết định].

Ví dụ:

> Với các nhóm đủ điều kiện cấp namespace dev/test, nếu form hiển thị quota còn lại và gợi ý preset trong giới hạn, tỷ lệ yêu cầu hoàn tất self-service sẽ tăng từ baseline 65% lên ít nhất 80% trong pilot bốn tuần, vì người dùng tránh được lỗi cấu hình vượt quota. Đồng thời, số vi phạm policy không tăng và chi phí tài nguyên trung bình không vượt ngưỡng đã phê duyệt.

Giả thuyết này cụ thể hơn “Cải thiện Developer Experience bằng quota dashboard”.

### 8.1. Các thành phần cần có

| Thành phần | Ví dụ |
| --- | --- |
| **Who** | Các nhóm có quyền tự cấp namespace dev/test |
| **Context** | Trên offering version 1, trong quota hiện có |
| **Intervention** | Hiển thị quota còn lại và gợi ý preset phù hợp |
| **Mechanism** | Giảm request bị từ chối, giảm retry và xin hỗ trợ |
| **Primary outcome** | Tỷ lệ hành trình đủ điều kiện hoàn tất không cần hỗ trợ |
| **Baseline** | 65% theo phép đo đã định nghĩa |
| **Threshold** | Ít nhất 80% trong kỳ pilot, kèm kích thước mẫu |
| **Secondary metrics** | p75 thời gian, retry và ticket trên 100 yêu cầu |
| **Guardrails** | Không bypass quota/IAM; không tăng orphan resources |
| **Time/cohort** | Bốn tuần, nhóm pilot có điều kiện tương đồng |
| **Decision rule** | Mở rộng, sửa hoặc dừng theo bằng chứng và độ tin cậy |

Ngưỡng ở ví dụ chỉ minh họa cách thiết kế giả thuyết, **không phải mục tiêu chung cho mọi IDP**.

### 8.2. Phân biệt ba loại giả thuyết

1. **Giả thuyết vấn đề:** “Thất bại provisioning chủ yếu đến từ người dùng không thấy quota còn lại”.
2. **Giả thuyết giải pháp:** “Hiển thị quota ở bước chọn preset giảm lỗi gửi request vượt quota”.
3. **Giả thuyết tác động:** “Giảm lỗi quota sẽ tăng completion và giảm thời gian đến namespace READY mà không tăng chi phí/rủi ro”.

Mỗi loại cần bằng chứng khác nhau. Nếu chưa xác minh nguyên nhân, đừng đặt cược ngay vào một UI lớn. Có thể thử bằng tài liệu hoặc hiển thị quota nhỏ để giảm bất định trước.

### 8.3. Giả thuyết không nên được viết để luôn đúng

Ví dụ yếu:

> Nếu cải tiến portal, trải nghiệm của developer sẽ tốt hơn.

Không có đối tượng, can thiệp, chỉ số hay trường hợp thất bại. Sau phát hành, mọi tín hiệu tích cực đều có thể bị diễn giải là thành công.

Ví dụ tốt hơn:

> Khi người dùng mới tìm template HTTP, nếu trang bắt đầu hiển thị các lựa chọn theo workload thay vì tên công cụ, tỷ lệ chọn đúng template ngay lần đầu sẽ tăng tối thiểu 15 điểm phần trăm trong usability study với kịch bản chuẩn, không tăng thời gian tìm kiếm ở nhóm người dùng lâu năm.

Có thể bác bỏ nếu người dùng vẫn chọn sai, không tìm ra mục hoặc nhóm khác bị chậm.

## 9. Hypothesis registry: lưu điều đã học, không chỉ backlog tính năng

Một **hypothesis registry** giúp nhóm không lặp cùng cuộc tranh luận khi người phụ trách thay đổi.

Ví dụ schema mô phỏng:

~~~yaml
apiVersion: platform.example.org/v1
kind: ProductHypothesis
metadata:
  id: hyp-quota-visibility-01
  owner: platform-product
  createdAt: "2026-11-20"
spec:
  problemId: problem-namespace-quota-01
  job: provision-dev-environment
  cohort:
    environments: [dev, test]
    eligibility: standard-namespace-offering
  statement: >
    Hien quota va goi y preset se giam request vuot han muc,
    tu do tang ti le self-service completion.
  intervention:
    type: ui-and-api-guidance
    scope: quota-display-and-compatible-presets
  baseline:
    completionRate: 0.65
    measurementWindow: previous-four-weeks
  primaryMetric:
    name: eligible-journey-completion
    target: 0.80
  secondaryMetrics:
    - p75-request-to-ready
    - quota-denials-per-100-journeys
    - support-tickets-per-100-journeys
  guardrails:
    - no-policy-bypass
    - resource-cost-within-approved-budget
    - no-rise-in-orphaned-resources
  experiment:
    design: phased-pilot
    plannedDurationWeeks: 4
  evidenceLevel: medium
  status: proposed
  decisionRule:
    pass: rollout-after-risk-and-operations-review
    fail: revise-or-test-different-cause
~~~

Đây là định dạng dạy học, không phải chuẩn của một plugin hoặc công cụ quản lý sản phẩm cụ thể. Registry cần ghi cả kết quả **không ủng hộ giả thuyết**, vì đó là phần học hỏi có giá trị.

### 9.1. Liên kết các thực thể để truy vết

Nên liên kết theo chuỗi:

~~~text
Feedback IDs
  -> Problem ID + evidence
  -> Hypothesis ID
  -> Experiment / rollout ID
  -> Metrics + findings
  -> Decision ID
  -> Offering / template / policy version
  -> Follow-up feedback
~~~

Nhờ đó, khi một nhóm hỏi “Tại sao template mới không tự động tăng quota?”, đội platform có thể xem lại giả thuyết, policy và dữ liệu pilot thay vì dựa vào trí nhớ của người viết.

## 10. Định nghĩa đúng phép đo trước khi thử nghiệm

Một giả thuyết thiếu **định nghĩa sự kiện và mẫu số** sẽ cho kết quả khó so sánh.

### 10.1. Đo outcome cuối hành trình

Với công việc “cấp namespace dev/test”, nên phân biệt:

- **Started:** người dùng bắt đầu một yêu cầu có chủ đích.
- **Eligible:** yêu cầu thuộc phạm vi offering tại thời điểm bắt đầu.
- **Submitted:** request đã được gửi hợp lệ.
- **Accepted:** workflow đã nhận để xử lý.
- **Ready:** namespace tồn tại, quyền và kiểm tra sử dụng phù hợp.
- **Self-served:** người dùng hoàn tất mà không cần nhân sự platform thao tác thay.
- **Abandoned:** hành trình dừng không có kết quả trong giới hạn thời gian được định nghĩa.
- **Failed:** yêu cầu kết thúc với lỗi có phân loại.

HTTP 202 Accepted **không phải** kết quả READY. Cũng không được gộp request do retry mạng thành nhiều nhu cầu độc lập nếu người dùng vẫn chỉ cố cấp một tài nguyên.

### 10.2. Các mẫu số cần công bố

Giả sử 100 yêu cầu tạo môi trường trong tháng:

- 70 yêu cầu thuộc offering tiêu chuẩn.
- 56 trong 70 yêu cầu đủ điều kiện hoàn tất self-service.
- 14 yêu cầu đủ điều kiện bị lỗi, bỏ dở hoặc cần can thiệp.
- 30 yêu cầu khác nằm ngoài scope.

Khi đó:

\[
\text{Coverage} = 70/100 = 70\%
\]

\[
\text{Completion within scope} = 56/70 = 80\%
\]

\[
\text{Fully self-served demand} = 56/100 = 56\%
\]

Chỉ báo 80% sẽ che giấu 30% nhu cầu chưa được phục vụ. Chỉ báo 56% có thể che giấu cải thiện thật trong phạm vi pilot. Báo cáo nên dùng cả hai góc nhìn và chỉ ra **độ bao phủ** so với **chất lượng trong scope**.

### 10.3. Đo thời gian và công sức đúng nghĩa

Ba đại lượng khác nhau:

| Đại lượng | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Elapsed time** | Từ lúc người dùng có nhu cầu/bắt đầu hành trình đến kết quả dùng được | 4 giờ tính cả chờ |
| **Hands-on effort** | Thời gian người dùng hoặc đội hỗ trợ thực sự thao tác | 20 phút cấu hình/tìm lỗi |
| **Machine execution time** | Thời gian workflow/engine chạy | 6 phút provisioning |

Không được tự chuyển “giảm một ngày chờ” thành “tiết kiệm một ngày lao động”. Đó có thể là cải thiện lead time rất lớn, nhưng giá trị kinh tế cần mô hình riêng và tránh đếm đôi.

### 10.4. Telemetry mẫu

~~~json
{
  "event": "idp_journey_completed",
  "journey": "provision_dev_namespace",
  "offeringVersion": "1",
  "requestId": "req-63a",
  "userCohort": "new-developer",
  "environment": "dev",
  "eligible": true,
  "usedSelfService": true,
  "completedWithoutManualHelp": true,
  "startToReadySeconds": 840,
  "retryCount": 0,
  "failureCategory": null,
  "experimentId": "pilot-quota-visibility"
}
~~~

Telemetry thật cần chính sách retention, quyền truy cập và dữ liệu tối thiểu. Không ghi token, secret, nội dung nhạy cảm hoặc thông tin cá nhân không cần thiết chỉ để tăng khả năng phân tích sản phẩm.

## 11. Chọn thử nghiệm nhỏ nhất đủ trả lời câu hỏi

Không phải mọi giả thuyết đều cần A/B test hoặc phát triển tính năng.

| Điều chưa biết | Phép thử phù hợp | Bằng chứng có thể thu |
| --- | --- | --- |
| Người dùng có gặp vấn đề thật không? | Phỏng vấn theo tác vụ, quan sát, phân tích ticket | JTBD, điểm nghẽn, tần suất sơ bộ |
| Vì sao họ chọn đường vòng? | Shadowing và phỏng vấn non-users | Nguyên nhân, mức tin cậy, ràng buộc |
| Họ có hiểu thông báo và cách sửa lỗi không? | Usability test hoặc prototype | Tỷ lệ hiểu đúng, số thao tác, thời gian |
| API có đủ an toàn và khả thi không? | Technical spike, contract test, sandbox pilot | Tính đúng đắn, quyền, retry, cleanup |
| Can thiệp có cải thiện outcome không? | Pilot có đo baseline; so sánh cohort khi phù hợp | Completion, p75, ticket, guardrail |
| Thay đổi có tạo ảnh hưởng dài hạn không? | Phát hành theo giai đoạn và theo dõi hậu triển khai | Usage, TCO, incident, độ phủ theo kỳ |

### 11.1. Nguyên tắc chọn kích thước thử nghiệm

Chọn **phạm vi nhỏ nhất có khả năng cho thấy kết quả sử dụng thực**:

- Một loại workload phổ biến.
- Một môi trường hoặc nhóm người dùng xác định.
- Một thay đổi giao diện/contract hoặc workflow.
- Có trạng thái, cách kiểm tra đầu ra, đường rollback và owner hỗ trợ.
- Đo được primary outcome và guardrails.
- Không cần hỗ trợ mọi runtime, cloud và loại tài nguyên ngay.

Tối giản thử nghiệm không có nghĩa cắt IAM, policy, audit hoặc kiểm soát dữ liệu bắt buộc. Không dùng người dùng production hoặc dữ liệu nhạy cảm làm vật thử nghiệm khi chưa có cơ chế phê duyệt và an toàn phù hợp.

## 12. Thiết kế thí nghiệm: chọn mức chặt chẽ phù hợp

### 12.1. Usability test và prototype

Nếu giả thuyết là “người dùng không hiểu sự khác biệt giữa Create Service và Provision Resource”, một prototype có thể đủ để kiểm tra:

- Người dùng chọn đúng hành động không?
- Mất bao lâu để tìm đúng offering?
- Họ giải thích được giới hạn hỗ trợ không?
- Họ hiểu các bước tiếp theo khi bị từ chối vì policy không?

Một bài usability study nhỏ có thể nhận diện vấn đề rõ nhưng không tự chứng minh tác động lên toàn bộ tổ chức. Hãy dùng nó để sửa hướng thiết kế rồi tiếp tục đo khi phát hành.

### 12.2. Pilot theo nhóm hoặc môi trường

Với workflow provisioning, có thể thử nhóm dev/test đã đủ điều kiện, đảm bảo đường cũ vẫn có thể dùng hoặc rollback nếu có sự cố. Pilot phải nêu:

- Ai vào cohort và vì sao.
- Thời điểm bắt đầu/kết thúc.
- Điều kiện loại trừ.
- Phiên bản offering/template/policy.
- Giới hạn quota và phân loại dữ liệu.
- Cách nhận hỗ trợ và xử lý sự cố.
- Điều kiện mở rộng, dừng hoặc cần sửa.

### 12.3. Thử nghiệm so sánh

Nếu có đủ lưu lượng, tính tương đương về đối tượng và tổ chức cho phép, một thử nghiệm A/B hoặc phân nhóm ngẫu nhiên có thể tăng khả năng suy luận nhân quả đối với giao diện hay cách hướng dẫn.

Tuy nhiên, trong IDP:

- Số nhóm có thể nhỏ và khác nhau về kinh nghiệm.
- Một nhóm có thể chia sẻ hướng dẫn/kinh nghiệm với nhóm khác, gây nhiễm.
- Lỗi provisioning phụ thuộc quota, cluster load, pipeline và kỳ release.
- Không thể tùy tiện cho một nhóm bỏ kiểm soát bảo mật chỉ để so sánh.
- Hiệu ứng học tập có thể làm nhóm dùng sau nhanh hơn.

Vì vậy không phải lúc nào A/B cũng khả thi. Có thể dùng phased rollout, so sánh theo cohort, hoặc trước–sau có ghi nhận biến nhiễu. Quan trọng là **không tuyên bố quan hệ nhân quả chắc chắn hơn mức thiết kế cho phép**.

### 12.4. Guardrail và điều kiện dừng

Một can thiệp giúp hoàn tất nhanh hơn nhưng mở đường bypass policy là không chấp nhận được.

Ví dụ guardrails:

- Không tăng quyền hiệu lực ngoài chính sách.
- Không tăng tỷ lệ tài nguyên không có owner/TTL.
- Không tăng nghiêm trọng lỗi provisioning hoặc incident.
- Không vượt quota/budget được phê duyệt.
- Không lộ secret hoặc dữ liệu nhạy cảm vào event/log.
- Không làm suy giảm đáng kể trải nghiệm nhóm đang dùng workflow chuẩn.

Điều kiện dừng phải được quyết định trước khi pilot và có owner đủ thẩm quyền. Không chờ đến hết kỳ đo nếu đã có sự cố nghiêm trọng.

## 13. Đánh giá kết quả: từ số liệu đến quyết định

Một kết quả cần trả lời bốn nhóm câu hỏi:

1. **Có đúng người và đúng công việc?** Cohort, scope, thời kỳ, version có rõ không?
2. **Outcome thay đổi như thế nào?** Baseline, mức thay đổi tuyệt đối và tương đối?
3. **Có ảnh hưởng phụ không?** Guardrail, hỗ trợ, chi phí và workload khác?
4. **Có đủ tin cậy để hành động không?** Cỡ mẫu, sai lệch, biến nhiễu và bằng chứng định tính?

### 13.1. Ví dụ kết quả trước–sau

Giả định nhóm nền tảng cải thiện thông báo quota trên self-service form. Trong hai kỳ đo:

| Chỉ số | Trước cải tiến | Sau pilot |
| --- | ---: | ---: |
| Hành trình đủ điều kiện bắt đầu | 60 | 50 |
| Hoàn tất không cần can thiệp | 36 | 40 |
| Tỷ lệ self-service hoàn tất | 60% | 80% |
| p75 từ bắt đầu tới READY | 9 giờ | 2,5 giờ |
| Ticket hỗ trợ gắn với 100 hành trình | 30 | 12 |
| Tài nguyên thiếu owner | 0 ghi nhận | 0 ghi nhận |
| Policy bypass xác minh | 0 | 0 |

Mức cải thiện completion:

\[
80\%-60\%=20\ \text{điểm phần trăm}
\]

Mức thay đổi tương đối:

\[
\frac{80\%-60\%}{60\%}\approx33{,}3\%
\]

Không gọi cải thiện “20%” nếu thực ra muốn nói **20 điểm phần trăm**, vì hai cách diễn đạt khác nhau.

**Giới hạn:** Đây là ví dụ trước–sau với mẫu vừa phải, không phải thí nghiệm ngẫu nhiên. Sự khác nhau có thể đến từ kinh nghiệm nhóm, loại workload, tải cụm, quota hoặc quy trình hỗ trợ trong kỳ. Cần phân tích theo cohort và kiểm tra telemetry, interview trước khi quy toàn bộ cải thiện cho thay đổi form.

### 13.2. Nhóm đối chứng cũng cần thận trọng

Giả sử cùng kỳ có hai cohort, mỗi cohort 40 hành trình đủ điều kiện:

- Cohort thử form mới: 30/40 thành công = **75%**.
- Cohort tiếp tục form cũ: 20/40 thành công = **50%**.
- Chênh lệch quan sát = **25 điểm phần trăm**.

Nếu người tham gia không được phân nhóm ngẫu nhiên hoặc workload khác nhau, chênh lệch có thể chịu ảnh hưởng bởi biến nhiễu. Chỉ khi thiết kế, quy mô và kiểm soát đủ mạnh mới đưa ra kết luận nhân quả phù hợp. Có thể dùng chênh lệch này như bằng chứng bổ sung cùng phân tích đường lỗi và trải nghiệm thực.

### 13.3. Đánh giá theo phân khúc

Một thay đổi có thể giúp developer mới nhưng làm chậm nhóm giàu kinh nghiệm:

| Cohort | Câu hỏi |
| --- | --- |
| Mới onboarding | Tìm đúng chức năng và hiểu chính sách nhanh hơn không? |
| Dùng thường xuyên | Có thêm bước thừa hoặc form bắt nhập lại không? |
| Runtime phổ biến | Template có cho kết quả đúng không? |
| Runtime ít phổ biến | Có bị ẩn lựa chọn hợp lệ hoặc báo lỗi mơ hồ không? |
| Dev/test | Provisioning có ổn định không? |
| Production/ngoài scope | Người dùng có hiểu giới hạn và đường xử lý không? |

Không nên tối ưu một mức trung bình che giấu trải nghiệm xấu của phân khúc cần hỗ trợ hoặc rủi ro cao.

## 14. Bốn kiểu quyết định sau vòng cải tiến

| Kết quả quan sát | Quyết định phù hợp | Điều cần ghi |
| --- | --- | --- |
| Outcome đạt ngưỡng, guardrail ổn, đủ bằng chứng | **Roll out / scale** | Phạm vi mới, owner, SLO, hỗ trợ, tiếp tục theo dõi |
| Outcome cải thiện một phần, có bước lỗi rõ | **Iterate** | Giả thuyết tiếp, can thiệp cụ thể, kỳ đo |
| Chưa đủ mẫu hoặc biến nhiễu lớn | **Investigate more** | Cần bổ sung dữ liệu nào, chi phí nghiên cứu |
| Outcome không cải thiện hoặc chi phí/rủi ro vượt giới hạn | **Stop / revert / retire** | Lý do, bằng chứng, xử lý phụ thuộc và thông báo |

Một kết quả bác bỏ giả thuyết **không phải thất bại vô ích** nếu giúp tránh mở rộng một tính năng không hiệu quả. Điều không tốt là tiếp tục đầu tư mà không thể nói đã học được gì.

### 14.1. Quy tắc quyết định phải tránh thay đổi sau khi xem số

Nếu đã đặt mục tiêu tăng completion lên ít nhất 80%, nhưng kết quả chỉ 67%, không nên tự đổi ngưỡng thành 65% rồi tuyên bố đã thành công. Có thể kết luận “đã cải thiện nhưng chưa đạt kỳ vọng”, đánh giá nguyên nhân và quyết định bước tiếp theo. Đó là phản hồi minh bạch và đáng tin hơn.

Không cần máy móc từ chối một can thiệp chỉ vì một chỉ số thiếu rất ít khi tác động rộng hơn quan trọng; nhưng quyết định ngoại lệ phải được ghi rõ bằng chứng, rủi ro và lý do.

## 15. Vòng cải tiến ngắn nhưng không tùy tiện

Nhóm IDP cần vừa duy trì độ tin cậy của nền tảng đang chạy, vừa nghiên cứu nhu cầu mới. Có thể thiết kế nhịp điều hành như sau.

| Nhịp tham khảo | Hoạt động | Kết quả |
| --- | --- | --- |
| **Liên tục** | Triage incident, security risk, bug blocking | Khôi phục và quản lý rủi ro theo mức ưu tiên |
| **Hàng tuần** | Gom feedback, review top friction, liên hệ người dùng cần thêm context | Problem backlog và owner cập nhật |
| **Mỗi 2–4 tuần** | Chọn giả thuyết, chạy thử và xem kết quả | Experiment log, quyết định lặp |
| **Hàng tháng** | Review metrics theo journey, TCO, support load, adoption, scope | Ưu tiên cải tiến và roadmap |
| **Theo kỳ sản phẩm** | Xem lại value proposition, giới hạn hỗ trợ, SLO, offering lifecycle | Mở rộng, gộp, deprecate hoặc giữ nguyên |

Đây là nhịp minh họa, không phải luật. Incident nghiêm trọng không chờ họp product hàng tuần; việc thử nghiệm ảnh hưởng production cần điều kiện an toàn và phê duyệt tương ứng.

### 15.1. Kết hợp discovery với delivery và operations

Trong mỗi chu kỳ, công việc có thể thuộc:

- **Discovery:** tìm nguyên nhân, phỏng vấn, thiết kế phép đo.
- **Experiment:** thử một thay đổi có phạm vi nhỏ.
- **Delivery:** triển khai một quyết định đã được xác minh.
- **Operations:** giữ SLO, xử lý incident, nâng cấp dependency.
- **Lifecycle:** migration hoặc ngừng hỗ trợ capability cũ.

Không chấm tất cả bằng một “story point value” đơn giản. Nghĩa vụ bảo mật hoặc độ tin cậy cần cơ chế ưu tiên phù hợp, không bị đẩy xuống chỉ vì ít lượt click.

### 15.2. Một cycle review nên có cấu trúc ngắn

Một buổi review hiệu quả có thể lần lượt trả lời:

1. **Điều gì đã thay đổi?** Baseline, mẫu số, cohort, phiên bản.
2. **Vấn đề nào có tác động lớn nhất?** Quan sát và mức tin cậy.
3. **Chúng ta đã thử giả thuyết nào?** Can thiệp và kỳ đo.
4. **Kết quả có đạt ngưỡng không?** Primary metric và guardrail.
5. **Điều gì chưa biết?** Sai số, biến nhiễu, phản hồi trái chiều.
6. **Quyết định gì?** Giữ, sửa, mở rộng, dừng, ai sở hữu, khi nào xem lại.
7. **Ai cần được thông báo?** Người gửi feedback, pilot teams, owner ứng dụng, Security/SRE.

Tập trung vào **quyết định và học hỏi**, không biến cuộc họp thành trình diễn dashboard.

## 16. Phản hồi trở lại cho người dùng: đóng vòng học hỏi

Người dùng có thể mất niềm tin nếu họ liên tục nêu vấn đề nhưng không biết có ai nghe, nghiên cứu hoặc quyết định gì.

Đóng vòng không đồng nghĩa mọi yêu cầu đều phải được làm. Một phản hồi tốt nên gồm:

- Xác nhận vấn đề và đối tượng đã hiểu.
- Thông tin điều tra hoặc bằng chứng đủ chia sẻ.
- Quyết định hiện tại và lý do.
- Điều sẽ thay đổi hoặc vì sao chưa ưu tiên.
- Workaround hoặc đường hỗ trợ nếu có.
- Đường theo dõi và thời điểm cập nhật phù hợp.

### 16.1. Ví dụ phản hồi khi giả thuyết được ủng hộ

> “Chúng tôi đã thử hiển thị quota còn lại ngay ở bước chọn preset cho nhóm dev/test. Trong pilot, tỷ lệ hoàn tất self-service tăng, đồng thời số lỗi vượt quota giảm; kết quả vẫn được theo dõi theo phiên bản và nhóm người dùng. Nhóm sẽ chuẩn bị mở rộng sau khi hoàn tất kiểm tra policy, hỗ trợ và tài liệu. Cảm ơn các nhóm đã cung cấp ví dụ request và phản hồi.”

Cần tránh đưa con số chính xác nếu chưa xác minh phương pháp đo hoặc phạm vi.

### 16.2. Ví dụ phản hồi khi chưa chọn đầu tư

> “Nhu cầu tạo PostgreSQL production đã được ghi nhận và liên kết với nhóm trường hợp cần workload stateful. Hiện offering tự phục vụ chỉ hỗ trợ dev/test; để mở production cần làm rõ backup, restore, SLO, owner on-call và các kiểm soát dữ liệu. Chúng tôi chưa cam kết thời điểm phát hành, nhưng sẽ tiếp tục thu thập tần suất nhu cầu và đánh giá phương án hỗ trợ có điều kiện.”

Thông báo có lý do và đường tiếp theo tốt hơn “không có trong roadmap”.

### 16.3. Công bố điều đã học trên roadmap và tài liệu

Khi giả thuyết chuyển thành tính năng thực:

1. Cập nhật offering scope và trạng thái hỗ trợ.
2. Gắn template/API version và release note.
3. Nêu kết quả thử nghiệm theo phạm vi và mức tin cậy phù hợp.
4. Mô tả thay đổi hành vi, giới hạn và chính sách.
5. Đưa người dùng tới hướng dẫn mới, hỗ trợ và migration nếu cần.
6. Tiếp tục đo outcome hậu phát hành để phát hiện suy giảm.

Một kết luận pilot không tự biến beta thành supported. Cần kiểm tra ownership, vận hành, SLI/SLO và trách nhiệm trước khi mở phạm vi.

## 17. Quản lý tri thức bằng decision log

Feedback, giả thuyết và kết quả thường mất đi khi nhân sự thay đổi hoặc công cụ quản lý backlog chuyển đổi. **Decision log** ngắn gọn giúp ghi nhớ vì sao một lựa chọn được đưa ra.

~~~yaml
kind: ProductDecision
apiVersion: platform.example.org/v1
metadata:
  id: decision-2026-021
  owner: platform-product
  decidedAt: "2026-12-01"
spec:
  problemId: problem-namespace-quota-01
  hypothesisId: hyp-quota-visibility-01
  intervention: quota-guidance-on-create-form
  experimentId: pilot-quota-visibility
  observedResults:
    baselineCompletion: 0.60
    pilotCompletion: 0.80
    measurementType: before-after
    caveat: "Different cohorts and limited sample"
  guardrails:
    policyBypassObserved: 0
    costReview: passed-for-pilot
  decision: iterate-then-expand
  rationale: >
    Co tin hieu completion cai thien nhung can kiem tra
    lai voi cohort rong va bo sung handling cho quota thay doi.
  alternatives:
    - quota-increase-for-all
    - mandatory-training
  nextSteps:
    - add-quota-freshness-warning
    - test-status-error-guidance
    - review-support-capacity
  nextReview: monthly-product-review
~~~

Mẫu này không phải định dạng bắt buộc. Điều quan trọng là liên kết được **nhu cầu – giả thuyết – kết quả – quyết định – trách nhiệm** và ghi rõ cả hạn chế của bằng chứng.

### 17.1. Những trường không nên thiếu

- Người quyết định, ngày và phạm vi quyền quyết định.
- Vấn đề, nhóm người dùng, phiên bản capability.
- Bằng chứng chính và nguồn hợp lệ.
- Những phương án đã cân nhắc.
- Giả định và giới hạn của phép đo.
- Outcome, guardrail, chi phí vận hành.
- Quyết định và bước tiếp theo.
- Điều kiện xem lại hoặc thay đổi quyết định.

Không nhất thiết tạo hệ thống quản trị tài liệu phức tạp; một bản ghi nhỏ liên kết từ issue tracker hoặc kho tài liệu cũng có thể đủ.

## 18. Trường hợp tổng hợp: cải thiện golden path tạo dịch vụ HTTP

**Bối cảnh giả định:** Công ty Hải Đăng có 18 nhóm phát triển. IDP cung cấp service catalog, hai template HTTP, API cấp namespace dev/test và pipeline build/deploy chuẩn. Mục tiêu sản phẩm là giúp nhóm mới tự tạo và triển khai dịch vụ thử đầu tiên mà không cần ticket thủ công.

### 18.1. Thu phản hồi

Trong sáu tuần, nhóm platform ghi nhận:

- Người dùng nhiều lần hỏi “tại sao đã tạo repo nhưng chưa có môi trường?”.
- Một số request được API chấp nhận nhưng bị kẹt ở bước cấp namespace.
- Tài liệu không nói rõ thời điểm nào service đã sẵn sàng.
- Ticket hỗ trợ hiếm khi có correlation ID, khiến điều tra kéo dài.

Nhóm xem event theo bước, quan sát ba developer mới và phỏng vấn thêm những người đã bỏ dở. Họ tránh kết luận vội rằng cần thay toàn bộ workflow engine.

### 18.2. Viết ba giả thuyết theo thứ tự kiểm tra

| ID | Giả thuyết | Phép thử nhỏ |
| --- | --- | --- |
| **H1 — Visibility** | Người dùng cần trạng thái theo từng bước và liên kết tới yêu cầu hiện có | Prototype trang trạng thái và usability test |
| **H2 — Error handling** | Lỗi quota và quyền không có remediation khiến retry/ticket tăng | Hiển thị mã lỗi, quota và bước tự sửa trong pilot |
| **H3 — Reliability** | Một số request kẹt vì orchestration không reconciliation khi provider timeout | Kiểm tra event timeline, sửa retry/idempotency có kiểm thử |

H1 thuộc trải nghiệm, H2 thuộc hợp đồng lỗi và H3 thuộc cơ chế vận hành. Cả ba có thể góp phần vào vấn đề chung nhưng không nên bị gộp thành “cần redesign portal”.

### 18.3. Thiết kế một lát cải tiến

Nhóm chọn:

- Giữ Git provider, IaC và CI/CD hiện có.
- Bổ sung request ID có thể tra cứu từ portal và CLI.
- Hiển thị trạng thái PENDING, PROVISIONING, READY, FAILED.
- Trả lỗi QUOTA_EXCEEDED và hướng giảm preset/xin quota đúng quy trình.
- Kiểm tra thành công cuối bằng điều kiện tài nguyên và quyền có thể sử dụng.
- Giám sát request kẹt, triển khai retry có giới hạn và cleanup phù hợp.
- Không mở production trong pilot.

Đây là can thiệp trên **hành trình người dùng**, không phải một danh sách plugin mới.

### 18.4. Bằng chứng giả định sau pilot

Trong một kỳ trước, 60 hành trình đủ điều kiện có 36 hành trình hoàn tất không cần can thiệp. Trong pilot, 50 hành trình đủ điều kiện có 40 hành trình hoàn tất.

| Kết quả | Trước | Pilot |
| --- | ---: | ---: |
| Self-service completion | 36/60 = 60% | 40/50 = 80% |
| p75 từ bắt đầu đến deploy thử | 1,5 ngày làm việc | 4 giờ |
| Ticket hỗ trợ / 100 hành trình | 35 | 16 |
| Lỗi không có mã phân loại | Nhiều trường hợp | Giảm theo log kiểm tra |
| Vi phạm IAM/quota được xác nhận | 0 | 0 |
| Tài nguyên vô chủ | 1 | 0 |

Các số liệu **chỉ dùng cho minh họa**. Vì phân khúc và thời kỳ có thể khác nhau, dữ liệu chưa chứng minh can thiệp là nguyên nhân duy nhất. Kết quả đủ để nhóm xem xét mở rộng có kiểm soát **nếu** kiểm tra vận hành và guardrail đạt yêu cầu, đồng thời tiếp tục đo trên cohort rộng hơn.

### 18.5. Quyết định và phản hồi

Nhóm quyết định giữ cơ chế status/correlation ID, kiểm thử sâu thêm nhánh retry và mở rộng dần theo runtime. Họ không mở production vì scope, policy và năng lực on-call chưa được thẩm định.

Họ gửi kết quả cho những nhóm đã báo vấn đề, cập nhật offering guide và release notes, đồng thời giữ lại giả thuyết về timeout để review sau khi có thêm dữ liệu. Vòng cải tiến hoàn tất khi **đã học, đã quyết định và đã truyền đạt**, không chỉ khi merge code.

## 19. Tình huống phản ví dụ: feedback làm sai lệch ưu tiên

Giả sử một trưởng nhóm kỹ thuật liên tục yêu cầu “IDP phải có dashboard chi phí riêng”. Nhóm platform dành sáu tuần xây dashboard, nhưng sau phát hành chỉ vài người dùng truy cập. Trong khi đó, nhiều nhóm vẫn thiếu owner và TTL cho tài nguyên dev nên chi phí khó phân bổ.

Nếu discovery được thực hiện trước, câu hỏi đúng có thể là:

> “Khi muốn biết chi phí dịch vụ, nhóm không phân bổ được tài nguyên nào về owner nào và không có đường thu hồi môi trường hết hạn.”

Giải pháp giá trị hơn có thể là chuẩn hóa labels/ownership, đồng bộ inventory với nguồn chi phí hiện có và cung cấp link lọc sẵn đến công cụ FinOps, chưa cần dựng công cụ mới. Đây là lý do **giả thuyết về vấn đề và phương án** phải được tách khỏi **mong muốn tính năng**.

### 19.1. Tín hiệu ít người dùng không có nghĩa nhu cầu không quan trọng

Một capability khôi phục sự cố, thu hồi quyền khẩn cấp hoặc bắt buộc tuân thủ có thể hiếm được sử dụng. Cách đánh giá cần tính đến **mức hậu quả, nghĩa vụ, rủi ro và trách nhiệm** chứ không chỉ số người click hoặc tần suất yêu cầu.

Tương tự, một yêu cầu an toàn bắt buộc có thể cần thực hiện ngay mà không chờ hoàn tất thử nghiệm sản phẩm thông thường. Discovery vẫn giúp thiết kế trải nghiệm ít ma sát, nhưng không được trì hoãn xử lý rủi ro nghiêm trọng.

## 20. Những anti-pattern trong quản lý phản hồi và giả thuyết

| Anti-pattern | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Phản hồi nằm rải rác trong chat không có ID | Thất lạc, trùng lặp, người gửi không biết kết quả | Điểm vào, problem ID, owner và trạng thái |
| Ai yêu cầu nhiều nhất thì được làm trước | Backlog thiên lệch theo tiếng nói | JTBD, evidence, reach, severity và TCO |
| Coi ý tưởng giải pháp là nguyên nhân đã xác minh | Xây nhầm thứ | Tách problem hypothesis khỏi solution hypothesis |
| Chỉ hỏi người đã dùng và hài lòng | Bỏ qua non-users và người bỏ dở | Chủ động phỏng vấn các cohort khác nhau |
| Thống kê số ticket nhưng không loại trùng | Thổi phồng tần suất | Liên kết cùng problem và journey |
| Đặt giả thuyết không có ngưỡng hoặc guardrail | Không thể bác bỏ hay quyết định | Baseline, tiêu chí, kỳ đo và điều kiện dừng |
| Chỉ đo HTTP success của API | Không biết người dùng có tài nguyên chạy được không | Đo đến READY và kết quả cuối hành trình |
| Chọn chỉ số sau khi thấy kết quả | Tự hợp thức hóa tính năng | Ghi primary metric và decision rule trước pilot |
| Dùng trước–sau để tuyên bố nhân quả chắc chắn | Bỏ qua khác biệt cohort và hệ thống | Nêu biến nhiễu, thử thêm khi cần |
| Bỏ qua cảnh báo bảo mật để tăng completion | Rủi ro nghiêm trọng | Giữ guardrail độc lập với outcome |
| Không lưu kết quả bác bỏ giả thuyết | Lặp lại đầu tư sai | Decision log có kết quả âm tính |
| Đã ghi nhận phản hồi nhưng không trả lời | Mất niềm tin với IDP | Close the loop có lý do và bước kế tiếp |
| Đổi template mặc định nhưng không ghi version | Không so sánh được kết quả qua kỳ | Gắn version, phạm vi và mốc thay đổi |
| Tạo mọi thử nghiệm thành tính năng production | Gánh nặng hỗ trợ dài hạn | Pilot trong scope, quyết định release riêng |
| Chỉ đếm số tính năng phát hành | Không biết giá trị sản phẩm | Outcome, adoption, coverage, TCO và trải nghiệm |

## 21. Bài tập: xây vòng cải tiến cho self-service API

**Bối cảnh:** IDP đang hỗ trợ tự cấp namespace dev/test. Trong 30 ngày có 120 lượt yêu cầu cấp môi trường, trong đó 80 thuộc phạm vi hỗ trợ. Trong 80 hành trình đủ điều kiện, 48 hoàn tất không cần can thiệp. Có 16 ticket hỏi quota, 10 ticket hỏi tình trạng request và 6 ticket hỏi quyền. Một số ticket có thể thuộc cùng một người hoặc request. Nhóm platform muốn “xây lại portal”.

### Yêu cầu

1. Tính **coverage**, **completion trong scope** và **tỷ lệ mọi nhu cầu được self-service**.
2. Tạo một taxonomy tối thiểu cho ba loại feedback quota, status và IAM; nêu cách loại trùng.
3. Viết hai problem statements và chỉ ra bằng chứng còn thiếu trước khi chọn giải pháp.
4. Viết **hai giả thuyết có thể bác bỏ**; mỗi giả thuyết có cohort, can thiệp, cơ chế tác động, primary metric, kỳ đo, guardrail và decision rule.
5. Chọn một phép thử ít tốn kém cho mỗi giả thuyết và giải thích vì sao chưa cần thay toàn bộ portal.
6. Thiết kế event tối thiểu để đo từ lúc bắt đầu đến trạng thái READY, không đếm lại retry như nhu cầu mới.
7. Giả sử một pilot có 50 hành trình đủ điều kiện và 38 hoàn tất tự phục vụ; tính tỷ lệ và mức thay đổi so với baseline, nêu điều không thể suy ra từ so sánh trước–sau.
8. Viết một bản ghi quyết định ngắn khi outcome cải thiện nhưng guardrail về tài nguyên mồ côi tăng.
9. Soạn phản hồi cho những người đã gửi ticket, nêu điều đã xác minh và bước tiếp theo mà không hứa ngày phát hành chưa được duyệt.

### 21.1. Gợi ý đáp án

Các phép tính ban đầu:

\[
\text{Coverage}=80/120=66{,}7\%
\]

\[
\text{Completion within scope}=48/80=60\%
\]

\[
\text{Fully self-served demand}=48/120=40\%
\]

Có thể lập hai giả thuyết:

- **H1:** Hiển thị quota còn lại và gợi ý preset hợp lệ trước khi gửi request giúp giảm lần từ chối vì quota và tăng completion; phải giữ quota/IAM và không làm tăng tài nguyên thừa.
- **H2:** Hiển thị request ID, bước hiện tại và lỗi có cách sửa giúp giảm ticket hỏi trạng thái và thời gian từ bắt đầu đến READY; không được biến trạng thái PENDING thành thành công giả.

Nếu pilot có 38/50 hành trình hoàn tất, tỷ lệ là **76%**, tăng **16 điểm phần trăm** so với 60% ban đầu. Đây là tín hiệu, không đủ tự kết luận quan hệ nhân quả vì cohort, tải hệ thống và quy trình hỗ trợ có thể khác.

Nếu tỷ lệ tài nguyên mồ côi tăng vượt giới hạn, **không mở rộng pilot chỉ vì completion tốt**. Cần kiểm tra cleanup, owner, TTL và rollback; có thể sửa rồi thử lại. Một quyết định tốt ghi cả outcome lẫn guardrail và lý do.

## 22. Checklist vận hành một vòng cải tiến IDP

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| Phản hồi đến từ nhiều nhóm và nguồn? | Interview, ticket, event và non-user signals khi phù hợp |
| Có thể truy vết phản hồi gốc? | Feedback ID, thời gian, scope và nguồn hợp lệ |
| Đã loại trùng và gắn problem? | Problem ID, affected journey/teams |
| Có JTBD và kết quả cuối hành trình? | Persona, context, READY/deploy success/khả năng vận hành |
| Đã xác minh nguyên nhân ở mức phù hợp? | Evidence map, mức tin cậy và câu hỏi còn mở |
| Giả thuyết có thể bác bỏ? | Intervention, cơ chế, metric, ngưỡng, kỳ đo |
| Baseline và mẫu số rõ? | Cohort, điều kiện đủ, start/end, retry và dropout |
| Đã chọn phép thử nhỏ nhất đủ học? | Pilot/prototype/contract test được giải thích |
| Guardrail và điều kiện dừng rõ? | IAM, policy, quota, sự cố, chi phí, owner |
| Đã phân tích sai lệch và biến nhiễu? | Segmentation, giới hạn suy luận |
| Quyết định có owner và lý do? | Decision log, kết quả, phương án thay thế |
| Đã trả lời người gửi? | Kênh thông báo và kết quả có thể theo dõi |
| Offering, roadmap và tài liệu đã cập nhật? | Version, status, support, release notes nếu phát hành |
| Có kế hoạch theo dõi sau rollout? | SLI/SLO, product outcomes, support/TCO |

## 23. Ghi nhớ

- **Feedback là tín hiệu cần hiểu**, không phải danh sách tính năng phải thực hiện. Hãy chuyển từ lời kể sang JTBD, problem statement và insight có bằng chứng.
- Tách **giả thuyết vấn đề**, **giả thuyết giải pháp** và **giả thuyết tác động**; mỗi loại đòi hỏi phương pháp kiểm tra khác nhau.
- Giả thuyết tốt phải có **đối tượng, can thiệp, cơ chế tác động, outcome, baseline, ngưỡng, thời gian, guardrail và quyết định dự kiến**.
- Đo công việc đến **kết quả sử dụng được**, không coi API accepted hay số lượt click là giá trị hoàn tất.
- Phân biệt **độ bao phủ nhu cầu**, **tỷ lệ hoàn tất trong phạm vi** và **mức phục vụ toàn bộ nhu cầu** để không đưa ra quyết định lệch.
- Pilot nên nhỏ nhưng có ý nghĩa thực tế; không cắt bỏ các chính sách bắt buộc để thu được số liệu đẹp.
- Kết quả âm tính, chưa rõ và kết quả ngoài dự kiến đều là tri thức sản phẩm. Lưu **decision log** để người sau biết vì sao đã chọn, sửa hoặc dừng.
- Vòng cải tiến chỉ hoàn chỉnh khi **đã phân tích, thử nghiệm, đo, quyết định, phản hồi người dùng và tiếp tục theo dõi**.
- Một Internal Developer Platform hữu ích không nhất thiết có nhiều plugin nhất; nó ngày càng giúp nhà phát triển tự phục vụ hiệu quả, đáng tin và an toàn hơn dựa trên bằng chứng.

**Câu hỏi tự kiểm tra:** Một thay đổi self-service form làm tỷ lệ hoàn tất tăng từ 65% lên 82%, nhưng ticket hỗ trợ và tài nguyên không có owner cũng tăng. Bạn sẽ cần thêm dữ liệu gì, ghi quyết định nào và thông báo như thế nào trước khi mở rộng cho toàn tổ chức?
