# Ngày giao dịch, ngày ghi sổ và ngày giá trị

Trong nghiệp vụ ngân hàng, một khoản tiền có thể được khách hàng yêu cầu vào một ngày, được ghi nhận vào sổ kế toán vào ngày khác và bắt đầu được tính lãi từ một ngày thứ ba. Ba mốc này trả lời ba câu hỏi khác nhau: giao dịch được ngân hàng ghi nhận khi nào, số dư kế toán thay đổi khi nào và quyền lợi hoặc nghĩa vụ tính theo thời gian bắt đầu từ khi nào.

Phân biệt đúng ba ngày giúp ngân hàng giải thích số dư, tiền lãi, phí, hạn mức và trạng thái chuyển tiền. Nếu gộp chúng thành một ngày duy nhất, sao kê có thể khó đối chiếu, tiền lãi có thể tính sai và một giao dịch gửi lại có thể bị trừ tiền hai lần.

## 1. Ý nghĩa của ba mốc ngày

| Mốc ngày | Câu hỏi nghiệp vụ | Tác động chính |
|---|---|---|
| **Ngày giao dịch** | Giao dịch được ngân hàng ghi nhận là phát sinh vào ngày nào? | Phân loại giao dịch theo ngày nghiệp vụ, tra cứu lịch sử và xác định ngày khách hàng nhìn thấy giao dịch phát sinh. |
| **Ngày ghi sổ** | Bút toán đã được hạch toán vào sổ tài khoản vào ngày nào? | Là ngày làm thay đổi số dư sổ cái của tài khoản và được dùng để lập số dư đầu/cuối ngày theo sổ. |
| **Ngày giá trị** | Khoản tiền bắt đầu có hiệu lực kinh tế hoặc được tính lãi từ ngày nào? | Là căn cứ tính lãi tiền gửi, lãi vay, lãi thấu chi hoặc xác định hiệu lực thanh toán theo quy tắc sản phẩm. |

### Ngày giao dịch

Ngày giao dịch là ngày nghiệp vụ gắn với thời điểm ngân hàng ghi nhận giao dịch đã phát sinh. Với giao dịch tại quầy hoặc giao dịch trực tuyến được xử lý ngay, ngày này thường trùng ngày khách hàng thực hiện giao dịch. Với lệnh chuyển tiền được nhận trước giờ chốt nhưng chỉ được thực hiện vào ngày làm việc kế tiếp, ngày giao dịch hiển thị có thể phụ thuộc quy tắc sản phẩm: ngân hàng có thể dùng ngày nhận lệnh hoặc ngày thực hiện lệnh.

Vì vậy, hồ sơ giao dịch cần giữ được các thời điểm có ý nghĩa riêng:

- Thời điểm kênh nhận yêu cầu.
- Thời điểm ngân hàng chấp nhận yêu cầu sau khi kiểm tra điều kiện.
- Thời điểm lệnh được duyệt, nếu cần phê duyệt.
- Thời điểm giao dịch được thực hiện hoặc chuyển sang xử lý thanh toán.

Không nên suy ra ngày giao dịch chỉ từ đồng hồ trên thiết bị của khách hàng. Ngày nghiệp vụ phải theo múi giờ, lịch hoạt động và quy tắc chốt ngày của ngân hàng.

### Ngày ghi sổ

Ngày ghi sổ là ngày các dòng bút toán được ghi nhận vào sổ tài khoản. Khi bút toán ghi nợ hoặc ghi có được hạch toán, số dư sổ của tài khoản thay đổi. Một lệnh mới nhận, đang chờ duyệt hoặc đang chờ thanh toán chưa chắc đã làm thay đổi số dư sổ.

Ngân hàng có thể giữ tiền hoặc đặt trước hạn mức trước khi ghi sổ. Khi đó, số dư khả dụng có thể giảm dù số dư sổ chưa đổi. Hồ sơ và sao kê cần phân biệt rõ:

- **Số dư sổ:** phản ánh các bút toán đã ghi sổ.
- **Số dư khả dụng:** phản ánh số tiền khách hàng có thể sử dụng sau khi tính cả khoản phong tỏa, khoản giữ chỗ và hạn mức được phép sử dụng.

