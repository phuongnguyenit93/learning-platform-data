# Phân tích tương quan và tránh suy diễn quan hệ nhân quả

## 1. Vì sao tương quan dễ khiến báo cáo BI đưa ra quyết định sai?

Trong hệ thống **Business Intelligence (BI)**, nhà quản lý thường thấy hai chỉ số biến động cùng nhau: chi phí quảng cáo và doanh thu, thời gian phản hồi và tỷ lệ khách rời bỏ, lượng hàng tồn và doanh số, hay số nhân viên tại quầy và thời gian chờ. Một biểu đồ phân tán đẹp hoặc hệ số tương quan cao có thể là **tín hiệu đáng điều tra**, nhưng **không đủ để khẳng định thay đổi chỉ số X sẽ làm Y thay đổi**.

Ví dụ, doanh thu và chi tiêu quảng cáo cùng tăng trong dịp cuối năm. Có thể quảng cáo có tác động; cũng có thể **mùa mua sắm** làm cả hai cùng tăng. Nếu cắt ngân sách hay tăng gấp đôi ngân sách chỉ dựa trên tương quan, doanh nghiệp có thể đánh giá sai hiệu quả chiến dịch.

Bài học thuộc chương **Phân tích kinh doanh** của module **BUSINESS_INTELLIGENCE**: xây báo cáo hỗ trợ quyết định, chuẩn hóa chỉ số, mô hình hóa dữ liệu, kiểm tra số liệu và thiết kế dashboard bằng **Excel, Power BI, Tableau hoặc Looker**. Mục đích là biết **tính và đọc tương quan đúng**, đặt câu hỏi nguyên nhân một cách thận trọng, rồi đề xuất phương pháp kiểm chứng phù hợp.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **mối liên hệ thống kê (association/correlation)**, **khả năng dự báo** và **tác động nhân quả (causal effect)**.
2. Tính và diễn giải hệ số **Pearson**, biết khi nào nên dùng **Spearman**, biểu đồ phân tán và phân tích theo phân khúc.
3. Chọn **độ hạt, khoảng thời gian, bộ lọc và mẫu số** phù hợp trước khi phân tích.
4. Nhận diện **biến gây nhiễu**, nguyên nhân ngược chiều, thiên lệch chọn mẫu, ngoại lệ và chuỗi thời gian có xu hướng chung.
5. Giải thích một trường hợp **nghịch lý Simpson** bằng bảng số, cả kết quả tổng hợp lẫn kết quả trong từng nhóm.
6. Lựa chọn bằng chứng phù hợp để kiểm chứng giả thuyết nhân quả: thử nghiệm ngẫu nhiên hoặc thiết kế gần thực nghiệm, nêu rõ giả định.
7. Viết nhận định trên báo cáo BI mà **không biến tương quan thành khẳng định nhân quả**.

## 2. Phân biệt các câu hỏi: mô tả, liên hệ, dự báo và nhân quả

| Loại câu hỏi | Ví dụ trong kinh doanh | Điều có thể kết luận |
|---|---|---|
| **Mô tả** | Doanh thu tháng 11 của cửa hàng A là bao nhiêu? | Giá trị quan sát được trong tập/kỳ đã định nghĩa. |
| **So sánh** | Doanh thu nhóm được gửi ưu đãi có cao hơn nhóm không nhận không? | Chênh lệch quan sát giữa hai nhóm; chưa biết nguyên nhân. |
| **Tương quan** | Ngân sách quảng cáo lớn hơn có đi cùng số đơn cao hơn không? | Mức độ hai biến biến thiên cùng nhau trong dữ liệu đang xét. |
| **Dự báo** | Nếu biết ngân sách, mùa vụ và lượng truy cập, có dự báo số đơn không? | Khả năng ước lượng kết quả trên dữ liệu tương lai tương tự, cần kiểm thử ngoài mẫu. |
| **Nhân quả** | Nếu tăng ngân sách quảng cáo, số đơn **sẽ tăng thêm bao nhiêu so với không tăng**? | Tác động của một can thiệp, cần thiết kế nghiên cứu và giả định nhận dạng nhân quả. |

**Tương quan** cho biết X và Y biến động có liên hệ về mặt thống kê. **Nhân quả** yêu cầu một khẳng định mạnh hơn: trong các điều kiện đủ so sánh, **can thiệp thay đổi X** dẫn đến thay đổi Y so với tình huống X không bị can thiệp.

Trong phân tích nhân quả, người ta thường nói tới hai **kết quả tiềm năng** của cùng một đối tượng: kết quả khi nhận can thiệp và khi không nhận. Thực tế ta không thể đồng thời quan sát cả hai kết quả của **cùng đối tượng ở cùng thời điểm**, nên phải dùng nhóm so sánh và các giả định để ước lượng phản thực (*counterfactual*).

**Quy tắc diễn đạt:** “Hai chỉ số đi cùng nhau” khác với “X làm Y tăng”; “mô hình dự báo tốt” khác với “dùng X làm đòn bẩy sẽ cải thiện Y”.

## 3. Chuẩn bị dữ liệu trước khi tính tương quan

Một hệ số r chỉ có nghĩa khi dữ liệu đã ghép **đúng đơn vị quan sát**. Không chọn tùy tiện các cột rồi đưa vào hàm CORREL.

### 3.1. Xác định X, Y và một quan sát là gì

Ví dụ câu hỏi: “Mức chi quảng cáo và số đơn có liên hệ như thế nào?”

| Thuộc tính | Lựa chọn minh họa | Cần xác nhận |
|---|---|---|
| **X** | Chi phí quảng cáo (triệu VND) | Chi phí phân bổ theo ngày/cửa hàng nào; dữ liệu ngân sách hay chi phí đã ghi nhận? |
| **Y** | Số đơn thanh toán hợp lệ | Đã loại đơn hủy, trùng, đơn thử; dùng ngày tạo hay ngày thanh toán? |
| **Độ hạt** | Một cửa hàng × một ngày | Hai nguồn có cùng định nghĩa cửa hàng và lịch ngày không? |
| **Phạm vi** | Các cửa hàng có dữ liệu đầy đủ trong kỳ | Cửa hàng nào bị thiếu nguồn, đổi kênh, đóng/mở? |
| **Thời gian** | 90 ngày gần nhất đã chốt | Múi giờ, mùa vụ, ngày lễ, độ trễ tác động. |
| **Phân khúc** | Vùng, loại cửa hàng, nhóm khách hàng | Các nhóm có hành vi nền khác nhau không? |
| **Quyền dữ liệu** | Chỉ đọc dữ liệu được cấp phép | Có rò thông tin khi đi sâu tới nhóm quá nhỏ không? |

Nếu bảng quảng cáo ở độ hạt **chiến dịch × ngày** còn bảng đơn ở độ hạt **đơn hàng**, join trực tiếp có thể làm lặp cả chi phí lẫn số đơn. Nên tổng hợp về **cùng độ hạt cửa hàng × ngày** trước khi ghép.

### 3.2. Kiểm tra dữ liệu trước phép tính

