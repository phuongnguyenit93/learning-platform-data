# Người phê duyệt thay đổi quyền khi lệnh còn tồn tại

Trong ngân hàng doanh nghiệp, một lệnh thanh toán có thể được lập và gửi duyệt theo ma trận người lập/người kiểm soát/người phê duyệt. Trong lúc lệnh còn chờ xử lý, quyền của một người phê duyệt có thể thay đổi do hết ủy quyền, bị thu hồi, đổi vai trò, giảm hạn mức, thay người đại diện hoặc thay đổi danh sách người được ký. Ngân hàng phải xác định lệnh nào còn được tiếp tục, lượt duyệt nào còn hiệu lực, ai được thay thế và khi nào phải duyệt lại.

Không được chỉ nhìn quyền hiện tại của người dùng rồi ghi đè lịch sử lệnh. Cần lưu quyền và ma trận phê duyệt theo phiên bản, thời điểm hiệu lực; lưu từng hành động phê duyệt như một sự kiện; và áp dụng quy tắc chuyển tiếp cho lệnh đang tồn tại. Việc thu hồi quyền thường ngăn người đó thực hiện hành động mới sau thời điểm hiệu lực, nhưng không mặc nhiên xóa một lượt duyệt đã được thực hiện hợp lệ trước đó. Lượt duyệt cũ có được giữ hay phải xác nhận lại phụ thuộc thỏa thuận, nội dung quyết định thay đổi và chính sách áp dụng cho lệnh đang chờ.

## 1. Phân biệt quyền phê duyệt và trạng thái lệnh

Quyền phê duyệt là quyền của một chủ thể được chấp thuận một loại giao dịch trong một phạm vi, hạn mức và thời gian cụ thể. Trạng thái lệnh phản ánh lệnh đã đi đến đâu trong vòng đời xử lý. Hai khái niệm này liên quan nhưng không thay thế nhau.

| Khái niệm | Nội dung cần quản lý |
|---|---|
| Người phê duyệt | Người có danh tính được xác minh và được chỉ định trong ma trận. |
| Vai trò | Approver, Checker, người duyệt cấp cao hoặc vai trò tương ứng trong thỏa thuận. |
| Phạm vi quyền | Pháp nhân, tài khoản, loại giao dịch, đồng tiền, người thụ hưởng và hành động được phép. |
| Hạn mức phê duyệt | Giá trị mỗi lệnh, tổng hạn mức trong ngày/kỳ và ngưỡng phải có thêm cấp duyệt. |
| Ủy quyền | Căn cứ pháp lý/nội bộ cho phép người đó đại diện hoặc phê duyệt. |
| Ma trận phê duyệt | Quy tắc số người, cấp, nhóm và điều kiện tách biệt cần đạt. |
| Phiên bản quyền | Tập quyền có hiệu lực tại một khoảng thời gian xác định. |
| Lượt phê duyệt | Hành động cụ thể của một người trên một phiên bản/nội dung lệnh. |
| Trạng thái lệnh | Nháp, đã gửi duyệt, duyệt một phần, đủ duyệt, chờ thực hiện, đã ghi nợ, hoàn tất, từ chối, hủy hoặc chờ tra soát. |

Ví dụ: lệnh có thể đang ở trạng thái “đã duyệt một phần” dù người duyệt đầu tiên vừa bị thu hồi quyền. Lượt duyệt trước đó vẫn là một sự kiện lịch sử; việc lệnh có thể tiếp tục hay cần duyệt lại phải được xác định theo ngày hiệu lực thu hồi và quy tắc chuyển tiếp.

## 2. Những thay đổi quyền có thể xảy ra khi lệnh còn tồn tại

Không phải mọi thay đổi đều có cùng tác động. Cần xác định chính xác quyền nào thay đổi, chủ thể nào bị ảnh hưởng và hành động nào bị ngăn sau thời điểm hiệu lực.

| Loại thay đổi | Ví dụ | Tác động cần đánh giá |
|---|---|---|
| Thu hồi toàn bộ quyền | Người duyệt nghỉ việc hoặc doanh nghiệp thu hồi ủy quyền. | Không nhận lượt duyệt mới từ người đó sau thời điểm hiệu lực; rà soát lệnh đang chờ. |
| Tạm khóa/đình chỉ | Có dấu hiệu rủi ro hoặc cần xác minh lại. | Tạm dừng hành động mới; xác định có giữ, chuyển người duyệt hay hủy lệnh. |
| Hết hạn ủy quyền | Văn bản ủy quyền hết hạn. | Không chấp nhận phê duyệt sau ngày/giờ hết hạn. |
| Giảm hạn mức | Người duyệt chỉ còn quyền duyệt đến 100 triệu thay vì 500 triệu. | Lệnh chưa được duyệt có thể cần người cấp cao hơn; đánh giá lệnh đã được duyệt theo quy tắc hiệu lực. |
| Thu hẹp phạm vi | Không còn được duyệt ngoại tệ hoặc tài khoản cụ thể. | Không cho duyệt lệnh mới nằm ngoài phạm vi; các lệnh đang chờ cần định tuyến lại. |
| Đổi vai trò | Chuyển từ Approver sang Viewer hoặc Maker. | Vai trò mới không được dùng để hoàn tất lượt duyệt cũ nếu không có quyền tương ứng. |
| Thay người đại diện/người ký | Doanh nghiệp cập nhật danh sách người ký. | Kiểm tra hiệu lực văn bản mới, thời điểm ngân hàng chấp nhận và các lệnh đang chờ. |
| Thay ma trận phê duyệt | Từ một người duyệt sang hai người duyệt. | Xác định áp dụng ma trận cũ hay mới cho từng lệnh đang tồn tại. |
| Thay nhóm người duyệt | Một người rời nhóm, người khác được bổ sung. | Tính lại khả năng đạt quorum; không đếm một người hai lần. |
| Tạm dừng dịch vụ/kênh | Doanh nghiệp khóa Internet Banking hoặc ngân hàng đình chỉ kênh. | Không tiếp tục hành động qua kênh bị dừng; xử lý lệnh theo trạng thái hiện tại. |

Quyết định thay đổi quyền cần ghi rõ có áp dụng cho lệnh đã lập/chờ duyệt hay chỉ áp dụng cho lệnh tạo mới. Nếu văn bản không nói rõ, không tự suy diễn rằng mọi phê duyệt cũ đều bị hủy hoặc mọi lệnh cũ được miễn kiểm tra.

## 3. Phân biệt các mốc thời gian

Quyền có thể được yêu cầu thay đổi vào một ngày nhưng chỉ có hiệu lực sau khi ngân hàng xác minh và cập nhật. Lệnh có thể được tạo, duyệt và thực hiện ở những thời điểm khác nhau. Phải lưu từng mốc riêng.

| Mốc | Ý nghĩa |
|---|---|
| Ngày khách hàng gửi yêu cầu thay đổi | Thời điểm ngân hàng tiếp nhận yêu cầu thu hồi/đổi người/đổi hạn mức. |
| Ngày nhận đủ hồ sơ | Thời điểm đủ tài liệu để xác minh thay đổi. |
| Ngày ngân hàng xác minh/chấp nhận | Thời điểm hoàn tất kiểm tra tính hợp lệ theo quy trình. |
| Ngày phê duyệt thay đổi | Thời điểm người có thẩm quyền của ngân hàng/khách hàng chấp thuận. |
| Ngày hiệu lực quyền mới | Mốc bắt đầu áp dụng quyền mới hoặc chấm dứt quyền cũ. |
| Thời điểm lập lệnh | Thời điểm lệnh được tạo và lưu nội dung ban đầu. |
| Thời điểm gửi duyệt | Thời điểm lệnh đi vào quy trình phê duyệt. |
| Thời điểm từng người duyệt | Thời điểm mỗi lượt phê duyệt được ghi nhận. |
| Thời điểm đủ phê duyệt | Thời điểm lệnh đạt quorum theo ma trận. |
| Thời điểm ghi nợ/thực hiện | Thời điểm ngân hàng thực hiện bút toán hoặc gửi thanh toán. |

