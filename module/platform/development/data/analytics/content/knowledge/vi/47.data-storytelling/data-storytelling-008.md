# Trình bày các cách giải thích thay thế và giới hạn dữ liệu

## Mục tiêu học tập

Trong chương **Kể chuyện bằng dữ liệu** của module **DATA_ANALYTICS**, một biểu đồ có thể đúng về số học nhưng câu chuyện rút ra vẫn sai. Một chỉ số tăng sau khi sản phẩm thay đổi chưa chứng minh thay đổi đó gây ra mức tăng. Một tỷ lệ toàn cục giảm chưa chứng minh mọi phân khúc đều kém đi. Một bảng số liệu có vẻ đầy đủ vẫn có thể thiếu những quan sát quan trọng, dùng sai cửa sổ thời gian hoặc đại diện lệch cho quần thể cần ra quyết định.

Câu hỏi trọng tâm của bài:

> **Làm thế nào kể một câu chuyện dữ liệu thuyết phục mà vẫn trình bày các cách giải thích thay thế, giới hạn của nguồn dữ liệu và mức độ chắc chắn của kết luận?**

Sau bài, người học có thể:

1. Phân biệt **quan sát, diễn giải, giả thuyết, bằng chứng và kết luận nhân quả**.
2. Viết một thông điệp chính có thể truy ngược về metric, mẫu số, cohort, thời gian và nguồn dữ liệu.
3. Xây dựng **alternative explanations** có thể kiểm tra, thay vì chỉ thêm một câu cảnh báo chung chung.
4. Nhận diện thay đổi do **composition/mix shift**, Simpson’s paradox và selection bias.
5. Đánh giá missing data, late events, maturity, coverage, survivorship và các giới hạn đo lường.
6. Phân biệt biến động ngẫu nhiên, bất định tham số, sai số đo lường và sai lệch có hệ thống.
7. Sử dụng confidence intervals, sensitivity analysis và bounds đúng mục đích.
8. Phân biệt before–after, correlation, prediction và causal effect.
9. Đề xuất kiểm tra tiếp theo hoặc thiết kế thí nghiệm phù hợp với câu hỏi kinh doanh.
10. Chọn biểu đồ, chú thích và ngôn ngữ diễn giải không phóng đại bằng chứng.
11. Viết executive summary có nêu **điều biết được, điều chưa biết, giả thuyết cạnh tranh và quyết định có thể thực hiện**.
12. Tái tạo ví dụ bằng **Python/pandas** và **base R**, đồng thời kiểm tra tính nhất quán của số liệu.
13. Hoàn thành **24 bài tập có đáp án** về kể chuyện, phản biện và giới hạn dữ liệu.

> **Toàn bộ số liệu trong bài là giả lập để giảng dạy**, không phải số liệu vận hành, khách hàng hoặc kết quả kinh doanh thực tế của Rental App. Ví dụ không chứng minh tác động của bất kỳ thay đổi sản phẩm, marketing hay vận hành nào. Không có ghi chú đặc biệt bổ sung được giao.

## 1. Kể chuyện bằng dữ liệu không phải chọn một lời giải thích duy nhất

Một câu chuyện dữ liệu có ích giúp người nghe trả lời ba câu hỏi:

- **Điều gì đã được quan sát?** Số liệu thay đổi ra sao, ở quần thể nào, trong khoảng thời gian nào?
- **Những cách giải thích nào phù hợp với dữ liệu?** Có cơ chế nào khác cũng có thể tạo ra cùng mẫu hình?
- **Cần làm gì tiếp theo?** Kiểm tra nguồn, phân tích thêm, thử nghiệm hay ra quyết định có điều kiện?

Một dashboard có thể cho thấy activation rate giảm. Từ đó có thể hình thành nhiều giả thuyết:

- Sản phẩm mới làm onboarding khó hơn.
- Tỷ trọng khách hàng có ý định thấp tăng lên.
- Một kênh acquisition mang về nhiều tài khoản hơn nhưng ít phù hợp hơn.
- Sự kiện activation bị ghi nhận trễ hoặc bị mất.
- Định nghĩa eligible hoặc cửa sổ activation thay đổi.
- Thời điểm đo chưa đủ maturity.
- Có một sự kiện bên ngoài ảnh hưởng tới cả hai nhóm.
- Kết quả giảm chỉ là biến động ngẫu nhiên.

**Một số liệu không tự chọn ra giả thuyết đúng.** Vai trò của analyst là chỉ rõ giả thuyết nào đang được dữ liệu hỗ trợ, giả thuyết nào chưa được kiểm tra và quan sát tiếp theo nào có thể phân biệt chúng.

### 1.1. Bốn tầng phát biểu

| Tầng | Ví dụ | Có thể nói đến đâu? |
| --- | --- | --- |
| **Observation** | Activation rate account-tháng giảm từ 24% xuống 18,5% | Mô tả đúng dữ liệu và metric đã khóa |
| **Interpretation** | Tỷ trọng nhóm high-fit giảm mạnh | Diễn giải một cấu phần của thay đổi |
| **Hypothesis** | Acquisition mix mới làm tỷ lệ toàn cục giảm | Giả thuyết có thể kiểm tra |
| **Causal conclusion** | Một thay đổi cụ thể làm activation giảm 5,5 điểm phần trăm | Cần thiết kế và giả định nhận diện nhân quả phù hợp |

Không được nhảy từ tầng 1 sang tầng 4 chỉ vì biểu đồ có một mốc “trước” và một mốc “sau”.

### 1.2. Từ headline đến claim có thể kiểm chứng

Headline yếu:

> “Onboarding mới làm activation giảm mạnh.”

Headline thận trọng hơn:

> “Activation rate toàn bộ giảm 5,5 điểm phần trăm; cơ cấu khách đủ điều kiện thay đổi đáng kể, trong khi tỷ lệ ở cả hai phân khúc quan sát đều tăng.”

Headline thứ hai nêu đúng điều dữ liệu cho thấy và mở ra câu hỏi quan trọng: **vì sao tỷ lệ toàn cục đi ngược tỷ lệ từng nhóm?** Nó không khẳng định onboarding vô can; chỉ nói bằng chứng hiện tại chưa đủ để quy nguyên nhân.

## 2. Tình huống giả lập: activation rate toàn cục giảm sau một giai đoạn thay đổi

Giả sử nhóm DATA_ANALYTICS được yêu cầu giải thích một dashboard có hai kỳ quan sát:

- **Kỳ P1:** giai đoạn cơ sở trước một thay đổi vận hành giả định.
- **Kỳ P2:** giai đoạn sau thay đổi.
- **Metric:** số account đủ điều kiện đã activation trong cửa sổ cố định, chia cho số account đủ điều kiện trong cùng cohort.
- **Hai phân khúc:** High-fit và Low-fit, được gán theo tiêu chí có trước outcome trong ví dụ.
- Mỗi account chỉ xuất hiện một lần trong mỗi kỳ; hai kỳ là hai cohort khác nhau.
- Tất cả cohort đã đủ maturity, snapshot và định nghĩa được giữ cố định trong case cơ sở.

### 2.1. Dữ liệu quan sát

| Kỳ | Phân khúc | Eligible | Activated | Activation rate |
| --- | --- | ---: | ---: | ---: |
| P1 | High-fit | 2.000 | 1.600 | **80%** |
| P1 | Low-fit | 8.000 | 800 | **10%** |
| **P1 tổng** | — | **10.000** | **2.400** | **24%** |
| P2 | High-fit | 500 | 425 | **85%** |
| P2 | Low-fit | 9.500 | 1.425 | **15%** |
| **P2 tổng** | — | **10.000** | **1.850** | **18,5%** |

Quan sát:

- Tỷ lệ High-fit tăng **5 điểm phần trăm**: 80% → 85%.
- Tỷ lệ Low-fit tăng **5 điểm phần trăm**: 10% → 15%.
- Tỷ lệ toàn cục giảm **5,5 điểm phần trăm**: 24% → 18,5%.
- Tỷ trọng High-fit trong eligible giảm từ **20% xuống 5%**.
- Tổng eligible bằng nhau ở hai kỳ: 10.000.

Đây là một ví dụ về **Simpson’s paradox**: xu hướng của tỷ lệ gộp có thể ngược hướng với xu hướng trong từng nhóm do trọng số các nhóm thay đổi. Mẫu hình này không phải lỗi phép chia; nó phản ánh hai đại lượng khác nhau.

### 2.2. Tuyên bố ban đầu và câu hỏi phản biện

Tuyên bố ban đầu có thể là:

> “Activation giảm 5,5 điểm phần trăm sau thay đổi.”

Câu này là mô tả, chưa phải kết luận nguyên nhân.

Các câu hỏi tiếp theo:

1. Tỷ lệ eligible thuộc High-fit đã giảm vì thay đổi acquisition mix, hay do cách phân loại?
2. Tỷ lệ từng phân khúc tăng có ổn định theo ngày/tuần hay chỉ do vài cohort?
3. Có thay đổi nào về định nghĩa eligible, tracking hoặc cửa sổ activation?
4. Các cohort P2 đã có đủ thời gian phát sinh activation và đồng bộ sự kiện?
5. Có một yếu tố khác xảy ra cùng thời điểm?
6. Nếu giữ cơ cấu P1, tỷ lệ P2 sẽ ra sao?
7. Có nhóm đối chứng đủ tương đồng để ước lượng tác động của thay đổi không?

**Đừng kể kết quả chuẩn hóa như một con số thực tế đã quan sát.** Đó là một phép phân tích counterfactual mô tả với trọng số giả định, cần được gắn nhãn rõ.

## 3. Tách thay đổi tỷ lệ trong nhóm khỏi thay đổi cơ cấu

Đặt \(w_{t,g}\) là tỷ trọng eligible thuộc nhóm \(g\) tại kỳ \(t\), \(r_{t,g}\) là activation rate của nhóm đó.

Tỷ lệ toàn cục:

\[
R_t=\sum_g w_{t,g}r_{t,g}.
\]

### 3.1. Cơ cấu eligible

Kỳ P1:

\[
w_{1,High}=2000/10000=20\%,\quad
w_{1,Low}=80\%.
\]

Kỳ P2:

\[
w_{2,High}=500/10000=5\%,\quad
w_{2,Low}=95\%.
\]

### 3.2. Counterfactual giữ cơ cấu P1, dùng rates P2

