# Từ yêu cầu tính phí đơn giản đến tiêu chí chấp nhận có thể kiểm chứng

Một yêu cầu ngắn như “phí giao hàng là 30.000 đồng, đơn từ 500.000 đồng được miễn phí, khu vực xa có phụ phí” nghe có vẻ dễ triển khai. Nhưng nếu chưa làm rõ “giá trị đơn hàng” được tính trước hay sau giảm giá, ngưỡng 500.000 đồng có bao gồm chính xác 500.000 hay không, và miễn phí có xóa cả phụ phí khu vực xa hay chỉ xóa phí cơ bản, mỗi người có thể hiểu theo một cách khác nhau. Developer có thể viết code đúng với cách hiểu của mình, tester viết expected result theo cách hiểu khác, còn người dùng nhận một mức phí không mong đợi.

Bài thực hành này đi trọn một vòng từ yêu cầu ban đầu đến bằng chứng kiểm thử: phát hiện điểm mơ hồ, đặt câu hỏi, chốt quy tắc, viết acceptance criteria, lập decision table, phân lớp tương đương, chọn giá trị biên, xác định test oracle, thiết kế test case, đánh giá rủi ro và thu thập evidence. Mục tiêu không chỉ là kiểm tra một công thức, mà là biến nhu cầu nghiệp vụ thành hành vi có thể kiểm chứng và kết luận dựa trên bằng chứng.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này kết nối các kỹ năng đó trong một bài tập tổng hợp về tính phí giao hàng.

Sau bài học, người học có thể:

- Phát hiện từ ngữ mơ hồ và giả định chưa được xác nhận trong yêu cầu.
- Đặt câu hỏi làm rõ tập trung vào quy tắc có thể làm thay đổi kết quả.
- Chuyển yêu cầu đã thống nhất thành acceptance criteria có điều kiện và kết quả quan sát được.
- Dùng decision table để kiểm tra các tổ hợp điều kiện.
- Dùng equivalence partitioning và boundary value analysis để chọn dữ liệu hiệu quả.
- Xác định test oracle độc lập và expected result có thể giải thích.
- Thiết kế test case gồm precondition, input, action, expected result và evidence.
- Ưu tiên test theo tác động và khả năng xảy ra của failure.
- Đánh giá bằng chứng unit, API và integration test theo đúng phạm vi.
- Lập trace từ yêu cầu đến test run, evidence và defect.

## 1. Tình huống ban đầu: một yêu cầu tưởng như đã rõ

Product Owner gửi yêu cầu:

> Phí giao hàng là 30.000 đồng. Đơn hàng từ 500.000 đồng được miễn phí giao hàng. Khu vực xa có phụ phí.

Đây là điểm khởi đầu tốt để thảo luận, nhưng chưa đủ để hai người độc lập tạo ra cùng một expected result.

### 1.1. Điều đã biết

Từ câu yêu cầu, có thể ghi nhận:

- Có một mức phí giao hàng cơ bản là 30.000 đồng.
- Có một ngưỡng giá trị đơn hàng là 500.000 đồng.
- Có một quy tắc miễn phí liên quan đến ngưỡng.
- Có một loại địa điểm được gọi là “khu vực xa”.
- Khu vực xa có phụ phí.

### 1.2. Điều chưa biết

Chưa thể kết luận:

- “Giá trị đơn hàng” là tổng trước giảm giá hay sau giảm giá?
- Có tính thuế và phí giao hàng vào ngưỡng không?
- “Từ 500.000 đồng” có nghĩa lớn hơn hoặc bằng 500.000 hay lớn hơn 500.000?
- Miễn phí có áp dụng cho mọi phương thức giao hàng không?
- Khi miễn phí, phụ phí khu vực xa còn được thu không?
- Phụ phí khu vực xa là bao nhiêu?
- Ai hoặc hệ thống nào xác định địa chỉ thuộc khu vực xa?
- Nếu không xác định được khu vực thì tính phí thế nào?
- Đơn hàng có giá trị âm, rỗng hoặc có phần thập phân được xử lý ra sao?
- Phí dùng đơn vị tiền tệ nào và làm tròn thế nào?

### 1.3. Vì sao không nên tự chọn câu trả lời?

Nếu tester tự giả định ngưỡng là lớn hơn 500.000, test sẽ mong đợi đơn đúng 500.000 vẫn bị tính phí. Nếu developer hiểu “từ 500.000” là lớn hơn hoặc bằng 500.000, hai bên sẽ bất đồng dù cả hai đều nghĩ mình làm đúng.

Khi yêu cầu chưa rõ, cần ghi câu hỏi và chờ quyết định của người sở hữu quy tắc nghiệp vụ. Có thể đề xuất lựa chọn để Product Owner quyết định, nhưng không biến đề xuất của tester thành yêu cầu đã được phê duyệt.

## 2. Khám phá điểm mơ hồ bằng câu hỏi có mục tiêu

Không cần hỏi chung chung “yêu cầu này có rõ không?”. Hãy hỏi những điều có thể làm thay đổi đầu vào, điều kiện hoặc kết quả.

### 2.1. Danh sách câu hỏi làm rõ

