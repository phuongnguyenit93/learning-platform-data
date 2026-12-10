# Kết hợp giá trị biên với phân lớp để giảm test trùng

## Mục tiêu và phạm vi

Phân lớp tương đương và phân tích giá trị biên là hai kỹ thuật thiết kế kiểm thử hộp đen thường được dùng cùng nhau. Phân lớp tương đương chia miền đầu vào thành các nhóm được kỳ vọng có hành vi giống nhau; phân tích giá trị biên tập trung vào các điểm ở sát ranh giới giữa những nhóm đó. Kết hợp hai kỹ thuật giúp chọn một tập dữ liệu có mục tiêu rõ, kiểm tra được các lớp quan trọng và giảm những trường hợp lặp lại mà không làm mất độ bao phủ có ý nghĩa.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết. Vì vậy, việc giảm test trùng phải dựa trên hành vi và rủi ro cần kiểm tra, không chỉ dựa trên số lượng dòng dữ liệu. Hai test case có giá trị đầu vào giống nhau vẫn có thể cần thiết nếu chúng kiểm tra vai trò, trạng thái, luồng xử lý hoặc tác động khác nhau. Ngược lại, nhiều test case khác dữ liệu nhưng cùng kiểm tra một lớp, một quy tắc và cùng kết quả có thể được gom hoặc thay bằng các đại diện tốt hơn.

Sau bài học, người học có thể:

- Phân biệt mục tiêu và phạm vi của phân lớp tương đương với phân tích giá trị biên.
- Xác định lớp hợp lệ, không hợp lệ và ranh giới từ yêu cầu có điều kiện hoặc miền giá trị.
- Chọn giá trị đại diện và các điểm sát biên mà không bỏ sót lớp quan trọng.
- Kết hợp kiểm tra biên với lớp tương đương để loại bỏ dữ liệu trùng lặp.
- Phân biệt test trùng thực sự với các test có dữ liệu giống nhau nhưng mục tiêu khác nhau.
- Xử lý biên của số, chuỗi, ngày giờ, tập hợp và các tham số có nhiều chiều.
- Giảm bùng nổ tổ hợp bằng lựa chọn theo quy tắc, tương tác và rủi ro.
- Xây dựng ma trận bao phủ để giải thích vì sao mỗi test case được giữ lại.
- Gắn dữ liệu, expected result và test case với yêu cầu hoặc quy tắc nguồn.

## 1. Hai kỹ thuật bổ sung cho nhau

### 1.1. Phân lớp tương đương

Phân lớp tương đương (Equivalence Partitioning – EP) chia miền đầu vào thành các lớp sao cho các giá trị trong cùng một lớp được kỳ vọng xử lý theo cùng một cách đối với quy tắc đang kiểm tra.

Ví dụ, quy tắc cho phép tuổi từ 18 đến 60, tính cả hai đầu mút:

- Lớp không hợp lệ thấp: tuổi nhỏ hơn 18.
- Lớp hợp lệ: tuổi từ 18 đến 60.
- Lớp không hợp lệ cao: tuổi lớn hơn 60.

Nếu chỉ xét quy tắc này, kiểm tra một giá trị đại diện trong mỗi lớp có thể cho biết hệ thống xử lý lớp đó ra sao. Tuy nhiên, một giá trị ở giữa lớp hợp lệ không phát hiện được lỗi so sánh tại ngưỡng 18 hoặc 60.

### 1.2. Phân tích giá trị biên

Phân tích giá trị biên (Boundary Value Analysis – BVA) chọn dữ liệu tại ranh giới và gần ranh giới của miền hợp lệ hoặc không hợp lệ. Lỗi thường xuất hiện ở các điều kiện như lớn hơn thay vì lớn hơn hoặc bằng, sai đơn vị, làm tròn, cắt bớt độ dài hoặc xử lý sai điểm kết thúc.

Với miền tuổi từ 18 đến 60, các điểm sát hai biên có thể gồm:

- Quanh biên dưới: 17, 18, 19.
- Quanh biên trên: 59, 60, 61.

Những giá trị này kiểm tra phía ngoài, đúng tại biên và phía trong biên. Nếu hệ thống dùng số nguyên tuổi, các giá trị liền kề là 17/18/19 và 59/60/61. Nếu đầu vào là số thực hoặc ngày sinh, cần xác định đơn vị bước nhỏ nhất và cách tính tuổi trước khi chọn dữ liệu.

### 1.3. Vì sao cần kết hợp?

EP trả lời: “Có những lớp hành vi nào cần được đại diện?”

BVA trả lời: “Ở đâu dễ có lỗi do ranh giới giữa các lớp?”

Khi dùng riêng:

- Chỉ dùng EP có thể chọn một giá trị ở giữa lớp và bỏ sót lỗi tại ngưỡng.
- Chỉ dùng BVA có thể tập trung vào ranh giới nhưng không đại diện cho lớp nội bộ, giá trị đặc biệt hoặc nhánh không liên quan trực tiếp đến biên.

Khi kết hợp, nhóm có thể chọn một tập test vừa đại diện các lớp, vừa kiểm tra các điểm sát biên. Giá trị đã được chọn cho mục tiêu này có thể đồng thời thỏa mãn mục tiêu khác; không cần tạo thêm test case chỉ để lặp lại cùng một giá trị và cùng một kết quả kiểm tra.

## 2. Xác định miền đầu vào và các lớp tương đương

Không thể chọn biên đúng nếu chưa hiểu miền dữ liệu và quy tắc áp dụng.

### 2.1. Bắt đầu từ yêu cầu có thể kiểm chứng

Ví dụ yêu cầu:

“Người dùng được đăng ký nếu tuổi từ 18 đến 60. Trường tuổi là số nguyên tính theo năm hoàn chỉnh.”

Có thể rút ra:

- Kiểu dữ liệu: số nguyên.
- Giá trị nhỏ nhất hợp lệ: 18.
- Giá trị lớn nhất hợp lệ: 60.
- Hai đầu mút được bao gồm.
- Giá trị nhỏ hơn 18 không hợp lệ.
- Giá trị lớn hơn 60 không hợp lệ.
- Chuỗi, số thập phân, null và trường bị thiếu cần quy tắc riêng.

