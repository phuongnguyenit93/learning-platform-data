# Risk trước và sau kiểm soát

## Mở đầu: hiểu phần rủi ro kiểm soát có thể giảm và phần vẫn còn lại

Một doanh nghiệp vận hành hệ thống quản lý khách hàng trên nền tảng đám mây. Tài khoản quản trị có thể truy cập dữ liệu cá nhân và cấu hình dịch vụ. Nếu kẻ tấn công chiếm được tài khoản này, họ có thể đọc dữ liệu, thay đổi cấu hình hoặc làm gián đoạn dịch vụ. Trước khi xem xét các biện pháp bảo vệ, tổ chức đánh giá kịch bản có khả năng xảy ra và hậu quả rất lớn. Sau đó, nhóm công nghệ triển khai xác thực đa yếu tố, quản lý tài khoản đặc quyền, giám sát đăng nhập và sao lưu độc lập. Những biện pháp này làm giảm khả năng chiếm quyền, giúp phát hiện sớm và rút ngắn thời gian phục hồi. Tuy nhiên, chúng không loại bỏ hoàn toàn nguy cơ: tài khoản vẫn có thể bị lạm dụng, cấu hình vẫn có thể sai và dữ liệu vẫn có thể bị truy cập trái phép.

Để ra quyết định đúng, tổ chức cần phân biệt **inherent risk (rủi ro vốn có)** và **residual risk (rủi ro còn lại)**. Rủi ro vốn có mô tả mức phơi nhiễm của kịch bản trước khi xét hiệu lực của các kiểm soát. Rủi ro còn lại mô tả mức rủi ro vẫn tồn tại sau khi đã xét các kiểm soát thực sự được thiết kế và vận hành. Hai góc nhìn giúp tổ chức hiểu bản chất của kịch bản, đánh giá đóng góp của kiểm soát và xác định phần rủi ro cần tiếp tục xử lý hoặc chấp nhận.

Trong module **SECURITY_GOVERNANCE_RISK**, so sánh rủi ro trước và sau kiểm soát hỗ trợ các bước nhận diện tài sản, đánh giá khả năng và tác động, lựa chọn phương án ứng phó, so sánh với khẩu vị rủi ro và theo dõi rủi ro còn lại. Kết quả cần gắn với chủ sở hữu rủi ro, chủ sở hữu kiểm soát, bằng chứng và thẩm quyền quyết định.

Điểm số sau kiểm soát không tự động thấp hơn chỉ vì tổ chức đã mua công cụ hoặc ban hành quy trình. Chỉ những kiểm soát có liên quan đến kịch bản, được triển khai đúng phạm vi và có bằng chứng về hiệu lực mới có cơ sở làm thay đổi đánh giá. Một kiểm soát phòng ngừa có thể giảm khả năng xảy ra; một kiểm soát khôi phục có thể giảm tác động; một số kiểm soát ảnh hưởng đến cả hai. Phân biệt đúng cơ chế này là điều kiện để đánh giá residual risk đáng tin cậy.

## 1. Inherent risk và residual risk là gì?

### 1.1. Rủi ro vốn có (inherent risk)

Inherent risk là mức rủi ro của một kịch bản trước khi tính đến hiệu lực của các kiểm soát được thiết kế để quản lý kịch bản đó. Nó giúp trả lời: nếu chưa xét các biện pháp kiểm soát, tổ chức có thể chịu mức phơi nhiễm nào từ tài sản, hoạt động, mối đe dọa và điểm yếu đang xem xét?

Đánh giá rủi ro vốn có cần mô tả kịch bản cụ thể, chẳng hạn:

> Do tài khoản quản trị có quyền truy cập rộng vào hệ thống CRM, kẻ tấn công có thể chiếm đoạt tài khoản và truy cập dữ liệu khách hàng, dẫn đến tiết lộ thông tin, chi phí xử lý sự cố, nghĩa vụ pháp lý và suy giảm niềm tin.

Khi đánh giá inherent risk, nhóm phân tích ước lượng khả năng và tác động theo phương pháp tổ chức quy định, với giả định chưa ghi nhận hiệu lực của các kiểm soát đang có. Các điều kiện nền như mức độ quan trọng của tài sản, mức phơi nhiễm, môi trường hoạt động và năng lực của tác nhân vẫn cần được xem xét. Inherent risk không phải một kịch bản tưởng tượng tách rời thực tế.

### 1.2. Rủi ro còn lại (residual risk)

Residual risk là mức rủi ro còn tồn tại sau khi đã xem xét các kiểm soát hiện có và hiệu lực thực tế của chúng. Nó trả lời: với những biện pháp đang được triển khai và vận hành, tổ chức còn có thể chịu mức rủi ro nào?

Ví dụ, hệ thống CRM đã áp dụng MFA cho tài khoản quản trị, PAM để cấp quyền theo phiên, cảnh báo đăng nhập bất thường và sao lưu độc lập. Các kiểm soát có thể:

- Làm giảm khả năng tài khoản bị chiếm đoạt.
- Giới hạn thời gian và phạm vi sử dụng quyền đặc quyền.
- Tăng khả năng phát hiện hành vi bất thường.
- Giảm thời gian khôi phục nếu dữ liệu hoặc dịch vụ bị ảnh hưởng.

Rủi ro vẫn còn vì kiểm soát có thể bị vượt qua, cấu hình có thể sai, tài khoản hợp lệ có thể bị lạm dụng hoặc sự cố có thể phát sinh từ một đường tấn công khác. Residual risk cần phản ánh phần phơi nhiễm còn lại sau khi đánh giá bằng chứng, không phải mức rủi ro mà tổ chức mong muốn có được.

### 1.3. Phân biệt với target residual risk

Trong kế hoạch xử lý rủi ro, tổ chức có thể đặt mục tiêu mức rủi ro sẽ đạt được sau khi triển khai các biện pháp dự kiến. Cần phân biệt:

- **Current residual risk:** rủi ro còn lại hiện tại, sau khi xét các kiểm soát đang thực sự hoạt động.
- **Target residual risk:** mức rủi ro còn lại mục tiêu sau khi hoàn thành các biện pháp xử lý đã được phê duyệt.
- **Inherent risk:** mức rủi ro trước khi xét hiệu lực kiểm soát.

Một kiểm soát mới đang trong kế hoạch hoặc đang thử nghiệm không được tính như kiểm soát đã hoạt động khi đánh giá current residual risk. Có thể dùng nó trong kịch bản mục tiêu, nhưng phải ghi rõ điều kiện và thời hạn.

### So sánh ba khái niệm

| Khái niệm | Thời điểm/góc nhìn | Câu hỏi chính |
| --- | --- | --- |
| Inherent risk | Trước khi xét kiểm soát | Kịch bản có thể gây phơi nhiễm gì nếu chưa tính biện pháp kiểm soát? |
| Current residual risk | Sau khi xét kiểm soát đang vận hành | Với kiểm soát hiện có, phần rủi ro nào vẫn còn? |
| Target residual risk | Sau khi giả định hoàn thành kế hoạch xử lý | Nếu các biện pháp dự kiến hoạt động như thiết kế, mức rủi ro mục tiêu là gì? |

