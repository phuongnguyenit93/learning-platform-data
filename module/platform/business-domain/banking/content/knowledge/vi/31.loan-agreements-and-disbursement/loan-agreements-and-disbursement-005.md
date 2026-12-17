# Ngày giải ngân, ngày bắt đầu tính lãi và ngày giá trị

Trong một khoản vay, ngày ký hợp đồng, ngày khoản vay có hiệu lực, ngày phê duyệt lệnh giải ngân, ngày ghi sổ, ngày tiền thực sự được cung cấp cho khách hàng và ngày bắt đầu tính lãi có thể khác nhau. Nếu ngân hàng dùng nhầm một mốc ngày cho tất cả các nghiệp vụ, khách hàng có thể bị tính lãi trước khi nhận được tiền, hoặc ngân hàng có thể ghi nhận dư nợ và doanh thu lãi sai kỳ.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Hợp đồng và giải ngân**. Nội dung tập trung vào ngày giải ngân, ngày bắt đầu tính lãi và ngày giá trị; phân biệt các mốc theo hợp đồng và theo dòng tiền; xác định số ngày tính lãi cho từng đợt giải ngân; xử lý ngày nghỉ, chuyển khoản liên ngân hàng, giải ngân trực tiếp cho nhà cung cấp, giải ngân nhiều đợt, thu nợ trước hạn và giao dịch bị trả lại. Bài cũng làm rõ bút toán giải ngân, dự thu lãi, thu lãi/gốc, retry cùng chỉ thị và hai đợt giải ngân độc lập, cùng yêu cầu đối soát khi tải cao. Quy tắc cụ thể phải theo hợp đồng tín dụng, điều khoản sản phẩm, quy định kế toán và lịch thanh toán áp dụng.

## 1. Phân biệt các mốc ngày trong vòng đời giải ngân

Một khoản vay có nhiều mốc thời gian. Các mốc có thể trùng nhau nhưng không được mặc định là một.

| Mốc ngày | Ý nghĩa nghiệp vụ | Tác động chính |
|---|---|---|
| Ngày ký hợp đồng | Các bên ký hợp đồng tín dụng | Xác lập thỏa thuận; chưa nhất thiết phát sinh dư nợ |
| Ngày hiệu lực hợp đồng | Ngày hợp đồng bắt đầu ràng buộc theo điều khoản | Bắt đầu áp dụng quyền/nghĩa vụ và thời hạn cam kết |
| Ngày phê duyệt giải ngân | Cấp có thẩm quyền chấp thuận một yêu cầu rút vốn | Cho phép tiếp tục thực hiện nếu điều kiện khác đạt |
| Ngày hoàn tất điều kiện giải ngân | Các điều kiện trước giải ngân đã được xác nhận | Lệnh đủ điều kiện chuyển sang thực hiện |
| Ngày hạch toán/ghi sổ giải ngân | Ngày hệ thống ghi nhận khoản cho vay và bút toán đối ứng | Dư nợ trên sổ cái tăng theo bút toán |
| Ngày giá trị (value date) | Ngày khoản tiền được coi có hiệu lực tài chính theo quy tắc/hợp đồng | Có thể là căn cứ tính lãi và đối chiếu thanh toán |
| Ngày tiền khả dụng | Ngày người vay hoặc người thụ hưởng thực tế có thể sử dụng tiền | Là bằng chứng quan trọng để xác định ngày khách hàng được hưởng lợi từ khoản giải ngân |
| Ngày settlement | Ngày tiền được quyết toán qua ngân hàng thanh toán/nostro | Xác nhận dòng tiền giữa các tổ chức |
| Ngày bắt đầu tính lãi | Ngày bắt đầu tính lãi theo hợp đồng và điều kiện giải ngân | Xác định ngày đầu tiên của kỳ tính lãi |
| Ngày đáo hạn | Ngày đến hạn trả gốc/lãi hoặc tất toán khoản vay | Xác định nghĩa vụ đến hạn |
| Ngày thu nợ có giá trị | Ngày khoản tiền trả nợ được ghi nhận có hiệu lực | Xác định thời điểm giảm dư nợ và dừng/tính tiếp lãi |

Ví dụ: hợp đồng được ký ngày 02/06; lệnh giải ngân được duyệt ngày 04/06; ngân hàng ghi sổ ngày 05/06; tiền được chuyển đến tài khoản người bán và khả dụng ngày 06/06. Nếu hợp đồng quy định lãi bắt đầu từ ngày tiền được cung cấp cho người vay/người thụ hưởng, ngày bắt đầu tính lãi là 06/06. Không lấy ngày ký hợp đồng hoặc ngày duyệt lệnh làm ngày bắt đầu tính lãi.

### Phân biệt ngày ghi sổ và ngày giá trị

- **Ngày ghi sổ** cho biết bút toán được nhập vào sổ kế toán/ngày xử lý nghiệp vụ.
- **Ngày giá trị** cho biết ngày hiệu lực tài chính được dùng cho số dư, lãi hoặc thanh toán theo quy tắc áp dụng.
- Một giao dịch có thể được ghi sổ hôm nay nhưng mang ngày giá trị khác theo quy định, chẳng hạn điều chỉnh có căn cứ hoặc giao dịch qua ngày nghỉ.
- Không tự backdate ngày giá trị chỉ để làm khớp lịch trả nợ hoặc giảm lãi. Việc điều chỉnh phải có căn cứ, thẩm quyền và dấu vết.

## 2. Điều kiện xác định ngày bắt đầu tính lãi

Ngày bắt đầu tính lãi phải được xác định từ điều khoản hợp đồng và sự kiện giải ngân thực tế. Không phải mọi khoản vay đều bắt đầu tính lãi vào cùng một loại ngày.

### Những căn cứ thường cần xem xét

1. Hợp đồng quy định lãi phát sinh từ ngày giải ngân, ngày giá trị hay ngày tiền được cung cấp.
2. Lệnh giải ngân đã được phê duyệt và đáp ứng đầy đủ điều kiện trước giải ngân chưa?
3. Tiền đã được ghi Có vào tài khoản người vay hay được thanh toán trực tiếp cho nhà cung cấp?
4. Nếu chuyển liên ngân hàng, tiền đã được ngân hàng nhận ghi Có/khả dụng chưa?
5. Ngày giá trị do hệ thống thanh toán hoặc ngân hàng đại lý xác định là ngày nào?
6. Hợp đồng có quy định riêng cho giải ngân từng phần, giải ngân ngoại tệ hoặc giải ngân sau cut-off không?
7. Lãi suất áp dụng từ ngày nào; có ngày điều chỉnh lãi suất hoặc thời gian ưu đãi không?

### Ví dụ ba cấu trúc điều khoản

| Cấu trúc điều khoản | Mốc tính lãi | Điều cần lưu |
|---|---|---|
| Lãi tính từ ngày giải ngân được ghi nhận | Ngày giải ngân theo định nghĩa trong hợp đồng | Định nghĩa rõ sự kiện nào cấu thành giải ngân |
| Lãi tính từ ngày giá trị | Value date được xác định cho khoản giải ngân | Nguồn ngày giá trị, quy tắc ngày nghỉ và điều chỉnh |
| Lãi tính từ ngày tiền khả dụng | Ngày người vay/người thụ hưởng có thể sử dụng tiền | Bằng chứng ghi Có, xác nhận ngân hàng nhận hoặc xác nhận thanh toán |

Ngân hàng phải cấu hình đúng điều khoản đã ký. Không chọn ngày có lợi cho ngân hàng hoặc khách hàng nếu khác với hợp đồng.

### Khoản vay có thời gian ân hạn gốc

