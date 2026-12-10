# Pairwise testing và ý nghĩa của bao phủ từng cặp

## Mục tiêu và phạm vi

Một chức năng thường phụ thuộc vào nhiều tham số cùng lúc: hệ điều hành, trình duyệt, vai trò người dùng, phương thức thanh toán, khu vực, loại tài khoản, cấu hình, dữ liệu đầu vào và trạng thái hiện tại. Nếu kiểm tra mọi tổ hợp, số lượng test case có thể tăng rất nhanh. Với 5 tham số, mỗi tham số có 4 giá trị, kiểm thử toàn bộ cần 4 × 4 × 4 × 4 × 4 = 1.024 tổ hợp. Khi thêm tham số hoặc giá trị, chi phí tăng theo cấp số nhân.

**Pairwise testing** là kỹ thuật kiểm thử tổ hợp tham số, trong đó tập test được chọn sao cho mọi cặp giá trị hợp lệ của mọi cặp tham số đều xuất hiện ít nhất một lần. Kỹ thuật này dựa trên quan sát thực tế rằng nhiều lỗi tương tác phát sinh từ sự kết hợp của hai yếu tố, ví dụ trình duyệt và hệ điều hành, vai trò và quyền truy cập, phương thức thanh toán và loại tiền tệ. Pairwise giúp giảm số lượng tổ hợp cần chạy trong khi vẫn duy trì mức bao phủ cặp có thể đo lường.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, pairwise là một cách chọn dữ liệu và điều kiện kiểm thử sau khi yêu cầu đã được phân tích. Người thiết kế vẫn phải xác định lớp tương đương, giá trị biên, quy tắc nghiệp vụ, ràng buộc giữa tham số và expected result. Một bảng pairwise không tự tạo ra oracle; nó chỉ cho biết những tổ hợp tham số nào cần được đưa vào các test case.

Sau bài học, người học có thể:

- Giải thích pairwise testing và phân biệt nó với kiểm thử toàn bộ tổ hợp.
- Xác định tham số, giá trị của tham số và các ràng buộc giữa chúng.
- Giải thích ý nghĩa của một cặp giá trị và tiêu chí bao phủ từng cặp.
- Tạo một tập test pairwise đơn giản và kiểm tra lại tính bao phủ.
- Phân biệt pairwise với kiểm thử theo strength cao hơn như 3-way hoặc t-way.
- Xử lý tổ hợp không khả thi, phụ thuộc tham số và giá trị bị loại trừ.
- Kết hợp pairwise với phân lớp tương đương, giá trị biên và kiểm thử theo rủi ro.
- Đánh giá giới hạn của pairwise và bổ sung các tổ hợp quan trọng theo nghiệp vụ.
- Gắn từng test case với requirement, tham số, tổ hợp và expected result.
- Báo cáo độ bao phủ thiết kế riêng với kết quả thực thi pass/fail.

## 1. Pairwise testing là gì?

Pairwise testing, còn gọi là all-pairs testing, là một kỹ thuật kiểm thử dựa trên tổ hợp. Với một tập tham số đầu vào, kỹ thuật chọn các test case sao cho mọi cặp giá trị có thể có của mỗi cặp tham số đều được bao phủ ít nhất một lần.

Ví dụ một chức năng đăng nhập phụ thuộc vào ba tham số:

- Hệ điều hành: Windows hoặc macOS.
- Trình duyệt: Chrome hoặc Firefox.
- Vai trò: Admin hoặc Member.

Nếu kiểm thử toàn bộ, cần:

\[
2 \times 2 \times 2 = 8 \text{ tổ hợp}
\]

Pairwise có thể bao phủ mọi cặp giá trị bằng 4 test case:

| Test | Hệ điều hành | Trình duyệt | Vai trò |
|---|---|---|---|
| T1 | Windows | Chrome | Admin |
| T2 | Windows | Firefox | Member |
| T3 | macOS | Chrome | Member |
| T4 | macOS | Firefox | Admin |

Bốn test này bao phủ mọi cặp giá trị giữa:

- Hệ điều hành và trình duyệt.
- Hệ điều hành và vai trò.
- Trình duyệt và vai trò.

Ví dụ, cặp Windows–Chrome xuất hiện ở T1; Windows–Firefox ở T2; macOS–Chrome ở T3; macOS–Firefox ở T4. Tương tự, mọi cặp giữa trình duyệt và vai trò cũng đều xuất hiện ít nhất một lần.

Tập test này không chứa đủ tám tổ hợp ba chiều. Nó không kiểm tra mọi bộ ba hệ điều hành–trình duyệt–vai trò. Nó đảm bảo rằng mọi cặp giá trị của từng cặp tham số đã xuất hiện.

### 1.1. “Từng cặp” có nghĩa gì?

Giả sử có các tham số A, B và C:

- A có giá trị A1, A2.
- B có giá trị B1, B2.
- C có giá trị C1, C2.

Các cặp tham số cần xét là:

- (A, B)
- (A, C)
- (B, C)

Với cặp tham số (A, B), các cặp giá trị là:

- (A1, B1)
- (A1, B2)
- (A2, B1)
- (A2, B2)

Pairwise yêu cầu tất cả các cặp giá trị hợp lệ này xuất hiện trong ít nhất một test case. Điều kiện tương tự áp dụng cho (A, C) và (B, C).

Một test case chứa một giá trị của A, một giá trị của B và một giá trị của C. Vì vậy, mỗi test case đóng góp một cặp giá trị cho mỗi cặp tham số.

### 1.2. Pairwise không có nghĩa là mọi cặp test case

Cần phân biệt:

- **Cặp tham số:** ví dụ hệ điều hành và trình duyệt.
- **Cặp giá trị:** ví dụ Windows và Chrome.
- **Test case:** một dòng dữ liệu gồm một giá trị cho mỗi tham số.
- **Cặp chuyển tiếp:** khái niệm khác trong kiểm thử trạng thái, mô tả hai chuyển tiếp liên tiếp.

Pairwise quan tâm đến các cặp giá trị giữa các tham số trong cùng một test case. Nó không phải là kỹ thuật ghép từng test case thành cặp.

### 1.3. Vì sao pairwise có ích?

Pairwise giúp:

- Giảm số lượng test case so với kiểm thử toàn bộ tổ hợp.
- Bao phủ có hệ thống các tương tác hai tham số.
- Hạn chế lựa chọn dữ liệu tùy ý hoặc thiếu căn cứ.
- Dễ giải thích và đo lường mức bao phủ tổ hợp.
- Hữu ích khi chức năng có nhiều cấu hình, môi trường, vai trò hoặc lựa chọn đầu vào.
- Tạo tập regression nhỏ hơn khi cần kiểm tra nhanh nhiều tổ hợp.

