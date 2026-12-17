# Tỷ giá thay đổi trong lúc giao dịch còn chờ phê duyệt

## 1. Bản chất nghiệp vụ

Giao dịch ngoại tệ có thể phải qua bước phê duyệt trước khi được ghi sổ hoặc thực hiện thanh toán. Trong khoảng thời gian từ lúc khách hàng xem báo giá, xác nhận giao dịch đến khi người có thẩm quyền phê duyệt, tỷ giá thị trường có thể thay đổi. Ngân hàng phải xác định rõ tỷ giá nào ràng buộc giao dịch, ai chịu rủi ro biến động giá và khi nào cần xin khách hàng xác nhận lại.

Không thể lấy tỷ giá mới nhất trên màn hình để tự động thay thế tỷ giá khách hàng đã chấp thuận. Cũng không thể mặc nhiên giữ tỷ giá cũ nếu báo giá chỉ có tính tham khảo hoặc đã hết hiệu lực trước khi giao dịch được hình thành. Kết quả phụ thuộc điều kiện sản phẩm, thỏa thuận với khách hàng và thời điểm hình thành cam kết mua/bán ngoại tệ.

Phải tách biệt các mốc:

- Ngân hàng tạo và hiển thị báo giá.
- Khách hàng chấp thuận báo giá và chỉ thị giao dịch.
- Ngân hàng tiếp nhận lệnh, kiểm tra số dư/hạn mức và giữ tiền nếu cần.
- Người có thẩm quyền phê duyệt.
- Ngân hàng xác nhận/booking giao dịch ngoại tệ.
- Giao tiền hoặc ghi Có tài khoản ngoại tệ, thanh toán và quyết toán theo ngày giá trị.

Một giao dịch ở trạng thái chờ phê duyệt có thể đã có báo giá được khóa hoặc mới chỉ có báo giá có điều kiện. Trạng thái chờ phê duyệt tự nó không trả lời được câu hỏi tỷ giá có còn hiệu lực hay không. Hồ sơ phải lưu căn cứ để xác định giá áp dụng.

Bài này tập trung vào giao dịch mua/bán ngoại tệ của khách hàng tại ngân hàng, thay đổi tỷ giá trong lúc chờ duyệt, tác động đến số dư, hạn mức, quyền phê duyệt, bút toán và đối soát. Tỷ giá, phí, thời hạn báo giá, quy tắc ngoại hối và nghĩa vụ hợp đồng thực tế phải theo sản phẩm, thỏa thuận và quy định hiện hành.

## 2. Các loại tỷ giá và chiều giao dịch

### 2.1. Tỷ giá thị trường và tỷ giá khách hàng

Ngân hàng có thể sử dụng nhiều loại giá với mục đích khác nhau:

| Loại tỷ giá | Ý nghĩa nghiệp vụ | Dùng để quyết định |
|---|---|---|
| Tỷ giá tham chiếu/giữa thị trường | Giá tham khảo từ thị trường hoặc nguồn dữ liệu | Theo dõi thị trường, không mặc nhiên là giá giao dịch với khách |
| Tỷ giá mua của ngân hàng (bid) | Giá ngân hàng mua ngoại tệ từ khách hàng | Khách bán ngoại tệ cho ngân hàng |
| Tỷ giá bán của ngân hàng (ask) | Giá ngân hàng bán ngoại tệ cho khách hàng | Khách mua ngoại tệ từ ngân hàng |
| Tỷ giá khách hàng được chào | Giá cụ thể đã tính spread/chính sách khách hàng | Xác định số tiền khách phải trả hoặc nhận |
| Tỷ giá nội bộ/transfer pricing | Giá quản trị vị thế, điều chuyển vốn hoặc đánh giá hiệu quả | Quản trị nội bộ; không thay thế giá đã thỏa thuận với khách |
| Tỷ giá hạch toán | Tỷ giá dùng ghi nhận kế toán theo chính sách | Quy đổi giá trị sổ sách và đánh giá chênh lệch |

Tỷ giá tham chiếu có thể thay đổi liên tục. Tỷ giá khách hàng được chào có thể có thời hạn hiệu lực ngắn và chịu điều kiện cụ thể. Tỷ giá nội bộ có thể khác tỷ giá khách hàng vì spread, chi phí vốn, thanh khoản, rủi ro và chính sách giá.

### 2.2. Xác định đúng chiều mua/bán

| Ý định của khách hàng | Vai trò của ngân hàng | Tỷ giá áp dụng |
|---|---|---|
| Khách bán USD, nhận VND | Ngân hàng mua USD | Tỷ giá mua USD của ngân hàng |
| Khách mua USD, trả VND | Ngân hàng bán USD | Tỷ giá bán USD của ngân hàng |
| Khách bán EUR, nhận USD | Ngân hàng mua EUR và bán USD hoặc áp dụng tỷ giá chéo | Giá chéo được chào cho đúng chiều |

Không dùng tỷ giá mua thay tỷ giá bán hoặc đảo ngược cách yết giá. Hồ sơ phải nêu đồng tiền cơ sở, đồng tiền định giá và đơn vị yết giá. Ví dụ 25.100 VND/USD có nghĩa một USD đổi được 25.100 VND.

### 2.3. Công thức số tiền

Nếu khách mua USD từ ngân hàng, số tiền VND phải trả trước phí:

\[
\text{VND phải trả} = \text{USD khách mua} \times \text{Tỷ giá bán USD}
\]

Nếu khách bán USD cho ngân hàng, số tiền VND nhận trước phí:

\[
\text{VND nhận} = \text{USD khách bán} \times \text{Tỷ giá mua USD}
\]

Phí được tính riêng theo đồng tiền và bên chịu phí. Không trộn phí vào tỷ giá nếu sản phẩm yêu cầu hiển thị riêng; không khấu trừ hai lần một khoản phí đã thu ở kênh khác.

## 3. Hồ sơ báo giá và lệnh ngoại tệ

### 3.1. Thông tin bắt buộc của báo giá

Mỗi báo giá cần có:

- Mã báo giá duy nhất.
- Cặp tiền và chiều khách mua/bán.
- Số tiền ngoại tệ hoặc số tiền nội tệ được cố định.
- Tỷ giá, loại giá mua/bán và đơn vị yết giá.
- Nguồn giá, thời điểm lấy giá và thời điểm tạo báo giá.
- Thời điểm hết hiệu lực.
- Phí, spread hoặc điều kiện miễn phí.
- Số tiền còn lại khách phải trả/được nhận.
- Điều kiện khóa giá: khi hiển thị, khi khách chấp thuận, khi ngân hàng phê duyệt hay khi booking.
- Điều kiện phê duyệt, hạn mức và ngày giá trị.

Nếu báo giá có điều kiện, nội dung hiển thị phải nói rõ giao dịch chưa được xác nhận cuối cùng và có thể cần lấy lại tỷ giá khi phê duyệt. Nếu giá được khóa khi khách chấp thuận, phải nêu thời hạn giữ giá và điều kiện làm mất hiệu lực.

### 3.2. Hồ sơ lệnh giao dịch

| Trường | Ý nghĩa |
|---|---|
| Mã lệnh khách hàng | Định danh ý định mua/bán ngoại tệ |
| Mã báo giá | Liên kết đúng giá khách đã xem/chấp thuận |
| Khách hàng và tài khoản nguồn | Chủ thể và tài khoản bị ghi Nợ/giữ tiền |
| Tài khoản nhận ngoại tệ/nội tệ | Nơi ghi Có số tiền sau quy đổi |
| Cặp tiền và chiều giao dịch | Xác định ngân hàng mua hay bán đồng tiền nào |
| Số tiền hai đồng tiền | Số tiền gốc và số tiền quy đổi |
| Tỷ giá được chấp thuận | Giá được dùng theo quy tắc khóa giá |
| Thời điểm khách chấp thuận | Mốc xác định chấp nhận trong hạn báo giá |
| Trạng thái phê duyệt | Người duyệt, cấp duyệt, thời điểm và kết quả |
| Trạng thái giữ tiền | Số tiền, đồng tiền, tài khoản và thời hạn giữ |
| Ngày giao dịch/ngày giá trị | Mốc booking và thanh toán |
| Bút toán và tham chiếu thanh toán | Bằng chứng tác động sổ cái và dòng tiền |

### 3.3. Thời điểm phải lưu chính xác

Tối thiểu phải lưu thời điểm báo giá được tạo, khách chấp thuận, lệnh được tiếp nhận, tiền được giữ, người duyệt bắt đầu/kết thúc xử lý, giá được xác nhận lại, booking được ghi nhận và thanh toán hoàn tất. Các mốc này giúp phân biệt báo giá hết hạn trước khi khách chấp thuận với tỷ giá thị trường thay đổi sau khi khách đã chấp thuận.

Không dùng thời gian người dùng nhìn thấy trên ảnh chụp màn hình làm bằng chứng duy nhất. Căn cứ là bản ghi báo giá và xác nhận trên kênh ngân hàng có thể truy xuất theo mã giao dịch.

## 4. Quy tắc xác định thời điểm khóa tỷ giá

### 4.1. Mô hình A: khóa tỷ giá khi khách chấp thuận

Theo mô hình này, báo giá có thời hạn. Nếu khách hàng chấp thuận hợp lệ trước khi báo giá hết hạn và đáp ứng điều kiện xác thực, tỷ giá được khóa cho lệnh. Phê duyệt sau đó là kiểm soát nội bộ về quyền giao dịch, hạn mức hoặc tuân thủ; bản thân việc người duyệt xử lý chậm không tự thay đổi giá khách đã chấp thuận.

Ngân hàng phải xác định trước:

- Thời hạn báo giá và thời hạn hoàn tất phê duyệt/booking.
- Số tiền được khóa và thời gian giữ tiền.
- Điều kiện ngân hàng có quyền từ chối lệnh dù khách đã chấp thuận.
- Cách xử lý khi vượt hạn mức, thiếu hồ sơ hoặc phát hiện cảnh báo tuân thủ.
- Trách nhiệm khi ngân hàng không thể thực hiện giá đã khóa do lỗi nội bộ.

Nếu ngân hàng đã cam kết giá với khách, không tự tăng số tiền VND phải trả hoặc giảm số tiền VND khách nhận chỉ vì tỷ giá thị trường thay đổi trong lúc chờ người duyệt. Nếu lệnh bị từ chối theo điều kiện đã công bố, giải phóng khoản giữ và xử lý thông báo theo thỏa thuận.

### 4.2. Mô hình B: báo giá có điều kiện, khóa giá sau phê duyệt

Theo mô hình này, giá hiển thị ban đầu là giá tham khảo hoặc giá có điều kiện. Lệnh chưa hình thành cam kết giá cuối cho tới khi đủ phê duyệt và được xác nhận theo quy trình sản phẩm.

Khi người duyệt xử lý:

1. Kiểm tra báo giá gốc còn hiệu lực theo điều kiện đã công bố hay không.
2. Nếu còn hiệu lực, tiếp tục với giá gốc.
3. Nếu hết hạn hoặc điều kiện thị trường thay đổi theo ngưỡng đã định, lấy báo giá mới.
4. Tính lại số tiền và phí.
5. Trình khách hàng xác nhận lại giá mới trước khi booking.
6. Chỉ ghi sổ khi khách chấp thuận và các điều kiện phê duyệt còn hiệu lực.

Không được tự động dùng giá mới để ghi Nợ thêm tiền hoặc giảm số tiền khách nhận mà chưa có sự chấp thuận cần thiết. Nếu khách từ chối hoặc không phản hồi trong thời hạn, hủy/đóng lệnh theo điều kiện sản phẩm và giải phóng khoản giữ.

### 4.3. Mô hình C: khóa giá theo từng giai đoạn

Một số sản phẩm có thể có giá sơ bộ lúc tạo lệnh, giá xác nhận sau kiểm tra và giá thực hiện tại thời điểm booking. Mỗi giai đoạn phải có tên gọi, thời hạn và điều kiện rõ ràng. Không gọi giá sơ bộ là tỷ giá cố định.

Ví dụ:

- Giá tham khảo: dùng để khách ước tính số tiền.
- Giá chờ duyệt: giá có điều kiện, chưa phải cam kết cuối.
- Giá chốt: khách đã chấp thuận và ngân hàng đã xác nhận đủ điều kiện.
- Giá hạch toán: giá dùng cho sổ kế toán theo chính sách, có thể khác cách trình bày giá giao dịch nhưng phải ghi nhận chênh lệch đúng quy định.

### 4.4. Không trộn các mô hình trong một giao dịch

Không được hiển thị “đã khóa tỷ giá” ở màn hình khách hàng nhưng lại xử lý theo mô hình báo giá có điều kiện ở bước phê duyệt. Hợp đồng, nội dung xác nhận, trạng thái và quy tắc hạch toán phải thống nhất.

Nếu chính sách chưa quy định rõ thời điểm khóa giá, lệnh phải được đưa vào trạng thái cần xác minh chính sách; nhân viên không tự quyết định dùng giá cũ hay mới.

## 5. Xử lý khi tỷ giá thay đổi trong lúc chờ phê duyệt

### 5.1. Ma trận quyết định

| Tình trạng tại thời điểm phê duyệt | Giá được dùng | Hành động |
|---|---|---|
| Khách đã chấp thuận giá cố định còn hiệu lực | Giá đã khóa | Phê duyệt theo số tiền và điều kiện đã chấp thuận |
| Khách chấp thuận giá cố định nhưng thời gian giữ giá hết hạn do ngân hàng xử lý chậm | Theo cam kết và điều kiện hết hạn đã công bố | Không tự đổi giá; chuyển cấp xử lý nếu ngân hàng vi phạm thời hạn |
| Khách chỉ chấp thuận giá có điều kiện, báo giá hết hạn | Giá mới sau khi khách chấp thuận lại | Báo giá lại, tính lại tiền và chờ xác nhận |
| Khách chưa chấp thuận báo giá | Giá mới tại thời điểm báo giá lại | Không tạo giao dịch chỉ từ lần xem giá cũ |
| Người duyệt thay đổi số tiền hoặc cặp tiền | Phải tạo/chỉnh sửa hợp lệ và lấy chấp thuận mới | Không sửa âm thầm lệnh gốc |
| Khách đã chấp thuận nhưng lệnh vượt hạn mức hoặc không đủ điều kiện | Không được tự thực hiện | Từ chối/giữ chờ theo căn cứ; xử lý tiền giữ |
| Kết quả booking chưa rõ do timeout | Tra cứu lệnh gốc và bút toán | Không booking/ghi Nợ lần hai |

### 5.2. Tỷ giá thay đổi vượt ngưỡng

Ngân hàng có thể đặt ngưỡng biến động để yêu cầu báo giá lại đối với các giao dịch chưa khóa giá. Ngưỡng phải xác định theo cặp tiền, sản phẩm, giá trị giao dịch và thời hạn báo giá. Ví dụ, thay đổi 0,2% có thể là ngưỡng kiểm tra lại trong một sản phẩm cụ thể; đây chỉ là ví dụ, không phải chuẩn chung.

Khi vượt ngưỡng:

- Xác định lệnh thuộc mô hình khóa giá hay giá có điều kiện.
- Nếu giá đã khóa, xử lý theo cam kết và giới hạn rủi ro được phê duyệt.
- Nếu giá chưa khóa, lấy giá mới và yêu cầu khách chấp thuận lại.
- Nếu biến động làm thay đổi cấp phê duyệt, chuyển cấp duyệt theo số tiền và rủi ro mới.
- Lưu tỷ giá cũ, tỷ giá mới, mức chênh lệch và lý do thay đổi.

### 5.3. Tỷ giá thay đổi nhưng không vượt ngưỡng

Ngưỡng biến động không được dùng để tự thay đổi giá đã chốt. Với báo giá có điều kiện, quy tắc có thể cho phép tiếp tục giá cũ nếu còn trong ngưỡng và thời hạn; phải ghi rõ cách tính. Với giá cố định, tỷ giá thị trường thay đổi ít hay nhiều không làm thay đổi giá đã cam kết.

### 5.4. Giá mới làm thay đổi số tiền nội tệ

Nếu khách mua 10.000 USD:

- Giá bán 25.100 VND/USD: khách phải trả 251.000.000 VND.
- Giá bán mới 25.300 VND/USD: khách phải trả 253.000.000 VND.
- Chênh lệch: 2.000.000 VND.

Nếu khách bán 10.000 USD cho ngân hàng:

- Giá mua 25.000 VND/USD: khách nhận 250.000.000 VND.
- Giá mua mới 24.900 VND/USD: khách nhận 249.000.000 VND.
- Chênh lệch: giảm 1.000.000 VND.

Hướng biến động có lợi hay bất lợi cho khách phụ thuộc chiều giao dịch. Phải trình bày số tiền cuối cùng, không chỉ báo một con số tỷ giá mới.

## 6. Ví dụ tình huống và cách xử lý

### 6.1. Dữ liệu chung

Khách hàng A mua 10.000 USD từ ngân hàng, thanh toán bằng VND vào tài khoản ngoại tệ USD của chính khách. Báo giá bán USD ban đầu là 25.100 VND/USD. Phí giao dịch bằng 0 trong ví dụ.

| Thuộc tính | Giá trị |
|---|---|
| Mã báo giá | FXQ-701 |
| Mã lệnh | FX-9001 |
| Khách hàng | A |
| Tài khoản VND nguồn | A-VND-01 |
| Tài khoản USD nhận | A-USD-01 |
| Số tiền mua | 10.000 USD |
| Tỷ giá bán ban đầu | 25.100 VND/USD |
| Tổng tiền VND ban đầu | 251.000.000 VND |
| Thời điểm báo giá | 10:00 |
| Hết hạn báo giá | 10:05 |
| Khách chấp thuận | 10:03 |
| Lệnh chờ phê duyệt | 10:03 |
| Tỷ giá bán mới tại 10:07 | 25.300 VND/USD |

Giả định tài khoản A-VND-01 có số dư ghi sổ 300.000.000 VND và chưa có khoản giữ nào khác. Quy tắc sản phẩm cần xác định rõ FXQ-701 là giá cố định khi khách chấp thuận hay giá có điều kiện tới lúc duyệt.

### 6.2. Nếu FXQ-701 là giá cố định khi khách chấp thuận

