# Phân biệt tra cứu trạng thái, tra soát và yêu cầu hoàn trả

Khi một khoản chuyển tiền chưa đến người nhận, bị ghi nhận sai hoặc khách hàng không nhận được phản hồi, ngân hàng có thể tiếp nhận ba loại yêu cầu khác nhau: tra cứu trạng thái, tra soát và yêu cầu hủy/thu hồi/hoàn trả. Ba yêu cầu này có mục đích, phạm vi kiểm tra, trách nhiệm xử lý và tác động tài chính khác nhau.

**Tra cứu trạng thái** là việc cung cấp thông tin đang có về một giao dịch: đã tiếp nhận, đã ghi Nợ, đang xử lý, đã gửi sang ngân hàng khác, đã ghi Có người thụ hưởng, bị từ chối hay đang trả lại. Tra cứu thường không làm thay đổi giao dịch và không tạo bút toán.

**Tra soát** là quy trình điều tra chính thức khi thông tin giữa khách hàng, ngân hàng gửi, ngân hàng trung gian và ngân hàng hưởng không khớp hoặc kết quả chưa rõ. Ngân hàng thu thập hồ sơ, đối chiếu thông điệp, bút toán, sao kê tài khoản đại lý và phản hồi của các bên để xác định tiền đang ở đâu, giao dịch đã được thực hiện thế nào và cần xử lý sai lệch ra sao. Mở hồ sơ tra soát không tự động đồng nghĩa với hoàn tiền.

**Yêu cầu hoàn trả** là đề nghị hủy lệnh chưa thực hiện, thu hồi khoản thanh toán đã gửi hoặc trả lại tiền đã nhận/đã ghi Có. Khả năng thực hiện phụ thuộc trạng thái giao dịch, quy tắc của tuyến thanh toán, thỏa thuận, căn cứ pháp lý và việc tiền còn có thể thu hồi hay không. Việc gửi yêu cầu hoàn trả không tự động đảo bút toán hoặc bảo đảm người gửi được nhận lại tiền.

Ba nghiệp vụ có thể nối tiếp nhau. Khách hàng có thể tra cứu trước, mở tra soát khi trạng thái không giải thích được vấn đề, sau đó gửi yêu cầu thu hồi nếu phát hiện chuyển nhầm. Ngân hàng phải giữ liên kết giữa các yêu cầu với giao dịch gốc để không tạo nhiều hồ sơ hoặc nhiều lần hoàn tiền cho cùng một nghĩa vụ.

## 1. Phân biệt mục đích và tác động của từng yêu cầu

| Tiêu chí | Tra cứu trạng thái | Tra soát | Yêu cầu hủy/thu hồi/hoàn trả |
|---|---|---|---|
| Mục đích | Biết giao dịch đang ở bước nào. | Xác minh sự kiện, tìm nguyên nhân sai lệch hoặc kết quả chưa rõ. | Đề nghị dừng, thu hồi hoặc trả lại tiền. |
| Câu hỏi chính | Giao dịch đã được tiếp nhận, ghi Nợ, chuyển đi hay ghi Có chưa? | Tiền đang ở đâu, ai đã xử lý, dữ liệu/bút toán nào không khớp? | Có thể dừng hoặc lấy lại tiền không; ai có quyền chấp thuận? |
| Hồ sơ | Mã giao dịch, mã tham chiếu, thông tin xác thực khách hàng. | Hồ sơ giao dịch, chứng từ, thời điểm, sao kê, thông điệp và bằng chứng liên quan. | Giao dịch gốc, lý do, căn cứ yêu cầu, thông tin người nhận và xác nhận/thẩm quyền cần thiết. |
| Đơn vị xử lý | Bộ phận dịch vụ hoặc kênh tra cứu. | Bộ phận tra soát/thanh toán và các ngân hàng liên quan. | Bộ phận thanh toán/tra soát, ngân hàng nhận và có thể cả người thụ hưởng. |
| Tác động tức thời đến số dư | Không đổi. | Thông thường không đổi; có thể phát sinh giữ tiền theo biện pháp riêng nếu có căn cứ. | Không tự động đổi; chỉ thay đổi khi hủy/thu hồi/hoàn trả được chấp nhận và có bút toán hợp lệ. |
| Kết quả | Trạng thái hiện tại và thời điểm cập nhật. | Kết luận điều tra, nguyên nhân và hướng xử lý. | Hủy thành công, thu hồi thành công, trả lại một phần/toàn bộ hoặc không thể thu hồi. |

Không dùng “đã tra cứu” để thay cho “đã tra soát”, cũng không dùng “đã gửi yêu cầu hoàn trả” để mô tả “đã hoàn tiền”. Trạng thái phải nói rõ hành động nào đã xảy ra và kết quả nào đã được xác nhận.

## 2. Tra cứu trạng thái giao dịch

Tra cứu trạng thái phù hợp khi khách hàng muốn biết tiến độ của một lệnh mà chưa có bằng chứng cho thấy giao dịch sai. Ví dụ khách hàng đã chuyển tiền nhưng người nhận chưa thấy tiền, hoặc ứng dụng báo đang xử lý sau khi mất kết nối.

### 2.1. Thông tin cần dùng để tra cứu

- Mã giao dịch do ngân hàng gửi cấp.
- Mã yêu cầu/khóa nhận diện nếu lệnh được tạo từ kênh số.
- Mã tham chiếu thanh toán hoặc mã tra cứu của hệ thống bên ngoài nếu có.
- Tài khoản nguồn, ngày giờ, số tiền và đồng tiền.
- Thông tin người thụ hưởng đủ để xác định đúng giao dịch.
- Kênh giao dịch và trạng thái cuối cùng khách hàng nhìn thấy.

Ngân hàng cần xác thực người yêu cầu có quyền xem thông tin tài khoản/giao dịch. Không tiết lộ dữ liệu người thụ hưởng hoặc bên thứ ba vượt phạm vi được phép.

