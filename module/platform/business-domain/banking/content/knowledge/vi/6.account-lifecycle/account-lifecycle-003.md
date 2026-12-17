# Chuyển trạng thái do khách hàng yêu cầu hoặc ngân hàng xử lý

Trạng thái tài khoản cho biết tài khoản đang ở giai đoạn nào của vòng đời và ngân hàng có thể thực hiện những nghiệp vụ nào trên tài khoản đó. Một tài khoản đang hoạt động có thể bị hạn chế ghi nợ; một tài khoản không phát sinh giao dịch trong thời gian dài có thể được chuyển sang trạng thái không hoạt động; một tài khoản đang chờ đóng vẫn có thể cần nhận tiền hoặc hoàn tất các giao dịch đã được chấp nhận trước đó.

Việc chuyển trạng thái có thể bắt đầu từ yêu cầu của khách hàng hoặc từ quyết định của ngân hàng dựa trên hợp đồng, rủi ro và căn cứ pháp lý. Dù nguồn yêu cầu nào, ngân hàng phải xác định đúng chủ thể có thẩm quyền, lý do, phạm vi, thời điểm hiệu lực và tác động đến giao dịch đang tồn tại. Thay đổi trạng thái không tự động đồng nghĩa với thay đổi số dư: khóa quyền giao dịch, giữ tiền, phong tỏa, thu phí, chuyển số dư và ghi sổ là các nghiệp vụ khác nhau, cần có căn cứ và dấu vết riêng.

Bài viết tập trung vào trạng thái tài khoản thanh toán và cách áp dụng nguyên tắc vòng đời cho tài khoản tiền gửi, tài khoản tín dụng hoặc sản phẩm liên quan. Tên trạng thái và điều kiện cụ thể phải được cấu hình theo sản phẩm, hợp đồng, quy định pháp luật và chính sách ngân hàng đang có hiệu lực.

## 1. Trạng thái tài khoản và quyền sử dụng tài khoản

### 1.1. Trạng thái vòng đời

Một mô hình trạng thái tham khảo có thể gồm:

| Trạng thái | Ý nghĩa nghiệp vụ | Khả năng giao dịch điển hình |
|---|---|---|
| Chờ kích hoạt | Hồ sơ mở tài khoản đã được tiếp nhận nhưng chưa hoàn tất điều kiện để sử dụng | Chưa cho phép giao dịch ghi nợ; việc nhận tiền hoặc ghi có chỉ thực hiện nếu sản phẩm cho phép. |
| Đang hoạt động | Tài khoản đã được kích hoạt và đáp ứng điều kiện sử dụng | Giao dịch được phép theo sản phẩm, số dư, hạn mức và quyền người dùng. |
| Không hoạt động/ngủ đông | Không có hoạt động đủ điều kiện trong khoảng thời gian theo chính sách hoặc quy định | Có thể hạn chế một số giao dịch; phải xác định riêng việc nhận tiền, ghi nợ phí và cách khôi phục. |
| Đang rà soát | Tài khoản được đưa vào quy trình xác minh hoặc xử lý sự kiện | Quyền giao dịch phụ thuộc biện pháp riêng đã được phê duyệt; không mặc định mọi giao dịch đều bị khóa. |
| Bị hạn chế | Một hoặc nhiều loại giao dịch/kênh bị giới hạn | Chỉ cho phép các hành động nằm ngoài phạm vi hạn chế. |
| Bị phong tỏa/đóng băng | Có căn cứ pháp lý, hợp đồng hoặc quyết định có thẩm quyền làm hạn chế việc sử dụng tiền | Phạm vi tiền và loại giao dịch bị ảnh hưởng phải theo đúng căn cứ; không suy rộng ngoài phạm vi. |
| Chờ đóng | Yêu cầu đóng đã được tiếp nhận và đang xử lý số dư, phí, giao dịch chờ hoặc nghĩa vụ | Hạn chế khởi tạo giao dịch mới theo chính sách; vẫn xử lý các khoản cần thiết để hoàn tất việc đóng. |
| Đã đóng | Quan hệ tài khoản đã chấm dứt theo điều kiện sản phẩm và quy trình | Không chấp nhận giao dịch mới; dữ liệu và lịch sử vẫn được lưu theo quy định. |

Tên “không hoạt động”, “ngủ đông”, “hạn chế” hoặc “phong tỏa” có thể khác giữa các ngân hàng và sản phẩm. Không được coi bảng trên là định nghĩa pháp lý thống nhất. Đặc biệt, việc không phát sinh giao dịch trong một khoảng thời gian không tự động cho phép ngân hàng áp dụng mọi biện pháp phong tỏa hoặc thu phí; phải có điều kiện sản phẩm và căn cứ áp dụng.

### 1.2. Không gộp trạng thái tài khoản với trạng thái kiểm soát

Trạng thái vòng đời cho biết giai đoạn tài khoản. Các quyền và biện pháp kiểm soát nên được biểu diễn riêng để xác định chính xác hành động được phép.

| Trục thông tin | Ví dụ giá trị | Câu hỏi cần trả lời |
|---|---|---|
| Trạng thái vòng đời | Đang hoạt động, không hoạt động, chờ đóng, đã đóng | Tài khoản đang ở giai đoạn nào? |
| Quyền ghi nợ | Cho phép, hạn chế, cấm theo căn cứ | Có được chuyển tiền, rút tiền, thu phí hoặc tất toán không? |
| Quyền ghi có | Cho phép, hạn chế, cấm theo căn cứ | Có được nhận tiền, hoàn tiền, nhận lãi hoặc giải ngân không? |
| Quyền theo kênh | Quầy, ATM, ngân hàng số, API, thẻ | Kênh nào được phép sử dụng? |
| Phạm vi tiền | Toàn bộ số dư, một phần số dư, một khoản tiền cụ thể | Khoản tiền nào bị giữ hoặc phong tỏa? |
| Trạng thái xác minh | KYC hợp lệ, chờ bổ sung, quá hạn, đang thẩm định | Hồ sơ khách hàng đã đáp ứng điều kiện nào? |
| Trạng thái giao dịch | Đã tiếp nhận, chờ duyệt, đã ghi sổ, đang quyết toán, thất bại | Lệnh cụ thể đang ở bước nào? |

Ví dụ, tài khoản có thể vẫn ở trạng thái “đang hoạt động” nhưng quyền ghi nợ qua ngân hàng số bị tạm dừng do xác minh thiết bị; giao dịch tại quầy vẫn có thể được phép sau khi kiểm tra bổ sung. Hoặc tài khoản đang “chờ đóng” nhưng vẫn phải nhận một khoản hoàn tiền của giao dịch đã khởi tạo trước đó. Nếu chỉ có một trường trạng thái chung, ngân hàng khó thể hiện chính xác các trường hợp này.

### 1.3. Phân biệt hạn chế ghi nợ, hạn chế ghi có và phong tỏa