1. **Chất lượng:** NULL, giá trị không hợp lệ, ngày chưa chốt, mã khóa trùng, sai đơn vị.
2. **Tính đầy đủ:** ngày có chi tiêu bằng 0 **thực sự** khác với ngày **không nhận được dữ liệu quảng cáo**.
3. **Sai lệch do đối tượng:** một cửa hàng có 10.000 khách/ngày không nên tự động so với cửa hàng chỉ có 100 khách/ngày mà không cân nhắc quy mô.
4. **Khoảng thời gian:** dữ liệu trước và sau một lần đổi chính sách có thể không cùng cơ chế sinh dữ liệu.
5. **Độ trễ:** quảng cáo hôm nay có thể tác động đơn ngày mai; phải nêu rõ giả thuyết độ trễ trước khi thử nhiều biến thể.
6. **Chọn mẫu:** nếu chỉ lấy “cửa hàng có doanh thu lớn”, mối liên hệ trong tập chọn có thể khác toàn hệ thống.

Ghi **ngày chốt, phiên bản định nghĩa KPI, mốc cập nhật và nguồn** cùng kết quả để người khác tái tạo. Một phân tích dữ liệu thiếu chốt kỳ không nên dùng làm cơ sở khẳng định xu hướng.

## 4. Hệ số tương quan Pearson: ý nghĩa và công thức

**Hệ số tương quan Pearson** đo mức độ **liên hệ tuyến tính** giữa hai biến định lượng. Với n cặp quan sát (xᵢ, yᵢ) và hai trung bình x̄, ȳ:

~~~text
                Σ[(xᵢ − x̄)(yᵢ − ȳ)]
r = ------------------------------------------------
    √{ Σ(xᵢ − x̄)² × Σ(yᵢ − ȳ)² }
~~~

Giá trị r nằm trong **[-1, +1]**, miễn là hai biến có phương sai khác 0 và dữ liệu hợp lệ.

| Giá trị | Cách hiểu về quan hệ tuyến tính | Điều không được suy ra |
|---|---|---|
| r gần **+1** | X cao thường đi với Y cao theo đường thẳng tương đối sát. | X tăng **gây ra** Y tăng. |
| r gần **−1** | X cao thường đi với Y thấp theo đường thẳng tương đối sát. | Giảm X chắc chắn làm Y tăng. |
| r gần **0** | Ít bằng chứng về **liên hệ tuyến tính** trong mẫu. | Hai biến hoàn toàn không liên quan. |
| r = **+1 hoặc −1** | Dữ liệu nằm chính xác trên một đường thẳng tăng/giảm. | Có bằng chứng can thiệp hoặc tính nhân quả. |

Không có một ngưỡng “r lớn hơn 0,7 là mạnh” đúng cho **mọi ngành, mọi cỡ mẫu và mọi quyết định**. Hãy đọc r cùng biểu đồ, số quan sát, khoảng bất định, đặc thù dữ liệu và ảnh hưởng của ngoại lệ. Hai biến có quan hệ hình chữ U vẫn có thể có Pearson r gần 0.

### 4.1. Tính tay với dữ liệu năm kỳ

Dữ liệu giả định của một cửa hàng trong **5 kỳ liên tiếp**, chỉ để luyện công thức:

| Kỳ | X: Chi phí quảng cáo (triệu VND) | Y: Số đơn (trăm đơn) |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 2 | 3 |
| 3 | 3 | 5 |
| 4 | 4 | 4 |
| 5 | 5 | 6 |

Trung bình X = **3**, trung bình Y = **4**. Bảng tính trung gian:

| Kỳ | x−3 | y−4 | (x−3)(y−4) | (x−3)² | (y−4)² |
|---|---:|---:|---:|---:|---:|
| 1 | −2 | −2 | 4 | 4 | 4 |
| 2 | −1 | −1 | 1 | 1 | 1 |
| 3 | 0 | 1 | 0 | 0 | 1 |
| 4 | 1 | 0 | 0 | 1 | 0 |
| 5 | 2 | 2 | 4 | 4 | 4 |
| **Tổng** | **0** | **0** | **9** | **10** | **10** |

Vậy:

~~~text
r = 9 / √(10 × 10) = 9 / 10 = 0,90
~~~

**Diễn giải được phép:** trong **năm kỳ được chọn**, chi phí quảng cáo và số đơn có liên hệ tuyến tính dương tương đối rõ. **Không được kết luận:** “mỗi khi tăng quảng cáo, doanh số chắc chắn tăng do quảng cáo”, hoặc “tăng thêm 1 triệu VND quảng cáo sẽ tăng 100 đơn”.

Chỉ có **n = 5**; dữ liệu lại theo thời gian, có thể cùng tăng do xu hướng, mùa vụ, độ trễ, biến khác hoặc sai số. Giá trị r = 0,90 **không** tự chứng minh ý nghĩa thống kê, độ ổn định ngoài mẫu hoặc quan hệ nhân quả.

### 4.2. Công thức trong Excel

Nếu X ở **B2:B6** và Y ở **C2:C6**, có thể dùng:

~~~text
=CORREL(B2:B6,C2:C6)
~~~

Trong ví dụ, kết quả là **0,90**. Hai vùng phải tương ứng **đúng năm cặp quan sát**. Nếu một nguồn thiếu kỳ và bị xếp lệch dòng, hàm có thể vẫn trả số nhưng r không còn đo cùng cặp cửa hàng–kỳ. Trong dự án thực tế nên tạo bảng đã join theo khóa/kỳ trước rồi mới tính.

## 5. Spearman, biểu đồ phân tán và lựa chọn phương pháp

### 5.1. Spearman dùng thứ hạng thay vì giá trị gốc

**Spearman’s rho** là Pearson correlation trên **thứ hạng** của hai biến (với quy tắc xử lý thứ hạng đồng hạng phù hợp). Nó đo mối quan hệ **đơn điệu (*monotonic*)**, không bắt buộc tuyến tính.

Ví dụ, số lần khách xem sản phẩm tăng thì xác suất mua có xu hướng tăng nhưng tăng chậm dần ở mức truy cập cao. Spearman có thể giúp nhận diện quan hệ thứ tự mà Pearson không mô tả tốt bằng đường thẳng.

| Tình huống | Cách bắt đầu |
|---|---|
| Hai đại lượng liên tục và giả thuyết tuyến tính | Scatter + Pearson. |
| Mối liên hệ tăng/giảm theo thứ tự nhưng có thể cong | Scatter + Spearman, có thể so Pearson. |
| X là nhóm danh mục, Y là số | So nhóm và phân bố; không gán số thứ tự tùy ý rồi tính Pearson. |
| Y nhị phân như mua/không mua | Phân tích tỷ lệ, mô hình thích hợp; tương quan đơn giản không đủ mô tả. |
| Dữ liệu theo thời gian | Xem trend, seasonality, autocorrelation và độ trễ trước khi kết luận. |

Khi không có đồng hạng, công thức rút gọn Spearman có thể dùng hiệu thứ hạng; khi có nhiều giá trị bằng nhau, **không dùng công thức rút gọn không điều chỉnh đồng hạng** thay cho cách tính đúng.

### 5.2. Đọc scatter plot trước khi đọc hệ số

Với một biểu đồ phân tán, hãy quan sát:

- **Hình dạng:** tuyến tính, cong, hình chữ U, cụm riêng hay không rõ quy luật?
- **Ngoại lệ:** một điểm quảng cáo rất lớn có làm r đổi mạnh?
- **Phương sai thay đổi:** khi X tăng, độ phân tán Y có tăng hay không?
- **Nhóm:** cửa hàng lớn và nhỏ tạo hai đám mây dữ liệu khác nhau?
- **Mốc thời gian:** các điểm trước/sau thay đổi chính sách hoặc mùa vụ có khác nhau?
- **Dữ liệu bị cắt:** chỉ có khách mua hàng nên không thấy người truy cập nhưng không mua?

Có thể tô màu theo **vùng/cửa hàng**, đặt kích thước theo **lượng khách** hoặc vẽ xu hướng theo nhóm. Tuy nhiên, biểu đồ có đường hồi quy **không tự khẳng định mối quan hệ nhân quả**.

### 5.3. Hệ số r không phải độ dốc hoặc “mức hiệu quả đầu tư”

Pearson r không có đơn vị; khi đổi X từ VND sang triệu VND, r **không đổi** nếu phép đổi chỉ nhân một hằng số dương. Ngược lại, **độ dốc hồi quy** mang đơn vị, có thể biểu diễn số đơn thay đổi cùng mỗi triệu VND chi tiêu **trong mô hình quan sát**, nhưng không tự là tác động do chi tiêu gây ra.

Cũng không dùng **r × 100%** như “phần trăm doanh số do quảng cáo mang lại”. Ngay cả **R²** trong hồi quy tuyến tính đơn (có hằng số) cũng là chỉ số về **mức phù hợp giải thích biến thiên trong mô hình**, không phải “% doanh thu do X gây ra”.

## 6. Biến gây nhiễu và mô hình nguyên nhân giả thuyết

### 6.1. Biến gây nhiễu (*confounder*)

Giả sử đội quảng cáo tăng ngân sách vào **dịp cao điểm mua sắm**, khi doanh số vốn cũng có xu hướng tăng. “Mùa vụ” có thể ảnh hưởng cả mức chi X lẫn số đơn Y, tạo hoặc làm mạnh thêm liên hệ quan sát.

~~~mermaid
flowchart TD
    Z["Mùa vụ / nhu cầu nền"] --> X["Chi phí quảng cáo X"]
    Z --> Y["Số đơn Y"]
    X -. "Tác động giả thuyết cần kiểm chứng" .-> Y
~~~

Mũi tên **nét liền** mô tả các quan hệ có thể tạo nhiễu trong ví dụ; mũi tên **nét đứt** biểu diễn tác động quảng cáo **đang được giả thuyết**, không phải đã chứng minh. Sơ đồ như vậy thường gọi là **DAG** (*directed acyclic graph*), dùng để phát biểu giả thuyết về cấu trúc nguyên nhân và chọn biến cần đo.

Các biến gây nhiễu kinh doanh có thể gồm: mùa vụ, quy mô cửa hàng, sức mua vùng, thời tiết, tồn kho, chương trình giảm giá, lượng khách đã có ý định mua, độ tuổi tệp khách, vị trí địa lý và thay đổi chính sách bán hàng.

### 6.2. Ba cơ chế khác làm tương quan gây hiểu lầm

1. **Nguyên nhân ngược (*reverse causality*):** doanh số tốt khiến công ty quyết định tăng ngân sách quảng cáo, chứ không nhất thiết quảng cáo tăng làm doanh số tốt.
2. **Thiên lệch chọn mẫu (*selection bias*):** chỉ phân tích khách đã mở email, trong khi người không mở có hành vi khác. Tập được quan sát có thể không đại diện toàn bộ khách đủ điều kiện.
3. **Điều kiện hóa sai biến (*collider bias*):** lọc hoặc kiểm soát một biến **cùng bị ảnh hưởng bởi hai nguyên nhân khác nhau** có thể tạo liên hệ giả giữa những nguyên nhân đó.

Ví dụ về collider: mức **được chọn vào chương trình khách hàng ưu tiên** phụ thuộc cả **tần suất mua trước đó** và **mức độ phản hồi khảo sát**. Nếu chỉ phân tích người được chọn, tần suất mua và mức độ phản hồi có thể xuất hiện liên hệ khác với toàn bộ khách hàng dù ban đầu chúng không liên quan. Việc “thêm càng nhiều biến kiểm soát càng tốt” **không phải nguyên tắc đúng** cho suy luận nhân quả; cần xác định vai trò biến theo thời gian và giả thuyết.

### 6.3. Một biến có thể là trung gian chứ không phải gây nhiễu

Nếu quảng cáo → tăng lượt truy cập → tăng đơn, thì **lượt truy cập** có thể là **biến trung gian (*mediator*)**. Nếu mục tiêu là ước lượng **tổng tác động** của quảng cáo, điều chỉnh một cách máy móc cho lượt truy cập sau quảng cáo có thể làm mất một phần tác động cần đo. Cần xác định mục tiêu: **tổng tác động**, tác động trực tiếp hay chỉ dự báo.

## 7. Nghịch lý Simpson: tổng thể và từng phân khúc có thể kết luận ngược nhau

### 7.1. Tình huống quan sát giả định

Một doanh nghiệp muốn biết **tiếp cận quảng cáo** có liên quan tới **tỷ lệ mua hàng** không. Trước khi triển khai, khách được phân thành **“ý định mua cao”** và **“ý định mua thấp”** bằng tín hiệu hành vi **được đo trước khi thấy quảng cáo**. Quảng cáo được phân phối theo thuật toán ưu tiên nhóm có ý định mua cao, **không được phân bổ ngẫu nhiên**.

Tập dữ liệu minh họa (mỗi khách thuộc đúng một phân khúc và một nhóm tiếp cận):

| Ý định mua trước quảng cáo | Đã thấy quảng cáo | Không thấy quảng cáo |
|---|---:|---:|
| **Cao** | 90 mua / 100 khách = **90%** | 19 mua / 20 khách = **95%** |
| **Thấp** | 1 mua / 20 khách = **5%** | 10 mua / 100 khách = **10%** |

Nhìn **từng phân khúc**:

- Trong nhóm **ý định cao**, tỷ lệ mua của nhóm thấy quảng cáo **thấp hơn 5 điểm phần trăm**.
- Trong nhóm **ý định thấp**, tỷ lệ mua của nhóm thấy quảng cáo cũng **thấp hơn 5 điểm phần trăm**.

Nhưng khi **gộp cả hai phân khúc**, số liệu trở thành:

~~~text
Đã thấy quảng cáo:
  Số mua = 90 + 1 = 91
  Tổng khách = 100 + 20 = 120
  Tỷ lệ mua = 91 / 120 ≈ 75,83%

Không thấy quảng cáo:
  Số mua = 19 + 10 = 29
  Tổng khách = 20 + 100 = 120
  Tỷ lệ mua = 29 / 120 ≈ 24,17%

Chênh lệch quan sát sau khi gộp
  = 75,83% − 24,17% ≈ +51,67 điểm phần trăm
~~~