Ngày ghi sổ không được sửa ngược để che đi một sai sót đã phát sinh. Nếu cần điều chỉnh, ngân hàng phải tạo bút toán đảo hoặc bút toán điều chỉnh có liên kết với giao dịch gốc, theo đúng quyền phê duyệt và dấu vết kiểm toán.

### Ngày giá trị

Ngày giá trị là ngày khoản tiền bắt đầu được tính vào quyền lợi hoặc nghĩa vụ tài chính theo quy tắc của sản phẩm. Với tiền gửi, ngày giá trị thường liên quan đến thời điểm bắt đầu tính lãi. Với khoản vay hoặc thấu chi, ngày giá trị có thể quyết định thời gian tính lãi trên dư nợ. Với thanh toán liên ngân hàng, ngày giá trị còn có thể gắn với ngày hiệu lực thanh toán theo quy tắc của hệ thống thanh toán và thỏa thuận giữa các ngân hàng.

Ngày giá trị có thể trùng hoặc khác ngày ghi sổ. Ví dụ, một khoản tiền được ghi sổ vào thứ Ba nhưng có ngày giá trị là thứ Hai theo điều khoản sản phẩm và quy trình được phép. Số dư sổ chỉ tăng vào thứ Ba; việc tính lãi có thể phải tính từ thứ Hai. Việc lùi ngày giá trị phải có căn cứ nghiệp vụ, thẩm quyền và dấu vết kiểm tra, không phải cách tùy ý sửa ngày để làm đẹp số dư.

## 2. Ngày lịch, ngày làm việc và giờ chốt giao dịch

Ngày lịch thay đổi lúc nửa đêm theo múi giờ. Ngày làm việc ngân hàng được xác định theo lịch hoạt động, ngày nghỉ, ngày lễ và quy tắc vận hành của từng sản phẩm hoặc loại thanh toán. Hai khái niệm này không phải lúc nào cũng trùng nhau.

Ngân hàng thường quy định giờ chốt giao dịch (cut-off). Trước giờ chốt, một lệnh đủ điều kiện có thể được xử lý trong ngày. Sau giờ chốt, lệnh có thể được xếp sang ngày làm việc kế tiếp. Cách xác định ngày giao dịch, ngày ghi sổ và ngày giá trị sau giờ chốt phải được nêu rõ cho từng loại giao dịch, kênh và đồng tiền.

Ví dụ, khách hàng gửi lệnh chuyển tiền lúc 17:20 ngày thứ Sáu, trong khi giờ chốt của loại chuyển tiền đó là 17:00. Ngân hàng vẫn có thể ghi nhận thời điểm nhận lệnh là 17:20 thứ Sáu, nhưng chỉ thực hiện lệnh vào thứ Hai nếu thứ Hai là ngày làm việc. Nếu quy tắc sản phẩm lấy ngày thực hiện làm ngày giao dịch, ngày giao dịch và ngày ghi sổ sẽ là thứ Hai; nếu lấy ngày ngân hàng nhận lệnh làm ngày giao dịch, ngày giao dịch vẫn là thứ Sáu. Trong cả hai trường hợp, hồ sơ phải giữ thời điểm nhận lệnh và ngày thực hiện để giải thích được vì sao khách hàng gửi lệnh thứ Sáu nhưng tiền chỉ được chuyển vào thứ Hai.

Các quy tắc cần được xác định riêng cho:

- Giao dịch tại quầy, ATM, ngân hàng số, lệnh theo lô và lệnh do hệ thống nội bộ khởi tạo.
- Ngày nghỉ, ngày lễ và ngày làm việc bù.
- Chuyển tiền nội bộ, chuyển tiền liên ngân hàng và chuyển tiền quốc tế.
- Đồng tiền có lịch thanh toán hoặc múi giờ khác với giờ địa phương.
- Lệnh định kỳ, lệnh hẹn ngày và lệnh được ngân hàng tiếp nhận sau giờ chốt.

