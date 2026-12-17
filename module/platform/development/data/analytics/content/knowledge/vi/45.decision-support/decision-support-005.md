# Mô phỏng Monte Carlo để thể hiện bất định của kết quả

## Mục tiêu học tập

Trong chương **Hỗ trợ quyết định** của module **DATA_ANALYTICS**, một dự báo bằng một con số duy nhất thường chưa đủ để quyết định. Cùng một mức lợi ích kỳ vọng có thể đi kèm những khả năng lỗ, những kịch bản xấu và mức bất định rất khác nhau. **Mô phỏng Monte Carlo** giúp chuyển những giả định đầu vào có bất định thành **phân phối các kết quả có thể xảy ra**, để người ra quyết định nhìn thấy trade-off thay vì chỉ nhìn một trung bình.

Câu hỏi của bài:

> **Làm thế nào xây dựng, chạy, kiểm tra và trình bày mô phỏng Monte Carlo để so sánh những phương án kinh doanh trong điều kiện bất định, không nhầm kết quả mô phỏng với bằng chứng chắc chắn về tương lai?**

Sau bài, bạn có thể:

1. Viết rõ **câu hỏi quyết định, tập phương án, outcome, đơn vị đo, thời hạn, góc nhìn chi phí** và các ràng buộc.
2. Phân biệt **biến động ngẫu nhiên của kết quả (aleatory)**, **thiếu thông tin về tham số (epistemic)**, **bất định cấu trúc mô hình** và **sai số do số lượt mô phỏng hữu hạn**.
3. Chuyển câu hỏi kinh doanh thành công thức kết quả cho từng phương án và chọn phân phối đầu vào có lý do.
4. Xây dựng một mô hình **hai tầng Beta–Binomial**: lấy xác suất chuyển đổi chưa biết rồi lấy số chuyển đổi có điều kiện.
5. Thiết kế **joint simulation** dùng chung các yếu tố bất định và **common random numbers** để so sánh hai phương án công bằng.
6. Tính **expected value, median, P10/P90, xác suất lỗ, chênh lợi ích, quantile loss và conditional tail expectation**.
7. Giải thích vì sao phương án có **lợi ích kỳ vọng cao nhất** chưa chắc phù hợp một **ràng buộc xác suất lỗ** hoặc một quyết định có tổn thất bất đối xứng.
8. Kiểm kết quả Monte Carlo với **công thức giải tích và phân phối Beta–Binomial**, gồm công thức variance và xác suất lỗ.
9. Ước lượng **Monte Carlo standard error**, kiểm tính ổn định qua số lượt mô phỏng và seed, không nhầm số liệu simulation precision với độ chắc của mô hình kinh doanh.
10. Phân tích **nhạy cảm của giả định**, phụ thuộc giữa các biến, stress scenarios và các điều kiện khiến ranking đảo chiều.
11. Giới thiệu **Expected Value of Perfect Information (EVPI)** và **Expected Value of Sample Information (EVSI)** để đánh giá lợi ích của việc thu thêm thông tin.
12. Viết Python/NumPy/pandas và base R có seed, assertions, bảng tổng hợp và biểu đồ.
13. Chuẩn bị **đầu vào có grain, snapshot, data lineage** bằng SQL PostgreSQL và tránh leakage từ dữ liệu tương lai.
14. Tạo một bản ghi nhớ quyết định nêu **phương án, giới hạn, rủi ro, chủ sở hữu và điều kiện đảo quyết định**.
15. Hoàn thành **24 bài tập có đáp án** và tự đối chiếu các phép tính trong ví dụ.

> **Toàn bộ số liệu, phân phối và chi phí trong bài là giả lập để giảng dạy**, không phản ánh hiệu quả thực tế của Rental App hay một chiến dịch thật. Tác động nhân quả của marketing, giá hoặc sản phẩm không được suy ra chỉ từ mô phỏng. Không có thông tin thực hành bổ sung nào được giao ngoài đề bài và mô tả module.

## 1. Một quyết định cần phân phối kết quả, không chỉ một con số

Giả sử bộ phận tăng trưởng đang cân nhắc **mở một chiến dịch tiếp cận nhóm khách hàng đủ điều kiện**. Mỗi khách được tiếp cận có thể hoặc không tạo một chuyển đổi mang lại contribution margin. Nhóm cần chọn quy mô chiến dịch trước khi biết chính xác tỷ lệ chuyển đổi của đợt tới.

Ba phương án tại cùng thời điểm ra quyết định:

| Phương án | Tiếp cận tối đa | Chi phí cố định toàn kỳ | Lãi đóng góp / chuyển đổi |
| --- | ---: | ---: | ---: |
| **0 — Không triển khai** | **0 leads** | **0 triệu đồng** | Không phát sinh |
| **A — Quy mô nhỏ** | **400 leads** | **2,8 triệu đồng** | **0,1 triệu đồng** |
| **B — Quy mô lớn** | **800 leads** | **5,9 triệu đồng** | **0,1 triệu đồng** |

Quy ước của ví dụ:

- Một lead chỉ có thể tạo **tối đa một chuyển đổi** trong kỳ phân tích.
- 400 leads đầu của B là **cùng nhóm cơ hội** như A; B mở rộng thêm 400 leads. Điều này cho phép so sánh **nested actions** khi giả định nhóm bổ sung có cùng khả năng chuyển đổi.
- Chi phí **2,8 và 5,9 triệu đồng** đã tính mọi khoản cố định được đưa vào phạm vi mô hình; **0,1 triệu đồng** là contribution margin **sau các chi phí biến đổi theo chuyển đổi**, nên không trừ lần nữa.
- Lợi ích được tính trong **một kỳ chiến dịch**. Không đưa LTV nhiều năm hay doanh thu chưa trừ chi phí vào mà chưa điều chỉnh thời gian/discounting.
- Chưa xét giới hạn nhân sự, nguồn cung, tác động lẫn nhau, cannibalization, tác động dài hạn hoặc phân phối chất lượng leads. Các điều này được ghi thành **rủi ro mô hình và stress tests**, không âm thầm coi bằng 0.

### 1.1. Metric contract

| Thành phần | Định nghĩa |
| --- | --- |
| **Decision** | Chọn 0, A hoặc B **trước** kỳ chiến dịch |
| **Business outcome** | **Incremental net contribution** so với không triển khai, triệu VND |
| **Unit of opportunity** | Một lead hợp lệ, không tính duplicate |
| **Success event** | Một chuyển đổi hợp lệ theo cửa sổ attribution đã khóa |
| **Main uncertain parameter** | Xác suất chuyển đổi \(p\) trong kỳ |
| **Random outcome** | Số chuyển đổi \(C\) từ leads đã tiếp cận |
| **Risk metric** | \(P(Net<0)\), P10 và mức tổn thất ở đuôi thấp |
| **Decision rules** | Kỳ vọng tối đa hoặc kỳ vọng tối đa dưới giới hạn xác suất lỗ |
| **Counterfactual limitation** | Chưa có thiết kế nhân quả để khẳng định uplift do marketing |

### 1.2. Hai câu hỏi không được đánh đồng

**Câu hỏi dự báo:** Với các giả định về tỷ lệ chuyển đổi, chi phí và quy mô, phân phối của net contribution là gì?

**Câu hỏi nhân quả:** Nếu triển khai chiến dịch so với không triển khai, có bao nhiêu khách chuyển đổi **thêm do chiến dịch**?

Case mô phỏng đang giả định rằng mỗi conversion trong nhóm tiếp cận tạo contribution **incremental**, nhưng đây là một **giả định có tác động rất lớn**. Nếu một số khách vốn sẽ mua dù không chạy chiến dịch, phải thay mô hình bằng **incremental conversions/uplift** đã được ước lượng với thiết kế phù hợp. Không lấy kết quả Monte Carlo làm bằng chứng cho giả định uplift.

## 2. Bốn nguồn bất định cần tách riêng

### 2.1. Aleatory uncertainty: tính ngẫu nhiên của kết quả

Ngay cả nếu xác suất chuyển đổi \(p=0,08\) đã biết chính xác, một nhóm 400 leads không có nghĩa **luôn** có đúng 32 conversions. Số chuyển đổi có thể khác do các thử nghiệm Bernoulli ngẫu nhiên.

Khi cố định \(p\), mô hình:

\[
C\mid p,n\sim Binomial(n,p).
\]

\[
E(C\mid p,n)=np,\qquad Var(C\mid p,n)=np(1-p).
\]

Đó là **outcome noise** do lượng khách hữu hạn.

### 2.2. Epistemic uncertainty: chưa chắc về tham số

Trước chiến dịch, ta **chưa biết** tỷ lệ \(p\) sẽ là bao nhiêu. Để minh họa, nhóm gán phân phối bất định:

\[
\boxed{p\sim Beta(\alpha=8,\beta=92)}.
\]

\[
E[p]=\frac{8}{8+92}=\boxed{0,08=8\%}.
\]

\[
Var(p)=\frac{8\cdot92}{100^2\cdot101}
\approx0,0007287,\quad
SD(p)\approx\boxed{0,0270}.
\]

Chữ **Beta(8,92)** không tự biến thành sự thật chỉ vì mô hình dùng nó. Trong thực tế, parameters phải được **elicitation, historical calibration hoặc posterior inference** với metadata rõ; tập Beta giả lập này là một input assumption.

### 2.3. Structural/model uncertainty: mô hình có thể sai

Ví dụ, giả định 400 leads bổ sung trong B có **cùng p** như 400 leads đầu có thể sai: dễ tiếp cận khách phù hợp trước, còn nhóm mở rộng kém chất lượng hơn. Hoặc conversions có spillover, phụ thuộc theo khách, chiến dịch làm thay đổi thị trường.

Một triệu lần chạy cùng mô hình sai **không** làm structural uncertainty biến mất. Cần **scenarios, stress và model comparison**.

### 2.4. Monte Carlo error: do lấy số lượt hữu hạn

Nếu dùng 2.000 random draws, estimated mean/probability sẽ có độ rung vì random seed. Dùng 200.000 draws giúp **ước lượng chính phân phối đã giả định** chính xác hơn, nhưng **không làm kết quả kinh doanh thực tế bớt bất định**.

Phân biệt:

| Nguồn | Tăng lượt chạy giải quyết? | Cách xử lý chính |
| --- | --- | --- |
| Outcome randomness | **Không** | Dự báo cả phân phối |
| Parameter uncertainty | **Không** | Dữ liệu mới, cập nhật prior/posterior |
| Structural uncertainty | **Không** | Stress, backtest, alternate models |
| Monte Carlo sampling error | **Có**, xấp xỉ \(1/\sqrt{S}\) | Thêm draws, MCSE/convergence |

## 3. Model: biến ngẫu nhiên và công thức tiền tệ

Đặt \(p\) là xác suất chuyển đổi của đợt, chung cho hai phương án. Để **so sánh cùng một trạng thái thị trường giả định**, mô phỏng:

\[
p^{(s)}\sim Beta(8,92),\qquad s=1,\ldots,S.
\]

\[
C_A^{(s)}\mid p^{(s)}
\sim Binomial(400,p^{(s)}).
\]

\[
C_{extra}^{(s)}\mid p^{(s)}
\sim Binomial(400,p^{(s)}),
\]

và hai counts độc lập **có điều kiện trên cùng p**. Vì vậy:

\[
\boxed{C_B^{(s)}=C_A^{(s)}+C_{extra}^{(s)}.}
\]

Net contribution theo **triệu đồng**:

\[
\boxed{
U_0^{(s)}=0
}
\]

\[
\boxed{
U_A^{(s)}=0,1C_A^{(s)}-2,8
}
\]

\[
\boxed{
U_B^{(s)}=0,1C_B^{(s)}-5,9.
}
\]

Chênh B so A:

\[
\boxed{\Delta_{B-A}^{(s)}
=0,1C_{extra}^{(s)}-3,1.}
\]

### 3.1. Vì sao mô phỏng có chung \(p\)?

Nếu cùng một thị trường có tuần chuyển đổi kém, A và B đều có thể kém. Nếu cùng thị trường thuận lợi, cả hai cùng hưởng lợi. Tạo hai \(p_A\) và \(p_B\) **độc lập** trong khi giả thiết business là cùng điều kiện sẽ làm sai phân phối chênh \(U_B-U_A\).

Dùng cùng \(p^{(s)}\) phản ánh **bất định chung**; giữ cùng \(C_A^{(s)}\) trong B phản ánh **cùng 400 cơ hội đầu**. Đây là một cách thiết kế **paired scenarios / common random numbers**.

**Không phải mọi quyết định đều nested:** nếu hai chiến dịch tiếp cận tập khách khác nhau, xây mô hình phụ thuộc tương ứng. Không tái sử dụng một conversion outcome cho hai leads khác nhau nếu không có cơ sở.

### 3.2. Luồng logic một lượt mô phỏng

~~~mermaid
flowchart TD
    A["Scenario s: lấy p ~ Beta(8,92)"] --> B["Lấy C_A ~ Binomial(400,p)"]
    A --> C["Lấy C_extra ~ Binomial(400,p)"]
    B --> D["U_A = 0,1 C_A - 2,8"]
    B --> E["C_B = C_A + C_extra"]
    C --> E
    E --> F["U_B = 0,1 C_B - 5,9"]
    D --> G["Delta = U_B - U_A"]
    F --> G
    G --> H["Lưu scalar results, KHÔNG quyết định trong từng draw"]
    H --> I["Lặp S lần → phân phối kết quả"]
    I --> J["Decision metrics và stress tests"]
