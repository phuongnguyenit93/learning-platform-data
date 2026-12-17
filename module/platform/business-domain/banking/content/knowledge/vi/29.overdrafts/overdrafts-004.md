# Tiền ghi có tự động giảm dư nợ thấu chi

Thấu chi cho phép khách hàng sử dụng tiền vượt quá số dư tiền gửi trên tài khoản thanh toán trong giới hạn, thời hạn và điều kiện đã được ngân hàng chấp thuận. Khi tài khoản đang âm do đã sử dụng thấu chi, một khoản tiền ghi Có đủ điều kiện thường được tự động dùng để bù trừ số dư âm, làm giảm dư nợ thấu chi. Chỉ phần tiền còn lại sau khi tất toán số âm và các nghĩa vụ được ưu tiên theo hợp đồng mới trở thành số dư tiền gửi dương của khách hàng.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Thấu chi**. Nội dung tập trung vào cơ chế tiền ghi Có tự động giảm dư nợ thấu chi; xác định khoản tiền nào đủ điều kiện bù trừ, thời điểm giảm nợ, thứ tự phân bổ phí/lãi/gốc, tác động đến số dư tài khoản và hạn mức khả dụng, bút toán, ngoại lệ, hoàn trả giao dịch và đối soát. Cần phân biệt một lệnh chuyển tiền bị gửi lại với hai lệnh hợp lệ cùng ghi Nợ trên một tài khoản: retry của cùng lệnh chỉ có một hiệu ứng tài chính, còn hai nghĩa vụ độc lập được xử lý riêng nếu đủ số dư/hạn mức và quyền phê duyệt.

## 1. Tài khoản thanh toán âm và dư nợ thấu chi

Khi khách hàng chi vượt số dư tiền gửi, ngân hàng cho phép phần vượt chuyển thành khoản sử dụng thấu chi theo hợp đồng. Trên góc nhìn khách hàng, số dư tài khoản thanh toán có thể hiển thị âm. Trên sổ ngân hàng, phần sử dụng này được theo dõi như khoản phải thu/cho vay thấu chi theo mô hình kế toán của ngân hàng.

Ví dụ:

- Hạn mức thấu chi được cấp: 100.000.000 VND.
- Số dư tiền gửi trước khi chi: 0 VND.
- Khách hàng thanh toán hóa đơn 60.000.000 VND.
- Giao dịch được chấp nhận trong hạn mức.

Sau thanh toán:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư tài khoản thanh toán | -60.000.000 VND |
| Dư nợ gốc thấu chi đã sử dụng | 60.000.000 VND |
| Hạn mức được cấp | 100.000.000 VND |
| Hạn mức chưa sử dụng | 40.000.000 VND |

Khi khách hàng nhận được khoản chuyển đến 25.000.000 VND và khoản tiền đủ điều kiện ghi Có vào tài khoản liên kết với thấu chi, số dư âm giảm còn -35.000.000 VND. Dư nợ gốc thấu chi giảm 25.000.000 VND; hạn mức chưa sử dụng tăng lên 65.000.000 VND nếu không có khoản chiếm dụng hoặc hạn chế khác.

Tiền ghi Có không phải lúc nào cũng làm khách hàng có tiền dương để rút. Khi tài khoản còn âm, phần ghi Có trước hết bù vào số âm theo cơ chế thu nợ tự động và phạm vi được hợp đồng cho phép.

## 2. Phân biệt các đại lượng trên tài khoản thấu chi

Không dùng một trường “balance” để đại diện cho toàn bộ tình trạng khoản thấu chi.

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Hạn mức được cấp | Giới hạn thấu chi tối đa đã được phê duyệt | 100 triệu VND |
| Hạn mức có hiệu lực | Phần hạn mức đã đáp ứng điều kiện kích hoạt | 100 triệu VND |
| Dư nợ gốc thấu chi | Số tiền gốc khách hàng đã sử dụng và chưa trả | 60 triệu VND |
| Lãi thấu chi phải trả | Lãi đã phát sinh/đến hạn theo cách tính của sản phẩm | 1 triệu VND |
| Phí và nghĩa vụ khác | Phí duy trì, phí vượt hạn mức hoặc khoản thu hợp lệ khác | 200.000 VND |
| Số dư tài khoản | Số dư tiền gửi sau khi phản ánh các giao dịch ghi Nợ/Ghi Có | -60 triệu VND nếu lãi/phí theo dõi riêng |
| Hạn mức đã sử dụng | Phần hạn mức bị chiếm dụng theo định nghĩa sản phẩm | Có thể gồm gốc và khoản khác theo hợp đồng |
| Hạn mức khả dụng | Phần còn có thể sử dụng ngay | 40 triệu VND trong ví dụ đơn giản |
| Khoản đặt chỗ | Phần hạn mức dành cho giao dịch đang chờ hoàn tất | Lệnh thanh toán đã được giữ 5 triệu |
| Số dư khả dụng | Số tiền khách hàng có thể sử dụng, sau khi tính số dư và giới hạn | Có thể bằng 0 khi tài khoản còn âm dù hạn mức thấu chi còn |

**Hạn mức khả dụng** và **số dư khả dụng** là hai khái niệm khác nhau. Khi tài khoản âm 60 triệu và hạn mức 100 triệu, khách hàng có thể còn 40 triệu hạn mức thấu chi nhưng số dư tiền gửi khả dụng vẫn là 0; khả năng chi thêm phụ thuộc sản phẩm có cho phép tiếp tục sử dụng phần hạn mức còn lại hay không.

### Công thức theo dõi đơn giản

Với sản phẩm chỉ tính dư nợ gốc vào mức sử dụng:

\[
\text{Hạn mức thấu chi còn khả dụng}
= \text{Hạn mức có hiệu lực}
- \text{Dư nợ gốc thấu chi}
\]

Nếu hợp đồng quy định lãi/phí hoặc khoản đặt chỗ cũng chiếm dụng hạn mức:

\[
\begin{aligned}
\text{Mức sử dụng} ={}&
\text{Dư nợ gốc thấu chi}\\
&+\text{Khoản lãi/phí được tính vào hạn mức}\\
&+\text{Khoản đặt chỗ hoặc nghĩa vụ khác}
\end{aligned}
\]

\[
\text{Hạn mức khả dụng}
=\max(0,\text{Hạn mức có hiệu lực}-\text{Mức sử dụng})
\]

Đây là mô hình minh họa. Phải dùng đúng định nghĩa mức sử dụng trong hợp đồng và chính sách sản phẩm. Không mặc định mọi ngân hàng đều tính lãi/phí vào hạn mức gốc.

## 3. Khoản tiền ghi Có nào tự động giảm dư nợ?

Khoản ghi Có chỉ được dùng để giảm dư nợ khi đã được ghi nhận theo trạng thái mà sản phẩm xác định là đủ điều kiện, gắn với đúng tài khoản liên kết và không bị hạn chế bởi pháp luật, hợp đồng hoặc yêu cầu phong tỏa.

