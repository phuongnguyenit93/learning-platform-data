# Cloud service provider risk

## Đánh giá và quản trị rủi ro nhà cung cấp dịch vụ đám mây

**Cloud service provider (CSP)** là nhà cung cấp nền tảng hoặc dịch vụ điện toán đám mây, cung cấp năng lực như hạ tầng, nền tảng phát triển, phần mềm, lưu trữ, cơ sở dữ liệu, mạng, bảo mật hoặc phân tích theo mô hình dịch vụ. **Cloud service provider risk** là rủi ro phát sinh khi tổ chức lựa chọn, sử dụng, tích hợp, vận hành hoặc chấm dứt dịch vụ cloud, bao gồm rủi ro từ chính nhà cung cấp, kiến trúc triển khai, cấu hình phía khách hàng, bên thứ tư phụ thuộc và cách tổ chức quản trị dịch vụ.

Cloud có thể giúp tổ chức triển khai nhanh, mở rộng linh hoạt và tiếp cận năng lực công nghệ mà không phải tự xây toàn bộ hạ tầng. Tuy nhiên, việc sử dụng cloud cũng tạo ra phụ thuộc vào nhà cung cấp, mô hình trách nhiệm chia sẻ, môi trường nhiều khách hàng dùng chung, vị trí dữ liệu, chuỗi cung ứng dịch vụ và khả năng chuyển đổi khi cần. Một nhà cung cấp có chứng nhận tốt vẫn có thể tạo ra rủi ro đáng kể nếu dịch vụ được cấu hình sai, quyền truy cập khách hàng quá rộng hoặc phương án thoát chưa khả thi.

Trong module SECURITY_GOVERNANCE_RISK, quản trị rủi ro CSP cần liên kết đánh giá nhà cung cấp với risk appetite, phân loại dữ liệu, kiến trúc hệ thống, kiểm soát nội bộ, hợp đồng, bằng chứng assurance và kế hoạch liên tục kinh doanh. Tổ chức phải hiểu phần nào do CSP chịu trách nhiệm, phần nào vẫn thuộc tổ chức và cách hai bên phối hợp khi có sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích các mô hình dịch vụ và mô hình triển khai cloud, cùng ảnh hưởng đến phân chia trách nhiệm.
- Nhận diện rủi ro về bảo mật, quyền riêng tư, sẵn sàng, dữ liệu, bên thứ ba, tập trung và lock-in.
- Thực hiện phân tầng mức độ trọng yếu và đánh giá rủi ro vốn có của dịch vụ cloud.
- Thẩm định năng lực bảo mật, vận hành, tuân thủ và khả năng phục hồi của CSP.
- Đánh giá hợp đồng, SLA, quyền kiểm toán, xử lý sự cố, vị trí dữ liệu và điều khoản thoát.
- Thiết kế kiểm soát phía khách hàng theo mô hình shared responsibility.
- Theo dõi thay đổi, sự cố, assurance report và hiệu quả dịch vụ trong suốt vòng đời.
- Lập kế hoạch chuyển đổi, xuất dữ liệu, xóa dữ liệu và chấm dứt dịch vụ an toàn.

## 1. Vì sao nhà cung cấp cloud tạo ra rủi ro riêng?

Khi tổ chức sử dụng dịch vụ cloud, một phần năng lực công nghệ được cung cấp và vận hành bởi một bên ngoài. Tổ chức có thể không trực tiếp quản lý trung tâm dữ liệu, máy chủ vật lý hoặc một số lớp nền tảng, nhưng vẫn chịu trách nhiệm đối với mục tiêu nghiệp vụ, dữ liệu và nghĩa vụ của mình.

Các đặc điểm làm rủi ro cloud khác với việc tự vận hành hạ tầng:

- **Phụ thuộc bên ngoài:** dịch vụ, dữ liệu và hoạt động nghiệp vụ phụ thuộc vào năng lực và quyết định của CSP.
- **Trách nhiệm chia sẻ:** CSP và khách hàng kiểm soát các lớp khác nhau; ranh giới thay đổi theo IaaS, PaaS, SaaS và từng dịch vụ cụ thể.
- **Môi trường dùng chung:** nhiều khách hàng có thể sử dụng chung hạ tầng hoặc nền tảng, nên cô lập tenant và kiểm soát truy cập rất quan trọng.
- **Tự phục vụ và thay đổi nhanh:** người dùng có thể tạo tài nguyên, mở kết nối hoặc thay đổi cấu hình nhanh, làm tăng nguy cơ sai cấu hình.
- **Chuỗi cung ứng nhiều tầng:** CSP có thể phụ thuộc vào subprocessor, nhà cung cấp mạng, phần mềm, hỗ trợ và dịch vụ khác.
- **Phân tán dữ liệu:** dữ liệu, bản sao, log và backup có thể nằm ở nhiều vùng hoặc dịch vụ.
- **Khó thay thế:** ứng dụng có thể phụ thuộc API, định dạng dữ liệu, dịch vụ độc quyền hoặc kiến trúc riêng của nhà cung cấp.
- **Bất cân xứng thông tin:** khách hàng không có toàn quyền quan sát hạ tầng và quy trình nội bộ của CSP.

Rủi ro không chỉ nằm ở khả năng CSP bị xâm nhập. Một cấu hình sai do khách hàng, thiếu kiểm soát danh tính, thiếu giám sát chi phí hoặc không kiểm thử khôi phục cũng có thể gây hậu quả nghiêm trọng.

## 2. Phân biệt mô hình triển khai và mô hình dịch vụ

Hai cách phân loại này giúp xác định bối cảnh sử dụng và phần trách nhiệm có thể thuộc về CSP hoặc khách hàng.

### 2.1. Mô hình triển khai

| Mô hình | Đặc điểm | Điểm cần đánh giá |
|---|---|---|
| Public cloud | Hạ tầng được cung cấp qua mạng và phục vụ nhiều khách hàng | Cô lập tenant, vị trí dữ liệu, quản lý danh tính, phụ thuộc nhà cung cấp |
| Private cloud | Môi trường cloud dành riêng cho một tổ chức hoặc một nhóm xác định | Ai vận hành, mức độ chuyên biệt, chi phí, năng lực bảo mật và khả năng mở rộng |
| Hybrid cloud | Kết hợp môi trường private/on-premises với public cloud | Kết nối, đồng bộ danh tính, phân loại dữ liệu, luồng dữ liệu và điểm lỗi giao tiếp |
| Multi-cloud | Sử dụng dịch vụ từ nhiều CSP | Quản trị nhất quán, kỹ năng, giám sát, chi phí, phụ thuộc và khả năng di chuyển |

Tên gọi mô hình không tự nói lên mức độ an toàn. Private cloud không mặc nhiên an toàn hơn public cloud; multi-cloud không tự động loại bỏ rủi ro tập trung nếu nhiều dịch vụ vẫn phụ thuộc cùng một nhà cung cấp mạng, danh tính hoặc phần mềm.

### 2.2. Mô hình dịch vụ

| Mô hình | CSP thường quản lý | Khách hàng thường quản lý |
|---|---|---|
| IaaS (Infrastructure as a Service) | Hạ tầng vật lý, lớp ảo hóa và một số dịch vụ nền | Hệ điều hành khách, ứng dụng, dữ liệu, danh tính, cấu hình mạng và kiểm soát workload |
| PaaS (Platform as a Service) | Hạ tầng và runtime/nền tảng được cung cấp | Mã ứng dụng, dữ liệu, danh tính, cấu hình ứng dụng, quyền và cách sử dụng nền tảng |
| SaaS (Software as a Service) | Ứng dụng và phần lớn hạ tầng vận hành | Dữ liệu, người dùng, quyền, cấu hình tenant, tích hợp, thiết bị đầu cuối và cách quản trị sử dụng |

