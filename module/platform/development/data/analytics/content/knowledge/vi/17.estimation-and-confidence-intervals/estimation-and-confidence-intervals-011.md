# Kết nối độ chính xác ước lượng với mức độ chắc chắn khi ra quyết định

Một con số tăng trưởng có thể hấp dẫn: “Phiên bản mới giúp tỷ lệ chuyển đổi tăng **1,6 điểm phần trăm**.” Nhưng để ra quyết định triển khai, người phụ trách còn cần biết: **ước lượng ấy chính xác tới đâu, điều kiện nào khiến lợi ích thực tế đủ bù chi phí, và những nguồn sai lệch nào chưa được bao gồm trong khoảng tin cậy?**

Trong **DATA_ANALYTICS**, nhiệm vụ không dừng ở việc tính trung bình, tỷ lệ hoặc chạy kiểm định. Người phân tích cần chuyển câu hỏi kinh doanh thành kế hoạch đo lường; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo; rồi đưa ra **khuyến nghị có căn cứ cùng giới hạn của bằng chứng**. Bài thuộc chương **Ước lượng và khoảng tin cậy** tập trung vào cầu nối giữa **ước lượng thống kê** và **quy tắc quyết định**.

Bài sử dụng một thí nghiệm giả định để trả lời câu hỏi: **“Khi ước lượng điểm có vẻ tốt nhưng khoảng tin cậy vẫn chứa các kết quả không đủ lợi ích kinh tế, chúng ta nên diễn giải và quyết định thế nào?”**

> **Phạm vi:** mọi số liệu A/B, chi phí, mức đóng góp và thời gian bên dưới là **dữ liệu minh họa tự tạo**, không phải kết quả thử nghiệm hay chính sách của doanh nghiệp thật. Các quyết định trong bài là quy tắc mô phỏng để học phương pháp, không phải khuyến nghị triển khai một tính năng có thật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **độ chính xác (precision)** với **độ đúng/thiên lệch (accuracy/bias)** của một ước lượng.
2. Nêu đúng ý nghĩa của **ước lượng điểm, sai số chuẩn, biên sai số và khoảng tin cậy 95%** trong cách tiếp cận tần suất.
3. Tính và diễn giải khoảng tin cậy gần đúng cho **chênh lệch hai tỷ lệ** khi các giả định thích hợp.
4. Biến KPI thành **lợi ích kinh tế ròng** và tính **ngưỡng cải thiện tối thiểu để hòa vốn**.
5. Đối chiếu **ước lượng điểm** và **toàn bộ khoảng giá trị hợp lý** với ngưỡng ra quyết định, không chỉ kiểm tra dấu dương/âm.
6. Hiểu ảnh hưởng của **cỡ mẫu, độ biến thiên, mức tin cậy, nhiều lần xem dữ liệu và nhiều phép so sánh** tới bất định.
7. Nhận diện những rủi ro **không được phản ánh trong CI thông thường**: chọn mẫu lệch, đo lường sai, sự phụ thuộc, chi phí không chắc chắn và khả năng áp dụng cho người dùng tương lai.
8. Viết mã pandas/NumPy tự chứa, có phép đối soát và bảng quyết định minh bạch.
9. Trình bày khuyến nghị dạng **triển khai có điều kiện / chưa đủ bằng chứng / không đạt tiêu chí** theo quy tắc đã công bố.

## 2. Ba câu hỏi phải tách riêng trước khi quyết định

| Câu hỏi | Công cụ hoặc bằng chứng chính | Điều **không được** kết luận chỉ từ đó |
| --- | --- | --- |
| **Ước lượng trung tâm là bao nhiêu?** | Ước lượng điểm như \(\hat p\), \(\hat\Delta\) | Tham số thật đúng bằng con số mẫu |
| **Ước lượng dao động bao nhiêu do lấy mẫu?** | Thiết kế lấy mẫu/ngẫu nhiên hóa, sai số chuẩn, CI | Không có sai lệch nguồn, đo lường hay thiên lệch |
| **Kết quả nào đủ tốt cho kinh doanh?** | Ngưỡng lợi ích ròng, chi phí, mức chấp nhận rủi ro, khả năng vận hành | Có ý nghĩa thống kê thì chắc chắn có lợi kinh tế |

Một khoảng tin cậy rất hẹp có thể được tính từ dữ liệu **bị chọn lệch** và vì thế cho cảm giác chắc chắn sai. Một ước lượng **chưa thật chính xác** vẫn có thể hỗ trợ hành động phù hợp nếu giá trị kỳ vọng lớn, rủi ro giới hạn, hành động có thể đảo ngược và chính sách đã chấp nhận mức bất định đó. Không có quy tắc “CI hẹp thì triển khai” áp dụng cho mọi tình huống.

### Thuật ngữ cần thống nhất

- **Estimand:** đại lượng của tổng thể mà ta muốn biết, ví dụ chênh lệch tỷ lệ chuyển đổi thật giữa treatment và control trong đối tượng mục tiêu.
- **Estimator:** quy tắc tính từ mẫu, ví dụ \(\hat p_T-\hat p_C\).
- **Estimate:** giá trị cụ thể tính được từ dữ liệu, ví dụ \(+0{,}016\).
- **Standard error (SE):** độ lệch chuẩn của phân phối lấy mẫu của một estimator theo mô hình/thiết kế giả định; không phải độ lệch chuẩn của giá trị outcome từng người.
- **Confidence interval (CI):** khoảng được tạo theo một thủ tục có mức bao phủ danh nghĩa, ví dụ 95%, khi các giả định đúng.
- **Decision threshold:** mức hiệu quả tối thiểu để một phương án đủ giá trị kinh doanh; có thể khác 0.
- **Expected utility / loss:** lợi ích hoặc tổn thất dự kiến dưới các kết quả có thể xảy ra, cần mô hình và các giả định riêng nếu muốn tối ưu quyết định.

## 3. Tình huống xuyên suốt: một thí nghiệm A/B giả định

Giả sử nhóm sản phẩm thử một thay đổi quy trình đặt thuê. Khách đủ điều kiện được **phân bổ ngẫu nhiên theo khách hàng**, mỗi người chỉ xuất hiện một lần trong phép tính dưới đây, sang:

- **Control (C):** quy trình hiện tại.
- **Treatment (T):** quy trình đề xuất.

Cửa sổ thí nghiệm minh họa là **01–14/11/2026**, áp dụng cùng quy tắc ghi nhận và độ chín chuyển đổi cho cả hai nhánh. Outcome là **cờ nhị phân có ít nhất một booking confirmed trong cửa sổ định trước**, không phải số booking hay số phiên. Kết quả giả định:

| Nhóm | Khách đủ điều kiện `n` | Khách có booking confirmed `c` | Tỷ lệ `p̂=c/n` |
| --- | ---: | ---: | ---: |
| Control | **4.000** | **400** | **10,00%** |
| Treatment | **4.000** | **464** | **11,60%** |
| **Tổng** | **8.000** | **864** | **10,80%** trong toàn bộ người tham gia |

**Lưu ý về mẫu:** các con số mô tả 8.000 khách trong thí nghiệm, **không phải 8.000 booking**. Ở đây tạm giả định từng khách được randomize độc lập, hai nhánh không can thiệp lẫn nhau, trạng thái chuyển đổi được đo đúng, phân bổ và phạm vi phân tích đã chốt, không có mất dữ liệu hoặc xem kết quả lặp lại để dừng sớm. Những giả định ấy phải được kiểm chứng trong thí nghiệm thực tế.

### 3.1. Đại lượng cần ước lượng

Gọi \(p_T\) và \(p_C\) là **tỷ lệ chuyển đổi ở cấp khách hàng** trong đối tượng và điều kiện vận hành của thí nghiệm, dưới treatment/control. Định nghĩa chênh lệch:

\[
\Delta=p_T-p_C.
\]

Ước lượng điểm:

\[
\hat\Delta=\hat p_T-\hat p_C
=\frac{464}{4000}-\frac{400}{4000}
=0{,}116-0{,}100
=\boxed{+0{,}016}.
\]

Với đơn vị dễ đọc:

\[
\boxed{\hat\Delta=+1{,}60\text{ điểm phần trăm (pp)}}.
\]

Tăng tương đối so với control:

\[
\frac{0{,}116-0{,}100}{0{,}100}\times100\%
=\boxed{+16{,}0\%}.
\]

**+1,60 pp khác +1,60% tương đối**. Phải nêu rõ chiều `Treatment − Control` và mẫu số của relative lift là **tỷ lệ control 10%**.

### 3.2. Chênh lệch có ý nghĩa kinh doanh nào?

Ngoài tỷ lệ chuyển đổi, nhóm kinh doanh đưa ra **hai giả định minh họa** cho việc mở rộng treatment:

1. Mỗi **booking confirmed bổ sung thực sự do thay đổi tạo ra** mang lại **200.000 VND lãi đóng góp ròng biến đổi** trước khoản chi phí tăng thêm của tính năng đang xét. Đây là giả định giá trị biên, không phải giá trị booking thô.
2. Vận hành treatment tạo **2.000.000 VND chi phí tăng thêm cho mỗi 1.000 khách đủ điều kiện** khi triển khai, chưa xét chi phí cố định, rủi ro vận hành, hoàn/hủy phát sinh hoặc ảnh hưởng dài hạn.

Điều kiện hòa vốn của treatment có thể khác điều kiện **\(\Delta>0\)**. Vì thế, một CI dương không phải tự động là căn cứ triển khai nếu chi phí cần tỷ lệ cải thiện vượt một ngưỡng dương.

## 4. Tính độ chính xác của chênh lệch tỷ lệ

### 4.1. Ước lượng SE cho hai tỷ lệ độc lập

Trong ví dụ, mỗi khách có outcome nhị phân và hai nhóm độc lập theo đơn vị được randomize. Với cỡ mẫu đủ lớn và mô hình gần đúng nhị thức không có sự phụ thuộc chưa xử lý:

\[
\widehat{SE}(\hat\Delta)
=\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Thay số:

\[
\widehat{SE}(\hat\Delta)
=\sqrt{
\frac{0{,}116\times0{,}884}{4000}
+\frac{0{,}10\times0{,}90}{4000}
}
=\sqrt{0{,}000048136}
\approx\boxed{0{,}006938}.
\]

Tức SE xấp xỉ **0,694 điểm phần trăm**. Đây là sai số chuẩn của **chênh lệch hai tỷ lệ**, không phải sai số chuẩn của một nhánh riêng lẻ.

**Giới hạn công thức:** nếu randomize theo cụm, cùng khách lặp nhiều phiên, các quan sát phụ thuộc, có phân tầng/phân cụm hoặc weighting phức tạp, **không thể áp dụng nguyên xi** công thức này rồi coi CI hợp lệ. Cần phương sai/phân tích phù hợp với đơn vị ngẫu nhiên hóa và thiết kế.

### 4.2. Khoảng tin cậy 95% gần đúng

Với xấp xỉ chuẩn hai phía và một so sánh đã định trước, dùng:

\[
CI_{95\%}(\Delta)\approx
\hat\Delta\pm1{,}96\,\widehat{SE}(\hat\Delta).
\]

Biên sai số xấp xỉ:

\[
ME=1{,}96\times0{,}006938
\approx0{,}013598.
\]

Vì vậy:

\[
CI_{95\%}
\approx0{,}016\pm0{,}013598
=\boxed{[0{,}00240;\ 0{,}02960]}.
\]

Hay biểu diễn theo điểm phần trăm:

\[
\boxed{CI_{95\%}\approx[+0{,}24;\ +2{,}96]\text{ pp}}.
\]

**Đây là khoảng Wald gần đúng** dành cho trường hợp hai tỷ lệ với cỡ mẫu lớn, không phải công thức tối ưu cho mọi xác suất/cỡ mẫu. Với số thành công ít, tỷ lệ gần 0/1 hoặc mẫu rất nhỏ, có thể cần phương pháp khác cho chênh tỷ lệ, ví dụ họ phương pháp dựa trên score/Newcombe hoặc kỹ thuật thích hợp với thiết kế.

### 4.3. Diễn giải đúng 95% confidence

Diễn giải theo **tần suất**:

> Nếu lặp lại quy trình lấy mẫu/ngẫu nhiên hóa và tạo CI theo cùng một thủ tục rất nhiều lần trong các điều kiện của mô hình, khoảng **95% các khoảng tạo ra sẽ bao phủ tham số \(\Delta\) cố định**.

Không diễn giải rằng “có 95% xác suất \(\Delta\) thật nằm trong chính khoảng vừa tính”, vì điều đó đòi cách tiếp cận xác suất khác và mô hình/tiên nghiệm khác. CI cũng **không bảo đảm** khoảng cụ thể này chứa tham số, và không phải khoảng chứa 95% các chênh lệch ở từng khách hàng.

Một câu đúng trong báo cáo thực hành:

> Ước lượng chênh lệch tỷ lệ chuyển đổi treatment − control là **+1,60 pp**, CI 95% gần đúng **+0,24 đến +2,96 pp**, theo giả định hai nhóm gồm khách hàng độc lập, dữ liệu hoàn chỉnh và thủ tục phân tích đã chốt.

## 5. Độ chính xác không đồng nghĩa độ đúng

Một kết quả **precision cao** nghĩa là phương pháp, khi áp dụng lặp lại dưới giả định, có biến động lấy mẫu tương đối nhỏ. Nhưng **accuracy** còn đòi ước lượng không bị lệch hệ thống so với đại lượng cần biết.

| Tình huống | SE/CI nhìn có thể thế nào? | Vấn đề thật |
| --- | --- | --- |
| 4.000 khách mỗi nhánh, phân bổ và đo lường đúng | CI phản ánh biến động lấy mẫu theo mô hình | Vẫn chưa nói về chi phí và mở rộng |
| 40.000 khách mỗi nhánh nhưng hệ thống ghi thiếu booking treatment | CI có thể rất hẹp | **Sai lệch đo lường** không tự biến mất khi tăng mẫu |
| Một khách có 10 phiên nhưng bị tính 10 quan sát độc lập | SE có thể nhỏ giả tạo | **Sai đơn vị ngẫu nhiên hóa/phụ thuộc** |
| Chỉ có những người chủ động trả lời khảo sát | CI có thể hẹp theo một mô hình giả định | **Thiên lệch chọn mẫu/không phản hồi** |
| Hai nhánh có thời gian theo dõi chuyển đổi khác nhau | CI có thể “chắc” | **Sai định nghĩa outcome/cửa sổ đo** |
| Đo 20 chỉ số rồi chỉ công bố chỉ số có CI không chứa 0 | CI danh nghĩa không còn diễn giải như một phép kiểm tra duy nhất | **Chọn lọc và đa kiểm định** |

**Kết luận:** tăng dữ liệu chủ yếu có thể giúp giảm **sai số ngẫu nhiên**, không phải thuốc chữa **bias**. Một nhóm phân tích cần kiểm tra cả **thiết kế, chất lượng dữ liệu và mô hình** trước khi dùng CI như bằng chứng.

## 6. Dịch chênh tỷ lệ sang lợi ích kinh doanh ròng

Một quyết định triển khai cần ít nhất một **ngưỡng lợi ích tối thiểu**. Với các giả định trong bài, xét quy mô **1.000 khách đủ điều kiện**:

- Mỗi khách có mức cải thiện chuyển đổi \(\Delta\) tính trên xác suất.
- Số booking confirmed bổ sung kỳ vọng theo mô hình = \(1000\times\Delta\).
- Lãi đóng góp biên mỗi booking bổ sung = \(m=200.000\) VND.
- Chi phí treatment tăng thêm trên mỗi 1.000 khách = \(k=2.000.000\) VND.

Lợi ích ròng tăng thêm theo mô hình:

\[
\boxed{
B(\Delta)=1000\times\Delta\times m-k
}.
\]

### 6.1. Ngưỡng hòa vốn

Điều kiện \(B(\Delta)>0\):

\[
1000\times\Delta\times200.000-2.000.000>0.
\]

Suy ra:

\[
\Delta>
\frac{2.000.000}{1000\times200.000}
=0{,}01.
\]

Vậy **ngưỡng hòa vốn là \(\Delta^*=+1{,}00\) điểm phần trăm**. Nếu chính sách yêu cầu *ít nhất hòa vốn* thì dùng \(\Delta\ge\Delta^*\); nếu yêu cầu lợi ích ròng **dương** thì dùng dấu lớn hơn. Bài chọn quy tắc **vượt ngưỡng** để triển khai thận trọng.

**Giới hạn kinh tế:** công thức dùng **lãi đóng góp biên cố định trên mỗi chuyển đổi tăng thêm**, không tính chi phí cố định, tác động giá trị booking của những người vốn đã chuyển đổi, ngoại tác, hoàn tiền hay sự bão hòa khi mở rộng. Nếu những yếu tố này đáng kể, phải đưa vào mô hình trước khi sử dụng threshold.

### 6.2. Kỳ vọng theo ước lượng điểm

Với \(\hat\Delta=0{,}016\):

\[
1000\times0{,}016=16
\text{ chuyển đổi bổ sung trên 1.000 khách}.
\]

Lợi ích ròng dự báo theo ước lượng điểm:

\[
\widehat B
=16\times200.000-2.000.000
=\boxed{+1.200.000\text{ VND/1.000 khách}}.
\]

Nếu chỉ nhìn **ước lượng điểm**, treatment vượt hòa vốn khoảng **+0,60 pp**.

Nhưng một con số điểm không thể hiện độ rộng của những kết quả còn phù hợp với dữ liệu lấy mẫu.

### 6.3. Chuyển CI sang khoảng cho lợi ích ròng

Vì \(B(\Delta)\) là phép biến đổi **tuyến tính tăng** theo \(\Delta\) với \(m>0\) và \(k\) cố định, ta có thể **biến đổi hai đầu CI của \(\Delta\)** qua cùng hàm để nhận CI gần đúng tương ứng cho đại lượng \(B\), **nếu các giả định kinh tế được coi là cố định và chính xác**.

| Kịch bản dựa vào chênh tỷ lệ | \(\Delta\) | Chuyển đổi bổ sung/1.000 khách | Lợi ích ròng/1.000 khách |
| --- | ---: | ---: | ---: |
| **Đầu dưới CI 95%** | **+0,24 pp** | khoảng **2,4** | khoảng **−1.520.000 VND** |
| **Ước lượng điểm** | **+1,60 pp** | **16,0** | **+1.200.000 VND** |
| **Đầu trên CI 95%** | **+2,96 pp** | khoảng **29,6** | khoảng **+3.920.000 VND** |

Các giá trị ở đầu CI đã **làm tròn** để hiển thị. Trong mã thực hành sẽ dùng các giá trị chưa làm tròn. **2,4 booking bổ sung** không có nghĩa trong thực tế tồn tại 0,4 booking; đó là **giá trị kỳ vọng trên 1.000 khách** theo một hiệu ứng tỷ lệ giả định.

**Kết luận chính:** khoảng lợi ích ròng chuyển đổi từ CI có cả **giá trị âm và dương**, bởi vì ngưỡng **+1,00 pp** nằm bên trong CI **[+0,24; +2,96] pp**. Chưa có đủ độ chính xác để nói treatment **vượt ngưỡng kinh tế một cách thận trọng** theo quy tắc sử dụng toàn bộ CI này.

### 6.4. Vì sao “CI không chứa 0” chưa đủ để quyết định triển khai?

Khoảng CI 95% cho \(\Delta\) ở ví dụ nằm **trên 0**. Dưới điều kiện của phép ước lượng và kiểm định đã định trước, dữ liệu cung cấp bằng chứng về **chênh lệch dương** ở mức danh nghĩa tương ứng.

Nhưng bài toán kinh tế hỏi **\(\Delta>+1{,}00\text{ pp}\)**, không phải chỉ \(\Delta>0\). CI **còn chứa các giá trị 0,24–1,00 pp**, tức các mức tăng có thể **không đủ bù 2 triệu VND chi phí**. Do đó, một quyết định chỉ dựa trên việc “có ý nghĩa thống kê so với 0” sẽ trả lời **sai câu hỏi kinh doanh**.

## 7. Gắn khoảng tin cậy với quy tắc quyết định minh bạch

Nếu tổ chức muốn sử dụng một quy tắc **thận trọng và đã xác định trước** dựa trên CI hai phía 95%, có thể mô tả:

| Kết quả so với ngưỡng lợi ích \(\Delta^*\) | Trạng thái theo quy tắc bảo thủ | Ý nghĩa |
| --- | --- | --- |
| **Cận dưới CI > \(\Delta^*\)** | **Đạt điều kiện để xem xét triển khai** | Toàn bộ CI nằm trên ngưỡng kinh tế |
| **Cận trên CI < \(\Delta^*\)** | **Chưa đạt; cân nhắc không triển khai** | Toàn bộ CI nằm dưới ngưỡng kinh tế |
| **CI chứa \(\Delta^*\)** | **Chưa đủ phân giải để chốt theo quy tắc CI** | Còn cả kết quả đủ và không đủ lợi ích |

Đây là **quy tắc kinh doanh tự đặt** dựa trên khoảng tin cậy, **không phải tính chất tự động của CI** và không đảm bảo quyết định đúng trong từng trường hợp. Vì dùng **cận dưới của CI hai phía 95%**, ngưỡng bảo thủ này không được đồng nhất với mọi quy tắc kiểm định một phía 5%; hai phương pháp có tiêu chuẩn khác nhau.

### Áp dụng cho ví dụ

- Cận dưới: **+0,24 pp**.
- Ngưỡng hòa vốn: **+1,00 pp**.
- Cận trên: **+2,96 pp**.

Vì \(0{,}24<1{,}00<2{,}96\), kết quả là:

**“Chưa đủ bằng chứng để xác nhận treatment vượt ngưỡng lợi ích ròng theo quy tắc CI 95% đã đặt ra; cần kiểm tra tính đúng của dữ liệu và cân nhắc thu thập thêm bằng chứng hoặc thí điểm kiểm soát rủi ro.”**

**Không có nghĩa** treatment chắc chắn không có lợi. Cũng **không có nghĩa** phải tiếp tục thí nghiệm vô thời hạn. Quyết định có thể phụ thuộc thêm vào chi phí nghiên cứu tiếp, khả năng quay lui, giá trị học hỏi, hậu quả của quyết định sai và ràng buộc vận hành.

### 7.1. Nguy cơ quyết định sai theo hai hướng

- **Triển khai khi hiệu ứng thật không đủ bù chi phí:** có thể gây tổn thất kinh tế, trải nghiệm khách kém hoặc phân bổ ngân sách sai.
- **Không triển khai khi hiệu ứng thật đủ tốt:** có thể bỏ lỡ lợi ích, kéo dài thời gian chờ và để lỡ cơ hội thị trường.

Một quy tắc rất bảo thủ có thể giảm một loại rủi ro nhưng tăng loại còn lại. **Mức chắc chắn cần có không thể do thống kê tự quyết định**; tổ chức phải cân đối thiệt hại của hai loại sai lầm và chi phí thu thập thêm dữ liệu.

### 7.2. Một cách tiếp cận khác: xác suất quyết định theo Bayes

Nếu câu hỏi thực sự là **“xác suất \(\Delta>\Delta^*\) bằng bao nhiêu khi đã thấy dữ liệu?”**, có thể dùng một **mô hình Bayesian** với tiên nghiệm, likelihood và giả định phù hợp để tính phân phối hậu nghiệm rồi đánh giá:

\[
P(\Delta>\Delta^*\mid\text{data, model, prior}).
\]

Đây **không phải** phép diễn giải lại CI tần suất. Một khoảng hậu nghiệm (*credible interval*) có diễn giải khác CI, và kết quả phụ thuộc mô hình/tiên nghiệm. Bài này **không gán một xác suất hậu nghiệm cụ thể** vì chưa định nghĩa tiên nghiệm và mô hình đầy đủ.

Trong cả hai cách tiếp cận, số liệu kinh tế và rủi ro không đo được vẫn cần phân tích riêng.

## 8. Tăng cỡ mẫu có giúp quyết định chắc hơn không?

Trong công thức SE cho hai tỷ lệ độc lập, nếu tỷ lệ và cơ chế biến động được giữ tương tự nhưng **cỡ mẫu mỗi nhánh tăng**, độ rộng CI thường giảm xấp xỉ theo **nghịch đảo căn bậc hai của cỡ mẫu**:

\[
SE\propto\frac1{\sqrt n}.
\]

Nếu nhân cỡ mẫu mỗi nhánh lên **10 lần**, SE sẽ xấp xỉ giảm theo hệ số \(1/\sqrt{10}\), khi các tỷ lệ quan sát giả định giữ giống nhau.

### 8.1. Kịch bản minh họa có 40.000 khách/nhánh

**Đây không phải dữ liệu mới thực sự thu thập được.** Để minh họa riêng hiệu ứng cỡ mẫu, giả sử:

| Nhóm | Số khách | Số converted giả định | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Control | 40.000 | 4.000 | 10,00% |
| Treatment | 40.000 | 4.640 | 11,60% |

Ước lượng điểm vẫn **+1,60 pp**, nhưng:

\[
SE_{\text{large}}
=\sqrt{
\frac{0{,}116\times0{,}884}{40000}
+\frac{0{,}10\times0{,}90}{40000}
}
\approx0{,}002194.
\]

CI hai phía 95%:

\[
0{,}016\pm1{,}96\times0{,}002194
\approx[0{,}01170;\ 0{,}02030],
\]

tức khoảng **[+1,17; +2,03] pp**. Trong kịch bản **giữ cùng tỷ lệ ước lượng** này, toàn bộ CI nằm trên ngưỡng **+1,00 pp**, nên vượt quy tắc cận dưới thận trọng.

**Không được suy ra** rằng cứ thu thêm 36.000 khách/nhánh thì chắc chắn nhận cùng tỷ lệ 10% và 11,6% hoặc sẽ đạt ngưỡng. Khi lấy mẫu tiếp, **ước lượng điểm cũng dao động**; thiết kế có thể gặp thay đổi người dùng, chiến dịch, tracking hoặc thời gian. Con số 40.000 chỉ là phép so sánh **độ rộng kỳ vọng của CI tại cùng tham số giả định**, không phải lời hứa về kết quả.

### 8.2. Kích thước mẫu và biên sai số mục tiêu

Giả sử lập kế hoạch muốn **nửa độ rộng CI khoảng 0,50 pp**, tức \(h=0{,}005\), hai nhánh cân bằng. Dùng tỷ lệ giả định \(p_C\approx0{,}10\), \(p_T\approx0{,}116\):

\[
h\approx1{,}96\sqrt{
\frac{p_T(1-p_T)+p_C(1-p_C)}{n}
}.
\]

Giải gần đúng cho \(n\) **mỗi nhánh**:

\[
n\approx
\frac{1{,}96^2\,[p_T(1-p_T)+p_C(1-p_C)]}{0{,}005^2}
\approx29.586.
\]

Làm tròn **lên** để lập kế hoạch sẽ cần khoảng **29.587 khách mỗi nhánh** dưới những giả định này. Đây là **kế hoạch về độ chính xác**, **chưa phải** tính cỡ mẫu theo **power** của một phép kiểm định hoặc thiết kế tuần tự. Khi chốt thí nghiệm thật phải xét tiếp attrition, cụm, multiple testing, tính mùa vụ, feasibility và số người đủ điều kiện.

### 8.3. Mức tin cậy cao hơn thì khoảng rộng hơn

Giữ nguyên dữ liệu và cách tính chuẩn:

| Mức tin cậy danh nghĩa hai phía | Hệ số z xấp xỉ | Khoảng cho \(\Delta\), tính theo pp |
| --- | ---: | --- |
| 90% | 1,645 | **[+0,46; +2,74] pp** |
| 95% | 1,960 | **[+0,24; +2,96] pp** |
| 99% | 2,576 | **[−0,19; +3,39] pp** |

Mức bao phủ danh nghĩa cao hơn đòi **khoảng rộng hơn** khi dữ liệu giữ nguyên. Không được chọn 90%, 95% hay 99% **sau khi nhìn khoảng nào đạt ngưỡng kinh doanh**; cần nêu quy tắc từ kế hoạch phân tích.

## 9. Những bất định mà CI tỷ lệ không tự bao gồm

Một kết quả có CI từ dữ liệu đúng khuôn mẫu vẫn có thể yếu khi áp dụng cho quyết định thực tế.

### 9.1. Sai lệch đo lường và độ chín outcome

Nếu treatment làm tracking event confirmed thay đổi, **chênh lệch đo được** có thể chứa phần do instrumentation. Nếu một booking mất thời gian xác nhận mà hai nhánh có phân bố độ trễ khác nhau, cùng cửa sổ 14 ngày có thể **không đủ chín**. Phải audit sự kiện, đối soát với nguồn booking, kiểm tra độ trễ, trạng thái, timestamp và phiên bản định nghĩa.

**SE thấp không cứu được phép đo sai.**

### 9.2. Đơn vị ngẫu nhiên hóa và phụ thuộc

Nếu randomize theo khách nhưng phân tích trên **phiên**, một khách có nhiều phiên sẽ gây phụ thuộc. Nếu randomize theo cụm địa lý/cửa hàng, người trong cùng cụm có thể tương quan. Sai số chuẩn phải phù hợp với **đơn vị ngẫu nhiên hóa, lấy mẫu và giả định về phụ thuộc**; có thể cần clustered SE, mô hình phân cấp hoặc permutation/randomization inference theo đúng thiết kế.

### 9.3. Lỗi chọn mẫu và khả năng áp dụng cho tổng thể tương lai

Một thí nghiệm có ngẫu nhiên hóa nội bộ tốt nhưng chỉ gồm khách đã đăng nhập trong một khu vực chưa chắc đại diện cho **toàn bộ người dùng tương lai**. CI chủ yếu định lượng biến động trong phạm vi mô hình/thiết kế, **không tự bao phủ sai lệch khi chuyển kết quả sang tổng thể khác**. Cần kiểm tra heterogeneity, distribution shift, cơ cấu khách và giới hạn của chính sách mở rộng.

### 9.4. Giá trị kinh tế cũng là ước lượng

Trong ví dụ, `m=200.000 VND/conversion` và `k=2.000.000 VND/1.000 khách` được coi **cố định để minh họa**. Thực tế:

- m có thể thay đổi theo kênh, loại booking, hoàn/hủy, chiết khấu và chi phí phục vụ.
- k có thể có thành phần cố định, phụ thuộc quy mô, năng lực hệ thống hoặc chi phí hỗ trợ khách.
- Treatment có thể tạo **chuyển đổi sớm hơn** nhưng không tạo ra **booking bổ sung thực sự**.
- Chênh lệch chuyển đổi có thể tăng mà giá trị đơn hoặc retention giảm.

Khoảng biến đổi từ CI của \(\Delta\) sang CI của \(B\) ở phần 6 **chỉ phản ánh bất định của \(\Delta\)** nếu m và k cố định. Nếu m và k cũng ước lượng, cần mô hình **bất định kết hợp** hoặc ít nhất phân tích kịch bản và báo rõ không phải CI tổng hợp.

### 9.5. Nhiều lần nhìn dữ liệu và nhiều metric

Nếu xem p-value/CI mỗi ngày rồi dừng khi vừa đủ đẹp, hoặc thử 20 phân khúc rồi chọn nhóm có kết quả tốt nhất, mức bao phủ của CI thông thường cho **một phép so sánh cố định** không còn tự áp dụng như trước. Cần thiết kế **sequential monitoring, alpha spending, điều chỉnh multiple comparisons hoặc phương pháp phù hợp** đã chốt từ trước. Việc trì hoãn công bố một kết quả không tốt và chỉ chọn lần chạy có kết quả đẹp cũng tạo thiên lệch chọn lọc.

## 10. Thực hành Python: từ ước lượng đến bảng quyết định

Đoạn mã sau dùng Python, pandas và NumPy, tự tạo **hai dòng số liệu tổng hợp**; không cần file nguồn hoặc thư viện ngoài. Các phép kiểm thử nhằm giúp người học đối soát công thức. **Trong bước soạn Markdown này không chạy Python hay Content QA STEP 6**; người học cần tự chạy trong notebook và xác minh khi học.

### Ô 1 — Tạo bảng thí nghiệm và kiểm tra phạm vi

~~~python
import numpy as np
import pandas as pd

experiment = pd.DataFrame(
    [
        ("control", 4000, 400),
        ("treatment", 4000, 464),
    ],
    columns=["group", "n_users", "n_converted"],
)

assert experiment.shape == (2, 3)
assert experiment["group"].is_unique
assert set(experiment["group"]) == {"control", "treatment"}
assert experiment["n_users"].gt(0).all()
assert experiment["n_converted"].ge(0).all()
assert (
    experiment["n_converted"] <= experiment["n_users"]
).all()
assert experiment[["n_users", "n_converted"]].notna().all().all()

experiment["rate"] = (
    experiment["n_converted"] / experiment["n_users"]
)
experiment = experiment.set_index("group")

np.testing.assert_allclose(
    experiment.loc[["control", "treatment"], "rate"],
    [0.10, 0.116],
)
print(experiment)
~~~

**Grain của bảng:** một hàng trên mỗi **nhánh**, được tổng hợp từ khách. Không thể kiểm tra trùng `user_id` bằng bảng này; trong thí nghiệm thực, trước khi tổng hợp phải xác nhận một khách chỉ thuộc một nhánh theo quy tắc phân bổ, dữ liệu được chốt cùng thời điểm và không có giao thoa ngoài dự kiến.

### Ô 2 — Ước lượng điểm và đơn vị

~~~python
n_c = int(experiment.loc["control", "n_users"])
n_t = int(experiment.loc["treatment", "n_users"])
c_c = int(experiment.loc["control", "n_converted"])
c_t = int(experiment.loc["treatment", "n_converted"])

p_c = c_c / n_c
p_t = c_t / n_t

delta = p_t - p_c
delta_pp = 100 * delta
relative_lift_pct = 100 * delta / p_c

assert (n_c, n_t, c_c, c_t) == (4000, 4000, 400, 464)
assert np.isclose(p_c, 0.10)
assert np.isclose(p_t, 0.116)
assert np.isclose(delta, 0.016)
assert np.isclose(delta_pp, 1.6)
assert np.isclose(relative_lift_pct, 16.0)

print(f"Control rate: {p_c:.2%}")
print(f"Treatment rate: {p_t:.2%}")
print(f"Difference: {delta_pp:+.2f} pp")
print(f"Relative lift vs control: {relative_lift_pct:+.2f}%")
~~~

Trong bảng tính thực tế, cần lưu **tỷ lệ dạng 0–1** để tính, chỉ nhân 100 khi xuất ra **%/pp**; không lấy 1,6 thay cho 0,016 trong công thức chi phí.

### Ô 3 — Sai số chuẩn và CI 95% cho hai tỷ lệ độc lập

~~~python
def difference_ci_normal(
    successes_t, total_t,
    successes_c, total_c,
    z=1.96,
):
    """Wald CI hai phía, giả định hai mẫu Bernoulli độc lập."""
    if min(total_t, total_c) <= 0:
        raise ValueError("Mẫu số phải dương")
    if not (
        0 <= successes_t <= total_t
        and 0 <= successes_c <= total_c
    ):
        raise ValueError("Tử số phải nằm trong [0, mẫu số]")
    if z <= 0:
        raise ValueError("z phải dương")

    pt = successes_t / total_t
    pc = successes_c / total_c
    estimate = pt - pc
    se = np.sqrt(
        pt * (1 - pt) / total_t
        + pc * (1 - pc) / total_c
    )
    half_width = z * se
    return {
        "delta": estimate,
        "se": se,
        "lower": estimate - half_width,
        "upper": estimate + half_width,
    }

ci = difference_ci_normal(
    c_t, n_t, c_c, n_c, z=1.96
)

assert np.isclose(ci["delta"], 0.016)
assert np.isclose(ci["se"]**2, 0.000048136)
assert 0.0023 < ci["lower"] < 0.0025
assert 0.0295 < ci["upper"] < 0.0297
assert ci["lower"] < ci["delta"] < ci["upper"]

print(f"SE: {100*ci['se']:.3f} pp")
print(
    "95% CI difference:",
    f"[{100*ci['lower']:+.2f}, {100*ci['upper']:+.2f}] pp"
)
~~~

**Kết quả kỳ vọng:** SE xấp xỉ **0,694 pp** và CI xấp xỉ **[+0,24; +2,96] pp**. Không dùng phép kiểm tra này như chứng nhận phương sai đúng nếu dữ liệu thực có clustering hoặc sample selection.

### Ô 4 — Tính ngưỡng hòa vốn theo giả định kinh tế

~~~python
users_per_unit = 1000
margin_per_incremental_conversion_vnd = 200_000
incremental_cost_per_unit_vnd = 2_000_000

break_even_delta = (
    incremental_cost_per_unit_vnd /
    (
        users_per_unit
        * margin_per_incremental_conversion_vnd
    )
)

assert np.isclose(break_even_delta, 0.01)

def incremental_net_vnd(delta_value):
    return (
        users_per_unit
        * delta_value
        * margin_per_incremental_conversion_vnd
        - incremental_cost_per_unit_vnd
    )

estimated_net = incremental_net_vnd(delta)

assert np.isclose(estimated_net, 1_200_000)

print(f"Break-even threshold: {100*break_even_delta:.2f} pp")
print(f"Net at point estimate: {estimated_net:,.0f} VND / 1000 users")
~~~

Chú ý hàm ở ô này mô tả **lãi đóng góp tăng thêm**, không phải doanh thu ghi nhận. Trong thực tế cần yêu cầu bộ phận tài chính xác nhận `margin` và `cost` trước khi dùng để trình ký.

### Ô 5 — Biến đổi hai đầu CI thành khoảng lợi ích ròng

~~~python
economic_scenarios = pd.DataFrame(
    {
        "scenario": ["lower_95", "point", "upper_95"],
        "delta": [
            ci["lower"],
            ci["delta"],
            ci["upper"],
        ],
    }
)

economic_scenarios["delta_pp"] = (
    100 * economic_scenarios["delta"]
)
economic_scenarios["extra_conversions_per_1000"] = (
    users_per_unit * economic_scenarios["delta"]
)
economic_scenarios["net_vnd_per_1000"] = (
    economic_scenarios["delta"].map(incremental_net_vnd)
)

print(economic_scenarios.round(2).to_string(index=False))

assert economic_scenarios.loc[
    economic_scenarios["scenario"].eq("lower_95"),
    "net_vnd_per_1000",
].iloc[0] < 0

assert economic_scenarios.loc[
    economic_scenarios["scenario"].eq("upper_95"),
    "net_vnd_per_1000",
].iloc[0] > 0

assert np.isclose(
    economic_scenarios.loc[
        economic_scenarios["scenario"].eq("point"),
        "net_vnd_per_1000",
    ].iloc[0],
    1_200_000,
)
~~~

Số hiển thị được làm tròn; quyết định được tính từ **giá trị chưa làm tròn**. Vì công thức `net_vnd` tuyến tính theo `delta` khi m, k cố định, việc biến đổi CI theo phép biến đổi đơn điệu vẫn giữ tính chất bao phủ **theo mô hình thống kê về \(\Delta\)**, không bao hàm thêm bất định của m/k.

### Ô 6 — Quy tắc quyết định đã công bố

~~~python
def classify_by_interval(lower, upper, threshold):
    if lower > upper:
        raise ValueError("CI có cận dưới lớn hơn cận trên")
    if lower > threshold:
        return "MEETS_CONSERVATIVE_THRESHOLD"
    if upper < threshold:
        return "BELOW_THRESHOLD"
    return "INCONCLUSIVE_AT_THRESHOLD"

status = classify_by_interval(
    ci["lower"], ci["upper"], break_even_delta
)

assert status == "INCONCLUSIVE_AT_THRESHOLD"
print("Decision status:", status)
~~~

Đây chỉ là **một bộ phân loại theo quy tắc bảo thủ**. Không được diễn giải “INCONCLUSIVE” như “treatment không hiệu quả” hoặc “các mức \(\Delta\) trong CI có xác suất bằng nhau”.

### Ô 7 — Cỡ mẫu khác nhau ở cùng tỷ lệ giả định

~~~python
# KỊCH BẢN: giữ đúng tỷ lệ, nhân quy mô mỗi nhánh lên 10 lần.
# Đây KHÔNG PHẢI 1 kết quả thí nghiệm mới được thu thập.
larger_ci = difference_ci_normal(
    successes_t=4640, total_t=40000,
    successes_c=4000, total_c=40000,
    z=1.96,
)

assert np.isclose(larger_ci["delta"], ci["delta"])
assert np.isclose(
    larger_ci["se"], ci["se"] / np.sqrt(10)
)

print(
    "Larger hypothetical CI:",
    f"[{100*larger_ci['lower']:.2f}, "
    f"{100*larger_ci['upper']:.2f}] pp"
)

assert 0.0116 < larger_ci["lower"] < 0.0118
assert 0.0202 < larger_ci["upper"] < 0.0204
assert classify_by_interval(
    larger_ci["lower"],
    larger_ci["upper"],
    break_even_delta,
) == "MEETS_CONSERVATIVE_THRESHOLD"
~~~

**Kết quả gần đúng:** **[+1,17; +2,03] pp**. Việc tăng mẫu **không đảm bảo** tỷ lệ thực quan sát tiếp tục bằng 11,6% và 10,0%; ô này chỉ cô lập ảnh hưởng của mẫu lớn hơn lên SE **khi giả định tỷ lệ giữ nguyên**.

### Ô 8 — Lập kế hoạch nửa độ rộng CI mục tiêu

~~~python
# Lập kế hoạch xấp xỉ với tỷ lệ giả định đã nêu.
desired_half_width = 0.005  # 0,50 điểm phần trăm
z_95 = 1.96

variance_sum = (
    p_t * (1 - p_t)
    + p_c * (1 - p_c)
)

n_per_arm_for_precision = int(np.ceil(
    (z_95**2) * variance_sum / (desired_half_width**2)
))

assert 29_500 < n_per_arm_for_precision < 29_700
print("Approximate users per arm:", n_per_arm_for_precision)
~~~

**Không nhầm mục tiêu precision với power.** Muốn thiết kế thí nghiệm có xác suất đạt ngưỡng kết luận ở một hiệu ứng giả định, cần thêm giả thuyết, mức sai lầm loại I/II, quy tắc dừng, sự phụ thuộc, mất mẫu và mô hình phân tích.

### Ô 9 — So sánh các mức tin cậy danh nghĩa

~~~python
z_values = {
    "90%": 1.645,
    "95%": 1.960,
    "99%": 2.576,
}

confidence_table = pd.DataFrame([
    {
        "confidence": label,
        "lower_pp": 100 * (delta - z * ci["se"]),
        "upper_pp": 100 * (delta + z * ci["se"]),
        "width_pp": 100 * (2 * z * ci["se"]),
    }
    for label, z in z_values.items()
])

print(confidence_table.round(2).to_string(index=False))

assert confidence_table["width_pp"].is_monotonic_increasing
assert confidence_table.loc[
    confidence_table["confidence"].eq("99%"),
    "lower_pp",
].iloc[0] < 0
~~~

Trong bài toán thật, **không chọn hệ số z theo việc mức nào làm quyết định đạt ngưỡng**. Mức tin cậy và cách tính CI nên được xác định từ trước hoặc ít nhất được minh bạch hoàn toàn.

### Ô 10 — Độ nhạy với chi phí và lãi đóng góp

~~~python
# Giữ NGUYÊN dữ liệu ước lượng, chỉ thay giả định kinh tế.
economics = pd.DataFrame(
    [
        ("lower_cost", 200_000, 400_000),
        ("base_case", 200_000, 2_000_000),
        ("higher_cost", 200_000, 4_000_000),
        ("lower_margin", 150_000, 2_000_000),
        ("higher_margin", 250_000, 2_000_000),
    ],
    columns=[
        "scenario", "margin_per_conversion_vnd",
        "cost_per_1000_users_vnd",
    ],
)

economics["break_even_delta"] = (
    economics["cost_per_1000_users_vnd"]
    / (
        1000
        * economics["margin_per_conversion_vnd"]
    )
)

economics["break_even_pp"] = (
    100 * economics["break_even_delta"]
)

economics["net_at_point_vnd"] = (
    1000 * delta * economics["margin_per_conversion_vnd"]
    - economics["cost_per_1000_users_vnd"]
)

economics["decision_status"] = economics[
    "break_even_delta"
].map(
    lambda threshold: classify_by_interval(
        ci["lower"], ci["upper"], threshold
    )
)

print(
    economics[[
        "scenario", "break_even_pp",
        "net_at_point_vnd", "decision_status",
    ]].round(2).to_string(index=False)
)

assert np.isclose(
    economics.loc[
        economics["scenario"].eq("lower_cost"),
        "break_even_delta",
    ].iloc[0],
    0.002,
)
assert economics.loc[
    economics["scenario"].eq("lower_cost"),
    "decision_status",
].iloc[0] == "MEETS_CONSERVATIVE_THRESHOLD"

assert economics.loc[
    economics["scenario"].eq("base_case"),
    "decision_status",
].iloc[0] == "INCONCLUSIVE_AT_THRESHOLD"
~~~

Ví dụ **chi phí thấp hơn** 400.000 VND/1.000 khách làm ngưỡng hòa vốn chỉ **+0,20 pp**; cận dưới CI 95% gần đúng **+0,24 pp** vượt ngưỡng theo quy tắc này. Kết quả ấy **phụ thuộc** giả định chi phí thấp có thật và ổn định. Trong các trường hợp còn lại, một khoảng chênh lệch duy nhất có thể dẫn đến đánh giá kinh tế khác nhau.

### Ô 11 — Minh họa dao động lấy mẫu bằng mô phỏng có seed

~~~python
# Mục đích: minh họa rằng ước lượng điểm cũng thay đổi khi lấy mẫu lại.
# Không dùng các kết quả mô phỏng để thay thế thiết kế thí nghiệm thật.
rng = np.random.default_rng(2026)

assumed_true_control = 0.10
assumed_true_treatment = 0.116

n_simulations = 3000
sim_control_success = rng.binomial(
    n=4000, p=assumed_true_control, size=n_simulations
)
sim_treatment_success = rng.binomial(
    n=4000, p=assumed_true_treatment, size=n_simulations
)

sim_estimates = (
    sim_treatment_success / 4000
    - sim_control_success / 4000
)

assert sim_estimates.shape == (3000,)
assert np.isfinite(sim_estimates).all()
assert sim_estimates.min() >= -1
assert sim_estimates.max() <= 1

print(
    "Monte Carlo mean of estimated differences:",
    round(float(sim_estimates.mean()), 4),
)
print(
    "5th and 95th percentiles of estimates:",
    np.quantile(sim_estimates, [0.05, 0.95]),
)
~~~

Những lần mô phỏng dùng **cùng xác suất giả định** nhưng có số thành công khác nhau vì ngẫu nhiên. Nếu chạy lại với seed cố định, người học có thể đối chiếu đầu ra; **không nên diễn giải các phân vị này là CI của một thí nghiệm thật**, vì đây là phân phối của các **ước lượng trong mô hình giả định đã biết**. Mô phỏng cũng không chứa lỗi tracking, selection bias hay chi phí biến động.

### Ô 12 — Bảng bàn giao cùng kiểm tra hợp đồng

~~~python
handoff = {
    "metric": "customer_confirmed_rate",
    "unit_of_randomization": "customer",
    "comparison": "treatment_minus_control",
    "n_control": n_c,
    "n_treatment": n_t,
    "rate_control": p_c,
    "rate_treatment": p_t,
    "lift_pp": delta_pp,
    "ci_method": "two-sided Wald normal approximation",
    "ci_level": 0.95,
    "ci_lower_pp": 100 * ci["lower"],
    "ci_upper_pp": 100 * ci["upper"],
    "break_even_pp": 100 * break_even_delta,
    "decision_rule": "CI lower > break-even threshold",
    "decision_status": status,
}

assert handoff["n_control"] == 4000
assert handoff["n_treatment"] == 4000
assert handoff["comparison"] == "treatment_minus_control"
assert handoff["ci_lower_pp"] < handoff["break_even_pp"]
assert handoff["ci_upper_pp"] > handoff["break_even_pp"]
assert handoff["decision_status"] == "INCONCLUSIVE_AT_THRESHOLD"

print(pd.Series(handoff).to_string())
~~~

Một bản báo cáo sản xuất cần thêm **mã thí nghiệm, ngày chốt, định nghĩa eligibility, chủ sở hữu metric, truy vấn tạo dữ liệu, phiên bản code, các kiểm tra randomization/missingness và giả định kinh tế**. Bảng trên chỉ minh họa các trường quan trọng của giao tiếp thống kê–kinh doanh.

## 11. Cách chọn hành động khi bất định còn lớn

Trong một quyết định thật, “thu thập thêm mẫu” là **một lựa chọn** chứ không phải mặc định. Hãy xét bốn nhóm câu hỏi:

1. **Có thể sửa rủi ro dữ liệu ngay không?** Nếu tracking, sample ratio, randomization hoặc định nghĩa outcome sai, ưu tiên **xử lý lỗi nguồn** trước khi tăng cỡ mẫu.
2. **Chi phí tiếp tục thí nghiệm là bao nhiêu?** Thêm người tham gia có thể tốn thời gian, làm chậm lợi ích hoặc tạo rủi ro vận hành.
3. **Hậu quả của quyết định sai là gì?** Một thay đổi giao diện có thể đảo ngược nhanh khác với thay đổi giá hoặc cam kết dài hạn.
4. **Có phương án trung gian không?** Rollout giới hạn với guardrail, mở rộng dần, đặt ngưỡng dừng và giám sát an toàn có thể phù hợp **nếu thiết kế đánh giá và rủi ro cho phép**.

### 11.1. Một cây quyết định thực dụng

~~~text
DỮ LIỆU VÀ THIẾT KẾ ĐÁNG TIN CẬY?
├─ Không -> Sửa tracking, kiểm tra mẫu, xác định lại estimand.
└─ Có
   |
   +-- ĐÃ CHỐT NGƯỠNG KINH TẾ / RỦI RO CHẤP NHẬN?
       ├─ Không -> Làm rõ giả định lợi ích, chi phí, guardrail.
       └─ Có
          |
          +-- CI 95% nằm toàn bộ TRÊN ngưỡng?
          |   └─ Có -> Đủ điều kiện xét triển khai theo quy tắc này,
          |            sau khi kiểm tra an toàn, khả năng mở rộng.
          |
          +-- CI 95% nằm toàn bộ DƯỚI ngưỡng?
          |   └─ Có -> Chưa đạt tiêu chí; cân nhắc không triển khai.
          |
          +-- CI CẮT ngưỡng?
              └─ Có -> Chưa đủ phân giải: cân nhắc thêm mẫu,
                       giá trị thông tin, rollout thận trọng
                       hoặc quyết định theo mức rủi ro đã duyệt.
~~~

Sơ đồ là **một phương án chính sách minh họa**, không thay thế quyết định của người chịu trách nhiệm sản phẩm, tài chính, pháp lý hoặc an toàn. Những guardrail quan trọng có thể khiến một lựa chọn **không được phép triển khai**, bất kể CI của conversion hấp dẫn đến đâu.

### 11.2. Một ví dụ về guardrail

Giả sử treatment cải thiện chuyển đổi nhưng làm tăng thời gian tải trang hoặc số khiếu nại ở nhóm khách dễ tổn thương. Trước khi dùng uplift cho quyết định, cần kiểm tra các chỉ số guardrail đã xác định trước. Không nên đổi mục tiêu từ “lợi ích ròng” sang chỉ “conversion” sau khi thấy kết quả tốt hơn dự kiến.

### 11.3. Khác biệt giữa “chưa đủ bằng chứng” và “không có hiệu ứng”

Khi CI rộng cắt qua ngưỡng, ta biết **quy trình chưa phân biệt tốt** giữa các khả năng đủ/không đủ lợi ích trong phạm vi mô hình. Không nên viết:

- “Treatment chắc chắn không hiệu quả.”
- “Treatment chắc chắn đủ sinh lợi vì point estimate dương.”
- “Có 95% xác suất treatment mang lãi.”
- “Tăng mẫu là bảo đảm sẽ có ý nghĩa thống kê.”

Một câu thận trọng và hữu ích hơn:

> “Ước lượng hiện tại cho thấy cải thiện dương, nhưng độ chính xác **chưa đủ để xác nhận mức cải thiện vượt ngưỡng hòa vốn 1,00 pp** theo quy tắc CI 95% đang áp dụng. Nhóm đề xuất xác minh các giả định kinh tế và chất lượng thí nghiệm; nếu đạt, đánh giá chi phí–lợi ích của việc thu thập thêm dữ liệu hoặc một rollout có guardrail.”

## 12. Thiết kế báo cáo để người ra quyết định không phải đoán

| Trường trong báo cáo | Nội dung của ví dụ |
| --- | --- |
| **Câu hỏi quyết định** | Treatment có đủ tăng conversion để bù chi phí tăng thêm không? |
| **Đối tượng và thời gian** | Khách đủ điều kiện trong A/B giả định, 01–14/11/2026 |
| **Đơn vị ngẫu nhiên hóa** | Khách hàng, một outcome 0/1 trên mỗi khách |
| **Tham số đích** | Chênh \(p_T-p_C\) trong đối tượng và điều kiện thí nghiệm |
| **Cỡ mẫu** | Control 4.000; treatment 4.000 |
| **Tỷ lệ quan sát** | 10,00% vs 11,60% |
| **Ước lượng điểm** | +1,60 pp; tương đối +16,0% so với control |
| **SE và phương pháp CI** | Khoảng 0,694 pp; Wald hai tỷ lệ độc lập, CI hai phía 95% |
| **Khoảng tin cậy** | [+0,24; +2,96] pp, xấp xỉ |
| **Ngưỡng kinh tế** | +1,00 pp với giả định m=200.000 VND và k=2 triệu VND/1.000 khách |
| **Lãi ròng ở ước lượng điểm** | +1,20 triệu VND/1.000 khách |
| **Lãi ròng theo đầu CI** | Khoảng −1,52 đến +3,92 triệu VND/1.000 khách, **chỉ với m/k cố định** |
| **Quy tắc quyết định** | Xem xét triển khai nếu cận dưới CI > ngưỡng kinh tế |
| **Kết quả theo quy tắc** | **Chưa đủ phân giải tại ngưỡng 1,00 pp** |
| **Điều chưa kiểm chứng** | Tracking, randomization, độ chín conversion, tính mở rộng, lãi biên/chi phí thật |
| **Hướng tiếp theo** | Audit dữ liệu, xác minh kinh tế và so giá trị thu thêm thông tin với chi phí trì hoãn |

### Đoạn báo cáo mẫu

> Trong thí nghiệm giả định trên 8.000 khách, tỷ lệ có booking confirmed đạt **11,60%** ở treatment và **10,00%** ở control. Chênh lệch ước lượng **+1,60 điểm phần trăm**, CI 95% gần đúng **[+0,24; +2,96] điểm phần trăm**, theo mô hình hai nhóm khách độc lập và phân tích cố định. Nếu mỗi chuyển đổi bổ sung tạo 200.000 VND lãi biên và treatment tốn thêm 2 triệu VND/1.000 khách, mức cải thiện hòa vốn là **+1,00 điểm phần trăm**. Mặc dù ước lượng điểm dự báo lãi ròng **+1,20 triệu VND/1.000 khách**, CI vẫn bao gồm mức không đủ hòa vốn. **Theo quy tắc yêu cầu cận dưới CI vượt ngưỡng, chưa nên kết luận đủ điều kiện triển khai rộng**. Cần xác minh tracking và giả định kinh tế, rồi cân nhắc chi phí của việc thu thập thêm dữ liệu hoặc rollout có kiểm soát. Kết quả không chứng minh bất kỳ tác động nào ngoài đối tượng/điều kiện được nghiên cứu.

## 13. Những lỗi thường gặp khi nối thống kê với quyết định

| Lỗi | Hệ quả | Cách tránh |
| --- | --- | --- |
| Chỉ nhìn \(\hat\Delta\) mà không nhìn CI | Coi +1,6 pp là sự thật chắc chắn | Báo estimate, SE, CI và thiết kế |
| Gọi CI 95% là “95% xác suất tham số trong khoảng” | Sai diễn giải thường gặp với CI tần suất | Nói về **bao phủ dài hạn của thủ tục** |
| “CI không chứa 0” = “nên triển khai” | Bỏ qua ngưỡng lợi ích kinh tế dương | Tính **break-even threshold** |
| “Không có ý nghĩa” = “không có hiệu ứng” | Nhầm thiếu độ chính xác với hiệu ứng bằng 0 | Xem cả CI và mức hiệu ứng còn khả dĩ |
| Nhầm +1,6 pp với +1,6% | Đánh giá sai quy mô uplift | Báo tỷ lệ hai nhánh, pp và relative lift |
| Dùng `delta=1.6` trong công thức thay vì `0.016` | Lợi ích ròng bị phóng đại 100 lần | Tính với tỷ lệ **0–1**, chỉ hiển thị pp |
| Dùng doanh thu booking thay cho lãi đóng góp biên | Ngưỡng hòa vốn không phản ánh kinh tế | Xác minh m và các khoản chi phí |
| Coi m/k không chắc chắn nhưng biến đổi CI như thể cố định | Báo khoảng lợi ích quá tự tin | Kịch bản hoặc mô hình bất định kết hợp |
| Tăng mẫu khi nguồn đo sai | CI hẹp nhưng kết luận lệch | Audit tracking và grain trước |
| Randomize theo user nhưng tính n theo session | SE quá nhỏ do quan sát phụ thuộc | Phân tích theo đơn vị randomization |
| Chọn một phân khúc đẹp trong nhiều phân khúc | Rủi ro lựa chọn hậu nghiệm | Thiết kế multiple comparisons |
| Xem số liệu mỗi ngày và dừng khi đạt | CI danh nghĩa bị sai bởi dừng theo kết quả | Dùng quy trình sequential hợp lệ |
| Đổi mức tin cậy sau khi xem kết quả | Tăng xác suất tự chọn kết luận mong muốn | Chốt quy tắc trước |
| Không kiểm tra khả năng mở rộng | Hiệu ứng mẫu thí nghiệm không đại diện rollout | Đánh giá transportability và guardrail |
| Trình bày con số quá nhiều chữ số thập phân | Tạo ảo giác chính xác | Làm tròn để đọc, tính kiểm thử bằng số gốc |

## 14. Bài tập thực hành

**Bài 1 — Estimate và SE.** Control có 400/4.000 khách chuyển đổi, treatment có 464/4.000. Tính hai tỷ lệ, chênh treatment − control theo pp và tăng tương đối so với control. Chúng có cùng đơn vị không?

**Bài 2 — Khoảng tin cậy.** Dùng công thức SE của chênh hai tỷ lệ độc lập và hệ số 1,96 để tính CI gần đúng 95%. Giải thích đúng ý nghĩa mức tin cậy; nêu ít nhất hai giả định quan trọng.

**Bài 3 — Kinh tế hòa vốn.** Mỗi chuyển đổi bổ sung mang 200.000 VND lãi đóng góp, chi phí thêm là 2 triệu VND/1.000 khách. Tính ngưỡng \(\Delta^*\) theo pp và lợi ích ròng theo point estimate.

**Bài 4 — CI và quyết định.** Tính lợi ích ròng tại hai đầu CI. Nếu yêu cầu **cận dưới CI 95% > ngưỡng hòa vốn**, treatment đạt điều kiện triển khai theo quy tắc không? Điều đó có nghĩa treatment chắc chắn lỗ không?

**Bài 5 — Độ chính xác.** Nếu trong một kịch bản giả định có 40.000 khách mỗi nhánh và tỷ lệ vẫn đúng 10%/11,6%, CI 95% xấp xỉ là bao nhiêu? Vì sao không được hứa việc tăng mẫu sẽ tạo đúng kết quả ấy?

**Bài 6 — Mức tin cậy.** Trên cùng dữ liệu, CI hai phía 90% và 99% rộng/hẹp ra sao so với 95%? Có nên thử cả ba rồi chọn mức cho phép triển khai không?

**Bài 7 — Sai lệch đo lường.** Treatment ghi nhận thừa các event confirmed do lỗi tracking trong khi control không bị. Nếu tăng cỡ mẫu 10 lần, vấn đề có tự được khắc phục không? Cần làm gì trước khi dùng CI?

**Bài 8 — Chi phí biến đổi.** Giữ nguyên dữ liệu A/B nhưng giảm chi phí treatment còn 400.000 VND/1.000 khách, lãi biên vẫn 200.000 VND/chuyển đổi. Ngưỡng mới là bao nhiêu pp? Kết luận theo quy tắc cận dưới có đổi không? Giải thích vì sao cần chứng minh giả định chi phí thấp.

**Bài 9 — Đơn vị.** Nếu một khách trung bình tạo 3 phiên và nhà phân tích dùng 24.000 phiên làm cỡ mẫu độc lập thay cho 8.000 khách, CI có thể sai theo hướng nào? Phương pháp nào cần kiểm tra?

**Bài 10 — Chọn hành động.** Viết một ghi chú ngắn cho quản lý phân biệt: (a) ước lượng dương, (b) đủ/không đủ bằng chứng vượt ngưỡng kinh tế, (c) nguồn sai lệch chưa kiểm chứng, (d) đề xuất bước tiếp theo. Không sử dụng từ “chắc chắn” khi dữ liệu chưa cho phép.

### Đáp án tự đối chiếu

1. **Bài 1:** Control **10,00%**, treatment **11,60%**; chênh **+1,60 pp**, relative lift **+16,0%** so với control. Một chỉ số là chênh của hai tỷ lệ, một chỉ số là thay đổi tương đối của tỷ lệ.
2. **Bài 2:** SE \(\sqrt{0{,}000048136}\approx0{,}006938\); CI **[+0,24; +2,96] pp**. Theo tần suất, thủ tục có mức bao phủ dài hạn danh nghĩa 95% nếu giả định hợp lệ. Cần ít nhất hai nhóm độc lập theo đơn vị khách, outcome nhị phân đo đúng, cỡ mẫu đủ lớn và không dừng/chọn lọc hậu nghiệm làm sai quy tắc.
3. **Bài 3:** \(\Delta^*=2.000.000/(1000\times200.000)=0{,}01=+1,00\) pp. Với \(\hat\Delta=0{,}016\), lãi ròng điểm **+1.200.000 VND/1.000 khách**.
4. **Bài 4:** Đầu dưới xấp xỉ **−1,52 triệu**, đầu trên **+3,92 triệu VND/1.000 khách**. CI **cắt ngưỡng +1,00 pp**, nên **chưa đạt quy tắc cận dưới**. Không có nghĩa treatment chắc chắn lỗ; khoảng còn chứa nhiều kết quả đủ sinh lợi.
5. **Bài 5:** SE giảm theo \(1/\sqrt{10}\), CI khoảng **[+1,17; +2,03] pp** khi giữ cùng point estimate. Mẫu mới có outcome ngẫu nhiên khác; tracking, thời gian và thành phần người dùng cũng có thể thay đổi.
6. **Bài 6:** 90% hẹp hơn, khoảng **[+0,46; +2,74] pp**; 99% rộng hơn, khoảng **[−0,19; +3,39] pp**. Không chọn mức tin cậy dựa vào kết quả mong muốn sau khi đã xem số liệu.
7. **Bài 7:** Không. Tăng mẫu chủ yếu giảm nhiễu ngẫu nhiên, không sửa **bias tracking**. Cần xác minh log, nguồn booking chuẩn, cửa sổ xác nhận, định nghĩa outcome và tính lại dữ liệu.
8. **Bài 8:** Ngưỡng mới \(400.000/(1000\times200.000)=0{,}002=+0,20\) pp. Cận dưới CI 95% gần đúng +0,24 pp vượt ngưỡng, **đạt quy tắc minh họa** nếu chi phí và các giả định khác được xác minh. Không được tự đổi giả định chi phí để khiến quyết định đạt.
9. **Bài 9:** Dùng phiên làm n độc lập có thể làm SE **nhỏ giả** vì phiên của một khách có phụ thuộc. Phải kiểm tra đơn vị randomization, xử lý ở mức khách hoặc dùng phương pháp cluster/thiết kế phù hợp.
10. **Bài 10:** Có thể viết: “Treatment được ước lượng cải thiện +1,60 pp (CI 95% +0,24 đến +2,96 pp), nhưng chưa chứng minh vượt ngưỡng hòa vốn +1,00 pp theo quy tắc bảo thủ. Cần kiểm tra tracking, thiết kế ngẫu nhiên hóa, chất lượng chuyển đổi và giả định lợi ích–chi phí, sau đó cân nhắc thu thêm mẫu hoặc rollout kiểm soát rủi ro.”

## 15. Checklist trước khi trình ký quyết định

- [ ] Đã xác định **estimand, tổng thể đích, nhóm so sánh, chiều chênh lệch và đơn vị randomization**.
- [ ] Mọi tử số/mẫu số, thời gian, điều kiện đủ tuổi/mức chín outcome được kiểm tra.
- [ ] Ước lượng điểm, SE, phương pháp CI và mức tin cậy được ghi rõ.
- [ ] Đã kiểm tra điều kiện áp dụng công thức CI, phụ thuộc và cơ chế dừng/đa kiểm định.
- [ ] Đã phân biệt **độ chính xác** với **thiên lệch từ nguồn hoặc chọn mẫu**.
- [ ] Chênh tỷ lệ được báo bằng **pp** và relative lift theo baseline đã nêu.
- [ ] Ngưỡng kinh tế được xác định từ **lãi đóng góp biên, chi phí và rủi ro**, không chỉ từ mức 0.
- [ ] Đã tính lợi ích ròng cả tại **point estimate** và phạm vi CI với giả định kinh tế rõ.
- [ ] Đã lưu ý **chi phí/lãi biên thực tế cũng không chắc chắn**, nếu chưa được kiểm định.
- [ ] Quy tắc quyết định và guardrail được xác định trước khi chọn kết luận.
- [ ] Nếu CI cắt ngưỡng, kết luận **chưa đủ phân giải**, không đổi thành “không tác động”.
- [ ] Nếu cần tăng mẫu, đánh giá chi phí, thời gian, độ chín dữ liệu và thiết kế power/precision.
- [ ] Đã tách chênh quan sát khỏi khả năng **suy rộng và nhân quả**.
- [ ] Người chịu trách nhiệm ra quyết định được báo cả **bằng chứng thuận lợi và rủi ro còn mở**.

## Ghi nhớ

- **Ước lượng điểm** cho biết chênh lệch đang được ước lượng; **SE và CI** biểu diễn mức dao động do lấy mẫu **dưới giả định của thủ tục**.
- **Precision không bằng accuracy**: CI hẹp vẫn có thể đi cùng bias lớn.
- **CI 95% theo tần suất không có nghĩa có 95% xác suất tham số ở trong khoảng đã tính**.
- **Ý nghĩa thống kê so với 0 không tự đồng nghĩa ý nghĩa kinh tế**. Với chi phí dương, ngưỡng triển khai có thể lớn hơn 0.
- **Trong ví dụ:** điểm ước lượng **+1,60 pp**, CI 95% **[+0,24; +2,96] pp**, nhưng hòa vốn yêu cầu **+1,00 pp**. Kết quả **chưa đủ phân giải theo quy tắc cận dưới CI 95%**.
- **Tăng mẫu làm giảm thành phần bất định ngẫu nhiên, không đảm bảo outcome tương lai và không chữa dữ liệu sai**.
- **Quyết định tốt phải nối ba lớp:** dữ liệu/thiết kế đáng tin → ước lượng và bất định phù hợp → ngưỡng giá trị kinh doanh và chấp nhận rủi ro.

Thói quen **“định nghĩa câu hỏi quyết định → xác minh dữ liệu → tính estimate và CI đúng thiết kế → chuyển hiệu ứng sang lợi ích ròng → so với ngưỡng và rủi ro → nói rõ giới hạn”** giúp người làm DATA_ANALYTICS đưa ra khuyến nghị có thể kiểm chứng, thay vì biến một con số có vẻ chính xác thành lời hứa về hiệu quả trong tương lai.
