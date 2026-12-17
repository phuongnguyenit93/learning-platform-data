# Nhầm thay đổi tương đối với thay đổi theo điểm phần trăm

Một dashboard cho thấy tỷ lệ chuyển đổi tăng từ **4% lên 5%**. Có người báo cáo “tăng 1%”, người khác nói “tăng 25%”, còn người thứ ba nói “tăng 1 điểm phần trăm”. Cả ba cách nói có thể đang nhắc tới cùng hai con số, nhưng chỉ có cách diễn đạt rõ đơn vị và phép tính mới giúp người đọc hiểu đúng mức thay đổi.

Đây là một sai lầm phổ biến trong phân tích dữ liệu: nhầm **chênh lệch theo điểm phần trăm** (*percentage-point change*) với **thay đổi tương đối** (*relative percent change*). Nhầm lẫn này có thể làm hiệu quả chiến dịch, mức tăng trưởng, rủi ro hoặc kết quả A/B test trông lớn hơn hoặc nhỏ hơn thực tế.

Trong chương **Sai lầm thường gặp** của dịch vụ **DATA_ANALYTICS**, bài học này hướng dẫn cách tính, chọn cách diễn đạt và kiểm tra ngữ cảnh trước khi báo cáo. Các tên, số liệu và tình huống dưới đây là dữ liệu tổng hợp để học tập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phần trăm (%) và điểm phần trăm (percentage point, viết tắt là pp).
2. Tính chênh lệch tuyệt đối giữa hai tỷ lệ.
3. Tính thay đổi tương đối so với một baseline đã xác định.
4. Giải thích vì sao cùng một chênh lệch pp có thể tương ứng với mức tăng tương đối rất khác nhau.
5. Nhận biết trường hợp baseline bằng 0 hoặc gần 0 khiến relative change không xác định hoặc thiếu ổn định.
6. So sánh tỷ lệ có mẫu số và population nhất quán.
7. Trình bày uplift trong A/B test mà không gây hiểu lầm.
8. Tính và kiểm tra các chỉ số bằng SQL, Python và R.
9. Tách magnitude của thay đổi khỏi độ bất định và ý nghĩa thống kê.
10. Viết báo cáo có baseline, đơn vị, số đếm và khoảng thời gian rõ ràng.

## 2. Hai khái niệm cần tách biệt

Giả sử tỷ lệ chuyển đổi của một website là 4% ở kỳ trước và 5% ở kỳ này.

- **Chênh lệch điểm phần trăm:** lấy tỷ lệ mới trừ tỷ lệ cũ: 5% − 4% = **+1 điểm phần trăm**.
- **Thay đổi tương đối:** lấy phần chênh lệch chia cho tỷ lệ cũ: (5% − 4%) / 4% = **+25%**.

Điểm phần trăm đo khoảng cách trực tiếp giữa hai tỷ lệ. Thay đổi tương đối đo mức chênh lệch so với quy mô ban đầu.

> **Ví dụ 4% → 5%**
>
> - **+1 pp:** chênh lệch điểm phần trăm.
> - **+25%:** thay đổi tương đối so với baseline 4%.

Không nên viết “tăng 1%” nếu ý định là tăng 1 điểm phần trăm. Cụm “tăng 1%” thường được hiểu là thay đổi tương đối 1%, nên người đọc có thể diễn giải sai.

Nếu baseline là 4%, **tăng 1% tương đối** nghĩa là \(4\%\times1.01=4.04\%\), chỉ tăng 0,04 pp. Còn **tăng 1 pp** nghĩa là từ 4% lên 5%, tức tăng 25% tương đối.

## 3. Công thức và đơn vị

Ký hiệu:

- \(r_0\): tỷ lệ ban đầu (baseline).
- \(r_1\): tỷ lệ mới.

Nếu lưu tỷ lệ ở dạng số thập phân, ví dụ 4% được lưu là 0,04:

**Chênh lệch điểm phần trăm**

\[
\Delta_{\mathrm{pp}}=(r_1-r_0)\times100
\]

**Thay đổi tương đối**

\[
\Delta_{\mathrm{rel}}=
\frac{r_1-r_0}{r_0}\times100\%
\]

Nếu dữ liệu đã lưu theo đơn vị phần trăm, ví dụ 4 và 5 thay vì 0,04 và 0,05, chênh lệch pp là \(5-4=1\), còn relative change là \((5-4)/4=25\%\). Không nhân thêm 100 hai lần.

### 3.1. Bảng đối chiếu đơn vị

| Đại lượng | Cách tính | Đơn vị |
| --- | --- | --- |
| Tỷ lệ ban đầu | \(r_0\) | % |
| Tỷ lệ mới | \(r_1\) | % |
| Chênh lệch | \(r_1-r_0\) | Điểm phần trăm (pp), nếu tỷ lệ nhập theo % |
| Thay đổi tương đối | \((r_1-r_0)/r_0\) | % |

Một điểm phần trăm bằng 0,01 trên thang tỷ lệ thập phân. Ví dụ 0,04 lên 0,05 là tăng 0,01, tức 1 pp.

### 3.2. Tăng và giảm

| Ban đầu | Mới | Chênh lệch | Thay đổi tương đối |
| ---: | ---: | ---: | ---: |
| 4% | 5% | +1 pp | +25% |
| 12% | 15% | +3 pp | +25% |
| 20% | 15% | −5 pp | −25% |
| 50% | 45% | −5 pp | −10% |
| 80% | 84% | +4 pp | +5% |

Dấu của cả hai phép đo thường cùng chiều khi baseline dương: tỷ lệ tăng thì chênh lệch pp và relative change dương; tỷ lệ giảm thì cả hai âm. Độ lớn của hai con số không có cùng đơn vị và không nên so sánh trực tiếp.

