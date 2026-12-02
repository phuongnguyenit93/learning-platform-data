# Xây dựng danh mục khả năng theo nhu cầu thay vì tập hợp công cụ sẵn có

> **Chương:** Sản phẩm nền tảng  
> **Ngữ cảnh:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Biến nhu cầu và những công việc của lập trình viên thành một danh mục khả năng nền tảng có thể khám phá, sử dụng, đo lường và cải tiến.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt danh mục **khả năng nền tảng (capability portfolio)** với danh sách công cụ, danh mục dịch vụ phần mềm (service catalog) và tập hợp API.
2. Thu thập, phân nhóm và kiểm chứng nhu cầu nhà phát triển bằng Jobs to Be Done (JTBD), bản đồ hành trình và dữ liệu vận hành.
3. Lập chuỗi liên kết **nhu cầu → kết quả người dùng → hành trình → khả năng → giao diện → công nghệ thực thi**.
4. Thiết kế cấu trúc danh mục khả năng phù hợp với IDP, bao gồm service catalog, template, self-service API, golden path, chính sách bảo vệ và vận hành.
5. Xây dựng hồ sơ khả năng với phạm vi, người dùng, điều kiện đầu vào, đầu ra, mức hỗ trợ, trách nhiệm và chỉ số kết quả.
6. Đánh giá các cơ hội dựa trên giá trị, mức đau, độ bao phủ, chi phí, rủi ro và độ tin cậy của dữ liệu.
7. Chọn một nhóm khả năng đủ để hoàn thành hành trình từ đầu đến cuối, công bố qua giao diện tự phục vụ và theo dõi sau phát hành.

## 1. Vấn đề: có nhiều công cụ chưa chắc có một nền tảng hữu ích

Một tổ chức có thể đã sở hữu Git hosting, công cụ CI/CD, Kubernetes, Terraform, kho secrets, hệ thống quan sát và một developer portal. Nếu trang chủ IDP chỉ hiển thị liên kết đến các sản phẩm đó, lập trình viên vẫn phải tự trả lời: “Tôi bắt đầu từ đâu?”, “Dùng công cụ nào cho trường hợp của tôi?”, “Ai cấp quyền?”, “Khi thất bại phải làm gì?”.

Danh sách công cụ mô tả **những gì tổ chức đã mua hoặc triển khai**. Danh mục khả năng mô tả **những việc người dùng có thể hoàn thành nhờ nền tảng**, trong phạm vi và mức hỗ trợ cụ thể.

Hai cách tổ chức:

| Xuất phát từ công cụ sẵn có | Xuất phát từ nhu cầu |
| --- | --- |
| “Có Terraform và Kubernetes” | “Tôi cần môi trường chạy ứng dụng đúng chuẩn, có quyền và quota rõ ràng” |
| “Có Jenkins/GitHub Actions” | “Tôi cần build, kiểm thử và triển khai lại được theo một luồng tin cậy” |
| “Có Vault” | “Ứng dụng cần truy cập secret an toàn mà không lộ thông tin nhạy cảm” |
| “Có Backstage hoặc portal” | “Tôi cần biết dịch vụ nào tồn tại, thuộc nhóm nào và tài liệu vận hành ở đâu” |
| “Có Prometheus và Grafana” | “Tôi cần phát hiện dịch vụ lỗi và biết cách điều tra, khôi phục” |

Một năng lực thường cần phối hợp nhiều công cụ. Ngược lại, một công cụ có thể phục vụ nhiều năng lực. Vì thế, dùng ranh giới sản phẩm của nhà cung cấp làm ranh giới danh mục sẽ khiến người dùng phải ghép lại hành trình.

**Nguyên tắc chủ đạo:** đặt tên, mô tả và ưu tiên khả năng bằng công việc/kết quả của người dùng; coi công nghệ là phương tiện triển khai có thể thay đổi.

### 1.1. Ba danh mục dễ bị nhầm

| Loại danh mục | Đối tượng được liệt kê | Ví dụ | Người dùng hỏi gì? |
| --- | --- | --- | --- |
| **Capability portfolio** | Khả năng IDP cung cấp cho nhóm phát triển | “Khởi tạo dịch vụ”, “Cấp PostgreSQL dev/test”, “Triển khai theo golden path” | “Nền tảng giúp tôi làm được gì?” |
| **Service/software catalog** | Các hệ thống, thành phần, API và tài nguyên phần mềm thuộc tổ chức | “order-api”, “inventory-worker”, “payment-db” cùng owner và liên kết | “Dịch vụ này là gì, của ai, liên quan hệ thống nào?” |
| **Tool inventory** | Các công cụ, nhà cung cấp, thành phần hạ tầng | Git, Argo CD, Terraform, hệ thống metric | “Chúng ta đang chạy công nghệ nào?” |

Một IDP có thể dùng cùng portal để hiển thị cả ba, nhưng cần phân biệt nội dung, owner và tác vụ để tránh biến capability portfolio thành kho liên kết không có hành động.

## 2. Đơn vị thiết kế là công việc nhà phát triển cần hoàn thành

Trước khi chọn capability, xác định **người dùng**, **ngữ cảnh**, **công việc (job)** và **kết quả mong muốn**.

Ví dụ JTBD:

> Khi bắt đầu một dịch vụ HTTP mới, tôi muốn tạo mã nguồn, môi trường thử nghiệm, pipeline và đường quan sát qua một quy trình có hướng dẫn, để có thể triển khai bản đầu tiên mà không phải mở nhiều ticket hoặc sao chép cấu hình từ dịch vụ khác.

Nhu cầu này không yêu cầu trực tiếp “xây Kubernetes portal”. Nó mô tả kết quả và những trở ngại. Nhóm nền tảng có quyền chọn template, CLI, API, workflow hay cách phối hợp các thành phần để đáp ứng.

Các nhóm người dùng cần khảo sát:

- **Kỹ sư ứng dụng:** tạo dịch vụ, cấp tài nguyên, triển khai, xem log, xử lý lỗi.
- **Tech lead:** áp dụng chuẩn kỹ thuật, kiểm tra ownership, thay đổi kiến trúc và nâng cấp dịch vụ.
- **SRE/on-call:** nhận diện hệ thống, tìm runbook, phân tích sự cố, rollback và kiểm soát mức độ tin cậy.
- **Nhóm bảo mật/tuân thủ:** thực thi chính sách, quản lý quyền, kiểm toán và xử lý ngoại lệ.
- **FinOps/quản lý kỹ thuật:** theo dõi sử dụng tài nguyên, chi phí, kết quả đầu tư và năng lực hỗ trợ.

Tư duy nhu cầu vẫn phải giữ ranh giới vai trò: nhóm bảo mật là bên liên quan có yêu cầu kiểm soát, nhưng sự thuận tiện của lập trình viên là tiêu chí quan trọng trong thiết kế trải nghiệm trực tiếp.

### 2.1. Chuyển nhận xét mơ hồ thành vấn đề có bằng chứng

Nhận xét “CI/CD của chúng ta dở” chưa đủ để chọn khả năng. Cần hỏi tiếp:

- Lần gần nhất người dùng triển khai, họ thực hiện các bước nào?
- Thời điểm nào họ phải dừng để chờ, tra cứu, hỏi người khác hoặc sửa cấu hình?
- Nhóm nào gặp vấn đề này, tần suất ra sao?
- Có tác động gì: chậm đưa tính năng, triển khai lỗi, xử lý sự cố kéo dài?
- Người dùng đang tự tạo giải pháp đi đường vòng nào?
- Điều kiện gì khiến cách làm tốt với nhóm này lại không phù hợp nhóm khác?

