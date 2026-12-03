# Hết hạn và gia hạn ngoại lệ rủi ro

Ngoại lệ rủi ro (risk exception) cho phép tổ chức tạm thời không đáp ứng một yêu cầu nội bộ trong phạm vi, điều kiện và thời hạn đã được phê duyệt. Thời hạn là một phần cốt lõi của quyết định ngoại lệ: nó giới hạn khoảng thời gian tổ chức chấp nhận trạng thái sai lệch, tạo mốc buộc các bên xem xét lại rủi ro và thúc đẩy kế hoạch khắc phục. Gia hạn chỉ phù hợp khi nhu cầu ngoại lệ vẫn còn, rủi ro được đánh giá lại, kiểm soát bù trừ còn hiệu lực và người có thẩm quyền chấp thuận thời hạn mới.

Trong chương trình SECURITY_GOVERNANCE_RISK, quản lý hết hạn và gia hạn giúp bảo đảm các ngoại lệ không tồn tại vô thời hạn trong sổ đăng ký. Tổ chức cần theo dõi ngày hết hạn, thời điểm rà soát, tiến độ khắc phục, điều kiện phê duyệt và rủi ro còn lại. Khi ngoại lệ hết hạn, quyết định cũ không còn là căn cứ để tiếp tục sai lệch. Đơn vị phải đưa tài sản trở lại trạng thái đáp ứng, dừng hoặc giới hạn hoạt động theo quy định, hoặc hoàn tất một quyết định mới theo đúng thẩm quyền trước khi thời hạn cũ kết thúc.

## 1. Vì sao ngoại lệ phải có ngày hết hạn?

Ngoại lệ thường được cấp để giải quyết một khoảng trống tạm thời: hệ thống cũ chưa hỗ trợ kiểm soát mới, dự án đang di chuyển nền tảng, nhà cung cấp cần thời gian thay đổi, hoặc một biện pháp thay thế đang được triển khai. Nếu không có ngày hết hạn, trạng thái tạm thời có thể trở thành thông lệ, khiến rủi ro tồn tại lâu hơn dự kiến và làm suy yếu kỷ luật tuân thủ.

Ngày hết hạn tạo ra một điểm kiểm soát quản trị. Trước mốc này, tổ chức phải quyết định một trong các hướng: xác minh yêu cầu đã được đáp ứng và đóng ngoại lệ; trình gia hạn có căn cứ; thay đổi giải pháp hoặc phạm vi hoạt động; hoặc thu hồi ngoại lệ và dừng trạng thái sai lệch. Việc ghi ngày hết hạn cũng cho phép hệ thống cảnh báo trước, phân công trách nhiệm và tổng hợp các trường hợp sắp quá hạn.

### 1.1. Mục tiêu của việc quản lý hết hạn

- Giới hạn thời gian rủi ro được chấp nhận trong một trạng thái không đáp ứng yêu cầu.
- Bảo đảm kiểm soát bù trừ được duy trì trong suốt thời gian ngoại lệ có hiệu lực.
- Tạo thời hạn cụ thể cho kế hoạch khắc phục và phân bổ nguồn lực.
- Buộc risk owner xem xét lại bối cảnh, mức rủi ro và các giả định trước khi ngoại lệ hết hạn.
- Cho phép lãnh đạo nhìn thấy ngoại lệ sắp hết hạn, quá hạn hoặc gia hạn lặp lại.
- Giảm nguy cơ một ngoại lệ cũ tiếp tục được sử dụng sau khi hệ thống, dữ liệu hoặc nhà cung cấp đã thay đổi.
- Tạo bằng chứng cho thấy tổ chức giám sát các quyết định chấp nhận rủi ro.

### 1.2. Không coi ngày hết hạn là ngày rủi ro tự biến mất

Khi đến ngày hết hạn, nguyên nhân hoặc điểm yếu có thể vẫn tồn tại. Ngày hết hạn chỉ kết thúc hiệu lực của quyết định cho phép sai lệch. Nó không tự động khắc phục cấu hình, loại bỏ dữ liệu, thu hồi tài khoản hay làm giảm rủi ro. Nếu tổ chức tiếp tục hoạt động trong trạng thái không đáp ứng mà không có quyết định hợp lệ mới, đó là một sai lệch chưa được cho phép và cần được xử lý, chuyển cấp.

## 2. Phân biệt các mốc thời gian trong hồ sơ ngoại lệ

Một hồ sơ có thể có nhiều ngày quan trọng. Không nên dùng một trường ngày duy nhất để đại diện cho tất cả.

| Mốc thời gian | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Request date – Ngày đề nghị | Ngày đơn vị gửi yêu cầu ngoại lệ | Khi nào nhu cầu được đưa vào quy trình? |
| Approval date – Ngày phê duyệt | Ngày người có thẩm quyền ra quyết định | Khi nào quyết định được chấp thuận? |
| Effective date – Ngày bắt đầu hiệu lực | Ngày ngoại lệ bắt đầu có hiệu lực theo quyết định | Từ khi nào được phép áp dụng sai lệch trong phạm vi đã duyệt? |
| Expiration date – Ngày hết hạn | Ngày cuối cùng ngoại lệ còn hiệu lực | Khi nào quyền áp dụng ngoại lệ kết thúc? |
| Review date – Ngày rà soát | Mốc kiểm tra tình trạng, rủi ro và điều kiện trong thời hạn ngoại lệ | Khi nào phải xem xét lại trước khi hết hạn? |
| Remediation milestone – Mốc khắc phục | Ngày hoàn thành một phần việc trong kế hoạch xử lý | Tiến độ nào cần đạt trước khi đóng hoặc gia hạn? |
| Target closure date – Ngày dự kiến đóng | Mốc dự kiến hoàn thành khắc phục và đóng hồ sơ | Khi nào dự kiến đưa trạng thái về đáp ứng? |
| Renewal submission date – Ngày gửi đề nghị gia hạn | Ngày hồ sơ gia hạn được trình | Có đủ thời gian thẩm định trước ngày hết hạn không? |
| Renewal approval date – Ngày phê duyệt gia hạn | Ngày quyết định gia hạn mới được phê duyệt | Khi nào thời hạn mới được chính thức chấp thuận? |