~~~

**Quy tắc thiết kế:** mỗi draw đại diện **một thế giới có thể xảy ra**, ta so kết quả cả A/B trong thế giới đó. Quyết định ở đầu kỳ phải là **một phương án cho cả phân phối**, không phải chọn B trong draws tốt rồi chọn A trong draws xấu nếu người ra quyết định chưa biết trước những draws đó.

## 4. Một bảng tính deterministic chưa đủ

Nếu chỉ thay \(p=E[p]=0,08\) vào từng công thức:

\[
E[C_A]=400(0,08)=\boxed{32}.
\]

\[
E[C_B]=800(0,08)=\boxed{64}.
\]

\[
E[U_A]=0,1(32)-2,8=\boxed{0,4\text{ triệu}}.
\]

\[
E[U_B]=0,1(64)-5,9=\boxed{0,5\text{ triệu}}.
\]

\[
E[\Delta_{B-A}]=0,5-0,4=\boxed{0,1\text{ triệu}}.
\]

Theo **expected net contribution**:

\[
\boxed{B>A>0}.
\]

Nhưng phép tính này **không** trả lời:

- B có xác suất lỗ bao nhiêu?
- Biến động xấu nhất trong 10% trường hợp là gì?
- Nếu vốn chịu lỗ tối đa thấp thì nên chọn A hay B?
- Giả định về nhóm leads bổ sung cần sai lệch bao nhiêu để B không đáng mở rộng?
- Một pilot đo conversion có đáng tốn chi phí không?

Monte Carlo cần mô tả **phân phối**, không chỉ dùng random để lặp lại một expected-value calculation.

## 5. Công thức Beta–Binomial để kiểm tra mô phỏng

Đối với mô hình phân cấp:

\[
p\sim Beta(\alpha,\beta),\qquad
C\mid p\sim Binomial(n,p),
\]

thì phân phối biên:

\[
\boxed{
C\sim BetaBinomial(n,\alpha,\beta).
}
\]

Probability mass:

\[
P(C=k)
=\binom nk\frac{B(k+\alpha,n-k+\beta)}{B(\alpha,\beta)},
\quad k=0,\ldots,n.
\]

Trong đó \(B(a,b)\) là hàm beta. Chỉ cần hiểu đây là **Binomial trung bình qua nhiều giá trị p có thể xảy ra**, thay vì cố định p ở mean.

### 5.1. Mean và variance

\[
E[C]=n\frac{\alpha}{\alpha+\beta}.
\]

\[
\boxed{
Var(C)=\frac{n\alpha\beta(\alpha+\beta+n)}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
}
\]

Cho A (n=400):

\[
E[C_A]=32,\quad
Var(C_A)\approx\boxed{145,7426},
\]

\[
SD(C_A)\approx\boxed{12,0724\text{ chuyển đổi}}.
\]

Cho B (n=800):

\[
E[C_B]=64,\quad
Var(C_B)\approx\boxed{524,6733},
\]

\[
SD(C_B)\approx\boxed{22,9057\text{ chuyển đổi}}.
\]

Vì 1 chuyển đổi đóng góp **0,1 triệu**, SD của net contribution là khoảng **1,2072 triệu** cho A và **2,2906 triệu** cho B.

### 5.2. Luật tổng variance giúp giải thích nguồn bất định

\[
\boxed{
Var(C)=E[Var(C\mid p)]+Var(E[C\mid p]).
}
\]

Thành phần thứ nhất là randomness của conversion counts khi đã biết p. Thành phần thứ hai là uncertainty về p giữa các thế giới.

Với n=400:

\[
E[Var(C\mid p)]=400E[p(1-p)]\approx\boxed{29,1485}.
\]

\[
Var(E[C\mid p])=400^2 Var(p)\approx\boxed{116,5941}.
\]

Tổng \(\approx145,7426\). Nếu giả vờ \(p=0,08\) chắc chắn, Binomial variance chỉ:

\[
400(0,08)(0,92)=\boxed{29,44}.
\]

**Đóng băng p ở mean để tiết kiệm mô phỏng làm đánh giá thấp bất định rất nhiều** trong ví dụ này.

### 5.3. Kiểm pmf không cần mô phỏng ngẫu nhiên

Có thể tính xác suất chính xác bằng recurrence Beta–Binomial:

\[
P(C=0)=\prod_{j=0}^{n-1}
\frac{\beta+j}{\alpha+\beta+j}.
\]

\[
\boxed{
\frac{P(C=k+1)}{P(C=k)}
=\frac{n-k}{k+1}\,
\frac{\alpha+k}{\beta+n-k-1}.
}
\]

Điều kiện: \(k=0,\ldots,n-1\); \(\alpha,\beta>0\). Khi n rất lớn hoặc parameters cực đoan nên tính theo **log-gamma/log-pmf** hay thư viện thống kê ổn định để tránh underflow; recurrence ở đây phù hợp toy n=400/800.

**Một Monte Carlo đáng tin phải có những kiểm tay như vậy** nếu bài toán cho phép. Không chỉ chọn seed khiến kết quả trông phù hợp kỳ vọng.

## 6. Lỗ, hòa vốn, chênh giữa phương án: kiểm tay

### 6.1. Điều kiện lỗ của A

\[
U_A=0,1C_A-2,8.
\]

Do \(C_A\) nguyên:

- **Lỗ** khi \(C_A\le27\).
- **Hòa vốn** khi \(C_A=28\).
- **Lãi dương** khi \(C_A\ge29\).

Theo Beta–Binomial(400,8,92):

\[
\boxed{P(U_A<0)\approx38,97\%.}
\]

### 6.2. Điều kiện lỗ của B

\[
U_B=0,1C_B-5,9.
\]

- **Lỗ** khi \(C_B\le58\).
- **Hòa vốn** khi \(C_B=59\).
- **Lãi dương** khi \(C_B\ge60\).

Theo Beta–Binomial(800,8,92):

\[
\boxed{P(U_B<0)\approx44,43\%.}
\]

**B có kỳ vọng cao hơn nhưng xác suất lỗ lớn hơn** trong ví dụ. Đây không phải mâu thuẫn: B mở rộng quy mô, nắm nhiều opportunity hơn và chịu mức chi phí cố định cao hơn.

### 6.3. B thắng hay thua A trong cùng scenario

\[
\Delta=0,1C_{extra}-3,1.
\]

- B **thua A** khi \(C_{extra}\le30\).
- B **bằng A** khi \(C_{extra}=31\).
- B **hơn A** khi \(C_{extra}\ge32\).

Khi \(C_{extra}\sim BetaBinomial(400,8,92)\):

| Biến cố | Xác suất mô hình |
| --- | ---: |
| **B thua A** | **≈49,19%** |
| **B bằng A** | **≈3,33%** |
| **B hơn A** | **≈47,48%** |

Trong khi:

\[
E[\Delta]=\boxed{+0,1\text{ triệu}}.
\]

Có thể kỳ vọng chênh **dương** nhưng xác suất thắng **không quá 50%**, bởi phần thắng ở những scenarios tốt có thể lớn hơn phần lỗ ở các scenarios xấu. **Kỳ vọng và xác suất thắng không cùng metric.**

### 6.4. Nếu không làm gì?

Phương án 0 cho \(U_0=0\) trong **phạm vi lợi ích tăng thêm**. Nó có xác suất lỗ bằng 0, nhưng cũng **không tạo expected incremental contribution**.

Nếu chỉ muốn tối thiểu hóa xác suất lỗ, phương án 0 luôn thắng A và B trong model này; vì thế ra quyết định cần một **hàm mục tiêu và các ràng buộc cùng lúc**.

## 7. Quantiles, P10/P90 và conditional lower-tail mean

Với phân phối net \(U\):

- **P10**: giá trị mà khoảng 10% tình huống nằm ở hoặc dưới.
- **P50**: median, không nhất thiết bằng expected value.
- **P90**: khoảng 90% tình huống nằm ở hoặc dưới.
- **P(net<0)**: xác suất thua lỗ theo model.
- **Lower-tail expected net, bottom 10%**: trung bình net trong **10% tình huống kém nhất**, tính fractional weight ở ngưỡng nếu phân phối rời rạc.

Dùng Beta–Binomial pmf kiểm toán:

| Metric | **A** | **B** |
| --- | ---: | ---: |
| Expected net | **+0,40 triệu** | **+0,50 triệu** |
| Median/P50 | **+0,30 triệu** | **+0,30 triệu** |
| P10 | **−1,00 triệu** | **−2,20 triệu** |
| P90 | **+2,00 triệu** | **+3,60 triệu** |
| \(P(U<0)\) | **38,97%** | **44,43%** |
| Mean net of worst 10% (lower-tail mean) | **≈−1,416 triệu** | **≈−2,948 triệu** |

B có upper tail tốt hơn, lower tail xấu hơn. **Không dịch P10 thành “chắc chắn lỗ ít nhất 1 triệu”**; P10 là quantile của mô hình điều kiện trên giả định.

### 7.1. VaR và CVaR: phải nói rõ dấu

Trong quản trị rủi ro, có thể đặt **loss** \(L=-U\).

- \(VaR_{90\%,loss}\) tương ứng âm P10 của net theo một quy ước quantile.
- \(CVaR_{90\%,loss}\) là average loss trong upper 10% xấu nhất, với quy ước rời rạc rõ.

Ở đây để tránh tranh luận về tên gọi quantile trong discrete distributions, báo rõ **“mean net của 10% scenarios kém nhất”**, **“P10 của net”** và **“P(loss)”**. Không gắn “CVaR” mà không cho người đọc biết biến đang đo là **lợi nhuận hay lỗ**.

### 7.2. Không gộp giá trị cuối kỳ với cash-flow interim

Một chiến dịch có expected net cuối kỳ dương vẫn có thể thiếu tiền mặt đầu kỳ. Mô hình chỉ có **net contribution sau kỳ**, chưa mô hình dòng tiền theo tuần, nhu cầu vốn, khoản thanh toán, hoàn tiền hay thời hạn khóa vốn. Nếu quyết định phụ thuộc liquidity, phải mở rộng model có cash-flow timing và xác suất vượt hạn mức.

## 8. Hàm mục tiêu và ràng buộc đổi quyết định

### 8.1. Quy tắc risk-neutral (kỳ vọng lớn nhất)

\[
a^*=\arg\max_{a\in\{0,A,B\}} E[U_a].
\]

Vì \(E[U_B]=0,5>E[U_A]=0,4>0\):

\[
\boxed{\text{Risk-neutral chọn B.}}
\]

Kết luận **có điều kiện trên model, input assumptions, phạm vi chi phí và không có constraints khác**.

### 8.2. Chance constraint: xác suất lỗ tối đa 40%

Giả sử Finance **đặt trước** rule minh họa:

\[
\boxed{P(U_a<0)\le 0,40.}
\]

- Phương án 0: 0% → đạt.
- Phương án A: 38,97% → đạt.
- Phương án B: 44,43% → **không đạt**.

Trong các phương án đạt constraint, A có expected net cao nhất:

\[
\boxed{\text{Chance-constrained chọn A.}}
\]

Một threshold 40% ở đây là **giả định giảng dạy**, không phải appetite rủi ro của tổ chức thật. Nếu threshold thấp hơn 38,97%, cả A/B đều bị loại, còn phương án 0; nếu threshold ≥44,43%, B đủ điều kiện và thắng kỳ vọng.

### 8.3. Loss asymmetry và quyết định robust

Nếu một đồng lỗ tác động nặng hơn một đồng lãi (ví dụ rủi ro thanh khoản), có thể sử dụng **expected utility** phi tuyến, penalty cho downside hoặc bottom-tail risk. Nhưng:

- Phải chọn utility/risk limit **trước** khi nhìn results.
- Các weights chi phí cần Finance/Operations chấp thuận.
- Đừng đổi tiêu chí tùy phương án đang thắng.
- Tránh tối ưu một proxy dễ đo khi business objective thật là SLA, profit after all costs hoặc incremental impact.

### 8.4. So sánh cần cùng horizon và cost scope

Không được so “net A sau 30 ngày” với “lợi nhuận B sau 12 tháng” hoặc margin B trước hoàn tiền với A sau hoàn tiền. Đơn vị, horizon, attribution, incrementality, cost basis và currency phải cùng contract.


## 9. Monte Carlo algorithm: xác định đầu ra và số lượt mô phỏng

Một lần chạy gồm các bước:

1. **Khóa** mô hình, giả định, actions, objective, risk metrics và seed.
2. Chọn số draws \(S\), ví dụ **200.000**.
3. Mỗi draw lấy một giá trị \(p\) từ Beta(8,92).
4. Lấy \(C_A\) và \(C_{extra}\) có điều kiện cùng \(p\).
5. Tính \(C_B=C_A+C_{extra}\).
6. Tính \(U_A,U_B,U_0,\Delta\).
7. Lưu **scalar outcomes** và metadata cần thiết để truy vết; không thay rule sau khi nhìn results.
8. Từ tất cả draws, tính mean, quantiles, risk probabilities, paired differences.
9. Đối chiếu với analytic Beta–Binomial và MC standard error.
10. Chạy stress scenarios/model alternatives; ghi rõ khi nào không đủ điều kiện dùng kết quả.