Sau khi kiểm chứng, vấn đề có thể được viết:

> Trong 30 yêu cầu tạo dịch vụ thử nghiệm gần đây, 19 yêu cầu cần nhóm vận hành can thiệp để thiết lập pipeline chuẩn. Với yêu cầu được khảo sát, phần chờ bàn giao thường kéo dài hơn thời gian cấu hình thực tế. Người dùng muốn có đường tạo pipeline tự phục vụ có trạng thái và lỗi rõ ràng.

Số liệu trên là **ví dụ minh họa**, không đại diện cho một tổ chức cụ thể. Một problem statement tốt phải phân biệt điều đã quan sát, giả thuyết nguyên nhân và giả định chưa kiểm chứng.

## 3. Bản đồ từ nhu cầu đến danh mục khả năng

Để không nhảy thẳng từ lời phàn nàn sang lựa chọn công nghệ, có thể dùng sáu lớp:

1. **Nhu cầu / trở ngại:** người dùng không thể làm gì hoặc làm quá chậm?
2. **Kết quả mong đợi:** trạng thái hoàn thành có thể kiểm chứng.
3. **Hành trình người dùng:** các bước từ bắt đầu đến kết quả.
4. **Khả năng nền tảng:** năng lực tái sử dụng cần có ở từng bước.
5. **Giao diện sản phẩm:** portal, CLI, API, template, tài liệu, workflow.
6. **Thành phần thực thi:** công cụ CI/CD, IaC, orchestrator, IAM, observability và hệ thống dữ liệu.

~~~mermaid
flowchart TD
    A["Vấn đề của người dùng"] --> B["Kết quả công việc mong muốn"]
    B --> C["Hành trình: từ yêu cầu đến hoàn tất"]
    C --> D["Các capability cần cung cấp"]
    D --> E["Portal / Template / CLI / API"]
    E --> F["CI/CD / IaC / IAM / Cloud / Observability"]
    D --> G["Owner + Phạm vi + Guardrail + SLI"]
    G --> H["Đo lường và phản hồi"]
    H --> A
~~~

Ví dụ cho một hành trình tạo và triển khai dịch vụ:

| Bước công việc | Kết quả người dùng muốn | Khả năng IDP cần cung cấp | Thành phần thực thi có thể dùng |
| --- | --- | --- | --- |
| Tìm cách bắt đầu | Biết chọn mẫu nào, điều kiện gì | Khám phá golden path và hướng dẫn theo tác vụ | Portal, tài liệu, catalog |
| Tạo dự án | Có repo và mã nguồn chạy được | Khởi tạo dịch vụ theo template | Git provider, template engine |
| Xin môi trường | Có namespace, cấu hình và quyền | Cấp tài nguyên tự phục vụ | IaC, workflow engine, IAM, Kubernetes |
| Chuẩn bị triển khai | Có pipeline với policy mặc định | Tích hợp build/test/deploy | CI/CD, registry, policy engine |
| Triển khai thử | Có phiên bản hoạt động trên môi trường đích | Triển khai chuẩn và truy vấn trạng thái | GitOps/CD engine, cluster |
| Vận hành | Biết owner, log, metric và rollback | Quan sát và xử lý sự cố | Telemetry, dashboard, runbook |

Khả năng “khởi tạo dịch vụ” là đối tượng danh mục; template là một dạng giao diện/đóng gói. Công cụ tạo repository hoặc cluster là thành phần bên dưới. Một nhóm nền tảng có thể thay công cụ mà vẫn giữ nguyên trải nghiệm và lời hứa đầu ra.

## 4. Khám phá nhu cầu bằng nhiều nguồn tín hiệu

Chọn danh mục chỉ dựa trên một vài cuộc họp dễ tạo thiên lệch về người có tiếng nói lớn. Nên kết hợp ít nhất bốn nhóm dữ liệu.

| Nguồn | Cách thu thập | Điều nhìn thấy | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| **Phỏng vấn theo công việc** | Hỏi một lần thực hiện gần đây, không hỏi giả định chung | Nỗi đau, lý do và đường đi vòng | Ký ức và người được chọn có thể thiên lệch |
| **Quan sát hành trình** | Xem người dùng thực hiện tác vụ từ đầu đến cuối | Bước thừa, chuyển công cụ, điểm bỏ dở | Mẫu nhỏ, có thể ảnh hưởng bởi người quan sát |
| **Ticket, chat và sự cố** | Phân loại yêu cầu theo job và nguyên nhân | Loại vấn đề lặp lại, mức tốn công hỗ trợ | Chỉ thể hiện các sự việc đã được báo |
| **Telemetry** | Event trên portal/API/workflow/CI/CD | Thời gian chờ, lỗi, mức sử dụng, funnel | Thiếu lý do người dùng chọn cách làm khác |
| **Tài liệu kỹ thuật hiện có** | Xem quy trình và API đang được hỗ trợ | Khả năng đã có, ràng buộc và nguồn tích hợp | Chỉ nói hệ thống làm gì, chưa nói có giải quyết nhu cầu không |
| **Yêu cầu bảo mật và vận hành** | Hội thảo với security, SRE, FinOps | Điều kiện bắt buộc, rủi ro, chi phí | Cần diễn đạt thành trải nghiệm dễ dùng |

Tạo một **nhật ký nhu cầu (demand register)** cho các vấn đề lặp lại. Một bản ghi có thể gồm:

- ID nhu cầu, nhóm người dùng, job và hoàn cảnh.
- Mô tả vấn đề không gài sẵn giải pháp.
- Tần suất, quy mô người bị ảnh hưởng, mức nghiêm trọng và baseline.
- Đường xử lý hiện tại, thao tác thủ công và hệ quả.
- Nguồn bằng chứng và ngày xác nhận.
- Nhu cầu về quyền, dữ liệu, quy trình phê duyệt và vận hành.
- Chỉ số kết quả sẽ chứng minh vấn đề được giải quyết.
- Trạng thái: cần xác minh, đã xác minh, đang thử giải pháp, đã giải quyết.

### 4.1. Tách yêu cầu giải pháp khỏi nhu cầu gốc

Ví dụ: một nhóm đề xuất “Chúng tôi cần thêm giao diện web để restart service”. Điều cần hiểu trước là **vì sao họ muốn restart**:

- Mất khả năng nhìn thấy trạng thái rollout?
- Muốn khôi phục nhanh sau cấu hình lỗi?
- Pipeline CD không hỗ trợ rollback?
- Phải xin quyền cluster khi có sự cố?

Mỗi nguyên nhân dẫn đến capability khác: trạng thái triển khai, rollback tự phục vụ, xử lý incident, quản lý quyền hay tài liệu troubleshooting. Nếu chỉ xây nút restart, có thể tăng rủi ro mà vẫn không giải quyết công việc gốc.

## 5. Nhóm nhu cầu thành một hệ phân loại capability

Danh mục nên có cách phân nhóm ổn định, ngôn ngữ dễ hiểu và ít phụ thuộc nhà cung cấp. Một taxonomy tham khảo cho IDP:

