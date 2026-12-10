# Liệt kê điều kiện, miền giá trị và hành động tương ứng

Bảng quyết định (decision table) giúp mô tả hành vi của hệ thống khi kết quả phụ thuộc vào nhiều điều kiện cùng lúc. Để lập bảng có thể kiểm chứng, trước hết cần liệt kê **điều kiện**, xác định **miền giá trị** của từng điều kiện và ghi rõ **hành động** tương ứng với mỗi tổ hợp. Mỗi cột quy tắc trong bảng đại diện cho một tình huống; các hàng điều kiện cho biết tình huống đó có đặc điểm gì, còn các hàng hành động cho biết hệ thống phải làm gì.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc liệt kê đúng điều kiện, miền giá trị và hành động là nền tảng để chuyển quy tắc nghiệp vụ thành test case. Bảng quyết định đặc biệt hữu ích khi một quyết định chịu ảnh hưởng của nhiều yếu tố như vai trò người dùng, trạng thái tài khoản, số tiền, thời hạn, loại sản phẩm hoặc lịch sử sử dụng. Nó giúp phát hiện tổ hợp chưa được quy định, hành động mâu thuẫn và các nhánh nghiệp vụ bị bỏ sót.

## 1. Cấu trúc của một bảng quyết định

Một bảng quyết định thường có bốn phần:

1. **Điều kiện (conditions):** các yếu tố ảnh hưởng đến quyết định.
2. **Miền giá trị (condition values):** các giá trị hoặc nhóm giá trị mà mỗi điều kiện có thể nhận.
3. **Quy tắc (rules):** các cột biểu diễn tổ hợp giá trị điều kiện.
4. **Hành động (actions):** phản hồi hoặc xử lý được yêu cầu cho từng quy tắc.

Ví dụ, một chức năng truy cập báo cáo có thể phụ thuộc vào trạng thái tài khoản, vai trò và việc xác minh đa yếu tố. Bảng quyết định rút gọn:

| Điều kiện / hành động | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Tài khoản đang hoạt động? | Không | Có | Có | Có |
| Người dùng có quyền xem báo cáo? | – | Không | Có | Có |
| Xác minh đa yếu tố thành công? | – | – | Không | Có |
| **Từ chối truy cập** | Có | Có | Có | Không |
| **Cho phép xem báo cáo** | Không | Không | Không | Có |