Kết quả tổng thể cho cảm giác **quảng cáo “tốt hơn” tới 51,67 điểm phần trăm**, dù ở **cả hai nhóm ý định** tỷ lệ mua của người thấy quảng cáo **đều thấp hơn**.

### 7.2. Vì sao đảo chiều?

Trong nhóm **thấy quảng cáo**, có tới **100/120 = 83,33%** khách thuộc nhóm ý định mua cao. Trong nhóm **không thấy**, chỉ **20/120 = 16,67%** thuộc nhóm ý định cao. Hai nhóm có **thành phần khách khác nhau rất lớn**.

Khi gộp, tỷ lệ mua toàn tập trở thành **trung bình có trọng số** của các tỷ lệ theo phân khúc, nhưng **trọng số của hai nhóm tiếp cận khác nhau**. Vì thế, khác biệt tổng thể phản ánh đồng thời **cấu trúc tệp khách** và **chênh lệch trong phân khúc**, không thể đọc như tác động của quảng cáo.

### 7.3. Chuẩn hóa về cùng cơ cấu khách để nhìn rõ

Trong toàn bộ 240 khách minh họa, ý định cao có **120 khách**, ý định thấp có **120 khách**. Giả sử ta dùng **cùng cơ cấu chuẩn 50% cao, 50% thấp** cho hai nhóm:

~~~text
Tỷ lệ chuẩn hóa – thấy quảng cáo
  = 50% × 90% + 50% × 5%
  = 47,5%

Tỷ lệ chuẩn hóa – không thấy quảng cáo
  = 50% × 95% + 50% × 10%
  = 52,5%

Chênh lệch đã chuẩn hóa
  = 47,5% − 52,5% = −5 điểm phần trăm
~~~

Sau khi đặt hai nhóm trên **cùng cơ cấu phân khúc**, dấu của chênh lệch quay về hướng đã thấy trong từng nhóm. Đây là **đối chiếu mô tả có kiểm soát một biến**, chưa phải tác động nhân quả đáng tin nếu còn biến gây nhiễu chưa đo, thiên lệch chọn nhóm hoặc yếu tố khác.

**Bài học:** trước khi khẳng định chiến dịch hiệu quả, hãy kiểm tra **tập khách, tỷ trọng từng phân khúc và thời điểm đo phân khúc**. Một tỷ lệ tổng hợp có thể đảo dấu dù mọi phép chia đều đúng.

## 8. Dữ liệu theo thời gian: tương quan giả do xu hướng, mùa vụ và độ trễ

### 8.1. Hai đường cùng tăng không nhất thiết có quan hệ trực tiếp

Giả sử theo tháng, ngân sách marketing và số đơn cùng tăng vì cả hai chịu tác động của **tăng quy mô doanh nghiệp**. Khi ghép theo thời gian, Pearson r có thể cao ngay cả khi không có tác động can thiệp giữa hai biến.

Với chuỗi thời gian cần xem xét:

- **Xu hướng chung:** cả hai đại lượng tăng/giảm dài hạn.
- **Mùa vụ:** cuối tuần, ngày lễ, đầu tháng hoặc chu kỳ lương.
- **Tự tương quan (*autocorrelation*):** số tháng này phụ thuộc số tháng trước.
- **Sự kiện chính sách:** đổi giá, mở cửa hàng, thay nguồn số liệu.
- **Độ trễ (*lag*):** X hôm nay có thể liên hệ Y sau một hoặc nhiều ngày.
- **Dữ liệu chưa đủ kỳ:** tháng hiện tại mới có 10 ngày nhưng đem so cả tháng trước.

### 8.2. Các bước thăm dò hợp lý

1. Vẽ riêng **X theo thời gian** và **Y theo thời gian**; đánh dấu sự kiện lớn.
2. Kiểm tra **cùng kỳ, cùng mốc chốt, cùng múi giờ**.
3. Vẽ scatter theo toàn kỳ rồi **tô màu theo tháng/quý/vùng** để thấy các cụm.
4. Thử phân tích **trong từng nhóm đồng nhất hơn**, nhưng không dùng hàng chục cách cắt rồi chỉ báo trường hợp đẹp nhất.
5. Cân nhắc biểu diễn **mức thay đổi** hoặc **tăng trưởng**, điều chỉnh mùa vụ, xu hướng nếu phù hợp và có giả định rõ; không áp dụng sai phép trừ cho tỷ lệ/đơn vị.
6. Nếu kiểm tra độ trễ, xác định **trước** tập lag hợp lý theo cơ chế nghiệp vụ, và kiểm định ngoài mẫu.

**Hiệu chỉnh xu hướng hoặc thêm lag không tự biến quan sát thành nhân quả.** Nếu thiếu yếu tố gây nhiễu, có nguyên nhân ngược hoặc cùng chịu thay đổi chính sách, suy luận vẫn có thể sai.

### 8.3. Cẩn trọng khi “tìm lag tối ưu”

Nếu thử 60 độ trễ, rồi chỉ công bố lag có r cao nhất, xác suất tìm được một kết quả nổi bật **do ngẫu nhiên** sẽ tăng. Đây là vấn đề **thử nhiều giả thuyết/multiple comparisons**. Nên báo phạm vi đã thử, lý do chọn lag và kiểm thử trên dữ liệu khác thời kỳ.

## 9. Ý nghĩa thống kê, bất định và ý nghĩa kinh doanh

### 9.1. Tương quan cao chưa chắc ổn định

Một hệ số r từ **năm điểm** có thể thay đổi mạnh nếu thêm hoặc bỏ một kỳ. Một hệ số r nhỏ trong dữ liệu rất lớn có thể có khoảng ước lượng hẹp nhưng **tác động thực tế** quá nhỏ để biện minh cho thay đổi ngân sách.

Cần đọc cùng:

- **n hữu hiệu:** số quan sát thực sự độc lập/hợp lệ, không đơn thuần số dòng.
- **Độ bất định:** khoảng tin cậy, sai số chuẩn hoặc phương pháp đánh giá tính ổn định phù hợp.
- **Mô hình mẫu:** nhiều điểm của cùng cửa hàng trong thời gian dài không chắc độc lập.
- **Ngoại lệ và nhóm:** một vài điểm ảnh hưởng quá mạnh hoặc có các cơ chế khác nhau.
- **Ý nghĩa kinh doanh:** chênh lệch đủ lớn để vượt chi phí, rủi ro và yêu cầu vận hành không?

### 9.2. P-value không chứng minh quan hệ nhân quả

Nếu một kiểm định đưa ra **p-value nhỏ**, nó nói về mức độ tương thích của dữ liệu với **giả thuyết thống kê và các giả định của kiểm định**, không phải “xác suất X gây ra Y”. Các kết quả liên hệ quan sát dù có p-value rất nhỏ **vẫn có thể do biến gây nhiễu**.

Tương tự, **không có ý nghĩa thống kê** không đồng nghĩa “chắc chắn không có tác động”: cỡ mẫu có thể nhỏ, dữ liệu nhiễu, chỉ số không phù hợp hoặc thiết kế không đủ độ nhạy.

