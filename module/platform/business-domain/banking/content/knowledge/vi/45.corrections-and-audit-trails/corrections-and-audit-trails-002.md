# Hủy lệnh, hoàn giao dịch và điều chỉnh sổ khác nhau thế nào

Hủy lệnh, hoàn giao dịch và điều chỉnh sổ đều có thể xuất hiện sau khi khách hàng phát hiện sai sót hoặc giao dịch không đi theo dự kiến, nhưng chúng xử lý ba trạng thái nghiệp vụ khác nhau. Hủy lệnh dừng một chỉ thị chưa ghi sổ; hoàn giao dịch đưa tiền trở lại sau khi tiền đã được chuyển hoặc đã ghi nhận; điều chỉnh sổ sửa một sai lệch trong dữ liệu kế toán đã ghi nhận. Không thể chọn một trong ba cách chỉ dựa trên yêu cầu “hủy giao dịch” của khách hàng. Trước hết phải xác định giao dịch đã được tiếp nhận, giữ tiền, ghi Nợ/Có, quyết toán và ghi có người thụ hưởng đến đâu.

Một giao dịch đã ghi sổ phải giữ nguyên dấu vết ban đầu. Nếu cần đưa số dư về trạng thái khác, ngân hàng tạo giao dịch hoàn/đảo hoặc bút toán điều chỉnh mới có tham chiếu đến giao dịch gốc, lý do, chứng từ và người phê duyệt. Không xóa dòng đã ghi sổ hoặc sửa đè nội dung cũ để làm như giao dịch chưa từng xảy ra.

Bài này dùng giao dịch chuyển tiền để phân biệt hủy trước ghi sổ, yêu cầu thu hồi/hoàn sau ghi sổ và điều chỉnh sổ khi ghi sai tài khoản, số tiền hoặc ngày giá trị. Các ví dụ về phí, thuế và bút toán là giả định học tập; cách hạch toán thực tế phải theo sơ đồ tài khoản, hợp đồng sản phẩm và chính sách kế toán của ngân hàng.

## 1. Ba khái niệm và ranh giới nghiệp vụ

| Khái niệm | Thời điểm thường áp dụng | Mục đích | Tác động điển hình |
|---|---|---|---|
| Hủy lệnh | Chỉ thị chưa ghi sổ cuối cùng; có thể đang chờ xác thực, phê duyệt, gửi đi hoặc xử lý. | Dừng việc thực hiện chỉ thị trước khi giao dịch có hiệu lực ghi sổ, nếu trạng thái và tuyến cho phép. | Không tạo bút toán cuối; giải phóng khoản giữ và hạn mức bị chiếm dụng theo quy tắc. |
| Hoàn/thu hồi giao dịch | Tiền đã ghi nợ, đã chuyển hoặc đã ghi có; cần đưa tiền trở lại hoặc yêu cầu bên nhận trả lại. | Tạo dòng tiền trả lại hoặc thu hồi số tiền đã chuyển. | Có giao dịch/bút toán mới; liên kết giao dịch gốc; có thể hoàn toàn bộ hoặc một phần. |
| Đảo bút toán | Bộ bút toán đã ghi sổ nhưng cần triệt tiêu tác động kế toán do lỗi hoặc giao dịch bị đảo hợp lệ. | Ghi một bộ bút toán ngược hoặc điều chỉnh theo chính sách. | Tạo phát sinh mới đối ứng với bút toán gốc; không xóa lịch sử. |
| Điều chỉnh sổ | Sổ cái hoặc sổ phụ đã ghi sai tài khoản, số tiền, phân loại, ngày hạch toán/ngày giá trị hoặc thuộc tính kế toán. | Sửa sai lệch kế toán và khôi phục đúng số dư/đối tượng. | Có bút toán điều chỉnh, tái phân loại hoặc giao dịch sửa sai; tùy trường hợp có/không có dòng tiền mới. |

Trong thực tế, từ “hoàn” có thể được dùng theo nhiều nghĩa: ngân hàng nhận tiền trả lại từ ngân hàng đối tác, ngân hàng hoàn tiền cho khách hàng, người thụ hưởng chuyển trả tiền hoặc ngân hàng ghi nhận một bút toán đảo. Hồ sơ phải nói rõ ai trả tiền, tiền đi qua tài khoản nào, giao dịch gốc ở trạng thái nào và sự kiện nào được xác nhận.

## 2. Điểm quyết định: giao dịch đã ghi sổ hay chưa?

Trạng thái ghi sổ là ranh giới quan trọng nhất để chọn cách xử lý. Không dựa riêng vào việc ứng dụng đã hiển thị mã giao dịch, khách hàng đã nhận SMS hoặc nhân viên đã bấm nút gửi.

| Trạng thái giao dịch | Đã có bút toán cuối? | Có thể hủy lệnh? | Cách xử lý |
|---|---|---|---|
| Mới tạo, chưa xác thực | Không | Có, theo quy trình. | Hủy chỉ thị; không có bút toán. |
| Chờ phê duyệt | Không | Có thể, nếu chưa được gửi/ghi sổ và quy trình cho phép. | Hủy yêu cầu; thu hồi phê duyệt đang chờ nếu có. |
| Đã giữ tiền, chưa ghi sổ | Không | Có thể, nếu khoản giữ và trạng thái cho phép. | Hủy lệnh và giải phóng khoản giữ một lần. |
| Đã gửi đối tác, chưa rõ đối tác nhận | Có thể chưa | Chưa thể kết luận hủy thành công. | Gửi yêu cầu hủy/tra soát theo giao thức; tiếp tục giữ trạng thái chờ đến khi có xác nhận. |
| Đối tác đã nhận nhưng chưa quyết toán | Tùy mô hình ghi nhận | Có thể yêu cầu recall/cancel, nhưng không tự coi đã hủy. | Chờ phản hồi chính thức; không giải phóng tiền nếu nghĩa vụ thanh toán vẫn tồn tại. |
| Đã ghi Nợ khách hàng và Có clearing | Có | Không hủy như lệnh chưa thực hiện. | Nếu giao dịch không đi tiếp, xử lý return/reversal theo kết quả thực tế. |
| Đã quyết toán và người nhận đã được ghi Có | Có | Không thể hủy trực tiếp. | Thu hồi hoặc hoàn tiền; có thể cần sự hợp tác của người nhận/ngân hàng nhận. |
| Đã ghi sổ sai tài khoản hoặc sai số tiền | Có | Không sửa đè. | Điều chỉnh sổ hoặc đảo và ghi lại đúng theo thẩm quyền. |

