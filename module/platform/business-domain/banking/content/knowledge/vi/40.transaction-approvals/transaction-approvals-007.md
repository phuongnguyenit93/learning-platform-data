# Từ chối, trả lại bổ sung và hủy lệnh chờ duyệt

Trong ngân hàng, lệnh thanh toán hoặc giao dịch có thể phải qua một hay nhiều cấp phê duyệt trước khi được thực hiện. Khi người có thẩm quyền kiểm tra yêu cầu, họ có thể **từ chối**, **trả lại để bổ sung/chỉnh sửa** hoặc người khởi tạo có thể **yêu cầu hủy khi lệnh còn chờ duyệt**. Ba quyết định này có ý nghĩa nghiệp vụ và tác động đến trạng thái, quyền thực hiện, khoản tiền giữ chỗ, hạn mức và dấu vết kiểm toán khác nhau.

Từ chối là quyết định không chấp thuận yêu cầu hiện tại; hồ sơ kết thúc theo nhánh từ chối và không được thực hiện. Trả lại là yêu cầu người khởi tạo bổ sung thông tin hoặc sửa sai; hồ sơ quay về trạng thái cần xử lý, giữ lịch sử phiên bản và phải được gửi duyệt lại. Hủy lệnh chờ duyệt là yêu cầu dừng giao dịch trước khi có hiệu lực thực hiện; ngân hàng phải xác định lệnh còn ở trạng thái có thể hủy hay đã được duyệt/chuyển sang thực thi. Một yêu cầu hủy không đồng nghĩa giao dịch đã hủy thành công.

Điểm kiểm soát quan trọng là **phê duyệt không đồng nghĩa với ghi sổ hoặc chuyển tiền**. Lệnh có thể đã được duyệt nhưng còn chờ cut-off, kiểm tra số dư, kiểm tra hạn mức, xác nhận ngoại hối hoặc gửi sang hệ thống thanh toán. Nếu lệnh đã ghi sổ hoặc đã gửi ra ngoài, không còn xử lý như một lệnh chờ duyệt; cần tra soát, thu hồi hoặc reversal theo trạng thái thực tế và quy tắc sản phẩm.

Bài này tập trung vào quyết định phê duyệt đối với giao dịch ngân hàng như chuyển tiền, thanh toán, chi lương, giải ngân, giao dịch ngoại tệ, chi từ tài khoản doanh nghiệp và lệnh có hạn mức. Cần làm rõ ai được quyết định, quyết định có hiệu lực lúc nào, tiền nào đang bị giữ, khi nào được giải phóng, hạn mức được hoàn lại ra sao và cách xử lý khi thao tác duyệt/hủy đến đồng thời. Kiến thức BA cơ bản và kỹ thuật hệ thống chung không phải trọng tâm.

Các tên trạng thái, ngưỡng phê duyệt, thời gian xử lý và bút toán dưới đây là mô hình nghiệp vụ minh họa. Quy tắc triển khai phải theo hợp đồng tài khoản, sản phẩm, biểu quyền, chính sách ngân hàng và quy định hiện hành.

## 1. Ba quyết định phải phân biệt

### 1.1. Từ chối yêu cầu phê duyệt

Từ chối là quyết định của người có thẩm quyền rằng yêu cầu hiện tại không được chấp thuận. Lý do có thể là:
- Giao dịch không phù hợp chính sách hoặc mục đích sử dụng tài khoản.
- Người khởi tạo không có quyền hoặc hồ sơ ủy quyền không hợp lệ.
- Người thụ hưởng, tài khoản nhận hoặc thông tin giao dịch không thể xác minh.
- Số tiền vượt hạn mức hoặc không đủ điều kiện phê duyệt.
- Có dấu hiệu gian lận, giao dịch bất thường hoặc rủi ro tuân thủ.
- Chứng từ không hợp lệ hoặc không đáp ứng điều kiện sản phẩm.
- Khách hàng yêu cầu giao dịch không còn phù hợp và quyết định từ chối được dùng để kết thúc yêu cầu hiện tại.

Sau khi từ chối, lệnh không được chuyển sang thực thi. Nếu khách hàng vẫn muốn giao dịch, phải tạo yêu cầu mới hoặc mở lại theo chính sách có kiểm soát; không sửa lệnh đã bị từ chối rồi coi như vẫn giữ nguyên quyết định cũ.

### 1.2. Trả lại để bổ sung hoặc chỉnh sửa

Trả lại là quyết định yêu cầu người khởi tạo bổ sung thông tin, chứng từ hoặc sửa dữ liệu trước khi trình duyệt lại. Ví dụ:
- Thiếu hóa đơn, hợp đồng hoặc chứng từ mục đích chuyển tiền.
- Tên người thụ hưởng không khớp hồ sơ.
- Thiếu mã số thuế, thông tin ngân hàng nhận hoặc nội dung thanh toán.
- Cần làm rõ phí do bên nào chịu.
- Cần bổ sung phê duyệt nội bộ của doanh nghiệp.
- Hạn mức hoặc số tiền cần điều chỉnh theo đề nghị hợp lệ.
- Cần xác minh ngày hiệu lực, ngày giá trị hoặc thông tin ngoại tệ.

Trả lại không phải là từ chối cuối cùng. Lệnh chưa được thực hiện; người khởi tạo có thể bổ sung và gửi lại theo thời hạn. Mỗi lần sửa phải tạo phiên bản hoặc bản ghi thay đổi để người duyệt thấy rõ nội dung trước/sau.

### 1.3. Hủy lệnh đang chờ duyệt

Hủy lệnh chờ duyệt là yêu cầu dừng một giao dịch trước khi nó được phê duyệt hoặc trước khi chuyển sang trạng thái không thể hủy. Yêu cầu có thể do:
- Người khởi tạo nhập sai người thụ hưởng hoặc số tiền.
- Doanh nghiệp thay đổi kế hoạch chi.
- Hóa đơn hoặc nghĩa vụ thanh toán bị hủy.
- Người trả phát hiện giao dịch trùng do thao tác tạo hai lệnh.
- Tài khoản không còn đủ số dư hoặc cần ưu tiên khoản chi khác.
- Khách hàng không muốn tiếp tục giao dịch.

Hủy chỉ hoàn tất khi hệ thống/ngân hàng xác nhận lệnh đang ở trạng thái có thể hủy, quyền yêu cầu hợp lệ và khoản giữ chỗ được giải phóng đúng một lần. Nếu lệnh đã được duyệt hoặc đang gửi đi, phải xử lý theo trạng thái mới; không giả định yêu cầu hủy đã dừng được giao dịch.

### 1.4. Bảng so sánh

| Tiêu chí | Từ chối | Trả lại bổ sung | Hủy lệnh chờ duyệt |
|---|---|---|---|
| Chủ thể quyết định | Người duyệt/cấp có thẩm quyền | Người duyệt hoặc bộ phận kiểm soát theo phân quyền | Người khởi tạo/chủ tài khoản hoặc người được ủy quyền; ngân hàng xác nhận trạng thái |
| Mục đích | Không chấp thuận yêu cầu | Yêu cầu sửa/bổ sung để xem xét lại | Dừng yêu cầu trước khi thực hiện |
| Trạng thái kết thúc | REJECTED | RETURNED/NEED_INFO, chờ người khởi tạo | CANCELLED nếu hủy thành công |
| Có thể gửi lại | Theo quy trình tạo yêu cầu mới hoặc mở lại có kiểm soát | Có, sau khi bổ sung và gửi duyệt lại | Chỉ tạo lệnh mới nếu khách hàng vẫn cần giao dịch |
| Được thực thi | Không | Không cho đến khi được duyệt lại | Không nếu hủy thành công trước điểm không thể hủy |
| Khoản giữ chỗ | Giải phóng theo quy tắc | Giữ hoặc giải phóng tùy thời gian chờ và chính sách | Giải phóng khi hủy thành công |
| Hạn mức đã giữ | Hoàn/giải phóng theo quy tắc reservation | Có thể giữ trong thời hạn bổ sung hoặc giải phóng | Hoàn/giải phóng theo trạng thái hủy |
| Lịch sử | Giữ quyết định từ chối và lý do | Giữ các phiên bản và yêu cầu bổ sung | Giữ yêu cầu hủy, người yêu cầu và kết quả |
| Thông báo | Nêu kết quả và lý do trong phạm vi được phép | Nêu rõ trường cần bổ sung và hạn trả lời | Nêu rõ hủy thành công, không thành công hoặc đang chờ xác minh |

## 2. Vòng đời lệnh và điểm có thể hủy

### 2.1. Các trạng thái nghiệp vụ tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| DRAFT | Người khởi tạo đang lập lệnh, chưa gửi duyệt |
| SUBMITTED | Đã gửi vào quy trình phê duyệt |
| PENDING_APPROVAL | Đang chờ một hoặc nhiều cấp duyệt |
| RETURNED | Đã trả lại để bổ sung/chỉnh sửa |
| RESUBMITTED | Đã bổ sung và gửi duyệt lại |
| PARTIALLY_APPROVED | Một số cấp đã duyệt, còn cấp khác chưa duyệt |
| APPROVED | Đã đủ phê duyệt theo ma trận quyền |
| REJECTED | Bị từ chối; không được thực hiện |
| CANCEL_REQUESTED | Đã nhận yêu cầu hủy, đang xác minh khả năng hủy |
| CANCELLED | Đã hủy thành công trước khi thực hiện |
| EXECUTION_PENDING | Đã duyệt, chờ kiểm tra cuối hoặc gửi thực hiện |
| SENT_TO_NETWORK | Đã gửi sang mạng thanh toán/đối tác |
| POSTED | Đã ghi sổ theo trạng thái sản phẩm |
| UNKNOWN | Chưa xác định kết quả ở một chặng |
| FAILED | Thực hiện thất bại theo kết quả đã xác nhận |
| REVERSED/RETURNED_FUNDS | Đã có giao dịch đảo/tiền trả lại theo quy trình riêng |