- **Hạn chế ghi nợ:** ngăn một số hoặc toàn bộ giao dịch làm giảm tiền khách hàng, ví dụ chuyển tiền hoặc rút tiền. Có thể vẫn cho phép nhận tiền.
- **Hạn chế ghi có:** ngăn hoặc kiểm soát các khoản tiền đi vào tài khoản theo phạm vi quyết định; không tự động làm thay đổi số dư hiện tại.
- **Giới hạn theo kênh:** chỉ ngăn giao dịch qua một kênh hoặc phương thức xác thực nhất định.
- **Giữ tiền/đặt chỗ:** dành một phần số dư khả dụng cho nghĩa vụ hoặc giao dịch cụ thể; số dư sổ cái có thể chưa thay đổi.
- **Phong tỏa:** hạn chế sử dụng một phần hoặc toàn bộ tiền theo căn cứ pháp lý/hợp đồng/quyết định có thẩm quyền; phải xác định chính xác phạm vi và thời hạn nếu có.

Không dùng từ “khóa tài khoản” như một kết luận đủ rõ cho vận hành. Quyết định cần nói rõ loại giao dịch bị cấm, tài khoản và số tiền bị ảnh hưởng, ngày bắt đầu, điều kiện kết thúc, ngoại lệ được phép và người phê duyệt.

## 2. Nguồn khởi tạo chuyển trạng thái

### 2.1. Do khách hàng yêu cầu

Khách hàng có thể yêu cầu thay đổi trạng thái hoặc chấm dứt tài khoản trong các trường hợp:

| Yêu cầu | Ví dụ | Điều kiện cần kiểm tra |
|---|---|---|
| Kích hoạt tài khoản | Hoàn tất hồ sơ và muốn bắt đầu sử dụng | Định danh, điều kiện mở tài khoản, xác thực và quyền người yêu cầu. |
| Khôi phục tài khoản không hoạt động | Khách hàng quay lại sử dụng | Xác minh khách hàng, cập nhật KYC nếu đến hạn, kiểm tra hạn chế hoặc cảnh báo còn hiệu lực. |
| Bỏ hạn chế theo yêu cầu | Khách hàng đề nghị mở lại quyền ghi nợ/kênh | Kiểm tra căn cứ hạn chế; chỉ bỏ khi điều kiện gỡ đã được đáp ứng và đúng cấp phê duyệt. |
| Tạm ngừng dịch vụ | Khách hàng muốn dừng thẻ hoặc một kênh | Xác định phạm vi dịch vụ, giao dịch đang chờ, khoản phí và quyền còn lại. |
| Đóng tài khoản | Khách hàng không còn nhu cầu sử dụng | Xác minh thẩm quyền, số dư, khoản giữ, giao dịch chờ, phí và nghĩa vụ liên quan. |
| Chuyển đổi sản phẩm | Chuyển sang gói tài khoản hoặc loại dịch vụ khác | Điều kiện sản phẩm mới, hợp đồng, số dư tối thiểu, phí và cách xử lý mã tài khoản. |

Yêu cầu đóng hoặc thay đổi trạng thái của tổ chức phải do người có thẩm quyền theo hồ sơ và cơ chế ký đã đăng ký thực hiện. Người được quyền tra cứu hoặc lập lệnh chuyển tiền không mặc nhiên có quyền đóng tài khoản. Đối với tài khoản đồng chủ sở hữu hoặc tài khoản có cơ chế nhiều chữ ký, phải kiểm tra quy tắc đồng ý áp dụng cho hành động đó.

### 2.2. Do ngân hàng chủ động xử lý

Ngân hàng có thể khởi tạo chuyển trạng thái khi phát sinh sự kiện thuộc phạm vi hợp đồng, chính sách hoặc quy định pháp luật:

| Sự kiện | Ví dụ | Hướng xử lý |
|---|---|---|
| Không hoạt động trong thời gian dài | Không có giao dịch đủ điều kiện trong thời hạn theo chính sách | Đánh giá điều kiện chuyển trạng thái, thông báo nếu cần, áp dụng quy tắc phí và khôi phục. |
| KYC cần cập nhật | Hồ sơ đến hạn, thông tin định danh hết hiệu lực hoặc khách hàng không phản hồi | Yêu cầu bổ sung và quyết định biện pháp theo chính sách; không tự suy diễn thành phong tỏa toàn bộ tiền. |
| Nghi ngờ gian lận hoặc chiếm đoạt | Thiết bị bị xâm nhập, lệnh bất thường, thông tin xác thực bị lộ | Tạm dừng quyền/kênh hoặc giao dịch trong phạm vi cần thiết, xác minh và chuyển cấp. |
| Yêu cầu/căn cứ pháp lý | Quyết định phong tỏa, kê biên, yêu cầu cơ quan có thẩm quyền | Thực hiện đúng đối tượng, số tiền, phạm vi và thời điểm nêu trong căn cứ. |
| Tình trạng pháp lý của khách hàng | Tổ chức giải thể, phá sản hoặc cá nhân qua đời theo thông tin được xác minh | Xử lý theo quy định áp dụng, hồ sơ thừa kế/đại diện và nghĩa vụ còn tồn tại. |
| Sản phẩm chấm dứt | Ngân hàng ngừng cung cấp một loại tài khoản | Thông báo, xử lý số dư và nghĩa vụ, chuyển đổi hoặc đóng theo điều khoản và quy định. |
| Vi phạm điều kiện sản phẩm | Không duy trì điều kiện, sử dụng sai mục đích hoặc phát sinh vi phạm hợp đồng | Xác minh, thông báo và áp dụng biện pháp đúng hợp đồng, thẩm quyền. |

Ngân hàng phải lưu rõ ai hoặc hệ thống nào phát hiện sự kiện, dữ liệu nào làm căn cứ, người phê duyệt và quy tắc chuyển trạng thái. Một cảnh báo tự động có thể tạo hồ sơ rà soát hoặc đề xuất biện pháp; quyết định có tác động lớn đến quyền sử dụng tiền phải theo đúng cơ chế phê duyệt được quy định.

## 3. Điều kiện và quy tắc chuyển trạng thái

### 3.1. Bảng chuyển trạng thái tham khảo