**Không chọn các phân khúc, thời gian và công thức sau khi xem kết quả rồi trình bày như thể được xác định trước.** Phân tích khám phá có giá trị, nhưng nên được ghi là **khám phá giả thuyết** và cần kiểm chứng độc lập.

## 10. Từ tương quan đến giả thuyết nhân quả có thể kiểm tra

Một giả thuyết tốt không chỉ ghi “tăng X làm tăng Y”, mà làm rõ **can thiệp, đối tượng, thước đo kết quả, khung thời gian và cơ chế dự kiến**.

Ví dụ:

> Nếu tăng ưu tiên hiển thị chương trình giảm phí giao hàng cho khách đủ điều kiện trong 14 ngày, tỷ lệ đơn thanh toán trong 14 ngày có tăng so với khách không được ưu tiên hiển thị không?

Biến X ở đây là **phân bổ ưu tiên hiển thị**, không chỉ tổng chi phí chiến dịch. Biến Y là **tỷ lệ đơn thanh toán** theo định nghĩa hợp lệ; cần xác định **mỗi khách chỉ được tính một lần hay nhiều đơn**, hạn chốt, nhóm khách đủ điều kiện và chỉ số bảo vệ như biên lợi nhuận hoặc tỷ lệ hoàn đơn.

### 10.1. Viết mô hình nhân quả giả thuyết

Có thể đặt các câu hỏi:

1. Biến nào **có trước** can thiệp và ảnh hưởng cả việc nhận can thiệp lẫn kết quả?
2. Việc phân phối ưu đãi có ưu tiên khách vốn đã có khả năng mua cao?
3. Can thiệp có ảnh hưởng khách khác thông qua truyền miệng, chia sẻ mã hoặc tranh tồn kho?
4. Sự kiện nào thay đổi đồng thời cho cả nhóm can thiệp và đối chứng?
5. Có đo đúng kết quả mong muốn và đủ thời gian để hiệu ứng xuất hiện không?
6. Nếu doanh thu tăng nhưng lợi nhuận sau giảm giá giảm, quyết định có còn tốt không?

Không thể chỉ thêm một biến vào mô hình hồi quy rồi khẳng định đã xử lý hoàn toàn mọi vấn đề nhân quả.

## 11. Thử nghiệm ngẫu nhiên: cách kiểm chứng can thiệp khi khả thi

### 11.1. Tại sao A/B test khác so sánh quan sát?

Trong **thử nghiệm ngẫu nhiên có đối chứng**, các đơn vị đủ điều kiện được **gán ngẫu nhiên** vào hai phương án: **T (treatment)** và **C (control)**. Nếu ngẫu nhiên hóa thực hiện đúng, không có ảnh hưởng chéo đáng kể và đo lường nhất quán, việc phân bổ ngẫu nhiên giúp hạn chế khác biệt có hệ thống giữa hai nhóm tại thời điểm trước can thiệp.

Điều này làm cho **chênh lệch kết quả theo nhóm được gán** có cơ sở mạnh hơn để ước lượng **tác động của việc được gán can thiệp**, trong phạm vi mẫu, thời gian và giả định thiết kế. Không thể khái quát tự động cho mọi thị trường/khách hàng tương lai.

### 11.2. Ví dụ tính uplift trong thử nghiệm

Giả định 4.000 khách đủ điều kiện được gán ngẫu nhiên, mỗi nhóm có **2.000 khách**, theo dõi tỷ lệ mua trong cùng kỳ. Mỗi khách được tính tối đa một lượt mua thành công trong chỉ số nhị phân này.

| Nhóm được gán | Số khách | Khách mua | Tỷ lệ mua |
|---|---:|---:|---:|
| **T — được gán ưu đãi** | 2.000 | 260 | **13%** |
| **C — đối chứng** | 2.000 | 200 | **10%** |

~~~text
Chênh lệch tuyệt đối = 13% − 10% = 3 điểm phần trăm
Uplift tương đối = (13% − 10%) / 10% = 30%
~~~

**3 điểm phần trăm** không có nghĩa **3% tương đối**. Uplift tương đối **30%** cũng không nói tổng lợi nhuận tăng 30%.

Nếu tính một khoảng tin cậy **95% gần đúng theo chuẩn** cho chênh lệch hai tỷ lệ nhị phân độc lập, sai số chuẩn minh họa:

~~~text
SE ≈ √[ (0,13 × 0,87)/2.000 + (0,10 × 0,90)/2.000 ]
   ≈ 0,01008

Khoảng 95% gần đúng cho chênh lệch:
  0,03 ± 1,96 × 0,01008
  ≈ [0,0102 ; 0,0498]
  ≈ [1,02 ; 4,98] điểm phần trăm
~~~

Đây là **phép xấp xỉ minh họa**, không thay thế kiểm định/ước lượng chính thức trong dự án thật. Nó giả định quan sát độc lập, nhóm được đo đúng, không có vấn đề thiết kế như gán theo cụm không được xét đến hoặc xem kết quả nhiều lần mà không điều chỉnh.

### 11.3. Những điều kiện phải kiểm tra trước khi nói “có tác động”

- **Ngẫu nhiên hóa và đơn vị gán:** phân bổ theo khách, cửa hàng hay vùng; có mất cân bằng nghiêm trọng hoặc lỗi gán không?
- **Thống nhất phân tích:** phân tích theo nhóm **được gán ban đầu (intention-to-treat)** hay chỉ người thực sự nhìn thấy ưu đãi? Chỉ chọn người đã nhìn thấy có thể tạo thiên lệch.
- **Can thiệp chéo/interference:** khách nhóm C có nhận mã ưu đãi từ người nhóm T không?
- **Cùng định nghĩa kết quả:** đồng bộ điều kiện thanh toán, thời gian quan sát và cách xử lý mất dữ liệu.
- **Cỡ mẫu và lịch kết thúc:** có kế hoạch trước; tránh dừng ngay khi biểu đồ vừa “đẹp”.
- **Guardrail:** lợi nhuận, hoàn hàng, trải nghiệm khách, tải hệ thống và rủi ro vận hành.
- **Tính đại diện:** kết quả của khách đủ điều kiện trong 14 ngày có áp dụng được cho nhóm khách khác không?

Ngay với thử nghiệm tốt, khẳng định hợp lý thường là **“việc gán can thiệp trong điều kiện thử nghiệm làm thay đổi tỷ lệ mua ước tính”**, không phải “mọi quảng cáo đều làm tăng doanh thu”.

## 12. Khi không thể chạy thử nghiệm ngẫu nhiên

Nhiều quyết định BI không thể ngẫu nhiên hóa: thay đổi quy định, mở kho, tăng giá toàn thị trường hoặc tác động dài hạn. Có thể xem xét **thiết kế gần thực nghiệm**, nhưng phải công bố điều kiện và giới hạn.

