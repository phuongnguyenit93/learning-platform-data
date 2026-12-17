# Vai trò ngân hàng gửi, ngân hàng đại lý và ngân hàng hưởng

Chuyển tiền quốc tế thường liên quan đến nhiều ngân hàng vì ngân hàng của người chuyển và ngân hàng của người nhận có thể không duy trì quan hệ tài khoản thanh toán trực tiếp cho đồng tiền hoặc tuyến thanh toán đang sử dụng. Trong chuỗi đó, ngân hàng gửi tiếp nhận chỉ thị và khởi tạo khoản thanh toán; ngân hàng đại lý hoặc ngân hàng trung gian cung cấp đường thanh toán và thực hiện các bút toán giữa các tài khoản đại lý; ngân hàng hưởng nhận chỉ thị/khoản tiền để kiểm tra và ghi Có cho người thụ hưởng.

Ba vai trò này không phải ba tên gọi cho cùng một công việc. Ngân hàng gửi chịu trách nhiệm về chỉ thị của khách hàng và việc ghi Nợ tài khoản nguồn. Ngân hàng đại lý xử lý một chặng thanh toán theo quan hệ tài khoản và thông điệp nhận được. Ngân hàng hưởng kiểm tra điều kiện nhận tiền, xác định đúng người thụ hưởng và ghi Có tài khoản đích. Một ngân hàng có thể đồng thời đảm nhiệm hơn một vai trò trong một tuyến thanh toán, nhưng mỗi vai trò vẫn phải được xác định theo từng giao dịch.

Điểm cần theo dõi là **luồng thông tin thanh toán** và **luồng quyết toán tiền** có thể diễn ra ở các thời điểm khác nhau. Ngân hàng gửi có thể đã ghi Nợ khách hàng và gửi chỉ thị đi, trong khi tiền vẫn đang được chuyển qua ngân hàng đại lý. Ngân hàng hưởng có thể nhận được thông tin trước khi tài khoản Nostro của mình được ghi Có hoặc trước khi hoàn tất kiểm tra. Vì vậy, trạng thái “đã gửi”, “đã qua ngân hàng đại lý”, “đã nhận tại ngân hàng hưởng” và “đã ghi Có người thụ hưởng” phải được phân biệt.

## 1. Xác định ba vai trò trong chuỗi thanh toán

| Vai trò | Chủ thể thường gặp | Trách nhiệm nghiệp vụ chính |
|---|---|---|
| Ngân hàng gửi (ordering/sending bank) | Ngân hàng phục vụ người chuyển tiền. | Tiếp nhận chỉ thị, xác minh người chuyển, kiểm tra số dư/quyền/hạn mức, kiểm soát mục đích và tuân thủ, xác định phí/tỷ giá, ghi Nợ khách hàng và gửi lệnh thanh toán. |
| Ngân hàng đại lý/trung gian (correspondent/intermediary bank) | Ngân hàng có quan hệ tài khoản hoặc kết nối thanh toán với ngân hàng gửi và/hoặc ngân hàng tiếp theo. | Nhận và kiểm tra chỉ thị theo vai trò của mình, ghi Nợ/Ghi Có tài khoản đại lý, chuyển tiếp tiền và thông tin, khấu trừ phí nếu thỏa thuận, từ chối hoặc trả lại khi không thể xử lý. |
| Ngân hàng hưởng (beneficiary bank/receiving bank) | Ngân hàng phục vụ người thụ hưởng. | Nhận thông tin/khoản tiền, kiểm tra người thụ hưởng và tài khoản đích, kiểm soát tuân thủ, xác định phí bên nhận chịu và ghi Có hoặc từ chối/hoàn trả. |

Ngân hàng gửi không thể kết luận người thụ hưởng đã nhận tiền chỉ vì đã gửi thông điệp thanh toán. Ngân hàng đại lý không mặc nhiên là ngân hàng của người thụ hưởng; ngân hàng này có thể chỉ cung cấp tài khoản thanh toán và chuyển tiếp. Ngân hàng hưởng không chịu trách nhiệm xác minh toàn bộ hồ sơ mở tài khoản của người chuyển tại ngân hàng gửi, nhưng phải thực hiện kiểm tra thuộc phạm vi của mình trước khi ghi Có.

Một tuyến có thể có nhiều ngân hàng đại lý. Ví dụ, ngân hàng gửi không có tài khoản USD trực tiếp tại ngân hàng hưởng, nên sử dụng một ngân hàng đại lý tại trung tâm thanh toán USD. Nếu ngân hàng đại lý đó không có quan hệ tài khoản với ngân hàng hưởng, nó có thể chuyển tiếp qua một ngân hàng đại lý khác. Mỗi chặng phải có mã tham chiếu, đồng tiền, số tiền và trạng thái có thể đối chiếu.

## 2. Ngân hàng gửi: từ chỉ thị khách hàng đến lệnh thanh toán

Ngân hàng gửi là đầu mối tiếp nhận yêu cầu của người chuyển. Hồ sơ giao dịch thường cần có:

- Thông tin người chuyển và tài khoản nguồn: tên, mã khách hàng, số tài khoản, đồng tiền, trạng thái và quyền giao dịch.
- Thông tin người thụ hưởng: tên theo hồ sơ, số tài khoản/IBAN hoặc định danh được tuyến thanh toán chấp nhận, ngân hàng hưởng, quốc gia và địa chỉ khi cần.
- Thông tin ngân hàng trung gian/đại lý nếu khách hàng chỉ định hoặc tuyến thanh toán yêu cầu.
- Số tiền và đồng tiền chuyển, đồng tiền người nhận dự kiến nhận nếu có quy đổi.
- Mục đích chuyển tiền, quan hệ giữa các bên và chứng từ hỗ trợ theo quy định/sản phẩm.
- Chỉ thị phân bổ phí: người chuyển chịu, người nhận chịu hay chia sẻ theo quy ước của tuyến.
- Ngày yêu cầu, ngày giá trị dự kiến, thời hạn báo giá ngoại tệ và thông tin xác nhận của khách hàng.

