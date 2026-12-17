# Phí chuyển tiền và chênh lệch số tiền người hưởng thực nhận

Khi khách hàng chuyển tiền sang ngân hàng khác, số tiền ghi trên lệnh chuyển không phải lúc nào cũng bằng số tiền cuối cùng được ghi Có vào tài khoản người hưởng. Chênh lệch có thể phát sinh do phí ngân hàng chuyển, phí ngân hàng nhận, phí ngân hàng trung gian, cách phân bổ phí giữa các bên, chuyển đổi ngoại tệ, tỷ giá và các khoản khấu trừ được phép theo phương thức thanh toán.

Ngân hàng phải tách rõ **số tiền khách hàng yêu cầu chuyển**, **số tiền bị ghi Nợ ở ngân hàng gửi**, **số tiền được quyết toán qua hệ thống thanh toán**, **các khoản phí của từng ngân hàng** và **số tiền thực tế ghi Có cho người hưởng**. Người gửi cần biết tổng số tiền sẽ bị trừ; người hưởng cần biết số tiền dự kiến nhận và những khoản có thể bị khấu trừ trên đường đi.

Trong chuyển tiền liên ngân hàng, một giao dịch có thể đi qua ngân hàng gửi, hệ thống thanh toán, ngân hàng trung gian hoặc ngân hàng đại lý và ngân hàng nhận. Mỗi bên có thể có biểu phí và thời điểm ghi nhận riêng. Vì vậy, cụm từ “bên gửi chịu phí” chỉ có ý nghĩa khi xác định rõ những khoản phí nào được bao gồm và ngân hàng nào có trách nhiệm thu/chi trả. Không được mặc nhiên cam kết người hưởng nhận đủ số tiền lệnh nếu vẫn có khoản phí trung gian hoặc ngân hàng nhận được phép khấu trừ.

## 1. Các số tiền cần phân biệt

| Ký hiệu/khái niệm | Ý nghĩa |
|---|---|
| `P` – số tiền lệnh | Số tiền khách hàng yêu cầu chuyển; phải xác định là số tiền gộp hay số tiền người hưởng cần thực nhận |
| `F_s` – phí ngân hàng gửi | Phí do ngân hàng nơi người gửi mở tài khoản thu theo biểu phí của mình |
| `F_i` – phí trung gian | Phí do ngân hàng đại lý/trung gian hoặc đơn vị xử lý thanh toán khấu trừ/thu riêng |
| `F_r` – phí ngân hàng nhận | Phí do ngân hàng quản lý tài khoản người hưởng thu theo quy tắc và thỏa thuận áp dụng |
| `T` – thuế/khoản thu liên quan | Thuế hoặc khoản thu khác nếu có căn cứ áp dụng; phải phân biệt với phí dịch vụ |
| `D` – khoản khấu trừ khác | Khoản khấu trừ hợp lệ theo lệnh, quy định hoặc phương thức thanh toán, không gộp chung với phí nếu bản chất khác |
| Số tiền ghi Nợ người gửi | Tổng số tiền thực tế bị trừ khỏi tài khoản nguồn, có thể gồm `P`, phí và khoản thu khác |
| Số tiền quyết toán đến ngân hàng nhận | Số tiền ngân hàng nhận được qua hệ thống thanh toán sau các khoản khấu trừ trên đường đi |
| Số tiền thực ghi Có người hưởng (`N`) | Số tiền cuối cùng được ghi Có vào tài khoản người hưởng |

Nếu tất cả phí được khấu trừ trực tiếp từ tiền gốc và không có chuyển đổi ngoại tệ, có thể mô tả khái quát:

\[
N = P - F_i - F_r - D
\]

Trong đó chỉ trừ các khoản thực sự được phép khấu trừ từ tiền chuyển. Nếu phí được thu riêng từ người gửi hoặc người hưởng, khoản phí đó không làm giảm `P` theo công thức trên. Thuế có thể được tính trên phí và thu riêng; phải áp dụng đúng cách hạch toán, không mặc nhiên coi thuế là khoản khấu trừ tiền gốc.

### 1.1. Bên chịu phí, ngân hàng thu phí và tài khoản bị ghi Nợ

Ba khái niệm này cần được quản lý riêng:

- **Bên chịu phí:** người gửi, người hưởng hoặc cả hai bên theo thỏa thuận.
- **Đơn vị thu phí:** ngân hàng gửi, ngân hàng trung gian, ngân hàng nhận hoặc đơn vị cung cấp dịch vụ thanh toán.
- **Tài khoản bị ghi Nợ:** tài khoản thực tế bị khấu trừ tiền phí; có thể là tài khoản nguồn, tài khoản đích hoặc một tài khoản thanh toán phí khác đã được chỉ định hợp lệ.

Ví dụ, người gửi có thể chọn chịu phí ngân hàng gửi nhưng ngân hàng nhận vẫn thu phí nhận tiền theo điều khoản tài khoản của người hưởng. Nếu ngân hàng gửi chỉ thu `F_s` mà không bao gồm `F_r`, người hưởng vẫn có thể nhận ít hơn `P`. Ngân hàng phải giải thích phạm vi phí trước khi khách hàng xác nhận.

### 1.2. Số tiền lệnh là số tiền gộp hay số tiền ròng

Khi khách hàng nhập 10.000.000 đồng, hệ thống phải xác định khách hàng muốn:

- Chuyển tổng cộng 10.000.000 đồng, trong đó phí có thể bị khấu trừ từ tiền này; hoặc
- Đảm bảo người hưởng thực nhận 10.000.000 đồng, còn phí được thu thêm từ người gửi hoặc được tính tăng vào tổng tiền thanh toán.

Hai yêu cầu này tạo ra số tiền ghi Nợ và số tiền ghi Có khác nhau. Không được tự hiểu số tiền khách hàng nhập là số tiền gộp nếu giao diện/điều khoản đang mô tả đó là số tiền người hưởng phải nhận.

## 2. Các nguồn phát sinh phí trong chuyển tiền liên ngân hàng

Một giao dịch có thể phát sinh nhiều loại phí ở các chặng khác nhau. Phải xác định phí nào do ngân hàng gửi thu, phí nào do ngân hàng nhận thu và phí nào có thể bị ngân hàng trung gian khấu trừ.

| Nguồn phí | Bên thu | Cách phát sinh thường gặp | Tác động có thể có |
|---|---|---|---|
| Phí chuyển tiền của ngân hàng gửi | Ngân hàng nơi người gửi mở tài khoản | Theo kênh, giá trị, loại tài khoản, phân khúc hoặc gói dịch vụ | Thường ghi Nợ riêng tài khoản người gửi hoặc cộng vào tổng tiền ghi Nợ |
| Phí xử lý của hệ thống thanh toán | Đơn vị vận hành hệ thống/được phân bổ theo cơ chế thành viên | Theo loại lệnh, kênh, giá trị hoặc quy tắc thành viên | Có thể được ngân hàng gửi chịu và phản ánh trong chi phí/phí dịch vụ theo chính sách |
| Phí ngân hàng trung gian/đại lý | Ngân hàng xử lý chặng trung gian | Thường gặp ở chuyển tiền quốc tế hoặc thanh toán qua mạng lưới đại lý | Có thể bị trừ trực tiếp vào số tiền chuyển trước khi đến ngân hàng nhận |
| Phí nhận tiền của ngân hàng nhận | Ngân hàng quản lý tài khoản người hưởng | Theo loại tài khoản, loại giao dịch hoặc điều khoản dịch vụ | Có thể thu riêng từ tài khoản người hưởng hoặc khấu trừ từ tiền đến nếu được phép |
| Phí chuyển đổi ngoại tệ | Ngân hàng thực hiện đổi tiền | Chênh lệch tỷ giá/mức phí đổi tiền theo sản phẩm | Làm số tiền quy đổi khác số tiền theo tỷ giá tham chiếu; cần công bố cách tính |
| Thuế/khoản thu theo quy định | Chủ thể có nghĩa vụ thu/nộp theo quy định | Tính trên phí hoặc giao dịch tùy trường hợp | Phải tách với phí dịch vụ và hạch toán đúng tài khoản |