Ân hạn gốc chỉ có nghĩa khách hàng chưa phải trả gốc trong khoảng thời gian được thỏa thuận. Lãi có thể vẫn phát sinh từ ngày bắt đầu tính lãi. Nếu hợp đồng miễn lãi hoặc hoãn thu lãi, cần phân biệt:

- Lãi có phát sinh nhưng chưa đến kỳ thu.
- Lãi được miễn theo chương trình.
- Lãi được hoãn thu nhưng vẫn cộng dồn.
- Lãi được vốn hóa vào gốc nếu hợp đồng và quy định cho phép.

Không coi “ân hạn gốc” đồng nghĩa “không tính lãi”.

## 3. Ngày giải ngân khi ngân hàng chuyển tiền vào tài khoản người vay

Với giải ngân vào tài khoản thanh toán của người vay tại chính ngân hàng, ngày tiền khả dụng thường có thể trùng với ngày ghi sổ, nhưng vẫn phải kiểm tra cut-off, trạng thái tài khoản và điều kiện phong tỏa.

### Ví dụ

Hợp đồng cho vay 1.000.000.000 VND. Ngày 15/07, ngân hàng:

- Hoàn tất điều kiện giải ngân lúc 09:00.
- Phê duyệt lệnh lúc 09:15.
- Ghi Nợ tài khoản cho vay và ghi Có tài khoản thanh toán người vay lúc 09:20.
- Tiền khả dụng ngay lúc 09:20.
- Hợp đồng quy định lãi bắt đầu từ ngày giá trị ghi Có.

Trong trường hợp này, ngày giải ngân, ngày ghi sổ, ngày giá trị và ngày bắt đầu tính lãi có thể đều là 15/07. Tuy nhiên, hệ thống vẫn nên lưu riêng các trường để xử lý các giao dịch có mốc khác nhau.

### Nếu tài khoản nhận tiền bị phong tỏa

Nếu khoản giải ngân được ghi Có vào tài khoản nhưng toàn bộ tiền bị phong tỏa theo điều kiện hợp đồng hoặc quyết định hợp lệ, cần xác định khoản vay đã được coi là giải ngân hay chưa. Việc ghi Có kế toán không tự chứng minh khách hàng đã có quyền sử dụng tiền. Điều khoản phải quy định sự kiện giải ngân trong trường hợp tiền bị giữ để bảo đảm hoặc chờ thanh toán.

Không tính lãi chỉ từ ngày ghi sổ nếu điều khoản yêu cầu tiền phải khả dụng; cũng không trì hoãn ghi nhận dư nợ nếu hợp đồng và sự kiện giải ngân đã làm phát sinh nghĩa vụ trả nợ.

## 4. Ngày giải ngân khi ngân hàng trả tiền trực tiếp cho nhà cung cấp

Trong khoản vay mua máy móc, xây dựng hoặc thanh toán hóa đơn, ngân hàng có thể chuyển tiền thẳng cho nhà cung cấp thay vì ghi Có vào tài khoản người vay. Ngày bắt đầu tính lãi cần theo điều khoản về thời điểm ngân hàng thực hiện giải ngân thay mặt người vay.

### Ví dụ

Khách hàng vay 2.000.000.000 VND để mua thiết bị. Ngày 10/08:

- Ngân hàng phê duyệt giải ngân cho nhà cung cấp.
- Lệnh thanh toán được gửi lúc 14:00.
- Ngân hàng chuyển tiền nội bộ và nhà cung cấp nhận khả dụng cùng ngày.
- Hợp đồng quy định lãi bắt đầu từ ngày ngân hàng thanh toán cho nhà cung cấp.

Ngày bắt đầu tính lãi là 10/08 theo giả định này, dù tiền không đi qua tài khoản thanh toán của người vay.

Nếu lệnh chuyển liên ngân hàng được gửi ngày 10/08 nhưng người thụ hưởng chỉ nhận tiền ngày 11/08, ngân hàng phải áp dụng định nghĩa giải ngân trong hợp đồng: ngày ngân hàng đã thanh toán có hiệu lực, ngày giá trị của lệnh hay ngày người thụ hưởng nhận được tiền. Không mặc định ngày gửi điện là ngày người vay đã được cung cấp tiền.

### Hồ sơ chứng minh giải ngân trực tiếp

- Hợp đồng tín dụng và mục đích sử dụng vốn.
- Đề nghị giải ngân của người vay.
- Hóa đơn/hợp đồng mua bán/biên bản nghiệm thu theo yêu cầu.
- Thông tin tài khoản và chủ thể thụ hưởng.
- Phê duyệt đúng thẩm quyền.
- Lệnh thanh toán và mã tham chiếu.
- Ngày ghi sổ, ngày giá trị, ngày settlement.
- Xác nhận ghi Có/khả dụng của ngân hàng thụ hưởng khi cần.

## 5. Ngày giải ngân qua ngân hàng khác và ngày nghỉ

Lệnh thanh toán có thể được gửi trong ngày làm việc nhưng tiền chỉ đến ngân hàng nhận vào ngày làm việc tiếp theo do cut-off, lịch nghỉ, tuyến thanh toán hoặc kiểm tra tuân thủ.

### Ví dụ chuyển liên ngân hàng

Giả sử khách hàng và ngân hàng thống nhất giải ngân 500.000.000 VND cho nhà cung cấp:

| Sự kiện | Ngày/giờ minh họa |
|---|---|
| Hoàn tất điều kiện và phê duyệt | Thứ Sáu 08/05/2026, 15:30 |
| Ngân hàng gửi lệnh sau cut-off của tuyến | 08/05/2026, 16:10 |
| Lệnh được xử lý trong ngày làm việc tiếp theo | Thứ Hai 11/05/2026 |
| Ngân hàng nhận ghi Có người thụ hưởng | 11/05/2026 |
| Tiền khả dụng cho nhà cung cấp | 11/05/2026 |

Nếu hợp đồng định nghĩa giải ngân là ngày người thụ hưởng nhận được tiền, ngày bắt đầu tính lãi là 11/05. Nếu hợp đồng quy định ngày giá trị thanh toán của lệnh là ngày khác và có căn cứ, phải dùng đúng ngày đó. Việc ngân hàng gửi lệnh ngày 08/05 không tự động làm phát sinh lãi từ 08/05.

### Cut-off và lịch ngày làm việc

Ngân hàng cần xác định:

- Cut-off của kênh giải ngân và tuyến thanh toán.
- Lịch nghỉ của ngân hàng gửi, ngân hàng nhận và hệ thống thanh toán.
- Quy tắc xử lý lệnh sau cut-off.
- Ngày giá trị được gán cho lệnh.
- Ngày thực tế tiền khả dụng.
- Điều khoản lãi trong thời gian chờ thanh toán.

Không chuyển ngày giải ngân sang ngày làm việc tiếp theo một cách máy móc nếu lệnh đã có ngày giá trị hợp lệ; cũng không dùng ngày trước đó khi tiền chưa được cung cấp và hợp đồng không cho phép.

## 6. Giải ngân nhiều đợt và tính lãi trên dư nợ thực tế

Nếu hợp đồng cho phép giải ngân nhiều đợt, mỗi đợt có số tiền và ngày bắt đầu tính lãi riêng. Lãi được tính trên dư nợ thực tế theo từng khoảng thời gian, không lấy toàn bộ hạn mức hoặc tổng số tiền phê duyệt làm dư nợ từ ngày đầu.

### Ví dụ hai đợt giải ngân

Khoản vay có hạn mức được duyệt 1.000.000.000 VND, lãi suất giả định 10%/năm, cơ sở Actual/365. Khách hàng giải ngân:

- Đợt 1: 600.000.000 VND, ngày giá trị 01/07/2026.
- Đợt 2: 400.000.000 VND, ngày giá trị 11/07/2026.
- Kỳ tính lãi kết thúc ngày 31/07/2026.
- Quy ước minh họa: tính lãi từ ngày bắt đầu và không tính ngày kết thúc kỳ (interval [start, end)).

Số ngày:

- Đợt 1: từ 01/07 đến 11/07 là 10 ngày với dư nợ 600 triệu.
- Đợt 2: từ 11/07 đến 31/07 là 20 ngày với dư nợ 1 tỷ.

Lãi đợt 1:

\[
600.000.000 \times 10\% \times \frac{10}{365}
\approx 1.643.835,62\text{ VND}
\]

Lãi đợt 2:

\[
1.000.000.000 \times 10\% \times \frac{20}{365}
\approx 5.479.452,05\text{ VND}
\]

Tổng lãi kỳ:

\[
1.643.835,62+5.479.452,05
\approx 7.123.287,67\text{ VND}
\]

Nếu hệ thống làm tròn đến đồng tại cấp khoản vay, lãi phải thu minh họa là 7.123.288 VND. Nếu chính sách làm tròn từng đợt hoặc từng ngày, kết quả có thể khác một vài đồng; quy tắc phải nhất quán và được quy định.

### Không tính lãi trên phần chưa giải ngân

Hạn mức được duyệt 1 tỷ nhưng khách hàng mới rút 600 triệu thì dư nợ gốc ban đầu chỉ là 600 triệu. Phần 400 triệu chưa giải ngân có thể chịu phí cam kết nếu hợp đồng quy định, nhưng không tự động là dư nợ chịu lãi vay. Phí cam kết và lãi trên dư nợ là hai khoản khác nhau.

## 7. Ngày bắt đầu tính lãi, kỳ tính lãi và quy ước đếm ngày

Ngày bắt đầu tính lãi chỉ xác định điểm bắt đầu; để tính đúng số tiền còn phải xác định ngày kết thúc, quy ước đếm ngày, cơ sở năm và phương pháp làm tròn.

### Công thức lãi đơn theo ngày

\[
\text{Lãi kỳ}
=\text{Dư nợ tính lãi}
\times\text{Lãi suất năm}
\times\frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày}}
\]

Các cơ sở ngày thường gặp trong hợp đồng/sản phẩm:

| Quy ước | Ý nghĩa |
|---|---|
| Actual/365 | Số ngày thực tế chia 365 |
| Actual/366 | Số ngày thực tế chia 366 theo điều kiện/quy tắc áp dụng |
| Actual/360 | Số ngày thực tế chia 360 |
| 30/360 | Quy ước tháng 30 ngày và năm 360 ngày theo biến thể hợp đồng |

Không tự chọn Actual/365 vì dễ tính. Hợp đồng phải nêu rõ cơ sở và quy ước ngày đầu/cuối.

### Ngày đầu và ngày cuối

Ví dụ khoản vay có ngày bắt đầu tính lãi 01/07 và ngày kết thúc kỳ 11/07. Nếu quy ước tính từ ngày đầu, không tính ngày cuối, số ngày là 10. Nếu quy tắc khác tính cả ngày cuối, kết quả có thể là 11 ngày. Chênh lệch một ngày làm thay đổi tiền lãi và cần được xử lý thống nhất trong lịch tính lãi.

### Lãi suất thay đổi trong kỳ

Nếu lãi suất thay đổi từ ngày 16/07, phải chia kỳ thành các đoạn:

- 01/07 đến 16/07: áp dụng lãi suất cũ theo số ngày thuộc đoạn.
- 16/07 đến ngày kết thúc: áp dụng lãi suất mới.

Không lấy lãi suất cuối kỳ áp cho toàn bộ kỳ nếu hợp đồng quy định thay đổi từ một ngày cụ thể. Cần lưu ngày hiệu lực lãi suất, nguồn thông báo và cách tính tại ranh giới ngày.

## 8. Ngày bắt đầu tính lãi khi giải ngân sau cut-off

Một lệnh được phê duyệt trước cut-off nhưng thực hiện sau cut-off có thể có ngày giá trị khác ngày phê duyệt. Ngân hàng cần quy định rõ:

- Báo giá/lãi suất nào áp dụng tại ngày giải ngân?
- Ngày nào được coi là ngày giải ngân?
- Tiền có được cung cấp trong ngày hay sang ngày làm việc kế tiếp?
- Có được gán ngày giá trị lùi hay không?
- Ai có quyền phê duyệt ngoại lệ ngày giá trị?

### Ví dụ

Lệnh giải ngân được duyệt ngày 20/09 lúc 15:50, sau cut-off 15:00. Tuyến thanh toán chỉ xử lý ngày làm việc kế tiếp 21/09. Nếu hợp đồng tính lãi từ ngày tiền khả dụng, ngày bắt đầu tính lãi là 21/09. Nếu ngân hàng ghi sổ khoản vay ngày 20/09, vẫn phải giữ riêng ngày ghi sổ và ngày bắt đầu tính lãi để hệ thống không tính lãi từ ngày 20/09 trái điều khoản.

Nếu lệnh thanh toán nội bộ đã ghi Có khả dụng cho khách hàng ngay ngày 20/09, ngày bắt đầu tính lãi có thể là 20/09 theo điều khoản; cut-off của chuyển tiền ra ngoài không quyết định ngày giải ngân nếu khách hàng đã có quyền sử dụng tiền.

## 9. Ngày giá trị khi thu nợ và ảnh hưởng đến lãi

Ngày tiền trả nợ được ghi nhận có giá trị ảnh hưởng đến dư nợ và số ngày tính lãi. Ngày khách hàng khởi tạo lệnh trả nợ không nhất thiết là ngày ngân hàng thực nhận tiền.

### Ví dụ trả nợ qua ngân hàng khác

Khách hàng có dư nợ 1.000.000.000 VND, chuyển trả gốc 100.000.000 VND vào cuối ngày 30/10. Tiền đến ngân hàng cho vay ngày 02/11 và ngày giá trị theo quy tắc là 02/11:

- Nếu hợp đồng quy định giảm dư nợ từ ngày ngân hàng nhận tiền/ngày giá trị 02/11, dư nợ tính lãi vẫn là 1 tỷ đến hết ngày trước đó theo quy ước.
- Nếu có thỏa thuận ngày giá trị khác và giao dịch thanh toán hỗ trợ, áp dụng đúng điều khoản đó.
- Không giảm dư nợ từ ngày khách hàng bấm nút chuyển tiền khi ngân hàng chưa nhận tiền và không có căn cứ ngày giá trị sớm hơn.

### Trả nợ trước hạn

Khi khách hàng tất toán trước hạn, ngân hàng cần tính:

- Gốc còn lại đến ngày giá trị thu nợ.
- Lãi phát sinh từ ngày bắt đầu tính lãi đến ngày chấm dứt theo quy ước ngày.
- Phí trả nợ trước hạn nếu hợp đồng có quy định và khoản phí đủ điều kiện thu.
- Các khoản phí/lãi đến hạn khác.
- Số tiền thực nhận và ngày giá trị.

Không tính lãi sau ngày dư nợ đã được tất toán có hiệu lực. Nếu tiền đến thiếu, cần xác định thứ tự phân bổ và phần gốc còn lại; không đóng khoản vay khi vẫn còn dư nợ.

## 10. Lịch trả nợ đầu tiên và ngày đáo hạn

Ngày giải ngân ảnh hưởng kỳ tính lãi đầu tiên và có thể ảnh hưởng ngày đến hạn đầu tiên. Hợp đồng cần nêu rõ lịch trả gốc/lãi, kỳ hạn, ngày chốt và quy tắc ngày nghỉ.