## 4. Vì sao cùng một thay đổi pp có thể mang ý nghĩa tương đối khác nhau?

Hãy so sánh hai trường hợp đều tăng 2 điểm phần trăm:

| Baseline | Tỷ lệ mới | Chênh lệch | Thay đổi tương đối |
| ---: | ---: | ---: | ---: |
| 2% | 4% | +2 pp | +100% |
| 40% | 42% | +2 pp | +5% |

Khoảng cách tuyệt đối giống nhau, nhưng ở trường hợp đầu tỷ lệ mới gấp đôi baseline; ở trường hợp thứ hai mức tăng chỉ bằng 5% baseline.

Chiều ngược lại, cùng tăng 20% tương đối cũng có thể tạo ra số pp khác nhau:

| Baseline | Tỷ lệ mới sau khi tăng 20% | Chênh lệch |
| ---: | ---: | ---: |
| 5% | 6% | +1 pp |
| 30% | 36% | +6 pp |

Vì vậy, khi so sánh các chiến dịch, sản phẩm hoặc thị trường có baseline khác nhau, cần chọn thước đo theo câu hỏi. Relative change hữu ích để mô tả quy mô so với baseline; percentage-point change hữu ích để mô tả khoảng cách tỷ lệ và tính tác động trên một mẫu số chung.

## 5. Ví dụ tính từng bước

Một nhóm marketing theo dõi conversion rate:

| Kỳ | Lượt truy cập đủ điều kiện | Đơn chuyển đổi | Conversion rate |
| --- | ---: | ---: | ---: |
| Tháng trước | 1.000 | 80 | 8% |
| Tháng này | 1.000 | 90 | 9% |

Giả sử mỗi lượt truy cập đủ điều kiện được tính tối đa một lần chuyển đổi theo định nghĩa metric.

**Bước 1 — Tính tỷ lệ từng kỳ**

\[
r_0=\frac{80}{1000}=0.08=8\%
\]

\[
r_1=\frac{90}{1000}=0.09=9\%
\]

**Bước 2 — Tính chênh lệch điểm phần trăm**

\[
9\%-8\%=\boxed{+1\text{ pp}}
\]

**Bước 3 — Tính thay đổi tương đối**

\[
\frac{9\%-8\%}{8\%}\times100\%
=\boxed{+12.5\%}
\]

**Bước 4 — Diễn đạt**

> Conversion rate tăng từ 8% lên 9%, tương đương tăng 1 điểm phần trăm, hay tăng 12,5% so với tháng trước. Số đơn chuyển đổi tăng 10 trên 1.000 lượt truy cập đủ điều kiện.

Ba góc nhìn trả lời ba câu hỏi khác nhau:

- 1 pp: tỷ lệ đã dịch chuyển bao xa?
- 12,5%: mức dịch chuyển lớn bao nhiêu so với baseline?
- 10 đơn: số lượng chuyển đổi thay đổi bao nhiêu trong mẫu có cùng 1.000 lượt truy cập?

Không dùng số đơn tăng thêm để thay thế phép so sánh tỷ lệ nếu traffic giữa hai kỳ khác nhau.

## 6. Chọn đúng baseline

Relative change luôn phụ thuộc vào mẫu số ban đầu. Nếu không nêu baseline, con số tương đối thiếu ngữ cảnh.

Ví dụ tỷ lệ churn giảm từ 10% xuống 8%:

\[
\Delta_{\mathrm{pp}}=8\%-10\%=-2\text{ pp}
\]

\[
\Delta_{\mathrm{rel}}=
\frac{8\%-10\%}{10\%}\times100\%=-20\%
\]

Cách viết đúng: “Churn giảm 2 điểm phần trăm, tương đương giảm 20% so với baseline 10%.”

Không nên viết “churn giảm 20 điểm phần trăm” hoặc “giảm 2%” nếu chưa nói rõ đơn vị.

### 6.1. Baseline phải phù hợp với câu hỏi

Các lựa chọn thường gặp:

- Kỳ liền trước: so với tuần/tháng trước.
- Cùng kỳ năm trước: kiểm soát phần nào tính mùa vụ.
- Control group: so với nhóm đối chứng trong thử nghiệm.
- Target/plan: so với mục tiêu, không phải so với lịch sử.
- Pre-period trung bình: dùng khi một kỳ đơn lẻ quá nhiễu, nhưng cần nêu rõ cách tính.

Không chọn baseline chỉ vì nó làm kết quả trông tốt hơn. Xác định trước baseline phù hợp với quyết định và giữ nhất quán trong báo cáo.

### 6.2. Baseline bằng 0

Nếu tỷ lệ ban đầu bằng 0%, relative change:

\[
\frac{r_1-r_0}{r_0}
\]

không xác định vì chia cho 0. Ví dụ tỷ lệ tăng từ 0% lên 2% có thể báo cáo **+2 pp**, nhưng không thể nói “tăng bao nhiêu phần trăm tương đối” theo công thức thông thường.

Không thay mẫu số 0 bằng một số epsilon tùy ý để tạo ra relative change. Cách đó khiến kết quả phụ thuộc vào hằng số do analyst tự chọn.

### 6.3. Baseline gần 0

Khi baseline rất nhỏ, relative change có thể cực lớn dù chênh lệch pp nhỏ:

| Ban đầu | Mới | Chênh lệch | Thay đổi tương đối |
| ---: | ---: | ---: | ---: |
| 0,01% | 0,02% | +0,01 pp | +100% |
| 0,01% | 0,03% | +0,02 pp | +200% |

Trong trường hợp này, hãy báo cáo cả số đếm, mẫu số, chênh lệch pp và relative change; cân nhắc liệu baseline có đủ ổn định để dùng làm mẫu số hay không.

