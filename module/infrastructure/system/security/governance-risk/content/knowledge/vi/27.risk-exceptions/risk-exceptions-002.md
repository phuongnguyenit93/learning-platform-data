# Lý do xin ngoại lệ

## 1. Lý do xin ngoại lệ là gì?

Trong quản trị rủi ro an toàn thông tin, **ngoại lệ rủi ro (risk exception)** là sự chấp thuận có giới hạn để một hoạt động, hệ thống, tài sản hoặc đơn vị tạm thời không đáp ứng một yêu cầu kiểm soát hay chính sách đã ban hành. Việc xin ngoại lệ cần nêu rõ lý do vì sao tổ chức chưa thể hoặc không thể đáp ứng yêu cầu trong phạm vi đề xuất, lợi ích cần bảo vệ, rủi ro phát sinh và cách quản lý rủi ro trong thời gian ngoại lệ có hiệu lực.

Lý do xin ngoại lệ là phần giải trình căn cứ cho yêu cầu đó. Nó phải giúp người có thẩm quyền trả lời được: vì sao cần ngoại lệ, vì sao các phương án tuân thủ khác chưa khả thi, điều gì xảy ra nếu không chấp thuận, rủi ro nào được tạo ra hoặc duy trì, và vì sao thời hạn cùng biện pháp bù trừ được đề xuất là hợp lý.

Ví dụ, một hệ thống cũ đang điều khiển thiết bị sản xuất không thể nâng cấp ngay lên phiên bản hỗ trợ MFA do phần mềm điều khiển không tương thích và việc thay thế cần dừng dây chuyền trong kỳ sản xuất cao điểm. Đơn vị vận hành có thể xin ngoại lệ có thời hạn, kèm bằng chứng tương thích, phương án giới hạn truy cập qua máy chủ trung gian, giám sát phiên, người chịu trách nhiệm và kế hoạch nâng cấp. Lý do này có thể được xem xét vì có ràng buộc kỹ thuật và vận hành cụ thể, có phương án giảm thiểu và có lộ trình kết thúc.

Một câu như “việc triển khai MFA bất tiện” hoặc “đơn vị chưa có ngân sách” chưa đủ để chứng minh ngoại lệ là cần thiết. Người đề nghị phải đưa ra dữ kiện, đánh giá lựa chọn thay thế và chỉ rõ phần rủi ro cần người có thẩm quyền chấp nhận.

Trong module **SECURITY_GOVERNANCE_RISK**, việc xây dựng lý do xin ngoại lệ gắn với khẩu vị rủi ro, trách nhiệm quản trị, kế hoạch treatment và bằng chứng phục vụ quyết định, kiểm toán. Ngoại lệ phải có phạm vi rõ, người chịu trách nhiệm, điều kiện kiểm soát, thời hạn và cơ chế rà soát.

## 2. Phân biệt ngoại lệ với các quyết định liên quan

Các khái niệm sau thường xuất hiện cùng nhau nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk exception | Cho phép sai lệch có giới hạn so với yêu cầu kiểm soát hoặc chính sách nội bộ theo thẩm quyền | Tạm thời dùng quy trình xác thực bù trừ cho một hệ thống cũ |
| Risk acceptance | Người có thẩm quyền đồng ý duy trì phần rủi ro còn lại sau khi đã hiểu căn cứ và hậu quả | Chấp nhận mức rủi ro còn lại của dịch vụ sau khi triển khai kiểm soát |
| Policy waiver | Miễn áp dụng một điều khoản chính sách theo cơ chế được quy định | Cho phép một nhóm áp dụng quy trình khác trong thời hạn cụ thể |
| Control deviation | Việc triển khai hoặc vận hành kiểm soát khác với thiết kế chuẩn | Một log nguồn chưa được gửi vào SIEM trong thời gian chuyển đổi |
| Compensating control | Biện pháp bù trừ được dùng để giảm rủi ro khi kiểm soát chính chưa thể áp dụng đầy đủ | Giới hạn truy cập qua jump server, ghi hình phiên và rà soát thủ công |
| Non-compliance | Không đáp ứng yêu cầu pháp lý, hợp đồng, quy định hoặc chính sách áp dụng | Không thực hiện nghĩa vụ thông báo theo thời hạn bắt buộc |

Một ngoại lệ thường đi cùng quyết định chấp nhận rủi ro, nhưng hai việc không hoàn toàn giống nhau. Ngoại lệ xác định yêu cầu nào được phép sai lệch, trong phạm vi và thời gian nào; chấp nhận rủi ro xác định ai đồng ý giữ lại rủi ro và theo điều kiện gì.

Quyết định nội bộ không thể miễn trừ nghĩa vụ pháp lý, quy định bắt buộc hoặc cam kết hợp đồng mà tổ chức không có quyền thay đổi. Nếu yêu cầu là bắt buộc, cần tìm phương án đáp ứng hoặc xin hướng dẫn pháp lý phù hợp; không được dùng biểu mẫu ngoại lệ để hợp thức hóa việc vi phạm.

## 3. Khi nào có thể cần xin ngoại lệ?

Ngoại lệ có thể cần xem xét khi tổ chức có lý do chính đáng và có thể chứng minh rằng yêu cầu chuẩn chưa thể đáp ứng trong một phạm vi xác định. Một số nhóm lý do thường gặp:

### 3.1. Ràng buộc kỹ thuật hoặc tương thích

