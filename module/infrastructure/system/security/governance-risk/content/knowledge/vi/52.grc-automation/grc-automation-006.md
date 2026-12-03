# Exception workflow

Trong quản trị rủi ro và tuân thủ, một đơn vị có thể cần tạm thời thực hiện khác với yêu cầu kiểm soát đã ban hành. Ví dụ, ứng dụng cũ chưa hỗ trợ MFA, một hệ thống chưa thể vá lỗi trong cửa sổ bảo trì gần nhất hoặc nhà cung cấp chưa hoàn thành một kiểm soát theo hợp đồng. Nếu các trường hợp này được xử lý qua email rời rạc, phê duyệt miệng hoặc bảng tính cá nhân, tổ chức khó xác định ngoại lệ nào đang có hiệu lực, ai chịu trách nhiệm, rủi ro còn lại là gì và khi nào cần kết thúc.

**Exception workflow (quy trình xử lý ngoại lệ)** là luồng công việc có trạng thái, vai trò, điều kiện và dấu vết rõ ràng để tiếp nhận, đánh giá, phê duyệt, triển khai biện pháp bù đắp, giám sát, gia hạn, thu hồi và đóng một ngoại lệ. Trong nền tảng GRC, workflow có thể tự động phân công, kiểm tra trường bắt buộc, định tuyến phê duyệt, nhắc hạn, ghi nhận bằng chứng và kích hoạt leo thang theo quy tắc đã được tổ chức phê duyệt.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Exception workflow kết nối các quyết định ngoại lệ với risk register, kiểm soát, owner và bằng chứng. Tự động hóa giúp quy trình nhất quán và có thể truy xuất, nhưng quyết định chấp nhận rủi ro vẫn phải thuộc đúng người có thẩm quyền và dựa trên đánh giá thực chất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích exception workflow và vai trò của nó trong quản trị rủi ro, tuân thủ và GRC automation.
- Phân biệt yêu cầu ngoại lệ trước với sai lệch đã xảy ra, thất bại kiểm soát và phát hiện cần khắc phục.
- Mô hình hóa vòng đời, trạng thái, cổng kiểm soát và điều kiện chuyển trạng thái.
- Xác định dữ liệu đầu vào, vai trò, trách nhiệm và quy tắc phân luồng phê duyệt.
- Thiết kế các bước đánh giá rủi ro, kiểm soát bù đắp, thời hạn và kế hoạch khắc phục.
- Thiết lập SLA, thông báo, nhắc hạn và escalation phù hợp với mức độ rủi ro.
- Tự động hóa các bước lặp lại nhưng vẫn bảo đảm kiểm soát quyền, phân tách nhiệm vụ và phê duyệt của con người.
- Liên kết workflow với risk register, control library, asset inventory, ticketing và kho bằng chứng.
- Theo dõi audit trail, KPI và chất lượng quy trình để cải tiến liên tục.

## 1. Exception workflow là gì?

Exception workflow là một quy trình được định nghĩa trước để quản lý một trường hợp ngoại lệ từ khi phát sinh nhu cầu đến khi kết thúc. Quy trình xác định ai có thể gửi yêu cầu, thông tin nào phải có, ai đánh giá rủi ro, cấp nào có quyền phê duyệt, điều kiện nào phải được đáp ứng trước khi ngoại lệ có hiệu lực và cách theo dõi trong suốt thời gian ngoại lệ tồn tại.

Ví dụ, một nhóm vận hành muốn duy trì một ứng dụng cũ chưa hỗ trợ MFA trong ba tháng. Workflow có thể yêu cầu nhóm khai báo ứng dụng, nhóm người dùng, loại dữ liệu, lý do kỹ thuật, thời gian cần ngoại lệ, phương án thay thế và kế hoạch nâng cấp. Sau đó, workflow chuyển hồ sơ đến system owner, risk owner, information security và approver theo ma trận thẩm quyền. Nếu được phê duyệt, ngoại lệ chỉ chuyển sang Active sau khi kiểm soát bù đắp được xác minh.

### Thành phần cơ bản

- **Trigger:** sự kiện khởi tạo quy trình, chẳng hạn người dùng gửi yêu cầu hoặc kiểm soát phát hiện sai lệch.
- **Request:** dữ liệu và lý do của trường hợp ngoại lệ.
- **Assessment:** đánh giá phạm vi, nguyên nhân, tác động và rủi ro.
- **Decision:** quyết định chấp thuận, từ chối, yêu cầu bổ sung hoặc chuyển cấp.
- **Conditions:** giới hạn và điều kiện cần duy trì trong thời hạn ngoại lệ.
- **Actions:** biện pháp bù đắp và kế hoạch khắc phục.
- **Monitoring:** theo dõi hiệu lực, thời hạn, thay đổi và sự cố.
- **Closure:** đóng, gia hạn, thu hồi hoặc kết thúc theo điều kiện.
- **Audit trail:** lịch sử thao tác, phê duyệt, dữ liệu và bằng chứng.

### Workflow là cách thực thi chính sách

Chính sách ngoại lệ xác định nguyên tắc và thẩm quyền. Workflow chuyển các nguyên tắc đó thành các bước có thể thực hiện, kiểm tra và đo lường. Nếu chính sách yêu cầu phê duyệt độc lập, workflow phải định tuyến đến đúng người và ngăn người yêu cầu tự phê duyệt. Nếu chính sách yêu cầu giới hạn thời hạn, workflow phải có ngày hết hạn và cơ chế nhắc hoặc leo thang.

### Workflow không thay thế đánh giá chuyên môn

Một luồng tự động có thể kiểm tra trường dữ liệu, áp dụng quy tắc định tuyến và gửi nhắc hạn. Nó không thể tự xác định đầy đủ bối cảnh pháp lý, mức độ tác động hoặc tính phù hợp của kiểm soát bù đắp chỉ từ một biểu mẫu. Các kết luận chuyên môn và quyết định rủi ro cần có owner và người phê duyệt phù hợp.

## 2. Phân biệt ngoại lệ với các loại công việc khác

Trước khi tự động hóa, cần phân loại đúng trường hợp. Một workflow ngoại lệ không nên được dùng để hợp thức hóa mọi lỗi hoặc phát hiện.

| Loại trường hợp | Bản chất | Luồng xử lý phù hợp |
|---|---|---|
| Yêu cầu ngoại lệ trước | Biết trước không thể đáp ứng một yêu cầu trong phạm vi hoặc thời hạn xác định | Exception workflow, đánh giá trước khi cho phép lệch |
| Sai lệch đã xảy ra | Yêu cầu đã không được đáp ứng mà chưa có phê duyệt hợp lệ | Incident, issue hoặc non-compliance workflow; đánh giá tác động đã xảy ra |
| Thất bại kiểm soát | Kiểm soát được thực hiện nhưng không đạt mục tiêu | Control issue hoặc remediation workflow |
| Thiếu bằng chứng | Không chứng minh được kiểm soát đã thực hiện | Evidence remediation và xác minh; có thể phát sinh phát hiện |
| Chấp nhận rủi ro | Người có thẩm quyền quyết định giữ lại rủi ro còn lại | Risk acceptance workflow, có liên kết với risk record |
| Thay đổi kiểm soát | Thiết kế hoặc yêu cầu kiểm soát được thay đổi chính thức | Policy/control change workflow |
| Vấn đề kiểm toán | Auditor hoặc assurance ghi nhận phát hiện | Audit finding workflow, có thể liên kết ngoại lệ nếu cần cho giai đoạn chuyển tiếp |

### Ngoại lệ không phải là phát hiện