| Trạng thái hiện tại | Sự kiện/yêu cầu | Điều kiện trước khi chuyển | Trạng thái đích và tác động |
|---|---|---|---|
| Chờ kích hoạt | Khách hàng hoàn tất điều kiện mở | Hồ sơ hợp lệ, thẩm quyền được xác minh, sản phẩm sẵn sàng | Đang hoạt động; bật đúng quyền đã đăng ký. |
| Đang hoạt động | Không hoạt động đủ điều kiện | Đã xác minh lịch sử hoạt động và quy tắc áp dụng | Không hoạt động; áp dụng đúng hạn chế theo chính sách. |
| Không hoạt động | Khách hàng yêu cầu khôi phục | Xác minh danh tính, KYC, quyền và không còn căn cứ cấm | Đang hoạt động hoặc tiếp tục hạn chế nếu còn điều kiện khác. |
| Đang hoạt động | Phát sinh cảnh báo rủi ro | Xác minh tín hiệu và phê duyệt biện pháp theo cấp | Đang rà soát hoặc bị hạn chế trong phạm vi được quyết định. |
| Bị hạn chế | Điều kiện gỡ hạn chế đã đáp ứng | Có kết quả xác minh, phê duyệt và không còn căn cứ khác | Đang hoạt động hoặc hạn chế còn lại theo phạm vi mới. |
| Đang hoạt động/bị hạn chế | Có căn cứ phong tỏa | Kiểm tra tính hợp lệ, đối tượng, phạm vi và thời điểm | Bị phong tỏa; ghi nhận khoản tiền và loại giao dịch bị ảnh hưởng. |
| Bị phong tỏa | Có văn bản gỡ hoặc căn cứ chấm dứt | Xác minh văn bản, phạm vi giải tỏa và thẩm quyền | Gỡ phong tỏa toàn bộ/một phần; tính lại số dư khả dụng. |
| Đang hoạt động | Khách hàng yêu cầu đóng | Xác minh quyền, số dư, khoản giữ, lệnh chờ và nghĩa vụ | Chờ đóng; ngăn giao dịch mới theo quy tắc và xử lý các khoản tồn tại. |
| Chờ đóng | Hoàn tất thanh toán và nghĩa vụ | Số dư xử lý xong, không còn giao dịch chờ hoặc khoản giữ chưa giải quyết, đủ phê duyệt | Đã đóng; từ chối giao dịch mới. |
| Chờ đóng | Yêu cầu bị rút hoặc điều kiện đóng không còn phù hợp | Xác minh người rút yêu cầu và căn cứ | Trở về trạng thái trước đó hoặc trạng thái phù hợp với hạn chế hiện hữu. |

Không phải mọi cặp trạng thái đều được phép chuyển trực tiếp. Ví dụ, tài khoản đã đóng thường không được kích hoạt lại bằng cách sửa trường trạng thái; ngân hàng cần quy trình mở lại hoặc mở tài khoản mới theo chính sách sản phẩm. Tương tự, gỡ một hạn chế không được tự động gỡ phong tỏa độc lập đang còn hiệu lực.

### 3.2. Điều kiện phải kiểm tra trước khi chuyển

Trước khi chấp nhận một yêu cầu, cần kiểm tra:

1. **Đúng tài khoản:** mã tài khoản, chủ sở hữu, loại tiền, sản phẩm và trạng thái hiện tại.
2. **Đúng người yêu cầu:** danh tính, vai trò, giấy ủy quyền, cơ chế chữ ký và phạm vi hành động.
3. **Đúng căn cứ:** yêu cầu của khách hàng, điều khoản sản phẩm, quyết định nội bộ hoặc văn bản pháp lý.
4. **Đúng điều kiện sản phẩm:** số dư tối thiểu, kỳ hạn, phí, thời gian báo trước và điều kiện tất toán.
5. **Đúng trạng thái giao dịch:** lệnh đang chờ, khoản giữ, giao dịch gửi đi chưa rõ kết quả, giao dịch hoàn trả hoặc khiếu nại.
6. **Đúng nghĩa vụ:** dư nợ, thấu chi, phí, lãi, tài sản bảo đảm, khoản phong tỏa và nghĩa vụ khác có liên quan.
7. **Đúng thời điểm:** ngày yêu cầu, ngày hiệu lực, thời điểm ngân hàng tiếp nhận và thời điểm ghi nhận trên hệ thống.

Nếu thiếu điều kiện, hồ sơ phải chuyển sang chờ bổ sung/chờ thẩm định hoặc bị từ chối có lý do. Không chuyển trạng thái thành công trước khi các điều kiện bắt buộc được đáp ứng.

### 3.3. Yêu cầu về thời điểm hiệu lực

Một yêu cầu có thể được gửi hôm nay nhưng đề nghị có hiệu lực vào ngày khác. Hệ thống cần phân biệt:

- Thời điểm khách hàng lập và gửi yêu cầu.
- Thời điểm ngân hàng tiếp nhận và xác minh.
- Ngày/giờ hiệu lực theo căn cứ hoặc quyết định.
- Thời điểm hệ thống thực sự áp dụng quyền và trạng thái.

Nếu quyết định có hiệu lực từ một thời điểm trong quá khứ, cần xử lý theo căn cứ pháp lý và quy trình được phê duyệt; không tự ý viết lại trạng thái hoặc bút toán lịch sử. Giao dịch đã hoàn tất trước khi ngân hàng nhận được thông tin phải được xem xét theo thời điểm và căn cứ áp dụng, không tự động đảo chỉ vì hồ sơ được cập nhật sau.

## 4. Xử lý yêu cầu do khách hàng khởi tạo

### 4.1. Kích hoạt tài khoản

Tài khoản chờ kích hoạt chỉ được chuyển sang hoạt động sau khi hoàn tất các điều kiện mở: định danh khách hàng, KYC, hồ sơ pháp lý, thỏa thuận sản phẩm, xác thực người đại diện/người ký và điều kiện nạp tiền ban đầu nếu có.

Ngân hàng cần xác định tài khoản được phép nhận tiền trước khi kích hoạt hay không. Nếu cho phép nhận tiền trong giai đoạn chờ, phải quy định cách xử lý tiền nhận vào khi hồ sơ chưa hoàn tất, ví dụ giữ chờ phân bổ hoặc hoàn trả theo điều khoản. Không để tiền vào tài khoản nhưng khách hàng hiểu nhầm rằng mọi quyền giao dịch đã được mở.

### 4.2. Khôi phục tài khoản không hoạt động

Khi khách hàng yêu cầu khôi phục, ngân hàng xác minh lại danh tính và quyền yêu cầu. Tùy thời gian không hoạt động và chính sách, có thể cần cập nhật giấy tờ, địa chỉ, thông tin liên hệ, UBO hoặc người đại diện. Sau đó kiểm tra tài khoản có phong tỏa, tranh chấp, khoản giữ hoặc nghĩa vụ nào khác không.

Việc khôi phục chỉ gỡ trạng thái không hoạt động. Nếu tài khoản đồng thời có hạn chế ghi nợ hoặc quyết định phong tỏa, các biện pháp đó tiếp tục có hiệu lực cho đến khi được gỡ bằng căn cứ riêng. Không được bật toàn bộ quyền chỉ vì khách hàng đã xác thực thành công.

### 4.3. Tạm ngừng một phần dịch vụ

Khách hàng có thể yêu cầu khóa thẻ, tắt ngân hàng số, ngừng nhận lệnh tự động hoặc dừng một dịch vụ phụ trợ. Cần xác định đây là yêu cầu đối với phương tiện/kênh hay yêu cầu đối với tài khoản gốc. Ví dụ, khóa thẻ không đồng nghĩa đóng tài khoản thanh toán liên kết; tắt API doanh nghiệp không nhất thiết dừng giao dịch tại quầy.

Trước khi áp dụng, kiểm tra giao dịch thẻ đang được cấp phép, lệnh định kỳ, ủy nhiệm thu, lệnh chuyển tiền chờ duyệt và các khoản phí định kỳ. Xử lý giao dịch đã được chấp nhận theo quy tắc của sản phẩm; không tự động hủy toàn bộ lệnh chỉ vì một kênh vừa bị tắt.

