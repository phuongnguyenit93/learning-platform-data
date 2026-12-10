# Kiểm chứng tập test sinh ra thật sự đạt mức bao phủ đã chọn

Khi có nhiều tham số và mỗi tham số có nhiều giá trị, số tổ hợp kiểm thử có thể tăng rất nhanh. Kiểm thử toàn bộ tổ hợp (full combination testing) có thể quá tốn kém, vì vậy nhóm thường chọn một mức bao phủ kết hợp như pairwise hoặc t-way để giảm số test case nhưng vẫn kiểm tra được các tương tác quan trọng.

Tuy nhiên, việc một công cụ sinh ra tập test với nhãn “pairwise” hoặc “3-way” không tự chứng minh rằng tập đó đã đạt mức bao phủ được yêu cầu. Tập test có thể thiếu một số tổ hợp, chứa dòng trùng lặp, bỏ sót giá trị, hoặc dùng tổ hợp không hợp lệ. Người kiểm thử cần kiểm chứng kết quả sinh ra bằng một tiêu chí rõ ràng, một danh sách tổ hợp khả thi và bằng chứng có thể truy vết.

Bài học này tập trung vào việc kiểm tra tập test sau khi sinh: xác định chính xác mức bao phủ đã chọn, tính các tổ hợp cần có, kiểm tra các tổ hợp đã được bao phủ, xử lý ràng buộc, phát hiện thiếu sót và ghi nhận kết quả. Mục tiêu là chứng minh tập test thực sự đáp ứng tiêu chí thiết kế đã thống nhất.

## 1. Phân biệt số lượng test case và mức bao phủ

Một tập test có nhiều dòng chưa chắc bao phủ tốt. Nhiều test case có thể lặp lại cùng một tổ hợp tham số, trong khi một số tổ hợp khác chưa xuất hiện.

Ví dụ, một chức năng có ba tham số:

- Trình duyệt: Chrome, Firefox.
- Vai trò: Guest, Member.
- Phương thức thanh toán: Card, COD.

Nếu mọi giá trị đều có thể kết hợp với nhau, số tổ hợp đầy đủ là:

\[
2 \times 2 \times 2 = 8
\]

Tập test có 8 dòng nhưng lặp lại một dòng nhiều lần vẫn có thể thiếu tổ hợp. Ngược lại, một tập 4 dòng được chọn đúng cách có thể bao phủ mọi cặp giá trị giữa các tham số.

Cần phân biệt:

| Chỉ số | Ý nghĩa | Điều nó chứng minh |
|---|---|---|
| Số test case | Tổng số dòng hoặc trường hợp trong tập test | Quy mô tập test |
| Độ bao phủ giá trị tham số | Mỗi giá trị của từng tham số đã xuất hiện hay chưa | Không bỏ sót giá trị đơn lẻ |
| Độ bao phủ kết hợp t-way | Các tổ hợp giá trị của từng nhóm t tham số đã xuất hiện hay chưa | Mức bao phủ tương tác đã chọn |
| Độ bao phủ toàn bộ | Mọi tổ hợp khả thi của tất cả tham số đều có mặt | Bao phủ đầy đủ theo mô hình tham số |
| Độ bao phủ thực thi | Các trường hợp đã thực sự được chạy | Mức kiểm tra đã thực hiện |
| Tỷ lệ Pass | Các trường hợp chạy thành công theo kết quả mong đợi | Kết quả kiểm thử, không phải độ bao phủ thiết kế |

Không dùng số lượng test case hoặc tỷ lệ Pass thay cho độ bao phủ kết hợp. Một test case Fail vẫn có thể đã thực thi và bao phủ tổ hợp tham số của nó; một test case Pass không chứng minh các tổ hợp khác đã được kiểm tra.

## 2. Xác định tiêu chí bao phủ trước khi kiểm chứng

Trước khi đánh giá tập test, hãy ghi rõ tiêu chí mà nhóm đã chọn. Các tiêu chí phổ biến gồm:

- **Full combination:** mọi tổ hợp giá trị khả thi của tất cả tham số.
- **Pairwise (2-way):** mọi cặp giá trị khả thi giữa mọi cặp tham số.
- **3-way:** mọi tổ hợp giá trị khả thi của từng nhóm ba tham số.
- **t-way:** mọi tổ hợp giá trị khả thi của từng nhóm t tham số.
- **Bao phủ giá trị:** mọi giá trị của từng tham số xuất hiện ít nhất một lần.
- **Bao phủ có mục tiêu:** các tổ hợp cụ thể được chọn theo rủi ro hoặc quy tắc nghiệp vụ.

