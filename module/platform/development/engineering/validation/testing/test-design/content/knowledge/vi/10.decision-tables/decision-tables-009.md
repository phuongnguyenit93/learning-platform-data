# Kiểm tra chính sách giảm giá, phí hoặc phân quyền bằng bảng quyết định

Trong **VALIDATION_TESTING_TEST_DESIGN**, nhiều hành vi phụ thuộc đồng thời vào một số điều kiện nghiệp vụ. Một đơn hàng có thể được giảm giá theo hạng thành viên, mã ưu đãi và loại sản phẩm. Phí giao hàng có thể phụ thuộc khu vực, trọng lượng và phương thức vận chuyển. Quyền hoàn tiền có thể phụ thuộc danh tính, vai trò, trạng thái giao dịch và thời hạn xử lý. Nếu chỉ viết từng điều kiện thành các test riêng, nhóm có thể bỏ sót cách các điều kiện kết hợp với nhau.

Bảng quyết định (decision table) tổ chức điều kiện và hành động thành các quy tắc rõ ràng. Mỗi cột quy tắc mô tả một tổ hợp điều kiện và hành động tương ứng. Từ bảng, người thiết kế có thể xác định các trường hợp cần kiểm thử, phát hiện tổ hợp bị thiếu hoặc mâu thuẫn và liên kết test case với quy tắc nguồn.

Sau bài học, người học có thể:

- Phân biệt điều kiện, hành động và quy tắc trong bảng quyết định.
- Chuyển chính sách giảm giá, phí hoặc phân quyền thành bảng có cấu trúc.
- Liệt kê các tổ hợp điều kiện và nhận diện tổ hợp không khả thi.
- Dùng ký hiệu Có/Không và “không quan trọng” đúng cách.
- Rút gọn bảng mà vẫn giữ đủ hành vi và khả năng truy vết.
- Chuyển từng quy tắc có ý nghĩa thành test case với đầu vào và expected result cụ thể.
- Phát hiện quy tắc thiếu, chồng lấn, mâu thuẫn hoặc có thứ tự ưu tiên chưa rõ.

## 1. Bảng quyết định là gì?

Bảng quyết định là cách biểu diễn một tập quy tắc nghiệp vụ bằng các điều kiện đầu vào và hành động tương ứng. Bảng thường có bốn phần:

| Phần | Nội dung | Vai trò |
|---|---|---|
| Condition stub | Danh sách điều kiện | Nêu những yếu tố có thể ảnh hưởng quyết định |
| Condition entries | Giá trị của từng điều kiện trong mỗi quy tắc | Xác định tổ hợp điều kiện |
| Action stub | Danh sách hành động hoặc kết quả | Nêu hệ thống phải làm gì |
| Action entries | Hành động áp dụng trong từng quy tắc | Xác định kết quả cho tổ hợp đó |

Mỗi cột là một quy tắc (rule). Một quy tắc cho biết khi các điều kiện trong cột cùng thỏa mãn thì hệ thống phải thực hiện hành động nào.

Ví dụ đơn giản:

| Điều kiện / Hành động | R1 | R2 |
|---|---|---|
| Khách hàng là thành viên Gold? | Có | Không |
| Giá trị đơn đạt mức tối thiểu? | Có | Có |
| Áp dụng giảm giá thành viên? | Có | Không |

R1 và R2 là hai quy tắc khác nhau. Nếu chỉ mô tả “thành viên được giảm giá”, người đọc chưa biết điều kiện về giá trị đơn có ảnh hưởng hay không. Bảng quyết định buộc các điều kiện và kết quả phải được trình bày cùng nhau.

### Khi nào nên dùng bảng quyết định?

Bảng quyết định phù hợp khi:

- Kết quả phụ thuộc vào nhiều điều kiện Boolean hoặc các lớp dữ liệu.
- Có nhiều tổ hợp hợp lệ cần được phân biệt.
- Chính sách có ngoại lệ, điều kiện kết hợp hoặc thứ tự ưu tiên.
- Nhóm cần chứng minh mọi tổ hợp quan trọng đã được xem xét.
- Các quy tắc có thể được chuyển trực tiếp thành test case.

Ví dụ điển hình là áp dụng ưu đãi, tính phí, quyết định quyền, phê duyệt hồ sơ, điều kiện bảo hành, xác định hạn mức và xử lý trạng thái theo nhiều tiêu chí.

### Khi nào bảng quyết định không phải công cụ chính?