### 4.4. Đóng tài khoản theo yêu cầu

Đóng tài khoản là kết thúc quyền sử dụng tài khoản và xử lý các nghĩa vụ còn lại. Trước khi chuyển sang “chờ đóng”, ngân hàng phải xác minh người yêu cầu có quyền đóng tài khoản và kiểm tra các nội dung sau:

- Số dư sổ cái và số dư khả dụng.
- Khoản giữ, phong tỏa, ký quỹ hoặc tài sản bảo đảm.
- Lệnh chuyển tiền, thanh toán, séc, thẻ, ủy nhiệm chi/thu và giao dịch chưa rõ kết quả.
- Phí, lãi, thuế, khoản phải thu và khoản phải trả chưa được xử lý.
- Dư nợ, thấu chi, khoản vay hoặc nghĩa vụ bảo lãnh liên quan theo hợp đồng.
- Tài khoản nhận số dư còn lại và quyền của người yêu cầu chỉ định tài khoản đó.
- Nghĩa vụ cung cấp sao kê, chứng từ, thông báo và lưu trữ hồ sơ.

Không tự động đóng tài khoản có số dư khác 0 bằng cách xóa số dư. Nếu còn tiền, phải xử lý chuyển trả, rút tiền hoặc phương thức khác được phép, ghi nhận bút toán và xác minh người nhận. Nếu còn khoản giữ hoặc giao dịch chưa rõ kết quả, tài khoản có thể ở trạng thái chờ đóng cho đến khi xử lý xong hoặc có phương án được phê duyệt.

Tài khoản thanh toán liên kết với tiền gửi có kỳ hạn, khoản vay, thẻ hoặc dịch vụ khác cần được kiểm tra quan hệ phụ thuộc. Đóng tài khoản thanh toán không tự động tất toán khoản vay hay tiền gửi có kỳ hạn nếu hợp đồng quy định quy trình riêng.

## 5. Chuyển trạng thái do ngân hàng khởi tạo

### 5.1. Không hoạt động do lâu ngày không phát sinh giao dịch

Ngân hàng cần xác định hoạt động nào được tính là giao dịch đủ điều kiện. Giao dịch do khách hàng chủ động, lãi được ghi có, phí định kỳ, bút toán nội bộ hoặc giao dịch điều chỉnh có thể được xử lý khác nhau theo chính sách và quy định áp dụng. Không nên dùng mọi bút toán phát sinh làm bằng chứng rằng khách hàng vẫn chủ động sử dụng tài khoản.

Khi tài khoản đến ngưỡng không hoạt động, cần kiểm tra lịch sử giao dịch, tình trạng khách hàng, khoản giữ và quy định thông báo. Nếu chuyển trạng thái, hệ thống phải ghi rõ ngày bắt đầu tính không hoạt động, giao dịch cuối cùng đủ điều kiện và quy tắc tính kỳ. Cách xử lý phí duy trì hoặc số dư nhỏ phải theo biểu phí và quy định; không tự động trừ hết số dư nếu không có căn cứ.

### 5.2. Hạn chế do KYC hoặc rủi ro

Nếu hồ sơ KYC đến hạn hoặc có thông tin cần xác minh, ngân hàng phải đánh giá mức độ ảnh hưởng và chọn biện pháp phù hợp. Có thể chỉ yêu cầu bổ sung hồ sơ, hạn chế mở sản phẩm mới, tạm dừng một kênh hoặc hạn chế loại giao dịch cụ thể. Việc phong tỏa tiền cần căn cứ riêng.

Khi nghi ngờ gian lận, ngân hàng có thể cần tạm dừng quyền ghi nợ hoặc kênh bị ảnh hưởng để bảo vệ khách hàng. Quyết định cần ghi rõ phạm vi và thời hạn rà soát; phải có quy trình gỡ khi khách hàng đã xác minh thành công hoặc cảnh báo được kết luận không có cơ sở.

### 5.3. Phong tỏa theo căn cứ pháp lý hoặc hợp đồng

Khi nhận được quyết định có thẩm quyền, ngân hàng cần xác minh tính xác thực, đúng khách hàng, tài khoản, số tiền, phạm vi và thời điểm hiệu lực. Nếu chỉ phong tỏa một khoản tiền, phần số dư còn lại có thể tiếp tục được sử dụng nếu căn cứ cho phép. Nếu phong tỏa toàn bộ, phải ngăn các giao dịch làm giảm phần tiền thuộc phạm vi phong tỏa.

Không tự suy diễn nội dung của văn bản. Nếu văn bản không rõ tài khoản, số tiền hoặc thời hạn, phải chuyển cấp pháp chế/đơn vị có thẩm quyền làm rõ theo quy trình. Việc gỡ phong tỏa cũng cần căn cứ giải tỏa hợp lệ; một yêu cầu miệng của khách hàng hoặc việc KYC đã hoàn tất không thay thế căn cứ đó.

## 6. Tác động đến số dư, khoản giữ và bút toán

### 6.1. Số dư sổ cái và số dư khả dụng

- **Số dư sổ cái** là số dư đã được ghi nhận bằng bút toán trên tài khoản.
- **Số dư khả dụng** là số tiền có thể sử dụng sau khi trừ khoản giữ, phong tỏa và các giao dịch đã được dành tiền, đồng thời tính hạn mức thấu chi hợp lệ nếu có.
- **Khoản giữ** làm giảm số dư khả dụng nhưng có thể chưa làm thay đổi số dư sổ cái.
- **Phong tỏa** làm hạn chế sử dụng số tiền theo phạm vi quyết định; cách phản ánh số dư khả dụng tùy sản phẩm và cách hạch toán.

Việc chuyển từ “đang hoạt động” sang “bị hạn chế” không tự tạo bút toán. Nếu không có giao dịch tiền tệ hoặc khoản giữ mới, số dư sổ cái không đổi. Nếu chỉ tạm dừng kênh giao dịch, số dư khả dụng cũng có thể không đổi; khách hàng chỉ mất quyền thực hiện giao dịch qua kênh đó.

### 6.2. Ví dụ chuyển sang hạn chế ghi nợ

Tài khoản công ty có số dư sổ cái 500 triệu đồng, khoản giữ 40 triệu đồng và không có thấu chi. Số dư khả dụng là 460 triệu đồng. Ngân hàng có căn cứ hợp lệ để tạm dừng ghi nợ trong thời gian xác minh một giao dịch đáng ngờ.

- Trạng thái kiểm soát được cập nhật thành hạn chế ghi nợ theo phạm vi quyết định.
- Số dư sổ cái vẫn là 500 triệu đồng.
- Khoản giữ 40 triệu đồng vẫn được theo dõi theo căn cứ riêng; nếu không có thay đổi thì số dư khả dụng về mặt số học vẫn là 460 triệu đồng, nhưng khách hàng không được thực hiện các giao dịch ghi nợ bị hạn chế.
- Khoản tiền ghi có có được tiếp nhận hay không phải theo phạm vi quyết định. Không tự động cho phép hoặc cấm mọi khoản ghi có.

