# Chọn nguồn dữ liệu khi hai hệ thống mâu thuẫn và ghi lại căn cứ quyết định

## Mục tiêu bài học

Trong bản đồ hệ thống doanh nghiệp, một đơn hàng có thể xuất hiện ở CRM, bán hàng, kho, cổng thanh toán và ERP. Khi hai màn hình cho kết quả khác nhau, BA không chọn màn hình quen thuộc nhất, cũng không mặc định bản ghi được cập nhật sau cùng là đúng.

Sau bài này, bạn có thể:

- Xác định hệ thống có thẩm quyền đối với **từng sự kiện hoặc dữ kiện**, thay vì chọn một hệ thống làm nguồn đúng cho mọi thứ.
- Phân biệt mâu thuẫn thật với khác biệt về định nghĩa, thời điểm và độ trễ đồng bộ.
- Chọn nguồn sau khi kiểm tra mã nối, trạng thái cuối và bằng chứng; giữ trạng thái chưa xác minh khi chưa đủ căn cứ.
- Ghi nhật ký quyết định để người khác tái kiểm tra được và biết việc nào còn chờ xử lý.

Phạm vi là phân tích nghiệp vụ và phân định trách nhiệm giữa các hệ thống. Việc tìm ra nguồn đúng không tự cấp quyền sửa chứng từ, hoàn tiền hay thông báo cho khách.

## 1. Chọn nguồn cho câu hỏi, không chọn nguồn cho cả đơn hàng

Một trạng thái như “hoàn tất” có thể nói về hoàn tất chăm sóc khách, hoàn tất giao hàng, hoàn tất hoàn tiền hoặc hoàn tất hạch toán. Nếu chưa định nghĩa câu hỏi, hai trạng thái khác nhau chưa chắc mâu thuẫn.

Ví dụ, cùng đơn DH42:

- “Khách còn phải thanh toán bao nhiêu theo đơn và trả hàng?” là câu hỏi về nghĩa vụ thương mại.
- “Cổng đã xác nhận hoàn bao nhiêu tiền?” là câu hỏi về chuyển động tiền.
- “ERP đã ghi nhận chứng từ và đối trừ công nợ chưa?” là câu hỏi về kế toán.

Đơn được chấp nhận trả hàng không đồng nghĩa tiền đã hoàn. Tiền đã thu không đồng nghĩa kho còn hàng để giao. ERP có hóa đơn 900.000 đồng không đồng nghĩa còn phải thu 900.000 đồng sau đối trừ.

**Nguyên tắc:** nguồn có thẩm quyền là hệ thống được giao tạo và quản lý một loại dữ kiện, trong một phạm vi đã xác định. Thẩm quyền đó cần được xác nhận trong bản đồ hệ thống hoặc quy ước nghiệp vụ, không suy ra từ tên sản phẩm.

### Ma trận nguồn có thẩm quyền trong tình huống giả lập

| Câu hỏi hoặc dữ kiện | Nguồn có thẩm quyền | Nguồn khác giúp kiểm tra | Không được suy ra |
|---|---|---|---|
| Khách KH8, cơ hội CH42 và việc cơ hội được chấp nhận | CRM | Tham chiếu từ đơn bán | Cơ hội được chấp nhận nghĩa là tiền đã thu |
| Nội dung DH42/L1, nghĩa vụ khách, chấp nhận trả hàng TR42 | Bán hàng | Phiếu kho, kết quả cổng, chứng từ ERP | Trạng thái của bán hàng thay thế xác nhận giao dịch cổng |
| Số giữ GH42, xuất PX42, nhận lại NK42 và tồn khả dụng | Kho | Dòng đơn, kiểm đếm và phiếu kiểm hàng | Có tiền thì được phép xuất dù không còn tồn |
| Kết quả thu GD42 và hoàn HT42 | Cổng thanh toán | Bảng kê, tham chiếu đối soát kế toán | CRM ghi “đã hoàn” là bằng chứng tiền đã hoàn |
| HD42, PT42, DC42 và công nợ đã ghi sổ | ERP | Nghĩa vụ trên bán hàng, bảng kê cổng, phiếu kho | Có số tiền phải thu ban đầu nghĩa là còn dư nợ cùng số tiền |

