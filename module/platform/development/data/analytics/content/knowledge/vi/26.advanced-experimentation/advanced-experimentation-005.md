# Phân tích tỷ số của hai tổng khi đơn vị đo khác đơn vị ngẫu nhiên hóa

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đơn vị ngẫu nhiên hóa**, **đơn vị đo sự kiện**, **đơn vị tổng hợp** và **quần thể mục tiêu** khi một đối tượng có nhiều lượt hiển thị, giao dịch hoặc phiên.
2. Định nghĩa và tính **ratio-of-totals** như CTR, doanh thu/đơn, chi phí/giao dịch, đồng thời phân biệt nó với **mean-of-cluster-ratios** và **mean trên đơn vị ngẫu nhiên hóa**.
3. Giải thích vì sao kiểm định trên từng impression, lượt click hoặc đơn hàng như những đối tượng độc lập có thể tạo **pseudoreplication** khi treatment được phân theo người dùng/cửa hàng.
4. Dẫn xuất **delta method và cluster-level linearization** cho tỷ số hai tổng; tính SE chênh lệch A/B đúng cấp ngẫu nhiên hóa và nêu rõ giả định của công thức.
5. Thực hành **bootstrap theo cụm** và **randomization/permutation test** theo thiết kế thực nghiệm, phân biệt kiểm định **sharp null** và suy luận về hiệu ratio quần thể.
6. Nhận diện **cụm không đều**, denominator bị treatment ảnh hưởng, denominator bằng 0, số cụm nhỏ, thiết kế phân tầng/ghép cặp và những giới hạn của khoảng tin cậy xấp xỉ.
7. Viết mã **Python và R** từ dữ liệu tổng hợp theo cửa hàng, đối soát số liệu, diễn giải kết quả cho quyết định kinh doanh cùng guardrails.

Trong module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trong chương **Thử nghiệm nâng cao**, điều khó không chỉ là tính một tỷ số mà là hiểu **tỷ số ấy đang gán trọng số cho ai, và ai thực sự được ngẫu nhiên hóa**.

**Thông điệp xuyên suốt:** Nếu treatment được phân ở cấp **cửa hàng**, thì 1.600 lượt hiển thị từ 16 cửa hàng **không tự trở thành 1.600 lần ngẫu nhiên hóa độc lập**. Ratio có thể được tính từ toàn bộ impressions, nhưng sai số chuẩn, bootstrap và phép kiểm định phải tôn trọng cấu trúc ngẫu nhiên hóa và các giả định phụ thuộc.

## 1. Bài toán: thử giao diện đề xuất ở các cửa hàng

Giả sử một nền tảng số muốn triển khai một giao diện đề xuất sản phẩm mới tại các **cửa hàng/điểm vận hành**. Vì cùng cửa hàng sử dụng chung cấu hình, phiên bản được ngẫu nhiên hóa **theo store_id**, không phải theo lượt hiển thị.

> “Giao diện B có làm tỷ lệ nhấp trên mỗi lượt hiển thị hợp lệ cao hơn giao diện A không? Sự thay đổi ấy đáng tin tới đâu khi mỗi cửa hàng có số lượt hiển thị khác nhau?”

**Thiết kế minh họa:**

- **16 cửa hàng độc lập theo giả định học tập**, phân bổ ngẫu nhiên hoàn toàn **8 cửa hàng A và 8 cửa hàng B**.
- Mỗi cửa hàng chỉ thuộc **một arm** trong toàn bộ kỳ đo.
- Cửa sổ đo, loại impression được tính và định nghĩa click nhất quán giữa các arm.
- Một impression trong ví dụ có tối đa một click được ghi nhận, nên \(0\le X_i\le D_i\).
- Không giả định từng impression độc lập; các impression trong cùng cửa hàng có thể phụ thuộc cùng điều kiện vận hành.
- Không có crossover, mất log theo arm hoặc spillover giữa cửa hàng trong mô hình minh họa.
- **Toàn bộ số liệu là giả định phục vụ bài học**, không phải thông tin hoạt động thực tế của Rental App.

**Đơn vị ngẫu nhiên hóa:** cửa hàng. **Đơn vị đo:** impression và click trên impression. **Đơn vị tổng hợp để suy luận:** các tổng theo cửa hàng. **Chỉ số chính:** CTR theo **ratio of sums**; những chỉ số như clicks/store và impressions/store được dùng để diễn giải.

### 1.1. Bảng dữ liệu theo cửa hàng

| store_id | Arm | Impressions \(D_i\) | Clicks \(X_i\) | CTR tại cửa hàng |
| --- | --- | ---: | ---: | ---: |
| A01 | A | 40 | 8 | 20,00% |
| A02 | A | 60 | 15 | 25,00% |
| A03 | A | 80 | 18 | 22,50% |
| A04 | A | 100 | 20 | 20,00% |
| A05 | A | 120 | 20 | 16,67% |
| A06 | A | 140 | 22 | 15,71% |
| A07 | A | 160 | 24 | 15,00% |
| A08 | A | 100 | 23 | 23,00% |
| B01 | B | 50 | 11 | 22,00% |
| B02 | B | 70 | 19 | 27,14% |
| B03 | B | 90 | 20 | 22,22% |
| B04 | B | 110 | 25 | 22,73% |
| B05 | B | 130 | 28 | 21,54% |
| B06 | B | 150 | 30 | 20,00% |
| B07 | B | 120 | 27 | 22,50% |
| B08 | B | 80 | 20 | 25,00% |

Tỷ lệ tại từng cửa hàng được làm tròn **chỉ để trình bày**; toàn bộ tính toán dùng **clicks và impressions nguyên gốc**, không tính lại từ phần trăm đã làm tròn.

### 1.2. Đối soát tổng

| Đại lượng | A | B |
| --- | ---: | ---: |
| **Số cửa hàng được ngẫu nhiên hóa** | **8** | **8** |
| **Tổng impressions** | **800** | **800** |
| **Tổng clicks** | **150** | **180** |
| **Impressions/cửa hàng bình quân** | **100** | **100** |
| **Clicks/cửa hàng bình quân** | **18,75** | **22,50** |

Toàn bộ thí nghiệm có **16 cửa hàng, 1.600 impressions, 330 clicks**. Các tổng sự kiện dùng để tính CTR, còn **16 cửa hàng** mới là số đơn vị được phân nhóm.

**Chất lượng dữ liệu cần xác minh trước khi phân tích:** store_id không trùng, assignment trước exposure, impressions và clicks không âm, clicks không lớn hơn impressions theo định nghĩa bài, dữ liệu đủ cửa sổ, cửa hàng không đổi arm, không có tracking loss khác biệt giữa A và B.

## 2. Ba loại tỷ lệ/trung bình dễ bị nhầm

### 2.1. Ratio of totals — tỷ số của hai tổng

Đặt \(X_i=\) số clicks ở cửa hàng i và \(D_i=\) số impressions ở cửa hàng i. Trong arm \(g\):

\[
\boxed{
\widehat R_g
=\frac{\sum_{i:A_i=g}X_i}
{\sum_{i:A_i=g}D_i}
=\frac{\overline X_g}{\overline D_g},
}
\]

miễn là \(\sum_iD_i>0\).

Đây là **ratio-of-totals**. Với CTR, mỗi impression góp một đơn vị vào mẫu số. Cửa hàng nhiều impressions có trọng số lớn hơn.

Áp dụng:

\[
\widehat R_A=\frac{150}{800}=0{,}1875=\boxed{18{,}75\%},
\]

\[
\widehat R_B=\frac{180}{800}=0{,}225=\boxed{22{,}50\%}.
\]

**Chênh lệch tuyệt đối**:

\[
\boxed{
\widehat\Delta=\widehat R_B-\widehat R_A
=0{,}225-0{,}1875
=0{,}0375=+3{,}75\ \text{điểm phần trăm (pp)}.
}
\]

**Relative lift**:

\[
\frac{0{,}225-0{,}1875}{0{,}1875}
=0{,}20=\boxed{+20\%}.
\]

**+3,75 pp** là **absolute difference**; **+20%** là **relative lift**. Không được viết “CTR tăng 20 điểm phần trăm” trong trường hợp này.

### 2.2. Mean of store CTRs — trung bình tỷ lệ từng cửa hàng

Nếu muốn **mỗi cửa hàng có trọng số bằng nhau**, một estimand khác là:

\[
\boxed{
\widehat M_g=\frac1{n_g}
\sum_{i:A_i=g}\frac{X_i}{D_i},
}
\]

với quy tắc rõ ràng nếu \(D_i=0\).

Từ dữ liệu:

\[
\widehat M_A\approx\boxed{19{,}7351\%},
\]

\[
\widehat M_B\approx\boxed{22{,}8914\%},
\]

\[
\widehat M_B-\widehat M_A
\approx\boxed{+3{,}1562\ \text{pp}}.
\]

Như vậy:

| Chỉ số | A | B | B − A |
| --- | ---: | ---: | ---: |
| **Ratio of totals (impression-weighted CTR)** | **18,75%** | **22,50%** | **+3,75 pp** |
| **Mean of store CTRs (store-weighted)** | **19,74%** | **22,89%** | **+3,16 pp** |

**Cả hai phép tính đều có thể đúng về toán.** Chúng đo **hai câu hỏi khác nhau**, vì vậy phải chọn theo **estimand** đã định nghĩa trước, không chọn phép cho lift lớn hơn.

### 2.3. Mean clicks per randomized store

Một metric khác:

\[
\widehat\mu_g=\frac1{n_g}\sum_i X_i.
\]

Trong ví dụ:

- A: **150/8 = 18,75 clicks/cửa hàng**.
- B: **180/8 = 22,50 clicks/cửa hàng**.
- B − A: **+3,75 clicks/cửa hàng**.

Con số **3,75** tình cờ bằng con số **3,75 điểm phần trăm** của CTR difference, nhưng **đơn vị hoàn toàn khác**. Không dùng điều này làm bằng chứng hai metric tương đương.

### 2.4. Vì sao ratio-of-totals không bằng mean-of-ratios?

Nếu \(D_i>0\) cho mọi cửa hàng:

\[
\frac{\sum_iX_i}{\sum_iD_i}
=\sum_i
\underbrace{\frac{D_i}{\sum_jD_j}}_{w_i}
\underbrace{\frac{X_i}{D_i}}_{R_i}.
\]

Tức ratio-of-totals là **trung bình có trọng số theo số impressions**, trong khi mean-of-ratios là **trung bình đều theo cửa hàng**.

Chẳng hạn:

- A07 có **160 impressions** ⇒ trọng số **160/800 = 20%** trong ratio CTR arm A.
- A01 chỉ có **40 impressions** ⇒ trọng số **40/800 = 5%**.
- A07 có CTR **15%**, thấp hơn A01 **20%**, nên các cửa hàng lớn hơn có thể kéo ratio CTR xuống dưới trung bình tỷ lệ của các cửa hàng.

**Không dùng mean(clicks_i/impressions_i) để thay cho CTR hệ thống**, trừ khi mục tiêu thật sự là trải nghiệm ở **một cửa hàng ngẫu nhiên được chọn đồng đều**. Cũng không được cộng các phần trăm cửa hàng đã làm tròn rồi tính trung bình để báo kết quả.