Khách đã chấp thuận lúc 10:03, trước khi báo giá hết hạn 10:05. Theo mô hình giá cố định, số tiền giao dịch là 251.000.000 VND. Việc tỷ giá thị trường tăng lên 25.300 lúc 10:07 không tự động làm giá của FX-9001 tăng thành 253.000.000 VND.

Trong lúc chờ duyệt, ngân hàng có thể giữ 251.000.000 VND nếu điều kiện sản phẩm cho phép. Số dư ghi sổ vẫn là 300.000.000 VND; số dư khả dụng còn 49.000.000 VND theo giả định chỉ có khoản giữ này.

Khi người có thẩm quyền duyệt:

- Kiểm tra phê duyệt áp dụng cho FX-9001 và số tiền đã khóa.
- Kiểm tra hạn mức giao dịch và nguồn USD để giao.
- Booking theo giá 25.100 và số tiền 251 triệu.
- Ghi Nợ VND và ghi Có 10.000 USD cho tài khoản nhận.
- Giải phóng khoản giữ tương ứng khi chuyển sang bút toán cuối cùng.

Nếu người duyệt từ chối theo căn cứ hợp lệ, ngân hàng giải phóng khoản giữ và thông báo trạng thái. Không tự động lấy giá mới rồi tiếp tục giao dịch.

### 6.3. Nếu FXQ-701 là giá có điều kiện tới lúc duyệt

Khách đã gửi yêu cầu ở 10:03 nhưng giá chưa được khóa. Đến 10:07, báo giá ban đầu hết hạn và giá bán mới là 25.300 VND/USD. Ngân hàng phải:

1. Giữ lệnh FX-9001 ở trạng thái chờ báo giá lại, không booking theo giá cũ.
2. Tính số tiền mới: 10.000 × 25.300 = 253.000.000 VND.
3. Trình khách số tiền mới, tỷ giá, phí và thời hạn hiệu lực.
4. Chờ khách xác nhận lại.
5. Kiểm tra số dư khả dụng và hạn mức theo số tiền mới.
6. Trình duyệt/duyệt lại nếu quy tắc yêu cầu hoặc giá trị vượt cấp phê duyệt.
7. Chỉ booking khi có xác nhận và phê duyệt còn hiệu lực.

Nếu khách không chấp thuận, hủy lệnh theo điều kiện sản phẩm và giải phóng khoản giữ 251 triệu nếu đã tạo. Nếu khách chấp thuận, số tiền cần thanh toán là 253 triệu. Số dư ghi sổ 300 triệu đủ về mặt số học; số dư khả dụng phải được tính sau khi giải phóng khoản giữ cũ và đặt khoản giữ mới đúng một lần.

Nếu tài khoản chỉ có 252 triệu khả dụng, ngân hàng không được tự ghi Nợ 253 triệu. Lệnh phải bị từ chối/chờ nạp tiền theo chính sách hoặc khách giảm số tiền và xác nhận một lệnh sửa đổi hợp lệ.

### 6.4. Khi khách không phản hồi báo giá mới

Nếu khách không xác nhận trước khi báo giá mới hết hạn, lệnh không được booking theo giá mới. Hết thời hạn phản hồi, chuyển trạng thái hết hiệu lực/hủy theo chính sách, giải phóng khoản giữ và ghi nhận lý do. Không coi im lặng là chấp thuận.

### 6.5. Khi số tiền hoặc cặp tiền thay đổi

Nếu khách đổi từ 10.000 USD sang 12.000 USD, hoặc đổi cặp USD/VND sang EUR/VND, đó là thay đổi nội dung kinh tế. Phải tạo báo giá mới, tính lại số tiền, kiểm tra hạn mức và lấy chấp thuận/phê duyệt tương ứng. Không giữ mã báo giá cũ và thay nội dung giao dịch để tránh kiểm soát.

## 7. Giữ tiền, số dư và hạn mức

### 7.1. Giữ tiền khi lệnh đang chờ duyệt

Tùy sản phẩm, ngân hàng có thể:

- Chỉ ghi nhận yêu cầu, chưa giữ tiền.
- Giữ số tiền nội tệ cần thanh toán theo báo giá đã chấp thuận.
- Giữ cả tiền nguồn và/hoặc hạn mức ngoại tệ theo điều kiện sản phẩm.

Nếu giữ tiền, phải lưu mã lệnh, mã báo giá, số tiền, đồng tiền, tài khoản, thời điểm bắt đầu và hạn giải phóng. Retry cùng mã lệnh không được tạo thêm khoản giữ.

Với ví dụ khách mua 10.000 USD ở giá 25.100, khoản giữ là 251.000.000 VND. Số dư ghi sổ vẫn 300.000.000 VND; số dư khả dụng giảm còn 49.000.000 VND. Đây là khoản giữ, chưa phải bút toán ghi Nợ cuối cùng nếu sản phẩm quy định chỉ booking sau phê duyệt.

### 7.2. Chuyển từ khoản giữ sang ghi sổ

Khi giao dịch được duyệt và booking:

- Giải phóng khoản giữ gắn với FX-9001.
- Ghi Nợ tài khoản VND đúng số tiền được chấp thuận.
- Ghi Có tài khoản USD đúng số ngoại tệ.
- Ghi nhận phí riêng nếu có.
- Cập nhật số dư và hạn mức sau giao dịch.

Không vừa giữ 251 triệu vừa tính thêm 251 triệu là hai khoản giảm khả dụng sau khi ghi Nợ. Không ghi Nợ thêm 2 triệu chỉ vì giá thị trường đã đổi nếu giá 25.100 đã được khóa.

### 7.3. Hạn mức giao dịch và quyền phê duyệt

Hạn mức có thể áp dụng theo:

- Khách hàng/cấp khách hàng.
- Sản phẩm và loại giao dịch.
- Cặp tiền và đồng tiền.
- Số tiền quy đổi VND.
- Tổng doanh số trong ngày/kỳ.
- Kênh giao dịch và cấp quyền người lập.
- Hạn mức vị thế hoặc thanh khoản ngoại tệ của ngân hàng.

