# Phân tích biên với hai giá trị hoặc ba giá trị quanh điểm chuyển

Lỗi thường tập trung ở nơi một điều kiện đổi từ không thỏa mãn sang thỏa mãn, hoặc từ một cách xử lý sang cách xử lý khác. Ví dụ, số lượng đặt hàng tối thiểu là 1, dung lượng tệp tối đa là 10 MB, tài khoản được phép thử sai mật khẩu tối đa 5 lần, hoặc voucher hết hạn tại một thời điểm xác định. Kiểm tra một giá trị ở giữa miền hợp lệ thường không phát hiện được lỗi so sánh như dùng lớn hơn thay vì lớn hơn hoặc bằng, lệch một đơn vị hoặc xử lý sai thời điểm chuyển tiếp.

**Phân tích giá trị biên (Boundary Value Analysis – BVA)** tập trung vào các giá trị nằm tại ranh giới giữa những lớp tương đương và các giá trị sát ranh giới. Hai cách chọn phổ biến là **BVA hai giá trị (2-value BVA)** và **BVA ba giá trị (3-value BVA)**. Cả hai đều nhắm đến điểm chuyển, nhưng khác nhau ở số vị trí được lấy quanh mỗi biên. BVA hai giá trị chọn một giá trị ở mỗi phía của biên; BVA ba giá trị chọn thêm một giá trị lân cận ở phía còn lại để kiểm tra cả hai hướng sát điểm chuyển.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc chọn đúng hai hay ba giá trị giúp cân bằng độ bao phủ, chi phí và rủi ro. Người thiết kế cần xác định biên chính xác, độ phân giải của miền dữ liệu, quy tắc bao gồm hay loại trừ giá trị biên và kết quả mong đợi cho từng giá trị. Không thể chọn giá trị sát biên một cách đáng tin cậy nếu yêu cầu chưa định nghĩa rõ giới hạn hoặc đơn vị đo.

## 1. Điểm chuyển và giá trị biên là gì?

Một **điểm chuyển (boundary)** là vị trí mà hành vi hoặc tính hợp lệ thay đổi giữa hai miền dữ liệu. Một miền có thể được xác định bằng khoảng số, độ dài chuỗi, ngày giờ, dung lượng, số lần thao tác hoặc một điều kiện nghiệp vụ.

Ví dụ, nếu hệ thống chấp nhận số lượng nguyên từ 1 đến 99:

- Giá trị nhỏ hơn 1 thuộc lớp không hợp lệ.
- Giá trị từ 1 đến 99 thuộc lớp hợp lệ.
- Giá trị lớn hơn 99 thuộc lớp không hợp lệ.

Hai điểm chuyển là giới hạn dưới 1 và giới hạn trên 99. Những giá trị cần chú ý nằm ngay bên dưới, tại và ngay bên trên mỗi giới hạn.

~~~text
Không hợp lệ | 1 (biên dưới) | 2 ... 98 (hợp lệ) | 99 (biên trên) | Không hợp lệ
      0      |       1       |       2 ... 98   |      99       |     100
~~~

Giá trị biên không nhất thiết chỉ là số. Ví dụ:

- Ngày bắt đầu và ngày kết thúc của một khoảng hiệu lực.
- Thời điểm ngay trước hoặc ngay tại lúc phiên đăng nhập hết hạn.
- Chuỗi có độ dài tối đa 100 ký tự.
- Tệp có kích thước tối đa 10 MB.
- Tài khoản được phép thử sai mật khẩu 5 lần.
- Số lượng mặt hàng tối đa trong một đơn.
- Mức tiền tối thiểu để được miễn phí vận chuyển.

Điểm chung là tại biên có sự thay đổi trong kết quả. BVA khai thác điểm này vì lỗi thường phát sinh ở phép so sánh, phép làm tròn, chuyển đổi đơn vị hoặc cập nhật trạng thái.

## 2. Phân biệt BVA hai giá trị và ba giá trị

Hai kỹ thuật chọn số lượng giá trị khác nhau quanh mỗi điểm chuyển.

### 2.1. BVA hai giá trị

**BVA hai giá trị** chọn hai giá trị ở hai phía của một điểm chuyển: một giá trị thuộc phía này và một giá trị thuộc phía kia. Với miền số nguyên từ 1 đến 99, tại biên dưới, hai giá trị là 0 và 1; tại biên trên, hai giá trị là 99 và 100.