Nếu P2 giữ trọng số P1 nhưng dùng tỷ lệ P2 đã quan sát trong mỗi nhóm:

\[
R_{P2|mix\,P1}
=0,2(0,85)+0,8(0,15)
=\boxed{29\%}.
\]

So với P1 24%, tỷ lệ chuẩn hóa tăng **5 điểm phần trăm**.

Đây là câu trả lời cho câu hỏi:

> “Nếu cơ cấu hai phân khúc giữ như P1, còn rates của từng nhóm bằng rates quan sát ở P2, tỷ lệ gộp sẽ là bao nhiêu?”

Nó **không** phải số liệu thực tế P2 (18,5%), không phải dự báo chắc chắn và không chứng minh việc thay đổi mix gây ra toàn bộ chênh lệch.

### 3.3. Phân rã theo trọng số kỳ P2

Chọn cách phân rã có **mix effect dùng rates P1** và **within effect dùng weights P2**:

\[
\Delta R=
\underbrace{\sum_g(w_{2,g}-w_{1,g})r_{1,g}}_{\text{Mix effect}}
+
\underbrace{\sum_g w_{2,g}(r_{2,g}-r_{1,g})}_{\text{Within-group effect}}.
\]

Thay số:

\[
Mix=(0,05-0,20)(0,80)+(0,95-0,80)(0,10)
\]

\[
=-0,12+0,015=\boxed{-0,105=-10,5\text{ pp}}.
\]

\[
Within=0,05(0,85-0,80)+0,95(0,15-0,10)
\]

\[
=0,0025+0,0475=\boxed{+0,05=+5\text{ pp}}.
\]

\[
\boxed{\Delta R=-10,5+5=-5,5\text{ pp}.}
\]

Kết quả phân rã phụ thuộc cách chọn reference weights. Nếu dùng weights P1 cho within và rates P2 cho mix, các thành phần có thể khác nhưng **tổng thay đổi phải giữ nguyên**. Phải ghi phương pháp, không chọn decomposition sau khi nhìn kết quả thuận lợi.

### 3.4. Câu chuyện chính xác hơn

- **Observation:** tỷ lệ toàn cục giảm 5,5 pp.
- **Composition:** tỷ trọng High-fit giảm 15 pp.
- **Within segments:** hai tỷ lệ quan sát tăng 5 pp.
- **Interpretation:** thay đổi cơ cấu có thể giải thích một phần lớn hướng đi của tỷ lệ gộp.
- **Unknown:** chưa biết nguyên nhân khiến cơ cấu đổi, liệu việc gán phân khúc có ổn định, và thay đổi vận hành có tác động causal nào.

Đó là câu chuyện giàu thông tin hơn headline “onboarding làm activation giảm”.

## 4. Alternative explanations: tạo danh sách giả thuyết cạnh tranh

Một alternative explanation tốt phải có **cơ chế hợp lý, dấu hiệu có thể quan sát, dữ liệu cần kiểm và kết quả có thể làm giả thuyết yếu đi**. “Có thể còn yếu tố khác” là quá chung để hỗ trợ quyết định.

| Giả thuyết cạnh tranh | Cơ chế có thể tạo mẫu hình | Bằng chứng cần kiểm | Điều làm giả thuyết yếu đi |
| --- | --- | --- | --- |
| **Acquisition mix đổi** | Tỷ trọng nhóm/kênh có base rate khác nhau thay đổi | Eligible mix theo cohort/channel, rates trong từng nhóm | Mix ổn định hoặc không giải thích chênh |
| **Định nghĩa eligible đổi** | Mẫu số thêm/bớt loại tài khoản | Version rule, eligibility logs, backfill | Cùng rule và coverage qua hai kỳ |
| **Tracking bị thiếu** | Activation events không được ghi nhận | Event delivery, client/server reconciliation | Log độc lập cho thấy event coverage ổn định |
| **Cohort chưa mature** | Outcome chưa có thời gian phát sinh | Age since eligibility, D7 completion | Cả hai kỳ đủ cửa sổ và ingestion lag |
| **Seasonality** | Nhu cầu/nguồn cung thay đổi theo lịch | Nhiều kỳ lịch sử, ngày lễ, weekday | Pattern không lặp và nhóm đối chứng không đổi |
| **External shock** | Outage, giá, đối thủ, chính sách tác động | Incident timeline, market data | Không có sự kiện liên quan hoặc phơi nhiễm khác |
| **Selection bias** | Người vào P2 khác về đặc tính trước treatment | Pre-treatment covariates, inclusion criteria | Cohorts tương đồng theo đặc điểm quan sát và quy trình |
| **Survivorship** | Chỉ tài khoản còn lại được đo | Entry/exit, deletion, failed signup | Full population flow được đối soát |
| **Duplicate / identity resolution** | Thay cách gộp account/device làm count đổi | Dedup rates, merge/split history | ID mapping ổn định và đã audit |
| **Channel attribution** | First/last touch đổi hoặc backfill | Attribution rule/version, touch timestamps | Attribution policy ổn định, event lineage đầy đủ |
| **Refund/cancellation timing** | Outcome tạm thời bị coi là cuối cùng | Status history, as-of snapshots | Same finalization window và restatement policy |
| **Random variation** | Mẫu hình do ngẫu nhiên | Denominator, intervals, nhiều cohort | Khoảng bất định hẹp và pattern lặp có kiểm soát |

### 4.1. Viết giả thuyết thành câu có thể kiểm

Ví dụ:

- H1: Tỷ trọng High-fit giảm trong P2 và giải thích một phần chênh lệch gộp.
- H2: Tỷ lệ activation trong mỗi phân khúc thực sự thay đổi.
- H3: P2 có event coverage thấp hơn nên activation bị ghi thiếu.
- H4: P2 chưa đủ D7 maturity nên các cohort gần ngày chốt bị censored.
- H5: Một yếu tố ngoài sản phẩm ảnh hưởng đồng thời tới acquisition và activation.
- H6: Khác biệt chỉ là dao động ngẫu nhiên trong một số cohort.

Mỗi H cần một **test plan** và một điều kiện bác bỏ. Không chỉ tìm số liệu “ủng hộ” H1 rồi dừng.

## 5. Ma trận giả thuyết – bằng chứng – hành động

Một cách thực dụng để trình bày alternative explanations:

| Giả thuyết | Dữ liệu kiểm tra | Phân tích | Nếu được hỗ trợ | Nếu không được hỗ trợ |
| --- | --- | --- | --- | --- |
| Mix shift | Eligible by segment/source | Standardization, decomposition | Xem lại targeting/channel allocation | Tập trung vào within-group changes |
| Tracking loss | Event logs và server records | Coverage by platform/version | Sửa instrumentation, reprocess | Giảm ưu tiên giả thuyết tracking |
| Maturity | Eligibility date, observation window | Matured vs provisional cohorts | Chờ cohort đủ window, restate | Tìm nguyên nhân khác |
| Seasonality | Nhiều chu kỳ lịch sử | Seasonal comparison/model | Điều chỉnh baseline | Kiểm external shocks khác |
| Causal product impact | Assignment/exposure, comparison group | Randomized test hoặc causal design | Ước lượng effect với uncertainty | Không quy nguyên nhân cho release |
| Identity change | Account/device mapping | Duplicate/merge audit | Chuẩn hóa identity rules | Loại giả thuyết này khỏi ưu tiên |

### 5.1. Xếp ưu tiên thay vì kiểm mọi thứ vô hạn

Có thể chấm mỗi giả thuyết theo:

- **Plausibility:** có cơ chế thực tế hay không?
- **Impact:** nếu đúng, quyết định có đổi không?
- **Testability:** có dữ liệu phân biệt được không?
- **Cost/time:** kiểm tra mất bao lâu?
- **Decision urgency:** cần biết trước thời điểm nào?

Một kiểm tra rẻ và có khả năng đảo quyết định (ví dụ kiểm lại denominator hoặc event coverage) thường nên làm trước một mô hình phức tạp.

Không gán các điểm số chủ quan thành “xác suất giả thuyết đúng” nếu chưa có cơ sở hiệu chỉnh. Bảng ưu tiên là công cụ tổ chức công việc, không phải posterior probability.

## 6. Giới hạn về định nghĩa, đo lường và nguồn dữ liệu

Một kết luận có thể bị giới hạn ngay cả khi phép tính đúng. Hãy phân biệt ít nhất các loại sau.

### 6.1. Construct validity: metric có đo đúng khái niệm không?

“Activation” có thể được định nghĩa là:

- Đăng nhập lần đầu.
- Hoàn tất hồ sơ.
- Tạo booking đầu tiên.
- Hoàn tất booking đầu tiên.
- Có một hành vi có tương quan với retention.

Đây là các **construct khác nhau**. Nếu metric chỉ là “đăng nhập”, không kể “người dùng đã nhận được giá trị sản phẩm” như thể đã đo được.

Câu chuyện phải nói metric quan sát là gì, metric đại diện cho khái niệm nào và bằng chứng nào xác nhận quan hệ giữa chúng.

### 6.2. Measurement validity: dữ liệu được ghi có đúng không?

Các rủi ro:

- Client event không gửi khi mạng yếu.
- Event gửi trùng do retry.
- Timestamp theo timezone khác nhau.
- Server ghi nhận booking nhưng client không ghi activation.
- SDK version mới đổi tên event/property.
- Một user dùng nhiều devices hoặc một device dùng nhiều accounts.
- Event bị late-arriving hoặc backfilled sau snapshot.

Cần **source reconciliation, event contract, deduplication, identity resolution và versioned tracking definitions**. Không lấy số lượng event làm số lượng người dùng nếu event grain khác user grain.

### 6.3. Coverage: ai không có mặt trong dữ liệu?

Dataset có thể bỏ sót:

- Người dùng không hoàn thành signup.
- Người dùng ở nền tảng/thiết bị không gửi telemetry.
- Khách hàng rời trước khi được gắn segment.
- Kênh acquisition không có attribution.
- Các ngày source bị outage.
- Kết quả chưa được đồng bộ.

Mẫu số trong bảng có thể đúng **đối với record hiện có**, nhưng không đại diện population cần ra quyết định. Cần công bố coverage theo segment, platform, source và thời gian.

### 6.4. Data lineage và reproducibility

Một số cần được truy vết tới:

- Source table/event contract.
- Grain và unique keys.
- Metric definition/version.
- Filter, cohort và attribution rules.
- Event-time, available-time, timezone.
- Snapshot/as-of watermark.
- Query/code/model version.
- Exclusions, null handling, dedup.
- Refresh timestamp và restatement history.

Không có lineage, người khác không thể tái tạo hoặc giải thích vì sao số thay đổi sau refresh.

## 7. Missing data, censoring và giới hạn suy luận

### 7.1. Missing outcome không đồng nghĩa không có outcome

Giả sử có 1.000 eligible accounts, chỉ 800 có outcome status đủ dữ liệu; trong 800 đó có 240 activated.

Observed-case rate:

\[
240/800=\boxed{30\%}.
\]

Nếu 200 missing accounts không có thông tin outcome, tỷ lệ toàn population chỉ bị chặn bởi:

- Nếu **không ai trong 200** activated: \(240/1000=\boxed{24\%}\).
- Nếu **cả 200** đều activated: \(440/1000=\boxed{44\%}\).

\[
\boxed{24\%\le R_{all}\le44\%}.
\]

Đây là **worst-case bounds**, không phải confidence interval. Khoảng rộng cho thấy dữ liệu missing có thể thay đổi kết luận.

### 7.2. MCAR, MAR và MNAR

| Cơ chế | Ý nghĩa | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| **MCAR** | Missing không liên quan biến quan sát hay không quan sát | Một lỗi lưu trữ ngẫu nhiên ảnh hưởng một số dòng | Có thể mất precision; complete-case có thể không bias trong giả định nghiêm ngặt |
| **MAR** | Missing phụ thuộc biến đã quan sát | Telemetry thiếu nhiều hơn ở Android cũ, nhưng platform/version có sẵn | Có thể stratify/weight/impute nếu model hợp lệ |
| **MNAR** | Missing còn phụ thuộc outcome/giá trị chưa quan sát | Người gặp lỗi nghiêm trọng ít gửi event success hơn | Không thể sửa chỉ bằng biến đã quan sát; cần sensitivity/bounds/thu thập thêm |

Không mặc định dữ liệu missing là MCAR chỉ vì không thấy pattern trong một bảng tổng hợp.

### 7.3. Censoring và observation window

Nếu activation được định nghĩa “trong 7 ngày sau eligible”, một tài khoản vừa eligible hôm qua chưa có đủ thời gian để được gắn nhãn “không activation”.

Phân biệt:

- **Matured cohort:** đã đi hết 7 ngày và ingestion buffer.
- **Provisional cohort:** chưa đủ cửa sổ, phải đánh dấu pending.
- **Right-censored observation:** chưa thấy event trong thời gian quan sát, nhưng event có thể xảy ra sau cutoff.
- **Finalized failure:** đã đủ window, nguồn complete và không có qualifying event theo rule.

Coi provisional là failure thường làm rate gần hiện tại thấp giả; bỏ hết provisional mà không công bố có thể làm quần thể được báo cáo nhỏ và khác population.

### 7.4. Bounds không thay thế một kế hoạch thu thập dữ liệu

Nếu bounds 24–44% quá rộng để quyết định:

1. Xác định nguồn missing tập trung ở đâu.
2. Khôi phục event logs/backfill nếu hợp lệ.
3. Kiểm tra outcome từ nguồn độc lập được phê duyệt.
4. Báo coverage theo platform/channel/time.
5. Chạy sensitivity theo các giả định missing outcome.
6. Nếu cần, thay đổi instrumentation để giảm missing trong tương lai.

Không chọn giả định “missing giống observed” chỉ vì nó tạo ra một con số gọn.


## 8. Selection bias và survivorship: ai được đưa vào câu chuyện?

### 8.1. Selection vào population

Giả sử analyst chỉ xem những account đã:

- Hoàn tất signup.
- Có đủ telemetry.
- Được gán acquisition channel.
- Được phân loại High-fit/Low-fit.
- Còn tồn tại tại thời điểm trích xuất.

Kết quả sẽ mô tả **những account thỏa các điều kiện chọn đó**, không nhất thiết là toàn bộ khách tiềm năng hoặc mọi người bắt đầu hành trình.

Nếu onboarding change ảnh hưởng cả khả năng hoàn tất signup và activation, chỉ phân tích những người hoàn tất signup có thể loại bỏ một phần tác động cần đo. Cần xác định **population/estimand** trước khi lọc.

### 8.2. Survivorship bias

Nếu chỉ nhìn các account còn hoạt động tại cuối kỳ, những người rời đi sớm có thể biến mất khỏi bảng. Dashboard khi đó có thể đánh giá quá cao retention, satisfaction hoặc mức độ sử dụng.

Câu hỏi cần đặt:

- Người rời hệ thống có còn trong cohort ban đầu không?
- Có ghi nhận deletion/closure/opt-out hay chỉ thiếu event?
- Có thay đổi quy tắc giữ/xóa dữ liệu giữa các kỳ?
- Người dùng không có activity có bị loại khỏi nguồn?
- Có phân biệt “không hoạt động” và “không quan sát được” không?

**Không hoạt động là một outcome có thể đo**, không phải lý do để xóa account khỏi mẫu.

### 8.3. Collider và điều kiện hóa sai

Một ví dụ khái niệm:

- Acquisition source ảnh hưởng xác suất hoàn tất signup.
- Product experience cũng ảnh hưởng xác suất hoàn tất signup.
- Analyst chỉ so activation **trong số người đã signup thành công**.

Signup completion là biến chịu ảnh hưởng của cả source và product. Điều kiện hóa trên một biến chung như vậy có thể tạo **collider bias**, làm hai yếu tố trông có liên quan ngay cả khi trước đó độc lập.

Không phải mọi segment filter đều gây collider bias; cần hiểu **quan hệ tạo ra biến chọn mẫu** và câu hỏi nhân quả đang muốn trả lời.

### 8.4. Denominator phải bao gồm những ai?

Trước khi viết headline, trả lời bằng một câu:

> “Kết quả này áp dụng cho **ai**, trong **khoảng thời gian nào**, đã đáp ứng **điều kiện đủ điều kiện nào**, và ai bị loại khỏi phép tính?”

Nếu không trả lời được, câu chuyện chưa có population contract.

## 9. Confounding, before–after và causal inference

### 9.1. Before–after chỉ mô tả sự khác nhau theo thời gian

Giả sử một onboarding release xuất hiện giữa P1 và P2. Có thể đồng thời thay đổi:

- Channel mix.
- Giá/khuyến mãi.
- Mùa vụ.
- Nguồn cung.
- Phân bổ ngân sách.
- Định nghĩa eligible.
- Tracking SDK.
- Chính sách xác minh tài khoản.
- Tình trạng hệ thống hoặc đối thủ.

Một chênh lệch:

\[
ObservedChange=Y_{P2}-Y_{P1}
\]

không tự bằng:

\[
CausalEffect=Y_{P2}(1)-Y_{P2}(0).
\]

Vế causal cần so sánh outcome cùng một population/tình huống dưới treatment và counterfactual; không quan sát đồng thời cả hai cho cùng một đơn vị, nên cần thiết kế nhận diện.

### 9.2. Confounder

Một biến \(Z\) là confounder tiềm năng khi nó liên quan tới **exposure/treatment** và **outcome**, theo cấu trúc nhân quả phù hợp. Ví dụ:

- Campaign targeting vừa thay đổi khả năng được tiếp xúc với onboarding mới, vừa liên quan intent.
- Ngày lễ làm thay đổi channel allocation và nhu cầu đặt phòng.
- Device/platform vừa ảnh hưởng exposure vừa ảnh hưởng event tracking.

Chỉ đưa mọi biến có sẵn vào regression không đảm bảo giải quyết confounding; có thể điều chỉnh nhầm **mediator**, **collider** hoặc biến hậu treatment.

### 9.3. Một DAG đơn giản để thảo luận

~~~mermaid
flowchart LR
    Z["Intent / season / platform"] --> T["Exposure to change"]
    Z --> Y["Activation outcome"]
    T --> Y
    T --> S["Observed / completed signup"]
    Y --> S
    S --> O["Included in analysis"]
~~~

Sơ đồ minh họa:

- \(Z\) có thể gây confounding vì liên quan cả exposure và outcome.
- Chỉ phân tích người có \(S=1\) có thể điều kiện hóa trên biến hậu treatment/collider.
- Không thể quyết định tập covariates chỉ bằng tương quan trong một dashboard.

DAG là **giả định nhân quả cần tranh luận**, không phải thứ được chứng minh bởi dữ liệu quan sát.

### 9.4. Khi nào cần thiết kế nào?

| Câu hỏi | Thiết kế phù hợp có thể cân nhắc | Giới hạn cần nêu |
| --- | --- | --- |
| Thay đổi UI có làm activation tăng? | Randomized A/B test | Spillover, noncompliance, sample ratio mismatch |
| Không thể randomize nhưng có nhóm đối chứng | Difference-in-differences | Parallel trends, no differential shocks |
| Một policy có ngưỡng eligibility rõ | Regression discontinuity | Continuity, manipulation quanh cutoff |
| Có dữ liệu trước/sau nhiều kỳ | Interrupted time series | Concurrent events, trend/specification |
| So nhóm không randomize | Matching/weighting/regression | Unmeasured confounding, overlap |
| Muốn mô tả phân khúc | Stratified descriptive analysis | Không tự có causal interpretation |
| Muốn dự báo outcome | Predictive validation/backtesting | Accuracy không phải treatment effect |

### 9.5. Difference-in-differences: ví dụ số học minh họa

Một tình huống **độc lập** với case P1/P2:

| Nhóm | Trước | Sau | Chênh |
| --- | ---: | ---: | ---: |
| Treatment | 20% | 28% | +8 pp |
| Control | 18% | 22% | +4 pp |

DiD point estimate:

\[
\widehat{DiD}=(28-20)-(22-18)
=\boxed{+4\text{ pp}}.
\]

Không được viết “treatment chắc chắn tăng 4 pp” chỉ từ phép trừ. Cần kiểm tra:

- Parallel trends trước treatment, càng nhiều pre-period càng tốt.
- Không có shock khác ảnh hưởng riêng treatment.
- Không có spillover/contamination giữa nhóm.
- Định nghĩa và composition của hai nhóm ổn định.
- Assignment/exposure và timing được xác định.
- Standard errors phù hợp với unit of assignment và clustering.
- Placebo/pre-trend và robustness specifications.