Ngân hàng gửi kiểm tra danh tính và quyền của người chuyển, số dư khả dụng, hạn mức theo khách hàng/kênh/loại giao dịch, điều kiện ngoại hối, mục đích và chứng từ bắt buộc. Ngân hàng cũng thực hiện sàng lọc theo chính sách và quy định áp dụng, bao gồm người chuyển, người thụ hưởng, ngân hàng liên quan và các thông tin thanh toán cần kiểm tra.

Sau khi lệnh đủ điều kiện, ngân hàng xác định tỷ giá nếu có, phí và thuế, tổng số tiền ghi Nợ, ngân hàng đại lý phù hợp và tuyến thanh toán. Khách hàng cần được thông báo rõ số tiền nguồn, phí do mình chịu, số tiền dự kiến đến người nhận, đồng tiền, tỷ giá và các điều kiện có thể làm số tiền nhận thay đổi.

Khi ghi Nợ tài khoản khách hàng, ngân hàng gửi phải lưu bút toán, mã giao dịch nội bộ và mã tham chiếu dùng để tra cứu xuyên suốt. Nếu thanh toán chưa hoàn tất, khoản tiền đã ghi Nợ phải được liên kết với khoản phải trả/đang chuyển hoặc trạng thái chờ phù hợp. Không ghi nhận giao dịch là đã hoàn tất chỉ vì số dư khách hàng đã giảm.

## 3. Ngân hàng đại lý: vai trò và giới hạn trách nhiệm

Ngân hàng đại lý cung cấp dịch vụ thanh toán cho một ngân hàng khác thông qua quan hệ tài khoản hoặc thỏa thuận dịch vụ. Tùy tuyến, ngân hàng đại lý có thể:

- Nhận chỉ thị thanh toán từ ngân hàng gửi và kiểm tra tính đầy đủ của thông tin trong phạm vi xử lý.
- Ghi Nợ tài khoản Nostro của ngân hàng gửi đang mở tại mình.
- Ghi Có tài khoản Nostro của ngân hàng tiếp theo/ngân hàng hưởng đang mở tại mình, nếu có quan hệ tài khoản trực tiếp.
- Chuyển tiếp tiền và thông tin đến ngân hàng đại lý kế tiếp hoặc ngân hàng hưởng.
- Khấu trừ phí đại lý hoặc phí xử lý theo thỏa thuận.
- Từ chối, giữ để làm rõ hoặc trả lại giao dịch nếu thiếu thông tin, không đủ tiền, không phù hợp quy tắc hoặc phát sinh cảnh báo.

Ngân hàng đại lý không tự ý thay đổi người thụ hưởng, số tiền, đồng tiền hoặc mục đích thanh toán. Nếu thông tin không đủ hoặc có mâu thuẫn, ngân hàng phải yêu cầu làm rõ theo kênh phù hợp hoặc từ chối/trả lại. Nếu được phép khấu trừ phí, cần thể hiện phí và số tiền chuyển tiếp để ngân hàng gửi/ngân hàng hưởng có thể đối chiếu.

Một ngân hàng có thể là ngân hàng đại lý cho ngân hàng gửi nhưng đồng thời là ngân hàng hưởng trong một giao dịch khác. Vai trò được xác định theo quan hệ của từng giao dịch, không theo tên tổ chức hoặc vị trí địa lý.

## 4. Ngân hàng hưởng: kiểm tra và ghi Có người thụ hưởng

Ngân hàng hưởng tiếp nhận thông tin thanh toán và khoản tiền qua tuyến tương ứng. Trước khi ghi Có, ngân hàng cần kiểm tra:

1. Tài khoản đích có tồn tại, đúng đồng tiền và có thể nhận khoản tiền không.
2. Tên người thụ hưởng và định danh có khớp ở mức yêu cầu của tuyến và quy định không.
3. Tài khoản có bị đóng, phong tỏa, hạn chế ghi Có hoặc yêu cầu xử lý đặc biệt không.
4. Giao dịch có đủ thông tin mục đích, người chuyển, ngân hàng gửi và các dữ liệu tuân thủ cần thiết không.
5. Phí do người nhận chịu có được phép khấu trừ không và số tiền ghi Có ròng là bao nhiêu.
6. Có cần quy đổi sang đồng tiền tài khoản đích không; nếu có, tỷ giá và thời điểm áp dụng theo điều khoản nào.

Nếu mọi điều kiện đạt, ngân hàng hưởng ghi Có tài khoản người thụ hưởng, phát hành thông báo hoặc sao kê theo sản phẩm và gửi xác nhận trạng thái cho ngân hàng gửi khi tuyến hỗ trợ. Nếu không thể ghi Có, ngân hàng hưởng phải xác định lý do, giữ khoản tiền ở trạng thái chờ theo quy trình hoặc trả lại qua ngân hàng gửi/ngân hàng đại lý.

Ngân hàng hưởng không được thông báo người thụ hưởng đã nhận tiền nếu mới chỉ nhận thông điệp nhưng chưa có căn cứ ghi Có. Tương tự, ngân hàng gửi không được dùng trạng thái “đã nhận tại ngân hàng hưởng” thay cho “đã ghi Có người thụ hưởng” nếu hai trạng thái khác nhau.

## 5. Quan hệ tài khoản Nostro và Vostro

Chuyển tiền quốc tế thường dựa trên tài khoản đại lý giữa các ngân hàng. Cùng một tài khoản có thể được gọi là Nostro hoặc Vostro tùy góc nhìn:

- **Nostro:** “tài khoản của chúng tôi tại ngân hàng bạn”; ngân hàng sở hữu tài khoản dùng để theo dõi tiền của mình gửi tại ngân hàng đại lý.
- **Vostro:** “tài khoản của ngân hàng bạn tại chúng tôi”; ngân hàng giữ tài khoản dùng để theo dõi nghĩa vụ tiền gửi đối với ngân hàng đối tác.

Ví dụ ngân hàng A tại Việt Nam duy trì tài khoản USD tại ngân hàng C ở nước ngoài. Trên sổ của A, đó là tài khoản Nostro của A tại C. Trên sổ của C, đó là tài khoản Vostro của A tại C. Khi C ghi Nợ tài khoản này theo lệnh hợp lệ, số dư Nostro của A giảm và số dư Vostro của A trên sổ C cũng giảm.

