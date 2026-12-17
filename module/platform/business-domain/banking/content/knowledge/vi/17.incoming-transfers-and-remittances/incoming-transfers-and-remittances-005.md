# Nhận tiền khác đồng tiền của tài khoản đích

Nhận tiền khác đồng tiền của tài khoản đích là tình huống ngân hàng nhận một khoản chuyển tiền/kiều hối bằng đồng tiền A nhưng người thụ hưởng yêu cầu ghi Có vào tài khoản mang đồng tiền B. Ngân hàng phải xác định khoản tiền thực tế đã đến, kiểm tra người thụ hưởng và điều kiện nhận tiền, xác định tỷ giá mua áp dụng, tính phí/thuế nếu có, rồi ghi Có đúng số tiền bằng đồng tiền tài khoản đích.

Ví dụ, người gửi chuyển 1.000 USD cho người nhận có tài khoản VND. Ngân hàng hưởng nhận khoản tiền USD qua tài khoản Nostro hoặc ngân hàng đại lý, sau đó quy đổi sang VND và ghi Có tài khoản người nhận theo tỷ giá được áp dụng. Số tiền ghi Có không chỉ phụ thuộc số tiền ghi trên thông điệp chuyển tiền mà còn phụ thuộc số tiền thực tế ngân hàng nhận được sau các khoản phí trung gian, tỷ giá, phí ngân hàng hưởng và điều kiện ghi Có.

Không được coi việc nhận được thông điệp thanh toán là đã nhận đủ tiền. Cũng không được ghi Có vào tài khoản VND bằng cách lấy số USD trên thông điệp nhân với một tỷ giá bất kỳ. Giao dịch phải truy vết được từ chỉ thị người gửi, thông điệp thanh toán, khoản tiền cover thực nhận, tỷ giá, phí, bút toán Nostro và số tiền ghi Có tài khoản thụ hưởng.

Khi phân tích nghiệp vụ, cần phân biệt:

- **Đồng tiền chỉ thị:** đồng tiền và số tiền người gửi yêu cầu chuyển.
- **Đồng tiền quyết toán đến:** đồng tiền và số tiền thực tế được ngân hàng hưởng nhận qua ngân hàng đại lý/hệ thống thanh toán.
- **Đồng tiền tài khoản đích:** đồng tiền mà tài khoản người thụ hưởng được mở và ghi sổ.
- **Số tiền thực nhận:** khoản tiền quyết toán đã đến, sau các khoản khấu trừ của ngân hàng trung gian nếu có.
- **Tỷ giá mua áp dụng:** tỷ giá ngân hàng dùng để mua đồng tiền đến và trả giá trị bằng đồng tiền tài khoản đích.
- **Số tiền ghi Có:** số tiền cuối cùng được ghi vào tài khoản thụ hưởng sau quy đổi và khấu trừ hợp lệ.

## 1. Phân biệt đồng tiền chỉ thị, đồng tiền quyết toán và đồng tiền tài khoản

Ba đồng tiền này có thể trùng hoặc khác nhau. Việc xác định đúng từng loại giúp ngân hàng không nhầm số tiền ghi trên thông điệp với số tiền thực tế có thể ghi Có.

| Đại lượng | Ví dụ | Vai trò trong xử lý |
|---|---|---|
| Đồng tiền chỉ thị | Người gửi yêu cầu chuyển 1.000 USD. | Xác định nghĩa vụ ban đầu theo chỉ thị và thông tin thanh toán. |
| Đồng tiền quyết toán đến | Ngân hàng hưởng nhận 990 USD vào Nostro USD sau phí trung gian 10 USD. | Xác định số tiền thực tế ngân hàng có thể sử dụng để xử lý, trừ khi có cơ chế bù trừ/ứng trước khác đã được phê duyệt. |
| Đồng tiền tài khoản đích | Người thụ hưởng có tài khoản VND. | Xác định đồng tiền cần ghi Có sau khi quy đổi. |

Nếu thông điệp ghi 1.000 USD nhưng khoản tiền cover thực tế chỉ về 990 USD, ngân hàng phải xác định nguyên nhân chênh lệch trước khi ghi Có. Có thể phí ngân hàng đại lý đã bị khấu trừ, khoản tiền bị chuyển thiếu hoặc thông điệp và cover không khớp. Không tự động coi 990 USD là đủ nghĩa vụ 1.000 USD, cũng không ghi Có tương đương 1.000 USD bằng cách tự bù phần thiếu nếu chưa có căn cứ.

Nếu ngân hàng nhận được 1.000 USD và tài khoản đích cũng là USD, không phát sinh quy đổi đồng tiền; vẫn phải kiểm tra phí, tài khoản, trạng thái và điều kiện ghi Có. Nếu tài khoản đích là VND, EUR hoặc đồng tiền khác, phải có quy tắc quy đổi và khách hàng phải được thông báo theo điều khoản sản phẩm.

## 2. Luồng tiếp nhận tiền đến và trách nhiệm của ngân hàng hưởng

Một khoản chuyển tiền quốc tế đến thường trải qua các bước:

1. Ngân hàng hưởng nhận thông tin thanh toán từ ngân hàng gửi hoặc ngân hàng đại lý.
2. Ngân hàng tra cứu khoản tiền cover đã đến tài khoản Nostro hoặc trạng thái quyết toán của tuyến.
3. Ngân hàng liên kết thông điệp với khoản tiền thực nhận bằng mã tham chiếu, số tiền, đồng tiền, ngày giá trị và thông tin ngân hàng gửi.
4. Ngân hàng xác minh người thụ hưởng, tài khoản đích, mục đích và thông tin cần thiết theo quy định/sản phẩm.
5. Ngân hàng xác định có phải quy đổi đồng tiền hay không, lấy tỷ giá mua phù hợp và tính số tiền ghi Có.
6. Ngân hàng tính phí/thuế theo bên chịu phí và điều khoản; xác định số tiền ròng người thụ hưởng nhận.
7. Ngân hàng ghi Có tài khoản đích hoặc chuyển khoản tiền sang trạng thái chờ xử lý nếu chưa đủ điều kiện.
8. Ngân hàng phát hành thông báo/biên nhận và gửi xác nhận trạng thái qua tuyến thanh toán khi được hỗ trợ.

Ngân hàng hưởng phải phân biệt thông tin thanh toán với tiền thực nhận. Thông điệp có thể đến trước khoản cover; khoản cover có thể đến trước khi hoàn tất kiểm tra người thụ hưởng; hoặc cả hai đến nhưng ngân hàng chưa thể ghi Có vì tài khoản đích bị hạn chế. Trạng thái phải thể hiện rõ bên nào đang xử lý và điều kiện nào còn thiếu.

Nếu ngân hàng cho phép ghi Có trước khi nhận đủ tiền cover, đây là quyết định cấp tín dụng/ứng trước hoặc chấp nhận rủi ro thanh toán theo chính sách. Phải có hạn mức, thẩm quyền, điều kiện và bút toán theo dõi rõ; không mặc định áp dụng cho mọi khoản kiều hối.

