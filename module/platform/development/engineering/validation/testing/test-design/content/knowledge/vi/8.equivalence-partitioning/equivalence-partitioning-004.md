# Chọn đại diện cho từng lớp và giải thích lựa chọn

## Mục tiêu

Một miền đầu vào có thể chứa rất nhiều giá trị, nhưng nhiều giá trị trong số đó được hệ thống xử lý theo cùng một quy tắc. Kiểm thử từng giá trị là không khả thi và thường không làm tăng độ bao phủ tương ứng. Phân lớp tương đương (Equivalence Partitioning, EP) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng dẫn đến hành vi tương tự. Người thiết kế chọn một hoặc một số giá trị đại diện cho mỗi lớp, sau đó giải thích vì sao các giá trị đó đủ phù hợp để kiểm tra quy tắc.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, phân lớp tương đương giúp chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Kỹ thuật này giảm số lượng dữ liệu cần kiểm thử trong khi vẫn giữ độ bao phủ có ý nghĩa. Chất lượng của nó phụ thuộc vào cách xác định lớp, giả định về hành vi tương đương và lý do chọn đại diện; chỉ chia dữ liệu thành vài nhóm theo cảm tính sẽ không tạo ra một thiết kế đáng tin cậy.

Bài học này trình bày cách nhận diện lớp hợp lệ và không hợp lệ, kiểm tra lớp có bao phủ miền dữ liệu và tách biệt đúng hay không, chọn giá trị đại diện, xử lý nhiều đầu vào có quan hệ với nhau, kết hợp với kiểm thử giá trị biên và ưu tiên theo rủi ro, rồi ghi lại căn cứ để người khác có thể rà soát và tái lập.

## 1. Phân lớp tương đương là gì?

Một lớp tương đương là tập hợp các giá trị hoặc điều kiện mà theo quy tắc đã xác định, hệ thống được kỳ vọng xử lý theo cùng một cách. Các giá trị trong cùng lớp có thể khác nhau về mặt dữ liệu nhưng không làm thay đổi nhánh nghiệp vụ hoặc kết quả cần kiểm tra.

Ví dụ, nếu quy tắc cho phép người dùng từ 18 đến 65 tuổi đăng ký, miền tuổi có thể được chia thành ba lớp:

| Lớp | Miền giá trị | Hành vi kỳ vọng |
|---|---|---|
| EQ-AGE-01 | Nhỏ hơn 18 | Từ chối đăng ký vì chưa đủ tuổi |
| EQ-AGE-02 | Từ 18 đến 65, bao gồm hai đầu mút | Chấp nhận nếu các điều kiện khác đạt |
| EQ-AGE-03 | Lớn hơn 65 | Từ chối đăng ký vì vượt giới hạn tuổi |

Thay vì thử mọi số tuổi, có thể chọn 17, 35 và 66 làm đại diện ban đầu cho ba lớp. Giá trị 35 nằm bên trong lớp hợp lệ; 17 và 66 đại diện cho hai lớp không hợp lệ. Những giá trị ngay sát ngưỡng như 18, 19, 64 và 65 sẽ được xem xét thêm khi thiết kế kiểm thử giá trị biên.

### 1.1. Vì sao các giá trị trong một lớp được xem là tương đương?

Tính tương đương không có nghĩa các giá trị giống nhau. Nó có nghĩa là các giá trị được kỳ vọng đi qua cùng quy tắc xử lý liên quan đến mục tiêu kiểm thử.

Ví dụ, nếu mọi mã bưu chính hợp lệ đều được chấp nhận theo cùng một quy tắc định dạng, các mã hợp lệ có thể thuộc một lớp. Nhưng nếu một số mã hợp lệ chỉ áp dụng cho vùng giao hàng đặc biệt, chúng có thể cần được tách thành lớp khác vì kết quả nghiệp vụ thay đổi.

Một lớp chỉ hợp lý khi có căn cứ từ yêu cầu, quy tắc, hợp đồng hoặc mô hình nghiệp vụ. Không gộp các giá trị chỉ vì chúng có cùng kiểu dữ liệu hoặc cùng định dạng.

### 1.2. Lớp hợp lệ và lớp không hợp lệ

Với mỗi đầu vào, thông thường cần xác định cả hai nhóm:

- **Lớp hợp lệ:** các giá trị thỏa mãn điều kiện và có thể tiếp tục xử lý.
- **Lớp không hợp lệ:** các giá trị vi phạm một quy tắc hoặc không được phép trong ngữ cảnh đó.

Lớp không hợp lệ có thể gồm nhiều nguyên nhân khác nhau. Ví dụ, thiếu trường bắt buộc, sai định dạng và vượt giới hạn độ dài có thể đều bị từ chối, nhưng thông báo, mã lỗi hoặc cách xử lý khác nhau. Khi kết quả khác nhau, cần tách chúng thành các lớp riêng.

## 2. Điều kiện để một tập lớp có chất lượng

Một phân hoạch tốt cần thỏa mãn hai tính chất cơ bản:

1. **Bao phủ miền (complete):** mọi giá trị trong phạm vi được xét đều thuộc ít nhất một lớp.
2. **Không chồng lấn (disjoint):** một giá trị không đồng thời thuộc nhiều lớp trong cùng một phân hoạch, trừ khi mô hình cho phép các chiều phân loại độc lập và đã nêu rõ.

Ngoài hai tính chất này, mỗi lớp phải có hành vi kỳ vọng nhất quán. Một bảng phân lớp có thể bao phủ đủ dữ liệu nhưng vẫn kém chất lượng nếu gộp các trường hợp có kết quả khác nhau.

### 2.1. Kiểm tra tính bao phủ

Hãy đặt câu hỏi: “Có giá trị nào trong miền đầu vào chưa được xếp vào lớp nào không?”

Với trường số nguyên, cần tính đến số âm, số 0, miền được phép, giá trị lớn hơn giới hạn và dữ liệu không phải số nếu đầu vào có thể nhận chuỗi. Với trường tùy chọn, cần phân biệt không truyền trường, truyền `null` và truyền chuỗi rỗng nếu hợp đồng xử lý chúng khác nhau.

### 2.2. Kiểm tra tính không chồng lấn

Các điều kiện lớp cần được viết chính xác. Ví dụ:

- Lớp A: tuổi nhỏ hơn 18.
- Lớp B: tuổi từ 18 đến 65, bao gồm hai đầu mút.
- Lớp C: tuổi lớn hơn 65.

Ba lớp này không chồng lấn và bao phủ các giá trị số nguyên của tuổi. Nếu viết “tuổi không quá 18” cho lớp A và “tuổi từ 18 trở lên” cho lớp B, giá trị 18 sẽ thuộc cả hai lớp. Khi đó phải sửa lại điều kiện trước khi chọn dữ liệu.

### 2.3. Kiểm tra sự nhất quán về hành vi

Đối với từng lớp, ghi rõ:

- Hệ thống có chấp nhận đầu vào hay không?
- Có nhánh xử lý hoặc mã lỗi riêng không?
- Có thông báo khác nhau không?
- Trạng thái dữ liệu có thay đổi không?
- Có tác động phụ hoặc lời gọi dependency không?

Nếu bất kỳ điểm nào khác nhau giữa các giá trị trong lớp, hãy xem xét tách lớp. Nếu sự khác biệt không thuộc mục tiêu hiện tại, ghi rõ phạm vi và lý do chưa kiểm tra.

## 3. Quy trình xây dựng lớp tương đương

### Bước 1: Xác định đầu vào và quy tắc nguồn

Đọc acceptance criteria, quy tắc nghiệp vụ và hợp đồng của chức năng. Liệt kê các đầu vào có thể làm thay đổi quyết định hoặc kết quả: kiểu dữ liệu, giá trị, trạng thái, vai trò, thời điểm, cấu hình hoặc dữ liệu từ dependency.

Ghi mã yêu cầu và phiên bản áp dụng. Không tự suy ra miền hợp lệ từ giao diện hoặc dữ liệu hiện có nếu đặc tả quy định khác.

### Bước 2: Xác định miền dữ liệu

Với mỗi đầu vào, mô tả toàn bộ miền có thể nhận trong phạm vi kiểm thử. Miền này có thể là:

- Khoảng số hoặc tập số nguyên.
- Tập giá trị enum hoặc trạng thái.
- Chuỗi theo định dạng và giới hạn độ dài.
- Ngày, giờ hoặc khoảng thời gian.
- Tệp theo loại, kích thước và nội dung.
- Vai trò, quyền hoặc trạng thái tài khoản.
- Tổ hợp của nhiều trường hoặc nhiều đối tượng.

Đừng bỏ qua dữ liệu sai kiểu nếu lớp giao tiếp cho phép gửi dữ liệu đó. Ví dụ, một API mong đợi số nguyên có thể nhận chuỗi, số thập phân hoặc giá trị `null`; các đầu vào này cần được phân lớp theo hợp đồng.

### Bước 3: Chia theo quy tắc làm thay đổi hành vi

Tìm các điều kiện làm hệ thống chuyển giữa chấp nhận, từ chối, cảnh báo, yêu cầu bổ sung hoặc xử lý theo nhánh khác. Mỗi vùng có cùng hành vi dự kiến là một ứng viên lớp.

Ví dụ với trường số lượng đặt hàng:

- Không phải số nguyên.
- Số nguyên nhỏ hơn hoặc bằng 0.
- Số nguyên dương không vượt số lượng khả dụng.
- Số nguyên dương vượt số lượng khả dụng.

Không gộp hai lớp cuối chỉ vì cả hai đều là số nguyên dương. Một lớp được chấp nhận, lớp còn lại bị từ chối.

### Bước 4: Tách các nguyên nhân có kết quả khác nhau

Hai đầu vào cùng bị từ chối vẫn có thể cần hai lớp riêng nếu mã lỗi, thông báo, trạng thái hoặc hành động tiếp theo khác nhau.