## 3. Phân biệt đơn vị ngẫu nhiên hóa, quan sát và quần thể đích

### 3.1. Tại sao có nhiều dữ liệu sự kiện vẫn ít thông tin ngẫu nhiên hóa?

Trong thí nghiệm:

~~~mermaid
flowchart LR
    R["Randomization: 16 store_id"] --> A["8 cửa hàng A"]
    R --> B["8 cửa hàng B"]
    A --> EA["800 impressions, 150 clicks"]
    B --> EB["800 impressions, 180 clicks"]
    EA --> CA["Tổng hợp (X_i, D_i) theo cửa hàng"]
    EB --> CB["Tổng hợp (X_i, D_i) theo cửa hàng"]
    CA --> T["Ước lượng ratio và uncertainty ở cấp store"]
    CB --> T
~~~

Nhiều impressions trong cùng cửa hàng có thể chia sẻ:

- Tập khách hàng, chiến dịch quảng cáo, mức độ bận, khu vực.
- Thiết bị, chất lượng mạng, quy trình vận hành.
- Một cấu hình giao diện chỉ được thiết lập một lần cho cả cửa hàng.
- Những yếu tố chưa đo ảnh hưởng cùng lúc tới nhiều clicks.

**Ngẫu nhiên hóa store_id** cân bằng những yếu tố này **giữa các cửa hàng trong kỳ vọng**, không làm các impressions **trong cùng cửa hàng** trở thành các đơn vị được phân bổ độc lập.

### 3.2. Các thiết kế có cấu trúc khác nhau

| Thiết kế | Đơn vị ngẫu nhiên hóa | Đơn vị đo | Cấp suy luận ban đầu cần tôn trọng |
| --- | --- | --- | --- |
| User A/B, mỗi user có nhiều impressions | **User** | Impression/click | **User** |
| Store A/B, mỗi store có nhiều users và clicks | **Store** | User/impression/click | **Store** |
| Household A/B, mỗi household có nhiều users | **Household** | User/order | **Household** |
| Geo experiment, mỗi vùng có nhiều ngày và đơn | **Vùng/geo** | Ngày/đơn | **Vùng**, đồng thời cần xử lý thời gian |
| Randomization theo cặp matched stores | **Cặp được ghép**, phân bổ một A một B trong cặp | Store/event | **Thiết kế theo cặp** |
| Switchback theo cửa sổ thời gian | **Đơn vị store×period hoặc period theo quy tắc** | Click/order | **Thiết kế switchback**, carryover và tương quan thời gian |

Không có một lệnh t-test hoặc bootstrap duy nhất có thể dùng đúng cho mọi hàng trong bảng.

### 3.3. Pseudoreplication

**Pseudoreplication** là việc đối xử các quan sát không độc lập như những đơn vị thực nghiệm độc lập. Ví dụ sai:

> “Có 800 impressions mỗi arm nên kiểm định hai tỷ lệ với n=800 ở mỗi nhóm là đủ, không cần store_id.”

Phép tính đó có thể mô tả **sự biến thiên giả định ở cấp impression** nếu từng impression Bernoulli độc lập và tập impressions cố định, nhưng **không phản ánh đúng thiết kế store randomization** khi các event lồng nhau và có phụ thuộc.

**Không khẳng định sai số chuẩn tính như thể events độc lập lúc nào cũng nhỏ hơn:** hướng sai khác giữa naive SE và cluster SE phụ thuộc dữ liệu, cơ chế phụ thuộc và estimator. Điều chắc chắn là **naive SE không được bảo đảm hợp lệ với thiết kế**.

## 4. Estimand: khi tỷ số liên quan mẫu số có thể thay đổi theo treatment

### 4.1. Ratio estimator trên các đơn vị ngẫu nhiên hóa

Ở mức khái niệm, mỗi cửa hàng có kết quả tiềm năng:

\[
X_i(0),X_i(1)
\quad\text{và}\quad
D_i(0),D_i(1),
\]

trong đó X là clicks và D là impressions dưới từng giao diện.

Nếu mục tiêu là **ratio của kỳ vọng trên cửa hàng** theo chính sách a:

\[
\boxed{
\theta(a)=\frac{E[X_i(a)]}{E[D_i(a)]},
}
\]

với \(E[D_i(a)]>0\).

Một chênh lệch chính sách là:

\[
\boxed{\Delta_{\mathrm{ratio}}=\theta(1)-\theta(0).}
\]

Trong mô hình các cửa hàng được xem như mẫu độc lập của một quần thể đích, \(\widehat R_g=\sum X_i/\sum D_i\) ước lượng ratio tương ứng trong những điều kiện lấy mẫu/thiết kế phù hợp. Trong **finite population randomization** cụ thể, target có thể là ratio của **tổng tiềm năng của các cửa hàng đủ điều kiện**; định nghĩa cần nhất quán với scheme và xác suất phân bổ, không đổi tùy tiện sau khi xem dữ liệu.

### 4.2. Không mặc định là mean của ratio cá thể

Nói chung:

\[
\frac{E[X(a)]}{E[D(a)]}
\ne
E\left[\frac{X(a)}{D(a)}\right].
\]

Vế phải còn có vấn đề không xác định nếu \(D(a)=0\) ở một số cửa hàng. Nó đại diện cho cách cân **đều các cửa hàng** khi có denominator dương; vế trái cân theo **số cơ hội**. Chỉ có thể xem chúng tương đương trong những điều kiện đặc biệt, ví dụ các cửa hàng có mẫu số bằng nhau hoặc ratio không liên hệ với trọng số.

### 4.3. Denominator sau treatment: một nguy cơ diễn giải

Impressions thường là **biến phát sinh sau khi bật giao diện**. Giao diện B có thể làm:

- Tăng số impressions do người dùng cuộn nhiều hơn.
- Giảm số impressions do giao diện gọn hơn.
- Thay đổi tập người dùng và thời điểm có thể tạo impression.
- Làm lệch tracking impression giữa hai biến thể.

Khi đó \(\theta(1)\) và \(\theta(0)\) mô tả **clicks per impression được tạo ra dưới hai chính sách khác nhau**; chúng không tự là tác động lên xác suất click của **cùng một tập impressions cố định**.

**Ví dụ riêng, không cộng vào bảng chính:** A có 200 clicks trên 1.000 impressions ⇒ CTR **20%**; B có 240 clicks trên 1.600 impressions ⇒ CTR **15%**. Tổng clicks **tăng 20%**, nhưng CTR **giảm 5 pp** vì impressions tăng nhanh hơn clicks. Do đó hãy báo thêm **impressions/store, clicks/store, user click-through** và các guardrails phù hợp.

### 4.4. Phân biệt ITT và phân tích chỉ những người có exposure

Nếu một cửa hàng đã được phân B nhưng ghi nhận **0 impression hợp lệ**, nó vẫn nằm trong **nhóm B được phân bổ**. Đối với ratio-of-totals, một cửa hàng có \(X_i=D_i=0\) đóng góp 0 vào cả hai tổng; nó vẫn cần được giữ trong **số cụm và resampling** theo thiết kế. 

Nếu lọc chỉ những cửa hàng có \(D_i>0\) rồi phân tích store mean, ta có thể vô tình điều kiện hóa trên **biến sau treatment**. Cần định nghĩa rõ quần thể và estimand khác nếu thực sự muốn câu hỏi “trong cửa hàng có exposure”.

Nếu **tổng D của cả arm bằng 0**, ratio **không xác định**. Không tự thay tỷ số bằng 0% hoặc thêm epsilon vào mẫu số rồi coi như cùng metric.

## 5. Delta method cho ratio của hai tổng

### 5.1. Đi từ hai trung bình đến một tỷ số

Với mỗi arm, đặt:

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i,
\qquad
\overline D=\frac1n\sum_{i=1}^{n}D_i.
\]

Ratio:

\[
\widehat R=\frac{\overline X}{\overline D}.
\]

Giả sử các **cửa hàng** độc lập hoặc scheme cho phép xấp xỉ CLT thích hợp, n đủ lớn, phương sai hữu hạn và \(\mu_D=E[D_i]>0\).

Với \(f(x,d)=x/d\), gradient:

\[
\nabla f(\mu_X,\mu_D)
=
\begin{pmatrix}
1/\mu_D\\
-\mu_X/\mu_D^2
\end{pmatrix}.
\]

Xấp xỉ Taylor:

\[
\widehat R-R
\approx
\frac{(\overline X-\mu_X)
-R(\overline D-\mu_D)}
{\mu_D}.
\]

Vì thế:

\[
\boxed{
\operatorname{Var}(\widehat R)
\approx
\frac{1}{n\mu_D^2}
\operatorname{Var}(X_i-RD_i).
}
\]

**Tại sao cần covariance?** Bởi vì:

\[
\operatorname{Var}(X_i-RD_i)
=
\operatorname{Var}(X_i)
+R^2\operatorname{Var}(D_i)
-2R\operatorname{Cov}(X_i,D_i).
\]

Clicks và impressions cùng cửa hàng thường **tương quan**. Chỉ lấy variance clicks rồi chia bình phương mẫu số **bỏ qua variance denominator và covariance**.

### 5.2. Plug-in estimator

Với ratio quan sát \(\widehat R\), đặt:

\[
Z_i=X_i-\widehat R D_i.
\]

Ta có \(\sum_i Z_i=0\) khi dùng đúng những X,D tạo ratio trong arm.

Phương sai mẫu:

\[
s_Z^2=\frac1{n-1}\sum_i(Z_i-\overline Z)^2.
\]

Suy ra:

\[
\boxed{
\widehat{SE}(\widehat R)
=\sqrt{\frac{s_Z^2}{n\overline D^2}}.
}
\]

Hoặc định nghĩa **linearized variable** ở cấp cửa hàng:

\[
\boxed{
L_i=\frac{X_i-\widehat RD_i}{\overline D}
=\frac{Z_i}{\overline D}.
}
\]

Khi đó:

\[
\widehat{SE}(\widehat R)
=\sqrt{\frac{s_L^2}{n}}.
\]

**L_i không phải CTR của một cửa hàng.** L_i có thể âm và là đóng góp tuyến tính hóa cho **độ bất định**, không phải đại lượng hành vi để đưa lên product dashboard.

### 5.3. Chênh lệch A/B

Với hai nhóm các cửa hàng độc lập theo thiết kế **complete randomization minh họa** và suy luận xấp xỉ superpopulation:

\[
\widehat\Delta=\widehat R_B-\widehat R_A,
\]

\[
\boxed{
\widehat{SE}(\widehat\Delta)
=\sqrt{\widehat{SE}(\widehat R_B)^2
+\widehat{SE}(\widehat R_A)^2}.
}
\]

**Không dùng công thức cộng phương sai độc lập này cho mọi thiết kế.** Với **matched pairs**, randomization theo block, switchback hoặc các nhóm có covariance do thiết kế, cần dùng variance theo **pair/block/time**, có thể gồm covariance giữa hai ước lượng.

Trong thiết kế finite population randomization không thay thế, phương sai chính xác cho hiệu tiềm năng còn phụ thuộc các đại lượng không thể quan sát đồng thời; xấp xỉ dựa trên các nhóm có thể mang tính bảo thủ hoặc cần phương pháp theo thiết kế. Bài dùng công thức delta theo cụm như **một minh họa superpopulation**, không gọi nó là variance chính xác của mọi A/B test.