- Nếu hành vi chủ yếu là chuỗi bước và vòng lặp, mô hình luồng có thể dễ hiểu hơn.
- Nếu mục tiêu là kiểm tra chuyển trạng thái theo thời gian, mô hình trạng thái phù hợp hơn.
- Nếu chỉ có một trường số với một giới hạn, phân lớp tương đương và giá trị biên có thể đơn giản hơn.
- Nếu hành vi phụ thuộc vào nhiều sự kiện đồng thời hoặc thời gian phức tạp, cần kết hợp bảng với mô hình luồng hoặc trạng thái.

Bảng quyết định vẫn có thể bổ sung cho các mô hình này để mô tả điều kiện tại một điểm quyết định cụ thể.

## 2. Phân biệt điều kiện và hành động

Trước khi lập bảng, cần phân loại đúng thông tin.

**Điều kiện** là yếu tố được đánh giá để chọn quy tắc:

- Khách hàng có hạng Gold không?
- Mã ưu đãi còn hiệu lực không?
- Sản phẩm có thuộc danh sách được áp dụng không?
- Giao dịch đã thanh toán chưa?
- Người dùng có quyền hoàn tiền không?
- Địa chỉ giao hàng có nằm trong khu vực hỗ trợ không?

**Hành động** là kết quả hệ thống phải thực hiện:

- Áp dụng mức giảm.
- Tính phí giao hàng.
- Cho phép hoặc từ chối thao tác.
- Cập nhật trạng thái.
- Tạo hoặc không tạo bản ghi.
- Gửi thông báo hoặc ghi nhận lý do từ chối.

Không đặt hành động vào phần điều kiện. Ví dụ, “đơn được giảm giá” là hành động hoặc kết quả, không phải điều kiện. “Đơn đạt mức tối thiểu” mới là điều kiện.

### Viết điều kiện có thể đánh giá

Điều kiện nên có giá trị rõ ràng, chẳng hạn Có/Không, Đúng/Sai hoặc một lớp được xác định. Tránh các cụm không có tiêu chí:

- “Khách hàng tốt?”
- “Đơn hàng đủ lớn?”
- “Giao dịch hợp lệ?”

Hãy thay bằng điều kiện có thể xác định:

- “Khách hàng có hạng Gold?”
- “Giá trị hàng hóa lớn hơn hoặc bằng 500.000 VND?”
- “Giao dịch đang ở trạng thái Đã thanh toán?”

Nếu điều kiện có nhiều mức như loại tài khoản Cơ bản/Nâng cao/Doanh nghiệp, có thể dùng các lớp loại trừ nhau hoặc tạo bảng riêng theo loại tài khoản. Không ép điều kiện nhiều giá trị thành Có/Không nếu cách đó làm mất khác biệt nghiệp vụ.

### Viết hành động có thể xác minh

Hành động nên mô tả kết quả cụ thể. “Xử lý đơn” quá rộng. Có thể tách thành:

- Tính mức giảm theo chính sách.
- Cập nhật tổng tiền phải trả.
- Tạo dòng chiết khấu.
- Giữ nguyên phí vận chuyển.

Mỗi hành động cần có expected result tương ứng trong test case. Nếu chính sách yêu cầu không thay đổi dữ liệu khi bị từ chối, “giữ nguyên trạng thái đơn” cũng là một hành động/kết quả cần ghi nhận.

## 3. Ký hiệu và cấu trúc quy tắc

Với điều kiện Boolean, thường dùng:

- **Có / Y / T:** điều kiện đúng.
- **Không / N / F:** điều kiện sai.
- **–:** điều kiện không quan trọng đối với quy tắc đó.

Ký hiệu “–” thường được gọi là *don't care*. Nó có nghĩa giá trị điều kiện không ảnh hưởng đến hành động trong quy tắc đang xét. Nó không có nghĩa dữ liệu bị thiếu, không xác định hoặc người thiết kế chưa biết giá trị.

Ví dụ, nếu người dùng chưa đăng nhập thì yêu cầu hoàn tiền luôn bị từ chối, không cần xét vai trò hay trạng thái giao dịch để quyết định có cho phép hay không. Khi đó, các điều kiện sau đăng nhập có thể được ghi “–” trong quy tắc từ chối do chưa xác thực.

### Mỗi cột là một quy tắc

Đặt mã R1, R2, R3... cho các cột. Mã này cần ổn định để tham chiếu trong test case, báo cáo bao phủ và truy vết yêu cầu.

Nếu một quy tắc có nhiều hành động, ghi tất cả hành động liên quan. Không chỉ ghi hành động chính rồi bỏ qua tác động phụ như cập nhật trạng thái, tạo bản ghi hoặc phát thông báo.

### Phân biệt “không” với “không quan trọng”

Giả sử điều kiện là “Người dùng có quyền hoàn tiền?”:

- **Không:** đã xác định người dùng không có quyền.
- **–:** quyền không cần xét để quyết định kết quả trong quy tắc đó, ví dụ người dùng chưa xác thực.