## 3. Hồ sơ và điều kiện nhận tiền

Thông tin cần có phụ thuộc tuyến thanh toán, loại khách hàng, đồng tiền và mục đích. Hồ sơ tối thiểu thường cần nhận diện được:

- Người gửi: họ tên/tên tổ chức và thông tin định danh theo thông điệp.
- Người thụ hưởng: tên, tài khoản hoặc định danh nhận tiền, ngân hàng hưởng và thông tin liên hệ cần thiết.
- Ngân hàng gửi và ngân hàng đại lý: mã ngân hàng, quốc gia, tham chiếu thanh toán và thông tin tuyến.
- Số tiền, đồng tiền chỉ thị, đồng tiền quyết toán và ngày giá trị.
- Nội dung/mục đích chuyển tiền và chứng từ hỗ trợ khi thuộc trường hợp cần kiểm tra.
- Chỉ thị phân bổ phí và thông tin về phí đã bị khấu trừ ở các chặng.
- Mã tham chiếu xuyên suốt để liên kết thông điệp, khoản cover và giao dịch ghi Có.

Trước khi ghi Có, ngân hàng kiểm tra:

| Nhóm kiểm tra | Câu hỏi nghiệp vụ |
|---|---|
| Tài khoản đích | Tài khoản tồn tại, đúng chủ thể, đúng đồng tiền và được phép ghi Có không? |
| Người thụ hưởng | Tên/định danh có khớp dữ liệu tài khoản ở mức yêu cầu không? |
| Trạng thái tài khoản | Có bị đóng, phong tỏa, hạn chế ghi Có hoặc yêu cầu xử lý đặc biệt không? |
| Thông tin thanh toán | Mã tham chiếu, số tiền, đồng tiền và ngân hàng gửi có nhất quán không? |
| Mục đích/chứng từ | Có cần bổ sung thông tin hoặc chứng từ theo loại giao dịch và quy định không? |
| Tuân thủ | Có cảnh báo cần làm rõ hoặc phê duyệt theo chính sách không? |
| Quyền xử lý | Nhân viên/người duyệt có quyền giải phóng khoản tiền chờ hoặc chấp thuận ngoại lệ không? |
| Quy đổi ngoại tệ | Tài khoản đích khác đồng tiền đến; có cơ chế quy đổi và tỷ giá có hiệu lực không? |

Nếu tên người thụ hưởng không khớp hoặc thiếu thông tin bắt buộc, ngân hàng không tự sửa theo suy đoán. Giao dịch được giữ để làm rõ, từ chối hoặc trả lại theo quy trình. Nếu tài khoản đích không được phép nhận tiền, ngân hàng không ghi Có chỉ vì khoản cover đã đến.

## 4. Xác định tỷ giá mua khi nhận ngoại tệ

Khi ngân hàng nhận USD và trả VND vào tài khoản người thụ hưởng, ngân hàng đang mua USD và thanh toán giá trị bằng VND. Vì vậy, tỷ giá thường dùng là **tỷ giá mua USD của ngân hàng** theo cặp tiền và quy ước yết giá áp dụng. Không dùng tỷ giá bán USD cho tình huống ngân hàng mua USD từ khoản tiền đến.

| Tình huống | Góc nhìn ngân hàng | Tỷ giá thường áp dụng |
|---|---|---|
| Nhận USD, ghi Có tài khoản VND | Ngân hàng mua USD, trả VND. | Tỷ giá mua USD/VND. |
| Nhận EUR, ghi Có tài khoản VND | Ngân hàng mua EUR, trả VND. | Tỷ giá mua EUR/VND. |
| Nhận USD, ghi Có tài khoản EUR | Ngân hàng mua USD và trả EUR. | Tỷ giá mua theo cặp USD/EUR hoặc tỷ giá chéo đã phê duyệt. |
| Nhận VND, ghi Có tài khoản USD | Ngân hàng không nhận ngoại tệ USD; khách hàng đang nhận USD bằng VND nếu sản phẩm cho phép. | Tỷ giá bán USD theo quy ước sản phẩm. |

Tỷ giá phải luôn đi kèm cặp tiền và đơn vị yết giá. Ví dụ 1 USD = 24.900 VND nghĩa là một USD đổi được 24.900 VND. Nếu tỷ giá được yết ngược lại, phép tính phải đảo chiều tương ứng.

### 4.1. Công thức quy đổi

Khi tỷ giá được báo theo số đơn vị tiền tài khoản đích cho một đơn vị tiền đến:

**Số tiền quy đổi trước phí = Số tiền ngoại tệ thực nhận × Tỷ giá mua (đồng tiền đích/đồng tiền đến)**

Nếu tỷ giá được yết theo chiều ngược, phải chia thay vì nhân. Với tỷ giá chéo, ngân hàng phải xác định hai tỷ giá cấu thành và chiều mua/bán ở từng chặng; không tự dùng tỷ giá giữa hoặc một tỷ giá không được phê duyệt.

Ví dụ minh họa: ngân hàng nhận 1.000 USD, tài khoản đích là VND, tỷ giá mua được giả định là 24.900 VND/USD. Số tiền quy đổi trước phí là 24.900.000 VND. Đây chỉ là tỷ giá giả định để minh họa, không phải báo giá thực tế.

### 4.2. Nguồn tỷ giá và thời điểm áp dụng

Ngân hàng cần xác định nguồn tỷ giá: bảng tỷ giá công bố, tỷ giá theo phân khúc, tỷ giá thỏa thuận hoặc báo giá riêng được phê duyệt. Mỗi giao dịch cần lưu:

- Cặp tiền, chiều mua/bán và quy ước yết giá.
- Tỷ giá và số chữ số thập phân.
- Nguồn báo giá, phiên bản bảng giá và đơn vị có thẩm quyền.
- Thời điểm nhận khoản tiền, thời điểm lấy tỷ giá và thời điểm khóa tỷ giá.
- Ngày giá trị, thời hạn hiệu lực và quy tắc áp dụng khi nhận tiền ngoài giờ.
- Mã giao dịch và căn cứ khách hàng chấp thuận điều khoản quy đổi.

Nếu tiền đến vào ngày nghỉ hoặc sau giờ cut-off, sản phẩm phải quy định tỷ giá áp dụng là tỷ giá tại thời điểm nhận, ngày làm việc tiếp theo hay thời điểm xử lý thực tế. Không âm thầm dùng tỷ giá mới làm thay đổi số tiền người nhận mà không có căn cứ trong hợp đồng/điều khoản.