### Các mô hình lịch phổ biến

- Trả lãi hàng tháng, gốc cuối kỳ.
- Trả gốc và lãi định kỳ theo dư nợ giảm dần.
- Trả gốc theo lịch riêng, lãi tính theo dư nợ thực tế.
- Ân hạn gốc nhưng vẫn trả lãi định kỳ.
- Trả lãi cuối kỳ hoặc khi tất toán.

### Kỳ đầu tiên ngắn hoặc dài hơn bình thường

Nếu giải ngân ngày 17/03 và kỳ thu lãi hàng tháng vào ngày 01, kỳ đầu có thể ngắn hơn một tháng. Nếu hợp đồng quy định ngày trả lãi cố định ngày 01, ngân hàng phải tính lãi từ ngày bắt đầu tính lãi đến ngày chốt đầu tiên theo quy ước. Không tự tính tròn một tháng nếu số ngày thực tế khác.

### Ngày đến hạn rơi vào ngày nghỉ

Hợp đồng có thể quy định:

- Chuyển sang ngày làm việc tiếp theo (Following).
- Chuyển sang ngày làm việc tiếp theo nhưng nếu sang tháng mới thì lùi về ngày làm việc trước (Modified Following).
- Chuyển về ngày làm việc trước (Preceding).

Đây là quy ước cần được ghi rõ trong hợp đồng. Cần phân biệt việc dời ngày thanh toán với việc thay đổi kỳ tính lãi. Nếu ngày thanh toán được dời, lãi có tiếp tục tính đến ngày thực trả hay không phải theo điều khoản; không tự động dừng lãi ở ngày lịch ban đầu.

## 11. Ngày giải ngân và ngày bắt đầu tính lãi trong khoản vay ngoại tệ

Với khoản vay bằng USD/EUR hoặc ngoại tệ khác, lãi thường được tính trên dư nợ danh nghĩa bằng đồng tiền khoản vay. Ngày giải ngân và ngày giá trị cần được xác định theo dòng tiền ngoại tệ và hợp đồng.

### Ví dụ

Ngân hàng giải ngân 100.000 USD cho khách hàng:

- Ngày ghi sổ khoản vay: 05/11.
- Ngày giá trị của khoản giải ngân USD: 06/11.
- Ngày người thụ hưởng nhận được USD: 06/11.
- Lãi suất giả định: 8%/năm.
- Cơ sở ngày: Actual/360.

Nếu hợp đồng tính lãi từ ngày giá trị 06/11, dư nợ tính lãi là 100.000 USD từ ngày đó. Không quy đổi 100.000 USD thành VND để tính lãi USD; việc quy đổi chỉ phục vụ báo cáo hoặc bút toán kế toán theo chính sách.

Nếu phí chuyển tiền được thu bằng USD, phải tách phí khỏi số tiền gốc được giải ngân. Nếu ngân hàng chỉ chuyển 99.950 USD cho người thụ hưởng vì khấu trừ 50 USD phí nhưng hợp đồng vay ghi giải ngân 100.000 USD, cần xác định người vay có chịu phí riêng hay số tiền gốc thực tế chỉ là 99.950 USD theo chứng từ và thỏa thuận.

## 12. Điều chỉnh ngày giải ngân hoặc ngày giá trị

Ngày giá trị có thể cần điều chỉnh khi có lỗi vận hành, lỗi thanh toán hoặc bằng chứng đối tác xác nhận ngày khác. Đây là ngoại lệ có tác động trực tiếp đến lãi và dư nợ.

### Trường hợp có thể cần điều chỉnh

- Ngân hàng ghi sai ngày giá trị so với thông điệp thanh toán đã xác nhận.
- Giao dịch bị treo do lỗi nội bộ nhưng tiền đã được cung cấp đúng ngày trước đó.
- Ngày giá trị từ ngân hàng đối tác được xác nhận khác ngày hệ thống tạm ghi.
- Hạch toán nhầm ngày do cut-off hoặc lịch nghỉ được cấu hình sai.
- Giao dịch bị đảo và phải phục hồi trạng thái trước đó theo chứng từ.

### Kiểm soát điều chỉnh

- Có mã giao dịch gốc và ngày đang ghi nhận.
- Có chứng cứ ngày giá trị đúng: thông điệp thanh toán, sao kê nostro, xác nhận ngân hàng đối tác hoặc log ghi Có.
- Tính lại lãi từng ngày bị ảnh hưởng.
- Xác định số tiền lãi thu thừa/thiếu.
- Có người lập và người duyệt độc lập theo thẩm quyền.
- Ghi bút toán điều chỉnh và tham chiếu bút toán gốc.
- Thông báo cho khách hàng nếu số tiền lãi hoặc lịch trả nợ thay đổi.
- Lưu cả giá trị trước và sau điều chỉnh để kiểm toán.

Không sửa trực tiếp ngày trên giao dịch đã hạch toán mà không có dấu vết. Nếu điều chỉnh làm thay đổi lãi đã thu, cần có bút toán hoàn/thu bổ sung đúng căn cứ.

## 13. Giao dịch giải ngân bị trả lại hoặc không thành công

Nếu ngân hàng đã ghi nhận giải ngân nhưng lệnh thanh toán bị từ chối hoặc tiền bị trả lại, cần xác định khoản vay đã thực sự được giải ngân theo hợp đồng hay chưa.

### Phân biệt các tình huống

| Tình huống | Bản chất | Cách xử lý |
|---|---|---|
| Lệnh bị từ chối trước khi tiền rời ngân hàng | Chưa có dòng tiền đến người hưởng | Hủy/đảo khoản đặt chỗ; xử lý bút toán nếu đã ghi nháp |
| Lệnh đã gửi nhưng bị trả ngay, người hưởng chưa nhận tiền | Thanh toán không hoàn tất | Xác định hợp đồng coi giải ngân đã phát sinh chưa; đảo hoặc treo khoản phải thu theo quy trình |
| Tiền đã được ghi Có người hưởng rồi hoàn trả sau đó | Đã có sự kiện thanh toán, sau đó phát sinh dòng tiền ngược | Ghi nhận hoàn trả/thu hồi theo hợp đồng; tính lãi đến ngày giá trị hoàn nếu nghĩa vụ đã phát sinh |
| Chỉ nhận thông báo tra soát, chưa có tiền hoàn | Chưa xác định dòng tiền quay lại | Không tự giảm dư nợ hoặc xóa nghĩa vụ |
| Chỉ trả lại một phần | Người hưởng nhận ít hơn số đã gửi hoặc một phần bị hoàn | Đối chiếu số tiền thực nhận, phí và nghĩa vụ vay |

### Ví dụ hoàn trả sau khi giải ngân có hiệu lực

Khoản vay 500.000.000 VND được chuyển cho nhà cung cấp và có ngày giá trị 10/12. Nhà cung cấp nhận tiền ngày 10/12, nhưng hoàn lại đủ 500 triệu ngày 15/12 do hủy đơn hàng. Nếu hợp đồng quy định khoản vay phát sinh từ ngày thanh toán cho nhà cung cấp, lãi được tính từ 10/12 đến ngày giá trị hoàn trả 15/12 theo quy ước. Khoản tiền hoàn được phân bổ để giảm/tất toán dư nợ từ ngày có hiệu lực; phí hoặc tổn thất thanh toán xử lý riêng.

Không coi giao dịch hoàn trả sau 5 ngày là bằng chứng rằng khoản vay chưa từng phát sinh. Cũng không tiếp tục tính lãi sau ngày dư nợ đã được hoàn trả và tất toán có hiệu lực.

