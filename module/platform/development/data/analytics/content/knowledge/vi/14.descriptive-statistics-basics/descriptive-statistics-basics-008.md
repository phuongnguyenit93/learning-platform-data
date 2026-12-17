# Phân biệt thay đổi tuyệt đối với thay đổi tương đối

Trong **DATA_ANALYTICS**, người phân tích biến câu hỏi kinh doanh thành kế hoạch đo lường, khám phá dữ liệu bằng Python hoặc R, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo để đề xuất hành động có căn cứ. Một bước cơ bản nhưng dễ sai là báo cáo **mức thay đổi của chỉ số**: “tăng 10” khác “tăng 10%”, còn “tăng 2 điểm phần trăm” cũng khác “tăng 2%”.

Cùng một dữ liệu có thể cho kết luận tưởng như đối nghịch: **số lượt chuyển đổi tăng nhưng tỷ lệ chuyển đổi giảm**. Điều này không nhất thiết mâu thuẫn. Tổng số lượt và mẫu số đã thay đổi theo những tốc độ khác nhau. Bài thuộc chương **Thống kê mô tả cơ bản** hướng dẫn chọn thước đo phù hợp, tính đúng mốc so sánh, dùng đúng đơn vị và diễn giải cho người ra quyết định.

**Các số liệu phiên truy cập, chuyển đổi, chi phí và doanh thu trong bài đều là giả định minh họa**, không phản ánh hoạt động thực tế của doanh nghiệp nào.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa và tính **thay đổi tuyệt đối**, **thay đổi tương đối** và **hệ số tăng trưởng**.
2. Phân biệt **phần trăm (%)** với **điểm phần trăm (percentage points, pp)** khi so sánh hai tỷ lệ.
3. Hiểu tại sao một chênh lệch tuyệt đối bằng nhau có thể tương ứng các mức tăng tương đối rất khác nhau.
4. Xử lý đúng tình huống **mốc gốc bằng 0, âm, thiếu dữ liệu** hoặc tỷ lệ chưa được xác định.
5. Phân biệt thay đổi của **số lượng** với thay đổi của **tỷ lệ tính trên lượng đó**.
6. Tính báo cáo tổng và theo kênh bằng pandas, có đối soát tử số/mẫu số.
7. Nhận diện ảnh hưởng của cơ cấu nhóm, độ dài kỳ, độ chính xác làm tròn và khả năng suy rộng.
8. Trình bày kết luận có **đại lượng, đơn vị, mốc thời gian, mẫu số và giới hạn** rõ ràng.

## 2. Ba khái niệm quan trọng

Gọi \(X_0\) là giá trị **kỳ gốc** (T0) và \(X_1\) là giá trị **kỳ so sánh** (T1), đo theo cùng định nghĩa và cùng đơn vị.

### 2.1. Thay đổi tuyệt đối: chênh lệch bằng bao nhiêu đơn vị?

\[
\boxed{\Delta X=X_1-X_0}
\]

Thay đổi tuyệt đối giữ nguyên **đơn vị** của chỉ số: phiên, booking, VND, phút hoặc điểm phần trăm nếu chỉ số gốc là tỷ lệ.

Ví dụ số lượt đặt tăng từ **80 lên 100**:

\[
\Delta X=100-80=\boxed{+20\text{ lượt đặt}}.
\]

Giảm từ 100 xuống 80 thì thay đổi tuyệt đối **−20 lượt**, không phải “20 lượt” nếu cần thể hiện chiều biến động.

### 2.2. Thay đổi tương đối: chênh lệch lớn thế nào so với kỳ gốc?

Với đại lượng không âm, có **giá trị kỳ gốc dương** và cách đo phù hợp, định nghĩa thường dùng:

\[
\boxed{g=\frac{X_1-X_0}{X_0}\times100\%}
\]

Đây là **tỷ lệ thay đổi so với T0**, không phải tỷ trọng của T1 và không phải phần trăm của chênh lệch so với T1.

Với 80 → 100:

\[
g=\frac{100-80}{80}\times100\%
=\boxed{+25\%}.
\]

Nếu 100 → 80, ta có \(g=-20\%\). Hai hướng này **không đối xứng** vì mốc gốc khác nhau.

Khi viết “số lượt đặt tăng 25%”, phải có ít nhất hai ngầm định được kiểm tra: **cùng định nghĩa lượt đặt** và **lấy 80 lượt ở kỳ trước làm mốc**.

### 2.3. Hệ số tăng trưởng (growth factor)

Khi \(X_0>0\):

\[
\boxed{F=\frac{X_1}{X_0}=1+\frac{g}{100}}
\]

- 80 → 100: \(F=1{,}25\), tức giá trị mới bằng **1,25 lần** giá trị gốc.
- 100 → 80: \(F=0{,}80\), tức còn **80% so với kỳ gốc**.
- Không đổi: \(F=1\), tăng tương đối 0%.

Hệ số tăng trưởng thường tiện khi ghép nhiều giai đoạn liên tiếp bằng **phép nhân**, không cộng phần trăm đơn giản.

### 2.4. Bảng so sánh một lần nhìn

| Chỉ số | Giá trị T0 | Giá trị T1 | Thay đổi tuyệt đối | Thay đổi tương đối |
| --- | ---: | ---: | ---: | ---: |
| Số booking | 80 lượt | 100 lượt | **+20 lượt** | **+25%** |
| Phiên truy cập | 2.000 phiên | 2.400 phiên | **+400 phiên** | **+20%** |
| Tổng giá trị đặt thuê | 100 triệu VND | 120 triệu VND | **+20 triệu VND** | **+20%** |
| Chi phí vận hành | 50 triệu VND | 40 triệu VND | **−10 triệu VND** | **−20%** |
| Số khiếu nại | 10 trường hợp | 20 trường hợp | **+10 trường hợp** | **+100%** |

Một thay đổi dương **không tự động tốt**: khiếu nại tăng là dấu hiệu bất lợi; chi phí giảm là thay đổi âm nhưng có thể tích cực **nếu chất lượng dịch vụ không giảm**. Cần tách **dấu toán học** khỏi **đánh giá giá trị kinh doanh**.

## 3. Cùng chênh lệch tuyệt đối, tác động tương đối rất khác

So hai nhóm giả định:

| Nhóm | T0 | T1 | Chênh tuyệt đối | Tăng tương đối |
| --- | ---: | ---: | ---: | ---: |
| Nhóm nhỏ | 10 booking | 20 booking | +10 booking | **+100%** |
| Nhóm lớn | 100 booking | 110 booking | +10 booking | **+10%** |

Cả hai đều thêm **10 booking**, nhưng mức tăng so với quy mô nền khác nhau đến **10 lần**.