| Điểm chuyển | Giá trị phía không hợp lệ | Giá trị phía hợp lệ |
|---|---:|---:|
| Biên dưới | 0 | 1 |
| Biên trên | 100 | 99 |

Với biên bao gồm giá trị giới hạn, một trong hai giá trị chính là giá trị biên. Nếu biên loại trừ, giá trị tại ngưỡng nằm ở phía không hợp lệ và giá trị hợp lệ gần nhất nằm phía bên kia. Điều quan trọng là phải chọn đúng một giá trị đại diện cho mỗi phía theo quy tắc đã xác nhận.

BVA hai giá trị hữu ích khi cần kiểm tra điểm chuyển với số test case tương đối nhỏ, hoặc khi thời gian thực thi bị giới hạn nhưng vẫn cần xác minh cả hai phía của biên.

### 2.2. BVA ba giá trị

**BVA ba giá trị** chọn ba giá trị sát nhau quanh điểm chuyển: một giá trị ngay trước biên, giá trị tại biên và một giá trị ngay sau biên. Với miền số nguyên từ 1 đến 99:

| Điểm chuyển | Giá trị sát dưới | Giá trị tại biên | Giá trị sát trên |
|---|---:|---:|---:|
| Biên dưới | 0 | 1 | 2 |
| Biên trên | 98 | 99 | 100 |

Cách chọn này kiểm tra cả hai phía và giá trị biên cùng các lân cận gần nhất. Nó có thể phát hiện lỗi lệch một đơn vị hoặc lỗi mà hành vi tại giá trị biên đúng nhưng một giá trị sát phía trong lại bị xử lý sai.

### 2.3. So sánh trực tiếp

| Tiêu chí | BVA hai giá trị | BVA ba giá trị |
|---|---|---|
| Số giá trị quanh mỗi biên | 2 | 3 |
| Vị trí được chọn | Một phía mỗi bên của điểm chuyển | Sát dưới, tại biên, sát trên |
| Mục tiêu chính | Xác minh hai miền ở hai phía của biên | Xác minh chi tiết hơn vùng lân cận quanh biên |
| Số test cần thiết | Ít hơn | Nhiều hơn |
| Khả năng phát hiện lỗi | Tốt với lỗi sai phân loại qua ranh giới | Mạnh hơn với lỗi lệch một đơn vị và lỗi cục bộ sát biên |
| Khi phù hợp | Rủi ro vừa phải, miền rõ, cần tiết kiệm chi phí | Rủi ro cao, logic biên phức tạp hoặc từng có lỗi lệch biên |

Với cùng hai điểm chuyển của miền từ 1 đến 99, BVA hai giá trị cần bốn giá trị duy nhất: 0, 1, 99 và 100. BVA ba giá trị cần sáu giá trị: 0, 1, 2, 98, 99 và 100. Đây là số giá trị đầu vào; số test case thực tế có thể khác nếu một test case xác minh nhiều điều kiện độc lập hoặc nếu có nhiều cấu hình.

## 3. Xác định biên trước khi chọn giá trị

Chọn hai hay ba giá trị chỉ có ý nghĩa khi điểm chuyển đã được xác định đúng. Trước tiên cần đọc quy tắc nghiệp vụ, xác định miền dữ liệu và làm rõ cách diễn giải giới hạn.

### 3.1. Xác định giới hạn dưới và giới hạn trên

Với mỗi trường dữ liệu, ghi:

- Miền hợp lệ bắt đầu và kết thúc ở đâu.
- Giới hạn có được bao gồm hay không.
- Kiểu dữ liệu và đơn vị đo.
- Giá trị nhỏ nhất hoặc lớn nhất có thể biểu diễn.
- Có giới hạn động phụ thuộc vai trò, cấu hình hoặc dữ liệu hiện tại không.
- Hành vi khi giá trị nằm ngoài miền.

Ví dụ yêu cầu “mỗi đơn hàng có từ 1 đến 99 sản phẩm” chưa đủ nếu chưa rõ 99 là số lượng mỗi dòng hay tổng số lượng toàn đơn. Đây là hai biên khác nhau và cần được phân tích riêng.

### 3.2. Phân biệt biên bao gồm và biên loại trừ

Hai biểu thức sau có điểm chuyển khác nhau về kết quả tại chính ngưỡng:

- Số lượng **từ 1 trở lên**: giá trị 1 hợp lệ.
- Số lượng **lớn hơn 1**: giá trị 1 không hợp lệ.

Tương tự:

- Tiền hàng **không quá 500.000 đồng**: 500.000 đồng được chấp nhận.
- Tiền hàng **nhỏ hơn 500.000 đồng**: 500.000 đồng không thuộc miền được chấp nhận.

Cần chú ý các từ “ít nhất”, “tối thiểu”, “từ … trở lên”, “lớn hơn”, “không vượt quá”, “dưới”, “trước” và “đến hết”. Chúng xác định giá trị biên thuộc lớp nào. Nếu câu chữ không rõ, cần xác nhận trước khi đặt expected result.

### 3.3. Chọn đơn vị lân cận nhỏ nhất có ý nghĩa

Giá trị sát biên không phải lúc nào cũng là cộng hoặc trừ 1. Nó phụ thuộc độ phân giải của miền dữ liệu:

| Loại dữ liệu | Đơn vị lân cận cần xem xét |
|---|---|
| Số lượng nguyên | 1 đơn vị |
| Tiền tệ lưu theo đồng nguyên | 1 đồng |
| Tiền tệ có đơn vị nhỏ hơn | Đơn vị tiền tệ nhỏ nhất được hỗ trợ |
| Độ dài chuỗi | 1 ký tự hoặc 1 đơn vị ký tự theo quy tắc hệ thống |
| Kích thước tệp | Byte hoặc đơn vị nhỏ nhất được hợp đồng quy định |
| Ngày | 1 ngày |
| Thời điểm | Độ chính xác được hỗ trợ, chẳng hạn 1 giây hoặc 1 mili giây |
| Tỷ lệ phần trăm | Bước thập phân nhỏ nhất được chấp nhận |

Không nên tự chọn một epsilon tùy ý. Ví dụ, nếu số tiền được lưu theo đồng nguyên, dùng 499.999, 500.000 và 500.001 đồng là rõ ràng. Nếu số tiền hỗ trợ hai chữ số thập phân, cần chọn giá trị sát biên theo đơn vị nhỏ nhất mà hệ thống thực sự nhận và lưu.

## 4. Quy trình áp dụng BVA

Có thể dùng quy trình sau để tạo test data và test case có thể truy vết.

### Bước 1: Tìm điều kiện có ranh giới

Tìm các quy tắc có giới hạn số, độ dài, thời gian, dung lượng, tần suất hoặc phạm vi. Mỗi điều kiện có thể có một hoặc hai biên, đôi khi nhiều biên theo từng lớp.

### Bước 2: Xác định miền hợp lệ và lớp liền kề

Ghi miền hợp lệ, miền không hợp lệ ở hai phía và điều kiện bao gồm biên. Nếu miền không liên tục hoặc có nhiều lớp, xác định từng điểm chuyển riêng.

### Bước 3: Xác định độ phân giải

Chọn giá trị lân cận gần nhất có thể biểu diễn và có ý nghĩa trong miền dữ liệu. Với thời gian hoặc tiền tệ, xác định độ chính xác trước khi tạo giá trị.

### Bước 4: Chọn mức BVA hai giá trị hoặc ba giá trị

Chọn theo rủi ro và mục tiêu bao phủ. BVA hai giá trị có thể phù hợp để xác minh hai phía của biên. BVA ba giá trị phù hợp khi cần kiểm tra thêm giá trị sát phía còn lại, đặc biệt với logic so sánh hoặc tính toán dễ lệch một đơn vị.

### Bước 5: Xác định expected result cho từng giá trị

Mỗi giá trị cần kết quả cụ thể: được chấp nhận, bị từ chối, trạng thái mới, mã lỗi, thông báo hoặc tác dụng phụ. Không chỉ ghi “đúng biên” hay “ngoài biên”.

### Bước 6: Chuẩn bị tiền điều kiện và dữ liệu

Bảo đảm các điều kiện khác được giữ cố định để kết quả phản ánh đúng biên đang kiểm tra. Ví dụ, khi kiểm tra ngưỡng tiền hàng, tài khoản, trạng thái voucher, quyền và thời hạn phải đều hợp lệ.

### Bước 7: Liên kết với yêu cầu và rủi ro

Gắn mỗi test case với Requirement ID, Test Condition ID và lý do chọn mức bao phủ. Nếu biên liên quan đến tiền, quyền hoặc dữ liệu quan trọng, ghi nhận rủi ro để giải thích vì sao cần BVA ba giá trị hoặc kiểm tra bổ sung.