Hai giá trị này có ý nghĩa khác nhau. Dùng nhầm có thể khiến test case bỏ qua một nhánh phân quyền quan trọng.

## 4. Quy trình xây dựng bảng quyết định

### Bước 1: Xác định phạm vi quyết định

Chọn một chính sách hoặc một điểm quyết định có đầu vào và kết quả rõ ràng. Nêu phạm vi, đối tượng và phiên bản quy tắc. Tránh gộp nhiều quyết định độc lập vào một bảng quá lớn.

Ví dụ: bảng này quyết định mức giảm cho một giỏ hàng; việc xác thực mã ưu đãi và việc tính phí vận chuyển có thể được mô tả ở bảng hoặc test khác nếu chúng có quy tắc riêng.

### Bước 2: Liệt kê điều kiện

Đọc yêu cầu, quy tắc nghiệp vụ và tiêu chí chấp nhận. Ghi tất cả điều kiện có thể làm thay đổi kết quả. Với từng điều kiện, xác định:

- Nguồn dữ liệu.
- Kiểu hoặc tập giá trị.
- Cách đánh giá đúng/sai.
- Quan hệ với các điều kiện khác.
- Trường hợp nào không thể xảy ra.

### Bước 3: Liệt kê hành động

Ghi các kết quả hệ thống có thể tạo ra. Bao gồm cả hành động chính, hành động phụ và tác động bị cấm khi chúng thuộc phạm vi chính sách.

### Bước 4: Liệt kê tổ hợp điều kiện

Với n điều kiện Boolean độc lập, số tổ hợp lý thuyết là \(2^n\). Ví dụ 3 điều kiện có 8 tổ hợp; 4 điều kiện có 16 tổ hợp.

Đây là số tổ hợp lý thuyết trước khi xét ràng buộc nghiệp vụ. Một số tổ hợp có thể không khả thi, hoặc nhiều tổ hợp có cùng hành động và có thể rút gọn bằng ký hiệu “–”.

### Bước 5: Xác định hành động cho từng tổ hợp

Với mỗi cột, xác định hệ thống phải làm gì. Nếu không biết hành động vì yêu cầu chưa rõ, ghi câu hỏi cần xác nhận. Không tự điền theo suy đoán.

### Bước 6: Kiểm tra tính đầy đủ và nhất quán

Đảm bảo mọi tổ hợp hợp lệ trong phạm vi đều có quy tắc. Kiểm tra không có hai quy tắc cùng khớp nhưng đưa ra hành động mâu thuẫn, trừ khi có cơ chế ưu tiên đã được quy định.

### Bước 7: Rút gọn có kiểm soát

Gộp các cột khi hành động giống nhau và khác biệt điều kiện không ảnh hưởng kết quả trong phạm vi đang xét. Dùng “–” cho điều kiện không quan trọng. Giữ lại mã quy tắc và dấu vết để có thể truy ngược các tổ hợp ban đầu.

### Bước 8: Chuyển quy tắc thành test case

Mỗi quy tắc có hành động khác biệt cần được bao phủ bởi ít nhất một test phù hợp. Chọn dữ liệu đại diện, tiền điều kiện, thao tác và expected result. Bổ sung kiểm thử giá trị biên cho điều kiện số hoặc ngày nếu có ngưỡng.

## 5. Ví dụ chính: bảng quyết định cho chính sách giảm giá

Giả sử một cửa hàng có chính sách minh họa đã được xác nhận:

- Khách hàng Gold được giảm 10% trên giá trị hàng hóa đủ điều kiện, tối đa 100.000 VND.
- Mã ưu đãi hợp lệ được giảm 5% trên giá trị hàng hóa đủ điều kiện.
- Nếu cả ưu đãi thành viên và mã ưu đãi cùng áp dụng, chỉ dùng mức giảm lớn hơn, không cộng dồn.
- Nếu hàng hóa không đủ điều kiện khuyến mãi, không áp dụng cả hai loại giảm giá.
- Phí vận chuyển không nằm trong cơ sở tính giảm và không bị giảm.

Để tập trung vào quyết định áp dụng giảm giá, điều kiện “có mã ưu đãi hợp lệ được nhập” có nghĩa mã đã vượt qua bước xác thực và có thể áp dụng. Mã sai hoặc hết hạn được kiểm tra riêng ở quy trình xác thực mã.

### Xác định điều kiện và hành động

Điều kiện:

- C1: Khách hàng có hạng Gold?
- C2: Có mã ưu đãi hợp lệ được nhập?
- C3: Hàng hóa trong giỏ đủ điều kiện khuyến mãi?

Hành động:

- A1: Áp dụng giảm thành viên 10%, tối đa 100.000 VND.
- A2: Áp dụng giảm mã ưu đãi 5%.
- A3: Nếu cả hai mức giảm đều áp dụng, chọn mức lớn hơn, không cộng dồn.
- A4: Không áp dụng giảm giá khi hàng hóa không đủ điều kiện.
- A5: Không giảm phí vận chuyển.

### Bảng quyết định rút gọn

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| **Điều kiện** | | | | | |
| C1. Khách hàng Gold? | Có | Có | Không | Không | – |
| C2. Có mã ưu đãi hợp lệ? | Có | Không | Có | Không | – |
| C3. Hàng hóa đủ điều kiện? | Có | Có | Có | Có | Không |
| **Hành động** | | | | | |
| A1. Tính giảm thành viên 10%, tối đa 100.000 | Có | Có | Không | Không | Không |
| A2. Tính giảm mã ưu đãi 5% | Có | Không | Có | Không | Không |
| A3. Chọn mức lớn hơn nếu cả hai cùng có | Có | Không | Không | Không | Không |
| A4. Không áp dụng giảm giá | Không | Không | Không | Có | Có |
| A5. Giữ nguyên phí vận chuyển | Có | Có | Có | Có | Có |

R1 bao phủ trường hợp cả hai ưu đãi cùng hợp lệ. Hệ thống tính từng mức rồi chọn mức lớn hơn. R2 chỉ có giảm thành viên. R3 chỉ có giảm mã ưu đãi. R4 không có ưu đãi nào được áp dụng. R5 gộp mọi trường hợp hàng hóa không đủ điều kiện, vì khi đó hạng thành viên và mã hợp lệ không làm thay đổi quyết định giảm giá.

Ký hiệu “–” ở R5 là có chủ đích: khi hàng hóa không đủ điều kiện, điều kiện Gold và mã ưu đãi không ảnh hưởng đến kết quả giảm giá. Điều này không thay thế việc kiểm tra riêng xem mã nhập vào có hợp lệ hay không.

### Tính expected result cho từng quy tắc

Giả sử giá trị hàng hóa đủ điều kiện là 800.000 VND và phí vận chuyển là 40.000 VND:

| Quy tắc | Điều kiện | Cách tính | Expected result |
|---|---|---|---|
| R1 | Gold, có mã hợp lệ, hàng đủ điều kiện | Thành viên: 80.000; mã: 40.000; chọn 80.000 | Tổng thanh toán 760.000 VND |
| R2 | Gold, không có mã hợp lệ, hàng đủ điều kiện | 10% × 800.000 = 80.000 | Tổng thanh toán 760.000 VND |
| R3 | Không Gold, có mã hợp lệ, hàng đủ điều kiện | 5% × 800.000 = 40.000 | Tổng thanh toán 800.000 VND |
| R4 | Không Gold, không có mã hợp lệ, hàng đủ điều kiện | Không có mức giảm | Tổng thanh toán 840.000 VND |
| R5 | Hàng không đủ điều kiện | Không áp dụng mức giảm | Tổng thanh toán 840.000 VND |

Trong R1, mức giảm 80.000 VND được chọn thay vì cộng 80.000 và 40.000. Phí vận chuyển 40.000 VND được cộng nguyên vẹn vào tổng thanh toán.

Kiểm tra thêm giới hạn mức giảm: nếu giá trị hàng hóa là 1.500.000 VND, mức giảm thành viên thô là 150.000 VND nhưng mức áp dụng bị giới hạn ở 100.000 VND. Nếu mã ưu đãi cho 5% tương đương 75.000 VND, R1 vẫn chọn mức thành viên 100.000 VND. Test này kiểm tra phép tính trong hành động A1, bổ sung cho việc bao phủ tổ hợp điều kiện.

### Chuyển quy tắc thành test case

| Test ID | Rule | Đầu vào chính | Expected result |
|---|---|---|---|
| TC-DT-DIS-01 | R1 | Gold; mã hợp lệ; hàng đủ điều kiện; giá trị hàng 800.000; phí 40.000 | Giảm 80.000, không cộng dồn 40.000 từ mã; tổng 760.000 VND |
| TC-DT-DIS-02 | R2 | Gold; không có mã hợp lệ; hàng đủ điều kiện; giá trị hàng 800.000 | Giảm 80.000; tổng 760.000 VND |
| TC-DT-DIS-03 | R3 | Không Gold; mã hợp lệ; hàng đủ điều kiện; giá trị hàng 800.000 | Giảm 40.000; tổng 800.000 VND |
| TC-DT-DIS-04 | R4 | Không Gold; không có mã hợp lệ; hàng đủ điều kiện; giá trị hàng 800.000; phí 40.000 | Không giảm; tổng 840.000 VND |
| TC-DT-DIS-05 | R5 | Gold hoặc không Gold; có hoặc không có mã; hàng không đủ điều kiện | Không giảm; phí vận chuyển giữ nguyên |
| TC-DT-DIS-06 | R1, giới hạn hành động A1 | Gold; mã hợp lệ; hàng đủ điều kiện; giá trị hàng 1.500.000; phí 40.000 | Mức giảm thành viên bị chặn ở 100.000; so sánh với mã 75.000 và chọn 100.000 |