Một yêu cầu ngoại lệ được phê duyệt trước có thể là quyết định quản trị hợp lệ. Một sai lệch đã xảy ra mà không được phép cần được ghi nhận như vấn đề hoặc sự cố. Workflow cần giữ nguồn gốc và thời điểm để không biến một phát hiện hồi tố thành ngoại lệ được phê duyệt trước.

### Ngoại lệ và chấp nhận rủi ro có quan hệ nhưng khác nhau

Ngoại lệ cho phép một yêu cầu hoặc kiểm soát được áp dụng khác đi trong phạm vi và thời hạn cụ thể. Chấp nhận rủi ro là quyết định về việc giữ lại rủi ro còn lại. Một hồ sơ ngoại lệ có thể cần quyết định chấp nhận rủi ro, nhưng hai khái niệm cần được ghi nhận riêng để xác định đúng đối tượng và thẩm quyền.

### Không dùng workflow để miễn nghĩa vụ không thể miễn

Nếu yêu cầu xuất phát từ nghĩa vụ pháp lý, giấy phép hoặc điều khoản bắt buộc không cho phép miễn trừ, approver nội bộ không thể tự tạo quyền miễn bằng cách bấm Approve. Workflow cần có bước xác minh tính có thể ngoại lệ và chuyển legal/compliance khi chưa rõ.

## 3. Nguyên tắc thiết kế workflow

### Rõ ràng về đầu vào và kết quả

Người gửi cần biết thông tin nào phải cung cấp, vì sao cần thông tin đó và điều gì xảy ra sau khi gửi. Mỗi trạng thái cần có ý nghĩa và điều kiện chuyển tiếp rõ ràng.

### Dựa trên rủi ro

Mức độ đánh giá, số cấp phê duyệt, thời hạn xử lý và tần suất giám sát cần tương xứng với tác động, mức phơi nhiễm và trọng yếu của tài sản. Không nên định tuyến mọi ngoại lệ qua cùng một chuỗi phê duyệt dài.

### Phân tách nhiệm vụ

Người yêu cầu, người đánh giá, người phê duyệt và người xác minh điều kiện có thể là các vai trò khác nhau. Workflow cần kiểm tra xung đột và không cho một người tự hoàn thành toàn bộ bước quan trọng nếu chính sách yêu cầu độc lập.

### Có thể truy xuất

Mọi thay đổi trạng thái, quyết định, bình luận, tệp đính kèm, thời điểm và người thực hiện cần được ghi lại. Lịch sử phải cho phép tái dựng vì sao ngoại lệ được chấp thuận, gia hạn hoặc thu hồi.

### Có giới hạn thời gian và phạm vi

Ngoại lệ cần gắn với tài sản, người dùng, môi trường, kiểm soát và thời hạn cụ thể. Không nên có trạng thái Active vô thời hạn hoặc phạm vi mơ hồ.

### Có khả năng xử lý ngoại lệ của chính workflow

Workflow có thể bị lỗi tích hợp, thiếu approver, người nghỉ việc hoặc quá hạn. Cần có cơ chế chuyển giao, xử lý lỗi, thông báo và tuyến thủ công được kiểm soát để tránh hồ sơ bị mắc kẹt.

### Tự động hóa có kiểm soát

Tự động hóa các bước xác định và lặp lại như kiểm tra trường bắt buộc, gán người xử lý theo rule, nhắc hạn và đồng bộ trạng thái. Không tự động phê duyệt một rủi ro trọng yếu chỉ dựa vào điểm số hoặc giá trị trường do requester tự khai.

## 4. Mô hình vòng đời và trạng thái

Vòng đời cần phản ánh thực tế từ yêu cầu đến khi ngoại lệ kết thúc. Tên trạng thái có thể khác nhau giữa các nền tảng, nhưng ý nghĩa và điều kiện chuyển trạng thái phải nhất quán.

### Trạng thái gợi ý

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp điển hình |
|---|---|---|
| Draft | Đang soạn, chưa gửi | Requester hoàn tất thông tin và gửi |
| Submitted | Đã gửi vào hệ thống | Coordinator tiếp nhận và kiểm tra |
| Triage | Đang phân loại và xác minh ban đầu | Đủ thông tin để xác định loại luồng |
| Returned for information | Trả lại để bổ sung | Requester cung cấp dữ liệu còn thiếu |
| Under assessment | Đang đánh giá phạm vi và rủi ro | Owner hoàn tất đánh giá và đề xuất |
| Pending review | Chờ rà soát chuyên môn | Reviewer xác nhận hoặc yêu cầu sửa |
| Pending approval | Chờ người có thẩm quyền quyết định | Approver chấp thuận, từ chối hoặc chuyển cấp |
| Approved – pending conditions | Đã có quyết định chấp thuận nhưng điều kiện tiên quyết chưa hoàn tất | Xác minh điều kiện và bằng chứng |
| Active | Ngoại lệ đang có hiệu lực trong phạm vi và thời hạn được duyệt | Giám sát, rà soát, gia hạn hoặc kết thúc |
| Expiring | Sắp đến hạn, cần quyết định tiếp theo | Đóng, gia hạn hợp lệ hoặc hết hạn |
| Expired | Đã hết hạn, không còn quyền dựa vào phê duyệt cũ | Khôi phục tuân thủ, dừng hoạt động hoặc xử lý khẩn cấp |
| Revoked | Bị thu hồi trước hạn | Thực hiện biện pháp dừng hoặc khôi phục |
| Closed | Đã hoàn tất và có bằng chứng kết thúc | Lưu hồ sơ và báo cáo |
| Rejected | Yêu cầu bị từ chối | Thực hiện tuân thủ hoặc dừng hoạt động |
| Cancelled | Requester rút yêu cầu trước khi có hiệu lực | Ghi lý do và đóng theo quy trình |

### Sơ đồ luồng cơ bản

```mermaid
flowchart TD
    A[Draft request] --> B[Submit]
    B --> C[Triage and validation]
    C -->|Thiếu thông tin| D[Return for information]
    D --> B
    C -->|Đủ điều kiện đánh giá| E[Risk assessment]
    E --> F[Review and routing]
    F --> G{Decision}
    G -->|Reject| H[Rejected]
    G -->|More information| D
    G -->|Approve with conditions| I[Verify prerequisites]
    I -->|Not met| D
    I -->|Met| J[Active]
    J --> K[Monitor and review]
    K -->|Renewal request| E
    K -->|Revoke| L[Revoked]
    K -->|Expiry| M[Expired]
    K -->|Remediated| N[Verify closure]
    N --> O[Closed]
```

### Phân biệt Approved và Active

Approved có nghĩa người có thẩm quyền đã đồng ý trong các điều kiện được ghi nhận. Active có nghĩa các điều kiện tiên quyết để bắt đầu ngoại lệ đã được xác minh. Nếu cần triển khai gateway MFA trước khi cho phép ứng dụng cũ truy cập, ngoại lệ chỉ nên Active sau khi gateway được cấu hình và kiểm tra đúng phạm vi.

### Không tự động gia hạn khi hết hạn

Khi đến ngày hết hạn, workflow phải chuyển trạng thái và kích hoạt hành động theo chính sách. Không phản hồi, ticket chưa đóng hoặc approver bận không đồng nghĩa ngoại lệ được gia hạn. Gia hạn cần đánh giá cập nhật và quyết định mới.

## 5. Xác định trigger và phạm vi workflow

Workflow có thể được khởi tạo bởi người dùng, kết quả giám sát hoặc một quy trình khác. Trigger phải đủ rõ để tránh tạo hồ sơ sai loại hoặc thiếu thông tin.