Không dùng ngày khách hàng gửi yêu cầu thu hồi làm thời điểm tự động vô hiệu quyền nếu quy trình yêu cầu xác minh và có ngày hiệu lực khác. Ngược lại, khi văn bản hợp lệ quy định thu hồi có hiệu lực ngay tại thời điểm cụ thể, hệ thống không được tiếp tục nhận lượt duyệt mới sau thời điểm đó chỉ vì tác vụ cập nhật danh sách người dùng chạy chậm.

## 4. Quy tắc xác định quyền tại từng hành động

Mỗi hành động phải được kiểm tra theo quyền có hiệu lực tại thời điểm hành động đó, đồng thời tuân theo quy tắc chuyển tiếp của lệnh.

| Hành động | Kiểm tra quyền cần áp dụng |
|---|---|
| Tạo lệnh | Người lập có quyền trên tài khoản, dịch vụ, loại giao dịch và hạn mức tại thời điểm lập. |
| Gửi duyệt | Người gửi có quyền gửi lệnh; nội dung lệnh và ma trận được xác định. |
| Phê duyệt | Người duyệt có quyền, đúng phạm vi, hạn mức và ủy quyền tại thời điểm duyệt. |
| Sửa lệnh | Người sửa có quyền; thay đổi nội dung có thể làm mất hiệu lực các lượt duyệt bị ảnh hưởng. |
| Chuyển người duyệt | Người thay thế thuộc danh sách/nhóm được phép và có hạn mức phù hợp. |
| Thực hiện/ghi nợ | Lệnh có đủ phê duyệt hợp lệ, tài khoản và điều kiện thanh toán còn đạt tại thời điểm thực hiện. |
| Hủy lệnh | Người hủy có quyền hủy ở trạng thái hiện tại; không dùng quyền hủy để đảo bút toán đã ghi sổ. |

Một người có quyền duyệt khi lệnh được tạo nhưng mất quyền trước khi thực hiện không được tự động tiếp tục phê duyệt ở thời điểm sau. Một lượt duyệt đã được ghi nhận hợp lệ trước khi quyền mất hiệu lực không bị xóa khỏi lịch sử; việc có cần duyệt lại hay không phải theo quy tắc áp dụng cho lệnh đang tồn tại.

## 5. Trạng thái lệnh và cách xử lý khi quyền thay đổi

Trạng thái lệnh là căn cứ đầu tiên để xác định hành động tiếp theo.

| Trạng thái khi quyền thay đổi | Cách xử lý nghiệp vụ |
|---|---|
| Nháp/chưa gửi | Người lập có thể tiếp tục nếu còn quyền; nếu quyền bị thu hồi thì khóa gửi hoặc chuyển người lập theo quy trình. |
| Đã gửi duyệt, chưa ai duyệt | Gỡ người duyệt không còn quyền khỏi danh sách xử lý; định tuyến người thay thế hoặc giữ lệnh chờ. |
| Đã duyệt một phần | Giữ lịch sử lượt duyệt đã hợp lệ; xác định quorum còn thiếu và người thay thế có thể hoàn tất. |
| Đã đủ duyệt, chờ thực hiện | Kiểm tra quy tắc duy trì hiệu lực phê duyệt và điều kiện thực hiện; có thể cần xác nhận lại nếu thay đổi quyền ảnh hưởng trực tiếp đến lệnh. |
| Đang xử lý/đã gửi thanh toán | Không sửa quyền để thay đổi ngược giao dịch đang chạy; tra cứu trạng thái thanh toán và xử lý theo kết quả. |
| Đã ghi nợ/đã hoàn tất | Giữ nguyên dấu vết; việc thu hồi quyền sau đó không tự đảo giao dịch đã hoàn tất. |
| Bị từ chối/hủy/hết hạn | Không khôi phục lệnh chỉ bằng cách cấp lại quyền; cần lập lại hoặc mở lại theo quy tắc. |
| Chưa rõ kết quả | Tra soát mã lệnh và trạng thái ghi nợ/ghi có; không gửi lệnh thay thế chỉ vì quyền đã thay đổi. |

Không đánh dấu toàn bộ lệnh là “đã duyệt” chỉ vì người duyệt cũ đã có quyền tại lúc tạo lệnh. Cũng không xóa lượt duyệt đã thực hiện hợp lệ chỉ vì người đó bị thu hồi quyền sau đó.

## 6. Hiệu lực của lượt duyệt đã được thực hiện trước khi thu hồi quyền

Đây là điểm cần được quy định rõ trong thỏa thuận dịch vụ và chính sách phê duyệt. Có ba cách xử lý thường gặp; ngân hàng phải chọn và công bố cách áp dụng cho từng loại thay đổi.

| Cách xử lý | Quy tắc | Khi phù hợp |
|---|---|---|
| Giữ lượt duyệt đã hợp lệ | Lượt duyệt được thực hiện khi quyền còn hiệu lực tiếp tục được tính; quyền mới chỉ ảnh hưởng hành động sau thời điểm hiệu lực. | Thay đổi nhân sự thông thường, không có yêu cầu thu hồi hiệu lực phê duyệt đã cấp. |
| Yêu cầu xác nhận lại lệnh đang chờ | Lệnh chưa thực hiện phải được một người có quyền hiện tại xác nhận lại; lượt cũ vẫn được lưu nhưng không đủ để thực hiện. | Thay đổi người đại diện/ủy quyền có ảnh hưởng đến lệnh chưa thanh toán hoặc chính sách yêu cầu tái xác nhận. |
| Hủy hiệu lực phê duyệt còn chờ | Các lượt duyệt của người bị thu hồi bị loại khỏi quorum cho lệnh chưa thực hiện; phải duyệt lại bởi người hợp lệ. | Quyết định thu hồi nêu rõ áp dụng cho các lệnh đang chờ hoặc có sự kiện rủi ro cần chặn. |

Không áp dụng hồi tố một cách âm thầm. Nếu một lượt duyệt bị vô hiệu đối với lệnh chưa thực hiện, phải lưu căn cứ, người quyết định, thời điểm và trạng thái trước/sau. Giao dịch đã ghi sổ chỉ được sửa/đảo bằng quy trình riêng có căn cứ; thay đổi quyền không tự tạo bút toán đảo.

## 7. Ma trận phê duyệt thay đổi trong khi lệnh đang chờ

Khi ma trận thay đổi, phải xác định lệnh đang tồn tại theo phiên bản nào và có điều khoản chuyển tiếp hay không.

| Tình huống | Câu hỏi phải trả lời |
|---|---|
| Tăng số người duyệt | Lệnh đã gửi theo ma trận cũ có cần thêm lượt duyệt theo ma trận mới không? |
| Giảm số người duyệt | Có được hoàn tất theo ma trận cũ hay cần áp dụng ma trận mới cho lệnh chưa đủ duyệt? |
| Thay ngưỡng tiền | Lệnh đang chờ có vượt ngưỡng mới không; có cần thêm cấp duyệt? |
| Thay nhóm approver | Người đã duyệt có còn thuộc nhóm được tính cho quorum không? |
| Thay nguyên tắc tách biệt | Người lập có bị cấm duyệt lệnh đang chờ dù trước đó ma trận cho phép không? |
| Thay người đại diện | Các lượt duyệt trước thời điểm ngân hàng chấp nhận thay đổi có còn được tính không? |
| Đổi phạm vi tài khoản | Lệnh đang chờ trên tài khoản bị rút khỏi phạm vi có được tiếp tục không? |

Quy tắc chuyển tiếp phải được xác định theo từng loại thay đổi. Một phương án quản lý thường dùng là lưu snapshot ma trận tại thời điểm gửi duyệt để giải thích lệnh đã được khởi tạo theo quy tắc nào, đồng thời kiểm tra quyền hiện tại của từng người tại thời điểm họ thực hiện hành động. Nếu chính sách yêu cầu ma trận mới áp dụng ngay cho lệnh chưa hoàn tất, phải đánh giá lại quorum và định tuyến theo phiên bản mới; không trộn ngẫu nhiên một số điều kiện của ma trận cũ với một số điều kiện của ma trận mới.

## 8. Thay người phê duyệt và định tuyến lại lệnh

Khi người duyệt bị thu hồi quyền, ngân hàng có thể chuyển lệnh sang người khác nếu người thay thế đã được cấp quyền hợp lệ và thỏa thuận cho phép.