Nếu yêu cầu chỉ viết “người dùng trưởng thành” mà không nêu tuổi tối thiểu, nhóm chưa có cơ sở để chọn ngưỡng 18. Cần làm rõ với chủ sở hữu nghiệp vụ hoặc nguồn quy định có thẩm quyền. Không tự đặt biên rồi coi đó là expected result.

### 2.2. Tách miền theo từng quy tắc

Một đầu vào có thể chịu nhiều điều kiện cùng lúc. Ví dụ số tiền đơn hàng có thể cần:

- Là số nguyên không âm.
- Không vượt giới hạn hệ thống.
- Đạt ngưỡng tối thiểu để áp dụng ưu đãi.
- Có đơn vị tiền tệ được hỗ trợ.

Không nên gom tất cả thành một lớp “số tiền hợp lệ”. Mỗi điều kiện có thể tạo lớp và biên riêng.

Ví dụ:

| Quy tắc | Lớp thấp | Lớp hợp lệ | Lớp cao / khác |
|---|---|---|---|
| Số tiền không âm | Âm | 0 trở lên | Không có biên cao theo quy tắc này |
| Giới hạn xử lý | Dưới 0 | 0 đến giới hạn | Vượt giới hạn |
| Ngưỡng miễn phí | Dưới 500.000 | Từ 500.000 | Không có lớp cao nếu không có giới hạn trên |
| Kiểu dữ liệu | Sai kiểu / định dạng | Số nguyên | Số thập phân nếu không được hỗ trợ |

Một giá trị có thể hợp lệ theo một quy tắc nhưng không hợp lệ theo quy tắc khác. Ví dụ số tiền 600.000 đồng có thể đạt ngưỡng miễn phí nhưng vẫn không hợp lệ nếu vượt giới hạn đơn hàng của hệ thống.

### 2.3. Lớp hợp lệ và không hợp lệ

Với mỗi trường, cần xác định cả lớp hợp lệ và không hợp lệ. Không chỉ kiểm tra dữ liệu được chấp nhận.

Ví dụ trường số lượng sản phẩm có giới hạn từ 1 đến 99:

| Class ID | Lớp | Miền giá trị | Hành vi dự kiến |
|---|---|---|---|
| EQ-QTY-01 | Không hợp lệ thấp | Số nguyên nhỏ hơn 1 | Từ chối |
| EQ-QTY-02 | Hợp lệ | Số nguyên từ 1 đến 99 | Chấp nhận |
| EQ-QTY-03 | Không hợp lệ cao | Số nguyên lớn hơn 99 | Từ chối |
| EQ-QTY-04 | Sai kiểu | Chuỗi, boolean, object | Từ chối theo hợp đồng kiểu dữ liệu |
| EQ-QTY-05 | Không phải số nguyên | Số thập phân | Từ chối hoặc xử lý theo quy tắc được xác nhận |
| EQ-QTY-06 | Không có giá trị | Missing hoặc null | Theo quy tắc required/nullable |

Các lớp EQ-QTY-04 đến EQ-QTY-06 không phải biên số học của miền 1–99. Chúng là lớp riêng về kiểu và sự hiện diện của dữ liệu. Việc tách riêng giúp không nhầm lỗi kiểu dữ liệu với lỗi vượt ngưỡng.

## 3. Xác định biên và chọn điểm kiểm tra

### 3.1. Biên bao gồm và biên loại trừ

Trước tiên, xác định toán tử của quy tắc:

- Từ 1 đến 99: hai biên được bao gồm.
- Lớn hơn 1 và nhỏ hơn 99: hai biên bị loại trừ.
- Ít nhất 1: biên dưới được bao gồm, không nhất thiết có biên trên.
- Nhỏ hơn 100: 100 là giá trị đầu tiên không hợp lệ nếu miền là số nguyên.

Sự khác biệt giữa “từ”, “trên”, “không vượt quá” và “nhỏ hơn” phải được thể hiện chính xác trong expected result.

### 3.2. Ba điểm quanh một biên

Với miền số nguyên và biên tại B, lựa chọn cơ bản là:

| Vị trí | Giá trị | Mục đích |
|---|---:|---|
| Ngay dưới | B - 1 | Kiểm tra phía ngoài biên |
| Tại biên | B | Kiểm tra điều kiện bao gồm hoặc loại trừ |
| Ngay trên | B + 1 | Kiểm tra phía trong biên |

Đây là cách chọn ba điểm quanh biên cho miền số nguyên. Với số thực, có thể cần dùng độ chính xác nhỏ nhất được hỗ trợ, chẳng hạn B - 0,01; B; B + 0,01 nếu đơn vị và độ chính xác của trường cho phép. Với ngày, dùng ngày trước, đúng ngày và ngày sau. Với độ dài chuỗi, dùng số ký tự ngay dưới, đúng bằng và ngay trên giới hạn.

### 3.3. Hai điểm quanh biên

Chiến lược BVA hai giá trị thường chọn giá trị ngay tại biên và giá trị liền kề ở phía bên kia biên. Cách chọn này tập trung kiểm tra việc hệ thống chuyển từ lớp này sang lớp kia. Cần ghi rõ biên đang xét và phía được kiểm tra để người khác hiểu các test đã được chọn.

Ví dụ với miền hợp lệ từ 18 đến 60, tính cả hai đầu mút, một tập hai điểm tại mỗi biên có thể là:

- Biên dưới: 17 và 18.
- Biên trên: 60 và 61.

Tập này kiểm tra đúng tại biên và ngay phía ngoài miền hợp lệ. Nó không trực tiếp kiểm tra giá trị liền kề phía trong. Nếu cần kiểm tra cả hai phía và chính điểm biên, dùng chiến lược ba điểm với 17, 18, 19 ở biên dưới và 59, 60, 61 ở biên trên.

Không gọi một tập chỉ có giá trị hợp lệ là đã bao phủ đầy đủ cả hai phía của biên nếu yêu cầu cần xác minh hành vi từ chối.

### 3.4. BVA mạnh và kiểm tra biên âm