Ma trận này áp dụng cho dữ liệu của bài. Một doanh nghiệp khác có thể phân công khác. BA phải ghi rõ quyết định phân công, chủ sở hữu nghiệp vụ và phiên bản áp dụng.

Nguồn có thẩm quyền cũng có thể có lỗi hoặc dữ liệu chưa đầy đủ. Nếu cổng và bảng kê của chính cổng mâu thuẫn, không tùy tiện chọn một bên: giữ khoản cần xác minh, tìm bằng chứng bổ sung và giao người có quyền xử lý.

## 2. Dữ liệu để thực hành

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng; bỏ qua phí, thuế và chiết khấu. Tất cả thời điểm trong bảng cùng ngày theo giờ Việt Nam. Đầu ngày có 3 bộ đạt. Bán hàng xác định nghĩa vụ với khách; CRM quản lý khách và cơ hội; kho quản lý tồn khả dụng; cổng xác nhận thu, hoàn; ERP quản lý chứng từ và công nợ.

| Giờ | Nguồn, mã | Sự kiện đã biết |
|---|---|---|
| 08:55 | CRM, KH8 / CH42 | Cơ hội được chấp nhận |
| 09:00 | Bán hàng, DH42 / L1 | Tạo một đơn từ CH42, số lượng 2; hạn giữ đến 09:15 |
| 09:01 | Kho, GH42 | Giữ 2 bộ cho DH42 |
| 09:05 | Cổng, GD42 / E7 | Thu đủ 900.000 đồng |
| 09:06 | Cổng, E7 | Gửi lại cùng sự kiện thu |
| 10:00 | Kho, PX42 | Xuất 2 bộ cho L1 |
| 11:00 | Khách xác nhận | Đã nhận đủ 2 bộ |
| 11:02 | ERP, HD42 / PT42 | Ghi nhận 900.000 đồng phải thu và đối trừ số tiền đã thu |
| 15:00 | Bán hàng TR42, kho NK42 | Khách trả 1 bộ; kho tiếp nhận, kiểm đạt rồi nhập lại |
| 15:30 | ERP DC42, cổng HT42 | Giảm nghĩa vụ khách 450.000 đồng và hoàn đủ 450.000 đồng |

Quy tắc quyền hạn của tình huống:

- Người duyệt yêu cầu hoàn phải khác người đề nghị và còn thẩm quyền tại thời điểm duyệt.
- Kho xác nhận thực nhận, không tự sửa giá hoàn hoặc tự tạo giao dịch cổng.
- Kế toán đối soát độc lập.
- Người bán không có quyền tự ghi giao dịch cổng.

Đây là dữ liệu học tập. Các bước trao đổi, phê duyệt và thông báo dưới đây là thiết kế cách xử lý, không phải yêu cầu liên hệ người thật.

## 3. Chuẩn hóa trước khi kết luận có mâu thuẫn

Đặt hai quan sát cạnh nhau theo cùng một khung:

| Thành phần | Cần kiểm tra | Ví dụ sai dễ gặp |
|---|---|---|
| Đối tượng | Cùng khách, đơn, dòng, giao dịch và loại nghiệp vụ? | So giao dịch thu GD42 với yêu cầu hoàn HT42 |
| Định nghĩa | Cùng là tiền thu, tiền ròng, nghĩa vụ hay dư nợ? | So giá trị hóa đơn với dư nợ sau đối trừ |
| Đơn vị | Cùng tiền tệ, đơn vị hàng và dấu cộng/trừ? | Coi số lượng bộ là số lượng linh kiện |
| Phạm vi | Cùng cửa hàng, tài khoản cổng, đơn vị kế toán? | Tra đúng mã nhưng nhầm tài khoản merchant |
| Thời điểm | Cùng mốc nghiệp vụ và cùng mức đầy đủ dữ liệu? | So kho ở 09:06 với kho sau xuất lúc 10:00 |
| Mức xác nhận | Đề nghị, đã duyệt, đang xử lý hay đã xác nhận cuối? | Coi “gửi lệnh hoàn” là “đã hoàn tiền” |
| Tính duy nhất | Một nghiệp vụ hay nhiều lần giao cùng sự kiện? | Cộng hai bản tin E7 thành hai lần thu |