### 2.2. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa nghiệp vụ | Tác động số dư |
|---|---|---|
| Chưa tiếp nhận | Ngân hàng chưa tìm thấy yêu cầu trong phạm vi tra cứu. | Chưa phát sinh ghi Nợ từ giao dịch đó; vẫn cần kiểm tra đúng mã/kênh trước khi kết luận. |
| Đã tiếp nhận | Ngân hàng đã ghi nhận chỉ thị. | Có thể chưa thay đổi số dư; phụ thuộc bước giữ tiền/hạch toán. |
| Đang kiểm tra/phê duyệt | Đang xác minh hồ sơ, quyền hoặc hạn mức. | Có thể có khoản giữ nếu quy trình quy định; chưa mặc nhiên là đã ghi Nợ. |
| Đã giữ tiền | Một khoản tiền được dành riêng cho giao dịch. | Số dư sổ cái chưa đổi; số dư khả dụng giảm. |
| Đã ghi Nợ khách hàng | Tài khoản nguồn đã bị ghi Nợ. | Số dư sổ cái giảm; phải xác định khoản tiền đang ở ngân hàng hay đã chuyển đi. |
| Đã gửi thanh toán | Chỉ thị đã được gửi sang hệ thống/ngân hàng tiếp theo. | Không chứng minh tiền đã quyết toán hoặc người nhận đã được ghi Có. |
| Đang xử lý tại ngân hàng trung gian | Một chặng thanh toán đang được xử lý. | Theo dõi Nostro/Vostro và khoản phải trả; không ghi Nợ khách hàng lần hai. |
| Đã ghi Có người thụ hưởng | Ngân hàng hưởng xác nhận tài khoản đích đã được ghi Có. | Nghĩa vụ chuyển tiền đã hoàn tất theo trạng thái ghi Có được xác nhận. |
| Bị từ chối | Lệnh không được thực hiện tại một chặng. | Cần xác định tiền đã bị ghi Nợ/đang giữ hay chưa và quy trình trả lại. |
| Đang trả lại | Khoản tiền bị từ chối hoặc được chấp thuận trả lại đang đi ngược tuyến. | Chưa được coi là khách hàng đã nhận lại tiền cho đến khi có bút toán ghi Có hợp lệ. |
| Chưa rõ kết quả | Chưa có đủ bằng chứng xác định trạng thái cuối. | Không tự ghi Nợ, hoàn tiền hoặc giải phóng khoản giữ khi chưa đối chiếu. |

Tra cứu nên trả trạng thái mới nhất kèm thời điểm cập nhật, nguồn xác nhận và bước tiếp theo nếu giao dịch còn đang xử lý. Nếu trạng thái chỉ dựa trên thông điệp ngân hàng gửi đi, phải ghi rõ đây là trạng thái gửi thông điệp, không phải bằng chứng người nhận đã nhận tiền.

## 3. Tra soát chính thức

Tra soát được mở khi cần điều tra sự khác biệt hoặc kết quả không thể giải thích bằng tra cứu trạng thái thông thường. Các lý do thường gặp:

- Người gửi bị ghi Nợ nhưng người thụ hưởng chưa nhận tiền quá thời hạn dự kiến.
- Ngân hàng gửi báo đã chuyển nhưng ngân hàng hưởng không tìm thấy khoản tiền.
- Số tiền người nhận được ghi Có khác số tiền chỉ thị mà không rõ phí hoặc tỷ giá.
- Giao dịch bị từ chối/trả lại nhưng tiền chưa về tài khoản nguồn.
- Khách hàng cho rằng bị ghi Nợ hai lần.
- Một giao dịch được gửi lại sau timeout và chưa rõ có phát sinh hai giao dịch tài chính hay không.
- Tài khoản người nhận bị ghi Có nhầm hoặc ghi Có sai số tiền.
- Sao kê khách hàng, sao kê Nostro/Vostro và thông điệp thanh toán không khớp.

Tra soát phải có mã hồ sơ riêng và liên kết với mã giao dịch gốc. Hồ sơ cần thể hiện lý do, bên yêu cầu, thời điểm tiếp nhận, thời hạn xử lý, ngân hàng/bộ phận đang giữ việc, bằng chứng đã thu thập, câu hỏi cần trả lời và kết quả cuối cùng.

### 3.1. Hồ sơ tra soát

| Nhóm thông tin | Dữ liệu cần thu thập |
|---|---|
| Người yêu cầu | Chủ tài khoản/người đại diện, thông tin xác thực, kênh và thời điểm yêu cầu. |
| Giao dịch gốc | Mã yêu cầu, mã giao dịch, ngày giờ, số tiền, đồng tiền, tài khoản nguồn và tài khoản đích. |
| Thông tin thanh toán | Người gửi/nhận, ngân hàng gửi, ngân hàng đại lý, ngân hàng hưởng, mã tham chiếu và nội dung thanh toán. |
| Số dư và bút toán | Số dư trước/sau, khoản giữ, bút toán ghi Nợ/Ghi Có, tài khoản trung gian và ngày giá trị. |
| Bằng chứng bên ngoài | Thông điệp gửi/nhận, xác nhận ngân hàng đại lý, sao kê Nostro/Vostro, thông báo trả lại hoặc xác nhận ghi Có. |
| Sai lệch | Số tiền, đồng tiền, thời điểm, trạng thái hoặc thông tin nào đang không khớp. |
| Hướng xử lý | Tiếp tục chờ, yêu cầu bổ sung, điều chỉnh, thu hồi, trả lại hoặc kết luận không có sai lệch. |

Không yêu cầu khách hàng cung cấp lại thông tin ngân hàng đã có và có thể tra cứu hợp lệ. Nếu cần chứng từ bổ sung, phải nêu rõ tài liệu nào, vì sao cần và thời hạn cung cấp.

### 3.2. Các bước xử lý tra soát

1. Tiếp nhận và xác thực người yêu cầu.
2. Kiểm tra giao dịch gốc và xác định câu hỏi cần giải quyết.
3. Đối chiếu sổ phụ tài khoản nguồn, sổ cái và trạng thái khoản giữ.
4. Tra cứu mã tham chiếu tại hệ thống thanh toán và ngân hàng liên quan.
5. Đối chiếu sao kê Nostro/Vostro, số tiền thực chuyển, phí và ngày giá trị.
6. Xác định ngân hàng/bộ phận đang nắm giữ tiền hoặc đang chờ thông tin.
7. Gửi yêu cầu làm rõ qua kênh tra soát phù hợp và theo dõi thời hạn phản hồi.
8. Xác minh kết quả với bút toán và bằng chứng cuối cùng.
9. Thực hiện điều chỉnh/hoàn trả nếu có căn cứ và phê duyệt.
10. Thông báo kết quả cho khách hàng, đóng hồ sơ hoặc chuyển cấp xử lý nếu còn tranh chấp.

