# Lịch nghiệp vụ theo chi nhánh, sản phẩm và đồng tiền

Ngày nghiệp vụ ngân hàng không đơn giản là ngày trên lịch. Một giao dịch có thể được tiếp nhận vào ngày chi nhánh mở cửa, được kiểm tra và giữ chỗ ngay trên kênh số, chỉ được gửi qua hệ thống thanh toán vào ngày làm việc kế tiếp, được quyết toán theo lịch của đồng tiền và được ghi sổ theo ngày hạch toán riêng. Nếu dùng một lịch chung cho tất cả giao dịch, ngân hàng có thể tính sai ngày giá trị, tính lãi sai, thu nợ sai kỳ, giải phóng tiền giữ chỗ không đúng lúc hoặc thông báo nhầm rằng tiền đã đến người hưởng.

Lịch nghiệp vụ phải được xác định theo nhiều chiều: chi nhánh phục vụ, sản phẩm, kênh giao dịch, đồng tiền, hệ thống thanh toán, ngân hàng đại lý và địa điểm quyết toán. Một chi nhánh nghỉ lễ không nhất thiết làm toàn bộ ngân hàng ngừng xử lý giao dịch số. Ngược lại, chi nhánh đang mở cửa không có nghĩa hệ thống thanh toán ngoại tệ hoặc ngân hàng đại lý ở nước ngoài cũng đang làm việc.

Trong phân tích nghiệp vụ, cần tách rõ ngày giao dịch, ngày nghiệp vụ, ngày ghi sổ, ngày giá trị, ngày quyết toán và ngày đáo hạn. Các ngày này có thể trùng nhau nhưng không được mặc định là một. Ngày nào quyết định số dư sổ cái, ngày nào ảnh hưởng số dư khả dụng, ngày nào tính lãi và ngày nào xác định nghĩa vụ thanh toán phải được quy định cho từng sản phẩm và kênh.

Bài này tập trung vào lịch làm việc của chi nhánh, lịch sản phẩm và lịch theo đồng tiền; cut-off, múi giờ, ngày nghỉ, ngày giá trị, xử lý cuối ngày, tác động đến tiền gửi/khoản vay/thanh toán, quyền phê duyệt và đối soát. Các ngày, giờ và số liệu trong ví dụ là giả định. Quy tắc thực tế phải theo hợp đồng sản phẩm, quy định thanh toán, lịch của hệ thống liên quan và chính sách ngân hàng.

## 1. Các loại ngày trong nghiệp vụ ngân hàng

### 1.1. Ngày lịch

Ngày lịch là ngày được xác định theo lịch dân sự, gồm ngày làm việc, cuối tuần và ngày nghỉ lễ. Ngày lịch dùng để xác định thời gian thực tế đã trôi qua, thời hạn hợp đồng, số ngày tính lãi theo một số phương pháp và thời điểm hết hiệu lực.

Một kỳ hạn 30 ngày theo lịch không nhất thiết tương đương 30 ngày làm việc. Khi hợp đồng quy định thời hạn theo ngày lịch, không tự đổi sang ngày làm việc chỉ vì có ngày nghỉ.

### 1.2. Ngày làm việc ngân hàng

Ngày làm việc ngân hàng là ngày một ngân hàng hoặc một đơn vị nghiệp vụ được xem là mở cửa để thực hiện một loại hoạt động cụ thể. Khái niệm này phụ thuộc phạm vi:
- Ngày làm việc của chi nhánh.
- Ngày làm việc của ngân hàng ở cấp toàn hệ thống.
- Ngày làm việc của bộ phận thanh toán.
- Ngày làm việc của trung tâm xử lý thẻ.
- Ngày làm việc của ngân hàng đại lý.
- Ngày làm việc của hệ thống thanh toán/clearing.
- Ngày làm việc theo đồng tiền.

Không có một ngày làm việc duy nhất áp dụng cho mọi nghiệp vụ. Lịch của quầy giao dịch tiền mặt có thể khác lịch xử lý giao dịch số; lịch VND có thể khác lịch USD hoặc EUR.

### 1.3. Ngày nghiệp vụ (Business Date)

Ngày nghiệp vụ là ngày mà ngân hàng gán cho hoạt động xử lý theo quy tắc lịch và thời điểm cut-off. Ngày nghiệp vụ có thể khác ngày lịch tại thời điểm khách hàng gửi lệnh.

Ví dụ, khách hàng gửi lệnh sau cut-off tối thứ Sáu. Hệ thống tiếp nhận yêu cầu và cấp mã tham chiếu vào thứ Sáu, nhưng ngày nghiệp vụ của lệnh có thể là ngày làm việc kế tiếp. Nếu kênh cho phép ghi nhận ngày giao dịch ngay khi nhận, hồ sơ vẫn lưu ngày nhận thực tế; ngày nghiệp vụ dùng cho lịch xử lý và hạch toán phải được xác định riêng.

Ngày nghiệp vụ không tự động là ngày giá trị hoặc ngày ghi sổ. Mỗi trường phải có định nghĩa và quy tắc riêng.

### 1.4. Ngày giao dịch (Transaction Date)

Ngày giao dịch là ngày sự kiện được khởi tạo hoặc được ngân hàng nhận theo định nghĩa của sản phẩm. Có thể là ngày khách hàng tạo lệnh, ngày quẹt thẻ, ngày nộp tiền hoặc ngày ngân hàng nhận thông điệp.

Cần lưu thời điểm chính xác kèm múi giờ và nguồn thời gian. Không chỉ lưu ngày nếu việc phân loại trước/sau cut-off phụ thuộc giờ, phút, giây.

### 1.5. Ngày ghi sổ (Posting Date)

Ngày ghi sổ là ngày bút toán được ghi vào sổ phụ và/hoặc sổ cái theo quy tắc kế toán. Một giao dịch được khởi tạo hôm trước có thể được ghi sổ vào ngày nghiệp vụ tiếp theo. Ngược lại, một số giao dịch có thể được ghi sổ ngay trong ngày nhận nhưng được quyết toán sau.

Cần xác định rõ sản phẩm sử dụng ngày ghi sổ nào để:
- Cập nhật số dư sổ cái.
- Tính số dư cuối ngày.
- Đưa vào báo cáo kế toán.
- Đối chiếu với sao kê đối tác.
- Xác định kỳ báo cáo và ngày khóa sổ.

### 1.6. Ngày giá trị (Value Date)

Ngày giá trị là ngày được dùng để xác định hiệu lực tài chính của khoản tiền, thường ảnh hưởng đến tính lãi hoặc thời điểm một khoản tiền được coi là có giá trị theo hợp đồng/kênh.

Ngày giá trị có thể khác ngày giao dịch và ngày ghi sổ. Ví dụ, ngân hàng nhận một lệnh chuyển đến vào ngày nghỉ nhưng tiền chỉ có ngày giá trị vào ngày làm việc tiếp theo theo quy tắc hệ thống thanh toán.

Không được tự đặt ngày giá trị bằng ngày khách hàng nhìn thấy thông báo. Phải theo quy tắc sản phẩm, kênh thanh toán, đồng tiền và thỏa thuận với ngân hàng đối tác.

### 1.7. Ngày quyết toán (Settlement Date)

Ngày quyết toán là ngày nghĩa vụ thanh toán giữa các ngân hàng hoặc thành viên thanh toán được hoàn tất theo cơ chế của hệ thống liên quan. Ngày quyết toán có thể trùng hoặc khác ngày ghi sổ của khách hàng.

Một lệnh có thể đã được ngân hàng gửi đi, đã ghi Nợ tài khoản người chuyển nhưng chưa được quyết toán giữa các ngân hàng. Khi đó phải theo dõi khoản phải trả/clearing và trạng thái giao dịch; không suy luận từ việc đã ghi Nợ rằng người hưởng chắc chắn đã nhận tiền.

### 1.8. Ngày đáo hạn (Maturity/Due Date)

Ngày đáo hạn là ngày khoản tiền gửi, hối phiếu, khoản vay hoặc nghĩa vụ thanh toán đến hạn theo hợp đồng. Nếu ngày đáo hạn rơi vào ngày nghỉ, cách xử lý phụ thuộc điều khoản sản phẩm và quy tắc ngày làm việc đã thỏa thuận.

Không tự động dời ngày đáo hạn sang ngày kế tiếp hoặc ngày trước đó khi hợp đồng chưa quy định. Phải xác định cả ngày đáo hạn gốc, ngày điều chỉnh và cách tính lãi/chi phí phát sinh do điều chỉnh.

## 2. Các lớp lịch cần quản lý

### 2.1. Lịch chi nhánh

Lịch chi nhánh xác định thời gian phục vụ tại từng địa điểm:
- Ngày mở cửa và ngày nghỉ.
- Giờ mở/đóng quầy.
- Giờ nhận tiền mặt và giờ xử lý giao dịch đặc thù.
- Giờ nhận hồ sơ tín dụng, hồ sơ ngoại hối hoặc chứng từ.
- Ngày nghỉ riêng do sự kiện địa phương hoặc yêu cầu vận hành.
- Thời gian tạm ngừng do sự cố, kiểm kê hoặc bảo trì.

Chi nhánh đóng cửa không nhất thiết làm tài khoản khách hàng ngừng hoạt động. Giao dịch qua ATM, mobile banking, internet banking hoặc hệ thống thanh toán tự động có thể tiếp tục nhận lệnh theo lịch riêng.

### 2.2. Lịch toàn ngân hàng

Lịch toàn ngân hàng xác định ngày hoạt động của các bộ phận trung tâm như:
- Core banking.
- Trung tâm thanh toán.
- Treasury/ngoại hối.
- Vận hành thẻ.
- Trung tâm xử lý khoản vay.
- Kế toán và đối soát.
- Trung tâm chăm sóc khách hàng.

Lịch toàn ngân hàng có thể cho phép xử lý tự động vào ngày chi nhánh nghỉ, nhưng một số thao tác cần nhân sự hoặc phê duyệt thủ công sẽ chờ ngày làm việc của bộ phận phụ trách.

### 2.3. Lịch sản phẩm

Mỗi sản phẩm có thể có quy tắc lịch riêng:
- Tiền gửi thanh toán.
- Tiền gửi có kỳ hạn.
- Tiết kiệm.
- Khoản vay trả góp.
- Hạn mức thấu chi.
- Chuyển tiền nội bộ.
- Chuyển tiền nhanh/liên ngân hàng.
- Thanh toán quốc tế.
- Thẻ và giao dịch ATM/POS.
- Giao dịch ngoại tệ.
- Thu hộ/chi hộ.
- Trade finance.