Kỹ thuật này đặc biệt phù hợp khi số lượng tham số lớn nhưng phần lớn lỗi tương tác được kỳ vọng phát hiện qua các cặp yếu tố. Với luồng tài chính, bảo mật hoặc quy tắc có phụ thuộc nhiều điều kiện, cần bổ sung các tổ hợp mạnh hơn.

## 2. Tham số và giá trị của tham số

Trước khi tạo tập pairwise, cần mô hình hóa đúng các chiều đầu vào.

**Tham số (parameter)** là một yếu tố có thể thay đổi và ảnh hưởng đến hành vi cần kiểm thử. **Giá trị (value/level)** là một lựa chọn cụ thể của tham số.

Ví dụ:

| Tham số | Giá trị |
|---|---|
| Hệ điều hành | Windows, macOS, Linux |
| Trình duyệt | Chrome, Firefox, Safari |
| Vai trò | Admin, Member, Guest |
| Phương thức thanh toán | Thẻ, Chuyển khoản, Ví điện tử |
| Khu vực | Nội thành, Ngoại thành |

Trong ví dụ này có 5 tham số với số giá trị lần lượt là 3, 3, 3, 3 và 2.

### 2.1. Chọn tham số theo yêu cầu và rủi ro

Không đưa mọi trường dữ liệu vào mô hình chỉ vì chúng tồn tại. Một tham số nên được đưa vào khi nó có thể ảnh hưởng đến hành vi đang kiểm thử.

Nguồn tham số thường gặp:

- Cấu hình môi trường: hệ điều hành, trình duyệt, thiết bị, phiên bản.
- Đặc điểm người dùng: vai trò, loại tài khoản, trạng thái tài khoản.
- Lựa chọn nghiệp vụ: phương thức thanh toán, loại giao hàng, hạng thành viên.
- Dữ liệu đầu vào: loại dữ liệu, lớp giá trị, khoảng số, định dạng.
- Trạng thái: trạng thái đơn hàng, trạng thái giao dịch, trạng thái phê duyệt.
- Tích hợp: nhà cung cấp, phiên bản API, loại callback.
- Quyền và chính sách: quyền truy cập, khu vực được hỗ trợ, giới hạn tài khoản.

Một tham số có thể được mô hình hóa thành nhiều giá trị đại diện cho lớp tương đương thay vì liệt kê mọi giá trị thực tế. Ví dụ, tuổi có thể được chia thành dưới ngưỡng, đúng ngưỡng, trong miền hợp lệ và vượt ngưỡng. Cách chọn phải dựa trên quy tắc nguồn.

### 2.2. Giá trị tham số cần có ý nghĩa kiểm thử

Giá trị của tham số nên đại diện cho các hành vi hoặc cấu hình khác nhau. Tránh tạo các giá trị chỉ khác nhau về mặt hình thức nhưng không tạo ra khác biệt cần kiểm tra.

Ví dụ, nếu API chuẩn hóa chữ hoa và chữ thường trước khi xử lý, hai giá trị văn bản chỉ khác hoa/thường có thể cùng một lớp đối với một quy tắc cụ thể. Tuy nhiên, nếu mã sản phẩm phân biệt hoa/thường, chúng phải được giữ thành các giá trị riêng.

Các giá trị có thể bao gồm:

- Giá trị danh định.
- Giá trị biên.
- Lớp hợp lệ và không hợp lệ.
- Giá trị mặc định khi tham số bị bỏ qua.
- Giá trị đặc biệt như null hoặc chuỗi rỗng nếu hợp đồng phân biệt.
- Giá trị liên quan đến rủi ro hoặc lịch sử lỗi.

Pairwise không thay thế việc phân lớp tương đương. Nếu tham số có hàng triệu giá trị, cần chia miền thành lớp trước rồi chọn đại diện phù hợp.

### 2.3. Không nhầm tham số với bước thực hiện

Một test case có thể có nhiều bước, nhưng không phải mỗi bước là một tham số. Ví dụ đăng nhập có thể gồm nhập thông tin, gửi form và nhận phản hồi. Các tham số có thể là vai trò, trạng thái tài khoản và loại xác thực.

Mô hình tham số cần tập trung vào những yếu tố có thể thay đổi đầu vào hoặc điều kiện. Bước thực hiện được mô tả trong phần steps của test case.

## 3. Từ kiểm thử toàn bộ tổ hợp đến pairwise

### 3.1. Kiểm thử toàn bộ tổ hợp (Exhaustive Combination)

Nếu có n tham số, mỗi tham số có số giá trị tương ứng là v1, v2, ..., vn, tổng số tổ hợp toàn bộ là:

\[
N_{\text{all}} = \prod_{i=1}^{n} v_i
\]

Ví dụ có 4 tham số, mỗi tham số có 3 giá trị:

\[
N_{\text{all}} = 3 \times 3 \times 3 \times 3 = 81
\]

Khi có 6 tham số, mỗi tham số có 4 giá trị:

\[
N_{\text{all}} = 4^6 = 4096
\]

Kiểm thử toàn bộ có thể phù hợp khi số tổ hợp nhỏ hoặc khi mọi tổ hợp đều bắt buộc theo hợp đồng, an toàn, quy định hoặc quyết định rủi ro. Với không gian lớn, chi phí thực thi và bảo trì có thể vượt khả năng dự án.

### 3.2. Pairwise giảm số lượng như thế nào?

Pairwise tìm một tập test nhỏ hơn, trong đó mọi cặp giá trị của mỗi cặp tham số đều xuất hiện. Số test cần thiết phụ thuộc vào:

- Số lượng tham số.
- Số giá trị ở từng tham số.
- Sự cân bằng giữa các tham số.
- Ràng buộc giữa các giá trị.
- Mức bao phủ được yêu cầu.
- Thuật toán hoặc công cụ sinh test.

Không có một công thức đơn giản duy nhất cho số test pairwise trong mọi trường hợp. Với một số cấu hình nhỏ có thể tạo thủ công; với nhiều tham số và ràng buộc, nên dùng công cụ sinh covering array và kiểm tra lại kết quả.

### 3.3. So sánh minh họa

Với ba tham số nhị phân trong ví dụ đăng nhập:

| Phương pháp | Số test | Điều được bao phủ |
|---|---:|---|
| Toàn bộ tổ hợp | 8 | Mọi tổ hợp ba tham số |
| Pairwise | 4 | Mọi cặp giá trị của từng cặp tham số |