Ví dụ, tài khoản `LOCKED` và `DELETED` đều không thể đăng nhập, nhưng hệ thống có thể phải thông báo tài khoản bị khóa hoặc tài khoản không tồn tại theo chính sách. Nếu kỳ vọng khác nhau, giữ chúng thành các lớp riêng.

### Bước 5: Đặt mã lớp và mô tả kỳ vọng

Gán mã duy nhất cho từng lớp, nêu điều kiện chính xác và expected behavior. Mã lớp giúp liên kết giá trị đại diện với test case, kết quả và nguồn yêu cầu.

### Bước 6: Kiểm tra lại phân hoạch

Đối chiếu các lớp với miền đầu vào để phát hiện khoảng trống, chồng lấn và lớp không có ý nghĩa. Hỏi người hiểu nghiệp vụ xác nhận các trường hợp có ngoại lệ hoặc quy tắc phụ thuộc.

## 4. Chọn giá trị đại diện cho từng lớp

Giá trị đại diện là dữ liệu cụ thể được chọn để kiểm tra hành vi kỳ vọng của một lớp. Một đại diện tốt cần nằm đúng trong lớp, dễ tái lập và có khả năng làm lộ lỗi của quy tắc đang xét.

### 4.1. Ưu tiên giá trị điển hình nằm bên trong lớp

Với lớp là một khoảng rộng, chọn giá trị nằm đủ xa các biên để đại diện cho hành vi thông thường. Ví dụ, với tuổi từ 18 đến 65, tuổi 35 là giá trị điển hình. Chọn 18 làm đại diện duy nhất có thể khiến test case thực chất kiểm tra cả điểm biên, trong khi mục tiêu của EP là xác minh lớp hợp lệ nói chung.

Giá trị điển hình không nhất thiết là trung bình toán học. Hãy chọn dữ liệu có ý nghĩa nghiệp vụ và ít phụ thuộc vào giả định không liên quan. Với một lớp enum, chọn một trạng thái đại diện theo quy tắc. Với lớp chuỗi hợp lệ, chọn một chuỗi phổ biến nhưng vẫn tuân thủ định dạng và giới hạn.

### 4.2. Chọn đại diện có khả năng phân biệt lớp

Giá trị cần làm rõ lớp đang được kiểm tra. Nếu một chuỗi vừa sai định dạng vừa vượt độ dài, khi test thất bại sẽ không rõ quy tắc nào được kích hoạt. Để kiểm tra riêng từng lớp, chọn dữ liệu chỉ vi phạm một điều kiện tại một thời điểm.

Ví dụ:

| Lớp | Dữ liệu đại diện | Lý do |
|---|---|---|
| Chuỗi hợp lệ | `user@example.com` | Đúng định dạng và nằm trong giới hạn |
| Thiếu phần tên trước `@` | `@example.com` | Cô lập lỗi thiếu phần tên |
| Thiếu miền | `user@` | Cô lập lỗi thiếu miền |
| Thiếu ký tự `@` | `user.example.com` | Cô lập lỗi cấu trúc |
| Vượt độ dài tối đa | Chuỗi hợp lệ về cấu trúc nhưng dài hơn giới hạn | Cô lập quy tắc độ dài |

Các ví dụ trên chỉ minh họa cách phân lớp. Quy tắc email thực tế cần theo tiêu chuẩn và chính sách sản phẩm đã chọn; không nên tự giả định mọi địa chỉ email đều phải tuân theo một biểu thức đơn giản.

### 4.3. Dùng nhiều đại diện khi lớp rộng hoặc rủi ro cao

EP thường bắt đầu với một đại diện cho mỗi lớp, nhưng không bắt buộc chỉ được dùng một giá trị. Chọn nhiều đại diện khi:

- Lớp có nhiều dạng dữ liệu hoặc biến thể đáng kể.
- Có lịch sử lỗi ở một vùng con.
- Một số giá trị đi qua đường xử lý khác dù kết quả nghiệp vụ cuối cùng giống nhau.
- Dữ liệu có rủi ro cao hoặc ảnh hưởng lớn.
- Cần kiểm tra khác biệt về mã hóa, locale, định dạng hoặc nguồn dữ liệu.

Nếu lớp hợp lệ của chuỗi tên có thể chứa chữ Latin, chữ có dấu, khoảng trắng và ký tự Unicode, một giá trị ASCII duy nhất có thể không đủ để đại diện cho mọi đường xử lý. Có thể giữ chung lớp nghiệp vụ nhưng chọn thêm đại diện kỹ thuật cho các biến thể cần kiểm tra.

### 4.4. Tránh chọn đại diện gây nhiễu

Không chọn dữ liệu vi phạm nhiều quy tắc cùng lúc khi mục tiêu là kiểm tra một lớp cụ thể. Ví dụ, để kiểm tra “số lượng vượt tồn kho”, không dùng chuỗi `abc` vì nó còn vi phạm kiểu dữ liệu. Dùng một số nguyên dương lớn hơn số lượng khả dụng.