Tra soát không phải là thao tác đổi trạng thái để làm giao dịch “trông như đã xong”. Kết luận phải dựa trên bằng chứng và chỉ ra tác động cụ thể đến tài khoản khách hàng, tài khoản đại lý, phí và khoản phải trả.

## 4. Yêu cầu hủy, thu hồi và hoàn trả: phân biệt đúng thuật ngữ

Các yêu cầu sau có liên quan nhưng không giống nhau:

| Thuật ngữ | Thời điểm thường áp dụng | Ý nghĩa |
|---|---|---|
| Hủy lệnh (cancellation) | Trước khi giao dịch được thực hiện/được quyết toán theo quy tắc tuyến. | Đề nghị dừng một lệnh chưa hoàn tất. |
| Thu hồi lệnh (recall) | Sau khi lệnh đã được gửi đi hoặc đã qua một chặng. | Đề nghị các ngân hàng liên quan thu hồi khoản thanh toán. Không bảo đảm lấy lại được tiền. |
| Yêu cầu trả lại (return request) | Khi khoản tiền đã đến ngân hàng hưởng hoặc có lý do cần trả ngược. | Đề nghị ngân hàng hưởng/người thụ hưởng trả lại toàn bộ hoặc một phần. |
| Giao dịch hoàn trả (return transaction) | Khi tiền thực tế được trả lại và có bút toán tương ứng. | Giao dịch tài chính mới ghi nhận khoản tiền quay về, có liên kết với giao dịch gốc. |
| Hoàn tiền (refund) | Tùy sản phẩm, thường là khoản ghi Có lại cho khách hàng sau khi nghĩa vụ hoàn tiền được xác lập. | Kết quả tài chính thực tế; cần có căn cứ, số tiền, đồng tiền và ngày giá trị. |

Gửi yêu cầu hủy/thu hồi không có nghĩa lệnh đã bị dừng. Nếu tiền đã được ghi Có cho người thụ hưởng, ngân hàng hưởng có thể cần sự đồng ý của người nhận hoặc căn cứ pháp lý để ghi Nợ lại tài khoản. Ngân hàng gửi không được tự ghi Có lại tiền cho khách hàng chỉ vì đã gửi yêu cầu thu hồi, trừ khi có cơ chế ứng trước/đền bù được phê duyệt riêng.

## 5. Xác định có thể hủy hoặc thu hồi ở trạng thái nào

| Trạng thái giao dịch | Khả năng xử lý | Quy tắc số dư |
|---|---|---|
| Chưa được tiếp nhận | Có thể dừng yêu cầu tại kênh nếu chưa tạo giao dịch. | Không phát sinh bút toán; khoản giữ chưa có hoặc được giải phóng nếu có. |
| Đã tiếp nhận, chưa giữ tiền/chưa hạch toán | Có thể hủy theo quy tắc ngân hàng. | Không ghi Nợ; đóng yêu cầu và lưu dấu vết. |
| Đã giữ tiền, chưa hạch toán | Có thể hủy nếu chưa chuyển sang bước không thể dừng. | Giải phóng khoản giữ đúng một lần; số dư sổ cái không đổi. |
| Đã ghi Nợ nhưng chưa gửi thanh toán | Có thể hủy/đảo nội bộ nếu quy trình và kiểm soát cho phép. | Ghi Có lại tài khoản nguồn bằng bút toán đảo/hoàn có tham chiếu. |
| Đã gửi thanh toán, chưa quyết toán | Có thể gửi yêu cầu hủy/thu hồi theo quy tắc tuyến. | Chưa ghi Có lại khách hàng cho đến khi tiền được xác nhận quay về hoặc có căn cứ ứng trước. |
| Ngân hàng đại lý đã ghi Nợ Nostro | Thu hồi phụ thuộc khả năng dừng/đảo tại đại lý hoặc tuyến tiếp theo. | Theo dõi khoản tiền đang trên đường về; không giả định Nostro đã được ghi Có lại. |
| Ngân hàng hưởng đã nhận nhưng chưa ghi Có người thụ hưởng | Có thể yêu cầu dừng/giữ và trả lại nếu quy tắc cho phép. | Khoản tiền có thể ở tài khoản chờ; cần xác nhận trước khi ghi Có lại nguồn. |
| Người thụ hưởng đã được ghi Có | Thường cần yêu cầu thu hồi và có thể cần sự đồng ý/căn cứ pháp lý để ghi Nợ lại. | Không tự ghi Nợ tài khoản người nhận hoặc ghi Có lại người gửi khi chưa có căn cứ. |
| Người thụ hưởng đã sử dụng tiền | Khả năng thu hồi có thể bị hạn chế. | Mở hồ sơ tra soát/tranh chấp; không bảo đảm thu hồi đủ. |
| Khoản tiền đã bị trả lại | Xác nhận tiền đã về ngân hàng gửi và xử lý phí/tỷ giá. | Chỉ ghi Có lại khách hàng khi có bằng chứng tiền về hoặc khoản phải thu/ứng trước được phê duyệt. |

Khả năng hủy/thu hồi phụ thuộc tuyến thanh toán, đồng tiền, thời điểm, quy tắc hệ thống và thỏa thuận giữa các bên. Không dùng một trạng thái chung “đã gửi” để kết luận không thể hủy hoặc chắc chắn thu hồi được.

## 6. Tác động đến số dư và bút toán trong từng loại yêu cầu

### 6.1. Tra cứu trạng thái

Tra cứu chỉ đọc dữ liệu hiện có. Không ghi Nợ, ghi Có, thu phí, giải phóng khoản giữ hoặc thay đổi hạn mức. Nếu tra cứu phát hiện trạng thái chưa rõ, có thể tạo hồ sơ tra soát riêng nhưng không được tạo bút toán tài chính chỉ vì hồ sơ được mở.

### 6.2. Mở hồ sơ tra soát

Việc mở hồ sơ tra soát thông thường không làm thay đổi số dư khách hàng. Giao dịch gốc tiếp tục ở trạng thái hiện tại. Nếu ngân hàng áp dụng biện pháp tạm giữ hoặc hạn chế giao dịch trong trường hợp có căn cứ, đó phải là quyết định nghiệp vụ riêng, có thẩm quyền, phạm vi và thông báo phù hợp; không tự động phát sinh chỉ vì khách hàng khiếu nại.