## 2. Vì sao cần đánh giá rủi ro trước và sau kiểm soát?

**Hiểu mức phơi nhiễm ban đầu.** Inherent risk giúp nhận diện kịch bản nào có hậu quả tiềm tàng lớn, ngay cả khi hiện tại tổ chức đã có nhiều biện pháp bảo vệ.

**Đánh giá đóng góp của kiểm soát.** So sánh hai góc nhìn giúp xem kiểm soát có thực sự giảm khả năng hoặc tác động như kỳ vọng không.

**Xác định khoảng trống.** Nếu residual risk vẫn cao, tổ chức có thể cần kiểm soát bổ sung, thay đổi kiến trúc, giảm phạm vi hoạt động hoặc chuyển cấp quyết định.

**Ưu tiên đầu tư.** Rủi ro vốn có cao nhưng residual risk thấp và được chứng minh tốt có thể cần mức ưu tiên khác với rủi ro có inherent risk trung bình nhưng kiểm soát yếu hoặc thiếu bằng chứng.

**So sánh với khẩu vị rủi ro.** Người có thẩm quyền cần biết residual risk có nằm trong giới hạn được chấp nhận hay không.

**Giải trình trách nhiệm.** Chủ sở hữu rủi ro và chủ sở hữu kiểm soát có thể giải thích kiểm soát nào được dùng, ai vận hành, bằng chứng gì chứng minh hiệu lực và phần rủi ro nào vẫn cần theo dõi.

**Theo dõi thay đổi.** Khi tài sản, mối đe dọa, công nghệ hoặc hiệu lực kiểm soát thay đổi, residual risk cần được đánh giá lại.

Không nên sử dụng inherent risk như một điểm số để gây áp lực hoặc quy trách nhiệm cho đơn vị. Mục tiêu là hiểu mức phơi nhiễm và hiệu quả kiểm soát để ra quyết định, không phải chứng minh một nhóm có rủi ro cao hơn nhóm khác.

## 3. Mối quan hệ giữa kịch bản, kiểm soát và rủi ro

Đánh giá trước và sau kiểm soát chỉ có ý nghĩa khi cả hai cùng dựa trên một kịch bản và phạm vi tương đương. Nếu thay đổi kịch bản, tài sản hoặc kỳ thời gian, chênh lệch điểm số có thể không phản ánh hiệu quả kiểm soát.

Một kịch bản rủi ro nên mô tả:

1. Tài sản, dữ liệu, dịch vụ hoặc mục tiêu bị ảnh hưởng.
2. Mối đe dọa hoặc nguồn gây rủi ro.
3. Điểm yếu hoặc điều kiện tạo cơ hội cho sự kiện.
4. Sự kiện có thể xảy ra.
5. Hậu quả nếu sự kiện xảy ra.
6. Phạm vi và khoảng thời gian đánh giá.
7. Các kiểm soát có liên quan đến kịch bản.

Ví dụ:

> Do tài khoản nhà cung cấp có quyền truy cập từ xa chưa được giới hạn theo thời gian và phạm vi, người ngoài có thể chiếm đoạt hoặc lạm dụng tài khoản để truy cập máy chủ sản xuất, dẫn đến truy cập dữ liệu khách hàng và gián đoạn dịch vụ.

Các kiểm soát liên quan có thể gồm tài khoản định danh riêng, MFA, quyền truy cập theo phiên, phê duyệt của chủ sở hữu dịch vụ, phân đoạn mạng, ghi nhật ký và giám sát. Một kiểm soát không liên quan trực tiếp đến đường diễn biến của kịch bản không nên được dùng để giảm điểm residual risk.

### Sơ đồ đánh giá