Với số tiền đầu vào, trước hết kiểm tra đó là **số nguyên dương theo đồng**. Dữ liệu không hợp lệ phải được đánh dấu lỗi đầu vào, không đưa vào tính tổng hợp lệ hoặc chọn nguồn để hợp thức hóa. Số 0 ở chỉ tiêu tính toán như “dư nợ bằng 0” là kết quả hợp lệ, không phải yêu cầu giao dịch có số tiền bằng 0.

Đối với luồng duyệt phiếu, số tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước khi chọn cấp duyệt. Chỉ phiếu hợp lệ, đủ chứng từ mới xét trưởng bộ phận dưới 20 triệu đồng hoặc giám đốc từ 20 triệu đồng. Không tự áp ngưỡng này vào quyền duyệt hoàn tiền nếu quy định hoàn chưa giao ngưỡng đó; bài này chỉ xác định yêu cầu tách người đề nghị với người duyệt.

### Hai loại thời gian phải giữ riêng

- **Thời gian xảy ra nghiệp vụ:** cổng xác nhận thu GD42 lúc 09:05.
- **Thời gian hệ thống nhận hoặc ghi nhận:** bản tin E7 được gửi lại lúc 09:06; hệ thống đích có thể ghi nhận muộn hơn.

Một bản sao cập nhật lúc 09:06 không tạo ra lần thu mới và không làm sự kiện thu trở thành nghiệp vụ xảy ra lúc 09:06. Khi chốt trạng thái tại một mốc, ghi rõ đang mô tả thực tế nghiệp vụ theo bằng chứng đã có hay chỉ dữ liệu một hệ thống đã nhận đến mốc đó.

## 4. Quy trình xử lý một chênh lệch

### Bước 1: Viết câu hỏi có thể kiểm chứng

Tránh “đơn này đúng hay sai?”. Dùng câu hỏi cụ thể:

> Tại 09:06, DH42 có một hay hai khoản thu đã được cổng xác nhận, tổng giá trị bao nhiêu?

Đặt mã vụ việc, phạm vi tài khoản, mốc so sánh và tác động cần ngăn. Ví dụ: chưa phát hành thêm phiếu thu vì thấy hai bản tin E7.

### Bước 2: Thu bằng chứng tối thiểu và nối mã

Chỉ đọc dữ liệu cần thiết, trong phạm vi được phân quyền. Ưu tiên bản ghi nguồn có mã giao dịch, loại nghiệp vụ, số tiền, tiền tệ, trạng thái và dấu thời gian; kèm dấu vết sự kiện hoặc bảng kê khi cần.

| Nhóm đối tượng | Mã của tình huống | Vai trò nối |
|---|---|---|
| Khách và cơ hội | KH8, CH42 | Xác định nguồn phát sinh đơn |
| Đơn và dòng | DH42, L1 | Trục đối chiếu bán hàng và số lượng |
| Kho | GH42, PX42, NK42 | Giữ, xuất, nhận lại theo đúng đơn/dòng |
| Thu | GD42, E7 | GD42 là giao dịch; E7 là sự kiện được gửi lại |
| Trả và hoàn | TR42, HT42 | Phân biệt quyết định trả hàng với kết quả chuyển tiền hoàn |
| Kế toán | HD42, PT42, DC42 | Chứng từ phát sinh, đối trừ và điều chỉnh |

Không dùng riêng số tiền và tên khách để nối hai bản ghi. Hai nghiệp vụ có thể cùng giá trị. Nếu thiếu liên kết HT42 với TR42/DH42 thì ghi “chưa xác minh liên kết”, không tự ghép vì cùng 450.000 đồng.

### Bước 3: Phân loại khác biệt