TC-DT-DIS-06 là test bổ sung cho ngưỡng của công thức giảm giá, không phải một quy tắc tổ hợp mới. Có thể liên kết cùng lúc với R1 và yêu cầu quy định mức trần.

## 6. Ví dụ: bảng quyết định cho quyền hoàn tiền

Bảng quyết định đặc biệt hữu ích với chính sách phân quyền vì kết quả thường phụ thuộc vào nhiều điều kiện. Giả sử quy tắc minh họa là:

- Người dùng phải được xác thực.
- Chỉ vai trò có quyền hoàn tiền mới được thực hiện.
- Giao dịch phải ở trạng thái Đã thanh toán.
- Yêu cầu phải nằm trong thời hạn hoàn tiền.

Điều kiện:

- C1: Người dùng đã xác thực?
- C2: Người dùng có quyền hoàn tiền?
- C3: Giao dịch đã thanh toán?
- C4: Yêu cầu còn trong thời hạn?

Hành động:

- A1: Cho phép yêu cầu hoàn tiền.
- A2: Từ chối yêu cầu.
- A3: Không thay đổi số dư hoặc trạng thái giao dịch.
- A4: Ghi nhận lý do từ chối theo chính sách.

### Bảng quyết định rút gọn theo điều kiện chặn

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| **Điều kiện** | | | | | |
| C1. Người dùng đã xác thực? | Không | Có | Có | Có | Có |
| C2. Có quyền hoàn tiền? | – | Không | Có | Có | Có |
| C3. Giao dịch đã thanh toán? | – | – | Không | Có | Có |
| C4. Còn trong thời hạn? | – | – | – | Không | Có |
| **Hành động** | | | | | |
| A1. Cho phép hoàn tiền | Không | Không | Không | Không | Có |
| A2. Từ chối yêu cầu | Có | Có | Có | Có | Không |
| A3. Không thay đổi trạng thái/số dư | Có | Có | Có | Có | Không |
| A4. Ghi nhận lý do từ chối | Chưa xác thực | Thiếu quyền | Chưa thanh toán | Quá hạn | – |

R1 kiểm tra xác thực. Vì người dùng chưa xác thực, vai trò và trạng thái giao dịch không cần được xét để quyết định có cho phép hay không. R2 kiểm tra quyền sau khi xác thực. R3 kiểm tra trạng thái giao dịch. R4 kiểm tra thời hạn. Chỉ R5 thỏa mãn tất cả điều kiện và được phép hoàn tiền.

Việc dùng “–” dựa trên chính sách rằng hệ thống từ chối ngay khi gặp điều kiện chặn đầu tiên. Nếu sản phẩm phải trả về tất cả lý do từ chối cùng lúc, các điều kiện sau không thể bỏ qua; cần mở rộng bảng để biểu diễn các tổ hợp và tập lý do tương ứng.

### Test case đại diện

| Test ID | Rule | Thiết lập | Thao tác | Expected result |
|---|---|---|---|---|
| TC-DT-REF-01 | R1 | Phiên chưa xác thực | Gửi yêu cầu hoàn tiền | Từ chối xác thực; không thay đổi giao dịch hoặc số dư |
| TC-DT-REF-02 | R2 | Đã xác thực, không có quyền; giao dịch đã thanh toán và còn hạn | Gửi yêu cầu hoàn tiền | Từ chối do thiếu quyền; không hoàn tiền |
| TC-DT-REF-03 | R3 | Đã xác thực, có quyền; giao dịch chưa thanh toán | Gửi yêu cầu hoàn tiền | Từ chối do trạng thái giao dịch; không thay đổi số dư |
| TC-DT-REF-04 | R4 | Đã xác thực, có quyền; giao dịch đã thanh toán nhưng quá hạn | Gửi yêu cầu hoàn tiền | Từ chối do quá hạn; không tạo giao dịch hoàn tiền |
| TC-DT-REF-05 | R5 | Đã xác thực, có quyền; giao dịch đã thanh toán và còn hạn | Gửi yêu cầu hoàn tiền hợp lệ | Cho phép hoàn tiền theo số tiền và trạng thái được quy định |