Đây là mô tả khái quát. Ranh giới trách nhiệm thực tế phải được xác minh trong tài liệu dịch vụ, hợp đồng, kiến trúc và hướng dẫn của CSP. Một dịch vụ PaaS có thể có nhiều tùy chọn cấu hình khiến khách hàng chịu thêm trách nhiệm; một SaaS có thể yêu cầu khách hàng tự cấu hình xác thực, lưu giữ và chia sẻ dữ liệu.

## 3. Shared responsibility: trách nhiệm chia sẻ

Shared responsibility là nguyên tắc phân chia trách nhiệm bảo mật và vận hành giữa CSP và khách hàng. CSP bảo vệ các lớp dịch vụ thuộc quyền kiểm soát của họ; khách hàng bảo vệ dữ liệu, danh tính, cấu hình và cách sử dụng trong phạm vi mình quản lý. Một số trách nhiệm cần hai bên phối hợp.

### Ma trận trách nhiệm minh họa

| Lĩnh vực | CSP thường chịu trách nhiệm | Khách hàng thường chịu trách nhiệm |
|---|---|---|
| Cơ sở vật lý | Trung tâm dữ liệu, kiểm soát vật lý, nguồn điện và môi trường | Xác định yêu cầu, thẩm định assurance và theo dõi cam kết |
| Hạ tầng vật lý | Máy chủ, thiết bị mạng, lưu trữ và bảo trì nền | Chọn cấu hình, vùng và dịch vụ phù hợp |
| Lớp ảo hóa | Hypervisor và cô lập nền tảng | Quản lý cấu hình tài nguyên và workload được cấp |
| Hệ điều hành | Tùy mô hình; thường khách hàng quản lý trong IaaS, CSP quản lý trong nhiều PaaS/SaaS | Vá lỗi và hardening khi thuộc phạm vi khách hàng |
| Ứng dụng | Ứng dụng nền trong SaaS hoặc runtime trong PaaS | Mã ứng dụng trong IaaS/PaaS, cấu hình và tích hợp SaaS |
| Danh tính | Cơ chế IAM nền tảng và tính năng xác thực được cung cấp | Người dùng, vai trò, MFA, tài khoản đặc quyền và vòng đời truy cập |
| Dữ liệu | Bảo vệ nền tảng lưu trữ theo cam kết dịch vụ | Phân loại, mục đích, quyền truy cập, mã hóa và vòng đời dữ liệu |
| Mạng | Hạ tầng mạng cloud | Rule, segmentation, kết nối, endpoint và exposure của workload |
| Logging | Log nền tảng thuộc dịch vụ | Bật nguồn log, cấu hình, lưu giữ, giám sát và phản ứng |
| Backup/DR | Năng lực nền tảng theo dịch vụ đã mua | Chính sách backup, phạm vi, khóa, kiểm thử restore và mục tiêu phục hồi |
| Incident response | Điều tra và thông báo sự cố thuộc CSP | Phát hiện phía khách hàng, đánh giá tác động, thông báo và phối hợp ứng phó |

Ma trận cần được điều chỉnh theo từng dịch vụ. Không nên sao chép một bảng shared responsibility chung rồi coi đó là bằng chứng hợp đồng. Tổ chức cần xác định người chịu trách nhiệm, người thực hiện và bằng chứng cho từng hoạt động cụ thể.

### Các câu hỏi để kiểm tra ranh giới trách nhiệm

- Ai cấu hình và duy trì MFA, role và quyền quản trị?
- Ai vá hệ điều hành, runtime, thư viện và ứng dụng?
- Ai bật và giám sát log?
- Ai quản lý khóa mã hóa và quyền sử dụng khóa?
- Ai xác định vị trí dữ liệu và backup?
- Ai phát hiện, thông báo và điều tra sự cố?
- Ai thực hiện restore và kiểm tra tính toàn vẹn?
- Ai xóa dữ liệu khi hợp đồng chấm dứt?
- Ai quản lý subprocessor và thay đổi dịch vụ?

Nếu không xác định được owner cho một trách nhiệm, đó là khoảng trống quản trị cần xử lý trước khi đưa dịch vụ vào vận hành.

## 4. Phân loại rủi ro CSP

Một đánh giá nên xem xét nhiều nhóm rủi ro, vì sự cố cloud có thể ảnh hưởng đồng thời đến dữ liệu, dịch vụ và nghĩa vụ tổ chức.

| Nhóm rủi ro | Kịch bản điển hình | Hậu quả có thể có |
|---|---|---|
| Bảo mật và truy cập | Tài khoản quản trị bị chiếm quyền, tenant cấu hình sai, API lộ | Truy cập trái phép, mất dữ liệu hoặc thay đổi cấu hình |
| Cô lập tenant | Lỗi phân tách hoặc lỗ hổng nền tảng nhiều khách hàng | Dữ liệu hoặc workload bị ảnh hưởng chéo |
| Quyền riêng tư | CSP hoặc subprocessor xử lý dữ liệu ngoài mục đích/địa điểm được phép | Vi phạm quyền cá nhân, hợp đồng hoặc nghĩa vụ |
| Vị trí và chuyển dữ liệu | Dữ liệu hoặc backup được lưu/chuyển sang khu vực không phù hợp | Rủi ro pháp lý, chủ quyền dữ liệu và kiểm soát |
| Tính sẵn sàng | CSP hoặc region gián đoạn | Dừng dịch vụ và ảnh hưởng nghiệp vụ |
| Backup và phục hồi | Backup không đầy đủ, không độc lập hoặc không khôi phục được | Mất dữ liệu và kéo dài thời gian gián đoạn |
| Chuỗi cung ứng | Subprocessor, thư viện hoặc dịch vụ hỗ trợ bị xâm nhập | Sự cố lan qua nhiều khách hàng/dịch vụ |
| Thay đổi dịch vụ | CSP thay đổi API, tính năng, cấu hình mặc định hoặc điều khoản | Gián đoạn, lỗ hổng hoặc chi phí phát sinh |
| Tuân thủ và assurance | Chứng nhận không bao phủ dịch vụ sử dụng hoặc báo cáo có ngoại lệ | Kết luận tuân thủ không có đủ căn cứ |
| Concentration risk | Nhiều dịch vụ trọng yếu phụ thuộc một CSP/region | Sự cố chung ảnh hưởng diện rộng |
| Lock-in và khả năng thoát | Dữ liệu, API hoặc kiến trúc khó chuyển đổi | Chi phí cao, chậm rời nhà cung cấp |
| Chi phí và tài chính | Chi phí tiêu thụ tăng đột biến, billing sai hoặc thay đổi giá | Vượt ngân sách và gián đoạn dịch vụ |
| Nhân sự và hỗ trợ | CSP thiếu năng lực, hỗ trợ chậm hoặc quyền hỗ trợ quá rộng | Chậm xử lý và khó kiểm soát truy cập |
| Pháp lý và địa chính trị | Thay đổi luật, lệnh hoặc hạn chế dịch vụ theo vùng | Dữ liệu/dịch vụ không thể truy cập hoặc chuyển giao |

Nhóm rủi ro cần được điều chỉnh theo loại dịch vụ, dữ liệu, ngành, địa bàn và mức độ phụ thuộc. Không phải mọi rủi ro đều có cùng mức độ trọng yếu với mọi CSP.

## 5. Xác định mức độ trọng yếu của dịch vụ cloud

Trước khi thẩm định, cần xác định dịch vụ cloud hỗ trợ mục tiêu nào và hậu quả nếu dịch vụ không sẵn sàng, bị xâm nhập hoặc không thể chuyển đổi.

Các yếu tố phân tầng:

- Mức độ quan trọng của quy trình nghiệp vụ được hỗ trợ.
- Loại và độ nhạy cảm của dữ liệu.
- Số lượng cá nhân, khách hàng hoặc đơn vị bị ảnh hưởng.
- Quyền truy cập CSP hoặc nhà cung cấp hỗ trợ có thể có.
- Mức phụ thuộc vào API, nền tảng và dịch vụ nền.
- Khả năng thay thế hoặc vận hành thủ công khi dịch vụ gián đoạn.
- Mục tiêu RTO/RPO và thời gian chịu gián đoạn.
- Nghĩa vụ pháp lý, hợp đồng và cam kết dịch vụ.
- Mức tập trung của các hệ thống khác vào cùng CSP hoặc region.
- Tác động danh tiếng, tài chính và an toàn.

### Ví dụ phân tầng

| Mức | Đặc điểm minh họa | Cách quản trị |
|---|---|---|
| Thấp | Công cụ cộng tác không chứa dữ liệu nhạy cảm và có thể thay thế nhanh | Thẩm định cơ bản, kiểm tra điều khoản và quyền truy cập |
| Trung bình | SaaS hỗ trợ quy trình nội bộ, chứa dữ liệu nhân viên giới hạn | Due diligence theo nhóm rủi ro, hợp đồng và giám sát định kỳ |
| Cao | Nền tảng lưu dữ liệu khách hàng hoặc hỗ trợ dịch vụ trọng yếu | Thẩm định chuyên sâu, phê duyệt cấp quản lý, kiểm soát và kiểm thử phục hồi |
| Rất cao/trọng yếu | Nền tảng xử lý thanh toán, định danh, dữ liệu nhạy cảm quy mô lớn hoặc dịch vụ thiết yếu | Đánh giá tăng cường, kiểm soát hợp đồng, assurance liên tục, exit/BCP được kiểm thử và giám sát lãnh đạo |

Phân tầng là công cụ ưu tiên nguồn lực, không thay thế việc kiểm tra nghĩa vụ bắt buộc. Một dịch vụ có giá trị hợp đồng thấp vẫn có thể có rủi ro cao nếu xử lý dữ liệu nhạy cảm hoặc là phụ thuộc duy nhất của quy trình trọng yếu.

## 6. Đánh giá rủi ro vốn có và mức phụ thuộc

Rủi ro vốn có (inherent risk) là mức rủi ro trước khi tính đến hiệu quả của các kiểm soát được đánh giá. Với CSP, cần xem xét đặc điểm dịch vụ và cách tổ chức dự định sử dụng.

Các yếu tố đầu vào:

- Mô hình dịch vụ và triển khai.
- Dữ liệu và mục đích xử lý.
- Số lượng người dùng và quyền CSP/support.
- Vị trí dữ liệu, backup và subprocessor.
- Kết nối với hệ thống nội bộ và Internet.
- Mức độ tự động hóa và thay đổi cấu hình.
- Mục tiêu sẵn sàng và phục hồi.
- Mức độ phụ thuộc và khả năng thay thế.
- Lịch sử sự cố, gián đoạn và phát hiện.
- Phạm vi pháp lý và hợp đồng.

### Đánh giá mức phụ thuộc

Một dịch vụ có thể tạo phụ thuộc trực tiếp và gián tiếp:

- **Phụ thuộc trực tiếp:** ứng dụng không hoạt động nếu CSP ngừng cung cấp.
- **Phụ thuộc dữ liệu:** tổ chức không thể truy cập hoặc xuất dữ liệu nếu nền tảng gặp sự cố.
- **Phụ thuộc danh tính:** nhiều hệ thống dùng chung một dịch vụ IAM hoặc SSO.
- **Phụ thuộc mạng:** kết nối, DNS, CDN hoặc private connectivity của cùng nhà cung cấp.
- **Phụ thuộc công nghệ:** ứng dụng dùng API độc quyền, managed database hoặc serverless runtime.
- **Phụ thuộc vận hành:** chỉ CSP có thể thực hiện một thao tác phục hồi hoặc điều tra.
- **Phụ thuộc hợp đồng:** dữ liệu hoặc dịch vụ không thể chuyển do giới hạn quyền, chi phí hay điều khoản.

Đánh giá phụ thuộc cần đi xa hơn câu hỏi “có nhà cung cấp thay thế không?”. Cần xem thời gian chuyển đổi, khả năng xuất dữ liệu, kỹ năng, chi phí, tương thích và khả năng duy trì dịch vụ trong giai đoạn chuyển tiếp.

## 7. Due diligence trước khi lựa chọn CSP

Due diligence là quá trình thu thập và đánh giá thông tin để xác định nhà cung cấp có đáp ứng yêu cầu, kiểm soát rủi ro và duy trì dịch vụ trong thời gian dự kiến hay không.

### 7.1. Hồ sơ doanh nghiệp và năng lực

Đánh giá:

- Pháp nhân ký hợp đồng và các công ty liên quan.
- Năng lực tài chính và tính liên tục của hoạt động.
- Kinh nghiệm cung cấp dịch vụ tương tự.
- Mô hình hỗ trợ, năng lực nhân sự và thời gian phản hồi.
- Lịch sử gián đoạn, sự cố bảo mật và tranh chấp trọng yếu được công bố.
- Mức phụ thuộc vào nhà cung cấp hoặc nền tảng khác.
- Khả năng phục vụ tại khu vực và ngành của tổ chức.

### 7.2. Bảo mật và quản trị

Thu thập thông tin về:

- Security governance, chính sách và phân công trách nhiệm.
- IAM, MFA, privileged access và quản lý truy cập hỗ trợ.
- Quản lý lỗ hổng, vá lỗi, hardening và thay đổi.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Quản lý khóa, secrets và quyền truy cập khóa.
- Logging, monitoring, phát hiện và ứng phó sự cố.
- Quản lý cấu hình và bảo vệ API.
- Phân tách môi trường và cô lập tenant.
- Kiểm soát vật lý và an ninh trung tâm dữ liệu.
- Secure development, kiểm thử và quản lý chuỗi cung ứng phần mềm.

### 7.3. Quyền riêng tư và dữ liệu

Làm rõ:

- Vai trò controller/processor hoặc vai trò tương ứng theo luật áp dụng.
- Loại dữ liệu được xử lý và mục đích.
- Vị trí xử lý, lưu trữ, backup và hỗ trợ.
- Subprocessor và cơ chế thông báo thay đổi.
- Cách đáp ứng quyền của chủ thể dữ liệu.
- Thời hạn lưu, xóa và xác nhận xóa.
- Chuyển dữ liệu xuyên biên giới và cơ chế bảo vệ.
- Yêu cầu bảo mật, thông báo và hỗ trợ khi có sự cố dữ liệu.

### 7.4. Sẵn sàng và phục hồi

Đánh giá:

- Kiến trúc vùng, availability zone và điểm lỗi đơn lẻ.
- SLA và lịch sử đạt SLA.
- Backup, replication và tính độc lập của bản sao.
- RTO/RPO và phạm vi cam kết.
- Kiểm thử restore, failover và diễn tập.
- Năng lực xử lý tải cao và sự kiện diện rộng.
- Kế hoạch liên tục kinh doanh và khôi phục thảm họa.
- Cách CSP thông báo và phối hợp khi xảy ra sự cố.

### 7.5. Tuân thủ và assurance

Yêu cầu các tài liệu phù hợp với dịch vụ và rủi ro, ví dụ:

- Báo cáo SOC 1 hoặc SOC 2 khi liên quan.
- Chứng nhận ISO/IEC 27001 hoặc tiêu chuẩn phù hợp khác.
- Báo cáo kiểm thử độc lập hoặc đánh giá an ninh.
- Tài liệu kiến trúc, shared responsibility và security whitepaper.
- Báo cáo availability, incident và continuity.
- Tài liệu xử lý dữ liệu, subprocessor và vị trí dữ liệu.