Với nhiều đầu vào, có thể chọn:

- **BVA đơn giản:** thay đổi một biến tại biên trong khi giữ các biến khác ở giá trị danh định.
- **BVA robust:** thêm các giá trị ngoài miền ở từng biên để kiểm tra xử lý dữ liệu không hợp lệ.
- **BVA worst-case:** kết hợp nhiều biến cùng ở các giá trị biên.
- **BVA theo rủi ro:** chọn một phần tổ hợp biên dựa trên mức độ ảnh hưởng và khả năng tương tác.

Tên gọi và số lượng điểm có thể khác nhau giữa tài liệu hoặc phương pháp. Điều quan trọng là ghi tiêu chí bao phủ: biên nào, phía nào và tổ hợp nào được kiểm tra.

## 4. Kết hợp EP và BVA để tạo tập test gọn

Một quy trình tốt không tạo hai bộ dữ liệu độc lập rồi ghép lại. Thay vào đó, hãy xác định lớp trước, đánh dấu biên của lớp, sau đó chọn tập giá trị hợp nhất.

### 4.1. Quy trình chọn dữ liệu

1. Xác định trường hoặc điều kiện nghiệp vụ cần kiểm tra.
2. Xác định kiểu dữ liệu, miền giá trị và quy tắc hợp lệ.
3. Chia miền thành các lớp tương đương theo hành vi.
4. Đánh dấu biên dưới, biên trên và biên giữa các lớp.
5. Chọn giá trị đại diện cho mỗi lớp chưa được đại diện.
6. Chọn các giá trị ngay dưới, tại và ngay trên những biên quan trọng.
7. Hợp nhất các giá trị trùng nhau.
8. Kiểm tra xem từng lớp và từng biên có được bao phủ ít nhất một lần hay chưa.
9. Bổ sung tổ hợp điều kiện khi có tương tác hoặc rủi ro.
10. Ghi lý do giữ lại hoặc loại bỏ từng test case.

### 4.2. Ví dụ tuổi từ 18 đến 60

Yêu cầu: tuổi nguyên từ 18 đến 60, bao gồm cả hai biên.

Lớp tương đương:

| Lớp | Miền | Đại diện nội bộ có thể chọn |
|---|---|---:|
| Không hợp lệ thấp | Tuổi nhỏ hơn 18 | 10 |
| Hợp lệ | 18 đến 60 | 35 |
| Không hợp lệ cao | Tuổi lớn hơn 60 | 70 |

Các điểm BVA:

| Biên | Điểm |
|---|---|
| 18 | 17, 18, 19 |
| 60 | 59, 60, 61 |

Nếu chỉ kết hợp theo cách cộng danh sách, ta có thể có chín giá trị: 10, 17, 18, 19, 35, 59, 60, 61, 70. Nhưng một số giá trị đã bao phủ cùng lớp:

- 17 đã đại diện lớp không hợp lệ thấp.
- 19 và 59 nằm trong lớp hợp lệ.
- 61 đã đại diện lớp không hợp lệ cao.
- 18 và 60 là hai biên được bao gồm.

Tập gọn có thể là 17, 18, 19, 35, 59, 60, 61. Nếu mục tiêu chỉ là EP kết hợp BVA ba điểm ở hai biên, 35 có thể được loại vì lớp hợp lệ đã có 19 và 59 đại diện. Nếu cần kiểm tra một giá trị nội bộ không sát biên, hoặc có quy tắc khác áp dụng ở giữa miền, giữ thêm 35.

Tập tối thiểu không phải mục tiêu tuyệt đối. Mục tiêu là không giữ những trường hợp trùng mục tiêu mà vẫn giữ được các lớp, biên và rủi ro cần kiểm tra.

### 4.3. Ma trận bao phủ

Có thể ghi rõ giá trị nào bao phủ lớp và biên nào:

| Test data | Lớp tương đương | Biên được bao phủ | Expected result |
|---:|---|---|---|
| 17 | Không hợp lệ thấp | Ngay dưới 18 | Từ chối |
| 18 | Hợp lệ | Tại biên dưới | Chấp nhận |
| 19 | Hợp lệ | Ngay trên 18 | Chấp nhận |
| 59 | Hợp lệ | Ngay dưới 60 | Chấp nhận |
| 60 | Hợp lệ | Tại biên trên | Chấp nhận |
| 61 | Không hợp lệ cao | Ngay trên 60 | Từ chối |

Bảng cho thấy sáu giá trị đã bao phủ ba lớp và cả hai biên theo chiến lược ba điểm. Không cần thêm một test có tuổi 10 chỉ để đại diện lớp không hợp lệ thấp nếu không có quy tắc khác phân biệt tuổi 10 với 17.

## 5. Xác định test trùng và test có giá trị khác nhau

Giảm test trùng không có nghĩa là xóa mọi test có cùng đầu vào hoặc cùng expected result. Cần so sánh mục tiêu kiểm tra và bằng chứng mà mỗi test cung cấp.

### 5.1. Khi nào hai test có thể xem là trùng?

Hai test có khả năng trùng nếu cùng:

- Requirement hoặc business rule.
- Trường dữ liệu và thao tác.
- Lớp tương đương hoặc vị trí biên.
- Trạng thái ban đầu và điều kiện phụ thuộc.
- Hành vi cần quan sát.
- Expected result và oracle.
- Tầng kiểm thử và phạm vi tác động.

Ví dụ:

- TC-AGE-001 nhập tuổi 17 và xác minh từ chối.
- TC-AGE-009 nhập tuổi 16 và cũng xác minh cùng quy tắc từ chối tuổi dưới 18, không có khác biệt về kiểu, giới hạn khác hoặc tác động.

Nếu cả hai chỉ nhằm đại diện lớp dưới 18, một giá trị có thể được giữ làm đại diện. Nếu 16 có ý nghĩa riêng theo quy tắc khác hoặc đã từng gây lỗi, cần giữ với mục tiêu đó được ghi rõ.

### 5.2. Khi nào dữ liệu giống nhau nhưng không phải test trùng?

Các test có cùng giá trị đầu vào vẫn có thể kiểm tra hành vi khác nhau:

- Cùng tuổi 18 nhưng một test tạo tài khoản, một test cập nhật hồ sơ.
- Cùng số tiền 500.000 đồng nhưng một test kiểm tra tính đủ điều kiện khuyến mãi, một test kiểm tra tính thuế.
- Cùng chuỗi rỗng nhưng một test qua UI, một test gọi API trực tiếp để kiểm tra khác biệt serialization.
- Cùng payload nhưng người dùng có vai trò khác nhau.
- Cùng biên nhưng một test kiểm tra phản hồi, test khác kiểm tra dữ liệu lưu và audit event.

Không xóa test chỉ vì đầu vào trùng. Hãy xem xét mục tiêu, đường đi và thuộc tính quan sát.

### 5.3. Dùng “coverage signature” để phát hiện trùng

Một cách thực hành là mô tả ngắn mỗi test bằng chữ ký bao phủ:

~~~text
Requirement: REQ-AGE-01
Condition: age >= 18 AND age <= 60
Partition: invalid-low
Boundary: 18, below
Operation: create-account
Oracle: eligibility-rule-v3
Observation: API response + persisted account
~~~

Hai test có chữ ký gần như giống nhau là ứng viên để review trùng. Nếu khác operation, oracle, trạng thái hoặc observation, có thể chúng đang kiểm tra những khía cạnh khác nhau.

Chữ ký bao phủ không thay thế nội dung test case; nó là cách hỗ trợ review và phân tích tập test.

## 6. Tránh bùng nổ tổ hợp khi có nhiều đầu vào

Khi một chức năng có nhiều trường, mỗi trường có thể có lớp và biên riêng. Nếu kết hợp tất cả giá trị, số test tăng nhanh theo tích của số lựa chọn từng chiều.

Ví dụ, có ba đầu vào:

- Tuổi: 7 giá trị quanh hai biên.
- Số tiền: 7 giá trị quanh hai biên.
- Số lượng: 5 giá trị quanh hai biên.

Kiểm tra mọi tổ hợp có thể tạo 7 × 7 × 5 = 245 test. Nhiều tổ hợp có thể không bổ sung thông tin nếu các điều kiện độc lập và không có quy tắc tương tác.

### 6.1. Kiểm tra từng biến một

Với các điều kiện độc lập, giữ các biến còn lại ở giá trị danh định và thay đổi một biến qua các lớp và biên của nó.

Ví dụ:

| Test | Tuổi | Số tiền | Số lượng | Mục tiêu |
|---|---:|---:|---:|---|
| T1 | 35 | 800.000 | 2 | Bộ giá trị danh định |
| T2 | 17 | 800.000 | 2 | Biên thấp của tuổi |
| T3 | 18 | 800.000 | 2 | Tại biên dưới tuổi |
| T4 | 61 | 800.000 | 2 | Biên cao của tuổi |
| T5 | 35 | 499.999 | 2 | Ngay dưới ngưỡng tiền |
| T6 | 35 | 500.000 | 2 | Tại ngưỡng tiền |
| T7 | 35 | 800.000 | 0 | Biên thấp của số lượng |
| T8 | 35 | 800.000 | 1 | Tại biên hợp lệ của số lượng |

Cách này giúp xác định biến nào gây ra kết quả. Tuy nhiên, nó không kiểm tra tương tác giữa tuổi, tiền và số lượng.

### 6.2. Dùng bảng quyết định cho tương tác có ý nghĩa

Nếu quy tắc phụ thuộc vào nhiều điều kiện đồng thời, bảng quyết định giúp xác định tổ hợp cần giữ.

Ví dụ, một ưu đãi chỉ áp dụng khi:

- Tài khoản đủ tuổi.
- Đơn hàng đạt ngưỡng tiền.
- Số lượng sản phẩm không vượt giới hạn.

Không cần kiểm tra mọi tổ hợp quanh mọi biên nếu quy tắc chỉ có một số nhánh quyết định. Cần giữ ít nhất các tổ hợp thể hiện:

- Tất cả điều kiện đạt.
- Từng điều kiện quan trọng không đạt.
- Các trường hợp nhiều điều kiện cùng không đạt nếu thứ tự lỗi hoặc hành vi tổng hợp có ý nghĩa.
- Các tổ hợp rủi ro cao đã được xác định.

### 6.3. Pairwise và kỹ thuật tổ hợp

Pairwise có thể giảm số lượng test khi cần kiểm tra tương tác giữa các cặp tham số. Nhưng pairwise không đảm bảo bao phủ mọi tổ hợp biên hoặc mọi lỗi phụ thuộc vào ba điều kiện trở lên.

Dùng pairwise như công cụ chọn tổ hợp sau khi đã xác định các biên bắt buộc. Không để thuật toán chọn tổ hợp loại bỏ các trường hợp bắt buộc theo nghiệp vụ hoặc lịch sử lỗi.

### 6.4. Kết hợp nhiều biên trong một test

Một test có thể đặt hai biến cùng ở biên nếu mục tiêu là kiểm tra tương tác hoặc trạng thái góc. Ví dụ, đơn hàng có số lượng tối đa và giá trị đơn hàng đúng ngưỡng. Tuy nhiên, nếu kết quả thất bại, sẽ khó biết điều kiện nào gây lỗi nếu oracle không tách rõ.

Cách chọn:

- Test đơn biến để xác định lỗi ở từng biên.
- Test kết hợp cho tương tác quan trọng.
- Ghi expected result riêng cho từng thuộc tính.
- Giữ trạng thái và dữ liệu có thể quan sát để xác định nguyên nhân.

## 7. Áp dụng cho các kiểu dữ liệu khác nhau

Giá trị biên không chỉ dành cho số nguyên. Mỗi kiểu dữ liệu có cách xác định biên riêng.

### 7.1. Số nguyên và số thực

Với miền từ MIN đến MAX:

- Kiểm tra MIN - bước, MIN, MIN + bước.
- Kiểm tra MAX - bước, MAX, MAX + bước.
- Chọn bước theo độ chính xác và đơn vị được hỗ trợ.

Ví dụ số tiền chỉ nhận đơn vị đồng nguyên:

| Giá trị | Ý nghĩa |
|---:|---|
| -1 | Ngay dưới biên thấp 0 |
| 0 | Tại biên thấp |
| 1 | Ngay trên biên thấp |
| 499.999 | Ngay dưới ngưỡng 500.000 |
| 500.000 | Tại ngưỡng |
| 500.001 | Ngay trên ngưỡng |

Nếu trường cho phép phần thập phân, phải xác định scale và quy tắc làm tròn. Với số thực dấu phẩy động, không nên mặc định bước nhỏ nhất là 1; cần dùng độ chính xác mà giao diện và API thực sự hỗ trợ.

### 7.2. Độ dài chuỗi

Nếu tên được phép dài từ 1 đến 50 ký tự sau chuẩn hóa:

- 0 ký tự có nội dung.
- 1 ký tự.
- 2 ký tự.
- 49 ký tự.
- 50 ký tự.
- 51 ký tự.

Cần làm rõ “ký tự” được đo theo byte, code point, UTF-16 code unit hay grapheme cluster. Một emoji có thể gồm nhiều code point hoặc code unit nhưng người dùng nhìn như một ký tự. Test nên có dữ liệu Unicode nếu giới hạn được áp dụng cho nội dung đa ngôn ngữ.

Nếu chuỗi được trim trước khi kiểm tra độ dài, hãy chọn dữ liệu có độ dài thô và độ dài sau trim khác nhau để xác minh thứ tự xử lý.

### 7.3. Ngày và thời gian

Với khoảng ngày hiệu lực từ ngày bắt đầu đến ngày kết thúc, cần kiểm tra:

- Ngày ngay trước thời điểm bắt đầu.
- Đúng thời điểm bắt đầu.
- Ngay sau thời điểm bắt đầu.
- Ngay trước thời điểm kết thúc.
- Đúng thời điểm kết thúc.
- Ngay sau thời điểm kết thúc.

Nếu quy tắc dùng timestamp, cần xác định múi giờ, độ chính xác và thời điểm bao gồm hay loại trừ. Với thời hạn “đến hết ngày”, kết quả phụ thuộc múi giờ và cách xác định cuối ngày. Không chỉ kiểm tra ngày lịch nếu logic thực tế so sánh timestamp.

### 7.4. Tập hợp, danh sách và phân trang

Ví dụ API nhận danh sách tối đa 100 phần tử:

- Danh sách rỗng.
- 1 phần tử.
- 2 phần tử.
- 99 phần tử.
- 100 phần tử.
- 101 phần tử.

Ngoài số lượng, cần kiểm tra phần tử trùng, phần tử null, phần tử sai kiểu và thứ tự nếu hợp đồng có ý nghĩa.

Với phân trang, các biên có thể gồm:

- page size nhỏ nhất.
- page size mặc định khi thiếu.
- page size tối đa.
- page size vượt tối đa.
- offset bằng 0.
- offset tại vị trí cuối.
- offset vượt tổng số bản ghi.
- trang rỗng sau khi dữ liệu thay đổi.

### 7.5. Tệp và kích thước tải lên

Nếu hệ thống giới hạn tệp 10 MB, cần làm rõ đơn vị là 10.000.000 byte hay 10 MiB (10.485.760 byte), và giới hạn áp dụng trước hay sau giải nén.

Các điểm cần chọn:

- 1 byte dưới giới hạn.
- Đúng giới hạn.
- 1 byte trên giới hạn.
- Tệp rỗng nếu được hỗ trợ.
- Tệp có kích thước khai báo khác kích thước thực.
- Tệp nén có kích thước sau giải nén vượt giới hạn nếu có quy tắc này.

Không dùng một giá trị “10 MB” mơ hồ trong test data nếu đơn vị chưa được xác định.

## 8. Ví dụ tổng hợp: ngưỡng miễn phí giao hàng

Giả sử quy tắc minh họa:

- Phí giao hàng nội thành là 30.000 đồng.
- Phí giao hàng ngoại thành là 45.000 đồng.
- Đơn hàng có tiền hàng từ 500.000 đồng trở lên được miễn phí.
- Thành viên Gold được miễn phí ở mọi mức tiền hàng.
- Giá trị tiền hàng là số nguyên không âm.

Các quy tắc này chỉ dùng cho bài học. Dự án thực tế phải lấy ngưỡng và chính sách từ yêu cầu đã phê duyệt.

### 8.1. Phân lớp đầu vào

Với tổng tiền hàng:

| Class ID | Lớp | Miền |
|---|---|---|
| EP-AMT-01 | Không hợp lệ thấp | Nhỏ hơn 0 |
| EP-AMT-02 | Hợp lệ nhưng dưới ngưỡng | 0 đến 499.999 |
| EP-AMT-03 | Hợp lệ và đạt ngưỡng | Từ 500.000 trở lên |
| EP-AMT-04 | Sai kiểu | Chuỗi, boolean hoặc số thập phân nếu không hỗ trợ |

Với khu vực:

- Nội thành.
- Ngoại thành.
- Mã khu vực không hỗ trợ hoặc thiếu nếu hợp đồng yêu cầu.

Với thành viên:

- Standard.
- Gold.
- Hạng không được nhận diện.

### 8.2. Chọn biên cho số tiền

Biên nghiệp vụ nằm tại 0 và 500.000 đồng. Giả sử hệ thống có giới hạn trên 10.000.000 đồng:

| Test data | Mục tiêu | Kết quả dự kiến |
|---:|---|---|
| -1 | Dưới biên thấp | Từ chối |
| 0 | Tại biên thấp | Hợp lệ; áp dụng phí theo khu vực nếu không Gold |
| 1 | Ngay trên biên thấp | Hợp lệ; áp dụng phí theo khu vực nếu không Gold |
| 499.999 | Ngay dưới ngưỡng miễn phí | Thu phí theo khu vực |
| 500.000 | Tại ngưỡng miễn phí | Miễn phí |
| 500.001 | Ngay trên ngưỡng miễn phí | Miễn phí |
| 9.999.999 | Ngay dưới giới hạn trên | Hợp lệ và miễn phí |
| 10.000.000 | Tại giới hạn trên | Hợp lệ và miễn phí |
| 10.000.001 | Ngay trên giới hạn trên | Từ chối |

