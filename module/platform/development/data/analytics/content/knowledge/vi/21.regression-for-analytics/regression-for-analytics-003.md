# Biến phân loại, nhóm tham chiếu và dummy variable

Trong **DATA_ANALYTICS**, hồi quy thường được dùng để trả lời những câu hỏi kinh doanh như: “Các kênh thu hút người đăng tin có liên quan thế nào đến thời gian kiểm duyệt tin?”, “Sau khi xét số tháng hoạt động, nhóm nào có kết quả khác nhóm mặc định?” hoặc “Một khác biệt giữa hai nhóm có còn xuất hiện khi kiểm soát biến nền?”. Nhiều thông tin quan trọng trong những câu hỏi này là **biến phân loại**: kênh thu hút, thị trường, loại bất động sản, nhóm thuê, thiết bị, phương thức thanh toán.

Hồi quy tuyến tính không thể mặc nhiên coi các nhãn `organic`, `paid` và `referral` là những con số có khoảng cách định lượng. Ta cần **mã hóa biến phân loại** bằng các cột chỉ báo (*dummy variables*), chọn **nhóm tham chiếu** và hiểu chính xác hệ số được so **với nhóm nào, tại giá trị nào của các biến khác**. Một thay đổi nhỏ ở cách mã hóa có thể làm tên và dấu các hệ số đổi, nhưng không nhất thiết làm kết quả mô hình hay dự đoán thay đổi.

Bài thuộc chương **Hồi quy cho phân tích**, tập trung vào **biến phân loại, nhóm tham chiếu và dummy variable** từ định nghĩa đến ứng dụng bằng Python/pandas, R và truy vấn SQL chuẩn bị dữ liệu. Ví dụ là **một nền tảng cho thuê giả định** có 12 tin được kiểm duyệt; toàn bộ mã tin và thời gian đều là **dữ liệu học tập tổng hợp**, không phải kết quả thực tế của doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **biến phân loại danh nghĩa (nominal)**, **có thứ bậc (ordinal)**, **nhị phân (binary)** và phân biệt chúng với biến định lượng.
2. Tạo **`K-1` dummy** cho một biến có `K` nhóm khi mô hình có intercept, hiểu **dummy variable trap** và vấn đề không xác định duy nhất hệ số.
3. Viết phương trình hồi quy với một nhóm tham chiếu rõ ràng và giải thích **intercept, hệ số nhóm, hệ số biến liên tục** đúng đơn vị.
4. Đổi nhóm tham chiếu mà vẫn giữ nguyên **giá trị dự đoán**, phần dư và chất lượng khớp của cùng một mô hình đầy đủ.
5. Phân biệt **trung bình thô theo nhóm** với **khác biệt có điều kiện sau điều chỉnh** khi phân bố biến nền khác nhau.
6. Giải thích **tương tác biến phân loại × biến liên tục**, và biết tại sao hệ số nhóm khi có tương tác chỉ là chênh lệch tại **mốc 0/điểm đã căn giữa**.
7. Xử lý giá trị thiếu, nhóm hiếm, nhóm chưa từng thấy khi dự đoán, khác biệt tên nhãn và nguy cơ rò rỉ dữ liệu lúc mã hóa.
8. Thực hiện ví dụ hồi quy bằng **pandas + statsmodels** và **R `lm()`**, kiểm tra hệ số bằng số liệu tay và không diễn giải quan hệ như tác động nhân quả khi chưa đủ thiết kế.
9. Trình bày kết quả hồi quy cho người ra quyết định bằng **hiệu số, đơn vị, nhóm tham chiếu, phạm vi mẫu, bất định và giới hạn**.

## 2. Chốt câu hỏi kinh doanh, đơn vị quan sát và các biến

Giả sử bộ phận phân tích muốn tìm hiểu:

> “Trong 12 tin cho thuê có lượt kiểm duyệt đầu tiên đã hoàn tất, thời gian kiểm duyệt có khác nhau giữa ba kênh thu hút người đăng (`organic`, `paid`, `referral`) sau khi xét **số tháng người đăng đã hoạt động** hay không?”

**Hợp đồng biến và phạm vi minh họa:**

| Thành phần | Quy định |
| --- | --- |
| **Grain** | **Một tin cho thuê**, một lượt kiểm duyệt đầu tiên đã hoàn tất; `listing_id` duy nhất |
| **Biến kết quả `Y`** | `review_minutes` — số phút từ lúc bắt đầu đến khi hoàn tất lượt kiểm duyệt đầu tiên |
| **Biến phân loại `X`** | `channel` — nguồn thu hút người đăng theo nhãn đã chốt: `organic`, `paid`, `referral` |
| **Biến định lượng điều chỉnh** | `seller_tenure_months` — số tháng người đăng hoạt động **tại lúc bắt đầu kiểm duyệt** |
| **Nhóm tham chiếu** | `organic` |
| **Đơn vị hệ số** | Chênh lệch **phút** thời gian kiểm duyệt; với tenure là **phút trên mỗi tháng** |
| **Mục tiêu phân tích** | **Mô tả mối liên hệ có điều kiện**, không kết luận kênh thu hút tự gây ra thời gian duyệt |
| **Ràng buộc chất lượng** | `listing_id` không trùng, thời gian không âm, nhãn kênh đúng tập cho phép, tenure không âm, dữ liệu đầy đủ |

Mẫu minh họa chỉ gồm các lượt kiểm duyệt **đã hoàn tất**. Kết luận không tự đại diện cho các lượt **đang chờ**, **bị hủy** hoặc chưa được ghi nhận. Nếu muốn đánh giá toàn bộ quy trình, phải xét cả khả năng chưa hoàn tất và thời gian bị kiểm duyệt (*right censoring*) bằng thiết kế/ mô hình phù hợp.

### 2.1. Vì sao phải xác định grain trước khi tạo dummy?

Một tin có thể có nhiều lần sửa, nhiều sự kiện trạng thái và nhiều bước kiểm duyệt. Nếu nối bảng tin với bảng log rồi tạo dummy trên **mọi dòng sự kiện**, tin có 10 sự kiện sẽ xuất hiện 10 lần, trong khi tin có 1 sự kiện xuất hiện 1 lần. Khi đó hệ số hồi quy bị ảnh hưởng bởi **số sự kiện mỗi tin**, không còn trả lời câu hỏi về **thời gian mỗi tin**.

Trước khi mã hóa, cần đưa dữ liệu về một dòng mỗi `listing_id` cho **lượt kiểm duyệt đầu tiên đã hoàn tất**, xác nhận mốc thời gian, trạng thái và quy tắc chọn bản ghi. Nếu cùng người đăng có nhiều tin, các tin có thể **tương quan**; điều này cần được xử lý khi suy luận thống kê thực tế, dù bảng đồ chơi bên dưới chưa mô phỏng cấu trúc đó.

## 3. Dữ liệu 12 tin để tính tay và kiểm tra bằng mã

Mỗi kênh có bốn tin. `seller_tenure_months` lần lượt bằng 0, 2, 4 và 6 trong mỗi kênh để minh họa sự khác biệt nhóm khi các mức tenure được quan sát **cân đối**.

| listing_id | channel | seller_tenure_months | review_minutes |
| --- | --- | ---: | ---: |
| L01 | organic | 0 | 22 |
| L02 | organic | 2 | 19 |
| L03 | organic | 4 | 20 |
| L04 | organic | 6 | 25 |
| L05 | paid | 0 | 30 |
| L06 | paid | 2 | 27 |
| L07 | paid | 4 | 28 |
| L08 | paid | 6 | 33 |
| L09 | referral | 0 | 16 |
| L10 | referral | 2 | 13 |
| L11 | referral | 4 | 14 |
| L12 | referral | 6 | 19 |

Đối soát dữ liệu:

- **12 tin**, 12 `listing_id` duy nhất.
- **4 tin/kênh**, ba nhãn hợp lệ, không thiếu cột nào.
- Mỗi kênh có tenure **0, 2, 4, 6 tháng**; trung bình tenure từng kênh là **3 tháng**.
- Tổng `review_minutes` theo kênh: **86** (organic), **118** (paid), **62** (referral) phút.
- Trung bình thời gian theo kênh: **21,5**, **29,5**, **15,5** phút.
- Tổng toàn bộ thời gian: **266 phút**; trung bình toàn bộ **266/12 ≈ 22,17 phút/tin**.

Để số học dễ đối chiếu, bộ số liệu được **chủ động tạo theo một mô hình tuyến tính cộng với phần dư cân bằng**. Vì vậy các hệ số OLS ở phần sau có thể kiểm tra chính xác; **đây không phải bằng chứng một quan hệ như vậy tồn tại trong thực tế**.

## 4. Biến phân loại là gì?

**Biến phân loại (categorical variable)** biểu diễn việc một quan sát thuộc **loại/nhóm nào**, khác với việc đo lượng bằng một con số liên tục.

| Loại biến | Ví dụ trong nền tảng cho thuê | Ý nghĩa | Cách mã hóa cần cân nhắc |
| --- | --- | --- | --- |
| **Danh nghĩa (nominal)** | `channel`: organic, paid, referral | Các nhóm không có thứ bậc tự nhiên | Dummy/one-hot hoặc contrast |
| **Nhị phân (binary)** | `is_verified`: chưa/có | Hai trạng thái | Một dummy nếu mô hình có intercept |
| **Có thứ bậc (ordinal)** | Chất lượng tin: thấp, vừa, cao | Có thứ tự, khoảng cách chưa chắc bằng nhau | Dummy nếu không muốn giả định khoảng cách; mã số có điều kiện |
| **Định lượng** | `seller_tenure_months`: 0, 2, 4, 6 | Có đơn vị tháng và phép cộng có nghĩa | Thường giữ dạng số nếu quan hệ tuyến tính phù hợp |
| **Mã định danh** | `listing_id` hoặc `seller_id` | Nhận diện một thực thể | Không tự coi là biến định lượng; tránh tạo dummy cho ID tùy tiện |

### 4.1. Vì sao không dùng mã 1, 2, 3 cho ba kênh?

Nếu mã hóa `organic=1`, `paid=2`, `referral=3` rồi đưa vào hồi quy như một biến số, mô hình:

\[
E(Y\mid \text{channel\_code})=\beta_0+\beta_1\text{channel\_code}
\]

ngầm áp đặt khoảng khác biệt **organic→paid** bằng khoảng **paid→referral** và một trật tự tăng tuyến tính. Ba kênh danh nghĩa không có lý do nghiệp vụ để đáp ứng giả định này.