## 7. Thay đổi tương đối không đối xứng khi đảo chiều

Từ 20% giảm xuống 10%:

\[
\frac{10\%-20\%}{20\%}\times100\%=-50\%
\]

Từ 10% tăng trở lại 20%:

\[
\frac{20\%-10\%}{10\%}\times100\%=+100\%
\]

Hai tỷ lệ quay về cùng mức ban đầu, nhưng một chiều là giảm 50%, chiều ngược lại là tăng 100%. Đây không phải lỗi công thức: mẫu số baseline đã thay đổi.

Vì vậy, không cộng hoặc trừ các relative changes qua nhiều kỳ như thể chúng là điểm phần trăm. Nếu một chỉ số tăng 10% rồi giảm 10%, giá trị cuối bằng:

\[
1.10\times0.90=0.99
\]

tức thấp hơn ban đầu 1%, không phải bằng ban đầu.

## 8. Phân biệt thay đổi tỷ lệ với thay đổi số lượng

Tỷ lệ có cả tử số và mẫu số. Conversion rate có thể tăng vì số chuyển đổi tăng, traffic giảm, hoặc cả hai cùng thay đổi.

Ví dụ:

| Kỳ | Sessions | Conversions | Rate |
| --- | ---: | ---: | ---: |
| A | 2.000 | 100 | 5% |
| B | 1.000 | 60 | 6% |

Conversion rate tăng **1 pp**, relative change **+20%**. Nhưng số conversions giảm từ 100 xuống 60, tức giảm 40%. Chỉ nhìn tỷ lệ sẽ bỏ qua việc traffic đã giảm mạnh.

Khi báo cáo rate, nên nêu:

- Tử số: số sự kiện thành công/đối tượng đạt điều kiện.
- Mẫu số: population đủ điều kiện.
- Đơn vị phân tích: user, session, order, account hay event.
- Khoảng thời gian và timezone.
- Quy tắc loại trừ, deduplication và attribution.

Tử số và mẫu số phải khớp định nghĩa. Không chia số đơn hàng cho số người dùng rồi gọi đó là conversion rate nếu một người có thể tạo nhiều đơn và metric chưa được định nghĩa như vậy.

## 9. So sánh tỷ lệ giữa các nhóm

Khi tổng hợp nhiều khu vực, thiết bị hoặc phân khúc, không lấy trung bình đơn giản các tỷ lệ nhóm nếu quy mô mẫu khác nhau.

Ví dụ:

| Nhóm | Conversions | Eligible sessions | Rate |
| --- | ---: | ---: | ---: |
| A | 90 | 1.000 | 9% |
| B | 10 | 100 | 10% |

Trung bình không trọng số của hai tỷ lệ là:

\[
\frac{9\%+10\%}{2}=9.5\%
\]

Tỷ lệ gộp đúng theo tổng số session là:

\[
\frac{90+10}{1000+100}
=\frac{100}{1100}\approx9.09\%
\]

9,5% trả lời câu hỏi “trung bình hai tỷ lệ nhóm, coi hai nhóm có trọng số ngang nhau là bao nhiêu?”. 9,09% trả lời “tỷ lệ của toàn bộ 1.100 session là bao nhiêu?”. Hai câu hỏi khác nhau.

Nếu muốn so sánh thay đổi theo thời gian, phải xác định population/weighting có được giữ ổn định không. Thành phần traffic thay đổi có thể làm tỷ lệ tổng đổi dù tỷ lệ trong từng nhóm không đổi (hoặc ngược lại). Đây là một dạng bẫy tổng hợp liên quan đến Simpson's paradox.

## 10. Diễn giải uplift trong A/B test

Một thử nghiệm giao diện có hai nhóm:

| Nhóm | Eligible users | Conversions | Conversion rate |
| --- | ---: | ---: | ---: |
| Control | 10.000 | 400 | 4,0% |
| Treatment | 10.000 | 460 | 4,6% |

Giả sử mỗi user được randomize đúng một lần và outcome là nhị phân trong cùng một cửa sổ quan sát.

**Chênh lệch điểm phần trăm:**

\[
4.6\%-4.0\%=\boxed{+0.6\text{ pp}}
\]

**Relative lift so với control:**

\[
\frac{4.6\%-4.0\%}{4.0\%}\times100\%
=\boxed{+15\%}
\]

Cách báo cáo rõ:

> Treatment có conversion rate 4,6%, cao hơn control 4,0% **0,6 điểm phần trăm**, tương đương **relative lift 15%** so với control. Mỗi nhóm có 10.000 eligible users; treatment ghi nhận thêm 60 conversions trong mẫu thử nghiệm.

### 10.1. Đừng nhầm uplift với số chuyển đổi tăng thêm

Trong ví dụ trên, treatment có 60 conversions nhiều hơn control vì hai nhóm có cùng 10.000 users. Nếu quy mô nhóm khác nhau, so sánh raw conversion counts không cho biết nhóm nào có tỷ lệ tốt hơn.

Nếu uplift 0,6 pp được duy trì trên 100.000 eligible users, chênh lệch kỳ vọng theo ước lượng điểm là:

\[
100{,}000\times0.006=600
\]

Đó là **ước tính số chuyển đổi tăng thêm**, không phải bảo đảm chắc chắn sẽ có 600 conversions. Cần xét uncertainty, khả năng triển khai, traffic thực tế và việc hiệu quả có duy trì ngoài thử nghiệm hay không.

### 10.2. Xác định đúng đơn vị ngẫu nhiên hóa