Pairwise giảm một nửa số test trong ví dụ này. Tỷ lệ tiết kiệm không cố định; có cấu hình pairwise chỉ giảm ít, có cấu hình giảm rất nhiều. Không nên cam kết trước một tỷ lệ tiết kiệm cho mọi dự án.

## 4. Kiểm tra tính bao phủ từng cặp

Để đánh giá một tập test có đạt pairwise hay không, cần liệt kê các cặp tham số và các cặp giá trị hợp lệ của chúng.

### 4.1. Liệt kê các cặp tham số

Với ba tham số A, B và C, có ba cặp tham số:

| Cặp tham số | Số cặp giá trị nếu mỗi tham số có 2 giá trị |
|---|---:|
| A–B | 4 |
| A–C | 4 |
| B–C | 4 |
| Tổng | 12 |

Nếu tất cả các tổ hợp đều khả thi, có 12 cặp giá trị cần được bao phủ.

Với n tham số, số cặp tham số là:

\[
\frac{n(n-1)}{2}
\]

Nếu các tham số có số giá trị khác nhau, số cặp giá trị cần xét cho một cặp tham số i và j là:

\[
v_i \times v_j
\]

Tổng số cặp giá trị trước khi xét ràng buộc là:

\[
N_{\text{pairs}} = \sum_{i<j} v_i v_j
\]

Đây là số cặp cần xem xét, không phải số test case cần chạy. Một test case có thể bao phủ một cặp cho mỗi cặp tham số.

### 4.2. Ma trận bao phủ ví dụ

Với bảng pairwise 4 test ở phần đầu, ma trận cặp giá trị được bao phủ như sau:

**Hệ điều hành – Trình duyệt**

| Cặp giá trị | Test |
|---|---|
| Windows – Chrome | T1 |
| Windows – Firefox | T2 |
| macOS – Chrome | T3 |
| macOS – Firefox | T4 |

**Hệ điều hành – Vai trò**

| Cặp giá trị | Test |
|---|---|
| Windows – Admin | T1 |
| Windows – Member | T2 |
| macOS – Member | T3 |
| macOS – Admin | T4 |

**Trình duyệt – Vai trò**

| Cặp giá trị | Test |
|---|---|
| Chrome – Admin | T1 |
| Chrome – Member | T3 |
| Firefox – Member | T2 |
| Firefox – Admin | T4 |

Mọi cặp giá trị đều xuất hiện. Đây là bằng chứng cụ thể cho pairwise coverage của tập test.

### 4.3. Công thức độ bao phủ pairwise

Có thể tính tỷ lệ:

\[
PairwiseCoverage =
\frac{\text{Số cặp giá trị hợp lệ đã xuất hiện}}
{\text{Tổng số cặp giá trị hợp lệ cần bao phủ}}
\times 100\%
\]

Với ví dụ trên:

\[
PairwiseCoverage = \frac{12}{12} \times 100\% = 100\%
\]

Khi có ràng buộc, mẫu số chỉ gồm các cặp giá trị khả thi theo mô hình đã xác nhận. Không tính tổ hợp bất khả thi vào mẫu số. Nếu một cặp bị loại bởi ràng buộc, cần ghi rõ lý do và nguồn của ràng buộc.

### 4.4. Bao phủ thiết kế khác kết quả thực thi

Pairwise coverage đo xem các cặp giá trị đã xuất hiện trong thiết kế test hay chưa. Nó không cho biết:

- Test đã được thực thi chưa.
- Test có pass hay fail.
- Môi trường có hoạt động đúng không.
- Expected result có chính xác không.
- Lỗi có được phát hiện hay không.

Có thể báo cáo riêng:

| Chỉ số | Ý nghĩa |
|---|---|
| Pairwise design coverage | Các cặp giá trị đã được đưa vào tập test thiết kế |
| Execution coverage | Các test case đã được thực thi trong phạm vi |
| Pass rate | Tỷ lệ test đã chạy và pass |
| Failed pair observations | Các cặp xuất hiện trong test có kết quả fail |
| Blocked / Not run | Các test chưa cung cấp kết quả do điều kiện thực thi |

Không dùng pass rate để thay cho pairwise coverage. Một bộ test có thể có 100% pairwise design coverage nhưng chưa chạy test nào.

## 5. Tạo tập pairwise bằng cách thủ công

Với số tham số và số giá trị nhỏ, có thể tạo bảng thủ công rồi kiểm tra tất cả cặp.

### 5.1. Ví dụ ba tham số nhị phân

Tham số:

- OS: Windows, macOS.
- Browser: Chrome, Firefox.
- Role: Admin, Member.

Tập test:

| Test ID | OS | Browser | Role |
|---|---|---|---|
| PW-001 | Windows | Chrome | Admin |
| PW-002 | Windows | Firefox | Member |
| PW-003 | macOS | Chrome | Member |
| PW-004 | macOS | Firefox | Admin |

### 5.2. Kiểm tra từng cặp

Với mỗi cặp tham số:

1. Liệt kê toàn bộ cặp giá trị hợp lệ.
2. Quét các dòng test.
3. Đánh dấu cặp đã xuất hiện.
4. Tìm cặp còn thiếu.
5. Bổ sung hoặc thay đổi dòng test để bao phủ cặp thiếu.
6. Kiểm tra lại tất cả cặp sau khi thay đổi.

Không chỉ nhìn bảng rồi kết luận “có vẻ đủ”. Một cặp có thể bị bỏ sót dù từng giá trị riêng lẻ đều đã xuất hiện.

### 5.3. Không lặp giá trị trong cùng tham số

Mỗi dòng test cần chọn đúng một giá trị cho mỗi tham số. Nếu một test có OS vừa Windows vừa macOS, đó không còn là một cấu hình đầu vào đơn lẻ theo mô hình này.

Nếu một chức năng cho phép nhiều lựa chọn đồng thời, ví dụ nhiều phương thức thanh toán được bật, hãy mô hình hóa tham số theo đúng cấu trúc tập hợp hoặc trạng thái cấu hình, không ép thành một lựa chọn đơn nếu hợp đồng cho phép nhiều lựa chọn.

## 6. Xử lý tham số có nhiều giá trị và số mức không đồng đều

Trong dự án thực tế, tham số thường có số giá trị khác nhau.

Ví dụ:

| Tham số | Giá trị | Số mức |
|---|---|---:|
| OS | Windows, macOS, Linux | 3 |
| Browser | Chrome, Firefox, Safari | 3 |
| Role | Admin, Member | 2 |
| Region | North, South, Central | 3 |

Không thể áp dụng nguyên xi bảng 2 × 2 × 2 ở ví dụ trước. Tập pairwise phải bao phủ mọi cặp giá trị giữa từng cặp tham số, kể cả khi số mức khác nhau.

