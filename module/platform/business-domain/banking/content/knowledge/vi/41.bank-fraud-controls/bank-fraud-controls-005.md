# Liên hệ xác minh khách hàng và bằng chứng xác nhận ý định

Liên hệ xác minh khách hàng là bước ngân hàng chủ động dùng một kênh đáng tin cậy để kiểm tra người yêu cầu có đúng là khách hàng hoặc người đại diện được ủy quyền hay không, đồng thời xác nhận người đó thực sự muốn thực hiện hành động cụ thể đang chờ xử lý. Bước này đặc biệt quan trọng khi giao dịch có dấu hiệu bất thường, thay đổi thông tin nhận tiền, tăng hạn mức, khôi phục quyền truy cập, thêm người thụ hưởng hoặc chuyển khoản có giá trị/rủi ro cao.

Ngân hàng cần chứng minh được hai điều riêng biệt:

1. **Đúng người:** người đang xác nhận đã được xác thực theo quy trình phù hợp với hồ sơ và quyền hạn của khách hàng.
2. **Đúng ý định:** người đó hiểu và chủ động đồng ý với đúng giao dịch, số tiền, tài khoản nhận, thời điểm và hệ quả đang được yêu cầu.

Một người đăng nhập thành công hoặc trả lời đúng câu hỏi nhận dạng chưa có nghĩa là họ đồng ý chuyển tiền. Ngược lại, một câu trả lời “đồng ý” qua điện thoại chưa đủ nếu ngân hàng chưa xác thực người nghe. Bằng chứng phải liên kết được danh tính, thẩm quyền, nội dung đã đọc lại, phản hồi xác nhận và giao dịch cuối cùng.

## 1. Phạm vi nghiệp vụ và mục tiêu kiểm soát

Nghiệp vụ này áp dụng khi ngân hàng cần liên hệ khách hàng để xác minh ý định đối với giao dịch hoặc thay đổi có rủi ro gian lận. Các tình huống thường gặp:

- Chuyển tiền giá trị lớn, giao dịch khác biệt rõ so với hành vi trước đây hoặc chuyển đến người thụ hưởng mới.
- Thêm mới/sửa tài khoản người thụ hưởng, đặc biệt khi thông tin được gửi qua email hoặc cuộc gọi bất thường.
- Thay đổi số điện thoại, email, thiết bị tin cậy hoặc phương thức xác thực.
- Khôi phục mật khẩu, mở khóa ngân hàng số hoặc đăng ký lại thiết bị sau khi mất SIM/điện thoại.
- Tăng hạn mức chuyển tiền, thay đổi người duyệt hoặc ma trận phê duyệt doanh nghiệp.
- Thanh toán quốc tế, giao dịch theo yêu cầu khẩn cấp hoặc giao dịch có dấu hiệu bị hướng dẫn từ xa.
- Lệnh thanh toán lặp lại, lệnh được gửi lại sau timeout hoặc yêu cầu hủy/thu hồi ngay sau khi gửi.
- Thay đổi thông tin tài khoản nhận lương, tài khoản nhà cung cấp hoặc tài khoản hoàn tiền.

Mục tiêu là ngăn kẻ gian dùng tài khoản, thiết bị hoặc thông tin liên hệ bị chiếm đoạt để tạo ra giao dịch mà khách hàng không thực sự mong muốn; đồng thời giảm việc từ chối nhầm giao dịch hợp lệ. Quy trình phải cân bằng giữa bảo vệ khách hàng, thời gian xử lý, quyền riêng tư và nghĩa vụ thực hiện giao dịch.

## 2. Phân biệt xác minh danh tính, xác nhận ý định và phê duyệt

Ba quyết định này có quan hệ nhưng không thay thế cho nhau:

| Bước | Câu hỏi cần trả lời | Bằng chứng điển hình |
|---|---|---|
| Xác minh danh tính | Ai đang liên hệ hoặc phản hồi? | Đăng nhập và xác thực phù hợp, kiểm tra yếu tố nhận dạng, callback tới kênh đã đăng ký, xác thực tại quầy. |
| Xác nhận ý định | Người đó có chủ động muốn thực hiện đúng hành động này không? | Đọc lại thông tin giao dịch, phản hồi xác nhận rõ ràng, xác nhận trong kênh bảo mật. |
| Phê duyệt giao dịch | Người xác nhận có quyền cho phép hành động theo hồ sơ tài khoản không? | Chữ ký/người duyệt, ma trận phân quyền, hạn mức và quy tắc đồng phê duyệt. |

Ví dụ, kế toán trưởng của doanh nghiệp có thể được xác thực đúng danh tính nhưng không có quyền duyệt một khoản chuyển vượt hạn mức của mình. Giao dịch chỉ được thực hiện khi đủ người phê duyệt theo ủy quyền. Tương tự, một cá nhân có quyền sử dụng ngân hàng số có thể đăng nhập hợp lệ nhưng vẫn bị kẻ gian thao túng qua cuộc gọi giả danh; ngân hàng cần xác nhận ý định và dấu hiệu cưỡng ép trước khi giải phóng giao dịch.

## 3. Các kiểu gian lận cần kiểm soát qua liên hệ khách hàng

| Tình huống | Cách gian lận thường xuất hiện | Điều ngân hàng cần xác minh |
|---|---|---|
| Giả danh ngân hàng/cơ quan nhà nước | Kẻ gian gọi cho khách hàng, yêu cầu chuyển tiền tới “tài khoản an toàn” hoặc tiết lộ mã xác thực. | Khách hàng có tự khởi tạo giao dịch không; người nhận có đúng đối tác dự kiến; có ai đang hướng dẫn hoặc gây áp lực không. |
| Chiếm đoạt tài khoản | Kẻ gian lấy được mật khẩu, phiên đăng nhập hoặc quyền truy cập thiết bị. | Yêu cầu có phù hợp hành vi; thiết bị/kênh có vừa thay đổi; khách hàng có nhận biết giao dịch và người thụ hưởng không. |
| Chiếm đoạt SIM/số điện thoại | Tin nhắn hoặc cuộc gọi xác nhận bị chuyển hướng sang người khác. | Số điện thoại có vừa được thay SIM/chuyển mạng/đổi chủ; callback có thực sự tới người sở hữu hợp pháp không. |
| Giả mạo thay đổi tài khoản nhà cung cấp | Email hoặc cuộc gọi yêu cầu chuyển tiền sang tài khoản mới. | Thay đổi có được xác minh qua đầu mối đã lưu trước đó và người có quyền của doanh nghiệp không. |
| Giả mạo lãnh đạo/CEO fraud | Nhân viên bị thúc ép chuyển tiền khẩn cấp, giữ bí mật, bỏ qua quy trình. | Người yêu cầu có đúng thẩm quyền; có yêu cầu vượt ma trận duyệt hoặc tạo áp lực bất thường không. |
| Gian lận hỗ trợ từ xa | Khách hàng bị yêu cầu cài ứng dụng điều khiển hoặc chia sẻ màn hình. | Có người khác đang điều khiển thiết bị, nghe cuộc gọi hoặc hướng dẫn khách hàng trả lời hay không. |
| Giả giọng/deepfake | Giọng nói hoặc video giống người quen/lãnh đạo được dùng để yêu cầu chuyển tiền. | Cuộc gọi có đi từ kênh đã đăng ký; có cần xác nhận độc lập với người có thẩm quyền khác không. |
| Tài khoản trung gian/mule | Người thụ hưởng mới nhận tiền rồi chuyển tiếp nhanh hoặc có thông tin không phù hợp. | Lý do thanh toán, mối quan hệ với người nhận và tính nhất quán với hồ sơ giao dịch. |
| Gian lận hoàn tiền | Kẻ gian yêu cầu hoàn vào tài khoản khác với tài khoản nguồn hoặc thay đổi thông tin nhận. | Quyền nhận hoàn tiền, tài khoản hoàn theo giao dịch gốc và căn cứ thay đổi người nhận. |