| Chủ đề | Câu hỏi | Vì sao quan trọng |
| --- | --- | --- |
| Giá trị đơn | Dùng subtotal trước hay sau giảm giá? | Có thể làm đơn vượt hoặc không đạt ngưỡng |
| Thuế | Subtotal có bao gồm thuế không? | Thuế có thể đẩy giá trị qua ngưỡng |
| Phí giao hàng | Có cộng phí giao hàng vào ngưỡng không? | Có thể tạo vòng phụ thuộc giữa phí và ngưỡng |
| Ngưỡng | 500.000 có được miễn không? | Xác định toán tử >= hay > |
| Phụ phí xa | Phụ phí là bao nhiêu và cộng khi nào? | Quyết định tổng phí |
| Miễn phí | Miễn toàn bộ hay chỉ miễn phí cơ bản? | Ảnh hưởng đơn ở khu vực xa |
| Khu vực | Ai phân loại standard/remote? | Xác định nguồn dữ liệu và boundary |
| Không xác định vùng | Lookup thất bại thì làm gì? | Tránh âm thầm tính sai phí |
| Tiền tệ | Có phải VND, đơn vị nguyên đồng không? | Xác định kiểu dữ liệu và làm tròn |
| Đơn không hợp lệ | Subtotal âm, null hoặc thập phân xử lý thế nào? | Xác định validation contract |

### 2.2. Ví dụ trao đổi với Product Owner

Tester có thể đưa ra các tình huống cụ thể:

**Tình huống A:** Subtotal trước giảm giá là 520.000 đồng, voucher giảm 20.000 đồng. Giá trị dùng để xét miễn phí là 520.000 hay 500.000?

**Tình huống B:** Subtotal đúng 500.000 đồng và địa chỉ thuộc khu vực xa. Phí cuối cùng là 0, 20.000 hay một số tiền khác?

**Tình huống C:** Địa chỉ không được dịch vụ phân vùng nhận diện. Hệ thống có mặc định là khu vực thường hay dừng báo giá?

Các ví dụ buộc quy tắc phải cụ thể. Chúng cũng trở thành dữ liệu kiểm thử sau khi được xác nhận.

### 2.3. Phân biệt quyết định đã chốt và câu hỏi còn mở

Trong tài liệu yêu cầu, nên ghi:

- Quyết định đã được Product Owner xác nhận.
- Người xác nhận và ngày xác nhận.
- Câu hỏi còn mở.
- Phạm vi bị ảnh hưởng nếu chưa có câu trả lời.
- Giả định tạm thời nếu dự án cho phép dùng giả định.

Không ghi một giả định tạm thời như acceptance criterion đã được phê duyệt.

## 3. Chốt quy tắc nghiệp vụ cho bài thực hành

Để tiếp tục bài tập, giả sử Product Owner đã xác nhận các quyết định sau. Đây là bộ quy tắc minh họa của tình huống, không phải quy tắc mặc định cho mọi hệ thống giao hàng.

### 3.1. Các quyết định đã xác nhận

1. Đơn vị tiền tệ là VND, phí được biểu diễn bằng số nguyên đồng.
2. Giá trị xét ngưỡng là **subtotal hàng hóa sau tất cả giảm giá hàng hóa và voucher**, trước thuế và trước phí giao hàng.
3. Nếu subtotal lớn hơn hoặc bằng 500.000 đồng, hệ thống miễn phí giao hàng cơ bản.
4. Nếu subtotal nhỏ hơn 500.000 đồng, phí giao hàng cơ bản là 30.000 đồng.
5. Địa chỉ thuộc khu vực xa chịu phụ phí 20.000 đồng.
6. Phụ phí khu vực xa vẫn được áp dụng khi phí cơ bản được miễn.
7. Khu vực được xác định bởi dịch vụ phân loại địa chỉ; kết quả hợp lệ là STANDARD hoặc REMOTE.
8. Nếu địa chỉ thiếu hoặc dịch vụ không xác định được khu vực, hệ thống không phát hành báo giá phí; trả lỗi có mã DESTINATION_NOT_SUPPORTED.
9. Subtotal phải là số nguyên không âm. Giá trị âm, null, không phải số hoặc có phần thập phân bị từ chối.
10. Bài toán này chỉ tính phí giao hàng; thuế hoặc khoản phí khác, nếu có, nằm ngoài phạm vi.

### 3.2. Mô hình tính phí

Đặt:

- S: subtotal hợp lệ sau giảm giá.
- Z: khu vực giao hàng.
- BASE: phí cơ bản, 30.000 VND.
- REMOTE: phụ phí khu vực xa, 20.000 VND.

Phí cơ bản:

\[
BaseFee(S) =
\begin{cases}
0 & \text{nếu } S \ge 500000\\
30000 & \text{nếu } S < 500000
\end{cases}
\]

Phụ phí:

\[
RemoteSurcharge(Z) =
\begin{cases}
20000 & \text{nếu } Z = REMOTE\\
0 & \text{nếu } Z = STANDARD
\end{cases}
\]

Tổng phí:

\[
ShippingFee(S,Z)=BaseFee(S)+RemoteSurcharge(Z)
\]

Với S không hợp lệ hoặc Z không hợp lệ, hệ thống từ chối tạo báo giá thay vì áp dụng công thức.

### 3.3. Vì sao phải ghi cả quy tắc và thứ tự tính?

Nếu chỉ ghi “đơn từ 500.000 miễn phí”, developer có thể xét subtotal trước voucher. Nếu chỉ ghi “khu vực xa có phụ phí”, developer có thể miễn cả phụ phí khi đạt ngưỡng. Mô hình trên xác định:

- Subtotal nào được dùng.
- Điều kiện biên của ngưỡng.
- Phí nào được miễn.
- Phí nào vẫn cộng.
- Dữ liệu nào làm request không hợp lệ.

Đây là cơ sở để các nhóm độc lập tính ra cùng expected result.

## 4. Chuyển quy tắc thành acceptance criteria