### 6.1. Cần chú ý tham số có nhiều mức

Tham số có nhiều mức thường làm tăng số cặp giá trị cần bao phủ. Ví dụ OS có 3 mức và Browser có 3 mức tạo 9 cặp giá trị OS–Browser. Role có 2 mức và Region có 3 mức tạo 6 cặp giá trị Role–Region.

Khi số mức không đồng đều:

- Đảm bảo mọi mức của từng tham số xuất hiện.
- Đảm bảo mọi cặp giá trị khả thi giữa từng cặp tham số xuất hiện.
- Không chỉ cân bằng tần suất từng giá trị mà bỏ sót cặp.
- Kiểm tra lại cặp sau mọi thay đổi trong bảng.

### 6.2. Giá trị có tần suất xuất hiện khác nhau

Một covering array có thể dùng một số giá trị nhiều lần hơn các giá trị khác. Pairwise yêu cầu bao phủ cặp, không bắt buộc mọi giá trị xuất hiện cùng số lần.

Tuy nhiên, nếu một tham số có phân bố sử dụng thực tế rất lệch, nhóm có thể cần thêm test theo tần suất hoặc rủi ro để xác minh hành vi phổ biến. Pairwise là tiêu chí tổ hợp, không phải mô hình thống kê người dùng.

### 6.3. Chọn giá trị đại diện trước khi sinh tổ hợp

Nếu tham số có hàng trăm giá trị, không đưa tất cả vào bảng pairwise. Trước tiên hãy dùng:

- Phân lớp tương đương.
- Giá trị biên.
- Giá trị mặc định.
- Giá trị đặc biệt.
- Các trường hợp có lịch sử lỗi.
- Các mức cấu hình quan trọng.

Ví dụ, kích thước tệp có thể được biểu diễn bằng các mức: rỗng, dưới giới hạn, đúng giới hạn, vượt giới hạn. Đây là các lớp hoặc biên có ý nghĩa hơn việc liệt kê mọi số byte.

## 7. Ràng buộc giữa các tham số

Không phải mọi tổ hợp đều khả thi. Một số giá trị chỉ được phép khi tham số khác có giá trị cụ thể.

Ví dụ:

- Safari chỉ được hỗ trợ trên macOS trong phạm vi kiểm thử đã chọn.
- Ví điện tử chỉ khả dụng ở một số khu vực.
- Tài khoản Guest không được truy cập chức năng quản trị.
- Một phương thức thanh toán chỉ hỗ trợ một số loại tiền tệ.
- Một thiết bị không hỗ trợ một phiên bản giao thức cụ thể.

### 7.1. Ràng buộc khả thi

Ràng buộc khả thi (feasibility constraint) loại bỏ tổ hợp không thể thiết lập hoặc không tồn tại trong môi trường.

Ví dụ, nếu môi trường kiểm thử không có Safari trên Linux, tổ hợp Linux–Safari có thể không khả thi để chạy UI test. Cần ghi nhận ràng buộc môi trường và không tính cặp đó vào tập cặp khả thi của mô hình kiểm thử tương ứng.

### 7.2. Ràng buộc nghiệp vụ

Ràng buộc nghiệp vụ mô tả tổ hợp bị cấm theo quy tắc sản phẩm. Ví dụ Guest không có quyền truy cập chức năng quản trị.

Điểm quan trọng: nếu hệ thống cần từ chối tổ hợp đó, không được loại nó khỏi test chỉ vì nó “không hợp lệ”. Đây chính là một đầu vào cần kiểm thử âm.

Phân biệt:

- Tổ hợp không thể tạo hoặc không có ý nghĩa trong môi trường: có thể loại khỏi tập khả thi, ghi lý do.
- Tổ hợp người dùng có thể gửi nhưng sản phẩm phải từ chối: giữ lại như negative test.
- Tổ hợp chưa rõ quy tắc: đánh dấu cần xác nhận, không tự loại hoặc tự chấp nhận.

### 7.3. Ví dụ ràng buộc

| OS | Browser | Khả thi trong môi trường? | Ghi chú |
|---|---|---|---|
| Windows | Chrome | Có | Cấu hình được hỗ trợ |
| Windows | Firefox | Có | Cấu hình được hỗ trợ |
| macOS | Chrome | Có | Cấu hình được hỗ trợ |
| macOS | Firefox | Có | Cấu hình được hỗ trợ |
| Linux | Chrome | Có | Cấu hình được hỗ trợ |
| Linux | Firefox | Có | Cấu hình được hỗ trợ |
| Linux | Safari | Không | Không có môi trường thực thi tương ứng |

Nếu sản phẩm có thể nhận yêu cầu chọn Safari trên Linux qua API hoặc cấu hình, cần test cách từ chối theo hợp đồng ở một tầng phù hợp. Việc không có môi trường chạy trình duyệt không tự chứng minh hệ thống từ chối cấu hình đó đúng.

### 7.4. Ràng buộc có thể làm mất cặp

Khi một tổ hợp bị loại, các cặp giá trị liên quan có thể không còn khả thi. Công cụ sinh test cần biết ràng buộc để không cố tạo một tổ hợp không thể chạy.

Tuy nhiên, ràng buộc quá rộng có thể vô tình loại bỏ nhiều cặp quan trọng và làm coverage giảm. Cần review từng ràng buộc với người hiểu miền nghiệp vụ và môi trường.

Một cặp chỉ được tính là khả thi nếu nó xuất hiện trong ít nhất một cấu hình đầy đủ thỏa tất cả ràng buộc. Hai giá trị có vẻ tương thích khi chỉ xét riêng chúng vẫn có thể không tạo được cấu hình hợp lệ khi kết hợp với các tham số còn lại. Vì vậy, mẫu số coverage nên được sinh từ tập cấu hình hợp lệ đã xác định, không chỉ từ việc kiểm tra từng ràng buộc cục bộ.

### 7.5. Báo cáo ràng buộc minh bạch

Khi báo cáo pairwise coverage, nên ghi:

- Danh sách tham số và giá trị.
- Danh sách ràng buộc.
- Nguồn xác nhận ràng buộc.
- Các cặp giá trị bị loại khỏi mẫu số.
- Các tổ hợp âm được kiểm thử riêng.
- Các cặp chưa bao phủ và lý do.

Không báo 100% pairwise coverage nếu đã loại bỏ các cặp mà không giải thích.

## 8. Kết hợp pairwise với phân lớp tương đương và giá trị biên

Pairwise không quyết định những giá trị nào đại diện tốt cho tham số. Đây là công việc của các kỹ thuật thiết kế test khác.