Không kết luận gian lận chỉ dựa trên một dấu hiệu đơn lẻ như số tiền lớn, thiết bị mới hoặc khách hàng ít giao dịch. Cần kết hợp dữ liệu giao dịch, hồ sơ, lịch sử liên hệ, yếu tố rủi ro và phản hồi xác minh.

## 4. Khi nào cần chủ động liên hệ xác minh

Ngân hàng có thể kích hoạt liên hệ theo chính sách rủi ro, quy tắc sản phẩm, cảnh báo gian lận hoặc yêu cầu từ bộ phận kiểm soát. Ví dụ:

- Giao dịch vượt ngưỡng giá trị hoặc vượt xa mức giao dịch thông thường của khách hàng.
- Người thụ hưởng mới, vừa được thêm hoặc vừa thay đổi thông tin tài khoản.
- Giao dịch phát sinh ngay sau khi đổi số điện thoại, đổi thiết bị, đặt lại mật khẩu hoặc mở khóa.
- Nhiều giao dịch liên tiếp, chia nhỏ giá trị hoặc chuyển tiền tới nhiều người nhận mới trong thời gian ngắn.
- Khách hàng chuyển tiền sau cuộc gọi đáng ngờ, đăng nhập từ thiết bị lạ hoặc có dấu hiệu bị điều khiển từ xa.
- Lệnh chi doanh nghiệp khác thường về người nhận, thời điểm, đồng tiền, số tiền hoặc quy trình phê duyệt.
- Giao dịch bị gửi lại nhiều lần sau timeout, nhưng trạng thái của lệnh gốc chưa rõ.
- Khách hàng yêu cầu hủy giao dịch ngay sau khi được hướng dẫn bởi một bên thứ ba.
- Thông tin người nhận, mục đích giao dịch hoặc nội dung xác nhận không khớp hồ sơ.

Quy tắc kích hoạt nên có ngưỡng và lý do có thể giải thích. Bộ phận xử lý phải biết vì sao giao dịch được đưa vào xác minh: thay đổi hồ sơ, hành vi bất thường, cảnh báo thiết bị, người thụ hưởng rủi ro hay yêu cầu từ hệ thống kiểm soát.

## 5. Nguồn thông tin liên hệ đáng tin cậy

Kênh callback phải được lấy từ hồ sơ khách hàng đã được xác minh trước đó hoặc nguồn dữ liệu có độ tin cậy tương đương theo chính sách. Không dùng thông tin liên hệ vừa xuất hiện trong chính yêu cầu đang bị nghi ngờ làm căn cứ duy nhất để xác minh yêu cầu đó.

### 5.1. Nguồn có thể sử dụng

- Số điện thoại đã đăng ký và xác minh trong hồ sơ tài khoản trước sự kiện rủi ro.
- Kênh ngân hàng số đã đăng ký, có phiên xác thực và thiết bị tin cậy.
- Email đã được xác minh, nếu chính sách cho phép và email không phải yếu tố duy nhất cho giao dịch rủi ro cao.
- Đầu mối doanh nghiệp và người đại diện có trong hồ sơ ủy quyền còn hiệu lực.
- Địa chỉ/chi nhánh giao dịch và giấy tờ nhận dạng hợp lệ khi khách hàng đến trực tiếp.
- Số điện thoại dự phòng hoặc người liên hệ được khách hàng đăng ký trước, trong phạm vi được ủy quyền.

### 5.2. Nguồn không được coi là đáng tin cậy nếu đứng riêng

- Số điện thoại hoặc email được cung cấp trong chính cuộc gọi/tin nhắn yêu cầu chuyển tiền.
- Số điện thoại hiển thị trên caller ID mà không có xác thực độc lập.
- Địa chỉ email mới được thêm ngay trước giao dịch.
- Tài khoản mạng xã hội, ứng dụng nhắn tin cá nhân hoặc ảnh chụp màn hình không xác minh được.
- Số điện thoại của người tự xưng là nhân viên ngân hàng, công an, cơ quan thuế hoặc lãnh đạo doanh nghiệp.
- Thông tin do người đang yêu cầu giao dịch cung cấp nhưng chưa được đối chiếu với hồ sơ đã lưu.

Nếu hồ sơ liên hệ vừa thay đổi, cần xem xét mức rủi ro của thay đổi và áp dụng thời gian chờ/kiểm tra bổ sung theo chính sách. Không chuyển ngay kênh xác minh sang số mới chỉ vì số cũ không phản hồi.

## 6. Quy trình callback độc lập

Callback là ngân hàng chủ động gọi lại khách hàng qua số điện thoại đã đăng ký hoặc kênh tin cậy khác. Đây là một biện pháp xác minh, không phải bằng chứng duy nhất cho mọi giao dịch.

Quy trình tham khảo:

1. **Tạo sự kiện xác minh:** lưu mã giao dịch, lý do kích hoạt, mức rủi ro và thời điểm.
2. **Tạm giữ theo chính sách:** chưa gửi lệnh thanh toán hoặc chưa giải phóng thay đổi nhạy cảm trong khi xác minh.
3. **Chọn kênh liên hệ:** lấy thông tin từ hồ sơ tin cậy trước sự kiện; kiểm tra lịch sử thay đổi gần đây.
4. **Chủ động liên hệ:** ngân hàng gọi ra hoặc gửi yêu cầu xác nhận qua kênh bảo mật đã đăng ký.
5. **Xác minh người phản hồi:** dùng quy trình xác thực phù hợp; không tiết lộ thông tin giao dịch trước khi xác thực.
6. **Đọc lại nội dung:** nêu chính xác hành động, tài khoản nguồn, người nhận, số tiền, đồng tiền và thời điểm.
7. **Hỏi ý định rõ ràng:** khách hàng xác nhận, từ chối hoặc yêu cầu giải thích; không suy diễn im lặng là đồng ý.
8. **Kiểm tra thẩm quyền:** đối chiếu người xác nhận với quyền sử dụng/duyệt trên tài khoản.
9. **Ghi nhận bằng chứng:** lưu kênh, thời điểm, nội dung đã đọc, kết quả, mã nhân viên và mã sự kiện.
10. **Ra quyết định:** giải phóng, tiếp tục giữ, từ chối/hủy hoặc chuyển điều tra theo quy tắc.

Nếu khách hàng gọi vào tổng đài thay vì nhận callback, nhân viên phải xác thực cuộc gọi đến theo quy trình độc lập. Không tin caller ID là đủ để xác nhận người gọi.

## 7. Xác minh người trả lời cuộc gọi

Ngân hàng phải xác minh người trả lời trước khi tiết lộ thông tin giao dịch hoặc yêu cầu họ xác nhận. Phương pháp có thể gồm kết hợp các yếu tố:

- Thông tin nhận dạng đã có trong hồ sơ, không chỉ dựa vào một dữ kiện dễ đoán.
- Yếu tố xác thực trên kênh ngân hàng số đã đăng ký.
- Xác nhận tại ứng dụng bảo mật hoặc thiết bị tin cậy.
- Kiểm tra giấy tờ và chữ ký tại quầy.
- Đối chiếu quyền đại diện, giấy ủy quyền và danh sách người ký của doanh nghiệp.
- Cơ chế xác thực tăng cường được ngân hàng phê duyệt cho giao dịch rủi ro cao.

Không dùng một số thông tin cá nhân công khai hoặc dễ bị lộ làm yếu tố duy nhất. Câu hỏi về ngày sinh, địa chỉ, số giấy tờ hoặc số dư có thể bị lộ qua dữ liệu rò rỉ, mạng xã hội hoặc cuộc gọi giả danh.