Các điều kiện cần kiểm tra:

- Người thay thế thuộc đúng pháp nhân/đơn vị và nhóm được phép duyệt.
- Người thay thế có quyền trên tài khoản nguồn và loại giao dịch.
- Hạn mức của người thay thế đủ cho giá trị lệnh và tổng hạn mức đã sử dụng.
- Ủy quyền/chữ ký của người thay thế còn hiệu lực tại thời điểm duyệt.
- Người thay thế không phải người lập lệnh nếu quy tắc maker-checker yêu cầu tách biệt.
- Người thay thế không bị tính hai lần trong cùng quorum dù có nhiều vai trò.
- Lệnh chưa bị sửa nội dung làm thay đổi yêu cầu phê duyệt.
- Việc thay người có được người có thẩm quyền chấp thuận và lưu vết.

Nếu không có người thay thế đủ điều kiện, lệnh phải ở trạng thái chờ, trả về người lập hoặc bị hủy theo thỏa thuận. Không tự hạ số người duyệt để lệnh có thể chạy.

## 9. Quorum, nhóm duyệt và không đếm trùng người

Một ma trận có thể yêu cầu hai trong ba người duyệt, một người thuộc cấp quản lý và một người thuộc bộ phận tài chính, hoặc một số lượng người từ các nhóm khác nhau. Việc thay đổi quyền có thể làm quorum không còn đạt.

| Quy tắc quorum | Cách kiểm tra |
|---|---|
| Hai người bất kỳ trong nhóm ba | Cần hai định danh cá nhân khác nhau còn đủ quyền. |
| Một người cấp cao và một người tài chính | Phải có đủ hai nhóm vai trò; một người không được đại diện cả hai nếu quy tắc cấm. |
| Hai cấp duyệt tuần tự | Cấp 1 phải hoàn tất trước cấp 2; thay đổi người cấp 1 không tự tạo lượt cấp 2. |
| Một người duyệt và một người kiểm soát | Kiểm tra hai hành động và vai trò riêng; không gộp một lượt thành hai. |
| Người duyệt thay thế | Chỉ tính khi đã được gán/ủy quyền đúng cách và thực hiện hành động mới. |

Ví dụ: ma trận yêu cầu 2 người trong nhóm A, gồm Lan, Minh và Phúc. Lan đã duyệt; Minh bị thu hồi quyền trước khi duyệt; Phúc còn quyền. Lệnh chưa đủ quorum. Phúc có thể duyệt nếu còn trong nhóm và đủ hạn mức; không tính Minh như một lượt duyệt chỉ vì đã được gán vào hàng đợi.

## 10. Thay đổi hạn mức của người phê duyệt

Giảm hạn mức có thể làm người duyệt không còn đủ quyền cho lệnh đang chờ. Tăng hạn mức không tự động làm một lệnh trước đó được duyệt hoặc thay thế lượt duyệt bắt buộc.

| Tình huống | Cách xử lý cần xác định |
|---|---|
| Hạn mức giảm thấp hơn giá trị lệnh, chưa duyệt | Người đó không được duyệt; định tuyến người có hạn mức cao hơn. |
| Hạn mức giảm sau khi người đó đã duyệt | Lượt duyệt đã thực hiện khi quyền còn hiệu lực có được giữ hay phải xác nhận lại theo quy tắc chuyển tiếp. |
| Hạn mức tăng khi lệnh đang chờ | Người duyệt chỉ có thể hành động sau ngày hiệu lực; không hợp thức hóa hành động trước đó. |
| Hạn mức cá nhân đủ nhưng hạn mức tổng ngày hết | Không cho duyệt nếu chính sách tính hạn mức tổng tại thời điểm duyệt. |
| Lệnh vượt ngưỡng mới | Thêm cấp duyệt hoặc chuyển người duyệt phù hợp theo ma trận mới nếu áp dụng. |

Phải xác định hạn mức được tiêu thụ ở thời điểm gửi duyệt, thời điểm phê duyệt hay thời điểm ghi nợ. Với lệnh đang chờ, có thể giữ hạn mức để tránh nhiều lệnh đồng thời vượt ngưỡng. Khi người duyệt bị thu hồi, khoản giữ hạn mức của lệnh không tự giải phóng nếu lệnh vẫn tồn tại; chỉ giải phóng khi lệnh bị từ chối/hủy/hết hạn hoặc thay đổi theo quy tắc.

## 11. Thay đổi phạm vi tài khoản hoặc loại giao dịch

Người duyệt có thể vẫn là Approver nhưng bị giới hạn tài khoản, đồng tiền hoặc loại nghiệp vụ. Cần kiểm tra phạm vi của chính lệnh, không chỉ trạng thái vai trò.

| Thay đổi phạm vi | Ảnh hưởng đến lệnh đang chờ |
|---|---|
| Bị bỏ quyền trên tài khoản nguồn | Không được thực hiện lượt duyệt mới cho lệnh từ tài khoản đó. |
| Không còn quyền chuyển ngoại tệ | Lệnh ngoại tệ đang chờ phải chuyển người duyệt phù hợp hoặc được xác nhận lại theo quy tắc. |
| Bị giới hạn người thụ hưởng | Lệnh đến người nhận ngoài danh sách không được duyệt bằng quyền mới. |
| Bị rút khỏi pháp nhân/đơn vị | Không nhận lệnh mới của pháp nhân cũ; rà soát lệnh chưa hoàn tất. |
| Chỉ còn quyền xem | Không được duyệt hoặc sửa lệnh; có thể tra cứu nếu quyền xem còn hiệu lực. |

Nếu lệnh đang chờ có phạm vi khác với quyền mới, không tự chuyển nó sang tài khoản hoặc người thụ hưởng khác. Cần trả lệnh về người lập hoặc tạo lệnh mới theo quy tắc.

## 12. Sửa nội dung lệnh và hiệu lực các lượt duyệt

Thay đổi quyền của người duyệt và thay đổi nội dung lệnh là hai sự kiện khác nhau. Một lệnh đã được duyệt có thể cần duyệt lại nếu số tiền, tài khoản nguồn, người thụ hưởng hoặc điều kiện trọng yếu thay đổi.

| Nội dung sửa | Tác động thường cần xem xét |
|---|---|
| Tăng số tiền | Kiểm tra hạn mức mới; có thể cần thêm cấp duyệt và vô hiệu các lượt duyệt cũ. |
| Giảm số tiền | Xác định có được giữ lượt duyệt cũ hay phải xác nhận lại số tiền mới. |
| Đổi tài khoản nguồn | Kiểm tra quyền, số dư, hạn mức và phạm vi bảo đảm của tài khoản mới; thường cần duyệt lại. |
| Đổi người thụ hưởng | Rủi ro đích tiền thay đổi; phải áp dụng quy tắc duyệt lại. |
| Đổi đồng tiền/tỷ giá | Tính lại giá trị quy đổi và hạn mức; có thể thay đổi cấp duyệt. |
| Đổi ngày thực hiện | Kiểm tra quyền, ngày giá trị, hạn mức và trạng thái người duyệt tại thời điểm thực hiện. |
| Đổi nội dung tham chiếu không trọng yếu | Chỉ giữ duyệt nếu chính sách xác định đây là trường không ảnh hưởng quyết định. |

Khi nội dung lệnh thay đổi, cần tăng phiên bản lệnh hoặc tạo bản sửa có tham chiếu. Không ghi đè dữ liệu đã được người duyệt xác nhận mà không lưu phiên bản trước/sau. Các lượt duyệt phải gắn với đúng phiên bản nội dung.

## 13. Người duyệt bị thu hồi quyền sau khi lệnh đã đủ duyệt

Đây là trường hợp cần phân biệt rõ giữa phê duyệt hợp lệ trong quá khứ và quyền thực hiện hành động mới ở hiện tại.