Mức bao phủ phải được xác định cùng phạm vi tham số, giá trị và ràng buộc. Ví dụ, “đạt pairwise” chưa đủ rõ nếu không biết có bao nhiêu tham số, giá trị nào được đưa vào mô hình và tổ hợp nào bị cấm.

### 2.1. Pairwise bao phủ điều gì?

Pairwise yêu cầu mọi cặp giá trị giữa mọi cặp tham số đều xuất hiện trong ít nhất một test case hợp lệ.

Với ba tham số Browser, Role và Payment, các cặp tham số là:

- Browser – Role.
- Browser – Payment.
- Role – Payment.

Với mỗi cặp tham số, cần bao phủ các cặp giá trị có thể xảy ra. Pairwise không chỉ yêu cầu mỗi giá trị xuất hiện riêng lẻ. Một giá trị Browser có thể xuất hiện nhiều lần nhưng vẫn thiếu cặp Browser–Payment cụ thể.

### 2.2. t-way bao phủ điều gì?

Với mức t-way, cần xem xét mọi nhóm gồm t tham số và mọi tổ hợp giá trị khả thi của nhóm đó. Khi t tăng, mức bao phủ tương tác mạnh hơn nhưng số tổ hợp cần kiểm tra thường tăng.

- 2-way tập trung vào tương tác giữa từng cặp tham số.
- 3-way kiểm tra thêm tương tác đồng thời giữa ba tham số.
- 4-way kiểm tra tổ hợp của bốn tham số.
- Full combination kiểm tra toàn bộ tham số trong cùng một trường hợp.

Pairwise không bảo đảm phát hiện mọi lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng kết hợp. Nếu có quy tắc nghiệp vụ hoặc lịch sử lỗi cho thấy tương tác ba chiều quan trọng, hãy tăng mức t-way hoặc bổ sung test case có mục tiêu.

## 3. Xác định mô hình tham số và miền giá trị

Trước khi kiểm chứng, cần có mô hình tham số ổn định. Mỗi tham số phải có tên, ý nghĩa và danh sách giá trị rõ ràng.

Ví dụ:

| Tham số | Các giá trị |
|---|---|
| Browser | Chrome, Firefox |
| Role | Guest, Member |
| Payment | Card, COD |

Không nên gộp nhiều thuộc tính độc lập vào một tham số nếu chúng có thể thay đổi riêng. Cũng không nên chia một tham số thành quá nhiều giá trị gần như giống nhau nếu phân lớp tương đương đã cho thấy chúng có hành vi giống nhau đối với mục tiêu kiểm thử.

### 3.1. Giá trị phải đại diện cho dữ liệu kiểm thử thực tế

Giá trị trong mô hình cần ánh xạ được sang dữ liệu hoặc cấu hình thực tế. Ví dụ, Payment=Card cần chỉ rõ loại thẻ hoặc fixture thanh toán được dùng; Browser=Chrome cần xác định phiên bản hoặc nhóm phiên bản theo phạm vi dự án.

Nếu một giá trị chỉ là nhãn mà không thể tạo được trong môi trường, tập test có thể đạt bao phủ trên giấy nhưng không thực thi được. Hãy kiểm tra:

- Mỗi giá trị có dữ liệu hoặc cấu hình tương ứng.
- Các giá trị loại trừ nhau được phân biệt rõ.
- Các giá trị tương đương đã được phân lớp có căn cứ.
- Giá trị biên hoặc giá trị rủi ro cao được giữ riêng khi cần.
- Mô hình không bỏ qua trạng thái hoặc điều kiện nghiệp vụ quan trọng.

### 3.2. Tránh thay đổi miền giá trị sau khi sinh mà không tính lại

Nếu thêm một giá trị vào tham số, tập tổ hợp cần bao phủ sẽ thay đổi. Ví dụ, thêm Safari vào Browser làm tăng các cặp cần kiểm tra giữa Browser với Role và Payment.

Tương tự, nếu đổi một lớp tương đương, bỏ một giá trị hoặc tách lớp thành hai giá trị mới, cần sinh lại hoặc kiểm chứng lại tập test theo mô hình mới. Báo cáo bao phủ phải ghi phiên bản mô hình mà nó sử dụng.

## 4. Tính số tổ hợp cần bao phủ

Với các tham số độc lập, số tổ hợp toàn phần bằng tích số giá trị của từng tham số.

Nếu có \(k\) tham số và tham số thứ \(i\) có \(v_i\) giá trị:

\[
N_{\text{full}} = \prod_{i=1}^{k} v_i
\]