Đối với giao dịch tại Việt Nam, thời điểm hiển thị cho khách hàng thường theo giờ Việt Nam (UTC+7). Nếu giao dịch đi qua hệ thống có múi giờ khác, ngân hàng vẫn cần lưu được thời điểm chuẩn và múi giờ áp dụng để đối chiếu chính xác. Không được để thời gian trên thiết bị khách hàng quyết định ngày hạch toán.

## 3. Ba ngày tác động đến số dư và bút toán như thế nào?

Số dư sổ thay đổi theo các bút toán đã ghi sổ, không thay đổi chỉ vì lệnh đã được tạo. Với một tài khoản tiền gửi thanh toán, quan hệ cơ bản là:

**Số dư sổ cuối ngày = Số dư sổ đầu ngày + Tổng ghi có đã ghi sổ − Tổng ghi nợ đã ghi sổ.**

Số dư khả dụng còn phải tính các khoản giữ chỗ, phong tỏa, hạn mức thấu chi và các hạn chế sử dụng khác theo hợp đồng.

Ví dụ, khách hàng chuyển 5.000.000 đồng từ tài khoản A sang tài khoản B trong cùng ngân hàng. Khi giao dịch được ghi sổ thành công, sổ kế toán cần phản ánh khoản ghi nợ ở A và khoản ghi có ở B, mỗi dòng bút toán đều liên kết với cùng giao dịch nghiệp vụ.

| Tài khoản | Loại bút toán | Số tiền | Ngày ghi sổ minh họa | Ý nghĩa |
|---|---|---:|---|---|
| A | Ghi nợ | 5.000.000 đồng | 15/12 | Giảm số dư sổ tài khoản nguồn. |
| B | Ghi có | 5.000.000 đồng | 15/12 | Tăng số dư sổ tài khoản nhận. |

Nếu ngân hàng giữ tiền ở tài khoản A ngay khi nhận lệnh, số dư khả dụng của A có thể giảm trước ngày ghi sổ. Khoản giữ chỗ phải được giải phóng khi lệnh bị từ chối hoặc được chuyển thành bút toán ghi nợ khi lệnh được thực hiện. Không được vừa giữ chỗ vừa trừ thêm một lần mà không giải phóng khoản giữ chỗ tương ứng.

Ngày giá trị có thể ảnh hưởng đến phép tính lãi mà không làm thay đổi ngày bút toán. Chẳng hạn, khoản tiền gửi được ghi có vào ngày 16/12 nhưng có ngày giá trị 15/12 theo điều khoản đã được phê duyệt. Số dư sổ tăng ngày 16/12; phần tính lãi phải áp dụng ngày giá trị 15/12. Khi đối chiếu, ngân hàng cần giải thích được chênh lệch giữa ngày phát sinh trên sao kê, ngày ghi sổ và kỳ tính lãi.

Với chuyển tiền liên ngân hàng, ngày ghi nợ tại ngân hàng gửi và ngày ghi có tại ngân hàng nhận có thể khác nhau do lịch xử lý, giờ chốt hoặc trạng thái thanh toán. Không nên giả định hai tài khoản luôn được ghi sổ cùng ngày. Hồ sơ cần thể hiện rõ giao dịch đang ở giai đoạn nào: ngân hàng đã ghi nợ, đã gửi thông điệp thanh toán, đã nhận xác nhận thanh toán hay ngân hàng nhận đã ghi có.

## 4. Cách xác định ngày trong các nghiệp vụ thường gặp