| Nguồn tiền ghi Có | Cách xử lý thường gặp | Điểm cần xác minh |
|---|---|---|
| Chuyển khoản đến đã hoàn tất | Bù trừ số dư âm theo điều khoản thấu chi | Mã giao dịch, trạng thái quyết toán, số tiền thực nhận |
| Chuyển tiền nội bộ từ tài khoản khác của cùng khách hàng | Có thể bù trừ tự động nếu khách hàng đã đăng ký/ủy quyền và chính sách cho phép | Tài khoản nguồn, quyền chuyển, phí và phạm vi bù trừ |
| Tiền lương/thu nhập | Có thể giảm dư nợ khi tiền đã ghi Có vào tài khoản liên kết | Có thỏa thuận thu nợ tự động, tiền có bị bảo vệ/phong tỏa theo quy định không |
| Nộp tiền mặt | Có thể giảm số dư âm khi tiền được xác nhận và ghi Có | Tiền đã kiểm đếm/xác thực, thời điểm giá trị |
| Tiền gửi đáo hạn chuyển về tài khoản | Có thể bù trừ nếu chỉ thị đáo hạn và điều khoản cho phép | Chủ sở hữu tiền gửi, chỉ thị đáo hạn, quyền cầm cố |
| Hoàn tiền từ giao dịch mua hàng | Giảm số dư âm khi khoản hoàn tiền được ghi Có hợp lệ | Liên kết giao dịch gốc, số tiền hoàn, phí và thời điểm |
| Hoàn trả chuyển tiền đi | Giảm dư nợ khi tiền hoàn thực nhận và được ghi Có | Lệnh gốc, phí trung gian, số tiền thực nhận và tỷ giá nếu khác tiền |
| Tiền chuyển đến đang chờ tra soát | Chưa nhất thiết được coi là tiền đủ điều kiện | Trạng thái pending, khả năng bị trả lại hoặc hủy |
| Séc/ủy nhiệm thu chờ thanh toán | Chưa bù trừ chắc chắn trước khi thu được tiền theo quy tắc | Ngày thanh toán, tình trạng từ chối/hoàn trả |
| Khoản tiền bị phong tỏa/được chỉ định mục đích | Có thể không được tự động dùng để trả thấu chi | Căn cứ phong tỏa, quyền của bên thứ ba và điều khoản |

Không chỉ dựa vào việc màn hình có hiển thị một dòng “credit” để kết luận dư nợ đã giảm. Cần xác định đó là ghi Có đã hoàn tất, ghi Có tạm thời, khoản tiền bị hạn chế hay bản tin thông báo chưa tạo hiệu ứng sổ cái.

### Điều kiện tự động bù trừ

Trước khi áp dụng tiền ghi Có vào thấu chi, ngân hàng cần xác định:

- Tài khoản nhận tiền có liên kết với đúng hợp đồng/hạn mức thấu chi không?
- Hợp đồng có quyền tự động thu nợ/bù trừ từ khoản tiền ghi Có này không?
- Khoản tiền đã ở trạng thái được sử dụng hay còn pending?
- Có lệnh phong tỏa, kê biên, bảo vệ tiền, quyền của bên thứ ba hoặc hạn chế mục đích không?
- Khoản ghi Có có thuộc đúng khách hàng/chủ tài khoản không?
- Tiền có cùng loại với đồng tiền thấu chi không, hay cần giao dịch chuyển đổi ngoại tệ?
- Có chỉ thị riêng yêu cầu giữ lại hoặc chuyển tiền sang tài khoản khác không?

Nếu thiếu căn cứ bù trừ, không tự động lấy tiền của một tài khoản khác hoặc tiền bị hạn chế để giảm nợ.

## 4. Thời điểm tiền ghi Có làm giảm dư nợ

Thời điểm nhận thông báo chuyển tiền, thời điểm ghi sổ và ngày giá trị có thể khác nhau. Hợp đồng và quy tắc thanh toán xác định thời điểm khoản tiền được dùng để giảm nợ và thời điểm tính lãi.

| Mốc | Ý nghĩa | Tác động |
|---|---|---|
| Nhận thông báo giao dịch | Ngân hàng nhận thông tin có tiền đến | Chưa chắc số dư hoặc dư nợ đã thay đổi |
| Tiếp nhận lệnh/điện chuyển tiền | Có thông tin xử lý thanh toán | Có thể vẫn đang chờ quyết toán |
| Ghi Có tạm thời | Hiển thị khoản tiền nhưng còn điều kiện hoàn tất | Có thể chưa đủ điều kiện trả nợ nếu có quyền thu hồi/đảo |
| Ghi Có chính thức | Khoản tiền được ghi nhận vào tài khoản theo quy tắc | Có thể giảm dư nợ từ thời điểm hiệu lực |
| Ngày giá trị (value date) | Ngày dùng để tính lãi/hiệu lực tiền theo sản phẩm | Có thể ảnh hưởng cách tính lãi nếu quy định cho phép |
| Bù trừ thu nợ | Phần tiền được phân bổ vào phí/lãi/gốc theo thứ tự | Xác định dư nợ còn lại |
| Cập nhật hạn mức | Tính lại phần thấu chi đã dùng và còn khả dụng | Khách hàng có thể tiếp tục sử dụng phần còn lại nếu hạn mức còn hiệu lực |

Không ghi nhận giảm dư nợ từ thời điểm có thông báo nếu tiền chưa được quyết toán hoặc còn khả năng bị từ chối theo quy tắc. Ngược lại, không giữ dư nợ cao hơn thực tế nếu khoản tiền đã được ghi Có chính thức và điều khoản quy định phải bù trừ ngay.

### Ví dụ ngày giá trị khác ngày ghi sổ

Khoản chuyển đến 20.000.000 VND được ghi sổ ngày 16/12 nhưng có ngày giá trị 15/12 theo quy tắc thanh toán và hợp đồng. Ngân hàng cần lưu cả hai mốc. Nếu lãi thấu chi được tính theo ngày giá trị, phải xác định lại số dư tính lãi từ ngày 15/12; nếu hợp đồng tính từ ngày ghi sổ, áp dụng ngày 16/12. Không tự chọn ngày sớm hơn chỉ để giảm lãi hoặc ngày muộn hơn để thu thêm lãi.

## 5. Thứ tự phân bổ tiền ghi Có vào phí, lãi và gốc

Một khoản tiền ghi Có có thể được phân bổ cho nhiều nghĩa vụ. Thứ tự phân bổ phải theo hợp đồng, điều khoản thu nợ tự động và quy định áp dụng; không có một thứ tự duy nhất cho mọi ngân hàng.

Các thành phần có thể gồm:

1. Phí đến hạn được phép thu.
2. Lãi trong hạn hoặc lãi thấu chi đã đến hạn.
3. Lãi quá hạn/phạt nếu có căn cứ.
4. Dư nợ gốc thấu chi.
5. Nghĩa vụ khác đã được khách hàng chấp thuận và đủ điều kiện thu.

Thứ tự thực tế có thể khác. Hệ thống phải cấu hình theo đúng sản phẩm và phiên bản hợp đồng; nếu khoản tiền chỉ đủ trả một phần thì phải lưu rõ phần nào đã được thanh toán và phần nào còn tồn.

### Ví dụ phân bổ theo thứ tự phí, lãi, gốc

Giả sử trước khi nhận tiền:

- Dư nợ gốc thấu chi: 60.000.000 VND.
- Lãi đến hạn: 1.000.000 VND.
- Phí đến hạn: 200.000 VND.
- Khoản ghi Có đủ điều kiện: 25.000.000 VND.
- Hợp đồng quy định thu phí, sau đó lãi, rồi mới đến gốc.

Phân bổ:

| Thành phần | Số tiền được thu | Còn lại |
|---|---:|---:|
| Tiền ghi Có | 25.000.000 | 0 |
| Phí đến hạn | 200.000 | 0 |
| Lãi đến hạn | 1.000.000 | 0 |
| Gốc thấu chi | 23.800.000 | 36.200.000 |

Sau phân bổ, dư nợ gốc còn 36.200.000 VND. Tổng nghĩa vụ phí/lãi đến hạn trong ví dụ đã được thanh toán. Nếu chính sách hạn mức chỉ tính gốc, hạn mức khả dụng trên hạn mức 100 triệu là 63,8 triệu; nếu còn khoản chiếm dụng khác thì phải trừ thêm.