Acceptance criteria (AC) mô tả điều kiện mà sản phẩm phải thỏa để yêu cầu được chấp nhận. Mỗi criterion cần có điều kiện đầu vào và kết quả quan sát được.

### 4.1. Bộ acceptance criteria

| ID | Given | When | Then |
| --- | --- | --- | --- |
| AC-FEE-01 | Subtotal hợp lệ dưới 500.000, vùng STANDARD | Yêu cầu báo giá giao hàng | Phí cơ bản và tổng phí là 30.000 VND |
| AC-FEE-02 | Subtotal đúng 500.000, vùng STANDARD | Yêu cầu báo giá | Phí cơ bản và tổng phí là 0 VND |
| AC-FEE-03 | Subtotal trên 500.000, vùng STANDARD | Yêu cầu báo giá | Phí cơ bản và tổng phí là 0 VND |
| AC-FEE-04 | Subtotal dưới 500.000, vùng REMOTE | Yêu cầu báo giá | Tổng phí là 50.000 VND |
| AC-FEE-05 | Subtotal từ 500.000 trở lên, vùng REMOTE | Yêu cầu báo giá | Phí cơ bản là 0; phụ phí 20.000; tổng phí 20.000 VND |
| AC-FEE-06 | Subtotal âm, null, thập phân hoặc sai kiểu | Yêu cầu báo giá | Request bị từ chối; không tạo báo giá hợp lệ |
| AC-FEE-07 | Vùng thiếu, không hỗ trợ hoặc lookup thất bại | Yêu cầu báo giá | Trả lỗi DESTINATION_NOT_SUPPORTED; không mặc định vùng STANDARD |
| AC-FEE-08 | Subtotal được tạo từ giỏ hàng có giảm giá | Yêu cầu báo giá | Ngưỡng được xét trên subtotal sau giảm giá, trước thuế và phí giao hàng |

### 4.2. Kiểm tra AC có thể kiểm chứng

Với mỗi criterion, hỏi:

- Đầu vào có thể tạo được không?
- Có biết chính xác điều kiện nào phải đúng không?
- Expected result có thể quan sát qua API, domain result hoặc dữ liệu không?
- Có thể xác định Pass/Fail mà không cần suy đoán không?
- Có điều kiện nào chưa được quy định không?

Ví dụ, AC-FEE-05 cần kiểm tra riêng phí cơ bản và phụ phí nếu response có hai trường. Nếu API chỉ trả tổng phí, cần ít nhất kiểm tra tổng 20.000 và có thể cần thêm evidence ở component/domain level để xác nhận hai thành phần được tính đúng.

### 4.3. Acceptance criteria không thay thế test case

AC mô tả điều kiện chấp nhận. Test case cụ thể hóa dữ liệu, bước thực hiện, môi trường và expected result. Một AC có thể cần nhiều test case, nhất là khi có giá trị biên, nhánh lỗi và tích hợp ngoài.

## 5. Decision table cho quy tắc tính phí

Decision table phù hợp khi kết quả phụ thuộc nhiều điều kiện dạng tổ hợp.

### 5.1. Xác định điều kiện

Hai điều kiện chính:

- C1: subtotal đạt ngưỡng (S >= 500.000)?
- C2: địa chỉ thuộc vùng REMOTE?

Hai kết quả:

- R1: phí cơ bản.
- R2: phụ phí vùng xa.

### 5.2. Bảng quyết định

| Quy tắc | C1: đạt ngưỡng? | C2: REMOTE? | Phí cơ bản | Phụ phí | Tổng |
| --- | --- | --- | ---: | ---: | ---: |
| R1 | Không | Không | 30.000 | 0 | 30.000 |
| R2 | Không | Có | 30.000 | 20.000 | 50.000 |
| R3 | Có | Không | 0 | 0 | 0 |
| R4 | Có | Có | 0 | 20.000 | 20.000 |

Đơn vị: VND.

### 5.3. Đọc bảng để phát hiện thiếu quy tắc

R4 làm rõ một điểm rất quan trọng: miễn phí cơ bản không đồng nghĩa miễn phụ phí. Nếu Product Owner chưa xác nhận điều này, R4 chưa thể có expected result chính thức.

Decision table cũng giúp phát hiện tổ hợp bị quên. Với hai điều kiện nhị phân, có bốn tổ hợp. Nếu chỉ kiểm tra R1 và R3, nhóm chưa xác minh các trường hợp vùng xa.

### 5.4. Bảng riêng cho input không hợp lệ

Điều kiện validation không nên bị ép vào bảng hai điều kiện trên. Có thể lập bảng riêng:

| Input subtotal | Zone | Kết quả mong đợi |
| --- | --- | --- |
| Số nguyên không âm | STANDARD/REMOTE | Tính phí theo decision table |
| Âm | Bất kỳ | Từ chối INVALID_SUBTOTAL |
| Null hoặc thiếu | Bất kỳ | Từ chối INVALID_SUBTOTAL |
| Thập phân | Bất kỳ | Từ chối INVALID_SUBTOTAL |
| Không phải số | Bất kỳ | Từ chối INVALID_SUBTOTAL |
| Số hợp lệ | Thiếu/không hỗ trợ/lookup lỗi | Từ chối DESTINATION_NOT_SUPPORTED |

Điều này tránh trộn logic nghiệp vụ với validation đầu vào.

## 6. Equivalence partitioning: chọn đại diện cho các lớp dữ liệu

Equivalence partitioning chia miền đầu vào thành các lớp mà các giá trị trong cùng lớp được kỳ vọng xử lý theo cùng quy tắc. Tester chọn một hoặc một số đại diện thay vì thử mọi giá trị.

