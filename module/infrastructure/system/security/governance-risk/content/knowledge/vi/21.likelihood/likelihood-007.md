# Đánh giá khả năng ngăn chặn rủi ro

Khi đánh giá khả năng xảy ra của một rủi ro an toàn thông tin, tổ chức cần xem xét cả mức độ đe dọa và khả năng các biện pháp hiện có ngăn sự kiện xảy ra. Một hệ thống có thể thường xuyên bị dò quét từ Internet nhưng vẫn có xác suất bị xâm nhập thấp nếu bề mặt phơi nhiễm được giới hạn, cấu hình an toàn và kiểm soát phòng ngừa hoạt động hiệu quả. Ngược lại, một tài sản ít bị nhắm đến vẫn có thể có khả năng xảy ra sự cố đáng kể nếu chỉ một đường truy cập yếu cũng đủ dẫn đến hậu quả nghiêm trọng.

**Khả năng ngăn chặn (preventability)** mô tả mức độ mà tổ chức có thể ngăn một sự kiện rủi ro xảy ra bằng cách loại bỏ nguyên nhân, giảm cơ hội, chặn đường tấn công hoặc làm cho hành động gây hại không thể hoàn tất. Đánh giá khả năng ngăn chặn giúp hiểu các kiểm soát phòng ngừa đang làm giảm khả năng xảy ra của kịch bản đến đâu và những điều kiện nào vẫn cho phép sự kiện xảy ra.

Trong module **SECURITY_GOVERNANCE_RISK**, nội dung này thuộc chương **Khả năng xảy ra**. Khả năng ngăn chặn là một yếu tố đầu vào để nhận định likelihood hiện tại hoặc rủi ro còn lại. Nó cần được xem xét cùng mức phơi nhiễm, năng lực và hoạt động của mối đe dọa, điểm yếu, hiệu lực kiểm soát, khoảng thời gian đánh giá và bằng chứng. Một đánh giá có ích phải làm rõ sự kiện nào đang được ngăn chặn, kiểm soát nào tạo ra tác dụng đó và những giới hạn nào còn tồn tại.

## 1. Khả năng ngăn chặn là gì?

Khả năng ngăn chặn là năng lực của tổ chức, hệ thống, quy trình và con người trong việc làm giảm khả năng một sự kiện rủi ro xảy ra. Năng lực này có thể đến từ việc loại bỏ hoàn toàn một đường rủi ro, giảm bề mặt tấn công, giới hạn quyền, yêu cầu xác thực mạnh, kiểm tra đầu vào, phân đoạn hệ thống hoặc ngăn một hành động trái phép được thực thi.

Ví dụ, một tài khoản quản trị có thể bị lộ thông tin xác thực. Nếu tài khoản được bảo vệ bằng phương thức xác thực chống lừa đảo, chỉ được cấp quyền trong thời gian cần thiết và chỉ truy cập qua một máy chủ trung gian được quản lý, khả năng kẻ tấn công sử dụng thông tin bị lộ để truy cập hệ thống có thể giảm đáng kể.

Khả năng ngăn chặn không có nghĩa là rủi ro đã bằng không. Kiểm soát có thể bị cấu hình sai, bỏ sót tài sản, bị vô hiệu hóa, bị vượt qua hoặc không còn phù hợp khi công nghệ và cách thức tấn công thay đổi. Đánh giá cần xác định khả năng ngăn chặn trong phạm vi, thời gian và điều kiện cụ thể.

### Phân biệt các khái niệm liên quan

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Khả năng xảy ra (likelihood) | Sự kiện có khả năng xảy ra đến mức nào trong khoảng thời gian xác định? | Khả năng tài khoản quản trị bị chiếm trong 12 tháng tới |
| Khả năng ngăn chặn (preventability) | Các biện pháp có thể ngăn sự kiện xảy ra hiệu quả đến đâu? | MFA chống lừa đảo và quyền tối thiểu có chặn được đường truy cập trái phép không? |
| Khả năng phát hiện (detectability) | Nếu sự kiện bắt đầu hoặc xảy ra, tổ chức có nhận biết kịp thời không? | Cảnh báo đăng nhập bất thường có được tạo và tiếp nhận không? |
| Khả năng ứng phó (response capability) | Tổ chức có thể hạn chế và xử lý sự kiện sau khi phát hiện đến đâu? | Khóa tài khoản, thu hồi phiên và cô lập thiết bị trong thời gian phù hợp |
| Khả năng phục hồi (recoverability) | Tổ chức có thể khôi phục hoạt động và dữ liệu đến mức nào? | Khôi phục hệ thống từ bản sao lưu đã kiểm thử |

Các năng lực này có liên quan nhưng tác động vào những giai đoạn khác nhau. Phòng ngừa chủ yếu làm giảm khả năng sự kiện bắt đầu hoặc hoàn tất. Phát hiện, ứng phó và phục hồi chủ yếu làm giảm thời gian tồn tại hoặc hậu quả. Tuy nhiên, nếu sự kiện được định nghĩa là “dữ liệu bị xuất trái phép” thì phát hiện và chặn phiên trước khi xuất hoàn tất có thể ngăn chính sự kiện đó. Vì vậy, cần định nghĩa ranh giới sự kiện trước khi đánh giá kiểm soát.