Nếu parallel trends không hợp lý, DiD estimate không có diễn giải nhân quả đáng tin.

## 10. Seasonality và các yếu tố cùng thời điểm

### 10.1. Một mốc release không phải mốc duy nhất trên timeline

Timeline của một dashboard nên ghi đồng thời:

- Ngày thay đổi sản phẩm/marketing.
- Ngày thay đổi tracking/SDK.
- Ngày bắt đầu chiến dịch/khuyến mãi.
- Ngày nghỉ lễ hoặc thay đổi lịch.
- Sự cố hệ thống/nguồn cung.
- Thay đổi policy eligibility/verification.
- Ngày refresh, snapshot và backfill.
- Maturity cutoff của cohort.

Nếu hai sự kiện diễn ra cùng thời điểm, before–after khó tách tác động của từng sự kiện.

### 10.2. So sánh cùng weekday/season

So sánh một tuần có nhiều ngày nghỉ với một tuần làm việc bình thường có thể gây nhầm lẫn. Các lựa chọn:

- So cùng thứ trong tuần.
- Dùng nhiều chu kỳ lịch sử.
- Kiểm tra cùng mùa/tháng năm trước nếu metric và nguồn tương đương.
- Model seasonality và holiday effects khi có đủ lịch sử.
- Hiển thị daily/weekly distributions để thấy một vài ngày bất thường.

Không chọn baseline “đẹp” nhất rồi bỏ qua các kỳ khác.

### 10.3. External shocks có thể là lời giải thích thay thế

Ví dụ một đợt outage ở cổng thanh toán có thể:

- Làm booking completion giảm.
- Làm event paid không được gửi.
- Làm customer support tickets tăng.
- Khiến traffic chuyển sang một channel khác.

Nếu các KPI cùng thay đổi, chúng có thể cùng phản ánh một shock, không phải nguyên nhân của nhau. Cần timeline incident, exposure theo segment và nguồn đo độc lập.

## 11. Measurement changes và attribution changes

### 11.1. Đổi event definition có thể tạo “tăng trưởng” giả

Giả sử trước P1, activation được ghi khi server xác nhận profile; sang P2, SDK client ghi ngay khi người dùng bấm nút. Số activation có thể tăng dù hành vi có giá trị thực không đổi.

Kiểm tra:

- Event schema/version và effective date.
- Event name/property definitions.
- Client/server source precedence.
- Deduplication key.
- Retry behavior.
- Identity stitching.
- Timezone and timestamp parsing.
- Event latency and late-arriving rates.
- Backfill/restatement.

### 11.2. Attribution rule có thể đổi phân khúc

First-touch và last-touch có thể gán cùng một account sang hai kênh khác nhau. Nếu attribution window đổi, channel mix và within-channel rates đều có thể thay đổi.

Cần công bố:

- Attribution model/version.
- Lookback window.
- Touchpoint eligibility.
- Cross-device stitching rules.
- Unknown/unattributed bucket.
- Backfill date and restatement behavior.

Không diễn giải “Paid tăng” nếu thực ra rule gán kênh thay đổi.

### 11.3. Đo cùng một khái niệm qua các kỳ

Nếu một KPI không đo cùng construct, có thể cần:

- Tạo **bridge period** để chạy song song old/new definition.
- Recompute historical data theo một định nghĩa chung nếu raw data đủ.
- Hiển thị discontinuity marker trên chart.
- Chia series thành hai phiên bản.
- Ghi rõ phần lịch sử không thể tái tạo.

Không nối hai series bằng một đường liên tục mà không đánh dấu structural break.

## 12. Uncertainty: điểm ước lượng không phải toàn bộ câu chuyện

### 12.1. Point estimate

Từ 240 activations trong 800 accounts có outcome quan sát:

\[
\hat p=240/800=\boxed{30\%}.
\]

Đây là một ước lượng mẫu, không phải giá trị chắc chắn của population. Cần nêu:

- Denominator là 800 **observed outcomes**, không phải 1.000 eligible.
- Sampling/selection mechanism.
- Independence/cluster assumptions.
- Outcome definition and maturity.
- Missingness and source coverage.

### 12.2. Wilson interval cho tỷ lệ nhị phân

Với \(x\) successes trong \(n\) trials, \(\hat p=x/n\), \(z\) là quantile chuẩn, Wilson interval:

\[
CI_{Wilson}=
\frac{
\hat p+\frac{z^2}{2n}
\pm z\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}
}{
1+\frac{z^2}{n}
}.
\]

Wilson interval thường có tính chất tốt hơn Wald interval ở các tỷ lệ/cỡ mẫu vừa hoặc gần biên. Nhưng nó vẫn dựa trên mô hình nhị thức và cách lấy mẫu phù hợp. Nếu observations cluster theo campaign, household, region hoặc thời gian, cần phương pháp phù hợp với dependence.

**Confidence interval không khắc phục selection bias, missing-not-at-random hoặc measurement error.**

### 12.3. Statistical uncertainty và practical significance

Một chênh 0,2 pp có thể “statistically significant” ở mẫu cực lớn nhưng không đủ tác động để đổi quyết định. Một chênh 5 pp trong mẫu nhỏ có thể rất bất định.

Nêu riêng:

- **Effect size:** chênh bao nhiêu pp/đơn vị tiền?
- **Uncertainty:** interval/SE/posterior distribution ra sao?
- **Practical threshold:** mức thay đổi nào đủ ý nghĩa kinh doanh?
- **Decision impact:** có đổi lựa chọn, ngân sách hoặc risk limit không?

Không dùng một p-value như headline thay cho độ lớn và tác động.

### 12.4. Multiple comparisons

Nếu thử 50 phân khúc, 20 metrics và nhiều mốc thời gian, có thể tình cờ tìm được một “winner”. Cần:

- Xác định primary metric/hypothesis trước.
- Ghi số phép so sánh đã thực hiện.
- Dùng family-wise error/FDR correction khi phù hợp.
- Dùng holdout/replication cohort.
- Tránh chỉ báo cáo subgroup tốt nhất sau khi thử nhiều nhóm.

Exploratory findings vẫn có ích, nhưng phải gắn nhãn **hypothesis-generating**, không coi là confirmatory.

## 13. Sensitivity analysis và robustness

### 13.1. Đổi giả định có hợp lý không?

Một kết luận đáng tin cần kiểm tra xem nó có còn đứng vững khi thay đổi:

- Maturity window hoặc ingestion buffer.
- Definition của eligible/activation.
- Cách xử lý missing outcome.
- Attribution window/model.
- Segment classification threshold.
- Deduplication/identity resolution.
- Outlier treatment.
- Time period/baseline.
- Weighting/standardization population.
- Model specification/covariates.

### 13.2. Sensitivity không phải tùy ý thay giả định

Tạo bảng:

| Phân tích | Giả định | Kết quả | Diễn giải |
| --- | --- | --- | --- |
| Base | Metric contract đã duyệt | −5,5 pp overall | Quan sát chính |
| Fixed mix | Dùng weights P1 cho P2 | 29% standardized | +5 pp dưới mix cố định |
| Missing worst-case | 200 missing đều không activated | 24% | Cận dưới |
| Missing best-case | 200 missing đều activated | 44% | Cận trên |
| Matured only | Chỉ cohort đủ D7 | Cần tính lại | Kiểm censoring |
| Alternate attribution | Một rule hợp lệ khác | Cần tính lại | Kiểm robustness channel mix |

Các giả định phải có **lý do thực tế**. Không dùng một loạt scenario không có cơ sở chỉ để tạo cảm giác đã “kiểm tra mọi thứ”.

### 13.3. Robustness checklist

Một câu chuyện mạnh hơn khi:

- Hướng kết luận không đổi ở các định nghĩa hợp lệ thay thế.
- Những thay đổi còn lại có giải thích được.
- Không phụ thuộc vào một ngày, một nhóm nhỏ hoặc một outlier.
- Dùng các snapshot/coverage nhất quán.
- Tái tạo được bằng query/code khác.
- Được xác nhận bằng nguồn độc lập hoặc một cohort mới khi cần.

Nếu kết luận đổi dấu dưới giả định hợp lý, hãy trình bày nó là **sensitive**, không chọn scenario thuận ý.


## 14. Triangulation: kiểm tra một câu chuyện từ nhiều nguồn

Triangulation là dùng các nguồn hoặc phương pháp khác nhau để kiểm tra cùng một cơ chế, thay vì lặp lại cùng một bảng dữ liệu dưới nhiều biểu đồ.

Ví dụ giả thuyết **tracking bị thiếu**:

| Nguồn | Dấu hiệu cần kiểm | Giá trị bổ sung | Giới hạn |
| --- | --- | --- | --- |
| Client analytics events | Activation event giảm sau SDK release | Gần hành vi người dùng | Có thể mất do mạng/permission |
| Server-side records | Profile/booking completed | Ít phụ thuộc client | Có thể đo business outcome khác |
| SDK delivery telemetry | Retry, dropped events, error rate | Kiểm instrumentation | Không tự chứng minh outcome |
| Support tickets | Khách báo không hoàn tất flow | Tín hiệu định tính | Selection bias, không đại diện toàn bộ |
| Experiment assignment logs | Exposure/treatment thật | Hỗ trợ causal design | Assignment không đồng nghĩa exposure |
| Data warehouse snapshots | Late-arrival/backfill và restatement | Kiểm thời điểm dữ liệu | Phụ thuộc pipeline/lineage |

### 14.1. Nguồn độc lập thật sự hay chỉ là bản sao?

Nếu dashboard, notebook và report đều đọc cùng một bảng event đã thiếu dữ liệu, ba báo cáo khớp nhau **không phải ba nguồn xác nhận độc lập**.

Hỏi:

- Dữ liệu được sinh ở hệ thống nào?
- Có cùng SDK/event pipeline không?
- Có chung lỗi upstream không?
- Có cùng logic dedup/attribution không?
- Ai kiểm tra source-of-truth?
- Có một phép đo độc lập đủ phù hợp với construct cần đánh giá không?

### 14.2. Bằng chứng định tính và định lượng

Phỏng vấn người dùng có thể gợi ý rằng một bước onboarding khó hiểu. Event data có thể cho thấy drop-off tăng ở bước đó. A/B test có thể kiểm tra thay đổi nội dung hướng dẫn có cải thiện completion không.