## 6. Tính delta SE trên 16 cửa hàng

### 6.1. Arm A

Nhắc lại:

\[
n_A=8,\qquad
\overline D_A=800/8=100,\qquad
\widehat R_A=0{,}1875.
\]

Với mỗi cửa hàng, tính:

\[
Z_i=X_i-0{,}1875D_i.
\]

| Store | Clicks \(X_i\) | Impressions \(D_i\) | \(Z_i=X_i-0{,}1875D_i\) |
| --- | ---: | ---: | ---: |
| A01 | 8 | 40 | **+0,50** |
| A02 | 15 | 60 | **+3,75** |
| A03 | 18 | 80 | **+3,00** |
| A04 | 20 | 100 | **+1,25** |
| A05 | 20 | 120 | **−2,50** |
| A06 | 22 | 140 | **−4,25** |
| A07 | 24 | 160 | **−6,00** |
| A08 | 23 | 100 | **+4,25** |
| **Tổng** | 150 | 800 | **0,00** |

Từ 8 giá trị Z:

\[
\boxed{s_{Z,A}^2=14{,}75}.
\]

Do đó:

\[
\begin{aligned}
\widehat{SE}(\widehat R_A)
&=\sqrt{\frac{14{,}75}{8\times100^2}}\\
&\approx\boxed{0{,}0135785=1{,}358\ \text{pp}}.
\end{aligned}
\]

### 6.2. Arm B

\[
n_B=8,\qquad
\overline D_B=800/8=100,\qquad
\widehat R_B=0{,}225.
\]

Tương tự:

| Store | Clicks \(X_i\) | Impressions \(D_i\) | \(Z_i=X_i-0{,}225D_i\) |
| --- | ---: | ---: | ---: |
| B01 | 11 | 50 | **−0,25** |
| B02 | 19 | 70 | **+3,25** |
| B03 | 20 | 90 | **−0,25** |
| B04 | 25 | 110 | **+0,25** |
| B05 | 28 | 130 | **−1,25** |
| B06 | 30 | 150 | **−3,75** |
| B07 | 27 | 120 | **0,00** |
| B08 | 20 | 80 | **+2,00** |
| **Tổng** | 180 | 800 | **0,00** |

Phương sai mẫu:

\[
\boxed{s_{Z,B}^2\approx4{,}339286}.
\]

\[
\begin{aligned}
\widehat{SE}(\widehat R_B)
&=\sqrt{\frac{4{,}339286}{8\times100^2}}\\
&\approx\boxed{0{,}0073649=0{,}736\ \text{pp}}.
\end{aligned}
\]

### 6.3. Chênh lệch

\[
\begin{aligned}
\widehat{SE}(\widehat\Delta)
&=\sqrt{0{,}0135785^2+0{,}0073649^2}\\
&\approx\boxed{0{,}0154472=1{,}545\ \text{pp}}.
\end{aligned}
\]

Một khoảng đối xứng chuẩn cắm số:

\[
\begin{aligned}
0{,}0375\pm1{,}96(0{,}0154472)
&\approx[0{,}00722;\ 0{,}06778]\\
&\approx\boxed{[+0{,}72;\ +6{,}78]\ \text{pp}}.
\end{aligned}
\]

**CẢNH BÁO: Đây là khoảng Wald/normal chỉ để học phương pháp và số học.** Mỗi arm chỉ có **8 cụm**. Xấp xỉ chuẩn có thể kém, phụ thuộc thiết kế/tỷ trọng cụm và không bao trùm các sai lệch tracking, denominator sau treatment hay interference. **Không đọc việc khoảng này nằm trên 0 thành xác nhận triển khai B.** Cần xem **randomization inference**, ước lượng theo thiết kế, chẩn đoán cụm và các guardrails.

### 6.4. So với công thức sự kiện độc lập — chiều sai lệch không cố định

Nếu **sai cách** coi 800 impressions mỗi arm là Bernoulli độc lập:

\[
SE_{\mathrm{naive}}
=
\sqrt{
\frac{0{,}1875(1-0{,}1875)}{800}
+
\frac{0{,}225(1-0{,}225)}{800}
}
\approx\boxed{0{,}02021}.
\]

Ở **bộ số này**, naive SE khoảng **2,02 pp**, lại **lớn hơn** cluster-delta SE **1,54 pp**. **Đây không phải bằng chứng naive test là đúng hoặc luôn bảo thủ**; nó chỉ cho thấy **không thể suy chiều sai lệch từ tên phương pháp**. Với sự phụ thuộc dương mạnh trong cụm, naive SE thường có thể **quá nhỏ**, nhưng cấu trúc số dư và cách chọn estimand có thể cho kết quả ngược lại.

**Kết luận phương pháp:** chọn SE vì **thiết kế và estimand**, không vì phương pháp nào cho p-value mong muốn.

## 7. Số cụm nhỏ: vấn đề của xấp xỉ và bậc tự do

### 7.1. Không coi 1.600 impressions là 1.600 đơn vị randomization

Thí nghiệm có **16 cửa hàng được phân ngẫu nhiên**, chỉ **8 cửa hàng mỗi arm**. 1.600 impressions có thể giúp đo CTR bên trong các cửa hàng tốt hơn, nhưng không làm cho **sự biến thiên giữa cửa hàng** biến mất.

Khi số cụm ít:

- Phương sai mẫu giữa cụm có thể thiếu ổn định.
- Xấp xỉ normal của estimator chênh lệch có thể có coverage không đáng tin.
- Bootstrap với 8 cụm/arm có thể thiếu đại diện cho phân bố lấy mẫu.
- Cluster-robust sandwich covariance với hiệu chỉnh asymptotic lớn-số-cụm có thể kém.
- Một cửa hàng rất lớn/CTR bất thường có thể chi phối ratio và SE.

### 7.2. Xấp xỉ t và Welch–Satterthwaite

Nếu dùng một **phép xấp xỉ** dựa trên hai thành phần phương sai cụm độc lập, có thể tham khảo:

\[
v_A=\widehat{SE}(\widehat R_A)^2,\qquad
v_B=\widehat{SE}(\widehat R_B)^2,
\]

\[
\boxed{
\nu_{\mathrm{approx}}
=\frac{(v_A+v_B)^2}
{v_A^2/(n_A-1)+v_B^2/(n_B-1)}.
}
\]

Với số ví dụ, \(\nu_{\mathrm{approx}}\approx10{,}79\). Dùng phân phối t thay normal có thể tạo khoảng rộng hơn. Nhưng **đây cũng chỉ là một xấp xỉ** dựa trên phương sai linearized và điều kiện độc lập phù hợp; không tự là phương pháp suy luận chính xác cho complete randomization hữu hạn hoặc mọi cluster ratio.

**Không chọn df=1.598 chỉ vì có 1.600 impressions.** Nếu dùng t, bậc tự do liên quan **số cụm thực nghiệm và thiết kế**, không đơn giản số rows event trừ 2.

### 7.3. Design effect và ICC — trực giác cho power

Trong mô hình cụm tương đối đơn giản với **m quan sát/cụm có kích thước gần đều** và **intraclass correlation** \(\rho\):

\[
\mathrm{DEFF}\approx1+(m-1)\rho.
\]

Ví dụ minh họa **độc lập** với dữ liệu chính: nếu \(m=100\) và \(\rho=0{,}03\):

\[
\mathrm{DEFF}\approx1+99(0{,}03)=3{,}97.
\]

Đó là lý do lượng sự kiện lớn không đảm bảo precision tương ứng với việc có nhiều **đơn vị randomization**.

**Giới hạn:** DEFF đơn giản trên dựa vào mô hình tương quan đều và không phải công thức variance chính xác của mọi ratio-of-totals, đặc biệt với cluster size rất không đều, denominator sau treatment và effect heterogeneity. Để tính power thật, nên mô phỏng **thiết kế cụm và các biến (X_i,D_i)**, không thay n_store bằng n_impression/DEFF rồi coi đã xong.

## 8. Bootstrap theo cửa hàng

### 8.1. Tại sao resample theo cluster?

Một **cluster bootstrap** tương ứng với giả định các cửa hàng nguồn là những cụm độc lập lấy từ một quần thể:

1. Lấy lại **8 store A có hoàn lại** từ 8 store A.
2. Lấy lại **8 store B có hoàn lại** từ 8 store B.
3. Mỗi store được lấy lại mang **cặp tổng (clicks, impressions)** cùng nhau, không tách tử số và mẫu số.
4. Tính **ratio-of-totals** của từng arm trên mẫu được lấy lại.
5. Tính hiệu \(R_B-R_A\) cho replicate.
6. Lặp lại, lưu phân phối hiệu; đối chiếu delta method và phần trăm replicate hợp lệ.

**Không resample 800 impressions độc lập**. Nếu dữ liệu thô có user/impression trong store, resample **store**, rồi mang toàn bộ những hàng thuộc store đó, hoặc resample bảng tổng một hàng/store như ví dụ.

### 8.2. Tại sao phải giữ cặp tử số–mẫu số?

Clicks và impressions là một cặp liên hệ trong cùng cửa hàng. Nếu lấy ngẫu nhiên clicks của store A01 và impressions của store A07 rồi ghép lại:

- Phá covariance \(\operatorname{Cov}(X,D)\).
- Có thể tạo số click vượt số impression hợp lệ.
- Không còn mô phỏng quá trình chọn cụm trong thiết kế.

Đúng là **sample cửa hàng**, không phải sample từng cột độc lập.

### 8.3. Denominator bằng 0 và bootstrap không ổn định

Ở bộ dữ liệu chính, mọi cửa hàng có impressions dương; bootstrap theo cửa hàng luôn có tổng denominator dương. Nhưng dữ liệu thật có thể có cửa hàng 0 impression.

Nếu một replicate có:

\[
\sum_{i\in g}D_i=0,
\]

thì ratio của arm g **không xác định**. Cần:

- Trả về **NA/NaN**, không tự thay bằng 0.
- Báo tỷ lệ replicate không xác định.
- Nếu nhiều replicate invalid, **không chỉ drop chúng rồi báo CI như không có vấn đề**; cân nhắc đổi metric, bổ sung dữ liệu hoặc mô hình chuyên biệt.

Percentile bootstrap ở **8 cụm/arm** có thể thiếu độ tin cậy; bootstrap là **kiểm tra độ nhạy**, không phải giấy chứng nhận chính xác.

### 8.4. So sánh bootstrap với delta không đồng nghĩa chọn p đẹp nhất

Nếu khoảng bootstrap khác delta:

- Kiểm tra số cụm, cụm rất lớn, denominator hiếm, phân phối lệch.
- Xác nhận phương pháp bootstrap giữ đúng thiết kế (complete, paired, stratified, blocked).
- Xem độ ổn định với seed và số lần lặp.
- Cân nhắc randomization-based method, wild cluster bootstrap hoặc small-sample correction có cơ sở phù hợp.

**Không chọn khoảng nhỏ nhất để tuyên bố thắng** và không dùng bootstrap như giải pháp tự động cho mọi thiết kế thời gian/cụm.