Nếu ngân hàng B (ngân hàng hưởng) cũng có tài khoản tại C, C có thể ghi Nợ Vostro của A và ghi Có Vostro của B theo giá trị thanh toán. Trên sổ của B, tài khoản tại C là Nostro của B. B nhận thông báo ghi Có Nostro rồi xử lý ghi Có tài khoản người thụ hưởng theo quy trình của mình.

Không được nhầm số dư Nostro của ngân hàng với số dư tài khoản khách hàng. Khi A ghi Nợ tài khoản USD của khách hàng, đó là giảm nghĩa vụ tiền gửi A phải trả khách hàng. Khi C ghi Nợ Nostro của A, đó là giảm tài sản tiền của A tại C. Hai bút toán thuộc hai cấp sổ khác nhau và phải được đối chiếu bằng mã tham chiếu, đồng tiền, số tiền và ngày giá trị.

## 6. Các mô hình thanh toán qua ngân hàng đại lý

### 6.1. Tuyến có quan hệ trực tiếp

Nếu ngân hàng gửi và ngân hàng hưởng có quan hệ tài khoản trực tiếp cho đồng tiền thanh toán, ngân hàng gửi có thể chuyển chỉ thị và quyết toán qua tài khoản đại lý trực tiếp. Không cần thêm một ngân hàng trung gian trong tuyến, nhưng vẫn phải đối chiếu chỉ thị, bút toán tài khoản đại lý và ghi Có người thụ hưởng.

### 6.2. Tuyến có một ngân hàng đại lý trung gian

Ngân hàng gửi sử dụng tài khoản Nostro tại ngân hàng C; ngân hàng hưởng có tài khoản Nostro tại C. C chuyển giá trị từ tài khoản Vostro của ngân hàng gửi sang tài khoản Vostro của ngân hàng hưởng. Ngân hàng hưởng nhận thông tin và xử lý ghi Có cho khách hàng.

### 6.3. Tuyến có nhiều ngân hàng đại lý

Nếu không có một ngân hàng đại lý duy nhất kết nối cả hai bên, tiền có thể đi qua nhiều chặng. Mỗi ngân hàng trung gian có thể ghi Nợ tài khoản của ngân hàng trước, ghi Có tài khoản của ngân hàng sau hoặc chuyển tiếp qua hệ thống thanh toán. Phí có thể phát sinh tại nhiều chặng và thời gian xử lý kéo dài hơn.

Ngân hàng gửi cần chọn tuyến theo đồng tiền, quốc gia, ngân hàng hưởng, thời gian, chi phí, giới hạn và rủi ro. Không mặc định tuyến có ít ngân hàng nhất luôn tốt nhất; tuyến phải đáp ứng khả năng thanh toán, kiểm soát tuân thủ và điều kiện dịch vụ.

### 6.4. Luồng thanh toán tuần tự và luồng cover

Trong một số cơ chế, chỉ thị thanh toán và tiền quyết toán đi qua cùng chuỗi ngân hàng. Ở cơ chế khác, thông tin thanh toán được gửi đến ngân hàng hưởng trong khi khoản tiền cover được chuyển riêng giữa các ngân hàng qua tài khoản đại lý. Vì vậy, ngân hàng hưởng có thể nhận chỉ thị trước khi tiền cover đến.

Khi sử dụng luồng cover, ngân hàng phải đối chiếu được chỉ thị và khoản tiền cover bằng tham chiếu chung hoặc quy tắc liên kết được thỏa thuận. Không ghi Có người thụ hưởng chỉ dựa trên thông tin thanh toán nếu quy trình yêu cầu phải nhận được tiền cover hoặc phải có hạn mức/quan hệ tín dụng cho phép ứng trước.

## 7. Luồng thông tin và luồng tiền

Một giao dịch có ít nhất hai luồng cần theo dõi:

| Luồng | Nội dung | Bằng chứng |
|---|---|---|
| Luồng thông tin | Chỉ thị của người chuyển, thông điệp giữa các ngân hàng, yêu cầu làm rõ, xác nhận, từ chối hoặc hoàn trả. | Mã thông điệp, mã tham chiếu, thời điểm gửi/nhận, trạng thái và nội dung xác nhận. |
| Luồng tiền | Ghi Nợ tài khoản khách hàng, biến động Nostro/Vostro, thanh toán qua hệ thống và ghi Có tài khoản người thụ hưởng. | Bút toán sổ phụ/sổ cái, sao kê tài khoản đại lý, xác nhận quyết toán và ngày giá trị. |

Hai luồng phải được liên kết nhưng không nhất thiết hoàn tất đồng thời. Ngân hàng gửi có thể đã ghi Nợ khách hàng nhưng ngân hàng đại lý chưa ghi Nợ Nostro; ngân hàng đại lý có thể đã chuyển tiền nhưng ngân hàng hưởng chưa ghi Có khách hàng vì đang kiểm tra. Mỗi trạng thái cần cho biết bên nào đang giữ trách nhiệm và bước tiếp theo là gì.

Không dùng trạng thái thông điệp “đã gửi” làm bằng chứng tiền đã quyết toán. Không dùng trạng thái tài khoản khách hàng bị ghi Nợ làm bằng chứng ngân hàng hưởng đã ghi Có. Nếu ngân hàng ứng trước tiền cho người thụ hưởng trước khi nhận cover, phải có thỏa thuận, hạn mức và cách ghi nhận rủi ro tín dụng rõ ràng.

## 8. Phí và cách phân bổ giữa các ngân hàng

Phí chuyển tiền quốc tế có thể gồm phí ngân hàng gửi, phí ngân hàng đại lý, phí ngân hàng hưởng và phí của hệ thống thanh toán. Quy ước phân bổ thường gặp:

| Mã/kiểu phân bổ | Cách hiểu nghiệp vụ thường dùng | Ảnh hưởng đến số tiền người nhận |
|---|---|---|
| OUR | Người chuyển chịu các khoản phí theo thỏa thuận/tuyến. | Mục tiêu là người thụ hưởng nhận đủ số tiền được chỉ thị; ngân hàng gửi có thể thu thêm phí dự kiến hoặc quyết toán phí phát sinh theo điều khoản. |
| SHA | Người chuyển chịu phí ngân hàng gửi; người nhận chịu phí ngân hàng trung gian/ngân hàng hưởng theo quy tắc áp dụng. | Số tiền người nhận có thể thấp hơn số tiền lệnh do phí bị khấu trừ ở các chặng sau. |
| BEN | Người nhận chịu các khoản phí được phép khấu trừ. | Số tiền ghi Có có thể là số tiền sau khi trừ phí của các ngân hàng tham gia. |