### Trigger từ requester

Người dùng chọn loại yêu cầu và điền biểu mẫu. Cần phân biệt yêu cầu ngoại lệ trước với báo cáo sai lệch đã xảy ra. Biểu mẫu nên hướng dẫn người dùng chọn đúng luồng.

### Trigger từ kiểm soát hoặc hệ thống giám sát

Một công cụ có thể phát hiện cấu hình không đáp ứng baseline hoặc tài khoản chưa được rà soát. Sự kiện này thường tạo finding hoặc issue. Nếu đơn vị muốn tiếp tục hoạt động trong khi khắc phục, có thể mở thêm yêu cầu ngoại lệ liên kết với finding gốc.

### Trigger từ quản lý thay đổi

Một thay đổi kiến trúc hoặc phát hành có thể tạo nhu cầu ngoại lệ tạm thời. Workflow có thể nhận Change ID và kiểm tra xem rủi ro, phê duyệt và thời hạn có được liên kết đầy đủ không.

### Trigger từ hợp đồng hoặc nhà cung cấp

Nhà cung cấp có thể yêu cầu thay đổi cách thực hiện kiểm soát hoặc thông báo không thể đáp ứng một nghĩa vụ. Workflow cần xác định điều khoản, quyền phê duyệt, tác động và phạm vi dịch vụ.

### Xác định đơn vị quản lý ngoại lệ

Mỗi ngoại lệ cần một đối tượng quản lý chính như System ID, Asset ID, Control ID, Policy Requirement ID hoặc Supplier/Service ID. Một ngoại lệ có thể liên quan nhiều tài sản, nhưng cần chỉ định phạm vi và owner để tránh áp dụng rộng hơn quyết định.

## 6. Thiết kế biểu mẫu và dữ liệu đầu vào

Chất lượng quyết định phụ thuộc chất lượng dữ liệu đầu vào. Biểu mẫu nên thu thập đủ thông tin để đánh giá mà không yêu cầu người gửi nhập lại dữ liệu đã có trong hệ thống.

### Nhóm thông tin requester

- Request ID được hệ thống tạo tự động.
- Người gửi, đơn vị, quản lý và thông tin liên hệ.
- Ngày gửi, loại ngoại lệ và mức độ khẩn cấp.
- Người chịu trách nhiệm nghiệp vụ và người xác nhận yêu cầu.

### Nhóm thông tin yêu cầu

- Policy ID, Control ID hoặc Requirement ID bị ảnh hưởng.
- Mô tả yêu cầu chuẩn và phần cần áp dụng khác đi.
- Lý do, nguyên nhân kỹ thuật hoặc nghiệp vụ.
- Phạm vi hệ thống, tài sản, dữ liệu, môi trường, địa điểm và người dùng.
- Ngày bắt đầu mong muốn, thời hạn và ngày kết thúc đề xuất.
- Hoạt động được phép, hoạt động bị giới hạn và hoạt động bị cấm.
- Phương án tuân thủ thay thế đã xem xét và lý do chưa thể áp dụng.

### Nhóm thông tin rủi ro

- Risk statement: nguyên nhân, sự kiện và hậu quả.
- Khả năng xảy ra, tác động và mức rủi ro theo phương pháp tổ chức.
- Rủi ro vốn có và rủi ro còn lại hiện tại.
- Tài sản, dịch vụ, dữ liệu và phụ thuộc liên quan.
- Sự cố, phát hiện hoặc ngoại lệ tương tự.
- Giả định, nguồn dữ liệu và mức độ không chắc chắn.

### Nhóm biện pháp và kế hoạch

- Compensating controls, owner và tần suất.
- Bằng chứng triển khai và tiêu chí xác minh.
- Remediation plan, action owner, mốc và hạn hoàn thành.
- Trigger rà soát sớm, điều kiện dừng và kế hoạch khôi phục tuân thủ.
- Rủi ro còn lại sau khi áp dụng kiểm soát bù đắp.

### Nhóm quyết định và giám sát

- Reviewer, approver và căn cứ thẩm quyền.
- Quyết định, lý do, điều kiện và phạm vi được duyệt.
- Ngày hiệu lực, ngày hết hạn và ngày rà soát tiếp theo.
- SLA, tần suất kiểm tra và kênh thông báo.
- Lịch sử gia hạn, thu hồi, đóng và bằng chứng.

### Tái sử dụng dữ liệu từ hệ thống nguồn

Nếu GRC đã có danh mục tài sản, hệ thống, kiểm soát, owner và risk register, biểu mẫu nên cho phép chọn các bản ghi hiện có. Dữ liệu tham chiếu cần được chụp hoặc lưu phiên bản tại thời điểm quyết định để có thể hiểu phạm vi lịch sử nếu bản ghi nguồn thay đổi sau này.

### Kiểm tra chất lượng đầu vào

Workflow có thể kiểm tra trường bắt buộc, định dạng ngày, mã định danh, owner còn hoạt động và ngày hết hạn lớn hơn ngày bắt đầu. Kiểm tra định dạng không chứng minh nội dung đúng; người đánh giá vẫn cần xác minh lý do, phạm vi và bằng chứng.

## 7. Đánh giá rủi ro trong workflow

Không nên định tuyến phê duyệt chỉ dựa vào loại kiểm soát hoặc mức độ khẩn cấp. Workflow cần có bước đánh giá rủi ro và điều kiện để chuyển cấp.

### Xây dựng risk statement

Mô tả nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Ví dụ: “Do ứng dụng chưa hỗ trợ MFA, thông tin xác thực bị lộ có thể được dùng để truy cập trái phép dữ liệu khách hàng.” Mô tả này cụ thể hơn một trường ghi “MFA chưa có”.

### Đánh giá khả năng và tác động

Khả năng xem xét mức phơi nhiễm, mức đặc quyền, khả năng khai thác, lịch sử sự cố, thời gian ngoại lệ và năng lực phát hiện. Tác động xem xét bí mật, toàn vẹn, sẵn sàng, khách hàng, vận hành, tài chính, pháp lý và uy tín.

### Phân biệt rủi ro vốn có và còn lại

Rủi ro vốn có phản ánh kịch bản trước khi tính đến kiểm soát liên quan. Rủi ro còn lại hiện tại phản ánh các kiểm soát đã triển khai và được xác minh. Rủi ro dự kiến sau hành động cần được ghi riêng, không dùng thay cho tình trạng hiện tại.

### Đánh giá biện pháp bù đắp

Xem xét mức liên quan, phạm vi bao phủ, hiệu lực, tính độc lập, khả năng vận hành, bằng chứng và tác động phụ. Một biện pháp mới chỉ đề xuất chưa thể được tính như kiểm soát đang hoạt động.

### Xử lý trường hợp vượt ngưỡng

Nếu rủi ro còn lại vượt khẩu vị, workflow cần định tuyến lên cấp có thẩm quyền cao hơn hoặc yêu cầu giảm phạm vi, bổ sung kiểm soát, từ chối hoặc dừng hoạt động. Không nên tự động hạ mức rủi ro để workflow đi tiếp.

### Không để máy tự quyết định ngoại lệ trọng yếu

Rule engine có thể tính điểm theo mô hình đã phê duyệt và đề xuất tuyến xử lý. Nhưng các giả định, chất lượng dữ liệu và ngữ cảnh cần được xem xét. Với rủi ro cao, dữ liệu nhạy cảm, nghĩa vụ bắt buộc hoặc dịch vụ trọng yếu, cần người có thẩm quyền xem xét rõ ràng.