**Số lượt mô phỏng không tương đương số khách/đơn hàng.** \(S=200.000\) là 200.000 thế giới giả lập, không phải 200.000 khách đã quan sát.

### 9.1. Seed và reproducibility

Dùng một seed giúp tái lập **trên cùng thuật toán/phiên bản môi trường**. Nó không làm mô phỏng chính xác về mặt kinh doanh, cũng không được chọn seed dựa trên outcome ưa thích.

Ghi:

- Dataset snapshot/metric contract version.
- Distribution assumptions, parameters và nguồn hiệu chỉnh.
- Code/model version, RNG implementation/seed.
- Number of draws, sampling design.
- Unit/currency/time horizon.
- Decisions, thresholds và báo cáo test/calibration.
- Date/time khi các thông tin này **đã sẵn có**.

### 9.2. Không chọn phương án riêng ở mỗi draw

Một lỗi thường gặp là với mỗi scenario \(s\), chọn \(\max(U_A^{(s)},U_B^{(s)},0)\) rồi lấy trung bình và gọi đó là “expected value của chiến lược tốt nhất”.

Nhưng người ra quyết định **không biết scenario tương lai** khi phải chọn chiến dịch. Vì vậy:

\[
\boxed{
\max_a E[U_a]
\le E[\max_a U_a]
}
\]

Bên phải là **clairvoyant outcome payoff** (biết trước các conversion outcomes), không phải expected profit của một phương án khả thi hôm nay. Đối với EVPI về **tham số \(p\)** sẽ có công thức khác ở mục 16: người quyết định biết p nhưng vẫn **không biết kết quả từng Bernoulli**.

## 10. Python/NumPy: mô phỏng đầy đủ, cùng p và paired actions

Các khối Python chạy tuần tự trong notebook Python 3, yêu cầu **NumPy và pandas**; Matplotlib chỉ cần khi vẽ. Tất cả inputs giả lập và không đọc bảng bên ngoài.

### 10.1. Khóa constants, random generator và số draws

~~~python
import numpy as np
import pandas as pd

SEED = 20261215
S = 200_000
ALPHA = 8.0
BETA = 92.0
N_A = 400
N_EXTRA = 400

MARGIN_M = 0.1       # million VND per conversion
COST_A_M = 2.8       # million VND
COST_B_M = 5.9       # million VND

rng = np.random.default_rng(SEED)

assert S>1000
assert N_A>0 and N_EXTRA>0
assert 0<COST_A_M<COST_B_M
assert ALPHA>0 and BETA>0
assert np.isclose(ALPHA/(ALPHA+BETA),0.08)
assert np.isclose(COST_B_M-COST_A_M,3.1)
~~~

Mọi tiền tệ trong code **triệu VND**, không phải VND nguyên. Nếu business dùng VNĐ đơn vị đồng, cần nhân \(10^6\) **đúng một lần**; không nhân margin rồi lại chia costs sai.

### 10.2. Lấy tham số chung và số chuyển đổi có điều kiện

~~~python
p_draw = rng.beta(ALPHA,BETA,size=S)

c_a = rng.binomial(N_A,p_draw)
c_extra = rng.binomial(N_EXTRA,p_draw)
c_b = c_a + c_extra

assert len(p_draw)==S
assert len(c_a)==S
assert len(c_b)==S
assert np.all((p_draw>0)&(p_draw<1))
assert np.all((c_a>=0)&(c_a<=N_A))
assert np.all((c_extra>=0)&(c_extra<=N_EXTRA))
assert np.all(c_b==c_a+c_extra)
assert np.all(c_b>=c_a)
assert np.all(c_b<=N_A+N_EXTRA)

u_0 = np.zeros(S,dtype=float)
u_a = MARGIN_M*c_a-COST_A_M
u_b = MARGIN_M*c_b-COST_B_M
delta = u_b-u_a

# Pairing identity: B differs only by the extra 400.
assert np.allclose(
    delta,MARGIN_M*c_extra-(COST_B_M-COST_A_M)
)
assert np.all(np.isfinite(u_a))
assert np.all(np.isfinite(u_b))

print("Generated paired synthetic scenarios:",S)
~~~

**Không** gọi thêm `rng.beta` riêng cho B ở bước này. Làm vậy biến so sánh thành hai thị trường độc lập, mâu thuẫn thiết kế “cùng p” của case. Nếu real A/B decisions dùng các thị trường khác nhau, phải mô hình lại joint distribution rõ ràng.

### 10.3. Tổng hợp kết quả

~~~python
def summarize_net(x):
    x = np.asarray(x,dtype=float)
    if x.ndim!=1 or len(x)==0:
        raise ValueError("Expected nonempty 1D outcomes")
    if not np.all(np.isfinite(x)):
        raise ValueError("Non-finite outcomes")

    return {
        "n_draws":len(x),
        "mean_m":float(x.mean()),
        "sd_m":float(x.std(ddof=1)),
        "p10_m":float(np.quantile(x,0.10)),
        "median_m":float(np.quantile(x,0.50)),
        "p90_m":float(np.quantile(x,0.90)),
        "p_loss":float(np.mean(x<0)),
        "p_nonpositive":float(np.mean(x<=0)),
        "mcse_mean_m":float(x.std(ddof=1)/np.sqrt(len(x)))
    }

simulation_report=pd.DataFrame({
    "none":summarize_net(u_0),
    "A":summarize_net(u_a),
    "B":summarize_net(u_b),
}).T

# Expectation checks with generous MC tolerance:
assert abs(simulation_report.loc["A","mean_m"]-0.4)<0.04
assert abs(simulation_report.loc["B","mean_m"]-0.5)<0.05
assert abs(np.mean(delta)-0.1)<0.04

# These are simulated estimates, not exact identities.
assert abs(simulation_report.loc["A","p_loss"]-0.38973)<0.01
assert abs(simulation_report.loc["B","p_loss"]-0.44430)<0.01

print(simulation_report.round(5))
~~~

Nếu kết quả vượt tolerance, **không tăng số draws vô hạn để che lỗi**: trước tiên kiểm code, units, distribution parameters, comparator và bug. Tolerance ví dụ chỉ là smoke check của một toy case với \(S=200.000\).

## 11. Python: giải tích Beta–Binomial làm đối chứng

Với \(\alpha=8,\beta=92,n=400\) hoặc 800, có thể tính probability mass bằng recurrence ổn định trong khoảng toy.

### 11.1. Tính PMF rời rạc

~~~python
def beta_binomial_pmf(n,alpha,beta):
    if not (
        isinstance(n,(int,np.integer))
        and n>=0
        and alpha>0
        and beta>0
    ):
        raise ValueError("Invalid beta-binomial parameters")

    probs=np.empty(n+1,dtype=float)

    p0=1.0
    for j in range(n):
        p0 *= (beta+j)/(alpha+beta+j)

    probs[0]=p0

    for k in range(n):
        ratio=(
            (n-k)/(k+1)
            *(alpha+k)/(beta+n-k-1)
        )
        probs[k+1]=probs[k]*ratio

    if not np.isclose(probs.sum(),1.0,atol=1e-9):
        raise ValueError("PMF did not normalize")
    return probs

pmf_a=beta_binomial_pmf(400,8,92)
pmf_b=beta_binomial_pmf(800,8,92)

assert len(pmf_a)==401
assert len(pmf_b)==801
assert np.isclose(pmf_a.sum(),1)
assert np.isclose(pmf_b.sum(),1)

k_a=np.arange(401)
k_b=np.arange(801)

mean_counts_a=float(np.sum(k_a*pmf_a))
mean_counts_b=float(np.sum(k_b*pmf_b))

assert np.isclose(mean_counts_a,32,atol=1e-8)
assert np.isclose(mean_counts_b,64,atol=1e-8)
~~~

**Lưu ý số học:** khi \(n\) quá lớn hoặc \(\alpha,\beta\) cực đoan, cách tính tuần tự từ \(p_0\) có thể underflow. Khi đó dùng một thư viện chuyên môn với log PMF/log-gamma hoặc thuật toán ổn định hơn, kiểm tổng xác suất và tail behavior.

### 11.2. Kiểm đúng xác suất lỗ và dấu của delta

~~~python
analytic_loss_a=float(pmf_a[:28].sum()) # C_A <= 27
analytic_loss_b=float(pmf_b[:59].sum()) # C_B <= 58

analytic_delta_less=float(pmf_a[:31].sum())    # extra <=30
analytic_delta_equal=float(pmf_a[31])         # extra ==31
analytic_delta_more=float(pmf_a[32:].sum())   # extra >=32

assert np.isclose(analytic_loss_a,0.3897266423463,atol=1e-10)
assert np.isclose(analytic_loss_b,0.4442958615146,atol=1e-10)
assert np.isclose(analytic_delta_less,0.4919067554162,atol=1e-10)
assert np.isclose(analytic_delta_equal,0.0332653595349,atol=1e-10)
assert np.isclose(analytic_delta_more,0.4748278850490,atol=1e-10)

assert np.isclose(
    analytic_delta_less+analytic_delta_equal+analytic_delta_more,
    1.0,atol=1e-10
)

assert abs(float(np.mean(u_a<0))-analytic_loss_a)<0.01
assert abs(float(np.mean(u_b<0))-analytic_loss_b)<0.01

print({
    "P_loss_A_exact":analytic_loss_a,
    "P_loss_B_exact":analytic_loss_b,
    "P_B_worse_than_A":analytic_delta_less,
    "P_B_equal_A":analytic_delta_equal,
    "P_B_better_than_A":analytic_delta_more,
})
~~~

Trong tính toán chênh B−A, phân phối của \(C_{extra}\) có n=400 cùng Beta prior, nên tái sử dụng `pmf_a` là **đúng theo thiết kế nested**. Không được lầm rằng phân phối của \(U_B-U_A\) là hiệu giữa **hai biến độc lập** \(U_B\) và \(U_A\).

### 11.3. Kiểm variance bằng tổng variance

~~~python
def beta_binomial_variance(n,alpha,beta):
    s=alpha+beta
    return n*alpha*beta*(s+n)/(s*s*(s+1))

p_mean=ALPHA/(ALPHA+BETA)
p_var=(
    ALPHA*BETA/
    ((ALPHA+BETA)**2*(ALPHA+BETA+1))
)

expected_p_one_minus_p=(
    ALPHA*BETA/
    ((ALPHA+BETA)*(ALPHA+BETA+1))
)

var_a=beta_binomial_variance(400,ALPHA,BETA)
var_b=beta_binomial_variance(800,ALPHA,BETA)

aleatory_a=400*expected_p_one_minus_p
epistemic_a=400**2*p_var

assert np.isclose(var_a,145.7425742574,atol=1e-8)
assert np.isclose(var_b,524.6732673267,atol=1e-8)
assert np.isclose(aleatory_a+epistemic_a,var_a)
assert np.isclose(
    float(np.var(c_a,ddof=1)),
    var_a,rtol=0.05
)
assert np.isclose(
    float(np.var(c_b,ddof=1)),
    var_b,rtol=0.05
)

print({
    "Var_conversions_A":var_a,
    "aleatory_A":aleatory_a,
    "epistemic_A":epistemic_a,
    "Var_conversions_B":var_b
})
~~~

Với A, term epistemic chiếm phần lớn variance của số chuyển đổi trong mô hình. Nếu chỉ mô phỏng \(Binomial(400,0,08)\) mà không rút p, kết quả có thể có expected count đúng nhưng **đuôi quá hẹp**.

### 11.4. Quantiles chính xác và lower-tail mean

~~~python
def discrete_count_quantile(pmf,q):
    if not 0<=q<=1:
        raise ValueError("q must be in [0,1]")
    return int(np.searchsorted(
        np.cumsum(pmf),q,side="left"
    ))

def bottom_tail_net(pmf,cost_m,tail=0.1,unit_margin_m=0.1):
    if not 0<tail<=1:
        raise ValueError("tail must be in (0,1]")
    remaining=float(tail)
    weighted=0.0
    for count,prob in enumerate(pmf):
        weight=min(float(prob),remaining)
        weighted+=weight*(unit_margin_m*count-cost_m)
        remaining-=weight
        if remaining<=1e-12:
            break
    return weighted/tail

q_a={
    q:discrete_count_quantile(pmf_a,q)
    for q in [.1,.5,.9]
}
q_b={
    q:discrete_count_quantile(pmf_b,q)
    for q in [.1,.5,.9]
}

assert q_a=={.1:18,.5:31,.9:48}
assert q_b=={.1:37,.5:62,.9:95}

quantile_net_a={q:.1*k-2.8 for q,k in q_a.items()}
quantile_net_b={q:.1*k-5.9 for q,k in q_b.items()}

tail_a=bottom_tail_net(pmf_a,2.8)
tail_b=bottom_tail_net(pmf_b,5.9)

assert np.isclose(tail_a,-1.4160080677625,atol=1e-8)
assert np.isclose(tail_b,-2.9480561711407,atol=1e-8)

print("A net quantiles:",quantile_net_a)
print("B net quantiles:",quantile_net_b)
print("Bottom 10% expected net:",tail_a,tail_b)
~~~

**Định nghĩa cụ thể:** nếu xác suất tại đúng P10 quantile vượt phần còn thiếu để đạt 10%, hàm lấy **fractional mass**. Điều này đặc biệt quan trọng vì conversion counts nguyên và net outcome có các bước nhảy 0,1 triệu.