Ý nghĩa và khả năng áp dụng OUR/SHA/BEN phụ thuộc đồng tiền, tuyến thanh toán, hệ thống, quy định và thỏa thuận giữa các ngân hàng. Không giả định mọi ngân hàng đại lý đều xử lý phí giống nhau hoặc mọi khoản phí đều được biết chính xác tại lúc nhận lệnh.

Ngân hàng gửi cần hiển thị cho khách hàng phí do ngân hàng gửi thu, loại phí phân bổ và khả năng phát sinh phí trung gian. Nếu phí trung gian chưa xác định, phải mô tả điều kiện quyết toán phí và cách thông báo/thu bổ sung theo hợp đồng. Ngân hàng hưởng phải trình bày khoản phí đã khấu trừ và số tiền thực ghi Có theo quy định của mình.

Phí dịch vụ cần được phân biệt với chênh lệch tỷ giá. Nếu ngân hàng gửi bán ngoại tệ cho khách hàng theo tỷ giá bán, biên độ giữa tỷ giá mua và bán là một phần của cơ chế định giá ngoại tệ, không mặc nhiên là một dòng phí dịch vụ riêng. Thuế, hóa đơn và bút toán phải theo bản chất từng khoản.

## 9. Kiểm tra tuân thủ và thông tin thanh toán

Mỗi ngân hàng trong chuỗi thực hiện kiểm soát theo nghĩa vụ và chính sách áp dụng cho mình. Ngân hàng gửi thường kiểm tra hồ sơ người chuyển, mục đích, nguồn tiền, người thụ hưởng, chứng từ và thông tin ngân hàng liên quan trước khi gửi. Ngân hàng đại lý có thể sàng lọc thông điệp, các bên liên quan và quốc gia/tuyến thanh toán theo chính sách của mình. Ngân hàng hưởng kiểm tra người thụ hưởng, tài khoản nhận và các cảnh báo trước khi ghi Có.

Thông tin sai hoặc thiếu có thể khiến giao dịch bị giữ để làm rõ, từ chối hoặc trả lại. Những trường thường cần chính xác gồm tên người thụ hưởng, số tài khoản/IBAN, mã ngân hàng, địa chỉ, quốc gia, đồng tiền, mục đích và thông tin người chuyển. Quy tắc trường bắt buộc phụ thuộc tuyến và hệ thống thanh toán.

Nếu ngân hàng đại lý yêu cầu bổ sung thông tin, ngân hàng gửi phải xác minh với khách hàng hoặc hồ sơ gốc trước khi trả lời. Không tự điền thông tin phỏng đoán để làm thông điệp vượt qua kiểm tra. Nếu giao dịch bị giữ vì cảnh báo tuân thủ, chỉ người có thẩm quyền mới được quyết định tiếp tục, từ chối hoặc trả lại theo quy định.

## 10. Trạng thái giao dịch và trách nhiệm ở từng chặng

| Trạng thái | Bên thường chịu trách nhiệm tiếp theo | Ý nghĩa |
|---|---|---|
| Mới tạo/chờ xác thực | Ngân hàng gửi | Chưa chấp nhận lệnh cuối cùng; cần hoàn tất xác thực và kiểm tra. |
| Đã duyệt/đã ghi Nợ khách hàng | Ngân hàng gửi | Tài khoản nguồn đã giảm hoặc nghĩa vụ đã được ghi nhận; cần theo dõi lệnh ra ngoài. |
| Đã gửi ngân hàng đại lý | Ngân hàng gửi/ngân hàng đại lý đầu tiên | Chỉ thị đã rời ngân hàng gửi; chưa chứng minh đã quyết toán. |
| Đã nhận tại ngân hàng đại lý | Ngân hàng đại lý | Đang kiểm tra, ghi sổ hoặc chuyển tiếp theo tuyến. |
| Đã chuyển tiếp | Ngân hàng đại lý kế tiếp/ngân hàng hưởng | Một chặng đã hoàn thành; vẫn cần theo dõi chặng sau. |
| Đã nhận tại ngân hàng hưởng | Ngân hàng hưởng | Ngân hàng hưởng đã nhận thông tin hoặc khoản tiền; chưa chắc đã ghi Có người thụ hưởng. |
| Đang kiểm tra/chờ làm rõ | Ngân hàng đang giữ giao dịch | Chưa thể tiếp tục cho đến khi có thông tin hoặc phê duyệt cần thiết. |
| Đã ghi Có người thụ hưởng | Ngân hàng hưởng | Tài khoản người nhận đã được ghi Có theo sổ phụ. |
| Từ chối/trả lại | Ngân hàng đang xử lý trả lại và ngân hàng gửi | Lệnh không thể hoàn tất; cần xác định tiền đã quay về đâu và phí nào còn áp dụng. |
| Chưa rõ kết quả | Bên có trạng thái cuối cùng chưa xác định | Phải tra soát theo mã tham chiếu, không gửi lại như giao dịch mới. |

Ngân hàng gửi cần có khả năng cung cấp trạng thái có ý nghĩa cho khách hàng: đã ghi Nợ, đã gửi, đang ở ngân hàng đại lý, ngân hàng hưởng đang kiểm tra, đã ghi Có hoặc đang trả lại. Tránh dùng một nhãn “thành công” cho cả việc gửi thông điệp lẫn việc người thụ hưởng thực nhận tiền.

## 11. Bút toán minh họa qua ngân hàng đại lý

Ví dụ ngân hàng A gửi 10.000 USD cho khách hàng B tại ngân hàng hưởng C. A duy trì tài khoản USD Nostro tại ngân hàng đại lý I. Giả sử phí do người gửi chịu và không xét thuế.

### 11.1. Ghi sổ tại ngân hàng A

Khi A ghi Nợ tài khoản USD của người chuyển và ghi nhận nghĩa vụ thanh toán qua đại lý:

| Tài khoản minh họa tại A | Nợ | Có |
|---|---:|---:|
| Tiền gửi USD phải trả khách hàng | 10.000 USD |  |
| Phải trả thanh toán quốc tế/đại lý |  | 10.000 USD |

Khi A thanh toán qua tài khoản Nostro tại I:

| Tài khoản minh họa tại A | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán quốc tế/đại lý | 10.000 USD |  |
| Nostro USD tại I |  | 10.000 USD |

Tài khoản tiền gửi khách hàng A giảm 10.000 USD. Tài sản Nostro của A tại I giảm 10.000 USD khi I thực hiện ghi Nợ theo chỉ thị hợp lệ. Tên tài khoản và thời điểm hạch toán thực tế phụ thuộc mô hình kế toán và thời điểm quyết toán.

### 11.2. Ghi sổ tại ngân hàng đại lý I

Nếu I duy trì tài khoản Vostro cho A và tài khoản Vostro cho C, I có thể ghi:

| Tài khoản minh họa tại I | Nợ | Có |
|---|---:|---:|
| Vostro USD của ngân hàng A | 10.000 USD |  |
| Vostro USD của ngân hàng C |  | 10.000 USD |

Trên sổ I, nghĩa vụ đối với A giảm và nghĩa vụ đối với C tăng. Trên sổ C, tài sản Nostro tại I tăng 10.000 USD khi nhận được xác nhận/ghi Có theo sao kê đại lý.

### 11.3. Ghi sổ tại ngân hàng hưởng C

Khi C nhận tiền và hoàn tất kiểm tra người thụ hưởng:

| Tài khoản minh họa tại C | Nợ | Có |
|---|---:|---:|
| Nostro USD tại I | 10.000 USD |  |
| Tiền gửi USD phải trả người thụ hưởng B |  | 10.000 USD |

Số dư tài khoản B tăng 10.000 USD. Nếu có phí do người nhận chịu, số tiền ghi Có có thể thấp hơn và phần phí được hạch toán riêng theo biểu phí/thỏa thuận.

Các bút toán trên là sơ đồ quan hệ nghiệp vụ, không thay thế hệ thống tài khoản, quy tắc tỷ giá ghi sổ, thời điểm ghi nhận hoặc hướng dẫn kế toán cụ thể của từng ngân hàng. Với giao dịch có đồng tiền nguồn/đích khác nhau, cần tách thêm bút toán quy đổi và chênh lệch tỷ giá.

## 12. Từ chối, trả lại và điều tra giao dịch

Giao dịch có thể bị từ chối tại ngân hàng gửi, ngân hàng đại lý hoặc ngân hàng hưởng. Lý do thường gặp gồm sai thông tin người thụ hưởng, tài khoản không tồn tại/đóng, thiếu dữ liệu bắt buộc, không đủ tiền trên tài khoản đại lý, không đáp ứng kiểm soát tuân thủ, không hỗ trợ đồng tiền/tuyến hoặc không thể quyết toán.

Khi nhận từ chối hoặc yêu cầu trả lại, ngân hàng cần xác định:

- Bên nào phát hiện vấn đề và mã lý do từ chối/trả lại.
- Tiền đã bị ghi Nợ ở ngân hàng gửi chưa; Nostro đã bị ghi Nợ chưa.
- Tiền đang ở ngân hàng đại lý nào hoặc đã quay về tài khoản Nostro nào.
- Số tiền trả lại, đồng tiền trả lại, phí bị khấu trừ và chênh lệch tỷ giá nếu có.
- Tài khoản khách hàng sẽ được hoàn bao nhiêu và theo ngày giá trị nào.
- Có cần bổ sung thông tin, sửa lệnh hay khách hàng phải tạo chỉ thị mới.

Không phải mọi giao dịch bị từ chối đều có thể hoàn ngay về tài khoản khách hàng. Nếu tiền đã đi qua nhiều ngân hàng, việc trả lại cần đi ngược tuyến hoặc theo chỉ dẫn hoàn trả của hệ thống. Trong thời gian chờ, khoản tiền phải được theo dõi riêng và thông báo trạng thái phù hợp.

Nếu hoàn trả bằng đồng tiền khác với đồng tiền đã ghi Nợ, phải xác định tỷ giá hoàn theo hợp đồng/chính sách và bên chịu chênh lệch. Không mặc định dùng tỷ giá hiện tại hoặc hoàn nguyên số tiền danh nghĩa mà không xem xét số tiền thực tế quay về.

## 13. Phân biệt gửi lại cùng lệnh với hai lệnh hợp lệ

Giao dịch quốc tế thường có độ trễ do nhiều ngân hàng, múi giờ và hệ thống thanh toán. Người chuyển có thể gửi lại lệnh khi chưa nhận được thông báo cuối cùng. Đây là rủi ro tạo chuyển tiền trùng nếu ngân hàng không nhận diện được cùng chỉ thị.

### 13.1. Gửi lại cùng một lệnh

Nếu cùng mã yêu cầu/khóa nhận diện và cùng nội dung được gửi lại, ngân hàng gửi phải tra cứu giao dịch gốc và trả về cùng mã tham chiếu/trạng thái. Không tạo lệnh thanh toán mới, không ghi Nợ khách hàng lần hai, không giữ tiền thêm và không thu phí ngân hàng gửi lần hai cho cùng dịch vụ.

Nếu lệnh đã đi qua ngân hàng đại lý nhưng chưa có xác nhận cuối, cần tra cứu bằng mã tham chiếu gốc. Không gửi một lệnh mới chỉ vì chưa nhận được xác nhận từ ngân hàng hưởng. Nếu thông điệp cần sửa, phải dùng quy trình sửa đổi/hủy có tham chiếu và tuân thủ khả năng xử lý của tuyến.

### 13.2. Hai lệnh độc lập hợp lệ

Hai lệnh có mã chỉ thị khác nhau, được khách hàng xác nhận riêng và đáp ứng đủ điều kiện là hai nghĩa vụ thanh toán riêng, kể cả khi cùng tài khoản nguồn, cùng người thụ hưởng và cùng số tiền. Mỗi lệnh cần kiểm tra số dư, hạn mức, phí, tỷ giá và chứng từ riêng.