Một số trạng thái có thể được biểu diễn bằng cờ riêng thay vì một trường duy nhất. Ví dụ PARTIALLY_APPROVED vừa có trạng thái chờ duyệt vừa lưu danh sách người đã duyệt. Không được gộp APPROVED với POSTED vì chúng có ý nghĩa khác nhau.

### 2.2. Các điểm kiểm soát hủy

| Vị trí của lệnh | Có thể hủy theo luồng chờ duyệt? | Hành động nghiệp vụ |
|---|---|---|
| DRAFT, chưa gửi | Có thể xóa/hủy theo quyền người lập | Không có quyết định phê duyệt; giải phóng reservation nếu đã tạo |
| SUBMITTED/PENDING_APPROVAL | Có thể yêu cầu hủy | Xác minh quyền, trạng thái và kết quả duyệt đồng thời |
| RETURNED | Có thể hủy yêu cầu đang bổ sung | Kết thúc hồ sơ; xử lý reservation theo chính sách |
| PARTIALLY_APPROVED | Có thể yêu cầu hủy, cần kiểm tra các cấp đã duyệt | Dừng bước duyệt tiếp; giữ lịch sử các phê duyệt trước |
| APPROVED nhưng chưa thực thi | Không còn là hủy lệnh chờ duyệt; có thể có luồng hủy trước thực thi riêng | Kiểm tra trạng thái execution, reservation và quyền hủy |
| EXECUTION_PENDING | Chỉ hủy nếu chưa phát sinh hành động không thể đảo | Kiểm tra hàng chờ thực thi và kết quả gửi |
| SENT_TO_NETWORK | Thông thường không thể hủy trực tiếp như lệnh chờ duyệt | Gửi yêu cầu recall/stop nếu mạng và trạng thái cho phép; theo dõi xác nhận |
| POSTED | Không thể hủy lệnh gốc | Reversal/hoàn trả/điều chỉnh bằng giao dịch mới có căn cứ |
| UNKNOWN | Chưa được kết luận hủy thành công | Tra cứu giao dịch gốc, đối tác, sổ cái và trạng thái tiền |

Điểm không thể hủy phụ thuộc sản phẩm và kênh. Ví dụ chuyển nội bộ chưa ghi sổ có thể dừng được; chuyển nhanh liên ngân hàng sau khi đã gửi lệnh có thể không thu hồi được. Hệ thống phải lưu rõ mốc thời gian và kết quả từng chặng.

### 2.3. Phê duyệt đủ cấp không có nghĩa đã trừ tiền

Lệnh có thể được phê duyệt lúc 10:00 nhưng chỉ thực hiện lúc 10:15 do chờ cut-off, kiểm tra số dư, kiểm tra hạn mức hoặc xác nhận điều kiện. Trong khoảng thời gian này:
- Lệnh đã được phê duyệt.
- Khoản tiền có thể vẫn bị giữ chỗ.
- Chưa chắc đã có bút toán ghi Nợ cuối cùng.
- Lệnh có thể còn được phép hủy theo quy tắc sản phẩm.
- Hủy sau phê duyệt phải được lưu như một hành động riêng, có quyền và kết quả riêng.

## 3. Hồ sơ lệnh và dữ liệu cần có để quyết định

### 3.1. Thông tin giao dịch

Hồ sơ phê duyệt cần thể hiện:
- Transaction ID duy nhất.
- Customer ID và tài khoản nguồn.
- Tên chủ tài khoản và loại tài khoản.
- Người thụ hưởng, tài khoản nhận và ngân hàng nhận.
- Số tiền, đồng tiền, phí và bên chịu phí.
- Loại giao dịch, kênh và phương thức thanh toán.
- Ngày tạo, ngày gửi duyệt, ngày giá trị và thời điểm dự kiến thực hiện.
- Nội dung thanh toán và mục đích.
- Hóa đơn, hợp đồng, bảng lương hoặc chứng từ liên quan.
- Trạng thái số dư, số tiền giữ chỗ và hạn mức.
- Trạng thái kiểm tra tuân thủ/gian lận nếu có.
- Danh sách cấp duyệt và thời hạn xử lý.

### 3.2. Hồ sơ quyền phê duyệt

Cần xác định:
- Chủ tài khoản hoặc doanh nghiệp.
- Người khởi tạo.
- Người duyệt từng cấp.
- Người được ủy quyền và phạm vi ủy quyền.
- Hạn mức theo người dùng, tài khoản, loại giao dịch và ngày.
- Quy tắc một người duyệt hay nhiều người đồng duyệt.
- Quy tắc người lập không tự duyệt.
- Quy tắc xung đột lợi ích và người liên quan.
- Thời hạn ủy quyền và thời điểm hiệu lực.
- Cơ chế thay thế khi người duyệt vắng mặt.

Quyền hủy lệnh cũng cần được định nghĩa riêng. Người được phép tạo lệnh chưa chắc được quyền hủy sau khi đã có người duyệt; người có quyền xem lệnh không mặc nhiên có quyền từ chối hoặc sửa lệnh.

### 3.3. Dữ liệu số dư và hạn mức

Trước khi quyết định, người duyệt cần thấy các số liệu có liên quan:
- Số dư sổ cái.
- Số dư khả dụng.
- Tổng khoản giữ chỗ.
- Khoản phong tỏa.
- Khoản ghi Nợ đang chờ.
- Hạn mức giao dịch theo ngày.
- Hạn mức người dùng.
- Hạn mức tài khoản/doanh nghiệp.
- Phần hạn mức đã dùng, đã giữ và còn khả dụng.
- Các lệnh khác đang chờ duyệt hoặc thực thi.

Không cộng khoản giữ chỗ vào số dư khả dụng lần nữa nếu số dư khả dụng đã trừ khoản giữ. Cần hiển thị thời điểm cập nhật số dư để người duyệt biết dữ liệu có còn phù hợp.

## 4. Từ chối: điều kiện, lý do và hệ quả

### 4.1. Khi nào nên từ chối

Từ chối phù hợp khi yêu cầu hiện tại không thể được chấp thuận theo chính sách, hợp đồng, quyền hoặc quy định. Ví dụ:
- Người khởi tạo không có quyền lập giao dịch.
- Tài khoản nguồn bị đóng hoặc không được phép giao dịch.
- Người thụ hưởng không hợp lệ hoặc không thể xác minh.
- Mục đích thanh toán không được phép.
- Giao dịch vi phạm hạn mức và không có cơ chế xin ngoại lệ.
- Có dấu hiệu giả mạo hoặc gian lận cần dừng giao dịch.
- Chứng từ xác định là giả hoặc không hợp lệ.
- Yêu cầu không đáp ứng điều kiện pháp lý hoặc tuân thủ.

Nếu chỉ thiếu tài liệu có thể bổ sung, trả lại thường phù hợp hơn từ chối. Tuy nhiên, chính sách có thể yêu cầu từ chối khi thiếu điều kiện bắt buộc tại thời điểm gửi.

### 4.2. Mã lý do từ chối

Ngân hàng nên dùng nhóm mã lý do nhất quán, ví dụ:

| Mã tham khảo | Nhóm lý do | Mô tả |
|---|---|---|
| R01 | INVALID_AUTHORITY | Người lập/ủy quyền không hợp lệ |
| R02 | ACCOUNT_RESTRICTED | Tài khoản bị hạn chế hoặc không đủ điều kiện |
| R03 | LIMIT_EXCEEDED | Vượt hạn mức không có ngoại lệ hợp lệ |
| R04 | INSUFFICIENT_FUNDS | Không đủ tiền theo quy tắc tại thời điểm kiểm tra |
| R05 | INVALID_BENEFICIARY | Thông tin người thụ hưởng không hợp lệ |
| R06 | INVALID_PURPOSE | Mục đích không được phép |
| R07 | COMPLIANCE_HOLD | Không thể chấp thuận do yêu cầu tuân thủ |
| R08 | FRAUD_SUSPECTED | Có dấu hiệu gian lận |
| R09 | DOCUMENT_INVALID | Chứng từ không hợp lệ |
| R10 | CUSTOMER_WITHDRAWN | Khách hàng rút yêu cầu theo quy trình |
| R11 | DUPLICATE_REQUEST | Yêu cầu trùng đã được xác định là cùng giao dịch |
| R12 | OTHER_APPROVED_REASON | Lý do khác có giải thích và cấp duyệt phù hợp |

Mã chỉ là nhóm phân loại. Nội dung thông báo cho khách hàng phải theo chính sách bảo mật và tuân thủ; không tiết lộ thông tin cảnh báo nội bộ hoặc dữ liệu điều tra.

### 4.3. Tác động đến khoản giữ chỗ

Nếu lệnh đã giữ 50 triệu VND khi gửi duyệt, sau khi từ chối:
- Không ghi Nợ thanh toán cho người thụ hưởng.
- Giải phóng khoản giữ chỗ 50 triệu theo trạng thái từ chối có hiệu lực.
- Số dư khả dụng tăng tương ứng nếu không có giữ chỗ/phong tỏa khác.
- Hạn mức đã reserve được giải phóng theo quy tắc.
- Lưu Journal/Reservation Reference cho sự kiện giải phóng nếu hệ thống ghi sổ khoản giữ.
- Không xóa lịch sử khoản giữ trước đó.

Nếu tiền chưa từng bị giữ chỗ, không tạo một bút toán giải phóng giả. Nếu khoản tiền đã bị ghi Nợ do lỗi hoặc do giao dịch đã đi qua điểm thực thi, cần xử lý reversal/hoàn trả, không chỉ đổi trạng thái sang REJECTED.

### 4.4. Từ chối không phải reversal