Ví dụ Browser có 2 giá trị, Role có 2 giá trị và Payment có 2 giá trị:

\[
N_{\text{full}} = 2 \times 2 \times 2 = 8
\]

Đối với pairwise, cần tính các cặp giá trị cho từng cặp tham số. Nếu không có ràng buộc:

\[
N_{\text{pairs}} =
\sum_{1 \leq i < j \leq k} v_i \times v_j
\]

Với ba tham số nhị phân ở ví dụ trên:

- Browser–Role: \(2 \times 2 = 4\) cặp.
- Browser–Payment: \(2 \times 2 = 4\) cặp.
- Role–Payment: \(2 \times 2 = 4\) cặp.

Tổng cộng có 12 cặp giá trị cần bao phủ. Một test case chứa ba giá trị sẽ bao phủ đúng một cặp cho mỗi cặp tham số, tức ba cặp trong tổng số 12.

Công thức trên áp dụng khi mọi giá trị đều có thể kết hợp. Khi có ràng buộc, cần đếm các tổ hợp khả thi thay vì lấy tích một cách máy móc.

### 4.1. Tính số tổ hợp t-way

Với một nhóm t tham số độc lập, số tổ hợp giá trị là tích số giá trị của các tham số trong nhóm đó. Tổng số tổ hợp t-way cần kiểm tra là tổng của các tích này trên mọi nhóm t tham số.

Ví dụ có bốn tham số A, B, C, D, mỗi tham số có hai giá trị. Ở mức 2-way có sáu cặp tham số, mỗi cặp có bốn tổ hợp giá trị, tổng cộng 24 cặp cần bao phủ. Ở mức 3-way có bốn nhóm tham số, mỗi nhóm có tám tổ hợp, tổng cộng 32 bộ ba cần bao phủ.

Khi có ràng buộc, hãy xác định tổ hợp nào thực sự khả thi trong từng nhóm trước khi lập mẫu số.

## 5. Ví dụ kiểm chứng một tập pairwise

Xét ba tham số nhị phân:

| Tham số | Giá trị |
|---|---|
| Browser | Chrome, Firefox |
| Role | Guest, Member |
| Payment | Card, COD |

Tập test sau có bốn dòng:

| Test case | Browser | Role | Payment |
|---|---|---|---|
| TC-01 | Chrome | Guest | Card |
| TC-02 | Chrome | Member | COD |
| TC-03 | Firefox | Guest | COD |
| TC-04 | Firefox | Member | Card |

Ta kiểm tra từng cặp tham số.

### 5.1. Ma trận Browser – Role

| Cặp giá trị | Đã có trong tập test? |
|---|---|
| Chrome – Guest | Có |
| Chrome – Member | Có |
| Firefox – Guest | Có |
| Firefox – Member | Có |

<text>Độ bao phủ Browser–Role: 4/4.</text>

### 5.2. Ma trận Browser – Payment

| Cặp giá trị | Đã có trong tập test? |
|---|---|
| Chrome – Card | Có |
| Chrome – COD | Có |
| Firefox – Card | Có |
| Firefox – COD | Có |

<text>Độ bao phủ Browser–Payment: 4/4.</text>

### 5.3. Ma trận Role – Payment

| Cặp giá trị | Đã có trong tập test? |
|---|---|
| Guest – Card | Có |
| Guest – COD | Có |
| Member – Card | Có |
| Member – COD | Có |

<text>Độ bao phủ Role–Payment: 4/4.</text>

Tập test này bao phủ đủ 12/12 cặp khả thi, đạt 100% pairwise theo mô hình đã nêu. Tập chỉ có bốn test case trong khi full combination cần tám test case. Điều này cho thấy có thể giảm số trường hợp mà vẫn đáp ứng tiêu chí pairwise.

Tuy nhiên, tập bốn test không bao phủ tất cả tám tổ hợp của cả ba tham số. Ví dụ, tổ hợp Chrome–Guest–COD không xuất hiện. Nếu lỗi chỉ xảy ra khi cả ba giá trị này kết hợp, pairwise có thể không phát hiện được.

## 6. Phát hiện tập test chưa đạt tiêu chí

Xét một tập test khác:

| Test case | Browser | Role | Payment |
|---|---|---|---|
| TC-01 | Chrome | Guest | Card |
| TC-02 | Chrome | Member | Card |
| TC-03 | Firefox | Guest | COD |
| TC-04 | Firefox | Member | COD |

