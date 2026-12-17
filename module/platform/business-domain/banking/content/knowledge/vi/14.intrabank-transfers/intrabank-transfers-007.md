# Chuyển khác đồng tiền trong nội bộ ngân hàng

Chuyển tiền khác đồng tiền trong nội bộ ngân hàng là giao dịch chuyển giá trị từ tài khoản nguồn sang tài khoản thụ hưởng cùng thuộc hệ thống ngân hàng, trong đó đồng tiền của hai tài khoản khác nhau. Ngân hàng phải vừa thực hiện chuyển tiền giữa hai quan hệ tài khoản, vừa quy đổi ngoại tệ theo tỷ giá và điều kiện đã được chấp thuận.

Ví dụ khách hàng A chuyển từ tài khoản USD của mình sang tài khoản VND của khách hàng B tại cùng ngân hàng. Tài khoản A bị ghi Nợ bằng USD; tài khoản B được ghi Có bằng VND theo tỷ giá áp dụng. Hai tài khoản thuộc cùng ngân hàng nên không nhất thiết có một khoản thanh toán liên ngân hàng ra ngoài, nhưng ngân hàng vẫn phải ghi nhận đúng nghĩa vụ tiền gửi theo từng đồng tiền, vị thế ngoại tệ, doanh thu chênh lệch tỷ giá nếu có, phí và các khoản thuế liên quan.

Giao dịch này không phải là phép đổi số đơn thuần. Kết quả phụ thuộc vào chiều quy đổi, tỷ giá mua/bán, thời điểm khóa tỷ giá, số tiền khách hàng yêu cầu chuyển, bên chịu phí, quy tắc làm tròn, hạn mức ngoại hối, quyền phê duyệt và trạng thái của cả hai tài khoản.

Khi phân tích nghiệp vụ, cần phân biệt:

- **Số tiền nguồn:** số tiền khách hàng chỉ thị chuyển đi, được xác định bằng đồng tiền tài khoản nguồn.
- **Tỷ giá áp dụng:** tỷ giá ngân hàng chấp nhận cho giao dịch, có cặp tiền, chiều mua/bán, nguồn tỷ giá, thời điểm hiệu lực và thời hạn báo giá.
- **Số tiền quy đổi:** giá trị được tính theo tỷ giá trước khi áp dụng phí hoặc khoản khấu trừ theo thỏa thuận.
- **Phí và thuế:** khoản thu riêng cho dịch vụ, không tự động đồng nhất với chênh lệch mua/bán ngoại tệ.
- **Số tiền ghi Có:** số tiền thực tế được ghi vào tài khoản thụ hưởng bằng đồng tiền đích.
- **Số tiền ghi Nợ:** tổng số tiền thực tế bị trừ khỏi tài khoản nguồn hoặc các tài khoản thu phí đã đăng ký.

## 1. Phạm vi và điều kiện của chuyển tiền khác đồng tiền

Một giao dịch chỉ thuộc loại chuyển tiền khác đồng tiền nội bộ khi tài khoản nguồn và tài khoản thụ hưởng cùng nằm trong phạm vi ngân hàng xử lý, nhưng đồng tiền ghi sổ của hai tài khoản khác nhau. Cần xác định rõ ngân hàng có cung cấp cặp tiền và chiều quy đổi đó cho loại khách hàng, sản phẩm và kênh tương ứng hay không.

Trước khi nhận lệnh, ngân hàng cần xác định:

1. Tài khoản nguồn, chủ tài khoản, đồng tiền và trạng thái được phép ghi Nợ.
2. Tài khoản thụ hưởng, chủ tài khoản, đồng tiền và trạng thái được phép ghi Có.
3. Người gửi có quyền chuyển tiền và quyền thực hiện giao dịch ngoại tệ theo hồ sơ, hạn mức và kênh không.
4. Cặp tiền, chiều quy đổi, loại tỷ giá và nguồn báo giá có được ngân hàng cung cấp không.
5. Mục đích giao dịch, thông tin người thụ hưởng và chứng từ bổ sung có bắt buộc theo quy định/sản phẩm không.
6. Số tiền nguồn, phí, thuế nếu có và tổng nghĩa vụ có nằm trong số dư khả dụng/hạn mức không.
7. Tỷ giá đã được khách hàng chấp thuận và còn hiệu lực tại thời điểm xác nhận lệnh không.

Nếu hai tài khoản cùng đồng tiền, đây là chuyển tiền nội bộ cùng đồng tiền, không phát sinh quy đổi. Nếu tài khoản đích ở ngân hàng khác, giao dịch có thể thuộc luồng chuyển tiền liên ngân hàng có yếu tố ngoại tệ; không áp dụng máy móc quy trình chuyển nội bộ chỉ vì ngân hàng có thực hiện bước quy đổi.

## 2. Xác định chiều mua/bán và cách đọc tỷ giá

Tỷ giá luôn phải đi kèm quy ước cặp tiền. Ví dụ tỷ giá VND/USD = 25.000 có nghĩa 1 USD tương đương 25.000 VND. Nếu không nêu đồng tiền yết giá và đồng tiền định giá, con số 25.000 có thể bị hiểu ngược.

Khi khách hàng chuyển từ tài khoản USD sang tài khoản VND, khách hàng giao USD cho ngân hàng và nhận giá trị VND. Xét theo góc nhìn ngân hàng, ngân hàng **mua USD** từ khách hàng; tỷ giá mua USD được áp dụng theo quy tắc sản phẩm.

Khi khách hàng chuyển từ tài khoản VND sang tài khoản USD, khách hàng dùng VND để nhận USD. Xét theo góc nhìn ngân hàng, ngân hàng **bán USD** cho khách hàng; tỷ giá bán USD được áp dụng theo quy tắc sản phẩm.

| Chiều chuyển | Góc nhìn khách hàng | Góc nhìn ngân hàng | Tỷ giá thường dùng |
|---|---|---|---|
| USD → VND | Bán USD, nhận VND | Ngân hàng mua USD | Tỷ giá mua USD/VND (bid) |
| VND → USD | Mua USD bằng VND | Ngân hàng bán USD | Tỷ giá bán USD/VND (ask) |
| EUR → VND | Bán EUR, nhận VND | Ngân hàng mua EUR | Tỷ giá mua EUR/VND |
| VND → EUR | Mua EUR bằng VND | Ngân hàng bán EUR | Tỷ giá bán EUR/VND |

Tỷ giá mua và bán thường khác nhau để phản ánh biên độ kinh doanh và chi phí/rủi ro của ngân hàng. Không lấy tỷ giá giữa (mid-rate), tỷ giá mua và tỷ giá bán thay thế lẫn nhau nếu biểu giá hoặc hợp đồng không cho phép.

### 2.1. Công thức quy đổi