Lịch sản phẩm xác định giờ nhận lệnh, thời gian xử lý, ngày tính lãi, ngày đến hạn, ngày trả nợ và cách xử lý ngày nghỉ. Không dùng lịch quầy để quyết định tự động ngày trả nợ của khoản vay nếu hợp đồng sản phẩm quy định lịch khác.

### 2.4. Lịch theo đồng tiền

Mỗi đồng tiền có thể gắn với:
- Ngày nghỉ của quốc gia phát hành đồng tiền.
- Lịch của hệ thống thanh toán/clearing tương ứng.
- Lịch của ngân hàng đại lý/Nostro.
- Giờ làm việc và cut-off theo múi giờ của thị trường.
- Quy tắc ngày giá trị cho giao dịch ngoại tệ.

Chi nhánh tại Việt Nam có thể mở cửa trong khi ngân hàng đại lý USD hoặc hệ thống quyết toán EUR nghỉ lễ. Ngân hàng vẫn có thể tiếp nhận lệnh nhưng việc chuyển tiền hoặc quyết toán phải chờ ngày hoạt động phù hợp.

### 2.5. Lịch hệ thống thanh toán

Lịch hệ thống thanh toán quy định:
- Ngày hệ thống mở và đóng.
- Khung giờ xử lý từng loại lệnh.
- Cut-off nhận lệnh.
- Các phiên clearing/settlement.
- Ngày nghỉ bảo trì hoặc tạm dừng.
- Quy tắc xử lý lệnh tồn khi hệ thống mở lại.

Một hệ thống thanh toán tức thời có thể hoạt động ngoài giờ hành chính; hệ thống thanh toán theo phiên có thể chỉ quyết toán trong các ngày và khung giờ xác định. Cần kiểm tra lịch của đúng kênh, không suy luận tất cả chuyển tiền liên ngân hàng có cùng lịch.

### 2.6. Lịch ngân hàng đại lý và tài khoản Nostro

Giao dịch ngoại tệ có thể cần ngân hàng đại lý để chuyển tiền hoặc quyết toán. Lịch Nostro xác định khi nào ngân hàng đại lý có thể ghi nhận tiền, gửi sao kê và xử lý lệnh.

Nếu ngân hàng trong nước đã ghi Nợ khách hàng nhưng ngân hàng đại lý nghỉ, khoản thanh toán có thể đang ở trạng thái chờ gửi hoặc chờ xử lý. Phải theo dõi khoản phải trả và ngày giá trị dự kiến; không tự coi là đã thanh toán cho người hưởng.

### 2.7. Ma trận lịch theo giao dịch

| Loại giao dịch | Lịch cần xem xét | Mốc quyết định chính |
|---|---|---|
| Nộp/rút tiền mặt tại quầy | Chi nhánh, quỹ tiền mặt, sản phẩm tài khoản | Giờ quầy và giờ nhận tiền |
| Chuyển nội bộ | Lịch core banking, sản phẩm tài khoản, cut-off nội bộ | Thời điểm ghi sổ nội bộ |
| Chuyển liên ngân hàng VND | Lịch ngân hàng, kênh thanh toán, ngân hàng nhận | Cut-off, phiên clearing và settlement |
| Chuyển tiền nhanh | Lịch hệ thống chuyển nhanh và ngân hàng nhận | Trạng thái tiếp nhận/xác nhận tức thời |
| Chuyển tiền quốc tế USD | Lịch ngân hàng gửi, USD, correspondent/Nostro, hệ thống liên quan | Cut-off theo múi giờ và ngày giá trị |
| Chuyển EUR | Lịch EUR, ngân hàng đại lý, hệ thống thanh toán liên quan | Ngày làm việc chung theo tuyến |
| Tiền gửi có kỳ hạn | Lịch sản phẩm, lịch chi nhánh/kênh, lịch đồng tiền nếu cần | Ngày đáo hạn và quy tắc điều chỉnh |
| Thu nợ khoản vay | Lịch hợp đồng, lịch sản phẩm, lịch thanh toán | Ngày đến hạn và quy tắc ngày nghỉ |
| Giao dịch thẻ | Lịch mạng thẻ, issuer/acquirer, clearing | Ngày giao dịch, ngày clearing và posting |
| Thu phí định kỳ | Lịch sản phẩm, ngày ghi sổ và ngày hiệu lực | Ngày thu phí được quy định |
| Giao dịch ngoại hối | Lịch của cả hai đồng tiền, thị trường, đối tác | Ngày giao dịch và ngày giá trị |
| Chi lương theo lô | Lịch doanh nghiệp, ngân hàng, kênh thanh toán | Cut-off nhận file và ngày thực hiện |

## 3. Xác định ngày làm việc cho một giao dịch

### 3.1. Không dùng riêng lịch của chi nhánh mở tài khoản

Một giao dịch phải xác định lịch theo tuyến thực tế. Ví dụ chuyển tiền quốc tế USD có thể cần:
- Lịch chi nhánh nơi khách hàng yêu cầu.
- Lịch xử lý thanh toán quốc tế của ngân hàng gửi.
- Lịch đồng tiền USD.
- Lịch ngân hàng đại lý.
- Lịch hệ thống thanh toán trung gian.
- Lịch ngân hàng nhận nếu ảnh hưởng ngày ghi Có người hưởng.

Chi nhánh mở tài khoản chỉ là một đầu vào. Nếu hệ thống không có lịch correspondent hoặc lịch đồng tiền, không thể kết luận ngày giá trị chỉ từ ngày làm việc tại Việt Nam.

### 3.2. Ngày làm việc chung và ngày làm việc riêng

Một giao dịch có thể có nhiều ngày làm việc liên quan. Có thể xác định:
- Ngày ngân hàng nhận yêu cầu.
- Ngày ngân hàng đủ điều kiện xử lý.
- Ngày hệ thống thanh toán nhận lệnh.
- Ngày ngân hàng đại lý hoạt động.
- Ngày quyết toán.
- Ngày ngân hàng thụ hưởng ghi Có.

Không nhất thiết tất cả ngày này phải giống nhau. Hệ thống cần lưu từng mốc theo nghiệp vụ thay vì ép thành một trường “business day” duy nhất.

### 3.3. Quy tắc xác định ngày xử lý sớm nhất

Đối với giao dịch phải qua nhiều hệ thống, ngày xử lý sớm nhất được xác định theo điều kiện của từng chặng:
1. Lệnh được nhận hợp lệ theo kênh và thời gian nhận.
2. Tài khoản, quyền, số dư và hạn mức đủ điều kiện.
3. Ngày/giờ của hệ thống thanh toán phù hợp.
4. Đồng tiền và ngân hàng đại lý có thể xử lý.
5. Không có ngày nghỉ hoặc hạn chế riêng của tuyến.
6. Điều kiện cut-off và ngày giá trị của sản phẩm được đáp ứng.

Nếu một chặng chưa mở, lệnh có thể được xếp hàng chờ, từ chối hoặc hẹn ngày theo quy tắc. Không được tự đổi trạng thái thành đã quyết toán.

### 3.4. Giao dịch được tiếp nhận vào ngày nghỉ

Kênh số có thể tiếp nhận yêu cầu vào ngày nghỉ:
- Cấp Transaction ID và ghi thời điểm nhận.
- Kiểm tra dữ liệu sơ bộ nếu dịch vụ cho phép.
- Thông báo rõ lệnh đã nhận, đang chờ xử lý hoặc đã thực hiện.
- Nếu chưa thể xử lý, xác định ngày nghiệp vụ dự kiến.
- Giữ chỗ tiền/hạn mức chỉ khi sản phẩm và chính sách quy định.
- Không ghi nhận giao dịch đã hoàn tất chỉ vì đã tiếp nhận yêu cầu.

Cần phân biệt “ngân hàng đã nhận lệnh” với “ngân hàng đã chấp nhận thanh toán” và “người hưởng đã nhận tiền”.

## 4. Cut-off và khung giờ xử lý

### 4.1. Cut-off là gì

Cut-off là thời điểm giới hạn để một loại giao dịch được xử lý trong phiên/ngày nghiệp vụ hiện tại. Lệnh đến sau cut-off có thể chuyển sang phiên tiếp theo hoặc ngày làm việc kế tiếp theo quy tắc sản phẩm/kênh.

Cut-off có thể khác nhau theo:
- Chi nhánh.
- Kênh giao dịch.
- Loại giao dịch.
- Đồng tiền.
- Hệ thống thanh toán.
- Ngân hàng đại lý.
- Ngày thường, ngày cuối tháng hoặc ngày trước kỳ nghỉ dài.

Không nên dùng một giờ cut-off chung cho tiền mặt, chuyển tiền nội bộ, chuyển nhanh, chuyển quốc tế, chi lương và giao dịch ngoại hối.

### 4.2. Mốc thời gian được dùng để kiểm tra cut-off

Phải xác định sự kiện nào quyết định lệnh nằm trước hay sau cut-off:
- Thời điểm khách hàng bấm gửi.
- Thời điểm ngân hàng nhận đủ dữ liệu.
- Thời điểm xác thực thành công.
- Thời điểm tất cả cấp phê duyệt hoàn tất.
- Thời điểm ngân hàng chấp nhận lệnh vào hệ thống thanh toán.
- Thời điểm ngân hàng đại lý nhận lệnh.

Ví dụ, khách hàng tạo lệnh trước cut-off nhưng người duyệt phê duyệt sau cut-off. Nếu quy tắc yêu cầu lệnh phải được duyệt đầy đủ trước cut-off, lệnh không thuộc phiên hiện tại. Không lấy thời điểm tạo lệnh làm căn cứ nếu chính sách quy định thời điểm khác.

### 4.3. Cut-off theo kênh

| Kênh | Mốc cần xác định |
|---|---|
| Quầy | Thời điểm giao dịch viên hoàn tất kiểm tra và nhận lệnh |
| Mobile/Internet Banking | Thời điểm ngân hàng nhận lệnh hợp lệ và đủ phê duyệt |
| Host-to-host/API | Thời điểm file/thông điệp được xác thực và chấp nhận |
| Lệnh theo lô | Cut-off nhận file, kiểm tra file và phê duyệt lô |
| Thanh toán quốc tế | Cut-off theo đồng tiền, correspondent và giờ địa phương |
| Treasury/FX | Giờ thị trường, thời điểm xác nhận tỷ giá và ngày giá trị |
| Thu nợ tự động | Thời điểm chạy lịch thu và quy tắc retry/thu lại |