Từ chối xảy ra trước khi giao dịch được thực hiện. Reversal là một giao dịch điều chỉnh/đảo sau khi đã có bút toán gốc hoặc tiền đã di chuyển. Hai hành động khác nhau về thời điểm, hồ sơ, số dư và thẩm quyền.

## 5. Trả lại bổ sung: cách xử lý và gửi duyệt lại

### 5.1. Khi nào trả lại

Trả lại phù hợp khi giao dịch có thể tiếp tục sau khi bổ sung hoặc chỉnh sửa:
- Thiếu chứng từ chứng minh mục đích.
- Thiếu chữ ký hoặc phê duyệt doanh nghiệp.
- Sai nội dung chuyển khoản hoặc mã hóa đơn.
- Thiếu thông tin người hưởng.
- Cần làm rõ số tiền ròng, phí hoặc ngoại tệ.
- Thiếu xác nhận tài khoản nhận.
- Cần bổ sung tài liệu về giao dịch thương mại hoặc dịch vụ.

Người duyệt phải chỉ rõ trường nào cần bổ sung, tài liệu nào cần nộp và thời hạn phản hồi. Lý do “cần kiểm tra thêm” không đủ nếu người lập không biết cần bổ sung điều gì.

### 5.2. Nội dung trả lại

Thông báo trả lại cần có:
- Transaction ID.
- Phiên bản lệnh đang được xem xét.
- Danh sách trường/chứng từ cần bổ sung.
- Lý do nghiệp vụ.
- Người/bộ phận yêu cầu.
- Thời hạn bổ sung.
- Tác động tạm thời đến khoản giữ chỗ và hạn mức.
- Cách gửi lại và cấp duyệt sẽ được thực hiện lại.

### 5.3. Sửa lệnh và quản lý phiên bản

Khi người khởi tạo bổ sung:
- Lưu phiên bản cũ và nội dung đã gửi.
- Tạo phiên bản mới có trường thay đổi.
- Lưu chứng từ mới và người gửi.
- Xác định thay đổi có làm thay đổi số tiền, người thụ hưởng, tài khoản nguồn, ngày giá trị hoặc mục đích không.
- Chạy lại các kiểm tra và cấp phê duyệt bắt buộc.
- Không giữ phê duyệt cũ nếu nội dung quan trọng đã thay đổi.

Ví dụ, lệnh chuyển 50 triệu cho Nhà cung cấp A được trả lại vì thiếu hóa đơn. Nếu người lập bổ sung hóa đơn nhưng không thay đổi nội dung lệnh, các phê duyệt đã có có thể được giữ nếu chính sách cho phép. Nếu người lập đổi người hưởng sang Nhà cung cấp B hoặc tăng số tiền lên 70 triệu, phải đánh giá lại và lấy phê duyệt theo nội dung mới.

### 5.4. Khoản giữ chỗ trong thời gian bổ sung

Ngân hàng cần quy định rõ khoản giữ chỗ:
- Tiếp tục giữ trong một thời hạn ngắn để giữ khả năng thực hiện.
- Giải phóng khi trả lại và chỉ reserve lại khi gửi duyệt lại.
- Giữ một phần nếu có nghĩa vụ hoặc sản phẩm cho phép.

Không có một quy tắc chung cho mọi sản phẩm. Nếu giữ tiền trong thời gian dài, phải hiển thị ngày hết hạn và cơ chế giải phóng tự động. Nếu giải phóng rồi gửi lại, lần reserve mới phải có tham chiếu riêng và không cộng dồn với khoản cũ.

### 5.5. Hết thời hạn bổ sung

Nếu người khởi tạo không bổ sung trước hạn:
- Chuyển hồ sơ sang EXPIRED hoặc CANCELLED theo chính sách.
- Giải phóng khoản giữ chỗ và hạn mức còn giữ.
- Gửi thông báo kết quả.
- Lưu lịch sử lý do trả lại và hết hạn.
- Nếu vẫn cần giao dịch, tạo yêu cầu mới hoặc mở lại theo quy trình.

Không để lệnh RETURNED tồn tại vô thời hạn mà vẫn giữ tiền hoặc hạn mức.

## 6. Hủy lệnh chờ duyệt

### 6.1. Ai được yêu cầu hủy

Tùy loại khách hàng và tài khoản, người có quyền có thể là:
- Người khởi tạo lệnh.
- Chủ tài khoản.
- Người đại diện theo pháp luật.
- Người được ủy quyền có quyền hủy.
- Quản trị viên doanh nghiệp theo biểu quyền.
- Cấp vận hành ngân hàng khi có căn cứ và quyền kiểm soát.

Người phê duyệt không tự động có quyền hủy thay khách hàng. Nhân viên ngân hàng có quyền khóa xử lý trong trường hợp tuân thủ cũng không mặc nhiên có quyền xóa lệnh hoặc sửa chỉ thị của khách hàng.

### 6.2. Điều kiện chấp nhận yêu cầu hủy

Trước khi hủy, cần kiểm tra:
- Transaction ID và phiên bản lệnh.
- Trạng thái hiện tại.
- Lệnh đã có đủ phê duyệt chưa.
- Có đang ở bước kiểm tra cuối hoặc gửi sang mạng không.
- Đã ghi Nợ hoặc ghi Có chưa.
- Có khoản giữ chỗ/reservation nào đang hoạt động.
- Có lệnh phụ thuộc như chi lương, giải ngân hoặc thanh toán theo lô không.
- Người yêu cầu có quyền hủy.
- Có yêu cầu tuân thủ/phong tỏa đang chặn thao tác không.

### 6.3. Xử lý hủy thành công

Khi xác nhận lệnh còn ở trạng thái chờ duyệt và yêu cầu hủy hợp lệ:
1. Khóa quyết định trên đúng Transaction ID và phiên bản.
2. Chuyển trạng thái sang CANCELLED.
3. Dừng các cấp phê duyệt còn lại.
4. Giải phóng reservation tiền và hạn mức đúng một lần.
5. Không tạo bút toán thanh toán cho người thụ hưởng.
6. Ghi nhận người yêu cầu, người xác nhận, thời điểm và lý do.
7. Thông báo kết quả cho người khởi tạo và các cấp duyệt liên quan.

Nếu không có reservation, không ghi bút toán giải phóng. Nếu tiền đã bị ghi Nợ, phải xác định giao dịch đã thực thi hay chưa và xử lý bằng quy trình phù hợp.

### 6.4. Hủy không thành công

Nếu lệnh đã được duyệt, đã gửi sang mạng hoặc đã ghi sổ:
- Từ chối yêu cầu hủy theo luồng chờ duyệt.
- Trả trạng thái hiện tại và chỉ rõ lệnh đã vượt điểm hủy.
- Nếu có thể recall, khởi tạo yêu cầu thu hồi riêng.
- Theo dõi phản hồi ngân hàng nhận/mạng thanh toán.
- Nếu đã ghi sổ, thực hiện reversal hoặc hoàn trả khi có căn cứ.
- Không báo CANCELLED khi chỉ mới gửi yêu cầu recall.

### 6.5. Hủy một lệnh trong lô

Lệnh chi lương hoặc thanh toán hàng loạt có thể có một mã lô và nhiều giao dịch con. Cần xác định:
- Hủy toàn bộ lô hay chỉ một dòng.
- Những dòng đã duyệt/đã gửi/đã ghi sổ.
- Tổng tiền giữ chỗ của lô.
- Dòng nào có thể hủy độc lập.
- Có quy tắc tất cả hoặc không giao dịch không.
- Kết quả từng dòng và tổng lô.

Không đánh dấu cả lô CANCELLED nếu một số giao dịch con đã được thực hiện. Báo cáo phải tách số thành công, chờ, bị từ chối, hủy và UNKNOWN.

## 7. Cạnh tranh giữa duyệt, từ chối và hủy

### 7.1. Người duyệt và người khởi tạo thao tác đồng thời

Có thể người khởi tạo yêu cầu hủy đúng lúc người duyệt nhấn phê duyệt. Ngân hàng cần có một kết quả quyết định duy nhất dựa trên trạng thái và phiên bản được xác nhận:
- Nếu hủy được chấp nhận trước khi phê duyệt có hiệu lực, lệnh chuyển CANCELLED và thao tác duyệt sau đó phải bị từ chối.
- Nếu phê duyệt hoàn tất trước, yêu cầu hủy phải được đánh giá theo luồng hủy sau phê duyệt; không ghi đè thành hủy chờ duyệt.
- Nếu kết quả chưa rõ, giữ CANCEL_REQUESTED/UNKNOWN và tra cứu trạng thái gốc trước khi giải phóng tiền hoặc gửi lại lệnh.

### 7.2. Hai người duyệt cùng quyết định

Nếu hai người cùng mở một yêu cầu và một người từ chối trong khi người kia phê duyệt, chỉ một quyết định hợp lệ được ghi nhận theo thứ tự và quy tắc phê duyệt. Quyết định đến sau phải đọc trạng thái mới và không được ghi đè.

### 7.3. Hủy sau khi một cấp đã duyệt

Nếu giao dịch yêu cầu hai cấp duyệt và cấp thứ nhất đã duyệt, người khởi tạo vẫn có thể yêu cầu hủy nếu chính sách cho phép. Cần:
- Lưu quyết định của cấp thứ nhất.
- Dừng cấp tiếp theo nếu hủy thành công.
- Giải phóng reservation.
- Ghi rõ hủy sau phê duyệt một phần.
- Không xóa lịch sử hoặc giả lập cấp thứ nhất chưa từng duyệt.

### 7.4. Gửi duyệt lại trong lúc yêu cầu hủy đang xử lý

Khi trạng thái CANCEL_REQUESTED hoặc UNKNOWN, không cho gửi lại cùng lệnh hoặc tạo bản thực thi khác cho đến khi kết quả hủy được xác nhận. Nếu hủy thất bại vì lệnh đã được duyệt, chuyển sang trạng thái thực tế và xử lý theo quy trình tương ứng.