Để tránh nhầm chiều, trước hết xác định tỷ giá báo theo số đơn vị tiền đích nhận được cho một đơn vị tiền nguồn:

`Số tiền quy đổi = Số tiền nguồn × Tỷ giá (đơn vị tiền đích / 1 đơn vị tiền nguồn)`

Nếu tỷ giá được báo theo chiều ngược lại, phải chia thay vì nhân. Công thức tổng quát phải được cấu hình rõ theo cặp tiền và chiều giao dịch; không tự đảo cặp tiền mà không đảo phép tính.

Ví dụ minh họa:

- A chuyển 1.000 USD từ tài khoản USD sang tài khoản VND của B.
- Tỷ giá mua USD của ngân hàng được giả định là 24.900 VND/USD.
- Số tiền quy đổi trước phí là `1.000 × 24.900 = 24.900.000 VND`.
- Nếu B nhận toàn bộ giá trị quy đổi và A chịu phí riêng, tài khoản B được ghi Có 24.900.000 VND; phí được thu theo thỏa thuận.

Nếu A chuyển 25.000.000 VND sang tài khoản USD của B và tỷ giá bán giả định là 25.100 VND/USD, số USD quy đổi trước phí là `25.000.000 / 25.100 = 996,015936... USD`. Số tiền ghi Có cuối cùng phải tuân theo quy tắc làm tròn của đồng tiền đích và sản phẩm; ví dụ nếu làm tròn đến 2 chữ số thập phân thì B nhận 996,02 USD. Tỷ giá trong ví dụ chỉ để minh họa, không phải báo giá thực tế.

### 2.2. Nguồn tỷ giá và thời điểm áp dụng

Ngân hàng cần quy định rõ nguồn tỷ giá: bảng tỷ giá công bố, tỷ giá theo phân khúc khách hàng, báo giá trực tiếp của bộ phận kinh doanh ngoại hối, tỷ giá thỏa thuận hoặc nguồn khác được phê duyệt. Mỗi báo giá cần lưu:

- Mã cặp tiền và chiều mua/bán.
- Tỷ giá, đơn vị yết giá và số chữ số thập phân.
- Nguồn báo giá, phiên bản bảng giá và người/đơn vị có thẩm quyền.
- Thời điểm bắt đầu/kết thúc hiệu lực và thời điểm ngân hàng nhận lệnh.
- Kênh giao dịch, phân khúc khách hàng và điều kiện áp dụng.
- Trạng thái báo giá: còn hiệu lực, hết hạn, bị thay thế hoặc bị thu hồi.

Nếu khách hàng chấp thuận báo giá trong thời hạn, tỷ giá phải được gắn với đúng lệnh. Nếu báo giá hết hạn trước khi khách hàng xác nhận, ngân hàng phải lấy báo giá mới và yêu cầu khách hàng chấp thuận lại khi số tiền nhận thay đổi. Không dùng tỷ giá mới để âm thầm thay thế tỷ giá đã được khách hàng chấp thuận.

## 3. Xác định số tiền nguồn, số tiền đích và bên chịu phí

Ngay khi tiếp nhận lệnh, phải xác định khách hàng đang chỉ định số tiền nguồn hay số tiền đích. Hai cách chỉ thị có kết quả khác nhau:

| Cách chỉ thị | Ý nghĩa | Quy tắc kiểm tra |
|---|---|---|
| Chuyển một số tiền nguồn cố định | Khách hàng muốn ghi Nợ đúng một số tiền bằng đồng tiền nguồn. | Số tiền đích được tính theo tỷ giá; phí có thể cộng vào tổng ghi Nợ hoặc thu riêng. |
| Nhận một số tiền đích cố định | Khách hàng muốn người thụ hưởng nhận đúng số tiền bằng đồng tiền đích. | Tính ngược số tiền nguồn theo tỷ giá; sau đó cộng phí/thuế nếu khách hàng chịu. |
| Chuyển toàn bộ số dư khả dụng | Khách hàng muốn sử dụng toàn bộ số dư có thể chi. | Phải tính phí và thuế trước để xác định số tiền thực sự có thể quy đổi; không làm số dư âm ngoài hạn mức. |

Ví dụ khách hàng có 1.000 USD và muốn chuyển toàn bộ số dư sang VND. Nếu phí là 2 USD thu riêng từ tài khoản nguồn, số tiền có thể quy đổi chỉ là 998 USD nếu khách hàng muốn giữ đủ tiền để trả phí. Nếu hợp đồng cho phép thu phí từ tài khoản khác, có thể quy đổi đủ 1.000 USD và thu phí ở tài khoản khác. Không được mặc định chuyển hết 1.000 USD rồi tiếp tục ghi Nợ thêm 2 USD khi tài khoản không đủ tiền.

### 3.1. Bên chịu phí

Phí có thể do người chuyển chịu, người nhận chịu, hai bên chia sẻ hoặc được thu từ tài khoản khác. Hệ thống phải xác định rõ bên chịu phí trước khi tính số tiền đích:

- **Người chuyển chịu phí riêng:** số tiền nguồn quy đổi theo tỷ giá; phí/thuế được cộng vào tổng ghi Nợ nguồn hoặc thu từ tài khoản phí đã đăng ký.
- **Người nhận chịu phí:** phí được khấu trừ từ số tiền đích theo thỏa thuận; tài khoản thụ hưởng nhận số tiền ròng.
- **Phí chia sẻ:** phần phí của từng bên được xác định riêng, không trừ trùng toàn bộ phí ở cả hai phía.
- **Phí thu từ tài khoản khác:** cần kiểm tra quyền, trạng thái và số dư của tài khoản thu phí; không tự chuyển sang tài khoản nguồn/đích khác nếu chưa được chấp thuận.

Phí chuyển đổi ngoại tệ hoặc biên độ tỷ giá không nhất thiết là một dòng phí dịch vụ. Ngân hàng phải phân biệt doanh thu từ chênh lệch tỷ giá với phí được công bố riêng; cách ghi nhận, thuế và chứng từ phụ thuộc bản chất từng khoản.

### 3.2. Phí và thuế

Nếu có phí dịch vụ, cần xác định mã phí, cơ sở tính, mức tối thiểu/tối đa, đồng tiền thu, bên chịu phí và phiên bản biểu phí. Thuế trên phí phụ thuộc bản chất dịch vụ và quy định có hiệu lực; không áp dụng một mức thuế chung cho mọi giao dịch ngoại tệ hoặc mọi phí ngân hàng.

Nếu phí tính bằng đồng tiền nguồn, tổng ghi Nợ nguồn có thể là số tiền quy đổi + phí + thuế. Nếu phí tính bằng đồng tiền đích, cần quy đổi hoặc khấu trừ theo quy tắc đã công bố. Nếu thuế được tính trên phí, phải tách phí trước thuế, thuế và tổng phí phải thu trên chứng từ phù hợp.