Mã số 1/2/3 có thể dùng **làm ID nhóm** trong bảng dữ liệu, nhưng **không được mặc nhiên giải thích như mức số học**. Với biến danh nghĩa, tạo dummy giúp mô hình có thể ước lượng khác biệt giữa các nhóm mà không áp đặt quan hệ tuyến tính giả.

### 4.2. Biến thứ bậc không nhất thiết phải là một số

Với mức chất lượng `low`, `medium`, `high`, nếu gán 1/2/3 rồi dùng một hệ số, ta giả định khoảng tác động giữa các bậc bằng nhau. Nếu mục tiêu chỉ là cho mỗi nhóm có giá trị trung bình khác nhau, dùng dummy có thể an toàn hơn. Chỉ dùng mã thứ bậc như một biến số khi giả định về thứ tự và khoảng cách/quan hệ đơn điệu có cơ sở, và nên kiểm tra độ nhạy.

## 5. Dummy variable: biến chỉ báo nhận 0 hoặc 1

Với `channel` có ba nhóm, chọn **organic làm nhóm tham chiếu**, tạo:

\[
D_{\mathrm{paid},i}=
\begin{cases}
1,&\text{nếu tin }i\text{ có channel=paid},\\
0,&\text{ngược lại;}
\end{cases}
\]

\[
D_{\mathrm{referral},i}=
\begin{cases}
1,&\text{nếu tin }i\text{ có channel=referral},\\
0,&\text{ngược lại.}
\end{cases}
\]

Bảng mã hóa:

| channel | `D_paid` | `D_referral` | Vai trò |
| --- | ---: | ---: | --- |
| **organic** | **0** | **0** | **Nhóm tham chiếu** |
| **paid** | **1** | **0** | So với organic |
| **referral** | **0** | **1** | So với organic |

**Nhóm tham chiếu không “biến mất khỏi mô hình”.** Các quan sát organic vẫn được dùng để ước lượng hệ số. Chúng chỉ được biểu diễn bằng **hai dummy cùng bằng 0** và đóng vai trò mốc để diễn giải chênh lệch.

### 5.1. Quy tắc `K-1` với intercept

Nếu một biến danh nghĩa có **`K` nhóm** và mô hình có **intercept**, cách mã hóa treatment/dummy coding thường dùng **`K-1` cột chỉ báo**. Với ba kênh, dùng **hai** dummy. Với hai nhóm, dùng **một** dummy.

Lý do đại số: nếu thêm đủ ba cột one-hot `D_organic`, `D_paid`, `D_referral` cùng với intercept thì tại mọi dòng:

\[
1=D_{\mathrm{organic}}+D_{\mathrm{paid}}+D_{\mathrm{referral}}.
\]

Cột intercept bằng **tổng ba cột one-hot**, nên ma trận thiết kế có **phụ thuộc tuyến tính hoàn hảo**. Mô hình không có một bộ hệ số duy nhất nếu không bổ sung ràng buộc hoặc bỏ bớt một cột.

Đây là **dummy variable trap** trong mô hình có intercept. Một phần mềm có thể tự bỏ cột hoặc dùng giả nghịch đảo (*pseudoinverse*) để tìm một nghiệm, nhưng **không nên dựa vào nghiệm tùy ý mà không hiểu cách tham số hóa**.

**Ngoại lệ có chủ đích:** mô hình **không có intercept** có thể dùng **đủ `K` dummy** để mỗi hệ số là mức của từng nhóm tại giá trị biến số bằng 0. Đó là một tham số hóa khác, không phải bằng chứng “K−1 luôn là luật tuyệt đối”.

## 6. Phương trình hồi quy và ý nghĩa của nhóm tham chiếu

Đặt `Y_i` là `review_minutes`, `x_i` là `seller_tenure_months`. Mô hình tuyến tính cộng:

\[
Y_i=\beta_0+
\beta_{\mathrm{paid}}D_{\mathrm{paid},i}+
\beta_{\mathrm{referral}}D_{\mathrm{referral},i}+
\beta_xx_i+\varepsilon_i.
\]

Với dữ liệu giả định ở mục 3, OLS cho các hệ số **đúng tới sai số làm tròn số thực**:

| Thành phần | Hệ số ước lượng | Đơn vị | Đọc đúng |
| --- | ---: | --- | --- |
| Intercept `\hat\beta_0` | **20,0** | Phút | Thời gian dự đoán của **organic** khi tenure = **0 tháng** |
| `\hat\beta_paid` | **+8,0** | Phút | Paid dự đoán lâu hơn **organic 8 phút**, với cùng tenure |
| `\hat\beta_referral` | **−6,0** | Phút | Referral dự đoán nhanh hơn **organic 6 phút**, với cùng tenure |
| `\hat\beta_x` | **+0,5** | Phút / tháng | Tăng một tháng tenure gắn với tăng **0,5 phút** thời gian dự đoán, giữ channel không đổi |

Phương trình cụ thể:

\[
\boxed{
\widehat Y_i
=20+8D_{\mathrm{paid},i}
-6D_{\mathrm{referral},i}
+0{,}5x_i.
}
\]

Ta không cần tạo dummy cho organic: organic được nhận diện bằng **`D_paid=D_referral=0`**.

### 6.1. Ba công thức dự đoán theo nhóm

- **Organic:** `\hat Y=20+0,5x`.
- **Paid:** `\hat Y=20+8+0,5x=28+0,5x`.
- **Referral:** `\hat Y=20-6+0,5x=14+0,5x`.

Với tenure **4 tháng**:

| Nhóm | Phép tính | Thời gian dự đoán |
| --- | --- | ---: |
| Organic | `20+0,5×4` | **22 phút** |
| Paid | `28+0,5×4` | **30 phút** |
| Referral | `14+0,5×4` | **16 phút** |

**Đây là giá trị mô hình dự đoán**, không phải thời gian quan sát chắc chắn của một tin cụ thể. Ví dụ L03 organic tại tenure 4 có `review_minutes=20`, còn dự đoán bằng **22**; phần dư là **−2 phút**.

### 6.2. Intercept có phải “trung bình toàn bộ” không?

**Không.** Intercept **20 phút** là giá trị dự đoán **organic** khi tenure bằng **0 tháng**. Nó **không** phải trung bình toàn bộ 12 tin (**22,17 phút**), cũng không phải trung bình raw của organic (**21,5 phút**).

Ở đây tenure bằng 0 **có xuất hiện trong dữ liệu**, nên mốc dự đoán có cơ sở quan sát. Nếu một biến tuổi người bán chỉ nằm trong 36–120 tháng nhưng bạn yêu cầu dự đoán tại **0 tháng**, intercept sẽ là **ngoại suy**, có thể ít ý nghĩa nghiệp vụ; khi đó nên cân giữa biến liên tục quanh một mốc có ý nghĩa.

## 7. Kiểm tra hệ số bằng tay, không chỉ tin vào phần mềm

Dữ liệu được tạo với phần dự đoán nền cộng phần dư theo mẫu:

| Tenure (tháng) | Phần dư ở organic | Phần dư ở paid | Phần dư ở referral |
| ---: | ---: | ---: | ---: |
| 0 | **+2** | **+2** | **+2** |
| 2 | **−2** | **−2** | **−2** |
| 4 | **−2** | **−2** | **−2** |
| 6 | **+2** | **+2** | **+2** |

Với từng nhóm:

\[
\sum_i\varepsilon_i=2-2-2+2=0.
\]

Đồng thời:

\[
\sum_i x_i\varepsilon_i
=0\times2+2\times(-2)+4\times(-2)+6\times2
=0.
\]

Vì các phần dư **vuông góc với intercept, các dummy và biến tenure**, hệ số trong mục 6 chính là nghiệm **OLS** cho dữ liệu cụ thể này (ma trận thiết kế đủ hạng).

Có thể kiểm tra theo trung bình nhóm. Trong cả ba kênh, tenure trung bình bằng **3 tháng**. Hệ số tenure **0,5 phút/tháng**, nên:

| Nhóm | Trung bình quan sát | Trừ phần tenure ở 3 tháng (`0,5×3=1,5`) | Intercept riêng của nhóm tại 0 tháng |
| --- | ---: | ---: | ---: |
| Organic | 21,5 | `21,5−1,5` | **20** |
| Paid | 29,5 | `29,5−1,5` | **28** |
| Referral | 15,5 | `15,5−1,5` | **14** |

Chênh lệch của từng intercept nhóm so với organic là **+8** và **−6** phút. **Không được khái quát rằng mọi dữ liệu có cùng trung bình raw và hệ số điều chỉnh**: ở đây phân bố tenure giữa các kênh được cố ý làm cân đối.

## 8. Đổi nhóm tham chiếu: hệ số thay đổi nhưng dự đoán giữ nguyên

Thay vì `organic`, thử chọn **paid** làm nhóm tham chiếu. Tạo:

\[
D_{\mathrm{organic}}=1[\text{channel=organic}],
\qquad
D_{\mathrm{referral}}=1[\text{channel=referral}].
\]

Mô hình tương đương:

\[
\boxed{
\widehat Y=28-8D_{\mathrm{organic}}
-14D_{\mathrm{referral}}+0{,}5x.
}
\]

| Khi đổi reference | Hệ số | Đọc đúng |
| --- | ---: | --- |
| Intercept khi ref = paid | **28** phút | Paid tại tenure 0 |
| Organic vs paid | **−8** phút | Organic nhanh hơn paid 8 phút tại cùng tenure |
| Referral vs paid | **−14** phút | Referral nhanh hơn paid 14 phút tại cùng tenure |
| Tenure | **+0,5** phút/tháng | Hệ số tenure giữ nguyên trong mô hình cộng này |

Điểm cần ghi nhớ: **khác biệt organic − paid = −8**, trong khi **paid − organic = +8**. Đây là **cùng một so sánh, đổi hướng lấy hiệu**, không phải dữ liệu “đảo kết quả”.

### 8.1. Kiểm tra dự đoán tại tenure 4

| Nhóm | Ref organic | Ref paid | Kết quả |
| --- | --- | --- | ---: |
| Organic | `20+0,5×4` | `28−8+0,5×4` | **22 phút** |
| Paid | `20+8+0,5×4` | `28+0,5×4` | **30 phút** |
| Referral | `20−6+0,5×4` | `28−14+0,5×4` | **16 phút** |