### 4.4. Múi giờ và giờ mùa hè

Giao dịch quốc tế có thể đi qua các quốc gia có múi giờ khác nhau và có thể áp dụng giờ mùa hè. Hồ sơ cần lưu:
- Thời điểm nhận theo giờ hệ thống.
- Múi giờ của kênh/đơn vị nhận.
- Thời điểm quy đổi về giờ chuẩn dùng trong ngân hàng.
- Mốc cut-off theo giờ địa phương của hệ thống liên quan.
- Quy tắc điều chỉnh khi múi giờ đổi.

Không cộng/trừ một số giờ cố định quanh năm nếu thị trường đối tác có thay đổi giờ mùa hè. Không dùng giờ máy trạm người dùng làm căn cứ duy nhất.

### 4.5. Cut-off thay đổi và thông báo

Khi ngân hàng hoặc hệ thống thanh toán thay đổi cut-off:
- Ghi ngày bắt đầu hiệu lực.
- Ghi phạm vi chi nhánh/kênh/sản phẩm/đồng tiền.
- Xác định lệnh đã tạo nhưng chưa duyệt chịu quy tắc cũ hay mới.
- Thông báo cho khách hàng doanh nghiệp và đơn vị vận hành.
- Lưu người phê duyệt thay đổi.
- Kiểm tra các lệnh định kỳ, lệnh tương lai và file đã lên lịch.

Không sửa lịch hiện tại theo cách làm thay đổi hồi tố ngày xử lý của giao dịch đã được xác nhận.

## 5. Quy tắc điều chỉnh ngày làm việc

### 5.1. Following Business Day

Nếu ngày dự kiến rơi vào ngày nghỉ, Following điều chỉnh sang ngày làm việc kế tiếp. Cần xác định lịch nào được dùng để tìm ngày kế tiếp: lịch ngân hàng, lịch sản phẩm, lịch đồng tiền hay lịch hệ thống thanh toán.

### 5.2. Modified Following

Modified Following điều chỉnh sang ngày làm việc kế tiếp, nhưng nếu việc điều chỉnh làm chuyển sang tháng dương lịch kế tiếp thì lùi về ngày làm việc liền trước trong tháng hiện tại.

Quy tắc này thường được dùng trong một số hợp đồng tài chính, nhưng chỉ áp dụng khi hợp đồng/sản phẩm quy định.

### 5.3. Preceding Business Day

Preceding điều chỉnh sang ngày làm việc liền trước khi ngày dự kiến rơi vào ngày nghỉ.

### 5.4. Modified Preceding

Modified Preceding điều chỉnh về ngày làm việc liền trước, nhưng nếu việc điều chỉnh làm chuyển sang tháng dương lịch trước thì tiến sang ngày làm việc liền sau trong tháng hiện tại.

### 5.5. Không tự chọn quy tắc điều chỉnh

Không có một quy tắc mặc định đúng cho mọi khoản tiền gửi, khoản vay và thanh toán. Hợp đồng có thể quy định:
- Giữ nguyên ngày theo lịch và xử lý vào ngày làm việc tiếp theo.
- Điều chỉnh ngày thanh toán nhưng không thay đổi ngày tính lãi.
- Điều chỉnh cả ngày thanh toán và ngày giá trị.
- Dời ngày đáo hạn nhưng tính lãi đến ngày thực trả.
- Dùng ngày làm việc của một quốc gia hoặc một đồng tiền cụ thể.

Hệ thống phải lưu quy tắc áp dụng và lịch tham chiếu, không chỉ lưu ngày sau điều chỉnh.

### 5.6. Cuối tháng và cuối năm

Khi ngày đáo hạn rơi vào cuối tuần/ngày nghỉ sát cuối tháng hoặc cuối năm, việc điều chỉnh có thể làm thay đổi kỳ lãi, báo cáo, thuế, phí hoặc kỳ trả nợ. Cần xác định:
- Quy tắc giữ ngày cuối tháng (End-of-Month).
- Ngày điều chỉnh trước/sau.
- Cách xác định kỳ lãi.
- Ngày ghi sổ.
- Ngày giá trị.
- Cách xử lý năm nhuận.
- Lịch khóa sổ kế toán.

Không dùng ngày hệ thống mở lại sau Tết hoặc kỳ nghỉ dài thay cho ngày giá trị nếu hợp đồng quy định khác.

## 6. Tác động đến tiền gửi và lãi tiền gửi

### 6.1. Mở tài khoản và nhận tiền gửi

Tài khoản có thể được mở hoặc tiếp nhận hồ sơ vào ngày chi nhánh làm việc, nhưng việc ghi Có tiền gửi phụ thuộc thời điểm tiền thực nhận và quy tắc sản phẩm. Mở tài khoản không đồng nghĩa tiền đã vào tài khoản.

Nếu khách hàng nộp tiền mặt tại quầy trước giờ nhận tiền cuối ngày, ngân hàng ghi nhận theo quy trình quỹ. Nếu nộp sau giờ cut-off hoặc vào ngày nghỉ của chi nhánh, hồ sơ có thể chỉ được xử lý ở ngày làm việc kế tiếp.

### 6.2. Tiền gửi có kỳ hạn

Khi mở tiền gửi có kỳ hạn, cần xác định:
- Ngày nhận tiền/ghi Có.
- Ngày bắt đầu tính lãi.
- Ngày bắt đầu kỳ hạn.
- Ngày đáo hạn theo kỳ hạn và quy tắc lịch.
- Ngày trả gốc/lãi.
- Quy tắc tái tục.
- Quy tắc tất toán trước hạn.
- Lịch đồng tiền nếu sản phẩm ngoại tệ có ràng buộc.

Ngày đáo hạn theo lịch có thể rơi vào ngày nghỉ. Cách dời ngày và cách tính lãi đến ngày thực trả phải theo điều khoản sản phẩm.

### 6.3. Tính lãi theo ngày lịch và ngày làm việc

Nhiều sản phẩm tính lãi theo số ngày lịch thực tế trong kỳ, dù ngày chi trả có thể được điều chỉnh sang ngày làm việc. Cần phân biệt:
- Ngày tính lãi.
- Ngày trích lập/dồn tích.
- Ngày hạch toán chi phí lãi.
- Ngày trả lãi cho khách hàng.
- Ngày giá trị của khoản lãi.

Ví dụ minh họa, tiền gửi 100.000.000 VND, lãi suất năm 5%, tính theo ACT/365 và có 3 ngày lịch trong kỳ:

\[
100.000.000 \times 5\% \times \frac{3}{365}
= 41.095,89\ \text{VND}
\]

Con số chỉ minh họa phương pháp ACT/365; sản phẩm có thể dùng cơ sở ngày khác, quy tắc làm tròn khác hoặc lịch tính lãi khác. Không loại bỏ ngày nghỉ khỏi số ngày tính lãi nếu hợp đồng tính theo ngày lịch.

### 6.4. Ngày đáo hạn rơi vào ngày nghỉ

Ví dụ khoản tiền gửi đáo hạn vào Chủ nhật. Hợp đồng có thể quy định:
- Tất toán vào ngày làm việc kế tiếp và tính lãi đến ngày đó.
- Tất toán vào ngày làm việc kế tiếp nhưng không trả thêm lãi cho thời gian dời.
- Điều chỉnh về ngày làm việc trước đó.
- Tái tục theo quy tắc cụ thể nếu khách hàng không chỉ thị.

Ngân hàng phải áp dụng đúng điều khoản, hiển thị ngày đáo hạn gốc và ngày thanh toán thực tế, đồng thời giải thích số tiền gốc/lãi. Không mặc định cứ dời sang ngày kế tiếp là khách hàng được hưởng thêm lãi.

### 6.5. Tái tục tự động

Nếu tiền gửi tự động tái tục:
- Xác định ngày kết thúc kỳ cũ.
- Xác định ngày bắt đầu kỳ mới.
- Xác định lãi suất áp dụng cho kỳ mới.
- Xác định cách xử lý khi ngày đáo hạn là ngày nghỉ.
- Kiểm tra chỉ thị thay đổi trước cut-off.
- Không tái tục hai lần do chạy batch lặp.

Nếu khách hàng gửi yêu cầu tất toán trước ngày nghỉ nhưng hệ thống nhận sau cut-off, phải xác định ngày có hiệu lực theo hợp đồng và kênh.

## 7. Tác động đến khoản vay và lịch trả nợ

### 7.1. Ngày đến hạn theo hợp đồng

Lịch trả nợ có thể quy định ngày cố định hàng tháng, ngày cuối tháng hoặc ngày làm việc cụ thể. Hồ sơ khoản vay phải lưu:
- Ngày đến hạn theo hợp đồng.
- Lịch làm việc tham chiếu.
- Quy tắc điều chỉnh ngày nghỉ.
- Ngày thu nợ dự kiến.
- Ngày thu nợ thực tế.
- Cấu phần gốc, lãi, phí.
- Ngày bắt đầu tính quá hạn nếu không thanh toán.

### 7.2. Ngày đến hạn rơi vào ngày nghỉ

Nếu ngày trả nợ rơi vào ngày nghỉ, phải áp dụng quy tắc trong hợp đồng và quy định liên quan. Ví dụ:
- Cho phép thanh toán vào ngày làm việc kế tiếp.
- Yêu cầu khách hàng trả vào ngày làm việc trước.
- Vẫn giữ ngày đến hạn nhưng không coi là quá hạn trong khoảng thời gian được gia hạn.
- Tính lãi đến ngày thực thu theo điều khoản.

Không tự đánh dấu quá hạn chỉ vì ngày lịch đã qua nếu hợp đồng có cơ chế điều chỉnh ngày làm việc. Ngược lại, không tự gia hạn nghĩa vụ nếu hợp đồng không cho phép.

### 7.3. Thu nợ tự động

Batch thu nợ cần dùng lịch sản phẩm và lịch tài khoản:
- Ngày chạy thu.
- Giờ cut-off của lệnh trích nợ.
- Số dư khả dụng tại thời điểm thu.
- Quy tắc thử lại khi không đủ tiền.
- Thứ tự phân bổ gốc/lãi/phí.
- Ngày giá trị của khoản thu.
- Quy tắc ngày nghỉ và ngày nghỉ bù.
- Cách xử lý tài khoản bị phong tỏa.

Nếu tài khoản có tiền vào sau lượt thu đầu tiên, việc thu lại phải theo chính sách và không tạo hai lần ghi Nợ cho cùng kỳ nghĩa vụ.