Nếu randomization theo user, denominator nên đếm user đủ điều kiện và mỗi user chỉ đóng góp một kết quả theo định nghĩa. Không đếm nhiều sessions của cùng user như các quan sát độc lập nếu thử nghiệm được randomize theo user.

Trước khi tính uplift, kiểm tra:

- Assignment có ổn định theo đơn vị randomization không?
- Có sample ratio mismatch hoặc contamination giữa nhóm không?
- Mỗi đơn vị có được đếm đúng một lần không?
- Outcome window có giống nhau giữa hai nhóm không?
- Eligibility, bot filtering và attribution có nhất quán không?
- Có missing outcome hoặc late events khác nhau giữa nhóm không?

### 10.3. Relative lift có thể trông rất lớn khi control nhỏ

Nếu control 0,2% và treatment 0,3%, chênh lệch chỉ là +0,1 pp nhưng relative lift là +50%. Cần trình bày cả hai, số đếm và denominator. Không dùng headline “tăng 50%” một mình nếu nó khiến người đọc hình dung mức tăng tuyệt đối lớn hơn thực tế.

## 11. Magnitude, uncertainty và statistical significance

Chênh lệch pp và relative change mô tả **ước lượng hiệu ứng**, không nói mức chắc chắn của ước lượng.

Một kết quả cần tách ba câu hỏi:

1. **Magnitude:** tỷ lệ chênh bao nhiêu pp? Relative change bao nhiêu?
2. **Uncertainty:** khoảng tin cậy của chênh lệch rộng hay hẹp?
3. **Evidence:** thiết kế và kiểm định có hỗ trợ kết luận về khác biệt không?

Trong A/B test tỷ lệ, có thể báo cáo confidence interval cho **difference in proportions** theo đơn vị pp. Nếu báo relative lift, nên nêu rõ đó là tỷ lệ so với control và có thể kèm khoảng tin cậy phù hợp. Khi baseline nhỏ, khoảng tin cậy tương đối thường bất ổn hơn; ưu tiên diễn giải difference in proportions và số lượng.

Không được kết luận “tăng có ý nghĩa thống kê” chỉ vì relative lift dương hoặc chênh lệch pp dương. Cũng không nên kết luận “không có tác động” chỉ vì p-value lớn hơn ngưỡng; cần xem power, interval và effect size có ý nghĩa kinh doanh.

### 11.1. Ví dụ cùng uplift nhưng độ chắc chắn khác nhau

Hai thử nghiệm đều cho 4% lên 5%, tức +1 pp và +25% relative. Nhưng một thử nghiệm có 100 users mỗi nhóm, thử nghiệm còn lại có 100.000 users mỗi nhóm. Mức ước lượng điểm giống nhau, song độ bất định có thể rất khác.

Do đó, báo cáo cần có sample size, numerator, denominator và uncertainty. Không suy ra độ chắc chắn từ phần trăm thay đổi.

### 11.2. Practical significance

Một thay đổi có thể có ý nghĩa thống kê nhưng tác động kinh doanh nhỏ. Ngược lại, một hiệu ứng có magnitude đáng quan tâm nhưng thử nghiệm chưa đủ dữ liệu để kết luận. Hãy xác định trước **minimum practically important effect (MPE)** — mức tác động nhỏ nhất còn đáng quan tâm về kinh doanh — và **minimum detectable effect (MDE)** — mức hiệu ứng mà thiết kế thử nghiệm có khả năng phát hiện theo power/alpha đã chọn. Hai khái niệm liên quan nhưng không đồng nghĩa. Cần xét thêm chi phí triển khai và guardrail metrics.

## 12. Viết báo cáo để người đọc không hiểu sai

Một báo cáo tỷ lệ nên có:

| Thành phần | Ví dụ |
| --- | --- |
| Metric | Conversion rate |
| Baseline | Control 4,0% |
| New/treatment | Treatment 4,6% |
| Absolute difference | +0,6 pp |
| Relative change | +15% so với control |
| Numerator/denominator | 460/10.000 và 400/10.000 |
| Period/population | Eligible users trong cùng outcome window |
| Uncertainty | Confidence interval/test result nếu phù hợp |
| Caveat | Kết quả phụ thuộc thiết kế, sample và eligibility |

### 12.1. Ví dụ câu tốt và câu dễ gây hiểu lầm

| Cách viết | Đánh giá |
| --- | --- |
| “Tỷ lệ tăng 1%” | Mơ hồ: 1% tương đối hay 1 pp? |
| “Tỷ lệ tăng 1 điểm phần trăm, từ 4% lên 5%” | Rõ chênh lệch |
| “Tăng 25% tương đối so với baseline 4%” | Rõ phép so sánh |
| “Tăng 25 điểm phần trăm” | Sai đơn vị trong ví dụ 4% → 5% |
| “Conversions tăng 25%” | Chỉ đúng nếu đang nói số conversions và phép tính thực sự cho ra 25% |

### 12.2. Chọn thước đo theo quyết định

- Muốn biết tỷ lệ đã thay đổi bao nhiêu trên thang 0–100%: báo **pp**.
- Muốn biết thay đổi lớn bao nhiêu so với mức ban đầu: báo **relative %**.
- Muốn biết tác động số lượng: báo **counts** hoặc expected incremental count.
- Muốn biết mức chắc chắn: báo **confidence interval/test evidence**.
- Muốn biết kết quả có đáng triển khai: thêm chi phí, lợi ích, guardrails và MPE.

Không có một thước đo duy nhất thay thế được tất cả các câu hỏi này.

## 13. Các trường hợp đặc biệt

### 13.1. Tỷ lệ có baseline bằng 0

Như mục 6.2, relative change không xác định. Báo chênh lệch pp, số đếm và denominator. Nếu không có baseline quan sát được, đừng tự tạo một mẫu số giả.