### 6.1. Phân lớp subtotal

| Lớp | Miền giá trị | Kỳ vọng |
| --- | --- | --- |
| EP-S1 | Số nguyên âm | Bị từ chối |
| EP-S2 | 0 đến 499.999 | Phí cơ bản 30.000 |
| EP-S3 | 500.000 trở lên | Phí cơ bản 0 |
| EP-S4 | Số có phần thập phân | Bị từ chối |
| EP-S5 | Null, thiếu hoặc không phải số | Bị từ chối |

Lớp EP-S2 và EP-S3 là hai lớp hợp lệ có hành vi khác nhau. EP-S1, EP-S4 và EP-S5 là các lớp không hợp lệ theo quy tắc đã xác nhận.

### 6.2. Phân lớp zone

| Lớp | Giá trị | Kỳ vọng |
| --- | --- | --- |
| EP-Z1 | STANDARD | Không có phụ phí |
| EP-Z2 | REMOTE | Có phụ phí 20.000 |
| EP-Z3 | Thiếu/null | Từ chối |
| EP-Z4 | Giá trị không hỗ trợ | Từ chối |
| EP-Z5 | Lookup service lỗi/timeout | Không tạo báo giá hợp lệ |

### 6.3. Phân lớp trạng thái giảm giá

Vì subtotal dùng sau giảm giá, cần kiểm tra nguồn tính subtotal:

- Không có giảm giá.
- Có giảm giá và vẫn dưới ngưỡng.
- Có giảm giá khiến subtotal từ trên ngưỡng xuống dưới ngưỡng.
- Có giảm giá khiến subtotal từ dưới ngưỡng không thể tăng lên ngưỡng nếu quy tắc chỉ giảm.
- Voucher hoặc item discount bị từ chối.

Phần tính hợp lệ của voucher có thể thuộc test khác; bài này cần xác minh phí sử dụng đúng subtotal đã được xác định.

### 6.4. Giới hạn của equivalence partitioning

Chọn một giá trị trong mỗi lớp không đủ nếu quy tắc có ngưỡng. Cần kết hợp boundary value analysis quanh 500.000. Cũng cần kiểm tra tổ hợp giữa subtotal và zone bằng decision table.

## 7. Boundary value analysis: kiểm tra quanh ngưỡng

Lỗi thường xảy ra tại ranh giới vì code dùng nhầm > thay cho >=, sai đơn vị hoặc làm tròn trước khi so sánh.

### 7.1. Bộ giá trị biên

Với ngưỡng 500.000 VND và đơn vị nguyên đồng:

| Giá trị | Quan hệ với ngưỡng | Phí cơ bản kỳ vọng |
| ---: | --- | ---: |
| 499.999 | Ngay dưới | 30.000 |
| 500.000 | Đúng ngưỡng | 0 |
| 500.001 | Ngay trên | 0 |

Ba giá trị này cần được kiểm tra cho cả STANDARD và REMOTE vì phụ phí vùng xa là điều kiện độc lập.

### 7.2. Thêm điểm biên miền dữ liệu

Có thể kiểm tra:

- 0: giá trị hợp lệ nhỏ nhất theo quy tắc hiện tại.
- -1: giá trị âm đầu tiên cần từ chối.
- Null: dữ liệu thiếu.
- 499999.5: số có phần thập phân.
- Giá trị rất lớn trong miền hệ thống hỗ trợ: kiểm tra overflow hoặc giới hạn kỹ thuật nếu có quy định.

Nếu hệ thống chưa xác định giới hạn subtotal tối đa, cần yêu cầu Product Owner hoặc kiến trúc sư xác định miền hợp lệ. Không tự đặt một giới hạn nghiệp vụ trong test.

### 7.3. Ranh giới của phép tính subtotal

Không chỉ kiểm tra giá trị subtotal được truyền vào calculator. Cần kiểm tra quá trình tạo subtotal:

Ví dụ:

- Tổng trước giảm giá: 520.000.
- Voucher hợp lệ: 20.000.
- Subtotal sau giảm giá: 500.000.
- Kết quả xét ngưỡng: đạt ngưỡng, phí cơ bản bằng 0.

Nếu implementation xét ngưỡng trước voucher, nó có thể tình cờ cho cùng kết quả trong ví dụ này. Cần thêm một trường hợp phân biệt:

- Tổng trước giảm giá: 510.000.
- Voucher hợp lệ: 20.000.
- Subtotal sau giảm giá: 490.000.
- Kết quả đúng: phí cơ bản 30.000.

Trường hợp này phát hiện lỗi dùng nhầm subtotal trước giảm giá.

## 8. Xác định test oracle độc lập

Test oracle là căn cứ để xác định kết quả thực tế có đúng hay không. Với bài tính phí, oracle cần xuất phát từ quy tắc đã được Product Owner xác nhận và phép tính độc lập.

### 8.1. Oracle từ quy tắc nghiệp vụ

Oracle gồm:

- Fee policy được duyệt.
- Decision table đã review.
- Đơn vị tiền tệ và quy tắc ngưỡng.
- Quy tắc phân loại zone.
- Ví dụ expected result được Product Owner xác nhận.

### 8.2. Không dùng chính hàm production làm oracle

Ví dụ không tốt:

~~~python
expected = production_shipping_fee(subtotal, zone)
actual = production_shipping_fee(subtotal, zone)
assert actual == expected
~~~

Test trên không kiểm tra gì độc lập. Nếu hàm production sai, expected cũng sai theo.

### 8.3. Oracle dạng bảng ví dụ

Có thể lưu các ví dụ được xác nhận:

| Subtotal | Zone | Expected fee |
| ---: | --- | ---: |
| 0 | STANDARD | 30.000 |
| 499.999 | STANDARD | 30.000 |
| 500.000 | STANDARD | 0 |
| 500.001 | STANDARD | 0 |
| 499.999 | REMOTE | 50.000 |
| 500.000 | REMOTE | 20.000 |
| 500.001 | REMOTE | 20.000 |

Expected result được tính độc lập từ decision table. Đây là nguồn dữ liệu rõ ràng để tester, developer và reviewer cùng đối chiếu.

### 8.4. Metamorphic relation để kiểm tra bổ sung

Ngoài expected cụ thể, có thể kiểm tra quan hệ giữa các đầu vào:

- Với cùng subtotal hợp lệ, phí REMOTE luôn cao hơn phí STANDARD đúng 20.000 VND.
- Với cùng zone STANDARD, mọi subtotal từ 500.000 trở lên có phí 0.
- Với cùng zone REMOTE, mọi subtotal từ 500.000 trở lên có phí 20.000.
- Tăng subtotal từ dưới ngưỡng lên đúng ngưỡng làm phí cơ bản giảm từ 30.000 xuống 0.

Các quan hệ này bổ sung cho ví dụ cụ thể, không thay thế oracle nghiệp vụ. Không nên áp dụng quan hệ đơn điệu cho tổng phí nếu chưa xét bước nhảy tại ngưỡng.

## 9. Thiết kế test case từ acceptance criteria

Một test case cần đủ thông tin để người khác chuẩn bị dữ liệu, thực hiện và xác minh cùng một kết quả.

### 9.1. Cấu trúc test case

| Thành phần | Nội dung |
| --- | --- |
| ID và tên | Định danh duy nhất, mô tả điều kiện chính |
| Requirement/AC | Điều khoản được xác minh |
| Priority/risk | Mức ưu tiên và lý do |
| Preconditions | Trạng thái ban đầu và dependency |
| Test data | Subtotal, zone, discount breakdown |
| Steps | Thao tác hoặc request |
| Expected result | Phí, mã lỗi, trạng thái và side effect |
| Evidence | Response, assertion, log, trace hoặc record |

### 9.2. Bộ test case cốt lõi

| Test ID | Dữ liệu | Expected result | AC |
| --- | --- | --- | --- |
| TC-FEE-01 | 499.999, STANDARD | Tổng phí 30.000 | AC-FEE-01 |
| TC-FEE-02 | 500.000, STANDARD | Tổng phí 0 | AC-FEE-02 |
| TC-FEE-03 | 500.001, STANDARD | Tổng phí 0 | AC-FEE-03 |
| TC-FEE-04 | 499.999, REMOTE | Tổng phí 50.000 | AC-FEE-04 |
| TC-FEE-05 | 500.000, REMOTE | Tổng phí 20.000 | AC-FEE-05 |
| TC-FEE-06 | 500.001, REMOTE | Tổng phí 20.000 | AC-FEE-05 |
| TC-FEE-07 | 0, STANDARD | Tổng phí 30.000 | AC-FEE-01 |
| TC-FEE-08 | -1, STANDARD | INVALID_SUBTOTAL; không có quote | AC-FEE-06 |
| TC-FEE-09 | 499999.5, STANDARD | INVALID_SUBTOTAL; không có quote | AC-FEE-06 |
| TC-FEE-10 | null, STANDARD | INVALID_SUBTOTAL; không có quote | AC-FEE-06 |
| TC-FEE-11 | 500.000, zone thiếu | DESTINATION_NOT_SUPPORTED | AC-FEE-07 |
| TC-FEE-12 | 500.000, zone không hỗ trợ | DESTINATION_NOT_SUPPORTED | AC-FEE-07 |
| TC-FEE-13 | 510.000 trước giảm, giảm 20.000, STANDARD | Subtotal 490.000; tổng phí 30.000 | AC-FEE-08 |
| TC-FEE-14 | 520.000 trước giảm, giảm 20.000, STANDARD | Subtotal 500.000; tổng phí 0 | AC-FEE-08 |

Đơn vị tiền tệ là VND. Trong bảng, dấu chấm dùng làm dấu phân cách hàng nghìn.

### 9.3. Test ở các cấp độ khác nhau

- Unit test: calculator nhận subtotal và zone, trả đúng các thành phần phí.
- Component test: dịch vụ báo giá lấy subtotal và zone đã được xác định, trả kết quả theo contract.
- Integration test: giỏ hàng, discount service và address classification phối hợp đúng.
- API test: request/response, mã lỗi và dữ liệu được trả về đúng.
- E2E chọn lọc: người dùng thay đổi giỏ hàng và địa chỉ, giao diện hiển thị phí cuối cùng đúng.

Không cần chạy mọi giá trị biên qua browser. Dùng test nhỏ cho nhiều dữ liệu và giữ E2E cho wiring cùng hành trình quan trọng.

## 10. Ví dụ code kiểm tra bằng dữ liệu độc lập

Pseudocode sau minh họa cách tham số hóa test từ bảng expected đã được review:

~~~python
import pytest

@pytest.mark.parametrize(
    "subtotal, zone, expected_fee",
    [
        (0, "STANDARD", 30000),
        (499999, "STANDARD", 30000),
        (500000, "STANDARD", 0),
        (500001, "STANDARD", 0),
        (499999, "REMOTE", 50000),
        (500000, "REMOTE", 20000),
        (500001, "REMOTE", 20000),
    ],
)
def test_shipping_fee(subtotal, zone, expected_fee):
    result = shipping_fee_calculator.quote(subtotal, zone)
    assert result.total_fee == expected_fee