Khi hai bộ dummy biểu diễn **cùng không gian mô hình** và OLS được ước lượng đầy đủ, đổi reference **không làm đổi fitted values, residuals, SSE hoặc R²**. Các kiểm định của **từng hệ số theo mốc 0** có thể đổi ý nghĩa vì bây giờ chúng so những cặp nhóm khác nhau. Ngược lại, kiểm định **đồng thời cả biến channel** không phụ thuộc vào việc tên nhóm nào làm reference trong cùng mô hình.

**Lưu ý về mô hình có regularization:** nếu có penalty phụ thuộc cách tham số hóa, đổi dummy/reference không nhất thiết giữ nguyên nghiệm của quá trình tối ưu. Phát biểu “dự đoán giữ nguyên” ở đây dành cho **OLS không ràng buộc, cùng dữ liệu và không gian cột tương đương**, không phải mọi bộ ước lượng.

## 9. Chọn nhóm tham chiếu như thế nào?

Chọn reference không phải cách “làm p-value tốt hơn”. Một số nguyên tắc:

1. **Nhóm mặc định trong quy trình:** ví dụ `organic` nếu muốn biết paid/referral khác kênh tự nhiên thế nào.
2. **Nhóm đối chứng kinh doanh:** một quy trình chuẩn, gói dịch vụ cũ hoặc thị trường trọng tâm.
3. **Nhóm có ý nghĩa cho diễn giải:** nhóm phổ biến và có dữ liệu đủ để các so sánh có bất định hợp lý.
4. **Nhất quán giữa báo cáo:** nếu dashboard thay reference giữa các tháng, dấu của hệ số có thể đổi khiến người đọc nhầm biến động.
5. **Không dựa outcome để chọn reference hậu nghiệm:** nếu thử nhiều reference và chỉ báo hệ số có dấu/ý nghĩa thống kê thuận mong muốn, sẽ tạo báo cáo chọn lọc.

Không có nhóm nào “đúng về mặt toán học” cho mọi bài toán. **Câu hỏi kinh doanh** quyết định nhóm so sánh hữu ích nhất; chất lượng suy luận còn phụ thuộc thiết kế, phân bố dữ liệu và mô hình.

### 9.1. Reference phải có quan sát hợp lệ

Nếu ref là một nhóm **không xuất hiện** trong dữ liệu huấn luyện, mô hình không thể ước lượng giá trị nền từ nhóm ấy theo cách thông thường. Nếu nhóm ref chỉ có **một vài quan sát**, hiệu ứng so với ref có thể rất bất định. Không nên chọn ref “vì tên đẹp” mà bỏ qua sự hỗ trợ của dữ liệu.

### 9.2. Căn giữa biến số để intercept có ý nghĩa

Giả sử muốn giải thích nhóm tại tenure **3 tháng** thay vì 0. Đặt:

\[
x_c=x-3.
\]

Khi ref organic, phương trình là:

\[
\widehat Y=21{,}5+8D_{\mathrm{paid}}
-6D_{\mathrm{referral}}+0{,}5x_c.
\]

Intercept **21,5 phút** giờ là mức organic tại **3 tháng**. Các khác biệt nhóm **+8** và **−6** không đổi trong **mô hình không tương tác**; hệ số tenure vẫn là +0,5. Căn giữa chỉ là thay mốc giải thích, không có tác dụng tự động loại confounding hay cải thiện tính nhân quả.

## 10. Dummy variable trap và tính xác định của hệ số

### 10.1. Ma trận thiết kế đúng và sai

Với intercept và organic làm ref, một vài dòng thiết kế đúng:

| Intercept | `D_paid` | `D_referral` | seller_tenure_months | Lý do |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 0 | 0 | Organic, tenure 0 |
| 1 | 1 | 0 | 2 | Paid, tenure 2 |
| 1 | 0 | 1 | 4 | Referral, tenure 4 |

Nếu thêm `D_organic`:

| Intercept | `D_organic` | `D_paid` | `D_referral` |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 0 | 0 | 1 |

Mọi dòng đều thỏa `1=D_organic+D_paid+D_referral`, nên **ma trận không đầy đủ hạng cột**. Một hệ số có thể thay đổi cùng các hệ số khác mà vẫn cho một dự đoán giống nhau; hệ số không được xác định duy nhất.

### 10.2. Dummy trap khác với tương quan cao nhưng chưa hoàn hảo

- **Đồng tuyến tính hoàn hảo:** có cột là tổ hợp tuyến tính chính xác của cột khác; OLS không xác định duy nhất mọi hệ số trong tham số hóa ấy.
- **Đồng tuyến tính gần cao:** các cột không hoàn toàn phụ thuộc nhưng rất gần; hệ số có thể bất ổn và sai số chuẩn lớn.
- **Không có chồng lấn dữ liệu (*lack of overlap*):** ví dụ nhóm paid chỉ có tenure 12–24 tháng, organic chỉ 0–6 tháng; khác biệt cùng tenure có thể cần ngoại suy, dù mô hình vẫn tính ra hệ số.

Một tình huống khác gây phụ thuộc tuyến tính là đưa **cả dummy thị trường** và **dummy đơn vị địa lý giống hệt phân chia thị trường** vào mô hình. Vấn đề không chỉ là số cột dummy của một biến mà là **hạng của toàn ma trận**.

### 10.3. Giải pháp thiết kế

- Với intercept: chọn **một reference/biến phân loại**, tạo `K−1` dummy cho từng biến.
- Hoặc dùng coding có ràng buộc khác như **sum-to-zero/effect coding** và diễn giải theo quy tắc ấy.
- Hoặc bỏ intercept khi cần tham số hóa từng nhóm riêng biệt, nhưng phải hiểu ý nghĩa và kiểm tra hạng.
- Kiểm tra cột hằng, nhóm trống, nhãn trùng nghĩa và tương tác không có dữ liệu hỗ trợ.

Không “sửa” đồng tuyến tính bằng cách xóa ngẫu nhiên một biến quan trọng sau khi nhìn p-value; cần lý do mô hình hóa và diễn giải lại estimand.

## 11. One-hot, treatment coding và effect coding

### 11.1. One-hot encoding

**One-hot** thường tạo **một cột cho mỗi nhóm**:

| channel | organic | paid | referral |
| --- | ---: | ---: | ---: |
| organic | 1 | 0 | 0 |
| paid | 0 | 1 | 0 |
| referral | 0 | 0 | 1 |

Đây là **biểu diễn dữ liệu**. Đưa cả ba cột vào mô hình OLS có intercept sẽ tạo phụ thuộc tuyến tính; khi đó cần **bỏ một cột** hoặc một tham số hóa có ràng buộc phù hợp.

### 11.2. Treatment/dummy coding

**Treatment coding** bỏ cột ref (`organic`), dùng intercept là mức organic tại tenure 0 và hệ số các nhóm là **chênh lệch với organic**. Đây là cách bài chọn để giải thích hồi quy.

### 11.3. Effect/sum coding

**Sum coding** biểu diễn các mức theo **độ lệch có tổng bằng 0** của hệ số nhóm dưới ràng buộc. Với mô hình cộng và ba nhóm có intercept tại tenure 0 là **20, 28, 14 phút**, trung bình không trọng số của ba intercept nhóm là:

\[
\frac{20+28+14}{3}=\frac{62}{3}\approx20{,}67\ \text{phút}.
\]

Trong một cách sum coding cân bằng cho ba nhóm, intercept bằng khoảng **20,67** và độ lệch của organic, paid, referral tại tenure 0 lần lượt là **−0,67; +7,33; −6,67 phút** (tổng xấp xỉ 0).

**Không đọc hệ số effect coding như “paid so với organic”.** Chúng dùng **mốc tham chiếu khác**. Trong dữ liệu không cân bằng, cần phân biệt **trung bình không trọng số của các mức nhóm** với **trung bình có trọng số theo số quan sát**; chúng có thể không bằng nhau.

Các contrast khác như Helmert có mục đích so sánh riêng. **Luôn đọc công thức/cách contrast của phần mềm** trước khi giải thích bảng hệ số.

## 12. Trung bình thô theo nhóm và hệ số hồi quy đã điều chỉnh

Trong dữ liệu mục 3, mọi kênh có cùng phân bố tenure 0, 2, 4, 6. Vì thế:

\[
\bar Y_{\mathrm{paid}}-\bar Y_{\mathrm{organic}}
=29{,}5-21{,}5
=8\ \text{phút},
\]

trùng với `\hat\beta_paid=8` phút. Referral so organic có `15,5-21,5=-6` phút, cũng trùng hệ số.

**Đây là tính chất của ví dụ cân đối, không phải quy tắc chung.**

### 12.1. Khi phân bố biến nền giữa các kênh khác nhau

Giả sử trong dữ liệu khác:

- Người đăng từ organic chủ yếu đã hoạt động **6 tháng**.
- Người đăng từ paid chủ yếu mới hoạt động **0 tháng**.
- Thời gian kiểm duyệt có liên quan tới tenure.

Khi đó **trung bình raw paid − organic** trộn hai thành phần: khác biệt giữa kênh và khác biệt về tenure. Hệ số hồi quy của channel trong mô hình có tenure tìm **chênh lệch dự đoán giữa các nhóm tại cùng tenure**, dưới giả định chức năng tuyến tính đã đặt.

Điều chỉnh có thể có ý nghĩa **mô tả có điều kiện** nhưng không bảo đảm **loại hết nhiễu nhân quả**. Các yếu tố không đo như chất lượng giấy tờ, chính sách vùng, kinh nghiệm người đăng hoặc nguồn xử lý tin vẫn có thể ảnh hưởng đồng thời channel và thời gian.

### 12.2. Khi các nhóm không có vùng tenure trùng nhau

Nếu organic chỉ có tenure 0–2, paid chỉ có tenure 18–24, mô hình vẫn có thể in ra “paid cao hơn organic 8 phút tại tenure 4”. Nhưng dữ liệu **không có paid ở tenure 4**; so sánh ấy phụ thuộc mạnh vào **ngoại suy** của giả định tuyến tính. Nên:

1. Xem phân phối/các mốc tenure theo channel.
2. Giới hạn diễn giải trong vùng **chồng lấn** khi có thể.
3. Xem xét tương tác, hàm phi tuyến hoặc thiết kế so sánh khác nếu có cơ sở.
4. Ghi rõ nơi thiếu dữ liệu, tránh nói “đã kiểm soát tenure nên hai kênh so được” một cách tuyệt đối.

## 13. Tương tác giữa dummy và biến liên tục

Mô hình cộng trong mục 6 giả định độ dốc theo tenure **bằng nhau ở cả ba kênh**: +0,5 phút/tháng. Nếu mối liên hệ giữa tenure và thời gian duyệt **khác nhau theo kênh**, có thể thêm **tương tác**:

\[
\begin{aligned}
Y_i={}&\beta_0
+\beta_{\mathrm{paid}}D_{\mathrm{paid},i}
+\beta_{\mathrm{referral}}D_{\mathrm{referral},i}
+\beta_xx_i\\
&+\gamma_{\mathrm{paid}}D_{\mathrm{paid},i}x_i
+\gamma_{\mathrm{referral}}D_{\mathrm{referral},i}x_i
+\varepsilon_i.
\end{aligned}
\]

**Diễn giải đúng khi có tương tác:**

- `\beta_paid` là chênh **paid − organic tại tenure = 0**, không phải chênh hằng số cho mọi tenure.
- `\beta_referral` là chênh **referral − organic tại tenure = 0**.
- `\beta_x` là độ dốc tenure của **organic**.
- Độ dốc tenure ở **paid** là `\beta_x+\gamma_paid`.
- Độ dốc tenure ở **referral** là `\beta_x+\gamma_referral`.
- Chênh paid − organic tại tenure `x` là `\beta_paid+\gamma_paid x`.

### 13.1. Một ví dụ giả định riêng về tương tác

Giả sử **một mô hình khác**, không phải hệ số ước lượng từ 12 tin mục 3, có:

\[
\widehat Y
=20+8D_{\mathrm{paid}}
-6D_{\mathrm{referral}}
+0{,}5x
+0{,}3D_{\mathrm{paid}}x
-0{,}2D_{\mathrm{referral}}x.
\]

Tại `x=4`:

| channel | Công thức | Dự đoán |
| --- | --- | ---: |
| Organic | `20+0,5×4` | **22,0 phút** |
| Paid | `20+8+(0,5+0,3)×4` | **31,2 phút** |
| Referral | `20−6+(0,5−0,2)×4` | **15,2 phút** |

Chênh paid − organic tại 4 tháng là **9,2 phút**, **không** còn bằng hệ số paid **8** ở tenure 0. Nếu căn giữa tenure tại **3 tháng**, hệ số main effect của paid trong mô hình tương tác sẽ là chênh tại **3 tháng**, không còn tại 0.

**Không nên tự thêm rất nhiều tương tác vào mẫu 12 tin rồi diễn giải p-value như khám phá chắc chắn.** Tương tác làm tăng số tham số, cần kích thước mẫu và vùng dữ liệu đủ cho mỗi tổ hợp; nếu thử nhiều nhóm/tương tác sau khi xem dữ liệu còn cần quản lý nhiều phép thử.

## 14. Kiểm định “toàn bộ biến channel có liên quan không?”

Trong treatment coding với ba nhóm, ta có hai hệ số `\beta_paid` và `\beta_referral`. Một kiểm định riêng:

\[
H_0:\ \beta_{\mathrm{paid}}=0
\]

chỉ hỏi **paid có khác organic** theo mô hình không. Còn kiểm định:

\[
H_0:\ \beta_{\mathrm{referral}}=0
\]

chỉ hỏi **referral có khác organic**.

Nếu câu hỏi là **“Có bất kỳ khác biệt nào theo channel sau khi xét tenure?”**, phải dùng **kiểm định chung**:

\[
H_0:\ \beta_{\mathrm{paid}}=\beta_{\mathrm{referral}}=0
\]

trong mô hình cộng với organic làm ref. Có thể thực hiện bằng **partial F-test** so sánh mô hình có channel và mô hình chỉ có tenure (dưới điều kiện suy luận của OLS), hoặc **Wald test** phù hợp.

### 14.1. Khi đổi reference, kiểm định chung có đổi không?

Trong cùng không gian mô hình đầy đủ, thay ref không đổi câu hỏi “hai hệ số của tất cả mức channel đồng thời bằng 0” — tức **không có khác biệt giữa ba giá trị dự đoán nhóm**. Kiểm định chung theo cùng phương pháp vẫn trả cùng kết luận vì mô hình fit không đổi.

Tuy nhiên, **p-value của từng hệ số** có thể thay đổi bởi nó so **cặp nhóm khác nhau**. Vì thế không đúng khi chọn ref sao cho có ít nhất một p-value nhỏ rồi nói “channel đã được chứng minh” nếu thiếu kế hoạch kiểm định chung.

### 14.2. P-value khác effect size

Với 12 tin dữ liệu dựng sẵn, không nên rút ra kết luận thực tế về độ tin cậy nhân quả hoặc quy luật vận hành. Dù mô hình hiển thị p-value nhỏ do các khoảng cách được tạo có chủ đích, mẫu này **không phải mẫu được chọn ngẫu nhiên của toàn hệ thống**, và điều kiện độc lập, ngoại suy, độ ổn định cần đánh giá với dữ liệu thật.

## 15. Xử lý giá trị thiếu, nhãn chưa biết và nhóm hiếm

### 15.1. Giá trị `NULL/NA` không mặc nhiên là nhóm tham chiếu

Nếu `channel` bị thiếu, một số cách `get_dummies(..., drop_first=True)` có thể tạo các cột dummy **toàn bằng 0**, trông giống **organic**. Khi đó hệ thống âm thầm xếp người không biết channel vào reference và làm sai ý nghĩa hệ số.

**Quy tắc an toàn:** kiểm tra `channel.isna()` **trước mã hóa**. Nếu muốn giữ missing như một nhóm riêng, chỉ tạo mức `unknown` khi nó thực sự có nghĩa nghiệp vụ, đủ quan sát và được định nghĩa trước. Mức **“không biết nguồn”** khác với mức **“organic”**.

### 15.2. Nhãn chưa từng thấy khi dự đoán

Nếu mô hình được huấn luyện với `organic/paid/referral` nhưng khi dự đoán có `affiliate`, encoder cần quy tắc:

- **Từ chối dự đoán/gắn cờ** để kiểm tra nếu category mới không được hỗ trợ.
- Ánh xạ có kiểm soát sang **other** khi category này đã được định nghĩa trong training và có cơ sở nghiệp vụ.
- Với một số encoder, `handle_unknown="ignore"` tạo mọi dummy bằng 0, làm nhóm chưa biết trông như **reference**. Đây là lựa chọn kỹ thuật có hậu quả diễn giải, phải được quyết định và giám sát.

Không tự mã hóa mọi nhãn lạ thành organic chỉ để pipeline không lỗi.

### 15.3. Nhóm hiếm và sai số chuẩn

Nếu kênh referral chỉ có một hoặc hai tin, hệ số referral có thể rất bất định; một dòng bất thường có thể kéo mạnh trung bình nhóm. Các lựa chọn:

1. Báo **n theo nhóm** và phạm vi dữ liệu.
2. Gộp nhóm hiếm theo **quy tắc nghiệp vụ được chốt trước** nếu các nhóm đủ tương đồng.
3. Sử dụng regularization, mô hình phân cấp hoặc partial pooling khi cần và có dữ liệu/phương pháp phù hợp.
4. Không tự coi nhóm `other` là nhóm đồng nhất về hành vi.

**Không mã hóa một ID gần như duy nhất cho mỗi tin thành hàng nghìn dummy** rồi tưởng rằng mô hình có “giải thích” tốt. Số mức lớn dễ gây mô hình quá khớp, không xác định khi nhóm không có dữ liệu, và khó dự đoán cho ID mới.

## 16. Mã hóa không được gây rò rỉ giữa huấn luyện và đánh giá

Trong mô hình dự đoán, bộ mức nhóm và các quy tắc gộp nhóm hiếm cần học/chốt **chỉ từ dữ liệu huấn luyện**, hoặc được xác định độc lập từ từ điển nghiệp vụ trước khi chia mẫu. Nếu xem toàn bộ train/test để quyết định mức hiếm, tham số tiền xử lý có thể vô tình dựa vào dữ liệu đánh giá (*leakage*).

### 16.1. Trình tự đúng

1. Chốt **mục tiêu, grain và thứ tự thời gian** của dữ liệu.
2. Chia **train/validation/test** theo mục tiêu triển khai, cân nhắc thời gian và nhóm người đăng để tránh cùng thực thể xuất hiện ở cả hai tập nếu gây rò rỉ.
3. Xác định cách xử lý `NULL` và category lạ; fit encoder **trên train** hoặc dùng từ điển chuẩn đã định trước.
4. Áp **cùng mapping, cùng reference và cùng thứ tự cột** trên validation/test và khi vận hành.
5. Kiểm tra tỷ lệ category chưa thấy, thay đổi mix nhóm (*category drift*) và chất lượng dự đoán theo nhóm.

### 16.2. Dùng `get_dummies()` riêng cho train/test có rủi ro gì?

Ví dụ nếu train có organic/paid/referral nhưng test chỉ có organic/paid, phép `get_dummies(test, drop_first=True)` có thể tạo **ít cột hơn** hoặc chọn một thứ tự/nhóm reference khác. Nếu sau đó nối cột theo vị trí thay vì theo **tên cột và schema huấn luyện**, mô hình nhận dữ liệu sai.

Giải pháp là lưu **danh sách category, reference, thứ tự cột**; dùng encoder được fit từ train, hoặc kiểm tra và `reindex(columns=train_design_columns, fill_value=0)` theo schema đã chốt **sau khi xử lý category lạ một cách tường minh**. Không để dữ liệu chưa từng thấy âm thầm trở thành reference chỉ vì tất cả dummy bằng 0.

## 17. Giả định hồi quy: dummy không tự làm OLS thành nhân quả

### 17.1. Các vấn đề thường cần kiểm tra

| Vấn đề | Điều cần xác minh | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Quan hệ tuyến tính của tenure** | Có phù hợp giả định +0,5 phút/tháng trên toàn vùng? | Hệ số có thể mô tả sai dạng quan hệ |
| **Tương tác nhóm × tenure** | Độ dốc có thay đổi theo channel? | Mô hình cộng có thể che khác biệt |
| **Sai số có phương sai không đổi** | Độ biến thiên review time giữa các kênh có khác? | SE OLS thường có thể không phù hợp; xét robust SE |
| **Phụ thuộc quan sát** | Một người đăng có nhiều tin? Cùng người kiểm duyệt? | SE có thể thấp giả nếu coi mọi tin độc lập |
| **Giá trị bất thường** | Một vài tin chậm vì sự cố thật hay lỗi timestamp? | Hệ số OLS có thể rất nhạy |
| **Confounding** | Có quality, market, loại tin, độ khó xác minh khác theo channel? | Hệ số channel chưa phải tác động nhân quả |
| **Overlap** | Cùng mức tenure có mặt ở các channel không? | Thiếu dữ liệu hỗ trợ so sánh có điều kiện |
| **Chọn mẫu** | Chỉ tin đã hoàn tất kiểm duyệt? | Không đại diện cho tin đang chờ/hủy |
| **Thiếu dữ liệu** | Missing có khác nhau theo channel/outcome? | Complete-case có thể thiên lệch |