\`\`\`mermaid
flowchart TD
    A[Nhận diện tài sản và kịch bản] --> B[Đánh giá inherent likelihood và impact]
    B --> C[Inherent risk]
    C --> D[Liệt kê kiểm soát liên quan]
    D --> E[Đánh giá thiết kế, triển khai và vận hành]
    E --> F[Xác định tác động kiểm soát lên likelihood/impact]
    F --> G[Đánh giá current residual risk]
    G --> H{So với khẩu vị rủi ro?}
    H -->|Trong ngưỡng| I[Theo dõi và rà soát]
    H -->|Vượt ngưỡng| J[Chọn phương án xử lý hoặc chuyển cấp]
    J --> K[Triển khai kiểm soát bổ sung]
    K --> L[Kiểm tra hiệu lực và đánh giá lại]
    L --> G
\`\`\`

## 4. Đánh giá inherent risk

Đánh giá inherent risk cần được thực hiện theo phương pháp và thang đo đã phê duyệt. Tổ chức có thể dùng đánh giá định tính, định lượng hoặc kết hợp.

### 4.1. Xác định bối cảnh trước kiểm soát

Nhóm đánh giá cần hiểu:

- Giá trị và mức độ quan trọng của tài sản.
- Loại dữ liệu và mức nhạy cảm.
- Mức phơi nhiễm với Internet, người dùng, đối tác hoặc môi trường vật lý.
- Mục tiêu và dịch vụ phụ thuộc vào tài sản.
- Mối đe dọa có liên quan và năng lực tác nhân.
- Điểm yếu hoặc điều kiện có thể bị khai thác.
- Hậu quả trực tiếp, gián tiếp và hiệu ứng dây chuyền.

Không cần giả định tổ chức không có mọi biện pháp bảo vệ trong thực tế. Inherent risk là góc nhìn đánh giá chưa ghi nhận tác dụng giảm rủi ro của các kiểm soát; điều kiện kịch bản vẫn phải hợp lý và phù hợp với môi trường.

### 4.2. Đánh giá inherent likelihood

Likelihood phản ánh khả năng kịch bản xảy ra trong khoảng thời gian xác định, trước khi xét hiệu lực kiểm soát. Có thể xem xét:

- Mức độ phổ biến và hoạt động của mối đe dọa.
- Mức phơi nhiễm của tài sản.
- Mức độ dễ khai thác điểm yếu.
- Tần suất sự kiện tương tự trong nội bộ hoặc ngành.
- Mức hấp dẫn của tài sản đối với tác nhân.
- Các điều kiện nền làm tăng cơ hội xảy ra.

Nếu sử dụng dữ liệu lịch sử, cần xem xét khả năng thiếu phát hiện hoặc báo cáo. Không nên coi việc chưa từng có sự cố là bằng chứng chắc chắn rằng likelihood bằng không.

### 4.3. Đánh giá inherent impact

Impact phản ánh hậu quả nếu kịch bản xảy ra, trước khi xét kiểm soát làm giảm tác động. Cần xem xét các chiều phù hợp:

- Tài chính và tổn thất trực tiếp/gián tiếp.
- Gián đoạn hoạt động và dịch vụ.
- Tính bảo mật, toàn vẹn và sẵn sàng.
- Quyền riêng tư và tác động đến cá nhân.
- Pháp lý, quy định và hợp đồng.
- Danh tiếng và niềm tin.
- Mục tiêu chiến lược.
- An toàn con người hoặc môi trường nếu có liên quan.

Một kiểm soát phòng ngừa có thể giảm likelihood nhưng không làm thay đổi hậu quả nếu sự kiện vẫn xảy ra. Vì vậy, cần giữ rõ impact vốn có trước khi xét các biện pháp giảm tác động.

### 4.4. Ghi giả định và giới hạn

Hồ sơ inherent risk nên nêu:

- Kịch bản và phạm vi.
- Kỳ thời gian đánh giá.
- Thang đo và phương pháp.
- Dữ liệu và nguồn.
- Giả định về mối đe dọa, điểm yếu và hậu quả.
- Những kiểm soát chưa được xét trong phần inherent.
- Mức độ tin cậy và điểm chưa chắc chắn.

Việc ghi rõ giả định giúp người khác hiểu vì sao đánh giá được đưa ra và tránh so sánh hai điểm số được tạo bằng phương pháp khác nhau.

## 5. Nhận diện và phân loại kiểm soát

Trước khi tính residual risk, cần xác định kiểm soát nào thực sự có liên quan đến kịch bản. Kiểm soát là biện pháp được thiết kế để duy trì hoặc thay đổi rủi ro. Một kiểm soát có thể là chính sách, quy trình, phân quyền, cấu hình kỹ thuật, giám sát hoặc cơ chế phục hồi.

### 5.1. Phân loại theo chức năng

| Loại kiểm soát | Mục đích | Ví dụ |
| --- | --- | --- |
| Phòng ngừa (preventive) | Giảm khả năng sự kiện xảy ra hoặc ngăn đường tấn công | MFA, quyền tối thiểu, phân đoạn mạng, phê duyệt thay đổi |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch kịp thời | SIEM, EDR, rà soát nhật ký, cảnh báo truy cập bất thường |
| Khắc phục (corrective) | Xử lý hậu quả và khôi phục trạng thái phù hợp | Vá lỗi, thu hồi quyền, khôi phục dữ liệu, sửa cấu hình |
| Hạn chế tác động (mitigating) | Giới hạn phạm vi hoặc mức độ tổn hại | Giới hạn quyền, giới hạn xuất dữ liệu, cô lập vùng mạng |
| Phục hồi (recovery) | Khôi phục hoạt động và dữ liệu sau sự kiện | Backup bất biến, DR site, diễn tập phục hồi |

Một kiểm soát có thể phục vụ nhiều chức năng. Ví dụ, EDR vừa phát hiện hành vi bất thường vừa có thể cô lập thiết bị. Khi đánh giá, cần xác định cơ chế cụ thể nào làm giảm likelihood hoặc impact.

### 5.2. Phân loại theo cách thực hiện

- **Kiểm soát quản trị:** chính sách, tiêu chuẩn, phân công trách nhiệm, đánh giá rủi ro và quản lý ngoại lệ.
- **Kiểm soát con người:** đào tạo, xác nhận độc lập, phân tách nhiệm vụ và rà soát của quản lý.
- **Kiểm soát quy trình:** phê duyệt, đối chiếu, kiểm tra, bàn giao và quy trình xử lý ngoại lệ.
- **Kiểm soát kỹ thuật:** MFA, mã hóa, firewall, EDR, PAM, DLP và quản lý cấu hình.
- **Kiểm soát vật lý:** kiểm soát ra vào, khóa, camera, cảm biến và nguồn điện dự phòng.

### 5.3. Kiểm soát hiện có và kiểm soát dự kiến

Phải phân biệt trạng thái:

| Trạng thái | Có được tính vào current residual risk? | Cách ghi nhận |
| --- | --- | --- |
| Đã triển khai và có bằng chứng vận hành | Có, theo mức hiệu lực được xác minh | Ghi phạm vi, chủ sở hữu và kết quả kiểm tra |
| Đã triển khai nhưng chưa kiểm tra hiệu lực | Chỉ tính với mức thận trọng theo phương pháp | Ghi rõ thiếu bằng chứng hoặc chưa đủ chu kỳ |
| Đang triển khai | Không coi là kiểm soát đã hoạt động đầy đủ | Ghi tiến độ, phạm vi còn thiếu và rủi ro chuyển tiếp |
| Đã được phê duyệt nhưng chưa triển khai | Không | Ghi là kế hoạch xử lý |
| Đề xuất hoặc đang cân nhắc | Không | Ghi như lựa chọn, không giảm residual risk hiện tại |
| Không còn hoạt động hoặc hết hiệu lực | Không | Cập nhật trạng thái và đánh giá lại |

Nếu một kiểm soát chỉ bao phủ một phần tài sản, cần phản ánh phần chưa được bảo vệ. Không nên áp dụng hiệu quả của kiểm soát trên một hệ thống cho toàn bộ nhóm hệ thống mà không có bằng chứng.

## 6. Đánh giá hiệu lực kiểm soát

Đánh giá residual risk phụ thuộc vào việc hiểu kiểm soát có thực sự làm giảm rủi ro hay không. Cần phân biệt ba khía cạnh:

### 6.1. Tính phù hợp của thiết kế (design effectiveness)

Kiểm soát có được thiết kế để xử lý đúng nguyên nhân, sự kiện hoặc hậu quả của kịch bản không? Thiết kế cần xác định mục tiêu, phạm vi, người chịu trách nhiệm, tần suất, điều kiện kích hoạt và cách xử lý ngoại lệ.

Ví dụ, chính sách yêu cầu rà soát quyền đặc quyền mỗi quý nhưng không chỉ định chủ sở hữu, nguồn danh sách tài khoản hoặc cách xử lý quyền không được xác nhận. Thiết kế này chưa đủ để bảo đảm rủi ro được quản lý.

### 6.2. Mức độ triển khai và bao phủ (implementation/coverage)

Kiểm soát đã được triển khai trên toàn bộ phạm vi cần bảo vệ chưa? Cần kiểm tra:

- Hệ thống, tài khoản, địa điểm và dữ liệu nào được bao phủ?
- Có tài khoản đặc quyền, dịch vụ hoặc nhà cung cấp bị bỏ sót không?
- Cấu hình thực tế có đúng với thiết kế không?
- Người vận hành có được đào tạo và cấp quyền phù hợp không?
- Có ngoại lệ hoặc thành phần cũ không hỗ trợ kiểm soát không?

### 6.3. Hiệu lực vận hành (operating effectiveness)

Kiểm soát có được thực hiện đúng, đủ và liên tục trong thực tế không? Bằng chứng có thể gồm nhật ký, mẫu rà soát, kết quả thử nghiệm, ticket, báo cáo cấu hình và biên bản xác nhận.

Ví dụ, MFA được bật không đồng nghĩa mọi đăng nhập quản trị đều được bảo vệ. Cần kiểm tra loại xác thực, tài khoản ngoại lệ, tài khoản dịch vụ, cơ chế khôi phục và khả năng bị bỏ qua.

### 6.4. Thang đánh giá hiệu lực kiểm soát minh họa

| Mức | Mô tả | Cách sử dụng khi đánh giá |
| --- | --- | --- |
| 0 - Không hiệu lực | Không có kiểm soát hoặc kiểm soát không xử lý được kịch bản | Không giảm rủi ro |
| 1 - Yếu | Thiết kế thiếu, bao phủ thấp hoặc thường xuyên không được thực hiện | Chỉ ghi nhận tác động rất hạn chế nếu có bằng chứng |
| 2 - Một phần | Có thiết kế và triển khai nhưng còn khoảng trống đáng kể | Giảm một phần theo phạm vi đã xác minh |
| 3 - Tốt | Thiết kế phù hợp, bao phủ rộng, vận hành có bằng chứng | Có thể ghi nhận mức giảm đáng kể theo phương pháp |
| 4 - Mạnh | Kiểm soát được kiểm tra độc lập, vận hành ổn định và có khả năng phát hiện/khắc phục sai lệch | Mức giảm có căn cứ tốt hơn, vẫn phải xét phụ thuộc và giới hạn |

Đây là ví dụ thang nội bộ, không phải chuẩn phổ quát. Không nên chuyển thẳng mức hiệu lực thành một tỷ lệ giảm rủi ro nếu chưa có phương pháp hiệu chuẩn.

## 7. Đánh giá residual risk

Sau khi xác định kiểm soát, nhóm đánh giá xem chúng tác động đến khả năng và hậu quả ra sao.

### 7.1. Residual likelihood

Residual likelihood là khả năng kịch bản vẫn xảy ra sau khi xét các kiểm soát có tác dụng phòng ngừa hoặc phát hiện sớm. Cần xem:

- Kiểm soát phòng ngừa có ngăn hoặc làm khó đường tấn công không?
- Phạm vi bao phủ có đầy đủ không?
- Tác nhân có thể vượt qua hoặc né tránh kiểm soát không?
- Có đường tấn công thay thế không?
- Kiểm soát phát hiện có đủ nhanh để ngăn sự kiện trở thành tổn thất không?
- Các kiểm soát có phụ thuộc vào cùng một danh tính, mạng hoặc nhà cung cấp không?

Kiểm soát phát hiện có thể giảm khả năng một sự kiện phát triển thành tổn thất nếu phát hiện và khống chế trước khi hậu quả xảy ra. Tuy nhiên, nếu kiểm soát chỉ phát hiện sau khi dữ liệu đã bị lấy cắp, nó có thể không làm giảm impact của việc tiết lộ dữ liệu.

### 7.2. Residual impact

Residual impact là hậu quả dự kiến sau khi xét các kiểm soát có khả năng giới hạn phạm vi, thời gian hoặc mức tổn hại.

Ví dụ:

- Phân đoạn mạng có thể hạn chế phạm vi lan truyền.
- Giới hạn quyền truy cập có thể giảm lượng dữ liệu có thể bị xem hoặc xuất.
- Sao lưu độc lập có thể giảm thời gian mất dịch vụ và mất dữ liệu.
- Quy trình ứng phó và diễn tập có thể rút ngắn thời gian khống chế, phục hồi.
- Mã hóa có thể giảm khả năng đọc dữ liệu khi thiết bị hoặc bản sao bị lấy cắp, tùy cách quản lý khóa và ngữ cảnh truy cập.

Một số kiểm soát không làm giảm hậu quả của một sự kiện đã xảy ra. Ví dụ, MFA có thể làm giảm likelihood chiếm đoạt tài khoản nhưng không tự giảm số hồ sơ bị lộ nếu kẻ tấn công đã truy cập và xuất dữ liệu. Không nên giảm impact chỉ vì có MFA.

### 7.3. Tổng hợp residual risk

Residual risk được đánh giá bằng cách kết hợp residual likelihood và residual impact theo ma trận hoặc mô hình được tổ chức phê duyệt. Không nên dùng phép trừ đơn giản như “inherent score trừ điểm kiểm soát” nếu phương pháp không định nghĩa rõ cơ sở và hiệu chuẩn.

Nếu tổ chức dùng ma trận 5 × 5, có thể đánh giá lại từng trục sau khi xét kiểm soát:

| Thành phần | Trước kiểm soát | Sau kiểm soát |
| --- | --- | --- |
| Likelihood | 4 - Có khả năng cao | 2 - Ít khả năng |
| Impact | 5 - Nghiêm trọng | 4 - Lớn |
| Điểm tích theo ma trận minh họa | 20 | 8 |
| Mức tổng thể theo thang minh họa | Rất cao | Cao |

Điểm số chỉ là ví dụ. Impact giảm từ 5 xuống 4 chỉ hợp lý nếu có kiểm soát thực sự giới hạn hậu quả và bằng chứng hỗ trợ. Nếu kiểm soát chỉ phòng ngừa, impact có thể vẫn là 5 dù likelihood giảm.

## 8. Không đồng nhất residual risk với risk appetite

Residual risk là kết quả đánh giá mức rủi ro còn lại. Risk appetite là mức và loại rủi ro tổ chức sẵn sàng chấp nhận để theo đuổi mục tiêu; risk tolerance hoặc ngưỡng chịu đựng cụ thể hóa giới hạn có thể chấp nhận trong phạm vi nhất định.

Sau khi đánh giá residual risk, tổ chức cần so sánh với khẩu vị và ngưỡng:

- **Trong khẩu vị:** có thể tiếp tục hoạt động và theo dõi theo cơ chế đã quy định.
- **Gần ngưỡng:** cần theo dõi chặt, xác định điều kiện cảnh báo và thời điểm đánh giá lại.
- **Vượt ngưỡng:** cần xử lý, giảm phơi nhiễm, tránh hoạt động hoặc trình cấp có thẩm quyền.
- **Không được phép chấp nhận:** có thể do nghĩa vụ bắt buộc, an toàn con người hoặc giới hạn chính sách; cần đáp ứng yêu cầu thay vì xin chấp nhận như một ngoại lệ thông thường.

Việc residual risk nằm trong khẩu vị không có nghĩa là tổ chức được ngừng giám sát. Mối đe dọa, tài sản, kiểm soát và môi trường có thể thay đổi. Việc chấp nhận cần có chủ sở hữu, căn cứ, thời hạn hoặc sự kiện kích hoạt xem xét lại theo quy định.

### Ví dụ so sánh với khẩu vị

Một dịch vụ khách hàng có residual risk mức Cao, trong khi ngưỡng chấp nhận của tổ chức đối với rủi ro lộ dữ liệu cá nhân là Trung bình. Chủ sở hữu rủi ro không thể tự kết luận rằng mức Cao là chấp nhận được vì dịch vụ đang hoạt động ổn định. Cần trình phương án bổ sung, hạn chế dữ liệu hoặc thay đổi hoạt động đến khi rủi ro nằm trong ngưỡng, hoặc chuyển cấp theo cơ chế ngoại lệ nếu tổ chức có thẩm quyền cho phép.

## 9. Ví dụ thực hành: đánh giá trước và sau kiểm soát

Một công ty sử dụng nền tảng CRM để lưu thông tin khách hàng. Tài khoản quản trị có quyền xuất dữ liệu và thay đổi cấu hình. Kịch bản cần đánh giá là tài khoản bị chiếm đoạt và dữ liệu bị truy cập trái phép.

### 9.1. Mô tả kịch bản

> Do tài khoản quản trị có quyền rộng và có thể được truy cập từ xa, tác nhân có thể chiếm đoạt thông tin xác thực hoặc lạm dụng phiên hợp lệ để truy cập dữ liệu khách hàng, dẫn đến lộ dữ liệu, chi phí ứng phó và ảnh hưởng quyền riêng tư.

### 9.2. Đánh giá inherent risk

Giả sử tổ chức sử dụng thang likelihood và impact 5 mức:

| Thành phần | Mức | Căn cứ minh họa |
| --- | --- | --- |
| Inherent likelihood | 4 - Có khả năng cao | Tài khoản truy cập từ xa, dữ liệu xác thực có thể bị phishing; tài khoản có quyền rộng |
| Inherent impact | 5 - Nghiêm trọng | Có thể truy cập dữ liệu nhạy cảm và ảnh hưởng nhiều khách hàng |
| Inherent risk | 20 - Rất cao | Theo ma trận 5 × 5 minh họa |

### 9.3. Liệt kê kiểm soát hiện có

| Kiểm soát | Mục tiêu | Bằng chứng cần xem |
| --- | --- | --- |
| MFA cho tài khoản quản trị | Giảm khả năng chiếm đoạt bằng mật khẩu đơn lẻ | Cấu hình, danh sách tài khoản, kiểm tra phương thức xác thực |
| PAM và cấp quyền theo phiên | Giới hạn quyền và thời gian sử dụng | Nhật ký phê duyệt, phiên truy cập và thu hồi quyền |
| Rà soát quyền định kỳ | Loại bỏ quyền không còn cần thiết | Báo cáo rà soát, xác nhận chủ sở hữu và ticket thu hồi |
| Giám sát đăng nhập và xuất dữ liệu | Phát hiện hành vi bất thường | Cảnh báo, truy vấn, kết quả xử lý và thời gian phản hồi |
| Phân đoạn mạng | Hạn chế truy cập từ CRM sang hệ thống khác | Sơ đồ mạng, luật firewall và kết quả kiểm thử |
| Sao lưu độc lập | Hạn chế thời gian và tổn thất khi dữ liệu bị phá hoại | Nhật ký, kết quả kiểm thử khôi phục và quyền quản trị backup |

### 9.4. Đánh giá hiệu lực kiểm soát

Nhóm đánh giá kiểm tra rằng MFA bao phủ toàn bộ tài khoản quản trị, PAM thực sự giới hạn phiên, rà soát quyền có bằng chứng hoàn tất và cảnh báo được xử lý đúng thời hạn. Nếu một số tài khoản dịch vụ không hỗ trợ MFA hoặc bản sao lưu dùng chung miền quản trị, các khoảng trống này phải được ghi nhận.

Giả sử bằng chứng cho thấy các kiểm soát có thiết kế phù hợp và phần lớn hoạt động tốt, nhưng vẫn còn một số tài khoản dịch vụ chưa được chuyển đổi và khả năng phát hiện xuất dữ liệu chưa bao phủ toàn bộ. Nhóm không nên chấm hiệu lực tuyệt đối; cần phản ánh phần bao phủ và ngoại lệ.

### 9.5. Đánh giá residual risk

Giả sử sau khi xét kiểm soát:

| Thành phần | Mức | Giải thích |
| --- | --- | --- |
| Residual likelihood | 2 - Ít khả năng | MFA, PAM và giám sát làm giảm cơ hội chiếm đoạt và kéo dài thời gian lạm dụng |
| Residual impact | 4 - Lớn | Phân đoạn và giới hạn quyền giảm phạm vi, nhưng dữ liệu nhạy cảm vẫn có thể bị truy cập |
| Residual risk | 8 - Cao | Theo ma trận 5 × 5 minh họa |

Impact không giảm xuống mức thấp vì vẫn có khả năng một tài khoản đặc quyền bị lạm dụng và dữ liệu bị xuất. Sao lưu giúp phục hồi dữ liệu và dịch vụ nhưng không thể thu hồi bản sao dữ liệu đã bị tiết lộ. Điều này cho thấy cần đánh giá riêng từng hậu quả, không giả định một kiểm soát xử lý mọi chiều tác động.

### 9.6. Quyết định và kế hoạch xử lý

Nếu khẩu vị của tổ chức yêu cầu rủi ro lộ dữ liệu nhạy cảm không vượt mức Trung bình, residual risk mức Cao cần được xử lý tiếp. Các hành động có thể gồm:

- Loại bỏ hoặc chuyển đổi tài khoản dịch vụ chưa hỗ trợ xác thực mạnh.
- Giảm quyền xuất dữ liệu và yêu cầu phê duyệt độc lập.
- Bổ sung phát hiện và cảnh báo xuất dữ liệu bất thường.
- Kiểm tra lại phân đoạn và quyền của nhà cung cấp.
- Thử nghiệm quy trình ứng phó khi tài khoản đặc quyền bị chiếm đoạt.
- Xác định thời hạn, người phụ trách và bằng chứng hoàn tất.

Sau khi hoàn thành, tổ chức cần kiểm tra hiệu lực và đánh giá lại residual risk. Chỉ khi có bằng chứng mới được cập nhật điểm số.

## 10. Các cách định lượng mức giảm rủi ro

Tổ chức có thể dùng các phương pháp khác nhau để ước lượng tác động của kiểm soát. Cách chọn phụ thuộc dữ liệu, mức trưởng thành và loại quyết định.

### 10.1. Đánh giá định tính

Đánh giá định tính sử dụng thang mức và tiêu chí mô tả. Nhóm đánh giá xem kiểm soát làm thay đổi likelihood hoặc impact từ mức nào sang mức nào, kèm căn cứ.

Ưu điểm:

- Dễ áp dụng khi dữ liệu định lượng hạn chế.
- Có thể xem xét tác động phi tài chính.
- Dễ giải thích với chủ sở hữu rủi ro và lãnh đạo.

Hạn chế:

- Phụ thuộc nhận định của người đánh giá.
- Khó so sánh giữa đơn vị nếu tiêu chí không rõ.
- Có nguy cơ đánh giá quá cao hiệu quả kiểm soát nếu thiếu bằng chứng.

Để tăng nhất quán, cần định nghĩa thang đo, tổ chức hiệu chỉnh giữa các nhóm và ghi căn cứ cho mọi thay đổi.

### 10.2. Đánh giá định lượng

Khi có dữ liệu, tổ chức có thể ước lượng tác động kiểm soát đến:

- Tần suất sự kiện gây tổn thất.
- Xác suất một sự kiện dẫn đến tổn thất.
- Mức độ tổn thất trung bình hoặc phân bố tổn thất.
- Thời gian gián đoạn và chi phí phục hồi.
- Phạm vi dữ liệu hoặc số người bị ảnh hưởng.

Ví dụ, trước kiểm soát, mô hình ước lượng 0,4 sự kiện gây tổn thất/năm, với tổn thất trung bình 600 triệu đồng/sự kiện. Sau khi triển khai kiểm soát có bằng chứng, tần suất ước lượng còn 0,15 sự kiện/năm và mức tổn thất trung bình còn 450 triệu đồng/sự kiện. Tổn thất kỳ vọng minh họa:

\[
\text{Inherent AEL} = 0{,}4 \times 600 = 240 \text{ triệu đồng/năm}
\]

\[
\text{Residual AEL} = 0{,}15 \times 450 = 67{,}5 \text{ triệu đồng/năm}
\]

Mức giảm ước lượng là 172,5 triệu đồng/năm theo giả định của mô hình. Đây không phải khoản tiết kiệm chắc chắn; kết quả phụ thuộc chất lượng dữ liệu, giả định, phạm vi và hiệu lực kiểm soát. Cần kiểm tra xem các thành phần tổn thất có bị tính trùng và kiểm soát thực sự tác động đến tham số nào.

### 10.3. Không trừ điểm kiểm soát một cách máy móc

Một số phương pháp nội bộ dùng trọng số hoặc hệ số kiểm soát. Nếu sử dụng, cần có định nghĩa, cơ sở hiệu chuẩn và kiểm chứng. Không nên áp dụng công thức kiểu:

\[
\text{Residual score} = \text{Inherent score} - \text{Control score}
\]

trừ khi phương pháp đã được thiết kế, kiểm định và phê duyệt cho mục đích đó. Điểm likelihood và impact thường là thang thứ bậc; phép trừ có thể không có ý nghĩa toán học. Cách rõ hơn là đánh giá lại likelihood và impact sau khi xét kiểm soát theo cùng tiêu chí.

## 11. Tương tác giữa các kiểm soát và rủi ro tổng hợp

Một kịch bản thường có nhiều kiểm soát. Hiệu quả tổng hợp không nhất thiết bằng tổng hiệu quả riêng lẻ.

### 11.1. Kiểm soát bổ trợ

Các kiểm soát có thể bổ trợ nhau:

- MFA làm khó việc chiếm tài khoản.
- PAM giới hạn quyền và thời gian truy cập.
- SIEM phát hiện hành vi bất thường.
- Phân đoạn mạng hạn chế di chuyển ngang.
- Backup độc lập giúp phục hồi sau phá hoại.

Các lớp kiểm soát tạo nhiều cơ hội ngăn chặn hoặc giảm hậu quả. Tuy nhiên, cần kiểm tra chúng có độc lập đủ mức hay cùng phụ thuộc một nền tảng danh tính, mạng hoặc quản trị.

### 11.2. Kiểm soát có phụ thuộc chung

Nếu MFA, PAM và hệ thống giám sát cùng phụ thuộc một dịch vụ định danh, một sự cố định danh có thể làm nhiều kiểm soát suy yếu đồng thời. Khi đánh giá residual risk, cần xét:

- Thành phần chung và điểm lỗi đơn.
- Quyền quản trị của các hệ thống kiểm soát.
- Khả năng kiểm soát bị vô hiệu hóa cùng lúc.
- Nhà cung cấp hoặc vùng hạ tầng dùng chung.
- Quy trình khẩn cấp có thể bỏ qua kiểm soát.

Không nên giả định các kiểm soát độc lập nếu chúng có chung điều kiện thất bại.

### 11.3. Tránh tính trùng hiệu quả

Ví dụ, MFA và xác thực mạnh có thể là hai cách gọi cho cùng một kiểm soát. Nếu tính riêng hai lần giảm likelihood, residual risk sẽ bị đánh giá thấp. Tổ chức cần lập danh mục kiểm soát có định danh, mô tả, phạm vi và quan hệ phụ thuộc.

### 11.4. Kiểm soát bù đắp

Khi hệ thống cũ không hỗ trợ một kiểm soát chuẩn, tổ chức có thể dùng biện pháp bù đắp như cô lập mạng, giới hạn truy cập qua jump host, giám sát tăng cường và kiểm tra độc lập. Kiểm soát bù đắp cần:

- Xử lý đúng nguyên nhân hoặc đường diễn biến của kịch bản.
- Có phạm vi và người chịu trách nhiệm.
- Có bằng chứng vận hành.
- Được đánh giá về hiệu lực và giới hạn.
- Có thời hạn hoặc điều kiện xem xét lại nếu chỉ là giải pháp tạm thời.

## 12. Rủi ro còn lại sau khi xử lý và quyết định chấp nhận

Sau khi triển khai kiểm soát, residual risk có thể vẫn vượt khẩu vị. Tổ chức cần quyết định tiếp tục giảm thiểu, tránh hoạt động, chuyển giao/chia sẻ hoặc chấp nhận trong phạm vi thẩm quyền.

### 12.1. Điều kiện để chấp nhận residual risk

Hồ sơ chấp nhận nên có:

- Mô tả kịch bản, tài sản và mục tiêu bị ảnh hưởng.
- Inherent risk và current residual risk.
- Kiểm soát đã xét và bằng chứng hiệu lực.
- Khoảng trống hoặc giới hạn còn lại.
- Lý do chưa thể xử lý thêm hoặc lý do chấp nhận.
- Phương án thay thế đã cân nhắc.
- Chủ sở hữu rủi ro và người phê duyệt đúng thẩm quyền.
- Phạm vi, thời hạn, điều kiện và biện pháp theo dõi.
- Sự kiện kích hoạt đánh giá lại hoặc thu hồi quyết định.

Không được dùng việc chấp nhận rủi ro để miễn trừ nghĩa vụ pháp lý hoặc yêu cầu bắt buộc. Nếu tổ chức không có quyền chấp nhận một hậu quả hoặc hoạt động, cần thay đổi hoạt động để đáp ứng yêu cầu.

### 12.2. Chấp nhận có thời hạn

Một số rủi ro có thể được chấp nhận tạm thời trong khi tổ chức triển khai thay đổi. Quyết định cần có ngày hết hạn, mốc kiểm tra, kiểm soát bù đắp và kế hoạch thoát. Không nên tự động gia hạn khi hết hạn mà không đánh giá lại.

### 12.3. Theo dõi residual risk

Residual risk cần được xem xét lại khi:

- Mối đe dọa hoặc kỹ thuật tấn công thay đổi.
- Tài sản, dữ liệu, quy mô hoặc mức phơi nhiễm thay đổi.
- Kiểm soát thất bại, bị vô hiệu hóa hoặc giảm bao phủ.
- Có sự cố hoặc near miss mới.
- Nhà cung cấp hoặc công nghệ thay đổi.
- Kết quả kiểm toán phát hiện kiểm soát không hiệu lực.
- Khẩu vị rủi ro hoặc nghĩa vụ thay đổi.
- Ngoại lệ hoặc quyết định chấp nhận sắp hết hạn.

## 13. Bằng chứng cần có để chứng minh kiểm soát làm giảm rủi ro

Để giải trình residual risk, tổ chức cần bằng chứng cho thấy kiểm soát được thiết kế, triển khai và vận hành đúng.

| Kiểm soát | Bằng chứng có thể sử dụng | Điều cần xác minh |
| --- | --- | --- |
| MFA | Cấu hình, danh sách tài khoản, báo cáo ngoại lệ, kết quả kiểm tra | Tài khoản trọng yếu có được bao phủ và ngoại lệ được quản lý không |
| PAM | Danh sách tài khoản đặc quyền, phê duyệt phiên, nhật ký truy cập | Quyền có giới hạn theo nhiệm vụ và thời gian không |
| Rà soát quyền | Báo cáo rà soát, xác nhận chủ sở hữu, ticket thu hồi | Rà soát có đúng kỳ và xử lý quyền không còn cần thiết không |
| EDR/SIEM | Cấu hình cảm biến, cảnh báo, thời gian phản hồi và kết quả điều tra | Phạm vi bao phủ, khả năng phát hiện và hành động sau cảnh báo |
| Phân đoạn mạng | Sơ đồ, luật firewall, kết quả kiểm thử kết nối | Đường truy cập không cần thiết có bị chặn không |
| Sao lưu/khôi phục | Nhật ký sao lưu, báo cáo kiểm thử, biên bản diễn tập | Dữ liệu có khôi phục được trong RTO/RPO không |
| Quản lý thay đổi | Phiếu thay đổi, phê duyệt, kiểm thử và rollback | Kiểm soát có hoạt động trên các thay đổi trọng yếu không |
| Ứng phó sự cố | Kế hoạch, phân công, diễn tập và hồ sơ sự cố | Vai trò, thời gian và quyết định có đáp ứng yêu cầu không |

Bằng chứng cần có nguồn, thời điểm, phạm vi, người thực hiện và người xác nhận khi phù hợp. Một ảnh chụp cấu hình tại một thời điểm có thể chưa đủ chứng minh kiểm soát vận hành liên tục. Có thể cần kết hợp cấu hình, nhật ký, kiểm tra mẫu và kết quả diễn tập.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong đánh giá trước/sau kiểm soát |
| --- | --- |
| Chủ sở hữu rủi ro | Chịu trách nhiệm về kịch bản, đánh giá, phương án xử lý và residual risk |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận giá trị, phạm vi, phụ thuộc và tác động |
| Chủ sở hữu kiểm soát | Thiết kế, duy trì và cung cấp bằng chứng về hiệu lực kiểm soát |
| Người vận hành kiểm soát | Thực hiện kiểm soát theo quy trình và ghi nhận kết quả |
| Chức năng GRC/quản lý rủi ro | Cung cấp phương pháp, rà soát tính nhất quán và tổng hợp báo cáo |
| CISO/an toàn thông tin | Tư vấn kiểm soát chuyên môn, mối đe dọa và mức phơi nhiễm |
| Quản lý đơn vị | Bảo đảm nguồn lực và xử lý rủi ro trong phạm vi hoạt động |
| Người phê duyệt | Quyết định phương án hoặc chấp nhận residual risk theo thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và hiệu lực quản trị/kiểm soát |

Chủ sở hữu rủi ro và chủ sở hữu kiểm soát có thể là hai vai trò khác nhau. Người chịu trách nhiệm về rủi ro cần hiểu kiểm soát đang làm gì và phần rủi ro còn lại; người vận hành kiểm soát cần cung cấp bằng chứng khách quan. Không nên để người vận hành tự kết luận rằng rủi ro đã được chấp nhận nếu quyết định đó vượt thẩm quyền.

## 15. Quy trình đánh giá risk trước và sau kiểm soát

Một quy trình thực hành có thể gồm:

1. **Xác định phạm vi:** tài sản, dịch vụ, quy trình, mục tiêu và kỳ đánh giá.
2. **Mô tả kịch bản:** nguyên nhân, mối đe dọa, sự kiện và hậu quả.
3. **Đánh giá inherent likelihood và impact:** sử dụng thang đo và dữ liệu trước khi xét kiểm soát.
4. **Ghi inherent risk:** lưu điểm, căn cứ, giả định và mức độ tin cậy.
5. **Liệt kê kiểm soát:** xác định kiểm soát liên quan trực tiếp đến kịch bản.
6. **Kiểm tra trạng thái và bao phủ:** phân biệt kiểm soát đang hoạt động, một phần, đang triển khai hoặc chỉ được đề xuất.
7. **Đánh giá thiết kế và hiệu lực vận hành:** thu thập bằng chứng, kiểm tra ngoại lệ và phụ thuộc.
8. **Xác định tác động lên likelihood và impact:** giải thích cơ chế giảm rủi ro của từng kiểm soát.
9. **Đánh giá current residual risk:** chấm lại theo cùng phương pháp và phạm vi.
10. **So sánh với khẩu vị/ngưỡng:** xác định có cần xử lý hoặc chuyển cấp không.
11. **Lập kế hoạch:** giao hành động, nguồn lực, thời hạn và tiêu chí hoàn thành.
12. **Phê duyệt và theo dõi:** ghi quyết định, theo dõi residual risk và đánh giá lại khi có thay đổi.

### Mẫu bảng đánh giá

| Trường | Nội dung cần ghi |
| --- | --- |
| Risk ID / Scenario ID | Mã rủi ro và mã kịch bản |
| Tài sản/phạm vi | Hệ thống, dữ liệu, dịch vụ và đơn vị |
| Kịch bản | Nguyên nhân – sự kiện – tác động |
| Inherent likelihood | Mức, tiêu chí và căn cứ |
| Inherent impact | Mức theo từng chiều và căn cứ |
| Inherent risk | Kết quả theo phương pháp |
| Control ID | Mã và tên kiểm soát |
| Control objective | Mục tiêu kiểm soát |
| Control status | Hiện có, một phần, đang triển khai hoặc đề xuất |
| Design effectiveness | Kết quả đánh giá thiết kế |
| Coverage | Phạm vi bao phủ và ngoại lệ |
| Operating effectiveness | Bằng chứng vận hành và kết quả kiểm tra |
| Control dependency | Phụ thuộc hoặc điểm lỗi chung |
| Residual likelihood | Mức sau khi xét kiểm soát |
| Residual impact | Mức sau khi xét kiểm soát có tác động đến hậu quả |
| Residual risk | Kết quả theo phương pháp |
| Appetite comparison | Trong ngưỡng, gần ngưỡng hoặc vượt ngưỡng |
| Risk owner / control owner | Người chịu trách nhiệm |
| Treatment / decision | Phương án, quyết định và thẩm quyền |
| Review trigger/date | Ngày hoặc sự kiện đánh giá lại |
| Evidence references | Hồ sơ, báo cáo, nhật ký và kết quả xác minh |

## 16. Chỉ số theo dõi hiệu lực và residual risk

Một số chỉ số có thể giúp theo dõi:

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| Bao phủ kiểm soát | Tỷ lệ tài khoản/tài sản trọng yếu được kiểm soát | Phát hiện phạm vi chưa được bảo vệ |
| Hiệu lực vận hành | Tỷ lệ mẫu kiểm tra đáp ứng tiêu chí | Đánh giá kiểm soát có được thực hiện đúng không |
| Ngoại lệ | Số lượng và thời gian tồn tại của ngoại lệ | Theo dõi khoảng trống kéo dài |
| Phát hiện | Thời gian trung bình phát hiện và chuyển cấp | Đánh giá khả năng nhận biết sự kiện |
| Phục hồi | Tỷ lệ thử nghiệm đạt RTO/RPO | Đánh giá khả năng giới hạn hậu quả |
| Rủi ro còn lại | Tỷ lệ rủi ro trọng yếu vượt khẩu vị | Xác định phần phơi nhiễm cần quyết định |
| Kế hoạch xử lý | Tỷ lệ hành động giảm rủi ro hoàn thành và xác minh đúng hạn | Theo dõi hiệu quả thực hiện |
| Chất lượng đánh giá | Tỷ lệ đánh giá có bằng chứng và chủ sở hữu xác nhận | Đánh giá khả năng giải trình |

Chỉ số cần có định nghĩa, nguồn, mẫu số, chủ sở hữu, tần suất và ngưỡng hành động. Không nên chỉ theo dõi số lượng kiểm soát đã triển khai; cần xem kiểm soát có bao phủ đúng tài sản và vận hành hiệu quả không.

## 17. Những sai lầm thường gặp

- **Coi inherent risk là rủi ro khi tổ chức chưa có bất kỳ biện pháp bảo vệ nào.** Cần dùng định nghĩa và giả định nhất quán; không xây kịch bản phi thực tế.
- **Coi residual risk là target risk.** Kiểm soát dự kiến chưa được tính vào rủi ro còn lại hiện tại.
- **Giảm điểm vì kiểm soát tồn tại trên giấy.** Phải kiểm tra thiết kế, triển khai, bao phủ và hiệu lực vận hành.
- **Giảm cả likelihood và impact cho cùng một kiểm soát mà không có căn cứ.** Cần xác định cơ chế tác động cụ thể.
- **Trừ điểm kiểm soát trực tiếp khỏi điểm rủi ro.** Thang thứ bậc không nhất thiết có ý nghĩa phép trừ.
- **Đánh giá trước và sau bằng hai kịch bản khác nhau.** Chênh lệch không còn phản ánh hiệu lực kiểm soát.
- **Bỏ qua tài sản hoặc tài khoản ngoại lệ.** Điểm tổng thể có thể che giấu phần chưa được bảo vệ.
- **Cộng dồn hiệu quả kiểm soát độc lập giả định.** Nhiều kiểm soát có thể cùng phụ thuộc một thành phần và cùng thất bại.
- **Đánh giá residual risk mà không xét khẩu vị.** Không biết mức còn lại có cần xử lý hay chuyển cấp.
- **Chấp nhận rủi ro không thời hạn.** Ngoại lệ và quyết định chấp nhận cần điều kiện, owner và lịch xem xét.
- **Không cập nhật khi kiểm soát thất bại.** Residual risk có thể tăng ngay cả khi chưa xảy ra sự cố.
- **Không lưu bằng chứng.** Không thể giải trình vì sao điểm số được giảm.
- **Coi một điểm số tổng hợp là toàn bộ sự thật.** Cần giữ các chiều tác động nghiêm trọng và mức độ không chắc chắn.

## 18. Tự kiểm tra đánh giá inherent và residual risk

Khi rà soát một hồ sơ rủi ro, hãy tự hỏi:

1. Kịch bản và phạm vi có được mô tả rõ, nhất quán trước và sau kiểm soát không?
2. Inherent likelihood và impact có căn cứ và giả định rõ ràng không?
3. Các kiểm soát có liên quan trực tiếp đến nguyên nhân, sự kiện hoặc hậu quả không?
4. Kiểm soát dự kiến có bị tính nhầm vào current residual risk không?
5. Thiết kế, mức độ bao phủ và hiệu lực vận hành đã được đánh giá chưa?
6. Bằng chứng có đủ mới, đầy đủ và có thể truy xuất không?
7. Đã xác định kiểm soát nào giảm likelihood và kiểm soát nào giảm impact chưa?
8. Có xét ngoại lệ, phụ thuộc và điểm lỗi chung giữa các kiểm soát không?
9. Residual likelihood và impact có được đánh giá lại theo cùng phương pháp không?
10. Có tránh trừ điểm kiểm soát máy móc hoặc cộng trùng hiệu quả không?
11. Residual risk đã được so sánh với khẩu vị và ngưỡng chưa?
12. Chủ sở hữu rủi ro và người có thẩm quyền đã xác nhận quyết định chưa?
13. Có kế hoạch xử lý, thời hạn và sự kiện kích hoạt đánh giá lại không?
14. Hồ sơ có đủ bằng chứng để kiểm toán tái dựng cách đánh giá không?

Nếu chưa thể trả lời rõ, cần ghi giới hạn đánh giá, xác định dữ liệu hoặc bằng chứng còn thiếu và giao người chịu trách nhiệm bổ sung trước khi dùng kết quả cho quyết định quan trọng.

## Kết luận

Inherent risk mô tả mức phơi nhiễm của một kịch bản trước khi xét hiệu lực kiểm soát; residual risk mô tả phần rủi ro vẫn tồn tại sau khi xem xét các kiểm soát đang được triển khai và vận hành. Current residual risk cần được phân biệt với target residual risk của kế hoạch tương lai.

Đánh giá đáng tin cậy phải giữ cùng kịch bản và phạm vi, xem xét riêng likelihood và impact, xác định kiểm soát có liên quan, kiểm tra thiết kế, bao phủ và hiệu lực vận hành, rồi giải thích kiểm soát làm giảm khả năng hoặc hậu quả như thế nào. Không được giảm điểm chỉ vì có tài liệu hoặc công cụ; mọi thay đổi cần có bằng chứng.

Sau khi xác định residual risk, tổ chức so sánh với khẩu vị và ngưỡng, giao chủ sở hữu, lựa chọn phương án xử lý hoặc chấp nhận đúng thẩm quyền và theo dõi các điều kiện. Khi tài sản, mối đe dọa, kiểm soát hoặc bối cảnh thay đổi, đánh giá cần được cập nhật để quyết định quản trị luôn phản ánh mức rủi ro thực tế.