### 13.2. Baseline âm hoặc đi qua 0

Với metric có thể âm như profit margin, net return hoặc net growth, relative change theo công thức thông thường có thể gây hiểu lầm khi baseline âm hoặc hai kỳ đổi dấu. Ví dụ từ −2 lên −1 là cải thiện 1 đơn vị nhưng phép chia cho −2 cho ra relative change âm 50%, trái với cách người đọc thường hiểu “tăng/giảm”.

Trong trường hợp này, ưu tiên báo **absolute difference** theo đơn vị metric, nêu rõ dấu và baseline. Chỉ dùng relative change nếu có quy ước nghiệp vụ được thống nhất.

### 13.3. Tỷ lệ bị giới hạn trong khoảng 0–100%

Một conversion rate từ 90% lên 95% tăng 5 pp nhưng relative change chỉ khoảng 5,56%. Gần trần 100%, khả năng tăng tuyệt đối bị giới hạn; cần xem ceiling effect và mức cải thiện khả thi.

### 13.4. Tỷ lệ phần trăm không phải lúc nào cũng là xác suất

Margin, discount rate, share of revenue và growth rate đều có thể được biểu diễn bằng %. Nhưng ý nghĩa, miền giá trị và cách xác định denominator khác nhau. Trước khi dùng công thức, phải hiểu metric definition và baseline có ý nghĩa không.

## 14. SQL: tính chênh lệch pp và relative change

Giả sử bảng `experiment_units` có một dòng cho mỗi đơn vị randomization đủ điều kiện, `variant` là nhóm thử nghiệm và `converted` là boolean không NULL. Truy vấn PostgreSQL:

~~~sql
WITH variant_rates AS (
  SELECT
    variant,
    COUNT(*) AS eligible_units,
    COUNT(*) FILTER (
      WHERE converted IS TRUE
    ) AS conversions,
    100.0 * COUNT(*) FILTER (
      WHERE converted IS TRUE
    ) / NULLIF(COUNT(*), 0) AS rate_pct
  FROM experiment_units
  WHERE is_eligible IS TRUE
  GROUP BY variant
),
comparison AS (
  SELECT
    MAX(rate_pct) FILTER (
      WHERE variant = 'control'
    ) AS control_rate_pct,
    MAX(rate_pct) FILTER (
      WHERE variant = 'treatment'
    ) AS treatment_rate_pct,
    MAX(eligible_units) FILTER (
      WHERE variant = 'control'
    ) AS control_units,
    MAX(eligible_units) FILTER (
      WHERE variant = 'treatment'
    ) AS treatment_units
  FROM variant_rates
)
SELECT
  control_rate_pct,
  treatment_rate_pct,
  treatment_rate_pct - control_rate_pct
    AS change_percentage_points,
  100.0 * (
    treatment_rate_pct - control_rate_pct
  ) / NULLIF(control_rate_pct, 0)
    AS relative_change_pct,
  control_units,
  treatment_units
FROM comparison;
~~~

`change_percentage_points` và `relative_change_pct` có tên cột riêng để tránh nhập nhằng. Nếu control rate bằng 0, relative change trả về NULL do `NULLIF`; không thay NULL bằng 0.

Truy vấn giả định:

- Mỗi dòng là một đơn vị độc lập đúng theo randomization unit.
- `is_eligible` đã áp dụng cùng một eligibility rule cho các nhóm.
- `converted` đã được xác định trong cùng outcome window.
- Không có duplicate assignment hoặc cross-variant contamination.

Nếu dữ liệu ở cấp event/session, hãy tổng hợp về randomization unit trước khi tính tỷ lệ. Không dùng `COUNT(*)` làm denominator nếu mỗi user có thể có nhiều dòng.

## 15. Python: tính hai loại thay đổi riêng biệt

Ví dụ dùng pandas, tỷ lệ được lưu dưới dạng số thập phân:

~~~python
import pandas as pd

results = pd.DataFrame([
    {
        "variant": "control",
        "eligible_users": 10_000,
        "conversions": 400,
    },
    {
        "variant": "treatment",
        "eligible_users": 10_000,
        "conversions": 460,
    },
])

if (results["eligible_users"] <= 0).any():
    raise ValueError("Denominator must be positive")

results["rate"] = (
    results["conversions"] / results["eligible_users"]
)

rates = results.set_index("variant")["rate"]
control = float(rates.loc["control"])
treatment = float(rates.loc["treatment"])

change_pp = (treatment - control) * 100
relative_change_pct = (
    None
    if control == 0
    else (treatment - control) / control * 100
)

print(f"Control: {control * 100:.2f}%")
print(f"Treatment: {treatment * 100:.2f}%")
print(f"Difference: {change_pp:+.2f} pp")
if relative_change_pct is None:
    print("Relative change: undefined (baseline is 0)")
else:
    print(f"Relative change: {relative_change_pct:+.2f}%")
~~~

Kết quả mong đợi:

~~~text
Control: 4.00%
Treatment: 4.60%
Difference: +0.60 pp
Relative change: +15.00%
~~~

Trong production, cần xác minh mỗi variant tồn tại đúng một lần sau khi tổng hợp, numerator không lớn hơn denominator nếu outcome là nhị phân, và sample unit khớp randomization unit. Không dùng code để che một baseline bằng 0; trả trạng thái undefined và giải thích trong báo cáo.

### 15.1. Hàm dùng lại cho hai tỷ lệ

~~~python
def compare_rates(old_rate: float, new_rate: float) -> dict:
    for name, value in (
        ("old_rate", old_rate),
        ("new_rate", new_rate),
    ):
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1")

    change_pp = (new_rate - old_rate) * 100
    relative = (
        None
        if old_rate == 0
        else (new_rate - old_rate) / old_rate * 100
    )

    return {
        "old_rate_pct": old_rate * 100,
        "new_rate_pct": new_rate * 100,
        "change_pp": change_pp,
        "relative_change_pct": relative,
    }