## 5. Ví dụ số nguyên: số lượng từ 1 đến 99

Giả sử yêu cầu xác nhận:

- Số lượng mỗi dòng hàng là số nguyên.
- Giá trị hợp lệ từ 1 đến 99, bao gồm cả hai giới hạn.
- Số lượng 0, số âm hoặc lớn hơn 99 phải bị từ chối.

### 5.1. Bộ giá trị theo BVA hai giá trị

| ID | Biên được kiểm tra | Dữ liệu | Kết quả mong đợi |
|---|---|---:|---|
| TC-QTY-2V-01 | Biên dưới | 0 | Từ chối vì nhỏ hơn giới hạn tối thiểu |
| TC-QTY-2V-02 | Biên dưới | 1 | Chấp nhận |
| TC-QTY-2V-03 | Biên trên | 99 | Chấp nhận |
| TC-QTY-2V-04 | Biên trên | 100 | Từ chối vì vượt giới hạn tối đa |

Bộ này xác minh hai phía của từng điểm chuyển. Nó không kiểm tra riêng giá trị 2 hoặc 98, vì mục tiêu của lựa chọn hai giá trị là kiểm tra mỗi phía của biên với số giá trị tối thiểu.

### 5.2. Bộ giá trị theo BVA ba giá trị

| ID | Biên được kiểm tra | Dữ liệu | Kết quả mong đợi |
|---|---|---:|---|
| TC-QTY-3V-01 | Biên dưới | 0 | Từ chối |
| TC-QTY-3V-02 | Biên dưới | 1 | Chấp nhận |
| TC-QTY-3V-03 | Biên dưới | 2 | Chấp nhận |
| TC-QTY-3V-04 | Biên trên | 98 | Chấp nhận |
| TC-QTY-3V-05 | Biên trên | 99 | Chấp nhận |
| TC-QTY-3V-06 | Biên trên | 100 | Từ chối |

Bộ ba giá trị quanh mỗi biên cho thấy hành vi ở cả phía ngoài, ngay tại giới hạn và phía trong liền kề. Nếu hệ thống từ chối 2 hoặc 98 dù hai giá trị này nằm trong miền hợp lệ, lỗi có thể nằm ở phép so sánh, phép chuẩn hóa hoặc một giới hạn phụ không được ghi trong yêu cầu.

### 5.3. Những assertion cần kiểm tra

Với mỗi trường hợp, ngoài việc xác minh chấp nhận hay từ chối, có thể kiểm tra:

- Giá trị được lưu có giữ nguyên sau khi chuẩn hóa không.
- Tổng tiền dòng hàng được tính từ đúng số lượng không.
- Thông báo lỗi gắn đúng trường nếu bị từ chối.
- Không tạo đơn hoặc giữ tồn kho khi số lượng không hợp lệ.
- Không cắt ngắn, ép kiểu hoặc tự điều chỉnh số lượng ngoài quy tắc.

Nếu API nhận số lượng là số nguyên, cần có test riêng cho chuỗi số, số thập phân, null và giá trị quá lớn. Những trường hợp đó thuộc kiểm tra kiểu dữ liệu hoặc miền biểu diễn; chúng không thay thế các giá trị biên số nguyên.

## 6. Ví dụ ngưỡng tiền: đơn hàng từ 500.000 đồng

Giả sử quy tắc đã xác nhận: voucher chỉ áp dụng khi tổng tiền hàng đủ điều kiện, sau các giảm giá trước đó và trước phí vận chuyển, đạt ít nhất 500.000 đồng. Tiền được lưu theo đơn vị đồng nguyên.

### 6.1. Hai giá trị quanh ngưỡng

| ID | Tiền hàng đủ điều kiện | Kết quả mong đợi |
|---|---:|---|
| TC-AMT-2V-01 | 499.999 đồng | Từ chối |
| TC-AMT-2V-02 | 500.000 đồng | Chấp nhận |

Hai giá trị nằm ở hai phía của điểm chuyển. Nếu điều kiện là “từ 500.000 đồng”, giá trị đúng bằng ngưỡng phải được chấp nhận.

### 6.2. Ba giá trị quanh ngưỡng

