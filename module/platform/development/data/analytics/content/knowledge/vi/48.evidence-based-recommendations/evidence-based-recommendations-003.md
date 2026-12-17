# Ước lượng quy mô cơ hội cùng giả định và khoảng bất định

> **Chương:** Khuyến nghị có căn cứ  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chuyển một phát hiện định lượng thành **ước lượng quy mô cơ hội có thể hành động**, nêu rõ quần thể/mẫu số, tác động tăng thêm, giá trị mỗi kết quả, chi phí, điều kiện thực thi và thời gian; tính khoảng tin cậy cho tác động, lan truyền khoảng đó sang quy mô/lợi ích **với giả định cố định được nói rõ**; bổ sung phân tích kịch bản và điểm hòa vốn để không đánh tráo độ chính xác thống kê với sự chắc chắn kinh doanh; thực hành Python, SQL, R và bài tập độc lập có đáp án.

## 1. Quy mô cơ hội không phải là một con số đứng riêng

Trưởng nhóm tăng trưởng hỏi:

> “Nếu nhắc những người đã bắt đầu nhưng chưa hoàn tất đăng ký, chúng ta có thể tạo thêm bao nhiêu lượt hoàn tất và giá trị ròng trong bốn tuần tới? Có đáng triển khai không?”

Một phân tích vội vàng có thể trả lời: “Tỷ lệ hoàn tất tăng 4,8%, vậy doanh thu tăng 4,8%”. Kết luận này **không hợp lệ**, vì còn thiếu:

- **Tăng 4,8 điểm phần trăm hay tăng tương đối 4,8%?**
- Tăng trên **ai**: người mới, người nhận được nhắc, hay tất cả tài khoản?
- Có bao nhiêu người **đủ điều kiện, đồng ý nhận liên hệ, và thực sự được tiếp cận**?
- Tăng do **tác động của hành động** hay chỉ là khác biệt giữa hai phân khúc?
- Một lượt hoàn tất **tăng thêm** tạo giá trị đóng góp bao nhiêu, **sau** hoàn tiền và chi phí biến đổi?
- Chi phí mỗi lượt liên hệ, chi phí cố định và giới hạn ngân sách là gì?
- Dữ liệu pilot có đủ để suy tác động cho **tháng, kênh, sản phẩm và nhóm khách khác**?
- Sai số lấy mẫu chỉ phản ánh một phần bất định; còn **rủi ro rollout, suy giảm tác động, sai số đo, ngưỡng vận hành**?

Do đó, một **ước lượng cơ hội có căn cứ** phải đi kèm **phương trình, phạm vi, dữ liệu, giả định, khoảng bất định và hành động khuyến nghị có điều kiện**.

### 1.1. Phân biệt bốn loại con số

| Loại | Câu hỏi nó trả lời | Ví dụ | Điều không được suy ra |
|:--|:--|:--|:--|
| **Observed fact** | Đã thấy điều gì trong dữ liệu chốt? | Pilot control: 3.200/10.000 hoàn tất. | Không tự chứng minh chính sách tương lai có kết quả tương tự. |
| **Estimated effect** | Tác động trung bình được ước lượng là bao nhiêu? | Chênh tỷ lệ thử nghiệm: **+4,8 điểm %**. | Không phải mọi cá nhân tăng 4,8%; chưa chắc chuyển sang nhóm khác. |
| **Forecast/assumption** | Trong kỳ tới điều gì được dự kiến? | 48.000 người đủ điều kiện, 80% tiếp cận. | Không phải số actual đã đo của tháng tới. |
| **Decision projection** | Nếu hành động theo hợp đồng, ròng bao nhiêu? | **104,384 triệu VND** kỳ vọng theo giả định cố định. | Không phải khoản doanh thu chắc chắn, cũng chưa phải kết quả ghi nhận kế toán. |

**Nguyên tắc:** luôn đặt tên cho **số quan sát**, **số suy luận** và **giả định**. Không tô cùng màu độ chắc chắn cho cả ba.

### 1.2. Cơ hội tiềm năng, tiếp cận được và hiện thực hóa được

Trong báo cáo thường gặp ba tầng gần với TAM/SAM/SOM, nhưng cần định nghĩa theo **bài toán cụ thể**:

```text
Quần thể đủ điều kiện theo quy tắc sản phẩm
            ↓ trừ người không được liên hệ/không thể giao
Người dự kiến tiếp cận được (addressable / reachable)
            ↓ × tác động tăng thêm trên người tiếp cận
Lượt hoàn tất tăng thêm kỳ vọng
            ↓ × contribution margin / incremental completion
Giá trị đóng góp tăng thêm kỳ vọng
            ↓ trừ chi phí biến đổi và cố định triển khai
Lợi ích ròng kỳ vọng của quyết định
```

“Đủ điều kiện” **không bằng** “sẽ được nhắc”; “được nhắc” **không bằng** “sẽ chuyển đổi”; “chuyển đổi sau khi được nhắc” **không bằng** “chuyển đổi *do* được nhắc”.

### 1.3. Một estimate tốt cần trả lời cả việc *không làm*

Quy mô cơ hội phải **so với một baseline chính sách rõ**:

- `a=0`: không gửi nhắc (hoặc chính sách hiện hành được nêu rõ).
- `a=1`: gửi nhắc theo mẫu, thời điểm và kênh cụ thể.
- Outcome: hoàn tất đăng ký trong **7 ngày tính từ mốc đủ điều kiện**.
- Giá trị ròng: **chênh lệch kết quả do thay đổi chính sách**, không phải toàn bộ doanh thu sau khi triển khai.

Nếu không nói baseline, người đọc có thể lấy tất cả lượt hoàn tất trong nhóm được nhắc làm “doanh thu do chiến dịch mang lại”, thổi phồng đáng kể giá trị.

## 2. Hợp đồng quyết định và thời gian của ví dụ xuyên suốt

### 2.1. Quyết định cần đưa ra

Giả định nhóm muốn triển khai **một chương trình nhắc hoàn tất đăng ký** cho những người đáp ứng quy tắc nghiệp vụ và được phép liên hệ, trong bốn tuần liên tiếp **04–31/01/2027**. Đây là **kỳ tương lai được lập kế hoạch**, không phải dữ liệu đã xảy ra.

Một **pilot ngẫu nhiên giả định** chạy từ **01–30/09/2026**, với mọi outcome 7 ngày đã trưởng thành và được chốt tại `2026-10-10 00:00+07`. Mục đích của pilot là ước lượng tác động trung bình trên **người có thể liên hệ và đã đủ điều kiện**. Bài không sử dụng sự kiện thực hoặc khẳng định doanh nghiệp đã tiến hành thí nghiệm.

| Trường của decision contract | Giá trị/định nghĩa trong ví dụ |
|:--|:--|
| Quyết định | Có triển khai nhắc hoàn tất cho nhóm đủ điều kiện, tiếp cận được không? |
| Đơn vị thử nghiệm | Một `user_id`, ngẫu nhiên vào control/treatment; chỉ một assignment. |
| Điều kiện trước assignment | Đã bắt đầu nhưng chưa hoàn tất; đủ điều kiện sản phẩm và consent; reachable được định nghĩa từ thông tin **trước** assignment. |
| Treatment | Một nhắc trong 24 giờ sau điều kiện, theo kênh/creative cố định. |
| Control | Không nhận nhắc đó, các quy trình khác giữ nguyên. |
| Target | `complete_within_7d`: có ít nhất một hoàn tất hợp lệ trong 7 ngày kể từ đủ điều kiện. |
| Kỳ pilot | 01–30/09/2026; snapshot chốt 10/10/2026 00:00+07. |
| Kỳ rollout dự kiến | 04–31/01/2027, đúng bốn tuần, chưa có actual. |
| Timezone báo cáo | `Asia/Ho_Chi_Minh`; mốc so sánh theo ngày local. |
| Baseline giá trị | Không gửi nhắc cho nhóm future reachable; conversion baseline theo pilot control. |
| Giá trị/chi phí | **VND**; margin trên **lượt hoàn tất tăng thêm**, chi phí liên hệ và triển khai. |
| Giới hạn | Ngân sách triển khai tối đa **120.000.000 VND**, consent, năng lực hệ thống và bảo vệ dữ liệu. |

**Cửa sổ chín của nhãn**: người đủ điều kiện cuối ngày 30/09 có đủ bảy ngày để quan sát tới đầu tháng 10, và thêm thời gian nguồn hoàn tất cập nhật trước cutoff 10/10. Trong thực tế phải kiểm chính xác timestamp `outcome_available_at` và quy tắc timestamp bao gồm/không bao gồm biên `7×24h`.

### 2.2. Tách số đã đo và số dự phóng

| Tham số | Giá trị | Trạng thái | Nguồn hoặc cách xác minh |
|:--|--:|:--|:--|
| Control mẫu pilot | **10.000** users | **Giả định đã quan sát** | Assignment log, dedup user. |
| Control hoàn tất | **3.200** | **Giả định đã quan sát** | Outcome trong cửa sổ 7 ngày, snapshot final. |
| Treatment mẫu pilot | **10.000** | **Giả định đã quan sát** | Assignment log, treatment log/ITT. |
| Treatment hoàn tất | **3.680** | **Giả định đã quan sát** | Cùng contract outcome/snapshot. |
| Người đủ điều kiện mỗi tuần tương lai | **12.000** | **Dự báo/giả định** | Kế hoạch theo cohort đăng ký, kiểm lịch sử/trend. |
| Số tuần triển khai | **4** | **Kế hoạch** | 04–31/01/2027. |
| Tỷ lệ có thể tiếp cận trong kỳ tới | **80%** | **Giả định kịch bản** | Consent, contactability và deliverability. |
| Contribution margin/lượt tăng thêm | **120.000 VND** | **Giả định tài chính** | Unit economics sau chi phí hoàn/biến đổi. |
| Chi phí/liên hệ thành công | **2.000 VND** | **Giả định chi phí biến đổi** | Hóa đơn kênh hoặc vận hành. |
| Chi phí cố định triển khai | **40.000.000 VND** | **Giả định** | Thiết kế, QA, vận hành một lần cho bốn tuần. |
| Hạn mức chi | **120.000.000 VND** | **Ràng buộc quyết định** | Phê duyệt ngân sách. |

**Không có dữ liệu khách thật.** Mọi thông số trên được tạo riêng để dạy phép tính và cách trình bày bất định.

### 2.3. Công thức ngắn nhất

Đặt:

- `N`: số người đủ điều kiện duy nhất trong kỳ.
- `r`: tỷ lệ thuộc nhóm có thể tiếp cận **theo định nghĩa có trước hành động**.
- `N_r=N r`: số người dự kiến nhận được nhắc theo policy.
- `p_0=P(Y(0)=1)`: tỷ lệ hoàn tất nếu không gửi nhắc trên quần thể reachable.
- `p_1=P(Y(1)=1)`: tỷ lệ hoàn tất nếu gửi nhắc trên cùng quần thể.
- `\Delta=p_1-p_0`: **absolute incremental uplift**, đơn vị xác suất.
- `m`: giá trị đóng góp **mỗi lượt hoàn tất tăng thêm**, VND/lượt.
- `c`: chi phí biến đổi mỗi người được liên hệ, VND/người.
- `F`: chi phí cố định toàn kỳ, VND.

Khi không có hiệu ứng lan tỏa và dự kiến mỗi người chỉ là một cơ hội hoàn tất:

\[
\boxed{
\mathrm{IncrementalCompletes}=N r\Delta.
}
\]

\[
\boxed{
\mathrm{ExpectedNetOpportunity}
=N r\Delta m-N rc-F.
}
\]

Đây là **phương trình kỳ vọng** dưới mô hình giả định, không phải công thức chứng minh quan hệ nhân quả từ dữ liệu quan sát. `\Delta` phải đến từ thiết kế nhận diện tác động thích hợp. Với outcome nhị phân, `N r\Delta` có thể **không nguyên** vì đó là **kỳ vọng**, không phải số ticket thật cần đếm.

## 3. Ước lượng tác động tăng thêm từ pilot ngẫu nhiên

### 3.1. Bảng dữ liệu pilot

Giả định người dùng đủ điều kiện và có thể liên hệ được **ngẫu nhiên ở cấp user** trước khi treatment gửi đi; không có contamination, một user chỉ một assignment, outcome 7 ngày giống nhau và đã finalized:

| Nhóm | Randomized users | Hoàn tất trong 7 ngày | Chưa hoàn tất | Tỷ lệ hoàn tất |
|:--|--:|--:|--:|--:|
| **Control** | **10.000** | **3.200** | **6.800** | **32,0%** |
| **Treatment** | **10.000** | **3.680** | **6.320** | **36,8%** |
| **Tổng** | **20.000** | **6.880** | **13.120** | Không dùng tỷ lệ tổng để tính uplift |

\[
\hat p_0=\frac{3200}{10000}=0,320,
\quad
\hat p_1=\frac{3680}{10000}=0,368.
\]

\[
\boxed{
\widehat\Delta=0,368-0,320=0,048
=4,8\ \text{điểm phần trăm}.
}
\]

Tăng tương đối so baseline:

\[
\mathrm{RelativeLift}
=\frac{\widehat\Delta}{\hat p_0}
=\frac{0,048}{0,320}
=0,15=\boxed{15\%}.
\]

**Tuyệt đối không trộn “4,8 điểm phần trăm” với “4,8% relative lift”.** Nếu conversion baseline 32%, 4,8% *relative* chỉ thêm `32\%\times0,048=1,536` điểm phần trăm — khác hẳn kết quả pilot.

### 3.2. Vì sao khác biệt này có thể có ý nghĩa nhân quả?

Trong một thí nghiệm hợp lệ, randomization phân bổ các yếu tố gây nhiễu **theo thiết kế trong kỳ vọng**. Nếu triển khai thực sự đúng ngẫu nhiên và phân tích theo assignment ban đầu (**intention-to-treat, ITT**), `\hat p_1-\hat p_0` ước lượng trung bình tác động của **chính sách assignment nhắc** trên quần thể đủ điều kiện được randomize, với các điều kiện:

1. **Consistency:** treatment/control được định nghĩa đủ cụ thể, không có nhiều phiên bản treatment bị trộn mà không ghi.
2. **No interference:** gửi nhắc cho user A không làm thay đổi xác suất hoàn tất của user B trong phạm vi mục tiêu.
3. **Assignment fidelity:** đúng ngẫu nhiên, không tái phân nhóm dựa vào outcome tương lai.
4. **Outcome parity:** hai nhóm đo cùng sự kiện, cùng cửa sổ, cùng chính sách xử lý trùng/late events.
5. **Attrition:** người mất dấu/bị khóa tài khoản không bị loại khác nhau theo treatment một cách gây sai lệch.
6. **Unit:** assignment đúng cấp user; nếu random theo nhóm/merchant cần standard error theo cluster.

Trong ví dụ, chúng ta **giả định** các điều kiện này đủ phù hợp. Bảng aggregate tự nó **không chứng minh đã randomize**; cần assignment log, SRM, sample eligibility và instrumentation audit trong dự án thật.

### 3.3. Lưu ý reachability và ITT

Pilot giả định random **sau khi xác định eligible+contactable** bằng thông tin trước assignment. Treatment được gửi đúng protocol, control không gửi. Tác động 4,8 điểm phần trăm là tác động policy trên quần thể **đủ tiêu chuẩn để liên hệ**, không phải tác động trên người không consent hoặc không có kênh liên hệ.