Một yêu cầu hủy gửi đi không đồng nghĩa lệnh đã bị hủy. Đối tác có thể đã quyết toán trước khi nhận yêu cầu. Trong thời gian chưa có xác nhận cuối, giao dịch phải ở trạng thái pending/recall requested/unknown theo định nghĩa của tuyến.

## 3. Hủy lệnh trước khi ghi sổ

Hủy lệnh là việc chấm dứt một chỉ thị chưa tạo bút toán ghi sổ cuối cùng. Ví dụ khách hàng lập lệnh chuyển tiền 100 triệu nhưng chưa xác thực, hoặc lệnh đã được giữ tiền nhưng đang chờ người duyệt.

Trước khi hủy, cần xác minh:
- Người yêu cầu hủy có quyền trên tài khoản và giao dịch không.
- Giao dịch có phải lệnh gốc hay chỉ là một lần retry/tra cứu.
- Lệnh đang ở trạng thái nào và đã gửi ra đối tác chưa.
- Khoản giữ nào được tạo cho giao dịch.
- Hạn mức ngày đã bị chiếm dụng chưa.
- Có điều kiện không cho hủy, ví dụ đã qua thời điểm xử lý không thể thu hồi.
- Có phí hủy hoặc phí xử lý theo biểu phí được công bố không.

Khi hủy thành công trước ghi sổ:
- Không tạo bút toán chuyển tiền cuối cùng.
- Giải phóng khoản giữ gắn với đúng mã giao dịch.
- Hoàn lại phần hạn mức bị chiếm dụng theo chính sách.
- Cập nhật trạng thái lệnh thành Cancelled.
- Lưu người yêu cầu, người phê duyệt (nếu cần), thời điểm và lý do.
- Gửi xác nhận cho khách hàng.

Không được giải phóng khoản giữ chỉ vì khách hàng bấm hủy nếu hệ thống chưa xác định giao dịch gốc đã dừng. Nếu đối tác đã tiếp nhận lệnh, phải chờ kết quả hủy/recall theo quy tắc.

## 4. Ví dụ hủy lệnh đang giữ tiền

Khách hàng An có số dư sổ 200.000.000 đồng. An lập lệnh chuyển 100.000.000 đồng, phí dự kiến 10.000 đồng và thuế trên phí 1.000 đồng. Ngân hàng tạo khoản giữ tổng 100.011.000 đồng nhưng chưa ghi sổ.

| Chỉ tiêu | Trước lệnh | Khi đang giữ | Sau khi hủy thành công |
|---|---:|---:|---:|
| Số dư sổ | 200.000.000 | 200.000.000 | 200.000.000 |
| Khoản giữ của lệnh | 0 | 100.011.000 | 0 |
| Số dư khả dụng | 200.000.000 | 99.989.000 | 200.000.000 |
| Bút toán chuyển tiền | Chưa có | Chưa có | Không phát sinh |
| Hạn mức bị chiếm dụng | 0 | Theo quy tắc giữ hạn mức | Được giải phóng |

Số dư sổ không đổi vì chưa ghi Nợ. Việc hủy chỉ giải phóng khoản giữ. Nếu hệ thống ghi Nợ tài khoản khách hàng rồi mới xử lý hủy, đây không còn là tình huống hủy trước ghi sổ; phải xác định bút toán và xử lý hoàn/đảo phù hợp.

## 5. Hủy lệnh đã gửi sang ngân hàng đối tác

Với chuyển tiền liên ngân hàng, lệnh có thể đã rời hệ thống ngân hàng khởi tạo. Khách hàng yêu cầu hủy không đảm bảo tiền sẽ dừng lại.

Cần phân biệt các mốc:
1. Lệnh được tạo tại ngân hàng khởi tạo.
2. Lệnh được xác thực và phê duyệt.
3. Ngân hàng gửi thông điệp đến đối tác.
4. Đối tác xác nhận nhận lệnh.
5. Tuyến thanh toán tiếp nhận/clearing.
6. Settlement hoàn tất.
7. Ngân hàng nhận ghi Có tài khoản người thụ hưởng.

Nếu lệnh chưa được đối tác tiếp nhận, có thể dừng gửi hoặc hủy theo giao thức. Nếu đối tác đã nhận, ngân hàng có thể gửi yêu cầu cancel/recall. Nếu tiền đã quyết toán, yêu cầu thu hồi phụ thuộc quy tắc tuyến, ngân hàng nhận và tình trạng tiền ở tài khoản thụ hưởng.

Trong thời gian chờ:
- Không thông báo hủy thành công.
- Không giải phóng khoản giữ hoặc hoàn số dư nếu nghĩa vụ chưa được giải quyết.
- Không gửi lệnh mới thay thế chỉ vì khách hàng không nhận được phản hồi.
- Tra cứu theo mã giao dịch gốc.
- Lưu yêu cầu hủy và phản hồi của đối tác.
- Cập nhật kết quả cuối: canceled, rejected, settled, returned hoặc recall failed.

## 6. Hoàn tiền sau khi giao dịch đã ghi sổ

Hoàn tiền là sự kiện tiền quay trở lại sau khi giao dịch gốc đã có hiệu lực. Nguồn tiền hoàn có thể đến từ:
- Ngân hàng đối tác trả lại tiền do sai tài khoản, tài khoản đóng hoặc lỗi tuyến.
- Người thụ hưởng chủ động chuyển trả.
- Ngân hàng khởi tạo hoàn tiền do lỗi xử lý của chính ngân hàng.
- Đơn vị trung gian hoàn tiền theo quy trình refund.
- Quyết định xử lý khiếu nại/chargeback.

Hoàn tiền phải có mã giao dịch mới hoặc mã return/refund riêng, liên kết với mã gốc. Cần xác định:
- Tiền thực tế đã quay về tài khoản thanh toán nào.
- Số tiền hoàn toàn bộ hay một phần.
- Phí có được hoàn hay không.
- Thuế trên phí xử lý ra sao.
- Ngày hạch toán và ngày giá trị của khoản hoàn.
- Ai có quyền phê duyệt hoàn.
- Số dư khách hàng nào được ghi Có.
- Giao dịch gốc có trạng thái settled, returned hay disputed.

Không ghi Có khách hàng chỉ dựa trên yêu cầu hoàn hoặc thông báo “đang hoàn”. Cần bằng chứng tiền đã về hoặc căn cứ nghiệp vụ cho phép ngân hàng ứng hoàn trước và ghi nhận khoản phải thu tương ứng.

## 7. Ví dụ chuyển tiền đã ghi sổ và được đối tác trả lại