## 8. Tác động đến số dư, khoản giữ chỗ và bút toán

### 8.1. Phân biệt số dư sổ cái và số dư khả dụng

Giả sử tài khoản doanh nghiệp có:
- Số dư sổ cái: 200.000.000 VND.
- Khoản phong tỏa khác: 20.000.000 VND.
- Khoản giữ chỗ cho lệnh đang chờ duyệt: 50.000.000 VND.

Số dư khả dụng theo mô hình đơn giản:

\[
200.000.000 - 20.000.000 - 50.000.000
= 130.000.000\ \text{VND}
\]

Nếu lệnh bị từ chối hoặc hủy thành công, khoản giữ chỗ 50 triệu được giải phóng. Số dư sổ cái vẫn 200 triệu; số dư khả dụng trở thành 180 triệu nếu không có thay đổi khác. Không ghi giảm số dư sổ cái 50 triệu khi chỉ reserve tiền.

### 8.2. Bút toán giữ chỗ

Cách ghi nhận phụ thuộc hệ thống kế toán và sản phẩm. Nếu khoản giữ chỗ chỉ là reservation quản trị, có thể không phát sinh bút toán GL; hệ thống quản lý số tiền giữ và giảm số dư khả dụng.

Nếu ngân hàng sử dụng tài khoản ngoại bảng/tài khoản kiểm soát cho cam kết giữ tiền, phải có bút toán đối ứng theo sơ đồ tài khoản. Dù mô hình nào, không được coi reservation là thanh toán cuối cùng.

### 8.3. Từ chối hoặc hủy khi reservation đang tồn tại

Ví dụ lệnh chuyển 50 triệu đã giữ chỗ. Khi từ chối/hủy thành công:
- Hủy reservation đang hoạt động.
- Ghi nhận sự kiện giải phóng có tham chiếu tới reservation gốc.
- Số dư khả dụng tăng 50 triệu.
- Số dư sổ cái không thay đổi do sự kiện giải phóng.
- Hạn mức được giữ cho lệnh được giải phóng theo quy tắc.
- Không giải phóng lại nếu thông điệp hủy được gửi lại.

### 8.4. Lệnh đã ghi Nợ

Nếu lệnh đã ghi Nợ tài khoản:
- Không thể chỉ giải phóng reservation để đưa số dư trở lại.
- Cần xác định tiền đã chuyển tới đâu.
- Nếu giao dịch bị trả lại, ghi nhận tiền về và reversal/hoàn theo bút toán gốc.
- Nếu recall thành công, ghi nhận khoản tiền thu hồi theo xác nhận thực tế.
- Nếu recall thất bại, tiếp tục tra soát; không ghi Có giả định.

### 8.5. Ví dụ bút toán chuyển tiền nội bộ

Giả sử lệnh chuyển nội bộ 50 triệu từ tài khoản A sang tài khoản B được duyệt và thực hiện. Bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 50.000.000 | |
| Tiền gửi phải trả khách hàng B | | 50.000.000 |

Nếu lệnh bị từ chối/hủy trước khi ghi sổ, không phát sinh bút toán chuyển tiền này. Nếu reservation đã được quản lý ngoài sổ cái, chỉ hủy reservation. Nếu giao dịch đã ghi sổ rồi mới phát hiện cần trả lại, dùng giao dịch đảo/hoàn có tham chiếu đến bút toán gốc, không xóa bút toán ban đầu.

### 8.6. Phí và phí hủy

Phí lập lệnh, phí chuyển tiền hoặc phí hủy phải theo biểu phí/hợp đồng và thời điểm phát sinh. Nếu giao dịch chưa thực hiện và biểu phí không quy định phí hủy, không tự thu phí. Nếu phí đã phát sinh hợp lệ, phải ghi riêng, thông báo rõ và không trộn vào số tiền gốc được giải phóng.

## 9. Tác động đến hạn mức và quyền phê duyệt

### 9.1. Hạn mức được giữ khi gửi duyệt

Tùy sản phẩm, ngân hàng có thể giữ hạn mức ngay khi gửi lệnh hoặc chỉ giữ khi được duyệt. Phải phân biệt:
- Hạn mức tổng được cấp.
- Hạn mức đã sử dụng.
- Hạn mức đang được giữ cho lệnh chờ duyệt.
- Hạn mức còn khả dụng.
- Hạn mức bị khóa do rà soát.
- Hạn mức đã giải phóng do từ chối/hủy/hết hạn.

Không vừa trừ hạn mức khả dụng khi reserve, vừa trừ thêm lần nữa khi phê duyệt nếu reservation vẫn còn hiệu lực.

### 9.2. Khi từ chối hoặc hủy

Nếu lệnh chưa thực hiện, phần hạn mức giữ cho lệnh phải được giải phóng đúng một lần. Nếu lệnh đã sử dụng hạn mức thực tế do giải ngân/bảo lãnh/phát hành cam kết, không hoàn hạn mức chỉ vì có yêu cầu hủy sau đó. Cần căn cứ vào bút toán và nghĩa vụ đã phát sinh.

### 9.3. Thay đổi số tiền khi trả lại

Nếu lệnh được trả lại và người lập giảm số tiền từ 50 triệu xuống 40 triệu:
- Hủy reservation 50 triệu cũ hoặc điều chỉnh theo quy trình.
- Kiểm tra hạn mức theo số tiền 40 triệu.
- Tạo reservation mới 40 triệu nếu chính sách giữ hạn mức từ lúc gửi.
- Lấy lại phê duyệt theo ma trận áp dụng cho số tiền và nội dung mới.
- Không để cả 50 triệu cũ và 40 triệu mới cùng bị giữ.

Nếu tăng từ 50 lên 70 triệu, phải kiểm tra hạn mức còn lại và cấp duyệt phù hợp; không chỉ bổ sung 20 triệu vào reservation mà bỏ qua kiểm tra ngưỡng phê duyệt mới.

### 9.4. Ngưỡng duyệt theo số tiền

Ví dụ chính sách doanh nghiệp:
- Đến 100 triệu: một người duyệt.
- Trên 100 đến 500 triệu: hai người duyệt.
- Trên 500 triệu: hai người duyệt và một cấp kiểm soát ngân hàng.

Đây là ngưỡng giả định. Nếu người lập sửa lệnh từ 90 triệu lên 120 triệu, quy trình phải chuyển sang yêu cầu hai người duyệt. Nếu giảm từ 120 xuống 90 triệu, không tự động bỏ một phê duyệt đã bắt buộc nếu chính sách không cho phép; phải áp dụng ma trận theo phiên bản lệnh mới.

## 10. Phân quyền và kiểm soát maker-checker

### 10.1. Người lập và người duyệt

Người lập (maker) tạo lệnh và chịu trách nhiệm về dữ liệu đầu vào. Người duyệt (checker/approver) kiểm tra tính hợp lệ, mục đích, người hưởng, số tiền, quyền và điều kiện. Một người không được tự duyệt lệnh của mình nếu chính sách yêu cầu maker-checker.

### 10.2. Phê duyệt nhiều cấp

Lệnh có thể cần:
- Một người duyệt.
- Hai người duyệt độc lập.
- Một người duyệt theo hạn mức và một người duyệt theo loại giao dịch.
- Người duyệt doanh nghiệp và cấp kiểm soát ngân hàng.
- Người có thẩm quyền ngoại lệ.

Cần xác định phê duyệt tuần tự hay song song, có cho phép một người duyệt nhiều vai trò hay không và điều kiện thay thế khi người duyệt vắng mặt.

### 10.3. Quyền từ chối

Người duyệt có quyền từ chối trong phạm vi được giao. Lý do từ chối phải phù hợp với mã lý do và không được sử dụng để che giấu lỗi thao tác. Một người chỉ có quyền xem không được từ chối lệnh.

### 10.4. Quyền trả lại

Người duyệt hoặc bộ phận kiểm soát có thể trả lại nếu vai trò cho phép. Phải chỉ rõ yêu cầu bổ sung. Nếu thay đổi liên quan đến thông tin trọng yếu, người duyệt phải xem lại toàn bộ nội dung ảnh hưởng.

### 10.5. Quyền hủy

Cấu hình quyền hủy có thể khác theo giai đoạn:
- Người lập được hủy trước khi gửi duyệt.
- Người lập hoặc chủ tài khoản được yêu cầu hủy khi chờ duyệt.
- Quản trị viên doanh nghiệp có thể hủy lệnh của đơn vị trong phạm vi ủy quyền.
- Khi đã duyệt, cần cấp quyền hủy sau duyệt riêng.
- Khi đã gửi mạng, chỉ thực hiện recall theo quy trình riêng.

Không gán quyền hủy toàn cục cho tất cả người duyệt chỉ vì họ có quyền phê duyệt.

## 11. Thời hạn, cut-off và hiệu lực lệnh

### 11.1. Lệnh chờ quá thời hạn

Lệnh có thể hết hạn nếu không được duyệt trong thời gian quy định. Khi hết hạn:
- Không tiếp tục thực thi.
- Chuyển EXPIRED hoặc trạng thái tương đương.
- Giải phóng reservation và hạn mức nếu còn.
- Thông báo người khởi tạo.
- Lưu lịch sử cấp duyệt chưa hoàn tất.

### 11.2. Cut-off chuyển tiền

Nếu lệnh được duyệt sau cut-off, giao dịch có thể chuyển sang ngày làm việc tiếp theo theo điều kiện sản phẩm. Người duyệt cần biết ngày giá trị dự kiến. Nếu khách hàng không còn muốn giao dịch vào ngày mới, có thể yêu cầu hủy trước khi thực thi nếu còn trong cửa sổ cho phép.

### 11.3. Ngày giá trị và hiệu lực phê duyệt