Tỷ lệ `r=80%` khi rollout là **ước lượng số người thuộc quần thể mà tác động này có thể áp dụng**, không phải “lọc treatment theo những người mở tin rồi so với control”. Nếu chỉ so treatment users đã click/đọc với toàn bộ control sẽ phá randomization bằng **post-treatment selection**.

## 4. Tính quy mô cơ hội kỳ vọng: từ người đủ điều kiện đến VND ròng

### 4.1. Số người và số lượt tăng thêm

Tương lai bốn tuần, **12.000 người mới đủ điều kiện mỗi tuần** và giả định **không trùng user giữa tuần**:

\[
N=12.000\times4=\boxed{48.000\ \text{người}}.
\]

Reachability giả định `r=0,80`:

\[
N_r=48.000\times0,80
=\boxed{38.400\ \text{người}}.
\]

Nếu không gửi nhắc:

\[
\mathrm{BaselineCompletes}
=38.400\times0,320
=\boxed{12.288}.
\]

Nếu gửi nhắc:

\[
\mathrm{TreatmentCompletes}
=38.400\times0,368
=\boxed{14.131,2}.
\]

Chênh lệch kỳ vọng:

\[
\mathrm{IncrementalCompletes}
=38.400\times0,048
=\boxed{1.843,2\ \text{lượt}}.
\]

**1.843,2 là kỳ vọng**, không phải dự báo chắc chắn có “0,2 người”. Có thể trình bày “khoảng **1.843 lượt tăng thêm trong kỳ vọng**” và giữ độ chính xác đầy đủ trong các phép tính trung gian.

### 4.2. Biên lợi nhuận, chi phí và kết quả ròng

`m=120.000` VND/lượt tăng thêm:

\[
\mathrm{IncrementalContribution}
=1.843,2\times120.000
=\boxed{221.184.000\ \mathrm{VND}}.
\]

Chi phí liên hệ:

\[
\mathrm{VariableCost}
=38.400\times2.000
=\boxed{76.800.000\ \mathrm{VND}}.
\]

Chi phí cố định: `F=40.000.000` VND. Tổng chi:

\[
\mathrm{TotalSpend}
=76.800.000+40.000.000
=\boxed{116.800.000\ \mathrm{VND}}.
\]

Net opportunity:

\[
\boxed{
\begin{aligned}
\widehat V
&=221.184.000-76.800.000-40.000.000\\
&=\mathbf{104.384.000\ VND}.
\end{aligned}
}
\]

Đây là **giá trị đóng góp ròng tăng thêm kỳ vọng**, không phải doanh thu gross, dòng tiền chắc nhận hoặc lợi nhuận kế toán được kiểm toán. Chi phí và margin đều là **giả định tài chính chưa được xác thực**, không tự suy ra từ số lượng chuyển đổi.

### 4.3. Bảng đơn vị giúp tránh nhầm hàng nghìn/lượt/người

| Khoản | Phép tính | Kết quả và đơn vị |
|:--|:--|--:|
| Tổng người đủ điều kiện | 12.000 × 4 | **48.000 người** |
| Người có thể tiếp cận | 48.000 × 80% | **38.400 người** |
| Uplift tuyệt đối ước lượng | 36,8%−32,0% | **+4,8 điểm phần trăm** |
| Lượt hoàn tất tăng thêm kỳ vọng | 38.400 × 0,048 | **1.843,2 lượt** |
| Giá trị đóng góp tăng thêm | 1.843,2 × 120.000 | **221.184.000 VND** |
| Chi phí liên hệ | 38.400 × 2.000 | **76.800.000 VND** |
| Chi phí cố định | Giả định | **40.000.000 VND** |
| **Tổng chi** | Biến đổi+cố định | **116.800.000 VND** |
| **Net opportunity** | Giá trị tăng thêm−tổng chi | **104.384.000 VND** |

### 4.4. Điều gì sẽ xảy ra nếu dùng doanh thu của toàn bộ nhóm treatment?

Tổng hoàn tất **sau treatment** kỳ vọng là `38.400\times36,8\%=14.131,2`. Nhân con số này với 120.000 VND sẽ tạo **1.695.744.000 VND**, nhưng phần lớn (12.288 lượt) được dự kiến hoàn tất **ngay cả khi không nhắc**.

Chỉ **1.843,2 lượt tăng thêm** mới được dùng trong `N_r\Delta m`. Đây là khác biệt giữa:

- **Gross outcomes** của nhóm treatment;
- **Incremental outcomes** do thay đổi policy;
- **Incremental contribution net of cost** để ra quyết định.

Nên tránh gọi mọi lượt hoàn tất của nhóm treatment là “doanh thu chiến dịch tạo thêm” nếu không có counterfactual.

## 5. Khoảng tin cậy của tác động: phần bất định đến từ mẫu thử

### 5.1. Một số điểm ước lượng không đủ

Trong thí nghiệm, `\hat\Delta=4,8` điểm phần trăm là một ước lượng từ **hai mẫu hữu hạn**. Nếu lặp lại randomization và thu thập outcome trong điều kiện tương tự, ước lượng có thể đổi vì **dao động lấy mẫu**. Dùng khoảng tin cậy để nêu **độ chính xác thống kê**, không để trang trí một điểm dự báo.

Với hai nhóm độc lập, outcomes nhị phân ở cấp user, chưa có cluster dependence và không điều chỉnh covariates:

\[
\widehat{\operatorname{SE}}(\hat\Delta)
=\sqrt{
\frac{\hat p_1(1-\hat p_1)}{n_1}
+
\frac{\hat p_0(1-\hat p_0)}{n_0}
}.
\]

Thay `n_1=n_0=10.000`:

\[
\begin{aligned}
\hat p_0(1-\hat p_0)&=0,320\times0,680=0,217600,\\
\hat p_1(1-\hat p_1)&=0,368\times0,632=0,232576,\\
\widehat{\operatorname{SE}}
&=\sqrt{\frac{0,217600+0,232576}{10.000}}\\
&=\sqrt{0,0000450176}
\approx\boxed{0,0067095}.
\end{aligned}
\]

Một **khoảng tin cậy hai phía 95% theo xấp xỉ chuẩn/Wald**:

\[
\hat\Delta\pm z_{0,975}\operatorname{SE}
=0,048\pm1,96\times0,0067095.
\]

\[
\boxed{
CI_{95\%}(\Delta)
\approx[0,034849;\ 0,061151]
=[3,485;\ 6,115]\ \text{điểm phần trăm}.
}
\]

Đây là **normal-approximation interval** cho chênh tỷ lệ; với n lớn và tỷ lệ xa 0/1 như ví dụ, nó là một bài tập phù hợp. Trong thực tế có thể dùng **Newcombe score interval**, bootstrap phù hợp ngẫu nhiên hóa hay phương pháp inferential đã định trước, đặc biệt nếu mẫu nhỏ, kết cục hiếm, cluster, covariates hoặc sequential looks.

### 5.2. Phải diễn giải 95% đúng nghĩa

Khoảng tin cậy frequentist có nghĩa: nếu lặp lại quy trình lấy mẫu/ngẫu nhiên hóa và dựng khoảng theo một phương pháp phù hợp nhiều lần, **khoảng 95% các khoảng như vậy** sẽ chứa tham số tác động thật trong bối cảnh giả định.

**Không** nói “xác suất 95% tác động thật nằm trong khoảng đã tính” như một xác suất hậu nghiệm, trừ khi dùng **mô hình Bayesian** với posterior phù hợp. Cũng **không** nói “95% người dùng được nhắc sẽ cải thiện trong khoảng 3,485–6,115 điểm phần trăm”; đây là khoảng cho **average treatment effect**, không phải tác động của từng người.

Với `CI` này, mốc `\Delta=0` nằm ngoài khoảng theo **phương pháp cụ thể**, nhưng đó **không đủ** để bảo đảm chương trình rollout sẽ tạo lợi nhuận ròng: còn margin, chi phí, reach, transferability và operational constraints.

### 5.3. Uplift âm, bằng 0 hay dương đều phải được phép trong mô hình

Không mặc định treatment luôn giúp. Một khoảng tin cậy có thể chứa số 0 hoặc âm. Khi đó:

- Không ép cận dưới thành 0 để khiến business case hấp dẫn hơn.
- Không chuyển cận dưới âm thành “0 thêm người” mà không nói đây là **clipped scenario**.
- Có thể có hiệu ứng dị biệt: trung bình dương nhưng một phân khúc có hiệu ứng âm.
- Việc thay message/creative/cadence có thể biến treatment thành **phiên bản khác**, tác động cũ không tự áp dụng.

Phần tiếp theo **chỉ truyền khoảng uplift** sang quy mô và giá trị ròng **trong điều kiện giả định N, r, m, c, F là cố định**, không phải mô hình bất định đầy đủ.

## 6. Lan truyền khoảng uplift sang cơ hội — và nói rõ cái chưa được tính

### 6.1. Khoảng số lượt tăng thêm có điều kiện

Giữ `N_r=38.400` như một con số không sai số:

\[
\widehat{\mathrm{Extra}}_{\rm low}
=38.400\times0,03484935
\approx\boxed{1.338,22}.
\]

\[
\widehat{\mathrm{Extra}}_{\rm high}
=38.400\times0,06115065
\approx\boxed{2.348,18}.
\]

| Đại lượng | Cận thấp từ CI uplift | Điểm giữa | Cận cao từ CI uplift |
|:--|--:|--:|--:|
| Uplift (điểm %) | **3,485** | **4,800** | **6,115** |
| Lượt hoàn tất tăng thêm kỳ vọng | **~1.338,22** | **1.843,20** | **~2.348,18** |
| Contribution tăng thêm (VND) | **~160.585.802** | **221.184.000** | **~281.782.198** |
| Tổng chi giả định (VND) | **116.800.000** | **116.800.000** | **116.800.000** |
| **Net projection (VND)** | **~43.785.802** | **104.384.000** | **~164.982.198** |

\[
\begin{aligned}
\hat V_{\rm low}
&=38.400\times0,03484935\times120.000
-116.800.000\\
&\approx\boxed{43.785.802\ \mathrm{VND}},\\
\hat V_{\rm high}
&=38.400\times0,06115065\times120.000
-116.800.000\\
&\approx\boxed{164.982.198\ \mathrm{VND}}.
\end{aligned}
\]

**Đặt tên đúng:** đây là **dải cơ hội suy từ khoảng tin cậy uplift của pilot**, *có điều kiện* trên `N_r=38.400`, `m=120.000`, `c=2.000` và `F=40.000.000` **không đổi**, **không phải** khoảng dự báo 95% tổng lợi nhuận thực tế của chiến dịch tương lai.

### 6.2. Đặc biệt không nhầm ba loại bất định

| Nhóm bất định | Ví dụ | Cách phản ánh |
|:--|:--|:--|
| **Sampling/statistical** | Uplift 4,8 điểm % ước lượng từ 20.000 người pilot. | CI, standard error, bootstrap/randomization inference. |
| **Forecast/parameter** | Kỳ tới có thực 48.000 eligible và reach 80%? | Forecast interval, calibration, sensitivity của `N,r`. |
| **Model/structural/transfer** | Uplift tháng 9 có áp dụng cho tháng 1, kênh/creative khác không? | Kiểm dị biệt, out-of-time pilot, assumptions, thử nghiệm tiếp. |
| **Operational/cost** | Cost mỗi lượt nhắc, chi phí fixed, rate trả tiền, refund, năng lực đội. | Unit economics QA, cost scenarios, budget/guardrails. |
| **Measurement/data** | Dedupe sai, nhãn 7 ngày chưa mature, delayed outcomes. | Data reconciliation, source watermark, QA nhãn. |
| **Causal/identification** | Pilot không thực sự random hoặc đã lọc theo mở tin. | Audit assignment, SRM, ITT, causal checks. |

**CI hẹp không cứu được giả định sai.** Một thí nghiệm với hàng triệu người vẫn có thể ước lượng rất chính xác **một tác động không chuyển sang thị trường hoặc treatment mới**.

### 6.3. Khoảng tin cậy không phải “best case/worst case”

Cận `3,485` và `6,115` điểm phần trăm là **biên thống kê** theo một phương pháp; chúng không bao trùm mọi khả năng (thay đổi thị trường, hệ thống sập, mất consent, chi phí tăng). Một **stress case** có thể âm hơn nhiều dù pilot CI chưa chạm 0; đó là vì nó thay đổi **các giả định khác**, chứ không phải vì interval bị tính sai.

Không tùy tiện gắn xác suất 5% cho cận dưới, 90% cho trung tâm và 5% cho cận cao rồi gọi là phân phối lợi nhuận nếu chưa có mô hình dự báo/posterior hợp lệ.

## 7. Phân tích kịch bản: độ bất định trong giả định kinh doanh

### 7.1. Ba kịch bản minh họa, không gán xác suất

Cùng `N=48.000`, giả sử các bộ tham số sau để nhìn độ nhạy. Các giá trị **đều là giả định**, không phải quantiles được học từ dữ liệu:

| Tham số | **Bất lợi** | **Cơ sở** | **Thuận lợi** |
|:--|--:|--:|--:|
| Tỷ lệ reachable `r` | **65%** | **80%** | **90%** |
| Uplift tuyệt đối `\Delta` | **2,5 điểm %** | **4,8 điểm %** | **6,5 điểm %** |
| Margin/lượt tăng thêm `m` | **90.000 VND** | **120.000 VND** | **150.000 VND** |
| Chi phí/người liên hệ `c` | **2.500 VND** | **2.000 VND** | **1.500 VND** |
| Fixed cost `F` | **40.000.000 VND** | **40.000.000 VND** | **35.000.000 VND** |
| Ngân sách tối đa | **120.000.000 VND** | **120.000.000 VND** | **120.000.000 VND** |

**Các thay đổi đồng thời** có thể là stress test, nhưng không được tự gọi là phân phối xác suất. Đặc biệt 6,5 điểm % là một giả định thuận lợi **nằm trên cận CI 6,115 điểm % của pilot**; nó không phải cận trên CI.

### 7.2. Số người, giá trị và chi phí của từng kịch bản

| Đại lượng | Bất lợi | Cơ sở | Thuận lợi |
|:--|--:|--:|--:|
| Reachable users | **31.200** | **38.400** | **43.200** |
| Lượt tăng thêm kỳ vọng | **780** | **1.843,2** | **2.808** |
| Contribution tăng thêm | **70,2 triệu** | **221,184 triệu** | **421,2 triệu** |
| Chi phí biến đổi | **78,0 triệu** | **76,8 triệu** | **64,8 triệu** |
| Chi phí cố định | **40,0 triệu** | **40,0 triệu** | **35,0 triệu** |
| **Tổng chi** | **118,0 triệu** | **116,8 triệu** | **99,8 triệu** |
| **Net opportunity** | **−47,8 triệu VND** | **+104,384 triệu VND** | **+321,4 triệu VND** |
| Trong budget 120 triệu? | **Có** | **Có** | **Có** |

Ví dụ bất lợi:

\[
\begin{aligned}
N_r&=48.000\times0,65=31.200,\\
\mathrm{Extra}&=31.200\times0,025=780,\\
\mathrm{Value}&=780\times90.000=70.200.000,\\
\mathrm{Spend}&=31.200\times2.500+40.000.000=118.000.000,\\
\mathrm{Net}&=70.200.000-118.000.000
=\boxed{-47.800.000\ \mathrm{VND}}.
\end{aligned}
\]

**Không kết luận xác suất thua lỗ là một phần ba** từ ba kịch bản. Chúng là ba **tổ hợp giả định để stress**, không có trọng số xác suất, và có thể bỏ sót trạng thái thị trường thật.

### 7.3. Nếu reach thấp nhưng uplift tốt, cần hiểu cost biến đổi

Ở contract này, phí `2.000` VND chỉ trả **khi liên hệ thành công**; do đó nếu reach thấp thì **cả contribution lẫn variable contact cost** giảm, còn chi phí fixed không đổi. Nếu thực tế có phí **mỗi lần thử liên hệ kể cả thất bại**, công thức phải thêm `N_{\rm attempt}\times c_{\rm attempt}`.

Tương tự, nếu người dùng được nhắc lặp nhiều lần, `c` phải là chi phí **theo policy contact thực**, không tự lấy phí của một message nhân một user.

### 7.4. Phân tích đơn biến để thấy điều gì nhạy nhất

Giữ bốn tham số khác cố định tại mức cơ sở:

\[
V(N,r,\Delta,m,c,F)=Nr(\Delta m-c)-F.
\]

Các đạo hàm cục bộ:

\[
\frac{\partial V}{\partial\Delta}=Nrm,
\quad
\frac{\partial V}{\partial r}=N(\Delta m-c),
\quad
\frac{\partial V}{\partial m}=Nr\Delta,
\]

\[
\frac{\partial V}{\partial c}=-Nr,
\quad
\frac{\partial V}{\partial F}=-1.
\]

Với điểm cơ sở:

- Uplift thay đổi **+1 điểm phần trăm** (`+0,01`) làm net thay đổi `38.400\times120.000\times0,01=\boxed{46.080.000}` VND nếu tất cả tham số khác cố định.
- Margin tăng **+10.000 VND/lượt** làm net tăng `1.843,2\times10.000=\boxed{18.432.000}` VND.
- Chi phí liên hệ tăng **+500 VND/user** làm net giảm `38.400\times500=\boxed{19.200.000}` VND.
- Fixed cost tăng **+10.000.000 VND** làm net giảm đúng **10 triệu VND**.
- Reach tăng **+10 điểm phần trăm** (`+0,10`) làm net tăng `48.000\times0,10\times(0,048\times120.000-2.000)=\boxed{18.048.000}` VND.

Đây là **độ nhạy toán học trong mô hình**, không phải đo tác động nhân quả của việc “tăng reach” hay “tăng margin”; thực tế các tham số có thể **tương quan** (mở rộng reach sang nhóm khó có thể làm uplift giảm).

## 8. Điểm hòa vốn, ROI có định nghĩa và ràng buộc ngân sách

### 8.1. Uplift phải cao đến đâu để hòa vốn?

Đặt `V=0` và giữ `N_r,m,c,F` cố định:

\[
\Delta_{\rm BE}
=\frac{N_rc+F}{N_rm}
=\frac{116.800.000}{38.400\times120.000}
\approx0,0253472.
\]

\[
\boxed{\Delta_{\rm BE}\approx2,535\ \text{điểm phần trăm}.}
\]

Điểm ước lượng pilot `4,8` điểm %, và thậm chí cận thấp CI **3,485 điểm %**, đều lớn hơn điểm hòa vốn **trong bộ giả định cố định này**. Nhưng kịch bản bất lợi ở mục 7 vẫn âm vì **margin, reach, cost và uplift cùng đổi**. Không dùng kết luận thống kê “đã vượt hòa vốn” để phủ nhận rủi ro chuyển giao.

### 8.2. Những ngưỡng hòa vốn khác

Nếu giữ `\Delta=0,048` và các giả định cơ sở:

**Margin/lượt tăng thêm tối thiểu**:

\[
m_{\rm BE}
=\frac{116.800.000}{38.400\times0,048}
\approx\boxed{63.368\ \mathrm{VND/lượt}}.
\]

**Chi phí liên hệ tối đa** để hòa vốn, giữ fixed cost:

\[
c_{\rm max,BE}
=\Delta m-\frac{F}{N_r}
=0,048\times120.000-\frac{40.000.000}{38.400}
\approx\boxed{4.718\ \mathrm{VND/người}}.
\]

**Reachability tối thiểu** để hòa vốn khi `N=48.000`:

\[
r_{\rm BE}
=\frac{F}{N(\Delta m-c)}
=\frac{40.000.000}{48.000(0,048\times120.000-2.000)}
\approx\boxed{22,16\%}.
\]

Ngưỡng reach này **chỉ đúng** nếu `\Delta` và `m` không suy giảm khi tiếp cận nhiều nhóm hơn, phí cố định giữ nguyên và mỗi người đủ điều kiện chỉ xuất hiện một lần. Nếu danh sách reachable có chất lượng khác với pilot, ngưỡng tính toán không phải bảo đảm.

### 8.3. ROI cần gọi đúng phép chia

Nếu định nghĩa **net return on incremental spend** của riêng chiến dịch:

\[
\mathrm{NetReturnRatio}
=\frac{\mathrm{IncrementalContribution}-\mathrm{Spend}}{\mathrm{Spend}}
=\frac{104.384.000}{116.800.000}
\approx\boxed{89,37\%}.
\]

Với định nghĩa **gross contribution / incremental spend**, tỷ lệ là:

\[
\frac{221.184.000}{116.800.000}\approx1,894.
\]

Hai metric **không giống nhau**. Không ghi “ROI 1,89×” mà không nêu nó là gross contribution/spend; và không áp dụng ROI này cho toàn doanh nghiệp, vì đây chỉ là **dự phóng ròng tăng thêm cho một chính sách**.

### 8.4. Ngân sách giới hạn cơ hội có thể triển khai

Ngân sách giả định `B=120.000.000` VND. Theo mức cơ sở:

\[
\mathrm{Spend}=116.800.000\le120.000.000.
\]

Headroom chỉ còn:

\[
120.000.000-116.800.000=\boxed{3.200.000\ \mathrm{VND}}.
\]

Nếu ngân sách được duyệt giảm còn **100 triệu VND** mà fixed cost vẫn **40 triệu** và cost/user **2.000**:

\[
N_{r,\max}
=\left\lfloor\frac{100.000.000-40.000.000}{2.000}\right\rfloor
=\boxed{30.000\ \text{người}}.
\]

Giả sử có thể chọn **30.000 người đại diện** từ reachable cohort mà giữ nguyên uplift/margin:

\[
\mathrm{Extra}=30.000\times0,048=\boxed{1.440}.
\]

\[
V=1.440\times120.000-100.000.000
=\boxed{72.800.000\ \mathrm{VND}}.
\]

**Không** tiếp tục dùng cơ hội trên 38.400 người nếu ngân sách chỉ cho phép 30.000. Nếu phải ưu tiên nhóm nhỏ hơn, tác động có thể khác; cần evidence về **heterogeneous treatment effect**, consent, fairness và thực thi, không giả mọi 30.000 người có uplift giống nhau.

## 9. Tách kích thước quần thể khỏi khả năng hiện thực hóa

### 9.1. “12.000 mỗi tuần” cần một dữ liệu nguồn rõ ràng

Một forecast về số người đủ điều kiện phải có **mẫu số và cơ chế tạo cohort**, không thể lấy lượt xem trang hoặc số sự kiện rồi gọi là số người:

```text
Population: tất cả user duy nhất trở nên eligible trong tuần.
Eligibility event: bắt đầu nhưng chưa hoàn tất đăng ký,
                   consent và chính sách đạt điều kiện.
Cohort key: FIRST eligible_at của user theo policy.
Time zone: Asia/Ho_Chi_Minh.
Future horizon: 4 tuần 04–31/01/2027.
Forecast: 12.000 user mới/tuần.
Assumption: không có user xuất hiện ở nhiều tuần,
            và không có churn eligibility/re-entry làm trùng.
```

Nếu một user rơi vào cohort eligible tuần 1 và lại đủ điều kiện tuần 2, cần chính sách **first occurrence**, hoặc định nghĩa rõ đây là **user-weeks** chứ không phải unique users. Không được nhân `12.000×4` và tuyên bố 48.000 **người duy nhất** nếu số 12.000 thực ra là user-week exposures.

### 9.2. Phân rã reachability một cách kiểm chứng được

Một phân rã có thể là:

\[
r=
P(\text{eligible consent}\mid \text{eligible})
\times
P(\text{contactable}\mid\text{eligible consent})
\times
P(\text{delivery}\mid\text{contactable}).
\]

Nhưng chỉ nhân các xác suất có điều kiện đúng **theo thứ tự và cùng population**. Ví dụ:

```text
100% eligible:
  90% còn consent hợp lệ;
  95% contactable nếu đã consent;
  93,57% delivery nếu contactable.

Reach ≈ 0,90×0,95×0,9357 ≈ 80,00%.
```

Đây là **một ví dụ phân rã giả định** để giải thích `r=80%`, không phải số đã quan sát. Nếu các yếu tố phụ thuộc nhau, nhân tỷ lệ biên tùy tiện sẽ sai; cần đếm cùng một funnel cohort hoặc xác suất có điều kiện được đo đúng.

### 9.3. Không dùng reach của treatment sau khi randomize để chọn người “hiệu quả”

Giả sử sau randomization, chỉ những người trong nhóm treatment **mở message** mới được đánh dấu “đã tiếp cận”. Nếu đem conversion của những người đã mở message so với **mọi control users**, các nhóm không còn được random đối xứng: hành vi mở liên quan mức quan tâm sẵn có.

Nếu muốn “effect among compliers”, cần một **estimand khác** với giả định/thiết kế phù hợp, ví dụ instrumental variables dưới các điều kiện nghiêm ngặt. Bài này không ước lượng estimand đó: ta dùng **ITT trên quần thể được xác định contactable trước assignment**, và `r` dùng để quy mô hóa sang một quần thể tương lai có cùng eligibility.

### 9.4. Khi có nhiều phân khúc, cộng tác động có trọng số

Nếu hai phân khúc `g` có reach, effect, margin và cost khác nhau:

\[
V=\sum_g N_g r_g(\Delta_g m_g-c_g)-F.
\]

**Không** lấy trung bình đơn giản `(\Delta_A+\Delta_B)/2` nếu số người khác nhau; cũng không lấy uplift của nhóm nhỏ rồi nhân toàn population.

Ví dụ minh họa **độc lập với bộ số chính**:

| Phân khúc | Eligible | Reach | Uplift | Reached | Extra completes |
|:--|--:|--:|--:|--:|--:|
| **A** | 6.000 | 90% | 2 điểm % | 5.400 | **108** |
| **B** | 4.000 | 50% | 6 điểm % | 2.000 | **120** |
| **Tổng** | 10.000 | — | — | **7.400** | **228** |

Uplift **trên reached** khi gộp theo population:

\[
\frac{228}{7400}\approx\boxed{3,081\ \text{điểm phần trăm}},
\]

**không phải** trung bình số học 4 điểm phần trăm. Tuy nhiên nếu `\Delta_A,\Delta_B` là ước lượng chưa được thiết kế đủ power theo phân khúc, báo sai số/CI và tránh diễn giải subgroup discovery sau nhiều phép thử như kết quả đã xác nhận.

### 9.5. Chỉ tiêu forecast và chỉ tiêu opportunity có sai số khác nhau

Độ chính xác `N=48.000` có thể được backtest bằng MAE/MAPE thích hợp với weekly cohort counts. Độ chính xác `r=80%` cần đo calibration/delivery theo consent và kênh. Độ chính xác `\Delta` cần thử nghiệm/causal inference. Độ đúng `m,c,F` đến từ tài chính/vận hành. Những thành phần này có **nguồn chứng cứ, dữ liệu và cách QA khác nhau**:

| Đầu vào | Bằng chứng tốt hơn | Không nên dùng một mình |
|:--|:--|:--|
| Eligible users | Rolling cohort counts, unique-user QA, seasonal forecast | Số pageviews. |
| Reachability | Consent/delivery logs theo channel/role | Tỷ lệ mở tin của treatment sau assignment. |
| Incremental effect | Randomized pilot với outcome đủ chín; causal design hợp lệ | Pre/post conversion không control. |
| Margin | Finance reconciliation theo incremental conversions, refund/chargeback | Gross order value nếu còn chi phí/hoàn tiền. |
| Contact cost | Invoice, platform cost, retry cost, operations | Giá niêm yết chưa tính failure/retry. |
| Fixed cost | Ước tính triển khai được phê duyệt | Bỏ qua chi phí vì “đội đã có người”. |
| Rollout constraint | Budget/capacity/consent policy | Giả sử tiếp cận 100% mọi người. |

## 10. Kiểm chứng nhân quả và khả năng chuyển kết quả pilot sang rollout

### 10.1. Evidence ladder: khuyến nghị mạnh đến đâu?

| Loại bằng chứng | Có thể kết luận | Không nên kết luận |
|:--|:--|:--|
| Mô tả tương quan | Hai nhóm có conversion khác nhau trong mẫu. | Nhắc làm conversion tăng. |
| Pre/post | Conversion thay đổi sau thời điểm triển khai. | Thay đổi do chiến dịch, nếu có seasonality/confounding. |
| Đối chứng quan sát với giả định | Effect estimate trong phạm vi giả định exchangeability/positivity/consistency. | Tự khẳng định không còn confounder chưa đo. |
| Randomized pilot hợp lệ | ITT/ATE cho **đối tượng và treatment được randomize**, kèm CI. | Tự đảm bảo áp dụng cho nhóm/kỳ khác. |
| Out-of-time/replicated trials | Bằng chứng chuyển giao mạnh hơn, phát hiện dị biệt. | Đảm bảo không có shock mới. |
| Theo dõi rollout có holdout | Cập nhật tác động và hiệu ứng thực thi trên population mới. | Tự đồng nhất raw conversion với incremental causal effect. |

Trình bày khuyến nghị nên nêu **mức bằng chứng** rõ: “ước lượng dựa pilot ngẫu nhiên giả định, có điều kiện trên tính tương đương quần thể và treatment”, không dùng từ “đã chứng minh vĩnh viễn”.

### 10.2. Randomized assignment audit

Một checklist thực nghiệm trước khi tin `+4,8` điểm phần trăm:

1. Xác minh **assignment logs** có đúng `n_0=n_1=10.000`, cùng cửa sổ, không duplicate IDs.
2. Kiểm **Sample Ratio Mismatch (SRM)** theo xác suất ngẫu nhiên đã định trước; không chỉ nhìn 50/50 ở bảng tổng nếu có split theo ngày/kênh.
3. Kiểm trước-treatment covariates, eligibility/consent và logging parity.
4. Cùng định nghĩa outcome **7 ngày** và cùng `available_at cutoff`, cả hai nhóm đủ mature.
5. Phân tích theo **assigned arm (ITT)**; không chỉ giữ treatment users đã đọc/nhấp.
6. Lưu can thiệp khác diễn ra đồng thời; tránh cross-group contamination.
7. Chốt một primary metric, kế hoạch multiple testing và stopping rule trước khi xem kết quả.
8. Nếu có cluster/shared device/merchant, tính sự phụ thuộc và standard error phù hợp.
9. Bảo vệ PII và quyền consent trong toàn bộ pilot, không đưa raw user identifiers vào tài liệu báo cáo.
10. Giải thích attrition, delivery failures, reactivation và out-of-scope cases thay vì loại ngầm.