## 2. Xác định chính xác sự kiện cần ngăn chặn

Không thể đánh giá khả năng ngăn chặn nếu mô tả rủi ro quá rộng. “Bị tấn công mạng” có thể bao gồm nhiều sự kiện khác nhau: email lừa đảo được gửi, người dùng nhập mật khẩu, tài khoản bị chiếm, kẻ tấn công truy cập hệ thống, dữ liệu bị lấy đi hoặc dịch vụ bị phá hoại. Một kiểm soát có thể ngăn một bước nhưng không ngăn được các bước còn lại.

Trước khi đánh giá, cần xác định:

- **Tài sản và mục tiêu:** hệ thống, dữ liệu, dịch vụ hoặc hoạt động cần bảo vệ.
- **Sự kiện cụ thể:** hành động hoặc trạng thái nào được xem là sự kiện rủi ro.
- **Điều kiện khởi phát:** tác nhân, đường truy cập, điểm yếu hoặc thay đổi có thể dẫn đến sự kiện.
- **Ranh giới hoàn tất:** thời điểm nào sự kiện được xem là đã xảy ra.
- **Khoảng thời gian:** đánh giá cho một quý, một năm hay vòng đời của một dự án.
- **Phạm vi:** hệ thống, môi trường, người dùng, nhà cung cấp và khu vực được xem xét.

Ví dụ, cần phân biệt ba sự kiện:

1. Kẻ tấn công có được thông tin xác thực của nhân viên.
2. Kẻ tấn công sử dụng thông tin đó để đăng nhập thành công.
3. Kẻ tấn công truy cập và xuất dữ liệu khách hàng trái phép.

Đào tạo nhận thức có thể làm giảm khả năng nhân viên cung cấp thông tin xác thực. MFA có thể làm giảm khả năng đăng nhập trái phép. Phân quyền, giám sát tải xuống và giới hạn xuất dữ liệu có thể giảm khả năng dữ liệu bị truy cập hoặc lấy đi. Nếu gộp cả ba thành một sự kiện “tài khoản bị tấn công”, tổ chức sẽ khó xác định kiểm soát nào thực sự ngăn được bước nào.

## 3. Cơ chế ngăn chặn trong chuỗi sự kiện rủi ro

Một kịch bản thường có nhiều bước nối tiếp. Kiểm soát phòng ngừa có thể tác động vào một hoặc nhiều bước, làm cho chuỗi sự kiện khó hoàn tất hơn.

```mermaid
flowchart LR
    A[Điều kiện hoặc nguồn đe dọa] --> B[Cơ hội tiếp cận tài sản]
    B --> C[Khai thác điểm yếu]
    C --> D[Thực hiện hành động trái phép]
    D --> E[Hậu quả đối với mục tiêu]
    P1[Loại bỏ phơi nhiễm] -.-> B
    P2[Gia cố và vá lỗi] -.-> C
    P3[Xác thực và phân quyền] -.-> D
    P4[Giới hạn dữ liệu và hành động] -.-> E
```

Có thể nhóm cơ chế ngăn chặn thành các dạng sau:

- **Loại bỏ nguyên nhân hoặc đường phơi nhiễm:** ngừng dịch vụ không cần thiết, gỡ tài sản khỏi Internet, loại bỏ tài khoản không sử dụng hoặc ngừng thành phần dễ bị khai thác.
- **Giảm cơ hội tiếp cận:** phân đoạn mạng, giới hạn truy cập từ xa, dùng danh sách cho phép, giới hạn nguồn kết nối và chỉ mở dịch vụ cần thiết.
- **Giảm điểm yếu:** vá lỗi, cấu hình an toàn, kiểm thử bảo mật, quản lý thành phần phụ thuộc và kiểm soát thay đổi.
- **Xác minh danh tính và quyền:** MFA, xác thực chống lừa đảo, quyền tối thiểu, phân tách nhiệm vụ, quản lý tài khoản đặc quyền và cấp quyền theo thời gian.
- **Chặn hành động trái phép:** kiểm tra đầu vào, kiểm soát giao dịch, giới hạn xuất dữ liệu, ký mã, xác minh tính toàn vẹn và phê duyệt độc lập.
- **Tăng sức chống chịu trước tác nhân:** cập nhật quy tắc bảo vệ, kiểm soát hành vi, bảo vệ thiết bị đầu cuối và hạn chế khả năng né tránh.

Không phải mọi kiểm soát đều ngăn được toàn bộ kịch bản. Một kiểm soát có thể làm giảm xác suất của một bước nhưng để lại đường đi khác. Đánh giá cần xét cả đường tấn công thay thế và khả năng các kiểm soát cùng bị vượt qua.

## 4. Phân biệt kiểm soát phòng ngừa với phát hiện và giảm thiểu hậu quả

Khi đánh giá khả năng ngăn chặn, cần phân loại đúng tác dụng của từng biện pháp.