Ví dụ khách hàng A chủ động chuyển 5.000 USD cho B hai lần bằng hai mã lệnh khác nhau. Ngân hàng có thể ghi Nợ tổng cộng 10.000 USD và thu phí cho từng lệnh theo biểu phí nếu cả hai được chấp nhận. Nếu lệnh đầu tiên được gửi lại ba lần với cùng khóa nhận diện, chỉ có một lệnh 5.000 USD được tạo và chỉ ghi Nợ một lần.

Không dùng riêng tài khoản nguồn, số tiền, tên người nhận hoặc khoảng thời gian gần nhau để kết luận lệnh trùng. Cần dựa trên khóa nhận diện, mã giao dịch và bằng chứng chỉ thị của khách hàng.

## 14. Đối soát cuối ngày giữa các ngân hàng

Đối soát phải nối được chỉ thị khách hàng, thông điệp thanh toán, bút toán tài khoản đại lý và ghi Có người thụ hưởng. Các trường quan trọng:

| Nhóm dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Chỉ thị khách hàng | Mã yêu cầu, người chuyển, tài khoản nguồn, người thụ hưởng, tài khoản đích, số tiền và đồng tiền. |
| Thông điệp thanh toán | Mã tham chiếu, ngân hàng gửi, ngân hàng đại lý, ngân hàng hưởng, ngày gửi/nhận và trạng thái. |
| Tài khoản Nostro/Vostro | Số tiền ghi Nợ/Ghi Có, đồng tiền, ngày giá trị, phí đại lý và số dư sao kê. |
| Tài khoản khách hàng | Số tiền ghi Nợ nguồn, số tiền ghi Có đích, phí, thuế, số dư trước/sau và ngày hạch toán. |
| Phí | OUR/SHA/BEN hoặc chỉ thị tương ứng, phí từng ngân hàng, phí đã khấu trừ và phí còn phải thu. |
| Tỷ giá | Tỷ giá khách hàng chấp thuận, tỷ giá ghi sổ, số tiền quy đổi và chênh lệch tỷ giá. |
| Trạng thái cuối | Đã ghi Có, đang chờ, bị từ chối, trả lại hoặc chưa rõ kết quả. |

Các sai lệch thường gặp:

- Ngân hàng gửi đã ghi Nợ khách hàng nhưng sao kê Nostro chưa có ghi Nợ: kiểm tra lệnh đã đến đại lý chưa, ngày giá trị và thời điểm cut-off.
- Nostro đã bị ghi Nợ nhưng ngân hàng hưởng chưa ghi Có: tra cứu ngân hàng đại lý tiếp theo, trạng thái chuyển tiếp và khoản tiền đang chờ.
- Ngân hàng hưởng đã ghi Có nhưng ngân hàng gửi chưa nhận xác nhận: đối chiếu mã tham chiếu và trạng thái thông điệp; không gửi lại lệnh.
- Số tiền người nhận thấp hơn chỉ thị: xác định phí trung gian/ngân hàng hưởng, quy đổi và khoản khấu trừ hợp lệ.
- Phí đại lý không khớp biểu phí: đối chiếu thỏa thuận đại lý, mã phí, đồng tiền và chứng từ.
- Ngày giá trị giữa các chặng khác nhau: xác định lịch đồng tiền, cut-off, ngày nghỉ và quy tắc của từng ngân hàng.
- Giao dịch bị trả lại nhưng tài khoản khách hàng chưa được hoàn: theo dõi khoản tiền quay về, phí và bút toán hoàn.
- Một lệnh có nhiều thông điệp do gửi lại: phân biệt thông điệp lặp với giao dịch tài chính mới bằng mã tham chiếu/khóa nhận diện.

Giao dịch chưa rõ kết quả phải có tuổi tồn đọng, ngân hàng đang giữ xử lý, số tiền/đồng tiền, trạng thái tài khoản Nostro, phí đã khấu trừ, mã tham chiếu, người phụ trách và thời hạn tra soát. Không tự đánh dấu hoàn tất hoặc hoàn tiền khi chưa có bằng chứng từ chặng cuối.

## 15. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm hoặc sau kỳ nghỉ, nhiều lệnh có thể cùng đi qua một ngân hàng đại lý. Tải cao không được làm mất liên kết giữa chỉ thị và tiền quyết toán, cũng không được ghi Nợ trùng khách hàng.

**Độ trễ:** đo riêng thời gian tiếp nhận/kiểm tra tại ngân hàng gửi, thời gian gửi thông điệp, thời gian phản hồi của ngân hàng đại lý và thời gian ngân hàng hưởng ghi Có. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho kiểm tra và ghi nhận nội bộ sau khi đủ điều kiện; thời gian qua ngân hàng đại lý/hệ thống thanh toán phải có SLA riêng theo tuyến, đồng tiền và múi giờ. Không dùng SLA nội bộ để cam kết thời điểm người thụ hưởng nhận tiền nếu chặng ngoài ngân hàng chưa xác nhận.

**Tính đúng số dư:** mỗi lệnh chỉ được ghi Nợ khách hàng một lần. Các lệnh độc lập đồng thời phải được kiểm tra số dư khả dụng và hạn mức cộng dồn; khoản đang giữ không được tính hai lần khi chuyển sang hạch toán. Biến động Nostro phải khớp với các khoản thanh toán đã gửi/được đại lý xử lý.

**Tính đúng phí và ngoại tệ:** phí từng ngân hàng và tỷ giá áp dụng phải gắn với giao dịch gốc. Gửi lại cùng chỉ thị không tạo thêm phí, tỷ giá mới hoặc khoản thanh toán mới. Hai lệnh độc lập phải được tính phí và kiểm tra hạn mức riêng.

**Tính đúng trạng thái:** hệ thống phải phân biệt đã ghi Nợ khách hàng, đã gửi thông điệp, đại lý đã ghi Nợ Nostro, ngân hàng hưởng đã nhận và người thụ hưởng đã được ghi Có. Không chuyển trạng thái sang hoàn tất chỉ dựa trên phản hồi trung gian.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi ngân hàng gửi đã ghi Nợ hoặc gửi lệnh, tra cứu cùng mã tham chiếu trước khi thử lại. Nếu đại lý đã ghi Nợ Nostro nhưng chưa có xác nhận của ngân hàng hưởng, giữ trạng thái đang tra soát và đối chiếu sao kê đại lý. Không gửi lệnh mới hoặc hoàn tiền cho khách hàng cho đến khi xác định tiền đang ở đâu và nghĩa vụ đã được xử lý thế nào.