Mỗi cột là một quy tắc. R1 từ chối vì tài khoản không hoạt động; R2 từ chối vì thiếu quyền; R3 từ chối vì chưa xác minh đa yếu tố; R4 cho phép truy cập khi cả ba điều kiện đều đạt. Dấu **–** có nghĩa giá trị của điều kiện đó không ảnh hưởng đến hành động trong quy tắc tương ứng; đây là giá trị không quan tâm (don't care), không phải giá trị bị thiếu.

Bảng này giúp người thiết kế nhìn thấy những gì cần kiểm tra: không chỉ trường hợp được phép mà cả các lý do từ chối. Khi chuyển thành test case, mỗi quy tắc cần có dữ liệu và kết quả mong đợi cụ thể.

## 2. Liệt kê điều kiện ảnh hưởng đến quyết định

Điều kiện là yếu tố mà giá trị của nó có thể làm thay đổi hành động hoặc kết quả. Khi đọc yêu cầu, hãy tìm các từ và cấu trúc thể hiện quan hệ điều kiện như “nếu”, “khi”, “trừ khi”, “chỉ khi”, “và”, “hoặc”, “trước khi” và “trong trường hợp”.

### 2.1. Tìm điều kiện từ quy tắc nghiệp vụ

Giả sử quy tắc được mô tả:

> Khách hàng đã đăng nhập có thể áp dụng voucher khi voucher đang hoạt động, tài khoản thuộc hạng GOLD hoặc PLATINUM, tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên và tài khoản chưa sử dụng voucher.

Có thể trích xuất các điều kiện:

- Khách hàng đã đăng nhập?
- Voucher đang hoạt động và còn hiệu lực?
- Hạng khách hàng có thuộc nhóm được phép?
- Tổng tiền hàng có đạt ngưỡng?
- Tài khoản đã sử dụng voucher chưa?

Mỗi điều kiện nên mô tả một yếu tố có thể xác định được từ dữ liệu, trạng thái hoặc ngữ cảnh. Tránh gộp nhiều yếu tố độc lập vào một hàng nếu chúng có thể tạo ra các kết quả khác nhau. Ví dụ, “voucher hợp lệ” có thể cần tách thành trạng thái đang hoạt động và chưa hết hạn nếu hai yếu tố có cách xử lý khác nhau.

### 2.2. Giữ điều kiện đủ cụ thể và độc lập

Điều kiện nên có tên ngắn, ý nghĩa rõ và có nguồn xác định. Ví dụ:

| Mã | Điều kiện | Nguồn dữ liệu |
|---|---|---|
| C1 | Khách hàng đã đăng nhập | Session hoặc token |
| C2 | Voucher đang hoạt động | Trạng thái voucher |
| C3 | Khách hàng thuộc hạng được phép | Hồ sơ thành viên |
| C4 | Tiền hàng đủ điều kiện đạt ngưỡng | Tổng tiền được tính theo quy tắc |
| C5 | Tài khoản chưa sử dụng voucher | Lịch sử đổi voucher |

Một điều kiện có thể được tính từ nhiều trường. Chẳng hạn, “tiền hàng đạt ngưỡng” được xác định từ các dòng hàng, giá, số lượng và quy tắc loại trừ. Trong bảng quyết định, có thể dùng điều kiện đã tính này để giữ bảng dễ đọc; test case vẫn cần ghi dữ liệu đầu vào tạo ra giá trị đó.

### 2.3. Tránh điều kiện trùng lặp hoặc không ảnh hưởng

Hai điều kiện trùng lặp có thể làm bảng phình to và tạo các tổ hợp vô nghĩa. Nếu C1 là “tài khoản đang hoạt động” và C2 là “tài khoản không bị khóa”, hãy xác định chúng có thực sự độc lập hay một điều kiện suy ra từ điều kiện kia.

Ngược lại, không nên loại một điều kiện chỉ vì nó ít khi thay đổi kết quả trong ví dụ hiện tại. Nếu điều kiện có thể làm thay đổi hành động ở một tình huống khác, nó cần được thể hiện. Mục tiêu là mô hình hóa đúng quy tắc, không phải tạo bảng ngắn nhất bằng cách bỏ mất logic.

## 3. Xác định miền giá trị cho từng điều kiện

Sau khi liệt kê điều kiện, cần xác định mỗi điều kiện có thể nhận những giá trị nào. Miền giá trị phải đủ rõ để các trường hợp có thể được phân loại mà không chồng lấn hoặc bỏ trống ngoài ý muốn.

### 3.1. Điều kiện Boolean

Điều kiện Boolean có hai giá trị:

- Có / Không.
- Đúng / Sai.
- Đã xác thực / Chưa xác thực.
- Đang hoạt động / Không hoạt động.

Ví dụ:

| Điều kiện | Miền giá trị |
|---|---|
| Người dùng đã đăng nhập? | Có, Không |
| Voucher đã hết hạn? | Có, Không |
| Sản phẩm còn được phép bán? | Có, Không |

Chỉ dùng Boolean khi hai giá trị thực sự đủ để mô tả quyết định. Nếu trạng thái có nhiều trường hợp như **DRAFT**, **ACTIVE**, **EXPIRED** và **DISABLED**, gộp tất cả thành “hợp lệ/không hợp lệ” có thể làm mất khác biệt quan trọng.

### 3.2. Điều kiện có nhiều giá trị rời rạc

Một điều kiện có thể nhận nhiều giá trị được liệt kê:

| Điều kiện | Miền giá trị |
|---|---|
| Hạng thành viên | BRONZE, SILVER, GOLD, PLATINUM |
| Trạng thái đơn hàng | PENDING_PAYMENT, CONFIRMED, CANCELLED, EXPIRED |
| Phương thức thanh toán | CARD, BANK_TRANSFER, CASH |
| Loại tài khoản | PERSONAL, BUSINESS, ADMIN |

Khi hành động giống nhau với một số giá trị, có thể nhóm chúng thành một lớp nếu yêu cầu xác nhận chúng có cùng cách xử lý. Ví dụ, điều kiện “hạng đủ điều kiện” có thể có hai giá trị **GOLD_OR_PLATINUM** và **OTHER**. Nếu hệ thống trả thông báo khác nhau cho BRONZE và SILVER, cần giữ các giá trị tách biệt.

### 3.3. Điều kiện dạng khoảng hoặc ngưỡng

Điều kiện số thường được chia thành các khoảng không chồng lấn:

| Điều kiện | Miền giá trị minh họa |
|---|---|
| Tổng tiền hàng | Dưới 500.000; từ 500.000 đến dưới 1.000.000; từ 1.000.000 trở lên |
| Số lượng | Nhỏ hơn 1; từ 1 đến 99; lớn hơn 99 |
| Tuổi | Dưới 18; từ 18 đến 65; trên 65 |

Cần xác định rõ giới hạn có được bao gồm không. Các khoảng “dưới 500.000” và “từ 500.000 trở lên” không chồng lấn và không bỏ sót giá trị nếu đơn vị dữ liệu đã được xác định. Trái lại, “dưới hoặc bằng 500.000” kết hợp với “từ 500.000 trở lên” làm giá trị 500.000 thuộc cả hai miền.

Khi điều kiện có ngưỡng, hãy kết hợp phân tích giá trị biên để chọn dữ liệu sát dưới, đúng tại và sát trên ngưỡng. Bảng quyết định cho biết tổ hợp điều kiện; BVA giúp chọn các giá trị đại diện cho từng miền.

### 3.4. Điều kiện dạng trạng thái hoặc thời gian

Trạng thái và thời gian thường có nhiều miền:

- Voucher: chưa phát hành, đang hoạt động, hết hạn, bị vô hiệu hóa.
- Đơn hàng: đang chờ, đã xác nhận, đã hủy, đã hoàn tất.
- Thời điểm: trước hạn, đúng hạn, sau hạn.
- Phiên đăng nhập: còn hiệu lực, vừa hết hạn, đã bị thu hồi.

Nếu một trạng thái có thể chuyển đổi, cần làm rõ bảng quyết định đang mô tả quyết định tại một trạng thái cụ thể hay bao phủ nhiều trạng thái. Khi hành động phụ thuộc cả trạng thái hiện tại và sự kiện, nên kết hợp bảng quyết định với kiểm thử chuyển trạng thái.

### 3.5. Miền giá trị phải đầy đủ và loại trừ nhau

Một bộ miền giá trị tốt nên đáp ứng hai yêu cầu:

- **Đầy đủ (complete):** mọi giá trị thuộc phạm vi nghiệp vụ đều được phân loại.
- **Loại trừ nhau (mutually exclusive):** một giá trị không đồng thời thuộc nhiều miền, trừ khi quy tắc cho phép ưu tiên hoặc phân loại nhiều nhãn.

Ví dụ, nếu tổng tiền hàng có thể âm do điều chỉnh, miền “dưới 500.000” bao gồm cả giá trị âm. Nếu nghiệp vụ không cho phép số tiền âm, cần có điều kiện dữ liệu hợp lệ riêng trước khi đánh giá ngưỡng. Không nên để một giá trị không thuộc miền nào mà không giải thích.

## 4. Xác định hành động tương ứng

Hành động mô tả điều hệ thống phải thực hiện khi một tổ hợp điều kiện xảy ra. Một hành động có thể là trả phản hồi, thay đổi trạng thái, ghi dữ liệu, gửi thông báo hoặc từ chối thao tác.

### 4.1. Liệt kê hành động quan sát được

Với chức năng áp dụng voucher, các hành động có thể gồm:

- Chấp nhận voucher.
- Tính và áp dụng số tiền giảm.
- Từ chối voucher.
- Trả mã lỗi và thông báo phù hợp.
- Ghi nhận lần sử dụng voucher.
- Giữ nguyên tổng tiền nếu từ chối.
- Ghi audit log theo chính sách.

Nên phân biệt hành động nghiệp vụ với thông tin phản hồi. “Trả mã lỗi” và “không ghi nhận lần sử dụng” là hai kết quả khác nhau; một API có thể trả lỗi đúng nhưng vẫn tạo bản ghi sử dụng sai. Vì vậy, bảng có thể có nhiều hàng hành động để mô tả đầy đủ kết quả.

### 4.2. Xác định hành động có thể đồng thời xảy ra

Một quy tắc có thể kích hoạt nhiều hành động. Ví dụ, khi áp dụng voucher thành công, hệ thống vừa tính giảm giá, vừa ghi nhận việc sử dụng, vừa trả kết quả cho người dùng. Bảng cần thể hiện đủ các hành động đó.

| Hành động | Kết quả cần xác minh |
|---|---|
| A1: Chấp nhận voucher | Phản hồi cho biết voucher được áp dụng |
| A2: Tính giảm giá | Số tiền giảm đúng theo tỷ lệ và giới hạn |
| A3: Ghi nhận sử dụng | Có đúng một bản ghi sử dụng |
| A4: Trả lỗi | Mã lỗi và chi tiết đúng khi bị từ chối |
| A5: Giữ nguyên đơn | Tổng tiền và lịch sử sử dụng không đổi khi từ chối |

Không phải mọi hành động đều loại trừ nhau. Khi chấp nhận voucher, A1, A2 và A3 có thể cùng xảy ra. Khi từ chối, A4 xảy ra và A5 phải được bảo đảm. Bảng quyết định cần biểu diễn mối quan hệ này thay vì ép mỗi quy tắc chỉ có một hành động.

### 4.3. Phân biệt hành động bắt buộc, bị cấm và tùy chọn

Với mỗi quy tắc, hãy ghi:

- Hành động bắt buộc phải xảy ra.
- Hành động không được xảy ra.
- Hành động chỉ xảy ra nếu điều kiện phụ được thỏa mãn.
- Hành động được phép nhưng không bắt buộc theo hợp đồng.

Có thể dùng ký hiệu **X** cho hành động phải thực hiện và để trống cho hành động không được kích hoạt trong quy tắc. Nếu cần phân biệt “không được phép” với “không được quy định”, hãy ghi rõ bằng chú thích hoặc ký hiệu riêng theo quy ước của nhóm. Không dùng ô trống để che giấu một hành động chưa được xác định.

## 5. Tạo các quy tắc từ tổ hợp điều kiện

Mỗi quy tắc là một tổ hợp giá trị điều kiện cùng với tập hành động tương ứng. Cách lập bảng phụ thuộc số lượng và loại miền giá trị.

### 5.1. Liệt kê tổ hợp đầy đủ

Với n điều kiện Boolean độc lập, số tổ hợp tối đa là:

\[
2^n
\]

Ví dụ, ba điều kiện Boolean có tối đa 8 tổ hợp. Nếu có bốn điều kiện, tối đa 16 tổ hợp. Với điều kiện nhiều giá trị, số tổ hợp tối đa là tích số lượng giá trị của từng điều kiện.

Nếu có ba điều kiện với miền lần lượt gồm 2, 3 và 2 giá trị, số tổ hợp tối đa là:

\[
2 \times 3 \times 2 = 12
\]

Đây là số tổ hợp lý thuyết trước khi xét các ràng buộc phụ thuộc hoặc tổ hợp không thể xảy ra. Không phải dự án nào cũng cần kiểm tra tất cả; nhưng phải có tiêu chí bao phủ rõ và giải thích tổ hợp nào được loại bỏ.

### 5.2. Loại bỏ tổ hợp không thể xảy ra có căn cứ

Một số tổ hợp không thể tồn tại do quy tắc dữ liệu hoặc trạng thái. Ví dụ, một đơn chưa được tạo không thể có trạng thái **CONFIRMED**; một voucher **DRAFT** không thể đồng thời có thời điểm đã phát hành nếu mô hình dữ liệu không cho phép.

Chỉ loại tổ hợp khi có căn cứ trong yêu cầu hoặc mô hình dữ liệu. Ghi rõ lý do để người review biết đó là tổ hợp bất khả thi đã được xác nhận, không phải trường hợp bị quên.

### 5.3. Dùng giá trị không quan tâm (don't care)

Dấu **–** hoặc ký hiệu tương đương có thể dùng khi giá trị của điều kiện không ảnh hưởng đến hành động trong một quy tắc. Ví dụ, nếu tài khoản không hoạt động thì từ chối truy cập bất kể vai trò và trạng thái MFA, hai điều kiện sau có thể là don't care trong quy tắc đó.

Không dùng don't care chỉ để làm bảng ngắn hơn. Nếu một điều kiện có thể làm thay đổi mã lỗi, thông báo, trạng thái hoặc tác dụng phụ, nó không phải don't care đối với kết quả đang mô tả.

Cũng cần phân biệt:

- **Don't care:** mọi giá trị của điều kiện đều dẫn đến cùng hành động trong quy tắc đó.
- **Không thể xảy ra (infeasible):** tổ hợp không thể xuất hiện theo ràng buộc đã xác nhận.
- **Chưa biết (unknown):** yêu cầu chưa quy định hoặc chưa có đủ thông tin.
- **Không áp dụng (not applicable):** điều kiện không có ý nghĩa trong ngữ cảnh cụ thể.

Không được gộp bốn khái niệm này thành một dấu gạch ngang. Nếu yêu cầu chưa rõ, phải ghi câu hỏi cần xác nhận.

## 6. Quy trình xây dựng bảng quyết định

Có thể áp dụng quy trình sau khi chuyển yêu cầu thành bảng có thể kiểm tra.

### Bước 1: Xác định phạm vi quyết định

Ghi chức năng hoặc quyết định nghiệp vụ đang được mô hình hóa, tác nhân, điểm bắt đầu và kết quả cần quan sát. Tránh lập một bảng quá rộng bao gồm nhiều quyết định độc lập không liên quan.

### Bước 2: Trích xuất điều kiện

Đọc yêu cầu, quy tắc nghiệp vụ, tiêu chí chấp nhận và mô tả API. Liệt kê mọi yếu tố có thể làm thay đổi hành động. Tách điều kiện độc lập và xác định nguồn dữ liệu của từng điều kiện.

### Bước 3: Xác định miền giá trị

Với từng điều kiện, ghi tất cả giá trị có thể có trong phạm vi. Với số và thời gian, xác định khoảng, biên và đơn vị. Với trạng thái, liệt kê các trạng thái liên quan. Kiểm tra miền có đầy đủ và loại trừ nhau không.

### Bước 4: Liệt kê hành động

Ghi kết quả trực tiếp và tác dụng phụ cần xác minh: chấp nhận, từ chối, mã lỗi, tính toán, thay đổi trạng thái, ghi dữ liệu, gửi sự kiện hoặc giữ nguyên dữ liệu.

### Bước 5: Tạo các quy tắc

Liệt kê tổ hợp điều kiện theo tiêu chí bao phủ đã chọn. Mỗi cột phải biểu diễn một tình huống rõ ràng. Đánh dấu tổ hợp bất khả thi bằng ghi chú có căn cứ; dùng don't care khi giá trị thật sự không ảnh hưởng.

### Bước 6: Kiểm tra tính nhất quán và đầy đủ

Rà soát xem có quy tắc trùng lặp, thiếu hành động, hành động mâu thuẫn hoặc tổ hợp chưa được xử lý không. Kiểm tra mỗi điều kiện và mỗi miền giá trị có được sử dụng trong ít nhất một quy tắc phù hợp không.

### Bước 7: Chuyển quy tắc thành test case

Mỗi quy tắc cần một hoặc nhiều test case có dữ liệu, tiền điều kiện, bước thực hiện và kết quả mong đợi. Nếu một miền có khoảng số, dùng BVA để chọn đại diện. Nếu có trạng thái, kết hợp kiểm thử chuyển trạng thái. Gắn test case với Requirement ID và Rule ID để truy vết.

## 7. Ví dụ đầy đủ: quyết định cho phép áp dụng voucher

Giả sử yêu cầu nghiệp vụ đã được xác nhận:

- Khách hàng phải đăng nhập.
- Voucher phải ở trạng thái **ACTIVE** và còn hạn.
- Hạng khách hàng phải là **GOLD** hoặc **PLATINUM**.
- Tổng tiền hàng đủ điều kiện phải từ 500.000 đồng trở lên.
- Tài khoản chưa được sử dụng voucher.
- Khi tất cả điều kiện đều đạt, giảm 10% tiền hàng đủ điều kiện, tối đa 100.000 đồng.
- Nếu không đạt một hoặc nhiều điều kiện, voucher bị từ chối và không ghi nhận lần sử dụng.

Đây là ví dụ giả định để minh họa phương pháp. Mã lỗi, thứ tự ưu tiên thông báo và quy tắc làm tròn cần được định nghĩa riêng nếu test cần xác minh các chi tiết đó.

### 7.1. Danh sách điều kiện và miền giá trị

| Mã | Điều kiện | Miền giá trị |
|---|---|---|
| C1 | Khách hàng đã đăng nhập? | Có, Không |
| C2 | Voucher đang hoạt động và còn hạn? | Có, Không |
| C3 | Hạng khách hàng đủ điều kiện? | Có (GOLD/PLATINUM), Không |
| C4 | Tiền hàng đủ điều kiện đạt ngưỡng? | Có (từ 500.000), Không (dưới 500.000) |
| C5 | Tài khoản chưa sử dụng voucher? | Có, Không |

Việc gộp trạng thái hoạt động và còn hạn thành một điều kiện C2 chỉ phù hợp khi cả hai cùng dẫn đến một hành động từ chối giống nhau và không cần phân biệt mã lỗi. Nếu yêu cầu cần báo riêng “voucher chưa phát hành” và “voucher hết hạn”, hãy tách C2 thành các điều kiện hoặc miền trạng thái cụ thể hơn.

### 7.2. Bảng quyết định rút gọn theo thứ tự từ chối

Có thể biểu diễn các quy tắc theo thứ tự kiểm tra đã được nghiệp vụ xác nhận. Trong ví dụ này, nếu một điều kiện trước đó không đạt, các điều kiện sau không làm thay đổi hành động từ chối của quy tắc.

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| C1: Đã đăng nhập? | Không | Có | Có | Có | Có | Có |
| C2: Voucher hoạt động và còn hạn? | – | Không | Có | Có | Có | Có |
| C3: Hạng đủ điều kiện? | – | – | Không | Có | Có | Có |
| C4: Tiền hàng đạt ngưỡng? | – | – | – | Không | Có | Có |
| C5: Chưa sử dụng? | – | – | – | – | Không | Có |
| **A1: Từ chối áp dụng** | X | X | X | X | X |  |
| **A2: Áp dụng voucher** |  |  |  |  |  | X |
| **A3: Tính mức giảm** |  |  |  |  |  | X |
| **A4: Ghi nhận sử dụng** |  |  |  |  |  | X |
| **A5: Giữ nguyên trạng thái sử dụng** | X | X | X | X | X |  |

Bảng này có 6 quy tắc đại diện cho lần lượt: chưa đăng nhập, voucher không hoạt động/hết hạn, hạng không đủ, tiền hàng dưới ngưỡng, đã sử dụng và tất cả điều kiện hợp lệ. Dấu **–** chỉ các điều kiện sau không cần ảnh hưởng đến hành động từ chối trong quy tắc có điều kiện trước đó không đạt.

Lưu ý: bảng trên chỉ hợp lệ nếu thứ tự từ chối và việc không cần đánh giá điều kiện sau đã được xác nhận. Nếu hệ thống phải trả đồng thời tất cả lý do từ chối, hoặc thông báo ưu tiên thay đổi theo nhiều điều kiện cùng sai, cần lập bảng chi tiết hơn để mô tả các tổ hợp đó.

### 7.3. Bảng tổ hợp đầy đủ cho bốn điều kiện Boolean

Để kiểm tra toàn bộ tổ hợp, có thể xét riêng bốn điều kiện nghiệp vụ sau khi đã xác thực người dùng: voucher hoạt động, hạng đủ điều kiện, tiền hàng đạt ngưỡng và tài khoản chưa sử dụng. Bốn điều kiện Boolean tạo ra tối đa 16 tổ hợp.

| Quy tắc | Voucher hoạt động | Hạng đủ | Đạt ngưỡng | Chưa sử dụng | Hành động |
|---|---|---|---|---|---|
| R01 | Không | Không | Không | Không | Từ chối |
| R02 | Không | Không | Không | Có | Từ chối |
| R03 | Không | Không | Có | Không | Từ chối |
| R04 | Không | Không | Có | Có | Từ chối |
| R05 | Không | Có | Không | Không | Từ chối |
| R06 | Không | Có | Không | Có | Từ chối |
| R07 | Không | Có | Có | Không | Từ chối |
| R08 | Không | Có | Có | Có | Từ chối |
| R09 | Có | Không | Không | Không | Từ chối |
| R10 | Có | Không | Không | Có | Từ chối |
| R11 | Có | Không | Có | Không | Từ chối |
| R12 | Có | Không | Có | Có | Từ chối |
| R13 | Có | Có | Không | Không | Từ chối |
| R14 | Có | Có | Không | Có | Từ chối |
| R15 | Có | Có | Có | Không | Từ chối |
| R16 | Có | Có | Có | Có | Áp dụng voucher |

Bảng đầy đủ này cho thấy chỉ một tổ hợp đáp ứng cả bốn điều kiện mới được áp dụng voucher. Nếu chỉ cần xác minh hành động chấp nhận/từ chối, có thể rút gọn bằng các quy tắc có don't care. Nếu cần kiểm tra lý do từ chối, thứ tự thông báo hoặc tác dụng phụ theo từng tổ hợp, không thể chỉ dựa vào kết quả nhị phân này.

### 7.4. Từ quy tắc sang test case

| Test Case ID | Quy tắc | Dữ liệu đại diện | Kết quả mong đợi |
|---|---|---|---|
| TC-VCH-01 | R1 | Không có phiên đăng nhập | Từ chối; không ghi nhận sử dụng |
| TC-VCH-02 | R2 | Voucher EXPIRED, các điều kiện khác hợp lệ | Từ chối; không ghi nhận sử dụng |
| TC-VCH-03 | R3 | Tài khoản SILVER, các điều kiện khác hợp lệ | Từ chối; không ghi nhận sử dụng |
| TC-VCH-04 | R4 | Tiền hàng 499.999 đồng, các điều kiện khác hợp lệ | Từ chối; không ghi nhận sử dụng |
| TC-VCH-05 | R5 | Tài khoản đã sử dụng voucher | Từ chối; không tạo lần sử dụng thứ hai |
| TC-VCH-06 | R6 | GOLD, voucher ACTIVE, tiền hàng 700.000 đồng, chưa dùng | Chấp nhận; giảm 70.000 đồng; ghi đúng một lần sử dụng |

Với TC-VCH-04, nên bổ sung BVA cho 499.999, 500.000 và 500.001 đồng. Với TC-VCH-02, có thể kiểm tra trạng thái **DRAFT**, **EXPIRED** và **DISABLED** riêng nếu hệ thống có các trạng thái này và kết quả hoặc mã lỗi khác nhau.

## 8. Ví dụ miền giá trị nhiều mức: tính phí giao hàng

Một số quyết định không chỉ có điều kiện Có/Không. Giả sử phí giao hàng được tính theo khu vực và giá trị đơn:

- Khu vực ngoài phạm vi phục vụ: không nhận đơn giao.
- Khu vực nội thành: miễn phí nếu đơn đạt 1.000.000 đồng; nếu thấp hơn thì phí 30.000 đồng.
- Khu vực ngoại thành: miễn phí nếu đơn đạt 1.500.000 đồng; nếu thấp hơn thì phí 50.000 đồng.

Có thể liệt kê điều kiện:

| Mã | Điều kiện | Miền giá trị |
|---|---|---|
| C1 | Khu vực giao hàng | Ngoài phạm vi, nội thành, ngoại thành |
| C2 | Giá trị đơn hàng | Dưới ngưỡng áp dụng, đạt hoặc vượt ngưỡng |
| C3 | Ngưỡng khu vực | 1.000.000 đồng với nội thành; 1.500.000 đồng với ngoại thành |

Bảng quyết định:

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Khu vực | Ngoài phạm vi | Nội thành | Nội thành | Ngoại thành | Ngoại thành |
| Đơn đạt ngưỡng khu vực? | – | Không | Có | Không | Có |
| **Từ chối giao hàng** | X |  |  |  |  |
| **Tính phí 30.000 đồng** |  | X |  |  |  |
| **Miễn phí giao hàng** |  |  | X |  | X |
| **Tính phí 50.000 đồng** |  |  |  | X |  |

Điều kiện C2 được diễn giải theo ngưỡng của khu vực tương ứng. Đây là điều kiện dẫn xuất, không phải một ngưỡng cố định dùng cho mọi khu vực. Khi tạo test data, phải kiểm tra cả hai ngưỡng riêng và các giá trị biên sát dưới, đúng tại, sát trên. Nếu khu vực có thêm loại hoặc chính sách ưu đãi khác, cần mở rộng miền giá trị hoặc thêm điều kiện tương ứng.

## 9. Rà soát chất lượng bảng quyết định

Một bảng quyết định có thể trông đầy đủ nhưng vẫn chứa lỗi mô hình hóa. Cần kiểm tra cả điều kiện, miền giá trị, quy tắc và hành động.

### 9.1. Tính đầy đủ

- Mọi điều kiện liên quan đã được liệt kê chưa?
- Mỗi điều kiện đã có đầy đủ miền giá trị trong phạm vi chưa?
- Có tổ hợp hợp lệ nào chưa có quy tắc không?
- Có trường hợp biên hoặc trạng thái quan trọng bị bỏ qua không?
- Có nhánh lỗi, từ chối hoặc tác dụng phụ nào chưa được mô tả không?

Tính đầy đủ không nhất thiết đồng nghĩa phải liệt kê mọi tổ hợp lý thuyết. Nếu chọn bao phủ rút gọn, phải nêu tiêu chí và chứng minh các quy tắc còn lại được bao phủ hoặc không thuộc phạm vi.

### 9.2. Tính nhất quán

- Một tổ hợp có bị gán hai hành động mâu thuẫn không?
- Hai quy tắc trùng điều kiện nhưng có hành động khác nhau không?
- Có hành động bắt buộc bị thiếu ở một quy tắc không?
- Don't care có thực sự không ảnh hưởng đến kết quả không?
- Miền giá trị có chồng lấn hoặc bỏ trống không mong muốn không?

Nếu hai quy tắc trùng điều kiện nhưng hành động khác nhau, bảng đang mâu thuẫn hoặc thiếu điều kiện phân biệt. Cần quay lại yêu cầu để xác định quy tắc đúng.

### 9.3. Tính khả thi

Một tổ hợp có thể không thể xảy ra trong hệ thống, nhưng phải có lý do rõ ràng. Ví dụ, trạng thái đơn **CANCELLED** và **CONFIRMED** có thể loại trừ nhau. Nếu không có ràng buộc trong yêu cầu hoặc mô hình dữ liệu, không được tự loại tổ hợp chỉ vì nó ít gặp.

### 9.4. Tính truy vết

Mỗi điều kiện và hành động nên liên kết với yêu cầu hoặc quy tắc nguồn. Mỗi cột quy tắc được chọn để kiểm thử nên có Rule ID ổn định. Test case cần tham chiếu đến Rule ID và dữ liệu dùng để kích hoạt quy tắc.

Ví dụ:

| Requirement ID | Condition ID | Rule ID | Test Case ID | Bằng chứng |
|---|---|---|---|---|
| BR-VCH-01 | C1–C5 | R6 | TC-VCH-06 | API response, discount amount, redemption record |
| BR-VCH-02 | C4 | R4 | TC-VCH-04 | Giá trị tiền hàng, mã lỗi, lịch sử sử dụng |
| BR-SHIP-01 | C1–C3 | R2–R5 | TC-SHIP-01 đến 04 | Khu vực, phí giao hàng, tổng tiền |

Liên kết này giúp xác định yêu cầu chưa có test, quy tắc bị ảnh hưởng khi yêu cầu đổi và test hồi quy cần chạy sau khi sửa lỗi.

## 10. Chuyển bảng quyết định thành test case

Không phải lúc nào một cột quy tắc cũng tương ứng đúng một test case. Một quy tắc có thể cần nhiều test case để kiểm tra các giá trị đại diện hoặc giá trị biên trong miền. Ngược lại, một test case có thể xác minh nhiều hành động nếu chúng cùng thuộc một tình huống và kết quả vẫn dễ chẩn đoán.

Với mỗi quy tắc được chọn:

1. Gán Rule ID.
2. Xác định dữ liệu đầu vào để tạo đúng giá trị của từng điều kiện.
3. Ghi tiền điều kiện và trạng thái nền.
4. Thực hiện hành động khởi tạo quyết định.
5. Xác minh mọi hành động bắt buộc.
6. Xác minh hành động bị cấm không xảy ra.
7. Lưu bằng chứng và liên kết Requirement ID.

Ví dụ, với quy tắc R6 của voucher, test cần kiểm tra phản hồi chấp nhận, số tiền giảm, trạng thái tổng tiền sau giảm và bản ghi sử dụng được tạo đúng một lần. Nếu chỉ kiểm tra thông báo “áp dụng thành công”, chưa đủ chứng minh các hành động còn lại đúng.

### 10.1. Bao phủ quy tắc và bao phủ điều kiện

Hai cách đo này trả lời các câu hỏi khác nhau:

- **Bao phủ quy tắc (rule coverage):** mỗi quy tắc được chọn trong bảng đã được thực thi ít nhất một lần chưa?
- **Bao phủ điều kiện (condition coverage):** mỗi điều kiện và các giá trị của nó đã được kiểm tra chưa?

Một bộ test có thể đạt bao phủ quy tắc cho bảng rút gọn nhưng chưa kiểm tra mọi giá trị của một miền nhiều giá trị. Ngược lại, từng điều kiện có thể được kiểm tra đúng/sai riêng lẻ nhưng một tổ hợp quan trọng vẫn chưa được chạy.

Khi báo cáo, cần nêu rõ tiêu chí. Nếu bảng có 6 quy tắc và 5 quy tắc đã chạy, có thể báo 5/6 quy tắc. Không nên ghi “100% decision coverage” nếu chỉ mới kiểm tra mỗi điều kiện một lần.

### 10.2. Giảm số lượng quy tắc có kiểm soát

Có thể rút gọn bảng bằng cách:

- Gộp các giá trị dẫn đến cùng hành động khi yêu cầu xác nhận chúng tương đương.
- Dùng don't care cho điều kiện không ảnh hưởng trong quy tắc đó.
- Loại tổ hợp bất khả thi có căn cứ.
- Chọn tiêu chí bao phủ theo rủi ro thay vì toàn bộ tổ hợp khi phù hợp.

Sau khi rút gọn, cần rà soát lại để bảo đảm không mất nhánh có hành động khác, mã lỗi khác hoặc tác dụng phụ khác. Một bảng ngắn hơn chỉ tốt khi vẫn giữ nguyên ý nghĩa nghiệp vụ.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Liệt kê điều kiện quá chung | Không xác định được dữ liệu và nhánh cần kiểm tra | Tách thành yếu tố độc lập, quan sát được |
| Miền giá trị không đầy đủ | Có giá trị không được phân loại | Kiểm tra toàn bộ phạm vi và ngoại lệ |
| Các miền chồng lấn | Một giá trị có thể rơi vào nhiều quy tắc | Định nghĩa khoảng và giới hạn bao gồm rõ ràng |
| Gộp nhiều trạng thái khác nhau thành Có/Không | Mất khác biệt về hành động hoặc mã lỗi | Giữ miền trạng thái riêng khi cần |
| Dùng don't care tùy tiện | Bỏ qua điều kiện thực sự làm thay đổi kết quả | Chỉ dùng khi mọi giá trị đều cho cùng hành động |
| Không liệt kê tác dụng phụ | Bảng chỉ mô tả phản hồi mà bỏ qua thay đổi dữ liệu | Thêm hàng hành động cho ghi nhận, cập nhật và sự kiện |
| Bỏ tổ hợp không có căn cứ | Có thể bỏ sót lỗi ở nhánh hợp lệ | Ghi lý do bất khả thi hoặc đưa vào phạm vi kiểm tra |
| Chỉ kiểm tra một quy tắc thành công | Bỏ qua nhánh từ chối và ngoại lệ | Tạo test cho các quy tắc có rủi ro |
| Nhầm bao phủ điều kiện với bao phủ quy tắc | Báo cáo đánh giá quá mức | Theo dõi hai tiêu chí riêng |
| Không liên kết Rule ID với test case | Khó truy vết khi yêu cầu thay đổi | Dùng mã ổn định cho yêu cầu, điều kiện, quy tắc và test |

## 12. Mẫu ghi nhận bảng quyết định

Có thể dùng cấu trúc sau trong tài liệu yêu cầu hoặc công cụ quản lý kiểm thử:

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định hoặc chức năng được mô hình hóa |
| Requirement ID | Yêu cầu nguồn |
| Decision scope | Phạm vi và ranh giới quyết định |
| Condition ID / Name | Mã và tên điều kiện |
| Condition domain | Miền giá trị, đơn vị, khoảng và biên |
| Rule ID | Mã từng tổ hợp điều kiện |
| Condition entries | Giá trị của từng điều kiện trong quy tắc |
| Action ID / Name | Mã và tên hành động |
| Action entry | Hành động bắt buộc, bị cấm hoặc có điều kiện |
| Infeasible combinations | Tổ hợp không thể xảy ra và căn cứ |
| Don't-care rationale | Lý do điều kiện không ảnh hưởng |
| Test Case ID | Test case xác minh quy tắc |
| Evidence | Kết quả API, dữ liệu, trạng thái, log hoặc sự kiện |

Mẫu này giúp người review kiểm tra được bảng được tạo từ yêu cầu nào, mỗi miền giá trị có ý nghĩa gì và mỗi quy tắc đã được xác minh bằng test nào.

## 13. Checklist trước khi chốt bảng quyết định

**Điều kiện**
- Đã xác định đầy đủ các yếu tố có thể làm thay đổi quyết định chưa?
- Các điều kiện có tên rõ, nguồn dữ liệu và phạm vi cụ thể chưa?
- Có điều kiện trùng lặp hoặc điều kiện bị gộp quá mức không?

**Miền giá trị**
- Mỗi điều kiện đã có miền giá trị đầy đủ chưa?
- Các miền có loại trừ nhau và không bỏ sót giá trị ngoài dự kiến không?
- Giới hạn, đơn vị, trạng thái và giá trị mặc định đã rõ chưa?
- Có cần BVA cho các ngưỡng số hoặc thời gian không?

**Quy tắc và hành động**
- Mỗi cột có một tổ hợp điều kiện rõ ràng không?
- Các tổ hợp không thể xảy ra có căn cứ không?
- Don't care có thực sự không ảnh hưởng đến hành động không?
- Hành động bắt buộc, bị cấm và tác dụng phụ đã được liệt kê chưa?
- Có hành động mâu thuẫn hoặc quy tắc trùng nhau không?

**Test và truy vết**
- Mỗi quy tắc trong phạm vi có test case tương ứng chưa?
- Bao phủ quy tắc và bao phủ điều kiện có được theo dõi riêng không?
- Test case có dữ liệu, tiền điều kiện, expected result và bằng chứng không?
- Requirement ID, Condition ID, Rule ID và Test Case ID có liên kết được không?

## 14. Kết luận

Một bảng quyết định tốt bắt đầu từ danh sách điều kiện rõ ràng, miền giá trị đầy đủ và hành động được mô tả cụ thể. Điều kiện cho biết yếu tố nào chi phối quyết định; miền giá trị xác định các trường hợp có thể xảy ra; quy tắc kết hợp các giá trị; hành động mô tả phản hồi và thay đổi mà hệ thống phải thực hiện.

Khi kiểm tra tính đầy đủ, nhất quán và khả thi của các tổ hợp, bảng quyết định giúp phát hiện nhánh bị bỏ sót, quy tắc mâu thuẫn và yêu cầu chưa rõ. Liên kết từng quy tắc với test case, dữ liệu và bằng chứng thực thi giúp nhóm biến logic nghiệp vụ thành bộ kiểm thử có thể truy vết và đánh giá độ bao phủ có ý nghĩa.