Hệ thống cũ, thiết bị chuyên dụng hoặc ứng dụng của nhà cung cấp có thể không hỗ trợ cơ chế kiểm soát mới. Việc thay đổi ngay có thể làm hỏng chức năng, mất hỗ trợ hoặc gây gián đoạn không thể chấp nhận.

Lý do cần nêu phiên bản, cấu hình, kết quả kiểm thử, giới hạn của nhà cung cấp, phương án nâng cấp và thời gian dự kiến. Cần xem xét liệu có thể đặt một lớp kiểm soát trung gian thay vì miễn toàn bộ yêu cầu.

### 3.2. Tính liên tục của hoạt động hoặc dịch vụ thiết yếu

Việc áp dụng kiểm soát ngay lập tức có thể yêu cầu dừng hệ thống, thay đổi lịch vận hành hoặc gián đoạn dịch vụ thiết yếu. Ví dụ, một thay đổi xác thực có thể làm gián đoạn dây chuyền sản xuất hoặc quy trình xử lý giao dịch trong kỳ cao điểm.

Lý do cần mô tả tác động nếu dừng hoạt động, cửa sổ thay đổi an toàn, phương án duy trì dịch vụ và thời điểm có thể đáp ứng đầy đủ. “Dịch vụ quan trọng” phải được chứng minh bằng mức độ trọng yếu, cam kết dịch vụ và kế hoạch liên tục kinh doanh.

### 3.3. Thời gian chuyển đổi hoặc phụ thuộc dự án

Tổ chức có thể đang di chuyển nền tảng, thay nhà cung cấp hoặc triển khai kiến trúc mới. Trong giai đoạn chuyển tiếp, một số yêu cầu có thể chưa được đáp ứng đầy đủ ở môi trường cũ.

Lý do phải chỉ rõ mốc dự án, phụ thuộc, kế hoạch đóng hệ thống cũ và các biện pháp áp dụng trong giai đoạn chuyển tiếp. Ngoại lệ cần hết hiệu lực khi mốc chuyển đổi đạt được hoặc khi điều kiện giả định không còn đúng.

### 3.4. Thiếu năng lực hoặc nguồn lực trong thời hạn ngắn

Tổ chức có thể thiếu nhân sự chuyên môn, thời gian triển khai hoặc ngân sách đã được phê duyệt. Đây là dữ kiện cần cân nhắc, nhưng không tự động là lý do đủ mạnh.

Đơn vị đề nghị cần trình bày các phương án đã xem xét như triển khai theo giai đoạn, thuê hỗ trợ, dùng dịch vụ thay thế, giảm phạm vi hoặc ưu tiên tài sản trọng yếu. Nếu chỉ nêu thiếu ngân sách mà không có phương án và lộ trình, người phê duyệt khó xác định đây là ràng buộc thực tế hay trì hoãn quản trị.

### 3.5. Yêu cầu nghiệp vụ đặc thù

Một quy trình có thể có đặc điểm khác với mô hình kiểm soát tiêu chuẩn, chẳng hạn thiết bị y tế chuyên dụng, môi trường nghiên cứu cô lập hoặc quy trình phản ứng khẩn cấp. Đơn vị cần chứng minh yêu cầu đặc thù, đối tượng chịu ảnh hưởng và cách kiểm soát thay thế vẫn bảo vệ mục tiêu.

### 3.6. Sự cố hoặc tình huống khẩn cấp

Trong ứng phó sự cố, tổ chức có thể cần tạm thời mở quyền truy cập, cô lập một kiểm soát hoặc sử dụng tài khoản khẩn cấp để khôi phục dịch vụ. Đây là trường hợp cần quy trình khẩn cấp riêng, giới hạn thời gian, ghi log đầy đủ và rà soát sau sự kiện.

Không nên dùng quy trình ngoại lệ thông thường để trì hoãn xử lý sự cố đang diễn ra. Khi đã ổn định tình hình, cần đánh giá lại quyền tạm thời, thu hồi quyền không còn cần thiết và lưu hồ sơ hậu kiểm.

### 3.7. Phụ thuộc bên thứ ba

Nhà cung cấp có thể chưa hỗ trợ một yêu cầu kiểm soát hoặc đang trong lộ trình nâng cấp. Lý do cần có xác nhận của nhà cung cấp, điều khoản hợp đồng, mức độ phụ thuộc, phương án bù trừ và lựa chọn thay thế.

Việc nhà cung cấp từ chối thay đổi không làm mất trách nhiệm quản lý rủi ro của tổ chức. Cần xem xét giới hạn dữ liệu chia sẻ, kết nối, quyền truy cập, giám sát và điều kiện chấm dứt hoặc thay thế dịch vụ.

## 4. Tiêu chí của một lý do xin ngoại lệ thuyết phục

Một lý do tốt cần có các thành phần sau:

1. **Yêu cầu cụ thể:** nêu chính sách, điều khoản hoặc control mà đơn vị muốn xin ngoại lệ; không dùng mô tả chung chung như “xin miễn bảo mật”.
2. **Phạm vi chính xác:** chỉ rõ hệ thống, tài sản, dữ liệu, người dùng, địa điểm, môi trường và quy trình liên quan.
3. **Ràng buộc có thể kiểm chứng:** mô tả điều gì khiến yêu cầu chưa thể đáp ứng và cung cấp bằng chứng.
4. **Tính cần thiết:** giải thích vì sao cần ngoại lệ để duy trì mục tiêu nghiệp vụ hoặc tránh tác động cụ thể.
5. **Phân tích phương án thay thế:** nêu những phương án đã xem xét và lý do chúng chưa khả thi hoặc chưa đủ.
6. **Tác động nếu không chấp thuận:** trình bày hậu quả thực tế của việc dừng, thay đổi hoặc trì hoãn hoạt động.
7. **Rủi ro phát sinh:** mô tả khả năng, tác động, bên chịu ảnh hưởng và phần rủi ro tăng thêm do sai lệch.
8. **Biện pháp bù trừ:** nêu kiểm soát bổ sung, mức bao phủ và cách xác minh.
9. **Thời hạn và lộ trình kết thúc:** xác định ngày hết hiệu lực, mốc khắc phục và điều kiện đóng ngoại lệ.
10. **Trách nhiệm và phê duyệt:** xác định người đề nghị, risk owner, control owner và cấp có thẩm quyền.