1. **Khác nghĩa:** “phải thu phát sinh 900.000” khác “dư nợ còn lại 0”.
2. **Khác thời điểm hoặc độ trễ:** cổng đã xác nhận nhưng CRM chưa nhận kết quả.
3. **Bản tin trùng:** cùng E7 được giao hai lần.
4. **Sai dữ liệu hoặc sai liên kết:** một bản tin trùng tạo thêm phiếu thu; HT42 gắn nhầm đơn.
5. **Chưa đủ bằng chứng:** chưa tra được giao dịch cuối hoặc chưa xác định đúng tài khoản cổng.

Loại 1 có thể chỉ cần sửa cách diễn đạt hoặc báo cáo. Loại 2 cần theo dõi đồng bộ. Loại 3 cần khử trùng ở bên nhận. Loại 4 cần điều chỉnh theo quyền hạn. Loại 5 chưa được đóng vụ việc.

### Bước 4: Áp dụng ma trận thẩm quyền và kiểm tra chéo

Chọn nguồn theo loại dữ kiện ở mục 1, rồi kiểm tra:

- Bản ghi có đúng đối tượng và phạm vi không?
- Trạng thái đã là kết quả cuối của nghiệp vụ đang hỏi chưa?
- Có bằng chứng độc lập phù hợp như bảng kê hoặc chứng từ đối trừ không?
- Có sai lệch chưa giải thích giữa nguồn chính và bằng chứng kiểm tra chéo không?

Không dùng quy tắc “hệ thống cập nhật cuối thắng”. Bản tin đến sau có thể là bản gửi lại của sự kiện cũ. Cũng không dùng biểu quyết ba hệ thống thắng một hệ thống: ba hệ thống có thể cùng sao chép từ một bản ghi sai.

### Bước 5: Ra kết luận đúng mức và giao việc còn lại

Kết luận có thể là:

- **Đã xác minh:** đủ bằng chứng cho dữ kiện cụ thể.
- **Tạm thời:** có nguồn phù hợp nhưng còn điều kiện cần kiểm tra.
- **Chưa xác minh:** thiếu mã nối, thiếu trạng thái cuối hoặc bằng chứng còn mâu thuẫn.

Tách kết luận khỏi hành động sửa. “Một khoản thu 900.000 đồng” không có nghĩa BA được xóa phiếu thu thừa. Kế toán hoặc chủ hệ thống có thẩm quyền xử lý chứng từ, giữ liên kết tới bản ghi gốc và nhật ký điều chỉnh.

## 5. Các quyết định mẫu trên DH42

### 5.1. Hai lần nhận E7, chỉ một khoản thu

Nếu màn hình bán hàng hiển thị hai bản tin E7, câu hỏi là số nghiệp vụ thu, không phải số lần nhận thông điệp.

Căn cứ:

- Cả hai thông điệp cùng tham chiếu GD42 và cùng sự kiện E7.
- Dữ kiện cổng xác nhận một lần thu 900.000 đồng lúc 09:05.
- Bản tin lúc 09:06 là lần gửi lại, không phải giao dịch thu khác.

Kết luận: tại 09:06 có **một khoản thu 900.000 đồng**, không phải 1.800.000 đồng. Bộ khóa khử trùng cần có phạm vi nguồn/tài khoản và mã sự kiện, không mặc định E7 duy nhất toàn doanh nghiệp. Mã giao dịch giúp kiểm tra tác động tiền; mã sự kiện giúp nhận diện lần giao lại.

Nếu phía nhận đã tạo hai phiếu thu, ghi nhận đây là lỗi tác động ở hệ thống đích. Không sửa dữ liệu cổng để khớp hai phiếu sai.

### 5.2. Hóa đơn 900.000 đồng và dư nợ bằng 0 không mâu thuẫn

Tại 11:02, ERP ghi nhận 900.000 đồng phải thu, sau đó đối trừ số tiền đã thu 900.000 đồng:

**Dư nợ = 900.000 − 900.000 = 0 đồng.**

HD42 chứng minh khoản phải thu phát sinh; PT42 và dấu vết đối trừ chứng minh khoản thu được ghi nhận và sử dụng. Chỉ nhìn giá trị HD42 rồi báo “khách còn nợ 900.000 đồng” là chọn sai chỉ tiêu, không phải phát hiện cổng thanh toán sai.

