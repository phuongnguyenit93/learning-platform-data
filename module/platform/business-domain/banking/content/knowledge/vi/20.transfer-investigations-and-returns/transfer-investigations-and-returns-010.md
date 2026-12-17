# Đóng tra soát khi kết quả đến muộn hoặc mâu thuẫn

Tra soát chuyển tiền chỉ được kết thúc khi ngân hàng xác định được kết quả của giao dịch gốc bằng bằng chứng phù hợp với từng chặng thanh toán, đã xử lý đúng số dư và bút toán, đồng thời thông báo kết quả cho khách hàng. Kết quả đến sau thời hạn cam kết hoặc các bên gửi thông tin không thống nhất không tự làm giao dịch thành công hay thất bại.

Cần tách hai trạng thái thường bị nhầm lẫn:

- **Trạng thái hồ sơ tra soát:** đang xác minh, chờ phản hồi, đã đóng hành chính, đã đóng cuối cùng hoặc mở lại.
- **Trạng thái tài chính của giao dịch:** đã ghi nợ, đang thanh toán, đã quyết toán, đã ghi có người thụ hưởng, bị trả lại, đã hoàn tiền hoặc chưa xác định.

Hồ sơ có thể được đóng hành chính theo quy trình khi đã hết thời hạn theo dõi hoặc đã chuyển trách nhiệm xử lý sang đầu mối khác. Tuy nhiên, nếu tiền vẫn chưa xác định được vị trí hoặc bút toán chưa khớp, ngoại lệ tài chính phải tiếp tục được theo dõi. Không được dùng việc đóng hồ sơ để xóa khoản phải thu, khoản treo, khoản tiền đang chuyển hoặc trách nhiệm đối soát.

## 1. Phạm vi và đối tượng của một hồ sơ tra soát

Một hồ sơ tra soát phải liên kết với một giao dịch gốc cụ thể. Hồ sơ có thể phát sinh do khách hàng không nhận được tiền, tài khoản nguồn đã bị ghi nợ nhưng chưa rõ kết quả, ngân hàng nhận báo đã ghi có trong khi hệ thống gửi báo thất bại, hoặc tiền hoàn về không đủ.

Thông tin nhận diện tối thiểu:

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Giao dịch gốc | Mã giao dịch nội bộ, mã lệnh của kênh, mã tham chiếu thanh toán, UETR hoặc mã theo dõi tương đương nếu tuyến hỗ trợ. |
| Khách hàng | CIF, chủ tài khoản nguồn, người khởi tạo/phê duyệt và thông tin liên hệ đã xác minh. |
| Tài khoản | Tài khoản nguồn, tài khoản thụ hưởng, ngân hàng gửi/nhận, đồng tiền và quốc gia nếu là chuyển quốc tế. |
| Giá trị | Số tiền gốc, phí, tỷ giá, số tiền dự kiến nhận, ngày ghi nợ và ngày giá trị. |
| Chuỗi thanh toán | Hệ thống/tuyến sử dụng, ngân hàng trung gian, mã tham chiếu từng chặng và trạng thái gần nhất. |
| Nội dung tra soát | Lý do, câu hỏi cần xác minh, phạm vi tiền đang tranh chấp và ngày mở hồ sơ. |
| Quản lý hồ sơ | Đơn vị xử lý, người phụ trách, cấp phê duyệt, thời hạn phản hồi và lịch sử chuyển giao. |

Một hồ sơ có thể chứa nhiều thông điệp hỏi đáp và nhiều bằng chứng. Không tạo hồ sơ mới mỗi khi khách hàng gọi lại hoặc ngân hàng gửi lại yêu cầu cùng nội dung. Nếu có hai giao dịch gốc độc lập, phải có hai hồ sơ riêng hoặc hai nhánh liên kết rõ ràng để không gộp kết quả và số tiền.

## 2. Phân biệt thời hạn phản hồi với kết quả cuối cùng

Thời hạn phản hồi là mốc quản lý dịch vụ hoặc mốc nhắc việc giữa các ngân hàng. Nó không phải bằng chứng về việc tiền đã được chuyển, đã được ghi có hay đã được hoàn.

| Mốc | Ý nghĩa nghiệp vụ | Điều không được suy diễn |
|---|---|---|
| Hết SLA phản hồi | Bên được hỏi chưa trả lời trong thời gian cam kết/nội bộ. | Không có nghĩa giao dịch thất bại hoặc tiền đã mất. |
| Đã gửi nhắc/tra soát cấp cao | Ngân hàng tiếp tục yêu cầu cập nhật. | Không có nghĩa bên kia đã chấp thuận. |
| Bên nhận xác nhận đã nhận câu hỏi | Thông điệp tra soát được tiếp nhận. | Không có nghĩa kết quả giao dịch gốc đã được xác minh. |
| Bên nhận báo đã xử lý | Có phản hồi về hành động xử lý. | Phải xác định hành động là ghi có, giữ tiền, từ chối hay khởi tạo trả lại. |
| Có xác nhận quyết toán | Nghĩa vụ giữa các bên trong tuyến được quyết toán theo cơ chế áp dụng. | Không nhất thiết chứng minh tài khoản người thụ hưởng đã được ghi có. |
| Có xác nhận ghi có | Ngân hàng thụ hưởng xác nhận đã ghi có tài khoản đích. | Cần đối chiếu đúng người nhận, số tiền, đồng tiền và giao dịch gốc. |
| Tiền hoàn thực tế về | Ngân hàng gửi nhận được tiền hoàn và xác định được giao dịch liên quan. | Không được ghi có khách hàng vượt số tiền thực nhận nếu không có căn cứ bù phần thiếu. |