### 7.4. Phân biệt ngày đến hạn, ngày thu và ngày hạch toán

Một khoản vay có thể có ngày đến hạn 15/12, lệnh thu tự động chạy vào ngày làm việc kế tiếp và bút toán ghi sổ vào ngày 16/12. Hồ sơ phải lưu đủ ba mốc và quy tắc xác định quá hạn/lãi phạt. Không chỉ dựa trên ngày ghi sổ để kết luận khách hàng trả chậm.

### 7.5. Tác động đến hạn mức

Ngày trả gốc không tự động khôi phục hạn mức cho mọi sản phẩm. Khoản vay quay vòng có thể khôi phục phần hạn mức sau khi khoản thu gốc được ghi nhận theo hợp đồng; khoản vay từng lần thường không tự tái cấp. Nếu ngày thu rơi vào ngày nghỉ và tiền chưa được nhận, không khôi phục hạn mức trước khi điều kiện ghi nhận hoàn trả được đáp ứng.

## 8. Tác động đến chuyển tiền theo đồng tiền và kênh

### 8.1. Chuyển tiền nội bộ

Chuyển giữa hai tài khoản cùng ngân hàng có thể xử lý theo lịch core banking, không phụ thuộc lịch clearing liên ngân hàng. Tuy nhiên, một số giao dịch có thể cần phê duyệt, kiểm tra tuân thủ hoặc xử lý batch. Chi nhánh đóng cửa không nhất thiết ngăn chuyển tiền nội bộ qua kênh số.

Cần xác định:
- Ngày nhận lệnh.
- Ngày nghiệp vụ.
- Cut-off nội bộ.
- Thời điểm ghi Nợ người chuyển.
- Thời điểm ghi Có người nhận.
- Ngày giá trị nếu sản phẩm có quy định.
- Trạng thái nếu xử lý chậm hoặc lỗi.

### 8.2. Chuyển tiền liên ngân hàng VND

Giao dịch có thể phụ thuộc lịch của hệ thống thanh toán trong nước và ngân hàng nhận. Cần phân biệt chuyển tiền nhanh, chuyển tiền theo phiên hoặc chuyển tiền thường. Mỗi kênh có giờ nhận, trạng thái và quy tắc quyết toán riêng.

Nếu kênh đóng nhưng ngân hàng vẫn nhận lệnh, hệ thống phải ghi nhận lệnh chờ và ngày dự kiến xử lý. Không ghi Có người hưởng hoặc báo thành công khi chưa có xác nhận theo quy tắc kênh.

### 8.3. Chuyển tiền quốc tế

Chuyển tiền quốc tế cần xem xét lịch của:
- Ngân hàng gửi.
- Đồng tiền thanh toán.
- Ngân hàng đại lý.
- Hệ thống thanh toán trung gian.
- Ngân hàng nhận.
- Quốc gia của người hưởng nếu có ảnh hưởng đến ngày làm việc.

Một ngày làm việc tại Việt Nam có thể là ngày nghỉ tại thị trường USD/EUR. Lệnh có thể được tiếp nhận và kiểm tra nhưng chờ ngày correspondent hoạt động.

### 8.4. Ngày giá trị ngoại tệ

Ngày giá trị ngoại tệ phụ thuộc quy tắc sản phẩm, cặp đồng tiền, thị trường và tuyến thanh toán. Một giao dịch có thể cần lịch của cả hai đồng tiền hoặc nhiều thị trường. Không tự lấy ngày làm việc của đồng tiền chính rồi bỏ qua lịch đồng tiền đối ứng.

Ví dụ một giao dịch FX đổi USD sang EUR có thể cần ngày làm việc chung của USD và EUR theo tuyến giao dịch. Nếu một thị trường nghỉ, ngày giá trị có thể phải dời theo quy tắc đã thỏa thuận.

### 8.5. Phí và tỷ giá khi chuyển sang ngày khác

Nếu lệnh chuyển bị dời sang ngày làm việc tiếp theo:
- Tỷ giá có thể giữ nguyên nếu đã khóa theo hợp đồng.
- Tỷ giá có thể phải xác nhận lại nếu chưa được khóa.
- Phí có thể thay đổi theo ngày/kênh nếu biểu phí quy định.
- Ngày giá trị và phí correspondent có thể khác.
- Khách hàng cần được thông báo nếu số tiền ghi Nợ thay đổi.

Không tự thay đổi tỷ giá đã xác nhận hoặc thu phí mới chỉ vì lệnh qua ngày nếu không có căn cứ.

## 9. Lịch giao dịch thẻ và giao dịch tự động

### 9.1. Giao dịch thẻ không theo lịch quầy

Giao dịch thẻ có thể được cấp phép 24/7. Ngày giao dịch là thời điểm giao dịch được thực hiện; ngày clearing và ngày ghi sổ có thể đến sau. Ngân hàng phát hành cần theo dõi:
- Thời điểm cấp phép.
- Số tiền giữ chỗ.
- Ngày nhận clearing.
- Ngày ghi sổ.
- Ngày giá trị nếu áp dụng.
- Giao dịch đảo/hoàn.
- Chênh lệch tỷ giá khi giao dịch ngoại tệ.

Ngày chi nhánh nghỉ không tự động làm mất hiệu lực một giao dịch thẻ đã được cấp phép.

### 9.2. Giao dịch định kỳ và batch

Các lệnh thu phí, trả lãi, thu nợ, trả lương và thanh toán định kỳ cần có lịch chạy riêng:
- Ngày dự kiến.
- Ngày làm việc điều chỉnh.
- Giờ chạy.
- Cut-off.
- Thứ tự ưu tiên.
- Điều kiện đủ số dư.
- Quy tắc thử lại.
- Cách xử lý ngày nghỉ.
- Quy tắc không chạy trùng.

Batch có thể chạy vào ngày lịch không làm việc cho mục đích tính toán hoặc chuẩn bị, nhưng ngày ghi sổ và ngày giá trị phải theo quy tắc sản phẩm.

### 9.3. Giao dịch tự động không có nghĩa không cần đối soát

Mỗi lần chạy batch phải lưu Batch ID, lịch phiên bản, ngày nghiệp vụ, số dòng, tổng tiền, số thành công, số lỗi, số pending và số UNKNOWN. Nếu batch bị chạy lại, hệ thống phải phân biệt retry của cùng dòng với một kỳ thu mới.

## 10. Lịch cuối ngày và chuyển ngày nghiệp vụ

### 10.1. Các mốc cuối ngày

End-of-Day (EOD) là quy trình kết thúc ngày nghiệp vụ và chuẩn bị ngày kế tiếp. Có thể gồm:
1. Ngừng nhận hoặc phân loại lệnh theo cut-off từng kênh.
2. Hoàn tất các bước phê duyệt còn đủ điều kiện.
3. Xác định lệnh đã gửi, lệnh chờ và lệnh chưa thể thực hiện.
4. Chốt giao dịch có ngày ghi sổ hiện tại.
5. Tính lãi dồn tích và các khoản phí theo lịch.
6. Xử lý đáo hạn tiền gửi và lịch trả nợ.
7. Cập nhật số dư, hạn mức và reservation.
8. Đối soát GL, sổ phụ, clearing/Nostro và hệ thống thanh toán.
9. Đưa khoản chênh lệch vào hàng đợi xử lý.
10. Khóa ngày nghiệp vụ và mở ngày tiếp theo theo lịch.

Trình tự cụ thể tùy kiến trúc và sản phẩm. Một số tác vụ có thể chạy nhiều lần trong ngày; EOD phải xác định tác vụ nào là chốt cuối cùng.

### 10.2. Giao dịch qua ngày

Lệnh nhận trước cut-off nhưng chưa hoàn tất có thể:
- Được giữ ở trạng thái chờ.
- Chuyển sang ngày nghiệp vụ tiếp theo.
- Bị hết hạn.
- Bị trả lại hoặc từ chối.
- Được tiếp tục theo ngày giá trị đã thỏa thuận.

Không tự đổi ngày của giao dịch đã ghi sổ. Nếu ngày giá trị thay đổi, phải lưu ngày cũ, ngày mới, lý do, quy tắc và người phê duyệt.

### 10.3. Lệnh đang UNKNOWN tại EOD

Giao dịch UNKNOWN phải được đối soát trước khi kết thúc ngày hoặc được chuyển tiếp có kiểm soát:
- Giữ nguyên Transaction ID và mã tham chiếu gốc.
- Tra cứu trạng thái hệ thống thanh toán/đối tác.
- Kiểm tra Journal ID và khoản clearing.
- Xác định số tiền đã ghi Nợ/Có.
- Không gửi lại lệnh mới khi chưa biết kết quả.
- Không giải phóng reservation nếu chưa có căn cứ.
- Gán người xử lý, tuổi khoản và hạn hoàn tất.
- Chuyển sang ngày kế tiếp với trạng thái và số dư được bảo toàn.

### 10.4. Mở ngày nghiệp vụ mới

Khi mở ngày mới:
- Nạp lịch hiệu lực cho từng chi nhánh, sản phẩm và đồng tiền.
- Cập nhật ngày nghiệp vụ theo múi giờ và quy tắc cut-off.
- Mang các lệnh pending/UNKNOWN sang đúng trạng thái.
- Kiểm tra reservation còn hiệu lực.
- Xác định các khoản đáo hạn và đến hạn trong ngày.
- Kiểm tra tỷ giá/biểu phí có hiệu lực.
- Đối chiếu số dư đầu ngày với số dư cuối ngày trước đó.

Không mở ngày mới nếu các bút toán chưa cân bằng hoặc chênh lệch trọng yếu chưa có trạng thái xử lý theo quy trình.

## 11. Quản lý dữ liệu lịch và thay đổi lịch

### 11.1. Hồ sơ lịch

Mỗi lịch nên lưu:
- Calendar ID.
- Tên lịch và loại lịch.
- Phạm vi chi nhánh/sản phẩm/đồng tiền/kênh.
- Quốc gia, địa điểm và múi giờ.
- Ngày làm việc.
- Ngày nghỉ định kỳ.
- Ngày nghỉ lễ.
- Ngày nghỉ bổ sung/đột xuất.
- Khung giờ mở/đóng.
- Cut-off theo nghiệp vụ.
- Ngày hiệu lực từ/đến.
- Nguồn dữ liệu và người xác nhận.
- Phiên bản và thời điểm cập nhật.

### 11.2. Lịch có hiệu lực theo thời gian