Nếu khách hàng được quyền lựa chọn giữ nguyên ngoại tệ, đổi sang đồng tiền tài khoản hoặc nhận vào một tài khoản ngoại tệ khác, ngân hàng phải ghi nhận chỉ thị hợp lệ. Nếu tài khoản đích chỉ nhận một đồng tiền và khách hàng đã chấp thuận quy đổi tự động theo điều khoản, áp dụng đúng quy tắc đã công bố. Khi không có căn cứ quy đổi, khoản tiền phải được giữ ở trạng thái chờ hướng dẫn hoặc xử lý theo quy định, không tự tạo giao dịch đổi tiền.

## 5. Số tiền thực nhận sau phí và cách xác định số tiền ghi Có

Số tiền ghi trên chỉ thị thanh toán có thể khác số tiền cover thực tế về đến ngân hàng hưởng do phí ngân hàng đại lý, phí hệ thống, khấu trừ hoặc sai lệch. Cần phân biệt:

| Đại lượng | Ý nghĩa |
|---|---|
| Số tiền chỉ thị | Số tiền người gửi yêu cầu ngân hàng gửi chuyển. |
| Số tiền cover thực nhận | Số tiền ngân hàng hưởng thực nhận qua tài khoản Nostro/hệ thống. |
| Phí trung gian đã khấu trừ | Khoản ngân hàng đại lý hoặc hệ thống đã trừ trước khi tiền đến. |
| Phí ngân hàng hưởng | Phí ngân hàng nhận thu theo biểu phí/thỏa thuận. |
| Số tiền quy đổi | Giá trị của số tiền thực nhận theo tỷ giá mua áp dụng. |
| Số tiền ghi Có ròng | Số tiền cuối cùng được ghi vào tài khoản người thụ hưởng. |

Nếu phí ngân hàng hưởng được thu bằng đồng tiền tài khoản đích sau quy đổi:

**Số tiền ghi Có ròng = Số tiền cover thực nhận × Tỷ giá mua - Phí ngân hàng hưởng - Thuế trên phí (nếu có)**

Nếu phí được khấu trừ bằng đồng tiền đến trước khi quy đổi:

**Số tiền ghi Có ròng = (Số tiền cover thực nhận - Phí khấu trừ bằng đồng tiền đến) × Tỷ giá mua - Các khoản thu bằng đồng tiền đích**

Hai cách tính cho kết quả khác nhau. Ngân hàng phải áp dụng đúng thỏa thuận phí và cách thu đã công bố; không trừ một khoản phí hai lần ở cả hai đồng tiền.

### 5.1. Ví dụ có phí ngân hàng đại lý và phí ngân hàng hưởng

Giả sử người gửi chỉ thị 1.000 USD. Ngân hàng đại lý khấu trừ 10 USD nên ngân hàng hưởng thực nhận 990 USD. Tỷ giá mua giả định là 24.900 VND/USD. Phí ngân hàng hưởng là 50.000 VND, thu sau quy đổi; không xét thuế trong ví dụ.

| Cấu phần | Số tiền |
|---|---:|
| Số tiền chỉ thị | 1.000 USD |
| Phí đại lý khấu trừ | 10 USD |
| Số tiền cover thực nhận | 990 USD |
| Giá trị quy đổi trước phí | 24.651.000 VND |
| Phí ngân hàng hưởng | 50.000 VND |
| Số tiền ghi Có ròng | 24.601.000 VND |

Nếu chỉ thị phí là OUR nhưng ngân hàng hưởng vẫn nhận thiếu 10 USD, không tự động kết luận người thụ hưởng phải chịu phần thiếu. Cần tra soát tuyến và thỏa thuận đại lý, xác định ai chịu khoản phí bị khấu trừ và xử lý theo hợp đồng/chính sách. Nếu chỉ thị SHA hoặc BEN cho phép khấu trừ phí ở các chặng, phải trình bày được khoản phí và số tiền ròng.

### 5.2. Khi số tiền cover không khớp thông điệp

Nếu số tiền thực nhận khác số tiền trên thông điệp, ngân hàng phải đối chiếu mã tham chiếu, đồng tiền, phí, ngân hàng gửi và ngân hàng đại lý. Chỉ ghi Có số tiền đã xác định được theo điều khoản. Nếu chênh lệch chưa rõ, đưa giao dịch vào trạng thái chờ tra soát; không tự cộng thêm hoặc trừ bớt tiền.

## 6. Phân bổ phí và thuế

Phí có thể do người gửi chịu, người nhận chịu hoặc được chia sẻ theo chỉ thị thanh toán và tuyến. Quy ước thường gặp:

| Quy ước | Ý nghĩa nghiệp vụ thường dùng | Ảnh hưởng |
|---|---|---|
| OUR | Người gửi chịu phí theo thỏa thuận/tuyến. | Mục tiêu là người nhận nhận đủ số tiền chỉ thị; phí có thể được thu riêng ở ngân hàng gửi hoặc quyết toán theo thỏa thuận. |
| SHA | Người gửi chịu phí ngân hàng gửi; người nhận chịu phí của ngân hàng trung gian/ngân hàng hưởng theo tuyến. | Số tiền cover hoặc số tiền ghi Có có thể thấp hơn số tiền chỉ thị. |
| BEN | Người nhận chịu phí được phép khấu trừ. | Phí có thể được trừ khỏi tiền đến trước khi ghi Có. |

Ý nghĩa và khả năng áp dụng OUR/SHA/BEN phụ thuộc đồng tiền, tuyến, hệ thống thanh toán và thỏa thuận. Không giả định mọi phí trung gian đều biết trước tại thời điểm ngân hàng gửi nhận lệnh.

Ngân hàng hưởng cần phân biệt:

- Phí ngân hàng đại lý đã bị khấu trừ trước khi tiền đến.
- Phí nhận tiền/kiều hối của chính ngân hàng hưởng.
- Phí chuyển đổi ngoại tệ hoặc biên độ tỷ giá.
- Phí bên thứ ba hoặc khoản thu hộ theo thỏa thuận.
- Thuế trên phí nếu dịch vụ thuộc diện chịu thuế.

Phí dịch vụ và chênh lệch tỷ giá là hai bản chất khác nhau. Không gộp biên độ mua/bán vào dòng phí nếu biểu phí không quy định như vậy. Thuế phụ thuộc bản chất dịch vụ và quy định có hiệu lực; không áp dụng một mức thuế chung cho mọi khoản nhận tiền quốc tế.

Nếu phí được thu từ tài khoản khác với tài khoản đích, cần kiểm tra quyền, trạng thái và số dư của tài khoản thu phí. Không tự động trừ phí từ số tiền nhận hoặc từ tài khoản khác khi khách hàng chưa chấp thuận và điều khoản không cho phép.

## 7. Làm tròn và độ chính xác tiền quy đổi

Số tiền quy đổi có thể có nhiều chữ số thập phân hơn đơn vị tiền nhỏ nhất được phép ghi Có. Ngân hàng phải quy định:

- Số chữ số thập phân của tỷ giá.
- Độ chính xác dùng trong phép tính nội bộ.
- Đơn vị nhỏ nhất của đồng tiền tài khoản đích.
- Phương pháp làm tròn và thời điểm làm tròn.
- Làm tròn trước hay sau khi trừ phí.
- Cách xử lý phần chênh lệch do làm tròn trong bút toán và chứng từ.

Ví dụ nhận 1.000 USD, tỷ giá mua giả định 24.900,25 VND/USD. Giá trị quy đổi là 24.900.250 VND. Nếu đồng tiền đích và quy tắc ghi sổ không có đơn vị nhỏ hơn 1 VND, số tiền ghi Có được làm tròn theo quy tắc đã phê duyệt. Không được làm tròn tùy tiện theo từng bước khiến số tiền ghi Có khác chứng từ.

Nếu phí được tính theo tỷ lệ, cần xác định cơ sở tính là số tiền chỉ thị, số tiền cover thực nhận hay số tiền sau khấu trừ của ngân hàng đại lý. Không tính phí trên số tiền chỉ thị nếu biểu phí quy định tính trên số tiền thực nhận, trừ khi điều khoản nêu rõ.

## 8. Tác động đến số dư tài khoản đích và trạng thái tiền

Ngân hàng cần phân biệt số dư sổ cái với số dư khả dụng. Khoản tiền đến có thể đã được nhận nhưng chưa được phép sử dụng do đang kiểm tra, chờ cover, chờ xác minh hoặc bị hạn chế.

| Trạng thái | Số dư sổ cái tài khoản đích | Số dư khả dụng | Cách xử lý |
|---|---|---|---|
| Chỉ nhận thông điệp, chưa có cover | Không đổi. | Không đổi. | Theo dõi chỉ thị; không ghi Có tiền chưa nhận, trừ trường hợp ứng trước được phê duyệt. |
| Có cover nhưng chưa xác định người thụ hưởng | Chưa ghi Có tài khoản khách hàng; theo dõi khoản phải trả/chờ. | Không tăng. | Tra soát thông tin và liên kết đúng người nhận. |
| Đã nhận cover, đang kiểm tra tuân thủ | Chưa ghi Có hoặc ghi nhận vào tài khoản chờ theo quy trình. | Chưa khả dụng. | Chờ kết quả kiểm tra/phê duyệt. |
| Đã xác định người nhận, chờ tỷ giá/khách hàng chỉ thị | Chưa ghi Có nếu chưa có căn cứ quy đổi. | Chưa khả dụng. | Giữ khoản tiền và yêu cầu xác nhận theo sản phẩm. |
| Đã quy đổi và ghi Có | Tăng theo số tiền ghi Có ròng bằng đồng tiền đích. | Tăng nếu không có hạn chế/giữ tiền. | Phát hành thông báo và lưu tỷ giá/phí/bút toán. |
| Đã ghi Có nhưng bị phong tỏa/hạn chế sử dụng | Tăng theo bút toán ghi Có. | Có thể không tăng tương ứng. | Thể hiện rõ hạn chế; không cho phép rút/chuyển vượt quyết định. |
| Bị từ chối trước ghi Có | Không đổi. | Không đổi. | Trả lại khoản tiền theo tuyến và theo dõi phí/chi phí hợp lệ. |
| Đã ghi Có rồi phát sinh hoàn trả | Không tự giảm bằng cách đổi trạng thái. | Chỉ giảm khi có bút toán ghi Nợ/đảo hợp lệ. | Tạo giao dịch mới có tham chiếu gốc và căn cứ. |

Không được đưa khoản tiền đang chờ vào số dư khả dụng chỉ vì thông điệp đã nhận. Nếu ngân hàng cho phép khách hàng sử dụng tiền trước khi cover quyết toán, phải có chính sách ứng trước, hạn mức, phê duyệt và cách ghi nhận rủi ro rõ ràng.

## 9. Bút toán minh họa khi nhận USD vào tài khoản VND

Các bút toán dưới đây chỉ minh họa quan hệ nghiệp vụ. Tên tài khoản, tỷ giá ghi sổ, cách ghi nhận chênh lệch tỷ giá và thời điểm hạch toán thực tế phụ thuộc hệ thống tài khoản và chính sách kế toán của ngân hàng.

Giả sử ngân hàng nhận 1.000 USD vào Nostro USD; tỷ giá mua khách hàng được áp dụng là 24.900 VND/USD; tài khoản đích là VND; phí ngân hàng hưởng là 50.000 VND và được khấu trừ sau quy đổi. Giả sử giá trị ghi sổ của 1.000 USD trên Nostro là 25.000.000 VND theo tỷ giá kế toán minh họa.

### 9.1. Khi nhận cover USD

Ngân hàng ghi nhận tài sản tiền gửi tại ngân hàng đại lý tăng và nghĩa vụ tiền đến chưa phân bổ tăng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Nostro USD tại ngân hàng đại lý | 25.000.000 VND tương đương 1.000 USD |  |
| Tiền chuyển đến chờ phân bổ/Phải trả chuyển tiền |  | 25.000.000 VND tương đương 1.000 USD |

Tại thời điểm này, chưa ghi Có tài khoản VND của khách hàng nếu chưa hoàn tất xác minh và quy đổi. Khoản tiền được theo dõi ở trạng thái chờ phân bổ.

### 9.2. Khi quy đổi và ghi Có người thụ hưởng

Giá trị khách hàng được hưởng trước phí là 24.900.000 VND. Sau phí 50.000 VND, số tiền ghi Có ròng là 24.850.000 VND. Chênh lệch giữa giá trị ghi sổ Nostro 25.000.000 VND và nghĩa vụ ghi Có/phí 24.950.000 VND là 50.000 VND theo giả định ví dụ.

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền chuyển đến chờ phân bổ/Phải trả chuyển tiền | 25.000.000 |  |
| Tiền gửi VND phải trả khách hàng |  | 24.850.000 |
| Thu nhập phí dịch vụ |  | 50.000 |
| Kết quả kinh doanh ngoại tệ/chênh lệch tỷ giá |  | 100.000 |
| **Tổng** | **25.000.000** | **25.000.000** |

Trong bảng trên, số chênh lệch 100.000 VND là phần còn lại sau khi ghi nhận phí 50.000 VND, theo các giả định số học. Tùy tỷ giá ghi sổ và cách ghi nhận phí, chênh lệch có thể là lãi hoặc lỗ; không mặc định toàn bộ chênh lệch mua/bán là doanh thu hoặc lợi nhuận kế toán.

Sổ phụ khách hàng chỉ thể hiện ghi Có 24.850.000 VND nếu phí được khấu trừ trước khi ghi Có. Nếu ngân hàng ghi Có đủ 24.900.000 VND rồi thu phí 50.000 VND bằng một dòng ghi Nợ riêng, sao kê phải thể hiện hai dòng và số dư cuối cùng tương đương. Không được vừa ghi Có ròng vừa ghi Nợ phí lần nữa.

## 10. Trạng thái xử lý từ nhận tiền đến ghi Có