## 8. Vai trò và phân tách nhiệm vụ

Workflow cần thể hiện ai chịu trách nhiệm ở từng bước và tránh tình trạng một người gửi, đánh giá, phê duyệt và tự xác minh cùng một ngoại lệ khi chính sách yêu cầu độc lập.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Gửi yêu cầu, cung cấp lý do và thông tin phạm vi |
| Request owner | Điều phối hồ sơ và bảo đảm thông tin được hoàn tất |
| System / Asset owner | Xác nhận tài sản, hệ thống, phụ thuộc và phạm vi vận hành |
| Control owner | Giải thích mục tiêu, thiết kế và yêu cầu của kiểm soát |
| Risk owner | Đánh giá và quản lý kịch bản rủi ro, theo dõi rủi ro còn lại |
| Security / GRC reviewer | Rà soát phương pháp, kiểm soát bù đắp và tính đầy đủ của hồ sơ |
| Legal / Compliance / Privacy | Xác minh nghĩa vụ, điều kiện không thể miễn và tác động liên quan |
| Action owner | Thực hiện kiểm soát bù đắp và kế hoạch khắc phục |
| Approver | Chấp thuận, từ chối hoặc đặt điều kiện theo thẩm quyền |
| Evidence verifier | Xác minh điều kiện tiên quyết và bằng chứng triển khai |
| Workflow administrator | Duy trì cấu hình, quyền, rule và tích hợp; không tự có quyền quyết định rủi ro |
| Internal audit / Assurance | Đánh giá độc lập theo nhiệm vụ, không sở hữu quy trình mà họ sẽ kiểm tra |

### Phân biệt role với user account

Không nên gán quyền phê duyệt trực tiếp vào một tài khoản cá nhân trong cấu hình lâu dài nếu vai trò có thể thay đổi. Nên dùng nhóm hoặc vai trò được quản lý qua danh mục nhân sự, nhưng vẫn ghi nhận danh tính người thực hiện tại thời điểm quyết định.

### Xử lý người phê duyệt vắng mặt

Workflow cần có người thay thế theo ủy quyền hợp lệ. Không nên tự động chuyển quyền phê duyệt cho bất kỳ quản lý nào chỉ vì approver chính không phản hồi. Việc thay thế cần có hiệu lực, phạm vi và thời hạn được xác định.

### RACI minh họa

| Hoạt động | Requester | Risk owner | Control owner | GRC / Legal | Approver |
|---|---|---|---|---|---|
| Gửi yêu cầu | R | I | C | I | I |
| Xác minh phạm vi | C | A | R | C | I |
| Đánh giá rủi ro | C | A/R | C | C | I |
| Đánh giá kiểm soát bù đắp | I | A | R | R/C | I |
| Xác minh nghĩa vụ | I | C | C | A/R | I |
| Quyết định ngoại lệ | I | R/C | C | C | A |
| Triển khai hành động | I | A | C | C | I |
| Xác minh điều kiện Active | I | C | R | A/R hoặc người được giao | I |
| Theo dõi và đóng | I | A/R | R | C | I |

RACI chỉ là ví dụ. Tổ chức cần điều chỉnh theo ma trận ủy quyền và quy định phân tách nhiệm vụ của mình.

## 9. Thiết kế routing và ma trận phê duyệt

Routing xác định hồ sơ sẽ đi đến ai, theo thứ tự nào và điều kiện nào làm thay đổi tuyến. Ma trận phê duyệt phải phản ánh thẩm quyền thực tế.

### Các thuộc tính định tuyến

- Mức rủi ro còn lại.
- Mức trọng yếu của hệ thống hoặc dịch vụ.
- Loại dữ liệu và phạm vi người dùng.
- Loại yêu cầu hoặc kiểm soát bị lệch.
- Nghĩa vụ pháp lý, hợp đồng hoặc giấy phép liên quan.
- Phạm vi nhiều pháp nhân hoặc đơn vị.
- Thời hạn và mức độ khẩn cấp.
- Tình trạng ngoại lệ tương tự hoặc gia hạn lặp lại.

### Ví dụ định tuyến theo mức rủi ro

| Điều kiện minh họa | Tuyến rà soát / phê duyệt có thể áp dụng |
|---|---|
| Rủi ro thấp, phạm vi nhỏ, không có nghĩa vụ bắt buộc | System owner và risk owner theo ủy quyền |
| Rủi ro trung bình, có dữ liệu nội bộ hoặc tác động đơn vị | Risk owner, control owner và quản lý đơn vị |
| Rủi ro cao, dữ liệu nhạy cảm hoặc hệ thống trọng yếu | Security/GRC, legal/compliance khi cần và cấp lãnh đạo được ủy quyền |
| Rủi ro vượt khẩu vị hoặc ảnh hưởng nhiều đơn vị | Risk committee hoặc cấp điều hành theo chính sách |
| Có dấu hiệu nghĩa vụ không thể miễn | Chặn quyết định ngoại lệ cho đến khi legal/compliance xác minh |

Đây là cấu trúc minh họa, không phải ma trận quyền phê duyệt áp dụng chung. Workflow phải dùng ma trận được tổ chức phê duyệt và cập nhật khi thẩm quyền thay đổi.

### Routing tuần tự và song song

Rà soát kỹ thuật, pháp lý và quyền riêng tư có thể diễn ra song song nếu không phụ thuộc lẫn nhau. Quyết định cuối cùng chỉ diễn ra khi tất cả ý kiến bắt buộc đã hoàn tất. Nếu một ý kiến là điều kiện chặn, workflow phải giữ hồ sơ ở trạng thái Pending review.

### Quy tắc xử lý bất đồng

Nếu risk owner đề xuất chấp thuận nhưng legal xác định yêu cầu không thể miễn, workflow phải chặn phê duyệt và chuyển cấp làm rõ. Nếu các reviewer bất đồng về mức rủi ro, cần ghi nhận lập luận, bằng chứng và người quyết định theo thẩm quyền; không lấy ý kiến đa số thay cho ma trận quyền.

### Không định tuyến vòng lặp

Khi nhiều vai trò cùng được gán hoặc có quan hệ quản lý chéo, cấu hình cần tránh gửi cùng một bước cho người đã yêu cầu hoặc người không có quyền. Cần kiểm thử các trường hợp thay thế, ủy quyền và người dùng rời tổ chức.

## 10. Cổng kiểm soát và điều kiện chuyển trạng thái

Một workflow tốt không chỉ có các bước, mà còn xác định điều kiện bắt buộc trước khi chuyển sang bước tiếp theo.

### Gate 1: Intake completeness

Yêu cầu cần có nguồn yêu cầu, phạm vi, owner, lý do, thời hạn và liên kết đến kiểm soát hoặc tài sản. Nếu thiếu trường trọng yếu, workflow trả lại và nêu rõ nội dung cần bổ sung.

### Gate 2: Applicability and eligibility

Xác minh yêu cầu có thể được xem xét ngoại lệ không. Nếu liên quan nghĩa vụ không thể miễn hoặc có điều kiện hợp đồng chưa được làm rõ, chuyển legal/compliance trước khi định tuyến phê duyệt.

### Gate 3: Risk assessment

Hồ sơ cần có risk statement, tác động, khả năng, rủi ro còn lại, giả định và owner. Các trường điểm số tự động phải có phương pháp, phiên bản và nguồn dữ liệu.

### Gate 4: Compensating control readiness

Kiểm soát bù đắp cần có mô tả, owner, phạm vi, tần suất, tiêu chí và bằng chứng. Nếu là điều kiện tiên quyết, cần xác minh triển khai trước khi Active.