| Phương pháp | Ý tưởng | Giả định/giới hạn quan trọng |
|---|---|---|
| **Difference-in-Differences (DiD)** | So **mức thay đổi trước–sau** của nhóm can thiệp với nhóm so sánh. | Xu hướng song song trong tình huống không có can thiệp; không có sự kiện đồng thời gây khác biệt không được xử lý. |
| **Interrupted Time Series** | Xem thay đổi mức/xu hướng sau mốc chính sách trong chuỗi đủ dài. | Phải xem mùa vụ, xu hướng nền, các biến cố cùng thời điểm và tự tương quan. |
| **Matching/weighting** | Tạo nhóm có đặc điểm quan sát được gần giống nhau. | Không xử lý được yếu tố gây nhiễu **không đo được** chỉ bằng matching. |
| **Regression Discontinuity** | So gần ngưỡng được áp dụng chính sách. | Ngưỡng phải có cơ chế phù hợp, không bị thao túng và đủ dữ liệu quanh ngưỡng. |
| **Instrumental Variables** | Dùng biến có liên hệ với can thiệp nhưng được giả định không ảnh hưởng trực tiếp kết quả ngoài con đường đó. | Giả định nhận dạng rất mạnh; công cụ yếu hoặc không hợp lệ dễ gây sai lệch. |

**Không có phương pháp nào tự biến dữ liệu quan sát thành một thử nghiệm ngẫu nhiên.** Cần chuyên môn phù hợp, phân tích giả định, kiểm tra độ nhạy và thận trọng khi báo cáo.

Ví dụ cho DiD: nếu nhóm triển khai tăng tỷ lệ mua từ **10% lên 15%** (+5 điểm phần trăm) còn nhóm so sánh từ **9% lên 12%** (+3 điểm phần trăm), ước lượng DiD mô tả là **+2 điểm phần trăm**. Nhưng chỉ nên diễn giải như tác động nhân quả khi **giả định xu hướng song song và các điều kiện khác** đủ tin cậy.

## 13. Triển khai phân tích trên hệ thống BI

### 13.1. Quy trình thao tác ở mức dữ liệu

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh & giả thuyết"] --> B["Chốt KPI, grain, kỳ, nhóm"]
    B --> C["Ghép dữ liệu cùng khóa/kỳ"]
    C --> D["Kiểm tra thiếu/trùng/ngoại lệ"]
    D --> E["Scatter, phân nhóm và hệ số tương quan"]
    E --> F{"Cần kết luận nhân quả?"}
    F -- "Không" --> G["Báo cáo mối liên hệ và giới hạn"]
    F -- "Có" --> H["Thiết kế thử nghiệm/đối chứng hợp lệ"]
    H --> I["Đánh giá giả định, kết quả và bất định"]
    I --> J["Khuyến nghị có điều kiện, theo dõi sau quyết định"]
~~~

Đường đi này giúp tránh lỗi phổ biến **tính r xong đưa ngay ra lệnh tăng/giảm ngân sách**.

### 13.2. Ví dụ SQL chuẩn bị dữ liệu và tính Pearson theo cửa hàng

Cú pháp ví dụ theo **PostgreSQL**, giả định hai bảng nguồn đã được chuẩn hóa:

- **fact_order:** một dòng/đơn có **order_id, store_id, paid_date, net_amount_vnd, status**.
- **fact_ad_spend:** có thể nhiều dòng chiến dịch, gồm **store_id, spend_date, spend_vnd**.
- Quy tắc đơn hợp lệ minh họa: **status = 'PAID'**; trong hệ thống thật phải dùng định nghĩa KPI đã được duyệt.
- Kỳ ở hai bảng đã quy đổi về **cùng ngày địa phương**; không dùng timestamp UTC của một phía rồi ghép trực tiếp với ngày địa phương phía kia.

~~~sql
-- Ví dụ PostgreSQL: tính tương quan mô tả theo store-day.
WITH sales_daily AS (
    SELECT
        store_id,
        paid_date AS day_key,
        SUM(net_amount_vnd) AS net_sales_vnd,
        COUNT(DISTINCT order_id) AS paid_orders
    FROM fact_order
    WHERE status = 'PAID'
    GROUP BY store_id, paid_date
),
spend_daily AS (
    SELECT
        store_id,
        spend_date AS day_key,
        SUM(spend_vnd) AS ad_spend_vnd
    FROM fact_ad_spend
    GROUP BY store_id, spend_date
),
aligned AS (
    SELECT
        s.store_id,
        s.day_key,
        s.net_sales_vnd,
        s.paid_orders,
        a.ad_spend_vnd
    FROM sales_daily AS s
    JOIN spend_daily AS a
      ON s.store_id = a.store_id
     AND s.day_key = a.day_key
)
SELECT
    store_id,
    COUNT(*) AS observed_days,
    CORR(
        net_sales_vnd::double precision,
        ad_spend_vnd::double precision
    ) AS pearson_r
FROM aligned
GROUP BY store_id
ORDER BY store_id;
~~~

**Quan trọng:** phép **INNER JOIN** trên chỉ giữ **các ngày có dữ liệu ở cả hai bảng**; đó có thể là mẫu bị chọn lệch. Trước khi dùng kết quả chính thức, cần có **bảng lịch/ngày–cửa hàng đủ điều kiện**, kiểm tra số ngày thiếu từng phía, xác minh ngày không chạy quảng cáo có chi phí **0 thực sự** hay dữ liệu chi phí chưa được gửi. Không tự dùng COALESCE(NULL, 0) để che dữ liệu thiếu. Trường **observed_days** là số cặp ngày còn lại, **không chứng minh các quan sát thời gian độc lập**.

Hàm **CORR** chỉ đo tương quan tuyến tính trong tập có giá trị phù hợp và không thay thế kiểm chứng nhân quả. SQL ở đây chỉ là ví dụ cấu trúc thao tác, không có kết quả số sẵn cho dữ liệu doanh nghiệp thật.

### 13.3. Excel, Power BI, Tableau và Looker

| Công cụ | Cách thực hành phù hợp | Điều cần kiểm soát |
|---|---|---|
| **Excel** | Bảng đã ghép theo kỳ/khóa; Scatter; CORREL; phân nhóm bằng PivotTable hoặc các cột chuẩn. | Ô lệch kỳ, công thức chỉ quét dữ liệu cũ, xử lý ô trống/0 và dữ liệu vừa refresh. |
| **Power BI** | Mô hình fact/dimension, measures KPI, biểu đồ phân tán, nhóm theo kỳ/vùng; hệ số tương quan có thể chuẩn bị ở SQL/tầng phân tích hoặc tính bằng mô hình phù hợp. | Bộ lọc tương tác, quan hệ/độ hạt, số điểm và thời điểm refresh; không lấy r một visual làm kết luận nhân quả. |
| **Tableau** | Scatter, trend lines, màu theo nhóm, phân tích phân khúc và các phép tính thích hợp; có thể tính thống kê tại nguồn. | Thứ tự filter, level of detail, xử lý NULL, đơn vị quan sát và các nhóm tổng hợp. |
| **Looker** | Explore trên mô hình được quản trị, scatter/visualization phù hợp, metric và thống kê chuẩn hóa ở warehouse khi cần. | Join fanout, mẫu số theo phân quyền, giới hạn kết quả và khác biệt giữa tính ở SQL với table calculation. |

Nếu một chỉ số tương quan được công bố theo kỳ trong dashboard, cần công bố **kỳ dữ liệu, n, bộ lọc, phương pháp, cách xử lý ngoại lệ và trạng thái kiểm tra**, không chỉ một số **r = 0,83** đứng riêng.