**Đối soát sau tải cao:** tổng hợp giao dịch đã gửi, giao dịch chưa có xác nhận, khoản Nostro đã ghi Nợ, phí đại lý chưa đối chiếu, giao dịch trả lại và khoản chưa ghi Có người thụ hưởng. Mỗi ngoại lệ phải có mã tham chiếu, số tiền, đồng tiền, tuổi tồn đọng và ngân hàng chịu trách nhiệm tiếp theo.

## 16. Ví dụ tổng hợp: chuyển USD qua ngân hàng đại lý

Khách hàng A tại ngân hàng gửi S yêu cầu chuyển 10.000 USD cho B có tài khoản tại ngân hàng hưởng R. S không có tài khoản USD trực tiếp tại R nhưng có Nostro USD tại ngân hàng đại lý C. R cũng có tài khoản USD tại C. Giả sử người chuyển chịu phí theo thỏa thuận, phí đại lý đã được xác định riêng và không xét thuế.

1. **Tiếp nhận tại S:** S xác minh A, tài khoản nguồn USD, quyền chuyển, số dư khả dụng, mục đích, hồ sơ hỗ trợ, thông tin B và tài khoản tại R.
2. **Tính phí và xác nhận:** S thông báo số tiền 10.000 USD, phí ngân hàng gửi và phí đại lý dự kiến theo thỏa thuận; A xác nhận chỉ thị và cách phân bổ phí.
3. **Ghi Nợ tại S:** S ghi Nợ tài khoản USD của A 10.000 USD cộng phí S thu nếu có; đồng thời ghi nhận nghĩa vụ thanh toán qua đại lý.
4. **Gửi chỉ thị:** S gửi thông tin thanh toán đến C theo tuyến đã chọn, gắn mã tham chiếu để tra cứu.
5. **Xử lý tại C:** C kiểm tra chỉ thị và số dư Vostro của S; ghi Nợ Vostro của S 10.000 USD (cộng phí C khấu trừ nếu thỏa thuận cho phép) và ghi Có Vostro của R theo số tiền chuyển tiếp.
6. **Nhận tại R:** R nhận thông tin và xác nhận khoản tiền qua tài khoản Nostro tại C; R kiểm tra tài khoản B, tên người thụ hưởng và các yêu cầu tuân thủ.
7. **Ghi Có B:** nếu điều kiện đạt, R ghi Nợ Nostro tại C và ghi Có tài khoản USD của B 10.000 USD hoặc số tiền ròng sau khoản phí B chịu nếu có.
8. **Xác nhận và đối soát:** R gửi xác nhận trạng thái theo tuyến; S đối chiếu thông điệp, sao kê Nostro, phí và trạng thái cuối. Chỉ khi có bằng chứng ghi Có tại R mới thông báo người thụ hưởng đã được ghi Có.

Nếu A gửi lại cùng lệnh do timeout sau bước 4, S tra cứu mã tham chiếu và trả trạng thái hiện tại; không ghi Nợ A hoặc gửi lệnh thanh toán mới lần hai. Nếu A chủ động gửi thêm 10.000 USD với mã lệnh khác, đó là giao dịch độc lập và phải kiểm tra lại số dư, hạn mức, phí và hồ sơ.