Khi thay đổi lịch, phải biết phiên bản nào có hiệu lực tại thời điểm giao dịch được tiếp nhận hoặc thực hiện. Không cập nhật hồi tố khiến lệnh đã xác nhận tự đổi ngày mà không có quyết định nghiệp vụ.

Một lệnh đã được tạo nhưng chưa duyệt có thể phải áp dụng lịch mới nếu ngày thực hiện nằm sau ngày hiệu lực. Cần có quy tắc chuyển tiếp và thông báo cho khách hàng.

### 11.3. Ngày nghỉ đột xuất

Có thể phát sinh ngày nghỉ do thiên tai, sự cố hệ thống, quyết định cơ quan quản lý hoặc đóng cửa thị trường. Khi đó:
- Xác định phạm vi lịch bị ảnh hưởng.
- Xác định các lệnh đã gửi/chưa gửi.
- Xác định ngày giá trị và settlement bị ảnh hưởng.
- Xác định nghĩa vụ đến hạn.
- Thông báo cho khách hàng và đối tác.
- Phê duyệt điều chỉnh lịch khẩn cấp.
- Lưu phiên bản trước/sau và người phê duyệt.
- Chạy đối soát riêng các giao dịch chuyển tiếp.

Không chỉ sửa ngày trên lịch mà bỏ qua các giao dịch đã có reservation hoặc đã được ngân hàng đại lý nhận.

### 11.4. Nguồn lịch và xác nhận

Lịch có thể lấy từ cơ quan quản lý, đơn vị vận hành hệ thống thanh toán, ngân hàng đại lý, thị trường tài chính hoặc đơn vị quản lý chi nhánh. Cần lưu nguồn và thời điểm xác nhận. Nếu hai nguồn lịch mâu thuẫn, phải xác định nguồn có thẩm quyền theo loại nghiệp vụ trước khi kích hoạt.

### 11.5. Quyền phê duyệt thay đổi lịch

Thay đổi lịch có thể làm dịch chuyển hàng nghìn giao dịch và nghĩa vụ lãi. Quyền phê duyệt cần phân biệt:
- Cập nhật ngày nghỉ định kỳ.
- Cập nhật cut-off.
- Thêm ngày nghỉ đột xuất.
- Mở cửa ngoại lệ.
- Chạy lại EOD.
- Điều chỉnh ngày giá trị cho giao dịch đã phát sinh.
- Điều chỉnh ngày đáo hạn hoặc lịch trả nợ.

Người nhập lịch không nên tự phê duyệt thay đổi có tác động trọng yếu. Cần lưu người lập, người kiểm tra, người phê duyệt và phạm vi ảnh hưởng.

## 12. Tác động đến số dư, bút toán và hạn mức

### 12.1. Ngày nghiệp vụ không tự tạo bút toán

Việc chuyển sang ngày nghiệp vụ mới không tự ghi Nợ/Có tiền gửi. Bút toán chỉ phát sinh theo sự kiện nghiệp vụ có hiệu lực. Nếu một lệnh chờ duyệt được chuyển sang ngày kế tiếp, số dư sổ cái không đổi; khoản giữ chỗ có thể còn hiệu lực hoặc được giải phóng tùy chính sách.

### 12.2. Reservation qua ngày nghỉ

Nếu ngân hàng giữ 50 triệu cho lệnh chờ duyệt vào cuối ngày:
- Giữ tham chiếu reservation và Transaction ID.
- Xác định reservation còn hiệu lực qua ngày nghỉ hay hết hạn.
- Không tạo reservation mới khi lệnh chuyển sang ngày tiếp theo nếu khoản cũ còn hiệu lực.
- Không giải phóng tiền chỉ vì chi nhánh đóng cửa.
- Khi lệnh bị hủy/từ chối/hết hạn, giải phóng đúng một lần.
- Khi lệnh thực hiện, chuyển reservation sang ghi Nợ theo quy tắc, không trừ hai lần.

### 12.3. Hạn mức theo ngày nghiệp vụ

Hạn mức ngày có thể reset theo ngày nghiệp vụ của ngân hàng, múi giờ tài khoản hoặc quy tắc sản phẩm. Không mặc định reset lúc 00:00 theo giờ thiết bị khách hàng.

Cần xác định:
- Mốc bắt đầu và kết thúc ngày hạn mức.
- Giao dịch tạo trước cut-off nhưng thực hiện sau cut-off tính vào ngày nào.
- Lệnh pending có tiêu thụ hạn mức không.
- Lệnh bị từ chối/hủy có hoàn hạn mức không.
- Giao dịch retry có bị tính thêm không.
- Hai lệnh độc lập có được tính riêng không.

### 12.4. Hạn mức tín dụng và ngày nghỉ

Ngày nghỉ không tự động làm tăng hoặc giảm hạn mức tín dụng. Nếu giải ngân hoặc thu nợ bị dời:
- Xác định ngày giải ngân thực tế.
- Xác định ngày bắt đầu tính lãi.
- Xác định thời điểm dư nợ tăng.
- Xác định ngày thu gốc và thời điểm khôi phục hạn mức quay vòng.
- Xác định phí/lãi do dời ngày theo hợp đồng.

Không khôi phục hạn mức chỉ vì đã qua ngày dự kiến thu nợ khi tiền chưa được nhận hoặc chưa được phân bổ vào gốc.

### 12.5. Bút toán khái niệm khi chuyển tiền qua ngày

Giả sử khách hàng gửi lệnh chuyển 50 triệu trước cut-off nhưng hệ thống thanh toán đóng cửa. Ngân hàng đã reserve 50 triệu nhưng chưa ghi Nợ cuối cùng.

Ở thời điểm reserve, số dư khả dụng giảm theo quy tắc; số dư sổ cái có thể chưa đổi. Khi lệnh được thực hiện vào ngày làm việc tiếp theo, ngân hàng ghi Nợ tiền gửi khách hàng và ghi Có khoản phải trả thanh toán/clearing theo sơ đồ kế toán. Khi quyết toán, clearing được tất toán với tài sản thanh toán/Nostro.

Không ghi Nợ tiền gửi thêm lần nữa nếu lệnh đã được ghi Nợ ở bước trước theo thiết kế sản phẩm. Cần xác định một mốc duy nhất ghi Nợ chính thức và theo dõi các khoản chờ đối ứng.

## 13. Retry, giao dịch độc lập và lịch xử lý

### 13.1. Một lệnh bị gửi lại

Giả sử lệnh TX-001 chuyển 50 triệu VND được nhận trước cut-off. Ngân hàng tạo Transaction ID TX-001 và giữ chỗ 50 triệu. Khi gửi sang hệ thống thanh toán, phản hồi timeout; cùng lệnh được gửi lại với Message ID mới nhưng vẫn tham chiếu TX-001.

Đây là retry của một lệnh:
- Giữ nguyên Transaction ID gốc.
- Tra cứu trạng thái tại hệ thống thanh toán.
- Gắn attempt mới vào hồ sơ gốc.
- Không tạo reservation 50 triệu lần hai.
- Không ghi Nợ tiền gửi lần hai.
- Không tạo clearing/payable lần hai.
- Không chuyển ngày giá trị chỉ vì có retry, trừ khi kết quả tra cứu và quy tắc kênh xác định ngày giá trị mới.
- Trả trạng thái gốc hoặc UNKNOWN cho đến khi có xác nhận.

### 13.2. Hai lệnh hợp lệ cùng trừ tiền một tài khoản

Khách hàng thực sự lập:
- TX-101 chuyển 20 triệu VND cho Nhà cung cấp A.
- TX-102 chuyển 20 triệu VND cho Nhà cung cấp A.

Hai lệnh có Transaction ID riêng và hai chỉ thị thanh toán độc lập. Nếu cả hai đáp ứng quyền, số dư và hạn mức, ngân hàng xử lý riêng theo lịch của từng lệnh. Tổng số tiền giữ chỗ/ghi Nợ có thể là 40 triệu. Nếu một lệnh đến trước cut-off và lệnh còn lại đến sau cut-off, ngày xử lý có thể khác nhau dù cùng người hưởng và số tiền.

Không loại TX-102 chỉ vì dữ liệu giống TX-101. Ngược lại, một TX-101 được gửi lại nhiều lần vẫn chỉ là một giao dịch.

### 13.3. Lệnh được gửi lại qua ngày nghiệp vụ

Nếu retry xảy ra sau khi ngày nghiệp vụ đã chuyển:
- Tra cứu ngày nghiệp vụ và ngày giá trị của giao dịch gốc.
- Không tự tạo lệnh mới thuộc ngày mới.
- Giữ nguyên ngày giao dịch và ngày nhận gốc.
- Chỉ cập nhật ngày xử lý/settlement nếu có căn cứ.
- Không ghi Nợ lần hai hoặc tiêu thụ hạn mức ngày lần hai.
- Lưu lịch sử attempt qua các ngày.

### 13.4. Hai lệnh độc lập được tạo trước và sau cut-off

Nếu khách hàng gửi hai lệnh riêng cùng số tiền, một lệnh trước cut-off và một lệnh sau cut-off, chúng có thể có ngày nghiệp vụ khác nhau. Mỗi lệnh phải được kiểm tra hạn mức theo ngày áp dụng. Không gộp chúng thành một lệnh hoặc dùng ngày của lệnh đầu cho lệnh sau.