Ba loại bằng chứng hỗ trợ nhau, nhưng **mỗi loại trả lời câu hỏi khác nhau**:

- Interview: người dùng mô tả trải nghiệm/động cơ.
- Behavioral analytics: hành vi được ghi nhận.
- Experiment: tác động của một can thiệp trong điều kiện thiết kế.

Không lấy vài trích dẫn nổi bật làm tỷ lệ phổ biến; cũng không bỏ insight định tính chỉ vì không có số lượng lớn.

### 14.3. Negative evidence cũng cần trình bày

Ví dụ: giả thuyết tracking bị thiếu dự đoán client activation events giảm nhưng server-confirmed completion ổn định. Nếu cả hai cùng giảm và SDK telemetry ổn định, giả thuyết tracking có thể yếu đi, nhưng không tự bị bác bỏ hoàn toàn.

Một câu chuyện đáng tin nêu **điều gì không xuất hiện như dự đoán**. Không chỉ trích dẫn những dấu hiệu thuận với kết luận chính.

## 15. Từ phân tích sang câu chuyện: một cấu trúc có thể kiểm chứng

Có thể dùng cấu trúc **Context → Observation → Tension → Alternatives → Evidence → Decision → Next test**.

### 15.1. Context

Nêu quyết định cần hỗ trợ, người nghe và metric:

> “Nhóm cần hiểu vì sao activation account mới thay đổi giữa hai cohort để quyết định có nên điều chỉnh onboarding và phân bổ acquisition hay không.”

### 15.2. Observation

Đưa ra một con số chính và denominator:

> “Activation giảm từ 2.400/10.000 (24%) xuống 1.850/10.000 (18,5%), tức −5,5 điểm phần trăm.”

### 15.3. Tension

Nêu điều làm dữ liệu đáng chú ý:

> “Tuy nhiên, tỷ lệ High-fit tăng từ 80% lên 85%, còn Low-fit tăng từ 10% lên 15%.”

### 15.4. Alternatives

Nêu ít nhất hai lời giải thích cạnh tranh có cơ chế:

> “Tỷ lệ tổng giảm có thể liên quan việc tỷ trọng High-fit giảm từ 20% xuống 5%; cũng cần kiểm tra eligibility, event coverage và maturity.”

### 15.5. Evidence

Nêu điều đã kiểm và chưa kiểm:

> “Chuẩn hóa theo trọng số P1 cho tỷ lệ P2 là 29%, nhưng đây là counterfactual mô tả. Chưa có control group hoặc kiểm chứng instrumentation độc lập.”

### 15.6. Decision

Chọn hành động tương xứng với bằng chứng:

> “Chưa thay đổi rollout dựa riêng trên chênh lệch before–after; ưu tiên xác minh acquisition mix và tracking, đồng thời xem lại experiment design.”

### 15.7. Next test

Nêu phép kiểm cụ thể, owner và thời hạn:

> “Data Engineering đối soát server/client activation events theo SDK version; Growth Analytics chuẩn hóa channel mix; Product Analytics rà soát assignment/exposure và đề xuất randomized test nếu rollout còn khả thi.”

Một câu chuyện không nhất thiết có đủ bảy heading trong slide. Nhưng người viết cần trả lời đủ các câu hỏi này trước khi rút gọn.

## 16. Chọn cách trình bày và biểu đồ

### 16.1. Một biểu đồ cho một câu hỏi

| Câu hỏi | Biểu đồ phù hợp | Cần ghi rõ |
| --- | --- | --- |
| Tỷ lệ thay đổi theo thời gian? | Line chart | Denominator/cohort, maturity, confidence band nếu phù hợp |
| Tỷ lệ giữa hai segment? | Dot plot/forest plot | Sample sizes, intervals, segment definitions |
| Cơ cấu population thay đổi? | 100% stacked bars | Eligible counts, period, categories |
| Mix giải thích thay đổi tổng? | Waterfall/decomposition | Reference weights và thứ tự phân rã |
| Missing data tập trung ở đâu? | Heatmap/missingness matrix | Source, platform, time, denominator |
| Trước–sau và control? | Difference chart | Treatment/control, baseline, pre-trend |
| Nhiều giả thuyết? | Evidence matrix | Supporting, contradicting, untested |

### 16.2. Không dùng chart để che denominator

Khi so activation rates, đưa cả:

- Rate (trục %).
- Numerator/denominator hoặc sample size.
- Period/cohort definition.
- Maturity/as-of.
- Segment composition nếu quan trọng.

Một chart chỉ có 24% và 18,5% mà không ghi 10.000 eligible ở mỗi kỳ có thể khiến người nghe không biết population có thay đổi hay không.

### 16.3. Tránh các thủ thuật thị giác gây hiểu sai

- Trục y bị cắt có thể phóng đại chênh nhỏ.
- Dùng 3D/pie nhiều lát làm khó so sánh.
- Dùng màu đỏ/xanh để ngầm kết luận tốt/xấu trước khi nói metric.
- Nối hai định nghĩa metric khác nhau bằng một đường liên tục.
- Không hiển thị missing/unknown bucket.
- Dùng stacked chart nhưng tổng mỗi cột khác nhau mà không nói rõ.
- Sắp xếp segment sau khi nhìn outcome rồi tạo cảm giác xu hướng đã được dự đoán.
- Dùng trendline trên quá ít điểm mà không công bố.
- Dùng quá nhiều chữ số thập phân cho dữ liệu không chính xác tới mức đó.

### 16.4. Annotation nên làm rõ, không ép diễn giải

Một annotation tốt:

> “Ngày bắt đầu SDK v2 — event schema thay đổi; so sánh cần đối soát client/server.”

Annotation không tốt:

> “SDK v2 làm activation giảm.”

Câu thứ hai khẳng định nhân quả mà timeline đơn thuần chưa chứng minh.

## 17. Ngôn ngữ thể hiện mức độ bằng chứng

Chọn động từ đúng với bằng chứng:

| Mức bằng chứng | Cách diễn đạt phù hợp | Tránh |
| --- | --- | --- |
| Mô tả | “ghi nhận”, “quan sát”, “cao hơn/thấp hơn trong mẫu” | “gây ra” |
| Liên hệ | “có liên quan”, “đồng biến trong dữ liệu” | “là nguyên nhân” |
| Giả thuyết | “có thể giải thích”, “phù hợp với giả thuyết” | “chứng minh” |
| Dự báo | “mô hình dự báo”, “theo các giả định” | “chắc chắn sẽ” |
| Thí nghiệm hợp lệ | “ước lượng tác động trong population và thời gian thử nghiệm” | “áp dụng chắc chắn cho mọi nhóm” |
| Kết quả còn thiếu dữ liệu | “chưa đủ coverage để kết luận” | “không có sự kiện” |

### 17.1. Ba loại kết luận nên tách

**Known:** dữ liệu và metric đã được kiểm, ví dụ \(1850/10000=18,5\%\).

**Plausible:** giải thích phù hợp nhưng chưa nhận diện, ví dụ thay đổi composition có thể tạo phần lớn hướng giảm tổng.

**Unknown:** chưa có dữ liệu để xác định, ví dụ lý do tỷ trọng High-fit giảm hoặc tác động nhân quả của onboarding.

Đừng gộp “plausible” và “known” vào cùng một bullet.

### 17.2. Khi nào dùng “không có bằng chứng”?

“Không tìm thấy bằng chứng” không đồng nghĩa “bằng chứng không tồn tại”. Có thể do:

- Sample size nhỏ.
- Metric không nhạy.
- Source thiếu coverage.
- Thiết kế không có khả năng nhận diện.
- Khoảng tin cậy rộng.
- Chưa kiểm đúng segment/window.

Nêu **khả năng phát hiện và giới hạn kiểm định** nếu kết luận dựa trên kết quả không có ý nghĩa thống kê.

## 18. Python/pandas: tái tạo số liệu, mix decomposition và missing bounds

Các khối Python chạy tuần tự trong Python 3 với **NumPy và pandas**. Mọi records được tạo trong code; không đọc file hoặc dữ liệu khách hàng bên ngoài.

### 18.1. Tạo dữ liệu giả lập

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame([
    ("P1","High-fit",2000,1600),
    ("P1","Low-fit",8000,800),
    ("P2","High-fit",500,425),
    ("P2","Low-fit",9500,1425),
], columns=["period","segment","eligible","activated"])

df["rate"] = df["activated"]/df["eligible"]
df["weight"] = (
    df["eligible"]/
    df.groupby("period")["eligible"].transform("sum")
)

assert len(df)==4
assert df.groupby("period")["eligible"].sum().to_dict()=={
    "P1":10000,"P2":10000
}
assert df.groupby("period")["activated"].sum().to_dict()=={
    "P1":2400,"P2":1850
}
assert (df["activated"]<=df["eligible"]).all()
assert (df["eligible"]>0).all()

print(df)
~~~

### 18.2. Tính rate đúng và so với unweighted mean

~~~python
period_summary=(
    df.groupby("period")[["eligible","activated"]]
      .sum()
)
period_summary["rate"]=(
    period_summary["activated"]/
    period_summary["eligible"]
)

unweighted_rates=(
    df.groupby("period")["rate"].mean()
)

assert np.isclose(period_summary.loc["P1","rate"],.24)
assert np.isclose(period_summary.loc["P2","rate"],.185)
assert np.isclose(unweighted_rates.loc["P1"],.45)
assert np.isclose(unweighted_rates.loc["P2"],.50)

print(period_summary)
print("Unweighted segment-rate means:",unweighted_rates)
~~~

Ở đây trung bình rates nhóm cho P1 là 45% và P2 là 50%; chúng **không** phải overall rates 24% và 18,5%. Không sử dụng trung bình hai segment rates làm headline.

### 18.3. Decomposition mix/within

~~~python
rates=df.pivot(
    index="segment",columns="period",values="rate"
)
weights=df.pivot(
    index="segment",columns="period",values="weight"
)

mix_effect=float(
    ((weights["P2"]-weights["P1"])*rates["P1"]).sum()
)
within_effect=float(
    (weights["P2"]*(rates["P2"]-rates["P1"])).sum()
)
overall_change=float(
    period_summary.loc["P2","rate"]
    -period_summary.loc["P1","rate"]
)

assert np.isclose(mix_effect,-.105)
assert np.isclose(within_effect,.05)
assert np.isclose(overall_change,-.055)
assert np.isclose(
    mix_effect+within_effect,overall_change
)