Không phải giao dịch nào cũng có đủ các loại phí trên. Chuyển tiền nội địa qua một hệ thống có thể chỉ có phí ngân hàng gửi; một số sản phẩm có thể thu phí nhận tiền. Chuyển tiền quốc tế có thể qua nhiều ngân hàng trung gian và phát sinh phí trên từng chặng. Ngân hàng phải sử dụng đúng biểu phí và quy tắc của phương thức cụ thể, không suy diễn phí trung gian cho mọi giao dịch.

### 2.1. Chuyển tiền nội địa

Với chuyển tiền nội địa, ngân hàng gửi thường hiển thị phí chuyển tiền theo biểu phí áp dụng cho khách hàng/kênh. Tùy hệ thống thanh toán và thỏa thuận giữa các ngân hàng, ngân hàng nhận có thể không thu phí nhận tiền hoặc có thể áp dụng phí theo sản phẩm tài khoản. Nếu có khoản phí thu từ người hưởng, ngân hàng cần nêu rõ thời điểm thu và cách khấu trừ.

Ngân hàng gửi không được khẳng định “người nhận nhận đủ” chỉ từ việc đã ghi Nợ tài khoản nguồn và gửi lệnh thành công. Cần căn cứ quy tắc hệ thống, thỏa thuận với ngân hàng nhận và trạng thái ghi Có. Nếu phí nhận tiền không được biết tại thời điểm gửi, thông tin phải được mô tả là khoản có thể phát sinh theo điều khoản ngân hàng nhận, không trình bày như số tiền chắc chắn.

### 2.2. Chuyển tiền quốc tế và phí ngân hàng đại lý

Chuyển tiền quốc tế có thể đi qua một hoặc nhiều ngân hàng đại lý. Các ngân hàng này có thể khấu trừ phí theo thỏa thuận và quy tắc của mạng lưới. Ngân hàng gửi có thể không biết chính xác số phí cuối cùng ở mọi chặng tại thời điểm khách hàng lập lệnh.

Một số phương thức chuyển tiền quốc tế sử dụng chỉ thị phân bổ phí thường được gọi là `OUR`, `SHA` và `BEN`:

| Chỉ thị phí | Ý nghĩa khái quát | Kết quả người hưởng |
|---|---|---|
| `OUR` | Người gửi chịu các khoản phí theo phạm vi cam kết của lệnh/chương trình | Người hưởng dự kiến nhận đủ số tiền chuyển, nhưng phải xem điều kiện của tuyến thanh toán và các khoản không nằm trong phạm vi cam kết |
| `SHA` | Người gửi chịu phí ngân hàng gửi; các phí còn lại được phân bổ cho người hưởng theo quy tắc áp dụng | Người hưởng có thể nhận ít hơn số tiền lệnh do phí trung gian/ngân hàng nhận |
| `BEN` | Các khoản phí được khấu trừ từ số tiền dành cho người hưởng theo quy tắc áp dụng | Người hưởng thường nhận số tiền ròng sau khi trừ các khoản phí |

Các chỉ thị này là cách phân bổ phí trong một số dịch vụ chuyển tiền quốc tế, không phải nhãn bắt buộc cho mọi hệ thống chuyển tiền nội địa. Phạm vi `OUR` và khả năng bảo đảm số tiền người hưởng nhận đủ phụ thuộc sản phẩm, tuyến thanh toán, ngân hàng đại lý và điều khoản cụ thể. Nếu phát sinh phí ngoài dự kiến hoặc tuyến xử lý khác với cam kết, ngân hàng phải có quy trình giải thích/tra soát.

## 3. Cách phân bổ phí và số tiền thực nhận

### 3.1. Người gửi chịu phí, phí thu riêng

Người gửi chịu phí ngân hàng gửi và các khoản phí khác mà họ đã cam kết thanh toán riêng. Số tiền gốc `P` được gửi đi nguyên vẹn. Nếu không có phí bị khấu trừ tại ngân hàng trung gian hoặc ngân hàng nhận, người hưởng nhận đủ `P`.

Ví dụ, người gửi chuyển 10.000.000 đồng, ngân hàng gửi thu 10.000 đồng riêng. Giả sử không có phí trung gian và ngân hàng nhận không thu phí:

| Khoản mục | Số tiền |
|---|---:|
| Ghi Nợ tài khoản người gửi | 10.010.000 đồng |
| Số tiền gửi qua hệ thống thanh toán | 10.000.000 đồng |
| Phí ngân hàng gửi | 10.000 đồng |
| Ghi Có tài khoản người hưởng | 10.000.000 đồng |

Nếu ngân hàng trung gian vẫn khấu trừ 5.000 đồng và khoản này không nằm trong phạm vi người gửi chịu, người hưởng có thể chỉ nhận 9.995.000 đồng. Khi đó, ngân hàng phải thể hiện đây là phí ở chặng trung gian và xử lý theo điều khoản, không ghi nhận rằng ngân hàng gửi đã thu đủ mọi khoản phí.

### 3.2. Người hưởng chịu phí bằng cách khấu trừ vào tiền gốc

Số tiền lệnh là số tiền gộp. Ngân hàng hoặc ngân hàng trung gian khấu trừ phí từ khoản tiền trước khi ghi Có cho người hưởng.

Ví dụ, lệnh 10.000.000 đồng, phí ngân hàng nhận 15.000 đồng được khấu trừ từ tiền đến:

| Khoản mục | Số tiền |
|---|---:|
| Số tiền quyết toán đến ngân hàng nhận | 10.000.000 đồng |
| Phí nhận tiền bị khấu trừ | 15.000 đồng |
| Ghi Có tài khoản người hưởng | 9.985.000 đồng |

Phương án này chỉ đúng khi điều khoản cho phép khấu trừ từ tiền chuyển và khách hàng được thông tin rằng 10.000.000 đồng là số tiền gộp. Nếu người gửi muốn người hưởng nhận đủ 10.000.000 đồng, phải chọn phương án trả phí riêng hoặc tính tổng tiền cần gửi theo cơ chế được hỗ trợ.

### 3.3. Phí được chia sẻ giữa người gửi và người hưởng

Người gửi chịu một số khoản, ví dụ phí ngân hàng gửi; người hưởng chịu phí trung gian/ngân hàng nhận. Trong một số tuyến chuyển tiền quốc tế, đây là cách phân bổ tương tự `SHA`. Người gửi có thể bị ghi Nợ `P + F_s`, còn người hưởng nhận `P - F_i - F_r` nếu các phí sau bị trừ từ tiền gốc.

Ví dụ: `P = 10.000.000 đồng`, phí ngân hàng gửi `F_s = 10.000 đồng`, phí trung gian `F_i = 20.000 đồng`, phí ngân hàng nhận `F_r = 15.000 đồng`. Nếu `F_s` thu riêng từ người gửi, còn `F_i` và `F_r` khấu trừ từ tiền chuyển:

| Khoản mục | Số tiền |
|---|---:|
| Ghi Nợ người gửi | 10.010.000 đồng |
| Tiền gốc khởi tạo thanh toán | 10.000.000 đồng |
| Phí trung gian khấu trừ | 20.000 đồng |
| Phí ngân hàng nhận khấu trừ | 15.000 đồng |
| Người hưởng thực nhận | 9.965.000 đồng |

### 3.4. Người gửi yêu cầu người hưởng nhận đủ số tiền

Nếu khách hàng muốn người hưởng nhận đúng `N_target`, ngân hàng cần xác định các khoản phí có thể khấu trừ trên tuyến. Khi biết phí cố định và không có chuyển đổi ngoại tệ, số tiền gộp cần gửi có thể được tính:

\[
P = N_{target} + F_i + F_r + D
\]

Nếu phí trung gian không cố định hoặc chưa thể xác định, ngân hàng không được đưa ra số tiền gộp chính xác như một cam kết chắc chắn. Có thể cung cấp mức ước tính, lựa chọn tuyến/phương thức có phạm vi phí rõ hơn hoặc thông báo rằng số tiền người hưởng nhận có thể thay đổi. Mọi khoản thu thêm từ người gửi phải được hiển thị và khách hàng xác nhận trước khi gửi.

### 3.5. Phí thu riêng từ tài khoản người hưởng

Ngân hàng nhận có thể ghi Có đủ số tiền đến rồi ghi Nợ phí nhận tiền riêng nếu điều khoản tài khoản cho phép. Khi đó, người hưởng thấy hai biến động: tiền đến và phí dịch vụ. Nếu ngân hàng khấu trừ phí trước khi ghi Có, người hưởng chỉ thấy khoản tiền ròng hoặc có thông tin chi tiết về khoản khấu trừ theo chính sách sao kê.

Hai cách có cùng tác động ròng nhưng khác thời điểm và hồ sơ giao dịch. Ngân hàng nhận phải thể hiện rõ phí là khoản thu riêng hay khoản khấu trừ vào tiền đến. Không được vừa khấu trừ phí từ tiền gốc vừa ghi Nợ phí riêng cho cùng một nghĩa vụ.

## 4. Chuyển đổi ngoại tệ và chênh lệch số tiền nhận

Với lệnh chuyển tiền khác đồng tiền tài khoản hoặc khác đồng tiền người hưởng nhận, số tiền cuối cùng còn phụ thuộc tỷ giá, thời điểm quy đổi và cách làm tròn. Cần phân biệt:

- Đồng tiền tài khoản nguồn.
- Đồng tiền ghi trên lệnh chuyển.
- Đồng tiền thanh toán giữa các ngân hàng.
- Đồng tiền tài khoản người hưởng.
- Tỷ giá áp dụng ở ngân hàng gửi, ngân hàng trung gian hoặc ngân hàng nhận.
- Phí đổi tiền và chênh lệch tỷ giá nếu có.

Ví dụ, người gửi trả VND nhưng lệnh yêu cầu chuyển USD. Ngân hàng gửi có thể quy đổi VND sang USD theo tỷ giá đã báo tại thời điểm khách hàng xác nhận. Nếu ngân hàng nhận ghi Có tài khoản EUR, ngân hàng nhận có thể tiếp tục quy đổi USD sang EUR theo tỷ giá và thời điểm của mình. Số tiền EUR thực nhận không thể tính chỉ bằng cách trừ phí VND khỏi số tiền VND ban đầu.

### 4.1. Phân biệt tỷ giá giao dịch và tỷ giá tham chiếu

Ngân hàng phải thể hiện tỷ giá áp dụng cho khách hàng, thời điểm hiệu lực và thời hạn giữ tỷ giá nếu có. Tỷ giá tham chiếu công khai có thể khác tỷ giá giao dịch do biên độ/chi phí chuyển đổi. Không mô tả chênh lệch tỷ giá như phí ngân hàng nhận nếu đó là khoản chênh lệch quy đổi ở ngân hàng gửi hoặc ngân hàng nhận.

Nếu tỷ giá được khóa tại lúc khách hàng xác nhận, số tiền quy đổi phải được tính theo tỷ giá đó và quy tắc làm tròn. Nếu tỷ giá chỉ được xác định ở chặng sau, khách hàng cần được thông báo cơ chế và khả năng số tiền thực nhận thay đổi.

### 4.2. Ngày giá trị và thời điểm quy đổi

Thời điểm khách hàng gửi lệnh, thời điểm ngân hàng gửi ghi Nợ, ngày giá trị thanh toán liên ngân hàng và thời điểm ngân hàng nhận quy đổi/ghi Có có thể khác nhau. Chênh lệch ngày nghỉ, múi giờ và giờ cắt lệnh có thể làm thay đổi ngày xử lý hoặc tỷ giá áp dụng theo sản phẩm.

Hồ sơ phải lưu ngày giờ theo từng chặng, múi giờ nếu cần, ngày giá trị, đồng tiền và tỷ giá. Khi khách hàng tra soát số tiền nhận, ngân hàng phải xác định chênh lệch phát sinh do phí, tỷ giá, thời điểm hay lỗi dữ liệu; không gộp tất cả vào một khoản “phí chuyển tiền”.

### 4.3. Công thức minh họa khi có quy đổi

Nếu ngân hàng nhận được `P` đơn vị tiền A và chuyển đổi sang tiền B theo tỷ giá `R` (đơn vị B cho một đơn vị A), số tiền trước phí có thể là:

\[
N_B = P_A \times R - F_B - D_B
\]

Trong đó phí và khoản khấu trừ phải cùng đồng tiền B hoặc được quy đổi theo quy tắc xác định. Nếu phí thu ở đồng tiền khác, cần quy đổi riêng với tỷ giá tương ứng. Đây là công thức minh họa; thực tế phải theo thứ tự quy đổi/thu phí của từng ngân hàng và tuyến thanh toán.

## 5. Điều kiện áp dụng phí và chấp thuận của khách hàng

Trước khi khách hàng xác nhận lệnh, ngân hàng gửi cần hiển thị hoặc cung cấp đủ thông tin trong phạm vi có thể xác định:

- Số tiền và đồng tiền ghi trên lệnh.
- Số tiền dự kiến bị ghi Nợ ở tài khoản nguồn.
- Phí ngân hàng gửi, thuế và các khoản thu riêng.
- Chỉ thị phân bổ phí hoặc bên chịu phí.
- Phí trung gian/ngân hàng nhận có thể phát sinh và khoản nào có thể bị trừ từ tiền gốc.
- Số tiền người hưởng dự kiến nhận hoặc cách xác định số tiền ròng.
- Tỷ giá, thời điểm quy đổi và thời hạn giữ tỷ giá nếu có.
- Thời gian xử lý dự kiến, trạng thái tra cứu và cách xử lý khi giao dịch bị trả lại.

Nếu không thể biết chính xác phí trung gian/ngân hàng nhận, phải phân biệt rõ phí đã biết, phí ước tính và khoản có thể phát sinh. Không trình bày số tiền dự kiến như số tiền được bảo đảm. Nếu sản phẩm cam kết người hưởng nhận đủ, cần nêu phạm vi cam kết, tuyến áp dụng, các ngoại lệ và cách ngân hàng xử lý phần thiếu nếu phát sinh.