### Ví dụ chỉ đủ trả một phần

Giả sử lãi đến hạn 1.000.000 VND, phí đến hạn 200.000 VND, dư nợ gốc 60.000.000 VND và tiền ghi Có chỉ 500.000 VND. Nếu thứ tự thu là phí trước, toàn bộ 200.000 VND trả phí; 300.000 VND còn lại trả lãi. Gốc vẫn 60.000.000 VND, lãi còn 700.000 VND. Không được báo khách hàng đã giảm gốc 500.000 VND nếu khoản tiền đã được phân bổ hết vào phí/lãi.

### Không tự ý thay đổi thứ tự thu

Nếu khách hàng có chỉ thị riêng, ví dụ muốn dùng tiền vào tài khoản để trả gốc trước, ngân hàng chỉ áp dụng khi hợp đồng và chính sách cho phép. Thay đổi thứ tự có thể làm thay đổi lãi, phí, hạn mức khả dụng và lịch trả nợ; phải lưu chỉ thị và phê duyệt nếu cần.

## 6. Tác động số dư và hạn mức khi tiền ghi Có một phần

Khi không có lãi/phí hoặc khoản giữ khác, khoản ghi Có đủ điều kiện được dùng để giảm trực tiếp số dư âm.

### Ví dụ bù trừ một phần

Tài khoản có số dư -60.000.000 VND, hạn mức thấu chi 100.000.000 VND. Nhận 25.000.000 VND:

| Chỉ tiêu | Trước ghi Có | Sau ghi Có |
|---|---:|---:|
| Số dư tài khoản | -60.000.000 | -35.000.000 |
| Dư nợ gốc thấu chi | 60.000.000 | 35.000.000 |
| Hạn mức đã sử dụng | 60.000.000 | 35.000.000 |
| Hạn mức còn khả dụng | 40.000.000 | 65.000.000 |
| Số dư tiền gửi dương | 0 | 0 |

Khoản tiền ghi Có 25 triệu không tạo ra số dư tiền gửi dương; nó giảm phần đã vay.

### Ví dụ bù trừ toàn bộ và phát sinh số dư dương

Tài khoản đang âm 60.000.000 VND và nhận 80.000.000 VND đủ điều kiện:

| Thành phần | Số tiền |
|---|---:|
| Tiền ghi Có | 80.000.000 |
| Tất toán dư nợ gốc thấu chi | 60.000.000 |
| Số dư tiền gửi dương còn lại | 20.000.000 |
| Dư nợ gốc thấu chi sau ghi Có | 0 |
| Hạn mức thấu chi chưa sử dụng | 100.000.000 |

Sau khi khoản vay được trả hết, khách hàng có 20 triệu tiền gửi dương và hạn mức thấu chi còn 100 triệu nếu hợp đồng vẫn hiệu lực. Hạn mức chưa sử dụng không phải tiền gửi và không được cộng vào số dư tài khoản.

### Nếu tiền ghi Có lớn hơn tổng nghĩa vụ

Nếu tiền ghi Có 80 triệu nhưng tổng dư nợ gốc, lãi và phí hợp lệ là 61,2 triệu, số dư dương còn lại là 18,8 triệu theo ví dụ thu đủ các nghĩa vụ. Ngân hàng không được giữ thêm 18,8 triệu như khoản thu nợ nếu không có căn cứ phong tỏa hoặc chỉ thị khác.

## 7. Tác động khi tiền ghi Có bị hạn chế hoặc phong tỏa

Không phải mọi khoản tiền xuất hiện trên tài khoản đều được tự do bù trừ. Có thể tồn tại quyền của bên thứ ba, lệnh phong tỏa, tiền ký quỹ, khoản thu hộ hoặc khoản ghi Có có điều kiện.

### Ví dụ có khoản tiền bị giữ

Tài khoản âm 60.000.000 VND. Một khoản chuyển đến 30.000.000 VND đã được ghi Có, nhưng 10.000.000 VND bị phong tỏa theo căn cứ hợp lệ; chỉ 20.000.000 VND còn lại đủ điều kiện bù trừ:

| Thành phần | Số tiền |
|---|---:|
| Dư nợ gốc trước ghi Có | 60.000.000 |
| Tổng khoản ghi Có | 30.000.000 |
| Phần bị phong tỏa | 10.000.000 |
| Phần đủ điều kiện bù trừ | 20.000.000 |
| Dư nợ gốc sau bù trừ | 40.000.000 |

Tài khoản có thể hiển thị khoản tiền ghi Có 30 triệu cùng khoản phong tỏa 10 triệu; hiệu ứng giảm dư nợ chỉ là 20 triệu theo giả định. Không lấy phần bị hạn chế để trả thấu chi nếu quyền bù trừ chưa được xác lập.

### Những trường hợp cần xem xét riêng

- Tiền chuyển đến đang chờ quyết toán hoặc có thể bị trả lại.
- Khoản tiền thuộc tài khoản đồng sở hữu hoặc bên thứ ba.
- Tiền ký quỹ/bảo đảm cho một nghĩa vụ khác.
- Tiền bị phong tỏa theo quyết định của cơ quan có thẩm quyền.
- Khoản thu hộ hoặc tiền có mục đích sử dụng được xác định.
- Tiền hoàn trả đang chờ xác nhận số tiền thực nhận.
- Tài khoản thấu chi bị khóa hoặc hạn mức bị đình chỉ.

Việc phong tỏa một khoản tiền và việc ngân hàng có quyền bù trừ khoản đó là hai vấn đề riêng. Phải xác minh căn cứ và phạm vi trước khi phân bổ.

## 8. Tác động đến lãi thấu chi

Lãi thấu chi thường được tính trên số tiền sử dụng thực tế theo lãi suất, số ngày và quy ước tính lãi của sản phẩm. Khi tiền ghi Có đủ điều kiện làm giảm dư nợ, số dư tính lãi có thể giảm từ ngày giá trị hoặc thời điểm được quy định.

### Công thức minh họa

Với phương pháp lãi đơn theo ngày:

\[
\text{Lãi} =
\text{Dư nợ tính lãi}
\times \text{Lãi suất năm}
\times \frac{\text{Số ngày}}{\text{Cơ sở ngày}}
\]

Cơ sở ngày có thể là 365, 360 hoặc cách tính khác theo hợp đồng/quy định. Lãi suất có thể thay đổi theo thời gian hoặc theo bậc dư nợ.

### Ví dụ tiền ghi Có làm giảm lãi

Giả sử:

- Dư nợ thấu chi ban đầu: 60.000.000 VND.
- Lãi suất giả định: 12%/năm.
- Cơ sở tính: 365 ngày.
- Sau 10 ngày, nhận 25.000.000 VND và được áp dụng giảm gốc từ ngày giá trị.
- Dư nợ sau bù trừ: 35.000.000 VND.

Lãi 10 ngày trước khi ghi Có:

\[
60.000.000 \times 12\% \times \frac{10}{365}
\approx 197.260\text{ VND}
\]

Nếu sau đó giữ dư nợ 35 triệu thêm 20 ngày:

\[
35.000.000 \times 12\% \times \frac{20}{365}
\approx 230.137\text{ VND}
\]

Tổng lãi minh họa khoảng 427.397 VND. Nếu không có khoản ghi Có, 60 triệu duy trì đủ 30 ngày thì lãi khoảng 591.781 VND. Chênh lệch là hệ quả của dư nợ tính lãi giảm sau khi tiền được áp dụng; con số thực tế phụ thuộc ngày giá trị, phương pháp làm tròn, lịch thay đổi lãi suất và điều khoản.