| Nhóm khả năng | Công việc được hỗ trợ | Ví dụ offering / hành động |
| --- | --- | --- |
| **Khám phá và hiểu hệ thống** | Tìm thành phần, owner, runbook, phụ thuộc | Tra cứu dịch vụ và dependency graph |
| **Khởi tạo và chuẩn hóa** | Bắt đầu dịch vụ mới với cấu hình chuẩn | Tạo HTTP service từ template |
| **Tài nguyên và môi trường** | Xin, sửa, gia hạn, xóa tài nguyên được phép | Cấp namespace dev, PostgreSQL test, queue |
| **Build, kiểm thử và phân phối** | Tạo artifact và chuyển đổi phiên bản | Build/test pipeline, deploy dev/test |
| **Triển khai và phát hành** | Kiểm soát release, xem tiến độ, rollback | Golden path cho deployment |
| **Quan sát và vận hành** | Xem tín hiệu, tìm lỗi, hỗ trợ phục hồi | Dashboard, alert, runbook, rollback hướng dẫn |
| **Danh tính, quyền và chính sách** | Sử dụng năng lực an toàn theo quyền | IAM, secret reference, policy, quota |
| **Quản trị vòng đời và chi phí** | Xem owner, tình trạng, tiêu thụ, thu hồi | Resource inventory, TTL, cost attribution |

**Lưu ý:** Các nhóm trong bảng là một **cách nhìn để tổ chức danh mục**, không mặc định phải triển khai thành tám sản phẩm hoặc tám nhóm kỹ thuật. Một golden path tốt có thể sử dụng khả năng từ nhiều nhóm.

### 5.1. Tiêu chí để một mục đủ tư cách là capability

Một mục nên được coi là capability trong danh mục khi:

1. Có **tác vụ/kết quả người dùng** xác định, không chỉ là tên công cụ hoặc thành phần.
2. Có **nhóm người dùng và phạm vi** xác định.
3. Có **cách sử dụng** hoặc điểm bắt đầu rõ ràng.
4. Có **đầu ra, điều kiện hoàn tất và trạng thái lỗi** quan sát được.
5. Có **owner, hỗ trợ và ranh giới trách nhiệm**.
6. Có thể **đo mức sử dụng và giá trị** ít nhất ở mức tối thiểu.
7. Có **vòng đời và cơ chế thay đổi** khi người dùng đang phụ thuộc.

Ví dụ:

- “Terraform” là công cụ.
- “Module Terraform cho namespace” có thể là thành phần kỹ thuật nội bộ.
- “Tạo namespace dev/test trong quota mà không cần ticket, có trạng thái và owner” là capability ở cấp sản phẩm.
- “Một lần nhấp để tạo toàn bộ dịch vụ HTTP” là journey/golden path, thường kết hợp nhiều capability.

### 5.2. Tránh phân mảnh quá mức

Danh mục có 50 mục như “Tạo secret”, “Đọc secret”, “Cập nhật secret”, “Xóa secret” có thể khó khám phá. Có thể nhóm thành capability “Quản lý secret cho ứng dụng” với các thao tác con; trong khi dịch vụ “Cấp PostgreSQL test” có vòng đời, rủi ro, owner và SLO riêng nên đủ lý do thành một offering.

Một quy tắc thực dụng là: chia mục khi **người dùng, đầu ra, giới hạn hỗ trợ, trách nhiệm hoặc đo lường** khác nhau đáng kể; gộp nếu chúng là thao tác trong cùng một công việc liền mạch.

## 6. Định nghĩa các lớp danh mục: capability, offering và golden path

Một mô hình hữu ích gồm ba cấp:

| Cấp | Mục đích | Ví dụ |
| --- | --- | --- |
| **Capability** | Nêu năng lực lâu dài, ổn định theo nhu cầu | “Cấp tài nguyên dữ liệu tự phục vụ” |
| **Offering** | Mô tả một biến thể được hỗ trợ rõ ràng | “PostgreSQL dev/test tiêu chuẩn”, “Redis cache dev” |
| **Golden path / journey** | Kết nối nhiều offering để hoàn thành một mục tiêu | “Tạo và triển khai dịch vụ HTTP”, dùng template + namespace + pipeline + dashboard |

Mô hình này cho phép tổ chức công nghệ mà người dùng không cần biết cấu trúc kỹ thuật phía sau:

~~~mermaid
flowchart TB
    J["Golden path: tạo dịch vụ HTTP"] --> A["Offering: template HTTP"]
    J --> B["Offering: namespace dev/test"]
    J --> C["Offering: CI/CD tiêu chuẩn"]
    J --> D["Offering: dashboard cơ bản"]
    A --> E["Capability: khởi tạo dịch vụ"]
    B --> F["Capability: cấp tài nguyên"]
    C --> G["Capability: build & triển khai"]
    D --> H["Capability: quan sát"]
~~~

Một capability có thể có nhiều offering, và một offering có thể được sử dụng trong nhiều journey. Điều này giảm nguy cơ tạo bản sao workflow cho từng nhóm ứng dụng.

### 6.1. Quan hệ với service catalog

**Capability catalog** mô tả thứ nền tảng cung cấp; **service catalog** mô tả các dịch vụ, thành phần và ownership trong tổ chức. Chúng có liên hệ hai chiều:

- Khi người dùng tạo dịch vụ qua offering “HTTP service template”, IDP có thể tạo một bản ghi mới trong service catalog.
- Từ bản ghi của “order-api”, người dùng có thể tìm offering “Thêm dashboard”, “Cấp database test” hoặc “Thiết lập alert”.
- Đường sử dụng offering có thể lấy thông tin owner/repository/environment từ service catalog, giảm nhập lại.
- Service catalog có thể hiển thị offering nào đang được sử dụng, phiên bản nào và thông tin di chuyển khi một offering sắp bị ngừng hỗ trợ.

Đừng coi metadata trong service catalog là luôn đúng: cần nguồn dữ liệu đáng tin, cơ chế đồng bộ và người chịu trách nhiệm cập nhật để các hành động dựa vào metadata không gây lỗi.

## 7. Xây dựng hồ sơ chuẩn cho mỗi capability

Tên gọi dễ hiểu giúp người dùng khám phá; một **hồ sơ khả năng (capability card)** giúp họ quyết định có nên dùng và nhóm nền tảng có thể chịu trách nhiệm đến đâu.

| Thuộc tính | Cần trả lời | Ví dụ |
| --- | --- | --- |
| **Tên và mô tả giá trị** | Giúp người dùng làm gì và đạt kết quả gì? | “Tạo môi trường dev để chạy dịch vụ” |
| **Người dùng đủ điều kiện** | Nhóm/vai trò nào sử dụng được? | Developer thuộc workspace có quyền |
| **Job / journey liên quan** | Giải quyết bước nào, phụ thuộc bước nào? | “Khởi tạo dịch vụ HTTP” |
| **Offering / mức hỗ trợ** | Phiên bản, môi trường, workload, trạng thái? | “Namespace dev/test — supported” |
| **Điểm bắt đầu** | Portal/CLI/API/template hoặc hướng dẫn? | Nút “Create namespace”; API request |
| **Đầu vào và điều kiện** | Cần khai báo thông tin, quyền, quota gì? | Owner, project, CPU/RAM, TTL |
| **Đầu ra và định nghĩa hoàn tất** | Tài nguyên nào, trạng thái và phép kiểm tra? | Namespace READY, RBAC phù hợp |
| **Chính sách bảo vệ** | Guardrail nào được thực thi? | Quota, IAM, audit và TTL |
| **Giới hạn và ngoại lệ** | Điều gì không được hỗ trợ; đường xin ngoại lệ? | Production yêu cầu đánh giá riêng |
| **Chủ sở hữu và hỗ trợ** | Ai vận hành, tài liệu, kênh escalation nào? | Platform team và runbook |
| **SLI/SLO và outcome** | Đo thành công như thế nào? | Tỷ lệ hoàn tất, p75 thời gian, support ticket |
| **Vòng đời** | Version, trạng thái, deprecation, deprovision | v1 supported; lộ trình nâng cấp |

Không phải mọi field đều cần hiển thị cùng độ chi tiết ở giao diện đầu tiên. Có thể đặt lời hứa, phạm vi và nút thực hiện lên đầu; thông số vận hành, policy và đường hỗ trợ nằm ở phần chi tiết.

