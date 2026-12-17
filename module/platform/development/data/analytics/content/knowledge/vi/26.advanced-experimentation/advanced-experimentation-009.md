# Điều tra sai lệch tỷ lệ phân nhóm trước khi diễn giải kết quả thử nghiệm

## 1. Vì sao phải kiểm tra tỷ lệ phân nhóm trước khi đọc hiệu ứng?

Trong **DATA_ANALYTICS**, một A/B test nhằm chuyển câu hỏi kinh doanh thành bằng chứng để quyết định có nên triển khai sản phẩm. Ví dụ, giao diện gợi ý sản phẩm mới có thể có tỷ lệ booking confirmed cao hơn giao diện cũ. Nhưng nếu một nhánh bị **mất nhiều người dùng khỏi tập phân tích**, hoặc hệ thống không gán đúng tỷ lệ thiết kế, chênh lệch quan sát có thể không còn đáng tin.

**Sample Ratio Mismatch (SRM)** là cảnh báo rằng số đơn vị ở các nhánh **lệch so với phân bổ kỳ vọng từ cơ chế ngẫu nhiên hóa**, vượt mức biến động ngẫu nhiên có thể chấp nhận theo phép thử phù hợp. SRM không phải kiểm định về hiệu quả của feature. Nó là **kiểm tra sức khỏe của việc phân bổ và ghi nhận dữ liệu**.

Có ba tình huống rất khác nhau:

1. **SRM ngay ở assignment:** thuật toán bucket, chính sách eligibility hoặc log assignment có thể sai.
2. **Assignment cân bằng nhưng bảng outcome lệch:** nguồn dữ liệu bị thiếu hoặc bộ lọc sau randomization đã chọn mẫu khác nhau.
3. **Tỷ lệ được đo khác 50/50 nhưng đúng thiết kế:** thí nghiệm thật ra phân 25/75, có strata khác nhau, ramp hoặc cluster randomization; người phân tích đang đặt **sai expected ratio**.

Điều tra đúng phải tìm **tầng đầu tiên** xuất hiện chênh lệch, không tự quy mọi lệch tỷ lệ cho lỗi hash. Một cảnh báo SRM có p-value rất nhỏ cũng **không chứng minh feature có hay không có tác động**. Ngược lại, một SRM test không có ý nghĩa thống kê **không chứng minh mọi khía cạnh randomization và tracking đều đúng**.

Bài này thuộc chương **Thử nghiệm nâng cao**. Người học sẽ xác định phân bổ kỳ vọng, kiểm định binomial/chi-square, đọc funnel theo tầng, kiểm tra missingness, thực hiện tính toán trong **Python hoặc R** và viết khuyến nghị kinh doanh có căn cứ thay vì dựa vào một con số uplift.

## 2. Mục tiêu học tập và quy tắc diễn giải

Sau bài học, bạn cần làm được:

- Định nghĩa **randomization unit**, cohort, thời điểm t0, outcome và **tỷ lệ phân bổ theo metadata thật của thử nghiệm**.
- Tách assignment, eligibility, exposure, outcome completeness và analyzed sample.
- Tính **expected counts**, Pearson chi-square và exact binomial p-value trong điều kiện đúng mô hình.
- Phân biệt **assignment SRM** với **differential attrition** hoặc post-treatment selection.
- Kiểm tra phân tầng theo thời gian, market, platform, app version và experiment layer.
- Đối soát user identity, anti-join, JOIN fanout, late-arriving events, source_complete và tính trưởng thành của outcome.
- Tính **logical bounds** cho ITT risk difference khi outcome nhị phân còn thiếu.
- Đưa ra quyết định debug, sửa nguồn, dừng hoặc tiếp tục thử nghiệm theo mức độ chứng cứ.

**Không có công thức nào cứu được một estimand chưa được định nghĩa đúng.** Đầu tiên phải biết thử nghiệm randomize đối tượng nào, lúc nào và chính sách phân bổ ra sao. Sau đó mới chọn phép kiểm định.

## 3. Hợp đồng A/B test cho tình huống xuyên suốt

Tình huống **giả định phục vụ đào tạo**: một nền tảng đặt thuê thử khối gợi ý danh mục trên màn hình tìm kiếm. Outcome chính là **người dùng có ít nhất một booking confirmed hợp lệ trong bảy ngày kể từ lần đủ điều kiện đầu tiên**.

| Thành phần | Quy ước |
| --- | --- |
| Đơn vị randomization | Một **canonical_user_id**, không phải event hoặc phiên |
| Cohort | User đủ điều kiện tại t0, xác định **trước cơ hội tiếp xúc tính năng** |
| A / Z=0 | Giao diện hiện tại |
| B / Z=1 | Giao diện có khối gợi ý |
| Tỷ lệ kỳ vọng | **A=50%, B=50% trong experiment**, theo Bernoulli bucketing giả định |
| Thời điểm t0 | Trước exposure đầu tiên; assignment giữ cố định |
| Kết quả Y | 1 nếu ≥1 confirmed trong 7 ngày, 0 khi đủ cửa sổ và source COMPLETE mà không confirmed |
| Thiếu outcome | **NA**, không được mặc định 0 |
| Grain phân tích | Một dòng/user đã randomize, một kết quả Y/user |
| Estimand chính | **ITT difference in confirmed probability** trên mọi assigned-eligible user |
| Cỡ mẫu minh họa | **12.000 người**, kế hoạch 6.000 A/6.000 B |

Các con số là **dữ liệu tổng hợp**, không phải quan sát thực tế của bất kỳ doanh nghiệp nào. Bài giả định tất cả user đã trưởng thành bảy ngày, nhưng chất lượng nguồn booking khác nhau giữa nhánh — đây chính là tình huống cần điều tra.

Khi kiểm tra dữ liệu thật, cần lưu experiment_id, version, allocation policy, canonical identity, assignment_at, cohort_start, booking_id, confirmed_at và trạng thái source completeness. Cùng một user có thể có nhiều booking nhưng outcome vẫn chỉ là **một giá trị 0/1**.

## 4. Randomization unit khác event, exposure và đơn vị phân tích

Đừng trộn những số đếm sau:

| Đơn vị được đếm | Ý nghĩa | Có dùng cho assignment SRM? |
| --- | --- | --- |
| **Unique assigned user** | Một ID được gán A hoặc B trước outcome | **Có**, nếu randomize theo user |
| **Exposed user** | Người thực sự nhìn thấy giao diện | Không mặc định: exposure có thể phụ thuộc treatment |
| **Session** | Nhiều phiên trên một user | Không, nếu gán theo user |
| **Event** | Render, click, request, retry, pageview | Không, vì một user có thể có nhiều event |
| **Booking** | Kết quả giao dịch, có thể nhiều booking/user | Không |
| **Store/market** | Đơn vị cluster nếu randomize theo cụm | **Có ở cấp cluster** nếu đó là đơn vị gán |

Một người dùng A mở ứng dụng năm lần và người B mở một lần có thể làm event ratio 5/1 dù assignment là 1/1. Nếu feature làm tăng số phiên, kiểm tra SRM trên sessions vừa sai grain vừa có thể báo **hiệu ứng hành vi thành lỗi randomization**.

Ngược lại, tỷ lệ assignment 50/50 không chứng minh user không từng thấy cả hai biến thể do lỗi cookie hoặc identity. Phải kiểm tra **assignment consistency** và **exposure contamination** riêng.

## 5. Định nghĩa thống kê của SRM cho hai nhánh

Nếu mỗi đơn vị được gán B độc lập với xác suất \(p_B\) dưới cơ chế Bernoulli:

\[
N_B\mid N\sim\operatorname{Binomial}(N,p_B).
\]

Kiểm định tỷ lệ:

\[
H_0:P(Z=B)=p_B,\qquad
H_1:P(Z=B)\neq p_B.
\]

Với \(n_A+n_B=N\):

\[
E_A=N(1-p_B),\qquad E_B=Np_B.
\]

**Exact binomial test** phù hợp với giả định Bernoulli, đặc biệt khi cỡ mẫu không lớn. **Pearson chi-square goodness-of-fit**:

\[
\boxed{
X^2=\frac{(n_A-E_A)^2}{E_A}
+\frac{(n_B-E_B)^2}{E_B}.
}
\]

Khi expected counts đủ lớn và các điều kiện thống kê thích hợp, thống kê này có phân phối xấp xỉ \(\chi^2_1\) dưới H0. Hai p-value exact và chi-square **có thể khác nhau**, nhất là mẫu nhỏ.

**Bẫy thiết kế:** nếu hệ thống dùng **complete randomization** cố định chính xác số người mỗi nhánh, phép thử binomial trên counts assignment không còn mô tả đúng cơ chế. Nếu randomize theo cặp, cluster hoặc strata, phương sai và các ràng buộc cũng khác. Cần kiểm tra thuật toán phân bổ, không chỉ nhìn tỷ lệ danh nghĩa.

### Trường hợp ba nhánh trở lên

Với xác suất đã chốt \(p_1,\ldots,p_k\), \(\sum_jp_j=1\):

\[
E_j=Np_j,\qquad X^2=\sum_{j=1}^k\frac{(O_j-E_j)^2}{E_j}.
\]

Phân phối xấp xỉ thường là \(\chi^2_{k-1}\) với mô hình multinomial và expected counts đủ lớn. Nếu một nhánh rất nhỏ, cần cân nhắc exact test hoặc simulation theo thiết kế.

## 6. Hai dạng lệch phải được tách trước khi tìm nguyên nhân

Một thí nghiệm có thể:

**Dạng A — lệch ngay assignment:** n_A=6.600, n_B=5.400 dù expected 6.000/6.000. Cần hỏi hệ thống gán hoặc log assignment có vấn đề không.

**Dạng B — gán đúng, rơi dữ liệu sau đó:** n_A=n_B=6.000 ở assignment, nhưng tập outcome COMPLETE còn 5.940 A và 5.400 B. Cần hỏi nguồn dữ liệu và quy tắc chọn mẫu có khác nhánh không.

Hai tình huống **không cùng dữ liệu**, không gộp phép tính. Trong dạng B, việc người B bị rơi nhiều hơn có thể là do lỗi client, dữ liệu booking tới muộn hoặc một lựa chọn filter **phụ thuộc chính treatment**. Từ count ở cuối pipeline chưa thể xác định root cause.

## 7. Bảng funnel giả định: assignment cân nhưng outcome mất lệch

Giả sử 12.000 user đã được randomize đúng 6.000 mỗi nhánh, đều đủ thời gian theo dõi:

| Tầng | A | B | Tổng | B/tổng |
| --- | ---: | ---: | ---: | ---: |
| **S0: Assigned và eligible tại t0** | **6.000** | **6.000** | **12.000** | **50,00%** |
| **S1: Đủ 7 ngày theo dõi** | **6.000** | **6.000** | **12.000** | **50,00%** |
| **S2: Source outcome COMPLETE** | **5.940** | **5.400** | **11.340** | **47,62%** |
| **S3: Complete-case analyzed** | **5.940** | **5.400** | **11.340** | **47,62%** |
| **Thiếu outcome source** | **60** | **600** | **660** | **90,91% là B** |

Đối soát:

- Không ai rời ở **S0→S1**.
- **S1→S2** thiếu \(6.000-5.940=\mathbf{60}\) user A và \(6.000-5.400=\mathbf{600}\) user B.
- A thiếu \(60/6.000=\mathbf{1\%}\), B thiếu \(600/6.000=\mathbf{10\%}\).
- Tỷ lệ thiếu B−A = **+9 điểm phần trăm**.
- S2→S3 không mất thêm user.

**Kết luận đúng ở thời điểm này:** assignment counts cân, nhưng sự hoàn chỉnh của outcome **không cân**. Chưa có bằng chứng thuật toán randomization sai; cũng chưa đủ cơ sở gọi sample cuối là một mẫu ngẫu nhiên đại diện cho 12.000 người.

## 8. Kiểm định SRM ở S0 và ratio diagnostic ở S2

### Tại S0: assignment

Expected A=B=6.000; observed A=B=6.000:

\[
X^2_{\mathrm{S0}}=0.
\]

Theo mô hình Bernoulli 50/50, **exact binomial two-sided p=1**. Không có dấu hiệu SRM trên count assignment ở ví dụ này. Điều đó không xác nhận absence of contamination, sticky assignment hay no interference.

### Tại S2: outcome COMPLETE

Nếu **đặt kỳ vọng tham chiếu 50/50 để chẩn đoán tỷ lệ complete-case**, \(N=11.340\), expected A=B=5.670:

\[
\begin{aligned}
X^2_{\mathrm{S2}}
&=\frac{(5.940-5.670)^2}{5.670}
+\frac{(5.400-5.670)^2}{5.670}\\
&=\frac{2\times270^2}{5.670}
\approx\boxed{25,714}.
\end{aligned}
\]

Với chi-square 1 bậc tự do, p-value xấp xỉ **\(4\times10^{-7}\)**. Mức lệch tỷ lệ complete-case là đáng kể so với null 50/50.

**Điểm quan trọng:** vì S2 là kết quả của **bộ lọc data completeness**, xác suất một user ở S2 có thể **phụ thuộc nhánh**. Do đó 50/50 không tự là phân phối null được đảm bảo cho S2, và p-value ở S2 là **diagnostic imbalance**, không phải chứng minh cơ chế phân bổ S0 lỗi. Hãy kiểm tra **missing rate 1% so với 10%** và tìm tầng làm mất user.

## 9. Điều gì xảy ra nếu analyst chỉ lấy complete-case để đọc uplift?

Giả sử trên phần người có outcome COMPLETE:

| Nhánh | Người có data | Confirmed được ghi nhận | Confirmed/complete |
| --- | ---: | ---: | ---: |
| **A** | **5.940** | **1.188** | **20,00%** |
| **B** | **5.400** | **1.188** | **22,00%** |

Chênh lệch được tính trong **tập complete-case**:

\[
\widehat\Delta_{\mathrm{CC}}
=\frac{1.188}{5.400}-\frac{1.188}{5.940}
=22\%-20\%
=\boxed{+2\ \mathrm{đpt}}.
\]

Nhưng primary estimand là **ITT trên 6.000 user mỗi nhánh đã randomize**. Nếu những người B missing có khả năng confirmed cao, complete-case có thể **đánh giá thấp** hiệu ứng. Nếu chủ yếu người B không booking bị mất, complete-case có thể **đánh giá cao** hiệu ứng. Dữ liệu hiện tại chưa cho biết hướng bias.

Một sai lầm khác là lấy 1.188 confirmed của mỗi nhánh chia cho đủ 6.000 và gọi kết quả **0 đpt**. Cách này ngầm định **tất cả 660 người missing đều có Y=0**, trái với sự thật rằng outcome chưa quan sát được. Chia đúng mẫu số nhưng tự đoán outcome **không khôi phục ITT**.

## 10. Worst-case bounds cho ITT khi outcome nhị phân bị thiếu

Vì confirmed là 0/1, có thể lập khoảng logic mà không điền outcome theo ý muốn.

Nhánh A có 1.188 confirmed đã quan sát, 60 missing, tổng assigned 6.000:

\[
p_A\in\left[
\frac{1.188}{6.000},
\frac{1.188+60}{6.000}
\right]
=\boxed{[19,8\%;\,20,8\%]}.
\]

Nhánh B có 1.188 confirmed đã quan sát, 600 missing:

\[
p_B\in\left[
\frac{1.188}{6.000},
\frac{1.188+600}{6.000}
\right]
=\boxed{[19,8\%;\,29,8\%]}.
\]

Với \(\Delta=p_B-p_A\), mức thấp nhất đặt outcome missing B=0 và A=1; mức cao nhất đặt B=1 và A=0:

\[
\Delta_{\min}=19,8\%-20,8\%=\boxed{-1\ \mathrm{đpt}},
\]

\[
\Delta_{\max}=29,8\%-19,8\%=\boxed{+10\ \mathrm{đpt}}.
\]

\[
\boxed{\Delta_{\mathrm{ITT}}\in[-1;\,+10]\ \mathrm{đpt}.}
\]

Đây là **logical identification bound**, **không phải confidence interval 95%**; nó không tính uncertainty của phân bổ hay lấy mẫu. Nhưng nó cho thấy complete-case **+2 đpt không loại trừ tác động bằng 0 hoặc âm nhẹ**. Các phương pháp IPW, multiple imputation hay MAR assumptions chỉ làm hẹp khoảng khi có giả định được biện hộ — không tự tạo ra outcome thật.

## 11. Một kịch bản độc lập: SRM xuất hiện ngay ở assignment

Xét **một thử nghiệm giả định khác**, vẫn thiết kế 50/50 Bernoulli, có 12.000 assignment distinct:

| Chỉ tiêu | A | B |
| --- | ---: | ---: |
| Expected | **6.000** | **6.000** |
| Observed assignment | **6.600** | **5.400** |
| Observed share | **55%** | **45%** |

\[
X^2=\frac{600^2}{6.000}+\frac{600^2}{6.000}
=\boxed{120}.
\]

Chi-square df=1 cho p rất nhỏ, **thấp hơn \(10^{-20}\)**. Đây là cảnh báo **assignment SRM** nghiêm trọng nếu metadata và mô hình Bernoulli 50/50 đúng. Ưu tiên điều tra randomization SDK, bucket/hash, eligibility, assignment logging, ramp và identity.

**Không sửa bằng downsample 600 người A để counts thành 6.000/5.400 rồi tiếp tục:** làm vậy có thể thay đổi quần thể, che mất root cause và không phục hồi cơ chế ngẫu nhiên hóa. Hai ví dụ assignment 6.000/6.000 và 6.600/5.400 là **hai kịch bản độc lập**, không cộng lẫn số.

## 12. Expected split phải lấy từ thiết kế, không suy từ tên A/B

| Thiết kế | Expected ratio hợp lý |
| --- | --- |
| Hai biến thể chia đều trong experiment | **50/50** |
| Holdout 10%, treatment 90% | **10/90** |
| Ba nhánh A/B/C với weight 50/25/25 | **50/25/25** |
| Chỉ 5% traffic vào experiment, bên trong A/B chia đều | **50/50 trong experiment**, không trên toàn traffic |
| Thay đổi tỷ lệ theo ngày | Expected theo **allocation version và ngày** |
| Stratified randomization | Expected theo từng **stratum**, sau đó tổng hợp |
| Cluster randomization | Expected theo **cluster design**, không theo user session |

Trong các strata \(s\) với \(n_s\) đơn vị và xác suất vào nhánh j bằng \(p_{j,s}\):

\[
\boxed{E_j=\sum_s n_s p_{j,s}.}
\]