| Loại kiểm soát | Tác động chính | Ví dụ |
|---|---|---|
| Phòng ngừa (preventive) | Làm giảm khả năng sự kiện bắt đầu hoặc hoàn tất | MFA, vá lỗi, phân đoạn mạng, quyền tối thiểu |
| Phát hiện (detective) | Nhận biết sự kiện hoặc dấu hiệu bất thường | SIEM, EDR, cảnh báo truy cập bất thường |
| Ngăn lan rộng/kiềm chế (containment) | Chặn sự kiện tiếp tục mở rộng hoặc ngăn bước tiếp theo | Cô lập thiết bị, khóa tài khoản, chặn luồng dữ liệu |
| Khắc phục (corrective) | Loại bỏ nguyên nhân và đưa hệ thống về trạng thái phù hợp | Vá lỗi, thay khóa, sửa cấu hình |
| Phục hồi (recovery) | Khôi phục dữ liệu và hoạt động sau sự cố | Khôi phục bản sao lưu, chuyển sang hệ thống dự phòng |

Ví dụ, EDR có thể phát hiện mã độc sau khi mã độc đã chạy. EDR không nhất thiết ngăn được sự kiện “mã độc được thực thi”, nhưng khả năng cô lập tự động có thể ngăn mã độc lan sang máy chủ khác. Nếu sự kiện đang đánh giá là “mã độc lan rộng đến hệ thống thanh toán”, biện pháp cô lập có thể có tác dụng phòng ngừa bước lan rộng đó.

Một biện pháp có thể đóng nhiều vai trò tùy ranh giới sự kiện. Cần ghi rõ kiểm soát làm giảm xác suất của sự kiện nào và chỉ làm giảm hậu quả của sự kiện nào.

## 5. Những yếu tố quyết định khả năng ngăn chặn

Khả năng ngăn chặn không chỉ phụ thuộc vào số lượng công cụ. Nó phụ thuộc vào việc kiểm soát có xử lý đúng kịch bản, bao phủ tài sản và hoạt động hiệu quả trong điều kiện thực tế hay không.

### Mức độ phù hợp của thiết kế

Kiểm soát cần tác động vào nguyên nhân hoặc bước sự kiện cần ngăn. Ví dụ, MFA có thể bảo vệ quá trình đăng nhập nhưng không trực tiếp ngăn lỗ hổng phân quyền trong API. Nếu kịch bản là người dùng hợp lệ truy cập dữ liệu của người khác do lỗi kiểm tra quyền, việc chỉ bổ sung MFA không xử lý đúng nguyên nhân.

### Độ bao phủ

Kiểm soát phải áp dụng cho đúng hệ thống, tài khoản, môi trường, kết nối, dữ liệu và nhóm người dùng. Một chính sách có thể áp dụng cho hệ thống mới nhưng bỏ sót máy chủ cũ, tài khoản dịch vụ, thiết bị nhà cung cấp hoặc môi trường phát triển.

### Hiệu lực triển khai và vận hành

Kiểm soát cần được cấu hình đúng, duy trì liên tục, có người chịu trách nhiệm và có cơ chế xử lý ngoại lệ. Một quy tắc firewall có thể được triển khai nhưng bị mở rộng quá mức sau một thay đổi; một quy trình phê duyệt có thể tồn tại nhưng không được thực hiện khi xử lý khẩn cấp.

### Khả năng chống vượt qua

Tác nhân có thể thay đổi phương thức, sử dụng tài khoản hợp lệ, khai thác điểm yếu khác hoặc nhắm vào người và hệ thống nằm ngoài phạm vi. Cần đánh giá xem kiểm soát có thể bị né tránh, vô hiệu hóa, giả mạo hoặc vượt qua bằng đường truy cập thay thế không.

### Sự phụ thuộc và nguyên nhân chung

Nhiều kiểm soát có thể phụ thuộc cùng một dịch vụ định danh, nguồn dữ liệu, nhà cung cấp, mạng quản trị hoặc người vận hành. Nếu thành phần chung thất bại, nhiều lớp bảo vệ có thể mất tác dụng cùng lúc. Không nên giả định các lớp kiểm soát độc lập nếu chúng dùng chung một điểm lỗi.

### Tốc độ thay đổi

Hiệu lực có thể giảm khi tài sản, cấu hình, phần mềm, quyền truy cập, môi trường đe dọa hoặc nhà cung cấp thay đổi. Đánh giá cần xác định kiểm soát được rà soát và cập nhật nhanh đến đâu khi xuất hiện điều kiện mới.

## 6. Đánh giá từng lớp phòng ngừa

Đối với kịch bản có nhiều đường đi, nên lập bản đồ các lớp phòng ngừa và xác định mỗi lớp có thể ngăn bước nào.