### 7.1. Ví dụ hồ sơ định dạng YAML

Sau đây là **lược đồ minh họa do bài học đề xuất**, không phải chuẩn metadata mặc định của Backstage hay một sản phẩm cụ thể.

~~~yaml
kind: PlatformCapabilityOffering
apiVersion: platform.example.org/v1
metadata:
  id: namespace-devtest
  name: Tu cap namespace dev/test
  owner: platform-engineering
  labels:
    category: resources
spec:
  capability: environment-provisioning
  jobs:
    - bootstrap-service
    - create-test-environment
  value: "Tao namespace dung chuan ma khong can ticket"
  audience:
    - application-developers
  eligibility:
    environments: [dev, test]
    requiresPermission: namespace.create
  prerequisites:
    - approved-project
    - available-quota
  inputs:
    - project
    - environment
    - owner
    - cpuLimit
    - memoryLimit
    - expiresAt
  outputs:
    - requestId
    - namespaceName
    - statusUrl
  readyCondition: "status == READY and accessCheck == PASS"
  scope:
    supported: [standard-namespace, project-quota]
    excluded: [production, custom-network-policy]
  guardrails:
    - policy-as-code
    - namespace-quota
    - audit-log
    - mandatory-owner
  access:
    portalPath: /catalog/offerings/namespace-devtest
    apiPath: /v1/namespace-requests
  support:
    tier: supported
    ownerTeam: platform-engineering
    runbook: https://docs.example.org/platform/namespaces
  lifecycle:
    version: "1"
    status: active
~~~

Một bản YAML không làm capability trở nên đáng tin nếu chưa có workflow chạy thực, chính sách được thực thi, tài liệu, telemetry và nhóm chịu trách nhiệm hỗ trợ. Hồ sơ là **hợp đồng mô tả**, phải khớp hành vi sản phẩm.

### 7.2. Định nghĩa hoàn tất ở mức người dùng

Với một yêu cầu cấp namespace, “HTTP 202 Accepted” mới là **đã nhận yêu cầu**, chưa phải **tài nguyên sẵn sàng dùng**. Hành trình nên có:

1. Request ID và cách kiểm tra tiến trình.
2. Các trạng thái nhất quán (ví dụ: PENDING, PROVISIONING, READY, FAILED).
3. Lỗi cụ thể, có hướng tự sửa và kênh hỗ trợ.
4. Kiểm tra kết quả cuối, chẳng hạn namespace tồn tại và quyền truy cập đúng.
5. Cách cập nhật hoặc xóa tài nguyên khi hết nhu cầu.

Nếu thông tin này thiếu, mục “Cấp namespace” trên catalog chỉ là một liên kết tới automation, chưa phải một capability tự phục vụ hoàn chỉnh.

## 8. Từ danh sách nhu cầu đến backlog khả năng

Dữ liệu khám phá thường rất lộn xộn: hàng trăm ticket, yêu cầu từ nhiều nhóm, đề xuất công cụ và sự cố. Để chuyển thành danh mục, có thể dùng quá trình sau.

### 8.1. Bước 1 — Chuẩn hóa ngôn ngữ nhu cầu

Tạo câu mô tả thống nhất: “Nhóm [X] cần [kết quả] khi [ngữ cảnh], hiện bị [trở ngại]”. Giữ lại bằng chứng, tần suất và đường xử lý hiện tại.

Ví dụ các yêu cầu: “cần namespace”, “cho tôi quyền cluster”, “tạo môi trường staging” có thể cùng xuất phát từ công việc “Có môi trường chạy ứng dụng được cấp phép”. Nhưng đừng gộp nếu yêu cầu production có ràng buộc bảo mật và trực vận hành hoàn toàn khác.

### 8.2. Bước 2 — Gom theo kết quả, không theo tên công cụ

Các nhóm nhu cầu gợi ý:

- Biết bắt đầu từ đâu.
- Có mã nguồn, cấu trúc và pipeline tiêu chuẩn.
- Có tài nguyên đúng cấu hình và quyền.
- Đưa phiên bản lên môi trường đích.
- Hiểu trạng thái và xử lý lỗi.
- Tìm owner và chứng cứ vận hành.
- Thu hồi tài nguyên và kiểm soát chi phí.

Sau đó ánh xạ mỗi nhóm tới một hoặc vài capability, xác định chỗ chúng cùng dùng thành phần kỹ thuật và chỗ cần offering riêng.

### 8.3. Bước 3 — Ghi các khả năng hiện có và khoảng trống

Lập ma trận để tránh xây lại công cụ đang giải quyết tốt vấn đề:

| Nhu cầu | Capability dự kiến | Hiện trạng | Khoảng trống đối với người dùng |
| --- | --- | --- | --- |
| Tạo service mới nhanh | Khởi tạo dịch vụ tiêu chuẩn | Có template mẫu trong repo chung | Không có hướng chọn, workflow tạo repo và owner |
| Cấp namespace | Cấp môi trường tự phục vụ | Có script Terraform cho platform team | Cần ticket; không có trạng thái yêu cầu |
| Triển khai lặp lại | Deployment golden path | Có CI/CD engine | Thiếu policy mặc định, rollback và ví dụ |
| Tìm runbook | Khám phá dịch vụ | Có service catalog | Metadata thiếu owner hoặc link hết hạn |
| Xóa tài nguyên test | Quản lý vòng đời tài nguyên | Chỉ có thao tác thủ công | Không có TTL, nhãn chi phí và self-service delete |

Phân loại khoảng trống thành **công nghệ chưa có**, **tích hợp chưa hoàn thiện**, **trải nghiệm khó dùng**, **thiếu tài liệu** hoặc **thiếu trách nhiệm vận hành**. Nhiều vấn đề có thể giải quyết bằng chuẩn hóa, hướng dẫn hoặc kết nối workflow thay vì mua thêm công cụ.

### 8.4. Bước 4 — Đánh dấu phụ thuộc

Capability “Tạo dịch vụ HTTP” có thể phụ thuộc vào “Tạo repository”, “Cấp namespace”, “Pipeline”, “Đăng ký catalog” và “Quan sát”. Nếu nền tảng mới hỗ trợ bốn trong năm, hành trình chưa hoàn chỉnh. Ghi dependency trong backlog giúp biết đầu tư nào mang tính mở khóa.

Một **capability graph** hữu ích hơn bảng tuyến tính khi cùng một năng lực được nhiều golden path dùng lại.

## 9. Ưu tiên theo giá trị và chi phí toàn vòng đời

Việc cần làm tiếp theo là quyết định capability nào nên đầu tư trước. Số nhóm yêu cầu là một yếu tố, nhưng không đủ. Cần cân nhắc:

- **Mức đau hiện tại:** thời gian mất, mức gián đoạn, rủi ro và thao tác thủ công.
- **Độ phủ:** bao nhiêu nhóm, bao nhiêu lần thực hiện, có thể tái sử dụng ở các journey nào.
- **Tác động dự kiến:** thay đổi được chỉ số nào và đến mức nào.
- **Bằng chứng:** phỏng vấn, ticket, telemetry và khả năng phân biệt nguyên nhân.
- **Chi phí toàn vòng đời:** xây dựng, tích hợp, bảo trì, trực sự cố, nâng cấp, tài liệu, hỗ trợ người dùng.
- **Rủi ro và điều kiện bắt buộc:** bảo mật, dữ liệu, quota, phụ thuộc và trách nhiệm.
- **Khả năng thử nghiệm:** có thể tạo một journey nhỏ, đo được kết quả, học từ pilot không?