Phê duyệt có thể có thời hạn hiệu lực. Nếu lệnh chưa thực hiện sau thời hạn đó, cần kiểm tra lại số dư, hạn mức, tỷ giá, người thụ hưởng và chứng từ. Không dùng phê duyệt cũ vô thời hạn cho lệnh đã thay đổi điều kiện thị trường hoặc dữ liệu khách hàng.

### 11.4. Lệnh theo lịch

Lệnh định kỳ hoặc lệnh tương lai có thể được phê duyệt một lần cho nhiều kỳ hoặc phải duyệt từng lần. Nếu hủy một kỳ:
- Không hủy toàn bộ lịch nếu khách hàng chỉ yêu cầu hủy một kỳ.
- Không thay đổi các kỳ đã thực hiện.
- Cập nhật kỳ chưa thực hiện theo quyền và thỏa thuận.
- Đối soát reservation từng kỳ nếu có.

## 12. Xử lý theo loại giao dịch ngân hàng

### 12.1. Chuyển tiền nội bộ

Nếu bị từ chối/hủy trước ghi sổ, không ghi Nợ tài khoản nguồn hoặc Có tài khoản nhận. Nếu đã giữ tiền, giải phóng đúng một lần. Nếu đã ghi sổ, xử lý hoàn/đảo theo giao dịch mới và quyền phù hợp.

### 12.2. Chuyển tiền liên ngân hàng

Nếu còn trong hàng chờ duyệt, có thể hủy theo quyền. Nếu đã gửi sang mạng thanh toán, hủy lệnh chờ duyệt không còn phù hợp; cần recall/tra soát theo khả năng kênh. Phải phân biệt:
- Chưa gửi đi.
- Đã gửi nhưng chưa có xác nhận nhận.
- Đã được ngân hàng nhận chấp nhận.
- Đã quyết toán.
- Bị trả lại.

Không giải phóng tiền giữ chỗ nếu nghĩa vụ thanh toán đã được gửi và chưa rõ kết quả, trừ khi quy tắc kênh cho phép và có căn cứ.

### 12.3. Chi lương

Lệnh chi lương có thể chứa nhiều người hưởng. Từ chối/hủy toàn lô và hủy một nhân viên là hai hành động khác nhau. Phải xác định:
- Danh sách dòng chi.
- Tổng tiền và số dòng.
- Dòng nào đã duyệt.
- Dòng nào đã gửi mạng.
- Tổng reservation.
- Quy tắc xử lý dòng lỗi.
- Tác động đến bảng lương và thông báo người lao động.

Không đánh dấu toàn lô hủy nếu một số khoản đã được thanh toán.

### 12.4. Thanh toán hóa đơn

Khi thiếu hóa đơn hoặc thông tin đối chiếu, có thể trả lại để bổ sung. Nếu hóa đơn bị hủy hoặc doanh nghiệp không còn nghĩa vụ, có thể từ chối hoặc hủy theo quyền. Nếu tiền đã chuyển, phải tra soát/đòi hoàn, không đổi trạng thái lệnh cũ thành CANCELLED.

### 12.5. Giải ngân khoản vay

Phê duyệt giải ngân có thể gắn với điều kiện hợp đồng, chứng từ mục đích, tài sản bảo đảm và hạn mức. Trả lại khi thiếu chứng từ; từ chối nếu điều kiện giải ngân không được đáp ứng hoặc quyết định tín dụng hết hiệu lực. Nếu hủy trước giải ngân, giải phóng reservation hạn mức chưa sử dụng theo quyết định. Nếu tiền đã giải ngân, việc khách hàng muốn hủy không xóa dư nợ; phải có tất toán/hoàn trả khoản vay.

### 12.6. Giao dịch ngoại tệ

Nếu lệnh ngoại tệ được duyệt nhưng chưa khớp hoặc chưa xác nhận tỷ giá, hủy theo điều kiện giao dịch. Nếu đã khớp/đã xác nhận, có thể phát sinh nghĩa vụ thị trường; không hủy như lệnh chuyển tiền chưa thực hiện. Phải xác định phí, chênh lệch tỷ giá và giao dịch đối ứng.

### 12.7. Lệnh trích nợ tự động

Nếu khách hàng yêu cầu hủy lệnh đang chờ duyệt hoặc chờ thực hiện, kiểm tra thời điểm cắt lệnh, thỏa thuận trích nợ và quyền rút ủy quyền. Nếu lệnh đã trích nợ, xử lý hoàn trả/tra soát theo quy tắc; không ghi nhận hủy lệnh cũ.

## 13. Tác động đến hồ sơ và thông báo khách hàng

### 13.1. Hồ sơ quyết định

Mỗi quyết định từ chối, trả lại hoặc hủy cần lưu:
- Transaction ID và phiên bản lệnh.
- Trạng thái trước/sau.
- Người thực hiện và vai trò.
- Thời điểm.
- Mã lý do và diễn giải.
- Chứng từ tham chiếu.
- Số tiền/reservation trước/sau.
- Hạn mức trước/sau.
- Kết quả cập nhật hệ thống liên quan.
- Thông báo đã gửi và kênh gửi.
- ID quyết định và liên kết với quyết định trước.

### 13.2. Thông báo từ chối

Thông báo nên nêu lệnh không được chấp thuận, lý do ở mức có thể tiết lộ, số tham chiếu và hướng xử lý tiếp theo. Với lý do tuân thủ hoặc chống gian lận, chỉ cung cấp nội dung được phép; không tiết lộ cảnh báo nội bộ.

### 13.3. Thông báo trả lại

Thông báo cần nêu cụ thể tài liệu hoặc trường thông tin cần bổ sung, thời hạn và cách gửi lại. Nếu khoản giữ chỗ được giải phóng hoặc tiếp tục giữ, phải nêu rõ để khách hàng hiểu số dư khả dụng.

### 13.4. Thông báo hủy

Chỉ thông báo “đã hủy” sau khi trạng thái CANCELLED được xác nhận và reservation đã được xử lý. Nếu đang kiểm tra hoặc chưa rõ kết quả, thông báo “đang xử lý yêu cầu hủy” hoặc trạng thái tương đương; không khẳng định tiền đã được giải phóng.

## 14. Retry, lệnh trùng và hai giao dịch hợp lệ

### 14.1. Một yêu cầu duyệt bị gửi lại

Giả sử lệnh TX-AP-001 chuyển 50 triệu VND đã được gửi vào hàng chờ phê duyệt. Do timeout, người lập nhấn gửi lại hoặc hệ thống nhận lại cùng yêu cầu có Transaction ID gốc và cùng nội dung. Đây là retry của cùng lệnh.

Hệ thống cần:
- Tra cứu Transaction ID gốc và phiên bản.
- So sánh tài khoản nguồn, người hưởng, số tiền, đồng tiền, ngày giá trị và nội dung.
- Gắn attempt mới vào hồ sơ gốc.
- Trả trạng thái hiện tại của lệnh.
- Không tạo thêm một khoản giữ chỗ 50 triệu.
- Không tạo thêm một yêu cầu phê duyệt độc lập.
- Không gửi hai thông báo cùng nội dung như hai lệnh.
- Không thực hiện hai lần.

### 14.2. Hai lệnh độc lập cùng trừ tiền một tài khoản

Giả sử khách hàng thực sự tạo:
- TX-AP-101 chuyển 20 triệu VND cho Nhà cung cấp A.
- TX-AP-102 chuyển 20 triệu VND cho Nhà cung cấp A.

Hai lệnh có Transaction ID, mục đích và chỉ thị riêng. Khách hàng xác nhận cả hai; ngân hàng giữ tiền hai lần nếu chính sách reserve ngay khi gửi duyệt. Đây là hai yêu cầu độc lập, dù cùng tài khoản nguồn, người hưởng và số tiền.

Người duyệt phải xem từng lệnh và có thể chấp thuận cả hai nếu chúng hợp lệ. Không tự động gộp hoặc từ chối lệnh thứ hai chỉ vì giống dữ liệu. Nếu khách hàng muốn hủy một lệnh do nhập trùng, phải hủy đúng Transaction ID còn có thể hủy.

### 14.3. Cùng Transaction ID nhưng nội dung thay đổi

Nếu cùng Transaction ID nhưng số tiền, người hưởng, tài khoản nguồn hoặc ngày giá trị thay đổi, báo xung đột. Không ghi đè lệnh gốc. Người lập phải tạo phiên bản sửa đổi theo quy trình hoặc yêu cầu mới với liên kết rõ ràng.

### 14.4. Hai yêu cầu cùng số tiền nhưng khác giao dịch

Không dùng riêng số tiền, thời điểm gần nhau hoặc cùng người hưởng để xác định trùng. Hai giao dịch độc lập có thể hợp lệ và cùng làm giảm số dư khả dụng. Cần dựa trên định danh giao dịch, chỉ thị, bằng chứng khách hàng và trạng thái của từng lệnh.

### 14.5. Retry quyết định phê duyệt/từ chối/hủy

Nếu phản hồi của thao tác duyệt/từ chối/hủy timeout, tra cứu quyết định đã ghi nhận theo Transaction ID, phiên bản và Decision ID. Không tạo quyết định thứ hai. Nếu lệnh đã CANCELLED, retry hủy trả lại trạng thái đó; không giải phóng reservation lần hai. Nếu lệnh đã APPROVED, retry từ chối không được ghi đè kết quả đã có.