## 9. Randomization inference theo thiết kế

### 9.1. Khác câu hỏi với CLT-based interval

Trong ví dụ, 16 cửa hàng được **complete randomization**: chính xác **8 store nhận B**, 8 store nhận A, mọi cách chọn 8 trong 16 được giả định có xác suất như nhau.

Số cách phân bổ:

\[
\binom{16}{8}=\boxed{12.870}.
\]

Ta có thể tính **randomization test** dưới một **sharp null**:

> “Đối với từng cửa hàng, assignment A hay B **không làm thay đổi cả clicks lẫn impressions** trong cửa sổ.”

Khi giả thuyết sắc này đúng:

\[
X_i(1)=X_i(0),\qquad D_i(1)=D_i(0)
\quad\forall i,
\]

ta có thể giữ cố định các cặp \((X_i,D_i)\) đã quan sát và hoán đổi nhãn store theo đúng thiết kế; mỗi cách phân bổ tạo một chênh lệch ratio mới.

### 9.2. Thống kê kiểm định

Đặt:

\[
T(\mathbf A)
=
\frac{\sum_{i:A_i=B}X_i}{\sum_{i:A_i=B}D_i}
-
\frac{\sum_{i:A_i=A}X_i}{\sum_{i:A_i=A}D_i}.
\]

Giá trị quan sát là \(T_{\mathrm{obs}}=0{,}0375\).

Với quy ước **hai phía dùng giá trị tuyệt đối**, p-value ngẫu nhiên hóa chính xác theo **sharp null nói trên**:

\[
\boxed{
p_{\mathrm{sharp}}
=
\frac{
\#\{\mathbf A:\,|T(\mathbf A)|\ge|T_{\mathrm{obs}}|\}
}{
\binom{16}{8}
}.
}
\]

Nếu liệt kê tất cả các phân bổ của bộ dữ liệu này theo thuật toán trong phần Python:

\[
\boxed{
632/12.870
\approx0{,}04911.
}
\]

**Không được diễn giải thiếu điều kiện:** đây là p-value cho **sharp null không có tác động trên cả X lẫn D của từng cửa hàng**, trong complete randomization 8/8, không phải chứng minh **ATE ratio dương**, và cũng không tự là kiểm định chính xác cho **weak null rằng chỉ ratio quần thể của A và B bằng nhau**. Một treatment có thể thay đổi clicks/impressions từng cửa hàng nhưng giữ tỷ số tổng quần thể không đổi. Các null ấy khác nhau.

### 9.3. Tại sao một p xấp xỉ 0,049 vẫn chưa đủ quyết định?

- Chỉ có **8 cửa hàng/arm**; chẩn đoán và độ bền cần đánh giá nghiêm túc.
- Kiểm định ở đây có **sharp null mạnh** và thống kê tỷ số nhạy với các mẫu số.
- Nếu metric được chọn sau khi nhìn dữ liệu, **multiple testing** có thể làm diễn giải sai.
- Chất lượng assignment, outcome tracking và interference chưa được chứng minh từ dữ liệu minh họa.
- Độ lớn thực tiễn, revenue, churn, lỗi vận hành và chi phí cũng cần xem xét.

**Phân biệt p-value và ước lượng điểm:** p=0,049 không phải “95,1% khả năng B tốt hơn A”; nó là xác suất tail theo **null và scheme đã chỉ định**.

### 9.4. Khi thiết kế không phải complete randomization

Nếu phân bổ **ghép cặp theo quy mô cửa hàng**, chỉ được **hoán đổi A/B trong mỗi cặp**, không chọn 8 cửa hàng bất kỳ trên 16. Nếu phân tầng theo khu vực, cần **giữ số B/A của từng tầng**. Nếu switchback theo thời gian, cần bảo vệ cấu trúc lịch, carryover và sự phụ thuộc thời gian; hoán đổi tùy tiện nhãn ngày không có cơ sở.

**Một p-value randomization chỉ hợp lệ khi tập các phép phân bổ được dùng đúng với thiết kế thực sự.**

## 10. Cụm kích thước không đều và tác động tới estimand

### 10.1. Nhóm nào nhận trọng số lớn?

Ở ratio-of-totals, trọng số cửa hàng i trong cùng arm:

\[
w_i=\frac{D_i}{\sum_jD_j}.
\]

Trong ví dụ:

- A07: \(160/800=0,20\).
- A01: \(40/800=0,05\).
- B06: \(150/800=0,1875\).
- B01: \(50/800=0,0625\).

Vì vậy ratio CTR phản ánh **trải nghiệm trung bình theo impression** nhiều hơn **trải nghiệm trung bình theo cửa hàng**.

### 10.2. Informative cluster size

**Informative cluster size** xuất hiện khi **quy mô cụm** liên quan tới outcome/hiệu ứng, chẳng hạn cửa hàng lớn phục vụ nhóm khách có hành vi click khác cửa hàng nhỏ.

Nếu mục tiêu là **hiệu quả trên một impression được tạo ra ở chính sách đó**, việc cân theo impressions có thể có ý nghĩa. Nếu mục tiêu là **hiệu quả bình quân của một cửa hàng**, cần xét **mean store ratio** hoặc một estimator store-level phù hợp.

**Không gọi một trong hai là “đúng duy nhất”.** Cả hai có thể đúng cho **estimand riêng** nhưng cho con số khác, đặc biệt khi kích thước và tác động cửa hàng khác nhau.

### 10.3. Ratio estimator có thể biased ở mẫu hữu hạn

\[
E\left[\frac{\overline X}{\overline D}\right]
\ne
\frac{E[\overline X]}{E[\overline D]}
\]

nói chung vì phép chia phi tuyến. Với số cụm nhỏ và D biến động mạnh, ratio estimator có thể có **finite-sample bias**; delta method dựa trên khai triển quanh kỳ vọng và phù hợp hơn khi số cụm lớn, mean denominator tránh xa 0.

Không được gọi \(\widehat R\) luôn unbiased chỉ vì \(\overline X\) và \(\overline D\) là các sample means.

### 10.4. Khi denominator bị treatment thay đổi

Nếu B làm impressions/store tăng, trọng số \(w_i(B)\) cũng có thể khác \(w_i(A)\); hai ratio có thể so sánh **hai phân bố cơ hội phát sinh dưới hai chính sách khác nhau**. 

Đối với câu hỏi causal:

- **Ratio-policy estimand**: clicks per impression theo từng chính sách.
- **Clicks/store ITT**: tác động lên tổng clicks trên cửa hàng được phân bổ.
- **Clicks/user ITT**: nếu user đích và cách randomization cho phép, tác động lên click trung bình mỗi user.
- **Store-average CTR**: hiệu trên tỷ lệ một cửa hàng được lấy mẫu đồng đều.

Không thể chọn tất cả làm “cùng một causal effect”. Một giao diện có thể cải thiện một metric và làm xấu metric khác do thay đổi exposure intensity.

## 11. Denominator hiếm, bằng 0 và khoảng Fieller

### 11.1. Điều kiện denominator

Đối với CTR:

\[
0\le X_i\le D_i.
\]

Với một store không có impression:

- Nếu không có exposure thật, \(D_i=0, X_i=0\) là hợp lệ cho **tổng**.
- CTR riêng của store là \(0/0\), **không xác định**.
- Store vẫn phải nằm trong **population được phân bổ** để không tạo hậu-treatment selection trong phân tích ITT.

Với AOV:

- Numerator có thể là tổng revenue/order.
- Denominator là số order.
- Cửa hàng không có order ⇒ AOV store không xác định, dù revenue/store có thể bằng 0.
- Nếu cả arm không có order ⇒ AOV arm không xác định, không thể báo “AOV bằng 0”.

**Không thêm 1 vào mẫu số** chỉ để tránh chia cho 0 nếu điều đó không nằm trong định nghĩa metric đã được thống nhất trước.

### 11.2. Khi delta method có thể kém

Delta method dựa trên \(\overline D\) ở gần một giá trị **dương, đủ xa 0**. Nếu:

- Chỉ vài store có order.
- Có rất nhiều store 0 denominator.
- Một store sở hữu hầu hết denominator.
- Phân phối D cực lệch hoặc thay đổi mạnh theo treatment.

thì ratio có thể phân phối **rất lệch**, và khoảng \(\widehat R\pm1,96SE\) có thể không phù hợp.

### 11.3. Fieller interval và alternative inference

Trong các mô hình đáp ứng điều kiện tương ứng, **Fieller's theorem** cung cấp cách lập khoảng cho tỷ số **hai tham số** có xét uncertainty của cả tử và mẫu. Khoảng Fieller đôi khi **rất rộng, không bị chặn hoặc gồm hai miền tách rời**, đặc biệt khi mẫu số chưa được xác định đủ xa khỏi 0.

Đó **không phải lỗi phần mềm**: nó phản ánh việc dữ liệu không đủ xác định ratio. Cần lưu ý:

- Chọn covariance và bậc tự do theo **đơn vị ngẫu nhiên hóa**.
- Kiểm tra giả định cho joint distribution/covariance.
- Với CTR bounded [0,1], một khoảng từ phương pháp tổng quát vẫn cần diễn giải phù hợp với miền thực tế.
- Không ép Fieller interval thành một khoảng hẹp đẹp bằng cách cắt giá trị mà không công bố.

Các lựa chọn khác có thể là randomization-based confidence sets, cluster bootstrap phù hợp, mô hình phân cấp hoặc **đổi mục tiêu sang mean per randomized unit** nếu quyết định kinh doanh cho phép.

## 12. Thiết kế phân tầng, matched pairs, unequal assignment

### 12.1. Ghép cặp theo quy mô cửa hàng

Nếu cửa hàng lớn có nhiều impression và tỷ lệ khác cửa hàng nhỏ, doanh nghiệp có thể **match cửa hàng theo quy mô baseline** rồi ngẫu nhiên một A, một B trong từng cặp.

Ưu điểm: có thể tăng precision nếu các cặp thật sự tương đồng. Nhưng:

- Khi suy luận, đơn vị randomization gồm **cặp với hai nhánh phân bổ ngược**, không phải 16 cửa hàng đổi nhãn tùy ý.
- Khi bootstrap, nên resample **pairs**, không tách stores khỏi cặp.
- Nếu dùng linearization, cần phương sai của **paired contrasts** hoặc estimator và covariance theo thiết kế.

**Không áp công thức hai arm độc lập của mục 5 mà bỏ qua pairing**.

### 12.2. Stratified randomization

Nếu cửa hàng chia tầng theo vùng hoặc quy mô, rồi phân bổ trong từng tầng:

- Randomization inference phải giữ **số điều trị/đối chứng theo từng tầng**.
- Ước lượng target ratio cần quyết định cách cân các tầng.
- Có thể tổng hợp store-level X,D với **weights theo xác suất lấy mẫu/phân bổ** khi thiết kế không đều; không mặc định tổng thô là estimator cho mọi target.
- Phương sai cần phản ánh **strata và số cụm trong strata**.

### 12.3. Xác suất phân bổ không đều

Nếu cửa hàng lớn có xác suất nhận B khác cửa hàng nhỏ và xác suất đã biết theo thiết kế, **simple ratio of observed totals** có thể không phản ánh ratio tiềm năng của toàn bộ quần thể theo cách mong muốn.