### Lãi đã dự thu và lãi đến hạn

Không nhầm:

- Lãi đã phát sinh nhưng chưa đến kỳ thu.
- Lãi đã đến hạn và được yêu cầu thanh toán.
- Lãi quá hạn hoặc khoản phạt theo điều khoản.
- Lãi được hạch toán vào dư nợ thấu chi nếu sản phẩm cho phép.

Một khoản tiền ghi Có có thể được phân bổ vào lãi đến hạn trước gốc theo thứ tự thu. Nếu lãi chỉ được dự thu và chưa đến hạn, sản phẩm có thể xử lý khác. Cần lưu rõ dư nợ gốc và lãi/phí để tránh giảm gốc sai.

## 9. Bút toán khi tiền ghi Có giảm dư nợ thấu chi

Bút toán phụ thuộc sơ đồ tài khoản của ngân hàng và nguồn tiền đến. Các ví dụ dưới đây chỉ minh họa nguyên tắc: tiền vào được ghi nhận đối ứng với việc giảm khoản phải thu thấu chi.

### Ví dụ chuyển tiền từ ngân hàng khác

Khách hàng đang nợ gốc thấu chi 60.000.000 VND. Nhận 25.000.000 VND từ ngân hàng khác; khoản tiền đã quyết toán và được bù trừ toàn bộ vào gốc:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-OD-CR-01 | Tiền thanh toán/nostro hoặc tài khoản quyết toán | 25.000.000 |  |
| JRN-OD-CR-01 | Phải thu gốc thấu chi khách hàng |  | 25.000.000 |
| **Tổng** |  | **25.000.000** | **25.000.000** |

Sau bút toán, dư nợ gốc giảm còn 35.000.000 VND. Nếu hệ thống hạch toán tài khoản thanh toán của khách hàng âm và khoản vay thấu chi qua các tài khoản trung gian, bút toán chi tiết có thể khác nhưng kết quả phải phản ánh đúng việc tất toán khoản phải thu.

### Ví dụ chuyển tiền nội bộ

Khách hàng A chuyển 25.000.000 VND từ tài khoản tiền gửi dương sang tài khoản B đang thấu chi. Nếu hai tài khoản thuộc cùng ngân hàng và lệnh được chấp thuận:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-OD-CR-02 | Tiền gửi khách hàng A | 25.000.000 |  |
| JRN-OD-CR-02 | Phải thu gốc thấu chi khách hàng B |  | 25.000.000 |
| **Tổng** |  | **25.000.000** | **25.000.000** |

Nếu chuyển tiền nội bộ qua tài khoản trung gian hoặc tài khoản thanh toán khác, sơ đồ tài khoản có thể có thêm bút toán clearing. Phải đảm bảo tài khoản nguồn bị ghi Nợ một lần và khoản phải thu thấu chi giảm đúng số tiền đã nhận.

### Ví dụ phân bổ phí, lãi và gốc

Giả sử tiền đến 25.000.000 VND được phân bổ: phí 200.000 VND, lãi phải thu 1.000.000 VND, gốc 23.800.000 VND:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-OD-CR-03 | Tiền thanh toán/nostro | 25.000.000 |  |
| JRN-OD-CR-03 | Phải thu phí |  | 200.000 |
| JRN-OD-CR-03 | Lãi phải thu thấu chi |  | 1.000.000 |
| JRN-OD-CR-03 | Phải thu gốc thấu chi |  | 23.800.000 |
| **Tổng** |  | **25.000.000** | **25.000.000** |

Ví dụ giả định phí và lãi đã được ghi nhận là khoản phải thu trước đó. Nếu phí/lãi được ghi nhận vào thu nhập ngay khi thu hoặc có sơ đồ kế toán khác, tài khoản Có sẽ khác. Điều quan trọng là tổng Nợ/Có cân bằng, phần gốc giảm đúng 23,8 triệu và phần phí/lãi được tất toán riêng.

### Ví dụ tiền ghi Có vượt dư nợ

Tài khoản đang thấu chi 60.000.000 VND, nhận 80.000.000 VND:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-OD-CR-04 | Tiền thanh toán/nostro | 80.000.000 |  |
| JRN-OD-CR-04 | Phải thu gốc thấu chi |  | 60.000.000 |
| JRN-OD-CR-04 | Tiền gửi thanh toán khách hàng |  | 20.000.000 |
| **Tổng** |  | **80.000.000** | **80.000.000** |

Khoản 20.000.000 VND còn lại trở thành số dư tiền gửi của khách hàng. Không ghi Có thêm vào khoản phải thu thấu chi sau khi dư nợ đã bằng 0.

## 10. Hạn mức sau khi nhận tiền ghi Có

Khi gốc thấu chi giảm, phần hạn mức chưa sử dụng thường tăng tương ứng nếu hạn mức còn hiệu lực, không có khoản đặt chỗ và không có giới hạn khác. Việc trả nợ không tự động gia hạn hạn mức hoặc khôi phục quyền sử dụng nếu sản phẩm đã hết hạn/đình chỉ.

### Ví dụ

Hạn mức thấu chi 100.000.000 VND, dư nợ gốc 60.000.000 VND, không có lãi/phí/đặt chỗ được tính vào hạn mức:

| Sự kiện | Dư nợ gốc | Hạn mức khả dụng |
|---|---:|---:|
| Trước tiền ghi Có | 60.000.000 | 40.000.000 |
| Nhận 25 triệu, bù trừ hết vào gốc | 35.000.000 | 65.000.000 |
| Nhận thêm 35 triệu, tất toán gốc | 0 | 100.000.000 |
| Nhận thêm 10 triệu sau khi gốc đã hết | 0 | 100.000.000 |

Sau khi dư nợ gốc bằng 0, khoản ghi Có tiếp theo tạo số dư tiền gửi dương. Nó không làm hạn mức khả dụng tăng quá hạn mức được cấp.

### Hạn mức đã hết hiệu lực hoặc bị đình chỉ

Nếu hạn mức 100 triệu đã hết hiệu lực nhưng dư nợ còn 60 triệu, tiền ghi Có 25 triệu vẫn có thể được áp dụng để giảm nghĩa vụ còn tồn tại theo hợp đồng; sau bù trừ dư nợ còn 35 triệu. Tuy nhiên, phần hạn mức còn lại không tự trở thành quyền sử dụng mới nếu hợp đồng đã hết hạn hoặc ngân hàng đã đình chỉ giải ngân/chi tiêu.

Phải tách:

- Quyền tiếp tục sử dụng thấu chi.
- Nghĩa vụ trả dư nợ đã phát sinh.
- Quyền của ngân hàng thu nợ từ tiền ghi Có.
- Trạng thái phong tỏa/đóng tài khoản.

Hạn mức hết hạn không xóa dư nợ. Tài khoản bị khóa giao dịch ghi Nợ cũng không nhất thiết ngăn khoản tiền hợp lệ ghi Có dùng để trả nợ, trừ khi có căn cứ hạn chế khác.

## 11. Tiền ghi Có bằng ngoại tệ

Nếu tài khoản thấu chi và khoản tiền ghi Có cùng loại tiền, việc bù trừ thường không cần quy đổi. Nếu khác loại tiền, ngân hàng phải xác định quyền chuyển đổi, tỷ giá, phí và thời điểm áp dụng.

### Ví dụ cùng loại tiền

Tài khoản thấu chi USD âm 2.000 USD nhận 500 USD:

- Dư nợ gốc giảm từ 2.000 USD xuống 1.500 USD.
- Hạn mức USD khả dụng tăng 500 USD nếu không có khoản khác.
- Không quy đổi sang VND chỉ để hiển thị số dư nếu tài khoản và hợp đồng là USD.

### Ví dụ khác loại tiền

Tài khoản thấu chi VND âm 60.000.000 VND nhận 1.000 USD. Nếu hợp đồng và chỉ thị cho phép tự động bán USD để trả nợ, giả sử tỷ giá mua USD là 24.900 VND/USD và phí quy đổi là 50.000 VND:

\[
1.000\times24.900=24.900.000\text{ VND}
\]

\[
24.900.000-50.000=24.850.000\text{ VND}
\]

Số tiền ròng áp dụng giảm nợ là 24.850.000 VND. Dư nợ gốc còn 35.150.000 VND nếu toàn bộ số tiền ròng được phân bổ vào gốc. Nếu hợp đồng yêu cầu thu phí/lãi trước, phần giảm gốc sẽ thấp hơn.

Không tự động đổi tiền chỉ vì ngân hàng có tỷ giá. Cần có điều khoản/ủy quyền, báo giá và thông tin khách hàng chấp thuận theo sản phẩm. Lưu đồng tiền gốc, tỷ giá, thời điểm, phí và số tiền ròng.

## 12. Nhiều tài khoản và phạm vi tự động thu nợ

Thấu chi thường gắn với một tài khoản thanh toán cụ thể. Tiền ghi Có vào tài khoản khác của cùng khách hàng không mặc nhiên được dùng để giảm dư nợ của tài khoản thấu chi.

### Các trường hợp

| Trường hợp | Có tự động bù trừ không? |
|---|---|
| Tiền ghi Có vào đúng tài khoản liên kết thấu chi | Theo cơ chế và điều khoản sản phẩm |
| Tiền vào tài khoản khác cùng CIF | Chỉ khi có quyền/ủy quyền bù trừ chéo và cấu hình phù hợp |
| Tiền vào tài khoản đồng sở hữu | Phải xác định quyền của từng chủ tài khoản và phạm vi cam kết |
| Tiền vào tài khoản công ty liên quan | Không tự dùng để trả nợ của pháp nhân khác nếu không có căn cứ |
| Tiền vào tài khoản tiền gửi đang cầm cố cho nghĩa vụ khác | Kiểm tra quyền ưu tiên và điều kiện giải chấp |
| Tiền vào tài khoản ngoại tệ | Cần kiểm tra cùng loại tiền hoặc quy tắc chuyển đổi được chấp thuận |

Nếu khách hàng có nhiều tài khoản thấu chi, phải xác định thứ tự thu nợ và tài khoản nào được liên kết. Không lấy toàn bộ số dư dương trong CIF để bù trừ mọi khoản vay mà không có quyền hợp lệ.

## 13. Lệnh chuyển tiền bị gửi lại và hai lệnh hợp lệ cùng ghi Nợ

Tài khoản đang sử dụng thấu chi có thể tiếp tục phát sinh giao dịch ghi Nợ. Mỗi lệnh hợp lệ làm tăng mức sử dụng thấu chi; nhưng một lệnh bị gửi lại do timeout không được tạo hiệu ứng lần hai.

### Một lệnh chuyển tiền bị gửi lại

Tài khoản khách hàng đang âm 20.000.000 VND, hạn mức thấu chi 100.000.000 VND. Khách hàng tạo lệnh chuyển 15.000.000 VND cho nhà cung cấp A. Ngân hàng đã xử lý lệnh, nhưng kênh không nhận được phản hồi và gửi lại cùng lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | TRF-OD-001 | TRF-OD-001 |
| Khóa chống gửi trùng | IDEM-OD-001 | IDEM-OD-001 |
| Mã request truyền nhận | REQ-01 | REQ-02 |
| Tài khoản nguồn | OD-ACC-01 | OD-ACC-01 |
| Người hưởng | Nhà cung cấp A | Nhà cung cấp A |
| Số tiền | 15.000.000 VND | 15.000.000 VND |
| Journal ghi Nợ | JRN-OD-001 | Trả trạng thái JRN-OD-001 |
| Tác động thêm lên dư nợ | Một lần 15 triệu | 0 VND |

Sau giao dịch gốc, dư nợ thấu chi tăng từ 20 triệu lên 35 triệu. Retry cùng mã lệnh không làm dư nợ tăng thành 50 triệu.

### Hai lệnh hợp lệ độc lập cùng ghi Nợ một tài khoản

Khách hàng có hai hóa đơn riêng:

- Lệnh TRF-OD-001: chuyển 15.000.000 VND cho nhà cung cấp A.
- Lệnh TRF-OD-002: chuyển 12.000.000 VND cho nhà cung cấp B.

Hai lệnh có mã nghiệp vụ, người hưởng, chứng từ và phê duyệt riêng. Nếu cả hai hợp lệ và còn đủ hạn mức:

| Chỉ tiêu | Trước lệnh | Sau lệnh A | Sau lệnh B |
|---|---:|---:|---:|
| Số dư tài khoản | -20.000.000 | -35.000.000 | -47.000.000 |
| Dư nợ gốc thấu chi | 20.000.000 | 35.000.000 | 47.000.000 |
| Hạn mức còn khả dụng | 80.000.000 | 65.000.000 | 53.000.000 |

Tổng hai lệnh là 27 triệu; dư nợ tăng 27 triệu. Không gộp hoặc loại lệnh B chỉ vì cùng tài khoản nguồn.

### Các dấu hiệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Tài khoản nguồn, người hưởng, số tiền, loại tiền.
- Mục đích, hóa đơn/chứng từ và nội dung thanh toán.
- Thời điểm tạo lệnh và thời điểm xử lý.
- Người lập, người duyệt và quyền sử dụng hạn mức.
- Mã journal, mã clearing và trạng thái đối tác.

Mã request khác nhau không đủ chứng minh có hai lệnh. Ngược lại, hai lệnh nghiệp vụ khác nhau có thể cùng tài khoản nguồn và số tiền; cần xác định nghĩa vụ thực tế và chứng từ.

### Retry của khoản tiền ghi Có

Nguyên tắc tương tự áp dụng cho tiền chuyển đến: nếu cùng một khoản chuyển đến được gửi lại qua mạng do timeout, chỉ ghi Có và giảm dư nợ thấu chi một lần. Nếu có hai khoản chuyển đến độc lập với hai mã tham chiếu tài chính riêng, cả hai được ghi Có và giảm dư nợ tương ứng khi đủ điều kiện.

## 14. Hoàn trả và đảo giao dịch sau khi đã giảm dư nợ

Một khoản tiền ghi Có đã làm giảm dư nợ có thể bị trả lại hoặc đảo theo quy tắc thanh toán. Khi đó ngân hàng phải khôi phục khoản phải thu thấu chi tương ứng, nếu việc đảo hợp lệ và tiền thực tế bị thu hồi.

### Ví dụ khoản chuyển đến bị trả lại

Tài khoản đang âm 60.000.000 VND. Nhận 25.000.000 VND và đã bù trừ, dư nợ còn 35.000.000 VND. Sau đó ngân hàng nhận thông báo trả lại khoản chuyển đến và thực tế phải hoàn 25.000.000 VND:

| Sự kiện | Dư nợ thấu chi |
|---|---:|
| Trước tiền ghi Có | 60.000.000 |
| Sau tiền ghi Có đã quyết toán | 35.000.000 |
| Sau khi khoản tiền bị trả/thu hồi hợp lệ | 60.000.000 |