| Trạng thái | Ý nghĩa nghiệp vụ | Bằng chứng cần có |
|---|---|---|
| Đã nhận thông điệp | Ngân hàng nhận chỉ thị thanh toán. | Mã tham chiếu, ngân hàng gửi, số tiền/đồng tiền và thời điểm nhận. |
| Chờ cover | Thông tin đã đến nhưng tiền chưa được xác nhận trong tài khoản quyết toán. | Trạng thái thông điệp, tra cứu Nostro và ngân hàng đại lý. |
| Đã nhận cover | Khoản tiền đã được ghi Có/đã quyết toán vào tài khoản Nostro theo bằng chứng. | Sao kê Nostro, thông báo quyết toán hoặc xác nhận ngân hàng đại lý. |
| Chờ xác minh | Thiếu hoặc cần kiểm tra người thụ hưởng, mục đích, chứng từ hoặc tuân thủ. | Hồ sơ giao dịch, yêu cầu bổ sung và người xử lý. |
| Chờ chỉ thị quy đổi | Chưa có căn cứ áp dụng tỷ giá hoặc khách hàng cần chọn phương thức nhận. | Điều khoản sản phẩm, báo giá và xác nhận của khách hàng nếu cần. |
| Đã khóa tỷ giá | Tỷ giá và thời điểm áp dụng đã được xác định theo quy tắc. | Mã báo giá/phiên bản bảng giá, tỷ giá và thời điểm khóa. |
| Chờ ghi Có | Đã đủ dữ liệu nhưng đang chờ phê duyệt hoặc xử lý cuối. | Quyết định phê duyệt và trạng thái khoản phải trả. |
| Đã ghi Có | Tài khoản đích đã được ghi Có theo sổ phụ. | Bút toán, số tiền, ngày hạch toán/ngày giá trị và số dư sau giao dịch. |
| Bị từ chối/trả lại | Không thể ghi Có và khoản tiền được trả lại/đang trả lại. | Mã lý do, chỉ thị trả lại, bút toán và trạng thái tiền. |
| Chưa rõ kết quả | Chưa xác định được cover, ghi Có hoặc trả lại đã hoàn tất chưa. | Mã tham chiếu, trạng thái Nostro, bút toán và yêu cầu tra soát. |

Một giao dịch có thể đã nhận cover nhưng vẫn chưa ghi Có người thụ hưởng. Cũng có thể đã ghi Có nội bộ nhưng chưa gửi được thông báo xác nhận qua tuyến. Trạng thái cần phản ánh đúng từng mốc; không gộp thành một nhãn thành công duy nhất.

## 11. Xử lý tài khoản đích không hợp lệ hoặc không cùng đồng tiền

Nếu tài khoản đích mang đồng tiền khác đồng tiền đến, ngân hàng chỉ được ghi Có sau khi xác định được cơ chế quy đổi hợp lệ. Các tình huống cần xử lý:

| Tình huống | Cách xử lý |
|---|---|
| Tài khoản đích nhận đúng đồng tiền đến | Ghi Có theo số tiền thực nhận sau phí hợp lệ; không cần quy đổi. |
| Tài khoản đích khác đồng tiền và có quy đổi tự động theo điều khoản | Lấy tỷ giá mua đúng thời điểm, tính số tiền, phí và ghi Có theo điều khoản. |
| Tài khoản đích khác đồng tiền nhưng cần khách hàng chọn | Giữ khoản tiền ở trạng thái chờ, gửi thông báo yêu cầu chỉ thị; không tự đổi tiền. |
| Tài khoản đích đã đóng | Không ghi Có; yêu cầu bổ sung tài khoản nhận hợp lệ hoặc trả lại theo tuyến. |
| Tài khoản đích bị hạn chế ghi Có | Xử lý theo phạm vi hạn chế và căn cứ pháp lý; không chuyển sang tài khoản khác để né hạn chế. |
| Tên người thụ hưởng không khớp | Giữ để làm rõ hoặc từ chối; không sửa tên/tài khoản theo suy đoán. |
| Người thụ hưởng có nhiều tài khoản khác đồng tiền | Chỉ ghi Có tài khoản đã được chỉ định hoặc tài khoản thay thế có xác nhận hợp lệ. |
| Thiếu thông tin mục đích/chứng từ | Yêu cầu bổ sung hoặc chuyển kiểm tra theo thẩm quyền; theo dõi khoản tiền trong trạng thái chờ. |

Nếu không thể ghi Có, ngân hàng phải theo dõi khoản tiền phải trả/chờ xử lý theo đồng tiền thực nhận. Không tự động chuyển sang đồng tiền khác hoặc mở tài khoản mới cho người nhận khi chưa có căn cứ.

## 12. Từ chối, hoàn trả và điều chỉnh sau khi nhận tiền

### 12.1. Từ chối trước khi ghi Có

Nếu ngân hàng từ chối trước khi ghi Có, khoản tiền được giữ ở trạng thái chờ trả lại hoặc chờ hướng dẫn. Ngân hàng xác định lý do, ngân hàng gửi/đại lý cần nhận thông tin và khoản phí đã phát sinh. Bút toán phải phản ánh đúng khoản tiền đang nằm trong Nostro hoặc tài khoản chờ; không ghi Có rồi ghi Nợ khách hàng nếu chưa từng ghi Có.

### 12.2. Hoàn trả sau khi đã ghi Có

Nếu khoản tiền đã được ghi Có cho người thụ hưởng rồi phát sinh yêu cầu thu hồi/hoàn trả, ngân hàng phải kiểm tra căn cứ và khả năng thu hồi. Không tự động ghi Nợ tài khoản khách hàng nếu không có quyền, chấp thuận hoặc căn cứ pháp lý. Nếu tài khoản còn đủ tiền và quy trình cho phép, thực hiện giao dịch hoàn trả có tham chiếu; nếu tiền đã được sử dụng, xử lý theo thỏa thuận và quy định.

### 12.3. Chênh lệch tỷ giá khi hoàn trả

Nếu khoản tiền gốc đến bằng USD, được đổi sang VND rồi sau đó hoàn trả bằng USD, số tiền VND đã ghi Có không nhất thiết bằng giá trị USD khi hoàn theo tỷ giá hiện tại. Cần xác định:

- Hoàn toàn bộ hay một phần.
- Hoàn bằng đồng tiền gốc hay đồng tiền tài khoản đích.
- Tỷ giá hoàn theo giao dịch gốc, tỷ giá hiện tại hay điều khoản hoàn trả.
- Bên chịu chênh lệch tỷ giá và phí ngân hàng đại lý.
- Phí ngân hàng hưởng đã thu có được hoàn không.
- Chứng từ điều chỉnh và bút toán liên kết giao dịch gốc.

Không mặc định dùng tỷ giá hiện tại để thu hồi số tiền đã ghi Có hoặc hoàn nguyên số tiền danh nghĩa. Mọi điều chỉnh phải có căn cứ, phê duyệt và dấu vết.