### 5.3. Trả hàng không phải chỉ là một nhãn “đã hoàn”

Tại 15:30 của luồng chính, cần tách bốn kết luận:

| Kết luận | Căn cứ chính |
|---|---|
| Khách trả 1 bộ và nghĩa vụ giảm 450.000 đồng | TR42 tại bán hàng |
| Có 1 bộ đạt đã nhập lại | NK42 và kết quả kiểm hàng của kho |
| Đã hoàn 450.000 đồng | Kết quả cuối HT42 tại cổng |
| Đã ghi nhận điều chỉnh và công nợ | DC42, các chứng từ và đối trừ tại ERP |

Việc khách nói đã gửi trả chưa thay thế được xác nhận thực nhận của kho. Việc ERP đã giảm nghĩa vụ chưa thay thế được xác nhận hoàn tiền của cổng.

Các số kiểm tra của luồng chính:

| Mốc | Tồn vật lý đạt | Đang giữ | Khả dụng | Tiền thu ròng đã xác nhận | Công nợ ERP |
|---|---:|---:|---:|---:|---|
| 09:06 | 3 bộ | 2 bộ | 1 bộ | 900.000 đồng | Chưa có dữ kiện hạch toán ở mốc này |
| 11:02 | 1 bộ | 0 bộ | 1 bộ | 900.000 đồng | 0 đồng sau đối trừ |
| 15:30 | 2 bộ | 0 bộ | 2 bộ | 450.000 đồng | 0 đồng sau điều chỉnh |

Tại 15:30, bán ròng 1 bộ; nghĩa vụ khách còn 450.000 đồng và tiền thu ròng cũng 450.000 đồng. Không suy công nợ ERP ở 09:06 bằng 0 chỉ vì biết khách đã trả tiền; bài chưa cho trạng thái ghi sổ lúc đó.

## 6. Khi CRM báo “đã hoàn” nhưng cổng còn “đang chờ”

Đây là **biến thể độc lập**, thay cho kết quả hoàn đủ tại 15:30 của luồng chính. Giữ các dữ kiện trả 1 bộ, NK42 đạt và nghĩa vụ giảm 450.000 đồng; riêng HT42 chưa có xác nhận hoàn thành ở cổng. CRM lại hiển thị “đã hoàn”.

Cách xử lý:

1. Người hỗ trợ tra đúng HT42 tại cổng, kiểm tra tài khoản, liên kết DH42/TR42, số tiền và trạng thái cuối.
2. Chọn cổng làm nguồn cho câu hỏi “tiền hoàn đã được xác nhận chưa?”. CRM chỉ là trạng thái phục vụ chăm sóc khách, không đủ chứng minh chuyển tiền.
3. Ghi “HT42 đang chờ, chưa xác nhận hoàn thành”; kế toán giữ dòng chờ đối soát.
4. Không gửi lệnh hoàn thứ hai để làm cho CRM có vẻ đúng. Nếu cần thử lại, phải theo quy trình xác minh yêu cầu cũ và cơ chế chống trùng, không tự tạo yêu cầu kinh tế mới.
5. Giao chủ sở hữu theo dõi và ghi điều kiện đóng: có kết quả cuối HT42, đối chiếu đúng số tiền và cập nhật các hệ thống liên quan.

Ở biến thể này, tiền thu ròng **đã được cổng xác nhận vẫn là 900.000 đồng** trong khi còn 450.000 đồng cần hoàn theo nghĩa vụ đã giảm. Không lấy 900.000 − 450.000 rồi tuyên bố tiền thực thu ròng còn 450.000 đồng khi hoàn chưa được xác nhận.

Công nợ hoặc khoản chờ hoàn tại ERP phải theo bằng chứng ghi sổ thực tế và quy định hạch toán. Không tự gán trạng thái ERP bằng trạng thái CRM.

## 7. Nhánh độc lập: nhận kết quả thu sau khi hết quyền giữ