### 8.1. Phân lớp tương đương trước

Giả sử chức năng áp dụng giảm giá theo loại thành viên:

- Guest.
- Standard.
- Gold.
- Suspended.

Có thể xem đây là các lớp khác nhau vì hành vi hoặc quyền lợi có thể khác. Nếu có nhiều trạng thái thành viên hơn nhưng cùng quy tắc, có thể chọn đại diện theo lớp đã xác nhận.

Không chọn ngẫu nhiên một số mức rồi gọi là pairwise. Cần đảm bảo tập mức đại diện phản ánh mọi hành vi khác nhau mà yêu cầu cần kiểm tra.

### 8.2. Giá trị biên trước

Giả sử tham số số tiền có ngưỡng miễn phí giao hàng là 500.000 đồng. Các mức đại diện có thể gồm:

- Dưới ngưỡng: 499.999.
- Đúng ngưỡng: 500.000.
- Trên ngưỡng: 500.001.

Sau đó, kết hợp tham số số tiền với khu vực, hạng thành viên hoặc phương thức giao hàng bằng pairwise.

Các điểm biên vẫn cần được giữ lại ngay cả khi công cụ pairwise có thể chọn một giá trị khác trong cùng lớp. Không để việc tối ưu số lượng test xóa mất các biên nghiệp vụ bắt buộc.

### 8.3. Ví dụ checkout

Tham số:

| Tham số | Giá trị đại diện |
|---|---|
| Membership | Standard, Gold |
| Region | Nội thành, Ngoại thành |
| Subtotal | 499.999, 500.000, 500.001 |
| Delivery | Tiêu chuẩn, Nhanh |

Nếu không có ràng buộc, tổng số tổ hợp là:

\[
2 \times 2 \times 3 \times 2 = 24
\]

Pairwise sẽ chọn một tập nhỏ hơn, nhưng tập cụ thể cần được tạo và kiểm tra bằng công cụ hoặc bảng coverage. Không được tự khẳng định một số dòng bất kỳ là pairwise nếu chưa xác minh đủ các cặp.

Sau khi sinh tập, review thêm các tổ hợp bắt buộc:

- Gold với đơn dưới ngưỡng.
- Standard tại đúng ngưỡng.
- Standard ngay dưới và ngay trên ngưỡng.
- Khu vực có phí giao hàng khác nhau.
- Giao nhanh nếu có phụ phí hoặc giới hạn.
- Tổ hợp có thể làm thay đổi thứ tự áp dụng giảm giá và phí giao hàng.

Pairwise cung cấp nền bao phủ cặp; các trường hợp nghiệp vụ quan trọng được bổ sung theo rule và risk.

## 9. Pairwise và mức bao phủ t-way

Pairwise là trường hợp đặc biệt của kiểm thử tổ hợp có strength bằng 2.

**t-way testing** yêu cầu mọi tổ hợp giá trị hợp lệ của mọi nhóm gồm t tham số đều xuất hiện ít nhất một lần.

| Strength | Ý nghĩa |
|---|---|
| 1-way | Mỗi giá trị của từng tham số xuất hiện ít nhất một lần |
| 2-way | Mọi cặp giá trị giữa mọi cặp tham số xuất hiện ít nhất một lần |
| 3-way | Mọi tổ hợp giá trị của mọi bộ ba tham số xuất hiện ít nhất một lần |
| 4-way | Mọi tổ hợp giá trị của mọi bộ bốn tham số xuất hiện ít nhất một lần |
| t-way | Bao phủ mọi tổ hợp hợp lệ của từng nhóm t tham số |

### 9.1. Khi nào pairwise chưa đủ?

Một lỗi có thể chỉ xuất hiện khi ba hoặc nhiều điều kiện đồng thời đúng.

Ví dụ:

- Chỉ xảy ra trên macOS.
- Chỉ khi dùng Safari.
- Chỉ khi vai trò là Admin.

Từng cặp trong ba yếu tố có thể hoạt động bình thường, nhưng tổ hợp ba yếu tố vẫn có thể gây lỗi. Pairwise không đảm bảo phát hiện lỗi này.

Các trường hợp pairwise có thể chưa đủ:

- Quy tắc nghiệp vụ có điều kiện AND gồm ba hoặc nhiều tham số.
- Hệ thống có nhiều lớp quyền hoặc trạng thái phụ thuộc.
- Có tương tác giữa cấu hình, phiên bản và dữ liệu.
- Lỗi chỉ xảy ra ở một tổ hợp cụ thể có nhiều chiều.
- Khu vực có rủi ro bảo mật hoặc tài chính cao.
- Lịch sử lỗi cho thấy lỗi tương tác nhiều chiều.

### 9.2. Tăng strength theo rủi ro

Không nhất thiết tăng toàn bộ bộ test lên 3-way hoặc 4-way. Có thể:

- Dùng pairwise cho phần lớn tham số.
- Dùng 3-way cho nhóm tham số có tương tác đã biết.
- Kiểm thử toàn bộ tổ hợp cho một số quy tắc nhỏ nhưng rủi ro cao.
- Bổ sung test theo kịch bản end-to-end.
- Giữ các test hồi quy tái hiện lỗi lịch sử.

Ví dụ, nếu xác thực phụ thuộc đồng thời vai trò, trạng thái tài khoản và phương thức đăng nhập, nhóm có thể chọn 3-way cho ba tham số này trong khi các tham số giao diện khác vẫn dùng pairwise.

### 9.3. Strength không thay thế chất lượng dữ liệu

Tăng từ pairwise lên 3-way không tự đảm bảo test tốt nếu:

- Giá trị tham số được chọn sai.
- Thiếu lớp tương đương quan trọng.
- Biên không được đưa vào.
- Ràng buộc bị mô hình hóa sai.
- Expected result không rõ.
- Test không kiểm tra trạng thái hoặc side effect cần thiết.

Strength là tiêu chí bao phủ tổ hợp, không phải thước đo đầy đủ của chất lượng test case.

## 10. Pairwise cho kiểm thử cấu hình và môi trường

Một ứng dụng có thể chạy trên nhiều môi trường:

- Hệ điều hành.
- Trình duyệt.
- Phiên bản trình duyệt.
- Thiết bị.
- Độ phân giải.
- Ngôn ngữ.
- Múi giờ.

Nếu kiểm thử toàn bộ, số cấu hình có thể rất lớn.

### 10.1. Chọn tham số có ý nghĩa

Không nên đưa mọi thông số môi trường vào một mô hình duy nhất nếu chúng không ảnh hưởng đến chức năng đang kiểm tra.