Có thể cần **Horvitz–Thompson style totals**:

\[
\widehat T_X(a)
=\sum_{i:A_i=a}\frac{X_i}{\pi_i(a)},
\qquad
\widehat T_D(a)
=\sum_{i:A_i=a}\frac{D_i}{\pi_i(a)},
\]

với \(\pi_i(a)>0\) là xác suất cửa hàng i nhận trạng thái a.

Sau đó cân nhắc:

\[
\widehat R_a^{HT}=\frac{\widehat T_X(a)}{\widehat T_D(a)}.
\]

**Lưu ý:** ratio của hai totals được ước lượng bằng HT vẫn có thể biased ở mẫu hữu hạn; variance và CI cần xây theo scheme. Công thức chỉ nhằm chỉ ra **xác suất phân bổ cũng là một phần của estimand và estimator**, không thay thế phân tích thiết kế đầy đủ.

## 13. CUPED, regression adjustment và ratio linearization

### 13.1. Dùng covariates trước treatment để tăng precision

Nếu có baseline impressions/clicks hoặc các đặc tính cửa hàng **trước khi phân bổ**, ta có thể dùng chúng để tăng precision theo một kế hoạch phân tích phù hợp.

Với mean metric, ý tưởng CUPED:

\[
Y_i^\star
=Y_i-\theta(C_i-\overline C),
\]

trong đó \(C_i\) là biến baseline trước treatment.

Với ratio metric, một cách tiếp cận là **tuyến tính hóa thành store-level contribution** rồi điều chỉnh theo covariates baseline bằng hồi quy/estimating equations tương ứng. Tuy nhiên:

- Cần giữ rõ **estimand là ratio of totals**, không vô tình chuyển sang equal-store mean CTR.
- Hệ số \(\theta\) và cách ước lượng variance phải phù hợp với randomization scheme và sample splitting nếu áp dụng.
- Không dùng số **impressions phát sinh sau treatment** như baseline CUPED rồi cho rằng đã sửa mọi sai lệch.
- Không điều chỉnh biến sau treatment có thể là mediator/collider khi mục tiêu là **total ITT effect**.

### 13.2. Regression on event-level data không tự giải quyết đúng mục tiêu

Một logistic regression trên từng impression có thể mô hình hóa xác suất click; nếu có cluster-robust SE theo cửa hàng, nó **có thể** là thành phần của một phân tích phù hợp. Nhưng:

- Hệ số logistic là **conditional log-odds**, không trực tiếp là **chênh lệch CTR ratio-of-totals**.
- Chênh lệch odds ratio khác với chênh lệch risk trên thang percentage points.
- Cần standardization/marginalization phù hợp để trở về estimand muốn báo.
- Số cụm nhỏ vẫn là vấn đề cho sandwich SE.
- Nếu mẫu số event phát sinh sau treatment, tập events hai nhóm có thể khác nhau.

Chạy một mô hình phức tạp không tự xóa sự khác biệt giữa **measurement unit** và **randomization unit**.

## 14. Power và thiết kế thực nghiệm cho ratio metric

### 14.1. MDE nên bám theo biến thiên giữa cụm

Kế hoạch mẫu cần nêu:

\[
\text{MDE},\quad \alpha,\quad \text{power},\quad
\text{allocation},\quad
\operatorname{Var}(X-RD),\quad n_{\mathrm{clusters}},
\]

và kỳ vọng \(\overline D\) hoặc phân phối D theo từng arm.

Không sử dụng đơn giản một công thức test hai tỷ lệ với **n=800 impressions** để tuyên bố cần bao nhiêu ngày chạy, khi treatment ngẫu nhiên hóa trên **cửa hàng**.

### 14.2. Số cụm so với kích thước cụm

Nếu mỗi cửa hàng có số impression tăng từ 100 lên 1.000 nhưng chỉ có **8 cửa hàng/arm**, thông tin về sự thay đổi **giữa các cửa hàng được randomize** vẫn có giới hạn. Có thể cần:

- Thêm **số cửa hàng**.
- Giảm biến thiên giữa cửa hàng qua stratification/pairing có kế hoạch.
- Dùng baseline covariates thật sự trước treatment để tăng precision.
- Kéo dài cửa sổ khi giúp tăng chất lượng đo mà không gây drift/carryover.
- Chọn metric chính dựa vào outcome nghiệp vụ có ý nghĩa và độ biến thiên hợp lý.

**Nhiều events hơn không tự thay thế nhiều cụm hơn.**

### 14.3. Power simulation theo đúng cluster

Một mô phỏng thực tế nên:

1. Sinh hoặc resample **cluster sizes** D theo dữ liệu lịch sử.
2. Sinh clicks X có cấu trúc phụ thuộc trong cluster (ví dụ store-level random effects), không áp giả định Bernoulli độc lập không có cơ sở.
3. Đặt effect giả định trên **ratio-policy estimand** hoặc cơ chế sinh X,D.
4. Áp đúng scheme phân bổ A/B theo store, strata/cặp.
5. Phân tích mỗi simulated experiment bằng **cùng estimator và test** dự định dùng thật.
6. Ước lượng Type I error/power và MDE trong nhiều kịch bản cluster heterogeneity.

Không nên dựa vào giả định hiệu quả tác động chỉ xuất hiện ở numerator khi denominator có thể bị thay đổi do giao diện.

## 15. Thực hành Python: từ bảng cửa hàng đến ratio scorecard

Các đoạn mã dưới tự tạo dữ liệu giả định, **không đọc tệp bên ngoài**. Cần **Python 3, pandas và NumPy**; phần randomization test dùng thư viện chuẩn **itertools**. Chạy theo thứ tự trong cùng một notebook.

### 15.1. Tạo dữ liệu và kiểm tra hợp đồng

~~~python
import itertools
import numpy as np
import pandas as pd

stores = pd.DataFrame({
    "store_id": [
        "A01", "A02", "A03", "A04",
        "A05", "A06", "A07", "A08",
        "B01", "B02", "B03", "B04",
        "B05", "B06", "B07", "B08",
    ],
    "arm": ["A"] * 8 + ["B"] * 8,
    "impressions": [
        40, 60, 80, 100, 120, 140, 160, 100,
        50, 70, 90, 110, 130, 150, 120, 80,
    ],
    "clicks": [
        8, 15, 18, 20, 20, 22, 24, 23,
        11, 19, 20, 25, 28, 30, 27, 20,
    ],
})

assert len(stores) == 16
assert stores["store_id"].is_unique
assert stores.notna().all().all()
assert set(stores["arm"]) == {"A", "B"}
assert stores["impressions"].ge(0).all()
assert stores["clicks"].ge(0).all()
assert stores["clicks"].le(stores["impressions"]).all()
assert stores.groupby("arm")["store_id"].nunique().to_dict() == {
    "A": 8, "B": 8
}

totals = stores.groupby("arm").agg(
    clusters=("store_id", "nunique"),
    impressions=("impressions", "sum"),
    clicks=("clicks", "sum"),
)
print(totals)

assert totals.loc["A", "impressions"] == 800
assert totals.loc["B", "impressions"] == 800
assert totals.loc["A", "clicks"] == 150
assert totals.loc["B", "clicks"] == 180
~~~

**Không sửa dữ liệu** chỉ vì một cửa hàng có CTR không giống phần lớn cửa hàng khác. Cần đối soát nguồn, eligibility, assignment, impression_id và hợp đồng tracking. **Không nhân dòng bằng JOIN event** rồi coi các hàng mới là nhiều cửa hàng được randomize.

### 15.2. Tính tỷ số tổng và trung bình tỷ lệ cửa hàng

~~~python
stores["store_ctr"] = (
    stores["clicks"] / stores["impressions"]
)
totals["ratio_ctr"] = (
    totals["clicks"] / totals["impressions"]
)
totals["mean_store_ctr"] = (
    stores.groupby("arm")["store_ctr"].mean()
)
totals["clicks_per_store"] = (
    totals["clicks"] / totals["clusters"]
)
totals["impressions_per_store"] = (
    totals["impressions"] / totals["clusters"]
)

print(totals.round(6))
ctr_diff = (
    totals.loc["B", "ratio_ctr"]
    - totals.loc["A", "ratio_ctr"]
)
store_diff = (
    totals.loc["B", "mean_store_ctr"]
    - totals.loc["A", "mean_store_ctr"]
)
relative_lift = ctr_diff / totals.loc["A", "ratio_ctr"]

assert np.isclose(totals.loc["A", "ratio_ctr"], 0.1875)
assert np.isclose(totals.loc["B", "ratio_ctr"], 0.225)
assert np.isclose(ctr_diff, 0.0375)
assert np.isclose(relative_lift, 0.20)
assert np.isclose(
    totals.loc["A", "mean_store_ctr"],
    0.19735119047619049
)
assert np.isclose(
    totals.loc["B", "mean_store_ctr"],
    0.22891351703851706
)
assert np.isclose(store_diff, 0.031562326562326576)
~~~

**Lưu ý:** Nếu một store có 0 impression, **store_ctr** của store ấy sẽ không xác định; không tự gán store_ctr=0 khi tính mean-of-ratios. Với ratio-of-totals, vẫn giữ store có tổng \((X,D)=(0,0)\) khi thống kê theo assignment và resampling.

## 16. Thực hành Python: delta method theo cụm

### 16.1. Hàm ratio và linearized SE

~~~python
def ratio_delta_by_cluster(
    frame: pd.DataFrame,
    numerator: str,
    denominator: str,
) -> dict:
    """Ratio-of-sums + SE xấp xỉ từ các cụm độc lập.

    Mỗi dòng của frame là một đơn vị ngẫu nhiên hóa (store).
    """
    x = frame[numerator].to_numpy(dtype=float)
    d = frame[denominator].to_numpy(dtype=float)
    n = len(frame)

    if n < 2:
        raise ValueError("Cần ít nhất hai cụm để tính phương sai mẫu")
    if np.any(d < 0):
        raise ValueError("Denominator âm không hợp lệ trong ví dụ")
    if d.sum() <= 0:
        return {
            "n_clusters": n, "ratio": np.nan,
            "se": np.nan, "z_variance": np.nan,
        }

    ratio = x.sum() / d.sum()
    mean_d = d.mean()
    z = x - ratio * d
    s2_z = z.var(ddof=1)
    se = np.sqrt(s2_z / (n * mean_d**2))

    assert np.isclose(z.sum(), 0.0, atol=1e-10)
    return {
        "n_clusters": n,
        "ratio": ratio,
        "mean_denominator": mean_d,
        "z_variance": s2_z,
        "se": se,
    }

a = stores.loc[stores["arm"].eq("A")]
b = stores.loc[stores["arm"].eq("B")]
ca = ratio_delta_by_cluster(a, "clicks", "impressions")
cb = ratio_delta_by_cluster(b, "clicks", "impressions")

se_diff = np.hypot(ca["se"], cb["se"])
delta_normal_ci = (
    ctr_diff + np.array([-1.0, 1.0]) * 1.96 * se_diff
)

print("Arm A:", ca)
print("Arm B:", cb)
print("CTR B-A:", ctr_diff)
print("Cluster delta SE:", se_diff)
print("Illustrative normal CI:", delta_normal_ci)