Không nên chỉ ghi nhận tên chứng nhận. Cần kiểm tra pháp nhân, dịch vụ, địa điểm, phạm vi, kỳ hiệu lực, ngoại lệ và các kiểm soát mà khách hàng phải tự thực hiện.

## 8. Đọc và đánh giá báo cáo assurance của CSP

Các báo cáo độc lập có thể hỗ trợ đánh giá nhưng không tự động chứng minh mọi rủi ro của khách hàng đã được kiểm soát.

### SOC 1 và SOC 2

- SOC 1 thường tập trung vào kiểm soát liên quan đến báo cáo tài chính của khách hàng sử dụng dịch vụ.
- SOC 2 đánh giá các kiểm soát theo tiêu chí dịch vụ tin cậy có liên quan, chẳng hạn security, availability, processing integrity, confidentiality và privacy.
- Type I thường đánh giá thiết kế kiểm soát tại một thời điểm.
- Type II đánh giá thiết kế và vận hành trong một khoảng thời gian xác định.

Khi đọc báo cáo, cần kiểm tra:

- Pháp nhân và dịch vụ được bao phủ.
- Kỳ báo cáo và ngày kết thúc.
- Ý kiến của kiểm toán viên.
- Các ngoại lệ, test failures và phản hồi của nhà cung cấp.
- Subservice organizations được bao gồm hay carve-out.
- Complementary User Entity Controls (CUECs) mà khách hàng cần thực hiện.
- Các thay đổi đáng kể sau kỳ báo cáo và bridge letter nếu có.

Bridge letter có thể cung cấp thông tin cập nhật giữa hai kỳ báo cáo nhưng không thay thế một cuộc kiểm tra độc lập đầy đủ cho khoảng thời gian đó.

### Chứng nhận ISO

Khi xem chứng nhận ISO, cần xác minh:

- Tên pháp nhân được chứng nhận.
- Phạm vi hệ thống quản lý và dịch vụ.
- Địa điểm hoặc đơn vị nằm trong phạm vi.
- Tổ chức chứng nhận và thời hạn hiệu lực.
- Các loại trừ hoặc giới hạn liên quan.
- Mức độ phù hợp giữa phạm vi chứng nhận và dịch vụ đang sử dụng.

Chứng nhận hệ thống quản lý không có nghĩa mọi cấu hình tenant của khách hàng đều an toàn. Khách hàng vẫn phải vận hành các kiểm soát thuộc trách nhiệm của mình.

### Các tài liệu assurance khác

Báo cáo kiểm thử xâm nhập, vulnerability assessment, CSA STAR, báo cáo đánh giá privacy hoặc tài liệu continuity có thể bổ sung thông tin. Cần kiểm tra thời điểm, phạm vi, phương pháp, mức độc lập và giới hạn chia sẻ. Không nên yêu cầu hoặc phát tán chi tiết khai thác lỗ hổng nhạy cảm vượt quá nhu cầu đánh giá; có thể dùng báo cáo đã kiểm soát truy cập hoặc phiên xem có giám sát.

## 9. Hợp đồng và điều khoản kiểm soát

Hợp đồng là một lớp kiểm soát quan trọng để phân định trách nhiệm và quy định cách xử lý khi dịch vụ không đáp ứng yêu cầu.

### Các điều khoản nên xem xét

| Chủ đề | Nội dung cần xác định |
|---|---|
| Phạm vi dịch vụ | Dịch vụ, phiên bản, khu vực, môi trường và chức năng thuộc hợp đồng |
| Shared responsibility | Nghĩa vụ cụ thể của CSP và khách hàng |
| Bảo mật | Yêu cầu bảo vệ, mã hóa, IAM, nhân sự hỗ trợ và kiểm soát truy cập |
| Dữ liệu | Quyền sở hữu/kiểm soát, mục đích, vị trí, xử lý và sử dụng dữ liệu |
| Subprocessor | Danh sách, thông báo thay đổi, phản đối hoặc quyền chấm dứt theo thỏa thuận |
| Incident notification | Thời hạn, nội dung, đầu mối và phối hợp điều tra |
| SLA | Availability, hỗ trợ, phản hồi và cách tính thời gian |
| BCP/DR | RTO, RPO, phạm vi phục hồi và kết quả kiểm thử |
| Assurance/audit | Báo cáo độc lập, quyền xem xét, kiểm toán hoặc đánh giá thay thế |
| Vulnerability/patching | Trách nhiệm, thời hạn xử lý và thông báo lỗ hổng |
| Legal/regulatory request | Cách thông báo và xử lý yêu cầu hợp lệ của cơ quan có thẩm quyền, trong phạm vi luật cho phép |
| Data subject rights | Hỗ trợ truy cập, chỉnh sửa, xóa, hạn chế và các yêu cầu phù hợp |
| Data return/deletion | Định dạng xuất, thời hạn, chi phí, xóa và xác nhận xóa |
| Exit assistance | Hỗ trợ chuyển đổi, thời gian chuyển tiếp và chi phí |
| Liability/remedies | Trách nhiệm, bồi thường, service credits và biện pháp khắc phục |
| Change management | Thông báo thay đổi dịch vụ, API, tính năng, giá hoặc điều khoản |

Điều khoản cần được đánh giá cùng Legal, Procurement, Privacy, Security và business owner. Một điều khoản trên giấy không đủ nếu tổ chức không có cách giám sát và thực thi.

### SLA và SLO

SLA là cam kết mức dịch vụ trong hợp đồng. SLO là mục tiêu vận hành cụ thể. Khi đánh giá, cần hiểu:

- Chỉ số đo và cách tính availability.
- Thành phần và vùng dịch vụ được tính.
- Thời gian bảo trì được loại trừ.
- Cách xử lý sự cố do khách hàng hoặc bên thứ ba gây ra.
- Cách thông báo sự cố và thời gian hỗ trợ.
- Service credits và giới hạn trách nhiệm.
- Sự khác nhau giữa cam kết của nhà cung cấp và mục tiêu đầu cuối của tổ chức.

SLA 99,9% không có nghĩa tổ chức chắc chắn đạt 99,9% availability đầu cuối. Ứng dụng còn phụ thuộc cấu hình, mạng, IAM, DNS, dịch vụ tích hợp và quy trình vận hành của khách hàng.

## 10. Vị trí dữ liệu, chủ quyền dữ liệu và chuyển dữ liệu

Dữ liệu cloud có thể được lưu hoặc xử lý ở nhiều địa điểm. Tổ chức cần xác định vị trí dữ liệu chính, bản sao, backup, log, hỗ trợ từ xa và các luồng chuyển dữ liệu.

Các câu hỏi:

- Dữ liệu được lưu tại quốc gia hoặc khu vực nào?
- Dữ liệu backup, snapshot và disaster recovery nằm ở đâu?
- Nhà cung cấp hỗ trợ có thể truy cập từ địa điểm nào?
- Subprocessor nào xử lý dữ liệu và ở đâu?
- Có cơ chế chuyển dữ liệu xuyên biên giới không?
- Có giới hạn pháp lý, hợp đồng hoặc yêu cầu khách hàng về địa điểm không?
- Tổ chức có thể chọn region hoặc giới hạn nơi xử lý không?
- Khi CSP thay đổi vị trí hoặc subprocessor, tổ chức được thông báo thế nào?

Vị trí lưu trữ không phải yếu tố duy nhất quyết định nơi dữ liệu được xử lý. Hỗ trợ từ xa, truy cập quản trị, bản sao, telemetry và subprocessor cũng có thể tạo luồng dữ liệu cần đánh giá.

## 11. Bảo mật tenant và cấu hình phía khách hàng

Nhiều sự cố cloud phát sinh từ cấu hình và quyền truy cập phía khách hàng. Tổ chức cần thiết kế baseline và kiểm tra định kỳ.