## 14. Bút toán giải ngân và thời điểm ghi nhận

Bút toán giải ngân thể hiện ngân hàng ghi nhận khoản phải thu cho vay và tài sản/tiền thanh toán đối ứng. Tài khoản cụ thể phụ thuộc sơ đồ kế toán, kênh giải ngân và đồng tiền.

### Giải ngân vào tài khoản người vay

Ngân hàng giải ngân 1.000.000.000 VND và ghi Có tài khoản thanh toán người vay:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DISB-01 | Cho vay khách hàng | 1.000.000.000 |  |
| JRN-DISB-01 | Tiền gửi thanh toán khách hàng |  | 1.000.000.000 |
| **Tổng** |  | **1.000.000.000** | **1.000.000.000** |

Từ ngày ghi nhận giải ngân theo quy tắc, dư nợ gốc tăng 1 tỷ. Ngày bắt đầu tính lãi có thể trùng ngày ghi sổ hoặc theo ngày giá trị/tiền khả dụng đã được xác định trong hợp đồng.

### Giải ngân trực tiếp cho nhà cung cấp

Ngân hàng thanh toán 500.000.000 VND cho nhà cung cấp theo chỉ thị hợp lệ:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DISB-02 | Cho vay khách hàng | 500.000.000 |  |
| JRN-DISB-02 | Tiền thanh toán/nostro/clearing |  | 500.000.000 |
| **Tổng** |  | **500.000.000** | **500.000.000** |

Không ghi Có tiền gửi người vay nếu tiền được chuyển thẳng cho nhà cung cấp. Dư nợ tăng theo số tiền giải ngân thực tế và ngày hiệu lực theo hợp đồng.

### Dự thu lãi

Giả sử dư nợ 1.000.000.000 VND, lãi suất 12%/năm, Actual/365, lãi phát sinh một ngày là:

\[
1.000.000.000\times12\%\div365
\approx328.767,12\text{ VND}
\]

Bút toán dự thu minh họa:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-INT-ACCR-01 | Lãi phải thu cho vay | 328.767 |  |
| JRN-INT-ACCR-01 | Thu nhập lãi cho vay |  | 328.767 |
| **Tổng** |  | **328.767** | **328.767** |

Việc dự thu bắt đầu từ ngày nào phải bám ngày bắt đầu tính lãi. Không dự thu lãi cho khoảng thời gian trước ngày hiệu lực nếu hợp đồng không quy định.

### Thu lãi và thu gốc

Khi khách hàng trả 10.000.000 VND lãi và 100.000.000 VND gốc:

| Thành phần | Nợ | Có |
|---|---:|---|
| Tiền gửi/tiền thanh toán khách hàng | 110.000.000 |  |
| Lãi phải thu |  | 10.000.000 |
| Cho vay khách hàng |  | 100.000.000 |
| **Tổng** | **110.000.000** | **110.000.000** |

Phần 100 triệu làm giảm dư nợ gốc; phần 10 triệu tất toán lãi phải thu. Nếu tiền đến chưa đủ, phân bổ theo thứ tự thu nợ trong hợp đồng.

## 15. Lãi suất, ngày hiệu lực và ngày giải ngân

Ngày bắt đầu tính lãi và ngày bắt đầu áp dụng một mức lãi suất có thể khác nhau. Ví dụ khoản vay bắt đầu tính lãi từ ngày giải ngân nhưng được hưởng lãi suất ưu đãi trong 3 tháng đầu; sau đó chuyển sang lãi suất thả nổi theo công thức đã thỏa thuận.

### Các mốc phải quản lý riêng

- Ngày bắt đầu tính lãi.
- Ngày bắt đầu hiệu lực của lãi suất ban đầu.
- Ngày kết thúc thời gian ưu đãi.
- Ngày điều chỉnh lãi suất.
- Ngày thông báo lãi suất mới.
- Ngày áp dụng lãi suất mới theo hợp đồng.

Nếu lãi suất thay đổi từ ngày 01/10, hệ thống phải tính:

- Dư nợ và số ngày đến hết 30/09 theo lãi suất cũ.
- Dư nợ và số ngày từ 01/10 theo lãi suất mới.

Không áp dụng lãi suất mới cho toàn bộ kỳ trước ngày hiệu lực, trừ khi hợp đồng có cơ chế điều chỉnh hồi tố hợp lệ.

### Giải ngân nhiều đợt với lãi suất thay đổi

Nếu đợt 1 giải ngân trước ngày thay đổi lãi suất và đợt 2 giải ngân sau ngày đó, hệ thống phải xác định lãi suất áp dụng cho từng đợt theo hợp đồng. Có sản phẩm áp dụng cùng một lãi suất cho toàn bộ dư nợ; có sản phẩm áp dụng biên độ hoặc lãi suất khác theo thời điểm rút vốn. Không suy đoán một quy tắc từ khoản giải ngân đầu tiên cho toàn bộ các đợt sau.

## 16. Thời gian chờ giải ngân, phí cam kết và lãi

Khách hàng có thể được cấp hạn mức nhưng chưa rút hết. Phần chưa giải ngân không tự động chịu lãi vay, nhưng có thể phát sinh phí cam kết hoặc phí duy trì theo hợp đồng.

| Khoản | Cơ sở tính | Thời điểm |
|---|---|---|
| Lãi vay | Dư nợ gốc thực tế đã giải ngân và số ngày tính lãi | Từ ngày bắt đầu tính lãi đến ngày tất toán theo quy ước |
| Phí cam kết | Phần cam kết chưa giải ngân hoặc cơ sở khác theo hợp đồng | Theo kỳ phí và thời hạn cam kết |
| Phí thu xếp/khởi tạo | Giá trị khoản vay hoặc mức phí cố định | Theo điều kiện thu phí |
| Phí giải ngân | Mỗi đợt hoặc tổng khoản vay nếu có quy định | Theo thời điểm phát sinh dịch vụ |
| Lãi chậm trả | Khoản lãi đến hạn chưa thanh toán theo điều khoản | Từ ngày đến hạn sau khi đáp ứng điều kiện |

Ví dụ hạn mức 5 tỷ, khách hàng mới giải ngân 2 tỷ. Lãi vay tính trên 2 tỷ theo số ngày thực tế; phí cam kết có thể tính trên 3 tỷ chưa rút nếu hợp đồng quy định. Không tính lãi vay trên cả 5 tỷ chỉ vì hạn mức đã được phê duyệt.

## 17. Retry một lệnh giải ngân và hai đợt giải ngân độc lập

Một yêu cầu giải ngân bị gửi lại do timeout có thể tạo dư nợ và lãi hai lần nếu ngân hàng không nhận diện được lệnh gốc. Ngược lại, hai đợt giải ngân hợp lệ có thể cùng ngày, cùng tài khoản hoặc cùng người thụ hưởng và vẫn phải được ghi nhận riêng.

### Một lệnh giải ngân bị gửi lại

Hợp đồng LN-2026-015 có chỉ thị DRAW-001 giải ngân 800.000.000 VND vào tài khoản nhà cung cấp A. Ngân hàng đã ghi sổ và gửi tiền, nhưng kênh không nhận được phản hồi nên người dùng gửi lại cùng chỉ thị:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã hợp đồng | LN-2026-015 | LN-2026-015 |
| Mã đợt giải ngân | DRAW-001 | DRAW-001 |
| Khóa chống gửi trùng | IDEM-DRAW-001 | IDEM-DRAW-001 |
| Mã request | REQ-01 | REQ-02 |
| Người thụ hưởng | Nhà cung cấp A | Nhà cung cấp A |
| Số tiền | 800.000.000 VND | 800.000.000 VND |
| Journal | JRN-DISB-001 | Trả trạng thái JRN-DISB-001 |
| Ngày bắt đầu tính lãi | Một ngày theo hợp đồng | Không tạo ngày/đợt mới |
| Tác động bổ sung đến dư nợ | 800 triệu một lần | 0 VND |