assert np.isclose(ca["z_variance"], 14.75)
assert np.isclose(cb["z_variance"], 4.339285714285714)
assert np.isclose(ca["se"], 0.013578475614000269)
assert np.isclose(cb["se"], 0.007364853795464744)
assert np.isclose(se_diff, 0.015447202705621863)
~~~

### 16.2. So với naive Bernoulli SE và xấp xỉ df

~~~python
p_a = float(totals.loc["A", "ratio_ctr"])
p_b = float(totals.loc["B", "ratio_ctr"])
naive_event_se = np.sqrt(
    p_a * (1 - p_a) / totals.loc["A", "impressions"]
    + p_b * (1 - p_b) / totals.loc["B", "impressions"]
)

var_a = ca["se"]**2
var_b = cb["se"]**2
df_approx = (var_a + var_b)**2 / (
    var_a**2 / (ca["n_clusters"] - 1)
    + var_b**2 / (cb["n_clusters"] - 1)
)

print("NAIVE event Bernoulli SE:", naive_event_se)
print("Cluster delta SE:", se_diff)
print("Approximate Welch-type df:", df_approx)

assert np.isclose(naive_event_se, 0.02020887026778093)
assert np.isclose(df_approx, 10.790580379725494)
~~~

**Không gọi naive event SE là đáp án thay thế.** Phép tính ấy chỉ giúp thấy **sự khác biệt mô hình sai số**. Dù lớn hơn cluster SE trong bộ số học này, nó vẫn không tôn trọng store randomization và các yếu tố thiết kế.

### 16.3. Kiểm tra store-level influence bằng leave-one-out

~~~python
def ctr_of_arm(frame):
    denom = frame["impressions"].sum()
    return frame["clicks"].sum() / denom if denom > 0 else np.nan

loo = []
for _, row in stores.iterrows():
    excluded = stores.loc[stores["store_id"].ne(row["store_id"])]
    aa = excluded.loc[excluded["arm"].eq("A")]
    bb = excluded.loc[excluded["arm"].eq("B")]
    loo.append({
        "excluded_store": row["store_id"],
        "arm": row["arm"],
        "ctr_diff_without_store": ctr_of_arm(bb) - ctr_of_arm(aa),
    })

loo_df = pd.DataFrame(loo)
print(loo_df.sort_values("ctr_diff_without_store"))
assert len(loo_df) == 16
assert loo_df["ctr_diff_without_store"].notna().all()
~~~

Đây là **sensitivity analysis**: xem một store có chi phối tỷ số chênh lệch không. **Không xóa store vì nó làm kết quả kém đẹp**; nếu store hợp lệ và thuộc target, việc bỏ store đổi phạm vi ứng dụng. Nếu có lỗi tracking, cần sửa dựa vào bằng chứng và quy tắc chất lượng dữ liệu.

## 17. Thực hành Python: cluster bootstrap và randomization test

### 17.1. Cluster bootstrap tách theo arm

~~~python
rng = np.random.default_rng(2026)
N_BOOT = 5000
bootstrap_effects = np.empty(N_BOOT, dtype=float)

for draw in range(N_BOOT):
    sample_a = a.iloc[
        rng.integers(0, len(a), size=len(a))
    ]
    sample_b = b.iloc[
        rng.integers(0, len(b), size=len(b))
    ]
    bootstrap_effects[draw] = (
        ctr_of_arm(sample_b) - ctr_of_arm(sample_a)
    )

valid = np.isfinite(bootstrap_effects)
valid_fraction = valid.mean()
print("Valid bootstrap fraction:", valid_fraction)

if valid_fraction < 0.95:
    print(
        "CẢNH BÁO: denominator bootstrap bằng 0 nhiều lần;",
        "không nên báo percentile CI máy móc."
    )
else:
    print(
        "Percentile bootstrap 95% (minh họa):",
        np.quantile(
            bootstrap_effects[valid], [0.025, 0.975]
        )
    )

assert valid_fraction == 1.0  # D_i>0 cho mọi store ở ví dụ này.
~~~

**Bootstrap không phải randomization test:** bootstrap này mô phỏng việc lấy mẫu **các store** từ một quần thể giả định. Randomization test bên dưới giữ **16 store cố định** và thay đổi **assignment** theo thiết kế, dưới một sharp null cụ thể.

### 17.2. Liệt kê tất cả phân bổ 8 B / 8 A

~~~python
clicks = stores["clicks"].to_numpy(dtype=float)
impressions = stores["impressions"].to_numpy(dtype=float)
N = len(stores)
N_B = 8

observed = ctr_of_arm(b) - ctr_of_arm(a)
total_clicks = clicks.sum()
total_impressions = impressions.sum()
extreme_count = 0
assignment_count = 0
tol = 1e-12

for chosen_b in itertools.combinations(range(N), N_B):
    chosen_b = np.asarray(chosen_b, dtype=int)
    b_clicks = clicks[chosen_b].sum()
    b_impressions = impressions[chosen_b].sum()
    a_clicks = total_clicks - b_clicks
    a_impressions = total_impressions - b_impressions

    # Mọi mẫu số dương trong bộ dữ liệu chính.
    statistic = (
        b_clicks / b_impressions
        - a_clicks / a_impressions
    )
    assignment_count += 1
    if abs(statistic) >= abs(observed) - tol:
        extreme_count += 1

sharp_null_p = extreme_count / assignment_count
print("Assignments:", assignment_count)
print("As/more extreme:", extreme_count)
print("Two-sided sharp-null p:", sharp_null_p)

assert assignment_count == 12870
assert extreme_count == 632
assert np.isclose(sharp_null_p, 632 / 12870)
~~~

**Điều kiện cực kỳ quan trọng:** Đây là randomization p-value cho **sharp null không thay đổi cả clicks lẫn impressions ở bất cứ store nào**. Không tự dùng nó để kết luận weak null chỉ về hiệu ratio, và không dùng tập hoán đổi này nếu thiết kế thật có **matched pairs, stratification hoặc xác suất phân bổ khác nhau**.

### 17.3. Đọc kết quả chẩn đoán mà không phóng đại

| Kết quả | Giá trị bộ dữ liệu giả định | Diễn giải thận trọng |
| --- | ---: | --- |
| CTR ratio A | **18,75%** | Clicks/impressions dưới A trong mẫu. |
| CTR ratio B | **22,50%** | Clicks/impressions dưới B trong mẫu. |
| B − A | **+3,75 pp** | Chênh lệch tỷ số tổng quan sát. |
| Cluster delta SE | **≈1,545 pp** | Xấp xỉ từ 8 store/arm, không chứng minh normality. |
| Normal plug-in 95% CI | **≈[+0,72; +6,78] pp** | Minh họa; mẫu ít cụm, coverage có thể sai. |
| Sharp-null permutation p | **≈0,0491** | Chỉ dành cho sharp null cả X và D không đổi. |
| Mean store CTR diff | **≈+3,16 pp** | Estimand khác, cân đều cửa hàng. |

Kết quả dương ở nhiều cách nhìn là tín hiệu đáng kiểm tra, nhưng **không đủ để tuyên bố tác động tổng thể ổn định** nếu mẫu, đo lường hoặc điều kiện áp dụng còn bất định.

## 18. Thực hành R: đối soát và delta SE

Mã R dưới dùng **base R**, không yêu cầu package. Toàn bộ dữ liệu là bộ 16 store ở mục 1.

### 18.1. Tạo bảng và scorecard