Nếu hết SLA mà chưa có bằng chứng cuối cùng, trạng thái tài chính phải là chưa xác định/đang tra soát. Ngân hàng có thể đóng một tác vụ hoặc chuyển cấp xử lý theo quy trình, nhưng không được đánh dấu giao dịch đã hoàn tất về mặt tiền.

## 3. Hai cấp độ đóng hồ sơ

Để tránh nhầm lẫn, ngân hàng cần định nghĩa rõ hai hình thức kết thúc.

### 3.1. Đóng hành chính

Đóng hành chính là kết thúc một vòng xử lý tại đơn vị hoặc theo thời hạn quản lý, ví dụ đã gửi đủ yêu cầu, đã nhắc theo quy trình nhưng chưa nhận được phản hồi. Hồ sơ phải ghi rõ lý do đóng, bằng chứng đã có, bên đang giữ trách nhiệm tiếp theo và việc còn tồn tại.

Đóng hành chính không được:
- Chuyển giao dịch chưa rõ thành thành công hoặc thất bại.
- Xóa khoản treo, khoản phải thu hoặc khoản chờ hoàn.
- Ghi có khách hàng một khoản tiền chưa nhận.
- Xóa bút toán ghi nợ ban đầu.
- Giải phóng khoản giữ tiền nếu chưa có căn cứ.
- Ngừng đối soát hoặc bỏ lịch nhắc/giám sát đối với số tiền còn chưa rõ.

Nếu ngân hàng dùng trạng thái đóng hành chính, phải có trạng thái tài chính độc lập như chưa xác định, đang chờ tiền hoàn hoặc chờ xác nhận ghi có. Đơn vị chịu trách nhiệm theo dõi ngoại lệ tài chính phải được chỉ định rõ.

### 3.2. Đóng cuối cùng

Chỉ đóng cuối cùng khi đã có đủ bằng chứng để kết luận một trong các kết quả:
- Giao dịch đã hoàn tất và tài khoản thụ hưởng được ghi có đúng.
- Giao dịch bị từ chối trước khi phát sinh thanh toán và khoản giữ/ghi nợ đã được giải phóng hoặc hoàn đúng.
- Giao dịch bị trả lại và tiền hoàn đã về, đã được hạch toán đúng.
- Giao dịch được hoàn một phần, phần còn lại đã được giải quyết hoặc được ghi nhận rõ là khoản tranh chấp/thiếu hụt còn mở theo thẩm quyền.
- Yêu cầu của khách hàng không có căn cứ hoặc không thể thực hiện, đã có kết luận và thông báo phù hợp; mọi nghĩa vụ tài chính vẫn được theo dõi riêng nếu chưa kết thúc.

Không đặt trạng thái “đã đóng cuối cùng” chỉ dựa trên việc không nhận thêm phản hồi, hết SLA, hoặc một thông điệp không xác định được giao dịch gốc.

## 4. Bằng chứng nào đủ để kết luận?

Bằng chứng phải phù hợp với câu hỏi cần xác minh. Thông điệp chấp nhận lệnh có thể chứng minh tuyến đã nhận lệnh, nhưng không nhất thiết chứng minh người thụ hưởng đã nhận tiền. Sao kê tài khoản nguồn chứng minh ghi nợ nhưng không tự chứng minh ngân hàng nhận đã ghi có.

| Câu hỏi cần xác minh | Bằng chứng phù hợp |
|---|---|
| Ngân hàng đã nhận chỉ thị của khách hàng chưa? | Nhật ký tiếp nhận, nội dung lệnh, xác thực và phê duyệt của khách hàng. |
| Tài khoản nguồn đã bị ghi nợ chưa? | Sổ phụ tài khoản, mã bút toán, ngày ghi sổ và số tiền thực tế. |
| Lệnh đã được gửi vào tuyến chưa? | Nhật ký gửi, mã tham chiếu ngoài và xác nhận tiếp nhận của hệ thống thanh toán/ngân hàng đại lý. |
| Nghĩa vụ liên ngân hàng đã quyết toán chưa? | Báo cáo/trạng thái quyết toán có thẩm quyền của tuyến và đối chiếu tài khoản thanh toán liên ngân hàng. |
| Ngân hàng thụ hưởng đã ghi có chưa? | Xác nhận của ngân hàng thụ hưởng gắn với đúng mã tham chiếu, tài khoản, số tiền, đồng tiền và thời điểm; bằng chứng sổ tài khoản theo mức được phép chia sẻ. |
| Tiền đã được trả lại chưa? | Xác nhận trả lại và bút toán/ghi có thực tế tại ngân hàng gửi; đối chiếu tài khoản nostro hoặc tài khoản nhận tiền hoàn. |
| Phí bị khấu trừ bao nhiêu? | Thông báo phí của ngân hàng trung gian/thụ hưởng và số tiền thực nhận trong sao kê đối ứng. |
| Giao dịch bị gửi trùng hay có hai chỉ thị riêng? | Mã chỉ thị gốc, bằng chứng xác nhận từng lệnh, trạng thái từng giao dịch và hai bộ bút toán nếu là hai lệnh độc lập. |

Không dùng một thứ tự bằng chứng duy nhất cho mọi tình huống. Nguồn có thẩm quyền phụ thuộc sự kiện: hệ thống thanh toán xác nhận trạng thái trên tuyến; ngân hàng thụ hưởng xác nhận việc ghi có tài khoản; sổ kế toán và sao kê đối ứng xác nhận tiền thực tế về ngân hàng gửi. Cần đối chiếu các nguồn này thay vì chọn một thông điệp bất kỳ để đóng hồ sơ.

## 5. Xử lý kết quả đến muộn sau khi hồ sơ đã đóng