R5 cần có thêm expected cụ thể về số tiền, mã giao dịch hoàn, trạng thái cuối và sự kiện kiểm toán nếu yêu cầu quy định. Bảng quyết định xác định nhánh; test case chi tiết hóa dữ liệu và kết quả quan sát.

## 7. Áp dụng bảng quyết định cho chính sách tính phí

Phí thường phụ thuộc vào nhiều yếu tố như khu vực, trọng lượng, kích thước, phương thức giao và loại dịch vụ. Bảng quyết định giúp phân biệt điều kiện tính phí với hành động áp dụng mức phí hoặc từ chối dịch vụ.

Ví dụ, giả sử:

- Giao nhanh chỉ được hỗ trợ ở nội thành.
- Giao tiêu chuẩn được hỗ trợ ở nội thành và ngoại thành.
- Kiện hàng phải có trọng lượng không vượt quá 20 kg.
- Phí cụ thể được tra theo bảng giá đã được phê duyệt.

Một bảng quyết định ở mức chính sách có thể là:

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---:|---:|---:|---:|---:|---:|
| Khu vực là nội thành? | Có | Có | Không | Không | Không | Không |
| Khu vực là ngoại thành? | – | – | Có | Có | Không | Không |
| Chọn giao nhanh? | Có | Không | Có | Không | Có | Không |
| Trọng lượng không vượt 20 kg? | Có | Có | Có | Có | Có | Có |
| **Hành động** | | | | | | |
| Cho phép phương thức giao | Giao nhanh | Giao tiêu chuẩn | Từ chối giao nhanh | Giao tiêu chuẩn | Từ chối khu vực | Từ chối khu vực |
| Tính phí | Theo bảng giá nhanh | Theo bảng giá chuẩn | Không tính phí giao nhanh | Theo bảng giá chuẩn | Không tính phí | Không tính phí |

R1 và R2 là hai lựa chọn ở nội thành; R3 và R4 là hai lựa chọn ở ngoại thành. R5 và R6 mô tả khu vực không hỗ trợ. Các trường hợp trọng lượng vượt 20 kg tạo quy tắc từ chối riêng, áp dụng bất kể khu vực và phương thức giao nếu chính sách quy định như vậy. Có thể biểu diễn thêm một quy tắc chặn với điều kiện trọng lượng vượt giới hạn và các điều kiện khác là “–”.

Khi viết test, dùng dữ liệu giá cụ thể từ bảng giá đã được duyệt. Không tự đặt mức phí nếu yêu cầu chưa cung cấp. Ngoài giá trị phí, cần kiểm tra phương thức được phép, thời gian dự kiến và việc không tạo đơn nếu yêu cầu bị từ chối.

## 8. Tính đầy đủ, nhất quán và rút gọn bảng

Một bảng quyết định hữu ích cần bao phủ các tổ hợp có thể xảy ra trong phạm vi và không tạo ra hành động mâu thuẫn.

### Kiểm tra tính đầy đủ

Tính đầy đủ nghĩa là mọi tổ hợp hợp lệ trong phạm vi đều được xử lý bởi ít nhất một quy tắc. Với bảng Boolean có n điều kiện độc lập, có \(2^n\) tổ hợp lý thuyết. So sánh các cột hiện có với tập tổ hợp đó, sau khi loại trừ tổ hợp bất khả thi theo nghiệp vụ.

Nếu còn tổ hợp không có quy tắc, hệ thống có thể có hành vi không được đặc tả. Ghi nhận câu hỏi hoặc bổ sung quy tắc sau khi chủ sở hữu nghiệp vụ xác nhận.

### Kiểm tra tính nhất quán

Tính nhất quán nghĩa là một tổ hợp không đồng thời khớp với hai quy tắc có hành động mâu thuẫn, trừ khi có thứ tự ưu tiên rõ ràng.

Ví dụ, cùng một tổ hợp vừa có hành động “cho phép hoàn tiền” vừa có hành động “từ chối do quá hạn” là mâu thuẫn nếu không có quy tắc ưu tiên. Cần xác định điều kiện loại trừ hoặc thứ tự đánh giá.

### Nhận diện tổ hợp không khả thi

Một số điều kiện không thể cùng đúng do ràng buộc dữ liệu:

- Giao dịch chưa thanh toán nhưng đã hoàn tiền thành công.
- Tài khoản chưa được tạo nhưng đã có số dư giao dịch.
- Sản phẩm bị ngừng bán nhưng vẫn được đánh dấu đủ điều kiện cho chiến dịch chỉ dành cho sản phẩm đang bán.