### 8.3. Loại bỏ giá trị đại diện trùng

Nếu mục tiêu của test là phân biệt phí nội thành và ngoại thành, không cần lặp toàn bộ chín giá trị số tiền cho cả hai khu vực nếu quy tắc khu vực độc lập với ngưỡng. Có thể chọn:

- Một test danh định dưới ngưỡng cho nội thành.
- Một test danh định dưới ngưỡng cho ngoại thành.
- Các điểm sát ngưỡng 499.999, 500.000 và 500.001 để xác minh thay đổi phí.
- Một test Gold dưới ngưỡng để xác minh miễn phí do hạng thành viên.
- Một test kết hợp Gold và ngưỡng nếu cần kiểm tra quy tắc ưu tiên hoặc tác động đồng thời.

Ví dụ tập test gọn:

| Test ID | Membership | Area | Subtotal | Expected fee | Mục tiêu bao phủ |
|---|---|---|---:|---:|---|
| TC-SHIP-001 | Standard | Nội thành | 300.000 | 30.000 | Lớp dưới ngưỡng, phí nội thành |
| TC-SHIP-002 | Standard | Ngoại thành | 300.000 | 45.000 | Lớp dưới ngưỡng, phí ngoại thành |
| TC-SHIP-003 | Standard | Nội thành | 499.999 | 30.000 | Ngay dưới ngưỡng |
| TC-SHIP-004 | Standard | Nội thành | 500.000 | 0 | Tại ngưỡng |
| TC-SHIP-005 | Standard | Nội thành | 500.001 | 0 | Ngay trên ngưỡng |
| TC-SHIP-006 | Gold | Ngoại thành | 300.000 | 0 | Lớp Gold dưới ngưỡng |
| TC-SHIP-007 | Standard | Nội thành | -1 | Từ chối | Biên thấp của miền số tiền |
| TC-SHIP-008 | Standard | Nội thành | 10.000.001 | Từ chối | Biên cao của miền được hỗ trợ |
| TC-SHIP-009 | Standard | Nội thành | 0 | 30.000 | Tại biên thấp của miền số tiền |
| TC-SHIP-010 | Standard | Nội thành | 1 | 30.000 | Ngay trên biên thấp của miền số tiền |
| TC-SHIP-011 | Standard | Nội thành | 9.999.999 | 0 | Ngay dưới giới hạn trên |
| TC-SHIP-012 | Standard | Nội thành | 10.000.000 | 0 | Tại giới hạn trên |

TC-SHIP-001 và TC-SHIP-003 có thể cùng cho phí 30.000 đồng nhưng không nhất thiết trùng: một test đại diện lớp dưới ngưỡng, test kia kiểm tra ngay dưới biên. Nếu chỉ cần một đại diện lớp và một biên đã được bao phủ bằng test khác, có thể cân nhắc loại bớt. Quyết định cần dựa trên ma trận bao phủ, không chỉ so sánh expected fee.

### 8.4. Bổ sung tổ hợp khi có tương tác

Nếu chính sách có thêm điều kiện “Gold chỉ được miễn phí cho đơn nội thành”, tổ hợp thành viên và khu vực sẽ ảnh hưởng kết quả. Khi đó cần giữ test Gold ở cả nội thành và ngoại thành. Nếu điều kiện thay đổi theo ngưỡng, cần thêm các trường hợp gần ngưỡng cho những tổ hợp liên quan.

Bài học: trước khi loại test trùng, kiểm tra xem điều kiện khác có làm thay đổi quy tắc hoặc đường xử lý không.

## 9. Ma trận bao phủ để chứng minh tập test không bị thiếu

Một tập test gọn cần có bằng chứng rằng lớp và biên quan trọng vẫn được bao phủ.

### 9.1. Ma trận lớp và biên

| Lớp / biên | Test case bao phủ | Trạng thái |
|---|---|---|
| Số tiền âm | TC-SHIP-007 | Covered |
| Số tiền 0 | TC-SHIP-009 | Covered |
| Ngay trên biên thấp 0 | TC-SHIP-010 | Covered |
| Dưới ngưỡng | TC-SHIP-001, TC-SHIP-002 | Covered |
| Ngay dưới 500.000 | TC-SHIP-003 | Covered |
| Đúng 500.000 | TC-SHIP-004 | Covered |
| Ngay trên 500.000 | TC-SHIP-005 | Covered |
| Hạng Gold | TC-SHIP-006 | Covered |
| Nội thành | TC-SHIP-001 | Covered |
| Ngoại thành | TC-SHIP-002, TC-SHIP-006 | Covered |
| Ngay dưới giới hạn trên | TC-SHIP-011 | Covered |
| Tại giới hạn trên | TC-SHIP-012 | Covered |
| Vượt giới hạn trên | TC-SHIP-008 | Covered |

Nếu một lớp có nhiều test case, hãy ghi lý do khác biệt. Nếu một lớp không có test, ghi rõ vì sao không cần kiểm tra hoặc vì sao đang chờ quyết định.

### 9.2. Ma trận test và mục tiêu

Một test case có thể bao phủ nhiều mục tiêu. Ví dụ TC-SHIP-004 kiểm tra:

- Lớp số tiền hợp lệ.
- Biên ngưỡng miễn phí tại đúng 500.000.
- Quy tắc miễn phí giao hàng.
- Kết quả phí bằng 0.

Đây là cách tận dụng một test case cho nhiều mục tiêu mà không làm giảm khả năng giải thích kết quả.

Tuy nhiên, không nên gộp quá nhiều điều kiện vào một test nếu một lỗi khiến toàn bộ kết quả không thể xác định. Một test dễ chẩn đoán thường có expected result riêng cho từng thuộc tính quan trọng.

## 10. Quy tắc giảm test trùng có kiểm soát

Có thể dùng các nguyên tắc sau để review một danh sách test đã có.

### 10.1. Giữ một đại diện cho mỗi lớp khi hành vi đồng nhất