Ví dụ với màn hình đăng nhập:

- OS: Windows, macOS.
- Browser: Chrome, Firefox, Safari.
- Viewport: Desktop, Mobile.
- Locale: vi-VN, en-US.

Có thể dùng pairwise để chọn cấu hình, nhưng cần thêm các tổ hợp bắt buộc như Safari trên macOS hoặc viewport mobile cho luồng responsive nếu đó là yêu cầu sản phẩm.

### 10.2. Phiên bản và tương thích

Nếu tham số là phiên bản, cần chọn mức đại diện:

- Phiên bản tối thiểu được hỗ trợ.
- Phiên bản phổ biến hiện tại.
- Phiên bản mới nhất được hỗ trợ.
- Phiên bản không được hỗ trợ nếu cần kiểm tra từ chối.

Không đưa mọi phiên bản phát hành vào mô hình nếu chúng cùng lớp tương thích và không có khác biệt cần kiểm tra. Tuy nhiên, các phiên bản có thay đổi API hoặc hành vi cần được tách.

### 10.3. Kiểm thử môi trường không thay thế kiểm thử nghiệp vụ

Pairwise trên OS, Browser và Locale có thể phát hiện lỗi hiển thị hoặc tương thích. Nó không thay thế test cho quyền truy cập, thanh toán, trạng thái đơn hàng hoặc quy tắc nghiệp vụ.

Nên tách các mô hình tham số theo mục tiêu để bảng test có thể giải thích rõ đang kiểm tra tương thích hay hành vi sản phẩm.

## 11. Pairwise cho API và dữ liệu đầu vào

Pairwise cũng hữu ích khi API có nhiều trường tùy chọn và cấu hình.

Ví dụ endpoint tạo đơn có các tham số:

- Loại tài khoản: Standard, Gold.
- Phương thức thanh toán: Card, Bank Transfer, Wallet.
- Khu vực: Local, Remote.
- Loại giao hàng: Standard, Express.
- Mã khuyến mãi: Absent, Valid, Expired.

Tổng số tổ hợp toàn bộ:

\[
2 \times 3 \times 2 \times 2 \times 3 = 72
\]

Một tập pairwise có thể giảm số test đáng kể, nhưng cần mô hình hóa ràng buộc:

- Wallet chỉ hỗ trợ một số khu vực.
- Express có thể không khả dụng với một số loại địa chỉ.
- Mã hết hạn phải được kiểm tra như đầu vào âm.
- Tài khoản Gold có thể có quy tắc ưu đãi riêng.

Không loại mã khuyến mãi hết hạn chỉ vì nó không tạo ra một đơn hàng thành công. Đây là một lớp đầu vào có thể gửi và hệ thống cần từ chối hoặc xử lý theo hợp đồng.

### 11.1. Expected result theo tổ hợp

Không phải mọi tổ hợp đều có cùng expected result. Một test case cần xác định:

- API có chấp nhận tổ hợp không?
- Nếu chấp nhận, phí, giảm giá và trạng thái đơn là gì?
- Nếu từ chối, lỗi nào được trả về?
- Có tạo bản ghi đơn hoặc giao dịch không?
- Có side effect nào được phép?
- Dữ liệu hiện tại có được giữ nguyên khi request lỗi không?

Nếu pairwise generator chỉ tạo bảng tham số, người thiết kế vẫn phải gắn mỗi dòng với test steps và oracle.

### 11.2. Phân biệt dữ liệu đầu vào với môi trường thực thi

Một số yếu tố như Browser hoặc OS là cấu hình chạy test; một số yếu tố như Payment Method là dữ liệu gửi vào hệ thống. Có thể kết hợp trong cùng mô hình nếu tương tác giữa chúng có ý nghĩa, nhưng cần biết yếu tố nào được điều khiển bởi test runner và yếu tố nào là payload.

Nếu môi trường không hỗ trợ một cấu hình, đó là ràng buộc thực thi. Nếu sản phẩm nhận cấu hình nhưng phải từ chối, đó là một trường hợp kiểm thử nghiệp vụ.

## 12. Tạo pairwise bằng công cụ

Khi có nhiều tham số, nhiều mức hoặc nhiều ràng buộc, tạo bảng thủ công dễ bỏ sót cặp. Công cụ sinh covering array có thể tạo tập test nhỏ và kiểm tra mức strength.

### 12.1. Đầu vào cần chuẩn bị

Trước khi dùng công cụ, chuẩn bị:

- Danh sách tham số.
- Danh sách giá trị của từng tham số.
- Các ràng buộc hợp lệ.
- Các tổ hợp bắt buộc phải có.
- Strength cần đạt, thường là 2 cho pairwise.
- Các trường hợp âm phải giữ lại.
- Mục tiêu hoặc giới hạn số test nếu dự án có.

Không nên để công cụ tự suy đoán giá trị hợp lệ hoặc ràng buộc nghiệp vụ.

### 12.2. Công cụ có thể làm gì?

Tùy công cụ, có thể:

- Sinh covering array theo strength.
- Áp dụng ràng buộc giữa tham số.
- Tối ưu số dòng.
- Xuất bảng CSV hoặc định dạng khác.
- Báo cáo cặp chưa bao phủ.
- Tạo seed để tái sinh tập test ổn định.

Công cụ khác nhau có thể cho ra tập test khác nhau nhưng cùng đạt pairwise. Tập nhỏ nhất về số dòng không phải lúc nào cũng là lựa chọn tốt nhất nếu khó đọc, khó chuẩn bị hoặc khó duy trì.

### 12.3. Không tin kết quả chỉ vì công cụ báo thành công

Sau khi sinh, cần review:

1. Tất cả tham số có xuất hiện đúng không?
2. Từng giá trị có được dùng không?
3. Mọi cặp giá trị khả thi có được bao phủ không?
4. Ràng buộc có bị áp dụng quá rộng không?
5. Tổ hợp âm cần kiểm tra có còn không?
6. Có test bắt buộc theo rủi ro bị thiếu không?
7. Có dòng nào trùng hoàn toàn hoặc không có mục tiêu không?
8. Expected result có thể xác định cho từng dòng không?

Nếu công cụ chỉ báo pairwise coverage, nó không xác nhận chất lượng yêu cầu hoặc tính đúng đắn của expected result.

## 13. Quy trình thiết kế pairwise từ yêu cầu đến test case

Có thể áp dụng trình tự sau:

1. **Xác định chức năng:** mô tả hành vi hoặc API cần kiểm thử.
2. **Thu thập quy tắc:** đọc requirement, acceptance criteria và hợp đồng dữ liệu.
3. **Xác định tham số:** chọn các yếu tố có thể làm thay đổi kết quả.
4. **Chọn giá trị:** dùng lớp tương đương, biên, giá trị mặc định và trường hợp đặc biệt.
5. **Xác định ràng buộc:** phân biệt ràng buộc môi trường, nghiệp vụ và tổ hợp cần từ chối.
6. **Chọn strength:** pairwise hoặc mức cao hơn dựa trên rủi ro.
7. **Sinh tập tổ hợp:** tạo thủ công cho ví dụ nhỏ hoặc dùng công cụ cho tập lớn.
8. **Xác minh coverage:** liệt kê từng cặp giá trị và kiểm tra tất cả đã xuất hiện.
9. **Bổ sung tổ hợp rủi ro:** giữ test bắt buộc và các tương tác ba chiều trở lên.
10. **Viết test case:** xác định precondition, input, steps và expected result.
11. **Truy vết:** liên kết test với requirement, tham số, giá trị và ràng buộc.
12. **Review tập test:** loại test trùng có căn cứ và giữ các trường hợp có mục tiêu khác.
13. **Thực thi và báo cáo:** phân biệt coverage thiết kế, execution và pass/fail.
14. **Cập nhật:** tái sinh hoặc điều chỉnh khi tham số, giá trị hay yêu cầu thay đổi.

### 13.1. Mẫu đặc tả tham số

| Parameter ID | Tên | Giá trị / Level | Nguồn | Ghi chú |
|---|---|---|---|---|
| P-OS | Hệ điều hành | Windows, macOS | ENV-01 | Môi trường được hỗ trợ |
| P-BROWSER | Trình duyệt | Chrome, Firefox | ENV-02 | Phiên bản theo ma trận tương thích |
| P-ROLE | Vai trò | Admin, Member | REQ-AUTH-01 | Hai lớp quyền khác nhau |

### 13.2. Mẫu ràng buộc

| Constraint ID | Điều kiện | Loại | Nguồn | Cách xử lý |
|---|---|---|---|---|
| C-01 | Safari chỉ chạy trên môi trường macOS đã cấp | Môi trường | ENV-03 | Loại khỏi tập chạy không khả thi |
| C-02 | Guest không được gọi thao tác quản trị | Nghiệp vụ | REQ-AUTH-04 | Giữ negative test và xác minh từ chối |
| C-03 | Wallet chỉ khả dụng tại khu vực được hỗ trợ | Nghiệp vụ | REQ-PAY-02 | Kiểm tra cả tổ hợp hợp lệ và tổ hợp phải từ chối |

### 13.3. Mẫu bảng pairwise

| Test ID | P-OS | P-BROWSER | P-ROLE | Constraint check | Expected result |
|---|---|---|---|---|---|
| PW-001 | Windows | Chrome | Admin | Hợp lệ | Kết quả theo quy tắc |
| PW-002 | Windows | Firefox | Member | Hợp lệ | Kết quả theo quy tắc |
| PW-003 | macOS | Chrome | Member | Hợp lệ | Kết quả theo quy tắc |
| PW-004 | macOS | Firefox | Admin | Hợp lệ | Kết quả theo quy tắc |

Đây là tập pairwise minh họa cho ba tham số nhị phân. Với dự án thật, thay tên tham số, mức và expected result bằng nội dung từ yêu cầu đã được phê duyệt.

### 13.4. Mẫu ma trận kiểm tra cặp

| Pair ID | Parameter pair | Value pair | Test ID | Covered? |
|---|---|---|---|---|
| PAIR-01 | OS–Browser | Windows–Chrome | PW-001 | Yes |
| PAIR-02 | OS–Browser | Windows–Firefox | PW-002 | Yes |
| PAIR-03 | OS–Browser | macOS–Chrome | PW-003 | Yes |
| PAIR-04 | OS–Browser | macOS–Firefox | PW-004 | Yes |
| PAIR-05 | OS–Role | Windows–Admin | PW-001 | Yes |
| PAIR-06 | OS–Role | Windows–Member | PW-002 | Yes |
| PAIR-07 | OS–Role | macOS–Member | PW-003 | Yes |
| PAIR-08 | OS–Role | macOS–Admin | PW-004 | Yes |
| PAIR-09 | Browser–Role | Chrome–Admin | PW-001 | Yes |
| PAIR-10 | Browser–Role | Chrome–Member | PW-003 | Yes |
| PAIR-11 | Browser–Role | Firefox–Member | PW-002 | Yes |
| PAIR-12 | Browser–Role | Firefox–Admin | PW-004 | Yes |

## 14. Ưu tiên và bổ sung test ngoài pairwise

Một tập pairwise có thể đạt 100% cặp nhưng vẫn không kiểm tra một số rủi ro quan trọng. Vì vậy, nên xác định tập test bắt buộc trước hoặc sau khi sinh pairwise.

### 14.1. Khi cần test bổ sung?

Bổ sung test khi:

- Quy tắc nghiệp vụ phụ thuộc đồng thời ba hoặc nhiều tham số.
- Có yêu cầu pháp lý, bảo mật hoặc tài chính.
- Một tổ hợp từng gây sự cố.
- Một giá trị có ý nghĩa đặc biệt không được đại diện tốt.
- Có sự kiện bất đồng bộ hoặc trạng thái làm thay đổi cách xử lý.
- Có tương tác giữa quyền, dữ liệu và thao tác.
- Có một cấu hình bắt buộc phải kiểm tra theo chính sách phát hành.

### 14.2. Không cố nhồi mọi yêu cầu vào một bảng pairwise

Một bộ test tốt có thể gồm:

- Tập pairwise cho các tham số chung.
- Tập test biên cho giới hạn quan trọng.
- Tập negative test cho tổ hợp bị cấm.
- Tập 3-way cho tương tác rủi ro cao.
- Test hồi quy cho defect lịch sử.
- Test end-to-end cho luồng nghiệp vụ cốt lõi.

Các tập có thể chia sẻ test case nếu cùng một dòng thực sự bao phủ nhiều mục tiêu. Nhưng cần giữ traceability để biết test nào đáp ứng yêu cầu nào.

### 14.3. Ưu tiên theo rủi ro

Có thể đánh giá tổ hợp theo:

- Khả năng lỗi khi các tham số kết hợp.
- Tác động nếu lỗi xảy ra.
- Tần suất người dùng sử dụng tổ hợp.
- Mức độ thay đổi gần đây.
- Lịch sử defect.
- Độ khó phát hiện hoặc khôi phục.
- Mức độ quan trọng của yêu cầu.