~~~

Test dùng expected literal từ decision table, không gọi lại hàm production để tạo expected. Trong dự án thực tế, cần xác minh calculator được kiểm thử là implementation đang được build sử dụng.

### 10.1. Test validation

~~~python
@pytest.mark.parametrize(
    "subtotal",
    [-1, None, 499999.5, "500000"],
)
def test_invalid_subtotal_is_rejected(subtotal):
    result = shipping_fee_calculator.quote(subtotal, "STANDARD")

    assert result.error_code == "INVALID_SUBTOTAL"
    assert result.quote is None
~~~

Nếu API nhận JSON, kiểu dữ liệu có thể được kiểm tra ở request validation layer. Cần xác định contract phân biệt số nguyên JSON với chuỗi số.

### 10.2. Test quan hệ phụ phí

~~~python
def test_remote_zone_adds_exact_surcharge():
    standard = shipping_fee_calculator.quote(500000, "STANDARD")
    remote = shipping_fee_calculator.quote(500000, "REMOTE")

    assert remote.total_fee - standard.total_fee == 20000
~~~

Đây là metamorphic check bổ sung. Vẫn cần test cụ thể cho cả hai expected result để tránh hai kết quả cùng sai nhưng chênh lệch vẫn đúng.

## 11. Chuẩn bị test data và môi trường

### 11.1. Dữ liệu cần có

Với unit test:

- Subtotal hợp lệ và không hợp lệ.
- Zone STANDARD và REMOTE.
- Các giá trị quanh ngưỡng.
- Discount breakdown tạo ra subtotal mong muốn.

Với integration test:

- Cart hoặc order có item và giá cụ thể.
- Discount/voucher đã được cấu hình.
- Địa chỉ được address service phân loại.
- Mapping vùng có version hoặc fixture xác định.
- Các trạng thái lỗi của address service nếu cần.

### 11.2. Kiểm soát nguồn subtotal

Không nên chỉ gửi một con số subtotal từ client nếu hệ thống phải tự tính từ giỏ hàng. Integration test cần xác minh:

- Giá item được lấy từ nguồn có thẩm quyền.
- Discount hợp lệ được áp dụng.
- Subtotal sau giảm giá được tính đúng.
- Thuế và shipping không bị cộng vào subtotal dùng xét ngưỡng.
- Client không thể sửa subtotal để tự nhận miễn phí.

Đây là một rủi ro bảo mật và tính toàn vẹn dữ liệu.

### 11.3. Kiểm soát zone

Unit test có thể truyền trực tiếp STANDARD hoặc REMOTE. Integration test cần xác minh address classification trả đúng zone. Nếu service lỗi, test xác minh hệ thống không âm thầm mặc định STANDARD.

### 11.4. Môi trường

Ghi lại:

- Build/commit.
- Version của fee policy.
- Version hoặc fixture của address service.
- Currency và locale.
- Feature flag liên quan.
- Test data ID.
- Môi trường unit, integration, staging hoặc sandbox.

## 12. Đánh giá rủi ro và ưu tiên kiểm thử

Không phải test case nào cũng có cùng mức quan trọng. Lỗi tính phí có thể gây mất doanh thu, thu thừa khách hàng hoặc tạo khiếu nại.

### 12.1. Rủi ro chính

| Rủi ro | Tác động | Ví dụ failure |
| --- | --- | --- |
| R-FEE-01: Sai ngưỡng | Cao | Đơn đúng 500.000 vẫn bị thu phí cơ bản |
| R-FEE-02: Sai thứ tự giảm giá | Cao | Đơn sau voucher dưới ngưỡng nhưng vẫn được miễn |
| R-FEE-03: Mất phụ phí vùng xa | Trung bình–cao | Đơn remote không thu phụ phí |
| R-FEE-04: Thu phụ phí sai vùng | Cao | Địa chỉ standard bị tính như remote |
| R-FEE-05: Tin subtotal từ client | Rất cao | Người dùng sửa subtotal để nhận miễn phí |
| R-FEE-06: Lookup vùng lỗi nhưng mặc định | Cao | Phí không nhất quán khi dependency gặp sự cố |
| R-FEE-07: Sai kiểu hoặc overflow | Trung bình–cao | Giá trị bất thường tạo phí sai hoặc lỗi hệ thống |

### 12.2. Ưu tiên test

Có thể dùng thang Impact và Likelihood để xếp thứ tự:

\[
Risk\ Score = Impact \times Likelihood
\]

Đây là cách sắp xếp tham khảo; nhóm cần thống nhất thang điểm. Với bài này:

- Kiểm tra subtotal được tính ở server và không tin client: ưu tiên rất cao.
- Kiểm tra ngưỡng đúng 500.000: ưu tiên cao vì dễ có lỗi toán tử.
- Kiểm tra giảm giá trước ngưỡng: ưu tiên cao vì ảnh hưởng trực tiếp phí.
- Kiểm tra phụ phí remote: ưu tiên cao do ảnh hưởng doanh thu và trải nghiệm.
- Kiểm tra lookup zone lỗi: ưu tiên cao vì có thể âm thầm tạo báo giá sai.

### 12.3. Coverage không chỉ là số test

Một suite có 14 test case nhưng thiếu kiểm tra subtotal từ server vẫn có thể bỏ sót rủi ro nghiêm trọng. Cần truy vết:

- AC nào đã có test?
- Test nào đã chạy trên build hiện tại?
- Evidence nào chứng minh expected?
- Rủi ro nào chưa có test?
- Test nào bị blocked hoặc inconclusive?