### Gate 5: Approval authority

Approver cần có thẩm quyền phù hợp, không có xung đột không được xử lý và nhận đủ thông tin về rủi ro cùng điều kiện. Workflow cần ghi quyết định và lý do.

### Gate 6: Activation

Chỉ chuyển Active khi phạm vi, ngày hiệu lực, ngày hết hạn, biện pháp bù đắp và điều kiện đã được xác minh. Nếu có điều kiện chưa hoàn thành, giữ ở trạng thái Approved – pending conditions.

### Gate 7: Periodic review

Đến ngày rà soát, owner phải xác nhận phạm vi, rủi ro, hiệu lực kiểm soát và tiến độ khắc phục. Nếu không rà soát đúng hạn, kích hoạt nhắc và escalation.

### Gate 8: Closure or revocation

Đóng khi yêu cầu chuẩn đã được khôi phục hoặc hoạt động đã dừng và có bằng chứng. Thu hồi nếu điều kiện thất bại, phạm vi bị sử dụng sai hoặc rủi ro vượt ngưỡng.

## 11. Thông báo, SLA và escalation

Workflow cần định nghĩa thời hạn cho cả xử lý yêu cầu và giám sát ngoại lệ đã Active.

### Các loại SLA

- Thời gian xác nhận đã nhận yêu cầu.
- Thời gian triage và xác định owner.
- Thời gian hoàn thành đánh giá chuyên môn.
- Thời gian approver phản hồi.
- Thời gian triển khai điều kiện tiên quyết.
- Thời gian xử lý yêu cầu gia hạn.
- Thời gian phản hồi khi có sự cố hoặc kiểm soát bù đắp thất bại.

SLA cần phân theo mức rủi ro và loại yêu cầu. Một yêu cầu liên quan hệ thống trọng yếu có thể cần xử lý nhanh hơn một yêu cầu có phạm vi thử nghiệm hạn chế.

### Nhắc hạn theo mốc

Workflow có thể nhắc trước ngày đến hạn, chẳng hạn trước 30, 14 và 7 ngày tùy chu kỳ. Nội dung nhắc cần nêu Exception ID, owner, hạn, trạng thái, hành động còn mở và đường dẫn đến hồ sơ.

### Escalation khi quá hạn

Nếu owner không phản hồi, workflow có thể nhắc lại, chuyển đến quản lý hoặc báo coordinator theo ma trận. Nếu ngoại lệ đã hết hạn, không chỉ gửi email nhắc; cần kích hoạt trạng thái Expired và hành động theo chính sách.

### Escalation theo sự kiện

Không chờ SLA định kỳ nếu xảy ra sự kiện nghiêm trọng như lỗ hổng có khả năng khai thác, sự cố dữ liệu, kiểm soát bù đắp thất bại, thay đổi phạm vi hoặc phát hiện nghĩa vụ bắt buộc mới. Workflow cần có trigger và tuyến xử lý khẩn cấp.

### Tránh cảnh báo quá nhiều

Thông báo lặp lại không phân biệt mức độ có thể khiến người dùng bỏ qua cảnh báo. Cần gom thông báo theo owner, ưu tiên sự kiện trọng yếu, giới hạn thông báo trùng và theo dõi việc xác nhận nhận thông tin.

## 12. Gia hạn, thu hồi và đóng ngoại lệ

Quy trình phải quản lý cả các bước cuối vòng đời, không chỉ khâu phê duyệt ban đầu.

### Workflow gia hạn

Yêu cầu gia hạn nên khởi tạo trước ngày hết hạn đủ lâu để đánh giá lại. Hồ sơ cần giải thích lý do chưa khắc phục, tiến độ, rủi ro cập nhật, hiệu lực kiểm soát bù đắp, thời hạn mới và kế hoạch kết thúc. Gia hạn cần routing và phê duyệt mới.

### Giới hạn số lần gia hạn

Tổ chức có thể đặt ngưỡng số lần hoặc tổng thời gian gia hạn cho từng loại ngoại lệ. Khi vượt ngưỡng, workflow chuyển cấp bắt buộc để xem xét đầu tư, thay thế hệ thống hoặc chấm dứt hoạt động. Ngưỡng phải được quy định trong chính sách và có thể thay đổi theo mức độ rủi ro.

### Thu hồi

Thu hồi có thể được kích hoạt khi biện pháp bù đắp thất bại, xảy ra sự cố, phạm vi bị mở rộng trái phép, điều kiện phê duyệt không còn đúng hoặc rủi ro vượt giới hạn. Workflow cần ghi lý do, người quyết định, hành động dừng và bằng chứng thực hiện.

### Đóng

Đóng ngoại lệ khi kiểm soát chuẩn đã được khôi phục và xác minh, hoạt động đã ngừng hoặc phương án thay thế được triển khai hợp lệ. Cần lưu bằng chứng, đánh giá rủi ro còn lại và người xác nhận. Trạng thái Closed không nên được gán chỉ vì ticket kỹ thuật đã hoàn tất.

### Xử lý hết hạn không có quyết định

Nếu ngoại lệ hết hạn mà chưa có quyết định gia hạn hợp lệ, hệ thống phải chuyển sang Expired và thông báo cho owner cùng cấp quản lý. Tổ chức cần thực hiện biện pháp theo chính sách như dừng hoạt động, khôi phục tuân thủ hoặc xử lý khẩn cấp được phê duyệt đúng thẩm quyền. Không mặc định tiếp tục sử dụng.

## 13. Tự động hóa các bước trong GRC platform

Nền tảng GRC có thể hỗ trợ workflow thông qua biểu mẫu, rule engine, hàng đợi công việc, thông báo, tích hợp và báo cáo. Thiết kế cần dựa trên quy trình đã được phê duyệt, không để công cụ tự tạo chính sách.

### Form automation

- Hiển thị trường theo loại ngoại lệ được chọn.
- Tự điền tên hệ thống, owner và kiểm soát từ danh mục chuẩn.
- Kiểm tra trường bắt buộc và định dạng.
- Yêu cầu bằng chứng tương ứng với loại yêu cầu.
- Cảnh báo khi có ngoại lệ đang Active trên cùng tài sản hoặc kiểm soát.

### Rule engine

Rule engine có thể phân loại sơ bộ theo loại tài sản, mức rủi ro, dữ liệu, phạm vi và mức trọng yếu. Quy tắc cần có owner, phiên bản, ngày hiệu lực, kiểm thử và quy trình thay đổi. Nếu dữ liệu đầu vào không đầy đủ, workflow cần đưa vào hàng đợi kiểm tra thay vì tự giả định.

### Task routing

Tự động gán việc cho role hoặc nhóm theo ma trận. Cần kiểm tra người nhận còn hiệu lực, có quyền phù hợp và không trùng với requester khi cần phân tách. Nếu không tìm thấy approver hợp lệ, hồ sơ cần báo lỗi và chuyển coordinator.

### Timer và scheduler

Bộ lập lịch có thể tính ngày nhắc, ngày rà soát và ngày hết hạn. Cần xác định múi giờ, ngày nghỉ, thay đổi lịch và cách xử lý khi tác vụ scheduler thất bại. Trạng thái hết hạn phải dựa trên thời gian được lưu và chính sách, không chỉ dựa vào việc email đã gửi thành công.

### Notification

Thông báo có thể được gửi qua email, ứng dụng hoặc hệ thống ticket. Nội dung nên tối thiểu hóa thông tin nhạy cảm và dẫn đến trang hồ sơ có kiểm soát quyền. Không gửi toàn bộ đánh giá rủi ro hoặc dữ liệu nhạy cảm trong tiêu đề hoặc nội dung email.