Lý do xin ngoại lệ không cần dài nếu dữ kiện đã rõ. Tuy nhiên, nó phải đủ cụ thể để người không trực tiếp vận hành hệ thống có thể hiểu quyết định và đánh giá liệu phạm vi đề nghị có tương xứng với lợi ích hay không.

## 5. Cấu trúc trình bày lý do

Có thể sử dụng cấu trúc sau:

> Do **[ràng buộc hoặc điều kiện cụ thể]** đang tồn tại tại **[hệ thống/phạm vi]**, đơn vị chưa thể đáp ứng **[yêu cầu kiểm soát]** trước **[thời điểm]**. Việc thực hiện ngay có thể dẫn đến **[tác động có căn cứ]**. Đơn vị đã xem xét **[các phương án thay thế]**, nhưng **[lý do chưa khả thi]**. Vì vậy, đơn vị đề nghị ngoại lệ trong phạm vi **[đối tượng và giới hạn]** đến **[ngày hết hạn]**, áp dụng **[biện pháp bù trừ]**, với **[người chịu trách nhiệm]** và lộ trình **[khắc phục/đáp ứng đầy đủ]**.

Sau phần tóm tắt, cần bổ sung dữ liệu và bằng chứng. Mẫu câu chỉ là khung trình bày; không được điền giả định chưa xác minh như thể đó là sự thật.

### 5.1. Ví dụ về cách viết chưa đạt và cách cải thiện

| Cách viết chưa đạt | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| “Không đủ ngân sách để triển khai MFA.” | Không có phạm vi, dữ liệu, phương án hoặc thời hạn | “Ứng dụng điều khiển phiên bản X chưa hỗ trợ MFA theo xác nhận của nhà cung cấp. Nâng cấp cần thay thiết bị gateway và dự kiến hoàn thành trong cửa sổ bảo trì tháng 3. Đơn vị đề nghị ngoại lệ cho 6 tài khoản kỹ thuật đến ngày cụ thể, giới hạn truy cập qua jump server, phê duyệt từng phiên và lưu log.” |
| “Hệ thống cũ không thể thay đổi.” | Khẳng định tuyệt đối nhưng thiếu kiểm chứng | “Kiểm thử tại môi trường thử nghiệm cho thấy bật xác thực mới làm lỗi kết nối giữa bộ điều khiển và phần mềm phiên bản Y. Báo cáo kiểm thử và xác nhận nhà cung cấp được đính kèm; phương án nâng cấp đang được lập kế hoạch.” |
| “Cần ngoại lệ vì công việc gấp.” | Không cho biết sự kiện, thời gian hay tác động | “Để khôi phục dịch vụ sau sự cố, nhóm cần quyền quản trị khẩn cấp trong tối đa 4 giờ. Quyền được cấp theo ticket, ghi log phiên, thông báo cho người trực và thu hồi tự động khi hết thời hạn.” |

## 6. Phân tích phương án thay thế trước khi xin ngoại lệ

Đơn vị đề nghị cần chứng minh đã cân nhắc các cách đáp ứng yêu cầu. Có thể xem xét:

- Triển khai đầy đủ control theo thiết kế chuẩn.
- Triển khai theo giai đoạn, ưu tiên tài sản và tài khoản trọng yếu.
- Thay đổi quy trình hoặc cấu hình để đáp ứng yêu cầu mà không cần đầu tư lớn.
- Sử dụng control bù trừ có mức bảo vệ tương đương hoặc phù hợp với rủi ro.
- Thu hẹp phạm vi hoạt động, dữ liệu hoặc người dùng cần ngoại lệ.
- Thay thế hệ thống, nhà cung cấp hoặc công nghệ.
- Dừng hoạt động tạo rủi ro nếu không có phương án an toàn chấp nhận được.

Với mỗi phương án, ghi chi phí, thời gian, tác động vận hành, mức giảm rủi ro và lý do lựa chọn hoặc loại bỏ. Nếu phương án thay thế có thể đáp ứng yêu cầu trong thời hạn hợp lý, cần cân nhắc phương án đó trước khi xin miễn trừ.

### 6.1. Phân biệt không khả thi với không thuận tiện

Không khả thi thường có bằng chứng về giới hạn kỹ thuật, hợp đồng, an toàn vận hành hoặc phụ thuộc không thể thay đổi ngay. Không thuận tiện thường liên quan đến thêm thao tác, thay đổi thói quen, thời gian đào tạo hoặc chi phí thông thường. Sự bất tiện có thể cần quản lý thay đổi, hỗ trợ người dùng hoặc triển khai theo giai đoạn; không nên mặc định rằng nó đủ để xin ngoại lệ.

Chi phí cao có thể là yếu tố hợp lệ khi được định lượng và so sánh với mức rủi ro, nhưng không tự động quyết định. Cần xem xét mức độ trọng yếu, hậu quả, nghĩa vụ và lựa chọn đầu tư theo ưu tiên.