Kết quả muộn có thể đến sau khi hồ sơ đã đóng hành chính, sau khi khách hàng đã được thông báo hoặc sau khi giao dịch đã được hạch toán theo trạng thái tạm thời. Ngân hàng cần tiếp nhận kết quả muộn như một sự kiện mới gắn với hồ sơ gốc.

Quy trình:
1. Xác minh nguồn gửi, tính xác thực, mã tham chiếu và thời điểm của kết quả muộn.
2. Đối chiếu với giao dịch gốc, hồ sơ tra soát, các phản hồi trước đó và bút toán hiện tại.
3. Xác định kết quả muộn bổ sung bằng chứng hay mâu thuẫn với kết luận đã đóng.
4. Nếu hồ sơ chỉ đóng hành chính, mở lại hoặc tiếp tục hồ sơ theo quy tắc; giữ nguyên lịch sử đóng trước đó.
5. Nếu hồ sơ đã đóng cuối cùng, tạo sự kiện mở lại/điều chỉnh có phê duyệt; không sửa hoặc xóa lịch sử kết luận cũ.
6. Kiểm tra tác động số dư, khoản treo, phí, tỷ giá và bút toán; chỉ ghi nhận điều chỉnh khi có căn cứ.
7. Cập nhật khách hàng và các đơn vị liên quan nếu kết quả làm thay đổi thông tin đã thông báo.
8. Đóng lại sau khi đối chiếu đầy đủ và lưu lý do mở lại.

Ví dụ, hồ sơ đã đóng hành chính với kết luận “chưa nhận được phản hồi từ ngân hàng thụ hưởng”. Vài ngày sau ngân hàng thụ hưởng xác nhận đã ghi có. Ngân hàng gửi phải xác minh mã giao dịch, số tiền, tài khoản đích và ngày ghi có. Nếu khớp, cập nhật kết quả tài chính thành đã ghi có; không tạo bút toán ghi có mới vào tài khoản nguồn vì giao dịch gốc đã được ghi nợ đúng.

Nếu kết quả muộn cho biết tiền đã bị trả lại, ngân hàng phải tìm bút toán nhận tiền hoàn. Chỉ khi tiền thực tế đã về mới ghi có lại khách hàng. Nếu tiền chưa về, trạng thái là chờ tiền hoàn và tiếp tục đối soát.

## 6. Xử lý kết quả mâu thuẫn giữa các bên

Mâu thuẫn có thể xảy ra khi ngân hàng gửi báo lệnh thất bại, ngân hàng trung gian báo đã chuyển tiếp, ngân hàng thụ hưởng báo đã ghi có, hoặc báo cáo quyết toán không khớp sổ phụ. Không được tự chọn phản hồi đến sau cùng hoặc phản hồi thuận lợi nhất để kết luận.

| Mâu thuẫn | Nguy cơ | Hướng xử lý |
|---|---|---|
| Ngân hàng gửi báo thất bại, ngân hàng nhận báo đã ghi có | Ghi có người nhận nhưng khách hàng được hoàn tiền, gây chi trả hai lần. | Kiểm tra mã giao dịch, phản hồi tuyến, ngày ghi có và bút toán hai phía; không hoàn nguồn khi chưa xác định tiền thực tế. |
| Hệ thống thanh toán báo chấp nhận, ngân hàng thụ hưởng báo không tìm thấy | Lệnh có thể đang ở khâu trung gian, bị treo hoặc mã tra cứu không khớp. | Tra cứu từng chặng và mã tham chiếu; yêu cầu ngân hàng nhận tìm kiếm theo thông tin bổ sung. |
| Ngân hàng thụ hưởng báo đã ghi có, sổ đối ứng chưa thấy quyết toán | Có thể lệch thời điểm, hạch toán hoặc báo cáo chưa cập nhật. | Xác minh nguồn và thời điểm của xác nhận ghi có; đối chiếu quyết toán, tài khoản thanh toán và ngày giá trị. |
| Ngân hàng nhận báo đã trả lại, ngân hàng gửi chưa nhận tiền | Tiền có thể đang chuyển hoàn hoặc bị khấu trừ phí. | Theo dõi thông điệp trả lại và tài khoản nostro; chưa ghi có khách hàng trước khi tiền về. |
| Số tiền phản hồi khác số tiền gốc | Có thể do phí, quy đổi, hoàn một phần hoặc sai giao dịch. | Tách số tiền gốc, phí, tỷ giá và số thực nhận; yêu cầu giải trình chênh lệch. |
| Cùng mã tham chiếu nhưng hai kết quả khác nhau | Có thể sai dữ liệu, tái sử dụng mã hoặc thông điệp sửa đổi. | Xác minh mã gốc, phiên bản, thời gian, ngân hàng gửi và định danh từng thông điệp. |
| Hai mã khác nhau nhưng một khoản tiền | Có thể là retry, mã tham chiếu từng chặng hoặc hai giao dịch riêng. | Đối chiếu chỉ thị khách hàng và bút toán; không suy ra hai lần ghi nợ chỉ từ hai mã. |

Khi chưa giải quyết được mâu thuẫn, hồ sơ phải chuyển trạng thái “chờ xác minh xung đột”. Không tự đảo bút toán, ghi có lần hai, giải phóng khoản giữ hoặc đóng cuối cùng.

## 7. Quy tắc ưu tiên và đối chiếu bằng chứng

Để xử lý mâu thuẫn, nhân viên cần so sánh cùng một sự kiện trên cùng một giao dịch, tránh đối chiếu nhầm mã của các chặng hoặc các lệnh khác nhau.