### 9.1. Ví dụ chấm điểm tương đối

Có thể dùng công thức đơn giản **chỉ để thảo luận, không thay thế quyết định chuyên môn**:

> Điểm tham khảo = (Mức đau × Độ bao phủ × Độ tin cậy) / Công sức.

Trong đó mức đau và độ bao phủ chấm từ 1 đến 5; độ tin cậy từ 0 đến 1; công sức tính theo đơn vị tương đối bao gồm cả phần vận hành ban đầu. Ví dụ giả định:

| Ứng viên | Mức đau | Độ phủ | Tin cậy | Công sức | Điểm tham khảo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tạo namespace dev tự phục vụ | 5 | 4 | 0,9 | 5 | 3,60 |
| Tìm owner và runbook chính xác | 4 | 5 | 0,8 | 6 | 2,67 |
| Thêm template cho một runtime hiếm | 2 | 1 | 0,6 | 4 | 0,30 |
| Dashboard phân tích chi phí nâng cao | 3 | 3 | 0,5 | 7 | 0,64 |

Điểm này chỉ phản ánh giả định minh họa. Quyết định thực tế còn cần điều kiện bắt buộc, phụ thuộc và khả năng thực thi. Chẳng hạn, sửa lỗi IAM nghiêm trọng có thể được ưu tiên ngay dù không có điểm “giá trị” cao, và sửa catalog owner có thể là điều kiện tiên quyết cho các automation khác.

### 9.2. Tránh biến điểm ưu tiên thành cam kết giả tạo

Nếu chưa đo được độ phủ, hãy ghi “chưa biết”, thu thập mẫu nhỏ trước khi gán điểm. Phân biệt:

- **Discovery item:** cần tìm hiểu rõ nhu cầu hoặc nguyên nhân.
- **Experiment:** có giả thuyết và bản thử nghiệm nhỏ.
- **Committed delivery:** có phạm vi, owner, phụ thuộc và năng lực đáp ứng.
- **Operational work:** có nghĩa vụ tin cậy, cập nhật hoặc xử lý nợ kỹ thuật hiện hữu.

Không nên đưa mọi ý tưởng vào roadmap với ngày phát hành, vì người dùng có thể hiểu nhầm capability đã được cam kết hỗ trợ.

## 10. Thiết kế danh mục quanh hành trình hoàn chỉnh

Danh mục hữu ích khi các khả năng kết hợp được thành **golden path** trọn vẹn. Một MVP chỉ gồm API cấp namespace mà vẫn yêu cầu gửi ticket tạo repository, hỏi cách gắn CI/CD và tự ghép dashboard có thể tạo thêm một công cụ nhưng chưa giải quyết được công việc lớn hơn.

### 10.1. Cắt MVP theo “lát dọc”

Giả sử job ưu tiên là “Tạo và triển khai dịch vụ HTTP trên dev/test”. Một lát MVP có thể gồm:

| Đầu hành trình | Capability tối thiểu | Điều kiện hoàn tất |
| --- | --- | --- |
| Chọn cách bắt đầu | Khám phá golden path và điều kiện áp dụng | Người dùng chọn đúng template |
| Tạo dịch vụ | Tạo repository, mã nguồn mẫu và metadata | Build mẫu chạy được; có owner |
| Có tài nguyên | Cấp namespace và quyền theo quota | Có trạng thái READY và kiểm tra truy cập |
| Triển khai | Pipeline build/test/deploy | Lần deploy thử thành công |
| Quan sát | Log, metric hoặc dashboard cơ bản | Người dùng tự tìm được trạng thái và lỗi |
| Vận hành và hỗ trợ | Runbook, kênh help, xử lý thất bại | Biết cách retry, rollback hoặc xin hỗ trợ |

Trong mỗi hàng, cần có guardrail tương ứng: IAM, policy-as-code, audit, quota, quản lý secret và trách nhiệm tài nguyên. Không nên cắt bỏ những kiểm soát cốt lõi chỉ để đạt demo ngắn hơn.

### 10.2. Phân biệt capability cốt lõi và hỗ trợ

- **Cốt lõi cho job:** thiếu thì người dùng không đạt kết quả, như pipeline để triển khai.
- **Điều kiện nền tảng:** quyền, audit, trạng thái, bảo mật, chi phí; phải có đủ mức an toàn để capability sử dụng được.
- **Cải tiến trải nghiệm:** tự đề xuất cấu hình, wizard nâng cao hoặc analytics tiện ích; có thể đưa vào vòng sau nếu không cản hoàn tất job.
- **Ngoài phạm vi pilot:** workload đặc thù, production multi-region, tích hợp ít nhu cầu; công bố đường ngoại lệ thay vì hứa hỗ trợ ngay.

Cách phân lớp này cho phép đầu tư theo **kết quả của người dùng**, không theo thứ tự từng phòng ban muốn xây công cụ.

## 11. Tổ chức danh mục sao cho người dùng tìm và sử dụng được

Sau khi xác định capability, cần thiết kế cách hiển thị trong IDP. Một catalog tốt tổ chức mục theo **việc cần làm**, có thể kèm bộ lọc theo nhóm/loại kỹ thuật.

Ví dụ điều hướng dựa theo công việc:

| Người dùng muốn... | Nhóm khả năng hiển thị | Hành động rõ ràng |
| --- | --- | --- |
| Bắt đầu một dịch vụ | Create / bootstrap | “Tạo dịch vụ HTTP mới” |
| Có tài nguyên cho ứng dụng | Resources | “Cấp PostgreSQL test” |
| Đưa bản mới lên môi trường | Deploy | “Triển khai dev theo golden path” |
| Tìm người chịu trách nhiệm | Discover | “Tra cứu owner và runbook” |
| Chẩn đoán dịch vụ có vấn đề | Operate | “Mở dashboard và quy trình xử lý” |
| Dọn tài nguyên không cần dùng | Manage lifecycle | “Xem tài nguyên và yêu cầu thu hồi” |

Không đặt “Argo CD”, “Terraform” hay “Vault” làm lựa chọn cấp đầu tiên nếu người dùng chưa biết công cụ nào phù hợp. Các nhãn kỹ thuật vẫn có giá trị dưới dạng tag, bộ lọc cho người dùng nâng cao hoặc chi tiết triển khai.

### 11.1. Tìm kiếm và điều hướng

Metadata tối thiểu giúp tìm được offering theo:

- Tên tác vụ và từ đồng nghĩa: “xin DB”, “cấp database”, “PostgreSQL test”.
- Loại workload: HTTP, worker, batch, stream.
- Môi trường và loại tài nguyên: dev/test/prod, database, storage, cluster.
- Đối tượng sử dụng và quyền: nhóm nào đủ điều kiện.
- Trạng thái vòng đời: preview, supported, deprecated.
- Nhóm chịu trách nhiệm và kênh hỗ trợ.

Mỗi mục nên có đường **“Bắt đầu”** hoặc **“Xem điều kiện sử dụng”**. Nếu không đủ điều kiện, thông báo lý do và đường xin quyền hoặc ngoại lệ thay vì chỉ ẩn mục khiến người dùng tưởng khả năng không tồn tại.

### 11.2. Portal, CLI và API là ba cửa vào cùng hợp đồng

Ví dụ capability “Cấp PostgreSQL test” được cung cấp qua:

- Portal để người mới xem phạm vi, chọn cấu hình và theo dõi tiến trình.
- CLI cho kỹ sư thích dòng lệnh hoặc kịch bản cục bộ.
- API cho automation từ pipeline hoặc công cụ riêng của nhóm.

