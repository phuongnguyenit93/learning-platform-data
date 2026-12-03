# Compensating control

Compensating control (kiểm soát bù đắp) là biện pháp kiểm soát được thiết kế để xử lý một rủi ro hoặc đáp ứng mục tiêu kiểm soát khi biện pháp kiểm soát thông thường không thể triển khai đầy đủ, không khả thi trong bối cảnh hiện tại hoặc chưa thể đạt hiệu quả mong muốn. Kiểm soát bù đắp cần tạo ra mức bảo vệ phù hợp với mục tiêu đang được bảo vệ, có phạm vi rõ ràng, có người chịu trách nhiệm và có bằng chứng về hiệu lực.

Trong module **SECURITY_GOVERNANCE_RISK**, kiểm soát bù đắp là một phần của hoạt động xử lý rủi ro và quản trị ngoại lệ. Tổ chức có thể cần biện pháp này khi hệ thống cũ không hỗ trợ một cơ chế bảo mật mới, quy trình nghiệp vụ có giới hạn kỹ thuật hoặc việc triển khai kiểm soát chuẩn cần thời gian. Quyết định sử dụng phải dựa trên phân tích khoảng trống, đánh giá rủi ro còn lại, thẩm quyền phê duyệt và kế hoạch rà soát.

Kiểm soát bù đắp không tự động miễn trừ nghĩa vụ pháp lý, hợp đồng, giấy phép hoặc yêu cầu của một khuôn khổ cụ thể. Nếu yêu cầu áp dụng quy định điều kiện chấp thuận riêng, tổ chức phải tuân thủ quy trình đó. Một biện pháp chỉ được xem là kiểm soát bù đắp phù hợp khi chứng minh được nó xử lý đúng mục tiêu, được triển khai trong phạm vi cần thiết và được giám sát trong suốt thời gian sử dụng.

## 1. Vì sao cần compensating control?

Trong thực tế, tổ chức có thể không triển khai được kiểm soát ưu tiên vì giới hạn công nghệ, chi phí, phụ thuộc nhà cung cấp, thời gian chuyển đổi hoặc yêu cầu duy trì hoạt động. Nếu chỉ ghi nhận rằng kiểm soát chuẩn chưa có mà không có biện pháp bảo vệ thay thế, tài sản và quy trình có thể tiếp tục chịu mức rủi ro cao.

Ví dụ, một máy chủ cũ chạy ứng dụng nghiệp vụ quan trọng không hỗ trợ MFA ở lớp hệ điều hành. Tổ chức chưa thể nâng cấp ngay vì ứng dụng phụ thuộc một phiên bản phần mềm đã ngừng hỗ trợ. Trong thời gian chờ thay thế, tổ chức có thể giới hạn truy cập qua một jump server được bảo vệ MFA, chỉ cho phép kết nối từ mạng quản trị riêng, ghi nhật ký phiên và rà soát truy cập đặc quyền. Các biện pháp này có thể bù đắp một phần mục tiêu bảo vệ tài khoản quản trị, nếu được thiết kế và kiểm chứng phù hợp.

Compensating control giúp tổ chức:

- Giảm rủi ro trong khi kiểm soát chuẩn chưa thể triển khai.
- Duy trì mức bảo vệ phù hợp cho hệ thống hoặc quy trình có giới hạn kỹ thuật.
- Xử lý khoảng trống kiểm soát có thời hạn và có trách nhiệm.
- Hỗ trợ đáp ứng mục tiêu kiểm soát bằng phương án khác khi được phép.
- Tạo cơ sở minh bạch để đánh giá, phê duyệt và theo dõi ngoại lệ.
- Xác định điều kiện cần thiết để quay lại kiểm soát chuẩn hoặc thay thế hệ thống.

Việc dùng kiểm soát bù đắp cần được xem là một quyết định có quản trị. Nếu tổ chức lặp lại cùng một biện pháp trong thời gian dài mà không đánh giá lại, biện pháp tạm thời có thể trở thành điểm yếu cố hữu.

## 2. Phân biệt compensating control với các khái niệm gần nhau

Các thuật ngữ có thể được dùng khác nhau giữa các tổ chức và khuôn khổ. Vì vậy, cần quy định rõ trong phương pháp quản lý kiểm soát.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Primary/standard control | Kiểm soát chuẩn được thiết kế để đáp ứng yêu cầu hoặc mục tiêu | MFA trực tiếp trên hệ thống |
| Compensating control | Biện pháp thay thế/bù đắp nhằm xử lý cùng mục tiêu khi kiểm soát chuẩn không khả thi hoặc chưa đầy đủ | Bắt buộc truy cập qua jump server có MFA và giám sát |
| Additional control | Kiểm soát bổ sung để tăng cường bảo vệ bên cạnh kiểm soát chuẩn | Cảnh báo đăng nhập từ vị trí bất thường |
| Temporary control | Biện pháp tạm thời trong thời gian chờ giải pháp lâu dài | Giới hạn truy cập mạng cho đến khi nâng cấp |
| Mitigating control | Biện pháp làm giảm khả năng xảy ra hoặc tác động của rủi ro | Phân đoạn mạng để hạn chế lan rộng |
| Exception | Quyết định cho phép sai khác khỏi một yêu cầu trong phạm vi và thời hạn được quản lý | Chấp thuận ngoại lệ có điều kiện theo thẩm quyền |
| Risk acceptance | Quyết định chấp nhận phần rủi ro còn lại | Chấp nhận rủi ro thấp trong giới hạn đã phê duyệt |