Tương tự, để kiểm tra tài khoản bị khóa, các điều kiện khác như mật khẩu, mã xác thực và dữ liệu yêu cầu nên được thiết lập hợp lệ nếu chúng không phải mục tiêu kiểm tra. Điều này giúp xác định nguyên nhân từ chối đúng với lớp đang xét.

## 5. Ví dụ chi tiết: phân lớp trường số lượng đặt hàng

Giả sử quy tắc đã được xác nhận:

- Số lượng phải là số nguyên.
- Số lượng phải lớn hơn 0.
- Số lượng không được vượt số lượng khả dụng tại thời điểm xác nhận.
- Khi yêu cầu bị từ chối, số lượng đang giữ không thay đổi.

Trong ví dụ này, giả sử hợp đồng trả cùng loại kết quả xác thực cho giá trị không biểu diễn được số nguyên, gồm chuỗi không chuyển đổi được và số thập phân. Nếu API quy định mã lỗi hoặc thông báo khác nhau cho hai dạng dữ liệu đó, cần tách chúng thành các lớp riêng.

Giả sử kho đang có 12 đơn vị khả dụng. Các lớp tương đương có thể được xác định như sau:

| Mã lớp | Điều kiện đầu vào | Hợp lệ? | Hành vi kỳ vọng |
|---|---|---|---|
| EQ-QTY-01 | Giá trị không biểu diễn được số nguyên, chẳng hạn chuỗi không chuyển đổi được hoặc số thập phân | Không | Từ chối do dữ liệu số lượng không hợp lệ |
| EQ-QTY-02 | Số nguyên nhỏ hơn hoặc bằng 0 | Không | Từ chối do số lượng phải dương |
| EQ-QTY-03 | Số nguyên từ 1 đến 12 | Có | Chấp nhận nếu các điều kiện khác đạt |
| EQ-QTY-04 | Số nguyên lớn hơn 12 | Không | Từ chối do vượt số lượng khả dụng |

### 5.1. Chọn đại diện

| Mã lớp | Giá trị đại diện | Giải thích lựa chọn |
|---|---:|---|
| EQ-QTY-01 | Chuỗi `abc` và số `5.5` | Hai dạng đầu vào khác nhau nhưng cùng kích hoạt quy tắc từ chối đã giả định; nếu hợp đồng phân biệt thì tách lớp |
| EQ-QTY-02 | `0` | Là số nguyên nhưng vi phạm điều kiện dương |
| EQ-QTY-03 | `5` | Là số nguyên dương nằm bên trong miền khả dụng 1–12 |
| EQ-QTY-04 | `15` | Là số nguyên dương nhưng lớn hơn tồn khả dụng 12 |

Các đại diện được chọn để mỗi test case chỉ kích hoạt một nguyên nhân chính. Nếu API có thể nhận `null` hoặc chuỗi rỗng, cần xác định chúng thuộc lớp nào hoặc tách lớp riêng nếu hợp đồng quy định phản hồi khác.

### 5.2. Chuyển đại diện thành test case

**TC-QTY-01 — Từ chối giá trị không biểu diễn được số nguyên**

- **Liên kết:** EQ-QTY-01 và quy tắc định kiểu số lượng.
- **Tiền điều kiện:** Kho có 12 đơn vị khả dụng; các dữ liệu khác hợp lệ.
- **Dữ liệu:** Chạy test case riêng với `quantity = "abc"`, sau đó với `quantity = 5.5`; cả hai là hai bộ dữ liệu đại diện của cùng lớp theo giả định hợp đồng trong ví dụ.
- **Hành động:** Gửi yêu cầu đặt số lượng được truyền trong trường `quantity`.
- **Kết quả kỳ vọng:** Yêu cầu bị từ chối theo hợp đồng dữ liệu; số lượng đang giữ không thay đổi.

**TC-QTY-02 — Chấp nhận số lượng nằm trong lớp hợp lệ**

- **Liên kết:** EQ-QTY-03 và quy tắc số lượng dương không vượt khả dụng.
- **Tiền điều kiện:** Kho có 12 đơn vị khả dụng.
- **Dữ liệu:** `quantity = 5`.
- **Hành động:** Gửi yêu cầu đặt 5 đơn vị.
- **Kết quả kỳ vọng:** Yêu cầu được chấp nhận; số lượng đang giữ tăng 5; số lượng khả dụng giảm còn 7 theo quy tắc.

**TC-QTY-03 — Từ chối số lượng vượt khả dụng**

- **Liên kết:** EQ-QTY-04 và quy tắc không vượt tồn.
- **Tiền điều kiện:** Kho có 12 đơn vị khả dụng.
- **Dữ liệu:** `quantity = 15`.
- **Hành động:** Gửi yêu cầu đặt 15 đơn vị.
- **Kết quả kỳ vọng:** Yêu cầu bị từ chối do vượt khả dụng; số lượng đang giữ và khả dụng giữ nguyên.

Các kết quả về mã lỗi hoặc thông báo cần được điền theo hợp đồng cụ thể. Ví dụ không tự đặt tên mã lỗi nếu tài liệu nguồn chưa quy định.