## 14. Ngoại lệ lịch nghiệp vụ

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Chi nhánh nghỉ nhưng kênh số hoạt động | Từ chối nhầm giao dịch hợp lệ | Áp dụng lịch kênh và sản phẩm; không dùng lịch quầy |
| Chi nhánh mở nhưng clearing đóng | Báo hoàn tất khi chưa quyết toán | Nhận lệnh theo quy tắc; xếp chờ hoặc hẹn ngày |
| USD correspondent nghỉ lễ | Chuyển tiền quốc tế chậm | Dùng lịch USD và correspondent; thông báo ngày dự kiến |
| Cut-off thay đổi đột xuất | Lệnh bị phân ngày sai | Áp dụng phiên bản lịch có hiệu lực và lưu thông báo |
| Người duyệt hoàn tất sau cut-off | Lệnh bị xử lý nhầm trong phiên cũ | Dùng mốc phê duyệt cuối cùng nếu quy tắc yêu cầu |
| Ngày đáo hạn tiền gửi là ngày nghỉ | Trả gốc/lãi sai ngày | Áp dụng quy tắc hợp đồng; lưu ngày gốc và ngày điều chỉnh |
| Ngày trả nợ là ngày nghỉ | Gắn quá hạn sai | Kiểm tra điều khoản ngày làm việc và thời gian gia hạn |
| Ngày nghỉ đột xuất | Hàng loạt lệnh bị treo | Kích hoạt lịch ngoại lệ, phân loại giao dịch theo trạng thái |
| Múi giờ đối tác khác Việt Nam | Xác định cut-off sai | Lưu thời điểm kèm múi giờ và quy đổi theo lịch đối tác |
| Giờ mùa hè thay đổi | Lệnh đến sau cut-off ngoài dự kiến | Cập nhật múi giờ theo ngày hiệu lực |
| Ngày cuối tháng và Modified Following | Ngày điều chỉnh sang tháng khác | Áp dụng đúng quy tắc Modified Following đã thỏa thuận |
| Lịch đồng tiền đối ứng khác lịch đồng tiền chính | Ngày giá trị FX sai | Xác định lịch của cả hai đồng tiền và tuyến giao dịch |
| Lệnh batch chạy lại sau timeout | Thu/ghi sổ trùng | Dùng Batch ID và Transaction ID từng dòng; tra cứu kết quả gốc |
| Reservation qua kỳ nghỉ dài | Giữ tiền quá lâu hoặc giải phóng sai | Áp dụng expiry và thời hạn giữ theo sản phẩm |
| Lệnh UNKNOWN tại EOD | Ghi Nợ hoặc gửi lại trùng | Tra cứu clearing, Journal ID và đối tác; giữ UNKNOWN nếu chưa rõ |
| Lịch mới được cập nhật hồi tố | Giao dịch đã xác nhận đổi ngày | Lưu version và không thay đổi hồi tố thiếu phê duyệt |
| Lệnh định kỳ rơi vào ngày nghỉ | Chạy nhầm kỳ hoặc bỏ sót | Áp dụng quy tắc lịch định kỳ và từng kỳ riêng |
| Chi nhánh đóng do sự cố | Khách hàng không nộp/rút được tiền mặt | Chuyển hướng điểm phục vụ hoặc thông báo lịch ngoại lệ |
| ATM/POS hoạt động ngày nghỉ | Nhầm ngày giao dịch với ngày ghi sổ | Theo dõi authorization, clearing và posting riêng |
| Người hưởng ở quốc gia có ngày nghỉ riêng | Tiền chưa được ghi Có | Thông báo trạng thái và ngày dự kiến theo ngân hàng nhận |
| Phí/tỷ giá thay đổi sau khi dời ngày | Ghi Nợ sai số tiền | Kiểm tra điều khoản khóa tỷ giá/biểu phí và xin xác nhận nếu cần |
| Hạn mức reset sai múi giờ | Vượt hạn mức ngày | Dùng ngày nghiệp vụ và múi giờ được quy định |
| Ngày nghỉ bù chưa được cập nhật | Tính ngày làm việc sai | Xác nhận nguồn lịch có thẩm quyền và version |
| Lịch sản phẩm mâu thuẫn lịch hệ thống | Xử lý giao dịch sai | Xác định quy tắc ưu tiên; đưa ngoại lệ vào chờ xác minh |
| Giao dịch đã ghi sổ nhưng settlement chậm | Đối soát thiếu clearing | Theo dõi khoản phải thu/phải trả và tuổi khoản |
| Ngày giá trị bị thay đổi sau khi đã tính lãi | Lãi sai | Tính lại phần lãi có căn cứ và tạo điều chỉnh có dấu vết |

## 15. Đối soát cuối ngày theo lịch

### 15.1. Đối soát ngày nghiệp vụ

Đối chiếu:
- Ngày lịch và ngày nghiệp vụ đang mở.
- Lịch chi nhánh/kênh/sản phẩm/đồng tiền có hiệu lực.
- Cut-off từng loại giao dịch.
- Lệnh nhận trước/sau cut-off.
- Lệnh đã duyệt nhưng chưa thực hiện.
- Lệnh đã gửi mạng và đang chờ.
- Giao dịch có ngày giá trị khác ngày ghi sổ.
- Giao dịch được chuyển sang ngày kế tiếp.
- Các ngoại lệ lịch và thay đổi lịch trong ngày.

### 15.2. Đối soát số dư và bút toán

Đối chiếu:
- Số dư đầu ngày và cuối ngày theo từng tài khoản/đồng tiền.
- Tổng ghi Nợ, ghi Có.
- Reservation đầu kỳ, mới tạo, giải phóng và chuyển sang thực thi.
- Khoản phong tỏa và giải tỏa.
- Khoản phải thu/phải trả clearing.
- Journal ID và Transaction ID.
- Giao dịch reversal/return.
- Ngày ghi sổ và ngày giá trị.
- Số dư GL và sổ phụ.

### 15.3. Đối soát chuyển tiền

Đối chiếu:
- Số lệnh tiếp nhận.
- Số lệnh được phê duyệt.
- Số lệnh gửi hệ thống thanh toán.
- Số lệnh được quyết toán.
- Số lệnh bị từ chối/trả lại.
- Số lệnh UNKNOWN.
- Số tiền đã ghi Nợ khách hàng.
- Số tiền phải trả clearing.
- Số tiền đã quyết toán.
- Phí và chênh lệch tỷ giá.
- Lệnh retry và các attempt.

Không lấy số lệnh đã gửi bằng số lệnh đã quyết toán. Chênh lệch phải được giải thích bằng trạng thái chờ, lỗi, trả lại hoặc ngày settlement khác.

### 15.4. Đối soát tiền gửi và khoản vay

Với tiền gửi:
- Ngày mở, ngày bắt đầu tính lãi và ngày đáo hạn.
- Lãi dồn tích, lãi đã trả và lãi tái tục.
- Ngày điều chỉnh do ngày nghỉ.
- Số dư gốc và số dư lãi.

Với khoản vay:
- Ngày đến hạn gốc.
- Ngày thu nợ thực tế.
- Ngày giá trị.
- Gốc, lãi, phí đã thu.
- Khoản chưa thu và trạng thái quá hạn.
- Lịch điều chỉnh ngày nghỉ.
- Hạn mức đã dùng/được khôi phục.

### 15.5. Đối soát Nostro và correspondent

Với giao dịch ngoại tệ, đối chiếu:
- Lệnh gửi ngân hàng đại lý.
- Ngày đại lý nhận lệnh.
- Ngày giá trị.
- Sao kê Nostro.
- Khoản thanh toán chưa quyết toán.
- Phí ngân hàng trung gian.
- Giao dịch trả lại.
- Chênh lệch múi giờ/ngày nghỉ.

### 15.6. Hàng đợi UNKNOWN

Mỗi giao dịch UNKNOWN cần có:
- Transaction ID gốc.
- Message ID và attempt.
- Ngày giao dịch, ngày nghiệp vụ, ngày giá trị dự kiến.
- Đồng tiền và số tiền.
- Tài khoản nguồn/đích.
- Trạng thái ghi Nợ/Có.
- Journal ID nếu có.
- Trạng thái clearing/settlement.
- Ngân hàng đối tác và mã tra soát.
- Tuổi khoản và người phụ trách.

Nếu giao dịch đã được quyết toán, cập nhật trạng thái gốc và không tạo lệnh mới. Nếu chưa rõ, giữ UNKNOWN và theo dõi; không ghi Nợ/Có hoặc giải phóng tiền theo phỏng đoán.

## 16. Yêu cầu khi tải cao

### 16.1. Độ trễ theo từng chặng

Đo riêng:
- Tiếp nhận yêu cầu.
- Xác định lịch và ngày nghiệp vụ.
- Kiểm tra cut-off.
- Kiểm tra quyền, số dư và hạn mức.
- Tạo reservation.
- Phê duyệt.
- Gửi hệ thống thanh toán.
- Nhận xác nhận/settlement.
- Ghi sổ GL và sổ phụ.
- Tính lãi/thu nợ theo batch.
- Đối soát cuối ngày.

Theo dõi throughput, tỷ lệ timeout, tỷ lệ lệnh pending/UNKNOWN, tuổi khoản clearing, tỷ lệ sai ngày giá trị và độ trễ p95/p99. SLA cần tách theo kênh, đồng tiền, loại sản phẩm và tuyến thanh toán.

### 16.2. Tính đúng của số dư khi chuyển ngày

Khi nhiều giao dịch cùng tài khoản đến gần cut-off:
- Mỗi giao dịch phải dùng đúng ngày nghiệp vụ theo thời điểm nhận và quy tắc.
- Reservation phải được tính vào khả dụng đúng một lần.
- Hạn mức ngày phải được tính theo ngày nghiệp vụ đã xác định.
- Lệnh chuyển sang ngày sau không được tạo reservation thứ hai nếu reservation gốc còn hiệu lực.
- Giao dịch đã ghi Nợ không được ghi Nợ lại do batch chạy lại.
- Hai lệnh độc lập phải được kiểm tra số dư/hạn mức riêng.

Ví dụ tài khoản có 100 triệu khả dụng và hai lệnh độc lập mỗi lệnh 70 triệu cùng đến trước cut-off. Nếu không có thấu chi hoặc ngoại lệ, không thể chấp nhận cả hai chỉ vì chúng nằm ở hai hàng đợi khác nhau. Việc kiểm tra phải phản ánh khoản giữ chỗ của lệnh đã được chấp nhận.

### 16.3. Tính đúng của ngày giá trị

Một giao dịch không được đổi ngày giá trị do retry, chạy lại batch hoặc mở ngày mới nếu không có căn cứ nghiệp vụ. Nếu lịch được điều chỉnh, phải xác định chính xác nhóm giao dịch chịu ảnh hưởng và lưu lịch phiên bản đã dùng.

### 16.4. Không ghi nhận trùng do retry

Cùng Transaction ID được gửi lại qua nhiều attempt chỉ được tạo một giao dịch tiền có hiệu lực. Các attempt phải tham chiếu giao dịch gốc. Không dùng số tiền, người hưởng hoặc thời điểm gần nhau làm tiêu chí duy nhất để loại trùng.

### 16.5. Không bỏ sót giao dịch độc lập

Hai Transaction ID khác nhau, có hai chỉ thị hợp lệ và hai lần trừ tiền riêng, phải được ghi nhận đầy đủ dù cùng tài khoản nguồn, cùng người hưởng, cùng số tiền và cùng ngày. Lịch nghiệp vụ có thể làm chúng được xử lý ở hai phiên khác nhau; không được gộp thành một.

### 16.6. Đối soát và xử lý UNKNOWN