## 14. Trình bày phát hiện không biến nó thành nhân quả

### 14.1. Cách viết câu kết luận

| Cách viết dễ sai | Cách viết chặt chẽ hơn |
|---|---|
| “Quảng cáo làm tăng doanh số vì r = 0,90.” | “Trong năm kỳ được quan sát, chi phí quảng cáo và số đơn có tương quan Pearson r = 0,90; mẫu nhỏ và chưa kiểm soát mùa vụ, nên chưa thể kết luận tác động.” |
| “Khách nhận ưu đãi mua nhiều hơn 51,67%, chứng tỏ ưu đãi hiệu quả.” | “Tỷ lệ mua tổng thể của nhóm thấy quảng cáo cao hơn **51,67 điểm phần trăm**, nhưng thành phần tệp khách khác nhau; trong mỗi phân khúc ý định mua, nhóm này thấp hơn **5 điểm phần trăm**.” |
| “Mô hình dự báo chính xác nên tăng X sẽ tăng Y.” | “X giúp mô hình dự báo Y trong dữ liệu kiểm thử; cần thiết kế can thiệp để ước lượng tác động khi thay đổi X.” |
| “Không có ý nghĩa thống kê, chắc chắn không có tác động.” | “Dữ liệu hiện tại chưa đủ bằng chứng về tác động; cần xem khoảng bất định, cỡ mẫu và độ nhạy của thiết kế.” |
| “A/B test cho uplift 30%, doanh thu chắc chắn tăng 30%.” | “Trong thử nghiệm minh họa, tỷ lệ mua của nhóm được gán cao hơn **3 điểm phần trăm** (uplift tương đối 30%); cần kiểm tra lợi nhuận và các giả định thiết kế.” |

Đặc biệt phân biệt **%** và **điểm phần trăm**. Tỷ lệ mua từ 10% lên 13% là tăng **3 điểm phần trăm** hay **30% tương đối**, không phải hai cách nói đồng nghĩa.

### 14.2. Thông tin nên có bên cạnh biểu đồ

Một thẻ phân tích tương quan trong dashboard nên cho phép người đọc biết:

- **X và Y** được định nghĩa ra sao, đơn vị nào, có đo đồng thời hay dùng lag?
- **Một điểm** là một đơn, khách, cửa hàng–ngày hay tháng?
- Phạm vi thời gian, vùng/khách hàng, **n cặp hợp lệ** và ngày dữ liệu được chốt.
- Dùng **Pearson hay Spearman**, và điểm ngoại lệ/nhóm quan trọng.
- Có phát hiện mùa vụ, phân khúc, biến gây nhiễu hoặc đảo chiều tổng hợp không?
- Đây là **mối liên hệ mô tả** hay **ước lượng tác động từ thiết kế nghiên cứu**?
- Có cảnh báo dữ liệu thiếu, quyền truy cập, phân quyền hoặc thay đổi định nghĩa KPI không?

### 14.3. Mẫu ghi nhận một phát hiện phân tích

~~~text
ANALYSIS_ID:
Câu hỏi quyết định:
Giả thuyết liên hệ / giả thuyết nhân quả:
X (định nghĩa, đơn vị, thời điểm đo):
Y (định nghĩa, đơn vị, thời điểm đo):
Đơn vị quan sát, khóa, kỳ và phạm vi:
Nguồn và phiên bản dữ liệu / chỉ số:
N cặp quan sát, xử lý NULL/0/ngoại lệ:
Biểu đồ, phương pháp và hệ số:
Kết quả theo phân khúc và kiểm tra đảo chiều:
Biến gây nhiễu khả dĩ / vấn đề chọn mẫu:
Giả thuyết về độ trễ và thời gian:
Bất định và giới hạn:
Kết luận được phép phát biểu:
Can thiệp hoặc phép kiểm chứng tiếp theo:
Chủ sở hữu chỉ số / người duyệt nhận định:
~~~

Mục tiêu của biểu mẫu là tách **quan sát**, **diễn giải**, **giả định** và **khuyến nghị**, để cuộc họp biết đâu là bằng chứng có sẵn và đâu là điều cần thử.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Thấy r cao rồi tuyên bố quan hệ nhân quả | Đưa ra quyết định tốn kém dựa trên tương quan giả. | Viết giả thuyết can thiệp và chọn thiết kế kiểm chứng. |
| Tính trên các hàng bị join nhân đôi | Điểm quan sát và tổng tiền không còn đúng grain. | Chuẩn hóa, kiểm tra khóa và tổng trước khi tính. |
| Không xem scatter plot | Bỏ qua phi tuyến, ngoại lệ và các cụm khác nhau. | Vẽ dữ liệu, tô màu phân khúc, kiểm tra ảnh hưởng từng nhóm. |
| Chỉ đọc tỷ lệ tổng | Có thể gặp nghịch lý Simpson. | So tỷ lệ/tử số/mẫu số theo nhóm tiền can thiệp. |
| Đồng nhất “không chạy quảng cáo” với “thiếu dữ liệu quảng cáo” | Tạo nhiều điểm X = 0 giả. | Phân biệt số 0 nghiệp vụ với NULL/nguồn đến trễ. |
| So mức chi và doanh số theo tháng không kiểm soát xu hướng | Hai chuỗi tăng cùng mùa vụ tạo r cao. | So chuỗi thời gian, mùa vụ và mốc chính sách. |
| Chọn lag/phân khúc có r đẹp nhất sau hàng chục lần thử | Dễ phát hiện tín hiệu ngẫu nhiên. | Ghi số phép thử, dùng dữ liệu xác nhận độc lập. |
| Cho rằng p-value thấp chứng minh nhân quả | Che khuất confounding hoặc chọn mẫu. | Chỉ diễn giải trong thiết kế và giả định cụ thể. |
| Lấy trung bình không trọng số các tỷ lệ | Sai kết quả do mẫu số từng nhóm khác nhau. | Tính từ tổng tử số và mẫu số, hoặc chuẩn hóa trọng số minh bạch. |
| “Kiểm soát tất cả biến” trong hồi quy | Có thể điều chỉnh cả mediator/collider gây sai lệch. | Vẽ sơ đồ nguyên nhân giả thuyết, xác định vai trò biến. |
| Chỉ so người thực sự thấy ưu đãi trong A/B test | Phá vỡ tính so sánh của nhóm gán ngẫu nhiên. | Phân tích nhóm được gán ban đầu và kiểm tra tuân thủ. |
| Dùng “tăng 3%” cho thay đổi từ 10% đến 13% | Nhầm 3 điểm phần trăm với 30% tương đối. | Luôn ghi cả mức tuyệt đối, tương đối và mẫu số. |

## 16. Bài tập thực hành độc lập

**Tình huống giả định A — dữ liệu theo năm kỳ.** Một quản lý có dữ liệu X là mức đầu tư truyền thông (triệu VND) và Y là số lượt đăng ký hợp lệ (trăm lượt). Dữ liệu cùng năm kỳ, đã căn chỉnh đúng kỳ, không có bản ghi thiếu:

| Kỳ | X | Y |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 2 | 3 |
| 3 | 3 | 4 |
| 4 | 4 | 4 |
| 5 | 5 | 7 |