Các cửa vào cần thống nhất về điều kiện sử dụng, policy, quota, mã trạng thái, owner, audit và định nghĩa thành công. Nếu CLI tự ý bỏ kiểm tra quota trong khi portal chặn, danh mục không còn đại diện đúng cho lời hứa và rủi ro.

## 12. Thiết kế danh mục để thay đổi công cụ không làm thay đổi mục tiêu

Nhu cầu ổn định hơn công cụ. Hôm nay workflow có thể dùng một CI/CD engine; ngày mai tổ chức chuyển nền tảng khác. Nếu capability đặt tên theo tác vụ và hợp đồng đầu ra, quá trình thay đổi công cụ có thể diễn ra bên trong.

~~~mermaid
flowchart LR
    U["Nhóm ứng dụng"] --> C["Capability: triển khai dịch vụ dev"]
    C --> P["Contract: input / trạng thái / policy"]
    P --> A["Adapter CI/CD A"]
    P --> B["Adapter CI/CD B"]
    A --> R["Runtime đích"]
    B --> R
~~~

Thiết kế này không đòi hỏi lập tức xây một abstraction layer phức tạp cho mọi công cụ. Chỉ trừu tượng hóa các hành vi người dùng cần ổn định: yêu cầu, trạng thái, kết quả, lỗi, quyền và vòng đời. Tránh tạo một API tổng quát nhưng không biểu diễn được các ngoại lệ thực tế.

**Ví dụ:** Khi đổi CD engine, người dùng vẫn cần biết “Triển khai phiên bản X lên môi trường test”, xem tiến trình, kết quả và cách rollback. Điểm khác biệt của engine có thể nằm ở adapter; những giới hạn không thể che giấu phải được công bố qua contract của offering.

## 13. Quản lý danh mục như tài sản sản phẩm có người chịu trách nhiệm

Mỗi capability cần owner thực sự và hoạt động quản lý vòng đời. Nếu ai cũng có thể đưa tool link lên portal nhưng không ai chịu trách nhiệm khi chúng hỏng, danh mục sẽ nhanh chóng mất giá trị.

Các trách nhiệm nên được phân công:

| Việc | Đầu mối | Cần phối hợp |
| --- | --- | --- |
| Nghiên cứu nhu cầu và định nghĩa outcome | Product owner / platform lead | Đại diện nhóm phát triển |
| Thiết kế capability, workflow, API, template | Platform engineering | Application teams, SRE |
| Bảo mật, chính sách và ngoại lệ | Security và nhóm owner policy | Platform engineering, compliance |
| Đo vận hành và xử lý sự cố | Team chịu trách nhiệm capability | SRE/on-call, nhà cung cấp hạ tầng |
| Metadata, tài liệu và tìm kiếm | Owner capability / DevEx | Service catalog owners |
| Chi phí, quota và vòng đời tài nguyên | Platform engineering / FinOps | Chủ sở hữu tài nguyên |
| Ưu tiên, hỗ trợ người dùng, truyền thông thay đổi | Product owner và owner capability | Các nhóm sử dụng |

### 13.1. Trạng thái vòng đời rõ ràng

| Trạng thái | Khi nào dùng | Kỳ vọng của người dùng |
| --- | --- | --- |
| **Candidate** | Vấn đề đã ghi nhận, đang khám phá | Chưa có offering để phụ thuộc |
| **Pilot / Preview** | Có bản thử với phạm vi nhóm hẹp | Giới hạn và khả năng thay đổi được công bố |
| **Supported** | Workflow, guardrail, tài liệu, đo lường và hỗ trợ đã sẵn sàng | Có thể dùng trong phạm vi cam kết |
| **Deprecated** | Có đường thay thế hoặc kế hoạch ngừng | Thời hạn, migration guide và phạm vi hỗ trợ còn lại |
| **Retired** | Ngừng tiếp nhận yêu cầu, hoàn tất di chuyển/thu hồi | Không còn được dùng để tạo mới |

Thông tin ở catalog phải phản ánh trạng thái thực tế; tránh gắn “supported” chỉ vì demo chạy thành công. Thay đổi phá vỡ tương thích cần có kế hoạch truyền thông và xử lý phụ thuộc.

### 13.2. Định kỳ xem lại các mục ít dùng

Một capability ít sử dụng có thể do:

- Nhu cầu thật sự nhỏ.
- Người dùng không biết tồn tại hoặc tìm không ra.
- Quy trình khó dùng, yêu cầu quyền phức tạp.
- Offering không bao phủ môi trường/runtime phổ biến.
- Có cách khác tiện hơn đang được sử dụng.
- Chỉ số instrumentation thiếu hoặc lỗi.

Không nên lập tức xóa mục ít dùng. Hãy kiểm tra nguyên nhân, chi phí duy trì và nghĩa vụ với người đang phụ thuộc. Kết quả có thể là cải thiện trải nghiệm, mở rộng, giữ nguyên do yêu cầu an toàn, hoặc deprecate có kế hoạch.

## 14. Đo hiệu quả của danh mục khả năng

Một danh mục có nhiều mục không đồng nghĩa có giá trị. Phải đo cả **độ bao phủ nhu cầu** và **mức hoàn thành công việc**.

| Nhóm chỉ số | Cách đo | Điều cần chú ý |
| --- | --- | --- |
| **Độ bao phủ nhu cầu** | Số yêu cầu thuộc các job có offering hỗ trợ / tổng yêu cầu cùng loại | Định nghĩa “đủ điều kiện” và phân khúc rõ |
| **Tỷ lệ tự phục vụ thành công** | Hành trình đủ điều kiện hoàn tất không cần can thiệp / hành trình đủ điều kiện bắt đầu | Thành công là kết quả sử dụng được, không chỉ API 200 |
| **Thời gian hoàn thành job** | p50/p75/p90 từ khi người dùng bắt đầu đến khi có kết quả | Bao gồm thời gian chờ, thử lại và phê duyệt nếu thuộc hành trình |
| **Khả năng khám phá** | Tỷ lệ tìm đúng offering và bắt đầu thành công | Theo dõi tìm kiếm không có kết quả và trường hợp chọn sai |
| **Chất lượng trải nghiệm** | Mức dễ sử dụng và số điểm ma sát trong journey | Khảo sát ngắn, phỏng vấn, quan sát thực hiện |
| **Chi phí hỗ trợ** | Ticket lặp lại / 100 yêu cầu; thời gian xử lý | Định danh nguyên nhân và công sức thực tế |
| **Sức khỏe workflow** | Tỷ lệ thành công, lỗi theo bước, độ trễ, tình trạng kẹt | SLI/SLO theo loại offering |
| **Guardrail** | Lỗi quyền, vượt quota, policy bypass, tài nguyên mồ côi | Theo dõi song song với tốc độ và adoption |
| **Hiệu quả portfolio** | Chi phí xây/vận hành theo capability so với kết quả | Cân nhắc cả các khả năng ít dùng nhưng bắt buộc |

### 14.1. Ví dụ đo bao phủ và tự phục vụ

Giả sử tháng vừa qua có 120 yêu cầu tạo môi trường:

- 75 yêu cầu thuộc các môi trường và workload được capability hiện có hỗ trợ.
- Trong 75 yêu cầu đủ điều kiện, 60 yêu cầu được hoàn tất tự phục vụ.
- 15 yêu cầu đủ điều kiện thất bại hoặc cần nhân sự vận hành can thiệp.
- 45 yêu cầu còn lại nằm ngoài phạm vi (ví dụ production hoặc cấu hình đặc thù).

Khi đó:

- **Độ bao phủ yêu cầu:** 75 / 120 = **62,5%**.
- **Tỷ lệ tự phục vụ thành công trong phạm vi:** 60 / 75 = **80%**.
- **Tỷ lệ tổng nhu cầu giải quyết tự phục vụ:** 60 / 120 = **50%**.