Một compensating control có thể đồng thời là mitigating control hoặc temporary control, nhưng các khái niệm không đồng nghĩa. “Tạm thời” mô tả thời gian sử dụng; “bù đắp” mô tả vai trò đối với mục tiêu kiểm soát; “giảm thiểu” mô tả tác động đối với rủi ro.

Ngoại lệ là trạng thái hoặc quyết định quản trị về việc chưa đáp ứng yêu cầu. Compensating control là một phần biện pháp xử lý có thể được đưa vào hồ sơ ngoại lệ. Việc có biện pháp bù đắp không tự động khiến ngoại lệ được chấp thuận.

## 3. Mục tiêu của kiểm soát bù đắp

Kiểm soát bù đắp cần bảo vệ cùng mục tiêu hoặc mục tiêu tương đương với kiểm soát chuẩn. Không nên chọn biện pháp chỉ vì nó dễ triển khai hoặc có vẻ liên quan đến bảo mật.

Một mục tiêu kiểm soát thường trả lời:

- Tài sản, thông tin hoặc hoạt động nào cần được bảo vệ?
- Hành vi, sự kiện hoặc điều kiện nào cần ngăn chặn hoặc phát hiện?
- Phạm vi người dùng, hệ thống, dữ liệu và môi trường nào cần bao phủ?
- Mức bảo vệ cần đạt là gì?
- Bằng chứng nào cho thấy mục tiêu đã được đáp ứng?
- Rủi ro còn lại nào vẫn có thể tồn tại?

Ví dụ, mục tiêu của MFA là tăng độ tin cậy khi xác thực, giảm khả năng một yếu tố bị lộ đủ để kẻ khác truy cập. Nếu hệ thống cũ không hỗ trợ MFA, chỉ giới hạn địa chỉ IP có thể giảm bề mặt truy cập nhưng chưa chắc đáp ứng đầy đủ mục tiêu xác thực đa yếu tố. Cần kết hợp các biện pháp khác như xác thực mạnh tại điểm truy cập trung gian, quản lý thiết bị, giới hạn quyền, ghi nhận phiên và giám sát bất thường.

Điểm quan trọng là đánh giá cơ chế bảo vệ, không chỉ so sánh tên của hai kiểm soát.

## 4. Khi nào nên xem xét compensating control?

Có thể xem xét kiểm soát bù đắp khi tổ chức có căn cứ cho thấy kiểm soát chuẩn không thể triển khai hoặc không thể đáp ứng mục tiêu trong điều kiện hiện tại.

Các tình huống thường gặp:

- Hệ thống cũ không hỗ trợ cơ chế bảo mật cần thiết.
- Nâng cấp hoặc thay thế có nguy cơ làm gián đoạn dịch vụ trọng yếu.
- Nhà cung cấp chưa hỗ trợ tính năng bắt buộc trong thời gian chuyển tiếp.
- Một kiểm soát chuẩn không phù hợp với mô hình vận hành hoặc kiến trúc cụ thể.
- Có giới hạn kỹ thuật được xác minh và không thể khắc phục ngay.
- Tổ chức cần một biện pháp chuyển tiếp trong khi thực hiện kế hoạch khắc phục dài hạn.

Trước khi chọn compensating control, cần kiểm tra liệu có thể triển khai kiểm soát chuẩn bằng cấu hình, tích hợp, nâng cấp hoặc thay đổi quy trình hợp lý hay không. Không nên kết luận “không khả thi” chỉ vì nhóm triển khai chưa quen công nghệ, thiếu kế hoạch hoặc chưa được cấp nguồn lực.

Lý do không triển khai kiểm soát chuẩn cần được ghi rõ, có bằng chứng và thời hạn xem xét lại. Nếu nguyên nhân chỉ là trì hoãn ngân sách, tổ chức cần đánh giá xem mức rủi ro có thể chấp nhận trong thời gian chờ hay không.

## 5. Điều kiện để một biện pháp được coi là bù đắp phù hợp

Một biện pháp không trở thành compensating control chỉ vì được đặt tên như vậy. Cần đánh giá tối thiểu các điều kiện:

1. **Có mục tiêu rõ:** chỉ ra mục tiêu kiểm soát chuẩn mà biện pháp bù đắp hỗ trợ.
2. **Xử lý đúng rủi ro:** có cơ chế giảm khả năng xảy ra, tác động hoặc phạm vi phơi lộ của kịch bản.
3. **Bao phủ đủ phạm vi:** áp dụng cho tài sản, người dùng, môi trường và thời gian cần thiết.
4. **Có hiệu lực:** thiết kế phù hợp, triển khai đầy đủ và vận hành ổn định.
5. **Có bằng chứng:** có thể kiểm tra độc lập qua cấu hình, nhật ký, hồ sơ hoặc kết quả thử nghiệm.
6. **Có chủ sở hữu:** xác định người vận hành, người theo dõi và người chịu trách nhiệm rủi ro.
7. **Có thời hạn và rà soát:** xác định ngày hết hiệu lực hoặc sự kiện phải đánh giá lại.
8. **Không tạo rủi ro lớn hơn:** xem xét tác động mới đến bảo mật, tính sẵn sàng, quyền riêng tư và vận hành.
9. **Được chấp thuận đúng thẩm quyền:** tuân thủ chính sách nội bộ và yêu cầu của khuôn khổ áp dụng.