### 6.3. Hủy trước hạch toán

Nếu khoản tiền chỉ được giữ, hủy hợp lệ làm giải phóng khoản giữ. Số dư sổ cái không đổi; số dư khả dụng tăng trở lại đúng số tiền đã giữ. Không tạo bút toán ghi Có nếu chưa từng ghi Nợ.

### 6.4. Đảo/hoàn sau khi ghi Nợ

Nếu tài khoản nguồn đã bị ghi Nợ nhưng thanh toán chưa rời ngân hàng và được hủy hợp lệ, ngân hàng có thể ghi Có lại tài khoản nguồn bằng bút toán đảo/hoàn:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/chờ chuyển tiền | 10.000.000 |  |
| Tiền gửi phải trả khách hàng nguồn |  | 10.000.000 |

Bút toán minh họa chỉ áp dụng khi khoản phải trả chưa được thanh toán ra ngoài và tiền có thể giải phóng theo quy trình. Nếu phí đã phát sinh, cần xử lý phí riêng theo biểu phí và điều khoản; không tự động hoàn hoặc giữ phí.

### 6.5. Thu hồi sau khi đã chuyển ra ngoài

Khi lệnh đã được quyết toán qua Nostro/đại lý, yêu cầu thu hồi không tự tạo tiền quay về. Ngân hàng gửi theo dõi một khoản phải thu/đang chờ thu hồi hoặc trạng thái tương ứng theo chính sách kế toán. Chỉ khi có xác nhận tiền đã quay về và được ghi Có vào tài khoản đại lý/ngân hàng gửi mới thực hiện ghi Có lại khách hàng, trừ trường hợp ngân hàng được phê duyệt ứng trước.

### 6.6. Trả lại từ ngân hàng hưởng

Nếu ngân hàng hưởng từ chối và trả lại khoản tiền, ngân hàng gửi nhận khoản tiền quay về, đối chiếu số tiền ròng sau phí và tỷ giá rồi ghi Có lại khách hàng theo điều khoản. Giao dịch hoàn phải liên kết với giao dịch gốc; không xóa dòng ghi Nợ ban đầu.

## 7. Ví dụ bút toán theo vòng đời chuyển tiền

Các tài khoản kế toán dưới đây là tên mô tả. Tài khoản thực tế, thời điểm ghi nhận và cách hạch toán phụ thuộc hệ thống tài khoản và chính sách ngân hàng.

### 7.1. Khách hàng chuyển 10.000.000 đồng, ngân hàng đã ghi Nợ và đang chờ thanh toán

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 10.000.000 |  |
| Phải trả thanh toán/chờ chuyển tiền |  | 10.000.000 |

Số dư sổ cái tài khoản A giảm 10.000.000 đồng. Khoản tiền được theo dõi trong nghĩa vụ thanh toán; người thụ hưởng chưa được coi là đã nhận.

### 7.2. Tra cứu trạng thái hoặc mở tra soát

Không phát sinh bút toán mới. Số dư tài khoản A và khoản phải trả thanh toán giữ nguyên. Hồ sơ tra soát chỉ bổ sung thông tin, trạng thái, bằng chứng và người chịu trách nhiệm.

### 7.3. Hủy trước khi tiền rời ngân hàng

Nếu giao dịch được hủy hợp lệ trước khi thanh toán ra ngoài:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/chờ chuyển tiền | 10.000.000 |  |
| Tiền gửi phải trả khách hàng A |  | 10.000.000 |

Số dư tài khoản A được khôi phục 10.000.000 đồng. Nếu trước đó chỉ giữ tiền mà chưa ghi Nợ, chỉ giải phóng khoản giữ; không ghi Có thêm lần nữa.

### 7.4. Tiền đã đi qua đại lý và sau đó được trả lại

Khi ngân hàng gửi thanh toán qua Nostro, khoản phải trả được tất toán và tài sản Nostro giảm. Nếu sau đó tiền được trả lại, ngân hàng ghi nhận Nostro tăng hoặc khoản phải thu từ đại lý theo bằng chứng thực tế; sau đó ghi Có lại khách hàng theo số tiền ròng phải trả. Nếu bị khấu trừ phí hoặc chênh lệch tỷ giá, cần tách và giải thích từng khoản.

Ví dụ ngân hàng gửi 10.000.000 đồng tương đương ngoại tệ, khi trả lại ngân hàng chỉ nhận về giá trị tương đương 9.950.000 đồng do phí hợp lệ 50.000 đồng. Không tự ghi Có khách hàng đủ 10.000.000 đồng rồi bỏ qua phí; cũng không tự trừ 50.000 đồng nếu chỉ thị phí quy định ngân hàng chịu. Cần xác định thỏa thuận, đồng tiền trả về, tỷ giá và bên chịu phí trước khi hạch toán.

### 7.5. Người nhận đã được ghi Có

Nếu ngân hàng hưởng đã ghi Có tài khoản người thụ hưởng, yêu cầu thu hồi chỉ là đề nghị. Ngân hàng gửi không được tự đảo bút toán của ngân hàng hưởng hoặc ghi Có lại tài khoản người gửi. Nếu ngân hàng hưởng và người thụ hưởng chấp thuận trả lại, giao dịch trả lại là một giao dịch mới có tham chiếu giao dịch gốc.

## 8. Phân biệt tra soát với yêu cầu hoàn trả khi nghi chuyển nhầm

Khi khách hàng cho rằng chuyển nhầm người nhận hoặc số tiền, ngân hàng cần tách hai câu hỏi:

1. **Tra soát sự kiện:** giao dịch đã được xử lý đến đâu, tài khoản nào đã bị ghi Nợ/Ghi Có, tiền đang ở ngân hàng nào, thông tin người nhận có đúng với chỉ thị đã xác nhận không?
2. **Yêu cầu thu hồi:** khách hàng muốn ngân hàng gửi đề nghị dừng/thu hồi/trả lại tiền. Đây là yêu cầu tác động đến giao dịch và có thể cần sự phối hợp/chấp thuận của ngân hàng nhận hoặc người thụ hưởng.

Nếu ngân hàng thực hiện đúng chỉ thị mà khách hàng nhập sai tài khoản, đây có thể là giao dịch hợp lệ theo chỉ thị nhưng khách hàng yêu cầu hỗ trợ thu hồi. Không tự kết luận ngân hàng có lỗi hoặc tự động ghi Có lại tiền.