Ngày rà soát thường đến trước ngày hết hạn. Ngày dự kiến đóng có thể sớm hơn ngày hết hạn để tạo khoảng đệm xác minh. Ngày hết hạn không nên tự động bị thay đổi chỉ vì kế hoạch khắc phục được cập nhật hoặc vì đơn vị đã gửi đề nghị gia hạn.

### 2.1. Xác định rõ thời điểm hết hạn

Quy định cần nêu ngày hết hạn có hiệu lực đến đầu hay cuối ngày, múi giờ áp dụng và cách xử lý ngày nghỉ hoặc thời điểm hệ thống không hoạt động. Với ngoại lệ áp dụng cho nhiều vùng địa lý, cần lưu thời điểm theo chuẩn thống nhất và hiển thị theo múi giờ người dùng một cách nhất quán.

Ví dụ, nếu quyết định ghi “có hiệu lực đến hết ngày 30/09”, hồ sơ phải xác định múi giờ và thời điểm kết thúc tương ứng. Không nên để các bên tự diễn giải rằng ngoại lệ còn hiệu lực đến cuối ngày địa phương khác nhau.

## 3. Nguyên tắc đặt thời hạn ngoại lệ

Thời hạn cần đủ để thực hiện công việc cần thiết nhưng phải được giới hạn theo mức rủi ro. Không nên chọn thời hạn dài chỉ để giảm số lần rà soát, cũng không nên đặt thời hạn quá ngắn mà không thể hoàn thành kế hoạch thực tế.

### 3.1. Dựa trên mức rủi ro còn lại

Rủi ro càng cao, dữ liệu càng nhạy cảm, dịch vụ càng trọng yếu hoặc kiểm soát bù trừ càng yếu thì thời hạn thường cần ngắn hơn, tần suất giám sát dày hơn và cấp phê duyệt cao hơn. Một số loại rủi ro có thể không được phép cấp ngoại lệ theo chính sách hoặc nghĩa vụ áp dụng.

### 3.2. Dựa trên kế hoạch khắc phục có thể kiểm chứng

Thời hạn cần gắn với công việc, phụ thuộc và nguồn lực cụ thể. Ví dụ, việc nâng cấp hệ thống cần có mốc hoàn thành thiết kế, kiểm thử, chuyển đổi và xác minh. Một kế hoạch chỉ ghi “sẽ nâng cấp trong tương lai” không đủ căn cứ để xác định thời hạn.

### 3.3. Dựa trên hiệu lực của kiểm soát bù trừ

Nếu biện pháp bù trừ chỉ có thể vận hành trong một khoảng thời gian hoặc phụ thuộc vào nhà cung cấp, thời hạn ngoại lệ cần tính đến giới hạn đó. Nếu kiểm soát bù trừ không thể được duy trì hoặc không có bằng chứng, tổ chức phải xem xét rút ngắn thời hạn, bổ sung kiểm soát hoặc từ chối ngoại lệ.

### 3.4. Tôn trọng nghĩa vụ bên ngoài

Ngoại lệ nội bộ không thể tự miễn trừ luật, quy định, nghĩa vụ hợp đồng hoặc cam kết với khách hàng. Nếu thời hạn đáp ứng đã được quy định bên ngoài, quyết định nội bộ không được kéo dài thời hạn đó. Pháp chế, tuân thủ và quyền riêng tư cần xác định giới hạn áp dụng trước khi phê duyệt.

### 3.5. Có giới hạn gia hạn

Tổ chức nên quy định thời hạn tối đa cho mỗi ngoại lệ, số lần gia hạn hoặc điều kiện chuyển cấp khi ngoại lệ kéo dài. Giới hạn này phải phù hợp với appetite, tolerance, loại tài sản và nghĩa vụ. Không có một con số chung phù hợp cho mọi tổ chức hoặc mọi rủi ro.

### 3.6. Không đặt thời hạn chỉ dựa trên lịch dự án

Ngày hoàn thành dự án có thể bị thay đổi do ngân sách, nhà cung cấp hoặc phụ thuộc kỹ thuật. Thời hạn ngoại lệ phải được quyết định dựa trên rủi ro và năng lực kiểm soát, không tự động chạy theo ngày dự án mới. Nếu dự án chậm, đơn vị phải trình đánh giá lại trước khi ngoại lệ hết hạn.

## 4. Vòng đời quản lý hết hạn và gia hạn

Quy trình cần bắt đầu ngay khi ngoại lệ được phê duyệt. Nếu chỉ theo dõi vào tuần cuối, đơn vị có thể không đủ thời gian thu thập bằng chứng, đánh giá rủi ro và xin phê duyệt.

```mermaid
flowchart TD
    A[Phê duyệt ngoại lệ và ghi ngày hết hạn] --> B[Triển khai kiểm soát bù trừ]
    B --> C[Theo dõi chỉ số và mốc khắc phục]
    C --> D[Cảnh báo trước ngày hết hạn]
    D --> E[Rà soát tình trạng và rủi ro]
    E --> F{Đã đáp ứng yêu cầu?}
    F -->|Có| G[Xác minh bằng chứng và đóng ngoại lệ]
    F -->|Chưa| H{Có căn cứ gia hạn?}
    H -->|Có| I[Lập hồ sơ gia hạn và đánh giá lại]
    I --> J[Phê duyệt đúng thẩm quyền]
    J --> K{Được duyệt?}
    K -->|Có| L[Cập nhật thời hạn mới và tiếp tục giám sát]
    K -->|Không| M[Khắc phục ngay, giới hạn hoặc dừng hoạt động]
    H -->|Không| M
    L --> C
```

### 4.1. Khi phê duyệt ngoại lệ

Người phê duyệt và GRC cần bảo đảm hồ sơ có ngày bắt đầu, ngày hết hạn, ngày rà soát, risk owner, control owner, hành động khắc phục và điều kiện chấm dứt. Hệ thống cần lưu quyết định và gửi thông báo cho những người chịu trách nhiệm.

### 4.2. Trong thời hạn ngoại lệ

Risk owner theo dõi rủi ro còn lại và tiến độ khắc phục. Control owner duy trì kiểm soát bù trừ và cung cấp bằng chứng. Action owner cập nhật mốc công việc. GRC theo dõi thời hạn, cảnh báo và kiểm tra tính đầy đủ của hồ sơ.