Nếu một điều kiện quan trọng chưa đạt, cần ghi nhận khoảng trống và không báo cáo kiểm soát như thể đã đáp ứng đầy đủ mục tiêu.

## 6. Quy trình thiết kế compensating control

Thiết kế kiểm soát bù đắp nên bắt đầu từ yêu cầu và kịch bản rủi ro, sau đó mới chọn biện pháp.

Một quy trình có thể gồm:

1. Xác định yêu cầu hoặc kiểm soát chuẩn chưa đáp ứng.
2. Mô tả tài sản, hệ thống, quy trình và phạm vi liên quan.
3. Xác định lý do kiểm soát chuẩn không khả thi hoặc chưa thể triển khai.
4. Phân tích kịch bản rủi ro nếu không có biện pháp bù đắp.
5. Xác định mục tiêu kiểm soát cần duy trì.
6. Đề xuất một hoặc nhiều biện pháp thay thế.
7. Đánh giá mức bao phủ, hiệu lực, chi phí và tác động vận hành.
8. Xác định rủi ro phát sinh và residual risk dự kiến.
9. Thiết kế cách đo lường và bằng chứng vận hành.
10. Trình phê duyệt theo thẩm quyền và theo yêu cầu bên ngoài nếu có.
11. Triển khai, kiểm thử và xác minh.
12. Theo dõi định kỳ và chuyển về kiểm soát chuẩn khi điều kiện cho phép.

Không nên bắt đầu bằng câu hỏi “có công cụ nào thay thế được không?”. Cần bắt đầu bằng mục tiêu kiểm soát và nguyên nhân khiến mục tiêu chưa được đáp ứng.

## 7. Lập bản đồ từ kiểm soát chuẩn đến kiểm soát bù đắp

Mapping (lập bản đồ) giúp chứng minh biện pháp bù đắp liên quan trực tiếp đến yêu cầu cần xử lý.

Một bảng mapping nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Requirement/control ID | Mã yêu cầu hoặc kiểm soát chuẩn |
| Control objective | Mục tiêu cần bảo vệ |
| Standard control | Biện pháp chuẩn và phạm vi áp dụng |
| Gap | Phần chưa đáp ứng |
| Reason | Lý do không thể triển khai đầy đủ |
| Risk scenario | Kịch bản rủi ro do khoảng trống tạo ra |
| Compensating control | Biện pháp bù đắp đề xuất |
| Coverage | Phạm vi được bảo vệ và phần còn thiếu |
| Evidence | Bằng chứng về thiết kế, triển khai và vận hành |
| Residual risk | Rủi ro còn lại sau biện pháp |
| Approval | Người và cấp phê duyệt |
| Review/expiry | Ngày rà soát hoặc hết hiệu lực |

Ví dụ, yêu cầu là xác thực mạnh cho truy cập quản trị. Kiểm soát chuẩn là MFA trực tiếp trên hệ thống. Khoảng trống là hệ điều hành cũ không hỗ trợ tích hợp MFA. Biện pháp bù đắp là bắt buộc truy cập qua jump server có MFA, chỉ cho phép kết nối từ mạng quản trị, giới hạn quyền, ghi hình hoặc ghi nhật ký phiên và rà soát truy cập. Mapping phải chỉ ra liệu mọi đường truy cập có bị buộc đi qua jump server hay còn đường kết nối trực tiếp.

Nếu còn đường truy cập trực tiếp, biện pháp chưa bao phủ toàn bộ mục tiêu. Cần đóng đường đó, bổ sung kiểm soát hoặc ghi nhận rõ phần chưa được xử lý.

## 8. Đánh giá tính tương đương và mức bảo vệ

Tính tương đương không có nghĩa hai kiểm soát phải có cùng công nghệ hoặc cùng cách vận hành. Điều cần đánh giá là biện pháp bù đắp có tạo ra mức bảo vệ phù hợp cho mục tiêu trong phạm vi cụ thể hay không.

Có thể xem xét:

- Mức giảm khả năng xảy ra của kịch bản.
- Mức giới hạn hậu quả nếu sự kiện xảy ra.
- Khả năng phát hiện và thời gian phản ứng.
- Phạm vi người dùng, hệ thống và dữ liệu được bao phủ.
- Khả năng chống né tránh hoặc vô hiệu hóa kiểm soát.
- Mức độ độc lập với thành phần đang có điểm yếu.
- Khả năng kiểm tra và tái lập bằng chứng.
- Điều kiện vận hành và phụ thuộc bên ngoài.

Không nên khẳng định “tương đương hoàn toàn” nếu chỉ có một kiểm soát thay thế đơn lẻ và chưa thử nghiệm. Có thể kết luận theo mức: đáp ứng mục tiêu trong phạm vi đã xác minh; đáp ứng một phần và cần kiểm soát bổ sung; hoặc chưa đủ căn cứ để coi là bù đắp.

Với một số khuôn khổ hoặc chương trình đánh giá, tiêu chí chấp nhận compensating control được quy định cụ thể. Tổ chức cần đối chiếu yêu cầu đó và không tự suy ra rằng đánh giá nội bộ đồng nghĩa với việc bên đánh giá hoặc cơ quan quản lý đã chấp thuận.

## 9. Đánh giá thiết kế của compensating control

Thiết kế tốt phải xử lý được nguyên nhân hoặc hậu quả đã xác định. Một kiểm soát bù đắp yếu có thể tạo ra cảm giác an toàn mà không thay đổi đáng kể mức rủi ro.