**Tình huống giả định B — ưu đãi và tỷ lệ mua.** Một doanh nghiệp quan sát chương trình ưu đãi nhưng **không gán nhóm ngẫu nhiên**. Đánh giá “nhu cầu cao/thấp” được thực hiện **trước chương trình**.

| Nhu cầu trước ưu đãi | Nhận ưu đãi | Không nhận ưu đãi |
|---|---:|---:|
| **Cao** | 36 mua / 40 khách | 18 mua / 20 khách |
| **Thấp** | 4 mua / 20 khách | 12 mua / 60 khách |

**Yêu cầu:**

1. Với A: tính trung bình X, trung bình Y và Pearson r (có thể dùng bảng độ lệch hoặc Excel CORREL).
2. Phát biểu **một kết luận được phép** và **hai kết luận không được phép** từ hệ số r này.
3. Với B: tính tỷ lệ mua **trong mỗi phân khúc**, rồi tính tỷ lệ mua **gộp** cho nhóm nhận và không nhận ưu đãi.
4. Tại sao có thể xuất hiện chênh lệch tổng dù tỷ lệ trong từng phân khúc giống nhau? Dùng cơ cấu chuẩn **50% cao – 50% thấp** để tính tỷ lệ chuẩn hóa cho cả hai nhóm.
5. Đề xuất cách kiểm tra **tác động nhân quả** của ưu đãi nếu doanh nghiệp có thể gán ngẫu nhiên; chỉ rõ biến kết quả, đơn vị gán, kỳ theo dõi và hai chỉ số bảo vệ.
6. Viết một đoạn kết luận 2–3 câu cho dashboard, tránh từ “gây ra” hoặc “làm tăng” khi chỉ có số liệu quan sát.

### Gợi ý tự đối chiếu

**Câu 1:** X trung bình **3**, Y trung bình **4**. Độ lệch X là **−2, −1, 0, 1, 2**; độ lệch Y là **−2, −1, 0, 0, 3**. Tổng tích độ lệch = **11**, tổng bình phương độ lệch X = **10**, Y = **14**:

~~~text
r = 11 / √(10 × 14) = 11 / √140 ≈ 0,9297
~~~

**Câu 2:** Có thể nói **“Trong năm kỳ quan sát, X và Y có tương quan tuyến tính dương cao (r ≈ 0,93)”**. Chưa thể nói **“Đầu tư thêm 1 triệu chắc chắn tạo thêm N lượt đăng ký”** hoặc **“chiến dịch là nguyên nhân làm lượt đăng ký tăng”**; số kỳ ít và có thể tồn tại xu hướng hoặc biến gây nhiễu.

**Câu 3:** Trong nhóm nhu cầu cao, tỷ lệ mua **cả hai phía đều 90%** (36/40 và 18/20). Nhóm nhu cầu thấp, **cả hai phía đều 20%** (4/20 và 12/60). Nhưng khi gộp:

~~~text
Nhận ưu đãi:        (36 + 4)/(40 + 20) = 40/60 ≈ 66,67%
Không nhận ưu đãi:  (18 + 12)/(20 + 60) = 30/80 = 37,50%
Chênh lệch tổng:   ≈ +29,17 điểm phần trăm
~~~

**Câu 4:** Nhóm nhận ưu đãi có nhiều khách nhu cầu cao hơn theo tỷ trọng, nên tỷ lệ tổng cao dù trong từng phân khúc **không có khác biệt quan sát**. Chuẩn hóa hai phía về cơ cấu **50% cao, 50% thấp**:

~~~text
50% × 90% + 50% × 20% = 55%  (cho cả hai phía)
Chênh lệch chuẩn hóa = 0 điểm phần trăm
~~~

Đây vẫn chỉ là **mô tả đã chuẩn hóa theo một biến**, không chứng minh tác động thật bằng 0 nếu tồn tại yếu tố khác.

**Câu 5:** Gợi ý A/B test phân bổ ngẫu nhiên **khách đủ điều kiện** trước thời điểm gửi, theo dõi **khách có ít nhất một đơn thanh toán hợp lệ trong 14 ngày / khách được gán**, theo đúng nhóm gán ban đầu. Hai guardrail có thể là **biên lợi nhuận sau ưu đãi** và **tỷ lệ hoàn/hủy đơn**, với định nghĩa kỳ, mẫu số và quyền đo rõ ràng.

**Câu 6:** Ví dụ: “Trong dữ liệu quan sát, nhóm nhận ưu đãi có tỷ lệ mua 66,67% so với 37,50% ở nhóm không nhận. Tuy nhiên, hai nhóm khác nhau về cơ cấu nhu cầu; trong từng phân khúc nhu cầu, tỷ lệ mua bằng nhau. Kết quả hiện tại **chưa đủ để kết luận ưu đãi có tác động**, nên cần thử nghiệm ngẫu nhiên hoặc phương pháp kiểm chứng phù hợp.”

## 17. Checklist trước khi công bố phân tích tương quan

- [ ] Câu hỏi kinh doanh và quyết định cần hỗ trợ đã được nêu rõ.
- [ ] X, Y, đơn vị, thời gian và một điểm quan sát đã được định nghĩa minh bạch.
- [ ] Dữ liệu ghép đúng khóa/độ hạt, không bị join nhân dòng hoặc lệch kỳ.
- [ ] NULL, số 0, dữ liệu đến muộn và trạng thái chưa chốt được xử lý theo quy tắc.
- [ ] Đã vẽ scatter và xem ngoại lệ, xu hướng, hình dạng/nhóm dữ liệu trước khi đọc r.
- [ ] Chọn Pearson/Spearman phù hợp; báo n và phạm vi ước lượng.
- [ ] Đã xem khác biệt theo phân khúc, tử số/mẫu số và khả năng đảo chiều Simpson.
- [ ] Đã xem mùa vụ, nguyên nhân ngược, biến gây nhiễu, lựa chọn mẫu và độ trễ.
- [ ] Kết luận có phân biệt **mối liên hệ**, **dự báo** và **tác động nhân quả**.
- [ ] Nếu đưa khuyến nghị can thiệp, có kế hoạch thử nghiệm/thiết kế so sánh đủ tin cậy.
- [ ] Không nhầm phần trăm với điểm phần trăm; không diễn giải p-value như xác suất có nhân quả.
- [ ] Có thông tin về phiên bản KPI, nguồn, thời điểm cập nhật và người sở hữu nhận định.
- [ ] Mọi giới hạn/giả định được trình bày ngay cạnh kết luận quan trọng.
- [ ] Người dùng biết **điều gì đã được quan sát** và **điều gì vẫn cần kiểm chứng**.

**Ghi nhớ:** Tương quan là công cụ rất hữu ích để **phát hiện tín hiệu và tạo giả thuyết**, nhưng không tự chứng minh nguyên nhân. Một quyết định BI có trách nhiệm phải kiểm soát **độ hạt, chất lượng dữ liệu, phân khúc, biến gây nhiễu và bất định**; chỉ đưa ra khẳng định tác động khi thiết kế kiểm chứng và các giả định hỗ trợ điều đó.