example = compare_rates(0.04, 0.05)
assert example["change_pp"] == 1.0
assert example["relative_change_pct"] == 25.0

zero_baseline = compare_rates(0.0, 0.02)
assert zero_baseline["change_pp"] == 2.0
assert zero_baseline["relative_change_pct"] is None
~~~

Hàm này giả định đầu vào là tỷ lệ nằm trong [0, 1]. Không dùng nguyên xi cho margin hoặc metric có thể âm; cần định nghĩa phép so sánh phù hợp cho metric đó.

## 16. R: so sánh tỷ lệ

Ví dụ base R với hai nhóm thử nghiệm:

~~~r
results <- data.frame(
  variant = c("control", "treatment"),
  eligible_users = c(10000, 10000),
  conversions = c(400, 460)
)

stopifnot(
  all(results$eligible_users > 0),
  all(results$conversions >= 0),
  all(results$conversions <= results$eligible_users)
)

results$rate <- (
  results$conversions / results$eligible_users
)

control <- results$rate[results$variant == "control"]
treatment <- results$rate[results$variant == "treatment"]

stopifnot(length(control) == 1, length(treatment) == 1)

change_pp <- (treatment - control) * 100
relative_change_pct <- if (control == 0) {
  NA_real_
} else {
  (treatment - control) / control * 100
}

data.frame(
  control_rate_pct = control * 100,
  treatment_rate_pct = treatment * 100,
  change_pp = change_pp,
  relative_change_pct = relative_change_pct
)
~~~

Kết quả là 4,0%, 4,6%, +0,6 pp và +15%. Trong R, dùng NA để biểu diễn relative change không xác định khi baseline bằng 0; không ép giá trị này thành 0.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Gọi 4% lên 5% là tăng 1% | Nhầm pp với relative % | Ghi +1 pp và +25% relative |
| Gọi +25% là +25 pp | Nhầm đơn vị | Ghi rõ hai đại lượng |
| Không nêu baseline | Relative change không có mẫu số rõ | Nêu kỳ/nhóm baseline |
| Chia cho baseline bằng 0 | Relative change undefined | Báo pp, counts và denominator |
| Thay baseline 0 bằng epsilon | Kết quả phụ thuộc hằng số tùy ý | Không tính relative change chuẩn |
| Chỉ báo relative lift khi baseline rất nhỏ | Con số có thể gây ấn tượng sai | Báo cả pp và số đếm |
| So raw counts giữa nhóm có quy mô khác | Bỏ qua denominator | So rates với population đúng |
| Dùng denominator khác nhau giữa kỳ | Metric không còn cùng định nghĩa | Chuẩn hóa eligibility |
| Tính tỷ lệ ở cấp session khi randomize theo user | Đếm lặp và sai uncertainty | Tổng hợp theo randomization unit |
| Lấy trung bình không trọng số các rate | Không bằng pooled rate | Chọn trọng số theo câu hỏi |
| Cộng relative changes qua nhiều kỳ | Relative changes compounding | Nhân các hệ số thay đổi |
| Dùng relative change cho baseline âm | Dấu và ý nghĩa dễ gây hiểu nhầm | Báo absolute difference hoặc quy ước rõ |
| Chỉ báo magnitude, không có uncertainty | Không biết độ chắc chắn | Kèm interval/sample size |
| Xem p-value như kích thước hiệu ứng | Trộn evidence với magnitude | Báo effect size riêng |
| Chọn baseline sau khi xem kết quả | Có thể cherry-pick | Định nghĩa baseline trước |
| Làm tròn tỷ lệ quá sớm | Sai số lan vào phép tính | Tính từ số đếm đầy đủ, làm tròn cuối |
| So tỷ lệ nhóm khi thành phần traffic đổi | Có thể gặp Simpson's paradox | Báo theo segment và pooled rate |
| Dùng “tăng” cho mọi số âm | Có thể nhầm cải thiện với tăng giá trị | Nêu metric, dấu và hướng tốt/xấu |
| Không ghi outcome window | Tử số giữa các nhóm không tương thích | Khóa attribution/window |
| Dùng tỷ lệ thay cho số lượng kinh doanh | Bỏ qua scale/traffic | Báo cả rate và count |

## 18. Bài tập thực hành

Các bài **1–20** dùng tình huống tổng hợp độc lập. Tất cả tỷ lệ được hiểu là phần trăm trừ khi đề bài nói rõ dạng số thập phân.

### Bài 1 — Chênh lệch và relative change

Một conversion rate tăng từ 4% lên 5%. Tính chênh lệch pp và thay đổi tương đối.

### Bài 2 — Baseline khác nhau

Tỷ lệ tăng từ 12% lên 15%. Tính hai loại thay đổi.

### Bài 3 — Tỷ lệ giảm

Churn rate giảm từ 20% xuống 15%. Tính chênh lệch pp và relative change.

### Bài 4 — Cùng số pp

So sánh 2% lên 4% với 40% lên 42%. Vì sao cùng +2 pp nhưng relative change khác nhau?

### Bài 5 — Cùng relative change

Tính tỷ lệ mới và số pp tăng khi baseline lần lượt là 5% và 30%, cùng tăng 20% tương đối.

### Bài 6 — Baseline bằng 0

Một tỷ lệ tăng từ 0% lên 2%. Có thể tính relative change theo công thức thông thường không? Nên báo cáo thế nào?

### Bài 7 — Baseline rất nhỏ