An chuyển 100.000.000 đồng đến ngân hàng khác. Phí là 10.000 đồng và thuế trên phí là 1.000 đồng. Tài khoản An ban đầu có 200.000.000 đồng.

### 7.1. Khi ngân hàng ghi nhận lệnh

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản An | Tiền gửi khách hàng An: 100.011.000 | |
| Ghi nhận nghĩa vụ thanh toán | | Phải trả thanh toán/clearing: 100.000.000 |
| Ghi nhận thu nhập phí | | Thu nhập phí: 10.000 |
| Ghi nhận thuế phải nộp | | Thuế phải nộp: 1.000 |
| **Tổng** | **100.011.000** | **100.011.000** |

### 7.2. Khi settlement hoàn tất

| Bút toán | Nợ | Có |
|---|---:|---:|
| Tất toán nghĩa vụ thanh toán | Phải trả thanh toán/clearing: 100.000.000 | |
| Giảm tiền gửi thanh toán tại đối tác | | Nostro tại ngân hàng đối tác: 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

### 7.3. Khi đối tác trả lại 100 triệu

Giả định đối tác đã ghi Có lại tài khoản nostro 100 triệu và ngân hàng xác nhận đúng reference giao dịch gốc. Ngân hàng hoàn lại phần tiền chuyển cho An:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền hoàn từ đối tác | Nostro tại ngân hàng đối tác: 100.000.000 | |
| Hoàn tiền cho An | | Tiền gửi khách hàng An: 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Sau hoàn:
- An được hoàn 100 triệu tiền gốc.
- Phí 10.000 và thuế 1.000 chưa được hoàn trong ví dụ này; xử lý theo biểu phí và nguyên nhân trả lại.
- Tài khoản An tăng 100 triệu so với số dư sau khi chuyển.
- Giao dịch gốc vẫn còn trong lịch sử với trạng thái Returned/Refunded.
- Giao dịch hoàn có mã riêng và tham chiếu giao dịch gốc.

Nếu ngân hàng quyết định hoàn cả phí, phải tạo thêm bút toán giảm/hoàn thu nhập phí và xử lý thuế tương ứng. Không tự động hoàn phí cho mọi giao dịch bị trả lại nếu chính sách quy định phí xử lý vẫn phải thu.

## 8. Hoàn toàn bộ và hoàn một phần

Không phải mọi khoản hoàn đều bằng toàn bộ số tiền gốc. Ví dụ người thụ hưởng trả lại 40 triệu trên giao dịch 100 triệu, hoặc đối tác khấu trừ phí trước khi trả.

| Loại | Ví dụ | Cách theo dõi |
|---|---|---|
| Hoàn toàn bộ tiền gốc | Giao dịch 100 triệu được trả lại đủ 100 triệu. | Đánh dấu giao dịch gốc đã hoàn đủ tiền gốc. |
| Hoàn một phần | Giao dịch 100 triệu được trả lại 40 triệu. | Còn 60 triệu chưa thu hồi; trạng thái một phần. |
| Hoàn tiền gốc, không hoàn phí | 100 triệu gốc được trả lại, phí vẫn thu theo biểu phí. | Theo dõi tiền gốc và phí riêng. |
| Hoàn cả gốc và phí | 100 triệu gốc, 10.000 phí được hoàn; thuế xử lý theo quy định. | Có bút toán hoàn từng thành phần và căn cứ riêng. |
| Hoàn nhiều đợt | 100 triệu được trả lại 30 triệu rồi 70 triệu. | Mỗi lần hoàn có mã riêng; tổng lũy kế không vượt số tiền được hoàn. |

Hệ thống phải ngăn tổng tiền hoàn vượt số tiền có thể thu hồi, trừ khi có nghiệp vụ bồi thường/chi trả khác được phê duyệt riêng. Không gộp khoản bồi thường với tiền hoàn gốc thành một số tiền không phân loại.

## 9. Đảo bút toán và hoàn tiền khác nhau thế nào?

Đảo bút toán là một cách ghi sổ ngược để triệt tiêu tác động của một bộ bút toán đã ghi sai hoặc cần hủy theo quy tắc. Hoàn tiền là một dòng tiền mới quay trở lại từ bên nhận/đối tác hoặc do ngân hàng chi trả lại khách hàng. Hai sự kiện có thể đi cùng nhau nhưng không phải lúc nào cũng giống nhau.

| Tiêu chí | Đảo bút toán | Hoàn tiền |
|---|---|---|
| Bản chất | Điều chỉnh kế toán đối ứng với bút toán gốc. | Dòng tiền quay lại hoặc được trả cho khách hàng. |
| Điều kiện | Có căn cứ đảo do lỗi hoặc quyết định xử lý. | Có căn cứ tiền hoàn/thu hồi hoặc chính sách hoàn. |
| Dòng tiền thực tế | Có thể không có dòng tiền mới nếu chỉ sửa phân loại kế toán. | Thường có dòng tiền thực tế hoặc khoản phải thu nếu ứng hoàn. |
| Tham chiếu | Bắt buộc tham chiếu bộ bút toán gốc. | Tham chiếu giao dịch gốc và mã return/refund. |
| Số dư khách hàng | Có thể tăng/giảm theo bút toán đảo. | Tăng khi tiền hoàn được ghi Có hoặc được ứng hoàn theo chính sách. |
| Ví dụ | Ghi Nợ nhầm tài khoản GL phí thay vì GL clearing. | Ngân hàng nhận lại 100 triệu từ ngân hàng đối tác và hoàn khách hàng. |

Nếu ghi sai tài khoản GL nhưng tiền đã đi đúng và khách hàng bị trừ đúng số tiền, không cần tạo một khoản hoàn cho khách hàng. Chỉ cần bút toán tái phân loại giữa các tài khoản GL phù hợp. Ngược lại, nếu khách hàng bị ghi Nợ nhầm tài khoản hoặc ghi Nợ hai lần, cần khôi phục số dư khách hàng bằng giao dịch điều chỉnh có căn cứ.

## 10. Điều chỉnh sổ khi sai tài khoản kế toán

Ví dụ ngân hàng đã ghi nhận 100 triệu phải trả thanh toán vào tài khoản GL suspense do mapping sai, trong khi tài khoản đúng là phải trả thanh toán liên ngân hàng. Tiền khách hàng và dòng tiền thực tế không sai.

Bút toán điều chỉnh tái phân loại:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Giảm tài khoản suspense sai | Suspense: 100.000.000 | |
| Ghi tăng clearing đúng | | Phải trả thanh toán/clearing: 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Điều chỉnh này:
- Không làm thay đổi số dư tài khoản khách hàng.
- Không tạo dòng tiền mới.
- Không thay đổi số tiền đã gửi đối tác.
- Làm đúng phân loại GL và báo cáo clearing.
- Phải có căn cứ mapping sai và người duyệt điều chỉnh.