### 5.1. Thay đổi biểu phí sau khi khách hàng xác nhận

Hồ sơ lệnh phải lưu phiên bản biểu phí và thời điểm chốt phí. Nếu biểu phí thay đổi sau khi lệnh đã được chấp nhận, không tự tính lại theo mức mới trừ khi điều khoản cho phép. Nếu lệnh chưa được chấp nhận và khách hàng sửa thông tin làm thay đổi phí, cần hiển thị lại tổng tiền và yêu cầu xác nhận theo quy tắc.

### 5.2. Người hưởng không đồng ý khoản phí bị khấu trừ

Ngân hàng cần xác định khoản phí do ngân hàng nào thu và căn cứ nào cho phép khấu trừ. Ngân hàng gửi chỉ có thể tra soát hoặc yêu cầu hoàn phí với đối tác theo quy trình; không được tự ghi Có bổ sung cho người hưởng nếu chưa có căn cứ hạch toán/chi trả. Nếu ngân hàng nhận thu phí theo điều khoản tài khoản, khiếu nại cần được xử lý theo hồ sơ chấp thuận và biểu phí của ngân hàng nhận.

## 6. Trạng thái chuyển tiền và thời điểm xác định số tiền nhận

Chuyển tiền liên ngân hàng có nhiều mốc. “Đã gửi”, “đã nhận tại hệ thống thanh toán”, “đã quyết toán liên ngân hàng” và “đã ghi Có người hưởng” không đồng nghĩa. Tương tự, phí được tính, được giữ và đã thu là các trạng thái khác nhau.

| Trạng thái | Ý nghĩa | Xử lý phí và số tiền |
|---|---|---|
| `CREATED` | Khách hàng mới tạo lệnh | Có thể ước tính phí; chưa ghi nhận đã thu |
| `PENDING_AUTH` / `PENDING_APPROVAL` | Chờ xác thực/phê duyệt | Chỉ giữ tiền/phí nếu điều khoản cho phép; từ chối/hết hạn xử lý giải phóng |
| `ACCEPTED` | Ngân hàng gửi chấp nhận lệnh | Chốt phương án phí và phiên bản biểu phí; kiểm tra số dư/hạn mức |
| `DEBITED` | Tài khoản người gửi đã bị ghi Nợ | Xác định tiền gốc và phí đã ghi Nợ; chưa mặc nhiên chứng minh người hưởng đã nhận |
| `SENT` / `SUBMITTED` | Lệnh đã gửi sang hệ thống thanh toán | Theo dõi mã tham chiếu; phí trung gian có thể chưa rõ |
| `ACKNOWLEDGED` | Hệ thống/đối tác xác nhận nhận lệnh | Chưa nhất thiết là đã quyết toán hoặc ghi Có người hưởng |
| `SETTLED` | Nghĩa vụ thanh toán giữa các thành viên đã được quyết toán theo quy tắc hệ thống | Đối chiếu số tiền quyết toán và các khoản phí liên quan; vẫn cần xác nhận ghi Có nếu trạng thái sản phẩm yêu cầu |
| `CREDITED` | Ngân hàng nhận đã ghi Có tài khoản người hưởng | Xác định số tiền thực ghi Có và phí thu tại ngân hàng nhận |
| `COMPLETED` | Đạt trạng thái hoàn tất theo định nghĩa sản phẩm | Đóng nghĩa vụ xử lý; lưu số tiền cuối và các khoản phí |
| `RETURNED` / `REJECTED` | Lệnh bị từ chối hoặc tiền được trả lại | Xử lý hoàn trả, phí và chênh lệch theo nguyên nhân/điều khoản |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa xác định kết quả cuối | Không gửi lệnh mới; tra cứu mã tham chiếu, giữ trạng thái và đối soát |

### 6.1. Phí dự kiến, phí đã giữ và phí đã thu

Phí hiển thị khi khách hàng lập lệnh có thể chỉ là mức dự kiến. Khi lệnh được chấp nhận, ngân hàng có thể giữ tiền cho phí. Chỉ khi bút toán ghi Nợ và tài khoản đối ứng được ghi nhận, phí mới được coi là đã thu. Nếu lệnh bị từ chối, phí giữ phải được giải phóng, trừ phí từ chối riêng được công bố và có căn cứ.

### 6.2. Giao dịch chưa rõ kết quả

Nếu ngân hàng gửi timeout sau khi đã gửi lệnh, không thể kết luận lệnh thất bại. Ngân hàng cần tra cứu mã giao dịch nội bộ và mã tham chiếu hệ thống thanh toán, xác định đã ghi Nợ chưa, tiền đang ở tài khoản thanh toán/trung gian nào và ngân hàng nhận đã ghi Có chưa.

Trong trạng thái chưa rõ, không thu phí lần hai và không tạo lệnh chuyển mới bằng mã khác để thử lại. Nếu giao dịch gốc đã được thanh toán, retry cùng mã phải trả kết quả cũ. Nếu lệnh bị từ chối cuối cùng, xử lý giải phóng tiền và phí theo điều khoản. Nếu tiền được trả lại, ghi nhận giao dịch hoàn trả và xử lý phí theo quy tắc riêng.

## 7. Tác động lên số dư và bút toán ở hai ngân hàng

Chuyển tiền liên ngân hàng làm giảm nghĩa vụ tiền gửi của ngân hàng gửi đối với khách hàng và làm tăng nghĩa vụ thanh toán/giảm tài sản thanh toán của ngân hàng gửi. Ngân hàng nhận ghi nhận khoản phải thu/tiền quyết toán và tăng nghĩa vụ tiền gửi đối với người hưởng, đồng thời có thể ghi nhận phí nhận tiền.

Tài khoản kế toán cụ thể phụ thuộc hệ thống thanh toán, mô hình quyết toán, tài khoản Nostro/Vostro, tài khoản thanh toán tại ngân hàng trung ương hoặc tài khoản clearing của ngân hàng. Các bút toán dưới đây chỉ minh họa nguyên tắc, không thay thế sơ đồ tài khoản của từng ngân hàng.

### 7.1. Người gửi chịu phí ngân hàng gửi

Khách hàng chuyển 10.000.000 đồng, ngân hàng gửi thu phí 10.000 đồng riêng; không có phí trung gian/ngân hàng nhận. Bút toán minh họa tại ngân hàng gửi:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng bên gửi | 10.010.000 |  |
| Tiền thanh toán liên ngân hàng/clearing phải trả |  | 10.000.000 |
| Thu nhập phí dịch vụ |  | 10.000 |
| **Tổng** | **10.010.000** | **10.010.000** |

Ngân hàng gửi bị ghi Nợ khách hàng tổng 10.010.000 đồng; nghĩa vụ thanh toán gốc là 10.000.000 đồng; phí 10.000 đồng được ghi nhận riêng. Ngân hàng nhận ghi Nợ tài khoản thanh toán/clearing phải thu 10.000.000 đồng và ghi Có tiền gửi người hưởng 10.000.000 đồng nếu không thu phí nhận.

### 7.2. Ngân hàng nhận khấu trừ phí từ tiền đến

Giả sử ngân hàng nhận nhận được 10.000.000 đồng và có căn cứ thu phí 15.000 đồng bằng cách khấu trừ từ tiền chuyển. Bút toán minh họa tại ngân hàng nhận:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền thanh toán liên ngân hàng/clearing phải thu | 10.000.000 |  |
| Tiền gửi khách hàng bên nhận |  | 9.985.000 |
| Thu nhập phí dịch vụ |  | 15.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