| ID | Tiền hàng đủ điều kiện | Vị trí | Kết quả mong đợi |
|---|---:|---|---|
| TC-AMT-3V-01 | 499.999 đồng | Ngay dưới ngưỡng | Từ chối |
| TC-AMT-3V-02 | 500.000 đồng | Đúng ngưỡng | Chấp nhận |
| TC-AMT-3V-03 | 500.001 đồng | Ngay trên ngưỡng | Chấp nhận |

Bộ ba này hữu ích khi có khả năng sai số do làm tròn, chuyển kiểu hoặc phép tính giảm giá. Nếu tiền có phần thập phân, phải xác định đơn vị nhỏ nhất được chấp nhận và chọn các giá trị tương ứng quanh ngưỡng.

### 6.3. Cô lập điều kiện đang kiểm tra

Để kết quả chỉ phản ánh ngưỡng tiền:

- Dùng tài khoản có hạng đủ điều kiện.
- Voucher đang ACTIVE và còn hạn.
- Tài khoản chưa sử dụng voucher.
- Sản phẩm và giỏ hàng đều hợp lệ.
- Phí vận chuyển được giữ cố định và không tính vào ngưỡng theo quy tắc.
- Cấu hình tiền tệ và cách làm tròn được xác định.

Nếu thay đổi đồng thời hạng khách hàng hoặc trạng thái voucher, một kết quả từ chối không còn cho biết ngưỡng tiền có được xử lý đúng hay không.

## 7. Ví dụ biên độ dài chuỗi và kích thước tệp

BVA áp dụng được cho dữ liệu không phải số nguyên, miễn là có thể xác định thứ tự và giá trị lân cận.

### 7.1. Độ dài tên hiển thị từ 2 đến 30 ký tự

Giả sử hệ thống quy định độ dài tên hiển thị từ 2 đến 30 ký tự, bao gồm hai giới hạn.

| Biên | BVA hai giá trị | BVA ba giá trị |
|---|---|---|
| Biên dưới | 1, 2 | 1, 2, 3 |
| Biên trên | 30, 31 | 29, 30, 31 |

Expected result:

- Độ dài 1 bị từ chối.
- Độ dài 2 được chấp nhận.
- Độ dài 3 được chấp nhận.
- Độ dài 29 được chấp nhận.
- Độ dài 30 được chấp nhận.
- Độ dài 31 bị từ chối.

Cần xác định “ký tự” được tính theo byte, code point, grapheme cluster hay quy tắc riêng của ứng dụng. Một biểu tượng emoji có thể chiếm nhiều byte hoặc nhiều code unit. Nếu đặc tả nói 30 ký tự hiển thị, kiểm thử bằng chuỗi ASCII đơn giản chưa đủ để xác minh cách đếm Unicode.

### 7.2. Kích thước tệp tối đa 10 MB

Nếu hệ thống giới hạn tệp ở 10 MB, cần xác định MB được tính theo 1.000.000 byte hay 1.048.576 byte. Không nên dùng thuật ngữ MB và MiB thay thế nhau khi hợp đồng cần độ chính xác.

Nếu giới hạn là 10.000.000 byte, các giá trị ba điểm quanh biên có thể là:

- 9.999.999 byte: chấp nhận.
- 10.000.000 byte: chấp nhận nếu giới hạn bao gồm.
- 10.000.001 byte: từ chối.

Cũng cần xác minh giới hạn được áp dụng ở tầng nào: trình duyệt, API gateway, ứng dụng hay dịch vụ lưu trữ. Nếu gateway từ chối trước khi request đến ứng dụng, test phải ghi rõ thành phần đang được kiểm tra.

## 8. Ví dụ biên thời gian và ngày hết hạn

Thời gian thường khó kiểm thử vì có độ chính xác, múi giờ và tác vụ bất đồng bộ. Trước khi chọn giá trị, cần xác định thời điểm tham chiếu và cách hệ thống so sánh.

Giả sử một voucher có hiệu lực đến hết thời điểm T và hệ thống dùng độ chính xác một giây. Có thể chọn:

| Trường hợp | Thời điểm kiểm tra | Kết quả theo quy tắc minh họa |
|---|---|---|
| Trước biên | T trừ 1 giây | Còn hiệu lực |
| Đúng biên | T | Còn hiệu lực nếu “đến hết T” bao gồm T |
| Sau biên | T cộng 1 giây | Hết hiệu lực |