### 4.3. Trước ngày hết hạn

Hệ thống gửi cảnh báo theo lịch đã cấu hình. Đơn vị phải xác minh trạng thái thực tế, thu thập bằng chứng, đánh giá lại risk và đề xuất đóng, gia hạn hoặc chấm dứt. Cần dành thời gian đủ cho thẩm định và phê duyệt; việc gửi yêu cầu sát hạn không tạo quyền tiếp tục ngoại lệ.

### 4.4. Đến ngày hết hạn

Nếu ngoại lệ đã được đóng hợp lệ hoặc được gia hạn mới trước khi hết hạn, cập nhật trạng thái tương ứng. Nếu không có quyết định mới và yêu cầu gốc chưa được đáp ứng, ngoại lệ chuyển sang trạng thái hết hạn. Đơn vị phải kích hoạt phương án đã quy định: khôi phục trạng thái đáp ứng, tạm dừng hoặc giới hạn hoạt động, hoặc thực hiện cơ chế khẩn cấp nếu đủ điều kiện.

### 4.5. Sau khi hết hạn

GRC cần xác định các ngoại lệ quá hạn, chuyển cấp theo thời hạn và theo dõi hành động khắc phục. Không nên xóa bản ghi hoặc đổi ngày hết hạn để che trạng thái quá hạn. Lịch sử cần giữ lại để phân tích xu hướng và xác định nguyên nhân chậm xử lý.

## 5. Cảnh báo trước ngày hết hạn

Cảnh báo giúp đơn vị có đủ thời gian hành động. Tổ chức có thể dùng nhiều mốc nhắc, tùy mức rủi ro và độ dài chu kỳ phê duyệt.

### 5.1. Thiết kế lịch cảnh báo

Ví dụ minh họa:

| Mốc | Người nhận | Hành động mong đợi |
|---|---|---|
| Trước 60 ngày | Risk owner, action owner, asset/service owner | Xác nhận tiến độ khắc phục, phụ thuộc và khả năng hoàn thành |
| Trước 30 ngày | Risk owner, GRC, control owner | Bắt đầu rà soát rủi ro, hiệu lực kiểm soát bù trừ và nhu cầu gia hạn |
| Trước 14 ngày | Người phê duyệt dự kiến, GRC và quản lý đơn vị | Hoàn tất hồ sơ, tham vấn chức năng liên quan và trình quyết định |
| Trước 7 ngày | Risk owner và cấp quản lý | Kiểm tra trạng thái phê duyệt, chuẩn bị phương án nếu không được gia hạn |
| Ngày hết hạn | Risk owner, GRC, control owner | Xác minh quyết định mới hoặc thực hiện phương án hết hạn |
| Sau hết hạn theo ngưỡng quy định | Cấp quản lý cao hơn / đầu mối escalation | Xử lý ngoại lệ quá hạn và theo dõi khắc phục khẩn cấp |

Các mốc trên chỉ là ví dụ. Ngoại lệ ngắn hạn có thể cần lịch cảnh báo ngắn hơn; trường hợp rủi ro cao hoặc quy trình phê duyệt phức tạp có thể cần bắt đầu sớm hơn. Tổ chức phải cấu hình mốc phù hợp với thời gian thực tế để thẩm định.

### 5.2. Nội dung cảnh báo

Thông báo nên nêu:

- Exception ID, tên và phạm vi ngoại lệ.
- Ngày hết hạn, múi giờ và số ngày còn lại.
- Risk owner, action owner, control owner và người phê duyệt.
- Mức rủi ro còn lại và điều kiện quan trọng.
- Mốc khắc phục còn mở và tiến độ hiện tại.
- Trạng thái kiểm soát bù trừ và bằng chứng gần nhất.
- Hành động cần thực hiện, người nhận và hạn phản hồi.
- Liên kết đến hồ sơ có kiểm soát truy cập.

Không nên gửi toàn bộ chi tiết nhạy cảm của ngoại lệ qua email nếu người nhận không cần biết. Thông báo có thể chỉ chứa thông tin tóm tắt và liên kết đến hệ thống GRC.

### 5.3. Xử lý khi cảnh báo không được phản hồi

Nếu owner không phản hồi trong thời hạn, hệ thống cần nhắc lại và chuyển cấp theo quy định. Không phản hồi không được coi là đồng ý gia hạn hoặc chấp nhận rủi ro. GRC cần giữ lịch sử cảnh báo, người nhận và kết quả để chứng minh cơ chế giám sát đã hoạt động.

## 6. Điều kiện xem xét gia hạn

Gia hạn là một quyết định mới dựa trên bối cảnh hiện tại. Không nên coi đó là thao tác cập nhật ngày trong hệ thống.

Một đề nghị gia hạn chỉ nên được xem xét khi:

- Nhu cầu ngoại lệ vẫn tồn tại và được giải thích bằng căn cứ cụ thể.
- Yêu cầu gốc vẫn còn hiệu lực và tiếp tục áp dụng cho tài sản hoặc hoạt động.
- Phương án đáp ứng đầy đủ chưa khả thi trong thời gian còn lại, dù đã xem xét các lựa chọn hợp lý.
- Rủi ro được đánh giá lại và vẫn nằm trong giới hạn có thể được cấp có thẩm quyền chấp nhận.
- Kiểm soát bù trừ vẫn hoạt động và có bằng chứng mới.
- Kế hoạch khắc phục có tiến độ, nguồn lực và mốc mới có thể kiểm chứng.
- Không có nghĩa vụ pháp lý hoặc hợp đồng cấm việc tiếp tục trạng thái sai lệch.
- Thời hạn gia hạn mới phù hợp với chính sách và ma trận phân quyền.

Nếu một trong các điều kiện trọng yếu không được đáp ứng, tổ chức cần xem xét từ chối gia hạn, tăng cường kiểm soát, giới hạn phạm vi hoặc dừng hoạt động liên quan.

### 6.1. Lý do gia hạn có thể chấp nhận để xem xét

Ví dụ về lý do cần được thẩm định:

- Nhà cung cấp đã xác nhận lịch nâng cấp nhưng có thay đổi kỹ thuật có bằng chứng và thời gian triển khai mới.
- Việc chuyển đổi hệ thống cần hoàn tất kiểm thử an toàn và kiểm thử nghiệp vụ để tránh tạo rủi ro lớn hơn.
- Phụ thuộc bên thứ ba hoặc phê duyệt ngân sách bị chậm ngoài dự kiến, đồng thời có kế hoạch xử lý và biện pháp bù trừ phù hợp.
- Giải pháp thay thế đã được lựa chọn nhưng cần thời gian triển khai theo từng giai đoạn.

Lý do chỉ là đầu vào để xem xét, không tự động tạo quyền gia hạn. Đơn vị cần chứng minh các hành động đã thực hiện và giải thích vì sao không thể hoàn tất trước hạn.

### 6.2. Lý do không đủ căn cứ

- “Chưa có thời gian xử lý” mà không có kế hoạch, nguồn lực hoặc mốc cụ thể.
- “Hệ thống đang chạy ổn định” nhưng không đánh giá kịch bản rủi ro.
- “Chưa xảy ra sự cố” được dùng làm bằng chứng duy nhất rằng risk thấp.
- “Nhà cung cấp chưa phản hồi” mà không có phương án quản lý hoặc escalation.
- “Đã gửi đề nghị gia hạn” nhưng chưa có phê duyệt.
- “Ngoại lệ trước đây đã được duyệt” mà không đánh giá lại bối cảnh hiện tại.
- “Tất cả đơn vị đều làm như vậy” nhưng không có quyết định hoặc căn cứ chính thức.

## 7. Nội dung hồ sơ đề nghị gia hạn

Hồ sơ gia hạn phải cho người phê duyệt thấy rõ tình trạng hiện tại, điều gì đã thay đổi, vì sao cần thêm thời gian và rủi ro sẽ được quản lý thế nào trong giai đoạn mới.

| Trường thông tin | Nội dung cần cung cấp |
|---|---|
| Exception ID | Mã hồ sơ hiện tại; không tạo bản ghi mới để né lịch sử |
| Original approval | Quyết định ban đầu, người phê duyệt, ngày và điều kiện |
| Current expiration date | Ngày hết hạn đang có hiệu lực |
| Renewal period requested | Thời hạn mới đề nghị và căn cứ xác định |
| Reason for delay | Nguyên nhân chưa khắc phục, có bằng chứng |
| Progress to date | Công việc đã hoàn thành, mốc đạt được và bằng chứng |
| Remaining work | Công việc còn lại, phụ thuộc, người thực hiện và nguồn lực |
| Updated risk assessment | Likelihood, impact, residual risk và giả định mới |
| Compensating controls | Trạng thái, kết quả kiểm tra, owner và bằng chứng gần nhất |
| Scope changes | Thay đổi về tài sản, dữ liệu, người dùng, nhà cung cấp hoặc môi trường |
| Incident / finding history | Sự cố, cảnh báo, phát hiện hoặc thất bại kiểm soát trong thời gian ngoại lệ |
| Updated treatment plan | Mốc khắc phục mới, tiêu chí hoàn thành và phương án dự phòng |
| Exit / fallback plan | Việc cần làm nếu không được gia hạn hoặc kế hoạch tiếp tục chậm |
| Risk owner recommendation | Đề xuất và lý do của risk owner |
| Required approvals | Cấp phê duyệt, tham vấn pháp chế/tuân thủ và điều kiện |

Hồ sơ cần được cập nhật từ dữ liệu hiện tại, không sao chép nguyên văn hồ sơ cũ rồi chỉ đổi ngày. Nếu phạm vi đã thay đổi, cần xác định ngoại lệ cũ còn áp dụng hay phải tạo quyết định mới theo quy trình.

## 8. Quy trình thẩm định và phê duyệt gia hạn

### 8.1. Bước 1 – Khởi tạo đề nghị trước hạn

Risk owner hoặc requester khởi tạo đề nghị theo mốc cảnh báo. Hệ thống cần kiểm tra ngoại lệ còn hiệu lực, người đề nghị có thẩm quyền và hồ sơ có đầy đủ trường bắt buộc.

### 8.2. Bước 2 – Xác minh tiến độ khắc phục

Action owner cung cấp kết quả đã hoàn thành, bằng chứng, phần việc còn lại và lý do chậm. GRC hoặc người điều phối kiểm tra tiến độ với kế hoạch đã phê duyệt trước đó. Nếu không có tiến triển đáng kể, hồ sơ cần nêu nguyên nhân gốc và hành động quản lý.

### 8.3. Bước 3 – Đánh giá lại risk

Risk owner xem xét likelihood, impact, phạm vi, phụ thuộc và residual risk. Cần xác định có sự cố, thay đổi threat, vulnerability, dữ liệu, hệ thống hoặc nhà cung cấp nào trong thời gian ngoại lệ không. Rủi ro có thể tăng dù kiểm soát bù trừ vẫn được thực hiện.

### 8.4. Bước 4 – Kiểm tra kiểm soát bù trừ

Control owner cung cấp bằng chứng vận hành mới nhất. Đánh giá cần xem thiết kế, phạm vi triển khai, tần suất, kết quả kiểm tra và các lần thất bại. Nếu control không hoạt động như cam kết, không được mặc định giữ nguyên rating cũ.

### 8.5. Bước 5 – Tham vấn nghĩa vụ và phụ thuộc

Pháp chế, tuân thủ, quyền riêng tư, mua sắm hoặc quản lý nhà cung cấp được tham vấn khi liên quan. Cần kiểm tra điều khoản hợp đồng, nghĩa vụ pháp lý, thời hạn bắt buộc, cam kết với khách hàng và giới hạn chuyển dữ liệu. Nếu có giới hạn không thể miễn trừ, đề nghị gia hạn phải được từ chối hoặc thay đổi phương án.

### 8.6. Bước 6 – Xem xét lựa chọn thay thế

Trước khi gia hạn, cần xem xét có thể thu hẹp phạm vi, tắt tính năng, chuyển dữ liệu, thay đổi quy trình, bổ sung control hoặc chuyển sang hệ thống khác hay không. Nếu chỉ một phần tài sản còn cần ngoại lệ, phạm vi gia hạn nên được thu hẹp.

### 8.7. Bước 7 – Trình đúng cấp phê duyệt