| Lớp phòng ngừa | Câu hỏi đánh giá | Ví dụ bằng chứng |
|---|---|---|
| Quản lý tài sản và bề mặt tấn công | Tài sản không cần thiết đã được loại bỏ hoặc giới hạn chưa? | Danh mục tài sản, kết quả quét bề mặt Internet, hồ sơ gỡ dịch vụ |
| Cấu hình và vá lỗi | Điểm yếu liên quan đã được xử lý trong phạm vi nào? | Báo cáo cấu hình, trạng thái bản vá, ngoại lệ được phê duyệt |
| Danh tính và truy cập | Danh tính có được xác minh, quyền có tối thiểu và có thời hạn không? | Cấu hình MFA, hồ sơ cấp quyền, kết quả rà soát, nhật ký PAM |
| Bảo vệ mạng | Kết nối và luồng dữ liệu có bị giới hạn theo nhu cầu không? | Quy tắc firewall, sơ đồ phân đoạn, kết quả kiểm tra kết nối |
| Bảo mật ứng dụng | Đường nhập dữ liệu và chức năng nhạy cảm có kiểm tra đúng không? | Kết quả kiểm thử, rà soát mã, kiểm tra phân quyền API |
| Bảo vệ dữ liệu | Dữ liệu có được giới hạn truy cập và hành động xuất/chia sẻ không? | Cấu hình DLP, quyền kho dữ liệu, log xuất dữ liệu |
| Con người và quy trình | Người dùng có được hướng dẫn và các bước nhạy cảm có kiểm tra chéo không? | Hồ sơ đào tạo, kết quả diễn tập, phê duyệt hai người |
| Nhà cung cấp | Quyền và kết nối bên thứ ba có giới hạn, giám sát và thu hồi không? | Danh sách tài khoản, điều khoản hợp đồng, log phiên hỗ trợ |

Không phải kịch bản nào cũng cần mọi lớp. Nhóm đánh giá nên chọn các lớp liên quan đến chuỗi sự kiện cụ thể và ghi nhận khoảng trống nếu một lớp quan trọng chưa tồn tại.

## 7. Đánh giá thiết kế, triển khai và hiệu lực vận hành

Để kết luận kiểm soát có khả năng ngăn chặn đến đâu, cần tách ba khía cạnh:

### Thiết kế (design)

Xem xét kiểm soát có được thiết kế để ngăn đúng sự kiện không. Cần kiểm tra mục tiêu, điều kiện kích hoạt, phạm vi, tần suất, quyền hạn, ngoại lệ và cách xử lý khi kiểm soát thất bại.

### Triển khai (implementation)

Xác minh kiểm soát đã được áp dụng trong môi trường thực tế chưa. Cần kiểm tra danh sách tài sản và tài khoản thuộc phạm vi, cấu hình hiện hành, kết nối với hệ thống liên quan và các đối tượng bị loại trừ.

### Hiệu lực vận hành (operating effectiveness)

Xác định kiểm soát có hoạt động đúng, đủ và nhất quán trong khoảng thời gian đánh giá không. Cần kiểm tra hồ sơ thực hiện, nhật ký, ngoại lệ, sự cố và kết quả kiểm thử.

| Kết quả | Ý nghĩa đối với khả năng ngăn chặn |
|---|---|
| Thiết kế phù hợp, triển khai đầy đủ, vận hành nhất quán | Có cơ sở cho rằng kiểm soát góp phần ngăn sự kiện trong phạm vi đã kiểm tra |
| Thiết kế phù hợp nhưng triển khai một phần | Khả năng ngăn chặn bị giới hạn bởi tài sản hoặc đối tượng chưa được bao phủ |
| Triển khai đầy đủ nhưng vận hành không ổn định | Kiểm soát có thể thất bại tại những thời điểm hoặc trường hợp không được thực hiện |
| Thiết kế không xử lý đúng nguyên nhân | Kiểm soát có thể hoạt động đúng quy trình nhưng không ngăn được kịch bản |
| Chưa đủ bằng chứng | Chưa thể xác nhận khả năng ngăn chặn; cần ghi nhận bất định và kiểm tra bổ sung |

“Chưa đủ bằng chứng” không đồng nghĩa với kiểm soát yếu hoặc mạnh. Đây là giới hạn của kết luận. Khi thiếu bằng chứng về một kiểm soát trọng yếu, không nên tự động giảm ước tính likelihood dựa trên giả định rằng kiểm soát đang hoạt động.

## 8. Đánh giá sức chống chịu trước tác nhân và đường tấn công

Một kiểm soát phòng ngừa có thể hiệu quả với một phương thức nhưng không hiệu quả với phương thức khác. Vì vậy, đánh giá cần xem xét năng lực và cách hành động của tác nhân trong kịch bản.

Các yếu tố cần cân nhắc:

- Tác nhân có thể tiếp cận tài sản từ Internet, mạng nội bộ, thiết bị đầu cuối hay nhà cung cấp không?
- Tác nhân cần kỹ năng, thời gian, chi phí hoặc quyền truy cập ban đầu ở mức nào?
- Có công cụ hoặc dịch vụ phổ biến giúp tự động hóa hành động không?
- Tác nhân có thể chuyển sang tài khoản hợp lệ, đường truy cập khác hoặc thành phần phụ thuộc không?
- Kiểm soát có dễ bị vô hiệu hóa hoặc né tránh không?
- Có dấu hiệu về hoạt động tấn công tương tự trong ngành hoặc môi trường của tổ chức không?
- Tổ chức có thay đổi cấu hình và biện pháp bảo vệ kịp với thay đổi của tác nhân không?