Nếu yêu cầu chỉ ghi “hết hạn ngày 31/12” mà không nói múi giờ hoặc thời điểm cuối ngày, chưa thể chốt các kết quả trên. Cần hỏi ngày được diễn giải theo múi giờ nào và hệ thống tính hết hạn ở đầu hay cuối ngày.

Với phiên đăng nhập có thời hạn 30 phút kể từ thời điểm tạo, có thể kiểm tra trước mốc, đúng mốc và sau mốc. Cần xác định timeout là lớn hơn hay lớn hơn hoặc bằng khoảng thời gian cho phép, đồng hồ nào được dùng và request bắt đầu trước nhưng kết thúc sau mốc được xử lý thế nào.

## 9. Nhiều biên và tương tác giữa các điều kiện

Một test case có thể chứa nhiều trường có biên riêng. Nếu thay đổi đồng thời tất cả các trường, sẽ khó xác định nguyên nhân khi kết quả sai. Nên bắt đầu bằng việc kiểm tra từng biên riêng, sau đó thiết kế tổ hợp theo rủi ro.

### 9.1. Kiểm tra từng trường độc lập

Ví dụ tạo tài khoản có:

- Tuổi hợp lệ từ 18 đến 65.
- Tên hiển thị từ 2 đến 30 ký tự.
- Mật khẩu từ 12 đến 64 ký tự.

Trước tiên, giữ các trường còn lại ở giá trị hợp lệ đại diện và kiểm tra từng biên:

| Trường | Biên dưới ba giá trị | Biên trên ba giá trị |
|---|---|---|
| Tuổi | 17, 18, 19 | 64, 65, 66 |
| Độ dài tên | 1, 2, 3 | 29, 30, 31 |
| Độ dài mật khẩu | 11, 12, 13 | 63, 64, 65 |

Cách này giúp cô lập lỗi theo từng trường. Sau đó có thể kiểm tra các tổ hợp quan trọng, ví dụ tuổi đúng 18 và mật khẩu đúng 12 ký tự, nếu có lý do nghiệp vụ hoặc rủi ro liên quan.

### 9.2. Tổ hợp biên

Một số lỗi chỉ xuất hiện khi nhiều trường cùng ở biên. Ví dụ:

- Số lượng bằng mức tối đa và giá sản phẩm có giá trị lớn.
- Ngày bắt đầu và ngày kết thúc cùng chạm giới hạn.
- Kích thước tệp vừa sát giới hạn và tên tệp cũng đạt độ dài tối đa.
- Hai yêu cầu cùng đặt số lượng cuối cùng còn trong kho.
- Tổng tiền đúng ngưỡng sau khi áp dụng nhiều quy tắc làm tròn.

Không nhất thiết thử mọi tổ hợp của tất cả các biên. Chọn tổ hợp dựa trên quan hệ giữa trường, độ phức tạp tính toán, lịch sử lỗi và hậu quả. Có thể kết hợp BVA với bảng quyết định hoặc kiểm thử theo cặp khi số điều kiện lớn.

### 9.3. Tránh nhầm BVA với kiểm thử toàn bộ miền

BVA chỉ chọn một số giá trị đại diện quanh ranh giới. Nó không chứng minh mọi giá trị bên trong miền đều được xử lý đúng. Nếu miền hợp lệ từ 1 đến 1.000.000, kiểm tra 0, 1, 2, 999.999, 1.000.000 và 1.000.001 không bao phủ tất cả giá trị ở giữa.

Với miền lớn, kết hợp phân lớp tương đương để chọn đại diện bên trong miền và BVA để tập trung vào ranh giới. Với logic có nhiều phép tính hoặc dữ liệu biến đổi, cân nhắc thêm kiểm thử dựa trên thuộc tính hoặc kiểm thử ngẫu nhiên có seed để mở rộng khả năng phát hiện lỗi.

## 10. Chọn BVA hai giá trị hay ba giá trị theo rủi ro

Không có một mức BVA phù hợp cho mọi trường hợp. Việc chọn phụ thuộc hậu quả của lỗi, khả năng sai lệch tại biên và chi phí thực thi.