Không cần tạo test nghiệp vụ cho mọi tổ hợp không thể xuất hiện nếu hệ thống không nhận được chúng và không có hợp đồng yêu cầu xử lý. Tuy nhiên, nếu API có thể nhận dữ liệu không nhất quán hoặc dữ liệu lưu trữ có thể sai, cần test khả năng từ chối và bảo vệ tính toàn vẹn.

### Rút gọn bằng “không quan trọng”

Có thể thay nhiều cột bằng một quy tắc có dấu “–” khi điều kiện bị bỏ qua không làm thay đổi hành động.

Ví dụ, nếu mọi người dùng chưa xác thực đều bị từ chối hoàn tiền, không cần liệt kê riêng mọi vai trò và trạng thái giao dịch cho nhánh này. R1 trong bảng phân quyền đã rút gọn các tổ hợp đó.

Chỉ rút gọn khi:

- Hành động giống nhau trong mọi giá trị được gộp.
- Không có thông báo, nhật ký hoặc tác động phụ cần phân biệt.
- Không che khuất yêu cầu về thứ tự ưu tiên.
- Có thể truy ngược quy tắc rút gọn về các tổ hợp nguồn.

### Kiểm tra ưu tiên và thứ tự áp dụng

Một số chính sách có nhiều điều kiện cùng đúng nhưng hành động có thứ tự:

- Áp dụng ưu đãi thành viên trước hay mã ưu đãi trước?
- Kiểm tra quyền trước hay trạng thái giao dịch trước?
- Nếu nhiều khoản phí cùng áp dụng, khoản nào được miễn hoặc giới hạn?

Nếu kết quả phụ thuộc thứ tự, ghi rõ trong quy tắc và bảng. Không suy luận thứ tự từ cách sắp xếp các dòng. Nếu hệ thống chỉ cần trả một lý do từ chối, quy tắc ưu tiên phải được xác nhận. Nếu hệ thống trả tất cả lý do, bảng cần biểu diễn tập lý do thay vì chỉ một lý do.

## 9. Từ bảng quyết định đến test case

Mỗi quy tắc có hành động khác biệt cần được bao phủ bởi test case. Một quy tắc có thể cần nhiều test nếu có giá trị biên, công thức, trạng thái hoặc rủi ro bổ sung.

Quy trình chuyển đổi:

1. Chọn một cột quy tắc.
2. Chuyển giá trị điều kiện thành tiền điều kiện và dữ liệu đầu vào.
3. Xác định thao tác kích hoạt quyết định.
4. Chuyển từng hành động thành expected result có thể quan sát.
5. Kiểm tra cả tác động phụ và tác động bị cấm.
6. Gắn Rule ID, Requirement ID và Risk ID vào test case.
7. Bổ sung trường hợp biên cho các điều kiện số, ngày hoặc ngưỡng.

### Mẫu test case từ một quy tắc

~~~text
Test ID:
Rule ID:
Tên test:
Mục tiêu:
Yêu cầu nguồn:

Tiền điều kiện:
- Điều kiện 1:
- Điều kiện 2:
- Trạng thái ban đầu:

Dữ liệu đầu vào:
- Giá trị:
- Đơn vị / định dạng:

Thao tác:
1.
2.

Expected result:
- Hành động chính:
- Giá trị hoặc phí:
- Trạng thái:
- Dữ liệu được tạo/cập nhật:
- Tác động không được xảy ra:
~~~

Không phải quy tắc nào cũng cần một test riêng nếu các quy tắc được gộp có cùng hành vi và điều kiện “–” đã được xác minh. Nhưng phải giữ bằng chứng rằng các tổ hợp được gộp thực sự tương đương trong phạm vi.

## 10. Độ bao phủ bảng quyết định

Có thể đánh giá độ bao phủ theo nhiều mức:

- **Bao phủ quy tắc:** mỗi cột quy tắc cần thiết có ít nhất một test được thực thi.
- **Bao phủ điều kiện:** mỗi điều kiện đã được kiểm tra ở cả giá trị Có và Không khi các giá trị đó khả thi.
- **Bao phủ hành động:** mỗi hành động quan trọng đã được kích hoạt ít nhất một lần.
- **Bao phủ tổ hợp:** các tổ hợp điều kiện quan trọng đã được kiểm tra, kể cả tổ hợp tương tác có rủi ro cao.
- **Bao phủ ngoại lệ:** các quy tắc từ chối, không áp dụng, giữ nguyên dữ liệu hoặc xử lý lỗi đã được kiểm tra.

Bao phủ quy tắc không tự động bảo đảm mọi giá trị trong mỗi lớp đã được kiểm tra. Nếu điều kiện chứa ngưỡng, cần kết hợp giá trị biên. Nếu có nhiều giá trị phân loại, cần xác nhận lớp tương đương phù hợp.