## 4. Kiểm tra điều kiện tài khoản, khách hàng và giao dịch

Chuyển khác đồng tiền tác động đến hai tài khoản và có thể chịu điều kiện ngoại hối bổ sung. Trước khi khóa tỷ giá và ghi sổ, ngân hàng kiểm tra:

| Nhóm kiểm tra | Điều kiện nghiệp vụ |
|---|---|
| Tài khoản nguồn | Đang hoạt động, đúng đồng tiền, được phép ghi Nợ, không bị hạn chế vượt phạm vi giao dịch. |
| Tài khoản thụ hưởng | Tồn tại, đúng đồng tiền đích, được phép ghi Có và thuộc đúng chủ thể. |
| Chủ thể gửi | Đã xác minh, có quyền giao dịch, đáp ứng điều kiện sản phẩm và ngoại hối. |
| Người thụ hưởng | Thông tin đủ để xác định đúng tài khoản; kiểm soát trùng tên và sai tài khoản theo quy trình. |
| Mục đích giao dịch | Phù hợp loại khách hàng, sản phẩm và quy định; yêu cầu chứng từ nếu thuộc trường hợp bắt buộc. |
| Hạn mức | Nằm trong hạn mức theo khách hàng, tài khoản, kênh, loại tiền, mục đích và phê duyệt. |
| Số dư khả dụng | Đủ tiền nguồn để thực hiện số tiền quy đổi và các khoản phí/thuế khách hàng chịu. |
| Tỷ giá | Đúng cặp tiền, chiều mua/bán, nguồn, thời điểm và thời hạn báo giá. |
| Kiểm soát rủi ro | Sàng lọc và kiểm tra giao dịch theo chính sách, quy định và dấu hiệu bất thường. |
| Quyền phê duyệt | Đủ chữ ký, vai trò và cấp duyệt đối với số tiền hoặc trường hợp vượt ngưỡng thông thường. |

Nếu tài khoản nguồn được phép ghi Nợ nhưng tài khoản đích không được phép ghi Có, ngân hàng không được hoàn tất một chiều. Cần từ chối trước khi hạch toán hoặc sử dụng quy trình tài khoản chờ/suspense được phê duyệt, có thời hạn và chủ thể xử lý. Không để tiền bị trừ khỏi nguồn mà không có tài khoản đích hoặc khoản phải trả có thể truy vết.

## 5. Khóa tỷ giá, chấp thuận và thời hạn báo giá

Tỷ giá có thể được báo tại thời điểm khách hàng lập lệnh, khi ngân hàng nhận lệnh hoặc khi giao dịch được phê duyệt. Sản phẩm phải quy định mốc nào quyết định tỷ giá cuối cùng.

Quy trình tham khảo:

1. Khách hàng chọn tài khoản nguồn, tài khoản đích và số tiền nguồn hoặc số tiền đích.
2. Ngân hàng xác định cặp tiền và chiều mua/bán, tra cứu báo giá phù hợp.
3. Hệ thống tính số tiền quy đổi, phí, thuế nếu có và tổng nghĩa vụ.
4. Hiển thị tỷ giá, thời hạn hiệu lực, số tiền dự kiến ghi Nợ, số tiền dự kiến ghi Có và phí.
5. Khách hàng xác nhận trong thời hạn báo giá.
6. Ngân hàng kiểm tra lại số dư, hạn mức, quyền và điều kiện tại thời điểm chấp nhận lệnh.
7. Nếu báo giá hết hạn hoặc điều kiện thay đổi trước khi khóa giao dịch, lấy báo giá mới và yêu cầu chấp thuận lại khi kết quả thay đổi.
8. Sau khi khóa tỷ giá, lưu mã báo giá, tỷ giá, thời điểm và phiên bản vào giao dịch để làm căn cứ hạch toán/tra soát.

Không được chỉ lưu tỷ giá hiện tại trên bảng giá mà không lưu tỷ giá thực tế đã áp dụng cho lệnh. Nếu có báo giá thỏa thuận hoặc phê duyệt ngoại lệ, phải lưu người phê duyệt, căn cứ và thời điểm.

## 6. Làm tròn và độ chính xác số tiền quy đổi

Mỗi đồng tiền có đơn vị nhỏ nhất hoặc quy tắc số chữ số thập phân riêng. Số tiền quy đổi tính ra có thể có nhiều chữ số hơn số tiền được phép ghi sổ. Ngân hàng phải quy định:

- Số chữ số thập phân của tỷ giá.
- Số chữ số thập phân được dùng trong phép tính nội bộ.
- Đơn vị nhỏ nhất của đồng tiền đích.
- Phương pháp làm tròn: gần nhất, xuống, lên hoặc quy tắc khác được phê duyệt.
- Làm tròn ở cấp từng giao dịch hay sau khi cộng các cấu phần.
- Cách xử lý phần chênh lệch do làm tròn trong bút toán và chứng từ.

Ví dụ VND → USD: số tiền nguồn 25.000.000 VND, tỷ giá bán giả định 25.100 VND/USD. Kết quả chính xác là 996,015936... USD. Nếu sản phẩm ghi nhận đến 2 chữ số thập phân và làm tròn gần nhất, số tiền ghi Có là 996,02 USD. Ngân hàng cần xác định phần chênh lệch tương ứng theo tỷ giá thực hiện và quy tắc kế toán; không tự cộng/trừ một khoản không giải thích được vào tài khoản khách hàng.

Không nên tính ngược số tiền nguồn từ số tiền đích đã làm tròn bằng một tỷ giá khác với tỷ giá đã chốt. Nếu khách hàng yêu cầu nhận đúng số tiền đích, phải tính số tiền nguồn cần thiết theo quy tắc làm tròn được công bố và hiển thị tổng ghi Nợ trước khi khách hàng xác nhận.

## 7. Tác động đến số dư và hạn mức hai tài khoản

Giao dịch có hai đơn vị tiền tệ, do đó phải kiểm tra và cập nhật số dư theo từng đồng tiền. Không cộng số dư USD và VND thành một số dư khả dụng duy nhất nếu chưa có quy tắc quy đổi và hạn mức tổng hợp được phê duyệt.