**OLS với dummy cho phép khác nhau ở mức trung bình có điều kiện**, nhưng không tự bảo đảm sai số chuẩn, giả định phân phối, việc chọn mẫu hoặc cách so sánh là hợp lệ.

### 17.2. Robust standard errors

Nếu lo ngại phương sai sai số không đồng nhất, có thể tính **heteroskedasticity-robust SE** như HC3 cho hệ số OLS. Điều này thường **không làm đổi hệ số điểm OLS**, nhưng có thể đổi khoảng tin cậy và p-value. Nếu nhiều tin cùng `seller_id`, cần xem **cluster-robust SE theo seller** hoặc mô hình phân cấp; HC3 đơn thuần không chữa phụ thuộc cụm.

Với chỉ **12 quan sát**, các SE và kiểm định suy luận sẽ rất dễ bất ổn. Không dùng ví dụ này để kết luận một kênh thực sự hiệu quả hơn kênh khác.

### 17.3. Kết quả không phải lúc nào cũng phù hợp OLS

- **Thời gian xử lý dương và thường lệch phải:** OLS có thể dự đoán âm ngoài vùng quan sát; xem log thời gian, Gamma GLM hoặc mô hình sống sót khi có censoring.
- **Số yêu cầu liên hệ là số đếm:** cân nhắc Poisson/negative binomial và exposure/offset nếu phù hợp.
- **Có/không gửi liên hệ:** cân nhắc logistic/binomial GLM.
- **Tỷ lệ chuyển đổi:** cần chú ý mẫu số sự kiện và cách nhóm; không mặc nhiên hồi quy OLS trên các tỷ lệ gộp có `n` khác nhau.

**Dummy coding vẫn có thể dùng với các mô hình trên**, nhưng cách giải thích hệ số thay đổi theo **link function** và thang kết quả.

## 18. Hệ số biến phân loại trong logistic và Poisson không phải điểm phần trăm

### 18.1. Logistic regression

Với outcome nhị phân `Y\in\{0,1\}`, mô hình:

\[
\log\frac{p}{1-p}
=\beta_0+\beta_{\mathrm{paid}}D_{\mathrm{paid}}
+\beta_{\mathrm{referral}}D_{\mathrm{referral}}
+\beta_xx.
\]

`e^{\beta_{\mathrm{paid}}}` là **odds ratio** paid so với organic tại cùng tenure trong mô hình. Nếu hệ số paid bằng `0,4` thì odds ratio ≈`e^{0,4}=1,49`, **không** phải “tỷ lệ chuyển đổi tăng 49 điểm phần trăm”. Để báo hiệu số **xác suất** cần tính xác suất dự đoán cho từng nhóm ở cùng covariates hoặc marginal effects phù hợp.

### 18.2. Poisson với liên kết log

Với số đếm:

\[
\log E(Y\mid X)
=\beta_0+\beta_{\mathrm{paid}}D_{\mathrm{paid}}
+\beta_{\mathrm{referral}}D_{\mathrm{referral}}+\beta_xx,
\]

`e^{\beta_{\mathrm{paid}}}` là **tỷ số số đếm kỳ vọng** paid/organic khi các biến khác giữ nguyên và exposure đã được mô hình hóa phù hợp. Khi số lượt hiển thị mỗi tin khác nhau, một mô hình đếm có thể cần **offset `\log(\text{exposure})`**, thay vì chỉ so số liên hệ tổng.

Hệ số hồi quy phải luôn được diễn giải theo **biến kết quả, link, nhóm reference và các biến được giữ cố định**.

## 19. Python: OLS bằng pandas và statsmodels

Đoạn mã sau **tự chứa**, có thể chạy khi môi trường đã cài `pandas`, `NumPy`, `statsmodels` và `patsy`. Không đọc file, không gọi cơ sở dữ liệu. Bộ dữ liệu khớp bảng ở mục 3; code kiểm tra khóa, nhãn, số lượng và các hệ số kỳ vọng.

~~~python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from patsy.contrasts import Treatment

# 1. Mỗi dòng là một tin có lượt kiểm duyệt đầu tiên đã hoàn tất.
listings = pd.DataFrame(
    [
        ("L01", "organic",  0, 22),
        ("L02", "organic",  2, 19),
        ("L03", "organic",  4, 20),
        ("L04", "organic",  6, 25),
        ("L05", "paid",     0, 30),
        ("L06", "paid",     2, 27),
        ("L07", "paid",     4, 28),
        ("L08", "paid",     6, 33),
        ("L09", "referral", 0, 16),
        ("L10", "referral", 2, 13),
        ("L11", "referral", 4, 14),
        ("L12", "referral", 6, 19),
    ],
    columns=[
        "listing_id", "channel",
        "seller_tenure_months", "review_minutes"
    ],
)

# 2. Kiểm tra chất lượng và chốt thứ tự category.
LEVELS = ["organic", "paid", "referral"]
assert len(listings) == 12
assert listings["listing_id"].notna().all()
assert listings["listing_id"].is_unique
assert listings["channel"].notna().all()
assert set(listings["channel"].unique()) == set(LEVELS)
assert listings["seller_tenure_months"].ge(0).all()
assert listings["review_minutes"].ge(0).all()
assert not listings.isna().any().any()

listings["channel"] = pd.Categorical(
    listings["channel"], categories=LEVELS
)
counts = listings.groupby("channel", observed=True).size()
assert counts.to_dict() == {
    "organic": 4, "paid": 4, "referral": 4
}
assert int(listings["review_minutes"].sum()) == 266

# 3. OLS với reference được chỉ định TƯỜNG MINH.
formula = (
    'review_minutes ~ '
    'C(channel, Treatment(reference="organic")) '
    '+ seller_tenure_months'
)
fit = smf.ols(formula, data=listings).fit()

paid_term = 'C(channel, Treatment(reference="organic"))[T.paid]'
referral_term = 'C(channel, Treatment(reference="organic"))[T.referral]'

assert np.isclose(fit.params["Intercept"], 20.0)
assert np.isclose(fit.params[paid_term], 8.0)
assert np.isclose(fit.params[referral_term], -6.0)
assert np.isclose(fit.params["seller_tenure_months"], 0.5)

print("HỆ SỐ OLS, ref = organic")
print(fit.params)
print("N =", int(fit.nobs))

# 4. Dự đoán ba kênh tại cùng tenure = 4 tháng.
pred_df = pd.DataFrame({
    "channel": pd.Categorical(
        ["organic", "paid", "referral"], categories=LEVELS
    ),
    "seller_tenure_months": [4, 4, 4],
})
predicted = fit.predict(pred_df).to_numpy()
assert np.allclose(predicted, [22.0, 30.0, 16.0])
print("Dự đoán tại tenure=4:", predicted)

# 5. Đổi reference sang paid; hệ số thay, FITTED VALUES không đổi.
formula_paid_ref = (
    'review_minutes ~ '
    'C(channel, Treatment(reference="paid")) '
    '+ seller_tenure_months'
)
fit_paid = smf.ols(formula_paid_ref, data=listings).fit()

organic_term_paid_ref = (
    'C(channel, Treatment(reference="paid"))[T.organic]'
)
referral_term_paid_ref = (
    'C(channel, Treatment(reference="paid"))[T.referral]'
)
assert np.isclose(fit_paid.params["Intercept"], 28.0)
assert np.isclose(fit_paid.params[organic_term_paid_ref], -8.0)
assert np.isclose(fit_paid.params[referral_term_paid_ref], -14.0)
assert np.isclose(fit_paid.params["seller_tenure_months"], 0.5)

assert np.allclose(
    fit.fittedvalues.to_numpy(),
    fit_paid.fittedvalues.to_numpy()
)
assert np.allclose(fit.resid.to_numpy(), fit_paid.resid.to_numpy())
assert np.isclose(fit.rsquared, fit_paid.rsquared)
assert np.allclose(
    fit.predict(pred_df).to_numpy(),
    fit_paid.predict(pred_df).to_numpy()
)
print("\nHỆ SỐ OLS, ref = paid")
print(fit_paid.params)

# 6. Trung bình thô theo nhóm; với dữ liệu cân đối, tình cờ
# bằng hiệu ứng nhóm của mô hình cộng sau điều chỉnh tenure.
means = listings.groupby(
    "channel", observed=True
)["review_minutes"].mean()
assert np.isclose(means.loc["organic"], 21.5)
assert np.isclose(means.loc["paid"], 29.5)
assert np.isclose(means.loc["referral"], 15.5)
print("\nMEAN THÔ (phút/tin)")
print(means)

# 7. Kiểm định CHUNG kênh, không chọn p nhỏ nhất của 2 hệ số.
# Dưới các giả định suy luận OLS thông thường, F-test là cách
# so mô hình có và không có channel (cùng sample).
restricted = smf.ols(
    "review_minutes ~ seller_tenure_months",
    data=listings
).fit()
f_stat, p_joint, df_diff = fit.compare_f_test(restricted)
assert df_diff == 2.0
print("\nKIỂM ĐỊNH CHUNG CHANNEL")
print({"F": f_stat, "p_value": p_joint, "df_difference": df_diff})

# 8. HC3 SE: hệ số OLS không đổi, bất định có thể thay.
fit_hc3 = fit.get_robustcov_results(cov_type="HC3")
assert np.allclose(fit.params.to_numpy(), fit_hc3.params)
print("\nSai số chuẩn HC3 (chỉ để minh họa):")
print(fit_hc3.bse)
~~~

### 19.1. Vì sao cần khai báo `C(..., Treatment(reference="organic"))`?

Trong `statsmodels` formula API, ký hiệu `C(...)` cho công cụ biết biến đang được xử lý như **phân loại** chứ không phải số. `Treatment(reference="organic")` làm rõ **nhóm mốc**, giúp người đọc không phải đoán từ thứ tự bảng hoặc mặc định của thư viện.

Nếu `channel` là chuỗi, công cụ có thể chọn mức reference theo quy ước riêng; nếu category có thứ tự do dữ liệu nạp, mặc định khác một bản chạy khác. Vì vậy **khai báo trực tiếp reference** quan trọng hơn việc tin vào tên cột tự sinh.