Khi gỡ hạn chế, số dư không tự tăng. Ngân hàng chỉ khôi phục quyền giao dịch tương ứng; số dư tiếp tục phản ánh các bút toán đã phát sinh.

### 6.3. Ví dụ phong tỏa một phần số dư

Tài khoản có số dư sổ cái 800 triệu đồng. Có quyết định phong tỏa 200 triệu đồng và khoản giữ giao dịch khác là 50 triệu đồng. Nếu các khoản này độc lập, không chồng lấn và được phản ánh giảm khả dụng, số dư khả dụng là 550 triệu đồng.

Phong tỏa 200 triệu đồng không phải là ghi nợ 200 triệu đồng cho bên yêu cầu phong tỏa. Ngân hàng phải ghi nhận trạng thái phong tỏa và phạm vi tiền; chỉ ghi nợ khi có nghiệp vụ chuyển giao hoặc xử lý tiền theo căn cứ tiếp theo. Nếu quyết định yêu cầu chuyển tiền hoặc thu giữ, phải có bước phê duyệt và bút toán riêng.

### 6.4. Ví dụ đóng tài khoản có số dư

Tài khoản có số dư sổ cái 120 triệu đồng, không có khoản giữ, không có lệnh chờ. Khách hàng yêu cầu đóng và chỉ định chuyển số dư còn lại sang tài khoản khác cùng chủ sở hữu. Sau khi xác minh thẩm quyền và người thụ hưởng, ngân hàng thực hiện lệnh chuyển 120 triệu đồng theo quy trình.

Bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng ở tài khoản cũ | Nghĩa vụ tiền gửi phải trả khách hàng ở tài khoản nhận | 120.000.000 |

Sau khi giao dịch ghi sổ thành công, số dư tài khoản cũ bằng 0. Ngân hàng hoàn tất bước đóng khi đã xử lý phí/lãi còn lại, xác nhận không có giao dịch chờ và đáp ứng điều kiện sản phẩm. Không được chuyển trạng thái “đã đóng” trước khi xác định giao dịch chuyển số dư đã thành công hoặc có phương án xử lý được phê duyệt.

## 7. Giao dịch đang chờ khi tài khoản chuyển trạng thái

Thời điểm chuyển trạng thái có thể trùng với lúc tài khoản có lệnh đang xử lý. Cần phân loại theo trạng thái giao dịch và mốc thời gian; không xử lý tất cả lệnh như nhau.

| Trạng thái giao dịch | Cách xem xét khi tài khoản bị hạn chế hoặc chờ đóng |
|---|---|
| Chưa khởi tạo | Áp dụng trạng thái/quyền mới; không cho tạo lệnh bị cấm. |
| Đã lập nhưng chưa đủ chữ ký | Kiểm tra quyền người ký tại thời điểm phê duyệt; có thể yêu cầu ký lại hoặc từ chối. |
| Đã đủ chữ ký, chưa ghi sổ | Kiểm tra thời điểm chấp nhận, căn cứ hạn chế và quy tắc sản phẩm; quyết định tiếp tục hoặc dừng có lưu vết. |
| Đã giữ tiền, chưa ghi sổ | Giữ hoặc giải tỏa theo trạng thái giao dịch và căn cứ; không để khoản giữ treo vô thời hạn. |
| Đã ghi nợ, đang gửi thanh toán | Tra cứu cùng mã giao dịch và đối soát với hệ thống thanh toán; không gửi lệnh thay thế. |
| Đã ghi nợ, đối tác chưa xác nhận | Giữ trạng thái chưa rõ kết quả, theo dõi khoản phải trả và không hoàn tiền trước khi xác định. |
| Đã hoàn tất | Giữ lịch sử và bút toán; xử lý sai sót bằng nghiệp vụ điều chỉnh/hoàn có căn cứ nếu phát sinh. |
| Đã thất bại | Giải tỏa khoản giữ nếu có và xử lý phí theo quy định; không ghi nợ tiền gốc nếu giao dịch chưa được thực hiện. |

Một quyết định hạn chế mới cần xác định áp dụng cho lệnh mới, lệnh đã tiếp nhận hay cả lệnh đang xử lý. Không được tự động hủy một lệnh đã ghi sổ chỉ vì tài khoản vừa chuyển trạng thái. Nếu có yêu cầu pháp lý áp dụng hồi tố hoặc dừng một giao dịch cụ thể, phải tuân thủ đúng nội dung và thẩm quyền của yêu cầu đó.

## 8. Phân biệt gửi lại yêu cầu với hai yêu cầu hợp lệ

Khi khách hàng gửi lại yêu cầu khóa, mở khóa hoặc đóng tài khoản do chưa nhận được phản hồi, ngân hàng phải nhận diện đó là lần gửi lại của cùng yêu cầu. Nếu tạo hai yêu cầu độc lập, mỗi yêu cầu phải được đánh giá theo mục đích và trạng thái riêng.

### 8.1. Gửi lại cùng yêu cầu chuyển trạng thái

Khách hàng gửi yêu cầu R-100 đóng tài khoản. Ngân hàng đã tiếp nhận và chuyển tài khoản sang “chờ đóng”, nhưng phản hồi về kênh số bị mất. Khách hàng gửi lại R-100 với cùng mã tham chiếu và nội dung.

Kết quả đúng:

- Tra cứu yêu cầu gốc R-100 và trả trạng thái đã có.
- Không tạo thêm một hồ sơ đóng tài khoản độc lập.
- Không thực hiện chuyển số dư hoặc thu phí đóng tài khoản lần thứ hai.
- Không lặp lại các hành động như hủy lệnh định kỳ hoặc gỡ liên kết dịch vụ.
- Nếu yêu cầu gốc chưa hoàn tất, tiếp tục theo dõi cùng hồ sơ và trả trạng thái chờ.

### 8.2. Hai yêu cầu độc lập

Nếu khách hàng gửi R-101 yêu cầu khóa thẻ và R-102 yêu cầu đóng tài khoản, đây là hai hành động khác nhau. Khóa thẻ có thể hoàn tất ngay; đóng tài khoản vẫn cần kiểm tra số dư, khoản giữ và nghĩa vụ. Không gộp hai yêu cầu vì chúng cùng liên quan một tài khoản.

Tương tự, hai yêu cầu độc lập từ hai chủ thể có thẩm quyền khác nhau có thể cần thẩm định riêng. Nếu hai yêu cầu xung đột, ví dụ một người yêu cầu đóng và người khác yêu cầu khôi phục, ngân hàng phải xác minh cơ chế đại diện, thời điểm tiếp nhận và thẩm quyền của từng yêu cầu trước khi thay đổi trạng thái.