Cần kiểm tra:

- Mục tiêu kiểm soát có được diễn đạt cụ thể không?
- Biện pháp có liên quan trực tiếp đến kịch bản không?
- Có điểm truy cập hoặc trường hợp ngoại lệ nào bị bỏ sót không?
- Vai trò và trách nhiệm có rõ không?
- Kiểm soát có phụ thuộc vào một tài khoản, thiết bị hoặc người duy nhất không?
- Có cơ chế xử lý khi kiểm soát không hoạt động không?
- Có tiêu chí đo lường và bằng chứng cần lưu không?
- Có thể vận hành trong điều kiện sự cố hoặc mất kết nối không?

Ví dụ, dùng jump server để bù đắp MFA trên máy chủ cũ chỉ có thiết kế tốt nếu mọi truy cập quản trị đều bị buộc đi qua jump server. Nếu quản trị viên vẫn có thể kết nối trực tiếp từ mạng nội bộ hoặc dùng tài khoản cục bộ không được giám sát, mục tiêu chưa được bảo vệ đầy đủ.

## 10. Đánh giá triển khai và phạm vi bao phủ

Sau khi thiết kế, cần xác minh kiểm soát đã được triển khai trên đúng phạm vi. Một kiểm soát có thể hoạt động tốt trong môi trường thử nghiệm nhưng chưa bao phủ môi trường sản xuất, tài khoản dịch vụ hoặc nhà cung cấp.

Cần xác minh:

- Danh sách tài sản và hệ thống thuộc phạm vi.
- Tất cả tài khoản, nhóm người dùng và đường truy cập.
- Môi trường sản xuất, thử nghiệm và quản trị.
- Các địa điểm và kết nối từ xa.
- Tài khoản khẩn cấp và tài khoản dịch vụ.
- Các ngoại lệ, thiết bị cũ và đường truy cập trực tiếp.
- Nhà cung cấp hoặc bên thứ ba có quyền truy cập.

Có thể dùng kiểm tra cấu hình, đối chiếu danh mục, quét phạm vi, thử nghiệm đường truy cập và rà soát mẫu. Kết quả cần ghi số lượng thuộc phạm vi, số lượng được bảo vệ, số ngoại lệ và cách xử lý phần chưa bao phủ.

Nếu chỉ 95% tài khoản được đưa vào kiểm soát, không được báo cáo biện pháp bao phủ 100%. Phần còn thiếu cần có hành động, chủ sở hữu và thời hạn riêng.

## 11. Đánh giá hiệu lực vận hành

Một compensating control phải vận hành nhất quán trong khoảng thời gian cần đánh giá. Bằng chứng về cấu hình tại một thời điểm không chứng minh rằng kiểm soát đã hoạt động liên tục.

Ví dụ với jump server:

- Nhật ký xác thực cho thấy người dùng đã dùng MFA.
- Nhật ký phiên cho thấy hoạt động quản trị được ghi nhận.
- Báo cáo mạng cho thấy máy chủ cũ không có đường truy cập trực tiếp.
- Hồ sơ rà soát cho thấy tài khoản không còn nhu cầu đã bị thu hồi.
- Kết quả kiểm tra mẫu xác nhận cảnh báo được xử lý theo quy trình.

Cần xác định tần suất kiểm tra phù hợp với mức độ rủi ro. Kiểm soát trọng yếu có thể cần giám sát liên tục hoặc kiểm tra thường xuyên; kiểm soát ít thay đổi có thể được rà soát theo chu kỳ. Tần suất phải có căn cứ, không nên chọn chỉ vì thuận tiện.

Nếu có một lần kiểm soát thất bại, cần đánh giá thời gian, phạm vi và hậu quả tiềm tàng. Không nên chỉ ghi “đã khắc phục” mà bỏ qua việc xem liệu khoảng thời gian kiểm soát không hoạt động có làm thay đổi residual risk hay không.

## 12. Phối hợp nhiều kiểm soát bù đắp

Một biện pháp đơn lẻ có thể không đáp ứng đủ mục tiêu. Có thể kết hợp nhiều kiểm soát bổ trợ để tạo các lớp bảo vệ.

Ví dụ, khi hệ thống cũ không hỗ trợ MFA trực tiếp:

- Jump server yêu cầu MFA.
- Mạng quản trị được tách riêng.
- Chỉ thiết bị quản trị được phê duyệt mới kết nối.
- Quyền quản trị được giới hạn theo nhiệm vụ.
- Phiên quản trị được ghi nhật ký và giám sát.
- Tài khoản khẩn cấp được bảo vệ và rà soát sau sử dụng.
- Kết nối trực tiếp bị chặn và kiểm tra định kỳ.

Cần đánh giá tính độc lập của các lớp. Nếu MFA và giám sát đều phụ thuộc vào cùng một dịch vụ định danh, sự cố định danh có thể ảnh hưởng cả hai. Có thể cần phương án vận hành khẩn cấp riêng, nhưng phải kiểm soát chặt và lưu dấu vết.

Nhiều kiểm soát không tự động có nghĩa mức bảo vệ cao. Cần kiểm tra chúng có thực sự bổ trợ, bao phủ các đường tấn công khác nhau và có thể vận hành cùng nhau hay không.

## 13. Kiểm soát bù đắp và nghĩa vụ tuân thủ