Các điểm cần kiểm tra:
- Mã lệnh khách hàng và mã giao dịch gốc.
- Mã tham chiếu hệ thống thanh toán, UETR hoặc mã theo dõi từng chặng.
- Tài khoản nguồn và tài khoản thụ hưởng.
- Số tiền và đồng tiền ở từng chặng.
- Ngày/giờ tiếp nhận, gửi, quyết toán, ghi có và trả lại.
- Ngân hàng phát hành phản hồi và vai trò của ngân hàng đó.
- Trạng thái thông điệp: tiếp nhận, chấp nhận, từ chối, trả lại, sửa đổi hay thông báo cuối.
- Phiên bản thông điệp và quan hệ thay thế nếu có.
- Bút toán nguồn, tài khoản thanh toán liên ngân hàng, tài khoản trung gian và bút toán người nhận nếu được xác minh.

Phải phân biệt xác nhận kỹ thuật với kết quả tài chính. Một thông điệp được nhận không đồng nghĩa lệnh được chấp nhận; lệnh được chấp nhận không đồng nghĩa đã quyết toán; đã quyết toán không luôn đồng nghĩa người thụ hưởng đã được ghi có; yêu cầu trả lại được gửi không đồng nghĩa tiền hoàn đã về.

Nếu hai nguồn có thẩm quyền đưa ra kết quả khác nhau, đơn vị tra soát cần yêu cầu xác nhận bổ sung hoặc đối chiếu trực tiếp qua kênh ngân hàng đại lý/hệ thống thanh toán. Trong thời gian đó, giữ nguyên các bút toán đã có căn cứ, đánh dấu phần chưa xác định và ngăn xử lý lặp.

## 8. Tác động đến số dư và bút toán trong từng tình huống

Đóng tra soát không tự tạo bút toán. Bút toán phải phản ánh sự kiện tiền thực tế và chính sách kế toán được phê duyệt.

### 8.1. Tài khoản nguồn đã ghi nợ, kết quả tuyến chưa rõ

Ví dụ khách hàng chuyển 10.000.000 đồng. Tài khoản nguồn đã bị ghi nợ nhưng ngân hàng chưa xác định ngân hàng nhận đã ghi có hay chưa.

| Chỉ tiêu | Tác động |
|---|---|
| Số dư sổ tài khoản nguồn | Đã giảm 10.000.000 đồng theo bút toán gốc. |
| Số dư khả dụng | Đã giảm theo bút toán ghi nợ; không giảm thêm vì mở hồ sơ tra soát. |
| Tài khoản đối ứng/đang chuyển | Theo dõi khoản thanh toán theo trạng thái tuyến và sơ đồ kế toán. |
| Hồ sơ tra soát | Chưa xác định; không kết luận thành công/thất bại chỉ do hết SLA. |

Không ghi có lại 10.000.000 đồng cho khách hàng chỉ vì ngân hàng chưa nhận phản hồi. Nếu tiền sau đó được trả lại, ghi nhận khoản hoàn theo số thực nhận và bút toán liên kết với giao dịch gốc.

### 8.2. Nhận xác nhận muộn rằng người thụ hưởng đã được ghi có

Nếu xác nhận hợp lệ cho thấy tài khoản thụ hưởng đã được ghi có đúng, ngân hàng cập nhật trạng thái giao dịch và đóng cuối cùng khi bút toán nguồn/đối ứng khớp. Không ghi nợ khách hàng lần nữa, không ghi có thêm vào tài khoản người nhận và không tạo một khoản thanh toán mới.

### 8.3. Nhận tiền hoàn thực tế

Giả sử giao dịch gốc 10.000.000 đồng bị trả lại và ngân hàng nhận được đủ 10.000.000 đồng. Bút toán minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền hoàn về tài khoản đối ứng | Nostro/tài khoản thanh toán nhận tiền hoàn: 10.000.000 | Khoản phải thu/đối ứng giao dịch gốc: 10.000.000 |
| Ghi có lại khách hàng | Khoản phải trả hoàn tiền: 10.000.000 | Tiền gửi khách hàng: 10.000.000 |

Tên tài khoản thực tế phụ thuộc tuyến và sơ đồ kế toán của ngân hàng. Bút toán hoàn phải liên kết mã giao dịch gốc và mã trả lại; không xóa bút toán ghi nợ ban đầu.

### 8.4. Hoàn tiền một phần hoặc thiếu phí

Nếu giao dịch gốc 10.000.000 đồng nhưng ngân hàng chỉ nhận 9.950.000 đồng do phí trung gian 50.000 đồng, chỉ ghi có 9.950.000 đồng theo căn cứ thực nhận, trừ khi ngân hàng có nghĩa vụ bù phần thiếu. Phải theo dõi 50.000 đồng là phí bị khấu trừ, khoản tranh chấp hoặc khoản ngân hàng chịu; không tự ghi nhận thành doanh thu.

### 8.5. Hai thông điệp mâu thuẫn nhưng chưa có tiền hoàn

Nếu ngân hàng gửi nhận một thông điệp “đã trả lại” nhưng tài khoản đối ứng chưa nhận tiền, không ghi có khách hàng. Hồ sơ chuyển trạng thái chờ tiền hoàn, tiếp tục tra soát mã trả lại và ngày dự kiến. Không dùng thông điệp trả lại làm bằng chứng thay cho dòng tiền.

## 9. Xử lý chênh lệch giữa số tiền gốc, số tiền nhận và số tiền hoàn

Một giao dịch quốc tế có thể khác số tiền giữa các chặng do phí hoặc quy đổi. Giao dịch nội địa cũng có thể phát sinh chênh lệch do trả một phần, điều chỉnh hoặc sai dữ liệu.