| Nghiệp vụ | Ngày giao dịch | Ngày ghi sổ | Ngày giá trị và điểm cần kiểm tra |
|---|---|---|---|
| Nộp tiền mặt | Ngày ngân hàng tiếp nhận và xác nhận giao dịch theo quy trình tại quầy. | Ngày bút toán ghi có vào tài khoản. | Theo quy tắc sản phẩm tiền gửi; kiểm tra thời điểm tiền được tính lãi và trường hợp nộp sau giờ phục vụ. |
| Chuyển tiền nội bộ | Theo quy tắc nhận lệnh hoặc thực hiện lệnh đã công bố. | Ngày ghi nợ và ghi có được hạch toán. | Thường theo ngày hiệu lực chuyển tiền, nhưng phải kiểm tra lệnh hẹn ngày, giờ chốt và trạng thái chờ. |
| Chuyển tiền liên ngân hàng | Ngày ngân hàng nhận hoặc thực hiện lệnh theo quy tắc của dịch vụ. | Có thể khác nhau giữa ghi nợ tại ngân hàng gửi và ghi có tại ngân hàng nhận. | Căn cứ ngày thanh toán/hiệu lực theo quy tắc của kênh thanh toán; cần đối chiếu xác nhận từ ngân hàng hoặc hệ thống thanh toán. |
| Tiền lãi tiền gửi | Ngày ghi nhận nghiệp vụ tính hoặc trả lãi. | Ngày bút toán trả lãi được ghi có. | Kỳ tính lãi và ngày giá trị theo hợp đồng tiền gửi; không lấy ngày trả lãi làm mặc định cho toàn bộ kỳ tính lãi. |
| Thu nợ khoản vay | Ngày ngân hàng nhận hoặc xử lý khoản thanh toán. | Ngày các khoản thu được phân bổ và ghi sổ vào lãi, phí, gốc theo thứ tự hợp đồng. | Căn cứ ngày hiệu lực thanh toán và quy tắc tính lãi của hợp đồng; kiểm tra khoản tiền đến sau giờ chốt hoặc ngày nghỉ. |
| Đảo giao dịch/điều chỉnh | Ngày phát sinh nghiệp vụ đảo hoặc điều chỉnh. | Ngày bút toán đảo/điều chỉnh được ghi sổ. | Theo chính sách điều chỉnh và quy định sản phẩm; phải liên kết giao dịch gốc và nêu rõ tác động đến lãi. |

Đối với khoản vay, ngày ghi sổ khoản thu không tự động chứng minh toàn bộ số tiền đã được phân bổ vào dư nợ gốc. Một khoản thanh toán có thể được phân bổ lần lượt vào phí, lãi quá hạn, lãi trong hạn và gốc theo hợp đồng. Vì vậy, khi khách hàng hỏi vì sao dư nợ chưa giảm đủ, cần xem cả ngày ghi sổ, ngày giá trị và chi tiết phân bổ.

Đối với tiền gửi có kỳ hạn, cần phân biệt ngày mở khoản tiền gửi, ngày bắt đầu tính lãi, ngày đáo hạn và ngày thực trả khi tất toán. Nếu khách hàng gửi tiền vào ngày nghỉ hoặc sau giờ chốt, ngày bắt đầu tính lãi phải theo điều khoản sản phẩm đã áp dụng tại thời điểm giao dịch.

## 5. Ví dụ xử lý các trường hợp ngày khác nhau

### Lệnh được nhận sau giờ chốt

Giả sử giờ chốt chuyển tiền liên ngân hàng là 17:00 ngày làm việc. Khách hàng gửi lệnh lúc 17:20 thứ Sáu. Ngân hàng ghi nhận thời điểm nhận lệnh là 17:20 thứ Sáu và xếp lệnh sang thứ Hai để xử lý.

Nếu quy tắc của dịch vụ xác định ngày giao dịch theo ngày thực hiện, hồ sơ có thể thể hiện:

| Trường thông tin | Giá trị minh họa |
|---|---|
| Thời điểm nhận lệnh | Thứ Sáu, 17:20 |
| Ngày giao dịch | Thứ Hai |
| Ngày ghi sổ | Thứ Hai, khi bút toán được hạch toán |
| Ngày giá trị | Theo ngày hiệu lực thanh toán; giả sử là thứ Hai |

Nếu quy tắc sản phẩm xác định ngày giao dịch theo ngày nhận lệnh, ngày giao dịch có thể là thứ Sáu. Điều không được thay đổi là thời điểm nhận lệnh phải được lưu lại và khách hàng phải được thông tin rõ về ngày dự kiến thực hiện. Không được âm thầm đổi ngày nhận lệnh thành thứ Hai.

### Ngày giá trị sớm hơn ngày ghi sổ