Nếu nhiều giá trị trong một lớp có cùng kết quả và không có rủi ro riêng, giữ một đại diện tốt. Ví dụ, nếu mọi số nguyên nhỏ hơn 18 đều bị từ chối cùng một cách, có thể chọn 17 để đại diện cho lớp và dùng 17 ở vị trí ngay dưới biên.

### 10.2. Giữ riêng các điểm biên có ý nghĩa

Không loại bỏ 18 hoặc 60 trong ví dụ tuổi chỉ vì đã có một giá trị hợp lệ khác. Các điểm đúng tại biên kiểm tra toán tử bao gồm hay loại trừ. Giá trị 19 hoặc 59 không thay thế mục tiêu đó.

### 10.3. Gộp test chỉ khi mục tiêu và bằng chứng tương đương

Nếu hai test khác nhau duy nhất ở một giá trị nằm trong cùng lớp, cùng điều kiện và cùng expected result, có thể chọn một giá trị đại diện. Nếu khác vai trò, endpoint, trạng thái, tầng hoặc side effect cần kiểm tra, giữ riêng hoặc tách rõ mục tiêu.

### 10.4. Không gộp lớp khác nhau chỉ vì cùng kết quả

Ví dụ, tuổi -1 và tuổi 100 đều bị từ chối, nhưng thuộc hai lớp khác nhau ở hai phía của miền hợp lệ. Cần giữ ít nhất một đại diện cho mỗi phía nếu lỗi so sánh ở hai biên có thể xảy ra độc lập.

Tương tự, missing và null có thể cùng bị từ chối nhưng mang ngữ nghĩa khác nhau. Nếu hợp đồng phân biệt chúng, vẫn cần test riêng.

### 10.5. Giữ test lịch sử lỗi có giá trị

Một giá trị không nằm sát biên vẫn có thể cần giữ nếu từng gây lỗi hoặc liên quan đến một đường xử lý đặc biệt. Ghi rõ defect hoặc incident đã làm căn cứ để test không bị loại trong đợt tối ưu sau.

### 10.6. Ghi nhận quyết định loại bỏ

Khi loại test:

- Ghi ID test cũ.
- Ghi test case đại diện được giữ lại.
- Ghi lớp, biên hoặc mục tiêu được test còn lại bao phủ.
- Ghi lý do loại bỏ.
- Kiểm tra liên kết yêu cầu và defect trước khi retire.
- Giữ lịch sử kết quả nếu cần truy vết.

Không xóa test case khỏi hệ thống mà không để lại dấu vết nếu nó đã từng được thực thi hoặc liên kết với defect.

## 11. Ưu tiên theo rủi ro khi không thể kiểm tra mọi biên

Một trường có thể có nhiều biên: giới hạn kỹ thuật, giới hạn nghiệp vụ, giới hạn cấu hình và biên thời gian. Không phải biên nào cũng có mức rủi ro như nhau.

Có thể ưu tiên theo:

- Hậu quả nếu hệ thống xử lý sai.
- Khả năng lỗi ở điều kiện biên.
- Tần suất người dùng chạm đến biên.
- Lịch sử lỗi.
- Mức độ thay đổi của thành phần.
- Độ phức tạp của phép tính hoặc chuyển đổi.
- Mức độ khó phát hiện và khôi phục.

Ví dụ, biên số tiền thanh toán có thể ưu tiên cao vì sai lệch ảnh hưởng tài chính. Biên độ dài của ghi chú nội bộ có thể thấp hơn nếu lỗi chỉ ảnh hưởng hiển thị và không làm mất dữ liệu quan trọng. Tuy nhiên, nếu ghi chú là dữ liệu pháp lý hoặc bằng chứng, mức tác động có thể cao.

### 11.1. Bảng ưu tiên minh họa

| Biên / lớp | Khả năng lỗi | Tác động | Ưu tiên |
|---|---|---|---|
| Ngưỡng số tiền thanh toán | Trung bình | Rất cao | P0 |
| Giới hạn số lượng tồn kho | Cao | Cao | P0/P1 |
| Độ dài tên hiển thị | Trung bình | Thấp | P2 |
| Khoảng trắng trong mã định danh | Trung bình | Cao nếu gây nhầm tài khoản | P1 |
| Kích thước tệp tải lên | Trung bình | Cao nếu gây cạn tài nguyên | P1 |

Mức ưu tiên cần theo thang được dự án thống nhất. Bảng trên chỉ minh họa cách cân nhắc, không phải quy tắc chung.

## 12. Các lỗi thường gặp khi kết hợp EP và BVA

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ chọn giá trị giữa lớp | Bỏ sót lỗi so sánh tại biên | Bổ sung điểm ngay dưới, tại và ngay trên biên quan trọng |
| Chỉ kiểm tra biên, không đại diện lớp nội bộ | Bỏ sót hành vi đặc biệt trong lớp | Giữ ít nhất một giá trị đại diện cho mỗi lớp chưa được bao phủ |
| Coi mọi giá trị cùng kết quả là cùng lớp | Gộp nhầm hai phía biên hoặc hai ngữ nghĩa khác nhau | Phân lớp theo điều kiện và đường xử lý, không chỉ theo kết quả cuối |
| Dùng sai bước liền kề | Test không thực sự sát biên | Xác định kiểu dữ liệu, độ chính xác và đơn vị bước |
| Không phân biệt biên bao gồm và loại trừ | Expected result sai tại đúng ngưỡng | Viết rõ toán tử và kiểm tra giá trị đúng tại biên |
| Kết hợp mọi biến vào mọi tổ hợp | Số test tăng lớn nhưng ít thông tin mới | Dùng test đơn biến, bảng quyết định và lựa chọn theo rủi ro |
| Xóa test có cùng đầu vào | Mất kiểm tra vai trò, endpoint hoặc side effect khác | So sánh mục tiêu và bằng chứng trước khi loại |
| Gộp hai lớp không hợp lệ vì cùng bị từ chối | Bỏ sót lỗi ở từng biên hoặc kiểu dữ liệu | Giữ đại diện riêng cho các lớp khác nhau |
| Loại test lịch sử lỗi | Lỗi cũ có thể tái phát mà không được phát hiện | Giữ test hồi quy có căn cứ defect |
| Không ghi lý do loại test | Không thể giải thích độ bao phủ sau tối ưu | Duy trì ma trận bao phủ và lịch sử quyết định |
| Dùng expected result chưa được xác nhận | Kết luận pass/fail không đáng tin | Dùng oracle có thẩm quyền hoặc đánh dấu chờ làm rõ |