## 7. Đánh giá rủi ro do ngoại lệ tạo ra

Ngoại lệ có thể làm giảm hiệu lực của một hoặc nhiều control, do đó cần đánh giá rủi ro trong chính phạm vi ngoại lệ. Việc đánh giá nên làm rõ:

- Tài sản, dữ liệu, dịch vụ và mục tiêu có thể bị ảnh hưởng.
- Nguyên nhân hoặc đường dẫn rủi ro xuất hiện khi yêu cầu không được đáp ứng.
- Khả năng xảy ra và tác động trong thời hạn ngoại lệ.
- Kiểm soát hiện có còn hoạt động và kiểm soát nào bị thiếu.
- Biện pháp bù trừ làm giảm phần rủi ro nào.
- Rủi ro còn lại sau khi áp dụng biện pháp bù trừ.
- Rủi ro có nằm trong khẩu vị và thẩm quyền chấp nhận hay không.

Không nên đánh giá ngoại lệ chỉ dựa trên lý do nghiệp vụ. Một lý do rất chính đáng vẫn có thể đi kèm rủi ro cao; khi đó cần biện pháp mạnh hơn, thu hẹp phạm vi, rút ngắn thời hạn hoặc từ chối ngoại lệ nếu không thể quản lý rủi ro.

## 8. Biện pháp bù trừ và điều kiện của ngoại lệ

Biện pháp bù trừ (compensating controls) là các biện pháp bổ sung nhằm giảm rủi ro khi control chuẩn chưa thể áp dụng. Chúng cần được lựa chọn theo kịch bản, phạm vi và nguyên nhân.

Ví dụ:

| Yêu cầu chưa đáp ứng | Biện pháp bù trừ có thể xem xét | Bằng chứng cần có |
|---|---|---|
| Chưa thể bật MFA trên ứng dụng cũ | Chỉ cho phép truy cập qua jump server có MFA; giới hạn nguồn và thiết bị; giám sát phiên | Cấu hình jump server, danh sách tài khoản, log phiên, kết quả kiểm tra truy cập |
| Chưa thể vá hệ thống trong kỳ vận hành | Cô lập mạng, tắt dịch vụ không cần thiết, lọc lưu lượng, giám sát dấu hiệu khai thác | Kết quả quét, quy tắc mạng, hồ sơ giám sát và lịch vá |
| Chưa thể tự động hóa rà soát quyền | Rà soát thủ công theo chu kỳ ngắn hơn, xác nhận của chủ sở hữu dữ liệu | Danh sách quyền, biên bản xác nhận, log thu hồi quyền |
| Nhà cung cấp chưa hỗ trợ log đầy đủ | Giới hạn chức năng và quyền, yêu cầu báo cáo định kỳ, giám sát kết nối từ phía tổ chức | Điều khoản dịch vụ, báo cáo nhà cung cấp, log tại cổng kết nối |

Biện pháp bù trừ phải có chủ sở hữu, tần suất, phạm vi, cách kiểm tra và thời hạn. Không nên liệt kê một công cụ mà không mô tả cấu hình và hoạt động cụ thể. Nếu biện pháp bù trừ không thể chứng minh hiệu lực, cần đánh giá mức rủi ro thận trọng hơn.

### 8.1. Điều kiện tối thiểu cần gắn với ngoại lệ

Một ngoại lệ được chấp thuận thường cần quy định:

1. Phạm vi tài sản, hệ thống, tài khoản, dữ liệu và môi trường được áp dụng.
2. Yêu cầu hoặc control được miễn, thay đổi hoặc trì hoãn.
3. Ngày bắt đầu và ngày hết hiệu lực.
4. Biện pháp bù trừ và tần suất kiểm tra.
5. Risk owner và control owner.
6. Lộ trình khắc phục và các mốc trung gian.
7. Ngưỡng hoặc sự kiện buộc phải thu hồi ngoại lệ.
8. Người phê duyệt và điều kiện chấp nhận rủi ro.

## 9. Ví dụ thực tế về lý do xin ngoại lệ

### 9.1. Hệ thống cũ chưa hỗ trợ MFA

**Bối cảnh:** Một hệ thống điều khiển sản xuất đang chạy phiên bản phần mềm cũ. Nhà cung cấp xác nhận phiên bản này chưa hỗ trợ MFA cho giao diện quản trị. Việc nâng cấp yêu cầu thay đổi bộ điều khiển và dừng dây chuyền trong một cửa sổ bảo trì đã được lập kế hoạch.

**Lý do đề nghị:** Đơn vị vận hành chưa thể bật MFA trực tiếp trên hệ thống trước cửa sổ bảo trì mà không tạo nguy cơ mất kết nối điều khiển. Đã xem xét nâng cấp nóng nhưng kiểm thử cho thấy không tương thích; thay thiết bị ngay sẽ làm gián đoạn sản xuất trong thời gian chưa có phương án chuyển đổi an toàn.

**Phạm vi và biện pháp:** Đề nghị ngoại lệ cho 4 tài khoản quản trị trong môi trường production đến ngày kết thúc cửa sổ nâng cấp. Mọi phiên phải đi qua jump server có MFA, được phê duyệt trước, giới hạn theo địa chỉ mạng, ghi log và rà soát sau phiên. Tài khoản không dùng phải bị khóa.

**Bằng chứng:** Xác nhận của nhà cung cấp, kết quả kiểm thử tương thích, danh sách tài khoản, sơ đồ kết nối, log jump server, ticket phê duyệt và kế hoạch nâng cấp.