Một khoản tiền được ngân hàng ghi có vào thứ Ba, nhưng sau khi kiểm tra chứng từ và thẩm quyền, ngân hàng xác định ngày giá trị hợp lệ là thứ Hai. Bút toán ghi có vẫn mang ngày ghi sổ thứ Ba. Khi tính lãi, ngân hàng áp dụng ngày giá trị thứ Hai nếu hợp đồng và chính sách cho phép.

Hồ sơ cần ghi được lý do điều chỉnh ngày giá trị, người hoặc cấp phê duyệt, tài liệu làm căn cứ, số tiền bị ảnh hưởng và phần lãi chênh lệch. Khi khách hàng tra cứu, ngân hàng phải giải thích được vì sao ngày tiền vào sổ là thứ Ba nhưng ngày bắt đầu tính lãi là thứ Hai.

### Lệnh hẹn ngày

Khách hàng tạo lệnh chuyển tiền hôm nay và chọn ngày thực hiện trong tương lai. Ngày tạo yêu cầu, ngày ngân hàng chấp nhận lệnh, ngày giao dịch và ngày ghi sổ có thể khác nhau. Ngân hàng cần quy định rõ tiền được giữ ngay khi nhận lệnh hay chỉ kiểm tra số dư vào ngày thực hiện; hạn mức được giữ trong thời gian chờ hay chỉ bị sử dụng khi lệnh được thực hiện.

Nếu lệnh bị hủy trước ngày thực hiện, ngân hàng phải giải phóng khoản giữ chỗ (nếu có), ghi nhận người yêu cầu và thời điểm hủy, đồng thời không tạo bút toán ghi nợ như thể giao dịch đã hoàn tất.

## 6. Phân biệt gửi lại một lệnh và hai lệnh chuyển tiền hợp lệ

Đây là điểm kiểm soát quan trọng khi khách hàng bấm gửi lại do màn hình chậm hoặc không nhận được phản hồi. Hai yêu cầu có cùng tài khoản nguồn, người thụ hưởng và số tiền chưa đủ căn cứ để kết luận chúng là một giao dịch.

| Tiêu chí | Gửi lại cùng một lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Ý định nghiệp vụ | Khách hàng đang hỏi lại kết quả hoặc gửi lại yêu cầu đã tạo. | Khách hàng thực sự yêu cầu chuyển tiền hai lần. |
| Mã lệnh/khóa chống lặp | Dùng lại cùng mã yêu cầu hoặc khóa chống lặp của lệnh ban đầu. | Mỗi lệnh có mã yêu cầu và khóa chống lặp riêng. |
| Xử lý khi nhận lần nữa | Trả lại trạng thái/kết quả của giao dịch gốc; không tạo thêm bút toán ghi nợ. | Xử lý độc lập từng lệnh, kiểm tra phê duyệt, hạn mức và số dư cho từng lệnh. |
| Bút toán | Một giao dịch chỉ được ghi nợ một lần. | Mỗi giao dịch được ghi nợ tối đa một lần; nếu cả hai hợp lệ thì có hai khoản ghi nợ riêng. |

Ví dụ, khách hàng có 3.000.000 đồng và gửi một lệnh chuyển 1.000.000 đồng. Ứng dụng không nhận được phản hồi nên gửi lại đúng lệnh với cùng mã yêu cầu. Ngân hàng phải tra cứu giao dịch đã có và trả về trạng thái của giao dịch đó. Số dư chỉ giảm 1.000.000 đồng một lần.

Nếu khách hàng chủ động tạo hai lệnh riêng, mỗi lệnh chuyển 1.000.000 đồng và có mã yêu cầu riêng, ngân hàng phải xem đó là hai ý định độc lập. Nếu cả hai được phê duyệt và tài khoản đủ tiền, hai lệnh có thể cùng được thực hiện, tổng số tiền ghi nợ là 2.000.000 đồng. Nếu chỉ đủ tiền cho một lệnh, lệnh còn lại phải bị từ chối hoặc chờ theo đúng quy tắc sản phẩm; không được tự gộp hai lệnh thành một.

Quy tắc kiểm soát:

- Một lần gửi lại phải giữ nguyên mã lệnh hoặc khóa chống lặp. Cùng khóa nhưng nội dung lệnh khác nhau phải bị từ chối hoặc đưa vào xử lý xung đột, không được coi là lệnh mới.
- Hai lệnh thực sự độc lập phải có mã lệnh riêng và được kiểm tra số dư, hạn mức, quyền phê duyệt riêng.
- Không dùng riêng tổ hợp số tiền, tài khoản nguồn, người thụ hưởng và khoảng thời gian gần nhau để tự động kết luận hai lệnh là trùng. Khách hàng có thể hợp lệ khi chuyển cùng số tiền cho cùng người thụ hưởng nhiều lần.
- Mỗi giao dịch phải liên kết rõ với bút toán ghi nợ của nó. Một giao dịch không được tạo hai bút toán ghi nợ do gửi lại, xử lý đồng thời hoặc chạy lại tác vụ.
- Khi hai lệnh riêng được xử lý gần như đồng thời, ngân hàng phải kiểm soát số dư và hạn mức trên tổng các lệnh đã giữ hoặc đã ghi nợ, tránh cả hai cùng vượt quá số tiền được phép sử dụng.

## 7. Tải cao, độ trễ và giao dịch chưa rõ kết quả

Trong giờ cao điểm, ngân hàng có thể nhận nhiều lệnh cùng lúc, đặc biệt vào cuối ngày, ngày trả lương, ngày đáo hạn hoặc thời điểm thanh toán theo lô. Yêu cầu nghiệp vụ cần mô tả riêng độ trễ phản hồi, độ trễ hoàn tất ghi sổ và độ trễ cập nhật trạng thái. Một phản hồi nhanh cho biết ngân hàng đã nhận lệnh không đồng nghĩa giao dịch đã được ghi sổ hoặc thanh toán thành công.

Các chỉ tiêu cần thống nhất theo từng kênh và loại giao dịch:

- Thời gian phản hồi khi ngân hàng tiếp nhận lệnh.
- Thời gian trả kết quả cuối cùng đối với giao dịch xử lý đồng bộ.
- Thời gian tối đa từ lúc chấp nhận lệnh đến lúc ghi sổ hoặc chuyển sang trạng thái chờ có lý do rõ ràng.
- Tỷ lệ giao dịch hoàn tất trong ngưỡng độ trễ ở tải bình thường và tải cao; nên theo dõi cả phân vị p95, p99 thay vì chỉ dùng thời gian trung bình.
- Độ trễ cập nhật trạng thái trên ứng dụng, sao kê và màn hình tra soát.

Ngưỡng cụ thể phải được chốt theo cam kết dịch vụ của từng kênh. Ví dụ minh họa để thảo luận: 95% yêu cầu nhận được phản hồi tiếp nhận trong 2 giây; 99% giao dịch xử lý đồng bộ có kết quả trong 5 giây; giao dịch phải xử lý bất đồng bộ được trả trạng thái đang xử lý ngay và cập nhật kết quả trong thời hạn đã công bố. Các con số này không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, tính đúng của số dư quan trọng ngang với độ trễ:

- Không ghi nợ hai lần cho cùng một lệnh, kể cả khi kênh gửi lại hoặc nhiều tiến trình cùng xử lý.
- Không cho phép các lệnh đồng thời sử dụng vượt số dư khả dụng hoặc hạn mức còn lại.
- Nếu ngân hàng đã giữ tiền, phải thể hiện rõ khoản giữ chỗ và bảo đảm khoản này chỉ được chuyển thành bút toán ghi nợ một lần hoặc được giải phóng khi lệnh không thành công.
- Bút toán ghi nợ, ghi có, phí và các khoản liên quan phải cân đối theo từng giao dịch và từng đồng tiền.
- Trạng thái trên kênh giao dịch phải khớp với trạng thái sổ và kết quả thanh toán; không thông báo thành công chỉ vì đã nhận yêu cầu.

### Khi kết quả bị treo hoặc không rõ