| Đối tượng | Trước khi hạch toán | Sau khi hạch toán thành công |
|---|---|---|
| Tài khoản nguồn | Số dư sổ cái chưa đổi; số dư khả dụng có thể giảm nếu đã giữ tiền nguồn và phí. | Số dư sổ cái giảm theo tổng ghi Nợ bằng đồng tiền nguồn; khoản giữ được chuyển đổi/giải phóng. |
| Tài khoản thụ hưởng | Chưa tăng số dư sổ cái; có thể hiển thị giao dịch đến đang chờ nếu sản phẩm hỗ trợ. | Số dư sổ cái tăng theo số tiền ghi Có bằng đồng tiền đích. |
| Hạn mức chuyển tiền | Có thể bị giữ theo số tiền nguồn hoặc giá trị quy đổi theo quy tắc hạn mức. | Hạn mức được sử dụng theo giá trị thực hiện; khoản giữ hạn mức không tính lần hai. |
| Vị thế ngoại tệ ngân hàng | Có thể phát sinh cam kết/báo giá hoặc vị thế dự kiến theo quy trình. | Vị thế ngoại tệ và nghĩa vụ tiền gửi theo từng đồng tiền được cập nhật theo bút toán. |
| Phí phải thu/doanh thu phí | Chưa ghi nhận hoặc được theo dõi chờ theo chính sách. | Ghi nhận đúng khoản phí; thuế được phân bổ riêng nếu có. |

### 7.1. Số dư khả dụng tài khoản nguồn

Số dư khả dụng nguồn phải đủ cho tổng nghĩa vụ bằng đồng tiền nguồn. Nếu khách hàng chỉ định số tiền nguồn 1.000 USD và chịu phí 2 USD, ngân hàng cần kiểm tra tối thiểu 1.002 USD nếu phí thu từ cùng tài khoản. Nếu tài khoản chỉ có 1.000 USD, ngân hàng phải áp dụng đúng quy tắc: từ chối, giảm số tiền quy đổi theo xác nhận mới hoặc thu phí từ tài khoản khác đã đăng ký. Không ghi Nợ vượt số dư khả dụng chỉ vì số tiền quy đổi sang VND đủ lớn.

### 7.2. Số dư tài khoản thụ hưởng

Số dư đích tăng đúng số tiền sau quy đổi và các khoản khấu trừ do người nhận chịu nếu có. Nếu tài khoản đích bị hạn chế ghi Có, ngân hàng phải dừng giao dịch hoặc đưa vào quy trình chờ được phê duyệt. Không báo đã hoàn tất cho người gửi khi tài khoản đích chưa được ghi Có hoặc chưa có nghĩa vụ phải trả được ghi nhận hợp lệ.

### 7.3. Hạn mức theo đồng tiền

Hạn mức có thể được quy định theo đồng tiền nguồn, đồng tiền đích hoặc giá trị quy đổi về đồng tiền tham chiếu. Cần xác định tỷ giá dùng để kiểm tra hạn mức, thời điểm quy đổi và cách tính giao dịch đang chờ. Khi có nhiều lệnh đồng thời, tổng giá trị đã hoàn tất cộng khoản đang giữ không được vượt hạn mức còn lại.

## 8. Bút toán minh họa cho giao dịch khác đồng tiền

Ngân hàng phải hạch toán cân đối theo hệ thống tài khoản và nguyên tắc kế toán ngoại tệ đang áp dụng. Ví dụ dưới đây minh họa quan hệ nghiệp vụ; tài khoản kế toán cụ thể, tỷ giá ghi sổ và cách xử lý chênh lệch phụ thuộc chính sách kế toán của ngân hàng.

### 8.1. Khách hàng A chuyển USD sang tài khoản VND của B

Giả sử A chuyển 1.000 USD; tỷ giá mua USD được khóa là 24.900 VND/USD; B nhận 24.900.000 VND; không xét phí và thuế.

Ở sổ phụ khách hàng:

| Tài khoản khách hàng | Đồng tiền | Ghi Nợ | Ghi Có |
|---|---|---:|---:|
| A – tài khoản USD | USD | 1.000 |  |
| B – tài khoản VND | VND |  | 24.900.000 |

Ở góc nhìn nghĩa vụ tiền gửi của ngân hàng, ngân hàng giảm khoản phải trả A 1.000 USD và tăng khoản phải trả B 24.900.000 VND. Hai dòng thuộc hai đồng tiền khác nhau; không cộng trực tiếp 1.000 và 24.900.000 để kiểm tra cân đối. Kế toán phải quy đổi về đồng tiền hạch toán theo tỷ giá ghi sổ áp dụng và ghi nhận phần chênh lệch tỷ giá/kinh doanh ngoại tệ theo quy định.

Nếu tỷ giá ghi sổ quy đổi 1.000 USD thành 25.000.000 VND trong khi ngân hàng ghi Có cho B 24.900.000 VND, phần chênh lệch 100.000 VND có thể được ghi nhận vào tài khoản kết quả kinh doanh ngoại tệ theo chính sách kế toán. Đây chỉ là ví dụ minh họa; không kết luận cách ghi nhận hoặc tài khoản cụ thể cho mọi ngân hàng.

### 8.2. Khách hàng A chuyển VND sang tài khoản USD của B

Giả sử A chuyển 25.100.000 VND; tỷ giá bán USD được khóa là 25.100 VND/USD; B nhận 1.000 USD; không xét phí và thuế.

| Tài khoản khách hàng | Đồng tiền | Ghi Nợ | Ghi Có |
|---|---|---:|---:|
| A – tài khoản VND | VND | 25.100.000 |  |
| B – tài khoản USD | USD |  | 1.000 |

Ngân hàng giảm nghĩa vụ tiền gửi VND đối với A và tăng nghĩa vụ tiền gửi USD đối với B. Việc quy đổi sang đồng tiền hạch toán và ghi nhận chênh lệch phải theo tỷ giá ghi sổ, chính sách vị thế ngoại tệ và quy định kế toán.

### 8.3. Thu phí riêng cùng giao dịch

Giả sử A chuyển 1.000 USD sang tài khoản VND của B, B được ghi Có 24.900.000 VND; A chịu phí 2 USD thu riêng từ tài khoản USD. Nếu không xét thuế, sổ phụ A có tổng ghi Nợ 1.002 USD: 1.000 USD tiền chuyển và 2 USD phí. Sổ phụ B chỉ ghi Có 24.900.000 VND.

Phí phải được hạch toán vào thu nhập phí hoặc khoản phải thu phù hợp, không gộp vào số tiền quy đổi nếu biểu phí quy định thu riêng. Nếu phí thu bằng VND hoặc tài khoản khác, phải có dòng quy đổi/thu phí riêng và liên kết với cùng mã giao dịch.

## 9. Trạng thái giao dịch và xử lý từng giai đoạn

Giao dịch khác đồng tiền có nhiều mốc cần được thể hiện rõ để khách hàng không nhầm báo giá với giao dịch đã hoàn tất.