### Danh tính và quyền

- Bật MFA cho tài khoản quản trị và người dùng có quyền nhạy cảm.
- Dùng federation/SSO và vòng đời danh tính được quản trị tập trung khi phù hợp.
- Áp dụng least privilege và role-based access.
- Hạn chế tài khoản root/global administrator.
- Dùng just-in-time hoặc quyền có thời hạn cho thao tác đặc quyền.
- Tách tài khoản vận hành, phát triển và phê duyệt.
- Rà soát service account, workload identity, API key và secrets.
- Thu hồi quyền khi nhân sự hoặc nhà cung cấp kết thúc nhiệm vụ.

### Cấu hình mạng và workload

- Hạn chế dịch vụ công khai và cổng quản trị trực tiếp từ Internet.
- Phân đoạn mạng theo vùng tin cậy và chức năng.
- Kiểm soát ingress/egress và private connectivity.
- Dùng baseline cấu hình, Infrastructure as Code và peer review.
- Quản lý image, container, dependency và artifact.
- Quét lỗ hổng và xử lý theo mức độ trọng yếu.
- Kiểm tra cấu hình storage, database, snapshot và backup.
- Tách môi trường production khỏi development/test.

### Dữ liệu và khóa

- Phân loại dữ liệu trước khi chọn dịch vụ và region.
- Mã hóa dữ liệu khi truyền và khi lưu theo yêu cầu.
- Quản lý vòng đời khóa, quyền sử dụng và rotation.
- Tách quyền quản trị khóa khỏi quyền quản trị dữ liệu khi phù hợp.
- Không lưu secrets trong source code hoặc image.
- Kiểm soát chia sẻ link, export, snapshot và bản sao.
- Thiết lập retention và deletion phù hợp.

### Logging và giám sát

- Bật log cho hoạt động quản trị, xác thực, truy cập dữ liệu và thay đổi.
- Gửi log đến nơi lưu trữ có quyền quản trị phù hợp và bảo vệ tính toàn vẹn.
- Theo dõi cấu hình công khai, quyền quá rộng và tài nguyên bất thường.
- Cảnh báo khi log bị tắt, thay đổi hoặc không nhận dữ liệu.
- Đồng bộ thời gian và giữ metadata để điều tra.
- Liên kết cloud alert với quy trình incident response.

## 12. Backup, phục hồi và khả năng liên tục

Tổ chức cần đánh giá khả năng duy trì và khôi phục dịch vụ trong các kịch bản mất region, xóa nhầm, mã độc, lỗi nhà cung cấp hoặc tài khoản quản trị bị chiếm quyền.

### Các yếu tố thiết kế

- Xác định RTO và RPO theo phân tích tác động nghiệp vụ.
- Xác định dữ liệu, cấu hình, khóa và phụ thuộc cần phục hồi.
- Kiểm tra backup có nằm trong cùng miền lỗi hoặc quyền quản trị không.
- Bảo vệ bản sao khỏi xóa hoặc sửa trái phép.
- Xem xét immutable backup và bản sao tách biệt khi phù hợp.
- Kiểm thử restore với dữ liệu thực tế và tiêu chí nghiệm thu.
- Kiểm thử failover và khả năng chuyển vùng.
- Xác định thứ tự khởi động các dịch vụ phụ thuộc.
- Xác định đầu mối CSP và thời gian hỗ trợ trong khủng hoảng.
- Ghi nhận kết quả, vấn đề và hành động cải tiến sau diễn tập.

### RTO và RPO

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thể hiện qua khoảng thời gian dữ liệu cần khôi phục.

RTO/RPO cần được xác định theo nhu cầu nghiệp vụ và kiểm chứng qua thử nghiệm. Cam kết của CSP không tự động bảo đảm mục tiêu phục hồi đầu cuối nếu khách hàng chưa cấu hình replication, backup hoặc quy trình failover.

### Câu hỏi kiểm chứng

- Có thể khôi phục dữ liệu nếu tenant quản trị chính bị xâm nhập không?
- Backup có dùng cùng danh tính hoặc khóa có thể bị tác nhân chiếm không?
- Có thể khôi phục sang một region hoặc môi trường khác không?
- Có phụ thuộc vào dịch vụ IAM, DNS, KMS hoặc network vẫn đang gián đoạn không?
- Kết quả restore có được đối soát về tính đầy đủ và toàn vẹn không?
- Ai có quyền phê duyệt và thực hiện failover?

## 13. Quản lý sự cố với CSP

Sự cố cloud có thể bắt nguồn từ CSP, khách hàng hoặc bên thứ ba. Quy trình ứng phó cần xác định cách phát hiện, thông báo, phối hợp điều tra và khôi phục.

### Trước sự cố

- Xác định đầu mối 24/7 hoặc kênh khẩn cấp phù hợp.
- Thỏa thuận thông tin cần có trong thông báo sự cố.
- Xác định SLA thông báo và cập nhật tiến độ.
- Thiết lập quyền truy cập log và bằng chứng.
- Chuẩn bị playbook cho mất region, xâm nhập tenant, rò rỉ dữ liệu và compromise tài khoản hỗ trợ.
- Xác định ai quyết định cô lập, failover, thông báo khách hàng và cơ quan có thẩm quyền.

### Trong sự cố

1. Xác nhận phạm vi và loại sự cố.
2. Bảo vệ dữ liệu và bằng chứng liên quan.
3. Mở kênh phối hợp với CSP.
4. Xác định trách nhiệm điều tra của từng bên.
5. Đánh giá tác động đến dữ liệu, dịch vụ, khách hàng và nghĩa vụ.
6. Thực hiện containment và khôi phục theo playbook.
7. Ghi timeline, quyết định và cập nhật cho bên liên quan.

### Sau sự cố

- Đối chiếu báo cáo nguyên nhân gốc của CSP với bằng chứng phía khách hàng.
- Xác định kiểm soát nào thất bại và vì sao.
- Đánh giá residual risk và rủi ro tái diễn.
- Theo dõi remediation của CSP và tổ chức.
- Cập nhật risk register, control register và hợp đồng nếu cần.
- Thử nghiệm lại kiểm soát hoặc phương án phục hồi.

Tổ chức cần tự đánh giá nghĩa vụ thông báo của mình. Việc CSP thông báo sự cố không tự động hoàn thành mọi nghĩa vụ của khách hàng đối với cá nhân, khách hàng, đối tác hoặc cơ quan có thẩm quyền.

## 14. Subprocessor và rủi ro chuỗi cung ứng

CSP có thể sử dụng subprocessor hoặc nhà cung cấp khác cho hạ tầng, mạng, hỗ trợ, thanh toán, phân tích và bảo mật. Rủi ro có thể truyền qua nhiều tầng.

Tổ chức cần:

- Biết nhóm subprocessor có thể truy cập hoặc xử lý dữ liệu.
- Xác định dịch vụ, địa điểm và mục đích của từng nhóm.
- Xem xét quy trình CSP thẩm định và giám sát subprocessor.
- Xác định cách thông báo thay đổi subprocessor.
- Đánh giá quyền phản đối, chấm dứt hoặc biện pháp thay thế theo hợp đồng.
- Xác định trách nhiệm CSP khi subprocessor gây sự cố.
- Yêu cầu bằng chứng assurance phù hợp với rủi ro.
- Theo dõi thay đổi chuỗi cung ứng trong suốt hợp đồng.

Không phải lúc nào khách hàng cũng có quyền phê duyệt từng subprocessor. Khi quyền kiểm soát hạn chế, tổ chức cần đánh giá mức độ chấp nhận được của mô hình, biện pháp minh bạch, quyền chấm dứt và phương án giảm dữ liệu hoặc giảm phụ thuộc.

## 15. Rủi ro tập trung và phụ thuộc hệ sinh thái