Nếu ngân hàng ghi sai so với chỉ thị đã được khách hàng xác nhận, đây là sai sót nghiệp vụ cần điều tra và xử lý trách nhiệm/điều chỉnh theo quy trình. Không bắt khách hàng chịu phí thu hồi hoặc rủi ro phát sinh do lỗi của ngân hàng nếu chính sách và quy định không cho phép.

Nếu lệnh chưa thực hiện, có thể hủy theo điều kiện. Nếu đã ghi Có đúng tài khoản đích, ngân hàng cần yêu cầu thu hồi và xử lý theo quy tắc của tuyến; việc thu hồi có thể không thành công nếu tiền đã được người nhận sử dụng hoặc không có căn cứ để ghi Nợ lại.

## 9. Phí tra soát, phí thu hồi và phí hoàn trả

Phí có thể khác nhau theo loại yêu cầu và nguyên nhân:

| Loại phí | Khi nào có thể phát sinh | Điểm cần kiểm soát |
|---|---|---|
| Phí tra soát | Ngân hàng cung cấp dịch vụ tra soát theo biểu phí/hợp đồng. | Xác định bên chịu phí, điều kiện miễn phí và trường hợp lỗi ngân hàng. |
| Phí hủy/thu hồi | Gửi yêu cầu hủy/thu hồi đến ngân hàng đại lý hoặc ngân hàng hưởng. | Có thể phát sinh dù thu hồi không thành công nếu phí bên ngoài đã phát sinh; phải công bố và giải thích. |
| Phí ngân hàng trung gian | Ngân hàng đại lý xử lý yêu cầu hoặc chuyển trả. | Đối chiếu thông báo phí/sao kê; không thu trùng với phí ngân hàng gửi. |
| Phí hoàn trả | Xử lý khoản tiền bị trả lại hoặc chuyển ngược. | Xác định phí được khấu trừ ở chặng nào và bên chịu theo chỉ thị gốc. |
| Thuế trên phí | Phụ thuộc bản chất dịch vụ và quy định có hiệu lực. | Tách phí trước thuế, thuế và tổng thu; không áp dụng mức thuế chung cho mọi trường hợp. |

Nếu giao dịch bị lỗi do ngân hàng, việc thu phí tra soát/thu hồi phải theo chính sách, hợp đồng và quy định; không tự động thu phí khách hàng. Nếu khách hàng nhập sai thông tin và yêu cầu thu hồi, phí bên ngoài có thể phát sinh nhưng cần được thông báo trước khi thực hiện nếu điều kiện cho phép.

## 10. Thời hạn xử lý và cập nhật khách hàng

Thời hạn tra cứu, tra soát và yêu cầu thu hồi phụ thuộc loại giao dịch, đồng tiền, tuyến thanh toán, ngân hàng liên quan và quy định áp dụng. Không nên gộp tất cả vào một SLA duy nhất.

Ngân hàng cần phân biệt:

- **Thời gian phản hồi tra cứu:** thời gian trả trạng thái hiện có cho khách hàng.
- **Thời gian tiếp nhận tra soát:** thời gian xác thực, mở hồ sơ và thông báo mã hồ sơ.
- **Thời gian điều tra nội bộ:** thời gian đối chiếu sổ phụ, sổ cái, Nostro/Vostro và thông điệp.
- **Thời gian phản hồi ngân hàng ngoài:** phụ thuộc ngân hàng đại lý/ngân hàng hưởng và quy tắc tuyến.
- **Thời gian thực hiện hoàn trả:** thời gian từ khi chấp thuận trả lại đến khi tiền thực tế quay về và ghi Có khách hàng.

Mỗi hồ sơ cần có ngày tiếp nhận, hạn phản hồi dự kiến, trạng thái hiện tại, bên đang giữ xử lý, lần cập nhật gần nhất và hành động tiếp theo. Nếu thời hạn dự kiến thay đổi do chờ ngân hàng ngoài hoặc cần khách hàng bổ sung chứng từ, phải thông báo lý do và mốc cập nhật mới.

Không cam kết một ngày hoàn tiền cố định khi ngân hàng chưa kiểm soát được việc chấp thuận và chuyển tiền của các bên khác. Có thể cam kết thời điểm cập nhật tình trạng tiếp theo, ngay cả khi chưa có kết quả cuối.

## 11. Phân biệt gửi lại cùng yêu cầu với hai yêu cầu độc lập

Khách hàng có thể gửi lại yêu cầu tra cứu, tra soát hoặc thu hồi vì không nhận được phản hồi. Ngân hàng phải nhận diện yêu cầu gửi lại để không tạo hồ sơ trùng hoặc thực hiện hai lần hoàn tiền.

### 11.1. Gửi lại cùng yêu cầu

Nếu cùng mã yêu cầu/khóa nhận diện và cùng nội dung được gửi lại, ngân hàng trả về cùng mã hồ sơ hoặc mã giao dịch và trạng thái hiện tại. Không mở thêm hồ sơ trùng, không gửi thêm yêu cầu thu hồi cùng nội dung nếu yêu cầu trước vẫn đang xử lý, không ghi Có khách hàng hoặc thu phí lần hai chỉ vì thông điệp được gửi lại.

Nếu yêu cầu đầu tiên đang chờ ngân hàng hưởng phản hồi, lần gửi lại phải hiển thị trạng thái đang chờ. Nếu đã có kết quả cuối, trả kết quả và bằng chứng đã lưu.

### 11.2. Hai yêu cầu độc lập

Hai yêu cầu có mã riêng có thể độc lập nếu liên quan đến hai giao dịch gốc khác nhau hoặc khách hàng thực sự gửi một yêu cầu mới sau khi yêu cầu trước đã kết thúc. Ví dụ khách hàng tra soát hai khoản chuyển tiền khác nhau cùng ngày; mỗi khoản phải có hồ sơ riêng.

Không gộp hai giao dịch gốc thành một hồ sơ chỉ vì cùng tài khoản, cùng số tiền hoặc cùng người nhận. Cũng không coi hai lần gửi cùng mã là hai yêu cầu chỉ vì đến từ hai kênh khác nhau.

### 11.3. Yêu cầu mới sau khi hồ sơ cũ kết thúc