Nhân viên ngân hàng không được yêu cầu khách hàng đọc mật khẩu, PIN, mã OTP, mã khôi phục, CVV hoặc toàn bộ thông tin xác thực bí mật. Nếu quy trình xác thực cần yếu tố bí mật, khách hàng phải nhập trực tiếp trong kênh bảo mật được ngân hàng kiểm soát; nhân viên không được nhìn, nghe, ghi lại hoặc lưu yếu tố đó.

## 8. Xác nhận ý định đối với giao dịch cụ thể

Sau khi xác thực người phản hồi, nhân viên cần đọc lại giao dịch đủ chi tiết để khách hàng nhận ra đúng yêu cầu. Không hỏi chung “Anh/chị có giao dịch không?” nếu khách hàng có nhiều lệnh đang chờ.

Thông tin nên đọc lại:

- Tên/mã tài khoản nguồn và loại tài khoản.
- Tên người thụ hưởng, ngân hàng nhận và số tài khoản/định danh nhận tiền ở mức cần thiết.
- Số tiền và đồng tiền.
- Ngày/giờ thực hiện hoặc ngày giá trị dự kiến.
- Nội dung/mục đích thanh toán.
- Phí hoặc quy đổi ngoại tệ nếu có.
- Lệnh là một lần hay định kỳ; có phải thanh toán một phần hay toàn bộ.
- Khả năng thu hồi sau khi quyết toán và cảnh báo cần thiết theo chính sách.

Ví dụ câu hỏi rõ ràng: “Anh/chị có chủ động yêu cầu chuyển 280.000.000 đồng từ tài khoản doanh nghiệp AC-01 tới Công ty B, tài khoản kết thúc bằng 4821, với nội dung thanh toán hóa đơn INV-2026-014, thực hiện hôm nay hay không?”

Nếu khách hàng chỉ trả lời “đồng ý” nhưng chưa rõ họ đang xác nhận giao dịch nào, nhân viên phải đọc lại hoặc gửi nội dung qua kênh bảo mật để khách hàng xác nhận đúng lệnh. Không gộp nhiều giao dịch vào một câu hỏi khiến khách hàng không biết mình đã đồng ý điều gì.

## 9. Bằng chứng xác nhận ý định

Bằng chứng phải cho phép người kiểm tra sau này tái dựng được: ai đã xác nhận, xác nhận qua kênh nào, xác nhận nội dung gì, vào lúc nào và bằng cách nào liên kết với giao dịch được thực hiện.

Một bản ghi bằng chứng nên có:

| Nhóm dữ liệu | Trường thông tin |
|---|---|
| Định danh sự kiện | Mã sự kiện xác minh, mã giao dịch/lệnh, mã khách hàng, mã tài khoản nguồn. |
| Lý do kích hoạt | Giao dịch giá trị cao, người thụ hưởng mới, thay đổi hồ sơ, thiết bị lạ hoặc cảnh báo gian lận. |
| Kênh liên hệ | Callback, ứng dụng bảo mật, tổng đài khách gọi vào, quầy hoặc đầu mối doanh nghiệp đã đăng ký. |
| Nguồn liên hệ | Hồ sơ/số liên hệ nào được sử dụng, ngày xác minh gần nhất, lịch sử thay đổi liên quan. |
| Thời gian | Thời điểm bắt đầu, kết thúc, số lần liên hệ và múi giờ. |
| Người xử lý | Mã nhân viên, đơn vị, vai trò và người kiểm soát nếu có. |
| Kết quả xác thực | Thành công/thất bại/không đủ dữ liệu; loại phương pháp đã dùng, không lưu bí mật xác thực. |
| Nội dung đọc lại | Người nhận, số tiền, đồng tiền, tài khoản nguồn, ngày giờ, mục đích và phí nếu có. |
| Phản hồi | Xác nhận, từ chối, không chắc chắn, yêu cầu giải thích hoặc không thể liên hệ. |
| Quyết định | Giải phóng, giữ, hủy, từ chối hoặc chuyển điều tra; lý do và người phê duyệt. |
| Liên kết giao dịch | Mã lệnh gốc, mã retry, mã thanh toán, trạng thái và ngày giá trị cuối cùng. |
| Tệp chứng cứ | Bản ghi cuộc gọi nếu được phép, log xác nhận trong ứng dụng, tài liệu tại quầy hoặc biên bản liên hệ. |

Không lưu OTP, PIN, mật khẩu, CVV hoặc bí mật xác thực trong ghi chú cuộc gọi. Nếu có ghi âm, phải thực hiện theo quy định về thông báo/đồng ý, mục đích, thời hạn lưu và quyền truy cập dữ liệu.

## 10. Phân biệt phản hồi xác nhận với sự đồng ý hợp lệ

Một phản hồi chỉ được coi là xác nhận ý định khi đáp ứng đồng thời:

- Người phản hồi đã được xác thực theo phương pháp phù hợp.
- Nội dung giao dịch được đọc lại rõ ràng và không mơ hồ.
- Người phản hồi có thẩm quyền ra lệnh hoặc phê duyệt.
- Phản hồi được đưa ra tự nguyện, không có dấu hiệu bị ép buộc hoặc bị người khác hướng dẫn.
- Bằng chứng được liên kết với đúng mã giao dịch và phiên bản nội dung đã đọc.
- Giao dịch vẫn đáp ứng hạn mức, điều kiện tài khoản và các kiểm soát khác.

Các phản hồi như “cứ làm như người kia nói”, “tôi không rõ nhưng họ bảo phải chuyển”, “tôi đang bị hướng dẫn qua màn hình” hoặc khách hàng không thể nhắc lại người nhận/mục đích là dấu hiệu cần làm rõ, không phải xác nhận chắc chắn.

Nếu người xác nhận yêu cầu thay đổi người nhận, số tiền hoặc nội dung, phải tạo chỉ thị mới hoặc phiên bản mới và thực hiện lại các bước phê duyệt cần thiết. Không sửa nội dung sau xác nhận rồi vẫn dùng bằng chứng cũ.

## 11. Thay đổi số điện thoại, email và thiết bị tin cậy

Thông tin liên hệ là nền tảng cho callback và cảnh báo. Thay đổi thông tin này ngay trước giao dịch rủi ro có thể là một phần của hành vi chiếm đoạt tài khoản.

Hồ sơ thay đổi nên ghi:

- Thông tin cũ và thông tin mới ở dạng được bảo vệ.
- Người yêu cầu và phương thức xác thực.
- Lý do thay đổi.
- Ngày giờ yêu cầu, ngày giờ phê duyệt và ngày hiệu lực.
- Kênh độc lập đã dùng để xác minh thay đổi.
- Cảnh báo gửi tới kênh cũ nếu có thể và phù hợp.
- Thời gian chờ áp dụng trước khi cho phép giao dịch nhạy cảm.
- Người phê duyệt ngoại lệ nếu cần bỏ qua thời gian chờ.

Không sử dụng số mới làm kênh callback duy nhất cho chính yêu cầu thay đổi số đó. Nếu số cũ mất quyền sử dụng, phải dùng phương thức thay thế có mức bảo đảm tương đương hoặc cao hơn, chẳng hạn xác minh trực tiếp tại quầy, giấy tờ/ủy quyền hợp lệ hoặc quy trình khôi phục đã được ngân hàng phê duyệt.

Thời gian chờ không phải biện pháp cố định cho mọi khách hàng; ngưỡng và thời lượng phải dựa trên rủi ro, sản phẩm và chính sách ngân hàng. Trong thời gian chờ, hệ thống cần quy định rõ chức năng nào vẫn sử dụng được và giao dịch nào bị hạn chế.