standardized_p2=float(
    (weights["P1"]*rates["P2"]).sum()
)
assert np.isclose(standardized_p2,.29)

print({
    "mix_effect_pp":100*mix_effect,
    "within_effect_pp":100*within_effect,
    "overall_change_pp":100*overall_change,
    "P2_rate_at_P1_mix":standardized_p2
})
~~~

### 18.4. Bounds khi missing outcomes

~~~python
eligible=1000
observed=800
activated_observed=240
missing=eligible-observed

observed_case_rate=activated_observed/observed
lower_bound=activated_observed/eligible
upper_bound=(activated_observed+missing)/eligible

assert missing==200
assert np.isclose(observed_case_rate,.30)
assert np.isclose(lower_bound,.24)
assert np.isclose(upper_bound,.44)

print({
    "observed_case_rate":observed_case_rate,
    "worst_case_lower":lower_bound,
    "best_case_upper":upper_bound
})
~~~

Bounds trên giả định mỗi missing account có outcome nhị phân hợp lệ và không có thêm duplicate/eligibility error. Nếu denominator cũng thiếu hoặc eligibility sai, cần mở rộng bounds và source QA.

### 18.5. Wilson interval: chỉ cho observed 240/800

~~~python
def wilson_interval(successes,n,z=1.959963984540054):
    if n<=0 or not 0<=successes<=n:
        raise ValueError("Invalid binomial counts")
    p=successes/n
    z2=z*z
    denominator=1+z2/n
    center=(p+z2/(2*n))/denominator
    half=z*np.sqrt(
        p*(1-p)/n+z2/(4*n*n)
    )/denominator
    return center-half,center+half

ci_low,ci_high=wilson_interval(240,800)

assert np.isclose(ci_low,.2692622821,atol=1e-9)
assert np.isclose(ci_high,.3326492684,atol=1e-9)

print({
    "observed_rate":240/800,
    "wilson_95_low":ci_low,
    "wilson_95_high":ci_high
})
~~~

Kết quả xấp xỉ **30% [26,93%; 33,26%]** theo giả định binomial độc lập của **800 outcomes observed**. Interval này **không bao gồm uncertainty từ 200 missing**, không chứng minh missing-at-random và không áp dụng tự động cho 1.000 eligible.

## 19. Base R: đối soát độc lập và trình bày bounds

### 19.1. Tạo và tổng hợp

~~~r
story <- data.frame(
  period=c("P1","P1","P2","P2"),
  segment=c("High-fit","Low-fit","High-fit","Low-fit"),
  eligible=c(2000,8000,500,9500),
  activated=c(1600,800,425,1425),
  stringsAsFactors=FALSE
)

story$rate <- story$activated/story$eligible

stopifnot(
  nrow(story)==4,
  all(story$eligible>0),
  all(story$activated>=0),
  all(story$activated<=story$eligible)
)

period_total <- aggregate(
  story[c("eligible","activated")],
  by=list(period=story$period),
  FUN=sum
)
period_total$rate <- (
  period_total$activated/period_total$eligible
)

stopifnot(
  isTRUE(all.equal(period_total$rate,c(.24,.185))),
  isTRUE(all.equal(
    period_total$eligible,c(10000,10000)
  )),
  isTRUE(all.equal(
    period_total$activated,c(2400,1850)
  ))
)

print(period_total)
~~~

### 19.2. Tính decomposition

~~~r
rate_wide <- reshape(
  story[,c("period","segment","rate")],
  idvar="segment",
  timevar="period",
  direction="wide"
)
weight_wide <- reshape(
  transform(
    story,
    weight=eligible/
      ave(eligible,period,FUN=sum)
  )[,c("period","segment","weight")],
  idvar="segment",
  timevar="period",
  direction="wide"
)

mix <- sum(
  (weight_wide$weight.P2-weight_wide$weight.P1)
  *rate_wide$rate.P1
)
within <- sum(
  weight_wide$weight.P2
  *(rate_wide$rate.P2-rate_wide$rate.P1)
)
delta <- period_total$rate[2]-period_total$rate[1]

stopifnot(
  isTRUE(all.equal(mix,-.105)),
  isTRUE(all.equal(within,.05)),
  isTRUE(all.equal(mix+within,delta))
)

print(c(
  mix_pp=100*mix,
  within_pp=100*within,
  total_pp=100*delta
))
~~~

### 19.3. Missing bounds và Wilson

~~~r
n_eligible <- 1000
n_observed <- 800
n_activated <- 240
n_missing <- n_eligible-n_observed

observed_rate <- n_activated/n_observed
lower_bound <- n_activated/n_eligible
upper_bound <- (n_activated+n_missing)/n_eligible

stopifnot(
  observed_rate==.30,
  lower_bound==.24,
  upper_bound==.44
)

wilson <- function(x,n,z=1.959963984540054) {
  stopifnot(n>0,x>=0,x<=n)
  p <- x/n
  den <- 1+z^2/n
  center <- (p+z^2/(2*n))/den
  half <- z*sqrt(
    p*(1-p)/n+z^2/(4*n^2)
  )/den
  c(lower=center-half,upper=center+half)
}

ci <- wilson(240,800)
stopifnot(
  abs(ci["lower"]-.2692622821)<1e-9,
  abs(ci["upper"]-.3326492684)<1e-9
)

print(list(
  observed_rate=observed_rate,
  worst_case=lower_bound,
  best_case=upper_bound,
  wilson_observed_only=ci
))
~~~

### 19.4. Vẽ biểu đồ đơn giản

~~~r
barplot(
  period_total$rate,
  names.arg=period_total$period,
  ylim=c(0,.30),
  ylab="Activation rate",
  main="Overall rate — synthetic cohorts"
)

barplot(
  matrix(
    c(.80,.10,.85,.15),
    nrow=2,
    dimnames=list(
      c("High-fit","Low-fit"),
      c("P1","P2")
    )
  ),
  beside=TRUE,
  ylim=c(0,1),
  ylab="Activation rate",
  main="Within-segment rates"
)
~~~

Biểu đồ tổng và biểu đồ phân khúc trả lời **hai câu hỏi khác nhau**. Khi đặt cạnh nhau, cần ghi cả eligible counts để người đọc thấy sự dịch chuyển trọng số.


## 20. Evidence ledger: theo dõi điều biết, điều suy luận và điều chưa kiểm

Trước khi chuẩn bị slide hoặc memo, lập một **evidence ledger**. Nó ngăn một giả thuyết được lặp lại nhiều lần rồi dần biến thành “sự thật” trong câu chuyện.

| Claim | Loại claim | Nguồn/analysis | Trạng thái bằng chứng | Giới hạn | Next action |
| --- | --- | --- | --- | --- | --- |
| Overall rate P1=24%, P2=18,5% | Observation | Eligible/activated cohort table | Đã đối soát trong case | Dữ liệu giả lập | Báo đúng denominator |
| High-fit 80%→85% | Observation | Segment counts | Đã đối soát trong case | Phụ thuộc định nghĩa segment | Kiểm rule gán segment |
| High-fit share 20%→5% | Observation | Eligible counts | Đã đối soát trong case | Không giải thích nguyên nhân mix đổi | Truy nguồn acquisition |
| Mix có thể giải thích chiều giảm tổng | Interpretation | Standardization/decomposition | Hỗ trợ mô tả | Reference weights là lựa chọn phân tích | Công bố công thức |
| Onboarding gây giảm activation | Causal hypothesis | Before/after timeline | Chưa nhận diện | Confounding, selection, seasonality | Randomized/causal design |
| Tracking bị mất event | Alternative hypothesis | Client/server logs | Chưa kiểm trong case | Cần source độc lập | Event reconciliation |
| P2 chưa mature | Alternative hypothesis | Cohort age/watermark | Giả định case đã loại trừ | Production cần kiểm lại | Maturity audit |

### 20.1. Trạng thái bằng chứng nên có định nghĩa

- **Verified:** phép tính và nguồn được kiểm tra cho đúng phạm vi đã nêu.
- **Supported:** dữ liệu phù hợp với giả thuyết nhưng còn alternative explanations.
- **Plausible:** có cơ chế hợp lý, bằng chứng hiện tại chưa phân biệt.
- **Untested:** chưa có dữ liệu/analysis thích hợp.
- **Contradicted in this scope:** dữ liệu không phù hợp giả thuyết trong phạm vi kiểm tra, không có nghĩa giả thuyết không thể đúng ở nơi khác.
- **Blocked:** nguồn, coverage, permission hoặc metric definition không đủ để kết luận.

Tránh trạng thái chung chung “confirmed” nếu không chỉ rõ **confirmed điều gì, với population và thời điểm nào**.

### 20.2. Evidence ledger phải giữ cả kết quả trái chiều

Nếu một analysis không tìm thấy event loss nhưng acquisition mix đổi rõ, giữ cả hai kết quả. Không bỏ một kiểm tra vì nó không hỗ trợ headline ban đầu.

Một kết quả âm có thể:
- Làm giả thuyết yếu đi.
- Cho thấy phép đo chưa đủ nhạy.
- Cho thấy sample size/coverage chưa đủ.
- Chỉ áp dụng cho một platform hoặc thời gian.

Ghi đúng điều gì đã được kiểm, không suy rộng hơn.

## 21. Viết executive narrative có giới hạn dữ liệu

### 21.1. Mẫu câu chuyện một trang

**Bối cảnh và quyết định:** cần hiểu sự thay đổi KPI để quyết định có điều chỉnh rollout, acquisition hay instrumentation không.

**Điều quan sát được:** overall activation 24% →18,5% (−5,5 pp) trên 10.000 eligible mỗi kỳ.

**Điều xảy ra bên trong:** High-fit 80%→85%, Low-fit 10%→15%, nhưng High-fit share 20%→5%.

**Giải thích cạnh tranh:** mix shift phù hợp với chênh lệch tổng; tracking, maturity, eligibility, seasonality và external shocks vẫn là các giả thuyết cần kiểm nếu chưa được đối soát.

**Giới hạn:** dữ liệu là synthetic; trước–sau không nhận diện causal effect; standardized 29% là counterfactual mô tả theo weights P1.

**Hành động:** xác minh channel/segment assignment và event coverage; giữ metric definition cố định; đề xuất experiment/control design nếu muốn đo tác động onboarding.

### 21.2. Memo mẫu hoàn chỉnh