Nếu khách hàng cung cấp bằng chứng mới hoặc đề nghị xử lý một vấn đề khác sau khi hồ sơ cũ đã đóng, ngân hàng xác định đó là yêu cầu bổ sung cho hồ sơ cũ hay hồ sơ mới theo chính sách. Phải giữ liên kết lịch sử, không xóa kết luận hoặc tạo nhiều yêu cầu thu hồi cho cùng giao dịch.

## 12. Trường hợp giao dịch chưa rõ kết quả

Giao dịch chưa rõ kết quả là tình huống chưa có đủ bằng chứng để xác định lệnh đã hoàn tất, bị từ chối, đang ở ngân hàng trung gian hay đã được trả lại. Đây là tình huống có rủi ro ghi Nợ trùng hoặc hoàn tiền sai.

Các nguyên tắc xử lý:

- Giữ nguyên mã giao dịch gốc và khóa nhận diện của chỉ thị.
- Tra cứu trạng thái tại core banking, hệ thống thanh toán và ngân hàng liên quan.
- Đối chiếu tài khoản nguồn, khoản giữ, bút toán ghi Nợ và khoản phải trả.
- Đối chiếu sao kê Nostro/Vostro và mã tham chiếu của ngân hàng đại lý.
- Không gửi lệnh mới với mã khác chỉ để thử lại.
- Không ghi Có lại khách hàng khi chưa có bằng chứng tiền đã quay về hoặc quyết định ứng trước được phê duyệt.
- Không ghi Nợ tài khoản người thụ hưởng để thu hồi nếu chưa có căn cứ và quyền.
- Cập nhật khách hàng về trạng thái đang tra soát và thời điểm thông báo tiếp theo.

Nếu hệ thống đã ghi Nợ khách hàng nhưng chưa xác định được ngân hàng đại lý đã ghi Nợ Nostro hay chưa, khoản phải trả thanh toán cần được theo dõi theo trạng thái. Nếu Nostro đã bị ghi Nợ nhưng ngân hàng hưởng chưa xác nhận, ngân hàng gửi cần tra soát chặng tiếp theo. Nếu ngân hàng hưởng xác nhận đã ghi Có nhưng hệ thống ngân hàng gửi chưa nhận thông điệp, không được gửi lệnh thay thế.

## 13. Đối soát cuối ngày và quản lý hồ sơ tồn

Đối soát cuối ngày cần kết nối yêu cầu khách hàng, giao dịch gốc, hồ sơ tra soát, yêu cầu thu hồi, bút toán và trạng thái tiền thực tế.

| Nhóm dữ liệu | Nội dung cần khớp |
|---|---|
| Yêu cầu khách hàng | Mã yêu cầu, người yêu cầu, loại yêu cầu, thời điểm, lý do và xác thực. |
| Giao dịch gốc | Mã giao dịch, số tiền, đồng tiền, tài khoản nguồn/đích, người thụ hưởng và trạng thái. |
| Tra cứu trạng thái | Trạng thái trả cho khách hàng, nguồn xác nhận và thời điểm cập nhật. |
| Hồ sơ tra soát | Mã hồ sơ, câu hỏi, chứng từ, ngân hàng được hỏi, thời hạn và người phụ trách. |
| Yêu cầu hủy/thu hồi | Mã yêu cầu, lý do, thời điểm gửi, bên nhận yêu cầu và phản hồi. |
| Bút toán | Ghi Nợ/Ghi Có, khoản phải trả, khoản chờ, phí, hoàn/đảo và mã tham chiếu. |
| Nostro/Vostro | Số tiền, đồng tiền, ngày giá trị, ghi Nợ/Ghi Có và khoản tiền đã quay về. |
| Kết quả cuối | Đã ghi Có người thụ hưởng, đã thu hồi, đã trả lại, không thể thu hồi hoặc còn chờ. |

Các ngoại lệ thường gặp:

- Khách hàng bị ghi Nợ nhưng không có mã tham chiếu thanh toán: kiểm tra lệnh gửi, khoản phải trả và lỗi tạo thông điệp.
- Ngân hàng đại lý đã ghi Nợ Nostro nhưng ngân hàng hưởng không xác nhận: mở/tiếp tục tra soát chặng tiếp theo.
- Ngân hàng hưởng báo đã ghi Có nhưng người gửi vẫn yêu cầu hoàn: xác định đây là yêu cầu thu hồi sau ghi Có, không phải giao dịch chưa hoàn tất.
- Yêu cầu thu hồi đã gửi nhưng chưa có phản hồi: giữ trạng thái đang chờ, không ghi Có lại khách hàng.
- Tiền đã quay về Nostro nhưng chưa ghi Có lại tài khoản khách hàng: kiểm tra khoản phải trả, phí, tỷ giá và bút toán hoàn.
- Giao dịch gốc và giao dịch trả lại bị ghi nhận hai lần: đối chiếu mã tham chiếu và bút toán để xác định trùng.
- Hồ sơ tra soát đóng nhưng khoản tiền vẫn ở tài khoản chờ: không đóng đối soát tài chính; chuyển đúng bộ phận tiếp tục xử lý.
- Hai hồ sơ cùng một giao dịch: hợp nhất/liên kết theo chính sách, giữ lịch sử và tránh hai lần thu hồi/hoàn tiền.

Hồ sơ tồn phải có tuổi tồn đọng, số tiền/đồng tiền, trạng thái giao dịch, ngân hàng đang giữ việc, hành động cuối, thời hạn tiếp theo, người phụ trách và mức độ ảnh hưởng khách hàng. Không đóng hồ sơ chỉ vì đã gửi yêu cầu ra ngoài.

## 14. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm, sau ngày nghỉ hoặc khi một ngân hàng đại lý gián đoạn, số lượng tra cứu và tra soát có thể tăng nhanh. Ngân hàng cần giữ chính xác trạng thái, số dư và số lượng hồ sơ; không để retry tạo thêm yêu cầu hoặc bút toán.

**Độ trễ tra cứu:** đo riêng thời gian tra cứu trạng thái từ dữ liệu nội bộ và thời gian phải hỏi ngân hàng ngoài. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho tra cứu trạng thái nội bộ ở tải thiết kế. Tra cứu cần phản hồi ngân hàng ngoài có SLA riêng; không giả lập kết quả để đáp ứng tốc độ.