Ngược lại, hai nhóm có cùng phần trăm tăng cũng có thể tạo **chênh lệch tuyệt đối khác nhau**:

| Nhóm | T0 | T1 | Tăng tương đối | Tăng tuyệt đối |
| --- | ---: | ---: | ---: | ---: |
| A | 100 lượt | 110 lượt | +10% | +10 lượt |
| B | 10.000 lượt | 11.000 lượt | +10% | +1.000 lượt |

**Chọn chỉ số theo câu hỏi kinh doanh:**

- “Chúng ta có thêm bao nhiêu booking để lập kế hoạch nhân sự?” → dùng **chênh lệch tuyệt đối**.
- “Kênh nào tăng nhanh so với quy mô nền?” → dùng **thay đổi tương đối**, đồng thời báo mẫu số.
- “Nhóm nào đóng góp nhiều vào tăng trưởng tổng?” → xem **chênh lệch tuyệt đối của các nhóm** rồi đối soát với tổng, nhưng chú ý nhóm có thực sự phân hoạch tập dữ liệu.
- “Chúng ta có thực sự cải thiện xác suất chuyển đổi không?” → so **tỷ lệ có mẫu số rõ**, không chỉ so số chuyển đổi.

Một nhóm rất nhỏ có thể tăng 200% chỉ từ 1 lên 3 giao dịch. Con số +200% dễ gây chú ý nhưng không đủ để kết luận mô hình kinh doanh có hiệu quả ở quy mô lớn.

## 4. Phần trăm khác điểm phần trăm như thế nào?

Với một tỷ lệ \(p\) nằm trong khoảng 0–1, ví dụ CVR = số phiên có chuyển đổi / tổng phiên:

\[
p_0=\frac{c_0}{n_0},\qquad
p_1=\frac{c_1}{n_1}.
\]

**Chênh lệch điểm phần trăm** của hai tỷ lệ:

\[
\boxed{\Delta_{\mathrm{pp}}=(p_1-p_0)\times100\ \mathrm{pp}}
\]

**Thay đổi tương đối của chính tỷ lệ** (khi \(p_0>0\)):

\[
\boxed{g_p=\frac{p_1-p_0}{p_0}\times100\%}.
\]

### 4.1. Ví dụ tăng từ 8% lên 10%

- Chênh tuyệt đối của tỷ lệ là \(0{,}10-0{,}08=0{,}02\), tức **+2 điểm phần trăm**.
- Tăng tương đối là \(0{,}02/0{,}08=0{,}25\), tức **+25% so với tỷ lệ gốc**.
- Hệ số tỷ lệ là \(10\%/8\%=1{,}25\).

**Sai:** “CVR tăng 2%” nếu người viết đang muốn nói tăng từ 8% lên 10%. Câu ấy dễ được hiểu thành tăng tương đối 2%, nghĩa là từ 8% lên **8,16%**. Cần ghi “tăng **2 điểm phần trăm**” hoặc “tăng tương đối **25%**”.

### 4.2. Ví dụ giảm từ 11% xuống 10%

- Chênh **−1 điểm phần trăm**.
- Thay đổi tương đối \((10\%-11\%)/11\%\approx\) **−9,09%**.
- Tỷ lệ T1 bằng \(10/11\approx0{,}9091\) lần tỷ lệ T0.

Khi báo bảng, nên trình bày **cả hai** nếu chúng trả lời hai câu hỏi khác nhau:

| Tỷ lệ T0 | Tỷ lệ T1 | Chênh tuyệt đối | Thay đổi tương đối |
| ---: | ---: | ---: | ---: |
| 8,00% | 10,00% | **+2,00 pp** | **+25,00%** |
| 11,00% | 10,00% | **−1,00 pp** | **−9,09%** |
| 20,00% | 25,00% | **+5,00 pp** | **+25,00%** |

Đặc biệt, **tỷ lệ phần trăm thay đổi** có thể vượt 100% khi tỷ lệ gốc rất nhỏ, nhưng **chênh điểm phần trăm** của hai tỷ lệ 0–100% luôn thuộc khoảng −100 đến +100 pp.

### 4.3. “Percentage increase” trong thí nghiệm A/B

Nếu nhóm control có CVR 8% còn treatment 10%, thì:

- **Absolute uplift**: \(10\%-8\%=+2\) pp.
- **Relative uplift**: \((10\%-8\%)/8\%=+25\%\).

Đó chỉ là **chênh lệch quan sát**. Chưa thể khẳng định treatment gây ra cải thiện hoặc kết quả có ý nghĩa thống kê nếu chưa biết số người/phiên được phân bổ, cơ chế ngẫu nhiên hóa, tính độc lập, độ bất định và thiết kế đo lường.

## 5. Tình huống chính: số chuyển đổi tăng nhưng tỷ lệ chuyển đổi giảm

**Câu hỏi kinh doanh:** hai tuần có cùng độ dài bảy ngày, tổng phiên chuyển đổi có tăng hay giảm? Hiệu suất chuyển đổi có đi cùng chiều không? Sự khác nhau giữa kênh organic và paid có ảnh hưởng cách diễn giải không?

Dữ liệu giả định, với mỗi phiên chỉ thuộc một kênh và có tối đa một **cờ chuyển đổi**:

- **T0:** 01–07/11/2026.
- **T1:** 08–14/11/2026.

| Kỳ | Kênh | Số phiên đủ điều kiện | Số phiên chuyển đổi | CVR theo kênh |
| --- | --- | ---: | ---: | ---: |
| T0 | organic | 600 | 90 | **15,00%** |
| T0 | paid | 400 | 20 | **5,00%** |
| **T0 — tổng** | | **1.000** | **110** | **11,00%** |
| T1 | organic | 500 | 85 | **17,00%** |
| T1 | paid | 700 | 35 | **5,00%** |
| **T1 — tổng** | | **1.200** | **120** | **10,00%** |

**Grain của bảng trên:** một hàng/kỳ/kênh; không phải mỗi dòng là một phiên. Tử số và mẫu số là **số phiên**, không phải số booking hoặc số khách riêng biệt. Với dữ liệu raw, phải chống nhân bản phiên trước khi lập bảng này.

### 5.1. Tính ba thay đổi quan trọng

**Tổng số phiên:**

\[
\Delta N=1200-1000=+200\text{ phiên},
\qquad
g_N=\frac{200}{1000}=+20\%.
\]

**Số phiên chuyển đổi:**

\[
\Delta C=120-110=+10\text{ phiên chuyển đổi},
\qquad
g_C=\frac{10}{110}\approx+9{,}09\%.
\]

**Tỷ lệ chuyển đổi:**

\[
p_0=110/1000=11\%,\quad
p_1=120/1200=10\%,
\]