## 12. Monte Carlo standard error: độ rung phép tính, không phải uncertainty dự báo

### 12.1. Mean metric MCSE

Với \(S\) draws độc lập theo scenarios và outcomes \(U^{(1)},\ldots,U^{(S)}\):

\[
\widehat{E[U]}=\frac1S\sum_{s=1}^S U^{(s)}.
\]

\[
\boxed{
MCSE(\widehat{E[U]})
\approx\frac{\operatorname{SD}_{simulation}(U)}{\sqrt S}.
}
\]

Dùng \(S=200.000\) và SD lý thuyết B ≈2,2906 triệu:

\[
MCSE_B\approx2,2906/\sqrt{200000}
\approx\boxed{0,00512\text{ triệu}}.
\]

Khoảng **±1,96×MCSE** xung quanh estimated expected net mô tả **sai số Monte Carlo của trung bình** trong những assumptions đã chốt. Nó **không phải** 95% prediction interval cho lợi nhuận thực tế.

### 12.2. Xác suất lỗ MCSE

Vì mỗi draw tạo indicator \(I_s=\mathbf 1(U_s<0)\):

\[
\hat q=\frac1S\sum I_s,\qquad
MCSE(\hat q)\approx\sqrt{\frac{\hat q(1-\hat q)}{S}}.
\]

Với B \(q\approx0,4443,S=200.000\):

\[
MCSE(\hat q)\approx\boxed{0,00111}
\]

tức khoảng **0,111 điểm phần trăm**, nhỏ hơn rất nhiều rủi ro lỗ **44,43%**. Tăng draws chỉ thu nhỏ lỗi ước lượng \(q\), **không** làm \(q\) tiến về 0.

### 12.3. Code tính MCSE và so với exact

~~~python
def mcse_probability(indicators):
    z=np.asarray(indicators,dtype=bool)
    q=float(np.mean(z))
    return np.sqrt(q*(1-q)/len(z))

p_loss_a_mc=float(np.mean(u_a<0))
p_loss_b_mc=float(np.mean(u_b<0))

result_mc_error={
    "mcse_mean_A_m":float(u_a.std(ddof=1)/np.sqrt(S)),
    "mcse_mean_B_m":float(u_b.std(ddof=1)/np.sqrt(S)),
    "mcse_p_loss_A":float(mcse_probability(u_a<0)),
    "mcse_p_loss_B":float(mcse_probability(u_b<0)),
}

assert result_mc_error["mcse_mean_B_m"]<0.01
assert result_mc_error["mcse_p_loss_B"]<0.002
assert abs(p_loss_a_mc-analytic_loss_a)<0.01
assert abs(p_loss_b_mc-analytic_loss_b)<0.01

print(result_mc_error)
~~~

### 12.4. Cần bao nhiêu draws?

Với xác suất \(q\approx0,44\), muốn **MCSE khoảng 0,001** (0,1 điểm phần trăm):

\[
S\approx\frac{q(1-q)}{0,001^2}
\approx\boxed{246400}.
\]

Đó là số draws để đạt **simulation numerical precision**, không phải số khách hay cỡ mẫu thống kê cần quan sát. Nếu đòi 0,01 điểm phần trăm, số draws tăng khoảng **100 lần** vì tốc độ \(1/\sqrt S\).

### 12.5. Convergence check đơn giản

~~~python
checkpoints=[5_000,20_000,50_000,100_000,200_000]

convergence=pd.DataFrame([
    {
        "draws":n,
        "mean_B_m":float(np.mean(u_b[:n])),
        "p_loss_B":float(np.mean(u_b[:n]<0)),
        "mcse_mean_B_m":float(
            np.std(u_b[:n],ddof=1)/np.sqrt(n)
        ),
    }
    for n in checkpoints
])

assert len(convergence)==5
assert convergence["draws"].is_monotonic_increasing
assert convergence.iloc[-1]["draws"]==S

print(convergence.round(5))
~~~

Đường ước lượng không nhất thiết **đi một chiều** tới giá trị giải tích. MC convergence kiểm tính ổn định tương đối, và các kiểm đúng analytic ở mục 11 là bảo đảm số học mạnh hơn cho ví dụ này.

## 13. Paired simulation: common random numbers và so sánh phương án

### 13.1. Vì sao không tính B−A từ hai mẫu độc lập?

Nếu lấy riêng \(p_A^{(s)}\) và \(p_B^{(s)}\), hoặc shuffle draws giữa A/B, nó tạo ra chênh giữa **hai trạng thái thị trường khác nhau**. Điều này có thể tăng noise hoặc thay đổi target distribution khi hành động thực tế thay thế nhau trong cùng môi trường.

Thiết kế nested ở mục 3 cho:

\[
U_B^{(s)}-U_A^{(s)}
=0,1C_{extra}^{(s)}-3,1.
\]

Nhờ vậy variance chênh thấp hơn variance nếu lấy hai net profit độc lập với shared uncertainty đã bị làm mất.

### 13.2. Kiểm chênh paired

~~~python
assert np.allclose(
    delta,0.1*c_extra-3.1
)

pair_report={
    "mean_gain_B_over_A_m":float(np.mean(delta)),
    "p_B_better":float(np.mean(c_extra>=32)),
    "p_B_equal":float(np.mean(c_extra==31)),
    "p_B_worse":float(np.mean(c_extra<=30)),
    "mcse_mean_gain_m":float(
        np.std(delta,ddof=1)/np.sqrt(S)
    ),
}

assert abs(pair_report["mean_gain_B_over_A_m"]-.1)<.04
assert abs(pair_report["p_B_better"]-.4748278850)<.01
assert abs(pair_report["p_B_worse"]-.4919067554)<.01

print(pair_report)
~~~

Chú ý: `delta==0`, `delta>0` và `delta<0` trên số thực có thể phân loại sai những trường hợp đáng lẽ hòa do sai số dấu chấm động. Bởi vậy code ở trên **phân loại bằng số chuyển đổi nguyên \(C_{extra}\)**, không dùng dấu của `delta` cho các xác suất. Khối dưới đây kiểm lại ba nhóm biến cố một cách tường minh:

~~~python
pair_report_integer={
    "p_B_worse":float(np.mean(c_extra<=30)),
    "p_B_equal":float(np.mean(c_extra==31)),
    "p_B_better":float(np.mean(c_extra>=32)),
}

assert np.isclose(
    sum(pair_report_integer.values()),1.0
)
assert abs(pair_report_integer["p_B_worse"]-.4919067554)<.01
assert abs(pair_report_integer["p_B_equal"]-.0332653595)<.01
assert abs(pair_report_integer["p_B_better"]-.4748278850)<.01

print(pair_report_integer)
~~~

### 13.3. Sensitivity đối với p, chi phí và biên lợi nhuận

Expected net theo một \(p\) cố định:

\[
E[U_A\mid p]=40p-2,8
\]

\[
E[U_B\mid p]=80p-5,9
\]

\[
E[\Delta\mid p]=40p-3,1.
\]

Một thay đổi **1 điểm phần trăm (0,01)** của p tác động expected net:

- A: \(40(0,01)=\boxed{0,4\text{ triệu}}\).
- B: \(80(0,01)=\boxed{0,8\text{ triệu}}\).
- Chênh B−A: \(40(0,01)=\boxed{0,4\text{ triệu}}\).

Phương án B nhạy hơn với \(p\) vì quy mô lớn hơn. Nhưng đây là **derivative của model**, không chứng minh chiến dịch làm p tăng khi tăng spend.

### 13.4. Code sensitivity table từ các giá trị p giả định

~~~python
p_scenarios=np.array([.05,.06,.07,.08,.09,.10,.12])

sensitivity=pd.DataFrame({
    "p":p_scenarios,
    "E_A_m":40*p_scenarios-2.8,
    "E_B_m":80*p_scenarios-5.9,
})
sensitivity["E_none_m"]=0.0

sensitivity["best_expected"]=(
    sensitivity[["E_none_m","E_A_m","E_B_m"]]
    .idxmax(axis=1)
)

assert sensitivity.loc[
    np.isclose(sensitivity["p"],.08),
    "best_expected"
].iloc[0]=="E_B_m"

assert sensitivity.loc[
    np.isclose(sensitivity["p"],.05),
    "best_expected"
].iloc[0]=="E_none_m"

print(sensitivity.round(3))
~~~

**Nếu biết p** (khác với chỉ có prior Beta), expected-value breakpoints là:

- Không triển khai khi \(p<0,07\).
- A có expected net lớn nhất khi \(0,07<p<0,0775\).
- B có expected net lớn nhất khi \(p>0,0775\).

Tại \(p=0,07\), A hòa vốn kỳ vọng với phương án 0; tại \(p=0,0775\), A/B hòa nhau kỳ vọng. Kết luận vẫn dựa trên incremental margin model và **không xét tail-risk constraint**.

## 14. Visualization: thể hiện bất định mà không “bán chắc chắn”

Một dashboard cần ít nhất:

1. **Phân phối kết quả của A và B** có đường 0 lợi ích, không chỉ thanh trung bình.
2. **P10/median/P90 và P(loss)**, với đơn vị triệu đồng.
3. **Paired delta B−A** để thấy uncertainty về khác biệt.
4. **Các giả định chính**, version và giới hạn model.
5. **Uncertainty tiers:** outcome variability, parameter uncertainty, MC error và structural/scenario risk.
6. **Horizon/phạm vi chi phí** nhất quán; không diễn giải P10 thành 90% chắc chắn vượt dự báo.
7. **Risk tolerance**: quyết định sẽ khác khi thay objective/constraint.

### 14.1. Biểu đồ phân phối net

~~~python
import matplotlib.pyplot as plt
import numpy as np

fig,ax=plt.subplots(figsize=(10,4.5))

# For readability, histogram focuses on a common region.
# Values outside the plot range still contribute to metrics.
bin_edges=np.linspace(-5.5,9.0,90)

ax.hist(u_a,bins=bin_edges,density=True,
        alpha=.55,label="A (400 leads)")
ax.hist(u_b,bins=bin_edges,density=True,
        alpha=.55,label="B (800 leads)")