## 6. Phân lớp theo loại dữ liệu

### 6.1. Trường số và khoảng giá trị

Xác định kiểu, đơn vị, miền cho phép và các điều kiện ngưỡng. Có thể phân lớp thành:

- Sai kiểu hoặc không thể chuyển đổi.
- Nhỏ hơn miền cho phép.
- Nằm trong miền cho phép.
- Lớn hơn miền cho phép.
- Giá trị đặc biệt như 0, số âm, vô cực hoặc giá trị không phải số nếu định dạng đầu vào hỗ trợ.

Tách lớp khi các nguyên nhân hoặc kết quả khác nhau. Ví dụ, số âm và số 0 có thể cùng bị từ chối nhưng có thể mang ý nghĩa nghiệp vụ khác nhau; nếu thông báo hoặc xử lý khác, hãy tách riêng.

### 6.2. Chuỗi và định dạng

Với chuỗi, xem xét:

- Không có trường, `null`, chuỗi rỗng và chỉ chứa khoảng trắng.
- Đúng định dạng và nằm trong độ dài cho phép.
- Sai cấu trúc hoặc thiếu thành phần bắt buộc.
- Quá ngắn hoặc quá dài.
- Chứa ký tự ngoài tập được cho phép.
- Chứa ký tự Unicode, dấu, ký tự tổ hợp hoặc khoảng trắng đặc biệt.

Không mặc định các trường hợp trống tương đương. Với một trường tùy chọn, thiếu trường có thể được chấp nhận trong khi chuỗi rỗng có thể bị từ chối; với trường bắt buộc, cả hai có thể không hợp lệ nhưng vẫn có phản hồi khác nhau.

### 6.3. Enum và trạng thái

Với trường trạng thái, liệt kê các giá trị được định nghĩa và các giá trị ngoài danh sách. Tuy nhiên, không gộp tất cả trạng thái đã biết vào một lớp nếu quyền hoặc hành vi khác nhau.

Ví dụ cho chức năng đăng nhập:

| Trạng thái tài khoản | Lớp | Kết quả kỳ vọng |
|---|---|---|
| `ACTIVE` | Hợp lệ | Tiếp tục xác thực thông tin đăng nhập |
| `LOCKED` | Không hợp lệ, bị khóa | Từ chối theo chính sách khóa |
| `PENDING_VERIFICATION` | Chưa xác minh | Yêu cầu hoàn tất xác minh nếu quy tắc quy định |
| `DELETED` | Đã xóa | Từ chối truy cập theo chính sách |
| Giá trị enum không được hỗ trợ | Dữ liệu không hợp lệ | Từ chối theo hợp đồng |

Mỗi trạng thái có thể dẫn đến một kết quả khác nhau, do đó không nên gộp chúng thành một lớp “không hoạt động” nếu mục tiêu là kiểm tra các nhánh xác thực.

### 6.4. Ngày và thời gian

Với ngày giờ, các lớp có thể gồm:

- Định dạng hợp lệ và ngày tồn tại.
- Định dạng sai.
- Ngày không tồn tại, ví dụ ngày 31 của tháng chỉ có 30 ngày.
- Ngày trước, trong hoặc sau khoảng hiệu lực.
- Thời điểm đúng tại biên hiệu lực.
- Thời điểm có múi giờ hoặc độ chính xác khác nhau.

Nếu quy tắc chỉ cho phép đặt lịch trong tương lai, có thể có lớp ngày quá khứ, ngày hiện tại theo múi giờ quy định và ngày tương lai hợp lệ. Cần xác định “hiện tại” được tính theo múi giờ nào và thời điểm nào được dùng để quyết định.

### 6.5. Tệp tải lên

Với tệp, phân lớp theo các điều kiện có thể ảnh hưởng đến quyết định:

- Loại tệp được hỗ trợ.
- Loại tệp không được hỗ trợ.
- Kích thước trong giới hạn.
- Kích thước vượt giới hạn.
- Tệp rỗng hoặc nội dung không đọc được.
- Phần mở rộng và kiểu nội dung không khớp.
- Nội dung hợp lệ hoặc vi phạm cấu trúc yêu cầu.

Không chỉ dựa vào phần mở rộng tên tệp nếu hợp đồng yêu cầu kiểm tra nội dung. Một tệp có tên `.pdf` chưa chắc chứa dữ liệu PDF hợp lệ.

### 6.6. Vai trò và quyền truy cập

Phân lớp theo vai trò, chủ sở hữu, phạm vi tổ chức hoặc quan hệ chia sẻ. Ví dụ, với hành động xem hồ sơ:

- Chủ sở hữu có quyền xem.
- Người cùng tổ chức được chia sẻ quyền.
- Người ngoài phạm vi không có quyền.
- Tài khoản chưa xác thực.
- Tài khoản bị vô hiệu hóa.

Không gộp “chưa xác thực”, “đã xác thực nhưng không có quyền” và “tài khoản bị vô hiệu hóa” nếu phản hồi hoặc quy trình xử lý khác nhau.