Tỷ lệ tăng từ 0,01% lên 0,03%. Tính chênh lệch pp và relative change. Vì sao cần thận trọng?

### Bài 8 — Gần ceiling

Tỷ lệ tăng từ 90% lên 95%. Tính chênh lệch pp và relative change.

### Bài 9 — Giảm churn

Churn giảm từ 10% xuống 8%. Viết một câu báo cáo có đủ đơn vị và baseline.

### Bài 10 — Rate và count khác chiều

Kỳ A có 2.000 sessions và 100 conversions; kỳ B có 1.000 sessions và 60 conversions. Tính rates, chênh lệch pp, relative change và thay đổi số conversions.

### Bài 11 — Trung bình tỷ lệ

Nhóm A có 90/1.000 conversions; nhóm B có 10/100. Tính trung bình không trọng số của hai rate và pooled rate. Hai số trả lời câu hỏi nào?

### Bài 12 — A/B uplift

Control có 400/10.000 conversions; treatment có 460/10.000. Tính uplift pp và relative lift.

### Bài 13 — Denominator khác nhau

Control có 400/10.000 conversions; treatment có 500/20.000. Dựa vào counts và rates, nhóm nào có nhiều conversions hơn và nhóm nào có conversion rate cao hơn?

### Bài 14 — Expected incremental conversions

Nếu chênh lệch treatment-control là +0,6 pp và có 100.000 eligible users, số conversions tăng thêm theo ước lượng điểm là bao nhiêu?

### Bài 15 — Sample size và uncertainty

Hai thử nghiệm cùng cho 4% lên 5%. Thử nghiệm A có 100 users mỗi nhóm, thử nghiệm B có 100.000 users mỗi nhóm. Có thể kết luận hai kết quả chắc chắn như nhau không? Vì sao?

### Bài 16 — Thay đổi liên tiếp

Một metric tăng 10% tương đối rồi giảm 10% tương đối. Giá trị cuối thay đổi bao nhiêu so với ban đầu?

### Bài 17 — Baseline âm

Net margin chuyển từ −2% lên −1%. Chênh lệch tuyệt đối là bao nhiêu pp? Vì sao relative change thông thường không phải cách diễn giải tốt?

### Bài 18 — Chọn cách diễn đạt

Một dashboard ghi “conversion tăng 25%”, từ 4% lên 5%. Viết lại câu sao cho người đọc không nhầm pp và relative %.

### Bài 19 — Kiểm tra SQL

Một bảng có nhiều dòng session cho mỗi user, nhưng experiment randomize theo user. Vì sao không nên dùng trực tiếp COUNT(*) làm denominator? Cần làm gì trước?

### Bài 20 — Báo cáo hoàn chỉnh

Viết 4–6 câu cho A/B test control 4,0% (400/10.000), treatment 4,6% (460/10.000). Nêu pp, relative lift, counts, sample và giới hạn của kết luận.

## 19. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 20 bài tập</summary>

**Bài 1:** Chênh lệch \(5\%-4\%=+1\) pp. Relative change \(1/4\times100\%=+25\%\).

**Bài 2:** Chênh lệch \(15\%-12\%=+3\) pp. Relative change \(3/12\times100\%=+25\%\).

**Bài 3:** Chênh lệch \(15\%-20\%=-5\) pp. Relative change \(-5/20\times100\%=-25\%\). Churn giảm 5 điểm phần trăm, tương đương giảm 25% so với baseline 20%.

**Bài 4:** 2% lên 4% là +2 pp và relative +100%. 40% lên 42% là +2 pp và relative +5%. Chênh lệch pp giống nhau nhưng mẫu số baseline khác nhau.

**Bài 5:** Baseline 5% tăng tương đối 20% thành \(5\%\times1.2=6\%\), tức +1 pp. Baseline 30% thành \(30\%\times1.2=36\%\), tức +6 pp.

**Bài 6:** Không. Công thức relative change chia cho baseline 0 nên không xác định. Báo “tăng 2 điểm phần trăm, từ 0% lên 2%”, kèm số đếm và denominator; không thay baseline bằng epsilon tùy ý.

**Bài 7:** Chênh lệch \(0.03\%-0.01\%=+0.02\) pp. Relative change \(0.02/0.01\times100\%=+200\%\). Cần thận trọng vì baseline rất nhỏ; nên báo số đếm, denominator và uncertainty.

**Bài 8:** Chênh lệch \(95\%-90\%=+5\) pp. Relative change \(5/90\times100\%\approx+5.56\%\).

**Bài 9:** Ví dụ: “Churn rate giảm từ 10% xuống 8%, tức giảm 2 điểm phần trăm, tương đương giảm 20% so với baseline 10%.”

**Bài 10:** Kỳ A: \(100/2000=5\%\). Kỳ B: \(60/1000=6\%\). Chênh lệch rate là +1 pp; relative change là \(1/5=+20\%\). Số conversions giảm từ 100 xuống 60, tức giảm 40%. Rate tăng nhưng count giảm vì sessions giảm.

**Bài 11:** Rate A = 9%; rate B = 10%. Trung bình không trọng số là \((9\%+10\%)/2=9.5\%\). Pooled rate là \((90+10)/(1000+100)=100/1100\approx9.09\%\). Số đầu coi hai nhóm có trọng số ngang nhau; số sau là tỷ lệ trên toàn bộ 1.100 đơn vị.

**Bài 12:** Control = 4,0%; treatment = 4,6%. Uplift = +0,6 pp. Relative lift \(0.6/4.0\times100\%=+15\%\).

**Bài 13:** Treatment có nhiều conversions hơn: 500 so với 400. Nhưng treatment rate \(500/20000=2.5\%\), thấp hơn control \(400/10000=4.0\%\). Chênh lệch treatment-control là −1,5 pp; relative change so với control là \(-1.5/4=-37.5\%\). Count nhiều hơn vì sample lớn gấp đôi.