**Điều kiện xem xét:** Ngoại lệ hết hiệu lực khi MFA được triển khai trực tiếp hoặc khi hệ thống thay đổi phiên bản. Nếu phát hiện đăng nhập ngoài jump server hoặc log bị gián đoạn, quyền truy cập phải được khóa và ngoại lệ được xem xét lại ngay.

### 9.2. Trì hoãn vá lỗi trong kỳ cao điểm

**Bối cảnh:** Một máy chủ xử lý giao dịch cần vá lỗi nhưng bản vá có thể làm thay đổi thư viện kết nối với thiết bị thanh toán. Kỳ cao điểm sắp diễn ra và nhà cung cấp chưa hoàn tất kiểm thử tương thích.

**Lý do đề nghị:** Đơn vị đề nghị trì hoãn triển khai bản vá trong một khoảng thời gian ngắn để hoàn thành kiểm thử và tránh gián đoạn giao dịch. Lý do cần kèm thông tin về mức độ nghiêm trọng của lỗ hổng, khả năng bị khai thác, mức độ phơi lộ và tác động nếu dịch vụ ngừng hoạt động.

**Biện pháp bù trừ:** Giới hạn truy cập quản trị, cô lập các dịch vụ không cần thiết, tăng giám sát, áp dụng quy tắc lọc phù hợp và chuẩn bị phương án rollback. Nếu lỗ hổng đang bị khai thác hoặc có thể gây hậu quả nghiêm trọng, tổ chức cần ưu tiên vá hoặc cô lập ngay thay vì chỉ dựa vào lý do cao điểm.

### 9.3. Nhà cung cấp chưa hỗ trợ một yêu cầu ghi log

**Bối cảnh:** Một dịch vụ SaaS quan trọng chưa cung cấp log chi tiết cho một số thao tác quản trị. Hợp đồng hiện tại còn hiệu lực 8 tháng và nhà cung cấp xác nhận tính năng log mở rộng nằm trong lộ trình sản phẩm.

**Lý do đề nghị:** Tổ chức chưa thể nhận log chi tiết từ nền tảng trong thời hạn hiện tại vì giới hạn chức năng của gói dịch vụ. Việc chuyển nhà cung cấp ngay có thể làm gián đoạn quy trình và phát sinh chi phí di chuyển dữ liệu.

**Biện pháp và giới hạn:** Giảm quyền quản trị, yêu cầu nhà cung cấp gửi báo cáo hoạt động định kỳ, giám sát đăng nhập tại cổng SSO, ghi log các thao tác có thể quan sát từ phía tổ chức và đặt lịch đánh giá lại hợp đồng. Cần ghi rõ những hoạt động vẫn không thể quan sát để lãnh đạo hiểu giới hạn phát hiện.

## 10. Lý do không đủ điều kiện hoặc cần từ chối

Không phải mọi yêu cầu đều nên được chấp thuận. Một số dấu hiệu cho thấy lý do chưa đủ cơ sở:

- Chỉ nêu bất tiện hoặc thiếu thời gian mà không có phân tích tác động.
- Không chỉ rõ yêu cầu nào cần ngoại lệ và phạm vi áp dụng.
- Không có bằng chứng cho ràng buộc kỹ thuật hoặc hợp đồng được viện dẫn.
- Không xem xét phương án thay thế hoặc biện pháp bù trừ.
- Đề nghị miễn trừ vô thời hạn hoặc không có kế hoạch kết thúc.
- Không xác định risk owner, control owner hoặc người có thẩm quyền.
- Rủi ro vượt khẩu vị nhưng không có phương án giảm thiểu hoặc chuyển cấp.
- Yêu cầu ngoại lệ nhằm bỏ qua nghĩa vụ pháp lý hoặc điều khoản bắt buộc không thể miễn trừ.
- Có xung đột lợi ích hoặc người đề nghị tự phê duyệt yêu cầu của mình trái với cơ chế phân quyền.

Người thẩm định có thể yêu cầu bổ sung thông tin, thu hẹp phạm vi, giảm thời hạn, bổ sung kiểm soát hoặc từ chối. Quyết định cần ghi rõ căn cứ và hành động tiếp theo để đơn vị đề nghị biết cách xử lý.

## 11. Quy trình xem xét và phê duyệt ngoại lệ

Quy trình có thể triển khai theo các bước sau:

### Bước 1. Xác định yêu cầu và chủ thể đề nghị

Đơn vị nêu chính sách hoặc control cần ngoại lệ, tài sản, phạm vi, thời hạn và người chịu trách nhiệm. Kiểm tra xem yêu cầu có thuộc thẩm quyền ngoại lệ nội bộ hay là nghĩa vụ bắt buộc.

### Bước 2. Viết lý do và thu thập bằng chứng

Trình bày ràng buộc, tính cần thiết, tác động nếu không được chấp thuận, các phương án đã xem xét và bằng chứng hỗ trợ. Ghi rõ giả định hoặc thông tin chưa xác minh.

### Bước 3. Đánh giá rủi ro

Risk owner và nhóm an toàn thông tin đánh giá khả năng, tác động, mức rủi ro hiện tại và rủi ro phát sinh từ ngoại lệ. Xác định mức vượt khẩu vị và các bên chịu ảnh hưởng.

### Bước 4. Xác định biện pháp bù trừ và thời hạn

Chọn kiểm soát bổ sung, người vận hành, tần suất, bằng chứng và ngày hết hiệu lực. Lập kế hoạch khắc phục để đáp ứng yêu cầu đầy đủ.