Tập này có đủ cả hai giá trị của từng tham số. Tuy nhiên, chỉ kiểm tra sự xuất hiện của từng giá trị sẽ không phát hiện các cặp còn thiếu.

### 6.1. Kiểm tra từng cặp

| Nhóm tham số | Số cặp khả thi | Số cặp đã có | Cặp còn thiếu |
|---|---:|---:|---|
| Browser – Role | 4 | 4 | Không có |
| Browser – Payment | 4 | 2 | Chrome–COD; Firefox–Card |
| Role – Payment | 4 | 4 | Không có |
| **Tổng** | **12** | **10** | **2 cặp** |

Độ bao phủ pairwise là:

\[
\text{Pairwise coverage} =
\frac{10}{12} \times 100\% \approx 83{,}33\%
\]

Tập test này chưa đạt tiêu chí 100% pairwise, dù mọi giá trị riêng lẻ đều xuất hiện. Kết luận cần dựa trên các cặp còn thiếu, không dựa vào số dòng hoặc sự xuất hiện của từng giá trị.

### 6.2. Bổ sung test case để lấp khoảng trống

Có thể sửa hoặc bổ sung các dòng để bao phủ cặp còn thiếu. Ví dụ, thay TC-02 thành Chrome–Member–COD và TC-04 thành Firefox–Member–Card sẽ tạo ra tập bốn dòng ở ví dụ trước, bao phủ đủ 12 cặp.

Khi sửa tập test, cần kiểm tra lại toàn bộ tiêu chí vì một thay đổi có thể làm mất cặp đã bao phủ trước đó. Không chỉ thêm dòng để lấp một cặp mà bỏ qua các cặp khác. Sau mỗi lần thay đổi, hãy chạy lại bước kiểm chứng trên toàn bộ tập.

## 7. Xử lý ràng buộc và tổ hợp không khả thi

Trong nghiệp vụ thực tế, không phải mọi giá trị đều có thể kết hợp. Ví dụ:

- Guest không được dùng phương thức thanh toán Wallet đã lưu.
- Safari không được hỗ trợ trong một cấu hình tích hợp cụ thể.
- Một vai trò chỉ có thể xuất hiện ở một số trạng thái tài khoản.
- Một loại giao dịch không áp dụng cho một nhóm sản phẩm.

Các tổ hợp bị cấm cần được mô tả bằng ràng buộc (constraint). Nếu không, công cụ có thể sinh test case không thể thực hiện hoặc người kiểm thử có thể đánh giá sai độ bao phủ.

### 7.1. Ví dụ ràng buộc

Giả sử bổ sung Payment=Wallet và quy định:

- Guest không được dùng Wallet.
- Member được dùng Card, COD hoặc Wallet.

Khi đó, cặp Role=Guest và Payment=Wallet là không khả thi. Khi tính độ bao phủ, không đưa cặp này vào mẫu số của nhóm Role–Payment. Tuy nhiên, cần xác nhận rằng ràng buộc là quy tắc nghiệp vụ chính thức, không phải giả định do người thiết kế tự đặt ra.

### 7.2. Phân biệt tổ hợp bất khả thi và tổ hợp chưa được kiểm tra

| Tình trạng | Ý nghĩa | Cách xử lý |
|---|---|---|
| Khả thi và đã xuất hiện | Có ít nhất một test case hợp lệ bao phủ | Đánh dấu Covered |
| Khả thi nhưng chưa xuất hiện | Tập test còn thiếu bao phủ | Bổ sung hoặc sinh lại |
| Không khả thi có căn cứ | Ràng buộc nghiệp vụ cấm tổ hợp | Ghi Constraint Excluded và lý do |
| Chưa rõ khả thi | Chưa có quyết định hoặc ràng buộc chưa xác nhận | Làm rõ trước khi kết luận |
| Có trong tập nhưng dữ liệu sai | Dòng test không thực sự đại diện cho tổ hợp | Sửa dữ liệu hoặc loại khỏi số bao phủ |

Không được đánh dấu một tổ hợp là bất khả thi chỉ vì công cụ không sinh ra nó. Công cụ không tìm được tổ hợp có thể do thuật toán, cấu hình hoặc lỗi mô hình. Tính khả thi cần dựa trên quy tắc và dữ liệu nghiệp vụ.

### 7.3. Chỉ loại trừ tổ hợp bị ràng buộc thực sự

Một cặp giá trị chỉ được loại khỏi mẫu số nếu không tồn tại bất kỳ cách gán giá trị hợp lệ nào cho các tham số còn lại để tạo thành một test case khả thi. Nếu cặp có thể xuất hiện trong một bối cảnh khác, nó vẫn cần được bao phủ.