Cấp phê duyệt dựa trên mức rủi ro còn lại, thời gian gia hạn, mức độ trọng yếu, lịch sử gia hạn, điều kiện và thẩm quyền. Trường hợp gia hạn lặp lại, risk cao hoặc có sự cố cần chuyển cấp cao hơn theo ma trận phân quyền.

### 8.8. Bước 8 – Ghi quyết định và cập nhật hồ sơ

Quyết định cần ghi rõ được duyệt, duyệt có điều kiện, yêu cầu bổ sung hoặc từ chối; thời hạn mới; điều kiện; owner; mốc rà soát; và người phê duyệt. Hệ thống giữ lại thời hạn cũ và lịch sử để truy vết. Chỉ cập nhật ngày hết hạn sau khi quyết định mới được phê duyệt hợp lệ.

### 8.9. Bước 9 – Truyền thông và giám sát giai đoạn mới

Thông báo cho risk owner, control owner, action owner, đơn vị vận hành và các bên liên quan. Cập nhật cảnh báo, dashboard và lịch rà soát. Nếu điều kiện tiên quyết chưa hoàn thành, cần thể hiện rõ thời hạn mới chưa có hiệu lực hoặc ngoại lệ chưa được phép tiếp tục theo quyết định.

## 9. Quyết định gia hạn, từ chối và xử lý khi hết hạn

Người phê duyệt cần có các lựa chọn rõ ràng để tránh việc mọi hồ sơ đều được xử lý theo hướng gia hạn.

| Quyết định | Khi nào phù hợp | Hành động tiếp theo |
|---|---|---|
| Approve renewal – Phê duyệt gia hạn | Rủi ro còn trong giới hạn, kiểm soát bù trừ hiệu quả, có kế hoạch mới đáng tin cậy | Cập nhật thời hạn mới, điều kiện và lịch rà soát |
| Conditional approval – Phê duyệt có điều kiện | Có thể tiếp tục trong phạm vi hẹp nếu hoàn thành điều kiện cụ thể | Theo dõi điều kiện tiên quyết, có thể tạm dừng nếu không đạt |
| Request more information – Yêu cầu bổ sung | Thiếu bằng chứng hoặc đánh giá chưa đủ | Giữ trạng thái chờ; không coi là đã được gia hạn |
| Reject renewal – Từ chối gia hạn | Rủi ro vượt giới hạn, không có tiến độ hoặc không có căn cứ hợp lệ | Khôi phục đáp ứng, giới hạn hoặc dừng hoạt động theo kế hoạch |
| Escalate – Chuyển cấp | Vượt thẩm quyền hoặc có tác động nghiêm trọng | Trình cấp cao hơn và thực hiện biện pháp tạm thời được phép |
| Revoke – Thu hồi ngoại lệ | Điều kiện không còn đúng, kiểm soát thất bại hoặc phát sinh sự cố nghiêm trọng | Chấm dứt hiệu lực sớm và kích hoạt xử lý |

### 9.1. Nếu hồ sơ gia hạn chưa được quyết định khi đến hạn

Đề nghị đang chờ không kéo dài hiệu lực của ngoại lệ. Trước khi hết hạn, đơn vị cần có quyết định hoặc triển khai phương án đáp ứng. Nếu không thể hoàn tất do tình huống khẩn cấp, chỉ sử dụng cơ chế khẩn cấp đã được phê duyệt trước trong chính sách, với phạm vi, người có thẩm quyền, thời gian và rà soát hồi tố rõ ràng.

### 9.2. Nếu ngoại lệ đã hết hạn nhưng sai lệch vẫn tồn tại

Đơn vị phải thông báo ngay cho risk owner và cấp quản lý theo quy định, xác định phạm vi sai lệch, đánh giá rủi ro và triển khai hành động tức thời. Tùy tình huống, hành động có thể gồm thu hồi quyền, tắt chức năng, cách ly hệ thống, giới hạn người dùng, dừng xử lý dữ liệu hoặc khôi phục cấu hình đáp ứng. GRC ghi nhận trạng thái quá hạn và theo dõi đến khi vấn đề được giải quyết.

Không được đổi ngày hết hạn hồi tố để làm như ngoại lệ chưa từng quá hạn. Nếu tổ chức cần một quyết định mới, quyết định đó phải có ngày phê duyệt thực tế và ghi nhận rõ khoảng thời gian không có ngoại lệ hợp lệ.

## 10. Gia hạn nhiều lần và dấu hiệu ngoại lệ kéo dài

Gia hạn lặp lại có thể cho thấy kế hoạch khắc phục thiếu khả thi, nguồn lực chưa được ưu tiên, owner không thực hiện trách nhiệm hoặc yêu cầu gốc không còn phù hợp với kiến trúc hiện tại. Đây là tín hiệu governance cần được xem xét ở cấp cao hơn.

### 10.1. Dấu hiệu cần chuyển cấp

- Cùng một ngoại lệ được gia hạn nhiều lần mà không đạt các mốc quan trọng.
- Nguyên nhân chậm thay đổi liên tục nhưng không có phân tích nguyên nhân gốc.
- Kiểm soát bù trừ thường xuyên thất bại hoặc không có bằng chứng.
- Phạm vi ngoại lệ mở rộng qua nhiều hệ thống hoặc đơn vị.
- Rủi ro còn lại tăng hoặc vượt appetite/tolerance.
- Tài sản liên quan trở nên trọng yếu hơn hoặc xử lý dữ liệu nhạy cảm hơn.
- Không có ngân sách, nguồn lực hoặc chủ sở hữu rõ ràng cho kế hoạch khắc phục.
- Nhà cung cấp không đáp ứng cam kết hoặc không có phương án thoát.

### 10.2. Cách xử lý ngoại lệ kéo dài

1. Phân tích nguyên nhân gốc của việc không thể khắc phục.
2. Xác định trách nhiệm quản lý, phụ thuộc và nguồn lực còn thiếu.
3. Đánh giá lại liệu yêu cầu gốc có còn phù hợp hay cần sửa đổi theo governance.
4. So sánh các lựa chọn thay thế như thay hệ thống, thay nhà cung cấp, giới hạn chức năng hoặc dừng hoạt động.
5. Đặt mốc khắc phục bắt buộc và người chịu trách nhiệm cấp quản lý.
6. Tăng tần suất báo cáo và kiểm tra hiệu lực control.
7. Yêu cầu cấp phê duyệt cao hơn xem xét quyết định chấp nhận rủi ro.