### Bước 5. Thẩm định độc lập và kiểm tra thẩm quyền

Bộ phận quản trị rủi ro, an toàn thông tin, pháp chế hoặc tuân thủ xem xét theo chức năng. Xác định người phê duyệt phù hợp với mức rủi ro và cơ chế phân quyền.

### Bước 6. Quyết định

Người có thẩm quyền có thể chấp thuận, chấp thuận có điều kiện, yêu cầu sửa đổi, yêu cầu bổ sung bằng chứng hoặc từ chối. Quyết định cần được ghi nhận và thông báo cho các bên liên quan qua quy trình nội bộ.

### Bước 7. Theo dõi và rà soát

Control owner vận hành biện pháp bù trừ; risk owner theo dõi KRI, điều kiện và tiến độ khắc phục. Rà soát trước ngày hết hạn hoặc ngay khi xuất hiện sự kiện kích hoạt.

### Bước 8. Đóng hoặc gia hạn

Khi yêu cầu chuẩn đã được đáp ứng, xác minh bằng chứng và đóng ngoại lệ. Nếu cần gia hạn, phải đánh giá lại lý do, rủi ro, biện pháp và thẩm quyền; không tự động gia hạn chỉ vì chưa hoàn thành kế hoạch.

```mermaid
flowchart TD
    A[Đơn vị xác định yêu cầu cần ngoại lệ] --> B[Viết lý do và thu thập bằng chứng]
    B --> C[Đánh giá rủi ro và nghĩa vụ]
    C --> D[Đề xuất biện pháp bù trừ, thời hạn]
    D --> E[Thẩm định và kiểm tra thẩm quyền]
    E --> F{Quyết định}
    F -- Chấp thuận có điều kiện --> G[Theo dõi ngoại lệ và kế hoạch khắc phục]
    F -- Bổ sung thông tin --> B
    F -- Từ chối --> H[Thực hiện yêu cầu chuẩn hoặc phương án khác]
    G --> I{Đã đáp ứng yêu cầu?}
    I -- Có --> J[Xác minh và đóng ngoại lệ]
    I -- Chưa --> K{Còn cần ngoại lệ?}
    K -- Có --> C
    K -- Không --> J
```

## 12. Vai trò và trách nhiệm

- **Người đề nghị:** mô tả nhu cầu, phạm vi, lý do, phương án thay thế và cung cấp bằng chứng trung thực.
- **Risk owner:** chịu trách nhiệm về đánh giá rủi ro, biện pháp quản lý và theo dõi điều kiện ngoại lệ.
- **Control owner:** xác nhận trạng thái kiểm soát hiện tại, vận hành biện pháp bù trừ và cung cấp bằng chứng.
- **Nhóm an toàn thông tin:** đánh giá tác động kỹ thuật, điểm yếu, khả năng khai thác và tính phù hợp của biện pháp bù trừ.
- **Bộ phận quản trị rủi ro:** kiểm tra phương pháp, khẩu vị, mức độ vượt ngưỡng và hồ sơ quyết định.
- **Pháp chế hoặc tuân thủ:** xác định nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc có liên quan.
- **Người phê duyệt:** quyết định trong phạm vi thẩm quyền và hiểu rõ phần rủi ro còn lại.
- **Kiểm toán nội bộ:** đánh giá độc lập quy trình và dấu vết quyết định theo phạm vi được giao.

Người đề nghị không nên tự phê duyệt ngoại lệ của mình nếu điều đó trái với cơ chế phân quyền. Người phê duyệt cần có đủ thẩm quyền đối với mức rủi ro, tài sản và tác động được nêu.

## 13. Theo dõi, gia hạn và thu hồi ngoại lệ

Ngoại lệ cần được quản lý trong suốt thời gian hiệu lực. Các trường hợp kích hoạt rà soát sớm gồm:

- Phạm vi tài sản, dữ liệu, người dùng hoặc quyền truy cập thay đổi.
- Xuất hiện sự cố, dấu hiệu khai thác hoặc cảnh báo mới.
- Biện pháp bù trừ mất hiệu lực hoặc không được vận hành.
- Mức rủi ro vượt ngưỡng hoặc khẩu vị đã phê duyệt.
- Dự án khắc phục chậm tiến độ hoặc giả định ban đầu không còn đúng.
- Nhà cung cấp thay đổi dịch vụ, hợp đồng hoặc tình trạng hỗ trợ.
- Yêu cầu pháp lý, hợp đồng hoặc chính sách được cập nhật.

Gia hạn phải có lý do mới hoặc cập nhật căn cứ, đánh giá lại rủi ro và xác nhận rằng các biện pháp bù trừ vẫn phù hợp. Cần ghi người phê duyệt, ngày hết hạn mới và kế hoạch kết thúc cụ thể.

Thu hồi ngoại lệ có thể cần thiết khi điều kiện chấp thuận bị vi phạm, kiểm soát bù trừ không còn hoạt động, rủi ro tăng vượt ngưỡng hoặc xuất hiện yêu cầu bắt buộc. Khi thu hồi, đơn vị phải thực hiện yêu cầu chuẩn, cô lập hoạt động hoặc áp dụng phương án đã được phê duyệt.

## 14. Mẫu hồ sơ xin ngoại lệ

Mẫu dưới đây minh họa cách ghi một yêu cầu. Thông tin, ngày và trạng thái cần được thay bằng dữ liệu thực tế; ví dụ không phải quyết định đã được phê duyệt.