Việc tăng lại dư nợ không phải một khoản vay mới; đó là đảo hiệu ứng thu nợ do khoản tiền gốc không còn thuộc ngân hàng/khách hàng theo kết quả thanh toán.

### Bút toán đảo minh họa

Nếu khoản ghi Có ban đầu đã giảm phải thu thấu chi:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-OD-REV-01 | Phải thu gốc thấu chi khách hàng | 25.000.000 |  |
| JRN-OD-REV-01 | Tiền thanh toán/nostro |  | 25.000.000 |
| **Tổng** |  | **25.000.000** | **25.000.000** |

Tài khoản đối ứng cụ thể phụ thuộc thời điểm và cơ chế trả lại. Nếu tiền đã được chuyển tiếp hoặc không còn ở nostro, có thể phát sinh tài khoản phải trả/clearing. Không xóa journal gốc; tạo bút toán đảo có tham chiếu để giữ lịch sử.

### Không đảo chỉ vì nhận thông báo chưa xác nhận

Nếu mới có yêu cầu tra soát hoặc thông báo dự kiến trả lại nhưng chưa có kết quả tài chính, không tự tăng dư nợ lần nữa. Phải xác định khoản tiền đã thực sự bị thu hồi hay chưa, trạng thái settlement và quyền ghi nhận tạm thời theo chính sách.

## 15. Phí, lãi, thu nợ tự động và các khoản khấu trừ

Ngoài gốc thấu chi, tài khoản có thể chịu lãi, phí và khoản thu hợp lệ. Việc tự động thu phải đúng biểu phí, hợp đồng và thông báo cho khách hàng.

### Các khoản thường gặp

- Lãi thấu chi trong hạn.
- Lãi quá hạn hoặc khoản phạt theo điều khoản.
- Phí cấp/duy trì hạn mức.
- Phí vượt hạn mức nếu sản phẩm có quy định.
- Phí chuyển tiền, phí giao dịch.
- Phí quản lý hoặc phí thu nợ.

Không tự động cộng mọi khoản phí vào dư nợ gốc. Phải phân loại khoản phải thu, thời điểm đến hạn, cách tính lãi và quy tắc hạn mức.

### Ví dụ khoản ghi Có bị phân bổ nhiều khoản

Khách hàng có:

- Gốc thấu chi: 40.000.000 VND.
- Lãi đến hạn: 800.000 VND.
- Phí hợp lệ đến hạn: 100.000 VND.
- Tiền ghi Có đủ điều kiện: 20.000.000 VND.

Nếu hợp đồng quy định thu phí, lãi, rồi gốc:

- Thu phí 100.000 VND.
- Thu lãi 800.000 VND.
- Thu gốc 19.100.000 VND.
- Gốc còn 20.900.000 VND.

Nếu hệ thống trừ 20 triệu khỏi gốc trước rồi vẫn để nguyên phí/lãi đến hạn, kết quả không đúng thứ tự đã thỏa thuận.

## 16. Quyền phê duyệt và thay đổi cơ chế thu nợ

Tự động giảm dư nợ từ tiền ghi Có là hành vi có tác động đến quyền sử dụng tiền của khách hàng và dư nợ tín dụng. Cần có căn cứ hợp đồng, quyền thiết lập và cơ chế phê duyệt rõ.

| Hành động | Kiểm soát cần có |
|---|---|
| Cấp hạn mức thấu chi | Đúng thẩm quyền, số tiền, thời hạn và tài khoản liên kết |
| Kích hoạt tự động bù trừ | Có điều khoản/ủy quyền và thông báo theo quy định |
| Liên kết tài khoản mới | Xác minh chủ tài khoản, quyền sử dụng và phạm vi thu nợ |
| Thay đổi thứ tự phân bổ | Theo hợp đồng, chính sách và phê duyệt phù hợp |
| Miễn/giảm phí hoặc lãi | Có căn cứ và cấp phê duyệt |
| Cho phép vượt hạn mức | Chỉ khi sản phẩm và cấp có thẩm quyền cho phép; lưu ngoại lệ |
| Tạm dừng tự động thu | Có căn cứ, phạm vi và thời hạn; không xóa nghĩa vụ đã phát sinh |
| Đảo khoản thu nợ | Có chứng cứ giao dịch gốc bị trả/ghi sai và người duyệt |
| Bù trừ chéo nhiều tài khoản | Có quyền pháp lý/ủy quyền và phạm vi tài khoản rõ ràng |

Người vận hành không được tự thay đổi thứ tự phân bổ hoặc bù trừ tiền từ tài khoản khác chỉ để đưa dư nợ về mức mong muốn.

## 17. Trạng thái khoản thấu chi và tiền ghi Có

Trạng thái khoản vay, trạng thái tài khoản và trạng thái khoản tiền đến phải được theo dõi riêng.

| Trạng thái | Ý nghĩa | Hành động nghiệp vụ |
|---|---|---|
| Hạn mức được duyệt | Đã có quyết định cấp | Chưa chắc đã đủ điều kiện sử dụng |
| Hạn mức có hiệu lực | Đã hoàn tất điều kiện kích hoạt | Có thể sử dụng trong phạm vi |
| Đang sử dụng | Tài khoản có dư nợ thấu chi | Tính lãi và theo dõi hạn mức |
| Có tiền ghi Có đang chờ | Chưa xác định khoản tiền đã đủ điều kiện bù trừ | Chờ trạng thái thanh toán/xác minh |
| Tiền ghi Có đủ điều kiện | Khoản tiền được ghi nhận có hiệu lực | Thực hiện phân bổ theo waterfall |
| Đã giảm gốc | Phần tiền được phân bổ vào dư nợ gốc | Cập nhật dư nợ và hạn mức |
| Đã tất toán gốc | Dư nợ gốc bằng 0 | Phần tiền thừa thành số dư tiền gửi nếu có |
| Hạn mức bị đình chỉ/hết hạn | Không cho sử dụng mới theo quyết định | Tiếp tục theo dõi và thu nợ dư nợ hiện hữu |
| Đang tra soát | Có sai lệch hoặc giao dịch chưa rõ | Giữ mã tham chiếu, không ghi nhận trùng |
| Đã trả lại/đảo | Khoản tiền ghi Có bị thu hồi hợp lệ | Khôi phục khoản phải thu theo bút toán đảo |
| Đã đóng | Không còn hoạt động và nghĩa vụ đã xử lý | Lưu lịch sử và đối soát cuối |

## 18. Đối soát cuối ngày

Đối soát phải giải thích được số dư âm đầu ngày, các giao dịch ghi Nợ sử dụng thấu chi, tiền ghi Có, phân bổ phí/lãi/gốc, dư nợ cuối ngày và hạn mức còn khả dụng.

### Dữ liệu cần đối chiếu

1. Hạn mức thấu chi được duyệt, có hiệu lực và ngày hết hạn.
2. Tài khoản thanh toán liên kết và quyền tự động bù trừ.
3. Dư nợ gốc đầu ngày.
4. Các giao dịch ghi Nợ làm tăng sử dụng thấu chi.
5. Các khoản tiền ghi Có đã quyết toán.
6. Khoản ghi Có pending, phong tỏa hoặc bị hạn chế.
7. Lãi/phí đến hạn và thứ tự phân bổ.
8. Số tiền được áp dụng vào gốc, lãi và phí.
9. Bút toán giảm dư nợ và bút toán đảo/hoàn trả.
10. Dư nợ gốc cuối ngày.
11. Hạn mức đã sử dụng, khoản đặt chỗ và phần khả dụng.
12. Lãi dự thu/lãi đến hạn theo ngày giá trị.
13. Các lệnh chuyển đi bị gửi lại và hai lệnh độc lập cùng ghi Nợ.
14. Các khoản tiền đến bị gửi lại hoặc có tham chiếu trùng.
15. Tài khoản thanh toán/nostro/clearing đối ứng.