> **Thông điệp chính.** Trong bộ dữ liệu giả lập, activation rate toàn bộ giảm từ **24% (2.400/10.000)** ở P1 xuống **18,5% (1.850/10.000)** ở P2, tức **−5,5 điểm phần trăm**. Tuy nhiên, tỷ lệ trong cả High-fit và Low-fit đều tăng 5 điểm phần trăm; đồng thời tỷ trọng High-fit trong eligible giảm từ **20% xuống 5%**. Khi giữ cơ cấu P1 và áp rates P2, tỷ lệ chuẩn hóa là **29%**, nhưng đây là một phép tính counterfactual mô tả, không phải outcome đã quan sát. Phân rã theo reference weights P1/P2 đã nêu cho thấy mix effect **−10,5 pp** và within-group effect **+5 pp**, cộng lại bằng **−5,5 pp**. Các kết quả này phù hợp với giả thuyết thay đổi composition góp phần tạo xu hướng toàn cục; chúng không chứng minh vì sao mix thay đổi hay onboarding có/không có tác động nhân quả. Trước khi thay đổi rollout, cần xác minh segment assignment, eligibility, event coverage, D7 maturity, attribution và snapshot consistency. Nếu các kiểm tra dữ liệu đạt, nhóm có thể thiết kế thí nghiệm hoặc phương pháp causal phù hợp để đo tác động; nếu không thể randomize, cần ghi rõ các giả định như parallel trends và kiểm tra robustness. **Khuyến nghị hiện tại là không quy −5,5 pp cho một nguyên nhân đơn lẻ; ưu tiên xác minh composition/tracking và cải thiện thiết kế đo lường.** Các số liệu trong memo chỉ là ví dụ đào tạo, không phải kết quả thực tế.

### 21.3. Điều chỉnh theo người nghe mà không thay sự thật

| Người nghe | Cần nhấn mạnh | Không được lược bỏ |
| --- | --- | --- |
| Executive | Quyết định, mức tác động, rủi ro | Causal limitation và điều kiện đảo quyết định |
| Product | Funnel, step events, cohort | Tracking/definition changes |
| Growth | Channel mix, acquisition quality | Attribution/selection bias |
| Finance | Cost, downside, confidence | Denominator, sample size, time horizon |
| Data Engineering | Source coverage, lineage, snapshots | Event maturity, dedup, backfill |
| Customer Operations | Experience, support evidence | Interview/sample selection limits |

Một slide cho lãnh đạo có thể ngắn, nhưng appendix hoặc speaker notes cần giữ đủ định nghĩa và phương pháp để audit.

## 22. QA runbook: trước khi câu chuyện được phát hành

### 22.1. Kiểm metric và population

- [ ] Claim có metric name, numerator, denominator và unit.
- [ ] Grain/unique key phù hợp với metric.
- [ ] Population/eligibility/inclusion/exclusion rõ.
- [ ] Cohort anchor và observation window nhất quán.
- [ ] Snapshot/as-of, watermark và late events được kiểm.
- [ ] Missing/unknown/pending không tự đổi thành zero/failure.
- [ ] Segment definitions ổn định qua thời gian.
- [ ] Distinct users không bị cộng sai qua nhóm/kỳ.

### 22.2. Kiểm alternative explanations

- [ ] Có xem channel/segment mix.
- [ ] Có kiểm thay đổi tracking/schema/attribution.
- [ ] Có kiểm seasonality, calendar và external incidents.
- [ ] Có kiểm sample selection/survivorship.
- [ ] Có kiểm data coverage/maturity.
- [ ] Có kiểm các nhóm/periods khác, không chỉ subgroup tốt nhất.
- [ ] Giữ cả bằng chứng trái chiều.
- [ ] Mỗi giả thuyết có test hoặc ghi rõ chưa kiểm.

### 22.3. Kiểm uncertainty và causal language

- [ ] Phân biệt point estimate và interval.
- [ ] Interval phù hợp sampling design/dependence.
- [ ] Missingness sensitivity/bounds được xem nếu quan trọng.
- [ ] Multiple comparisons và exploratory subgroup được ghi.
- [ ] Before–after không bị gọi là causal effect.
- [ ] Causal design có assumptions, diagnostics và limitations.
- [ ] Practical significance và decision threshold được nêu.
- [ ] Kết luận không vượt population/time scope của bằng chứng.

### 22.4. Kiểm cách trình bày

- [ ] Headline nói đúng điều quan sát, không gắn nguyên nhân chưa chứng minh.
- [ ] Chart có denominator/sample sizes và time window.
- [ ] Trục, scale, color và annotation không gây hiểu lầm.
- [ ] Missing/unknown categories được hiển thị hoặc giải thích.
- [ ] Mix effect và within-group effect tách rõ.
- [ ] Standardized/counterfactual figures có nhãn giả định.
- [ ] Next action có owner, deadline và decision relevance.
- [ ] Appendix có nguồn, query/code, metric version và snapshot.

### 22.5. Khi phát hiện giới hạn có thể đảo quyết định

Nếu thiếu dữ liệu có thể làm lựa chọn khác đi:

1. Đánh dấu claim liên quan là **BLOCKED** hoặc **PROVISIONAL**.
2. Xác định dữ liệu thiếu/định nghĩa nào là trọng yếu.
3. Tính bounds hoặc sensitivity nếu có thể.
4. Ghi các quyết định vẫn an toàn dưới mọi kịch bản hợp lý.
5. Thu thập/khôi phục dữ liệu hoặc thiết kế thử nghiệm.
6. Không trình bày một kịch bản thuận ý như kết luận duy nhất.


## 23. Bài tập thực hành

**Bài 1–24** sử dụng case giả lập P1/P2 ở mục 2–3, trừ khi ghi rõ một tình huống độc lập. Không cộng các bộ dữ liệu khác nhau. Hãy tách phần tính toán khỏi phần diễn giải và nêu rõ population, metric, thời gian, giới hạn.

### Bài 1 — Observation hay causal conclusion?

Một dashboard ghi activation giảm từ 24% xuống 18,5% sau một release. Viết một câu observation chính xác và một câu causal conclusion chưa được phép khẳng định.

### Bài 2 — Tính overall rate

Tính activation rate P1 và P2 từ tổng eligible/activated. Chênh lệch là bao nhiêu điểm phần trăm?

### Bài 3 — Within-segment changes

Tính activation rate High-fit và Low-fit ở mỗi kỳ. Mỗi nhóm tăng bao nhiêu điểm phần trăm?

### Bài 4 — Composition weights

Tính tỷ trọng High-fit và Low-fit trong eligible ở P1 và P2. Nhóm nào giảm tỷ trọng nhiều nhất?

### Bài 5 — Standardized counterfactual

Dùng weights P1 nhưng rates P2 để tính tỷ lệ chuẩn hóa P2. Đây là observed outcome hay counterfactual mô tả?

### Bài 6 — Mix/within decomposition

Với mix effect dùng rates P1 và within effect dùng weights P2, tính hai thành phần và kiểm tra tổng có bằng thay đổi overall không.

### Bài 7 — Missing outcome bounds

Có 1.000 eligible, 800 observed, 240 activated trong 800. Tính observed-case rate và worst/best-case bounds của toàn bộ 1.000.

### Bài 8 — Missingness mechanisms

Cho ba ví dụ: lỗi log ngẫu nhiên; telemetry thiếu nhiều hơn ở Android cũ; người có outcome xấu ít gửi event success. Phân loại MCAR/MAR/MNAR.

### Bài 9 — Maturity

Một account mới eligible một ngày trước ngày chốt, activation window là 7 ngày. Vì sao không được gắn nhãn failure? Cần trường dữ liệu nào?

### Bài 10 — Survivorship

Một báo cáo chỉ giữ accounts còn active vào cuối tháng rồi tính activation rate. Nêu vấn đề và cách xác định lại population.

### Bài 11 — Confounding

Một release được rollout cùng lúc với campaign chỉ nhắm vào high-intent users. Vì sao before–after không tách được hai tác động? Đề xuất thiết kế hoặc phân tích phù hợp.

### Bài 12 — Difference-in-differences

Trong ví dụ độc lập, treatment tăng 20%→28%, control tăng 18%→22%. Tính DiD point estimate và nêu ít nhất ba giả định/kiểm tra.

### Bài 13 — Wilson interval

Với 240 successes trong 800 observed trials, tính point estimate và diễn giải Wilson 95% interval xấp xỉ [26,93%; 33,26%]. Interval này nói gì và không nói gì?

### Bài 14 — Multiple comparisons

Một analyst thử 40 segments, 10 metrics và 6 time windows rồi chỉ báo subgroup có p-value nhỏ nhất. Nêu vấn đề và cách khắc phục.

### Bài 15 — Construct validity

“Activation” được định nghĩa là mở app lần đầu, nhưng stakeholder hiểu là hoàn tất booking đầu tiên. Có thể dùng một metric không? Cần làm gì?

### Bài 16 — Measurement change

P2 thay SDK event schema và đồng thời số activation tăng trong một segment. Nêu bốn kiểm tra instrumentation/lineage cần thực hiện.

### Bài 17 — Evidence ledger

Gán trạng thái phù hợp (Verified/Supported/Plausible/Untested/Blocked) cho:
- A: tổng eligible và activated đã đối soát từ snapshot.
- B: mix shift có thể giải thích một phần chênh tổng.
- C: onboarding gây ra mức giảm.
- D: event coverage chưa có dữ liệu để kiểm.

### Bài 18 — Alternative hypothesis

Viết ba giả thuyết cạnh tranh cho activation giảm, mỗi giả thuyết có một phép kiểm phân biệt và một dấu hiệu có thể làm nó yếu đi.

### Bài 19 — Triangulation

Dashboard và notebook cùng đọc một bảng event; cả hai đều cho thấy activation giảm. Đây có phải hai nguồn độc lập xác nhận không? Đề xuất ít nhất hai nguồn/phương pháp bổ sung.

### Bài 20 — Chart choice

Bạn cần trình bày overall trend, composition change, uncertainty theo segment và mix decomposition. Chọn biểu đồ phù hợp cho từng câu hỏi và nêu thông tin bắt buộc.

### Bài 21 — Ngôn ngữ kết luận

Viết lại câu “Onboarding mới làm activation giảm 5,5 pp” thành một câu phù hợp với bằng chứng before–after và một câu next step.

### Bài 22 — Sensitivity