## 13. Phân biệt gửi lại cùng lệnh với hai khoản tiền đến hợp lệ

Ngân hàng có thể nhận lại cùng một thông điệp do ngân hàng gửi gửi lại khi chưa nhận được xác nhận. Đồng thời, một người thụ hưởng có thể hợp lệ nhận hai khoản tiền cùng số tiền, cùng người gửi và cùng đồng tiền. Phải phân biệt hai tình huống.

### 13.1. Cùng một lệnh được gửi lại

Nếu cùng mã tham chiếu/khóa nhận diện và cùng nội dung chỉ thị được gửi lại, ngân hàng tra cứu khoản tiền gốc và trả về cùng trạng thái. Chỉ ghi Có một lần, chỉ quy đổi một lần và chỉ thu phí một lần cho cùng sự kiện nhận tiền. Không tạo khoản phải trả mới, không ghi tăng Nostro lần hai nếu không có cover mới và không ghi Có khách hàng lần hai.

Nếu thông điệp được gửi lại nhưng khoản cover chưa đến, tiếp tục chờ cover theo giao dịch gốc. Nếu cover đã đến nhưng ghi Có chưa hoàn tất, tiếp tục xử lý giao dịch gốc. Nếu giao dịch đã ghi Có, trả về mã giao dịch cũ và trạng thái đã ghi Có.

### 13.2. Hai khoản tiền đến độc lập

Hai khoản tiền có mã tham chiếu/định danh thanh toán khác nhau và có hai khoản cover thực tế riêng là hai giao dịch độc lập, kể cả khi cùng người gửi, cùng người nhận, cùng số tiền và cùng ngày. Mỗi khoản phải được kiểm tra, quy đổi, tính phí và ghi Có riêng.

Ví dụ người gửi chủ động chuyển 500 USD hai lần cho cùng người nhận. Nếu ngân hàng nhận hai khoản cover 500 USD với hai tham chiếu khác nhau, hai giao dịch có thể được ghi Có riêng. Không gộp thành một khoản 1.000 USD nếu chứng từ và yêu cầu cần thể hiện hai lần nhận.

Không chỉ dựa vào tên người gửi, số tiền và thời điểm để kết luận khoản đến bị trùng. Cần đối chiếu mã tham chiếu, ngân hàng gửi, tài khoản nguồn nếu có, nội dung chỉ thị, số tiền cover thực tế và bằng chứng thanh toán.

## 14. Chứng từ và thông tin thông báo cho người thụ hưởng

Thông báo ghi Có cần giúp người thụ hưởng hiểu vì sao số tiền nhận khác số tiền trên thông điệp gốc. Tùy kênh và chính sách, thông báo nên có:

| Trường thông tin | Nội dung |
|---|---|
| Mã giao dịch nội bộ | Mã tra cứu của ngân hàng hưởng. |
| Mã tham chiếu bên gửi | Tham chiếu thanh toán để tra soát với ngân hàng gửi/đại lý. |
| Người gửi | Tên và thông tin được phép hiển thị. |
| Số tiền/đồng tiền chỉ thị | Số tiền gốc theo thông tin thanh toán. |
| Số tiền/đồng tiền thực nhận | Số tiền cover ngân hàng thực nhận và đồng tiền quyết toán. |
| Phí trung gian | Khoản phí đã bị khấu trừ nếu ngân hàng có thông tin. |
| Tỷ giá mua | Tỷ giá, cặp tiền, đơn vị yết giá và thời điểm áp dụng. |
| Phí ngân hàng hưởng | Phí nhận tiền/kiều hối và thuế nếu có. |
| Số tiền ghi Có | Số tiền ròng được ghi vào tài khoản đích. |
| Ngày giao dịch/ngày hạch toán/ngày giá trị | Các mốc ngày có ý nghĩa đối với khoản tiền đến. |
| Trạng thái | Đã ghi Có, đang chờ, bị từ chối hoặc đã hoàn trả. |

Nếu phí trung gian chưa được xác định, không ghi một con số ước tính như phí thực tế. Có thể nêu số tiền ngân hàng nhận được và trạng thái tra soát để khách hàng hiểu phần chênh lệch đang được kiểm tra.

## 15. Đối soát cuối ngày giữa thông điệp, Nostro và tài khoản khách hàng

Đối soát cần chứng minh được quan hệ giữa khoản tiền thực nhận, tỷ giá, phí, bút toán và số tiền ghi Có. Các nhóm dữ liệu cần khớp:

| Nhóm đối chiếu | Nội dung |
|---|---|
| Thông điệp thanh toán | Mã tham chiếu, người gửi, người nhận, ngân hàng gửi/đại lý, số tiền và đồng tiền chỉ thị. |
| Cover/Nostro | Số tiền thực nhận, đồng tiền, ngày giá trị, sao kê Nostro và phí bị khấu trừ. |
| Tỷ giá | Cặp tiền, chiều mua, tỷ giá, nguồn, phiên bản và thời điểm áp dụng. |
| Phép quy đổi | Số tiền cover, số tiền quy đổi, quy tắc làm tròn và phần chênh lệch. |
| Phí/thuế | Phí trung gian, phí ngân hàng hưởng, bên chịu phí, mã phí và thuế nếu có. |
| Tài khoản thụ hưởng | Số tiền ghi Có, ngày hạch toán/ngày giá trị, số dư trước/sau và trạng thái hạn chế. |
| Sổ cái | Nostro, khoản phải trả/chờ phân bổ, tiền gửi khách hàng, doanh thu phí và kết quả ngoại tệ. |
| Hoàn trả/điều chỉnh | Mã giao dịch gốc, số tiền, đồng tiền, tỷ giá hoàn, lý do và phê duyệt. |

Các sai lệch thường gặp:

- Thông điệp ghi 1.000 USD nhưng Nostro chỉ nhận 990 USD: tra soát phí trung gian hoặc thiếu cover; không ghi Có theo số tiền thông điệp nếu chưa có căn cứ.
- Nostro đã nhận tiền nhưng chưa xác định được người thụ hưởng: giữ ở khoản phải trả/chờ phân bổ và tra soát thông tin.
- Đã xác định người nhận nhưng chưa có tỷ giá/đồng ý quy đổi: giữ trạng thái chờ, không tự đổi ngoại tệ.
- Số tiền ghi Có khác phép quy đổi: kiểm tra tỷ giá mua, thời điểm, phí, thuế và quy tắc làm tròn.
- Phí bị khấu trừ hai lần: đối chiếu phí trung gian và phí ngân hàng hưởng; hoàn/điều chỉnh nếu thu sai.
- Đã ghi Có khách hàng nhưng Nostro chưa có cover: xác định có ứng trước được phê duyệt hay là sai lệch hạch toán.
- Giao dịch đã ghi Có nhưng thông điệp bị gửi lại: nhận diện cùng tham chiếu và không ghi Có lần hai.
- Hai khoản tiền độc lập bị gộp: tách theo mã tham chiếu và cover, giữ từng dòng giao dịch.
- Giao dịch đã ghi Có nhưng sau đó có yêu cầu trả lại: kiểm tra căn cứ, số tiền đã sử dụng và tỷ giá hoàn.