### Câu hỏi đối soát

- Mọi khoản tiền ghi Có đủ điều kiện đã được áp dụng đúng tài khoản chưa?
- Khoản pending/phong tỏa có bị dùng nhầm để trả thấu chi không?
- Thứ tự phí, lãi và gốc có đúng hợp đồng không?
- Dư nợ gốc giảm có khớp số tiền phân bổ vào gốc không?
- Hạn mức khả dụng có được cập nhật sau khi giảm gốc không?
- Có khoản ghi Có nào bị xử lý hai lần do retry không?
- Có hai khoản ghi Có độc lập bị gộp nhầm không?
- Có hai lệnh chuyển đi độc lập cùng ghi Nợ nhưng bị bỏ sót một lệnh không?
- Lệnh chuyển đi retry có tạo thêm một khoản sử dụng thấu chi không?
- Khoản tiền bị trả lại có được đảo đúng một lần không?
- Lãi có được tính theo đúng số dư và ngày giá trị không?
- Dư nợ trên sổ cái có khớp số dư tài khoản âm và sổ chi tiết thấu chi không?

### Công thức cầu nối dư nợ

Trong mô hình đơn giản chỉ xét gốc:

\[
\begin{aligned}
\text{Dư nợ cuối kỳ}={}&
\text{Dư nợ đầu kỳ}\\
&+\text{Giao dịch ghi Nợ làm tăng thấu chi}\\
&-\text{Tiền ghi Có đã phân bổ vào gốc}\\
&+\text{Khoản đảo thu nợ hợp lệ}
\end{aligned}
\]

Lãi/phí phải theo dõi riêng hoặc cộng vào dư nợ theo điều khoản. Không dùng tổng tiền ghi Có làm số giảm gốc nếu một phần đã được phân bổ vào phí/lãi hoặc bị phong tỏa.

## 19. Tải cao, giao dịch đồng thời và giao dịch chưa rõ kết quả

Khi nhiều giao dịch ghi Nợ và ghi Có đến cùng lúc, số dư và hạn mức có thể thay đổi liên tục. Nếu hai lệnh chi cùng kiểm tra trên một số dư cũ, ngân hàng có thể chấp nhận vượt hạn mức. Nếu một khoản tiền đến bị xử lý hai lần, dư nợ có thể giảm sai hoặc tạo số dư dương không có thật.

### Độ trễ cần đo

- Thời gian ghi nhận khoản tiền đến và xác định trạng thái đủ điều kiện.
- Thời gian áp dụng thứ tự thu phí/lãi/gốc.
- Thời gian cập nhật dư nợ và hạn mức khả dụng.
- Thời gian phản hồi lệnh chi sử dụng thấu chi.
- Thời gian tra cứu trạng thái lệnh chuyển đi/đến bị timeout.
- Thời gian xử lý reversal/return.
- Thời gian đối chiếu sổ chi tiết thấu chi với tài khoản thanh toán và clearing.

SLA cần tách thời gian xử lý nội bộ với thời gian phụ thuộc ngân hàng gửi/nhận và mạng thanh toán. Ví dụ minh họa, sau khi khoản tiền ghi Có đã được xác nhận đủ điều kiện, cập nhật dư nợ và hạn mức nội bộ có thể đặt mục tiêu P95 không quá 2 giây, P99 không quá 5 giây ở tải mục tiêu. Đây là ngưỡng ví dụ, không phải chuẩn chung.

### Hai lệnh ghi Nợ đồng thời

Hạn mức thấu chi còn khả dụng 20.000.000 VND. Hai lệnh độc lập cùng đến:

- Lệnh A: 15.000.000 VND.
- Lệnh B: 10.000.000 VND.

Tổng yêu cầu 25 triệu vượt khả dụng 20 triệu. Nếu A được chấp nhận và ghi nhận trước, phần khả dụng còn 5 triệu; B phải bị từ chối, chờ hoặc xử lý một phần nếu sản phẩm cho phép và có phê duyệt. Không thể chấp nhận cả hai dựa trên cùng mức khả dụng cũ.

Nếu B là retry của chính lệnh A, hệ thống trả trạng thái A và không tăng dư nợ thêm.

### Giao dịch chưa rõ kết quả sau timeout

Khi khách hàng gửi lệnh chi nhưng kênh timeout:

1. Giữ mã lệnh nghiệp vụ và khóa chống gửi trùng.
2. Tra cứu trạng thái journal ghi Nợ, clearing và người hưởng.
3. Nếu lệnh đã xử lý, trả trạng thái gốc; không gửi lại như giao dịch mới.
4. Nếu lệnh chưa xử lý và chưa có hiệu ứng tài chính, tiếp tục theo quy trình.
5. Nếu chưa xác định được trạng thái, giữ ngoại lệ và tra soát; không giải phóng khoản đặt chỗ hoặc ghi Nợ lần hai một cách tùy tiện.

Khi khoản tiền ghi Có timeout:

1. Tra cứu mã tham chiếu chuyển đến và trạng thái settlement.
2. Kiểm tra khoản ghi Có đã được ghi sổ và đã phân bổ vào dư nợ chưa.
3. Nếu đã phân bổ, lần gửi lại chỉ trả kết quả gốc.
4. Nếu chưa quyết toán, không tự giảm dư nợ.
5. Nếu tiền đã bị trả lại, thực hiện bút toán đảo theo kết quả tài chính.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| OD-CR-01 | Tài khoản đang âm do sử dụng thấu chi | Thể hiện số dư âm, dư nợ gốc, hạn mức đã dùng và phần khả dụng |
| OD-CR-02 | Nhận khoản chuyển đến đủ điều kiện | Tự động áp dụng vào nghĩa vụ thấu chi theo điều khoản |
| OD-CR-03 | Khoản tiền đến còn pending | Không giảm dư nợ chính thức trước thời điểm đủ điều kiện |
| OD-CR-04 | Tiền ghi Có một phần | Dư nợ giảm đúng phần được phân bổ; số dư vẫn âm nếu chưa tất toán |
| OD-CR-05 | Tiền ghi Có lớn hơn dư nợ | Tất toán dư nợ và ghi phần thừa thành tiền gửi dương |
| OD-CR-06 | Có phí/lãi đến hạn | Phân bổ theo đúng thứ tự trong hợp đồng; tách phần trả phí/lãi và gốc |
| OD-CR-07 | Khoản tiền bị phong tỏa | Chỉ dùng phần đủ điều kiện bù trừ; không dùng phần bị hạn chế khi thiếu căn cứ |
| OD-CR-08 | Tiền vào tài khoản khác cùng CIF | Chỉ bù trừ khi có quyền/ủy quyền và liên kết hợp lệ |
| OD-CR-09 | Tài khoản đồng sở hữu/bên thứ ba | Kiểm tra quyền của chủ tài khoản và phạm vi bù trừ trước khi thu |
| OD-CR-10 | Tiền ghi Có khác loại tiền | Chỉ quy đổi khi được phép; lưu tỷ giá, thời điểm, phí và số tiền ròng |
| OD-CR-11 | Ngày giá trị khác ngày ghi sổ | Tính lãi theo đúng quy tắc ngày giá trị/ngày ghi sổ của hợp đồng |
| OD-CR-12 | Tiền ghi Có giảm gốc | Cập nhật dư nợ và hạn mức khả dụng đúng số tiền đã phân bổ vào gốc |
| OD-CR-13 | Dư nợ gốc bằng 0 | Tiền ghi Có tiếp theo thành số dư dương; hạn mức không vượt mức được cấp |
| OD-CR-14 | Hạn mức hết hạn/đình chỉ | Tiền đến vẫn được xử lý nghĩa vụ hiện hữu theo căn cứ; không tự mở lại quyền sử dụng |
| OD-CR-15 | Ghi Có bị trả lại/đảo hợp lệ | Khôi phục khoản phải thu đúng số tiền và một lần, có tham chiếu journal gốc |
| OD-CR-16 | Chỉ có thông báo trả lại chưa xác nhận | Không đảo dư nợ trước khi có căn cứ tài chính |
| OD-CR-17 | Một lệnh chuyển đi bị gửi lại | Chỉ ghi Nợ và tăng dư nợ thấu chi một lần |
| OD-CR-18 | Hai lệnh chuyển đi độc lập | Ghi nhận riêng nếu có nghĩa vụ/chứng từ/phê duyệt riêng và đủ hạn mức |
| OD-CR-19 | Một khoản chuyển đến bị gửi lại | Chỉ ghi Có và giảm dư nợ một lần |
| OD-CR-20 | Hai khoản chuyển đến độc lập | Cả hai được ghi Có và giảm dư nợ theo số tiền đủ điều kiện |
| OD-CR-21 | Hai lệnh chi đồng thời | Tổng mức sử dụng không vượt phần hạn mức khả dụng |
| OD-CR-22 | Thu nợ tự động | Có căn cứ hợp đồng/ủy quyền, đúng tài khoản, đúng thứ tự và phạm vi |
| OD-CR-23 | Đối soát cuối ngày | Dư nợ đầu kỳ, ghi Nợ, ghi Có phân bổ, đảo và dư nợ cuối kỳ khớp |
| OD-CR-24 | Tải cao | P95/P99 đạt SLA; không ghi giảm/tăng dư nợ trùng và không vượt hạn mức |
| OD-CR-25 | Giao dịch chưa rõ kết quả | Có mã tham chiếu, người phụ trách và thời hạn; tra cứu journal/settlement trước retry |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — tiền ghi Có giảm gốc một phần**