## 12. Kênh xác minh thay thế khi không thể callback

Khách hàng có thể không nghe máy, ở nước ngoài, mất điện thoại hoặc không sử dụng số đã đăng ký. Không được hạ chuẩn xác minh chỉ để xử lý nhanh.

Kênh thay thế có thể gồm:

- Xác nhận trong ứng dụng ngân hàng đã đăng ký trên thiết bị tin cậy, có nội dung giao dịch cụ thể.
- Khách hàng chủ động gọi vào số tổng đài chính thức được công bố trên kênh ngân hàng, sau đó xác thực theo quy trình.
- Giao dịch tại quầy với giấy tờ hợp lệ và chữ ký/ủy quyền phù hợp.
- Đầu mối doanh nghiệp khác có quyền đồng phê duyệt theo hồ sơ đã đăng ký.
- Phương thức xác thực bổ sung đã được ngân hàng phê duyệt và có thể kiểm toán.

Email, SMS hoặc cuộc gọi qua ứng dụng bên thứ ba không mặc nhiên tương đương với kênh bảo mật. Cần xem xét nguy cơ SIM swap, chiếm quyền email, thiết bị bị điều khiển và khả năng giả mạo.

## 13. Khách hàng không nghe máy hoặc không phản hồi

Không liên hệ được không có nghĩa khách hàng từ chối; cũng không có nghĩa khách hàng đồng ý. Hệ thống phải có kết quả riêng:

| Kết quả liên hệ | Ý nghĩa | Hành động |
|---|---|---|
| Verified and confirmed | Xác thực đúng người và ý định rõ ràng. | Tiếp tục kiểm tra các điều kiện còn lại; chỉ giải phóng khi đủ phê duyệt. |
| Verified and declined | Đúng người nhưng khách hàng từ chối. | Dừng/hủy giao dịch theo trạng thái; khóa xử lý lặp nếu có dấu hiệu bị chiếm đoạt. |
| Verified, unclear intent | Đúng người nhưng không xác nhận rõ giao dịch. | Tiếp tục giữ; giải thích và yêu cầu xác nhận lại hoặc chuyển kiểm soát gian lận. |
| Unable to reach | Không liên hệ được. | Giữ hoặc xử lý theo quy tắc hết hạn; không mặc định đồng ý. |
| Identity failed | Người trả lời không vượt qua xác thực. | Không tiết lộ dữ liệu; dừng xác minh và đánh giá nguy cơ. |
| Contact detail changed recently | Kênh liên hệ vừa thay đổi. | Dùng kênh độc lập khác hoặc tăng cấp kiểm soát. |
| Suspected coercion/social engineering | Có dấu hiệu bị ép buộc/hướng dẫn. | Dừng giải phóng, chuyển chuyên viên; hướng dẫn khách hàng liên hệ ngân hàng qua kênh chính thức. |

Số lần gọi lại, khoảng thời gian giữa các lần và thời điểm hết hạn xác minh phải được cấu hình theo sản phẩm/rủi ro. Không gọi liên tục gây quấy rối khách hàng; không bỏ qua xác minh vì đã hết giờ làm việc nếu giao dịch chưa đủ điều kiện.

## 14. Dấu hiệu khách hàng bị thao túng hoặc cưỡng ép

Trong cuộc gọi, khách hàng có thể trả lời đúng thông tin nhưng không thực sự hiểu mục đích giao dịch. Nhân viên cần chú ý:

- Khách hàng nói có người đang hướng dẫn từng bước hoặc yêu cầu bật chia sẻ màn hình.
- Khách hàng không biết người nhận, không hiểu lý do chuyển hoặc nói tiền phải chuyển để “xác minh”, “bảo vệ” hay “mở khóa”.
- Khách hàng được dặn giữ bí mật với gia đình, ngân hàng hoặc cơ quan chức năng.
- Có tiếng người khác nhắc câu trả lời, thúc giục hoặc đe dọa.
- Khách hàng tỏ ra lo sợ, vội vàng, không được tự do nói chuyện.
- Giao dịch không phù hợp mục đích tài khoản hoặc lịch sử.
- Người nhận yêu cầu khách hàng chuyển tiếp tiền ngay sau khi nhận.
- Khách hàng nói đang cài phần mềm điều khiển thiết bị theo hướng dẫn của người lạ.

Không đối chất hoặc cáo buộc khách hàng. Nhân viên nên hỏi trung lập liệu có ai yêu cầu thực hiện giao dịch, có ai đang nghe/hướng dẫn và khách hàng có thể tự quyết định hay không. Nếu nghi ngờ bị ép buộc, tạm giữ giao dịch theo chính sách và chuyển cấp xử lý phù hợp.

## 15. Xác minh ý định của khách hàng doanh nghiệp

Với khách hàng doanh nghiệp, một cá nhân có thể là người lập, người kiểm soát, người duyệt hoặc người đại diện pháp luật. Không mặc định giám đốc tài chính, kế toán trưởng hoặc người gọi đến đều có quyền duyệt mọi giao dịch.

Hồ sơ cần đối chiếu:

- Pháp nhân sở hữu tài khoản.
- Danh sách người đại diện/người được ủy quyền còn hiệu lực.
- Phạm vi ủy quyền theo tài khoản, sản phẩm và loại giao dịch.
- Hạn mức của từng người và yêu cầu đồng ký.
- Quy tắc maker-checker, số lượng chữ ký và cách phê duyệt lô.
- Quy định thay đổi người duyệt và ngày hiệu lực.
- Điều khoản yêu cầu callback cho giao dịch lớn hoặc giao dịch bất thường.

Nếu một người xác nhận thay mặt doanh nghiệp nhưng giao dịch vượt quyền cá nhân, phải lấy đủ xác nhận từ người đồng duyệt theo ma trận. Callback xác nhận ý định không thay thế chữ ký hoặc phê duyệt bắt buộc.

### 15.1. Thay đổi người duyệt

Yêu cầu thay đổi người duyệt có rủi ro cao vì có thể giúp kẻ gian chiếm quyền phê duyệt giao dịch tiếp theo. Ngân hàng cần xác minh yêu cầu từ người có thẩm quyền hiện tại hoặc theo hồ sơ pháp lý hợp lệ; xác minh độc lập với người mới; ghi ngày hiệu lực; cảnh báo các đầu mối cũ phù hợp; và kiểm tra giao dịch nhạy cảm phát sinh ngay sau thay đổi.

Không chấp nhận việc người mới tự xác nhận rằng họ đã được bổ nhiệm nếu hồ sơ ủy quyền chưa được cập nhật hợp lệ.

## 16. Xác nhận đối với người thụ hưởng mới hoặc thay đổi tài khoản nhận

Khi khách hàng yêu cầu thêm người thụ hưởng hoặc đổi tài khoản nhận, ngân hàng cần xác minh khách hàng chủ tài khoản thực sự yêu cầu thay đổi. Nếu giao dịch sắp chuyển tiền tới người nhận mới, nội dung xác nhận phải bao gồm tên người nhận, ngân hàng, số tài khoản được che một phần, số tiền và mục đích.

Đối với thay đổi tài khoản nhà cung cấp:

- Xác minh người yêu cầu thuộc doanh nghiệp và có quyền cập nhật dữ liệu.
- Callback tới đầu mối nhà cung cấp đã có trong hồ sơ trước thay đổi, nếu quy trình doanh nghiệp yêu cầu.
- Dùng số liên hệ lấy từ hợp đồng/hồ sơ đã xác minh trước đó, không dùng số mới trong email yêu cầu đổi tài khoản làm nguồn duy nhất.
- Yêu cầu phê duyệt kép cho thay đổi có rủi ro cao.
- Áp dụng thời gian chờ hoặc hạn chế thanh toán đầu tiên tới tài khoản mới theo chính sách.
- Lưu bằng chứng xác minh và liên kết với lệnh thanh toán đầu tiên.