Nếu báo giá mới làm giá trị quy đổi tăng qua ngưỡng phê duyệt, lệnh phải chuyển đúng cấp duyệt. Nếu lệnh đã khóa giá, kiểm tra thẩm quyền theo số tiền đã cam kết; việc giá thị trường thay đổi không tự thay đổi giá trị khách phải trả. Bộ phận quản trị rủi ro vẫn có thể đánh giá lại vị thế và nhu cầu phòng ngừa rủi ro theo chính sách nội bộ.

### 7.4. Hạn mức ngoại tệ và nguồn cung

Phê duyệt giá không đồng nghĩa ngân hàng có đủ nguồn ngoại tệ để thanh toán. Trước booking cần kiểm tra:

- Nguồn USD tiền mặt hoặc số dư tài khoản ngoại tệ có thể giao.
- Hạn mức bán ngoại tệ cho khách hàng theo sản phẩm/quy định.
- Hạn mức đối tác, ngân hàng đại lý hoặc nostro.
- Nhu cầu thanh khoản và vị thế ngoại tệ.
- Ngày giá trị và khả năng thanh toán đúng hạn.

Nếu nguồn USD không đủ, xử lý theo điều khoản giao dịch và quyền phê duyệt. Không tự thay đồng tiền, giảm số tiền ngoại tệ hoặc kéo dài ngày giá trị mà chưa có thỏa thuận.

## 8. Quyền phê duyệt và trách nhiệm khi giá biến động

### 8.1. Phân biệt duyệt giao dịch và duyệt ngoại lệ giá

Người duyệt có thể thực hiện một hoặc nhiều quyền khác nhau:

- Duyệt quyền giao dịch của khách hàng.
- Duyệt số tiền vượt hạn mức thông thường.
- Duyệt tỷ giá ngoài bảng giá chuẩn hoặc spread đặc biệt.
- Duyệt giao dịch với khách hàng/doanh nghiệp thuộc nhóm rủi ro.
- Duyệt thay đổi ngày giá trị, phí hoặc điều kiện thanh toán.

Phải ghi rõ loại phê duyệt. Một người có quyền duyệt hạn mức không mặc nhiên có quyền sửa tỷ giá khách hàng đã chấp thuận. Nếu cần thay đổi giá, phải có báo giá mới và chấp thuận của khách theo quy tắc.

### 8.2. Ma trận trách nhiệm

| Vai trò | Trách nhiệm nghiệp vụ |
|---|---|
| Khách hàng/người đại diện | Chấp thuận cặp tiền, chiều mua/bán, số tiền, tỷ giá, phí và ngày giá trị |
| Giao dịch viên/người lập lệnh | Lập đúng dữ liệu, gắn báo giá và xác minh thông tin |
| Người kiểm soát | Kiểm tra hồ sơ, số dư, hạn mức, thẩm quyền và điều kiện giá |
| Người duyệt | Chấp thuận/từ chối theo hạn mức quyền được giao; không tự đổi điều kiện khách hàng |
| Bộ phận kinh doanh ngoại tệ | Quản lý giá chào, spread và rủi ro giá theo chính sách |
| Bộ phận thanh toán/kế toán | Booking, ghi sổ, thanh toán và đối soát |
| Quản trị rủi ro/tuân thủ | Xử lý cảnh báo, giới hạn vị thế và các căn cứ hạn chế giao dịch |

### 8.3. Phê duyệt quá thời hạn

Nếu lệnh chờ duyệt lâu hơn thời hạn quy định:

- Với giá đã khóa, áp dụng điều kiện cam kết và trách nhiệm khi ngân hàng chậm xử lý.
- Với giá có điều kiện, yêu cầu báo giá lại và khách chấp thuận.
- Nếu thiếu người duyệt hoặc quá SLA nội bộ, chuyển cấp quản lý; không tự hạ cấp phê duyệt.
- Nếu báo giá hết hạn trước khi khách chấp thuận, không dùng giá cũ.

## 9. Bút toán và tác động số dư

### 9.1. Khi mới tiếp nhận và giữ tiền

Trong mô hình chỉ giữ tiền trước phê duyệt, số dư ghi sổ của khách chưa thay đổi. Ngân hàng ghi nhận khoản giữ/ghi nhớ theo cơ chế sản phẩm:

| Chỉ tiêu | Trước giữ | Sau giữ 251.000.000 VND |
|---|---:|---:|
| Số dư ghi sổ A-VND-01 | 300.000.000 | 300.000.000 |
| Khoản giữ cho FX-9001 | 0 | 251.000.000 |
| Số dư khả dụng | 300.000.000 | 49.000.000 |
| Số dư tài khoản USD | 0 USD | 0 USD |

Khoản giữ không phải là doanh thu, không phải tiền đã chuyển đổi và không làm tăng số dư USD.

### 9.2. Khi duyệt và booking theo giá 25.100

Ví dụ bút toán giản lược trên sổ khách hàng, quy đổi theo giá giao dịch:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi VND của khách A | 251.000.000 VND | |
| Tiền gửi USD của khách A | | 10.000 USD (giá trị quy đổi 251.000.000 VND) |

Số dư VND của A giảm 251 triệu; số dư USD tăng 10.000 USD. Bút toán đối ứng ngoại tệ, vị thế kinh doanh, nostro và chênh lệch tỷ giá được hạch toán riêng theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 9.3. Nếu báo giá có điều kiện và khách chấp thuận giá mới 25.300

Nếu khách chấp thuận lại mức 25.300:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi VND của khách A | 253.000.000 VND | |
| Tiền gửi USD của khách A | | 10.000 USD (giá trị quy đổi 253.000.000 VND) |

Khoản giữ cũ 251 triệu phải được giải phóng và khoản giữ mới 253 triệu được tạo đúng một lần trước booking nếu chính sách yêu cầu. Không ghi sổ cả 251 triệu lẫn 253 triệu cho cùng một lệnh.

### 9.4. Từ chối hoặc khách không chấp thuận giá mới

Nếu chưa có bút toán cuối, ngân hàng giải phóng khoản giữ 251 triệu và đóng lệnh theo trạng thái từ chối/hết hạn/hủy. Số dư ghi sổ vẫn là 300 triệu; số dư khả dụng trở lại 300 triệu theo giả định không có giao dịch khác.