| Trạng thái | Ý nghĩa | Tác động tiền và tỷ giá |
|---|---|---|
| Mới lập | Khách hàng đang nhập tài khoản và số tiền. | Chưa khóa tỷ giá, chưa giữ tiền, chưa đổi số dư. |
| Đã báo giá | Ngân hàng trả tỷ giá và số tiền dự kiến. | Báo giá có thời hạn; chưa mặc nhiên tạo bút toán. |
| Chờ khách hàng xác nhận | Khách hàng chưa chấp thuận báo giá. | Chưa ghi Nợ/Ghi Có; có thể hết hạn báo giá. |
| Đã xác nhận/khóa tỷ giá | Khách hàng chấp thuận tỷ giá và điều kiện. | Tỷ giá được gắn với lệnh; có thể kiểm tra và giữ tiền theo quy tắc. |
| Chờ phê duyệt | Lệnh cần thêm cấp duyệt. | Không ghi sổ trước khi đủ phê duyệt; khoản giữ tiền/hạn mức phải được thể hiện riêng. |
| Đã giữ tiền | Nguồn tiền được dành cho lệnh. | Số dư sổ cái nguồn chưa giảm nếu chỉ giữ; số dư khả dụng giảm. |
| Đã hạch toán nội bộ | Nguồn bị ghi Nợ và đích được ghi Có theo bút toán. | Số dư hai tài khoản thay đổi; phí và chênh lệch tỷ giá được ghi nhận theo quy tắc. |
| Hoàn tất | Các bước nội bộ đã đạt và giao dịch được xác nhận hoàn thành. | Có mã tham chiếu, tỷ giá thực tế, số tiền ghi Nợ/Ghi Có và chứng từ. |
| Từ chối/hủy trước hạch toán | Lệnh không được thực hiện. | Giải phóng khoản giữ và hạn mức đúng một lần; không phát sinh bút toán chính. |
| Đảo/hoàn sau hạch toán | Giao dịch đã ghi sổ nhưng cần hoàn/điều chỉnh. | Tạo bút toán mới theo tỷ giá/quy tắc hoàn đã quy định; giữ nguyên lịch sử gốc. |
| Chưa rõ kết quả | Chưa xác định được lệnh đã hạch toán hay chưa. | Tra cứu mã giao dịch; không gửi lại như lệnh mới hoặc ghi Nợ lần hai. |

Nếu hệ thống hạch toán nguồn và đích thành hai bước, phải có cơ chế nghiệp vụ để không để một tài khoản thay đổi mà tài khoản còn lại không có bút toán hoặc khoản phải trả tương ứng. Trường hợp lỗi giữa chừng cần đưa vào trạng thái chờ xử lý/đối soát có kiểm soát; không tự đánh dấu thành công.

## 10. Hủy, hoàn và đảo giao dịch ngoại tệ nội bộ

Hủy trước hạch toán và hoàn sau hạch toán là hai trường hợp khác nhau.

### 10.1. Hủy trước hạch toán

Nếu khách hàng hủy khi giao dịch chưa ghi Nợ/Ghi Có, ngân hàng giải phóng khoản giữ nguồn và hạn mức nếu đã tạo. Tỷ giá khóa có thể được giải phóng theo điều khoản; không phát sinh khoản hoàn tiền vì tiền chưa bị ghi sổ. Phí hủy chỉ được thu nếu biểu phí/hợp đồng cho phép và sự kiện thu phí đã phát sinh.

### 10.2. Hoàn sau hạch toán

Nếu giao dịch đã ghi Nợ nguồn và ghi Có đích, việc hoàn phải được thực hiện bằng giao dịch mới có liên kết với giao dịch gốc. Cần xác định:

- Hoàn toàn bộ hay một phần số tiền.
- Hoàn bằng đồng tiền nguồn hay đồng tiền đích.
- Tỷ giá hoàn là tỷ giá giao dịch gốc, tỷ giá hiện tại hay tỷ giá theo điều khoản/thoả thuận hoàn.
- Ai chịu chênh lệch tỷ giá phát sinh giữa thời điểm chuyển và thời điểm hoàn.
- Phí gốc có được hoàn không và thuế/chứng từ có cần điều chỉnh không.
- Tài khoản nào nhận tiền hoàn và tài khoản đó có còn hợp lệ không.

Không mặc định hoàn số tiền tương đương theo tỷ giá hiện tại nếu điều khoản quy định hoàn bằng đồng tiền gốc. Cũng không tự động đảo phí hoặc chênh lệch tỷ giá nếu chưa có căn cứ.

### 10.3. Điều chỉnh do sai tỷ giá hoặc sai số tiền

Nếu phát hiện dùng sai tỷ giá, sai chiều mua/bán, sai đồng tiền hoặc sai số tiền đích, ngân hàng phải xác minh báo giá khách hàng đã chấp thuận và bút toán đã thực hiện. Điều chỉnh phải có phê duyệt, mã giao dịch gốc, số tiền sai/đúng, tỷ giá cũ/mới, chênh lệch và cách xử lý phí/thuế. Không sửa trực tiếp tỷ giá trên giao dịch đã hạch toán mà không tạo dấu vết điều chỉnh.

## 11. Phân biệt gửi lại cùng lệnh với hai lệnh hợp lệ

Khách hàng có thể gửi lại yêu cầu vì ứng dụng không nhận được phản hồi. Trong giao dịch ngoại tệ, việc gửi lại còn có nguy cơ lấy báo giá mới hoặc tạo hai lần chuyển đổi nếu không nhận diện cùng lệnh.

### 11.1. Gửi lại cùng một lệnh

Nếu cùng khóa nhận diện yêu cầu và cùng nội dung được gửi lại, ngân hàng phải tra cứu lệnh cũ và trả về cùng mã giao dịch/trạng thái. Không tạo báo giá mới làm thay đổi tỷ giá đã khóa, không giữ tiền lần hai, không ghi Nợ nguồn hoặc ghi Có đích lần hai và không thu phí lần hai.

Nếu lệnh cũ mới chỉ ở trạng thái báo giá và báo giá đã hết hạn, ngân hàng có thể yêu cầu khách hàng xác nhận báo giá mới theo quy trình. Tuy nhiên, phải làm rõ đó là cập nhật của yêu cầu cũ hay một lệnh mới; không âm thầm thay tỷ giá đã được khách hàng chấp thuận.

### 11.2. Hai lệnh hợp lệ độc lập

Hai lệnh có mã yêu cầu khác nhau, được khách hàng chủ động xác nhận riêng và đáp ứng đủ điều kiện là hai giao dịch độc lập, dù cùng tài khoản nguồn, tài khoản đích và số tiền. Mỗi lệnh được báo giá/khóa tỷ giá, kiểm tra hạn mức, giữ tiền, ghi Nợ/Ghi Có và thu phí theo quy tắc riêng.

Ví dụ A chủ động chuyển 500 USD sang tài khoản VND của B hai lần, mỗi lệnh có mã riêng. Ngân hàng có thể thực hiện hai giao dịch và mỗi lần áp dụng tỷ giá có hiệu lực tại thời điểm xác nhận tương ứng. Không gộp hai lệnh thành một chỉ vì thông tin tài khoản và số tiền giống nhau.