| Trạng thái tại thời điểm thu hồi | Xử lý gợi ý theo chính sách |
|---|---|
| Đủ duyệt, chưa gửi thực hiện | Giữ lượt duyệt đã hợp lệ nếu quyết định thu hồi không yêu cầu rà soát lệnh chờ; hoặc chuyển trạng thái chờ xác nhận nếu có yêu cầu. |
| Đủ duyệt, đã xếp hàng thực hiện | Kiểm tra lệnh có cần tái xác nhận trước khi ghi nợ không; nếu cần thì tạm dừng. |
| Đã gửi thanh toán, chưa có kết quả | Tra soát trạng thái thanh toán; không hủy chỉ bằng thao tác thu hồi quyền. |
| Đã ghi nợ/đã hoàn tất | Không tự đảo giao dịch; xử lý tranh chấp/gian lận bằng quy trình riêng. |

Ví dụ: người duyệt Nam có quyền đến 17:00 và duyệt lệnh lúc 16:30. Quyền của Nam hết hạn lúc 17:00; lệnh được ngân hàng ghi nợ lúc 17:05. Nếu thỏa thuận quy định phê duyệt hợp lệ tại thời điểm phê duyệt tiếp tục có hiệu lực đến khi lệnh hết hạn, giao dịch có thể tiếp tục sau khi kiểm tra các điều kiện khác. Nếu thỏa thuận yêu cầu người duyệt phải còn quyền tại thời điểm thực hiện, lệnh phải được xác nhận lại. Không tự chọn một trong hai cách nếu hợp đồng/chính sách chưa quy định.

## 14. Người duyệt bị đình chỉ do rủi ro hoặc nghi ngờ gian lận

Đình chỉ do rủi ro khác với thay đổi nhân sự thông thường. Ngân hàng cần xác định phạm vi đình chỉ có bao gồm các lệnh người đó đã duyệt nhưng chưa thực hiện hay không.

| Phạm vi quyết định | Xử lý |
|---|---|
| Chỉ chặn hành động mới | Lượt duyệt trước đó được giữ/đánh giá theo quy tắc; không nhận lượt duyệt mới. |
| Rà soát lệnh đang chờ | Tạm dừng thực hiện các lệnh liên quan, chuyển kiểm tra độc lập. |
| Thu hồi các lượt duyệt chưa thực hiện | Đánh dấu lượt duyệt không còn được tính cho lệnh chờ; yêu cầu duyệt lại. |
| Nghi ngờ giao dịch đã hoàn tất | Tra soát, phong tỏa/thu hồi nếu có căn cứ và thực hiện quy trình xử lý sự cố riêng. |

Không xóa dấu vết hoặc đổi người thực hiện trong lịch sử. Cần lưu căn cứ đình chỉ, phạm vi, người quyết định, thời điểm và các lệnh bị ảnh hưởng. Nếu chỉ một số lệnh bị rà soát, phải xác định theo mã lệnh/tài khoản/thời gian thay vì khóa nhầm toàn bộ giao dịch không liên quan.

## 15. Quyền của người lập và người kiểm soát cũng thay đổi

Mặc dù bài tập trung vào người phê duyệt, thay đổi quyền người lập hoặc người kiểm soát có thể làm lệnh không còn đủ điều kiện tiếp tục.

| Người bị thay đổi quyền | Lệnh đang tồn tại |
|---|---|
| Maker bị thu hồi quyền | Không cho lập/sửa/gửi lệnh mới; lệnh đã gửi có thể tiếp tục nếu hồ sơ hợp lệ và quy tắc không yêu cầu Maker còn quyền đến khi thực hiện. |
| Checker bị thu hồi quyền | Lượt kiểm soát đã hoàn tất được giữ hay yêu cầu kiểm soát lại theo chính sách; người khác không được nhận lượt cũ như đã làm. |
| Admin bị thu hồi quyền | Không cho thay đổi người dùng/ma trận; lệnh giao dịch đã lập được xử lý theo quyền giao dịch và quy tắc riêng. |
| Người đại diện doanh nghiệp thay đổi | Xác minh hiệu lực hồ sơ mới; rà soát lệnh chưa hoàn tất theo thỏa thuận và phạm vi thông báo. |

Không dùng quyền Admin để tự tạo hoặc duyệt giao dịch nếu vai trò Admin không có quyền giao dịch tương ứng. Không coi việc người lập nghỉ việc là lý do tự động hủy mọi lệnh đã được gửi hợp lệ.

## 16. Quy trình tiếp nhận và áp dụng thay đổi quyền

| Bước | Việc cần làm | Kết quả cần lưu |
|---|---|---|
| Tiếp nhận | Ghi yêu cầu đổi/thu hồi quyền, chủ thể, phạm vi và ngày mong muốn hiệu lực. | Mã yêu cầu, người gửi, thời điểm nhận. |
| Xác minh | Kiểm tra người yêu cầu, văn bản ủy quyền/nghị quyết và chữ ký. | Kết quả xác minh và tài liệu căn cứ. |
| Xác định phạm vi | Liệt kê tài khoản, dịch vụ, hạn mức, vai trò và lệnh đang chờ có liên quan. | Danh sách quyền và mã lệnh bị ảnh hưởng. |
| Đánh giá chuyển tiếp | Xác định lượt duyệt cũ được giữ, phải xác nhận lại hay bị vô hiệu cho lệnh chưa thực hiện. | Quy tắc áp dụng và lý do. |
| Phê duyệt thay đổi | Trình đúng cấp theo quy định của ngân hàng và khách hàng. | Người duyệt thay đổi, thời điểm và quyết định. |
| Cập nhật phiên bản | Ghi quyền mới và mốc hiệu lực; giữ phiên bản cũ. | Snapshot trước/sau và nhật ký. |
| Định tuyến lệnh | Gỡ người không còn quyền khỏi hàng đợi; gán người thay thế hoặc giữ lệnh. | Người nhận mới, lý do và trạng thái lệnh. |
| Xác nhận lại | Yêu cầu lượt duyệt mới nếu quy tắc chuyển tiếp yêu cầu. | Lượt duyệt mới gắn với phiên bản lệnh hiện hành. |
| Thông báo | Gửi trạng thái cho người lập/đại diện theo thỏa thuận. | Bằng chứng thông báo. |
| Đối soát | Kiểm tra quyền, lượt duyệt, lệnh, hạn mức, khoản giữ và bút toán. | Kết quả đối soát và ngoại lệ. |

Không cập nhật quyền mới trước khi có căn cứ và phê duyệt cần thiết. Nếu quyết định có hiệu lực ngay, phải đồng bộ hiệu lực với hàng đợi duyệt để tránh người bị thu hồi tiếp tục thao tác trong khoảng trễ cập nhật.

## 17. Tác động đến hạn mức và khoản giữ của lệnh

Thay đổi quyền người duyệt không tự động thay đổi số tiền của lệnh hoặc khoản giữ trên tài khoản. Phải tách ba nội dung: quyền duyệt, hạn mức bị giữ và số dư bị giữ để thanh toán.

| Thành phần | Khi người duyệt mất quyền |
|---|---|
| Quyền phê duyệt | Không cho người đó thực hiện lượt duyệt mới sau thời điểm hiệu lực. |
| Lượt duyệt đã ghi nhận | Giữ/loại khỏi quorum/xác nhận lại theo quy tắc chuyển tiếp; luôn giữ lịch sử. |
| Hạn mức giao dịch | Tiếp tục giữ nếu lệnh còn tồn tại và chính sách quy định; giải phóng khi lệnh bị hủy/từ chối/hết hạn. |
| Khoản giữ trên tài khoản nguồn | Không tự giải phóng chỉ vì người duyệt bị thu hồi; xử lý theo trạng thái lệnh. |
| Số dư sổ cái | Không đổi do thay quyền. |
| Số dư khả dụng | Không đổi nếu khoản giữ không thay đổi; tăng lại khi khoản giữ được giải phóng. |

Ví dụ: tài khoản có số dư sổ cái 500 triệu, số dư khả dụng 400 triệu do lệnh chờ giữ 100 triệu. Người duyệt bị thu hồi quyền. Nếu lệnh vẫn được định tuyến lại, khoản giữ 100 triệu tiếp tục tồn tại; số dư khả dụng vẫn là 400 triệu. Nếu lệnh bị hủy hợp lệ và khoản giữ được giải phóng, số dư khả dụng trở lại 500 triệu theo giả định không có khoản giữ khác.

## 18. Kiểm tra lại điều kiện tại thời điểm thực hiện