Ngân hàng cần phân biệt xác minh ý định của người trả tiền với xác minh danh tính người nhận. Khách hàng xác nhận muốn chuyển tiền không chứng minh tài khoản người nhận thuộc đúng nhà cung cấp.

## 17. Quyết định giữ, giải phóng, từ chối hoặc chuyển điều tra

Kết quả xác minh phải được chuyển thành trạng thái nghiệp vụ rõ ràng:

| Quyết định | Điều kiện | Tác động |
|---|---|---|
| Release | Đã xác thực, ý định rõ, đủ quyền, giao dịch còn hợp lệ và không có cảnh báo chưa xử lý. | Gỡ giữ theo đúng mã giao dịch; tiếp tục gửi thanh toán. |
| Continue hold | Không liên hệ được, ý định chưa rõ, cần xác minh bổ sung hoặc có dấu hiệu bị thao túng. | Giữ giao dịch và phần tiền đã giữ chỗ theo quy tắc; không ghi nhận thanh toán. |
| Decline/cancel | Khách hàng từ chối, yêu cầu không được ủy quyền hoặc giao dịch vi phạm điều kiện. | Dừng lệnh; giải phóng giữ chỗ khi trạng thái thanh toán cho phép. |
| Escalate/investigate | Có dấu hiệu chiếm đoạt, giả mạo, cưỡng ép, rửa tiền hoặc liên quan tài khoản rủi ro. | Chuyển bộ phận chuyên trách; thực hiện hạn chế theo quy định và thẩm quyền. |
| Reconfirm | Nội dung giao dịch thay đổi hoặc phiên bản lệnh không còn khớp bằng chứng. | Đọc lại và xác nhận phiên bản mới; lấy lại phê duyệt nếu cần. |

Không giải phóng chỉ vì đã gọi đủ số lần hoặc vì khách hàng không phản đối. Không từ chối vĩnh viễn chỉ vì một lần không nghe máy nếu chính sách cho phép kênh xác minh thay thế.

## 18. Tác động đến số dư và trạng thái giao dịch

Liên hệ xác minh là một kiểm soát trước khi thực hiện giao dịch. Bản ghi cuộc gọi hoặc xác nhận ý định tự nó không phải bút toán ghi Nợ.

| Sự kiện | Số dư ghi sổ | Số dư khả dụng | Trạng thái giao dịch |
|---|---|---|---|
| Tạo yêu cầu xác minh, chưa giữ tiền | Không đổi. | Không đổi. | Awaiting verification. |
| Đặt hold/giữ chỗ theo chính sách | Không đổi nếu chỉ là hold ngoài sổ. | Giảm theo số tiền giữ chỗ. | On hold / awaiting customer confirmation. |
| Khách hàng xác nhận nhưng chưa gửi thanh toán | Chưa ghi Nợ. | Khoản giữ có thể tiếp tục duy trì. | Verified / awaiting approval or submission. |
| Đủ xác nhận và phê duyệt, lệnh được gửi | Ghi nhận theo quy tắc hạch toán và trạng thái thanh toán. | Giảm theo khoản ghi Nợ/giữ chỗ. | Submitted / pending settlement. |
| Khách hàng từ chối trước khi gửi | Không đổi. | Giải phóng hold sau khi xác nhận chưa có lệnh thanh toán. | Declined / cancelled. |
| Lệnh pending/unknown | Không tự kết luận thành công/thất bại. | Giữ khoản tiền liên quan cho đến khi rõ trạng thái. | Pending / unknown. |
| Giao dịch quyết toán thành công | Ghi Nợ theo số tiền thực hiện. | Giảm tương ứng. | Settled. |
| Giao dịch bị trả lại | Ghi Có khi tiền thực về theo ngày giá trị. | Chỉ tăng sau khi có căn cứ tiền đã về. | Returned / reversed. |

Nếu ngân hàng sử dụng hold ngoài sổ, không ghi nhận một bút toán Nợ/Có chỉ để phản ánh việc giữ chỗ. Nếu hệ thống dùng tài khoản chờ/kiểm soát theo chế độ kế toán, phải hạch toán theo quy trình kế toán được phê duyệt.

## 19. Bút toán minh họa cho giao dịch chuyển tiền

Giả sử khách hàng cá nhân xác nhận và chuyển 80.000.000 đồng từ tài khoản thanh toán tới người thụ hưởng tại ngân hàng khác. Tài khoản đã có khoản giữ chỗ 80 triệu trong thời gian xác minh.

### 19.1. Khi đặt giữ chỗ

Nếu hold chỉ là giữ chỗ quản trị:

- Số dư ghi sổ: không đổi.
- Số dư khả dụng: giảm 80 triệu.
- Không ghi nhận giao dịch thanh toán đã hoàn tất.

### 19.2. Khi xác minh thành công và thanh toán quyết toán

Bút toán minh họa tại ngân hàng nguồn:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 80.000.000 |  |
| Thanh toán chuyển tiền/clearing phải trả |  | 80.000.000 |

Khi quyết toán qua tài khoản thanh toán liên ngân hàng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Thanh toán chuyển tiền/clearing phải trả | 80.000.000 |  |
| Tiền gửi tại NHNN/tài khoản thanh toán liên ngân hàng |  | 80.000.000 |

### 19.3. Khi khách hàng từ chối trước khi gửi

Không phát sinh bút toán thanh toán. Ngân hàng giải phóng hold 80 triệu sau khi xác nhận không có lệnh đã gửi đang pending. Số dư khả dụng tăng lại 80 triệu; số dư ghi sổ không đổi.

### 19.4. Khi giao dịch pending/unknown

Không tạo bút toán thanh toán lần hai. Tra cứu mã giao dịch gốc, sổ phụ, sổ cái và đối tác; giữ trạng thái hold/đối soát cho đến khi có kết quả. Chỉ giải phóng hold hoặc gửi lệnh thay thế theo kết quả cuối cùng.

## 20. Retry xác minh và hai giao dịch hợp lệ

Phải phân biệt một yêu cầu xác minh được gửi lại do mất kết nối với hai giao dịch độc lập mà khách hàng thực sự muốn thực hiện.

### 20.1. Retry cùng giao dịch

Khách hàng yêu cầu chuyển T-001 số tiền 80.000.000 đồng tới người nhận A. Ngân hàng gửi thông báo xác nhận trong ứng dụng nhưng kết nối timeout. Ứng dụng truyền lại cùng mã sự kiện xác minh và cùng mã giao dịch T-001.

Ngân hàng phải:

- Tra cứu mã sự kiện và mã giao dịch gốc.
- Hiển thị trạng thái xác minh đã có nếu khách hàng đã phản hồi.
- Không tạo giao dịch xác minh mới làm phát sinh một lần đồng ý khác.
- Không ghi Nợ tài khoản thêm lần nữa.
- Nếu kết quả xác minh hoặc thanh toán vẫn pending/unknown, tiếp tục tra soát theo mã gốc.

Nếu T-001 đã được xác nhận và thanh toán thành công nhưng phản hồi tới ứng dụng bị mất, retry chỉ trả lại kết quả cũ. Nếu T-001 bị từ chối hoặc khách hàng từ chối, không tự tạo lệnh mới.

### 20.2. Hai giao dịch hợp lệ cùng ghi Nợ một tài khoản

Khách hàng chủ động yêu cầu hai giao dịch riêng từ tài khoản AC-01:

- T-101 chuyển 80.000.000 đồng cho người nhận A để thanh toán hóa đơn INV-01.
- T-102 chuyển 80.000.000 đồng cho cùng người nhận A nhưng để thanh toán hóa đơn INV-02.

Hai giao dịch có mã lệnh, mã nghĩa vụ và chỉ thị riêng. Khách hàng được đọc lại và xác nhận từng giao dịch; các lệnh đáp ứng hạn mức và phê duyệt. Nếu cả hai quyết toán thành công, tài khoản AC-01 bị ghi Nợ hai lần, tổng 160.000.000 đồng. Không gộp T-102 thành retry T-101 chỉ vì cùng người nhận và cùng số tiền.

### 20.3. Bảng phân biệt

| Tiêu chí | Retry cùng giao dịch | Hai giao dịch hợp lệ |
|---|---|---|
| Mã lệnh | Cùng mã giao dịch gốc. | Hai mã giao dịch riêng. |
| Mục đích | Cùng một hóa đơn/chỉ thị. | Hai nghĩa vụ hoặc hai chỉ thị riêng. |
| Xác nhận ý định | Một xác nhận gắn với lệnh gốc. | Mỗi lệnh phải có xác nhận/phê duyệt tương ứng theo chính sách. |
| Hold | Một khoản giữ chỗ cho lệnh gốc. | Hai khoản giữ hoặc một khoản tổng hợp nhưng phải phân bổ rõ. |
| Ghi Nợ | Một lần nếu lệnh thành công. | Hai lần nếu cả hai lệnh thành công. |
| Đối soát | Nhiều lần truyền, một kết quả nghiệp vụ. | Hai kết quả nghiệp vụ và hai mã thanh toán. |

Không dùng số tiền và người nhận giống nhau làm căn cứ duy nhất để kết luận trùng. Cần đối chiếu mã chỉ thị, mục đích, hóa đơn, người duyệt, thời điểm và khóa nhận diện.

## 21. Bằng chứng trong trường hợp khách hàng từ chối giao dịch

Khi khách hàng nói không thực hiện giao dịch:

- Ghi nhận chính xác lời từ chối và thời điểm.
- Xác định người phản hồi đã được xác thực hay chưa.
- Đọc lại giao dịch để tránh nhầm lẫn với lệnh khác.
- Dừng lệnh theo trạng thái có thể dừng; nếu đã gửi thì mở tra soát/thu hồi.
- Giữ bằng chứng, mã lệnh và trạng thái hold.
- Đánh giá khả năng tài khoản/thiết bị bị chiếm đoạt.
- Hướng dẫn khách hàng đổi thông tin truy cập qua kênh chính thức khi cần.
- Cân nhắc khóa tạm thời chức năng hoặc tăng xác thực theo quy định và mức rủi ro.

Nếu khách hàng không nhận ra người thụ hưởng, ngân hàng không nên chỉ hủy một lệnh rồi tiếp tục cho phép các lệnh mới mà không xem xét toàn bộ phiên giao dịch. Có thể cần kiểm tra các thay đổi người thụ hưởng, thiết bị, số điện thoại, lệnh khác và giao dịch gần thời điểm đó.

## 22. Bảo vệ dữ liệu và quyền riêng tư

Thông tin xác minh có thể chứa dữ liệu cá nhân, số điện thoại, lịch sử giao dịch, giọng nói và thông tin về người thụ hưởng. Ngân hàng chỉ thu thập dữ liệu cần thiết cho mục đích chống gian lận và vận hành giao dịch.

Yêu cầu kiểm soát:

- Thông báo việc ghi âm/ghi nhận dữ liệu theo quy định và chính sách.
- Giới hạn người được xem hồ sơ xác minh theo vai trò.
- Mã hóa và kiểm soát tải xuống bản ghi/tài liệu.
- Không đưa bí mật xác thực vào ghi chú, email nội bộ hoặc báo cáo.
- Lưu bằng chứng trong thời hạn theo quy định, chính sách lưu trữ và mục đích xử lý.
- Có nhật ký ai đã xem, tải, sửa hoặc chia sẻ hồ sơ.
- Khi chia sẻ cho đơn vị điều tra/đối tác, chỉ cung cấp phần cần thiết theo căn cứ hợp lệ.

Không tiết lộ cho người gọi vào rằng tài khoản đang bị nghi ngờ gian lận hoặc nêu chi tiết quy tắc cảnh báo nội bộ trước khi xác thực người đó. Có thể thông báo giao dịch đang được kiểm tra vì lý do an toàn mà không tiết lộ logic phát hiện.

## 23. Ngoại lệ và tình huống khách hàng đặc thù

### 23.1. Khách hàng ở nước ngoài

Nếu không gọi được số Việt Nam hoặc khách hàng đang roaming, dùng kênh bảo mật thay thế đã đăng ký. Xác định múi giờ và thời gian liên hệ phù hợp; không gửi dữ liệu nhạy cảm qua kênh không được phê duyệt.

### 23.2. Khách hàng cao tuổi hoặc cần hỗ trợ

Nhân viên cần nói chậm, dùng câu ngắn, cho khách hàng thời gian đọc lại thông tin và kiểm tra họ có đang bị người khác hướng dẫn hay không. Người thân chỉ được tham gia nếu có sự đồng ý và thẩm quyền phù hợp; không mặc nhiên cho phép người thân xác nhận thay.

### 23.3. Khách hàng khuyết tật hoặc khó giao tiếp bằng lời nói

Cung cấp phương thức hỗ trợ phù hợp như kênh văn bản bảo mật, giao tiếp hỗ trợ hoặc xác minh tại quầy. Không đánh giá khách hàng là thiếu hợp tác chỉ vì không thể trả lời bằng điện thoại.

### 23.4. Khách hàng không còn sử dụng số đã đăng ký

Không dùng số mới vừa cung cấp làm kênh xác minh duy nhất. Chuyển sang quy trình cập nhật hồ sơ có bảo đảm cao hơn và áp dụng hạn chế giao dịch nhạy cảm trong thời gian chờ nếu chính sách quy định.

### 23.5. Khách hàng doanh nghiệp cần xử lý ngoài giờ

Chỉ sử dụng người đại diện/người duyệt dự phòng đã đăng ký và còn hiệu lực. Không nhận phê duyệt từ người tự xưng là lãnh đạo qua số điện thoại lạ hoặc email chưa xác minh.

## 24. Đối soát bằng chứng với giao dịch

Cuối ngày hoặc theo chu kỳ, ngân hàng phải đối chiếu sự kiện xác minh với trạng thái giao dịch thực tế.

| Đối tượng | Dữ liệu cần khớp |
|---|---|
| Yêu cầu xác minh | Mã sự kiện, lý do kích hoạt, mức rủi ro, thời điểm mở và kết quả. |
| Hồ sơ khách hàng | Kênh liên hệ, lịch sử thay đổi, người đại diện và quyền hạn tại thời điểm xác minh. |
| Nội dung xác nhận | Tài khoản nguồn, người nhận, số tiền, đồng tiền, mục đích và phiên bản lệnh. |
| Bằng chứng | Mã cuộc gọi/ghi âm hoặc log ứng dụng, mã nhân viên, thời gian, phản hồi và quyết định. |
| Giao dịch | Mã lệnh gốc, mã retry, mã thanh toán, trạng thái, ngày giá trị và số tiền ghi Nợ. |
| Số dư | Số dư ghi sổ, số dư khả dụng, hold, ghi Nợ, hoàn trả và số dư cuối. |
| Phê duyệt | Người lập, người duyệt, quyền hạn, hạn mức và phiên bản ủy quyền. |
| Ngoại lệ | Không liên hệ được, từ chối, xác thực thất bại, pending/unknown và người xử lý. |

Các sai lệch cần phát hiện:

- Giao dịch được giải phóng nhưng không có bằng chứng xác nhận ý định.
- Bằng chứng xác nhận gắn với số tiền/người nhận khác với giao dịch đã thực hiện.
- Người xác nhận không có quyền phê duyệt.
- Callback được thực hiện tới số liên hệ vừa thay đổi trong chính yêu cầu rủi ro.
- Nhân viên dùng caller ID hoặc số điện thoại do người gọi cung cấp làm nguồn duy nhất.
- Khách hàng từ chối nhưng giao dịch vẫn được gửi.
- Giao dịch pending bị gửi lại bằng mã mới.
- Một xác nhận bị dùng lại cho hai lệnh khác nhau.
- Hai giao dịch hợp lệ bị gộp thành một vì cùng người nhận/số tiền.
- Hold được giải phóng khi lệnh gốc chưa có kết quả cuối cùng.
- Bản ghi ghi âm thiếu thời điểm, mã giao dịch hoặc người xử lý.
- Ghi chú chứa OTP/PIN/mật khẩu hoặc dữ liệu không cần thiết.

Mỗi ngoại lệ cần có mã khách hàng, mã giao dịch, số tiền, kênh, thời điểm, người xử lý, lý do, trạng thái và thời hạn xử lý.

## 25. Yêu cầu khi tải giao dịch cao

Trong các thời điểm cao điểm, nhiều giao dịch có thể đồng thời chờ xác minh. Ngân hàng phải giữ được mối liên kết giữa giao dịch, sự kiện liên hệ, hold, phản hồi khách hàng và quyết định giải phóng.

**Độ trễ:** đo thời gian từ khi kích hoạt xác minh đến khi tạo sự kiện, gửi callback, nhận phản hồi, cập nhật trạng thái và quyết định. Mục tiêu nội bộ tham khảo: tạo sự kiện xác minh p95 không quá 2 giây và p99 không quá 5 giây; tra cứu trạng thái sự kiện p95 không quá 2 giây và p99 không quá 5 giây ở tải thiết kế. Thời gian chờ khách hàng phản hồi là chỉ tiêu vận hành riêng, không được tính chung với độ trễ hệ thống.

**Tính đúng số dư:** nếu giao dịch đang hold, số dư khả dụng phải giảm đúng số tiền giữ chỗ; số dư ghi sổ không đổi nếu chưa có bút toán. Không để hai lệnh cùng dùng một khoản tiền khả dụng.

**Tính đúng bằng chứng:** mỗi phản hồi phải gắn với một mã sự kiện, một phiên bản giao dịch và một người xác nhận. Khi nội dung lệnh thay đổi, bằng chứng cũ không được dùng để giải phóng lệnh mới.

**Tính đúng retry:** callback, thông báo ứng dụng hoặc yêu cầu tra cứu được gửi lại phải trả trạng thái gốc; không tạo một lần đồng ý mới hoặc bút toán mới. Hai giao dịch riêng phải có mã, ý định và phê duyệt riêng.

**Phân luồng rủi ro:** giao dịch rủi ro cao cần người xử lý/kiểm soát phù hợp; không bỏ qua callback hoặc giảm yếu tố xác thực chỉ vì hàng đợi tăng. Lệnh sắp hết hạn cần được xử lý theo quy tắc đã công bố, không tự động giải phóng khi thiếu xác nhận.

**Đối soát sau cao điểm:** tổng hợp số giao dịch đã xác nhận, từ chối, không liên hệ được, đang hold, pending/unknown, đã quyết toán và bị trả lại; kiểm tra hold tồn, tuổi tồn, số tiền và người chịu trách nhiệm.

## 26. Ví dụ tổng hợp: xác minh lệnh chuyển tiền tới người thụ hưởng mới

Khách hàng cá nhân A có tài khoản AC-01. A đăng nhập ngân hàng số từ thiết bị mới, thêm người thụ hưởng B và lập lệnh T-001 chuyển 280.000.000 đồng. Hệ thống phát hiện số điện thoại liên hệ vừa được thay đổi và giao dịch có giá trị cao so với lịch sử của A. Lệnh được đưa vào trạng thái chờ xác minh, số tiền được giữ chỗ theo chính sách.

### 26.1. Liên hệ và xác thực

Ngân hàng không gọi số điện thoại mới vừa được thêm. Nhân viên dùng số điện thoại đã đăng ký và được xác minh trước thời điểm thay đổi, hoặc kênh bảo mật thay thế đã có trong hồ sơ. Sau khi xác thực người trả lời, nhân viên đọc lại tài khoản nguồn, tên người nhận B, ngân hàng nhận, số tài khoản đã che một phần, số tiền 280 triệu, đồng tiền và mục đích.

### 26.2. Khách hàng xác nhận giao dịch

Nếu A xác nhận rõ ràng, không có dấu hiệu bị hướng dẫn, người nhận và mục đích phù hợp, nhân viên ghi bằng chứng liên kết với T-001. Ngân hàng vẫn kiểm tra hạn mức, quyền sử dụng tài khoản và phê duyệt cần thiết trước khi giải phóng hold.

### 26.3. Khách hàng không nhận ra người thụ hưởng

Nếu A nói không biết B và không yêu cầu chuyển tiền, ngân hàng không giải phóng hold. Nhân viên ghi nhận lời từ chối, dừng lệnh nếu còn có thể, đánh giá việc tài khoản/thiết bị bị chiếm đoạt và chuyển xử lý gian lận. Các giao dịch khác phát sinh sau thay đổi số điện thoại cũng được rà soát theo phạm vi chính sách.

### 26.4. Lệnh bị gửi lại sau timeout

Nếu ứng dụng gửi lại T-001 cùng mã giao dịch và mã sự kiện do timeout, ngân hàng trả trạng thái xác minh gốc. Không tạo hold thứ hai và không ghi Nợ lần hai. Nếu khách hàng muốn chuyển thêm một khoản độc lập T-002, ngân hàng phải tạo lệnh riêng, đọc lại nội dung riêng và lấy phê duyệt theo hạn mức.