Cần tách rõ:
- Số tiền ngân hàng ghi nợ tài khoản nguồn.
- Số tiền ngân hàng gửi chỉ thị thanh toán.
- Số tiền ngân hàng trung gian chuyển tiếp.
- Số tiền ngân hàng thụ hưởng ghi có.
- Số tiền thực tế được trả lại.
- Phí từng bên thu.
- Chênh lệch tỷ giá và quy tắc làm tròn.
- Phần thiếu chưa rõ nguyên nhân hoặc đang tranh chấp.

Không cộng phí vào số tiền gốc để làm cho hai con số khớp giả tạo. Nếu khách hàng chọn OUR/SHA/BEN hoặc phương thức phân bổ phí tương đương, đối chiếu theo lựa chọn đã chấp thuận và biểu phí áp dụng. Nếu khoản hoàn về khác đồng tiền, phải áp dụng điều khoản tỷ giá hoàn và tách chênh lệch tỷ giá khỏi phí.

Hồ sơ chỉ được đóng cuối cùng khi phần chênh lệch đã được giải thích, phân bổ hoặc được chuyển thành một khoản ngoại lệ có chủ sở hữu và quyết định xử lý riêng theo thẩm quyền. Không đóng chỉ vì số tiền còn thiếu nhỏ.

## 10. Phân biệt gửi lại cùng lệnh với hai lệnh độc lập trong tra soát

Khi có kết quả muộn, có thể xuất hiện nhiều mã tham chiếu hoặc nhiều phản hồi cho cùng một khoản chi. Ngân hàng phải xác định đó là một lệnh được gửi lại hay hai lệnh độc lập.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Chỉ thị khách hàng | Một lần xác nhận, các lần gửi lại cùng chỉ thị. | Hai lần xác nhận riêng hoặc hai dòng được phê duyệt riêng theo cơ chế lô. |
| Mã lệnh gốc | Cùng mã chỉ thị/khóa chống lặp. | Hai mã chỉ thị riêng. |
| Bút toán nguồn | Chỉ một lần ghi nợ cho chỉ thị gốc. | Có thể có hai lần ghi nợ, mỗi lần liên kết một lệnh. |
| Phản hồi | Có thể có nhiều thông điệp trạng thái cho một lệnh. | Mỗi lệnh có trạng thái riêng. |
| Đối soát | Gộp các thông điệp theo giao dịch gốc nhưng giữ lịch sử từng thông điệp. | Đối soát riêng từng lệnh, không gộp số tiền. |

Ví dụ A có một lệnh 5.000.000 đồng. Ứng dụng timeout và gửi lại cùng mã. Nếu ngân hàng ghi nợ hai lần do lỗi, phải xác định một khoản ghi nợ không có chỉ thị độc lập và xử lý hoàn/đảo theo căn cứ. Ngược lại, nếu A chủ động xác nhận hai lệnh 5.000.000 đồng với hai mã riêng, cả hai có thể hợp lệ; tra soát một lệnh không được làm thay đổi trạng thái lệnh còn lại.

Không dùng hai mã tham chiếu của ngân hàng trung gian làm bằng chứng tự thân rằng khách hàng đã tạo hai lệnh. Cần đối chiếu mã chỉ thị và bằng chứng xác nhận ban đầu.

## 11. Quy trình đóng hồ sơ khi kết quả đến muộn

Khi có phản hồi muộn, người xử lý cần đánh giá lại hồ sơ theo cùng bộ kiểm soát như một kết quả mới, nhưng giữ nguyên lịch sử cũ.

1. Nhận phản hồi và ghi thời điểm thực tế nhận, thời điểm phát hành, bên gửi và mã thông điệp.
2. Xác minh chữ ký/kênh, mã tham chiếu và quan hệ với giao dịch gốc.
3. So sánh với kết luận gần nhất và các phản hồi trước đó.
4. Phân loại kết quả là bổ sung, xác nhận lại, thay thế hay mâu thuẫn.
5. Kiểm tra bút toán và dòng tiền thực tế; không chỉ dựa vào trạng thái hồ sơ.
6. Nếu kết quả làm thay đổi kết luận, mở lại hồ sơ hoặc tạo sự kiện điều chỉnh có phê duyệt.
7. Thực hiện bút toán điều chỉnh/hoàn nếu có căn cứ, liên kết với bút toán gốc.
8. Thông báo khách hàng và đơn vị liên quan về kết quả mới, số tiền và ngày hiệu lực.
9. Xác nhận các ngoại lệ tài chính đã được giải quyết hoặc chuyển giao rõ ràng.
10. Đóng cuối cùng và lưu đầy đủ bằng chứng, người duyệt, thời điểm và lý do.

Nếu phản hồi muộn chỉ xác nhận một thông tin đã có và không làm thay đổi kết quả, có thể bổ sung vào hồ sơ mà không cần đảo trạng thái đóng cuối cùng, miễn là chính sách lưu trữ cho phép và không có chênh lệch tài chính mới.

## 12. Quy trình xử lý kết quả mâu thuẫn

Khi có mâu thuẫn, cần tạm dừng quyết định tài chính không thể đảo ngược cho đến khi xác minh đủ.

1. Đánh dấu hồ sơ “chờ xác minh xung đột” và ghi rõ hai kết quả đang mâu thuẫn.
2. Giữ nguyên bút toán đã được xác nhận; không tạo thêm ghi nợ/ghi có chỉ để làm khớp một nguồn thông tin.
3. Xác định câu hỏi cụ thể: tiền đã quyết toán, đã ghi có, đã trả lại hay chỉ mới có thông điệp?
4. Yêu cầu ngân hàng liên quan cung cấp mã tham chiếu, thời điểm, đồng tiền, số tiền và trạng thái chi tiết.
5. Đối chiếu tài khoản đối ứng, nostro, sổ phụ khách hàng và báo cáo hệ thống thanh toán.
6. Nếu hai kết quả thuộc hai chặng khác nhau, ghi nhận cả hai thay vì coi là mâu thuẫn.
7. Nếu cùng một chặng có hai kết quả đối lập, yêu cầu xác nhận cuối cùng từ nguồn có thẩm quyền và lưu lý do chọn kết luận.
8. Nếu không thể xác minh trong thời hạn, chuyển cấp quản lý/đầu mối ngân hàng đại lý và giữ ngoại lệ mở.
9. Chỉ điều chỉnh bút toán sau khi có phê duyệt và căn cứ.
10. Đóng hồ sơ khi kết quả và tác động tài chính đã được xác định, hoặc đóng hành chính có liên kết rõ với ngoại lệ tài chính còn mở.