Nếu kết luận đổi dấu khi thay attribution rule hợp lệ hoặc loại các cohort chưa đủ maturity, cần trình bày thế nào? Có được chọn rule cho kết quả thuận ý không?

### Bài 23 — Evidence memo

Viết 6–8 câu tóm tắt P1/P2, segment rates, mix shift, standardized counterfactual và giới hạn nhân quả. Không bỏ qua denominator.

### Bài 24 — Next analysis plan

Xây dựng một kế hoạch gồm tối đa năm bước, sắp xếp theo ưu tiên để phân biệt mix shift, tracking loss, maturity và causal product effect. Mỗi bước ghi dữ liệu/owner hoặc đầu ra cần có.

### Gợi ý tự đối chiếu

1. **Bài 1:** Observation: “Activation rate trong eligible cohorts giảm từ **2.400/10.000=24%** ở P1 xuống **1.850/10.000=18,5%** ở P2, −5,5 pp.” Causal statement “release gây giảm 5,5 pp” chưa được hỗ trợ chỉ bằng before–after.
2. **Bài 2:** P1 \(2400/10000=\boxed{24\%}\); P2 \(1850/10000=\boxed{18,5\%}\); chênh \(18,5-24=\boxed{-5,5\text{ pp}}\).
3. **Bài 3:** High-fit: \(1600/2000=80\%\) → \(425/500=85\%\), **+5 pp**. Low-fit: \(800/8000=10\%\) → \(1425/9500=15\%\), **+5 pp**.
4. **Bài 4:** High-fit share **20%→5%**, giảm **15 pp**; Low-fit **80%→95%**, tăng 15 pp.
5. **Bài 5:** \(0,2(0,85)+0,8(0,15)=0,17+0,12=\boxed{29\%}\). Đây là counterfactual standardized theo weights P1, không phải observed P2 (18,5%).
6. **Bài 6:** Mix \(=(0,05-0,20)(0,80)+(0,95-0,80)(0,10)=\boxed{-10,5\text{ pp}}\). Within \(=0,05(0,05)+0,95(0,05)=\boxed{+5\text{ pp}}\). Tổng \(-10,5+5=\boxed{-5,5\text{ pp}}\), khớp overall change. Cách decomposition phụ thuộc reference weights.
7. **Bài 7:** Observed case \(240/800=\boxed{30\%}\). Missing=200. Worst case \(240/1000=\boxed{24\%}\); best case \((240+200)/1000=\boxed{44\%}\). Bounds 24–44% không phải CI.
8. **Bài 8:** Lỗi log hoàn toàn ngẫu nhiên → MCAR theo giả định; thiếu nhiều ở Android cũ có platform quan sát được → có thể MAR nếu đã điều kiện trên platform/version đủ; người outcome xấu ít gửi success event → MNAR nếu phụ thuộc outcome chưa quan sát.
9. **Bài 9:** Chưa hết cửa sổ D7 nên outcome chưa mature/right-censored, không phải final failure. Cần eligible_at, event timestamps, window end, ingestion buffer/watermark và snapshot as-of.
10. **Bài 10:** Đây là survivorship/selection bias; bỏ người rời đi sớm khỏi denominator có thể nâng rate giả. Giữ cohort ban đầu đủ điều kiện, theo dõi entry/exit, closure/deletion và phân biệt inactive với unobserved.
11. **Bài 11:** Release và campaign cùng thời điểm, campaign chọn high-intent nên composition/selection cùng thay đổi. Cần randomized assignment/holdout nếu khả thi; hoặc control group/DiD với parallel trends và no differential shocks, đồng thời kiểm mix và exposure.
12. **Bài 12:** DiD \(=(28-20)-(22-18)=\boxed{+4\text{ pp}}\). Cần parallel pre-trends, không có shock khác biệt, không spillover/contamination, định nghĩa/selection ổn định và standard errors phù hợp.
13. **Bài 13:** Point estimate \(240/800=\boxed{30\%}\). Wilson 95% khoảng **26,93–33,26%** theo binomial assumptions cho 800 observed trials. Không bao gồm uncertainty của 200 missing, không sửa selection bias/MNAR và không áp dụng tự động cho toàn 1.000 eligible.
14. **Bài 14:** Đây là multiple testing/winner’s curse; chọn subgroup có p nhỏ nhất làm false positive dễ xảy ra. Khóa primary hypothesis, ghi số comparisons, FDR/family-wise correction khi phù hợp, holdout/replication và gắn nhãn exploratory.
15. **Bài 15:** Hai construct khác nhau. Ghi rõ metric “first app open”; nếu stakeholder cần first completed booking, xây metric khác và kiểm event/eligibility/attribution; không đổi tên metric cũ cho vừa mong đợi.
16. **Bài 16:** Kiểm schema/version và effective date; client/server event reconciliation; dedup/retry/identity stitching; timestamp/timezone/late arrival; backfill; compare coverage by platform/segment.
17. **Bài 17:** A **Verified** trong phạm vi snapshot/metric đã nêu; B **Supported** hoặc **Verified descriptive decomposition** nhưng nguyên nhân mix shift vẫn chưa rõ; C **Untested**; D **Blocked** nếu coverage không có, hoặc Untested nếu có thể thu thập sau.
18. **Bài 18:** Ví dụ: (i) acquisition mix đổi — kiểm eligible share theo channel/segment; yếu đi nếu weights ổn định. (ii) tracking mất event — đối soát client/server/SDK; yếu đi nếu coverage ổn định. (iii) cohort chưa mature — phân tích theo age/watermark; yếu đi nếu tất cả cohort đủ D7. Có thể thêm seasonality/eligibility rule.
19. **Bài 19:** Không; hai report đọc cùng source không độc lập. Bổ sung server-side business outcome, SDK delivery telemetry, support research hoặc experiment assignment logs, tùy construct cần kiểm.
20. **Bài 20:** Overall trend: line chart có denominator/time window; composition: 100% stacked bars kèm counts; segment uncertainty: dot/forest plot kèm intervals/sample size; decomposition: waterfall hoặc table mix/within với reference weights.
21. **Bài 21:** “Trong dữ liệu before–after, activation rate giảm từ 24% xuống 18,5% (−5,5 pp); cơ cấu High-fit giảm từ 20% xuống 5% trong khi rates từng nhóm tăng.” Next step: “Đối soát mix, eligibility, event coverage và maturity trước khi dùng control/experiment để ước lượng causal effect.”
22. **Bài 22:** Báo kết quả sensitive; hiển thị kết quả theo từng định nghĩa hợp lệ, lý do chọn metric chính và tác động đến quyết định. Không chọn rule theo kết quả thuận ý; metric contract cần khóa trước.
23. **Bài 23:** Ví dụ: “P1 có 2.400/10.000 activation=24%; P2 có 1.850/10.000=18,5%, giảm 5,5 pp. Trong High-fit, rate tăng 80%→85%; Low-fit tăng 10%→15%. Tuy nhiên High-fit chỉ còn 5% eligible ở P2 so với 20% P1. Giữ weights P1, rate P2 chuẩn hóa là 29%, một counterfactual mô tả chứ không phải kết quả thực tế. Phân rã theo weights đã chọn cho mix effect −10,5 pp và within effect +5 pp. Cần kiểm eligibility, tracking, maturity và nguyên nhân composition trước khi quy thay đổi cho onboarding. Dữ liệu before–after không tự nhận diện causal effect.”
24. **Bài 24:** Một kế hoạch hợp lý: (1) khóa metric/eligible/cohort/as-of và kiểm snapshot/duplicate; Data Analytics + Data Engineering, đầu ra metric audit. (2) đối soát client/server/SDK event coverage theo platform/time; Data Engineering, đầu ra coverage report. (3) kiểm mix, segment assignment, standardized rates và missing/maturity; Growth/Product Analytics, đầu ra decomposition + sensitivity. (4) kiểm seasonality/external incidents và so lịch sử/control cohorts; Analytics/Operations, đầu ra alternative explanation matrix. (5) nếu quyết định vẫn phụ thuộc tác động sản phẩm, thiết kế randomized test/holdout hoặc causal design có assumptions; Product/Experiment owner, đầu ra protocol và primary metric. Thứ tự có thể điều chỉnh theo urgency và chi phí kiểm tra, nhưng không tuyên bố causal effect trước bước nhận diện.

## 24. Kết luận

**Một câu chuyện dữ liệu đáng tin không che giấu những lời giải thích cạnh tranh; nó làm rõ lời giải thích nào được hỗ trợ, lời giải thích nào chưa kiểm và dữ liệu nào có thể thay đổi quyết định.** Bắt đầu bằng observation có numerator, denominator, population, thời gian và metric definition rõ. Sau đó phân tích composition, within-group changes, selection, missingness, maturity, measurement, seasonality và external shocks. Phân biệt mô tả, dự báo và causal inference; sử dụng interval, bounds và sensitivity đúng mục đích; giữ cả evidence thuận lẫn evidence trái với giả thuyết chính.

Trong case giả lập, overall activation giảm **24% xuống 18,5% (−5,5 pp)**, dù High-fit tăng **80% lên 85%** và Low-fit tăng **10% lên 15%**. High-fit share giảm **20% xuống 5%**; theo decomposition với reference weights đã nêu, mix effect **−10,5 pp** và within effect **+5 pp**. Chuẩn hóa P2 theo mix P1 cho **29%**, nhưng đó là counterfactual mô tả, không phải outcome thực tế hay bằng chứng nhân quả. Missing outcomes trong ví dụ độc lập có thể làm tỷ lệ toàn population nằm trong bounds **24–44%**, cho thấy coverage đôi khi quan trọng hơn một con số point estimate gọn gàng.

Một khuyến nghị có căn cứ phải ghi **điều đã xác minh, giả thuyết cạnh tranh, giới hạn đo lường, độ bất định, phép kiểm tiếp theo và điều kiện có thể đảo kết luận**. Nếu dữ liệu không đủ, hãy nói rõ “chưa đủ để kết luận” và chỉ ra cần thu thập gì; nếu bằng chứng chỉ mô tả, không dùng ngôn ngữ nhân quả. Kể chuyện bằng dữ liệu không phải làm mọi thứ đơn giản hơn bằng cách bỏ phần khó, mà là giúp người nghe hiểu đúng **điều dữ liệu cho phép và chưa cho phép kết luận**, để đưa ra **khuyến nghị kinh doanh có căn cứ**.