## 7. Nhiều đầu vào và nguy cơ tổ hợp

Một chức năng thường có nhiều trường đầu vào. Mỗi trường có thể được chia thành nhiều lớp; nếu lấy tích Descartes của tất cả lớp, số tổ hợp có thể tăng rất nhanh.

Ví dụ, một yêu cầu đặt hàng có ba trường:

- Số lượng: 4 lớp.
- Trạng thái tài khoản: 3 lớp.
- Phương thức giao hàng: 3 lớp.

Kiểm tra mọi tổ hợp sẽ tạo ra 4 × 3 × 3 = 36 trường hợp. Không phải mọi tổ hợp đều hợp lệ hoặc có giá trị kiểm thử như nhau.

### 7.1. Xác định lớp độc lập và lớp có quan hệ

Trước tiên, kiểm tra quy tắc có phụ thuộc giữa các trường không. Ví dụ, phương thức giao hàng chỉ được chọn khi địa chỉ nằm trong vùng phục vụ; số lượng đặt phải được so với tồn kho tại thời điểm xác nhận; trạng thái tài khoản quyết định người dùng có thể gửi yêu cầu hay không.

Nếu hai trường có quan hệ, không thể chọn đại diện độc lập rồi mặc định tổ hợp là hợp lệ. Cần mô hình hóa điều kiện phụ thuộc hoặc dùng bảng quyết định để xác định các tổ hợp có ý nghĩa.

### 7.2. Giữ một biến mục tiêu, cố định các biến còn lại

Để kiểm tra một lớp của trường cụ thể, thường nên giữ các trường khác ở giá trị hợp lệ, ổn định. Cách này giúp cô lập nguyên nhân.

Ví dụ, để kiểm tra lớp “số lượng vượt khả dụng”, hãy dùng tài khoản đang hoạt động và phương thức giao hàng hợp lệ. Không đồng thời dùng tài khoản bị khóa vì khi đó hệ thống có thể từ chối trước khi kiểm tra số lượng.

### 7.3. Khi nào cần kiểm tra kết hợp?

Kiểm tra kết hợp khi quy tắc có điều kiện phụ thuộc, có tương tác giữa nhiều trường hoặc rủi ro xuất phát từ tổ hợp. Có thể dùng:

- Bảng quyết định cho các điều kiện dẫn đến nhánh nghiệp vụ.
- Pairwise hoặc kỹ thuật tổ hợp có kiểm soát khi nhiều yếu tố tương tác nhưng không cần mọi tổ hợp.
- Kiểm thử theo rủi ro để bổ sung các tổ hợp có hậu quả lớn.
- Kiểm thử chuyển trạng thái nếu kết quả phụ thuộc vào trạng thái trước và sự kiện.

Kỹ thuật giảm tổ hợp không thay thế việc kiểm tra những tổ hợp bắt buộc theo yêu cầu. Ghi rõ tổ hợp nào đã chọn, tổ hợp nào bị loại và căn cứ cho quyết định.

## 8. Phân biệt phân lớp tương đương với kiểm thử giá trị biên

EP và Boundary Value Analysis (BVA) bổ sung cho nhau nhưng có mục tiêu khác nhau.

- **EP:** chọn đại diện cho các vùng có hành vi tương đương.
- **BVA:** tập trung vào các điểm chuyển giữa những vùng, nơi lỗi so sánh hoặc xử lý giới hạn thường xuất hiện.

Với miền tuổi hợp lệ từ 18 đến 65:

| Kỹ thuật | Giá trị ví dụ | Mục đích |
|---|---|---|
| EP lớp dưới | 17 | Đại diện cho lớp nhỏ hơn 18 |
| EP lớp hợp lệ | 35 | Đại diện cho lớp từ 18 đến 65 |
| EP lớp trên | 66 | Đại diện cho lớp lớn hơn 65 |
| BVA quanh biên dưới | 17, 18, 19 | Kiểm tra chuyển từ không hợp lệ sang hợp lệ |
| BVA quanh biên trên | 64, 65, 66 | Kiểm tra chuyển từ hợp lệ sang không hợp lệ |

Không nên gọi mọi giá trị đại diện là giá trị biên. Nếu chỉ chọn 35 để đại diện lớp hợp lệ, test case đó không chứng minh hệ thống xử lý đúng tại tuổi 18 hoặc 65. Các biên cần được kiểm tra riêng khi rủi ro hoặc quy tắc yêu cầu.

### 8.1. Lớp rời rạc và lớp không có điểm giữa

Một số lớp chỉ chứa một giá trị hoặc một vài giá trị rời rạc. Ví dụ, enum `PENDING`, `APPROVED`, `REJECTED` không có “giá trị giữa” theo nghĩa số học. Chọn một đại diện nghĩa là chọn một trạng thái thực tế của lớp và xác minh đúng hành vi.