Nếu tổng hợp nhiều stratum có chính sách khác nhau, tỷ lệ tổng không nhất thiết bằng tỷ lệ của một stratum. Ngược lại, các sai lệch trái chiều trong strata có thể **triệt tiêu ở số tổng**. SRM tổng phải đi kèm kiểm tra theo thiết kế.

## 13. Ví dụ phân tầng: pooled 57,5% B mới là đúng

Một bộ dữ liệu **riêng**, không thuộc thí nghiệm 12.000 người:

| Stratum | Assigned users | p(A) | p(B) | Expected A | Expected B |
| --- | ---: | ---: | ---: | ---: | ---: |
| **App** | 3.000 | 50% | 50% | **1.500** | **1.500** |
| **Web** | 1.000 | 20% | 80% | **200** | **800** |
| **Tổng** | **4.000** |  |  | **1.700** | **2.300** |

Do đó expected \(p_B=2.300/4.000=\boxed{57,5\%}\), **không phải 50%**.

Nếu App thực tế A=1.400/B=1.600 và Web thực tế A=300/B=700, tổng vẫn A=1.700/B=2.300 khớp pooled expected, nhưng **cả hai strata đều lệch** theo hai hướng ngược nhau. Việc gộp tổng có thể che lỗi phân bổ theo kênh.

Khi kiểm định nhiều strata, phải lưu **toàn bộ các test đã xem**, xét repeated looks và multiple testing; không chỉ báo segment có p-value nhỏ.

## 14. Truy vết stage đầu tiên bị lệch

~~~mermaid
flowchart TD
    A["Chốt experiment, expected ratio và randomization unit"] --> B["Đếm unique assigned units trước mọi lọc"]
    B --> C{"Lệch ngay assignment?"}
    C -->|"Có"| D["Kiểm tra hash, layer, ramp, eligibility, assignment logging"]
    C -->|"Không"| E["Đối soát user counts qua funnel"]
    E --> F{"Tầng đầu tiên lệch?"}
    F -->|"Exposure hoặc click"| G["Kiểm tra hậu-treatment selection và render"]
    F -->|"Outcome COMPLETE"| H["Kiểm tra missingness, timestamp, booking JOIN"]
    F -->|"Identity hoặc dedup"| I["Kiểm tra canonical ID và fanout"]
    D --> J["Xác minh root cause và phạm vi ảnh hưởng"]
    G --> J
    H --> J
    I --> J
    J --> K["Sửa nguồn hoặc thiết kế; kiểm tra lại"]
    K --> L["Chỉ diễn giải ITT nếu nhận diện còn hợp lệ"]
~~~

Quy tắc điều tra: **S0→S1→S2→S3**, hỏi mỗi lần bao nhiêu người mất, ai mất, do điều kiện nào và điều kiện đó có thể bị treatment tác động hay không. Sửa thuật toán bucket khi S0 cân mà S2 lệch có thể **không giải quyết đúng lỗi**.

## 15. Một checklist dữ liệu nguồn cho từng tầng

| Tầng | Nguồn kiểm chứng | Vấn đề thường gặp |
| --- | --- | --- |
| **Eligibility trước t0** | Cohort rule, history và timestamp | Dùng điều kiện hậu treatment làm eligible |
| **Assignment** | Server bucket/hash, experiment_id, version | Hash khác client, duplicated assignment |
| **Exposure** | Render log và app version | B không hiển thị, A thấy B, missing client events |
| **Outcome maturity** | t0 + 7 ngày, watermark | Cohort chưa đủ thời gian nhưng gán 0 |
| **Outcome COMPLETE** | Booking source, payment/reconciliation | Late events, NULL key, ETL chưa chạy |
| **Analyzed** | SQL/Python filters, JOINs | INNER JOIN loại non-bookers, dropna lệch |

Muốn tái lập, cần lưu **count theo arm**, từng điều kiện lọc, tỷ lệ bị loại, timestamp và phiên bản schema. Một bảng chỉ có cuối funnel **không đủ để truy nguyên SRM**.

## 16. JOIN fanout và identity có thể làm ratio sai mà hash vẫn đúng

Giả sử user A có trung bình 2 sessions, user B có 3 sessions. Nếu JOIN assignment với sessions rồi đếm **COUNT(*)**, B có thể nhiều dòng hơn A dù **unique assigned users bằng nhau**.

Một số tình huống khác:

- **INNER JOIN bookings** khiến người không booking biến mất. Nếu treatment thay đổi xác suất booking, tỷ lệ nhánh sau join đổi là chuyện có thể xảy ra **do chính treatment**.
- **LEFT JOIN có fanout**: cùng booking_id xuất hiện nhiều capture/log, tạo nhiều dòng. Phải deduplicate đúng grain.
- **Cross-device**: một user gán theo cookie web và user_id app tạo hai nhãn; canonical identity có thể sai.
- **Identity overmerge**: hai người cùng thiết bị bị gộp thành một ID.
- **NULL key** ở một nhánh nhiều hơn khiến anti-join loại bất cân xứng.
- **Late events** và refund đến khác thời điểm khiến nguồn kết quả chưa hoàn chỉnh.

**Không dùng event hoặc session counts để sửa số người**, cũng không bỏ những người có nhiều booking hợp lệ. Cần xây **một bảng assigned cohort** ở đúng grain, giữ hàng **R=0/Y=0 hợp lệ**, và tách **Y=NA vì measurement missing**.

## 17. SRM, baseline balance và interference không thay thế nhau

SRM hỏi **count A/B có phù hợp phân bổ không**. Baseline balance hỏi các biến **được đo trước gán**, như market, loại thiết bị, lịch sử hoạt động, có so sánh được giữa các nhánh không.

Trong một thí nghiệm, ratio **6000/6000** có thể rất đẹp nhưng:

- Một market lớn vô tình chỉ vào B và market nhỏ vào A.
- Có lỗi bucket trên một client, lỗi ngược chiều trên client khác nên tổng bù nhau.
- Một người có cả hai phiên bản do lỗi sticky assignment.
- Người ở B làm cạn hàng, ảnh hưởng outcome A qua **spillover**.

Do đó **SRM PASS không chứng minh assignment thực hiện đúng toàn diện**, không chứng minh no interference hay việc dùng SE Bernoulli theo user là phù hợp. Baseline balance có giá trị chẩn đoán, nhưng hàng trăm phép thử cân bằng cũng có thể xuất hiện một vài p-value nhỏ ngẫu nhiên.