## 15. Ngoại lệ và cách xử lý

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Người lập thiếu chứng từ | Lệnh không đủ căn cứ | Trả lại và liệt kê rõ chứng từ cần bổ sung |
| Người lập không có quyền | Giao dịch trái ủy quyền | Từ chối và lưu căn cứ |
| Người duyệt không đủ hạn mức | Phê duyệt vượt quyền | Không ghi nhận quyết định; chuyển cấp đúng quyền |
| Người lập tự duyệt | Vi phạm maker-checker | Từ chối thao tác và lưu audit |
| Người duyệt đã hết ủy quyền | Quyết định không hợp lệ | Kiểm tra hiệu lực ủy quyền tại thời điểm duyệt |
| Tài khoản bị phong tỏa | Không được thực hiện giao dịch | Dừng phê duyệt/thực thi theo quyết định và quy định |
| Không đủ số dư | Có thể ghi Nợ vượt khả dụng | Kiểm tra lại số dư theo quy tắc; trả lại/từ chối |
| Vượt hạn mức ngày | Giao dịch vượt giới hạn | Từ chối hoặc yêu cầu ngoại lệ có thẩm quyền |
| Người thụ hưởng sai | Chuyển tiền nhầm | Trả lại nếu có thể sửa; từ chối nếu không hợp lệ |
| Khách hàng yêu cầu hủy khi đang chờ duyệt | Hủy nhầm lệnh khác | Xác minh Transaction ID, quyền và phiên bản |
| Hủy và duyệt đồng thời | Hai quyết định xung đột | Chỉ một chuyển trạng thái thành công; quyết định còn lại đọc trạng thái mới |
| Hủy sau khi đã gửi mạng | Khẳng định hủy sai | Chuyển sang recall/tra soát, không báo CANCELLED sớm |
| Lệnh đã ghi Nợ nhưng người dùng yêu cầu hủy | Làm sai số dư | Xử lý reversal/hoàn trả theo giao dịch gốc |
| Lệnh RETURNED quá hạn | Giữ tiền vô thời hạn | Hết hạn và giải phóng reservation theo chính sách |
| Sửa số tiền sau khi trả lại | Hạn mức/phê duyệt cũ không còn phù hợp | Tính lại reservation và cấp duyệt theo phiên bản mới |
| Đổi người hưởng sau khi đã duyệt một cấp | Dùng phê duyệt cũ cho người khác | Hủy hiệu lực các phê duyệt không còn phù hợp và duyệt lại |
| Hủy một dòng trong lô | Hủy nhầm toàn lô | Xác định phạm vi và trạng thái từng dòng |
| Phản hồi duyệt timeout | Người dùng gửi duyệt lại | Tra cứu Decision ID; không tạo quyết định trùng |
| Cùng Transaction ID nhưng nội dung khác | Ghi đè yêu cầu gốc | Báo xung đột và yêu cầu phiên bản mới |
| Hai lệnh hợp lệ cùng số tiền | Loại nhầm giao dịch thứ hai | Xử lý riêng theo từng Transaction ID |
| Reservation giải phóng hai lần | Số dư khả dụng tăng sai | Chỉ giải phóng reservation còn hiệu lực |
| Hạn mức hoàn lại hai lần | Tăng hạn mức khả dụng sai | Liên kết release với reservation gốc và trạng thái |
| Giao dịch UNKNOWN | Không biết đã thực thi chưa | Tra cứu hệ thống thanh toán, bút toán và đối tác trước khi hành động |
| Khách hàng rút yêu cầu sau cut-off | Thực thi vào ngày không mong muốn | Kiểm tra trạng thái và cửa sổ hủy; thông báo kết quả |
| Phê duyệt hết hiệu lực | Thực hiện lệnh với dữ liệu cũ | Kiểm tra lại điều kiện và yêu cầu duyệt lại |
| Lệnh ngoại tệ đã khớp | Hủy gây nghĩa vụ thị trường | Xử lý theo hợp đồng FX và giao dịch đối ứng |
| Khoản vay đã giải ngân | Hủy làm mất dư nợ | Thực hiện tất toán/hoàn trả khoản vay riêng |
| Dấu hiệu gian lận | Tiết lộ thông tin điều tra | Dừng theo quy trình tuân thủ; thông báo trong phạm vi cho phép |

## 16. Đối soát và quản lý giao dịch chưa rõ kết quả

### 16.1. Đối soát trạng thái phê duyệt

Cuối ngày đối chiếu:
- Transaction ID và phiên bản.
- Trạng thái cuối của từng lệnh.
- Cấp duyệt đã hoàn tất/chưa hoàn tất.
- Quyết định từ chối, trả lại, hủy và lý do.
- Lệnh đã duyệt nhưng chưa thực thi.
- Lệnh đã gửi mạng, đã ghi sổ hoặc UNKNOWN.
- Các yêu cầu hủy đang chờ.
- Các lệnh RETURNED quá hạn.
- Lệnh hết hiệu lực phê duyệt.

### 16.2. Đối soát reservation và số dư

Đối chiếu:
- Tổng reservation đang hoạt động.
- Reservation đã giải phóng do từ chối/hủy/hết hạn.
- Khoản đã chuyển thành ghi Nợ thực tế.
- Khoản đã ghi Nợ nhưng bị trả lại/reversal.
- Số dư sổ cái và số dư khả dụng.
- Phần hạn mức đang giữ và đã giải phóng.
- Reservation không có lệnh gốc hoặc lệnh đã kết thúc nhưng reservation còn treo.

Công thức quản trị tham khảo:

\[
\text{Reservation cuối kỳ}
=
\text{Reservation đầu kỳ}
+
\text{Reservation mới}
-
\text{Reservation đã giải phóng}
-
\text{Reservation chuyển sang thực thi}
\]

Cần tránh trừ reservation hai lần khi chuyển từ chờ duyệt sang thực thi. Cơ chế chuyển trạng thái reservation phải xác định rõ khoản giữ chỗ được tiêu thụ hay thay thế bởi bút toán ghi Nợ.

### 16.3. Đối soát hạn mức

Đối chiếu hạn mức được cấp, đã sử dụng, đang giữ, được giải phóng và còn khả dụng. Mọi quyết định từ chối/hủy phải liên kết với reservation/hạn mức được giải phóng. Không tự hoàn hạn mức nếu nghĩa vụ tín dụng đã phát sinh.

### 16.4. Giao dịch UNKNOWN

Nếu người lập yêu cầu hủy nhưng phản hồi không rõ:
1. Tra cứu Transaction ID và phiên bản.
2. Kiểm tra trạng thái phê duyệt và Decision ID.
3. Kiểm tra reservation và số dư khả dụng.
4. Kiểm tra trạng thái hàng chờ thực thi.
5. Kiểm tra mã điện, trạng thái mạng thanh toán và xác nhận ngân hàng nhận.
6. Kiểm tra Journal ID và bút toán đã ghi.
7. Nếu chưa thực thi và hủy đã được xác nhận, cập nhật CANCELLED và giải phóng đúng một lần.
8. Nếu đã thực thi, chuyển sang recall/tra soát/reversal theo trạng thái.
9. Nếu chưa đủ bằng chứng, giữ UNKNOWN và giao người phụ trách; không gửi lại lệnh gốc hoặc giải phóng tiền theo phỏng đoán.

### 16.5. Báo cáo cuối ngày

Báo cáo nên gồm:
- Số lệnh mới gửi duyệt.
- Số lệnh chờ duyệt và tuổi khoản.
- Số lệnh đã duyệt, bị từ chối, trả lại, hủy và hết hạn.
- Số lệnh được duyệt nhưng chưa thực thi.
- Số yêu cầu hủy đang chờ.
- Số lệnh đã gửi mạng và chưa có kết quả.
- Số reservation đang hoạt động, đã giải phóng và đang treo.
- Tổng hạn mức đang giữ và đã hoàn.
- Số giao dịch có sai lệch giữa trạng thái, số dư và bút toán.
- Số lần retry và xung đột Transaction ID.
- Giao dịch UNKNOWN, tuổi khoản và người xử lý.
- Độ trễ p95/p99 theo cấp duyệt và loại giao dịch.

## 17. Yêu cầu khi tải cao

### 17.1. Độ trễ theo chặng

Đo thời gian từ gửi lệnh đến quyết định cấp đầu, cấp cuối, phản hồi người lập, giải phóng reservation và đồng bộ trạng thái. Đo riêng:
- Thời gian chờ người duyệt.
- Thời gian kiểm tra số dư/hạn mức.
- Thời gian xử lý yêu cầu trả lại.
- Thời gian xử lý hủy.
- Thời gian xác nhận kết quả thực thi.
- Thời gian đối soát UNKNOWN.

Theo dõi throughput, tỷ lệ timeout, tỷ lệ quá SLA, tuổi khoản pending và p95/p99. SLA có thể khác nhau giữa lệnh thường, lệnh khẩn, chi lương, giải ngân và giao dịch ngoại tệ.

### 17.2. Không quyết định hai lần

Khi nhiều thao tác cùng tác động một Transaction ID, chỉ một kết quả quyết định được chấp nhận. Retry phải trả trạng thái hiện có; không tạo thêm reservation, không phát sinh thêm lần phê duyệt hoặc giải phóng tiền hai lần.

### 17.3. Không làm mất giao dịch độc lập

Hai Transaction ID độc lập phải được xử lý riêng kể cả khi cùng tài khoản nguồn, người hưởng, số tiền và thời điểm. Hệ thống không được dùng thuộc tính nghiệp vụ giống nhau làm căn cứ duy nhất để loại giao dịch.

### 17.4. Tính đúng của số dư và hạn mức

Tại mọi thời điểm, tổng số tiền giữ chỗ phải khớp danh sách lệnh còn hiệu lực. Khi lệnh bị từ chối/hủy/hết hạn, số tiền khả dụng và hạn mức tăng đúng một lần. Khi lệnh chuyển sang thực thi, reservation phải được chuyển đổi nhất quán sang trạng thái thanh toán.

### 17.5. Cạnh tranh giữa phê duyệt và hủy

Trong tải cao, một lệnh có thể nhận thao tác hủy từ người lập và thao tác duyệt từ người duyệt gần như đồng thời. Kết quả phải xác định được một trạng thái thắng duy nhất; thao tác còn lại nhận trạng thái mới và không ghi đè.