Không ghi Nợ/Có thêm tài khoản khách hàng khi lỗi chỉ nằm ở phân loại GL.

## 11. Điều chỉnh khi ghi sai tài khoản khách hàng

Giả định lệnh chuyển 30 triệu được ghi Nợ nhầm tài khoản khách hàng X thay vì tài khoản Y. Trước khi điều chỉnh, phải xác minh:
- Chỉ thị gốc của khách hàng nào.
- Tài khoản nguồn đúng theo chỉ thị.
- Giao dịch đã chuyển tiền ra đối tác chưa.
- Tài khoản X có thực sự bị ghi Nợ không.
- Tài khoản Y có đủ số dư và quyền giao dịch không.
- Có cần thông báo/đồng ý của khách hàng hoặc phê duyệt theo quy định không.
- Việc ghi Có lại X và ghi Nợ Y có phù hợp căn cứ pháp lý không.

Nếu tiền chưa đi ra ngoài và ngân hàng xác nhận lỗi hạch toán nội bộ, có thể điều chỉnh:
- Ghi Có tài khoản X để khôi phục số dư đã trừ sai.
- Ghi Nợ tài khoản Y theo chỉ thị hợp lệ nếu Y là tài khoản nguồn đúng.
- Giữ nguyên nghĩa vụ thanh toán hoặc tạo lại đúng lệnh theo trạng thái thực tế.

Nếu tiền đã đi từ X ra ngoài, không được chỉ ghi Có X và ghi Nợ Y mà bỏ qua khoản tiền đã chuyển. Cần thu hồi/hoàn hoặc xử lý trách nhiệm theo kết quả thanh toán, đồng thời tránh tạo ra khoản tiền gửi tăng không có nguồn đối ứng.

Mọi điều chỉnh ảnh hưởng số dư khách hàng phải có người lập, người kiểm soát, người duyệt độc lập theo ma trận quyền và chứng từ chứng minh lỗi.

## 12. Điều chỉnh số tiền và sai phí

Nếu lệnh gốc là 100 triệu nhưng ngân hàng ghi Nợ 100,1 triệu do tính sai phí, phải xác định phần sai:
- Tiền chuyển thực tế.
- Phí đúng theo biểu phí.
- Thuế đúng.
- Phần bị thu thừa.
- Phần đã chuyển cho đối tác.
- Phần có thể hoàn lại khách hàng.

Ví dụ khách hàng bị ghi Nợ 100.110.000 đồng nhưng đúng ra chỉ phải ghi Nợ 100.011.000 đồng. Phần ghi Nợ thừa là 99.000 đồng. Nếu tiền chuyển 100 triệu đã đúng, chỉ cần hoàn/điều chỉnh phần phí và thuế thu thừa theo quy tắc; không đảo giao dịch chuyển tiền 100 triệu.

Nếu số tiền chuyển bị ghi Nợ thấp hơn số tiền thực gửi, phải xác định nguồn bù và căn cứ hợp đồng trước khi ghi Nợ bổ sung. Không tự thu thêm tiền khách hàng nếu không có quyền và thông báo hợp lệ.

## 13. Điều chỉnh ngày hạch toán và ngày giá trị

Ngày hạch toán và ngày giá trị có thể sai độc lập:
- Sai ngày hạch toán làm giao dịch thuộc sai kỳ kế toán.
- Sai ngày giá trị làm tính lãi tiền gửi/lãi vay sai.
- Sai ngày thanh toán làm đối soát với đối tác lệch.
- Sai múi giờ có thể làm ngày lịch bị lệch một ngày.

Điều chỉnh cần có:
- Ngày hiện tại đang ghi.
- Ngày đúng theo quy tắc sản phẩm và lịch thanh toán.
- Lý do sai.
- Ảnh hưởng đến lãi, phí, hạn mức và báo cáo.
- Người có thẩm quyền phê duyệt.
- Bút toán điều chỉnh hoặc bút toán lãi chênh lệch nếu phát sinh.
- Tham chiếu giao dịch gốc và ngày điều chỉnh.

Không sửa dấu thời gian thực tế của giao dịch để khớp ngày hạch toán. Giữ nguyên thời điểm tạo/tiếp nhận/ghi sổ và lưu ngày hạch toán/ngày giá trị đã điều chỉnh riêng.

## 14. Phân biệt điều chỉnh sổ với thay đổi chỉ thị khách hàng

Khách hàng có thể yêu cầu đổi số tiền, người nhận hoặc tài khoản nguồn sau khi gửi lệnh. Đây là thay đổi chỉ thị, không phải tự động là điều chỉnh sổ.

| Tình trạng lệnh | Yêu cầu thay đổi | Cách xử lý |
|---|---|---|
| Chưa xác thực | Đổi người nhận/số tiền. | Sửa chỉ thị trước xác thực hoặc hủy và tạo lại theo quy trình. |
| Đã xác thực, chưa ghi sổ | Đổi số tiền/người nhận. | Hủy lệnh cũ nếu được phép; yêu cầu xác nhận và phê duyệt lại lệnh mới. |
| Đã gửi đối tác, chưa rõ kết quả | Đổi nội dung. | Không sửa payload gốc; tra cứu/hủy/recall trước khi tạo lệnh mới. |
| Đã ghi sổ, chưa quyết toán | Muốn đổi người nhận. | Không sửa đè; yêu cầu thu hồi/đảo theo trạng thái và tạo chỉ thị mới nếu hợp lệ. |
| Đã quyết toán và ghi Có người nhận | Muốn đổi người nhận. | Không thể sửa lệnh gốc; xử lý thu hồi/hoàn và giao dịch mới. |

Nếu ngân hàng ghi sai dữ liệu so với chỉ thị khách hàng đã xác thực, đó là lỗi ngân hàng cần điều chỉnh. Nếu khách hàng thay đổi ý định sau khi xác nhận, phải xử lý theo trạng thái và quy tắc hủy/thu hồi, không gọi đó là sửa lỗi sổ cái.

## 15. Phê duyệt và chứng từ cho hủy, hoàn và điều chỉnh

Mỗi loại yêu cầu cần hồ sơ khác nhau:

| Loại yêu cầu | Hồ sơ/căn cứ | Quyền cần kiểm tra |
|---|---|---|
| Hủy lệnh chưa ghi sổ | Mã giao dịch, người yêu cầu, trạng thái, khoản giữ và lý do. | Quyền của người yêu cầu; quyền hủy theo trạng thái. |
| Hủy/recall lệnh đã gửi đối tác | Chỉ thị gốc, mã đối tác, trạng thái tuyến và yêu cầu recall. | Quyền đại diện khách hàng và quyền gửi yêu cầu recall. |
| Hoàn tiền từ đối tác | Sao kê/báo cáo return, reference gốc, số tiền thực về. | Quyền ghi Có khách hàng và quyền xác nhận kết quả đối tác. |
| Hoàn tiền theo khiếu nại | Hồ sơ khiếu nại, bằng chứng giao dịch, kết quả điều tra và căn cứ hoàn. | Quyền giải quyết khiếu nại/chargeback và phê duyệt giá trị. |
| Đảo bút toán | Bộ bút toán gốc, nguyên nhân, số tiền và ảnh hưởng. | Người lập, kiểm soát, người duyệt điều chỉnh. |
| Tái phân loại GL | Tài khoản sai/đúng, mapping, báo cáo ảnh hưởng. | Kế toán/kiểm soát và cấp duyệt bút toán. |
| Điều chỉnh số dư khách hàng | Chỉ thị, sao kê, lỗi ghi sổ và chứng cứ số tiền đúng. | Quyền điều chỉnh số dư và kiểm soát kép. |
| Điều chỉnh ngày giá trị | Điều khoản sản phẩm, lịch thanh toán, tính lãi chênh lệch. | Quyền sửa ngày và duyệt tác động lãi. |

Người lập không tự phê duyệt điều chỉnh nếu quy định yêu cầu maker-checker. Quyền duyệt phải phù hợp loại điều chỉnh, số tiền, tài khoản và mức độ ảnh hưởng.

## 16. Trình tự xử lý một yêu cầu hủy/hoàn/điều chỉnh

1. Tra cứu mã giao dịch gốc và mọi lần gửi lại.
2. Xác minh người yêu cầu và quyền đại diện.
3. Kiểm tra chỉ thị đã xác thực và phiên bản nội dung.
4. Xác định đã giữ tiền, ghi Nợ/Có, clearing, settlement và ghi Có người nhận đến đâu.
5. Phân loại yêu cầu: hủy, recall, hoàn, đảo hay điều chỉnh sổ.
6. Xác định số tiền gốc, phí, thuế và phần cần xử lý.
7. Kiểm tra số dư hiện tại, khoản giữ và hạn mức.
8. Thu thập chứng từ và kết quả đối tác.
9. Trình đúng cấp phê duyệt.
10. Thực hiện một giao dịch/bút toán mới có tham chiếu giao dịch gốc.
11. Cập nhật trạng thái, số dư, hạn mức và thông báo.
12. Đối soát giao dịch gốc với giao dịch hủy/hoàn/điều chỉnh.
13. Đóng yêu cầu khi đã có kết quả cuối và bằng chứng.

Không bắt đầu bằng việc nhập một bút toán Có vào tài khoản khách hàng để đáp ứng yêu cầu gọi điện “hoàn tiền”. Trước hết phải xác định tiền đã về hay chưa và căn cứ ngân hàng có quyền hoàn trước hay không.

## 17. Trạng thái nghiệp vụ cần tách riêng

Giao dịch gốc và yêu cầu điều chỉnh là hai đối tượng có vòng đời riêng.

| Đối tượng | Trạng thái | Ý nghĩa |
|---|---|---|
| Giao dịch gốc | Chờ xác thực | Chưa có chỉ thị hoàn chỉnh. |
| Giao dịch gốc | Chờ phê duyệt | Chưa đủ quyền để ghi sổ. |
| Giao dịch gốc | Đã giữ tiền | Số dư khả dụng/hạn mức bị chiếm dụng nhưng chưa ghi sổ cuối. |
| Giao dịch gốc | Đã gửi đối tác | Đã gửi thông điệp; chưa chắc đối tác đã nhận. |
| Giao dịch gốc | Đã ghi sổ | Bút toán có hiệu lực tại ngân hàng. |
| Giao dịch gốc | Đã quyết toán | Có bằng chứng quyết toán theo tuyến. |
| Giao dịch gốc | Đã ghi Có người nhận | Ngân hàng nhận xác nhận tài khoản người thụ hưởng được ghi có. |
| Giao dịch gốc | Chưa rõ kết quả | Chưa có xác nhận cuối hoặc dữ liệu các nguồn chưa khớp. |
| Yêu cầu xử lý | Mới tạo | Chưa được kiểm tra. |
| Yêu cầu xử lý | Chờ bổ sung | Thiếu chứng từ hoặc thông tin. |
| Yêu cầu xử lý | Chờ phê duyệt | Đủ hồ sơ, chờ người có quyền. |
| Yêu cầu xử lý | Được duyệt | Được phép thực hiện trong phạm vi quyết định. |
| Yêu cầu xử lý | Bị từ chối | Không được thực hiện. |
| Yêu cầu xử lý | Đang thực hiện | Đã gửi hủy/recall/hoàn/điều chỉnh. |
| Yêu cầu xử lý | Hoàn tất một phần | Đã xử lý một phần tiền hoặc một phần dòng sổ. |
| Yêu cầu xử lý | Hoàn tất | Có kết quả cuối và đã đối soát. |

Không đặt trạng thái giao dịch gốc thành Cancelled nếu thực tế nó đã ghi sổ và chỉ mới có yêu cầu recall. Có thể giữ trạng thái gốc là Settled/Returned theo sự kiện và trạng thái yêu cầu là Recall Completed.

## 18. Giao dịch chưa rõ kết quả: không hủy mù quáng, không hoàn mù quáng

Nếu khách hàng báo không nhận được tiền nhưng tài khoản đã bị ghi Nợ, ngân hàng phải tra cứu:
- Mã giao dịch nội bộ và mã đối tác.
- Thời điểm gửi, ACK, response và callback.
- Bút toán Nợ tài khoản khách hàng.
- Bút toán Có clearing hoặc tài khoản phải trả.
- Sao kê nostro/vostro.
- Báo cáo clearing/settlement.
- Trạng thái tài khoản người nhận nếu đối tác cung cấp.
- Dòng return/reversal có tham chiếu giao dịch gốc.

Nếu chưa có kết quả cuối:
- Giữ trạng thái unknown/pending.
- Không gửi một lệnh mới cùng số tiền như giao dịch độc lập.
- Không hoàn tiền khi chưa có căn cứ hoặc quyết định ứng hoàn.
- Không giải phóng khoản giữ nếu nghĩa vụ thanh toán chưa được xác định.
- Mở tra soát và theo dõi SLA.
- Chỉ đóng khi biết tiền đã đến, bị trả lại, bị hủy hoặc đã được điều chỉnh hợp lệ.