\[
\Delta p=-1{,}00\ \mathrm{pp},
\qquad
g_p=\frac{10\%-11\%}{11\%}\approx-9{,}09\%.
\]

**Cả ba kết quả đều đúng:** lưu lượng tăng **20%**, số phiên có chuyển đổi tăng **9,09%**, nhưng CVR giảm **1,00 pp** vì **lượng tăng nhanh hơn số phiên chuyển đổi**.

### 5.2. Kết luận nào sai?

- **Sai:** “Có thêm 10 lượt chuyển đổi, vậy khả năng chuyển đổi của người dùng tốt hơn.”
- **Sai:** “CVR giảm 9,09 điểm phần trăm.” Đúng là **giảm 1,00 pp**, còn **giảm tương đối 9,09%**.
- **Sai:** “Organic có CVR 17%, paid 5%, nên CVR toàn bộ bằng trung bình 11%.” Tỷ lệ gộp phải dùng mẫu số phiên của từng kênh, không phải trung bình không trọng số.
- **Đúng:** “Tổng chuyển đổi tăng 10 phiên (+9,09%) trong khi CVR giảm từ 11% xuống 10% (−1,00 pp). Cần kiểm tra cơ cấu kênh và chất lượng phiên trước khi giải thích nguyên nhân.”

### 5.3. So sánh tuyệt đối và tương đối **theo từng kênh**

| Kênh | Phiên T0 → T1 | Δ phiên | Tăng/giảm phiên | Chuyển đổi T0 → T1 | Δ chuyển đổi | Tăng/giảm chuyển đổi | CVR T0 → T1 |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| Organic | 600 → 500 | **−100** | **−16,67%** | 90 → 85 | **−5** | **−5,56%** | 15% → 17% (**+2 pp**) |
| Paid | 400 → 700 | **+300** | **+75,00%** | 20 → 35 | **+15** | **+75,00%** | 5% → 5% (**0 pp**) |
| **Tổng** | 1.000 → 1.200 | **+200** | **+20,00%** | 110 → 120 | **+10** | **+9,09%** | 11% → 10% (**−1 pp**) |

Ở organic, **CVR tăng** dù tổng số chuyển đổi **giảm**: kênh này có ít phiên hơn, nhưng tỷ lệ phiên chuyển đổi trong nhóm cao hơn. Paid có thêm 15 chuyển đổi chỉ vì trong ví dụ **số phiên tăng 75%** còn tỷ lệ trong nhóm vẫn 5%.

**Đừng coi 15 phiên chuyển đổi tăng thêm của paid là hiệu quả nhân quả của ngân sách quảng cáo**. Cần biết thay đổi chi phí, đối tượng tiếp cận, chất lượng nguồn, chiến dịch và thiết kế đánh giá.

## 6. Vì sao không được lấy trung bình đơn giản các tỷ lệ phân khúc?

CVR gộp phải tính:

\[
p_t=\frac{\sum_i c_{t,i}}{\sum_i n_{t,i}}
=\sum_i\underbrace{\frac{n_{t,i}}{\sum_j n_{t,j}}}_{w_{t,i}}
\,\underbrace{\frac{c_{t,i}}{n_{t,i}}}_{p_{t,i}}.
\]

Tức là **trung bình có trọng số theo số phiên**.

Với T0:

\[
p_0=60\%\times15\%+40\%\times5\%=11\%.
\]

Với T1, tỷ trọng organic giảm từ **60% xuống 41,67%**, paid tăng từ **40% lên 58,33%**:

\[
p_1=\frac{500}{1200}\times17\%
+\frac{700}{1200}\times5\%
=10\%.
\]

Trung bình đơn giản hai CVR T1 bằng \((17\%+5\%)/2=11\%\) sẽ **sai** vì hai nhóm có 500 và 700 phiên, không phải cùng cỡ mẫu.

### 6.1. Một bài học về cơ cấu: trong nhóm cải thiện nhưng CVR gộp giảm

Trong dữ liệu này:

- Organic: CVR **15% → 17%**, cải thiện.
- Paid: CVR **5% → 5%**, không đổi.
- Toàn bộ: CVR **11% → 10%**, giảm.

Không có mâu thuẫn số học. Tỷ trọng phiên chuyển sang **paid**, vốn có CVR thấp hơn organic. Đây là một ví dụ của **hiệu ứng cơ cấu**, gần với vấn đề thường được nhắc tới khi thảo luận *nghịch lý Simpson*: xu hướng gộp có thể khác xu hướng trong các nhóm do trọng số thay đổi.

Một đối chiếu ngắn để thấy tác động của cơ cấu:

- Giữ tỷ lệ kênh ở T0 nhưng dùng **cơ cấu phiên T1**: \((500\times15\%+700\times5\%)/1200=110/1200\approx9{,}17\%\).
- **Phần thay đổi do cơ cấu theo thứ tự này:** khoảng \(9{,}17\%-11\%=-1{,}83\) pp.
- Sau đó cập nhật CVR organic từ 15% lên 17% (paid vẫn 5%): tăng thêm \(10/1200\approx+0{,}83\) pp.
- Tổng \(-1{,}83+0{,}83=-1{,}00\) pp, khớp mức thay đổi CVR quan sát.

Đây là **phân rã mô tả theo thứ tự giữ/thay các yếu tố**, không chứng minh cơ cấu *gây ra* mất chuyển đổi trong một thí nghiệm thực. Nếu chọn thứ tự khác, phần phân bổ có thể đổi; phải ghi phương pháp khi báo cáo chính thức.

### 6.2. Đếm thay đổi từng kênh thì có thể cộng; phần trăm thay đổi thì không

Số phiên chuyển đổi theo kênh:

\[
\Delta C_{\text{organic}}=-5,\qquad
\Delta C_{\text{paid}}=+15,
\]

\[
\Delta C_{\text{tổng}}=-5+15=\boxed{+10}.
\]

Nhưng **không** cộng \(-5{,}56\%+75\%\) để ra tăng trưởng tổng. Hai số này dùng **hai mẫu số khác nhau** (90 và 20). Tăng trưởng chung đúng là:

\[
\frac{(-5)+15}{90+20}=\frac{10}{110}\approx9{,}09\%.
\]

Khi các nhóm tạo thành phân hoạch không chồng lấp và định nghĩa đồng nhất, **chênh lệch tuyệt đối của các nhóm cộng được**. **Phần trăm tăng trưởng của nhóm nói chung không cộng được**; cần trở về tổng tử số và tổng giá trị gốc hoặc dùng cách tính trọng số phù hợp.

## 7. Thay đổi tương đối có thể không xác định hoặc khó diễn giải

### 7.1. Kỳ gốc bằng 0

Ví dụ một sản phẩm có **0 booking ở T0** và **20 booking ở T1**:

- Chênh tuyệt đối: **+20 booking**.
- Thay đổi tương đối theo công thức \(20/0\): **không xác định**.

Không nên ghi “tăng 100%” vì 0 → 20, cũng không ghi “tăng vô hạn %” như một KPI hữu ích. Hãy báo “từ 0 lên 20, tăng tuyệt đối 20; không tính tỷ lệ tăng so với kỳ gốc bằng 0”.

Nếu **0 → 0**, thay đổi tuyệt đối bằng 0, nhưng biểu thức \(0/0\) cho phần trăm tăng trưởng cũng **không xác định**. Tùy quy ước báo cáo có thể mô tả “không đổi ở mức 0”, song không tự gán con số 0% cho công thức chưa xác định.

### 7.2. Kỳ gốc âm hoặc đổi dấu

Ví dụ **lợi nhuận ròng** từ **−5 triệu VND** sang **+2 triệu VND**:

\[
\Delta X=2-(-5)=+7\text{ triệu VND}.
\]

Nếu dùng công thức \((2-(-5))/(-5)\times100\%=-140\%\), con số âm này **không diễn đạt trực giác “lợi nhuận cải thiện”**. Với chỉ tiêu có thể âm hoặc đổi dấu, thường nên báo:

- **Chênh tuyệt đối: +7 triệu VND**.
- **Trạng thái:** từ lỗ 5 triệu sang lãi 2 triệu.
- **Không báo tỷ lệ tăng trưởng chuẩn** dựa trên mẫu số âm nếu quy ước nghiệp vụ chưa định nghĩa rõ.

Một số ngành dùng tỷ lệ chuẩn hóa theo \(|X_0|\), phần trăm trên doanh thu, hoặc thước đo khác cho giá trị có dấu. Chúng là **định nghĩa khác**, phải nêu công thức, không được tự thay vào “% tăng trưởng” truyền thống.

### 7.3. Thiếu dữ liệu khác số 0

Nếu kỳ gốc thiếu vì log chưa được thu thập, **không** thay bằng 0 rồi báo không tính được tăng trưởng, cũng không tự bỏ kỳ đó. Trước hết phải phân biệt:

| Tình trạng T0 | Ý nghĩa | Cách báo |
| --- | --- | --- |
| T0 = 0 và đã xác minh | Thực sự không có sự kiện | Chênh tuyệt đối; % thay đổi không xác định |
| T0 = NA | Chưa biết hoặc nguồn lỗi | Gắn thiếu/chưa đủ dữ liệu; chưa so sánh được |
| T0 âm hợp lệ | Ví dụ lợi nhuận ròng | Báo giá trị có dấu và chênh tuyệt đối |
| T0 là tỷ lệ nhưng mẫu số bằng 0 | Tỷ lệ tự nó chưa xác định | Không lấy tỷ lệ ấy để tính pp hoặc relative lift |

### 7.4. Chiều so sánh không đối xứng

Nếu một chỉ tiêu từ 100 giảm xuống 80, mức giảm so với T0 là **−20%**. Để từ 80 trở lại 100, mức tăng so với nền **80** là **+25%**:

\[
100\xrightarrow{-20\%}80
\xrightarrow{+25\%}100.
\]

Do đó không thể “cộng \(-20\%\) và \(+25\%\) bằng \(+5\%\)” rồi kết luận giá trị tăng 5%. Hệ số đúng là \(0{,}8\times1{,}25=1\), nên **thay đổi tích lũy bằng 0%**.

Với nhiều kỳ có mốc dương, hệ số thay đổi tích lũy:

\[
F_{\text{toàn kỳ}}=\prod_t(1+g_t/100).
\]

Không nhầm tích lũy nhiều kỳ với tổng các phần trăm thay đổi theo kỳ, đặc biệt khi sự biến động lớn.

## 8. Đơn vị, chiều dài kỳ và mốc so sánh

Một phép tính đúng số học vẫn có thể vô nghĩa nếu hai số không cùng phạm vi.

### 8.1. Kỳ có độ dài khác nhau

Ví dụ tuần A có 70 booking trong **7 ngày**, kỳ B có 100 booking trong **10 ngày**:

- Thay đổi tuyệt đối số booking: **+30**, tương đối \(+42{,}86\%\).
- Nhưng **booking/ngày** của cả hai kỳ đều bằng **10/ngày**.

Nếu câu hỏi là năng suất/nhu cầu mỗi ngày, so tổng 7 ngày với tổng 10 ngày sẽ tạo tăng trưởng giả. Cần **chuẩn hóa về cùng đơn vị thời gian** hoặc so cùng độ dài kỳ; khi có mùa vụ/ngày trong tuần phải kiểm tra thêm cơ cấu lịch.

### 8.2. Mốc so sánh khác nhau

- **WoW (week over week):** tuần hiện tại so với tuần ngay trước, cùng quy tắc chốt.
- **MoM (month over month):** tháng này so tháng trước; có thể khác số ngày.
- **YoY (year over year):** cùng kỳ năm trước, cần xử lý lịch nghỉ/mùa vụ và thay đổi định nghĩa.
- **So với mục tiêu:** \(\text{actual}-\text{target}\) hoặc \((\text{actual}-\text{target})/\text{target}\). Đây là chênh lệch so **mục tiêu**, không phải tăng trưởng theo thời gian.
- **So với nhóm đối chứng:** treatment − control. Chênh quan sát theo nhóm có thể biểu diễn bằng tuyệt đối/pp/tương đối, nhưng suy luận tác động cần thiết kế thống kê.

Mỗi bảng kết quả nên ghi rõ **baseline**: kỳ nào, phân khúc nào, phiên bản metric nào; nếu không, người đọc có thể hiểu khác nhau dù cùng một con số +10%.

### 8.3. Đơn vị tiền tệ và thay đổi danh nghĩa so với thực

Tổng giá trị giao dịch tăng từ 100 lên 110 triệu VND là **+10 triệu VND (+10%) danh nghĩa**. Nếu mục tiêu là sức mua thực tế hoặc hiệu quả kinh doanh qua thời gian dài, có thể cần điều chỉnh lạm phát, thay đổi tỷ giá, giá/phí và cơ cấu mặt hàng. Không tự gọi thay đổi danh nghĩa là tăng trưởng thực.

Đối với tỷ lệ tiền như biên lợi nhuận (%), so 12% và 15% thì chênh là **+3 pp**, còn tăng tương đối của **biên lợi nhuận** là \(3/12=25\%\). Hai đại lượng trả lời hai câu hỏi khác nhau.

## 9. Thực hành pandas: tính và đối soát tuyệt đối, tương đối, pp