## 18. Cluster randomization và tỷ lệ ở cấp người

Nếu randomize theo **market**, ví dụ 20 market chia 10/10, nhưng market B có trung bình nhiều người hơn A, tỷ lệ **user** có thể 60/40 dù tỷ lệ **market** là 50/50 đúng thiết kế.

Khi ấy:

- Kiểm tra allocation trên **đơn vị đã randomize**.
- Nếu phân bổ có ràng buộc matched pairs hoặc stratification, sử dụng **đúng randomization distribution**.
- Outcome per user có thể dùng để đo effect, nhưng **variance** cần xét số market độc lập và correlation.
- SRM theo market không sửa được **spillover xuyên market** nếu người dùng cùng tranh tồn kho.

Đừng dùng p-value binomial 50% trên 100.000 user khi cơ chế thực tế chỉ có **20 lần gán market**. Số user không bằng số assignment độc lập.

## 19. Repeated monitoring và nhiều phép thử

Một hệ thống có thể xem SRM mỗi giờ, theo market, web/app, quốc gia, SDK version và cohort. Nếu mọi màn hình đều dùng alpha=0,05 mà không điều chỉnh, việc tìm ra **một cảnh báo ngẫu nhiên** sẽ thường xuyên xảy ra khi số phép kiểm tra nhiều.

Quy trình nên:

1. Định trước **SRM guardrail** và cơ chế escalation phù hợp với quy mô giám sát.
2. Báo **observed, expected, absolute deviation, p-value, thời điểm và số đơn vị** thay vì chỉ “FAIL”.
3. Tránh kiểm định chi-square khi expected counts quá nhỏ; dùng phương pháp khác đúng thiết kế.
4. Với nhiều strata/repeated looks, làm rõ false-alarm risk và các phép test được xem.
5. Khi có alarm, khoanh vùng và **xác minh log thực tế**; p-value không là root cause.

Không có một ngưỡng phổ quát như p<0,001 áp cho mọi tổ chức. Ngưỡng SRM khác **alpha kiểm định tác động lên KPI**, và mục tiêu của SRM là bảo đảm chất lượng thiết kế/dữ liệu.

## 20. Python tự chứa: tái tạo funnel và đối soát

Ví dụ chỉ tạo **bảng gộp** theo nhánh, không giả làm source thực và không điền outcome missing. Người học có thể chạy với pandas/NumPy/SciPy; **mã chưa được thực thi trong bước biên soạn bài**.

~~~python
import numpy as np
import pandas as pd

funnel = pd.DataFrame({
    "arm": ["A", "B"],
    "assigned": [6000, 6000],
    "matured": [6000, 6000],
    "complete": [5940, 5400],
    "confirmed_observed": [1188, 1188],
})

assert funnel["arm"].is_unique
assert set(funnel["arm"]) == {"A", "B"}
assert funnel["assigned"].sum() == 12000
assert funnel["complete"].sum() == 11340
assert (funnel["assigned"] == funnel["matured"]).all()
assert (funnel["complete"] <= funnel["assigned"]).all()
assert (funnel["confirmed_observed"] <= funnel["complete"]).all()

funnel["missing"] = funnel["assigned"] - funnel["complete"]
funnel["missing_rate"] = funnel["missing"] / funnel["assigned"]
funnel["cc_rate"] = (
    funnel["confirmed_observed"] / funnel["complete"]
)

check = funnel.set_index("arm")
assert int(check.loc["A", "missing"]) == 60
assert int(check.loc["B", "missing"]) == 600
assert np.isclose(check.loc["A", "missing_rate"], 0.01)
assert np.isclose(check.loc["B", "missing_rate"], 0.10)
assert np.isclose(check.loc["A", "cc_rate"], 0.20)
assert np.isclose(check.loc["B", "cc_rate"], 0.22)

print(funnel.to_string(index=False))
~~~

Trong dữ liệu thật cần thêm uniqueness của assigned user, as-of identity, filter log, anti-joins và event timestamps. Hai số 1.188 là **confirmed thực sự quan sát được trong nguồn đã hoàn chỉnh**, không phải số confirmed đã biết của toàn bộ 6.000 user.

## 21. Python: kiểm tra assignment SRM và complete-case ratio

~~~python
import numpy as np
from scipy.stats import binomtest, chisquare

def ratio_diagnostic(a_count, b_count, p_b=0.5):
    a_count, b_count = int(a_count), int(b_count)
    n = a_count + b_count
    if n <= 0 or min(a_count, b_count) < 0:
        raise ValueError("Counts không hợp lệ")
    if not 0 < p_b < 1:
        raise ValueError("p_b phải thuộc (0,1)")
    expected = np.array([n * (1-p_b), n * p_b])
    observed = np.array([a_count, b_count])
    pearson = chisquare(f_obs=observed, f_exp=expected)
    exact = binomtest(b_count, n, p_b)
    return {
        "n": n,
        "share_b": b_count / n,
        "expected": expected.tolist(),
        "chi2": float(pearson.statistic),
        "chi2_p": float(pearson.pvalue),
        "binomial_p": float(exact.pvalue),
    }

# Trong ví dụ, assignment Bernoulli 50/50 là null thích hợp.
assigned = ratio_diagnostic(6000, 6000, p_b=0.5)
assert assigned["chi2"] == 0
assert assigned["binomial_p"] == 1

# Đây chỉ là stage-specific diagnostic, vì S2 đã bị lọc.
complete = ratio_diagnostic(5940, 5400, p_b=0.5)
assert np.isclose(complete["chi2"], 2*270**2/5670)
assert complete["chi2_p"] < 1e-5

# Kịch bản KHÁC: mismatch ngay assignment.
bad_assignment = ratio_diagnostic(6600, 5400, p_b=0.5)
assert np.isclose(bad_assignment["chi2"], 120)
assert bad_assignment["chi2_p"] < 1e-20

print("Assignment S0:", assigned)
print("Complete-case S2 diagnostic:", complete)
print("Separate assignment SRM example:", bad_assignment)
~~~

**Không dùng p-value ở S2 làm kết luận “randomization hỏng”.** Null 50/50 cho một tập sau bộ lọc outcome chỉ phù hợp nếu cơ chế vào tập lọc có giả định riêng (ví dụ giữ lại độc lập với nhánh); chính giả định ấy đang bị nghi ngờ.

## 22. Python: tính bounds cho outcome missing