Nếu giao dịch đã booking và ghi sổ thành công, không xử lý như lệnh chưa thực hiện. Việc hủy/đảo phải có căn cứ, bút toán ngược và tham chiếu giao dịch gốc.

### 9.5. Phí và chênh lệch tỷ giá

Nếu có phí, hạch toán riêng theo đồng tiền thu và bên chịu phí. Nếu ngân hàng phải ghi nhận chênh lệch giữa giá khách hàng, tỷ giá ghi sổ và giá phòng ngừa rủi ro, khoản chênh lệch thuộc kết quả kinh doanh ngoại tệ theo chính sách; không tự động thu thêm từ khách sau khi giá đã chốt.

## 10. Giao dịch chưa rõ kết quả và retry

### 10.1. Timeout khi đang chờ phê duyệt

Nếu kênh bị timeout khi lệnh FX-9001 đang chờ duyệt, ngân hàng phải tra cứu mã lệnh gốc và trả trạng thái hiện tại. Retry cùng mã không được tạo báo giá mới, khoản giữ mới hoặc lần phê duyệt mới ngoài quy tắc. Nếu khách muốn giao dịch khác, phải tạo mã lệnh mới và chấp thuận riêng.

### 10.2. Timeout sau khi người duyệt bấm chấp thuận

Nếu người duyệt đã chấp thuận nhưng phản hồi về màn hình bị mất:

- Tra cứu trạng thái phê duyệt của FX-9001.
- Kiểm tra đã booking hay chưa.
- Kiểm tra bút toán VND/USD và mã giao dịch ngoại tệ.
- Nếu đã booking, trả trạng thái gốc; không booking lần hai.
- Nếu chưa booking và phê duyệt còn hiệu lực, tiếp tục lệnh gốc theo quy trình.

Không tạo giao dịch thứ hai chỉ vì người duyệt không nhìn thấy thông báo hoàn tất.

### 10.3. Giá thay đổi trong lúc tra cứu

Khi truy vấn lại lệnh đã chấp thuận, phải trả tỷ giá gắn với lệnh gốc và trạng thái khóa giá. Không trả giá thị trường hiện tại như thể đó là giá giao dịch cũ. Nếu lệnh chưa khóa giá, phải nói rõ cần báo giá lại và chờ khách xác nhận.

### 10.4. Hai lệnh độc lập

Khách tạo FX-9001 và FX-9002 với cùng cặp tiền, cùng số tiền và cùng tài khoản nguồn nhưng hai lần xác nhận riêng là hai giao dịch độc lập. Mỗi lệnh có báo giá, kiểm tra số dư, khoản giữ, phê duyệt và bút toán riêng. Không gộp hai lệnh vì nội dung giống nhau.

## 11. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý | Tác động tài chính |
|---|---|---|
| Báo giá hết hạn trước khi khách chấp thuận | Lấy báo giá mới; khách xác nhận lại | Chưa ghi sổ theo giá cũ |
| Báo giá cố định đã được khách chấp thuận, chờ duyệt | Duyệt theo điều kiện đã khóa nếu đủ điều kiện | Không tự tăng/giảm số tiền theo thị trường |
| Báo giá có điều kiện hết hạn khi chờ duyệt | Báo giá lại, khách chấp thuận mới | Giải phóng khoản giữ cũ và giữ theo giá mới nếu được xác nhận |
| Tỷ giá mới làm tăng số tiền phải trả | Thông báo số tiền mới và xin xác nhận | Không ghi Nợ phần chênh lệch khi chưa được chấp thuận |
| Tỷ giá mới làm giảm số tiền khách nhận | Thông báo số tiền mới và xin xác nhận | Không giảm số tiền đã cam kết |
| Giá mới vượt ngưỡng phê duyệt | Chuyển cấp duyệt theo ma trận | Không tự hạ cấp hoặc bỏ qua phê duyệt |
| Số dư khả dụng không đủ theo giá mới | Từ chối/chờ nạp tiền/điều chỉnh số tiền có xác nhận | Không ghi Nợ vượt số dư/quyền |
| Người duyệt từ chối | Ghi lý do, giải phóng khoản giữ theo quy tắc | Không tạo bút toán chuyển đổi |
| Người duyệt sửa số tiền/cặp tiền | Yêu cầu báo giá và chấp thuận lại | Không ghi đè lệnh cũ |
| Khách không phản hồi báo giá mới | Hết hạn/hủy theo chính sách | Giải phóng khoản giữ |
| Nguồn USD không đủ | Chuyển xử lý nguồn hoặc từ chối theo hợp đồng | Không giao thiếu hoặc tự đổi đồng tiền |
| Booking timeout, chưa rõ đã ghi sổ | Tra cứu mã gốc, sổ VND/USD và trạng thái booking | Không ghi Nợ/ghi Có lần hai |
| Retry cùng mã lệnh | Trả trạng thái lệnh gốc | Không tạo khoản giữ/phê duyệt/bút toán mới |
| Hai mã lệnh mới giống dữ liệu | Xử lý độc lập nếu khách xác nhận riêng | Mỗi lệnh có tác động tài chính riêng |
| Lỗi nguồn giá hoặc giá bất thường | Dừng chào/đưa kiểm tra; dùng nguồn giá được duyệt | Không tự thay giá giao dịch đã chốt |
| Ngày giá trị thay đổi | Xác nhận điều kiện, giá và phí theo ngày mới | Có thể phát sinh chi phí/điều chỉnh phải được duyệt |

## 12. Tải cao, độ trễ và kiểm soát tỷ giá

Trong thời điểm thị trường biến động mạnh, nhiều báo giá có thể hết hạn trước khi người duyệt xử lý. Ngân hàng cần đo riêng:

- Độ trễ lấy giá và tạo báo giá.
- Thời gian khách xem và chấp thuận.
- Thời gian từ tiếp nhận lệnh đến bắt đầu phê duyệt.
- Thời gian chờ phê duyệt theo cấp.
- Số lệnh có báo giá hết hạn khi đang chờ.
- Tỷ lệ khách chấp thuận lại và tỷ lệ hủy sau báo giá mới.
- Thời gian booking và xác nhận ghi sổ.
- Số giao dịch chưa rõ kết quả và giá trị VND/ngoại tệ liên quan.