Người hưởng nhận ròng 9.985.000 đồng. Hồ sơ cần ghi rõ phí 15.000 đồng do ngân hàng nhận thu, căn cứ áp dụng và cách khấu trừ. Nếu điều khoản yêu cầu ghi Có đủ rồi thu riêng, ngân hàng nhận phải hạch toán hai sự kiện tương ứng thay vì khấu trừ vào tiền gốc.

### 7.3. Ngân hàng trung gian khấu trừ phí

Nếu tiền đi qua ngân hàng trung gian, khoản tiền chuyển có thể bị khấu trừ trước khi đến ngân hàng nhận. Ví dụ lệnh 10.000.000 đồng, ngân hàng trung gian khấu trừ 20.000 đồng, ngân hàng nhận không thu phí. Ngân hàng nhận chỉ nhận 9.980.000 đồng và có thể ghi Có người hưởng số tiền đó nếu quy tắc tuyến thanh toán cho phép khấu trừ trực tiếp.

Ngân hàng gửi cần đối chiếu số tiền đã chuyển ra với số tiền ngân hàng trung gian xác nhận đã chuyển tiếp, cùng mã tham chiếu và chứng từ phí. Không tự ghi nhận 20.000 đồng là thu nhập phí của ngân hàng gửi; khoản này thuộc đơn vị thu theo chứng từ/đối soát tương ứng.

### 7.4. Người gửi chịu phí riêng và người hưởng nhận đủ

Nếu thỏa thuận/tuyến thanh toán cho phép người gửi trả cả phí ngân hàng gửi, phí trung gian và phí ngân hàng nhận, ngân hàng có thể thu các khoản đó riêng từ người gửi hoặc thanh toán thay theo cơ chế đã công bố. Khi đó tiền gốc đến ngân hàng nhận có thể vẫn là 10.000.000 đồng. Tuy nhiên, phạm vi phí phải được xác định và có căn cứ; không mặc nhiên áp dụng cho mọi tuyến.

### 7.5. Đảo và hoàn trả

Nếu giao dịch bị từ chối sau khi ngân hàng gửi đã ghi Nợ, ngân hàng phải nhận kết quả trả tiền hoặc căn cứ xác nhận nghĩa vụ hoàn trả trước khi ghi Có lại khách hàng theo mô hình sản phẩm. Bút toán hoàn trả phải liên kết giao dịch gốc. Phí có thể được hoàn toàn bộ, một phần hoặc giữ lại nếu điều khoản cho phép; cần tách phí của ngân hàng gửi với phí đã bị ngân hàng trung gian/ngân hàng nhận khấu trừ.

Không ghi Có lại toàn bộ `P` nếu số tiền thực nhận về ít hơn do phí hoặc chênh lệch tỷ giá, trừ khi ngân hàng có nghĩa vụ bù phần chênh lệch. Nếu ngân hàng cam kết người gửi nhận lại đủ, phần thiếu phải được xử lý bằng khoản bù/hoàn riêng có căn cứ.

## 8. Ví dụ tổng hợp về số tiền người hưởng thực nhận

### 8.1. Chuyển nội địa, người gửi chịu phí ngân hàng gửi

Khách hàng chuyển 5.000.000 đồng. Ngân hàng gửi thu phí 5.000 đồng riêng; ngân hàng nhận không thu phí. Giao dịch thành công:

| Khoản mục | Số tiền |
|---|---:|
| Người gửi bị ghi Nợ | 5.005.000 đồng |
| Tiền gốc chuyển liên ngân hàng | 5.000.000 đồng |
| Người hưởng được ghi Có | 5.000.000 đồng |
| Phí ngân hàng gửi | 5.000 đồng |

### 8.2. Chuyển quốc tế theo phương án chia sẻ phí

Giả sử người gửi chuyển 1.000 USD, ngân hàng gửi thu 10 USD riêng, ngân hàng trung gian khấu trừ 15 USD và ngân hàng nhận khấu trừ 10 USD từ tiền đến. Không có quy đổi ngoại tệ:

| Khoản mục | Số tiền |
|---|---:|
| Người gửi bị ghi Nợ | 1.010 USD |
| Tiền gốc khởi tạo chuyển | 1.000 USD |
| Phí ngân hàng trung gian | 15 USD |
| Phí ngân hàng nhận | 10 USD |
| Người hưởng thực nhận | 975 USD |

Ví dụ này mô tả trường hợp các khoản phí trung gian và nhận tiền được khấu trừ vào gốc. Thực tế phải theo chỉ thị phí và tuyến thanh toán đã chấp thuận.

### 8.3. Người hưởng cần nhận đủ 1.000 USD

Nếu ngân hàng biết chắc phí trung gian là 15 USD và phí ngân hàng nhận là 10 USD, số tiền gộp cần gửi theo giả định phí khấu trừ từ gốc là 1.025 USD. Nếu ngân hàng gửi còn thu phí 10 USD riêng, tổng ghi Nợ người gửi là 1.035 USD. Nếu phí trung gian biến động hoặc không thể biết trước, ngân hàng phải nêu rõ đây là ước tính và không cam kết người hưởng nhận đủ 1.000 USD trừ khi có cơ chế bù phí được hỗ trợ.

## 9. Ngoại lệ và cách xử lý

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Người gửi chọn chịu phí nhưng người hưởng vẫn bị khấu trừ | Thông tin phạm vi phí không rõ hoặc có phí ngoài cam kết | Xác định đơn vị thu, điều khoản và tuyến; tra soát hoặc bù phí nếu thuộc cam kết của ngân hàng |
| Người hưởng nhận ít hơn số tiền dự kiến | Phí trung gian, phí nhận hoặc tỷ giá khác dự kiến | Đối chiếu từng chặng, bảng phí, tỷ giá và ngày giá trị; giải thích số tiền ròng |
| Phí ngân hàng nhận bị thu hai lần | Vừa khấu trừ tiền gốc vừa ghi Nợ phí riêng | Đối chiếu mã nghĩa vụ phí và bút toán; hoàn phần thu trùng bằng giao dịch riêng |
| Biểu phí thay đổi sau khi lệnh được chấp nhận | Thu sai phiên bản phí | Tra phiên bản đã chốt; điều chỉnh/hoàn phí nếu áp dụng sai |
| Lệnh đã ghi Nợ nhưng ngân hàng nhận chưa ghi Có | Tiền đang ở clearing/trung gian hoặc kết quả chưa rõ | Tra cứu mã tham chiếu, đối chiếu tài khoản thanh toán; không gửi lệnh mới |
| Ngân hàng nhận ghi Có nhưng ngân hàng gửi chưa nhận xác nhận | Phản hồi bị mất hoặc đồng bộ chậm | Tra cứu theo mã giao dịch; cập nhật trạng thái từ kết quả đã xác nhận |
| Phí trung gian chưa rõ | Không xác định được số tiền ròng cuối cùng | Giữ trạng thái tra soát, lấy chứng từ đối tác; không tự gán phí cho ngân hàng gửi/nhận |
| Người hưởng nhận sai đồng tiền | Quy đổi theo tài khoản nhận hoặc thông tin lệnh không rõ | Kiểm tra đồng tiền lệnh, đồng tiền thanh toán, tỷ giá và chấp thuận; xử lý điều chỉnh/hoàn trả nếu sai |
| Tỷ giá tại chặng nhận khác tỷ giá dự kiến | Thời điểm quy đổi khác hoặc ngân hàng nhận áp dụng tỷ giá riêng | Tra quy tắc tỷ giá, thời điểm và bảng quy đổi; tách chênh lệch tỷ giá khỏi phí |
| Giao dịch bị trả lại nhưng phí không được hoàn | Điều khoản hoàn phí hoặc phí trung gian chưa rõ | Phân loại phí từng ngân hàng; hoàn theo chính sách/cam kết, tra soát phần phí đối tác nếu có căn cứ |
| Số tiền quyết toán khác số tiền lệnh | Khấu trừ, phí, tỷ giá hoặc sai lệch dữ liệu | Đối chiếu từng chặng; không tự điều chỉnh số tiền ghi Có mà không có tham chiếu |
| Hai lệnh giống số tiền và người hưởng bị gộp | Giao dịch độc lập bị nhầm là retry | Dựa trên mã lệnh/khóa idempotency và bằng chứng khách hàng xác nhận; xử lý riêng |