Không dùng riêng cặp tài khoản, số tiền và thời điểm gần nhau để kết luận giao dịch trùng. Phải dựa vào mã yêu cầu/khóa nhận diện và bằng chứng chỉ thị của khách hàng.

## 12. Chứng từ và thông tin khách hàng cần nhận

Biên nhận giao dịch cần thể hiện đủ để khách hàng kiểm tra số tiền nguồn, tỷ giá và số tiền đích. Tùy sản phẩm, chứng từ có thể gồm:

| Trường thông tin | Nội dung |
|---|---|
| Mã giao dịch | Mã duy nhất để tra cứu và đối soát. |
| Tài khoản nguồn | Số tài khoản đã che/mask, chủ tài khoản và đồng tiền nguồn. |
| Tài khoản thụ hưởng | Số tài khoản đã che/mask, tên người nhận và đồng tiền đích. |
| Số tiền nguồn | Số tiền bằng đồng tiền nguồn trước phí hoặc tổng ghi Nợ theo cách trình bày rõ ràng. |
| Cặp tiền và chiều quy đổi | Ví dụ USD/VND, khách hàng bán USD hoặc mua USD. |
| Tỷ giá | Tỷ giá đã áp dụng, quy ước yết giá, loại mua/bán và thời điểm khóa. |
| Số tiền quy đổi | Số tiền bằng đồng tiền đích trước hoặc sau khoản khấu trừ theo cách trình bày rõ. |
| Phí và thuế | Loại phí, đồng tiền thu, số tiền phí, thuế nếu có và bên chịu phí. |
| Tổng ghi Nợ | Tổng số tiền thực tế bị trừ từ tài khoản nguồn/tài khoản thu phí. |
| Số tiền ghi Có | Số tiền thực tế được ghi vào tài khoản thụ hưởng. |
| Ngày/giờ | Thời điểm báo giá, khách hàng xác nhận, khóa tỷ giá và hạch toán. |
| Trạng thái | Đã hạch toán, hoàn tất, đang xử lý, từ chối hoặc đã điều chỉnh. |

Nếu phí được thu riêng bằng đồng tiền khác, chứng từ phải nêu rõ số tiền, đồng tiền và tỷ giá dùng để quy đổi phí nếu có. Không gộp phí vào tỷ giá mà không cho khách hàng biết cách hình thành số tiền thực tế.

## 13. Đối soát cuối ngày giao dịch khác đồng tiền

Đối soát phải kết nối được chỉ thị khách hàng, báo giá, tỷ giá thực tế, hai tài khoản khách hàng, bút toán kế toán, phí và vị thế ngoại tệ. Các nhóm dữ liệu tối thiểu:

| Nhóm đối chiếu | Nội dung cần khớp |
|---|---|
| Lệnh và tài khoản | Mã yêu cầu, tài khoản nguồn/đích, chủ tài khoản, đồng tiền và trạng thái. |
| Lệnh và báo giá | Cặp tiền, chiều mua/bán, tỷ giá, nguồn, thời điểm hiệu lực và xác nhận khách hàng. |
| Số tiền và phép quy đổi | Số tiền nguồn, số tiền đích tính toán, quy tắc làm tròn và chênh lệch. |
| Tài khoản nguồn | Tổng ghi Nợ, phí/thuế, số dư trước/sau và khoản giữ được giải phóng. |
| Tài khoản đích | Tổng ghi Có, ngày giá trị, trạng thái ghi Có và số dư trước/sau. |
| Sổ cái/ngoại tệ | Nghĩa vụ tiền gửi theo từng đồng tiền, tỷ giá ghi sổ, vị thế ngoại tệ và chênh lệch tỷ giá. |
| Phí và thuế | Mã phí, bên chịu phí, số tiền, đồng tiền, mã thuế và chứng từ. |
| Phê duyệt | Người lập, người duyệt, hạn mức, phê duyệt tỷ giá ngoại lệ và thời điểm hiệu lực. |
| Hoàn/đảo | Mã giao dịch gốc, lý do, tỷ giá hoàn, số tiền hoàn và bút toán điều chỉnh. |

Các sai lệch thường gặp:

- Dùng nhầm tỷ giá mua thay vì bán hoặc ngược lại: kiểm tra chiều khách hàng mua/bán đồng tiền và báo giá đã chấp thuận.
- Đảo cặp tiền nhưng vẫn nhân thay vì chia: tính lại số tiền quy đổi và xác định ảnh hưởng đến tài khoản đích.
- Tỷ giá báo cho khách hàng khác tỷ giá hạch toán: kiểm tra thời điểm khóa, phiên bản báo giá và giao dịch ngoại lệ.
- Số tiền đích khác biên nhận do làm tròn: kiểm tra số chữ số, quy tắc làm tròn và chênh lệch được ghi nhận.
- Nguồn đã bị ghi Nợ nhưng đích chưa được ghi Có: kiểm tra bút toán, khoản phải trả/suspense và trạng thái xử lý; không kết luận thành công.
- Đích đã ghi Có nhưng nguồn chưa ghi Nợ: kiểm tra lỗi hạch toán một chiều và xử lý theo quy trình kiểm soát, không để phát sinh tiền không có đối ứng.
- Phí bị thu hai lần khi khách hàng gửi lại lệnh: tra cứu khóa nhận diện và tạo hoàn/điều chỉnh có liên kết nếu xác định thu trùng.
- Hai lệnh độc lập bị gộp: kiểm tra mã chỉ thị và khôi phục từng giao dịch theo bằng chứng.
- Vị thế ngoại tệ hoặc doanh thu chênh lệch không khớp: đối chiếu tỷ giá giao dịch với tỷ giá ghi sổ và các bút toán liên quan.

Giao dịch chưa rõ kết quả phải có mã giao dịch, số tiền và đồng tiền nguồn/đích, tỷ giá đã khóa, trạng thái hai tài khoản, khoản giữ, bút toán đã ghi, người xử lý và thời hạn tra soát. Không tự động hoàn tiền theo tỷ giá mới hoặc ghi lại lệnh trước khi xác định trạng thái của giao dịch gốc.

## 14. Yêu cầu khi tải giao dịch cao

Trong thời điểm tải cao, nhiều lệnh có thể cùng dùng một bảng tỷ giá, cùng kiểm tra hạn mức ngoại tệ hoặc cùng ghi Nợ một tài khoản nguồn. Ngân hàng cần bảo đảm tốc độ phản hồi không làm sai tỷ giá, số dư và kết quả chuyển tiền.