## 13. Phê duyệt và phân tách trách nhiệm

Đóng tra soát có thể dẫn đến hoàn tiền, ghi nhận khoản phải thu, miễn phí, bồi hoàn hoặc điều chỉnh số dư. Cần phân biệt người thu thập bằng chứng, người đề xuất kết luận, người phê duyệt và người thực hiện bút toán.

| Hành động | Kiểm soát tối thiểu |
|---|---|
| Đóng hành chính do quá hạn | Có lịch sử nhắc, kết quả liên hệ, lý do chưa có phản hồi, người chịu trách nhiệm theo dõi tiếp và phê duyệt theo chính sách. |
| Kết luận giao dịch thành công | Bằng chứng phù hợp về quyết toán/ghi có, đối chiếu đúng mã, số tiền, đồng tiền và tài khoản. |
| Kết luận thất bại | Bằng chứng từ chối/trả lại cuối cùng và xác nhận khoản giữ/ghi nợ đã được xử lý. |
| Ghi có tiền hoàn | Bằng chứng tiền thực tế đã về, số tiền thực nhận và tài khoản đối ứng. |
| Bồi hoàn phần thiếu/phí | Căn cứ trách nhiệm của ngân hàng, phê duyệt theo hạn mức và hồ sơ giải thích chênh lệch. |
| Mở lại hồ sơ đã đóng cuối cùng | Kết quả mới có thể làm thay đổi kết luận, người duyệt và lịch sử phiên bản. |
| Đóng cuối cùng khi có mâu thuẫn trước đó | Bằng chứng giải quyết mâu thuẫn, kết luận có căn cứ và xác nhận độc lập nếu chính sách yêu cầu. |

Nhân viên không được tự sửa kết luận cũ, xóa thông điệp bất lợi hoặc ghi có khách hàng trước khi có căn cứ. Nếu một người vừa xử lý tra soát vừa có quyền hạch toán, cần áp dụng kiểm soát bổ sung theo ma trận phân quyền.

## 14. Thông báo cho khách hàng khi đóng hoặc mở lại

Thông báo phải phản ánh đúng mức độ chắc chắn của kết quả.

| Tình huống | Nội dung cần thông báo |
|---|---|
| Đóng hành chính, chưa có kết quả | Đã hết vòng xử lý hiện tại; kết quả tài chính vẫn đang được theo dõi/tra soát; nêu mã hồ sơ và kênh cập nhật. |
| Xác nhận đã ghi có | Ngày, số tiền, đồng tiền và thông tin giao dịch đã được ngân hàng thụ hưởng xác nhận. |
| Xác nhận thất bại, đã hoàn tiền | Số tiền hoàn thực tế, ngày ghi có lại, phí/chênh lệch nếu có. |
| Hoàn một phần | Số tiền gốc, số tiền hoàn, khoản phí/chênh lệch và phần còn tiếp tục tra soát. |
| Kết quả mâu thuẫn | Ngân hàng đang xác minh với bên liên quan; không thông báo kết luận cuối cùng khi chưa đủ bằng chứng. |
| Mở lại do kết quả đến muộn | Lý do mở lại, thông tin mới và tác động dự kiến tới số dư nếu có. |
| Từ chối yêu cầu | Lý do, căn cứ và hướng xử lý tiếp theo trong phạm vi ngân hàng có thể hỗ trợ. |

Không thông báo “đã hoàn tiền” khi mới gửi yêu cầu hoàn hoặc nhận xác nhận chấp thuận. Không thông báo “đã chuyển thành công” chỉ vì hệ thống thanh toán đã nhận lệnh nếu chưa đủ căn cứ cho trạng thái mà khách hàng được cam kết.

## 15. Tải cao, độ trễ và quản lý hồ sơ chưa rõ

Cuối ngày, cuối tháng hoặc khi tuyến thanh toán gián đoạn có thể phát sinh nhiều hồ sơ chưa rõ kết quả. Ngân hàng cần quản lý theo số tiền, tuổi hồ sơ, mức độ rủi ro, trạng thái tiền và bên đang giữ trách nhiệm.

Các chỉ tiêu cần theo dõi:
- Thời gian từ tiếp nhận yêu cầu đến khi tra cứu được giao dịch gốc.
- Thời gian gửi yêu cầu tới ngân hàng trung gian/thụ hưởng.
- Thời gian nhận xác nhận tiếp nhận và phản hồi kết quả.
- Thời gian từ khi tiền hoàn về đến khi hạch toán và ghi có khách hàng.
- Số lượng hồ sơ quá SLA theo tuyến, quốc gia, đồng tiền và ngân hàng đối tác.
- Số tiền đang treo/chưa xác định, tuổi khoản treo và số hồ sơ có mâu thuẫn.
- Tỷ lệ hồ sơ đóng cuối cùng có đủ bằng chứng; tỷ lệ mở lại do kết quả muộn.
- Độ trễ cập nhật trạng thái theo p95/p99, không chỉ thời gian trung bình.