### 19.2. Không lấy kiểm định chung làm bằng chứng nhân quả

`fit.compare_f_test(restricted)` trả về một kiểm định F của **mô hình không có channel** so với **mô hình có channel** khi sử dụng cùng dữ liệu và giả định OLS truyền thống. Nó hỏi liệu việc thêm nhóm có cải thiện độ khớp tuyến tính theo tiêu chí thống kê đó không, **không chứng minh kênh thu hút đã gây ra khác biệt thời gian kiểm duyệt**.

Nếu dùng SE robust hoặc dữ liệu cụm, cần **phương pháp Wald/F phù hợp với covariance đã chọn**; không sử dụng p-value F thường rồi tuyên bố đã tính robust SE.

## 20. pandas: tạo dummy thủ công để nhìn ma trận thiết kế

Ví dụ này tiếp tục dùng `listings` đã tạo ở mục 19, giúp người học nhìn **các cột thật sự được đưa vào OLS**. Nếu muốn chạy độc lập, thực hiện phần tạo dữ liệu mục 19 trước.

~~~python
import statsmodels.api as sm

# Một cột cho paid, một cột cho referral, organic là 0/0.
dummy = pd.get_dummies(
    listings["channel"],
    prefix="channel",
    drop_first=True,
    dtype=int
)
assert list(dummy.columns) == [
    "channel_paid", "channel_referral"
]
assert dummy.sum(axis=1).le(1).all()

X = pd.concat(
    [dummy, listings[["seller_tenure_months"]]],
    axis=1
).astype(float)
X = sm.add_constant(X, has_constant="add")
y = listings["review_minutes"].astype(float)

assert X.shape == (12, 4)  # const, paid, referral, tenure
assert np.linalg.matrix_rank(X.to_numpy()) == X.shape[1]

manual_fit = sm.OLS(y, X).fit()
assert np.isclose(manual_fit.params["const"], 20)
assert np.isclose(manual_fit.params["channel_paid"], 8)
assert np.isclose(manual_fit.params["channel_referral"], -6)
assert np.isclose(
    manual_fit.params["seller_tenure_months"], 0.5
)
assert np.allclose(
    manual_fit.fittedvalues.to_numpy(),
    fit.fittedvalues.to_numpy()
)
print("Ma trận thiết kế X:")
print(X.to_string(index=False))
print("\nHệ số:", manual_fit.params.to_dict())
~~~

**Chỗ dễ lỗi:** `drop_first=True` chỉ có nghĩa “bỏ mức đầu theo thứ tự category hiện có”; nếu category order đổi, nhóm bị bỏ có thể đổi. Trong ví dụ `listings["channel"]` đã được đặt rõ `categories=["organic","paid","referral"]` từ trước. Trong hệ thống thật, cần **lưu schema category cố định** và kiểm tra missing/unknown trước khi mã hóa.

### 20.1. Một ma trận đủ cột nhưng vẫn sai nghiệp vụ

`np.linalg.matrix_rank(X) == X.shape[1]` kiểm tra hạng tuyến tính trong ví dụ; nó **không** chứng minh:

- Label `paid` trong hai hệ thống có cùng nghĩa.
- Người đăng thuộc đúng kênh được ghi.
- Có đủ quan sát ở mỗi nhóm để suy luận.
- Biến kết quả và thời gian được đo đúng.
- Các giả định hồi quy hay tính nhân quả đã đạt.

Hạng đủ là điều kiện kỹ thuật quan trọng cho một bộ hệ số OLS xác định duy nhất; **không phải chứng nhận chất lượng toàn bộ phân tích**.

## 21. R: `factor()`, `relevel()` và `lm()`

Đoạn mã **base R** sau tự tạo 12 quan sát, chọn mức reference theo ý nghĩa kinh doanh và kiểm tra dự đoán trước/sau đổi reference.

~~~r
listings <- data.frame(
  listing_id = sprintf("L%02d", 1:12),
  channel = rep(c("organic", "paid", "referral"), each = 4),
  seller_tenure_months = rep(c(0, 2, 4, 6), times = 3),
  review_minutes = c(
    22, 19, 20, 25,
    30, 27, 28, 33,
    16, 13, 14, 19
  )
)

# 1. Kiểm tra grain và giá trị.
stopifnot(
  nrow(listings) == 12L,
  !anyDuplicated(listings$listing_id),
  all(listings$seller_tenure_months >= 0),
  all(listings$review_minutes >= 0),
  sum(listings$review_minutes) == 266
)

# 2. Factor với reference được đặt tường minh.
listings$channel <- factor(
  listings$channel,
  levels = c("organic", "paid", "referral")
)
stopifnot(!anyNA(listings$channel))
print(levels(listings$channel))
print(contrasts(listings$channel))

# 3. Hồi quy tuyến tính có intercept, ref = organic.
model <- lm(
  review_minutes ~ channel + seller_tenure_months,
  data = listings
)
print(coef(model))
print(summary(model))

stopifnot(
  isTRUE(all.equal(unname(coef(model)["(Intercept)"]), 20)),
  isTRUE(all.equal(unname(coef(model)["channelpaid"]), 8)),
  isTRUE(all.equal(unname(coef(model)["channelreferral"]), -6)),
  isTRUE(all.equal(
    unname(coef(model)["seller_tenure_months"]), 0.5
  ))
)

pred_df <- data.frame(
  channel = factor(
    c("organic", "paid", "referral"),
    levels = levels(listings$channel)
  ),
  seller_tenure_months = c(4, 4, 4)
)
pred <- predict(model, newdata = pred_df)
stopifnot(isTRUE(all.equal(
  unname(pred), c(22, 30, 16)
)))

# 4. Đổi reference paid, vẫn cùng không gian dự đoán.
listings$channel_paid_ref <- relevel(
  listings$channel, ref = "paid"
)
model_paid <- lm(
  review_minutes ~ channel_paid_ref + seller_tenure_months,
  data = listings
)
print(coef(model_paid))

stopifnot(
  isTRUE(all.equal(
    unname(coef(model_paid)["(Intercept)"]), 28
  )),
  isTRUE(all.equal(
    unname(coef(model_paid)["channel_paid_reforganic"]), -8
  )),
  isTRUE(all.equal(
    unname(coef(model_paid)["channel_paid_refreferral"]), -14
  )),
  isTRUE(all.equal(
    unname(fitted(model)), unname(fitted(model_paid))
  ))
)

# 5. Kiểm định chung channel trong mô hình cộng.
restricted <- lm(
  review_minutes ~ seller_tenure_months,
  data = listings
)
print(anova(restricted, model))
~~~

### 21.1. Vì sao phải dùng `factor()` trong R?

Một cột ký tự ở R thường được `lm()` chuyển thành factor khi xử lý formula, nhưng dựa vào mặc định dễ khiến **thứ tự levels/reference** bị thay đổi theo locale, data import hoặc cách tạo biến. Lệnh `factor(..., levels=...)` đặt thứ tự rõ, còn `relevel(ref=...)` thay mốc so sánh.

Nếu bạn lỡ dùng `as.numeric(factor(channel))` rồi hồi quy trên cột số, R sẽ dùng các **mã level 1, 2, 3** như biến định lượng, áp đặt khoảng cách giả tương tự lỗi đã bàn ở mục 4.

### 21.2. `contrasts()` và `model.matrix()`

Khi muốn biết R dùng dummy nào:

~~~r
design <- model.matrix(model)
print(colnames(design))
print(design)
stopifnot(
  nrow(design) == 12L,
  ncol(design) == 4L,
  qr(design)$rank == ncol(design)
)
~~~

Hãy đối chiếu với phương trình ở mục 6: intercept, một dummy paid, một dummy referral, và tenure. Nếu chuyển sang sum coding, ma trận design khác và cần diễn giải theo mã hóa mới.

## 22. SQL: xác minh grain, nhãn và tạo dummy trước hồi quy

Đoạn truy vấn **PostgreSQL** sau tự chứa bộ 12 tin bằng `VALUES`, kiểm tra số lượng và tạo hai dummy của kênh. SQL ở đây **chuẩn bị và kiểm tra dữ liệu**, không giả vờ rằng `SELECT` thông thường đã tự ước lượng OLS.

~~~sql
WITH listings(listing_id, channel, seller_tenure_months, review_minutes) AS (
  VALUES
    ('L01', 'organic',  0, 22),
    ('L02', 'organic',  2, 19),
    ('L03', 'organic',  4, 20),
    ('L04', 'organic',  6, 25),
    ('L05', 'paid',     0, 30),
    ('L06', 'paid',     2, 27),
    ('L07', 'paid',     4, 28),
    ('L08', 'paid',     6, 33),
    ('L09', 'referral', 0, 16),
    ('L10', 'referral', 2, 13),
    ('L11', 'referral', 4, 14),
    ('L12', 'referral', 6, 19)
),
design AS (
  SELECT
    listing_id,
    channel,
    seller_tenure_months,
    review_minutes,
    CASE WHEN channel = 'paid' THEN 1 ELSE 0 END AS d_paid,
    CASE WHEN channel = 'referral' THEN 1 ELSE 0 END AS d_referral
  FROM listings
)
SELECT
  listing_id, channel, seller_tenure_months, review_minutes,
  d_paid, d_referral
FROM design
ORDER BY listing_id;
~~~

Trong SQL, `NULL = 'paid'` không trả TRUE; `CASE WHEN ... THEN 1 ELSE 0 END` có thể gán 0 cho channel **NULL**, khiến missing giống reference. Vì thế truy vấn tạo dummy phải đi **sau bước kiểm tra/loại hoặc mã hóa có chủ đích các giá trị missing**, không được coi mọi `ELSE 0` là organic hợp lệ.

### 22.1. SQL đối soát nguồn trước mã hóa

Với bảng thật ở grain một tin, có thể kiểm tra tối thiểu:

~~~sql
-- MẪU CHO BẢNG ĐÃ TỒN TẠI: rental_listing_review_base
SELECT
  COUNT(*) AS n_rows,
  COUNT(DISTINCT listing_id) AS n_unique_listings,
  COUNT(*) FILTER (WHERE listing_id IS NULL) AS n_missing_id,
  COUNT(*) FILTER (WHERE channel IS NULL) AS n_missing_channel,
  COUNT(*) FILTER (
    WHERE channel NOT IN ('organic', 'paid', 'referral')
  ) AS n_unknown_channel,
  COUNT(*) FILTER (
    WHERE seller_tenure_months IS NULL
       OR seller_tenure_months < 0
  ) AS n_bad_tenure,
  COUNT(*) FILTER (
    WHERE review_minutes IS NULL OR review_minutes < 0
  ) AS n_bad_review_time