## 13. Evidence: lưu gì để kết luận đáng tin?

Evidence là artifact hỗ trợ kết luận của test. Một test Pass cần chứng minh đúng criterion trong đúng build và điều kiện.

### 13.1. Evidence cho unit test

Có thể gồm:

- Test ID và test report.
- Build/commit.
- Input: subtotal và zone.
- Expected fee.
- Actual fee.
- Assertion result.
- Phiên bản fee policy hoặc test data.

### 13.2. Evidence cho integration/API test

Ngoài các trường trên, cần:

- Request ID/correlation ID.
- Cart/order ID.
- Discount breakdown.
- Subtotal được tính ở server.
- Address classification result.
- API response và error code.
- Bản ghi hoặc audit cần thiết.
- Log/trace của dependency nếu có.

### 13.3. Evidence phải hỗ trợ đúng claim

Ví dụ:

- Screenshot hiển thị “Miễn phí giao hàng” không chứng minh server đã tính đúng nếu UI tự tính.
- API response có totalFee bằng 0 không chứng minh subtotal được tính sau voucher nếu không có evidence về discount breakdown.
- Unit test calculator Pass không chứng minh address service phân loại vùng đúng.

Chọn nguồn quan sát phù hợp với điều khoản đang xác minh.

### 13.4. Mẫu evidence record

| Trường | Ví dụ |
| --- | --- |
| Evidence ID | EV-FEE-014 |
| Requirement/AC | REQ-FEE-01 / AC-FEE-08 |
| Test case/run | TC-FEE-13 / RUN-CI-2208 |
| Build | B-310, commit a1b2c3d |
| Input | Subtotal trước giảm 510.000; voucher 20.000; zone STANDARD |
| Expected | Subtotal sau giảm 490.000; fee 30.000 |
| Actual | Subtotal 490.000; fee 30.000 |
| Artifact | Test report, request/response, discount breakdown |
| Result | Pass |

Các ID và build trong ví dụ chỉ minh họa cách ghi evidence.

## 14. Truy vết yêu cầu đến test và kết quả

Ma trận truy vết giúp xác định criterion nào đã được kiểm tra và còn khoảng trống nào.

| Requirement/AC | Test case | Test level | Evidence cần có |
| --- | --- | --- | --- |
| AC-FEE-01 đến 05 | TC-FEE-01 đến 07 | Unit | Input, expected/actual, assertion |
| AC-FEE-06 | TC-FEE-08 đến 10 | Unit/API | Error code, không có quote |
| AC-FEE-07 | TC-FEE-11, 12 | Component/API integration | Zone lookup result và error |
| AC-FEE-08 | TC-FEE-13, 14 | Integration | Discount breakdown, subtotal server, fee |

### 14.1. Trạng thái cần phân biệt

- Designed: test case đã được thiết kế.
- Reviewed: test đã được review.
- Ready: dữ liệu và môi trường sẵn sàng.
- Not run: chưa thực thi.
- Passed: assertion đạt.
- Failed: phát hiện sai lệch.
- Blocked: không thể chạy do điều kiện ngoài.
- Inconclusive: chưa đủ bằng chứng.
- Evidence verified: artifact đã được review và hỗ trợ đúng criterion.

Không đánh đồng “đã có test case” với “đã có bằng chứng”.

### 14.2. Khi requirement đổi

Nếu Product Owner thay đổi ngưỡng từ 500.000 lên 600.000:

- Cập nhật requirement version và AC.
- Tìm tất cả test case dùng ngưỡng cũ.
- Cập nhật decision table và boundary values.
- Đánh dấu evidence cũ là stale đối với requirement mới.
- Chạy regression trên build mới.

Không chỉ sửa một con số trong code rồi giữ nguyên test report cũ.

## 15. Bài tập áp dụng: biến thể phí theo trọng lượng

Một sản phẩm mới yêu cầu:

> Đơn hàng nặng trên 5 kg có phụ phí 10.000 đồng. Đơn từ 500.000 đồng được miễn phí giao hàng cơ bản. Khu vực xa vẫn có phụ phí.

### 15.1. Nhiệm vụ

1. Liệt kê ít nhất năm điểm mơ hồ cần Product Owner làm rõ.
2. Đề xuất câu hỏi về cách tính trọng lượng, đơn vị, ngưỡng 5 kg và cách cộng phụ phí.
3. Viết acceptance criteria sau khi giả định các câu trả lời đã được xác nhận.
4. Tạo decision table có các điều kiện subtotal, zone và weight.
5. Xác định equivalence classes và boundary values.
6. Viết tối thiểu sáu test case với expected result.
7. Chỉ ra rủi ro cao nhất và evidence cần thu.

### 15.2. Gợi ý các điểm cần làm rõ

- Trọng lượng là tổng trọng lượng hàng hay trọng lượng đóng gói?
- Có làm tròn kilogram không?
- Đúng 5 kg có phụ phí không?
- Phụ phí trọng lượng cộng với phụ phí remote hay chỉ lấy mức cao hơn?
- Miễn phí cơ bản có xóa phụ phí trọng lượng không?
- Có giới hạn trọng lượng tối đa không?
- Trọng lượng lấy từ dữ liệu catalog hay cân thực tế?

### 15.3. Ví dụ lời giải với giả định đã được phê duyệt

Giả sử quy tắc được xác nhận:

- Dùng tổng trọng lượng đóng gói, đơn vị gram.
- Phụ phí 10.000 đồng khi trọng lượng lớn hơn 5.000 gram.
- Đúng 5.000 gram không bị phụ phí.
- Phụ phí trọng lượng và remote được cộng độc lập.
- Miễn phí cơ bản không xóa hai phụ phí.