Có thể đặt mục tiêu tham chiếu p95 dưới 1 giây cho truy vấn báo giá nội bộ, p95 dưới 2 giây cho xác nhận trạng thái lệnh và cảnh báo lệnh gần hết hạn trước thời điểm hết hiệu lực. Đây là giả định xây dựng SLA, không phải chuẩn chung. Thời gian phê duyệt và thời gian settlement cần SLA riêng.

Khi tải cao:

- Không dùng một tỷ giá cũ cho nhiều lệnh mới sau khi báo giá hết hạn.
- Không làm mới giá ngầm trên giao dịch đã khóa.
- Không để hai lần retry tạo hai khoản giữ hoặc hai bút toán chuyển đổi.
- Không gộp hai lệnh khách hàng xác nhận độc lập.
- Khóa số tiền và tỷ giá theo cùng một mã báo giá để tránh lấy tỷ giá của lệnh này với số tiền của lệnh khác.
- Kiểm tra số dư và hạn mức đồng thời theo thứ tự nhất quán để không chi vượt.
- Đưa lệnh quá hạn vào hàng đợi xử lý; không tự động booking bằng giá hiện tại.
- Nếu kết quả booking chưa rõ, đối soát sổ VND, sổ ngoại tệ và vị thế/settlement trước khi thử lại.

## 13. Đối soát cuối ngày

### 13.1. Đối soát báo giá và lệnh

Với mỗi mã lệnh, đối chiếu:

- Mã báo giá, cặp tiền, chiều mua/bán và nguồn giá.
- Tỷ giá đã hiển thị, thời điểm tạo và hết hạn.
- Thời điểm khách chấp thuận và bằng chứng xác nhận.
- Điều kiện khóa giá của sản phẩm.
- Số tiền hai đồng tiền và phí.
- Người lập, người duyệt, cấp duyệt và thời điểm phê duyệt.
- Giá được booking và ngày giá trị.
- Trạng thái hủy/hết hạn hoặc lý do từ chối.

Nếu tỷ giá booking khác tỷ giá khách đã chấp thuận, phải có căn cứ thuộc mô hình giá có điều kiện và bằng chứng khách đã chấp thuận giá mới.

### 13.2. Đối soát số dư và bút toán

Đối chiếu số dư đầu/cuối, khoản giữ, bút toán ghi Nợ VND, ghi Có ngoại tệ, phí và các bút toán điều chỉnh. Một lệnh chỉ được ghi sổ một lần. Khi chuyển từ khoản giữ sang ghi sổ, khoản giữ phải được giải phóng hoặc chuyển trạng thái theo đúng quy tắc để số dư khả dụng không bị giảm hai lần.

### 13.3. Đối soát nguồn ngoại tệ và settlement

Đối chiếu:

- Số ngoại tệ ngân hàng phải giao khách.
- Nguồn ngoại tệ tại quỹ/nostro hoặc đối tác.
- Số ngoại tệ đã giao/ghi Có.
- Các khoản thanh toán đến hạn theo ngày giá trị.
- Vị thế ngoại tệ và chênh lệch theo tỷ giá ghi sổ.
- Giao dịch hủy, đảo hoặc chưa rõ kết quả.

Không dùng tỷ giá hiện tại để thay đổi hồi tố số tiền đã quyết toán. Chênh lệch đánh giá lại và chênh lệch giao dịch phải được phân loại riêng.

### 13.4. Xử lý sai lệch