Một compensating control có thể giúp giảm rủi ro, nhưng không mặc nhiên thay thế một yêu cầu pháp lý, hợp đồng hoặc tiêu chuẩn. Trước khi sử dụng, cần xác định:

- Yêu cầu có cho phép phương án thay thế hay không?
- Có điều kiện tương đương, phê duyệt hoặc thông báo cụ thể không?
- Ai có quyền chấp thuận: tổ chức, khách hàng, bên đánh giá hay cơ quan quản lý?
- Bằng chứng nào cần nộp hoặc lưu?
- Thời hạn và phạm vi áp dụng là gì?
- Có điều kiện nào khiến phương án mất hiệu lực?

Nếu yêu cầu bắt buộc không cho phép ngoại lệ, tổ chức phải đáp ứng yêu cầu, thay đổi hoạt động hoặc dừng phần hoạt động liên quan. Không thể dùng biên bản chấp nhận rủi ro nội bộ để hợp thức hóa việc vi phạm nghĩa vụ bắt buộc.

Nếu khuôn khổ cho phép compensating control nhưng yêu cầu phê duyệt bên ngoài, cần hoàn tất quy trình đó trước khi tuyên bố đáp ứng yêu cầu theo khuôn khổ. Trạng thái nội bộ nên phân biệt rõ “đã triển khai”, “đang chờ phê duyệt” và “được chấp thuận”.

## 14. Liên hệ với risk exception

Risk exception (ngoại lệ rủi ro) ghi nhận việc một yêu cầu hoặc kiểm soát chưa được đáp ứng theo điều kiện thông thường. Compensating control có thể là biện pháp xử lý trong hồ sơ ngoại lệ.

Một hồ sơ ngoại lệ có thể bao gồm:

- Yêu cầu hoặc kiểm soát chuẩn chưa đáp ứng.
- Lý do và căn cứ của giới hạn.
- Tài sản, hệ thống và phạm vi ảnh hưởng.
- Kịch bản rủi ro và mức đánh giá.
- Biện pháp bù đắp và bằng chứng.
- Residual risk.
- Người chịu trách nhiệm và cấp phê duyệt.
- Thời hạn, điều kiện và ngày rà soát.
- Kế hoạch khắc phục hoặc thay thế lâu dài.

Ngoại lệ không nên được phê duyệt chỉ vì đã có một biện pháp bù đắp trên giấy. Cần đánh giá hiệu lực thực tế và thẩm quyền chấp nhận. Nếu biện pháp không đạt mục tiêu, tổ chức phải bổ sung kiểm soát, giảm phạm vi hoạt động hoặc chuyển cấp quyết định.

## 15. Quản lý rủi ro mới do compensating control tạo ra

Biện pháp bù đắp có thể tạo ra rủi ro mới hoặc làm tăng rủi ro ở thuộc tính khác.

Ví dụ:

- Jump server trở thành điểm truy cập tập trung và mục tiêu hấp dẫn.
- Ghi hình phiên quản trị tạo dữ liệu nhạy cảm cần bảo vệ.
- Chặn truy cập trực tiếp có thể gây gián đoạn khi jump server lỗi.
- Một tài khoản khẩn cấp có thể bị lạm dụng nếu không được giám sát.
- Thiết bị kiểm soát trung gian trở thành điểm lỗi đơn.
- Biện pháp thủ công làm tăng sai sót và phụ thuộc nhân sự.

Trước khi triển khai, cần đánh giá ảnh hưởng đến confidentiality, integrity, availability, quyền riêng tư, vận hành và khả năng phục hồi. Nên xác định kiểm soát bảo vệ chính biện pháp bù đắp, ví dụ MFA cho jump server, quản lý bản vá, phân tách quyền, sao lưu cấu hình và giám sát độc lập.

Sau khi triển khai, cập nhật risk register nếu xuất hiện kịch bản mới. Không nên chỉ theo dõi rủi ro ban đầu mà bỏ qua rủi ro từ chính phương án xử lý.

## 16. Xác định residual risk sau kiểm soát bù đắp

Sau khi triển khai, cần đánh giá residual risk dựa trên kiểm soát đã được xác minh. Cần phân biệt mức rủi ro dự kiến trong kế hoạch với mức rủi ro thực tế sau vận hành.

Các bước:

1. Xác nhận kịch bản và phạm vi.
2. Ghi lại kiểm soát chuẩn chưa đáp ứng và khoảng trống.
3. Liệt kê các biện pháp bù đắp đã triển khai.
4. Kiểm tra thiết kế, phạm vi và hiệu lực vận hành.
5. Ghi nhận ngoại lệ, lỗi và phụ thuộc.
6. Đánh giá lại khả năng xảy ra và tác động.
7. So sánh residual risk với khẩu vị và ngưỡng chịu đựng.
8. Xác định hành động bổ sung hoặc quyết định chấp nhận.
9. Ghi thời hạn và sự kiện kích hoạt đánh giá lại.

Không nên giảm điểm rủi ro chỉ vì kiểm soát đã được mua hoặc cấu hình. Nếu chưa có bằng chứng cho thấy nó vận hành, cần phản ánh giới hạn đó trong đánh giá.

Nếu residual risk vẫn vượt ngưỡng, có thể cần giảm phạm vi hệ thống, bổ sung kiểm soát, chuyển đổi nền tảng hoặc dừng hoạt động. Chấp nhận rủi ro phải đúng thẩm quyền và không thay thế nghĩa vụ bắt buộc.

## 17. Quy trình phê duyệt compensating control