- Tài khoản đang âm 60.000.000 VND; hạn mức 100.000.000 VND; nhận 25.000.000 VND đủ điều kiện, không có phí/lãi.
- Kết quả đạt: dư nợ còn 35.000.000 VND; hạn mức khả dụng tăng từ 40.000.000 lên 65.000.000 VND; số dư tài khoản còn -35.000.000 VND.

**Tình huống 2 — tiền ghi Có vượt dư nợ**

- Tài khoản âm 60.000.000 VND; nhận 80.000.000 VND đủ điều kiện.
- Kết quả đạt: tất toán 60.000.000 VND gốc; ghi Có 20.000.000 VND thành số dư tiền gửi dương; không ghi giảm dư nợ quá 60 triệu.

**Tình huống 3 — phân bổ phí, lãi, gốc**

- Gốc 60.000.000 VND; lãi đến hạn 1.000.000 VND; phí 200.000 VND; tiền đến 25.000.000 VND; thứ tự thu phí, lãi, gốc.
- Kết quả đạt: phí 200.000 VND, lãi 1.000.000 VND, gốc giảm 23.800.000 VND; gốc còn 36.200.000 VND.

**Tình huống 4 — khoản ghi Có bị phong tỏa một phần**

- Tài khoản âm 60.000.000 VND; tiền đến 30.000.000 VND, trong đó 10.000.000 VND bị phong tỏa hợp lệ.
- Kết quả đạt: chỉ 20.000.000 VND bù trừ; dư nợ còn 40.000.000 VND.

**Tình huống 5 — retry một lệnh chuyển đi**

- Tài khoản âm 20.000.000 VND; lệnh 15.000.000 VND đã xử lý; khách hàng gửi lại cùng mã nghiệp vụ do timeout.
- Kết quả đạt: dư nợ là 35.000.000 VND, không tăng lên 50.000.000 VND.

**Tình huống 6 — hai lệnh chuyển đi độc lập**

- Tài khoản âm 20.000.000 VND; hai lệnh riêng 15.000.000 và 12.000.000 VND, hai người hưởng/chứng từ riêng; hạn mức 100.000.000 VND.
- Kết quả đạt: nếu cả hai hợp lệ, dư nợ tăng lên 47.000.000 VND; hạn mức còn 53.000.000 VND.

**Tình huống 7 — khoản ghi Có đã bù trừ nhưng bị trả lại**

- Tài khoản âm 60.000.000 VND; tiền đến 25.000.000 VND đã giảm dư nợ còn 35.000.000 VND; sau đó khoản tiền bị thu hồi hợp lệ.
- Kết quả đạt: đảo bút toán có tham chiếu; dư nợ trở lại 60.000.000 VND đúng một lần.

## 21. Checklist rà soát tiền ghi Có tự động giảm dư nợ

Khi kiểm tra một khoản tiền đến tài khoản đang thấu chi, cần xác nhận:

1. Tài khoản có đang sử dụng thấu chi và hợp đồng còn hiệu lực không?
2. Hạn mức được cấp, dư nợ gốc và hạn mức khả dụng hiện tại là bao nhiêu?
3. Tài khoản nhận tiền có phải tài khoản liên kết với thấu chi không?
4. Hợp đồng có quyền tự động bù trừ/thu nợ từ khoản tiền ghi Có này không?
5. Khoản tiền đã quyết toán và đủ điều kiện sử dụng chưa?
6. Có phần tiền nào đang phong tỏa, ký quỹ hoặc bị hạn chế không?
7. Tiền cùng loại với dư nợ hay cần quy đổi ngoại tệ?
8. Tỷ giá, phí và thời điểm áp dụng đã được xác nhận chưa?
9. Thứ tự phân bổ phí, lãi và gốc là gì?
10. Phần tiền thực sự được áp dụng vào gốc là bao nhiêu?
11. Dư nợ gốc, lãi/phí còn lại và hạn mức khả dụng sau phân bổ là bao nhiêu?
12. Ngày ghi sổ và ngày giá trị có ảnh hưởng đến tính lãi không?
13. Khoản ghi Có có bị gửi lại do timeout hoặc đã được ghi nhận trước đó không?
14. Có hai khoản ghi Có độc lập cần được xử lý riêng không?
15. Nếu là lệnh chuyển đi, đó là retry cùng lệnh hay hai nghĩa vụ độc lập cùng ghi Nợ?
16. Có khoản tiền nào bị trả lại/đảo sau khi đã bù trừ không?
17. Bút toán thu nợ và bút toán đảo có tham chiếu đầy đủ không?
18. Số dư tài khoản, dư nợ thấu chi và sổ cái có khớp sau đối soát không?
19. Hạn mức có bị hết hạn/đình chỉ khiến phần còn lại không thể sử dụng không?
20. Ngoại lệ chưa rõ có người phụ trách và thời hạn xử lý không?

Tiền ghi Có chỉ làm giảm dư nợ thấu chi khi khoản tiền đã đủ điều kiện, được áp dụng đúng tài khoản và phân bổ theo hợp đồng. Ngân hàng phải thể hiện rõ **phần tiền trả phí, phần trả lãi, phần giảm gốc, số dư tài khoản sau bù trừ và hạn mức còn khả dụng**. Một lệnh chuyển bị gửi lại chỉ tạo một hiệu ứng tài chính; hai lệnh độc lập hợp lệ phải được ghi nhận riêng và cùng chịu kiểm soát số dư/hạn mức.