## 10. Retry cùng lệnh và hai lệnh chuyển tiền độc lập

Chuyển tiền liên ngân hàng có thể timeout sau khi ngân hàng gửi đã ghi Nợ hoặc đã gửi lệnh sang hệ thống thanh toán. Khi đó, khách hàng có thể bấm gửi lại. Ngân hàng phải phân biệt retry của cùng lệnh với một lệnh mới được khách hàng chủ động tạo.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã lệnh/khóa idempotency | Cùng mã lệnh và khóa ban đầu | Hai mã/khóa riêng |
| Nội dung | Phải khớp dữ liệu đã lưu: tài khoản, người hưởng, số tiền, đồng tiền, chỉ thị phí | Có thể giống hoàn toàn nhưng được xác nhận độc lập |
| Phí | Dùng kết quả tính phí và nghĩa vụ phí của lệnh gốc | Tính phí riêng cho từng lệnh theo biểu phí áp dụng |
| Xử lý | Tra cứu trạng thái hiện tại, trả kết quả cũ; không tạo lệnh hoặc khoản phí thứ hai | Kiểm tra số dư/hạn mức/phê duyệt và xử lý từng lệnh riêng |
| Tác động | Tối đa một lần ghi Nợ gốc và một nghĩa vụ phí cho cùng lệnh | Có thể có hai lần ghi Nợ và hai nghĩa vụ phí nếu cả hai lệnh thành công |

### 10.1. Ví dụ retry cùng lệnh

Khách hàng gửi lệnh `IBT-1001` chuyển 20.000.000 đồng, người gửi chịu phí ngân hàng gửi 10.000 đồng. Ngân hàng đã ghi Nợ 20.010.000 đồng và gửi lệnh đi, nhưng phản hồi từ hệ thống thanh toán bị timeout. Ứng dụng gửi lại cùng `IBT-1001` và cùng khóa idempotency.

Ngân hàng phải tra cứu trạng thái lệnh cũ, giữ nguyên mã tham chiếu, trả kết quả hiện có và không ghi Nợ thêm 20.010.000 đồng. Phí 10.000 đồng không được tính/thu lần hai. Nếu lệnh đã được thanh toán, tiếp tục cập nhật trạng thái; nếu bị từ chối cuối, xử lý hoàn trả và phí theo điều khoản; nếu chưa rõ, tiếp tục tra soát.

Nếu cùng khóa idempotency được gửi lại nhưng thay người hưởng, số tiền, đồng tiền hoặc chỉ thị phí, hệ thống phải phát hiện xung đột và từ chối xử lý như lệnh cũ.

### 10.2. Ví dụ hai lệnh độc lập cùng trừ một tài khoản

Khách hàng chủ động tạo hai lệnh riêng `IBT-2001` và `IBT-2002`, mỗi lệnh chuyển 20.000.000 đồng cho cùng một người hưởng và cùng chọn người gửi chịu phí 10.000 đồng. Hai lệnh có xác nhận riêng và đều đủ điều kiện. Nếu cả hai thành công, tài khoản nguồn bị ghi Nợ tổng 40.020.000 đồng; người hưởng được ghi Có tổng 40.000.000 đồng nếu không có phí ở chặng nhận/trung gian.

Không gộp hai lệnh thành một vì số tiền và người hưởng giống nhau. Ngược lại, không tạo thêm lần ghi Nợ hoặc phí khi một lệnh duy nhất được gửi lại do timeout.

### 10.3. Định danh nghĩa vụ phí

Mỗi lệnh cần có mã nghĩa vụ phí liên kết với mã lệnh, phiên bản biểu phí, bên chịu phí, đơn vị thu, tài khoản bị ghi Nợ, số tiền và trạng thái. Khi retry, ngân hàng tra cứu cả giao dịch chuyển và nghĩa vụ phí. Nếu lệnh đã hoàn tất nhưng phí chưa thu do lỗi, tiếp tục thu đúng nghĩa vụ đã lưu; không tạo một nghĩa vụ phí mới.

## 11. Đối soát số tiền và phí giữa các ngân hàng

Đối soát phải xác định được tiền đi qua từng chặng, phí nào bị khấu trừ, ngân hàng nào thu và người hưởng thực nhận bao nhiêu. Không chỉ so sánh số tiền lệnh với số tiền ghi Có rồi kết luận phần chênh lệch là phí.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Lệnh khách hàng | Số tiền, đồng tiền, người hưởng, ngân hàng nhận, chỉ thị phí, tài khoản nguồn và chấp thuận |
| Hồ sơ ngân hàng gửi | Số tiền ghi Nợ, phí đã thu/giữ, mã giao dịch và phiên bản biểu phí |
| Thông điệp thanh toán | Mã tham chiếu, số tiền gửi, đồng tiền, trạng thái và dữ liệu từng chặng |
| Báo cáo hệ thống thanh toán | Số tiền quyết toán, ngày giá trị, trạng thái thành viên và khoản điều chỉnh |
| Ngân hàng trung gian | Phí khấu trừ, đồng tiền, chứng từ phí và số tiền chuyển tiếp |
| Ngân hàng nhận | Số tiền nhận, phí nhận, tỷ giá, số tiền ghi Có và thời điểm ghi sổ |
| Sổ phụ/sổ cái | Bút toán Nợ/Có, tài khoản thanh toán, tài khoản trung gian, thu nhập phí và thuế |
| Tra soát/hoàn trả | Kết quả xác minh, số tiền trả lại, phí hoàn/không hoàn và tham chiếu giao dịch gốc |

### 11.1. Đối soát theo công thức phân bổ

Với giao dịch cùng đồng tiền, có thể kiểm tra quan hệ tổng quát:

\[
\text{Số tiền quyết toán đầu tuyến} = \text{Số tiền ghi Có người hưởng} + \text{Các khoản khấu trừ từ gốc} + \text{Chênh lệch được giải thích}
\]

Phí thu riêng từ người gửi không được cộng vào khoản khấu trừ từ gốc. Phí trung gian cần có chứng từ hoặc dữ liệu đối tác. Nếu có ngoại tệ, phải quy đổi từng khoản theo tỷ giá và thời điểm được xác định; không cộng trực tiếp các số tiền khác đồng tiền.

### 11.2. Các sai lệch cần phát hiện