~~~r
stores <- data.frame(
  store_id = c(
    sprintf("A%02d", 1:8),
    sprintf("B%02d", 1:8)
  ),
  arm = rep(c("A", "B"), each = 8),
  impressions = c(
    40, 60, 80, 100, 120, 140, 160, 100,
    50, 70, 90, 110, 130, 150, 120, 80
  ),
  clicks = c(
    8, 15, 18, 20, 20, 22, 24, 23,
    11, 19, 20, 25, 28, 30, 27, 20
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(stores) == 16L,
  !anyDuplicated(stores$store_id),
  !anyNA(stores),
  all(stores$impressions >= 0),
  all(stores$clicks >= 0),
  all(stores$clicks <= stores$impressions)
)

a <- subset(stores, arm == "A")
b <- subset(stores, arm == "B")
stopifnot(nrow(a) == 8L, nrow(b) == 8L)

ratio <- function(x) {
  sum(x$clicks) / sum(x$impressions)
}
ra <- ratio(a)
rb <- ratio(b)
diff_ratio <- rb - ra

mean_store_ctr_a <- mean(a$clicks / a$impressions)
mean_store_ctr_b <- mean(b$clicks / b$impressions)

print(c(
  ratio_ctr_A = ra,
  ratio_ctr_B = rb,
  B_minus_A = diff_ratio,
  mean_store_ctr_A = mean_store_ctr_a,
  mean_store_ctr_B = mean_store_ctr_b,
  equal_store_diff = mean_store_ctr_b - mean_store_ctr_a
))

stopifnot(isTRUE(all.equal(ra, 0.1875)))
stopifnot(isTRUE(all.equal(rb, 0.225)))
stopifnot(isTRUE(all.equal(diff_ratio, 0.0375)))
stopifnot(isTRUE(all.equal(
  mean_store_ctr_b - mean_store_ctr_a,
  0.031562326562326576
)))
~~~

### 18.2. Linearization cấp store

~~~r
ratio_delta <- function(x) {
  n <- nrow(x)
  if (n < 2L || sum(x$impressions) <= 0) {
    return(c(ratio = NA_real_, z_var = NA_real_,
             se = NA_real_))
  }
  rr <- sum(x$clicks) / sum(x$impressions)
  z <- x$clicks - rr * x$impressions
  z_var <- var(z)
  se <- sqrt(z_var / (n * mean(x$impressions)^2))
  c(ratio = rr, z_var = z_var, se = se)
}

da <- ratio_delta(a)
db <- ratio_delta(b)
se_diff <- sqrt(da[["se"]]^2 + db[["se"]]^2)

print(da)
print(db)
print(c(
  diff = diff_ratio,
  delta_SE = se_diff,
  naive_normal_lower = diff_ratio - 1.96 * se_diff,
  naive_normal_upper = diff_ratio + 1.96 * se_diff
))

stopifnot(isTRUE(all.equal(da[["z_var"]], 14.75)))
stopifnot(isTRUE(all.equal(
  db[["z_var"]], 4.339285714285714
)))
stopifnot(abs(se_diff - 0.0154472027) < 1e-8)
~~~

### 18.3. Cluster bootstrap trong R

~~~r
set.seed(2026)
B_BOOT <- 5000L

draw_store <- function(x) {
  x[
    sample.int(nrow(x), size = nrow(x), replace = TRUE),
    ,
    drop = FALSE
  ]
}

boot <- rep(NA_real_, B_BOOT)
for (j in seq_len(B_BOOT)) {
  aa <- draw_store(a)
  bb <- draw_store(b)
  if (sum(aa$impressions) > 0 &&
      sum(bb$impressions) > 0) {
    boot[j] <- ratio(bb) - ratio(aa)
  }
}

valid_fraction <- mean(is.finite(boot))
cat("Valid fraction:", valid_fraction, "\n")
if (valid_fraction < 0.95) {
  cat("CẢNH BÁO: nhiều replicate denominator bằng 0.\n")
} else {
  print(quantile(boot[is.finite(boot)], c(0.025, 0.975)))
}
stopifnot(valid_fraction == 1)
~~~

### 18.4. Randomization test chính xác bằng combn

~~~r
# Chỉ áp dụng cho sharp null không thay đổi clicks và impressions
# dưới complete randomization chọn đúng 8 B trong 16 store.
all_b <- combn(seq_len(nrow(stores)), 8)
observed <- diff_ratio
total_x <- sum(stores$clicks)
total_d <- sum(stores$impressions)

stats_per_assignment <- apply(all_b, 2, function(ids) {
  b_x <- sum(stores$clicks[ids])
  b_d <- sum(stores$impressions[ids])
  a_x <- total_x - b_x
  a_d <- total_d - b_d
  b_x / b_d - a_x / a_d
})

extreme <- sum(
  abs(stats_per_assignment) >= abs(observed) - 1e-12
)
p_sharp <- extreme / length(stats_per_assignment)

print(c(
  assignments = length(stats_per_assignment),
  as_extreme = extreme,
  p_sharp_null = p_sharp
))
stopifnot(length(stats_per_assignment) == 12870L)
stopifnot(extreme == 632L)
~~~

**Kết quả randomization không thay cho interval của target ratio effect.** Nó kiểm tra **sharp null** theo tất cả cách phân bổ hợp lệ với 8/8. Nếu thiết kế thực tế có pairing/stratification, phép combn 16 chọn 8 này **không được dùng**.

## 19. Kiểm tra nguồn dữ liệu và vận hành trước kết luận

### 19.1. Checklist data contract

| Điều kiện | Cần xác minh |
| --- | --- |
| **Assignment** | 16 store được phân một lần, mỗi store A/B ổn định, tỷ lệ 8/8 đúng kỳ vọng. |
| **SRM** | Phân phối stores được gán so với tỷ lệ kế hoạch, không dùng impressions thay stores để kiểm SRM. |
| **Grain** | Một dòng/store trong bảng phân tích; nếu dữ liệu event, có khóa store_id, impression_id, click_id thích hợp. |
| **No double count** | JOIN event/click/order có làm nhân impressions hay revenue không? |
| **Time window** | Cửa sổ đo đủ kỳ, đồng nhất theo store, có late arrivals/backfill? |
| **Click definition** | Clicks≤impressions theo định nghĩa one click per impression của bài. |
| **Missing vs zero** | Store có 0 exposure thật khác store mất log; không tự điền missing bằng 0. |
| **Denominator drift** | Giao diện có thay đổi số impressions/store hay tracking impression? |
| **Cluster independence** | Store có khách/nhân viên chia sẻ, chiến dịch vùng hoặc spillover giữa stores? |
| **Outliers** | Store lớn/CTR lạ là số hợp lệ, cấu hình khác hay lỗi data? |
| **Guardrails** | Click quality, revenue/store, refunds, latency, complaints và chi phí vận hành. |

### 19.2. SRM phải đo theo đơn vị randomization

Nếu kế hoạch là **50% cửa hàng A, 50% cửa hàng B**, SRM được kiểm trên **số cửa hàng được phân bổ**, không trên **số impressions**. B có nhiều impressions hơn A **không tự là SRM**, vì impressions là outcome/denominator sau phân bổ và có thể bị treatment ảnh hưởng.

Với ví dụ này n_A=n_B=8 đúng 8/8, nhưng **không chứng minh pipeline ngẫu nhiên hóa chính xác**. Cần xác minh logs, assignments, eligibility và store bị loại trước/sau phân bổ.

### 19.3. Guardrails bắt buộc khi CTR là primary metric

CTR tăng có thể đi kèm:

- **Clicks không chất lượng**, tăng click nhầm/click bait.
- **Impressions/store** đổi mạnh, khiến ratio mô tả tập cơ hội khác.
- **Conversion/store hoặc revenue/store** giảm dù CTR tăng.
- **Latency, lỗi checkout**, khiếu nại hoặc vận hành quá tải.
- Phân phối lợi ích chênh mạnh giữa cửa hàng lớn và nhỏ.

Thử nghiệm nâng cao phải chọn **primary metric, guardrails, ngưỡng ra quyết định, cỡ mẫu và stopping rule trước khi xem kết quả**, rồi kiểm tra độ tin cậy của scheme khi đọc bảng kết quả.

### 19.4. Peeking và nhiều metric

Nếu mỗi ngày xem CTR, clicks/store, revenue/store và hàng chục phân khúc rồi dừng khi có p<0,05, Type I error có thể lớn hơn mức đã định. Cần kế hoạch cố định hoặc **sequential testing** đúng thiết kế, đồng thời có phương án **multiple testing** nếu nhiều giả thuyết được xác nhận.

Không chọn **ratio-of-totals** thay cho **mean store CTR** sau khi xem phép nào có kết quả thuận lợi; đó là **đổi estimand hậu nghiệm**.

## 20. Quy trình phân tích có thể tái sử dụng

1. **Viết câu hỏi:** hiệu quả trên một impression, một người dùng, một cửa hàng hay doanh thu toàn hệ thống?
2. **Chốt estimand:** ratio của totals, mean store rates hay mean clicks/store, và population/ITT.
3. **Xác nhận đơn vị randomization:** store, user, household, geo, store×period, pair hay stratum?
4. **Kiểm tra assignment/SRM:** số đơn vị được gán, tỷ lệ mong đợi, crossover/attrition.
5. **Chốt numerator/denominator:** cùng kỳ, cùng attribution, không nhân bản JOIN, handling zero/missing.
6. **Aggregate đúng cấp:** giữ cặp \((X_i,D_i)\) trên một dòng mỗi đơn vị randomization.
7. **Đối soát totals:** sums, counts, zero-denominator, outlier và các đơn vị bất thường.
8. **Tính ratio và absolute/relative lift** theo metric contract.
9. **Đối chiếu mean-of-ratios** để thấy khác biệt trọng số, không đánh đồng estimand.
10. **Ước lượng uncertainty** bằng delta/linearization theo cụm và phương pháp đúng scheme.
11. **Kiểm tra số cụm nhỏ:** bootstrap và randomization test với null/assignment phù hợp, tính độ nhạy store-level.
12. **Xem denominator effect:** impressions/store, clicks/store và guardrails nghiệp vụ.
13. **Đánh giá quyết định:** CI, mục tiêu thực tiễn, power/MDE, cơ chế tracking, multiple testing/peeking.
14. **Báo cáo rõ giới hạn:** khác cấp ngẫu nhiên hóa, cluster heterogeneity, interference, ngoại suy và treatment definitions.

## 21. Mẫu báo cáo cho người ra quyết định

> **Bối cảnh:** Thử nghiệm giao diện theo **store_id**, ngẫu nhiên hóa 8 cửa hàng A và 8 cửa hàng B. Tổng theo arm: A **150/800 clicks/impressions**, B **180/800**. Đây là **dữ liệu giả định phục vụ bài học**.
>
> **Metric chính — impression-weighted CTR:** A **18,75%**, B **22,50%**; B−A **+3,75 điểm phần trăm** (relative lift **+20%**).
>
> **Làm rõ estimand:** Trung bình **CTR từng cửa hàng** với trọng số store bằng nhau chỉ tăng khoảng **+3,16 điểm phần trăm**. Sự khác biệt là do cửa hàng có số impressions khác nhau.
>
> **Độ bất định:** Cluster-level delta SE cho chênh lệch khoảng **1,545 điểm phần trăm**. Khoảng normal plug-in minh họa khoảng **+0,72 tới +6,78 điểm**, nhưng chỉ có **8 cửa hàng/arm**, nên không được xem đây là bằng chứng suy luận chắc chắn. Randomization test complete 8/8 cho **sharp null không đổi clicks và impressions ở mọi store** có p khoảng **0,0491**, một null **khác** với chỉ ratio-effect bằng 0.
>
> **Rủi ro:** Dữ liệu có nhiều impressions trên cùng cửa hàng; không tính SE như 1.600 đơn vị ngẫu nhiên hóa. Ratio CTR có thể thay đổi vì denominator/impressions thay đổi theo giao diện. Cần xem **clicks/store, impressions/store, conversion/revenue và guardrails**, kiểm tra assignment/SRM, tracking và ảnh hưởng của các cửa hàng lớn.
>
> **Đề xuất:** Không quyết định triển khai chỉ dựa trên một p-value ở n=8 cụm/arm. Xác minh thiết kế và dữ liệu, đánh giá độ nhạy theo cluster, và nếu cần xác nhận tác động nhỏ ở mức rủi ro thấp, tăng **số cụm** hoặc dùng thiết kế phân tầng/ghép cặp được chuẩn bị trước.

**Lưu ý:** Không suy ra B chắc chắn làm CTR quần thể tăng **đúng 3,75 pp**. Điểm ước lượng, khoảng bất định, điều kiện nhận diện và khả năng triển khai là các phần khác nhau của quyết định.

## 22. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng 800 impressions làm n độc lập khi randomize theo store | Pseudoreplication; bỏ qua phụ thuộc trong store. | Tính variance/test theo **store** và scheme thực tế. |
| Lấy mean store CTR rồi gọi là CTR toàn hệ thống | Cân mỗi store bằng nhau, khác impression-weighted ratio. | Định nghĩa estimand và công thức trước. |
| Chỉ lấy clicks variance, bỏ D variance/covariance | Ratio là hàm của cả X lẫn D. | Dùng delta \(\operatorname{Var}(X-RD)\) hoặc phương pháp ratio phù hợp. |
| Tách clicks khỏi impressions khi bootstrap | Phá covariance và ràng buộc dữ liệu. | Resample **cặp tổng trên cùng cụm**. |
| Resample user khi randomize store | User cùng store không độc lập theo assignment. | Resample/kiểm định ở **store**. |
| Áp matched-pair test như randomization 8/8 tùy ý | Hoán đổi không theo scheme thiết kế. | Giữ hoán đổi **trong cặp**. |
| Báo mean ratio cửa hàng có D=0 là 0 | \(0/0\) không xác định. | Giữ cụm cho ITT/totals; quy định handling tỷ lệ store riêng. |
| Thêm epsilon mẫu số để tránh lỗi | Tạo ra ratio khác. | Báo undefined và xem nguồn/estimand. |
| Kết luận p=0,0491 chứng minh ratio effect >0 | P này kiểm tra **sharp null trên X và D**. | Nêu rõ null, scheme, effect size và interval phù hợp. |
| Tuyên bố cluster SE luôn lớn hơn naive SE | Chiều sai lệch tùy dữ liệu/correlation/estimand. | Chọn estimator bằng **thiết kế**, không bằng độ lớn SE. |
| Lấy cửa hàng rất lớn ra khỏi mẫu vì đổi kết quả | Thay đổi population, có thể selection. | Đối soát nguồn và báo leave-one-out sensitivity. |
| Giả định một CI hẹp xử lý thiếu overlap hoặc interference | Vấn đề nhận diện khác sampling variability. | Nêu giới hạn causal, thiết kế và dữ liệu cần bổ sung. |
| Thử 20 metric rồi chọn CTR có p nhỏ | Multiple testing/cherry-picking. | Chốt primary, guardrails, family trước. |
| Dừng sớm khi p<0,05 lần đầu | Optional stopping làm sai mức lỗi của test cố định. | Dùng stopping rule đã định hoặc sequential method. |
| Cho rằng tăng CTR đồng nghĩa tăng doanh thu | Click chất lượng thấp hoặc denominator đổi. | Báo clicks/store, conversion, revenue và chi phí/guardrails. |

## 23. Bài tập thực hành

**Bài A–D** dùng đúng bảng 16 cửa hàng của mục 1, không thay đổi dữ liệu. **Bài E** là tình huống riêng, không cộng số vào bảng chính.

### Bài A — Xác định estimand và tính ratio

1. Đơn vị ngẫu nhiên hóa và đơn vị đo của thử nghiệm là gì? Có thể gọi 1.600 impressions là 1.600 đơn vị được randomize không?
2. Tính tổng clicks và impressions ở mỗi arm, từ đó tính tỷ số CTR A/B.
3. Tính **absolute difference B−A theo pp** và **relative lift**.
4. Tính clicks/store và impressions/store bình quân. Chúng có cùng đơn vị với CTR không?
5. Phân biệt hai câu hỏi: “CTR trên một impression theo chính sách” và “CTR của một cửa hàng ngẫu nhiên được chọn đồng đều”.

### Bài B — Trọng số và mean-of-ratios

1. Với A07 có 160 impressions và A01 có 40 impressions, tính trọng số của mỗi cửa hàng trong ratio CTR A.
2. Vì sao mean of store CTRs A ≈19,7351% khác ratio CTR A=18,75%?
3. Tính mean store CTR B ≈22,8914% và chênh lệch mean-of-store-rates.
4. Khi nào ratio-of-totals và mean-of-store-ratios bằng nhau?
5. Treatment làm tăng impressions/cửa hàng nhưng CTR giảm: có chắc clicks/store cũng giảm không?

### Bài C — Linearization và delta method

1. Viết \(Z_i=X_i-\widehat RD_i\). Với A, tính Z của **A01, A07, A08**.
2. Vì sao \(\sum_iZ_i=0\) khi \(\widehat R=\sum X_i/\sum D_i\)?
3. Cho \(s_{Z,A}^2=14,75\), \(s_{Z,B}^2\approx4,339286\), \(\overline D_A=\overline D_B=100\), \(n_A=n_B=8\). Tính SE ratio A, ratio B và SE chênh lệch.
4. Dùng xấp xỉ normal 1,96 để tạo khoảng minh họa cho B−A. Có được khẳng định đây là CI 95% đáng tin khi mỗi arm chỉ có 8 store không?
5. Nếu dùng công thức Bernoulli độc lập với n=800 impressions mỗi arm được SE≈0,02021, có thể chọn nó chỉ vì lớn hơn delta cluster SE không?

### Bài D — Bootstrap và randomization

1. Mô tả bootstrap đúng cấp: lấy lại **cái gì**, có giữ cặp X,D và arm không?
2. Nếu một replicate có tổng impressions arm B=0, CTR B nên là bao nhiêu?
3. Với complete randomization đúng 8 B trong 16 store, có bao nhiêu phân bổ khả dĩ?
4. Phát biểu **sharp null** để phép permutation giữ cố định clicks và impressions của mỗi store hợp lệ.
5. Bộ số có **632/12.870** phân bổ đạt thống kê \(|T|\) cực đoan bằng hoặc hơn quan sát. p-value là bao nhiêu và nó **không** chứng minh điều gì?
6. Nếu randomization theo 8 matched pairs, vì sao không được dùng tổ hợp 16 chọn 8 như thiết kế complete randomization?

### Bài E — Chọn đúng đơn vị trong tình huống khác

Một công ty muốn kiểm tra cách sắp xếp trang chủ. Phiên bản A/B được phân **theo hộ gia đình**; mỗi hộ có 2–5 thành viên, mỗi thành viên có nhiều phiên, mỗi phiên có nhiều impressions và có thể có nhiều đơn. Báo cáo dự thảo đề nghị:

> “Dùng tổng revenue chia tổng orders để tính AOV, sau đó kiểm định trên từng đơn như các quan sát độc lập. Với CTR, dùng mean(clicks/impressions) trên từng phiên; hộ không có phiên thì bỏ. Từ 5.000 đơn và 100.000 impressions, chắc chắn power rất cao. Dừng sớm khi CTR có p<0,05, không cần kiểm tra doanh thu.”

Hãy chỉ ra **ít nhất bảy vấn đề**. Đề xuất grain, metric contract, phương pháp uncertainty, kiểm tra denominator zero và các guardrails phù hợp.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** Randomization theo **16 cửa hàng**, 8 mỗi arm; impressions/clicks là **sự kiện đo** nằm trong cửa hàng, không có 1.600 assignment độc lập. A có 150/800 ⇒ **18,75%**; B 180/800 ⇒ **22,50%**. Hiệu B−A **+3,75 pp**, lift \((22,50-18,75)/18,75=+20\%\). Impressions/store là **100** ở mỗi arm; clicks/store A **18,75**, B **22,50**, hiệu **+3,75 clicks/store** — đơn vị khác pp. Ratio CTR cân theo số impression; mean store CTR cân mỗi cửa hàng bằng nhau.

**Bài B:** A07 trọng số **160/800=20%**, A01 **40/800=5%**. Cửa hàng A07 có CTR thấp hơn A01; ratio cân nhiều hơn cửa hàng có nhiều impressions nên khác mean CTR store. Mean store CTR A **19,7351%**; B **22,8914%**; chênh **≈+3,1562 pp**. Hai estimand có thể trùng khi **D_i bằng nhau ở mọi store** hoặc do những điều kiện đặc biệt khiến weighted và unweighted mean bằng nhau. Nếu B tạo thêm impressions với tốc độ cao hơn tăng clicks, CTR có thể **giảm dù clicks/store tăng**.

**Bài C:** A01 \(Z=8-0,1875(40)=+0,50\); A07 \(24-0,1875(160)=-6,00\); A08 \(23-0,1875(100)=+4,25\). Tổng Z = tổng X − \(\widehat R\) tổng D =0. SE A \(\sqrt{14,75/(8\times100^2)}\approx0,0135785=1,358\) pp; SE B \(\sqrt{4,339286/(8\times100^2)}\approx0,0073649=0,736\) pp; SE hiệu \(\sqrt{SE_A^2+SE_B^2}\approx0,0154472=1,545\) pp. Khoảng normal plug-in \(0,0375\pm1,96(0,0154472)\approx[0,00722;0,06778]\), tức **+0,72 đến +6,78 pp**. Đây là **xấp xỉ** có thể kém với 8 cụm/arm. Naive Bernoulli theo 800 impressions không bảo đảm phản ánh store randomization; **không chọn chỉ theo độ lớn SE**.

**Bài D:** Bootstrap lấy lại **cửa hàng** trong từng arm, giữ nguyên cặp tổng X,D. Nếu tổng D=0 trong replicate, CTR **không xác định** (NaN/NA), cần báo tỷ lệ replicate invalid. Complete randomization có \(\binom{16}{8}=12.870\) phân bổ. Sharp null: **treatment không đổi cả clicks và impressions tiềm năng của bất kỳ store nào**, \(X_i(1)=X_i(0)\), \(D_i(1)=D_i(0)\). P hai phía theo \(|T|\) **632/12.870≈0,0491**; nó **không** là xác suất B thắng và không kiểm định chính xác mọi weak null về ratio quần thể. Nếu ghép cặp, chỉ hoán đổi nhãn **trong mỗi cặp**, không chọn tổ hợp store tùy ý, nên phải dùng tập phép phân bổ đúng thiết kế.

**Bài E:** (1) Đơn vị randomization là **hộ**, không phải đơn/impression; (2) các thành viên/phiên/đơn thuộc hộ có phụ thuộc; (3) AOV ratio total revenue/orders là một estimand phù hợp nếu đúng định nghĩa, nhưng SE không được lấy từng đơn là độc lập; (4) mean session CTR khác impression-weighted CTR ratio; (5) lọc hộ không có phiên là chọn theo biến sau treatment nếu phiên bị treatment ảnh hưởng; (6) denominator orders/impressions có thể thay đổi do treatment; (7) hộ có 0 order không nên gán AOV=0; (8) 5.000 đơn/100.000 impressions không suy ra power nếu chỉ có ít hộ; (9) dừng theo p-value nhiều lần cần sequential design; (10) guardrails revenue per randomized household, margin, refund, checkout errors, churn và chất lượng tương tác không được bỏ. Phương pháp: **một dòng/hộ** với totals clicks/impressions/revenue/orders, nhóm assignment cố định; ratio-of-sums cho CTR/AOV, mean revenue/household cho ITT; **delta/linearization theo hộ, household bootstrap hoặc randomization test đúng scheme**, kiểm tra overlap, denominator 0, số hộ mỗi arm và SRM ở cấp household.

</details>

## Ghi nhớ

- **Đơn vị đo không nhất thiết là đơn vị ngẫu nhiên hóa.** Với A/B theo cửa hàng, clicks/impressions nằm trong cửa hàng và không tự độc lập.
- **Ratio-of-totals** \(\sum X_i/\sum D_i\) cân theo denominator; **mean-of-ratios** \(\frac1n\sum X_i/D_i\) cân theo cửa hàng, thường khác nhau.
- **Chọn estimand trước khi chọn công thức:** CTR hệ thống theo impression, trải nghiệm cửa hàng trung bình hay clicks/store là những câu hỏi khác nhau.
- **Delta method/linearization** dùng phương sai của \(X_i-\widehat RD_i\) theo **cụm ngẫu nhiên hóa**, không dùng giả định mỗi impression Bernoulli độc lập khi điều đó không đúng.
- **Bootstrap** giữ nguyên cặp X,D và resample **store**; **randomization test** hoán đổi assignment theo **thiết kế**, dưới một null được phát biểu chính xác.
- **Ít cụm** làm các xấp xỉ CI/SE mong manh dù event counts lớn. Naive SE có thể lớn hơn hoặc nhỏ hơn cluster SE trong một bộ dữ liệu; **chiều không xác định tính đúng phương pháp**.
- **Denominator sau treatment** có thể làm thay đổi ý nghĩa của CTR/AOV; cần báo cả numerator và denominator trên đơn vị ngẫu nhiên hóa.
- **Denominator zero, informative cluster size, SRM, tracking, outliers, matching/strata, guardrails và stopping rule** là các phần của kiểm định hợp lệ, không phải chú thích tùy chọn.
- Trong **DATA_ANALYTICS**, khuyến nghị triển khai phải phân biệt **giá trị ước lượng, bất định thống kê, giả định nhân quả và ý nghĩa kinh doanh**.

Trước khi công bố một kết quả A/B dựa trên tỷ số, hãy hỏi: **“Ai được ngẫu nhiên hóa, ai tạo tử số/mẫu số, các đơn vị đo phụ thuộc nhau thế nào, và phép suy luận có đang giả vờ rằng mỗi sự kiện là một lần thử độc lập không?”**