Phê duyệt cần bảo đảm người quyết định hiểu khoảng trống, mục tiêu, hiệu lực và rủi ro còn lại.

Hồ sơ trình duyệt nên nêu:

- Yêu cầu hoặc kiểm soát chuẩn liên quan.
- Lý do không thể triển khai kiểm soát chuẩn.
- Phân tích các phương án thay thế đã xem xét.
- Mô tả biện pháp bù đắp và cơ chế hoạt động.
- Phạm vi bao phủ và các trường hợp ngoại lệ.
- Bằng chứng thử nghiệm hoặc đánh giá thiết kế.
- Rủi ro mới và residual risk.
- Chi phí, nguồn lực và tác động vận hành.
- Chủ sở hữu kiểm soát và Risk owner.
- Thời hạn, kế hoạch khắc phục dài hạn và điều kiện kết thúc.
- Phê duyệt bên ngoài nếu yêu cầu áp dụng quy định.

Cần tách vai trò đề xuất, triển khai, xác minh và phê duyệt khi phù hợp. Người trực tiếp triển khai không nên là người duy nhất tự xác nhận kiểm soát có hiệu lực. Với rủi ro trọng yếu, cần có đánh giá độc lập hoặc kiểm tra chéo.

## 18. Theo dõi thời hạn và điều kiện kết thúc

Compensating control thường được dùng trong một điều kiện cụ thể. Khi điều kiện thay đổi, biện pháp có thể không còn phù hợp.

Hồ sơ cần xác định:

- Ngày bắt đầu áp dụng.
- Ngày rà soát tiếp theo.
- Ngày hết hiệu lực hoặc điều kiện kết thúc.
- Sự kiện buộc phải đánh giá lại.
- Điều kiện chuyển sang kiểm soát chuẩn.
- Người chịu trách nhiệm theo dõi.
- Cơ chế gia hạn và cấp phê duyệt.

Các sự kiện kích hoạt đánh giá lại có thể gồm:

- Hệ thống hoặc ứng dụng được nâng cấp.
- Nhà cung cấp bổ sung tính năng bảo mật.
- Kiến trúc hoặc đường truy cập thay đổi.
- Kiểm soát bù đắp thất bại hoặc có ngoại lệ.
- Xuất hiện lỗ hổng mới.
- Mức rủi ro hoặc phạm vi dữ liệu tăng.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu đánh giá thay đổi.
- Đến ngày hết hạn đã phê duyệt.

Không nên gia hạn tự động. Mỗi lần gia hạn cần xác minh lý do ban đầu còn đúng, biện pháp còn hiệu quả, residual risk còn trong giới hạn và kế hoạch lâu dài có tiến triển hay không.

## 19. Chuyển từ kiểm soát bù đắp về kiểm soát chuẩn

Mục tiêu dài hạn thường là khôi phục kiểm soát chuẩn hoặc thay thế hệ thống bằng giải pháp có khả năng đáp ứng yêu cầu tốt hơn. Kế hoạch chuyển đổi cần được quản lý như một dự án hoặc hành động xử lý rủi ro.

Các bước có thể gồm:

1. Xác định giải pháp đích và yêu cầu kiểm soát chuẩn.
2. Đánh giá phụ thuộc, tương thích và tác động chuyển đổi.
3. Lập lộ trình, ngân sách, người chịu trách nhiệm và mốc hoàn thành.
4. Thử nghiệm giải pháp mới trong phạm vi kiểm soát.
5. Chuyển đổi dữ liệu, cấu hình và quyền truy cập.
6. Xác minh kiểm soát chuẩn đã hoạt động trên toàn phạm vi.
7. Kiểm tra không còn đường truy cập hoặc ngoại lệ cũ ngoài kiểm soát.
8. Thu hồi hoặc vô hiệu hóa biện pháp bù đắp không còn cần thiết.
9. Đóng ngoại lệ sau khi xác minh và lưu bằng chứng.
10. Cập nhật risk register, control register và hồ sơ tài sản.

Không nên gỡ bỏ compensating control ngay khi giải pháp mới được cài đặt. Cần xác minh hoạt động đầu cuối và có kế hoạch quay lui trong giai đoạn chuyển tiếp.

## 20. Bằng chứng cần lưu

Bằng chứng là cơ sở để chứng minh kiểm soát bù đắp được thiết kế, triển khai, vận hành và phê duyệt đúng cách.

| Nhóm bằng chứng | Ví dụ | Mục đích |
|---|---|---|
| Căn cứ khoảng trống | Tài liệu kỹ thuật, xác nhận nhà cung cấp, kết quả kiểm tra | Chứng minh lý do kiểm soát chuẩn chưa khả thi |
| Mapping mục tiêu | Bảng liên kết yêu cầu, kiểm soát chuẩn và biện pháp bù đắp | Chứng minh mục tiêu được xử lý |
| Thiết kế | Sơ đồ, cấu hình, quy trình, phân quyền | Xác minh cơ chế bảo vệ |
| Triển khai | Danh sách tài sản, tài khoản, hệ thống và phạm vi | Chứng minh độ bao phủ |
| Vận hành | Log, báo cáo giám sát, ticket, kết quả rà soát | Chứng minh kiểm soát hoạt động |
| Kiểm thử | Kịch bản thử, kết quả và phát hiện | Xác minh hiệu lực |
| Phê duyệt | Hồ sơ ngoại lệ, quyết định và điều kiện | Chứng minh thẩm quyền |
| Theo dõi | Chỉ số, báo cáo, lịch rà soát và gia hạn | Chứng minh giám sát liên tục |
| Kết thúc | Bằng chứng chuyển về kiểm soát chuẩn và đóng ngoại lệ | Chứng minh biện pháp đã được kết thúc có kiểm soát |