Retry phải trả về trạng thái của lệnh gốc, bao gồm ngày ghi sổ, ngày giá trị và ngày bắt đầu tính lãi đã xác định. Không tạo journal, khoản đặt chỗ hoặc kỳ lãi thứ hai.

### Hai đợt giải ngân độc lập

Khách hàng có hai hóa đơn riêng:

- DRAW-001: 800.000.000 VND cho thiết bị A, ngày giá trị 10/08.
- DRAW-002: 500.000.000 VND cho thiết bị B, ngày giá trị 15/08.

Hai đợt có chứng từ, phê duyệt và mã lệnh riêng. Nếu cả hai hợp lệ:

| Chỉ tiêu | Sau DRAW-001 | Sau DRAW-002 |
|---|---:|---:|
| Dư nợ gốc lũy kế | 800.000.000 | 1.300.000.000 |
| Phần hạn mức chưa giải ngân (hạn mức 2 tỷ) | 1.200.000.000 | 700.000.000 |
| Đợt bắt đầu tính lãi | 10/08 | 15/08 |

Lãi phải được tính riêng theo ngày giá trị và dư nợ thực tế từng giai đoạn. Không tính 1,3 tỷ từ ngày 10/08 nếu 500 triệu của đợt 2 chỉ được giải ngân ngày 15/08.

### Kiểm soát khi cùng tài khoản nguồn hoặc cùng người thụ hưởng

- Mỗi đợt có mã drawdown duy nhất và khóa chống gửi trùng.
- Có đề nghị giải ngân, chứng từ và phê duyệt tương ứng.
- Số tiền giải ngân lũy kế không vượt hạn mức và điều kiện hợp đồng.
- Nếu hai đợt cùng ngày, vẫn ghi nhận hai mã đợt riêng; ngày tính lãi có thể trùng nhưng số tiền và nguồn gốc phải truy vết được.
- Nếu cùng người thụ hưởng, không tự gộp hai hóa đơn/đợt thành một lệnh nếu hồ sơ yêu cầu thanh toán riêng.
- Nếu một lệnh là retry, không ghi tăng dư nợ hoặc tính lãi lần hai.

## 18. Thay đổi ngày giá trị sau khi đã ghi nhận lãi

Nếu ngân hàng phát hiện ngày giá trị sai sau khi đã dự thu hoặc thu lãi, phải tính lại phần lãi chênh và điều chỉnh theo quy trình.

### Ví dụ điều chỉnh ngày bắt đầu tính lãi

Khoản vay 1.000.000.000 VND, lãi suất 12%/năm, Actual/365. Hệ thống đã tính lãi từ 01/06 nhưng chứng từ xác nhận tiền chỉ khả dụng ngày 03/06. Giả sử hợp đồng quy định bắt đầu tính lãi từ ngày tiền khả dụng và kỳ không tính ngày cuối:

- Hai ngày 01/06 và 02/06 đã bị tính thừa.
- Tiền lãi điều chỉnh giảm:

\[
1.000.000.000\times12\%\times\frac{2}{365}
\approx657.534,25\text{ VND}
\]

Ngân hàng phải điều chỉnh lãi dự thu/đã thu theo chính sách, lưu chứng từ ngày khả dụng và phê duyệt điều chỉnh. Không sửa ngày cũ mà không có dấu vết.

Nếu tiền đã thực sự khả dụng ngày 01/06 và chỉ chứng từ được cập nhật ngày 03/06, kết quả có thể khác; phải xác minh sự kiện kinh tế thay vì chỉ dựa vào ngày nhập chứng từ.

## 19. Đối soát ngày giải ngân, ngày tính lãi và ngày giá trị

Đối soát phải nối hợp đồng, đề nghị giải ngân, phê duyệt, bút toán, dòng tiền và lịch tính lãi.

### Dữ liệu cần đối chiếu

1. Hợp đồng tín dụng, ngày ký và ngày hiệu lực.
2. Điều khoản định nghĩa ngày giải ngân và ngày bắt đầu tính lãi.
3. Đề nghị giải ngân, mã đợt và số tiền.
4. Bằng chứng hoàn tất điều kiện trước giải ngân.
5. Quyết định phê duyệt và người duyệt.
6. Ngày/giờ ghi sổ giải ngân.
7. Ngày giá trị và nguồn xác nhận.
8. Ngày tiền khả dụng cho người vay/người thụ hưởng.
9. Mã thanh toán, ngân hàng nhận, settlement và sao kê.
10. Số dư gốc theo từng đợt và tổng dư nợ.
11. Lãi suất, ngày hiệu lực lãi suất, cơ sở ngày và quy tắc ngày đầu/cuối.
12. Bảng tính lãi theo từng khoảng dư nợ.
13. Bút toán dự thu, thu lãi, thu gốc và điều chỉnh.
14. Ngày giá trị thu nợ và phân bổ số tiền thu.
15. Lệnh giải ngân retry, lệnh độc lập, giao dịch bị trả lại và đảo.

### Câu hỏi đối soát

- Ngày bắt đầu tính lãi có đúng điều khoản hợp đồng không?
- Ngày ghi sổ có khớp bút toán và ngày xử lý thực tế không?
- Ngày giá trị có căn cứ từ thông điệp thanh toán/sao kê/đối tác không?
- Tiền đã khả dụng cho người vay hoặc nhà cung cấp vào ngày nào?
- Lệnh sau cut-off hoặc ngày nghỉ có được gán ngày giá trị đúng không?
- Mỗi đợt giải ngân có ngày bắt đầu tính lãi riêng không?
- Lãi có được tính trên dư nợ thực tế thay vì toàn bộ hạn mức được duyệt không?
- Có chia kỳ khi giải ngân thêm hoặc lãi suất thay đổi không?
- Quy ước Actual/365, Actual/360 hoặc 30/360 có đúng hợp đồng không?
- Ngày đầu/cuối kỳ có được đếm thống nhất không?
- Khoản thu nợ có giảm dư nợ từ ngày giá trị hợp lệ không?
- Giao dịch bị trả lại có được đảo đúng và tính lãi đến đúng ngày không?
- Retry có tạo thêm dư nợ, ngày giải ngân hoặc lãi dự thu không?
- Hai đợt giải ngân độc lập có được ghi nhận riêng không?
- Tổng dư nợ, lịch trả nợ và lãi phải thu có khớp sổ cái không?

### Bảng cầu nối cho một đợt giải ngân

| Thành phần | Giá trị minh họa | Nguồn kiểm chứng |
|---|---|---|
| Hợp đồng có hiệu lực | 02/06/2026 | Hợp đồng tín dụng |
| Phê duyệt đợt giải ngân | 04/06/2026 | Quyết định/lệnh duyệt |
| Hoàn tất điều kiện | 05/06/2026 | Checklist điều kiện giải ngân |
| Ghi sổ giải ngân | 05/06/2026 | Journal cho vay |
| Ngày giá trị | 06/06/2026 | Thông điệp thanh toán/sao kê |
| Ngày tiền khả dụng | 06/06/2026 | Xác nhận ngân hàng nhận |
| Ngày bắt đầu tính lãi | 06/06/2026 | Điều khoản hợp đồng |
| Số tiền giải ngân | 1.000.000.000 VND | Đề nghị giải ngân và journal |
| Lãi suất/cơ sở ngày | 12%/năm, Actual/365 | Hợp đồng |