Các ví dụ được thiết kế tự chứa; người học có thể tạo notebook Python và chạy các ô theo thứ tự. Phần mã trong bài là **hướng dẫn thực hành**, chưa đại diện cho kiểm thử runtime hoặc Content QA chuyên môn của quy trình xuất bản.

### Ô 1 — Tạo bảng số liệu theo kỳ và kênh

~~~python
import numpy as np
import pandas as pd

data = pd.DataFrame(
    [
        ("T0", "organic", 600, 90),
        ("T0", "paid",    400, 20),
        ("T1", "organic", 500, 85),
        ("T1", "paid",    700, 35),
    ],
    columns=[
        "period", "channel",
        "sessions", "converted_sessions",
    ],
)

periods = ["T0", "T1"]
channels = ["organic", "paid"]

assert data.shape == (4, 4)
assert not data[["period", "channel"]].duplicated().any()
assert not data.isna().any().any()
assert data["period"].isin(periods).all()
assert data["channel"].isin(channels).all()
assert data["sessions"].gt(0).all()
assert data["converted_sessions"].ge(0).all()
assert (
    data["converted_sessions"] <= data["sessions"]
).all()

# Một hàng cho mỗi tổ hợp kỳ × kênh; không thiếu nhóm.
assert set(
    map(tuple, data[["period", "channel"]].to_numpy())
) == {
    ("T0", "organic"), ("T0", "paid"),
    ("T1", "organic"), ("T1", "paid"),
}

data["cvr"] = (
    data["converted_sessions"] / data["sessions"]
)
print(data.to_string(index=False))
~~~

**Kết quả kỳ vọng:** bốn dòng T0 organic 15%, T0 paid 5%, T1 organic 17%, T1 paid 5%. Nếu dữ liệu thực có nhóm kênh khác hoặc không xác định, phải quyết định chính sách phân loại thay vì loại bỏ âm thầm khi lập bảng tổng.

### Ô 2 — Tổng theo kỳ và tỷ lệ trên tổng tử số/mẫu số

~~~python
period_report = (
    data.groupby("period", as_index=False)
    .agg(
        sessions=("sessions", "sum"),
        converted_sessions=("converted_sessions", "sum"),
    )
    .assign(
        cvr=lambda d: d["converted_sessions"] / d["sessions"]
    )
    .set_index("period")
    .reindex(periods)
)

print(period_report)

assert period_report["sessions"].tolist() == [1000, 1200]
assert period_report["converted_sessions"].tolist() == [110, 120]
np.testing.assert_allclose(
    period_report["cvr"].to_numpy(), [0.11, 0.10]
)
~~~

Không dùng `data.groupby("period")["cvr"].mean()` để lấy CVR toàn kỳ: cách đó sẽ đặt trọng số bằng nhau cho organic và paid, trong khi số phiên khác nhau.

### Ô 3 — Hàm tính thay đổi có chính sách cho mẫu số khó

~~~python
def absolute_change(new_value, baseline):
    """Chênh có dấu; giữ nguyên đơn vị của chỉ số."""
    return new_value - baseline

def relative_change_pct(new_value, baseline):
    """
    Chính sách cho KPI không âm:
    chỉ báo % tăng trưởng nếu baseline > 0 và cả hai là số hữu hạn.
    Baseline 0/âm hoặc giá trị thiếu -> NaN, không suy diễn.
    """
    if not (
        np.isfinite(new_value) and
        np.isfinite(baseline)
    ):
        return np.nan
    if baseline <= 0:
        return np.nan
    return 100 * (new_value - baseline) / baseline

def percentage_point_change(new_rate, old_rate):
    """Đầu vào là tỷ lệ dạng 0..1; đầu ra là điểm phần trăm."""
    if not (
        np.isfinite(new_rate) and
        np.isfinite(old_rate)
    ):
        return np.nan
    return 100 * (new_rate - old_rate)

assert absolute_change(120, 110) == 10
assert np.isclose(relative_change_pct(120, 110), 9.09090909)
assert np.isnan(relative_change_pct(20, 0))
assert np.isnan(relative_change_pct(2, -5))
assert np.isclose(
    percentage_point_change(0.10, 0.11), -1.0
)
~~~

**Vì sao chính sách này không cố tính % ở baseline âm?** Phép chia theo số âm vẫn có thể cho một con số đại số, nhưng cách gọi “tăng trưởng %” thường dễ hiểu sai với lợi nhuận/lỗ hoặc giá trị đổi dấu. Hàm chủ động trả `NaN` để buộc người viết báo **chênh tuyệt đối và diễn giải nghiệp vụ**. Các ngành có thể có quy tắc riêng cho số âm, nhưng phải đặt tên và tài liệu hóa rõ.

### Ô 4 — Tính chỉ số tổng và tạo bảng so sánh

~~~python
t0 = period_report.loc["T0"]
t1 = period_report.loc["T1"]

comparison = pd.DataFrame([
    {
        "metric": "sessions",
        "T0": t0["sessions"],
        "T1": t1["sessions"],
        "absolute_change": absolute_change(
            t1["sessions"], t0["sessions"]
        ),
        "relative_change_pct": relative_change_pct(
            t1["sessions"], t0["sessions"]
        ),
        "unit_of_abs_change": "sessions",
    },
    {
        "metric": "converted_sessions",
        "T0": t0["converted_sessions"],
        "T1": t1["converted_sessions"],
        "absolute_change": absolute_change(
            t1["converted_sessions"], t0["converted_sessions"]
        ),
        "relative_change_pct": relative_change_pct(
            t1["converted_sessions"], t0["converted_sessions"]
        ),
        "unit_of_abs_change": "converted sessions",
    },
    {
        "metric": "cvr",
        "T0": t0["cvr"],
        "T1": t1["cvr"],
        "absolute_change": percentage_point_change(
            t1["cvr"], t0["cvr"]
        ),
        "relative_change_pct": relative_change_pct(
            t1["cvr"], t0["cvr"]
        ),
        "unit_of_abs_change": "pp",
    },
])

print(comparison.round(3).to_string(index=False))

assert comparison["metric"].tolist() == [
    "sessions", "converted_sessions", "cvr"
]
np.testing.assert_allclose(
    comparison["absolute_change"].to_numpy(),
    [200.0, 10.0, -1.0]
)
np.testing.assert_allclose(
    comparison["relative_change_pct"].to_numpy(),
    [20.0, 1000 / 110, -100 / 11]
)
~~~

Trong bảng này, cột `absolute_change` có **đơn vị khác nhau theo từng dòng**: 200 phiên, 10 phiên chuyển đổi và −1 pp. Không cộng ba dòng với nhau để tạo một KPI tổng.

### Ô 5 — Tách so sánh theo kênh bằng khóa rõ