| Dấu hiệu | Gửi lại cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Mã tham chiếu | Cùng mã gốc | Mỗi yêu cầu có mã riêng |
| Nội dung | Phải khớp nội dung ban đầu | Có thể là hai hành động khác nhau hoặc hai ý định riêng biệt |
| Hồ sơ xử lý | Tiếp tục một hồ sơ và trả trạng thái hiện tại | Mỗi yêu cầu có kết quả và lịch sử riêng |
| Tác động tài khoản | Không lặp hành động đã thực hiện | Mỗi hành động được áp dụng nếu đủ điều kiện |
| Bút toán | Không lặp khoản thu/chuyển số dư | Chỉ phát sinh bút toán nếu từng yêu cầu có nghiệp vụ tiền hợp lệ |

## 9. Đóng tài khoản và xử lý các quan hệ liên quan

### 9.1. Điều kiện hoàn tất đóng

Tài khoản chỉ được chuyển sang “đã đóng” khi đáp ứng các điều kiện áp dụng:

- Người yêu cầu có thẩm quyền và yêu cầu không bị rút hoặc thay thế.
- Số dư đã được thanh toán, chuyển trả hoặc xử lý theo phương thức hợp lệ.
- Khoản giữ, phong tỏa, ký quỹ và tranh chấp đã được giải quyết hoặc có căn cứ cho phép tiếp tục quy trình.
- Giao dịch đang chờ đã hoàn tất, thất bại hoặc được xử lý theo phương án được phê duyệt.
- Phí, lãi, thuế và khoản phải thu/phải trả được xác định và hạch toán.
- Liên kết với thẻ, ngân hàng số, lệnh định kỳ, tài khoản thu nợ và sản phẩm khác đã được xử lý.
- Chứng từ đóng, thông báo và dữ liệu lưu trữ được tạo theo quy định.

Một số sản phẩm có thể cho phép đóng tài khoản kỹ thuật trong khi nghĩa vụ khác tiếp tục ở một hợp đồng riêng. Trường hợp đó cần ghi rõ quan hệ nào đã đóng, quan hệ nào còn hiệu lực và tài khoản thay thế dùng để thu nợ hoặc nhận hoàn trả.

### 9.2. Đóng tài khoản không đồng nghĩa xóa lịch sử

Sau khi đóng, ngân hàng vẫn cần tra cứu được thông tin định danh, lịch sử số dư, giao dịch, phí, lãi, khiếu nại, quyết định hạn chế và bằng chứng đóng trong thời hạn lưu trữ áp dụng. Không xóa bút toán hoặc lịch sử chỉ vì tài khoản không còn hoạt động.

Nếu khách hàng yêu cầu sao kê sau khi đóng, ngân hàng xử lý theo quy trình cung cấp chứng từ và xác minh người yêu cầu. Nếu phát sinh hoàn tiền hoặc giao dịch trả về sau khi đóng, phải có quy tắc xử lý tài khoản đã đóng, ví dụ chuyển sang tài khoản nhận thay thế hoặc khoản phải trả chờ khách hàng; không tự mở lại tài khoản cũ mà không qua quy trình.

### 9.3. Tài khoản tiền gửi và tài khoản tín dụng

Không áp dụng máy móc quy tắc đóng tài khoản thanh toán cho mọi sản phẩm:

- **Tiền gửi có kỳ hạn:** tất toán trước hạn, tái tục, trả lãi và phí phụ thuộc hợp đồng tiền gửi. Yêu cầu đóng tài khoản thanh toán liên kết không tự động tất toán tiền gửi.
- **Khoản vay:** tài khoản giải ngân/thu nợ có thể còn cần thiết trong thời gian khoản vay tồn tại. Đóng một tài khoản thanh toán không đồng nghĩa khoản vay đã tất toán.
- **Thẻ tín dụng:** khóa thẻ, đóng thẻ và đóng tài khoản thanh toán liên kết là các nghiệp vụ khác nhau; dư nợ, giao dịch chờ quyết toán và phí cần xử lý riêng.
- **Tài khoản ký quỹ:** việc giải tỏa phụ thuộc điều kiện bảo đảm và xác nhận nghĩa vụ đã hoàn tất; không giải tỏa chỉ vì khách hàng yêu cầu đóng.

## 10. Ngoại lệ và kiểm soát sai lệch

| Tình huống | Kiểm soát | Kết quả mong đợi |
|---|---|---|
| Yêu cầu đóng do người không có thẩm quyền gửi | Đối chiếu hồ sơ đại diện, ủy quyền và cơ chế ký | Từ chối hoặc yêu cầu bổ sung; không chuyển sang chờ đóng. |
| Tài khoản còn số dư nhưng khách hàng yêu cầu đóng ngay | Xác minh người nhận và phương thức xử lý số dư | Chuyển trả/rút tiền có chứng từ; không xóa số dư. |
| Tài khoản có khoản giữ hoặc phong tỏa | Xác định căn cứ, số tiền và thời hạn | Không đóng hoàn tất khi còn điều kiện ngăn cản; chuyển cấp nếu cần. |
| Có lệnh thanh toán chưa rõ kết quả | Tra cứu mã gốc và đối soát đối tác | Giữ trạng thái chờ; không gửi lại mã mới hoặc hoàn tiền trước khi xác định. |
| Tài khoản không hoạt động nhưng có lãi ghi có | Phân biệt giao dịch khách hàng chủ động và bút toán tự động theo chính sách | Tính thời gian không hoạt động đúng quy tắc; không tự reset kỳ nếu không đủ điều kiện. |
| Có quyết định phong tỏa một phần tiền | Đối chiếu số tiền và phạm vi văn bản | Chỉ hạn chế phần thuộc phạm vi; phần còn lại xử lý theo căn cứ. |
| Khách hàng yêu cầu gỡ phong tỏa | Kiểm tra văn bản giải tỏa và cấp phê duyệt | Không gỡ chỉ dựa trên yêu cầu khách hàng hoặc hoàn tất KYC. |
| Gửi lại yêu cầu đóng do mất phản hồi | Tra cứu mã yêu cầu và trạng thái hiện tại | Không lặp chuyển số dư, phí hoặc thao tác đóng. |
| Hai yêu cầu xung đột | Kiểm tra người gửi, thẩm quyền, thời điểm và trạng thái đã thực hiện | Chuyển thẩm định; không áp dụng yêu cầu đến sau một cách tự động. |
| Đã đóng nhưng phát sinh khoản hoàn tiền | Áp dụng quy trình xử lý tiền đến tài khoản đóng | Ghi nhận khoản phải trả hoặc chuyển theo chỉ dẫn hợp lệ; lưu tham chiếu. |
| Hệ thống cập nhật trạng thái nhưng quyền giao dịch chưa đồng bộ | Đối chiếu quyết định, trạng thái và quyền thực tế trên các kênh | Không thông báo hoàn tất cho đến khi các quyền liên quan phản ánh đúng. |
| Phí đóng tài khoản bị thu sai hoặc lặp | Đối chiếu biểu phí, báo giá/điều khoản và bút toán gốc | Hoàn/đảo phần sai theo phê duyệt; không xóa lịch sử thu. |

## 11. Tải cao, độ trễ và đối soát cuối ngày