ax.axvline(0,linestyle="--",label="Break-even")
ax.set(
    xlabel="Net contribution (triệu VND)",
    ylabel="Mật độ mô phỏng",
    title="Monte Carlo net contribution — synthetic assumptions"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Trên chart thực nên đánh dấu **truncated tails** nếu cố giới hạn x-axis. Histogram `density=True` trên phạm vi đã chọn không hiển thị tất cả mass; **không lấy chiều cao histogram truncated để suy P(loss)** — dùng các indicators trên toàn bộ draws.

### 14.2. Biểu đồ paired delta

~~~python
fig,ax=plt.subplots(figsize=(10,4.5))

ax.hist(delta,bins=75,density=True,alpha=.7)
ax.axvline(0,linestyle="--",label="B=A")
ax.axvline(np.mean(delta),linestyle=":",
           label="Mean delta")
ax.set(
    xlabel="U_B - U_A (triệu VND)",
    ylabel="Mật độ",
    title="Chênh lợi ích paired B so A"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Biểu đồ delta thường giúp người ra quyết định hơn việc chỉ đặt hai biểu đồ net cạnh nhau. **Nhưng phải dựng paired scenarios đúng**, nếu không delta plot dễ bị đọc sai.

### 14.3. Biểu đồ sensitivity/conditional EV

~~~python
p_grid=np.linspace(0,0.16,161)

fig,ax=plt.subplots(figsize=(10,4.5))
ax.plot(p_grid,40*p_grid-2.8,label="E[A | p]")
ax.plot(p_grid,80*p_grid-5.9,label="E[B | p]")
ax.plot(p_grid,np.zeros_like(p_grid),label="Do nothing")
ax.axvline(.08,linestyle="--",label="E[p]=8%")
ax.axvline(.0775,linestyle=":",label="A=B at p=7.75%")
ax.set(
    xlabel="Giả định tỷ lệ chuyển đổi p",
    ylabel="Expected net contribution (triệu VND)",
    title="Sensitivity conditional on p, not posterior predictive"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Không gọi đường `E[U|p]` là “quantile” hoặc “confidence interval”. Đây là một **sensitivity curve giữ p cố định**, khác với predictive distribution đã tích phân trên Beta.

## 15. Stress scenarios và uncertainty model: điều gì đảo chiều lựa chọn?

Một Monte Carlo duy nhất có thể cho kết quả ổn định qua seed nhưng **nhạy với giả định**. Trước khi khuyến nghị, cần lập “assumption register” và stress tests.

### 15.1. Chi phí B tăng thêm 0,3 triệu

Nếu chi phí của B thay vì 5,9 thành **6,2 triệu** và mọi điều kiện khác giữ nguyên:

\[
E[U_B]=6,4-6,2=\boxed{0,2\text{ triệu}},
\]

thấp hơn \(E[U_A]=0,4\). Theo risk-neutral, phương án A thắng B. Điều này cho thấy gain B ban đầu chỉ 0,1 triệu nên **rất nhạy với chi phí**.

### 15.2. Nhóm 400 leads bổ sung kém phù hợp hơn

Stress scenario rõ ràng: 400 leads đầu B có \(p\) như A, 400 leads thêm có xác suất \(p_{extra}=0,7p\).

\[
E[C_A]=400(0,08)=32.
\]

\[
E[C_{extra}]=400(0,7)(0,08)=22,4.
\]

\[
E[U_B]=0,1(32+22,4)-5,9=\boxed{-0,46\text{ triệu}}.
\]

Trong khi \(E[U_A]=+0,4\). **Ranking đảo chiều**. Đây là **stress assumption**, không phải dữ liệu thực hoặc kết luận rằng khách mở rộng chắc chắn kém chất lượng.

### 15.3. Code stress scenario, không trộn vào baseline

~~~python
# Separate scenario. Do NOT overwrite the baseline draws.
extra_quality_factor=.7
rng_stress=np.random.default_rng(20261216)

p_stress=rng_stress.beta(ALPHA,BETA,size=S)
c_a_stress=rng_stress.binomial(N_A,p_stress)
c_extra_stress=rng_stress.binomial(
    N_EXTRA,p_stress*extra_quality_factor
)

u_a_stress=.1*c_a_stress-2.8
u_b_stress=.1*(c_a_stress+c_extra_stress)-5.9

assert abs(np.mean(u_a_stress)-.4)<.05
assert abs(np.mean(u_b_stress)-(-.46))<.06

print({
    "E_A_baseline_assumption":0.4,
    "E_B_baseline_assumption":0.5,
    "E_A_lower_quality_extra":float(u_a_stress.mean()),
    "E_B_lower_quality_extra":float(u_b_stress.mean())
})
~~~

Dùng seed riêng để mô phỏng stress là được, nhưng muốn **so cực kỳ chính xác** hai scenario assumptions, có thể dùng common random draws và **cùng underlying uniforms** để giảm MC variance của chênh scenarios. Không cần kỹ thuật đó để hiểu ví dụ.

### 15.4. Beta concentration: cùng mean, khác bất định

Hai phân phối có thể có cùng expected p=8%:

- \(Beta(4,46)\): concentration 50, nhiều dispersion hơn.
- \(Beta(8,92)\): concentration 100, case cơ sở.
- \(Beta(16,184)\): concentration 200, ít dispersion hơn.

Kỳ vọng A/B **không đổi** dưới model tuyến tính vì \(E[p]=0,08\), nhưng \(P(loss)\), P10 và tail-risk có thể thay đổi đáng kể.

~~~python
prior_scenarios=[
    ("more_uncertain",4,46),
    ("base",8,92),
    ("less_uncertain",16,184),
]

prior_report=[]
for name,a,b in prior_scenarios:
    pa=beta_binomial_pmf(400,a,b)
    pb=beta_binomial_pmf(800,a,b)

    prior_report.append({
        "scenario":name,
        "mean_p":a/(a+b),
        "sd_p":np.sqrt(
            a*b/((a+b)**2*(a+b+1))
        ),
        "P_loss_A":float(pa[:28].sum()),
        "P_loss_B":float(pb[:59].sum()),
    })

prior_report=pd.DataFrame(prior_report)

assert np.allclose(prior_report["mean_p"],.08)
assert prior_report["sd_p"].iloc[0] > prior_report["sd_p"].iloc[1]
assert prior_report["sd_p"].iloc[1] > prior_report["sd_p"].iloc[2]

print(prior_report.round(5))
~~~

**Điểm quan trọng:** nếu không có cơ sở dữ liệu hoặc chuyên gia đáng tin để chọn Beta parameters, output risk probabilities không nên được diễn giải như tần suất thực tế. Báo **range theo assumptions**, nơi ranking đổi chiều và nguồn cần xác minh.

### 15.5. Liên hệ giữa các rủi ro

Nếu unit margin, conversion rate và refunds chịu chung macro conditions, lấy chúng độc lập có thể **đánh giá thấp rủi ro đuôi**. Một mô hình nâng cao có thể sử dụng joint distribution, conditional scenarios hoặc hierarchical models, nhưng cần:

- Covariance/correlation assumptions từ dữ liệu hoặc lập luận được ghi.
- Không tự gán “correlation 0,8” vì muốn B rủi ro hơn.
- Kiểm ma trận correlation hợp lệ (positive semidefinite) khi dùng copulas.
- Lưu ý **correlation không mô tả đầy đủ tail dependence**.
- Phân biệt phụ thuộc giữa inputs với tác động nhân quả.
- Giữ uncertainty model có thể giải thích và backtest.

Trong case chính, **shared p** đã tạo dependence cần thiết giữa A và B. Đây là lý do so paired deltas thay vì hai independent simulations.


## 16. Giá trị của thông tin: EVPI và EVSI

Monte Carlo không chỉ trả lời “có bao nhiêu rủi ro?” mà còn có thể ước lượng “**có đáng thu thập thêm thông tin trước khi quyết định?**”

### 16.1. EVPI cho biết trần lợi ích của việc biết chính xác p

Định nghĩa **Expected Value of Perfect Information about p**: người quyết định biết \(p\) thật của kỳ trước khi chọn 0/A/B, nhưng **không được biết trước từng Bernoulli conversion**.

Khi đã biết p, lợi ích kỳ vọng có điều kiện:

\[
E[U_0\mid p]=0,
\quad E[U_A\mid p]=40p-2,8,
\quad E[U_B\mid p]=80p-5,9.
\]

Giá trị tối ưu nếu biết p:

\[
V_{PI}(p)=\max\{0,\ 40p-2,8,\ 80p-5,9\}.
\]

EVPI:

\[
\boxed{
EVPI_p=E_p[V_{PI}(p)]
-\max_a E_p[U_a].
}
\]

Vế phải thứ hai là **0,5 triệu** (chọn B khi không có thêm thông tin). Tích phân theo Beta(8,92) cho:

\[
E_p[V_{PI}(p)]\approx\boxed{1,11794\text{ triệu}},
\]

\[
\boxed{EVPI_p\approx0,61794\text{ triệu}.}
\]

**Diễn giải:** Trong đúng mô hình, thời hạn và tập phương án này, khả năng biết hoàn hảo p có thể làm tăng expected net khoảng **0,618 triệu** so với quyết định tốt nhất theo thông tin hiện tại.

**Không** gọi 0,618 triệu là giá trị của một pilot 100 khách, vì pilot **không** cho biết p chính xác. Và cũng không gọi đây là “oracle biết trước ai sẽ chuyển đổi”: nếu biết từng conversion outcome trước khi phân bổ ngân sách, đó là một bài toán thông tin **khác**.

### 16.2. Python: tích phân kỳ vọng theo Beta

Không cần thư viện thống kê ngoài NumPy/Python chuẩn để làm tích phân số ở đây. Chọn midpoint grid dày để giảm numerical integration error.

~~~python
import math
import numpy as np

grid_n=100_000
grid_p=(np.arange(grid_n)+0.5)/grid_n

log_beta_norm=(
    math.lgamma(ALPHA+BETA)
    -math.lgamma(ALPHA)
    -math.lgamma(BETA)
)

beta_density=np.exp(
    log_beta_norm
    +(ALPHA-1)*np.log(grid_p)
    +(BETA-1)*np.log1p(-grid_p)
)

conditional_best=np.maximum.reduce([
    np.zeros(grid_n),
    40*grid_p-2.8,
    80*grid_p-5.9,
])

expected_if_p_known=float(np.mean(
    beta_density*conditional_best
))

# Midpoint approximation integral density ~1:
assert abs(float(np.mean(beta_density))-1.0)<1e-5
assert abs(expected_if_p_known-1.1179437812)<0.002

evpi_p=expected_if_p_known-0.5

assert evpi_p>=0
assert abs(evpi_p-0.6179437812)<0.002

print({
    "Expected_best_if_p_known_m":expected_if_p_known,
    "EVPI_about_p_m":evpi_p
})
~~~

### 16.3. EVSI: pilot 100 leads quan sát được trước quyết định

Giả sử có thể thu thập **100 thử nghiệm Bernoulli riêng** từ cùng p trước khi quyết định cho **một nhóm leads tương lai mới**. Pilot này chỉ được xem là **nguồn thông tin**, không tự cộng conversion revenue của pilot vào payoff chiến dịch tương lai.

Đặt \(K\mid p\sim Binomial(100,p)\).

Với prior \(p\sim Beta(8,92)\), posterior sau quan sát \(K=k\):

\[
\boxed{
p\mid K=k\sim Beta(8+k,\ 92+100-k).
}
\]

\[
\boxed{
E[p\mid K=k]=\frac{8+k}{200}.
}
\]

Posterior expected net của A/B:

\[
E[U_A\mid K=k]=40\frac{8+k}{200}-2,8,
\]

\[
E[U_B\mid K=k]=80\frac{8+k}{200}-5,9.
\]

Cho mỗi kết quả k, chỉ chọn **một phương án tối ưu theo posterior expectation**, không chọn theo conversion outcomes chưa biết của campaign tương lai.

\[
\boxed{
EVSI_{100}
=E_K\left[
\max_a E[U_a\mid K]
\right]-\max_a E[U_a].
}
\]

Dưới mô hình:

\[
\boxed{EVSI_{100}\approx0,37839\text{ triệu}.}
\]

Như phải có:

\[
0\le EVSI_{100}\le EVPI_p.
\]

### 16.4. Python: EVSI với Beta–Binomial predictive của pilot

~~~python
pilot_n=100
pilot_k=np.arange(pilot_n+1)

# The marginal number of pilot successes also follows
# BetaBinomial(100,8,92).
pilot_pmf=beta_binomial_pmf(
    pilot_n,ALPHA,BETA
)

posterior_mean_p=(
    ALPHA+pilot_k
)/(ALPHA+BETA+pilot_n)

value_none=np.zeros_like(posterior_mean_p)
value_A=40*posterior_mean_p-2.8
value_B=80*posterior_mean_p-5.9

best_after_pilot=np.maximum.reduce([
    value_none,value_A,value_B
])

expected_best_after_pilot=float(np.sum(
    pilot_pmf*best_after_pilot
))
evsi_100=expected_best_after_pilot-0.5

assert np.isclose(pilot_pmf.sum(),1,atol=1e-10)
assert abs(evsi_100-0.3783880597)<1e-8
assert 0<=evsi_100<=evpi_p+1e-8

# Expected posterior p must equal prior mean:
assert np.isclose(
    np.sum(pilot_pmf*posterior_mean_p),.08
)

print({
    "Expected_best_after_pilot_m":expected_best_after_pilot,
    "EVSI_100_m":evsi_100,
    "EVPI_p_m":evpi_p
})
~~~

### 16.5. Pilot có nên mua không?

Giả sử chi phí **chỉ để thu và đánh giá thông tin pilot** là **0,45 triệu** và không có lợi ích khác được tính:

\[
EVSI_{100}-Cost_{pilot}
=0,37839-0,45
=\boxed{-0,07161\text{ triệu}}.
\]

Theo **risk-neutral expected value của thông tin cho đúng một quyết định tương lai**, không nên chi 0,45 triệu **chỉ để có tín hiệu này**. Kết luận đổi nếu pilot tạo lợi ích riêng, giảm rủi ro chiến lược ở nhiều kỳ, cải thiện model lâu dài hoặc có nghĩa vụ quality/safety; muốn cộng lợi ích đó phải mở rộng contract, không lén cộng.

**Cực kỳ quan trọng:** công thức EVSI giả định pilot và campaign tương lai chia sẻ **cùng p ổn định**. Nếu pilot chạy mùa khác, khác target audience hoặc p bị thay đổi do thực nghiệm, giá trị thông tin có thể thấp hơn.

### 16.6. Không cộng EVPI vào expected net

EVPI là **khả năng cải thiện quyết định do biết thông tin**, không phải dòng tiền bổ sung xảy ra ngay. Không viết “B expected 0,5 + EVPI 0,618 = 1,118” như lợi nhuận dự báo khi **chưa thực sự biết p**.

## 17. Base R: dựng lại Monte Carlo độc lập

Các đoạn **base R** chạy độc lập với Python. R và NumPy dùng RNG khác nên output simulated sẽ **không trùng từng draw**, nhưng đều có thể tiến gần cùng analytic targets khi model đúng.

### 17.1. Mô phỏng các phương án

~~~r
set.seed(20261215)

S <- 200000L
alpha <- 8
beta <- 92
n_a <- 400L
n_extra <- 400L
unit_margin_m <- 0.1
cost_a_m <- 2.8
cost_b_m <- 5.9

p_draw <- rbeta(S,alpha,beta)
c_a <- rbinom(S,n_a,p_draw)
c_extra <- rbinom(S,n_extra,p_draw)
c_b <- c_a+c_extra

net_none <- rep(0,S)
net_a <- unit_margin_m*c_a-cost_a_m
net_b <- unit_margin_m*c_b-cost_b_m
delta_b_a <- net_b-net_a

stopifnot(
  length(p_draw)==S,
  all(p_draw>0&p_draw<1),
  all(c_a>=0&c_a<=n_a),
  all(c_extra>=0&c_extra<=n_extra),
  all(c_b==c_a+c_extra),
  all(c_b<=800),
  isTRUE(all.equal(
    delta_b_a,
    unit_margin_m*c_extra-(cost_b_m-cost_a_m)
  )),
  abs(mean(net_a)-.4)<.04,
  abs(mean(net_b)-.5)<.05,
  abs(mean(delta_b_a)-.1)<.04
)

print(c(
  mean_A=mean(net_a),
  mean_B=mean(net_b),
  mean_delta=mean(delta_b_a)
))
~~~

### 17.2. Quantile, xác suất lỗ và MCSE trong R

~~~r
summarize_net <- function(x) {
  stopifnot(is.numeric(x),length(x)>1,all(is.finite(x)))
  c(
    mean_m=mean(x),
    sd_m=sd(x),
    P10_m=unname(quantile(x,.1)),
    median_m=unname(quantile(x,.5)),
    P90_m=unname(quantile(x,.9)),
    p_loss=mean(x<0),
    mcse_mean_m=sd(x)/sqrt(length(x))
  )
}

summary_A <- summarize_net(net_a)
summary_B <- summarize_net(net_b)

stopifnot(
  abs(summary_A["p_loss"]-.3897266423)<.01,
  abs(summary_B["p_loss"]-.4442958615)<.01,
  summary_B["mcse_mean_m"]<.01
)

pair_probabilities <- c(
  worse=mean(c_extra<=30),
  equal=mean(c_extra==31),
  better=mean(c_extra>=32)
)

stopifnot(
  isTRUE(all.equal(
    unname(sum(pair_probabilities)),1
  )),
  abs(pair_probabilities["worse"]-.4919067554)<.01,
  abs(pair_probabilities["equal"]-.0332653595)<.01,
  abs(pair_probabilities["better"]-.4748278850)<.01
)

print(summary_A)
print(summary_B)
print(pair_probabilities)
~~~

### 17.3. Beta–Binomial analytic đối chứng trong R

R base có `lchoose` và `lbeta` để tính log pmf ổn định:

~~~r
beta_binomial_pmf <- function(n,a,b) {
  stopifnot(n>=0,a>0,b>0)
  k <- 0:n
  exp(
    lchoose(n,k)
    +lbeta(k+a,n-k+b)
    -lbeta(a,b)
  )
}

pmf_a <- beta_binomial_pmf(400,8,92)
pmf_b <- beta_binomial_pmf(800,8,92)

stopifnot(
  abs(sum(pmf_a)-1)<1e-8,
  abs(sum(pmf_b)-1)<1e-8,
  abs(sum((0:400)*pmf_a)-32)<1e-8,
  abs(sum((0:800)*pmf_b)-64)<1e-8
)

# R indices: P(C<=27) corresponds to k=0:27
# and R indices 1:28, since R is 1-based.
p_loss_a_exact <- sum(pmf_a[1:28])
p_loss_b_exact <- sum(pmf_b[1:59])

stopifnot(
  abs(p_loss_a_exact-.3897266423)<1e-8,
  abs(p_loss_b_exact-.4442958615)<1e-8
)

print(c(
  p_loss_a_exact=p_loss_a_exact,
  p_loss_b_exact=p_loss_b_exact
))
~~~

### 17.4. EVPI và EVSI trong R

~~~r
# EVPI about p, not clairvoyance of realized conversions.
best_conditional <- function(p) {
  pmax(0,40*p-2.8,80*p-5.9)
}

expected_best_p_known <- integrate(
  function(p) best_conditional(p)*dbeta(p,8,92),
  lower=0,upper=1
)$value

evpi_p <- expected_best_p_known-.5

# EVSI of an independent 100-trial information-only pilot.
k <- 0:100
pilot_pmf <- beta_binomial_pmf(100,8,92)
post_mean <- (8+k)/200

best_after_pilot <- pmax(
  0,40*post_mean-2.8,80*post_mean-5.9
)
evsi_100 <- sum(pilot_pmf*best_after_pilot)-.5

stopifnot(
  abs(evpi_p-.6179437812)<.002,
  abs(evsi_100-.3783880597)<1e-8,
  evsi_100>=0,
  evsi_100<=evpi_p
)

print(c(EVPI_p=evpi_p,EVSI_100=evsi_100))
~~~

### 17.5. Đồ thị riêng cho mỗi mục tiêu trong R

~~~r
hist(
  net_a,
  breaks=65,
  main="Synthetic net contribution — A",
  xlab="Triệu VND"
)
abline(v=0,lty=2)

hist(
  net_b,
  breaks=65,
  main="Synthetic net contribution — B",
  xlab="Triệu VND"
)
abline(v=0,lty=2)

hist(
  delta_b_a,
  breaks=65,
  main="Paired difference — B minus A",
  xlab="Triệu VND"
)
abline(v=0,lty=2)
~~~

**Không** đối chiếu các histogram R và Python bằng cách yêu cầu cả hai giống hệt từng bar. Nên so cùng **distribution assumptions**, analytic means/probabilities và convergence, không so RNG streams khác ngôn ngữ.

## 18. PostgreSQL: chuẩn bị dữ liệu để ước lượng inputs, không dùng tương lai

Một mô phỏng đúng số học có thể rất sai nếu các tham số \(p\), margin hoặc costs được tính từ dữ liệu **chưa biết tại ngày ra quyết định**, hoặc đo sai denominator.

### 18.1. Đơn vị dữ liệu cần kiểm

Một lịch sử conversion để hiệu chỉnh p cần:

- **Mỗi lead đủ điều kiện chỉ một lần** trong nhóm/campaign decision contract.
- Eligibility timestamp và attribution window rõ.
- Outcome success/fail theo cùng một định nghĩa.
- **Outcome maturity**: lead không chuyển đổi nhưng chưa hết cửa sổ phải là **pending**, không tự coi là thất bại.
- Conversion timestamp và khi kết quả **đã được ghi nhận/đối soát**.
- Returns/cancellations và contribution margin đúng thời hạn.
- Channel/segment/campaign version để tránh trộn cohorts khác p.
- Duplicate handling, missing records, late arrivals và source snapshots.

### 18.2. SQL toy: bảng đã chốt maturity

Đây là **PostgreSQL minh họa bằng `VALUES`**, không truy cập nguồn ngoài. Để tránh hiểu nhầm, bảng 10 leads dưới đây **không** dùng để suy Beta(8,92) của case chính; nó chỉ dạy eligibility và denominator.

~~~sql
WITH lead_facts(lead_id,eligible_date,outcome,finalized_at) AS (
    VALUES
      ('L01',DATE '2026-09-01','converted',
       TIMESTAMP '2026-09-09 05:00:00'),
      ('L02',DATE '2026-09-01','not_converted',
       TIMESTAMP '2026-09-09 05:00:00'),
      ('L03',DATE '2026-09-02','not_converted',
       TIMESTAMP '2026-09-10 05:00:00'),
      ('L04',DATE '2026-09-02','converted',
       TIMESTAMP '2026-09-10 05:00:00'),
      ('L05',DATE '2026-09-03','not_converted',
       TIMESTAMP '2026-09-11 05:00:00'),
      ('L06',DATE '2026-09-03','not_converted',
       TIMESTAMP '2026-09-11 05:00:00'),
      ('L07',DATE '2026-09-04','not_converted',
       TIMESTAMP '2026-09-12 05:00:00'),
      ('L08',DATE '2026-09-04','converted',
       TIMESTAMP '2026-09-12 05:00:00'),
      ('L09',DATE '2026-09-10','pending',
       TIMESTAMP '2026-09-19 05:00:00'),
      ('L10',DATE '2026-09-10','pending',
       TIMESTAMP '2026-09-19 05:00:00')
),
asof AS (
    SELECT TIMESTAMP '2026-09-15 06:00:00' AS decision_cutoff
),
eligible_snapshot AS (
    SELECT l.*
    FROM lead_facts AS l
    CROSS JOIN asof AS a
    WHERE l.finalized_at<=a.decision_cutoff
      AND l.outcome IN ('converted','not_converted')
),
qa AS (
    SELECT
       COUNT(*) AS n_matured,
       COUNT(*) FILTER (
           WHERE outcome='converted'
       ) AS n_converted,
       COUNT(*) FILTER (
           WHERE outcome='not_converted'
       ) AS n_not_converted
    FROM eligible_snapshot
)
SELECT
    n_matured,n_converted,n_not_converted,
    n_converted::numeric/NULLIF(n_matured,0) AS p_observed
FROM qa;
~~~

Kỳ vọng toy SQL:

- **8 matured leads**, 3 converted, 5 not converted.
- **2 pending leads** chưa đủ dữ liệu ở as-of cutoff, không đưa vào mẫu số.
- Observed toy \(p=3/8=37,5\%\), **không** được áp cho case Beta(8,92) vì hai datasets hoàn toàn độc lập và sample quá nhỏ.

**Lưu ý:** đây là dữ liệu synthetic giản lược, không có timezone offset và historical source corrections. Với production, phải dùng timestamp **có timezone**, as-of snapshots và event-version semantics thực, không suy từ ngày/nhãn đơn giản.

### 18.3. SQL: scenario input contract chứ không viết random trực tiếp trong warehouse

~~~sql
-- Synthetic scenario definitions, not empirical estimates.
WITH scenario_inputs(plan,n_leads,cost_m,margin_m) AS (
    VALUES
      ('none',0,0.0::numeric,0.1::numeric),
      ('A',400,2.8::numeric,0.1::numeric),
      ('B',800,5.9::numeric,0.1::numeric)
),
model AS (
    SELECT 8::numeric AS alpha,
           92::numeric AS beta
)
SELECT
    s.plan,s.n_leads,s.cost_m,s.margin_m,
    m.alpha,m.beta,
    m.alpha/(m.alpha+m.beta) AS expected_p,
    s.n_leads*m.alpha/(m.alpha+m.beta)
      AS expected_conversions,
    s.n_leads*m.alpha/(m.alpha+m.beta)
      *s.margin_m-s.cost_m AS expected_net_m
FROM scenario_inputs AS s CROSS JOIN model AS m
ORDER BY s.n_leads;
~~~

Expected net:

- none **0**.
- A **0,4 triệu**.
- B **0,5 triệu**.

Đây chỉ là **deterministic expectation QA**. Không thay thế Monte Carlo cho P(loss), quantiles hoặc joint \(\Delta\). Trong thực tế, lưu assumptions/version, provenance, period, units cùng một model run, rồi simulation service dùng đúng bản hợp lệ.

### 18.4. As-of cutoffs và leakage

Một lỗi nguy hiểm: ra quyết định ngày 01/09 nhưng ước lượng p từ conversion outcomes của ngày 15/09 chưa xảy ra, hoặc loại khỏi denominator những leads chưa chuyển đổi nhưng chưa mature, khiến tỷ lệ p cao giả.

Rule nên là:

\[
\mathcal I_{decision}
=\{\text{dữ liệu đã biết và đã chốt đúng lúc quyết định}\}.
\]

- Train/calibrate prior/posterior trên đúng \(\mathcal I\).
- Không tạo features dùng actual future spend hoặc conversion labels chưa mature.
- Khi backtest, dùng **historical as-of snapshots**, không current-state table đã backfill kết quả.
- Phân biệt **data available_at** và **event_time**.
- Khi quyết định đã được ghi lại, không sửa distribution parameters bằng outcomes của tương lai rồi tuyên bố prediction đã đúng từ đầu.

## 19. Đánh giá mô hình mô phỏng với dữ liệu thật

### 19.1. Calibration không phải chỉ kiểm trung bình

Giả sử một model dự báo nhiều chiến dịch qua thời gian. Hãy đánh giá:

- **Coverage**: trong những kịch bản có cùng forecast definition, tần suất actual rơi dưới P10 hoặc trên P90 có phù hợp không?
- **Log score/CRPS/pinball loss** phù hợp với output predictive distribution.
- Calibration của event **loss/nonloss** nếu có đủ các cohorts lặp lại.
- Error theo segment, thời gian, quy mô, macro regime và horizon.
- Bias về mean conversion/net contribution.
- Độ ổn định/robustness của assumptions qua backtesting.
- Missing data, label maturity và corrections.
- Quyết định kinh doanh có dùng đúng cost/metric contract không.

Một vài chiến dịch không đủ xác nhận percentile calibration. Cần **nhiều quyết định tương tự**, cùng definitions và độc lập có điều kiện thích hợp; không gọi 200.000 simulation draws là 200.000 real experiments.

### 19.2. Backtesting as-of theo thời gian

Với mỗi historical decision origin:

1. Chỉ lấy dữ liệu và parameter knowledge đã biết tại origin.
2. Fit/elicitation và freeze probability distributions.
3. Simulate, lưu predictive distribution và khuyến nghị đã đưa ra.
4. Khi actual mature, đối chiếu với forecast.
5. Ghi error, coverage và decision value, không hồi tố chỉnh model cũ.
6. Cải tiến trên development history, giữ final holdout mới.
7. Báo nếu regime change làm assumptions không còn.

Đây là đánh giá **forecasting performance** và **decision support process**, không tự chứng minh chiến dịch tạo uplift.

### 19.3. Decision quality khác forecast quality

Một mô hình dự báo tương đối calibrated nhưng một tổ chức vẫn có thể chọn sai vì **utility/risk threshold không phù hợp**. Ngược lại, một quyết định có outcome xấu không tự chứng minh quyết định ban đầu sai nếu nó là outcome xấu nằm trong phân phối đã được biết.

Nên đánh giá:

- Model quality: calibration, coverage, accuracy và sensitivity.
- Decision quality: mục tiêu, constraint, owner, cost assumptions.
- Process quality: documented as-of information, approvals, monitoring.
- Outcome: actual net, failures, unmodeled shocks và lessons.

Một case lỗ không đủ để gán lỗi cá nhân, nhưng có thể yêu cầu xem lại **giả định và risk acceptance**.

## 20. Những sai lầm thường gặp trong Monte Carlo

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ mô phỏng p=8% cố định | Đuôi quá hẹp khi p không chắc | Hai tầng Beta–Binomial |
| Gọi MC draws là khách thật | Sai cỡ mẫu và inference | Tách S draws và n leads |
| Chọn phân phối không căn cứ | False precision | Elicitation/calibration & scenarios |
| Tất cả inputs độc lập | Underestimate correlated downside | Joint model/correlations |
| A/B mỗi bên dùng p độc lập | Pair comparison sai | Shared state/common p |
| Tính B-A từ unpaired scenarios | Không đúng estimand | Simulate paired actions |
| Cộng revenue thay contribution | Expected net bị thổi phồng | Cost/unit contract |
| Trừ cost cố định hai lần | Expected net bị thấp | Accounting QA |
| Thời hạn A/B khác | So không công bằng | Same horizon |
| Uplift được coi chắc chắn | Mô phỏng không giải quyết nhân quả | Thí nghiệm/causal design |
| Quên uncertainty về tham số | Understate tail-risk | Hierarchical parameters |
| Không xét structural break | Stress không được phát hiện | Alternate scenarios |
| Tăng draws để sửa giả định sai | Sai lệch tinh vi hơn | Model diagnostics |
| Không ghi seed/version | Không thể tái lập | Version metadata |
| Chọn seed cho kết quả đẹp | Cherry-picking | Predetermined seeds |
| Chỉ báo expected value | Che lỗ/đuôi | P10, P(loss), tail mean |
| Không tính MCSE | Không biết numerical noise | Convergence/MCSE |
| MCSE bị gọi là predictive CI | Quá tự tin | Phân biệt intervals |
| Trộn chance-constraint với utility | Quy tắc chọn không rõ | Lock policy |
| Xem actual tương lai khi chọn prior | Look-ahead bias | Historical as-of |
| Dùng khách chưa mature làm failures | Biased conversion rate | Label maturity gate |
| Scale conversion assumption sai | Ranking đảo | Stress additional leads |
| Dùng EVPI như dòng tiền | Thổi phồng expected profit | EVPI là value of knowing |
| EVSI bỏ qua chi phí sample | Overinvest in pilots | Net value of information |
| Nhầm risk model với chính sách | Quyết định không phù hợp tổ chức | Stakeholder validation |
| Chỉ vẽ histogram truncated | Giấu high-loss tail | Full-distribution metrics |
| Quên leakage/correlation | Inference sai | Model review and sensitivity |

### 20.1. Quá ít draws với sự kiện hiếm

Nếu quan tâm sự kiện xảy ra xác suất \(10^{-5}\), chạy 10.000 draws kỳ vọng chỉ **0,1 lần** xuất hiện; phần lớn simulations có thể không thấy sự kiện nào. “Không thấy sự kiện” **không** có nghĩa xác suất bằng 0.

Có thể cần:

- Importance sampling, stratified sampling hoặc variance reduction đúng toán.
- Analytical tails nếu có.
- Stress cases với assumptions cực đoan.
- Nhiều draws và uncertainty cho tail metric.
- Thừa nhận khi tail probability **không thể ước lượng đáng tin**.

**Không áp công thức sqrt(p(1−p)/S)** như đủ cho sự kiện quan sát 0/10000 rồi coi đó là confidence bound hữu dụng cho nguy cơ hiếm.

### 20.2. Không dùng mỗi một số trung bình trên histogram

Distribution của hai phương án có thể lệch/skew, rời rạc, đa đỉnh do scenario mix. Báo rõ:

- Unit và horizon.
- Probability under assumptions.
- Quantile definition.
- Sampled scenarios/draws.
- Decision criterion, risk appetite và data source.
- Điều không mô hình hóa.

Một biểu đồ đẹp không thay thế kiểm định **source data, model assumptions và accuracy**.

## 21. Đánh giá độ tin cậy của quyết định và giới hạn suy luận

### 21.1. Phân phối đầu vào không tự sinh từ lịch sử

Beta(8,92) trong case là prior giả lập. Có thể xem nó tương đương một phân phối có **prior concentration 100**, nhưng không được nói “chúng tôi đã quan sát 8 conversions trên 100 leads” trừ khi thực sự có dữ liệu phù hợp được cung cấp.

Trong nghiên cứu thật:

- Nếu có lịch sử, phải kiểm source/selection/label maturity.
- Posterior Beta update yêu cầu Bernoulli trials **exchangeable và cùng p** theo giả định.
- Với nhiều campaigns khác nhau, có thể cần hierarchical beta-binomial hoặc logistic regression với segments/seasonality.
- Historical base rate không tự là incremental treatment effect.
- Priors nên được expert review/sensitivity chứ không chọn tuỳ ý.

### 21.2. Risk metrics có điều kiện trên model

P(loss)=44,43% **không phải một tần suất được đo thật**; đó là xác suất dưới assumptions Beta–Binomial, margin/costs và campaign design đã nêu. Nếu nhóm mở rộng kém chất lượng, số này thay đổi.

Bản trình bày nên dùng từ:

> “**Theo mô hình và các giả định được ghi rõ**, xác suất net contribution âm của phương án B khoảng 44,4%. Khi giả định nhóm khách mở rộng có conversion rate thấp hơn, ranking có thể đảo chiều.”

Không viết “chắc chắn 44,4% dự án sẽ lỗ” hay “B gây tăng trưởng”.

### 21.3. Những điều chưa tính

- Cannibalization và khách vốn đã chuyển đổi dù không chạy.
- Margins theo customer segment, returns, fraud, chargebacks.
- Volume/cost elasticity khi mở rộng quy mô.
- Different conversion quality of extra leads.
- Multi-period retention/LTV và discounting.
- Competitor action, outages, macro factors.
- Budget/liquidity constraints trước khi nhận tiền.
- Ad platform bidding competition và correlated shocks.
- Compliance/privacy và operational capacity.
- Tax/accounting treatments và currency change.

**Không cần đưa tất cả ngay vào model đầu tiên**, nhưng cần công bố rõ exclusions và stress những yếu tố có khả năng đảo quyết định.

### 21.4. Từ kết quả sang khuyến nghị có căn cứ

Một bản ghi nhớ cần tách:

1. **Decision:** chọn 0/A/B.
2. **Objective:** expected incremental contribution hay constrained objective.
3. **Model:** những phân phối và chi phí đã giả định.
4. **Evidence:** dữ liệu/nguồn hiệu chỉnh, độ tin cậy.
5. **Metrics:** mean, P10/P90, P(loss), paired delta.
6. **Sensitivity:** điều gì đảo chiều.
7. **Uncertainty:** phân biệt business vs numerical.
8. **Conditions:** điều kiện kiểm trước triển khai.
9. **Owner:** ai phê duyệt rủi ro/chi phí.
10. **Monitoring:** kiểm actual, stop/review thresholds, reforecast.

**Mục tiêu không phải tạo số đẹp**, mà là giúp người ra quyết định thấy rõ điều họ đang đánh đổi.

## 22. Runbook: làm một Monte Carlo decision analysis có thể kiểm toán

### 22.1. Bước A — Khóa decision contract

- [ ] Câu hỏi kinh doanh và deadline quyết định đã rõ.
- [ ] Tập phương án đầy đủ, gồm **do nothing/status quo**.
- [ ] Outcome cùng unit/currency/horizon.
- [ ] Chi phí cố định/biến đổi, incremental margin đã đối soát.
- [ ] Constraints, risk appetite, utility/penalty đã được phê duyệt.
- [ ] Data và assumptions tại **decision-as-of** có version.
- [ ] Excluded risks và giới hạn nhân quả đã ghi.

### 22.2. Bước B — Dựng phân phối đầu vào

- [ ] Chọn unit/grain của trials đúng.
- [ ] Chọn form distribution có lý do và data sources.
- [ ] Tách parameter vs process randomness.
- [ ] Kiểm sample maturity và quality.
- [ ] Model joint dependence/correlation.
- [ ] Đặt sensitivity ranges/structural stress.
- [ ] Có kiểm tay moment hoặc analytic special cases.

### 22.3. Bước C — Simulate và QA

- [ ] Seed/implementation version và draws được lưu.
- [ ] Không có negative/unbounded counts sai.
- [ ] Không tạo conversions > leads.
- [ ] Không đếm khách/cost lặp lại.
- [ ] Dùng paired scenarios cho so sánh choices.
- [ ] Expected values trùng phép tính deterministic.
- [ ] CDF/probability mass/boundaries kiểm được.
- [ ] MCSE/convergence được báo riêng.
- [ ] Numerical assertions không được dùng để suy assumptions đúng.

### 22.4. Bước D — Trình bày và chọn

- [ ] Không chỉ báo mean; có P(loss), P10/P90 và lower tail.
- [ ] Dấu lợi nhuận/lỗ và quantile definitions rõ.
- [ ] Probability threshold được chốt trước kết quả.
- [ ] Chọn model/action trên cùng budget/horizon.
- [ ] Stress scenarios được trình bày cùng risk caveats.
- [ ] Khi chênh kỳ vọng nhỏ, kiểm data/model quality trước khi quyết định.
- [ ] Nếu muốn thu thêm dữ liệu, tính EVSI và cost.
- [ ] Không gọi Monte Carlo là phép đo tác động nhân quả.

### 22.5. Bước E — Sau quyết định

- [ ] Lưu forecast distribution và recommendation theo phiên bản.
- [ ] Giám sát actual maturation, return/cancellation và spending.
- [ ] So realized outcomes với distribution qua nhiều chiến dịch.
- [ ] Khi structural assumptions bị phá, cập nhật scenario/strategy.
- [ ] Không tự viết lại historical prediction sau khi biết actual.
- [ ] Ghi ownership, action taken, acceptance of residual risk.
- [ ] Đề xuất thí nghiệm nếu incremental uplift chưa được nhận dạng.

### 22.6. Bản ghi nhớ lãnh đạo ví dụ

> “Chúng tôi so sánh ba phương án giả lập: không triển khai, A tiếp cận 400 khách với chi phí 2,8 triệu và B tiếp cận 800 khách với chi phí 5,9 triệu. Mỗi chuyển đổi được giả định đóng góp 0,1 triệu đồng sau chi phí biến đổi; xác suất chuyển đổi của kỳ chưa biết được mô hình hoá Beta(8,92). Phân phối hai tầng Beta–Binomial cho expected net A **+0,4 triệu** và B **+0,5 triệu**; theo kỳ vọng đơn thuần B cao hơn. Tuy nhiên xác suất net âm theo mô hình là khoảng **38,97% cho A** và **44,43% cho B**; P10 của B **−2,2 triệu**, thấp hơn A **−1,0 triệu**. Nếu Finance áp chance constraint giả định \(P(loss)\le40\%\), **A** là phương án kỳ vọng cao nhất thỏa điều kiện; không được âm thầm chọn B vì mean cao hơn. So paired outcomes cho thấy B thắng A khoảng **47,48%**, thua A khoảng **49,19%**, hoà khoảng **3,33%**. Khi nhóm 400 leads bổ sung chuyển đổi chỉ bằng 70% nhóm ban đầu, expected net của B chuyển thành **−0,46 triệu**, nên kết luận rất nhạy với khả năng mở rộng. Cần kiểm incrementality bằng thiết kế nhân quả phù hợp, điều chỉnh inputs theo dữ liệu as-of, xác minh costs và chuyển bảng mô phỏng thành forecast được lưu phiên bản. Các xác suất là **kết quả điều kiện trên giả định**, không phải dữ liệu thực của khách hàng.”


## 23. Bài tập thực hành

**24 bài tập** dùng model giả lập ở các mục 1–22, trừ khi ghi “tình huống độc lập”. Không dùng dữ liệu lịch sử của khách thật. Những phép tính xác suất thuộc **model đã giả định**; tự làm trước khi xem đáp án.

### Bài 1 — Decision contract

Nêu ba phương án 0/A/B, quy mô, chi phí, margin một conversion, kỳ đo và outcome. Vì sao không được dùng doanh thu chưa trừ chi phí làm net contribution?

### Bài 2 — Nguồn bất định

Phân loại: conversion ngẫu nhiên khi p đã biết; chưa biết p; không chắc 400 leads bổ sung có cùng p; ước lượng MC thay đổi theo seed khi S ít.

### Bài 3 — Beta prior

Với \(p\sim Beta(8,92)\), tính mean, variance và SD(p) theo điểm phần trăm. Mean p=8% có khẳng định được p của kỳ tới bằng 8% không?

### Bài 4 — Kỳ vọng deterministic

Tính expected conversions và expected net của A (400 leads/cost2,8) và B (800 leads/cost5,9), margin0,1 triệu/conversion.

### Bài 5 — Model phân cấp

Viết phân phối của p, \(C_A\), \(C_{extra}\), \(C_B\) và cho biết vì sao giữ cùng p trong một scenario khi so A/B.

### Bài 6 — Variance Beta–Binomial

Tính \(Var(C_A)\), SD và so với \(Var(C_A\mid p=0,08)\). Tại sao variance hai tầng cao hơn?

### Bài 7 — Tổng variance

Phân rã \(Var(C_A)\) thành aleatory và epistemic với n=400, α=8, β=92.

### Bài 8 — Ngưỡng lỗ A

Với \(U_A=0,1C_A-2,8\), xác định điểm lỗ/hòa vốn/lãi, viết xác suất lỗ bằng CDF Beta–Binomial và tính xấp xỉ.

### Bài 9 — Ngưỡng lỗ B

Với \(U_B=0,1C_B-5,9\), xác định ngưỡng nguyên và \(P(U_B<0)\) xấp xỉ.

### Bài 10 — Chênh B−A

Với cùng 400 leads đầu và 400 leads bổ sung, viết công thức delta, ngưỡng B thua/hòa/thắng A và xác suất tương ứng.

### Bài 11 — Expected gain khác win rate

Vì sao \(E[U_B-U_A]=+0,1\) triệu nhưng \(P(U_B>U_A)\approx47,48\%\) không mâu thuẫn?

### Bài 12 — Quantiles

Nêu P10/P50/P90 của A/B theo triệu đồng. B có expected net cao hơn nhưng P10 thấp hơn thể hiện điều gì?

### Bài 13 — Lower-tail mean và CVaR

Giải thích “mean net trong 10% kết quả thấp nhất”; so A/B. Vì sao cần nói rõ dấu và biến net/loss khi báo CVaR?

### Bài 14 — Risk-neutral

Theo tối đa expected incremental net contribution, chọn phương án nào trong 0/A/B?

### Bài 15 — Chance constraint

Giả sử \(P(U<0)\le40\%\) được Finance đặt trước. Những phương án nào đạt? Trong số đó nên chọn gì nếu vẫn tối đa kỳ vọng?

### Bài 16 — MCSE mean

Với SD net B≈2,2906 triệu, S=200.000, tính MCSE mean. Tăng draws lên 4 lần làm MCSE và xác suất lỗ thật thay đổi thế nào?

### Bài 17 — MCSE của xác suất lỗ

Với q≈0,4443, S=200.000, ước lượng MCSE(q) theo điểm phần trăm. Nó có phải business risk không?

### Bài 18 — Common random numbers

Tại sao không nên rút \(p_A,p_B\) độc lập nếu hai phương án cùng thị trường? Viết cách lấy nested \(C_A,C_B\).

### Bài 19 — Chi phí B tăng

Nếu B tăng cost từ5,9 lên6,2 triệu, tính expected net B và chọn A/B theo expected value.

### Bài 20 — Leads mở rộng kém phù hợp

Stress assumption \(p_{extra}=0,7p\). Tính expected extra conversions và expected net B; ranking đổi không?

### Bài 21 — Prior concentration

So Beta(4,46), Beta(8,92), Beta(16,184): mean p có bằng nhau không; phân phối nào nhiều/ít uncertainty? Điều gì xảy ra với expected net và P(loss)?

### Bài 22 — EVPI

Viết định nghĩa EVPI khi biết **p** nhưng không biết từng conversion outcome. Giá trị khoảng bao nhiêu? Vì sao không cộng nó vào expected net B ngay bây giờ?

### Bài 23 — EVSI và sample maturity

Pilot 100 Bernoulli samples cho K=k successes. Viết posterior Beta, posterior mean, EVSI100 và net value nếu chi phí pilot để thu thông tin là 0,45 triệu. Vì sao lead chưa mature không được coi là failure khi học p?

### Bài 24 — Memo lãnh đạo

Viết 8–10 câu về mục tiêu, 0/A/B, Beta prior, expected net, P(loss), P10, paired delta, risk-neutral/chance-constrained choice, stress, giới hạn nhân quả và các kiểm tra cần thiết. Không gọi các xác suất giả lập là thống kê thị trường thật.

### Gợi ý tự đối chiếu

1. **Bài 1:** 0: n0/cost0/net0; A: **400 leads/cost2,8 triệu**; B: **800 leads/cost5,9 triệu**; margin **0,1 triệu cho mỗi chuyển đổi**, cùng một kỳ. Outcome là **incremental net contribution** sau chi phí quy định, không phải gross revenue/bookings.
2. **Bài 2:** Conversion ngẫu nhiên với p cố định: **aleatory**; p chưa biết: **epistemic**; p của extra leads có thể khác: **structural/model uncertainty**; seed và số draws: **Monte Carlo numerical error**.
3. **Bài 3:** \(E[p]=8/100=\boxed{8\%}\); \(Var(p)=736/(10000\cdot101)\approx\boxed{0,0007287}\); \(SD(p)\approx\boxed{2,6995\text{ điểm phần trăm}}\). Beta prior là **giả định**, không bảo đảm realized p=mean.
4. **Bài 4:** A \(E[C_A]=400(0,08)=\boxed{32}\), \(E[U_A]=32(0,1)-2,8=\boxed{+0,4\text{ triệu}}\). B \(E[C_B]=800(0,08)=\boxed{64}\), \(E[U_B]=64(0,1)-5,9=\boxed{+0,5\text{ triệu}}\).
5. **Bài 5:** \(p\sim Beta(8,92)\), \(C_A\mid p\sim Binomial(400,p)\), \(C_{extra}\mid p\sim Binomial(400,p)\) độc lập có điều kiện; \(C_B=C_A+C_{extra}\). Shared p tạo **cùng trạng thái thị trường** và một paired comparison nhất quán.
6. **Bài 6:** \(Var(C_A)=400\cdot8\cdot92\cdot500/(100^2\cdot101)\approx\boxed{145,7426}\), \(SD≈\boxed{12,0724}\); cố định p0,08 chỉ có variance \(400(0,08)(0,92)=\boxed{29,44}\). Uncertainty về p mở rộng đuôi.
7. **Bài 7:** \(E[Var(C_A\mid p)]=400\cdot736/(100\cdot101)\approx\boxed{29,1485}\); \(Var(E[C_A\mid p])=400^2\cdot736/(10000\cdot101)\approx\boxed{116,5941}\); tổng **145,7426**.
8. **Bài 8:** A lỗ khi \(C_A\le\boxed{27}\), hòa vốn ở 28, lãi từ 29. \(P(loss)=P(C_A\le27)\approx\boxed{38,97\%}\).
9. **Bài 9:** B lỗ khi \(C_B\le\boxed{58}\), hòa vốn ở59, lãi từ60. \(P(loss)=P(C_B\le58)\approx\boxed{44,43\%}\).
10. **Bài 10:** \(\Delta=0,1C_{extra}-3,1\), B thua khi \(C_{extra}\le30\), hòa31, thắng≥32. \(P(thua)\approx\boxed{49,19\%}\), \(P(hòa)\approx\boxed{3,33\%}\), \(P(thắng)\approx\boxed{47,48\%}\).
11. **Bài 11:** Kỳ vọng phụ thuộc **độ lớn khi thắng và thua**, không chỉ xác suất thắng. Những thắng lợi hiếm hơn có thể lớn hơn nên \(E[\Delta]>0\) dù \(P(\Delta>0)<50\%\).
12. **Bài 12:** A: P10 **−1,00**, P50 **+0,30**, P90 **+2,00** triệu. B: P10 **−2,20**, P50 **+0,30**, P90 **+3,60** triệu. B có upside cao hơn nhưng downside sâu hơn.
13. **Bài 13:** Mean net của **10% outcomes thấp nhất**, dùng fractional probability tại cutoff cho discrete distribution. A khoảng **−1,416**, B **−2,948 triệu**. Loss \(L=-U\) đảo dấu; đừng trình bày CVaR không ghi rõ loss/net và tail.
14. **Bài 14:** Theo risk-neutral, **B** vì expected net **0,5>0,4>0**.
15. **Bài 15:** 0: P(loss)=0; A≈38,97% đạt; B≈44,43% không đạt. Trong các phương án đạt, **A** tối đa expected net. 40% chỉ là risk appetite minh họa.
16. **Bài 16:** \(MCSE_B≈2,2906/\sqrt{200000}≈\boxed{0,00512\text{ triệu}}\). Nhân S gấp4 làm MCSE giảm **một nửa**, không giảm \(P(loss)\) hoặc actual business uncertainty.
17. **Bài 17:** \(\sqrt{0,4443(1-0,4443)/200000}\approx\boxed{0,00111}\), tương đương **0,111 điểm phần trăm**. Đây là độ rung của ước lượng Monte Carlo, không phải mức rủi ro lỗ.
18. **Bài 18:** Rút \(p_A,p_B\) độc lập biến hai lựa chọn trong cùng môi trường thành hai trạng thái khác nhau và làm sai uncertainty của \(\Delta\). Lấy chung p, \(C_A\sim Bin(400,p)\), \(C_{extra}\sim Bin(400,p)\), rồi \(C_B=C_A+C_{extra}\).
19. **Bài 19:** B mới \(E[U_B]=6,4-6,2=\boxed{+0,2\text{ triệu}}\), thấp hơn A +0,4; chọn **A** theo expected value.
20. **Bài 20:** \(E[C_{extra}]=400(0,7)(0,08)=\boxed{22,4}\); B total conversions kỳ vọng 54,4; \(E[U_B]=54,4(0,1)-5,9=\boxed{-0,46\text{ triệu}}\), nên A tốt hơn. Ranking nhạy với giả định chất lượng leads thêm.
21. **Bài 21:** Cả ba có \(E[p]=8\%\); Beta(4,46) concentration50 có **SD p lớn nhất**, Beta(16,184) concentration200 **nhỏ nhất**. Expected net tuyến tính theo E[p] nên không đổi; variance/P(loss)/P10 có thể khác.
22. **Bài 22:** \(EVPI_p=E_p[\max(0,40p-2,8,80p-5,9)]-\max_a E[U_a]\approx\boxed{0,61794\text{ triệu}}\). Nó có ý nghĩa **nếu thực sự biết p trước quyết định**, không tự phát sinh tiền khi chưa có thông tin.
23. **Bài 23:** \(p\mid K=k\sim Beta(8+k,192-k)\), mean \((8+k)/200\). \(EVSI_{100}\approx\boxed{0,37839\text{ triệu}}\), trừ pilot cost0,45 còn **−0,07161 triệu**, nên **không nên mua pilot chỉ vì thông tin cho một quyết định** trong model. Pending leads chưa hết attribution window không được coi là thất bại khi tính likelihood/denominator.
24. **Bài 24:** Ví dụ: “Bài toán chọn giữa không triển khai, A 400 leads/cost2,8 triệu và B 800 leads/cost5,9 triệu, với margin0,1 triệu/conversion. Xác suất p của kỳ chưa biết được mô hình hóa bằng **Beta(8,92)** giả lập. Monte Carlo hai tầng dùng chung p cho A/B, cho expected net A **+0,4 triệu** và B **+0,5 triệu**. Tuy nhiên xác suất lỗ A khoảng **38,97%**, B **44,43%**, P10 B **−2,2 triệu**, thấp hơn P10 A **−1,0 triệu**. So paired scenarios, B hơn A khoảng **47,48%**, thua **49,19%**, hòa **3,33%**. Tối đa kỳ vọng sẽ chọn B, nhưng chance constraint \(P(loss)\le40\%\) giả định sẽ chọn A. Khi nhóm khách mở rộng có p chỉ bằng 70% nhóm đầu, expected net B thành **−0,46 triệu**, nên phải xác minh quality/cost assumptions. Trước triển khai cần kiểm data as-of, incrementality, khả năng calibration, chủ sở hữu risk và lưu phiên bản dự báo. Các xác suất là output của model giả lập, không phải dữ liệu thị trường thực.”

## 24. Kết luận

**Monte Carlo là công cụ truyền bất định của đầu vào tới phân phối kết quả, không phải máy tạo sự chắc chắn.** Một phân tích hỗ trợ quyết định phải bắt đầu từ **decision contract, cùng đơn vị tiền tệ/thời hạn, assumptions, cấu trúc phụ thuộc giữa phương án và tập lựa chọn**, rồi mới dùng mô phỏng để tính mean, median, quantiles, xác suất lỗ và downside tail. Tăng lượt mô phỏng chỉ làm **ước lượng số học** chính xác hơn; nó không khắc phục prior không phù hợp, incremental margin sai hoặc nhóm khách mở rộng có quality khác.

Trong tình huống DATA_ANALYTICS giả lập, \(p\sim Beta(8,92)\), A tiếp cận 400 leads và B 800 leads; expected net của A **+0,4 triệu** và B **+0,5 triệu**, nhưng xác suất lỗ **38,97% cho A** và **44,43% cho B**. Risk-neutral chọn **B**; một **chance constraint 40%** đặt trước sẽ chọn **A**. Cách mô phỏng paired A/B giúp so chênh trong cùng trạng thái thị trường, còn stress scenario có thể **đảo chiều lựa chọn**. EVPI và EVSI giúp tính giá trị thông tin chứ không được cộng như tiền lãi khi chưa thu thập thông tin.

Kết luận có thể kiểm toán cần **phân biệt aleatory/epistemic/structural/MC error, đối chứng analytic Beta–Binomial, MCSE, convergence, scenarios phụ thuộc, tail risks, source as-of và các ràng buộc kinh doanh được duyệt**. Mô phỏng không tự chứng minh marketing tạo chuyển đổi tăng thêm: muốn kết luận causal uplift phải có dữ liệu và thiết kế phân tích phù hợp. Công bố giới hạn, điều kiện đảo quyết định và chủ sở hữu giúp chuyển các con số bất định thành **khuyến nghị kinh doanh có căn cứ**.