Bằng chứng cần có nguồn, thời điểm, phạm vi, người tạo hoặc xác nhận và khả năng truy xuất. Một email nói rằng “đã bật jump server” không đủ chứng minh mọi đường truy cập đều đi qua đó. Cần đối chiếu cấu hình mạng, danh sách tài khoản, log và kiểm tra mẫu.

## 21. Chỉ số giám sát compensating control

Có thể sử dụng các chỉ số để đánh giá chất lượng và tính bền vững:

| Chỉ số | Ý nghĩa | Hành động khi không đạt |
|---|---|---|
| Tỷ lệ tài sản thuộc phạm vi được bao phủ | Đánh giá mức triển khai | Xác định phần bị bỏ sót và bổ sung kiểm soát |
| Tỷ lệ kiểm tra vận hành đạt yêu cầu | Đánh giá hiệu lực | Điều tra lỗi và đánh giá lại residual risk |
| Số ngoại lệ của kiểm soát bù đắp | Nhận diện trường hợp không được bảo vệ | Xử lý ngoại lệ và báo cáo theo ngưỡng |
| Số ngày đến hạn rà soát | Theo dõi thời hạn | Lập lịch đánh giá và trình gia hạn nếu cần |
| Tỷ lệ hành động khắc phục đúng hạn | Theo dõi kế hoạch dài hạn | Leo thang chậm tiến độ |
| Thời gian phát hiện và phản ứng | Đo khả năng phát hiện/ứng phó | Điều chỉnh giám sát và quy trình |
| Số sự cố liên quan | Theo dõi xu hướng | Đánh giá lại thiết kế và hiệu lực |
| Tỷ lệ hồ sơ có bằng chứng đầy đủ | Đánh giá khả năng kiểm chứng | Bổ sung hồ sơ và kiểm soát lưu trữ |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Không nên chỉ đo số lượng kiểm soát đã triển khai; cần xem biện pháp có đạt mục tiêu và còn phù hợp không.

## 22. Ví dụ thực hành: Bù đắp MFA cho máy chủ cũ

Một doanh nghiệp vận hành ứng dụng kế toán trên máy chủ cũ. Hệ điều hành không hỗ trợ MFA trực tiếp cho tài khoản quản trị. Việc nâng cấp ngay có nguy cơ làm gián đoạn hoạt động vì ứng dụng phụ thuộc phiên bản cũ.

**Khoảng trống:** tài khoản quản trị có thể được sử dụng chỉ với mật khẩu, làm tăng nguy cơ truy cập trái phép nếu thông tin xác thực bị lộ.

**Mục tiêu:** tăng độ tin cậy của xác thực, giới hạn đường truy cập quản trị và tạo khả năng truy xuất hoạt động.

**Biện pháp bù đắp:**

1. Chỉ cho phép truy cập quản trị qua jump server được bảo vệ MFA.
2. Chặn kết nối quản trị trực tiếp từ mạng người dùng và Internet.
3. Giới hạn jump server cho thiết bị quản trị được phê duyệt.
4. Cấp tài khoản riêng theo cá nhân và áp dụng quyền tối thiểu.
5. Ghi nhật ký phiên và gửi log đến hệ thống giám sát độc lập.
6. Rà soát danh sách người được phép truy cập theo chu kỳ.
7. Quản lý tài khoản khẩn cấp riêng, yêu cầu phê duyệt và rà soát sau sử dụng.

**Xác minh:** kiểm tra cấu hình tường lửa, đường định tuyến, danh sách tài khoản, báo cáo MFA, nhật ký phiên và kết quả thử truy cập trực tiếp. Cần kiểm tra cả tài khoản dịch vụ và cơ chế bảo trì của nhà cung cấp.

**Residual risk:** vẫn có nguy cơ jump server bị chiếm quyền, tài khoản khẩn cấp bị lạm dụng hoặc hệ thống cũ có lỗ hổng chưa được vá. Các rủi ro này cần được đánh giá và xử lý riêng.

**Kế hoạch lâu dài:** thay thế hoặc nâng cấp hệ thống để hỗ trợ xác thực mạnh trực tiếp. Kiểm soát bù đắp có ngày rà soát và điều kiện kết thúc rõ ràng.

## 23. Ví dụ thực hành: Bù đắp kiểm soát phân đoạn mạng

Một thiết bị công nghiệp cũ cần trao đổi dữ liệu với hệ thống giám sát nhưng không hỗ trợ các cơ chế bảo vệ mạng hiện đại. Việc cài tác nhân bảo mật trực tiếp có thể làm thiết bị mất ổn định.

**Khoảng trống:** thiết bị không thể chạy tác nhân bảo vệ đầu cuối theo tiêu chuẩn chung và giao thức truyền thông có giới hạn.

**Mục tiêu:** giới hạn thiết bị có thể giao tiếp, ngăn truy cập trái phép và phát hiện lưu lượng bất thường.

**Biện pháp bù đắp:**