Khi có nhiều yêu cầu đóng/mở lại hoặc nhiều quyết định hạn chế cùng lúc, ngân hàng phải duy trì tính nhất quán giữa trạng thái tài khoản, quyền giao dịch, số dư và lịch sử quyết định. Một tài khoản không được vừa hiển thị “đã đóng” vừa chấp nhận lệnh chuyển tiền mới trên một kênh khác.

### 11.1. Yêu cầu độ trễ

- Xác định SLA riêng cho tiếp nhận yêu cầu, xác minh thẩm quyền, phê duyệt, áp dụng trạng thái và đồng bộ quyền trên các kênh.
- Theo dõi P95/P99 theo loại yêu cầu: kích hoạt, khôi phục, hạn chế, phong tỏa, đóng và gỡ hạn chế.
- Đo tỷ lệ yêu cầu tồn đọng, tuổi tồn đọng, số yêu cầu quá hạn và thời gian từ phê duyệt đến khi quyền thực tế được áp dụng.
- Ưu tiên yêu cầu pháp lý/khẩn cấp theo quy trình; không bỏ qua bước xác minh đối tượng, phạm vi và người phê duyệt.
- Nếu một kênh chưa nhận được cập nhật trạng thái, phải thể hiện kết quả chưa đồng bộ và có cơ chế ngăn giao dịch trái với quyết định đã có hiệu lực.

Mục tiêu thời gian cụ thể phải theo SLA và quy định của ngân hàng. Không dùng một mốc chung cho yêu cầu khóa kênh khẩn cấp, đóng tài khoản có nhiều nghĩa vụ và khôi phục tài khoản không hoạt động.

### 11.2. Tính đúng của số dư và quyền

Trong tải cao, phải bảo đảm:

- Một yêu cầu gửi lại cùng mã không tạo thêm lần chuyển trạng thái hoặc lần thu phí.
- Hai yêu cầu độc lập được xử lý riêng và kiểm tra xung đột theo thứ tự hiệu lực.
- Không chấp nhận lệnh ghi nợ sau thời điểm hạn chế có hiệu lực nếu lệnh thuộc phạm vi bị cấm.
- Lệnh đã được chấp nhận trước đó được xử lý theo quy tắc chuyển tiếp và căn cứ, không bị hủy tùy tiện.
- Khoản giữ và phong tỏa không bị áp dụng hai lần; phần số dư khả dụng được tính chính xác.
- Đóng tài khoản chỉ hoàn tất khi điều kiện số dư và giao dịch chờ đã được xác nhận.
- Mọi bút toán chuyển số dư, thu phí, hoàn phí hoặc giải tỏa có mã tham chiếu và cân bằng.

### 11.3. Đối soát cuối ngày

Đối soát cần so sánh ít nhất bốn lớp:

1. Yêu cầu của khách hàng hoặc sự kiện ngân hàng dùng để khởi tạo chuyển trạng thái.
2. Quyết định/phê duyệt, thời điểm hiệu lực và lịch sử trạng thái tài khoản.
3. Quyền giao dịch thực tế trên từng kênh và phạm vi khoản giữ/phong tỏa.
4. Lệnh giao dịch, bút toán sổ cái, số dư khả dụng và trạng thái thanh toán bên ngoài.

Sai lệch điển hình gồm đã phê duyệt đóng nhưng tài khoản vẫn nhận lệnh mới; đã gỡ hạn chế nhưng kênh số chưa mở; đã phong tỏa nhưng số dư khả dụng chưa giảm đúng; đã chuyển số dư nhưng tài khoản cũ vẫn hiển thị tiền; hoặc lệnh đã ghi nợ nhưng trạng thái thanh toán chưa rõ. Mỗi sai lệch cần có mã tài khoản, mã yêu cầu, mã giao dịch, số tiền, thời điểm, trạng thái, người phụ trách và thời hạn xử lý.

Không tạo bút toán điều chỉnh chỉ để làm cho trạng thái và số dư trông khớp. Cần xác định sự kiện kinh tế thực tế, trạng thái giao dịch và căn cứ phê duyệt trước khi sửa sai. Giao dịch chưa rõ kết quả phải được theo dõi riêng đến khi có bằng chứng cuối cùng.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng để kiểm tra quy tắc chuyển trạng thái. Tên trạng thái, thời hạn không hoạt động, SLA, phí và điều kiện đóng phải được cấu hình theo chính sách và quy định áp dụng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| ACC-01 | Tài khoản chờ kích hoạt, khách hàng hoàn tất hồ sơ và thẩm quyền | Chuyển sang đang hoạt động; chỉ bật đúng quyền của sản phẩm đã đăng ký. |
| ACC-02 | Tài khoản chờ kích hoạt nhưng thiếu chứng từ bắt buộc | Không kích hoạt; ghi rõ tài liệu thiếu và trạng thái chờ bổ sung. |
| ACC-03 | Tài khoản không hoạt động, khách hàng xác thực và yêu cầu khôi phục | Khôi phục trạng thái không hoạt động; giữ nguyên hạn chế độc lập còn hiệu lực. |
| ACC-04 | Tài khoản đang hoạt động, ngân hàng tạm dừng riêng kênh ngân hàng số | Kênh số bị ngăn theo phạm vi; quyền tại kênh khác không đổi nếu không thuộc quyết định. |
| ACC-05 | Tài khoản có số dư sổ cái 500 triệu, khoản giữ 40 triệu; chuyển sang hạn chế ghi nợ | Số dư sổ cái vẫn 500 triệu, số dư khả dụng theo khoản giữ là 460 triệu; không tạo bút toán chỉ do đổi trạng thái. |
| ACC-06 | Có căn cứ phong tỏa 200 triệu trên tài khoản 800 triệu, khoản giữ khác 50 triệu | Phần khả dụng còn 550 triệu nếu hai khoản độc lập và được trừ khả dụng; không ghi nợ 200 triệu chỉ do phong tỏa. |
| ACC-07 | Yêu cầu đóng được gửi bởi người không có quyền đóng | Từ chối/yêu cầu bổ sung; tài khoản không chuyển sang chờ đóng. |
| ACC-08 | Khách hàng yêu cầu đóng tài khoản còn số dư 120 triệu, không có khoản giữ | Chuyển số dư theo chỉ dẫn hợp lệ, ghi bút toán; chỉ đóng sau khi hoàn tất điều kiện. |
| ACC-09 | Tài khoản có khoản giữ hoặc phong tỏa chưa được giải quyết | Không chuyển sang đã đóng nếu điều kiện sản phẩm/căn cứ không cho phép; giữ trạng thái chờ và lý do. |
| ACC-10 | Tài khoản có lệnh chuyển tiền đã ghi nợ nhưng đối tác chưa xác nhận | Giữ trạng thái chờ đối soát; không gửi lại lệnh mới hoặc hoàn tiền trước khi xác định. |
| ACC-11 | Tài khoản đang chờ đóng nhận được yêu cầu gửi lại cùng mã R-100 | Trả trạng thái hồ sơ gốc; không lặp thao tác chuyển số dư hoặc thu phí. |
| ACC-12 | Khách hàng gửi R-101 khóa thẻ và R-102 đóng tài khoản | Hai yêu cầu được xử lý độc lập; khóa thẻ không tự đóng tài khoản. |
| ACC-13 | Quyết định hạn chế có hiệu lực từ ngày 10, ngân hàng nhận thông tin ngày 12 | Lưu riêng ngày hiệu lực/ngày nhận/ngày áp dụng; xử lý giao dịch theo căn cứ và mốc thời gian. |
| ACC-14 | Gỡ hạn chế ghi nợ nhưng còn quyết định phong tỏa | Chỉ gỡ hạn chế ghi nợ thuộc quyết định; phong tỏa vẫn có hiệu lực. |
| ACC-15 | Tài khoản đã đóng nhận được khoản hoàn tiền từ giao dịch cũ | Đưa vào quy trình xử lý tiền đến tài khoản đóng; không tự mở lại tài khoản. |
| ACC-16 | Tài khoản tiền gửi có kỳ hạn liên kết với tài khoản thanh toán được yêu cầu đóng | Không tự động tất toán tiền gửi; xử lý theo điều khoản tiền gửi và quan hệ liên kết. |
| ACC-17 | Hai yêu cầu đóng và khôi phục xung đột được gửi bởi hai người khác nhau | Xác minh thẩm quyền và thời điểm; chuyển cấp nếu chưa rõ; không áp dụng tùy tiện yêu cầu đến sau. |
| ACC-18 | Đã phê duyệt hạn chế nhưng một kênh vẫn chấp nhận lệnh thuộc phạm vi cấm | Phát hiện sai lệch đồng bộ, ngăn giao dịch theo quyết định và ghi nhận sự cố. |
| ACC-19 | Nhiều yêu cầu trạng thái đến đồng thời trên cùng tài khoản | Xử lý theo thứ tự hiệu lực và quy tắc xung đột; không ghi nhận hai trạng thái đích mâu thuẫn. |
| ACC-20 | Tải cao với yêu cầu khóa/mở/đóng | Báo cáo P95/P99 theo SLA; trạng thái, quyền và số dư vẫn nhất quán, không áp dụng lặp. |
| ACC-21 | Tài khoản đã đóng, khách hàng gửi lại cùng yêu cầu đóng | Trả kết quả đóng đã có; không thu phí hoặc chuyển số dư lần hai. |
| ACC-22 | Đối soát cuối ngày phát hiện tài khoản đã chuyển trạng thái nhưng số dư/khoản giữ chưa phản ánh đúng | Tạo sai lệch có người xử lý và thời hạn; không tự điều chỉnh khi chưa xác định nguyên nhân. |