Bảng cầu nối giúp giải thích vì sao ngày ghi sổ 05/06 nhưng ngày bắt đầu tính lãi là 06/06. Nếu các nguồn không khớp, giao dịch phải được đưa vào ngoại lệ trước khi chốt lãi.

## 20. Tải cao, xử lý đồng thời và giao dịch chưa rõ kết quả

Khi nhiều đợt giải ngân được xử lý đồng thời, ngân hàng phải giữ đúng hạn mức, ngày giá trị và số dư tính lãi. Việc một đợt được ghi sổ trước nhưng đợt kia có ngày giá trị sớm hơn cần được xử lý theo quy tắc ngày hiệu lực, không phụ thuộc thứ tự bản tin đến hệ thống.

### Độ trễ cần đo

- Thời gian kiểm tra điều kiện giải ngân và phê duyệt.
- Thời gian ghi sổ dư nợ và tạo lệnh thanh toán.
- Thời gian nhận xác nhận settlement/ghi Có người thụ hưởng.
- Thời gian xác định ngày giá trị.
- Thời gian tính lại lãi sau giải ngân thêm hoặc thay đổi lãi suất.
- Thời gian cập nhật lịch trả nợ và hạn mức còn lại.
- Thời gian tra cứu lệnh timeout, trả lại và điều chỉnh ngày.

SLA nên đo riêng thời gian xử lý nội bộ và thời gian phụ thuộc ngân hàng nhận/hệ thống thanh toán. Ví dụ minh họa, sau khi đã có đủ dữ liệu thanh toán, cập nhật ngày giá trị và trạng thái giải ngân nội bộ có thể đặt P95 không quá 2 giây, P99 không quá 5 giây; thời gian xác nhận liên ngân hàng cần SLA theo tuyến. Đây là ngưỡng ví dụ, không phải chuẩn chung.

### Kiểm soát tính đúng của dư nợ và lãi

- Mỗi drawdown chỉ làm tăng dư nợ một lần.
- Retry cùng drawdown trả về ngày ghi sổ, ngày giá trị và ngày bắt đầu tính lãi của bản gốc.
- Hai drawdown độc lập được tính lãi từ ngày hiệu lực riêng.
- Lãi được tính trên dư nợ thực tế theo từng khoảng thời gian.
- Không tính lãi trên phần hạn mức chưa giải ngân, trừ phí cam kết riêng.
- Thu nợ chỉ giảm gốc theo phần tiền thực tế được phân bổ vào gốc.
- Ngày giá trị không được thay đổi nếu không có căn cứ và phê duyệt.
- Giao dịch chưa rõ kết quả không được tự động retry như khoản vay mới.
- Nếu hai đợt giải ngân đồng thời cùng dùng hạn mức, tổng đặt chỗ/giải ngân không vượt hạn mức còn lại.

### Ví dụ hai đợt giải ngân đồng thời

Hạn mức còn khả dụng 1.000.000.000 VND. Hai yêu cầu độc lập đến cùng lúc:

- DRAW-A: 700.000.000 VND.
- DRAW-B: 500.000.000 VND.

Tổng yêu cầu là 1,2 tỷ, vượt khả dụng 200 triệu. Nếu DRAW-A được đặt chỗ trước, DRAW-B chỉ còn tối đa 300 triệu nếu sản phẩm cho phép giải ngân một phần và có phê duyệt phù hợp; nếu không, DRAW-B phải chờ hoặc bị từ chối. Không thể phê duyệt cả hai dựa trên cùng hạn mức cũ.

Nếu DRAW-B là retry của DRAW-A, không tạo thêm khoản đặt chỗ và không tính lãi thêm.

### Giao dịch chưa rõ kết quả sau timeout

1. Giữ mã hợp đồng, mã drawdown, khóa chống gửi trùng và mã thanh toán.
2. Tra cứu journal cho vay và trạng thái tài khoản nguồn/đối ứng.
3. Tra cứu ngân hàng nhận, mã tham chiếu và settlement.
4. Xác định tiền đã khả dụng cho người vay/người thụ hưởng chưa.
5. Nếu đã hoàn tất, trả trạng thái gốc và giữ nguyên ngày giá trị/ngày tính lãi.
6. Nếu chưa hoàn tất và chưa phát sinh hiệu ứng tài chính, tiếp tục theo lệnh gốc nếu còn hiệu lực.
7. Nếu đã ghi sổ nhưng chưa rõ tiền đã đến hay chưa, giữ ngoại lệ; không tạo drawdown mới.
8. Nếu tiền bị trả lại, xác định ngày giá trị hoàn và xử lý đảo/thu nợ theo hợp đồng.
9. Tính lại lãi nếu ngày giá trị được điều chỉnh có căn cứ.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| DISB-DATE-01 | Hợp đồng được ký nhưng chưa giải ngân | Không ghi tăng dư nợ và không tính lãi vay chỉ vì đã ký |
| DISB-DATE-02 | Phê duyệt giải ngân nhưng chưa hoàn tất điều kiện | Không ghi nhận giải ngân nếu điều kiện tiên quyết chưa đạt |
| DISB-DATE-03 | Phân biệt ngày ký, hiệu lực, phê duyệt, ghi sổ, value date và ngày khả dụng | Lưu riêng từng mốc và nguồn xác nhận |
| DISB-DATE-04 | Ngày bắt đầu tính lãi theo hợp đồng | Chọn đúng mốc ngày được quy định; không suy ra từ ngày nhập lệnh |
| DISB-DATE-05 | Giải ngân vào tài khoản người vay | Xác định ngày tiền khả dụng và ngày giá trị theo sản phẩm |
| DISB-DATE-06 | Giải ngân trực tiếp cho nhà cung cấp | Gắn ngày tính lãi với sự kiện thanh toán/giá trị được hợp đồng định nghĩa |
| DISB-DATE-07 | Chuyển liên ngân hàng | Không coi ngày gửi lệnh là ngày tiền khả dụng nếu người hưởng chưa nhận |
| DISB-DATE-08 | Lệnh sau cut-off | Áp dụng đúng ngày giá trị và lịch thanh toán của tuyến |
| DISB-DATE-09 | Ngày nghỉ/cuối tuần | Dùng quy tắc ngày làm việc và ngày giá trị đã thỏa thuận |
| DISB-DATE-10 | Giải ngân nhiều đợt | Mỗi đợt có số tiền, ngày giá trị và ngày bắt đầu tính lãi riêng |
| DISB-DATE-11 | Phần hạn mức chưa giải ngân | Không tính lãi vay trên phần chưa rút; phí cam kết được tính riêng nếu có |
| DISB-DATE-12 | Tính lãi Actual/365 hoặc quy ước khác | Số ngày và mẫu số khớp hợp đồng |
| DISB-DATE-13 | Quy tắc ngày đầu/cuối | Đếm ngày thống nhất, không cộng/trừ thừa một ngày |
| DISB-DATE-14 | Lãi suất thay đổi trong kỳ | Chia kỳ theo ngày hiệu lực và áp dụng đúng lãi suất từng đoạn |
| DISB-DATE-15 | Ân hạn gốc | Không mặc định miễn lãi; phân biệt lãi phát sinh, lãi hoãn thu và lãi miễn |
| DISB-DATE-16 | Thu nợ qua ngân hàng khác | Giảm dư nợ từ ngày giá trị/nhận tiền theo hợp đồng, không từ ngày khách hàng khởi tạo lệnh nếu chưa có căn cứ |
| DISB-DATE-17 | Trả nợ trước hạn | Tính lãi đến ngày tất toán có hiệu lực và phí theo hợp đồng |
| DISB-DATE-18 | Ngày đáo hạn rơi vào ngày nghỉ | Áp dụng Following/Modified Following/Preceding đúng điều khoản và tính lãi tương ứng |
| DISB-DATE-19 | Khoản vay ngoại tệ | Tính lãi trên dư nợ danh nghĩa bằng đồng tiền khoản vay theo cơ sở ngày |
| DISB-DATE-20 | Điều chỉnh ngày giá trị | Có chứng từ, người duyệt, lịch sử trước/sau và tính lại lãi |
| DISB-DATE-21 | Lệnh giải ngân bị trả lại trước khi hoàn tất | Đảo/giải phóng đúng trạng thái; không giữ dư nợ giả |
| DISB-DATE-22 | Tiền đã đến rồi bị hoàn trả | Ghi nhận hoàn trả theo ngày giá trị, tất toán/giảm dư nợ và tính lãi đến đúng ngày |
| DISB-DATE-23 | Một drawdown bị gửi lại | Trả trạng thái gốc; không tăng dư nợ, tạo journal hoặc tính lãi lần hai |
| DISB-DATE-24 | Hai drawdown độc lập | Có mã, chứng từ, phê duyệt và ngày tính lãi riêng; ghi nhận riêng |
| DISB-DATE-25 | Hai đợt giải ngân đồng thời | Tổng đặt chỗ/giải ngân không vượt hạn mức còn khả dụng |
| DISB-DATE-26 | Dự thu lãi | Bắt đầu đúng ngày tính lãi và đối chiếu với dư nợ theo ngày |
| DISB-DATE-27 | Thu lãi và gốc | Phân bổ đúng thành phần; chỉ phần gốc làm giảm dư nợ gốc |
| DISB-DATE-28 | Giao dịch timeout/chưa rõ | Tra cứu journal và settlement trước retry; có người phụ trách và thời hạn |
| DISB-DATE-29 | Đối soát cuối ngày | Hợp đồng, drawdown, ngày giá trị, dư nợ, lãi dự thu và thanh toán khớp hoặc có ngoại lệ |
| DISB-DATE-30 | Tải cao | P95/P99 đạt SLA; không trùng dư nợ, ngày giải ngân hoặc lãi giữa các retry |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — ghi sổ trước ngày tiền khả dụng**