### Document generation

Workflow có thể tạo bản tóm tắt quyết định hoặc hồ sơ PDF từ dữ liệu đã xác minh. Tài liệu phải thể hiện phiên bản, ngày tạo, người phê duyệt và nguồn dữ liệu. Không nên tạo tài liệu tự động có ngôn ngữ khiến người nhận hiểu rằng rủi ro đã được loại bỏ.

### Dashboard

Dashboard có thể tổng hợp ngoại lệ theo trạng thái, mức rủi ro, hệ thống, owner, ngày hết hạn, số lần gia hạn và hành động quá hạn. Dữ liệu phải phân biệt ngoại lệ duy nhất với quan hệ của ngoại lệ đến nhiều hệ thống.

## 14. Quy tắc tự động hóa và kiểm soát an toàn

Tự động hóa làm tăng tốc độ xử lý nhưng cũng có thể khuếch đại lỗi cấu hình hoặc dữ liệu sai. Cần quản trị rule, quyền và thay đổi như một phần của hệ thống kiểm soát.

### Rule phải có owner và mục đích

Mỗi rule cần mô tả mục đích, điều kiện, hành động, người phê duyệt, ngày hiệu lực, phiên bản và cách kiểm thử. Không nên có rule quan trọng không ai chịu trách nhiệm.

### Kiểm thử trước khi triển khai

Kiểm thử trường hợp bình thường, biên, thiếu dữ liệu, xung đột, approver vắng mặt, hồ sơ nhiều hệ thống, gia hạn và hết hạn. Cần kiểm tra cả trường hợp rule không khớp để bảo đảm hồ sơ không bị bỏ rơi.

### Quản lý thay đổi cấu hình

Thay đổi ngưỡng, routing, mẫu thông báo hoặc điều kiện tự động phải qua quy trình change management. Ghi người thay đổi, lý do, phê duyệt, kiểm thử và kế hoạch quay lui.

### Phân tách quyền quản trị và quyền phê duyệt

Workflow administrator quản lý cấu hình nền tảng. Vai trò này không mặc nhiên được quyền phê duyệt ngoại lệ. Nếu một người có nhiều quyền, cần đánh giá xung đột và áp dụng kiểm soát bù đắp hoặc rà soát độc lập.

### Chống sửa đổi và xóa lịch sử

Audit trail cần bảo vệ khỏi sửa hoặc xóa trái phép. Nếu cần sửa dữ liệu sai, lưu giá trị trước, giá trị sau, người sửa, thời điểm và lý do. Không nên cho phép quản trị viên xóa lịch sử quyết định để làm sạch hồ sơ.

### Xử lý lỗi và workflow bị treo

Theo dõi tác vụ thất bại, thông báo không gửi được, tích hợp lỗi, bản ghi không có owner và trạng thái quá lâu. Có cơ chế retry có giới hạn, hàng đợi lỗi và xử lý thủ công có lưu dấu vết.

### Kiểm soát truy cập

Áp dụng quyền tối thiểu theo vai trò và phạm vi. Requester chỉ xem hồ sơ họ có quyền; approver xem dữ liệu cần để quyết định; evidence verifier truy cập bằng chứng; administrator chỉ quản lý cấu hình. Rà soát quyền định kỳ và thu hồi khi đổi vai trò hoặc nghỉ việc.

## 15. Tích hợp với hệ thống GRC và công cụ khác

Exception workflow thường không đứng riêng. Nó cần liên kết với các bản ghi và công cụ đang quản lý tài sản, rủi ro, kiểm soát, sự cố và thay đổi.

### Risk register

Liên kết Exception ID với Risk ID để xem kịch bản, mức rủi ro, risk owner và quyết định chấp nhận. Khi đánh giá ngoại lệ thay đổi, cần cập nhật rủi ro còn lại hoặc tạo quan hệ mới theo mô hình dữ liệu.

### Control library và policy management

Liên kết Control ID, Policy ID và phiên bản yêu cầu. Nếu chính sách thay đổi, cần xác định ngoại lệ đang Active có còn hợp lệ và có cần đánh giá lại không.

### Asset inventory và CMDB

Lấy System ID, Asset ID, môi trường, owner, mức trọng yếu và phụ thuộc. Dữ liệu tham chiếu cần ghi lại thời điểm hoặc phiên bản để hồ sơ quyết định có thể truy xuất sau này.

### ITSM và change management

Liên kết ticket triển khai biện pháp bù đắp, issue, incident và Change ID. Khi thay đổi làm phát sinh ngoại lệ, workflow cần giữ quan hệ giữa quyết định rủi ro và thay đổi kỹ thuật.

### IAM và directory

Đồng bộ người dùng, vai trò, quản lý, trạng thái nhân sự và nhóm phê duyệt. Cần kiểm tra độ trễ đồng bộ và xử lý tài khoản không còn hoạt động.

### Document / evidence repository

Lưu bằng chứng với quyền truy cập, phiên bản, phân loại và thời hạn lưu. Workflow nên tham chiếu ID hoặc đường dẫn có kiểm soát thay vì tạo nhiều bản sao không đồng bộ.

### SIEM, vulnerability management và monitoring

Sự kiện hoặc lỗ hổng có thể kích hoạt rà soát ngoại lệ. Không nên tự động thu hồi mọi ngoại lệ khi có cảnh báo chưa được xác minh; cần phân loại mức nghiêm trọng và tuyến xử lý phù hợp.

### API và đồng bộ trạng thái

Khi tích hợp, xác định hệ thống nào là nguồn chuẩn cho từng trường, quy tắc xử lý xung đột, thời điểm đồng bộ, quyền truy cập và nhật ký lỗi. Tránh để hai hệ thống cùng sửa một trường trạng thái mà không có quy tắc ưu tiên.

## 16. Audit trail và bằng chứng của workflow

Audit trail là hồ sơ có thể truy xuất về các hành động và quyết định trong workflow. Đây là nền tảng để chứng minh quy trình được thực hiện đúng và điều tra khi có tranh chấp.

### Sự kiện cần ghi nhận

- Tạo, gửi, sửa, trả lại hoặc hủy yêu cầu.
- Thay đổi phạm vi, tài sản, thời hạn hoặc risk rating.
- Gán, chuyển hoặc thay người xử lý.
- Thêm, xem xét hoặc thay thế bằng chứng.
- Bình luận, ý kiến chuyên môn và kết quả rà soát.
- Phê duyệt, từ chối, chuyển cấp và lý do quyết định.
- Xác minh điều kiện Active.
- Nhắc hạn, escalation, gia hạn, thu hồi và đóng.
- Thay đổi rule hoặc cấu hình ảnh hưởng đến workflow.

### Trường audit trail

Mỗi sự kiện nên ghi Exception ID, event type, actor, role, timestamp, giá trị trước/sau nếu có, lý do, nguồn, correlation ID và kết quả. Dữ liệu thời gian cần nhất quán và có thể đối chiếu.

### Bằng chứng quyết định

Lưu đánh giá rủi ro, ý kiến reviewer, căn cứ thẩm quyền, quyết định, điều kiện, ngày hiệu lực, ngày hết hạn và người phê duyệt. Nếu quyết định được đưa ra ngoài nền tảng trong tình huống khẩn cấp, cần có quy trình ghi nhận và xác minh sau đó theo chính sách.

### Bằng chứng kiểm soát bù đắp

Lưu cấu hình, nhật ký, kết quả kiểm tra, biên bản rà soát hoặc xác nhận triển khai. Bằng chứng cần chỉ rõ phạm vi và thời điểm, không chỉ có một tệp không rõ nguồn.