Ngưỡng cụ thể phải theo cam kết dịch vụ và đặc tính tuyến. Ví dụ minh họa: 95% yêu cầu nội bộ được gán người phụ trách trong 2 phút; 99% phản hồi đến muộn được gắn vào hồ sơ gốc trong 5 phút sau khi nhận; hồ sơ có kết quả tài chính được cập nhật trạng thái và số dư trong cửa sổ đã công bố. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Kết quả đến muộn được gắn đúng hồ sơ gốc, không tạo giao dịch mới.
- Mâu thuẫn không bị ghi đè bởi thông điệp đến sau.
- Một khoản hoàn chỉ được hạch toán một lần.
- Hai giao dịch độc lập không bị gộp vì cùng số tiền/người nhận.
- Hồ sơ đóng hành chính vẫn có chủ sở hữu cho ngoại lệ tài chính.
- Không tự động đóng cuối cùng chỉ vì hết SLA hoặc hết số lần nhắc.
- Trạng thái hồ sơ, bút toán, số dư và báo cáo đối soát nhất quán.

## 16. Đối soát cuối ngày và danh sách ngoại lệ

Đối soát cần được thực hiện theo từng mã giao dịch gốc và từng khoản tiền, không chỉ theo tổng số lượng hồ sơ đã đóng.

Danh sách ngoại lệ tối thiểu:
- Tài khoản nguồn đã ghi nợ nhưng chưa có xác nhận kết quả cuối.
- Hệ thống thanh toán đã chấp nhận nhưng chưa có xác nhận ghi có.
- Ngân hàng thụ hưởng báo ghi có nhưng chưa khớp tài khoản đối ứng/quyết toán.
- Có thông điệp trả lại nhưng chưa nhận tiền hoàn.
- Đã nhận tiền hoàn nhưng chưa ghi có khách hàng.
- Số tiền hoàn không khớp số tiền gốc.
- Có phí/chênh lệch tỷ giá chưa phân loại.
- Hai phản hồi mâu thuẫn cho cùng một mã giao dịch.
- Một mã lệnh có nhiều lần ghi nợ hoặc nhiều lần ghi có.
- Hồ sơ đã đóng hành chính nhưng khoản treo chưa được xử lý.

Báo cáo nên có các trường: mã giao dịch gốc, mã hồ sơ, CIF, tài khoản nguồn/đích, số tiền/đồng tiền, ngày ghi nợ, ngày gửi tuyến, ngày quyết toán, ngày ghi có, số tiền hoàn, bút toán, trạng thái hồ sơ, trạng thái tài chính, tuổi ngoại lệ, đơn vị phụ trách và thời hạn tiếp theo.

Mọi chênh lệch phải có người chịu trách nhiệm, thời điểm dự kiến xử lý và bằng chứng còn thiếu. Không đánh dấu đối soát đạt chỉ vì tổng tiền nợ/có trong ngày cân bằng; cần kiểm tra từng mã và từng sự kiện.

## 17. Phân biệt gửi lại yêu cầu tra soát với hai yêu cầu độc lập

Một yêu cầu tra soát có thể được gửi lại do không nhận phản hồi. Đây là cùng một hồ sơ nếu cùng giao dịch gốc, cùng câu hỏi và cùng phạm vi. Hai yêu cầu độc lập có thể liên quan đến hai giao dịch khác nhau hoặc hai vấn đề riêng cần xử lý.

| Tiêu chí | Gửi lại cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Giao dịch gốc | Cùng mã giao dịch. | Hai mã giao dịch riêng hoặc hai vấn đề được xác định riêng. |
| Mã yêu cầu | Cùng mã tra soát/quan hệ retry. | Mã yêu cầu riêng. |
| Nội dung | Cùng câu hỏi/phạm vi, chỉ nhắc lại do chưa có phản hồi. | Câu hỏi hoặc phạm vi riêng. |
| Hành động | Gắn thông điệp vào hồ sơ gốc; không mở thêm nghĩa vụ xử lý trùng. | Tạo hồ sơ/nhánh riêng và phân công độc lập. |
| Phí | Không thu trùng do gửi lại cùng yêu cầu. | Chỉ thu theo biểu phí nếu từng yêu cầu có căn cứ. |
| Đóng hồ sơ | Một kết luận cuối cho cùng vấn đề, giữ toàn bộ lịch sử. | Mỗi hồ sơ có kết quả và thời điểm đóng riêng. |