Không nên đánh giá sức chống chịu chỉ dựa trên mức độ tinh vi được gán cho tác nhân. Một tác nhân có năng lực trung bình vẫn có thể thành công nếu tài sản phơi nhiễm và kiểm soát yếu. Ngược lại, một tác nhân có năng lực cao không đồng nghĩa mọi kịch bản đều có xác suất thành công cao nếu đường tấn công bị loại bỏ hoặc có nhiều lớp bảo vệ phù hợp.

## 9. Thang đánh giá định tính khả năng ngăn chặn

Tổ chức có thể dùng thang định tính để chuẩn hóa nhận định. Bảng dưới đây là ví dụ; cần điều chỉnh định nghĩa và tiêu chí theo khẩu vị rủi ro, loại tài sản và phương pháp đánh giá của tổ chức.

| Mức | Mô tả | Dấu hiệu tham khảo |
|---|---|---|
| Rất cao | Có nhiều lớp phòng ngừa phù hợp, bao phủ đầy đủ và được xác minh vận hành hiệu quả; đường tấn công chính bị loại bỏ hoặc rất khó hoàn tất | Kiểm soát độc lập tương đối, có kiểm thử, ít ngoại lệ, bằng chứng cập nhật |
| Cao | Kiểm soát chính phù hợp và hoạt động ổn định; còn một số giới hạn nhỏ đã được quản lý | Độ bao phủ tốt, ngoại lệ có thời hạn, có giám sát và rà soát |
| Trung bình | Có kiểm soát liên quan nhưng còn khoảng trống về phạm vi, khả năng chống vượt qua hoặc tính nhất quán | Một số tài sản chưa bao phủ, còn phụ thuộc thủ công hoặc có đường truy cập thay thế |
| Thấp | Kiểm soát yếu, thiếu lớp phòng ngừa quan trọng hoặc thường xuyên không được thực hiện | Quyền rộng, cấu hình yếu, bản vá chậm, nhiều ngoại lệ hoặc thiếu người chịu trách nhiệm |
| Rất thấp/Không có | Không có kiểm soát phòng ngừa phù hợp hoặc biện pháp hiện tại không ngăn được sự kiện | Đường tấn công dễ tiếp cận, kiểm soát bị vô hiệu hóa hoặc chưa triển khai |
| Chưa xác định | Không đủ thông tin để đánh giá | Thiếu danh mục tài sản, log, cấu hình hoặc bằng chứng vận hành |

Thang này mô tả năng lực ngăn chặn, không phải mức likelihood. “Khả năng ngăn chặn rất cao” thường góp phần làm giảm likelihood của sự kiện cụ thể, nhưng không tự động chứng minh likelihood thấp nếu mức phơi nhiễm, hoạt động đe dọa hoặc các đường tấn công khác vẫn lớn.

## 10. Kết hợp khả năng ngăn chặn vào đánh giá likelihood

Likelihood là nhận định về khả năng sự kiện xảy ra trong một khoảng thời gian. Khả năng ngăn chặn là một yếu tố làm thay đổi nhận định đó. Có thể xem xét theo trình tự:

1. Ước tính điều kiện và hoạt động đe dọa trước khi xét đến các kiểm soát phòng ngừa liên quan.
2. Xác định mức phơi nhiễm, điểm yếu và đường sự kiện có thể xảy ra.
3. Đánh giá thiết kế, độ bao phủ và hiệu lực vận hành của từng kiểm soát phòng ngừa.
4. Xem xét khả năng bị vượt qua, đường thay thế, phụ thuộc chung và điều kiện ngoại lệ.
5. Ước tính likelihood trong điều kiện hiện tại, ghi rõ kiểm soát nào đã được tính đến.
6. Xem xét phát hiện, ứng phó và phục hồi riêng khi đánh giá mức độ tác động hoặc khả năng sự kiện tiếp tục đến hậu quả cuối cùng.

### Mô hình xác suất đơn giản

Trong một mô hình đơn giản, xác suất sự kiện có thể được tách thành xác suất có nỗ lực hoặc điều kiện khởi phát và xác suất sự kiện thành công khi điều kiện đó xuất hiện:

\[
P(\text{sự kiện}) = P(\text{nỗ lực/điều kiện})\times P(\text{sự kiện thành công}\mid\text{nỗ lực/điều kiện})
\]

Kiểm soát phòng ngừa có thể làm giảm thành phần thứ hai bằng cách chặn đường tấn công hoặc giảm khả năng khai thác. Nếu kiểm soát làm giảm cả khả năng tiếp cận ban đầu, nó cũng có thể tác động đến thành phần thứ nhất. Đây là cách diễn giải khái niệm; mô hình thực tế có thể cần nhiều bước, nhiều đường đi và các xác suất có điều kiện.

Nếu một chuỗi có nhiều lớp kiểm soát độc lập, xác suất tất cả lớp cùng thất bại đôi khi có thể được mô hình hóa bằng tích các xác suất thất bại có điều kiện. Tuy nhiên, giả định độc lập thường không đúng nếu các lớp dùng chung danh tính, hạ tầng, dữ liệu cấu hình hoặc người vận hành. Không nên nhân các tỷ lệ hiệu lực một cách máy móc.