| Tình huống | Mức đề xuất | Lý do |
|---|---|---|
| Trường nhập số lượng đơn giản, rủi ro thấp | Hai giá trị có thể đủ | Cần xác minh hai phía của giới hạn với chi phí thấp |
| Tính phí hoặc giảm giá | Ba giá trị thường phù hợp | Sai lệch một đơn vị có thể làm thay đổi số tiền |
| Hạn mức giao dịch hoặc số lần thử xác thực | Ba giá trị thường phù hợp | Lỗi lệch biên có thể gây thiệt hại hoặc mở đường cho lạm dụng |
| Dữ liệu tệp lớn và chi phí tải cao | Chọn theo rủi ro, có thể dùng hai giá trị ở bước đầu | Giảm chi phí tạo và truyền tệp nhưng vẫn kiểm tra điểm từ chối |
| Logic thời hạn hoặc hết hạn | Ba giá trị thường phù hợp | Cần xác minh trước, tại và sau thời điểm chuyển |
| Biên từng gây lỗi production | Ba giá trị và kiểm tra hồi quy mở rộng | Có bằng chứng về rủi ro tại vùng lân cận |

BVA ba giá trị không tự động thay thế mọi kiểm thử khác. Nếu lỗi có thể xảy ra do nhiều điều kiện kết hợp, cần kiểm tra tổ hợp. Nếu dependency có hành vi không ổn định, cần kiểm tra timeout và trạng thái. Nếu dữ liệu có nhiều lớp, cần dùng phân lớp tương đương.

### 10.1. Cân nhắc chi phí và giá trị phát hiện lỗi

Khi lựa chọn, hãy xem:

- Số lượng biên cần kiểm tra.
- Số cấu hình hoặc vai trò làm thay đổi biên.
- Chi phí tạo dữ liệu sát biên.
- Thời gian thực thi và khả năng chạy song song.
- Hậu quả nếu biên bị xử lý sai.
- Lịch sử lỗi tại vùng lân cận.
- Khả năng quan sát và tái hiện lỗi.

Nếu test case chạy qua giao diện và cần nhiều bước setup, tăng từ hai lên ba giá trị ở mọi biên có thể làm bộ kiểm thử lớn đáng kể. Có thể ưu tiên BVA ba giá trị cho biên rủi ro cao và dùng hai giá trị cho những biên đơn giản hơn, miễn là tiêu chí được ghi rõ.

## 11. Viết test case từ giá trị biên

Một test case biên cần có đủ thông tin để người khác tái tạo chính xác giá trị và kết luận.

### 11.1. Các trường cần có

- Test Case ID và mục tiêu.
- Requirement ID hoặc Test Condition ID.
- Biên đang được kiểm tra và quy tắc bao gồm/loại trừ.
- Tiền điều kiện và dữ liệu nền.
- Giá trị đầu vào chính xác cùng đơn vị.
- Bước thực hiện.
- Kết quả mong đợi.
- Trạng thái và tác dụng phụ cần xác minh.
- Bằng chứng hoặc nguồn quan sát.
- Mức ưu tiên và lý do nếu cần.

### 11.2. Ví dụ test case cho ngưỡng tiền

Giả sử voucher áp dụng khi tiền hàng đủ điều kiện từ 500.000 đồng trở lên.

| ID | Tiền hàng | Kỹ thuật | Hành động | Kết quả mong đợi |
|---|---:|---|---|---|
| TC-VCH-BND-01 | 499.999 | 2-value / 3-value | Áp dụng voucher | Từ chối do dưới ngưỡng |
| TC-VCH-BND-02 | 500.000 | 2-value / 3-value | Áp dụng voucher | Chấp nhận |
| TC-VCH-BND-03 | 500.001 | 3-value | Áp dụng voucher | Chấp nhận |

Tiền điều kiện cho cả ba trường hợp phải giống nhau: tài khoản đủ hạng, voucher ACTIVE, còn hạn, chưa dùng và các sản phẩm hợp lệ. Phí vận chuyển và các khoản không thuộc cơ sở tính ngưỡng phải được cố định hoặc loại khỏi dữ liệu.

Kết quả nên xác minh cả việc voucher được chấp nhận và số tiền giảm chính xác. Nếu bị từ chối, cần xác minh không tạo bản ghi sử dụng voucher hoặc thay đổi tổng tiền ngoài dự kiến.

### 11.3. Ghi rõ tiêu chí bao phủ

Trong test plan hoặc báo cáo, nên ghi cụ thể:

- Biên dưới và biên trên đã được xác định.
- Đã dùng BVA hai giá trị hay ba giá trị.
- Các giá trị đã thực thi.
- Biên nào chưa được kiểm tra và lý do.
- Có tổ hợp biên hoặc rủi ro bổ sung nào cần bao phủ không.