Đủ phê duyệt không có nghĩa giao dịch chắc chắn được ghi nợ. Trước khi thực hiện, ngân hàng cần kiểm tra các điều kiện vẫn còn hiệu lực theo quy tắc sản phẩm.

- Lệnh vẫn ở trạng thái được phép thực hiện và chưa bị hủy/hết hạn.
- Các lượt duyệt gắn với đúng phiên bản nội dung lệnh.
- Quorum hợp lệ theo ma trận áp dụng và quy tắc chuyển tiếp.
- Người duyệt có quyền tại thời điểm họ đã thực hiện lượt duyệt; nếu chính sách yêu cầu quyền còn hiệu lực đến lúc thực hiện thì phải kiểm tra thêm.
- Tài khoản nguồn còn hoạt động và không bị phong tỏa/khóa ghi nợ trái với giao dịch.
- Số dư khả dụng và hạn mức giao dịch còn đủ sau các khoản giữ/lệnh khác.
- Người thụ hưởng, đồng tiền, chứng từ và điều kiện thanh toán còn hợp lệ.
- Ngày giá trị, cut-off và điều kiện kênh vẫn cho phép thực hiện.

Nếu một điều kiện thất bại, giữ/từ chối/hủy theo đúng trạng thái và thông báo rõ. Không tự động chạy lại lệnh bằng mã mới để vượt qua điều kiện quyền hoặc hạn mức.

## 19. Tác động đến bút toán và số dư

Thay đổi quyền phê duyệt là thay đổi kiểm soát; tự nó không tạo bút toán tiền gửi hoặc dư nợ. Bút toán chỉ phát sinh khi lệnh thực sự được thực hiện, bị đảo hoặc có điều chỉnh hợp lệ.

| Sự kiện | Tài khoản nguồn | Tài khoản nhận | Hạn mức/khoản giữ |
|---|---|---|---|
| Thu hồi quyền khi lệnh còn nháp | Không đổi. | Không đổi. | Không giữ nếu lệnh chưa tạo khoản giữ. |
| Thu hồi quyền khi lệnh chờ duyệt | Không ghi nợ. | Không ghi có. | Giữ theo chính sách cho đến khi lệnh tiếp tục/hủy. |
| Định tuyến lại người duyệt | Không đổi. | Không đổi. | Không tự giải phóng khoản giữ. |
| Duyệt lại thành công | Chưa đổi số dư nếu chưa thực hiện. | Chưa đổi. | Tiếp tục giữ/tiêu thụ hạn mức theo trạng thái. |
| Thực hiện thành công | Giảm theo bút toán ghi nợ. | Tăng theo ghi có/clearing. | Hạn mức được tiêu thụ theo quy tắc. |
| Hủy trước ghi nợ | Không giảm sổ cái; giải phóng khoản giữ nếu có. | Không tăng. | Giải phóng giữ/hạn mức theo quy tắc. |
| Đảo sau ghi nợ | Ghi bút toán đảo/hoàn có tham chiếu. | Điều chỉnh theo trạng thái thanh toán. | Hạn mức khôi phục theo chính sách, không tự động. |

Ví dụ chuyển tiền nội bộ sau khi lệnh được phê duyệt và thực hiện:

```text
Nợ: Tiền gửi thanh toán của khách hàng chuyển
  Có: Tiền gửi thanh toán của khách hàng nhận
```

Nếu thay đổi quyền khiến lệnh phải chờ thêm một người duyệt, không ghi nợ tài khoản nguồn trong lúc chờ. Nếu tài khoản đã bị ghi nợ trước khi thay đổi quyền được cập nhật, phải tra cứu trạng thái và xử lý theo kết quả; không tự ghi nợ lần nữa.

## 20. Phân biệt retry của hành động phê duyệt với hai lượt duyệt độc lập

Một người duyệt có thể bấm xác nhận nhiều lần vì không nhận được phản hồi. Đây là retry của cùng hành động. Hai người có quyền riêng cùng duyệt một lệnh là hai lượt phê duyệt độc lập.

| Tiêu chí | Retry cùng lượt duyệt | Hai lượt duyệt độc lập |
|---|---|---|
| Ý định | Một người thực hiện một lần phê duyệt, gửi lại do timeout. | Hai người khác nhau thực hiện hai hành động theo quorum. |
| Định danh | Cùng mã hành động/request và cùng phiên bản lệnh. | Hai mã hành động riêng, hai định danh người duyệt riêng. |
| Số lượt trong quorum | Chỉ tính một lần. | Có thể tính hai lượt nếu mỗi người đủ quyền và thuộc nhóm hợp lệ. |
| Thời điểm | Các lần gửi lại thuộc cùng hành động gốc. | Mỗi lượt có thời điểm và bằng chứng riêng. |
| Hạn mức | Không tiêu thụ thêm do retry. | Không tạo thêm hạn mức giao dịch; chỉ hoàn thành yêu cầu phê duyệt. |
| Kết quả | Trả trạng thái lượt duyệt gốc. | Cập nhật quorum theo hai sự kiện độc lập. |

Không đếm một người hai lần chỉ vì người đó bấm duyệt hai lần hoặc có hai tài khoản/role. Không gộp hai người duyệt khác nhau thành một sự kiện chỉ vì họ cùng vai trò.

## 21. Phân biệt retry lệnh chuyển tiền với hai lệnh chuyển tiền độc lập

Thay đổi người phê duyệt không được làm sai cơ chế chống ghi nợ trùng. Cần phân biệt retry cùng một lệnh chuyển tiền với hai lệnh hợp lệ được tạo riêng.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã lệnh | Cùng mã gốc/idempotency key và cùng nội dung. | Hai mã lệnh riêng, có xác nhận riêng. |
| Luồng phê duyệt | Dùng trạng thái/quorum của lệnh gốc; không tạo thêm lượt duyệt. | Mỗi lệnh có quorum riêng theo quyền tại thời điểm hành động. |
| Ghi nợ | Chỉ một lần cho cùng ý định. | Có thể hai lần nếu số dư và hạn mức đủ. |
| Khoản giữ | Một khoản giữ cho lệnh gốc. | Mỗi lệnh có khoản giữ riêng nếu chính sách áp dụng. |
| Thay đổi quyền | Không tạo lệnh mới để né việc người duyệt bị thu hồi. | Cả hai lệnh được kiểm tra theo quyền và ma trận áp dụng. |

Ví dụ: doanh nghiệp gửi lệnh `PAY-7701` chuyển 80 triệu. Lệnh đã đủ duyệt và tài khoản đã bị ghi nợ, nhưng phản hồi timeout. Người duyệt sau đó bị thu hồi quyền. Khi hệ thống gửi lại `PAY-7701`, ngân hàng phải trả trạng thái lệnh gốc; không tạo một lệnh mới và không ghi nợ thêm 80 triệu. Nếu doanh nghiệp tạo `PAY-7702` chuyển thêm 80 triệu với xác nhận riêng, đó là lệnh độc lập; phải kiểm tra lại quyền, quorum, hạn mức và số dư sau lệnh đầu.

Không dùng việc thay người duyệt để đổi mã lệnh hoặc tạo bản sao của giao dịch cũ. Nếu lệnh gốc phải hủy và lập lại do nội dung thay đổi, phải hoàn tất trạng thái hủy/đảo theo quy trình trước khi lệnh mới có thể sử dụng tiền/hạn mức tương ứng.

## 22. Lệnh hàng loạt và nhiều lệnh đang chờ cùng một người duyệt

Doanh nghiệp có thể gửi hàng trăm lệnh trong một file. Khi quyền người duyệt thay đổi, cần xác định phạm vi lệnh bị ảnh hưởng theo tài khoản, nhóm, loại giao dịch, thời điểm và trạng thái.

| Tình huống | Cách xử lý |
|---|---|
| Người duyệt bị thu hồi, có nhiều lệnh chờ | Lập danh sách mã lệnh, tổng giá trị, tài khoản và mức độ ưu tiên; định tuyến lại từng lệnh theo ma trận. |
| Chỉ một tài khoản bị rút khỏi phạm vi | Chỉ rà soát lệnh trên tài khoản đó, không khóa nhầm lệnh tài khoản khác. |
| Một số lệnh đã được người đó duyệt | Giữ lịch sử; áp dụng quy tắc chuyển tiếp theo trạng thái từng lệnh. |
| File có lệnh đã duyệt và chưa duyệt | Không gộp trạng thái file; xử lý từng lệnh và báo tổng hợp. |
| Người thay thế không đủ hạn mức cho toàn bộ lô | Chia/định tuyến theo quy tắc; không tự giảm số tiền hoặc bỏ qua lệnh vượt ngưỡng. |
| Ma trận mới yêu cầu thêm cấp duyệt | Xác định lệnh nào phải bổ sung cấp; không mặc định cả file đã đủ duyệt. |