Nếu chỉ xem 80%, đội nền tảng có thể tưởng portfolio đã đáp ứng tốt nhu cầu toàn tổ chức. Nếu chỉ xem 50%, họ có thể bỏ qua thành công của phần đã chuẩn hóa. Hai góc nhìn cần được báo cáo song song để chọn giữa **mở rộng phạm vi** và **sửa trải nghiệm hiện tại**.

### 14.2. Phân tích funnel để tìm ma sát

Một funnel tối thiểu cho capability tự phục vụ có thể gồm:

~~~text
Xem offering
  -> Chọn đúng offering
  -> Đủ quyền và điều kiện
  -> Gửi yêu cầu hợp lệ
  -> Workflow chấp nhận
  -> Tài nguyên/ứng dụng READY
  -> Người dùng hoàn tất tác vụ
~~~

Nếu người dùng rời ở bước “đủ quyền”, có thể cần thay đổi hướng dẫn quyền hoặc chính sách onboarding; nếu dừng sau “workflow chấp nhận”, có thể đang thiếu trạng thái, xử lý lỗi hoặc automation đáng tin cậy. Chỉ số theo bước giúp tránh chọn nhầm giải pháp “xây trang giao diện mới” cho một vấn đề provisioning phía sau.

### 14.3. Tránh tối ưu sai lệch

- Số capability tăng liên tục có thể khiến danh mục khó tìm và chi phí duy trì cao.
- Tỷ lệ adoption tăng sau khi bắt buộc sử dụng chưa chứng minh trải nghiệm tốt hơn.
- Thời gian provisioning từ khi job chạy có thể che giấu thời gian chờ quyền trước đó.
- Tỷ lệ workflow thành công có thể đẹp nhưng người dùng vẫn không kết nối được tài nguyên.
- Giảm ticket đôi khi do người dùng không biết kênh hỗ trợ hoặc đã dùng workaround.

Cần ghép metric với phản hồi định tính, định nghĩa mẫu số và guardrail để biết cải tiến có thực sự đạt mục tiêu.

## 15. Tình huống thực tế giả định: từ danh sách tool đến portfolio

**Bối cảnh:** Công ty Bắc Nam có 14 nhóm ứng dụng. Nhóm platform đang quản lý Git hosting, Kubernetes, công cụ IaC, CI/CD và monitoring. Portal hiện chỉ hiển thị sáu đường dẫn đến các công cụ. Người mới thường cần 3–4 ngày làm việc để hoàn thành một dịch vụ thử nghiệm.

Nhóm platform dự kiến “đầu tư thêm portal với dashboard tập trung”, nhưng trước tiên thực hiện discovery:

- Phỏng vấn tám kỹ sư vừa tạo dịch vụ.
- Quan sát hai quy trình khởi tạo thực tế.
- Phân loại 50 ticket trong hai tháng.
- Đo thời gian từ lần bắt đầu yêu cầu đến deploy thử.

Kết quả minh họa:

| Vấn đề quan sát được | Số tín hiệu minh họa | Hệ quả | Nhu cầu gốc |
| --- | ---: | --- | --- |
| Không biết mẫu dự án được hỗ trợ | 12/50 ticket | Sao chép cấu hình cũ | Tìm và khởi tạo đúng chuẩn |
| Chờ namespace / quyền | 22/50 ticket | Chậm có môi trường | Cấp tài nguyên tự phục vụ có kiểm soát |
| Cấu hình pipeline thủ công | 10/50 ticket | Build/deploy không đồng nhất | Có pipeline chuẩn ngay khi tạo dịch vụ |
| Không tìm được owner hoặc log | 6/50 ticket | Chậm xử lý lỗi | Tra cứu ownership và telemetry |

Các số trong tình huống là ví dụ, không phải dữ liệu từ hệ thống thật.

### 15.1. Đề xuất portfolio đầu tiên

Từ dữ liệu trên, nhóm không xây tất cả các tích hợp ngay. Họ xác định một journey mục tiêu: **“Tạo và triển khai thử dịch vụ HTTP stateless trên dev”**.

Họ chọn các capability sau:

| Capability / offering | Giá trị người dùng | Phần xây mới hoặc ghép lại | Đo lường |
| --- | --- | --- | --- |
| Discover golden path HTTP | Biết bắt đầu đúng cách | Trang hướng dẫn theo job, scope rõ | Tỷ lệ chọn đúng offering |
| Bootstrap HTTP service | Có repository + metadata | Tích hợp template hiện có với Git | Tỷ lệ khởi tạo, build mẫu thành công |
| Provision dev namespace | Có môi trường không chờ ticket | Đưa module IaC vào workflow có IAM/quota | Tỷ lệ READY, thời gian p75 |
| Deploy dev | Có bản chạy thử và trạng thái | Dùng CI/CD engine hiện có với chuẩn chung | Tỷ lệ deploy đầu tiên thành công |
| Discover service & telemetry | Có owner, log, runbook | Đồng bộ metadata và link dashboard | Tỷ lệ truy vấn owner/runbook đúng |

Những công cụ đang hoạt động tốt được giữ lại bên dưới; đầu tư tập trung vào contract, tích hợp, hướng dẫn, trạng thái, policy và telemetry để tạo trải nghiệm liền mạch.

### 15.2. Cam kết phạm vi và điều kiện thành công

Nhóm thử nghiệm với hai runtime đã chuẩn hóa, môi trường dev, quota tài nguyên tiêu chuẩn và ba nhóm ứng dụng. Production, stateful workload và yêu cầu mạng đặc thù được ghi rõ **ngoài phạm vi**. Yêu cầu vượt chuẩn có form và người quyết định ngoại lệ.

Các điều kiện để gọi hành trình thành công:

1. Người dùng chọn được golden path phù hợp.
2. Repository có cấu trúc mẫu và owner hợp lệ.
3. Namespace đạt READY với quyền và quota chính xác.
4. Pipeline chạy qua kiểm thử mẫu và deploy bản đầu tiên.
5. Service catalog có link đến owner, dashboard và runbook.
6. Người dùng biết cách xem lỗi, thử lại và liên hệ hỗ trợ.

### 15.3. Đánh giá sau pilot

Một kết quả **minh họa**:

| Chỉ số | Trước | Pilot | Cách đọc |
| --- | ---: | ---: | --- |
| Yêu cầu đủ điều kiện | 20 | 18 | Quy mô mẫu nhỏ, cần theo dõi thêm |
| Hoàn tất không nhờ platform team | 4/20 (20%) | 13/18 (72,2%) | Khả năng tự phục vụ được cải thiện |
| p75 thời gian đến deploy thử | 3 ngày làm việc | 4 giờ | Cần giữ mốc đo nhất quán |
| Ticket tạo namespace/pipeline | 14 | 4 | Có tín hiệu giảm hỗ trợ thủ công |
| Tài nguyên thiếu owner | 1 | 0 | Chưa đủ để suy ra rủi ro bằng 0 |

Sau pilot, nhóm phát hiện một số kỹ sư bỏ dở do không biết quyền cần cấp trước khi chạy workflow. Việc tiếp theo là cải thiện onboarding và thông báo lỗi quyền, không nhất thiết thêm capability mới.

**Bài học:** danh mục khả năng là công cụ quyết định đầu tư để hoàn thành công việc của người dùng. Portal và công cụ đóng vai trò chuyển giao; giá trị thể hiện qua hành trình được hoàn tất và vận hành ổn định.

## 16. Những sai lầm cần tránh