### Không quy đổi thang định tính thành phần trăm tùy ý

Không nên quy ước “ngăn chặn cao = giảm likelihood 80%” nếu không có dữ liệu hoặc mô hình hỗ trợ. Thang định tính giúp so sánh và giải thích, còn tỷ lệ xác suất cần căn cứ từ dữ liệu, kiểm thử, quan sát hoặc giả định được phê duyệt. Khi chưa thể định lượng, nên ghi nhận mức likelihood định tính và lý do điều chỉnh.

## 11. Ví dụ: ngăn chặn chiếm tài khoản quản trị

Một tổ chức sử dụng hệ thống quản lý khách hàng chứa dữ liệu cá nhân. Kịch bản là kẻ tấn công lấy được thông tin xác thực của quản trị viên và sử dụng tài khoản để truy cập trái phép.

### Điều kiện và sự kiện

Đường sự kiện có thể gồm: lừa đảo người dùng, lấy thông tin xác thực, đăng nhập, nâng quyền hoặc sử dụng quyền quản trị, truy cập dữ liệu và xuất dữ liệu. Nhóm đánh giá cần xác định đang ước tính khả năng của bước nào: chiếm tài khoản, truy cập hệ thống hay xuất dữ liệu.

### Các lớp phòng ngừa

- Đào tạo và bộ lọc email làm giảm khả năng người dùng bị lừa.
- MFA chống lừa đảo làm giảm khả năng dùng mật khẩu bị lộ để đăng nhập.
- PAM và cấp quyền theo thời gian làm giảm thời gian và phạm vi sử dụng quyền quản trị.
- Phân đoạn mạng và máy chủ trung gian giới hạn đường truy cập.
- Quyền tối thiểu và kiểm soát xuất dữ liệu làm giảm khả năng lấy dữ liệu ngoài nhiệm vụ.

### Đánh giá bằng chứng

Nhóm đánh giá kiểm tra cấu hình MFA, danh sách tài khoản quản trị, hồ sơ cấp quyền, phạm vi PAM, quy tắc mạng và nhật ký. Kết quả cho thấy MFA áp dụng cho tài khoản nhân viên nhưng còn một số tài khoản dịch vụ và tài khoản khẩn cấp chưa được kiểm soát tương đương. PAM đã triển khai cho máy chủ chính nhưng chưa bao phủ một hệ thống cũ. Các tài khoản nhà cung cấp có thời hạn nhưng việc thu hồi vẫn cần thao tác thủ công.

### Kết luận

Khả năng ngăn chặn được đánh giá ở mức trung bình trong phạm vi ví dụ: các lớp chính đã tồn tại nhưng còn khoảng trống ở tài khoản đặc biệt, hệ thống cũ và quy trình thu hồi. Nhóm không thể kết luận likelihood thấp chỉ vì MFA đã được triển khai trên phần lớn tài khoản. Cần mở rộng phạm vi, xử lý tài khoản ngoại lệ, tự động thu hồi và xác minh hiệu lực sau thay đổi.

## 12. Ví dụ: ngăn chặn mã độc lan rộng

Một tổ chức có nhiều máy trạm kết nối đến máy chủ tệp và hệ thống nghiệp vụ. Kịch bản là mã độc được thực thi trên một máy trạm và lan sang máy chủ dùng chung.

Kiểm soát phòng ngừa có thể gồm quản lý bản vá, lọc email, hạn chế quyền cài đặt phần mềm, application control, phân đoạn mạng, hạn chế quyền ghi và bảo vệ tài khoản quản trị. Đánh giá cần xem xét liệu các máy trạm có được quản lý đồng nhất, quy tắc có thể bị người dùng hoặc mã độc vô hiệu hóa, tài khoản quản trị có dùng chung và luồng mạng nào còn cho phép lan truyền.

EDR có thể phát hiện và cô lập máy trạm sau khi mã độc được thực thi. Biện pháp này có thể không ngăn sự kiện “mã độc chạy trên máy trạm”, nhưng có thể ngăn sự kiện “mã độc lan đến máy chủ”. Nếu tổ chức đánh giá rủi ro gián đoạn máy chủ, cần xác định rõ tác dụng ngăn lan rộng của EDR và các lớp phân đoạn.

Nếu các máy chủ và máy trạm cùng dùng một tài khoản quản trị hoặc cùng phụ thuộc một hệ thống quản lý cấu hình, các lớp bảo vệ có thể thất bại đồng thời. Đây là phụ thuộc chung cần được ghi nhận khi đánh giá khả năng ngăn chặn.

## 13. Bằng chứng cần thu thập

Kết luận về khả năng ngăn chặn cần dựa trên bằng chứng phù hợp với kịch bản và kỳ đánh giá. Có thể sử dụng:

- Danh mục tài sản, sơ đồ mạng, luồng dữ liệu và danh sách đường truy cập.
- Chính sách, tiêu chuẩn, quy trình và ma trận trách nhiệm.
- Cấu hình thực tế của MFA, PAM, firewall, EDR, DLP, WAF và các công cụ liên quan.
- Báo cáo bản vá, quét lỗ hổng, rà soát cấu hình và kiểm thử bảo mật.
- Danh sách tài khoản, quyền truy cập, ngoại lệ và kết quả thu hồi.
- Nhật ký thay đổi cấu hình, truy cập và hoạt động quản trị.
- Kết quả diễn tập, kiểm thử kiểm soát và thử nghiệm đường tấn công trong phạm vi được phê duyệt.
- Hồ sơ xử lý ngoại lệ, sự cố và các trường hợp kiểm soát bị vượt qua.
- Bằng chứng giám sát việc khắc phục và xác nhận của chủ sở hữu kiểm soát.

Khi đánh giá bằng chứng, cần xem xét nguồn gốc, thời điểm, phạm vi, tính đầy đủ và khả năng bị chỉnh sửa. Ảnh chụp cấu hình tại một thời điểm không chứng minh kiểm soát hoạt động liên tục trong cả kỳ. Lời xác nhận của người vận hành cần được đối chiếu với log, hồ sơ hoặc kiểm tra độc lập khi phù hợp.

## 14. Ghi nhận kết quả trong hồ sơ rủi ro

Hồ sơ nên thể hiện mối liên hệ giữa kịch bản, kiểm soát và kết luận likelihood. Các trường tham khảo:

| Trường | Nội dung |
|---|---|
| Mã và tên rủi ro | Định danh kịch bản cần đánh giá |
| Sự kiện cần ngăn chặn | Mô tả ranh giới sự kiện và khoảng thời gian |
| Tài sản và mục tiêu | Tài sản, dữ liệu, dịch vụ và mục tiêu bị ảnh hưởng |
| Điều kiện/đường sự kiện | Nguồn đe dọa, điểm yếu và các bước có thể dẫn đến sự kiện |
| Kiểm soát phòng ngừa | Tên, mục tiêu, loại và chủ sở hữu kiểm soát |
| Thiết kế và độ bao phủ | Phạm vi, điều kiện, ngoại lệ và đường thay thế |
| Hiệu lực vận hành | Tần suất, kết quả kiểm tra, sai lệch và bằng chứng |
| Khả năng bị vượt qua | Phương thức né tránh, phụ thuộc và điểm lỗi chung |
| Đánh giá khả năng ngăn chặn | Mức định tính hoặc tham số định lượng cùng căn cứ |
| Likelihood hiện tại | Mức đánh giá sau khi xét kiểm soát và khoảng thời gian |
| Bất định và giới hạn | Thiếu dữ liệu, giả định và điều kiện chưa xác minh |
| Hành động tiếp theo | Khoảng trống, người phụ trách, thời hạn và tiêu chí xác minh |

Ví dụ phát biểu kết luận:

> Kiểm soát MFA và quản lý tài khoản đặc quyền được triển khai trên phần lớn hệ thống trọng yếu và có bằng chứng vận hành trong kỳ. Tuy nhiên, một số tài khoản dịch vụ và hệ thống cũ chưa nằm trong phạm vi, đồng thời quy trình thu hồi quyền của nhà cung cấp còn thủ công. Khả năng ngăn chặn được đánh giá ở mức trung bình; likelihood của kịch bản truy cập trái phép chưa đủ cơ sở để hạ xuống mức thấp. Cần mở rộng phạm vi kiểm soát, xử lý ngoại lệ và đánh giá lại sau khi có bằng chứng.

## 15. Theo dõi và cải thiện khả năng ngăn chặn

Khả năng ngăn chặn thay đổi theo cấu hình, tài sản, quyền, công nghệ và môi trường đe dọa. Vì vậy, tổ chức cần theo dõi các chỉ số và sự kiện có thể làm suy giảm hiệu lực phòng ngừa.

Một số chỉ số tham khảo:

| Chỉ số | Điều cần quan sát |
|---|---|
| Tỷ lệ tài sản trọng yếu được bao phủ bởi kiểm soát phòng ngừa | Phạm vi còn thiếu hoặc tài sản mới chưa được áp dụng |
| Tỷ lệ tài khoản nhạy cảm đáp ứng yêu cầu xác thực | Tài khoản ngoại lệ, tài khoản dịch vụ và quyền khẩn cấp |
| Số điểm yếu nghiêm trọng quá hạn xử lý | Đường khai thác vẫn còn tồn tại |
| Số ngoại lệ kiểm soát chưa hết hạn hoặc quá hạn | Mức độ phụ thuộc vào biện pháp tạm thời |
| Tỷ lệ thay đổi cấu hình được kiểm tra sau triển khai | Nguy cơ kiểm soát bị suy giảm bởi thay đổi |
| Số lần kiểm soát bị vô hiệu hóa hoặc vượt qua | Dấu hiệu đường sự kiện có thể hoàn tất |
| Tỷ lệ hành động khắc phục được xác minh | Mức độ xử lý khoảng trống có bằng chứng |