- Có hai bút toán ghi Nợ cùng mã FX: xác định bút toán trùng, kiểm tra tài khoản USD đã ghi Có chưa và điều chỉnh có phê duyệt.
- Có một bút toán VND nhưng hai lần ghi Có USD: khóa xử lý tự động, tra soát nguồn và thu hồi theo căn cứ; không ghi Nợ lại khách hàng theo suy đoán.
- Tỷ giá booking khác tỷ giá đã chấp thuận: kiểm tra báo giá, điều kiện khóa giá và bằng chứng khách chấp thuận lại.
- Số tiền VND bị ghi theo tỷ giá mới nhưng khách chưa chấp thuận: chuyển ngoại lệ, không coi giao dịch đã được khách xác nhận hợp lệ.
- Khoản giữ không được giải phóng sau khi hủy: đối chiếu mã giữ và giải phóng theo thẩm quyền.
- Báo cáo treasury dùng giá nội bộ khác giá khách hàng: đối chiếu đúng mục đích từng tỷ giá, không tự điều chỉnh giá khách.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra ngân hàng áp dụng đúng giá, đúng thời điểm, đúng quyền phê duyệt và không làm sai lệch số dư. Thời hạn báo giá, ngưỡng biến động, hạn mức và điều kiện ràng buộc phải được cấu hình theo sản phẩm và thỏa thuận đã phê duyệt.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FX-01 | Tạo báo giá mua/bán ngoại tệ | Lưu mã báo giá, cặp tiền, chiều giá, nguồn giá và thời hạn |
| FX-02 | Khách mua USD từ ngân hàng | Áp dụng tỷ giá bán USD đúng chiều |
| FX-03 | Khách bán USD cho ngân hàng | Áp dụng tỷ giá mua USD đúng chiều |
| FX-04 | Báo giá hết hạn trước khi khách chấp thuận | Không chấp nhận giá cũ; yêu cầu báo giá mới |
| FX-05 | Khách chấp thuận trước khi báo giá cố định hết hạn | Lưu thời điểm và giá được khóa theo điều kiện sản phẩm |
| FX-06 | Giá cố định đã chấp thuận, tỷ giá thị trường thay đổi khi chờ duyệt | Không tự đổi số tiền khách đã chấp thuận |
| FX-07 | Giá có điều kiện hết hạn khi chờ duyệt | Tính giá mới và yêu cầu khách xác nhận lại |
| FX-08 | Khách không chấp thuận giá mới | Không booking; hủy/hết hạn và giải phóng khoản giữ |
| FX-09 | Khách chấp thuận giá mới | Lưu báo giá mới, số tiền mới và bằng chứng xác nhận |
| FX-10 | Cùng mã lệnh retry trong khi chờ duyệt | Trả trạng thái gốc; không tạo lệnh/giữ tiền mới |
| FX-11 | Hai mã lệnh riêng cùng cặp tiền/số tiền | Xử lý độc lập theo hai lần xác nhận |
| FX-12 | Người duyệt sửa cặp tiền hoặc số tiền | Yêu cầu báo giá và chấp thuận mới; không sửa âm thầm |
| AMT-01 | Mua 10.000 USD ở 25.100 VND/USD | Tính số tiền phải trả là 251.000.000 VND |
| AMT-02 | Mua 10.000 USD ở giá mới 25.300 | Tính số tiền mới là 253.000.000 VND |
| AMT-03 | Khách bán 10.000 USD ở 25.000 | Tính số tiền nhận là 250.000.000 VND trước phí |
| AMT-04 | Giá mua giảm còn 24.900 | Tính số tiền nhận mới là 249.000.000 VND; yêu cầu xác nhận nếu giá chưa khóa |
| AMT-05 | Phí thu riêng | Hiển thị và hạch toán phí riêng, không cộng/trừ hai lần |
| HOLD-01 | Lệnh chờ duyệt được giữ 251 triệu VND | Số dư ghi sổ không đổi; số dư khả dụng giảm 251 triệu |
| HOLD-02 | Retry cùng mã lệnh | Không tạo khoản giữ thứ hai |
| HOLD-03 | Giá có điều kiện được khách chấp thuận lại ở 253 triệu | Giải phóng khoản giữ cũ và tạo khoản giữ mới đúng một lần |
| HOLD-04 | Khách từ chối giá mới | Giải phóng khoản giữ theo chính sách; không ghi sổ chuyển đổi |
| HOLD-05 | Chuyển khoản giữ sang booking | Không tính trừ khoản giữ hai lần trong số dư khả dụng |
| HOLD-06 | Số dư khả dụng thấp hơn số tiền giá mới | Không ghi Nợ vượt số dư; xử lý theo quy tắc |
| AUTH-01 | Lệnh vượt ngưỡng phê duyệt | Chuyển đúng cấp duyệt |
| AUTH-02 | Giá mới làm giá trị quy đổi vượt ngưỡng | Đánh giá lại cấp duyệt và yêu cầu khách xác nhận giá mới |
| AUTH-03 | Người duyệt có quyền hạn mức nhưng không có quyền đổi giá | Không cho phép tự sửa giá khách hàng |
| AUTH-04 | Người duyệt từ chối lệnh | Lưu lý do, cập nhật trạng thái và giải phóng khoản giữ |
| AUTH-05 | Lệnh quá thời hạn xử lý | Chuyển cấp/đóng theo điều kiện giá; không tự hạ cấp duyệt |
| LED-01 | Booking giao dịch mua ngoại tệ | Ghi Nợ VND và ghi Có ngoại tệ đúng số tiền/tỷ giá đã chấp thuận |
| LED-02 | Lệnh bị hủy trước booking | Không có bút toán chuyển đổi; khoản giữ được giải phóng |
| LED-03 | Booking timeout | Tra cứu mã gốc và bút toán trước khi thử lại |
| LED-04 | Retry sau booking thành công | Không ghi Nợ VND/ghi Có ngoại tệ lần hai |
| SET-01 | Booking có ngày giá trị tương lai | Theo dõi nghĩa vụ thanh toán và nguồn ngoại tệ đến ngày giá trị |
| SET-02 | Nguồn ngoại tệ không đủ | Không tự đổi đồng tiền/số tiền; chuyển xử lý ngoại lệ |
| REC-01 | Tỷ giá booking khác tỷ giá đã chấp thuận | Phát hiện sai lệch và yêu cầu bằng chứng báo giá mới/khách chấp thuận |
| REC-02 | Treasury dùng tỷ giá nội bộ khác giá khách | Đối chiếu đúng mục đích; không ghi đè giá khách |
| REC-03 | Khoản giữ chưa được giải phóng sau hủy | Phát hiện và xử lý theo mã giữ |
| REC-04 | Số dư VND/USD không khớp giao dịch | Tra soát bút toán và settlement theo mã FX |
| PERF-01 | Nhiều retry cùng mã khi tải cao | Chỉ một khoản giữ, một phê duyệt có hiệu lực và một lần booking |
| PERF-02 | Nhiều lệnh mới cùng tài khoản | Kiểm tra số dư/hạn mức chính xác, không gộp các chỉ thị riêng |
| PERF-03 | Báo giá hết hạn trong hàng đợi duyệt | Áp dụng mô hình khóa giá đã công bố; không tự dùng giá cũ/mới |
| PERF-04 | Tỷ giá biến động mạnh | Cảnh báo theo ngưỡng, giữ nguyên giao dịch đã khóa và báo giá lại giao dịch chưa khóa |
| PERF-05 | Trạng thái booking chưa rõ | Đưa vào đối soát, không tạo bút toán lần hai |

## 15. Những điểm cần nhớ

- Tỷ giá mua/bán phải được xác định theo chiều giao dịch của khách hàng.
- Báo giá có thời hạn không đồng nghĩa mọi báo giá đều được khóa khi khách xem.
- Thời điểm khóa tỷ giá phải được quy định rõ: khi khách chấp thuận hay sau phê duyệt/booking.
- Nếu giá đã khóa, biến động thị trường trong lúc chờ duyệt không tự thay đổi nghĩa vụ khách hàng.
- Nếu giá có điều kiện hết hạn, phải báo giá lại và xin khách chấp thuận số tiền mới trước khi booking.
- Phê duyệt hạn mức, phê duyệt ngoại lệ giá và xác nhận của khách là các quyền riêng.
- Khoản giữ làm giảm số dư khả dụng; chỉ booking mới làm phát sinh bút toán cuối theo mô hình sản phẩm.
- Thay tỷ giá có thể làm thay đổi số tiền nội tệ, phí, cấp phê duyệt và nhu cầu thanh khoản ngoại tệ.
- Retry cùng mã lệnh không tạo khoản giữ hay bút toán mới; hai lệnh được khách xác nhận riêng là hai giao dịch độc lập.
- Khi tải cao hoặc timeout, tra cứu báo giá, lệnh, khoản giữ, sổ VND/USD và settlement trước khi thực hiện lại.