## 13. Quy trình thực hành từ yêu cầu đến tập test cuối

Áp dụng quy trình sau để tạo một tập test có thể review:

1. **Trích xuất điều kiện:** viết rõ kiểu dữ liệu, miền hợp lệ, ngưỡng, giới hạn và điều kiện nghiệp vụ.
2. **Xác minh nguồn:** xác định yêu cầu, rule ID, phiên bản và người có thẩm quyền.
3. **Phân lớp:** chia các giá trị theo hành vi hợp lệ, không hợp lệ và các trường hợp đặc biệt.
4. **Đánh dấu biên:** xác định điểm thấp nhất, cao nhất, điểm chuyển nhánh và phía liền kề.
5. **Chọn đại diện:** lấy một hoặc vài giá trị cho mỗi lớp theo rủi ro.
6. **Chọn điểm biên:** dùng chiến lược hai điểm hoặc ba điểm đã được thống nhất; ghi rõ phía được kiểm tra.
7. **Hợp nhất dữ liệu:** loại giá trị trùng nhau nếu cùng phục vụ một mục tiêu bao phủ.
8. **Xét tương tác:** dùng bảng quyết định hoặc kỹ thuật tổ hợp cho các điều kiện có phụ thuộc.
9. **Viết test case:** nêu precondition, input, steps, expected result và oracle.
10. **Lập ma trận bao phủ:** liên kết test với lớp, biên, quy tắc và yêu cầu.
11. **Review test trùng:** so sánh mục tiêu, đường đi, oracle, tầng và bằng chứng.
12. **Ghi quyết định:** giải thích test được giữ, gộp, retire hoặc bổ sung.
13. **Đánh giá rủi ro còn lại:** ghi rõ biên hoặc tổ hợp chưa kiểm tra và lý do.

### 13.1. Mẫu ma trận EP + BVA

| Test ID | Input | Equivalence class | Boundary | Expected result | Requirement / Rule |
|---|---|---|---|---|---|
| TC-001 | Giá trị đại diện lớp A | EQ-A | Không | Kết quả theo lớp A | REQ-01 |
| TC-002 | B - 1 | EQ-BELOW | Ngay dưới B | Từ chối hoặc kết quả phía dưới | RULE-01 |
| TC-003 | B | EQ-AT | Tại B | Theo toán tử của quy tắc | RULE-01 |
| TC-004 | B + 1 | EQ-ABOVE | Ngay trên B | Kết quả phía trên | RULE-01 |

### 13.2. Mẫu review test trùng

| Test ID hiện có | Test ID giữ lại | Mục tiêu bao phủ | Khác biệt cần giữ? | Quyết định |
|---|---|---|---|---|
| TC-AGE-009 | TC-AGE-001 | Lớp tuổi dưới 18 | Không, cùng endpoint và oracle | Gộp / retire có truy vết |
| TC-AGE-010 | TC-AGE-002 | Tại biên 18 | Có, kiểm tra điều kiện bao gồm | Giữ |
| TC-AGE-011 | TC-AGE-003 | Tuổi 18 trong luồng cập nhật | Có, operation khác | Giữ |
| TC-AGE-012 | TC-AGE-004 | Lỗi lịch sử tại tuổi 17 | Có, tái hiện defect | Giữ hoặc đánh dấu regression |

## 14. Checklist trước khi bàn giao

- [ ] Miền đầu vào và kiểu dữ liệu được xác định từ nguồn yêu cầu.
- [ ] Các lớp tương đương hợp lệ và không hợp lệ được liệt kê.
- [ ] Mỗi lớp quan trọng có giá trị đại diện.
- [ ] Biên dưới, biên trên và biên chuyển nhánh được đánh dấu.
- [ ] Đã xác định biên bao gồm hay loại trừ.
- [ ] Bước liền kề phù hợp với kiểu dữ liệu và độ chính xác.
- [ ] Đã chọn và ghi rõ chiến lược BVA hai điểm hoặc ba điểm.
- [ ] Giá trị trùng được hợp nhất chỉ khi mục tiêu bao phủ tương đương.
- [ ] Không gộp hai lớp khác nhau chỉ vì cùng kết quả cuối.
- [ ] Test có cùng dữ liệu nhưng khác operation, role, state hoặc side effect được xem xét riêng.
- [ ] Tổ hợp nhiều biến được chọn theo quy tắc và rủi ro.
- [ ] Các tương tác quan trọng được bao phủ bằng bảng quyết định hoặc test kết hợp.
- [ ] Expected result có oracle và điều kiện áp dụng rõ.
- [ ] Ma trận test–lớp–biên–yêu cầu được cập nhật.
- [ ] Quyết định gộp hoặc loại test có lịch sử và lý do.
- [ ] Các biên chưa kiểm tra có rủi ro còn lại được ghi nhận.

## Kết luận

Phân lớp tương đương giúp xác định những nhóm đầu vào cần được đại diện; phân tích giá trị biên tập trung vào các điểm mà điều kiện xử lý có thể thay đổi. Kết hợp hai kỹ thuật bằng cách xác định lớp trước, đánh dấu biên, chọn giá trị đại diện rồi hợp nhất các điểm trùng giúp bộ test gọn hơn và vẫn giữ được độ bao phủ cần thiết.

Giảm test trùng chỉ đúng khi các test bị gộp kiểm tra cùng quy tắc, cùng hành vi và cùng bằng chứng. Các khác biệt về phía biên, thao tác, vai trò, trạng thái, oracle hoặc tác động phụ cần được giữ lại khi chúng tạo ra mục tiêu kiểm thử riêng. Ma trận bao phủ và lý do quyết định giúp nhóm chứng minh rằng tập test sau tối ưu vẫn phản ánh yêu cầu và rủi ro của hệ thống.