Rủi ro tập trung (concentration risk) xuất hiện khi nhiều hệ thống, dịch vụ hoặc quy trình phụ thuộc vào cùng CSP, region, nền tảng hoặc dịch vụ nền.

Các dạng tập trung:

- Nhiều hệ thống production cùng chạy trên một region.
- IAM, logging, KMS hoặc DNS của nhiều ứng dụng dùng chung một dịch vụ.
- Backup và production nằm trong cùng miền quản trị.
- Nhiều CSP lại dùng chung một nhà cung cấp mạng hoặc phần mềm.
- Nhiều đơn vị nghiệp vụ phụ thuộc một SaaS trọng yếu.
- Chỉ một nhà cung cấp có khả năng hỗ trợ hoặc khôi phục công nghệ độc quyền.

### Đánh giá tác động tập trung

- Xác định số hệ thống và dịch vụ chịu ảnh hưởng.
- Xác định sự kiện chung có thể làm chúng thất bại đồng thời.
- Xem xét miền lỗi: region, zone, tenant, identity, control plane và nhà cung cấp phụ.
- Đánh giá thời gian chuyển đổi và khả năng hoạt động suy giảm.
- Kiểm tra tính độc lập thực tế của dự phòng.
- Xác định giới hạn năng lực và quyền truy cập trong tình huống khẩn cấp.

Sử dụng nhiều CSP có thể giảm một số phụ thuộc nhưng cũng tăng độ phức tạp, chi phí, bề mặt cấu hình và rủi ro sai sót. Cần đánh giá lợi ích giảm tập trung so với chi phí vận hành và khả năng duy trì kiểm soát nhất quán.

## 16. Lock-in và khả năng chuyển đổi

Vendor lock-in xảy ra khi chi phí, thời gian hoặc độ phức tạp khiến tổ chức khó rời nhà cung cấp. Lock-in có thể đến từ:

- API hoặc dịch vụ độc quyền.
- Dữ liệu lưu ở định dạng khó xuất hoặc thiếu metadata.
- Ứng dụng phụ thuộc managed database, serverless hoặc workflow riêng.
- Phí egress hoặc chi phí chuyển đổi lớn.
- Thiếu kỹ năng và tài liệu vận hành.
- Điều khoản hợp đồng hoặc giới hạn hỗ trợ.
- Dữ liệu phân tán ở nhiều dịch vụ và subprocessor.

### Thiết kế để giảm lock-in

- Duy trì bản đồ phụ thuộc và danh mục dữ liệu.
- Xác định định dạng xuất và kiểm tra khả năng nhập vào nền tảng khác.
- Dùng chuẩn mở khi phù hợp và có thể thực hiện được.
- Tách dữ liệu và logic nghiệp vụ khỏi phần phụ thuộc không cần thiết.
- Lưu cấu hình và mã triển khai dưới quyền kiểm soát của tổ chức.
- Xây dựng tài liệu vận hành và runbook có thể sử dụng độc lập.
- Ước tính chi phí, thời gian và nguồn lực exit.
- Thử nghiệm chuyển đổi ở quy mô đại diện.

Không nên giả định kiến trúc multi-cloud luôn là phương án tốt nhất. Có thể chấp nhận mức lock-in có kiểm soát nếu lợi ích dịch vụ lớn, nhưng cần minh bạch chi phí thoát, giới hạn và quyết định chấp nhận.

## 17. Giám sát CSP trong suốt vòng đời

Due diligence ban đầu chỉ phản ánh tình trạng tại thời điểm lựa chọn. Rủi ro có thể thay đổi do dịch vụ, subprocessor, luật, kiến trúc, sự cố hoặc tình hình tài chính của CSP.

### Các nội dung giám sát

| Nội dung | Nguồn theo dõi | Tần suất gợi ý theo mức rủi ro |
|---|---|---|
| Availability và SLA | Service dashboard, SLA report, incident notice | Liên tục/hằng tháng |
| Bảo mật và sự cố | Security advisory, incident report, vulnerability notice | Theo sự kiện và định kỳ |
| Assurance report | SOC report, ISO certificate, independent assessment | Theo kỳ báo cáo và khi phạm vi thay đổi |
| Subprocessor | Danh sách và thông báo thay đổi | Theo sự kiện |
| Vị trí dữ liệu | Service configuration, contract notice | Theo thay đổi và định kỳ |
| Tài chính/năng lực | Báo cáo công khai, thông tin doanh nghiệp | Theo mức trọng yếu |
| SLA và hỗ trợ | Ticket, response time, service review | Hằng tháng/quý |
| BCP/DR | Kết quả diễn tập và restore test | Theo kế hoạch và sau thay đổi |
| Chi phí | Billing, budget alert, usage report | Liên tục/hằng tháng |
| Exit readiness | Kết quả export/restore/portability test | Định kỳ và trước gia hạn |

Tần suất phải được xác định theo chính sách và mức trọng yếu. Dịch vụ trọng yếu có thể cần giám sát gần thời gian thực và đánh giá quản lý thường xuyên hơn.

### Trigger đánh giá lại

- CSP có sự cố nghiêm trọng hoặc finding lặp lại.
- Thay đổi region, subprocessor hoặc mô hình dịch vụ.
- Thay đổi điều khoản, giá hoặc SLA.
- Thay đổi luật hoặc nghĩa vụ liên quan.
- Dịch vụ tăng mức trọng yếu hoặc xử lý loại dữ liệu mới.
- Có thay đổi kiến trúc hoặc tích hợp mới.
- Báo cáo assurance hết hạn hoặc có ngoại lệ đáng kể.
- Kết quả restore, failover hoặc exit test không đạt.
- Có dấu hiệu mất ổn định tài chính hoặc giảm năng lực hỗ trợ.

## 18. Quản lý chi phí và rủi ro tài chính cloud

Mô hình thanh toán theo mức tiêu thụ có thể khiến chi phí thay đổi nhanh. Rủi ro tài chính cũng có thể gây gián đoạn nếu tài nguyên bị tắt do vượt ngân sách hoặc billing dispute.

Kiểm soát có thể gồm:

- Phân công owner và cost center cho từng tài nguyên.
- Tagging và phân bổ chi phí theo dịch vụ.
- Budget, quota và cảnh báo tiêu thụ bất thường.
- Rà soát tài nguyên không sử dụng và snapshot dư thừa.
- Kiểm soát quyền tạo tài nguyên và thay đổi cấu hình đắt tiền.
- Phê duyệt cho dịch vụ hoặc region có chi phí cao.
- Theo dõi phí egress, license và chi phí hỗ trợ.
- Đối soát hóa đơn với usage report và hợp đồng.
- Dự phòng chi phí khi chuyển đổi hoặc thoát nhà cung cấp.

Không nên tối ưu chi phí bằng cách tắt logging, backup hoặc kiểm soát bảo mật trọng yếu mà không đánh giá tác động và phê duyệt rủi ro.

## 19. Quy trình quản trị rủi ro CSP

Một quy trình có thể triển khai theo các bước:

1. **Xác định nhu cầu:** làm rõ mục tiêu nghiệp vụ và lý do sử dụng cloud.
2. **Phân loại dữ liệu và dịch vụ:** xác định độ nhạy cảm, trọng yếu và nghĩa vụ.
3. **Lập bản đồ kiến trúc và phụ thuộc:** xác định dịch vụ, region, luồng dữ liệu, IAM và subprocessor.
4. **Đánh giá rủi ro vốn có:** phân tích bảo mật, quyền riêng tư, availability, concentration và lock-in.
5. **Due diligence CSP:** thẩm định năng lực, kiểm soát, assurance, tài chính và hỗ trợ.
6. **Đánh giá shared responsibility:** xác định owner và bằng chứng cho từng trách nhiệm.
7. **Rà soát hợp đồng:** làm rõ SLA, dữ liệu, sự cố, audit, subprocessor và exit.
8. **Thiết kế kiểm soát khách hàng:** baseline, IAM, logging, encryption, backup và monitoring.
9. **Phê duyệt:** so sánh residual risk dự kiến với appetite và thẩm quyền.
10. **Onboarding an toàn:** cấu hình, kiểm thử, phân quyền và ghi nhận baseline.
11. **Giám sát liên tục:** theo dõi SLA, assurance, sự cố, thay đổi và chi phí.
12. **Đánh giá lại và thoát:** kiểm thử exit, xuất dữ liệu, xóa, thu hồi quyền và cập nhật hồ sơ.