Chỉ số cần có định nghĩa, nguồn dữ liệu, phạm vi, tần suất, chủ sở hữu và ngưỡng chuyển cấp. Tỷ lệ bao phủ cao không tự chứng minh kiểm soát hiệu quả nếu thiết kế sai hoặc vận hành không ổn định.

### Sự kiện cần đánh giá lại

Nên xem xét lại khả năng ngăn chặn khi:

- Có lỗ hổng mới hoặc phương thức tấn công mới ảnh hưởng đến đường sự kiện.
- Tài sản, dữ liệu, kiến trúc hoặc kết nối thay đổi.
- Thêm nhà cung cấp, tài khoản dịch vụ hoặc kênh truy cập từ xa.
- Kiểm soát bị vô hiệu hóa, có ngoại lệ mới hoặc thay đổi người vận hành.
- Sự cố thực tế cho thấy kiểm soát đã bị vượt qua.
- Kết quả kiểm thử hoặc diễn tập cho thấy đường tấn công vẫn khả thi.
- Khẩu vị rủi ro hoặc yêu cầu pháp lý, hợp đồng thay đổi.

## 16. Những sai lầm thường gặp

- **Đồng nhất khả năng ngăn chặn với likelihood:** đây là hai khái niệm liên quan nhưng không giống nhau; likelihood còn phụ thuộc mức phơi nhiễm, hoạt động đe dọa và điều kiện khác.
- **Cho rằng có công cụ là đã có kiểm soát:** cần xác minh thiết kế, triển khai, độ bao phủ và vận hành.
- **Đánh giá quá rộng:** “ngăn chặn tấn công mạng” không chỉ rõ sự kiện và bước nào cần ngăn.
- **Coi phát hiện là phòng ngừa:** phát hiện sau khi sự kiện xảy ra không làm sự kiện ban đầu chưa từng xảy ra; cần xác định ranh giới sự kiện.
- **Bỏ qua đường tấn công thay thế:** một lớp kiểm soát có thể chặn một phương thức nhưng không chặn được phương thức khác.
- **Giả định các lớp kiểm soát độc lập:** nhiều lớp có thể cùng phụ thuộc một tài khoản, mạng quản trị hoặc nhà cung cấp.
- **Quy đổi mức định tính thành tỷ lệ phần trăm tùy ý:** cần dữ liệu hoặc giả định có căn cứ trước khi lượng hóa.
- **Xem thiếu bằng chứng là kiểm soát không có hoặc hiệu quả:** cần ghi rõ trạng thái chưa xác định và bổ sung kiểm tra.
- **Không cập nhật theo thay đổi:** kết luận cũ có thể không còn đúng khi tài sản hoặc môi trường đe dọa thay đổi.
- **Chỉ xem xét khả năng tấn công mà bỏ qua sai sót vận hành:** lỗi cấu hình, thao tác và quy trình cũng có thể làm sự kiện xảy ra.

## 17. Cách thực hiện đánh giá khả năng ngăn chặn

Khi đánh giá một kịch bản, nhóm có thể thực hiện theo trình tự:

1. **Mô tả sự kiện:** xác định tài sản, sự kiện cần ngăn, ranh giới hoàn tất và khoảng thời gian.
2. **Lập chuỗi sự kiện:** mô tả điều kiện khởi phát, đường tiếp cận, điểm yếu, hành động và hậu quả.
3. **Xác định kiểm soát phòng ngừa:** ghi nhận biện pháp đang tồn tại và bước mà mỗi biện pháp tác động.
4. **Kiểm tra thiết kế:** xác minh kiểm soát có xử lý đúng nguyên nhân và có cơ chế ngoại lệ.
5. **Xác minh độ bao phủ:** đối chiếu tài sản, tài khoản, môi trường và kết nối với phạm vi kiểm soát.
6. **Kiểm tra vận hành:** xem cấu hình, log, hồ sơ, kết quả kiểm thử và sai lệch trong kỳ.
7. **Đánh giá khả năng bị vượt qua:** xem đường thay thế, phụ thuộc chung, năng lực tác nhân và điều kiện thay đổi.
8. **Kết luận khả năng ngăn chặn:** sử dụng thang định tính hoặc tham số định lượng có căn cứ; nêu rõ bất định.
9. **Cập nhật likelihood:** điều chỉnh nhận định khả năng xảy ra dựa trên toàn bộ bối cảnh, tránh quy đổi cơ học.
10. **Giao hành động và theo dõi:** xác định khoảng trống, chủ sở hữu, thời hạn, bằng chứng hoàn thành và điều kiện đánh giá lại.

Khả năng ngăn chặn là một phần quan trọng của việc đánh giá khả năng xảy ra. Khi tổ chức xác định rõ sự kiện, hiểu từng lớp phòng ngừa, kiểm tra độ bao phủ và hiệu lực thực tế, đồng thời xem xét khả năng bị vượt qua, nhận định likelihood sẽ có cơ sở hơn. Kết quả cần được gắn với bằng chứng, chủ sở hữu và hành động cụ thể để tổ chức có thể duy trì năng lực phòng ngừa khi hệ thống và môi trường đe dọa thay đổi.