```yaml
exception_id: EXC-EXAMPLE-01
title: Ngoại lệ MFA trực tiếp cho hệ thống điều khiển cũ
requester: Đơn vị vận hành sản xuất
risk_id: RSK-OT-ACCESS-01
policy_or_control:
  reference: Yêu cầu xác thực đa yếu tố cho truy cập quản trị
  requirement: MFA cho mọi tài khoản quản trị truy cập hệ thống trọng yếu
scope:
  systems:
    - Hệ thống điều khiển sản xuất phiên bản cũ
  accounts:
    - 4 tài khoản kỹ thuật được liệt kê trong phụ lục kiểm soát
  environment: Production
reason_category: Technical compatibility and operational continuity
reason_summary: >-
  Phiên bản hiện tại chưa hỗ trợ MFA trực tiếp theo xác nhận của nhà cung cấp.
  Kiểm thử cho thấy thay đổi xác thực có thể làm gián đoạn kết nối điều khiển.
  Nâng cấp cần cửa sổ bảo trì đã được phê duyệt.
evidence:
  - Xác nhận giới hạn tương thích của nhà cung cấp
  - Báo cáo kiểm thử trong môi trường thử nghiệm
  - Kế hoạch nâng cấp và cửa sổ bảo trì
alternatives_considered:
  - Nâng cấp ngay: Chưa khả thi do chưa hoàn tất kiểm thử và chuẩn bị chuyển đổi
  - Thay hệ thống: Cần dự án thay thế dài hạn
  - Jump server có MFA: Có thể triển khai làm biện pháp bù trừ
impact_if_rejected: Có nguy cơ gián đoạn dây chuyền nếu thay đổi xác thực không tương thích
risk_assessment:
  likelihood: Cần đánh giá theo bằng chứng và thang đo nội bộ
  impact: Cần đánh giá theo mức trọng yếu của dây chuyền
  residual_risk: Chờ thẩm định
compensating_controls:
  - Truy cập chỉ qua jump server có MFA
  - Phê duyệt từng phiên và giới hạn nguồn kết nối
  - Ghi log và rà soát sau phiên
  - Khóa tài khoản không sử dụng
risk_owner: Chủ sở hữu hệ thống sản xuất
control_owner: Nhóm quản trị truy cập đặc quyền
requested_start: 2026-12-10
requested_expiry: 2027-03-31
remediation_plan:
  action: Nâng cấp hệ thống và triển khai MFA trực tiếp
  milestone: Hoàn thành kiểm thử tương thích trước cửa sổ bảo trì
  owner: Chủ sở hữu hệ thống và nhà cung cấp
approval:
  status: Pending
  approver: Cấp có thẩm quyền theo ma trận phân quyền
  decision_date: null
review_triggers:
  - Phát hiện truy cập ngoài jump server
  - Log phiên bị gián đoạn
  - Thay đổi mức độ trọng yếu hoặc phạm vi hệ thống
```

Hồ sơ chính thức cần liên kết đến bằng chứng lưu trong kho được kiểm soát, không nhúng mật khẩu, khóa bí mật hoặc thông tin nhạy cảm không cần thiết vào biểu mẫu. Ngày hết hạn phải phù hợp với lộ trình khắc phục và được người phê duyệt xác nhận.

## 15. Bằng chứng phục vụ kiểm toán

Để chứng minh ngoại lệ được quản lý đúng, tổ chức cần lưu:

- Yêu cầu ngoại lệ và lý do do đơn vị đề nghị cung cấp.
- Chính sách, control hoặc điều khoản được đề nghị sai lệch.
- Phạm vi tài sản, dữ liệu, hệ thống và người dùng.
- Bằng chứng cho ràng buộc kỹ thuật, nghiệp vụ, hợp đồng hoặc thời gian.
- Phân tích phương án thay thế và tác động nếu không chấp thuận.
- Đánh giá rủi ro, khẩu vị và rủi ro còn lại.
- Biện pháp bù trừ, owner, tần suất và kết quả kiểm tra.
- Quyết định, người phê duyệt, ngày, điều kiện và thời hạn.
- Hồ sơ theo dõi, cảnh báo, gia hạn, thay đổi hoặc thu hồi.
- Bằng chứng hoàn thành khắc phục và đóng ngoại lệ.

Mỗi hồ sơ nên có mã định danh, phiên bản, ngày cập nhật và lịch sử quyết định. Cần kiểm soát quyền truy cập và thời hạn lưu giữ theo chính sách hồ sơ của tổ chức.

## 16. Sai lầm thường gặp khi giải trình lý do xin ngoại lệ

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ nêu thiếu ngân sách hoặc nhân lực | Không chứng minh tính cần thiết và mức độ ràng buộc | So sánh phương án, chi phí, thời gian và mức rủi ro |
| Không chỉ rõ control cần miễn | Người phê duyệt không biết phạm vi quyết định | Ghi điều khoản, control ID và yêu cầu cụ thể |
| Xin ngoại lệ cho cả hệ thống hoặc đơn vị | Phạm vi quá rộng, khó kiểm soát | Giới hạn tài sản, tài khoản, dữ liệu và môi trường |
| Không cung cấp bằng chứng | Lý do chỉ là nhận định chủ quan | Đính kèm kiểm thử, xác nhận nhà cung cấp, log hoặc kế hoạch |
| Không xem xét phương án thay thế | Bỏ qua cách đáp ứng yêu cầu với rủi ro thấp hơn | Ghi các phương án đã đánh giá và căn cứ loại bỏ |
| Không phân tích tác động nếu từ chối | Không thấy hệ quả của quyết định | Mô tả tác động nghiệp vụ, dịch vụ và nghĩa vụ |
| Không có biện pháp bù trừ | Rủi ro tăng mà không được quản lý | Xác định control bù trừ, owner và bằng chứng |
| Xin miễn trừ vô thời hạn | Ngoại lệ trở thành trạng thái thường trực | Đặt ngày hết hạn, mốc khắc phục và điều kiện đóng |
| Coi chấp thuận ngoại lệ là miễn trách nhiệm | Không ai theo dõi rủi ro còn lại | Giao risk owner và cơ chế rà soát |
| Dùng ngoại lệ để bỏ qua yêu cầu bắt buộc | Tạo rủi ro pháp lý và quản trị nghiêm trọng | Xác minh nghĩa vụ và tìm phương án tuân thủ |