Lặp lại từ 09:01: không có E7 trước hạn. Kho giải phóng giữ lúc 09:15, bán hết hàng cho người khác lúc 09:16; đến 09:18 mới nhận kết quả thu 900.000 đồng. Chính sách không bán âm, không chờ bổ sung hàng.

Hai dữ kiện cùng có thể đúng:

- Cổng có khoản thu 900.000 đồng đã được xác minh.
- Kho không còn hàng khả dụng cho DH42.

Không chọn một dữ kiện để phủ nhận dữ kiện kia. Cũng không dùng thời gian nhận 09:18 để tự kết luận thời gian phát sinh thu tại cổng; cần tra thời gian nghiệp vụ gốc.

**Quyết định nghiệp vụ:** không xuất hàng cho DH42; bán hàng ghi nhận không thể thực hiện nghĩa vụ giao theo chính sách và đề nghị hoàn đủ 900.000 đồng với mã hoàn riêng.

Phân công trong phương án xử lý:

| Vai trò | Việc phải làm | Bằng chứng cần giữ |
|---|---|---|
| Kế toán được phân quyền | Xác minh giao dịch thu tại đúng tài khoản cổng, đối chiếu bảng kê | Mã giao dịch thực tế, trạng thái, số tiền, thời gian gốc và kết quả đối chiếu |
| Kho | Xác nhận hết giữ, hết tồn khả dụng; không xuất âm | Lịch sử GH42 và tồn theo mốc |
| Bán hàng hoặc hỗ trợ | Ghi nhận không thể giao và chuẩn bị thông báo khách | Đơn, lý do, mã theo dõi xử lý và nội dung thông báo |
| Người duyệt khác người đề nghị | Duyệt hoàn đúng phạm vi ủy quyền còn hiệu lực | Người đề nghị, người duyệt, thời gian và căn cứ quyền |
| Người vận hành thanh toán được cấp quyền | Thực hiện yêu cầu hoàn đã duyệt; theo dõi kết quả cuối | Mã hoàn mới và trạng thái cổng |

Nội dung thông báo cần nói rõ khoản thanh toán đã được xác nhận nhưng hàng không còn sau khi hết hạn giữ; cửa hàng không thể giao và đang xử lý hoàn đủ. Chỉ báo “đã hoàn” khi có xác nhận cuối, không cam kết thời gian tiền về tài khoản nếu chưa có căn cứ.

Chỉ kết luận tiền thu ròng bằng 0 sau khi xác nhận hoàn đủ 900.000 đồng. Trước đó phải giữ rõ khoản đã thu và khoản hoàn đang xử lý. Nhánh này không cộng vào số thu, tồn hoặc hoàn của luồng chính.

## 8. Ghi nhật ký để quyết định có thể tái kiểm tra

Nhật ký quyết định không chỉ ghi “chọn cổng vì cổng đúng”. Nó phải nối được câu hỏi, bằng chứng, quy tắc và hành động.

### Mẫu tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Mã vụ việc, người lập | Định danh chênh lệch, người chịu trách nhiệm ghi nhận |
| Câu hỏi và phạm vi | Dữ kiện nào, đơn nào, tài khoản/đơn vị nào, mốc nào |
| Hai quan sát ban đầu | Giá trị, định nghĩa trạng thái, nguồn và thời gian quan sát |
| Mã nối | Đơn, dòng, giao dịch, sự kiện, trả hàng, chứng từ liên quan |
| Bằng chứng | Tham chiếu bản ghi/bảng kê/log, thời điểm lấy, quyền truy cập phù hợp |
| Quy tắc thẩm quyền | Nguồn được giao quản lý dữ kiện; phiên bản quy ước áp dụng |
| Phân tích | Khác nghĩa, trễ, trùng, sai liên kết hay chưa đủ dữ liệu |
| Kết luận và độ chắc chắn | Đã xác minh, tạm thời hoặc chưa xác minh; giới hạn của kết luận |
| Hành động và chủ sở hữu | Ai xử lý, ai duyệt, việc gì không được làm |
| Theo dõi | Hạn kiểm tra theo quy trình, điều kiện đóng và bằng chứng kết quả |