- Khoản vay 1 tỷ VND được ghi sổ ngày 05/06; ngày giá trị và ngày tiền khả dụng là 06/06; hợp đồng tính lãi từ ngày tiền khả dụng.
- Kết quả đạt: dư nợ được ghi nhận theo bút toán ngày 05/06; ngày bắt đầu tính lãi là 06/06; không dự thu lãi ngày 05/06 trái điều khoản.

**Tình huống 2 — giải ngân sau cut-off**

- Lệnh được duyệt ngày 20/09 lúc 15:50, cut-off 15:00; tiền chỉ khả dụng ngày 21/09.
- Kết quả đạt: nếu hợp đồng lấy ngày tiền khả dụng, lãi bắt đầu 21/09; lưu ngày duyệt và ngày ghi sổ riêng.

**Tình huống 3 — hai đợt giải ngân**

- Đợt 1: 600 triệu ngày giá trị 01/07; đợt 2: 400 triệu ngày giá trị 11/07; lãi suất 10%, Actual/365; kỳ kết thúc 31/07 theo quy ước không tính ngày cuối.
- Kết quả đạt: lãi đợt 1 khoảng 1.643.836 VND; lãi đợt 2 khoảng 5.479.452 VND; tổng khoảng 7.123.288 VND.

**Tình huống 4 — thu nợ liên ngân hàng**

- Khách hàng khởi tạo trả 100 triệu ngày 30/10; ngân hàng cho vay nhận tiền ngày giá trị 02/11.
- Kết quả đạt: giảm dư nợ từ ngày giá trị hợp lệ theo hợp đồng; không dùng ngày khách hàng bấm chuyển tiền nếu chưa có căn cứ.

**Tình huống 5 — retry cùng đợt giải ngân**

- DRAW-001 trị giá 800 triệu đã ghi sổ và gửi thanh toán; khách hàng gửi lại cùng mã do timeout.
- Kết quả đạt: một journal, một lần tăng dư nợ và một ngày bắt đầu tính lãi; retry trả trạng thái gốc.

**Tình huống 6 — hai đợt giải ngân độc lập**

- DRAW-001 là 800 triệu ngày 10/08; DRAW-002 là 500 triệu ngày 15/08; mỗi đợt có hóa đơn và phê duyệt riêng.
- Kết quả đạt: dư nợ lũy kế 1,3 tỷ; lãi tính trên 800 triệu từ ngày 10/08 và phần tăng thêm 500 triệu từ ngày 15/08.

**Tình huống 7 — điều chỉnh ngày bắt đầu tính lãi**

- Hệ thống đã tính lãi khoản vay 1 tỷ, 12%/năm, Actual/365 từ 01/06; chứng từ xác nhận tiền chỉ khả dụng 03/06; hợp đồng tính lãi từ ngày khả dụng.
- Kết quả đạt: điều chỉnh giảm lãi hai ngày khoảng 657.534 VND; lưu chứng cứ và phê duyệt.

## 22. Checklist rà soát ngày giải ngân và ngày tính lãi

Khi kiểm tra một đợt giải ngân, cần xác nhận:

1. Hợp đồng đã ký và có hiệu lực từ ngày nào?
2. Điều kiện trước giải ngân đã hoàn tất chưa?
3. Lệnh giải ngân được phê duyệt lúc nào và bởi ai?
4. Khoản tiền được ghi Có cho người vay hay thanh toán trực tiếp cho nhà cung cấp?
5. Ngày ghi sổ giải ngân là ngày nào?
6. Ngày giá trị được lấy từ nguồn nào?
7. Người vay/người thụ hưởng có thể sử dụng tiền từ ngày nào?
8. Hợp đồng định nghĩa ngày bắt đầu tính lãi theo mốc nào?
9. Có khác biệt do cut-off, ngày nghỉ hoặc tuyến liên ngân hàng không?
10. Đây là giải ngân một lần hay một trong nhiều đợt?
11. Dư nợ tính lãi từng ngày có khớp số tiền thực tế đã giải ngân không?
12. Cơ sở ngày và quy tắc tính ngày đầu/cuối là gì?
13. Lãi suất áp dụng và ngày hiệu lực của lãi suất có đúng không?
14. Ân hạn gốc có bị hiểu nhầm thành miễn lãi không?
15. Ngày giá trị thu nợ có đúng trước khi giảm dư nợ không?
16. Giao dịch bị trả lại là chưa từng giải ngân hay đã phát sinh rồi mới hoàn?
17. Một drawdown gửi lại có bị tạo thêm journal/lãi không?
18. Hai drawdown độc lập có được ghi nhận và tính lãi riêng không?
19. Bút toán giải ngân, dự thu, thu lãi và thu gốc có cân và khớp sổ chi tiết không?
20. Ngoại lệ ngày giá trị có chứng từ, người duyệt và thời hạn xử lý không?

Một khoản vay được tính lãi đúng khi ngân hàng xác định rõ **ngày giải ngân theo hợp đồng, ngày ghi sổ, ngày giá trị, ngày tiền thực sự khả dụng, ngày bắt đầu tính lãi, số tiền gốc của từng đợt và quy ước đếm ngày**. Lãi chỉ được tính trên dư nợ thực tế từ mốc ngày có căn cứ; retry cùng đợt không tạo thêm dư nợ hoặc lãi, còn các đợt giải ngân độc lập phải được ghi nhận riêng.