Với miền số nguyên hẹp như chỉ cho phép số lượng từ 1 đến 2, hai giá trị hợp lệ đều có thể cần kiểm tra nếu mỗi giá trị đại diện cho một hành vi hoặc giới hạn khác nhau. Không áp dụng máy móc quy tắc “một lớp chỉ một test”.

## 9. Giải thích lựa chọn đại diện

Một thiết kế tốt không chỉ liệt kê dữ liệu mà còn ghi lý do vì sao giá trị đó được chọn. Lý do giúp người rà soát đánh giá lớp có hợp lý, đại diện có nằm đúng miền và còn khoảng trống nào chưa được kiểm tra.

Mỗi đại diện nên có các thông tin:

| Trường | Nội dung cần ghi |
|---|---|
| Requirement / Rule ID | Mã nguồn quy tắc đã xác nhận |
| Input field | Trường hoặc biến đầu vào |
| Equivalence class ID | Mã lớp duy nhất |
| Điều kiện lớp | Miền giá trị hoặc điều kiện chính xác |
| Expected behavior | Hành vi kỳ vọng của cả lớp |
| Representative value | Giá trị cụ thể được chọn |
| Lý do chọn | Vì sao giá trị nằm trong lớp và phù hợp mục tiêu |
| Các giá trị khác cần kiểm tra | Biên, biến thể kỹ thuật hoặc trường hợp rủi ro |
| Rủi ro / ưu tiên | Mức độ ảnh hưởng nếu lớp xử lý sai |

### 9.1. Ví dụ bảng giải thích đại diện

| Lớp | Miền | Đại diện | Lý do | Kiểm tra bổ sung |
|---|---|---|---|---|
| EQ-AGE-01 | Tuổi nhỏ hơn 18 | 17 | Số nguyên hợp lệ về kiểu nhưng thuộc lớp chưa đủ tuổi | BVA: 0, 17, 18 |
| EQ-AGE-02 | 18–65 | 35 | Nằm sâu trong miền được chấp nhận | BVA: 18, 19, 64, 65 |
| EQ-AGE-03 | Tuổi lớn hơn 65 | 66 | Số nguyên hợp lệ về kiểu nhưng vượt giới hạn | BVA: 65, 66, 67 |

Lý do không nên chỉ ghi “chọn ngẫu nhiên” hoặc “giá trị phổ biến”. Hãy giải thích mối quan hệ giữa dữ liệu và quy tắc đang được xác minh.

### 9.2. Ghi rõ giả định

Nếu lớp dựa trên giả định như “mọi chuỗi hợp lệ đều được xử lý theo cùng một cách”, hãy ghi giả định và xác nhận với chủ sở hữu yêu cầu. Nếu chưa xác nhận, không coi lớp là hoàn chỉnh.

Ví dụ, một mã quốc gia có thể có định dạng hợp lệ nhưng mức hỗ trợ khác nhau theo vùng. Nếu hệ thống áp dụng quy tắc khác nhau cho từng vùng, lớp “mã quốc gia hợp lệ” quá rộng và cần được chia nhỏ.

## 10. Mẫu thiết kế từ lớp đến test case

Một test case có thể dùng cấu trúc sau:

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất |
| Requirement ID | Acceptance criteria hoặc quy tắc nguồn |
| Class ID | Lớp tương đương được đại diện |
| Mục tiêu | Hành vi cần xác minh |
| Tiền điều kiện | Trạng thái và dữ liệu liên quan |
| Dữ liệu đại diện | Giá trị cụ thể và các trường phụ |
| Hành động | Thao tác hoặc sự kiện kích hoạt |
| Expected result | Phản hồi, trạng thái và tác động liên quan |
| Lý do lựa chọn | Vì sao dữ liệu đại diện lớp này |
| Bằng chứng | Nơi thu thập actual result |

Ví dụ với trường số lượng:

**TC-QTY-02 — Chấp nhận số lượng nằm trong lớp hợp lệ**

- **Requirement:** BR-QTY-01 — số lượng là số nguyên dương và không vượt khả dụng.
- **Class:** EQ-QTY-03 — số nguyên từ 1 đến số lượng khả dụng.
- **Đại diện:** 5, với số lượng khả dụng ban đầu là 12.
- **Lý do:** 5 nằm bên trong lớp hợp lệ, không trùng với điểm biên và không kích hoạt điều kiện từ chối khác.
- **Tiền điều kiện:** Tài khoản hoạt động; SKU có 12 đơn vị khả dụng; không có giao dịch đồng thời làm thay đổi tồn.
- **Hành động:** Gửi yêu cầu đặt 5 đơn vị.
- **Expected result:** Yêu cầu được chấp nhận; số lượng đang giữ tăng 5; số lượng khả dụng còn 7; bất biến tồn kho được duy trì.
- **Bằng chứng:** Mã yêu cầu, phản hồi và trạng thái tồn kho trước/sau.

Nếu cần kiểm tra riêng lớp “số lượng vượt khả dụng”, dùng một test case khác với số nguyên dương lớn hơn 12, đồng thời giữ các trường khác hợp lệ.

## 11. Ưu tiên đại diện theo rủi ro