Bằng chứng nên là tham chiếu có thể truy vết trong kho được phép truy cập, không sao chép toàn bộ dữ liệu cá nhân vào nhật ký. Ảnh màn hình cần có ngữ cảnh mã và thời điểm; ảnh bị cắt mất trạng thái hoặc phạm vi tài khoản không đủ để kết luận.

### Ví dụ nhật ký đã điền: E7 gửi lại

| Trường | Nội dung |
|---|---|
| Mã vụ việc | DT-DH42-E7 |
| Câu hỏi | Tại 09:06, DH42 có bao nhiêu khoản thu được xác nhận? |
| Quan sát | Có bản tin E7 lúc 09:05 và bản gửi lại lúc 09:06; cần tránh đếm thành hai khoản |
| Mã nối | CH42 → DH42/L1 → GD42; E7 thuộc giao dịch GD42 |
| Căn cứ nguồn | Dữ kiện cổng của tình huống xác nhận GD42 thu 900.000 đồng; E7 gửi lại |
| Quy tắc | Cổng quản lý kết quả thu; số lần nhận sự kiện không phải số giao dịch kinh tế |
| Phân tích | Trùng sự kiện truyền đến, không có bằng chứng khoản thu thứ hai |
| Kết luận | Đã xác minh trong dữ liệu bài: 1 khoản thu, 900.000 đồng |
| Hành động | Bên nhận khử trùng E7; kế toán đối chiếu và xử lý nếu đã có phiếu thu thừa theo quyền |
| Điều kiện đóng | Một tác động thu cho GD42, không phát sinh phiếu mới do bản gửi lại; giữ dấu vết cả hai lần nhận |

Trong vận hành thật, thay mô tả “dữ kiện của tình huống” bằng tham chiếu bản ghi đã tra, bảng kê và thời điểm truy xuất thực tế. Không ghi đã kiểm tra bảng kê nếu chưa kiểm tra.

Nếu thông tin mới làm thay đổi kết luận, thêm bản cập nhật nêu lý do, người xác minh và bằng chứng mới. Không xóa căn cứ cũ để che việc từng ra quyết định tạm thời.

## 9. Bài thực hành

### Bài A: Chọn nguồn và diễn đạt kết luận

Dùng luồng chính ở mục 2. Với mỗi phát biểu sau, hãy ghi: câu hỏi chính xác, nguồn có thẩm quyền, bằng chứng cần kiểm tra, kết luận và việc cần giao:

1. “Nhận E7 hai lần nên DH42 đã thu 1.800.000 đồng.”
2. “HD42 là 900.000 đồng nên khách vẫn còn nợ 900.000 đồng lúc 11:02.”
3. “NK42 đã nhập lại một bộ nên chắc chắn khách đã nhận tiền hoàn.”
4. “CRM báo đã hoàn thì không cần tra HT42.” Với câu này dùng riêng biến thể ở mục 6.

Nộp một bảng nguồn theo dữ kiện và một nhật ký quyết định. Nhật ký phải ghi rõ phần đã xác minh và phần còn chờ; không chỉ nêu tên hệ thống.

### Bài B: Không trộn yêu cầu trùng với nhiều lần hoàn hợp lệ

Đây là **ca độc lập**, không dùng TR42/HT42 và không cộng vào luồng chính.

Một đơn hàng giá trị 900.000 đồng có hai yêu cầu hoàn riêng: R1 là 300.000 đồng, R2 là 200.000 đồng. Cả hai đã được duyệt hợp lệ và có xác nhận hoàn thành ở cổng. Sau đó yêu cầu R2 được gửi lại với cùng mã yêu cầu; không có nghiệp vụ hoàn mới.

Hãy xác định tổng hoàn, tiền thu ròng và cách ghi căn cứ để không đếm yêu cầu gửi lại thành lần hoàn thứ ba. Nếu chưa tra được kết quả của R2 ở cổng, kết luận cần thay đổi ra sao?

### Bài C: Chọn nguồn nhưng không bỏ qua chính sách