Nếu yêu cầu gốc cần thay đổi lâu dài, phải dùng quy trình sửa đổi chính sách hoặc tiêu chuẩn và đánh giá tác động. Không nên dùng gia hạn liên tiếp để thay thế một quyết định governance cần thiết.

## 11. Thu hồi ngoại lệ trước ngày hết hạn

Ngoại lệ có thể bị thu hồi trước hạn nếu điều kiện phê duyệt không còn đúng hoặc rủi ro tăng đáng kể. Các tình huống kích hoạt gồm:

- Kiểm soát bù trừ thất bại, bị vô hiệu hóa hoặc không còn bao phủ phạm vi.
- Xảy ra incident hoặc near miss cho thấy hậu quả nghiêm trọng hơn dự kiến.
- Phạm vi tài sản, dữ liệu hoặc người dùng thay đổi vượt quyết định ban đầu.
- Nhà cung cấp hoặc hệ thống phát sinh lỗ hổng nghiêm trọng.
- Có thay đổi pháp lý, hợp đồng hoặc yêu cầu khách hàng khiến ngoại lệ không còn hợp lệ.
- Phát hiện thông tin trong hồ sơ ban đầu không chính xác hoặc bị che giấu.
- Cấp có thẩm quyền rút lại quyết định vì appetite hoặc điều kiện kinh doanh thay đổi.

Khi thu hồi, người có thẩm quyền phải ghi lý do, thời điểm, phạm vi và hành động cần thực hiện. Risk owner phối hợp với vận hành triển khai khắc phục hoặc dừng hoạt động; GRC cập nhật trạng thái và lưu lịch sử. Thu hồi sớm không xóa trách nhiệm đối với giai đoạn ngoại lệ đã có hiệu lực.

## 12. Vai trò và trách nhiệm

Quản lý hết hạn và gia hạn cần có sự phối hợp nhưng không được làm mờ trách nhiệm cá nhân.

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Khởi tạo đề nghị gia hạn, cung cấp lý do và thông tin thay đổi |
| Risk owner | Đánh giá lại risk, xác nhận nhu cầu, đề xuất thời hạn và chịu trách nhiệm theo dõi |
| Action owner | Cập nhật tiến độ, bằng chứng và kế hoạch hoàn thành công việc |
| Control owner | Xác nhận kiểm soát bù trừ còn hiệu lực, báo cáo sai lệch và duy trì bằng chứng |
| Asset / service owner | Xác nhận phạm vi, mức độ trọng yếu, tác động nghiệp vụ và phương án vận hành |
| GRC / Risk management | Quản lý lịch cảnh báo, kiểm tra hồ sơ, theo dõi quá hạn, chuyển cấp và báo cáo xu hướng |
| Information Security | Đánh giá mối đe dọa, điểm yếu, control và thay đổi kỹ thuật |
| Legal / Compliance / Privacy | Xác định nghĩa vụ không thể miễn trừ, điều kiện hợp đồng và yêu cầu thông báo |
| Approver | Quyết định gia hạn, điều kiện, từ chối hoặc thu hồi theo thẩm quyền |
| Internal Audit / Assurance | Đánh giá độc lập cơ chế theo dõi và bằng chứng theo phạm vi được giao |

### 12.1. Ma trận RACI tham khảo

| Hoạt động | Risk owner | Action owner | Control owner | GRC | Approver | Legal / Compliance |
|---|---|---|---|---|---|---|
| Thiết lập ngày hết hạn ban đầu | R | C | C | C | A | C |
| Theo dõi mốc khắc phục | A | R | C | C | I | I |
| Kiểm tra kiểm soát bù trừ | A | I | R | C | I | I |
| Gửi cảnh báo hết hạn | I | I | I | A/R | I | I |
| Lập hồ sơ gia hạn | A/R | R | C | C | I | C |
| Đánh giá lại risk | A/R | C | C | C | I | C |
| Thẩm định nghĩa vụ bên ngoài | C | I | I | C | I | A/R |
| Phê duyệt gia hạn | R (trình) | I | C | C | A | C |
| Xử lý khi bị từ chối hoặc hết hạn | A | R | R | C | I | C |
| Thu hồi ngoại lệ | R (đề xuất) | C | C | C | A | C |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần được điều chỉnh theo cơ cấu và phân quyền thực tế; mỗi hoạt động phải có một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 13. Dữ liệu và trạng thái trong exception register

Sổ đăng ký ngoại lệ cần hỗ trợ theo dõi ngày hết hạn và lịch sử gia hạn. Các trường tham khảo:

| Trường | Mô tả |
|---|---|
| Exception ID | Mã định danh ổn định |
| Original approval date | Ngày quyết định ban đầu |
| Effective date | Ngày bắt đầu hiệu lực |
| Current expiration date | Ngày hết hạn hiện tại đã được phê duyệt |
| Original expiration date | Ngày hết hạn trong quyết định ban đầu |
| Review date | Ngày rà soát tiếp theo |
| Renewal count | Số lần gia hạn đã được phê duyệt |
| Renewal requested date | Ngày gửi đề nghị gia hạn gần nhất |
| Renewal decision date | Ngày có quyết định gia hạn gần nhất |
| Previous expiration dates | Lịch sử các thời hạn trước |
| Risk owner / action owner | Người chịu trách nhiệm về risk và công việc |
| Residual risk rating | Mức rủi ro còn lại tại lần rà soát gần nhất |
| Compensating control status | Trạng thái và kết quả kiểm tra control bù trừ |
| Remediation milestones | Mốc công việc, ngày đến hạn và trạng thái |
| Approval reference | Người phê duyệt, quyết định và điều kiện |
| Status | Draft, Pending, Approved, Expiring, Renewal Pending, Expired, Revoked, Closed hoặc trạng thái được tổ chức quy định |
| Change history | Người sửa, thời điểm, giá trị trước/sau và lý do |

### 13.1. Phân biệt trạng thái hồ sơ