Khi tải cao, hàng đợi UNKNOWN phải được phân loại theo:
- Đã ghi Nợ nhưng chưa rõ settlement.
- Đã nhận tiền nhưng chưa rõ ghi Có.
- Đã gửi đối tác nhưng chưa có phản hồi.
- Lệnh chờ cut-off/ngày làm việc kế tiếp.
- Chênh lệch ngày giá trị.
- Giao dịch có retry nhiều attempt.
- Giao dịch đã qua EOD nhưng chưa đối soát.

Ưu tiên khoản có khả năng làm sai số dư, ảnh hưởng hạn mức hoặc đã đến hạn. Mỗi khoản có SLA xử lý, người chịu trách nhiệm và lịch sử tra soát.

## 17. Ví dụ thực hành: ba lịch khác nhau trong cùng một ngày

### 17.1. Dữ kiện giả định

Ngân hàng X có:
- Chi nhánh Hà Nội mở cửa thứ Hai đến thứ Sáu.
- Kênh mobile banking nhận lệnh 24/7.
- Hệ thống chuyển nội bộ xử lý liên tục.
- Kênh chuyển liên ngân hàng VND theo phiên, nghỉ cuối tuần.
- Thanh toán quốc tế USD phụ thuộc lịch USD và ngân hàng đại lý.
- Cut-off chuyển liên ngân hàng VND là 15:00 giờ Việt Nam trong ngày làm việc.
- Cut-off gửi lệnh USD đến ngân hàng đại lý là 16:00 giờ Việt Nam, nhưng ngân hàng đại lý có lịch nghỉ riêng.
- Tài khoản doanh nghiệp có số dư sổ cái 300.000.000 VND, số dư khả dụng 250.000.000 VND, trong đó 50 triệu đang bị phong tỏa.
- Hạn mức chuyển tiền trong ngày còn 200.000.000 VND.

Các giờ và lịch trên chỉ là giả định để học.

### 17.2. Lệnh chuyển nội bộ sau giờ quầy

Thứ Sáu lúc 17:30, doanh nghiệp tạo lệnh chuyển nội bộ 30 triệu VND qua mobile banking. Chi nhánh đã đóng quầy nhưng hệ thống core banking vẫn hoạt động. Nếu lệnh đủ quyền, số dư và điều kiện sản phẩm, giao dịch có thể được xử lý trong ngày theo lịch nội bộ.

Không được từ chối chỉ vì lịch quầy đã đóng. Phải dùng lịch của kênh số và lịch chuyển nội bộ.

### 17.3. Lệnh chuyển liên ngân hàng VND sau cut-off

Thứ Sáu lúc 15:20, doanh nghiệp tạo lệnh chuyển liên ngân hàng VND 40 triệu. Lệnh đến sau cut-off 15:00:
- Ngân hàng nhận lệnh và cấp Transaction ID.
- Kiểm tra quyền, số dư và hạn mức.
- Nếu chính sách quy định giữ chỗ, reserve 40 triệu.
- Đưa lệnh sang ngày/phiên làm việc kế tiếp theo lịch kênh.
- Chưa báo đã quyết toán.
- Khi hệ thống thanh toán mở lại, gửi lệnh và cập nhật trạng thái theo xác nhận.

Số dư sổ cái có thể chưa giảm khi chỉ reserve; số dư khả dụng giảm 40 triệu. Khi thực thi, reservation chuyển thành ghi Nợ theo quy tắc, không trừ hai lần.

### 17.4. Lệnh USD trong ngày Việt Nam làm việc nhưng correspondent nghỉ

Thứ Hai lúc 14:00, doanh nghiệp yêu cầu chuyển 10.000 USD. Chi nhánh và ngân hàng X đang làm việc, nhưng ngân hàng đại lý USD nghỉ lễ:
- Ngân hàng có thể tiếp nhận và kiểm tra hồ sơ.
- Xác định lịch USD và lịch correspondent.
- Thông báo ngày dự kiến gửi/giá trị theo lịch phù hợp.
- Không xác nhận đã gửi hoặc quyết toán nếu ngân hàng đại lý chưa nhận lệnh.
- Nếu tỷ giá đã khóa, áp dụng điều khoản khóa tỷ giá; nếu chưa, xác nhận lại theo hợp đồng.

### 17.5. Ngày đáo hạn tiền gửi rơi vào ngày nghỉ

Một khoản tiền gửi 100 triệu VND có ngày đáo hạn vào Chủ nhật. Giả định hợp đồng quy định dời thanh toán sang ngày làm việc kế tiếp và tính lãi đến ngày thực trả. Ngân hàng:
- Lưu ngày đáo hạn gốc là Chủ nhật.
- Xác định ngày thanh toán thực tế là thứ Hai theo lịch sản phẩm.
- Tính lãi theo số ngày và cơ sở tính lãi của hợp đồng.
- Không tự áp dụng quy tắc này cho khoản tiền gửi khác nếu điều khoản khác nhau.
- Nếu khách hàng có chỉ thị tất toán/tái tục, kiểm tra thời hạn nhận chỉ thị và cut-off.

### 17.6. Ngày trả nợ rơi vào ngày nghỉ

Khoản vay có ngày trả nợ Chủ nhật. Hợp đồng giả định cho phép thanh toán ngày làm việc tiếp theo và không đánh dấu quá hạn trong khoảng điều chỉnh. Batch thu nợ chạy thứ Hai:
- Tra cứu ngày đến hạn gốc và quy tắc ngày nghỉ.
- Kiểm tra số dư khả dụng.
- Thu theo thứ tự phân bổ gốc/lãi/phí.
- Ghi ngày thu thực tế và ngày giá trị theo hợp đồng.
- Chỉ khôi phục hạn mức quay vòng sau khi khoản gốc được ghi nhận theo điều kiện.

### 17.7. Bảng tổng hợp ngày và trạng thái

| Giao dịch | Ngày nhận | Lịch chi phối | Ngày xử lý dự kiến | Trạng thái trước xử lý |
|---|---|---|---|---|
| Chuyển nội bộ 30 triệu | Thứ Sáu 17:30 | Kênh số, core banking, sản phẩm | Thứ Sáu nếu đủ điều kiện | Đã nhận/đang kiểm tra |
| Chuyển liên ngân hàng VND 40 triệu | Thứ Sáu 15:20 | Cut-off VND và lịch clearing | Phiên/ngày làm việc kế tiếp | Chờ xử lý, có thể đã reserve |
| Chuyển USD 10.000 | Thứ Hai 14:00 | Lịch USD và correspondent | Ngày correspondent hoạt động | Đã nhận, chờ tuyến ngoại tệ |
| Tiền gửi đáo hạn | Chủ nhật | Lịch tiền gửi và điều khoản | Thứ Hai theo giả định hợp đồng | Đến hạn, chờ xử lý |
| Thu nợ khoản vay | Chủ nhật | Lịch khoản vay và điều khoản | Thứ Hai theo giả định hợp đồng | Đến hạn, chờ batch |

## 18. Hồ sơ và dấu vết kiểm toán lịch

Mỗi giao dịch cần tái dựng được lịch nào đã được dùng và tại sao giao dịch được xử lý vào ngày đó.

| Nhóm dữ liệu | Nội dung |
|---|---|
| Giao dịch | Transaction ID, loại nghiệp vụ, kênh, phiên bản lệnh |
| Thời gian | Thời điểm nhận, múi giờ, thời điểm duyệt, thời điểm gửi và ghi sổ |
| Ngày nghiệp vụ | Ngày giao dịch, ngày nghiệp vụ, ngày ghi sổ, ngày giá trị, ngày settlement |
| Lịch chi nhánh | Branch ID, Calendar ID, giờ mở/đóng, ngày nghỉ |
| Lịch sản phẩm | Product ID, Calendar ID, cut-off, quy tắc ngày làm việc |
| Lịch đồng tiền | Currency, thị trường, correspondent/Nostro và ngày nghỉ |
| Lịch hệ thống | Payment Rail, phiên clearing, giờ mở/đóng và trạng thái |
| Quy tắc điều chỉnh | Following/Modified Following/Preceding hoặc quy tắc hợp đồng |
| Phiên bản lịch | Calendar Version, ngày hiệu lực, nguồn và người phê duyệt |
| Giá trị tiền | Số tiền, đồng tiền, phí, tỷ giá và ngày giá trị |
| Số dư | Số dư sổ cái, số dư khả dụng, phong tỏa và reservation |
| Hạn mức | Hạn mức ngày, đã dùng, đang giữ và còn khả dụng |
| Bút toán | Journal ID, tài khoản Nợ/Có, ngày ghi sổ |
| Thanh toán | Clearing/Nostro, mã điện, xác nhận ngân hàng đối tác |
| Retry | Message ID, attempt, Transaction ID gốc và kết quả tra cứu |
| UNKNOWN | Trạng thái, tuổi khoản, người phụ trách và kết quả đối soát |