Ví dụ, cặp vai trò–trạng thái tài khoản có thể ưu tiên cao vì ảnh hưởng quyền truy cập. Cặp ngôn ngữ–độ phân giải có thể ưu tiên thấp hơn nếu chỉ ảnh hưởng bố cục phụ, nhưng vẫn cần xem xét nếu giao diện là chức năng cốt lõi.

## 15. Những giới hạn và sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng pairwise kiểm tra mọi tổ hợp | Bỏ sót tương tác ba chiều trở lên | Ghi rõ strength bằng 2 và bổ sung t-way theo rủi ro |
| Chọn tham số tùy ý | Bỏ qua yếu tố thực sự ảnh hưởng hành vi | Xuất phát từ yêu cầu, kiến trúc, dữ liệu và lịch sử lỗi |
| Đưa mọi giá trị thô vào mô hình | Tập test phình lớn và khó quản lý | Phân lớp tương đương và chọn đại diện trước |
| Không xác định ràng buộc | Công cụ tạo tổ hợp không thể chạy hoặc sai nghiệp vụ | Ghi constraint có nguồn và phân loại rõ |
| Loại mọi tổ hợp không hợp lệ | Bỏ mất negative test cần thiết | Phân biệt tổ hợp bất khả thi với tổ hợp phải bị sản phẩm từ chối |
| Chỉ kiểm tra từng giá trị riêng lẻ | Có thể bỏ sót cặp tương tác | Xác minh từng cặp giá trị của mỗi cặp tham số |
| Nhầm pairwise coverage với pass rate | Báo cáo chất lượng sai | Báo cáo design coverage và execution result riêng |
| Tin công cụ mà không kiểm tra | Cặp bị thiếu hoặc constraint bị áp dụng sai | Kiểm tra ma trận cặp và tập ràng buộc |
| Chỉ tối ưu số test nhỏ nhất | Test khó hiểu, khó chuẩn bị hoặc chẩn đoán | Cân bằng số dòng, khả năng bảo trì và độ rõ |
| Không giữ test theo rủi ro | Bỏ sót tổ hợp quan trọng dù pairwise đủ | Bổ sung test 3-way, negative và lịch sử lỗi |
| Không cập nhật khi tham số thay đổi | Tập test lỗi thời | Tái đánh giá mức, ràng buộc và coverage |
| Không xác định expected result | Có dữ liệu nhưng không thể kết luận pass/fail | Gắn oracle cho từng test case |

## 16. Bảo trì tập test pairwise

Tập pairwise thay đổi khi sản phẩm thêm tham số, thêm giá trị, thay đổi ràng buộc hoặc loại bỏ cấu hình.

### 16.1. Khi thêm tham số

Ví dụ thêm Locale vào mô hình đăng nhập. Cần xác định các cặp mới giữa Locale và từng tham số hiện có:

- Locale–OS.
- Locale–Browser.
- Locale–Role.

Không chỉ thêm một cột vào bảng hiện tại rồi coi coverage vẫn đủ. Các cặp mới phải được kiểm tra.

### 16.2. Khi thêm giá trị

Nếu Browser thêm Safari, cần bao phủ Safari với từng giá trị hợp lệ của OS và Role. Tập test hiện tại có thể vẫn bao phủ những cặp cũ nhưng thiếu các cặp có Safari.

### 16.3. Khi thay đổi ràng buộc

Nếu Safari được hỗ trợ thêm trên một môi trường mới, một số cặp trước đây không khả thi nay trở thành bắt buộc. Nếu một phương thức thanh toán bị ngừng hỗ trợ, các cặp liên quan cần được đánh giá và có thể được loại khỏi phạm vi hiện tại, đồng thời giữ lịch sử.

### 16.4. Phiên bản hóa mô hình

Nên lưu:

- Phiên bản danh sách tham số.
- Phiên bản giá trị.
- Phiên bản ràng buộc.
- Strength đã chọn.
- Công cụ hoặc phương pháp sinh.
- Tập test được tạo.
- Kết quả xác minh coverage.
- Lý do bổ sung hoặc loại test.

Điều này giúp so sánh tập test giữa các release và giải thích vì sao số lượng test thay đổi.

## 17. Checklist trước khi bàn giao

- [ ] Chức năng và hành vi cần kiểm thử được xác định rõ.
- [ ] Tham số được chọn từ yêu cầu hoặc rủi ro có căn cứ.
- [ ] Mỗi tham số có danh sách giá trị đại diện rõ ràng.
- [ ] Phân lớp tương đương và giá trị biên đã được xem xét trước khi sinh tổ hợp.
- [ ] Ràng buộc khả thi và ràng buộc nghiệp vụ được phân biệt.
- [ ] Tổ hợp phải bị từ chối vẫn được giữ thành negative test.
- [ ] Strength được xác định rõ; pairwise tương ứng với 2-way.
- [ ] Mọi cặp giá trị hợp lệ của từng cặp tham số đã được kiểm tra.
- [ ] Các cặp bị loại khỏi mẫu số có lý do và nguồn xác nhận.
- [ ] Test bổ sung theo rủi ro, lịch sử lỗi và quy tắc nhiều chiều đã được xem xét.
- [ ] Expected result và oracle được xác định cho từng test case.
- [ ] Pairwise design coverage được báo cáo riêng với execution coverage và pass rate.
- [ ] Công cụ sinh test và phiên bản mô hình được ghi nhận.
- [ ] Test trùng được review theo mục tiêu, không chỉ theo giá trị đầu vào.
- [ ] Các thay đổi về tham số, giá trị hoặc constraint có quy trình cập nhật coverage.
- [ ] Test case liên kết với requirement, parameter và constraint ID phù hợp.

## Kết luận

Pairwise testing chọn tập test sao cho mọi cặp giá trị hợp lệ giữa mọi cặp tham số xuất hiện ít nhất một lần. Kỹ thuật này giảm số tổ hợp so với exhaustive testing và cung cấp tiêu chí bao phủ có thể kiểm tra được. Giá trị của nó nằm ở việc tổ chức tương tác hai tham số một cách có hệ thống, không phải ở việc chứng minh mọi hành vi của sản phẩm đã được kiểm thử.

Để sử dụng hiệu quả, hãy xác định tham số và mức đại diện từ yêu cầu, làm rõ ràng buộc, chọn strength theo rủi ro, xác minh ma trận cặp và bổ sung các tổ hợp nhiều chiều quan trọng. Expected result vẫn phải được thiết kế cho từng test case. Báo cáo pairwise coverage riêng với kết quả thực thi giúp nhóm hiểu chính xác phần tương tác nào đã được đưa vào thiết kế và phần nào còn cần kiểm tra.