Trong bài số chỉ là **giả định pilot đã đủ điều kiện**, chưa thay thế các bước kiểm này.

### 10.3. Cơ chế có thể làm uplift tháng 1 thấp hơn tháng 9

- **Seasonality:** nhu cầu, nguồn người dùng, hành vi trong tháng 1 khác tháng 9.
- **Channel/creative drift:** delivery provider, nội dung, cadence khác pilot.
- **Saturation:** nhóm dễ chuyển đổi được ưu tiên từ trước; còn lại khó hơn.
- **Capacity:** nhiều lượt hoàn tất hơn tạo tải cho bộ phận duyệt/CS, có thể giảm chất lượng.
- **Interference:** người dùng giới thiệu nhau, chia sẻ mã, spam complaints/opt-outs.
- **Discount/cannibalization:** message thúc đẩy kết quả đo sớm hơn nhưng không làm tăng tổng giá trị dài hạn.
- **Measurement drift:** event name/identity stitching/attribution window thay đổi.
- **External environment:** giá, chính sách sản phẩm, đối thủ, ngày nghỉ hoặc outage.

Một CI pilot hẹp **không lượng hóa** đầy đủ các rủi ro này. Với cơ hội lớn và chi phí cố định đáng kể, **rollout có random holdout** hoặc canary có mẫu phù hợp giúp cập nhật evidence và hạn chế quyết định dựa hoàn toàn trên extrapolation.

### 10.4. Chuyển đổi tăng thêm chưa chắc đồng nghĩa giá trị tăng thêm

Giả sử nhắc chỉ làm người dùng hoàn tất **sớm hơn vài ngày**, nhưng tổng số hoàn tất sau 30 ngày không đổi. Khi đó uplift ở outcome **7 ngày** có thể dương, song incremental value dài hạn thấp hơn nhiều.

Để dự phóng `m=120.000`, nên kiểm:

- Outcome 7 ngày có tương quan với **incremental retained paid activation** hay không;
- Refund/chargeback/churn sau 7 ngày;
- Các chi phí biến đổi phát sinh trên **mọi** người được treatment, không chỉ incremental converters;
- Khách có nhận ưu đãi làm giảm margin trên các giao dịch vốn đã xảy ra không;
- Chi phí lâu dài: complaints, unsubscribe, spam risk, support escalations;
- Sự phù hợp giữa giá trị tài chính theo **cohort và attribution policy**.

Nếu treatment giảm margin của **baseline conversions**, mô hình giá trị đơn giản `Nr\Delta m` **chưa đủ**. Có thể chuyển sang mô hình:

\[
V=Nr\Big(E[\mathrm{contribution}(1)]
-E[\mathrm{contribution}(0)]-c\Big)-F
\]

và ước lượng trực tiếp **incremental contribution** theo randomization, nếu có dữ liệu đủ trưởng thành.

## 11. Kỷ luật dữ liệu và thời gian khi tính quy mô cơ hội

### 11.1. Dữ liệu nào được phép biết tại thời điểm khuyến nghị?

Với kế hoạch dự kiến chốt **15/12/2026**, hãy tách:

```text
Pilot events Sep 2026 → outcome 7d → finalized by 10/10.
Historical weekly cohorts through 14/12 → forecast for Jan 2027.
Assumptions about reach/cost/margin approved by 15/12.
Recommendation finalized 15/12.
Actual rollout Jan 2027 → CHƯA TỒN TẠI lúc khuyến nghị.
```

Không dùng các order/chuyển đổi xảy ra **trong tháng 1/2027** để “giải thích” lý do nên triển khai đã ra ngày 15/12/2026. Khi backtest, chỉ dùng feature/metric `available_at≤decision_at`; sự kiện lịch sử có `event_at` cũ nhưng ingest sau deadline không được lén đưa vào snapshot trước.

### 11.2. Grain và chuỗi phép join

| Nguồn | Grain | Kiểm tra |
|:--|:--|:--|
| `eligibility_log` | Một user × lần đủ điều kiện có policy version. | Chọn first eligible hoặc user-week đúng định nghĩa. |
| `assignment_log` | Một user × pilot, arm cố định. | 1 assignment/user, SRM, no post-treatment edits. |
| `delivery_log` | Có thể nhiều attempts/user. | Không join 1:N rồi nhân conversion; aggregate trước. |
| `conversion_events` | Có thể nhiều complete events/user. | Distinct user trong cửa sổ 7 ngày, event dedup. |
| `financial_events` | Theo giao dịch/refund/fee. | Aggregate về đúng user/outcome và margin as-of. |
| `reachability_forecast` | Kênh × cohort × period. | Tổng forecast không đếm trùng user giữa kênh. |

Một lỗi phổ biến là:

```text
assignment (1 row/user)
  JOIN delivery_attempts (3 rows/user)
  JOIN conversion_events (2 rows/user)
→ 6 rows/user
→ COUNT(conversion) thổi phồng 6 lần nếu không group/dedup.
```

Vì vậy, **aggregate ở user-level/assignment-level trước**, kiểm unique keys và then sum. Đừng lấy số dòng join làm số người.

### 11.3. Missing label, delayed outcome và censoring

Giả sử một user mới đủ điều kiện cách snapshot **2 ngày**. Không thấy conversion chưa có nghĩa họ **không chuyển đổi trong 7 ngày**, bởi window chưa chín. Nếu tính họ là 0 quá sớm:

- Conversion rate bị hạ giả.
- Nếu hai nhóm có tốc độ ghi sự kiện khác nhau, treatment effect bị bias.
- Dải CI dựa n 10.000/arm bị đánh giá quá tự tin nếu thực ra một phần outcome unknown.

Chính sách cần xác định:

1. Eligible cohort đủ `7×24h` và buffer ingest trước snapshot;
2. Một user chỉ ở một arm, một outcome nhị phân trong window;
3. Data quality status `FINAL` hoặc `PROVISIONAL` rõ;
4. Source watermark, late-arrival policy và restatement;
5. Cùng điều kiện maturity ở treatment/control;
6. Không loại các user “dữ liệu xấu” theo thông tin xuất hiện **sau treatment** nếu gây selection bias.

### 11.4. Giá trị ngoại suy cần có provenance

Một assumption registry tối thiểu:

```text
assumption_id        : A_REACH_2027JAN
name                 : Reachable share of future eligible users
value                : 0.80
unit                 : fraction of unique eligible users
valid_for            : Jan 04–31, 2027
source               : planned estimate / validated telemetry
owner                : CRM operations
approved_at          : before recommendation decision
evidence_version     : source snapshot ID
sensitivity          : 0.65–0.90, nonprobabilistic scenarios
review_trigger       : delivery/consent rate deviates
```

Với margin và cost cũng nên có fields tương tự: **ngày hiệu lực, currency, có VAT hay chưa, refunds đã trừ hay chưa, fixed vs variable, áp dụng cho ai**.

Không lưu “80%” trong slide mà không thể tìm logic hoặc owner: đó là **ý kiến chưa có provenance**, không phải một thông số đã được kiểm chứng.

## 12. Đưa ra khuyến nghị có điều kiện, không bán một con số chắc chắn

### 12.1. Khung câu trình bày cho người quyết định

Một đề xuất tốt gồm bảy phần:

1. **Decision:** nên thử/mở rộng/tạm dừng chính sách nào, đối với ai và khi nào?
2. **Evidence:** dữ liệu đã quan sát gì, thiết kế ước lượng effect có đáng tin không?
3. **Opportunity sizing:** mẫu số, reach, uplift, margin, cost và phép tính.
4. **Uncertainty:** CI sampling, scenario của forecast/cost/transfer, những yếu tố không định lượng.
5. **Constraints:** budget, capacity, consent, fairness, service guardrails.
6. **Alternatives:** không làm, rollout từng phần, thu thập bằng chứng thêm.
7. **Next measurement:** ai đo, mốc nào xem lại, trigger nào thay quyết định?

Không được gộp “expected value” với “business promise”. Cách diễn đạt phù hợp là:

> “Theo pilot và các giả định đã nêu, net opportunity **ước tính khoảng 104,4 triệu VND** trong bốn tuần. Khoảng thống kê của uplift, khi giữ nguyên các giả định còn lại, tương ứng **43,8–165,0 triệu VND**. Stress case đồng thời giảm reach/uplift/margin và tăng cost cho net **−47,8 triệu VND**. Vì vậy đề xuất triển khai có kiểm soát và giữ holdout để đo tác động trên quần thể tháng 1, kèm cổng dừng về cost/consent và chất lượng đầu ra.”

### 12.2. Một câu trả lời “nên triển khai?” có thể là có điều kiện

Trong bộ số cơ sở:

- Net kỳ vọng dương, và cận thấp **theo CI uplift cố định tham số** cũng dương.
- Spend **116,8 triệu VND** vừa dưới ngân sách **120 triệu VND**.
- Rủi ro business scenario vẫn có **net âm**; budget headroom chỉ **3,2 triệu VND**.
- Pilot diễn ra **tháng 9**, kế hoạch rollout **tháng 1**, tính chuyển giao chưa xác minh.
- Margin và reach mới là giả định, có thể khiến cơ hội đổi dấu.

Một khuyến nghị hợp lý là **rollout có kiểm soát**, không phải “chắc chắn thu 104 triệu”:

1. Xác minh phép tính margin/cost/consent với Finance và CRM.
2. Dành một nhóm control đủ năng lực thống kê cho tháng 1 nếu được phép, tránh tắt toàn bộ holdout.
3. Giám sát delivery, outcome 7 ngày, refund/complaints, opt-outs và cost.
4. Có canary/stop rule nếu biến cố vận hành vượt guardrail.
5. Tái ước lượng uplift và cơ hội khi đã có outcome đủ chín, không “peeking” rồi công bố CI như thể đã chốt kế hoạch.

Không có cơ sở trong bài giả định để khẳng định nên gửi cho **mọi cá nhân**, bởi hiệu ứng trên nhóm không consent/không contactable và dị biệt nhóm chưa được biết.

### 12.3. Tác động doanh nghiệp khác “đạt KPI đầu ra”

Một chiến dịch có thể tăng `complete_within_7d` nhưng làm tăng unsubscribe hoặc giảm margin do coupon. **Guardrail outcomes** có thể gồm:

- Tỷ lệ huỷ/hoàn, chargeback, khiếu nại;
- Tỷ lệ unsubscribe/spam complaint, consent policy;
- Tỷ lệ retained/paid activation sau 30 ngày;
- Thời gian xử lý, SLA và backlog downstream;
- Lỗi gửi tin, duplicate messages, trải nghiệm trong nhóm nhạy cảm;
- Tổng chi theo ngày và projected spend còn lại.

Cần định nghĩa guardrails **trước rollout**; một primary uplift dương không mặc nhiên cho phép bỏ qua tác động phụ.

## 13. Python tự chứa: tái tạo pilot, tác động và khoảng tin cậy

### 13.1. Khởi tạo dữ liệu pilot 20.000 user giả định

Mã dùng `Python 3`, `numpy`, `pandas` và thư viện chuẩn. Toàn bộ dữ liệu được tạo trong code; **không đọc dữ liệu khách thật hoặc file ngoài**. Outcomes được đặt đúng số tổng rồi hoán vị có seed chỉ để minh họa phép tính, **không phải bằng chứng một hệ thống đã randomize hợp lệ**.

```python
import math
import numpy as np
import pandas as pd

SEED = 202609
rng = np.random.default_rng(SEED)
ARMS = ("control", "treatment")
N_PER_ARM = 10_000
SUCCESSES = {"control": 3_200, "treatment": 3_680}

records = []
for arm in ARMS:
    y = np.array(
        [1] * SUCCESSES[arm]
        + [0] * (N_PER_ARM - SUCCESSES[arm]),
        dtype=int
    )
    rng.shuffle(y)  # chỉ tạo bộ dữ liệu demo có thứ tự khác nhau
    prefix = "C" if arm == "control" else "T"
    for i, completed in enumerate(y, start=1):
        records.append({
            "user_id": f"{prefix}{i:05d}",
            "assigned_arm": arm,
            "eligible_pre_assignment": True,
            "contactable_pre_assignment": True,
            "complete_within_7d": int(completed),
            "outcome_status": "FINAL",
        })

pilot = pd.DataFrame(records)
assert len(pilot) == 20_000
assert pilot["user_id"].is_unique
assert pilot["assigned_arm"].value_counts().to_dict() == {
    "control":10_000, "treatment":10_000
}
assert pilot.groupby("assigned_arm")[
    "complete_within_7d"
].sum().to_dict() == SUCCESSES
assert pilot["complete_within_7d"].isin([0,1]).all()
assert pilot["outcome_status"].eq("FINAL").all()
assert pilot["eligible_pre_assignment"].all()
assert pilot["contactable_pre_assignment"].all()
```

**Tại sao không thêm cột “opened_message” rồi chỉ giữ users mở tin?** Vì open message là một outcome **sau assignment**. Chọn người theo hành vi đó sẽ thay đổi quần thể ngẫu nhiên, và không còn là ITT policy effect trên những người ban đầu đủ tiêu chuẩn để nhận nhắc.

### 13.2. Tính tỷ lệ, effect và xấp xỉ CI 95%

```python
grouped = (
    pilot.groupby("assigned_arm",as_index=False)
    .agg(
        randomized_users=("user_id","nunique"),
        completed_users=("complete_within_7d","sum"),
    )
)
grouped["rate"] = (
    grouped["completed_users"]/grouped["randomized_users"]
)
table = grouped.set_index("assigned_arm")
n0 = int(table.loc["control","randomized_users"])
n1 = int(table.loc["treatment","randomized_users"])
x0 = int(table.loc["control","completed_users"])
x1 = int(table.loc["treatment","completed_users"])
p0 = x0/n0
p1 = x1/n1

uplift = p1-p0
relative_lift = uplift/p0
se = math.sqrt(
    p0*(1-p0)/n0
    + p1*(1-p1)/n1
)
z = 1.96  # fixed approximation for 95% two-sided CI
ci_low = uplift-z*se
ci_high = uplift+z*se

assert n0 == n1 == 10_000
assert x0 == 3_200 and x1 == 3_680
assert math.isclose(p0,0.320)
assert math.isclose(p1,0.368)
assert math.isclose(uplift,0.048)
assert math.isclose(relative_lift,0.15)
assert math.isclose(se,0.006709515630803762)
assert math.isclose(ci_low,0.03484934936362463)
assert math.isclose(ci_high,0.06115065063637537)

print(grouped.to_string(index=False))
print("Absolute uplift:",uplift)
print("Relative lift:",relative_lift)
print("SE:",se)
print("Approximate 95% CI:",ci_low,ci_high)
```

Lệnh `assert` ở đây là **kỳ vọng khi người học tự chạy code**, không phải báo cáo đã thực thi trong quá trình biên soạn tài liệu.

### 13.3. Nhận xét về standard error

Công thức trong code giả định:

- Hai nhóm user độc lập theo thiết kế.
- Outcome Bernoulli ở cấp user, mỗi user một kết quả.
- Không có clustering/vi phạm randomization.
- Cỡ mẫu đủ lớn để dùng xấp xỉ chuẩn.
- Phân tích kết quả sau khi chốt một lần, không sequential peeking không điều chỉnh.

Nếu random ở cấp đội, merchant hoặc thành viên cùng hộ, số rows không thay cho **số đơn vị ngẫu nhiên hóa độc lập**. Khi phụ thuộc nội cụm, cần thiết kế và SE theo cluster; dùng công thức Bernoulli độc lập có thể tạo CI **quá hẹp**.

Nếu primary metric đã được xem nhiều lần trong khi thu thập mẫu và dừng khi đạt ý nghĩa, khoảng CI cố định trên đây cũng **không tự có coverage danh nghĩa** nếu không có thiết kế sequential/adaptive phù hợp.

## 14. Python: cơ hội ròng, ngân sách, kịch bản và độ nhạy

### 14.1. Một hàm tính có kiểm đơn vị/đầu vào

Mã sau **tiếp nối các biến `uplift,ci_low,ci_high` của mục 13**. Đặt tên tham số theo đơn vị, để không nhầm `120_000 VND` với `120 nghìn người`:

```python
FORECAST_ELIGIBLE_PER_WEEK = 12_000
HORIZON_WEEKS = 4
ELIGIBLE = FORECAST_ELIGIBLE_PER_WEEK*HORIZON_WEEKS
REACH_RATE = 0.80
MARGIN_PER_INCREMENTAL_COMPLETE_VND = 120_000
CONTACT_COST_PER_REACHED_VND = 2_000
FIXED_COST_VND = 40_000_000
BUDGET_VND = 120_000_000

def opportunity(
    eligible_users,reach_rate,absolute_uplift,
    margin_vnd,contact_cost_vnd,fixed_vnd
):
    if not (math.isfinite(eligible_users)
            and eligible_users >= 0):
        raise ValueError("invalid eligible users")
    if not (math.isfinite(reach_rate) and 0 <= reach_rate <= 1):
        raise ValueError("invalid reach probability")
    if not (
        math.isfinite(absolute_uplift)
        and -1 <= absolute_uplift <= 1
    ):
        raise ValueError("invalid absolute uplift")
    for amount in (margin_vnd,contact_cost_vnd,fixed_vnd):
        if not (math.isfinite(amount) and amount >= 0):
            raise ValueError("nonnegative finite money required")

    reached = eligible_users*reach_rate
    extra_completes = reached*absolute_uplift
    contribution_vnd = extra_completes*margin_vnd
    variable_cost_vnd = reached*contact_cost_vnd
    total_spend_vnd = variable_cost_vnd+fixed_vnd
    net_vnd = contribution_vnd-total_spend_vnd
    return {
        "eligible_users":eligible_users,
        "reached_users":reached,
        "absolute_uplift":absolute_uplift,
        "expected_extra_completes":extra_completes,
        "incremental_contribution_vnd":contribution_vnd,
        "variable_contact_cost_vnd":variable_cost_vnd,
        "fixed_cost_vnd":fixed_vnd,
        "total_spend_vnd":total_spend_vnd,
        "net_opportunity_vnd":net_vnd,
    }

base = opportunity(
    ELIGIBLE,REACH_RATE,uplift,
    MARGIN_PER_INCREMENTAL_COMPLETE_VND,
    CONTACT_COST_PER_REACHED_VND,
    FIXED_COST_VND
)
assert ELIGIBLE == 48_000
assert math.isclose(base["reached_users"],38_400)
assert math.isclose(base["expected_extra_completes"],1843.2)
assert math.isclose(
    base["incremental_contribution_vnd"],221_184_000
)
assert math.isclose(base["variable_contact_cost_vnd"],76_800_000)
assert math.isclose(base["total_spend_vnd"],116_800_000)
assert math.isclose(
    base["net_opportunity_vnd"],104_384_000
)
assert base["total_spend_vnd"] <= BUDGET_VND
print(base)
```

**Chi phí cố định được tính đúng một lần** cho cả bốn tuần. Nếu tính `F=40 triệu` cho **mỗi tuần** rồi vẫn dùng công thức trên, kết quả bị sai lớn. Nếu giá trị margin thực sự là **120.000 VND/giao dịch** nhưng completion không luôn tạo giao dịch, còn thiếu conversion từ completion tới giao dịch có biên lợi nhuận; phải sửa contract trước khi dự phóng.

### 14.2. Dải net từ CI uplift khi các biến kinh doanh giữ cố định

```python
lower = opportunity(
    ELIGIBLE,REACH_RATE,ci_low,
    MARGIN_PER_INCREMENTAL_COMPLETE_VND,
    CONTACT_COST_PER_REACHED_VND,FIXED_COST_VND
)
upper = opportunity(
    ELIGIBLE,REACH_RATE,ci_high,
    MARGIN_PER_INCREMENTAL_COMPLETE_VND,
    CONTACT_COST_PER_REACHED_VND,FIXED_COST_VND
)
assert math.isclose(
    lower["expected_extra_completes"],
    1338.215015563186
)
assert math.isclose(
    upper["expected_extra_completes"],
    2348.1849844368144
)
assert math.isclose(
    lower["net_opportunity_vnd"],
    43_785_801.86758232
)
assert math.isclose(
    upper["net_opportunity_vnd"],
    164_982_198.13241774
)
assert (
    lower["net_opportunity_vnd"]
    <= base["net_opportunity_vnd"]
    <= upper["net_opportunity_vnd"]
)
print("Conditional net band from uplift CI (VND):")
print(
    round(lower["net_opportunity_vnd"]),
    round(upper["net_opportunity_vnd"])
)
```

Chỉ được gọi là **conditional net band mapped from uplift CI**, không được ghi “95% dự báo lợi nhuận tương lai nằm trong khoảng ...”. Người đọc phải thấy `N,r,m,c,F` đang cố định.

### 14.3. Ba stress scenarios không có xác suất

```python
scenario_inputs = [
    {
        "scenario":"adverse",
        "reach_rate":0.65,"uplift":0.025,
        "margin_vnd":90_000,"contact_cost_vnd":2_500,
        "fixed_vnd":40_000_000
    },
    {
        "scenario":"base",
        "reach_rate":0.80,"uplift":0.048,
        "margin_vnd":120_000,"contact_cost_vnd":2_000,
        "fixed_vnd":40_000_000
    },
    {
        "scenario":"favorable",
        "reach_rate":0.90,"uplift":0.065,
        "margin_vnd":150_000,"contact_cost_vnd":1_500,
        "fixed_vnd":35_000_000
    },
]

scenario_rows = []
for data in scenario_inputs:
    computed = opportunity(
        48_000,data["reach_rate"],data["uplift"],
        data["margin_vnd"],data["contact_cost_vnd"],
        data["fixed_vnd"]
    )
    scenario_rows.append({
        "scenario":data["scenario"],
        "reachable":computed["reached_users"],
        "extra_completes":computed["expected_extra_completes"],
        "contribution_vnd":computed["incremental_contribution_vnd"],
        "spend_vnd":computed["total_spend_vnd"],
        "net_vnd":computed["net_opportunity_vnd"],
        "within_budget":computed["total_spend_vnd"]<=120_000_000,
    })
scenarios = pd.DataFrame(scenario_rows).set_index("scenario")
assert math.isclose(scenarios.loc["adverse","reachable"],31_200)
assert math.isclose(scenarios.loc["base","reachable"],38_400)
assert math.isclose(scenarios.loc["favorable","reachable"],43_200)
assert math.isclose(scenarios.loc["adverse","net_vnd"],-47_800_000)
assert math.isclose(scenarios.loc["base","net_vnd"],104_384_000)
assert math.isclose(scenarios.loc["favorable","net_vnd"],321_400_000)
assert scenarios["within_budget"].all()
print(scenarios.to_string())
```

**Không** dùng `scenarios["net_vnd"].mean()` để dự báo expected net: ba cases không có xác suất và được chọn để stress các giả định, nên trung bình đơn giản không có ý nghĩa xác suất đã chứng minh.

### 14.4. Điểm hòa vốn và ngân sách

```python
reached = base["reached_users"]
base_spend = base["total_spend_vnd"]

breakeven_uplift = (
    base_spend
    / (reached*MARGIN_PER_INCREMENTAL_COMPLETE_VND)
)
breakeven_margin_vnd = base_spend/(reached*uplift)
max_contact_cost_vnd = (
    uplift*MARGIN_PER_INCREMENTAL_COMPLETE_VND
    - FIXED_COST_VND/reached
)
breakeven_reach = (
    FIXED_COST_VND
    / (
        ELIGIBLE*(
            uplift*MARGIN_PER_INCREMENTAL_COMPLETE_VND
            - CONTACT_COST_PER_REACHED_VND
        )
    )
)

assert math.isclose(
    breakeven_uplift,0.02534722222222222
)
assert math.isclose(
    breakeven_margin_vnd,63368.055555555555
)
assert math.isclose(
    max_contact_cost_vnd,4718.333333333333
)
assert math.isclose(
    breakeven_reach,0.22163120567375885
)
assert ci_low > breakeven_uplift

def budget_reachable_cap(
    total_budget_vnd,fixed_vnd,contact_cost_vnd
):
    if contact_cost_vnd <= 0:
        raise ValueError("need a positive unit contact cost")
    if total_budget_vnd < fixed_vnd:
        return 0
    return int(
        (total_budget_vnd-fixed_vnd)//contact_cost_vnd
    )

cap_with_100m = budget_reachable_cap(
    100_000_000,40_000_000,2_000
)
assert cap_with_100m == 30_000
net_at_cap = (
    cap_with_100m*0.048*120_000-100_000_000
)
assert math.isclose(net_at_cap,72_800_000)
assert math.isclose(BUDGET_VND-base_spend,3_200_000)

print("Breakeven uplift:",breakeven_uplift)
print("Breakeven reach:",breakeven_reach)
print("Max reachable with 100m budget:",cap_with_100m)
print("Net under 100m budget, equal effect assumption:",net_at_cap)
```

Trong thực tế, giảm người nhận xuống 30.000 có thể **thay đổi lựa chọn phân khúc, uplift, consent và chi phí**, nên công thức `72,8 triệu` chỉ hợp lệ với giả định **effect/margin/cost không đổi trên nhóm được chọn**. Không lấy đó làm cam kết tài chính.

### 14.5. Code tự kiểm chống các lỗi unit phổ biến

```python
def validate_estimate(result,expected_budget_vnd):
    if result["total_spend_vnd"] > expected_budget_vnd:
        raise ValueError("plan exceeds budget")
    if not math.isclose(
        result["net_opportunity_vnd"],
        result["incremental_contribution_vnd"]
        -result["total_spend_vnd"]
    ):
        raise AssertionError("net identity failed")
    if not math.isclose(
        result["reached_users"],
        result["eligible_users"]*REACH_RATE
    ):
        raise AssertionError("population reach mismatch")
    return True

assert validate_estimate(base,BUDGET_VND)

# Nếu một analyst nhập 4.8 thay vì 0.048 (nhầm điểm %
# thành fraction), hợp đồng đầu vào PHẢI báo lỗi.
try:
    opportunity(48_000,0.80,4.8,120_000,2_000,40_000_000)
except ValueError as exc:
    assert "uplift" in str(exc)
else:
    raise AssertionError("invalid uplift not rejected")
```

**Cẩn thận:** helper `validate_estimate` này dùng `REACH_RATE` toàn cục cho **base case**; nếu kiểm scenario có reach khác, phải truyền reach tương ứng, không để một assertion đúng cho base rồi áp sai sang adverse/favorable.

## 15. Phân tích bất định sâu hơn: bootstrap, transfer và mối tương quan

### 15.1. Bootstrap giúp gì và không giúp gì?

Nếu có user-level outcome và randomization đúng, có thể **resample ở cấp đơn vị ngẫu nhiên hóa** trong mỗi arm để đánh giá biến động của estimator. Với các con số aggregate trong ví dụ, một cách minh họa nhanh là **parametric bootstrap** lấy số hoàn tất từ phân phối binomial sử dụng tỷ lệ ước lượng:

```python
# Tiếp nối n0,n1,p0,p1,uplift từ mục 13.
# Đây là parametric bootstrap theo giả định independent Bernoulli.
# Không phải simulation bất định tháng 1 hoặc hậu nghiệm Bayesian.
rng_boot = np.random.default_rng(202612)
B = 5_000
control_draws = rng_boot.binomial(n0,p0,size=B)/n0
treatment_draws = rng_boot.binomial(n1,p1,size=B)/n1
uplift_draws = treatment_draws-control_draws

boot_low,boot_high = np.quantile(
    uplift_draws,[0.025,0.975]
)
assert len(uplift_draws) == B
assert math.isfinite(boot_low) and math.isfinite(boot_high)
assert boot_low < boot_high

conditional_net_draws = (
    38_400*uplift_draws*120_000-116_800_000
)
print("Bootstrap effect interval:",boot_low,boot_high)
print(
    "Conditional-net distribution quantiles:",
    np.quantile(conditional_net_draws,[.025,.5,.975])
)
```

**Không khẳng định sẵn bootstrap output chính xác bằng CI Wald** vì phương pháp và draws khác nhau. Các draws này giữ `N,r,m,c,F` cố định, coi `p_0,p_1` là tham số plug-in từ pilot, và không mô hình hóa seasonality/churn/chi phí/consent. Nếu dùng cluster randomization, resampling user đơn lẻ **không hợp lệ**: cần bootstrap theo cluster/ngẫu nhiên hóa tương ứng.

### 15.2. Muốn dự báo ròng tương lai phải mô hình hóa thêm nhiều biến

Một mô hình bất định mở rộng có thể viết:

\[
V^{(b)}=
N^{(b)}r^{(b)}
\big(\Delta^{(b)}m^{(b)}-c^{(b)}\big)
-F^{(b)}.
\]

Trong đó `b` là một draw từ **một mô hình phân phối đã kiểm định**, không phải “rút ngẫu nhiên tùy ý” từ ba số scenario. Cần xem:

- `N` và `r` có **correlation** không (ngày có nhiều user mới có thể tỷ lệ consent thấp)?
- `\Delta` có thay đổi theo channel, thông điệp, thời gian không?
- `m` có phụ thuộc loại user được chuyển đổi tăng thêm không?
- `c` có tăng khi delivery thất bại hoặc scale lớn không?
- `F` có uncertainty do thay đổi timeline, staffing, integration không?

Khi có mẫu thực và giả định mô hình rõ, dùng **joint simulation**, bootstrap forecast errors hoặc Bayesian posterior/predictive distributions phù hợp. Cần đánh giá calibration/backtest của khoảng bất định, không chỉ trình bày “p5/p95” đẹp mắt.

**Không giả các biến độc lập nếu không có cơ sở.** Ví dụ reach tăng bằng cách mở rộng sang người ít quan tâm có thể làm uplift giảm; lấy mỗi biến ở “cận tốt” và nhân lại không nhất thiết là một tình huống khả thi.

### 15.3. Không cộng các cơ hội chồng lấn

Giả sử cùng 10.000 người thuộc cả chiến dịch nhắc đăng ký **A** và ưu đãi **B**. Không thể ước lượng:

\[
\mathrm{Extra}(A\cup B)
=\mathrm{Extra}(A)+\mathrm{Extra}(B)
\]

trừ khi hai tập/phản ứng độc lập phù hợp và đã kiểm **interactions**. Có thể:

- Hai chương trình nhắm **cùng user**, làm double count quần thể;
- Người hoàn tất vì A không còn cơ hội hoàn tất do B;
- B làm thay đổi message delivery hoặc hiệu quả của A;
- Những người nhận cả hai có cảm giác bị spam và uplift giảm;
- Kết quả của A và B đo bằng **hai cửa sổ thời gian khác nhau**.

Cần dùng một **opportunity portfolio ledger**:

```text
opportunity_id
population_eligibility_contract
unique_user_scope
baseline_policy
action/treatment_version
outcome_window
incremental_effect_estimate
expected_value
overlap_with_other_initiatives
cost_owner
constraint_owner
evidence_level
as_of
status
```

Khi cộng thành kế hoạch nhiều sáng kiến, phải xử lý overlap ở người, ngân sách, tác động và capacity trước khi báo một tổng cơ hội cho ban lãnh đạo.

### 15.4. Trường hợp khoảng CI ở dưới điểm hòa vốn

Không phải lúc nào có dấu hiệu thống kê dương là đã nên rollout. Một trường hợp có:

```text
Uplift estimate = +3 điểm phần trăm.
CI95% = [+0,5; +5,5] điểm phần trăm.
Break-even uplift = +4 điểm phần trăm.
```

Khi đó tác động có thể **khác 0** theo phép kiểm nhưng chưa đủ để bảo đảm **net contribution dương** dưới các giả định chi phí. Cần xét **business threshold** `\Delta_{\rm BE}`, không chỉ `H_0:\Delta=0`. Có thể khuyến nghị thêm mẫu, giảm cost, thu nhỏ triển khai hoặc kiểm margin thực tế.

Ngược lại, nếu một CI bao gồm 0, điều đó không nhất thiết “không có cơ hội”; nó có thể phản ánh ít dữ liệu, effect dị biệt hoặc metric cần thay đổi. Trình bày **cỡ mẫu, độ rộng CI, cost of information và quyết định rủi ro** thay vì suy bằng một p-value.

## 16. R cơ bản: tính độc lập ước lượng và các kịch bản

Đoạn này **tự chứa trong base R**, không cần đọc file hay thư viện ngoài. Nó kiểm phép tính pilot và đơn vị tiền, nhưng **không thay thế** một phân tích từ dữ liệu người dùng thật.

### 16.1. Pilot effect và CI

```r
n_control <- 10000
n_treatment <- 10000
x_control <- 3200
x_treatment <- 3680

stopifnot(
  n_control>0,n_treatment>0,
  x_control>=0,x_control<=n_control,
  x_treatment>=0,x_treatment<=n_treatment
)
p0 <- x_control/n_control
p1 <- x_treatment/n_treatment
uplift <- p1-p0
relative_lift <- uplift/p0
se <- sqrt(
  p0*(1-p0)/n_control
  + p1*(1-p1)/n_treatment
)
ci <- uplift+c(-1,1)*1.96*se

stopifnot(
  abs(p0-0.32)<1e-12,
  abs(p1-0.368)<1e-12,
  abs(uplift-0.048)<1e-12,
  abs(relative_lift-0.15)<1e-12,
  abs(se-0.006709515630803762)<1e-12,
  abs(ci[1]-0.03484934936362463)<1e-12,
  abs(ci[2]-0.06115065063637537)<1e-12
)
print(list(
  p0=p0,p1=p1,uplift=uplift,
  relative_lift=relative_lift,se=se,CI=ci
))
```

### 16.2. Net opportunity và dải có điều kiện

```r
eligible <- 12000*4
reach <- 0.80
margin_vnd <- 120000
contact_cost_vnd <- 2000
fixed_vnd <- 40000000
budget_vnd <- 120000000

reached <- eligible*reach
extra_completes <- reached*uplift
contribution_vnd <- extra_completes*margin_vnd
spend_vnd <- reached*contact_cost_vnd+fixed_vnd
net_vnd <- contribution_vnd-spend_vnd
net_band_vnd <- reached*ci*margin_vnd-spend_vnd

stopifnot(
  eligible==48000,
  reached==38400,
  abs(extra_completes-1843.2)<1e-8,
  abs(contribution_vnd-221184000)<1e-5,
  abs(spend_vnd-116800000)<1e-5,
  abs(net_vnd-104384000)<1e-5,
  abs(net_band_vnd[1]-43785801.86758232)<1e-3,
  abs(net_band_vnd[2]-164982198.13241774)<1e-3,
  spend_vnd<=budget_vnd
)
cat("Net VND:",net_vnd,"\n")
cat("Conditional mapped net band:",net_band_vnd,"\n")
```

### 16.3. Ba stress scenarios và điểm hòa vốn

```r
scenarios <- data.frame(
  name=c("adverse","base","favorable"),
  reach=c(0.65,0.80,0.90),
  uplift=c(0.025,0.048,0.065),
  margin=c(90000,120000,150000),
  contact_cost=c(2500,2000,1500),
  fixed=c(40000000,40000000,35000000),
  stringsAsFactors=FALSE
)
scenarios$reached <- eligible*scenarios$reach
scenarios$extra_completes <- (
  scenarios$reached*scenarios$uplift
)
scenarios$contribution <- (
  scenarios$extra_completes*scenarios$margin
)
scenarios$spend <- (
  scenarios$reached*scenarios$contact_cost
  +scenarios$fixed
)
scenarios$net <- (
  scenarios$contribution-scenarios$spend
)

stopifnot(
  all(scenarios$spend<=budget_vnd),
  all(abs(
    scenarios$net-c(-47800000,104384000,321400000)
  )<1e-5)
)
breakeven_uplift <- spend_vnd/(reached*margin_vnd)
breakeven_reach <- (
  fixed_vnd /
  (eligible*(uplift*margin_vnd-contact_cost_vnd))
)
stopifnot(
  abs(breakeven_uplift-0.02534722222222222)<1e-12,
  abs(breakeven_reach-0.22163120567375885)<1e-12
)
print(scenarios)
```

Không lấy trung bình ba dòng `scenarios` làm expected net vì **chưa có trọng số xác suất** và chúng được chọn bằng giả định stress, không phải sample ngẫu nhiên từ một phân phối được kiểm định.

### 16.4. Dự phóng giảm ngân sách

```r
reduced_budget <- 100000000
max_contacts <- floor(
  (reduced_budget-fixed_vnd)/contact_cost_vnd
)
net_reduced <- (
  max_contacts*uplift*margin_vnd-reduced_budget
)
stopifnot(
  max_contacts==30000,
  abs(net_reduced-72800000)<1e-5
)
```

Nhắc lại: `net_reduced` là **mô hình giả định effect giữ nguyên sau khi đổi cách chọn người**, không phải kết quả pilot đã đo trên nhóm 30.000.

## 17. SQL/PostgreSQL: đối soát mẫu số, tỷ lệ và VND

### 17.1. Aggregate query tự chứa cho bảng pilot

Từ hai dòng aggregate giả định, SQL có thể kiểm lại uplift, SE, cận CI và value. Đây là pattern để đối soát với Python/R, **không chứng minh assignment log đã sạch**:

```sql
-- PostgreSQL; mọi giá trị đều giả định, không truy cập DB ngoài.
WITH pilot_arms(arm,n_users,n_completed) AS (
    VALUES
      ('control',10000::numeric,3200::numeric),
      ('treatment',10000::numeric,3680::numeric)
),
rates AS (
    SELECT
        MAX(CASE WHEN arm='control'
                 THEN n_users END) AS n0,
        MAX(CASE WHEN arm='treatment'
                 THEN n_users END) AS n1,
        MAX(CASE WHEN arm='control'
                 THEN n_completed/n_users END) AS p0,
        MAX(CASE WHEN arm='treatment'
                 THEN n_completed/n_users END) AS p1
    FROM pilot_arms
),
effects AS (
    SELECT
        n0,n1,p0,p1,
        p1-p0 AS uplift,
        SQRT(
          p0*(1-p0)/n0
          + p1*(1-p1)/n1
        ) AS se
    FROM rates
),
planning AS (
    SELECT
        12000::numeric*4 AS eligible_users,
        0.80::numeric AS reach_rate,
        120000::numeric AS margin_per_complete_vnd,
        2000::numeric AS contact_cost_vnd,
        40000000::numeric AS fixed_vnd,
        120000000::numeric AS budget_vnd
),
calculated AS (
    SELECT
        e.*,p.*,
        p.eligible_users*p.reach_rate AS reached_users,
        p.eligible_users*p.reach_rate*e.uplift
            AS extra_completes,
        p.eligible_users*p.reach_rate
            *p.contact_cost_vnd+p.fixed_vnd
            AS total_spend_vnd
    FROM effects AS e
    CROSS JOIN planning AS p
)
SELECT
    p0,p1,uplift,se,
    uplift-1.96*se AS ci_low,
    uplift+1.96*se AS ci_high,
    reached_users,
    extra_completes,
    reached_users*uplift*margin_per_complete_vnd
        AS incremental_contribution_vnd,
    total_spend_vnd,
    reached_users*uplift*margin_per_complete_vnd
       -total_spend_vnd AS net_vnd,
    reached_users*(uplift-1.96*se)
       *margin_per_complete_vnd
       -total_spend_vnd AS net_low_conditional_vnd,
    reached_users*(uplift+1.96*se)
       *margin_per_complete_vnd
       -total_spend_vnd AS net_high_conditional_vnd,
    total_spend_vnd<=budget_vnd AS within_budget
FROM calculated;
```

**Kết quả kỳ vọng (làm tròn hiển thị):**

```text
p0=0.320, p1=0.368, uplift=0.048.
SE≈0.0067095156.
CI≈[0.0348493494,0.0611506506].
reached_users=38400.
extra_completes=1843.2.
incremental_contribution_vnd=221184000.
total_spend_vnd=116800000.
net_vnd=104384000.
net_low_conditional_vnd≈43785802.
net_high_conditional_vnd≈164982198.
within_budget=true.
```

### 17.2. Đối soát thật cần bắt lỗi duplicate và thiếu nhãn

Các câu truy vấn dưới là **mẫu cho bảng production giả định**, không phải bảng đã tồn tại trong ví dụ; cần sửa tên và policy theo hệ thống thật:

```sql
-- Cấp assignment phải duy nhất một lần/user/campaign.
SELECT campaign_id,user_id,COUNT(*) AS n
FROM experiment_assignment_log
GROUP BY campaign_id,user_id
HAVING COUNT(*)>1;

-- Không cho một user nằm cả hai arms.
SELECT
    campaign_id,user_id,
    COUNT(DISTINCT assigned_arm) AS n_arms
FROM experiment_assignment_log
GROUP BY campaign_id,user_id
HAVING COUNT(DISTINCT assigned_arm)>1;

-- Label availability và maturity cần QA trước khi tính
-- complete_within_7d; ví dụ phát hiện outcome chưa chốt.
SELECT
    campaign_id,assigned_arm,
    COUNT(*) FILTER (
      WHERE label_status<>'FINAL'
    ) AS not_final
FROM experiment_user_outcomes
GROUP BY campaign_id,assigned_arm;
```

Nếu các kiểm tra này phát hiện lỗi, **không âm thầm loại người khỏi denominator** rồi giữ nguyên tuyên bố randomization. Cần lập dữ liệu ITT theo enrollment/assignment gốc, kiểm lỗi nguồn và impact analysis theo arm.

### 17.3. Point-in-time join cần cả event time và availability

Một thực hành quan trọng khi ước lượng theo dữ liệu lịch sử:

```sql
-- Pattern minh họa, không chạy được nếu chưa có bảng thật.
SELECT
    a.user_id,a.assigned_arm,
    MAX(
      CASE WHEN e.event_type='complete_signup'
        AND e.event_at >= a.eligible_at
        AND e.event_at < a.eligible_at+INTERVAL '7 days'
        AND e.available_at <= a.outcome_snapshot_at
      THEN 1 ELSE 0 END
    ) AS completed_7d
FROM experiment_assignment_log AS a
LEFT JOIN signup_events AS e
    ON a.user_id=e.user_id
GROUP BY a.user_id,a.assigned_arm;
```

Truy vấn pattern trên chưa kiểm **tất cả user đã đủ thời gian maturation**, chưa dedup user journey và chưa tách tenant/campaign. Trong production phải thêm khóa campaign, cohort, role, consent/policy version và validate grain; chỉ dùng nó như một minh họa điều kiện thời gian:

\[
\mathrm{eligible\_at}\le\mathrm{event\_at}
<\mathrm{eligible\_at}+7\text{ ngày},
\quad
\mathrm{available\_at}\le\mathrm{outcome\_snapshot\_at}.
\]

### 17.4. Chênh lệch SQL/Python/R cần giải thích, không “chỉnh tay”

Nếu SQL báo 104,384 triệu nhưng Python báo 120 triệu, checklist:

- Hai bên có cùng **population**, cùng n, cùng conversion numerator?
- Một bên dùng **relative uplift 15%** thay vì absolute 4,8 điểm %?
- Một bên lấy 80% reach trên 48k, bên kia dùng toàn 48k?
- Một bên tính fixed cost một lần, bên kia tính mỗi tuần?
- Một bên tính VND, bên kia triệu VND?
- Refund/variable cost được trừ ở margin hay trừ thêm lần nữa?
- Cùng **as-of/data version**, hay có late outcome?
- Có **round ở từng bước** khác nhau không?

Sửa **contract và source** trước, không tìm một hệ số để ép kết quả trùng nhau.

## 18. Mẫu báo cáo khuyến nghị một trang: tách sự thật, giả định và điều kiện

### 18.1. Một decision memo có thể kiểm tra lại

> **Quyết định:** Có triển khai chương trình nhắc hoàn tất đăng ký trong **04–31/01/2027** cho nhóm **đủ điều kiện và được phép liên hệ** hay không?  
> **Baseline:** Không gửi nhắc này; outcome hoàn tất trong **7 ngày** tính từ eligible time.  
> **Bằng chứng:** Pilot random giả định tháng 9/2026 có control **3.200/10.000=32,0%**, treatment **3.680/10.000=36,8%**, chênh **+4,8 điểm phần trăm** (tăng tương đối **15%**); CI Wald hai phía 95% cho uplift khoảng **[3,485;6,115] điểm %**. Hiệu ứng là ước lượng trên nhóm **eligible+contactable trước randomization**.  
> **Phạm vi tương lai (giả định):** 12.000 người mới đủ điều kiện mỗi tuần × 4 tuần = **48.000** duy nhất; reachable **80%** = **38.400**.  
> **Unit economics (giả định):** Margin trên một lượt hoàn tất tăng thêm **120.000 VND**, chi phí mỗi người nhắc **2.000 VND**, chi phí cố định **40 triệu VND**.  
> **Cơ hội điểm:** khoảng **1.843,2 lượt tăng thêm kỳ vọng**, incremental contribution **221,184 triệu VND**, spend **116,8 triệu VND**, net **104,384 triệu VND**.  
> **Khoảng thống kê có điều kiện:** chỉ truyền CI uplift, cố định số người/margin/cost, net khoảng **43,786–164,982 triệu VND**. Không gọi đó là khoảng dự báo đầy đủ.  
> **Stress bất lợi:** nếu reachable **65%**, uplift **2,5 điểm %**, margin **90.000 VND**, phí liên hệ **2.500 VND** và fixed **40 triệu**, net **−47,8 triệu VND**.  
> **Budget:** mức cơ sở **116,8 triệu ≤120 triệu**, chỉ dư **3,2 triệu**, cần kiểm chi phí phát sinh.  
> **Khuyến nghị:** Tiến hành **rollout có kiểm soát/holdout**, sau khi Finance xác minh margin, CRM xác minh reach/consent và Data kiểm định randomization + label maturity. Đặt stop rule/guardrails về unsubscribe, complaint, margin, chi phí vượt ngân sách và downstream SLA.  
> **Giới hạn:** số hoàn tất, margin, giá trị ròng là **dự phóng giả định**; không chứng minh chắc chuyển tác động pilot tháng 9 sang tháng 1.