Một yêu cầu hủy đang chờ không chứng minh giao dịch gốc đã bị hủy. Một thông báo accepted không chứng minh người nhận đã được ghi Có.

## 19. Phân biệt retry cùng yêu cầu với hai giao dịch độc lập

Một lệnh hủy/hoàn/điều chỉnh cũng có thể được gửi lại do timeout. Retry cùng yêu cầu không được tạo hai lần hoàn tiền hoặc hai bộ bút toán điều chỉnh.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã yêu cầu hủy/hoàn/điều chỉnh. | Hai mã yêu cầu riêng. |
| Giao dịch gốc | Cùng mã giao dịch gốc và cùng phạm vi. | Có thể cùng giao dịch gốc nhưng phạm vi/yêu cầu khác nhau được cho phép, hoặc hai giao dịch gốc khác nhau. |
| Ý định | Gửi lại để tra cứu/tiếp tục do không nhận phản hồi. | Hai yêu cầu được tạo và xác nhận độc lập. |
| Bút toán | Một bộ bút toán hoàn/điều chỉnh có hiệu lực cho yêu cầu đó. | Mỗi yêu cầu có kết quả và bút toán riêng nếu được duyệt. |
| Số tiền hoàn | Không cộng thêm do retry. | Cộng dồn nhưng không vượt số tiền có thể hoàn/thu hồi nếu không có căn cứ bồi thường khác. |
| Trạng thái | Trả trạng thái yêu cầu gốc. | Theo dõi từng yêu cầu riêng. |

Ví dụ An đã được hoàn 100 triệu theo yêu cầu RF-001, nhưng ứng dụng timeout. An gửi lại cùng RF-001:
- Ngân hàng tra cứu RF-001 và bút toán hoàn.
- Trả lại trạng thái đã hoàn.
- Không ghi Có tài khoản An thêm 100 triệu.
- Không giảm clearing hoặc tăng nostro thêm lần nữa.

Nếu An tạo yêu cầu RF-002 riêng cho một khoản phí 10.000 đồng chưa được hoàn, đây là yêu cầu khác với phạm vi khác. Hệ thống phải kiểm tra biểu phí, quyết định và số tiền đã hoàn trước đó. Không coi RF-002 là retry của RF-001 chỉ vì cùng giao dịch gốc.

Hai giao dịch chuyển tiền gốc độc lập phải có hai mã riêng. Một yêu cầu hoàn gắn với giao dịch gốc thứ nhất không tự áp dụng cho giao dịch thứ hai, dù hai lệnh có cùng người nhận và số tiền.

## 20. Hoàn tiền một phần và giới hạn số tiền có thể hoàn

Giả định giao dịch gốc 100 triệu đã ghi sổ và quyết toán. Người thụ hưởng trả lại hai đợt: 40 triệu và 60 triệu.

| Sự kiện | Tiền đã hoàn đợt này | Lũy kế đã hoàn | Còn chưa thu hồi |
|---|---:|---:|---:|
| Giao dịch gốc | 0 | 0 | 100.000.000 |
| Return-001 | 40.000.000 | 40.000.000 | 60.000.000 |
| Return-002 | 60.000.000 | 100.000.000 | 0 |

Hệ thống phải:
- Giữ mã riêng cho từng đợt hoàn.
- Tham chiếu cùng giao dịch gốc.
- Cộng lũy kế số tiền đã hoàn.
- Ngăn tổng hoàn vượt 100 triệu tiền gốc.
- Theo dõi phí và thuế riêng.
- Chỉ đánh dấu hoàn đủ khi tổng hoàn đạt số tiền được phép hoàn.
- Giữ trạng thái hoàn một phần nếu còn số tiền chưa thu hồi.

Nếu phát sinh khoản bồi thường thêm 5 triệu, phải có quyết định và tài khoản kế toán riêng; không cộng vào tiền hoàn gốc để che vượt hạn mức hoàn.

## 21. Hủy/hoàn liên quan đến phí và thuế

Phí và thuế có thể được xử lý khác nhau tùy nguyên nhân:
- Lệnh bị hủy trước ghi sổ: thông thường không thu phí giao dịch chưa phát sinh, trừ phí dịch vụ đã thực hiện và được công bố.
- Giao dịch bị đối tác trả lại: phí chuyển tiền có thể được giữ hoặc hoàn theo biểu phí/hợp đồng.
- Ngân hàng ghi sai phí: hoàn phần thu thừa theo quyết định điều chỉnh.
- Giao dịch bị đảo do lỗi ngân hàng: có thể cần hoàn cả phí và thuế liên quan theo chính sách.
- Khách hàng đổi ý sau khi lệnh đã thực hiện: phí có thể không được hoàn nếu dịch vụ đã cung cấp.
- Thuế trên phí: điều chỉnh theo quy định thuế và chứng từ, không tự coi thuế là thu nhập phí.

Ví dụ phí 10.000 đồng và thuế 1.000 đồng:
- Nếu chỉ hoàn tiền gốc 100 triệu, An nhận lại 100 triệu.
- Nếu được duyệt hoàn cả phí, ngân hàng ghi nhận giảm thu nhập phí 10.000 và điều chỉnh thuế phải nộp 1.000 theo quy tắc.
- Tổng ghi Có thêm cho An là 11.000 đồng nếu khoản phí và thuế được hoàn cho khách hàng.

Không ghi nhận thu nhập phí âm hoặc giảm thuế phải nộp nếu không có căn cứ kế toán/thuế phù hợp.

## 22. Điều chỉnh ngày giá trị và tính lại lãi

Nếu giao dịch được ghi sổ đúng số tiền nhưng sai ngày giá trị, khách hàng có thể bị tính thiếu hoặc thừa lãi. Đây là điều chỉnh sổ/ngày giá trị, không nhất thiết là hoàn toàn bộ giao dịch.

Cần tính:
- Số tiền chịu ảnh hưởng.
- Số ngày chênh lệch.
- Lãi suất áp dụng.
- Cơ sở tính lãi theo hợp đồng.
- Thuế/khấu trừ nếu có.
- Ngày giá trị đúng.
- Chênh lệch lãi cần trả/thu.
- Bút toán điều chỉnh và người phê duyệt.