~~~python
base = (
    data.loc[data["period"].eq("T0")]
    .set_index("channel")
    .reindex(channels)
)
current = (
    data.loc[data["period"].eq("T1")]
    .set_index("channel")
    .reindex(channels)
)

assert base.index.equals(current.index)
assert not base[["sessions", "converted_sessions"]].isna().any().any()
assert not current[["sessions", "converted_sessions"]].isna().any().any()

channel_compare = pd.DataFrame(index=channels)
channel_compare.index.name = "channel"

channel_compare["sessions_T0"] = base["sessions"]
channel_compare["sessions_T1"] = current["sessions"]
channel_compare["delta_sessions"] = (
    current["sessions"] - base["sessions"]
)
channel_compare["sessions_growth_pct"] = (
    100 * channel_compare["delta_sessions"]
    / base["sessions"]
)
channel_compare["converted_T0"] = base["converted_sessions"]
channel_compare["converted_T1"] = current["converted_sessions"]
channel_compare["delta_converted"] = (
    current["converted_sessions"] -
    base["converted_sessions"]
)
channel_compare["converted_growth_pct"] = (
    100 * channel_compare["delta_converted"]
    / base["converted_sessions"]
)
channel_compare["cvr_T0"] = base["cvr"]
channel_compare["cvr_T1"] = current["cvr"]
channel_compare["delta_cvr_pp"] = (
    100 * (current["cvr"] - base["cvr"])
)
channel_compare["cvr_relative_change_pct"] = (
    100 * (current["cvr"] - base["cvr"]) / base["cvr"]
)

print(channel_compare.round(3))

np.testing.assert_allclose(
    channel_compare["delta_sessions"], [-100, 300]
)
np.testing.assert_allclose(
    channel_compare["delta_converted"], [-5, 15]
)
np.testing.assert_allclose(
    channel_compare["delta_cvr_pp"], [2.0, 0.0]
)
np.testing.assert_allclose(
    channel_compare["cvr_relative_change_pct"],
    [100 * 2 / 15, 0]
)
~~~

**Giới hạn của phép chia theo kênh:** ở dữ liệu minh họa mọi giá trị nền đều dương, nên có thể chia trực tiếp. Với dữ liệu thật, khi nhóm có số chuyển đổi bằng 0 ở T0, phải dùng cùng **chính sách chia an toàn** như ở Ô 3, không để `inf` xuất hiện rồi tự điền một số không có ý nghĩa.

### Ô 6 — Đối soát số lượng và tỷ lệ có trọng số

~~~python
# Chênh tuyệt đối các nhóm cộng ra chênh tổng nếu nhóm không chồng lấp.
assert int(channel_compare["delta_sessions"].sum()) == 200
assert int(channel_compare["delta_converted"].sum()) == 10

# Gộp CVR đúng: cộng tử số rồi chia mẫu số.
t0_weighted_cvr = (
    base["converted_sessions"].sum() /
    base["sessions"].sum()
)
t1_weighted_cvr = (
    current["converted_sessions"].sum() /
    current["sessions"].sum()
)

assert np.isclose(t0_weighted_cvr, 0.11)
assert np.isclose(t1_weighted_cvr, 0.10)

# Không dùng trung bình không trọng số các CVR kênh.
t0_unweighted_cvr = base["cvr"].mean()
t1_unweighted_cvr = current["cvr"].mean()

assert np.isclose(t0_unweighted_cvr, 0.10)
assert np.isclose(t1_unweighted_cvr, 0.11)
assert not np.isclose(t0_unweighted_cvr, t0_weighted_cvr)
assert not np.isclose(t1_unweighted_cvr, t1_weighted_cvr)
~~~

T0 nếu lấy trung bình đơn giản hai kênh sẽ cho 10%, **thấp hơn** CVR gộp thật 11%; T1 trung bình đơn giản cho 11%, **cao hơn** CVR gộp thật 10%. Nếu chỉ nhìn hai con số trung bình không trọng số, người viết thậm chí có thể báo **tăng 1 pp** khi thực tế tỷ lệ gộp **giảm 1 pp**.

### Ô 7 — Kiểm tra hai ví dụ biên

~~~python
edge_cases = pd.DataFrame(
    [
        # metric, baseline, current
        ("new_product_bookings", 0, 20),
        ("net_profit_million_vnd", -5, 2),
        ("stable_zero", 0, 0),
        ("tickets", 100, 80),
    ],
    columns=["metric", "T0", "T1"],
)

edge_cases["absolute_change"] = (
    edge_cases["T1"] - edge_cases["T0"]
)
edge_cases["relative_change_pct"] = [
    relative_change_pct(new, old)
    for old, new in zip(edge_cases["T0"], edge_cases["T1"])
]

assert edge_cases["absolute_change"].tolist() == [
    20, 7, 0, -20
]
assert edge_cases["relative_change_pct"].isna().sum() == 3
assert np.isclose(
    edge_cases.loc[
        edge_cases["metric"].eq("tickets"),
        "relative_change_pct",
    ].iloc[0],
    -20.0,
)

print(edge_cases)
~~~

Không dùng `fillna(0)` trên cột phần trăm thay đổi ở đây. **Không xác định** và **bằng 0%** là hai trạng thái khác nhau, có hậu quả khác nhau cho dashboard và logic cảnh báo.

### Ô 8 — Tạo báo cáo có đơn vị và nhãn rõ

~~~python
report = pd.DataFrame([
    {
        "metric": "sessions",
        "baseline": "T0",
        "current": "T1",
        "unit": "sessions",
        "delta": 200,
        "delta_unit": "sessions",
        "growth_pct": 20.0,
    },
    {
        "metric": "converted_sessions",
        "baseline": "T0",
        "current": "T1",
        "unit": "converted sessions",
        "delta": 10,
        "delta_unit": "converted sessions",
        "growth_pct": 100 * 10 / 110,
    },
    {
        "metric": "conversion_rate",
        "baseline": "T0",
        "current": "T1",
        "unit": "%",
        "delta": -1.0,
        "delta_unit": "pp",
        "growth_pct": 100 * (0.10 - 0.11) / 0.11,
    },
])

assert report.shape == (3, 7)
assert report["delta_unit"].tolist() == [
    "sessions", "converted sessions", "pp"
]

print(report.round({"growth_pct": 2}).to_string(index=False))
~~~

Một bảng chỉ ghi “Δ = −1,00” mà không có cột **pp**, tỷ lệ T0/T1 hoặc định nghĩa CVR là bảng **dễ bị hiểu sai**. Nên hiển thị cả giá trị cũ/mới, đơn vị và mẫu số khi trình bày cho người kinh doanh.

## 10. Trình bày kết quả: tránh biểu đồ và câu chữ gây ngộ nhận

### 10.1. Cách viết một câu báo cáo tốt

Một câu đầy đủ nên có:

1. **Tên KPI và grain:** số phiên chuyển đổi, không phải số booking.
2. **Hai kỳ so sánh:** T0 01–07/11/2026; T1 08–14/11/2026.
3. **Giá trị gốc và mới:** 110 → 120 phiên chuyển đổi.
4. **Thay đổi tuyệt đối:** +10 phiên.
5. **Thay đổi tương đối:** +9,09% so với T0.
6. **Mẫu số/cấu trúc liên quan:** tổng phiên tăng 1.000 → 1.200 (+20%), nên CVR giảm 11% → 10% (−1 pp).
7. **Giới hạn:** mô tả quan sát, chưa xác định nguyên nhân hoặc ý nghĩa thống kê.

Ví dụ:

> Trong hai tuần giả định có cùng độ dài, số phiên chuyển đổi tăng từ 110 lên 120 (**+10 phiên; +9,09%**). Tuy nhiên, tổng phiên tăng nhanh hơn, từ 1.000 lên 1.200 (**+20%**), khiến CVR gộp giảm từ 11,00% còn 10,00% (**−1,00 điểm phần trăm; −9,09% tương đối**). Cơ cấu phiên giữa organic và paid cũng thay đổi; cần kiểm tra thêm chất lượng nguồn và các phân khúc trước khi kết luận nguyên nhân.

### 10.2. Trực quan hóa phù hợp

- Với **số lượng**: biểu đồ cột cho giá trị T0/T1 và nhãn chênh lệch theo đơn vị; bắt đầu trục số lượng tại 0 nếu muốn so độ cao cột trực quan.
- Với **tỷ lệ**: biểu đồ chấm hoặc đường nối T0/T1 cho từng kênh, ghi giá trị % và **delta pp**; dùng cùng thang đo để không phóng đại khác biệt.
- Với **tương đối**: bảng hoặc thanh phân kỳ cho % thay đổi, **đi kèm baseline**, nhất là nhóm có mẫu nhỏ.
- Không ghép 200 phiên, +9,09% và −1 pp lên một trục tung không chú thích. Các đại lượng **khác đơn vị** không thể đọc trực tiếp từ cùng một thang đo.

### 10.3. Tránh chọn mốc có lợi để tạo chuyện tăng trưởng

Tăng trưởng WoW có thể dương trong khi YoY âm. Một sản phẩm có thể tăng 100% từ 1 lên 2 và vẫn kém mục tiêu 100 booking. Cần trình bày các mốc nhất quán với câu hỏi, không chọn giai đoạn thấp bất thường để làm phần trăm tăng trông ấn tượng hơn.

## 11. Khi nào cần thêm phân tích thống kê?

Thay đổi tuyệt đối và tương đối là **thống kê mô tả**, không tự trả lời:

- Chênh lệch có khả năng chỉ là biến động ngẫu nhiên hay không?
- Có thể suy rộng cho phiên/người dùng tương lai không?
- Kênh hoặc sản phẩm đã **gây ra** thay đổi hay chỉ đồng biến?
- Có thay đổi tracking, chiến dịch, mùa vụ hoặc phân bổ khách không?
- Lợi ích kinh tế có lớn hơn chi phí và rủi ro không?

Với CVR, số tử số và mẫu số được đo từ phiên truy cập có thể **không độc lập** nếu một người tạo nhiều phiên; nguồn, ngày, vùng và sản phẩm cũng có thể làm kết quả phụ thuộc. Khi cần suy luận, hãy xác định **đơn vị thống kê** và thiết kế kiểm định phù hợp, ước lượng độ bất định, hiệu ứng tuyệt đối/relative lift cùng nhau. Không tự suy ra “khác biệt có ý nghĩa” chỉ từ +2 pp.

Nếu đây là **thí nghiệm A/B**, cần kiểm tra ngẫu nhiên hóa, mẫu số đúng với đơn vị phân bổ, dữ liệu mất, thời gian đủ dài và quy trình phân tích được xác định trước; không chỉ dùng bảng tóm tắt để khẳng định tác động.

Nếu đây là **dự báo**, cần xem xu hướng nhiều kỳ, cơ cấu, mùa vụ, các thay đổi quy trình đo lường và độ ổn định của tỷ lệ. Tăng trưởng một tuần **không** phải tốc độ tăng trưởng bền vững để nhân cho mọi kỳ tiếp theo.

## 12. Checklist trước khi công bố một con số thay đổi

- [ ] Đã ghi **tên KPI, định nghĩa, grain, đơn vị và phiên bản metric**.
- [ ] Giá trị T0 và T1 cùng phạm vi, cùng quy tắc tính, cùng cách chốt dữ liệu.
- [ ] Mốc baseline rõ: tuần trước, tháng trước, cùng kỳ năm trước, nhóm đối chứng hay mục tiêu.
- [ ] Chênh tuyệt đối được tính **T1 − T0**, có **dấu và đơn vị**.
- [ ] % thay đổi lấy **T0 làm mẫu số** và chỉ báo khi mẫu số/định nghĩa cho phép.
- [ ] Với **tỷ lệ**, ghi cả mức % trước/sau, **delta pp** và relative lift nếu cần.
- [ ] Với T0 bằng 0, âm hoặc thiếu, có **chính sách** rõ thay vì dùng phép chia vô nghĩa.
- [ ] Không cộng các phần trăm theo nhóm; tổng được đối soát bằng tử số/mẫu số hoặc chỉ số có trọng số.
- [ ] Độ dài kỳ, ngày trong tuần, timezone, độ trễ ghi nhận và thay đổi cơ cấu được kiểm tra.
- [ ] Nhóm nhỏ có số đếm nền đi kèm để tránh phóng đại % tăng.
- [ ] Không diễn giải dấu dương/âm thành tốt/xấu nếu chưa hiểu mục tiêu.
- [ ] Báo rõ **mô tả khác suy luận thống kê và nhân quả**, không kết luận vượt dữ liệu.

## 13. Bài tập thực hành

**Bài 1 — Cùng delta, khác phần trăm.** Một phân khúc từ 30 lên 45 booking; phân khúc khác từ 300 lên 315 booking. Tính chênh tuyệt đối và tăng tương đối của mỗi phân khúc. Nếu tuyển nhân sự để xử lý lượt đặt tăng thêm, số nào có ích hơn? Nếu so tốc độ tăng của hai nhóm, số nào có ích hơn?

**Bài 2 — Phần trăm hay pp?** Một nhóm có tỷ lệ hoàn thành 40% ở T0 và 50% ở T1. Hãy tính (a) thay đổi điểm phần trăm, (b) thay đổi tương đối của tỷ lệ, (c) hệ số của tỷ lệ. Giải thích vì sao “tăng 10%” là diễn đạt dễ hiểu sai.