### 18.2. Cần đưa tài liệu nguồn nào khi trình duyệt?

| Khẳng định | Chứng cứ/link nội bộ cần có trong dự án thật | Người chịu trách nhiệm |
|:--|:--|:--|
| `N=48.000` future eligible | Forecast version, unique-user cohort SQL, lịch sử weekly counts. | Data Analytics/Growth Ops |
| `r=80%` reachable | Consent & delivery dashboard, source watermark. | CRM/Privacy |
| `\Delta=+4,8` điểm % | Assignment log, outcome maturity, SRM, estimator, CI, experiment spec. | Experimentation/Data |
| `m=120.000` VND | Unit economics & refund-adjusted margin reconciliation. | Finance |
| `c=2.000` VND/user | Channel invoices và retry/operating cost. | CRM/Finance |
| `F=40 triệu` | Ước toán triển khai có version và owner. | Engineering/Finance |
| `B=120 triệu` | Budget approval, quota và guardrails. | Business owner |
| Bằng chứng giá trị sau rollout | User-level ITT holdout, final outcome, downstream metrics. | Product/Analytics |

**Không tự sáng tác URL, tên tài liệu, chủ sở hữu thực** nếu chưa được cung cấp. Bảng là **checklist loại bằng chứng cần tìm**, không khẳng định đã có các nguồn đó.

### 18.3. Ranh giới “đủ căn cứ để học tiếp” và “đủ căn cứ để quyết định”

Trong bài giả định, bảng pilot và chi phí được tạo để người học tập tính. Trong doanh nghiệp:

- Nếu **không có chứng cứ randomization**, gọi `4,8` điểm % là **observed difference**, không gọi là causal uplift.
- Nếu **margin không chắc**, không trích net như con số được Finance bảo đảm.
- Nếu **reach rate không có provenance**, không gắn probability cho 80%.
- Nếu downstream conversion không mature, cần báo **provisional**.
- Nếu chính sách ảnh hưởng nhóm khách khác nhau, cần fairness/consent constraints và kiểm heterogeneous effect.
- Nếu ngân sách/nhân sự chưa được duyệt, phải ghi **not feasible/approval pending**, không làm như quyết định đã xong.

Một khuyến nghị tốt **không cần tuyệt đối chắc chắn**; nó cần chỉ rõ bất định nào còn lại và **hành động thu thập thông tin** có giá trị lớn nhất.

### 18.4. Hướng cập nhật quyết định sau rollout

```text
Trước rollout:
  Chốt experiment spec, cost model, target cohort,
  budget cap, primary outcome, holdout và guardrails.

Trong rollout:
  Ghi user-level assignment/delivery, chi phí,
  eligible counts, consent, downstream capacity.
  Không báo hiệu quả ITT trước khi cohort đủ 7 ngày
  và data source đủ maturity.

Sau rollout:
  Đối soát delivered/assigned n, conversion,
  margin/chargeback/opt-out, eligibility.
  Tính ITT trên holdout, CI phù hợp, so với baseline.
  Cập nhật assumptions và net realized with uncertainty.

Quyết định tiếp:
  Scale / giữ quy mô / chỉnh thông điệp / dừng,
  với threshold và người phê duyệt minh bạch.
```

**Không** so raw conversion January treatment với September control rồi gọi là tác động chiến dịch January; khác thời gian, kênh, source mix và baseline.

## 19. Bài tập độc lập: ước lượng cơ hội với biên dưới còn có thể âm

**Bài tập hoàn toàn độc lập** với bộ pilot 10.000/arm và rollout tháng 1 ở phần trên. Không cộng dồn user, kết quả, cost hoặc confidence intervals giữa hai ca.

### 19.1. Quyết định và hợp đồng đầu ra

Một nhóm khác dự kiến nhắc khách hoàn tất bước xác minh tài khoản trong **ba tuần 01–21/02/2027**, timezone `Asia/Ho_Chi_Minh`. Kế hoạch được đánh giá tại **15/12/2026**. Pilot riêng giả định diễn ra **01–30/11/2026**, outcome 7 ngày đã mature và finalized tại **10/12/2026 00:00+07**.

| Hạng mục | Định nghĩa/giá trị |
|:--|:--|
| Target | Một `user_id` hoàn tất xác minh hợp lệ trong **7 ngày** sau khi đủ điều kiện. |
| Baseline | Không gửi nhắc xác minh. |
| Unit ngẫu nhiên hóa | User đủ điều kiện và có thể liên hệ, random trước treatment. |
| Pilot control | **2.500** users, **500** hoàn tất. |
| Pilot treatment | **2.500** users, **650** hoàn tất. |
| Rollout eligible | **5.000 người mới/tuần × 3 tuần**, giả định không trùng. |
| Reachable rate | **70%** tương lai, giả định. |
| Contribution margin/incremental completion | **80.000 VND**. |
| Contact cost/reached user | **2.000 VND**. |
| Fixed campaign cost | **15.000.000 VND** cho cả ba tuần. |
| Budget approved | **40.000.000 VND**. |
| CI method | Hai tỷ lệ độc lập, **Wald 95% hai phía** `z=1,96`. |
| Giả định | User-level ITT hợp lệ, outcome đã mature, không spillover, margin/reach/cost cố định khi lan truyền CI. |

### 19.2. Bảng pilot của bài tập

| Arm | n | Hoàn tất | Không hoàn tất |
|:--|--:|--:|--:|
| Control | 2.500 | **500** | **2.000** |
| Treatment | 2.500 | **650** | **1.850** |

Không được suy rằng mỗi người treatment tăng **6% cơ hội**: cần tính đúng **absolute vs relative uplift**.

### 19.3. Bài tập cần tự giải trước khi xem đáp án

1. Nêu **baseline**, một đơn vị quan sát, mốc pilot/rollout, cửa sổ outcome, và lý do hai bộ số trong bài **không cộng gộp**.
2. Tính `p_0`, `p_1`, absolute uplift **điểm phần trăm** và relative lift %.
3. Tính standard error và CI Wald 95% cho uplift. Ghi các giá trị dưới dạng fraction lẫn điểm %; không tuyên bố là xác suất hậu nghiệm.
4. Tính eligible users trong ba tuần, reached users, baseline completions, treatment completions, **incremental completions kỳ vọng**.
5. Tính incremental contribution, variable contact cost, fixed cost, total spend và **net opportunity**. Kế hoạch có nằm trong ngân sách 40 triệu không?
6. Giữ `N,r,m,c,F` cố định, lan truyền hai cận CI uplift sang **số lượt tăng thêm** và **net VND**. Tại sao đây không phải khoảng dự báo đầy đủ cho net tháng 2?
7. Tính uplift **hòa vốn**. So điểm estimate, cận CI thấp và ngưỡng hòa vốn. Có được khẳng định “95% chắc chắn có lời” không?
8. Một stress case có reach **60%**, uplift **4 điểm %**, margin **70.000 VND**, contact cost **2.500 VND**, fixed **15 triệu**. Tính reached, extra, contribution, spend, net. Có vượt budget **40 triệu** không?
9. Nếu budget giảm từ **40 triệu xuống 30 triệu**, vẫn giữ fixed **15 triệu** và contact cost **2.000**, tối đa tiếp cận được bao nhiêu người? Nếu uplift/margin không đổi, net kỳ vọng là bao nhiêu?
10. Người khác đọc “tăng 6%” thành **relative +6%** thay vì **absolute +6 điểm %**. Với baseline 20%, họ dùng uplift tuyệt đối bằng bao nhiêu và tính net sai thành bao nhiêu?
11. Giả sử pilot chỉ báo raw conversion treatment/control nhưng không có assignment log, label maturity hay consent audit. Cần đổi **mức mạnh của khuyến nghị** như thế nào?
12. Soạn **4–6 câu** memo cho người quyết định: nêu cơ hội điểm, dải thống kê điều kiện, ngưỡng hòa vốn, stress case và hành động tiếp theo.

**Lưu ý:** 2.500 người/arm trong pilot không phải 2.500 người mỗi tuần trong rollout. Hai mẫu có mục đích khác nhau: n pilot ước lượng **tác động**, còn 5.000 eligible/tuần dùng để dự phóng **quy mô**.

## 20. Đáp án bài tập: từ tác động đến giá trị ròng và quyết định

### 20.1. Quy mô, tỷ lệ và sai số thống kê

**Câu 1.** Baseline là không gửi nhắc xác minh; đơn vị là **user duy nhất** eligible+contactable, random trước treatment, outcome trong **7 ngày** và hai nhóm đo theo cùng contract. Pilot là tháng 11 với snapshot 10/12; rollout dự định **01–21/02/2027** chưa xảy ra khi lập kế hoạch ngày 15/12/2026. Không cộng n pilot với `N` rollout hoặc bộ ví dụ nhắc đăng ký tháng 1 vì **khác chiến dịch, khác population/treatment/margin**.

**Câu 2.**

\[
\hat p_0=\frac{500}{2500}=0,20=20\%,
\quad
\hat p_1=\frac{650}{2500}=0,26=26\%.
\]

\[
\boxed{
\widehat\Delta=0,26-0,20=0,06
=6\ \text{điểm phần trăm}.
}
\]

\[
\mathrm{RelativeLift}=\frac{0,06}{0,20}
=\boxed{30\%}.
\]

**Câu 3.** Standard error:

\[
\begin{aligned}
\hat{\mathrm{SE}}
&=\sqrt{\frac{0,20(0,80)}{2500}
+\frac{0,26(0,74)}{2500}}\\
&=\sqrt{\frac{0,1600+0,1924}{2500}}\\
&=\sqrt{0,00014096}\\
&\approx\boxed{0,01187266}.
\end{aligned}
\]

\[
CI_{95\%}\approx
0,06\pm1,96\times0,01187266.
\]

\[
\boxed{CI\approx[0,03672959;\ 0,08327041]}
=\boxed{[3,673;\ 8,327]\ \text{điểm %}}.
\]

Đó là **confidence interval dựa normal approximation** cho effect của pilot theo giả định đã nêu.

### 20.2. Quy mô người và số lượt tăng thêm

**Câu 4.**

```text
Eligible users = 5.000×3 = 15.000 unique users.
Reachable users = 15.000×0,70 = 10.500 users.

No reminder expected completes:
  10.500×0,20 = 2.100.

Reminder expected completes:
  10.500×0,26 = 2.730.

Incremental completes:
  2.730−2.100 = 630 expected completes.
```

Số `630` ở đây là **kỳ vọng số hoàn tất tăng thêm**, không phải observed result của tháng 2.

### 20.3. Tiền, ngân sách và dải net

**Câu 5.**

\[
\mathrm{IncrementalContribution}
=630\times80.000=\boxed{50.400.000\ \mathrm{VND}}.
\]

\[
\mathrm{ContactSpend}
=10.500\times2.000
=\boxed{21.000.000\ \mathrm{VND}}.
\]

\[
\mathrm{TotalSpend}
=21.000.000+15.000.000
=\boxed{36.000.000\ \mathrm{VND}}.
\]

\[
\boxed{
V=50.400.000-36.000.000
=14.400.000\ \mathrm{VND}.
}
\]

Ngân sách **40 triệu**, spend **36 triệu**, còn dư **4 triệu VND**; mức chi cơ sở nằm trong budget **theo giả định cost đã đầy đủ**.

**Câu 6.** Nhân `N_r=10.500` với hai cận CI uplift:

| Đại lượng | Cận thấp từ CI uplift | Điểm | Cận cao từ CI uplift |
|:--|--:|--:|--:|
| Uplift (điểm %) | **3,673** | **6,000** | **8,327** |
| Extra completes kỳ vọng | **~385,66** | **630,00** | **~874,34** |
| Incremental contribution (VND) | **~30.852.856** | **50.400.000** | **~69.947.144** |
| Total spend (VND) | **36.000.000** | **36.000.000** | **36.000.000** |
| **Net VND** | **~−5.147.144** | **+14.400.000** | **~+33.947.144** |

\[
\begin{aligned}
V_{\rm low}&=10.500\times0,03672959\times80.000
-36.000.000\\
&\approx\boxed{-5.147.144\ \mathrm{VND}},\\
V_{\rm high}&=10.500\times0,08327041\times80.000
-36.000.000\\
&\approx\boxed{33.947.144\ \mathrm{VND}}.
\end{aligned}
\]

Đây là **dải biến đổi cơ học từ CI effect** khi reach, margin và mọi chi phí giữ cố định. Nó chưa gồm biến động thị trường tháng 2, cách chọn đối tượng, những thay đổi creative/consent hay margin sau hoàn.

### 20.4. Hòa vốn và stress case

**Câu 7.** Uplift hòa vốn:

\[
\Delta_{\rm BE}
=\frac{36.000.000}{10.500\times80.000}
=\frac{36}{840}
\approx0,04285714
=\boxed{4,286\ \text{điểm %}}.
\]

Điểm uplift **6 điểm %** lớn hơn hòa vốn, nhưng **cận thấp 3,673 điểm % nhỏ hơn hòa vốn 4,286 điểm %**. Vì thế, theo dải thống kê được dùng, **vẫn có giá trị net âm** ngay khi các giả định business cố định. Không có cơ sở nói “95% chắc chắn có lời”; đó còn là cách diễn giải CI frequentist không đúng.

**Câu 8.** Stress case:

```text
Reached = 15.000×60% = 9.000.
Extra = 9.000×0,04 = 360 expected completes.
Contribution = 360×70.000 = 25.200.000 VND.
Variable cost = 9.000×2.500 = 22.500.000 VND.
Fixed cost = 15.000.000 VND.
Spend = 37.500.000 VND (≤40.000.000 budget).
Net = 25.200.000−37.500.000
    = −12.300.000 VND.
```

Stress case vẫn **khả thi theo budget** nhưng **kém về expected value**. Khả thi về chi tiêu **không đồng nghĩa** nên triển khai.

**Câu 9.** Budget mới 30 triệu:

\[
N_{r,\max}
=\frac{30.000.000-15.000.000}{2.000}
=\boxed{7.500\ \text{người}}.
\]

Giữ effect 0,06 và margin80k:

\[
\mathrm{Extra}=7.500\times0,06=\boxed{450}.
\]

\[
V=450\times80.000-30.000.000
=\boxed{6.000.000\ \mathrm{VND}}.
\]

Đó là **mô hình hóa nhóm bị giới hạn ngân sách**, không phải effect đã được đo trên một danh sách 7.500 người.