~~~python
import numpy as np

c = funnel.set_index("arm")

def bounded_rate(assigned, known_successes, missing):
    if assigned <= 0 or not 0 <= missing <= assigned:
        raise ValueError("Missing count không hợp lệ")
    if not 0 <= known_successes <= assigned - missing:
        raise ValueError("Known successes không hợp lệ")
    return (
        known_successes / assigned,
        (known_successes + missing) / assigned,
    )

a_lo, a_hi = bounded_rate(
    int(c.loc["A", "assigned"]),
    int(c.loc["A", "confirmed_observed"]),
    int(c.loc["A", "missing"]),
)
b_lo, b_hi = bounded_rate(
    int(c.loc["B", "assigned"]),
    int(c.loc["B", "confirmed_observed"]),
    int(c.loc["B", "missing"]),
)

itt_low = b_lo - a_hi
itt_high = b_hi - a_lo
assert np.allclose([a_lo, a_hi], [0.198, 0.208])
assert np.allclose([b_lo, b_hi], [0.198, 0.298])
assert np.isclose(itt_low, -0.01)
assert np.isclose(itt_high, 0.10)
print("A bounds:", (a_lo, a_hi))
print("B bounds:", (b_lo, b_hi))
print("ITT bounds (percentage points):",
      (100 * itt_low, 100 * itt_high))
~~~

Đây là **worst-case logical bound**, không phải CI. Nếu outcome là doanh thu không có giới hạn trên, không thể dùng công thức 0/1 nguyên vẹn; cần miền giá trị, business cap hoặc giả định khác, đồng thời xác định lại estimand.

## 23. Python: expected ratio phân tầng và pooled masking

~~~python
import numpy as np
import pandas as pd

strata = pd.DataFrame({
    "channel": ["App", "Web"],
    "assigned": [3000, 1000],
    "p_b": [0.5, 0.8],
    "observed_a": [1500, 200],
    "observed_b": [1500, 800],
})
strata["expected_b"] = strata["assigned"] * strata["p_b"]
strata["expected_a"] = strata["assigned"] - strata["expected_b"]

assert strata["assigned"].sum() == 4000
assert strata["expected_a"].sum() == 1700
assert strata["expected_b"].sum() == 2300
assert np.isclose(strata["expected_b"].sum()/4000, 0.575)

# Pooled counts vẫn đúng, nhưng mỗi stratum đã bị lệch.
masked = strata.copy()
masked["observed_a"] = [1400, 300]
masked["observed_b"] = [1600, 700]
assert masked["observed_a"].sum() == 1700
assert masked["observed_b"].sum() == 2300
assert (masked["observed_b"] != masked["expected_b"]).all()
print(strata)
print("Pooled OK, strata anomalous:")
print(masked)
~~~

Đừng lấy ví dụ 4.000 người này cộng với dataset 12.000 người. Nó chỉ kiểm tra quy tắc **expected allocation theo từng stratum**.

## 24. Python: LEFT JOIN và missing outcome đúng grain

Tập demo nhỏ **độc lập** để minh họa việc giữ assigned cohort khi không có booking:

~~~python
import pandas as pd

assigned_users = pd.DataFrame({
    "user_id": ["U01", "U02", "U03", "U04", "U05", "U06"],
    "arm": ["A", "A", "A", "B", "B", "B"],
})
bookings = pd.DataFrame({
    "booking_id": ["K01", "K01", "K02", "K03"],
    "user_id": ["U01", "U01", "U04", "U06"],
    "confirmed": [1, 1, 1, 0],
})
source = pd.DataFrame({
    "user_id": ["U01", "U02", "U03", "U04", "U05", "U06"],
    "complete": [True, True, False, True, False, True],
})

assert assigned_users["user_id"].is_unique
assert source["user_id"].is_unique
unique_bookings = bookings.drop_duplicates("booking_id")
assert unique_bookings["booking_id"].is_unique

per_user = (
    unique_bookings.groupby("user_id", as_index=False)
    .agg(any_confirmed=("confirmed", "max"))
)
cohort = (
    assigned_users.merge(source, on="user_id", how="left",
                         validate="one_to_one")
    .merge(per_user, on="user_id", how="left",
           validate="one_to_one")
)
assert len(cohort) == 6 and cohort["user_id"].is_unique
assert cohort["complete"].notna().all()

cohort["y"] = cohort["any_confirmed"].fillna(0)
cohort.loc[~cohort["complete"], "y"] = float("nan")
assert cohort["y"].isna().sum() == 2
assert cohort.loc[cohort["user_id"].eq("U01"), "y"].iloc[0] == 1
print(cohort[["user_id", "arm", "complete", "y"]])
~~~

Trong pipeline thật, source completeness phải được tính cho **đúng cửa sổ bảy ngày của mỗi user**, không chỉ theo trạng thái chung của database. Nếu một user có booking chưa xác minh nhưng source thiếu, **không** tự coi booking chưa có trong warehouse là Y=0.

## 25. R base: kiểm tra counts và bounds độc lập với Python

~~~r
funnel <- data.frame(
  arm = c("A", "B"),
  assigned = c(6000L, 6000L),
  complete = c(5940L, 5400L),
  confirmed_observed = c(1188L, 1188L)
)
funnel$missing <- funnel$assigned - funnel$complete
funnel$cc_rate <- funnel$confirmed_observed / funnel$complete

stopifnot(
  sum(funnel$assigned) == 12000L,
  sum(funnel$complete) == 11340L,
  all(funnel$missing == c(60L, 600L)),
  isTRUE(all.equal(funnel$cc_rate, c(0.20, 0.22)))
)

# Minh họa Bernoulli assignment 50/50.
assignment_test <- binom.test(6000, 12000, p = 0.5)
stopifnot(isTRUE(all.equal(assignment_test$p.value, 1)))

# Ở complete-case chỉ là ratio diagnostic, không là
# bằng chứng thuật toán randomize S0 đã lỗi.
complete_test <- chisq.test(
  x = c(5940, 5400), p = c(0.5, 0.5)
)
stopifnot(abs(
  unname(complete_test$statistic) - 2*270^2/5670
) < 1e-8)

a_lo <- 1188/6000
a_hi <- (1188+60)/6000
b_lo <- 1188/6000
b_hi <- (1188+600)/6000
itt_bounds <- c(lower=b_lo-a_hi, upper=b_hi-a_lo)
stopifnot(isTRUE(all.equal(
  unname(itt_bounds), c(-0.01, 0.10)
)))