| Trạng thái | Ý nghĩa |
|---|---|
| Approved | Ngoại lệ đang có hiệu lực theo quyết định và chưa đến ngày hết hạn |
| Expiring | Ngoại lệ sắp hết hạn và cần rà soát hoặc quyết định |
| Renewal Pending | Đã gửi hồ sơ gia hạn nhưng chưa có quyết định; ngoại lệ cũ chỉ còn hiệu lực đến ngày hết hạn cũ |
| Renewed | Đã có quyết định gia hạn hợp lệ và thời hạn mới được ghi nhận |
| Expired | Đã hết hạn mà không có quyết định gia hạn có hiệu lực |
| Revoked | Ngoại lệ bị thu hồi trước ngày hết hạn |
| Closed | Yêu cầu gốc đã được đáp ứng hoặc hồ sơ được đóng theo quyết định governance hợp lệ |
| Rejected | Đề nghị gia hạn hoặc ngoại lệ bị từ chối; phải thực hiện phương án xử lý |

Trạng thái cụ thể có thể khác nhau giữa các công cụ. Điều quan trọng là định nghĩa phải rõ và không được coi “Renewal Pending” là trạng thái tự động kéo dài quyền áp dụng ngoại lệ.

### 13.2. Không ghi đè lịch sử gia hạn

Khi gia hạn, cần lưu thời hạn cũ, thời hạn mới, số lần gia hạn, lý do, người phê duyệt và điều kiện. Không chỉ thay ngày hết hạn hiện tại rồi xóa dữ liệu trước đó. Lịch sử giúp phát hiện ngoại lệ kéo dài và kiểm tra xem các quyết định có được đưa ra đúng thẩm quyền hay không.

## 14. Chỉ số theo dõi hết hạn và gia hạn

Chỉ số cần giúp lãnh đạo nhận diện rủi ro đang bị kéo dài, chất lượng kế hoạch khắc phục và hiệu quả của cơ chế cảnh báo.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| Expiring exceptions | Số ngoại lệ sẽ hết hạn trong cửa sổ thời gian xác định | Dự báo khối lượng rà soát và phê duyệt |
| Expired exceptions | Số ngoại lệ đã hết hạn nhưng trạng thái sai lệch chưa được xử lý | Phát hiện vấn đề cần chuyển cấp |
| Renewal rate | Tỷ lệ ngoại lệ được gia hạn trong kỳ trên số ngoại lệ đến hạn | Theo dõi mức độ phụ thuộc vào gia hạn; cần đọc cùng lý do và mức rủi ro |
| Repeat renewal rate | Tỷ lệ ngoại lệ được gia hạn từ lần thứ hai trở lên | Phát hiện ngoại lệ kéo dài |
| On-time closure rate | Tỷ lệ ngoại lệ được đóng trước hoặc đúng hạn | Đo khả năng hoàn thành khắc phục |
| Late submission rate | Tỷ lệ đề nghị gia hạn được gửi sau mốc nội bộ | Đánh giá kỷ luật lập kế hoạch |
| Compensating control failure rate | Tỷ lệ trường hợp control bù trừ thất bại trong thời hạn ngoại lệ | Phát hiện suy giảm hiệu lực |
| Remediation milestone attainment | Tỷ lệ mốc khắc phục hoàn thành đúng hạn | Đánh giá tiến độ thực tế |
| Average exception age | Tuổi trung bình của ngoại lệ đang mở | Nhìn thấy mức tồn đọng |
| High-risk overdue exceptions | Số ngoại lệ rủi ro cao đã hết hạn hoặc quá mốc | Ưu tiên hành động và chuyển cấp |

Không nên đặt mục tiêu giảm renewal rate bằng mọi giá. Một số gia hạn có thể hợp lý khi rủi ro được kiểm soát và kế hoạch mới đáng tin cậy. Chỉ số cần được phân tích cùng risk rating, số lần gia hạn, tiến độ khắc phục, sự cố và hiệu lực control. Mục tiêu quản trị là giảm các ngoại lệ không cần thiết và xử lý đúng hạn, không khuyến khích che giấu hoặc đóng hồ sơ khi chưa đáp ứng.

## 15. Ví dụ thực tế: gia hạn ngoại lệ MFA cho hệ thống cũ

Một tổ chức vận hành ứng dụng quản lý kho từ lâu. Tiêu chuẩn yêu cầu MFA cho tài khoản truy cập từ xa, nhưng ứng dụng cũ không hỗ trợ trực tiếp. Ngoại lệ được phê duyệt trong sáu tháng để tổ chức nâng cấp và thay đổi cơ chế truy cập. Kiểm soát bù trừ gồm truy cập qua bastion có MFA, giới hạn thiết bị quản trị, tài khoản riêng và ghi nhật ký phiên.

### 15.1. Theo dõi trong thời hạn đầu tiên

Risk owner chịu trách nhiệm về rủi ro chiếm tài khoản; control owner theo dõi bastion và nhật ký; action owner phụ trách nâng cấp. Các mốc gồm hoàn thành thiết kế, kiểm thử tích hợp, kiểm thử an toàn và chuyển đổi. GRC gửi cảnh báo trước ngày hết hạn và yêu cầu owner xác nhận tiến độ.

### 15.2. Đánh giá trước khi gia hạn

Đến mốc rà soát, nhà cung cấp cho biết việc nâng cấp chậm do phát sinh lỗi tương thích. Đơn vị cung cấp bằng chứng về phần việc đã hoàn thành, lỗi còn tồn tại và kế hoạch kiểm thử mới. Risk owner đánh giá lại likelihood và impact; control owner cung cấp báo cáo cho thấy bastion vẫn hoạt động, nhưng ghi nhận một lần cảnh báo phiên truy cập không được xử lý đúng thời hạn. GRC yêu cầu phân tích nguyên nhân và biện pháp khắc phục trước khi trình gia hạn.

### 15.3. Quyết định

Người phê duyệt xem xét:

- Rủi ro còn lại sau khi tính đến sự cố cảnh báo.
- Bằng chứng kiểm soát bù trừ và biện pháp khắc phục điểm yếu giám sát.
- Tiến độ thực tế và thời gian cần thiết để hoàn tất nâng cấp.
- Phạm vi tài khoản còn cần ngoại lệ.
- Khả năng giới hạn truy cập hoặc tạm dừng một số chức năng.
- Thẩm quyền và giới hạn thời gian theo chính sách.