### Bảo vệ tính toàn vẹn

Giới hạn quyền sửa/xóa, ghi nhận thay đổi, sao lưu và bảo vệ log theo yêu cầu. Với hồ sơ quan trọng, có thể áp dụng lưu trữ chống sửa đổi hoặc cơ chế kiểm tra toàn vẹn theo chính sách.

### Lưu giữ và truy xuất

Thời hạn lưu cần dựa trên chính sách, hợp đồng và nghĩa vụ áp dụng. Cần có khả năng tìm theo Exception ID, Risk ID, Control ID, System ID, owner và thời gian. Không nên giữ dữ liệu vô thời hạn nếu không có căn cứ.

## 17. Quản lý ngoại lệ lặp lại và rủi ro tích lũy

Một ngoại lệ có thể riêng lẻ và có thời hạn, nhưng nhiều ngoại lệ trên cùng tài sản hoặc kiểm soát có thể tạo ra rủi ro tổng thể lớn hơn.

### Phát hiện ngoại lệ tương tự

Workflow có thể cảnh báo khi cùng System ID, Control ID, Supplier ID hoặc nguyên nhân đã có ngoại lệ. Cảnh báo cần giúp reviewer xem lịch sử và đánh giá quan hệ, không tự động kết luận yêu cầu mới phải bị từ chối.

### Theo dõi gia hạn lặp lại

Ghi số lần gia hạn, tổng thời gian, lý do, mốc khắc phục và owner. Nếu gia hạn vượt ngưỡng, tự động chuyển cấp hoặc yêu cầu phân tích nguyên nhân gốc.

### Phân tích theo hệ thống và kiểm soát

Dashboard có thể cho thấy một hệ thống có nhiều ngoại lệ về MFA, vá lỗi và rà soát quyền; hoặc nhiều hệ thống cùng có ngoại lệ đối với một nền tảng định danh. Đây là tín hiệu để xem xét rủi ro tích lũy và đầu tư giải pháp chung.

### Tránh đếm trùng

Một Exception ID có thể liên kết nhiều hệ thống. Báo cáo cấp tổ chức nên đếm một ngoại lệ duy nhất; báo cáo theo hệ thống có thể hiển thị các quan hệ liên quan. Cần phân biệt số ngoại lệ, số quan hệ và số risk record để không cộng lặp.

### Tạo hành động cải tiến có tính hệ thống

Nếu nhiều ngoại lệ cùng xuất phát từ một nền tảng cũ hoặc thiếu năng lực, GRC có thể tổng hợp thành issue hoặc chương trình khắc phục chung. Mỗi ngoại lệ vẫn giữ trạng thái và trách nhiệm riêng cho đến khi điều kiện của nó được xử lý.

## 18. Chỉ số đánh giá workflow

Chỉ số nên phản ánh cả tốc độ, chất lượng quyết định, hiệu lực kiểm soát và khả năng kết thúc ngoại lệ.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Intake | Tỷ lệ yêu cầu đủ thông tin ngay lần đầu | Đo chất lượng hướng dẫn và biểu mẫu |
| Triage | Thời gian từ Submitted đến phân loại | Đánh giá tốc độ tiếp nhận |
| Assessment | Thời gian hoàn thành đánh giá theo mức rủi ro | Phát hiện điểm nghẽn chuyên môn |
| Approval | Thời gian chờ quyết định theo cấp | Đánh giá khả năng xử lý của approver |
| Routing | Tỷ lệ hồ sơ được chuyển đúng owner ngay lần đầu | Đánh giá chất lượng dữ liệu và rule |
| Conditions | Tỷ lệ điều kiện tiên quyết được xác minh trước Active | Kiểm soát hiệu lực ngoại lệ |
| Monitoring | Tỷ lệ rà soát đúng hạn và bằng chứng đầy đủ | Đo chất lượng giám sát |
| Expiry | Số ngoại lệ hết hạn chưa được đóng hoặc gia hạn hợp lệ | Nhận diện trạng thái không còn căn cứ |
| Renewal | Số lần gia hạn trung bình và tỷ lệ gia hạn lặp lại | Nhận diện khắc phục chậm |
| Remediation | Tỷ lệ hành động đưa về tuân thủ đúng hạn | Đo khả năng kết thúc ngoại lệ |
| Quality | Tỷ lệ hồ sơ có risk statement, owner và bằng chứng đạt yêu cầu | Đánh giá chất lượng hồ sơ |
| Automation | Tỷ lệ tác vụ tự động thành công và số lỗi workflow | Theo dõi độ tin cậy nền tảng |
| Escalation | Số trường hợp vượt ngưỡng hoặc quá hạn được chuyển cấp đúng hạn | Đánh giá hiệu quả cảnh báo |

Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, chu kỳ, owner và ngưỡng. Thời gian phê duyệt ngắn không tự động có nghĩa quy trình tốt; cần xem chất lượng đánh giá và tỷ lệ ngoại lệ phải làm lại.

### Dashboard cho các đối tượng khác nhau

- Requester cần thấy trạng thái, thông tin còn thiếu và người đang xử lý.
- Risk owner cần thấy rủi ro, điều kiện, hành động và ngoại lệ liên quan.
- Approver cần thấy hồ sơ chờ quyết định, mức rủi ro và căn cứ.
- GRC cần thấy backlog, SLA, ngoại lệ quá hạn và chất lượng dữ liệu.
- Lãnh đạo cần thấy rủi ro vượt ngưỡng, ngoại lệ lặp lại, xu hướng và quyết định cần đưa ra.

### Tránh tối ưu sai chỉ số

Nếu chỉ đo số ngày xử lý, người dùng có thể bỏ qua bước đánh giá để hoàn tất nhanh. Nếu chỉ đo tỷ lệ đóng, ngoại lệ có thể bị đóng khi chưa khôi phục kiểm soát. Cần kết hợp chỉ số tốc độ với chất lượng, tuân thủ điều kiện và kết quả khắc phục.

## 19. Tình huống thực hành: tự động hóa ngoại lệ MFA

Một ứng dụng cũ dùng cho một nhóm vận hành chưa hỗ trợ MFA. Ứng dụng xử lý dữ liệu khách hàng và cần tiếp tục hoạt động trong khi dự án thay thế hoàn tất trong bốn tháng.

### Tiếp nhận

Requester chọn loại ngoại lệ MFA, liên kết System ID và Control ID, mô tả giới hạn kỹ thuật, nhóm người dùng, dữ liệu và thời hạn cần thiết. Workflow tự điền system owner và control owner từ danh mục tài sản, đồng thời kiểm tra có ngoại lệ tương tự đang Active không.

### Đánh giá

Risk owner xây dựng risk statement về nguy cơ chiếm quyền tài khoản và truy cập dữ liệu. Security reviewer kiểm tra khả năng giới hạn truy cập qua gateway có MFA, thiết bị được quản lý, nguồn mạng được phép và giám sát phiên. Legal/privacy được tham vấn nếu có nghĩa vụ dữ liệu liên quan.

### Routing

Rule engine xác định ứng dụng có dữ liệu khách hàng và mức trọng yếu cao, nên chuyển đến security reviewer, risk owner và approver theo ma trận. Hệ thống không tự phê duyệt chỉ vì thời hạn đề xuất dưới một ngưỡng.

### Quyết định và kích hoạt

Approver chấp thuận có điều kiện: chỉ nhóm vận hành được nêu, chỉ truy cập qua gateway, không có truy cập trực tiếp và ngoại lệ hết hạn sau bốn tháng. Workflow giữ trạng thái Approved – pending conditions cho đến khi evidence verifier xác nhận gateway và quy tắc mạng đã hoạt động.