**Bài 14:** \(100{,}000\times0.006=600\) conversions tăng thêm theo ước lượng điểm, nếu traffic đủ điều kiện và hiệu ứng thử nghiệm có thể áp dụng cho population đó. Đây không phải bảo đảm kết quả.

**Bài 15:** Không. Cùng point estimate nhưng thử nghiệm với 100 users mỗi nhóm thường có uncertainty lớn hơn nhiều so với 100.000 users mỗi nhóm. Cần xem confidence interval, thiết kế randomization, independence, sample quality và power; không thể kết luận chắc chắn chỉ từ point estimate.

**Bài 16:** Lấy giá trị ban đầu là 1. Sau hai thay đổi, giá trị là \(1\times1.10\times0.90=0.99\). Kết quả cuối thấp hơn ban đầu 1%, không phải 0%.

**Bài 17:** Chênh lệch tuyệt đối là \(-1\%-(-2\%)=+1\) pp. Công thức relative change cho \(({-1}-({-2}))/{-2}=-50\%\), nhưng dấu âm có thể bị hiểu là suy giảm trong khi margin đã cải thiện (ít âm hơn). Nên báo absolute difference +1 pp và giải thích metric chuyển từ −2% lên −1%.

**Bài 18:** “Conversion rate tăng từ 4% lên 5%, tương đương +1 điểm phần trăm và +25% tương đối so với baseline 4%.”

**Bài 19:** COUNT(*) ở cấp session đếm một user nhiều lần, trong khi randomization và outcome được xác định ở cấp user. Cần deduplicate/aggregate về một dòng cho mỗi user theo eligibility và outcome window đã định nghĩa, rồi tính numerator/denominator trên cùng population.

**Bài 20:** Ví dụ: “Control ghi nhận 400 conversions trên 10.000 eligible users, tương đương 4,0%. Treatment ghi nhận 460/10.000, tương đương 4,6%. Treatment cao hơn control 0,6 điểm phần trăm, tương đương relative lift 15% so với control. Chênh lệch raw trong mẫu là 60 conversions. Kết quả này là point estimate; cần xem confidence interval, kiểm tra randomization/eligibility và guardrail metrics trước khi kết luận triển khai. Kết luận chỉ áp dụng cho population, outcome window và điều kiện thử nghiệm đã xác định.”

</details>

## 20. Checklist trước khi công bố một thay đổi tỷ lệ

- [ ] Metric được định nghĩa rõ và có owner.
- [ ] Tử số và mẫu số được mô tả.
- [ ] Đơn vị phân tích là user/session/order/account/event đã xác định.
- [ ] Eligibility rule giống nhau giữa các kỳ/nhóm.
- [ ] Khoảng thời gian và timezone rõ ràng.
- [ ] Attribution/outcome window nhất quán.
- [ ] Duplicate, bots và missing outcomes được xử lý nhất quán.
- [ ] Baseline được nêu rõ và phù hợp câu hỏi.
- [ ] Tỷ lệ ban đầu và tỷ lệ mới được hiển thị.
- [ ] Chênh lệch pp được tính bằng tỷ lệ mới trừ tỷ lệ cũ.
- [ ] Relative change dùng baseline làm mẫu số.
- [ ] Baseline bằng 0 được xử lý là undefined, không thay bằng epsilon.
- [ ] Baseline rất nhỏ được cảnh báo và kèm số đếm.
- [ ] Baseline âm hoặc đổi dấu được diễn giải theo đơn vị metric.
- [ ] Không nhầm số lượng sự kiện với tỷ lệ sự kiện.
- [ ] Pooled rate dùng tổng numerator/tổng denominator.
- [ ] Không lấy trung bình không trọng số nếu câu hỏi cần tỷ lệ tổng thể.
- [ ] Với A/B test, denominator khớp randomization unit.
- [ ] Magnitude được tách khỏi confidence interval/p-value.
- [ ] Sample size và numerator/denominator được cung cấp.
- [ ] Relative changes qua nhiều kỳ được compounding, không cộng thẳng.
- [ ] Làm tròn ở bước trình bày, không làm tròn sớm khi tính.
- [ ] Câu báo cáo ghi rõ pp hoặc % tương đối.
- [ ] Expected incremental counts được gắn với traffic/population giả định.
- [ ] Guardrails và practical significance được xem xét trước quyết định.

## 21. Ghi nhớ

Khi một tỷ lệ thay đổi, hãy luôn hỏi **đang đo khoảng cách tuyệt đối hay mức thay đổi so với baseline?**

**Điểm phần trăm** là phép trừ hai tỷ lệ. Từ 4% lên 5% là +1 pp.

**Thay đổi tương đối** lấy chênh lệch chia cho baseline. Từ 4% lên 5% là +25% tương đối.

Hai con số bổ sung cho nhau. Điểm phần trăm cho biết tỷ lệ dịch chuyển bao xa; relative change cho biết mức dịch chuyển so với quy mô ban đầu. Cả hai đều cần số đếm, denominator, population và khoảng thời gian để có ý nghĩa.

Với dịch vụ **DATA_ANALYTICS**, một báo cáo đáng tin cậy không chỉ ghi “tăng 25%”. Nó phải nói rõ tỷ lệ tăng từ mức nào lên mức nào, chênh lệch bao nhiêu pp, baseline là gì, số lượng và mẫu số ra sao, và độ bất định có thể ảnh hưởng kết luận thế nào. Cách diễn đạt chính xác giúp người ra quyết định không phóng đại hoặc đánh giá thấp tác động thực tế.