### Ví dụ ma trận truy vết

| Rule ID | Điều kiện chính | Test ID | Bằng chứng cần có |
|---|---|---|---|
| R1 | Gold + mã hợp lệ + hàng đủ điều kiện | TC-DT-DIS-01 | Mức lớn hơn được chọn, không cộng dồn |
| R2 | Gold + không mã + hàng đủ điều kiện | TC-DT-DIS-02 | Giảm thành viên đúng |
| R3 | Không Gold + mã hợp lệ + hàng đủ điều kiện | TC-DT-DIS-03 | Giảm mã đúng |
| R4 | Không Gold + không mã + hàng đủ điều kiện | TC-DT-DIS-04 | Không giảm |
| R5 | Hàng không đủ điều kiện | TC-DT-DIS-05 | Không giảm, phí vận chuyển giữ nguyên |

Khi một quy tắc thay đổi, có thể tìm test case liên quan trực tiếp qua Rule ID. Nếu điều kiện được thêm hoặc xóa, rà soát lại số tổ hợp và các cột bị ảnh hưởng.

## 11. Những lỗi thường gặp khi dùng bảng quyết định

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Bỏ sót một điều kiện ảnh hưởng quyết định | Bảng không bao phủ đầy đủ chính sách | Đối chiếu yêu cầu, quy tắc và ngoại lệ |
| Đặt hành động vào phần điều kiện | Không rõ điều gì kích hoạt kết quả | Tách condition stub và action stub |
| Dùng “–” như giá trị không biết | Che giấu dữ liệu chưa xác định | Chỉ dùng khi điều kiện thật sự không ảnh hưởng |
| Gom các tổ hợp có hành động khác nhau | Bỏ sót nhánh nghiệp vụ | Tách quy tắc theo kết quả |
| Rút gọn quá sớm | Mất dấu vết tổ hợp ban đầu | Lập bảng đầy đủ rồi mới rút gọn |
| Không ghi quy tắc ưu tiên | Hai hành động có thể mâu thuẫn | Xác nhận thứ tự hoặc định nghĩa kết quả kết hợp |
| Không loại trừ tổ hợp bất khả thi | Tạo test không có ý nghĩa hoặc expected sai | Ghi ràng buộc và lý do loại trừ |
| Chỉ kiểm tra hành động chính | Bỏ sót trạng thái, dữ liệu và tác động phụ | Thêm expected cho tác động liên quan |
| Không liên kết Rule ID với test | Khó chứng minh độ bao phủ | Duy trì ma trận truy vết |
| Xem bảng quyết định là đủ cho giá trị biên | Bỏ sót lỗi ngay tại ngưỡng số hoặc ngày | Kết hợp phân lớp và kiểm thử giá trị biên |

## 12. Checklist trước khi duyệt bảng quyết định

- [ ] Phạm vi quyết định và nguồn quy tắc được xác định.
- [ ] Điều kiện được tách khỏi hành động.
- [ ] Mỗi điều kiện có giá trị hoặc lớp có thể đánh giá.
- [ ] Mỗi hành động mô tả kết quả có thể xác minh.
- [ ] Các tổ hợp điều kiện khả thi đã được liệt kê hoặc giải thích.
- [ ] Mỗi quy tắc có mã định danh ổn định.
- [ ] Ký hiệu Có/Không và “–” được dùng đúng nghĩa.
- [ ] Không có tổ hợp hợp lệ bị bỏ trống.
- [ ] Không có hai quy tắc mâu thuẫn cùng áp dụng nếu chưa có ưu tiên rõ.
- [ ] Tổ hợp không khả thi có lý do loại trừ.
- [ ] Việc rút gọn không làm mất hành vi hoặc dấu vết truy vết.
- [ ] Các giá trị biên của điều kiện số/ngày có test bổ sung.
- [ ] Mỗi quy tắc quan trọng liên kết với test case và expected result.
- [ ] Tác động phụ, trạng thái và dữ liệu không được thay đổi được kiểm tra khi liên quan.

## Kết luận

Bảng quyết định giúp chuyển chính sách nhiều điều kiện thành các quy tắc có thể đọc, review và kiểm thử. Khi tách rõ điều kiện và hành động, kiểm tra tính đầy đủ và nhất quán, dùng “không quan trọng” có kiểm soát và gắn Rule ID với test case, nhóm có thể phát hiện tổ hợp bị bỏ sót hoặc mâu thuẫn. Kết hợp bảng quyết định với giá trị biên và kiểm thử theo rủi ro giúp tăng độ bao phủ có ý nghĩa cho chính sách giảm giá, tính phí và phân quyền.