Ví dụ khoản tiền gửi 100 triệu được ghi Có đúng ngày nhưng ngày giá trị bị lùi một ngày. Ngân hàng phải tính lại lãi theo điều khoản tiền gửi và ghi nhận phần lãi chênh lệch. Không tạo giao dịch chuyển tiền hoàn 100 triệu rồi gửi lại 100 triệu chỉ để sửa ngày giá trị.

## 23. Điều chỉnh sau khi ngày kế toán đã đóng

Nếu giao dịch ngày D bị phát hiện sai sau khi sổ ngày D đã đóng:
- Giữ nguyên bộ bút toán gốc của D.
- Tạo bút toán điều chỉnh/đảo vào ngày đang mở theo chính sách.
- Tham chiếu mã giao dịch và bộ bút toán gốc.
- Lưu ngày phát hiện, ngày phê duyệt, ngày hạch toán điều chỉnh và ngày giá trị.
- Tính lại lãi/phí và báo cáo bị ảnh hưởng.
- Nếu phải mở lại ngày đã đóng, cần thẩm quyền, lý do, phạm vi và hậu kiểm riêng.

Không sửa trực tiếp file sổ ngày D hoặc xóa bút toán cũ để tránh xuất hiện chênh lệch ở ngày D+1. Báo cáo phải thể hiện được sai sót phát sinh ở ngày nào và được điều chỉnh vào ngày nào.

## 24. Tài khoản suspense, clearing và tiền chưa xác định

Khi tiền đã đi hoặc quay về nhưng chưa xác định được đối tượng, có thể cần tài khoản trung gian/suspense theo chính sách.

Ví dụ đối tác trả lại 100 triệu nhưng reference bị thiếu:
- Ngân hàng xác nhận tiền đã vào tài khoản nostro.
- Chưa xác định được giao dịch gốc nào để hoàn cho khách hàng.
- Ghi nhận tiền vào suspense/return pending theo sơ đồ tài khoản.
- Tra cứu theo số tiền, thời điểm, ngân hàng gửi và dữ liệu đối tác.
- Chỉ chuyển từ suspense sang tiền gửi khách hàng khi xác định đúng giao dịch và chủ tài khoản.

Không tự động ghép khoản hoàn 100 triệu với giao dịch đang pending 100 triệu chỉ vì số tiền giống nhau. Cần mã tham chiếu hoặc bằng chứng độc lập đủ mạnh. Tài khoản suspense phải có tuổi tồn đọng, người xử lý và hạn đóng.

## 25. Dấu vết kiểm toán bắt buộc

Mỗi yêu cầu hủy, hoàn hoặc điều chỉnh cần lưu:

| Nhóm | Dữ liệu cần lưu |
|---|---|
| Giao dịch gốc | Mã giao dịch, chỉ thị, kênh, khách hàng, tài khoản nguồn/nhận, số tiền, phí và thuế. |
| Trạng thái | Trạng thái trước yêu cầu, trạng thái sau yêu cầu, thời điểm ghi Nợ/Có, settlement và ghi Có người nhận. |
| Yêu cầu mới | Mã yêu cầu hủy/recall/refund/adjustment, thời điểm và người tạo. |
| Căn cứ | Lý do, khiếu nại, chứng từ, sao kê, xác nhận đối tác và kết quả tra soát. |
| Phê duyệt | Người lập, người kiểm soát, người duyệt, vai trò, thẩm quyền và thời điểm. |
| Số tiền | Tiền gốc, phí, thuế, phần hoàn, phần còn lại, phần bồi thường nếu có. |
| Bút toán | Bộ bút toán gốc, bộ bút toán hoàn/đảo/điều chỉnh, tài khoản Nợ/Có và ngày giá trị. |
| Hạn mức | Mức đã sử dụng, khoản giữ, phần được giải phóng và cách cập nhật hạn mức. |
| Đối tác | Mã partner, mã return, recall reference, settlement reference và file/API evidence. |
| Kết quả | Trạng thái cuối, số dư trước/sau, người xử lý và bằng chứng đóng yêu cầu. |

Dấu vết phải bất biến theo quy định lưu trữ. Nếu sửa thông tin mô tả hoặc bổ sung chứng từ, lưu phiên bản và người thay đổi; không thay thế nội dung quyết định đã phê duyệt mà không có lịch sử.

## 26. Tải cao, độ trễ và chống hoàn/đảo trùng

Trong giờ cao điểm hoặc khi đối tác phản hồi chậm, khách hàng có thể gửi nhiều yêu cầu hủy/hoàn cho cùng một giao dịch. Ngân hàng cần bảo đảm:
- Mỗi giao dịch gốc có thể truy ra tất cả yêu cầu xử lý liên quan.
- Một yêu cầu hoàn chỉ tạo một kết quả ghi Có có hiệu lực.
- Retry cùng mã không tạo bút toán mới.
- Hai yêu cầu độc lập được kiểm tra lũy kế số tiền đã hoàn và số còn có thể hoàn.
- Không giải phóng khoản giữ hai lần.
- Không đảo một bộ bút toán đã đảo toàn bộ lần trước.
- Không hoàn tiền khi chưa xác định tiền đã về hoặc chưa có căn cứ ứng hoàn.
- Số dư và hạn mức được cập nhật nhất quán.
- Các yêu cầu đang chờ được đưa vào hàng đợi tra soát có SLA.
- Sổ phụ, GL, clearing và nostro đối chiếu được theo mã gốc.

Chỉ tiêu theo dõi:
- Thời gian xác định trạng thái ghi sổ/settlement.
- Thời gian xử lý yêu cầu hủy/recall.
- Thời gian từ khi nhận tiền hoàn đến khi hoàn khách hàng.
- Độ trễ p95/p99 của cập nhật trạng thái và số dư.
- Số lần retry, duplicate refund và duplicate reversal bị chặn.
- Số yêu cầu hoàn một phần và số tiền còn chưa thu hồi.
- Tuổi tồn đọng của suspense/clearing.
- Số yêu cầu quá SLA và số chênh lệch chưa đóng.

Ngưỡng cụ thể phải theo SLA của sản phẩm và đối tác. Không ưu tiên trả trạng thái nhanh hơn tính đúng của số dư. Khi kết quả chưa rõ, trạng thái phải thể hiện pending/unknown và tiếp tục tra soát.