print(funnel)
print(assignment_test)
print(complete_test)
print(100 * itt_bounds) # Đơn vị điểm phần trăm.
~~~

**Không chạy t-test conversion trên 11.340 người rồi coi đó là ITT nếu missing outcome chưa giải quyết.** Hai kết quả Python/R trùng nhau chỉ chứng minh phép số học thống nhất, không tự chứng minh nhận diện nhân quả.

## 26. Khi nào nên tạm ngừng hoặc chạy lại thử nghiệm?

Một ma trận quyết định:

| Tình huống | Đánh giá hiện tại | Bước tiếp theo |
| --- | --- | --- |
| Assignment SRM lớn chưa rõ nguyên nhân | Randomization/cohort đáng nghi | Điều tra bucket, eligibility, identity, logging; tạm ngưng readout nhân quả |
| Assignment đúng, source COMPLETE lệch | ITT chưa được đo đầy đủ | Recover/backfill, bounds và sensitivity |
| Tỷ lệ thật 20/80 nhưng kiểm định 50/50 | Sai expected null | Sửa metadata và chạy lại kiểm định |
| Tổng cân nhưng strata lệch | Có thể có lỗi theo client/market | Điều tra từng stratum và timestamp |
| User thấy cả A/B dù assignment cân | Consistency hoặc sticky thất bại | Sửa flag, identity, thử nghiệm lại nếu cần |
| Cluster counts cân nhưng tồn kho chia sẻ | Interference chưa được kiểm soát | Xem cluster/saturation design |
| N rất nhỏ, SRM p lớn | Không đủ chứng cứ loại trừ lệch | Tiếp tục monitor và audit kỹ thuật |

Không có ngưỡng duy nhất cho mọi experiment. Khi SRM do **measurement có thể khôi phục**, không nhất thiết phải bỏ tất cả dữ liệu. Nhưng **không được âm thầm xóa hoặc lấy mẫu con cho cân counts** để làm bảng kết quả đẹp hơn.

## 27. Bản báo cáo SRM mẫu có thể kiểm toán

| Nội dung | Kết quả trong dữ liệu giả định |
| --- | --- |
| Thiết kế | User-level Bernoulli A/B 50/50 |
| Assignment S0 | A **6.000**, B **6.000**, ratio 50/50 |
| SRM ở S0 | \(X^2=0\), exact two-sided p=1 dưới Bernoulli null |
| Matured S1 | A **6.000**, B **6.000** |
| Outcome COMPLETE S2 | A **5.940**, B **5.400** |
| Complete-case share B | **47,62%** |
| Missing outcome | A **1%**, B **10%** |
| Diagnostic S2 | \(X^2\approx25,714\), p xấp xỉ \(4\times10^{-7}\) dưới tham chiếu 50/50 |
| Complete-case conversion | A **20%**, B **22%** |
| Complete-case B−A | **+2 đpt**, chưa tự là ITT |
| Bounds cho ITT | **[−1; +10] đpt**, không phải CI |
| Root cause | **Chưa biết**; bất thường xuất hiện ở S1→S2 |
| Đề xuất | Audit source completeness, join keys, late events, app version và identity; backfill và re-run |

### Đoạn kết luận có căn cứ

> “Randomization ban đầu trong ví dụ cho **6.000 user mỗi nhánh**. Không phát hiện lệch count assignment. Tuy nhiên outcome COMPLETE chỉ còn **5.940 A và 5.400 B**, tương ứng thiếu **1% và 10%**. Chênh confirmed trong tập complete-case là **+2 điểm phần trăm** cho B, nhưng không thể tự diễn giải đó là ITT của toàn bộ assigned cohort. Với outcome nhị phân và không giả định thêm về 660 kết quả thiếu, bounds logic của chênh lệch là **−1 đến +10 điểm phần trăm**. Cần phục hồi và kiểm chứng nguồn dữ liệu trước khi khuyến nghị rollout.”

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng 50/50 cho thử nghiệm phân 25/75 | Báo SRM giả | Lấy expected ratio từ allocation metadata |
| Dùng số session/click thay assigned user | Lệch do engagement | Kiểm tra đúng randomization unit |
| Tầng cuối lệch → kết luận hash hỏng | Nhầm attrition với SRM assignment | Truy stage đầu tiên |
| Gán missing booking=0 | Tạo outcome sai lệch | Cờ COMPLETE/NA, bounds |
| INNER JOIN booking | Non-bookers rơi khỏi cohort | LEFT JOIN assignment, đúng grain |
| Total ratio đúng → mọi strata đều đúng | Lỗi ngược chiều triệt tiêu | Theo platform/market/ramp |
| SRM p lớn → assignment chắc chắn đúng | Bỏ lỗi sticky/identity | Audit nhiều lớp |
| SRM p nhỏ → feature có/không có tác động | Nhầm test sức khỏe với causal test | Điều tra root cause |
| Downsample arm lớn cho đẹp | Che lỗi và đổi population | Sửa nguồn hoặc thiết kế |
| Test SRM liên tục không báo repeated looks | Tăng false alarms | Monitoring protocol |
| User-level test cho market-randomized | Sai đơn vị độc lập | Design-aware test |
| Bỏ qua source delay theo nhánh | Tạo complete-case bias | Watermark, backfill, sensitivity |
| Lọc sau click/exposure rồi gọi ITT | Post-treatment selection | Giữ assigned cohort |
| Không lưu phiên bản experiment | Khó biết policy đang dùng | Log experiment/version/timestamp |

## 29. Bài tập thực hành độc lập

### Đề A: kỳ vọng không phải 50/50

Một thử nghiệm **khác** dùng Bernoulli bucketing **25% A / 75% B**, tổng **8.000 user**. Quan sát A=2.250, B=5.750.

1. Tính expected A/B.
2. Tính tỷ lệ B thực tế và chênh so với tỷ lệ 75%.
3. Tính Pearson \(X^2\) với expected 25/75; có nên dùng 50/50 không?
4. Nếu p-value rất nhỏ, cần điều tra những cơ chế nào?

### Đề B: assignment cân, complete-case lệch

Một ví dụ **độc lập**:

| Giai đoạn | A | B |
| --- | ---: | ---: |
| Assigned | **2.000** | **2.000** |
| Outcome COMPLETE | **1.900** | **1.700** |
| Confirmed trong COMPLETE | **380** | **374** |