| Sai lầm | Dấu hiệu | Cách chỉnh |
| --- | --- | --- |
| Liệt kê công cụ như capability | Catalog chỉ có logo nhà cung cấp | Đặt tên theo job, đầu ra và phạm vi |
| Khảo sát bằng cách hỏi “muốn tính năng gì” | Backlog đầy yêu cầu giải pháp chưa kiểm chứng | Hỏi lần thực hiện gần nhất và nguyên nhân trở ngại |
| Chia mục theo cấu trúc phòng ban | Một tác vụ phải đi qua nhiều trang và ticket | Thiết kế journey xuyên khả năng |
| Phân mảnh quá chi tiết | Hàng chục mục CRUD khó khám phá | Nhóm theo công việc và mức cam kết |
| Gộp quá rộng | “Tự cấp mọi tài nguyên” nhưng không có scope | Chia offering theo loại, môi trường, chính sách |
| Ưu tiên theo công cụ đang có | Chỉ chọn việc dễ tích hợp | Đo mức đau, độ phủ, outcome và chi phí duy trì |
| Chỉ xây mặt portal | Người dùng vẫn phải chờ thao tác phía sau | Triển khai end-to-end, trạng thái và xử lý lỗi |
| Không có owner và version | Link cũ, template hỏng, thay đổi đột ngột | Quản lý lifecycle, contract và deprecation |
| Đo số lần click như giá trị | Adoption cao nhưng ticket không giảm | Đo hoàn tất job, thời gian, hỗ trợ và guardrail |
| Bỏ qua chi phí và bảo mật | Tự cấp nhanh nhưng tài nguyên mồ côi | Gắn IAM, quota, owner, TTL và audit vào journey |

## 17. Bài tập áp dụng

Nhóm platform của bạn đã có Git hosting, Terraform, CI/CD, Kubernetes, secret manager và monitoring. Một người quản lý đề xuất “Đưa cả sáu công cụ vào trang chủ developer portal rồi gọi đó là danh mục dịch vụ”.

Bạn được giao xây dựng một bản đề xuất **capability portfolio phiên bản đầu tiên**.

### Đề bài

1. Chọn **hai persona** và viết ít nhất **ba JTBD** cụ thể.
2. Với mỗi JTBD, ghi một vấn đề hiện tại, một kết quả mong muốn và cách xác minh nhu cầu.
3. Từ các JTBD, tạo **5–7 capability** với tên theo việc người dùng làm, không theo công cụ.
4. Xác định **ít nhất một golden path** kết hợp các capability và một công việc hoàn chỉnh.
5. Lập hồ sơ cho **một offering**: đối tượng, phạm vi, đầu vào, đầu ra, điều kiện hoàn tất, guardrail, owner, hỗ trợ và vòng đời.
6. Chọn ba ứng viên đầu tư và đánh giá mức đau, độ phủ, bằng chứng, công sức, phụ thuộc và rủi ro.
7. Đề xuất **bốn chỉ số** gồm độ bao phủ, tỷ lệ hoàn tất self-service, thời gian hoàn tất và một guardrail.
8. Nêu hai nhu cầu hợp lệ **chưa hỗ trợ**, chỉ rõ cách người dùng biết giới hạn và gửi yêu cầu ngoại lệ.

### Gợi ý lời giải

Một portfolio đầu tiên có thể gồm “Tìm mẫu dịch vụ”, “Khởi tạo HTTP service”, “Cấp namespace dev/test”, “Thiết lập pipeline chuẩn”, “Triển khai dev”, “Tìm owner và dashboard”, “Quản lý vòng đời tài nguyên”. Các capability này kết hợp thành golden path tạo và triển khai dịch vụ HTTP.

Với offering “Cấp namespace dev/test”, người dùng là kỹ sư thuộc nhóm có workspace hợp lệ; yêu cầu gồm project, owner, environment, quota và TTL; thành công khi namespace READY và có quyền đúng. Guardrail gồm IAM, quota, audit; owner là platform team; production nằm ngoài phạm vi MVP và được xem xét qua một đường ngoại lệ đã công bố.

Các chỉ số gồm: số yêu cầu đủ điều kiện/tổng yêu cầu, số yêu cầu hoàn tất không cần can thiệp/số yêu cầu đủ điều kiện, p75 từ lúc bắt đầu đến READY và số namespace không có owner. Cần kiểm tra cả số mẫu, độ đúng của dữ liệu và phản hồi người dùng.

## 18. Checklist triển khai danh mục khả năng

Trước khi công bố một capability, dùng bảng kiểm sau:

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Tên mục có mô tả công việc thay vì công cụ? | Developer đọc tên và biết mình có thể làm gì |
| Nhu cầu có bằng chứng? | Có JTBD, phân khúc, ticket/phỏng vấn/telemetry phù hợp |
| Kết quả và điều kiện hoàn tất rõ? | Có phép kiểm tra READY, deploy thành công hoặc kết quả tương đương |
| Phạm vi hỗ trợ và ngoại lệ minh bạch? | Có môi trường, runtime, quota, quyền, phiên bản và cách xin ngoại lệ |
| Đường sử dụng rõ và thống nhất? | Portal, CLI và API dùng cùng policy và trạng thái |
| Công việc có hoàn tất xuyên hệ thống? | Người dùng không bị chặn bởi công đoạn thủ công không công bố |
| Guardrail được tích hợp? | IAM, audit, secret, owner, quota, TTL theo loại tài nguyên |
| Có owner, tài liệu và hỗ trợ? | Có runbook, kênh phản hồi, escalation phù hợp |
| Có instrumentation theo hành trình? | Đo start, success, failure, duration và hỗ trợ |
| Có vòng đời sản phẩm? | Preview/supported/deprecated, version và migration được công bố |
| Đã kiểm tra với người dùng thật? | Pilot cho thấy người dùng tự hoàn tất công việc |
| Danh mục được rà soát định kỳ? | Có quyết định giữ, cải tiến, mở rộng, gộp hoặc nghỉ hưu offering |

## 19. Tổng kết

- **Danh mục khả năng** mô tả những công việc IDP giúp người dùng hoàn thành; **danh sách công cụ** mô tả những thành phần tổ chức sử dụng; **service catalog** mô tả các dịch vụ và thành phần đang tồn tại.
- Đi từ **người dùng và JTBD → kết quả mong muốn → journey → capability → offering → giao diện → công nghệ**, giữ liên kết này xuyên suốt vòng đời sản phẩm.
- Danh mục nên được tổ chức quanh các nhu cầu như khởi tạo, cấp tài nguyên, triển khai, khám phá hệ thống và vận hành, có khả năng kết hợp thành golden path hoàn chỉnh.
- Mỗi offering cần tên dễ hiểu, phạm vi, đầu ra, trạng thái, policy, owner, hỗ trợ và số đo giá trị. API hay đường dẫn đơn lẻ chưa đủ tạo thành self-service.
- Ưu tiên dựa trên mức đau, độ phủ, tác động, bằng chứng, công sức và rủi ro; tính cả chi phí duy trì và dependency, không chỉ tính khối lượng phát triển ban đầu.
- Theo dõi song song **độ bao phủ nhu cầu**, **tỷ lệ tự phục vụ thành công**, **thời gian hoàn tất**, **trải nghiệm**, **hỗ trợ** và **guardrail** để ra quyết định cải tiến hoặc mở rộng.

**Câu hỏi tự kiểm tra:** Một IDP bổ sung thêm 12 plugin vào portal trong quý, nhưng số ticket xin môi trường và thời gian triển khai bản đầu tiên không giảm. Bạn sẽ dùng bản đồ nhu cầu–capability để xác định điều gì trước khi đề xuất thêm công cụ?