## 27. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Hủy trước xác thực | Lệnh mới tạo, chưa xác thực, chưa giữ tiền. | Hủy chỉ thị; không phát sinh bút toán hoặc thay đổi số dư. |
| Hủy khi đang chờ duyệt | Lệnh chưa ghi sổ, người yêu cầu có quyền hủy. | Hủy theo quy trình; không ghi sổ; lưu người và thời điểm. |
| Hủy khi đã giữ tiền | Giữ 100.011.000 đồng, chưa ghi sổ. | Giải phóng đúng khoản giữ; số dư sổ không đổi; số dư khả dụng phục hồi. |
| Hủy lệnh đã gửi đối tác | Đối tác đã nhận nhưng chưa trả kết quả hủy. | Trạng thái recall requested/pending; chưa thông báo hủy thành công. |
| Đối tác xác nhận hủy | Đối tác xác nhận lệnh chưa quyết toán và đã hủy. | Cập nhật cancelled; giải phóng giữ/hạn mức theo quy tắc; không có bút toán chuyển cuối. |
| Đối tác đã quyết toán | Lệnh đã settlement trước khi yêu cầu hủy đến. | Không hủy trực tiếp; chuyển sang quy trình thu hồi/hoàn. |
| Hoàn tiền toàn bộ | Giao dịch gốc 100 triệu đã quyết toán, đối tác trả lại 100 triệu. | Ghi nhận tiền về, hoàn khách hàng 100 triệu một lần và liên kết mã gốc. |
| Hoàn tiền một phần | Giao dịch 100 triệu, đối tác trả lại 40 triệu. | Ghi nhận hoàn 40 triệu; còn 60 triệu chưa thu hồi. |
| Hoàn nhiều đợt | Hoàn 40 triệu rồi 60 triệu. | Lũy kế 100 triệu; không vượt số tiền được hoàn. |
| Hoàn tiền nhưng không hoàn phí | Gốc 100 triệu, phí 10.000 và thuế 1.000; chỉ hoàn gốc. | Khách hàng nhận lại 100 triệu; phí/thuế xử lý theo biểu phí. |
| Hoàn cả phí | Có quyết định hoàn phí 10.000 và thuế 1.000. | Ghi bút toán hoàn phí/thuế đúng quy tắc; tổng hoàn được phân loại riêng. |
| Đảo bút toán gốc | Bộ bút toán đã ghi sổ và được duyệt đảo. | Tạo bộ bút toán ngược tham chiếu bộ gốc; không xóa dòng gốc. |
| Điều chỉnh GL sai | 100 triệu ghi vào suspense thay vì clearing, khách hàng và tiền thực tế đúng. | Nợ suspense 100 triệu, Có clearing 100 triệu; không đổi số dư khách hàng. |
| Ghi sai tài khoản khách hàng | Ghi Nợ nhầm X thay vì Y, tiền chưa đi ra ngoài. | Khôi phục X và ghi nhận đúng Y theo chỉ thị/quyền; bút toán cân bằng và có phê duyệt. |
| Ghi sai tài khoản sau settlement | Tiền đã chuyển từ X ra ngoài. | Không chỉ chuyển bút toán sang Y; phải xử lý dòng tiền/thu hồi và trách nhiệm trước. |
| Sai số tiền do phí | Ghi Nợ thừa 99.000 đồng nhưng tiền gốc chuyển đúng. | Chỉ điều chỉnh phần phí/thuế thu thừa; không đảo tiền gốc. |
| Sai ngày giá trị | Số tiền đúng nhưng ngày giá trị sai một ngày. | Tính lại lãi/chi phí; ghi bút toán điều chỉnh, không tạo chuyển tiền giả. |
| Thay đổi chỉ thị trước xác thực | Khách hàng đổi người nhận khi lệnh chưa xác thực. | Sửa chỉ thị trước xác thực theo quy trình hoặc hủy/tạo mới. |
| Thay đổi chỉ thị sau xác thực | Khách hàng đổi số tiền/người nhận khi lệnh chưa ghi sổ. | Hủy lệnh cũ nếu được phép; xác thực/phê duyệt lại lệnh mới. |
| Thay đổi sau ghi sổ | Lệnh đã ghi sổ, khách hàng yêu cầu đổi người nhận. | Không sửa đè; xử lý recall/return và giao dịch mới nếu hợp lệ. |
| Yêu cầu hoàn thiếu chứng từ | Chỉ có yêu cầu miệng, chưa có bằng chứng. | Chờ bổ sung/tra soát; không ghi Có khách hàng nếu chưa có căn cứ. |
| Tiền hoàn vào suspense | Đối tác trả 100 triệu nhưng thiếu reference. | Ghi suspense; không tự ghép với giao dịch cùng số tiền. |
| Xác định được giao dịch hoàn | Có reference và sao kê xác nhận tiền về. | Chuyển suspense sang tài khoản khách hàng bằng bút toán cân bằng. |
| Giao dịch chưa rõ kết quả | Khách hàng yêu cầu hoàn nhưng đối tác chưa xác nhận. | Giữ pending/unknown; không tạo lệnh mới hoặc hoàn mù quáng. |
| Retry cùng yêu cầu hoàn | RF-001 đã hoàn 100 triệu, khách hàng gửi lại RF-001. | Trả kết quả gốc; không ghi Có thêm 100 triệu. |
| Hai yêu cầu độc lập | RF-001 hoàn gốc 100 triệu; RF-002 yêu cầu hoàn phí 11.000 đồng. | Xử lý phạm vi riêng; tổng tiền không vượt khoản đủ điều kiện hoàn. |
| Retry cùng mã đổi số tiền | RF-001 gửi lại với số tiền hoàn khác. | Báo xung đột nội dung; không ghi đè yêu cầu gốc. |
| Đảo sau khi ngày kế toán đóng | Giao dịch D được đảo ở D+1. | Ghi điều chỉnh ở ngày mở theo chính sách, liên kết bộ gốc và giữ lịch sử D. |
| Tải cao nhiều yêu cầu | Nhiều yêu cầu hủy/hoàn/đảo đến cùng một giao dịch. | Không hoàn/đảo trùng, không giải phóng giữ hai lần; p95/p99 theo SLA. |
| Đối soát cuối ngày | Có lệnh hủy, return, refund, GL adjustment và giao dịch pending. | Khớp giao dịch gốc, yêu cầu mới, số dư, hạn mức, clearing, nostro và bút toán; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng chọn đúng cách xử lý theo trạng thái ghi sổ và quyết toán; hủy chỉ áp dụng khi lệnh còn có thể dừng; hoàn/thu hồi có bằng chứng tiền về hoặc căn cứ ứng hoàn; điều chỉnh sổ có chứng từ và quyền phê duyệt; mọi bút toán mới liên kết giao dịch gốc; phí, thuế, số dư và hạn mức được cập nhật đúng; retry không tạo hoàn/đảo lần hai; hai yêu cầu độc lập được xử lý riêng; và lịch sử giao dịch cùng kết quả đối soát có thể truy nguyên đầy đủ.