**Thời gian tiếp nhận tra soát:** có thể đặt mục tiêu nội bộ tham khảo xác nhận tiếp nhận và cấp mã hồ sơ trong 1 ngày làm việc hoặc sớm hơn theo kênh; thời hạn điều tra cuối cùng phụ thuộc loại giao dịch và phản hồi các ngân hàng liên quan. Mục tiêu này cần được ngân hàng thống nhất và công bố theo chính sách thực tế.

**Tính đúng số dư:** mở tra soát không tự động ghi Nợ/Ghi Có. Hủy khi mới giữ tiền chỉ giải phóng đúng một khoản giữ; hoàn sau hạch toán phải có bút toán mới liên kết giao dịch gốc. Không ghi Có lại khách hàng khi tiền chưa quay về hoặc chưa có quyết định ứng trước được duyệt.

**Tính đúng số lượng hồ sơ:** cùng mã yêu cầu tra cứu/tra soát/thu hồi được gửi lại nhiều lần phải trả cùng mã hồ sơ và trạng thái. Hai yêu cầu độc lập cho hai giao dịch gốc khác nhau phải có hồ sơ riêng.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi ghi Nợ hoặc gửi yêu cầu thu hồi, tra cứu mã giao dịch và mã hồ sơ trước khi gửi lại. Không tạo yêu cầu thu hồi thứ hai, không gửi lệnh thay thế và không hoàn tiền tùy tiện.

**Đối soát sau tải cao:** báo cáo cần nêu số giao dịch đã ghi Nợ chưa có kết quả, số yêu cầu tra soát đang chờ, yêu cầu thu hồi chưa phản hồi, tiền đã về Nostro chưa phân bổ, khoản chờ chưa ghi Có và khoản hoàn đã ghi Có khách hàng. Mỗi ngoại lệ phải có tuổi tồn, ngân hàng/bộ phận chịu trách nhiệm và hạn xử lý tiếp theo.

## 15. Ví dụ tổng hợp: chuyển tiền chưa rõ kết quả và yêu cầu thu hồi

Khách hàng A chuyển 10.000.000 đồng từ tài khoản thanh toán đến tài khoản B tại ngân hàng khác. Ngân hàng gửi đã ghi Nợ tài khoản A và gửi lệnh thanh toán; ứng dụng bị timeout nên A không biết B đã nhận tiền hay chưa.

1. **Tra cứu trạng thái:** A cung cấp mã giao dịch. Ngân hàng xác thực A, tra cứu và thông báo đã ghi Nợ, đã gửi lệnh, hiện chưa có xác nhận ghi Có từ ngân hàng hưởng. Việc tra cứu không tạo bút toán mới.
2. **Mở tra soát:** vì trạng thái chưa rõ, A yêu cầu tra soát. Ngân hàng mở hồ sơ, liên kết mã giao dịch gốc, đối chiếu sổ phụ A, khoản phải trả và mã tham chiếu thanh toán.
3. **Kiểm tra đại lý:** ngân hàng tra cứu sao kê Nostro và phát hiện ngân hàng đại lý đã ghi Nợ tài khoản Nostro; tiền đã rời ngân hàng gửi. Ngân hàng gửi hỏi ngân hàng hưởng về trạng thái tài khoản B.
4. **Yêu cầu thu hồi:** A thông báo đã nhập sai tài khoản và đề nghị lấy lại tiền. Ngân hàng gửi lập yêu cầu thu hồi, gửi qua tuyến với lý do và mã tham chiếu giao dịch gốc.
5. **Chờ phản hồi:** ngân hàng hưởng xác nhận đã ghi Có tài khoản B và đang liên hệ người thụ hưởng để xin trả lại. Ngân hàng gửi cập nhật trạng thái cho A; chưa ghi Có lại A vì tiền chưa quay về.
6. **Tiền được trả lại:** người thụ hưởng đồng ý, ngân hàng hưởng tạo giao dịch trả lại. Tiền quay về qua ngân hàng đại lý và được ghi Có vào Nostro của ngân hàng gửi.
7. **Hoàn khách hàng:** ngân hàng đối chiếu số tiền thực nhận, phí trung gian và điều khoản. Sau khi xác định số tiền phải trả lại, ngân hàng ghi Có tài khoản A bằng bút toán hoàn có liên kết giao dịch gốc.
8. **Đóng hồ sơ:** ngân hàng gửi thông báo số tiền hoàn, phí/chênh lệch nếu có căn cứ, ngày giá trị và kết quả tra soát. Hồ sơ chỉ đóng khi khoản tiền và bút toán đã khớp.