Một tình huống thường gặp là ngân hàng đã gửi lệnh sang hệ thống thanh toán hoặc đã ghi sổ, nhưng phản hồi bị mất do quá tải hoặc gián đoạn kết nối. Kênh giao dịch nhìn thấy timeout, trong khi giao dịch có thể đã thành công. Nếu tạo một lệnh mới ngay lập tức, khách hàng có nguy cơ bị trừ tiền lần thứ hai.

Quy trình xử lý cần dựa trên mã lệnh gốc:

1. Giữ trạng thái **đang xử lý/chưa rõ kết quả** khi chưa có bằng chứng xác nhận thành công hoặc thất bại. Không tự đổi timeout thành thất bại.
2. Tra cứu trạng thái bằng mã giao dịch hoặc khóa chống lặp ban đầu. Nếu khách hàng gửi lại cùng yêu cầu, trả trạng thái hiện có và tiếp tục tra cứu lệnh đó.
3. Đối chiếu hồ sơ giao dịch với bút toán tài khoản nguồn, bút toán tài khoản nhận, thông điệp gửi đi, xác nhận từ hệ thống thanh toán và báo cáo đối soát của đối tác.
4. Nếu đã ghi nợ nhưng chưa có xác nhận thanh toán, giữ hồ sơ ở trạng thái chờ tra soát theo quy định. Không tạo thêm lệnh ghi nợ và không kết luận đã chuyển thành công cho người nhận.
5. Khi có bằng chứng giao dịch thất bại hoặc bị trả lại, thực hiện giải phóng khoản giữ chỗ hoặc bút toán hoàn/đảo theo đúng quy tắc. Nếu thanh toán đã hoàn tất, cập nhật trạng thái cuối cùng và lưu bằng chứng xác nhận.
6. Các trường hợp chưa rõ trước thời điểm khóa sổ cuối ngày phải được đưa vào danh sách ngoại lệ có người/bộ phận phụ trách, thời hạn xử lý và số tiền liên quan. Không xóa hoặc bỏ qua chỉ vì đã sang ngày làm việc mới.

Đối soát cần dùng mã tham chiếu duy nhất và các thuộc tính hỗ trợ như tài khoản, số tiền, đồng tiền, ngày giao dịch, ngày giá trị và đối tác. Chỉ so khớp theo số tiền và ngày là không đủ vì nhiều giao dịch hợp lệ có thể có cùng số tiền. Nếu một phía đã ghi sổ còn phía kia chưa có kết quả, hồ sơ phải chỉ ra rõ khoản đang nằm ở tài khoản trung gian/đang chờ thanh toán hay đang cần điều tra, theo mô hình hạch toán của ngân hàng.

## 8. Hồ sơ cần có để giải thích và đối chiếu

Để giải thích chênh lệch giữa ba mốc ngày, mỗi giao dịch nên tra cứu được tối thiểu:

| Nhóm hồ sơ | Thông tin cần tra cứu |
|---|---|
| Lệnh/giao dịch | Mã giao dịch, mã lệnh, kênh nhận, tài khoản nguồn/đích, số tiền, đồng tiền, người thụ hưởng, thời điểm nhận, thời điểm chấp nhận, thời điểm thực hiện, ngày giao dịch và trạng thái. |
| Ngày nghiệp vụ | Ngày làm việc ngân hàng áp dụng, giờ chốt, múi giờ, ngày ghi sổ, ngày giá trị và lý do nếu ngày giá trị được điều chỉnh. |
| Bút toán | Mã bút toán, tài khoản, ghi nợ/ghi có, số tiền, ngày ghi sổ, ngày giá trị, mã giao dịch liên kết và mã bút toán đảo nếu có. |
| Số dư và hạn mức | Số dư sổ trước/sau, số dư khả dụng trước/sau, khoản giữ chỗ, hạn mức trước/sau và kết quả kiểm tra đủ tiền. |
| Phê duyệt | Người/cấp phê duyệt, thời điểm, hạn mức phê duyệt, kết quả kiểm soát và lý do ngoại lệ. |
| Thanh toán/đối soát | Mã tham chiếu bên ngoài, thời điểm gửi/nhận, xác nhận thanh toán, báo cáo đối soát, kết quả tra soát và bằng chứng hoàn/đảo. |