**Độ trễ:** đo riêng thời gian lấy báo giá, xác nhận, kiểm tra số dư/hạn mức, khóa tỷ giá, ghi Nợ nguồn, ghi Có đích và trả trạng thái. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho giao dịch nội bộ sau khi khách hàng chấp thuận báo giá và hoàn tất xác thực ở tải thiết kế. Báo giá trực tiếp hoặc phê duyệt ngoại lệ có SLA riêng. Các ngưỡng chính thức phải được thống nhất theo kênh và sản phẩm.

**Tính đúng tỷ giá:** mỗi lệnh phải dùng đúng phiên bản báo giá đã khóa. Bảng giá thay đổi sau đó không được làm thay đổi lệnh đã xác nhận hợp lệ. Báo giá hết hạn trước xác nhận phải được lấy lại và khách hàng chấp thuận lại nếu số tiền đích thay đổi.

**Tính đúng số dư hai đồng tiền:** khi nhiều lệnh cùng ghi Nợ tài khoản nguồn, tổng số tiền nguồn cộng phí/thuế không được vượt số dư khả dụng và hạn mức. Tài khoản đích chỉ được ghi Có đúng số tiền đích của từng lệnh. Không để hai tiến trình cùng đọc số dư cũ rồi cùng ghi Nợ vượt khả năng chi trả.

**Tính đúng bút toán:** giao dịch phải được ghi nhận đầy đủ ở nguồn và đích theo một kết quả nghiệp vụ nhất quán. Nếu có lỗi giữa hai bước, đưa vào trạng thái chờ xử lý có kiểm soát và đối soát; không để lệnh báo hoàn tất khi chỉ một phía đã ghi sổ mà chưa có nghĩa vụ đối ứng được ghi nhận.

**Gửi lại yêu cầu:** cùng khóa nhận diện không tạo báo giá/khóa tỷ giá mới, không giữ tiền, ghi Nợ, ghi Có hoặc thu phí lần hai. Hai lệnh độc lập có khóa khác nhau vẫn được xử lý riêng và kiểm tra lại số dư/hạn mức.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi khóa tỷ giá hoặc sau khi ghi một phía, tra cứu mã lệnh và mã giao dịch trước khi thử lại. Giữ nguyên tỷ giá và khoản giữ đã được xác nhận theo quy tắc; không dùng tỷ giá mới để ghi lại. Sau khi hệ thống phục hồi, đối chiếu báo giá, nguồn, đích, sổ cái, phí và vị thế ngoại tệ.

## 15. Ví dụ tổng hợp: chuyển USD sang VND trong cùng ngân hàng

Khách hàng A có tài khoản USD tại ngân hàng với số dư sổ cái 2.000 USD và số dư khả dụng 2.000 USD. A yêu cầu chuyển 1.000 USD sang tài khoản VND của B tại cùng ngân hàng. Giả định ngân hàng báo tỷ giá mua USD 24.900 VND/USD; A chịu phí 2 USD thu riêng từ tài khoản nguồn; không xét thuế trong ví dụ.

1. **Tiếp nhận:** ngân hàng xác định tài khoản nguồn USD của A, tài khoản đích VND của B, quyền gửi, trạng thái hai tài khoản và mục đích giao dịch.
2. **Báo giá:** ngân hàng mua USD từ A theo tỷ giá 24.900 VND/USD; số tiền quy đổi dự kiến là 24.900.000 VND.
3. **Thông báo:** hệ thống hiển thị 1.000 USD tiền chuyển, tỷ giá, 24.900.000 VND dự kiến ghi Có, phí 2 USD và tổng ghi Nợ 1.002 USD.
4. **Xác nhận:** A chấp thuận trong thời hạn báo giá; ngân hàng khóa tỷ giá và kiểm tra lại số dư khả dụng, hạn mức và phê duyệt.
5. **Giữ tiền:** nếu quy trình yêu cầu, ngân hàng giữ 1.002 USD. Số dư sổ cái A vẫn là 2.000 USD; số dư khả dụng giảm còn 998 USD.
6. **Hạch toán:** tài khoản USD của A bị ghi Nợ 1.002 USD; tài khoản VND của B được ghi Có 24.900.000 VND; phí 2 USD được ghi nhận riêng theo quy tắc kế toán.
7. **Cập nhật số dư:** số dư sổ cái A còn 998 USD; số dư khả dụng A còn 998 USD nếu không có khoản giữ khác. Số dư sổ cái và khả dụng B tăng 24.900.000 VND nếu không có hạn chế.
8. **Thông báo:** biên nhận thể hiện mã giao dịch, số tiền nguồn, cặp tiền, chiều mua/bán, tỷ giá, số tiền đích, phí, tổng ghi Nợ và trạng thái.
9. **Đối soát:** cuối ngày, đối chiếu báo giá đã khóa, bút toán hai tài khoản, phí, vị thế ngoại tệ và số dư sau giao dịch.