1. SRM count ở assignment nếu expected 50/50?
2. Missing rate A/B? Tỷ lệ B trong complete-case?
3. Complete-case conversion và chênh B−A?
4. **Bounds logic của ITT** trên toàn 4.000 assigned nếu Y là 0/1?
5. Nêu ba hướng audit trước khi diễn giải hiệu quả B.

### Đề C: phản biện dashboard

Dashboard ghi: “B ít hơn A 15% trong tập user **đã click**, nên randomization chắc chắn lỗi. Hãy xóa ngẫu nhiên 15% A để tỷ lệ bằng nhau rồi đọc uplift.”

Hãy giải thích tại sao lập luận này không đủ, đề xuất **bảng phân bổ cần truy xuất**, cách đối soát từng tầng và chính sách xử lý khi chưa tìm được nguyên nhân.

Tự làm trước khi đối chiếu; không cộng các bộ đề riêng vào bộ ví dụ 12.000 người.

## 30. Tự đối chiếu bài tập

### Đáp án A

Expected \(E_A=8.000\times0,25=\boxed{2.000}\), \(E_B=8.000\times0,75=\boxed{6.000}\).

Observed share B \(=5.750/8.000=\boxed{71,875\%}\), thấp hơn expected 75% **3,125 điểm phần trăm**.

\[
\begin{aligned}
X^2
&=\frac{(2.250-2.000)^2}{2.000}
+\frac{(5.750-6.000)^2}{6.000}\\
&=31,25+10,4167\\
&\approx\boxed{41,667}.
\end{aligned}
\]

Chi-square 1 bậc tự do cho p xấp xỉ \(10^{-10}\). Cần kiểm tra hash, layer, eligibility, version và logging. Dùng 50/50 là sai **null thiết kế**.

### Đáp án B

Assignment **2.000/2.000** nên \(X^2=0\) dưới expected 50/50.

Missing A \(=(2.000-1.900)/2.000=\boxed{5\%}\). Missing B \(=(2.000-1.700)/2.000=\boxed{15\%}\). Tỷ lệ B trong complete-case \(=1.700/3.600\approx\boxed{47,22\%}\).

Complete-case confirmed A \(=380/1.900=\boxed{20\%}\), B \(=374/1.700=\boxed{22\%}\), chênh **+2 đpt** nhưng chưa phải ITT.

Bounds:

\[
p_A\in[380/2.000,(380+100)/2.000]
=\boxed{[19\%;24\%]},
\]

\[
p_B\in[374/2.000,(374+300)/2.000]
=\boxed{[18,7\%;33,7\%]},
\]

\[
\boxed{\Delta_{\mathrm{ITT}}\in[-5,3;\,+14,7]\ \mathrm{đpt}}.
\]

Điều tra late events/source_complete, join keys/dedup, app version, identity mapping, cohort maturity và điều kiện lọc hậu assignment.

### Đáp án C

**Click là hành vi hậu treatment**, có thể thay đổi theo chính feature. Một tỷ lệ clickers lệch **không chứng minh randomization assignment sai**, và xóa A để đạt 50/50 chỉ che vấn đề.

Quy trình hợp lý: lấy bảng distinct canonical assignment trước t0 và expected probabilities theo version/ramp/stratum; kiểm tra SRM trên đúng đơn vị gán; đối chiếu counts **eligible→assigned→matured→exposed→clicked→outcome COMPLETE→analyzed**, xác định tầng đầu tiên lệch; audit sticky/identity, timestamp, data source và JOIN. Nếu outcome missing chưa thể khôi phục, báo bất định/sensitivity và **chưa khẳng định causal ITT**.

## 31. Checklist trước khi đọc kết quả A/B test

- [ ] Xác định rõ estimand, outcome, t0, eligibility và unit randomization.
- [ ] Expected allocation lấy từ experiment/version/ramp/strata, không đoán theo nhãn A/B.
- [ ] Có distinct assigned unit counts **trước mọi bộ lọc hậu treatment**.
- [ ] Đã xác định cơ chế Bernoulli, fixed-count, stratified hay cluster để chọn test thích hợp.
- [ ] Có observed/expected counts, p-value và deviation, cùng giả định null rõ ràng.
- [ ] Đã xem tỷ lệ theo từng platform, market, thời gian và allocation version.
- [ ] Có counts theo funnel và đã xác định **tầng đầu tiên** xuất hiện lệch.
- [ ] Kiểm tra canonical identity, sticky variant, cross-device và multiple variants/user.
- [ ] Kiểm tra JOIN cardinality, NULL keys, data duplication và anti-join.
- [ ] Phân biệt Y=0 hợp lệ với **Y missing khi source chưa COMPLETE**.
- [ ] Không dùng click, exposure, session length hậu t0 để lọc primary ITT tùy tiện.
- [ ] Đã kiểm tra outcome maturity, watermark và late-arriving events.
- [ ] Nếu missing khác nhánh, có sensitivity/bounds, không tự điền 0.
- [ ] Không dùng SRM PASS để thay balance, interference hoặc audit metric.
- [ ] Với cluster randomization, counts và SE dùng đúng đơn vị.
- [ ] Với nhiều phép test và repeated looks, đã ghi quy trình monitoring.
- [ ] Có root-cause evidence, remediation owner, timestamp và before/after counts.
- [ ] Không downsample nhánh để tạo tỷ lệ đẹp mà che nguyên nhân.
- [ ] Readout nói rõ khi nào là **descriptive complete-case** và khi nào là causal ITT.
- [ ] Lưu data snapshot, schema, allocation metadata, code, rule version, exception logs.

**Ghi nhớ:** SRM trước hết là câu hỏi **“đơn vị được phân bổ có khớp cơ chế thiết kế không?”**, không phải phép kiểm định hiệu quả sản phẩm. Assignment đúng 50/50 vẫn có thể dẫn tới complete-case lệch nghiêm trọng khi dữ liệu mất không đều. Ngược lại, tổng lệch 50/50 có thể hoàn toàn đúng nếu policy thực tế phân 25/75 hoặc randomize theo cluster. Hãy truy vết **expected counts, randomization unit, tầng đầu tiên tạo chênh lệch và độ đầy đủ outcome** trước khi đưa ra bất kỳ khuyến nghị rollout nào.