Giao dịch chưa rõ kết quả phải có mã tham chiếu, số tiền/đồng tiền, trạng thái Nostro, trạng thái tài khoản đích, tỷ giá đã dùng/chưa dùng, phí đã khấu trừ, tuổi tồn đọng, người phụ trách và bước tra soát tiếp theo. Không tự động giải phóng khoản chờ, ghi Có hoặc hoàn trả chỉ vì đã đến cuối ngày.

## 16. Yêu cầu khi tải giao dịch cao

Trong kỳ cao điểm kiều hối, nhiều khoản tiền có thể đến cùng lúc qua một ngân hàng đại lý hoặc một tài khoản Nostro. Tải cao không được làm mất liên kết giữa thông điệp và cover, ghi Có nhầm tài khoản hoặc áp dụng sai tỷ giá.

**Độ trễ:** đo riêng thời gian nhận thông điệp, nhận/đối chiếu cover, xác minh người thụ hưởng, lấy tỷ giá, tính phí, ghi Có và phát hành thông báo. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho xử lý nội bộ sau khi đã có đủ cover và dữ liệu hợp lệ; thời gian ngân hàng đại lý chuyển tiền và kiểm tra thủ công có SLA riêng. Ngưỡng chính thức phải được thống nhất theo tuyến, đồng tiền và kênh.

**Tính đúng số dư:** chỉ ghi Có theo số tiền thực nhận và số tiền quy đổi được xác nhận. Không để cùng một khoản cover được phân bổ hai lần cho hai giao dịch. Nếu nhiều khoản cùng đến một tài khoản, mỗi khoản phải có mã tham chiếu riêng; tổng ghi Có phải bằng tổng nghĩa vụ đã xác định sau phí/thuế.

**Tính đúng tỷ giá:** mỗi khoản phải dùng đúng tỷ giá và thời điểm hiệu lực. Bảng tỷ giá thay đổi không được làm thay đổi ngược các giao dịch đã khóa tỷ giá hợp lệ. Nếu giao dịch chờ qua ngày hoặc qua giờ cut-off, áp dụng đúng quy tắc đã công bố.

**Tính đúng phí:** phí trung gian và phí ngân hàng hưởng phải có mã/nguồn riêng. Cùng một thông điệp gửi lại không tạo thêm phí; hai khoản cover độc lập có thể phát sinh phí riêng theo biểu phí.

**Giao dịch chưa rõ kết quả:** nếu timeout sau khi đã nhận cover hoặc đã ghi Có, tra cứu cùng mã tham chiếu trước khi xử lý lại. Không ghi Có lần hai, không đổi tỷ giá đã khóa và không hoàn tiền trước khi xác định trạng thái. Khi kết nối phục hồi, đối chiếu thông điệp, Nostro, tài khoản chờ, bút toán và thông báo khách hàng.

**Đối soát sau cao điểm:** tổng hợp số lượng/giá trị thông điệp chưa có cover, cover chưa phân bổ, khoản chờ xác minh, khoản chờ quy đổi, khoản đã ghi Có, khoản bị trả lại và chênh lệch Nostro. Mỗi khoản tồn phải có tuổi tồn đọng và người chịu trách nhiệm.

## 17. Ví dụ tổng hợp: nhận USD vào tài khoản VND

Người gửi ở nước ngoài chỉ thị chuyển 1.000 USD cho khách hàng A. A có tài khoản VND tại ngân hàng hưởng. Ngân hàng đại lý khấu trừ 10 USD; ngân hàng hưởng thực nhận 990 USD vào Nostro. Tỷ giá mua giả định là 24.900 VND/USD. Phí ngân hàng hưởng là 50.000 VND, thu sau quy đổi; không xét thuế.

1. **Nhận thông điệp:** ngân hàng hưởng nhận chỉ thị 1.000 USD, xác định người gửi, người nhận, ngân hàng gửi/đại lý và mã tham chiếu.
2. **Đối chiếu cover:** sao kê Nostro xác nhận thực nhận 990 USD; ghi nhận chênh lệch 10 USD so với thông điệp và tra cứu phí đại lý.
3. **Xác minh người nhận:** kiểm tra tài khoản VND của A, trạng thái ghi Có, thông tin người thụ hưởng và yêu cầu chứng từ/mục đích nếu có.
4. **Xác định tỷ giá:** ngân hàng mua USD từ khoản tiền đến theo tỷ giá mua 24.900 VND/USD.
5. **Tính số tiền quy đổi:** 990 × 24.900 = 24.651.000 VND.
6. **Tính phí ngân hàng hưởng:** trừ 50.000 VND sau quy đổi; số tiền ghi Có ròng là 24.601.000 VND.
7. **Hạch toán:** tất toán khoản tiền đến chờ phân bổ, ghi Có tài khoản VND của A 24.601.000 VND, ghi nhận phí và chênh lệch tỷ giá theo chính sách kế toán.
8. **Thông báo:** biên nhận nêu số tiền chỉ thị 1.000 USD, số tiền cover 990 USD, phí đại lý 10 USD nếu đã xác nhận, tỷ giá mua, phí ngân hàng hưởng 50.000 VND và số tiền ghi Có 24.601.000 VND.
9. **Đối soát:** đối chiếu thông điệp, sao kê Nostro, tỷ giá, phí, bút toán và số dư tài khoản A.