Nếu C đã ghi Nợ Vostro của S nhưng R chưa ghi Có B, S không được tự động hoàn tiền cho A. S cần tra soát C/R, xác định tiền đang nằm ở tài khoản nào, có bị giữ hoặc trả lại không, rồi mới thực hiện bút toán hoàn/điều chỉnh phù hợp.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| INTL-001-01 | Khách hàng gửi lệnh chuyển tiền quốc tế đủ hồ sơ. | Ngân hàng gửi xác minh người chuyển, tài khoản nguồn, người thụ hưởng, mục đích, chứng từ, số dư và quyền trước khi gửi. |
| INTL-001-02 | Tuyến thanh toán có ngân hàng đại lý trung gian. | Xác định đúng ngân hàng đại lý, đồng tiền, quan hệ tài khoản, phí và mã tham chiếu cho từng chặng. |
| INTL-001-03 | Ngân hàng gửi ghi Nợ khách hàng nhưng lệnh mới được gửi đi. | Trạng thái thể hiện đã ghi Nợ/đã gửi; không hiển thị người thụ hưởng đã nhận tiền. |
| INTL-001-04 | Ngân hàng đại lý ghi Nợ Nostro của ngân hàng gửi. | Số dư Nostro giảm đúng số tiền/đồng tiền và có thể đối chiếu với chỉ thị, sao kê đại lý và mã tham chiếu. |
| INTL-001-05 | Ngân hàng đại lý chuyển tiếp tiền sang ngân hàng hưởng. | Ghi nhận đúng tài khoản Vostro/Nostro, số tiền, phí, ngày giá trị và trạng thái chuyển tiếp. |
| INTL-001-06 | Ngân hàng hưởng nhận thông tin nhưng chưa nhận/hoàn tất tiền cover theo quy trình. | Không tự ghi Có người thụ hưởng nếu chưa đủ căn cứ; trạng thái thông tin và trạng thái tiền được phân biệt. |
| INTL-001-07 | Ngân hàng hưởng nhận tiền và tài khoản thụ hưởng hợp lệ. | Ghi Có đúng tài khoản, đồng tiền và số tiền ròng; gửi xác nhận theo tuyến. |
| INTL-001-08 | Tài khoản thụ hưởng sai, đóng hoặc bị hạn chế ghi Có. | Từ chối/giữ/trả lại theo quy trình; không ghi Có sai tài khoản; có mã lý do và trạng thái tiền. |
| INTL-001-09 | Giao dịch có phí OUR/SHA/BEN hoặc quy ước tương đương. | Phân bổ đúng phí theo tuyến và thỏa thuận; số tiền người nhận được giải thích được từ chỉ thị và các khoản khấu trừ. |
| INTL-001-10 | Ngân hàng đại lý khấu trừ phí. | Phí được thể hiện riêng, có căn cứ/thỏa thuận và đối chiếu được giữa sao kê Nostro, số tiền chuyển tiếp và số tiền nhận. |
| INTL-001-11 | Ngân hàng đại lý yêu cầu bổ sung thông tin. | Ngân hàng gửi xác minh từ hồ sơ/chủ thể có thẩm quyền; không tự điền dữ liệu phỏng đoán; lưu yêu cầu và phản hồi. |
| INTL-001-12 | Giao dịch bị từ chối hoặc trả lại sau khi đã ghi Nợ khách hàng. | Theo dõi tiền qua từng ngân hàng; xác định phí, đồng tiền, tỷ giá hoàn và chỉ ghi Có lại khách hàng khi có căn cứ tiền quay về. |
| INTL-001-13 | Khách hàng gửi lại cùng lệnh sau timeout. | Trả về cùng mã tham chiếu/trạng thái; không ghi Nợ, gửi thanh toán hoặc thu phí lần hai. |
| INTL-001-14 | Khách hàng chủ động gửi hai lệnh riêng cùng số tiền/người nhận. | Hai lệnh có mã riêng được kiểm tra và xử lý độc lập; mỗi lệnh có bút toán/phí riêng nếu hợp lệ. |
| INTL-001-15 | Thông điệp thanh toán và luồng cover đến khác thời điểm. | Liên kết được hai luồng; không ghi Có sớm ngoài hạn mức/thỏa thuận; giao dịch chờ có chủ thể xử lý. |
| INTL-001-16 | Đối soát cuối ngày giữa khách hàng, Nostro/Vostro và ngân hàng hưởng. | Mã tham chiếu, số tiền, đồng tiền, ngày giá trị, phí và trạng thái khớp; sai lệch có người phụ trách. |
| INTL-001-17 | Nhiều lệnh cùng sử dụng hạn mức hoặc số dư nguồn ở tải cao. | Mỗi lệnh được ghi Nợ một lần; hạn mức cộng dồn và khoản giữ chính xác; không vượt số dư khả dụng. |
| INTL-001-18 | Kiểm tra độ trễ ở tải thiết kế. | Đạt p95/p99 đã thống nhất cho xử lý nội bộ; SLA ngân hàng đại lý và thời gian người thụ hưởng nhận tiền được đo riêng theo tuyến. |
| INTL-001-19 | Giao dịch đã ghi Nợ nhưng trạng thái cuối chưa rõ. | Có mã tham chiếu, ngân hàng đang giữ, số tiền/đồng tiền, tuổi tồn đọng và bước tra soát; không gửi lệnh thay thế hoặc hoàn tiền tùy tiện. |
| INTL-001-20 | Giao dịch có nhiều ngân hàng trung gian. | Truy vết được từng chặng, từng khoản phí, tài khoản đại lý và trạng thái chuyển tiếp đến khi ghi Có hoặc trả lại. |

Khi nghiệm thu, cần kiểm tra độc lập trách nhiệm của ngân hàng gửi, từng ngân hàng đại lý và ngân hàng hưởng. Chỉ kiểm tra thông điệp gửi thành công hoặc tài khoản khách hàng bị ghi Nợ chưa đủ để xác nhận chuyển tiền quốc tế hoàn tất. Phải chứng minh được tiền đã đi qua tuyến, phí đã phân bổ đúng, tài khoản người thụ hưởng đã được ghi Có hoặc giao dịch đã được trả lại có kiểm soát.

## 18. Thuật ngữ nghiệp vụ

- **Ngân hàng gửi (sending/ordering bank):** ngân hàng tiếp nhận chỉ thị của người chuyển và khởi tạo thanh toán quốc tế.
- **Ngân hàng đại lý (correspondent bank):** ngân hàng cung cấp tài khoản hoặc dịch vụ thanh toán cho ngân hàng khác để chuyển tiền qua một đồng tiền/tuyến.
- **Ngân hàng trung gian (intermediary bank):** ngân hàng tham gia một hoặc nhiều chặng chuyển tiếp giữa ngân hàng gửi và ngân hàng hưởng.
- **Ngân hàng hưởng (beneficiary bank):** ngân hàng phục vụ người thụ hưởng và xử lý ghi Có tài khoản đích.
- **Ngân hàng thụ hưởng/beneficiary:** thuật ngữ chỉ ngân hàng nhận tiền cho người thụ hưởng; cần phân biệt với chính người thụ hưởng là khách hàng.
- **Nostro:** tài khoản của ngân hàng tại một ngân hàng khác.
- **Vostro:** tài khoản của ngân hàng đối tác được duy trì trên sổ của ngân hàng đang xem xét.
- **Tài khoản đại lý:** tài khoản dùng để ghi nhận tiền giữa các ngân hàng có quan hệ đại lý.
- **Ngân hàng cover:** ngân hàng hoặc tuyến xử lý khoản tiền quyết toán riêng cho một chỉ thị thanh toán trong cơ chế cover.
- **Luồng chỉ thị:** luồng thông tin thanh toán giữa người gửi và các ngân hàng tham gia.
- **Luồng quyết toán:** luồng tiền và bút toán giữa các ngân hàng thông qua tài khoản đại lý/hệ thống thanh toán.
- **OUR/SHA/BEN:** các quy ước phân bổ phí chuyển tiền quốc tế; cách áp dụng phụ thuộc tuyến và thỏa thuận.
- **Mã tham chiếu:** định danh dùng để tra cứu và liên kết chỉ thị, thông điệp, bút toán và trạng thái giữa các ngân hàng.

Điều kiện tuyến thanh toán, thông tin bắt buộc, phí, ngày giá trị, thời gian xử lý và kiểm soát tuân thủ phải căn cứ quy định, thỏa thuận đại lý và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là phân định đúng trách nhiệm từng ngân hàng, liên kết được luồng thông tin với luồng tiền, chỉ xác nhận người thụ hưởng đã nhận khi có bằng chứng ghi Có, và tra soát giao dịch chưa rõ kết quả trước khi gửi lại hoặc hoàn tiền.