- Số tiền ngân hàng gửi đã ghi Nợ nhưng không có thông điệp/ tham chiếu thanh toán tương ứng.
- Hệ thống thanh toán báo quyết toán nhưng ngân hàng nhận chưa ghi Có và chưa có trạng thái chờ hợp lệ.
- Ngân hàng nhận ghi Có số tiền thấp hơn nhưng không có khoản phí/tỷ giá/điều chỉnh giải thích.
- Phí trung gian bị khấu trừ nhưng không có dữ liệu/chứng từ xác định đơn vị thu.
- Phí ngân hàng nhận bị ghi Nợ riêng và đồng thời khấu trừ từ tiền đến.
- Người gửi chịu phí theo cam kết nhưng người hưởng vẫn bị khấu trừ khoản thuộc phạm vi cam kết.
- Phí đã được tính nhưng chưa thu, hoặc đã thu nhưng chưa có bút toán đối ứng.
- Một lệnh bị retry tạo hai mã tham chiếu hoặc hai lần ghi Nợ.
- Hai lệnh độc lập bị gộp thành một giao dịch và một khoản phí.
- Giao dịch bị trả lại nhưng tiền hoàn về không khớp số tiền đã ghi Nợ, phí và tỷ giá.
- Ngày giá trị hoặc tỷ giá ở các chặng không khớp quy tắc sản phẩm.

### 11.3. Xử lý giao dịch chưa rõ kết quả

Khi chưa xác định được tiền đã đến ngân hàng nhận hay chưa, ngân hàng gửi phải giữ mã lệnh và mã tham chiếu ban đầu, tra cứu hệ thống thanh toán, đối chiếu tài khoản clearing/Nostro và yêu cầu tra soát đối tác theo quy trình. Không gửi lệnh mới với mã khác chỉ để thử lại. Không hoàn tiền cho khách hàng chỉ dựa trên timeout nếu chưa có bằng chứng lệnh không được thanh toán hoặc tiền đã quay về.

Khi đã xác nhận số tiền người hưởng nhận thấp hơn, cần phân loại từng khoản: phí ngân hàng gửi, phí trung gian, phí ngân hàng nhận, tỷ giá, thuế hoặc sai lệch. Nếu ngân hàng gửi có nghĩa vụ bù phần thiếu theo cam kết, tạo giao dịch bù/hoàn riêng có tham chiếu. Nếu khoản khấu trừ đúng điều khoản, giải thích và cung cấp thông tin trong phạm vi được phép.

## 12. Tải cao, độ trễ và tính đúng số dư

Trong giờ cao điểm, cuối ngày hoặc các đợt thanh toán lương, nhiều lệnh liên ngân hàng có thể được gửi đồng thời. Ngân hàng phải duy trì tính đúng của số dư nguồn, phí, số tiền quyết toán và trạng thái người hưởng trong khi đáp ứng thời gian xử lý.

### 12.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận, xác thực và phê duyệt lệnh.
- Thời gian tính phí, hiển thị tổng tiền ghi Nợ và số tiền dự kiến người hưởng nhận.
- Thời gian kiểm tra số dư/hạn mức và ghi Nợ tài khoản nguồn.
- Thời gian gửi lệnh, nhận xác nhận và quyết toán tại hệ thống thanh toán.
- Thời gian xử lý của ngân hàng trung gian và ngân hàng nhận.
- Thời gian ghi Có người hưởng và cập nhật trạng thái cuối.
- Thời gian đối soát phí, tỷ giá và xử lý lệnh `UNKNOWN`.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh, loại chuyển tiền, đồng tiền và tuyến thanh toán. Phản hồi “đã gửi lệnh” khác “đã quyết toán”; “đã quyết toán” cũng có thể khác “đã ghi Có người hưởng”. Giao diện phải thể hiện đúng trạng thái và không hứa thời gian ghi Có vượt quá cam kết của tuyến.

### 12.2. Tính đúng số dư và phí khi xử lý đồng thời

- Kiểm tra số dư khả dụng phải bao gồm tiền chuyển, phí người gửi chịu và các khoản thu liên quan được xác định.
- Mỗi lệnh chỉ có một lần ghi Nợ gốc và một nghĩa vụ phí cho cùng khóa idempotency.
- Hai lệnh độc lập phải được kiểm tra riêng trên số dư đã cập nhật; không sử dụng cùng số dư cũ để chấp nhận vượt số dư/hạn mức.
- Phí bị khấu trừ từ tiền gốc phải được phản ánh trong số tiền quyết toán và số tiền ghi Có; không thu thêm lần nữa từ tài khoản người hưởng.
- Phí thu riêng phải có bút toán riêng và kiểm tra số dư/quyền thu ở đúng tài khoản.
- Chuyển đổi ngoại tệ phải lưu tỷ giá, thời điểm và quy tắc làm tròn; không trộn số tiền khác đồng tiền.
- Khi giao dịch `UNKNOWN`, không giải phóng khoản giữ hoặc thu lại phí trước khi tra cứu kết quả.
- Bút toán ở ngân hàng gửi, ngân hàng nhận và tài khoản trung gian phải đối chiếu được theo mã tham chiếu và ngày giá trị.

### 12.3. Đối soát trong ngày và cuối ngày

Không chờ đến cuối ngày mới tra soát lệnh giá trị lớn hoặc lệnh quá thời hạn xử lý. Cuối ngày cần tổng hợp số lệnh đã gửi, đã quyết toán, đã ghi Có, bị từ chối, bị trả lại và chưa rõ; đồng thời đối chiếu tổng tiền, phí từng bên, thuế, tỷ giá và số dư các tài khoản thanh toán/trung gian.