- Đặt thiết bị trong vùng mạng riêng.
- Chỉ cho phép kết nối đến các địa chỉ, cổng và giao thức cần thiết.
- Chặn truy cập từ mạng văn phòng và Internet.
- Dùng gateway trung gian để kiểm soát luồng dữ liệu.
- Giám sát lưu lượng và cảnh báo thay đổi bất thường.
- Quản lý truy cập vật lý và quy trình bảo trì.
- Sao lưu cấu hình và kiểm tra khả năng phục hồi.

**Xác minh:** rà soát quy tắc firewall, kiểm thử luồng cho phép và luồng bị chặn, đối chiếu log, kiểm tra danh sách thiết bị và diễn tập xử lý sự cố.

Biện pháp này không thay thế mọi chức năng của tác nhân bảo vệ đầu cuối. Cần ghi rõ mục tiêu được bù đắp, phần còn thiếu và các rủi ro vẫn tồn tại như lỗ hổng trong thiết bị hoặc nguy cơ truy cập vật lý.

## 24. Những sai lầm thường gặp

- Gọi một biện pháp là compensating control mà không nêu mục tiêu cần bù đắp.
- Chọn kiểm soát vì dễ triển khai mà không phân tích kịch bản.
- Cho rằng có biện pháp thay thế là tự động được miễn yêu cầu chuẩn.
- Không chứng minh lý do kiểm soát chuẩn không khả thi.
- Không kiểm tra đường truy cập hoặc tài sản bị bỏ sót.
- Chỉ đánh giá thiết kế mà không kiểm tra triển khai và vận hành.
- Coi log hoặc ảnh chụp cấu hình tại một thời điểm là bằng chứng đầy đủ.
- Dùng một kiểm soát bù đắp có cùng điểm lỗi với thành phần đang có vấn đề.
- Không đánh giá rủi ro mới do biện pháp bù đắp tạo ra.
- Không xác định người chịu trách nhiệm và cấp phê duyệt.
- Gia hạn ngoại lệ tự động mà không đánh giá lại.
- Không có kế hoạch quay về kiểm soát chuẩn hoặc thay thế hệ thống.
- Báo cáo residual risk thấp hơn thực tế khi kiểm soát chỉ bao phủ một phần.
- Đóng ngoại lệ ngay khi cài giải pháp mới mà chưa xác minh.

## 25. Danh sách tự rà soát compensating control

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Kiểm soát chuẩn nào chưa đáp ứng? | Requirement/control ID và mô tả khoảng trống |
| Lý do chưa thể triển khai đã được xác minh chưa? | Tài liệu kỹ thuật, nhà cung cấp và phân tích khả thi |
| Mục tiêu kiểm soát cần duy trì có rõ không? | Control objective và kịch bản rủi ro |
| Biện pháp bù đắp có xử lý đúng mục tiêu không? | Mapping và giải thích cơ chế |
| Phạm vi bao phủ có đầy đủ không? | Danh sách tài sản, tài khoản, môi trường và ngoại lệ |
| Thiết kế có phù hợp không? | Sơ đồ, cấu hình, quy trình và phân quyền |
| Kiểm soát đã triển khai và vận hành chưa? | Cấu hình, log, ticket và kết quả kiểm tra |
| Có rủi ro mới hoặc điểm lỗi chung không? | Đánh giá phụ thuộc và tác động CIA |
| Residual risk có được đánh giá lại không? | Ma trận rủi ro, giả định và bằng chứng |
| Có đúng thẩm quyền phê duyệt không? | Hồ sơ ngoại lệ và quyết định |
| Yêu cầu bên ngoài có cho phép phương án không? | Điều khoản, hướng dẫn và chấp thuận cần thiết |
| Thời hạn và điều kiện kết thúc có rõ không? | Ngày rà soát, ngày hết hiệu lực và trigger |
| Kế hoạch dài hạn có người chịu trách nhiệm không? | Kế hoạch nâng cấp/thay thế và tiến độ |
| Bằng chứng có truy xuất được không? | Kho hồ sơ, nguồn, thời điểm và người xác nhận |

## 26. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích compensating control và phân biệt với kiểm soát chuẩn, kiểm soát bổ sung, mitigating control, temporary control và risk exception.
2. Xác định tình huống phù hợp để xem xét biện pháp bù đắp.
3. Phân tích mục tiêu kiểm soát và kịch bản rủi ro trước khi lựa chọn biện pháp.
4. Lập bản đồ giữa yêu cầu, khoảng trống, kiểm soát chuẩn và kiểm soát bù đắp.
5. Đánh giá tính tương đương, thiết kế, triển khai, phạm vi và hiệu lực vận hành.
6. Nhận diện rủi ro mới và phụ thuộc do biện pháp bù đắp tạo ra.
7. Đánh giá residual risk và xác định thẩm quyền phê duyệt.
8. Quản lý ngoại lệ, thời hạn, gia hạn và điều kiện kết thúc.
9. Thu thập bằng chứng và chỉ số để theo dõi hiệu quả.
10. Lập kế hoạch chuyển về kiểm soát chuẩn hoặc thay thế hệ thống.

Compensating control giúp tổ chức duy trì mức bảo vệ phù hợp khi kiểm soát chuẩn chưa thể triển khai, nhưng chỉ có giá trị khi mục tiêu được xác định rõ, biện pháp bao phủ đúng phạm vi và hiệu lực được chứng minh. Quản trị tốt cần ghi nhận lý do, thẩm quyền, residual risk, thời hạn và kế hoạch kết thúc để biện pháp bù đắp không trở thành ngoại lệ kéo dài thiếu kiểm soát.