Không nên chỉ ghi “BVA coverage: 100%” nếu không nói rõ tiêu chí. Một báo cáo tốt cho biết từng biên có bao nhiêu giá trị được kiểm tra và bộ test theo mức hai hay ba giá trị.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Không xác định biên có bao gồm giá trị giới hạn không | Expected result tại biên có thể sai | Làm rõ từ ngữ và quy tắc so sánh |
| Chọn giá trị lân cận tùy ý | Test không thực sự nằm sát điểm chuyển | Dùng độ phân giải nhỏ nhất có ý nghĩa |
| Nhầm hai giá trị với hai giá trị bất kỳ | Có thể bỏ qua một phía của biên | Chọn một giá trị ở mỗi phía của điểm chuyển |
| Dùng hai giá trị nhưng bỏ giá trị biên khi biên bao gồm | Không xác minh chính giá trị giới hạn | Đưa giá trị biên vào phía tương ứng |
| Dùng ba giá trị nhưng không kiểm tra cả hai phía | Mất ý nghĩa của BVA ba giá trị | Chọn sát dưới, tại biên và sát trên |
| Dùng số thập phân không phù hợp độ chính xác | Test không tái tạo được dữ liệu thực tế | Xác định đơn vị nhỏ nhất và quy tắc làm tròn |
| Thay đổi nhiều trường cùng lúc | Khó xác định nguyên nhân lỗi | Cô lập từng biên rồi mới thử tổ hợp |
| Cho rằng BVA bao phủ toàn bộ miền | Đánh giá quá mức độ bao phủ | Kết hợp phân lớp tương đương và kỹ thuật phù hợp |
| Không xác minh trạng thái và tác dụng phụ | Bỏ sót thay đổi sai dù phản hồi đúng | Kiểm tra dữ liệu lưu, trạng thái và sự kiện liên quan |

## 13. Checklist áp dụng BVA

**Xác định biên**
- Đã xác định miền hợp lệ và lớp liền kề ở hai phía chưa?
- Biên có bao gồm giá trị giới hạn hay không?
- Đơn vị và độ phân giải của dữ liệu đã rõ chưa?
- Có biên động phụ thuộc cấu hình, vai trò hoặc trạng thái không?

**Chọn giá trị**
- BVA hai giá trị đã chọn một giá trị ở mỗi phía của điểm chuyển chưa?
- BVA ba giá trị đã chọn sát dưới, tại biên và sát trên chưa?
- Giá trị lân cận có thể biểu diễn và có ý nghĩa trong hệ thống không?
- Các giá trị trùng nhau giữa những biên có được xử lý hợp lý không?

**Expected result**
- Mỗi giá trị có kết quả mong đợi cụ thể chưa?
- Có xác minh mã lỗi, thông báo và giá trị được lưu khi cần không?
- Có kiểm tra trạng thái và tác dụng phụ không?
- Các điều kiện khác đã được giữ cố định để cô lập biên chưa?

**Rủi ro và truy vết**
- Mức hai hay ba giá trị có lý do theo rủi ro không?
- Các biên có liên kết với yêu cầu và điều kiện kiểm thử không?
- Các tổ hợp biên quan trọng đã được cân nhắc chưa?
- Báo cáo có nêu rõ tiêu chí bao phủ và giới hạn của bộ test không?

## 14. Kết luận

BVA hai giá trị và ba giá trị đều kiểm tra vùng quanh điểm chuyển giữa các lớp dữ liệu. BVA hai giá trị chọn một giá trị ở mỗi phía của biên, phù hợp khi cần xác minh điểm chuyển với số trường hợp gọn. BVA ba giá trị chọn giá trị sát dưới, tại biên và sát trên, cung cấp thêm bằng chứng về hành vi ở cả hai phía lân cận.

Muốn áp dụng đúng, cần xác định chính xác giới hạn, quy tắc bao gồm hay loại trừ biên, đơn vị nhỏ nhất có ý nghĩa và kết quả mong đợi. Chọn mức kiểm tra theo hậu quả của lỗi và khả năng sai lệch tại ranh giới; kết hợp với phân lớp tương đương và kiểm tra tổ hợp khi cần. Khi mỗi giá trị được liên kết với yêu cầu, dữ liệu, expected result và bằng chứng, bộ test sẽ tập trung vào nơi lỗi dễ xuất hiện và có độ bao phủ rõ ràng.