**Câu 10.** Nếu nhầm `6 điểm %` thành **relative lift 6%** trên baseline `p_0=0,20`:

\[
\Delta_{\mathrm{wrong}}
=0,20\times0,06
=0,012
=\boxed{1,2\ \text{điểm %}}.
\]

\[
\mathrm{Extra}_{\mathrm{wrong}}
=10.500\times0,012=\boxed{126}.
\]

\[
V_{\mathrm{wrong}}
=126\times80.000-36.000.000
=\boxed{-25.920.000\ \mathrm{VND}}.
\]

Nhầm đơn vị **đảo dấu quyết định** dù dữ liệu pilot không đổi.

### 20.5. Mức độ bằng chứng và memo mẫu

**Câu 11.** Không có assignment log, nhãn đã trưởng thành và consent audit thì chỉ nên mô tả **khác biệt tỷ lệ quan sát**, không khẳng định causal uplift 6 điểm %. Các tính toán net phải ghi **scenario nếu chênh quan sát là tác động thật**, chưa đủ căn cứ rollout vì có thể có confounding, measurement bias hoặc sample selection. Cần xác minh pilot có randomization hợp lệ, chốt outcome và kiểm consent, rồi mới nâng bằng chứng lên mức khuyến nghị có causal estimate.

**Câu 12.** Đoạn khuyến nghị tham khảo:

> “Với nhóm đủ điều kiện dự kiến **15.000 người trong ba tuần**, reach giả định **70%**, và pilot riêng cho thấy chênh hoàn tất **+6 điểm phần trăm**, chương trình có khoảng **630 lượt hoàn tất tăng thêm kỳ vọng**. Theo margin **80.000 VND/lượt** và tổng chi **36 triệu**, cơ hội điểm khoảng **+14,4 triệu VND**, nằm trong ngân sách **40 triệu**. Dải thống kê lan truyền từ CI uplift, với các giả định khác cố định, là **−5,15 đến +33,95 triệu VND**; cận thấp xuống dưới điểm hòa vốn uplift **4,286 điểm phần trăm**. Stress case giảm reach/uplift/margin cho net **−12,3 triệu**, cho thấy chưa nên xem lợi ích dương là chắc chắn. Khuyến nghị xác minh assignment/chi phí và triển khai canary có holdout, đo lại conversion 7 ngày và guardrails trước khi mở rộng.”

## 21. Python tự kiểm độc lập bài tập: không dùng biến của ví dụ chính

Đoạn này chỉ cần **Python 3 và thư viện chuẩn `math`**, không cần đọc file hay dùng variables của chương trình nhắc đăng ký tháng 1. Nó cho phép người học tái hiện **toàn bộ bảng kết quả bài tập** và phát hiện nhầm đơn vị.

### 21.1. Tác động, CI, quy mô và chi phí

```python
import math

# PRACTICE CASE ONLY: pilot November / rollout February.
n0_p = 2500
n1_p = 2500
x0_p = 500
x1_p = 650

p0_p = x0_p/n0_p
p1_p = x1_p/n1_p
uplift_p = p1_p-p0_p
relative_lift_p = uplift_p/p0_p
se_p = math.sqrt(
    p0_p*(1-p0_p)/n0_p
    + p1_p*(1-p1_p)/n1_p
)
ci_p = (
    uplift_p-1.96*se_p,
    uplift_p+1.96*se_p,
)
assert math.isclose(p0_p,0.20)
assert math.isclose(p1_p,0.26)
assert math.isclose(uplift_p,0.06)
assert math.isclose(relative_lift_p,0.30)
assert math.isclose(se_p,0.011872657663724666)
assert math.isclose(ci_p[0],0.036729590979099655)
assert math.isclose(ci_p[1],0.08327040902090034)

eligible_p = 5000*3
reachable_p = eligible_p*0.70
baseline_p = reachable_p*p0_p
treatment_p = reachable_p*p1_p
extra_p = reachable_p*uplift_p

margin_p = 80_000
contact_cost_p = 2_000
fixed_p = 15_000_000
budget_p = 40_000_000

contribution_p = extra_p*margin_p
variable_p = reachable_p*contact_cost_p
spend_p = variable_p+fixed_p
net_p = contribution_p-spend_p
net_low_p = reachable_p*ci_p[0]*margin_p-spend_p
net_high_p = reachable_p*ci_p[1]*margin_p-spend_p

assert eligible_p == 15_000
assert math.isclose(reachable_p,10_500)
assert math.isclose(baseline_p,2_100)
assert math.isclose(treatment_p,2_730)
assert math.isclose(extra_p,630)
assert math.isclose(contribution_p,50_400_000)
assert math.isclose(variable_p,21_000_000)
assert math.isclose(spend_p,36_000_000)
assert math.isclose(net_p,14_400_000)
assert math.isclose(net_low_p,-5_147_143.57755629)
assert math.isclose(net_high_p,33_947_143.57755628)
assert spend_p <= budget_p

print("Rates:",p0_p,p1_p)
print("Absolute uplift and relative lift:",
      uplift_p,relative_lift_p)
print("CI:",ci_p)
print("Extra expected completions:",extra_p)
print("Net point VND:",net_p)
print("Conditional net band VND:",net_low_p,net_high_p)
```

### 21.2. Ngưỡng kinh doanh và stress case

```python
breakeven_p = spend_p/(reachable_p*margin_p)
assert math.isclose(breakeven_p,0.04285714285714286)
assert ci_p[0] < breakeven_p < uplift_p < ci_p[1]

adverse_reached = 15_000*0.60
adverse_extra = adverse_reached*0.04
adverse_contribution = adverse_extra*70_000
adverse_spend = adverse_reached*2_500+15_000_000
adverse_net = adverse_contribution-adverse_spend
assert adverse_reached == 9_000
assert adverse_extra == 360
assert adverse_contribution == 25_200_000
assert adverse_spend == 37_500_000
assert adverse_net == -12_300_000
assert adverse_spend <= 40_000_000

budget30 = 30_000_000
cap30 = (budget30-15_000_000)//2_000
net30 = cap30*0.06*80_000-budget30
assert cap30 == 7_500
assert math.isclose(net30,6_000_000)

# Sai lầm relative +6% thay absolute +6pp.
wrong_abs_effect = p0_p*0.06
wrong_extra = reachable_p*wrong_abs_effect
wrong_net = wrong_extra*margin_p-spend_p
assert math.isclose(wrong_abs_effect,0.012)
assert math.isclose(wrong_extra,126)
assert math.isclose(wrong_net,-25_920_000)

print("Breakeven absolute uplift:",breakeven_p)
print("Stress net:",adverse_net)
print("Net at budget30m (fixed-effect assumption):",net30)
print("Wrong net if mixing pp and relative:",wrong_net)
```

### 21.3. Vì sao một “nghiệm Python đúng” chưa đủ cho quyết định?

```text
Code có thể tính đúng:
  p0=20%; p1=26%; delta=6pp; SE≈0,01187;
  net=+14,4m; conditional low≈−5,15m;
  break-even≈4,286pp; stress net=−12,3m.

Nhưng code KHÔNG thể tự kiểm:
  - Randomization thực sự được vận hành đúng?
  - Margin 80k đã tính refund/churn/cannibalization?
  - Reach 70% có phù hợp tháng 2 và chính sách consent?
  - Ai được phép liên hệ và có opt-out mới?
  - Hiệu quả có giữ khi mở rộng sang người ít tương tác?
  - Doanh nghiệp có chấp nhận rủi ro net âm không?
```

Cần **quy trình dữ liệu, kiểm tra định danh, bằng chứng nhân quả, xác nhận tài chính và quyết định rủi ro**, không chỉ một notebook chạy qua assertions.

## 22. Checklist cuối: khuyến nghị có căn cứ và dải bất định đáng tin

### 22.1. Câu hỏi và quần thể

- [ ] Nêu rõ **quyết định** cần hỗ trợ (thử, mở rộng, dừng, ưu tiên) và horizon triển khai.
- [ ] Baseline chính sách **không làm** được định nghĩa cùng quần thể và outcome.
- [ ] Nêu **một đơn vị quan sát**: user, account, order, ticket hay user-week.
- [ ] Không nhầm số lượt event với số user unique; có quy tắc dedup và recirculation.
- [ ] Có nguồn, as-of, timezone, eligibility và policy version.
- [ ] Tách population **đủ điều kiện**, **có thể tiếp cận**, **thực sự được tiếp cận**.
- [ ] Consent/permission rõ, không giả reach=100% hay coi post-click như eligible pre-treatment.
- [ ] Kỳ forecast/pilot/rollout và window outcome đã được ghi bằng **ngày cụ thể**.
- [ ] Không lấy actual tương lai để nâng độ chắc chắn của quyết định tại một snapshot cũ.

### 22.2. Bằng chứng về tác động

- [ ] Biết chênh đo được là **tương quan, trước/sau, đối chứng quan sát hay randomized ITT**.
- [ ] Nếu gọi causal uplift, có design/assumptions và evidence tương ứng.
- [ ] Có assignment log, SRM check, outcome parity, label maturity/late-event policy.
- [ ] Cùng cửa sổ và xử lý attrition/missing giữa control/treatment.
- [ ] Không chỉ so người treatment **đã mở/đã click** với toàn control.
- [ ] Ghi **p0, p1, absolute uplift, relative lift** với nhãn đơn vị rõ.
- [ ] Biết khi random theo cluster hoặc có dependence thì phải tính SE khác.
- [ ] Biết nếu peeking, multiple testing hoặc model selection thì CI thông thường có thể không còn đủ.
- [ ] Phân khúc hiệu ứng được trình bày với sample size/uncertainty, tránh subgroup fishing.
- [ ] Nếu pilot và rollout khác channel/season/creative, nêu **transferability risk**.

### 22.3. Số học quy mô cơ hội

- [ ] Công thức `\mathrm{Extra}=Nr\Delta` có grain/đơn vị hợp lệ.
- [ ] Công thức `V=Nr\Delta m-Nrc-F` được kiểm và chỉ dùng khi assumptions phù hợp.
- [ ] Biên lợi nhuận là **contribution incremental**, không phải gross revenue nếu còn phí/hoàn tiền.
- [ ] Chi phí liên hệ tính cho **mọi người được treatment/được giao dịch vụ**, không chỉ người hoàn tất tăng thêm.
- [ ] Chi phí fixed tính **một lần theo horizon**, không bị bỏ qua/đếm đôi.
- [ ] Margin/cost/currency có provenance, đã hỏi Finance/Operations khi cần.
- [ ] Cùng thời gian tính giá trị và chi phí, tránh so cashflow 12 tháng với cost 4 tuần mà không discount.
- [ ] Có budget/capacity/eligible/consent constraints; không chi cho người không thể tiếp cận.
- [ ] Kiểm rounding: lượt tăng thêm là **kỳ vọng có thể thập phân**, không dùng số đã làm tròn để nhân tiền.
- [ ] Kiểm cùng mẫu số khi phân khúc, không lấy trung bình uplift không trọng số hoặc cộng double-count users.

### 22.4. Khoảng bất định và điều kiện ra quyết định

- [ ] Ghi rõ loại khoảng: **CI effect**, bootstrap interval, scenario stress hay predictive interval.
- [ ] Diễn giải đúng CI frequentist, không gọi là xác suất posterior nếu không có mô hình Bayesian.
- [ ] Có **SE, n, estimator, z/quantile, method và assumptions** để người khác tính lại.
- [ ] Khi lan truyền CI uplift sang net, nói rõ **N,r,m,c,F được giữ cố định**, không gọi đó là 95% full rollout P&L.
- [ ] Có scenario cho reach, margin, cost, fixed và transferability; stress cases không tự gán xác suất.
- [ ] Không giả các tham số độc lập nếu không có bằng chứng.
- [ ] Tính **uplift hòa vốn** và so với estimate/cận thấp, không chỉ so với zero-effect null.
- [ ] Kiểm ROI/return ratio có **định nghĩa rõ tử, mẫu**, không nhầm gross return với net return.
- [ ] Có thể nói “net kỳ vọng dương nhưng dải có thể âm” mà không che cận dưới.
- [ ] Có phân tích rủi ro out-of-distribution, bão hòa, người mới, chất lượng dữ liệu và hành động phụ.
- [ ] Không dùng kịch bản bất lợi/thuận lợi như quantile xác suất nếu không được hiệu chuẩn.

### 22.5. Từ báo cáo tới hành động có trách nhiệm

- [ ] Memo ghi **decision, evidence, estimate, range, assumptions, constraints, next measurement**.
- [ ] Tách **observed, estimated, forecast/assumed, recommended** trong bảng/slide.
- [ ] Nêu ai chịu trách nhiệm xác nhận số nguồn, effect, margin, cost và ngân sách.
- [ ] Nếu thông tin quan trọng thiếu, đề xuất **thử nghiệm thêm/canary/holdout** thay vì khẳng định chắc.
- [ ] Có guardrails về consent, spam/complaints, refund/churn, SLA và fairness.
- [ ] Có thời gian re-evaluation sau khi 7d outcome mature; không báo sớm như final.
- [ ] Giữ một log version của policy, treatment, forecast, cost model và final decision.
- [ ] Có phương án dừng/rollback khi rủi ro/cost vượt ngưỡng đã duyệt.
- [ ] Không cộng hai cơ hội nhắm cùng người và cùng outcome mà không xử lý overlap/interactions.
- [ ] **Không** biến việc viết Markdown và đọc lại tệp thành tuyên bố đã chạy thử nghiệm hay QA chuyên môn: các bước đó cần làm riêng.

### 22.6. Kết luận ghi nhớ

> “Quy mô cơ hội đáng tin không bắt đầu bằng ‘chúng ta có thể tăng 5%’ mà bắt đầu bằng **cần quyết định gì**, cho **ai**, với **hành động nào**, so **baseline nào**, vào **thời điểm nào**. Một công thức minh bạch là **người đủ điều kiện × tỷ lệ tiếp cận × tác động tăng thêm × giá trị đóng góp/lượt**, sau đó trừ đúng chi phí và xét ngân sách. Khoảng tin cậy của tác động là **một nguồn bất định**, không thay cho rủi ro dự báo population, mùa vụ, consent, unit economics hoặc thay đổi treatment. Cần trình bày cùng lúc **điểm ước lượng, khoảng có điều kiện, kịch bản stress và điểm hòa vốn**, rồi đề xuất phép thử/hành động để thu hẹp khoảng không chắc chắn quan trọng nhất.”

**Ghi nhớ cuối:** Trong ví dụ chính, pilot giả định có uplift **+4,8 điểm phần trăm** (CI 95% khoảng **+3,485 đến +6,115 điểm phần trăm**), quy mô cơ sở **38.400 người reachable**, cơ hội điểm **+104,384 triệu VND ròng**, nhưng kịch bản bất lợi **−47,8 triệu VND**. Không một con số nào trong đó tự bảo đảm doanh nghiệp sẽ thu lợi nhuận khi rollout. DATA_ANALYTICS dùng **mẫu số, ước lượng tác động, chi phí, ràng buộc, giả định và dải bất định có nguồn gốc rõ** để đưa ra một **khuyến nghị có căn cứ và có thể kiểm chứng**, thay vì một lời hứa tăng trưởng không thể kiểm toán.