FROM rental_listing_review_base;
~~~

**Lưu ý:** biểu thức `channel NOT IN (...)` với `NULL` cho kết quả `UNKNOWN`, không nằm trong `WHERE` của `FILTER`. Vì vậy có **cột `n_missing_channel` riêng**, không gộp missing với nhãn khác. Nếu nhãn bị sai chính tả như `Paid`, `paid `, cần chuẩn hóa nguồn theo **mapping có log và kiểm tra dữ liệu**, không sửa âm thầm khiến số lượng từng nhóm biến đổi mà không được ghi nhận.

## 23. Diễn giải hồi quy: kết quả có điều kiện, không tự là nhân quả

Trong dữ liệu quan sát, những người đăng đến từ kênh paid, organic và referral có thể khác nhau về:

- Kinh nghiệm đăng tin, chất lượng giấy tờ, khả năng chuẩn bị thông tin.
- Loại bất động sản, giá thuê, thị trường/địa bàn, thời điểm đăng.
- Quy trình kiểm tra riêng, mức độ ưu tiên hoặc tài khoản đã xác minh.
- Người kiểm duyệt, tải công việc theo ca, mức độ phức tạp của từng hồ sơ.

Điều chỉnh **seller_tenure_months** chỉ xử lý **một biến đã được đưa vào mô hình** theo giả định đã chọn. Nó không bảo đảm kênh paid **gây ra** thêm 8 phút kiểm duyệt. Muốn đo tác động nhân quả của một thay đổi chính sách kênh, cần thiết kế ngẫu nhiên phù hợp hoặc chiến lược nhận dạng nhân quả với giả định có cơ sở.

### 23.1. “Giữ biến khác không đổi” phải có nghĩa thực tế

Đọc “paid cao hơn organic 8 phút giữ tenure không đổi” có nghĩa so dự đoán **trong mô hình** tại cùng số tháng tenure. Nó **không** đảm bảo tồn tại đủ cặp người thực tương đồng ở mọi biến chưa đo.

### 23.2. Không áp hệ số nhóm vào mọi tình huống

Nếu có tương tác, hệ số nhóm là chênh tại mốc đã định, không phải một hằng số. Nếu mô hình logistic, hệ số là log odds chứ không phải phút. Nếu một loại kênh mới xuất hiện, không được tự mặc định hệ số bằng 0. Nếu vùng tenure vượt xa 0–6 tháng của bộ ví dụ, dự đoán là ngoại suy và cần đánh giá lại.

### 23.3. Khi nào cần chọn mô hình khác?

Vì thời gian kiểm duyệt không âm và thường lệch phải, một mô hình OLS có thể không đạt mọi yêu cầu. Khi có **nhiều hồ sơ chưa hoàn tất**, mô hình phân tích thời gian đến sự kiện với **censoring** có thể phù hợp hơn. Khi chỉ cần dự báo chứ không diễn giải từng hệ số, một số mô hình phi tuyến có thể hiệu quả hơn, nhưng phải vẫn quản lý **mã hóa category, phân chia dữ liệu và tính giải thích**.

## 24. Mẫu báo cáo cho người ra quyết định

Một đoạn mô tả phù hợp cho bộ dữ liệu học tập:

> “Trên **12 tin cho thuê giả định**, mô hình hồi quy tuyến tính có **organic là nhóm tham chiếu**, điều chỉnh số tháng người đăng hoạt động tại thời điểm kiểm duyệt. Tại cùng tenure, tin từ **paid** có thời gian kiểm duyệt dự đoán **cao hơn organic 8 phút**; tin từ **referral** **thấp hơn organic 6 phút**. Khi tenure tăng thêm một tháng, thời gian dự đoán tăng khoảng **0,5 phút** trong mô hình cộng. Các con số chỉ minh họa cách đọc hệ số OLS, không chứng minh kênh thu hút là nguyên nhân và không thể suy rộng từ 12 quan sát tự tạo sang toàn bộ hệ thống.”

Một bảng nên giữ các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `outcome_name` và `unit` | `review_minutes`, phút |
| `analysis_grain` | Một tin / lượt kiểm duyệt đầu tiên hoàn tất |
| `sample_size` | Số tin phân tích, số theo từng channel |
| `reference_group` | Organic |
| `model_formula` | `review_minutes ~ channel + seller_tenure_months` |
| `coefficient` | Hiệu số phút so reference (hoặc độ dốc phút/tháng) |
| `ci_low, ci_high, p_value` | Bất định và kiểm định theo phương pháp đã chọn, nếu có cơ sở suy luận |
| `category_levels` | Tập mức cho phép và mapping thực tế |
| `training_scope` | Kỳ, nguồn, luật eligible và cách lọc |
| `data_as_of`, `code_version` | Khả năng tái lập |

### 24.1. Không trình bày chỉ một hệ số đã “đẹp”

Nếu báo paid +8 phút, cần kèm **so với organic** và “điều chỉnh tenure”. Nếu báo referral −6 phút, cần ghi đây là **chênh so organic**, không phải so paid. Nếu báo kết quả thật, thêm **sai số chuẩn/khoảng tin cậy** và kiểm tra giả định; mẫu 12 tin không đủ để biện hộ kết luận hệ thống.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Mã hóa organic=1, paid=2, referral=3 và hồi quy như số | Áp đặt trật tự/khoảng cách giả | Dùng factor/dummy cho biến danh nghĩa |
| Có intercept và đủ 3 dummy | Phụ thuộc tuyến tính hoàn hảo | Dùng 2 dummy + intercept hoặc tham số hóa phù hợp |
| Nghĩ organic bị bỏ khỏi dữ liệu vì drop_first | Hiểu sai vai trò reference | Nhóm ref vẫn có quan sát và đóng góp vào ước lượng |
| Đọc paid +8 mà không ghi ref | Người đọc không biết so với nhóm nào | Ghi `paid − organic = +8 phút` |
| Coi intercept 20 là mean toàn bộ | Sai diễn giải giá trị tại mốc | Ghi organic tại tenure 0 |
| Đổi ref rồi nói mô hình “đổi kết quả” | Nhầm thay tọa độ hệ số với dự đoán | So fitted values/residuals trên cùng dữ liệu |
| Chọn reference để tìm p nhỏ | Lựa chọn hậu nghiệm, nhầm cặp so sánh | Chốt ref từ nghiệp vụ và dùng joint test khi cần |
| So mean thô giữa nhóm như hiệu ứng đã điều chỉnh | Bỏ qua cơ cấu tenure khác nhau | So cùng covariate và nêu giả định |
| Có tương tác nhưng đọc hệ số nhóm là chênh cố định | Sai vì hiệu ứng phụ thuộc tenure | Tính chênh `\beta_g+\gamma_g x` ở mốc quan tâm |
| Quên missing category trước `get_dummies` | Missing có thể thành mọi dummy bằng 0 | Kiểm tra NA/unknown, mapping rõ |
| Fit encoder riêng trên test | Cột khác thứ tự hoặc thiếu mức | Fit/mapping trên train, lưu schema |
| Coi odds ratio là điểm phần trăm | Nhầm thang logistic | Quy đổi sang xác suất dự đoán nếu cần |
| Không kiểm tra nhiều tin cùng người đăng | Sai số chuẩn có thể quá nhỏ | Xem cluster theo seller/đơn vị phụ thuộc |
| Kiểm định từng hệ số rồi gọi đó là kiểm định chung channel | Kiểm định cặp, không phải toàn biến | Dùng joint F/Wald thích hợp |
| Xóa “outlier” chỉ vì làm paid +8 giảm | Chọn mẫu phụ thuộc outcome | Điều tra chất lượng, độ nhạy có kiểm soát |
| Kết luận “paid gây chậm kiểm duyệt” từ OLS quan sát | Nhầm liên hệ với nhân quả | Nêu giới hạn và thiết kế nhân quả cần có |

## 26. Bài tập thực hành

Các bài tập dùng **đúng 12 tin giả định ở mục 3**, trừ khi đề ghi rõ một tình huống **độc lập**. Hãy tự giải trước khi mở phần đáp án.

### Bài 1 — Xác định loại biến

Phân loại `channel`, `seller_tenure_months`, `review_minutes`, `listing_id` và một biến khác `listing_quality_tier = low/medium/high`. Biến nào có thể dùng trực tiếp như một số với ý nghĩa khoảng cách? Biến nào cần cân nhắc dummy?

### Bài 2 — Lập bảng dummy

Với reference organic, hãy viết `D_paid` và `D_referral` cho bốn dòng:

`L01 (organic)`, `L05 (paid)`, `L09 (referral)`, `L12 (referral)`.

Tại sao cả hai dummy cùng bằng 0 không có nghĩa “không biết channel” trong bộ dữ liệu đã được kiểm tra?

### Bài 3 — Tính dự đoán

Mô hình có hệ số `Intercept=20`, `paid=+8`, `referral=−6`, `tenure=+0,5`. Tính `\hat Y` cho một tin thuộc:

1. organic, tenure 2 tháng;
2. paid, tenure 4 tháng;
3. referral, tenure 6 tháng.

Ghi đơn vị kết quả.

### Bài 4 — Diễn giải hệ số

Viết một câu nghiệp vụ cho `\hat\beta_paid=8` và `\hat\beta_referral=-6` khi organic là reference. Có thể nói “paid làm kiểm duyệt lâu thêm 8 phút” như quan hệ nhân quả từ dữ liệu quan sát không?

### Bài 5 — Đổi reference

Đổi reference sang paid mà không đổi mô hình dự đoán. Tính intercept, hệ số organic, referral và hệ số tenure mới. Kiểm tra dự đoán organic/paid/referral tại tenure 4 bằng hai tham số hóa.

### Bài 6 — Dummy variable trap

Một người đưa `const=1` cùng đủ `D_organic`, `D_paid`, `D_referral` vào hồi quy. Chỉ ra phụ thuộc tuyến tính chính xác và nêu ít nhất hai cách tham số hóa tránh bẫy.

### Bài 7 — Trung bình thô

Tính mean thời gian kiểm duyệt organic, paid, referral và mean toàn bộ 12 tin. Vì sao chênh lệch mean thô trùng với hệ số dummy trong bộ dữ liệu này nhưng không nhất thiết trùng ở dữ liệu thật?

### Bài 8 — Căn giữa tenure

Đặt `tenure_centered = tenure - 3`. Viết phương trình mới khi reference organic; giải thích intercept mới và vì sao hệ số hai dummy không đổi trong mô hình cộng.