Dùng riêng nhánh tại mục 7. Viết quyết định ngắn trả lời:

- Tiền đã thu hay chưa, hàng có còn giao được không?
- Ai xác minh giao dịch, ai xác nhận kho, ai đề nghị và ai duyệt hoàn?
- Khi nào được thông báo “đã hoàn đủ” và khi nào đóng đối soát?

Không giả định có thể bổ sung hàng hoặc cho phép xuất âm.

## 10. Tự đối chiếu

### Đối chiếu bài A

1. Cổng xác nhận GD42 là một khoản thu 900.000 đồng. E7 gửi lại không sinh giao dịch thu mới; kiểm tra tác động trùng ở bên nhận.
2. Phải đọc HD42 cùng PT42 và đối trừ. Dư nợ lúc 11:02 bằng 0, không phải giá trị phải thu ban đầu.
3. Kho chỉ chứng minh thực nhận và chất lượng hàng. Cần kết quả cuối HT42 ở cổng để kết luận tiền hoàn.
4. Trong biến thể, cổng còn chờ nên chưa xác nhận hoàn thành. Giữ dòng chờ đối soát, không tạo lệnh thứ hai, sửa trạng thái bản sao theo quy trình sau khi có căn cứ.

### Đối chiếu bài B

- R1 và R2 là hai nghiệp vụ khác nhau: tổng hoàn đã xác nhận = 300.000 + 200.000 = **500.000 đồng**.
- Bản gửi lại R2 không cộng thêm 200.000 đồng.
- Tiền thu ròng = 900.000 − 500.000 = **400.000 đồng**.
- Căn cứ phải nối R1, R2 với các giao dịch hoàn tương ứng tại cổng; phân biệt mã yêu cầu với mã sự kiện kết quả. Không chỉ cộng số bản tin nhận được.
- Nếu chỉ R1 đã được xác nhận, còn R2 chưa tra được kết quả cuối, tổng hoàn đã xác nhận là 300.000 đồng, tiền thu ròng theo xác nhận là 600.000 đồng, còn 200.000 đồng chờ xác minh. Chưa kết luận R2 thất bại hoặc gửi lệnh mới chỉ vì thiếu bản tin.

### Đối chiếu bài C

Chấp nhận bằng chứng đã thu, đồng thời chấp nhận bằng chứng hết tồn. Không xuất hàng; đề nghị hoàn đủ 900.000 đồng theo mã riêng, người duyệt khác người đề nghị. Kế toán xác minh tiền và đối soát độc lập; kho xác nhận tồn; bán hàng hoặc hỗ trợ thông báo tình trạng đúng mức. Theo dõi tới kết quả cuối rồi mới xác nhận tiền ròng bằng 0 và đóng vụ việc theo chứng từ.

## 11. Checklist trước khi chốt một quyết định

- [ ] Câu hỏi nói rõ dữ kiện, đối tượng, phạm vi và mốc thời gian.
- [ ] Số tiền đầu vào hợp lệ; đơn vị và tiền tệ thống nhất.
- [ ] Mã nối đã được xác minh, không nối chỉ bằng số tiền.
- [ ] Đã phân biệt sự kiện nghiệp vụ với lần nhận thông điệp.
- [ ] Nguồn được chọn có thẩm quyền đối với đúng dữ kiện đang hỏi.
- [ ] Đã phân biệt khác nghĩa, độ trễ, bản tin trùng và sai dữ liệu.
- [ ] Kết luận không vượt quá bằng chứng; trạng thái chờ chưa bị đổi thành hoàn tất.
- [ ] Hành động sửa, duyệt và đối soát được giao đúng người, không tự cấp quyền.
- [ ] Nhật ký giữ được căn cứ, giới hạn, chủ sở hữu và điều kiện đóng.

**Điểm cần nhớ:** hai hệ thống có thể cùng đúng về hai khía cạnh khác nhau của cùng một đơn hàng. BA làm rõ khía cạnh đó, chọn bằng chứng phù hợp và để lại quyết định có thể kiểm chứng, thay vì ép tất cả hệ thống có cùng một nhãn trạng thái.