Một file hàng loạt có thể có trạng thái tổng hợp “xử lý một phần”. Báo cáo cần chỉ ra số lệnh thành công, chờ, từ chối, hủy và chưa rõ kết quả; không đánh dấu cả file hoàn tất nếu còn lệnh chưa được xử lý.

## 23. Nhiều người duyệt thay đổi quyền cùng lúc

Khi nhiều người trong cùng nhóm bị thu hồi hoặc thay đổi vai trò, quorum có thể không còn khả thi. Ngân hàng phải đánh giá số người hợp lệ còn lại và thẩm quyền của người thay thế.

Ví dụ: ma trận yêu cầu ba lượt duyệt gồm một Giám đốc và hai người thuộc nhóm Tài chính. Trong lúc lệnh chờ, một người Tài chính hết ủy quyền và Giám đốc bị đình chỉ. Chỉ còn một người Tài chính hợp lệ; lệnh không đủ quorum. Ngân hàng phải giữ lệnh, định tuyến người thay thế có đủ thẩm quyền hoặc trả về người lập/hủy theo quy tắc. Không giảm quorum từ ba xuống một chỉ để giải phóng lệnh.

Nếu có danh sách dự phòng, phải kiểm tra danh sách đó có hiệu lực cho pháp nhân, tài khoản và loại giao dịch đang xét. Người dự phòng không tự động có quyền chỉ vì tên nằm trong danh sách liên hệ.

## 24. Thay đổi quyền của người duyệt khi có khoản giữ và lệnh thanh toán định kỳ

Ủy quyền định kỳ có thể tạo lệnh tự động theo lịch. Khi người duyệt hoặc người có quyền quản trị ủy quyền bị thay đổi, cần xác định quyền nào cấp cho từng lần thu và cách xử lý các lệnh đã tạo.

| Trạng thái chỉ thị/lệnh định kỳ | Cách xử lý |
|---|---|
| Chỉ thị chưa đến ngày chạy | Kiểm tra người cấp ủy quyền và trạng thái chỉ thị; dừng lần tạo lệnh tiếp theo nếu quyền đã hết hiệu lực. |
| Lệnh đã được tạo, chưa gửi duyệt | Áp dụng quyền và ma trận hiện tại theo quy tắc; có thể yêu cầu xác nhận lại. |
| Lệnh đang chờ duyệt | Định tuyến người duyệt mới; giữ khoản giữ/hạn mức nếu có. |
| Lệnh đã đủ duyệt, chờ thực hiện | Kiểm tra hiệu lực ủy quyền và quy tắc duy trì phê duyệt. |
| Lệnh đã ghi nợ | Tra soát kết quả; không đảo chỉ vì người duyệt/ủy quyền bị thay đổi sau đó. |

Việc thu hồi quyền người dùng quản trị không tự động hủy mọi ủy quyền định kỳ của khách hàng nếu chủ thể cấp ủy quyền vẫn còn hiệu lực. Ngược lại, khi chính khách hàng hủy ủy quyền gốc, các lệnh tương lai phải dừng theo ngày hiệu lực và lệnh đã tạo được xử lý theo quy tắc chuyển tiếp.

## 25. Thông báo và xác nhận với doanh nghiệp

Khi thay đổi người duyệt làm ảnh hưởng lệnh đang tồn tại, ngân hàng cần thông báo trạng thái và hành động cần thiết cho đúng người có thẩm quyền.

Thông tin nên thể hiện:

- Mã lệnh, tài khoản nguồn, người nhận và số tiền.
- Trạng thái lệnh tại thời điểm thay đổi quyền.
- Người duyệt bị thay đổi và loại thay đổi (hết hạn, thu hồi, giảm hạn mức, đổi phạm vi).
- Lượt duyệt nào được giữ, lượt nào cần xác nhận lại và căn cứ áp dụng.
- Số lượt/quorum còn thiếu và nhóm người có thể thay thế.
- Thời hạn lệnh còn hiệu lực và tác động nếu không hoàn tất duyệt.
- Tác động đến khoản giữ và hạn mức đang sử dụng.
- Hành động doanh nghiệp cần thực hiện và thời điểm hiệu lực.

Không gửi thông tin nhạy cảm của người dùng cho người không có quyền xem. Thông báo không được khẳng định lệnh đã hủy/thất bại nếu trạng thái ghi nợ hoặc thanh toán còn chưa rõ.

## 26. Nhật ký quyền, lượt duyệt và phiên bản lệnh

Để giải thích tại sao lệnh được tiếp tục hoặc bị dừng, cần tái lập được quyền của người duyệt tại đúng thời điểm họ thực hiện hành động.

Thông tin cần lưu:

- Mã khách hàng/pháp nhân, tài khoản và mã người dùng.
- Vai trò, phạm vi, hạn mức, nhóm duyệt và văn bản ủy quyền.
- Phiên bản quyền trước/sau và ngày giờ hiệu lực.
- Người yêu cầu, người xác minh, người phê duyệt thay đổi và lý do.
- Mã lệnh và phiên bản nội dung tại từng lượt duyệt.
- Người lập, người kiểm soát, người duyệt, thời điểm và kết quả từng hành động.
- Ma trận phê duyệt áp dụng và quy tắc chuyển tiếp được chọn.
- Lượt duyệt được giữ/vô hiệu/xác nhận lại và căn cứ.
- Người thay thế, thời điểm định tuyến và kết quả duyệt mới.
- Trạng thái khoản giữ, hạn mức, bút toán và trạng thái thanh toán.
- Các lần retry cùng mã, giao dịch độc lập và giao dịch đảo/hoàn.

Không ghi đè tên người duyệt cũ bằng tên người thay thế. Lịch sử phải thể hiện ai đã duyệt thật, ai được thay thế sau đó và lượt nào được tính vào quorum cuối cùng.

## 27. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Người duyệt hết ủy quyền khi lệnh chờ | Ngày/giờ hết hạn và thời điểm duyệt. | Không nhận lượt duyệt mới sau hạn; xử lý lượt cũ theo quy tắc chuyển tiếp. |
| Người duyệt bị thu hồi sau khi đã duyệt | Thời điểm duyệt, thời điểm thu hồi và phạm vi quyết định. | Giữ lịch sử; giữ hoặc yêu cầu duyệt lại theo căn cứ. |
| Giảm hạn mức khi lệnh chưa duyệt | Giá trị lệnh và hạn mức mới. | Định tuyến người có hạn mức phù hợp; không hạ giá trị lệnh tự động. |
| Thay ma trận từ một lên hai người | Phiên bản ma trận và ngày hiệu lực. | Xác định lệnh cũ có cần bổ sung người duyệt; không trộn phiên bản. |
| Người thay thế cũng là người lập | Vai trò thực tế và nguyên tắc tách biệt. | Không cho tự duyệt nếu maker-checker cấm. |
| Một người có nhiều vai trò | Định danh cá nhân và nhóm quorum. | Không đếm cùng người nhiều lần. |
| Người duyệt bị đình chỉ do rủi ro | Phạm vi đình chỉ và danh sách lệnh liên quan. | Tạm dừng/tra soát đúng lệnh; giữ nguyên dấu vết. |
| Thay người đại diện doanh nghiệp | Văn bản mới, ngày ngân hàng chấp nhận và lệnh đang chờ. | Áp dụng đúng ngày hiệu lực; xác định lượt duyệt cũ theo thỏa thuận. |
| Lệnh đã đủ duyệt nhưng chưa ghi nợ | Quy tắc duy trì phê duyệt và điều kiện thực hiện. | Giữ hoặc xác nhận lại; không tự ghi nợ khi điều kiện không đạt. |
| Lệnh đã ghi nợ nhưng timeout | Mã gốc, tài khoản nguồn, clearing và tài khoản nhận. | Tra soát trước; không tạo lệnh mới hoặc ghi nợ lần hai. |
| Nội dung lệnh đổi sau khi duyệt | Phiên bản số tiền/tài khoản/người nhận. | Duyệt lại các phần bị ảnh hưởng; giữ phiên bản cũ. |
| Người thay thế không đủ quorum | Danh sách nhóm, số người hợp lệ và hạn mức. | Giữ/chuyển/hủy theo quy tắc; không tự giảm số người duyệt. |
| Lệnh hàng loạt có kết quả một phần | Trạng thái từng lệnh trong file. | Báo đúng số thành công/chờ/từ chối/chưa rõ. |
| Thay đổi quyền cập nhật chậm | Thời điểm hiệu lực và cache/danh sách hàng đợi. | Không cho hành động sau thời điểm thu hồi có hiệu lực. |