### 12.1. Ví dụ nghiệm thu xuyên suốt

Tài khoản thanh toán của Công ty Hòa Bình có số dư sổ cái 300 triệu đồng, khoản giữ 20 triệu đồng và số dư khả dụng 280 triệu đồng. Người đại diện đã đăng ký hợp lệ gửi yêu cầu đóng tài khoản và chỉ định chuyển số dư còn lại sang tài khoản khác cùng chủ sở hữu. Trước khi xử lý xong, một lệnh chuyển tiền 50 triệu đồng đã được ghi nợ nhưng phản hồi từ hệ thống thanh toán chưa rõ kết quả.

1. Ngân hàng xác minh yêu cầu đóng và chuyển tài khoản sang “chờ đóng”; không ghi nhận “đã đóng” ngay.
2. Lệnh 50 triệu đồng được tra cứu theo mã gốc. Nếu đã ghi nợ, ngân hàng không gửi lại bằng mã mới và không hoàn tiền trước khi xác định kết quả bên ngoài.
3. Khoản giữ 20 triệu đồng được kiểm tra theo căn cứ và giao dịch liên quan; không tự động giải tỏa chỉ vì khách hàng yêu cầu đóng.
4. Sau khi lệnh 50 triệu đồng được xác định thành công, số dư sổ cái còn 250 triệu đồng. Nếu khoản giữ 20 triệu đồng vẫn còn hiệu lực, số dư khả dụng là 230 triệu đồng.
5. Khi khoản giữ được giải tỏa hợp lệ và không còn phí/lãi hoặc nghĩa vụ khác, ngân hàng chuyển số dư còn lại theo chỉ dẫn hợp lệ. Nếu chuyển 250 triệu đồng sau khi khoản giữ đã được giải tỏa, bút toán phải ghi nợ tài khoản cũ và ghi có tài khoản nhận đúng 250 triệu đồng.
6. Chỉ sau khi giao dịch chuyển số dư thành công, không còn giao dịch chờ và các điều kiện đóng đã hoàn tất, tài khoản mới được chuyển sang “đã đóng”.

Nghiệm thu cần đối chiếu được yêu cầu đóng, quyền người đại diện, mã lệnh 50 triệu đồng, khoản giữ, bút toán, số dư ở từng mốc và giao dịch chuyển số dư cuối cùng. Không chỉ kiểm tra trường trạng thái cuối cùng.

## 13. Checklist vận hành chuyển trạng thái

Trước khi hoàn tất một yêu cầu chuyển trạng thái, người xử lý cần xác nhận:

- [ ] Đã xác định đúng nguồn yêu cầu: khách hàng hay ngân hàng/căn cứ pháp lý.
- [ ] Đã xác minh đúng tài khoản, chủ sở hữu và người yêu cầu có thẩm quyền.
- [ ] Đã ghi rõ trạng thái hiện tại, trạng thái đích và lý do chuyển.
- [ ] Đã xác định phạm vi ghi nợ, ghi có, kênh, số tiền và thời hạn bị hạn chế.
- [ ] Đã lưu ngày hiệu lực, ngày tiếp nhận và thời điểm áp dụng thực tế.
- [ ] Đã rà soát số dư sổ cái, số dư khả dụng, khoản giữ, phong tỏa và hạn mức.
- [ ] Đã kiểm tra giao dịch chờ, lệnh đã ghi sổ nhưng chưa quyết toán và các yêu cầu liên quan.
- [ ] Đã xử lý phí, lãi, dư nợ, thẻ, tiền gửi và các sản phẩm liên kết theo đúng điều kiện.
- [ ] Đã có phê duyệt cần thiết và lịch sử người thực hiện/người phê duyệt.
- [ ] Đã xác minh trạng thái và quyền thực tế trên các kênh sau khi cập nhật.
- [ ] Đã đối soát bút toán và số dư; không tạo bút toán chỉ để phản ánh đổi trạng thái.
- [ ] Đã thông báo kết quả và lưu chứng từ theo quy định.

Mọi trạng thái, hạn chế, phí và điều kiện đóng cần được đối chiếu với hợp đồng sản phẩm, quy định pháp luật và chính sách ngân hàng hiện hành. Khi căn cứ chưa đủ hoặc kết quả giao dịch chưa rõ, giữ trạng thái chờ xử lý, nêu rõ dữ liệu còn thiếu và chuyển đúng cấp; không đánh dấu hoàn tất chỉ vì yêu cầu đã được tiếp nhận.