Nếu ngân hàng hưởng xác nhận B chưa được ghi Có và lệnh bị từ chối, quy trình trả lại có thể không cần sự đồng ý của B; tuy vậy ngân hàng gửi vẫn phải chờ tiền quay về và đối chiếu trước khi ghi Có lại A. Nếu B đã nhận và không đồng ý trả lại, yêu cầu thu hồi có thể không thành công; ngân hàng cần thông báo kết quả và hướng xử lý tiếp theo theo quy định.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| INV-RET-01 | Khách hàng tra cứu một giao dịch đã ghi Nợ nhưng đang chờ thanh toán. | Trả đúng trạng thái, thời điểm và mã tham chiếu; không tạo bút toán hoặc thay đổi số dư. |
| INV-RET-02 | Khách hàng tra cứu giao dịch đã ghi Có người thụ hưởng. | Chỉ hiển thị đã ghi Có khi có bằng chứng từ ngân hàng hưởng/sổ phụ; không nhầm với đã gửi thông điệp. |
| INV-RET-03 | Khách hàng yêu cầu tra soát do không nhận được tiền. | Mở hồ sơ có mã riêng, liên kết giao dịch gốc, câu hỏi, chứng từ, thời hạn và người phụ trách. |
| INV-RET-04 | Mở hồ sơ tra soát cho giao dịch đang xử lý. | Không tự động ghi Nợ/Ghi Có, thu phí hoặc giải phóng khoản giữ chỉ vì hồ sơ được mở. |
| INV-RET-05 | Khách hàng yêu cầu hủy trước khi giao dịch được hạch toán. | Hủy theo quy tắc; không tạo bút toán ghi Có nếu chưa từng ghi Nợ; giải phóng khoản giữ đúng một lần. |
| INV-RET-06 | Giao dịch đã ghi Nợ nhưng chưa gửi thanh toán và được hủy hợp lệ. | Đảo/hoàn khoản phải trả và ghi Có lại tài khoản nguồn một lần, có tham chiếu giao dịch gốc. |
| INV-RET-07 | Giao dịch đã gửi qua ngân hàng đại lý, khách hàng yêu cầu thu hồi. | Gửi yêu cầu thu hồi qua tuyến; trạng thái thể hiện đang chờ, không tự ghi Có lại khách hàng. |
| INV-RET-08 | Ngân hàng hưởng đã ghi Có người thụ hưởng. | Xử lý thu hồi theo quy tắc tuyến và căn cứ/chấp thuận cần thiết; không tự ghi Nợ tài khoản người nhận. |
| INV-RET-09 | Ngân hàng hưởng từ chối và trả lại tiền. | Đối chiếu tiền thực tế quay về, phí và tỷ giá; chỉ ghi Có lại khách hàng khi đủ căn cứ. |
| INV-RET-10 | Tiền trả lại về Nostro nhưng chưa phân bổ cho khách hàng. | Theo dõi khoản phải trả/chờ phân bổ; không đóng hồ sơ tài chính hoặc bỏ sót khoản hoàn. |
| INV-RET-11 | Hoàn trả bằng đồng tiền khác hoặc có chênh lệch tỷ giá. | Xác định tỷ giá, bên chịu chênh lệch, phí và số tiền ròng theo hợp đồng; chứng từ/bút toán tách rõ. |
| INV-RET-12 | Giao dịch bị ghi Nợ hai lần do gửi lại cùng lệnh. | Đối chiếu mã yêu cầu/mã giao dịch; xác định bút toán trùng và hoàn/điều chỉnh có tham chiếu. |
| INV-RET-13 | Hai giao dịch độc lập cùng tài khoản, người nhận và số tiền. | Xử lý/tra soát riêng theo từng mã giao dịch; không tự gộp thành retry. |
| INV-RET-14 | Cùng yêu cầu tra cứu/tra soát/thu hồi được gửi lại do timeout. | Trả cùng mã hồ sơ/trạng thái; không tạo hồ sơ, yêu cầu thu hồi hoặc bút toán trùng. |
| INV-RET-15 | Khách hàng yêu cầu thu hồi do nhập sai người thụ hưởng. | Xác định trạng thái ghi Có; gửi yêu cầu theo quy tắc và thông báo khả năng không thu hồi được. |
| INV-RET-16 | Ngân hàng phát hiện lỗi xử lý so với chỉ thị khách hàng. | Mở tra soát nội bộ, xác định trách nhiệm và điều chỉnh theo thẩm quyền; không quy lỗi mặc định cho khách hàng. |
| INV-RET-17 | Tra soát cần phản hồi từ ngân hàng đại lý/ngân hàng hưởng. | Lưu thời điểm gửi, nội dung, thời hạn, phản hồi và ngân hàng chịu trách nhiệm tiếp theo. |
| INV-RET-18 | Giao dịch chưa rõ kết quả vào cuối ngày. | Có tuổi tồn, số tiền/đồng tiền, trạng thái Nostro, khoản giữ/bút toán, người phụ trách và hạn xử lý; không tự hoàn tiền. |
| INV-RET-19 | Tra cứu trạng thái ở tải thiết kế. | Đạt p95/p99 nội bộ đã thống nhất; thời gian hỏi ngân hàng ngoài được đo và thông báo riêng. |
| INV-RET-20 | Đối soát cuối ngày hồ sơ tra soát và hoàn trả. | Mã hồ sơ, giao dịch gốc, yêu cầu thu hồi, tiền quay về, phí, bút toán và số dư khách hàng khớp; ngoại lệ có chủ sở hữu. |

Khi nghiệm thu, cần kiểm tra riêng tra cứu, tra soát, hủy trước hạch toán, thu hồi sau khi gửi, trả lại sau khi ghi Có, hoàn tiền thực tế và trường hợp không thu hồi được. Một hồ sơ được đánh dấu “đã xử lý” chưa đủ nếu tiền chưa quay về hoặc số dư khách hàng chưa được cập nhật đúng.

## 17. Thuật ngữ nghiệp vụ

- **Tra cứu trạng thái:** truy vấn thông tin hiện có của giao dịch, thường không làm thay đổi số dư hoặc bút toán.
- **Tra soát:** quy trình điều tra chính thức để xác minh sai lệch hoặc kết quả giao dịch chưa rõ.
- **Hủy lệnh:** dừng giao dịch trước khi hoàn tất theo quy tắc của ngân hàng/tuyến thanh toán.
- **Thu hồi (recall):** yêu cầu các ngân hàng liên quan thu hồi khoản thanh toán đã gửi; không bảo đảm thành công.
- **Trả lại (return):** giao dịch tiền được chuyển ngược về ngân hàng gửi theo quy tắc và căn cứ phù hợp.
- **Hoàn tiền:** ghi nhận khoản tiền trả lại cho khách hàng bằng bút toán/giao dịch có căn cứ.
- **Giao dịch gốc:** lệnh chuyển tiền ban đầu mà tra soát, thu hồi hoặc hoàn trả tham chiếu đến.
- **Mã hồ sơ tra soát:** mã định danh vụ việc điều tra, tách biệt mã giao dịch tài chính.
- **Mã tham chiếu thanh toán:** mã dùng để tra cứu giữa ngân hàng gửi, ngân hàng đại lý và ngân hàng hưởng.
- **Nostro/Vostro:** tài khoản đại lý giữa các ngân hàng, dùng để theo dõi tiền và nghĩa vụ thanh toán.
- **Khoản phải trả/chờ xử lý:** khoản tiền đã ghi nhận nhưng chưa thể phân bổ/hoàn tất cho người thụ hưởng hoặc khách hàng.
- **Giao dịch chưa rõ kết quả:** giao dịch chưa có đủ bằng chứng để kết luận đã hoàn tất, thất bại hay đang ở chặng nào.

Thời hạn, phí, quyền thu hồi, căn cứ ghi Nợ lại tài khoản người nhận và cách xử lý chênh lệch phải theo hợp đồng, quy định pháp luật, quy tắc hệ thống thanh toán và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là tra cứu để biết trạng thái, tra soát để xác minh bằng chứng, và chỉ hủy/thu hồi/hoàn trả khi có căn cứ; mọi thay đổi số dư phải gắn với bút toán hợp lệ, có thể truy vết và đối soát đến khi tiền thực sự được xử lý xong.