## 18. Hồ sơ và dấu vết kiểm toán

Mỗi quyết định phải tái dựng được dữ liệu đã xem, người quyết định, quyền tại thời điểm thao tác và tác động đến tiền/hạn mức.

| Nhóm dữ liệu | Nội dung |
|---|---|
| Lệnh | Transaction ID, loại giao dịch, phiên bản, kênh |
| Khách hàng | Customer ID, tài khoản nguồn, chủ tài khoản |
| Người hưởng | Tên, số tài khoản, ngân hàng nhận, định danh liên quan |
| Giá trị | Số tiền, đồng tiền, phí, ngày giá trị |
| Mục đích | Nội dung, hóa đơn/hợp đồng/chứng từ |
| Quyền | Maker, approver, vai trò, hạn mức, ủy quyền và thời hạn |
| Quyết định | Decision ID, APPROVE/REJECT/RETURN/CANCEL, mã lý do |
| Thời gian | Ngày tạo, gửi duyệt, quyết định, yêu cầu hủy, thực thi và ghi sổ |
| Phiên bản | Dữ liệu trước/sau, trường thay đổi và chứng từ bổ sung |
| Số dư | Ledger balance, available balance, hold/reservation |
| Hạn mức | Hạn mức cấp, đã dùng, đang giữ, đã giải phóng |
| Bút toán | Journal ID, tài khoản Nợ/Có và tham chiếu gốc |
| Thực thi | Mã điện, trạng thái mạng, xác nhận ngân hàng nhận |
| Hủy/recall | Người yêu cầu, trạng thái, kết quả đối tác và số tiền thu hồi |
| Thông báo | Nội dung, người nhận, kênh và thời điểm |
| Đối soát | Chênh lệch, tuổi khoản UNKNOWN và người xử lý |
| Retry | Attempt, mã thông điệp, Transaction ID và kết quả tra cứu |

Không xóa quyết định từ chối, lịch sử trả lại, phê duyệt trước đó hoặc yêu cầu hủy. Mọi sửa đổi phải tạo dấu vết và liên kết với phiên bản giao dịch.

## 19. Ví dụ thực hành: từ chối, trả lại và hủy lệnh 50 triệu

### 19.1. Dữ kiện tài khoản và quyền

Công ty An Bình có tài khoản thanh toán VND tại ngân hàng. Biểu quyền nội bộ giả định:
- Maker M01 được lập lệnh đến 500 triệu VND.
- Approver A01 được duyệt một mình đến 100 triệu VND.
- Lệnh trên 100 triệu đến 500 triệu cần A01 và A02 cùng duyệt.
- Maker không được tự duyệt lệnh do mình lập.
- Người lập được yêu cầu hủy lệnh đang chờ duyệt.
- Lệnh sau khi gửi sang mạng thanh toán phải qua quy trình recall.

Số liệu đầu ngày:
- Số dư sổ cái: 200.000.000 VND.
- Phong tỏa khác: 20.000.000 VND.
- Số dư khả dụng trước lệnh: 180.000.000 VND.
- Hạn mức thanh toán ngày còn khả dụng: 300.000.000 VND.

### 19.2. Lệnh TX-AP-001: trả lại bổ sung

M01 lập lệnh chuyển 50.000.000 VND cho Nhà cung cấp Minh Tâm, nội dung thanh toán hóa đơn INV-501. Lệnh được gửi duyệt và ngân hàng giữ chỗ 50 triệu.

Người duyệt A01 kiểm tra và thấy thiếu hóa đơn:
- Quyết định: RETURNED.
- Lý do: thiếu chứng từ hóa đơn.
- Reservation: theo giả định chính sách, tiếp tục giữ trong 4 giờ để người lập bổ sung.
- Số dư sổ cái: vẫn 200 triệu.
- Số dư khả dụng: 130 triệu trong thời gian giữ.
- Lệnh chưa được phê duyệt và chưa ghi Nợ.

M01 bổ sung hóa đơn, không đổi số tiền, tài khoản nguồn và người hưởng. Hệ thống tạo phiên bản mới, giữ lịch sử cũ và gửi duyệt lại. A01 duyệt. Lệnh chuyển sang APPROVED rồi EXECUTION_PENDING. Khi được thực hiện, ghi Nợ 50 triệu theo bút toán chuyển tiền.

### 19.3. Lệnh TX-AP-002: từ chối

M01 lập lệnh 40.000.000 VND cho một người hưởng không khớp hồ sơ hợp đồng và không có chứng từ hợp lệ. A01 xác minh không thể chấp thuận:
- Quyết định: REJECTED.
- Lý do: INVALID_BENEFICIARY hoặc DOCUMENT_INVALID theo căn cứ.
- Không chuyển sang thực thi.
- Nếu đã reserve 40 triệu, giải phóng đúng một lần.
- Số dư sổ cái không thay đổi.
- Số dư khả dụng tăng lại 40 triệu sau khi reservation được giải phóng.
- Lưu người duyệt, mã lý do và thông báo.

Nếu khách hàng cung cấp người hưởng mới, cần tạo yêu cầu mới hoặc phiên bản mới theo chính sách, không sửa âm thầm lệnh đã bị từ chối.

### 19.4. Lệnh TX-AP-003: hủy khi chờ duyệt

M01 lập lệnh 30.000.000 VND cho Nhà cung cấp Sao Bắc. Lệnh đã SUBMITTED, chưa có người duyệt quyết định và đã reserve 30 triệu. Sau đó nhà cung cấp thông báo hóa đơn được hủy. M01 gửi yêu cầu hủy:
- Hệ thống xác minh M01 có quyền yêu cầu hủy.
- Lệnh vẫn PENDING_APPROVAL và chưa gửi thực thi.
- Hủy thành công, trạng thái CANCELLED.
- Dừng các cấp duyệt còn lại.
- Giải phóng reservation 30 triệu đúng một lần.
- Không có bút toán chuyển tiền.
- Gửi thông báo cho M01 và A01.

Nếu yêu cầu hủy được gửi lại do timeout, hệ thống tra cứu cùng Transaction ID và trả kết quả CANCELLED; không giải phóng thêm 30 triệu.

### 19.5. Lệnh TX-AP-004: duyệt và hủy đồng thời

M01 gửi yêu cầu hủy lệnh 60 triệu trong khi A01 đang phê duyệt. Nếu hủy được ghi nhận thành công trước, thao tác duyệt sau phải bị từ chối vì trạng thái đã CANCELLED. Nếu A01 đã duyệt trước, yêu cầu hủy phải chuyển sang luồng hủy sau phê duyệt và kiểm tra lệnh đã được đưa vào thực thi chưa.

Nếu hệ thống không xác định được thứ tự do timeout, trạng thái phải là CANCEL_REQUESTED/UNKNOWN; chưa được báo hủy thành công hoặc giải phóng reservation cho đến khi tra cứu xong.

### 19.6. Lệnh TX-AP-005: hai giao dịch độc lập

Công ty An Bình thực sự lập hai lệnh:
- TX-AP-101: chuyển 20 triệu cho Nhà cung cấp A.
- TX-AP-102: chuyển 20 triệu cho Nhà cung cấp A.

Cả hai có chứng từ và chỉ thị riêng. Nếu chính sách cho phép và người có quyền duyệt cả hai, ngân hàng phải giữ/ghi Nợ tổng cộng 40 triệu và tạo hai hồ sơ riêng. Không gộp thành một lệnh 20 triệu hoặc tự loại lệnh thứ hai chỉ vì cùng người hưởng và số tiền.

### 19.7. Bảng đối chiếu kết quả