### Giám sát và đóng

Workflow nhắc rà soát hằng tháng, theo dõi dự án thay thế và gửi cảnh báo trước ngày hết hạn. Khi ứng dụng mới được triển khai, action owner cung cấp bằng chứng chuyển đổi và thu hồi quyền trên ứng dụng cũ. Evidence verifier xác nhận phạm vi đã được xử lý rồi chuyển Closed.

## 20. Tình huống thực hành: ngoại lệ bản vá và kiểm soát bù đắp

Một máy chủ hỗ trợ quy trình thanh toán chưa thể cài bản vá trong cửa sổ bảo trì hiện tại vì nhà cung cấp ứng dụng chưa xác nhận tương thích. Nhóm vận hành đề nghị gia hạn ngoại lệ thêm 30 ngày.

### Tạo yêu cầu gia hạn

Workflow liên kết yêu cầu mới với Exception ID cũ, lấy lịch sử đánh giá, điều kiện và số lần gia hạn. Requester phải giải thích lý do chưa vá, kết quả kiểm thử tương thích, tiến độ làm việc với nhà cung cấp và ngày dự kiến hoàn tất.

### Đánh giá lại

Risk owner kiểm tra mức độ nghiêm trọng của lỗ hổng, khả năng khai thác, mức phơi nhiễm, log cảnh báo và thay đổi từ kỳ trước. Security reviewer đánh giá kiểm soát bù đắp như phân đoạn mạng, giới hạn nguồn truy cập, tắt dịch vụ không cần và giám sát tăng cường.

### Quyết định

Nếu rủi ro còn lại vượt ngưỡng hoặc biện pháp bù đắp không hiệu lực, workflow yêu cầu thu hẹp phạm vi, áp dụng kiểm soát bổ sung, chuyển cấp hoặc từ chối gia hạn. Nếu được chấp thuận, ngày hết hạn mới và các mốc kiểm tra phải được ghi rõ.

### Theo dõi

Workflow tạo tác vụ xác minh hằng tuần cho đến khi bản vá được triển khai. Nếu có cảnh báo khai thác hoặc biện pháp bù đắp thất bại, sự kiện kích hoạt escalation ngay, không đợi kỳ rà soát tiếp theo.

## 21. Những sai lầm thường gặp

**Dùng một workflow cho mọi loại vấn đề.** Yêu cầu ngoại lệ trước, sai lệch đã xảy ra và phát hiện kiểm toán có mục tiêu khác nhau. Cần phân loại và liên kết các luồng phù hợp.

**Chỉ số hóa biểu mẫu mà không thiết kế quy trình.** Một form điện tử không giải quyết được routing, thẩm quyền, điều kiện và giám sát. Cần xác định vòng đời trước khi cấu hình công cụ.

**Cho phép Approved đồng nghĩa Active.** Điều kiện tiên quyết có thể chưa được triển khai. Cần tách trạng thái phê duyệt với trạng thái có hiệu lực.

**Tự động phê duyệt theo điểm số.** Điểm số có thể sai do dữ liệu hoặc mô hình. Rủi ro trọng yếu cần người có thẩm quyền xem xét.

**Không kiểm tra nghĩa vụ không thể miễn.** Workflow có thể tạo cảm giác một approver nội bộ có quyền miễn mọi yêu cầu. Cần có gate legal/compliance.

**Không phân tách nhiệm vụ.** Người yêu cầu tự phê duyệt hoặc tự xác minh điều kiện có thể làm suy yếu kiểm soát. Cần role và quy tắc xung đột.

**Thiếu ngày hết hạn và trigger.** Ngoại lệ dễ tồn tại vô thời hạn. Cần thời hạn, lịch rà soát và điều kiện thu hồi.

**Gia hạn tự động khi không có phản hồi.** Im lặng không phải là phê duyệt. Workflow cần trạng thái hết hạn và hành động theo chính sách.

**Không lưu phiên bản rule.** Khi routing thay đổi, tổ chức có thể không biết quyết định cũ dựa trên quy tắc nào. Cần quản lý phiên bản và lịch sử cấu hình.

**Không xử lý lỗi tích hợp.** Dữ liệu owner cũ hoặc thông báo thất bại có thể làm hồ sơ bị bỏ quên. Cần hàng đợi lỗi, đối soát và escalation.

**Gửi quá nhiều thông tin nhạy cảm qua email.** Thông báo nên tối thiểu hóa nội dung và dẫn đến hồ sơ có kiểm soát truy cập.

**Chỉ đo tốc độ.** Quy trình nhanh nhưng quyết định kém chất lượng không làm giảm rủi ro. Cần đo chất lượng, hiệu lực và kết quả khắc phục.

**Đóng ngoại lệ khi ticket kỹ thuật hoàn thành.** Cần xác minh kiểm soát chuẩn đã được khôi phục và phạm vi ngoại lệ thực sự kết thúc.

## 22. Câu hỏi tự kiểm tra

1. Exception workflow là gì và khác một biểu mẫu yêu cầu ngoại lệ như thế nào?
2. Vì sao cần phân biệt ngoại lệ được yêu cầu trước với sai lệch đã xảy ra?
3. Nêu các trạng thái cơ bản trong vòng đời ngoại lệ và điều kiện chuyển sang Active.
4. Những dữ liệu nào cần có trong biểu mẫu đầu vào để đánh giá ngoại lệ?
5. Phân biệt requester, request owner, risk owner, control owner, approver và evidence verifier.
6. Vì sao workflow cần kiểm tra nghĩa vụ không thể miễn trước khi định tuyến phê duyệt?
7. Nêu các cổng kiểm soát quan trọng trong workflow.
8. SLA, notification và escalation hỗ trợ quản lý ngoại lệ như thế nào?
9. Tại sao gia hạn phải được xem là một quyết định mới?
10. Những bước nào phù hợp để tự động hóa và những quyết định nào cần con người chịu trách nhiệm?
11. Audit trail cần ghi lại những sự kiện và trường thông tin nào?
12. Làm thế nào để tránh đếm trùng khi một ngoại lệ liên quan nhiều hệ thống?
13. Nêu các chỉ số giúp đánh giá cả tốc độ và chất lượng workflow.
14. Nếu workflow gửi thông báo hết hạn thất bại, tổ chức cần có cơ chế dự phòng nào?

## Kết luận

Exception workflow biến chính sách quản lý ngoại lệ thành quy trình có trạng thái, vai trò, điều kiện, thời hạn và dấu vết rõ ràng. Một workflow đáng tin cậy cần phân loại đúng yêu cầu, xác minh phạm vi và khả năng ngoại lệ, đánh giá rủi ro, định tuyến theo thẩm quyền, xác minh điều kiện trước khi Active và giám sát đến khi đóng hoặc thu hồi. Nền tảng GRC có thể tự động hóa kiểm tra dữ liệu, phân công, nhắc hạn, escalation, tích hợp và báo cáo; tuy nhiên, không nên thay thế đánh giá chuyên môn hoặc tự quyết định chấp nhận rủi ro trọng yếu. Audit trail, quản lý phiên bản rule, phân tách nhiệm vụ và xử lý lỗi giúp bảo vệ tính toàn vẹn của quy trình. Khi được liên kết với risk register, control library, asset inventory và bằng chứng, exception workflow giúp tổ chức kiểm soát ngoại lệ có giới hạn, nhận diện rủi ro tích lũy và duy trì trách nhiệm giải trình.