~~~mermaid
flowchart TD
    A[Nhu cầu nghiệp vụ] --> B[Phân loại dữ liệu và dịch vụ]
    B --> C[Kiến trúc và bản đồ phụ thuộc]
    C --> D[Đánh giá rủi ro vốn có]
    D --> E[Due diligence CSP]
    E --> F[Shared responsibility và hợp đồng]
    F --> G[Thiết kế kiểm soát khách hàng]
    G --> H[Phê duyệt residual risk]
    H --> I[Onboarding và kiểm thử]
    I --> J[Giám sát và assurance liên tục]
    J --> K{Thay đổi hoặc trigger?}
    K -->|Có| D
    K -->|Không| J
    J --> L[Exit, chuyển đổi và xác minh xóa]
~~~

## 20. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Business/service owner | Xác định nhu cầu, mức trọng yếu, tác động và chấp nhận dịch vụ |
| Vendor owner | Quản lý quan hệ, hiệu quả, SLA, thay đổi và kế hoạch gia hạn/thoát |
| Risk owner | Đánh giá rủi ro, treatment, residual risk và chuyển cấp |
| Security | Thẩm định bảo mật, shared responsibility, cấu hình và sự cố |
| Privacy/DPO function | Đánh giá dữ liệu cá nhân, vai trò, chuyển dữ liệu và quyền chủ thể |
| Architecture/engineering | Đánh giá thiết kế, tích hợp, phụ thuộc và portability |
| IT operations/SOC | Giám sát, vận hành, logging và ứng phó sự cố |
| Procurement | Quy trình lựa chọn, due diligence và quản lý hợp đồng |
| Legal | Rà soát điều khoản, nghĩa vụ, trách nhiệm và quyền kiểm toán |
| Finance/FinOps | Theo dõi chi phí, ngân sách và rủi ro tài chính |
| Management/approver | Phê duyệt theo thẩm quyền và xem xét residual risk |
| Internal Audit | Đánh giá độc lập theo mandate |

### RACI tham khảo

| Hoạt động | Business owner | Vendor owner | Security/Privacy | Procurement/Legal | Approver |
|---|---|---|---|---|---|
| Xác định nhu cầu và trọng yếu | A/R | C | C | I | I |
| Đánh giá rủi ro vốn có | A | R | R/C | C | I |
| Due diligence | C | A/R | R | R/C | I |
| Shared responsibility | C | A | R | C | I |
| Rà soát hợp đồng | C | R | C | A/R | I |
| Phê duyệt residual risk | R/đề xuất | C | C | C | A |
| Onboarding và kiểm thử | A | R | R | C | I |
| Giám sát dịch vụ | C | A/R | R/C | C | I |
| Exit/chấm dứt | A | R | R/C | R/C | I hoặc A theo thẩm quyền |

RACI cần điều chỉnh theo cơ cấu thực tế. Một dịch vụ cloud trọng yếu nên có một vendor owner nội bộ rõ ràng, kể cả khi nhiều nhóm cùng quản lý kỹ thuật.

## 21. Chỉ số theo dõi rủi ro CSP

Các chỉ số nên kết hợp chất lượng kiểm soát, hiệu quả dịch vụ và mức phụ thuộc.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ CSP trọng yếu có due diligence còn hiệu lực | Mức bao phủ thẩm định |
| Tỷ lệ dịch vụ có shared responsibility matrix được phê duyệt | Mức rõ ràng về trách nhiệm |
| Số finding assurance quá hạn | Rủi ro còn mở từ báo cáo CSP |
| Availability thực tế so với SLA/SLO | Hiệu quả dịch vụ |
| Số sự cố và thời gian khôi phục | Mức ổn định và năng lực phản ứng |
| Tỷ lệ workload đạt baseline cấu hình | Hiệu quả kiểm soát phía khách hàng |
| Tỷ lệ dữ liệu có vị trí và owner xác định | Khả năng quản trị dữ liệu |
| Tỷ lệ restore/failover test đạt mục tiêu | Khả năng phục hồi thực tế |
| Số subprocessor hoặc thay đổi dịch vụ chưa đánh giá | Khoảng trống quản trị thay đổi |
| Tỷ lệ dịch vụ có exit plan được kiểm thử | Mức sẵn sàng chuyển đổi |
| Tỷ lệ chi phí cloud vượt ngân sách | Rủi ro tài chính |
| Mức tập trung theo CSP/region/dịch vụ nền | Rủi ro ảnh hưởng đồng thời |

Mỗi KPI/KRI cần có định nghĩa, nguồn, owner, ngưỡng, chu kỳ và hành động khi vượt ngưỡng. Một chỉ số SLA đạt không đủ để kết luận rủi ro tổng thể thấp nếu vẫn còn vấn đề về dữ liệu, quyền truy cập hoặc exit.

## 22. Ví dụ thực hành: lựa chọn CSP cho nền tảng CRM

Một doanh nghiệp muốn chuyển CRM lên SaaS cloud để quản lý khách hàng, lịch sử tương tác và hoạt động bán hàng. CRM tích hợp với SSO, email, hệ thống thanh toán và data warehouse.

### Bước 1: Phân loại dịch vụ

CRM được xếp mức trọng yếu cao vì chứa dữ liệu khách hàng và hỗ trợ quy trình bán hàng. Dữ liệu gồm thông tin liên hệ, lịch sử giao dịch, ticket và ghi chú hỗ trợ. Doanh nghiệp xác định phạm vi pháp nhân, khu vực khách hàng, mục đích xử lý và yêu cầu lưu giữ.

### Bước 2: Xác định rủi ro vốn có

- Tài khoản hỗ trợ của CSP có thể truy cập dữ liệu tenant.
- Cấu hình chia sẻ sai có thể làm lộ hồ sơ khách hàng.
- SSO hoặc API token bị chiếm quyền có thể cho phép truy cập diện rộng.
- CRM gián đoạn có thể làm đội bán hàng và hỗ trợ không truy cập được lịch sử.
- Dữ liệu xuất ra có thể thiếu quan hệ hoặc metadata khi chuyển đổi.
- Subprocessor có thể xử lý dữ liệu ở khu vực khác.

### Bước 3: Due diligence

Doanh nghiệp xem xét báo cáo SOC 2 Type II, phạm vi chứng nhận ISO, chính sách IAM, quy trình incident response, danh sách subprocessor, vị trí dữ liệu, khả năng export và kết quả restore. Nhóm phát hiện báo cáo assurance không bao phủ một dịch vụ phân tích bổ sung mà CRM sử dụng; nhà cung cấp được yêu cầu cung cấp thông tin riêng và giải thích phạm vi.

### Bước 4: Shared responsibility

CSP chịu trách nhiệm vận hành ứng dụng SaaS và hạ tầng nền theo hợp đồng. Doanh nghiệp chịu trách nhiệm cấu hình tenant, SSO, MFA, role, quyền export, tích hợp API, phân loại dữ liệu và giám sát người dùng.

### Bước 5: Điều khoản và kiểm soát