## 17. Bài tập thực hành

Một đơn vị vận hành kho sử dụng hệ thống quản lý kho đã triển khai từ nhiều năm trước. Hệ thống chỉ hỗ trợ tài khoản dùng chung cho một chức năng kỹ thuật và chưa ghi nhận đầy đủ hoạt động theo từng cá nhân. Nhà cung cấp xác nhận cần thay đổi kiến trúc để hỗ trợ tài khoản riêng; dự án dự kiến kéo dài bốn tháng. Đơn vị đề nghị xin ngoại lệ cho phép tiếp tục dùng tài khoản chung trong thời gian chuyển đổi.

Hãy xây dựng phần lý do và hồ sơ đề nghị, trả lời các câu hỏi:

1. Yêu cầu kiểm soát nào chưa được đáp ứng và phạm vi tài khoản nào liên quan?
2. Bằng chứng nào chứng minh giới hạn kỹ thuật và thời gian chuyển đổi?
3. Điều gì xảy ra nếu không chấp thuận ngoại lệ ngay lúc này?
4. Những phương án thay thế nào có thể được xem xét?
5. Rủi ro nào phát sinh từ tài khoản dùng chung và ai chịu ảnh hưởng?
6. Biện pháp bù trừ nào có thể giảm rủi ro trong bốn tháng?
7. Ngày hết hạn, mốc khắc phục và điều kiện thu hồi ngoại lệ là gì?
8. Ai là risk owner, control owner và người phê duyệt phù hợp?

**Gợi ý phân tích:** Lý do cần nêu phiên bản hệ thống, xác nhận của nhà cung cấp và kết quả kiểm thử cho thấy chưa thể tạo tài khoản riêng ngay. Tác động nếu từ chối có thể là gián đoạn quy trình xuất nhập kho nếu thay đổi chưa được kiểm thử; cần chứng minh bằng kế hoạch vận hành. Phương án thay thế gồm nâng cấp sớm, dùng proxy hoặc gateway có danh tính cá nhân, cấp quyền theo ca, giới hạn thiết bị và ghi nhận ticket cho từng phiên. Biện pháp bù trừ có thể gồm chỉ cho phép đăng nhập từ máy trạm quản trị cố định, phê duyệt trước mỗi ca, ghi hình phiên, giám sát thao tác và đối soát hoạt động với người trực. Ngoại lệ cần giới hạn cho đúng tài khoản, môi trường và bốn tháng; đặt mốc kiểm thử, ngày hết hạn, người theo dõi và điều kiện thu hồi nếu log bị gián đoạn hoặc phát hiện lạm dụng. Nếu không có biện pháp đủ hiệu lực, người phê duyệt có thể yêu cầu thu hẹp hoạt động hoặc từ chối.

## 18. Checklist trước khi trình ngoại lệ

- [ ] Yêu cầu hoặc control cần ngoại lệ được nêu rõ.
- [ ] Phạm vi tài sản, hệ thống, dữ liệu, tài khoản và môi trường được giới hạn.
- [ ] Lý do mô tả ràng buộc và tính cần thiết bằng dữ kiện có thể kiểm chứng.
- [ ] Phương án thay thế đã được xem xét và giải thích.
- [ ] Tác động nếu không chấp thuận được mô tả.
- [ ] Rủi ro phát sinh và mức rủi ro còn lại được đánh giá.
- [ ] Nghĩa vụ pháp lý, hợp đồng và yêu cầu bắt buộc đã được kiểm tra.
- [ ] Biện pháp bù trừ có owner, phạm vi, tần suất và bằng chứng.
- [ ] Ngày hết hạn, mốc khắc phục và điều kiện đóng được xác định.
- [ ] Risk owner, control owner và người phê duyệt đúng thẩm quyền được ghi rõ.
- [ ] Cơ chế theo dõi, rà soát sớm, gia hạn và thu hồi được xác định.
- [ ] Hồ sơ và bằng chứng được lưu tại nơi có kiểm soát truy cập.

## 19. Kết luận

Lý do xin ngoại lệ phải giải thích được ràng buộc cụ thể, tính cần thiết, phương án đã cân nhắc, tác động nếu không chấp thuận và rủi ro phát sinh khi yêu cầu chưa được đáp ứng. Một yêu cầu có cơ sở cần giới hạn phạm vi và thời hạn, có biện pháp bù trừ, người chịu trách nhiệm, lộ trình khắc phục và bằng chứng có thể kiểm tra. Khi ngoại lệ được thẩm định đúng thẩm quyền, theo dõi trong thời gian hiệu lực và đóng sau khi yêu cầu chuẩn được đáp ứng, tổ chức có thể quản lý sai lệch có kiểm soát và giải trình quyết định trước lãnh đạo cũng như kiểm toán.