Với ràng buộc phức tạp, hãy dùng bộ kiểm tra tính khả thi hoặc rà soát quy tắc độc lập. Ghi rõ biểu thức ràng buộc, người xác nhận và phiên bản áp dụng để người khác có thể tái lập mẫu số.

## 8. Tính độ bao phủ một cách nhất quán

Với một tiêu chí t-way, có thể tính:

\[
\text{Coverage} =
\frac{\text{Số tổ hợp khả thi duy nhất đã được bao phủ}}
{\text{Tổng số tổ hợp khả thi theo mô hình}}
\times 100\%
\]

Cần xác định rõ:

- Tập tham số nằm trong phạm vi.
- Giá trị của từng tham số.
- Mức t-way được chọn.
- Danh sách ràng buộc.
- Quy tắc xác định một tổ hợp có khả thi hay không.
- Cách xử lý dòng trùng và test case không hợp lệ.
- Tập test nào được dùng để tính.

Một tổ hợp được tính là đã bao phủ khi có ít nhất một test case hợp lệ chứa đúng các giá trị của tổ hợp đó. Nhiều test case cùng chứa một tổ hợp vẫn chỉ đóng góp một tổ hợp duy nhất vào tử số.

### 8.1. Không đếm trùng

Giả sử Browser=Chrome và Role=Guest xuất hiện trong năm test case. Với nhóm tham số Browser–Role, cặp này chỉ được tính một lần. Số lần lặp có thể hữu ích cho kiểm thử lặp hoặc ổn định, nhưng không làm tăng độ bao phủ kết hợp.

Hãy chuẩn hóa giá trị trước khi so sánh. Ví dụ, nếu Chrome, chrome và CHROME là cùng một giá trị theo mô hình, cần ánh xạ chúng về cùng một mã chuẩn. Nếu hệ thống phân biệt chữ hoa/thường hoặc phiên bản, chúng phải được mô hình hóa thành giá trị khác nhau.

### 8.2. Phân biệt bao phủ thiết kế và bao phủ thực thi

Có hai báo cáo hữu ích:

- **Bao phủ thiết kế:** tập test đã sinh chứa các tổ hợp cần thiết và các test case đã được định nghĩa đầy đủ.
- **Bao phủ thực thi:** các test case có dữ liệu hợp lệ đã thực sự chạy và gửi được tổ hợp đến hệ thống.

Một test case bị chặn vì môi trường không sẵn sàng có thể thuộc bao phủ thiết kế nhưng chưa thuộc bao phủ thực thi. Một test case đã chạy nhưng Fail vẫn có thể được tính là đã thực thi tổ hợp; kết quả Fail phải được báo riêng.

Không gộp hai tỷ lệ thành một con số duy nhất nếu điều đó che khuất khoảng trống thực thi.

## 9. Dùng ma trận bao phủ để tìm tổ hợp còn thiếu

Một cách kiểm chứng dễ rà soát là lập ma trận cho từng cặp tham số. Với t lớn hơn 2, có thể dùng bảng hoặc danh sách tổ hợp theo từng nhóm tham số.

Mẫu ma trận:

| Nhóm tham số | Tổ hợp cần có | Đã bao phủ? | Test case đại diện |
|---|---|---|---|
| Browser–Role | Chrome–Guest | Có | TC-01 |
| Browser–Role | Chrome–Member | Có | TC-02 |
| Browser–Role | Firefox–Guest | Có | TC-03 |
| Browser–Role | Firefox–Member | Có | TC-04 |
| Browser–Payment | Chrome–Card | Có | TC-01 |
| Browser–Payment | Chrome–COD | Có | TC-02 |
| Browser–Payment | Firefox–Card | Có | TC-04 |
| Browser–Payment | Firefox–COD | Có | TC-03 |

Mỗi dòng cần ghi một test case thực tế có chứa tổ hợp đó. Nếu không có test case đại diện, đánh dấu Missing và tạo danh sách khoảng trống.

### 9.1. Tạo danh sách thiếu hụt (coverage gaps)

Báo cáo thiếu hụt nên chỉ rõ:

- Nhóm tham số nào chưa đủ.
- Tổ hợp giá trị nào còn thiếu.
- Tổ hợp đó có khả thi không.
- Ràng buộc nào ảnh hưởng.
- Mức rủi ro của khoảng trống.
- Test case nào cần thêm hoặc sửa.
- Người chịu trách nhiệm và trạng thái xử lý.

Ví dụ:

| Gap ID | Nhóm tham số | Tổ hợp thiếu | Khả thi? | Hành động |
|---|---|---|---|---|
| GAP-01 | Browser–Payment | Chrome–COD | Có | Bổ sung test case |
| GAP-02 | Browser–Payment | Firefox–Card | Có | Bổ sung test case |
| GAP-03 | Role–Payment | Guest–Wallet | Không | Ghi ràng buộc đã xác nhận |

Không nên chỉ báo “pairwise coverage 83%” mà không nêu các cặp thiếu. Danh sách gap giúp nhóm sửa đúng phần thiếu và kiểm chứng lại sau thay đổi.

## 10. Kiểm chứng dữ liệu của từng dòng test

Một tập test có thể bao phủ đủ trên bảng nhưng không thể thực hiện nếu dữ liệu thực tế không khớp mô hình. Ví dụ, dòng ghi Role=Guest nhưng tài khoản fixture lại có quyền Member; hoặc Payment=Wallet nhưng ví chưa được cấu hình.

Với từng dòng, hãy xác minh:

- Giá trị tham số được ánh xạ đúng sang dữ liệu hoặc cấu hình.
- Tiền điều kiện tạo được trạng thái yêu cầu.
- Các ràng buộc được thỏa mãn.
- Dữ liệu không bị thay đổi bởi test trước.
- Môi trường hỗ trợ giá trị đã chọn.
- Test case có thể chạy lại và cho cùng một cấu hình đầu vào.
- Kết quả mong đợi tương ứng với tổ hợp đó.

Nếu dữ liệu thực thi khác dữ liệu trong bảng sinh, không tính dòng đó là bao phủ tổ hợp tương ứng. Cần cập nhật fixture hoặc sửa mô hình.

### 10.1. Dòng test trùng lặp và dòng không hợp lệ

Dòng trùng có thể xuất hiện do công cụ sinh, thao tác ghép dữ liệu hoặc sửa thủ công. Hãy phân biệt:

- Trùng toàn bộ giá trị tham số.
- Trùng tổ hợp t-way nhưng khác giá trị ở tham số ngoài nhóm.
- Dòng khác nhau nhưng vi phạm cùng một ràng buộc.
- Dòng có dữ liệu không tạo được hoặc sai tiền điều kiện.

Dòng trùng toàn bộ không tăng độ bao phủ tổ hợp. Dòng trùng một số cặp vẫn có thể đóng góp cặp mới ở nhóm tham số khác, vì vậy không nên xóa chỉ dựa trên một cặp. Hãy đánh giá trên toàn bộ tiêu chí trước khi loại bỏ.

## 11. Pairwise không thay thế các kỹ thuật kiểm thử khác

Pairwise là kỹ thuật giảm tổ hợp, không phải bằng chứng rằng mọi rủi ro đã được kiểm tra.

Pairwise có thể bỏ sót:

- Lỗi chỉ xảy ra khi ba hoặc nhiều tham số kết hợp.
- Giá trị biên của một tham số.
- Chuỗi chuyển trạng thái cụ thể.
- Nhánh quyết định phụ thuộc vào nhiều điều kiện.
- Quy tắc nghiệp vụ đặc biệt.
- Lỗi về dữ liệu, quyền hoặc tích hợp không được biểu diễn trong mô hình tham số.

Vì vậy, cần kết hợp với:

- Phân lớp tương đương để xác định giá trị đại diện.
- Phân tích giá trị biên cho các ngưỡng.
- Bảng quyết định cho các quy tắc nghiệp vụ.
- Kiểm thử chuyển trạng thái cho luồng trạng thái.
- Kiểm thử theo rủi ro cho các tương tác có ảnh hưởng lớn.
- Test case đặc biệt cho lịch sử lỗi hoặc các điều kiện hiếm.

### 11.1. Khi nào cần tăng từ 2-way lên 3-way?

Hãy xem xét mức 3-way hoặc cao hơn khi:

- Có lỗi trước đây chỉ xuất hiện khi ba điều kiện cùng kết hợp.
- Ba tham số cùng quyết định một hành động quan trọng.
- Có tích hợp nhiều thành phần với cấu hình phụ thuộc nhau.
- Một tổ hợp ba chiều có tác động lớn đến tài chính, quyền truy cập hoặc dữ liệu.
- Yêu cầu nghiệp vụ mô tả rõ một quy tắc có ba điều kiện đồng thời.

Không cần tăng t một cách máy móc cho mọi tham số. Chọn mức bao phủ theo rủi ro, kiến trúc và mục tiêu kiểm thử. Có thể dùng pairwise cho phần lớn miền tham số và bổ sung các test case 3-way có mục tiêu cho khu vực rủi ro cao.