Hợp đồng xác định vị trí xử lý, thời hạn thông báo sự cố, hỗ trợ quyền chủ thể dữ liệu, thông báo subprocessor, SLA, export format, thời hạn hỗ trợ exit và xác nhận xóa. Trước khi go-live, doanh nghiệp kiểm thử SSO, quyền, audit log, chia sẻ dữ liệu, export và restore theo phạm vi dịch vụ.

### Bước 6: Giám sát

Vendor owner theo dõi SLA, assurance report, thay đổi subprocessor, sự cố và chi phí. Security giám sát cấu hình và quyền; Privacy theo dõi nghĩa vụ dữ liệu; business owner đánh giá mức đáp ứng nghiệp vụ. Các ngoại lệ được ghi vào risk register và chuyển cấp theo appetite.

### Bước 7: Exit readiness

Doanh nghiệp thử xuất dữ liệu khách hàng và metadata, kiểm tra khả năng nhập vào môi trường khác, ước tính thời gian chuyển đổi, xác định phụ thuộc API và yêu cầu xác nhận xóa sau khi chấm dứt. Nếu dữ liệu không thể xuất đầy đủ hoặc chi phí exit quá cao, đây là rủi ro cần được phê duyệt trước khi ký hoặc gia hạn.

## 23. Mẫu hồ sơ đánh giá rủi ro CSP

Một hồ sơ vendor risk có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Vendor ID/name | Mã và tên CSP |
| Contracting entity | Pháp nhân ký hợp đồng |
| Service/product | Dịch vụ cloud cụ thể |
| Service model | IaaS, PaaS hoặc SaaS |
| Deployment model | Public, private, hybrid hoặc multi-cloud |
| Business owner | Chủ sở hữu nghiệp vụ |
| Vendor owner | Đầu mối nội bộ quản lý CSP |
| Criticality | Mức độ trọng yếu |
| Data classification | Loại và mức nhạy cảm dữ liệu |
| Data location/flows | Vị trí lưu, xử lý, backup và chuyển dữ liệu |
| Subprocessors | Bên phụ và dịch vụ liên quan |
| Shared responsibility | Ma trận trách nhiệm CSP/khách hàng |
| Inherent risk | Rủi ro vốn có và kịch bản |
| Due diligence | Hồ sơ, kết quả và ngoại lệ thẩm định |
| Assurance reports | SOC/ISO/assessment, scope, period và findings |
| Contract/SLA | Điều khoản, cam kết và quyền kiểm toán |
| Customer controls | IAM, encryption, logging, configuration, backup |
| BCP/DR | RTO, RPO, restore và failover evidence |
| Concentration/lock-in | Phụ thuộc, chi phí và thời gian thoát |
| Residual risk | Mức rủi ro sau kiểm soát |
| Treatment/acceptance | Hành động, owner, phê duyệt và hạn |
| Monitoring | KPI/KRI, trigger và lịch review |
| Exit plan | Export, migration, deletion và access revocation |

Hồ sơ cần liên kết đến hợp đồng, báo cáo assurance, kiến trúc, data map, risk register và bằng chứng kiểm soát. Không nên lưu bí mật truy cập hoặc dữ liệu nhạy cảm không cần thiết trong hồ sơ vendor risk.

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Cho rằng CSP chịu trách nhiệm bảo mật toàn bộ | Bỏ trống kiểm soát tenant, dữ liệu và danh tính | Lập shared responsibility matrix theo từng dịch vụ |
| Chỉ kiểm tra chứng chỉ | Bỏ qua scope, kỳ, ngoại lệ và CUEC | Đọc báo cáo và đối chiếu dịch vụ đang dùng |
| Dùng SLA làm bằng chứng duy nhất về resilience | Không chứng minh được phục hồi đầu cuối | Kiểm thử backup, restore và failover |
| Không xác định subprocessor | Bỏ sót bên xử lý và luồng dữ liệu | Duy trì inventory và theo dõi thay đổi |
| Coi region là toàn bộ vị trí dữ liệu | Bỏ sót backup, log và hỗ trợ từ xa | Lập data flow và kiểm tra các bản sao |
| Không quản lý cấu hình tenant | Tạo quyền quá rộng hoặc storage công khai | Baseline, monitoring và change control |
| Giả định multi-cloud loại bỏ concentration | Phụ thuộc chung vẫn còn ở IAM, network hoặc phần mềm | Phân tích common-cause và dependency |
| Không kiểm thử export/exit | Phát hiện lock-in khi đã cần rời dịch vụ | Kiểm thử portability trước khi ký và định kỳ |
| Không xem xét chi phí egress và hỗ trợ | Ước tính exit sai lệch | Mô hình hóa chi phí toàn vòng đời |
| Đánh giá CSP chỉ một lần | Bỏ lỡ thay đổi và sự cố mới | Continuous monitoring và trigger reassessment |
| Không có owner nội bộ | Vấn đề bị bỏ trống giữa các nhóm | Chỉ định vendor owner và risk owner |
| Coi service credit là biện pháp khắc phục đầy đủ | Không xử lý thiệt hại nghiệp vụ và rủi ro còn lại | Đánh giá remedy, continuity và treatment tổng thể |

## Tự kiểm tra

Trước khi phê duyệt sử dụng hoặc gia hạn một dịch vụ cloud, hãy tự hỏi:

- Dịch vụ hỗ trợ mục tiêu nghiệp vụ nào và mức độ trọng yếu ra sao?
- Mô hình IaaS/PaaS/SaaS và deployment model đã được xác định chưa?
- Dữ liệu, vị trí, luồng chuyển và subprocessor đã rõ chưa?
- Shared responsibility matrix có chỉ rõ owner và bằng chứng không?
- Due diligence có bao phủ bảo mật, privacy, availability, tài chính và hỗ trợ không?
- Báo cáo SOC/ISO có đúng pháp nhân, dịch vụ, kỳ và phạm vi không?
- CUEC, carve-out và finding có được đánh giá không?
- Hợp đồng có điều khoản về sự cố, dữ liệu, SLA, audit, subprocessor và exit không?
- Kiểm soát tenant, IAM, encryption, logging và cấu hình đã được kiểm thử chưa?
- Backup, restore, failover có đáp ứng RTO/RPO và được kiểm chứng không?
- Rủi ro tập trung và lock-in đã được đánh giá chưa?
- Residual risk có nằm trong appetite và được phê duyệt đúng thẩm quyền không?
- Có owner, KPI/KRI, trigger đánh giá lại và exit plan không?

Nếu câu trả lời còn thiếu, cần ghi nhận khoảng trống, owner và điều kiện hoàn tất. Không nên đưa dịch vụ vào production hoặc gia hạn quan trọng khi chưa hiểu các rủi ro trọng yếu và trách nhiệm của tổ chức.

## Kết luận

Rủi ro nhà cung cấp cloud phát sinh từ sự phụ thuộc vào dịch vụ bên ngoài, mô hình trách nhiệm chia sẻ, dữ liệu phân tán, môi trường nhiều khách hàng, chuỗi cung ứng và khả năng chuyển đổi. Đánh giá CSP cần xem xét mức độ trọng yếu, rủi ro vốn có, năng lực bảo mật và vận hành, báo cáo assurance, hợp đồng, SLA, vị trí dữ liệu, subprocessor, resilience, concentration và lock-in.

Quản trị hiệu quả phải tiếp tục sau khi ký hợp đồng: tổ chức cần cấu hình và giám sát phần trách nhiệm của mình, theo dõi thay đổi và sự cố, kiểm thử phục hồi, cập nhật residual risk và duy trì khả năng thoát. Khi vendor owner, risk owner và các nhóm Security, Privacy, Architecture, Procurement, Legal và Operations phối hợp theo trách nhiệm rõ ràng, tổ chức có thể sử dụng lợi ích cloud mà vẫn duy trì khả năng kiểm soát và giải trình.