Không sửa/xóa lịch sử lịch đã áp dụng cho giao dịch. Nếu cần điều chỉnh ngày giá trị hoặc ngày ghi sổ, phải có căn cứ, phê duyệt, bút toán điều chỉnh và dấu vết trước/sau.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra lịch chi nhánh, sản phẩm, đồng tiền, cut-off, ngày nghiệp vụ, ngày giá trị, EOD, số dư, hạn mức và đối soát. Lịch và thời gian cụ thể phải theo hợp đồng sản phẩm, tuyến thanh toán và nguồn lịch được ngân hàng phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-BDAY-01 | Tra cứu lịch một chi nhánh | Trả đúng ngày mở cửa, giờ quầy và ngày nghỉ theo phiên bản hiệu lực |
| BANK-BDAY-02 | Chi nhánh đóng nhưng mobile banking hoạt động | Tiếp nhận lệnh theo lịch kênh số nếu sản phẩm cho phép |
| BANK-BDAY-03 | Chi nhánh mở nhưng hệ thống clearing đóng | Không khẳng định giao dịch liên ngân hàng đã quyết toán |
| BANK-BDAY-04 | Tra cứu lịch sản phẩm tiền gửi | Áp dụng đúng ngày đáo hạn và quy tắc điều chỉnh |
| BANK-BDAY-05 | Tra cứu lịch sản phẩm khoản vay | Xác định đúng ngày đến hạn và ngày thu nợ |
| BANK-BDAY-06 | Tra cứu lịch theo đồng tiền USD | Dùng lịch USD/correspondent phù hợp tuyến |
| BANK-BDAY-07 | Giao dịch EUR có lịch khác USD | Không dùng lịch USD để xác định ngày giá trị EUR |
| BANK-BDAY-08 | Giao dịch ngoại tệ cần hai đồng tiền | Xác định lịch của cả hai đồng tiền theo quy tắc giao dịch |
| BANK-BDAY-09 | Giao dịch qua ngân hàng đại lý | Kiểm tra lịch correspondent/Nostro trước khi xác định ngày gửi/settlement |
| BANK-BDAY-10 | Giao dịch qua hệ thống thanh toán theo phiên | Xác định đúng ngày và phiên clearing |
| BANK-BDAY-11 | Giao dịch qua hệ thống tức thời | Áp dụng lịch và SLA của đúng hệ thống tức thời |
| BANK-BDAY-12 | Lưu ngày giao dịch | Lưu đúng ngày và thời điểm nhận theo múi giờ |
| BANK-BDAY-13 | Lưu ngày nghiệp vụ | Xác định theo lịch và cut-off có hiệu lực |
| BANK-BDAY-14 | Ngày ghi sổ khác ngày giao dịch | Lưu riêng hai ngày và đối soát được |
| BANK-BDAY-15 | Ngày giá trị khác ngày ghi sổ | Áp dụng ngày giá trị cho tính lãi/hiệu lực theo hợp đồng |
| BANK-BDAY-16 | Ngày settlement khác ngày ghi sổ khách hàng | Theo dõi clearing và ngày quyết toán riêng |
| BANK-BDAY-17 | Lệnh nhận trước cut-off | Xử lý trong phiên hiện tại nếu đáp ứng mọi điều kiện |
| BANK-BDAY-18 | Lệnh nhận sau cut-off | Chuyển phiên/ngày theo đúng quy tắc; không tự báo đã thực hiện |
| BANK-BDAY-19 | Lệnh được tạo trước cut-off nhưng duyệt sau cut-off | Dùng mốc phê duyệt theo quy tắc đã công bố |
| BANK-BDAY-20 | Lệnh batch đến sát cut-off | Xác định rõ thời điểm nhận file, xác thực và phê duyệt |
| BANK-BDAY-21 | Lệnh nhận vào ngày nghỉ qua kênh số | Cấp mã nhận lệnh và trạng thái chờ/thực hiện chính xác |
| BANK-BDAY-22 | Lệnh chuyển nội bộ khi quầy đóng | Xử lý theo lịch core banking nếu đủ điều kiện |
| BANK-BDAY-23 | Lệnh chuyển liên ngân hàng khi clearing nghỉ | Xếp chờ/hẹn ngày theo kênh; không ghi settlement giả |
| BANK-BDAY-24 | Chuyển USD khi correspondent nghỉ | Hiển thị ngày dự kiến và trạng thái chờ tuyến ngoại tệ |
| BANK-BDAY-25 | Múi giờ đối tác khác Việt Nam | Lưu thời điểm kèm múi giờ và áp dụng cut-off địa phương |
| BANK-BDAY-26 | Đối tác chuyển sang giờ mùa hè | Tính cut-off theo quy tắc múi giờ có hiệu lực tại ngày giao dịch |
| BANK-BDAY-27 | Ngày nghỉ bổ sung được công bố | Cập nhật lịch với nguồn, version và ngày hiệu lực |
| BANK-BDAY-28 | Ngày nghỉ đột xuất | Xác định lệnh bị ảnh hưởng và áp dụng lịch ngoại lệ có phê duyệt |
| BANK-BDAY-29 | Lịch bị thay đổi sau khi lệnh đã xác nhận | Không đổi hồi tố thiếu căn cứ; giữ version lịch gốc |
| BANK-BDAY-30 | Hai lịch có mâu thuẫn | Áp dụng nguồn có thẩm quyền theo nghiệp vụ hoặc đưa vào chờ xác minh |
| BANK-BDAY-31 | Ngày đáo hạn tiền gửi rơi vào ngày nghỉ | Áp dụng đúng điều khoản; lưu ngày gốc và ngày điều chỉnh |
| BANK-BDAY-32 | Ngày trả nợ rơi vào ngày nghỉ | Không đánh dấu quá hạn trái hợp đồng |
| BANK-BDAY-33 | Quy tắc Following được cấu hình | Chuyển sang ngày làm việc kế tiếp theo đúng calendar |
| BANK-BDAY-34 | Quy tắc Modified Following qua tháng | Lùi về ngày làm việc trước nếu ngày kế tiếp đổi tháng |
| BANK-BDAY-35 | Quy tắc Preceding được cấu hình | Chuyển sang ngày làm việc liền trước |
| BANK-BDAY-36 | Quy tắc Modified Preceding qua tháng | Tiến sang ngày làm việc kế tiếp nếu ngày trước đổi tháng |
| BANK-BDAY-37 | Hợp đồng không quy định điều chỉnh | Không tự chọn quy tắc; xử lý theo điều khoản/chính sách được phê duyệt |
| BANK-BDAY-38 | Tính lãi tiền gửi qua ngày nghỉ | Dùng đúng cơ sở ngày lịch/ngày làm việc theo hợp đồng |
| BANK-BDAY-39 | Tiền gửi tái tục tự động vào ngày nghỉ | Xác định đúng kỳ cũ, kỳ mới và lãi suất có hiệu lực |
| BANK-BDAY-40 | Thu nợ tự động vào ngày nghỉ | Chạy theo lịch khoản vay và quy tắc thu nợ |
| BANK-BDAY-41 | Thu nợ tự động chạy lại | Không ghi Nợ hoặc phân bổ gốc/lãi/phí hai lần |
| BANK-BDAY-42 | Ngày hạn mức reset | Reset theo ngày nghiệp vụ/múi giờ được cấu hình |
| BANK-BDAY-43 | Lệnh pending qua ngày nghỉ | Giữ nguyên Transaction ID và reservation còn hiệu lực |
| BANK-BDAY-44 | Reservation hết hạn qua ngày nghỉ | Giải phóng đúng thời hạn và đúng một lần |
| BANK-BDAY-45 | Reservation chuyển sang thực thi ngày kế tiếp | Không vừa giữ chỗ vừa ghi Nợ hai lần |
| BANK-BDAY-46 | Lệnh retry cùng Transaction ID qua ngày nghiệp vụ | Tra cứu giao dịch gốc; không tạo lệnh hoặc reservation mới |
| BANK-BDAY-47 | Hai Transaction ID độc lập cùng số tiền | Xử lý riêng theo lịch và chỉ thị từng lệnh |
| BANK-BDAY-48 | Hai lệnh độc lập cùng trừ một tài khoản | Kiểm tra khả dụng/hạn mức tổng hợp; không bỏ sót lệnh hợp lệ |
| BANK-BDAY-49 | Lệnh UNKNOWN tại EOD | Tra cứu clearing, Journal ID và đối tác; không gửi lại theo phỏng đoán |
| BANK-BDAY-50 | Giao dịch đã quyết toán nhưng phản hồi timeout | Cập nhật trạng thái gốc; không ghi Nợ/Có lần hai |
| BANK-BDAY-51 | Giao dịch nhận tiền chưa rõ ghi Có | Tra cứu mã gốc và clearing trước khi ghi Có lại |
| BANK-BDAY-52 | Chuyển ngày nghiệp vụ | Đối chiếu số dư đầu ngày mới với số dư cuối ngày trước |
| BANK-BDAY-53 | EOD có giao dịch pending | Chuyển tiếp đúng trạng thái, ngày giá trị và reservation |
| BANK-BDAY-54 | EOD có bút toán chưa cân bằng | Không đóng giao dịch như đã hoàn tất; đưa vào xử lý lỗi |
| BANK-BDAY-55 | Đối soát GL và sổ phụ | Tổng số dư chi tiết khớp tài khoản kiểm soát theo cùng ngày/phạm vi |
| BANK-BDAY-56 | Đối soát Nostro/correspondent | Chênh lệch có mã tham chiếu, ngày giá trị và tuổi khoản |
| BANK-BDAY-57 | Đối soát khoản vay và tiền gửi | Ngày đến hạn, ngày thu, gốc/lãi/phí và số dư khớp |
| BANK-BDAY-58 | Lịch thay đổi cut-off | Có version, ngày hiệu lực, phạm vi và người phê duyệt |
| BANK-BDAY-59 | Tải cao nhiều giao dịch qua cut-off | Độ trễ p95/p99 theo SLA; ngày nghiệp vụ và số dư không sai |
| BANK-BDAY-60 | Tra cứu một giao dịch qua nhiều ngày | Tái dựng được lịch đã dùng, Transaction ID, Journal ID, ngày giá trị và settlement |

## 20. Kết luận kiểm tra

Lịch nghiệp vụ ngân hàng phải được xác định theo chi nhánh, sản phẩm, kênh, đồng tiền, hệ thống thanh toán và ngân hàng đại lý. Chi nhánh nghỉ không nhất thiết làm kênh số ngừng hoạt động; ngân hàng mở cửa không có nghĩa hệ thống clearing hoặc correspondent của đồng tiền cũng mở.

Ngày giao dịch, ngày nghiệp vụ, ngày ghi sổ, ngày giá trị, ngày quyết toán và ngày đáo hạn phải được lưu riêng. Cut-off phải xác định rõ mốc thời gian được dùng và múi giờ liên quan. Ngày nghỉ phải được xử lý theo điều khoản sản phẩm và quy tắc điều chỉnh đã thỏa thuận; không tự áp dụng Following hoặc Preceding cho mọi sản phẩm.

Lịch ảnh hưởng trực tiếp đến thời điểm ghi Nợ/Có, số dư khả dụng, reservation, hạn mức ngày, lãi tiền gửi, ngày thu nợ và ngày settlement. Khi qua EOD, giao dịch pending/UNKNOWN phải được chuyển tiếp có kiểm soát, giữ mã tham chiếu gốc và được đối soát theo GL, sổ phụ, clearing/Nostro và xác nhận đối tác.

Một lệnh được gửi lại với cùng Transaction ID là retry của giao dịch gốc; không tạo thêm reservation, bút toán hoặc lần thanh toán. Hai Transaction ID độc lập có chỉ thị hợp lệ là hai giao dịch riêng, dù cùng số tiền và tài khoản nguồn. Khi tải cao, ngân hàng phải giữ đúng ngày nghiệp vụ, ngày giá trị và số dư; mọi giao dịch chưa rõ kết quả cần được tra cứu theo mã gốc, có tuổi khoản và người phụ trách trước khi thực hiện lại hoặc điều chỉnh.