Các boundary:

- 4.999 g: không phụ phí trọng lượng.
- 5.000 g: không phụ phí trọng lượng.
- 5.001 g: phụ phí trọng lượng 10.000.

Ví dụ decision table bổ sung:

| Đạt ngưỡng miễn cơ bản? | Remote? | Trọng lượng > 5.000 g? | Tổng phí |
| --- | --- | --- | ---: |
| Không | Không | Không | 30.000 |
| Không | Có | Không | 50.000 |
| Không | Không | Có | 40.000 |
| Không | Có | Có | 60.000 |
| Có | Không | Không | 0 |
| Có | Có | Không | 20.000 |
| Có | Không | Có | 10.000 |
| Có | Có | Có | 30.000 |

Ví dụ test:

- Subtotal 500.000, STANDARD, 5.000 g → 0.
- Subtotal 500.000, STANDARD, 5.001 g → 10.000.
- Subtotal 500.000, REMOTE, 5.001 g → 30.000.
- Subtotal 499.999, REMOTE, 4.999 g → 50.000.
- Subtotal 499.999, STANDARD, 5.001 g → 40.000.
- Trọng lượng âm hoặc thiếu → từ chối theo validation contract đã thống nhất.

Expected result phải được tính từ rule đã phê duyệt. Nếu Product Owner chưa xác nhận cách cộng phụ phí, không thể chốt các expected result liên quan.

## 16. Những sai lầm thường gặp

- **Tự suy đoán yêu cầu:** biến cách hiểu cá nhân thành expected result.
- **Không hỏi về giá trị ngưỡng:** bỏ qua trường hợp đúng 500.000.
- **Không xác định subtotal:** dùng trước giảm giá thay vì sau giảm giá.
- **Nhầm miễn phí cơ bản với miễn mọi phụ phí:** tạo kết quả sai ở vùng xa.
- **Chỉ kiểm tra một ví dụ:** không bao phủ tổ hợp zone và threshold.
- **Không dùng decision table:** bỏ sót một nhánh điều kiện.
- **Chỉ chọn giá trị thông thường:** bỏ qua boundary.
- **Dùng production function làm oracle:** expected và actual có thể sai cùng cách.
- **Không kiểm tra nguồn subtotal:** client có thể thao túng dữ liệu.
- **Chỉ kiểm tra UI:** không chứng minh server tính và lưu đúng.
- **Evidence thiếu build hoặc input:** người khác không tái hiện được.
- **Tính coverage theo số test:** che giấu acceptance criteria chưa có bằng chứng.
- **Không cập nhật test khi requirement đổi:** evidence cũ bị dùng sai phiên bản.
- **Không ghi trạng thái blocked:** báo cáo tạo cảm giác đã kiểm thử.

## 17. Checklist hoàn thành một bài toán kiểm thử từ yêu cầu

### Làm rõ yêu cầu

- [ ] Đã ghi nguyên văn yêu cầu ban đầu.
- [ ] Đã liệt kê thuật ngữ và điều kiện mơ hồ.
- [ ] Đã đặt câu hỏi có thể làm thay đổi expected result.
- [ ] Đã ghi quyết định và người xác nhận.
- [ ] Câu hỏi còn mở được đánh dấu rõ.

### Thiết kế tiêu chí và dữ liệu

- [ ] Acceptance criteria có Given/When/Then hoặc cấu trúc tương đương.
- [ ] Decision table bao phủ mọi tổ hợp điều kiện đã chốt.
- [ ] Equivalence classes gồm lớp hợp lệ và không hợp lệ.
- [ ] Boundary values được chọn quanh ngưỡng.
- [ ] Test oracle độc lập và có nguồn.

### Test case và rủi ro

- [ ] Test case có precondition, input, steps và expected result.
- [ ] Test case liên kết với AC/requirement.
- [ ] Rủi ro được đánh giá theo tác động và khả năng xảy ra.
- [ ] Các nhánh rủi ro cao có test ở boundary phù hợp.
- [ ] Có test cho validation và dependency failure.

### Evidence và kết luận

- [ ] Evidence ghi build, environment, input, expected và actual.
- [ ] Nguồn quan sát phù hợp với claim.
- [ ] Có thể truy vết từ requirement tới test run và evidence.
- [ ] Pass, Fail, Blocked và Inconclusive được phân biệt.
- [ ] Evidence cũ được đánh giá khi requirement thay đổi.
- [ ] Khoảng trống có owner và hành động tiếp theo.

## Kết luận

Một yêu cầu tính phí đơn giản chỉ trở thành đối tượng kiểm thử đáng tin khi các thuật ngữ, ngưỡng, thứ tự tính và ngoại lệ đã được làm rõ. Từ quyết định nghiệp vụ đã xác nhận, tester phân rã acceptance criteria, dùng decision table để bao phủ tổ hợp điều kiện, equivalence partitioning để chọn lớp dữ liệu và boundary analysis để kiểm tra điểm chuyển quy tắc. Test oracle phải độc lập với implementation; test case cần gắn với requirement, rủi ro, dữ liệu và evidence cụ thể. Kết quả Pass chỉ có ý nghĩa khi bằng chứng đúng build, đúng điều kiện và hỗ trợ đúng claim. Quy trình này có thể áp dụng cho phí giao hàng, thuế, chiết khấu, hạn mức, hoa hồng và nhiều quy tắc nghiệp vụ khác: làm rõ trước, mô hình hóa, chọn test có chủ đích, rồi kết luận từ bằng chứng.