Nếu thông điệp 1.000 USD được gửi lại do ngân hàng gửi chưa nhận được xác nhận, ngân hàng hưởng tra cứu cùng mã tham chiếu và trả trạng thái cũ; không ghi Có thêm 24.601.000 VND. Nếu A thực sự nhận hai khoản 500 USD riêng biệt với hai mã tham chiếu và hai khoản cover độc lập, ngân hàng xử lý hai giao dịch riêng.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| REM-005-01 | Nhận 1.000 USD vào tài khoản VND, cover đủ 1.000 USD. | Áp dụng tỷ giá mua USD/VND đúng thời điểm; ghi Có số tiền VND sau phí/thuế hợp lệ. |
| REM-005-02 | Thông điệp ghi 1.000 USD nhưng cover chỉ nhận 990 USD. | Đối chiếu phí/thiếu cover; không tự ghi Có theo 1.000 USD hoặc tự quy trách nhiệm phí cho người nhận. |
| REM-005-03 | Đồng tiền chỉ thị, đồng tiền cover và đồng tiền tài khoản đích khác nhau. | Lưu riêng ba đồng tiền/số tiền; áp dụng quy đổi đúng theo tuyến và điều khoản. |
| REM-005-04 | Tài khoản đích cùng đồng tiền với khoản tiền đến. | Không phát sinh quy đổi; ghi Có theo số tiền thực nhận sau phí hợp lệ. |
| REM-005-05 | Tài khoản đích khác đồng tiền và điều khoản cho phép tự động quy đổi. | Dùng tỷ giá mua và ngày giá trị đúng; số tiền ghi Có tính đúng và có chứng từ. |
| REM-005-06 | Tài khoản đích khác đồng tiền nhưng cần chỉ thị khách hàng. | Giữ khoản tiền ở trạng thái chờ; không tự quy đổi trước khi có chỉ thị hợp lệ. |
| REM-005-07 | Tỷ giá thay đổi giữa lúc nhận thông điệp và lúc ghi Có. | Áp dụng đúng mốc tỷ giá theo điều khoản; lưu nguồn, phiên bản và thời điểm; không đổi ngược tùy tiện. |
| REM-005-08 | Có phí ngân hàng đại lý đã khấu trừ. | Phân biệt số tiền thông điệp với cover thực nhận; phí được đối chiếu và không trừ lần hai. |
| REM-005-09 | Có phí ngân hàng hưởng thu sau quy đổi. | Số tiền ghi Có bằng giá trị quy đổi trừ phí/thuế hợp lệ; chứng từ tách được từng cấu phần. |
| REM-005-10 | Phí do người gửi chịu theo OUR nhưng cover đến thiếu. | Tra soát tuyến/thỏa thuận; không tự động khấu trừ thiếu hụt vào tiền người nhận nếu chưa có căn cứ. |
| REM-005-11 | Tài khoản đích đóng hoặc bị hạn chế ghi Có. | Không ghi Có sai tài khoản; giữ/trả lại theo quy trình và lưu lý do, trạng thái tiền. |
| REM-005-12 | Thông tin người thụ hưởng hoặc mục đích thiếu/sai. | Yêu cầu làm rõ hoặc từ chối theo thẩm quyền; không tự sửa dữ liệu theo suy đoán. |
| REM-005-13 | Đã nhận thông điệp nhưng chưa có cover. | Không ghi Có hoặc chỉ ứng trước theo hạn mức/phê duyệt rõ; trạng thái chờ được hiển thị. |
| REM-005-14 | Đã nhận cover nhưng chưa xác minh xong người nhận. | Theo dõi khoản phải trả/chờ phân bổ; chưa làm tăng số dư khả dụng của tài khoản khách hàng. |
| REM-005-15 | Giao dịch được gửi lại cùng mã tham chiếu sau timeout. | Tra cứu và trả cùng trạng thái; không phân bổ cover, quy đổi, ghi Có hoặc thu phí lần hai. |
| REM-005-16 | Người thụ hưởng nhận hai khoản độc lập cùng số tiền/người gửi. | Mỗi khoản có mã tham chiếu và cover riêng; ghi Có hai lần nếu cả hai hợp lệ. |
| REM-005-17 | Đã ghi Có rồi phát sinh yêu cầu hoàn trả. | Kiểm tra căn cứ, số dư và tỷ giá hoàn; tạo giao dịch hoàn/đảo liên kết, không xóa bút toán gốc. |
| REM-005-18 | Nhiều khoản kiều hối đến đồng thời vào tải thiết kế. | Không phân bổ trùng cover, không ghi Có trùng, số dư và phí khớp; đạt SLA p95/p99 đã thống nhất. |
| REM-005-19 | Đối soát cuối ngày có khoản cover chưa phân bổ hoặc kết quả chưa rõ. | Có mã tham chiếu, đồng tiền/số tiền, trạng thái Nostro, tuổi tồn đọng và người phụ trách; không tự kết luận hoàn tất. |
| REM-005-20 | Kiểm tra thông báo ghi Có. | Hiển thị được số tiền chỉ thị, cover thực nhận, tỷ giá, phí và số tiền ghi Có ròng theo dữ liệu thực tế. |

Khi nghiệm thu, cần kiểm tra cả trường hợp cover đủ/thiếu, cùng/khác đồng tiền, phí bị khấu trừ trước/sau quy đổi, tỷ giá thay đổi, tài khoản bị hạn chế, retry và hai khoản đến độc lập. Chỉ kiểm tra số tiền trên thông điệp hoặc màn hình báo Có chưa đủ; cần chứng minh được khoản tiền thực nhận, tỷ giá, phí, bút toán và số dư tài khoản đích.

## 19. Thuật ngữ nghiệp vụ

- **Tiền đến (incoming transfer):** khoản thanh toán được chuyển từ ngân hàng gửi qua tuyến thanh toán đến ngân hàng hưởng.
- **Kiều hối (remittance):** khoản tiền gửi từ người gửi ở nước ngoài hoặc qua dịch vụ chuyển tiền đến người nhận; phạm vi sản phẩm tùy ngân hàng và quy định.
- **Đồng tiền chỉ thị:** đồng tiền và số tiền ghi trên chỉ thị thanh toán của người gửi.
- **Đồng tiền quyết toán đến:** đồng tiền và số tiền thực tế ngân hàng hưởng nhận qua Nostro/hệ thống.
- **Đồng tiền tài khoản đích:** đồng tiền mà tài khoản người thụ hưởng được mở.
- **Cover:** khoản tiền quyết toán được chuyển giữa các ngân hàng để đáp ứng chỉ thị thanh toán.
- **Tỷ giá mua:** tỷ giá ngân hàng dùng khi mua đồng tiền đến từ khoản tiền thanh toán và trả giá trị bằng đồng tiền tài khoản đích.
- **Số tiền ghi Có ròng:** số tiền được ghi vào tài khoản sau quy đổi và khấu trừ hợp lệ.
- **Nostro:** tài khoản của ngân hàng tại một ngân hàng khác, dùng để theo dõi tiền của ngân hàng tại đại lý.
- **Khoản phải trả/chờ phân bổ:** khoản tiền đã nhận nhưng chưa thể ghi Có cho người thụ hưởng do chưa xác định hoặc chưa đủ điều kiện.
- **Ngày giá trị (value date):** ngày hiệu lực tài chính của khoản tiền theo quy tắc sản phẩm/đồng tiền.
- **Khóa nhận diện yêu cầu:** mã giúp nhận biết thông điệp gửi lại của cùng một chỉ thị và ngăn tạo thêm nghĩa vụ tài chính cho cùng khoản tiền.

Tỷ giá, phí, chứng từ, điều kiện nhận tiền, xử lý ngoại tệ và thời hạn tra soát phải căn cứ hợp đồng, quy định và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là phân biệt số tiền chỉ thị với cover thực nhận, áp dụng đúng tỷ giá mua và bên chịu phí, chỉ ghi Có khi đủ điều kiện, bảo toàn số dư và bút toán theo từng đồng tiền, đồng thời tra soát giao dịch chưa rõ kết quả trước khi xử lý lại hoặc hoàn trả.