Nếu A gửi lại cùng lệnh do timeout sau bước hạch toán, ngân hàng trả về mã giao dịch cũ; không ghi Nợ thêm 1.002 USD, không ghi Có thêm 24.900.000 VND và không thu phí lần hai. Nếu A chủ động tạo lệnh mới 500 USD với mã khác, đó là giao dịch độc lập và phải được báo giá, kiểm tra số dư/hạn mức và xác nhận riêng.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FX-INTRA-01 | Chuyển từ tài khoản USD sang tài khoản VND cùng ngân hàng. | Áp dụng đúng tỷ giá mua USD; tài khoản nguồn ghi Nợ USD và tài khoản đích ghi Có VND theo phép quy đổi đã chấp thuận. |
| FX-INTRA-02 | Chuyển từ tài khoản VND sang tài khoản USD cùng ngân hàng. | Áp dụng đúng tỷ giá bán USD; số tiền USD ghi Có được tính theo quy ước yết giá và làm tròn đã công bố. |
| FX-INTRA-03 | Khách hàng chỉ định số tiền nguồn cố định. | Số tiền đích được tính theo tỷ giá; phí/thuế được cộng hoặc thu riêng theo thỏa thuận; tổng ghi Nợ không vượt khả năng chi trả. |
| FX-INTRA-04 | Khách hàng chỉ định số tiền đích cố định. | Tính đúng số tiền nguồn cần thiết theo tỷ giá và quy tắc làm tròn; hiển thị tổng ghi Nợ trước khi xác nhận. |
| FX-INTRA-05 | Báo giá hết hạn trước khi khách hàng xác nhận. | Không dùng báo giá hết hạn; lấy báo giá mới và yêu cầu khách hàng chấp thuận lại khi số tiền/tỷ giá thay đổi. |
| FX-INTRA-06 | Tỷ giá thay đổi sau khi lệnh đã được khóa hợp lệ. | Giữ tỷ giá đã khóa cho lệnh; không áp dụng bảng giá mới ngược cho giao dịch đã xác nhận. |
| FX-INTRA-07 | Phí thu từ tài khoản nguồn bằng đồng tiền nguồn. | Tổng ghi Nợ nguồn gồm số tiền chuyển và phí/thuế hợp lệ; số dư khả dụng được kiểm tra theo tổng nghĩa vụ. |
| FX-INTRA-08 | Phí thu từ tài khoản khác. | Kiểm tra quyền và số dư tài khoản thu phí; liên kết phí với lệnh; không tự chuyển sang tài khoản khác khi chưa được chấp thuận. |
| FX-INTRA-09 | Tài khoản nguồn đủ tiền chuyển nhưng không đủ phí. | Áp dụng đúng chính sách từ chối/thu phí riêng/khoản phải thu; không ghi Nợ vượt số dư khả dụng hoặc tự đổi cách thu. |
| FX-INTRA-10 | Tài khoản đích bị hạn chế ghi Có. | Không hoàn tất một chiều; từ chối trước hạch toán hoặc đưa vào quy trình chờ được phê duyệt, có thể truy vết. |
| FX-INTRA-11 | Số tiền quy đổi có phần lẻ vượt độ chính xác đồng tiền đích. | Làm tròn theo quy tắc đã công bố; số tiền ghi Có, chênh lệch và chứng từ khớp nhau. |
| FX-INTRA-12 | Giao dịch cần phê duyệt ngoại lệ tỷ giá hoặc vượt hạn mức. | Chỉ xử lý sau khi đúng cấp có thẩm quyền duyệt; lưu căn cứ, người duyệt và thời điểm. |
| FX-INTRA-13 | Giao dịch đã ghi Nợ nguồn nhưng chưa ghi Có đích do lỗi giữa chừng. | Đưa vào trạng thái chờ xử lý/suspense theo quy trình; không báo hoàn tất; đối soát và hoàn tất/điều chỉnh có kiểm soát. |
| FX-INTRA-14 | Khách hàng gửi lại cùng lệnh sau timeout. | Trả cùng mã giao dịch/trạng thái; không khóa tỷ giá mới, giữ tiền, ghi Nợ/Ghi Có hoặc thu phí lần hai. |
| FX-INTRA-15 | Khách hàng chủ động tạo hai lệnh khác mã với cùng tài khoản/số tiền. | Xử lý từng lệnh riêng; mỗi lệnh có báo giá, xác nhận, kiểm tra số dư/hạn mức và bút toán riêng. |
| FX-INTRA-16 | Hoàn giao dịch sau khi đã hạch toán. | Tạo giao dịch hoàn/đảo liên kết giao dịch gốc; áp dụng đúng đồng tiền và tỷ giá hoàn theo hợp đồng; giữ lịch sử. |
| FX-INTRA-17 | Kiểm tra vị thế ngoại tệ và bút toán cuối ngày. | Nghĩa vụ tiền gửi theo từng đồng tiền, tỷ giá ghi sổ, phí và chênh lệch tỷ giá được đối chiếu theo chính sách kế toán. |
| FX-INTRA-18 | Nhiều lệnh đồng thời cùng ghi Nợ một tài khoản nguồn. | Tổng nghĩa vụ không vượt số dư khả dụng/hạn mức; không có ghi Nợ trùng hoặc dùng tỷ giá sai phiên bản. |
| FX-INTRA-19 | Kiểm tra độ trễ tại tải thiết kế. | Đạt p95/p99 đã thống nhất cho báo giá, xác nhận, kiểm tra và hạch toán nội bộ; giao dịch chờ có trạng thái tra cứu. |
| FX-INTRA-20 | Đối soát cuối ngày có giao dịch chưa rõ kết quả. | Có mã lệnh, cặp tiền, tỷ giá đã khóa, trạng thái hai tài khoản, bút toán, khoản giữ và người xử lý; không gửi lệnh thay thế trước khi kết luận. |

Khi nghiệm thu, phải kiểm tra cả hai chiều quy đổi, cặp tiền đảo chiều, phí thu cùng hay riêng, số tiền nguồn/đích cố định, báo giá hết hạn, làm tròn, giao dịch đồng thời và lỗi sau khi ghi một phía. Chỉ kiểm tra số tiền đích trên màn hình là chưa đủ; cần chứng minh số dư hai tài khoản, phí, vị thế ngoại tệ và bút toán đều nhất quán.

## 17. Thuật ngữ nghiệp vụ

- **Chuyển tiền khác đồng tiền nội bộ:** chuyển giá trị giữa hai tài khoản cùng ngân hàng nhưng đồng tiền tài khoản nguồn và đích khác nhau.
- **Cặp tiền (currency pair):** hai đồng tiền được dùng để xác định tỷ giá, ví dụ USD/VND.
- **Tỷ giá mua (bid):** tỷ giá ngân hàng dùng khi mua đồng tiền cơ sở từ khách hàng theo quy ước cặp tiền.
- **Tỷ giá bán (ask):** tỷ giá ngân hàng dùng khi bán đồng tiền cơ sở cho khách hàng theo quy ước cặp tiền.
- **Tỷ giá khóa:** tỷ giá đã được gắn với lệnh sau khi khách hàng chấp thuận và giao dịch đáp ứng điều kiện khóa.
- **Số tiền nguồn:** số tiền bằng đồng tiền tài khoản nguồn được khách hàng chỉ định chuyển.
- **Số tiền đích:** số tiền bằng đồng tiền tài khoản thụ hưởng được ghi Có sau quy đổi và khấu trừ hợp lệ.
- **Biên độ mua/bán (spread):** chênh lệch giữa tỷ giá mua và tỷ giá bán theo chính sách kinh doanh ngoại tệ.
- **Ngày giá trị (value date):** ngày hiệu lực tài chính của giao dịch theo quy tắc sản phẩm và đồng tiền.
- **Vị thế ngoại tệ:** trạng thái tài sản, nghĩa vụ và cam kết của ngân hàng theo từng đồng tiền.
- **Khoản chờ/suspense:** khoản được theo dõi tạm thời khi giao dịch chưa thể ghi nhận hoàn chỉnh vào tài khoản đích hoặc cần tra soát.
- **Khóa nhận diện yêu cầu:** mã giúp nhận biết các lần gửi lại cùng chỉ thị và ngăn tạo thêm nghĩa vụ tài chính cho cùng lệnh.

Tỷ giá, điều kiện giao dịch ngoại tệ, chứng từ mục đích, hạn mức, thuế và tài khoản kế toán cụ thể phải căn cứ quy định pháp luật, hợp đồng và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là xác định đúng chiều mua/bán, khóa đúng tỷ giá khách hàng đã chấp thuận, tính đúng số tiền nguồn và đích, kiểm tra đủ số dư/quyền/hạn mức, ghi nhận cân đối theo từng đồng tiền và đối soát mọi giao dịch chưa rõ kết quả trước khi xác nhận hoàn tất.