**Bài 3 — Hai KPI đi ngược chiều.** Tổng phiên tăng từ 1.000 lên 1.200, phiên chuyển đổi từ 110 lên 120. Tính chênh tuyệt đối và tương đối của hai số đếm, CVR trước/sau, delta pp và relative lift của CVR. Một quản lý nói “hiệu suất tốt hơn vì có thêm 10 chuyển đổi” — cần bổ sung gì?

**Bài 4 — Đối chiếu kênh.** Từ bảng organic/paid ở phần 5, tính chênh tuyệt đối của từng kênh, % tăng trưởng từng kênh, CVR gộp T0/T1. Chứng minh rằng chênh chuyển đổi theo kênh cộng được ra +10, nhưng phần trăm tăng trưởng kênh **không** cộng ra +9,09%.

**Bài 5 — Baseline bằng 0.** Một dịch vụ mới từ 0 lên 12 booking. Hãy ghi một câu báo cáo chuẩn có giá trị cũ, giá trị mới, chênh tuyệt đối và cách xử lý phần trăm tăng trưởng. Tại sao không ghi “tăng 100%”?

**Bài 6 — Giá trị âm.** Lợi nhuận ròng từ −10 triệu lên +5 triệu VND. Chênh tuyệt đối là bao nhiêu? Có nên dùng công thức phần trăm tăng trưởng chuẩn rồi gọi kết quả là cải thiện hay không?

**Bài 7 — Tăng/giảm liên tiếp.** Một chỉ số từ 250 giảm 20%, sau đó tăng 25% so với mức mới. Giá trị cuối bằng bao nhiêu? Tổng thay đổi tương đối so với ban đầu là bao nhiêu? Vì sao không cộng hai phần trăm?

**Bài 8 — Kỳ so sánh không cùng độ dài.** Kỳ A có 140 booking trong 7 ngày; kỳ B có 240 booking trong 12 ngày. Tính tăng trưởng tổng và thay đổi booking/ngày. Có đủ căn cứ nói mức hoạt động hằng ngày tăng chưa?

**Bài 9 — Trình bày báo cáo.** Sửa câu mơ hồ “Tỷ lệ chuyển đổi giảm 1% nhưng số lượng tăng 9%” thành một đoạn có tỷ lệ gốc/mới, pp, thay đổi tương đối, số phiên, số chuyển đổi và giới hạn suy luận.

### Đáp án tự đối chiếu

1. **Bài 1:** Cả hai đều **+15 booking**. Nhóm 30 → 45 tăng **+50%**; nhóm 300 → 315 tăng **+5%**. Lập kế hoạch tải công việc xem số tuyệt đối, so tốc độ tương đối xem % kèm baseline.
2. **Bài 2:** Tỷ lệ tăng **+10 pp**, tăng tương đối \((50-40)/40=+25\%\), hệ số \(50/40=1{,}25\). Cụm “tăng 10%” có thể bị hiểu là từ 40% lên 44%.
3. **Bài 3:** Phiên **+200 (+20%)**, phiên chuyển đổi **+10 (+9,09%)**, CVR **11% → 10%**, **−1,00 pp** và **−9,09% tương đối**. Không đủ bằng chứng hiệu suất tốt hơn; cần xét mẫu số và cơ cấu/độ bất định.
4. **Bài 4:** Organic chuyển đổi **90 → 85**, **−5 (−5,56%)**; paid **20 → 35**, **+15 (+75%)**. Tổng **−5 + 15 = +10**, tăng \(10/110\approx9{,}09\%\). CVR gộp **11% → 10%**. Không cộng \(-5{,}56\%\) với \(+75\%\) vì khác mẫu số.
5. **Bài 5:** “Số booking tăng từ 0 lên 12 (**+12 booking**); **không tính phần trăm thay đổi** vì kỳ gốc bằng 0.” Không thể dùng mẫu số 0 trong công thức chuẩn.
6. **Bài 6:** Chênh tuyệt đối \(5-(-10)=\) **+15 triệu VND**, từ lỗ sang lãi. % tăng trưởng chuẩn trên kỳ gốc âm không phản ánh trực giác cải thiện; cần định nghĩa thước đo riêng nếu muốn dùng.
7. **Bài 7:** \(250\times0{,}8\times1{,}25=250\), trở về đúng mức ban đầu, thay đổi toàn kỳ **0%**, không phải +5%.
8. **Bài 8:** Tổng từ 140 lên 240, **+100 booking**, tăng tương đối \(100/140\approx71{,}43\%\). Nhưng cả hai có **20 booking/ngày**, thay đổi bình quân ngày **0**. Vẫn cần xem mùa vụ/chất lượng dữ liệu để kết luận sâu hơn.
9. **Bài 9:** Có thể viết: “T0 có 110/1.000 phiên chuyển đổi (**11,00%**), T1 có 120/1.200 (**10,00%**). Số chuyển đổi **+10 (+9,09%)**, số phiên **+200 (+20%)**; CVR **−1,00 pp (−9,09% tương đối)**. Đây là mô tả; chưa đủ căn cứ về nhân quả hoặc ý nghĩa thống kê.”

## Ghi nhớ

- **Thay đổi tuyệt đối = T1 − T0**, giữ đúng đơn vị của KPI; cho biết **thêm/bớt bao nhiêu**.
- **Thay đổi tương đối = (T1 − T0)/T0**, khi baseline phù hợp và dương; cho biết **lớn bao nhiêu so với mức gốc**.
- **Điểm phần trăm không phải phần trăm tăng trưởng**: 8% → 10% là **+2 pp**, nhưng **+25% tương đối**.
- **Số lượng tăng không có nghĩa tỷ lệ tăng**: ví dụ chuyển đổi 110 → 120 nhưng CVR 11% → 10%.
- **Không cộng tỷ lệ % tăng trưởng theo nhóm** và không lấy trung bình CVR nhóm thiếu trọng số; đối soát số đếm và mẫu số.
- **Baseline bằng 0/âm/thiếu** cần quy tắc diễn giải; không thay giá trị không xác định bằng 0% cho đẹp dashboard.
- **Cùng mốc, cùng phạm vi, cùng đơn vị và cùng cửa sổ thời gian** là điều kiện tối thiểu để phép so sánh có nghĩa.
- **Phần trăm mô tả không chứng minh nguyên nhân**; để ra quyết định cần thêm độ bất định, chất lượng dữ liệu và bối cảnh kinh doanh.

Khi làm DATA_ANALYTICS, một câu hỏi nhỏ — **“Tăng bao nhiêu đơn vị, tăng bao nhiêu so với mốc nào, và có đổi mẫu số không?”** — giúp tránh nhiều sai lầm trước khi bước sang phân tích sâu hơn hoặc viết khuyến nghị.