## 12. Quy trình kiểm chứng tập test sau khi sinh

Có thể áp dụng quy trình sau để xác nhận tập test đạt tiêu chí:

1. **Chốt mô hình:** ghi phiên bản tham số, giá trị và ràng buộc.
2. **Chốt mức bao phủ:** xác định pairwise, t-way, full combination hoặc tiêu chí có mục tiêu.
3. **Tính mẫu số:** liệt kê các tổ hợp khả thi cần bao phủ cho từng nhóm tham số.
4. **Chuẩn hóa tập test:** chuẩn hóa tên và giá trị, kiểm tra kiểu dữ liệu, dòng trùng và ràng buộc.
5. **Trích xuất tổ hợp thực tế:** từ mỗi dòng test, tạo các cặp hoặc nhóm t giá trị tương ứng.
6. **Đối chiếu:** so sánh tổ hợp đã xuất hiện với danh sách cần có.
7. **Lập danh sách thiếu:** ghi rõ tổ hợp khả thi chưa được bao phủ và các tổ hợp bị loại trừ có căn cứ.
8. **Kiểm tra khả năng thực thi:** xác minh fixture, cấu hình, tiền điều kiện và môi trường.
9. **Bổ sung hoặc sinh lại:** sửa tập test để lấp gap mà không phá vỡ bao phủ đã đạt.
10. **Chạy lại kiểm chứng độc lập:** tính lại toàn bộ tiêu chí sau khi sửa.
11. **Lưu bằng chứng:** lưu mô hình, phiên bản công cụ, cấu hình, seed nếu có, tập test và báo cáo bao phủ.
12. **Theo dõi thực thi:** báo cáo riêng các trường hợp đã chạy, bị chặn, Pass và Fail.

### 12.1. Kiểm chứng độc lập với công cụ sinh

Nếu có thể, hãy dùng một bộ kiểm tra hoặc cách tính độc lập với công cụ sinh test. Công cụ sinh và công cụ kiểm chứng dùng chung một logic có thể cùng mắc một lỗi, khiến báo cáo bao phủ sai vẫn được chấp nhận.

Kiểm tra độc lập có thể gồm:

- Tự lập danh sách mọi cặp hoặc nhóm t-way khả thi.
- Đọc lại các dòng test đã xuất.
- Chuẩn hóa và trích xuất tổ hợp từ dữ liệu thực tế.
- Đối chiếu danh sách cần có với danh sách đã có.
- Kiểm tra lại ràng buộc và các trường hợp bị loại trừ.

Với mô hình nhỏ, có thể rà soát bằng bảng tính hoặc bảng ma trận. Với mô hình lớn, dùng script hoặc công cụ kiểm chứng chuyên dụng, nhưng cần lưu phiên bản, cấu hình và kết quả để tái lập.

## 13. Ghi nhận bằng chứng và truy vết

Báo cáo bao phủ nên cho người rà soát biết chính xác kết quả được tính từ mô hình nào và tập test nào.

Các thông tin nên lưu:

| Trường | Nội dung |
|---|---|
| Coverage run ID | Mã lần kiểm chứng |
| Requirement ID | Yêu cầu hoặc mục tiêu nguồn |
| Model version | Phiên bản mô hình tham số |
| Parameters | Danh sách tham số và giá trị |
| Constraints | Các ràng buộc và căn cứ |
| Coverage strength | 2-way, 3-way, t-way hoặc full |
| Generated suite version | Phiên bản tập test được kiểm tra |
| Generator | Tên và phiên bản công cụ sinh |
| Checker | Tên và phiên bản công cụ kiểm chứng |
| Feasible combinations | Tổng tổ hợp khả thi |
| Covered combinations | Số tổ hợp duy nhất đã có |
| Coverage percentage | Tỷ lệ bao phủ |
| Missing combinations | Danh sách tổ hợp còn thiếu |
| Excluded combinations | Tổ hợp bị loại cùng lý do |
| Execution status | Chưa chạy, đã chạy, bị chặn, Pass hoặc Fail |

Mỗi test case nên có ID và liên kết đến tổ hợp hoặc nhóm tổ hợp mà nó bao phủ. Với pairwise, một test case thường bao phủ nhiều cặp; ma trận truy vết cần thể hiện được quan hệ đó.

### 13.1. Phân biệt kết quả sinh và kết quả chạy

Báo cáo nên có các trạng thái riêng:

- Generated: test case đã được sinh.
- Validated: dữ liệu và ràng buộc đã được kiểm chứng.
- Executed: test case đã được chạy.
- Blocked: không thể chạy do môi trường hoặc tiền điều kiện.
- Passed/Failed: kết quả so với kỳ vọng.

Một tập test có thể đạt 100% bao phủ thiết kế nhưng mới chạy 70% do môi trường bị chặn. Hãy báo cáo hai con số riêng và giải thích phần còn thiếu.

## 14. Mẫu báo cáo kiểm chứng bao phủ

Có thể dùng mẫu sau:

| Hạng mục | Kết quả minh họa |
|---|---|
| Mô hình | Browser, Role, Payment |
| Số tham số | 3 |
| Mức bao phủ | Pairwise (2-way) |
| Ràng buộc | Không có |
| Số test case | 4 |
| Số cặp khả thi | 12 |
| Số cặp đã bao phủ | 12 |
| Cặp còn thiếu | 0 |
| Độ bao phủ thiết kế | 100% |
| Số test đã thực thi | 4 |
| Số test Pass | 3 |
| Số test Fail | 1 |
| Độ bao phủ thực thi | 100% |
| Kết luận | Đạt tiêu chí pairwise; có một lỗi cần xử lý |

Trong ví dụ này, một test Fail vẫn đã thực thi và bao phủ tổ hợp. Tỷ lệ Pass là 75%, còn độ bao phủ thực thi theo tổ hợp là 100%. Hai chỉ số trả lời hai câu hỏi khác nhau.

Nếu một test bị Blocked, nó có thể vẫn thuộc tập thiết kế đã được xác minh nhưng không được tính vào bao phủ thực thi. Báo cáo phải nêu rõ cách tính để tránh hiểu nhầm.

## 15. Những sai sót thường gặp

**Dựa vào nhãn của công cụ sinh:** Công cụ báo pairwise không đủ để kết luận tập test đạt 100%. Hãy kiểm tra lại các cặp thực tế.

**Chỉ kiểm tra mọi giá trị đã xuất hiện:** Mỗi giá trị có thể xuất hiện nhưng một số cặp giá trị vẫn thiếu. Hãy kiểm tra theo từng nhóm tham số.

**Đếm số dòng thay cho số tổ hợp duy nhất:** Dòng trùng không tăng bao phủ. Hãy chuẩn hóa và loại trùng khi tính tử số.

**Loại tổ hợp không khả thi mà không có căn cứ:** Việc bỏ một tổ hợp làm giảm mẫu số. Chỉ loại khi ràng buộc nghiệp vụ đã được xác nhận và ghi lại.

**Không tính lại sau khi sửa tập test:** Bổ sung một dòng có thể tạo cặp mới nhưng cũng có thể để lộ gap khác. Hãy chạy lại kiểm chứng toàn bộ.

**Bỏ qua dữ liệu thực thi:** Bảng ghi Browser=Chrome nhưng fixture thực tế dùng Firefox thì không thể tính là đã kiểm tra tổ hợp Chrome. Hãy xác minh ánh xạ tham số sang dữ liệu.

**Đồng nhất pairwise với bao phủ mọi lỗi tương tác:** Lỗi ba chiều hoặc lỗi giá trị biên vẫn có thể bị bỏ sót. Hãy kết hợp kỹ thuật khác và tăng mức t-way khi rủi ro yêu cầu.

**Gộp bao phủ thiết kế, bao phủ thực thi và tỷ lệ Pass:** Ba chỉ số phản ánh các khía cạnh khác nhau. Hãy báo cáo riêng.

**Không lưu phiên bản mô hình:** Khi giá trị hoặc ràng buộc thay đổi, báo cáo cũ có thể không còn đúng. Hãy lưu mô hình và phiên bản tập test cùng kết quả kiểm chứng.

## Kết luận

Kiểm chứng tập test sinh ra cần dựa trên mô hình tham số, miền giá trị, ràng buộc và mức bao phủ đã được chốt. Người kiểm thử phải tính các tổ hợp khả thi, trích xuất tổ hợp thực tế từ từng test case, đối chiếu để tìm gap, xác minh dữ liệu có thể thực thi và tính lại sau mọi thay đổi. Pairwise hoặc t-way chỉ có ý nghĩa khi có bằng chứng rằng các tổ hợp tương ứng đã xuất hiện trong tập test hợp lệ. Khi báo cáo tách biệt bao phủ thiết kế, bao phủ thực thi và tỷ lệ Pass, nhóm có thể đánh giá đúng mức độ kiểm tra và biết chính xác phần nào còn thiếu.