## 28. Tải cao, độ trễ và tính đúng của trạng thái phê duyệt

Cuối ngày, ngày trả lương hoặc lúc doanh nghiệp gửi file lớn, nhiều lệnh có thể cùng chờ một nhóm người duyệt. Nếu quyền thay đổi đồng thời với việc duyệt, hệ thống có thể nhận một lượt duyệt bằng quyền đã hết hiệu lực hoặc tính quorum trên danh sách cũ.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi lượt duyệt kiểm tra đúng phiên bản quyền và ngày giờ hiệu lực của người thực hiện.
- Thay đổi quyền có hiệu lực phải được áp dụng nhất quán cho hàng đợi và các kênh phê duyệt; không có khoảng thời gian cho phép hành động bằng quyền đã bị thu hồi.
- Lệnh đang chờ phải gắn phiên bản ma trận và quy tắc chuyển tiếp rõ ràng.
- Một lượt duyệt chỉ được ghi nhận một lần; retry cùng mã không tăng quorum.
- Hai người duyệt độc lập có hai sự kiện riêng và chỉ được tính khi cả hai có quyền hợp lệ.
- Người thay thế phải được kiểm tra phạm vi, hạn mức và tách biệt vai trò trước khi nhận lệnh.
- Sửa nội dung lệnh phải làm mất hiệu lực các lượt duyệt bị ảnh hưởng theo chính sách.
- Quyền thay đổi không tự giải phóng khoản giữ hoặc hạn mức của lệnh vẫn đang tồn tại.
- Lệnh đã ghi nợ không được chạy lại chỉ vì kết quả phản hồi chậm; cần tra soát mã gốc.
- Mục tiêu p95/p99 cần xác định cho cập nhật quyền, kiểm tra quyền lúc duyệt, định tuyến lại, tính quorum, kiểm tra trước thực hiện và phản hồi trạng thái.
- Khi cập nhật quyền hoặc phê duyệt chưa rõ kết quả, lưu trạng thái chờ; không tự suy ra thành công/thất bại.
- Báo cáo phải tái lập được trạng thái quyền, quorum, khoản giữ, số dư và bút toán tại từng mốc.

Ví dụ: lệnh cần hai người duyệt. Người A duyệt lúc 10:00; quyền A bị thu hồi hiệu lực lúc 10:02. Người B bấm duyệt lúc 10:03; hệ thống phải kiểm tra quyền B hiện hành. Nếu A đã duyệt hợp lệ và quyết định thu hồi không yêu cầu vô hiệu lượt cũ, A vẫn được tính; B hoàn tất quorum. Nếu quyết định nêu rõ mọi lệnh chưa thực hiện phải duyệt lại, lượt A được giữ trong lịch sử nhưng không được tính vào quorum thực hiện. Kết quả phải nhất quán trên web, mobile và báo cáo.

## 29. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Khi người duyệt bấm xác nhận nhưng mất phản hồi, khi quyền bị thu hồi đồng thời với lượt duyệt, hoặc khi lệnh đã ghi nợ nhưng trạng thái kênh chưa cập nhật, ngân hàng phải đối chiếu mã hành động và trạng thái sổ trước khi xử lý tiếp.

Đối chiếu tối thiểu:

1. Mã pháp nhân, tài khoản, người lập và người phê duyệt.
2. Phiên bản quyền, vai trò, phạm vi, hạn mức và ủy quyền tại thời điểm từng hành động.
3. Yêu cầu thay đổi quyền, người yêu cầu, người phê duyệt và ngày giờ hiệu lực.
4. Phiên bản ma trận phê duyệt và quy tắc chuyển tiếp áp dụng cho lệnh.
5. Mã lệnh, phiên bản nội dung, số tiền, đồng tiền, tài khoản nguồn và người thụ hưởng.
6. Các lượt duyệt, mã hành động, người duyệt, thời điểm, kết quả và trạng thái retry.
7. Quorum yêu cầu, quorum đã đạt và các lượt bị giữ/vô hiệu/xác nhận lại.
8. Người thay thế và bằng chứng được gán quyền hợp lệ.
9. Trạng thái lệnh tại từng thời điểm: nháp, chờ duyệt, đủ duyệt, chờ thực hiện, đã ghi nợ, hoàn tất hoặc chờ tra soát.
10. Số dư sổ cái, số dư khả dụng, khoản giữ và hạn mức đã dùng/đang giữ.
11. Bút toán ghi nợ, clearing, ghi có và bút toán đảo/hoàn.
12. Các lệnh độc lập khác trên cùng tài khoản và số dư sau từng lệnh.
13. Thông báo cho doanh nghiệp và kết quả xác nhận/tra soát.

Sai lệch cần phát hiện:

- Người duyệt thực hiện hành động sau thời điểm quyền hết hạn/thu hồi.
- Lượt duyệt không có bằng chứng quyền hoặc không gắn với phiên bản lệnh.
- Một người được tính hai lượt trong quorum.
- Lượt duyệt cũ bị xóa thay vì đánh dấu trạng thái và căn cứ chuyển tiếp.
- Lệnh đã đủ quorum theo ma trận cũ nhưng thực hiện theo ma trận mới mà không có quy tắc chuyển tiếp.
- Lệnh chưa đủ quorum nhưng vẫn ghi nợ.
- Người thay thế không có quyền/hạn mức phù hợp nhưng vẫn được tính.
- Thay đổi quyền làm khoản giữ bị giải phóng dù lệnh vẫn chờ.
- Retry một lượt duyệt làm tăng quorum hoặc retry lệnh chuyển tiền làm ghi nợ lần hai.
- Hai lệnh chuyển tiền độc lập bị gộp thành một hoặc một lệnh bị gửi lại bị coi là lệnh mới.
- Lệnh đã ghi nợ nhưng không được tra soát trước khi gửi lại.
- Quyền mới được áp dụng hồi tố không có căn cứ hoặc quyền cũ vẫn được chấp nhận sau ngày hết hiệu lực.

Nếu trạng thái chưa rõ, giữ lệnh ở trạng thái chờ và tra cứu mã hành động, mã lệnh, quyền tại thời điểm thao tác, tài khoản nguồn, clearing và bút toán. Không tự đánh dấu duyệt thành công chỉ từ phản hồi giao diện; cũng không yêu cầu tạo lệnh mới chỉ vì timeout. Nếu phát hiện ghi nợ sai/trùng, xử lý đảo/hoàn có tham chiếu và giữ nguyên lịch sử.

## 30. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Người duyệt hết ủy quyền trước lượt duyệt

Doanh nghiệp yêu cầu hai người duyệt. Lan đã duyệt lúc 09:00. Minh có ủy quyền đến 10:00 nhưng chưa duyệt. Lúc 10:05 Minh bấm duyệt. Hệ thống phải từ chối lượt của Minh vì quyền đã hết hiệu lực; lệnh vẫn chờ người duyệt hợp lệ khác. Lượt của Lan được giữ trong lịch sử và được tính hay phải xác nhận lại theo quy tắc chuyển tiếp.

### Ví dụ B: Người duyệt bị thu hồi sau khi đã duyệt