| Lệnh | Quyết định/trạng thái | Tiền giữ chỗ | Bút toán chuyển tiền | Kết quả |
|---|---|---:|---|---|
| TX-AP-001 | RETURNED rồi duyệt lại | 50 triệu được giữ trong thời hạn bổ sung | Ghi Nợ khi thực thi sau duyệt | Đã thực hiện |
| TX-AP-002 | REJECTED | 40 triệu được giải phóng nếu đã reserve | Không | Không thực hiện |
| TX-AP-003 | CANCELLED khi chờ duyệt | 30 triệu được giải phóng | Không | Đã hủy |
| TX-AP-004 | Cạnh tranh duyệt/hủy | Giữ cho đến khi xác định kết quả | Chỉ ghi khi lệnh thực thi | Theo trạng thái thắng |
| TX-AP-101 | APPROVED độc lập | 20 triệu | Ghi Nợ khi thực thi | Giao dịch riêng |
| TX-AP-102 | APPROVED độc lập | 20 triệu | Ghi Nợ khi thực thi | Giao dịch riêng |

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra quyết định từ chối, trả lại, hủy, tác động đến reservation/hạn mức, quyền phê duyệt, thực thi và đối soát. Ma trận quyền và trạng thái cụ thể phải theo cấu hình/hợp đồng của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-APR-01 | Lệnh được gửi duyệt đầy đủ | Ghi nhận Transaction ID, phiên bản và cấp duyệt cần thiết |
| BANK-APR-02 | Người lập không có quyền giao dịch | Từ chối gửi duyệt và lưu lý do |
| BANK-APR-03 | Maker cố tự duyệt lệnh của mình | Không cho phép nếu chính sách yêu cầu maker-checker |
| BANK-APR-04 | Người duyệt không có quyền theo hạn mức | Không ghi nhận phê duyệt; chuyển đúng cấp |
| BANK-APR-05 | Người duyệt có ủy quyền hết hạn | Không chấp nhận quyết định |
| BANK-APR-06 | Lệnh thiếu chứng từ có thể bổ sung | Trả lại và liệt kê chứng từ cần bổ sung |
| BANK-APR-07 | Lệnh có người hưởng không hợp lệ, không thể khắc phục | Từ chối và lưu mã lý do |
| BANK-APR-08 | Lệnh bị trả lại | Không được chuyển sang thực thi khi chưa gửi duyệt lại |
| BANK-APR-09 | Người lập bổ sung chứng từ đúng hạn | Tạo phiên bản mới và gửi duyệt lại |
| BANK-APR-10 | Người lập không bổ sung trước hạn | Hết hạn theo chính sách; giải phóng reservation còn hiệu lực |
| BANK-APR-11 | Người lập sửa số tiền sau khi trả lại | Tính lại hạn mức/reservation và yêu cầu phê duyệt theo phiên bản mới |
| BANK-APR-12 | Người lập đổi người thụ hưởng sau khi đã có một cấp duyệt | Đánh giá lại và lấy đủ phê duyệt cho dữ liệu mới |
| BANK-APR-13 | Lệnh bị từ chối khi chưa thực hiện | Không ghi Nợ thanh toán và không chuyển tiền |
| BANK-APR-14 | Lệnh bị từ chối đã có reservation | Giải phóng đúng reservation một lần |
| BANK-APR-15 | Lệnh bị từ chối nhưng chưa từng reserve tiền | Không tạo bút toán giải phóng giả |
| BANK-APR-16 | Lệnh đang PENDING_APPROVAL được yêu cầu hủy bởi người có quyền | Chuyển CANCELLED khi điều kiện hủy được xác nhận |
| BANK-APR-17 | Người yêu cầu hủy không có quyền | Từ chối yêu cầu hủy và giữ nguyên trạng thái lệnh |
| BANK-APR-18 | Lệnh đang chờ duyệt có reservation | Hủy thành công thì giải phóng reservation đúng một lần |
| BANK-APR-19 | Yêu cầu hủy được gửi lại do timeout | Trả trạng thái hủy gốc; không giải phóng tiền lần hai |
| BANK-APR-20 | Lệnh đã APPROVED nhưng chưa thực thi | Chuyển qua luồng hủy sau phê duyệt nếu sản phẩm cho phép |
| BANK-APR-21 | Lệnh đã SENT_TO_NETWORK | Không báo CANCELLED theo luồng chờ duyệt; dùng recall/tra soát |
| BANK-APR-22 | Lệnh đã POSTED | Không xóa lệnh gốc; xử lý reversal/hoàn trả bằng giao dịch riêng |
| BANK-APR-23 | Lệnh ở trạng thái UNKNOWN | Tra cứu mạng thanh toán, Journal ID và reservation trước khi kết luận |
| BANK-APR-24 | Hủy và duyệt xảy ra đồng thời | Chỉ một chuyển trạng thái thành công; thao tác còn lại đọc trạng thái mới |
| BANK-APR-25 | Từ chối và duyệt xảy ra đồng thời | Không ghi đè quyết định đầu tiên đã có hiệu lực |
| BANK-APR-26 | Hai người duyệt cùng thao tác một cấp | Chỉ ghi nhận một quyết định hợp lệ theo ma trận |
| BANK-APR-27 | Lệnh có nhiều cấp, một cấp đã duyệt rồi bị hủy | Giữ lịch sử cấp đã duyệt và dừng cấp còn lại |
| BANK-APR-28 | Lệnh được trả lại nhưng reservation tiếp tục giữ | Hiển thị số tiền và thời hạn giữ cho người lập |
| BANK-APR-29 | Lệnh RETURNED hết thời hạn bổ sung | Chuyển trạng thái hết hạn và giải phóng tiền/hạn mức |
| BANK-APR-30 | Reservation được giải phóng | Số dư khả dụng tăng đúng một lần; số dư sổ cái không đổi |
| BANK-APR-31 | Reservation chuyển sang thực thi | Không trừ reservation hai lần khi ghi Nợ |
| BANK-APR-32 | Hạn mức đang giữ được giải phóng do từ chối/hủy | Hạn mức khả dụng tăng đúng một lần |
| BANK-APR-33 | Lệnh vượt ngưỡng phê duyệt | Yêu cầu đúng số cấp/người duyệt theo ma trận |
| BANK-APR-34 | Số tiền thay đổi vượt ngưỡng mới | Chạy lại kiểm tra và lấy phê duyệt mới |
| BANK-APR-35 | Lệnh duyệt sau cut-off | Xác định ngày giá trị mới và cho phép khách hàng yêu cầu hủy nếu còn cửa sổ |
| BANK-APR-36 | Lệnh quá hạn phê duyệt | Không thực thi với phê duyệt hết hiệu lực; yêu cầu duyệt lại |
| BANK-APR-37 | Hủy một dòng trong lô chi lương | Chỉ hủy đúng dòng nếu sản phẩm hỗ trợ; báo trạng thái từng dòng |
| BANK-APR-38 | Hủy toàn lô khi một số dòng đã gửi mạng | Không đánh dấu toàn lô hủy; tách trạng thái từng dòng |
| BANK-APR-39 | Lệnh chuyển nội bộ bị hủy trước ghi sổ | Không ghi Nợ tài khoản nguồn hoặc Có tài khoản nhận |
| BANK-APR-40 | Lệnh liên ngân hàng đã gửi mạng | Theo dõi trạng thái đối tác; không giải phóng tiền theo giả định |
| BANK-APR-41 | Lệnh chi lương có một số dòng lỗi | Đối chiếu số dòng thành công, lỗi, hủy và UNKNOWN |
| BANK-APR-42 | Lệnh giải ngân bị hủy trước giải ngân | Giải phóng phần hạn mức chưa sử dụng theo quyết định |
| BANK-APR-43 | Khoản vay đã giải ngân và khách hàng yêu cầu hủy | Không xóa dư nợ; xử lý tất toán/hoàn trả riêng |
| BANK-APR-44 | Giao dịch ngoại tệ đã khớp | Xử lý theo hợp đồng FX; không hủy như lệnh chưa thực hiện |
| BANK-APR-45 | Cùng Transaction ID được gửi lại | Gắn retry vào lệnh gốc; không tạo thêm reservation hoặc lần thực thi |
| BANK-APR-46 | Cùng Transaction ID nhưng số tiền/người hưởng khác | Báo xung đột; không ghi đè lệnh gốc |
| BANK-APR-47 | Hai Transaction ID độc lập cùng số tiền và người hưởng | Xử lý riêng nếu có chỉ thị hợp lệ |
| BANK-APR-48 | Hai lệnh độc lập cùng trừ một tài khoản nguồn | Mỗi lệnh có reservation, phê duyệt và bút toán riêng |
| BANK-APR-49 | Retry quyết định hủy sau khi đã CANCELLED | Trả trạng thái gốc; không giải phóng reservation lần hai |
| BANK-APR-50 | Retry quyết định từ chối sau khi đã REJECTED | Trả quyết định gốc; không tạo sự kiện từ chối thứ hai |
| BANK-APR-51 | Lệnh được duyệt nhưng chưa ghi sổ | Trạng thái APPROVED khác POSTED; không thông báo đã thanh toán |
| BANK-APR-52 | Lệnh bị hủy khi chưa có reservation | Không làm tăng số dư khả dụng sai |
| BANK-APR-53 | Hạn mức được hoàn sau hủy | Liên kết release với reservation gốc và không hoàn quá số đã giữ |
| BANK-APR-54 | Lệnh đã ghi Nợ và sau đó bị trả lại | Có bút toán tiền về/reversal liên kết bút toán gốc |
| BANK-APR-55 | Khách hàng được thông báo đã hủy | Chỉ gửi thông báo thành công sau khi trạng thái CANCELLED được xác nhận |
| BANK-APR-56 | Yêu cầu hủy còn UNKNOWN | Thông báo đang xử lý; không khẳng định tiền đã giải phóng |
| BANK-APR-57 | Lệnh có dấu hiệu tuân thủ/gian lận | Dừng theo quy trình và chỉ tiết lộ thông tin được phép |
| BANK-APR-58 | Đối soát reservation cuối ngày | Tổng giữ đầu + mới - giải phóng - chuyển thực thi khớp cuối ngày |
| BANK-APR-59 | Tải cao với nhiều yêu cầu duyệt/hủy cùng Transaction ID | Chỉ một quyết định có hiệu lực; p95/p99 đạt SLA |
| BANK-APR-60 | Tra cứu lệnh đã từ chối/trả lại/hủy | Tái dựng được phiên bản, người quyết định, lý do, số dư, hạn mức và dấu vết |

## 21. Kết luận kiểm tra

Từ chối, trả lại và hủy lệnh chờ duyệt là ba kết quả nghiệp vụ khác nhau. Từ chối kết thúc yêu cầu hiện tại; trả lại yêu cầu bổ sung và duyệt lại trên phiên bản được lưu lịch sử; hủy chỉ thành công khi lệnh vẫn còn ở điểm có thể hủy và quyền yêu cầu hợp lệ.

Mọi quyết định phải gắn với Transaction ID, phiên bản, người có thẩm quyền, thời điểm, lý do và trạng thái thực thi. Khoản giữ chỗ và hạn mức được giải phóng đúng một lần khi lệnh kết thúc trước thực thi; số dư sổ cái không đổi nếu chưa có bút toán thanh toán. Nếu lệnh đã gửi mạng hoặc ghi sổ, phải chuyển sang recall, tra soát, reversal hoặc hoàn trả theo kết quả thực tế.

Một yêu cầu bị gửi lại với cùng Transaction ID là retry của cùng lệnh, không tạo thêm reservation, quyết định hay lần thực thi. Hai Transaction ID độc lập là hai giao dịch riêng nếu có chỉ thị hợp lệ, dù cùng tài khoản nguồn, người hưởng và số tiền. Khi kết quả chưa rõ, tra cứu lệnh gốc, bút toán, reservation và xác nhận đối tác; giữ trạng thái UNKNOWN cho đến khi có căn cứ.