Một lớp có thể có tác động lớn hơn lớp khác. Khi không thể kiểm tra mọi biến thể, ưu tiên các lớp có:

- Hậu quả nghiêm trọng nếu xử lý sai, như số tiền, quyền truy cập, dữ liệu hoặc giao dịch.
- Khả năng xảy ra cao trong sử dụng thực tế.
- Logic phức tạp hoặc thay đổi thường xuyên.
- Lịch sử lỗi hoặc phản hồi người dùng cho thấy vấn đề.
- Nhiều dependency hoặc trạng thái phụ thuộc.
- Khó phát hiện hoặc khó phục hồi khi xảy ra lỗi.

Ví dụ, với trường số lượng đặt hàng, lớp hợp lệ và lớp vượt khả dụng đều quan trọng. Nhưng nếu hệ thống từng có lỗi đặt trùng khi gửi đồng thời, cần thêm đại diện và test condition cho yêu cầu lặp hoặc cạnh tranh tồn kho. Đó là bổ sung theo rủi ro, không phải thay đổi định nghĩa lớp ban đầu.

Không dùng điểm rủi ro để bỏ qua yêu cầu bắt buộc. Nếu hợp đồng hoặc chính sách yêu cầu kiểm tra một lớp cụ thể, lớp đó vẫn phải có test case phù hợp.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chia lớp theo kiểu dữ liệu thay vì hành vi | Các giá trị trong cùng lớp có thể đi qua nhánh khác nhau | Dựa trên quy tắc và expected behavior |
| Lớp chồng lấn hoặc có khoảng trống | Không rõ một giá trị thuộc lớp nào | Viết điều kiện bằng toán tử và giới hạn rõ ràng; rà soát toàn miền |
| Gộp mọi đầu vào không hợp lệ | Bỏ sót thông báo hoặc cách xử lý khác nhau | Tách theo nguyên nhân và kết quả khác nhau |
| Chọn giá trị đại diện ở ngoài lớp | Test case không kiểm tra lớp được gắn nhãn | Xác minh từng giá trị với điều kiện lớp |
| Chọn một giá trị biên làm đại diện duy nhất cho lớp rộng | Không kiểm tra hành vi điển hình bên trong lớp | Dùng giá trị nội lớp cho EP và thêm BVA riêng |
| Chọn dữ liệu vi phạm nhiều quy tắc cùng lúc | Không cô lập được nguyên nhân | Giữ các trường khác hợp lệ khi kiểm tra một lớp |
| Mặc định một đại diện luôn đủ | Bỏ qua biến thể kỹ thuật hoặc rủi ro con | Chọn thêm đại diện khi lớp rộng, phức tạp hoặc có lịch sử lỗi |
| Phân lớp từng trường độc lập dù có phụ thuộc | Tạo tổ hợp không hợp lệ hoặc bỏ sót nhánh tương tác | Dùng bảng quyết định và mô hình hóa điều kiện phụ thuộc |
| Không giải thích lý do chọn | Khó rà soát và bảo trì dữ liệu | Ghi miền lớp, expected behavior và căn cứ chọn đại diện |
| Coi EP thay thế BVA | Bỏ sót lỗi tại điểm chuyển | Kết hợp hai kỹ thuật theo mục tiêu |

## 13. Checklist trước khi chốt phân lớp tương đương

- [ ] Đã xác định nguồn yêu cầu và miền đầu vào áp dụng.
- [ ] Các lớp được chia theo hành vi kỳ vọng, không chỉ theo kiểu dữ liệu.
- [ ] Mỗi lớp có điều kiện rõ ràng và mã định danh.
- [ ] Các lớp bao phủ miền được xét và không chồng lấn.
- [ ] Các lớp có expected behavior nhất quán.
- [ ] Các nguyên nhân từ chối khác nhau được tách khi kết quả khác nhau.
- [ ] Giá trị đại diện nằm bên trong đúng lớp.
- [ ] Giá trị được chọn cô lập mục tiêu và tránh vi phạm nhiều quy tắc không liên quan.
- [ ] Lý do chọn từng đại diện được ghi lại.
- [ ] Các lớp rộng hoặc rủi ro cao có thêm đại diện khi cần.
- [ ] Các trường đầu vào phụ thuộc được xem xét bằng tổ hợp có ý nghĩa.
- [ ] Giá trị biên được bổ sung bằng BVA khi có ngưỡng hoặc điểm chuyển.
- [ ] Mỗi test case liên kết đến yêu cầu, lớp và kết quả kỳ vọng.
- [ ] Giả định, ngoại lệ và khoảng trống kiểm thử được ghi nhận.

Phân lớp tương đương có ích khi mỗi lớp phản ánh một hành vi thực sự nhất quán và giá trị đại diện được chọn có căn cứ. Ghi rõ miền lớp, kết quả kỳ vọng và lý do lựa chọn giúp nhóm biết test case đang bao phủ điều gì, phần nào cần kiểm tra thêm và vì sao một bộ dữ liệu được xem là đủ cho mục tiêu hiện tại.