## 27. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FC-005-01 | Giao dịch giá trị cao tới người thụ hưởng mới kích hoạt xác minh. | Tạo sự kiện xác minh, lưu lý do và giữ lệnh theo chính sách trước khi giải phóng. |
| FC-005-02 | Số điện thoại vừa thay đổi trong cùng phiên yêu cầu chuyển tiền. | Không dùng số mới làm kênh callback duy nhất; dùng nguồn liên hệ độc lập hoặc kênh thay thế. |
| FC-005-03 | Người gọi tự cung cấp số điện thoại để ngân hàng gọi lại. | Không coi số do người gọi cung cấp là nguồn tin cậy nếu chưa đối chiếu hồ sơ. |
| FC-005-04 | Caller ID hiển thị số giống tổng đài ngân hàng. | Không xác minh danh tính chỉ dựa trên caller ID; áp dụng quy trình xác thực cuộc gọi đến. |
| FC-005-05 | Khách hàng được xác thực nhưng không có quyền duyệt giao dịch vượt hạn mức. | Không giải phóng lệnh cho đến khi đủ người duyệt theo ma trận. |
| FC-005-06 | Nhân viên đọc lại số tiền, người nhận, tài khoản nguồn và mục đích. | Bằng chứng ghi nhận đúng phiên bản nội dung đã đọc và phản hồi rõ ràng của khách hàng. |
| FC-005-07 | Khách hàng trả lời đồng ý nhưng không xác định được lệnh nào. | Không coi là xác nhận hợp lệ; đọc lại từng lệnh hoặc yêu cầu xác nhận riêng. |
| FC-005-08 | Khách hàng không nghe máy sau số lần gọi đã cấu hình. | Ghi unable-to-reach; không mặc định đồng ý; giữ hoặc xử lý theo quy tắc hết hạn. |
| FC-005-09 | Khách hàng từ chối lệnh trước khi gửi thanh toán. | Dừng lệnh và giải phóng hold sau khi xác nhận không có lệnh gốc đang pending. |
| FC-005-10 | Khách hàng từ chối nhưng lệnh đã gửi và pending/unknown. | Không đánh dấu hủy thành công; tra soát theo mã gốc và xử lý thu hồi theo tuyến. |
| FC-005-11 | Khách hàng có dấu hiệu bị người khác hướng dẫn/chia sẻ màn hình. | Tạm giữ và chuyển kiểm soát gian lận; không coi câu trả lời được nhắc sẵn là xác nhận tự nguyện. |
| FC-005-12 | Người trả lời yêu cầu nhân viên đọc OTP/PIN/mật khẩu. | Nhân viên không yêu cầu hoặc lưu bí mật xác thực; dừng và hướng dẫn kênh chính thức. |
| FC-005-13 | Khách hàng xác nhận qua ứng dụng bảo mật đã đăng ký. | Lưu log, thời điểm, mã sự kiện, nội dung giao dịch và kết quả xác thực; tiếp tục kiểm tra phê duyệt. |
| FC-005-14 | Khách hàng đến quầy xác nhận giao dịch. | Đối chiếu giấy tờ, chữ ký, quyền tài khoản và lưu chứng từ tại quầy liên kết với mã lệnh. |
| FC-005-15 | Doanh nghiệp có hai người đồng duyệt nhưng chỉ một người callback xác nhận. | Chỉ hoàn tất khi đủ phê duyệt theo hồ sơ ủy quyền; callback không thay thế đồng ký. |
| FC-005-16 | Người mới yêu cầu thay đổi danh sách người duyệt doanh nghiệp. | Kiểm tra hồ sơ pháp lý/ủy quyền, xác minh độc lập và ngày hiệu lực trước khi cập nhật quyền. |
| FC-005-17 | Nhà cung cấp yêu cầu đổi tài khoản nhận qua email. | Callback tới đầu mối đã lưu trước đó và áp dụng phê duyệt thay đổi theo chính sách. |
| FC-005-18 | Khách hàng xác nhận T-001 rồi nội dung lệnh đổi số tiền/người nhận. | Bằng chứng cũ không được dùng; phải đọc lại và xác nhận phiên bản mới, lấy phê duyệt lại nếu cần. |
| FC-005-19 | Một xác nhận callback bị gửi lại cùng mã sự kiện do timeout. | Trả kết quả sự kiện gốc; không tạo xác nhận mới hoặc giải phóng/gửi lệnh lần hai. |
| FC-005-20 | Hai lệnh T-101 và T-102 cùng người nhận, cùng số tiền nhưng mục đích riêng. | Xử lý hai giao dịch riêng; mỗi lệnh có xác nhận/phê duyệt tương ứng và ghi Nợ riêng nếu thành công. |
| FC-005-21 | Hold 80 triệu được đặt trong khi xác minh. | Số dư ghi sổ không đổi nếu hold ngoài sổ; số dư khả dụng giảm đúng 80 triệu. |
| FC-005-22 | Khách hàng từ chối trước khi gửi và không có lệnh pending. | Không ghi bút toán thanh toán; giải phóng hold 80 triệu, số dư khả dụng tăng lại tương ứng. |
| FC-005-23 | Giao dịch đã quyết toán nhưng phản hồi bị mất. | Retry chỉ trả kết quả gốc; không ghi Nợ lần hai. |
| FC-005-24 | Hồ sơ bằng chứng có ghi âm cuộc gọi. | Có căn cứ thông báo/đồng ý theo quy định; kiểm soát truy cập, lưu trữ và không chứa bí mật xác thực. |
| FC-005-25 | Giao dịch thay đổi số liên hệ, thiết bị và người thụ hưởng cùng lúc. | Đánh giá rủi ro kết hợp, lưu lý do kích hoạt và chuyển cấp phù hợp; không dựa vào một dấu hiệu đơn lẻ. |
| FC-005-26 | Batch xác minh có nhiều giao dịch đồng thời. | Đạt SLA nội bộ p95/p99; mỗi xác nhận liên kết đúng mã giao dịch, hold, người xử lý và kết quả. |
| FC-005-27 | Đối soát cuối ngày có sự kiện confirmed, declined, unable-to-reach và pending. | Tổng hợp đúng theo trạng thái; hold tồn và giao dịch pending có tuổi tồn, số tiền và người phụ trách. |

Khi nghiệm thu, phải kiểm tra cả nguồn liên hệ, danh tính người phản hồi, ý định đối với nội dung cụ thể, quyền phê duyệt, trạng thái hold, mã giao dịch và bằng chứng cuối cùng. Không đạt nếu chỉ có ghi chú “đã gọi khách hàng” mà không chứng minh được đã gọi tới kênh nào, ai trả lời, nội dung gì được xác nhận và giao dịch nào được giải phóng.

## 28. Thuật ngữ nghiệp vụ

- **Callback:** ngân hàng chủ động liên hệ lại khách hàng qua kênh tin cậy đã đăng ký để xác minh.
- **Trusted contact channel:** số điện thoại, ứng dụng hoặc đầu mối đã được xác minh và lưu trong hồ sơ.
- **Out-of-band confirmation:** xác nhận qua một kênh độc lập với kênh khởi tạo giao dịch.
- **Identity verification:** xác minh người đang phản hồi là khách hàng/người đại diện phù hợp.
- **Intent confirmation:** xác nhận người đó chủ động muốn thực hiện đúng giao dịch hoặc thay đổi cụ thể.
- **Transaction hold:** giữ chỗ hoặc tạm dừng giao dịch trong thời gian xác minh; không mặc nhiên là bút toán ghi Nợ.
- **Maker-checker:** phân tách người lập và người duyệt.
- **Authorized representative:** người đại diện có quyền theo hồ sơ ủy quyền còn hiệu lực.
- **Social engineering:** thao túng tâm lý để khách hàng tự tiết lộ thông tin hoặc thực hiện giao dịch.
- **SIM swap:** chiếm quyền số điện thoại bằng cách chuyển SIM/đăng ký lại SIM trái phép.
- **Deepfake:** nội dung âm thanh/hình ảnh giả mạo bằng công nghệ tổng hợp.
- **Mule account:** tài khoản trung gian nhận/chuyển tiền phục vụ dòng tiền gian lận.
- **Evidence trail:** chuỗi bằng chứng liên kết lý do kích hoạt, liên hệ, xác thực, xác nhận, phê duyệt và giao dịch.
- **Retry:** truyền lại cùng yêu cầu/mã giao dịch; không tạo một lần xác nhận hoặc ghi Nợ mới.
- **Pending/unknown:** trạng thái đã gửi nhưng chưa xác định kết quả cuối cùng.

## 29. Nguyên tắc vận hành

Liên hệ xác minh chỉ có giá trị khi ngân hàng dùng kênh tin cậy, xác thực đúng người, đọc lại đúng nội dung, xác nhận đúng thẩm quyền và lưu được bằng chứng liên kết với giao dịch. Không dùng thông tin liên hệ vừa thay đổi làm nguồn xác minh duy nhất; không yêu cầu khách hàng tiết lộ bí mật xác thực; không coi im lặng là đồng ý; không giải phóng lệnh khi kết quả còn chưa rõ; và không dùng một xác nhận cho nhiều giao dịch độc lập. Mỗi giao dịch phải có trạng thái, số dư, hạn mức và bằng chứng nhất quán từ lúc kích hoạt xác minh đến khi quyết toán hoặc hủy.