Khi điều chỉnh ngày hoặc số tiền, phải giữ được giá trị ban đầu, giá trị sau điều chỉnh, lý do, người thực hiện, người phê duyệt và liên kết tới bút toán liên quan. Nhờ đó, nhân viên vận hành có thể dựng lại diễn biến giao dịch theo đúng thứ tự thời gian và giải thích chênh lệch giữa sao kê, số dư và tiền lãi.

## 9. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Giao dịch trước giờ chốt | Lệnh hợp lệ được ngân hàng nhận trước giờ chốt của ngày làm việc. | Ngày giao dịch, ngày ghi sổ và ngày giá trị được xác định theo quy tắc sản phẩm; thời điểm nhận lệnh được lưu và số dư chỉ thay đổi khi có bút toán hoặc khoản giữ chỗ hợp lệ. |
| Giao dịch sau giờ chốt/ngày nghỉ | Lệnh được nhận sau giờ chốt hoặc trong ngày không làm việc. | Lệnh được xếp lịch hoặc từ chối theo quy tắc đã công bố; ngày dự kiến thực hiện, ngày ghi sổ và ngày giá trị được giải thích rõ. Không dùng thời gian thiết bị khách hàng để tự quyết định ngày nghiệp vụ. |
| Ngày giá trị khác ngày ghi sổ | Giao dịch được phê duyệt có ngày giá trị khác ngày ghi sổ. | Số dư sổ thay đổi đúng ngày ghi sổ; lãi được tính theo ngày giá trị và điều khoản sản phẩm; lý do và phê duyệt điều chỉnh được lưu. |
| Gửi lại cùng một lệnh | Kênh gửi lại cùng mã lệnh/khóa chống lặp sau timeout. | Ngân hàng trả trạng thái của giao dịch gốc; không sinh giao dịch nghiệp vụ hoặc bút toán ghi nợ thứ hai. |
| Hai lệnh độc lập cùng số tiền | Khách hàng tạo hai lệnh có mã riêng, cùng tài khoản nguồn, người thụ hưởng và số tiền. | Hai lệnh được kiểm tra độc lập. Nếu cả hai đủ điều kiện thì mỗi lệnh có một lần ghi nợ; nếu không đủ số dư/hạn mức thì lệnh không đạt điều kiện bị xử lý theo quy tắc. |
| Hai lệnh đồng thời | Hai lệnh riêng được gửi gần như cùng lúc trên một tài khoản. | Tổng số tiền giữ chỗ/ghi nợ không vượt số dư khả dụng và hạn mức; không có số dư âm trái phép hoặc sử dụng hạn mức hai lần. |
| Timeout sau khi gửi thanh toán | Không nhận được phản hồi cuối cùng từ hệ thống thanh toán. | Giao dịch ở trạng thái chưa rõ/đang tra soát; tra cứu bằng mã gốc và đối soát với bút toán cùng xác nhận bên ngoài; không tạo lệnh mới để thay thế khi chưa xác định kết quả. |
| Khóa sổ cuối ngày | Còn giao dịch đang xử lý hoặc chưa rõ kết quả tại thời điểm khóa sổ. | Giao dịch được đưa vào danh sách ngoại lệ, có số tiền, ngày, trạng thái, đầu mối và thời hạn xử lý; không bị bỏ sót khi chuyển sang ngày làm việc tiếp theo. |
| Đảo hoặc hoàn giao dịch | Giao dịch đã ghi sổ cần được đảo/hoàn theo bằng chứng xử lý. | Có bút toán mới liên kết giao dịch gốc, ngày ghi sổ và ngày giá trị theo chính sách; lịch sử cũ được giữ nguyên và số dư/lãi được điều chỉnh đúng. |

Một bài kiểm tra chỉ được xem là đạt khi đối chiếu đồng thời hồ sơ lệnh, bút toán, số dư sổ, số dư khả dụng, ngày giá trị và trạng thái thanh toán. Chỉ nhìn thấy thông báo trên ứng dụng hoặc một dòng sao kê là chưa đủ để kết luận giao dịch đã hoàn tất.