### Bài 9 — Tương tác

Với mô hình **giả định độc lập** ở mục 13.1:

\[
\widehat Y=20+8D_{\mathrm{paid}}-6D_{\mathrm{referral}}
+0{,}5x+0{,}3D_{\mathrm{paid}}x-0{,}2D_{\mathrm{referral}}x,
\]

tính dự đoán tại tenure 4 và chênh paid−organic tại tenure 0, 4, 6. Tại sao hệ số paid 8 không phải chênh chung cho mọi tenure?

### Bài 10 — Nhóm chưa biết

Mô hình đã train với organic/paid/referral, nhưng có một tin với `channel=NULL` và một tin với `channel=affiliate`. Một pipeline dùng `get_dummies(..., drop_first=True)` và biến chúng thành cột dummy đều 0. Nêu lỗi diễn giải có thể xảy ra và quy trình xử lý an toàn.

### Bài 11 — Kiểm định chung

Viết `H_0` nếu muốn kiểm tra **toàn bộ biến channel** có liên quan đến thời gian kiểm duyệt sau khi giữ tenure hay không. Một p-value nhỏ của `paid vs organic` có thay thế được kiểm định chung không? Nếu đổi reference sang paid, kiểm định chung có đổi bản chất không?

### Bài 12 — Viết kết luận cho quản lý

Viết đoạn 3–5 câu nêu **cỡ mẫu, grain, nhóm tham chiếu, hai chênh lệch, điều chỉnh tenure** và ít nhất **một giới hạn suy luận**. Không coi bộ số liệu giả định là bằng chứng của nền tảng thực.

<details>
<summary>Đáp án và giải thích</summary>

**Bài 1:** `channel` là biến **danh nghĩa**, thường dùng dummy/factor. `seller_tenure_months` và `review_minutes` là biến định lượng có đơn vị tháng/phút; có thể dùng dạng số khi quan hệ mô hình phù hợp. `listing_id` là khóa định danh, không tự hồi quy như số liên tục. `listing_quality_tier` có thứ bậc; có thể dùng dummy nếu không muốn áp đặt khoảng cách bằng nhau giữa low–medium–high.

**Bài 2:** L01 organic → `(0,0)`; L05 paid → `(1,0)`; L09 referral → `(0,1)`; L12 referral → `(0,1)`. Sau khi đã xác minh `channel` không missing và chỉ thuộc ba nhãn hợp lệ, `(0,0)` đại diện organic. Với missing/unknown chưa xử lý, tất cả 0 có thể bị nhầm là reference.

**Bài 3:** Organic tenure 2: `20+0,5×2=21` phút. Paid tenure 4: `20+8+0,5×4=30` phút. Referral tenure 6: `20−6+0,5×6=17` phút. Đây là **dự đoán**, không bảo đảm thời gian của mỗi tin đúng bằng giá trị ấy.

**Bài 4:** Sau khi điều chỉnh tuyến tính cho tenure, paid có thời gian **dự đoán cao hơn organic 8 phút** tại cùng tenure; referral **thấp hơn organic 6 phút**. Dữ liệu quan sát có thể chứa confounding, vì vậy không nói “kênh paid gây chậm” khi chưa có thiết kế nhận dạng nhân quả phù hợp.

**Bài 5:** Khi ref paid, intercept = **28**, organic = **−8**, referral = **−14**, tenure = **+0,5**. Tại tenure 4, cả hai cách mã hóa đều cho organic **22**, paid **30**, referral **16** phút; fitted values không đổi vì cùng không gian mô hình OLS.

**Bài 6:** Với mọi dòng, `1=D_organic+D_paid+D_referral`. Nếu giữ intercept thì dùng **hai dummy** (bỏ một nhóm làm reference), hoặc bỏ intercept và dùng đủ ba dummy khi tham số hóa không intercept có ý nghĩa; cũng có thể dùng contrast có ràng buộc như sum coding.

**Bài 7:** Organic `86/4=21,5` phút; paid `118/4=29,5`; referral `62/4=15,5`; toàn bộ `266/12≈22,17`. Vì phân bố tenure giống nhau ở ba kênh trong bộ số liệu dựng sẵn, chênh raw paid−organic = **+8**, referral−organic = **−6**, trùng hệ số đã điều chỉnh. Dữ liệu thật với phân bố tenure khác nhau không có tính chất đó.

**Bài 8:** `\widehat Y=21,5+8D_paid−6D_referral+0,5(tenure−3)`. Intercept mới **21,5 phút** là organic tại tenure **3 tháng**. Trong mô hình cộng không tương tác, dịch mốc tenure chỉ thay intercept, không thay chênh lệch nhóm.

**Bài 9:** Tại tenure 4: organic **22**, paid **31,2**, referral **15,2** phút. Chênh paid−organic là `8+0,3x`, nên tại tenure 0 = **8**, tại 4 = **9,2**, tại 6 = **9,8** phút. Hệ số paid 8 là chênh tại `x=0` vì có tương tác paid×tenure.

**Bài 10:** Missing `NULL` và nhóm mới `affiliate` có thể bị mã thành tất cả 0 giống organic, khiến dự đoán và thống kê thiếu nhãn bị sai. Cần kiểm tra missing/unknown trước khi mã hóa, quản lý mapping và levels từ train, đặt chính sách **báo lỗi hoặc nhóm other đã định trước và có dữ liệu**, giám sát tỷ lệ unknown và lưu schema.

**Bài 11:** `H_0:\beta_paid=\beta_referral=0` trong mô hình organic reference, tương đương ba nhóm có cùng giá trị dự đoán tại cùng tenure dưới mô hình cộng. P-value riêng paid vs organic chỉ là một **so sánh cặp**. Nếu đổi reference và giữ cùng mô hình OLS, bản chất kiểm định chung không đổi; các p-value riêng có thể so cặp khác.

**Bài 12:** Ví dụ: “Trên **12 tin cho thuê giả định**, mỗi tin có một lượt kiểm duyệt đầu tiên đã hoàn tất, mô hình hồi quy tuyến tính chọn **organic** làm nhóm tham chiếu và điều chỉnh số tháng người đăng hoạt động. Ở cùng tenure, nhóm **paid** có thời gian dự đoán **cao hơn organic 8 phút**, còn **referral thấp hơn organic 6 phút**. Trong mô hình cộng, mỗi tháng tenure tăng gắn với **+0,5 phút** dự đoán. Kết quả chỉ minh họa cách diễn giải biến phân loại; không đủ để suy rộng hoặc kết luận kênh gây ra khác biệt trong hệ thống thật.”

</details>

## 27. Checklist trước khi nghiệm thu mô hình có biến phân loại

- [ ] Đã chốt **câu hỏi kinh doanh, Y, X, grain, tập đủ điều kiện, thời gian và đơn vị**.
- [ ] Tất cả quan sát có khóa duy nhất ở grain mục tiêu; không bị nhân bản qua `JOIN`.
- [ ] Phân biệt biến **nominal/ordinal/binary** với biến định lượng và ID.
- [ ] Có **codebook category**, mapping nhãn, chính sách missing/unknown và phiên bản.
- [ ] Đã xác nhận các mức category đủ quan sát, không có nhóm ref rỗng hoặc nhãn trùng nghĩa.
- [ ] Reference được chọn theo nghiệp vụ **trước khi xem kết quả** và được ghi trong báo cáo.
- [ ] Mô hình có intercept với `K` nhóm thường dùng **`K−1` dummy**; kiểm tra hạng ma trận và đồng tuyến tính.
- [ ] Không dùng số nguyên 1,2,3 cho biến danh nghĩa như một biến có khoảng cách nếu không có giả định phù hợp.
- [ ] Intercept được diễn giải tại **reference và giá trị biến số = 0** hoặc mốc đã căn giữa.
- [ ] Hệ số nhóm được diễn giải như **chênh có điều kiện so với reference**, kèm đúng đơn vị.
- [ ] Đổi reference được kiểm tra bằng **giá trị dự đoán, phần dư và fit**, không chỉ so dấu hệ số.
- [ ] Có xét khả năng **tương tác**; nếu có, đọc main effect tại đúng mốc của biến liên tục.
- [ ] Không dùng p-value từng dummy để thay kiểm định **chung toàn biến** khi câu hỏi cần.
- [ ] Đã xem **phân bố covariates và overlap** trước khi so ở cùng giá trị của biến khác.
- [ ] Đã xem **missing, unknown, rare levels**, đào tạo encoder trên train và áp schema nhất quán khi dự đoán.
- [ ] Đã kiểm tra **giả định OLS, residuals, phương sai không đồng nhất, tương quan cụm và outlier** khi làm suy luận.
- [ ] Nếu dùng logistic/Poisson, diễn giải hệ số theo **link/odds/rate** thay vì trực tiếp như điểm phần trăm.
- [ ] Có phân biệt **mối liên hệ trong dữ liệu quan sát** với **tác động nhân quả**.
- [ ] Báo cáo kết quả có **n, ref, thang đo, hệ số, CI, giới hạn và phiên bản mô hình**.
- [ ] Không khái quát số liệu đồ chơi thành KPI hoặc khuyến nghị vận hành thật.

## 28. Ghi nhớ

**Biến phân loại** biểu diễn các mức khác nhau về bản chất, vì vậy với một biến danh nghĩa có **`K` nhóm**, hồi quy có intercept thường dùng **`K−1` dummy** và chọn một **nhóm tham chiếu**. **Hệ số dummy là chênh lệch dự đoán so với reference khi các biến khác giữ nguyên**, không phải giá trị tuyệt đối của nhóm và không tự là tác động nhân quả.

Trong bộ 12 tin giả định, chọn organic làm reference cho mô hình `review_minutes ~ channel + seller_tenure_months` tạo hệ số **intercept 20 phút, paid +8 phút, referral −6 phút, tenure +0,5 phút/tháng**. Đổi reference sang paid cho **intercept 28 phút, organic −8 phút, referral −14 phút**, nhưng **dự đoán ở mọi tin không đổi** trong cùng mô hình OLS không ràng buộc.

Khi xây phân tích thực tế cho **DATA_ANALYTICS**, cần giữ đúng **grain, codebook, reference, điều kiện chồng lấn, biến điều chỉnh, tương tác, chất lượng dữ liệu và giả định suy luận**. Một bảng hệ số có ích chỉ khi người đọc biết **nhóm đang được so với ai, ở điều kiện nào, trên thang nào và có thể kết luận tới đâu**.