Nếu gia hạn được chấp thuận, quyết định ghi thời hạn mới ngắn hơn hoặc phù hợp với tiến độ đã xác minh, yêu cầu xử lý điểm yếu giám sát, lịch kiểm tra dày hơn và mốc hoàn thành kiểm thử. Nếu không đáp ứng điều kiện, ngoại lệ bị từ chối và đơn vị phải giới hạn hoặc dừng truy cập từ xa cho đến khi có giải pháp đáp ứng.

### 15.4. Đóng ngoại lệ

Khi nâng cấp hoàn tất, tổ chức kiểm tra MFA trên mọi đường truy cập trong phạm vi, xác minh tài khoản và thiết bị, rà soát log, cập nhật tài liệu và lưu bằng chứng nghiệm thu. Risk owner xác nhận yêu cầu gốc đã được đáp ứng; GRC đóng ngoại lệ và giữ lịch sử quyết định ban đầu cùng các lần gia hạn.

## 16. Sai lầm thường gặp

- **Tự động gia hạn:** hệ thống kéo dài ngày hết hạn mà không có đánh giá và phê duyệt mới.
- **Coi đề nghị đang chờ là đã được duyệt:** tiếp tục sai lệch sau ngày hết hạn chỉ vì đã gửi biểu mẫu.
- **Không có cảnh báo trước:** phát hiện khi ngoại lệ đã hết hạn và không còn thời gian xử lý.
- **Chỉ thay ngày trong hồ sơ:** không đánh giá lại risk, control, phạm vi hoặc kế hoạch.
- **Không giữ lịch sử:** xóa thời hạn cũ và số lần gia hạn, khiến không thể truy vết.
- **Gia hạn theo lịch dự án:** ngày dự án thay đổi kéo theo ngày ngoại lệ mà không xem xét rủi ro.
- **Dùng lý do chung chung:** không có bằng chứng về nguyên nhân chậm và phần việc đã hoàn thành.
- **Bỏ qua control bù trừ:** giả định biện pháp vẫn hoạt động mà không kiểm tra.
- **Không chuyển cấp ngoại lệ lặp lại:** vấn đề kéo dài không được lãnh đạo xem xét.
- **Đổi ngày hồi tố:** che giấu khoảng thời gian ngoại lệ không còn hiệu lực.
- **Nhầm hết hạn với đóng risk:** ngoại lệ kết thúc nhưng nguyên nhân và rủi ro vẫn còn.
- **Không xem xét nghĩa vụ bên ngoài:** gia hạn nội bộ trái với thời hạn pháp lý hoặc hợp đồng.

## 17. Tự kiểm tra quy trình hết hạn và gia hạn

Khi rà soát một ngoại lệ sắp hết hạn, hãy tự hỏi:

- Ngày bắt đầu, ngày hết hạn, múi giờ và ngày rà soát có được ghi rõ không?
- Owner và người phê duyệt có được chỉ định, thông báo và xác nhận trách nhiệm không?
- Có cảnh báo đủ sớm để thẩm định và quyết định trước ngày hết hạn không?
- Tiến độ khắc phục có bằng chứng và mốc còn lại cụ thể không?
- Rủi ro và kiểm soát bù trừ đã được đánh giá lại theo tình trạng hiện tại chưa?
- Có sự cố, thay đổi tài sản, dữ liệu, nhà cung cấp hoặc nghĩa vụ mới không?
- Lý do gia hạn có căn cứ và các lựa chọn thay thế đã được xem xét chưa?
- Thời hạn mới có phù hợp với risk appetite, tolerance và thẩm quyền không?
- Đề nghị đang chờ có bị nhầm là quyết định gia hạn không?
- Có phương án khi gia hạn bị từ chối hoặc hồ sơ chưa được quyết định trước hạn không?
- Lịch sử ngày hết hạn, số lần gia hạn và phê duyệt có được lưu không?
- Khi ngoại lệ hết hạn, đơn vị có khôi phục đáp ứng, giới hạn hoặc dừng hoạt động theo quy định không?

## 18. Bài tập áp dụng

Một hệ thống nhân sự cũ chưa hỗ trợ phân quyền theo vai trò. Tổ chức đã phê duyệt ngoại lệ trong ba tháng, kèm kiểm soát bù trừ là rà soát quyền hằng tuần và giới hạn truy cập qua mạng quản trị. Trước ngày hết hạn 20 ngày, dự án thay thế hệ thống báo chậm thêm hai tháng. Trong thời gian ngoại lệ, có một lần phát hiện tài khoản của nhân viên đã chuyển đơn vị vẫn còn quyền truy cập dữ liệu lương.

Hãy thực hiện:

1. Xác định những thông tin cần kiểm tra trước khi xem xét gia hạn.
2. Đánh giá tác động của phát hiện tài khoản còn quyền truy cập đối với mức rủi ro và hiệu lực kiểm soát bù trừ.
3. Nêu bằng chứng cần có về tiến độ dự án và lý do chậm.
4. Đề xuất các phương án thay thế hoặc thu hẹp phạm vi ngoại lệ.
5. Xác định vai trò cần tham gia, người phê duyệt và điều kiện chuyển cấp.
6. Thiết kế lịch cảnh báo và mốc nộp hồ sơ để quyết định có trước ngày hết hạn.
7. Mô tả hành động nếu đề nghị gia hạn chưa được quyết định khi ngoại lệ hết hạn.
8. Xác định các trường lịch sử cần lưu nếu gia hạn được chấp thuận.

Một phương án tốt cần đánh giá lại rủi ro từ sự kiện tài khoản tồn đọng, xác minh kiểm soát rà soát quyền có thực sự hoạt động, xem xét biện pháp giới hạn truy cập dữ liệu lương và không coi tiến độ dự án là lý do tự động để gia hạn.

Quản lý hết hạn và gia hạn là cơ chế bảo đảm ngoại lệ luôn có giới hạn, có người chịu trách nhiệm và được xem xét lại dựa trên tình trạng thực tế. Khi ngày hết hạn được theo dõi chủ động, đề nghị gia hạn được thẩm định như một quyết định mới và lịch sử được lưu đầy đủ, tổ chức có thể tránh việc chấp nhận rủi ro tạm thời biến thành trạng thái lâu dài, đồng thời duy trì khả năng giải trình trước lãnh đạo và kiểm toán.