Danh sách ngoại lệ phải có mã lệnh, mã tham chiếu, số tiền gốc, phí dự kiến/đã thu, chỉ thị phí, đồng tiền, trạng thái từng chặng, số tiền người hưởng thực nhận nếu đã có, tuổi ngoại lệ và đơn vị phụ trách. Không kết luận phí đã thu chỉ từ bảng tính phí; cần có bút toán. Không kết luận người hưởng đã nhận tiền chỉ từ xác nhận ngân hàng gửi đã chuyển lệnh.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Chuyển nội địa 10.000.000 đồng, người gửi chịu phí ngân hàng gửi 10.000 đồng thu riêng | Người gửi bị ghi Nợ 10.010.000 đồng; người hưởng nhận đủ 10.000.000 đồng nếu không có khoản khấu trừ khác |
| AC-02 | Người hưởng chịu phí 15.000 đồng bị khấu trừ từ tiền đến 10.000.000 đồng | Người hưởng được ghi Có 9.985.000 đồng; phí 15.000 đồng có căn cứ và được ghi nhận đúng đơn vị thu |
| AC-03 | Người hưởng chịu phí bằng cách thu riêng sau khi ghi Có đủ tiền | Có dòng ghi Có tiền đến và dòng ghi Nợ phí riêng; không khấu trừ phí lần nữa từ gốc |
| AC-04 | Phí được chia sẻ giữa người gửi và người hưởng | Phân bổ đúng từng khoản theo chỉ thị; tổng phí và số tiền ròng được giải thích đầy đủ |
| AC-05 | Người gửi chọn phương án người hưởng nhận đủ số tiền | Hiển thị tổng tiền ghi Nợ và phạm vi phí được bao gồm; không cam kết vượt quá tuyến/phạm vi hỗ trợ |
| AC-06 | Phí trung gian chưa thể xác định chính xác trước khi gửi | Hiển thị rõ khoản ước tính/không xác định và khả năng ảnh hưởng số tiền nhận; không trình bày như phí chắc chắn |
| AC-07 | Chuyển tiền quốc tế theo chỉ thị `OUR` trên tuyến hỗ trợ | Áp dụng đúng phạm vi phí đã cam kết; nếu phát sinh ngoại lệ, có cơ chế tra soát/bù theo điều khoản |
| AC-08 | Chuyển tiền theo chỉ thị `SHA` hoặc `BEN` trên tuyến hỗ trợ | Phân bổ phí đúng chỉ thị; số tiền người hưởng thực nhận phản ánh khoản bị khấu trừ |
| AC-09 | Biểu phí thay đổi sau khi lệnh được chấp nhận | Lệnh áp dụng phiên bản biểu phí theo mốc hiệu lực đã quy định; không tự tính lại hồi tố |
| AC-10 | Lệnh chuyển khác đồng tiền tài khoản nguồn | Lưu tỷ giá, thời điểm, đồng tiền và số tiền quy đổi; tổng tiền ghi Nợ khớp quy tắc đã chấp thuận |
| AC-11 | Ngân hàng nhận quy đổi sang đồng tiền tài khoản người hưởng | Số tiền ghi Có được tính theo tỷ giá/thời điểm của ngân hàng nhận; chênh lệch tỷ giá tách khỏi phí |
| AC-12 | Giao dịch có phí và thuế | Tách phí, thuế và khoản thu khác; bút toán vào đúng tài khoản đối ứng |
| AC-13 | Ngân hàng gửi đã ghi Nợ nhưng lệnh timeout sau khi gửi | Trạng thái `UNKNOWN`; tra cứu mã tham chiếu; không tạo lệnh mới hoặc ghi Nợ lần hai |
| AC-14 | Retry cùng mã lệnh/khóa idempotency sau khi giao dịch đã được xử lý | Trả kết quả cũ; không ghi Nợ, thu phí hoặc tạo mã thanh toán mới lần hai |
| AC-15 | Cùng khóa idempotency nhưng thay số tiền, người hưởng, đồng tiền hoặc chỉ thị phí | Phát hiện xung đột nội dung; không sửa lệnh gốc hoặc áp dụng phí mới lên lệnh cũ |
| AC-16 | Khách hàng chủ động tạo hai lệnh riêng cùng số tiền và người hưởng | Hai lệnh có mã riêng, được kiểm tra số dư/hạn mức và tính phí riêng; nếu thành công thì ghi nhận hai lần |
| AC-17 | Ngân hàng trung gian khấu trừ phí từ tiền chuyển | Số tiền ngân hàng nhận khớp số tiền gốc trừ khoản phí có chứng từ; phí không bị ghi nhận nhầm là thu nhập ngân hàng gửi |
| AC-18 | Ngân hàng nhận thu phí từ người hưởng | Có căn cứ tài khoản/biểu phí; thể hiện khấu trừ từ gốc hoặc ghi Nợ riêng theo đúng phương án |
| AC-19 | Người hưởng nhận ít hơn số tiền dự kiến | Có dữ liệu từng chặng, phí, tỷ giá và ngày giá trị để giải thích chênh lệch; có mã tra soát nếu chưa rõ |
| AC-20 | Lệnh bị từ chối cuối cùng trước khi ghi Có người hưởng | Xử lý hoàn trả/giải phóng theo trạng thái; phí được hoàn/giữ theo điều khoản và có bút toán riêng |
| AC-21 | Giao dịch đã ghi Nợ nhưng tiền được trả lại sau đó | Ghi nhận hoàn trả/đảo có tham chiếu gốc; số tiền hoàn và phí khớp số tiền thực nhận/ nghĩa vụ hoàn |
| AC-22 | Phí ngân hàng nhận bị khấu trừ và đồng thời ghi Nợ riêng | Phát hiện thu trùng; hoàn phần thu sai bằng giao dịch riêng và giữ lịch sử |
| AC-23 | Người gửi chịu phí theo cam kết nhưng người hưởng bị khấu trừ khoản thuộc phạm vi cam kết | Tạo ngoại lệ, xác định ngân hàng thu và xử lý bù/hoàn theo điều khoản |
| AC-24 | Đối soát thấy tiền đã quyết toán nhưng chưa ghi Có người hưởng | Tra cứu tại ngân hàng nhận; không kết luận giao dịch thất bại và không gửi lệnh thay thế |
| AC-25 | Đối soát thấy phí đã tính nhưng chưa có bút toán thu | Phân biệt phí dự kiến/đang giữ/chưa thu; không báo đã thu khi chưa ghi sổ |
| AC-26 | Tải cao với nhiều lệnh từ cùng tài khoản nguồn | Số dư/hạn mức được kiểm tra nhất quán; không chấp nhận vượt số dư do xử lý đồng thời |
| AC-27 | Tải cao có nhiều retry cùng mã lệnh | Mỗi lệnh chỉ có một lần ghi Nợ và một nghĩa vụ phí; p95/p99 đạt mục tiêu theo kênh/tuyến |
| AC-28 | Cuối ngày còn lệnh `UNKNOWN` | Có danh sách mã lệnh/tham chiếu, phí, trạng thái từng chặng, tuổi ngoại lệ và đơn vị phụ trách; không tự kết luận thành công/thất bại |
| AC-29 | Đối soát tổng tiền và phí cuối ngày | Tổng ghi Nợ, tiền quyết toán, ghi Có người hưởng, phí từng ngân hàng, thuế và chênh lệch tỷ giá khớp hoặc có ngoại lệ giải thích được |

### Checklist dữ liệu cần có để tra soát số tiền thực nhận

- Mã lệnh, khóa idempotency, mã giao dịch nội bộ và mã tham chiếu thanh toán.
- CIF/tài khoản người gửi, tên người hưởng, tài khoản và ngân hàng nhận.
- Số tiền lệnh, đồng tiền lệnh, số tiền ghi Nợ và đồng tiền tài khoản nguồn.
- Chỉ thị phí, bên chịu phí, đơn vị thu và phương thức thu/khấu trừ.
- Phí ngân hàng gửi, phí trung gian, phí ngân hàng nhận, thuế và các khoản thu khác.
- Số tiền gửi đi, số tiền quyết toán từng chặng và số tiền thực ghi Có người hưởng.
- Tỷ giá, thời điểm quy đổi, đồng tiền trước/sau quy đổi, ngày giá trị và quy tắc làm tròn.
- Phiên bản biểu phí, bằng chứng chấp thuận và nội dung đã hiển thị cho khách hàng.
- Trạng thái lệnh, thời điểm ghi Nợ/Có, xác nhận của hệ thống thanh toán và ngân hàng nhận.
- Bút toán Nợ/Có, tài khoản clearing/Nostro/Vostro/trung gian, tài khoản phí và thuế.
- Lịch sử retry, từ chối, hủy, hoàn trả, hoàn phí, tra soát và kết quả đối soát.

Khi các dữ liệu này liên kết đầy đủ, ngân hàng có thể giải thích số tiền ghi trên lệnh đã đi qua những chặng nào, ngân hàng nào thu phí, có quy đổi ngoại tệ hay không và vì sao người hưởng nhận số tiền cuối cùng khác số tiền lệnh. Retry cùng lệnh không được tạo thêm lần ghi Nợ hoặc nghĩa vụ phí; hai lệnh độc lập vẫn được xử lý riêng và đối soát theo từng mã tham chiếu.