Nếu cùng một yêu cầu được gửi lại sau khi hồ sơ đã đóng hành chính, phải tra cứu hồ sơ gốc và mở lại/tiếp tục theo chính sách. Không tạo một hồ sơ mới khiến hai nhóm cùng yêu cầu ngân hàng nhận xử lý cùng một khoản tiền.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Hết SLA nhưng chưa có phản hồi | Đã gửi yêu cầu và nhắc theo lịch, chưa có kết quả từ ngân hàng nhận. | Không kết luận thành công/thất bại; chỉ đóng hành chính nếu chính sách cho phép và phải giữ ngoại lệ tài chính mở. |
| Đóng cuối cùng khi đã ghi có | Có xác nhận ghi có đúng tài khoản, số tiền, đồng tiền và mã giao dịch. | Đóng cuối cùng; không tạo bút toán tiền mới hoặc ghi có trùng. |
| Đóng cuối cùng khi bị từ chối | Có xác nhận từ chối cuối và khoản giữ/ghi nợ đã được giải phóng/hoàn đúng. | Đóng cuối cùng với lý do và bút toán đối ứng đầy đủ. |
| Kết quả đến muộn sau đóng hành chính | Hồ sơ cũ ghi chưa có phản hồi; ngân hàng nhận gửi xác nhận mới. | Gắn vào hồ sơ gốc, cập nhật kết quả; giữ lịch sử đóng hành chính và không tạo giao dịch mới. |
| Kết quả đến muộn sau đóng cuối cùng | Có bằng chứng mới có thể làm thay đổi kết luận. | Mở lại hoặc tạo sự kiện điều chỉnh có phê duyệt; không xóa kết luận cũ. |
| Kết quả muộn xác nhận đã ghi có | Ngân hàng thụ hưởng xác nhận ghi có và dữ liệu khớp. | Cập nhật trạng thái tài chính đã ghi có; không hoàn tiền cho tài khoản nguồn. |
| Kết quả muộn xác nhận đã trả lại | Có thông điệp trả lại nhưng tiền chưa về ngân hàng gửi. | Chuyển chờ tiền hoàn; chưa ghi có khách hàng. |
| Tiền hoàn thực tế về sau đóng hồ sơ | Sao kê đối ứng xác nhận tiền đã nhận và khớp mã gốc. | Hạch toán số thực nhận, ghi có khách hàng theo căn cứ và đóng cuối cùng. |
| Ngân hàng gửi báo thất bại, ngân hàng nhận báo ghi có | Hai kết quả đối lập cho cùng giao dịch. | Chuyển chờ xác minh xung đột; đối chiếu mã, thời gian, quyết toán và sổ người nhận; không tự hoàn hoặc ghi có lần hai. |
| Hệ thống thanh toán báo chấp nhận, ngân hàng nhận chưa tìm thấy | Có mã tham chiếu tuyến nhưng chưa xác định ghi có. | Tra cứu từng chặng; không coi chấp nhận là ghi có cuối cùng. |
| Ngân hàng nhận báo trả lại, chưa có tiền về | Có xác nhận khởi tạo trả lại nhưng chưa thấy tiền trên tài khoản đối ứng. | Theo dõi khoản tiền đang chuyển; không ghi có khách hàng trước thực nhận. |
| Số tiền hoàn một phần | Giao dịch gốc 10.000.000 đồng, thực nhận 9.950.000 đồng. | Ghi có tối đa số thực nhận nếu không có nghĩa vụ bù; tách 50.000 đồng phí/chênh lệch và theo dõi. |
| Khác đồng tiền khi hoàn | Giao dịch gốc bị ghi nợ VND, tiền hoàn về USD. | Áp dụng điều khoản tỷ giá hoàn; tách phí và chênh lệch tỷ giá; lưu số tiền từng đồng tiền. |
| Cùng mã có hai phản hồi khác nhau | Một thông điệp báo thành công, một thông điệp báo thất bại. | Xác minh phiên bản, nguồn, thời điểm và trạng thái từng chặng; không ghi đè theo thứ tự đến. |
| Hai mã khác nhau nhưng cùng khoản tiền | Có hai mã tham chiếu từng chặng hoặc mã retry. | Đối chiếu mã chỉ thị khách hàng và bút toán; không tự kết luận có hai lần chuyển. |
| Retry cùng yêu cầu tra soát | Cùng mã yêu cầu được gửi lại do timeout. | Gắn vào hồ sơ gốc; không tạo hồ sơ/thu phí trùng. |
| Hai giao dịch độc lập | Hai lệnh có mã chỉ thị và hai lần xác nhận riêng. | Tra soát từng giao dịch; kết quả giao dịch này không đóng giao dịch kia. |
| Giao dịch nguồn đã ghi nợ, chưa rõ kết quả | Có bút toán ghi nợ nhưng chưa xác nhận ghi có/hoàn. | Giữ nguyên bút toán; không tự ghi có lại; theo dõi khoản treo và hồ sơ tra soát. |
| Hồ sơ đóng hành chính có khoản treo | Đơn vị tra soát kết thúc vòng xử lý nhưng tiền chưa xác định. | Ngoại lệ tài chính có chủ sở hữu, thời hạn và báo cáo riêng; không bị loại khỏi đối soát. |
| Mở lại hồ sơ đã đóng cuối cùng | Có kết quả mới đáng tin cậy làm thay đổi kết luận. | Ghi sự kiện mở lại, người duyệt, lý do và bút toán điều chỉnh nếu có; giữ lịch sử cũ. |
| Đóng hồ sơ mâu thuẫn | Các nguồn đã được xác minh và chênh lệch được giải quyết. | Lưu bằng chứng, kết luận, người phê duyệt và tác động số dư; không còn ngoại lệ chưa phân công. |
| Nhiều hồ sơ đến muộn cùng lúc | Nhiều phản hồi đến đồng thời qua các kênh. | Gắn đúng mã gốc, không ghi nhận trùng, p95/p99 cập nhật trong ngưỡng và không bỏ sót hồ sơ. |
| Tải cao cuối ngày | Số lượng lớn hồ sơ chờ, hoàn một phần và mâu thuẫn. | Báo cáo theo từng mã, tuổi ngoại lệ và chủ sở hữu; số dư/bút toán nhất quán; không đóng hàng loạt chỉ theo SLA. |
| Đối soát cuối ngày | Có giao dịch thành công, thất bại, trả lại, chờ và đã đóng hành chính. | Khớp từng giao dịch với phản hồi tuyến, bút toán, số dư, tiền hoàn và trạng thái hồ sơ; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi hồ sơ tra soát và trạng thái tài chính được quản lý tách biệt; hết SLA không bị coi là kết quả cuối; phản hồi đến muộn được gắn đúng giao dịch gốc; mâu thuẫn được xác minh trước khi điều chỉnh; tiền hoàn chỉ được ghi có theo số thực nhận hoặc cơ chế bù ứng được phê duyệt; và mọi khoản chưa rõ vẫn có người chịu trách nhiệm đối soát.