Nam duyệt lệnh 200 triệu lúc 14:00 khi quyền còn hiệu lực. Doanh nghiệp gửi thu hồi quyền có hiệu lực 15:00. Lệnh chưa ghi nợ. Nếu quyết định chỉ ngăn hành động mới, lượt duyệt Nam vẫn có thể được tính; nếu quyết định yêu cầu rà soát mọi lệnh chưa thực hiện, lệnh phải chuyển trạng thái chờ xác nhận lại. Không xóa lượt duyệt 14:00.

### Ví dụ C: Hạn mức người duyệt giảm

Người duyệt Hoa có hạn mức 500 triệu, đã duyệt lệnh 300 triệu. Hạn mức mới 100 triệu có hiệu lực sau đó. Lệnh đã đủ duyệt nhưng chưa thực hiện. Ngân hàng phải áp dụng quy tắc chuyển tiếp: giữ lượt duyệt hợp lệ tại thời điểm 300 triệu được duyệt hoặc yêu cầu người có hạn mức hiện tại xác nhận lại. Không thay giá trị lệnh thành 100 triệu để phù hợp hạn mức.

### Ví dụ D: Ma trận đổi từ một lên hai người duyệt

Lệnh 80 triệu được gửi duyệt khi ma trận yêu cầu một Approver. Trước khi người đó duyệt, doanh nghiệp thay ma trận thành hai Approver có hiệu lực ngay cho lệnh đang chờ. Hệ thống phải định tuyến thêm người thứ hai theo phiên bản mới; không cho lệnh thực hiện sau một lượt duyệt nếu quy tắc mới áp dụng cho lệnh chưa hoàn tất.

### Ví dụ E: Người thay thế không được tự duyệt lệnh mình lập

Maker An bị thu hồi quyền; người thay thế Bình được gán vai trò Maker và Approver. Nếu ma trận cấm một người lập và duyệt cùng lệnh, Bình không thể vừa tiếp nhận vai trò lập vừa duyệt lệnh đang chờ của An. Cần một người duyệt khác đủ thẩm quyền.

### Ví dụ F: Retry và hai lệnh độc lập

Lệnh `PAY-7701` chuyển 80 triệu đã ghi nợ nhưng phản hồi timeout. Người duyệt bị thu hồi quyền sau đó. Retry cùng mã chỉ trả trạng thái lệnh gốc và không ghi nợ lần hai. Lệnh `PAY-7702` chuyển thêm 80 triệu với xác nhận riêng là lệnh độc lập; ngân hàng kiểm tra lại quyền, quorum, số dư và hạn mức.

## 31. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thay đổi quyền được áp dụng đúng thời điểm, lệnh đang tồn tại được xử lý theo quy tắc chuyển tiếp và số dư/hạn mức không bị thay đổi sai.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Tiếp nhận yêu cầu thay đổi quyền người duyệt. | Xác định đúng chủ thể, phạm vi, căn cứ, người yêu cầu và ngày hiệu lực mong muốn. |
| AC-02 | Xác minh văn bản ủy quyền/danh sách người ký. | Chỉ áp dụng thay đổi khi hồ sơ và thẩm quyền hợp lệ. |
| AC-03 | Quyền hết hạn/thu hồi có ngày giờ hiệu lực. | Không nhận hành động duyệt mới sau mốc hiệu lực. |
| AC-04 | Người duyệt có lệnh đang chờ. | Liệt kê đúng mã lệnh và trạng thái bị ảnh hưởng. |
| AC-05 | Lượt duyệt được thực hiện trước khi thu hồi. | Giữ lịch sử; giữ/vô hiệu/yêu cầu xác nhận lại theo quy tắc chuyển tiếp đã cấu hình. |
| AC-06 | Lượt duyệt được gửi sau khi quyền hết hạn. | Từ chối và không tính vào quorum. |
| AC-07 | Người duyệt bị giảm hạn mức. | Không cho duyệt lệnh vượt hạn mức mới sau thời điểm hiệu lực; định tuyến người đủ quyền. |
| AC-08 | Phạm vi quyền bị thu hẹp. | Không cho duyệt tài khoản/loại giao dịch/người nhận ngoài phạm vi mới. |
| AC-09 | Thay đổi ma trận phê duyệt. | Xác định rõ lệnh đang chờ dùng phiên bản cũ hay mới theo quy tắc chuyển tiếp; không trộn phiên bản. |
| AC-10 | Thay người duyệt. | Người thay thế có quyền, hạn mức, ủy quyền và phạm vi phù hợp. |
| AC-11 | Ma trận yêu cầu quorum nhiều người/nhóm. | Chỉ tính đủ khi có đúng số người và nhóm hợp lệ; không đếm trùng một người. |
| AC-12 | Người thay thế cũng là người lập. | Chặn tự duyệt nếu nguyên tắc maker-checker yêu cầu tách biệt. |
| AC-13 | Lệnh đã duyệt một phần. | Giữ các lượt hợp lệ và định tuyến phần quorum còn thiếu. |
| AC-14 | Lệnh đã đủ duyệt nhưng chưa thực hiện. | Áp dụng quy tắc duy trì phê duyệt hoặc tái xác nhận; không tự hủy/giữ nếu không có căn cứ. |
| AC-15 | Nội dung lệnh thay đổi sau phê duyệt. | Tạo phiên bản mới và yêu cầu duyệt lại phần bị ảnh hưởng theo chính sách. |
| AC-16 | Quyền người duyệt bị thu hồi khi lệnh còn chờ. | Không tự giải phóng khoản giữ/hạn mức nếu lệnh vẫn tồn tại. |
| AC-17 | Lệnh bị từ chối/hủy/hết hạn. | Giải phóng khoản giữ và hạn mức đúng trạng thái; không đảo bút toán đã ghi sổ bằng thao tác hủy. |
| AC-18 | Lệnh đã ghi nợ/đang clearing khi quyền thay đổi. | Tra soát trạng thái thanh toán; không tạo lệnh mới hoặc ghi nợ lần hai. |
| AC-19 | Retry cùng hành động phê duyệt. | Chỉ một lượt duyệt được tính; trả trạng thái hành động gốc. |
| AC-20 | Hai người duyệt độc lập. | Ghi nhận hai sự kiện riêng nếu cả hai có quyền hợp lệ và thuộc quorum. |
| AC-21 | Retry cùng lệnh chuyển tiền. | Chỉ một lần ghi nợ/ghi có; không tiêu thụ hạn mức lần hai. |
| AC-22 | Hai lệnh chuyển tiền độc lập cùng tài khoản. | Hai mã và hai luồng phê duyệt riêng; kiểm tra số dư/hạn mức sau lệnh trước. |
| AC-23 | Nhiều lệnh hàng loạt cùng chờ người duyệt. | Định tuyến từng lệnh; báo cáo đúng thành công/chờ/từ chối/chưa rõ. |
| AC-24 | Tải cao, quyền thay đổi đồng thời với phê duyệt. | Độ trễ p95/p99 đạt mục tiêu; không nhận hành động sau thời điểm thu hồi hoặc tính quorum sai. |
| AC-25 | Đối soát cuối ngày. | Khớp phiên bản quyền, lượt duyệt, quorum, khoản giữ, hạn mức, số dư, clearing và bút toán. |
| AC-26 | Tra cứu lịch sử lệnh. | Xem được ai đã duyệt, lúc nào, theo quyền/ma trận nào và cách xử lý sau thay đổi quyền. |

Một lệnh chỉ được tiếp tục thực hiện khi quorum hợp lệ theo quy tắc chuyển tiếp, các lượt duyệt gắn với đúng phiên bản nội dung, người thực hiện có quyền tại thời điểm hành động và các điều kiện tài khoản/hạn mức vẫn đạt. Thu hồi quyền ngăn hành động mới sau ngày giờ hiệu lực nhưng không tự xóa lịch sử hoặc đảo giao dịch đã ghi sổ; lượt duyệt cũ được giữ hay phải xác nhận lại phải có quy tắc rõ. Retry cùng một lượt duyệt hoặc cùng lệnh chuyển tiền chỉ trả trạng thái gốc và không làm tăng quorum/ghi nợ lần hai; hai người duyệt hoặc hai lệnh chuyển tiền độc lập phải được ghi nhận riêng. Khi kết quả chưa rõ, phải đối soát phiên bản quyền, mã lệnh, tài khoản nguồn, clearing, khoản giữ và bút toán trước khi cho phép thực hiện lại.
